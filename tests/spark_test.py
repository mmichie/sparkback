# flake8: noqa
# pylint: skip-file
# mypy: ignore-errors

import itertools
import re
from pathlib import Path

import pytest
import sparkback.spark as spark


def test_styles_must_implement_scale_data():
    class Unfinished(spark.AbstractStyle):
        pass

    with pytest.raises(TypeError):
        spark.AbstractStyle()  # type: ignore[abstract]
    with pytest.raises(TypeError):
        Unfinished()  # type: ignore[abstract]
    assert all(isinstance(style(), spark.AbstractStyle) for style in spark.STYLES.values())


def test_scale_data_default():
    data = [1, 2, 3, 4, 5, 6, 7, 8]
    style_instance = spark.DefaultStyle()
    expected_output = ["▁", "▂", "▃", "▄", "▅", "▆", "▇", "█"]
    assert style_instance.scale_data(data) == expected_output


def test_scale_data_block():
    data = [1, 2, 3, 4, 5, 6, 7, 8]
    style_instance = spark.BlockStyle()
    expected_output = ["▏", "▎", "▍", "▌", "▋", "▊", "▉", "█"]
    assert style_instance.scale_data(data) == expected_output


def test_scale_data_arrows():
    data = [1, 2, 3, 2, 2, 7, 6]
    style_instance = spark.ArrowsStyle()
    expected_output = ["→", "↑", "↑", "↓", "→", "↑", "↓"]
    assert style_instance.scale_data(data) == expected_output


def test_print_stats():
    data = [1, 2, 3, 4, 5, 6, 7, 8]
    expected_output = "Minimum: 1\nMaximum: 8\nMean: 4.5\nStandard Deviation: 2.449489742783178"
    assert spark.print_stats(data) == expected_output


# Command line


def run_cli(monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["spark", *args])
    spark.main()


def test_cli_stats_with_one_number_is_a_usage_error(monkeypatch, capsys):
    with pytest.raises(SystemExit) as exit_info:
        run_cli(monkeypatch, "--stats", "5")
    assert exit_info.value.code == 2
    assert "--stats needs at least two numbers" in capsys.readouterr().err


@pytest.mark.parametrize(
    "args, position",
    [
        (["1", "nan", "3"], 2),
        (["--ticks", "arrows", "1", "NaN", "3"], 2),
        (["--ticks", "arrows", "--stats", "1", "inf"], 2),
        (["--", "-inf", "1"], 1),
        (["1", "2", "1e999"], 3),
    ],
)
def test_cli_non_finite_numbers_are_usage_errors(monkeypatch, capsys, args, position):
    with pytest.raises(SystemExit) as exit_info:
        run_cli(monkeypatch, *args)
    assert exit_info.value.code == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert f"data point {position} must be finite" in captured.err


def test_cli_verbose_labels_each_point_once(monkeypatch, capsys):
    run_cli(monkeypatch, "--verbose", "1", "2", "3")
    assert capsys.readouterr().out == "Point 1: ▁\nPoint 2: ▅\nPoint 3: █\n"


def readme_examples():
    """(arguments, output lines) for each spark command in the README that shows its output."""
    lines = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8").splitlines()
    examples = []
    for i, line in enumerate(lines):
        inline = re.fullmatch(r"spark (.+?) +# (\S+)", line)  # spark ARGS  # OUTPUT
        if inline:
            examples.append((inline.group(1).split(), [inline.group(2)]))
        elif line.startswith("spark "):  # spark ARGS, then "# OUTPUT" lines
            output = [text[2:] for text in itertools.takewhile(lambda text: text.startswith("# "), lines[i + 1 :])]
            if output:
                examples.append((line.split()[1:], output))
    return examples


def test_readme_has_examples_with_output():
    assert len(readme_examples()) >= 8


@pytest.mark.parametrize("args, output", readme_examples(), ids=lambda value: " ".join(value))
def test_readme_example_output(monkeypatch, capsys, args, output):
    run_cli(monkeypatch, *args)
    assert capsys.readouterr().out.splitlines() == output


def test_cli_verbose_with_color(monkeypatch, capsys):
    run_cli(monkeypatch, "--verbose", "--color", "cyan", "1", "2")
    cyan, reset = spark.COLOR_CODES["cyan"], spark.ANSI_RESET
    assert capsys.readouterr().out == f"Point 1: {cyan}▁{reset}\nPoint 2: {cyan}█{reset}\n"


# MultiLineGraphStyle Tests


def bar_heights(graph):
    """Filled rows in each column, checking that each bar is solid from the bottom."""
    columns = ["".join(row[col] for row in graph) for col in range(len(graph[0]))]
    for column in columns:
        filled = column.count("█")
        assert column == " " * (len(column) - filled) + "█" * filled, "bars are solid from the bottom up"
    return [column.count("█") for column in columns]


class TestMultiLineGraphStyle:
    """Tests for MultiLineGraphStyle bar graphs."""

    def test_bars_run_from_one_row_to_full_height(self):
        graph = spark.MultiLineGraphStyle().scale_data([1, 3, 10])
        assert len(graph) == 10
        assert bar_heights(graph) == [1, 3, 10]

    def test_constant_data_draws_minimum_bars(self):
        graph = spark.MultiLineGraphStyle().scale_data([5, 5, 5])
        assert len(graph) == 10 and all(len(row) == 3 for row in graph)
        assert bar_heights(graph) == [1, 1, 1]

    def test_single_point(self):
        assert bar_heights(spark.MultiLineGraphStyle().scale_data([7])) == [1]


# LineGraphStyle Tests


class TestLineGraphStyle:
    """Comprehensive tests for LineGraphStyle class."""

    def test_init_default_height(self):
        """Test initialization with default height."""
        style = spark.LineGraphStyle()
        assert style.height == 10

    def test_init_custom_height(self):
        """Test initialization with custom height."""
        style = spark.LineGraphStyle(height=15)
        assert style.height == 15

    def test_init_invalid_height(self):
        """Test initialization with invalid height raises ValueError."""
        with pytest.raises(ValueError, match="Graph height must be at least 2"):
            spark.LineGraphStyle(height=1)

    def test_empty_data_raises_error(self):
        """Test that empty data raises ValueError."""
        style = spark.LineGraphStyle()
        with pytest.raises(ValueError, match="Data cannot be empty"):
            style.scale_data([])

    def test_single_data_point(self):
        """Test rendering a single data point."""
        style = spark.LineGraphStyle(height=5)
        result = style.scale_data([42])

        # Should have a point (●) in the middle row
        assert len(result) == 5
        assert len(result[0]) == 1

        # Find the point
        point_found = False
        for row in result:
            if row[0] == "●":
                point_found = True
                break
        assert point_found, "Single point should be marked with ●"

    def test_two_points_horizontal(self):
        """Test rendering two points at the same value (horizontal line)."""
        style = spark.LineGraphStyle(height=5)
        result = style.scale_data([5, 5])

        # Should draw a horizontal line
        assert len(result) == 5
        assert len(result[0]) == 2

        # Find the row with the line
        line_row = None
        for i, row in enumerate(result):
            if "●" in row or "─" in row:
                line_row = i
                break

        assert line_row is not None, "Should have a line row"
        assert result[line_row][0] == "●", "Start should be marked"
        assert result[line_row][1] == "●", "End should be marked"

    def test_flat_line_all_same_values(self):
        """Test rendering when all values are the same."""
        style = spark.LineGraphStyle(height=5)
        result = style.scale_data([10, 10, 10, 10])

        # Should draw a horizontal line in the middle
        assert len(result) == 5
        assert len(result[0]) == 4

        # Find the line (should be at y_pos = height // 2 = 2)
        line_chars = set()
        for row in result:
            for char in row:
                if char != " ":
                    line_chars.add(char)

        # Should only have horizontal line characters
        assert "─" in line_chars, "Should contain horizontal line character"

    def test_increasing_line(self):
        """Test rendering an increasing line."""
        style = spark.LineGraphStyle(height=10)
        result = style.scale_data([1, 2, 3, 4, 5])

        assert len(result) == 10
        assert len(result[0]) == 5

        # Should have endpoint markers
        endpoints_found = 0
        for row in result:
            endpoints_found += row.count("●")
        assert endpoints_found == 2, "Should have 2 endpoint markers"

        # Should have some diagonal or vertical characters
        chars_used = set()
        for row in result:
            for char in row:
                if char != " ":
                    chars_used.add(char)

        # Should contain line drawing characters
        assert len(chars_used) > 0, "Should use line drawing characters"

    def test_decreasing_line(self):
        """Test rendering a decreasing line."""
        style = spark.LineGraphStyle(height=10)
        result = style.scale_data([5, 4, 3, 2, 1])

        assert len(result) == 10
        assert len(result[0]) == 5

        # Should have endpoint markers
        endpoints_found = 0
        for row in result:
            endpoints_found += row.count("●")
        assert endpoints_found == 2, "Should have 2 endpoint markers"

    def test_zigzag_pattern(self):
        """Test rendering a zigzag pattern."""
        style = spark.LineGraphStyle(height=10)
        result = style.scale_data([1, 5, 2, 6, 3])

        assert len(result) == 10
        assert len(result[0]) == 5

        # Should have various line characters
        chars_used = set()
        for row in result:
            for char in row:
                if char != " ":
                    chars_used.add(char)

        # Should use multiple types of characters for zigzag
        assert len(chars_used) >= 2, "Zigzag should use multiple character types"

    def test_diagonal_up_character(self):
        """Test that diagonal up lines use ╱ character."""
        style = spark.LineGraphStyle(height=10)
        # Two points with difference of 1 in y (scaled)
        result = style.scale_data([1, 2])

        # Check if diagonal character is present
        chars_used = set()
        for row in result:
            for char in row:
                if char not in (" ", "●"):
                    chars_used.add(char)

        # Should contain either ╱ for diagonal or │ for vertical
        assert "╱" in chars_used or "│" in chars_used, "Should use diagonal or vertical character"

    def test_diagonal_down_character(self):
        """Test that diagonal down lines use ╲ character."""
        style = spark.LineGraphStyle(height=10)
        # Two points with difference of -1 in y (scaled)
        result = style.scale_data([2, 1])

        # Check if diagonal character is present
        chars_used = set()
        for row in result:
            for char in row:
                if char not in (" ", "●"):
                    chars_used.add(char)

        # Should contain either ╲ for diagonal or │ for vertical
        assert "╲" in chars_used or "│" in chars_used, "Should use diagonal or vertical character"

    def test_vertical_character(self):
        """Test that steep lines use │ character."""
        style = spark.LineGraphStyle(height=10)
        # Two points with large y difference
        result = style.scale_data([1, 10])

        # Should contain vertical line character
        chars_used = set()
        for row in result:
            for char in row:
                if char not in (" ", "●"):
                    chars_used.add(char)

        assert "│" in chars_used, "Steep line should use vertical character │"

    def test_graph_dimensions(self):
        """Test that graph has correct dimensions."""
        style = spark.LineGraphStyle(height=8)
        result = style.scale_data([1, 2, 3, 4, 5, 6])

        assert len(result) == 8, "Graph should have correct height"
        assert all(len(row) == 6 for row in result), "All rows should have correct width"

    def test_endpoints_marked(self):
        """Test that first and last points are marked with ●."""
        style = spark.LineGraphStyle(height=10)
        result = style.scale_data([5, 3, 7, 2, 8])

        # Check first column for ●
        first_col_has_endpoint = any(row[0] == "●" for row in result)
        # Check last column for ●
        last_col_has_endpoint = any(row[-1] == "●" for row in result)

        assert first_col_has_endpoint, "First data point should be marked with ●"
        assert last_col_has_endpoint, "Last data point should be marked with ●"

    def test_str_representation(self):
        """Test string representation of the style."""
        style = spark.LineGraphStyle(height=12)
        assert str(style) == "Line Graph Style (height=12)"

    def test_verbose_parameter(self):
        """Test that verbose parameter is accepted (even if unused)."""
        style = spark.LineGraphStyle()
        # Should not raise an error
        result = style.scale_data([1, 2, 3], verbose=True)
        assert result is not None


# BrailleLineGraphStyle Tests


class TestBrailleLineGraphStyle:
    """Comprehensive tests for BrailleLineGraphStyle class."""

    def test_init_default_height(self):
        """Test initialization with default height."""
        style = spark.BrailleLineGraphStyle()
        assert style.height == 10

    def test_init_custom_height(self):
        """Test initialization with custom height."""
        style = spark.BrailleLineGraphStyle(height=5)
        assert style.height == 5

    def test_init_invalid_height(self):
        """Test initialization with invalid height raises ValueError."""
        with pytest.raises(ValueError, match="Graph height must be at least 1"):
            spark.BrailleLineGraphStyle(height=0)

    def test_empty_data_raises_error(self):
        """Test that empty data raises ValueError."""
        style = spark.BrailleLineGraphStyle()
        with pytest.raises(ValueError, match="Data cannot be empty"):
            style.scale_data([])

    def test_single_data_point(self):
        """Test rendering a single data point."""
        style = spark.BrailleLineGraphStyle(height=3)
        result = style.scale_data([42])

        # Should have height rows
        assert len(result) == 3
        # Width should be 1 (1 data point = 2 pixels, but ceiling(2/2) = 1 char)
        assert len(result[0]) == 1

        # All characters should be braille (U+2800-U+28FF)
        for row in result:
            for char in row:
                assert 0x2800 <= ord(char) <= 0x28FF, f"Character {char} should be braille"

    def test_flat_line_all_same_values(self):
        """Test rendering when all values are the same."""
        style = spark.BrailleLineGraphStyle(height=4)
        result = style.scale_data([5, 5, 5, 5])

        assert len(result) == 4

        # All characters should be braille
        for row in result:
            for char in row:
                assert 0x2800 <= ord(char) <= 0x28FF

        # Should have some non-empty braille characters (not all U+2800)
        non_empty_count = sum(1 for row in result for char in row if ord(char) != 0x2800)
        assert non_empty_count > 0, "Flat line should have some filled dots"

    def test_increasing_line(self):
        """Test rendering an increasing line."""
        style = spark.BrailleLineGraphStyle(height=5)
        result = style.scale_data([1, 2, 3, 4, 5])

        assert len(result) == 5

        # All characters should be braille
        for row in result:
            for char in row:
                assert 0x2800 <= ord(char) <= 0x28FF

        # Should have filled dots (non-empty chars)
        non_empty_count = sum(1 for row in result for char in row if ord(char) != 0x2800)
        assert non_empty_count > 0, "Increasing line should have filled dots"

    def test_decreasing_line(self):
        """Test rendering a decreasing line."""
        style = spark.BrailleLineGraphStyle(height=5)
        result = style.scale_data([5, 4, 3, 2, 1])

        assert len(result) == 5

        # All characters should be braille
        for row in result:
            for char in row:
                assert 0x2800 <= ord(char) <= 0x28FF

    def test_zigzag_pattern(self):
        """Test rendering a zigzag pattern."""
        style = spark.BrailleLineGraphStyle(height=5)
        result = style.scale_data([1, 10, 1, 10, 1])

        assert len(result) == 5

        # Should have non-empty characters
        non_empty_count = sum(1 for row in result for char in row if ord(char) != 0x2800)
        assert non_empty_count > 0, "Zigzag should have filled dots"

    def test_graph_dimensions(self):
        """Test that graph has correct dimensions."""
        style = spark.BrailleLineGraphStyle(height=4)
        result = style.scale_data([1, 2, 3, 4, 5, 6])

        # Height should match
        assert len(result) == 4, "Graph should have correct height"

        # Width is ceil(len(data) / 2) since each braille char is 2 pixels wide
        # and we use 1 pixel per data point
        expected_width = 3  # ceil(6 / 2) = 3
        assert all(len(row) == expected_width for row in result), "All rows should have correct width"

    def test_braille_range(self):
        """Test that all output characters are valid braille."""
        style = spark.BrailleLineGraphStyle(height=10)
        result = style.scale_data([1, 5, 2, 8, 3, 7, 4, 9, 2, 6])

        for row in result:
            for char in row:
                code = ord(char)
                assert 0x2800 <= code <= 0x28FF, f"Character U+{code:04X} is not a braille pattern"

    def test_str_representation(self):
        """Test string representation of the style."""
        style = spark.BrailleLineGraphStyle(height=8)
        assert str(style) == "Braille Line Graph Style (height=8)"

    def test_verbose_parameter(self):
        """Test that verbose parameter is accepted (even if unused)."""
        style = spark.BrailleLineGraphStyle()
        result = style.scale_data([1, 2, 3], verbose=True)
        assert result is not None

    def test_two_points(self):
        """Test rendering two points."""
        style = spark.BrailleLineGraphStyle(height=3)
        result = style.scale_data([1, 10])

        assert len(result) == 3

        # Should have non-empty characters drawing the line
        non_empty_count = sum(1 for row in result for char in row if ord(char) != 0x2800)
        assert non_empty_count > 0, "Two-point graph should have filled dots"

    def test_returns_2d_list(self):
        """Test that scale_data returns a 2D list."""
        style = spark.BrailleLineGraphStyle(height=5)
        result = style.scale_data([1, 2, 3, 4, 5])

        assert isinstance(result, list)
        assert all(isinstance(row, list) for row in result)
        assert all(isinstance(char, str) for row in result for char in row)

    def test_minimum_height(self):
        """Test that height=1 works correctly."""
        style = spark.BrailleLineGraphStyle(height=1)
        result = style.scale_data([1, 2, 3])

        assert len(result) == 1
        # Width is ceil(3 / 2) = 2 braille characters
        assert len(result[0]) == 2

    def test_fixed_range_plots_on_an_absolute_scale(self):
        """Test that 50 on a 0-100 scale is drawn in the middle row, not stretched to fill the graph."""
        result = spark.BrailleLineGraphStyle(height=3, min_value=0, max_value=100).scale_data([50, 50])
        assert [row[0] != "⠀" for row in result] == [False, True, False]

    def test_values_outside_a_fixed_range_are_drawn_at_the_edges(self):
        """Test that 150 and -20 on a 0-100 scale land on the top and bottom pixel rows."""
        result = spark.BrailleLineGraphStyle(height=2, min_value=0, max_value=100).scale_data([150, -20])
        assert ord(result[0][0]) & 0x01  # top-left dot: the first point
        assert ord(result[1][0]) & 0x80  # bottom-right dot: the second point

    def test_min_value_alone_keeps_constant_data_at_the_bottom(self):
        """Test that zeros with a zero baseline lie along the bottom rather than mid-graph."""
        result = spark.BrailleLineGraphStyle(height=2, min_value=0).scale_data([0, 0, 0, 0])
        assert result == [["⠀", "⠀"], ["⣀", "⣀"]]

    def test_max_value_alone_keeps_data_above_it_at_the_top(self):
        """Test that data at or above a fixed top is drawn along the top."""
        result = spark.BrailleLineGraphStyle(height=2, max_value=10).scale_data([12, 12])
        assert result == [["⠉"], ["⠀"]]

    def test_fixed_range_must_be_increasing(self):
        """Test that max_value must be greater than min_value."""
        with pytest.raises(ValueError, match="max_value must be greater than min_value"):
            spark.BrailleLineGraphStyle(min_value=5, max_value=5)


# Color Support Tests


class TestColorSupport:
    """Tests for ANSI color support functionality."""

    def test_get_gradient_color_low_value(self):
        """Test gradient returns red-ish color for low values."""
        color = spark.get_gradient_color(0.0)
        assert "\033[38;5;196m" in color  # Red

    def test_get_gradient_color_high_value(self):
        """Test gradient returns green-ish color for high values."""
        color = spark.get_gradient_color(1.0)
        assert "\033[38;5;46m" in color  # Green

    def test_get_gradient_color_mid_value(self):
        """Test gradient returns yellow-ish color for mid values."""
        color = spark.get_gradient_color(0.5)
        assert "\033[38;5;" in color  # Should be in yellow range

    def test_get_gradient_color_clamps_below_zero(self):
        """Test gradient clamps values below 0."""
        color = spark.get_gradient_color(-0.5)
        assert "\033[38;5;196m" in color  # Should be red (0.0)

    def test_get_gradient_color_clamps_above_one(self):
        """Test gradient clamps values above 1."""
        color = spark.get_gradient_color(1.5)
        assert "\033[38;5;46m" in color  # Should be green (1.0)

    def test_apply_color_single_line_gradient(self):
        """Test applying gradient color to single-line output."""
        data_points = ["▁", "▃", "▅", "▆", "█"]
        original_data = [1, 3, 5, 7, 9]
        result = spark.apply_color_to_output(data_points, original_data, "gradient")

        assert len(result) == 5
        # Each character should contain ANSI codes
        for char in result:
            assert "\033[" in char
            assert spark.ANSI_RESET in char

    def test_apply_color_single_line_solid_color(self):
        """Test applying solid color to single-line output."""
        data_points = ["▁", "▃", "▅"]
        original_data = [1, 5, 9]
        result = spark.apply_color_to_output(data_points, original_data, "cyan")

        assert len(result) == 3
        for char in result:
            assert spark.COLOR_CODES["cyan"] in char
            assert spark.ANSI_RESET in char

    def test_apply_color_multi_line(self):
        """Test applying color to multi-line output."""
        data_points = [["a", "b"], ["c", "d"]]
        original_data = [1, 9]
        result = spark.apply_color_to_output(data_points, original_data, "gradient")

        assert len(result) == 2
        assert len(result[0]) == 2
        # First column should be red-ish (low value)
        assert "\033[38;5;196m" in result[0][0]
        # Second column should be green-ish (high value)
        assert "\033[38;5;46m" in result[0][1]

    def test_apply_color_preserves_whitespace(self):
        """Test that whitespace characters are not colorized."""
        data_points = [" ", "▁", " "]
        original_data = [1, 5, 9]
        result = spark.apply_color_to_output(data_points, original_data, "cyan")

        # Whitespace should not have color codes
        assert result[0] == " "
        assert result[2] == " "
        # Non-whitespace should have color
        assert spark.COLOR_CODES["cyan"] in result[1]

    def test_apply_color_empty_data(self):
        """Test that empty data returns unchanged output."""
        data_points = ["a", "b"]
        result = spark.apply_color_to_output(data_points, [], "gradient")
        assert result == data_points

    def test_all_color_schemes_valid(self):
        """Test that all defined color schemes work."""
        data_points = ["▁", "█"]
        original_data = [1, 9]

        for scheme in ["gradient", "green", "cyan", "red", "blue", "magenta", "yellow"]:
            result = spark.apply_color_to_output(data_points, original_data, scheme)
            assert len(result) == 2
            # Should have ANSI codes
            assert "\033[" in result[1]

    def test_gradient_produces_different_colors(self):
        """Test that gradient produces different colors for different values."""
        data_points = ["▁", "█"]
        original_data = [1, 100]
        result = spark.apply_color_to_output(data_points, original_data, "gradient")

        # The two characters should have different color codes
        assert result[0] != result[1]

    def test_gradient_braille_line_colors_each_character_by_its_points(self):
        """Test that braille-line characters, which show two points each, take the larger point's color."""
        data = [1, 1, 1, 1, 9, 9, 9, 9]
        graph = spark.BrailleLineGraphStyle(height=1).scale_data(data)
        result = spark.apply_color_to_output(graph, data, "gradient")

        red, green = spark.get_gradient_color(0.0), spark.get_gradient_color(1.0)
        assert [char.startswith(red) for char in result[0]] == [True, True, False, False]
        assert [char.startswith(green) for char in result[0]] == [False, False, True, True]

    def test_gradient_braille_line_odd_number_of_points(self):
        """Test that the last braille character, showing a single point, takes that point's color."""
        data = [1, 9, 1]
        result = spark.apply_color_to_output(spark.BrailleLineGraphStyle(height=1).scale_data(data), data, "gradient")

        assert result[0][0].startswith(spark.get_gradient_color(1.0))  # points 1 and 9
        assert result[0][1].startswith(spark.get_gradient_color(0.0))  # point 1


# Package exports


def test_package_exports_its_api_and_nothing_else():
    import sparkback
    import sparkback.chart

    public = {name for name in vars(sparkback) if not name.startswith("_")}
    assert public - {"spark", "chart"} == set(sparkback.__all__)  # the submodules are attributes too
    assert sparkback.render_chart is sparkback.chart.render_chart and sparkback.Series is sparkback.chart.Series
    assert sparkback.DefaultStyle is spark.DefaultStyle
