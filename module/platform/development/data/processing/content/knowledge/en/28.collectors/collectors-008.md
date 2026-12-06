# Joining Strings with Explicit Formatting

> **Chapter:** Collector  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API. Learners distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the three overloads `Collectors.joining()`, `joining(delimiter)`, and `joining(delimiter, prefix, suffix)`, including their behavior on empty, single-element, and multi-element sources.
2. Distinguish **converting objects to strings**, **joining strings**, and **output format encoding/escaping**; never treat `joining(",")` as a complete CSV/JSON/SQL writer.
3. Choose the right delimiter, prefix, suffix, newline, charset, locale, timezone, currency format, and element ordering according to a testable **output contract**.
4. Combine `map`, `Collectors.mapping`, `groupingBy`, and `Collectors.joining` to export ID lists or per-group summaries without losing record identity.
5. Use `String.join` and `StringJoiner` when needs are simple or procedural string building is required, and state how they differ from terminal collectors.
6. Write a Java 17 example exporting payment reports by `customerId` and CSV obeying basic quoting rules; reconcile lists, order, and `SUM/COUNT` against an independent oracle.
7. Analyze the limits of string joining on large data, `parallelStream`, batch/streaming/distributed processing, retries, and publication.
8. Design tests covering empty inputs, `null`, delimiter characters inside values, double quotes, CR/LF, Unicode, duplicates, non-deterministic order, and truncated outputs.

## 2. Context: One Pipeline With Multiple String Representations of the Same Data

Suppose a system receives payment events, keeps only `PAID`, and groups by customer:

```text
Source events
  → parse/validate
  → filter(status == PAID)
  → sort by publication key
  → groupBy(customerId)
  → SUM(amountUsd), COUNT(eventId)
  → emit human-readable report + CSV file for downstream
```

Different outputs serve different goals:

- **Summary notification:** `PAID: e-01, e-02, e-03`.
- **Dashboard label:** `[e-01 | e-02]`.
- **Per-customer summary line:** `c-01(sum=120.50,count=2,ids=[e-01, e-02])`.
- **Normalized CSV:** rows with `event_id,customer_id,amount_usd,event_time`, each value escaped per rules.
- **Report version manifest:** a string or document supporting checksum verification and source/rule version lineage.

All may involve joining strings, yet **no single delimiter fits every case**. Inserting commas to display IDs is completely different from generating CSV where fields themselves can contain commas, double quotes, or CR/LF.

### Separating Three Layers of Responsibility

```mermaid
flowchart LR
    A["Typed data: Payment / Stats"] --> B["Normalize & pick order"]
    B --> C["Format each field per schema"]
    C --> D["Escape/quote per target format"]
    D --> E["Collectors.joining(...)"]
    E --> F["Output string"]
    F --> G["Verify & publish exact version"]
```

`joining` **concatenates `CharSequence` elements into one `String`**; it does not replace normalization, identity checks, escaping, validation, or pipeline commits.

## 3. Three Overloads of Collectors.joining

`java.util.stream.Collectors` provides three overloads:

```java
// Simplified signatures for pedagogical clarity:
Collector<CharSequence, ?, String> joining()

Collector<CharSequence, ?, String> joining(
    CharSequence delimiter)

Collector<CharSequence, ?, String> joining(
    CharSequence delimiter,
    CharSequence prefix,
    CharSequence suffix)
```

Used as **terminal collection**:

```java
List<String> ids = List.of("e-01", "e-02", "e-03");

String compact = ids.stream()
    .collect(Collectors.joining());
// "e-01e-02e-03"

String delimited = ids.stream()
    .collect(Collectors.joining(", "));
// "e-01, e-02, e-03"

String wrapped = ids.stream()
    .collect(Collectors.joining(", ", "[", "]"));
// "[e-01, e-02, e-03]"
```

Import `java.util.List` and `java.util.stream.Collectors`. `CharSequence` includes `String` and related types, though in reporting code you should normalize inputs into consistently formatted strings.

### What Each Parameter Means

| Component | Role | Example |
|---|---|---|
| `delimiter` | Inserted **between** consecutive elements | `", "`, `" | "`, `"\r\n"` |
| `prefix` | Placed **once at the very start** of the output | `"["`, `"PAID{"` |
| `suffix` | Placed **once at the very end** of the output | `"]"`, `"}"` |
| Each element | Already a `CharSequence` or mapped to string | `"e-01"`, `"100.00"` |

The delimiter is **never** inserted before the first element or after the last element. Prefix/suffix wrap the **entire result**, not each individual element.

### Example Avoiding Common Confusion

```java
String result = Stream.of("a", "b")
    .collect(Collectors.joining("|", "BEGIN:", ":END"));
// "BEGIN:a|b:END", NOT "BEGIN:a:END|BEGIN:b:END".
```

To wrap each element individually before joining:

```java
String result = Stream.of("a", "b")
    .map(x -> "[" + x + "]")
    .collect(Collectors.joining(", "));
// "[a], [b]"
```

## 4. Empty Input, Single Element, and Results with Prefix/Suffix

A mandatory behavior to know so you never produce malformed files/reports is that **the three-argument overload still emits `prefix + suffix` when there are zero elements**.

| Elements | `joining()` | `joining(", ")` | `joining(", ", "[", "]")` |
|---|---|---|---|
| Empty | `""` | `""` | `"[]"` |
| Single `"a"` | `"a"` | `"a"` | `"[a]"` |
| `"a","b"` | `"ab"` | `"a, b"` | `"[a, b]"` |

Java 17 example:

```java
String emptyPlain = Stream.<String>empty()
    .collect(Collectors.joining());
String emptyWrapped = Stream.<String>empty()
    .collect(Collectors.joining(", ", "[", "]"));

System.out.println(emptyPlain.equals(""));   // true
System.out.println(emptyWrapped.equals("[]")); // true
```

**Important:** `"[]"` may be a valid result for an empty list, yet must never be misinterpreted as "all records processed" if the pipeline failed earlier. Empty because **zero valid records exist** differs from empty because **reading the source failed**.

### Delimiters Containing Newlines

```java
String lines = Stream.of("header", "row-1", "row-2")
    .collect(Collectors.joining("\n", "", "\n"));
```

The resulting string includes a **trailing newline** specified by `suffix`. Without a trailing newline, use `joining("\n")`. If a CSV contract specifies CRLF, use `"\r\n"` explicitly; never assume `System.lineSeparator()` fits every consumer or checksum.

### Do Not Mistake Empty Output for a Format Bug

With `joining("\n", "START\n", "\nEND")` on an empty Stream, the output is `"START\n\nEND"` (two consecutive newlines from prefix and suffix). That follows the joining contract; if you want different output on empty streams, pick prefix/suffix accordingly or handle empty explicitly.

## 5. Inputs Must Be CharSequence: Use map or mapping

`Collectors.joining` does not automatically know how to format a `Payment`, `BigDecimal`, or `Instant`. For Streams of domain objects, map them to schema-compliant strings first:

```java
record Item(String id, int quantity) {}

String ids = Stream.of(
    new Item("l-01", 2),
    new Item("l-02", 5)
)
    .map(Item::id)
    .collect(Collectors.joining(", ", "[", "]"));
// "[l-01, l-02]"
```

If you write:

```java
// Wrong purpose: joins implementation-dependent toString(),
// which may violate the output schema.
items.stream()
    .map(Object::toString)
    .collect(Collectors.joining(","));
```

the format depends on the object's `toString()`, which can shift during class refactors, field additions, or Java upgrades. Exports meant for consumers require an **explicit formatting function** per contract.

### Mapping and Joining Are Two Separate Layers

```java
List<BigDecimal> amounts = List.of(
    new BigDecimal("100.00"),
    new BigDecimal("20.50")
);

String amountText = amounts.stream()
    .map(BigDecimal::toPlainString)
    .collect(Collectors.joining(", "));
// "100.00, 20.50"
```

`BigDecimal::toPlainString` produces plain decimal notation without scientific exponents; it does not enforce currency, scale, rounding, or `null` output policy. Validate and normalize those in an earlier stage.

### Avoid Joining Debug Forms Without a Schema

```text
"[Payment[eventId=e-01, amount=100.00], Payment[...]]"
```

That is debug `toString()` output for records/Lists, **not a stable schema for re-parsing**. When downstream must parse outputs, use properly escaped CSV, a JSON serializer, Protocol Buffers, Avro, or a formal serialization contract.

## 6. String.join, StringJoiner, and Collectors.joining: Choosing the Right Tool

| Tool | Input | Best For | Caveats |
|---|---|---|---|
| `String.join(delimiter, elements...)` | Varargs `CharSequence` or `Iterable<? extends CharSequence>` | Joining an existing collection/array of strings | No prefix/suffix overload; null handling must be guarded |
| `new StringJoiner(delimiter,prefix,suffix)` | Imperative `add` calls | Procedural string assembly, empty-value control, partial merging | `merge` has specific semantics; not a stream collector |
| `Collectors.joining(...)` | `Stream<CharSequence>` | Terminal collector paired with `map/filter/sorted/groupingBy` | Buffers full output in RAM until completion |
| `StringBuilder` | Fine-grained conditional appends | Procedural optimization, tight output control | Manual delimiter, escaping, and empty-state management |

Example:

```java
List<String> ids = List.of("e-01", "e-02");

String a = String.join(" | ", ids);
String b = ids.stream().collect(Collectors.joining(" | "));

StringJoiner joiner = new StringJoiner(" | ", "[", "]");
for (String id : ids) {
    joiner.add(id);
}
String c = joiner.toString();

// a == b == "e-01 | e-02"
// c == "[e-01 | e-02]"
```

`StringJoiner` resides in `java.util`. Even when building procedurally, you must still format and escape each element before calling `add`.

### StringJoiner.setEmptyValue

```java
StringJoiner j = new StringJoiner(", ", "[", "]");
System.out.println(j); // []
j.setEmptyValue("(none)");
System.out.println(j); // (none)
j.add("e-01");
System.out.println(j); // [e-01]
```

`setEmptyValue` affects only the **zero-element state**. Once any element is `add`ed, `StringJoiner` uses its delimiter, prefix, and suffix normally. `Collectors.joining` has no `emptyValue` parameter; if you need a special string on empty inputs, handle it after the terminal op or write a tested custom collector/formatter.

### Null Can Become Literal Text `"null"`

`StringJoiner.add(null)` appends the text `"null"` per contract. With `String.join`, `null` elements can also turn into `"null"`; `Collectors.joining` behaves identically via its underlying `CharSequence` joining. **Never use that behavior to silently turn errors into valid-looking text.** Decide upfront: reject, render an intentional `"(missing)"`, or emit typed nulls via an appropriate serializer.

## 7. Define the Output Format Contract Before Coding

An exported report file is an interface between systems. The output contract must specify:

| Decision | Explicit Example | Consequence If Omitted |
|---|---|---|
| Record scope | `status=PAID` only, post-validation | Mixes `PENDING` or leaks invalid records |
| Sort key | `customerId ASC, eventId ASC` | Output/checksum changes across runs |
| Field order | `event_id,customer_id,amount_usd,event_time` | Consumers misread columns |
| Delimiter | Comma for CSV, `", "` for display IDs | Ambiguity when values contain delimiters |
| Escaping/quoting | CSV quoting for comma, quote, CR, LF | Fails to re-parse |
| Charset | UTF-8 | Corrupts Unicode text |
| Newline | CRLF `"\r\n"` for CSV | Checksum differs across OSes |
| Money format | USD decimal scale 2, `toPlainString()` | Wrong cents, locale formatting, decimal marks |
| Timestamps | UTC ISO-8601 `Instant.toString()` | Timezone drift, inconsistent format |
| Null/missing | Reject or agreed sentinel | Confuses missing data with literal `"null"` |
| Duplicates | By `eventId`/revision and policy | Wrong `SUM/COUNT` after replay |
| Versioning | `sourceSnapshotId`, `ruleVersion`, `reportVersion` | Report cannot be reproduced |
| Publication boundary | Write staging then atomic manifest | Readers observe half-written files |

**Never use `Locale.getDefault()` for stable machine-readable exports** unless locale is explicitly part of the contract. For instance, `String.format("%,.2f", value)` varies decimal separators by locale and must not replace `BigDecimal.toPlainString` when CSV requires a dot decimal point.

## 8. Sample Dataset: Source Order Differs from Publication Order

A job reads seven payments: six `PAID` and one `PENDING`. Read order intentionally **does not** match publication order:

| Source Order | eventId | customerId | status | amountUsd | eventTime (UTC) |
|---:|---|---|---|---:|---|
| 1 | e-04 | c-02 | PAID | 5.00 | 2026-11-29T10:04:00Z |
| 2 | e-01 | c-01 | PAID | 100.00 | 2026-11-29T10:01:00Z |
| 3 | e-05 | c-03 | PENDING | 999.00 | 2026-11-29T10:05:00Z |
| 4 | e-03 | c-02 | PAID | 40.00 | 2026-11-29T10:03:00Z |
| 5 | e-07 | c-03 | PAID | 7.50 | 2026-11-29T10:07:00Z |
| 6 | e-02 | c-01 | PAID | 20.50 | 2026-11-29T10:02:00Z |
| 7 | e-06 | c-03 | PAID | 12.50 | 2026-11-29T10:06:00Z |

After validation, filtering, and sorting by `(customerId,eventId)`, the six PAID events are ordered:

```text
e-01, e-02, e-03, e-04, e-06, e-07
```

Expected aggregation:

| customerId | Ordered eventIds | SUM(amountUsd) | COUNT |
|---|---|---:|---:|
| c-01 | e-01, e-02 | 120.50 | 2 |
| c-02 | e-03, e-04 | 45.00 | 2 |
| c-03 | e-06, e-07 | 20.00 | 2 |
| **Total** | **6 PAID** | **185.50** | **6** |

**Note:** the `PENDING` payment of 999.00 is schema-valid yet **contributes no revenue**. Filtering it out is neither a parse error nor a lost record, and must not increment `COUNT(PAID)`.

## 9. Complete Java 17 Example: Joining Reports and Formatted CSV with Verification

This program uses only standard Java 17 libraries. It:

1. Validates seven payments and verifies event IDs are unique in the source snapshot.
2. Filters `PAID` and sorts by `(customerId,eventId)`.
3. Uses `groupingBy(..., mapping(..., joining(...)))` to format per-customer ID lists.
4. Uses `Map.merge` with `BigDecimal` to compute `SUM/COUNT` independently of string joining.
5. Uses `Collectors.joining(" | ", "REPORT{", "}")` to build the canonical summary message.
6. Builds CSV with header, fixed column order, quoting for commas/quotes/CR/LF, and CRLF newlines.
7. Asserts against a hand-computed oracle, expected report string, and expected CSV string before printing success.

Save as `JoiningReportExample.java`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class JoiningReportExample {
    enum Status { PAID, PENDING }

    record Payment(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        Instant eventTime
    ) {}

    record Stats(BigDecimal sumUsd, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sumUsd.add(other.sumUsd()),
                Math.addExact(count, other.count())
            );
        }
    }

    static final String CSV_HEADER =
        "event_id,customer_id,amount_usd,event_time";

    static Payment payment(
            String eventId, String customerId, Status status,
            String amount, String instantUtc) {
        return new Payment(
            eventId, customerId, status,
            new BigDecimal(amount), Instant.parse(instantUtc));
    }

    static Payment validate(Payment p) {
        if (p == null
                || p.eventId() == null || p.eventId().isBlank()
                || p.customerId() == null || p.customerId().isBlank()
                || p.status() == null
                || p.amountUsd() == null
                || p.amountUsd().signum() < 0
                || p.amountUsd().scale() != 2
                || p.eventTime() == null) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
        return p;
    }

    // Basic syntactic CSV escaping: embedded quotes are doubled;
    // fields with comma, quote, CR/LF are wrapped in quotes.
    // This is NOT a formula-injection defense when opened in Excel.
    static String csvCell(String text) {
        Objects.requireNonNull(text, "CSV_NULL_FIELD");
        boolean quote = text.indexOf(',') >= 0
            || text.indexOf('"') >= 0
            || text.indexOf('\r') >= 0
            || text.indexOf('\n') >= 0;
        String escaped = text.replace("\"", "\"\"");
        return quote ? "\"" + escaped + "\"" : escaped;
    }

    static String csvRow(Payment p) {
        return String.join(",",
            csvCell(p.eventId()),
            csvCell(p.customerId()),
            csvCell(p.amountUsd().toPlainString()),
            csvCell(p.eventTime().toString())
        );
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            payment("e-04", "c-02", Status.PAID,
                "5.00", "2026-11-29T10:04:00Z"),
            payment("e-01", "c-01", Status.PAID,
                "100.00", "2026-11-29T10:01:00Z"),
            payment("e-05", "c-03", Status.PENDING,
                "999.00", "2026-11-29T10:05:00Z"),
            payment("e-03", "c-02", Status.PAID,
                "40.00", "2026-11-29T10:03:00Z"),
            payment("e-07", "c-03", Status.PAID,
                "7.50", "2026-11-29T10:07:00Z"),
            payment("e-02", "c-01", Status.PAID,
                "20.50", "2026-11-29T10:02:00Z"),
            payment("e-06", "c-03", Status.PAID,
                "12.50", "2026-11-29T10:06:00Z")
        );

        // Do not lose provenance on validation or duplicate errors.
        Set<String> seenEventIds = new HashSet<>();
        for (Payment p : source) {
            validate(p);
            if (!seenEventIds.add(p.eventId())) {
                throw new IllegalArgumentException(
                    "DUPLICATE_EVENT_ID_IN_SNAPSHOT");
            }
        }

        Comparator<Payment> order = Comparator
            .comparing(Payment::customerId)
            .thenComparing(Payment::eventId);

        List<Payment> paid = source.stream()
            .filter(p -> p.status() == Status.PAID)
            .sorted(order)
            .toList();

        Map<String, String> eventIdsByCustomer = paid.stream()
            .collect(Collectors.groupingBy(
                Payment::customerId,
                TreeMap::new,
                Collectors.mapping(
                    Payment::eventId,
                    Collectors.joining(", ", "[", "]")
                )
            ));

        Map<String, Stats> totals = new TreeMap<>();
        for (Payment p : paid) {
            totals.merge(
                p.customerId(),
                new Stats(p.amountUsd(), 1),
                Stats::plus
            );
        }

        String report = totals.entrySet().stream()
            .map(entry -> entry.getKey()
                + "(sum=" + entry.getValue().sumUsd().toPlainString()
                + ",count=" + entry.getValue().count()
                + ",ids=" + eventIdsByCustomer.get(entry.getKey()) + ")")
            .collect(Collectors.joining(" | ", "REPORT{", "}"));

        String csv = Stream.concat(
                Stream.of(CSV_HEADER),
                paid.stream().map(JoiningReportExample::csvRow)
            )
            .collect(Collectors.joining("\r\n", "", "\r\n"));

        // Independent oracle matching the locked contract.
        Map<String, Stats> expectedStats = Map.of(
            "c-01", new Stats(new BigDecimal("120.50"), 2),
            "c-02", new Stats(new BigDecimal("45.00"), 2),
            "c-03", new Stats(new BigDecimal("20.00"), 2)
        );

        String expectedReport =
            "REPORT{"
            + "c-01(sum=120.50,count=2,ids=[e-01, e-02])"
            + " | c-02(sum=45.00,count=2,ids=[e-03, e-04])"
            + " | c-03(sum=20.00,count=2,ids=[e-06, e-07])"
            + "}";

        String expectedCsv = String.join("\r\n",
            CSV_HEADER,
            "e-01,c-01,100.00,2026-11-29T10:01:00Z",
            "e-02,c-01,20.50,2026-11-29T10:02:00Z",
            "e-03,c-02,40.00,2026-11-29T10:03:00Z",
            "e-04,c-02,5.00,2026-11-29T10:04:00Z",
            "e-06,c-03,12.50,2026-11-29T10:06:00Z",
            "e-07,c-03,7.50,2026-11-29T10:07:00Z"
        ) + "\r\n";

        BigDecimal overallAmount = totals.values().stream()
            .map(Stats::sumUsd)
            .reduce(new BigDecimal("0.00"), BigDecimal::add);
        long overallCount = totals.values().stream()
            .mapToLong(Stats::count)
            .sum();

        if (source.size() != 7 || paid.size() != 6
                || overallCount != 6
                || overallAmount.compareTo(
                    new BigDecimal("185.50")) != 0
                || !totals.equals(expectedStats)
                || !report.equals(expectedReport)
                || !csv.equals(expectedCsv)
                || !"\"a,b\"".equals(csvCell("a,b"))
                || !"\"a\"\"b\"".equals(csvCell("a\"b"))
                || !"\"a\nb\"".equals(csvCell("a\nb"))
                || !"[]".equals(Stream.<String>empty()
                    .collect(Collectors.joining(", ", "[", "]")))) {
            throw new AssertionError("REPORT_RECONCILIATION_FAILED");
        }

        System.out.println("Read=7 Paid=6 Filtered=1");
        System.out.println(report);
        System.out.println(
            "CSV header=4 columns, data rows=6, trailingCRLF=true");
        System.out.println("Total amount=185.50 count=6");
        System.out.println("Reconciled=true");
    }
}
```

### Expected Output

```text
Read=7 Paid=6 Filtered=1
REPORT{c-01(sum=120.50,count=2,ids=[e-01, e-02]) | c-02(sum=45.00,count=2,ids=[e-03, e-04]) | c-03(sum=20.00,count=2,ids=[e-06, e-07])}
CSV header=4 columns, data rows=6, trailingCRLF=true
Total amount=185.50 count=6
Reconciled=true
```

The program **verifies the exact expected CSV string** without printing the entire CSV, keeping terminal output concise and avoiding confusion between `CRLF` newlines and terminal line endings.

The example processes only a small immutable snapshot inside a single JVM. It does not write to disk, run transactions, checkpoint, perform Content QA, or prove CSV safety against formula injection in spreadsheet software.

## 10. Analyzing the Java Example: Why Each Choice Was Made

### Why Validate Before Filtering?

The program loops over `source` calling `validate` before constructing the `PAID` Stream. If a `PENDING` payment has `amountUsd=null` or an unknown timestamp, it still violates dataset schema even though it contributes no revenue. Putting `filter(status==PAID)` before validation could leave bad data undetected; do that only if the **business contract** allows ignoring `PENDING` payloads completely.

### Why Sort Before Joining?

The source is intentionally unordered. `sorted(comparing(customerId).thenComparing(eventId))` locks down publication order. `Collectors.joining` joins elements **in the order supplied by the stream**; it never sorts on its own. Removing `sorted` would make each customer's ID list depend on read order—producing different strings for the same payment set.

### Why Use TreeMap in Two Places?

- `groupingBy(Payment::customerId, TreeMap::new, ...)` orders ID string lists by sorted customer key.
- `Map<String,Stats> totals = new TreeMap<>()` orders summary rows by customer key for `entrySet().stream()`.

Using `HashMap` instead of `TreeMap` would not alter `SUM/COUNT`, yet **would make the report string order unguaranteed**.

### Why Join IDs Inside the Downstream Collector?

`Collectors.mapping(Payment::eventId, Collectors.joining(", ", "[", "]"))` groups payments by customer and formats the ID list in one collect pass. This **formats a group label**; it does not replace the `Stats` map or an `eventId` deduplication ledger.

### Why Does CSV Need Two Join Layers?

- `String.join(",", encodedFields...)` joins **columns within one row** after each field passes through `csvCell`.
- `Collectors.joining("\r\n", "", "\r\n")` joins **rows**, including header and trailing CRLF.

Using a comma across both levels would erase row/column boundaries and break parsing.

### Why Assert Exact Expected Report and CSV Strings?

Two code paths building strings under the same buggy helper can **share the same bug**. Hardcoded expected strings for a small snapshot catch changes in separators, ordering, field layout, decimal precision, or newlines. The program also reconciles `SUM/COUNT` via `BigDecimal`, since pretty strings alone do not guarantee right numbers.

## 11. Combining groupingBy, mapping, and joining

Given a validated and appropriately sorted `Stream<Payment>`, you can produce **per-customer event ID strings**:

```java
Map<String, String> idsByCustomer = paid.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        TreeMap::new,
        Collectors.mapping(
            Payment::eventId,
            Collectors.joining("; ", "{", "}")
        )
    ));
```

Example:

```text
c-01 → {e-01; e-02}
c-02 → {e-03; e-04}
c-03 → {e-06; e-07}
```

`groupingBy` picks the group, `mapping` converts `Payment` to `String eventId`, and `joining` builds each group's string. One group of multiple payments yields one string, which **does not mean it represents a single business event**.

### Filtering Before vs. After Grouping Differs

Two pipelines can produce different **group key sets**:

```java
// A: group only customers having PAID payments.
Map<String, String> paidOnly = source.stream()
    .filter(p -> p.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Payment::customerId,
        TreeMap::new,
        Collectors.mapping(Payment::eventId,
            Collectors.joining(", ", "[", "]"))
    ));

// B: create groups for all customers, even those with only PENDING.
Map<String, String> allCustomers = source.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        TreeMap::new,
        Collectors.filtering(
            p -> p.status() == Status.PAID,
            Collectors.mapping(Payment::eventId,
                Collectors.joining(", ", "[", "]"))
        )
    ));
```

In B, a customer with only `PENDING` still appears with `"[]"`; in A, that customer **has no key**. This is an important business distinction when dashboards differentiate "zero revenue" from "customer absent from report." `Collectors.filtering` was added in Java 9 and works in Java 17.

### When Nested Data Is a List: flatMapping + joining

If an `Order` holds multiple line IDs:

```java
// Illustrative snippet: Order has customerId() and lines(),
// Line has id(); types do not belong to Section 9's Payment demo.
Map<String, String> lineIds = orders.stream()
    .collect(Collectors.groupingBy(
        Order::customerId,
        TreeMap::new,
        Collectors.flatMapping(
            order -> order.lines().stream().map(Line::id),
            Collectors.joining(", ", "[", "]")
        )
    ));
```

`flatMapping` is a downstream collector (Java 9+) that flattens child lists inside each group. You must still enforce null checks, line identities, and ordering. An empty order adds no IDs, yet still keeps the customer group with `"[]"` if the outer grouping sees that customer.

## 12. CSV: Delimiters Cannot Replace Escaping

CSV uses commas as field delimiters, yet valid field values can contain **commas, double quotes, or newlines**.

Example:

```text
customerName = Nguyen, An
note         = He said "OK"
description  = Line 1\nLine 2
```

Joining directly:

```java
String row = String.join(",",
    customerName, note, description);
```

causes CSV parsers to split `Nguyen` and `An` into two columns, break on quotes, or split one record into two across the newline.

### Common CSV Quoting Rules

For basic RFC 4180 CSV syntax:

1. Fields containing commas, double quotes, CR, or LF must be **wrapped in double quotes**.
2. Double quotes inside a field must be **doubled**.
3. Fields without special characters may remain unquoted per contract.
4. Row delimiters are normally `CRLF`; confirm with the specific consumer.
5. Header names and column order must be defined explicitly.

The `csvCell` helper in Section 9 implements the necessary syntax rules for the example.

| Source Value | After `csvCell` |
|---|---|
| `abc` | `abc` |
| `a,b` | `"a,b"` |
| `a"b` | `"a""b"` |
| `a` + newline + `b` | `"a` + newline + `b"` |
| Empty `""` | Empty field, not literal `null` |

### Why `split(",")` Cannot Parse General CSV

```csv
event_id,customer_name,description
e-01,"Nguyen, An","He said ""OK"""
```

`String.split(",")` splits commas **inside** quoted fields. With embedded newlines inside quoted fields, `BufferedReader.readLine()` alone also fails to read one complete CSV record. To parse real files, use a vetted CSV parser and retain source locators/record ordinals.

### Quoting All Fields Is Also an Option

Some systems require **quoting every field**, even when no special characters appear. That is valid if consumers support it; pick a consistent rule and test it. `csvCell` in the example quotes only when necessary, keeping outputs shorter while remaining syntactically compliant.

### Never Mix CSV with Locale Decimal Commas

If `amount=1.234,50` is formatted under a locale using comma decimals, it violates an `amount_usd` schema specifying dot decimals `"."`. Quoting it still leaves consumers guessing whether it is money or locale-formatted text. For a USD decimal schema, `BigDecimal.toPlainString()` after scale-2 validation is far clearer.

## 13. Valid CSV Can Still Be Unsafe in Spreadsheet Software

**CSV quoting prevents syntax corruption; it does not prevent formula injection.** User-supplied text can begin with characters interpreted by Excel or spreadsheet tools as formulas, such as:

```text
=1+1
+SUM(1,2)
-1+2
@SUM(1,2)
```

Wrapping values in CSV double quotes **does not guarantee** spreadsheet software renders them as plain text upon import. Leading control characters or whitespace can also affect formula detection.

### Handling Based on Consumer

- For **machine-readable** exports where exact values must round-trip: use proper CSV quoting and explicit schemas without altering values with prefix characters; require consumers to avoid formula evaluation.
- For exports meant to be **opened by humans in spreadsheets**: apply a formula-neutralization policy tailored to target tools, tested against `=,+,-,@` and leading whitespace/tabs/control chars; consider generating XLSX with explicit **text** cell types.
- When data includes emails, tokens, customer names, or payment details: enforce access control, retention, escaping, and log redaction; not every field should be exported.

In particular, prefix-based neutralization alters round-tripped data values. Hence **there is no single universal escaping rule**: choose distinct policies for machine CSV, spreadsheet CSV, and canonical snapshots.

### CSV Injection Differs from SQL Injection

Never build SQL strings like:

```java
// UNSAFE: joining does not create query parameters.
String query = "SELECT * FROM payments WHERE id IN ("
    + ids.stream().collect(Collectors.joining("','", "'", "'"))
    + ")";
```

That builds SQL from untrusted text. Use **prepared statements/bound parameters** or database bulk/array parameters. `Collectors.joining` does not escape SQL, and CSV quoting never substitutes for prepared statements.

## 14. For JSON, XML, and URLs: Use Dedicated Serializers/Encoders

A common mistake is building JSON via:

```java
// AVOID: quotes, backslashes, and newlines go unescaped.
String json = ids.stream()
    .collect(Collectors.joining("\",\"", "[\"", "\"]"));
```

For `ids=["a","b"]`, output looks right: `["a","b"]`. Yet if an ID contains `"`, a backslash, or control characters, the JSON becomes invalid or misparsed.

**Solution:** use a standard JSON serializer for escaping, Unicode, schema, and numeric types. For XML, use an XML serializer; for URL query parameters, URL-encode each component; for shell commands, use process APIs accepting an **argument list** rather than concatenating command strings.

### Joining IDs for Logs Is Not a Serialization API

`Collectors.joining(", ")` works well for short log summaries **after redacting sensitive data**, yet is not an inter-service data format when IDs can contain delimiters. If logs must be parsed automatically, prefer structured logging (a JSON serializer) instead of inventing a comma-based parser.

### Delimiters Alone Create Ambiguity

Two lists:

```text
["a,b", "c"]
["a", "b,c"]
```

both produce `"a,b,c"` when joined with `joining(",")` without escaping or framing. When **individual elements must be recovered**, use a format with unambiguous boundaries (CSV/JSON/binary serializer) or a designed and tested length-prefix encoding.

## 15. Ordering: joining Does Not Sort for You

`Collectors.joining` concatenates in the Stream's encounter order:

- On ordered `ArrayList/List.stream()`, `joining` preserves that order.
- On `HashSet.stream()` or `HashMap.entrySet().stream()`, there is no guaranteed stable business order.

Example:

```java
List<String> fromList = List.of("e-03", "e-01", "e-02");

String asRead = fromList.stream()
    .collect(Collectors.joining(", "));
// "e-03, e-01, e-02"

String sorted = fromList.stream()
    .sorted()
    .collect(Collectors.joining(", "));
// "e-01, e-02, e-03"
```

When order is part of the contract, supply a stable comparator:

```java
Comparator<Payment> byBusinessKey =
    Comparator.comparing(Payment::customerId)
        .thenComparing(Payment::eventId);
```

**Never blindly sort when source order carries business meaning.** For instance, latest revisions, event sequences, or event chronology may require preserving source log order or sorting by `(eventTime,eventId)`. Sorting by `eventId` is deterministic yet does not represent chronology.

### Distinguish Three Kinds of Order

1. **Source order:** file ordinal, broker partition/offset, sequence.
2. **Business order:** `eventTime` + tie-breaker, payment revision, priority.
3. **Output order:** canonical ordering for reading, testing, or checksums.

These three may coincide on a tiny dataset, yet must never be assumed identical.

## 16. Unicode, Normalization, and Encoding of Joined Strings

Java `String` uses UTF-16 code units; accented characters (such as Vietnamese) or emojis can be encoded multiple ways in Unicode. Two visually identical strings **can have different code-point sequences** if they use different combining marks.

If business uniqueness or canonical labels require normalization, pin a rule such as `Normalizer.Form.NFC`:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
    rawValue, Normalizer.Form.NFC);
```

This is a **schema decision**, not something to apply blindly everywhere: technical IDs may require preserving exact original bytes, and digital signatures/checksums depend on exact byte representations. Never normalize away the original source value if needed for auditing.

### UTF-8 and Byte Length

`String.length()` counts UTF-16 code units, **not UTF-8 bytes**. When output is byte-bounded, measure encoded bytes:

```java
byte[] utf8 = report.getBytes(
    java.nio.charset.StandardCharsets.UTF_8);
int bytes = utf8.length;
```

Character counts or `String.length()` are not equivalent to byte counts. Slicing strings at arbitrary indices can also split surrogate pairs of a Unicode character; use code-point/grapheme-aware truncation when truncating display text.

### Charset and Newlines Are Part of Checksums

Two machines emitting identical fields can still differ in:
- UTF-8 with vs. without BOM.
- LF vs. CRLF.
- Unicode normalization form.
- Traversal order.
- Whitespace and decimal trailing zeros.

Consequently, file `SHA-256` hashes will differ. For deterministic artifacts, the format version must lock down **charset, newline, order, escaping, normalization, and schema**.

## 17. Formatting Money and Time: Avoiding "Readable Yet Wrong" Outputs

In our example, money uses `BigDecimal` at scale 2 with `toPlainString()`:

```java
new BigDecimal("120.50").toPlainString(); // "120.50"
```

This avoids scientific notation and locale dependence. Still, `toPlainString` alone does not verify `currency`: adding `100.00 USD` and `100.00 VND` into `200.00` remains a business bug. Validate currency and rounding before aggregating and formatting.

### Display Money Format vs. Machine-Readable Format

A Vietnamese UI might display `"120,50 USD"` for locale formatting, while a machine-readable CSV schema expects `"120.50"` with a dot decimal. Never share the same formatting helper between UI display and machine exports when contracts differ.

### Instant, OffsetDateTime, and Timezones

`Instant.toString()` emits ISO-8601 UTC timestamps, simplifying verification in the demo. When source data involves local business dates, specify:
- Business timezone (`Asia/Ho_Chi_Minh` or applicable zone).
- Conversion from `LocalDateTime` to zoned time and DST ambiguity handling.
- Day/week/window cutoff rules.
- ISO-8601 pattern and timestamp precision.

Never substitute `LocalDateTime.now()` for event time during retries or backfills; the same event would land in different days or windows depending on execution time.

### Delimiters Inside Timestamps

An ISO timestamp contains `:`, `-`, and possibly `+` in offsets. If building a custom format whose delimiter also appears in values, escape or switch to a proper serializer. CSV with comma delimiters does not syntactically require quoting standard ISO timestamps, though the schema must still be explicit.

## 18. Duplicates, Nulls, and Filtering Decisions Before Joining

`joining` performs neither `distinct` nor deduplication. If `e-01` appears twice in the source, the output writes `e-01, e-01` unless handled upstream.

```java
String allIds = Stream.of("e-01", "e-02", "e-01")
    .collect(Collectors.joining(", "));
// "e-01, e-02, e-01"

String distinctIds = Stream.of("e-01", "e-02", "e-01")
    .distinct()
    .collect(Collectors.joining(", "));
// "e-01, e-02" on an ordered Stream.
```

Still, `distinct()` relies on element `equals/hashCode`. On multi-field `Payment` records, deduplicating by `eventId` may require a Map/ledger checking conflicts and versions before mapping to IDs.

### Nulls and Missing Values

Suppose `customerId=null`. Writing `.map(Payment::customerId).collect(joining(...))` can emit literal `"null"` instead of catching a schema violation, misleading readers into treating `"null"` as a customer name. Classify upfront:

- Schema-violating null → reject/quarantine with source locator and rule version.
- Valid optional null → explicit sentinel or typed null per serializer/schema.
- Missing lookup → `Optional.empty()` or outcome code `REFERENCE_NOT_FOUND`, never an empty string by default.
- Valid filtering → track filtered record counts for reconciliation.

**Do not blindly use `Objects.toString(value, "")` on every field** when business rules distinguish "truly empty" from "missing."

### Duplicate Payment vs. Correction

Two events sharing `paymentId` with different revisions may be valid updates. If the report reflects current state, resolve CDC **retract/add** by revision and key before formatting. Nicely joined IDs do not prove aggregates handled corrections properly.

## 19. Performance and Memory: joining Builds a Single String in RAM

Given `N` formatted elements with total element length `L` (in internal character units), delimiter length `D`, prefix `P`, and suffix `S`, the output length is approximately:

\[
L_{\mathrm{out}}=L+\max(N-1,0)\times D+P+S.
\]

Using builder-based joining, cost scales with **output size**, not just element count. `Collectors.joining` constructs **a single result `String`**; if output reaches hundreds of MB or GB, buffering in RAM causes severe heap/GC pressure or `OutOfMemoryError`.

### Easy-to-Misjudge Scenario

One million payments, each CSV row averaging 150 bytes:

\[
1,000,000 \times 150 \approx 150\ \mathrm{MB}
\]

before counting headers, newlines, intermediate objects, builder buffers, UTF-8 encoding, and JVM overhead. To audit exact byte sizes, measure after encoding; 150 bytes is purely illustrative.

### Large Files: Stream Out Instead of Holding One Giant String

For large batches, stream the header and rows via `BufferedWriter`:

```java
// Java 17 pseudocode: path and rows are defined,
// data is validated and sorted or explicitly ordered.
try (var writer = java.nio.file.Files.newBufferedWriter(
        path, java.nio.charset.StandardCharsets.UTF_8)) {
    writer.write(CSV_HEADER);
    writer.write("\r\n");
    for (Payment p : rows) {
        writer.write(csvRow(p));
        writer.write("\r\n");
    }
}
```

This assumes `CSV_HEADER` and `csvRow` exist in the enclosing class, `rows` holds only exportable payments, and the caller handles `IOException`. It avoids building **one String holding the entire file**, yet **does not by itself** guarantee file completeness, atomic visibility, or fsync durability across filesystems.

In production:
1. Write to a **staging path** scoped by job/report version.
2. Flush/close and verify byte counts, checksums, and row counts.
3. Once all partials finish and reconcile PASS, publish via a **versioned manifest/pointer** per storage protocol.
4. Never allow readers to consume incomplete staging files.
5. On worker crash, clean up or retry staging by attempt ID; never unconditionally append to an already-published file.

### Never Use joining on an Unbounded Stream

`Stream.generate(...)` or an unending source makes `collect(joining(...))` wait forever or exhaust memory. Join only when output is **finite/bounded**, such as one page, one completed window, one micro-batch, or one snapshot.

## 20. Parallel Streams, Encounter Order, and StringJoiner Merging

`Collectors.joining` does not require sharing a single mutable `StringBuilder`. On a parallel stream, the Collector accumulates partials in independent containers and **merges** them per protocol. This differs fundamentally from multiple threads appending unsynchronized to a shared builder.

### On Ordered Sources, Result Order Remains Part of the Contract

```java
List<String> ids = List.of("e-03", "e-01", "e-02");

String parallelResult = ids.parallelStream()
    .collect(Collectors.joining(", "));
// Encounter order: "e-03, e-01, e-02".
```

Do not infer that `map` callbacks or side effects execute in `e-03, e-01, e-02` order in a parallel pipeline. Encounter order of the final string does not guarantee task **execution** order.

### On Unordered Sources, There Is No Order to Preserve

```java
String result = Set.of("e-03", "e-01", "e-02")
    .parallelStream()
    .collect(Collectors.joining(", "));
```

Never assert a fixed order here. For canonical output, convert data to a sequence with an explicit sort comparator before joining.

### StringJoiner.merge and Prefix/Suffix Handling

`StringJoiner` supports `merge`, combining another joiner's contents **without duplicating its prefix/suffix**. Example:

```java
StringJoiner left = new StringJoiner(", ", "[", "]");
left.add("a");

StringJoiner right = new StringJoiner(", ", "[", "]");
right.add("b").add("c");

left.merge(right);
System.out.println(left); // [a, b, c]
```

This illustrates **merging two ordered output fragments**. In distributed processing, joining A then B forms the right global string only if the coordinator knows **A precedes B** with no gaps or overlaps. `merge` syntax does not guarantee partition correctness.

### Do Not Parallelize Just to Join a Handful of IDs

Parallelism adds splitting, scheduling, merging, and memory overhead. For dozens of IDs and simple formatting, sequential pipelines are easier to reason about and plenty fast. Meaningful benchmarks must measure realistic JDKs, data sizes, string lengths, heap/GC, and parallelism rather than claiming `parallelStream` is always faster.

## 21. Batch Publication: Formatted Strings Are Versioned Artifacts

In batch jobs, the same source may be reprocessed after rule, schema, or reference updates. Two files looking identical in layout need not carry the same business meaning.

```mermaid
flowchart LR
    S[(Source snapshot)] --> V["Parse + validate + filter"]
    V --> O["Sort/aggregate per rule version"]
    O --> F["Format row/cell + escape"]
    F --> P["Write staging parts"]
    P --> R["Reconcile COUNT/SUM + checksum"]
    R --> M["Immutable report manifest"]
    M --> PUB["Publish CURRENT version"]
```

A manifest can record:

```text
reportVersion
sourceSnapshotId / sourceObjectVersions
schemaVersion / ruleVersion / configDigest
referenceSnapshotId (if enriched)
sortKey/locale/timezone/newline/charset/escapingPolicyVersion
recordsRead/valid/rejected/filtered
recordsPaid / outputRows
groupCounts / totalAmount
fileNames / fileChecksums / fileBytes
publicationStatus / publishedAt
```

### Never Mix Partial Reports Across Different Versions

If Worker A uses rule `3.1` and Worker B uses `3.2`, concatenating parts via `joining` yields syntactically valid output with mixed semantics. The coordinator must verify all partials share compatible versions or follow an explicit migration contract.

### Pre-Publication Reconciliation

For Section 8's source:

\[
\mathrm{recordsRead}=7,\quad
\mathrm{recordsPaid}=6,\quad
\mathrm{recordsFiltered}=1.
\]

\[
\sum_{\mathrm{customers}}\mathrm{groupCount}=6.
\]

\[
\sum_{\mathrm{customers}}\mathrm{groupAmount}
=120.50+45.00+20.00=185.50.
\]

The CSV must contain `6` data rows plus `1` header row. Counting raw newlines is **unsafe** when CSV fields contain quoted newlines; count **CSV records** using the parser/writer protocol rather than raw CRLF bytes in the file.

### Identical Strings Do Not Prove One-Time Effects

If a chunk retries and generates two files with identical content, concatenating both doubles revenue. Track `chunkId` and `attemptId`, select one winning attempt, and maintain a complete manifest; never treat `equals` or identical hashes as "same chunk" when two distinct chunks happen to have identical content.

## 22. Streaming: joining Belongs Inside Bounded Windows or Micro-Batches

A streaming pipeline can use Java Streams to format **one small completed group**, yet `Collectors.joining` provides no watermarks, checkpoints, retention, or sink commits.

For instance, each five-minute window needs a string list of PAID events for a customer:

```text
Window [10:00,10:05), customer=c-01:
  events e-01, e-02
  display = "[e-01, e-02]"
```

If a late event updates the window to `[e-01, e-02, e-08]`, the system must decide:
- Emit only the **final** result after allowed lateness?
- Emit **multiple versions** of the window using upserts?
- For changelogs, is each emission an **absolute snapshot** or a **delta**?
- If the source replays `e-02`, does an idempotency key stop `e-02` from being appended again?
- If window state expires past TTL, could old events still replay within the replay horizon?

### The Joined String Is Not the Effect Key

```text
key = (customerId, windowStart, reportVersion)
value = "[e-01, e-02, e-08]"
```

Writing `value` by key/version can be an **absolute upsert**. If the sink blindly `append`s text on every retry, the list becomes `[e-01, e-02][e-01, e-02]` or contains duplicate IDs. Lock down the sink effect protocol.

### Checkpointing Differs from Calling collect

Completing a Java Stream terminal op does not mean the broker ACKed or the sink committed. If a worker crashes after sink commit but before ACK, the source replays. The collector rebuilds the same `String` in RAM, yet avoiding sink duplication requires idempotent writes/transactions keyed by business identity.

### Window/Event Time Differs from Execution Time

An event with `eventTime=10:04` finishing enrichment at `10:08` still belongs to the `[10:00,10:05)` 5-minute event-time tumbling window. Never place it into `10:05–10:10` merely because formatting ran at `Instant.now() == 10:08`.

## 23. Distributed Processing: Joining Partials in Global Order

When data is partitioned across workers, assembling an ordered result requires **global order** or explicitly acknowledging order does not matter.

Suppose output must be sorted by `eventId`:

```text
Worker A: e-01, e-04
Worker B: e-02, e-03

Join "A then B" → e-01,e-04,e-02,e-03 (WRONG sort order).
Global sort     → e-01,e-02,e-03,e-04 (RIGHT).
```

**Never** run `Collectors.joining(",")` per partition and concatenate strings in worker-completion order. Completion order is not key order.

### Three Basic Strategies

1. **Global sort + single writer** for small/medium outputs demanding strict canonical order.
2. **Range partitioning by key + local sort**, concatenating partitions in range-metadata order after verifying zero overlaps/gaps.
3. **Partitioned output files + manifest** keeping multiple files ordered by key/range so readers consume consistently without materializing one huge String.

Choose based on volume, latency, and consumer capabilities. For large outputs, chunked manifests with checksums are far safer than collecting one giant string.

### Same Event Across Two Partitions

If an `eventId` appears on two partitions due to rerouting or replay, both ID strings can include `e-01`. `joining` does not deduplicate. Even running `distinct()` **per partition** fails to stop cross-partition duplicates. You need global business-key deduplication or sink idempotency.

### Ordering by Business Revision

With CDC, a payment has revisions 1, 2, and 3. For a change-history report, the string may follow revision order; for current state, select the final valid revision and apply retract/add. Never infer newest revision from task completion order.

## 24. Security, Observability, and Log Length Limits

A joined ID summary can aid logging:

```java
String sampleIds = source.stream()
    .map(Payment::eventId)
    .sorted()
    .limit(10)
    .collect(Collectors.joining(", ", "ids=[", "]"));
```

Watch out for these issues:

- **PII/secrets:** never join emails, phone numbers, access tokens, payment cards, or raw HTTP bodies into general logs. Log only permitted, authorized IDs.
- **Length:** `joining` can build megabyte-sized log lines that choke pipelines and bloat storage. Cap item counts, byte sizes, and emission rates.
- **Delimiters in data:** if user-controlled IDs can contain newlines or quotes, escape via structured logging so an ID cannot forge extra log lines.
- **Order:** `sorted().limit(10)` means "10 smallest IDs per comparator," not "10 most recent payments." Sort appropriately for intent.
- **Truncation:** when displaying 10 out of 10,000 records, explicitly log `sampled=10,total=10000,truncated=true` instead of pretending the list is complete.
- **Metric labels:** never attach joined ID strings as time-series metric labels; cardinality will explode. Metrics should use low-cardinality labels like stage, error code, version, and status.

### Display Logs Do Not Replace Audit Trails

A log string `"e-01, e-02, e-03"` helps debugging yet cannot replace provenance containing `sourceVersion`, `partition/offset`, `ruleVersion`, `jobId`, and traceable error records. For exact reproducibility, store structured metadata and immutable source records.

## 25. Failures and Recovery Boundaries

String output can fail or corrupt when:
- Parse/validation fails prior to joining.
- A mapper throws while formatting money or timestamps.
- A source Iterator or File Stream hits an I/O error mid-traversal.
- Ordering is non-deterministic or reference data mutates mid-run.
- A worker crashes midway through writing a file.
- A sink commits a file, yet the response times out so the client does not know commit status.
- Another attempt already published the same `reportVersion`.

### Choosing the Response by Failure Kind

| Situation | Handling |
|---|---|
| Unparseable amount | Error record + quarantine/fail per quality policy |
| Blank `customerId` | Reject; never emit literal `"null"` as a customer |
| Field contains comma/quote | Escape per format; **do not** treat as bad data |
| CSV contains valid newline | Quote properly; parser must support multi-line physical records |
| JSON contains quote/backslash | Use a standard JSON serializer |
| Lookup API timeout | Retry with budget/backoff; never silently emit empty strings |
| OutOfMemory on giant `joining` | Switch to streaming writer/chunks/bounded state, investigate size |
| Partially written staging file | Mark attempt failed, do not publish |
| Lost sink commit response | Poll status or retry with same idempotency key |
| Formatting rule version changes | Emit new `reportVersion`, keep history for reconciliation |
| Duplicate input event | Apply business-ID dedup/conflict policy before calculations |

### Never Catch Exceptions and Return an Empty String

```java
// WRONG for reports requiring completeness:
try {
    return rows.stream().map(this::format).collect(
        Collectors.joining(","));
} catch (Exception ignored) {
    return "";
}
```

This pseudocode assumes `rows` and `format` are declared in the enclosing class. If a bad payment aborts the Stream, returning `""` misleads downstream into seeing "zero payments," hiding data-quality failures. Classify errors and emit explicit `FAILED/PARTIAL` statuses instead of conflating empty data with processing failures.

## 26. Test Matrix for Collectors.joining and Formatting

| Case | Input / Condition | Expected Result |
|---|---|---|
| Empty without wrapper | `Stream.empty()` | `joining()` and `joining(",")` return `""` |
| Empty with wrapper | `joining(", ","[","]")` | `"[]"` |
| Single element | `["a"]` | `"[a]"`, no extra delimiter |
| Two elements | `["a","b"]` | `"[a,b]"` with delimiter `","` |
| Complex prefix/suffix | `(" | ","BEGIN:"," END")` | Wraps the whole string only once |
| `String.join` equivalence | `["e-01","e-02"]` | Matches `joining(delimiter)` on identical input |
| `StringJoiner.setEmptyValue` | No adds then one add | Empty sentinel used only when empty |
| Null element | Stream contains `null` | Apply null policy first; never treat literal `"null"` as an ID |
| Delimiter character in value | `"a,b"` | CSV must quote it rather than splitting falsely |
| Double quote | `a"b` | CSV emits `"a""b"` |
| CR/LF inside field | Multiline value | CSV quotes properly; parser reads one record |
| Fixed header | 4-column order | Exact `event_id,customer_id,amount_usd,event_time` |
| Trailing newline | CSV with `"\r\n"` suffix | Exactly one trailing CRLF |
| Locale | Different JVM locales | Machine exports still use dot decimal and UTC |
| Unicode NFC/NFD | Two encodings of same letter | Explicit normalization policy, checksum over canonical bytes |
| Unordered `HashMap` | Multiple keys | Never assert random order |
| Ordered `TreeMap` | Customers `c-01,c-02,c-03` | Output sorted ascending per comparator |
| Reversed input order | Same payment snapshot | Canonical sort yields identical report string |
| Duplicate `e-01` | Same `eventId` delivered twice | `joining` does not dedup; handled upstream |
| Same `eventId`, differing payload | Conflict | Fail/check revision, never pick arbitrarily |
| `PENDING` | Large amount `999.00` | Excluded from `SUM/COUNT` PAID |
| Java demo | 7 inputs, 6 PAID | Total `185.50`, per-key `120.50/45/20` |
| CSV formula-like value | `=1+1` | Consumer-specific policy; quoting alone is insufficient |
| JSON special characters | Backslash/quote | Use serializer, never manual literal joining |
| SQL values | ID containing quote | Prepared statement, never SQL string joining |
| I/O-backed Stream | File error mid-terminal | Incomplete staging never published |
| Large full output | Millions of rows | Memory bounded or streaming writer used |
| Parallel ordered source | List with encounter order | Final result preserves order without assuming callback order |
| Distributed ranges | Locally sorted yet overlapping | Block publication on bad coverage/ranges |
| Crash after sink commit before ACK | Source replay | Idempotent effect; never duplicates files/reports |
| Missing chunks | One worker failed | Do not move `CURRENT` to incomplete version |
| Truncated log | Only 10/10000 IDs | Includes `truncated` flag and total count |
| Late event-time window | Window already published | Versioned correction or late-event policy |

### Three Testing Layers

**Unit tests:** verify exact delimiter/prefix/suffix characters, empty, null, escaping, encoding, CRLF, ordering, money formatting, and timestamps.

**Property/metamorphic tests:** generate arbitrary strings containing commas/quotes/CRLF, encode as CSV cells, re-parse with a compliant parser to prove round-tripping; reorder inputs prior to sorting and confirm identical canonical output when IDs are unique.

**Integration tests:** write staging, inject crashes/failures/retries, verify checksums/manifests/source coverage, publish only complete versions, and reconcile per-group `SUM/COUNT` against a ledger/source oracle.

## 27. Workflow for Choosing Formatting and Joining

1. **Identify the consumer:** human, CSV parser, dashboard, JSON API, or report file.
2. **Lock down field schema:** column names and order, types, null/empty rules, version.
3. **Define data scope:** an ID list, one record, one group, a batch, or a time window.
4. **Validate source:** parse, normalize, verify uniqueness/versions, and apply quality rules before formatting.
5. **Choose ordering:** source order, `eventTime` order, or canonical key order.
6. **Format every field:** `BigDecimal`, UTC timestamp, enum, and Unicode per contract.
7. **Escape for target format:** CSV/JSON/XML/URL/SQL all differ; SQL uses bound parameters.
8. **Join at the right layer:** `joining(delimiter)` for a flat list, `joining(delimiter,prefix,suffix)` for wrappers; per-group via `mapping(...,joining)`.
9. **Handle emptiness transparently:** empty output does not prove all input was read.
10. **Bound memory:** limit output size; use streaming writers/chunks when large.
11. **Reconcile:** PAID count, group count, `SUM`, output row count, checksum, and source coverage.
12. **Publish safely:** staging/manifest/checkpoint/idempotent commit; never duplicate appends on retry.
13. **Protect data:** omit PII/secrets from logs, guard spreadsheets against CSV formula injection, cap lengths.
14. **Test realistically:** Unicode, CRLF, quotes, nulls, ordering, retries, partial writes, parallelism, and distributed skew.

### Checklist Before Calling `collect(joining)`

| Question | Required Clear Answer |
|---|---|
| Is the dataset bounded? | Batch/window boundary or output limit defined |
| Is the ordering deterministic? | Comparator or guaranteed encounter order |
| Are values schema-formatted text? | Explicit formatter, no arbitrary `toString()` reliance |
| Can delimiters appear in values? | Proper escaping/serializer in place |
| Are nulls valid? | Explicit reject/sentinel policy |
| Are prefix/suffix right when empty? | Tested with `Stream.empty()` |
| Could CSV hold formulas or sensitive data? | Spreadsheet import and security policies defined |
| Should duplicates be preserved? | Business identity/revision policy defined |
| Must huge output live in RAM? | If not, use a streaming writer/chunks |
| Can crashes cause retries? | Idempotent sink or versioned report/manifest |
| Is there completeness proof? | Source coverage, `SUM/COUNT`, and checksums |

## 28. Practice Exercises

**Exercise 1 — Three overloads.** Given `List.of("a", "b", "c")`, write `joining()`, `joining(" | ")`, and `joining(" | ", "(", ")")`, predicting each exact string. Repeat for an empty list and a single-element list. Explain why no delimiter appears when there is only one element.

**Exercise 2 — Prefix/suffix with newlines.** With `Stream.empty()`, test `joining("\n", "BEGIN\n", "\nEND")`. Count newline characters and explain why an empty result still includes the wrapper. Design a policy emitting `NO_DATA` for legitimate empty data while failing when reading the source failed.

**Exercise 3 — Formatting data types before joining.** Given `List<BigDecimal>` holding `100.00`, `20.50`, and `0.00`, write a formatter enforcing scale 2 and `toPlainString()`, join with `"; "`, then compare `String.format` across two locales. Which format is machine-stable and why?

**Exercise 4 — `groupingBy` with downstream `joining`.** Run `JoiningReportExample` and add customer `c-04` having only a `PENDING` event. Compare upstream `filter(PAID) → groupingBy(mapping(joining))` against `groupingBy(filtering(PAID,mapping(joining)))`. Which includes `c-04` with `"[]"` and which omits `c-04`?

**Exercise 5 — Changing source order.** Reverse the order of the seven Payments in Section 9 without changing their values. Explain why `REPORT{...}` stays identical thanks to the comparator, yet removing `sorted` lets each customer's ID list change. Compare full strings and per-key `SUM/COUNT`, not just total amount.

**Exercise 6 — CSV escaping.** Build a table with three fields `"Nguyen, An"`, `"He said \"OK\""`, and a description containing a newline. Run `csvCell` then `String.join(",", ...)`. Write the exact output and verify with a compliant CSV parser that round-trips the original values. Why is `split(",")` insufficient?

**Exercise 7 — Formula injection.** A field has value `"=1+1"`. Basic CSV quoting makes it syntactically valid CSV; why is it still unsafe in Excel/Sheets? Propose separate policies for "machine CSV" vs. "spreadsheet-facing CSV," noting the risk of altering data when adding neutralization prefixes.

**Exercise 8 — JSON/SQL are not `joining`.** Suppose IDs contain quotes, backslashes, and commas. Show how building a JSON array with `joining("\",\"", "[\"", "\"]")` or a `WHERE IN (...)` clause via string joining breaks. Choose an appropriate serializer and prepared statement instead.

**Exercise 9 — Nulls and source quality.** Add a Payment with `customerId=null`. Contrast failing validation against `Objects.toString(null, "")` before joining. Why does producing an empty customer name erase schema-error evidence? List the error code and source locator to record in quarantine.

**Exercise 10 — Duplicates and corrections.** A source emits `e-01` twice with identical payloads; another dataset has `eventId=e-01` with amount changing from `100.00` to `900.00`. Compare `distinct` on full records, `Map<eventId,Payment>` with conflict detection, and an idempotent ledger; analyze which detects the conflict and why `joining` itself never deduplicates.

**Exercise 11 — Large batch.** A report has 2 million CSV rows. Compare `collect(joining("\r\n"))` building one huge String against streaming lines via `BufferedWriter` to staging. Design checksums, row counts, manifests, publication gates, and recovery if a worker dies after 1.5 million rows.

**Exercise 12 — Distributed partial concatenation.** Worker A outputs `e-01,e-04` and Worker B outputs `e-02,e-03`, both locally sorted. Why does `A+","+B` fail global sorting? Design range partitioning or key-based merging; verify coverage/gaps/overlaps and duplicates across attempt retries.

**Exercise 13 — Streaming window.** An event-time tumbling window emitted `[e-01, e-02]`; a late event `e-08` arrives within allowed lateness. Design absolute output version 2 `[e-01, e-02, e-08]` and an idempotent sink keyed by `(customerId,windowStart,reportVersion)`. Contrast replacing the full string vs. appending text deltas on replay.

**Exercise 14 — End-to-end verification.** Extend the Java 17 demo into the pipeline:
`read → validate → dedup → filter → groupBy → format → CSV writer → publish`. Define source snapshot/version, `ruleVersion`, CSV schema, comparator, escaping, null policy, `SUM/COUNT` metrics, checksums, and behavior when failures hit before writing, mid-staging write, and after sink commit before ACK. Build a test matrix ensuring half-written reports are never published.

### Key Takeaways

**`Collectors.joining` joins `CharSequence` values with an explicit delimiter, prefix, and suffix; it does not format domain types, escape CSV/JSON, sort, deduplicate, or commit output safely.** Before joining, lock down source scope, keys, order, monetary/timestamp formatting, nulls, and business identity; for CSV exports, encode every field before joining columns and rows. In **`DATA_PROCESSING`**, a well-formatted string is merely a **representation** of processed data: correctness still rests on coverage, per-key `SUM/COUNT`, versions/manifests, memory limits, and replay/ACK/publish protocols so batch, streaming, and distributed pipelines never lose or double-apply effects.
