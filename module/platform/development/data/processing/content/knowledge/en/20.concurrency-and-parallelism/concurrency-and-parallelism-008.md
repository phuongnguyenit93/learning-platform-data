# Associativity and Decomposability of Computations

> **Concurrency and Parallelism · DATA_PROCESSING** — A data pipeline can normalize, filter, transform, join, group, and aggregate on a single Java thread, multiple threads in one JVM, or hundreds of partitions in a distributed system. Splitting a computation across workers and merging their results accurately requires more than adding `parallelStream()` or slicing a list arbitrarily. You must know **whether the merge operation is associative**, **whether intermediate state carries enough information**, **which data splits independently**, and **whether order, keys, or deduplication alter semantics**. This lesson examines these conditions, using Java Collections and the Stream API for practice while highlighting constraints for batch, streaming, time windows, and distributed systems.

## 1. Learning Objectives

After this lesson, you can:

1. State **associativity** and **identity**, and distinguish them from **commutativity**.
2. Explain why `SUM`, `COUNT`, `MIN`, and `MAX` can merge partially under proper conditions, whereas **averaging averages** is usually wrong.
3. Design **sufficient partial state** for average, weighted average, variance, count distinct, top-K, and grouped metrics.
4. Define boundaries for **data partitioning, partial result merging, sorting, and cross-partition deduplication**.
5. Use Java 17 with `Stream`, `Collectors.toMap`, `BigDecimal`, `record`, and `parallelStream()` to compare sequential execution, varied shard merge orders, and parallel execution.
6. Recognize **non-associative** operations (subtraction, division, premature rounding), floating-point rounding errors, and hazards of mutating shared mutable state in parallel.
7. Understand why correctness guarantees in batch/streaming/distributed systems also depend on **dedup, join cardinality, event-time windows, state, checkpoints, idempotency, and backpressure**, not just an addition formula.
8. Establish **reconciliation** checks verifying final results, per-key results, and invariance across data splits.

## 2. Why Does Partitioning Appear in Data Processing?

Suppose there are 90 million orders. A single machine can filter and sum revenue sequentially, yet at large scale work must be split across multiple CPUs or workers:

```mermaid
flowchart LR
    A["Scoped input data"] --> B["Parse + validate + dedup"]
    B --> C["Partition / shuffle by key"]
    C --> P1["Worker A<br/>partial aggregate"]
    C --> P2["Worker B<br/>partial aggregate"]
    C --> P3["Worker C<br/>partial aggregate"]
    P1 --> M["Merge same keys"]
    P2 --> M
    P3 --> M
    M --> V["Finalize + reconcile"]
    V --> O["Published result"]
```

Idea: instead of funneling all records into one worker, each worker computes **a partial result**, then all partials merge.

For total revenue:

```text
Partition A: 100 + 200 = 300
Partition B:  50 + 150 = 200
Partition C:  80 + 120 = 200

Total: 300 + 200 + 200 = 700
```

Yet if each partition returns its **average**:

```text
Partition A: [10, 20]      → AVG = 15
Partition B: [100]         → AVG = 100

AVG(15, 100) = 57.5           ← WRONG
AVG(10, 20, 100) = 130/3
                 ≈ 43.3333   ← RIGHT
```

Reason: a partial average **does not capture how many elements it covers**. To distribute an average, store **`(sum,count)`** and divide **once at the end**.

**The core question is not "can the input be split?", but "can we define intermediate state and a merge operator that preserve result semantics?"**

## 3. Associativity

Given a binary operator `⊕` over states `a`, `b`, `c` from the same domain, the operation is **associative** if:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

For integer addition within non-overflow bounds:

\[
(10+20)+30=10+(20+30)=60.
\]

Therefore you can compute:

```text
((A merge B) merge C)
or
(A merge (B merge C))
```

without changing semantic results.

### 3.1. Identity element

Value `e` is an identity element if:

\[
e\oplus a=a\oplus e=a.
\]

For sum it is `0`; for count it is `0`; for list concatenation it is the empty list. An associative merge paired with an identity element forms a **monoid**.

Monoids are valuable in data systems because a worker receiving an **empty** partition still produces a valid state to merge with the rest.

Example:

```java
record Totals(long count, BigDecimal sum) {
    static Totals zero() {
        return new Totals(0L, BigDecimal.ZERO);
    }

    static Totals combine(Totals a, Totals b) {
        return new Totals(
            Math.addExact(a.count(), b.count()),
            a.sum().add(b.sum()));
    }
}
```

State `(count,sum)` has identity `(0,0)`; `combine` merges component-wise.

### 3.2. Commutativity is a separate property

An operation is **commutative** if:

\[
a\oplus b=b\oplus a.
\]

- Integer addition is **associative and commutative** (within valid range).
- String concatenation is **associative but NOT commutative**: `"A"+"B" = "AB"` differs from `"BA"`.
- Subtraction is non-associative: `(10-4)-2=4`, while `10-(4-2)=8`.
- Division is non-associative: `(16/4)/2=2`, while `16/(4/2)=8`.

**Keep them distinct:**

- *Changing only parenthesization/grouping of partials* → **associativity** is the primary condition.
- *Reordering partials or elements* → **commutativity** or order-preserving mechanisms must also be checked.
- *Splitting into different groups* → every element must still count the right number of times, share the exact same key, and follow identical preprocessing rules.

String concatenation can be split for parallel computation, yet requires rules **preserving input order** rather than merging arbitrarily by worker completion order.

### 3.3. Associativity does not imply invertibility

Addition has subtraction to retract old contributions. `MIN` is associative, yet you cannot recover the second-smallest value from **just the minimum** when the minimum is deleted.

Example:

```text
MIN([2,5,8]) = 2
Delete element 2 → new MIN = 5

Knowing only state MIN=2 is insufficient to find the new MIN.
```

Similarly, `SUM` merges easily, yet if a transaction must be deleted/updated without knowing its old contribution, a state storing only `SUM` cannot deduce the amount to subtract.

## 4. Decomposability of a Computation

Suppose dataset `D` splits into `D1, D2, ..., Dk`. A well-decomposable aggregation typically has three functions:

- `lift(event)`: maps a single record into a **partial state**.
- `combine(a,b)`: merges two partial states **sharing meaning and key**.
- `finish(state)`: derives the final metric from the merged state.

\[
\operatorname{result}(D)
=\operatorname{finish}
\left(
\bigoplus_{x\in D}\operatorname{lift}(x)
\right).
\]

Across disjoint, complete partitions:

\[
\bigoplus_{x\in D}\operatorname{lift}(x)
=
\bigoplus_{i=1}^{k}
\left(
\bigoplus_{x\in D_i}\operatorname{lift}(x)
\right).
\]

**Condition:** partitions must genuinely represent `D` under the target semantics. If one event appears in two partitions when the contract requires counting it once, merging **already double-counted** totals will not make them correct.

### 4.1. `SUM` and `COUNT` example

```text
lift(amount) = (count=1, sum=amount)

combine((c1,s1),(c2,s2))
  = (c1+c2, s1+s2)

finish((c,s))
  = count=c, sum=s
```

Partials can merge in a tree:

```text
           (count=7, sum=440000)
                    /      \
          (count=4,...)   (count=3,...)
             /    \         /     \
           A       B       C       D
```

Tree depth can be shallower than sequential summation, though shuffle/network/state costs must be weighed.

### 4.2. `AVG` example

```text
lift(amount) = (sum=amount, count=1)

combine((s1,c1),(s2,c2))
  = (s1+s2,c1+c2)

finish((sum,count))
  = sum / count, dividing and rounding only at the end
```

With `[10,20]` and `[100]`:

```text
partial A = (30,2)
partial B = (100,1)

merged = (130,3)
AVG = 130/3 ≈ 43.3333
```

**Never take the AVG of AVGs** when partitions hold unequal weights/record counts.

### 4.3. Weighted average

Weighted average:

\[
\bar{x}_w =
\frac{\sum_i w_i x_i}{\sum_i w_i}.
\]

Mergeable state is `(weightedSum, weightSum)`. Storing only partial weighted averages and averaging them is wrong whenever total weights differ. If `weightSum=0` or negative weights are forbidden by business rules, enforce explicit validation policies.

### 4.4. When fixed-size partial state does not exist

Some exact computations require large state:

- **Exact `COUNT DISTINCT`:** maintain a `Set<key>` and merge by **set union**; union is associative, commutative, and idempotent. Memory, however, grows with distinct keys.
- **Exact median/percentile over arbitrary data:** generally requires full distribution details (e.g., sorted lists or equivalent structures); it cannot be derived from a few scalars like `sum,count,min,max`.
- **Exact Top-K:** keep the best K candidates per partition and re-select top-K on merge, provided there is a **consistent total order**, tie-breaker, and identical candidate scope; supporting deletions or downstream joins may require retaining more.
- **Approximate distinct/quantiles:** sketch algorithms have bounded state, yet are **approximate** with error/confidence bounds; merging requires matching hash functions, seeds, precision, and versions.

**Decomposable** does not mean **"small constant-size state."** An operation may merge cleanly yet incur huge intermediate state costs.

## 5. Partial State Selection Table

| Metric | Appropriate partial state | Merge op | Directly splittable? | Key caveats |
|---|---|---|---|---|
| `SUM(amount)` | Total in `BigDecimal` or integer minor units | Add | Yes | Avoid early rounding and double-counting |
| `COUNT` | Integer count | Add | Yes | Overflow risk if domain is huge |
| `MIN`, `MAX` | Extremum or `Optional` | Min/max | Yes | Hard to retract when extremum is deleted |
| `AVG` | `(sum,count)` | Component-wise add | Yes, **if sufficient state kept** | Divide at end; handle `count=0` |
| Weighted average | `(Σw·x,Σw)` | Component-wise add | Yes, if sufficient state kept | Units, weights, and domain |
| Exact `COUNT DISTINCT` | `Set<ID>` | Set union | Yes, though state can grow huge | Consistent ID normalization across partitions |
| Exact median | Detailed distribution / sorted data | Distribution merge | Conditionally, large state | Cannot derive from `sum/count` |
| Top-K | K candidates under total ordering | Merge then pick K | Conditionally | Stable tie-breaker, uniform criteria |
| Variance | `(count,mean,M2)` or sufficient stats | Valid Welford merge formula | Conditionally | Floating-point errors, numeric range |
| First/last by timestamp | Candidate with time key and tie-breaker | Min/max under total order | Conditionally | Never use worker completion order |
| Ordered `STRING_AGG` | String + position metadata / list | Concatenate **in order** | Conditionally | Non-commutative; no arbitrary merge |
| `COUNT DISTINCT` via sum of shard counts | One integer per shard | Add | **Usually no** | Same ID can appear in multiple shards |
| Median from `(sum,count)` | Just two numbers | No sufficient merge exists | **No** | Distribution information already lost |
| `A - B - C` | Number after stepwise subtraction | Order-dependent subtraction | **No** | Subtraction is non-associative |

## 6. Requirements Beyond Associativity

### 6.1. Partitioning must match the business grain

If a report tracks revenue by `(windowStart, region)`, each eligible event must be identified, filtered, and assigned **its exact group** before merging partials.

```text
Final result for group key g
  = merge of all contributions for g
```

Merging the **North** total with the **South** total and then trying to split regions again after dropping `region` is impossible. A scalar `sum=440000` lacks the information needed to reconstruct four separate keys.

### 6.2. `map/filter` must obey the exact same contract on every worker

All workers must agree on:

- ID normalization, data types, and null policies.
- Monetary units, precision/scale, and rounding rules.
- Which business statuses qualify (e.g., `PAID`).
- `ZoneId`, event time, and window boundaries `[start,end)`.
- Reference snapshot/version when joining.
- Handling of invalid records, duplicates, updates, and refunds.

If worker A groups by UTC while worker B groups by `Asia/Ho_Chi_Minh`, **both can add money accurately yet merge into a corrupted report** because the day keys mean different things.

### 6.3. Global dedup cannot be replaced by per-partition dedup

Suppose:

```text
Partition A: E01=100000, E02=80000
Partition B: E02=80000, E03=50000
```

If `E02` is simply **one re-sent event**, then:

```text
Separate SUM A = 180000
Separate SUM B = 130000
Partial SUM    = 310000     ← Wrong, E02 counted twice

SUM over unique eventIds
= 100000 + 80000 + 50000
= 230000                    ← Right
```

Associativity of addition **does not remove duplicates**. Handle it by:

1. Repartitioning/shuffling all records by `eventId`, deduplicating under one key owner, then repartitioning by `groupKey` to aggregate.
2. Using a unique constraint / transactional idempotency store keyed by `eventId`.
3. Retaining sufficient event info (e.g., `Map<eventId,amount>`) and merging by ID with a **conflict** policy before summing.

Option 3 can bloat state; weigh retention and replay trade-offs. **Never merge two per-shard deduplicated sums expecting them to eliminate cross-shard duplicates.**

### 6.4. Joins must preserve cardinality

A many-to-one join can be safe for order revenue **if the reference key is unique**. Joining an order against multiple items and then multiple promotions multiplies rows, making one order appear six times.

```text
Order O1: amount=100
Items: 2 rows
Promotions: 3 rows

Join both tables by orderId
→ 2 × 3 = 6 rows

SUM(order.amount) over 6 rows = 600 ← Wrong
```

No matter how associative and distributed `SUM` is, **the grain is broken**, so the result is wrong. Pick the right join, pre-aggregate, use semi/anti joins, or redefine the metric unit. A decomposable aggregation **cannot fix row multiplication from an earlier join**.

### 6.5. Current state and ledger events are two different models

If the source emits snapshots:

```text
O101/v1 PAID 100000
O101/v2 PAID 120000
```

adding both yields `220000`, wrong if the KPI is **current-state revenue**. Pick the winning version and **retract the old contribution**:

\[
\mathrm{newTotal}=\mathrm{oldTotal}-100000+120000.
\]

If the source emits **ledger entries** `PaymentCaptured` and `RefundIssued`, both carry distinct meaning; apply ledger/delta rules per event type instead of keeping only the latest record per `orderId`.

**Associativity applies only after deciding accurately "what each record contributes."**

## 7. Non-Associative Operations, Errors, and Rounding

### 7.1. Subtraction, division, and arrival-order selection

```text
(100 - 30) - 20 = 50
100 - (30 - 20) = 90
```

Never replace sequential subtraction with `reduce`/`parallelStream` using an arbitrary subtraction combiner.

If business logic needs `100 - SUM(refunds)`, model it as:

```text
SUM(paymentCredits) - SUM(refunds)
```

or define each ledger entry as a signed contribution and **sum** those contributions. Signed amounts must come with domain checks, IDs, and replay rules so refunds are never subtracted twice.

### 7.2. Floating-point arithmetic is generally non-associative in hardware

`double` uses binary rounding. Example:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

// left is typically 1.0, right is typically 0.0
```

In pure math addition is associative, yet **machine `double` addition is not bit-for-bit invariant when merge order changes**. A parallel reduction can pick a different merge tree and produce slight discrepancies.

Mitigations:

- Use **integer minor units** with overflow checks where appropriate.
- Use **`BigDecimal`** for money, keeping clear scale/rounding; never divide/round inside partials.
- If floating-point is unavoidable for statistics, establish error tolerances and use error-reducing summation algorithms.
- Never promise `double` parallel outputs are bit-by-bit identical to sequential runs.

### 7.3. Premature rounding loses information

Consider two shards with averages:

```text
Shard A: [1, 2] → AVG = 1.5
Shard B: [100]  → AVG = 100
```

Rounding each shard to an integer before adding/averaging destroys the data needed for an exact global average. Even returning decimal `avg` without `count` is insufficient.

**Retain `sum,count` and round only in `finish`**, using an explicitly documented `RoundingMode`.

### 7.4. Overflow and value ranges

`long` addition matches true arithmetic **only without overflow**. In Java:

```java
long count = Math.addExact(partA, partB);
```

`Math.addExact` throws an exception if `long` range is exceeded. Two's-complement wraparound addition remains bitwise associative, yet **no longer represents true counts**. At very large scales, handle overflow explicitly rather than silently producing negative numbers.

### 7.5. `BigDecimal` and scale

`new BigDecimal("10.0")` and `new BigDecimal("10.00")` satisfy `compareTo(...) == 0` while `equals(...)` can be false due to differing scales. For comparisons/reconciliation:

- Standardize canonical scale/units before storing.
- Or compare amounts with `compareTo` when only numeric equality matters.
- Never strip trailing zeros or call `setScale` arbitrarily if business rules preserve original precision.

The code example below uses **integer VND**, normalizing `BigDecimal` to scale 0 before building state so `equals` comparisons across `record`/`Map` stay consistent.

## 8. Java 17: Identical Results Across Sequential, Partitioned, and Parallel Runs

This exercise uses **three simulated files/partitions** containing a cross-partition duplicate delivery. Before splitting calculations by `(windowStart,region)`, the example:

1. Parses/validates each row; invalid rows are counted separately.
2. Deduplicates by `eventId` across **all three simulated partitions**; matching IDs with differing normalized payloads trigger conflicts.
3. Filters `PAID`; `CANCELLED` orders are valid but excluded.
4. Joins an immutable `customerId → region` snapshot (N:1); unmatched rows are counted separately.
5. Aligns 5-minute tumbling windows by **UTC event time** using `Instant`.
6. Splits **valid contributions** into three shards and computes `(count,sum)` partials per `WindowKey`.
7. Merges partials in forward order, reverse order, and compares against `parallelStream()`.
8. Computes group average `sum/count` **only at the very end**.

This example demonstrates **associativity and computation splitting**, not a streaming engine with brokers, watermarks, or checkpoints.

### 8.1. Sample dataset

| Source partition | Event | Customer | Status | Amount | occurredAt | Decision |
|---|---|---|---|---:|---|---|
| A | E01 | C01 | PAID | 100000 | 09:00:10Z | North / 09:00 |
| A | E02 | C02 | PAID | 80000 | 09:01:00Z | South / 09:00 |
| A | E03 | C01 | PAID | 50000 | 09:02:00Z | North / 09:00 |
| A | E05 | C01 | CANCELLED | 60000 | 09:03:00Z | Business-excluded |
| B | E02 (repeat) | C02 | PAID | 80000 | 16:01:00+07:00 | Duplicate matching `Instant` |
| B | E04 | C02 | PAID | 70000 | 09:06:00Z | South / 09:05 |
| B | E06 | C01 | PAID | 30000 | 09:04:59Z | North / 09:00 |
| B | E08 | C99 | PAID | 40000 | 09:02:30Z | Unmatched |
| C | E07 | C02 | PAID | 90000 | 09:07:30Z | South / 09:05 |
| C | E09 | C01 | PAID | 20000 | 09:05:15Z | North / 09:05 |
| C | E10 | C01 | PAID | `"bad"` | 09:01:25Z | Invalid |

All `...Z` timestamps in the table belong to **2026-11-01**. The repeated E02 in B uses `2026-11-01T16:01:00+07:00`, the same `Instant` as `2026-11-01T09:01:00Z`; deduplication happens only after normalization.

**Expected:** 11 raw rows → 1 invalid, 1 duplicate, 9 unique events → 1 CANCELLED, 8 PAID → 1 unmatched, 7 included → **4 groups**, total **440000 VND**.

### 8.2. Standalone Java 17 program

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class AssociativeAggregationDemo {
    record RawEvent(
        String eventId, String customerId, String statusText,
        String amountText, String occurredAtText
    ) {}

    enum Status { PAID, CANCELLED }

    record Event(
        String eventId, String customerId, Status status,
        BigDecimal amountVnd, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event) implements ParseResult {}
    record Rejected(String eventId, String reason)
        implements ParseResult {}

    record Enriched(Event event, String region) {}
    record GroupKey(Instant windowStart, String region) {}

    record Totals(long count, BigDecimal sumVnd) {
        static Totals zero() {
            return new Totals(0L, BigDecimal.ZERO);
        }

        static Totals combine(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.sumVnd().add(b.sumVnd()));
        }

        BigDecimal averageVnd() {
            if (count == 0) {
                throw new IllegalStateException("EMPTY_GROUP");
            }
            return sumVnd.divide(
                BigDecimal.valueOf(count),
                2, RoundingMode.HALF_UP);
        }
    }

    static String normalize(String value) {
        return value == null
            ? null : value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_ROW");

        String id = normalize(raw.eventId());
        String customer = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (id == null || id.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (customer == null || customer.isBlank())
            return new Rejected(id, "MISSING_CUSTOMER");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(id, "INVALID_STATUS");
        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(id, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0) {
            return new Rejected(id, "INVALID_AMOUNT");
        }
        // All valid amounts are whole VND, scale = 0.
        amount = amount.setScale(0, RoundingMode.UNNECESSARY);

        if (raw.occurredAtText() == null ||
                raw.occurredAtText().isBlank()) {
            return new Rejected(id, "MISSING_TIMESTAMP");
        }
        try {
            Instant instant = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();
            return new Accepted(new Event(
                id, customer, Status.valueOf(status),
                amount, instant));
        } catch (DateTimeParseException ex) {
            return new Rejected(
                id, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String id, String customer, String status,
        String amount, String occurredAt
    ) {
        return new RawEvent(
            id, customer, status, amount, occurredAt);
    }

    static Instant windowStart(Instant instant) {
        long startSeconds =
            Math.floorDiv(instant.getEpochSecond(), 300L) * 300L;
        return Instant.ofEpochSecond(startSeconds);
    }

    static GroupKey groupOf(Enriched value) {
        return new GroupKey(
            windowStart(value.event().occurredAt()),
            value.region());
    }

    // Collector avoids sharing a mutable HashMap across workers.
    static Map<GroupKey, Totals> aggregate(
        Stream<Enriched> input
    ) {
        return input.collect(Collectors.toMap(
            AssociativeAggregationDemo::groupOf,
            e -> new Totals(1L, e.event().amountVnd()),
            Totals::combine
        ));
    }

    // Merge partial maps by matching GroupKey.
    static Map<GroupKey, Totals> mergePartials(
        List<Map<GroupKey, Totals>> partials
    ) {
        Map<GroupKey, Totals> result = new HashMap<>();
        for (Map<GroupKey, Totals> part : partials) {
            for (Map.Entry<GroupKey, Totals> entry
                    : part.entrySet()) {
                result.merge(
                    entry.getKey(), entry.getValue(),
                    Totals::combine);
            }
        }
        return result;
    }

    public static void main(String[] args) {
        // Three source partitions, with E02 duplicated across partitions.
        List<List<RawEvent>> inputParts = List.of(
            List.of(
                row("E01", "C01", "PAID", "100000",
                    "2026-11-01T09:00:10Z"),
                row("E02", "C02", "PAID", "80000",
                    "2026-11-01T09:01:00Z"),
                row("E03", "C01", "PAID", "50000",
                    "2026-11-01T09:02:00Z"),
                row("E05", "C01", "CANCELLED", "60000",
                    "2026-11-01T09:03:00Z")
            ),
            List.of(
                row(" e02 ", "C02", " paid ", "80000",
                    "2026-11-01T16:01:00+07:00"),
                row("E04", "C02", "PAID", "70000",
                    "2026-11-01T09:06:00Z"),
                row("E06", "C01", "PAID", "30000",
                    "2026-11-01T09:04:59Z"),
                row("E08", "C99", "PAID", "40000",
                    "2026-11-01T09:02:30Z")
            ),
            List.of(
                row("E07", "C02", "PAID", "90000",
                    "2026-11-01T09:07:30Z"),
                row("E09", "C01", "PAID", "20000",
                    "2026-11-01T09:05:15Z"),
                row("E10", "C01", "PAID", "bad",
                    "2026-11-01T09:01:25Z")
            )
        );

        List<ParseResult> parsed = inputParts.stream()
            .flatMap(List::stream)
            .map(AssociativeAggregationDemo::parse)
            .toList();

        List<Rejected> invalid = parsed.stream()
            .filter(p -> p instanceof Rejected)
            .map(p -> (Rejected) p)
            .toList();

        List<Event> valid = parsed.stream()
            .filter(p -> p instanceof Accepted)
            .map(p -> ((Accepted) p).event())
            .toList();

        // Simulate GLOBAL dedup before creating partial SUMs.
        Map<String, Event> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Event event : valid) {
            Event old = unique.putIfAbsent(
                event.eventId(), event);
            if (old != null) {
                if (!old.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
            }
        }

        List<Event> paid = unique.values().stream()
            .filter(e -> e.status() == Status.PAID)
            .toList();

        Map<String, String> regionByCustomer =
            Map.of("C01", "North", "C02", "South");

        List<Event> unmatched = paid.stream()
            .filter(e -> !regionByCustomer.containsKey(
                e.customerId()))
            .toList();

        List<Enriched> included = paid.stream()
            .flatMap(e -> Optional.ofNullable(
                    regionByCustomer.get(e.customerId()))
                .map(r -> new Enriched(e, r))
                .stream())
            .toList();

        // Split 7 deduplicated contributions into 3 simulated shards.
        List<List<Enriched>> shards = new ArrayList<>();
        for (int i = 0; i < 3; i++) {
            shards.add(new ArrayList<>());
        }
        for (int i = 0; i < included.size(); i++) {
            shards.get(i % shards.size()).add(included.get(i));
        }

        List<Map<GroupKey, Totals>> partials = shards.stream()
            .map(shard -> aggregate(shard.stream()))
            .toList();

        Map<GroupKey, Totals> sequential =
            aggregate(included.stream());
        Map<GroupKey, Totals> forward =
            mergePartials(partials);

        List<Map<GroupKey, Totals>> reverseOrder =
            new ArrayList<>(partials);
        Collections.reverse(reverseOrder);
        Map<GroupKey, Totals> backward =
            mergePartials(reverseOrder);

        Map<GroupKey, Totals> parallel =
            aggregate(included.parallelStream());

        boolean forwardEqual = sequential.equals(forward);
        boolean reverseEqual = sequential.equals(backward);
        boolean parallelEqual = sequential.equals(parallel);
        if (!forwardEqual || !reverseEqual || !parallelEqual) {
            throw new AssertionError(
                "PARTITION_MERGE_RECONCILIATION_FAILED");
        }

        System.out.printf(
            "raw=%d valid=%d invalid=%d duplicates=%d " +
            "unique=%d cancelled=%d paid=%d unmatched=%d " +
            "included=%d shards=%d groups=%d%n",
            parsed.size(), valid.size(), invalid.size(),
            duplicates, unique.size(), unique.size() - paid.size(),
            paid.size(), unmatched.size(), included.size(),
            shards.size(), sequential.size());

        System.out.println(
            "SEQUENTIAL_EQUALS_PARTITION_MERGE=" + forwardEqual);
        System.out.println(
            "REVERSE_MERGE_EQUALS=" + reverseEqual);
        System.out.println(
            "PARALLEL_STREAM_EQUALS=" + parallelEqual);

        sequential.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().windowStart())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> {
                Totals total = entry.getValue();
                System.out.printf(
                    "%s | %s | count=%d | revenue=%s " +
                    "| average=%s%n",
                    entry.getKey().windowStart(),
                    entry.getKey().region(), total.count(),
                    total.sumVnd().toPlainString(),
                    total.averageVnd().toPlainString());
            });

        long count = sequential.values().stream()
            .mapToLong(Totals::count).sum();
        BigDecimal revenue = sequential.values().stream()
            .map(Totals::sumVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.printf(
            "reportCount=%d reportRevenue=%s%n",
            count, revenue.toPlainString());

        invalid.forEach(r -> System.out.println(
            "REJECT " + r.eventId() + " " + r.reason()));
        unmatched.forEach(e -> System.out.println(
            "UNMATCHED " + e.eventId()));
    }
}
```

### 8.3. Expected output

```text
raw=11 valid=10 invalid=1 duplicates=1 unique=9 cancelled=1 paid=8 unmatched=1 included=7 shards=3 groups=4
SEQUENTIAL_EQUALS_PARTITION_MERGE=true
REVERSE_MERGE_EQUALS=true
PARALLEL_STREAM_EQUALS=true
2026-11-01T09:00:00Z | North | count=3 | revenue=180000 | average=60000.00
2026-11-01T09:00:00Z | South | count=1 | revenue=80000 | average=80000.00
2026-11-01T09:05:00Z | North | count=1 | revenue=20000 | average=20000.00
2026-11-01T09:05:00Z | South | count=2 | revenue=160000 | average=80000.00
reportCount=7 reportRevenue=440000
REJECT E10 INVALID_AMOUNT
UNMATCHED E08
```

### 8.4. Why do all three ways produce the exact same result?

- `aggregate(included.stream())` processes all **seven valid contributions** sequentially.
- `aggregate(shard.stream())` creates partial `Map<GroupKey,Totals>`. `mergePartials` combines two values **for the same key** using `Totals.combine`.
- `mergePartials` over reversed shards creates a **different merge tree/order**, yet `(count,sum)` preserves exact integer and decimal arithmetic.
- `aggregate(included.parallelStream())` lets the Stream API split work and merge collector-managed partials. No lambda directly adds into a shared external `HashMap`.
- `BigDecimal` in the sample is normalized to whole VND (scale 0), so addition never rounds. `Math.addExact` detects counter overflow instead of silently wrapping.

**Never generalize that every `parallelStream()` is faster or every `reduce` keeps identical results.** Only properly modeled data and combiners allow splitting like this.

### 8.5. Input and output reconciliation

```text
raw = invalid + valid
    = 1 + 10 = 11

valid = duplicates + unique
      = 1 + 9 = 10

unique = cancelled + paid
       = 1 + 8 = 9

paid = unmatched + included
     = 1 + 7 = 8

North / 09:00:
  E01 100000 + E03 50000 + E06 30000
  = 180000; count=3

South / 09:00:
  E02 80000
  = 80000; count=1

North / 09:05:
  E09 20000
  = 20000; count=1

South / 09:05:
  E04 70000 + E07 90000
  = 160000; count=2

reportCount = 3+1+1+2 = 7
reportRevenue = 180000+80000+20000+160000
              = 440000 VND
```

If deduplication ran **only inside each source partition**, E02 would be counted twice:

```text
Wrong included count = 8
Wrong revenue = 440000 + 80000 = 520000 VND
```

Addition is still associative: **the bug comes from feeding a duplicated contribution set before merging**. Reconciliation must therefore span **parse → dedup → filter → join → group → merge**, not just compare `SUM`.

### 8.6. Boundaries and limitations of the sample code

- `inputParts` are finite `List`s simulating partitions; `parallelStream()` uses CPUs **within one JVM**, not multi-machine distribution.
- Global dedup is simulated with a centralized `LinkedHashMap` for easy verification; production may need **shuffling by `eventId`**, a state store, or sink unique constraints.
- The example groups into 5-minute UTC tumbling windows by `event time`. It **does not implement watermarks**, allowed lateness, late corrections, or checkpoints.
- `Collectors.groupingByConcurrent` was omitted because the lesson demonstrates **separate partial states followed by merge**; a concurrent collector does not guarantee downstream accumulators can mutate concurrently.
- Sample rows are independent `PAID` events with no order-level revision updates. With state snapshots, pick the authoritative version and retract old contributions.
- With multiple currencies or units, **group or convert per contract** before adding; `100 VND + 10 USD` is not a valid sum.
- Production still requires verifying complete partition reads, consistent reference snapshot versions, idempotent sinks, and retry policies.
- The three map-equality checks here are **a sanity check on sample data**, not a substitute for dedicated QA, build/test suites, and distributed testing before production release.

## 9. `Stream.reduce`, `collect`, and Combiners: Picking the Right Contract

Java Streams offer two main reduction patterns:

### 9.1. Immutable `reduce`

```java
Totals result = values
    .map(e -> new Totals(1L, e.amountVnd()))
    .reduce(Totals.zero(), Totals::combine);
```

This fits cleanly when:

- `Totals.zero()` is the **identity**.
- `Totals.combine` is **associative** and side-effect-free.
- No overflow occurs within valid ranges.
- `values` already contains the exact intended contributions.

This snippet assumes `values` is a `Stream<Event>` matching the program's types. With `parallel()`, the Stream API may regroup merges arbitrarily, making associativity a practical requirement.

### 9.2. `collect` with mutable accumulators

`Collectors.toMap` and `groupingBy` manage creating and merging containers per collector rules. For custom collectors, three pieces must match:

- **Supplier:** creates a **fresh** container rather than sharing one instance across unmerged branches.
- **Accumulator:** folds one element into a container per contract.
- **Combiner:** merges two containers without dropping or duplicating data.

**Never tag a collector `CONCURRENT`** if the accumulator/container is not truly safe under concurrent calls from multiple threads. Never assume an outer `ConcurrentHashMap` suffices if mutable values inside are updated unsynchronized.

### 9.3. Counterexample: side effects on shared state

```java
// UNSAFE for parallel summation:
long[] count = {0L};
orders.parallelStream().forEach(order -> {
    count[0]++;    // race condition / lost update
});
```

Multiple threads read/write `count[0]`, losing increments. Replace with reduction:

```java
long count = orders.parallelStream().count();
```

or an appropriate collector. `AtomicLong.incrementAndGet` makes a counter thread-safe, yet still brings **contention, order dependence, and side effects**, without addressing dedup, retries, or partition-level correctness.

### 9.4. Encounter order and unordered sources

If an algorithm needs "the first 5 records" or ordered string concatenation, define a **deterministic business order** (such as `(eventTime,eventId)`), never "whichever worker finishes first."

Parallel pipelines can originate from ordered sources, yet never rely on `forEach` completion order for logic. For partition-invariant results, build stable comparators/tie-breakers or carry sequence metadata to merge properly.

## 10. Why Not Every Transformation Splits Arbitrarily?

### 10.1. Pure per-row operations

Operations such as:

```text
map(event)        → normalizeId
filter(event)     → status == PAID
validate(event)   → parse amount/time
```

split easily when each depends **only on the current record** and a frozen config version.

Yet if `map` reads `Instant.now()` to filter "transactions in the last 5 minutes," workers or reruns on the same event can disagree. If the function queries a mutating reference table, two shards can see different snapshots.

Therefore, **purity/determinism** in generating contributions is a prerequisite for meaningful merges.

### 10.2. `distinct`, `sorted`, and `limit`

- Exact `distinct` must know whether an element appeared **across the entire dataset** by equality key; per-shard distinct fails if IDs span shards.
- Global `sorted` must merge-sort across shards or shuffle/sort, never simply concatenate locally sorted chunks in worker completion order.
- `limit(K)` takes the first K items in a specific order; letting shards grab K items in arrival order and merging does not match global `limit(K)`.
- **Top-K by consistent comparator** can merge partial top-Ks given deterministic tie-breakers and uniform scope, unlike `limit(K)` over arbitrary encounter order.

### 10.3. Joins and groups with mismatched partition keys

If dataset A is partitioned by `orderId` while dataset B is partitioned by `customerId`, joining `A.customerId=B.customerId` typically requires **shuffle/repartition** so matching keys co-locate.

You cannot join locally inside each shard and add results unless **co-partitioning** is guaranteed or the smaller table is broadcast as an immutable snapshot.

In distributed engines, shuffles cost significant network and RAM; partition key choice impacts both **correctness** and performance.

## 11. Associativity and Partitioning with Time Windows

### 11.1. Keys must include the true window

In streaming, aggregations are typically keyed by:

```text
(windowStart, windowEnd, region, metricVersion)
```

With tumbling window `[09:00,09:05)`, an event at exact `09:05:00` belongs to the next window. When partitioning by event time, every worker must use **identical epoch alignment, timezone, and boundaries**.

If one worker sums by UTC day while another uses `Asia/Ho_Chi_Minh` day, daily reports cannot merge accurately just because `SUM` is associative.

### 11.2. Watermarks are not arithmetic merges

`SUM`/`COUNT` can have associative partial states, yet watermarks/triggers/allowed lateness govern **when state emits or closes**. Partitions can advance event time at different speeds; letting a fast partition's watermark close windows globally drops valid events from slower partitions.

A system needs:

- Per-source watermark rules and cross-partition min-watermark merging.
- Late-event, update/retraction, and state-TTL policies.
- Idempotency when a window emits multiple versions.
- Reconciliation by `(window,region,resultVersion)`, never summing multiple emitted versions as new transactions.

**Accumulator associativity does not automatically handle late data or state recovery.**

### 11.3. Session windows and updates/deletions

Session windows can **merge two open sessions** when a late event bridges them. Beyond merging `SUM`, you must update keys, timers, and supersede previously emitted session outputs.

If an event is cancelled or shifts windows, retract its contribution. `SUM` can subtract if the old amount is known; `MIN`/`MAX` cannot easily retract from extremum-only state; `COUNT DISTINCT` needs reference counts or a ledger when deleting one of multiple occurrences of an ID.

## 12. Batch, Micro-Batch, and Distributed Processing

### 12.1. Batch: manifests and partial merges

A solid batch run locks down:

```text
runId=R1
inputManifest=M1
partitions={P1,P2,P3}
referenceSnapshot=REF1
algorithmVersion=V1
```

Each partition writes partials keyed by `(runId,partitionId,groupKey)`, then the coordinator picks **exactly one valid partial per partition** before merging. If a partition retries twice and writes two partials, never sum both merely because `SUM` is associative.

Re-running with the same manifest and contract must yield matching per-group results; changing shard order must never alter exact `BigDecimal`/integer-count results within valid bounds.

### 12.2. Micro-batch: state carried across waves

Each micro-batch is a finite slice, yet aggregations accumulate across waves:

```text
Batch 1 → state S1
Batch 2 → merge(S1, partialBatch2)
Batch 3 → merge(..., partialBatch3)
```

If an event from batch 1 replays in batch 3, dedup/idempotency is required. If batch 3 updates an older event, apply updates/retractions rather than treating it as a new independent contribution.

### 12.3. Distributed systems: associativity cuts shuffle, does not eliminate it

A combiner reduces network traffic:

```text
Before shuffle:
  (North,1), (North,1), (North,1), (South,1)

After local combine:
  (North,3), (South,1)
```

Yet when the same key spans workers, partials sharing that key still must reach one reducer or a consistent merge protocol. A **hot key** (skew) can bottleneck its destination worker even with a combiner.

1:N joins, grouped top-K, median, and distinct require heavier state/network than `SUM/COUNT`. Weigh shuffle bytes, state RAM, spill-to-disk, checkpoints, and backpressure before raising partition counts.

### 12.4. Parallelism and speed

There is no law that "doubling workers doubles speed." Overhead comes from:

- Task splitting, thread scheduling, building partial maps.
- Shuffle/network, merging, and waiting on the slowest shard.
- Serialization/state backend, GC, and contention.
- Join fan-out, partition skew, disk spill.
- Sink backpressure, long checkpoints, or slow source reads.

On small datasets, `parallelStream()` can be **slower** than sequential execution due to coordination costs. Choose parallelism via benchmarks and data profiles, not just because the operation is associative.

## 13. Safe Protocols for Partial Results and Replays

Suppose worker A computed partial revenue `180000`, wrote it to storage, and crashed before saving progress. Upon restart, it recomputes and emits **the same partial** again.

If the coordinator computes:

```text
SUM(all partial rows received)
```

the same partition can be added twice. A safer protocol:

```text
Partial identity:
  (runId, inputPartitionId, contractVersion, groupKey)

Partial payload:
  count, sumAmount, sourceRange, sourceChecksum, attemptEpoch

Coordinator:
  verify inputPartitionId set is complete and unique,
  select only one committed attempt,
  merge by groupKey,
  reconcile full source scope,
  publish generation atomically.
```

In streaming, coordinate **state checkpoints + source offsets + sink commits**. If state adds a contribution while the offset rolls back, replays can double-count without protections. If the offset commits before state records the contribution, records can be lost.

**Exactly-once** only has meaning over the source, state, and sink scope actually guaranteed; a non-idempotent external API can still be called twice.

## 14. Reconciling Correctness and Partition Independence

A pipeline can pass a `SUM(total)` check yet still be wrong per region or window. At least three verification layers are needed.

### 14.1. Row-count reconciliation

```text
raw
 = invalid + valid

valid
 = duplicates + unique

unique
 = businessFiltered + businessEligible

businessEligible
 = unmatched + included

SUM(report.count)
 = included            (if 1 event → 1 group)
```

Equations must match **classification order**, join cardinality, and business definitions. If one event validly enters two sliding windows, `SUM(report.count)` can exceed `included`.

### 14.2. Merge reconciliation

Given identical inputs and contracts, compare:

1. Sequential execution over all normalized data.
2. Forward merge of partials across varied splits.
3. Reverse merge of the exact same partials.
4. `parallelStream()` collector output.
5. For distributed systems, results after repartition/rescale against a frozen snapshot.

Perform comparisons **per `groupKey`**, not just on global totals.

### 14.3. Properties worth testing

- **Identity:** `merge(zero,a)=merge(a,zero)=a`.
- **Associativity:** `merge(merge(a,b),c)=merge(a,merge(b,c))` over valid values.
- **Commutativity** when order-independence is required: `merge(a,b)=merge(b,a)`.
- **Partition invariance:** identical input yields identical output under any valid split.
- **Duplicate invariance:** re-delivering an identical event leaves reports unchanged after dedup.
- **Conflict handling:** same ID with different payload never picks whichever worker finished first.
- **Join cardinality:** never multiplies rows beyond defined semantics.
- **Window boundary:** event at the end of `[start,end)` enters the next window.
- **Update/retraction:** changing amount/status retracts the exact old contribution.
- **Replay/failure:** retrying a shard or sink mutation never adds twice.

For `double`, assert within **error tolerances** rather than strict `==` across merge orders. For whole-unit `BigDecimal` as in the demo, compare exact decimal values and canonical scale.

## 15. Counterexamples to Know by Heart

### 15.1. Average of averages

```text
Shard A = [10,20,30], avgA=20
Shard B = [100],      avgB=100

(avgA+avgB)/2 = 60         ← Wrong
SUM([10,20,30,100])/4 = 40 ← Right
```

Merge `(sum,count)` instead: `(60,3)+(100,1)=(160,4)`.

### 15.2. Pre-grouping too coarsely then trying to re-key

```text
Shard A: North total = 100
Shard B: North total = 200
Shard C: South total = 300
```

Retaining only `sumAll=600` loses the information needed to report North and South separately. **Key state choice** governs downstream splittability and transformations.

### 15.3. `MIN` does not support deletion automatically

```text
MIN([1,5,7]) = 1
Delete 1 → new MIN = 5

State holding only 1 cannot deduce 5.
```

### 15.4. Result picked by worker completion order

```text
Worker A processes 09:00 event, finishes at 09:12
Worker B processes 09:05 event, finishes at 09:07
```

If "first event" means earliest by event time, output must be **09:00**, not the worker finishing at `09:07`. Use a comparator with a stable tie-breaker.

### 15.5. Splitting one source while reference shifts mid-run

```text
A joins C01 → North per REF1
B joins C01 → South per REF2
```

Exact partial addition still yields an unexplainable report where **one customer sits in two regions in the same run**. Version reference snapshots or run temporal/as-of joins per contract.

## 16. Checklist for Designing Splittable and Mergeable Computations

- **Metric definition:** what is counted, which records qualify, which currency/window/region units apply?
- **Input grain:** single event, current order, or ledger entry?
- **Dedup:** `eventId`/business version key, cross-partition scope, conflict policy?
- **Lift:** what state does each record build? Is extra data needed for edits/deletions?
- **Combine:** is merge associative? Has identity? Requires commutativity?
- **Finish:** are division/rounding/formatting deferred strictly to the end?
- **Key:** does `groupKey` keep all needed reporting attributes? Do all workers share timezone/contracts?
- **Join:** can it multiply rows? Is the reference snapshot uniform?
- **Order:** does computation depend on order? Are sequences and tie-breakers consistent?
- **Overflow/precision:** `long`/`BigDecimal`/`double` with explicit rules?
- **Partial state:** are size, retention, and serialization acceptable?
- **Parallelism:** are shared mutable state, races, and unsafe collectors avoided?
- **Distributed:** is co-partitioning/shuffling aligned by the right key?
- **Window:** event time vs. processing time, boundaries, and watermarks clear?
- **Late updates:** can closed windows retract or backfill?
- **Failures:** are shard retries, checkpoints/offsets, and sink idempotency aligned?
- **Validation:** tested sequential vs. varied splits, reversed merges, and distributed runs?
- **Performance:** is the bottleneck CPU, network, memory, state backend, or sink?

## 17. Exercises and Self-Practice Scenarios

1. Prove that component-wise addition on `(count,sum)` tuples is associative with identity `(0,0)`.
2. Given `A=[10,20]`, `B=[100]`, compute the wrong AVG from averaging partial AVGs, then compute the right AVG via `(sum,count)`.
3. For weighted average, specify intermediate state and merge formula; what happens when weight sum equals 0?
4. Explain why string concatenation is associative but not commutative. When can it run in parallel while preserving order?
5. Why does `(100-30)-20` differ from `100-(30-20)`? Rewrite "revenue minus refunds" as a sum of signed contributions.
6. Switch `BigDecimal` in the demo to `double`; craft large/small numbers and compare results across merge orders.
7. Add a test with an empty partition; verify `Totals.zero()` leaves the merge unchanged.
8. In the demo, why was `E02` across A and B not double-counted despite B using `+07:00`?
9. Compute the wrong revenue if distinct ran per partition before merging `SUM`. Identify the cause and propose shuffling by `eventId`.
10. An order has two items and three promotions. Why does `SUM(order.amount)` after joining yield 6× the original amount? Propose fixes preserving grain.
11. For `COUNT DISTINCT` across 3 shards holding IDs `[A,B]`, `[B,C]`, `[D]`, compare summing shard counts vs. set union.
12. Given `[1,5,7]` and `[2,9]`, find merged `MIN`. If the minimum is deleted, what extra state is needed?
13. Design Top-3 by amount with tie-breaking by `eventId`. What condition makes merging local top-3s yield the exact global top-3?
14. What hazard lies in `parallelStream().forEach(e -> sharedSum[0] += e.amount())`? Rewrite with a collector/reduce.
15. Given event-time windows `[09:00,09:05)` and `[09:05,09:10)`, which key receives an event at exact `09:05:00`?
16. A late event updates an already-emitted `ON_TIME` window. Does associativity of `SUM` guarantee the sink processes the correction once? What metadata is needed?
17. Order snapshot `O101/v2` replaces `O101/v1`. If partials simply add both, how does current-revenue KPI break and how do you fix it?
18. Simulate a worker retry writing partition A's partial twice. Design keys/idempotency or attempt selection to prevent doubling the total.
19. If a stream has 5 partitions and one stays idle, how can watermark progression and window closure be affected?
20. A batch switches `ZoneId` from UTC to `Asia/Ho_Chi_Minh` while holding only UTC daily totals. Why can't you just rename keys to re-allocate money?
21. Using the demo, add a `PAID` event of 10000 to `South/09:00`; predict its `count, sum, average` and grand totals.
22. Design a reconciliation table tracking `raw,invalid,duplicate,unique,cancelled,paid,unmatched,included,groups,revenue` for a distributed pipeline.
23. Write a property-based test generating random `Totals` (without overflow) to check associativity, identity, and commutativity of `combine`.
24. A weighted average uses `double` per partition and rounds each shard's result. Propose error-reduction techniques and tolerance-based checks.
25. If exact median is required over an unbounded stream, why is `(sum,count)` partial state insufficient and how must state/retention/sketches be considered?

**Takeaway:** **Associativity** lets partials merge under different parenthesizations; **commutativity** eliminates merge-order sensitivity; **identity** supports empty shards. Yet **decomposability of a computation** also demands **sufficient intermediate state, proper key partitioning, non-duplicated/non-missing inputs, and uniform processing contracts**. In **DATA_PROCESSING**, spanning Java Collections/Stream API to batch, streaming, and distributed processing, separate `lift/combine/finish`, preserve `(sum,count)` instead of rounded averages, eliminate side effects and race conditions, and reconcile across splits, replays, windows, checkpoints, and outputs so parallel computations are both fast and semantically right.
