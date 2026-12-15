# Building a File-Processing CLI Application with `record` and Collections in Java 27

In the **Integration Projects** chapter of the **Java 27** track, we will build a practical command-line program using exclusively the **Java Standard Library** to **read UTF-8 files, validate data, represent each row as a `record`, filter and aggregate with collections, and write a deterministically ordered report**.

The project is named **Expense CLI**: it accepts a personal expense file in TSV (*tab-separated values*) format, validates each transaction, and generates a total amount report by category. No Spring, database, network, or external runtime dependencies are required.

The goal is not merely running a file-reading loop. A reliable CLI must address the **input data contract**, **error handling with line numbers**, **accurate monetary amounts**, **consistent results across repeated runs**, **resource closing**, and especially **never corrupting the output file when a step fails**.

All language/API features used here are current in Java 27: `record` (stable since Java 16), `List`, `Map`, `Set`, Stream API, `BigDecimal`, `LocalDate`, `Path`, `Files`, `StandardCharsets.UTF_8`, and `try-with-resources`. No preview features are required.

## 1. Product Requirements and Expected Output

The application supports two commands:

```text
validate <input.tsv>

report <input.tsv> <output.tsv> [--from=YYYY-MM-DD] [--to=YYYY-MM-DD]
```

- `validate`: reads the entire input, validates the header, data types, and duplicate IDs; **creates no new file**.
- `report`: validates the input first, filters by date range if provided, groups by category, sums amounts, and writes a report file.
- `--from` and `--to` are dates **inclusive of both endpoints**.
- The report is sorted by **total amount descending**; ties are broken by category name ascending for deterministic output.
- When encountering a structural error, the program reports the **offending line** and exits with a non-`0` status.
- Only after reading and aggregating succeed does the program write a temporary file and move it to the destination.

### 1.1. Quick Example

The `expenses.tsv` file is saved in UTF-8, using an **actual TAB character** between columns:

```text
id	date	category	amount
E-001	2026-11-25	Ăn uống	120.50
E-002	2026-11-26	Đi lại	60.00
E-003	2026-11-26	Ăn uống	30.00
E-004	2026-11-27	Sách	80.00
```

Report for all transactions:

```text
category	count	total
Ăn uống	2	150.50
Sách	1	80.00
Đi lại	1	60.00
TOTAL	4	290.50
```

If run with `--from=2026-11-26 --to=2026-11-27`, the result is:

```text
category	count	total
Sách	1	80.00
Đi lại	1	60.00
Ăn uống	1	30.00
TOTAL	3	170.00
```

The tab characters in the example blocks are **field delimiters**, not multiple spaces aligned to columns.

## 2. Why Choose TSV Instead of Faking a CSV Parser?

General CSV can contain commas inside quoted strings, escaped `"` characters, and sometimes even **newlines inside a field**. Therefore, code like `line.split(",")` is **not a standard CSV parser**.

The project intentionally adopts a **bounded TSV contract**:

| Rule | Requirement |
| --- | --- |
| Encoding | UTF-8, **without BOM** |
| First line | Exactly `id<TAB>date<TAB>category<TAB>amount` |
| Data row | Exactly **four fields**, separated by TAB |
| `id` | 1–40 ASCII characters: letters, digits, `_`, `-`; unique |
| `date` | ISO `yyyy-MM-dd`, such as `2026-11-27` |
| `category` | 1–40 characters belonging to Unicode letters/digits, space, `_`, `-` |
| `amount` | Non-negative number: at most 12 integer digits, at most 2 fractional digits, using `.` |
| Blank line | Rejected |
| TAB character inside field | Not supported; treated as an extra column |
| Quotes and newlines inside field | Not supported |
| Invalid header/value | Reports an error, does not silently skip |
| Number of data rows | Limited to **100,000** for the demonstration |

This is a **custom format for the exercise**, and must not be claimed as a reader for all valid TSV/CSV files in the wild. When data requires quoting, embedded newlines, or uncontrolled formats, choose a dedicated CSV/TSV parser library with a well-defined contract.

### 2.1. Do Not Depend on Default Charset or Locale

The program always uses `StandardCharsets.UTF_8` when reading/writing and `BigDecimal` when handling money. It does not use `Double.parseDouble` to store money and does not let monetary values depend on the decimal separator of the user's machine locale.

Example **not recommended** for money:

```java
double a = 0.1;
double b = 0.2;
System.out.println(a + b == 0.3); // false
```

`BigDecimal` constructed from a decimal string avoids many common discrepancies caused by the binary representation of `double`.

## 3. Designing the Model with `record`

An expense record:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

record Expense(
    String id,
    LocalDate date,
    String category,
    BigDecimal amount
) { }
```

Java automatically generates the constructor, accessors (`id()`, `date()`, ...), `equals`, `hashCode`, and `toString`; record fields are `final`. This is a **shallowly immutable data carrier**: a record does not automatically make mutable objects held inside it immutable.

With `Expense`, the components `String`, `LocalDate`, and `BigDecimal` are all immutable value objects, so the record provides a data model that is relatively safe to share.

### 3.1. Using a Compact Constructor to Protect Invariants

```java
import java.math.RoundingMode;
import java.util.Objects;

record Expense(
    String id,
    LocalDate date,
    String category,
    BigDecimal amount
) {
    Expense {
        id = Objects.requireNonNull(id).strip();
        date = Objects.requireNonNull(date);
        category = Objects.requireNonNull(category).strip();
        amount = Objects.requireNonNull(amount)
            .setScale(2, RoundingMode.UNNECESSARY);

        if (!id.matches("[A-Za-z0-9_-]{1,40}")) {
            throw new IllegalArgumentException("Invalid expense ID");
        }
        if (!category.matches("[\\p{L}\\p{M}\\p{N} _-]{1,40}")
                || category.equalsIgnoreCase("TOTAL")) {
            throw new IllegalArgumentException("Invalid category");
        }
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
    }
}
```

In a compact constructor, reassigning parameter names such as `id = id.strip()` is permitted; the final values are assigned to the record fields after the constructor body completes.

`RoundingMode.UNNECESSARY` **does not round silently**. For a value that cannot be represented exactly with two decimal places, `setScale(2, ...)` throws `ArithmeticException`. The parser also restricts amount syntax to reject unsuitable inputs before converting to `BigDecimal`.

**Note on categories:** the example allows Unicode letters/digits and simple safe characters to reduce formatting errors and *formula injection* risks when the report is opened in a spreadsheet. This is **not a complete security solution for all spreadsheet formats**.

## 4. Choosing Collections by Role

| Collection | Role in the Project | Reason |
| --- | --- | --- |
| `ArrayList<Expense>` | Store transactions after parsing | Ordered, efficient sequential iteration |
| `HashSet<String>` | Detect duplicate IDs | `add(id)` returns `false` if already present |
| `HashMap<String, CategorySummary>` | Aggregate figures by category | Lookup and update by key |
| `List<CategorySummary>` | Sorted report | Convenient for display/file writing |
| `List.copyOf(...)` | Prevent list modification by caller | Creates an unmodifiable snapshot |
| `Map.merge(...)` | Accumulate grouped results | Reduces manual `containsKey`/`get`/`put` logic |

Do not use `HashMap` and rely on its iteration order. If output needs to be deterministic, **sort explicitly**; `HashMap` makes no guarantee about iteration order.

### 4.1. Auxiliary Records

```java
record CategorySummary(
    String category,
    long count,
    BigDecimal total
) { }

record Report(
    long inputRows,
    long selectedRows,
    BigDecimal grandTotal,
    java.util.List<CategorySummary> categories
) {
    Report {
        categories = java.util.List.copyOf(categories);
    }
}
```

`Report` uses a list copy that **cannot be modified by standard collection operations**. If elements are mutable objects, `List.copyOf` still only protects the list structure; in this case `CategorySummary` is also a record containing immutable components.

## 5. Simple, Testable CLI Architecture

```text
Arguments from terminal
          |
          v
parseOptions(args)
          |
          v
load(input.tsv) ---------------------+
 | BufferedReader UTF-8              |
 | Header + row validations          |
 | Expense record + Set duplicate ID |
 +-----------------------------------+
          |
          v
List<Expense>
          |
          +---- validate ---> Print row count, exit 0
          |
          +---- report
                    |
                    v
             filter by DateRange
                    |
                    v
             Map.merge aggregate
                    |
                    v
             sort CategorySummary
                    |
                    v
            writeReport(...)
               |
               +-- create temp in output folder
               +-- BufferedWriter UTF-8
               +-- Files.move ATOMIC_MOVE
               +-- cleanup temp on failure
```

This separation matters more than putting everything into one large `main()`:
- **Parse/validation** does not depend on output.
- **Aggregate** is a logic function that is easy to unit test.
- **Write** is the part with side effects and filesystem permissions.
- **CLI** is only responsible for wiring the steps together and reporting the exit code.

### 5.1. Project Exit Code Convention

| Exit code | Meaning |
| --- | --- |
| `0` | Completed successfully |
| `2` | Invalid syntax or input data |
| `1` | I/O error such as unreadable file, missing permissions, unsupported atomic move |

This is an **Expense CLI convention**, not a mandatory JVM rule. The program uses `System.exit` **only at the entry point**; business-processing methods return results or throw exceptions so they are easy to unit test.

## 6. Complete Source Code: `ExpenseCli.java`

The program below is **a standalone Java file**, compilable with JDK 27, without packages or external libraries. Save the file in UTF-8 as `ExpenseCli.java` and keep all parts intact inside the same source file.

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.time.DateTimeException;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ExpenseCli {
    private static final String HEADER = "id\tdate\tcategory\tamount";
    private static final int MAX_ROWS = 100_000;

    private ExpenseCli() { }

    enum Mode {
        VALIDATE, REPORT
    }

    record DateRange(LocalDate from, LocalDate to) {
        DateRange {
            if (from != null && to != null && from.isAfter(to)) {
                throw new IllegalArgumentException(
                    "--from must not be after --to");
            }
        }

        boolean contains(LocalDate date) {
            return (from == null || !date.isBefore(from))
                && (to == null || !date.isAfter(to));
        }
    }

    record Options(
        Mode mode,
        Path input,
        Path output,
        DateRange range
    ) { }

    record Expense(
        String id,
        LocalDate date,
        String category,
        BigDecimal amount
    ) {
        Expense {
            id = Objects.requireNonNull(id, "id").strip();
            date = Objects.requireNonNull(date, "date");
            category = Objects.requireNonNull(category, "category").strip();
            amount = Objects.requireNonNull(amount, "amount")
                .setScale(2, RoundingMode.UNNECESSARY);

            if (!id.matches("[A-Za-z0-9_-]{1,40}")) {
                throw new IllegalArgumentException(
                    "ID must have 1-40 letters/digits/_/-");
            }
            if (!category.matches(
                    "[\\p{L}\\p{M}\\p{N} _-]{1,40}")
                    || category.equalsIgnoreCase("TOTAL")) {
                throw new IllegalArgumentException(
                    "Invalid or reserved category");
            }
            if (amount.signum() < 0) {
                throw new IllegalArgumentException(
                    "Amount must be non-negative");
            }
        }
    }

    record CategorySummary(
        String category,
        long count,
        BigDecimal total
    ) { }

    record Report(
        long inputRows,
        long selectedRows,
        BigDecimal grandTotal,
        List<CategorySummary> categories
    ) {
        Report {
            categories = List.copyOf(categories);
        }
    }

    public static void main(String[] args) {
        int code = run(args);
        if (code != 0) {
            System.exit(code);
        }
    }

    static int run(String[] args) {
        try {
            Options options = parseOptions(args);
            List<Expense> rows = load(options.input());

            if (options.mode() == Mode.VALIDATE) {
                System.out.println("VALID: " + rows.size() + " rows");
                return 0;
            }

            Report report = summarize(rows, options.range());
            writeReport(options.input(), options.output(), report);
            System.out.println(
                "OK: input=" + report.inputRows()
                + ", selected=" + report.selectedRows()
                + ", total=" + money(report.grandTotal())
                + ", output=" + options.output()
            );
            return 0;
        } catch (IllegalArgumentException | DateTimeException ex) {
            System.err.println("Input error: " + ex.getMessage());
            usage();
            return 2;
        } catch (IOException ex) {
            System.err.println("I/O error: " + ex.getMessage());
            return 1;
        }
    }

    private static void usage() {
        System.err.println(
            "Usage:\n"
            + "  java ExpenseCli.java validate <input.tsv>\n"
            + "  java ExpenseCli.java report <input.tsv> <output.tsv>"
            + " [--from=YYYY-MM-DD] [--to=YYYY-MM-DD]");
    }

    static Options parseOptions(String[] args) {
        if (args.length == 2 && "validate".equals(args[0])) {
            return new Options(
                Mode.VALIDATE,
                Path.of(args[1]),
                null,
                new DateRange(null, null)
            );
        }

        if (args.length < 3 || !"report".equals(args[0])) {
            throw new IllegalArgumentException("Invalid command/arguments");
        }

        Map<String, String> flags = new HashMap<>();
        for (int i = 3; i < args.length; i++) {
            String option = args[i];
            int equalAt = option.indexOf('=');
            if (equalAt <= 2 || equalAt == option.length() - 1) {
                throw new IllegalArgumentException(
                    "Expected --from=DATE or --to=DATE");
            }

            String name = option.substring(0, equalAt);
            String value = option.substring(equalAt + 1);
            if (!name.equals("--from") && !name.equals("--to")) {
                throw new IllegalArgumentException(
                    "Unknown option: " + name);
            }
            if (flags.putIfAbsent(name, value) != null) {
                throw new IllegalArgumentException(
                    "Duplicate option: " + name);
            }
        }

        LocalDate from = flags.containsKey("--from")
            ? LocalDate.parse(flags.get("--from"))
            : null;
        LocalDate to = flags.containsKey("--to")
            ? LocalDate.parse(flags.get("--to"))
            : null;

        return new Options(
            Mode.REPORT,
            Path.of(args[1]),
            Path.of(args[2]),
            new DateRange(from, to)
        );
    }

    static BigDecimal parseAmount(String value) {
        if (!value.matches("[0-9]{1,12}(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException(
                "Amount must use digits and optional .dd");
        }
        return new BigDecimal(value)
            .setScale(2, RoundingMode.UNNECESSARY);
    }

    static List<Expense> load(Path input) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(
                    input, StandardCharsets.UTF_8)) {

            String header = reader.readLine();
            if (!HEADER.equals(header)) {
                throw new IllegalArgumentException(
                    "Line 1: expected header: id<TAB>date<TAB>category<TAB>amount");
            }

            List<Expense> rows = new ArrayList<>();
            Set<String> ids = new HashSet<>();
            int lineNo = 1;

            String line;
            while ((line = reader.readLine()) != null) {
                lineNo++;
                if (rows.size() >= MAX_ROWS) {
                    throw new IllegalArgumentException(
                        "Input exceeds " + MAX_ROWS + " rows");
                }

                String[] fields = line.split("\t", -1);
                if (fields.length != 4) {
                    throw new IllegalArgumentException(
                        "Line " + lineNo + ": expected exactly 4 fields");
                }

                try {
                    Expense row = new Expense(
                        fields[0],
                        LocalDate.parse(fields[1]),
                        fields[2],
                        parseAmount(fields[3])
                    );

                    if (!ids.add(row.id())) {
                        throw new IllegalArgumentException(
                            "Duplicate ID: " + row.id());
                    }
                    rows.add(row);
                } catch (IllegalArgumentException
                        | DateTimeException
                        | ArithmeticException ex) {
                    throw new IllegalArgumentException(
                        "Line " + lineNo + ": " + ex.getMessage(), ex);
                }
            }
            return List.copyOf(rows);
        }
    }

    static Report summarize(
            List<Expense> rows, DateRange range) {
        List<Expense> selected = rows.stream()
            .filter(row -> range.contains(row.date()))
            .toList();

        Map<String, CategorySummary> totals = new HashMap<>();
        for (Expense row : selected) {
            CategorySummary current = new CategorySummary(
                row.category(), 1L, row.amount()
            );

            totals.merge(
                row.category(),
                current,
                (oldValue, newValue) -> new CategorySummary(
                    oldValue.category(),
                    Math.addExact(oldValue.count(), newValue.count()),
                    oldValue.total().add(newValue.total())
                )
            );
        }

        List<CategorySummary> sorted = totals.values().stream()
            .sorted(
                Comparator.comparing(CategorySummary::total)
                    .reversed()
                    .thenComparing(CategorySummary::category)
            )
            .toList();

        BigDecimal grandTotal = selected.stream()
            .map(Expense::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        return new Report(
            rows.size(), selected.size(), grandTotal, sorted
        );
    }

    static String money(BigDecimal amount) {
        return amount.setScale(2, RoundingMode.UNNECESSARY)
            .toPlainString();
    }

    static void writeReport(
            Path input, Path output, Report report)
            throws IOException {
        Path source = input.toAbsolutePath().normalize();
        Path target = output.toAbsolutePath().normalize();

        if (source.equals(target)
                || (Files.exists(target)
                    && Files.isSameFile(source, target))) {
            throw new IllegalArgumentException(
                "Output must not be the input file");
        }

        Path parent = target.getParent();
        if (parent == null || !Files.isDirectory(parent)) {
            throw new IllegalArgumentException(
                "Output directory does not exist: " + parent);
        }

        // Temporary file is placed in the destination directory to favor atomic rename.
        Path temporary = Files.createTempFile(
            parent, ".expense-report-", ".tmp");

        try {
            try (BufferedWriter writer =
                    Files.newBufferedWriter(
                        temporary, StandardCharsets.UTF_8)) {
                writer.write("category\tcount\ttotal");
                writer.newLine();

                for (CategorySummary item : report.categories()) {
                    writer.write(item.category());
                    writer.write('\t');
                    writer.write(Long.toString(item.count()));
                    writer.write('\t');
                    writer.write(money(item.total()));
                    writer.newLine();
                }

                writer.write("TOTAL\t");
                writer.write(Long.toString(report.selectedRows()));
                writer.write('\t');
                writer.write(money(report.grandTotal()));
                writer.newLine();
            }

            // Fail-closed: do not overwrite using a non-atomic move.
            try {
                Files.move(
                    temporary, target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING
                );
            } catch (AtomicMoveNotSupportedException ex) {
                throw new IOException(
                    "Atomic move unsupported: output not replaced", ex);
            }
        } finally {
            Files.deleteIfExists(temporary);
        }
    }
}
```

### 6.1. Notable Points in the Code

- `record Expense` is only instantiated after the parser verifies all four fields.
- `Set.add(id)` detects duplicate IDs within the file.
- `List.copyOf(rows)` provides a snapshot that prevents the caller from adding/removing rows.
- `DateRange.contains` expresses the condition inclusive of both start and end dates.
- `Map.merge` combines two `CategorySummary` instances into a new value.
- `BigDecimal` adds monetary amounts accurately, and `toPlainString()` avoids scientific notation.
- `Comparator...reversed().thenComparing(...)` fixes the report ordering.
- `try-with-resources` closes `BufferedReader` and `BufferedWriter`.
- The output is never written directly; the file is created at a temporary path in the same directory.
- If the filesystem **does not support atomic move**, the program refuses to complete and deletes the temporary file, rather than silently falling back to a non-atomic operation.

**Important limitation of `ATOMIC_MOVE`:** Java NIO does not guarantee that every file provider will replace an existing destination file when `ATOMIC_MOVE` is requested; behavior when the destination already exists may depend on the implementation. If the move fails, the program returns an error and preserves the old output if it was not replaced. In multi-process concurrent-write environments or strict crash-resistance scenarios, additional locking, durability (`fsync`), and overwrite policies must be designed; this example does not claim to be a general filesystem transaction.

## 7. Creating Sample Data and Running the CLI

Create `expenses.tsv` using a text editor saved as **UTF-8 without BOM**, choosing TAB as the delimiter. Not every editor displays TAB characters clearly; verify the column structure before running.

```text
id	date	category	amount
E-001	2026-11-25	Ăn uống	120.50
E-002	2026-11-26	Đi lại	60.00
E-003	2026-11-26	Ăn uống	30.00
E-004	2026-11-27	Sách	80.00
```

### 7.1. Running in Source-File Mode

With JDK 27, Java supports running a single source file directly:

```text
java ExpenseCli.java validate expenses.tsv
```

Expected output:

```text
VALID: 4 rows
```

Generate the report:

```text
java ExpenseCli.java report expenses.tsv summary.tsv
```

Expected console output:

```text
OK: input=4, selected=4, total=290.50, output=summary.tsv
```

Contents of `summary.tsv`:

```text
category	count	total
Ăn uống	2	150.50
Sách	1	80.00
Đi lại	1	60.00
TOTAL	4	290.50
```

### 7.2. Compiling and Running

If you want to reuse the compiled classes:

```text
javac -encoding UTF-8 ExpenseCli.java
java ExpenseCli validate expenses.tsv
java ExpenseCli report expenses.tsv summary.tsv
```

Place the input and output files in a directory where the user has read/write permissions. When running in a shell, note that relative paths are resolved against the process **working directory**.

### 7.3. Filtering by Date

```text
java ExpenseCli.java report expenses.tsv filtered.tsv --from=2026-11-26 --to=2026-11-27
```

Expected report:

```text
category	count	total
Sách	1	80.00
Đi lại	1	60.00
Ăn uống	1	30.00
TOTAL	3	170.00
```

If only a lower bound is needed:

```text
java ExpenseCli.java report expenses.tsv newer.tsv --from=2026-11-26
```

If `--from` is greater than `--to`, `DateRange` rejects it immediately; no output is written.

## 8. Separation of Concerns: Why Not Read and Write in the Same Loop?

The program proceeds through clear phases:

1. Validate the structure of the **entire input**.
2. Collect valid transactions into `List<Expense>`.
3. Filter and aggregate in memory.
4. Prepare the report in a temporary file.
5. Replace the target file once the report has been written and closed.

Advantage: if the last line is malformed, the application **does not partially overwrite the previous report**. This approach is easy to test and suited to small/medium files.

Disadvantage: keeping all transactions in an `ArrayList` requires memory that **scales with the number of rows**. The 100,000-row limit in the demo avoids claiming it can handle unbounded file sizes. To process larger datasets, you can perform **streaming aggregation** without retaining each `Expense`, though you still need to decide on a duplicate-ID detection strategy.

## 9. Why Is `try-with-resources` Needed?

```java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    // Read multiple lines.
}
```

When exiting the scope, the reader is closed even if parsing throws an exception. The same applies to the writer.

If using `Files.lines(path)` to obtain a `Stream<String>` from a file, the stream holds an underlying resource and must also be closed:

```java
try (var lines = Files.lines(
        path, StandardCharsets.UTF_8)) {
    long count = lines.count();
    System.out.println(count);
}
```

Do not return a stream from `Files.lines` outside the block and close the reader before the caller consumes it. Do not assume GC will close the file descriptor in a timely manner.

### 9.1. Do Not Use `readAllLines()` for Files of Unknown Size

```java
// Should only be used when the file is known to be small:
List<String> lines = Files.readAllLines(
    path, StandardCharsets.UTF_8);
```

`readAllLines` materializes every line into memory. `newBufferedReader` allows sequential reading. In the demo, although the parser reads sequentially, it **intentionally retains the records** to illustrate collections and allow full input validation.

## 10. A Record Does Not Mean Data Is Automatically Valid

The compiler generates accessors/equality, but **does not automatically validate business values**. If you call:

```java
new Expense("E-5", LocalDate.now(), "Sách",
    new BigDecimal("-5"));
```

the compact constructor must reject negative amounts according to project policy.

If using a record containing a `List` or `Map`, making the field `final` only prevents reassigning the reference, **not modifying the collection**:

```java
record Batch(List<Expense> expenses) {
    Batch {
        expenses = List.copyOf(expenses);
    }
}
```

Do not pass a mutable `ArrayList` directly into a record and claim the model is completely immutable. `List.copyOf` also does not deep-copy inner elements, though `Expense` in the example has immutable components.

## 11. BigDecimal: Precision and Rounding Policy

Several rules:

```java
BigDecimal a = new BigDecimal("10.10");
BigDecimal b = new BigDecimal("0.20");

BigDecimal sum = a.add(b);
System.out.println(sum.toPlainString()); // 10.30
```

**Do not** use the `new BigDecimal(0.1)` constructor when you want an exact decimal monetary value of 0.1; it reflects the binary floating-point representation of the input. Use a string or `BigDecimal.valueOf(...)` depending on the source.

Distinguish between:

- `equals`: compares both **value and scale** (`10.0` differs from `10.00`).
- `compareTo`: compares **numerical value** (`10.0` equals `10.00` numerically).
- `setScale(2, UNNECESSARY)`: requires the number to be representable at exactly two decimal places, without silent rounding.
- `toPlainString`: formats as decimal without scientific notation.

The project only accepts amounts with at most two digits after the decimal point. If the domain involves taxes, exchange rates, crypto, or multiple currencies, **explicitly model currency and rounding policy**; do not hardcode two decimal places for all monetary units.

## 12. Error Handling Choice: Fail-Fast with Line Numbers

When a line is invalid, the demo **rejects the entire file** instead of silently skipping data. For example:

```text
id	date	category	amount
E-001	2026-11-25	Ăn uống	120.50
E-001	2026-11-26	Đi lại	60.00
```

Running `validate` may print:

```text
Input error: Line 3: Duplicate ID: E-001
Usage:
  java ExpenseCli.java validate <input.tsv>
  java ExpenseCli.java report <input.tsv> <output.tsv> [--from=YYYY-MM-DD] [--to=YYYY-MM-DD]
```

The project's convention exit code is `2`. Unreadable file, unwritable target file, or unsupported atomic move returns `1` through the `IOException` branch.

### 12.1. Cases Rejected by the Parser

| Input | Reason | Behavior |
| --- | --- | --- |
| Empty file | Missing required header | Line 1 error |
| Reordered header | Violates contract | Line 1 error |
| UTF-8 BOM before `id` | Header does not match exactly | Line 1 error |
| Blank line | Fewer than four fields | Corresponding line error |
| Extra TAB in category | More than four fields | Corresponding line error |
| `2026-02-30` | Invalid date | Parse error with line number |
| `12,50` | Uses decimal comma | Reject |
| `1e3` | Not in the chosen amount syntax | Reject |
| `12.999` | More than two decimal places | Reject |
| `-10.00` | Negative amount out of range | Reject |
| Two rows with same ID | Violates per-file uniqueness | Reject |
| Category `TOTAL` | Collides with reserved summary label | Reject |
| More than 100,000 data rows | Exceeds demo limit | Reject |

If importing data exported from Excel, explicitly define delimiter, BOM, quoting, and locale; **do not fix it by dropping all bad rows**. Dropping bad rows can make report numbers impossible to reconcile.

### 12.2. Why Use `split("\t", -1)`?

With the TAB regex and `-1` limit, Java retains **trailing empty fields**:

```java
String[] fields = "E-1\t2026-11-27\tSách\t".split("\t", -1);
System.out.println(fields.length); // 4
System.out.println(fields[3].isEmpty()); // true
```

If using `split("\t")` without a negative limit, an empty trailing `amount` column would be dropped from the array. In both cases an error can be reported, but `-1` lets the parser determine the **exact column count** and distinguish a missing column from an empty field value.

`String.split` is not a general CSV parser: it does not support CSV quote/escape rules. This is an **intentional** limitation of the project.

### 12.3. Preserving Useful Error Information

In `load`, the exception is wrapped with the line number:

```java
throw new IllegalArgumentException(
    "Line " + lineNo + ": " + ex.getMessage(), ex);
```

Preserving `cause` allows unit tests and internal logging to inspect the root cause. The CLI outputs only a concise error message to the user; it does not print long stack traces or dump the entire input to stderr.

When building an application serving files from untrusted users, also add a **per-line length limit** before materializing strings, check file size, and monitor parse time/CPU. `BufferedReader.readLine()` can still allocate a huge string before the row-count check runs.

## 13. Aggregating with `Map.merge` and Deterministic Sorting

The heart of collection processing:

```java
Map<String, CategorySummary> totals = new HashMap<>();

for (Expense row : selected) {
    totals.merge(
        row.category(),
        new CategorySummary(row.category(), 1, row.amount()),
        (oldValue, newValue) -> new CategorySummary(
            oldValue.category(),
            oldValue.count() + newValue.count(),
            oldValue.total().add(newValue.total())
        )
    );
}
```

`merge(key, value, remappingFunction)` works as follows:

- If the key has no mapped value yet, associate it with `value`.
- If the key already exists, combine the old and new values using the provided function.
- If the remapping function returns `null`, the entry may be removed; this example does **not** do that.

Because `CategorySummary` is a record, each update creates a **new result value** rather than mutating fields on an existing summary object.

### 13.1. Extracting a Mutable Accumulator for Performance

For very large files, allocating many `CategorySummary` objects in `merge` adds allocation overhead. An alternative:

```java
final class MutableTotal {
    long count;
    BigDecimal total = BigDecimal.ZERO;

    void add(BigDecimal value) {
        count++;
        total = total.add(value);
    }
}

Map<String, MutableTotal> byCategory = new HashMap<>();

for (Expense row : selected) {
    byCategory.computeIfAbsent(
        row.category(), ignored -> new MutableTotal()
    ).add(row.amount());
}
```

Using a mutable accumulator is a sound engineering choice when updates are confined to a well-defined scope. Afterward, you can **convert to an immutable record** to emit the result. There is no rule against mutable objects entirely; the key is **preventing mutable state from escaping the controlled boundary**.

### 13.2. Why Not Rely on `HashMap` Order?

For output:

```text
category	count	total
Ăn uống	2	150.50
Sách	1	80.00
Đi lại	1	60.00
```

the order comes from:

```java
totals.values().stream()
    .sorted(
        Comparator.comparing(CategorySummary::total)
            .reversed()
            .thenComparing(CategorySummary::category)
    )
    .toList();
```

The comparator orders by total amount descending, then by category ascending on ties. Consequently, the same input and rules always produce a consistent output order, independent of hash bucket layout.

**Default `String` comparison is not Vietnamese dictionary collation.** If users require locale-sensitive collation, use `Collator` or custom sorting rules and test with accented data rather than assuming `String.compareTo`.

## 14. Date Filtering and the Semantics of `LocalDate`

`LocalDate` represents a **calendar date**, without time-of-day or timezone. Input is required in ISO 8601 `YYYY-MM-DD` format; `LocalDate.parse` does not need to guess `dd/MM/yyyy`.

```java
record DateRange(LocalDate from, LocalDate to) {
    boolean contains(LocalDate value) {
        return (from == null || !value.isBefore(from))
            && (to == null || !value.isAfter(to));
    }
}
```

This is an **inclusive range on both ends**. With `--from=2026-11-26 --to=2026-11-26`, only rows on exactly Nov 26 are selected.

If a system records data using `Instant` or UTC timestamps and needs to report by the user's local date, an **explicit `ZoneId` must be chosen** to convert timestamps to dates. Do not slice the first ten characters of a timestamp or rely on the default timezone of the machine running the CLI.

### 14.1. Why Filter After Parsing the Entire File?

In the demo, both `validate` and `report` require **every line in the file to be valid**, including lines outside the filtered date range. This prevents corrupted input from being masked simply because that date did not appear in the current report.

Another design might **record rejected rows separately** so valid data continues processing, but that requires:
- An error-acceptance policy.
- An error/quarantine file.
- Rejected row counts/rates.
- Reconcilability.
- Criteria for when the job is considered failed.

Never silently `catch` every exception and `continue`.

## 15. Safer File Writing: Temporary File and Atomic Move

If writing directly to `summary.tsv` with `Files.newBufferedWriter(output)`, by default the file may be **truncated immediately upon opening**. If the program fails midway, the old output disappears and the new file is incomplete.

Pattern used in the project:

```text
Read + validate entire input
            |
            v
Aggregate and sort in memory
            |
            v
Create temp in the SAME destination directory
            |
            v
Write report and close writer successfully
            |
            v
Files.move(temp, target, ATOMIC_MOVE, REPLACE_EXISTING)
            |
            +-- Success: new target
            |
            +-- Unsupported/error: report error, clean up temp
```

### 15.1. What Does `ATOMIC_MOVE` Provide?

`StandardCopyOption.ATOMIC_MOVE` requests an **atomic move at the filesystem layer** when supported by the provider. The intended effect is that observers never see a partially written destination file.

However:
- Not every filesystem/provider supports it.
- With `ATOMIC_MOVE`, other options (including `REPLACE_EXISTING`) may be ignored per the contract; whether an existing destination is replaced or raises an error can depend on the implementation.
- Being an atomic rename does **not guarantee durability after power loss**.
- It does not prevent another process from concurrently overwriting the file afterward.
- It does not eliminate race conditions if a path is modified by another process.

The demo chooses **fail-closed**: it does not automatically fall back to a non-atomic move; if the environment does not support it, the user receives an error rather than an unverified preservation guarantee.

### 15.2. Preventing the Report from Overwriting Input

The application checks:

```java
source.equals(target)
    || (Files.exists(target)
        && Files.isSameFile(source, target))
```

This blocks cases where two normalized absolute paths are equal or two paths point to the **same existing file** via aliases/hard links.

This is a **safety check for a trusted CLI utility, not a TOCTOU security barrier**: an attacker with concurrent filesystem modification privileges could swap links/paths between the check and the move. When handling untrusted user paths on a privileged system, sandboxing, least privilege, and race-resistant file access designs are required.

### 15.3. Error Handling During Cleanup

The sample code uses `finally { Files.deleteIfExists(temporary); }`. On some filesystems, if writing/moving fails and cleanup also fails, the cleanup exception can mask the original error. For strict operational robustness, add logic to preserve the primary exception, attach suppressed exceptions, or log both failures without exposing sensitive paths.

**Do not treat file writes as database transactions.** If a workflow requires crash consistency, add file/directory fsync policies where appropriate, journaling/commit markers, or a storage service with sufficiently strong atomicity/durability contracts.

## 16. Running the CLI Properly Across Operating Systems

Example commands:

```text
java ExpenseCli.java validate expenses.tsv
java ExpenseCli.java report expenses.tsv output.tsv --from=2026-11-26
```

If a path contains spaces, wrap it in quotes:

```text
java ExpenseCli.java report "My Data/expenses.tsv" "My Data/summary.tsv"
```

This applies to command shells such as PowerShell or Bash; quotes instruct the shell to pass **a single argument** corresponding to the path.

### 16.1. Do Not Split `args` by Spaces

Java `main(String[] args)` already receives tokens from the shell/runtime. Do not join all arguments and call `split(" ")`, because paths containing spaces will break.

### 16.2. The `validate` Command Writes No Report

```text
java ExpenseCli.java validate expenses.tsv
```

This mode is useful before feeding data into a batch pipeline. A job scheduler can treat exit code `0` as valid; other codes must be recorded and handled per the runbook.

### 16.3. Exit Codes Differ from HTTP Status Codes

The CLI has no HTTP server. Exit codes `1`/`2` belong to the **program's contract**, not HTTP status codes. Do not return `200` or `404` from `main` as if it were a web API response code.

## 17. Unit Testing Pure Logic with JUnit Jupiter

To test without launching a subprocess for every case, the `load`, `summarize`, `writeReport` methods and nested records in the example are **package-private**. Tests are placed in the same package (here, the unnamed package in the single-file demo).

Illustrative JUnit Jupiter tests:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class ExpenseCliTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void aggregatesByCategory() {
        List<ExpenseCli.Expense> input = List.of(
            new ExpenseCli.Expense(
                "E-1", LocalDate.parse("2026-11-25"),
                "Sách", new BigDecimal("20.00")
            ),
            new ExpenseCli.Expense(
                "E-2", LocalDate.parse("2026-11-26"),
                "Sách", new BigDecimal("5.50")
            ),
            new ExpenseCli.Expense(
                "E-3", LocalDate.parse("2026-11-26"),
                "Đi lại", new BigDecimal("10.00")
            )
        );

        ExpenseCli.Report report = ExpenseCli.summarize(
            input, new ExpenseCli.DateRange(null, null)
        );

        assertEquals(3L, report.selectedRows());
        assertEquals("35.50",
            ExpenseCli.money(report.grandTotal()));
        assertEquals("Sách",
            report.categories().getFirst().category());
        assertEquals("25.50",
            ExpenseCli.money(
                report.categories().getFirst().total()));
    }

    @Test
    void rejectsDuplicateExpenseIds() throws Exception {
        Path input = temporaryDirectory.resolve("duplicate.tsv");
        Files.writeString(input,
            "id\tdate\tcategory\tamount\n"
            + "E-1\t2026-11-25\tSách\t10.00\n"
            + "E-1\t2026-11-26\tSách\t20.00\n",
            StandardCharsets.UTF_8
        );

        IllegalArgumentException ex = assertThrows(
            IllegalArgumentException.class,
            () -> ExpenseCli.load(input)
        );
        assertTrue(ex.getMessage().contains("Line 3"));
    }

    @Test
    void filterIncludesBothBoundaryDates() {
        var range = new ExpenseCli.DateRange(
            LocalDate.parse("2026-11-25"),
            LocalDate.parse("2026-11-26")
        );

        assertTrue(range.contains(
            LocalDate.parse("2026-11-25")));
        assertTrue(range.contains(
            LocalDate.parse("2026-11-26")));
        assertFalse(range.contains(
            LocalDate.parse("2026-11-27")));
    }

    @Test
    void refusesToReplaceInputFile() throws Exception {
        Path input = temporaryDirectory.resolve("input.tsv");
        String original = "id\tdate\tcategory\tamount\n";
        Files.writeString(input, original, StandardCharsets.UTF_8);

        var emptyReport = new ExpenseCli.Report(
            0, 0, BigDecimal.ZERO, List.of()
        );

        assertThrows(IllegalArgumentException.class,
            () -> ExpenseCli.writeReport(
                input, input, emptyReport));

        assertEquals(original,
            Files.readString(input, StandardCharsets.UTF_8));
    }
}
```

### 17.1. Testing Points to Understand

- `@TempDir` gives each test a dedicated directory, reducing the risk of colliding on shared files.
- `assertThrows` verifies the **exact exception type**, rather than relying on stack traces.
- One test checks `grandTotal` and category ordering per the comparator.
- The non-overwriting test verifies both the exception and that the **original file contents remain intact**.
- `List.getFirst()` is an official API since Java 21, valid on Java 27.
- `ExpenseCliTest` uses JUnit Jupiter; **JUnit is not bundled in the JDK** and must be configured in the project's test dependencies.

### 17.2. Do Not Assume Every Filesystem Supports Atomic Move

An integration test that succeeds at writing output should only run when the test environment supports the required filesystem contract, or the test must handle `AtomicMoveNotSupportedException` as expected. **Do not treat `ATOMIC_MOVE` as a portable guarantee** across all OSes/providers.

### 17.3. Invalid-Input Test Matrix

At a minimum, include tests for:
- Wrong header, empty file, BOM, blank lines.
- Fewer/more than four fields.
- Empty ID, duplicate ID, invalid ID characters.
- Invalid date or `from > to`.
- Empty category, `"TOTAL"`, and unsafe characters.
- Negative `amount`, 3 decimal places, exponent, decimal comma.
- Header-only input and empty report.
- Multiple rows in the same category, tie-breaking when totals are equal.
- Output matching input via alias/hard link if supported by the environment.
- Non-existent directory, missing permissions, unsupported atomic move.

Some cases such as file permissions/atomic move depend on the OS and require dedicated integration tests rather than being forced into pure unit tests.

## 18. End-to-End Functional Testing and Verifying Actual Output

Unit testing `summarize` **does not prove** that the report is actually written in UTF-8 with proper TABs. An end-to-end test on temporary files is needed:

```text
Given:
  valid expenses.tsv with three transactions across two categories

When:
  run report to summary.tsv

Then:
  exit code = 0
  summary.tsv is created
  header matches expected order
  each row has three fields
  total equals the sum of selected records
  input.tsv is unchanged
```

Additional criteria:
1. Re-running the same command with the same input produces **byte-identical output** if no external actor intervenes.
2. An existing output file is not half-written when input has an error on the last line.
3. On error, no temporary file is left behind if cleanup succeeds.
4. No file descriptor or process created by the test remains alive after completion.
5. Accented Vietnamese encoding is preserved accurately.

Tests touching the filesystem require explicit cleanup and should not run concurrently on the same paths.

## 19. Algorithmic Complexity and Memory Limits

Let:
- `n` be the number of valid transactions in the input.
- `k` be the number of distinct categories.

For the demo:

| Phase | Estimated Time | Additional Memory |
| --- | --- | --- |
| Parse `n` rows + detect duplicate IDs | Near O(n) average with hash structures | O(n) records and IDs |
| Filter by date | O(n) | Up to O(n) result list |
| `Map` aggregation | O(n) average | O(k) |
| Sort categories | O(k log k) | O(k) for list |
| Write report | O(k) | Line-by-line write buffer |

These are **algorithmic structural estimates**, not real latency guarantees: I/O, GC, hash collisions, encoding, string lengths, and the filesystem can alter actual runtime.

### 19.1. Streaming Aggregation Approach for Large Files

If retaining each `Expense` is unnecessary, you can accumulate while reading:

```java
Map<String, BigDecimal> sums = new HashMap<>();

// Inside the loop after parsing and validating each Expense:
sums.merge(row.category(), row.amount(), BigDecimal::add);
```

This reduces memory for `List<Expense>` down to near O(k) **if** storing all records is unnecessary. However, to detect **exact duplicate IDs across the entire file**, you still need an ID set (O(n)) or another mechanism such as:
- Out-of-memory database/index.
- External sort by ID followed by adjacent comparison.
- Controlled on-disk partitioning/hashing.
- An input contract that already guarantees uniqueness and is verified at another layer.

**Do not remove `HashSet` exact duplicate detection and still claim uniqueness is guaranteed.**

### 19.2. Streaming Alone Does Not Protect Against Malicious Files

`BufferedReader.readLine()` may have to allocate a massive string if a file contains a gigabyte-long line without a newline. To handle large untrusted files, enforce a maximum file size, a parser with a **per-record length limit**, and CPU/RAM/disk quotas. Limiting row count alone is not enough.

## 20. Data and Filesystem Safety

A file-reading/writing CLI may execute with higher privileges than the user's data, or receive input from external sources. In such cases:

- **Disallow paths escaping the workspace** if the CLI is embedded in a multi-user service.
- Use least-privilege OS accounts; do not run batch jobs over user files as admin/root unnecessarily.
- Do not overwrite input or critical files; the output directory must lie within allowed bounds.
- Avoid logging full financial data, personal information, or sensitive paths.
- Validate file size, line length, record count, and processing time.
- Account for symbolic links, hard links, race conditions, and differing file providers.
- If output is opened in Excel/LibreOffice, further guard against formula injection, encoding issues, and formatting per contract.
- When input data involves multiple currencies, never sum amounts of different currencies into a single total.

### 20.1. Project Boundary: Not a Spreadsheet

A TSV file can be opened in spreadsheet software, yet it is strictly **plain text data**. It lacks column types, formula models, validation rules, or transaction guarantees like a workbook. The demo intentionally restricts category, ID, and amount to reduce ambiguity; it does not claim to prevent all risks when a file is opened in external software.

### 20.2. Do Not Assume `record` Neutralizes Malicious Input

`record` is a Java data-modeling construct, not a firewall. Input still requires parsing, validation, file access permissions, resource limits, and error-handling policies.

## 21. Packaging for Distribution

Once code is tested in the project, it can be packaged into an executable JAR:

```text
mkdir out
javac -encoding UTF-8 -d out ExpenseCli.java
jar --create --file expense-cli.jar --main-class ExpenseCli -C out .
```

Run:

```text
java -jar expense-cli.jar validate expenses.tsv
java -jar expense-cli.jar report expenses.tsv summary.tsv
```

The `jar` command packages **all `.class` files** inside the `out` directory, including compiler-generated classes for nested `record` and `enum` types. Thus, do not include only `ExpenseCli.class` in the JAR.

Some environments require a manifest file, module descriptor, or specific file permissions per policy. For modularized projects, a modular JAR, `jlink`, or `jpackage` can be used when a custom runtime or native installer is actually needed, though it is **unnecessary** for this single-file CLI exercise.

### 21.1. Do Not Confuse `java ExpenseCli.java` with `java -jar`

- `java ExpenseCli.java ...`: JDK runs in **source-file mode**.
- `javac` then `java ExpenseCli ...`: runs compiled classes.
- `java -jar expense-cli.jar ...`: runs an executable JAR with a declared main class.

In production deployments, record the JDK version, artifact checksum, and CLI contract; running source files directly is not always appropriate.

## 22. Progressive Exercise Extensions

### Level 1 — Add a Category Filter Option

Example:

```text
report expenses.tsv summary.tsv --category="Ăn uống"
```

Design:
1. Update option parsing.
2. Add a field to `Options`.
3. Extend the filter predicate.
4. Write empty-result and clear case-sensitive/insensitive tests.
5. Do not break the `--from`, `--to` contract.

### Level 2 — Print `top N` Categories

Add `--top=5` with positive-number validation. Clarify whether the `TOTAL` row represents:
- The sum of **all** filtered categories, or
- Only the sum of the **top N** output categories?

If left undefined, the report can be misleading.

### Level 3 — Support Multiple Currencies

Add a `Currency` or `currencyCode` component to the record. Do not add USD and VND into a single `BigDecimal`; group separately by currency or convert using exchange rates with an explicit source and timestamp.

### Level 4 — Quarantining Invalid Rows

Allow `--rejects=rejected.tsv`, while ensuring you:
- Record the offending line number and reason.
- Define a maximum allowed error count.
- Avoid arbitrarily outputting raw sensitive data.
- Define atomicity between the report and rejects files.
- Test when writing one of the two outputs fails.

### Level 5 — Real CSV Parser

Replace the simple TSV parser with a parser library supporting quoting, escaped delimiters, and embedded newlines. **Do not swap `split("\t", -1)` for `split(",")` and call it standard CSV.**

### Level 6 — Processing Multiple Files

You can read a directory using `Files.list`/`Files.walk`, but remember to:
- Close the returned stream in `try-with-resources`.
- Define file ordering (sort if determinism is required).
- Exclude the job's own output file from the input set.
- Guard against symbolic links and directory traversal.
- Decide whether ID uniqueness is **per file or across the entire batch**.

## 23. Common Mistakes in Practice

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `double` to store money | Decimal precision errors | `BigDecimal` from string |
| Calling `split(",")` for real CSV | Breaks quoted fields | CSV parser with explicit contract |
| Assuming default charset always matches files | Broken Vietnamese diacritics | Specify UTF-8 and input contract |
| Omitting `-1` in `split` | Drops trailing empty fields | `split("\t", -1)` |
| Skipping invalid rows | Report silently misses data | Fail-fast or explicit rejects policy |
| Using `HashMap` as output order | Unstable results | Sort with a comparator |
| Putting a mutable collection in a record without copying | External state mutation | `List.copyOf` or clear ownership |
| Using `BigDecimal.equals` to compare values | `1.0` differs from `1.00` due to scale | `compareTo` when comparing numeric value |
| Writing directly to existing output | Can truncate before job finishes | Temp file + checked rename |
| Assuming `ATOMIC_MOVE` works on every FS | Fails on other providers | Fail-closed or explicit fallback policy |
| Not checking if output equals input | Corrupts source data | Normalize paths and `isSameFile` |
| Reading multi-GB files into a `List` | OOM | Streaming aggregate, resource limits |
| Not capping overly long lines | Memory exhaustion | Bounded parser and file-size quota |
| Omitting `try-with-resources` | File handle leaks | Close reader/writer/stream |
| Allowing reports to execute unintended formulas | Spreadsheet injection risk | Restrict/escape data per output format |
| Filtering dates by substring | Broken ISO/timezone on varied input | `LocalDate` and contracted `DateTimeFormatter` |
| Using `LocalDate.now()` in results | Non-deterministic | Pass date/`Clock` explicitly when needed |
| Sharing file paths across tests | Flaky under parallel runs | `@TempDir` and isolated fixtures |
| Putting only `ExpenseCli.class` into the JAR | Missing nested record/enum classes | Package all compiled classes |

## 24. Completion Checklist

1. [ ] Does the input data have a **clear format and encoding**?
2. [ ] Are header, column count, date, category, ID, and amount all validated?
3. [ ] Are duplicate IDs never ignored?
4. [ ] Is `record` used for appropriate data entities?
5. [ ] Is it understood that `record` only guarantees shallow immutability?
6. [ ] Are `List`, `Set`, and `Map` chosen for the right purposes?
7. [ ] Is stable sorting defined for the report?
8. [ ] Are `BigDecimal` and explicit scale/currency policies used?
9. [ ] Is `from`/`to` filtering consistent, and inclusive if specified?
10. [ ] Does it return a non-`0` exit code on input/I/O errors?
11. [ ] Do parser errors indicate the line number and reason?
12. [ ] Is the report checked not to overwrite the input?
13. [ ] Is partial output avoided if the input is invalid?
14. [ ] Is behavior intentional when the FS does not support atomic move?
15. [ ] Are readers, writers, and streams closed in the proper scope?
16. [ ] Are file/record/size limits appropriate for the data source?
17. [ ] Are there tests for Unicode, BOM, blank lines, negative amounts, and duplicate IDs?
18. [ ] Are unit tests and integration tests clearly separated?
19. [ ] Does the output file preserve exact TABs, UTF-8, and totals?
20. [ ] Are instructions provided for compiling, running, and packaging the JAR?
21. [ ] Is there no mix of JDK preview code or outdated guidance?
22. [ ] Is there a procedure to run under least file privileges and protect sensitive data?

**Conclusion:** a solid file-processing CLI application in Java 27 is a clear pipeline from **data bytes → validated values → `record` → collections/aggregation → safe output**. `record` keeps the data model concise, `Set` checks uniqueness, `Map` supports aggregation, `List` and comparators produce deterministic output, and `Files` with `try-with-resources` manages the I/O boundary. As data size and source untrustworthiness grow, the next step is adding parser/streaming/bounded-resource policies rather than simply increasing heap size.

## Official References

- [Java SE 27 API — `Record`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Record.html): records as shallowly immutable data carriers with compiler-generated members.
- [Java SE 27 API — `Files`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html): buffered reading/writing, `lines`, `move`, `ATOMIC_MOVE`, encoding and I/O errors.
- [Java SE 27 API — `Path`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html): path semantics, normalization, and absolute paths.
- [Java SE 27 API — `StandardCopyOption`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardCopyOption.html): `ATOMIC_MOVE`, `REPLACE_EXISTING`.
- [Java SE 27 API — `BigDecimal`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html): decimal arithmetic and scale.
- [Java SE 27 API — `RoundingMode`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/RoundingMode.html): rounding/no-rounding policies.
- [Java SE 27 API — `LocalDate`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/LocalDate.html): ISO dates, parsing, and comparison.
- [Java SE 27 API — `List`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/List.html): collections, `copyOf`, unmodifiable lists, and sequenced operations.
- [Java SE 27 API — `Map`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Map.html): grouping, `merge`, `computeIfAbsent`.
- [Java SE 27 API — `Set`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Set.html): unique IDs.
- [Java SE 27 API — `Comparator`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Comparator.html): stable report ordering.
- [Java SE 27 API — `Stream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): filtering, sorting, `toList`, terminal operations.
- [Java SE 27 API — `StandardCharsets`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8 and standard charsets.
- [Java SE 27 — `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): source-file mode and CLI execution.
- [Java SE 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): compiling Java source.
- [Java SE 27 — `jar` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): packaging executable JARs.
- [JUnit User Guide — JUnit Jupiter](https://docs.junit.org/current/user-guide/): `@Test`, assertions, and `@TempDir` for testing.
