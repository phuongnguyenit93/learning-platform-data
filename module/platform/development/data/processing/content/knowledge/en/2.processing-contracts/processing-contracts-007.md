# Choosing Exact vs. Approximate Results Based on Requirements

> **Chapter:** Processing Contracts  
> **Module:** DATA_PROCESSING  
> **Goal:** Decide when a pipeline requires exact results and when approximate results are appropriate; explicitly document error bounds, latency, state, repeatability, and verification across Java Collections, Stream API, batch, streaming, and distributed processing.

A pipeline can compute **exact answers over the data it received** and still drive bad business decisions if the source drops events, data arrives late, units are misunderstood, or outputs publish too late. Conversely, an approximate number with well-defined, tested error bounds can be far more valuable on a near-real-time operational dashboard.

Therefore, choosing “exact vs. approximate” is part of the **processing contract**: which inputs are accepted, which calculation runs, how much error is permitted, when outputs are ready, and what the system does when commitments are breached.

## 1. Distinguishing Three Frequently Confused Meanings

Suppose product page-view events arrive over an hour. You need to display unique customer count and total payment revenue.

An **exact result** matches the defined calculation **over the valid dataset within the contract scope**. For instance, once all valid paid orders for day D are finalized under transaction-ID deduplication rules, revenue is the exact sum of that set.

An **approximate result** estimates the same target quantity using techniques like sampling, sketches, histograms, or quantile summaries to reduce memory, compute, or response time. An estimate must come with an explicit error specification and applicability conditions.

A **provisional result** is subject to change because data for the period has not finished arriving or the allowed lateness window has not closed. A provisional result may be computed with an exact algorithm over all records received so far; that does **not** turn it into the final result for the complete target dataset.

| Property | Specific question to answer | Example |
| --- | --- | --- |
| Algorithmic accuracy | Does it compute the exact defined formula or use an estimator? | Exact distinct count with `Set` vs. HyperLogLog |
| Data completeness | Have all records in the target scope arrived? | Orders from one partition are still syncing |
| Result finality | Can the value change after publication? | Open-window revenue vs. locked accounting period |
| Latency | How long after occurrence is the result available? | T+1 minute dashboard vs. T+1 day report |
| Repeatability | Do identical inputs and configuration reproduce the same output? | Batch using fixed snapshot and versioned formula |

For example, “1,000 customers” computed exactly over 80% of arrived events does not guarantee the true count is 1,000. Data loss, invalid records, or source lag are **data quality and completeness** issues, which must be managed separately from algorithmic approximation error.

## 2. From Business Decision to Computation Requirements

No single algorithm is always best. Ask: **If this number is off, who is impacted and how can it be corrected?**

| Need | Initial choice | Rationale and conditions |
| --- | --- | --- |
| Invoicing, payments, payables, general ledger | **Exact** | Even a single currency unit error has consequences; requires transaction rules, rounding, reconciliation, and auditability |
| Total paid orders for shift closing | **Exact** | Requires deduplication, clear cutoffs, and data locking |
| Hourly unique active users on dashboard | **Controlled approximate** | Exact distinct counting at scale is state-heavy; measure error against exact offline references |
| Top trending viewed products | **Exact or approximate** | Sufficient for trend hints; exact required if used for payouts or binding rankings |
| High-scale p95/p99 latency | **Controlled approximate** | Histograms/sketches/quantile algorithms; define rank vs. value accuracy and tail sensitivity |
| Rare events or very small cohorts | **Prefer exact** | Relative error of estimators grows large and misleads on small counts |
| Safety limits, mandatory breach alerts | **Exact or validated conservative rule** | Never miss critical breaches due to estimator error; test false negatives |
| Large-scale ad-hoc exploration | **Approximate then exact when needed** | Use estimates to explore, then confirm exactly before high-stakes decisions |

**Never assume “streaming = approximate”.** Streaming can maintain exact sums or counts per key/window with proper state and delivery guarantees. Conversely, a batch job can use sampling or sketches to stay within resource budgets.

Before deciding, answer:

1. **What quantity is measured?** Monetary total, record count, distinct keys, average, percentile, or ranking?
2. **How is the result used?** Quick monitoring, internal ops, budget allocation, billing, or high-impact decisions?
3. **What is the cost of error?** Maximum tolerable error (absolute/relative), and is one-sided error worse than the other?
4. **When is the result needed?** Within seconds, minutes, end of hour, or after reconciliation?
5. **What are scale and system constraints?** Key cardinality, events/sec, RAM, join latency, distribution, replay requirements?
6. **Is there ground truth to compare against?** If not, how will you build reference datasets, audit samples, or periodic exact checks?

~~~mermaid
flowchart TD
    A["Define metric and decision supported"] --> B{"Can discrepancies cause unacceptable harm?"}
    B -- "Yes" --> C["Prefer exact, add reconciliation"]
    B -- "No or error tolerance defined" --> D{"Does exact meet time and resource budgets?"}
    D -- "Yes" --> E["Use exact to simplify the contract"]
    D -- "No" --> F["Select suitable approximate technique"]
    F --> G["Define error bounds and verification"]
    C --> H["Specify completeness, latency, and recovery"]
    E --> H
    G --> H
    H --> I["Monitor SLOs and handle threshold breaches"]
~~~

On every branch, **data completeness, duplicate handling, errors, and late updates** must still be specified explicitly.

## 3. Writing the Result Contract Before Choosing a Library

An under-specified metric is harder to test than a hard algorithm. A contract should include:

| Component | Required content | Example |
| --- | --- | --- |
| Name and unit | Metric name, unit, consumer | `unique_active_accounts`, accounts |
| Scope | Event types, statuses, tenants, filters | Accounts with at least one valid event |
| Time | Event time or processing time, timezone, window type | 1-hour tumbling windows in UTC |
| Keys and duplicates | Entity identity and redelivery handling | Normalized `customerId`; one customer counted once |
| Input quality | Rules for missing/null/invalid values | Missing `customerId` routed to error stream |
| Method | Exact `Set`/`HashMap` or named approximate algorithm | HyperLogLog with precision `p = 14` |
| Error specification | Error metric, test method, applicable data volume | Acceptance criteria below |
| Publication | When provisional updates appear, when locked | Updated every minute; closed 5 minutes after hour end |
| Lateness & edits | Allowed lateness, corrections, retractions, deletions | 2-minute allowed lateness, then routed to supplemental flow |
| Recovery | Replayability, checkpoints, idempotent sink | State and read positions restored consistently |
| Monitoring & fallback | Metrics, alerts, action on breach | Alert; run exact batch reconciliation, tag output status |

### Example of a Testable Approximate Contract

**Metric:** Unique active accounts per hour.

- **Source:** Valid events with `customerId`, evaluated by event time in 1-hour UTC windows. Normalize IDs identically across all workers.
- **Purpose:** Traffic monitoring dashboard; never used for billing documents.
- **Method:** HyperLogLog with precision `p = 14`, identical hash function and parameters across all partitions; merge compatible sketches.
- **Publication:** Provisional values refresh every minute. With late events accepted for 2 minutes after window end, target final output is ready within 5 minutes past the hour.
- **Error acceptance:** On a representative validation dataset, at least 95% of windows have **relative error ≤ 2%** when the exact reference is ≥ 1,000 accounts; for windows under 1,000, require **absolute error ≤ 20 accounts**. Test specifically on high-duplicate cohorts, low-traffic windows, and bursty spikes.
- **Breach handling:** If error exceeds bounds or results miss deadlines, attach quality status, alert, and trigger exact reconciliation; never blindly treat estimates as trusted final figures.

This is an **empirical acceptance criterion** across multiple windows, not a claim that every individual result has a 95% statistical probability of falling within 2%. Publishing formal *statistical confidence intervals* requires stating the specific statistical method and assumptions. Moreover, windows with incomplete source data must still be flagged even if the sketch's algorithmic error is low.

## 4. Even When Choosing Exact, You Must Define “Correct”

### 4.1. Exact Over Which Dataset?

For revenue by product, the business rule might be:

\[
R(p, W) = \sum_{\substack{e\in E_W\\e.productId=p\\e\text{ valid, unique}}} e.amount
\]

Where **$E_W$** is the set of events in window $W$ per the contract, with amounts in the right currency unit and transaction rules. The formula does not by itself specify whether refunds appear as negative events, reversing entries, or replacement states. Align on that model before summing.

**Arithmetic exactness** must also be clarified:

- For decimal currency with bounded digits, **`BigDecimal`** preserves decimal arithmetic under defined rules; explicitly choose scale and `RoundingMode` wherever business rules round.
- **`double`** stores binary floating point; many decimal fractions cannot be represented exactly. Parallel addition orders can differ in low-order bits because floating-point addition is not strictly associative.
- Exact summation alone does not prove **all inputs arrived**, does not replace deduplication, and does not create “exactly-once” delivery guarantees.
- Non-associative or order-dependent operations (such as picking the first record) can yield different results when processing order changes; define conflict resolution explicitly.

### 4.2. Java Collections and Stream API for Exact Revenue Totals

The code below uses **Java 17+** on a list of records with an established currency unit. On invalid data or conflicting payloads for the same `eventId`, the program **throws an error** instead of picking arbitrarily. Routing errors to a quarantine queue belongs to the ingestion layer in production applications.

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ExactRevenueDemo {
    record Sale(String eventId, String productId, BigDecimal amount) {}

    static Map<String, BigDecimal> revenueByProduct(List<Sale> input) {
        Map<String, Sale> uniqueByEventId = input.stream()
            .map(sale -> {
                Objects.requireNonNull(sale, "Null sale");
                if (sale.eventId() == null || sale.eventId().isBlank()
                        || sale.productId() == null
                        || sale.productId().isBlank()
                        || sale.amount() == null
                        || sale.amount().signum() <= 0) {
                    throw new IllegalArgumentException(
                        "Invalid sale: " + sale
                    );
                }
                return sale;
            })
            .collect(Collectors.toMap(
                Sale::eventId,
                Function.identity(),
                (oldSale, newSale) -> {
                    if (!oldSale.equals(newSale)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: " + oldSale.eventId()
                        );
                    }
                    return oldSale; // Redelivered event with identical payload
                },
                LinkedHashMap::new
            ));

        return uniqueByEventId.values().stream()
            .collect(Collectors.groupingBy(
                Sale::productId,
                TreeMap::new,
                Collectors.reducing(
                    BigDecimal.ZERO, Sale::amount, BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("E1", "SP1", new BigDecimal("100.00")),
            new Sale("E2", "SP1", new BigDecimal("25.00")),
            new Sale("E3", "SP2", new BigDecimal("80.00")),
            new Sale("E1", "SP1", new BigDecimal("100.00"))
        );

        System.out.println(revenueByProduct(sales));
        // {SP1=125.00, SP2=80.00}
    }
}
~~~

Here:

1. **`map`** validates the input contract and fails fast on invalid transactions rather than silently mutating them.
2. **`toMap`** deduplicates by `eventId`; using **`record.equals`** checks exact Java field equality, including `BigDecimal` scale. If the business treats `100.0` and `100.00` as identical, normalize scale before comparing.
3. **`groupingBy` + `reducing`** sums `BigDecimal` by `productId` into a key-sorted `TreeMap` for deterministic, easily verifiable output.
4. The result is exact **over the supplied dataset** under these rules. If inputs are incomplete or late payments arrive, reconcile under the time contract; this example does not solve that full problem.

**Resource limits:** The deduplication `HashMap` holds one entry per `eventId` in the batch. For unbounded streams, bound deduplication scope with durable state and TTLs; you cannot retain every transaction ID in RAM forever.

## 5. When Approximation Delivers Real Value

Introduce approximation only when exact computation cannot meet **latency, RAM, I/O, storage cost, or distributed merge** constraints. Never adopt approximate algorithms just because they sound sophisticated when exact computation is already cheap.

| Problem | Common exact approach | Common approximate approach | What to verify |
| --- | --- | --- | --- |
| Distinct value count | `HashSet` of seen keys | HyperLogLog | Distinct error; key normalization, hashing, merging |
| p95/p99 quantiles | Store/sort all values or exact data structure | KLL sketch, t-digest, histogram, sampling | **Rank** error vs. **value** error; long-tail distributions |
| Frequencies / top-k | Full frequency `Map` per key | Count-Min Sketch + heavy-hitter candidate tracking | Over-counting bias, hash collisions, missed top-k items |
| Mean over massive data | Exact sum and count | Probabilistic sampling | Sampling bias, variance, stratification |
| Revenue sum per product | Exact `BigDecimal` sum | Usually **not needed** | With moderate group counts, exact is cheaper and safer |

### 5.1. HyperLogLog: Trading Memory for Error Bounds

Counting unique customers with a `Set` consumes heavy memory at high cardinality. HyperLogLog (HLL) maintains a compact array of summary registers derived from hashed values. Cardinality is estimated from those registers; sketches sharing the same configuration can be merged across partitions.

For classic HLL, the relative standard error (RSE) is approximately:

\[
\mathrm{RSE}\ \approx\ \frac{1.04}{\sqrt{m}},\quad m = 2^p
\]

At $p = 14$, there are $m = 16,384$ registers and theoretical RSE is roughly **0.81%** under ideal conditions. This is **not** a hard error cap, nor does it mean every measurement is within 0.81%. Real behavior also depends on hash quality, implementation details, bias corrections, and cardinality.

Standard HLL supports **element insertion and merging**, not exact single-item deletion. If a view must be retracted or data deletion requests apply, plan extra mechanisms: recomputing windows from raw data, using updatable sketch variants, or keeping an exact model for mutable subsets.

### 5.2. Percentiles: Clarify Which Error You Measure

An estimated p99 of 850 ms can be evaluated in at least two ways:

- **Rank error:** What actual rank does the estimated value sit at (e.g., p98.8 vs. p99.2)? Sketch guarantees are commonly expressed in rank error.
- **Value error:** How many milliseconds off is it from the exact percentile? On heavy-tailed distributions, a tiny rank error can produce a large value error.

Thus, writing “p99 within 1% error” without stating whether that means **1% rank, 1% value, or 1 percentile point** is insufficient for acceptance.

### 5.3. Count-Min Sketch: Understanding Bias

Count-Min Sketch estimates key frequencies using hash-indexed counter arrays. Hash collisions can only cause **overestimation** under non-negative updates. If using CMS for top-k queries, the sketch itself does not automatically enumerate all keys; maintain or track a candidate set separately. For decrements/retractions, check algorithm variants and their guarantees.

### 5.4. Sampling: Lightweight but Vulnerable to Bias

Taking the first 1,000 records of a batch does not guarantee representativeness: streams are often ordered by hour, partition, or customer tier. Well-designed probabilistic sampling (such as reservoir sampling over a finite stream) is better because every observation has a known selection probability.

However, sampling struggles with **rare events** and extreme quantiles. Measuring p99 often requires validation across multiple windows and outlier-heavy scenarios. When combining sources of vastly different volumes, taking equal sample sizes from each source without weighting introduces bias.

## 6. Java Example: Estimating p95 via Reservoir Sampling

The **Java 17+** code below keeps at most 256 latency observations in a reservoir and computes the sample's p95 percentile. Building the 10,000-element list is solely to generate test data and compare against exact p95; in real pipelines, feed observations directly into the sampler without storing the full list.

~~~java
import java.util.*;
import java.util.stream.LongStream;

public class ApproximateP95Demo {
    // Reservoir sampling over a sequential stream; uniform selection per record.
    static List<Long> sample(Iterable<Long> values, int capacity, long seed) {
        if (capacity <= 0) throw new IllegalArgumentException("capacity");
        List<Long> reservoir = new ArrayList<>(capacity);
        Random random = new Random(seed);
        int seen = 0;

        for (Long value : values) {
            if (value == null || value < 0) {
                throw new IllegalArgumentException("Invalid latency");
            }
            seen++;
            if (reservoir.size() < capacity) {
                reservoir.add(value);
            } else {
                int position = random.nextInt(seen);
                if (position < capacity) {
                    reservoir.set(position, value);
                }
            }
        }
        return reservoir;
    }

    // Nearest-rank percentile definition for 0 < q <= 1.
    static long nearestRankPercentile(List<Long> values, double q) {
        if (values.isEmpty() || !(q > 0 && q <= 1)) {
            throw new IllegalArgumentException("values / q");
        }
        List<Long> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int index = (int) Math.ceil(q * sorted.size()) - 1;
        return sorted.get(index);
    }

    public static void main(String[] args) {
        // Fixture with mostly low latencies and periodic latency spikes.
        List<Long> all = LongStream.range(0, 10_000)
            .map(i -> 10 + (i % 200) + (i % 97 == 0 ? 600 : 0))
            .boxed()
            .toList();

        long exactP95 = nearestRankPercentile(all, 0.95);
        List<Long> reservoir = sample(all, 256, 42L);
        long estimatedP95 = nearestRankPercentile(reservoir, 0.95);

        System.out.println("exact p95 = " + exactP95 + " ms");
        System.out.println("sample p95 = " + estimatedP95 + " ms");
        System.out.println("absolute error = "
            + Math.abs(exactP95 - estimatedP95) + " ms");
    }
}
~~~

Key points to understand:

- Reservoir sampling retains **$O(k)$ elements** ($k = 256$) and updates incrementally per observation, whereas exact sorting in the example retains all values for comparison.
- Using the same seed and **same event order** yields a reproducible sample. A fixed seed provides no error guarantee; results shift when order or inputs change.
- Sample size 256 is purely illustrative and does **not** automatically meet ±2% or any specific error bound. Validate against actual distributions and scale.
- Counter `int seen` illustrates counts within `int` range; larger streams need a `long` counter and `long`-bounded random generation.
- Windowed reservoirs must define how late events and window closes work. If sampled records must be deleted or retracted, choose a compatible structure or recomputation strategy.
- In distributed systems, naively merging two equal-sized reservoirs from partitions of different event counts biases the global sample. Use size-weighted sampling or a dedicated merge algorithm.

**Crucial experiment:** Test across multiple seeds and datasets (uniform, skewed, outlier-heavy, sparse). Compare against exact nearest-rank. Record the percentage of windows meeting published value/rank error thresholds. If SLAs require very tight p99 accuracy, evaluate dedicated quantile sketches rather than guessing a larger reservoir size.

## 7. How Batch, Streaming, and Distributed Change the Contract

### Batch

In batch, finite datasets can be locked and rerun. Given sufficient RAM, `HashSet` distinct counts or full sorting for exact percentiles are straightforward to verify. When data exceeds memory budgets, use partitioning, external sorting, or approximation. **Large scale does not automatically require approximation**: exact algorithms still run with out-of-core storage and distributed execution, trading cost and time.

A batch contract should pin **input versions, reference data, formulas, cutoff timestamps, and output destinations**. Mixing fresh sources with unpinned reference snapshots can cause reruns to diverge.

### Streaming

Streaming maintains exact per-key sums or counts with small state when updates are incremental. Long-lived exact distinct tracking, however, can accumulate massive key state. Sketches shine for high-cardinality distinct counts, quantiles, or top-k.

For **event-time** windows, specify:

- **Window:** inclusive lower bound, exclusive upper bound, e.g., `[10:00, 10:05)` and `[10:05, 10:10)`.
- **Watermark:** indicator of event-time stream progress guiding window triggers/closing per policy. Watermarks do not prove the source sent every event.
- **Allowed lateness:** grace period for updating windows with late events; clarify whether outputs re-emit values, update/upsert, or issue revisions.
- **State TTL:** retention bound for state; too short breaks deduplication and late fixes, too long bloats resources.

For example, the 10:00–10:05 revenue total was emitted at 10:06; an order from 10:04 arrives at 10:07. `BigDecimal` addition was exact over records received by 10:06, yet the provisional total **missed an order**. The design must decide whether to update the report at 10:07 or route to separate reconciliation. Approximate sketches face this exact same completeness issue.

### Distributed

For exact sums/counts, compute **partial aggregates** per partition and merge if the combiner matches. For averages, merge **`sum + count`**—never take a simple average of partition averages with unequal sizes.

For approximation, ask whether the sketch is **mergeable** and whether states share identical algorithm versions, precision parameters, and hash functions. For instance, HLLs merge cleanly when identically configured; reservoir sampling requires proper size-weighted merging. Repartitioning and replay must restore state consistently to avoid shifting the counted event set.

## 8. Algorithmic Exactness Does Not Equal Exactly-Once Delivery

Keep three concepts distinct:

| Concept | Commitment | Counterexample |
| --- | --- | --- |
| Exact computation | Formula matches definition over input data | `BigDecimal` adds accurately, yet the same event is counted twice |
| Exactly-once processing/effect | Each event takes effect once within guaranteed boundaries | Checkpoint succeeds, yet external sink duplicates writes on retry |
| Complete & final output | Covers all data in scope and handles late updates | Processed once, yet missing source events not yet sent |

To guard against retry errors, a pipeline may need:

1. **Deduplication by stable event key**, with conflict handling for mismatched payloads.
2. **Consistent checkpoints/offsets and state** before acknowledging completion.
3. **Idempotent or transactional sinks** so restarts do not double write effects.
4. **Replay/backfill** preserving the exact same semantics when recovering or fixing data.

Approximate sketches rarely self-protect against replays. Feeding a duplicate record into a histogram or CMS skews estimates; in HLL distinct counting, repeating an ID typically leaves the estimate unchanged yet solves neither **wrong IDs, deletions, edits, nor lateness**.

## 9. Designing Verification for Exact and Approximate

Numbers that merely “look reasonable” are not enough. Tailor verification to the contract.

| Verification layer | Exact | Approximate |
| --- | --- | --- |
| Unit | Correct normalization, filter, join, sum; boundary checks | Init, insert, merge, estimate on small fixtures |
| Integration | Compare against fixed expected output | Compare same data against offline exact reference |
| Bad data | Nulls, duplicates, wrong units, key conflicts, refunds | Test low cardinality, skew, heavy duplicate keys |
| Time | Late events, edits/cancellations, window close | Test late-data impact, sparse windows |
| Recovery | Retries, crashes, backfills without over/undercounting | Snapshot/restore does not skew sketches beyond spec |
| Distributed | Single worker vs. multi-worker on identical data | Measure error from merges, rebalances, uneven shards |
| Acceptance | Matches reference after defined normalization/rounding | Pass rate within error bounds across windows and seeds |
| Operations | Data lag, rejected records, reconciliation mismatches | Periodic error audits, confidence if applicable, freshness, fallback state |

### Measuring Error Properly

Suppose $N$ test windows have exact reference values $x_i$ and approximate values $a_i$. When $x_i > 0$, each window's relative error is:

\[
e_i = \frac{|a_i - x_i|}{x_i}
\]

When $x_i = 0$, never divide by zero; use absolute error or a dedicated threshold. Never report only **average error**: negative and positive errors cancel out and mask terrible windows. Track maximum absolute error, error percentiles, SLA pass rate, and breakdowns by volume tier.

For percentiles, if the contract specifies **rank error**, measure the true rank of the estimated value in sorted exact data. If it specifies **value error**, measure latency-unit difference. If the metric drives threshold alerts, also evaluate false positives/false negatives near trigger boundaries.

**Audit cadence:** Periodically run exact computations on sampled batches/windows or independent validation sets, recording data and algorithm versions. On drift detection, alert, increase precision, or fall back to exact computation depending on impact.

### Essential Edge Cases

- Empty dataset, single record, all same key, all distinct keys.
- Very large monetary values, multi-decimal numbers, negative values/refunds per contract.
- Casing differences or leading/trailing whitespace in IDs; null fields.
- Heavy skew, heavy hitters, rare events, extreme latency tails.
- Counts exceeding `int` max, unequal partition sizes.
- Out-of-order, excessively late, duplicate events, or post-publication adjustments.
- Crashes between sink write and offset commit, repeated retries, slow sinks, backpressure.
- Mid-run schema/algorithm version or sketch precision changes.

## 10. Performance, Cost, and Decision Risk

Build a minimum comparison matrix on the **same dataset and business requirement**:

| Criterion | Measurement suggestion |
| --- | --- |
| Latency | p50/p95 processing or metric publication time |
| Throughput | Events/sec under steady and burst loads |
| Memory/state | Size by key count, windows, partitions |
| I/O and network | Shuffle/merge volume, source reads, sink writes |
| Accuracy | Algorithmic error against exact reference data |
| Completeness | Lost, late, invalid, and pending events |
| Recovery | Recovery duration and post-replay variance |
| Complexity | Operational overhead, auditability, algorithm evolution |

An approximate method that saves RAM yet requires complex reconciliation can cost **more overall** than exact computation for a simple metric. For instance, per-key sums and counts update incrementally with tiny state; keep them exact in most cases. For distinct counts across tens of millions of customers, HLL can sharply reduce state and deliver dashboard-ready responsiveness.

Cost assessment must include **state recovery**, storing provisional outputs, late-data corrections, and user confusion when displayed numbers shift after viewing.

## 11. Step-by-Step Practice Labs

**Scenario:** A system ingests transaction events and product-view events; operations wants near-real-time metrics, while accounting requires exact closed numbers.

### Lab 1 — Sign the Data Contracts

Draft two separate contracts:

- **Daily paid revenue per product:** exact; `BigDecimal`; specify currency units, timezone/cutoff, refund events, transaction keys, duplicate rules, and reconciliation.
- **Hourly unique accounts viewing products:** approximate for display; specify `customerId` normalization, HLL or chosen method, error bounds, and cutoff timing.

**Pass criteria:** Someone else can compute expected outputs and verify which sources/events belong to each metric without guessing.

### Lab 2 — Exact Implementation with Collections and Stream API

Use at least 20 transactions containing duplicates, malformed keys, two products, and adjustments; write a pipeline performing normalization, validation/error routing, deduplication, product catalog join, `groupingBy`, and `reducing`. Store rejected records with reasons instead of silently dropping data. Reconcile total revenue across products against valid deduplicated revenue.

**Pass criteria:** Reruns on the same snapshot produce identical results, and the contract states how conflicting payloads sharing an `eventId` are handled.

### Lab 3 — Benchmark an Approximate Technique

Generate multiple windows with varying cardinalities, heavy duplicates, and skewed traffic. Compute exact distincts with `Set` as ground truth; estimate with HLL (or test p95 with reservoir sampling). Log per-window error, RAM, throughput, and threshold breaches.

**Pass criteria:** The report explains relative/absolute errors, valid operating ranges, and where approximation falls short. Never write “small error” without numbers.

### Lab 4 — Test Streaming and Recovery

Send a 10:04 event after 10:06, inject duplicates, crash a worker before committing offsets, and spike input load against a slow sink. Test provisional outputs, update/final outputs, checkpoints, and idempotent sinks; monitor latency and state size. Compare final outputs against a reference batch applying identical cutoff/late-data rules.

**Pass criteria:** You can clearly explain why numbers changed, which events were kept/dropped/rerouted, and what prevents double counting after replay.

### Lab 5 — Write a Design Decision Record

Present both exact and approximate options, benchmark figures, error/latency SLAs, and triggers to switch between approximate and exact. For billing revenue, explain why exact is retained. For dashboard distinct counts, describe reconciliation and how provisional status is communicated to viewers.

## 12. Pre-Production Metric Checklist

- [ ] Metric consumers and the **supported decision** are identified.
- [ ] Event scope, keys, filters, joins, timezone, windows, and units have a contract.
- [ ] Exact vs. approximate is justified by **error cost** and resource constraints.
- [ ] If approximate: algorithm, parameters, error measurement, ground truth, and acceptance bounds are specified.
- [ ] Algorithmic error is separated from **missing, late, invalid, or duplicate data**.
- [ ] Provisional/final states and late-event correction rules exist.
- [ ] Retries/replays, deduplication, snapshots, and sink writes are designed consistently.
- [ ] Distributed execution, recovery, load thresholds, and data skew have been tested.
- [ ] Dashboards/APIs expose provisional vs. final state, update timestamps, and accuracy notes when relevant.
- [ ] SLO monitoring, reconciliation procedures, and breach playbooks are in place.

**Core principle of the lesson:** Do not simply ask “which algorithm is more accurate?”—determine **the accuracy needed for the decision**, **data completeness and timeliness**, **cost of maintaining results**, and **how to prove the system meets its commitments**. A well-designed DATA_PROCESSING platform can use exact calculation for revenue, approximate sketches for distinct views, and publish both under distinct, clear, verifiable contracts.
