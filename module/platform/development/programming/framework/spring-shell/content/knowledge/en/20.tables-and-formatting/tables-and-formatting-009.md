# Separating Readable Tables from Structured Data Export Formats

A command may need to display a list for someone looking at a terminal while also providing data to a script or external system. Both needs share the same dataset yet require different representations:

- **Terminal tables** prioritize readability: column headers, alignment, borders, line wrapping, and fitting screen width.
- **JSON or CSV** prioritizes structural stability: field names, data types, escaping rules, and parseability by other programs.

Never take an already-formatted table string and try to parse it into JSON or CSV. Keep data in structured form, then select the appropriate presenter for the intended consumer.

This lesson uses Spring Shell 4.0.4 as the primary baseline while noting table API differences between the 3.3 and 4.x lines.

## 1. Why Separate Data from Presentation?

Suppose a `project list` command returns a list of projects:

| ID | Name | Status |
|---:|---|---|
| 101 | billing | ACTIVE |
| 102 | inventory | PAUSED |
| 103 | customer-portal | ACTIVE |

The table above is pleasant for human reading. However, if a pipeline needs the project list to generate a report, it needs structured data such as:

JSON:

```json
[
  {
    "id": 101,
    "name": "billing",
    "status": "ACTIVE"
  },
  {
    "id": 102,
    "name": "inventory",
    "status": "PAUSED"
  },
  {
    "id": 103,
    "name": "customer-portal",
    "status": "ACTIVE"
  }
]
```

CSV:

```csv
id,name,status
101,billing,ACTIVE
102,inventory,PAUSED
103,customer-portal,ACTIVE
```

If the command returns only a string containing `|`, spaces, and borders, scripts must parse presentation characters. That breaks easily whenever terminal width, column names, or border styles change.

Maintain three layers of responsibility:

1. **Data source:** queries and returns typed objects.
2. **Presenter:** transforms data into a table for the terminal.
3. **Serializer:** transforms data into JSON or CSV for storage and interchange.

One dataset can have multiple representations without changing query logic.

## 2. Keeping Data in Structured Form

Example DTO shared across export paths:

```java
public record ProjectRow(
    long id,
    String name,
    String status
) {
}
```

Application service returning data:

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class ProjectQueryService {

    public List<ProjectRow> findAll() {
        return List.of(
            new ProjectRow(101, "billing", "ACTIVE"),
            new ProjectRow(102, "inventory", "PAUSED"),
            new ProjectRow(103, "customer-portal", "ACTIVE")
        );
    }
}
```

This DTO contains no border characters, alignment padding, or ANSI color sequences. `id` remains an integer; name and status remain plain text fields.

Avoid pre-formatting data from the start into strings like:

```java
String row = String.format(
    "%-8s %-24s %-12s",
    project.id(),
    project.name(),
    project.status()
);
```

If that string becomes the source data, a JSON exporter no longer knows that `id` was originally a number or that status is a separate field. Keeping a typed DTO or domain projection lets each exporter choose the right representation.

For complex data, create a dedicated export DTO to publish a stable JSON/CSV contract. You do not have to serialize full domain entities directly, as entities may hold internal relationships or fields that should not be exposed.

## 3. Building Terminal Tables with TableModel and TableBuilder

Spring Shell provides an ASCII-capable table API for displaying columnar data. The two foundational pieces are:

- `TableModel`: describes row count, column count, and the value at each cell.
- `TableBuilder`: builds a `Table` from the model while configuring borders, alignment, sizing, and wrapping.

In Spring Shell 4.x, the table API belongs to the `org.springframework.shell.jline.tui.table` package and `spring-shell-jline` module. The example below uses the 4.x API:

```java
import java.util.List;

import org.springframework.shell.jline.tui.table.BorderStyle;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;
import org.springframework.shell.jline.tui.table.TableModelBuilder;

public class ProjectTableRenderer {

    public Table render(List<ProjectRow> projects) {
        TableModelBuilder<String> modelBuilder =
            new TableModelBuilder<>();

        modelBuilder
            .addRow()
            .addValue("ID")
            .addValue("Name")
            .addValue("Status");

        for (ProjectRow project : projects) {
            modelBuilder
                .addRow()
                .addValue(Long.toString(project.id()))
                .addValue(project.name())
                .addValue(project.status());
        }

        TableModel model = modelBuilder.build();

        return new TableBuilder(model)
            .addHeaderBorder(BorderStyle.fancy_light)
            .build();
    }
}
```

`TableModelBuilder` appends a row via `addRow()` and adds values to the current row via `addValue(...)`. The first row in the example is the header; subsequent rows hold project data.

`TableBuilder` can configure several border styles:

| Method | Effect |
|---|---|
| `addOutlineBorder(style)` | Draws an outer border around the table |
| `addHeaderBorder(style)` | Draws outer border and header separator |
| `addFullBorder(style)` | Draws borders around every cell |
| `addInnerBorder(style)` | Draws inner separators |
| `addHeaderAndVerticalsBorders(style)` | Draws outer border, header separator, and vertical column dividers |

Built-in `BorderStyle` values include `oldschool`, `fancy_light`, `fancy_heavy`, `fancy_double`, and `air`. Choose a style compatible with target fonts and terminals; box-drawing styles can render differently across environments.

### 3.1. Letting Spring Shell Render Tables to Terminal Width

In Spring Shell 4.x, `Table` implements `TerminalSizeAware`. When a command returns a `Table` object, the corresponding result handler can call `render(...)` with the current terminal width.

Example command:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;
import org.springframework.shell.jline.tui.table.Table;

@Component
public class ProjectCommands {

    private final ProjectQueryService projectQueryService;
    private final ProjectTableRenderer tableRenderer;

    public ProjectCommands(
            ProjectQueryService projectQueryService,
            ProjectTableRenderer tableRenderer) {
        this.projectQueryService = projectQueryService;
        this.tableRenderer = tableRenderer;
    }

    @Command(name = "project list")
    public Table list() {
        var projects = projectQueryService.findAll();
        return tableRenderer.render(projects);
    }
}
```

Returning `Table` lets Spring Shell handle rendering for the terminal dimensions. If you need to verify output directly in a unit test, call `table.render(80)` to fix the output width.

### 3.2. Customizing Cell Formatting

`TableBuilder` supports customization via `CellMatcher`. You can apply a formatter, aligner, sizer, or text wrapper to a matching column or cell group.

Useful presentation guidelines:

- Right-align numeric columns so readers can compare values easily.
- Left-align names and descriptions.
- Bound the width of columns containing long text.
- Wrap at word boundaries when needed.
- Show only columns relevant to the current task.

By default, the builder formats values with `toString()`, tries to utilize column space, wraps lines at spaces, and left-aligns. When data requires custom formatting, configure it explicitly instead of relying on `toString()`.

## 4. Exporting JSON from the Same Dataset

JSON fits structured object data that may contain numbers, booleans, arrays, and nested objects. It is convenient for REST clients, scripts, data tools, and pipelines.

Example using Jackson 2.x:

```java
import java.util.List;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public class ProjectJsonExporter {

    private final ObjectMapper objectMapper;

    public ProjectJsonExporter(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public String export(List<ProjectRow> projects)
            throws JsonProcessingException {

        return objectMapper
            .writerWithDefaultPrettyPrinter()
            .writeValueAsString(projects);
    }
}
```

Jackson reads the DTO fields and serializes them into a JSON array. `id` is a JSON number because the Java property has type `long`; the application never has to re-parse table display strings.

For compact machine-readable output, use `writeValueAsString(...)` directly instead of `writerWithDefaultPrettyPrinter()`. Pretty printing changes only whitespace and newlines, not JSON structure.

The example above uses the Jackson 2 namespace (`com.fasterxml.jackson...`). If your Spring Boot 4 project uses Jackson 3, use the Jackson 3 module and namespace from your project's dependency management; do not mix Jackson major versions in the same application.

## 5. Exporting CSV from the Same Dataset

CSV suits flat tabular data, commonly used in spreadsheets, BI tools, or bulk import/export workflows.

You can use Jackson CSV to specify column order and the header row:

The example below also uses Jackson 2.x, matching the major version of the JSON example above. Use the CSV module matching the Jackson major version managed by your application.

```java
import java.util.List;

import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;

public class ProjectCsvExporter {

    private final CsvMapper csvMapper;

    public ProjectCsvExporter(CsvMapper csvMapper) {
        this.csvMapper = csvMapper;
    }

    public String export(List<ProjectRow> projects) throws Exception {
        CsvSchema schema = CsvSchema.builder()
            .addColumn("id")
            .addColumn("name")
            .addColumn("status")
            .build()
            .withHeader();

        return csvMapper
            .writer(schema)
            .writeValueAsString(projects);
    }
}
```

The schema defines the `id`, `name`, `status` column order, and `withHeader()` emits the header row. The CSV library handles quoting and escaping values containing commas, double quotes, or newlines.

Avoid manually joining strings with commas:

```java
String csv = project.id() + ","
    + project.name() + ","
    + project.status();
```

If a project name contains a comma or double quote, the CSV row will split columns incorrectly. Use a dedicated CSV library and test values with special characters.

CSV is a flat format. If data has nested structure, decide explicitly how to flatten it into columns—such as `owner.name`, `owner.email`—or export multiple related files. Do not rely on `toString()` of nested objects to produce CSV.

## 6. Selecting Output Format via a Command Option

You can provide a `--format` option letting users choose the representation. The command queries data once, then delegates to the corresponding renderer or serializer.

Example with Spring Shell 4.x:

```java
import java.util.List;
import java.util.Locale;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ProjectExportCommands {

    private final ProjectQueryService projectQueryService;
    private final ProjectTableRenderer tableRenderer;
    private final ProjectJsonExporter jsonExporter;
    private final ProjectCsvExporter csvExporter;

    public ProjectExportCommands(
            ProjectQueryService projectQueryService,
            ProjectTableRenderer tableRenderer,
            ProjectJsonExporter jsonExporter,
            ProjectCsvExporter csvExporter) {
        this.projectQueryService = projectQueryService;
        this.tableRenderer = tableRenderer;
        this.jsonExporter = jsonExporter;
        this.csvExporter = csvExporter;
    }

    @Command(name = "project list")
    public Object list(
            @Option(
                longName = "format",
                defaultValue = "table",
                description = "Format: table, json, or csv"
            ) String rawFormat) throws Exception {

        List<ProjectRow> projects = projectQueryService.findAll();

        return switch (rawFormat.trim().toLowerCase(Locale.ROOT)) {
            case "table" -> tableRenderer.render(projects);
            case "json" -> jsonExporter.export(projects);
            case "csv" -> csvExporter.export(projects);
            default -> throw new IllegalArgumentException(
                "Invalid format. Choose table, json, or csv."
            );
        };
    }
}
```

The command returns `Table` when the user chooses `table`, while the two data export formats return `String`. Spring Shell selects a result handler based on the actual return type: `Table` is rendered to terminal capabilities; JSON/CSV strings are written to output.

Invocation examples:

```text
project list
project list --format=table
project list --format=json
project list --format=csv
```

Keep `table` as the default if the command primarily serves interactive users. In automated jobs, require callers to specify an explicit format so the output contract stays unambiguous.

## 7. Writing Output to Files and Keeping stdout Clean

In non-interactive mode, command output can be redirected to a file using OS shell redirection:

```bash
java -jar project-cli.jar project list --format=json > projects.json
java -jar project-cli.jar project list --format=csv > projects.csv
```

If the command or wrapper supports an `--output` option, it can write directly to the specified path. Either way, keep the streams separate:

- **stdout:** contains only the JSON or CSV payload when used as structured data output.
- **stderr:** carries logs, warnings, progress messages, and operational errors.

For example, if the program prints `Loading projects...` to stdout before JSON, the file created with `>` is no longer valid JSON. Do not inject decorative headers, ASCII banners, ANSI color codes, or completion messages into structured data streams.

When writing files, use UTF-8 and handle existing destination files explicitly. For exports that might overwrite files, provide a confirmation option or clear overwrite policy.

## 8. Comparing Table, JSON, CSV, and Plain Strings

| Characteristic | Terminal table | JSON | CSV | `toString()` string |
|---|---|---|---|---|
| Purpose | Human reading in terminal | Structured data interchange | Tabular data interchange | Debugging or simple description |
| Column headers | Optional | Field names | Optional header row | No convention |
| Data types | Converted to text for display | Preserves number, boolean, object, array | Primarily text values by column | Implementation-dependent |
| Alignment/borders | Yes | No | No | No |
| Terminal-width dependent | Possibly | No | No | No |
| Automated parsing | Avoid | Yes | Yes | No stable contract |
| Nested data | Hard to represent | Supported natively | Must be flattened | No rules |

Never use ASCII tables as a data interchange format, and never treat a DTO's `toString()` as an export contract. When another program consumes the output, choose JSON or CSV and define a clear schema.

## 9. How to Choose Between JSON and CSV

Choose JSON when:

- Data has nested relationships or heterogeneous value types.
- Callers must distinguish numbers, booleans, strings, nulls, arrays, and objects.
- Data moves between services or APIs.
- The schema needs to evolve without flattening every field into a column.

Choose CSV when:

- Data has a clean row-and-column structure.
- Users need to open the output in spreadsheets.
- Data is imported into tabular analytics tools.
- The schema has a stable column list and no nesting.

Choose a terminal table when:

- Operators need to scan a list quickly.
- Alignment, column separation, or screen-width wrapping helps readability.
- Output primarily serves an interactive shell session.

If all three are needed, keep one stable export DTO and implement three separate converters.

## 10. Table API Differences Between Spring Shell 3.3 and 4.x

When upgrading, update both dependencies and package imports:

| Item | Spring Shell 3.3.x | Spring Shell 4.x |
|---|---|---|
| Table module | `spring-shell-table` is a separate module | Merged into `spring-shell-jline` |
| Package | `org.springframework.shell.table` | `org.springframework.shell.jline.tui.table` |
| Core APIs | `TableModel`, `TableModelBuilder`, `TableBuilder`, `Table` | Same roles, new package |
| Dependency when assembling manually | Add `spring-shell-table` | Add `spring-shell-jline` |
| Running with core only | Can use standalone table module | No table API unless the JLine module is on classpath |

Example imports in 3.3:

```java
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModelBuilder;
```

In 4.x:

```java
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModelBuilder;
```

Spring Shell 4 separates JLine from `spring-shell-core`. If an application uses only `SystemShellRunner` without the `spring-shell-jline` dependency, the JLine module's table API is unavailable. When an ASCII table is required, add the JLine module or pick a plain-text format suited to your dependency setup.

## 11. ResultHandler and When to Customize It

Spring Shell uses `ResultHandlerService` to process command return values. Specialized `ResultHandler` implementations handle specific return types; for example, `Table` implements `TerminalSizeAware` so the handler renders it to terminal width.

For a command with a `--format` option, explicit dispatching like the example above is straightforward and easy to test. If many commands return the same custom result type and share identical presentation rules, consider registering a dedicated `ResultHandler<T>` for that type.

Do not create a custom result handler just to silently serialize every object into JSON. Command callers need to know whether output is a table, JSON, or CSV; export formats should be selected explicitly in the command contract or application configuration.

## 12. Testing the Exporters

Separating renderers and serializers allows testing each piece independently.

For terminal tables, verify:

- Column headers and column order are accurate.
- No data rows are missing.
- Null values and long strings follow presentation rules.
- The table renders cleanly at both narrow and wide terminal widths.
- Unicode characters display reasonably on target environments.

For JSON, verify:

- Output parses back cleanly.
- Field names and data types are accurate.
- Nulls, numbers, and strings are preserved.
- No logs or progress messages leak into stdout.

For CSV, verify:

- The header row has exact column names and ordering.
- Values with commas, double quotes, and newlines are properly escaped.
- Nulls and empty strings follow clear conventions.
- Numbers and dates use machine-stable, locale-independent formatting.

Do not assert a long ASCII table strictly against a fixed string if output depends on terminal width. Call `render(80)` in unit tests to fix width, or assert key structural parts of the output.

## 13. Common Pitfalls

**Using table strings as the source for JSON/CSV.** Changing widths or borders can break external parsers. Serialize the original DTO instead.

**Relying on `Object.toString()` for JSON export.** `toString()` guarantees neither field names, data types, nor schema stability. Use a serializer with an explicit contract.

**Manually joining CSV with commas.** Fields containing commas, double quotes, or newlines corrupt column alignment. Use a CSV library.

**Using locale-formatted numbers in machine-readable files.** Decimal commas or thousands separators can be misparsed. Use stable conventions for JSON/CSV; apply locale formatting only in terminal tables.

**Exporting nested objects as arbitrary strings.** Flatten into explicit columns for CSV; preserve object/array structure for JSON.

**Putting ANSI color codes into JSON/CSV.** Control characters corrupt data or break parsers. Use colors only in the terminal presentation layer.

**Logging to stdout during data export.** Redirection creates invalid JSON/CSV files. Send logs and operational messages to stderr.

**Forgetting the table dependency when upgrading to 4.x.** `spring-shell-table` was merged into `spring-shell-jline`; update dependencies and package imports.

**Assuming tables exist in core-only setups.** The 4.x table API lives in the JLine module. If you do not want that module, use simple text output or structured data formats.

## 14. Implementation Checklist

- [ ] Keep queried data in typed DTOs or domain projections.
- [ ] Do not put borders, alignment padding, or color codes into DTOs.
- [ ] Use `TableModel` and `TableBuilder` for terminal-facing tables.
- [ ] Configure headers, borders, widths, and wrapping as needed.
- [ ] Use JSON when structured or nested types are required.
- [ ] Use CSV when data has a flat row/column schema.
- [ ] Use serialization libraries to handle escaping and data types.
- [ ] Provide a `--format` option with an explicit list of supported values.
- [ ] Keep stdout clean when emitting JSON or CSV.
- [ ] Send logs and operational notices to stderr.
- [ ] Update table packages and dependencies when migrating from 3.3 to 4.x.
- [ ] Test table renderers, JSON serializers, CSV serializers, and command flows independently.
- [ ] Test inputs containing Unicode, commas, double quotes, newlines, and nulls.

## 15. Official References

- [Spring Shell 3.3 — Package `org.springframework.shell.table`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/package-summary.html): `Table`, `TableModel`, `TableBuilder`, formatters, and alignment strategies.
- [Spring Shell 3.3 — TableBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/table/TableBuilder.html): building tables and configuring borders.
- [Spring Shell 4.x — TableBuilder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html): table API in Spring Shell 4's JLine package.
- [Spring Shell 4.x — Table API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html): rendering tables to the supplied width.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): `spring-shell-table` merged into `spring-shell-jline` and API package changes.
- [Jackson Dataformats — CSV](https://github.com/FasterXML/jackson-dataformats-text/tree/2.x/csv): serializing Java data to CSV and configuring schemas.

Query data once, keep it structured, and choose the representation at the CLI boundary. ASCII tables serve terminal readers; JSON and CSV serve other programs. This separation allows the UI to evolve without breaking the data contracts relied upon by scripts and integrations.
