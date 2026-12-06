# Preventing Numeric Overflow in Aggregation and Type Conversion

> **Chapter:** Numbers and Time  
> **Module:** DATA_PROCESSING  
> **Focus:** Choosing the right numeric type and unit, detecting overflow at type-conversion and aggregation boundaries, and preserving data meaning across batch, streaming, and distributed processing.

## Learning Objectives

After this lesson, you can:

1. Recognize **integer overflow**, **narrowing conversion**, **floating-point precision loss**, and **numeric/time unit confusion**.
2. Explain how Java handles `int`/`long` arithmetic, numeric promotion, casts, `Stream.sum()`, and unchecked aggregations.
3. Use `Math.addExact`, `subtractExact`, `multiplyExact`, `negateExact`, `toIntExact`, and range checks before type conversion.
4. Decide when to use `long` with minor units, `BigInteger`, `BigDecimal`, or a published rounding policy.
5. Separate **per-record errors** from **group-level aggregation errors**, avoiding turning corrupted data into 0 or publishing overflowed results.
6. Build a **Java 17 program with Collections and the Stream API** featuring validation, deduplication, safe aggregation, and reconciliation.
7. Extend these principles to epoch timestamps, `Duration`, time windows, batch, streaming, and distributed processing.

## 1. Why Can a "Working" Pipeline Still Add Incorrectly?

Consider a revenue calculation pipeline:

~~~text
Read transactions
  → Decode and convert types
  → Normalize, validate quantity/price
  → Filter and deduplicate
  → amount = quantity × unitPrice
  → Group by SKU
  → Sum revenue
  → Export report
~~~

Suppose a record has `quantity=50_000` and `unitPrice=50_000` VND. The exact product is:

\[
50000 \times 50000 = 2500000000\ \text{VND}
\]

This value **exceeds `Integer.MAX_VALUE`**, even though both operands are within `int` range. If Java multiplies using `int` arithmetic, the result can wrap around to a negative number **without throwing an exception**.

Another scenario: every individual transaction has an amount fitting in `long`, yet **the sum of many transactions** can exceed `Long.MAX_VALUE`. Checking per-record multiplication alone is **not enough** to protect `groupingBy`, `reduce`, or writing results.

Overflow does not merely make numbers "slightly off": it can corrupt revenue, inventory, quantities, counters, latency, percentiles, or timestamps, and erroneous data can propagate across multiple sinks.

**Principle:** Every computation boundary must have a confirmed **numeric type, unit, value domain, rounding rule, and out-of-range behavior**. For financial data or business invariants, detecting errors and halting publication is usually safer than silently keeping a wrapped-around value.

## 2. Java Integer Domains and Numeric Promotion

| Type | Bits | Value Domain | Notes |
| --- | ---: | --- | --- |
| `byte` | 8 | −128 … 127 | Rarely used as an aggregation unit |
| `short` | 16 | −32,768 … 32,767 | Arithmetic operations are normally promoted to `int` |
| `int` | 32 | −2,147,483,648 … 2,147,483,647 | Easy to overflow when counting or multiplying |
| `long` | 64 | −9,223,372,036,854,775,808 … 9,223,372,036,854,775,807 | Wider than `int` but **not infinite** |
| `BigInteger` | Resource-bounded magnitude | No fixed 32/64-bit limit | Exact integers, higher memory/CPU overhead |

### 2.1. Why Is `long result = intA * intB` Still Wrong?

In Java, **the type of multiplication is determined before assignment** to the result variable:

~~~java
int quantity = 50_000;
int unitPrice = 50_000;

long wrong = quantity * unitPrice; // int multiplication already overflowed.
long right = Math.multiplyExact((long) quantity, unitPrice);

System.out.println(wrong); // -1794967296
System.out.println(right); // 2500000000
~~~

The right-hand side `quantity * unitPrice` has two `int` operands, so it performs `int` multiplication and **wraps around at 32 bits**. Assigning the already-wrong result to `long` cannot fix the value.

To compute in `long`, **widen before multiplying**, such as `(long) quantity * unitPrice`. Using `Math.multiplyExact((long) quantity, unitPrice)` also raises an error if the product exceeds `long`.

### 2.2. Integer Overflow Does Not Throw Errors by Default

~~~java
int wrappedInt = Integer.MAX_VALUE + 1;  // Integer.MIN_VALUE
long wrappedLong = Long.MAX_VALUE + 1L;  // Long.MIN_VALUE
~~~

For primitive integer addition, subtraction, and multiplication, Java generally produces bit-width wraparound results; there is **no automatic overflow detection**. Do not rely on this behavior in business calculations unless the algorithm intentionally uses modular arithmetic and documents it.

In particular:

- `-Long.MIN_VALUE` cannot be represented as a positive `long`; ordinary negation also wraps around.
- `Long.MIN_VALUE / -1L` cannot represent the mathematical quotient in `long`; integer division has its own rules and **does not automatically throw an overflow error**.
- Dividing by **0** for integers throws `ArithmeticException`, but that **does not mean** all out-of-range operations throw automatically.

To prevent bad negation, use `Math.negateExact`; to check other operations, use the `Math.*Exact` APIs or a suitable numeric type.

### 2.3. Narrowing Conversions Can Lose Data

~~~java
long count = 3_000_000_000L;
int wrong = (int) count; // Value is bit-truncated.

int safe = Math.toIntExact(count); // Throws ArithmeticException.
~~~

`Math.toIntExact(long)` returns an `int` only if the value is within the `int` domain; outside that range it throws `ArithmeticException`. Using an ordinary cast can alter the meaning of a quantity or timestamp.

**Do not use `Math.toIntExact` as a blanket way to force arbitrary values into `int`**; it is a **range-checked** conversion. If business logic requires larger quantities, keep `long` or use a wider model instead of narrowing to `int`.

## 3. Parsing Strings to Numbers: Separating Syntax Errors from Out-of-Range

Real-world inputs often arrive from JSON, CSV, APIs, or messages with numeric values as text. The two strings below represent different errors:

~~~text
quantity = "hai"                 # Invalid numeric syntax.
quantity = "9223372036854775808" # Syntactically valid integer,
                                 # but exceeds Long.MAX_VALUE.
~~~

`Long.parseLong()` throws `NumberFormatException` for both syntax errors and range overflow. If you want exact error codes, validate grammar first, then catch parse overflow:

~~~java
static long parseSignedLong(
    String raw, String missingCode,
    String syntaxCode, String rangeCode
) {
    if (raw == null || raw.isBlank()) {
        throw new IllegalArgumentException(missingCode);
    }
    String text = raw.trim();
    if (!text.matches("-?[0-9]+")) {
        throw new IllegalArgumentException(syntaxCode);
    }
    try {
        return Long.parseLong(text);
    } catch (NumberFormatException ex) {
        throw new IllegalArgumentException(rangeCode, ex);
    }
}
~~~

This is an **illustrative grammar**: it allows an optional minus sign followed by one or more ASCII digits. It does not accept `+`, thousands commas, decimal points, or non-ASCII digits. A real contract must specify which representations are allowed. For example, `"-1"` parses cleanly but can be **rejected in business domain validation** if `quantity` must be positive.

**Do not write `catch (Exception) { return 0; }`.** That turns a malformed or out-of-range record into an apparently valid `0`, skewing totals and losing traceability.

### 3.1. Type Conversion Error Categories to Separate

| Error Code | Example | Recommended Handling |
| --- | --- | --- |
| `MISSING_QUANTITY` | `null`, empty string | Quarantine record or reject at source |
| `INVALID_QUANTITY_FORMAT` | `"hai"`, `"1.5"` if integer-only | Report syntax error per contract |
| `QUANTITY_OUT_OF_RANGE` | Digit string exceeding `long` domain | Quarantine or widen data model if business permits |
| `INVALID_QUANTITY` | `0` or negative number in a SALE transaction | Report business domain violation |
| `AMOUNT_OVERFLOW` | `quantity × unitPrice` exceeds `long` | Quarantine/halt per policy, do not record fake negative |
| `AGGREGATE_OVERFLOW` | Group sum exceeds `long` though each record is valid | Do not publish partial/wrong result; use wider type |

**Per-record errors** differ from **multi-record aggregation errors**: an aggregation error should not necessarily be blamed on a single specific record if every individual record is valid.

## 4. Checked Operations: `Math.*Exact`

Java provides operations that throw `ArithmeticException` when the result cannot be represented in the target integer type.

| Operation | API | Used For |
| --- | --- | --- |
| Add | `Math.addExact(a, b)` | Total quantity, revenue, counters |
| Subtract | `Math.subtractExact(a, b)` | Inventory delta, adjustments |
| Multiply | `Math.multiplyExact(a, b)` | Quantity × unit price, unit conversions |
| Negate | `Math.negateExact(value)` | Catching `-Long.MIN_VALUE` |
| Convert `long` to `int` | `Math.toIntExact(value)` | Range check when calling an `int` API |

~~~java
long amount = Math.multiplyExact(quantity, unitPriceVnd);
long nextTotal = Math.addExact(currentTotal, amount);
long remaining = Math.subtractExact(available, requested);
~~~

`Math.addExact()` protects the **addition being performed**, but does not prove the data is valid or shares the same unit. For instance, adding VND to USD may not overflow yet is still **wrong in business terms**.

### 4.1. Check Intermediate Steps as Well

Suppose converting `seconds` to `milliseconds`:

~~~java
long millis = Math.multiplyExact(seconds, 1_000L);
~~~

If `seconds` is too large, `Math.multiplyExact()` raises an error instead of silently producing a wrong value. Likewise, converting money from major to minor units requires explicit rounding rules and range checks at every boundary.

**Beware of intermediate expressions:** writing `Math.addExact(a * b, c)` still lets `a * b` overflow **before** `addExact()` receives the operand. Write:

~~~java
long lineAmount = Math.multiplyExact(a, b);
long total = Math.addExact(lineAmount, c);
~~~

### 4.2. Checked Addition vs. Primitive Addition

~~~java
long unchecked = java.util.stream.LongStream
    .of(Long.MAX_VALUE, 1L)
    .sum(); // Can wrap around to Long.MIN_VALUE.

long checked = java.util.stream.LongStream
    .of(Long.MAX_VALUE, 1L)
    .reduce(0L, Math::addExact); // Throws ArithmeticException.
~~~

`LongStream.sum()`, `IntStream.sum()`, `long` additions inside collectors, and `Collectors.summingLong(...)` **do not by default provide overflow checking**. If the domain may exceed limits, use a checked reduction or a wider numeric type.

## 5. Grouped Aggregation: Overflow Can Appear After Filtering

In Java Collections and the Stream API, a common pipeline looks like:

~~~java
Map<String, Long> amountBySku = acceptedSales.stream()
    .collect(Collectors.toMap(
        Sale::sku,
        sale -> Math.multiplyExact(
            sale.quantity(), sale.unitPriceVnd()
        ),
        Math::addExact,
        TreeMap::new
    ));

long grandTotal = amountBySku.values().stream()
    .reduce(0L, Math::addExact);
~~~

This is an **illustrative snippet**, assuming `Sale` is contract-validated and exposes `sku`, `quantity`, and `unitPriceVnd`. It protects:

1. **Multiplication** of each record's amount.
2. **Addition** when multiple records belong to the same SKU.
3. **Addition** of SKU totals into the batch grand total.

If any operation overflows, computation must fail; intermediate results must not be published as official totals. In real systems, **write to the sink only after computation and reconciliation complete**, or use appropriate transactions/staging with rollback.

### 5.1. Valid Individual Records Do Not Guarantee the Sum Fits in `long`

Two values are each individually valid:

~~~text
record A: 9223372036854775807
record B:                   1
--------------------------------
total:    9223372036854775808
~~~

The mathematical sum exceeds `Long.MAX_VALUE`. `Math.addExact(Long.MAX_VALUE, 1L)` throws `ArithmeticException`. **This is a representation failure of the sum**, not evidence that record B contains an invalid value.

### 5.2. Merge Rules Under Parallel Execution

With `parallelStream()` or fan-in from multiple workers, the merge operation must be **associative** and have a consistent arithmetic definition.

Mathematically, exact integer addition is associative:

\[
(a+b)+c=a+(b+c)
\]

However, with a bounded `long` type, **an intermediate sum can overflow** even when the final total fits, especially if offsetting positive and negative numbers are allowed. Therefore:

- If all contributions are **non-negative**, no partial sum exceeds the final total; overflow checking safely guards the entire summation.
- If contributions can be **negative or positive**, one summation order may overflow even though the final sum fits in `long`. For order-independent results, consider **`BigInteger`** across the entire merge step, narrowing at the output only after validation.
- Do not perform side effects inside a parallel `Stream` accumulator. An error thrown by one merge may happen after another branch already created temporary output; sinks must ensure **no partial publication**.

For example, when refunds or negative adjustments exist, do not merely "disable exact checks" for convenience. Explicitly define the sign of each event and select the numeric type for the entire summation.

## 6. When to Use `BigInteger` or `BigDecimal`?

### 6.1. `BigInteger` for Integer Totals Exceeding `long`

~~~java
BigInteger bigTotal = List.of(Long.MAX_VALUE, 1L).stream()
    .map(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(bigTotal); // 9223372036854775808
~~~

`BigInteger` represents exact integers bounded mainly by resources. In return, object, CPU, memory, and transport overhead are usually higher than `long`.

If downstream only accepts `long`, do not write `bigTotal.longValue()` because it **can silently lose data**. Use:

~~~java
long checked = bigTotal.longValueExact();
// Throws ArithmeticException if outside long range.
~~~

Boundaries with DB/schema/JSON/sinks must also agree on sufficiently wide types; if the DB still uses a 64-bit `BIGINT`, changing only the aggregator to `BigInteger` **will not solve writing the result**.

### 6.2. `BigDecimal` for Decimals and Money

`double` uses binary floating point and **does not exactly represent all decimals**, such as 0.1. For example:

~~~java
double x = 0.1 + 0.2;
System.out.println(x); // Typically: 0.30000000000000004
~~~

To represent decimal monetary amounts, construct `BigDecimal` from **decimal strings**:

~~~java
BigDecimal price = new BigDecimal("12.34");
BigDecimal qty = new BigDecimal("3");
BigDecimal total = price.multiply(qty); // 37.02
~~~

Avoid `new BigDecimal(0.1)` when you want the exact decimal value **0.1**, because it captures the exact binary value of `double`, which is not 0.1. Given an existing `double`, `BigDecimal.valueOf(double)` uses the canonical decimal string produced by `Double.toString(double)`, but it **cannot recover precision already rounded away at the source**.

### 6.3. Converting Money to Minor Units Without Implicit Rounding

If a currency has **2 decimal places** and you want to store integer minor units:

~~~java
static long toMinorUnitsExact(String majorUnitsText, int scale) {
    BigDecimal value = new BigDecimal(majorUnitsText);
    return value.movePointRight(scale)
        .toBigIntegerExact()
        .longValueExact();
}

long cents = toMinorUnitsExact("12.34", 2); // 1234
~~~

Input `"12.345"` with `scale=2` cannot be converted **exactly** to cents: `toBigIntegerExact()` throws `ArithmeticException`. If business rules allow rounding, confirm the policy explicitly:

~~~java
BigDecimal rounded =
    new BigDecimal("12.345").setScale(2, RoundingMode.HALF_EVEN);
// rounded = 12.34
~~~

`HALF_EVEN`, `HALF_UP`, `DOWN`, or `UNNECESSARY` yield different results in boundary cases. Never choose a rounding policy on your own when monetary reports or rates have business specifications.

For VND in the main example, we use **`long` whole VND units**, not floating-point numbers. If a source supplies fractional prices or another currency, expand the contract instead of silently dropping decimals.

### 6.4. `double`: Both Precision Loss and Infinity/NaN

Not every numeric bug is **integer overflow**. With floating-point numbers:

~~~java
double tooLarge = Double.MAX_VALUE * 2.0; // Infinity
double notANumber = 0.0 / 0.0;            // NaN

boolean finite = Double.isFinite(tooLarge); // false
~~~

`double` can produce `Infinity` or `NaN` without throwing `ArithmeticException` like `Math.addExact` does for integers. Furthermore, casting `double` to `long` is **not a range-checked exact conversion**: fractions are truncated, and non-finite or out-of-range values follow specific conversion rules.

When data requires integer exactness, **verify finiteness, integrality, and value domain**, or parse directly into integer/decimal types from the source. Do not use `Math.round()` to silently coerce a non-contract monetary value into an integer.

## 7. Numbers and Time: Wrong Units Are Even More Dangerous Than Overflow

Time in pipelines is commonly represented by:

- `Instant`: a point on the timeline.
- `Duration`: an elapsed amount of time between two instants.
- Epoch **seconds**, **milliseconds**, or **microseconds** as integers.
- `LocalDateTime`, `ZonedDateTime`: local date-time representations with or without timezone.

### 7.1. Epoch Seconds Are Not Epoch Milliseconds

~~~java
long epochSeconds = 1_762_000_000L;

Instant correct = Instant.ofEpochSecond(epochSeconds);
Instant wrong = Instant.ofEpochMilli(epochSeconds);
~~~

The same number `1_762_000_000` is interpreted by the two methods with **units differing by a factor of 1,000**, producing vastly different points in time. No numeric overflow occurred, yet **the temporal meaning is wrong**.

If numeric conversion is mandatory:

~~~java
long epochMillis = Math.multiplyExact(epochSeconds, 1_000L);
Instant sameInstant = Instant.ofEpochMilli(epochMillis);
if (!correct.equals(sameInstant)) {
    throw new IllegalStateException("TIME_UNIT_MISMATCH");
}
~~~

In production code, prefer names like `epochSeconds`, `epochMillis`, `durationNanos` over generic `time` or `timestamp`. Whenever possible, pass `Instant`/`Duration` between stages rather than raw `long` numbers without units.

### 7.2. Converting `Duration` to Millis Can Overflow

~~~java
Duration elapsed = Duration.between(start, end);
long elapsedMillis = elapsed.toMillis();
~~~

`Duration.toMillis()` can throw `ArithmeticException` when the magnitude exceeds the `long` millisecond range. `Instant.toEpochMilli()` can also fail to represent a far-future or far-past `Instant` as epoch milliseconds.

Therefore, **do not narrow a large `Duration` into `int` milliseconds** before measuring or summing:

~~~java
long ms = elapsed.toMillis();
int msForLegacyApi = Math.toIntExact(ms);
~~~

When summing processing times across millions of events, the total `durationMs` can overflow `long` even when every individual duration is valid. Consider `BigInteger` for **very large total durations**, or maintain sufficient precision and bounded window scopes.

### 7.3. Time Requires Timezone and Window Contracts

If data has `occurredAt = "2026-11-01T10:00:00Z"`, parsing to `Instant` preserves the absolute point in time. For strings with non-`Z` offsets, `OffsetDateTime.parse(text).toInstant()` can be used per supported format.

Do not assume a string **without a timezone** is UTC unless the producer confirms it. For daily reports in Vietnam, compute boundaries in `Asia/Ho_Chi_Minh` and convert to `Instant` for comparisons; do not confuse local days with UTC days.

An event-time window is typically represented as **`[startInclusive, endExclusive)`**, avoiding counting an event right on the boundary in both adjacent windows.

### 7.4. Malformed Timestamps, Negative Durations, and Late Data

Do not conflate:

| Scenario | Problem Category | Handling Direction |
| --- | --- | --- |
| Syntactically invalid timestamp | Parse/contract error | Quarantine with reason code |
| Timestamp missing timezone | Ambiguous instant semantics | Enforce contract, do not guess |
| `end` earlier than `start` | Possible clock skew or source bug | Verify against contract; do not blindly `abs()` |
| Late-arriving event with valid timestamp | Streaming operational condition | Watermark and allowed lateness |
| `Duration`/epoch conversion overflow | Representation domain error | Raise error or use wider representation |

In particular, never take the **absolute value** of a negative `Duration` out of habit: doing so can mask time-ordering bugs or source clock issues.

## 8. Designing Error Paths for Checked Arithmetic

~~~mermaid
flowchart LR
    A["Source / decode"] --> B["Parse and check numeric domain"]
    B -->|Bad type / out of range| Q["Quarantine + reason"]
    B -->|Valid| C["Normalize + dedup"]
    C -->|Exact replay| D["DUPLICATE, do not add again"]
    C -->|Conflict| Q
    C -->|New event| E["Math.multiplyExact"]
    E -->|Record overflow| Q
    E -->|Valid| F["Group / Math.addExact"]
    F -->|Total overflow| X["Fail aggregate / do not publish"]
    F -->|Valid aggregate| G["Reconcile"]
    G -->|Pass| H["Write versioned sink"]
~~~

### 8.1. Distinguishing Two Error Classes

**Record-level error:** a value is out of range during parsing or `quantity × unitPrice` overflows. The contract may allow **quarantining the record** and continuing to aggregate remaining valid events, provided it clearly states that the result **reflects only the accepted set**.

**Aggregation-level error:** every individual record may be valid, yet the group `sum` exceeds the target type. In that case, you cannot continue by silently dropping a record to fit the range. You must **fail the aggregate**, switch to a wider type, or split legally by business rules before publishing.

### 8.2. Retries Do Not Fix Data Overflow

Retrying the same record `"9223372036854775808"` into `Long.parseLong` will never make the value fit in `long`. Fix the **schema/target type or the source data with proper authority** rather than retrying indefinitely.

In batch, a total overflow can fail the batch. In streaming, a total overflow can fail a window/partition; the system needs policies for state handling, alerting, backpressure, and replay. **Never mark processing as succeeded at the sink while unresolved arithmetic errors remain.**

## 9. Complete Java 17 Example: From Strings to Accurate Revenue

### 9.1. Data and Rules

Suppose batch `SALE_V1` contains 10 received records. Numeric fields are decimal strings; money uses **integer VND**; `eventId` uniquely identifies a completed `SALE` event.

| Row | Event ID | SKU | Quantity | Unit Price VND | Outcome |
| --- | --- | --- | --- | --- | --- |
| R-01 | E-01 | ` pen ` | `2` | `5000` | Accepted → 10,000 VND |
| R-02 | E-02 | BOOK | `1` | `20000` | Accepted → 20,000 VND |
| R-03 | E-03 | PEN | `3` | `5000` | Accepted → 15,000 VND |
| R-04 | E-04 | PEN | `9223372036854775808` | `5000` | `QUANTITY_OUT_OF_RANGE` |
| R-05 | E-05 | PEN | `2` | `9223372036854775807` | `AMOUNT_OVERFLOW` |
| R-06 | E-06 | BOOK | `-1` | `20000` | `INVALID_QUANTITY` |
| R-07 | E-07 | PEN | `1` | `abc` | `INVALID_PRICE_FORMAT` |
| R-08 | E-02 | BOOK | `1` | `20000` | Duplicate R-02 |
| R-09 | E-01 | PEN | `4` | `5000` | `EVENT_ID_CONFLICT` |
| R-10 | E-08 | BOOK | `1` | `5000` | `INVALID_EVENT_TIME` |

R-01 through R-09 have valid timestamps; R-10 has timestamp `"bad-time"`. `eventId` is kept **case-sensitive**; `sku` is trimmed and uppercased with `Locale.ROOT`. Same ID and identical normalized business payload is a duplicate; same ID with different payload is a conflict.

| Post-Processing Metric | Value |
| --- | ---: |
| Input records | **10** |
| Unique valid events | **3** |
| Duplicate | **1** |
| Quarantined | **6** |
| PEN revenue | **25,000 VND** |
| BOOK revenue | **20,000 VND** |
| **Total revenue** | **45,000 VND** |

Invariants:

\[
10 = 3_{\mathrm{accepted}}+1_{\mathrm{duplicate}}+6_{\mathrm{quarantined}}
\]

\[
45000 = 10000+20000+15000 = 25000_{\mathrm{PEN}}+20000_{\mathrm{BOOK}}
\]

The program also tests a `Long.MAX_VALUE + 1` addition to demonstrate overflow detection while `BigInteger` preserves the exact mathematical sum.

### 9.2. Standalone Runnable Java 17 Code

Save as **OverflowSafeAggregationDemo.java**:

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class OverflowSafeAggregationDemo {
    record RawRow(
        String rowId, String eventId, String sku,
        String quantityText, String priceText, String occurredAtText
    ) {}

    record Sale(
        String eventId, String sku, long quantity,
        long unitPriceVnd, long amountVnd, Instant occurredAt
    ) {}

    record Payload(
        String sku, long quantity, long unitPriceVnd,
        Instant occurredAt
    ) {}

    record Problem(String rowId, String reasonCode) {}

    static String required(String text, String missingCode) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(missingCode);
        }
        return text.trim();
    }

    static long parseWholeNumber(
        String raw, String missing, String badFormat, String outOfRange
    ) {
        String text = required(raw, missing);
        if (!text.matches("-?[0-9]+")) {
            throw new IllegalArgumentException(badFormat);
        }
        try {
            return Long.parseLong(text);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException(outOfRange);
        }
    }

    // Returns only a typed and contract-validated Sale.
    static Sale validateAndNormalize(RawRow raw) {
        if (raw == null) {
            throw new IllegalArgumentException("NULL_RECORD");
        }
        String id = required(raw.eventId(), "MISSING_EVENT_ID");
        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("PEN", "BOOK").contains(sku)) {
            throw new IllegalArgumentException("UNKNOWN_SKU");
        }

        long qty = parseWholeNumber(
            raw.quantityText(),
            "MISSING_QUANTITY",
            "INVALID_QUANTITY_FORMAT",
            "QUANTITY_OUT_OF_RANGE"
        );
        if (qty <= 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price = parseWholeNumber(
            raw.priceText(),
            "MISSING_PRICE",
            "INVALID_PRICE_FORMAT",
            "PRICE_OUT_OF_RANGE"
        );
        if (price < 0) {
            throw new IllegalArgumentException("INVALID_PRICE");
        }

        Instant occurredAt;
        try {
            occurredAt = Instant.parse(
                required(raw.occurredAtText(), "MISSING_EVENT_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_EVENT_TIME");
        }

        long amount;
        try {
            amount = Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }
        return new Sale(id, sku, qty, price, amount, occurredAt);
    }

    static Payload payload(Sale sale) {
        return new Payload(
            sale.sku(), sale.quantity(), sale.unitPriceVnd(),
            sale.occurredAt()
        );
    }

    // Converts from major units to minor units WITHOUT implicit rounding.
    static long toMinorUnitsExact(String decimalText, int scale) {
        return new BigDecimal(decimalText)
            .movePointRight(scale)
            .toBigIntegerExact()
            .longValueExact();
    }

    public static void main(String[] args) {
        String t1 = "2026-11-01T09:01:00Z";
        String t2 = "2026-11-01T09:02:00Z";
        String t3 = "2026-11-01T09:03:00Z";

        List<RawRow> input = List.of(
            new RawRow("R-01", "E-01", " pen ", "2", "5000", t1),
            new RawRow("R-02", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-03", "E-03", "PEN", "3", "5000", t3),
            new RawRow("R-04", "E-04", "PEN",
                "9223372036854775808", "5000", t3),
            new RawRow("R-05", "E-05", "PEN",
                "2", "9223372036854775807", t3),
            new RawRow("R-06", "E-06", "BOOK", "-1", "20000", t3),
            new RawRow("R-07", "E-07", "PEN", "1", "abc", t3),
            new RawRow("R-08", "E-02", "BOOK", "1", "20000", t2),
            new RawRow("R-09", "E-01", "PEN", "4", "5000", t1),
            new RawRow("R-10", "E-08", "BOOK", "1", "5000",
                "bad-time")
        );

        Map<String, Payload> seen = new LinkedHashMap<>();
        List<Sale> accepted = new ArrayList<>();
        List<Problem> quarantine = new ArrayList<>();
        int duplicate = 0;

        for (RawRow raw : input) {
            Sale sale;
            try {
                sale = validateAndNormalize(raw);
            } catch (IllegalArgumentException ex) {
                quarantine.add(new Problem(
                    raw == null ? "<null>" : raw.rowId(),
                    ex.getMessage()));
                continue;
            }

            Payload previous = seen.putIfAbsent(
                sale.eventId(), payload(sale));
            if (previous == null) {
                accepted.add(sale);
            } else if (previous.equals(payload(sale))) {
                duplicate++;
            } else {
                quarantine.add(new Problem(
                    raw.rowId(), "EVENT_ID_CONFLICT"));
            }
        }

        // Aggregate ONLY after validation and deduplication.
        // Group-level overflow throws ArithmeticException.
        Map<String, Long> bySku = accepted.stream()
            .collect(Collectors.toMap(
                Sale::sku,
                Sale::amountVnd,
                Math::addExact,
                TreeMap::new
            ));

        long grandTotal = bySku.values().stream()
            .reduce(0L, Math::addExact);

        if (input.size() != accepted.size() + duplicate + quarantine.size()
            || accepted.size() != 3 || duplicate != 1
            || quarantine.size() != 6 || grandTotal != 45_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        bySku.forEach((sku, amount) ->
            System.out.printf("%s=%d VND%n", sku, amount));
        System.out.printf(
            "input=%d accepted=%d duplicate=%d quarantined=%d%n",
            input.size(), accepted.size(), duplicate, quarantine.size());
        System.out.println("total=" + grandTotal + " VND");

        Map<String, Long> reasonCounts = quarantine.stream()
            .collect(Collectors.groupingBy(
                Problem::reasonCode,
                TreeMap::new,
                Collectors.counting()
            ));
        reasonCounts.forEach((code, count) ->
            System.out.printf("quarantine.%s=%d%n", code, count));

        // Two individually valid longs; sum exceeds Long.MAX_VALUE.
        boolean checkedOverflow = false;
        try {
            Math.addExact(Long.MAX_VALUE, 1L);
        } catch (ArithmeticException ex) {
            checkedOverflow = true;
        }
        if (!checkedOverflow) {
            throw new IllegalStateException("EXPECTED_OVERFLOW_NOT_FOUND");
        }

        BigInteger wideSum = Stream.of(Long.MAX_VALUE, 1L)
            .map(BigInteger::valueOf)
            .reduce(BigInteger.ZERO, BigInteger::add);
        if (!wideSum.equals(
                new BigInteger("9223372036854775808"))) {
            throw new IllegalStateException("WIDE_SUM_MISMATCH");
        }

        long usdCents = toMinorUnitsExact("12.34", 2);
        if (usdCents != 1234L) {
            throw new IllegalStateException("MINOR_UNIT_MISMATCH");
        }

        System.out.println("wideSum=" + wideSum);
        System.out.println("usdCents=" + usdCents);
        System.out.println("checkedOverflow=" + checkedOverflow);
    }
}
~~~

Run:

~~~bash
javac OverflowSafeAggregationDemo.java
java OverflowSafeAggregationDemo
~~~

Expected output:

~~~text
BOOK=20000 VND
PEN=25000 VND
input=10 accepted=3 duplicate=1 quarantined=6
total=45000 VND
quarantine.AMOUNT_OVERFLOW=1
quarantine.EVENT_ID_CONFLICT=1
quarantine.INVALID_EVENT_TIME=1
quarantine.INVALID_PRICE_FORMAT=1
quarantine.INVALID_QUANTITY=1
quarantine.QUANTITY_OUT_OF_RANGE=1
wideSum=9223372036854775808
usdCents=1234
checkedOverflow=true
~~~

### 9.3. Why Structure It This Way?

| Step | Action | What Is Protected |
| --- | --- | --- |
| `RawRow` | Retains input strings and `rowId` | Traceability back to failing record |
| `parseWholeNumber` | Separates grammar error from `long` overflow | Prevents conflating bad syntax with overflow |
| `validateAndNormalize` | Validates price, quantity, SKU, time; checked multiply | Prevents overflowing amount from entering sums |
| `seen` | Compares same ID and business payload | Replay does not inflate revenue |
| `bySku` | Groups by SKU using `Math.addExact` | Prevents per-group sum overflow |
| `grandTotal` | Sums groups using `Math.addExact` | Prevents batch grand-total overflow |
| `reasonCounts` | Counts quarantined records by reason | Error rows do not vanish |
| `wideSum` | Uses `BigInteger` for results exceeding `long` | Prevents data loss via narrowing |
| `toMinorUnitsExact` | Converts decimal money to minor units | No silent rounding or casting |

**Example limitations:** This is an in-memory batch, **with no real transaction/sink**, no durable quarantine storage, no updates/refunds handling, and no cross-restart dedup state. The program demonstrates overflow detection and result checking; production systems must additionally test schemas, large aggregations, concurrent writes, reference data, security, and report publication policies.

In the example, the same `eventId` with a different quantity is treated as a **conflict**, not a valid edit. If business rules allow corrections, you must design `revision` or `correctionOf` and rules for adjusting totals rather than arbitrarily keeping the first record via dedup.

## 10. Batch, Streaming, and Distributed Processing

### 10.1. Batch

Bounded batches make it straightforward to **know the input set upfront and reconcile**:

1. Lock schema version, units, and source snapshot.
2. Parse/validate; count malformed records by reason.
3. Deduplicate by key and contract state.
4. Sum using exact operations, or `BigInteger`/`BigDecimal` based on expected domain.
5. Reconcile `accepted + duplicate + invalid` against input, and group sums against grand total.
6. Only upon success write results tagged with `batchId`/`version` using appropriate replace/upsert or transactions.

Do not skip checks simply because "it didn't overflow on the last run." New data, higher volume, or changed filter scopes can push sums past limits in the next batch.

### 10.2. Streaming

In streaming, results are updated continuously over time and keys:

| Aspect | Design Decisions to Clarify |
| --- | --- |
| **Arithmetic** | Which type do amounts and counts use? How is mid-window overflow handled? |
| **Time** | Which epoch unit, event time or processing time? |
| **Window** | Tumbling/sliding/session; boundaries and timezone |
| **State** | Current group totals, dedup state, and retention duration |
| **Late events** | Can already-published window results be adjusted? |
| **Checkpoint** | Recover state and offsets without double-applying additions |
| **Backpressure** | If a window fails or sink slows down, how do sources and buffers react? |
| **Retry** | Do not infinitely retry data/overflow errors; prevent duplicate writes after crashes |

Consider a revenue window `[10:00,10:05)` using event time. An event occurring at 10:04 but arriving at 10:08 may still belong to that window per lateness policy. If adding it pushes the sum past `long`, you must not overwrite the old report with a wrapped value. You must **fail the aggregate or move to a wider type** and emit a versioned revision per contract.

### 10.3. Distributed

When data is split across multiple workers:

- Every worker must use the same numeric type, currency/unit, time semantics, and contract version.
- Each partition's total may **fit in `long`**, yet fan-in across partitions **can still overflow**.
- If positive/negative adjustments exist, different merge orders can cause an intermediate sum to overflow; for order independence, merge with `BigInteger` first.
- Do not choose `Collectors.summingLong()` for brevity and neglect overflow detection.
- Sinks must write with idempotency keys and appropriate versioning/transactions so retries do not duplicate effects.
- Checked arithmetic can cost more CPU and reduce throughput compared to primitive ops; measure it, but never silently trade correctness away.

### 10.4. Difference Between Overflow and Resource Overload

**Numeric overflow** means a result cannot be represented in the chosen numeric type. **Backpressure/overload** means the system cannot keep up with incoming data using current resources. Both can happen together, yet require separate remedies:

- Adding RAM or workers **does not make `long` wider**.
- Switching to `BigInteger` overcomes representation limits, but **increases CPU, heap, serialization, and checkpoint overhead**.
- Narrowing windows or splitting groups can reduce partial totals, but is valid only if it does not break the ability to compute the required overall aggregate.

## 11. Testing and Monitoring

### 11.1. Boundary Test Suite

| Scenario | Expected Outcome |
| --- | --- |
| `int × int` exceeding 32 bits but fitting in `long` | Widen before multiplying; exact result |
| `Long.MAX_VALUE + 1` | `Math.addExact` throws `ArithmeticException` |
| `Long.MIN_VALUE - 1` | `Math.subtractExact` detects overflow |
| `-Long.MIN_VALUE` | `Math.negateExact` detects overflow |
| `Math.toIntExact(3_000_000_000L)` | Throws `ArithmeticException` |
| Digit string exceeding `long` domain | `QUANTITY_OUT_OF_RANGE`/`PRICE_OUT_OF_RANGE` |
| String `"abc"` | `INVALID_*_FORMAT` |
| `quantity=0` or negative in SALE | `INVALID_QUANTITY` |
| `quantity × unitPrice` exceeds `long` | `AMOUNT_OVERFLOW`, not added to revenue |
| Individual line amounts fit in `long`, group sum overflows | `AGGREGATE_OVERFLOW` or use `BigInteger` |
| Convert `"12.34"` to cents | Returns 1234 minor units |
| Convert `"12.345"` to cents without rounding | Throws `ArithmeticException` |
| `Double.NaN`, `Infinity` | Rejected when contract requires finite values |
| Epoch seconds misread as millis | Test catches wrong unit and date |
| `Duration` exceeding `long millis` range | No silent cast; error raised on conversion |
| Exact replay | Money not added a second time |
| Two workers both process same event | Sink/idempotency prevents double counting |
| Aggregate overflow on one partition | Incomplete/invalid total not published |

### 11.2. Reconciliation Invariants

For the illustrative batch:

\[
10 = 3_{\mathrm{accepted}}+1_{\mathrm{duplicate}}+6_{\mathrm{quarantined}}
\]

If there are range-filtered or pending classes, include those groups so partitioning remains **exhaustive and non-overlapping**. Also:

\[
\sum_{\mathrm{accepted}}(\mathrm{quantity}\times\mathrm{unitPrice})
=\sum_{\mathrm{SKU}}\mathrm{amountBySku}
=\mathrm{grandTotal}
\]

This reconciles **over the accepted set**; it does not prove all source events were processed if data remains in quarantine or has not yet arrived.

### 11.3. Operational Metrics

| Metric | Meaning |
| --- | --- |
| `parse_error_count_by_field` | Frequency of bad formats or missing values |
| `out_of_range_count` | Data exceeding chosen type's domain |
| `line_amount_overflow_count` | Records whose multiplication overflowed |
| `aggregate_overflow_count` | Groups/batches/windows unable to aggregate in current type |
| `checked_arithmetic_failure_count` | Total failed exact arithmetic checks |
| `quarantine_count`, `quarantine_oldest_age` | Erroneous data awaiting handling |
| `duplicate_count`, `reconciliation_mismatch_count` | Impact of replays and completeness |
| `window_lag`, `event_to_publish_latency` | Timeliness of reports over time |
| `cpu`, `heap`, `state_bytes`, `checkpoint_duration` | Overhead from wider numeric types and state |
| `schema_version`, `currency`, `numeric_unit` | Tracing causes of numeric domain shifts |

Do not put monetary amounts or sensitive IDs into high-cardinality metric labels. Store error reasons and references in access-controlled locations.

## 12. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Assigning the result to `long` is enough to avoid overflow." | `int * int` can overflow prior to assignment. |
| "Java automatically throws an error when `int` or `long` addition overflows." | Primitive ops typically wrap around; use `Math.*Exact`. |
| "`LongStream.sum()` definitely checks overflow." | No; use exact reduce or wider types. |
| "If every record is valid, the group sum will never overflow." | Summing many valid values can exceed `long`. |
| "`Math.addExact(a * b,c)` checks the multiplication too." | No; `a*b` runs first, use `multiplyExact`. |
| "`BigInteger.longValue()` always returns the right result." | It can truncate bits; use `longValueExact()`. |
| "Using `double` is accurate enough for money." | Binary floating point can round; use decimals or minor units. |
| "`new BigDecimal(0.1)` represents decimal 0.1 accurately." | It takes the binary value of `double`; use `"0.1"` string when possible. |
| "Switching to `BigDecimal` eliminates needing a rounding policy." | Division/scale changes still need rounding rules when not exact. |
| "Timestamps are `long`, so units can't be confused." | Epoch seconds/millis/micros are different units. |
| "`Duration.toMillis()` can't overflow." | It can throw `ArithmeticException` for very large durations. |
| "Retrying fixes `Long.parseLong` out-of-range failures." | No; fix the type/value per contract. |
| "If each worker sums accurately, system-wide fan-in is accurate." | Summing partitions can overflow or double-count. |
| "Adding RAM lets `long` totals hold bigger numbers." | Bit limits of a fixed-width type do not change. |

## 13. Self-Check

### Questions

1. Why can `long total = quantity * price;` be wrong if both `quantity` and `price` are `int`?
2. With `quantity=50_000` and `price=50_000`, what is the exact VND result? Which Java API both computes it accurately and detects `long`-level overflow?
3. `Long.parseLong("9223372036854775808")` and `Long.parseLong("abc")` both throw `NumberFormatException`. How do you distinguish the business error codes?
4. When should you use `Math.addExact`, and when `BigInteger`?
5. Both line amounts fit in `long`, yet their sum exceeds `Long.MAX_VALUE`. Should the second record be quarantined as invalid data?
6. A pipeline has negative refunds and positive revenue. Why might checked addition depend on evaluation order even when the final mathematical sum fits in `long`?
7. Why shouldn't `BigInteger.longValue()` be used to pass a total into a downstream API expecting `long`?
8. What happens when converting `"12.345"` major currency units into minor units with two decimal digits and **no rounding allowed**?
9. A numeric timestamp `1_762_000_000` is described by the producer as epoch seconds. Should you use `Instant.ofEpochSecond` or `ofEpochMilli`? If converting to milliseconds, what operation is needed?
10. Event time 10:04 arrives at 10:08. Is it automatically invalid or duplicate? What must be specified for the 10:00–10:05 window?
11. A pipeline receives 10 records: 3 accepted, 1 duplicate, 5 quarantined. Does reconciliation pass?
12. Why must overflow be checked during **fan-in of totals from multiple workers** as well?
13. When a statistics table has a `count` exceeding `int` yet fitting in `long`, how should the conversion boundary be handled?

### Suggested Answers

1. Two `int` operands are multiplied as `int` before assignment; once the product overflows, assigning to `long` cannot repair it.
2. **2,500,000,000 VND**; use `Math.multiplyExact((long) quantity, price)`.
3. Define an explicit grammar to check **syntax errors**, then parse and catch **out-of-range** errors, emitting distinct codes.
4. Use `Math.addExact` when the contract restricts sums to `long` and overflow must halt; use `BigInteger` when valid sums may exceed `long` or you need order-independent results across large positive/negative values.
5. **Do not blame the second record.** It is an **aggregator domain failure**; use a wider type or halt publication per contract.
6. Because intermediate sums in one order can exceed `long` bounds before cancelling out; use `BigInteger` in the merge step to avoid order dependence.
7. Because it can truncate bits; `longValueExact()` checks the range and fails if unrepresentable.
8. An exact conversion such as `toBigIntegerExact()` **throws `ArithmeticException`**; round only when policy explicitly permits.
9. Use `Instant.ofEpochSecond`. If converting to millis, use `Math.multiplyExact(seconds,1000L)` and verify unit consistency.
10. **No.** It can be a valid late-arriving event; specify event time, watermark, allowed lateness, result updates, and dedup.
11. **Does not pass:** 3 + 1 + 5 = 9, leaving one record unaccounted for.
12. Because summing across partitions can exceed `long` even when each partition is small; you must also prevent duplicate merging on retries.
13. Keep `long` across stages if downstream supports it; if forced to narrow to `int`, use `Math.toIntExact` and handle range errors instead of casting.

## Key Takeaways

- **Overflow can happen before assignment**, at parse/cast boundaries, in per-row multiplication, or in group sums.
- **`Math.*Exact` detects overflow**, but **does not guarantee** correct units, business types, unique keys, or data completeness.
- **`BigInteger` and `BigDecimal`** represent large integers and decimals accurately per contract, at the expense of resource overhead and downstream schema alignment.
- **`double` is unsuitable as an exact representation of money**; floating-point arithmetic also brings `Infinity`/`NaN` and rounding drift.
- **Epoch seconds, milliseconds, and local times** require explicit units/timezones; `Duration` also has bounds when converted to integer primitives.
- **Aggregate only validated and deduplicated events**; reconcile all branches, halt publication on aggregate overflow, and use versioning/idempotency when writing results.
- In **batch, streaming, and distributed processing**, control overflow across partial aggregates, fan-in, state, windows, retries, checkpoints, and sinks.

In **DATA_PROCESSING**, a pipeline is truly correct only when **normalization, filtering, transformation, joining, grouping, and aggregation** preserve **numeric and temporal meaning** from source to output. Verify **types, value domains, units, intermediate operations, and final aggregations** before optimizing throughput or publishing metrics.
