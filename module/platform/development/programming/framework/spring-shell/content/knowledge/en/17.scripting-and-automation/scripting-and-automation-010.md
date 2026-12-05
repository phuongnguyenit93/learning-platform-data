# Application-Designed JSON or CSV Output for Machine Consumption

A command often displays a table or descriptive sentences for human operators to read. When results are passed into a script, pipeline, or another program, output needs a stable structure so machines can parse it without guessing.

Spring Shell does not automatically turn every returned object into JSON or CSV. The default result handler processes objects by calling **toString()**. Therefore, the application must actively choose a format, define a schema, serialize the data, and write the exact content to output. Spring Shell provides **CommandContext.outputWriter()** so commands can write to the shell-managed output stream.

This lesson uses Spring Shell 4.x combined with Spring Boot 4 and Jackson 3 for JSON. CSV is illustrated using the common rules of RFC 4180. Both formats represent data contracts published by the application; consumers must rely on that contract to read results.

## 1. Human-Readable Output vs. Machine-Readable Output

Human-readable output prioritizes visual clarity: aligned columns, colors, explanations, and progress messages. Machine-readable output prioritizes parseable syntax, stable field names, consistent data types, and no decorative text mixed in.

| Output | Example | Characteristics |
|---|---|---|
| Human-readable text | Exported 12 orders successfully. | Easy to read, but not a data schema |
| Terminal table | Table with borders and aligned columns | Good for observation; formatting may change with terminal width |
| JSON | Array of objects with keys and values | Represents nested data, booleans, numbers, null, and lists |
| CSV | Header and rows with the same column count | Suits tabular data, easy to load into spreadsheets and data tools |

Do not let a single command print a greeting, then a table, and then JSON. A consumer may receive the non-format text and fail to parse it. Dedicate a separate mode for machine-readable data and keep stdout containing only the payload of the selected format.

## 2. Defining the Output Contract Before Serializing

JSON and CSV are just data encodings. For two systems to exchange data reliably, the application must publish these decisions:

| Contract element | Question to answer |
|---|---|
| Root structure | Is the JSON an object, an array, or an envelope with metadata and data? |
| Field names | Do property names use camelCase, snake_case, or another convention? |
| Field order | Does order matter? For CSV, column order must be fixed |
| Data types | Are monetary amounts JSON numbers or strings? Are IDs strings or numbers? |
| Date/time | Use ISO-8601, UTC, or a specific offset? |
| Nulls | Are null fields kept, omitted, or replaced with defaults? |
| Empty result | Return [], an empty object, or only the CSV header? |
| Ordering | Which fields are records sorted by? |
| Version | Does changing field names or data types bump a schema version? |
| Encoding | Does the consumer read UTF-8 or another charset? |

A solid contract prevents consumers from relying on accidental database ordering, the host machine's locale, or Java's object printing.

For example, an order export command can define:

- The JSON root is an array; each element is one order.
- Fields include **orderId**, **customerName**, **total**, and **createdAt**.
- **orderId** and **customerName** are strings; **total** is a decimal number; **createdAt** is an ISO-8601 UTC string.
- An empty result set is an empty array **[]**.
- Records are sorted ascending by creation timestamp, then by order ID.
- CSV uses the same field set and the same column order; the first row is the header.

If metadata such as export timestamp, total record count, or schema version is needed, JSON can use an envelope:

~~~json
{
  "schemaVersion": 1,
  "generatedAt": "2026-11-26T08:30:00Z",
  "data": [
    {
      "orderId": "OD-1001",
      "customerName": "An Binh",
      "total": 125000.50,
      "createdAt": "2026-11-26T08:15:00Z"
    }
  ]
}
~~~

Never change the root from an array to an object just to add a field without versioning the contract. Consumers expecting an array will fail to read the new payload.

## 3. Using Jackson 3 to Generate JSON

Spring Boot 4 favors Jackson 3. When Jackson 3 is on the classpath, auto-configuration provides a **JsonMapper** bean for serializing and deserializing data. In Spring Boot 4 applications, Jackson 3 packages start with **tools.jackson**.

The examples in this lesson use Spring Boot 4 and Jackson 3. Spring Boot 3 applications use Jackson 2 with a different package; do not mix Jackson 3's **JsonMapper** with Jackson 2's **ObjectMapper** in the same code.

If the project does not yet include the JSON starter, add the dependency managed by Spring Boot:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-json")
}
~~~

Create a DTO containing only the fields published to consumers:

~~~java
import java.math.BigDecimal;

public record OrderExportRow(
        String orderId,
        String customerName,
        BigDecimal total,
        String createdAt
) {
}
~~~

An export DTO decouples the public schema from persistence entities. If the entity later gains a password hash, internal metadata, or lazy-loaded associations, those fields will not leak into the payload automatically.

Example command serializing a list of DTOs:

~~~java
import java.io.PrintWriter;
import java.time.LocalDate;
import java.util.List;
import java.util.Locale;
import java.util.Set;

import tools.jackson.core.JacksonException;
import tools.jackson.databind.json.JsonMapper;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class OrderExportCommands {

    private static final Set<String> FORMATS = Set.of("json", "csv");

    private final OrderExportService orderExportService;
    private final JsonMapper jsonMapper;

    OrderExportCommands(
            OrderExportService orderExportService,
            JsonMapper jsonMapper) {
        this.orderExportService = orderExportService;
        this.jsonMapper = jsonMapper;
    }

    @Command(
            name = "orders-export",
            description = "Export orders as JSON or CSV."
    )
    public void export(
            @Option(longName = "from", required = true) LocalDate from,
            @Option(longName = "format", defaultValue = "json") String format,
            CommandContext context) throws JacksonException {

        String normalizedFormat = format.toLowerCase(Locale.ROOT);
        if (!FORMATS.contains(normalizedFormat)) {
            throw new IllegalArgumentException(
                    "Format only accepts json or csv."
            );
        }

        List<OrderExportRow> rows = orderExportService.exportFrom(from);
        PrintWriter out = context.outputWriter();

        if ("json".equals(normalizedFormat)) {
            out.println(jsonMapper.writeValueAsString(rows));
        }
        else {
            out.print(OrderCsvWriter.write(rows));
        }

        out.flush();
    }
}
~~~

The **JsonMapper** bean is injected by Spring Boot. The command only serializes the DTOs and writes the result via **outputWriter()**. It does not print explanatory text or terminal tables to the same stream.

With sample data, the JSON looks like:

~~~json
[
  {
    "orderId": "OD-1001",
    "customerName": "An, Binh",
    "total": 125000.50,
    "createdAt": "2026-11-26T08:15:00Z"
  },
  {
    "orderId": "OD-1002",
    "customerName": "Tran Minh",
    "total": 99000.00,
    "createdAt": "2026-11-26T08:20:00Z"
  }
]
~~~

The JSON serializer automatically handles quotes, newlines, Unicode, and special characters in strings. Never build JSON via manual string concatenation; a single unescaped quote or backslash can produce an invalid payload.

### 3.1. Decisions to Keep Stable in JSON

- **Field names:** keep names unchanged across releases; if renaming is necessary, consider schema versioning or a compatibility transition period.
- **Data types:** do not return **total** as a number in some cases and a string in others. For large monetary amounts, JavaScript consumers can lose precision with the Number type; consider representing values as decimal strings or integers in minor units and document the contract clearly.
- **Dates and times:** use ISO-8601 with an offset or UTC. Never emit local date-times without timezone info if consumers must identify an exact instant.
- **Nulls and missing fields:** **null** and an omitted key are two distinct states. Pick one rule and test Jackson's configuration so fields are not dropped accidentally.
- **Empty lists:** return **[]** to preserve a consistent root structure; never return **null** just because there are no records.
- **Ordering:** JSON objects must not be treated as a contract based on key order. When record order matters, sort explicitly in the service.

If you need to include record counts or a schema version, use a structured envelope instead of adding comment lines before or after the JSON.

## 4. Generating CSV with Explicit Rules

CSV is a tabular format where every record has the same number of fields. Per RFC 4180, commas separate fields; records are separated by CRLF; fields containing commas, double quotes, or line breaks must be enclosed in double quotes; and a double quote inside a field is represented as two double quotes.

A CSV example:

~~~csv
order_id,customer_name,total,created_at
OD-1001,"An, Binh",125000.50,2026-11-26T08:15:00Z
OD-1002,"Tran Minh",99000.00,2026-11-26T08:20:00Z
~~~

Example simple writer for the order schema:

~~~java
import java.util.List;

final class OrderCsvWriter {

    private OrderCsvWriter() {
    }

    static String write(List<OrderExportRow> rows) {
        StringBuilder csv = new StringBuilder();
        csv.append("order_id,customer_name,total,created_at\r\n");

        for (OrderExportRow row : rows) {
            csv.append(textCell(row.orderId())).append(',');
            csv.append(textCell(row.customerName())).append(',');
            csv.append(row.total() == null
                    ? ""
                    : row.total().toPlainString());
            csv.append(',');
            csv.append(textCell(row.createdAt()));
            csv.append("\r\n");
        }

        return csv.toString();
    }

    private static String textCell(String value) {
        if (value == null) {
            return "";
        }
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
~~~

The writer encloses every text field in double quotes and doubles any internal double quotes. The amount column is written using **BigDecimal.toPlainString()** to avoid scientific notation and locale dependencies. Line endings use CRLF per RFC 4180.

With input data:

~~~text
orderId = OD-1003
customerName = Company "Morning Star", branch 2
total = 125000.50
createdAt = 2026-11-26T08:25:00Z
~~~

The customer name field is written as:

~~~csv
"Company ""Morning Star"", branch 2"
~~~

Commas and quotes remain inside the same field. Never use **split(",")** to parse CSV because commas can appear inside quoted fields.

### 4.1. Null and Empty Strings in CSV

CSV has no universal null representation understood identically by all consumers. The writer above writes null values as empty fields. Consumers will not reliably distinguish null from an empty string after parsing.

If you need to preserve both states distinctly, define a dedicated null token in the contract and specify how that token is escaped, or add a status indicator field. When natural null representation and nested data are needed, JSON is usually a better fit than CSV.

### 4.2. Header and Column Order Are Part of the Contract

CSV does not carry field names in each record. If the header is:

~~~csv
order_id,customer_name,total,created_at
~~~

then every data row must preserve that exact four-column order. Never alter order based on entity reflection or accidental column ordering from a query. Consumers normally map by column position or header name.

When there is no data, still emit the header:

~~~csv
order_id,customer_name,total,created_at
~~~

This lets consumers verify the schema even when the result is empty.

## 5. Choosing JSON vs. CSV

| Requirement | JSON | CSV |
|---|---|---|
| Nested data | Well suited | Unnatural |
| List of records sharing a schema | Well suited | Very well suited |
| Preserving boolean, number, null types | Explicit structure | Consumer needs external schema knowledge |
| Opening in a spreadsheet | May require an import/conversion step | Better suited |
| Passing through APIs or JSON tools | Well suited | Requires a dedicated CSV parser |
| Data with many optional fields | Flexible | Needs fixed column rules |

Do not choose CSV merely because the file is smaller or looks simpler. If records contain child lists, nested objects, or varied complex types, JSON preserves structure cleanly. CSV fits flat tabular data where recipients expect stable columns.

## 6. Invoking Commands from Scripts and Pipelines

Once a command supports explicit formats, scripts can pick the format:

~~~text
./my-shell orders-export --from=2026-01-01 --format=json
./my-shell orders-export --from=2026-01-01 --format=csv
~~~

Stdout can be redirected to a file:

~~~text
./my-shell orders-export --from=2026-01-01 --format=json > orders.json
./my-shell orders-export --from=2026-01-01 --format=csv > orders.csv
~~~

Or piped as JSON to downstream tools:

~~~text
./my-shell orders-export --from=2026-01-01 --format=json | jq '.[].orderId'
~~~

Output must keep stdout clean. Do not print startup banners, progress bars, ANSI colors, confirmation prompts, or "Export succeeded" messages to the same stream. Necessary diagnostics should go through a logger or stderr according to deployment configuration.

Spring Shell recommends using **CommandContext.outputWriter()** instead of **System.out** for writing command output. Verify the actual process output when running non-interactively and when redirecting; the goal is that the resulting file contains only valid JSON or CSV.

Errors must not be appended to the end of JSON/CSV. When a command fails, let exception handling and exit status report the failure. If a pipeline needs stdout to contain only the payload, configure launcher/result handling so diagnostics go separately to stderr; do not assume every terminal or runner separates the two streams automatically. Always verify actual stdout and stderr in non-interactive runs.

Stdout encoding depends on runtime configuration and the terminal environment. If consumers require UTF-8, configure the launcher/runtime consistently and inspect redirected files. When a command writes files directly, explicitly specify **StandardCharsets.UTF_8** instead of relying on the machine's default charset.

## 7. CSV Used in Spreadsheets Has Specific Risks

A CSV may be opened in Excel or LibreOffice. If a field starts with characters such as **=**, **+**, **-**, or **@**, some spreadsheets may interpret it as a formula rather than plain text. This risk is commonly known as **CSV injection** or **formula injection**.

RFC 4180 quoting rules only protect field structure. Wrapping a value in double quotes does not guarantee a spreadsheet will treat it as text; spreadsheets may strip the quotes when reading the field.

Therefore, distinguish the two cases:

- **CSV for machine consumption:** prioritize preserving exact values and adhering to the schema. Do not inject leading single quotes or tabs into data because that alters the values consumers receive.
- **CSV for spreadsheets:** requires a separate policy for neutralizing formulas, tested against real spreadsheets and workflows. Some mitigations alter data or lose protection once a user saves and reopens the file.

If the same data serves both pipelines and spreadsheets, create two export modes with separate contracts or consider XLSX format with explicit cell types. Never apply a single string rewrite across all consumers.

## 8. Large Outputs and Performance

The earlier example uses a List and StringBuilder, keeping all data in memory. That approach is easy to follow and works for small or medium datasets. When exporting millions of records, memory usage can spike sharply because the application holds both the DTO list and the full output string simultaneously.

For large datasets:

1. Query using deterministic paging or a cursor.
2. Write the CSV header once, then write each record and flush in appropriate batches.
3. For JSON, use a Jackson streaming generator to open the array, write each object, and close the array.
4. Do not call **toString()** on entire entities or unintentionally serialize large object graphs.
5. Close database resources properly; never leave cursors open after the command finishes.
6. When writing files directly, specify UTF-8 and manage files with try-with-resources.

When streaming JSON, ensure every error path still closes resources properly and output remains unambiguous. If an export fails midway, consumers must not mistake a truncated JSON file for a complete result. For critical exports, write to a temporary file, complete and verify it, and then rename it to the final path.

## 9. Testing JSON and CSV Contracts

Command tests must verify content, not only that the command ran without throwing.

| Test case | JSON | CSV |
|---|---|---|
| Multiple records | Every object has all keys and expected types | Every record has the exact column count |
| No records | Root is [] or empty envelope per contract | Header only |
| Null fields | Verify null-retention or key-omission rule | Verify documented null token or empty field |
| Unicode | Strings serialize and parse back accurately | UTF-8 and Unicode are preserved |
| Commas in text | String remains a single value | Field remains a single column |
| Double quotes | Properly JSON-escaped | Double quotes are doubled |
| CR/LF in text | Escaped inside JSON string | Field is quoted and parsed as a single field |
| Decimals | No type changes or unexpected precision loss | Uses dot separator and no thousands grouping |
| Date/time | Explicit ISO-8601 and timezone | Matches published format |
| Unsupported format | Reports error and non-success exit status | Does not write malformed payload |

For JSON, parse the output using the same library or an independent parser to verify structure:

~~~java
import tools.jackson.databind.JsonNode;

JsonNode root = jsonMapper.readTree(jsonOutput);
assertThat(root.isArray()).isTrue();
assertThat(root.get(0).get("orderId").stringValue())
        .isEqualTo("OD-1001");
~~~

For CSV, use a real CSV parser in tests instead of merely counting commas. Tests should include fields with commas, quotes, and line breaks to catch escaping bugs.

In addition to unit tests for serializers, run the command via **ShellTestClient** or a non-interactive process to verify the output writer, result handler, and exit status. Inspect stdout separately from stderr; verify stdout has no banners, logs, prompts, or ANSI escape sequences.

If CSV files will be opened in spreadsheets, add formula-injection tests with user-controlled values. Verify exported files in the actual spreadsheet application users will use; never infer safety solely because fields are quoted.

## 10. Common Errors

| Symptom | Cause | How to resolve |
|---|---|---|
| JSON starts with a class name or hard-to-parse text | Default result handler calls **toString()** on the object | Serialize with JsonMapper or provide an explicit ResultHandler |
| JSON fails to parse | Manual string concatenation or extra message before payload | Use a JSON mapper and keep stdout payload-only |
| CSV columns shift | Fields containing commas or quotes are not quoted | Use a CSV writer obeying escaping rules |
| CSV rows split improperly | Field contains CR/LF without quoting | Quote fields containing line breaks |
| Consumers read the wrong columns | Header or field order changed | Fix the schema and column order |
| Monetary amounts change value | Using locale-dependent NumberFormat or double for currency | Use BigDecimal and contract-defined decimal formatting |
| Dates/times shift timezones | Emitting local time without an offset | Use ISO-8601 with timezone/UTC |
| Cannot distinguish null from empty string in CSV | CSV has no universal null marker | Document a null token or use JSON |
| Pipeline parsing fails even though command succeeded | Banners, logs, or progress written to stdout | Separate payload from diagnostics |
| CSV executes formulas when opened in spreadsheet | Untrusted field starts with a formula character | Design and test a separate spreadsheet-safe mode |
| Large exports exhaust heap | Holding all records and output in String/List | Use paging/cursors and streaming writers |

## 11. Checklist for Designing Machine-Readable Output

Before publishing an export command, confirm:

1. An explicit format option exists and rejects unsupported values.
2. Export DTOs contain only required public fields.
3. JSON root, keys, data types, nulls, and date/time formats are defined.
4. CSV has fixed headers, column order, quoting, delimiter, line endings, and null policy.
5. Decimals are locale-independent; dates/times have explicit format and timezone.
6. Records have deterministic ordering; empty results have a stable structure.
7. Stdout carries only payload; diagnostics are never mixed into data.
8. Encoding is standardized, preferably UTF-8.
9. Consumers can parse output using standard parsers rather than regexes or naive splitting.
10. CSV intended for spreadsheets has a dedicated formula-injection policy.
11. Large datasets have a paging or streaming strategy.
12. Schemas are versioned when incompatible changes occur.

Good machine-readable output is a testable, maintainable data contract. When commands keep schemas stable, serialize cleanly, and separate payloads from operational messages, the same capability can serve terminals, scripts, and pipelines without consumers depending on human-oriented formatting.

## References

- [Spring Shell — Writing Output](https://docs.spring.io/spring-shell/reference/commands/writing.html) — writing output via PrintWriter obtained from CommandContext.
- [Spring Shell API — DefaultResultHandler](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/result/DefaultResultHandler.html) — default result handler invoking toString() on objects without a specialized handler.
- [Spring Shell API — ResultHandlerService](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/ResultHandlerService.html) — command result handling and handler registration mechanism.
- [Spring Boot — JSON](https://docs.spring.io/spring-boot/reference/features/json.html) — Jackson 3 as the preferred default library; Spring Boot auto-configures JsonMapper when Jackson is on the classpath.
- [Jackson 3 — ObjectMapper API](https://javadoc.io/doc/tools.jackson.core/jackson-databind/latest/tools.jackson.databind/tools/jackson/databind/ObjectMapper.html) — serializing objects to JSON strings, byte arrays, or output streams.
- [RFC 4180 — Common Format and MIME Type for CSV Files](https://www.rfc-editor.org/rfc/rfc4180.html) — headers, records, CRLF, quoting, and escaping in CSV.
- [OWASP — CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection) — formula injection risks when CSV is opened in spreadsheets.
- [OWASP Web Security Testing Guide — CSV Injection](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/07-Input_Validation_Testing/21-Testing_for_CSV_Injection) — testing fields, delimiters, and formula values in CSV exports.
