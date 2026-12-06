# Controlling Group Size and Key Cardinality

## 1. Why Can Grouping Become a Pipeline Bottleneck?

In the **DATA_PROCESSING** module, data from collections, files, queries, or event streams is typically normalized, filtered, transformed, **grouped**, and **aggregated** using Java Collections, the Stream API, or distributed batch/streaming systems. Grouping by customer, product, region, status, or time window turns raw records into meaningful summaries. However, without controlling individual group sizes and total group count, grouping can exhaust RAM, bottleneck a partition, prolong checkpoints, or unbalance resources.

Two questions must be separated:

1. **How large can one group get?** For instance, one customer generates millions of transactions, or an `"UNKNOWN"` key absorbs most events.
2. **How many distinct group keys exist?** For instance, grouping by `eventId` creates nearly one group per event.

Both cause trouble, yet **their root causes and remedies differ**. Oversized groups create *hot keys* or *data skew*, whereas too many groups create *high cardinality*, swelling state tables, maps, indexes, and output volumes.

### 1.1. Running Example

Suppose a pipeline reads nine valid payments, each with a unique `eventId` in USD:

| Record | customerId | amount (USD) | Notes |
| --- | --- | ---: | --- |
| e-1 | A | 10.00 | Customer A |
| e-2 | A | 20.00 | Customer A |
| e-3 | A | 5.00 | Customer A |
| e-4 | A | 15.00 | Customer A |
| e-5 | A | 3.00 | Customer A |
| e-6 | A | 2.00 | Customer A |
| e-7 | B | 7.00 | Customer B |
| e-8 | B | 8.00 | Customer B |
| e-9 | C | 30.00 | Customer C |

Grouping by `(customerId, currency)` yields:

| Key | Group size | Total amount |
| --- | ---: | ---: |
| (A, USD) | 6 | 55.00 |
| (B, USD) | 2 | 15.00 |
| (C, USD) | 1 | 30.00 |
| **Overall** | **9** | **100.00** |

We have **N = 9 records**, **K = 3 keys**; max group size is **6**, and group A accounts for **6/9 ≈ 66.7%**. Looking solely at key count, K=3 looks tiny. Yet if one worker handles all of group A, load imbalance ensues. Conversely, if every event has a unique `customerId`, K≈N; no single group is huge, yet nearly N states must be retained.

This lesson explains how to **measure, bound, redistribute, and verify** groups across batch, streaming, and distributed processing.

### 1.2. Learning Objectives

After this lesson, learners will be able to:

- Distinguish record count `N`, key count `K`, group size `n(k)`, skew, hot keys, and high cardinality.
- Choose among `groupingBy`, `toMap`, `reducing`, `counting`, or custom accumulators based on data needs.
- Understand why `Map<Key, List<Row>>` risks growing with N, whereas incremental aggregation stores state proportional to K.
- Apply key caps, group size caps, pagination, spill/shuffle, pre-aggregation, top-K, or approximate algorithms per contract.
- Recognize the effects of partition skew, time windows, TTL, late events, checkpoints, backpressure, and retries.
- Build metrics and tests proving that resource safeguards do not silently alter business aggregations.

## 2. Core Definitions and Metrics

Given a set of valid records after contract-compliant parsing, normalization, and deduplication. Let `key(record)` denote a record's grouping key.

- **N**: total records entering the grouping stage within a defined scope.
- **K**: number of distinct grouping key values in that scope.
- **n(k)**: number of records belonging to key `k`.
- **maxGroupSize**: `max(n(k))`, largest group size.
- **meanGroupSize**: `N/K` when K>0, average records per group.
- **hot-key fraction**: `maxGroupSize/N` when N>0, traffic share of the largest group.
- **cardinality ratio**: `K/N` when N>0, ratio of distinct keys to records.

When every record maps to **exactly one group**, the fundamental invariant is:

\[
\sum_{k \in Keys} n(k)=N.
\]

For the example: `6+2+1=9`, `N/K=3`, `K/N=1/3`. When there are zero records or zero keys, **never divide by 0**; define the metric as `0`, `null`, or “N/A” per reporting contract.

| Phenomenon | Symptoms | Primary risk |
| --- | --- | --- |
| **Very large group** | High `maxGroupSize`, top key dominates N | One partition/worker processes far more data than peers |
| **Very high key count** | K approaches N, many singleton groups | Large maps/state/metadata and huge output volume |
| **Heavy payload group** | One key holds huge lists, strings, or payloads | RAM and serialization spike even if `n(k)` is modest |
| **Cross-partition skew** | A few workers show high lag, CPU, or state | Job completion stalls waiting on the slowest worker |
| **Growing cardinality over time** | `activeKeys` climbs monotonically | State store, checkpoint, and recovery times balloon |
| **Oversized group from dirty data** | Many records funnel into `UNKNOWN` | Corrupts reports and creates an artificial hot key |

**Group size has multiple dimensions.** `n(k)` is record count; **group bytes** also depend on individual record size, while **compute cost** depends on the aggregation type. A group of one million numbers can be summed into a single `BigDecimal` accumulator, whereas keeping one million records to sort or find an exact median requires a different strategy.

### 2.1. Scope Must Be Specified for Metrics

For the same `customerId` field, key count K varies with scope:

- Entire historical dataset.
- One batch or file.
- One business day.
- One 5-minute event-time window.
- All currently live state at a point in time.
- One individual partition.

Do not compare `K` from a 5-minute window against `K` from an entire month and conclude cardinality exploded. Dashboards must tag metrics with **time, source, `schemaVersion`, `normalizationPolicyVersion`, and window/partition scope**.

## 3. Why Key Choice Dictates Grouping Cost

Grouping in Java's `Collectors.groupingBy` uses key `equals/hashCode` by default when storing into maps. In distributed systems, keys are also commonly hashed to partition and route state.

### 3.1. Low, High, and Unbounded Key Cardinality

| Grouping key | Typical cardinality | Key considerations |
| --- | --- | --- |
| `currency` | Relatively low | Fits currency reporting yet easily forms a few hot keys |
| `countryCode` | Relatively low | Malformed or null keys can pile into one group |
| `customerId` | Potentially very high | State grows with unique customers |
| `(customerId, currency)` | Higher than `customerId` | Avoids mixing currencies while adding more groups |
| `(customerId, windowStart)` | Grows with live windows | Depends on TTL, lateness, and window count |
| Unique `eventId` | Nearly equal to N | Grouping barely reduces row count |
| Unbounded `payload` or free text | Very high and large keys | Wastes RAM/hashing/serialization; risks resource abuse |

Cardinality **does not by itself make a key right or wrong**. Grouping by `eventId` can be right when checking duplicates, yet terrible when reporting regional revenue. Choose keys from business meaning first, then assess cost and suitable technology.

### 3.2. Normalize Keys Before Grouping

If `customerId` arrives as Unicode NFC from source A and NFD from source B, Java treats two visually identical strings as different keys. Likewise, `"usd"` and `"USD"` split into separate groups.

Apply field-level rules:

1. Parse schema, encoding, and types accurately.
2. Normalize IDs, timestamps, and currencies **strictly per contract**.
3. Enforce null, length, and domain constraints.
4. Detect collisions if two distinct raw keys normalize to the same canonical key.
5. Only then construct `GroupKey` for grouping, deduplication, or partitioning.

Do not blindly strip accents or lowercase every ID: changing canonicalization rules can merge two previously distinct valid entities.

### 3.3. Do Not Abuse an `UNKNOWN` Group

Some pipelines replace every `customerId == null` with `"UNKNOWN"`. If a source outage leaves 40% of records missing IDs, all of them pile into one bucket—both **corrupting report semantics** and creating a hot key. Route bad records to an error/quarantine branch or a clearly defined separate group; to track missing-ID rates, emit a dedicated metric rather than pretending `"UNKNOWN"` is a real customer.

## 4. `groupingBy` Can Retain Every Record

Common pattern:

~~~java
Map<GroupKey, List<Payment>> byGroup = payments.stream()
    .collect(Collectors.groupingBy(
        p -> new GroupKey(p.customerId(), p.currency())
    ));
~~~

This snippet assumes `payments`, `GroupKey`, and `Payment` are defined. `groupingBy(classifier)` defaults to `toList()` as its downstream collector: every group retains a **list of records**.

That helps when you genuinely must traverse all group members, yet if you only need `COUNT`, `SUM`, `MIN`, or `MAX`, keeping lists wastes memory.

| Approach | Minimum state | Typical auxiliary memory |
| --- | --- | --- |
| Default `groupingBy(key)` | `Map<Key, List<Row>>` | O(K + N) element references, excluding source objects |
| `groupingBy(key, counting())` | Counter per key | O(K) |
| `groupingBy(key, reducing(...))` | One accumulated value per key | O(K) |
| `toMap(key, summary, merge)` | One `Summary` per key | O(K) |
| Full `sorted()` before grouping | Elements must be sorted | Often buffers/holds more data |
| Push grouping to database | State lives in DB | Offloads to DB; still needs indexes, sort/hash, and limits |
| Windowed aggregation | State per live key-window | O(K_active_windows), depends on windows and TTL |

Big-O notation O(K) describes state entry counts, **not guaranteeing small absolute memory**. If K is 10 million, a 10-million-key map can still blow RAM even if each group holds only one counter. In Java, maps incur hash-table, object-header, String key, and collector overhead—never estimate footprint solely by `long` byte width.

### 4.1. Use Downstream Collectors When Only Statistics Are Needed

~~~java
import java.util.Map;
import java.util.stream.Collectors;

// Count elements by an already-normalized key.
Map<String, Long> counts = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.counting()
    ));
~~~

`Collectors.counting()` keeps only the count rather than per-group record lists; however, `payments` itself already occupies RAM if held in a large `List`. To process huge datasets without loading everything into RAM, combine **cursor/iterator/streaming inputs** with bounded output sinks.

When only one aggregate per group is needed, prefer downstream `reducing`, `maxBy`, or `toMap` with a merge function instead of collecting into a `List` first.

## 5. Java 17 Example: Aggregating SUM and COUNT with O(K) State

Task: compute **payment count** and **total amount by customer/currency** on the nine records from Section 1. Data is already validated and deduplicated by `eventId`.

Choose `BigDecimal` over `double` for money; never sum differing currencies directly.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class CompactGroupingExample {

    record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant eventTime
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary combine(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                total.add(other.total())
            );
        }
    }

    static GroupKey groupKey(Payment payment) {
        Objects.requireNonNull(payment, "payment");
        String customer = Objects.requireNonNull(
            payment.customerId(), "customerId");
        String currency = Objects.requireNonNull(
            payment.currency(), "currency");
        if (customer.isBlank() || currency.isBlank()) {
            throw new IllegalArgumentException("Blank grouping key");
        }
        return new GroupKey(customer, currency);
    }

    static Map<GroupKey, Summary> aggregate(List<Payment> rows) {
        return rows.stream()
            .collect(Collectors.toMap(
                CompactGroupingExample::groupKey,
                p -> new Summary(1L, p.amount()),
                Summary::combine
            ));
    }

    public static void main(String[] args) {
        Instant time = Instant.parse("2026-11-29T00:00:00Z");
        List<Payment> rows = List.of(
            new Payment("e-1", "A", new BigDecimal("10.00"), "USD", time),
            new Payment("e-2", "A", new BigDecimal("20.00"), "USD", time),
            new Payment("e-3", "A", new BigDecimal("5.00"),  "USD", time),
            new Payment("e-4", "A", new BigDecimal("15.00"), "USD", time),
            new Payment("e-5", "A", new BigDecimal("3.00"),  "USD", time),
            new Payment("e-6", "A", new BigDecimal("2.00"),  "USD", time),
            new Payment("e-7", "B", new BigDecimal("7.00"),  "USD", time),
            new Payment("e-8", "B", new BigDecimal("8.00"),  "USD", time),
            new Payment("e-9", "C", new BigDecimal("30.00"), "USD", time)
        );

        Map<GroupKey, Summary> totals = aggregate(rows);
        System.out.println(totals.size()); // 3
        System.out.println(totals.get(new GroupKey("A", "USD")));
        // Summary[count=6, total=55.00]
        System.out.println(totals.get(new GroupKey("B", "USD")));
        // Summary[count=2, total=15.00]
        System.out.println(totals.get(new GroupKey("C", "USD")));
        // Summary[count=1, total=30.00]

        long inputCount = rows.size();
        long groupedCount = totals.values().stream()
            .mapToLong(Summary::count).sum();
        BigDecimal grandTotal = totals.values().stream()
            .map(Summary::total)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println(inputCount == groupedCount); // true
        System.out.println(grandTotal); // 100.00
    }
}
~~~

### 5.1. Explaining the Code

- `GroupKey` is a `record` holding both customer and currency; `equals/hashCode` compare both components, preventing USD and EUR from summing together.
- `Collectors.toMap` creates **one `Summary` per key**. On repeated keys, `Summary::combine` adds `count` and `total`.
- `Math.addExact` detects `long` overflow on counts; `BigDecimal` preserves exact decimal addition by value.
- Retaining one summary per key avoids storing `List<Payment>` inside every group.
- `totals` is a map with no guaranteed display order; if sorting by revenue or customer name is required, add an explicit sort step.
- `aggregate` assumes non-null amounts and pre-validated inputs; production code enforces range and schema checks at ingestion.

**Key limitation:** this aggregation still uses memory proportional to K. With one million customer keys, `totals` holds one million `Summary` objects. To stay within tight RAM budgets, add caps/disk-spill or external state stores rather than merely swapping `groupingBy` for `toMap`.

### 5.2. Why Not Compute Averages by “Averaging Averages”?

Suppose one partition has group A with 2 payments averaging 10, while another partition has 8 payments averaging 20. The overall average is not `(10+20)/2 = 15`, but:

\[
\overline{x}=\frac{2 \times 10 + 8 \times 20}{2+8}=18.
\]

Therefore, in distributed aggregation, carry **`count` and `sum`** and divide only at the final step. When dividing `BigDecimal`, supply scale and `RoundingMode` per contract; non-terminating divisions throw `ArithmeticException` if rounding is omitted.

## 6. Distinguishing Hard Safeguards, Alerts, and Semantic Changes

There are two very different classes of remedies:

1. **Resource protection:** alerting, halting batches, pausing inputs, spilling to disk, or scaling/splitting work to **preserve exactness**.
2. **Changing what is computed:** sampling, keeping only top-K, capping accepted records, collapsing groups into `"OTHER"`, or approximating. These **alter the business question**, requiring approval and explicit result labeling.

For example, “maximum 1,000 customers” is a system cap, yet **dropping the 1,001st customer** does not produce a valid revenue report—it drops money from the report. To protect RAM while staying exact, move aggregation into a database, disk-backed state, or partitioned execution.

| Scenario | Appropriate response | Preserves exact result? |
| --- | --- | --- |
| K nears RAM limit, yet all customers are needed | Pause/throttle, split batches, external aggregation, or state store | Potentially, if designed completely |
| One massive group overloads one worker | Two-stage local partial + global merge or controlled salting | Yes for associative aggregations |
| Dashboard needs only top 20 revenue groups | Aggregate fully then pick top 20, or exact algorithm on suitable infra | Yes if fully aggregated before selecting |
| Dashboard tolerates estimated unique customers | HyperLogLog or sketch with documented error bound | No; result is an estimate |
| Buggy data risks key explosion | Quarantine/circuit breaker per policy, alert producer | Do not publish complete report from blocked data |
| Take only first 100 records per group | Report must clearly label as sample/limit, not group total | Does not preserve completeness |

**Principle:** never mark a batch `COMPLETED` or emit a “full total” report after dropping groups due to resource limits.

## 7. Java Example: Safe Caps That Halt Before Emitting Wrong Results

A simple way to illustrate **budget protection** is failing fast when key count or per-group record count exceeds thresholds. The method below reads an `Iterable` sequentially; if either limit is exceeded, it throws an exception and **never returns a partial map**.

The thresholds here are **assumed operational guardrails** for illustration, not Java defaults.

~~~java
import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

public class BoundedGroupingExample {

    record Payment(String customerId, String currency,
                   BigDecimal amount) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal total) {
        Summary plus(BigDecimal amount) {
            return new Summary(
                Math.addExact(count, 1L),
                total.add(amount)
            );
        }
    }

    static Map<GroupKey, Summary> aggregateWithLimits(
            Iterable<Payment> source,
            int maxKeys,
            long maxRowsPerGroup) {
        if (maxKeys < 1 || maxRowsPerGroup < 1) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        Map<GroupKey, Summary> state = new HashMap<>();
        for (Payment payment : source) {
            GroupKey key = new GroupKey(
                payment.customerId(), payment.currency());
            Summary before = state.get(key);

            if (before == null && state.size() >= maxKeys) {
                throw new IllegalStateException(
                    "KEY_LIMIT_EXCEEDED: " + maxKeys
                );
            }
            if (before != null && before.count() >= maxRowsPerGroup) {
                throw new IllegalStateException(
                    "GROUP_LIMIT_EXCEEDED: " + key
                );
            }

            Summary next = before == null
                ? new Summary(1L, payment.amount())
                : before.plus(payment.amount());
            state.put(key, next);
        }
        return Map.copyOf(state);
    }
}
~~~

Example:

- On the 9 payments from Section 1, `maxKeys = 3` and `maxRowsPerGroup = 6` succeed.
- With `maxKeys = 2`, the first record for customer C trips the key limit.
- With `maxRowsPerGroup = 5`, the sixth record for customer A trips the group-size limit.

In production, handle budget-exceeded errors through a clear runbook: suppress batch publication, emit metrics, preserve source offsets for rerun, throttle input, raise budgets, or switch to a scalable storage/aggregation backend. **Never classify a valid record as business-invalid solely because the machine ran short on RAM.**

The example assumes `Payment` fields were checked for null, currency, and amount upstream. An `Iterable` can stream records incrementally from disk/network, yet the state map still grows with key count up to the cap. `Map.copyOf` protects the returned map from accidental mutation; it is not a durable sink.

### 7.1. Stronger Protection via Byte Budgets

`maxKeys` and `maxRowsPerGroup` are logical bounds, **not exact byte bounds**. Two keys with different string lengths and two summaries of different types consume different amounts of RAM.

If the system truly must guard against OOM, also consider:

- Bounding key lengths and payload sizes at ingress.
- Bounding buffer item counts, concurrent open windows, and in-flight requests.
- Monitoring **heap**, GC, memory pools, RSS, and state store size rather than guessing from key counts alone.
- Using streaming/chunking/spilling or disk-backed state stores.
- Leaving headroom for the JVM runtime, deserialization, batch outputs, and sibling threads; never set caps right at physical machine limits.

## 8. Reducing Memory Without Sacrificing Accuracy

### 8.1. Incremental Aggregation Instead of Group Lists

When only `count`, `sum`, `min`, and `max` are needed, update summaries as records stream in:

~~~text
for each record:
    validate and compute group key
    state[key].count += 1
    state[key].sum += amount
when input finishes:
    emit summary for each key
~~~

This is the core strategy in the Java example. It eliminates `List<Row>` per group, though key budgets still apply when K is large. For `AVG`, keep `sum + count`. For `MIN/MAX`, keep the candidate and tie-breaker on ties.

### 8.2. Chunked Reading and Multi-Stage Aggregation

A batch job can read 100,000 rows at a time, build **partial aggregates** per key, flush partials to intermediate disk/sink storage, and continue. Afterward, merge partials sharing the same key. This avoids holding all raw source records at once, though **each chunk's partial map can still be huge** if every record introduces a fresh key.

To preserve exactness at very high cardinality:

- Hash-partition data by key into bounded buckets.
- Aggregate each partition, persisting intermediate results to disk or an indexed database.
- Merge entries sharing the same key with the proper operator.
- Maintain manifests/checkpoints per completed partition so retries never emit duplicate partials.
- Reconcile total counts and sums at every stage.

**Crucial requirement:** the aggregation must have a valid partial combine. `sum`, `count`, `min`, and `max` qualify. Exact medians or fully sorted per-group lists generally require different algorithms or storage costs—never just take the “median of medians”.

### 8.3. SQL `GROUP BY` or Out-of-Core Storage

A database can execute:

~~~sql
SELECT customer_id, currency,
       COUNT(*) AS payment_count,
       SUM(amount) AS total_amount
FROM payments
WHERE event_time >= :from_time
  AND event_time < :to_time
GROUP BY customer_id, currency;
~~~

Pushing aggregation to the database avoids pulling all rows into Java. Still, the database consumes memory/temp disk, faces skew, and needs resource quotas; it **relocates the work** rather than eliminating its cost.

At very large scales, use external sorts, spillable hash aggregations, distributed shuffles, disk-backed maps/state, or partitioned partial tables. Choose based on workload, correctness, and infrastructure rather than API ergonomics alone.

### 8.4. Adjusting Grouping Granularity

If users only require country-level reports, grouping by `countryCode` instead of `customerId` cuts K dramatically. However, that **changes result granularity**, not just performance.

A “revenue by country” report can roll up from “revenue by customer” if currency and metadata are preserved. Never collapse distinct customers into `"OTHER"` and still present the output as per-customer revenue.

## 9. Hot Keys and Data Skew in Distributed Processing

When partitioning by `hash(groupKey)`, every record for a key routes to the same partition/operator. One key receiving 60% of records can overload a single worker while peers sit idle.

### 9.1. Detecting Skew

Beyond total key count K, monitor:

- `maxGroupSize`, and `p50/p95/p99` group sizes if measurable.
- Top keys by record count or bytes, with access controls on sensitive identifiers.
- Records and bytes per partition; max/min or max/mean ratios.
- Per-worker CPU, GC, memory, latency, `consumer lag`, and queue depth.
- Duration of the slowest partition vs. total job duration.
- Spikes in records with null, empty, or `UNKNOWN` keys.

The 66.7% share for group A in our tiny example merely describes the sample distribution, not a default alert threshold. Production thresholds must reflect workload, budgets, and baselines.

### 9.2. Two-Stage Aggregation

For mergeable partials like `SUM/COUNT`, load can be split:

~~~mermaid
flowchart LR
    A["Input record"] --> B["Choose groupKey"]
    B --> C["Deterministic salt / subkey split"]
    C --> D["Local aggregate by (key, salt)"]
    D --> E["Partial: sum + count"]
    E --> F["Merge partials by original key"]
    F --> G["Exact summary"]
~~~

Rather than sending every record for group A to one operator, split A into `(A,0)`, `(A,1)`, ... `(A,p-1)` using a deterministic salt; each sub-group computes a partial, then partials merge back to A.

Example salt selection:

~~~java
int salt = Math.floorMod(eventId.hashCode(), 8);
~~~

Using a stable `eventId` ensures a replayed event routes to the same subkey. Still, **salting does not deduplicate**, and splitting by salt adds shuffle overhead, extra intermediate keys, and hash-distribution sensitivity.

Verify:

- **Associativity:** does merging partials equal global aggregation?
- **Commutativity:** if merge order varies, is the output order-insensitive?
- **Arithmetic correctness:** `BigDecimal` does not dictate rounding; partial vs. final rounding can differ.
- **Pre-aggregation deduplication:** duplicate `eventId`s across partials double-add sums unless guarded.
- **Window/key alignment:** salt must align consistently with windows, policy versions, and state.
- **Output commits:** merge only committed partials; retries must not emit duplicate partials into totals.

Medians, exact distinct counts, or complex top-K require specialized state/merge algorithms. Never apply `sum/count` salting blindly to every aggregate.

### 9.3. Distributing by Key Without Inflating Cardinality Excessively

Salting turns one hot key into P subkeys, multiplying **intermediate** keys. Applying salts indiscriminately across millions of keys balloons intermediate keys and shuffle traffic without solving skew.

Typically, consider salting only for identified hot keys (via sampling/metrics), leaving normal keys on single partitions. Even then, hot-key lists and repartitioning need stable policies, measured gains, and regression testing.

## 10. Streaming: Active Keys, Windows, and Growing State Over Time

In **streaming**, the dataset has no natural end. Keeping an unbounded `Map<customerId, Sum>` forever causes key count and memory/state store usage to grow without limit.

The cost unit in streaming is typically:

\[
K_{\mathrm{active}} =
\left|\{(key,\ window)\ \text{currently holding state}\}\right|.
\]

This is not necessarily equal to daily distinct customers: one customer can hold active state in multiple concurrent windows.

### 10.1. Grouping by Event-Time Windows

For 5-minute USD totals per customer using **event time**:

~~~text
groupKey = (customerId, currency, windowStart)
window = [10:00, 10:05)
~~~

A record with `eventTime=10:04:59` belongs to the earlier window even if it reaches the worker at `10:07`. Streaming frameworks require **watermarks**, late-data policies, and window triggers; Java `Stream.groupingBy` does not provide these out of the box.

Clarify:

1. Tumbling, hopping, sliding, or session windows; whether one record feeds one or multiple windows.
2. When and under what condition a window is considered complete.
3. `allowedLateness` rules, post-close arrivals, and correction/retraction paths.
4. Whether state TTL tracks event time or processing time, and whether it aligns with watermarks.
5. Whether provisional outputs emit and update on late data, or emit once at the end.

In **sliding/hopping windows**, one record can belong to multiple windows. Then `sum(groupCounts)=N` **no longer holds** if N counts each source record once; reconcile against **window assignments** instead.

### 10.2. TTL Protects State Yet Can Compromise Correctness

Setting a 1-hour TTL on group state does not automatically preserve accuracy. If an event arrives 2 hours late for an evicted window, the system can:

- Quarantine the overly late event.
- Update the report via a correction path if the sink supports it.
- Reload durable state and recompute.
- Drop it with metrics if allowed by contract.

**Never silently treat that event as a brand-new group** and publish it as the complete total for the old window.

A key evicted after TTL that reappears later might be the same customer in a new cycle or a replayed delivery. If the pipeline must deduplicate longer than the group TTL, maintain a separate deduplication/identity store.

### 10.3. Checkpoint Management and Recovery

State stores and checkpoints grow huge when active key-window counts are high. Scaling out or migrating partitions slows state transfer and recovery. Measure:

- Active keys and active windows, state bytes, eviction counts.
- Checkpoint size, frequency, duration, and restore duration.
- Input lag, watermark lag, processing latency, and backpressure.
- New-key creation rate/sec, empty/closed groups, completed groups.
- Late events and emitted corrections.

Whenever key normalization or partition counts change, evaluate old-state lookup, state migration/repartitioning, and post-recovery correctness.

### 10.4. High Cardinality from Session Windows

With session windows, each key can spawn multiple separate active sessions. When late data bridges two sessions into one, the framework must **merge states and revise earlier outputs**. Both `(key, session)` cardinality and emission timing shift dynamically; never assume one customer has only one active state.

## 11. Top-K, Approximation, and Output-Reduction Techniques

When the business does not need every single group, cost-saving strategies exist—provided **accuracy bounds are disclosed**.

### 11.1. Exact Top-K After Aggregation

For “top 20 customers by revenue”, a verifiable approach is:

1. Compute exact sums for every `customerId` and currency in scope.
2. Pick the 20 summaries with highest totals, using a deterministic key tie-breaker.
3. Emit only the 20 groups plus metadata on total pre-cut groups.

**Taking top-K after building the full map reduces output rows, not the memory needed to build that map.** Computing exact top-K in tight memory over an arbitrary stream generally requires out-of-core state, multi-pass algorithms, external aggregation, or stronger data assumptions. A tiny heap holding K items **cannot** compute accurate per-customer revenue when a customer's payments arrive scattered and unaggregated.

### 11.2. Approximate Cardinality

When you only need to **estimate** unique customers for load monitoring, consider:

- **HyperLogLog:** estimates distinct values with relatively tiny memory and statistical error. Cannot enumerate the key set.
- **Count-Min Sketch:** estimates key frequencies under an appropriate update model, generally never undercounting for non-negative counters; requires tuning error parameters and collisions.
- **Heavy-hitter / Space-Saving:** finds candidate frequent keys in bounded memory, requiring documented error bounds and verification when results drive business actions.

These structures are **not built into Java Collections**; use tested libraries or implementations with hash versioning and merge policies. Never use estimates to settle payments, close accounting books, or reject transactions when exactness is required.

### 11.3. Sampling and `OTHER` Buckets

- **Sampling** helps estimate distributions or spot hot keys before full runs, provided the method and sampling rate are clear and rare groups are not silently ignored.
- An **`OTHER` bucket** works well for dashboards explicitly showing top-10 plus the remainder, yet `OTHER` is a post-classification **aggregate bucket**, not a substitute customer key.
- **Capping records/groups** fits sampling or capped-quota policies. If used on total revenue, mark the report **incomplete** or withhold figures.

## 12. Common Mistakes and Consequences

### 12.1. Using Default `groupingBy` Just to Compute a Sum

Buffering `List<Payment>` per customer before reducing can cost O(N) RAM. Use downstream `reducing` or `toMap` storing `Summary` whenever only counts/sums are needed.

### 12.2. Assuming a Small Key Count Is Always Safe

K=3 yet one group holds millions of elements or massive byte payloads; a hot key can still overwhelm one worker. Track **both K and the distribution of `n(k)`**.

### 12.3. Assuming Small Groups Mean Low Memory

If every `eventId` is a key, each group holds one item, yet K≈N inflates maps and state stores massively.

### 12.4. Setting Thresholds and Silently Dropping Overflowing Records

Outputs are incomplete while still marked complete. Halt, throttle, log errors, or explicitly publish bounded/sampled disclaimers.

### 12.5. Dumping All Missing Keys into `UNKNOWN`

Swells `UNKNOWN` into a hot key and hides parse/schema bugs. Separate bad-data metrics and dedicated inspection branches.

### 12.6. Mixing Currencies or Time Scopes

Group counts look clean yet monetary totals are nonsense; include currency, business date/timezone, or window in keys.

### 12.7. Salting Without Merging Back to the Original Key

Outputs split into bogus sub-groups and per-customer metrics break. For non-trivially-mergeable operations, salting can also corrupt medians or distinct counts.

### 12.8. Evicting State Too Early or Never Bounding State

Too early drops late events; forever balloons state without limit. Align TTL, watermarks, and corrections with the contract.

### 12.9. Treating `parallelStream` as a Universal Fix

`parallelStream` adds thread overhead, contention, and memory; it does not solve high cardinality or hot keys. Accumulator/merge functions must be side-effect-free and associative.

## 13. Test Matrix for Group Limits and Cardinality

| Test case | Condition | Expected result |
| --- | --- | --- |
| T01 | Empty input | K=0; no division by zero, no bogus summary |
| T02 | Single record | N=1, K=1, maxGroupSize=1 |
| T03 | Nine sample records | N=9, K=3, n(A)=6, n(B)=2, n(C)=1 |
| T04 | Sample sums | A=55.00, B=15.00, C=30.00, overall=100.00 USD |
| T05 | `maxKeys=2` on sample | Detects C exceeding budget; withholds complete total |
| T06 | `maxRowsPerGroup=5` | Detects A's sixth record exceeding group budget |
| T07 | `maxKeys=3`, `maxRowsPerGroup=6` | Completes sample with accurate count/sum |
| T08 | Large N, small K, one hot key | Reports skew and has load-mitigation plan |
| T09 | Large N, K≈N | Detects high cardinality and bounds state/memory |
| T10 | Customer ID in Unicode NFC vs. NFD | Groups per verified canonical rule; no false split/merge |
| T11 | Null/blank `customerId` | Does not create arbitrary `"UNKNOWN"` key; routes to errors |
| T12 | Mixed USD and EUR | Does not sum two currencies into one total |
| T13 | Same `eventId` replayed by broker | Dedup/idempotency prevents doubling count and sum |
| T14 | `long` count near overflow | Detected/bounded instead of wrapping negative |
| T15 | Two partial sums/counts merged in varied order | Matches global sum when contract holds |
| T16 | Salted hot key | Two-stage merge returns exact unsalted result |
| T17 | Top-20 after aggregation | Reduces output only; do not mistake for cheaper summary creation |
| T18 | Late event for closed window | Correction/side output per policy, never silently dropped |
| T19 | Merging session windows | State and outputs update accurately across time span |
| T20 | Restart after sink write before checkpoint | Does not double-add count/sum on replay |
| T21 | Key with huge string | Enforces input size caps and measures bytes, not just key count |
| T22 | `normalizationPolicyVersion` changes between runs | Migration/repartition plan and cardinality reconciliation |
| T23 | One partition holds 60% of data | Lag/CPU monitored and skew alert fired |
| T24 | State cap causes missing results | Job marked failed/incomplete, never published as full report |

### 13.1. Reconciliation Invariants

When post-validation/dedup records each belong to **exactly one group**:

\[
N_{\mathrm{validAfterDedup}}=\sum_{k} count(k).
\]

When computing a single currency and all records have valid amounts:

\[
\sum_{r \in R} amount(r)
=\sum_{k}\operatorname{sumAmount}(k).
\]

If an input batch has invalid or duplicate records filtered prior to grouping, account for them explicitly:

\[
N_{\mathrm{read}}
= N_{\mathrm{invalid}} + N_{\mathrm{duplicate}} + N_{\mathrm{validAfterDedup}}
\]

**only when** these categories are defined as mutually exclusive branches counted over the exact same scope. In streaming with retries, distinguish **processing attempts** from **logical records**; never substitute `processingAttempts` for `N_{\mathrm{read}}` of an immutable source set.

In hopping windows, one record can map to multiple windows. Then summing `count(key, window)` can exceed raw record count; reconcile against **window assignments** instead of unique records.

### 13.2. Operational Observability Metrics

Include at minimum:

- `input_records`, `validated_records`, `deduplicated_records`, `aggregated_records`.
- `distinct_group_keys`, `active_group_keys`, `new_keys_per_minute`.
- `max_group_size`, `group_size_p50/p95/p99`, `hot_key_fraction`.
- `max_group_bytes`, `state_store_bytes`, `heap_used_bytes`, `gc_pause`.
- `keys_over_limit`, `groups_over_limit`, `oversize_records`.
- `per_partition_records`, `per_partition_lag`, `slowest_partition_duration`.
- `checkpoint_duration`, `restore_duration`, `state_evictions`, `late_events`.
- `total_amount_by_currency`, `sum_partial_vs_global_difference`.
- `schemaVersion`, `normalizationPolicyVersion`, `aggregationPolicyVersion`.

Never dump lists of millions of group keys into logs. Expose only top keys needed for investigation under access control or proper masking/hashing.

## 14. Practice Exercise: Multi-Source Revenue Reporting Pipeline

A company wants total revenue by **`(customerId, currency, businessDate)`** from historical files and a live payment topic. Files contain 8 million transactions; the topic has frequent event replays. One large customer accounts for 35% of transactions; unique customers grew from 50,000 to 2 million; dashboards need both a full report and top-20 customers.

**Design requirements:**

1. Distinguish **N, K, `maxGroupSize`, and active key-windows**. Pinpoint sources of hot-key and high-cardinality risk.
2. Design key, currency, and `businessDate` normalization, duplicate `eventId` handling, and event-time assignment.
3. Contrast default `groupingBy` against `Collectors.toMap(..., Summary::combine)`; estimate memory growth trends.
4. Propose a batch strategy using partial aggregation, hash partitioning, or pushing `GROUP BY` to a database without dropping rare customers.
5. Propose two-stage salted aggregation specifically for the hot key; state conditions for partial sums/counts to merge accurately.
6. Design state/window/TTL and late-event corrections for the event stream; explain why a 1-hour TTL fails if multi-day replays are permitted.
7. Separate the **full report** pipeline from the **top-20 dashboard** pipeline; mark where exactness is mandatory vs. where estimation is permitted.
8. Build a test matrix covering null keys, Unicode keys, duplicate events, skew, memory caps, checkpoint failures, and policy changes.

**Solution hints:**

- Use normalized `GroupKey(customerId, currency, businessDate)`; keep groups separate when one customer spans multiple currencies or dates.
- Deduplicate by event before adding revenue, or ensure sinks update idempotently by event key without double-counting.
- Maintain `Summary(count, sum)` instead of `List<Payment>`; as K grows into millions, use partitioned aggregation and off-heap state stores.
- Hot keys can be salted by `eventId` hash, aggregated partially, and merged per customer; measure shuffle cost.
- Top-20 reports must draw from complete aggregated results or an exact algorithm—**never just take the first 20 customers seen**.
- Set state retention to match replay horizons and late-event policies; preserve reconciliation metrics and rule versions.

### 14.1. Mini-Exercise with Sample Data

Using the nine transactions in Section 1, write code to:

1. Run `groupingBy(Payment::customerId, counting())` to get `A=6, B=2, C=1`.
2. Run `toMap` with `Summary` to get totals `A=55.00, B=15.00, C=30.00`.
3. Compute `maxGroupSize=6`, `K=3`, and `hotKeyFraction = 6/9`.
4. Invoke the bounded accumulator with `maxKeys=2`, observe the failure preventing completion, and explain why `100.00` must not be published without processing customer C.
5. Shuffle input order and verify additions/counts produce identical outputs when there are no duplicates and uniform rules apply.

## 15. Pre-Operations Checklist for Grouping/Aggregation

- [ ] Clearly defined input scope, group keys, time semantics, and currencies.
- [ ] Measured both **key count K** and **group size distribution `n(k)`**, not only total records.
- [ ] Evaluated key sizes, state bytes, heap, and hot-partition risks.
- [ ] Avoided `groupingBy` retaining `List<Row>` when only count/sum/min/max are needed.
- [ ] Planned state stores, spilling, partitioning, or external aggregation for high cardinality.
- [ ] Evaluated partial aggregation/salting and exact merge invariants for hot keys.
- [ ] Ensured overload caps never silently drop data or emit falsely “complete” reports.
- [ ] Labeled sampling, `OTHER`, top-K, and approximations with error bounds and valid scopes.
- [ ] Separated deduplication/replay handling from grouping to avoid double-adding events.
- [ ] Configured streaming windows, watermarks, allowed lateness, TTL, corrections, and checkpoints.
- [ ] Tested null/Unicode keys, multi-currency, late events, state recovery, and skew.
- [ ] Enforced count/sum reconciliation invariants alongside per-partition metrics and budget alerts.

**Conclusion:** Controlling grouping is not merely “capping rows in a group”. A DATA_PROCESSING pipeline must distinguish **oversized groups** from **too many keys**, choose suitable collectors and state models, detect skew, and explicitly disclose any limits that alter accuracy. With Java Collections and the Stream API, incremental aggregation avoids retaining record lists; in batch, streaming, and distributed processing, add partitioning, partial aggregation, state/window/TTL management, backpressure, checkpoints, and reconciliation so outputs remain both scalable and business-correct.
