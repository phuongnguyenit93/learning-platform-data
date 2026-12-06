# Distinguishing Exact Decimals from Floating-Point Numbers

## 1. Why Can One Correct Addition Still Produce a Wrong Report?

In the **DATA_PROCESSING** module, data passes through reading, normalization, filtering, transformation, grouping, joining, and aggregation, typically using Java Collections, the Stream API, or batch, streaming, and distributed systems. Computations such as summing revenue, computing averages, dividing ratios, comparing price thresholds, or measuring time all depend on **how numbers are represented**.

Consider this Java example:

~~~java
double a = 0.1;
double b = 0.2;

System.out.println(a + b);         // 0.30000000000000004
System.out.println(a + b == 0.3);  // false
~~~

This is not a bug in Java addition. The issue is that decimal values `0.1` and `0.2` **cannot be represented exactly** in the finite binary format used by `double`. Each value is rounded to the nearest representable binary number; addition also rounds according to floating-point arithmetic rules. Accumulating many operations can introduce discrepancies, especially in exact equality checks, monetary balancing checks, or multi-partition aggregations.

Conversely, if the input is a finite decimal and we store its exact decimal representation in `BigDecimal`:

~~~java
import java.math.BigDecimal;

BigDecimal x = new BigDecimal("0.1");
BigDecimal y = new BigDecimal("0.2");

System.out.println(x.add(y).toPlainString()); // 0.3
~~~

That addition yields an **exact decimal result** because `0.1` and `0.2` lie within the finite decimal domain representable by `BigDecimal`.

However, avoid the false conclusion that **BigDecimal is always exact for every operation**: dividing `1 / 3` has no finite decimal representation and requires specifying precision/rounding; moreover, `BigDecimal` is only exact for **values that were entered accurately**. If the source already converted a number to `double` and lost precision, passing it to `BigDecimal` will not automatically restore the original source value.

**Lesson goal:** distinguish numeric types, choose representations per business contract, compute sums and averages safely, and understand the limits during reruns or parallel aggregation.

## 2. Two Fundamentally Different Number Representations

### 2.1. Binary Floating-Point Numbers: float and double

A binary floating-point number consists of a sign, a *significand*, and a base-2 exponent. Under the standard IEEE 754 format:

| Java Type | Significand Precision | Approximate Decimal Precision | Common Uses |
| --- | --- | --- | --- |
| `float` | 24 bits, including implicit bit in normalized numbers | About 6–7 significant digits | High-tolerance measurement data when memory savings matter |
| `double` | 53 bits, including implicit bit in normalized numbers | About 15–17 significant digits | Scientific computing, statistics, approximate analytics |
| `BigDecimal` | Unscaled integer with no fixed bit limit in the object format, plus scale | Depends on input digits and `MathContext` rules | Money, contract-rounded rates, finite decimals needing reconciliation |

A finite binary fraction has the form:

\[
x = \frac{m}{2^n}
\]

subject to magnitude and bit-count bounds of the type. For example, `0.5 = 1/2` and `0.25 = 1/4` can be represented exactly in `double`. Conversely, `0.1 = 1/10` has no finite binary representation because its denominator contains a factor of 5. When stored in `double`, it is approximated by the nearest representable binary number.

~~~java
System.out.println(0.5 + 0.25 == 0.75); // true
System.out.println(0.1 + 0.2 == 0.3);    // false
~~~

**Not every calculation with `double` is wrong**, and **seeing extra digits in an output does not automatically mean the data is corrupted**. Numerical algorithms can use `double` very effectively when acceptable error bounds are defined and numerically stable methods are chosen.

### 2.2. Finite Decimals: BigDecimal

`BigDecimal` represents a number using an **unscaled integer** (*unscaled value*) and a decimal **scale**. Its numeric value is:

\[
value = unscaledValue \times 10^{-scale}
\]

Examples:

| Representation | Unscaled Value | Scale | Value |
| --- | ---: | ---: | --- |
| `new BigDecimal("12.34")` | 1234 | 2 | 12.34 |
| `new BigDecimal("12.340")` | 12340 | 3 | 12.340 |
| `new BigDecimal("1200")` | 1200 | 0 | 1200 |
| `new BigDecimal("1.2E+3")` | 12 | -2 | 1200 |

The two values `12.34` and `12.340` are equal in **numeric value**, yet differ in **scale**. Scale can carry representational meaning for a price, rate, display precision, or schema constraint.

`BigDecimal` supports exact decimal addition, subtraction, and multiplication as long as no precision limit forces rounding. However, results can grow to many digits and consume memory; for non-terminating division like `1/3`, a rounding rule must be specified or division will throw an error.

### 2.3. Integers in Minor Units

An important option for money is **integers of the minor unit** of the currency or business unit:

- 12.34 currency units with 2 decimal digits can be stored as `1234` minor units.
- In a system handling only integer Vietnamese dong with no fractional part, integer dong can be stored directly.
- Never assume every currency has 2 decimal digits; the scale must come from the currency/system contract.

Using `long` offers performance benefits and exact comparisons, but still has a bounded value domain. Large monetary totals or multiplications can **overflow `long`**; use `Math.addExact` / `Math.multiplyExact`, `BigInteger`, or another type fitting the data range.

## 3. Common Pitfalls When Using double

### 3.1. Exact Equality Comparison

~~~java
double computed = 0.1 + 0.2;
boolean exactEquality = computed == 0.3; // false
~~~

For approximate measurements, comparing with a **domain-agreed tolerance** is usually more appropriate:

~~~java
double expected = 0.3;
double actual = 0.1 + 0.2;
double absoluteTolerance = 1e-12;

boolean near = Double.isFinite(actual)
        && Math.abs(actual - expected) <= absoluteTolerance;
~~~

A fixed epsilon does not fit **all value magnitudes**. For very large numbers, you may need a relative tolerance or a combination of absolute and relative tolerance:

\[
|a-b| \le \epsilon_{abs}+\epsilon_{rel}\max(|a|,|b|)
\]

The coefficients must be derived from measurement error bounds or algorithm requirements; never pick an arbitrary number just to make tests pass. For currencies requiring exactness **to the minor unit**, using an exact representation is far better than trying to patch errors with an epsilon.

### 3.2. Addition Order Affects the Result

Because floating-point numbers have finite precision, machine addition **is not strictly associative**:

~~~java
double left = (1e16 + (-1e16)) + 1.0;    // 1.0
double right = 1e16 + ((-1e16) + 1.0);  // 0.0

System.out.println(left);   // 1.0
System.out.println(right);  // 0.0
~~~

On the right-hand side, `(-1e16) + 1.0` can lose `1.0` because its magnitude is too small relative to `1e16` in `double` format. The final result depends on merge order.

This is a real risk for `parallelStream()`, partitioned batches, or distributed aggregations: workers may combine partial sums in different orders. When **byte-identical** outputs or exact monetary matches are needed, sum amounts using integers/`BigDecimal` prior to rounding. If scientific data requires `double`, consider *compensated summation*, numerically stable aggregation, and tolerance rules.

### 3.3. NaN, Infinity, Negative Zero, and Overflow

`double` and `float` have special values:

| Case | Java Example | Impact to Consider |
| --- | --- | --- |
| `NaN` (Not a Number) | `0.0 / 0.0` | Not an ordinary measured value; `NaN == NaN` is false |
| Positive infinity | `1.0 / 0.0` | Can arise from division by 0 or overflow |
| Negative infinity | `-1.0 / 0.0` | Must be classified rather than written to KPIs |
| Negative zero | `-0.0` | Arithmetic comparison `-0.0 == 0.0` is true, but bit pattern differs |
| Domain overflow | Multiplying very large doubles | Can produce infinity, unlike integer wraparound |

Check `Double.isFinite(value)` before admitting measurements into a pipeline if the contract allows only finite values. `BigDecimal` cannot represent `NaN` or infinity in its format, so data must be checked when converting from `double`. Treating `NaN` as 0 or dropping it alters both sums and counts; an explicit policy is required.

## 4. Constructing BigDecimal Properly

### 4.1. Avoid Constructing from double When Original Decimal Value Is Desired

~~~java
import java.math.BigDecimal;

BigDecimal bad = new BigDecimal(0.1);
BigDecimal good = new BigDecimal("0.1");
BigDecimal fromValueOf = BigDecimal.valueOf(0.1);

System.out.println(bad.toPlainString());
// 0.1000000000000000055511151231257827021181583404541015625

System.out.println(good.toPlainString());        // 0.1
System.out.println(fromValueOf.toPlainString()); // 0.1
~~~

`new BigDecimal(double)` creates the exact decimal representation of the **binary value stored** in the `double`, not the decimal digits the author intended. `BigDecimal.valueOf(double)` uses the decimal string produced by `Double.toString(double)` and is therefore usually preferable to the `double` constructor when only a `double` is available; however, it **does not undo rounding errors from earlier `double` arithmetic** and cannot recover lost original data.

**Rule:** if the source supplies monetary amounts as decimal strings or JSON numbers, configure the parser to capture the **decimal value directly from the raw token** into `BigDecimal` (or integer minor units) rather than passing through `double`. Never call `String.format` on an already-inaccurate `double` and assume the data has been restored.

### 4.2. Normalizing Values While Preserving Units

To require at most 2 digits after the decimal point with no implicit rounding:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal amount = new BigDecimal("120.5")
        .setScale(2, RoundingMode.UNNECESSARY);

System.out.println(amount.toPlainString()); // 120.50
~~~

`RoundingMode.UNNECESSARY` enforces that the conversion does not alter the value; if the source contains `120.505`, the code throws `ArithmeticException`. This is a way to **detect contract-violating data**, not a universal rule for all business cases: some systems genuinely need to round taxes/fees by a specified method.

### 4.3. Scale, equals, and compareTo

~~~java
BigDecimal a = new BigDecimal("12.30");
BigDecimal b = new BigDecimal("12.300");

System.out.println(a.equals(b));     // false: different scale
System.out.println(a.compareTo(b));  // 0: same numeric value
~~~

`BigDecimal.equals` compares both unscaled value and scale, whereas `compareTo` checks numeric ordering. This matters when using `HashSet`/`HashMap` versus `TreeSet`/`TreeMap`: the two structures can treat "duplicate values" differently if `BigDecimal` keys have unnormalized scales.

- If the **business identifier** is a monetary amount with an agreed scale, normalize scale before using it as a key.
- If only comparing numeric magnitude, use `compareTo(...) == 0`.
- Do not call `stripTrailingZeros()` indiscriminately and expect scale/display strings to remain unchanged: for example, `new BigDecimal("1000.00").stripTrailingZeros()` can have a negative scale and render in scientific notation with `toString()`.

Avoid using **price** as an order identifier key: multiple valid orders can have the same price.

## 5. Division, Rounding, and Business Precision

### 5.1. Division Does Not Always Have a Finite Decimal Answer

~~~java
BigDecimal one = BigDecimal.ONE;
BigDecimal three = BigDecimal.valueOf(3);

// Using one.divide(three) throws ArithmeticException
// because 1/3 has no finite decimal representation.
BigDecimal result = one.divide(
        three, 4, RoundingMode.HALF_UP);

System.out.println(result.toPlainString()); // 0.3333
~~~

When normalizing rates, calculating taxes, dividing totals by counts, or converting units, explicitly lock down:

- **Output scale** or **precision** in `MathContext`.
- **RoundingMode** when not exactly representable.
- **Rounding point**: per row, per group, or only at the final output.
- **Units**: major currency, minor currency, percentage, ratio from 0 to 1, measurement in millis/seconds, etc.

`MathContext` controls the number of significant digits, while `setScale` controls the number of digits after the decimal point in a fixed-point representation. Do not use the two concepts interchangeably without verifying the intended requirement.

### 5.2. Choosing RoundingMode Is Not a Technical Preference

| Mode | Meaning When Rounding Is Needed | Example at 2 Decimal Places |
| --- | --- | --- |
| `HALF_UP` | Midpoint rounds away from 0 | `1.005 -> 1.01` |
| `HALF_EVEN` | Midpoint rounds to even last digit | `1.005 -> 1.00` |
| `DOWN` | Truncate toward 0 | `1.009 -> 1.00` |
| `UP` | If any discarded fraction is nonzero, round away from 0 | `1.001 -> 1.01` |
| `UNNECESSARY` | No rounding permitted | `1.005` to scale 2 throws error |

The examples above assume the **input is a `BigDecimal` from an exact decimal string**, not a `double` containing an approximation of `1.005`. The proper mode must follow **accounting, tax, product, or measurement contracts**; no single mode can be claimed right for every country, currency, or business.

### 5.3. Per-Row Rounding Differs from Total-Level Rounding

Suppose tax is computed exactly at intermediate values of **0.015**, repeated across three rows:

- Round each row using `HALF_UP` to 2 decimal places: `0.02 + 0.02 + 0.02 = 0.06`.
- Sum first, then round once: `0.015 + 0.015 + 0.015 = 0.045 -> 0.05`.

The two results **0.06** and **0.05** differ, even though both use `BigDecimal` and `HALF_UP`. Which calculation is right depends on business policy: per-line tax versus invoice-total tax. You cannot demand identical outputs if you have changed the **rounding boundary**.

For averages, you generally keep **sum and count** exact, then divide and round at the publication boundary. However, if source data already consists of per-line settled monetary values, you must use the valid settled per-line amounts.

## 6. Java 17 Example: Regional Aggregation with BigDecimal

Suppose a pipeline has already **validated the schema, normalized regions, deduplicated by `orderId`, and excluded cancelled orders**. Each remaining row is an order counted once, with a finite decimal amount in the contract-agreed unit.

We want to compute `sum`, `count`, and `average` by `region` for this dataset:

| orderId | region | amount |
| --- | --- | ---: |
| DH01 | HCM | 0.10 |
| DH02 | HCM | 0.20 |
| DH03 | HCM | 1.25 |
| DH04 | HN | 0.30 |
| DH05 | HN | 2.50 |

Expected output:

| region | Total `sum` | `count` | Average at scale 2, HALF_UP |
| --- | ---: | ---: | ---: |
| HCM | 1.55 | 3 | 0.52 |
| HN | 2.80 | 2 | 1.40 |
| **Overall** | **4.35** | **5** | **0.87** |

In the example, the currency unit is assumed to have **2 decimal places**, non-negative values, and each `orderId` is unique within the eligible set. The sum is independent of addition order because exact decimals are used without intermediate rounding.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Collectors;

public final class DecimalAggregation {
    private DecimalAggregation() {}

    public record Order(
            String orderId, String region, BigDecimal amount) {}

    public record Summary(BigDecimal sum, long count) {
        public Summary {
            Objects.requireNonNull(sum, "sum");
            if (count < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }

        public Summary plus(Summary other) {
            return new Summary(
                    sum.add(other.sum()),
                    Math.addExact(count, other.count()));
        }

        public Optional<BigDecimal> average() {
            if (count == 0) return Optional.empty();
            return Optional.of(sum.divide(
                    BigDecimal.valueOf(count),
                    2, RoundingMode.HALF_UP));
        }
    }

    private static final Set<String> REGIONS = Set.of("HCM", "HN");
    private static final Summary ZERO =
            new Summary(BigDecimal.ZERO, 0);

    private static Order validate(Order o) {
        Objects.requireNonNull(o, "order");
        if (o.orderId() == null || o.orderId().isBlank()
                || o.region() == null
                || !REGIONS.contains(o.region())
                || o.amount() == null) {
            throw new IllegalArgumentException("Invalid order: " + o);
        }
        BigDecimal amount =
                o.amount().setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return new Order(o.orderId(), o.region(), amount);
    }

    public static SortedMap<String, Summary> group(
            List<Order> input) {
        Objects.requireNonNull(input, "input");
        Set<String> ids = new HashSet<>();
        List<Order> clean = new ArrayList<>();

        for (Order raw : input) {
            Order o = validate(raw);
            if (!ids.add(o.orderId())) {
                throw new IllegalArgumentException(
                        "Duplicate orderId: " + o.orderId());
            }
            clean.add(o);
        }

        SortedMap<String, Summary> result = clean.stream()
                .collect(Collectors.groupingBy(
                        Order::region,
                        TreeMap::new,
                        Collectors.reducing(
                                ZERO,
                                o -> new Summary(o.amount(), 1),
                                Summary::plus)));

        return Collections.unmodifiableSortedMap(result);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("DH01", "HCM", new BigDecimal("0.10")),
                new Order("DH02", "HCM", new BigDecimal("0.20")),
                new Order("DH03", "HCM", new BigDecimal("1.25")),
                new Order("DH04", "HN", new BigDecimal("0.30")),
                new Order("DH05", "HN", new BigDecimal("2.50")));

        SortedMap<String, Summary> groups = group(orders);
        groups.forEach((region, summary) -> System.out.println(
                region + " -> sum=" + summary.sum().toPlainString()
                + ", count=" + summary.count()
                + ", avg=" + summary.average()
                    .map(BigDecimal::toPlainString).orElse("N/A")));

        Summary all = groups.values().stream()
                .reduce(ZERO, Summary::plus);
        System.out.println("ALL -> sum=" + all.sum().toPlainString()
                + ", count=" + all.count()
                + ", avg=" + all.average()
                    .map(BigDecimal::toPlainString).orElse("N/A"));
    }
}
~~~

Output:

~~~text
HCM -> sum=1.55, count=3, avg=0.52
HN -> sum=2.80, count=2, avg=1.40
ALL -> sum=4.35, count=5, avg=0.87
~~~

In the code:

- `new BigDecimal("0.10")` preserves the exact decimal from the source; it does not pass through `double`.
- `setScale(2, UNNECESSARY)` verifies the amount conforms to the 2-decimal rule without implicit rounding.
- `Summary.plus` only **adds sum and count**, without rounding an average; `average` divides only when `count > 0`.
- `Collectors.reducing` merges summaries by `region`; with exact addition, associativity keeps the numeric value unchanged even if data is split into small batches.
- `Math.addExact` detects counts exceeding `long` bounds instead of wrapping silently.
- Upfront `orderId` duplicate checking only **rejects** duplicate inputs; it does not decide which event to keep. In a real pipeline, deduplicate by authoritative key and version before computing revenue.

This code is an example processing a bounded list; it does not perform data ingestion, sink writes, streaming state management, or checkpointing. `BigDecimal` fits when reconcilable decimal values are required, though for massive datasets you must consider memory budgets, throughput, and storage systems.

## 7. Computing Averages and Ratios from Sum and Count

The average across `N` valid observation units is:

\[
\overline{x} = \frac{\sum x_i}{N},\quad N>0
\]

Do not take the simple average of regional averages if regions have different counts. For the example dataset:

\[
\overline{x}_{all}=\frac{1.55+2.80}{3+2}=0.87
\]

Meanwhile, the **unweighted** average of the two rounded regional averages is `(0.52 + 1.40)/2 = 0.96`, which **does not** reflect the average of the five orders. Keep the `(sum, count)` pair until merging is complete.

For percentages, define the representation domain: `0.25` represents a 25% ratio if values range from 0 to 1. When formatting as a percentage, multiply by 100 at the **presentation boundary** and specify scale/rounding; never multiply by 100 twice when one branch has already converted to percent.

### 7.1. Undefined Average When There Is No Data

If `count = 0`, the average is **undefined**, not 0. `Optional<BigDecimal>` in the example expresses this distinction; reports may show `N/A` or null per schema.

Never silently assign 0 for missing numerator data, because a record with a missing value and a numeric value of 0 have different meanings. Similarly, count **only the records that actually contribute to the sum**.

## 8. Distinguishing Numeric Accuracy from Data Accuracy

A `BigDecimal` addition can be completely accurate mathematically yet the business result is still wrong if the pipeline:

- Adds **duplicates** of the same order multiple times.
- Joins one fact row to multiple unexpected dimension rows, **multiplying the monetary amount**.
- Excludes cancelled orders from the sum while still counting them in the average's denominator.
- Adds numbers with **different units**, such as VND and USD, or seconds and milliseconds.
- Substitutes a **default value** for null amounts when the contract forbids it, distorting input measurements.
- Changes exchange rate or reference table versions during historical data backfills.
- Sums values from multiple versions of the same entity without resolving the authoritative state.

To produce trustworthy metrics, verify **semantics and data boundaries** first, then select the numeric type. A calculation in `double` may be right enough for sensor problems tolerating error; a calculation in `BigDecimal` is still wrong if the wrong event set was selected.

### 8.1. SQL and JSON Can Undo Precision Choices

In SQL, `DECIMAL(p,s)` or `NUMERIC(p,s)` columns are commonly used for decimals with fixed precision and scale. Some databases round, error, or truncate when values exceed precision/scale; check the specific DBMS contract. `FLOAT`/`REAL` types usually represent binary floating point and are unsuitable for matching money to the minor unit.

A JSON API might emit tokens `0.10` or `0.1`; when parsed via `double`, both become the same binary approximation and lose original scale metadata. When scale/unit is meaningful, design an explicit schema and a parser that preserves representation requirements. When exporting, `BigDecimal.toPlainString()` avoids scientific notation in protocols needing ordinary decimal strings, though the receiving system must still know the **type and unit**.

If a system uses integer minor units, do not emit a raw `1234` and leave clients guessing whether it means 12.34 or 1,234 currency units. Document unit, scale, and currency explicitly.

## 9. Numbers and Time: Do Not Turn Exact Timestamps into Uncontracted doubles

In the **Numbers and Time** chapter, arithmetic issues also arise when reading points in time and measuring durations. These fields carry distinct meanings:

| Data | Recommended Type / Representation | Notes |
| --- | --- | --- |
| Instant with UTC anchor | `Instant` or seconds+nanos pair | Avoid local time without timezone when comparing absolute instants |
| Local date/time | `LocalDateTime` + `ZoneId` if conversion needed | Timezones and DST rules affect conversion |
| Time duration | `Duration`; or integer millis/micros/nanos per unit | Publish unit and guard against overflow |
| Processing time ratio/percentage | `BigDecimal` from sum and count, or `double` with tolerance | Specify rounding and units |
| Integer timestamp | Epoch seconds/millis/micros per contract | Wrong unit shifts the timestamp by orders of magnitude |

For example, two strings:

~~~text
2026-11-29T09:15:00+07:00
2026-11-29T02:15:00Z
~~~

represent the **exact same instant**. Use `OffsetDateTime.parse(...).toInstant()` to compare instants instead of comparing raw strings with different offsets.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;

Instant first = OffsetDateTime
        .parse("2026-11-29T09:15:00+07:00")
        .toInstant();
Instant second = Instant.parse("2026-11-29T02:15:00Z");

System.out.println(first.equals(second)); // true

Duration elapsed = Duration.between(
        Instant.parse("2026-11-29T02:15:00Z"),
        Instant.parse("2026-11-29T02:15:00.125Z"));

System.out.println(elapsed.toMillis()); // 125
~~~

For high-resolution measurements, avoid converting epoch timestamps to `double` seconds and subtracting if nanosecond precision is required. Near modern epochs, a large `double` cannot distinguish every nanosecond step. Keep `Instant`/`Duration` or an integer seconds+nanos pair, converting to contract-specified precision only at presentation. `Duration.toNanos()` can overflow `long` for very long spans: check bounds before converting.

In **event-time** streaming, receiving the wrong timestamp unit (seconds instead of milliseconds) or misrounding window boundaries puts events into the wrong window. This is a data contract bug that cannot be fixed by widening `double` comparison tolerances.

## 10. Batch, Streaming, and Distributed: Arithmetic Under Retries and Parallelism

### 10.1. Batch: Ensuring Same Data and Same Calculation Rules

In batch, the same source snapshot may be split into multiple parts and processed in different orders. When exact monetary reproducibility is required:

1. Normalize units, numeric types, and scale before computing.
2. Filter and deduplicate using the same rule version.
3. Sum exact decimals or integer minor units, retaining sum/count.
4. Divide and round at the same contract boundary.
5. Record `sourceSnapshot`, `calculationVersion`, `roundingMode`, and unit metadata.

With `double`, distributed results can differ in the last few bits due to addition order, even on identical input sets. If business rules accept approximation error, define tolerance verification rules instead of asserting `==` against the output of one specific execution schedule.

### 10.2. Streaming: Sums, Updates, Corrections, and Deletions

A transaction event may arrive multiple times due to retries. Using `BigDecimal` does not prevent **double-counting**: receiving an order of `0.10` twice yields `0.20` if both deliveries are added. You need event keys, versions, or upsert rules plus consistent checkpointing.

If an order that previously contributed `120.00` is corrected to `125.00`, do not add `125.00` onto the current state sum. Retract the old value and apply the new one:

\[
S_{\text{new}} = S_{\text{old}} - 120.00 + 125.00
\]

If the order switches regions, subtract it from the old group and add it to the new group. With event-time windows, watermarks and late-event policies govern whether published results can be adjusted. Subtraction/addition must follow the agreed exact numeric types and rules; if subsequent processing uses a different precision/rounding policy, totals can drift.

### 10.3. Distributed: Merging Partial Sums

For **non-overlapping** datasets, `(sum, count)` aggregation state merges component-wise:

\[
(S_1,N_1)\oplus(S_2,N_2)=(S_1+S_2,N_1+N_2)
\]

When adding `BigDecimal` without intermediate rounding, the **numeric value** of the sum is independent of merge order. However, outputs may differ in **scale representation** if source/scale rules are inconsistent, so normalize output schemas if JSON/byte-level comparison is required.

With `double`, merge order can change the least significant bits or even cause large errors when numbers nearly cancel. Consider:

- Compensated summation such as **Kahan/Neumaier summation** per dataset; evaluate the impact of merging partial sums.
- A fixed reduction tree, deterministic ordering, or numerically stable aggregation algorithm.
- Result comparison tolerances suited to the nature of the measured data.
- Exact decimal/integer types if the domain requires exact reconciliation.

**Backpressure** and checkpointing play a different role from numeric types: when downstream slows down, throttle ingestion so data is not lost; on failure, recover **both read position and aggregation state** consistently. Never assume a `BigDecimal` total is safe if the same record is processed twice.

## 11. Testing and Reconciliation

### 11.1. Test Matrix

| Scenario | Expectation |
| --- | --- |
| `double` adding `0.1 + 0.2` | Recognize result can be `0.30000000000000004` |
| `BigDecimal("0.1") + BigDecimal("0.2")` | Exact decimal value equals `0.3` |
| `new BigDecimal(0.1)` | Reflects binary approximation, not original decimal token |
| `BigDecimal.valueOf(0.1)` | May yield `"0.1"`, but cannot recover data lost via `double` ops |
| `12.30` vs. `12.300` | `compareTo == 0`, `equals == false` |
| Division `1 / 3` | Requires scale or `MathContext`/rounding; never assume finite result |
| Value `1.005` | `HALF_UP` and `HALF_EVEN` can produce different results |
| Rounding 3 rows of `0.015` | Distinguish per-row rounding from rounding once on total |
| Regional revenue totals | HCM `1.55`, HN `2.80`, overall `4.35` |
| Average from sum/count | HCM `0.52`, HN `1.40`, overall `0.87` |
| Group with no data | Undefined average, do not silently write 0 |
| Null/bad type/NaN/infinity | Handled per contract before summing |
| Changed addition order | Exact decimal sum preserves value; `double` result may differ |
| Duplicate records or join fan-out | Detected by row/key counts and total reconciliation |
| Record amount corrected in stream | Retract old contribution, apply new; do not add as new order |
| Retry or rebalance | Does not double results or corrupt checkpoint state |
| Timestamps with different offsets for same instant | Compare equal as the same `Instant` |
| Seconds vs. milliseconds in epoch | Must specify unit, never guess from digit length |

### 11.2. Invariants Worth Checking

1. For normalized, deduplicated monetary data, **the overall total equals the sum of group totals** under the same unit and filter criteria.
2. A valid `0` input contributes to **count** even though the sum does not increase; null/missing does not silently become 0.
3. After normalizing once under a given contract version, monetary values have the locked scale; repeating normalization does not change the value.
4. Divide for averages only when denominator is positive; round using the approved mode and boundary.
5. Never emit `NaN`/infinity as valid KPI values when schema allows only finite numbers.
6. Rerunning the same snapshot with exact decimal addition and consistent rules yields numerically equivalent results regardless of partition count.
7. On adjustments or cancellations, new total equals old total **minus old contribution plus new contribution**; reprocessing the same event does not increment the sum again.
8. For temporal data, all measurements convert to consistent units and instants; never equate epoch seconds with milliseconds.

### 11.3. Illustrative Java Checks

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

// Place these statements inside a test method or JShell session.
if (new BigDecimal("0.1").add(new BigDecimal("0.2"))
        .compareTo(new BigDecimal("0.3")) != 0) {
    throw new AssertionError("Exact decimal sum mismatch");
}
if (new BigDecimal("12.30")
        .compareTo(new BigDecimal("12.300")) != 0) {
    throw new AssertionError("Numeric equality mismatch");
}
if (new BigDecimal("12.30")
        .equals(new BigDecimal("12.300"))) {
    throw new AssertionError("Scale distinction lost");
}

BigDecimal up = new BigDecimal("1.005")
        .setScale(2, RoundingMode.HALF_UP);
BigDecimal even = new BigDecimal("1.005")
        .setScale(2, RoundingMode.HALF_EVEN);
if (!up.equals(new BigDecimal("1.01"))
        || !even.equals(new BigDecimal("1.00"))) {
    throw new AssertionError("Wrong rounding contract");
}
~~~

In real projects, use JUnit, test against actual JSON/DB parsers, and include overflow, negative values, mixed scales, parallel partitions, late events, and retries. The snippet above clarifies properties to verify, not a replacement for formal verification or full-system integration testing.

## 12. Practice Exercises and Answers

A pipeline receives three valid transactions with `amount` as **decimal strings**:

~~~text
"0.10", "0.20", "0.30"
~~~

Business rules: amounts have at most 2 decimal places, are non-negative, have no duplicates, and total and average across the three transactions are required.

**Question 1.** Should these strings be parsed into `double` and summed before saving a reconciliation report?  
**Answer:** No, when exact reconciliation is required. Parse directly into `BigDecimal` or integer minor units. Using `double` can introduce binary approximations unsuitable for exact monetary equality.

**Question 2.** What are the exact sum and average?  
**Answer:** Sum `0.60`; count 3; average `0.20`. Retain `(sum=0.60,count=3)` as state rather than only storing the average.

**Question 3.** If the first run recorded `"0.20"` and a retry delivers that event again, what must the sum be?  
**Answer:** Still `0.60` if the contract counts each transaction once. Deduplication or idempotent sink/state is required; `BigDecimal` alone does not prevent double-counting.

**Question 4.** Three intermediate tax calculations each yield `0.015`, requiring per-line `HALF_UP` rounding to two decimal places: what is the total tax?  
**Answer:** `0.06`. If policy changed to rounding **after summing**, the total would be `0.05`. The difference stems from **rounding placement**, not a `BigDecimal` bug.

**Question 5.** When a group has no transactions, may its average be reported as 0?  
**Answer:** Not by default. `sum = 0, count = 0`, yet the average is undefined; display null/N/A per contract.

**Question 6.** When calculating the elapsed difference between two instants with different offsets, should you subtract two local date/time strings or two `double` epochs directly?  
**Answer:** Parse into `Instant`, use `Duration`, and specify units and resolution requirements explicitly. Avoid treating local wall clock time or approximate floating-point timestamps as exact instant identifiers.

When handling **numbers and time**, pick numeric types based on **semantics and required precision**: finite decimals needing reconciliation can use `BigDecimal`, minor-unit money can use integers, and error-tolerant measurements can use `double` with suitable algorithms and tolerances. Also lock down parsing, scale, rounding, units, aggregation scope, and retry handling. Once verified, grouping, joining, aggregation, and batch/streaming/distributed processing can deliver trustworthy results.
