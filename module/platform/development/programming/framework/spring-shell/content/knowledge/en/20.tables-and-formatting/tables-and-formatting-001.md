# When to Use Text Tables for CLI Output

A CLI command often returns a list of records, task statuses, or query results. A text table is an appropriate presentation when users need to compare multiple records that share the same fields, such as project ID, name, status, and update timestamp. Aligned columns help the eye scan data quickly and spot differences between rows.

However, a table is not a good format for every result. A single value, a long descriptive paragraph, nested structures, or data meant to be piped to another program are usually better suited to short text, key-value pairs, JSON, or CSV. Choose the display format based on the reader and the intended use of the output.

## 1. What Problems Do Text Tables Solve?

Text tables arrange records with the same structure into rows and attributes into columns. Users can:

- Quickly scan a list and find a record by ID or name.
- Compare fields of the same type across multiple records.
- Recognize differences in status, quantity, time, or severity.
- Read results directly in the terminal without opening another tool.

For example, the `project list` command can display:

```text
+------+-----------+----------+---------------------+
| ID   | Project   | Status   | Updated             |
+------+-----------+----------+---------------------+
| P101 | catalog   | READY    | 2026-11-26 09:10:00 |
| P102 | checkout  | BUILDING | 2026-11-26 09:12:30 |
| P103 | inventory | FAILED   | 2026-11-26 09:14:05 |
+------+-----------+----------+---------------------+
3 projects
```

Each row is a project; each column keeps the same meaning across all rows. An operator can glance at the Status column to find failing projects without reading three separate descriptive paragraphs.

## 2. When Should You Choose a Table?

Use a table when most of the following conditions hold:

1. The result contains multiple records with the same structure.
2. The reader needs to compare attributes across rows or down columns.
3. The number of columns can be kept moderate.
4. Each cell's content is short or can be truncated without losing meaning.
5. The reader primarily views the output directly in a terminal.

Commonly suitable scenarios:

| Command | Data | Why a table helps |
| --- | --- | --- |
| `user list` | ID, name, role, status | Easy to compare accounts and find statuses |
| `job list` | Job ID, type, status, start time | Easy to spot running or failed jobs |
| `project list` | ID, name, branch, build version | Records share the same fields |
| `cache stats` | Cache name, entry count, hit rate, size | Easy to compare metrics across caches |
| `config profiles` | Profile, config source, active status | Easy to see which profile is active |
| `test results` | Suite name, passed, failed, skipped, duration | Easy to compare test results |

Tables are especially useful for ordered lists or aggregated results. If users need to locate a specific row, sort by a useful field such as name, time, or status; do not rely on an accidental database order.

## 3. When Should You Avoid a Table?

Do not choose a table just because data can be split into multiple fields. Use a different presentation when a table structure makes the output harder to read:

| Scenario | Better presentation | Reason |
| --- | --- | --- |
| A single result such as `Build succeeded` | A short sentence | There are not multiple rows to compare |
| A configuration with a few attributes | Key-value format | Each attribute may have a long value and a different type |
| Log snippets or multi-line descriptions | Multi-line text | Free-form text should not be forced into table cells |
| Nested JSON or complex objects | Indented JSON | Preserves structure and nested relationships |
| Data to be piped into `jq`, `awk`, or another program | JSON or CSV | Bordered tables with padding whitespace are not a data protocol |
| Thousands of records | Pagination, filtering, or file export | Printing the entire table makes the terminal hard to use |
| Too many columns or very long values | Column selection, detail view by ID | The table overflows width or wraps excessively |

For example, a `system status` command returning a single object is usually easier to read in this form:

```text
Application : inventory-api
Environment : staging
Version     : 2.8.1
Health      : UP
Uptime      : 3 days, 4 hours
```

If returning a simple message, use a direct sentence:

```text
Created backup archive backup-2026-11-26.zip
```

Do not build a table with just one data row and two columns when a key-value layout or plain sentence is clearer.

## 4. Choosing Table, Key-Value, JSON, or CSV

Different formats serve different readers:

| Format | Primary reader | Strengths | Limitations |
| --- | --- | --- | --- |
| Text table | Terminal operators | Easy to scan and compare records | Not suitable for automated parsing |
| Key-value | Readers of a single config or object | Easy to read fields with long values | Less intuitive for comparing many records |
| JSON | Programs, scripts, APIs, and users needing full structure | Preserves data types and nested structure | Verbose and harder to scan visually with many fields |
| CSV | Spreadsheets and data tools | Easy to import into Excel or data tools | Does not represent nested structures well; requires comma and quote escaping |
| Plain text | Readers of messages or logs | Compact, easy to log and search | Hard to compare structured records |

If a command serves both terminal users and automation, support an explicit format option, for example:

```text
project list --format table
project list --format json
project list --format csv
```

You can set `table` as the default for interactive runs and ask automation callers to specify `json` or `csv`. Whatever default you choose, document the formats in help output and keep them stable so scripts do not have to guess.

Do not use bordered tables as a data interchange format. Whitespace can change depending on terminal width, content, and formatter version; ANSI colors or Unicode characters can also break downstream parsers.

## 5. Choosing Columns That Add Value for Readers

A good table keeps only the columns that support the next decision or action. For `project list`, the columns `ID`, `Name`, `Status`, and `Updated` may be enough. Fields like long descriptions, detailed configurations, stack traces, and file contents should be viewed with another command.

For example:

```text
project list
project show --id P103
project logs --id P103
```

`project list` gives an overview; `project show` provides detailed information; `project logs` returns long content. This separation keeps the table from having to hold the entire domain model.

When choosing columns:

- Put easy-to-use identifiers first so readers can pass them to detail commands.
- Use short but meaningful column headers; avoid obscure internal names.
- Use one column for one concept; do not combine unrelated values into the same cell.
- Place status or key outcomes in an easy-to-scan position.
- Keep column order consistent across command invocations.
- Never display sensitive data such as tokens, passwords, or secret keys.

If there are many attributes, provide a column-selection option or a detail command. Avoid adding a column merely because the property exists on the entity.

## 6. Keeping Tables Within Terminal Width

A terminal has finite width. A table with 12 columns, each 30 characters wide, is usually unreadable in a standard terminal window. Spring Shell includes mechanisms for column sizing, content wrapping, and alignment; `Table.render` takes the available width when rendering.

Follow these guidelines:

- Limit the number of columns shown by default.
- Set sensible widths for IDs, statuses, counts, and timestamps.
- Truncate long descriptions with an ellipsis when full details are accessible via a detail command.
- Wrap text only when continuation lines remain clearly identifiable as belonging to the same cell.
- Do not let URLs, hashes, or unbreakable strings expand the table excessively.
- Test on both narrow and wide terminals, such as 80 and 120 columns.

Spring Shell's `TableBuilder` provides sizing and wrapping strategies. By default, the formatter converts values with `toString()`, sizing uses the available width and can split lines on whitespace, the text wrapper wraps at spaces, and the aligner left-aligns text. If data contains long strings without spaces, these defaults may fail to produce a compact table; truncate the data or configure an appropriate sizer and wrapper.

Do not truncate IDs, statuses, or metrics in a way that destroys identifiability. If a value must be shortened, keep enough to distinguish it and provide a command to inspect the full value.

## 7. Aligning and Formatting Each Data Type

Columns with different data types should be presented differently:

| Data type | Recommended presentation |
| --- | --- |
| Names, short descriptions | Left-aligned |
| Counts, percentages, sizes | Right-aligned or decimal-aligned |
| Dates and times | Use one consistent format, specifying time zone when needed |
| Booleans | Use clear labels such as `Yes/No` or `Enabled/Disabled` |
| Status enums | Use short, consistent, color-independent labels |
| Missing values | Use `-` or `N/A`; distinguish from `0` |

Do not rely on color alone to convey status. Users may run a terminal without color support, redirect output to a file, or use assistive tools. Display `FAILED`, `READY`, `DISABLED`, or equivalent text labels; color should only be a supplemental signal.

For dates and times, pick one clear time zone and format. If records come from multiple regions, show the offset or normalize to UTC to avoid misinterpretation. For numeric metrics, state the unit in the header or value, such as `Size (MB)` and `Duration (ms)`.

## 8. Building Tables with Spring Shell 4.x

Spring Shell 4.x provides `TableModel`, `ArrayTableModel`, `BeanListTableModel`, `TableBuilder`, and `Table`. `TableModel` describes the number of rows, number of columns, and value in each cell; `TableBuilder` applies formatters, sizing, wrapping, alignment, and borders; `Table.render(totalAvailableWidth)` produces the rendered string.

The following example builds a projects table. The first row in the array is the header:

```java
import org.springframework.shell.jline.tui.table.ArrayTableModel;
import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    @Command(name = "project list", description = "List projects.")
    public String list() {
        Object[][] rows = {
            {"ID", "Name", "Status", "Size"},
            {"P101", "catalog", "READY", "12 MB"},
            {"P102", "checkout", "BUILDING", "18 MB"},
            {"P103", "inventory", "FAILED", "9 MB"}
        };

        TableModel model = new ArrayTableModel(rows);
        Table table = new TableBuilder(model)
                .addHeaderBorder(BorderStyle.oldschool)
                .build();

        return table.render(100);
    }
}
```

In this example, `ArrayTableModel` accepts a row-major array. `addHeaderBorder` draws an outer border and emphasizes the first row. `oldschool` uses plain ASCII characters, suitable for terminals with limited Unicode support. If the terminal renders box-drawing characters reliably, you can choose `BorderStyle.fancy_light` for Unicode borders.

The width `100` in the example is illustrative. In a real application, obtain the terminal width or a configured cap and pass it to `render`. If the command can run in environments without a real terminal, choose a fallback width and test output in non-interactive mode.

When data is a list of beans, `BeanListTableModel` lets you select which properties to display and in what order. This is useful when an entity has many attributes but the table should show only a few columns:

```java
import org.springframework.shell.jline.tui.table.BeanListTableModel;
import org.springframework.shell.jline.tui.table.TableModel;

TableModel model = new BeanListTableModel<>(
        projects,
        "id",
        "name",
        "status"
);
```

Select only properties that are meaningful to the reader. Do not include every entity field in the table by default.

## 9. Table API Package Differences Between 3.x and 4.x

The table API changed packages across major versions:

| Component | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| `Table` | `org.springframework.shell.table.Table` | `org.springframework.shell.jline.tui.table.Table` |
| `TableModel` | `org.springframework.shell.table.TableModel` | `org.springframework.shell.jline.tui.table.TableModel` |
| `ArrayTableModel` | `org.springframework.shell.table.ArrayTableModel` | `org.springframework.shell.jline.tui.table.ArrayTableModel` |
| `BeanListTableModel` | `org.springframework.shell.table.BeanListTableModel` | `org.springframework.shell.jline.tui.table.BeanListTableModel` |
| `TableBuilder` | `org.springframework.shell.table.TableBuilder` | `org.springframework.shell.jline.tui.table.TableBuilder` |
| `BorderStyle` | `org.springframework.shell.table.BorderStyle` | `org.springframework.shell.jline.tui.table.BorderStyle` |

In Spring Shell 3.3/3.4, these classes belong to `org.springframework.shell.table`. In Spring Shell 4.x, they moved to `org.springframework.shell.jline.tui.table`. When upgrading, update imports and check the dependency providing the JLine/TUI module; do not mix table classes from both packages in the same code.

Choosing column contents, widths, truncation, and human-friendly formatting remains a command design decision regardless of whether you use the 3.x or 4.x package.

## 10. Empty Tables, Pagination, and Large Results

A table with zero data rows should not print just headers and borders. Display a meaningful empty state:

```text
No projects matched the current filter.
```

For large lists, do not load and render every record just to build a table. Provide:

- `--limit` to cap the number of rows.
- `--page` or `--offset` to view subsequent pages.
- `--sort` to sort by a supported field.
- `--filter` to narrow down the records to read.
- `--format json` or `--format csv` to export full datasets when needed.

For example:

```text
project list --status FAILED --limit 20
project list --sort updatedAt --direction desc --limit 20
project list --format csv
```

When pagination is used, display the total record count or page position if the backend provides it. Do not compute totals by loading all records if doing so slows down the command or consumes excessive memory.

## 11. Ensuring Tables Do Not Break Automation

Tabular output is meant for humans. If a script invokes a command and parses the output by splitting columns on `|`, changes in width, borders, colors, or cell content will easily break the script.

For commands used in CI/CD or scripts:

- Provide a machine-readable format such as JSON or CSV.
- Document format options and the output schema.
- Do not mix progress messages into stdout when stdout carries structured data.
- Send diagnostics to stderr or a logger according to the application's conventions.
- Keep field names, CSV column order, data types, and null representation stable.
- Test output with data containing commas, quotes, newlines, Unicode, and null values.

CSV must be properly escaped: fields containing commas, quotes, or newlines need to be enclosed in double quotes, with internal double quotes doubled. JSON should preserve numbers and booleans with their native types instead of converting everything to strings.

A good approach is to share the same domain data source and use separate renderers:

```java
return switch (format) {
    case "table" -> renderTable(projects);
    case "json" -> renderJson(projects);
    case "csv" -> renderCsv(projects);
    default -> throw new IllegalArgumentException(
            "Format must be table, json, or csv"
    );
};
```

This pseudocode illustrates renderer branching; JSON/CSV serialization should use an appropriate library and escaping rules. Never take a rendered table and try to parse it back into JSON or CSV.

## 12. Testing Table Readability

Output tests should do more than verify that a command returns the right number of rows. Also test how the table renders when content varies:

- Empty list with zero rows.
- One row and multiple rows.
- Long names, long IDs, or strings without spaces.
- Null values, `0`, and empty strings.
- Accented Vietnamese characters and Unicode characters.
- Narrow and wide terminals.
- Text-based status representation when color is disabled.
- Data containing special characters in CSV/JSON export.
- Tables with many underlying records rendering only the limited number of rows.

Spring Shell provides terminal width configuration for `@ShellTest`; you can set different widths to catch overflowing tables or unreadable wrapping. For example:

```java
@ShellTest(properties = {
    "spring.shell.test.terminal-width=80",
    "spring.shell.test.terminal-height=24"
})
class ProjectCommandsTests {
    // Verify command output in an 80-column terminal.
}
```

Beyond automated tests, inspect actual output on the Windows, macOS, or Linux terminals your application supports. Terminal emulators can differ in how they measure Unicode character widths and render box-drawing characters.

## 13. Text Table Checklist

- Use a table when there are multiple identically structured records that users need to compare.
- Choose a moderate number of columns with short, clear headers.
- Place IDs in an easy-to-find position so detail commands can reuse them.
- Keep column order and status representations stable.
- Align numbers, units, and timestamps consistently.
- Do not rely on color alone to convey status.
- Control width, wrapping, and truncation of long content.
- Display a clear message when there is no data.
- Paginate or filter large datasets before rendering.
- Use JSON/CSV for machine-readable output.
- Separate table renderers from business data.
- Test Unicode, terminal width, empty output, and automation modes.

## References

- [Spring Shell — Project features](https://spring.io/projects/spring-shell/)
- [Spring Shell 3.3 — Table package](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/package-summary.html)
- [Spring Shell 3.3 — TableBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/TableBuilder.html)
- [Spring Shell 3.3 — TableModel API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/TableModel.html)
- [Spring Shell 4.0.3 — Table API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html)
- [Spring Shell 4.0.3 — TableBuilder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html)
- [Spring Shell 4.0.3 — BeanListTableModel API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/BeanListTableModel.html)
- [Spring Shell 3.4 — Testing Settings](https://docs.spring.io/spring-shell/reference/3.4/testing/settings.html)
