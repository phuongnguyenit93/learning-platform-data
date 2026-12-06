# Using IntStream, LongStream, and DoubleStream

When building **DATA_PROCESSING** pipelines, many computations operate on primitive values rather than complex objects: batch indices, record counts, unit prices in cents, processing durations, sensor readings, and summary metrics such as sum, average, min, and max. The Java Stream API provides three primitive stream families: **`IntStream`**, **`LongStream`**, and **`DoubleStream`**. They support `map`, `filter`, `reduce`, `sum`, `average`, and `summaryStatistics` without forcing each element to be boxed into `Integer`, `Long`, or `Double`.

Choosing the right primitive stream makes **the numeric type being processed** explicit, often reduces boxing/unboxing overhead along high-volume paths, and exposes specialized terminal operations. However, primitive streams **do not automatically solve** integer overflow, `double` precision errors, empty datasets, side effects in lambdas, streaming state, watermarks, backpressure, or durable writes. A `LongStream.sum()` can still overflow `long`; a `DoubleStream.average()` can still encounter `NaN`; an infinite stream without an appropriate terminal bound can still hold a thread forever.

Within the **Java Stream** chapter, this lesson establishes the API foundation, presents complete Java 17 examples, and connects directly to the flow **read -> normalize -> filter -> transform -> group -> join -> aggregate** across batch, streaming, and distributed processing. The examples separate **arithmetic correctness**, **data semantics**, and **recoverability**.

> **Rule:** Use `IntStream` for `int` integers, indices, and small measurements; `LongStream` for `long` integers such as monetary amounts in minor units, offsets, durations, or large counts; `DoubleStream` for measurements/floating-point numbers whose error bounds are accepted by contract. Never choose `DoubleStream` to avoid `long` overflow on money: converting to floating point can lose exact summation integrity.

## 1. How Do Primitive Streams Differ from `Stream<Integer>`?

`Stream<Integer>` holds **references to `Integer` objects**, whereas `IntStream` has logical elements of primitive type `int`. Similarly, `LongStream` uses `long` and `DoubleStream` uses `double`. Java supplies distinct terminal and conversion methods on each family.

| Aspect | `Stream<Integer>` | `IntStream` | `LongStream` | `DoubleStream` |
|---|---|---|---|---|
| Logical element | `Integer` object | `int` | `long` | `double` |
| Per-element boxing | May occur | Not required | Not required | Not required |
| Specialized sum | `mapToInt(...).sum()` | `sum()` returns `int` | `sum()` returns `long` | `sum()` returns `double` |
| Average | Convert to primitive | `average(): OptionalDouble` | `average(): OptionalDouble` | `average(): OptionalDouble` |
| Min/max | `Optional<Integer>` via comparator | `OptionalInt` | `OptionalLong` | `OptionalDouble` |
| Statistics | Via collector/conversion | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` |
| Index sequences | Create objects or use ranges | `range`, `rangeClosed` | `range`, `rangeClosed` | No standard `range` |
| Back to objects | Already an object stream | `boxed()`, `mapToObj` | `boxed()`, `mapToObj` | `boxed()`, `mapToObj` |

`Stream<T>` fits when operations primarily handle **records, entities, and grouping keys**. A primitive stream fits when values at that stage form **a sequence of numbers** and operations do not need to retain the original objects. You can switch between them at clear boundaries instead of forcing the entire pipeline into one style.

### Example of the Same Summation

```java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> boxed = List.of(10, 20, 30);
int a = boxed.stream()
    .mapToInt(Integer::intValue)
    .sum();

int b = IntStream.of(10, 20, 30).sum();

if (a != 60 || b != 60) {
    throw new AssertionError("Incorrect sum");
}
```

Both approaches work on small datasets. Avoiding boxing becomes meaningful when applying multiple arithmetic transforms over a large stream; **do not** infer from this snippet that primitive streams always beat a `for` loop or object stream in every application. Benchmark with the actual data, JDK, GC, source, and terminal operation.

## 2. Creating `IntStream`, `LongStream`, and `DoubleStream` from Sources

Common creation forms:

```java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.LongStream;
import java.util.stream.DoubleStream;

IntStream a = IntStream.of(3, 5, 8);
IntStream b = Arrays.stream(new int[] {3, 5, 8});
IntStream c = IntStream.range(0, 3);

LongStream d = LongStream.of(1_000_000_000L, 2L);
LongStream e = Arrays.stream(new long[] {4L, 7L});
LongStream f = LongStream.range(100L, 103L);

DoubleStream g = DoubleStream.of(20.5, 21.75);
DoubleStream h = Arrays.stream(new double[] {0.5, 1.25});

// Each stream is a single-use pipeline.
long countA = a.count();
long countB = b.count();
long countC = c.count();
long countD = d.count();
long countE = e.count();
long countF = f.count();
long countG = g.count();
long countH = h.count();
```

Above, `count()` is a terminal operation: afterward, you must not reuse those stream variables to run another terminal operation. Some streams can be optimized using source size without evaluating every lambda if unnecessary; avoid relying on side effects in intermediate stages as required logic.

### From Collections and Records

```java
import java.util.List;

record Payment(String eventId, long amountCents) {}
List<Payment> payments = List.of(
    new Payment("p1", 1200L),
    new Payment("p2", 3400L)
);

long cents = payments.stream()
    .mapToLong(Payment::amountCents)
    .sum(); // 4600, though sum() does NOT detect overflow automatically.
```

From `Stream<Payment>`, `mapToLong` is the boundary converting an object stream into a primitive stream. If only the sum of money is needed, there is no reason to create an intermediate `List<Long>`. However, if you need to group by customer or preserve `paymentId`, do not discard business fields before finishing grouping/joining.

### From `String` and Unicode

```java
String text = "A🙂";
long utf16Units = text.chars().count();            // 3 UTF-16 code units.
long unicodeCodePoints = text.codePoints().count(); // 2 code points.
```

`String.chars()` yields an `IntStream` of **UTF-16 code units**, which differs from Unicode code points for characters outside the BMP. `String.codePoints()` yields Unicode code points decoded from valid surrogate pairs. This distinction matters when validating length, filtering characters, or normalizing text data; **neither automatically counts user-perceived grapheme clusters**.

## 3. `range` and `rangeClosed`: Inclusive/Exclusive Boundaries

`IntStream.range(startInclusive, endExclusive)` and `LongStream.range` define **half-open** intervals, which align naturally with `List` indices and source ranges `[from, to)`.

```java
import java.util.stream.IntStream;
import java.util.stream.LongStream;

int[] zeroToFour = IntStream.range(0, 5).toArray();
int[] oneToFive = IntStream.rangeClosed(1, 5).toArray();
long[] offsets = LongStream.range(100L, 103L).toArray();

if (zeroToFour.length != 5
        || zeroToFour[0] != 0 || zeroToFour[4] != 4
        || oneToFive[0] != 1 || oneToFive[4] != 5
        || offsets.length != 3 || offsets[2] != 102L) {
    throw new AssertionError("Unexpected range boundaries");
}
```

| Method | Example | Values |
|---|---|---|
| `IntStream.range(2,5)` | Half-open | 2,3,4 |
| `IntStream.rangeClosed(2,5)` | Closed on both ends | 2,3,4,5 |
| `LongStream.range(100,103)` | Half-open `long` | 100,101,102 |
| `LongStream.rangeClosed(100,103)` | Closed on both ends | 100,101,102,103 |
| `IntStream.range(5,5)` | Empty | No elements |
| `IntStream.range(6,3)` | Empty | No elements |

### Off-by-One Errors When Indexing

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> ids = List.of("e0", "e1", "e2");

List<String> prefixed = IntStream.range(0, ids.size())
    .mapToObj(i -> i + ":" + ids.get(i))
    .toList();
// [0:e0, 1:e1, 2:e2]
```

**Never** use `rangeClosed(0, ids.size())` to index a list, because it calls `get(size)` and throws `IndexOutOfBoundsException`. `IntStream.range` uses `int` and matches `List` sizes (`size()` also returns `int`); source/broker offsets may be `long` and require `LongStream`.

### Never Materialize Huge Ranges into a List

`LongStream.range(0L, 10_000_000_000L)` describes a huge logical sequence; creating the stream does not place billions of elements in RAM, yet calling `boxed().toList()` can exhaust memory. Use `limit`, process in chunks, bound in-flight items, and consume sequentially via terminal operations; **lazy streams do not replace backpressure when issuing async I/O**.

## 4. Specialized Intermediate Operations on Primitive Streams

All three families provide primitive transformation operations:

| Operation | Meaning | Example |
|---|---|---|
| `filter(predicate)` | Keep numbers matching condition | `IntStream.of(1,2,3).filter(x -> x>1)` |
| `map(operator)` | Transform within same primitive type | `LongStream.of(10,20).map(x -> x*2)` |
| `flatMap(function)` | One number to many numbers | `IntStream.of(1,3).flatMap(x -> IntStream.range(0,x))` |
| `distinct()` | Remove equal values by primitive semantics | `IntStream.of(1,1,2).distinct()` |
| `sorted()` | Natural ascending sort | `DoubleStream.of(3,1).sorted()` |
| `peek(consumer)` | Observation hook during consumption | `peek(System.out::println)` |
| `limit(n)` | Take at most n elements | Useful with infinite sources |
| `skip(n)` | Skip first n elements | Be careful on ordered streams |
| `takeWhile` / `dropWhile` | Condition-based prefix cut (Java 9+) | Depends on encounter order |

Example transforming an `IntStream`:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] result = IntStream.of(5, 3, -1, 3, 10, 2)
    .filter(x -> x >= 0)
    .map(x -> Math.multiplyExact(x, 2))
    .distinct()
    .sorted()
    .toArray();

if (!Arrays.equals(result, new int[] {4, 6, 10, 20})) {
    throw new AssertionError("Incorrect primitive pipeline");
}
```

Here `Math.multiplyExact` catches multiplication overflow instead of silently wrapping `x * 2`. Note that if more elements pass `filter` than needed, placing `limit` *after* `sorted` means "smallest Top-N", whereas placing `limit` *before* `sorted` takes a leading slice of the source and sorts only that slice. **Operation order determines the result.**

### `flatMap` Produces a Sub-Sequence per Element

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] expanded = IntStream.of(1, 3, 2)
    .flatMap(n -> IntStream.rangeClosed(1, n))
    .toArray();

if (!Arrays.equals(expanded, new int[] {1,1,2,3,1,2})) {
    throw new AssertionError("Wrong flatMap expansion");
}
```

In `DATA_PROCESSING`, `flatMap` can generate multiple values/candidates from one record. Watch out for **fan-out**: a single event emitting thousands of values can spike memory and output volume even with few source records. Never blindly apply `distinct` to "fix" duplicates if multiplicity is part of the data contract.

### `peek` Is Not for Business Side Effects

```java
// DO NOT use peek to update counters or write to a DB:
// someStream.peek(x -> database.insert(x)).count();
```

The Stream API permits optimizations: when a terminal operation does not need to traverse the full pipeline, some intermediate steps may not execute as expected. In a parallel stream, `peek` can run on different threads in non-deterministic order. Use `peek` mainly for controlled debugging—never to persist deduplication markers, emit messages, increment revenue, or confirm checkpoints.

## 5. Converting Between the Three Primitives and `Stream<T>`

Common conversion methods:

```java
import java.util.List;
import java.util.stream.IntStream;
import java.util.stream.LongStream;
import java.util.stream.DoubleStream;

// IntStream -> LongStream, DoubleStream, Stream<Integer>.
long wideSum = IntStream.of(1, 2, 3)
    .asLongStream().sum();
double realSum = IntStream.of(1, 2, 3)
    .asDoubleStream().sum();
List<Integer> wrapped = IntStream.of(1, 2, 3)
    .boxed().toList();

// IntStream -> Stream<String>: one object element per int.
List<String> labels = IntStream.range(0, 3)
    .mapToObj(i -> "item-" + i).toList();

// LongStream -> Stream<OffsetRange>.
record OffsetRange(long from, long to) {}
List<OffsetRange> chunks = LongStream.range(0, 3)
    .mapToObj(i -> new OffsetRange(i * 10, (i + 1) * 10))
    .toList();

// Stream<String> -> IntStream (length sum).
int charUnits = List.of("ABC", "DE").stream()
    .mapToInt(String::length)
    .sum();

// LongStream -> DoubleStream; note potential precision loss.
DoubleStream doubles = LongStream.of(1L, 2L).asDoubleStream();
double average = doubles.average().orElseThrow();
```

`IntStream.asLongStream()` widens `int` to `long` losslessly. `LongStream.asDoubleStream()` converts `long` to `double`, which can **lose precision** for values beyond the exact integer range representable in `double`; never turn this into a default step for monetary calculation.

### Use `mapToObj` When Preserving Record Semantics

```java
record IndexedEvent(int index, String eventId) {}
List<String> eventIds = List.of("e1", "e2", "e3");
List<IndexedEvent> indexed =
    IntStream.range(0, eventIds.size())
        .mapToObj(i -> new IndexedEvent(i, eventIds.get(i)))
        .toList();
```

An `IntStream` carries only `int`. When you need to attach **identity, tenant, timestamp, snapshot ID**, or an output key, use `mapToObj` to build an immutable record rather than maintaining two parallel lists of indices and data that can drift out of sync.

### Box Only at Necessary Boundaries

```java
// Need a Map keyed by objects -> switch to object Stream:
var indexToSquare = IntStream.range(0, 4)
    .boxed()
    .collect(java.util.stream.Collectors.toUnmodifiableMap(
        i -> i,
        i -> Math.multiplyExact(i, i)
    ));
```

Primitive streams do not directly accept `Collectors.toMap(...)` because their `collect` overload uses primitive consumer/combiner arguments. When a map or grouping is truly needed, converting to an object stream makes sense. **Avoid boxing every element just to call `sum()` and unbox again.**

## 6. Terminal Operations: Sum, Average, Min/Max, and Statistics

| Operation | `IntStream` | `LongStream` | `DoubleStream` | Empty input |
|---|---|---|---|---|
| `count()` | `long` | `long` | `long` | 0 |
| `sum()` | `int` | `long` | `double` | 0 in primitive type |
| `average()` | `OptionalDouble` | `OptionalDouble` | `OptionalDouble` | Empty |
| `min()` | `OptionalInt` | `OptionalLong` | `OptionalDouble` | Empty |
| `max()` | `OptionalInt` | `OptionalLong` | `OptionalDouble` | Empty |
| `summaryStatistics()` | `IntSummaryStatistics` | `LongSummaryStatistics` | `DoubleSummaryStatistics` | Count 0; API boundary defaults |
| `reduce(identity, operator)` | Same primitive | Same primitive | Same primitive | Identity |
| `toArray()` | `int[]` | `long[]` | `double[]` | Zero-length array |

### Check Empty Datasets Before Computing Averages

```java
import java.util.OptionalDouble;
import java.util.stream.IntStream;

OptionalDouble average = IntStream.empty().average();
if (average.isPresent()) {
    throw new AssertionError("Empty average is not a number");
}

// When missing data is a business error:
// double mustExist = IntStream.empty().average().orElseThrow();

// When missing data is a valid state:
double displayDefault = IntStream.empty()
    .average().orElse(0.0);
```

Choose `orElse(0)` only when the business explicitly wants **0 displayed for missing data**. In analytics tables, distinguish `count=0, average=missing` from `count>0, average=0`. Arbitrarily substituting `0` skews statistics or hides unarrived data.

### `summaryStatistics` for Multiple Metrics in a Single Pass

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

IntSummaryStatistics s = IntStream.of(4, 7, 9)
    .summaryStatistics();

if (s.getCount() != 3
        || s.getSum() != 20
        || s.getMin() != 4
        || s.getMax() != 9
        || s.getAverage() != 20.0 / 3) {
    throw new AssertionError("Unexpected statistics");
}
```

When you need count, sum, min, max, and average on a **non-replayable** stream, `summaryStatistics` is more convenient than opening multiple streams. However, `IntSummaryStatistics` and `LongSummaryStatistics` do not promise **overflow detection** on the sum. If values can exceed bounds or require exact precision, use a checked reducer or wider numeric type.

### Optional Min/Max and Sensor Readings

```java
import java.util.OptionalDouble;
import java.util.stream.DoubleStream;

OptionalDouble minimum = DoubleStream.of(4.5, 2.1, 7.0).min();
if (minimum.isEmpty() || minimum.orElseThrow() != 2.1) {
    throw new AssertionError("Unexpected minimum");
}
```

In `DoubleStream`, `NaN` and the sign of zero carry special semantics; do not equate "present `OptionalDouble`" with "valid measurement". Check **`Double.isFinite`** if the contract disallows `NaN`/Infinity.

## 7. Integer Overflow: `sum()` Does Not Protect Data Automatically

`IntStream.sum()` returns `int`, and `LongStream.sum()` returns `long`. Neither has a contract to fail when the sum exceeds the type's range, so they can silently produce a **wrapped-around** value with no exception.

```java
import java.util.stream.IntStream;
import java.util.stream.LongStream;

int wrongInt = IntStream.of(Integer.MAX_VALUE, 1).sum();
long wrongLong = LongStream.of(Long.MAX_VALUE, 1L).sum();

if (wrongInt != Integer.MIN_VALUE
        || wrongLong != Long.MIN_VALUE) {
    throw new AssertionError("Unexpected overflow behavior");
}
```

When summing transaction totals, inventory quantities, or money in cents, a negative wrapped result can make a pipeline publish corrupted reports while reporting `"COMPLETED"`. Define **input domains, total bounds, and overflow policies** up front.

### Widen `int` to `long` Before Summing

```java
import java.util.stream.IntStream;

long correct = IntStream.of(Integer.MAX_VALUE, 1)
    .asLongStream().sum();

if (correct != 2_147_483_648L) {
    throw new AssertionError("Unexpected widened sum");
}
```

This solves `int` overflow when **the sum fits in `long`**. If the source is already `long` or can exceed `long`, `asLongStream` cannot prevent overflow; use overflow checks or a wider exact numeric type.

### `reduce` with `Math.addExact`

```java
import java.util.stream.LongStream;

long cents = LongStream.of(1000L, 2000L, 3000L)
    .reduce(0L, Math::addExact);

if (cents != 6000L) {
    throw new AssertionError("Wrong total");
}

try {
    LongStream.of(Long.MAX_VALUE, 1L)
        .reduce(0L, Math::addExact);
    throw new AssertionError("Expected arithmetic overflow");
} catch (ArithmeticException expected) {
    // Record numeric overflow error; do not publish wrapped total.
}
```

**Important limitation:** In parallel reductions or sums mixing very large positive and negative values, `Math.addExact` checks **every intermediate addition**. Overflow can occur under one grouping order even if the final mathematical sum fits in `long`. If correctness **must hold regardless of evaluation order**, accumulate using `BigInteger`/`BigDecimal` or prove bounds on every partial sum, not only the final sum.

### Multiplying Quantity by Unit Price

```java
long units = 3_000_000L;
long unitPriceCents = 10_000L;
long amountCents = Math.multiplyExact(units, unitPriceCents);

// WRONG: (intUnits * intUnitPrice) overflows BEFORE widening to long.
int intUnits = 1_000_000;
int intUnitPrice = 10_000;
long wrong = intUnits * intUnitPrice;

// RIGHT when the product fits in long:
long correct = Math.multiplyExact(
    (long) intUnits, (long) intUnitPrice
);
```

Cast to `long` **before multiplying**; if both operands are already `long`, use `Math.multiplyExact` or a type with adequate range. In `wrong`, overflow already happened while both operands were `int`.

## 8. `DoubleStream`: `NaN`, Infinity, Precision Errors, and Signed Zero

IEEE 754 `double` is binary floating point and cannot represent all decimal fractions exactly. For temperatures, scores, or sensor signals, bounded rounding error may be acceptable by contract; for **monetary amounts requiring exact reconciliation**, use integer minor units or `BigDecimal`.

### Representation Error

```java
double x = 0.1;
double y = 0.2;
double z = x + y;

// Never compare measured floats with == when tolerance applies:
boolean withinTolerance = Math.abs(z - 0.3) < 1.0e-12;
if (!withinTolerance) {
    throw new AssertionError("Unexpected floating-point error");
}
```

Money values `0.1` plus `0.2` should never flow through `DoubleStream` when exact minor-unit precision is required. Use `long cents` or `new BigDecimal("0.1")` and `new BigDecimal("0.2")`. **Never** cast `long cents` to `double` hoping to avoid overflow while keeping exact values for arbitrarily large numbers.

### Non-Finite Values

```java
import java.util.Arrays;
import java.util.DoubleSummaryStatistics;
import java.util.stream.IntStream;

double[] observations = {
    20.0, Double.NaN, 21.5, Double.POSITIVE_INFINITY, 19.5
};

long invalid = IntStream.range(0, observations.length)
    .filter(i -> !Double.isFinite(observations[i]))
    .count();

DoubleSummaryStatistics validStats = Arrays.stream(observations)
    .filter(Double::isFinite)
    .summaryStatistics();

if (invalid != 2
        || validStats.getCount() != 3
        || Math.abs(validStats.getSum() - 61.0) > 1.0e-12
        || Math.abs(validStats.getAverage() - 61.0 / 3.0) > 1.0e-12) {
    throw new AssertionError("Invalid sensor aggregation");
}
```

In this example, the two invalid readings are **counted separately** and only the three finite readings enter statistics. This is an **illustrative policy**, not a license to silently discard sensor readings. A real pipeline must decide:

- Does `NaN` mean device failure, missing measurement, or an invalid calculation?
- Did `Infinity` come from the device, a model overflow, or a sentinel?
- Should **rejected/quarantined** records be stored and metered by category?
- Is substituting `0` forbidden, requiring `countValid` and explicit missing-data status?
- When parsing text, `Double.parseDouble` accepts non-finite strings; validate business constraints post-parse.

**Checkpoint/ACK only** after both valid records and mandatory invalid-record handling have been resolved per contract.

### `DoubleStream.sum()` Does Not Guarantee Bit-Identical Results Under All Orderings

Floating-point addition in general is **not associative** in machine arithmetic:

\[
(a+b)+c \ne a+(b+c)
\]

for some `double` triples. Very large and very small magnitudes can cause summation order to alter rounding. `DoubleStream.sum()` may use compensation techniques, yet it is **not a contract for infinite precision or bit-identical output across arbitrary parallel schedules**. If a report requires bit-for-bit reproducibility, fix reduction order, summation algorithm, worker topology, and canonical serialization, or pick another numeric representation.

### `NaN`, `min`, and Negative Zero

```java
import java.util.stream.DoubleStream;

double nanMin = DoubleStream.of(1.0, Double.NaN).min()
    .orElseThrow();
double signedZeroMin = DoubleStream.of(+0.0, -0.0).min()
    .orElseThrow();

if (!Double.isNaN(nanMin)
        || Double.doubleToLongBits(signedZeroMin)
            != Double.doubleToLongBits(-0.0)) {
    throw new AssertionError("Unexpected floating-point ordering");
}
```

`DoubleStream.min` follows `Math.min` semantics: `NaN` propagates into the result, and `-0.0` sorts less than `+0.0`. If business rules disallow these values, **normalize/validate** upstream rather than calling `min()` assuming ordinary measurements.

## 9. Money, Percentages, and `BigDecimal` in Pipelines

Common representations:

| Data | Recommended representation | Rationale |
|---|---|---|
| Small event counts, list indices | `int` | Standard index API and ample range |
| Bounded offsets/counts/cents | `long` | Exact integers; needs overflow guard |
| Decimal money / complex currency scales | `BigDecimal` | Controls rounding/scale per contract |
| Temperatures, signals, statistical deviations | `double` | Fast arithmetic within error tolerances |
| Huge integers that must never overflow | `BigInteger` | Arbitrary-precision exact integers |

Summing money from **canonical decimal strings** with `BigDecimal`:

```java
import java.math.BigDecimal;
import java.util.List;

List<String> amounts = List.of("0.10", "0.20", "1.35");
BigDecimal total = amounts.stream()
    .map(BigDecimal::new)
    .reduce(BigDecimal.ZERO, BigDecimal::add);

if (total.compareTo(new BigDecimal("1.65")) != 0) {
    throw new AssertionError("Unexpected decimal total");
}
```

`BigDecimal` forms an object stream rather than a primitive stream. That is the **right intentional choice** when decimal precision takes priority. Specify currency, scale, and `RoundingMode` (for division/rates), check `unitPrice * quantity`, and avoid rounding individual partial aggregates before merging since that can differ from rounding once at the end.

### Averaging Averages Is Usually Wrong

Suppose:

```text
Group A: 1 record, value=100  -> average=100
Group B: 9 records, value=0    -> average=0
```

The true average across all 10 records is `10`; averaging `100` and `0` yields `50`, which is wrong. In distributed batches, propagate **(sum, count)** at the required grain, merge sum and count, and divide afterward:

\[
\bar{x}=\frac{\sum_i \mathrm{sum}_i}{\sum_i \mathrm{count}_i}.
\]

Never emit `DoubleStream.average()` per partition and compute `DoubleStream.of(partitionMeans).average()` unless partitions have **equal sizes** or the contract defines "equal weight per partition".

## 10. Complete Java 17 Example: Primitive Streams in a Sales Pipeline

You can save the following example as **`PrimitiveStreamsPipelineDemo.java`** and run it on JDK 17. It combines:

1. `IntStream.range` to index/normalize **5** records.
2. `Stream<CanonicalSale>` for N:1 catalog enrichment keyed by `(tenantId, sku)`.
3. `LongStream` via `mapToLong` to sum cents and units with overflow checks.
4. A local `HashMap` to group by `tenant/category/hour`, frozen with `Map.copyOf`.
5. `DoubleStream` for finite temperature statistics while counting rejected readings.
6. `LongStream.range` to generate non-overlapping offset chunks `[from, to)`.

This is a **single-JVM batch demo** with no networking, durable source offsets, checkpoints, late-event corrections, or exactly-once sinks. It illustrates where primitive streams fit inside a pipeline, **not** a distributed engine.

### 10.1. Full Code

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.DoubleSummaryStatistics;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

public final class PrimitiveStreamsPipelineDemo {
    private PrimitiveStreamsPipelineDemo() {}

    record RawSale(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents, Instant eventTime
    ) {}

    record ProductKey(String tenantId, String sku) {
        ProductKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid product key");
            }
        }
    }

    record CanonicalSale(
        String eventId, ProductKey product,
        long units, long amountCents, Instant eventTime
    ) {}

    record EnrichedSale(CanonicalSale sale, String category) {}

    record GroupKey(
        String tenantId, String category, Instant hourStart
    ) {}

    record Totals(long eventCount, long totalCents) {}

    record OffsetChunk(long fromInclusive, long toExclusive) {
        OffsetChunk {
            if (fromInclusive < 0 || toExclusive <= fromInclusive) {
                throw new IllegalArgumentException("Invalid chunk range");
            }
        }
    }

    static CanonicalSale normalize(RawSale raw) {
        Objects.requireNonNull(raw, "raw");
        if (raw.eventId() == null || raw.eventId().isBlank()
                || raw.tenantId() == null || raw.sku() == null
                || raw.eventTime() == null
                || raw.units() <= 0 || raw.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Invalid raw sale");
        }
        ProductKey key = new ProductKey(
            raw.tenantId().strip(),
            raw.sku().strip().toUpperCase(Locale.ROOT)
        );
        return new CanonicalSale(
            raw.eventId(), key, raw.units(),
            Math.multiplyExact(raw.units(), raw.unitPriceCents()),
            raw.eventTime()
        );
    }

    static List<CanonicalSale> canonicalize(List<RawSale> rows) {
        List<CanonicalSale> result = IntStream.range(0, rows.size())
            .mapToObj(i -> normalize(rows.get(i)))
            .toList();

        Set<String> ids = new HashSet<>();
        for (CanonicalSale row : result) {
            // Fail-fast policy when a batch contains duplicate eventId.
            if (!ids.add(row.eventId())) {
                throw new IllegalStateException(
                    "Duplicate eventId: " + row.eventId()
                );
            }
        }
        return result;
    }

    static List<EnrichedSale> enrich(
            List<CanonicalSale> facts,
            Map<ProductKey, String> catalog) {
        return facts.stream().map(sale -> {
            String category = catalog.get(sale.product());
            if (category == null) {
                throw new IllegalStateException(
                    "Missing reference " + sale.product()
                );
            }
            return new EnrichedSale(sale, category);
        }).toList();
    }

    static Map<GroupKey, Totals> aggregate(
            List<EnrichedSale> enriched) {
        Map<GroupKey, Totals> working = new HashMap<>();
        for (EnrichedSale item : enriched) {
            CanonicalSale sale = item.sale();
            GroupKey key = new GroupKey(
                sale.product().tenantId(), item.category(),
                sale.eventTime().truncatedTo(ChronoUnit.HOURS)
            );
            working.merge(
                key, new Totals(1L, sale.amountCents()),
                (a, b) -> new Totals(
                    Math.addExact(a.eventCount(), b.eventCount()),
                    Math.addExact(a.totalCents(), b.totalCents())
                )
            );
        }
        return Map.copyOf(working);
    }

    static List<OffsetChunk> chunks(long size, long chunkSize) {
        if (size < 0 || chunkSize <= 0) {
            throw new IllegalArgumentException("Invalid size");
        }
        long numberOfChunks = size / chunkSize
            + (size % chunkSize == 0 ? 0 : 1);
        return LongStream.range(0L, numberOfChunks)
            .mapToObj(i -> {
                long from = Math.multiplyExact(i, chunkSize);
                // size-from is always >= 0; avoids from+chunkSize overflow.
                long to = from + Math.min(chunkSize, size - from);
                return new OffsetChunk(from, to);
            })
            .toList();
    }

    public static void main(String[] args) {
        Instant ten = Instant.parse("2026-11-28T10:10:00Z");
        Instant eleven = Instant.parse("2026-11-28T11:10:00Z");
        List<RawSale> raw = List.of(
            new RawSale("e1", "T1", " sku-a ", 2, 500, ten),
            new RawSale("e2", "T1", "SKU-B", 1, 2500,
                        ten.plus(10, ChronoUnit.MINUTES)),
            new RawSale("e3", "T2", "sku-a", 3, 300,
                        ten.plus(20, ChronoUnit.MINUTES)),
            new RawSale("e4", "T1", "SKU-A", 1, 500, eleven),
            new RawSale("e5", "T1", "SKU-B", 4, 100,
                        ten.plus(40, ChronoUnit.MINUTES))
        );

        Map<ProductKey, String> catalog = Map.of(
            new ProductKey("T1", "SKU-A"), "BOOK",
            new ProductKey("T1", "SKU-B"), "OFFICE",
            new ProductKey("T2", "SKU-A"), "DEVICE"
        );

        List<CanonicalSale> canonical = canonicalize(raw);
        List<EnrichedSale> enriched = enrich(canonical, catalog);
        Map<GroupKey, Totals> results = aggregate(enriched);

        // LongStream: transition from Stream<Record> to integer arithmetic.
        long revenue = enriched.stream()
            .mapToLong(e -> e.sale().amountCents())
            .reduce(0L, Math::addExact);
        long units = enriched.stream()
            .mapToLong(e -> e.sale().units())
            .reduce(0L, Math::addExact);

        // IntStream: List indices and count of T1 records.
        long t1Count = IntStream.range(0, canonical.size())
            .filter(i -> canonical.get(i).product()
                .tenantId().equals("T1"))
            .count();

        // DoubleStream: illustrative policy skipping non-finite readings.
        double[] temperatures = {
            20.0, Double.NaN, 21.5,
            Double.POSITIVE_INFINITY, 19.5
        };
        long invalidReadings = IntStream.range(
            0, temperatures.length
        ).filter(i -> !Double.isFinite(temperatures[i])).count();
        DoubleSummaryStatistics valid = Arrays.stream(temperatures)
            .filter(Double::isFinite)
            .summaryStatistics();

        // LongStream: partition [0, 23) into [from, to) chunks.
        List<OffsetChunk> ranges = chunks(23L, 10L);

        if (canonical.size() != 5
                || t1Count != 4L
                || revenue != 5300L
                || units != 11L
                || results.size() != 4
                || invalidReadings != 2L
                || valid.getCount() != 3L
                || Math.abs(valid.getAverage() - 61.0 / 3.0)
                       > 1.0e-12
                || !ranges.equals(List.of(
                    new OffsetChunk(0, 10),
                    new OffsetChunk(10, 20),
                    new OffsetChunk(20, 23)
                ))) {
            throw new AssertionError("Incorrect primitive pipeline");
        }

        Instant tenStart = ten.truncatedTo(ChronoUnit.HOURS);
        Instant elevenStart =
            eleven.truncatedTo(ChronoUnit.HOURS);

        if (!new Totals(1L, 1000L).equals(results.get(
                new GroupKey("T1", "BOOK", tenStart)))
                || !new Totals(1L, 500L).equals(results.get(
                    new GroupKey("T1", "BOOK", elevenStart)))
                || !new Totals(2L, 2900L).equals(results.get(
                    new GroupKey("T1", "OFFICE", tenStart)))
                || !new Totals(1L, 900L).equals(results.get(
                    new GroupKey("T2", "DEVICE", tenStart)))) {
            throw new AssertionError("Wrong grouped totals");
        }

        System.out.println(
            "5 events, 4 groups, 11 units, 5300 cents"
        );
    }
}
```

### 10.2. Explaining the Chosen Boundaries

| Step | Stream/Data type | Rationale |
|---|---|---|
| Read 5 raw rows by index | `IntStream.range(...).mapToObj(...)` | Maps List indices to data without `Stream<Integer>` |
| Normalize SKU names | `String.strip` + `toUpperCase(Locale.ROOT)` | Canonical join key, not arithmetic |
| Intra-batch dedup | `HashSet<String>` | Checks event identity, never deduplicating by amount |
| Catalog enrichment | `Stream<CanonicalSale>` | Must keep join key, tenant, and timestamp |
| Sum money and units | `mapToLong` + `reduce(Math::addExact)` | Avoids boxing and catches overflow |
| Group by hour | Local `HashMap<GroupKey, Totals>` | Preserves tenant/category/window grain |
| Emit grouped result | `Map.copyOf` | Structural snapshot with immutable value records |
| Temperature stats | `Arrays.stream(double[])` | `DoubleStream` suits finite floats |
| Flag invalid sensors | `IntStream.range` + `Double.isFinite` | Avoids silently losing rejected count |
| Generate offset chunks | `LongStream.range` + `mapToObj` | Uses `long` for source positions |

Revenue `5300` cents and `11` units reconcile independently. The result map has four keys: `T1/BOOK/10h = 1000`, `T1/BOOK/11h = 500`, `T1/OFFICE/10h = 2900`, and `T2/DEVICE/10h = 900`. Grouping **must include `tenant`** in the key; keying by `sku` alone risks colliding T1 and T2 products into the wrong category.

### 10.3. What This Demo Does Not Cover

- Event IDs may repeat across different batches; a local `HashSet` does not protect against cross-batch replay.
- The catalog is a fixed snapshot with no version string; production needs `referenceSnapshotId`, activation boundaries, and temporal/as-of policies when dimensions change.
- There are no external sink failures; safe publishing needs output keys/window versions, idempotent sinks, post-commit checkpoints, and `UNKNOWN_COMMIT` handling.
- `Map.copyOf` at the end of `aggregate` only freezes the local map and immutable `Totals`; there is no cross-worker transaction.
- Non-finite temperatures are only counted here; production must persist rejected/quarantine branches before acknowledging input.
- There is no backpressure, multi-worker coordination, state/window timers, or late-event correction.
- The raw `List` is small; real sources need bounded chunk sizes, memory caps, bounded in-flight futures, and replay mechanisms.

## 11. Using `IntStream` for Indices, Validity Flags, and Data Windows

`IntStream.range` can replace a `for` loop when **turning indices into outputs**:

```java
import java.util.List;
import java.util.stream.IntStream;

List<String> rows = List.of("good", "bad", "good");
List<Integer> invalidIndexes = IntStream.range(0, rows.size())
    .filter(i -> rows.get(i).equals("bad"))
    .boxed().toList();

if (!invalidIndexes.equals(List.of(1))) {
    throw new AssertionError("Invalid row index");
}
```

However, if you need **original source positions** such as file line numbers or Kafka partition offsets, a `List` index is not a source offset; carry `sourceId, partition, baseOffset` and use checked addition:

```java
long baseOffset = 50_000L;
List<Long> sourceOffsets = IntStream.range(0, rows.size())
    .mapToLong(i -> Math.addExact(baseOffset, (long) i))
    .boxed().toList();
```

Boxing occurs in `toList()` because the output is `List<Long>`; if you only need to sum or filter offsets, keep them in a `LongStream` to avoid boxing.

### Using `IntStream` for Integer Column Checks

```java
import java.util.IntSummaryStatistics;
import java.util.stream.IntStream;

int[] responseCodes = {200, 200, 503, 429, 200};
long failures = IntStream.of(responseCodes)
    .filter(code -> code >= 400)
    .count();
IntSummaryStatistics stats = IntStream.of(responseCodes)
    .summaryStatistics();

if (failures != 2L
        || stats.getCount() != 5L || stats.getMax() != 503) {
    throw new AssertionError("Wrong response code statistics");
}
```

Never treat the average response code as a business KPI when HTTP status codes are **categorical codes** rather than quantitative variables with a valid arithmetic mean. Primitive streams simplify computation, yet **they do not turn a meaningless formula into a meaningful KPI**.

### Index-Based Sliding Windows

A width-3 sliding average on a small array:

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] observations = {2, 4, 6, 8, 10};
int width = 3;
if (width <= 0 || width > observations.length) {
    throw new IllegalArgumentException("Invalid width");
}
double[] rollingAverage =
    IntStream.rangeClosed(0, observations.length - width)
        .mapToDouble(start ->
            Arrays.stream(
                observations, start, start + width
            ).average().orElseThrow()
        )
        .toArray();

if (!Arrays.equals(rollingAverage, new double[] {4.0, 6.0, 8.0})) {
    throw new AssertionError("Wrong rolling averages");
}
```

This is a **positional sliding window on a finite array**, not an **event-time streaming window**: there are no watermarks, late events, key partitions, or pending state. On large inputs, recomputing `width` elements per window takes O(n × width); consider prefix sums or a running sum with overflow/precision guards and contract-based window management instead of assuming concise stream code is algorithmically optimal.

## 12. `LongStream` for Offsets, Counts, and Bounded Money

In batch and incremental processing, **offsets, byte counts, and large event volumes** frequently exceed `int` range. `LongStream.range` generates `long` index sequences without creating a `List<Long>`.

### Splitting a Source into `[from, to)` Intervals

```java
import java.util.List;
import java.util.stream.LongStream;

record Chunk(long from, long toExclusive) {}

long total = 25L;
long chunkSize = 10L;
long count = total / chunkSize
    + (total % chunkSize == 0 ? 0 : 1);

List<Chunk> chunks = LongStream.range(0L, count)
    .mapToObj(i -> {
        long from = Math.multiplyExact(i, chunkSize);
        long to = from + Math.min(chunkSize, total - from);
        return new Chunk(from, to);
    })
    .toList();

if (!chunks.equals(List.of(
        new Chunk(0, 10),
        new Chunk(10, 20),
        new Chunk(20, 25)))) {
    throw new AssertionError("Incorrect chunks");
}
```

**Interval soundness:** Every interval is half-open with zero gaps and zero overlaps in the example. Still, **generating chunk descriptors is not processing and committing chunks**. When workers run concurrently, `[20, 25)` can finish before `[10, 20)`; a contiguous checkpoint frontier **must never advance past an unconfirmed chunk**.

### Reducing Partial Totals Safely

```java
import java.util.List;
import java.util.stream.LongStream;

List<Long> partialCents = List.of(1200L, 3400L, 700L);
long totalCents = partialCents.stream()
    .mapToLong(Long::longValue)
    .reduce(0L, Math::addExact);

if (totalCents != 5300L) {
    throw new AssertionError("Incorrect cents");
}
```

With **partial sums** across partitions, you must ensure each partition/chunk is merged **exactly once**. If a worker retries a chunk after a sink timeout, the same partial value may appear twice; `LongStream.reduce` has no idempotency key to detect that. Storage layers need `(runId, chunkId, groupKey, version)` or another stable effect ID and commit marker.

### `count()` Returns `long` Yet Does Not Replace Uniqueness

`IntStream.count()` returns `long` even when elements are `int`. Under duplicate deliveries, `count()` counts **elements in the current stream**, not unique event IDs. For `distinctCount` by `eventId`, retain identity and deduplicate properly; never call `LongStream.distinct()` on monetary amounts, as two genuine transactions can share `amountCents`.

### Timestamp Boundaries

Unix timestamps in epoch millis fit in `long`, yet you must not slice every window via `offset = millis / 3_600_000` and blindly assume that matches a business timezone. Define **event-time vs. processing-time**, UTC vs. timezone/locale, daylight saving rules, and window inclusivity. `LongStream` supplies a numeric domain, **not a time policy**.

## 13. `DoubleStream` for Measurement Statistics, Not Every Number

`DoubleStream` fits:

- Temperature statistics, floating-point latencies, sensor signals, and numerical modeling.
- Metrics with defined precision/tolerance bounds.
- Filtering finite values and computing min/max/average/statistics on measured series.

Keep these distinctions clear:

| Question | Rule |
|---|---|
| Can `NaN` occur? | Apply validation or missing-data policy; never silently map to `0` |
| Is `Infinity` valid? | If not, route to rejected metrics/quarantine |
| Need bit-identical parallel results? | Fix reduction order/algorithm or switch numeric representation |
| Need exact money/decimals? | Use `long cents` or `BigDecimal` |
| What does empty input mean? | `average()` returns empty `OptionalDouble`; do not default to `0` |
| Multiple partitions? | Merge precision-aware sum/count; never average averages |

### Computing Ratios from Counts

```java
import java.util.stream.IntStream;

int[] outcomes = {1, 0, 1, 1, 0}; // 1=success, 0=failure.
long total = outcomes.length;
long successful = IntStream.of(outcomes)
    .filter(value -> value == 1)
    .count();

double rate = total == 0
    ? Double.NaN
    : (double) successful / total;

if (Math.abs(rate - 0.6) > 1.0e-12) {
    throw new AssertionError("Wrong success rate");
}
```

Here `Double.NaN` represents **an undefined rate when the sample is empty**. In real outputs, prefer an explicit `OptionalDouble` or a `NO_DATA` status depending on the schema. Many JSON/database formats disallow `NaN`/`Infinity` as standard numbers; define serialization and validation policies accordingly.

### Do Not Double-Count Replayed Readings

Suppose the same sensor reading is redelivered. `DoubleStream.average()` includes it **twice** if the input contains two copies; `average()` cannot tell it is a replay. When computing over "one unique measurement per eventId", resolve event identity/version before building the `DoubleStream` from accepted values.

## 14. A Stream Is Single-Use, Not a Collection

`IntStream`/`LongStream`/`DoubleStream` likewise obey **single-use** semantics: one terminal operation consumes the stream, and you must not run a second terminal operation on the same pipeline.

```java
import java.util.stream.IntStream;

IntStream numbers = IntStream.of(2, 4, 6);
int sum = numbers.sum();

// WRONG: numbers has already been consumed.
// long count = numbers.count(); // May throw IllegalStateException.

// RIGHT: create a new pipeline or use summaryStatistics once.
var stats = IntStream.of(2, 4, 6).summaryStatistics();
long count = stats.getCount();
```

Some implementations throw `IllegalStateException` on reuse; do not write code relying on the exact exception timing because the stream spec simply enforces single-use. If the source is a snapshotted collection, invoke `source.stream()` per pass; if the source is a one-shot reader/network stream, design **a single terminal pass** that gathers all required metrics or safely tees/materializes within memory bounds.

### Streams Are Lazy and Lambdas Run Only When Needed

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger seen = new AtomicInteger();
IntStream pipeline = IntStream.range(0, 5)
    .map(x -> {
        seen.incrementAndGet();
        return x * 2;
    });

if (seen.get() != 0) {
    throw new AssertionError("Intermediate op should be lazy");
}

int first = pipeline.findFirst().orElseThrow();
// findFirst() need not traverse all 5 elements.
```

**Never** rely on lambda invocation counts to record event receipt, count processed inputs, or advance checkpoints. Terminals like `findFirst`/`anyMatch` **short-circuit**, and `count` on a sized source may optimize away intermediate `map` calls entirely. Only perform side effects under explicit contracts outside the stream or within a well-defined terminal collector/reduction.

## 15. Infinite Streams and Short-Circuiting Operations

Primitive streams support **infinite** sources such as `generate` and `iterate`:

```java
import java.util.Arrays;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

int[] firstSquares = IntStream.iterate(
        0, i -> i + 1
    )
    .limit(5)
    .map(i -> Math.multiplyExact(i, i))
    .toArray();

long[] powersOfTwo = LongStream.iterate(
        1L, x -> x <= 16L, x -> x * 2L
    ).toArray();

if (!Arrays.equals(firstSquares, new int[]{0,1,4,9,16})
        || !Arrays.equals(powersOfTwo,
            new long[]{1,2,4,8,16})) {
    throw new AssertionError("Wrong bounded sequences");
}
```

The three-argument `iterate(seed, predicate, next)` was added in Java 9; here the sequence stops before exceeding `16`. Without a stopping predicate or `limit`, a terminal like `toArray()` or `sum()` may never finish or may exhaust resources.

### `limit` Must Be Placed in the Right Position

```java
// Bound the number of elements taken from source:
int[] firstTen = IntStream.iterate(0, i -> i + 1)
    .limit(10)
    .toArray();
```

On an infinite source with `distinct()` over constant values, `limit` may never collect `n` distinct elements; with `sorted()`, the runtime must consume the whole source to establish order, so `sorted` before `limit` on an infinite stream **may never terminate**. Never rely solely on a terminal operation name for termination bounds.

### `takeWhile` and `dropWhile`

```java
import java.util.Arrays;
import java.util.stream.IntStream;

int[] prefix = IntStream.of(2, 4, 7, 1, 8)
    .takeWhile(x -> x < 7)
    .toArray(); // [2, 4], stops at 7.

int[] tail = IntStream.of(2, 4, 7, 1, 8)
    .dropWhile(x -> x < 7)
    .toArray(); // [7, 1, 8], keeps 1 after the boundary.

if (!Arrays.equals(prefix, new int[]{2,4})
        || !Arrays.equals(tail, new int[]{7,1,8})) {
    throw new AssertionError("Wrong take/drop while semantics");
}
```

**Do not confuse `takeWhile(predicate)` with `filter(predicate)`.** `takeWhile` takes the **contiguous prefix** of an ordered stream up to the first non-matching element; `filter` inspects and retains matching elements afterward. On **unordered/parallel** streams, check exact prefix guarantees and performance characteristics in the API contract rather than assuming sequential loop behavior.

## 16. `parallel()` Does Not Turn a Stream into a Distributed Pipeline

`IntStream.parallel()`, `LongStream.parallel()`, and `DoubleStream.parallel()` enable **in-JVM multi-threaded execution**. The Stream API can split a source, execute tasks on multiple threads, and merge results. It does **not** create a cluster runtime: there is no cross-machine partition ownership, no built-in broker offsets, network shuffle, state checkpoints, watermarks, or exactly-once sinks.

```java
import java.util.stream.LongStream;

long sum = LongStream.rangeClosed(1L, 100_000L)
    .parallel()
    .reduce(0L, Math::addExact);

if (sum != 5_000_050_000L) {
    throw new AssertionError("Wrong parallel reduction");
}
```

Non-overflowing integer addition is mathematically associative with identity `0`, allowing partial sums to merge cleanly. `Math.addExact` checks overflow, yet if data mixes huge positive and negative numbers, an **intermediate partial sum** can overflow under certain splits even when the final sum fits in `long`; to guarantee schedule-independent correctness, use a wider numeric type or prove bounds.

### Conditions for Parallel Reduction

A parallel reducer needs:

1. **Valid identity**: `0` for addition, `1` for multiplication (watch overflow).
2. **Associativity** of the combiner under the chosen representation (accounting for float rounding and overflow).
3. **No shared side effects** or cross-element order dependencies.
4. **Correct semantics** of `filter`/`map` across splits.
5. **Clear distinction between partial results and committed results** when publishing externally.

### Avoid Shared Mutable Accumulators

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> unsafe = new ArrayList<>();

// DO NOT do this: multiple workers adding to an unsynchronized ArrayList:
// IntStream.range(0, 1_000_000)
//     .parallel().forEach(unsafe::add);

// A valid way to collect results:
List<Integer> safe = IntStream.range(0, 1_000)
    .parallel()
    .boxed()
    .toList();

if (safe.size() != 1_000 || safe.get(0) != 0
        || safe.get(999) != 999) {
    throw new AssertionError("Unexpected encounter order");
}
```

`IntStream.range` has encounter order, so `boxed().toList()` on the ordered stream preserves logical order. `parallel().forEach(...)` **does not guarantee order** and unsynchronized mutations to `ArrayList` race. `forEachOrdered` preserves encounter order when the source is ordered, yet **does not make internal I/O idempotent or transactional**.

### Never Assume "Parallel Is Always Faster"

Parallel streams pay task-splitting, merging, scheduling, and thread-coordination overhead. On small inputs, trivial lambdas, or I/O-bound sinks, parallel execution can be **slower** or overload databases, downstream APIs, and GC. Never treat `parallel()` as a substitute for:

- Bounded in-flight remote requests.
- Bounded queues and backpressure.
- Partitioning by key/window with state ownership.
- Idempotent outputs, checkpoints, and error retries.

Benchmark **durably committed throughput**, heap usage, CPU, p95/p99 latency, queue depth, and overload—not just an in-memory `sum()`.

## 17. `reduce` and `collect` for Custom Statistics

To capture both count and sum from a `LongStream` without creating an object per element, use **primitive `collect`**:

```java
import java.util.stream.LongStream;

final class LongTotals {
    long count;
    long sum;

    void add(long value) {
        count = Math.addExact(count, 1L);
        sum = Math.addExact(sum, value);
    }

    void combine(LongTotals other) {
        count = Math.addExact(count, other.count);
        sum = Math.addExact(sum, other.sum);
    }
}

LongTotals totals = LongStream.of(100L, 250L, 150L)
    .collect(LongTotals::new, LongTotals::add, LongTotals::combine);

if (totals.count != 3L || totals.sum != 500L) {
    throw new AssertionError("Incorrect primitive collect");
}
```

`LongStream.collect(supplier, objLongConsumer, biConsumer)` provides each task its own **result container** per contract and merges containers with the combiner. This is the standard mutable-reduction pattern; **never** share one singleton `LongTotals` across all workers.

### When Is a Custom Collector Unnecessary?

`LongStream.summaryStatistics()` already provides count, sum, min, max, and average in a single pass, though **without optional overflow detection**. When basic summary metrics suffice within bounds, use the built-in API. When multi-dimensional business metrics or strict overflow checks are required, a custom accumulator/collector fits better.

### `reduce` Does Not Replace Group-By

A `LongStream` holds only `long` values. If sums are needed per `(tenant, category, window)`, retain the record/key until grouping:

```java
import java.util.Map;
import java.util.stream.Collectors;

record Reading(String tenant, long durationMillis) {}
var readings = java.util.List.of(
    new Reading("T1", 100L),
    new Reading("T2", 200L),
    new Reading("T1", 300L)
);

Map<String, Long> perTenant = readings.stream()
    .collect(Collectors.groupingBy(
        Reading::tenant,
        Collectors.summingLong(Reading::durationMillis)
    ));
```

`Collectors.summingLong` is convenient yet **still risks `long` overflow**. For strict overflow checks, merge with `Math.addExact` or use a safer accumulator. Also, if inputs contain duplicate deliveries, a collector unaware of `eventId` will sum the same event twice; check identity upstream.

## 18. Boxing/Unboxing, Memory Cost, and Optimization Choices

Primitive streams avoid per-element wrapper allocation in numeric stages, yet **actual runtime cost depends on** JIT compilation, escape analysis, source, collector, and dataset size. For example:

```java
import java.util.stream.IntStream;

long efficient = IntStream.range(0, 1_000_000)
    .asLongStream()
    .reduce(0L, Math::addExact);

long potentiallyMoreBoxing = IntStream.range(0, 1_000_000)
    .boxed()
    .mapToLong(Integer::longValue)
    .reduce(0L, Math::addExact);
```

Both compute the same total. The second pipeline boxes into `Integer` and unboxes back to primitive, potentially adding overhead (though it is not automatically slower on every JVM). **JIT may optimize part of it away**, yet skipping unnecessary boxing keeps purely arithmetic code clearer.

### When Is Boxing Necessary?

Accept boxing when:

- Returning API collections like `Map<Key, Long>` or `List<Integer>`.
- Grouping by object keys.
- Modeling nullable values (though explicit result types are preferable).
- Calling generic APIs lacking primitive specializations.

Never eliminate wrappers by **discarding event identity** or converting large integers into `double`. Business data correctness outranks micro-optimization.

### What People Commonly Measure Wrong

| Measuring only | Fails to show |
|---|---|
| Nanoseconds of `sum()` on an in-heap array | Network, disk, parsing, validation, and sink latency |
| Average worker CPU | Hot keys, tail latency, backpressure |
| Rows passed through `map` | Rows durably committed |
| Peak GC in one warm microbenchmark | Recoverability, checkpointing, backfill |
| `parallel()` speed on a single box | Cluster throughput after shuffle, state, and retries |

If a pipeline reads from a database and runs `mapToLong`, the bottleneck is likely I/O or joins/skew rather than boxing. Measure **allocation rate, GC, throughput, end-to-end confirmed sink writes, and pending bytes** before tuning.

## 19. Streams from I/O: Closing Resources and Handling Read Errors

Primitive streams backed by arrays or collections rarely hold external resources. However, a `Stream<String>` from `Files.lines` holds an **open file handle**, and even after `mapToLong`, the underlying stream must still be closed. A terminal operation **does not automatically close** I/O-backed streams.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long totalCharacterUnits(Path path) throws IOException {
    try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
        return lines
            .mapToLong(String::length)
            .reduce(0L, Math::addExact);
    }
}
```

This returns total **UTF-16 code units** across lines, not code points or file bytes. For Unicode code points, compute `line.codePoints().count()` per line; for byte sizes, use the appropriate file API and clarify newline/encoding rules.

### Errors Mid-Read

During a terminal operation, an I/O failure can occur **after partially reading the file**. If early lines already triggered side effects and the file is replayed, the sink must be idempotent. Computing an aggregate in memory and writing **a single result after a full read succeeds** avoids partial external effects, yet still requires source consistency checks if the file can mutate mid-read.

**Never** assume a file stays immutable merely because a stream opened it. If the file can change concurrently, require a snapshot, copy, lock, manifest, or consistent-source contract. Multi-file batches must pin a fixed set of source files and versions without mixing revisions.

### Do Not Close the Stream Too Early

```java
// Never return a stream from Files.lines() after exiting try:
// try (Stream<String> lines = Files.lines(path)) {
//     return lines.mapToLong(String::length); // Stream is closed outside try.
// }
```

**Consume within the resource scope**, or design an abstraction that transfers resource ownership explicitly. For huge files, process bounded chunks with concrete error/retry semantics rather than materializing the entire file as a `List`.

## 20. From Primitive Streams to Event-Time and Window Processing

`LongStream` can represent epoch millis, window starts, and source offsets, yet **a `long` number alone is not full time semantics**. `DATA_PROCESSING` must distinguish:

- **Event-time:** when the event actually occurred per its accepted timestamp.
- **Processing-time:** when an operator processes the event.
- **Ingestion-time:** when the system ingests the data.
- **Watermark:** an event-time progress marker telling operators when triggers/cleanup may fire per policy.
- **Allowed lateness:** how long late updates or corrections remain permitted.

```text
Event e1: eventTime 10:01, arrives 10:02
Event e2: eventTime 10:04, arrives 10:04
Watermark: 10:05 -> emit window [10:00,10:05)
Event e3: eventTime 10:03, arrives 10:06

e3 still belongs to [10:00,10:05), even though it arrives after initial emission.
```

Never sort a `LongStream` of epoch millis and assume a streaming pipeline now has window correctness. Events can arrive out of order, sources can replay, partition watermarks advance independently, and emitted windows can receive updates after `INITIAL`.

### Bucketing UTC Hours with Integers

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.stream.LongStream;

List<Instant> times = List.of(
    Instant.parse("2026-11-28T10:01:00Z"),
    Instant.parse("2026-11-28T10:59:59Z"),
    Instant.parse("2026-11-28T11:00:00Z")
);

long[] windowStarts = times.stream()
    .mapToLong(t ->
        t.truncatedTo(ChronoUnit.HOURS).toEpochMilli()
    )
    .toArray();

if (windowStarts.length != 3
        || windowStarts[0] != windowStarts[1]
        || windowStarts[1] == windowStarts[2]) {
    throw new AssertionError("Wrong UTC hour windows");
}
```

Here `LongStream` holds **epoch millis after bucketing**, not an event-time window engine. For business timezones, daylight saving transitions, and pre-epoch timestamps, use proper time policies and APIs; `Instant.truncatedTo(HOURS)` pins **fixed UTC hour windows**.

### When Publishing Window Revisions v1, v2, and v3

```text
resultKey=(tenant=T1,group=BOOK,windowStart=10:00,windowEnd=10:05)
v1 INITIAL: count=2, sumCents=3000
v2 UPDATE : count=3, sumCents=4000
v3 FINAL  : count=3, sumCents=4000
```

If downstream reads `3000, 4000, 4000` and calls `LongStream.sum()`, the resulting `11000` **is not the window's revenue**. Those are three **state versions**, not three independent transactions. The sink needs versioned UPSERT/changelog semantics, or consumers must apply retractions/updates properly and read only the effective version.

## 21. How Far Do Primitive Streams Go in Batch, Streaming, and Distributed Processing?

### Finite Batches

Batches have a **pinned source set**, making `IntStream.range` for indexing, `LongStream.range` for chunking, and `DoubleStream` for column stats convenient. Even then, you still need:

1. Fixed source snapshots/cutoffs rather than reading files/tables mutating freely.
2. Validation and rejected branches so records are never silently dropped.
3. Stable event IDs and chunk IDs for safe retries.
4. Correct grouping/join grain retaining tenant, timestamp, and reference version.
5. Committed output snapshots/manifests before advancing progress/checkpoints.
6. Count/sum reconciliation over identical snapshots and precisions.

```text
Batch input snapshot S1
  -> parse+validate records
  -> record Stream / primitive maps
  -> grouping/join / LongStream reduction
  -> immutable output by group
  -> idempotent sink or transaction
  -> confirmed chunk frontier
```

**Primitive streams are usually one computational step inside a batch, not the transactional boundary.**

### Continuous Streaming

Java's `IntStream`/`LongStream`/`DoubleStream` **are not a message streaming engine**. The standard Stream API offers pull-based traversal over a source; it provides no built-in consumer groups, distributed offsets, watermarks, state backends, retractions, or cross-broker backpressure. Primitive streams can be used **inside a micro-batch, timer callback, or keyed processing function**, while event/state lifecycles remain governed by the application/runtime.

Example:

```text
Partition consumer receives bounded batch
  -> select values with mapToLong
  -> calculate partial aggregates
  -> merge keyed state with eventId/revision guard
  -> create versioned output
  -> commit sink/checkpoint by runtime protocol
```

Never replace a streaming framework with `LongStream.generate(...).parallel()`. Handling idle sources, crashes/rebalances, and late data requires contracts outside the Stream API.

### Multi-Worker Distributed Processing

Across cluster workers:

```text
Worker A: LongStream amounts for partition 0 -> partialSumA
Worker B: LongStream amounts for partition 1 -> partialSumB
Worker C: LongStream amounts for partition 2 -> partialSumC
                        |
                        v
      validate partition identity, version and commit receipts
                        |
                        v
           merge exactly one partial per partition
```

Within a single run, the mathematical total may be `partialSumA + partialSumB + partialSumC`. However:

- If Worker A restarts and replays `partialSumA`, the reducer must distinguish a **replay** from a **valid new partition**.
- If Worker B uses a different reference snapshot than A/C, partial summaries may be **incomparable**.
- With `double`, combine order can affect rounding; enforce a precision policy.
- If a join produces N:M fan-out, output multiplicity follows the contract; never mask duplicates with `distinct(amount)`.
- If one partition has not committed, never finalize the whole batch from another partition's `maxOffset`.

**`parallel()` inside each worker does not establish "exactly-once per partition"**. Distributed pipelines need stable partition/chunk keys, ownership epochs, idempotent sinks, checkpoints, and fencing across rescaling.

## 22. Backpressure and Pitfalls Mixing Primitive Streams with Async I/O

A primitive pipeline can inadvertently launch millions of tasks:

```java
import java.util.concurrent.CompletableFuture;
import java.util.stream.IntStream;

// Valid syntax, yet UNSAFE for millions of events:
var futures = IntStream.range(0, 1_000_000)
    .mapToObj(i -> CompletableFuture.supplyAsync(
        () -> Math.multiplyExact(i, 2)
    ))
    .toList();

// .toList() creates all futures before waiting for completion.
// CompletableFuture.allOf(...).join() afterward does NOT limit in-flight work.
```

`IntStream.range` is lazy, yet terminal `.toList()` eagerly **submits one million tasks** with no downstream backpressure. If those tasks invoke databases or HTTP endpoints, they can exhaust threads, queues, and memory or overwhelm downstream services.

### Bounding Actual Concurrently Running Work

Options:

- Partition the source into **finite chunks** with **bounded outstanding chunks**.
- Use a `ThreadPoolExecutor` with a **bounded queue** and explicit rejection policy.
- Use a `Semaphore` to cap **in-flight requests**, holding permits until async operations complete per contract.
- If the source supports pause/demand signaling, propagate backpressure upstream.
- Enforce timeouts, retry budgets with backoff/jitter, and explicit `UNKNOWN_COMMIT` handling.
- Never ACK/checkpoint data before it is durably written or handed off.

**Capping threads does not cap in-flight remote requests** when `writeAsync` returns a `Future` immediately. If the remote side continues executing after client timeout, releasing the permit at timeout alone does not guarantee a remote concurrency limit; pair with cancellation/confirmation protocols or tracking of unknown operations.

### How Many Chunks Should You Generate?

`LongStream.range(0, chunkCount).mapToObj(...)` can generate chunks, yet **you need not collect all of them into a `List`** if there are billions of chunks. Use a bounded scheduler/iterator yielding chunks on demand while storing progress and commit metadata separately. Choosing chunk size (e.g., 1000 rows) trades off:

- Too small: high scheduling/metadata overhead.
- Too large: costly retries and higher heap/staging memory.
- Too many concurrent chunks: queue/remote in-flight overload.

Benchmark **durably committed throughput, recovery time, queue bytes, and memory**, not raw `mapToLong`/sec rates.

## 23. Common Mistakes When Using Primitive Streams

| Code or Assumption | Why Dangerous | Remedy |
|---|---|---|
| `IntStream.sum()` for large totals | `int` overflow | `asLongStream` when sufficient, `addExact`, or `BigInteger` |
| `LongStream.sum()` for unbounded money | Silent `long` wrap-around | `reduce(Math::addExact)`, domain bounds, or `BigDecimal` |
| `amountDouble = (double) longCents` | Loses exact integer precision | Keep `long cents` or `BigDecimal` |
| `DoubleStream.average().orElse(0)` | Conflates missing data with 0 average | Preserve `Optional`/status/count |
| Silently filtering `NaN` | Drops evidence of bad measurements | Count rejections and quarantine per policy |
| `takeWhile` instead of `filter` | Stops at prefix, misses valid later items | Choose operation matching semantics |
| `rangeClosed(0, list.size())` | Index out of bounds | `range(0, list.size())` |
| Calling `count()` then `sum()` on same stream | Streams are single-use | Recreate stream or use `summaryStatistics` |
| Calling DB inside `peek` | Lazy/short-circuit/parallel skips or reorders | Run transactional/idempotent side effects outside stream |
| `parallel().forEach(sharedList::add)` | Data race on mutable list | Stateless map + collector / owner synchronization |
| Assuming `parallel()` is always faster | Overhead and downstream overload | Benchmark and bound concurrency |
| `boxed().distinct()` on amounts to dedup | Distinct real transactions can match amount | Deduplicate by event identity |
| Merging partial averages via average-of-averages | Skewed when partition sizes differ | Merge weighted `(sum, count)` |
| `DoubleStream.sorted()` with `NaN` | Sorting does not turn invalid data valid | Validate finite values + missing policy |
| Treating `Stream.toList()` as mutable | Java 17 returns an unmodifiable list | Wrap in `new ArrayList<>(...)` if mutation is needed |
| Assuming `Collectors.toList()` is immutable | No immutability contract guarantee | Use `Stream.toList()` / `toUnmodifiableList()` |
| Leaving `Files.lines` unclosed | File handle resource leak | `try (Stream<String> lines = ...)` |
| `range(...).boxed().toList()` for billions of items | Materialization OOM | Bounded lazy processing and chunks |
| Treating `LongStream.range` as committed offsets | Only generates numbers, writes no checkpoints | Durable progress/receipts/contiguous frontier |
| `DoubleStream` summing window updates v1/v2 | Sums state snapshots together | Versioned UPSERT/changelog/retraction |

### Do Not Confuse Arithmetic Bugs with Distributed-Processing Bugs

If a total turns negative from overflow, an idempotent sink **will not fix** the numeric bug. If a total doubles because a chunk replayed, changing `LongStream.sum` to `Math.addExact` **will not remove duplicates**. If a reference join omits `tenant`, using `parallel()` or immutable lists **will not fix** the wrong join key. Classify and test each bug class independently: arithmetic, identity, grain, state/time, transactions, and resource management.

## 24. Primitive Streams Testing Matrix in DATA_PROCESSING

Do not test only with three-element happy paths. A solid test suite covers **empty sets, numeric type boundaries, nulls, NaN/Infinity, grouping keys, single-use streams, parallelism, retries, and out-of-order arrivals**.

| Test | Input or Scenario | Expectation |
|---|---|---|
| Normal `IntStream.range` | `range(0, 5)` | `0, 1, 2, 3, 4` |
| `rangeClosed` boundaries | `rangeClosed(0, 2)` | `0, 1, 2` |
| Empty range | `range(5, 5)`, `range(7, 3)` | Zero elements |
| List indexing | `range(0, list.size())` | No out-of-bounds error |
| `IntStream.sum` overflow | `MAX_VALUE + 1` | Wraps around; code must handle safely |
| Widening before sum | `asLongStream` over large `int`s | Exact value when sum fits in `long` |
| `LongStream.sum` overflow | `MAX_VALUE + 1` | Test catches/avoids trusting unchecked `sum()` |
| `Math.addExact` | Sum exceeds `long` | Throws `ArithmeticException`; no bad publish |
| Multiplying `int` values | `1_000_000 × 10_000` | Cast before multiply or use `multiplyExact` |
| `BigDecimal` decimals | `0.10 + 0.20 + 1.35` | Exact `1.65` per scale/rounding policy |
| Empty average | `IntStream.empty().average()` | Empty `OptionalDouble` |
| Empty min | `LongStream.empty().min()` | Empty `OptionalLong` |
| Finite `DoubleStream` | `20, 21.5, 19.5` | Sum `61`, count `3` within tolerance |
| Sensor `NaN` | `20, NaN, 21` | Never silently treat `NaN` as `0` |
| Infinity | Infinite sensor reading | Validation/quarantine or explicit policy |
| `-0.0` | Min of `+0.0` and `-0.0` | Matches `Math.min` semantics |
| Small float rounding | `0.1 + 0.2` | Do not compare via `==` when tolerance applies |
| Parallel `double` | Same data, different worker counts | Do not assume bit-identical results |
| Primitive-to-object | `mapToObj` | Preserves index/identity and output record |
| Boxing | `boxed()` | Preserves values; measure overhead |
| Nested group/join | Same SKU across two tenants | Tenants never mixed |
| Duplicate event ID | Two events sharing same ID | Proper replay/conflict handling |
| Duplicate N:1 dimension | Two reference rows sharing same key | Raise cardinality error; never pick arbitrarily |
| N:M join | One fact matching multiple rows | Preserves expected output multiplicity |
| Stream single-use | Two terminals on same stream | Design avoids reuse |
| Lazy `map` | Pipeline with no terminal | Required side effects do not execute |
| Short circuit | `findFirst`/`anyMatch` | May not traverse every element |
| `takeWhile` vs `filter` | Matching element after failing element | Results differ per contract |
| Infinite stream | `iterate(...).limit(n)` | Terminates without unbounded materialization |
| Parallel shared mutable | `forEach(sharedList::add)` | Disallow unsynchronized shared mutations |
| Ordered parallel output | Ordered `range().boxed().toList()` | Preserves encounter order |
| File source | `Files.lines` | Stream closed cleanly in scope |
| Chunk range | `LongStream.range` for `[0, 10)`... | No overlaps/gaps by definition |
| Out-of-order chunk completion | Chunks 0, 2, 3 done; 1 pending | Checkpoint frontier stays at 1 |
| Window late event | `INITIAL` then `UPDATE` | Never sum two snapshot totals together |
| Stale CDC version | Newer revision then older revision | State/output never regresses |
| Stream source replay | Same event ID redelivered | Sink/state avoids double effect |
| Downstream overload | One million futures/remote calls | Bounded in-flight work and backpressure |

### Additional Boundary Assertions in Java 17

Self-contained examples:

```java
import java.util.OptionalDouble;
import java.util.stream.DoubleStream;
import java.util.stream.IntStream;
import java.util.stream.LongStream;

if (IntStream.range(5, 5).count() != 0L
        || LongStream.range(10, 7).count() != 0L) {
    throw new AssertionError("Range should be empty");
}

OptionalDouble none = DoubleStream.empty().average();
if (none.isPresent()) {
    throw new AssertionError("Empty average must be absent");
}

boolean overflowDetected = false;
try {
    LongStream.of(Long.MAX_VALUE, 1L)
        .reduce(0L, Math::addExact);
} catch (ArithmeticException expected) {
    overflowDetected = true;
}
if (!overflowDetected) {
    throw new AssertionError("Checked sum did not detect overflow");
}

double[] noisy = {0.0, Double.NaN, Double.NEGATIVE_INFINITY};
long rejected = DoubleStream.of(noisy)
    .filter(x -> !Double.isFinite(x))
    .count();
if (rejected != 2L) {
    throw new AssertionError("Invalid reading count");
}
```

### Real Data Tests Must Verify Progress and Output Together

A unit test for `LongStream.sum()` does not prove:

- A chunk was durably written before its checkpoint.
- Stream/event IDs are properly deduplicated across deliveries.
- Multiple workers merge partial sums **once per partition**.
- Reference snapshots agree across all join workers.
- Late events update the active target window correctly.
- `DoubleStream.average()` exports with consistent precision/rounding across engines.

For production, run integration tests: kill processes **after sink commit yet before offset commit**, replay inputs, vary worker counts, inject network timeouts, introduce key skew, validate output against authoritative source snapshots, compare `attempted/committed/replayed/rejected` metrics, and monitor memory/backpressure.

## 25. Checklist for Choosing `IntStream`, `LongStream`, or `DoubleStream`

1. **Numbers or records?** If you still need `tenant, eventId, sku, eventTime`, stay on `Stream<Record>` until arithmetic is actually needed.
2. **Value domain?** Does `int` fit indices/small counts, `long` fit offsets/bounded cents, and `double` fit measurements accepting rounding error?
3. **Source?** Are `IntStream.of/range`, `LongStream.range`, `Arrays.stream(double[])`, or `Stream<Record>.mapToLong` appropriate?
4. **Range boundaries?** Use half-open `range` or inclusive `rangeClosed`; any off-by-one risk?
5. **Bounded element count?** Could `boxed().toList()` accidentally materialize billions of elements?
6. **Avoid needless boxing?** Did you use `mapToInt/mapToLong/mapToDouble` rather than allocating boxed lists only to call `sum`?
7. **When to return to object streams?** Do you need `mapToObj` to reattach IDs, keys, and timestamps, or use grouping collectors?
8. **Overflow?** Are `int`/`long` sums, `unitPrice × quantity`, and counts guarded with bounds and `Math.addExact/multiplyExact` or wider numeric types?
9. **Decimal precision?** Do monetary values use `long cents`/`BigDecimal` rather than `double`?
10. **Empty inputs?** `average/min/max` return `Optional`; are "no data" and `value = 0` distinguished?
11. **`NaN`/Infinity?** Are `Double.isFinite`, rejected branches, serialization rules, and metrics handled?
12. **Associativity error?** Do parallel `double` sums need an explicit precision/reproducibility/ordering contract?
13. **Single-use stream?** Are `count` and `sum` accidentally invoked on the same stream instance?
14. **Lazy/short-circuit?** Are `peek` or `map` performing required side effects that optimizations might skip?
15. **Associative reduction?** Do `reduce`/`collect` have valid identities/combiners without shared mutable accumulators in parallel?
16. **Grouping and join cardinality?** Does primitive reduction run **after** tenant/key validation and contractual fan-out checks?
17. **Deduplication?** Are `eventId/sourceId/revision` checked rather than using `distinct(amount)` to discard real transactions?
18. **Event-time?** Have numeric timestamps been distinguished from watermarks, allowed lateness, session/interval joins, and window updates?
19. **Chunks/progress?** `LongStream.range` only creates offsets; are commit markers, confirmed frontiers, and replay handled?
20. **I/O sources?** Are `Files.lines`/resource-backed streams closed properly in scope with snapshot consistency guaranteed?
21. **Async/backpressure?** Are in-flight tasks/bytes bounded with retry budgets and source pause instead of submitting unbounded futures?
22. **Distributed execution?** Are partition ownership, source/reference snapshots, checkpoints, idempotent sinks, and fencing enforced outside `parallel()`?
23. **Testing?** Have empty inputs, boundaries, overflow, non-finite floats, duplicate IDs, parallelism, late events, crashes/retries, and overload been tested?
24. **Output reconciliation?** Are counts/sums verified at the right grain/cutoff/units without adding `INITIAL`/`UPDATE`/`FINAL` snapshots together?

## 26. Conclusion

**`IntStream`, `LongStream`, and `DoubleStream`** let the Java Stream API process primitive numeric sequences clearly and efficiently: `IntStream` for indices, integer codes, and `int` transforms; `LongStream` for offsets, large counts, and bounded integer sums; and `DoubleStream` for measurements and floating-point values under explicit error contracts. Operations such as `range`, `mapToLong`, `asLongStream`, `boxed`, `mapToObj`, `sum`, `average`, `summaryStatistics`, and `reduce` connect pipeline stages without unnecessary boxing where only arithmetic happens.

In `DATA_PROCESSING`, choosing a primitive stream must go hand in hand with **numeric accuracy and data semantics**. `sum()` does not check overflow automatically; `double` does not replace `BigDecimal` for money; `OptionalDouble.empty` is not an average of `0`; `NaN`/Infinity require explicit handling; `distinct(amount)` does not deduplicate events; and `parallel()` is not stateful, checkpointed distributed processing. Preserve business identity and join/group keys wherever needed, capture reproducible snapshots/versions, bound resources, and advance progress only when outputs and error branches are durably safe. When those boundaries are designed well, primitive streams serve as **clean, reconcilable, well-scoped arithmetic tools** across batch, streaming, and distributed pipelines rather than terse shortcuts that silently corrupt results.
