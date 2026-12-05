# Column Headers, Alignment, Widths, and Borders

When displaying lists of data in the terminal, a readable table needs clear column headers, consistent alignment, appropriate widths, and restrained borders. Spring Shell provides `TableModel` to describe data and `TableBuilder` to configure how that data appears on screen. You can customize the entire table or target a single row, column, or cell via `CellMatcher`.

This lesson belongs to the **Tables and Formatting** chapter. It focuses on building models, defining header rows, left/center/right alignment, width limits, line wrapping, and choosing border styles in Spring Shell 4.x.

After this lesson, you will be able to:

- Build a `TableModel` from row-and-column data.
- Use the first row as a header and add header separator borders.
- Align cells by row, column, or cell using `CellMatchers` and `SimpleHorizontalAligner`.
- Control overall table width and individual column widths.
- Choose between wrapping long lines or keeping them unwrapped.
- Select borders for the full table, headers, or inner separators.
- Update table packages and dependencies when upgrading from Spring Shell 3.x to 4.x.

## Table Model and Formatting Pipeline

Spring Shell separates table data from presentation. `TableModel` supplies the row count, column count, and value at each position. `TableBuilder` takes the model and applies formatting rules.

The rendering pipeline consists of four steps:

1. **Formatter:** converts raw values into one or more lines of text, such as formatting numbers or dates.
2. **Size constraints:** calculates the space each cell needs in the table.
3. **Text wrapper:** wraps or crops text to fit the cell width.
4. **Aligner:** aligns content and pads spaces so cells line up.

These rules are applied selectively through `CellMatcher`, so numeric columns can be right-aligned, description columns can wrap, and header rows can be centered.

```mermaid
flowchart TD
    A["TableModel: row and column data"] --> B["Formatter: convert values to text"]
    B --> C["SizeConstraints: calculate widths"]
    C --> D["TextWrapper: wrap or keep lines"]
    D --> E["Aligner: align content"]
    E --> F["BorderStyle: draw borders"]
    F --> G["Table.render: output string"]
```

## Package and Dependency Notes by Version

In Spring Shell 3.x, the table API lives in the `org.springframework.shell.table` package and is provided by the `spring-shell-table` module.

Starting in Spring Shell 4.x, the table API moved to the `org.springframework.shell.jline.tui.table` package and the table module was merged into `spring-shell-jline`. If an application uses only `spring-shell-core`, add the JLine dependency to use `Table`, `TableBuilder`, and related classes.

Example Maven dependency for Spring Shell 4.x:

```xml
<dependency>
    <groupId>org.springframework.shell</groupId>
    <artifactId>spring-shell-jline</artifactId>
</dependency>
```

Example imports in Spring Shell 4.x:

```java
import org.springframework.shell.jline.tui.table.ArrayTableModel;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.SimpleHorizontalAligner;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableModelBuilder;
```

Do not use `org.springframework.shell.table.*` imports in Spring Shell 4.x code. When upgrading from 3.x, update both package imports and dependencies accordingly.

## Building a TableModel from Data

`TableModelBuilder<T>` helps build a model row by row. Each call to `addRow()` starts a new row; subsequent calls to `addValue(...)` add values to that row. `build()` returns the `TableModel`.

Example report list with three columns:

```java
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableModelBuilder;

TableModel model = new TableModelBuilder<Object>()
    .addRow()
        .addValue("ID")
        .addValue("Report Name")
        .addValue("Record Count")
    .addRow()
        .addValue(101)
        .addValue("Monthly Revenue")
        .addValue(1250)
    .addRow()
        .addValue(102)
        .addValue("Inventory")
        .addValue(86)
    .build();
```

The model stores data by row. The first row can serve as the header when applying header-specific borders. `TableModel` does not require values to be strings; the default formatter calls `toString()` on each value.

If data is already available as a two-dimensional array, you can use `ArrayTableModel`:

```java
import org.springframework.shell.jline.tui.table.ArrayTableModel;
import org.springframework.shell.jline.tui.table.TableModel;

Object[][] rows = {
    {"ID", "Name", "Status"},
    {101, "Monthly report", "READY"},
    {102, "Quarterly report", "RUNNING"}
};

TableModel model = new ArrayTableModel(rows);
```

Choose `TableModelBuilder` when adding data incrementally; choose `ArrayTableModel` when data is already in an array.

## Defining the Header Row

A table model has no separate header property. By `TableBuilder` convention, the first row is the row targeted by `addHeaderBorder(...)` and `addHeaderAndVerticalsBorders(...)`.

Example:

```java
Table table = new TableBuilder(model)
    .addHeaderBorder(BorderStyle.fancy_light)
    .build();
```

`addHeaderBorder` draws an outer border around the entire table and a border around the first row. This creates a clear visual boundary between the header and data rows.

If you want an outer border, a header border, and vertical lines separating columns, use:

```java
Table table = new TableBuilder(model)
    .addHeaderAndVerticalsBorders(BorderStyle.fancy_light)
    .build();
```

Keep column headers short and descriptive. If a header is too long, it can widen the table or wrap onto multiple lines like regular data.

## Aligning Content

`SimpleHorizontalAligner` provides three alignment strategies:

| Value | Appearance | Common uses |
| --- | --- | --- |
| `left` | Left-aligned | Names, descriptions, paths, and text. |
| `center` | Centered | Short headers, statuses, or labels. |
| `right` | Right-aligned | Quantities, percentages, currency, and metrics. |

`CellMatchers` provides common matchers:

| Matcher | Scope |
| --- | --- |
| `CellMatchers.table()` | All cells in the table. |
| `CellMatchers.row(0)` | All cells in the first row. |
| `CellMatchers.column(2)` | All cells in the third column. |
| `CellMatchers.at(1, 2)` | A single cell at row 1, column 2. |
| `CellMatchers.ofType(Number.class)` | Cells containing values of type `Number`. |

Row and column indices start at `0`. You can combine a matcher with `TableBuilder.on(...)` to attach an aligner:

```java
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.SimpleHorizontalAligner;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;

Table table = new TableBuilder(model)
    // Right-align the numeric column.
    .on(CellMatchers.column(2))
        .addAligner(SimpleHorizontalAligner.right)
        .and()
    .addHeaderBorder(BorderStyle.fancy_light)
    .build();
```

To center only the header row, you can match the first row:

```java
Table table = new TableBuilder(model)
    .on(CellMatchers.row(0))
        .addAligner(SimpleHorizontalAligner.center)
        .and()
    .addHeaderBorder(BorderStyle.fancy_light)
    .build();
```

If no aligner is configured, `TableBuilder` left-aligns content by default. For numeric tables, right alignment makes digits easier to compare because the trailing digits line up vertically.

### Aligning by Data Type

You do not have to target fixed column indices. You can apply an aligner to every cell containing a number:

```java
Table table = new TableBuilder(model)
    .on(CellMatchers.ofType(Number.class))
        .addAligner(SimpleHorizontalAligner.right)
        .and()
    .addHeaderBorder(BorderStyle.oldschool)
    .build();
```

Type-based matchers are useful when a table has multiple numeric columns or when the model is generated dynamically. Because headers are stored as strings, they will not be right-aligned by the `Number.class` matcher.

## Controlling Table and Column Widths

Width operates at two levels:

1. **Whole-table width:** pass the available character count to `Table.render(totalAvailableWidth)`.
2. **Per-cell/column width:** attach `SizeConstraints` to cells matching a `CellMatcher`.

Example rendering a table within a 100-character area:

```java
String rendered = table.render(100);
```

The `100` parameter is the total width allocated to the table, not the width of each column. By default, `TableBuilder` tries to use available space while wrapping text at whitespace.

### Auto Sizing

`AutoSizeConstraints` determines minimum and maximum widths based on content and can break lines at word boundaries. It is a good choice for text descriptions that can wrap:

```java
import org.springframework.shell.jline.tui.table.AutoSizeConstraints;
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;

Table table = new TableBuilder(model)
    .on(CellMatchers.column(1))
        .addSizer(new AutoSizeConstraints())
        .and()
    .build();
```

### Fixed Width

`AbsoluteWidthSizeConstraints` forces a cell to a fixed width, measured in characters:

```java
import org.springframework.shell.jline.tui.table.AbsoluteWidthSizeConstraints;
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.DelimiterTextWrapper;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;

Table table = new TableBuilder(model)
    .on(CellMatchers.column(1))
        .addSizer(new AbsoluteWidthSizeConstraints(24))
        .addWrapper(new DelimiterTextWrapper())
        .and()
    .build();
```

This example sets the description column to 24 characters wide and wraps lines at word boundaries. If a single word exceeds the column width, the wrapper handles it according to its rules; test with real content to avoid hard-to-read output.

### No Wrapping

`NoWrapSizeConstraints` uses the length of the cell's longest line as its width requirement. This preserves lines intact but can make the table wider than the terminal:

```java
import org.springframework.shell.jline.tui.table.NoWrapSizeConstraints;
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;

Table table = new TableBuilder(model)
    .on(CellMatchers.column(1))
        .addSizer(new NoWrapSizeConstraints())
        .and()
    .build();
```

Use no-wrap only for short content or when horizontal scrolling is acceptable. For narrow terminals, prefer bounding widths and wrapping descriptions on word boundaries.

## Wrapping and Cropping Content

`TextWrapper` controls how text is wrapped or cropped to fit a cell. `DelimiterTextWrapper` wraps on spaces by default; you can pass a custom delimiter if your data follows a specific separator convention.

```java
import org.springframework.shell.jline.tui.table.DelimiterTextWrapper;
import org.springframework.shell.jline.tui.table.AbsoluteWidthSizeConstraints;
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;

Table table = new TableBuilder(model)
    .on(CellMatchers.column(1))
        .addSizer(new AbsoluteWidthSizeConstraints(20))
        .addWrapper(new DelimiterTextWrapper('/'))
        .and()
    .build();
```

This example is useful for paths or strings delimited by `/`. The wrapper processes text after sizing determines the cell width.

Do not set a fixed width that is too narrow for critical content such as identifiers, URLs, or error messages if the wrapper could cut off essential parts. For values that users need to copy verbatim, consider showing them in a dedicated detail view instead of squeezing them into a narrow column.

## Choosing Border Styles

`BorderStyle` offers several border character sets:

| Style | Characteristics | When to use |
| --- | --- | --- |
| `oldschool` | Plain ASCII characters such as `|` and `-`. | Terminals with limited Unicode support or CI environments. |
| `fancy_light` | Light box-drawing characters. | Standard tables in Unicode-capable terminals. |
| `fancy_heavy` | Heavy box-drawing characters. | When strong table framing is desired. |
| `fancy_double` | Double-line borders. | Tables needing strong visual hierarchy. |
| `air` | Uses whitespace to separate columns. | Lightweight tables with minimal line art. |

Common border configuration methods:

| Method | Effect |
| --- | --- |
| `addOutlineBorder(style)` | Draws only the outer border of the table. |
| `addHeaderBorder(style)` | Outer border plus a separator around the first row. |
| `addHeaderAndVerticalsBorders(style)` | Outer border, header border, and vertical lines between columns. |
| `addInnerBorder(style)` | Draws only inner horizontal/vertical lines, without an outer border. |
| `addFullBorder(style)` | Draws borders around every cell. |

Example using widely compatible ASCII borders:

```java
Table table = new TableBuilder(model)
    .addHeaderAndVerticalsBorders(BorderStyle.oldschool)
    .build();
```

Example lightweight table with a header separator:

```java
Table table = new TableBuilder(model)
    .addHeaderBorder(BorderStyle.air)
    .build();
```

There is no need to box every cell when a table has only a few columns. Too many lines create visual clutter; `addHeaderBorder` is usually enough to separate the header from data.

## Per-Cell Customization

`CellMatcher` can target a single cell, a row, a column, the entire table, or cells by data type. Then `CellMatcherStub` lets you attach formatters, sizers, wrappers, and aligners:

```java
Table table = new TableBuilder(model)
    .on(CellMatchers.column(0))
        .addAligner(SimpleHorizontalAligner.right)
        .addSizer(new AbsoluteWidthSizeConstraints(8))
        .and()
    .on(CellMatchers.column(1))
        .addSizer(new AbsoluteWidthSizeConstraints(28))
        .addWrapper(new DelimiterTextWrapper())
        .and()
    .on(CellMatchers.row(0))
        .addAligner(SimpleHorizontalAligner.center)
        .and()
    .addHeaderBorder(BorderStyle.fancy_light)
    .build();
```

This configuration right-aligns the first column, constrains the description column width, centers the first row, and draws a header border. Rules apply within each matcher's scope.

If multiple matchers match the same cell, configuration order and strategy type can affect the final result. Avoid attaching conflicting aligners or wrappers to the same cell. Prefer narrower, more specific matchers when formatting a small region.

## Rendering Tables Inside a Command

After configuring `Table`, call `render(totalAvailableWidth)` to get the formatted string. In Spring Shell 4.x, you can write this string using `CommandContext.outputWriter()`:

```java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.SimpleHorizontalAligner;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableModelBuilder;

@Component
class ReportCommands {

    @Command(name = "report list", description = "List reports")
    public void list(CommandContext context) {
        TableModel model = new TableModelBuilder<Object>()
            .addRow()
                .addValue("ID")
                .addValue("Report Name")
                .addValue("Record Count")
            .addRow()
                .addValue(101)
                .addValue("Monthly Revenue")
                .addValue(1250)
            .addRow()
                .addValue(102)
                .addValue("Inventory")
                .addValue(86)
            .build();

        Table table = new TableBuilder(model)
            .on(CellMatchers.column(0))
                .addAligner(SimpleHorizontalAligner.right)
                .and()
            .on(CellMatchers.column(2))
                .addAligner(SimpleHorizontalAligner.right)
                .and()
            .addHeaderBorder(BorderStyle.fancy_light)
            .build();

        context.outputWriter().println(table.render(80));
        context.outputWriter().flush();
    }
}
```

The example renders with a width of 80 characters. In a real application, choose a width suited to the terminal and content. When running in a non-terminal environment, use a configured width or provide CSV/JSON output instead of a visual table.

## Output Example

With the model and configuration above, the table renders approximately like this:

```text
┌────┬────────────────────┬─────────────┐
│  ID│ Report Name        │ Record Count│
├────┼────────────────────┼─────────────┤
│101 │ Monthly Revenue    │        1250 │
│102 │ Inventory          │          86 │
└────┴────────────────────┴─────────────┘
```

This is a layout illustration; exact spacing and column sizes depend on the sizing strategy, render width, and data content.

## Testing Table Formatting

Test both content and layout:

1. Verify row and column counts in `TableModel`.
2. Verify the header is the first row and has clear column names.
3. Verify numeric columns are right-aligned and descriptions are left-aligned or wrapped.
4. Check widths on narrow terminals and with long content.
5. Test `oldschool` borders on ASCII terminals and `fancy_light` borders on Unicode terminals.
6. Test `null` values, empty strings, and uneven rows if the source data may contain them.
7. Verify commands write tables through `CommandContext.outputWriter()` so test clients capture the output properly.

Example unit test checking the rendered string:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.jline.tui.table.ArrayTableModel;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;

class ReportTableTests {

    @Test
    void rendersHeaderAndRows() {
        var model = new ArrayTableModel(new Object[][] {
            {"ID", "Name"},
            {1, "Monthly report"}
        });

        Table table = new TableBuilder(model)
            .addHeaderBorder(BorderStyle.oldschool)
            .build();

        String output = table.render(60);

        assertThat(output)
            .contains("ID")
            .contains("Name")
            .contains("Monthly report");
    }
}
```

This unit test checks that the data and headers appear. For stricter layout verification, you can assert border lines or alignment, though avoid brittle exact-whitespace assertions if terminal widths can vary.

## Common Pitfalls

| Symptom | Cause | Fix |
| --- | --- | --- |
| `org.springframework.shell.table` imports fail to compile in 4.x | Table package moved to `org.springframework.shell.jline.tui.table`. | Update imports and add `spring-shell-jline`. |
| Table has no distinct header | Missing header row or `addHeaderBorder` not applied. | Put headers in the first row and configure a header border. |
| Numbers are hard to compare | Numeric columns are left-aligned. | Use `SimpleHorizontalAligner.right` on numeric columns. |
| Table overflows the terminal | Wide columns are unconstrained or set to no-wrap. | Use `AbsoluteWidthSizeConstraints` and an appropriate wrapper. |
| Words split mid-word | Wrapper does not use the expected delimiter. | Use `DelimiterTextWrapper` with the right delimiter. |
| Borders render as garbled characters | Terminal lacks Unicode box-drawing support or encoding mismatches. | Use `BorderStyle.oldschool`. |
| Header aligns just like data | No matcher configured for `row(0)`. | Add a dedicated aligner for the first row. |
| Column stays narrow even with spare terminal width | Fixed sizer is too small or width cap is too tight. | Adjust constraints and total render width. |
| Table layout breaks on multi-line content | Formatter/wrapper produces multiple lines or data contains newlines. | Review formatter and wrapper behavior before aligning. |

## Pre-Release Checklist

- [ ] Correct package and dependency used for the Spring Shell version.
- [ ] Model has consistent column counts across data rows.
- [ ] First row contains clear column headers.
- [ ] Numeric columns are right-aligned; text is aligned appropriately.
- [ ] Overall width fits the terminal.
- [ ] Long columns have appropriate sizing and wrapping strategies.
- [ ] Borders separate headers from data without cluttering the table.
- [ ] Tested on both Unicode terminals and ASCII environments if required.
- [ ] Output is rendered via `CommandContext.outputWriter()`.
- [ ] Tested with long, empty, and multi-line values.

## Key Takeaways

`TableModel` holds data; `TableBuilder` controls presentation. The first row is treated as the header by header-specific border methods. Use `CellMatchers` to target rows, columns, or cells, `SimpleHorizontalAligner` for alignment, `SizeConstraints` to bound widths, and `BorderStyle` to choose borders. In Spring Shell 4.x, the table API belongs to `org.springframework.shell.jline.tui.table` and the `spring-shell-jline` module; when rendering, pass available width to `Table.render(...)` and write the output through the command's output writer.

## References

- [Spring Shell 4.0.3 API — Table](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html): formatter, sizing, wrapping, alignment pipeline, and `render(int)` method.
- [Spring Shell 4.0.3 API — TableBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html): border and matcher configuration for tables.
- [Spring Shell 4.0.3 API — TableModelBuilder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModelBuilder.html): building models row by row and value by value.
- [Spring Shell 4.0.3 API — CellMatchers](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/CellMatchers.html): matching the whole table, rows, columns, cells, or data types.
- [Spring Shell 4.0.3 API — SimpleHorizontalAligner](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/SimpleHorizontalAligner.html): left, center, and right alignment.
- [Spring Shell 4.0.3 API — SizeConstraints](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/SizeConstraints.html): cell width calculation strategies.
- [Spring Shell 4.0.3 API — BorderStyle](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/BorderStyle.html): ASCII and Unicode border styles.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): table package moved to `org.springframework.shell.jline.tui.table` and `spring-shell-table` module merged into `spring-shell-jline`.
