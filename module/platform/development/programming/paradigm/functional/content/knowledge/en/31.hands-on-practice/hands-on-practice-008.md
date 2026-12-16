# Reading External Data Through an Integration Layer While Keeping the Transformation Core Pure

A revenue reporting program routinely fetches data from outside: CSV files, databases, HTTP APIs, message queues, or partner services. These are **unavoidable side effects** in real applications. The real design question is whether to let those operations leak into every calculation function, or build an **integration layer with clear responsibilities** and pass **prepared values** into a pure transformation core.

In this hands-on exercise, we build a Java 17 tool that reads transaction reports from UTF-8 CSV and summarizes revenue by SKU. The code is divided into three parts:

1. **Data-reading gateway/adapter:** opens and closes files, handles I/O errors, and enforces input size limits.
2. **Pure decoder:** takes lines of text, validates formatting, and transforms them into immutable `Sale` values or returns line-numbered error lists.
3. **Pure aggregation core:** takes a list of `Sale`s, computes units sold and revenue per SKU, and returns an immutable `SalesReport`.

An outer orchestration layer wires the pieces together and decides how to print results or report errors. This design applies the goals of the **`FUNCTIONAL_PROGRAMMING`** module: pure functions, immutable data, function composition, reasoning about side effects, and practical trade-offs of functional style in real software. We also see why **not every layer must become a `map`/`flatMap` chain** to preserve functional programming principles.

> **Example scope:** simple CSV with exactly four columns and no quoted fields containing commas or newlines. For arbitrary partner CSVs, use a standard parser with explicit escape/quote/BOM policies. This exercise focuses on I/O boundaries and purity, not full RFC CSV parsing.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

- Identify **side effects** of file reading, network calls, database queries, and when a `Stream` actually consumes data.
- Define a **port** like `RawLinesGateway` so core logic depends on neither `Path`, HTTP clients, nor JDBC.
- Write an adapter using `Files.lines` with **try-with-resources**, enforce input limits, and surface read failures as recognizable I/O errors.
- Write a **`List<String> → DecodeResult`** function testable purely in memory without opening files.
- Write a **`List<Sale> → SalesReport`** function with immutable inputs/outputs and overflow detection via `Math.addExact` and `Math.multiplyExact`.
- Distinguish **malformed data rows**, **source read failures**, **arithmetic overflow errors**, and **valid empty results**.
- Write unit tests for the decoder/core, separate adapter tests with temporary files, and orchestration tests using fake gateways.
- Explain when to materialize data with `toList()` vs. when to use a tightly resource-managed streaming pipeline.

## 2. Practical Problem Statement

A partner exports transactions into a text file `sales.csv`:

```csv
date,sku,quantity,unitPriceVnd
2026-12-01,BOOK,2,100000
2026-12-01,PEN,1,40000
2026-12-02,BOOK,1,100000
```

Exercise rules:

- `date` in ISO `yyyy-MM-dd` format.
- `sku` uppercase, starting with a Latin letter, optionally followed by digits, underscores, or hyphens, max 16 characters.
- `quantity` must be a positive integer.
- `unitPriceVnd` is a non-negative integer in **VND**, never `double`.
- Each row's revenue is `quantity × unitPriceVnd`.
- The report contains transaction row count, units sold, total revenue, and revenue by SKU.
- If **any row is invalid**, reject **the entire batch** rather than silently dropping bad rows.
- If calculation exceeds `long`, report an error rather than accepting negative numbers from overflow.

Expected results for the dataset above:

| Metric | Value |
| --- | ---: |
| Rows processed | 3 |
| Units sold | 4 |
| Total revenue | 340,000 VND |
| BOOK revenue | 300,000 VND |
| PEN revenue | 40,000 VND |

Taxes, discounts, and complex rounding are intentionally **omitted**. What matters is data flow and error-handling responsibilities.

### 2.1. External Data Differs from Trusted Data

The file may omit the header, contain bad dates, negative numbers, invalid SKUs, or values exceeding `long`. Therefore:

- **The adapter does not blindly trust file contents.**
- **The pure decoder** checks representation contracts and domain constraints.
- **The computation core** operates only on `Sale` values that have passed basic invariants.
- **The application shell** is responsible for reporting each error kind accurately.

In particular, `unitPriceVnd` in the file comes from an external source. In real billing systems, you must consult an authoritative price catalog or verify signed policies; this example **reports solely on the specified input data** rather than acting as a transaction authorization system.

## 3. Layering Data and Side Effects

Architecture diagram:

```mermaid
flowchart TD
    A["CSV File / API / Database"] --> B["Adapter: RawLinesGateway"]
    B --> C["List<String> snapshot"]
    C --> D["CsvDecoder.decode: pure"]
    D --> E{"DecodedSales or RejectedSales?"}
    E -->|Rejected| F["Line-numbered errors"]
    E -->|Decoded| G["Immutable List<Sale>"]
    G --> H["SalesCore.summarize: pure"]
    H --> I["Immutable SalesReport"]
    I --> J["CLI / HTTP / Batch output"]
    B -. "IOException" .-> K["I/O error boundary"]
    H -. "ArithmeticException" .-> L["Numeric error boundary"]
```

Three clearly separated scopes:

| Component | Input | Output | Reads External World? |
| --- | --- | --- | --- |
| `CsvFileLines.readLines()` | `Path` and limit settings | `List<String>` or `IOException` | **Yes** |
| `CsvDecoder.decode(...)` | Existing list of strings | `DecodedSales` or `RejectedSales` | **No** |
| `SalesCore.summarize(...)` | List of `Sale`s | `SalesReport` or arithmetic error | **No** |
| `main`/use case | Configuration, gateway | Prints report / errors | **Yes** |

Key condition: data fed into the core must be value-stable. `String` and `Sale` fields in the example are immutable. Lists and Maps exposed by the model also undergo defensive copying.

**Functional core / imperative shell** does not mean the entire path from disk to screen is pure. It means **we know precisely which part is pure for easy reasoning and which part is effectful for lifecycle control**.

## 4. Step 1 — Design Data Contracts Before Reading Files

Identify the data types crossing each boundary:

```text
File/HTTP body
    ↓
List<String>             // Untrusted text
    ↓ decode
DecodeResult
    ├─ RejectedSales     // Row-level errors
    └─ DecodedSales      // Valid Sale data
            ↓ summarize
        SalesReport      // Aggregated values
```

A `Sale` holds:

```java
record Sale(
        LocalDate date,
        String sku,
        int quantity,
        long unitPriceVnd
) {}
```

With invariants:

```text
date != null
sku matches [A-Z][A-Z0-9_-]{0,15}
quantity > 0
unitPriceVnd >= 0
```

We enforce checks directly in the record constructor. Once a valid `Sale` exists, revenue computation never needs to re-check commas in CSV.

### 4.1. Why Not Let the Aggregation Function Take `List<String>`?

A signature like:

```java
long total(List<String> rawLines);
```

forces the aggregator to know CSV splitting, bad date handling, negative counts, and summation all at once. It accumulates too many reasons to change:

- Partner format switches from CSV to JSON.
- SKU validation rules change.
- Aggregation logic changes.
- Error formatting changes.

Splitting into:

```java
DecodeResult decodeCsv(List<String> lines);
SalesReport summarize(List<Sale> sales);
```

lets you swap adapters/formats while keeping **one `Sale` model and one summarization rule**. That is practical reusability, not splitting files for its own sake.

## 5. Step 2 — Define the `RawLinesGateway` Integration Port

A **port** describes the data a use case needs, without exposing filesystem details:

```java
@FunctionalInterface
interface RawLinesGateway {
    List<String> readLines() throws IOException;
}
```

Benefits:

- The use case can receive data from files, HTTP, or a test fake.
- Each adapter owns **opening/closing resources and classifying I/O failures**.
- Decoder and core stay oblivious to `Path`, `Files.lines`, or transport details.
- A single-abstract-method interface can be implemented cleanly with a lambda in tests.

Not every application needs such an interface. If a script has a single one-off file read, adding a port can be needless abstraction. In this exercise, the port has a clear purpose: **swapping external sources without touching pure transformations or requiring files in unit tests**.

### 5.1. Avoid Return Types Holding Unowned Resources

Compare two signatures:

```java
List<String> readLines() throws IOException;
Stream<String> streamLines() throws IOException;
```

`List<String>` states that the adapter **has already read and materialized** the data before returning. Afterward, the use case holds no open file handle.

`Stream<String>` can represent a pipeline holding an open file handle. Callers must know:

- Who **closes the Stream**?
- When does the terminal operation run?
- Can terminal operations run multiple times?
- If the consumer exits early, is the file handle closed?

This lesson picks `List<String>` for bounded small files to **keep lifecycle contracts simple**. Later sections discuss streaming approaches for very large datasets.

## 6. Step 3 — Resource-Managed UTF-8 CSV Adapter

A filesystem adapter's job is **performing the read effect**, not calculating revenue. Sketch:

```java
record CsvFileLines(Path path) implements RawLinesGateway {

    @Override
    public List<String> readLines() throws IOException {
        try (Stream<String> lines =
                     Files.lines(path, StandardCharsets.UTF_8)) {
            return lines.toList();
        }
    }
}
```

Use `try-with-resources` because `Files.lines` opens a Stream backed by an I/O handle. Calling `toList()` alone does not guarantee every Stream closes; **the `try` block** ensures closing on both normal exit and exceptions.

### 6.1. Bound Inputs Before Materializing

The sketch above loads the whole file into memory. For external partner feeds, enforce at least an intake budget. In the standalone example later, the adapter uses:

```java
private static final long MAX_BYTES = 1_048_576L;
private static final int MAX_LINES = 10_000;
```

Before reading, check file size with `Files.size`, then read at most `MAX_LINES + 1` lines to detect exceeding the limit.

Understand the caveats:

- `Files.size(path)` checks size only **at the moment of the call**. The file could grow during reading.
- One gigantic line can consume substantial memory before `Files.lines` yields it.
- `limit(n)` caps **line count**, not decoded byte volume mid-stream.
- Systems facing hostile inputs need **streaming byte limits**, per-line length limits, and consistent handling of concurrent file modifications.

Those caveats do not diminish the adapter's value; they remind us that **resource protection belongs at the I/O boundary**, not inside summation functions.

### 6.2. I/O Errors Are Not Bad CSV Rows

Distinguish:

- File cannot be opened, permission denied, storage error → **`IOException`**.
- File read succeeds, yet a row's date is malformed → **`RejectedSales`** with line number.
- Rows are valid, yet total exceeds `long` → **`ArithmeticException`** or a modeled domain numeric error.

Avoid:

```java
try {
    return Files.readAllLines(path);
} catch (IOException error) {
    return List.of(); // Wrong if it masks a read failure as "empty file."
}
```

That leaves callers unable to tell **failed to read file** from **successfully read an empty file**. Infrastructure failures and data values are distinct states.

## 7. Step 4 — Decode Data via a Pure Transformation

The decoder takes **already-loaded text in memory**, never opening files itself. It returns named outcomes:

```text
DecodedSales(List<Sale>)
RejectedSales(List<RowIssue>)
```

A `RowIssue` holds:

```text
lineNumber: 1-based file line number
code: stable error code for classification
message: safe human-readable description
```

We choose **row-level error accumulation**: when multiple rows are malformed, the decoder returns the full issue list rather than stopping on the first bad row. Still, it **produces no partial report** when errors exist.

### 7.1. Why Not Return `null` or `Optional<List<Sale>>`?

Returning `null` or `Optional.empty()` hides whether the problem was:

- Missing header.
- Zero data rows.
- Invalid date.
- Invalid quantity.
- Wrong column count.
- Invalid SKU.

When the sender needs actionable feedback to fix the file, structured errors provide real business value. `DecodedSales` and `RejectedSales` form a **sum type** using Java 17 `sealed interface` and `record`.

They play a role similar to `Either<Error, Value>` or `Result<Value, Error>` in functional programming, as **JDK 17 has no built-in generic `Result`**. Domain-specific names make intent even clearer here.

### 7.2. Changing Formats Must Not Alter Aggregation Rules

If the partner later switches to JSON, a new adapter/decoder can emit the exact same `List<Sale>`. `SalesCore.summarize` needs zero changes.

The core idea is the **value contract between boundary and core**, not restricting the program to one decoder.

## 8. Step 5 — Aggregation Core Accepts Only Immutable `Sale`s

Core math:

\[
\operatorname{lineAmount}(s)=s.quantity\times s.unitPriceVnd
\]

\[
\operatorname{totalVnd}(sales)=
\sum_{s\in sales}\operatorname{lineAmount}(s)
\]

Per SKU:

\[
\operatorname{totalBySku}(k)=
\sum_{s\in sales,\ s.sku=k}\operatorname{lineAmount}(s)
\]

The function can use a local loop:

```java
long total = 0L;
Map<String, Long> perSku = new TreeMap<>();

for (Sale sale : sales) {
    long amount = Math.multiplyExact(
            sale.unitPriceVnd(), (long) sale.quantity()
    );

    total = Math.addExact(total, amount);
    perSku.merge(sale.sku(), amount, Math::addExact);
}
```

**A loop does not break purity** when mutable structures like `total` and `perSku` are created fresh per call, never shared externally, and published inside an immutable snapshot.

### 8.1. Why Not Use `Double` for Money?

`double` suffers representation errors on many decimal fractions. The example uses **integer VND**, making every addition and multiplication exact within the valid `long` range.

When totals exceed bounds, `Math.addExact` and `Math.multiplyExact` fail deterministically with arithmetic exceptions. If the domain needs larger totals or fractional currency units, use `BigInteger` or `BigDecimal` with explicit scale, rounding, and currency rules.

### 8.2. Prevent Mutable Maps from Escaping

If `SalesReport` holds the mutable `TreeMap` directly, callers can alter totals after return:

```java
Map<String, Long> totals = new TreeMap<>();
// ... compute ...
return new SalesReport(total, totals);
```

A record **does not automatically make contents deeply immutable**. `SalesReport`'s constructor must copy into an unmodifiable map, or use `Map.copyOf` if iteration order does not matter.

In the complete example, we use:

```java
amountBySku = Collections.unmodifiableMap(
        new TreeMap<>(amountBySku)
);
```

This keeps ascending SKU order for CLI output while preventing callers from mutating the published map.

## 9. Complete Standalone Java 17 Program

Below is the complete exercise program. Save it to `ExternalSalesReportDemo.java`. No Spring or external CSV parser library is needed.

The program accepts **one file path** from the command line, reads via the adapter, decodes purely, summarizes purely, and prints the outcome.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Stream;

public final class ExternalSalesReportDemo {

    private ExternalSalesReportDemo() {}

    // =========================================================
    // 1. Domain values: independent of filesystem or HTTP.
    // =========================================================

    public record Sale(
            LocalDate date,
            String sku,
            int quantity,
            long unitPriceVnd
    ) {
        public Sale {
            Objects.requireNonNull(date, "date");
            Objects.requireNonNull(sku, "sku");

            if (!sku.matches("[A-Z][A-Z0-9_-]{0,15}") ||
                    quantity <= 0 ||
                    unitPriceVnd < 0L) {
                throw new IllegalArgumentException(
                        "Invalid sale value"
                );
            }
        }
    }

    public record RowIssue(
            int lineNumber,
            String code,
            String message
    ) {
        public RowIssue {
            if (lineNumber <= 0) {
                throw new IllegalArgumentException(
                        "lineNumber must be positive"
                );
            }
            Objects.requireNonNull(code, "code");
            Objects.requireNonNull(message, "message");
        }
    }

    public sealed interface DecodeResult
            permits DecodedSales, RejectedSales {}

    public record DecodedSales(List<Sale> sales)
            implements DecodeResult {
        public DecodedSales {
            sales = List.copyOf(sales);
        }
    }

    public record RejectedSales(List<RowIssue> issues)
            implements DecodeResult {
        public RejectedSales {
            issues = List.copyOf(issues);
        }
    }

    public record SalesReport(
            int rowsProcessed,
            long unitsSold,
            long totalVnd,
            Map<String, Long> amountBySku
    ) {
        public SalesReport {
            Objects.requireNonNull(amountBySku, "amountBySku");

            // Independent snapshot, unmodifiable externally.
            amountBySku = Collections.unmodifiableMap(
                    new TreeMap<>(amountBySku)
            );
        }
    }

    // =========================================================
    // 2. Port and file adapter: only this section does I/O.
    // =========================================================

    @FunctionalInterface
    public interface RawLinesGateway {
        List<String> readLines() throws IOException;
    }

    public record CsvFileLines(Path path)
            implements RawLinesGateway {

        private static final long MAX_BYTES = 1_048_576L;
        private static final int MAX_LINES = 10_000;

        public CsvFileLines {
            Objects.requireNonNull(path, "path");
        }

        @Override
        public List<String> readLines() throws IOException {
            if (Files.size(path) > MAX_BYTES) {
                throw new IOException("CSV exceeds byte limit");
            }

            try (Stream<String> stream =
                         Files.lines(path, StandardCharsets.UTF_8)) {

                // Read one extra line to detect exceeding the limit.
                List<String> loaded =
                        stream.limit(MAX_LINES + 1L).toList();

                if (loaded.size() > MAX_LINES) {
                    throw new IOException("CSV exceeds line limit");
                }

                return loaded;

            } catch (UncheckedIOException wrapped) {
                // Files.lines can wrap read errors thrown during
                // terminal operations as UncheckedIOException.
                throw wrapped.getCause();
            }
        }
    }

    // =========================================================
    // 3. Pure decoder: List<String> -> DecodeResult.
    // =========================================================

    public static final class CsvDecoder {
        private static final String HEADER =
                "date,sku,quantity,unitPriceVnd";

        private CsvDecoder() {}

        public static DecodeResult decode(List<String> source) {
            Objects.requireNonNull(source, "source");
            List<String> lines = List.copyOf(source);

            if (lines.isEmpty()) {
                return new RejectedSales(List.of(
                        new RowIssue(
                                1,
                                "MISSING_HEADER",
                                "The input is empty"
                        )
                ));
            }

            if (!HEADER.equals(lines.get(0).strip())) {
                return new RejectedSales(List.of(
                        new RowIssue(
                                1,
                                "INVALID_HEADER",
                                "Expected: " + HEADER
                        )
                ));
            }

            List<Sale> parsed = new ArrayList<>();
            List<RowIssue> issues = new ArrayList<>();

            // Index 0 is header; reported line numbers are 1-based.
            for (int i = 1; i < lines.size(); i++) {
                int lineNumber = i + 1;
                String row = lines.get(i);

                // -1 preserves trailing empty fields.
                String[] fields = row.split(",", -1);

                if (fields.length != 4) {
                    issues.add(new RowIssue(
                            lineNumber,
                            "COLUMN_COUNT",
                            "Expected exactly 4 columns"
                    ));
                    continue;
                }

                try {
                    LocalDate date =
                            LocalDate.parse(fields[0].strip());

                    String sku = fields[1].strip();

                    int quantity = Integer.parseInt(
                            fields[2].strip()
                    );

                    long unitPrice = Long.parseLong(
                            fields[3].strip()
                    );

                    parsed.add(new Sale(
                            date, sku, quantity, unitPrice
                    ));

                } catch (DateTimeParseException |
                         IllegalArgumentException invalid) {
                    // Only format/value errors become row issues;
                    // never swallow arbitrary RuntimeExceptions.
                    issues.add(new RowIssue(
                            lineNumber,
                            "INVALID_ROW",
                            "Invalid date, SKU, quantity or price"
                    ));
                }
            }

            if (parsed.isEmpty() && issues.isEmpty()) {
                issues.add(new RowIssue(
                        2,
                        "NO_DATA_ROWS",
                        "At least one sale row is required"
                ));
            }

            // Never return partial data if any errors exist.
            if (!issues.isEmpty()) {
                return new RejectedSales(issues);
            }

            return new DecodedSales(parsed);
        }
    }

    // =========================================================
    // 4. Functional core: List<Sale> -> SalesReport.
    // =========================================================

    public static final class SalesCore {
        private SalesCore() {}

        public static SalesReport summarize(
                List<Sale> source
        ) {
            Objects.requireNonNull(source, "source");

            // Sale is an immutable value.
            List<Sale> sales = List.copyOf(source);

            long totalVnd = 0L;
            long unitsSold = 0L;
            Map<String, Long> bySku = new TreeMap<>();

            for (Sale sale : sales) {
                long lineAmount = Math.multiplyExact(
                        sale.unitPriceVnd(),
                        (long) sale.quantity()
                );

                totalVnd = Math.addExact(
                        totalVnd, lineAmount
                );

                unitsSold = Math.addExact(
                        unitsSold, (long) sale.quantity()
                );

                bySku.merge(
                        sale.sku(),
                        lineAmount,
                        Math::addExact
                );
            }

            return new SalesReport(
                    sales.size(),
                    unitsSold,
                    totalVnd,
                    bySku
            );
        }
    }

    // =========================================================
    // 5. Imperative shell: wiring and output.
    // =========================================================

    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println(
                    "Usage: java ExternalSalesReportDemo <csv-path>"
            );
            return;
        }

        RawLinesGateway gateway =
                new CsvFileLines(Path.of(args[0]));

        try {
            List<String> rawLines = gateway.readLines();

            DecodeResult decoded =
                    CsvDecoder.decode(rawLines);

            if (decoded instanceof RejectedSales rejected) {
                for (RowIssue issue : rejected.issues()) {
                    System.err.printf(
                            "line=%d code=%s message=%s%n",
                            issue.lineNumber(),
                            issue.code(),
                            issue.message()
                    );
                }
                return;
            }

            DecodedSales accepted = (DecodedSales) decoded;

            SalesReport report =
                    SalesCore.summarize(accepted.sales());

            System.out.println(
                    "rows=" + report.rowsProcessed()
            );
            System.out.println(
                    "units=" + report.unitsSold()
            );
            System.out.println(
                    "totalVnd=" + report.totalVnd()
            );

            report.amountBySku().forEach(
                    (sku, amount) ->
                            System.out.println(
                                    sku + "=" + amount
                            )
            );

        } catch (IOException sourceFailure) {
            System.err.println(
                    "SOURCE_IO_ERROR: " +
                    sourceFailure.getClass().getSimpleName()
            );
        } catch (ArithmeticException overflow) {
            System.err.println(
                    "AMOUNT_OVERFLOW: cannot represent the report"
            );
        }
    }
}
```

### 9.1. Key Points When Reading the Program

**`CsvFileLines` has no knowledge of `Sale`.** It only produces a UTF-8 line snapshot under a bounded contract.

**`CsvDecoder` has no knowledge of `Path` or HTTP.** Identical line lists yield identical decode outputs under the stated input contract.

**`SalesCore` has no knowledge of CSV.** It computes solely on immutable `Sale` records. It can be called from files, JSON, a fake, or directly in unit tests.

**`main` is not pure.** It builds the gateway, reads files, branches on outcomes, and writes to stdout/stderr. That is a cleanly organized effect shell, not a design flaw.

### 9.2. Why Is Using a Loop in the Core Still Sound?

Some believe functional programming forces writing:

```java
sales.stream().collect(...);
```

In reality, **observable behavior** is what counts. Inside `SalesCore.summarize`:

- `totalVnd`, `unitsSold`, and `bySku` are created fresh per call.
- Zero mutable computation objects escape externally.
- Source `Sale` data is never mutated.
- `SalesReport` captures an unmodifiable copy of the Map.

Thus, under our value model, summarization is **pure** despite using local mutable variables in its implementation. A custom collector may fit other problems, yet would complicate tracing this example just to avoid `for`.

### 9.3. Intentionally Chosen Error Policies

`CsvDecoder.decode` accumulates all detectable **row-level** errors and returns `RejectedSales` if at least one exists. It never feeds partially parsed data into the core.

`SalesCore.summarize` uses `Exact` arithmetic so numeric failures surface as `ArithmeticException`. `main` handles this distinctly rather than turning it into a CSV syntax error.

Mid-read or open failures remain `IOException`. This taxonomy tells users and monitoring whether **to fix input data**, **fix the integration source**, or **widen monetary numeric types**.

## 10. Step 6 — Running the Example on Sample Data

Create `sales.csv` with the contents from section 2 alongside `ExternalSalesReportDemo.java`.

On an environment with JDK 17 or higher, compile and run:

```bash
javac -encoding UTF-8 ExternalSalesReportDemo.java
java ExternalSalesReportDemo sales.csv
```

If the path contains spaces, wrap it in quotes:

```text
java ExternalSalesReportDemo "D:\Data Files\sales.csv"
```

Illustrative output:

```text
rows=3
units=4
totalVnd=340000
BOOK=300000
PEN=40000
```

These are instructions for learners running in their own lab project. Code examples target Java 17; actual compilation and testing require a matching JDK, paths, and dependencies in your runtime environment.

### 10.1. Trying Failure Cases

**Missing header:**

```csv
2026-12-01,BOOK,2,100000
```

Expected: `line=1`, code `INVALID_HEADER`. The file must not mistake the first data row for a valid header.

**Row with negative quantity:**

```csv
date,sku,quantity,unitPriceVnd
2026-12-01,BOOK,-2,100000
```

Expected: `line=2`, code `INVALID_ROW`; no success report produced.

**Wrong column count and invalid date across two rows:**

```csv
date,sku,quantity,unitPriceVnd
2026-13-01,BOOK,2,100000
PEN,1,40000
```

Expected: at least two `RowIssue`s for lines 2 and 3, because the decoder **accumulates errors** rather than stopping at the first bad row.

**Unreadable file:**

```text
java ExternalSalesReportDemo missing-file.csv
```

Expected: a `SOURCE_IO_ERROR` message. Never turn it into `NO_DATA_ROWS`, because distinguishing *could not read source* from *read a header-only file* is critical.

**Amount overflow:**

```csv
date,sku,quantity,unitPriceVnd
2026-12-01,BIG,2,9223372036854775807
```

The row is valid in shape and individual fields, yet `2 × Long.MAX_VALUE` exceeds `long`. Expected: `AMOUNT_OVERFLOW`, not a negative total or SKU error.

### 10.2. Note on Exit Codes

`main` above only prints a message and returns. It **does not yet define exit codes for batch schedulers**. A production CLI should define distinct exit statuses for success, data validation errors, I/O errors, and arithmetic failures, and cover that contract with integration tests.

Never treat printing a line to stderr as a complete operational policy.

## 11. Step 7 — Unit Testing the Decoder Without Opening Files

A pure transformation core shines because it can be tested directly with in-memory strings.

Place `ExternalSalesReportDemo.java` in the main source set of a JUnit 5 project; the test example below can be saved as `ExternalSalesReportDemoTest.java` in the test source set.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;

class ExternalSalesReportDemoTest {

    @Test
    void decodesValidRowsWithoutFileAccess() {
        List<String> raw = List.of(
                "date,sku,quantity,unitPriceVnd",
                "2026-12-01,BOOK,2,100000",
                "2026-12-01,PEN,1,40000",
                "2026-12-02,BOOK,1,100000"
        );

        var decoded =
                ExternalSalesReportDemo.CsvDecoder.decode(raw);

        var accepted = assertInstanceOf(
                ExternalSalesReportDemo.DecodedSales.class,
                decoded
        );

        assertEquals(3, accepted.sales().size());

        var report = ExternalSalesReportDemo.SalesCore
                .summarize(accepted.sales());

        assertEquals(3, report.rowsProcessed());
        assertEquals(4L, report.unitsSold());
        assertEquals(340_000L, report.totalVnd());

        assertEquals(
                Map.of("BOOK", 300_000L, "PEN", 40_000L),
                report.amountBySku()
        );
    }

    @Test
    void rejectsAllRowsWhenAnyRowIsInvalid() {
        List<String> raw = List.of(
                "date,sku,quantity,unitPriceVnd",
                "2026-13-01,BOOK,2,100000",
                "2026-12-02,PEN,-1,40000",
                "2026-12-02,BOOK,1,100000"
        );

        var decoded =
                ExternalSalesReportDemo.CsvDecoder.decode(raw);

        var rejected = assertInstanceOf(
                ExternalSalesReportDemo.RejectedSales.class,
                decoded
        );

        assertEquals(2, rejected.issues().size());
        assertEquals(2, rejected.issues().get(0).lineNumber());
        assertEquals(3, rejected.issues().get(1).lineNumber());
    }

    @Test
    void reportsInvalidHeaderSeparately() {
        var decoded =
                ExternalSalesReportDemo.CsvDecoder.decode(
                        List.of("WRONG,HEADER")
                );

        var rejected = assertInstanceOf(
                ExternalSalesReportDemo.RejectedSales.class,
                decoded
        );

        assertEquals(
                "INVALID_HEADER",
                rejected.issues().get(0).code()
        );
    }

    @Test
    void pureCoreDoesNotChangeInputList() {
        var date = LocalDate.parse("2026-12-01");

        List<ExternalSalesReportDemo.Sale> mutable =
                new ArrayList<>(List.of(
                        new ExternalSalesReportDemo.Sale(
                                date, "BOOK", 2, 100_000L
                        )
                ));

        List<ExternalSalesReportDemo.Sale> before =
                List.copyOf(mutable);

        var report = ExternalSalesReportDemo.SalesCore
                .summarize(mutable);

        assertEquals(before, mutable);
        assertEquals(200_000L, report.totalVnd());

        assertThrows(
                UnsupportedOperationException.class,
                () -> report.amountBySku()
                        .put("OTHER", 10L)
        );
    }

    @Test
    void multiplicationOverflowFailsExplicitly() {
        var one = new ExternalSalesReportDemo.Sale(
                LocalDate.parse("2026-12-01"),
                "BIG",
                2,
                Long.MAX_VALUE
        );

        assertThrows(
                ArithmeticException.class,
                () -> ExternalSalesReportDemo.SalesCore
                        .summarize(List.of(one))
        );
    }

    @Test
    void reorderingSalesDoesNotChangeTotals() {
        var date = LocalDate.parse("2026-12-01");

        List<ExternalSalesReportDemo.Sale> source =
                List.of(
                        new ExternalSalesReportDemo.Sale(
                                date, "BOOK", 2, 100_000L
                        ),
                        new ExternalSalesReportDemo.Sale(
                                date, "PEN", 1, 40_000L
                        )
                );

        List<ExternalSalesReportDemo.Sale> reversed =
                new ArrayList<>(source);

        java.util.Collections.reverse(reversed);

        assertEquals(
                ExternalSalesReportDemo.SalesCore
                        .summarize(source),
                ExternalSalesReportDemo.SalesCore
                        .summarize(reversed)
        );
    }
}
```

### 11.1. What Do These Unit Tests Prove?

- The decoder separates valid data from bad rows.
- The summarization core returns exact known values.
- Source lists remain unmutated.
- Returned Maps reject mutation.
- Overflow surfaces explicitly instead of silently corrupting totals.
- Reordering rows does not alter totals in this aggregation problem.

These tests **do not automatically prove the whole program is purely side-effect-free**: code review is still needed to verify no loggers, clocks, or globals crept in. Still, testing the decoder and core without files or databases confirms the boundary between logic and I/O is well drawn.

### 11.2. Metamorphic Relations and Preconditions

The relation:

\[
summarize(permutation(sales))=summarize(sales)
\]

holds because the current calculation sums totals per SKU, ignores transaction order, and uses exact integer arithmetic within non-overflowing bounds. If dates/times drive promotion rules or an aggregator returns a **top-N list with order-dependent tie-breaks**, that relation may need revision.

Never adopt a metamorphic relation just because it "looks reasonable"; prove it from the **business contract**.

## 12. Testing the Integration Layer Separately with Temporary Files

Testing a pure decoder does not prove files open and close properly. We need **focused adapter integration tests**, without booting an entire application stack.

JUnit 5 provides `@TempDir` to create a temporary directory scoped to the test.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class CsvFileLinesIntegrationTest {

    @TempDir
    Path tempDir;

    @Test
    void readsUtf8LinesFromRealFile() throws IOException {
        Path input = tempDir.resolve("sales.csv");

        Files.writeString(
                input,
                "date,sku,quantity,unitPriceVnd\n" +
                "2026-12-01,BOOK,2,100000\n",
                StandardCharsets.UTF_8
        );

        var gateway =
                new ExternalSalesReportDemo.CsvFileLines(input);

        assertEquals(
                List.of(
                        "date,sku,quantity,unitPriceVnd",
                        "2026-12-01,BOOK,2,100000"
                ),
                gateway.readLines()
        );
    }

    @Test
    void missingFileIsAnIoFailure() {
        Path absent = tempDir.resolve("missing.csv");

        var gateway =
                new ExternalSalesReportDemo.CsvFileLines(absent);

        assertThrows(
                IOException.class,
                gateway::readLines
        );
    }
}
```

These two tests verify **the filesystem adapter specifically**. They do not replace unit tests for decoding or summarizing. Edge cases like UTF-8 BOMs, invalid encodings, or files mutated mid-read need additional tests if part of your product contract.

### 12.1. Why Not Mock `Files.lines` in Core Tests?

If a test verifying `unitPrice × quantity` has to mock `Files.lines`, the core is probably unnecessarily coupled to I/O. Putting **I/O tests on the adapter** and **value tests on the core** makes suites faster and failure attribution sharper.

## 13. Testing Orchestration with a Fake Gateway

A single-method port can be implemented with a lambda:

```java
ExternalSalesReportDemo.RawLinesGateway fake = () ->
        List.of(
                "date,sku,quantity,unitPriceVnd",
                "2026-12-01,BOOK,2,100000"
        );

List<String> input = fake.readLines();

var decoded =
        ExternalSalesReportDemo.CsvDecoder.decode(input);
```

No real file is needed to test the **read from port → decode → summarize** pipeline at the application service level.

To test distinguishing infrastructure failures from data errors, have a fake throw `IOException`:

```java
ExternalSalesReportDemo.RawLinesGateway failing = () -> {
    throw new IOException("Simulated source failure");
};
```

A test can invoke the use case with this fake and assert the source failure **is not turned into `RejectedSales(NO_DATA_ROWS)`**.

### 13.1. Why Not Build a Generic Pipeline Framework Yet?

It is tempting to introduce `Pipeline<I,O,E,F>`, dozens of adapters, and generic combinators just to wire three steps. That often makes debugging harder.

In this exercise:

- `RawLinesGateway` has a clear role: **swapping the data source**.
- `CsvDecoder.decode` has a clear role: **decoding with row-level errors**.
- `SalesCore.summarize` has a clear role: **pure aggregation**.

Those three domain concepts express the workflow clearly. Consider orchestration abstractions only when a real codebase has many repetitive flows sharing uniform policies.

## 14. Distinguishing Read Errors, Data Errors, and Business Errors

A common integration bug is collapsing every failure into an empty value:

```java
// Avoid:
// try { return loadAndParse(path); }
// catch (Exception e) { return List.of(); }
```

This makes "file missing," "file has zero sales," and "file is corrupted" look identical. A zero-revenue report can be a **false success**.

Classification table:

| Event | Detecting Layer | Lesson Response | Should It Be Treated as Empty List? |
| --- | --- | --- | --- |
| File does not exist | Adapter | `IOException` | No |
| Unreadable due to permissions | Adapter | `IOException` | No |
| File exceeds illustrative size limit | Adapter | `IOException` with limit message | No |
| Missing or wrong header | Pure decoder | `RejectedSales` | No |
| Bad date or negative quantity | Pure decoder | `RowIssue` with line number | No |
| Header-only file | Pure decoder | `NO_DATA_ROWS` | No per lesson policy |
| Valid rows, sum exceeds `long` | Pure core | `ArithmeticException` | No |
| Valid data within bounds | Pure core | `SalesReport` | Can have 0 total if unit prices are 0 |

A production system might allow **empty reports** or **partial batch imports**. If you adopt that policy, update both the contract and tests explicitly—never achieve it by swallowing arbitrary exceptions.

### 14.1. Two Error Categories Have Different Remedies

`RejectedSales` represents errors **in successfully read input content**. This is data feedback that users or partners can fix.

`IOException` is a **source communication error**. It may call for retries, permission checks, connectivity checks, or operational alerts.

`ArithmeticException` is a **representation/algorithmic domain error**. Applications may map it to a domain status like `AMOUNT_OVERFLOW`, but should never catch everything and label it "invalid CSV row."

Preserving root causes makes retry orchestration and alerting far more reliable.

## 15. Keep Adapter Errors and State Out of the Core

Do not turn an aggregation function into:

```java
// Sketch to avoid.
static SalesReport summarize(
        Path path,
        Clock clock,
        HttpClient http,
        DataSource database
) {
    // Read file + read time + call HTTP/DB + compute.
}
```

Such a signature couples aggregation rules to unnecessary external resources.

Better approach:

```java
SalesReport report = SalesCore.summarize(validatedSales);
```

where `validatedSales` contains values already prepared by the adapter and decoder. The core knows nothing about **which disk file**, **when an API was called**, or **which transaction is open**.

### 15.1. A Function Can Be Pure with Either a Stream or a Loop

Two implementations:

```java
long totalByLoop(List<Sale> rows) { /* local loop */ }

long totalByStream(List<Sale> rows) {
    return rows.stream()
            .mapToLong(row -> Math.multiplyExact(
                    row.unitPriceVnd(), (long) row.quantity()
            ))
            .reduce(0L, Math::addExact);
}
```

can have identical value semantics. What matters is **side-effect-free callbacks**, stable inputs, and a contract-compliant reduction.

Never put logging, DB writes, or static mutation inside `map` and call the pipeline pure merely because it uses a Stream.

## 16. Extension Practice: Swapping File Input for HTTP

Suppose a partner later serves the exact same CSV over an HTTP endpoint. New structure:

```mermaid
flowchart LR
    A["CsvFileLines"] --> C["RawLinesGateway"]
    B["HttpCsvLines"] --> C
    C --> D["CsvDecoder"]
    D --> E["SalesCore"]
    E --> F["SalesReport"]
```

In Java 17, you can build an adapter with `java.net.http.HttpClient`. Sketch:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;

final class HttpCsvLines
        implements ExternalSalesReportDemo.RawLinesGateway {

    private final HttpClient client;
    private final URI uri;

    HttpCsvLines(HttpClient client, URI uri) {
        this.client = java.util.Objects.requireNonNull(client);
        this.uri = java.util.Objects.requireNonNull(uri);
    }

    @Override
    public List<String> readLines() throws IOException {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8
                    )
            );

            if (response.statusCode() != 200) {
                throw new IOException(
                        "Unexpected HTTP status: " +
                        response.statusCode()
                );
            }

            return response.body().lines().toList();

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException(
                    "HTTP request interrupted",
                    interrupted
            );
        }
    }
}
```

**This is only an illustrative adapter, not production-hardened.** `BodyHandlers.ofString` buffers the entire body in memory before `lines()` runs. A production version must bound response bytes while streaming, handle statuses/redirects/auth, backpressure, retries, and overall deadlines. Never use `completeOnTimeout` or an empty fallback to disguise network errors as "zero transactions."

Crucially: **`CsvDecoder.decode` and `SalesCore.summarize` need zero changes** when replacing `CsvFileLines` with `HttpCsvLines`, provided the adapter honors the line-list contract.

### 16.1. Separate Time and Authentication from Computation

If an API requires a token, configure authentication at the HTTP adapter boundary; never pass tokens into `SalesCore`. If reports filter transactions by date range, pass the date bounds explicitly into a pure filter function or value policy.

Never call `Instant.now()` inside the core to guess today's date. The application shell reads an injected `Clock` and passes the target `LocalDate` into the core.

## 17. Streaming Large Datasets: Trading Simplicity for Memory

The demo materializes the entire file into `List<String>` and then `List<Sale>`. That carries costs:

- Retaining raw text lines on the heap.
- Retaining decoded record lists.
- Allocating the aggregation Map.
- Higher GC pressure and `OutOfMemoryError` risk on huge files.

For large inputs, process incrementally:

```text
Open input resource
   ↓
Read one line / bounded chunk
   ↓
Pure decode one row or chunk
   ↓
Update bounded accumulator
   ↓
Close resource in finally / try-with-resources
   ↓
Publish immutable final report
```

The tension is wanting **all errors accumulated** while **not buffering every line**. You can cap retained errors and flag "additional errors truncated," or write errors to a separately managed sink. Any I/O error sink belongs in the shell, **no longer in the pure core**.

### 17.1. A Collector Does Not Manage Resource Lifecycles

Writing:

```java
try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
    return lines
            .skip(1)
            .map(this::parse)
            .collect(myCollector);
}
```

still requires specifying:

- Does the parser return a value or an error?
- Does one bad row abort the pipeline or accumulate?
- Does the collector mutate shared state?
- Does the Stream close cleanly on exception?
- Can parallel reduction preserve source line numbers and error order?

`myCollector` and `parse` are placeholders. Not every pipeline using `collect` is automatically pure in implementation; purity depends on **observable semantics, ownership, and callbacks**.

### 17.2. Paginated Processing

For databases or paginated APIs, one strategy is:

1. Adapter fetches page `N`.
2. Maps into value DTOs.
3. Pure core summarizes each page.
4. Merges page summaries via an **appropriately associative** operation.
5. Continues until data is exhausted.
6. Closes/releases resources promptly.

For per-SKU sums, maps merge cleanly by summing per-key amounts with `Math.addExact`. Yet if policies require **medians**, **top-K**, or order sensitivity, page summaries cannot be merged by simple addition.

## 18. Lazy Evaluation and External Resources

Java Streams enable lazy computation. Yet file streams and other I/O resources have **bounded lifetimes**.

An error-prone pattern:

```java
Stream<String> openLines(Path path) throws IOException {
    return Files.lines(path, StandardCharsets.UTF_8);
}
```

If callers forget to close the returned Stream, file handles leak. If a service returns a Stream tied to a database transaction that closes before consumption, failures happen later at runtime.

Safe pattern for small sources:

```java
List<String> loadLines(Path path) throws IOException {
    try (Stream<String> stream =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return stream.toList();
    }
}
```

This adapter method is **impure** because it opens a file, yet has a **clear lifecycle contract**: before returning, the resource is consumed and closed. The decoder receives an ordinary list.

For large sources, design an API accepting a callback scoped inside the resource lifetime:

```java
void withLines(
        Path path,
        java.util.function.Consumer<Stream<String>> consumer
) throws IOException {
    try (Stream<String> stream =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        consumer.accept(stream);
    }
}
```

This keeps ownership inside the adapter, yet **callers must not save the Stream and consume it after the callback exits**. You must also define exception, backpressure, and threading policies. Callback-scoped APIs add complexity; use them only when actually needed.

## 19. Immutable Datasets and the Limits of `List.copyOf`

`List.copyOf` creates a list unmodifiable through the `List` API. Keep two caveats in mind.

### 19.1. Container Copying Is Not Deep Copying

`Sale` in our example contains `LocalDate`, `String`, and primitives, so it behaves as an immutable value. If `Sale` contained:

```java
record Attachment(byte[] content) {}
```

the byte array could still be mutated. To achieve value purity, copy defensively in constructors and accessors, or pick an immutable byte wrapper.

### 19.2. No Atomic Snapshot Over a Concurrently Mutated Source

If another thread mutates an `ArrayList` while `List.copyOf` runs, the copy is not guaranteed to be a consistent snapshot. Purity of computation over value lists **does not eliminate the need for ownership and synchronization** at the data-intake boundary.

Therefore:

- Adapters must ensure consistent input snapshots.
- The core must never receive mutable collections concurrently modified elsewhere.
- Value-semantic data records simplify concurrency contracts considerably.

## 20. Determinism and Bug Reproducibility

A major advantage of a pure core is reproducing bugs solely from **input values**, without recreating a file server's state at an instant in time.

Example erroneous report:

```text
Input sales:
  Sale(2026-12-01, "BOOK", 2, 100000)
  Sale(2026-12-01, "PEN",  1,  40000)

Policy:
  sum by SKU, no discount

Expected total:
  240000
```

We can feed those exact records directly to `SalesCore.summarize` in a unit test. If the bug lies in CSV decoding, reproduce with two text lines. If it lies in filesystem access, test the gateway with a temporary file or failing fake.

### 20.1. Isolating Bugs by Boundary

```mermaid
flowchart TD
    A["Wrong or missing report"] --> B{"Did gateway read data?"}
    B -->|No| C["Check file/HTTP/DB, permissions, timeouts"]
    B -->|Yes| D{"Did decoder accept?"}
    D -->|No| E["Inspect RowIssue and format contract"]
    D -->|Yes| F{"Did core satisfy invariants?"}
    F -->|No| G["Reproduce with List<Sale> and unit tests"]
    F -->|Yes| H["Check output formatting, mapping, and source snapshot"]
```

A program that opens files and calculates money inside one long callback tangles all failure modes together. Layering tells you **where to place breakpoints and what data to preserve**.

### 20.2. Never Log Sensitive Data Arbitrarily

For reproducibility, log **error codes, line numbers, counts, and anonymized sample data** rather than raw files holding customer PII or sensitive commercial figures. `RowIssue` messages in the demo intentionally avoid echoing raw input lines.

## 21. From Pure Decoder to Function Composition

`CsvDecoder.decode` has shape:

```text
List<String> → DecodeResult
```

`SalesCore.summarize` has shape:

```text
List<Sale> → SalesReport
```

They **cannot** be chained directly via `Function.andThen` without handling decoding failure: the decoder does not simply return `List<Sale>`.

We can express the composition at the data-type level:

```text
decode(rawLines) =
    RejectedSales(issues)  → preserve errors
    DecodedSales(sales)    → summarize(sales)
```

This is the intuition behind `flatMap`/`bind` on a `Result/Either` context: proceed only on success, otherwise short-circuit with the error.

Still, **you do not need a Monad framework immediately** for this three-step exercise. Branching on a sealed type with `instanceof` can be clearer. Once a codebase has many workflows sharing uniform error-chaining rules, a standardized `Result<T,E>` abstraction earns its keep.

### 21.1. Distinguish Two Kinds of "Success"

- `DecodedSales`: **data valid in representation and invariants**.
- `SalesReport`: **arithmetically successful aggregation**.

A batch can have valid individual rows whose sum overflows `long`. Never infer from successful decoding that summarization is guaranteed to succeed for every range.

## 22. Common Design Mistakes

**"Reading a file is just a helper; call it anywhere data is needed."** This couples domain logic to external sources, hurting testability and resource control.

**"Have the adapter return an empty list on `IOException` so callers don't catch."** That masks source failures as valid empty datasets.

**"Calling `Files.lines(...).toList()` automatically closes the file."** No. Wrap Streams in `try-with-resources` or an equivalent closing contract.

**"`Stream` always saves RAM even when ending in `toList()`."** No. `toList()` materializes the whole result in memory.

**"Reading CSV and calling `split(",")` is a general CSV parser."** No. Quoted fields with commas or newlines, escapes, and BOMs require a proper parser.

**"Turning every error into `Optional.empty()` is functional."** No. It drops causes and risks false-positive empty reports.

**"Just filter out one bad row and sum the rest."** Only when the business explicitly specifies partial-import semantics. Here, the whole batch is rejected.

**"Records are automatically deeply immutable."** No. If a record holds a mutable List, Map, or array, copy defensively.

**"Using a loop in `SalesCore` makes it impure."** No. Confined local mutation creates zero externally observable side effects.

**"`Math.multiplyExact` alone guarantees a correct report."** It only catches overflow. You still must validate SKUs, quantities, currency units, price authority, and policies.

**"Only CSV tests using real files verify business logic."** No. Core and decoder are tested in memory; file tests target the adapter.

**"Having a port means adapter tests aren't needed."** No. Interfaces define boundaries; they do not prove real connections handle encoding, status codes, timeouts, or resource cleanup.

**"Switching from File to HTTP means rewriting the aggregator."** Not when both adapters/decoders produce the same `Sale` type.

**"An HTTP timeout means the partner action definitely didn't run."** No. For side-effecting calls, timeouts leave external state uncertain; design retries and idempotency accordingly.

**"Every data type must be a generic abstraction."** No. Clearly named domain types like `Sale`, `RowIssue`, and `SalesReport` often suffice.

**"Pure functions guarantee thread safety for all inputs."** Only when inputs and dependencies follow value semantics without concurrent mutation; ownership still matters.

## 23. Exercise Completion Checklist

Before considering an integration pipeline complete, check:

- [ ] Is there a **port/adapter** for external sources, keeping domain code free of opening files/connections?
- [ ] Is **resource ownership** and closing responsibility explicit?
- [ ] Are charset, date format, and currency units contracted?
- [ ] Are input size limits and large-input strategies in place?
- [ ] Does the decoder **perform zero I/O** while validating bad data?
- [ ] Are source errors **distinct** from data errors and arithmetic errors?
- [ ] Does the core accept only validated **value types**?
- [ ] Is aggregation free of shared mutable state?
- [ ] Do exposed Lists/Maps undergo defensive copying, with elements immutable by contract?
- [ ] Are errors and bad rows never silently swallowed without an explicit policy?
- [ ] Do decoder and core unit tests run without files or networks?
- [ ] Is the adapter tested with temporary files and read failures?
- [ ] When swapping adapters, do core signatures and tests remain **untouched**?
- [ ] Can readers distinguish **data flow** from **effect flow** in the application?

## 24. Applied Exercises

### Exercise 1 — Redraw the Boundaries

From `ExternalSalesReportDemo`, diagram the three zones: adapter, decoder, and core. Identify which data/resources each owns and which exceptions or error values each can produce.

### Exercise 2 — Replace the File Adapter with a Fake

Create a `RawLinesGateway` lambda returning a fixed `List<String>`. Run decoder and core through it, proving tests **never touch the filesystem**. Create a second fake throwing `IOException` and explain why returning `List.of()` in error branches is wrong.

### Exercise 3 — Explain Multi-Row CSV Errors

Edit a CSV to have two distinct bad rows. Verify `RejectedSales.issues()` reports both line numbers. Why is `split(",", -1)` useful when a trailing field is blank? Why is that split still insufficient for quoted CSV fields?

### Exercise 4 — Distinguish Header-Only from Empty File

Test two inputs: `List.of()` and `List.of("date,sku,quantity,unitPriceVnd")`. Compare decoder error codes. If the business allows valid zero-sale reports, where must the contract and tests change?

### Exercise 5 — Test Defensive Copying

Build an `ArrayList<Sale>`, call `SalesCore.summarize`, and then mutate the original list. Does the returned report change? Try `report.amountBySku().put(...)` and explain `Collections.unmodifiableMap(new TreeMap<>(...))`.

### Exercise 6 — Catching Overflow at Each Step

Create two cases:

1. One row whose `quantity × unitPriceVnd` exceeds `Long.MAX_VALUE`.
2. Individual rows that fit, while **their sum across rows** exceeds the limit.

Confirm both throw `ArithmeticException`. Why must you never replace `Math.addExact` with `+` to "get past" the error?

### Exercise 7 — Metamorphic Testing for Per-SKU Totals

Take a valid `List<Sale>` and a permutation of it. Compare both `SalesReport`s with `assertEquals`. State the preconditions of this relation and explain when input order could matter in another business problem.

### Exercise 8 — Add Date-Range Filtering

Write a pure function:

```java
List<Sale> selectByDateRange(
        List<Sale> source,
        LocalDate fromInclusive,
        LocalDate toExclusive
);
```

Check `fromInclusive.isBefore(toExclusive)`, protect inputs via immutable values, and return an unmodifiable snapshot. Never call `LocalDate.now()` inside the function. Write boundary-date tests.

### Exercise 9 — Add an HTTP Source

Write an `HttpClient` adapter implementing `RawLinesGateway`. Distinguish non-200 HTTP statuses, timeouts, parse errors, BOM/encoding issues, and oversized response bodies. Explain how to **bound body bytes before buffering the whole payload in RAM** instead of slicing a list afterward.

### Exercise 10 — Integrating a Database

Replace the file source with a repository querying transactions from a database. Should JPA entities with lazy fields pass directly into the core? Design an immutable `Sale` DTO at the transaction boundary, specifying when materialization and resource closing occur.

### Exercise 11 — Partial Import vs. Full Rejection

This exercise rejects the whole batch on a single bad row. Propose a new result type allowing partial imports while still reporting valid row count, invalid row count, and the error list. Describe the business risks of silently dropping rows.

### Exercise 12 — Designing a Streaming Pipeline

For huge files that cannot be materialized whole, propose chunked reading, per-chunk decoding, per-SKU revenue merging, error capping, and cleanup on exceptions. Explain why a parallel collector alone does not solve line numbering, error ordering, and resource ownership.

### Exercise 13 — Separating Pricing Policy from Raw Data

Partners supply `unitPriceVnd` in the file. If that data were used to bill customers, how should prices be verified or reconciled? State where an authoritative price catalog should be read and how verified prices feed `Sale` or `PricedSale` into the pure core.

### Exercise 14 — Tracing a Production Bug

A report shows 0 revenue even though the actual file contains many rows. Design an investigation checklist: did the gateway read cleanly, did the decoder reject, what were line counts/input metrics, did the core miscalculate, or did output mapping fail? Specify which metadata to log without leaking sensitive data.

### Exercise 15 — Trade-Offs of Adding Layers

A developer proposes `FileReaderProviderFactory<S, T, R>`, `GenericTransformerExecutor`, and `UniversalResultAdapter` just to run these three steps. Evaluate which abstractions genuinely hide variation, enforce invariants, or remove duplication, and which layers hinder debugging without adding value.

### Self-Check Question

**If `SalesCore.summarize` never reads files itself, does the entire application become a pure function?**

**No.** The application still performs side effects in `RawLinesGateway` and when printing or saving results. What is achieved is **effect containment**: the adapter opens and closes resources, the decoder/core transform values strictly from explicit inputs, and the shell handles errors and output. That makes the computational core easy to reason about, reuse, and unit test independently.

## 25. Summary

This exercise shows how to pair **reading external data** with a **pure transformation core** without pretending files, HTTP, or databases are pure functions.

Three principles to keep:

1. **Place I/O in an integration layer with explicit contracts.** Adapters own opening/closing resources, input bounds, and preserving read errors instead of turning them into empty data.
2. **Turn external inputs into validated values.** Decoders take text and return immutable `Sale` lists or row-numbered errors, never dropping errors or losing root causes.
3. **Keep computation independent of its source.** `SalesCore.summarize` accepts values and returns an immutable `SalesReport`, knowing nothing about CSV files, APIs, threads, or transactions.

That is the pragmatic boundary of functional programming: **do not eliminate necessary side effects—contain them where they can be managed; do not force every line into lambdas—make critical transformations deterministic, composable, and testable**. When replacing files with an API or database, the integration layer changes while the domain core stays intact.
