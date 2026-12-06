# Choosing Numeric Types by Value Domain and Precision

## 1. Why Is Choosing a Numeric Type a Data Contract Decision?

In the **DATA_PROCESSING** module, data flows through reading, normalization, filtering, transformation, joining, grouping, and aggregation steps using Java Collections, the Stream API, or distributed batch/streaming systems. Every step can change the required **value domain** or **precision**: a small `quantity` field when read can become a huge total quantity; a `unitPrice` with two decimal digits might be multiplied by quantity, have a discount rate applied, and be summed across millions of rows; a timestamp might start in milliseconds while another input uses microseconds.

If an unsuitable type is chosen, the program can **compile and run normally yet produce incorrect numbers**:

- `int` or `long` overflows when sums or products exceed their limits.
- `double` cannot accurately represent many decimal numbers such as `0.1`, causing comparisons and monetary totals to drift.
- Casting `BigDecimal` to `double` loses precision even when the original value was exact.
- Monetary values recorded in cents are mistakenly interpreted as major currency units.
- Epoch seconds are misread as epoch milliseconds, or timestamps are converted using the wrong timezone.
- Row-level rounding rules differ from total-level rounding rules, making reports impossible to reconcile.
- Grouping keys `BigDecimal("1.0")` and `BigDecimal("1.00")` can split into two separate groups if `equals/hashCode` is used directly.

**The goal of this lesson** is to choose types based on *business meaning, value domain, precision requirements, operations, and total record volume to be processed* — not merely based on the minimum/maximum values in a sample input.

After this lesson, learners can:

1. Distinguish integers, binary floating-point numbers, and exact decimal numbers in Java.
2. Calculate the required value domain for individual fields and for addition/multiplication/aggregation operations.
3. Use `Math.addExact`, `Math.multiplyExact`, `BigInteger`, and `BigDecimal` to control overflow.
4. Design `scale`, `precision`, `RoundingMode`, and numeric comparison rules according to a contract.
5. Convert data from CSV/JSON/JDBC without accidentally losing information.
6. Choose how to store points in time and durations with `Instant`, `Duration`, `LocalDate`, and the proper epoch units.
7. Aggregate with the Stream API, batch, and streaming with arithmetic testing, versioning, and reconciliation.

## 2. Four Questions Before Choosing a Numeric Type

An `amount` or `count` field is not fully defined by its name alone.

| Question | Example Answer | Impact |
| --- | --- | --- |
| **What domain do values belong to?** | `quantity` is a positive integer 1–1,000,000 | Can use `int` per row |
| **What level of precision is needed?** | USD amounts accurate to 0.01 USD | Use decimal or integer cents |
| **What operations will be performed?** | Multiply price by quantity and sum millions of rows | Result type may need to be larger/more precise than source type |
| **What is the meaning of units and time?** | Price is in USD, timestamp is UTC epoch millis | Must document units, not just Java type |

A good choice must satisfy **all four** questions. If a field is always an integer but the sum can become very large, you can still use `int` for the source field and `long` or `BigInteger` for the accumulator.

### 2.1. What Should a Numeric Field Contract Include?

Example for the `unitPrice` field:

~~~text
Name: unitPrice
Meaning: unit price of one product, excluding tax/fees
Business type: exact decimal
Domain: 0.00 .. 99999999.99
Currency: USD (example supports USD only)
Scale: 2; data with more than 2 significant fractional digits -> error
Source representation: decimal string, no intermediate floating point
Null: not accepted
Rounding: no rounding on parse; tax calculation has its own rules
~~~

For `quantity`, you must confirm whether 0, negative numbers, or returned goods are allowed, or only positive integer order quantities. For `temperature`, you must specify the unit °C, accepted range, device error margin, and whether `NaN` is accepted.

**Null does not default to 0.** A missing monetary field means "unknown" or a source error; automatically replacing it with `0` can allow erroneous data into reports undetected.

## 3. Numeric Types in Java: Initial Selection

| Type | Domain / Precision | Common Use Cases | Risks |
| --- | --- | --- | --- |
| `byte` | 8-bit signed integer: −128 to 127 | Binary protocols, raw data bytes, small flags | Easy to overflow; not an "unsigned byte" |
| `short` | 16-bit signed integer: −32,768 to 32,767 | Legacy protocols, small bounded data | Hard to scale up, poorly suited for aggregation |
| `int` | 32-bit signed integer: −2³¹ to 2³¹−1 | Per-row quantities, indices within allowed bounds | Addition/multiplication can exceed 2,147,483,647 |
| `long` | 64-bit signed integer: −2⁶³ to 2⁶³−1 | Large counters, integer cents, epoch timestamps with stated unit | Still has limits and can overflow |
| `BigInteger` | Arbitrary-length integer limited by memory/execution budget | Extremely large counts, huge integer IDs, integer products | Higher CPU/RAM cost; must bound input |
| `float` | IEEE 754 binary32, ~6–7 useful significant decimal digits | Measurements tolerating error and needing memory optimization | Binary rounding error, `NaN`, infinity |
| `double` | IEEE 754 binary64, ~15–16 useful significant decimal digits | Measurements, statistical analysis tolerating error | Not exact for decimals, addition depends on order |
| `BigDecimal` | Decimal with `unscaledValue × 10^{-scale}` and representation-dependent precision | Prices, money, rates requiring exact decimal rules | Needs scale/rounding policy, higher overhead than primitives |

In Java, integer types `int` and `long` are signed. Some APIs support unsigned operations on bit patterns, but that does not turn `long` into a general-purpose unsigned integer value across all business arithmetic.

### 3.1. Quick Selection Rule

~~~mermaid
flowchart TD
    A["Determine domain and units"] --> B{"Has fractional part?"}
    B -->|No| C{"Fits in int even during computation?"}
    C -->|Yes| D["int; use long for large sums when needed"]
    C -->|No| E{"Fits in long during sum/multiply?"}
    E -->|Yes| F["long + overflow check"]
    E -->|No| G["BigInteger / batch partitioning design"]
    B -->|Yes| H{"Need exact decimal?"}
    H -->|Yes| I["BigDecimal or minor units in long"]
    H -->|No| J["double/float + documented error tolerance/stability"]
    I --> K["Define scale, rounding, currency"]
    J --> L["Check NaN, infinity, error margin"]
~~~

The decision tree is a technical guide, not a substitute for a contract. A temperature measurement may be stored as an **integer in milli-degrees** if the device and API guarantee the unit and measurement range; conversely, a simulation calculation may use `double` when approximation error is acceptable.

## 4. Field Value Domain Differs from Operation Value Domain

A type suitable for an input value is not necessarily suitable for transformation or aggregation results.

### 4.1. Addition and Multiplication Can Overflow Before Assignment to a Wider Type

~~~java
int a = 1_500_000_000;
int b = 1_000_000_000;

long wrong = a + b;          // Addition happens in int before assigning to long.
long correct = (long) a + b; // 2_500_000_000L
~~~

In Java, `int + int` produces an `int` result. On overflow, standard integer arithmetic **wraps** according to bit width; it does not throw an exception automatically.

Similarly:

~~~java
int quantity = 100_000;
int unitPriceCents = 100_000;

long wrong = quantity * unitPriceCents;          // int multiplication before assignment.
long correct = (long) quantity * unitPriceCents; // 10_000_000_000L
~~~

### 4.2. Checking Overflow Proactively

~~~java
public class ExactArithmeticExample {
    public static void main(String[] args) {
        try {
            int count = Math.addExact(
                Integer.MAX_VALUE, 1
            );
            System.out.println(count);
        } catch (ArithmeticException ex) {
            System.out.println("COUNT_OVERFLOW");
        }

        long subtotalCents = Math.multiplyExact(
            100_000L, 100_000L
        );
        System.out.println(subtotalCents); // 10000000000

        long totalCents = Math.addExact(
            subtotalCents, 250L
        );
        System.out.println(totalCents); // 10000000250
    }
}
~~~

`Math.addExact`, `subtractExact`, `multiplyExact`, `toIntExact`, and corresponding exact operations turn overflow errors into exceptions that must be handled. `LongStream.sum()` or ordinary `+` on `long` **does not automatically guarantee overflow detection**.

If business requirements allow values exceeding `long`, choose `BigInteger` or `BigDecimal` depending on whether there is a fractional part:

~~~java
import java.math.BigInteger;

BigInteger total = new BigInteger("9223372036854775807")
    .add(BigInteger.ONE);

System.out.println(total); // 9223372036854775808
~~~

**Do not switch to `double` just because an integer is too large.** `double` does not accurately represent all large integers; every integer with absolute value at most \(2^{53}\) can be represented exactly, but integers larger than this do not all have an exact representation.

### 4.3. Calculating Bounds Based on Record Count

If one row has `quantity <= 1_000_000` and a batch has up to 100 million rows, the total quantity can reach:

\[
10^6 \times 10^8 = 10^{14},
\]

which exceeds `int` but still fits in `long`. If there is no limit on row count or data may be accumulated over many years, you must plan for the **cumulative total's domain**, or use bigint with resource bounds.

When widening a type at the input, you must update the **serializer, database column, schema contract, comparator, and consumer** simultaneously, not just change the word `int` to `long` in Java code.

## 5. Why Are float and double Unsuitable for Exact Money Calculations?

`float` and `double` use binary representation. Many decimal fractions cannot be represented exactly in a finite number of bits.

~~~java
public class FloatingPointExample {
    public static void main(String[] args) {
        double result = 0.1 + 0.2;
        System.out.println(result);        // Often prints 0.30000000000000004
        System.out.println(result == 0.3); // false

        System.out.println(Double.isFinite(result)); // true
        System.out.println(Double.isNaN(Double.NaN)); // true
        System.out.println(Double.isInfinite(
            Double.POSITIVE_INFINITY)); // true
    }
}
~~~

This does not mean `double` is always bad. It is appropriate when data consists of **measurements with error margins**, scientific computations, modeling, or statistical analysis with defined tolerances and numerical stability tests.

### 5.1. Special Values

Floating-point values can include:

- `NaN`: result is not a number under floating-point semantics.
- `+Infinity`, `-Infinity`: infinite values.
- `+0.0` and `-0.0`: compare equal with `==`, but differ in bit pattern and some related operations.
- Subnormal numbers: very small values with reduced effective precision.

Example:

~~~java
double x = Double.parseDouble("NaN");

if (!Double.isFinite(x)) {
    throw new IllegalArgumentException("Non-finite metric");
}
~~~

Do not pass `NaN` or infinity into dashboards, grouping keys, or aggregations by default. `Double.NaN == Double.NaN` is `false` under the `==` operator, whereas wrapper classes and comparators have their own rules; this can cause unexpected behavior in `HashMap`, `TreeMap`, `sorted`, or `max`.

### 5.2. Rounding Error and Associativity

In real arithmetic:

\[
(a+b)+c=a+(b+c).
\]

With floating-point arithmetic that rounds, **these two expressions can yield different results**. Example with `double`:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
~~~

In parallel/distributed processing, data combined in different orders can lead to different rounding errors. Some floating-point summation methods use error compensation techniques, but they **do not turn the result into an exact decimal** or guarantee invariance across all evaluation orders.

If scientific results allow approximation error, state the absolute/relative tolerance, number of significant digits, and reproducibility rules explicitly. If revenue must be exact to the cent, prefer `BigDecimal` or integer cents.

## 6. BigDecimal: Decimal Representation and Scale Rules

`BigDecimal` stores a decimal number as an **unscaled integer coefficient** and a `scale`. For `12.50`, this can be conceptualized as:

\[
12.50 = 1250 \times 10^{-2}.
\]

`precision` is the number of significant digits in the decimal coefficient; `scale` describes the number of digits to the right of the decimal point (which can be negative). They are **not synonymous**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public class DecimalBasics {
    public static void main(String[] args) {
        BigDecimal amount = new BigDecimal("12.50");

        System.out.println(amount.scale());     // 2
        System.out.println(amount.precision()); // 4

        BigDecimal a = new BigDecimal("1.0");
        BigDecimal b = new BigDecimal("1.00");

        System.out.println(a.equals(b));             // false
        System.out.println(a.compareTo(b) == 0);     // true

        BigDecimal rounded = new BigDecimal("1.235")
            .setScale(2, RoundingMode.HALF_UP);
        System.out.println(rounded); // 1.24
    }
}
~~~

### 6.1. Constructing BigDecimal from Exact Strings

**Recommended:**

~~~java
BigDecimal price = new BigDecimal("19.90");
BigDecimal quantity = BigDecimal.valueOf(3);
BigDecimal subtotal = price.multiply(quantity); // 59.70
~~~

**Avoid when you want the exact original decimal:**

~~~java
BigDecimal inexact = new BigDecimal(0.1);
// Value represents the exact binary approximation of double 0.1.
~~~

`BigDecimal.valueOf(0.1)` usually produces `0.1` because it uses the decimal representation from `Double.toString`, but it **does not recover original decimal data** if precision was already lost in an earlier `double` step. The safe approach is to parse **directly from the decimal token string** or from an exact decimal type supported by the source library.

### 6.2. equals Differs from compareTo: Impact on Grouping and Dedup

~~~java
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.Set;

Set<BigDecimal> values = new HashSet<>();
values.add(new BigDecimal("1.0"));
values.add(new BigDecimal("1.00"));

System.out.println(values.size()); // 2
~~~

The two elements have equal numeric value but different scales. Because `HashSet` uses `equals/hashCode`, they are treated as two distinct elements. `Collectors.groupingBy(p -> p.amount())` can also create two different groups for the same reason.

If the contract requires treating `1.0` and `1.00` as the same monetary value, normalize the scale before creating the key, for example `setScale(2, RoundingMode.UNNECESSARY)` when the value can be represented with two decimal places **without rounding**.

Do not apply `stripTrailingZeros()` blindly to all data without considering the consequences: this method can return a negative `scale` (for example, exponential notation), affecting serialization and equality if handled inconsistently. **Canonicalization rules must be explicitly published per field.**

### 6.3. Distinguishing Input Acceptance Policy from Rounding

Suppose a system accepts money with two decimal digits:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

static BigDecimal exactCents(String text) {
    BigDecimal value = new BigDecimal(text);
    return value.setScale(2, RoundingMode.UNNECESSARY);
}
~~~

This function accepts `"12.5"` and normalizes it to `12.50`; it also accepts `"12.500"` because the value can be represented at scale 2 without rounding. However, it **rejects** `"12.501"` because that would discard arithmetic information.

If the source contract requires **exact syntax of two decimal digits** (not merely a value representable with two digits), validate the syntax before parsing. Those are two different policies.

### 6.4. RoundingMode and When to Round

| Mode | Short Meaning | When to Use |
| --- | --- | --- |
| `UNNECESSARY` | No loss of significant digits allowed | Validate data requiring exactness |
| `HALF_UP` | At midpoint, round away from 0 | Specific financial/display rules |
| `HALF_EVEN` | At midpoint, pick even last digit | Reduce bias under repeated rounding in appropriate contexts |
| `DOWN` | Truncate excess toward 0 | Only when specified by contract |
| `UP` | Round away from 0 when fractional part exists | Only when specified by contract |
| `FLOOR` / `CEILING` | Toward −∞ / +∞ | Note difference for negative values |

Choosing the mode is not enough; **when you round** also matters:

- Round the amount of **each invoice line** and then sum.
- Sum high-precision values and round **once at the invoice total**.
- Compute tax per item group or on the order total.

These rules can produce different results. Do not change the rounding point merely to optimize a pipeline without reconciling against the business contract.

### 6.5. Division and MathContext

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal avg = new BigDecimal("10.00")
    .divide(BigDecimal.valueOf(3), 2, RoundingMode.HALF_UP);

System.out.println(avg); // 3.33
~~~

`BigDecimal.divide(divisor)` without a rounding rule can throw `ArithmeticException` when the quotient has a non-terminating decimal expansion such as `1/3`. Therefore, you need a scale and `RoundingMode`, or a `MathContext` with a published precision.

`MathContext.DECIMAL128` provides 34 decimal digits of precision per context, but it **is not automatically the right monetary policy for every business**. Default `BigDecimal` can compute with unlimited precision within resource limits; non-terminating division still requires a concrete rule.

## 7. Integer Minor Units or BigDecimal for Money?

Both common representations can be exact **if the contract is properly upheld**.

### 7.1. Long Storing Cents

If money always has two decimal digits and total values do not exceed `long`, you can use `long amountCents`:

~~~java
long unitPriceCents = 1_990L;
long quantity = 3L;
long subtotalCents =
    Math.multiplyExact(unitPriceCents, quantity);

System.out.println(subtotalCents); // 5970 (cents)
~~~

Pros: integer addition/multiplication, compact data, and machine-friendly. Cons: every place must know the unit is cents; currencies differ in their minor unit scale; calculating rates, taxes, or currency conversions may still require decimals and rounding.

Do not mechanically choose `long cents` for every currency; some currencies do not use 2 decimal digits, and some domains store decimal prices at a precision finer than the physical currency unit.

### 7.2. BigDecimal Paired with Currency

An explicit model can use `record Money(String currency, BigDecimal amount)`. Addition is only permitted when currencies match; otherwise, an exchange rate with effective timestamp, rate source, and rounding rule is needed.

~~~java
import java.math.BigDecimal;
import java.util.Objects;

record Money(String currency, BigDecimal amount) {
    Money {
        Objects.requireNonNull(currency, "currency");
        Objects.requireNonNull(amount, "amount");
    }

    Money add(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(currency, amount.add(other.amount()));
    }
}
~~~

This example only illustrates currency checking and does **not** yet enforce scale and validity policies. In a revenue pipeline, group by `(customerId, currency)` rather than building a `Map<customerId, BigDecimal>` if inputs contain both USD and EUR.

## 8. Parsing, Validating, and Type Conversion from Data Sources

A CSV source may contain the string `"12.50"`; JSON contains the numeric token `12.50`; JDBC has a `DECIMAL(18,2)` column. The key is **not accidentally passing through a lossy intermediate type**.

| Source | Recommended Reading Approach | What to Check |
| --- | --- | --- |
| CSV / TSV | Parse decimal string into `BigDecimal` | Delimiters, encoding, negative signs, length, source locale |
| JSON | Configure parser to keep decimals as `BigDecimal` or read verbatim decimal token | Do not coerce token into `double` before validation |
| JDBC `DECIMAL` / `NUMERIC` | `ResultSet.getBigDecimal(...)` | Precision, scale, null, and column limits |
| JDBC `BIGINT` | `ResultSet.getLong(...)` and `wasNull()` if nullable | `getLong` returns 0 for SQL NULL if `wasNull()` is not checked |
| Message broker | Decode according to schema version and numeric logical type | Minor/major unit, schema compatibility |
| External service | JSON/OpenAPI/Avro/Protobuf contract | Whether true decimal is supported or `double/float` is being transmitted |

Example when reading JDBC:

~~~java
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;

static BigDecimal readRequiredAmount(ResultSet rs)
        throws SQLException {
    BigDecimal amount = rs.getBigDecimal("amount");
    if (amount == null) {
        throw new IllegalArgumentException("Missing amount");
    }
    return amount;
}
~~~

**Do not name a type "NUMBER" and guess the unit.** The contract must state whether it is integer cents, decimal USD, a percentage in `0..100`, or a ratio in `0..1`. For example, `discountRate=15` could mean 15% or 15x depending on the contract; getting the unit wrong causes far greater error than any rounding discrepancy.

### 8.1. Inputs with Excessive Digits or Huge Exponents

`BigDecimal` supports high-precision decimal values; that does not mean every input string is safe to parse and process unboundedly. A value like `1e1000000` or a string of millions of digits can exhaust resources during formatting, multiplication, division, or storage.

You should enforce limits on:

- Token/string length before parsing.
- Allowed precision, scale, and exponent according to schema.
- Minimum/maximum values and number of accumulated operations.
- Batch size, timeouts, and producer/consumer memory.
- Metrics `invalid_numeric_count`, `overflow_count`, `precision_rejected_count`.

Parse errors should go to a `REJECTED/QUARANTINE` branch per data policy; infrastructure overload errors must be distinguished so appropriate retry, backpressure, or halt mechanisms apply.

## 9. Java 17 Example: From Source Fields to Accurate Aggregation

Problem: the source sends **`unitPrice` as a decimal string**, **`quantity` as an integer**, and **`eventTime` as ISO-8601 UTC**. Each row is a transaction already deduplicated by `eventId` in a prior step. We need to compute `lineTotal` and group by **`(customerId, currency, businessDate)`**, using a published business timezone.

Contract for the example:

- Accept `USD` only; non-negative unit price, exactly representable at scale 2.
- `quantity` is a positive integer up to `Integer.MAX_VALUE`.
- `eventId` and `customerId` are non-blank.
- `eventTime` is ISO-8601 UTC and parseable as `Instant`.
- `lineTotal` is `unitPrice × quantity`, before tax/fees/discounts.
- Result counts each deduplicated record exactly once.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class AccurateAggregationExample {

    record RawSale(
        String eventId, String customerId, String currency,
        String unitPriceText, long quantity, String eventTimeText
    ) {}

    record Sale(
        String eventId, String customerId, String currency,
        BigDecimal unitPrice, int quantity, Instant eventTime
    ) {
        BigDecimal lineTotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    record GroupKey(
        String customerId, String currency, LocalDate businessDate
    ) {}

    record Summary(long count, BigDecimal total) {
        Summary combine(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total())
            );
        }
    }

    static String required(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.isBlank()) {
            throw new IllegalArgumentException("Missing " + field);
        }
        return value;
    }

    static Sale parse(RawSale raw) {
        Objects.requireNonNull(raw, "raw");
        String eventId = required(raw.eventId(), "eventId");
        String customerId = required(raw.customerId(), "customerId");
        String currency = required(raw.currency(), "currency");
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Only USD is supported");
        }
        if (raw.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        int quantity = Math.toIntExact(raw.quantity());

        BigDecimal price = new BigDecimal(
            required(raw.unitPriceText(), "unitPriceText")
        ).setScale(2, RoundingMode.UNNECESSARY);
        if (price.signum() < 0) {
            throw new IllegalArgumentException("Negative unitPrice");
        }

        Instant eventTime = Instant.parse(
            required(raw.eventTimeText(), "eventTimeText")
        );
        return new Sale(
            eventId, customerId, currency, price, quantity, eventTime
        );
    }

    static Map<GroupKey, Summary> aggregate(
            List<Sale> sales, ZoneId businessZone) {
        return sales.stream().collect(Collectors.toMap(
            sale -> new GroupKey(
                sale.customerId(),
                sale.currency(),
                sale.eventTime().atZone(businessZone).toLocalDate()
            ),
            sale -> new Summary(1L, sale.lineTotal()),
            Summary::combine
        ));
    }

    public static void main(String[] args) {
        List<RawSale> raw = List.of(
            new RawSale("e-1", "c-1", "USD", "19.90", 2,
                "2026-11-30T17:30:00Z"),
            new RawSale("e-2", "c-1", "USD", "7.25", 1,
                "2026-11-30T18:00:00Z"),
            new RawSale("e-3", "c-2", "USD", "5.00", 3,
                "2026-11-30T19:00:00Z")
        );

        List<Sale> sales = raw.stream()
            .map(AccurateAggregationExample::parse)
            .toList();

        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Map<GroupKey, Summary> totals = aggregate(sales, zone);

        System.out.println(totals.get(
            new GroupKey("c-1", "USD", LocalDate.of(2026, 12, 1))
        )); // Summary[count=2, total=47.05]

        System.out.println(totals.get(
            new GroupKey("c-2", "USD", LocalDate.of(2026, 12, 1))
        )); // Summary[count=1, total=15.00]

        BigDecimal grandTotal = totals.values().stream()
            .map(Summary::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        System.out.println(grandTotal); // 62.05
    }
}
~~~

### 9.1. Key Takeaways

1. **No `double` intermediate:** prices are read from string to `BigDecimal`; multiplying by quantity introduces no binary floating-point error.
2. **No silent rounding:** `setScale(2, UNNECESSARY)` rejects prices that cannot be represented exactly with two decimal digits.
3. **Quantity check:** `Math.toIntExact` prevents overly large `long` values from being silently narrowed.
4. **Timezone:** `Instant` is converted to `LocalDate` in `Asia/Ho_Chi_Minh`; the same event can fall on a different date in UTC.
5. **Group key:** the result includes both `currency` and `businessDate`; currencies or dates are never mixed.
6. **Aggregation:** `Summary.combine` sums count using `Math.addExact` and sums total using `BigDecimal`, suitable for partial per-group computation.
7. **Dedup not included:** the example assumes `eventId` is already deduplicated; broker replay requires a separate idempotency mechanism to avoid double-counting.
8. **Memory bounds:** `toList()` holds sales in RAM, and `toMap` holds summaries proportional to key count. For large sources, read in batches/cursors or use a distributed state store/aggregation.

In real systems, `BigDecimal` does not automatically enforce max precision or max amount; the validation layer must check schema and business bounds. When record volume is very large, distinguish **memory for input rows** from **O(K) memory for the number of groups**.

## 10. Integer and Decimal Aggregation in the Stream API

### 10.1. Counting and Summing Quantities

If `quantity` is `int`, `mapToInt(...).sum()` can overflow if the sum exceeds `int`. One approach is to widen each value to `long` before summing:

~~~java
long totalQuantity = sales.stream()
    .mapToLong(Sale::quantity)
    .sum();
~~~

However, a sum in `long` can also overflow. If you must **detect** overflow, use:

~~~java
long checkedTotalQuantity = sales.stream()
    .mapToLong(Sale::quantity)
    .reduce(0L, Math::addExact);
~~~

For huge sets with no bound suitable for `long`, you can aggregate with `BigInteger` after establishing a resource budget.

### 10.2. Grouped SUM with BigDecimal

~~~java
Map<String, BigDecimal> totalByCustomer = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Sale::lineTotal,
            BigDecimal::add
        )
    ));
~~~

This snippet is **only safe if all sales share the same currency and time scope** or if that is truly the reporting contract. The full example in section 9 groups by all three dimensions to avoid mixing them.

### 10.3. Correct Average Across Multiple Partitions

If one worker processes 2 orders totaling 10.00 USD and another processes 8 orders totaling 160.00 USD, the true average is:

\[
\frac{10.00+160.00}{2+8}=17.00\ \mathrm{USD}.
\]

Do not take an unweighted average of the two local averages:

\[
\frac{(10/2)+(160/8)}{2}=12.50,
\]

because the two workers processed different record counts.

To merge, carry **`sum` and `count`** as partial aggregates; only call `divide(..., scale, RoundingMode)` after the final merge step. Rounding the average on each worker before merging can skew the result.

### 10.4. SUM, COUNT, and Other Aggregations Have Different Requirements

| Aggregation | Usable State | What to Check |
| --- | --- | --- |
| `COUNT` | `long` or `BigInteger` | Overflow, retry/duplicate |
| `SUM(amount)` | `BigDecimal` or overflow-checked integer cents | Currency, scale, money source |
| `AVG(amount)` | `(sum, count)`, divide at the end | Scale/rounding of quotient |
| `MIN/MAX` | Candidate value and tie-breaker if returning a record | Null, comparator, currency |
| `Variance` | Numerically stable algorithm and appropriate state | Cancellation error, merge order, error tolerance |
| `DISTINCT COUNT` | Exact set or approximate sketch | High cardinality, hash collisions, error margin if approximate |
| `Top-K` | Per-key summary + selection algorithm | Do not confuse input top-K with post-aggregation top-K |

Collectors can retain a lot of state when key cardinality is high; picking the right numeric type does not by itself solve high cardinality or hot-key issues.

## 11. Numbers and Time: Do Not Confuse Timestamps with Durations or Units

In the **Numbers and Time** chapter, numeric type selection is also directly tied to temporal data.

### 11.1. Instant, LocalDate, Duration, and Epoch

| Meaning | Recommended Java Type | Notes |
| --- | --- | --- |
| Point on the timeline | `Instant` | UTC instant independent of display timezone |
| Business date | `LocalDate` + `ZoneId` rule | Do not derive local date from UTC if reporting by region |
| Local date-time without zone | `LocalDateTime` | Does not uniquely identify a single instant during DST |
| Elapsed time duration | `Duration` | Distinguish duration from calendar period |
| Calendar period | `Period` | A month does not have a fixed number of seconds |
| Unix epoch seconds/millis | `long` with explicit unit name | Wrong units can yield a completely different date |

Example:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.LocalDate;

long epochSeconds = 1_764_548_200L; // Sample data only.
Instant fromSeconds = Instant.ofEpochSecond(epochSeconds);
Instant fromMillis = Instant.ofEpochMilli(epochSeconds);

// Two different results because the units differ.
System.out.println(fromSeconds);
System.out.println(fromMillis);

Instant eventTime = Instant.parse("2026-11-30T17:30:00Z");
LocalDate localDay = eventTime
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
System.out.println(localDay); // 2026-12-01
~~~

Some systems transmit timestamps in **microseconds** or **nanoseconds**; do not blindly use `ofEpochMilli` without knowing the unit. `Instant` stores seconds and a nanosecond component; converting from epoch microseconds/nanoseconds requires splitting quotient/remainder properly, handling negative values, and checking domain bounds.

### 11.2. Timestamp Precision and Late-Arriving Data

- Databases may store timestamps to the microsecond, while some sources provide milliseconds or seconds.
- Rounding/truncating timestamps can cause two distinct events to share the same timestamp, affecting dedup, latest selection, and temporal joins.
- Event time comparisons must publish their unit and tie-breaker rules.
- Windows `[10:00,10:05)` use an inclusive left bound and exclusive right bound; handle timestamps at the right boundary accurately.
- In streaming, **event time** differs from **processing time**; watermarks and late-event policies cannot be replaced by `Instant.now()`.

If data has both `eventTime` and `ingestTime`, keep the two fields separate. Do not subtract epochs and call the result a duration unless units have been properly converted.

### 11.3. Duration Instead of Ambiguous Subtraction

~~~java
import java.time.Duration;
import java.time.Instant;

Instant started = Instant.parse("2026-11-29T09:00:00Z");
Instant finished = Instant.parse("2026-11-29T09:01:30Z");

Duration elapsed = Duration.between(started, finished);
System.out.println(elapsed.toSeconds()); // 90
~~~

`Duration.between` represents the actual elapsed time between two instants; a calendar span such as "add one month" must be handled using appropriate calendar/zone logic, never assumed to be 30 days or 2,592,000 seconds.

## 12. Batch, Streaming, and Reproducibility of Numeric Computations

### 12.1. Batch: Fixing Scope and Checking Totals

For batch jobs from files or queries, you need a snapshot/manifest and clear error records. If a parser changes how decimals are read or a schema changes from cents to major units, results must be **reconciled before marking complete**.

A possible pipeline flow:

~~~mermaid
flowchart LR
    A["Source: CSV / JDBC / Collection / Event"] --> B["Parse + verify units"]
    B --> C["Validate range/scale/null"]
    C --> D["Normalize numeric + eventTime"]
    D --> E["Dedup + business rules"]
    E --> F["Map: BigDecimal / checked integer"]
    F --> G["Group + aggregate"]
    G --> H["Reconcile + sink"]
    C --> X["Quarantine + reason"]
    F --> X
~~~

Metrics to track:

- `records_read`, `invalid_numeric`, `records_deduplicated`, `records_aggregated`.
- `min_value`, `max_value`, `out_of_range_count`, `overflow_count`.
- `scale_rejected_count`, `rounding_applied_count`, `non_finite_count`.
- `total_amount_by_currency`, `count_by_group`, `sum_partial_vs_global`.
- `timestamp_unit_errors`, `late_event_count`, `schemaVersion`, `numericPolicyVersion`.

For money, verify the identity `sum(lineTotal)` before and after grouping **per currency and across the same valid record set**; store source info and policy version for reproducibility.

### 12.2. Streaming: State, Windows, and Idempotency

In streaming, addition may be applied multiple times for the same event due to retries, rebalances, or replays. Even when `BigDecimal` gives exact arithmetic, **the sum is still wrong if the same transaction is added twice**.

You need to:

1. Use `eventId` or a verified idempotency key to deduplicate within the proper business scope.
2. Normalize units and arithmetic **before updating keyed state**.
3. Store `sum` and `count` per key/window, clearly stating event time and timezone.
4. For corrections/refunds, define state update or retraction operations rather than blindly adding every event.
5. Only checkpoint/commit source offsets once required results are durably written per system guarantees.
6. Manage TTL, allowed lateness, and watermarks so late data is not silently dropped.
7. When precision/rounding policies change, have a state migration, backfill, and number comparison plan.

**`BigDecimal` addition without intermediate rounding** is associative in decimal value for finite operands within resource limits; however, if different workers apply `setScale` or `MathContext` at different times, partial results can diverge. In distributed systems, all workers must agree on **when rounding occurs**.

### 12.3. Float/double in Distributed Processing

When data genuinely requires `double` for measurements, the system should publish:

- Absolute/relative error tolerances and handling of `NaN`/infinity.
- Whether bit-for-bit reproducibility is required or staying within tolerance suffices.
- How sum/average is computed, considering compensated summation and pairwise aggregation.
- Checkpoint rules so retries do not double-add.
- How to compare results after scale-out/repartitioning when addition order changes.

If a problem requires bit-for-bit deterministic results, controlled merge/evaluation order or specialized numerical algorithms are needed; `parallelStream()` does not guarantee that automatically.

### 12.4. Backpressure and Resource Budgets

`BigDecimal`/`BigInteger` can handle large numbers, but resources are not infinite. With inputs containing long strings, huge exponents, or too many groups, CPU/RAM/state can grow sharply. Combine schema limits, field length limits, per-batch record limits, key counts, state size caps, timeouts, and backpressure.

## 13. Common Design Mistakes

**Using `double` for prices and then converting to `BigDecimal`.** Error already exists before conversion and does not disappear.

**Using `int` to hold a total quantity.** Per-row values fit in `int`, but the sum can overflow `int`.

**Multiplying two `int` values and assigning to `long`.** Overflow occurs during `int` multiplication before type widening.

**Forgetting units.** Cents get read as USD, milliseconds as seconds, percentage `15` as factor `15.0` instead of `0.15`.

**Rounding arbitrarily after every operation.** The sum of rounded values can differ from rounding once per contract.

**Grouping by non-canonical BigDecimal.** `1.0` and `1.00` can become two different keys due to `equals/hashCode`.

**Not checking NaN/infinity.** Statistical metrics can become non-finite and corrupt aggregations or sorting.

**Mixing currencies.** Adding USD + EUR has no business meaning without an exchange rate and effective timestamp.

**Treating null as zero.** Unknown data silently turns into an actual number.

**Forgetting duplicates/replays.** Arithmetic is exact, yet the same event is summed multiple times.

**Relying on runtime default timezone.** Different workers may compute different `businessDate` values; use an explicit `ZoneId`.

**Testing only small samples.** Overflow, high cardinality, and unusual scales may appear only in long runs or with malicious input.

## 14. Value Domain and Precision Test Matrix

| Test Case | Input / Scenario | Expected Result |
| --- | --- | --- |
| T01 | `int` addition exceeding `Integer.MAX_VALUE` | `Math.addExact` detects overflow |
| T02 | `int * int` assigned to `long` | Test demonstrates overflow before widening |
| T03 | `(long) int * int` | Exact widened result when fitting in `long` |
| T04 | `long` addition exceeding limit | Use `Math.addExact` or `BigInteger` per contract |
| T05 | `0.1+0.2` with `double` | Do not assume exact equality to `0.3` |
| T06 | `0.10+0.20` with `BigDecimal` | Exact decimal value `0.30` |
| T07 | `new BigDecimal(0.1)` | Shows difference from `new BigDecimal("0.1")` |
| T08 | `BigDecimal("1.0")` and `BigDecimal("1.00")` | `compareTo==0`, `equals==false` |
| T09 | `12.50` and `12.500` with exact scale 2 | Same value `12.50`; separate syntax rule if tested |
| T10 | `12.501` with scale 2 `UNNECESSARY` | Rejected because rounding would be required |
| T11 | `1.235` rounded to scale 2 `HALF_UP` | `1.24` |
| T12 | `1/3` without rounding rule | Raises `ArithmeticException` and illustrates scale/mode choice |
| T13 | `NaN` or infinity from source | Non-finite detected, not put into aggregate by default |
| T14 | Null amount | Quarantine/data error, not silently turned into 0 |
| T15 | USD and EUR in same dataset | Grouped/summed separately by currency |
| T16 | `quantity` too large for `int` | `Math.toIntExact` rejects or `long` chosen per contract |
| T17 | JSON/CSV decimal data | No intermediate `double` |
| T18 | Value with exponent/precision exceeding schema | Bounded, does not cause unbounded resource exhaustion |
| T19 | Epoch seconds misread as millis | Test catches wrong time unit |
| T20 | UTC 17:30 event in Vietnam | `businessDate` is the next day |
| T21 | Late event at window boundary | Assigned by event time; governed by late policy |
| T22 | Sample batch of 3 sales in section 9 | Group c-1 `47.05`, c-2 `15.00`, total `62.05` |
| T23 | Two workers with different record counts | AVG computed from sum/count, not average of averages |
| T24 | Broker replays same eventId | Not double-counted in sum even with exact money type |
| T25 | Different scale/rounding across workers | Policy mismatch detected, no mixed output published |
| T26 | Huge input and many groups | RAM/state/backpressure limits and alerts enforced |

### 14.1. Reconciliation Invariants

For records that passed validation and dedup, within the same currency and scope:

\[
\operatorname{SUM}_{\text{all records}}(\mathrm{lineTotal})
=
\sum_{\text{group}}\operatorname{SUM}_{\text{group}}(\mathrm{lineTotal}).
\]

If each record belongs to exactly one group:

\[
N_{\mathrm{validAfterDedup}}
=
\sum_{\text{group}}\mathrm{count}(\text{group}).
\]

The first identity must be evaluated under the **same rounding policy and decimal representation**. With `double`, floating-point error and execution order may require tolerance checks rather than bitwise equality. If a record is assigned to multiple hopping windows, the count invariant must be based on **record-to-group/window assignments**, not the raw record count.

## 15. Practice Exercise: Revenue and Time from Multiple Sources

A business has the following sources:

- CSV file recording `unitPrice` as a decimal string and `quantity` as an integer.
- JDBC with `discountRate` as a percentage and `amount` of type `DECIMAL(18,2)`.
- Event topic with `eventId`, `eventTimeEpochMillis`, subject to replay on consumer restart.
- Exchange rate table with versions and effective timestamps.

**Requirements:**

1. Design a schema with data type/unit/precision/scale/min-max for every field, including currency and timezone.
2. Choose `int`, `long`, `BigInteger`, `BigDecimal`, or `double` for each field and justify via value domain and subsequent operations.
3. Compute `lineTotal = unitPrice × quantity`; apply `discountRate` per published rate policy; round only at the designated step.
4. Group revenue by `(customerId, currency, businessDate)` with Stream API; sum using `BigDecimal`.
5. Propose how to check overflow for count and quantity; explain why `double` must not be used to "stretch" integer limits.
6. Convert `eventTimeEpochMillis` to `Instant` and business date in `Asia/Ho_Chi_Minh`.
7. Design dedup/idempotency before updating window state; define late-event handling and checkpointing.
8. Write tests for cents unit error, 15% represented as `15` vs `0.15`, null, negative price, `NaN`, excessive precision, and boundary rounding.

**Hint:** keep `BigDecimal` for prices and rates, `int/long` for quantity depending on domain, `long` with `Math.addExact` for counts within committed bounds, and `Instant` for timestamps. For rate multiplication, determine `rate = percent / 100` when stored as percentage points, then specify scale/rounding **at line or order level** per contract. If exchange rates are used, store `exchangeRateId` or snapshot so reruns yield identical results.

### 15.1. Mini Exercise

From the data in section 9:

1. Compute `19.90 × 2 = 39.80`, `7.25 × 1 = 7.25`, `5.00 × 3 = 15.00`.
2. Group by customer/local date and verify c-1 totals 47.05 USD.
3. Verify the grand total is 62.05 USD.
4. Add price `"1.001"`: the parser using `UNNECESSARY` must reject it.
5. Try `"12.500"`: clarify whether policy checks exact numeric value only or also decimal syntax.
6. Change `eventTime` from milliseconds to seconds without renaming the field, then explain the consequences and how schema versioning prevents the bug.

## 16. Pre-Deployment Checklist

- [ ] Every numeric field has a clear unit, value domain, null policy, and precision requirement.
- [ ] Output types for multiplication/addition/aggregation are wide enough with overflow control.
- [ ] Money and decimals requiring exactness do not pass through `float/double` unintentionally.
- [ ] Scale, precision, rounding mode, and **when** to round are explicitly specified.
- [ ] `BigDecimal` is constructed from exact decimal tokens and properly canonicalized before use as a key.
- [ ] `NaN`, infinity, negative values, huge exponents, and null are handled per contract.
- [ ] Different currencies, percentage conventions, or measurement units are never added together.
- [ ] Database columns, JSON schemas, serializers, and Java types agree on value domains.
- [ ] Timestamps declare their epoch unit or ISO-8601 format; `businessDate` uses a fixed timezone.
- [ ] Distributed aggregates retain appropriate sum/count; partial results are not rounded prematurely.
- [ ] Streaming includes dedup, replay/correction handling, window/TTL, checkpointing, and backpressure.
- [ ] Arithmetic boundary cases, monetary total reconciliation, and numeric policy versioning are tested.

**Conclusion:** Choosing the right numeric type is part of the **data contract**, not merely a Java syntax choice. `int/long` fit integers within proven domains, `BigInteger` handles large integer domains, `float/double` serve computations that tolerate approximation error, and `BigDecimal` or integer minor units support exact decimals with explicit scale and rounding rules. In DATA_PROCESSING, reading, conversion, joining, grouping, and aggregation must preserve units, detect overflow, avoid duplicate data, and reconcile across batch, streaming, and distributed systems so results remain verifiable and reproducible.
