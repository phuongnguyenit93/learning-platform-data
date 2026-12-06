# Partial Aggregation and Result Merging

> **Chapter:** Grouping and Aggregation  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguish batch, streaming, and distributed processing while handling state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **single-pass global aggregation** from **partial aggregation followed by merging**.
2. Define grouping keys, data scopes, accumulation state, and merge operations aligned with business outputs.
3. Explain why `SUM`, `COUNT`, and `MIN`/`MAX` merge via dedicated rules, whereas `AVG` must maintain both **sum and count**.
4. Write Java 17 programs using `Map`, `Collectors.toMap`, `BigDecimal`, and the Stream API to aggregate across partitions and merge results accurately.
5. Identify metrics **that cannot be merged from local final outputs alone**, such as exact medians or distinct counts computed by adding local counts.
6. Design partial aggregation for batch, windowed streaming, and distributed processing with state persistence, duplicate-write prevention, recovery, and verification.

## 2. From Single-Pass Aggregation to Partial Aggregation

Suppose a system has millions of payment transactions and needs the **total amount and count of `PAID` transactions per customer**. The straightforward approach reads all records, groups by `customerId`, and sums/counts per group. When data spans multiple files, partitions, or machines, you can reduce traffic by **aggregating close to where data is read**.

```mermaid
flowchart LR
    A[(Source / Partition A)] --> VA["Validate + filter PAID"]
    B[(Source / Partition B)] --> VB["Validate + filter PAID"]
    VA --> PA["Partial aggregate by customerId"]
    VB --> PB["Partial aggregate by customerId"]
    PA --> M["Merge partials by customerId"]
    PB --> M
    M --> D["Finalize: sum, count, average"]
    D --> S[(Report sink)]
    VA -->|Invalid| E[(Error sink)]
    VB -->|Invalid| E
```

Key distinctions:

- **Direct aggregation:** each raw record feeds straight into a shared accumulator or global grouping step.
- **Partial aggregation:** each partition/chunk/sub-job computes **intermediate state** per key (e.g., `sum` and `count`).
- **Merge:** combines multiple intermediate states sharing the **same key and time scope**.
- **Finalize:** produces display values or sink records from merged state—for example, `average = sum / count` with rounding rules.

Not every aggregation can be reduced this way. The deciding criterion is: **does the intermediate state contain enough information for merging to yield the exact same result as processing all records directly?**

## 3. Hand-Calculated Example Across Two Partitions

Suppose the source is already parsed, validated, and normalized; each `paymentId` is a unique transaction, all amounts are in **VND**, and there are no refunds. Data is split as follows:

**Partition A**

| paymentId | customerId | status | amountVnd |
|---|---|---|---:|
| `p-01` | `c-01` | PAID | 120000 |
| `p-02` | `c-02` | PAID | 50000 |
| `p-03` | `c-01` | PENDING | 30000 |

**Partition B**

| paymentId | customerId | status | amountVnd |
|---|---|---|---:|
| `p-04` | `c-01` | PAID | 80000 |
| `p-05` | `c-02` | PAID | 25000 |
| `p-06` | `c-01` | PAID | 20000 |

After filtering for `PAID`, each partition computes **two state fields** per customer: `(sum, count)`.

| customerId | Partial A `(sum, count)` | Partial B `(sum, count)` | After merge |
|---|---|---|---|
| `c-01` | `(120000, 1)` | `(100000, 2)` | `(220000, 3)` |
| `c-02` | `(50000, 1)` | `(25000, 1)` | `(75000, 2)` |

Results after finalization:

| customerId | Total VND | PAID transaction count | Average VND/transaction, rounded to 2 decimals |
|---|---:|---:|---:|
| `c-01` | 220000 | 3 | 73333.33 |
| `c-02` | 75000 | 2 | 37500.00 |

The `PENDING` record in A does not contribute. **Do not count `PENDING` records and then divide the `PAID` sum by the count of all statuses.** Filter ordering and denominator definition are part of the contract.

### Why Not Average the Two Averages?

For `c-01`, partial A has average `120000 / 1 = 120000`; partial B has average `100000 / 2 = 50000`. Averaging those two results gives:

\[
\frac{120000 + 50000}{2} = 85000
\]

which is **wrong**. The two partitions have **different transaction counts**, so you must merge sums and counts:

\[
\operatorname{AVG} = \frac{\sum_i \operatorname{sum}_i}
{\sum_i \operatorname{count}_i}
=\frac{120000+100000}{1+2}
=73333.333\ldots
\]

Values must be rounded per sink rules **only after merging**, rather than rounding each local average and combining.

## 4. Mathematical Model: State, Accumulation, and Merge

Let the records belonging to key `k` be `R_k`. We design a state `S_k` and a merge operator `⊕` such that:

\[
\operatorname{state}(A \uplus B)
=\operatorname{state}(A)\oplus\operatorname{state}(B)
\]

where `A` and `B` are two **non-overlapping** data slices within the same computation scope, and `\uplus` is union preserving multiplicities (*multiset union*). For sum and count:

\[
S=(\text{sum},\text{count}),\qquad
(s_1,c_1)\oplus(s_2,c_2)=(s_1+s_2,c_1+c_2)
\]

The identity element is:

\[
e=(0,0),\qquad S\oplus e=e\oplus S=S.
\]

For merging to be independent of how data is chunked or how the merge tree is parenthesized, `⊕` must be **associative**:

\[
(A\oplus B)\oplus C=A\oplus(B\oplus C).
\]

In distributed environments, if merging must also be **independent of the arrival order** of partials, **commutativity** is required as well:

\[
A\oplus B=B\oplus A.
\]

Exact arithmetic sums and counts have these properties when they do not overflow representation limits. However:

- `String.concat` or list concatenation is **not commutative**: `"ab" != "ba"`.
- “Keep last record by arrival order” cannot be merged in arbitrary order without global ordering metadata.
- Sums on `double`/`float` can differ in trailing digits because floating-point addition is **not strictly associative** on hardware; for money, prefer `BigDecimal` or integers in the smallest unit with overflow checks.
- If one partial shares duplicate records with another partial, combining them **doubles** those contributions; associativity does not solve duplicated inputs.

**A mergeable state does not imply an idempotent merge operation.** For `SUM`, `S ⊕ S = 2S`, not `S`. You must prevent double processing via keys, checkpoints, transactions, or deduplication mechanisms.

## 5. Which Aggregations Are Mergeable?

| Business metric | Typical minimal partial state | Right merge | Notes |
|---|---|---|---|
| `SUM(amount)` | `sum` | Add `sum`s | Units, numeric type, overflow, and duplicates |
| `COUNT(*)` | `count` | Add `count`s | Define precisely which records count |
| `MIN(x)` | Minimum value or “empty” | Take min of non-empty partials | Never default to 0 if negative values exist |
| `MAX(x)` | Maximum value or “empty” | Take max | Requires clear comparator and `null` handling |
| `AVG(amount)` | `(sum, count)` | Add components then divide **once** | Never unweighted mean of local averages |
| Variance | `count`, `mean`, and deviation state like `M2`; or sum/sumSq with precision limits | Weighted merge formula with mean correction | Local `AVG`/variance alone is insufficient; watch numerical stability |
| Exact `COUNT(DISTINCT id)` | Set of IDs (or lossless unique representation) | **Set union**, then count | Adding per-shard distinct counts double-counts cross-shard IDs |
| Exact median/percentiles | Data sufficient for global distribution/order | Dedicated algorithm/index/state | Median of medians is generally wrong |
| Top K by complete score | Local top-K candidate set with consistent comparator | Select global top K from candidates | Valid only when scores are independent and do not need pre-aggregation by key |

Operations like `SUM` and `COUNT` are called **distributive aggregates**; `AVG` is an **algebraic aggregate** because it can be represented via a fixed-size state tuple `(sum,count)`. Problems such as exact median over arbitrary sets lack a simple fixed-size state guaranteeing exact results for all inputs.

For massive distinct-count problems, mergeable approximate structures like HyperLogLog can be used when the business **tolerates error**. Never swap exact results for approximations without documenting error bounds, hash seeds, and compatibility contracts.

## 6. Designing Grouping Keys and Data Scope

One partial may merge with another only when they share the **same business key** and **same computation scope**. If the report measures revenue by customer **and by day**, the key must include both components:

```java
record RevenueKey(String customerId, LocalDate businessDate) {}
```

Do not group only by `customerId` and sum across multiple days; nor concatenate `customerId + "|" + date` without escaping rules and consistent date formatting. A `record` creates a typed key with component-based `equals/hashCode`.

For time-based event sources, specify:

- Is business date calculated in **UTC** or `Asia/Ho_Chi_Minh`? The same `Instant` can map to two different dates across timezones.
- Is the date derived from **event time** or ingestion time? Late data may need to update an earlier day's group.
- Can a payment be replayed or updated? Define deduplication keys before summing.
- At what point in time are customer join attributes resolved? A customer changing region can shift the grouping key.
- Do all partials share the same amount parsing, `PAID` status rules, and **VND** unit? Never sum VND and USD directly.

When these rules diverge, numeric addition still runs yet aggregates **the wrong entities**.

## 7. Java 17: Partial Aggregation per Partition Followed by Merge

The complete program below simulates the two partitions from Section 3. Each partition uses the Java Stream API to filter `PAID` and build a `Map<String, Stats>`; a subsequent step uses `Stream.concat` to combine entries and `Collectors.toMap` to merge matching keys.

**Intentional assumptions:** inputs are already type-checked; `paymentId` is unique across both partitions; all amounts are non-negative and in VND. This exercise focuses on partial aggregation and does not replace production validation/deduplication.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class PartialAggregationExample {
    enum Status { PAID, PENDING, FAILED }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    // Partial state: do not divide for average at this stage.
    record Stats(BigDecimal sum, long count) {
        Stats {
            Objects.requireNonNull(sum, "sum");
            if (count < 0) {
                throw new IllegalArgumentException("COUNT_NEGATIVE");
            }
        }

        static Stats zero() {
            return new Stats(BigDecimal.ZERO, 0);
        }

        static Stats from(Payment p) {
            return new Stats(p.amountVnd(), 1);
        }

        Stats merge(Stats other) {
            return new Stats(
                sum.add(other.sum),
                Math.addExact(count, other.count)
            );
        }

        BigDecimal average(int scale) {
            if (count == 0) {
                throw new IllegalStateException("AVG_UNDEFINED_FOR_EMPTY");
            }
            return sum.divide(
                BigDecimal.valueOf(count), scale, RoundingMode.HALF_UP
            );
        }
    }

    static Map<String, Stats> partial(List<Payment> partition) {
        return partition.stream()
            .filter(p -> p.status() == Status.PAID)
            .collect(Collectors.toMap(
                Payment::customerId,
                Stats::from,
                Stats::merge
            ));
    }

    static Map<String, Stats> merge(
            Map<String, Stats> left, Map<String, Stats> right) {
        return Stream.concat(
                left.entrySet().stream(), right.entrySet().stream())
            .collect(Collectors.toMap(
                Map.Entry::getKey,
                Map.Entry::getValue,
                Stats::merge
            ));
    }

    public static void main(String[] args) {
        List<Payment> partitionA = List.of(
            new Payment("p-01", "c-01", Status.PAID,
                new BigDecimal("120000")),
            new Payment("p-02", "c-02", Status.PAID,
                new BigDecimal("50000")),
            new Payment("p-03", "c-01", Status.PENDING,
                new BigDecimal("30000"))
        );

        List<Payment> partitionB = List.of(
            new Payment("p-04", "c-01", Status.PAID,
                new BigDecimal("80000")),
            new Payment("p-05", "c-02", Status.PAID,
                new BigDecimal("25000")),
            new Payment("p-06", "c-01", Status.PAID,
                new BigDecimal("20000"))
        );

        Map<String, Stats> localA = partial(partitionA);
        Map<String, Stats> localB = partial(partitionB);
        Map<String, Stats> merged = merge(localA, localB);

        // Oracle: process all records under the exact same rules.
        Map<String, Stats> reference = partial(
            Stream.concat(partitionA.stream(), partitionB.stream()).toList()
        );
        if (!merged.equals(reference)) {
            throw new AssertionError("PARTIAL_MERGE_CHANGED_RESULT");
        }

        // TreeMap is used only on output for deterministic key order.
        new TreeMap<>(merged).forEach((customerId, stats) ->
            System.out.printf(
                "%s sum=%s count=%d average=%s%n",
                customerId,
                stats.sum().toPlainString(),
                stats.count(),
                stats.average(2).toPlainString()
            )
        );
    }
}
```

Expected output:

```text
c-01 sum=220000 count=3 average=73333.33
c-02 sum=75000 count=2 average=37500.00
```

### Explaining the Code Choices

- `Stats` is an **immutable record** holding the state needed for merging. `Stats.from` turns one valid transaction into `(amount,1)`; `Stats.merge` adds both `sum` and `count`.
- `Collectors.toMap(keyMapper, valueMapper, mergeFunction)` combines multiple rows sharing the same `customerId`. Without a `mergeFunction`, `toMap` throws on duplicate keys.
- `Stream.concat` in `merge` combines **partials**, not raw source records for recomputation. Because two partitions can contain the same `customerId`, `Stats::merge` is still required in the final collector.
- `BigDecimal` performs exact decimal addition; averaging division happens **only after merging**, with scale 2 and `RoundingMode.HALF_UP` by illustrative convention. In production, rounding rules must be defined by the business.
- `Math.addExact` catches `long` overflow when summing counts. At scales exceeding `long`, change the type or bound counting scopes rather than allowing silent overflow.
- `Map` here guarantees no iteration order; `TreeMap` is applied only when printing to produce deterministic customer ordering, not as a requirement of aggregation.
- `reference` verifies **final outputs** on small test sets. It is not a pattern for running dual pipelines concurrently in large production workloads.

The example omits `paymentId` from `Stats`. That is valid **only when** the source already guarantees the same payment is never counted twice across partitions. When cross-partition deduplication is needed, enforce deduplication protocols at source, state, or sink prior to aggregation.

## 8. Multi-Batch and Multi-Level Merging

A pipeline need not have only two partitions. It can aggregate in a tree:

```mermaid
flowchart TB
    A["Partial A"] --> AB["Merge A + B"]
    B["Partial B"] --> AB
    C["Partial C"] --> CD["Merge C + D"]
    D["Partial D"] --> CD
    AB --> ALL["Global merge"]
    CD --> ALL
    ALL --> END["Finalize"]
```

If the merge operation is associative, then:

\[
((A\oplus B)\oplus C)\oplus D
= (A\oplus B)\oplus(C\oplus D).
\]

Thus the system may partition work by file, page, chunk, partition, or task without changing results **under the arithmetic model and input contract**.

In a stream of `N` records split across `P` partitions where each partition has `U_i` unique keys, shuffling can shrink data volume from roughly `N` raw records down to `\sum_i U_i` partial states. When each customer appears thousands of times per partition, reduction is substantial; when nearly every record has a distinct key, data reduction is minimal and map/state overhead must be weighed.

In single-machine batch jobs, you can periodically flush partials and merge them at the end; **however**, if partials are written to an intermediate sink and read back, each partial needs an identifier, period, and commit status so retries do not double-add the same partial.

### Safety Conditions for Changing the Merge Tree

1. Identical `Stats` types and semantics; never merge a VND `sum` with another currency.
2. Identical grouping and time rules; never merge `day=2026-11-28` with another day.
3. Disjoint source records unless deduplication is in place.
4. Sufficient associativity in merge; if ordering matters, enforce a defined merge order.
5. Do not finalize away state prematurely; for example, do not persist only `avg` and drop `count`.

## 9. Why Are `AVG`, Distinct, and Median Error-Prone When Merging?

### `AVG` Is a Two-Component State

Each group must pass `(sum, count)` to obtain a **weighted average**. If one shard has 1 record averaging 120 and another shard has 100 records averaging 80, the overall average is not 100. It must be:

\[
\operatorname{avg}=\frac{1\times120+100\times80}{1+100}.
\]

Keeping `sum` and `count` also catches empty groups and avoids division by zero. When `count = 0`, `AVG` is usually **undefined** (expressed as `null`/`Optional` per contract), not defaulted to 0.

### `COUNT(DISTINCT)` Cannot Sum Local Counts

Partition A has IDs `{a,b}`, partition B has `{b,c}`. If each returns `countDistinct=2` and you add `2+2=4`, the answer is wrong; the union `{a,b,c}` has only 3 elements.

For exact counts, merge `Set<String>` via set union or partition by key so every ID is counted in one place. Retaining full sets consumes memory proportional to unique IDs. Where error tolerance is allowed, a mergeable sketch like HyperLogLog provides a relatively compact state, though the output is an **estimate**.

### Median Is Not the Median of Medians

Partition A has `[1, 2, 100]`, median 2; partition B has `[3, 4, 5]`, median 4. The two local medians do not carry enough information to recover the global median for arbitrary splits. Practice may require distributional data, global order selection, or error-bounded quantile summaries (for approximate percentiles).

Principle: **never store only a “clean display value” as partial state** unless you have proven that value alone suffices for merging.

## 10. SQL: Merging Group Partials via `UNION ALL`

Suppose payments are stored across two tables `payments_a` and `payments_b`. You can group each table separately, combine **all** partials using `UNION ALL`, and re-aggregate:

```sql
WITH partials AS (
    SELECT
        customer_id,
        SUM(amount_vnd) AS part_sum,
        COUNT(*) AS part_count
    FROM payments_a
    WHERE status = 'PAID'
    GROUP BY customer_id

    UNION ALL

    SELECT
        customer_id,
        SUM(amount_vnd) AS part_sum,
        COUNT(*) AS part_count
    FROM payments_b
    WHERE status = 'PAID'
    GROUP BY customer_id
)
SELECT
    customer_id,
    SUM(part_sum) AS total_vnd,
    SUM(part_count) AS payment_count,
    SUM(part_sum) / NULLIF(SUM(part_count), 0) AS average_vnd
FROM partials
GROUP BY customer_id
ORDER BY customer_id;
```

**Why `UNION ALL`?** Two partials can share the same `customer_id` and even happen to have identical `part_sum`/`part_count` yet represent **two distinct slices of data** that must both contribute. `UNION` removes duplicate rows and can silently drop a valid partial that happens to match another partial's numbers.

**Things to verify:** `amount_vnd` uses a decimal/numeric type without precision loss; `status` is normalized consistently; the two tables do not contain the same replayed transaction; keys, units, and time ranges align. In SQL, `SUM` typically ignores `NULL`s while `COUNT(*)` still counts rows with `amount_vnd = NULL`. To average over valid amounts, validate upstream or use `COUNT(amount_vnd)` per contract; never blindly assume `COUNT(*)` is always the right denominator.

On databases whose query planner supports partial aggregation, `GROUP BY` may already compile to multi-stage `partial/final aggregate` or `hash aggregate` steps. Inspect `EXPLAIN` / actual execution plans instead of manually splitting queries without proven benefit.

## 11. Placement of Partial Aggregation in the Pipeline

Partial state is valid only when placed after the stages required to produce the **right dataset and keys**:

```text
Source → Parse/Validate → Normalize → Dedup (if needed)
       → Business filter → Enrich/Join (if needed for key/value)
       → Local group + partial aggregate → Merge → Finalize → Sink
```

Depending on business rules, some steps may be reordered **once equivalence is proven**:

- **Normalize before grouping:** `" C-01 "` and `"c-01"` collapse to one key if the contract says so. Grouping beforehand splits one customer into two groups.
- **Deduplicate before SUM:** replayed `paymentId` records must be removed from transaction counts and amounts. Per-shard local deduplication **is insufficient** if the same ID appears in two different shards.
- **Filter `PAID` before aggregating:** valid for `PAID` revenue totals, while preserving validation/audit branches or other status sinks if required.
- **Join before grouping when the key depends on the join:** if reporting by `customer.region`, resolve region from the effective snapshot before grouping by region, or prove that split join + merge is equivalent.
- **Never push `HAVING SUM(amount) >= X` down to individual records:** filtering groups by group total differs from filtering individual transactions ≥ X.
- **Never round partials to “save” state:** early rounding produces different sums/averages after merging.

To sum amounts **by customer and currency**, include `currency` in the key. Compute a unified total only after applying currency conversion with explicit exchange rates and timestamps—never directly add differing currencies.

## 12. Distributed Processing: Combiners, Shuffles, and Key Skew

In distributed processing, key-based grouping usually transfers records sharing a key to the same node (*shuffle*). A **combiner / local pre-aggregation** reduces network volume prior to shuffling:

```mermaid
flowchart TB
    subgraph P1["Worker 1"]
      A1["Transactions c-01, c-02..."] --> C1["Local aggregate"]
    end
    subgraph P2["Worker 2"]
      A2["Transactions c-01, c-03..."] --> C2["Local aggregate"]
    end
    C1 --> SH["Shuffle partials by customerId"]
    C2 --> SH
    SH --> R1["Merge state c-01"]
    SH --> R2["Merge state c-02 / c-03"]
    R1 --> S[(Sink)]
    R2 --> S
```

Common benefits:

1. Reduces intermediate records crossing the network, especially when a key repeats frequently within a partition.
2. Lowers pressure on reducers/final aggregators when many events collapse into one partial.
3. Enables multi-level merging across workers without funnelling all raw events to one machine.

However:

- **Skew:** a customer or key with massive volume can overheat CPU/state on one reducer. For addition, consider two-stage sub-splitting/salting of partials followed by a final merge; ensure final keys align so reports are not split wrongly.
- **High key cardinality:** if nearly every record has a distinct key, the partial map approaches input size, consuming RAM. Bound buffers, spill to disk, or let the engine pick an aggregation strategy.
- **Task retries:** failed workers may recompute partials. The system must distinguish **replacement partials** from additive partials; summing both old and new doubles results.
- **Non-commutative or order-dependent state:** do not arbitrarily alter merge order; enforce a deterministic global order or choose another stateful algorithm.

In plain Java, `Collectors.groupingByConcurrent` or `parallelStream()` can improve throughput in certain workloads, but does not provide shuffles, checkpoints, exactly-once guarantees, or out-of-core memory. Never share an unsynchronized mutable `HashMap` across workers.

## 13. Streaming: Partial State by Key and Time Window

In an unbounded stream, you cannot wait until “everything is read” to finalize all results. Instead, maintain `(sum,count)` state per **key and window**; as new events arrive, update the corresponding state.

For example, customer revenue in 5-minute windows based on `eventTime`:

```text
Key = (customerId, windowStart, windowEnd)
State = (sumVnd, count)
On PAID event: state[key] = merge(state[key], (amountVnd, 1))
Emit/Update: key's sum and avg per window policy
```

Partials for the same customer across **different windows** must never be merged into one group. Specify timezone, window boundary rounding, watermarks, and allowed lateness.

| Streaming concern | What must be designed |
|---|---|
| Late events | Update old window state, accept within allowed lateness, or route to reconciliation |
| Watermark | Relative window progress/closing criterion; never assume all events arrive before the watermark |
| TTL and state retention | How long to retain after window close; risk of losing late updates |
| Retract/update/delete | Amount edits must subtract old contributions and add new ones, or recompute from source |
| Replay after failure | Recover checkpoints and source progress consistently with sink outputs |
| Continuously updated sink | Upsert by window key, changelog, or versioned snapshots; avoid appending duplicate totals |

### When an Old Record Is Modified

Suppose payment `p-01` previously had amount 120000 and is later adjusted to 100000. If the system receives only the “new value” and adds 100000 to `sum`, the total breaks. With state knowing the prior contribution, an adjustment can be:

\[
S_{\text{new}}=S_{\text{old}}-(120000,1)+(100000,1).
\]

Transaction count stays unchanged in this edit. If the event is a **refund/cancellation** of a prior transaction, the right formula and valid state depend on business semantics: you may decrement `sum`, decrement `count`, or reflect refunds in a separate report. For `MIN/MAX`, retracting the record that held the extremum usually requires storing extra candidates or recomputing; you cannot always invert a merge from a minimal summary value alone.

Streaming therefore must distinguish **append-only events** from **changelog/update events** before choosing partial states and algorithms.

## 14. Preventing Double Counting Across Retries, Replays, and Sink Writes

Suppose partition A computes partial `(120000,1)` and sends it successfully before recording its checkpoint. After a failure, the worker resends **the same** partial. If the merger adds both:

```text
(120000,1) + (120000,1) = (240000,2)   ← wrong
```

Associativity lets you merge **disjoint** slices; it does not make addition retry-safe. A resilient design can:

- Tag each partial with `(jobId, partitionId, batchId, version)` to identify identical contributions, writing final state via controlled upserts.
- Coordinate transactions/checkpoints across source progress and sink where supported by the engine.
- Retain processed event/transaction IDs or durable unique keys when input-level deduplication is required.
- For **current-snapshot** summary tables, write `total = recomputedValue` under a stable key rather than `total = total + newlyReadDelta` across unprotected retries.

Distinguish write patterns:

| Write pattern | On retry with identical content | Safety condition |
|---|---|---|
| Append a new partial | May create two identical partials | Deduplicate partial ID / commit protocol |
| `UPDATE total = total + delta` | Double-adds delta on rerun | Strict transaction / idempotency key |
| `UPSERT total = absoluteTotal` | Repeating the same value leaves state unchanged | Versioning, stable key, accurate total, prevent old snapshots overwriting newer ones |
| Changelog with update/retract | Must apply in strict order/version | Track state and idempotency of each update |

Never claim **end-to-end exactly-once** simply because a local stage runs sequentially or a Java Stream traverses elements once. Final guarantees depend on coordinating source, state store, checkpoints, write protocols, and failure handling.

## 15. Verifying Results: Invariants, Reconciliation, and Partition Splits

A strong verification technique runs a **single-pass full-dataset oracle** on small test sets and compares against partial + merge outputs across varied partition splits.

### Invariants to Check

1. **Value conservation:** for each key `k`, `merged[k].sum` equals the sum of valid records belonging to that key.
2. **Count conservation:** `merged[k].count` equals the count of records defined as valid, not raw input row count.
3. **Partition independence:** splitting the same record set into 1, 2, 3, ... different partitions yields the exact same result as the oracle.
4. **Identity element:** merging with `(0,0)` leaves results unchanged. An empty partition must not create spurious groups.
5. **Associativity/commutativity:** varying merge order and tree grouping for exact sums/counts keeps results identical.
6. **No scope mixing:** same `customerId` across different dates, currencies, or windows must not merge together.
7. **Proper finalization:** `average` divides only after merging, when `count > 0`, using the agreed rounding rule.
8. **Error-path conservation:** invalid records are excluded from totals; read/accepted/rejected/filtered counts reconcile across stage boundaries.

Example reconciliation at validation and filtering:

\[
\text{recordsRead}=\text{recordsRejected}+\text{recordsValid}
\]

Then, when `recordsValid` classifies exclusively into one status:

\[
\text{recordsValid}=\text{recordsPaid}+\text{recordsOther}.
\]

In the Section 3 example: `recordsRead = 6`, `recordsRejected = 0`, `recordsPaid = 5`, and `recordsOther = 1`. The sum of `count` across post-merge groups is **5**, not 6. If an upstream deduplication step exists, count duplicate deliveries separately and adjust the boundary equations.

### Minimum Test Case Matrix

| Case | What to verify |
|---|---|
| Empty source or empty partition | Identity state does not alter numbers; no division by zero |
| One customer spanning multiple partitions | Merges properly under the same key |
| Two customers with identical total amount | Distinct keys stay separate |
| Two partials with identical `sum/count` from different slices | Both add together; not dropped by `UNION` |
| Source with `PENDING` events | Excluded from `PAID` `SUM/COUNT` |
| Duplicate `paymentId` across two partitions | Detected by transaction key, not double-counted |
| Updated or deleted record | Does not silently add new value alongside old value |
| Large monetary values and max counts | No precision loss; overflow detected |
| Local averages from partitions with different counts | Accurate weighted average; never average local averages |
| Distinct IDs across partitions | Accurate set union; never add distinct counts |
| Differing timezones or late events | Window/day keys and updated outputs match contract |
| Retry after sink write | Does not double totals or overwrite new data with stale version |
| Varying worker counts and partitioning | Final result matches oracle |

Compare **keys, sums, counts, averages, and error records**; checking only the grand total can miss amounts shifting between two customers. With `BigDecimal`, verify numeric equality (`compareTo`) or normalize scale before using `equals`, since `1.0` and `1.00` are numerically equal yet `BigDecimal.equals` compares scale too.

### Runtime Observability Metrics

Track `records_in`, `records_valid`, `records_filtered`, `distinct_keys_per_partition`, `partials_emitted`, `merge_operations`, `state_size`, `shuffle_bytes`, `aggregation_latency`, `retry_count`, and `output_count`. In streaming, add `watermark_lag`, `late_event_count`, `retractions`, and state retention duration.

## 16. When Is Partial Aggregation Useful, and When Is It Not?

| Scenario | Initial choice | Rationale |
|---|---|---|
| Millions of payments, a few thousand repeating customers | Partial `(sum,count)` then merge | Sharply reduces rows shuffled or written intermediately |
| Small in-RAM file, dozens of rows | Direct aggregation via `groupingBy` | Simpler, avoids multi-step overhead |
| Nearly every record has a unique key | Measure before enabling heavy combiners | Little row reduction; extra map memory overhead |
| Revenue by day and customer in Kafka | Keyed/windowed partial state | Requires watermarks, lateness, replay, and upserts |
| Exact distinct count across shards | Set merge or partition by ID | Summing local distinct counts is wrong |
| Approximate percentiles on large streams | Mergeable sketch with approved error bound | Bounded memory without exact guarantees |
| Top K customers by total revenue | Merge sums per customer first, then top K | Local top-K payments do not determine top-K customers |
| Database already has partial aggregate optimizer | Inspect execution plan and benchmark | Manual split/merge pipelines may be redundant |

When deciding, compare total cost across **parsing, state storage, shuffling, merging, spilling, checkpointing, sink writes, and operations**. Partial aggregation can reduce network traffic while increasing CPU or recovery complexity; optimize only with correctness proof and operational measurements.

## 17. Partial Aggregation Design Workflow

1. **Lock down business output:** grouping entity, scope, units, metrics to publish, and freshness.
2. **Define keys and eligibility:** normalize `customerId`, currency, date/window; validate and select `PAID` records.
3. **Pick information-complete partial state:** `SUM → sum`, `AVG → (sum,count)`, exact distinct → set; never keep only rounded results.
4. **Define identity element and merge:** verify associativity, commutativity where needed, numeric types, and empty-group handling.
5. **Partition valid data:** by file, chunk, partition, or keyed window; state non-overlapping guarantees or deduplication mechanisms.
6. **Decide local aggregation granularity:** key count, RAM budget, spill, network, skew, and multi-level merge depth.
7. **Design state and recovery:** checkpoints, versioning, watermarks, TTL, retractions/updates, partial and sink idempotency.
8. **Finalize and verify:** compute averages/rounding at the right boundary, test against a single-pass oracle across splits, simulate failures/replays, and reconcile per group.

A sound design clearly states **which records each partial represents**, **how merge handles duplicates and time**, **what lives in state**, and **how outputs are verified**.

## 18. Practice Exercises

**Exercise 1 — Hand calculation and AVG check.** Partition A has amounts `[20, 30]` for customer X; partition B has `[100]` for X. Compute `(sum,count)` per partition, merged state, and exact average. Compare against the unweighted average of the two local averages and explain the discrepancy.

**Exercise 2 — Java Collections/Stream API.** Extend `PartialAggregationExample` to sum by `(customerId, businessDate)`. Add a late event near UTC midnight, convert to `Asia/Ho_Chi_Minh` date per contract, and verify that only partials from the same business date merge.

**Exercise 3 — Cross-partition distincts.** Partition A has `{p-01, p-02}`, partition B has `{p-02, p-03}`. Why is summing the two local `COUNT(DISTINCT)` results wrong? Write a `Set<String>` state merging via set union for exact results; estimate memory if IDs grow to 100 million.

**Exercise 4 — Retries and idempotency.** A worker computes a partial by `(partitionId,batchId)` and writes to the sink, timing out after the sink accepted it. Describe ID assignment, versioning, checkpoints, and upserts so retries do not double-add; illustrate the danger of `total = total + delta`.

**Exercise 5 — Comparing batch, streaming, and distributed.** Design transaction count and revenue stats per customer for a 1-hour window with 20-minute late events and a refund after initial publication. Identify required state, watermarks, retraction/update handling, sink keys, and pre/post-replay checks.

**Exercise 6 — Proving mergeability.** For `MIN`, `MAX`, `SUM`, `AVG`, median, and top K, state the partial state, identity element (if any), merge operation, and assumptions needed to match single-pass results. Specifically distinguish **top K individual events** from **top K customers by group total**.

### Remember

**Partial aggregation is correct only when intermediate state retains sufficient information and merging preserves semantics.** `SUM/COUNT` add cleanly, `MIN/MAX` take extrema, while `AVG` must merge `(sum,count)` before dividing. Normalize keys, filter, and deduplicate properly before grouping; enforce consistent time scopes and units; and protect partials from retry double-counting. Under these conditions, partial aggregation cuts intermediate data, enables batch chunking, windowed streaming, and multi-worker merging while keeping results verifiable.
