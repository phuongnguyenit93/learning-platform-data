# Type Conversion with Explicit Format Rules

> **Chapter:** Data Normalization  
> **Module:** `DATA_PROCESSING` — Designing pipelines for normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; understanding batch, streaming, distributed processing, state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **data type**, **format**, and **business semantics** of a value.
2. Build a type conversion contract before writing `parse`: input format, locale, timezone, precision, valid range, missing-data policy, and error handling.
3. Convert strings to integers, decimals, dates/times, booleans, and enums in Java using explicit rules.
4. Avoid silent errors when encountering thousands separators, decimal separators, invalid years, timestamps without timezones, or unsupported boolean spellings.
5. Design a normalization stage with strongly typed outputs and an error-handling path; verify it with valid, boundary, and malformed test cases.
6. Connect the normalization step to `filter`, `map`, `groupingBy`, joins, aggregations, and batch/streaming/distributed execution.

## 2. Why Must Format Be Declared During Type Conversion?

Data imported from CSV, APIs, forms, or message brokers often arrives as strings. A value such as `"1.234"` can carry multiple meanings:

- In one convention, the dot separates the **fractional part**: one point two three four.
- In another convention, the dot separates **thousands**: one thousand two hundred thirty-four.
- If the field is actually a product code, `"1.234"` may be a **text identifier** that must never be converted to a number.

A date `"01/02/2026"` could likewise be February 1 or January 2. Even when parsing succeeds, picking the wrong rule silently corrupts data.

**Explicit type conversion** is the process of decoding an input representation under a defined contract, validating its semantics, and producing a value of the appropriate type. It differs from calling `Integer.parseInt`, `Double.parseDouble`, or `LocalDate.parse` by guesswork.

```mermaid
flowchart LR
    S[(CSV / API / events)] --> D["Decode: string + source metadata"]
    D --> C{"Format contract"}
    C -->|Pass| P["Parse to target type"]
    P --> V{"Range / business check"}
    V -->|Pass| T["Typed normalized record"]
    T --> F["Filter, join, group, aggregate"]
    V -->|Fail| E[(Quarantine + error code)]
    C -->|Fail| E
    P -->|Unparseable| E
```

For example, an input column `amountText` can become `BigDecimal amount`, and date string `28/11/2026` becomes `LocalDate businessDate`. Subsequent stages operate only on verified data types.

## 3. Separating Three Layers: Type, Format, and Semantics

| Layer | Question | Example |
|---|---|---|
| **Type** | Which data structure is used in code? | `BigDecimal`, `LocalDate`, `Instant`, `boolean`, `enum` |
| **Format** | How is the string written and read? | `1.234,50` under separator convention; `28/11/2026` under `dd/MM/uuuu` |
| **Semantics** | What does the value mean in the business domain? | EUR amount, reporting date in Vietnam, payment status |

Accordingly, a minimal **type conversion contract** should answer:

| Component | What must be specified | Illustrative example |
|---|---|---|
| Field and source | Which field, from which schema version | `payment.amountText`, schema v1 |
| Target type | Java type and storage type | `BigDecimal`, `DECIMAL(18,2)` |
| Source format | Character pattern; decimal/thousands separators | `1.234,50` or `1234,50` |
| Locale | When format depends on language/region | `vi-VN` convention |
| Timezone | When converting between local time and an absolute instant | `Asia/Ho_Chi_Minh` or offset in string |
| Pre-parse cleaning | Whether to `trim`, uppercase, or replace characters | Reject leading/trailing whitespace in this example |
| Constraints | Range, precision, scale, allowed enum values | Non-negative; max 18 digits, 2 decimal places |
| Missing values | How `null`, empty string, or `-` are handled | Required field missing → error `REQUIRED` |
| On failure | Fail job, quarantine record, or use default? | Quarantine with error code |
| Verification | Boundary cases, counterexamples, output format | `1.234,50` → `1234.50` |

The contract should be treated as part of the **schema between stages**. When a source changes how it formats numbers or dates, never silently relax the parser to be "more flexible" if doing so gives the same string two interpretations.

## 4. Integers: Validate Before Converting

Java provides `Integer.parseInt` and `Long.parseLong`, which only convert a numeric string in a chosen radix into a bounded integer type:

```java
int quantity = Integer.parseInt("125");
long orderCount = Long.parseLong("9000000000");

// Not accepted without dedicated handling rules:
// Integer.parseInt("1.000");    // NumberFormatException
// Integer.parseInt("125.0");    // NumberFormatException
// Integer.parseInt("12 items"); // NumberFormatException
```

Explicitly decide:

- Are `+`/`-` signs allowed? Item quantities are usually non-negative, whereas inventory adjustments may be negative.
- Is `00125` allowed? If it is an **identifier**, keep it as a `String` so leading zeros are not lost.
- Are thousands separators accepted? `1.000` in one locale differs from `1,000` in another.
- Can values overflow `int` or `long`? `Integer.parseInt("2147483648")` throws `NumberFormatException`.
- `null` and blank strings must be classified separately rather than producing anonymous parse failures.

Simple contract example: a required `quantity` field containing **ASCII digits only, no signs, no whitespace, no leading zeros except `0` itself**, within `[0, 1_000_000]`:

```java
static int parseQuantity(String raw) {
    if (raw == null || !raw.matches("(?:0|[1-9][0-9]*)")) {
        throw new IllegalArgumentException("QUANTITY_FORMAT");
    }
    try {
        int quantity = Integer.parseInt(raw);
        if (quantity > 1_000_000) {
            throw new IllegalArgumentException("QUANTITY_RANGE");
        }
        return quantity;
    } catch (NumberFormatException e) {
        throw new IllegalArgumentException("QUANTITY_RANGE", e);
    }
}
```

Value bounds and syntax are two distinct checks. `"1000001"` is syntactically valid yet out of range; `"1.000"` violates format under this contract.

## 5. Decimals: Use `BigDecimal` with Explicit Conventions

Rates, monetary amounts, and values requiring exact decimal arithmetic suit `BigDecimal` better than `double`. Binary floating-point representation cannot exactly represent every decimal fraction such as `0.1`, which is dangerous when repeatedly summing and reconciling monetary values.

```java
// Prefer constructing BigDecimal from a normalized decimal string.
BigDecimal amount = new BigDecimal("1234.50");

// Do not guess strings with separators:
// new BigDecimal("1.234,50") -> NumberFormatException

// Avoid constructing directly from double:
// new BigDecimal(0.1) carries binary representation error.
```

Suppose the source writes numbers using the common Vietnamese convention: **dot for thousands grouping, comma for decimal separator, at most two decimal places, and non-negative**. For illustration, let us enforce a stricter rule: if a fractional part is present, it must have **exactly two digits**. Thus `1.234,50` and `1234,50` are valid; `1,2` is invalid.

Under this illustrative contract:

| Source string | Result | Explanation |
|---|---|---|
| `"1.234,50"` | `BigDecimal("1234.50")` | Valid thousands grouping and fractional part |
| `"1234,50"` | `BigDecimal("1234.50")` | Omitting grouping separators is permitted |
| `"0,00"` | `BigDecimal("0.00")` | Valid zero value |
| `"2000"` | `BigDecimal("2000.00")` | Omitting fractional part is permitted |
| `"1,234.50"` | **Rejected** | Reversed separator convention |
| `"1.23,45"` | **Rejected** | Wrong thousands group size |
| `"001,00"` | **Rejected** | Leading zero not permitted |
| `"1,2"` | **Rejected** | Missing one fractional digit |
| `"-1,00"` | **Rejected** | Contract disallows negative numbers |
| `" 123,00"` | **Rejected** | Whitespace not part of format |

Implementation can use a **full-string** regex check to verify shape before replacing separators:

```java
private static final Pattern VI_DECIMAL =
    Pattern.compile(
        "(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:\\.[0-9]{3})+)(?:,[0-9]{2})?"
    );

static BigDecimal parseAmount(String raw) {
    if (raw == null || raw.length() > 32
            || !VI_DECIMAL.matcher(raw).matches()) {
        throw new IllegalArgumentException("INVALID_AMOUNT_FORMAT");
    }

    // Format is validated; now strip grouping dots and switch decimal separator.
    String canonical = raw.replace(".", "").replace(',', '.');
    BigDecimal amount = new BigDecimal(canonical)
        .setScale(2, RoundingMode.UNNECESSARY);

    // Example target DECIMAL(18,2): total significant digits <= 18.
    if (amount.precision() > 18) {
        throw new IllegalArgumentException("AMOUNT_PRECISION");
    }
    return amount;
}
```

The snippet above requires `import java.math.BigDecimal;`, `import java.math.RoundingMode;`, and `import java.util.regex.Pattern;`. The 32-character limit and `DECIMAL(18,2)` are **example rules**, not defaults for every project.

**Why not just call `replace(",", ".")`?** For `"1.234,50"`, replacing only the comma produces `"1.234.50"`, which fails to parse. Arbitrarily deleting all `,` or `.` characters can turn `"1,234.50"` into `123450` without raising an error. Always **validate the string in its original format first, then convert to canonical form**.

**Why not always round?** `setScale(2, RoundingMode.HALF_UP)` is a business decision that can alter values. When input requires exactly two digits, using `UNNECESSARY` exposes unexpected rounding needs; apply rounding only when permitted by the contract with an explicitly stated mode.

Classes such as `NumberFormat`/`DecimalFormat` support locales, but in tightly controlled pipelines you must ensure the parser **consumed the entire string**, enforce bounds, configure `parseBigDecimal` if needed, and avoid sharing stateful `DecimalFormat` instances across threads. Locale is part of the contract, not a license for the parser to guess multiple formats.

## 6. Dates, Times, and Timezones: Two Separate Decisions

**Calendar date (`LocalDate`)** and **absolute instant (`Instant`)** are two distinct types. The date `28/11/2026` itself carries no time of day or timezone; the string `2026-11-28T09:15:00+07:00` includes an offset, so it uniquely determines an `Instant`.

### Parsing Dates with Explicit Patterns and Calendar Checks

For a source using `dd/MM/uuuu`, configure an immutable formatter with `ResolverStyle.STRICT`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.ResolverStyle;
import java.util.Locale;

private static final DateTimeFormatter VI_DATE =
    DateTimeFormatter.ofPattern(
        "dd/MM/uuuu", Locale.forLanguageTag("vi-VN")
    ).withResolverStyle(ResolverStyle.STRICT);

LocalDate date = LocalDate.parse("28/11/2026", VI_DATE);
// 29/02/2024 is valid because it is a leap year.
// 29/02/2025 will throw DateTimeParseException.
```

In `DateTimeFormatter`, `uuuu` is the *proleptic year*. It pairs naturally with `ResolverStyle.STRICT` when parsing dates without an era field. The string `"02/03/2026"` will always mean March 2 under the `dd/MM/uuuu` contract, never `MM/dd`.

### Converting Timestamps with Offsets to `Instant`

```java
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;

Instant eventTime = OffsetDateTime.parse(
    "2026-11-28T09:15:00+07:00",
    DateTimeFormatter.ISO_OFFSET_DATE_TIME
).toInstant();

System.out.println(eventTime);
// 2026-11-28T02:15:00Z
```

If a string is only `2026-11-28T09:15:00`, do not assume UTC. The contract must specify a `ZoneId`, such as `Asia/Ho_Chi_Minh`, along with a policy for overlapping or non-existent times in timezones with DST.

```java
import java.time.LocalDateTime;
import java.time.ZoneId;

LocalDateTime local = LocalDateTime.parse("2026-11-28T09:15:00");
Instant instant = local.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
).toInstant();
```

`atZone` applies Java's default resolution rules for gaps and overlaps. If the pipeline must **reject** DST-ambiguous times, inspect `ZoneRules.getValidOffsets(local)` and explicitly handle cases where the offset count is not 1.

Finally, if the source is an epoch value `1700000000`, declare whether it is **seconds** or **milliseconds**:

```java
Instant seconds = Instant.ofEpochSecond(1_700_000_000L);
Instant millis  = Instant.ofEpochMilli(1_700_000_000L);
// These are two vastly different instants.
```

When aggregating by day, choose the **business** `ZoneId`: a single `Instant` can fall on two different calendar days when switching from UTC to `Asia/Ho_Chi_Minh`. Using the wrong timezone skews `groupingBy(day)` results even when parsing succeeded.

## 7. Booleans, Enums, and Identifiers: Avoid Permissive Casting

Some APIs send delivery flags as `"Y"`/`"N"`, others as `"true"`/`"false"`, and others as `1`/`0`. Do **not** assume all three representations are interchangeable by default: use an approved mapping table.

```java
static boolean parseActive(String raw) {
    return switch (raw == null ? "" : raw) {
        case "Y" -> true;
        case "N" -> false;
        default -> throw new IllegalArgumentException("ACTIVE_FORMAT");
    };
}
```

`Boolean.parseBoolean("anything")` returns `false` for almost any string other than `"true"`, masking data errors. For business data, unrecognized values should raise a specific error.

Enums should also have a defined value set:

```java
enum PaymentStatus { PAID, PENDING, FAILED }

static PaymentStatus parseStatus(String raw) {
    if (raw == null) {
        throw new IllegalArgumentException("STATUS_MISSING");
    }
    return switch (raw) {
        case "PAID" -> PaymentStatus.PAID;
        case "PENDING" -> PaymentStatus.PENDING;
        case "FAILED" -> PaymentStatus.FAILED;
        default -> throw new IllegalArgumentException("UNKNOWN_STATUS");
    };
}
```

If business rules permit forms such as `" paid "`, `"Paid"`, or `"paid"`, you can consistently apply `strip()` and `toUpperCase(Locale.ROOT)` **before** mapping. That must be a cleaning rule written into the contract, not arbitrary behavior in individual stages.

In particular, phone numbers, postal codes, order IDs, account numbers, or customer IDs may **consist only of digits** yet should still be stored as `String`: converting them to `long` risks losing leading zeros, overflowing, or stripping meaningful formatting.

## 8. Complete Java 17 Example: From Strings to Typed Records

The example source contains:

| paymentId | amountText (EUR, `vi-VN` style) | businessDateText | statusText |
|---|---|---|---|
| `p-001` | `1.234,50` | `28/11/2026` | `PAID` |
| `p-002` | `75,00` | `28/11/2026` | `PENDING` |
| `p-003` | `2000,00` | `28/11/2026` | `PAID` |
| `p-004` | `1,234.50` | `28/11/2026` | `PAID` |
| `p-005` | `10,00` | `29/02/2025` | `PAID` |

Here `amountText` is defined by contract as an **EUR amount written with `vi-VN` number separators**. Converting number representation is **not** currency conversion. Real projects must attach `currency` to records when multiple currencies exist.

The target is `Payment` with `BigDecimal amount`, `LocalDate businessDate`, and `PaymentStatus status`. The two invalid rows must go to the error list and not enter aggregation. The full code below can be placed in a file `NormalizationExample.java` and run with Java 17:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

public class NormalizationExample {
    enum PaymentStatus { PAID, PENDING, FAILED }

    record RawPayment(
        String paymentId,
        String amountText,
        String businessDateText,
        String statusText
    ) {}

    record Payment(
        String paymentId,
        BigDecimal amount,
        LocalDate businessDate,
        PaymentStatus status
    ) {}

    record Rejection(String paymentId, String reasonCode) {}
    // Exactly one of the two fields is populated once normalized.
    record Outcome(Payment value, Rejection rejection) {}

    static final class RuleViolation extends RuntimeException {
        RuleViolation(String reasonCode) {
            super(reasonCode);
        }
    }

    private static final Pattern AMOUNT_FORMAT = Pattern.compile(
        "(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:\\.[0-9]{3})+)(?:,[0-9]{2})?"
    );

    private static final DateTimeFormatter DATE_FORMAT =
        DateTimeFormatter.ofPattern(
            "dd/MM/uuuu", Locale.forLanguageTag("vi-VN")
        ).withResolverStyle(ResolverStyle.STRICT);

    static BigDecimal parseAmount(String raw) {
        if (raw == null || raw.length() > 32
                || !AMOUNT_FORMAT.matcher(raw).matches()) {
            throw new RuleViolation("INVALID_AMOUNT_FORMAT");
        }
        String canonical = raw.replace(".", "").replace(',', '.');
        BigDecimal amount = new BigDecimal(canonical)
            .setScale(2, RoundingMode.UNNECESSARY);
        if (amount.precision() > 18) {
            throw new RuleViolation("AMOUNT_PRECISION");
        }
        return amount;
    }

    static LocalDate parseBusinessDate(String raw) {
        if (raw == null) {
            throw new RuleViolation("DATE_MISSING");
        }
        try {
            return LocalDate.parse(raw, DATE_FORMAT);
        } catch (DateTimeParseException ex) {
            throw new RuleViolation("INVALID_DATE");
        }
    }

    static PaymentStatus parseStatus(String raw) {
        if (raw == null) {
            throw new RuleViolation("STATUS_MISSING");
        }
        return switch (raw) {
            case "PAID" -> PaymentStatus.PAID;
            case "PENDING" -> PaymentStatus.PENDING;
            case "FAILED" -> PaymentStatus.FAILED;
            default -> throw new RuleViolation("UNKNOWN_STATUS");
        };
    }

    static Outcome normalize(RawPayment raw) {
        try {
            if (raw.paymentId() == null
                    || !raw.paymentId().matches("p-[0-9]{3}")) {
                throw new RuleViolation("INVALID_PAYMENT_ID");
            }
            return new Outcome(
                new Payment(
                    raw.paymentId(),
                    parseAmount(raw.amountText()),
                    parseBusinessDate(raw.businessDateText()),
                    parseStatus(raw.statusText())
                ),
                null
            );
        } catch (RuleViolation ex) {
            return new Outcome(
                null, new Rejection(raw.paymentId(), ex.getMessage())
            );
        }
    }

    public static void main(String[] args) {
        List<RawPayment> source = List.of(
            new RawPayment("p-001", "1.234,50", "28/11/2026", "PAID"),
            new RawPayment("p-002", "75,00", "28/11/2026", "PENDING"),
            new RawPayment("p-003", "2000,00", "28/11/2026", "PAID"),
            new RawPayment("p-004", "1,234.50", "28/11/2026", "PAID"),
            new RawPayment("p-005", "10,00", "29/02/2025", "PAID")
        );

        List<Payment> accepted = new ArrayList<>();
        List<Rejection> rejected = new ArrayList<>();
        for (RawPayment raw : source) {
            Outcome outcome = normalize(raw);
            if (outcome.value() != null) {
                accepted.add(outcome.value());
            } else {
                rejected.add(outcome.rejection());
            }
        }

        BigDecimal totalPaid = accepted.stream()
            .filter(p -> p.status() == PaymentStatus.PAID)
            .map(Payment::amount)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println("Accepted=" + accepted.size());
        System.out.println("Rejected=" + rejected.size());
        System.out.println("Total EUR paid=" + totalPaid.toPlainString());
        rejected.forEach(e -> System.out.println(
            e.paymentId() + " => " + e.reasonCode()
        ));
    }
}
```

Expected output:

```text
Accepted=3
Rejected=2
Total EUR paid=3234.50
p-004 => INVALID_AMOUNT_FORMAT
p-005 => INVALID_DATE
```

Here, the parser enforces a **single format contract**. A string like `1,234.50` is rejected prior to numeric conversion, and non-existent date `29/02/2025` is not silently "adjusted" to another day.

The example collects `accepted` and `rejected` lists to inspect small data. For large files or unbounded streams, replace those lists with sequential processing/bounded sinks, checkpoints, and backpressure; never hold all records in RAM.

## 9. Normalization Is a Contracted Stage, Not a String of Casts

From a pipeline design perspective:

```mermaid
flowchart TD
    A["RawPayment (strings)"] --> B["Validate schema and required fields"]
    B --> C["Parse per declared format"]
    C --> D["Validate value domain / business rules"]
    D --> E["Payment (BigDecimal, LocalDate, enum)"]
    E --> F["filter(PAID) / groupingBy(date) / aggregate"]
    B -->|Invalid| Q[(Quarantine)]
    C -->|Unparseable| Q
    D -->|Rule violation| Q
```

Distinguish two error groups:

- **Format/type errors**: `"1,234.50"` does not match the pattern, `"abc"` is not a number, `"29/02/2025"` is not a valid date, `"UNKNOWN"` is not in the enum.
- **Business errors**: a parseable amount that is negative where business rules allow only non-negative values; a payment date outside the allowed window; a customer ID missing during join.

Successful *parsing* does not prove the value is valid for the business. Conversely, `"PENDING"` is typed and valid; if the task computes only settled revenue, it is **filtered** after normalization, not treated as an error record.

### Ensuring Conversions Are Predictable

Ideally, normalization functions are deterministic: the same input string and contract version produce the same result or the same error code. Avoid:

- Inferring locale or timezone from the host machine's configuration.
- Substituting the current date when parsing fails.
- Replacing `null` with `0` unless `0` reflects actual business meaning.
- Using `double` for monetary sums requiring decimal precision.
- Using `Boolean.parseBoolean` or a fallback enum that corrupts data undetected.
- Accepting conflicting formats without recording source/schema version.

When a new format must be supported, the safe approach is **versioning the source contract**, validating each version, or defining unambiguous recognition rules with clear justification.

## 10. Errors, Data Quality, and Traceability

In batch, you can choose fail-fast if any record is invalid, or continue processing valid records while routing bad records to quarantine. In streaming, recurring errors must not trigger an infinite retry loop that blocks an entire partition.

A structured error record can include:

| Error field | Purpose |
|---|---|
| `sourceId`, `fileName`, or `partition/offset` | Identifies the source for re-reading |
| `recordId` or line position | Links to the source record |
| `fieldName` | Which field failed |
| `errorCode` | `INVALID_AMOUNT_FORMAT`, `INVALID_DATE`, `AMOUNT_PRECISION`… |
| `schemaVersion`, `ruleVersion` | Identifies which parser was applied |
| `observedAt` | Time of detection |
| Raw payload or safe reference | Controlled analysis and reprocessing |

You do not need to log sensitive data verbatim. Separate stable machine-readable error codes from human-oriented operator messages.

To reconcile a normalization stage within a single read scope, you should be able to account for:

\[
\text{recordsRead}
= \text{recordsAccepted}
+ \text{recordsRejected}
\]

This assumes each source record is counted exactly once at this boundary. Downstream of `filter`, `flatMap`, one-to-many joins, or `groupingBy`, record counts may change and require a reconciliation check suited to each stage.

In the 5-row example above: `recordsRead = 5`, `recordsAccepted = 3`, `recordsRejected = 2`; after filtering `PAID`, 2 transactions enter the sum. You can expand metrics by error code, schema version, source, and error rate to alert when a source unexpectedly changes format.

## 11. Batch, Streaming, and Distributed: Keeping Rules Consistent

Type conversion rules must be **identical** whether the system runs nightly batches or processes continuous events. Differences lie in how reading, state, and recovery are organized:

| Aspect | Batch | Streaming | Distributed |
|---|---|---|---|
| Unit of parsing | Row or bounded batch | Per event or micro-batch | Per partition/task |
| Schema evolution | Can re-run a partition | May concurrently receive multiple schema versions | All workers need the same rule version |
| Bad data | Job-level quarantine file/error report | DLQ or error sink with offsets | Aggregated errors and metrics across workers |
| Recovery | Re-run file/partition or reporting period | Offset replay with state/checkpoint | Task retries; prevent duplicate writes at sink |
| Time concerns | Period cutoffs | Event time vs. ingestion time | Nodes must share timezone and window rules |

If data is grouped by date after parsing timestamps, **changing timezone can change grouping keys**. In streaming, time windows and watermarks also govern late-data acceptance. Fix parsing and timezone conversion rules before computing grouping keys, and record the normalization version for replays.

**Backpressure:** parsing records is relatively lightweight yet not free; widespread format errors can overwhelm the error sink. Limit read rates, batch/queue sizes, and error-write throughput; monitor CPU, GC, queue length, and error rates. For abnormally large inputs, cap string length or payload size before running regex/parsing.

**Distributed:** immutable `DateTimeFormatter` and `Pattern` instances can be reused, and normalization rules must match across workers. Do not share mutable `DecimalFormat` instances across threads without proper synchronization. Never rely on per-machine default locales or timezones, which may differ.

## 12. Output Serialization: Separating External Formats from Internal Types

After parsing, data should carry typed structures for computation. When writing to a sink, define a **serialization contract**:

- `BigDecimal("1234.50")` can serialize as `"1234.50"` in canonical locale-independent decimal form; retain precision/scale matching the target schema.
- `LocalDate` can serialize as ISO `"2026-11-28"` or a native database `DATE` column.
- `Instant` can serialize as ISO 8601 with `Z` or a timestamp column with documented timezone semantics.
- Enums serialize using canonical codes such as `"PAID"`, independent of translated display labels.
- Identifiers must preserve their exact semantics and never pass through `NumberFormat`.

```java
BigDecimal normalizedAmount = new BigDecimal("1234.50");
String amountForWire = normalizedAmount.toPlainString();
String dayForWire = LocalDate.of(2026, 11, 28).toString();
// amountForWire = "1234.50"
// dayForWire = "2026-11-28"
```

Avoid `String.format("%f", value)` using the machine's default locale when emitting JSON or partition keys, because output formatting can vary by environment. **User-facing display** formatting should be handled separately using UI locales; **inter-system exchange** formats must remain stable under the contract.

## 13. Boundary Test Matrix and Common Pitfalls

| Case | Input | Expected result |
|---|---|---|
| Valid number with grouping | `1.234,50` | `BigDecimal("1234.50")` |
| Valid number without grouping | `1234,50` | `BigDecimal("1234.50")` |
| Missing fractional digit | `1,2` | `INVALID_AMOUNT_FORMAT` |
| Number violating separator convention | `1,234.50` | `INVALID_AMOUNT_FORMAT` |
| Negative value | `-1,00` | `INVALID_AMOUNT_FORMAT` per sample contract |
| Oversized string | Over 32 characters | `INVALID_AMOUNT_FORMAT` |
| Precision exceeded | Over 18 significant digits at scale 2 | `AMOUNT_PRECISION` |
| Valid leap day | `29/02/2024` | `LocalDate(2024,2,29)` |
| Invalid calendar day | `29/02/2025` | `INVALID_DATE` |
| Swapped day and month | `11/28/2026` | `INVALID_DATE` |
| Valid status | `PAID` | `PaymentStatus.PAID` |
| Lowercase status | `paid` | `UNKNOWN_STATUS` per sample contract |
| Missing required field | `null` | Appropriate field error code |
| Timestamp with offset | `2026-11-28T09:15:00+07:00` | `2026-11-28T02:15:00Z` |

Further pipeline verification should cover total revenue after normalization, filtered record counts, re-running identical data, empty sources, reordered records, late data, and schema version changes.

For rules involving monetary amounts, also verify **maximum bounds in the target database**, multi-value summations, and any final rounding policy.

## 14. Practice Exercises

**Exercise 1 — Write a contract.** A partner CSV has fields `orderId`, `quantity`, `unitPrice`, `paidAt`, and `status`. `unitPrice` has format `1.234,50`; `paidAt` has format `28/11/2026 09:15` without a timezone. Build a contract table for each field: Java type, format, locale, timezone, `null` policy, bounds, and error codes. Identify which fields must be clarified with the partner before parsing.

**Exercise 2 — Explain silent bugs.** For strings `"1.234"`, `"00123"`, `"false"`, `"no"`, and `"01/02/2026"`, give at least two possible interpretations and design accept/reject rules that eliminate ambiguity.

**Exercise 3 — Extend the Java code.** Extend `NormalizationExample` with `currency` allowing only `EUR` and `VND`, with scale designed per currency. Never sum two currencies directly. Write tests proving malformed inputs cannot silently produce a properly typed value with wrong meaning.

**Exercise 4 — Late data.** A system produces revenue reports by Vietnam calendar day, while events carry UTC `Instant`s. Show at which stage the pipeline should convert types and timezones, how the day key is derived, and what happens if an event near midnight arrives after the window has closed.

### Key Takeaways

**Every type conversion requires a well-defined format contract.** Validate the raw string, parse to the appropriate type, verify range and business rules, and serialize output under a stable standard. Making locale, timezone, precision, scale, and error policies explicit from the start keeps filtering, joins, grouping, and aggregations semantically consistent across batch, streaming, and distributed execution.
