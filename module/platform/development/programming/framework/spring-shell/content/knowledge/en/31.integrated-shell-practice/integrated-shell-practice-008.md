# Providing Both Human-Readable Output and Script-Friendly Output

A good CLI should serve two distinct usage patterns. Operators want compact, easy-to-scan tables in the terminal; scripts and pipelines need structured, stable data free of decorative characters. You can support both from a single command as long as you separate data from presentation and declare a clear output format contract.

This practice exercise builds the `catalog list` command for a Spring Shell application. The command reads a single list of items and returns a terminal table, JSON, or CSV based on the `--format` option. It uses Spring Shell 3.3.x, Spring Boot 3.x, and JDK 17+; the final section highlights what changes when migrating to Spring Shell 4.

## 1. Expected Outcome

Once finished, users can invoke the command in three ways:

```text
catalog list
catalog list --format=json
catalog list --format=csv
```

When running in the REPL, the default format is a table:

```text
┌────┬───────────────┬──────────┬──────────┐
│ ID │ Name          │ Status   │ Quantity │
├────┼───────────────┼──────────┼──────────┤
│ 42 │ Keyboard      │ ACTIVE   │ 18       │
│ 57 │ Monitor       │ ACTIVE   │ 6        │
│ 63 │ USB-C Hub     │ PAUSED   │ 0        │
└────┴───────────────┴──────────┴──────────┘
```

When running for scripts, choose JSON:

```json
[
  {
    "id": "42",
    "name": "Keyboard",
    "status": "ACTIVE",
    "quantity": 18
  },
  {
    "id": "57",
    "name": "Monitor",
    "status": "ACTIVE",
    "quantity": 6
  },
  {
    "id": "63",
    "name": "USB-C Hub",
    "status": "PAUSED",
    "quantity": 0
  }
]
```

Or CSV:

```csv
id,name,status,quantity
42,Keyboard,ACTIVE,18
57,Monitor,ACTIVE,6
63,USB-C Hub,PAUSED,0
```

One data source, three representations. Scripts never have to parse ASCII borders or table alignment.

## 2. Architecture Outline

Separate responsibilities into small components:

| Component | Responsibility |
|---|---|
| `CatalogService` | Fetches the item list and applies business rules |
| `CatalogItem` | Typed DTO acting as the output data contract |
| `CatalogOutputFormatter` | Converts DTOs into Table, JSON, or CSV |
| `CatalogCommands` | Reads options, selects format, and returns the result to Spring Shell |
| Result handlers | Render command results to the console |
| Exception resolver | Translates format errors into messages and exit codes |

The command does not query data three separate times. It calls the service once and then chooses a formatter. When changing the table layout or JSON schema, the querying logic stays intact.

## 3. Dependencies and Version Scope

The example uses Spring Shell 3.3.x. The application needs the Spring Shell starter, the table module, and Jackson. Manage versions through the Spring Boot parent or BOM so Jackson libraries remain mutually compatible.

Maven example:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.shell</groupId>
        <artifactId>spring-shell-table</artifactId>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
    </dependency>

    <dependency>
        <groupId>com.fasterxml.jackson.dataformat</groupId>
        <artifactId>jackson-dataformat-csv</artifactId>
    </dependency>
</dependencies>
```

`spring-shell-table` provides Spring Shell 3.3's `TableModel` and `TableBuilder` APIs. `jackson-dataformat-csv` adds the CSV serializer; Jackson versions should be managed in sync with Spring Boot's dependency management.

If you only need JSON, you can omit the CSV dependency and the `csv` branch. Avoid pinning a Jackson version that differs from the one managed by the application's BOM.

## 4. Declaring the DTO and Data Source

Use a single typed DTO across all three formats:

```java
public record CatalogItem(
    String id,
    String name,
    String status,
    int quantity
) {
}
```

The service returns the same list for every presentation format:

```java
import java.util.List;

import org.springframework.stereotype.Service;

@Service
public class CatalogService {

    public List<CatalogItem> findAll() {
        return List.of(
            new CatalogItem("42", "Keyboard", "ACTIVE", 18),
            new CatalogItem("57", "Monitor", "ACTIVE", 6),
            new CatalogItem("63", "USB-C Hub", "PAUSED", 0)
        );
    }
}
```

In a real application, `findAll()` can read from a database or API. The service should return data already filtered and sorted according to business rules; the formatter only decides how to display it.

Do not place border characters, ANSI color codes, or padding whitespace into the DTO. `quantity` stays an integer so JSON preserves the number type; the table can convert it to text when rendering.

## 5. Creating the Terminal Table Formatter

Spring Shell 3.3 provides its table API in the `org.springframework.shell.table` package. `TableModelBuilder` describes rows and columns; `TableBuilder` creates the `Table` object for the result handler to render.

```java
import java.util.List;

import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;
import org.springframework.shell.table.TableModelBuilder;
import org.springframework.stereotype.Component;

@Component
public class CatalogOutputFormatter {

    public Table toTable(List<CatalogItem> items) {
        TableModelBuilder<String> model =
            new TableModelBuilder<>();

        model.addRow()
            .addValue("ID")
            .addValue("Name")
            .addValue("Status")
            .addValue("Quantity");

        if (items.isEmpty()) {
            model.addRow()
                .addValue("—")
                .addValue("No data")
                .addValue("—")
                .addValue("0");
        }
        else {
            for (CatalogItem item : items) {
                model.addRow()
                    .addValue(item.id())
                    .addValue(item.name())
                    .addValue(item.status())
                    .addValue(Integer.toString(item.quantity()));
            }
        }

        return new TableBuilder(model.build())
            .addHeaderBorder(BorderStyle.fancy_light)
            .build();
    }
}
```

The first row is the header; each item forms a subsequent row. `addHeaderBorder(...)` draws the outer border and the header divider line.

When the command returns a `Table`, Spring Shell's matching result handler can render it according to terminal width. In unit tests, you can call `table.render(80)` to fix the width when comparing output.

The table is designed for human terminal scanning. Do not use it as a data format for another program.

## 6. Adding the JSON Exporter

Spring Boot provides a preconfigured `ObjectMapper` tailored to the application's dependencies. Inject the mapper instead of creating a new one on every command invocation:

```java
import java.util.List;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;

@Component
public class CatalogJsonFormatter {

    private final ObjectMapper objectMapper;

    public CatalogJsonFormatter(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    public String toJson(List<CatalogItem> items)
            throws JsonProcessingException {
        return objectMapper
            .writerWithDefaultPrettyPrinter()
            .writeValueAsString(items);
    }
}
```

Jackson serializes the DTO list into a JSON array. The `quantity` field retains its numeric type; string fields remain strings. Pretty printing only adds whitespace and newlines for human readability without altering the JSON structure.

In pipelines that need compact output, you can call `objectMapper.writeValueAsString(items)` directly to produce single-line JSON. Do not prepend a heading line like `Results:` before the JSON because once redirected, the output file would no longer be valid JSON.

## 7. Adding the CSV Exporter

CSV fits flat row/column data. Use a schema to lock column names and ordering:

```java
import java.util.List;

import com.fasterxml.jackson.dataformat.csv.CsvMapper;
import com.fasterxml.jackson.dataformat.csv.CsvSchema;
import org.springframework.stereotype.Component;

@Component
public class CatalogCsvFormatter {

    private final CsvMapper csvMapper;

    public CatalogCsvFormatter() {
        this.csvMapper = new CsvMapper();
    }

    public String toCsv(List<CatalogItem> items) throws Exception {
        CsvSchema schema = CsvSchema.builder()
            .addColumn("id")
            .addColumn("name")
            .addColumn("status")
            .addColumn("quantity")
            .build()
            .withHeader();

        return csvMapper
            .writer(schema)
            .writeValueAsString(items);
    }
}
```

`withHeader()` instructs Jackson to emit the header row. Jackson CSV handles quoting and escaping values containing commas, double quotes, or newlines.

Do not concatenate strings manually with commas. An item name such as `Keyboard, Wireless` must be quoted properly according to CSV rules. If the schema contains nested fields, explicitly decide how to flatten them into columns instead of relying on an object's `toString()`.

If you want to share CSV configuration or test it independently, register `CsvMapper` as a bean instead of instantiating it inside the formatter. The example above keeps its own mapper to highlight which serializer handles CSV export.

## 8. Selecting the Format from One Command

The command queries the list once and selects a formatter based on `--format`:

```java
import java.util.List;
import java.util.Locale;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class CatalogCommands {

    private final CatalogService catalogService;
    private final CatalogOutputFormatter tableFormatter;
    private final CatalogJsonFormatter jsonFormatter;
    private final CatalogCsvFormatter csvFormatter;

    public CatalogCommands(
            CatalogService catalogService,
            CatalogOutputFormatter tableFormatter,
            CatalogJsonFormatter jsonFormatter,
            CatalogCsvFormatter csvFormatter) {
        this.catalogService = catalogService;
        this.tableFormatter = tableFormatter;
        this.jsonFormatter = jsonFormatter;
        this.csvFormatter = csvFormatter;
    }

    @ShellMethod(
        key = "catalog list",
        value = "List catalog items in the selected format."
    )
    public Object list(
            @ShellOption(
                value = "--format",
                defaultValue = "table"
            ) String rawFormat) throws Exception {

        List<CatalogItem> items = catalogService.findAll();

        return switch (rawFormat.trim().toLowerCase(Locale.ROOT)) {
            case "table" -> tableFormatter.toTable(items);
            case "json" -> jsonFormatter.toJson(items);
            case "csv" -> csvFormatter.toCsv(items);
            default -> throw new InvalidOutputFormatException(rawFormat);
        };
    }
}
```

In the example, the command uses Spring Shell 3.3's legacy annotations:

- `@ShellComponent` marks the bean containing commands.
- `@ShellMethod` registers the command and its short description.
- `@ShellOption` binds the `--format` option; if omitted by the user, it defaults to `table`.

The command returns `Table` for table format and `String` for JSON/CSV. Spring Shell dispatches to the result handler matching the return type. Do not call `System.out.println()` inside the command to print extra headers or progress messages, as those lines can corrupt the data consumed by scripts.

## 9. Reporting Format Errors and Returning an Exit Code

An invalid format is a command input error. Report the supported values and return a non-zero exit code in non-interactive mode.

Custom exception:

```java
public class InvalidOutputFormatException extends RuntimeException {

    public InvalidOutputFormatException(String format) {
        super(
            "Format '" + format
                + "' is invalid. Choose table, json, or csv."
        );
    }
}
```

In Spring Shell 3.3, a `@ShellComponent` class can declare an `@ExceptionResolver` method to handle exceptions thrown by commands:

```java
import org.springframework.shell.command.CommandHandlingResult;
import org.springframework.shell.command.annotation.ExceptionResolver;

@ExceptionResolver
public CommandHandlingResult handleInvalidFormat(
        InvalidOutputFormatException exception) {

    return CommandHandlingResult.of(
        exception.getMessage(),
        2
    );
}
```

Place this method inside the `CatalogCommands` class from the previous section. `CommandHandlingResult` carries the displayed message and the exit code. The example uses code `2` by convention for invalid input.

Exit codes matter when running non-interactively. In the REPL, the user sees the error message and continues using the shell; a command error does not necessarily terminate the shell session. Success typically returns code `0`, while unhandled errors may receive Spring Shell's default error code.

Do not try to encode the entire error detail inside the exit code. Keep messages clear for human readers and codes stable for scripts.

## 10. Configuring Interactive, Non-Interactive, and Script Modes

Spring Shell 3.3 has three runners:

- `InteractiveShellRunner`: opens a REPL so users can enter multiple commands.
- `NonInteractiveShellRunner`: runs a command passed from the command line and exits.
- `ScriptShellRunner`: executes commands via script mode.

Since Spring Shell 3.3, only `NonInteractiveShellRunner` is enabled by default. If your application needs the REPL or script runner, enable them explicitly in configuration:

```yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: true
  main:
    banner-mode: "off"
```

This configuration allows the application to support all three execution modes. When started without command arguments, users can enter the REPL; when passed a command such as `catalog list --format=json`, the application runs it non-interactively.

Note that the non-interactive runner and the built-in `script` command are related but distinct concepts. The built-in `script` command reads a file containing commands, one command per line; it can be invoked in the REPL via:

```text
script --file /absolute/path/to/catalog-commands.txt
```

Sample script file contents:

```text
// Export machine-readable data
catalog list --format=json
catalog list --format=csv
```

If a script prepares an interactive environment, the built-in command is convenient. If the goal is producing a single JSON file for a pipeline, running the non-interactive command directly and redirecting stdout is easier to control.

## 11. Running the Command and Passing Output to Scripts

After packaging as an executable JAR, run each format:

```bash
java -jar catalog-cli.jar catalog list --format=table
java -jar catalog-cli.jar catalog list --format=json
java -jar catalog-cli.jar catalog list --format=csv
```

Redirect JSON to a file:

```bash
java -jar catalog-cli.jar catalog list --format=json > catalog.json
```

In Bash, check the exit code immediately after the command:

```bash
java -jar catalog-cli.jar catalog list --format=json > catalog.json
status=$?
if [ "$status" -ne 0 ]; then
  echo "Failed to export catalog, exit code: $status" >&2
  exit "$status"
fi
```

In PowerShell, inspect `$LASTEXITCODE` after the Java process:

```powershell
java -jar catalog-cli.jar catalog list --format=json > catalog.json
if ($LASTEXITCODE -ne 0) {
    throw "Failed to export catalog, exit code: $LASTEXITCODE"
}
```

Pass `--format=json` or `--format=csv` explicitly in automation. The default `table` exists for humans looking at a terminal; scripts should state the output contract they require.

## 12. Keeping stdout Clean and Directing Logs to stderr

This is the most critical rule when using a command as a data source in a pipeline:

- **stdout** contains strictly the JSON or CSV payload.
- **stderr** contains logs, warnings, progress messages, and operational errors.
- Never print prompts, banners, ANSI colors, or "Processing..." lines to stdout when exporting structured data.

Spring Boot logs to the console by default. If a script redirects stdout, startup logs can leak into the data file depending on logging configuration. Merely lowering the log level does not guarantee clean stdout. For CLIs that require machine-readable output, configure Logback to send console logs to stderr or write logs to a file.

Example `src/main/resources/logback-spring.xml`:

```xml
<configuration>
    <appender name="STDERR"
              class="ch.qos.logback.core.ConsoleAppender">
        <target>System.err</target>
        <encoder>
            <pattern>%d{HH:mm:ss.SSS} %-5level %logger{36} - %msg%n</pattern>
        </encoder>
    </appender>

    <root level="WARN">
        <appender-ref ref="STDERR"/>
    </root>
</configuration>
```

Combine this with `banner-mode: "off"` to disable the Spring Boot banner. If the application needs verbose logs, keep them on stderr or in a log file. Never use `System.out` for logging.

After configuring, test by redirecting stdout and parsing the resulting file with a JSON parser. If the file starts with a log line or banner, the output contract is still not clean.

## 13. Defining a Stable Output Contract

When scripts consume JSON/CSV, field names and column order become part of the CLI contract.

Key principles:

- Use clear, consistent field names; do not rename `quantity` to `stock` without updating callers.
- Preserve JSON types: numbers stay numbers, statuses stay strings, and missing values follow clear rules.
- CSV must have a stable header and documented column order.
- Never include ANSI colors, borders, or decorative messages in JSON/CSV.
- Never format numbers using the host machine's locale when exporting data for other programs.
- If the schema changes significantly, consider a format version option or a versioned command.
- Do not serialize domain entities directly if those entities contain internal fields outside the CLI contract.

Terminal tables can change column widths or alignment without breaking scripts. JSON and CSV must be treated as a public API of the application.

## 14. Testing Both Human and Script Output

Test formatters in isolation and test the command in both execution modes.

| Test Case | What to Verify |
|---|---|
| `--format=table` | Contains headers, all rows and columns; no missing data |
| `--format=json` | Parses as a JSON array; `quantity` has numeric type |
| `--format=csv` | Header and column order are right; values with commas are escaped |
| Format omitted | Defaults to `table` |
| Unsupported format | Clear error message and exit code 2 in non-interactive mode |
| Empty list | JSON is `[]`; CSV still emits header; table clearly indicates empty state |
| Redirected stdout | File contains no banner, logs, prompt, or extra messages |
| Interactive REPL | User can run commands repeatedly and return to the prompt |
| Non-interactive | Process exits after the command and returns the expected exit code |

JSON unit test example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class CatalogJsonFormatterTests {

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void exportsTypedJsonArray() throws Exception {
        CatalogJsonFormatter formatter =
            new CatalogJsonFormatter(objectMapper);

        String json = formatter.toJson(List.of(
            new CatalogItem("42", "Keyboard", "ACTIVE", 18)
        ));

        JsonNode root = objectMapper.readTree(json);

        assertEquals(1, root.size());
        assertEquals("42", root.get(0).get("id").asText());
        assertEquals(18, root.get(0).get("quantity").asInt());
    }
}
```

This test verifies that the output can be parsed back and preserves types. For tables, render at a fixed width to assert headers and cell content. For CSV, parse the output back using `CsvMapper` or another CSV parser to verify escaping instead of just matching substrings containing commas.

At the command layer, use `@ShellTest` and `ShellTestClient` to verify command registration, option binding, and returned content. For non-interactive mode, add real-process tests to verify exit codes and stdout redirection.

## 15. Common Errors

**Returning the same string to every consumer.** Tables work for terminals but are hard to parse. Add JSON/CSV formats with explicit contracts.

**Building separate datasets for each formatter.** Outputs can diverge. Query once and share a common DTO.

**Printing JSON with `System.out.println()` and also returning a command result.** Output can duplicate or interleave. Return the payload from the command and let Spring Shell's result handler render it.

**Writing logs to stdout.** Redirected files will no longer be valid JSON/CSV. Route logs to stderr or a file.

**Relying on table output as default in scripts.** Scripts should explicitly pass `--format=json` or `--format=csv`.

**Not documenting exit codes.** Callers cannot distinguish success from failure. Define stable exit codes and verify them in Bash/PowerShell.

**Assuming enabling the interactive runner is enough.** Spring Shell 3.3 enables only the non-interactive runner by default. Configure runners according to how the application is invoked.

**Concatenating CSV manually.** Commas, double quotes, and newlines break columns. Use a CSV library.

**Changing schemas without updating scripts.** Renaming fields or columns breaks callers. Treat machine-readable output as an API contract.

**Including terminal colors in machine-readable data.** ANSI escape codes inject stray characters into parsers and files. Use colors only in the terminal presentation layer.

## 16. Notes on Migrating to Spring Shell 4

Command code in this lesson uses Spring Shell 3.3's legacy annotations:

```java
@ShellComponent
@ShellMethod
@ShellOption
```

This legacy annotation set was removed in Spring Shell 4. When upgrading, migrate commands to the new annotation model in `org.springframework.shell.core.command.annotation`, using `@Component` for beans, `@Command` for methods, and `@Option` for parameters. The service, DTO, JSON/CSV formatters, and output contract can remain unchanged.

Spring Shell 4 also changes runners and JLine integration. Read the migration guide for your target version, then re-verify interactive/non-interactive configuration and command tests. Do not simply swap imports while keeping the entire 3.3 runner configuration unchanged.

## 17. Practice Completion Checklist

- [ ] A single service supplies typed data for all formats.
- [ ] The DTO contains no terminal presentation details.
- [ ] The `catalog list` command accepts the `--format` option.
- [ ] `table` returns a `Table` for human terminal readers.
- [ ] `json` returns parseable JSON.
- [ ] `csv` returns CSV with a header and proper escaping.
- [ ] Invalid formats produce a clear message and appropriate exit code.
- [ ] The interactive runner is enabled if the application needs a REPL.
- [ ] Non-interactive commands run cleanly from scripts or CI.
- [ ] Scripts always specify a machine-readable format explicitly.
- [ ] stdout contains only the payload when output is redirected.
- [ ] Logs and operational messages go to stderr or a log file.
- [ ] Formatters, commands, and process exit codes are all tested.
- [ ] JSON/CSV schemas are treated as a stable contract with callers.

## 18. Official References

- [Spring Shell 3.3 — Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): interactive, non-interactive, and script runners; default states since 3.3.
- [Spring Shell 3.3 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): creating applications, declaring commands, and running the shell.
- [Spring Shell 3.3 — Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): `@ShellComponent`, `@ShellMethod`, and `@ShellOption`.
- [Spring Shell 3.3 — Exception Handling](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/index.html) and [Exception Resolving](https://docs.spring.io/spring-shell/reference/3.3/commands/exceptionhandling/resolving.html): error messages and exit codes.
- [Spring Shell 3.3 API — Result Handlers](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/result/package-summary.html): result handlers, handlers for `TerminalSizeAware`, and result processing.
- [Spring Shell 3.3 — Built-in Script Command](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/script.html): executing multiple commands from a file.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html): console logging, file logging, and Logback customization.
- [Jackson Dataformats — CSV](https://github.com/FasterXML/jackson-dataformats-text/tree/2.x/csv): CSV schemas and serialization.

The practice exercise is complete when a single command can serve operators with an easy-to-read table and serve scripts with stable JSON/CSV. Keep data typed, choose the formatter at the CLI boundary, separate stdout from logs, and document exit codes so both users and automation can rely on the application predictably.
