# TableBuilder and Renderers in the Version-Specific Table Module

Spring Shell provides a table module to present lists of data in rows and columns in the terminal. Instead of concatenating strings and padding spaces manually, the application builds a `TableModel`, configures `TableBuilder`, and lets `Table` compute widths, wrap lines, align cells, and draw borders.

This lesson focuses on the Spring Shell 3.1.x table API while clearly calling out how packages and result handling differ in Spring Shell 4.0.4. This is the first thing to verify before copying imports or examples from another version: classes have nearly identical names, yet their packages changed, and `Table` is no longer automatically adapted to terminal width in the same way as in 3.x.

## 1. When Should You Use TableBuilder?

A command often returns a list of objects. For example, a command listing projects might need to display ID, name, status, and task count:

~~~text
ID     Project          Status     Tasks
101    inventory-api    ACTIVE     12
102    billing-worker   PAUSED      4
103    catalog-web      ACTIVE      8
~~~

If formatting manually with `String.format()` or space padding, the application must handle:

- Varying lengths of individual values.
- Columns with long content.
- Terminals with changing widths.
- Multi-line cell content.
- Left, center, or right alignment.
- Borders between cells.
- `null` values and formatting numbers or dates.

`TableBuilder` provides strategies to solve these problems. The application focuses on data and display rules, while the table handles laying out content within the provided width.

## 2. Data Model and Table Builder

In Spring Shell 3.1.x, the table APIs belong to the `org.springframework.shell.table` package.

Key components:

| Component | Role |
|---|---|
| `TableModel` | Contract for accessing data by row and column |
| `ArrayTableModel` | Model backed by a two-dimensional array |
| `BeanListTableModel<T>` | Model backed by a list of Java beans |
| `TableModelBuilder<T>` | Builds a table model row by row and value by value |
| `TableBuilder` | Configures borders and display strategies |
| `Table` | Configured table result ready to render |
| `CellMatcher` / `CellMatchers` | Selects cells, rows, columns, or data types for configuration |
| `Formatter` | Converts a value into one or more lines of text |
| `SizeConstraints` | Determines minimum and maximum cell widths |
| `TextWrapper` | Wraps or processes text to fit cell width |
| `Aligner` | Aligns content horizontally and vertically within a cell |

Table creation flow:

~~~mermaid
flowchart TD
    A["Application data"] --> B["TableModel"]
    B --> C["TableBuilder"]
    C --> D["CellMatcher selects cell region"]
    D --> E["Formatter"]
    E --> F["SizeConstraints"]
    F --> G["TextWrapper"]
    G --> H["Aligner"]
    H --> I["BorderStyle"]
    I --> J["Table"]
    J --> K["render(totalAvailableWidth)"]
    K --> L["Rendered table string"]
~~~

By default, `TableBuilder` uses `toString()` to format values, a sizing strategy that tries to use available space, word wrapping on spaces, and left alignment. Each strategy can be overridden for a specific group of cells via `CellMatcher`.

## 3. Building a TableModel with TableModelBuilder

`TableModelBuilder<T>` fits well when data is already prepared as cell-by-cell values. Each call to `addRow()` starts a new row; subsequent `addValue()` calls add values to that row.

Example building a projects table:

~~~java
import org.springframework.shell.table.TableModel;
import org.springframework.shell.table.TableModelBuilder;

TableModel model = new TableModelBuilder<String>()
        .addRow()
            .addValue("ID")
            .addValue("Project")
            .addValue("Status")
            .addValue("Tasks")
        .addRow()
            .addValue("101")
            .addValue("inventory-api")
            .addValue("ACTIVE")
            .addValue("12")
        .addRow()
            .addValue("102")
            .addValue("billing-worker")
            .addValue("PAUSED")
            .addValue("4")
        .addRow()
            .addValue("103")
            .addValue("catalog-web")
            .addValue("ACTIVE")
            .addValue("8")
        .build();
~~~

The first row is the header row. When `addHeaderBorder()` is used, Spring Shell draws an outer border around the table and separates the first row.

`TableModelBuilder` does not automatically inspect object property names. The application decides column order and converts each value to an appropriate type before adding it to the model.

### 3.1. Building a Model from a 2D Array

If data is already in a two-dimensional array, you can use `ArrayTableModel`:

~~~java
import org.springframework.shell.table.ArrayTableModel;
import org.springframework.shell.table.TableModel;

Object[][] rows = {
        {"ID", "Project", "Status"},
        {"101", "inventory-api", "ACTIVE"},
        {"102", "billing-worker", "PAUSED"}
};

TableModel model = new ArrayTableModel(rows);
~~~

Each outer array element is a row; each inner array element is a cell. Rows should have the same number of columns to produce a readable table and avoid missing-column errors.

`ArrayTableModel` is convenient for small, fixed, or pre-converted datasets. For incrementally collected data, `TableModelBuilder` is usually easier to read.

### 3.2. Building a Model from a List of Java Beans

If the data is a list of objects with JavaBean-style getters, you can use `BeanListTableModel`:

~~~java
import java.util.List;

import org.springframework.shell.table.BeanListTableModel;
import org.springframework.shell.table.TableModel;

public class ProjectRow {

    private final String id;
    private final String name;
    private final String status;

    public ProjectRow(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getStatus() {
        return status;
    }
}

List<ProjectRow> projects = List.of(
        new ProjectRow("101", "inventory-api", "ACTIVE"),
        new ProjectRow("102", "billing-worker", "PAUSED"));

TableModel model = new BeanListTableModel<>(
        projects, "id", "name", "status");
~~~

The property name list determines which columns are included in the table and their display order. This reduces mapping boilerplate when data already consists of beans.

Another constructor accepts `LinkedHashMap<String, Object>` to define the header row. Use `LinkedHashMap` when you need to preserve header order and explicitly map column labels to property names.

Do not include every entity property in the table by default if the command only needs a few fields. Selecting explicit columns keeps output concise, prevents accidentally exposing internal data, and reduces formatting overhead.

## 4. Building Tables with TableBuilder

Once you have a `TableModel`, create a table with `TableBuilder`:

~~~java
import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModel;

Table table = new TableBuilder(model)
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

`build()` returns a `Table`. Border styles can be selected based on the terminal environment:

| Method | Result |
|---|---|
| `addOutlineBorder(style)` | Draws only the outer border of the entire table |
| `addHeaderBorder(style)` | Draws outer border and separates the first row |
| `addFullBorder(style)` | Draws borders around every cell |
| `addHeaderAndVerticalsBorders(style)` | Draws outer border, header separator, and vertical column dividers |
| `addInnerBorder(style)` | Draws internal horizontal and vertical lines without an outer border |

Common `BorderStyle` options:

- `oldschool`: uses plain ASCII characters such as `|` and `-` for broad compatibility.
- `fancy_light`: uses light Unicode box-drawing characters.
- `fancy_double`: uses double-line Unicode box-drawing characters.
- `air`: uses whitespace to create spacing between columns.

Example using full borders:

~~~java
Table table = new TableBuilder(model)
        .addFullBorder(BorderStyle.oldschool)
        .build();
~~~

If terminals or fonts do not reliably support Unicode box-drawing characters, `oldschool` is a safe choice. If output needs to be readable in logs or pipelines, ASCII borders generally cause fewer encoding issues.

## 5. Selecting Cells to Customize with CellMatchers

Not every cell needs the same formatting. For example, the project ID column can be left-aligned, the quantity column right-aligned, and the description column width-constrained.

`CellMatchers` provides factory methods:

| Matcher | Scope |
|---|---|
| `table()` | All cells in the table |
| `row(rowIndex)` | All cells in a row |
| `column(columnIndex)` | All cells in a column |
| `at(rowIndex, columnIndex)` | A specific cell |
| `ofType(clazz)` | Cells whose values are instances of the specified type |

Row and column indices in the model start at `0`. If the first row is the header, the first data row has index `1`.

Example right-aligning the quantity column:

~~~java
import org.springframework.shell.table.CellMatchers;
import org.springframework.shell.table.SimpleHorizontalAligner;

Table table = new TableBuilder(model)
        .addHeaderBorder(BorderStyle.oldschool)
        .on(CellMatchers.column(3))
            .addAligner(SimpleHorizontalAligner.right)
            .and()
        .build();
~~~

`on(matcher)` returns a `TableBuilder.CellMatcherStub`. After adding one or more strategies, call `and()` to return to the builder and continue configuration.

Configuration can also target a single cell:

~~~java
Table table = new TableBuilder(model)
        .on(CellMatchers.at(1, 2))
            .addAligner(SimpleHorizontalAligner.center)
            .and()
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

This example centers the cell at row `1`, column `2`. Choose the narrowest matcher that meets your requirement to avoid altering unrelated columns.

## 6. Four Content Formatting Strategies

The table executes several steps to turn raw values into displayable content. Understanding each step helps choose the right API.

| Strategy | Responsibility | API |
|---|---|---|
| Formatter | Converts a value into lines of text | `Formatter` |
| Sizer | Determines cell width | `SizeConstraints` |
| Wrapper | Wraps or processes lines to fit width | `TextWrapper` |
| Aligner | Aligns content inside the cell bounds | `Aligner` |

### 6.1. Formatter

`Formatter.format(Object)` returns `String[]`, meaning a value can be represented as one or more lines. The formatter only produces the initial text representation; wrappers and aligners can still modify how it renders afterward.

By default, `TableBuilder` uses `toString()`. You can attach formatters to cells by data type:

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

import org.springframework.shell.table.CellMatchers;
import org.springframework.shell.table.Formatter;

Formatter currencyFormatter = value -> new String[] {
        NumberFormat.getCurrencyInstance(Locale.US)
                .format((BigDecimal) value)
};

Table table = new TableBuilder(model)
        .on(CellMatchers.ofType(BigDecimal.class))
            .addFormatter(currencyFormatter)
            .and()
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

This example formats cells holding `BigDecimal` as US locale currency. In real applications, pick the locale according to product requirements and avoid formatting currency via manual string concatenation.

`DefaultFormatter` is the default formatter, calling `Object.toString()` and splitting on newline characters. `MapFormatter` specializes in key-value pairs, rendering each mapping on its own line.

### 6.2. SizeConstraints

The sizer decides the minimum and maximum width of a cell within the total table width.

Options include:

| Sizer | Behavior |
|---|---|
| `AutoSizeConstraints` | Estimates min and max widths, allowing splits on whitespace |
| `AbsoluteWidthSizeConstraints(width)` | Enforces a fixed character width |
| `NoWrapSizeConstraints` | Uses the longest line length without shrinking to wrap |
| `KeyValueSizeConstraints` | Computes dimensions suited for key-value display |

Example capping the description column at 24 characters:

~~~java
import org.springframework.shell.table.AbsoluteWidthSizeConstraints;
import org.springframework.shell.table.CellMatchers;

Table table = new TableBuilder(model)
        .on(CellMatchers.column(2))
            .addSizer(new AbsoluteWidthSizeConstraints(24))
            .and()
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

Fixed widths keep the table predictable, though long content will require a wrapper to display cleanly. With `NoWrapSizeConstraints`, a column can grow wider than the terminal and overflow horizontally.

### 6.3. TextWrapper

The wrapper takes formatted lines and the column width, then returns lines wrapped or processed to fit the cell.

`DelimiterTextWrapper` supports wrapping at word boundaries. `KeyValueTextWrapper` works alongside key-value strategies to align delimiters.

Example configuring a wrapper per column:

~~~java
import org.springframework.shell.table.CellMatchers;
import org.springframework.shell.table.DelimiterTextWrapper;

Table table = new TableBuilder(model)
        .on(CellMatchers.column(2))
            .addWrapper(new DelimiterTextWrapper())
            .and()
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

Check whether data contains long strings without spaces, such as URLs or identifiers. A word-boundary wrapper may not split long tokens as desired. For those fields, consider truncating content or providing a detail command.

### 6.4. Aligner

The aligner positions text inside the cell after dimensions and heights are computed.

`SimpleHorizontalAligner` supports:

- `left`
- `center`
- `right`

`SimpleVerticalAligner` supports top, middle, or bottom alignment.

Example right-aligning the numeric column and centering headers:

~~~java
import org.springframework.shell.table.CellMatchers;
import org.springframework.shell.table.SimpleHorizontalAligner;

Table table = new TableBuilder(model)
        .on(CellMatchers.row(0))
            .addAligner(SimpleHorizontalAligner.center)
            .and()
        .on(CellMatchers.column(3))
            .addAligner(SimpleHorizontalAligner.right)
            .and()
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

In tables with a header row and mixed data types, it is usually best to left-align text, right-align numbers, and use center alignment selectively. This helps the eye compare values down columns more quickly.

## 7. Combining Multiple Strategies on a Cell Region

A `CellMatcherStub` can accept multiple strategies before calling `and()`:

~~~java
Table table = new TableBuilder(model)
        .on(CellMatchers.column(2))
            .addSizer(new AbsoluteWidthSizeConstraints(24))
            .addWrapper(new DelimiterTextWrapper())
            .addAligner(SimpleHorizontalAligner.left)
            .and()
        .on(CellMatchers.column(3))
            .addAligner(SimpleHorizontalAligner.right)
            .and()
        .addHeaderBorder(BorderStyle.oldschool)
        .build();
~~~

This configuration constrains the description column, wraps text on word boundaries, and left-aligns it; the quantity column is right-aligned.

Design order of thought:

1. Choose which cells to configure.
2. Decide how values convert to text.
3. Choose width constraints.
4. Choose how to wrap or crop.
5. Choose horizontal and vertical alignment.
6. Choose overall borders.

A formatter producing overly long strings can force the sizer to allocate excessive space. A space-delimited wrapper may not fit code-like strings. Coordinate strategies based on the actual content type.

## 8. Customizing Borders

Besides convenience border methods, `TableBuilder` offers `paintBorder(BorderStyle, int)` to apply borders using a `BorderSpecification`.

`BorderSpecification` defines drawable regions:

- `TOP`, `BOTTOM`
- `LEFT`, `RIGHT`
- `INNER_VERTICAL`, `INNER_HORIZONTAL`
- `OUTLINE`, `INNER`, `FULL`, `NONE`

Readable convenience methods that are usually sufficient for CLIs:

~~~java
Table headerOnly = new TableBuilder(model)
        .addHeaderBorder(BorderStyle.oldschool)
        .build();

Table fullGrid = new TableBuilder(model)
        .addFullBorder(BorderStyle.oldschool)
        .build();

Table verticalColumns = new TableBuilder(model)
        .addHeaderAndVerticalsBorders(BorderStyle.oldschool)
        .build();
~~~

There is no need to draw borders around every cell when a table has only a few columns and users want quick scanning. `addHeaderBorder()` usually gives clear visual hierarchy without making output overly dense.

## 9. Configuring Key-Value Map Display

When data is a `Map`, sometimes you do not want a multi-column table, but rather a key-value list aligned on a delimiter.

`Tables.configureKeyValueRendering(builder, delimiter)` installs a formatter, sizer, wrapper, and aligner suited to this data type.

Example:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModelBuilder;
import org.springframework.shell.table.Tables;

Map<String, Object> values = new LinkedHashMap<>();
values.put("Project", "inventory-api");
values.put("Environment", "staging");
values.put("Replicas", 3);

TableModelBuilder<Object> modelBuilder = new TableModelBuilder<>();
modelBuilder.addRow().addValue(values);

TableBuilder builder = new TableBuilder(modelBuilder.build());
Table table = Tables.configureKeyValueRendering(builder, " = ")
        .build();
~~~

This helper is convenient when a cell holds a map and you want to render key-value pairs across multiple lines. For a list of records sharing the same schema, use a multi-column table rather than forcing records into a map.

## 10. Rendering Tables to Terminal Width in Spring Shell 3.x

In Spring Shell 3.1.x, `Table` implements `TerminalSizeAware`. This interface allows command results to automatically render to the terminal width provided by Spring Shell.

`TerminalSizeAwareResultHandler` is the result handler for this return type. It reads the terminal size and calls `render(terminalWidth)` to print the output.

Therefore, an annotated command can return `Table` directly:

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModel;

@ShellComponent
public class ProjectCommands {

    private final ProjectService projectService;

    public ProjectCommands(ProjectService projectService) {
        this.projectService = projectService;
    }

    @ShellMethod("List projects.")
    public Table listProjects() {
        TableModel model = projectService.toTableModel();

        return new TableBuilder(model)
                .addHeaderBorder(BorderStyle.oldschool)
                .build();
    }
}
~~~

When Spring Shell processes the return value, `TerminalSizeAwareResultHandler` renders the table to the current terminal size. There is no need to call `toString()` or manually print lines inside the command method.

### 10.1. Manual Rendering for Testing

You can call `render(width)` directly to inspect output or use the table outside the shell:

~~~java
Table table = new TableBuilder(model)
        .addHeaderBorder(BorderStyle.oldschool)
        .build();

String rendered = table.render(80);
System.out.println(rendered);
~~~

Width `80` is the character column budget for the table. In tests, using a fixed width keeps results reproducible across machines.

## 11. Table API Differences Between Spring Shell 3.x and 4.x

This is the most important point to keep in mind when consulting version-specific documentation or examples.

| Component | Spring Shell 3.1.x–3.3.x | Spring Shell 4.0.4 |
|---|---|---|
| Table package | `org.springframework.shell.table` | `org.springframework.shell.jline.tui.table` |
| `TableBuilder` | `org.springframework.shell.table.TableBuilder` | `org.springframework.shell.jline.tui.table.TableBuilder` |
| `TableModel` | `org.springframework.shell.table.TableModel` | `org.springframework.shell.jline.tui.table.TableModel` |
| `CellMatchers` | `org.springframework.shell.table.CellMatchers` | `org.springframework.shell.jline.tui.table.CellMatchers` |
| `BorderStyle` | `org.springframework.shell.table.BorderStyle` | `org.springframework.shell.jline.tui.table.BorderStyle` |
| `Table` result type | Implements `TerminalSizeAware` | Provides `render(int)` returning `String`; does not implement `TerminalSizeAware` |
| Returning results from commands | Can return `Table` for shell to render to terminal size | Typically calls `table.render(width)` and returns a string |

Table strategies retain similar names and purposes, but imports must match the package of the dependency in use.

### 11.1. Imports in Spring Shell 3.1.x

~~~java
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModel;
import org.springframework.shell.table.TableModelBuilder;
import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.CellMatchers;
~~~

### 11.2. Imports in Spring Shell 4.0.4

~~~java
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableModelBuilder;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.CellMatchers;
~~~

Do not keep `org.springframework.shell.table.*` imports when migrating to Spring Shell 4.0.4. An IDE might auto-import a same-named package from another dependency; inspect the fully qualified class names in the file.

### 11.3. Returning Results in Spring Shell 4.0.4

In Spring Shell 4.0.4, `Table.render(int totalAvailableWidth)` returns the formatted string. `Table` in the new package no longer implements `TerminalSizeAware` as `Table` in 3.1.x did.

Example:

~~~java
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;

public String listProjects() {
    TableModel model = projectService.toTableModel();

    Table table = new TableBuilder(model)
            .addHeaderBorder(BorderStyle.oldschool)
            .build();

    int terminalWidth = 100;
    return table.render(terminalWidth);
}
~~~

In this example, the width is passed explicitly. If the application must adapt to the current terminal, obtain the width from the terminal API in use and supply a fallback when no interactive terminal is present. Do not assume `Table` in 4.x will automatically be rendered to terminal width by a result handler like in 3.x.

When porting code, preserve model-building and builder-configuration logic where the API corresponds; update package imports and adjust the return site to match the new version's contract.

## 12. Choosing Widths and Handling Long Content

A table that looks clean in a 120-column terminal can become unreadable in a 60-column terminal. When designing:

- Constrain wide description columns.
- Right-align numeric columns.
- Avoid displaying too many columns in one command.
- Shorten long identifiers when a detail command exists.
- Avoid `NoWrapSizeConstraints` for unbounded prose data.
- Choose `oldschool` when the terminal environment does not guarantee Unicode box drawing.

`AutoSizeConstraints` can break on spaces to find a fitting width. `AbsoluteWidthSizeConstraints` gives columns a predictable width. `NoWrapSizeConstraints` preserves long lines and can push the table beyond terminal width.

If content includes URLs, UUIDs, or unspaced strings, word-boundary wrapping may not break lines as desired. Handle those fields specifically instead of widening the entire table.

## 13. Empty Tables, Null Values, and Large Datasets

Several edge cases should be handled before building a table:

### 13.1. Empty Lists

If there are zero records, you can return a clear message instead of creating a table with no data rows. If you want a 3.x command to always return a `Table`, build a single message row:

~~~java
if (projects.isEmpty()) {
    TableModel emptyModel = new TableModelBuilder<String>()
            .addRow()
                .addValue("Message")
            .addRow()
                .addValue("No projects found")
            .build();

    return new TableBuilder(emptyModel)
            .addHeaderBorder(BorderStyle.oldschool)
            .build();
}
~~~

Empty-table presentation is a UI decision; you do not have to construct a model with zero data rows.

### 13.2. Null Values

`TableModel.getValue(row, column)` can return `null`. Decide how to display it:

- Use `-` for an absent value.
- Use `N/A` when a field does not apply.
- Use an empty string if the column already has a clear header and an absent value needs no marker.

You can normalize nulls in the view-model data before building the table or use a dedicated formatter. Avoid letting `"null"` appear in output when it is meaningless to users.

### 13.3. Large Datasets

Do not build a table containing tens of thousands of records just to print to the terminal. Provide:

- Filtering or search options.
- Pagination via `--page` and `--size`.
- A default row limit.
- A detail command by ID.
- CSV/JSON export for data meant for automated processing.

`TableModel` accesses data by row and column index; it does not replace repository-level pagination. Fetch only the target slice of data before building the model.

## 14. Testing Tables

Test the model, builder configuration, and rendered output.

### 14.1. Testing Direct Rendering

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModelBuilder;

class ProjectTableTests {

    @Test
    void rendersHeaderAndRows() {
        var model = new TableModelBuilder<String>()
                .addRow()
                    .addValue("ID")
                    .addValue("Project")
                .addRow()
                    .addValue("101")
                    .addValue("inventory-api")
                .build();

        Table table = new TableBuilder(model)
                .addHeaderBorder(BorderStyle.oldschool)
                .build();

        String rendered = table.render(80);

        assertThat(rendered)
                .contains("ID")
                .contains("Project")
                .contains("inventory-api");
    }
}
~~~

This test calls `render(80)` directly, so it does not depend on the running terminal's column width.

### 14.2. Testing Alignment and Wrapping

Also cover these cases:

- Quantities are right-aligned.
- Headers render accurately.
- Long content wraps within configured bounds.
- `null` values are replaced by the chosen placeholder.
- Unicode and Vietnamese strings display properly on target terminals.
- The table does not exceed expected width when data contains long tokens.

Do not assert the exact full bordered string if the test only checks data. Border glyphs differ between `oldschool` and `fancy_light`. Assert the content and key layout invariants instead.

### 14.3. Command Integration Testing

Beyond unit tests for `Table`, verify that commands return the expected output:

- Spring Shell 3.x: command returns `Table`; result handler handles `TerminalSizeAware`.
- Spring Shell 4.0.4: command returns the string produced by `table.render(width)`.
- Test the command with an empty list.
- Test realistic data with wide columns and null values.
- Test output in both interactive terminal and non-interactive runner modes if both are supported.

## 15. Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `TableBuilder` fails to compile | Imported package from another version | Use `org.springframework.shell.table` in 3.x or `org.springframework.shell.jline.tui.table` in 4.0.4 |
| Command prints `Table` class name | Return value not handled as `TerminalSizeAware` | Check version and return type; in 4.0.4 call `render(width)` |
| Numeric column looks misaligned | All cells default to left alignment | Use `CellMatchers.column()` and `SimpleHorizontalAligner.right` |
| Table exceeds terminal width | Unconstrained column or `NoWrapSizeConstraints` | Use `AutoSizeConstraints`, fixed width, and a wrapper |
| Long content is cut off or hard to read | Wrapper does not match the data shape | Pick a different wrapper or truncate data |
| Header row looks identical to data | Model lacks a first header row or header border is missing | Add a header row and call `addHeaderBorder()` |
| One rule affects the whole table | Used `CellMatchers.table()` | Target `column`, `row`, `at`, or `ofType` |
| Column order is wrong | Property list not explicitly declared | Specify `propertyNames` or build the model in order |
| Border characters render as garbage | Terminal/font lacks Unicode box-drawing support | Choose `BorderStyle.oldschool` |
| Output is too large | Putting full query results into the table | Paginate or limit rows |
| Map displays unaligned | Missing key-value formatter/sizer | Use `Tables.configureKeyValueRendering()` |

## 16. Practice Exercise: Project List Table

Build a `project list` command that displays projects in a table.

Requirements:

1. Create a model with columns `ID`, `Project`, `Status`, `Tasks`.
2. Use `TableModelBuilder` or `BeanListTableModel`.
3. Use `TableBuilder` with `addHeaderBorder(BorderStyle.oldschool)`.
4. Right-align the `Tasks` column.
5. Constrain the `Project` column width.
6. Wrap long content on word boundaries.
7. Handle an empty list with a clear message.
8. Test `table.render(80)`.
9. Create a 3.1.x version returning `Table` directly.
10. Create a 4.0.4 version using the new package and returning `table.render(width)`.

Expected output:

~~~text
+------+------------------+----------+-------+
| ID   | Project          | Status   | Tasks |
+------+------------------+----------+-------+
| 101  | inventory-api    | ACTIVE   |    12 |
| 102  | billing-worker   | PAUSED   |     4 |
| 103  | catalog-web      | ACTIVE   |     8 |
+------+------------------+----------+-------+
~~~

You can swap `oldschool` for `fancy_light` to compare appearance on Unicode-capable terminals.

## 17. Implementation Checklist

- [ ] Verify the exact Spring Shell version.
- [ ] Use the matching package for `TableBuilder`, `TableModel`, and `Table`.
- [ ] Pick the right data model: `ArrayTableModel`, `TableModelBuilder`, or `BeanListTableModel`.
- [ ] Define a clear header row.
- [ ] Choose a sufficiently narrow `CellMatcher` for each customization.
- [ ] Format numbers, dates, and nulls consistently.
- [ ] Configure a sizer and wrapper for columns with long content.
- [ ] Right-align numbers and left-align text.
- [ ] Pick a terminal-compatible border style.
- [ ] Limit the number of displayed records.
- [ ] Test the table at narrow terminal widths.
- [ ] Spring Shell 3.x: leverage `TerminalSizeAware` when returning `Table`.
- [ ] Spring Shell 4.0.4: call `render(width)` and return a string.
- [ ] Include unit tests for rendering and integration tests for the command.

## 18. Conclusion

`TableModel` describes data by rows and columns; `TableBuilder` combines formatters, sizing, wrappers, aligners, and borders to produce a `Table`. `CellMatchers` lets you target specific cell regions, while `Table.render(width)` lets you test or render within a given width.

In Spring Shell 3.1.x, table classes live in `org.springframework.shell.table`; `Table` implements `TerminalSizeAware`, so a command can return the table for the result handler to render to terminal size. In Spring Shell 4.0.4, table classes moved to `org.springframework.shell.jline.tui.table`; `Table.render(width)` returns a string, so commands call render with an appropriate width.

Always verify the package and return-type contract for your dependency version. When data is well chosen, column widths are sensible, and output is tested in real terminals, tables make commands easy to scan while remaining reliable across CLI environments.

## References

- [Spring Shell 3.1 API: `TableBuilder`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TableBuilder.html)
- [Spring Shell 3.1 API: `Table`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/Table.html)
- [Spring Shell 3.1 API: `TableModel`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TableModel.html)
- [Spring Shell 3.1 API: `TableModelBuilder`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TableModelBuilder.html)
- [Spring Shell 3.1 API: `BeanListTableModel`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/BeanListTableModel.html)
- [Spring Shell 3.1 API: `CellMatchers`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/CellMatchers.html)
- [Spring Shell 3.1 API: `TableBuilder.CellMatcherStub`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TableBuilder.CellMatcherStub.html)
- [Spring Shell 3.1 API: `Formatter`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/Formatter.html)
- [Spring Shell 3.1 API: `SizeConstraints`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/SizeConstraints.html)
- [Spring Shell 3.1 API: `TextWrapper`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/TextWrapper.html)
- [Spring Shell 3.1 API: `BorderStyle`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/BorderStyle.html)
- [Spring Shell 3.1 API: `AbsoluteWidthSizeConstraints`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/AbsoluteWidthSizeConstraints.html)
- [Spring Shell 3.1 API: `DelimiterTextWrapper`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/DelimiterTextWrapper.html)
- [Spring Shell 3.1 API: `SimpleHorizontalAligner`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/SimpleHorizontalAligner.html)
- [Spring Shell 3.1 API: `Tables`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/table/Tables.html)
- [Spring Shell 3.1 API: `TerminalSizeAware`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/TerminalSizeAware.html)
- [Spring Shell 3.1 API: `TerminalSizeAwareResultHandler`](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/result/TerminalSizeAwareResultHandler.html)
- [Spring Shell 4.0.4 API: `TableBuilder`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html)
- [Spring Shell 4.0.4 API: `Table`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html)
- [Spring Shell 4.0.4 API: `TableBuilder.CellMatcherStub`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.CellMatcherStub.html)
- [Spring Shell 4.0.4 API: `BeanListTableModel`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/BeanListTableModel.html)
- [Spring Shell 4.0.4 API: `TableModelBuilder`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModelBuilder.html)
- [Spring Shell 4.0.4 API: `CellMatchers`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/CellMatchers.html)
- [Spring Shell 4.0.4 API: `BorderStyle`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/BorderStyle.html)
- [Spring Shell 4.0.4 API: `SimpleHorizontalAligner`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/SimpleHorizontalAligner.html)
- [Spring Shell 4.0.4 API: `Tables`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Tables.html)
