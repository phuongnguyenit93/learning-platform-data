# Handling Division by Zero, NaN, and Infinite Values

A data pipeline can read, normalize, filter, transform, group, and aggregate millions of records and still emit a **meaningless** metric: a conversion rate when there were no visits, an average price when there were no transactions, or a throughput rate computed from a zero elapsed interval. In Java, dividing by zero behaves **differently depending on numeric type**: integer division throws an exception; floating-point `double` division produces `NaN` or `Infinity` without throwing an error. If those special values flow onward into the `Stream API`, aggregations, JSON, or data stores, they can corrupt results and complicate root-cause tracing.

In the **Numbers and Time** chapter of the **DATA_PROCESSING** module, the goal is to design division contracts, distinguish **valid zero**, **undefined values**, **invalid data**, and **non-finite values**, and handle them consistently across Java Collections, the Stream API, batch, streaming, and distributed systems. For temporal data, rate or duration calculations must also validate denominators as actual elapsed time, measurement units, and window bounds.

## 1. Define Semantics Properly Before Dividing

A ratio typically takes the form:

\[
  r=\frac{n}{d}.
\]

Here `n` is the numerator and `d` is the denominator, yet knowing the two numbers alone is insufficient to decide behavior when `d = 0`. You must identify which **business units** they represent and which inputs are valid.

Example conversion rate `conversions / visits`:

| conversions | visits | Interpretation | Decision in Illustrative Contract |
|---:|---:|---|---|
| 3 | 10 | 3 conversions out of 10 visits | Ratio **0.3** (30%) |
| 0 | 10 | Visits occurred with no conversions | Ratio **0** (0%), completely valid |
| 0 | 0 | No visits yet to evaluate | **UNDEFINED**: ratio not yet defined |
| 5 | 0 | Positive conversions with zero visits | **INVALID**: inconsistent data |
| 8 | 4 | Conversions exceed total visits under "at most one conversion/visit" model | **INVALID** under this contract |
| -1 | 10 | Negative counter outside allowed domain | **INVALID** |
| 3 | *missing* | Denominator unknown | **MISSING_INPUT**, do not interpret as 0 |

**Never automatically turn every division-by-zero case into 0.** A value of 0 means "measured over a positive denominator with zero numerator outcomes"; `0/0` means "no basis to compute a ratio." The two cases must be displayed and reconciled differently.

The `conversions <= visits` rule in the table above is a **specific assumption** of a single-conversion-per-visit model. Another domain might allow multiple orders per session; in that case, redefine the valid domain rather than copying that rule mechanically.

### Four States to Distinguish

| State | Meaning | Handling Path |
|---|---|---|
| **DEFINED** | Valid inputs, non-zero denominator, finite and meaningful result | Emit metric for reporting/aggregation |
| **UNDEFINED** | Valid inputs, but no basis to compute, e.g., `0/0` conversions | Retain undefined state; do not emit fabricated numbers |
| **INVALID** | Contract violation: negative denominator, impossible numerator, wrong unit, or non-finite data | Reject/quarantine/alert |
| **MISSING_INPUT** | Missing field, `null`, parse error, or incomplete input | Backfill, wait, or route to error path per policy |

Not every problem selects the same state. In physical measurements, a zero denominator might indicate a sensor fault; in a traffic report, `0/0` might mean "no observations." **The business contract must decide**; the arithmetic library only specifies type mechanics.

## 2. How Does Java Handle Division by Numeric Type?

### 2.1. `int` and `long`: Division by Zero Throws an Exception

```java
int visits = 0;
int conversions = 3;

try {
    int ratio = conversions / visits;
    System.out.println(ratio);
} catch (ArithmeticException ex) {
    System.out.println("Integer division by zero");
}
```

With `int` or `long`, dividing by 0 throws `ArithmeticException` at the operation. **Valid integer division still truncates fractions**: `3 / 10` equals `0`, not `0.3`. Therefore, never divide two integers and cast the result to `double`.

```java
int a = 3;
int b = 10;

double wrong = (double) (a / b); // 0.0, fraction already lost
double better = (double) a / b;  // 0.3 (binary approximation)
```

Casting to `double` fixes integer truncation, **not zero denominators, `NaN`, or financial precision**.

### 2.2. `float` and `double`: IEEE 754 Has Special Values

Java follows IEEE 754 floating-point rules, under which division by `+0.0` or `-0.0` typically returns **signed infinity** or **`NaN`** instead of throwing an exception.

```java
double positiveInfinity = 5.0 / 0.0;
double negativeInfinity = -5.0 / 0.0;
double undefined = 0.0 / 0.0;
double negativeZeroResult = 5.0 / -0.0;

System.out.println(positiveInfinity);     // Infinity
System.out.println(negativeInfinity);     // -Infinity
System.out.println(undefined);            // NaN
System.out.println(negativeZeroResult);   // -Infinity
```

| `double` Expression | Result | Meaning for Pipeline |
|---|---|---|
| `5.0 / +0.0` | `+Infinity` | Not a finite business ratio |
| `-5.0 / +0.0` | `-Infinity` | Non-finite value, must be handled |
| `5.0 / -0.0` | `-Infinity` | `-0.0` carries sign in IEEE 754 |
| `0.0 / 0.0` | `NaN` | Not a defined number |
| `Double.POSITIVE_INFINITY / Double.POSITIVE_INFINITY` | `NaN` | Two infinities do not yield a finite ratio |
| `Double.MAX_VALUE * 2.0` | `Infinity` | Floating-point overflow can produce infinity without dividing by 0 |
| `1e-300 / 1e300` | `0.0` | Underflow can lose magnitude, not proof the raw data was 0 |

**Note:** `NaN` stands for *Not a Number*, not merely non-numeric text input. It is a special value within the `float`/`double` type itself. `Infinity` is likewise a machine representation and should not be treated by default as a valid business measurement.

### 2.3. `BigDecimal`: Exact Decimals Still Have Preconditions

`BigDecimal` cannot represent `NaN` or `Infinity`. Dividing `BigDecimal` by zero throws `ArithmeticException`; divisions yielding non-terminating repeating decimals also require a **rounding rule**.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal three = new BigDecimal("3");
BigDecimal ten = new BigDecimal("10");

BigDecimal exact = three.divide(ten); // 0.3, exact terminating decimal
BigDecimal rounded = BigDecimal.ONE.divide(
    new BigDecimal("3"), 6, RoundingMode.HALF_UP
); // 0.333333

// three.divide(BigDecimal.ZERO) -> ArithmeticException.
// BigDecimal.ONE.divide(new BigDecimal("3")) can also throw
// -> ArithmeticException because it has no terminating decimal expansion.
```

Do not conflate the two causes of `ArithmeticException`: **zero denominator** versus **result not exactly representable under the current `divide` invocation**. Validate the denominator first, then specify `scale`/`RoundingMode` per contract, rather than catching exceptions and returning 0.

## 3. Detecting `NaN`, Infinity, and Finite Numbers

For sensor, measurement, or model data using `double`, check both **before** and **after** transformations. Initially finite inputs can still overflow to infinity in subsequent multiplications or divisions.

```java
double value = Double.parseDouble("NaN");

boolean isNan = Double.isNaN(value);          // true
boolean isInfinite = Double.isInfinite(value);// false
boolean isFinite = Double.isFinite(value);    // false

double positive = Double.POSITIVE_INFINITY;
if (!Double.isFinite(positive)) {
    throw new IllegalArgumentException("Non-finite metric");
}
```

Equivalent checks exist for `Float`. `Double.parseDouble` accepts special strings like `"NaN"` or `"Infinity"`; successful parsing **does not prove the data is valid** under the business contract.

### Do Not Compare `NaN` Using `==`

```java
double x = Double.NaN;

System.out.println(x == Double.NaN); // false
System.out.println(x != x);          // true
System.out.println(Double.isNaN(x)); // true
```

Under floating-point arithmetic comparison rules, `NaN` is not equal to any value, including itself. Use `Double.isNaN(...)`, never `x == Double.NaN`. Note, however, that **`Double.compare` and `Double.equals` follow separate rules** for total ordering and collections, explained in the sorting section.

### `-0.0` Is Not Identical to `+0.0`

```java
double a = -0.0;
double b = +0.0;

System.out.println(a == b);       // true
System.out.println(1.0 / a);      // -Infinity
System.out.println(1.0 / b);      // Infinity
System.out.println(Double.compare(a, b) < 0); // true
```

When checking `denominator == 0.0`, the comparison catches **both signed zeros**. In a pipeline, whether `-0.0` counts as valid zero or an anomaly must be specified in the source contract; never infer business meaning from the sign of zero on your own.

## 4. Designing Stateful Results Instead of Returning Special `double` Values

Suppose a source sends visit and conversion counts per campaign. Requirements:

- `visits >= 0`, `conversions >= 0`;
- in this example, at most one conversion per visit, so `conversions <= visits`;
- if `visits > 0`, compute decimal ratio to **6 decimal places**, rounded `HALF_UP`;
- if `visits == 0` and `conversions == 0`, return **UNDEFINED**;
- domain violations return **INVALID**.

Instead of returning `Double.NaN` or an unexplained `null`, Java 17 can model the cases with a `sealed interface`.

### 4.1. Result Types

```java
import java.math.BigDecimal;

record CampaignCounts(String campaignId, long conversions, long visits) {}

sealed interface RateResult
    permits DefinedRate, UndefinedRate, InvalidRate {}

record DefinedRate(
    String campaignId, BigDecimal rate
) implements RateResult {}

record UndefinedRate(
    String campaignId, String reason
) implements RateResult {}

record InvalidRate(
    String campaignId, String reason
) implements RateResult {}
```

### 4.2. Rate Calculation with Precondition Checks

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class CampaignMetrics {
    private CampaignMetrics() {}

    static RateResult compute(CampaignCounts row) {
        if (row == null || row.campaignId() == null
                || row.campaignId().isBlank()) {
            return new InvalidRate(
                row == null ? null : row.campaignId(),
                "MISSING_CAMPAIGN_ID"
            );
        }
        if (row.visits() < 0 || row.conversions() < 0) {
            return new InvalidRate(row.campaignId(), "NEGATIVE_COUNT");
        }
        if (row.conversions() > row.visits()) {
            return new InvalidRate(
                row.campaignId(), "CONVERSIONS_EXCEED_VISITS"
            );
        }
        if (row.visits() == 0) {
            // At this point conversions is also 0.
            return new UndefinedRate(
                row.campaignId(), "NO_VISITS"
            );
        }

        BigDecimal rate = BigDecimal.valueOf(row.conversions())
            .divide(
                BigDecimal.valueOf(row.visits()),
                6,
                RoundingMode.HALF_UP
            );
        return new DefinedRate(row.campaignId(), rate);
    }
}
```

Example:

```java
import java.util.List;

List<CampaignCounts> input = List.of(
    new CampaignCounts("A", 3, 10),
    new CampaignCounts("B", 0, 10),
    new CampaignCounts("C", 0, 0),
    new CampaignCounts("D", 5, 0),
    new CampaignCounts("E", 8, 4)
);

List<RateResult> results = input.stream()
    .map(CampaignMetrics::compute)
    .toList();

// A: DefinedRate(rate=0.300000)
// B: DefinedRate(rate=0.000000)
// C: UndefinedRate(reason=NO_VISITS)
// D: InvalidRate(reason=CONVERSIONS_EXCEED_VISITS)
// E: InvalidRate(reason=CONVERSIONS_EXCEED_VISITS)
```

**Benefit of this model:** each input record produces exactly one classified outcome; downstream stages never have to guess whether `NaN` meant "no visits yet," "missing data," or "math error." Invalid data is clearly surfaced, while `0.000000` remains a valid result when visits occurred without conversions.

### 4.3. Branching Results in a Pipeline

```java
long definedCount = results.stream()
    .filter(DefinedRate.class::isInstance)
    .count();

long undefinedCount = results.stream()
    .filter(UndefinedRate.class::isInstance)
    .count();

long invalidCount = results.stream()
    .filter(InvalidRate.class::isInstance)
    .count();

// definedCount = 2; undefinedCount = 1; invalidCount = 2
// results.size() == definedCount + undefinedCount + invalidCount
```

In a bounded batch where every input receives exactly one status, the reconciliation invariant is:

\[
\text{inputRows}=
\text{definedRows}+\text{undefinedRows}+\text{invalidRows}.
\]

In streaming with retries, counters must consistently measure either **processing attempts** or **unique events**. Never apply the equation to counters from two different scopes and conclude data was lost.

## 5. Reading Source Data: Do Not Let Special Values Bypass the Contract

If inputs supply counts as strings, parse into **non-negative integers**; do not coerce into `double` merely to accept arbitrary formats. For measurements genuinely using `double`, check finiteness:

```java
final class FiniteNumbers {
    private FiniteNumbers() {}

    static double requireFinite(double value, String field) {
        if (!Double.isFinite(value)) {
            throw new IllegalArgumentException(
                field + " is not finite"
            );
        }
        return value;
    }

    static double safeRatio(double numerator, double denominator) {
        requireFinite(numerator, "numerator");
        requireFinite(denominator, "denominator");
        if (denominator == 0.0) {
            // Both +0.0 and -0.0 are blocked.
            throw new IllegalArgumentException("ZERO_DENOMINATOR");
        }
        double result = numerator / denominator;
        return requireFinite(result, "result");
    }
}
```

This helper is only a **technical guardrail for finite numbers**; it does not verify whether numerator/denominator may be negative, share units, or represent a valid business ratio. For contracts needing **UNDEFINED** rather than throwing, wrap it in a stateful classifier like `CampaignMetrics`.

### Why Check Both Before *and* After?

- `NaN` or `Infinity` inputs must be rejected prior to computation so they do not propagate downstream.
- Two finite inputs can still produce `Infinity` via overflow or `0.0` via underflow.
- A finite result can still be **inaccurate** due to floating-point rounding; `Double.isFinite` checks only finiteness, not accuracy, business domain, or numerical drift.

For instance, `Double.MAX_VALUE / 0.5` divides two finite numbers yet yields `Infinity`. A check performed only at decode time would miss it. Depending on the application, underflow to 0 may also require alerting when small non-zero values matter.

## 6. `NaN` and Infinity Can Corrupt Aggregations, Sorting, and Filtering

### 6.1. Propagation Through Sums and Averages

A single `NaN` element in a `double` stream can turn the sum or average into `NaN`:

```java
import java.util.Arrays;

double[] readings = { 12.0, Double.NaN, 18.0 };
double sum = Arrays.stream(readings).sum();         // NaN
double average = Arrays.stream(readings)
    .average()
    .orElseThrow();                                 // NaN
```

Filtering with `Double.isFinite` before computing statistics is a **business-impacting decision**: denominator and observation count change. If the contract permits dropping corrupt readings, report the dropped count and reason; otherwise, fail the batch or route to an error channel—**never silently drop them and label the result as the full dataset**.

For an empty set, `DoubleStream.average()` returns `OptionalDouble.empty()`, unlike some statistical APIs that default to 0 when empty. Do not write `orElse(0.0)` if reports must distinguish "no observations" from "true average of 0."

### 6.2. `NaN` in Comparison Predicates

```java
double metric = Double.NaN;

boolean above = metric > 0.5; // false
boolean below = metric < 0.5; // false
boolean equal = metric == 0.5; // false
```

If you write `filter(value -> value >= 0.0)`, `NaN` can be silently excluded without logging, while `+Infinity` is retained because it compares greater than 0.0. Conversely, `value < threshold` will exclude `NaN`, yet still does not replace explicit validity checks.

### 6.3. `Double.compare` Defines a Different Ordering Than `==`

Java's `Double.compare(a,b)` defines a total order useful for sorting: under that ordering, `-0.0` is less than `+0.0`, and `NaN` is treated as greater than every other number, including `+Infinity`; `NaN` values compare equal to one another. This **differs** from mathematical comparisons `==`, `<`, `>` on `NaN`.

If data contains non-finite values, explicitly decide whether to **filter/quarantine** or **place them in an error bucket**, rather than letting them "naturally" float to the top/bottom of rankings via `Double.compare`.

Example sorting finite metrics ascending:

```java
import java.util.List;

List<Double> values = List.of(
    0.2, Double.NaN, Double.POSITIVE_INFINITY, 0.1
);

List<Double> validSorted = values.stream()
    .filter(Double::isFinite)
    .sorted(Double::compare)
    .toList(); // [0.1, 0.2]
```

This snippet is suitable only when the contract has decided to exclude non-finite entries **and records the error count separately**. Never apply such filtering to financial KPIs or safety conditions while omitting the error channel.

## 7. Divide Total by Total, Never Arbitrarily Average Ratios

A classic mistake in grouped/distributed reporting is computing per-row ratios and then taking an **unweighted average**. Groups with wildly different denominators get treated as having equal weight.

Example:

| Partition | conversions | visits | Individual Rate |
|---|---:|---:|---:|
| A | 1 | 2 | 0.5 |
| B | 1 | 100 | 0.01 |

The unweighted average of the two rates is `(0.5 + 0.01) / 2 = 0.255` (25.5%), **not the overall rate**. The true rate across all 102 visits is:

\[
\frac{1+1}{2+100}=\frac{2}{102}\approx 0.019608
\quad\text{(about 1.96\%)}.
\]

**Rule:** when groups aggregate under the same unit, retain `numerator`/`denominator` counters, sum them, and divide at the end. Never sum ratios, never take unweighted averages of ratios, and never convert `0/0` groups into 0 to drag down the average.

### Java: Merging Counters Accurately and Dividing at the End

```java
import java.util.List;

List<CampaignCounts> partitions = List.of(
    new CampaignCounts("A", 1, 2),
    new CampaignCounts("B", 1, 100)
);

long allConversions = partitions.stream()
    .mapToLong(CampaignCounts::conversions)
    .reduce(0L, Math::addExact);

long allVisits = partitions.stream()
    .mapToLong(CampaignCounts::visits)
    .reduce(0L, Math::addExact);

RateResult overall = CampaignMetrics.compute(
    new CampaignCounts("ALL", allConversions, allVisits)
);
// DefinedRate(rate=0.019608)
```

This snippet **assumes** each partition is already validated, no duplicate events exist across partitions, and `conversions` are a subset of `visits` under the same contract. If any group produces `InvalidRate`, route to error/quarantine **before merging**; do not silently fold anomalous groups together hoping division yields a valid number.

`Math.addExact` detects `long` overflow instead of wrapping silently. When counts may exceed `long`, consider `BigInteger`/`BigDecimal` or engine aggregation with validated bounds. Converting huge `long` counts to `double` can lose precision because `double` cannot exactly represent all large integers.

## 8. Time: A Zero Denominator Is Not Just an Arithmetic Error

Formulas like "records/second," "km/hour," or "bytes/second" have duration in the denominator. You must know **which timestamps** are being subtracted and their **units**.

Consider throughput:

\[
\text{throughput}=\frac{\text{recordsProcessed}}{\text{elapsedSeconds}}.
\]

Two equal timestamps make `elapsedSeconds=0`. Under floating-point division, `recordsProcessed / 0.0` yields `Infinity`, which does not mean the system has infinite throughput. A zero denominator can reflect clock resolution, improper measurement, or an interval too short to report reliably.

### Avoid Truncating Positive Sub-Second Durations to 0

```java
import java.time.Duration;
import java.time.Instant;
import java.math.BigDecimal;
import java.math.RoundingMode;

Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = start.plusMillis(250);

Duration elapsed = Duration.between(start, end);
long secondsTruncated = elapsed.getSeconds(); // 0
long nanos = elapsed.toNanos();                // 250_000_000

if (nanos <= 0) {
    throw new IllegalArgumentException("Non-positive elapsed time");
}

long records = 100L;
BigDecimal recordsPerSecond = BigDecimal.valueOf(records)
    .multiply(BigDecimal.valueOf(1_000_000_000L))
    .divide(
        BigDecimal.valueOf(nanos),
        2, RoundingMode.HALF_UP
    );
// 400.00 records/second
```

`Duration.getSeconds()` returns only the **whole-second part** of a duration; using it as the denominator for a 250 ms span yields 0 even though actual elapsed time is positive. The example uses `toNanos()` to preserve nanosecond resolution over short intervals; for very long durations, `Duration.toNanos()` can throw `ArithmeticException` due to `long` overflow, requiring a more precise representation or decomposition.

**Distinguish clock types:**

- **Event time** is when the event occurred at the source, appropriate for windows and data lateness.
- **Processing/ingestion time** is when a pipeline stage processes/receives data; do not substitute it for event time in business calculations.
- **Measuring task elapsed time** should use a suitable elapsed timer such as `System.nanoTime()` within the same process, rather than wall-clock calendar time which may jump on clock adjustments.

`System.nanoTime()` carries no UTC timestamp meaning and must not be recorded as a business timestamp; it is strictly for measuring elapsed deltas. A limited-resolution source can still return zero delta; specify whether to report **UNDEFINED** or widen the measurement window per contract rather than defaulting speed to 0 or infinity.

## 9. SQL and Storage: Handling Zero Denominators Alongside Result Status

In SQL, division-by-zero behavior and numeric types depend on the DBMS, expression types, and configuration. Never assume every database returns `Infinity` or `NULL` like Java `double`. Branch explicitly before dividing.

Example on `campaign_counts` where each row is verified to hold non-negative counts in the same domain:

```sql
WITH totals AS (
    SELECT campaign_id,
           SUM(conversions) AS conversions,
           SUM(visits) AS visits
    FROM campaign_counts
    GROUP BY campaign_id
)
SELECT campaign_id, conversions, visits,
       CASE
           WHEN conversions < 0 OR visits < 0
                OR conversions > visits THEN 'INVALID'
           WHEN visits = 0 THEN 'UNDEFINED'
           ELSE 'DEFINED'
       END AS rate_status,
       CASE
           WHEN visits > 0 AND conversions >= 0
                AND conversions <= visits
           THEN CAST(conversions AS DECIMAL(30, 6))
                / NULLIF(visits, 0)
           ELSE NULL
       END AS conversion_rate
FROM totals;
```

`NULLIF(visits,0)` turns a 0 denominator into `NULL` in SQL expressions as a division safeguard; `CASE` is still needed to express business status. `DECIMAL(30,6)` precision, output scale, and division rounding must be verified on the **actual DBMS**, never assumed to match Java's `BigDecimal.divide(..., 6, HALF_UP)` digit-for-digit.

If `SUM` overflows, inputs contain `NULL`, data is invalid, or numeric types are too narrow, separate handling is required; the SQL above illustrates **classification after counters are validated**. Never use `COALESCE(conversion_rate,0)` to erase the difference between "no data" and "true 0 rate" if consumers need that distinction.

### JSON and Interchange Formats

Standard JSON **has no numeric tokens** for `NaN`, `Infinity`, or `-Infinity`. Some libraries can be configured to emit non-standard values or convert them to `null`/strings; never rely on default serializer behavior across libraries.

A clearer contracted output format:

```json
{
  "campaignId": "A",
  "rateStatus": "DEFINED",
  "rate": "0.300000",
  "scale": 6
}
```

For the undefined case:

```json
{
  "campaignId": "C",
  "rateStatus": "UNDEFINED",
  "rate": null,
  "reason": "NO_VISITS"
}
```

Decimal strings in the first example preserve exact representation per contract; if an API uses JSON numbers, consumers must understand exact domain/precision. Either way, **never serialize `Double.NaN` as a JSON number** hoping all parsers accept it. `null` in the second example is accompanied by `rateStatus` and `reason` so it cannot be confused with 0.

## 10. Batch: Classify Before Aggregating and Publishing

In bounded batches, a consistent flow is typically:

```text
read snapshot
   |
   v
parse/validate (type, unit, null, finite number)
   |
   +--> invalid/rejected (reason code, source, ID)
   |
   v
normalize -> deduplicate -> business filter
   |
   v
group -> sum exact raw counters
   |
   v
validate denominator and domain -> compute rate
   |
   +--> DEFINED / UNDEFINED / INVALID
   |
   v
publish reconciled results + run metadata
```

Do not compute per-row ratios and discard denominators, because downstream stages cannot combine them into an exact global rate. If a `map` step returns `Infinity` when `visits=0`, calling `filter(Double::isFinite)` later can make "zero-visit" groups vanish from the report and break input/output reconciliation.

**Invariant to verify:** the number of classified records must match records entering classification, rejected/undefined branches are recorded, and counters span the same snapshot and filter scope. Publish reports only after all required branches persist successfully; partial results from a failed mid-batch job must not be treated as final.

## 11. Streaming: Empty Windows, Replays, and Result Updates

In streaming, a ratio can change state over time:

1. No events in the window yet: `visits=0`, `conversions=0` → **UNDEFINED**.
2. One visit arrives without conversion: `visits=1`, `conversions=0` → **DEFINED = 0**.
3. Late conversion arrives: `visits=1`, `conversions=1` → **DEFINED = 1**, if valid under window and business model.
4. If the conversion event is redelivered, deduplicate by `eventId`; do not count it again and create `conversions > visits`.

Define **event-time windows**, watermarks, allowed lateness, update semantics (`INSERT`/`UPDATE`/retraction), state policy, and sink writes. Watermarks estimate progress; they do not prove no late records remain. When re-emitting window results, use a stable key like `(campaignId,windowStart,windowEnd)` with revision/idempotent upserts so consumers do not mistake updates for new windows.

If a `DELETE` or historical update decrements counters, apply deltas in proper order and prevent replays. After each update, assert `0 <= conversions <= visits` for the illustrative contract; a negative state or bound violation indicates event-ordering/dedup bugs or bad source data—**never mask it with `max(0,count)`**.

### Backpressure and State

Continuous streams of non-finite readings from a faulty sensor can rapidly fill the quarantine branch. Use bounded buffers, metrics, and load throttling; never let memory grow unboundedly. For large windows, store **aggregated numerator and denominator** per key rather than every individual ratio; checkpoint source positions alongside processing state per runtime guarantees.

**Java `java.util.stream.Stream`** does not inherently provide watermarks, checkpointing, distributed state, backpressure, or end-to-end exactly-once semantics; those capabilities must be engineered via an appropriate runtime/framework or pipeline protocol.

## 12. Distributed Processing: Merging Statistics Properly and Aligning Numeric Policies

Across multiple workers, each worker can compute local `sumConversions` and `sumVisits`. When a global rate is needed:

```text
Worker A -> (1 conversion, 2 visits)   ----+
                                          +--> merge counts (2,102)
Worker B -> (1 conversion, 100 visits) ----+          |
                                                     v
                                             divide once: 0.019608
```

Conditions:

- Data partitions are distributed completely without duplicating business events; replays require proper IDs and checkpointing/dedup.
- Use the **same units, filters, rounding policy, and schema version** across all workers.
- Merge `long` values with overflow-detecting addition (or wide-enough types); **do not merge rounded ratios** when the goal is an exact ratio over all counts.
- Each worker must retain **raw counter state**, not just a ratio; groups with zero denominator must be expressed with an explicit status.
- In event-time processing, workers must agree on windows and late-event handling; otherwise numerator and denominator can come from **two different time ranges**.
- `NaN`, `Infinity`, and invalid values must be classified under one shared policy, rather than worker A dropping records while worker B substitutes 0.

For floating-point measurement sums, rounding errors and varying merge orders across workers can create minor differences, or in extreme cases overflow/underflow. When exact monetary or count reconciliation is required, prefer integer cents, `BigDecimal`, or appropriate numeric structures before merging. When measurements genuinely require `double`, define acceptable error bounds and use numerically stable summation algorithms as needed.

## 13. Common Mistakes

| Mistake | Why It Is Dangerous | Clearer Approach |
|---|---|---|
| `return 0` when denominator is 0 | Confuses "no samples" with true 0 rate | Return `UNDEFINED` status or result per contract |
| Believing `double` division by 0 always throws | Operation yields `Infinity`/`NaN` | Check denominator and `Double.isFinite` |
| Checking only `Double.isNaN` | Misses `+/-Infinity` | Use `Double.isFinite` when only finite numbers are allowed |
| Comparing `value == Double.NaN` | Condition is always false under arithmetic equality | Use `Double.isNaN` |
| Dividing `int` then casting to `double` | Fractional part is already truncated | Cast before dividing or use `BigDecimal` |
| Calling `BigDecimal.divide` without rounding rule | `1/3` can throw an exception | Declare scale and rounding |
| Using `double` for money or huge counters | Binary error or integer precision loss | Integer cents, `BigDecimal`, or wide-enough counter type |
| Dropping all `NaN` from stream without metrics | Statistical denominator and scope silently change | Classify errors, reconcile accepted/rejected |
| Averaging group ratios | Small-sample groups get same weight as large groups | Merge numerators/denominators, divide last |
| Using `Duration.getSeconds()` for 250 ms | Denominator truncates to 0 | Use appropriate resolution and units |
| Serializing `Infinity` directly as JSON number | Standard JSON does not support it | Separate status, emit only finite numbers |
| Checking finiteness only on inputs | Operations can still overflow to `Infinity` | Check outputs after computation too |
| Fixing negative counters with `max(0,count)` | Hides replay/update/tombstone bugs | Inspect source and update state accurately |
| Merging rounded ratios across partitions | Loses weights and precision | Merge raw counters, divide at the end |

## 14. Contract Testing for Boundary Values

| Case | Input | Expected Outcome |
|---|---|---|
| Meaningful rate | `3/10` with valid counters | `DEFINED = 0.300000` |
| Exact zero rate | `0/10` | `DEFINED = 0.000000` |
| Zero visits | `0/0` per campaign contract | `UNDEFINED, NO_VISITS` |
| Inconsistent counters | `5/0` | `INVALID`, does not produce `Infinity` |
| Out-of-domain counters | `8/4` | `INVALID` in at-most-one-conversion/visit model |
| Negative counter | `-1/10` | `INVALID` |
| Missing field | `visits=null` at decode boundary | `MISSING_INPUT` or reject, never convert to 0 |
| Integer division | `3/10` with `int` | Recognize truncated `0` result |
| Floating division by 0 | `5.0 / 0.0` | `+Infinity` in Java, blocked before KPI emission |
| Floating indeterminate | `0.0 / 0.0` | `NaN`, classified |
| Negative zero denominator | `5.0 / -0.0` | `-Infinity`, zero denominator detected |
| Floating overflow | `Double.MAX_VALUE / 0.5` | Non-finite result blocked |
| Parsing special strings | `"NaN"`, `"Infinity"` | Never treated as finite measurements |
| Repeating BigDecimal | `1/3` | Rounded per chosen scale/policy |
| 250 ms duration | 100 records in 250 ms | 400 records/sec, no division by 0 |
| Empty set | No observations | Never silently turn missing average into 0 |
| Two partitions | `(1,2)` and `(1,100)` | Merged rate `2/102`, not `0.255` |
| Replay | One conversion sent twice | Counted once by event identity |
| Window late event | Late conversion within allowed policy | Window/rate updated per revision and watermark |

Quick Java 17 verification example using the classes defined above:

```java
RateResult a = CampaignMetrics.compute(
    new CampaignCounts("A", 3, 10)
);
if (!(a instanceof DefinedRate defined)
        || defined.rate().compareTo(new BigDecimal("0.300000")) != 0) {
    throw new AssertionError("Incorrect conversion rate");
}

RateResult b = CampaignMetrics.compute(
    new CampaignCounts("B", 0, 0)
);
if (!(b instanceof UndefinedRate)) {
    throw new AssertionError("0/0 must not become 0");
}

RateResult c = CampaignMetrics.compute(
    new CampaignCounts("C", 5, 0)
);
if (!(c instanceof InvalidRate)) {
    throw new AssertionError("Invalid counts must be rejected");
}

if (!Double.isNaN(0.0 / 0.0)
        || !Double.isInfinite(5.0 / 0.0)) {
    throw new AssertionError("Unexpected floating-point semantics");
}
```

Beyond unit tests, test the **entire pipeline**: files with non-finite values, batches stopped mid-run, replayed events, sums risking overflow, JSON consumers rejecting special values, multiple workers running the same policy version, and late streaming arrivals changing denominators. Use identical fixtures to compare batch and streaming results when locked to the same input scope.

### Pre-Production Checklist for Division

1. Are numerator, denominator, and their units clearly defined? Do they share the same time scope and event set?
2. What do `0/positive`, `0/0`, `positive/0`, `negative/0`, and `null` mean in the business domain?
3. Can source data contain `NaN`/`Infinity` or create them via overflow? Are checks run both before and after computation?
4. Is `double` used anywhere exact money or counts are needed? Are `scale`, rounding, and overflow domains defined?
5. Are `DEFINED`, `UNDEFINED`, `INVALID`, and `MISSING_INPUT` channels clearly persisted/reconciled instead of silently turned into 0?
6. Across grouping, joining, deduplication, and windowing, do numerator and denominator retain the same grain and filter conditions?
7. Are raw counters preserved so merged rates remain accurate across batches, windows, and partitions?
8. Could special values be emitted to JSON/SQL without a contract? Do consumers understand status and reason fields?
9. Have zero denominators, sub-second duration precision loss, replays, late data, and counter updates been tested?

**Conclusion:** division by zero, `NaN`, and `Infinity` are first and foremost a **data contract issue**, not just a Java exception or representation quirk. Validate input domains, denominators, and units; distinguish valid zero from undefined ratios or invalid data; detect non-finite values; retain raw counters to merge before dividing; and publish explicit result statuses. Only then can batch, streaming, or distributed pipelines aggregate, reconcile, and reproduce metrics without silently producing meaningless ratios.
