# Combining Two Aggregations with teeing

When designing **DATA_PROCESSING** pipelines using Java Collections and the Stream API, a list of transactions often needs to be aggregated into **multiple related results**: counting transactions while summing revenue; finding both the smallest and largest orders; or summing valid records while counting rejected ones. Opening two streams and calling `collect` twice works, yet repeats traversal, re-runs expensive upstream steps, or is impossible on **single-use sources**.

Since Java 12, **`Collectors.teeing`** feeds **each element of a stream** into **two downstream collectors**, and then combines **both finished results** with a `merger` function. In Java 17, it is a clean way to produce an **aggregated value object** without writing a custom multi-accumulator `Collector` for the common two-branch case.

This **Collector** chapter lesson covers syntax, mechanics, empty inputs, grouping/windowing, numeric precision, parallel compatibility, late data, and output verification. Examples connect to normalization, filtering, transformation, join, and aggregation pipelines in `DATA_PROCESSING`, distinguishing **in-heap computation results** from **checkpointed or durably persisted state** across batch, streaming, and distributed systems.

> **Guiding principle:** `teeing` combines **two aggregations over the same logical input** and invokes `merger` to build the final result. Keep both downstreams independent, specify each result's units, handle empty inputs, and use safe arithmetic. `teeing` **does not** deduplicate events, undo join fanout, turn the whole operation into a transaction, or guarantee exactly-once reading and writing.

## 1. Problem Statement: Needing Two Statistics from One Transaction Set

Suppose a batch contains four valid payments, normalized to **cents**:

| Event ID | Tenant | Category | Amount (cents) |
|---|---|---|---:|
| `e1` | T1 | BOOK | 1,000 |
| `e2` | T1 | BOOK | 2,000 |
| `e3` | T1 | OFFICE | 500 |
| `e4` | T2 | BOOK | 1,500 |

We want to return:

```text
count = 4
totalCents = 5000
averageCents = 1250
```

Two `collect` passes over a `List`:

```java
import java.util.List;
import java.util.stream.Collectors;

record Payment(String eventId, String tenantId,
               String category, long amountCents) {}

List<Payment> payments = List.of(
    new Payment("e1", "T1", "BOOK", 1000),
    new Payment("e2", "T1", "BOOK", 2000),
    new Payment("e3", "T1", "OFFICE", 500),
    new Payment("e4", "T2", "BOOK", 1500)
);

long count = payments.stream().collect(Collectors.counting());
long total = payments.stream().collect(
    Collectors.summingLong(Payment::amountCents)
);
```

This is **valid** on a small, stable `List`, yet creates and consumes **two distinct streams**, each traversing the collection separately. If the stream reads a file, broker adapter, or one-shot generator, you **cannot** reuse the same stream variable after a terminal operation.

### Single `collect` Pass with `teeing`

```java
import static java.util.stream.Collectors.*;

record CountAndTotal(long count, long totalCents) {}

CountAndTotal summary = payments.stream().collect(
    teeing(
        counting(),
        summingLong(Payment::amountCents),
        CountAndTotal::new
    )
);

if (!summary.equals(new CountAndTotal(4L, 5000L))) {
    throw new AssertionError("Wrong count/total");
}
```

A single terminal `collect` computes both `count` and `totalCents`. Each downstream still performs **its own work** on every element; complexity is not halved, nor are results cached for free.

## 2. Syntax and Generic Types of `Collectors.teeing`

Java 17 API form:

```java
static <T, R1, R2, R> Collector<T, ?, R> teeing(
    Collector<? super T, ?, R1> downstream1,
    Collector<? super T, ?, R2> downstream2,
    BiFunction<? super R1, ? super R2, R> merger
)
```

This is an **illustrative API signature**; in code call `Collectors.teeing(...)` or `import static java.util.stream.Collectors.teeing`.

| Component | Role | Example |
|---|---|---|
| `T` | Stream input element type | `Payment` |
| `downstream1` | Collector receiving every logical element | `counting()` → `Long` |
| `downstream2` | Collector receiving the same logical input | `summingLong(Payment::amountCents)` → `Long` |
| `R1` | Branch 1 result | `Long` |
| `R2` | Branch 2 result | `Long` |
| `merger` | Combines both collected results | `(count,total) -> new CountAndTotal(...)` |
| `R` | Final `collect` result | `CountAndTotal` |

Diagram:

```text
Stream<Payment> (same validated input)
                 |
                 v
       Collectors.teeing(...)
          /             \
         v               v
      counting()      summingLong(amountCents)
         |               |
     count: Long       total: Long
          \             /
           v           v
        merger(count,total)
                 |
                 v
       CountAndTotal(count,total)
```

`teeing` **does not** split the stream "half to collector A, half to collector B." It feeds **every element** to **both child collectors**; if the two branches need **two different subsets**, use `filtering` inside each downstream or an appropriate partitioning pattern.

### When Is `merger` Called?

`merger` receives **both final results after their downstream finishers have run**. It is not called per `Payment`. Never put per-event logic such as dedup, validation, or external DB updates inside `merger`. To inspect each element before both branches, normalize/validate in upstream `map/filter` or an earlier stage.

### Input Can Be a Single-Use Stream

```java
import java.util.stream.Stream;
import static java.util.stream.Collectors.*;

Stream<Payment> oneShot = Stream.of(
    new Payment("a", "T1", "BOOK", 100),
    new Payment("b", "T1", "BOOK", 200)
);

CountAndTotal value = oneShot.collect(
    teeing(counting(), summingLong(Payment::amountCents),
           CountAndTotal::new)
);

// Do not call oneShot.count() afterward; the stream is consumed.
```

When the input is `Files.lines` or an I/O-backed stream, having a single terminal operation is especially helpful, yet you **must still close resources** via `try-with-resources` and handle I/O failures per contract.

## 3. Creating Meaningful Results with Immutable Records

A `record` fits better than `Map<String,Object>` when the two statistics have distinct meanings:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Optional;

record CountAndTotal(long count, long totalCents) {
    CountAndTotal {
        if (count < 0 || totalCents < 0) {
            throw new IllegalArgumentException("Negative summary");
        }
    }

    Optional<BigDecimal> averageCents() {
        if (count == 0) {
            return Optional.empty();
        }
        return Optional.of(
            BigDecimal.valueOf(totalCents)
                .divide(
                    BigDecimal.valueOf(count),
                    4, RoundingMode.HALF_EVEN
                )
        );
    }
}
```

This snippet assumes **only non-negative amounts are summed**, so totals cannot be negative. For streams with refunds or negative adjustments, use a different value object and policy; never let a `totalCents >= 0` check reject valid business records.

### No Data Differs from Data Equal to Zero

```java
import java.util.stream.Stream;
import static java.util.stream.Collectors.*;

CountAndTotal empty = Stream.<Payment>empty()
    .collect(teeing(
        counting(),
        summingLong(Payment::amountCents),
        CountAndTotal::new
    ));

if (empty.count() != 0L
        || empty.totalCents() != 0L
        || empty.averageCents().isPresent()) {
    throw new AssertionError("Wrong empty semantics");
}
```

A batch with **zero payments** yields `count=0,total=0` and `average=missing`. Never default to "average = 0" because `0` is a valid average when zero-valued transactions or measurements exist; reporting schemas should distinguish **NO_DATA** from **VALUE_ZERO**.

### Designing Snapshots for Lineage

In real pipelines, the result record can carry additional metadata:

```text
SummaryEnvelope {
  tenantId
  groupKey
  windowStart/windowEnd
  sourceSnapshotId
  referenceSnapshotId
  transformVersion
  resultVersion
  CountAndTotal summary
}
```

`teeing` produces only `summary`; snapshot metadata, identity/tenant, and result versions must live **outside** or in a dedicated envelope record. Otherwise, identical `(count,total)` numbers from **two different sources or windows** can be mistaken for the same output.

## 4. How Does `teeing` Differ from `summarizingLong`?

`Collectors.summarizingLong` already collects `count,sum,min,max,average` in one collector:

```java
import java.util.LongSummaryStatistics;
import java.util.stream.Collectors;

LongSummaryStatistics stats = payments.stream()
    .collect(Collectors.summarizingLong(Payment::amountCents));

if (stats.getCount() != 4L || stats.getSum() != 5000L
        || stats.getMin() != 500L || stats.getMax() != 2000L) {
    throw new AssertionError("Wrong statistics");
}
```

**Do not reach for `teeing` just for `count` and `sum`** if a single `summarizingLong` already satisfies semantics. `teeing` shines when the two branches need **different result shapes**, such as:

- **Total revenue + full largest-order object** (`Long` + `Optional<Payment>`).
- **Rejected record count + accepted revenue sum** (two different filter predicates).
- **Set of distinct event IDs + event-time range** (`Set` + min/max).
- **Exact `BigInteger` revenue + count** (object reducer + counting).
- **A metric + reconciliation evidence/provenance** (retaining IDs for audit).

| Need | Often Simpler Tool |
|---|---|
| Only one sum | `mapToLong(...).sum()` or checked reducer |
| Count, sum, min, max, average of **one `long` column** | `summarizingLong` |
| Count all and sum one column | `teeing(counting(),summingLong(...),merger)` |
| Min/max **of original objects** | `teeing(minBy(...),maxBy(...),merger)` |
| Two metrics per group | `groupingBy(key,teeing(...))` |
| Two truly disjoint data buckets | `partitioningBy` or downstream `filtering` |
| Dozens of combined metrics | Custom collector or nested collectors, weighed for readability |

`summarizingLong` can still **overflow `long`** just like `summingLong`. Calling a collector "statistics" does not solve numeric precision or event replay.

## 5. Using `teeing` to Find Min and Max of Original Objects

When you need **the full order objects** rather than only min/max numeric values, use `minBy` and `maxBy`:

```java
import java.util.Comparator;
import java.util.Optional;
import java.util.stream.Collectors;

record Extremes(Optional<Payment> min, Optional<Payment> max) {}

Comparator<Payment> byAmountThenId =
    Comparator.comparingLong(Payment::amountCents)
        .thenComparing(Payment::eventId);

Extremes extremes = payments.stream()
    .collect(Collectors.teeing(
        Collectors.minBy(byAmountThenId),
        Collectors.maxBy(byAmountThenId),
        Extremes::new
    ));

if (extremes.min().isEmpty()
        || extremes.max().isEmpty()
        || !extremes.min().orElseThrow().eventId().equals("e3")
        || !extremes.max().orElseThrow().eventId().equals("e2")) {
    throw new AssertionError("Incorrect extremes");
}
```

With the `eventId` tie-breaker, `minBy` picks smallest amount then smallest ID, and `maxBy` picks largest amount then largest ID. Define a **tie-breaking policy** matching business rules; never rely on "whichever element arrived last," which changes under parallel execution or reordering.

### Empty Min/Max Yield `Optional.empty`

```java
Extremes none = java.util.stream.Stream.<Payment>empty()
    .collect(Collectors.teeing(
        Collectors.minBy(byAmountThenId),
        Collectors.maxBy(byAmountThenId),
        Extremes::new
    ));

if (none.min().isPresent() || none.max().isPresent()) {
    throw new AssertionError("Empty group should have no extremes");
}
```

Never call `Optional.get` on empty values. Reports should preserve **optional/missing** or explicit **NO_DATA** rather than fabricating a dummy `Payment` with `amount=0` that leaks into downstream sums.

## 6. Two Branches Can Apply Two Different Filter Rules

Suppose you want to **count rejected records** and **sum amounts of valid records** together. `teeing` **does not filter inputs per branch by itself**, yet pairs cleanly with `Collectors.filtering` (Java 9+) as downstreams:

```java
import java.util.List;
import java.util.stream.Collectors;

record Incoming(String eventId, boolean valid, long amountCents) {}
record Audit(long rejectedCount, long acceptedTotalCents) {}

List<Incoming> input = List.of(
    new Incoming("e1", true, 1000),
    new Incoming("e2", false, 9999),
    new Incoming("e3", true, 2000)
);

Audit audit = input.stream().collect(
    Collectors.teeing(
        Collectors.filtering(
            row -> !row.valid(),
            Collectors.counting()
        ),
        Collectors.filtering(
            Incoming::valid,
            Collectors.summingLong(Incoming::amountCents)
        ),
        Audit::new
    )
);

if (!audit.equals(new Audit(1L, 3000L))) {
    throw new AssertionError("Wrong accepted/rejected summary");
}
```

Here **the exact same three `Incoming` items** enter `teeing`; the left branch counts invalids while the right branch sums valids. They are not two separate streams or source offsets.

**Condition:** `valid` must be a well-defined, auditable validation decision. In production, never merely increment `rejectedCount` and drop invalid rows before checkpointing if the contract requires persisting **DLQ/quarantine** records. `teeing` performs in-memory computation; it **does not** durably persist errors.

### Pre-`teeing` `filter` Differs from Downstream `filtering`

```java
// Only valid items enter BOTH downstreams:
var acceptedOnly = input.stream()
    .filter(Incoming::valid)
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Incoming::amountCents),
        Audit::new
    ));
// acceptedOnly = Audit(2, 3000); the first field here is acceptedCount,
// NO LONGER rejectedCount as the record field name Audit implies.
```

This is a lesson in **naming and grain**: because the elements entering each downstream changed, record and field names must match. Never reuse `Audit(rejectedCount,...)` when its first field has shifted to `acceptedCount`.

## 7. `groupingBy(key, teeing(...))`: Two Metrics Per Group

Beyond summarizing an entire input, `teeing` also works as a **downstream inside `groupingBy`**. Each group receives only its matching elements and computes **its own summary**, rather than a global one.

```java
import java.util.Map;
import java.util.stream.Collectors;

record GroupTotal(long eventCount, long totalCents) {}

Map<String, GroupTotal> byTenant = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::tenantId,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Payment::amountCents),
            GroupTotal::new
        )
    ));

if (!byTenant.get("T1").equals(new GroupTotal(3L, 3500L))
        || !byTenant.get("T2").equals(new GroupTotal(1L, 1500L))) {
    throw new AssertionError("Wrong tenant groups");
}
```

`groupingBy` determines the **grouping key and scope**; `teeing` produces **each group's result**. When grouping by tenant **and category**, use an immutable composite key carrying both:

```java
record GroupKey(String tenantId, String category) {}

Map<GroupKey, GroupTotal> byTenantCategory =
    payments.stream().collect(Collectors.groupingBy(
        p -> new GroupKey(p.tenantId(), p.category()),
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Payment::amountCents),
            GroupTotal::new
        )
    ));

if (!byTenantCategory.get(new GroupKey("T1", "BOOK"))
        .equals(new GroupTotal(2L, 3000L))) {
    throw new AssertionError("Lost group grain");
}
```

**Never group solely by `category`** if multi-tenant data requires separation. An output `BOOK=4500` mixing T1 and T2 corrupts figures and leaks cross-tenant data.

### Snapshotting Grouped Results

`Collectors.groupingBy` does not guarantee an immutable map. When downstream returns a `GroupTotal` record with primitive fields, you can freeze a snapshot:

```java
Map<GroupKey, GroupTotal> immutableResult =
    Map.copyOf(byTenantCategory);
```

`Map.copyOf` freezes map structure, and `GroupTotal` is an immutable record. If `merger` returns a mutable `ArrayList` or `HashMap`, `Map.copyOf` **does not deep-freeze** those values; copy defensively inside the record constructor or merger.

### Do You Need Empty Groups?

`groupingBy` creates keys only for observed groups; it **does not synthesize empty tenants, categories, or windows**. If a dashboard must display groups with zero data, supply an expected-keys catalog and fill `GroupTotal(0,0)` per policy or with an explicit `NO_DATA` status. Never infer "revenue is strictly zero" solely from an absent key.

## 8. Multi-Level `groupingBy` and Time-Window Keys

A real-time pipeline often groups by `(tenant,category,windowStart,windowEnd)`. Never key solely by category when outputs must distinguish **windows and tenants**.

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Map;
import java.util.stream.Collectors;

record TimedSale(String eventId, String tenantId,
                 String category, long cents, Instant eventTime) {}
record WindowKey(String tenantId, String category, Instant start) {}
record WindowStats(long count, long totalCents) {}

var at = Instant.parse("2026-11-28T10:01:00Z");
var events = java.util.List.of(
    new TimedSale("e1", "T1", "BOOK", 1000, at),
    new TimedSale("e2", "T1", "BOOK", 2000, at.plusSeconds(60)),
    new TimedSale("e3", "T1", "BOOK", 300, at.plusSeconds(3600))
);

Map<WindowKey, WindowStats> byHour = events.stream()
    .collect(Collectors.groupingBy(
        e -> new WindowKey(
            e.tenantId(), e.category(),
            e.eventTime().truncatedTo(ChronoUnit.HOURS)
        ),
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(TimedSale::cents),
            WindowStats::new
        )
    ));

if (byHour.size() != 2) {
    throw new AssertionError("Windows were merged");
}
```

Here the hourly buckets are **UTC fixed-hour windows** via `Instant.truncatedTo(HOURS)`. If business rules use a local timezone with daylight saving time, compute window boundaries with `ZoneId` and appropriate calendar rules rather than defaulting to fixed UTC hours.

### Grouping by Event Time Differs from a Streaming Window Engine

`events.stream().collect(groupingBy(...))` runs over a **finite in-hand input**, with no watermarks, allowed lateness, timers, state eviction, or updates to previously emitted outputs. When a late event arrives in a later micro-batch, the system must **merge state** and emit a **new output version** for that window instead of treating two `WindowStats` from two runs as independent revenue.

### Multi-Level Example

```java
Map<String, Map<String, GroupTotal>> nested =
    payments.stream().collect(Collectors.groupingBy(
        Payment::tenantId,
        Collectors.groupingBy(
            Payment::category,
            Collectors.teeing(
                Collectors.counting(),
                Collectors.summingLong(Payment::amountCents),
                GroupTotal::new
            )
        )
    ));
```

This shape is handy when an API expects `Map<tenant,Map<category,summary>>`. When exporting to JSON, however, `HashMap` iteration order is **not guaranteed deterministic**; for canonical serialization or checksums, sort/serialize deterministically. To freeze a nested map, copy **each inner map** first, then call `Map.copyOf` on the outer map.

## 9. `teeing` vs. `partitioningBy` and `filtering`

The two serve different goals:

- `teeing(A,B,merge)`: **every element** goes to **both downstream structures**, unless a downstream filters internally.
- `partitioningBy(predicate, downstream)`: splits into **two disjoint subsets** by predicate, applying the same downstream shape to each. Returns `Map<Boolean,D>`.

### Partitioning into Valid/Invalid

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<Boolean, Long> counts = input.stream()
    .collect(Collectors.partitioningBy(
        Incoming::valid, Collectors.counting()
    ));

if (counts.get(true) != 2L || counts.get(false) != 1L) {
    throw new AssertionError("Wrong partition counts");
}
```

When you only need **the same count metric** on both branches, `partitioningBy` is shorter and clearer. When you need **`rejectedCount` and `acceptedTotalCents`** with different types, `teeing(filtering(...),filtering(...),merge)` expresses it more naturally.

### Combining Both When Needed

```java
record ResultBucket(long count, long totalCents) {}

Map<Boolean, ResultBucket> bucketSummary = input.stream()
    .collect(Collectors.partitioningBy(
        Incoming::valid,
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Incoming::amountCents),
            ResultBucket::new
        )
    ));
```

This yields **count+total for both buckets**. Keep in mind that `amountCents` on the `false`/invalid bucket **does not automatically carry valid business meaning**; if invalid records failed unit or amount parsing, do not surface their sum on a dashboard. Replace the invalid branch with `counting`/audit or a dedicated rejection collector.

## 10. Two Downstreams with Different Types: `mapping` and Identity Sets

A reconciliation pattern: compute **total money** alongside the **set of distinct event IDs** in a group.

```java
import java.util.Set;
import java.util.stream.Collectors;

record MoneyAndIds(long totalCents, Set<String> eventIds) {
    MoneyAndIds {
        eventIds = Set.copyOf(eventIds);
    }
}

MoneyAndIds evidence = payments.stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Payment::amountCents),
        Collectors.mapping(
            Payment::eventId,
            Collectors.toSet()
        ),
        MoneyAndIds::new
    )
);

if (evidence.totalCents() != 5000L
        || evidence.eventIds().size() != 4) {
    throw new AssertionError("Wrong evidence");
}
```

**Major warning:** if input contains `e1` twice, `toSet` retains one `e1` while `summingLong` still adds **both occurrences**. `teeing` does not coordinate the set with the sum to suppress replays. To guarantee "once per event ID," **validate/dedup input before both branches** or write a dedicated collector enforcing same-key dedup on the sum.

### Identity, Payload Conflicts, and Business Rules

A repeated `eventId` with an identical payload can be a replay. Yet the same `eventId` with differing `amountCents` is a **conflict**, never resolved by arbitrarily picking first/last. Two events with different IDs and equal amounts are **two valid transactions**. Hence:

```text
Dedup key  = (sourceNamespace, tenantId, businessEventId)
Payload    = (currency, amountCents, entityRevision, eventTime, ...)

same key + same canonical payload -> replay
same key + different payload     -> conflict
different key                    -> independent event
```

`MoneyAndIds` provides audit evidence, not payload-conflict checks or retention. At-least-once pipelines need **durable idempotency markers/revision state** or replay from an already-deduplicated snapshot.

## 11. Join Fanout: `teeing` Does Not Fix Mismatched Grain

Suppose one transaction `p1=1000 cents` joins with two catalog rows in an allowed N:M dimension join. Post-join data contains:

```text
(p1, tag=A, 1000)
(p1, tag=B, 1000)
```

Running `teeing(counting(),summingLong(...),...)` over **these two output rows** produces `count=2,total=2000`. That is **right at post-join grain**, yet **wrong** if the KPI intends to count each **pre-join transaction** once.

### Two Distinct Valid Aggregation Semantics

| KPI | Grain | Input Fed to teeing |
|---|---|---|
| Total amount of unique transactions | One row per payment event | Fact deduplicated by event ID, before fanout |
| Matched join row count | One row per `(payment,dimension row)` | N:M join output |
| Tag-allocated revenue | Weighted contribution per tag | Join output with explicit allocation rules |
| Transactions per tag | One row per `(payment,tag)` | Join output (never sum across tags claiming global uniqueness) |

With an expected N:1 catalog, two rows sharing `(tenant,sku)` are a **uniqueness error**—never patch it afterward with `distinct` or `teeing`. With legitimate N:M joins, separate **row count** from **distinct business event count**. A collector seeing only monetary amounts cannot know event identity.

### Place `teeing` at the Right Step

```text
raw inputs
  -> validate event identity
  -> normalize amount/currency
  -> dedup valid deliveries
  -> choose pre/post join grain
  -> teeing(counting, sum/other metric, merger)
  -> versioned output/checkpoint
```

Compute a **pre-join baseline total** to reconcile against post-join aggregates whenever business rules expect each transaction to contribute once. For valid fanouts, apply **allocation weights** or track separate metrics instead of forcing mismatched sums to agree.

## 12. `summingLong` Can Overflow: Pick Collectors by Precision Needs

`Collectors.summingLong` does not guarantee `long` overflow detection. Summing a huge value with another positive value wraps around:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Long> tooLarge = List.of(Long.MAX_VALUE, 1L);
long wrapped = tooLarge.stream().collect(
    Collectors.summingLong(Long::longValue)
);

if (wrapped != Long.MIN_VALUE) {
    throw new AssertionError("Unexpected long overflow behavior");
}
```

**Never** mistake `wrapped < 0` for valid negative revenue without inspecting the source and arithmetic. When streams include valid refunds or negative deltas, detect overflow with **exact arithmetic**, not sign checks.

### Using `BigInteger` for Overflow-Free Sums Alongside Count in `teeing`

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Collectors;

record ExactSummary(long count, BigInteger totalCents) {}

List<Long> amounts = List.of(Long.MAX_VALUE, 1L);
ExactSummary exact = amounts.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.reducing(
            BigInteger.ZERO,
            BigInteger::valueOf,
            BigInteger::add
        ),
        ExactSummary::new
    )
);

if (exact.count() != 2L
        || !exact.totalCents().equals(
            BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE)
        )) {
    throw new AssertionError("Exact total was lost");
}
```

Every `long` amount converts to `BigInteger` **before addition**, preventing overflowed `long` partial sums prior to conversion. This costs more object allocations and CPU than primitive sums, yet pays off when exact totals can exceed `long`. If counts could theoretically exceed `Long.MAX_VALUE`, `Collectors.counting` also needs reviewing; in most practical jobs source counts stay far below that bound.

### Checked Addition in a Custom Collector

When every partial sum is known to stay within `long`, a custom collector using `Math.addExact` **fails instead of writing wrapped numbers**:

```java
import java.util.stream.Collector;

final class CheckedAccumulator {
    long count;
    long sumCents;
    void add(Payment p) {
        count = Math.addExact(count, 1L);
        sumCents = Math.addExact(sumCents, p.amountCents());
    }
    void merge(CheckedAccumulator other) {
        count = Math.addExact(count, other.count);
        sumCents = Math.addExact(sumCents, other.sumCents);
    }
}

Collector<Payment, CheckedAccumulator, CountAndTotal> checked =
    Collector.of(
        CheckedAccumulator::new,
        CheckedAccumulator::add,
        (a,b) -> { a.merge(b); return a; },
        a -> new CountAndTotal(a.count, a.sumCents)
    );
```

This is a **custom-collector alternative to `teeing`**, not mandatory. It tracks count and sum in one accumulator with checked arithmetic per addition. Note that in parallel combines, extreme positive and negative values can cause **an intermediate partial sum to overflow in one tree order even if the final sum fits in `long`**. When strict order-independence is required, use `BigInteger` or prove all partials stay in range.

### Why Not Simply Convert `long` to `double`?

`double` cannot represent all large integers exactly and drops cent precision above 2⁵³. It also introduces `NaN`/Infinity and non-bit-associative addition. For money, use **guarded `long`**, `BigInteger`, or `BigDecimal` per unit/scale contract; never switch to `averagingDouble` just to get decimal places.

## 13. `teeing` with Floating-Point Values: Averages, `NaN`, and Empty Data

Suppose sensors emit `double` readings; business logic wants **count of non-finite samples** and **mean of valid samples**:

```java
import java.util.List;
import java.util.OptionalDouble;
import java.util.stream.Collectors;

record Sensor(double value) {}
record SensorSummary(long invalidCount, OptionalDouble validAverage) {}

List<Sensor> sensors = List.of(
    new Sensor(20.0),
    new Sensor(Double.NaN),
    new Sensor(21.5),
    new Sensor(Double.POSITIVE_INFINITY),
    new Sensor(19.5)
);

SensorSummary summary = sensors.stream().collect(
    Collectors.teeing(
        Collectors.filtering(
            s -> !Double.isFinite(s.value()),
            Collectors.counting()
        ),
        Collectors.filtering(
            s -> Double.isFinite(s.value()),
            Collectors.averagingDouble(Sensor::value)
        ),
        // averagingDouble returns double 0.0 when the branch is empty.
        // Insufficient to represent NO_DATA.
        (bad, avg) -> new SensorSummary(
            bad, OptionalDouble.of(avg)
        )
    )
);
```

**Notice the intentional semantic flaw in the oversimplified example:** `Collectors.averagingDouble` returns `0.0` when zero elements pass, so `OptionalDouble.of(avg)` wraps **present(0)** even when the valid branch is empty. That is **incorrect** when distinguishing `NO_DATA`. To do it properly, have the second branch collect both **count and average**—for instance via `DoubleSummaryStatistics`—and return `OptionalDouble.empty()` when `count==0`.

### Correct Implementation Using `summarizingDouble` in Branch Two

```java
import java.util.DoubleSummaryStatistics;

SensorSummary robust = sensors.stream().collect(
    Collectors.teeing(
        Collectors.filtering(
            s -> !Double.isFinite(s.value()),
            Collectors.counting()
        ),
        Collectors.filtering(
            s -> Double.isFinite(s.value()),
            Collectors.summarizingDouble(Sensor::value)
        ),
        (bad, stats) -> new SensorSummary(
            bad,
            stats.getCount() == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of(stats.getAverage())
        )
    )
);

if (robust.invalidCount() != 2L
        || robust.validAverage().isEmpty()
        || Math.abs(
            robust.validAverage().orElseThrow() - 61.0 / 3.0
        ) > 1.0e-12) {
    throw new AssertionError("Wrong sensor summary");
}
```

Counting invalids does not mean **permission to discard invalid data**. In safety-critical telemetry, `NaN`/Infinity samples must be classified, audited, and optionally persisted to quarantine/rejects before checkpointing.

### `double` and Parallel Merges

`Collectors.summarizingDouble` and `averagingDouble` remain sensitive to **addition order**, especially on parallel streams. Java uses compensated summation to reduce error yet offers no bit-identical guarantee across execution orders. When exact reproducibility is required, choose `BigDecimal`/rounding rules and fixed merge plans, or publish explicit tolerances.

## 14. Nesting `teeing` When More Than Two Metrics Are Needed

`teeing` accepts exactly **two** direct downstreams, yet either downstream can **itself be another `teeing`**:

```java
import java.util.Optional;
import java.util.Comparator;
import java.util.stream.Collectors;

record CountTotal(long count, long totalCents) {}
record TripleResult(CountTotal summary, Optional<Payment> largest) {}

TripleResult triple = payments.stream().collect(
    Collectors.teeing(
        Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(Payment::amountCents),
            CountTotal::new
        ),
        Collectors.maxBy(
            Comparator.comparingLong(Payment::amountCents)
                .thenComparing(Payment::eventId)
        ),
        TripleResult::new
    )
);

if (triple.summary().count() != 4L
        || triple.summary().totalCents() != 5000L
        || !triple.largest().orElseThrow().eventId().equals("e2")) {
    throw new AssertionError("Wrong triple summary");
}
```

This avoids traversing the source twice or thrice and returns a clean value object. However, deeply nested generics and error handling quickly lose readability. For **count/sum/min/max of the same column**, `summarizingLong` is simpler. For dozens of metrics, a custom `Collector` with explicit accumulator and combiner makes memory, overflow, and replay far easier to reason about than deeply nested `teeing`.

## 15. Complete Java 17 Example: Classify → Enrich → Aggregate with `teeing`

Save the following as **`TeeCollectorsPipelineDemo.java`** and run with JDK 17. The raw dataset has **six** rows: **five** valid sales and one row with `units=-1` rejected by validation policy. The five valid sales normalize amounts to cents, enrich via an N:1 Catalog on `(tenantId,sku)`, and group by tenant/category/UTC hour.

We apply `teeing` at **three boundaries**:

1. **Input classification:** branch 1 produces the list of valid normalized records; branch 2 counts invalid rows. Both observe the same raw stream.
2. **Group/window:** branch 1 counts events; branch 2 computes exact `BigInteger` sum; `merger` builds `GroupSummary`.
3. **Whole batch:** builds an independent batch-wide summary to reconcile against the sum of groups and accepted/rejected counts.

The example pins `sourceSnapshotId` and `catalogSnapshotId` inside immutable result records. It does **not** persist rejected records, checkpoints, or sink transactions: it covers the computation layer, not a full streaming engine.

### 15.1. Standalone Source

```java
import java.math.BigInteger;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public final class TeeCollectorsPipelineDemo {
    private TeeCollectorsPipelineDemo() {}

    record RawSale(
        String eventId, String tenantId, String sku,
        long units, long unitPriceCents, Instant eventTime
    ) {}

    record SourceBatch(
        String sourceSnapshotId, List<RawSale> rows
    ) {
        SourceBatch {
            Objects.requireNonNull(sourceSnapshotId);
            if (sourceSnapshotId.isBlank()) {
                throw new IllegalArgumentException("Blank source snapshot");
            }
            rows = List.copyOf(rows);
        }
    }

    record ProductKey(String tenantId, String sku) {
        ProductKey {
            if (tenantId == null || tenantId.isBlank()
                    || sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("Invalid product key");
            }
        }
    }

    record Catalog(
        String referenceSnapshotId,
        Map<ProductKey, String> categoryByProduct
    ) {
        Catalog {
            Objects.requireNonNull(referenceSnapshotId);
            categoryByProduct = Map.copyOf(categoryByProduct);
        }
    }

    record CanonicalSale(
        String eventId, ProductKey key,
        long amountCents, Instant eventTime
    ) {}

    record EnrichedSale(
        CanonicalSale sale, String category
    ) {}

    record WindowKey(
        String tenantId, String category, Instant hourStart
    ) {}

    record GroupSummary(long eventCount, BigInteger totalCents) {
        GroupSummary {
            Objects.requireNonNull(totalCents);
            if (eventCount < 0) {
                throw new IllegalArgumentException("Negative count");
            }
        }
    }

    record Classified(
        List<CanonicalSale> accepted,
        long rejectedCount
    ) {
        Classified {
            accepted = List.copyOf(accepted);
            if (rejectedCount < 0) {
                throw new IllegalArgumentException("Negative rejects");
            }
        }
    }

    record EventKey(String tenantId, String eventId) {}

    record BatchReport(
        String sourceSnapshotId,
        String catalogSnapshotId,
        long inputCount,
        long acceptedCount,
        long rejectedCount,
        GroupSummary total,
        Map<WindowKey, GroupSummary> groups
    ) {
        BatchReport {
            groups = Map.copyOf(groups);
        }
    }

    static boolean isValid(RawSale raw) {
        return raw != null
            && raw.eventId() != null && !raw.eventId().isBlank()
            && raw.tenantId() != null && !raw.tenantId().isBlank()
            && raw.sku() != null && !raw.sku().isBlank()
            && raw.eventTime() != null
            && raw.units() > 0
            && raw.unitPriceCents() >= 0;
    }

    static CanonicalSale normalize(RawSale raw) {
        if (!isValid(raw)) {
            throw new IllegalArgumentException("Invalid sale");
        }
        ProductKey key = new ProductKey(
            raw.tenantId().strip(),
            raw.sku().strip().toUpperCase(Locale.ROOT)
        );
        long cents = Math.multiplyExact(
            raw.units(), raw.unitPriceCents()
        );
        return new CanonicalSale(
            raw.eventId(), key, cents, raw.eventTime()
        );
    }

    static Classified classify(SourceBatch input) {
        // BOTH downstreams receive every RawSale.
        return input.rows().stream().collect(Collectors.teeing(
            Collectors.filtering(
                TeeCollectorsPipelineDemo::isValid,
                Collectors.mapping(
                    TeeCollectorsPipelineDemo::normalize,
                    Collectors.toList()
                )
            ),
            Collectors.filtering(
                raw -> !isValid(raw),
                Collectors.counting()
            ),
            Classified::new
        ));
    }

    static void checkBusinessIds(List<CanonicalSale> accepted) {
        Set<EventKey> seen = new HashSet<>();
        for (CanonicalSale sale : accepted) {
            EventKey key = new EventKey(
                sale.key().tenantId(), sale.eventId()
            );
            if (!seen.add(key)) {
                throw new IllegalStateException(
                    "DUPLICATE_EVENT_ID: " + key
                );
            }
        }
    }

    static List<EnrichedSale> enrich(
            List<CanonicalSale> accepted, Catalog catalog) {
        return accepted.stream().map(sale -> {
            String category =
                catalog.categoryByProduct().get(sale.key());
            if (category == null) {
                throw new IllegalStateException(
                    "MISSING_REFERENCE: " + sale.key()
                );
            }
            return new EnrichedSale(sale, category);
        }).toList();
    }

    static GroupSummary aggregateWhole(
            List<EnrichedSale> enriched) {
        // Single traversal: count + exact cent total.
        return enriched.stream().collect(Collectors.teeing(
            Collectors.counting(),
            Collectors.reducing(
                BigInteger.ZERO,
                e -> BigInteger.valueOf(
                    e.sale().amountCents()
                ),
                BigInteger::add
            ),
            GroupSummary::new
        ));
    }

    static Map<WindowKey, GroupSummary> aggregateWindows(
            List<EnrichedSale> enriched) {
        Map<WindowKey, GroupSummary> result = enriched.stream()
            .collect(Collectors.groupingBy(
                e -> new WindowKey(
                    e.sale().key().tenantId(),
                    e.category(),
                    e.sale().eventTime()
                        .truncatedTo(ChronoUnit.HOURS)
                ),
                Collectors.teeing(
                    Collectors.counting(),
                    Collectors.reducing(
                        BigInteger.ZERO,
                        e -> BigInteger.valueOf(
                            e.sale().amountCents()
                        ),
                        BigInteger::add
                    ),
                    GroupSummary::new
                )
            ));
        return Map.copyOf(result);
    }

    static BatchReport run(SourceBatch input, Catalog catalog) {
        Classified classified = classify(input);
        checkBusinessIds(classified.accepted());

        List<EnrichedSale> enriched =
            enrich(classified.accepted(), catalog);
        GroupSummary total = aggregateWhole(enriched);
        Map<WindowKey, GroupSummary> groups =
            aggregateWindows(enriched);

        long groupedCount = 0L;
        BigInteger groupedCents = BigInteger.ZERO;
        for (GroupSummary group : groups.values()) {
            groupedCount = Math.addExact(
                groupedCount, group.eventCount()
            );
            groupedCents = groupedCents.add(
                group.totalCents()
            );
        }

        if (groupedCount != total.eventCount()
                || !groupedCents.equals(total.totalCents())
                || Math.addExact(
                    (long) classified.accepted().size(),
                    classified.rejectedCount()
                ) != input.rows().size()) {
            throw new IllegalStateException(
                "INPUT_GROUP_RECONCILIATION_FAILED"
            );
        }

        return new BatchReport(
            input.sourceSnapshotId(),
            catalog.referenceSnapshotId(),
            input.rows().size(),
            classified.accepted().size(),
            classified.rejectedCount(),
            total, groups
        );
    }

    public static void main(String[] args) {
        Instant ten = Instant.parse("2026-11-28T10:10:00Z");
        Instant eleven = Instant.parse("2026-11-28T11:10:00Z");

        SourceBatch input = new SourceBatch(
            "source-S1",
            List.of(
                new RawSale("e1", "T1", " sku-a ", 2, 500, ten),
                new RawSale("e2", "T1", "SKU-B", 1, 2500,
                            ten.plusSeconds(600)),
                new RawSale("e3", "T2", "SKU-A", 3, 300,
                            ten.plusSeconds(1200)),
                new RawSale("e4", "T1", "SKU-A", 1, 500, eleven),
                new RawSale("e5", "T1", "SKU-B", 4, 100,
                            ten.plusSeconds(2400)),
                new RawSale("bad", "T1", "SKU-Z", -1, 100, ten)
            )
        );

        Catalog catalog = new Catalog(
            "catalog-v7",
            Map.of(
                new ProductKey("T1", "SKU-A"), "BOOK",
                new ProductKey("T1", "SKU-B"), "OFFICE",
                new ProductKey("T2", "SKU-A"), "DEVICE"
            )
        );

        BatchReport report = run(input, catalog);
        Instant tenStart = ten.truncatedTo(ChronoUnit.HOURS);
        Instant elevenStart =
            eleven.truncatedTo(ChronoUnit.HOURS);

        if (report.inputCount() != 6L
                || report.acceptedCount() != 5L
                || report.rejectedCount() != 1L
                || !report.total().equals(
                    new GroupSummary(
                        5L, BigInteger.valueOf(5300L)
                    )
                )
                || report.groups().size() != 4
                || !new GroupSummary(
                    2L, BigInteger.valueOf(2900L)
                ).equals(report.groups().get(
                    new WindowKey("T1", "OFFICE", tenStart)
                ))
                || !new GroupSummary(
                    1L, BigInteger.valueOf(1000L)
                ).equals(report.groups().get(
                    new WindowKey("T1", "BOOK", tenStart)
                ))
                || !new GroupSummary(
                    1L, BigInteger.valueOf(500L)
                ).equals(report.groups().get(
                    new WindowKey("T1", "BOOK", elevenStart)
                ))
                || !new GroupSummary(
                    1L, BigInteger.valueOf(900L)
                ).equals(report.groups().get(
                    new WindowKey("T2", "DEVICE", tenStart)
                ))) {
            throw new AssertionError("Incorrect teeing pipeline");
        }

        // When source/transform/reference match, result must share
        // identical values under the problem's deterministic contract.
        if (!report.equals(run(input, catalog))) {
            throw new AssertionError("Replay changed computation");
        }
        System.out.println(
            "6 input, 5 accepted, 1 rejected, 5300 cents, 4 groups"
        );
    }
}
```

### 15.2. Each `teeing` Site Addresses a Different Need

| Location | Downstream 1 | Downstream 2 | Merger |
|---|---|---|---|
| `classify` | `filtering(valid,mapping(normalize,toList))` | `filtering(invalid,counting)` | `Classified` |
| `aggregateWhole` | `counting()` | `reducing(BigInteger.ZERO,amount,add)` | `GroupSummary` |
| `aggregateWindows` | `counting()` per group | `reducing(...BigInteger...)` per group | `GroupSummary` per `WindowKey` |

**Do not confuse:** `classify` traverses raw input **once logically via terminal `collect`**, yet the whole program still performs separate passes for normalization/enrichment/aggregation/reconciliation. `teeing` does not collapse every stage of an entire pipeline into one pass.

### 15.3. Why Use `BigInteger` for Monetary Totals?

`CanonicalSale.amountCents` is `long` because a single transaction in this model stays bounded after `Math.multiplyExact`. However, **the sum of many transactions** can exceed `long`. `BigInteger` prevents overflow during total summation; `Math.addExact` still guards counts during merging/reconciliation.

If the domain caps totals within `long` and allocation matters, use a checked-sum custom collector after verifying bounds. **Never convert money to `double`** merely to avoid overflow on large totals.

### 15.4. What Is Still Missing for Production?

- `SourceBatch` and `Catalog` are snapshots **in Java heap**, not committed checkpoints or files. A restart does not automatically recover them.
- There is no durable reject/quarantine store; `rejectedCount=1` does not fulfill invalid-data handling duties.
- `checkBusinessIds` checks uniqueness only within **the current batch**. Cross-batch replays require durable dedup/idempotency markers, CDC revisions, or a pre-normalized snapshot.
- `Math.multiplyExact` throws when a schema-valid event overflows: policy must decide whether to fail the chunk or quarantine invalid amounts; the demo fails fast.
- `Catalog` lacks effective-time/as-of joins, revisions, or tombstones; the example uses a ready N:1 snapshot.
- Hourly grouping here is **UTC** over static input, lacking streaming watermarks, allowed lateness, or late UPDATE handling.
- There is no idempotent sink or output versioning. `report.equals(...)` proves **deterministic computation on the same snapshot**, not exactly-once writes to a DB/warehouse.
- `BigInteger` guarantees exact addition yet does not stop a valid event from being **counted twice by an N:M join** or source duplicates.

## 16. `teeing` and Memory Resources of Both Downstreams

A common misconception: because upstream is traversed once, `teeing` must save memory **as well**. In reality, memory is retained by **both downstream accumulators simultaneously** until collection finishes:

| Two Downstreams | Typically Retained | Risk |
|---|---|---|
| `counting + summingLong` | Two small numbers/states | Sum can overflow |
| `counting + minBy` | One count and one min object | Mutable min object may mutate via aliasing |
| `toList + counting` | **Entire list** + count | O(n) memory, OOM risk |
| `toSet(eventId) + summingLong` | Set of many IDs + sum | High cardinality/RAM; total still counts duplicates |
| `groupingBy(key,teeing(count,sum))` | One state **per key** | Key cardinality / hot keys |
| `teeing(groupingBy(...),groupingBy(...))` | **Two maps** across dimensions | Multiple state structures, high overhead |
| `filtering(valid,toList) + filtering(invalid,toList)` | Both row lists | Materializes almost entire source |
| `reducing(BigInteger) + counting` | `BigInteger` accumulator + count | Big-integer allocations and additions |

**Single traversal does not mean "zero materialization."** If either downstream uses `toList`, it still buffers all matching rows. On large sources, pick bounded-memory aggregates, chunking, disk spilling, or byte/key quotas.

### Why Is `teeing(toList(), toSet(), ...)` Often a Poor Choice?

It can allocate nearly **two storage structures** across millions of elements. If both a list and a set are truly required, that cost may be unavoidable or warrant a custom shared structure; if you only need count + distinct count, use `counting + mapping(eventId,toSet)` without keeping a list. Even then, the Set scales with cardinality and needs retention or approximation policies on unbounded streams.

### When to Prefer Two Passes Over `teeing`?

When the source is a small, cheap, stably re-readable collection, two separate `collect` calls can be **clearer**. When two metrics have different scheduling/resource profiles or one requires sorting/materialization, forcing them into one `teeing` creates memory pressure and unnecessary coupling. The **single-pass** benefit matters most when input is one-shot or I/O-expensive and both downstreams stay compact.

## 17. How Does a Collector Behave on Parallel Streams?

A `Collector` typically has four parts:

1. **Supplier** allocates a fresh accumulator.
2. **Accumulator** folds each element into internal state.
3. **Combiner** merges two accumulators during parallel execution.
4. **Finisher** transforms final state into the result.

`teeing` maintains **two sub-states**. At each leaf task, each logical element passes through both downstream accumulators; when merging tasks, the collector merges **branch 1 with branch 1** and **branch 2 with branch 2**, and applies `finisher/merger` at the very end to build the final result.

```text
Partition A                    Partition B
    |                              |
    v                              v
  teeing                         teeing
  /   \                          /   \
countA sumA                   countB sumB
   \   /                         \   /
   partial states              partial states
          \                    /
           combine each downstream
                    |
          (countA+countB, sumA+sumB)
                    |
                   merger
                    |
              CountAndTotal
```

**Do not** mistake `teeing`'s `merger` for a parallel combiner handling partial results. `merger` runs after both downstreams finish collecting; parallel correctness relies on **each downstream's own combiner**.

### Parallel Verification Example

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Collectors;

record Stats(long count, BigInteger sum) {}

List<Long> amounts = List.of(100L, 200L, 300L, 400L);
var collector = Collectors.teeing(
    Collectors.counting(),
    Collectors.reducing(
        BigInteger.ZERO, BigInteger::valueOf, BigInteger::add
    ),
    Stats::new
);

Stats sequential = amounts.stream().collect(collector);
Stats parallel = amounts.parallelStream().collect(collector);

if (!sequential.equals(new Stats(4L, BigInteger.valueOf(1000L)))
        || !parallel.equals(sequential)) {
    throw new AssertionError("Parallel collector changed result");
}
```

This is safe for summing because `BigInteger::add` is **associative under exact addition** with identity `0`. Replacing it with an order-dependent reducer, external state mutation, or rounded floating-point arithmetic can make parallel results diverge.

### `Collector.Characteristics` Behavior

In Java 17, `teeing`'s characteristics derive from **both downstreams**:

- **`CONCURRENT`:** only if both downstreams carry the corresponding contract characteristic.
- **`UNORDERED`:** only if both downstreams are order-insensitive.
- **`IDENTITY_FINISH`:** **absent** on `teeing` because `merger` must still combine the two downstream results.

Do not expect `toConcurrentMap` on one branch to make the entire `teeing` concurrent; the second branch must also qualify. Conversely, a non-`CONCURRENT` collector **is still safe to run with `parallelStream().collect(...)`**: the framework assigns separate accumulators per task and combines them afterward.

### Collector Concurrency Differs from Input Object Thread Safety

If `Payment` objects reference mutable objects modified by another thread during collection, results can still become inconsistent even with thread-safe downstreams. Snapshot immutable inputs or enforce ownership/synchronization **before** parallel collection. In particular, a mapper like `p -> p.mutableBalance.get()` can observe differing values across branches if external code keeps mutating state.

## 18. Reduction Rules: Associative, Stateless, and Non-Interfering

Reliable parallel reduction requires:

- **Stable input elements** throughout execution.
- **Accumulators** obeying the collector contract; never share a hand-built `ArrayList`/`HashMap` across tasks.
- **Combiners** merging state without losing count/sum or duplicating entries.
- **Identities** matching the operation and empty state.
- **Schedule independence** whenever business rules require deterministic output.

Intentional counterexample:

```java
import java.util.ArrayList;
import java.util.List;

List<Long> shared = new ArrayList<>();

// WRONG: side effect mutating a shared ArrayList:
// payments.parallelStream()
//     .peek(p -> shared.add(p.amountCents()))
//     .collect(Collectors.teeing(
//         Collectors.counting(),
//         Collectors.summingLong(Payment::amountCents),
//         CountAndTotal::new
//     ));
```

`peek` can run on multiple threads, be elided by short-circuit/optimization, and corrupt a non-thread-safe `ArrayList`. Instead of using side effects to capture evidence, build **real downstream collectors** and freeze outputs on completion.

### `forEachOrdered` Does Not Solve Transactions

On an ordered stream, `forEachOrdered` preserves action order yet **does not make HTTP/DB writes inside it atomic or idempotent**. On crash after commit before checkpoint, events still replay. `teeing` covers data collection, not commit boundaries.

### Two Downstreams Must Never Communicate via Side Effects

Never make branch A increment `static long count` while branch B reads `count` to compute an average inside the same `teeing`. Accumulator execution order between downstreams **must never serve as coordination**, especially under parallelism. Have A return count, B return sum, and compute the average inside **`merger`** once both finish.

## 19. When Two Downstreams Have Different Ordering Expectations

One branch can depend on encounter order while the other does not:

```java
import java.util.List;
import java.util.stream.Collectors;

record CountAndIds(long count, List<String> ids) {
    CountAndIds {
        ids = List.copyOf(ids);
    }
}

CountAndIds result = payments.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.mapping(
            Payment::eventId, Collectors.toList()
        ),
        CountAndIds::new
    )
);
```

On an **ordered source**, `toList` preserves encounter order per contract while `counting` ignores order. Adding `unordered()` upstream lets the ID list order vary; do not rely on it for hashes or canonical JSON. For deterministic output, **sort IDs by business key** before serializing:

```java
List<String> stableIds = result.ids().stream()
    .sorted()
    .toList();
```

`Set.copyOf` or `toSet` does not guarantee stable iteration order. For distributed checksum reproducibility, canonicalize keys, timestamps, numeric precision, nulls, and encoding; sorting a list **solves only part** of reproducibility.

## 20. One-Shot Streams, I/O, and `teeing`

Once a stream runs a terminal operation, it cannot be reused:

```java
import java.util.stream.Stream;
import java.util.stream.Collectors;

Stream<String> lines = Stream.of("a", "bb", "ccc");
var output = lines.collect(Collectors.teeing(
    Collectors.counting(),
    Collectors.summingLong(String::length),
    CountAndTotal::new
));

// WRONG: calling lines.count() after collect reuses a consumed stream.
```

`summingLong(String::length)` matches `CountAndTotal(long,long)`, avoiding `int` overflow on large files. To run another terminal op, open a **fresh** stream from a stable source:

```java
CountAndTotal lineStats = Stream.of("a", "bb", "ccc")
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(String::length),
        CountAndTotal::new
    ));
```

### When Input Is a File

`Files.lines` returns a `Stream<String>` backed by a file handle. Read in one pass and **close the resource**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;
import java.util.stream.Collectors;

static CountAndTotal linesAndUtf16Units(Path path)
        throws IOException {
    try (Stream<String> lines =
             Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.collect(Collectors.teeing(
            Collectors.counting(),
            Collectors.summingLong(String::length),
            CountAndTotal::new
        ));
    }
}
```

`String.length()` measures **UTF-16 code units** per line, not file byte size or Unicode code points. To measure bytes or code points, swap the metric and clarify whether newlines/encodings count.

### One collect Pass Does Not Create a Source Snapshot

If another process modifies the file mid-read, calling `teeing` once **does not guarantee a consistent snapshot**. For replayability, pin a file version/cutoff or manifest and store provenance. If an I/O error occurs mid-terminal, **never** checkpoint unresolved input ranges; if per-row side effects happened, idempotency is needed for safe replay.

## 21. Batch Chunks: Merging Partial Summaries Differs from Re-Collecting Everything

Large batches split into chunks. Each chunk can run:

```text
Chunk C0:  count=2, sum=3000
Chunk C1:  count=1, sum=500
Chunk C2:  count=1, sum=1500

Final:     count=4, sum=5000
```

Once every chunk is verified valid, partial summaries **can be merged** via:

\[
 (n_1,s_1) \oplus (n_2,s_2) = (n_1+n_2,\ s_1+s_2).
\]

This has identity `(0,0)` and is mathematically associative, fitting parallel/distributed reduction with sufficiently wide numeric types. However, **the output returned by `teeing` for each chunk** carries no automatic idempotency marker; if `C1` replays and the merger adds it twice, the total breaks.

### Java 17: Merging Partials by ID After Checking Uniqueness

```java
import java.math.BigInteger;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

record Partial(String chunkId, long count,
               BigInteger sumCents) {}
record ExactTotal(long count, BigInteger sumCents) {}

List<Partial> confirmed = List.of(
    new Partial("C0", 2L, BigInteger.valueOf(3000L)),
    new Partial("C1", 1L, BigInteger.valueOf(500L)),
    new Partial("C2", 1L, BigInteger.valueOf(1500L))
);

Set<String> seen = new HashSet<>();
for (Partial p : confirmed) {
    if (!seen.add(p.chunkId())) {
        throw new IllegalStateException(
            "Duplicate committed chunk: " + p.chunkId()
        );
    }
}

ExactTotal total = confirmed.stream().collect(
    Collectors.teeing(
        Collectors.summingLong(Partial::count),
        Collectors.reducing(
            BigInteger.ZERO, Partial::sumCents, BigInteger::add
        ),
        ExactTotal::new
    )
);

if (total.count() != 4L
        || !total.sumCents().equals(BigInteger.valueOf(5000L))) {
    throw new AssertionError("Wrong chunk merge");
}
```

This validates uniqueness within an **in-RAM confirmed list**. Production must track **durable commits** per `(runId,sourceSnapshotId,chunkId,transformVersion)` with payload/commit receipts, guarding against replays across workers or restarts. If `summingLong(Partial::count)` could overflow `long`, use checked reduction or `BigInteger`; here chunk count is small.

### Advance Frontiers Only Across Contiguous Confirmed Chunks

If `C0` and `C2` committed while `C1` is still running, `maxCompletedChunkId=C2` **does not** prove `C1` finished. With contiguous offset checkpoints, advance the frontier only across contiguous committed intervals from the previous frontier. Publishing a run's output snapshot requires full manifest/chunk coverage, not merely a `teeing` sum.

## 22. Streaming Windows: `teeing` Creates Snapshots, Not Eternal State

`teeing` on a finite micro-batch can compute `count` and `sum` per window. Real streaming operators, however, maintain **cross-batch state**, watermarks, late events, and output revisions.

```text
Window W=(T1,BOOK,[10:00,10:05))
  e1 at 10:01 -> +1000
  e2 at 10:04 -> +2000
  watermark 10:05 -> INITIAL v1 (count=2,total=3000)
  e3 at 10:03 arrives late, within lateness -> +500
  watermark 10:06 -> UPDATE v2 (count=3,total=3500)
  watermark 10:07 -> FINAL v3 (count=3,total=3500)
```

If a consumer feeds `v1.total`, `v2.total`, `v3.total` into `teeing(counting(),summingLong(...))`, it counts **three snapshots** and sums `10000`, misstating true revenue `3500`. Use **versioned UPSERTs** by `(tenant,category,windowStart,windowEnd)` or changelogs/retractions; never treat every `UPDATE` emission as an independent transaction.

### `teeing` Knows Nothing About Watermarks

`groupingBy(WindowKey,teeing(...))` in a Java Stream:

- Sees only events already present in the input when the terminal runs.
- Has no event-time timers, watermarks, allowed lateness, or automatic state backend.
- Never evicts expired window state on its own.
- Emits no retractions when an entity switches groups or a past event is corrected.
- Cannot stop a broker from replaying the same event on a subsequent run.

Use primitive/object collectors **inside** an operator or micro-batch while letting the streaming runtime manage state, checkpoints, output versions, and late/rejected branches per contract.

### CDC Corrections Must Retract Old Contributions

An order `O9` changes category `BOOK→MEDIA` and amount `1000→1500`:

```text
old:  BOOK  +1000
new:  MEDIA +1500

Transition logic:
  BOOK  -= 1000
  MEDIA += 1500
  entityState[O9] = new revision
```

You cannot simply run `teeing` over new after-images and add them to old totals; you must **subtract the before-image**, add the after-image, and update the revision within one consistency boundary or idempotent effect ledger. Crashing between the two updates under- or overstates revenue. Primitive collectors provide no transactional keyed state/sink guarantees.

## 23. Distributed Processing: `teeing` Is Local Reduction, Not a Cluster Protocol

When a pipeline runs across multiple workers, each worker can run `Collectors.teeing` for local partition metrics:

```text
Source snapshot S1, catalog-v7
          |
          +------ partition P0 ------ Worker A
          |                             |
          |                     teeing(count, exactSum)
          |                             |
          |                       Partial(P0,v4)
          |
          +------ partition P1 ------ Worker B
          |                             |
          |                     teeing(count, exactSum)
          |                             |
          |                       Partial(P1,v4)
          |
          +------ partition P2 ------ Worker C
                                        |
                                teeing(count, exactSum)
                                        |
                                  Partial(P2,v4)
                                         |
                                         v
                   verify snapshot/version/partition IDs
                                         |
                                         v
                             exactly one accepted
                             partial per partition
                                         |
                                         v
                           merge + publish snapshot
```

**Calling `parallelStream()` inside Worker A does not distribute across B and C.** The standard Stream API manages neither network shuffling, worker rescaling, cluster consensus, broker offsets, leases, nor checkpoints.

### Partial Summaries Need Provenance

A realistic partial record includes:

```text
PartialSummary {
  datasetId
  tenantId
  sourceSnapshotId
  sourcePartition
  offsetRange = [fromInclusive,toExclusive)
  transformVersion
  referenceSnapshotId
  resultGrain
  count
  totalCents
  payloadChecksum
  attemptId
  commitReceipt
}
```

**`attemptId` is not a business idempotency key.** If Worker A restarts, it can emit a partial for the same `(run,partition,offsetRange,transformVersion)` under a new attempt ID. Merging both doubles KPIs. Key durably by effective logical unit, verify **same key/same payload → replay** and **same key/different payload → conflict**, and merge once.

### Fencing on Ownership Changes

Suppose Worker A holds epoch 7 while Worker B acquires epoch 8 after a rebalance; A resumes from a pause and sends its stale partial. The sink/coordinator must enforce owner epoch or output version at the commitment boundary; an in-RAM lock inside A cannot protect anything. Still, **fencing does not replace event deduplication**: re-read events under the new owner epoch must still be deduplicated by business event or partial key.

### Never Infer Partial Completeness from Max Offset

If `P0` and `P2` finished while `P1` is pending, `maxOffset(P2)` does not prove the snapshot is complete. Track the **mandatory set of partitions/ranges** and their commit receipts; advance sequential source frontiers only across contiguous confirmed ranges. `teeing` may look perfect over two existing partials while still **missing an entire partition**.

## 24. Does `teeing` Replace Idempotent Sinks or Transactions?

No. Consider:

```text
Read chunk C0
  -> teeing(count, sum) = (2, 3000)
  -> DB UPSERT/CREDIT
  -> backend COMMIT succeeds
  -> client times out before ACK
  -> checkpoint remains at start of C0
  -> restart re-reads C0
  -> teeing(count,sum) = (2,3000) again
```

**Computing the same result twice does not mean only one sink effect happened.** If the sink runs `UPDATE total=total+3000` without an operation key, replay adds it twice. Mitigations include:

- **Versioned UPSERT** by `(tenant,group,windowStart,windowEnd)` and `resultVersion`.
- **Transactions + processed operation markers** for non-idempotent delta increments.
- **Transactional outbox/inbox** when writing to DB and emitting messages or handling redeliveries.
- **Immutable staging + manifest/active pointer** for multi-file batch publications.
- **Coordinated checkpoints** and sink receipts/commit protocols when supported by the engine.

`teeing` lives **in the computation step**; it never decides when a consumer may safely ACK the source.

### Output Commit Before Checkpoint Requires Safe Replay

When two systems lack a shared transaction, committing output before checkpointing creates a crash replay window; an **idempotent sink** is the standard safeguard. Checkpointing before output risks losing data on crash. When output and progress live in the same database, commit both inside a single transaction using CAS state/offset checks.

### Result Snapshots and Revision Updates

`teeing` on window `v1` yields `CountAndTotal(2,3000)`; after a late event, `v2` yields `(3,3500)`. Storing both rows under `(windowKey,resultVersion)` makes the table a **changelog**—consumers must understand that. In a state table, a versioned UPSERT replaces `v1` with `v2`. Never add `3000+3500` and claim window revenue is `6500`.

## 25. Performance, Field Testing, and Resource Limits

For two independent statistics, `teeing` normally **saves one source traversal** compared to two separate terminal `collect` calls on the same collection. That does not guarantee cutting runtime in half:

- **Mappers/predicates may run twice:** `teeing(filtering(isValid,A),filtering(!isValid,B))` evaluates `isValid` in **both downstreams**. If validation is costly, attach the validation outcome once in an upstream `map`.
- **Two accumulators coexist:** `toList`, `toSet`, or `groupingBy` expand memory with elements/keys.
- **Merger cost still applies:** if `merger` sorts lists, writes files, or performs network I/O, it can dominate runtime.
- **Boxing/generic state:** boxed counts, `BigInteger`, `Optional`, and record outputs add overhead; measure on real JDK/workloads.
- **Parallel overhead:** task splitting, combiners, and memory pressure can reduce speedups.
- **I/O bottlenecks:** if reading DB or writing sinks dominates, in-RAM `teeing` microbenchmarks do not reflect production throughput.

### Validate Once When Both Branches Need the Outcome

In Section 6's example, `isValid` is evaluated independently by both downstreams on each row. With pure validation, results remain identical; with stateful or non-deterministic validation, the two branches could classify **contradictorily**. Pre-compute an immutable decision record:

```java
record Decision(Incoming input, boolean valid) {}

var decisions = input.stream().map(row ->
    new Decision(row, row.valid())
);

Audit consistent = decisions.collect(Collectors.teeing(
    Collectors.filtering(
        d -> !d.valid(), Collectors.counting()
    ),
    Collectors.filtering(
        Decision::valid,
        Collectors.summingLong(d -> d.input().amountCents())
    ),
    Audit::new
));
```

For complex validation, replace `row.valid()` with a **pure validation function** returning `ValidationResult`, retaining reasons/error codes for rejects. **Never** mutate a shared counter inside a predicate to coordinate two branches, as parallel execution creates race conditions and unordered runs.

### What to Measure?

| Metric | Helps Decide |
|---|---|
| Read I/O time and traversal count | Does `teeing` meaningfully save a second read? |
| CPU/allocations/GC | Do two collectors allocate more than one custom accumulator? |
| Peak heap | Are `toList`/`toSet`/`groupingBy` holding too much data? |
| Key cardinality / hot keys | Are giant groups causing skew and memory spikes? |
| Completion latency p95/p99 | Do parallelism and mergers hurt tail latency? |
| Confirmed sink throughput | Are durable outputs actually written faster? |
| Checkpoint size / recovery time | Do state snapshots/restores meet SLAs? |
| Replay / conflict / unknown-commit counts | Are failures/retries duplicating effects? |
| Precision / overflow incidents | Are numeric boundaries guarded properly? |

Never optimize by stripping **event IDs, tenant keys, or result versions** before deduplication/joins solely to save object allocations. Recovering from wrong financial figures costs far more than a few wrapper objects.

## 26. Common Pitfalls and Fixes

| Mistake / Assumption | Consequence | Fix |
|---|---|---|
| Thinking `teeing` splits input in half | Unexpected counts/sums | Remember each downstream receives **the same elements** |
| Both downstreams mutating one shared `ArrayList` | Data race, nondeterminism | Isolate state per collector; never share mutable side effects |
| Putting effects/DB writes inside `merger` | Unclear retries/commits, tight coupling | Write via idempotent sink **after** collecting |
| Calling `sum()` then `count()` on the same Stream | Single-use violation | Use `teeing`, `summarizing*`, or open a fresh stream |
| First downstream using `toList` on millions of rows | OOM despite single pass | Use bounded collectors/chunks/spilling |
| Unbounded `summingLong` for money | Silent wraparound | `BigInteger` or checked arithmetic |
| Using `averagingDouble` on empty groups and reading 0 as a value | Masks `NO_DATA` | Track count + `Optional`/explicit status |
| Trying to deduplicate with `teeing` after summing duplicates | Sum already inflated | Deduplicate/validate event identity before both branches |
| `toSet(eventId)` + `summingLong(amount)` thinking sum is deduplicated | Set and sum use different multiplicities | Deduplicate upstream or use keyed collector state |
| Grouping only by `category` | Mixes tenants/windows | Use immutable composite group key |
| Calling `teeing` on post-N:M-join rows as fact totals | Double counting from fanout | Pick right grain or allocation rules |
| Ignoring `Optional.empty` from `minBy/maxBy` | Exceptions or fake rows | Define explicit empty semantics |
| Relying on map/set iteration order | Non-reproducible checksums | Canonical-sort before serialization |
| Parallel execution on side-effecting reducer | Races or drifting results | Associative, stateless collectors + parallel tests |
| Two downstreams running stateful validation | Two branches disagree | Validate once into an immutable decision |
| Expecting bit-identical `DoubleSummaryStatistics` across partitions | Rounding drift | Explicit precision/tolerance and merge order |
| Chunk retry generating a new partial ID | Same chunk merged twice | Stable operation/chunk key + commit marker |
| Checkpointing after `teeing` before sink commit | Lost output on crash | Commit per protocol, replay idempotently |
| Using `teeing` as a streaming engine | Lacks watermarks/state recovery | Separate runtime/state/checkpoints |
| Omitting reference snapshot version on joins | Replays drift | Pin catalog version / as-of semantics |

### Diagnosing by Error Category

A bad report can stem from several independent root causes:

1. **Numeric:** overflow, rounding, `NaN`/Infinity.
2. **Identity:** duplicate events, same-key payload conflicts.
3. **Grain:** group keys missing tenant/window, or join fanout.
4. **State/time:** late updates, stale CDC revisions, or session merges.
5. **Commit:** sink committed before checkpoint, or unknown-outcome timeouts.
6. **Resource:** excessive keys, lists, futures, or pending I/O.

`teeing` solves only **combining two aggregations over one stream**; it does not resolve the other failure categories.

## 27. Test Matrix for `Collectors.teeing`

A three-element test printing two numbers misses parallel execution, empty inputs, post-join mismatches, and chunk replays. Test across **three layers**: Java collection logic, post-transform/join/group data accuracy, and durability/recovery when outputs persist.

| Case | Input / Fault Simulation | Expected Outcome |
|---|---|---|
| Basic `counting+summingLong` | `1000,2000,500,1500` | `count=4`, `sum=5000` |
| Empty stream | Zero `Payment`s | `count=0`, `total=0`, average absent |
| Single valid event | `e1=1000` | `count=1`, `total=1000` |
| Zero amount | Valid row with `amount=0` | Count increments, total unchanged |
| Negative refund/delta | Adjustment `-500` per policy | Valid reduced/negative total; validator allows it |
| Empty `minBy/maxBy` | Zero elements | Both `Optional.empty` |
| Tied min/max amounts | Two IDs sharing amount | Deterministic, stable tie-break |
| Two `filtering` branches | 2 valid, 1 invalid | `rejected=1`, valid total right |
| Stateful predicate | Output flips on second call | Test detects/forbids non-deterministic design |
| Validate once | Upstream creates `Decision` | Both branches observe same boolean |
| `partitioningBy` | Both `true/false` | Accurate buckets, not confused with `teeing` |
| `groupingBy` tenant | `T1` and `T2` share categories | Tenants never merged |
| `groupingBy` tenant/category | Two rows in `T1/BOOK` | Accurate group count/sum |
| Absent group | `T3` has zero events | `T3` not fabricated unless designed |
| UTC window boundary | `10:59:59` and `11:00:00` | Two distinct window keys |
| Late event | Window emitted `INITIAL`, late arrives | Emits `UPDATE` version, never adds two snapshots |
| N:1 dimension duplicate | Two rows for same `(tenant,sku)` | Raises data-contract error |
| Valid N:M join | One fact matches two rows | Matched row count 2, distinct fact count 1 |
| Event replay | Same event ID/payload twice | Upstream/sink idempotency stops KPI inflation |
| Same event ID, different payload | Payload conflict | Never silently picks first/last |
| `toSet` + `sum` | Duplicate event ID with repeated amount | Test proves Set does not dedup the sum |
| `summingLong` overflow | `MAX_VALUE + 1` | Wrapped result never published as valid |
| `BigInteger` exact sum | `MAX_VALUE + 1` | Exact sum beyond `long` |
| Huge count | Count near range limit per contract | Bounds / wide types checked |
| Empty sensor stats | Only invalids / zero finite samples | `OptionalDouble.empty` per policy |
| Sensor `NaN` | `20, NaN, 21.5` | Separate invalid count, never replaced with `0` |
| Sensor Infinity | `+Infinity` among samples | Rejected/quarantined per policy |
| Parallel exact integer sum | Varying worker counts | Identical `BigInteger` count/sum |
| Parallel `double` | Differing combine order | Tested with tolerance, never expecting bit-exact |
| Side-effecting merger | DB write inside merger | Design rejected; use dedicated transactional sink |
| Large downstream `toList` | Many rows | Memory quota/benchmark, no unbounded OOM |
| Nested grouping result | `Map<Key,MutableList>` | Each inner value defensively frozen |
| Map iteration order | `HashMap`/`Map.copyOf` | Checksums do not rely on map order |
| One-shot stream | Collect twice on same Stream | No reuse; single terminal with `teeing` |
| I/O stream | `Files.lines` failing mid-read | Resource closed; partial input handled |
| Out-of-order chunks | `C0,C2` done; `C1` pending | Contiguous frontier does not pass `C1` |
| Partial replay | `C1` resent after timeout | Stable chunk ID + marker prevent double merge |
| Mismatched reference snapshot | Workers on catalog `v7` vs `v8` | Incompatible partials never mixed |
| Rescale / stale owner | Old-epoch worker writes late | Fencing / conditional write rejects |
| Sink commit then lost ACK | Client timeout, old checkpoint | Replay with same operation key stays safe |
| Backpressure | Queues/keys exceed quota | Throttle source, never drop or ACK early |

### Short Java 17 Test for Empty Inputs and Exact Sums

Standalone snippet:

```java
import java.math.BigInteger;
import java.util.List;
import java.util.stream.Collector;
import java.util.stream.Collectors;

record ExactCountSum(long count, BigInteger cents) {}

Collector<Long, ?, ExactCountSum> exactCollector = Collectors.teeing(
    Collectors.counting(),
    Collectors.reducing(
        BigInteger.ZERO, BigInteger::valueOf, BigInteger::add
    ),
    ExactCountSum::new
);

ExactCountSum empty = List.<Long>of()
    .stream().collect(exactCollector);
ExactCountSum overLong = List.of(Long.MAX_VALUE, 1L)
    .stream().collect(exactCollector);

if (!empty.equals(new ExactCountSum(0L, BigInteger.ZERO))
        || !overLong.cents().equals(
            BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE)
        )) {
    throw new AssertionError("Incorrect empty/overflow behavior");
}
```

### Testing Replayable Pipelines

An external test harness beyond the Java heap should:

1. Build source snapshot `S1` and reference snapshot `R7`, recording expected input IDs.
2. Run all stages including grain-accurate `teeing`, producing results with result keys and output versions.
3. Write to a durable sink and **intentionally drop the connection after backend commit before ACK**.
4. Restart from the old checkpoint, re-read the exact same input/reference, and recompute the exact same result.
5. Retry writing with the **same operation key/content**; the sink must return the prior receipt or no-op safely without inflating totals.
6. Reconcile sink state against recomputation over the **same cutoff/version**; verify unmatched/rejected counts, group cardinality, partial merges, and latest window revisions.
7. Repeat with 1 worker and multiple workers, out-of-order data, partition skew, and resource pressure.

**Limitation:** the Java snippets in this lesson illustrate collectors only and do not execute real transactions or fault injection. Claiming **exactly-once effects** requires end-to-end evidence across source–state–sink protocols and backend testing, not merely `teeing` returning equal values on replay.

## 28. Pre-Use Checklist for `teeing` in Pipelines

1. **Do you genuinely need two results from the same input?** If one sum or `LongSummaryStatistics` suffices, use the simpler tool.
2. **What is the input type `T`?** Does it preserve event IDs, tenants, windows, and reference versions up to where needed?
3. **Do both downstreams see the same input?** Is it clear `teeing` does not split the stream in half?
4. **Are branch filters** expressed inside `filtering` or upstream `filter`, with field names matching the exact meaning?
5. **Is validation** pure/deterministic? If expensive or stateful, is it evaluated once into an immutable `Decision`?
6. **Does `merger`** strictly combine the two final results with zero required side effects or DB commits?
7. **Are empty semantics** explicit: count `0`, sum `0`, min/max `Optional.empty`, and absent average vs. `0`?
8. **Can arithmetic** overflow `int`/`long`? Are `BigInteger`, checked arithmetic, or decimal policies applied?
9. **Are negative refunds/deltas** valid? Make sure record validators do not wrongly reject valid negatives.
10. **Are `double` precision, `NaN`, and Infinity** checked with published tolerances/rounding?
11. **Do `groupingBy` keys** include tenant/category/window without dropping required units?
12. **Is join cardinality** confirmed N:1 vs. N:M, and are counts scoped properly to facts vs. joined rows?
13. **Are duplicate IDs and payload conflicts** resolved before aggregating, without abusing `toSet` or `distinct(amount)` to drop real transactions?
14. **Are nested collections** frozen at stage boundaries, and do records avoid mutable references?
15. **Is memory bounded?** How big can both `toList/toSet/groupingBy` accumulators grow?
16. **Is parallel execution safe?** Are accumulators/combiners associative, without shared mutable state or execution-order reliance?
17. **Are collector characteristics** understood without assuming `CONCURRENT` or `IDENTITY_FINISH` from one branch?
18. **Must output order** be deterministic? If so, are keys/IDs canonical-sorted before serialization?
19. **Are one-shot resources** closed in scope without reusing consumed streams?
20. **Are source/reference snapshots** pinned for replays/backfills with schema/transform version evidence?
21. **Do batch chunks** carry stable IDs, commit receipts, coverage checks, and contiguous confirmed frontiers?
22. **Do streaming windows** handle watermarks, allowed lateness, retractions, and result versions outside the collector?
23. **Do partial aggregate merges** guarantee each chunk/partition enters once at identical grain?
24. **Do sinks** use stable operation/result keys, unknown-commit recovery, safe checkpoints, and rescale fencing?
25. **Do backpressure/quotas** cap in-flight work/keys/bytes and retain source durability under overload?
26. **Does observability** distinguish read attempts, accepted valids, rejects, emitted groups, committed outputs, and replay hits?
27. **Do tests** cover empty, min/max ties, duplicates, overflow, `NaN`, parallelism, join fanout, late updates, crashes, and resource pressure?
28. **Can the result be explained?** Can a reader trace back to source snapshot, reference version, event count, sum, and commit boundary?

## 29. Conclusion

**`Collectors.teeing`** combines **two aggregations over the same logical input stream** into one cleanly defined result: `counting + summingLong` produces count and total, `minBy + maxBy` keeps original objects, `filtering` tracks two differently filtered metrics, and `groupingBy(key,teeing(...))` produces **per-group or per-window summaries**. Because `merger` runs on finished downstream results, it cleanly constructs **immutable records** carrying counts, sums, `Optional`s, and reconciliation evidence.

In `DATA_PROCESSING`, choose `teeing` only after defining **event identity, join behavior, and aggregation grain**. When totals can exceed `long`, use `BigInteger` or overflow-checked accumulators; for `double` measurements, guard against `NaN`/Infinity and empty sets. Under parallelism, ensure both downstreams satisfy reduction contracts with zero shared side effects. Across batch, streaming, and distributed deployments, `teeing` remains **the computation step**: source snapshots, watermarks/late corrections, checkpoints, idempotent sinks, owner fencing, and backpressure must be engineered at their respective layers.

**The core value is not saving a few lines of code at all costs**, but running two collections over **one consistent input**, returning strongly typed, unambiguous results, and publishing/recovering reliably to avoid **lost data, duplicated effects, or unreconcilable metrics**.
