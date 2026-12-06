# Parsing Text with Scanner and Generating Reports with Formatter

## 1. Context of the Comprehensive Lab

A sales service receives text files containing transactions from multiple regions. Operators need to read each line, validate the data, compute total quantity and revenue by channel/region, and then export a human-readable report to a UTF-8 file.

This lab combines core fundamentals introduced in Java 5 that remain useful in modern Java:

- `Scanner` for reading text, splitting tokens, and controlling input.
- `Formatter` for outputting numbers, aligning columns, setting locales, and using consistent line breaks.
- Generics, enhanced `for`, enums, and `EnumMap` for organizing data in a type-safe manner.
- `BigDecimal` for accurate monetary calculations; `TreeMap` for keeping report ordering stable.
- Supplemental modern APIs such as `Path`, `Files`, `StandardCharsets`, `LocalDate`, and try-with-resources for safe file management.

The goal is not to build a general-purpose CSV parser, but to create a **text data processing pipeline with a clear contract**, compilable/runnable on a modern JDK and capable of error validation.

At the end of this lesson, you will have the `SalesTextReport` program taking two arguments: an input file and an output report path. The program does not generate a report if an invalid record is detected.

## 2. Expected Output and Completion Criteria

The lab requires:

1. Reading a UTF-8 file line by line, skipping blank lines and comment lines starting with `#`.
2. Splitting exactly five fields on each line using `Scanner`, preserving Vietnamese diacritics.
3. Validating ISO 8601 dates, region names, channel enums, positive quantities, and unit prices with at most two decimal digits.
4. Aggregating record counts, total quantities, and revenue using a numeric type that avoids binary floating-point error for money.
5. Exporting a UTF-8 text report with `Formatter`, containing grand totals, totals by channel, and totals by region.
6. Reading and writing within auto-closing resource blocks.
7. Reporting the specific failing line number and avoiding producing a report with incomplete aggregates.
8. Explaining the limitations of `Scanner`/`Formatter` and how to scale for production.

All input data and results in this lesson are mock examples; they do not depend on databases, networks, personal data, or external services.

## 3. Transaction File Conventions

Each data line has five fields separated by semicolons (`;`):

```text
date;region;channel;quantity;unitPrice
```

Rules:

| Field | Example | Rule |
| --- | --- | --- |
| `date` | `2026-12-01` | ISO date `yyyy-MM-dd`, must be a valid calendar date |
| `region` | `Hà Nội` | Non-empty region name, at most 40 characters |
| `channel` | `ONLINE` | One of `ONLINE`, `STORE`, `PARTNER` |
| `quantity` | `3` | Positive integer, no grouping separators |
| `unitPrice` | `125.25` | Non-negative number, using decimal dot, at most two fractional digits |

Prices in the example are denominated in **USD**. Do not sum transactions of different currencies without an explicit conversion step. The dot in `unitPrice` is an **input format convention**, independent of the machine's locale.

Fields are allowed leading/trailing whitespace; the program removes it via `strip()`. The sample format **does not support `;` inside field values, quoted fields, multi-line fields, or escaping**. When full CSV/TSV handling is required, use a dedicated standards-compliant parser instead of extending regexes arbitrarily.

## 4. Sample File input.txt

Create a UTF-8 file named `input.txt`:

```text
# date;region;channel;quantity;unitPrice
2026-12-01;Hà Nội;ONLINE;2;1500.50
2026-12-01;Đà Nẵng;STORE;1;250.00
2026-12-02;Hà Nội;PARTNER;3;125.25
2026-12-02;TP.HCM;ONLINE;4;99.90
2026-12-03;Đà Nẵng;ONLINE;2;375.00
```

A line starting with `#` is a comment, not a CSV header processed automatically by the parser. The application skips it. If a real header line does not begin with `#`, the program will report an error rather than guessing the line type.

Manual verification figures:

- Total transactions: `5`.
- Total quantity: `2 + 1 + 3 + 4 + 2 = 12`.
- Revenue: `2 × 1500.50 + 1 × 250.00 + 3 × 125.25 + 4 × 99.90 + 2 × 375.00 = 4776.35 USD`.

Save the file as UTF-8. If an editor adds a BOM at the start of the file, handle the BOM explicitly or configure the source to export without a BOM. The code example below assumes UTF-8 without BOM.

## 5. Proposed Processing Flow

```mermaid
flowchart TD
    A["input.txt UTF-8"] --> B["Scanner đọc từng dòng"]
    B --> C{"Dòng trống / chú thích?"}
    C -->|Có| B
    C -->|Không| D["Scanner tách 5 trường"]
    D --> E{"Kiểm tra dữ liệu"}
    E -->|Sai| F["Báo số dòng và dừng"]
    E -->|Đúng| G["Sale bất biến"]
    G --> H["Tổng hợp EnumMap / TreeMap"]
    H --> B
    B -->|EOF hợp lệ| I["Formatter tạo báo cáo UTF-8"]
    I --> J["report.txt"]
```

Input reading and validation complete before opening the report file. Thus, if line 100 is invalid, the application does not write a report based on the first 99 lines and mislead readers into thinking it is complete.

In production applications, write failures should also be guarded against, such as writing to a temporary file in the same directory and replacing the target with a move operation per filesystem support. This lesson focuses on `Scanner` and `Formatter`, so atomic file export is not implemented here.

## 6. Two Levels of Scanner: Line and Field

There are two uses of `Scanner` in the program:

- **Outer Scanner**: reads line by line using `hasNextLine()` and `nextLine()`.
- **Inner Scanner**: reads fields from a single line with `;` as delimiter, after the line structure has been checked.

Simple example:

```java
try (Scanner fields = new Scanner("2026-12-01;Hà Nội;ONLINE;2;1500.50")) {
    fields.useDelimiter(";");

    String date = fields.next().strip();
    String region = fields.next().strip();
    String channel = fields.next().strip();
    String quantity = fields.next().strip();
    String unitPrice = fields.next().strip();
}
```

On untrusted data, do not call `next()` repeatedly without checking. A missing field throws `NoSuchElementException`, and the parser should turn errors into contextual messages. In the complete code, `requiredField()` uses `hasNext()` and verifies the value is non-empty before returning it.

`Scanner.useDelimiter()` takes a **regex**, not always a literal character. Semicolon `;` has no special regex meaning so it can be used directly. If the delimiter is `|` or `.`, escape the regex properly, e.g., `"\\|"` and `"\\."`.

## 7. Why Not Mix nextInt and nextLine Arbitrarily?

If you use `nextInt()` to read a number from a scanner and then immediately call `nextLine()`, the remaining newline can cause `nextLine()` to return an empty string:

```java
Scanner scanner = new Scanner(System.in);
int count = scanner.nextInt();
String restOfLine = scanner.nextLine(); // Có thể là chuỗi rỗng.
```

`nextInt()` only consumes the numeric token, not the rest of the line by default. In this lesson, the outer Scanner only calls `nextLine()`; the inner Scanner only splits tokens of **a single line** and never calls `nextLine()`. That boundary prevents token-and-line coordination bugs.

To parse numbers, the complete code reads the field as a `String` and checks format before calling `Integer.parseInt()`/`BigDecimal`. This is an intentional choice so the data source has a fixed numeric grammar regardless of the host machine's locale.

## 8. Charset, Locale, and Data Formatting

**Charset** determines how bytes are decoded into characters. **Locale** determines how certain APIs format/parse numbers, dates, and text for users.

They are two separate responsibilities:

- `StandardCharsets.UTF_8` ensures Vietnamese text is read and written accurately.
- `Locale.US` in the report presents decimals with a dot and grouping separators with a comma.
- `Locale.forLanguageTag("vi-VN")` can be used if the report serves Vietnamese readers and the system accepts that locale's display conventions.
- `BigDecimal(String)` interprets numbers using the standard decimal-dot grammar, independent of locale.

`Scanner` also provides `useLocale(Locale)`, `hasNextInt()`, and `nextBigDecimal()` for data sources whose numeric conventions match the chosen locale. However, if input is a machine-to-machine protocol specifying `125.25`, validate the format explicitly rather than automatically accepting `125,25`.

Do not rely on the machine's default locale for data protocols. A valid file must not turn into an error just because it runs in a container with a different locale.

## 9. Why Must BigDecimal Be Used for Money?

Binary floating-point numbers like `double` cannot represent all decimal values accurately. For money, repeated addition and multiplying by quantity can introduce discrepancies during comparison or rounding.

Do not write:

```java
double price = 0.1;
double total = price + price + price;
```

Use instead:

```java
BigDecimal price = new BigDecimal("0.10");
BigDecimal total = price.multiply(BigDecimal.valueOf(3));

System.out.println(total); // 0.30
```

Do not initialize from `new BigDecimal(0.1)` if the goal is preserving the exact decimal meaning of `0.1`. Use a valid string or `BigDecimal.valueOf(double)` when input is necessarily a double and you understand the conversion.

In this lesson, unit price has at most two decimal places and quantity is a positive integer. `price.multiply(BigDecimal.valueOf(quantity))` and `total.add(...)` are both exact; no intermediate rounding is needed. For taxes, discounts, or currency conversions, an explicit `RoundingMode` policy must be set.

## 10. Complete Java Program

Create the file `SalesTextReport.java`. The program uses syntax runnable on JDK 17 or newer, including modern Java APIs added after Java 5 such as `java.time`, `Files`, and `String.strip()`. The Java 5 heritage foundations remain `Scanner`, `Formatter`, generics, enums, enhanced for, and `EnumMap`.

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.EnumMap;
import java.util.Formatter;
import java.util.Locale;
import java.util.Map;
import java.util.Scanner;
import java.util.TreeMap;

public final class SalesTextReport {

    private enum Channel {
        ONLINE, STORE, PARTNER
    }

    private static final int MAX_LINE_LENGTH = 4096;
    private static final int MAX_REGION_LENGTH = 40;

    private static final class Sale {
        final LocalDate date;
        final String region;
        final Channel channel;
        final int quantity;
        final BigDecimal unitPrice;

        Sale(LocalDate date, String region, Channel channel,
                int quantity, BigDecimal unitPrice) {
            this.date = date;
            this.region = region;
            this.channel = channel;
            this.quantity = quantity;
            this.unitPrice = unitPrice;
        }
    }

    private static final class Totals {
        long records;
        long quantity;
        BigDecimal revenue = BigDecimal.ZERO;

        void add(Sale sale) {
            records = Math.addExact(records, 1L);
            quantity = Math.addExact(quantity, (long) sale.quantity);

            BigDecimal lineRevenue =
                    sale.unitPrice.multiply(
                            BigDecimal.valueOf(sale.quantity));
            revenue = revenue.add(lineRevenue);
        }
    }

    private static final class Aggregates {
        final Totals all = new Totals();

        final EnumMap<Channel, Totals> byChannel =
                new EnumMap<>(Channel.class);

        final Map<String, Totals> byRegion = new TreeMap<>();

        void add(Sale sale) {
            all.add(sale);

            byChannel.computeIfAbsent(
                    sale.channel, key -> new Totals()).add(sale);

            byRegion.computeIfAbsent(
                    sale.region, key -> new Totals()).add(sale);
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Cách dùng: java SalesTextReport <input> <output>");
        }

        Path input = Paths.get(args[0]).toAbsolutePath().normalize();
        Path output = Paths.get(args[1]).toAbsolutePath().normalize();

        if (input.equals(output)) {
            throw new IllegalArgumentException(
                    "Đường dẫn input và output phải khác nhau");
        }

        Aggregates result = analyze(input);
        writeReport(output, result);

        System.out.printf(Locale.US,
                "Đã xử lý %,d bản ghi; %,d sản phẩm.%n",
                result.all.records, result.all.quantity);
    }

    private static Aggregates analyze(Path input) throws IOException {
        Aggregates result = new Aggregates();

        try (Scanner lines = new Scanner(
                Files.newBufferedReader(input, StandardCharsets.UTF_8))) {

            long lineNumber = 0L;

            while (lines.hasNextLine()) {
                String rawLine = lines.nextLine();
                lineNumber++;

                if (rawLine.length() > MAX_LINE_LENGTH) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNumber + ": vượt độ dài cho phép");
                }

                String line = rawLine.strip();
                if (line.isEmpty() || line.startsWith("#")) {
                    continue;
                }

                try {
                    result.add(parseSale(line));
                } catch (IllegalArgumentException e) {
                    throw new IllegalArgumentException(
                            "Dòng " + lineNumber + ": "
                            + e.getMessage(), e);
                }
            }

            // Scanner có thể lưu IOException thay vì ném ngay.
            if (lines.ioException() != null) {
                throw new IOException(
                        "Lỗi đọc tệp: " + input, lines.ioException());
            }
        }

        return result;
    }

    private static Sale parseSale(String line) {
        int separators = 0;
        for (int i = 0; i < line.length(); i++) {
            if (line.charAt(i) == ';') {
                separators++;
            }
        }

        if (separators != 4) {
            throw new IllegalArgumentException(
                    "cần đúng 5 trường, cách nhau bằng 4 dấu ;");
        }

        try (Scanner fields = new Scanner(line)) {
            fields.useDelimiter(";");

            String dateText = requiredField(fields, "date");
            String region = requiredField(fields, "region");
            String channelText = requiredField(fields, "channel");
            String quantityText = requiredField(fields, "quantity");
            String priceText = requiredField(fields, "unitPrice");

            if (fields.hasNext()) {
                throw new IllegalArgumentException("thừa trường dữ liệu");
            }

            if (region.length() > MAX_REGION_LENGTH) {
                throw new IllegalArgumentException("region quá dài");
            }
            for (int i = 0; i < region.length(); i++) {
                if (Character.isISOControl(region.charAt(i))) {
                    throw new IllegalArgumentException(
                            "region chứa ký tự điều khiển");
                }
            }

            LocalDate date;
            try {
                date = LocalDate.parse(dateText);
            } catch (DateTimeParseException e) {
                throw new IllegalArgumentException(
                        "date phải là ngày ISO hợp lệ", e);
            }

            Channel channel;
            try {
                channel = Channel.valueOf(channelText);
            } catch (IllegalArgumentException e) {
                throw new IllegalArgumentException(
                        "channel không hợp lệ: " + channelText, e);
            }

            if (!quantityText.matches("[1-9][0-9]*")) {
                throw new IllegalArgumentException(
                        "quantity phải là số nguyên dương");
            }

            int quantity;
            try {
                quantity = Integer.parseInt(quantityText);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(
                        "quantity vượt giới hạn int", e);
            }

            if (!priceText.matches("(0|[1-9][0-9]*)(\\.[0-9]{1,2})?")) {
                throw new IllegalArgumentException(
                        "unitPrice phải là số không âm, tối đa 2 số lẻ");
            }

            BigDecimal unitPrice = new BigDecimal(priceText);

            return new Sale(date, region, channel, quantity, unitPrice);
        }
    }

    private static String requiredField(
            Scanner scanner, String fieldName) {

        if (!scanner.hasNext()) {
            throw new IllegalArgumentException(
                    "thiếu trường " + fieldName);
        }

        String value = scanner.next().strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                    "trường " + fieldName + " rỗng");
        }
        return value;
    }

    private static void writeReport(
            Path output, Aggregates result) throws IOException {

        BufferedWriter writer =
                Files.newBufferedWriter(output, StandardCharsets.UTF_8);

        try (Formatter out = new Formatter(writer, Locale.US)) {
            out.format("BÁO CÁO GIAO DỊCH - ĐƠN VỊ USD%n");
            out.format("====================================%n");
            out.format("Tổng bản ghi : %,d%n", result.all.records);
            out.format("Tổng số lượng: %,d%n", result.all.quantity);
            out.format("Tổng doanh thu: %,.2f USD%n%n",
                    result.all.revenue);

            out.format("THEO KÊNH%n");
            out.format("%-18s %10s %12s %18s%n",
                    "Kênh", "Bản ghi", "Số lượng", "Doanh thu USD");

            for (Channel channel : Channel.values()) {
                Totals totals = result.byChannel.get(channel);
                if (totals == null) {
                    continue;
                }

                out.format("%-18s %,10d %,12d %,18.2f%n",
                        channel.name(), totals.records,
                        totals.quantity, totals.revenue);
            }

            out.format("%nTHEO KHU VỰC%n");
            out.format("%-18s %10s %12s %18s%n",
                    "Khu vực", "Bản ghi", "Số lượng", "Doanh thu USD");

            for (Map.Entry<String, Totals> entry
                    : result.byRegion.entrySet()) {

                Totals totals = entry.getValue();

                out.format("%-18s %,10d %,12d %,18.2f%n",
                        entry.getKey(), totals.records,
                        totals.quantity, totals.revenue);
            }

            out.flush();

            // Formatter có thể ghi nhớ IOException nội bộ.
            if (out.ioException() != null) {
                throw new IOException(
                        "Lỗi định dạng/ghi báo cáo", out.ioException());
            }
        }
    }
}
```

The program uses no database and has no dependencies outside the JDK. It intentionally processes data sequentially so reading, validation, and accumulation can be followed clearly. For small or medium files, this is easier to test than introducing concurrency without a need.

Note: `MAX_LINE_LENGTH` checks after `nextLine()` has already read the line. It is not an absolute memory safeguard against malicious infinitely long inputs. When receiving untrusted data at scale, use a line-limited reader right at the input layer.

## 11. Compiling and Running

Use JDK 17 or newer for all APIs and syntax in the example:

```text
javac -encoding UTF-8 SalesTextReport.java
java SalesTextReport input.txt report.txt
```

Run from the directory containing the source and `input.txt` or pass full paths for both arguments. Upon successful completion, the program prints:

```text
Đã xử lý 5 bản ghi; 12 sản phẩm.
```

The `report.txt` file is written in UTF-8. If a data error occurs during `analyze()`, the program halts before calling `writeReport()`. If a write error happens during the output phase, an incomplete output file may remain; production implementations should write to a temporary file and atomically replace when the filesystem supports it.

## 12. Verifying Aggregate Results

From the five sample lines, the program must compute:

| Group | Records | Quantity | Revenue (USD) |
| --- | ---: | ---: | ---: |
| Total | 5 | 12 | 4,776.35 |
| ONLINE | 3 | 8 | 4,150.60 |
| STORE | 1 | 1 | 250.00 |
| PARTNER | 1 | 3 | 375.75 |
| Hà Nội | 2 | 5 | 3,376.75 |
| Đà Nẵng | 2 | 3 | 1,000.00 |
| TP.HCM | 1 | 4 | 399.60 |

Total revenue by channel must match total revenue by region and the grand total:

\[
4150.60 + 250.00 + 375.75 = 4776.35
\]

\[
3376.75 + 1000.00 + 399.60 = 4776.35
\]

Channel ordering follows enum order: `ONLINE`, `STORE`, `PARTNER`. Region ordering via default `TreeMap` relies on Unicode string comparison, not necessarily Vietnamese alphabetical order. If natural linguistic sorting is needed, use a `Collator` for the appropriate locale per presentation policy.

## 13. Reading Formatter and Format Specifiers

`Formatter` creates reports with stable layouts via format strings and arguments:

| Pattern | Purpose | Example |
| --- | --- | --- |
| `%s` | Insert string | Region name |
| `%-18s` | Left-align in minimum width 18 | Name column |
| `%10d` | Right-align integer, minimum width 10 | Record count |
| `%,10d` | Integer with locale grouping separator | `1,000` with US |
| `%,18.2f` | Decimal with 2 fractional digits, with grouping | `4,776.35` with US |
| `%n` | Platform-specific line separator | Separate report rows |
| `%%` | Print literal percent sign | `100%` |

**Width** in Formatter is a minimum width in Java character units, not an exact pixel measurement across all fonts/terminals. Accented Unicode names or characters with special display widths can cause tables to misalign in some terminals.

The format string must be controlled by the program; input data must only be passed as arguments. For example, a region name containing `%` passed via `%s` is printed as data, not interpreted as a format directive.

## 14. Controlling Report Locale

In the code, `new Formatter(writer, Locale.US)` gives grouping and decimal separators consistent meaning under US rules.

If you need a report for Vietnamese users, you can construct the formatter with:

```java
Locale reportLocale = Locale.forLanguageTag("vi-VN");

try (Formatter out = new Formatter(
        Files.newBufferedWriter(output, StandardCharsets.UTF_8),
        reportLocale)) {
    out.format("Tổng doanh thu: %,.2f%n", total);
    out.flush();
    if (out.ioException() != null) {
        throw new IOException("Ghi báo cáo thất bại", out.ioException());
    }
}
```

Formatting characters for grouping and decimals of a locale may depend on runtime locale data/providers. Therefore, in systems with strict output contracts, write snapshot tests against the supported runtime or use a fixed machine-to-machine format.

**Do not use a human-formatted report as input for another system** if the protocol has not strictly specified locale, delimiter, and escaping. When machine-to-machine exchange is needed, prefer strictly defined CSV/JSON with appropriate libraries.

## 15. Using Scanner with Error Control

`Scanner` is convenient, though several points should be remembered:

- `next()` and `nextInt()` can throw exceptions if tokens are missing or have the wrong type.
- `hasNext()` helps check for a token before reading, but does not replace schema validation.
- `useDelimiter(regex)` uses regular expressions; complex regexes can consume CPU on bad input.
- `hasNextLine()` and `nextLine()` suit formats with clear line boundaries.
- `ioException()` returns the last IOException recorded by Scanner while reading, if any.
- `close()` closes the closeable underlying source owned by Scanner.

In the sample program, the outer `Scanner` is constructed from a reader opened via `Files.newBufferedReader()`, so when try-with-resources exits, both Scanner and reader are closed. The inner Scanner is closed after the parser processes each line.

Do not close a Scanner built over `System.in` if the program still needs to read the console afterward, because closing the Scanner can also close the underlying stream. In this lesson, a dedicated file is used, so closing is correct.

## 16. Why Validate Quantity and Unit Price Before Parsing?

Data in external files can be malformed in many ways. For example:

```text
2026-12-01;Hà Nội;ONLINE;0;1500.50
2026-12-01;Hà Nội;ONLINE;-2;1500.50
2026-12-01;Hà Nội;ONLINE;2;1500,50
2026-12-01;Hà Nội;ONLINE;2;15.999
2026-02-30;Hà Nội;ONLINE;2;1500.50
2026-12-01;Hà Nội;UNKNOWN;2;1500.50
```

The program rejects these lines because quantity must be positive, price uses a dot with at most two decimal digits, dates must actually exist, and channel must belong to the enum.

Checking regexes before parsing yields clear error messages. Afterward `Integer.parseInt()` still needs error handling if the number exceeds `int` range. `BigDecimal(String)` processes decimals that have passed the grammar check.

The approach in this lesson is **fail-fast**: encountering one bad line stops everything. A large ingestion system may choose a different policy, such as collecting errors into a quarantine file and aggregating only valid lines. In that case, the report must clearly state how many lines were accepted and rejected; errors must never be silently ignored.

## 17. Why Use EnumMap, TreeMap, and Generics?

Sales channels are a finite value set, so `enum` reflects the domain more accurately than free-form strings. `Channel.valueOf()` is case-sensitive, helping detect schema violations.

`EnumMap<Channel, Totals>` is advantageous when keys are enums: type-safe, clean iteration, and typically resource-efficient. `TreeMap<String, Totals>` keeps regions in a deterministic order per the map's comparator.

Generics eliminate manual casts and let the compiler catch mismatched key/value pairings. `computeIfAbsent()` is an API added after Java 5 that is widely used in modern JDKs; it is convenient for creating an accumulator when encountering a new key.

For reports needing to preserve appearance order in the file, replace `TreeMap` with `LinkedHashMap`. For reports sorted by Vietnamese alphabetical order, configure a comparator via `Collator` and enforce a consistent region-name normalization policy.

## 18. Memory and Throughput of the Program

The program streams line by line and only retains the object for one line during parsing. It does not load the entire file into a list of transactions. Nevertheless, aggregates by region and channel still grow with the number of unique keys.

Memory estimate:

- Many lines sharing one region: map entry count does not grow with line count.
- Very many distinct region values: `byRegion` grows with unique keys.
- Extremely long input lines: `nextLine()` can allocate a huge string before code checks the character limit.
- Each line creates a new Scanner and compiles/applies a delimiter regex; this carries noticeable overhead.

`Scanner` suits lessons, internal CLIs, and moderate data sources. For files with millions of lines or high-throughput requirements, measure in practice and consider `BufferedReader` with a simpler parser or a dedicated streaming parser. Never assume Scanner is always the fastest choice.

If splitting processing across an executor, maintain ownership of aggregate results and avoid writing concurrently to `EnumMap`/`TreeMap` without synchronization. The sequential sample is simple, accurate, and sufficient to verify results.

## 19. Handling Report Write Errors

`Formatter` has an easy-to-miss detail: certain IOExceptions from the output target may be retained internally rather than thrown immediately on `format()`. After writing, you can call `flush()` and check `ioException()`.

In the complete code:

```java
out.flush();
if (out.ioException() != null) {
    throw new IOException(
            "Lỗi định dạng/ghi báo cáo", out.ioException());
}
```

When creating a `Formatter` over a `BufferedWriter`, closing the Formatter also closes the target stream. Try-with-resources is a clean way to guarantee resources are released.

If an application must ensure no partial report exists on power loss or disk full, add a step writing to a temporary file, verifying write completion, and replacing the target. Using `Formatter` alone does not provide transactions or filesystem atomicity.

## 20. Testing: Valid and Invalid Data

Create independent test cases and verify both whether a report is produced or not:

| Test Case | Expected |
| --- | --- |
| Sample 5-record file | Total 12 items, revenue 4776.35 USD |
| Empty file | Report with 0 totals and empty group tables |
| Comment lines only | Zero transactions |
| Region names with Vietnamese diacritics | Preserved when reading and writing UTF-8 |
| Line missing one field | Error reported with line number |
| Line with extra `;` | Rejected due to wrong field count |
| `quantity=0` or negative | Rejected |
| `quantity` exceeding `int` range | Clear error reported |
| `unitPrice=1.999` | Rejected for exceeding two decimal places |
| `unitPrice=1,99` | Rejected for violating source format |
| Non-existent date | Rejected via `LocalDate.parse` |
| `channel` not in enum | Rejected |
| Multiple lines with same channel/region | Totals summed accurately |
| Input and output paths identical | Rejected before writing |
| Output directory lacks write permission | I/O error reported |
| Scanner encounters read error | Detected via `ioException()` |

Run test cases in local/staging environments. For monetary calculations, compare using `BigDecimal.compareTo()` when comparing numeric values regardless of scale, or `equals()` when scale is part of the contract.

## 21. Result Verification Workflow

A sensible manual verification workflow:

1. Create the sample file in UTF-8 preserving Vietnamese diacritics.
2. Compile the source on the target JDK.
3. Run the program and verify exit status.
4. Cross-check total records/quantity/revenue with manual calculations.
5. Sum revenue across the three channels; it must equal the grand total.
6. Sum revenue across all regions; it must equal the grand total.
7. Verify enum grouping and region names.
8. Intentionally corrupt one line's format and verify line-number error reporting.
9. Verify failed output is not mistaken for a valid report.
10. Test a record with Vietnamese diacritics and inspect the resulting file in UTF-8.

In CI, move parsing and aggregation into separate reusable unit tests; do not force tests to invoke `main()` and compare whole files when only verifying a single calculation.

## 22. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using default charset | Vietnamese text garbled on other machines | Specify UTF-8 explicitly |
| Using regex delimiter without escaping | Fields split incorrectly | Escape regex metacharacters |
| Calling `next()` when out of tokens | Exception lacking context | Call `hasNext()` and report field name |
| Mixing `nextInt()` with `nextLine()` carelessly | Skips lines or reads empty string | Separate scanners for lines and fields |
| Using `double` for money | Binary floating-point error | Use `BigDecimal` from String |
| Trusting default locale | Input data changes interpretation | Define grammar and locale explicitly |
| Not checking column count | Data shifts across schema | Count delimiters and check fields |
| Ignoring invalid data | Incomplete aggregates without warning | Fail-fast or transparent quarantine |
| Keeping all transactions in a list | Heap grows with line count | Streaming aggregation |
| Closing `System.in` accidentally | Cannot read console further | Manage Scanner ownership |
| Not checking `Formatter.ioException()` | Write errors may be missed | Flush and check after formatting |
| Treating Formatter table as CSV | Lacks standard quoting/escaping | Use dedicated machine-to-machine format |
| Overwriting input with output | Source data lost | Validate paths and write policy |
| Allowing threads to mutate `TreeMap` unprotected | Race conditions | Single owner or proper synchronization |

## 23. Extending the Lab

Each part can be upgraded once the basic version works reliably:

- **Date filtering:** use `LocalDate` to select a date range and exclude out-of-range records.
- **Daily statistics:** use `TreeMap<LocalDate, Totals>` to view daily trends.
- **Computing averages:** divide revenue by quantity with an explicitly chosen scale and `RoundingMode`.
- **Sorting by revenue:** create a list of key/totals pairs and use a comparator without mutating the map while iterating.
- **Top-N regions:** use a heap/priority queue when the number of regions is large.
- **Multi-locale reports:** separate the report renderer from the parser so display locale never affects source data.
- **Machine-readable reports:** use a CSV or JSON parser/serializer with defined escaping.
- **Quarantining bad data:** collect errors by line along with rejected counts, and never report totals as if everything succeeded.
- **Resource limits:** cap oversized lines before allocation, cap key counts, and cap file size.
- **Atomic export:** write to a temporary file on the same filesystem and move as supported.

Do not add concurrency or heavy libraries just to make a small lab run. Every improvement should be grounded in correctness, performance, and maintainability requirements.

## 24. Self-Assessment Exercises

**Exercise 1.** Why does the program use an outer Scanner by line instead of reading all tokens in the file with a single Scanner?

**Answer:** To track line numbers for error reporting, skip comments, and prevent data on one line from "spilling" into fields of the next line.

**Exercise 2.** Why is `new BigDecimal("0.10")` better suited for money than `new BigDecimal(0.10)`?

**Answer:** A string carries an exact decimal representation; a double is a binary float that may not represent that exact value.

**Exercise 3.** How does `%n` in Formatter differ from `\n` in a format string?

**Answer:** `%n` uses the platform-appropriate line separator; `\n` is a fixed newline character in Java strings. For text reports, `%n` is usually the convenient choice.

**Exercise 4.** Why does `Locale.US` apply only to output in this lesson?

**Answer:** The input grammar already fixes the decimal dot. Locale only determines how the report is presented to human readers.

**Exercise 5.** What makes `EnumMap` good when grouping by Channel?

**Answer:** Keys are enums, type-safe, iterated in the natural order of enum constants, and typically memory-efficient.

**Exercise 6.** When input has one bad line, does the sample program produce a report containing totals of preceding lines?

**Answer:** No. The entire analysis phase finishes before report generation, so parse errors halt the program before opening output.

**Exercise 7.** Why not use Formatter to create a CSV file via fixed-width column alignment?

**Answer:** Column alignment is for human visual reading and does not implement CSV delimiter, quoting, and escaping rules.

**Exercise 8.** When the number of distinct region names grows to millions, is program memory still constant?

**Answer:** No. The number of groups in `TreeMap` grows with unique keys, even though the program does not retain all raw transactions.

## 25. Pre-Production Checklist

1. Is there an input contract for charset, delimiter, column count, numeric formats, and locale?
2. Are there explicit policies for blank lines, comments, and headers?
3. Are date, enum, quantity, and price types validated before accumulating?
4. Is the currency consistent and stated in the report?
5. Is `BigDecimal` used for monetary calculations?
6. Are missing/extra fields and failing line numbers handled?
7. Are limits enforced on untrusted data volume and size?
8. Are Scanner/reader/writer/Formatter closed via try-with-resources?
9. Are `Scanner.ioException()` and `Formatter.ioException()` checked?
10. Does output avoid colliding with input and avoid partial reports?
11. Are results verified by comparing group sums against grand totals?
12. Are Vietnamese text, empty files, and malformed data tested?
13. Are group ordering and report locale explicitly decided?
14. Are human-readable reports prevented from being misused as machine-to-machine data?
15. Are performance and memory footprint verified with realistic file sizes?

## 26. References

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html): tokenization, delimiter regex, `hasNextLine()`, `nextLine()`, and `ioException()`.
- [Java SE API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): format syntax, locale, field width, `%n`, and `ioException()`.
- [Java SE API — BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html): exact decimal arithmetic.
- [Java SE API — EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): map with enum keys.
- [Java SE API — Files](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): readers/writers with explicit charsets.
- [Java SE API — LocalDate](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/time/LocalDate.html): ISO 8601 date validation.

**Takeaway:** `Scanner` is suited for reading files line by line and parsing tokens under a clear schema; `Formatter` is suited for generating text reports for human readers. Separate source grammar from display locale, use `BigDecimal` for money, close resources per their lifecycle, and never silently skip invalid records. A program can be concise, yet its results must be verifiable.
