# Wrapping, Truncating, or Paginating by Application Decision

A CLI table often needs to display data of widely varying lengths. Order IDs are short, customer names can be long, and descriptions or addresses may span multiple lines. If every column expands to fit its longest value, the table easily overflows the screen. If every value is cut to a single fixed limit, users may lose critical information.

Spring Shell 3.3 provides a table API in the `org.springframework.shell.table` package to format data within a terminal width. Applications can wrap lines by delimiter, enforce fixed column widths, or supply a custom `TextWrapper` to truncate content. For large datasets, pagination is an application- or service-layer decision: the table API accepts a `TableModel` to render, while the application decides which page and how many rows to fetch.

This lesson focuses on four strategies:

- **Wrapping:** preserves all content and displays it across multiple lines inside the same cell.
- **Truncating:** bounds width and replaces omitted text with an ellipsis or another indicator.
- **No-wrap:** keeps content on a single line; suitable only when a column has short values or the table has plenty of width.
- **Pagination:** fetches a slice of records per page, displays the current position, and lets users request the next page.

After this lesson, you will be able to:

- Understand Spring Shell Table's pipeline for formatting, sizing, wrapping, and alignment.
- Use `AutoSizeConstraints` and `DelimiterTextWrapper` to wrap lines at word boundaries.
- Target a column with `CellMatchers` and apply a dedicated strategy.
- Use `AbsoluteWidthSizeConstraints` to constrain column width.
- Use `NoWrapSizeConstraints` when lines must stay intact.
- Implement a custom `TextWrapper` to truncate text and append an ellipsis.
- Paginate data in the service layer and display the current page in a command.
- Choose sensible page sizes and handle empty or out-of-range pages.

> The examples use the Spring Shell 3.3.x table API. Do not confuse the legacy table API in `org.springframework.shell.table` with Spring Shell 4.x's table package.

## 1. What Steps Does Spring Shell Use to Format a Table?

`Table` is built from a `TableModel` containing raw data. When rendering, the framework applies strategies in order:

1. **Formatter:** converts values to text. For instance, numbers are formatted per locale or maps are turned into key-value lines.
2. **Size constraints:** computes appropriate widths for each cell/column based on data and total available width.
3. **Text wrapper:** wraps or crops content to match the calculated width.
4. **Aligner:** applies horizontal and vertical alignment so cells form a readable grid.

Each step can be customized per cell using `CellMatcher`. For example, a description column can wrap while an ID column stays on a single line or gets truncated.

~~~mermaid
flowchart TD
    A["TableModel: raw data"] --> B["Formatter"]
    B --> C["SizeConstraints"]
    C --> D["TextWrapper"]
    D --> E["Aligner"]
    E --> F["Table.render: table string"]
    G["CellMatcher"] -.-> B
    G -.-> C
    G -.-> D
    G -.-> E
~~~

By default, `TableBuilder` formats with `toString()`, attempts to use available width, wraps lines at spaces, and left-aligns. This is a reasonable choice for simple tables. When data includes wide columns or mixed value types, specify strategies for columns that need different handling.

## 2. Choosing a Strategy by Data Type

| Data | Typically suitable strategy | Reason |
|---|---|---|
| Descriptions, notes, addresses | Wrap | Users need to read the entire text |
| IDs, order codes, transaction IDs | No-wrap or truncate | Values must be recognized quickly and should not split arbitrarily |
| Long URLs, reference tokens | Truncate or display separately | A long unspaced string can blow out column width |
| Timestamps, statuses, quantities | No-wrap | Values are short with stable length |
| Lists of hundreds or thousands of rows | Pagination | Keeps output concise and reduces query volume |
| Structured multi-line content | Custom wrap | Needs to preserve line boundaries or custom delimiters |

Consider how important the hidden portion is. Descriptions can wrap across lines; if an identifier is truncated, provide a way to view the full value, such as `customer show --id ...`. For data that must be copied verbatim, never show only a truncated string.

## 3. Wrapping at Word Boundaries with DelimiterTextWrapper

`DelimiterTextWrapper` implements `TextWrapper` and breaks content at word boundaries. By default, the delimiter is a space. You can pass another character if the content uses a suitable separator convention.

Example data:

~~~text
ID    Name      Description
101   Hoa       Customer subscribed to the enterprise plan and needs initial data import support
102   Minh      Awaiting payment confirmation
~~~

When the description column width is constrained, content can wrap across multiple lines instead of stretching the whole table:

~~~text
+-----+------+--------------------------------+
| ID  | Name | Description                    |
+-----+------+--------------------------------+
| 101 | Hoa  | Customer subscribed to the     |
|     |      | enterprise plan and needs      |
|     |      | initial data import support    |
| 102 | Minh | Awaiting payment confirmation  |
+-----+------+--------------------------------+
~~~

Example configuring one column:

~~~java
import org.springframework.shell.table.AbsoluteWidthSizeConstraints;
import org.springframework.shell.table.ArrayTableModel;
import org.springframework.shell.table.CellMatchers;
import org.springframework.shell.table.DelimiterTextWrapper;
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;

Object[][] rows = {
        {"ID", "Name", "Description"},
        {"101", "Hoa",
                "Customer subscribed to the enterprise plan and needs initial data import support"},
        {"102", "Minh", "Awaiting payment confirmation"}
};

TableBuilder builder = new TableBuilder(new ArrayTableModel(rows));

builder.on(CellMatchers.column(2))
        .addSizer(new AbsoluteWidthSizeConstraints(30))
        .addWrapper(new DelimiterTextWrapper())
        .and();

Table table = builder.build();
String rendered = table.render(70);
~~~

Column indices in the example start at 0: column 0 is ID, column 1 is Name, and column 2 is Description. `AbsoluteWidthSizeConstraints(30)` sets the description column width to 30 characters; `DelimiterTextWrapper` wraps text on spaces and returns lines padded to the full width.

`Table.render(70)` requests rendering within a total width of 70. The application should read the actual terminal width or pick a limit appropriate for the runtime environment; passing a width wider than the terminal can still overflow the screen.

### Wrapping on Other Delimiters

For hyphenated content, you can configure:

~~~java
new DelimiterTextWrapper('-')
~~~

This is useful for codes or hyphen-structured strings. Choose a delimiter where breaking does not obscure the data's meaning. Avoid arbitrarily splitting identifiers that users need to copy intact.

### Limitations of Word Wrapping

`DelimiterTextWrapper` splits at word boundaries. A token without spaces, such as a long URL or hash, may not wrap like normal prose. For such content, choose an appropriate delimiter, truncate with a custom wrapper, or show full details in a separate command.

## 4. Selecting Cells or Columns with CellMatchers

`CellMatchers` provides common matchers:

| Matcher | Scope |
|---|---|
| `CellMatchers.table()` | All cells |
| `CellMatchers.column(2)` | Every cell in column index 2 |
| `CellMatchers.row(0)` | Every cell in row index 0 |
| `CellMatchers.at(1, 2)` | Single cell at row 1, column 2 |
| `CellMatchers.ofType(String.class)` | Cells whose values belong to the specified type |

Example: keep the header row at its natural width while constraining the description column:

~~~java
TableBuilder builder = new TableBuilder(new ArrayTableModel(rows));

builder.on(CellMatchers.column(2))
        .addSizer(new AbsoluteWidthSizeConstraints(30))
        .addWrapper(new DelimiterTextWrapper())
        .and();

builder.on(CellMatchers.row(0))
        .addSizer(new NoWrapSizeConstraints())
        .and();
~~~

A matcher can be used to attach a formatter, sizer, wrapper, or aligner. When multiple matchers apply to the same cell, verify the order and compatibility of the strategies. For example, a wrapper may split text into multiple lines while the aligner controls how those lines are positioned inside the cell.

## 5. Preventing Line Wrapping with NoWrapSizeConstraints

`NoWrapSizeConstraints` calculates width from the cell's longest line. This strategy preserves a single line without trying to squeeze the column by breaking at spaces.

Example:

~~~java
builder.on(CellMatchers.column(0))
        .addSizer(new NoWrapSizeConstraints())
        .and();
~~~

No-wrap works well for columns with short, consistent values such as statuses, short codes, or quantities. If the column contains long strings, its natural width can make the whole table wider than the terminal.

`NoWrapSizeConstraints` is a sizing strategy; it is not a pagination mechanism and does not truncate content on its own. To cap width without wrapping lines, pair a fixed width with a truncating `TextWrapper`.

## 6. Truncating with Fixed Width and a Custom TextWrapper

Spring Shell provides the `TextWrapper` interface to customize how text wraps or truncates to cell width. Among built-in wrappers in the 3.3 table package, `DelimiterTextWrapper` splits on word boundaries and `KeyValueTextWrapper` supports key-value formatting. If you want ellipses, implement a custom wrapper.

The following example truncates each line to the column width and appends `...`. It uses ASCII strings so measuring with `String.length()` stays straightforward:

~~~java
import java.util.Arrays;
import org.springframework.shell.table.TextWrapper;

public class EllipsisTextWrapper implements TextWrapper {

    @Override
    public String[] wrap(String[] original, int columnWidth) {
        if (columnWidth < 1) {
            throw new IllegalArgumentException("columnWidth must be greater than 0.");
        }

        return Arrays.stream(original)
                .map(line -> {
                    String value = line == null ? "" : line;
                    if (value.length() > columnWidth) {
                        value = columnWidth <= 3
                                ? value.substring(0, columnWidth)
                                : value.substring(0, columnWidth - 3) + "...";
                    }
                    return value + " ".repeat(columnWidth - value.length());
                })
                .toArray(String[]::new);
    }
}
~~~

Applying the wrapper:

~~~java
builder.on(CellMatchers.column(1))
        .addSizer(new AbsoluteWidthSizeConstraints(18))
        .addWrapper(new EllipsisTextWrapper())
        .and();
~~~

`AbsoluteWidthSizeConstraints(18)` allocates a width of 18 to the column; the wrapper keeps every line at that exact width and replaces excess text with `...`. This example demonstrates a simple truncation policy; in real applications, you can customize the ellipsis or add a way to display the full value.

### Notes on Unicode and Terminal Width

`String.length()` counts UTF-16 code units, not terminal display columns. Combining accents, emoji, East Asian characters, and double-width characters can cause length-based slicing to diverge from visual width. The code above is meant for ASCII illustration. For Vietnamese or Unicode text in general, measure terminal display width and slice at code point/grapheme boundaries; never cut inside a surrogate pair or combining character sequence.

If exact values matter, show enough of the value to identify it and provide a detail command to view the full content.

## 7. Comparing Wrap, Truncate, and No-Wrap

| Strategy | Preserves full content? | Keeps one line? | Main risk |
|---|---:|---:|---|
| Wrap | Yes | No | Taller table; users read across multiple lines |
| Truncate | No | Yes | Content is hidden; requires a way to inspect full values |
| No-wrap | Yes | Yes | Long columns can overflow table width |

You can mix strategies within the same table:

- ID: truncate or no-wrap if length is bounded.
- Name: wrap or truncate depending on display needs.
- Description: wrap to preserve full content.
- Status: no-wrap.
- Path: truncate, paired with a `file show --path ...` command to view the full path.

Avoid using wrap for every column. A prose description breaks cleanly at spaces, whereas an ID or URL split mid-string is hard to copy and recognize.

## 8. Pagination Is the Application's Responsibility

Spring Shell 3.3's table API focuses on data modeling and width-constrained rendering. `TableModel` supplies row counts, column counts, and cell values; `Table.render(width)` builds the table string. The API does not choose the active data page, query a database by offset, or provide next-page controls.

The application must select the page before constructing `TableModel`:

~~~mermaid
flowchart TD
    A["User invokes orders --page 0 --size 20"] --> B["Command validates page and size"]
    B --> C["Service queries data for the page"]
    C --> D["Returns items and totalElements"]
    D --> E["Build TableModel from items"]
    E --> F["Render table"]
    F --> G["Display current page and total pages"]
    G --> H["User requests next page"]
    H --> A
~~~

Example commands:

~~~text
orders list --page 0 --size 20
orders list --page 1 --size 20
orders list --page 2 --size 20
~~~

In this example, `page` starts at 0. Page 0 holds the first items, and page 1 holds the next batch. Document this convention clearly in command help so users do not confuse it with 1-based page numbering.

### Bounding Page Size

Do not let users request an arbitrary page size. For example:

- Default 20 rows.
- Minimum 1 row.
- Maximum 100 rows.

These bounds protect query latency and output size. Exact limits depend on row width, data-fetching cost, and the terminal environment.

## 9. Paginating in the Service Instead of Loading Everything

For small in-memory lists, an application can use `subList` to slice the list. For large tables, pass `page` and `size` down to the service and let the database return only the rows needed for display. Never load tens of thousands of records into the JVM just to slice out 20 rows.

A simple service contract:

~~~java
import java.util.List;

public record PageResult<T>(
        List<T> items,
        long totalElements,
        int page,
        int size) {

    public long totalPages() {
        return totalElements == 0
                ? 0
                : totalElements / size + (totalElements % size == 0 ? 0 : 1);
    }
}
~~~

Service:

~~~java
public interface OrderQueryService {
    PageResult<Order> findOrders(int page, int size);
}
~~~

The service queries the database using offset/limit or a cursor mechanism, then returns just the page's rows along with the total matching record count.

The command validates inputs and displays page metadata:

~~~java
@ShellMethod(key = "orders list", value = "List orders by page.")
public String list(
        @ShellOption(value = "--page", defaultValue = "0") int page,
        @ShellOption(value = "--size", defaultValue = "20") int size) {

    if (page < 0) {
        throw new IllegalArgumentException("page must be greater than or equal to 0.");
    }
    if (size < 1 || size > 100) {
        throw new IllegalArgumentException("size must be between 1 and 100.");
    }

    PageResult<Order> result = orderService.findOrders(page, size);
    String table = orderTableRenderer.render(result.items());
    if (result.totalElements() == 0) {
        return "No matching orders found.";
    }
    if (result.items().isEmpty()) {
        return "Requested page exceeds the last page. Total pages: "
                + result.totalPages();
    }

    return table + System.lineSeparator()
            + "Page " + (result.page() + 1)
            + " / " + result.totalPages()
            + " — total " + result.totalElements() + " orders";
}
~~~

`orderTableRenderer` builds the table from the current page's item list. When `totalElements` is 0, return a no-data message; when `page` exceeds the last page, return an empty-page notice with the total page count or ask the user to choose a valid page.

### Offset Pagination and Cursor Pagination

Offset pagination works well for typical lists and lets users jump directly to page N. For very large or rapidly changing datasets, high offsets can become expensive and rows may shift between queries.

Cursor pagination uses a stable key, such as `createdAt` combined with `id`, to fetch records after the previous page's last item. It suits continuous streams or large tables, though it usually does not support jumping straight to page N. Commands can accept `--after <cursor>` or return the next cursor to the user.

Choose the approach based on how users browse data. Do not assume pagination must always use offset/limit if the dataset is huge or changes frequently.

## 10. Interactive Pagination and Scripting

In an interactive shell, you can design an `orders browse` command that prints one page at a time and prompts the user:

~~~text
Page 1 / 8
Showing 20 orders

[n] Next page  [p] Previous page  [q] Quit
~~~

For commands run non-interactively or invoked by scripts, never wait for keystrokes. Accept `page` and `size` via options and return that exact page's result. This is straightforward to automate:

~~~text
orders list --page 0 --size 50
orders list --page 1 --size 50
~~~

If users need to export the entire dataset, provide a dedicated export command writing CSV/JSON or an output file. Never force users to pass a huge page size just to retrieve all results in one call.

## 11. Handling Wide Tables and Long Values

Even with proper wrapping or truncation, the sum of all column widths plus borders can still exceed terminal width. Ways to reduce overall width include:

- Removing less important columns from the default table.
- Showing only columns needed for the current task.
- Shortening header names while keeping labels clear.
- Setting fixed widths for wide columns with appropriate wrapping/truncation.
- Offering a `--columns` option if users need to choose columns.
- Providing a `show` command to inspect a single record in detail.

Do not cram every entity attribute into a single table. List tables support quick comparison; detail views or dedicated commands handle long content.

## 12. Common Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| One column makes the table too wide | Using no-wrap or auto-sizing to the longest value | Set a width, wrap, or truncate that column |
| Descriptions split mid-word | Wrong wrapper or character-based slicing | Use `DelimiterTextWrapper` with spaces |
| URL does not wrap | URL contains no spaces | Use another delimiter, a truncating wrapper, or a detail command |
| Table overflows even though each column is bounded | Total width of columns, borders, and padding exceeds terminal | Reduce column count or recalculate total width |
| Ellipsis misaligns columns | Wrapper does not return lines of exact `columnWidth` | Follow the `TextWrapper.wrap()` contract and pad spaces |
| Vietnamese characters/emoji cut incorrectly | `String.length()` differs from terminal display width | Slice by display width and code point/grapheme boundaries |
| Command loads too many records | Paginating after loading the full list | Push page/size down to the repository or use a cursor |
| Last page unexpectedly appears empty | Page index exceeds total pages or data changed | Check total pages and handle out-of-range pages |
| Duplicate or missing rows across pages | Unstable sort order when using offset | Sort by a unique tie-breaker key or use a cursor |
| Script hangs waiting for page input | Command uses an interactive prompt | Accept page/size via options in non-interactive mode |

## 13. Selection Checklist

- Determine whether users need to read full text or only scan/identify values quickly.
- Use wrapping for descriptions and word-breakable text.
- Use no-wrap for short, fixed-length columns.
- Use truncation for long IDs/URLs when a detail view exists.
- Bound column widths with `AbsoluteWidthSizeConstraints` when needed.
- Use `CellMatchers` to apply tailored strategies per column or cell.
- Ensure custom wrappers return lines matching the exact contract width.
- Include borders and padding when budgeting total width.
- Push pagination down to the service/database for large datasets.
- Enforce page size limits and handle empty or out-of-range pages.
- Use deterministic sorting when paginating.
- Provide a full-dataset export path if users process data outside the terminal.
- Verify Unicode and display width on target terminals.

## 14. Practice Exercise

Create an `orders list` command that displays a list of orders:

1. Start with columns for ID, customer, status, and description.
2. Use `ArrayTableModel` and `TableBuilder` to build the table.
3. Configure the description column to 30 characters wide with `DelimiterTextWrapper`.
4. Configure the ID column to 14 characters wide with a `TextWrapper` that truncates with an ellipsis.
5. Try `NoWrapSizeConstraints` on the status column and observe what happens when values are longer than expected.
6. Add `--page` defaulting to 0 and `--size` defaulting to 20, capped at a maximum size of 100.
7. Push `page`/`size` down to the service so the database returns only rows for the requested page.
8. Display the current page number, total pages, and total order count.
9. Test empty data, a partially filled last page, and an out-of-range page.
10. Run the command in the interactive shell and via a script to verify no prompt blocks automation.
11. Test data with Vietnamese diacritics, emoji, and long URLs; note what needs display-width handling.

When finished, explain why wrap, truncate, and pagination are three distinct decisions, and why pagination should be applied before constructing `TableModel`.

## References

- [Spring Shell 3.3 – Package org.springframework.shell.table](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/package-summary.html): components for building and rendering tables.
- [Spring Shell 3.3 – TableBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/TableBuilder.html): configuring formatters, sizers, wrappers, aligners, and borders.
- [Spring Shell 3.3 – Table API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/Table.html): rendering tables to a total width.
- [Spring Shell 3.3 – TextWrapper API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/TextWrapper.html): contract for wrapping or cropping content to cell width.
- [Spring Shell 3.3 – DelimiterTextWrapper API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/DelimiterTextWrapper.html): wrapping lines at word boundaries or a specified delimiter.
- [Spring Shell 3.3 – SizeConstraints API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/SizeConstraints.html): column size calculation strategies.
- [Spring Shell 3.3 – AutoSizeConstraints API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/AutoSizeConstraints.html): automatic width calculation using space boundaries.
- [Spring Shell 3.3 – AbsoluteWidthSizeConstraints API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/AbsoluteWidthSizeConstraints.html): fixed character width constraint.
- [Spring Shell 3.3 – NoWrapSizeConstraints API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/NoWrapSizeConstraints.html): sizing width to the longest line.
- [Spring Shell 3.3 – CellMatchers API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/CellMatchers.html): targeting cells, rows, columns, or data types for customization.
- [Spring Shell 3.3 – TableModel API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/TableModel.html): data contract used by the table when rendering.
