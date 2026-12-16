# Handling Partition Skew and Oversized Key Groups

## Learning Objectives

In the **Performance and Scale** chapter of the **DATA_QUALITY** module, data quality checks must stay accurate **even when one partition receives most of the traffic** or **one business key owns an overwhelming number of records**. Running the same check query across heavily skewed partitions turns one worker into a bottleneck, stalls watermarks, delays quality verdicts, and raises out-of-memory risk. However, rebalancing load by arbitrarily splitting groups can corrupt **denominators, aggregations, uniqueness, event ordering, and DQ verdict accuracy**.

This lesson sits within **DATA_QUALITY**: assessing data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, combining profiling, rules/metrics, anomaly detection, error quarantine handling, and pipeline monitoring with **SQL and Java**. The focus is **mitigating uneven load distribution while preserving business semantics and evaluation evidence**.

After completing this lesson, you will be able to:

1. Distinguish **partition skew**, **hot key / heavy hitter**, **large group**, **data skew**, **workload skew**, and **slow stragglers**.
2. Differentiate **physical/source partitions**, **logical business keys**, **processing shards**, **aggregation grains**, and **DQ populations**.
3. Measure skew using **row count, bytes, processing time, state size, task lag, max/mean ratio, coefficient of variation, and p95**, understanding each metric's limits.
4. Analyze impacts on **shuffles, joins, windowed aggregates, deduplication, watermarks, retries, checkpoints, and memory/backpressure**.
5. Recognize when **salting splits hot-key processing** downstream without fixing an already-bottlenecked **upstream source partition**.
6. Design **deterministic salting** and **two-stage partial/final aggregation** for mergeable computations.
7. Preserve **ID sets, numerators/denominators, affected IDs, DQ verdicts, lineage, and window/event times** before and after optimization.
8. Practice the fixture of **100 events, 4 source partitions (70/10/10/10), and a `HOT` key holding 60 events**, splitting downstream work into **4 work shards of 25 events each**.
9. Write **PostgreSQL** skew profiling, two-stage aggregation, and independent oracle proofs; implement **Java 17** with `BigDecimal`, `Instant`, assertions, and duplicate/replay verification.
10. Plan **capacity, regression tests, incident runbooks, and release gates** under load growth.

> **Principle:** **Improving work distribution must never alter the checked event set, business key grain, business impact counts, or quality verdict.** Measure load at the right tier, compare pre/post results on the exact same snapshot, and preserve auditable evidence.

## 1. Skew Varieties Commonly Confused With One Another

### 1.1. Partition Skew

Suppose four source partitions `P0–P3` carry the same event type:

| Source partition | Rows | Share |
|---|---:|---:|
| **P0** | **70** | **70%** |
| P1 | 10 | 10% |
| P2 | 10 | 10% |
| P3 | 10 | 10% |
| **Total** | **100** | **100%** |

Mean = `100 / 4 = 25`. Ratio:

\[
\operatorname{max\_to\_mean}=\frac{70}{25}=\mathbf{2.8}.
\]

Skew may stem from producer routing keys, range partitions, large tenants, traffic bursts, or a sluggish consumer. **Row count does not always predict CPU**: 10 records holding massive JSON payloads or complex rules can outweigh 70 simple records.

### 1.2. Oversized Key Groups — Hot Keys / Heavy Hitters

A single `customer_id='HOT'` owns 60 of 100 events, while every other customer owns one event each. When running `GROUP BY customer_id` or maintaining per-customer window/dedup state, all 60 events collapse into **one logical group**, skewing downstream execution even if source partitions were evenly balanced.

Conversely, **one source partition holding 70 events does not prove one hot key caused it** — it could hold many independent keys routed by range. Profile **both partition distribution and key-frequency distribution**.

### 1.3. Source Partitions Differ from Processing Shards

| Concept | Example | Role |
|---|---|---|
| **Source partition** | Kafka `P0` or file partition | Where data is written/read, offset & ordering boundary |
| **Business key** | `customer_id='HOT'` | Logical business grouping key |
| **Shuffle/repartition key** | `(customer_id, salt_bucket)` | Work-splitting key post-ingest |
| **Work shard** | `0, 1, 2, 3` | Worker slot receiving partial groups |
| **Event ID** | `E001…E100` | Unique event identity for dedup and lineage |
| **DQ grain** | Single event, customer, or time window | Defines denominator and aggregation rules |

When broker `P0` receives 70% of incoming traffic, adding salt **downstream of the consumer** balances downstream aggregation yet **does not boost `P0` broker throughput**. Resolve upstream partitioning/consumption whenever bottlenecks sit pre-shuffle.

### 1.4. Data Skew vs Workload Skew

**Data skew**: uneven rows or bytes. **Workload skew**: uneven CPU time, reference lookups, sort volume, or join fan-out. A single anomalous payload or slow lookup stalls a worker even when row counts look flat. Meanwhile, a slow worker caused by GC, disk, or network contention is an **infrastructure straggler**, not data skew.

Investigations must separate **data distribution**, **per-event cost**, and **worker/system health** before picking an optimization.

## 2. Impact Across Six DATA_QUALITY Dimensions

| Dimension | Skew impact | Risk of bad optimization |
|---|---|---|
| **Completeness** | Slow shard keeps expected IDs absent past cutoff | Dropping the slow shard from denominator yields false PASS |
| **Validity** | Hot key stuffed with errors triggers heavy rule CPU | Sampling the hot key misses defect `E059` |
| **Accuracy** | Hot-key reference join fans out rows | Unchecked replication double-counts monetary amounts |
| **Consistency** | Cross-partition groups process at uneven times | Fragmented state loses cross-key reconciliation |
| **Uniqueness** | Identical event ID crosses shards/retries | Local `DISTINCT` fails to prove global uniqueness |
| **Timeliness** | Queue lag and stretched checkpoints | Using processing time masks real event-time latency |

Three fast shards may finish checking cleanly while the fourth lags behind. Never publish **`PASS_FINAL`** if full coverage is required and any scope remains **`PENDING`/`UNKNOWN`**. In streaming, watermarks and cutoffs track event/source evidence — never fast processing timestamps.

## 3. Detection, Measurement, and Limits

### 3.1. Profiling Telemetry Suite

- **Rows and bytes per source partition** within the same batch/window.
- **Top-K business keys** by row count, byte volume, unique event IDs, and processing cost.
- **Task CPU/wall time**, CPU per event, retries, GC pauses, and disk spill bytes.
- **Input lag**, event-time lag, watermark lag, checkpoint duration, queue depth.
- **Shuffle bytes/rows**, join fan-out ratio, output group count.
- **Per-key state size**, distinct counts, and window cardinality.
- **Expected vs observed ID coverage**, duplicate deliveries, and DQ failed IDs.
- **Source/reference/rule versions**, cutoffs, and as-of to keep populations aligned.

Retain **per-partition and per-key metrics alongside global totals**. Reporting only job-wide `p95` hides one hot shard breaching SLA on every run.

### 3.2. Max/Mean and Coefficient of Variation

Across four partition counts \(x=[70,10,10,10]\):

\[
\bar{x}=\frac{70+10+10+10}{4}=25.
\]

\[
\operatorname{CV}=
\frac{
\sqrt{((70-25)^2+3(10-25)^2)/4}
}{25}
=
\frac{\sqrt{675}}{25}
\approx\mathbf{1.0392}.
\]

CV is **population standard deviation / mean**. When mean = 0 (empty data), report ratio and CV as `N/A` or `UNKNOWN` per contract. With just four partitions, `p95` sits close to the max; document exact percentile estimator and sample count. **Alert thresholds** must be calibrated against SLAs, partition counts, and baselines — `max/mean = 2.8` is not a universal rule across all streams.

### 3.3. Hot-Key Share

\[
\operatorname{hot\_key\_share}=\frac{60}{100}=\mathbf{60\%}.
\]

The fixture holds **41 distinct customers**: one `HOT` (60 rows) and 40 cold customers with 1 row each. **Customer count is not event count**: never replace the event-level denominator 100 with 41.

### 3.4. Limits of Naive Speedup Estimates

Assuming **2 ms/event** and one sequential worker per partition, minimum runtime driven by the slowest partition is **70 × 2 = 140 ms**. Distributing evenly at 25 events/worker gives **50 ms**. This is a **hypothetical estimate** ignoring network, shuffle, serialization, checkpointing, and startup — never claim real execution runs exactly 2.8× faster.

### 3.5. Bottleneck Diagnosis Workflow

1. Does the slow worker handle **more rows/bytes** or **higher cost/event**?
2. Does skew originate at **source ingestion** or post-**shuffle/aggregate/join**?
3. Is **one single giant key** responsible or a cluster of poorly hashed keys?
4. Can the computation split into **mergeable partial states safely**?
5. Are the source manifest `FINAL` and all partition watermarks satisfied?
6. Post-optimization, do **event coverage, uniqueness, and metrics** still match baseline exactly?

**Scaling out worker counts** accelerates only parallelizable stages. If a single hot group pins to one task, scaling 4 workers to 40 can still leave one task carrying almost the entire cost.

## 4. Fixed Fixture Reproducing Load Skew

### 4.1. Source, Batch, Timestamps, and Contract

~~~text
service                DATA_QUALITY
batch_id               SKEW-FIXTURE-20261120
source_snapshot        SOURCE-v1
schema_version         order-event-v1
manifest_final         true
evaluation_as_of       2026-11-20T12:10:00Z
expected_event_ids     E001 ... E100
expected_event_count   100
source_partitions      P0, P1, P2, P3
business_group_key     customer_id
hot_customer_id        HOT
hot_events             E001 ... E060
cold_customer_ids      C001 ... C040
latency_sla_seconds    300 inclusive
downstream_shards      0,1,2,3
currency               USD
~~~

- Every record carries unique **`event_id`**, `source_partition`, `customer_id`, `amount_usd`, `event_at`, and `received_at`.
- `E001…E060` belong to `customer_id='HOT'`; all reside in source partition `P0`.
- `E061…E100` belong respectively to `C001…C040`, **one event per customer**.
- `P0` holds **`E001…E070` (70 rows)**; `P1` holds `E071…E080`; `P2` holds `E081…E090`; `P3` holds `E091…E100` (10 per partition).
- Amounts equal `10.00` USD, **except `E059` with `-5.00` USD**, violating positive-amount validity.
- `received_at - event_at` equals 60 seconds everywhere, **except `E085` at 600 seconds**, breaching the 300-second SLA.
- Timestamps are fixed UTC literals, never wall-clock `now()`.
- The manifest expects exactly **100 unique event IDs**; never drop slow events to look faster.

### 4.2. Diagnostic Row Counts and Monetary Totals

| Subset | Rows | Amount (USD) | Notes |
|---|---:|---:|---|
| HOT | **60** | **585.00** | `59×10 − 5 = 585`; includes `E059` |
| C001…C040 | **40** | **400.00** | 40 groups, 1 row/group |
| **Whole batch** | **100** | **985.00** | `99×10 − 5 = 985` |
| P0 | 70 | 685.00 | 60 HOT + 10 cold (`C001…C010`) |
| P1 | 10 | 100.00 | `C011…C020` |
| P2 | 10 | 100.00 | `C021…C030` |
| P3 | 10 | 100.00 | `C031…C040` |

**`985.00` USD is strictly a diagnostic sum**, not approved revenue, given `E059`'s negative amount. Numeric totals must still reconcile identically pre/post repartitioning; losing `E059` breaks source/target parity.

### 4.3. Expected Data Quality Outcomes on the Same Event Population

| Rule | Grain | Numerator / denominator | Verdict |
|---|---|---|---|
| **EXPECTED_EVENT_COVERAGE** | Unique expected events | `100/100` | PASS |
| **CUSTOMER_PRESENT** | Logical event | `100/100` | PASS |
| **EVENT_ID_UNIQUENESS** | Logical event | `100 distinct/100 rows` | PASS |
| **AMOUNT_POSITIVE** | Logical event | `99/100` | **FAIL `E059`** |
| **EVENT_TIMELINESS_300S** | Logical event | `99/100` | **FAIL `E085`** |
| **GROUPED_AMOUNT_RECONCILIATION** | Sum over customers | `985.00/985.00` | PASS reconciliation |
| **HOT_GROUP_COUNT** | Customer HOT | `count=60` | Confirmed load |

Both DQ failures — **`E059` and `E085`** — belong to distinct business event IDs. **Skew never excuses skipping checks** or pulling `HOT` out of denominators. Repartitioning changes physical work shards without mutating source snapshots.

### 4.4. Two Coexisting Distributions

~~~text
Source partitions:
P0: 70 events   ##################################################
P1: 10 events   ##########
P2: 10 events   ##########
P3: 10 events   ##########

Logical business grouping:
HOT : 60 events
C001:  1 event
C002:  1 event
...
C040:  1 event
~~~

Adding source partitions will not cure a hot-key group if `GROUP BY customer_id` still funnels all `HOT` rows into one task. Conversely, downstream salting **never fixes an overloaded `P0` source partition/broker** ingesting 70 events.

## 5. Layer-Appropriate Skew Mitigation Strategies

### 5.1. Selecting Mitigations by Bottleneck

~~~mermaid
flowchart TD
    A["Slow task or shard"] --> B{"Uneven rows or bytes?"}
    B -->|No| C["Inspect CPU, GC, I/O, network, and rule cost"]
    B -->|Yes| D{"Skew at source partition?"}
    D -->|Yes| E["Inspect producer routing, partitions, consumer throughput"]
    D -->|No| F["Inspect group keys, shuffle, join fan-out"]
    E --> G["Re-measure lag, coverage, DQ verdict"]
    F --> H{"Is partial state safely mergeable?"}
    H -->|Yes| I["Deterministic salt + partial/final"]
    H -->|No| J["External sort, incremental state, specialized algorithm"]
    I --> G
    J --> G
    C --> G
~~~

Adding workers, adding partitions, preaggregation, salting, broadcast dimensions, spilling, and approximate sketches are **not interchangeable fixes**. Measure first, then act.

### 5.2. Rebalancing Source Partitions

When producers choose poor partition keys:
- Audit **ordering contracts**, tenant isolation, event identities, and partition routing.
- Re-key or expand source parallelism for **future events** with explicit migration plans, offset/checkpoint alignment, and consumer coordination.
- Whenever one logical key hashes to one partition, **increasing partition count alone does not split that hot key**.
- Never alter `source_partition` on existing raw evidence to falsify records.
- Splitting a physical key via subkeys can break **per-key ordering**, forcing ordered reassembly downstream.

### 5.3. Deterministic Salting in Downstream Aggregation

Rather than grouping directly by `customer_id`, inject **`salt_bucket`** across 4 buckets driven by **stable event identity**:

1. **Partial:** `GROUP BY (customer_id, salt_bucket)`; compute `SUM`, `COUNT`, and per-rule violation counts.
2. **Final:** `GROUP BY customer_id`; sum partial counts, amounts, and violation counts.
3. **Verify:** diff final outputs against an **unsalted reference oracle** on the exact same snapshot.

`HOT`'s **60 events** divide across 4 salts into **15 rows/salt**. All four work shards each receive **15 HOT + 10 cold = 25 rows** in the fixture. Post-merge, exactly **41 customer groups** remain: `HOT` stays **one** business customer with `count=60`.

**Salt is strictly a physical processing coordinate** — never emit `HOT#0…HOT#3` into final outputs as four distinct customers.

### 5.4. Deterministic Salting Under Replay and Streaming

Route deterministically from event ID/version (here numeric suffix modulo 4). **Never apply `random()` per retry** when dedup or state lives in shards: retries can swap shards, double-counting or splitting state.

Production requires:
- Stable source/tenant namespaces and canonical event identities.
- Versioned salt algorithms, bucket counts, and hash contracts.
- Controlled **rescale/migration** policies for changing bucket counts, checkpoints, and state versions.
- Global dedup/idempotency — never assume shard-local distinct implies global uniqueness.
- Audit lineage retaining original partition/offset, event ID, salt, `run_id`, and rule version.
- Correctness gates verifying **identical expected IDs, counts, amounts, affected IDs, and verdicts**.

### 5.5. Which Aggregations Merge Safely Across Partial States?

| Computation | Proper merge rule |
|---|---|
| **`COUNT`, `SUM`** | Sum counts/amounts on equal grain/window after dedup |
| **`MIN`, `MAX`** | Take min/max across partials |
| **`AVG`** | Carry `(SUM, COUNT)` then divide `SUM/SUM`; never average unweighted partial averages |
| **Invalid/late counts** | Sum per-event violation flags under stable event identity |
| **Affected violation ID sets** | `UNION` affected ID sets; avoid replay duplicates |
| **Distinct counts** | Never add shard-local `DISTINCT`s if keys can span shards; use global sets or bounded mergeable sketches |
| **Median/percentiles** | Never average partial medians; merge raw distributions or valid quantile sketches |
| **Variance** | Pool `(count, mean, M2)` via Chan's/Welford's formula or numerically safe `SUM`/`SUMSQ` |
| **Top-K** | Shard-local Top-K can drop global winners; apply exact or guaranteed Top-K algorithms |
| **Join cardinality** | Replication can multiply matches; enforce uniqueness and fan-out checks |
| **Ordered state machines** | Often non-commutative; preserve sequence ordering or redesign state |

Event-level DQ numerators and denominators **must never degrade to partial-group counts**. Splitting `HOT` into 4 partials never turns it into 4 customers.

### 5.6. When Salting Is NOT the Answer

- **Small dimension joins:** broadcast only when dimensions are small, versioned, and unique on join keys; guard fan-out.
- **Large time windows:** use incremental state, bounded checkpoints, and event-time buckets preserving semantics.
- **Exact distinct:** use keyed state, external sorts, or global unions — never add local distincts.
- **Quantiles:** use mergeable error-bounded sketches or exact evaluation; never average medians.
- **Hot source partitions:** fix producer/consumer routing upstream before downstream shuffles.
- **High per-event CPU:** cache lookups, add targeted indexes, tune concurrency, batch I/O, or spill cleanly; filter early only if DQ evidence remains intact.

### 5.7. Extra Overhead Introduced by Repartitioning

Splitting hot keys adds:
- **Shuffle/network traffic** and partial state serialization.
- **SerDe CPU**, metadata, and checkpoint state size.
- **Final-stage concentration** re-aggregating `HOT`.
- **Operational complexity:** salt versions, run lineage, state migrations, and duplicate guards.

When `HOT` partial state is tiny (counts/sums), merging 4 partials in the final stage is cheap. When the final stage still buffers every raw record for exact medians or ordered reconstruction, **the bottleneck rebounds to the final stage**. Benchmark both stages together, never just the first stage.

## 6. PostgreSQL: Seeding the Fixture and Measuring Skew

SQL snippets run inside **PostgreSQL** using `TEMP` tables and views within **a single session**. All rows are synthetic practice data — never run in production. Execute sequentially starting from Section 6.1 so later queries reuse prior objects.

### 6.1. Manifest and Source Dataset of 100 Events

~~~sql
CREATE TEMP TABLE dq_skew_manifest (
    batch_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    expected_event_count integer NOT NULL,
    source_final boolean NOT NULL,
    evaluation_as_of timestamptz NOT NULL
);

INSERT INTO dq_skew_manifest VALUES (
    'SKEW-FIXTURE-20261120',
    'SOURCE-v1',
    100,
    true,
    '2026-11-20 12:10:00+00'
);

CREATE TEMP TABLE dq_skew_expected_ids (
    batch_id text NOT NULL,
    event_id text NOT NULL,
    PRIMARY KEY(batch_id,event_id)
);

-- Manifest declared independently of the observed events table.
INSERT INTO dq_skew_expected_ids (batch_id,event_id)
SELECT
    'SKEW-FIXTURE-20261120',
    'E' || lpad(n::text,3,'0')
FROM generate_series(1,100) AS n;

CREATE TEMP TABLE dq_skew_raw_events (
    event_id text PRIMARY KEY,
    event_num integer NOT NULL UNIQUE,
    source_partition integer NOT NULL
        CHECK (source_partition BETWEEN 0 AND 3),
    customer_id text NOT NULL,
    amount_usd numeric(12,2) NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_snapshot_id text NOT NULL
);

INSERT INTO dq_skew_raw_events (
    event_id,event_num,source_partition,customer_id,
    amount_usd,event_at,received_at,source_snapshot_id
)
SELECT
    'E' || lpad(n::text,3,'0') AS event_id,
    n AS event_num,
    CASE
        WHEN n <= 70 THEN 0
        WHEN n <= 80 THEN 1
        WHEN n <= 90 THEN 2
        ELSE 3
    END AS source_partition,
    CASE
        WHEN n <= 60 THEN 'HOT'
        ELSE 'C' || lpad((n-60)::text,3,'0')
    END AS customer_id,
    (CASE WHEN n = 59 THEN -5.00 ELSE 10.00 END)
        ::numeric(12,2) AS amount_usd,
    timestamptz '2026-11-20 10:00:00+00'
        + n * interval '1 second' AS event_at,
    timestamptz '2026-11-20 10:00:00+00'
        + n * interval '1 second'
        + (CASE WHEN n = 85 THEN 600 ELSE 60 END)
            * interval '1 second' AS received_at,
    'SOURCE-v1'
FROM generate_series(1,100) AS n;
~~~

In the fixture, **expected IDs** derive from the test specification rather than querying actual arrivals; production sources manifests **independently** from sources of truth, outboxes, or producers. If `E085` disappeared from raw, never regenerate expected IDs from surviving rows to shrink the denominator.

**`E059` (`amount=-5`) and `E085` (`latency=600s`)** stay intentionally in raw. Never edit raw facts or omit them from `GROUP BY` to make reports look clean.

### 6.2. Verifying Completeness Before Comparing Work Distribution

~~~sql
SELECT
    m.expected_event_count,
    (SELECT count(*) FROM dq_skew_expected_ids)
        AS manifest_id_count,
    (SELECT count(*) FROM dq_skew_raw_events)
        AS actual_rows,
    (SELECT count(DISTINCT event_id)
     FROM dq_skew_raw_events) AS actual_unique_ids,
    (SELECT count(*)
     FROM dq_skew_expected_ids AS x
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_skew_raw_events AS a
         WHERE a.event_id = x.event_id
     )) AS missing_expected_ids,
    (SELECT count(*)
     FROM dq_skew_raw_events AS a
     WHERE NOT EXISTS (
         SELECT 1
         FROM dq_skew_expected_ids AS x
         WHERE x.event_id = a.event_id
     )) AS unexpected_ids,
    m.source_final
FROM dq_skew_manifest AS m;
~~~

Expected: **`expected=100, manifest=100, actual=100, unique=100, missing=0, unexpected=0, source_final=true`**. Before a source reaches `FINAL`, unresolved gaps remain **`UNKNOWN`/`PENDING`**, never arbitrarily `FAIL` or `PASS`.

### 6.3. Source Partition Distribution and Diagnostic Totals

~~~sql
CREATE TEMP VIEW dq_skew_partition_profile AS
SELECT
    source_partition,
    count(*)::integer AS row_count,
    count(DISTINCT customer_id)::integer
        AS distinct_customers,
    sum(amount_usd) AS amount_sum
FROM dq_skew_raw_events
GROUP BY source_partition;
~~~

~~~sql
SELECT *
FROM dq_skew_partition_profile
ORDER BY source_partition;
~~~

Expected:

~~~text
partition rows distinct_customers amount_sum
0           70          11             685.00
1           10          10             100.00
2           10          10             100.00
3           10          10             100.00
~~~

`P0` has only **11 distinct customers** (`HOT + C001…C010`) across 70 events — proving you cannot estimate per-event processing load from distinct customer counts alone.

### 6.4. Profiling Skew Index and Coefficient of Variation

~~~sql
SELECT
    sum(row_count)::integer AS total_rows,
    avg(row_count) AS avg_rows,
    max(row_count) AS max_rows,
    min(row_count) AS min_rows,
    round(
        max(row_count)::numeric
        / nullif(avg(row_count),0), 4
    ) AS max_to_mean,
    round(
        stddev_pop(row_count)::numeric
        / nullif(avg(row_count),0), 4
    ) AS coefficient_of_variation
FROM dq_skew_partition_profile;
~~~

Expected:

~~~text
total_rows=100
avg_rows=25
max_rows=70
min_rows=10
max_to_mean=2.8000
coefficient_of_variation=1.0392
~~~

**Note:** PostgreSQL emits zero rows for partitions lacking data under raw `GROUP BY`. In production, `LEFT JOIN` against the **complete expected source-partition inventory** so zero-count partitions still appear; otherwise averages and skew ratios distort.

### 6.5. Detecting Heavy Hitters by Business Key

~~~sql
SELECT
    customer_id,
    count(*) AS event_count,
    sum(amount_usd) AS amount_sum,
    round(
        count(*)::numeric
        / nullif(
            (SELECT count(*) FROM dq_skew_raw_events),0
        ),4
    ) AS share_of_events
FROM dq_skew_raw_events
GROUP BY customer_id
ORDER BY event_count DESC, customer_id
LIMIT 10;
~~~

`HOT` leads with **`event_count=60, amount_sum=585.00, share=0.6000`**, followed by cold customers at **1/100 = 1%** each.

~~~sql
SELECT
    count(DISTINCT customer_id)
        AS distinct_customers,
    count(*) FILTER (
        WHERE customer_id='HOT'
    ) AS hot_event_rows
FROM dq_skew_raw_events;
~~~

Expected: **41 customers** and **60 `HOT` events**. Top-K highlights hot groups; deciding whether to salt still demands measuring **actual CPU time, byte sizes, and state growth** for that group.

### 6.6. Pre-Optimization Rule-Level DQ

~~~sql
CREATE TEMP VIEW dq_skew_raw_rule_facts AS
SELECT
    event_id,
    customer_id,
    amount_usd,
    (customer_id IS NOT NULL
      AND btrim(customer_id) <> '')
       AS customer_present,
    amount_usd > 0 AS amount_positive,
    (
        extract(epoch FROM received_at-event_at)
            BETWEEN 0 AND 300
    ) AS on_time
FROM dq_skew_raw_events;
~~~

~~~sql
SELECT
    count(*) AS eligible_events,
    count(*) FILTER (WHERE customer_present)
        AS customer_present_count,
    count(*) FILTER (WHERE amount_positive)
        AS amount_positive_count,
    count(*) FILTER (WHERE on_time)
        AS on_time_count,
    count(DISTINCT event_id)
        AS unique_event_count,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT amount_positive)
        AS invalid_amount_ids,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT on_time)
        AS late_event_ids
FROM dq_skew_raw_rule_facts;
~~~

Expected:

~~~text
eligible_events        100
customer_present       100
amount_positive         99
on_time                 99
unique_event_count     100
invalid_amount_ids    {E059}
late_event_ids         {E085}
~~~

`E059` and `E085` **must survive salting intact**. A slow shard never authorizes dropping rows from eligible denominators; missing evidence past cutoff emits **`PARTIAL`/`UNKNOWN`**.

### 6.7. Unsalted Business-Key Oracle

~~~sql
CREATE TEMP VIEW dq_skew_unsalted_groups AS
SELECT
    customer_id,
    count(*)::bigint AS event_count,
    sum(amount_usd) AS amount_sum,
    count(*) FILTER (
        WHERE amount_usd <= 0
    )::bigint AS nonpositive_count,
    count(*) FILTER (
        WHERE NOT (
            extract(epoch FROM received_at-event_at)
                BETWEEN 0 AND 300
        )
    )::bigint AS late_count
FROM dq_skew_raw_events
GROUP BY customer_id;
~~~

~~~sql
SELECT * FROM dq_skew_unsalted_groups
WHERE customer_id='HOT';
~~~

Expected: **`HOT event_count=60, amount_sum=585.00, nonpositive_count=1, late_count=0`**. This serves as our **raw statistical oracle** for validating optimization equivalence, not external financial truth regarding negative amounts.

### 6.8. Global Totals for Reconciliation

~~~sql
SELECT
    sum(event_count) AS total_events,
    sum(amount_sum) AS total_amount,
    sum(nonpositive_count) AS invalid_amount_events,
    sum(late_count) AS late_events,
    count(*) AS business_groups
FROM dq_skew_unsalted_groups;
~~~

Expected: **100 events, 985.00 USD diagnostic total, 1 invalid amount, 1 late event, and 41 customer groups**. Matching global sums never prove `GROUP BY` accuracy alone; always reconcile **per business key** and affected IDs to catch cross-customer swaps.

## 7. PostgreSQL: Deterministic Salting and Two-Stage Aggregation

### 7.1. Splitting Downstream Work Using Stable Event IDs

With numeric suffixes `E001…E100` cleanly defined, assign **`work_shard = (event_num − 1) modulo 4`**. Production uses a stable hash over canonical identity; this fixture avoids hash-implementation drift.

~~~sql
CREATE TEMP VIEW dq_skew_salted_events AS
SELECT
    event_id,
    event_num,
    source_partition,
    customer_id,
    amount_usd,
    event_at,
    received_at,
    source_snapshot_id,
    ((event_num - 1) % 4)::integer AS work_shard
FROM dq_skew_raw_events;
~~~

**`work_shard` never overwrites `source_partition`.** Keeping both columns preserves visibility into skewed upstream `P0` even after downstream load balances.

### 7.2. Measuring Load and Diagnostic Sums Across Work Shards

~~~sql
SELECT
    work_shard,
    count(*) AS total_rows,
    count(*) FILTER (
        WHERE customer_id='HOT'
    ) AS hot_rows,
    count(*) FILTER (
        WHERE customer_id<>'HOT'
    ) AS cold_rows,
    sum(amount_usd) AS diagnostic_amount
FROM dq_skew_salted_events
GROUP BY work_shard
ORDER BY work_shard;
~~~

Expected:

~~~text
work_shard  total_rows  hot_rows  cold_rows  amount
0               25         15         10     250.00
1               25         15         10     250.00
2               25         15         10     235.00
3               25         15         10     250.00
~~~

`E059` routes to shard **`(59−1)%4 = 2`**, giving shard 2 **15 USD less** than the other three while keeping total `985.00`. Downstream shard row counts balance (`max/mean = 1`), though **CPU/latency need not equalize** if per-event costs vary.

### 7.3. Partial Aggregation per `(customer_id, work_shard)`

~~~sql
CREATE TEMP VIEW dq_skew_partial_groups AS
SELECT
    customer_id,
    work_shard,
    count(*)::bigint AS event_count,
    sum(amount_usd) AS amount_sum,
    count(*) FILTER (
        WHERE amount_usd <= 0
    )::bigint AS nonpositive_count,
    count(*) FILTER (
        WHERE NOT (
            extract(epoch FROM received_at-event_at)
                BETWEEN 0 AND 300
        )
    )::bigint AS late_count
FROM dq_skew_salted_events
GROUP BY customer_id,work_shard;
~~~

~~~sql
SELECT *
FROM dq_skew_partial_groups
WHERE customer_id='HOT'
ORDER BY work_shard;
~~~

`HOT` produces **4 partial groups** of 15 events each; with `E059` in shard 2, sums are **`150, 150, 135, 150` USD** (total `585`). Across the fixture, there are **44 partial groups**: 4 for `HOT` and 40 for cold customers.

Publishing `HOT#0…HOT#3` as four separate customers **breaks business grain**.

### 7.4. Final Aggregation Back to Business Grain

~~~sql
CREATE TEMP VIEW dq_skew_final_groups AS
SELECT
    customer_id,
    sum(event_count)::bigint AS event_count,
    sum(amount_sum) AS amount_sum,
    sum(nonpositive_count)::bigint AS nonpositive_count,
    sum(late_count)::bigint AS late_count
FROM dq_skew_partial_groups
GROUP BY customer_id;
~~~

~~~sql
SELECT *
FROM dq_skew_final_groups
WHERE customer_id='HOT';
~~~

Expected: **`HOT count=60, sum=585.00, nonpositive_count=1, late_count=0`**. Cold customers have `count=1, amount=10`, except `C025` (from `E085`) carrying **`late_count=1`**.

### 7.5. Diffing Every Business Key Against the Unsalted Oracle

~~~sql
CREATE TEMP VIEW dq_skew_group_mismatches AS
SELECT
    coalesce(a.customer_id,b.customer_id)
        AS customer_id,
    a.event_count AS raw_count,
    b.event_count AS salted_count,
    a.amount_sum AS raw_sum,
    b.amount_sum AS salted_sum,
    a.nonpositive_count AS raw_invalid,
    b.nonpositive_count AS salted_invalid,
    a.late_count AS raw_late,
    b.late_count AS salted_late
FROM dq_skew_unsalted_groups AS a
FULL JOIN dq_skew_final_groups AS b
  ON b.customer_id=a.customer_id
WHERE a.customer_id IS NULL
   OR b.customer_id IS NULL
   OR a.event_count IS DISTINCT FROM b.event_count
   OR a.amount_sum IS DISTINCT FROM b.amount_sum
   OR a.nonpositive_count
        IS DISTINCT FROM b.nonpositive_count
   OR a.late_count IS DISTINCT FROM b.late_count;
~~~

~~~sql
SELECT * FROM dq_skew_group_mismatches
ORDER BY customer_id;
~~~

Expected: **0 rows**. **`FULL JOIN` + `IS DISTINCT FROM`** catches dropped groups, phantom groups, count/sum shifts, and lost violation counts — whereas a scalar batch sum would miss money swapped between customers.

### 7.6. Comparing Per-Event Rule Facts and Affected IDs Post-Salt

~~~sql
CREATE TEMP VIEW dq_skew_salted_rule_facts AS
SELECT
    event_id,
    customer_id,
    amount_usd,
    (
        customer_id IS NOT NULL
        AND btrim(customer_id) <> ''
    ) AS customer_present,
    amount_usd > 0 AS amount_positive,
    (
        extract(epoch FROM received_at-event_at)
            BETWEEN 0 AND 300
    ) AS on_time
FROM dq_skew_salted_events;
~~~

~~~sql
SELECT
    count(*) AS eligible_events,
    count(DISTINCT event_id) AS unique_event_ids,
    count(*) FILTER (WHERE amount_positive)
        AS positive_amount_events,
    count(*) FILTER (WHERE on_time)
        AS on_time_events,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT amount_positive)
        AS invalid_amount_ids,
    array_agg(event_id ORDER BY event_id)
        FILTER (WHERE NOT on_time)
        AS late_event_ids
FROM dq_skew_salted_rule_facts;
~~~

Expected: **100 eligible, 100 unique, 99 amount-positive, 99 on-time, invalid `{E059}`, late `{E085}`** — identical to raw facts.

Per-event comparison via full join:

~~~sql
SELECT
    coalesce(a.event_id,b.event_id) AS event_id,
    a.amount_positive AS before_positive,
    b.amount_positive AS after_positive,
    a.on_time AS before_on_time,
    b.on_time AS after_on_time
FROM dq_skew_raw_rule_facts AS a
FULL JOIN dq_skew_salted_rule_facts AS b
  ON b.event_id=a.event_id
WHERE a.event_id IS NULL
   OR b.event_id IS NULL
   OR a.customer_present
        IS DISTINCT FROM b.customer_present
   OR a.amount_positive
        IS DISTINCT FROM b.amount_positive
   OR a.on_time IS DISTINCT FROM b.on_time
   OR a.customer_id IS DISTINCT FROM b.customer_id
   OR a.amount_usd IS DISTINCT FROM b.amount_usd;
~~~

Expected: **0 rows**. Retaining exact affected violation IDs guarantees stronger parity than counts alone: if `E059` swapped with another failing row, the count would stay `1` while the **affected population changed**.

### 7.7. Release Gate Separating Performance from Correctness

~~~sql
CREATE TEMP VIEW dq_skew_release_gate AS
WITH inventory AS (
    SELECT
        (SELECT count(*)
         FROM dq_skew_expected_ids) AS expected_ids,
        (SELECT count(*)
         FROM dq_skew_raw_events) AS raw_rows,
        (SELECT count(*)
         FROM dq_skew_salted_events) AS salted_rows,
        (SELECT count(DISTINCT event_id)
         FROM dq_skew_salted_events) AS distinct_salted_ids,
        (SELECT count(*)
         FROM dq_skew_group_mismatches)
            AS grouped_mismatches,
        (SELECT count(*)
         FROM dq_skew_expected_ids AS e
         WHERE NOT EXISTS (
             SELECT 1
             FROM dq_skew_salted_events AS s
             WHERE s.event_id=e.event_id
         )) AS missing_salted_ids,
        (SELECT count(*)
         FROM dq_skew_salted_events AS s
         WHERE NOT EXISTS (
             SELECT 1
             FROM dq_skew_expected_ids AS e
             WHERE e.event_id=s.event_id
         )) AS unexpected_salted_ids,
        (SELECT count(*)
         FROM dq_skew_salted_rule_facts
         WHERE NOT amount_positive) AS bad_amount_count,
        (SELECT count(*)
         FROM dq_skew_salted_rule_facts
         WHERE NOT on_time) AS late_count
)
SELECT
    m.batch_id,
    m.source_snapshot_id,
    m.source_final,
    m.expected_event_count,
    i.*,
    CASE
        WHEN NOT m.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN i.expected_ids <> m.expected_event_count
          OR i.raw_rows <> m.expected_event_count
          OR i.salted_rows <> m.expected_event_count
          OR i.distinct_salted_ids <> m.expected_event_count
          OR i.missing_salted_ids > 0
          OR i.unexpected_salted_ids > 0
            THEN 'BLOCKED_INCOMPLETE_OR_DUPLICATE'
        WHEN i.grouped_mismatches > 0
            THEN 'BLOCKED_RECONCILIATION'
        WHEN i.bad_amount_count > 0
          OR i.late_count > 0
            THEN 'BLOCKED_DQ'
        ELSE 'PASS_RELEASE'
    END AS release_state
FROM dq_skew_manifest AS m
CROSS JOIN inventory AS i;
~~~

~~~sql
SELECT * FROM dq_skew_release_gate;
~~~

Expected: **`raw_rows=100, salted_rows=100, missing=0, grouped_mismatches=0, bad_amount_count=1, late_count=1, release_state=BLOCKED_DQ`**. Load balancing never magically heals `E059` or `E085`. Any production exception must be recorded as a **separate approval/waiver**, never by mutating failing rule facts into PASS.

### 7.8. Independent Golden Oracle for Workload Distribution

~~~sql
CREATE TEMP TABLE dq_skew_expected_workload (
    work_shard integer PRIMARY KEY,
    expected_rows integer NOT NULL,
    expected_hot_rows integer NOT NULL,
    expected_amount numeric(12,2) NOT NULL
);

INSERT INTO dq_skew_expected_workload VALUES
(0,25,15,250.00),
(1,25,15,250.00),
(2,25,15,235.00),
(3,25,15,250.00);

WITH actual AS (
    SELECT
        work_shard,
        count(*)::integer AS rows_seen,
        count(*) FILTER (
            WHERE customer_id='HOT'
        )::integer AS hot_seen,
        sum(amount_usd) AS amount_seen
    FROM dq_skew_salted_events
    GROUP BY work_shard
)
SELECT
    coalesce(e.work_shard,a.work_shard)
        AS work_shard,
    e.expected_rows, a.rows_seen,
    e.expected_hot_rows, a.hot_seen,
    e.expected_amount, a.amount_seen
FROM dq_skew_expected_workload AS e
FULL JOIN actual AS a
  ON a.work_shard=e.work_shard
WHERE e.work_shard IS NULL
   OR a.work_shard IS NULL
   OR e.expected_rows IS DISTINCT FROM a.rows_seen
   OR e.expected_hot_rows IS DISTINCT FROM a.hot_seen
   OR e.expected_amount IS DISTINCT FROM a.amount_seen;
~~~

Expected: **0 mismatch rows**. Golden numbers come directly from the fixture contract **before running `actual`**, never derived from outputs. `E059` belongs in shard 2 under modulo; shifting it to shard 3 trips the oracle immediately.

### 7.9. Independent Golden Oracle for Business Groups and DQ Outcomes

~~~sql
CREATE TEMP TABLE dq_skew_golden_summary (
    label text PRIMARY KEY,
    expected_value text NOT NULL
);

INSERT INTO dq_skew_golden_summary VALUES
('events','100'),
('customers','41'),
('hot_events','60'),
('amount_sum','985.00'),
('hot_amount','585.00'),
('invalid_amount_id','E059'),
('late_id','E085'),
('partial_group_count','44'),
('final_group_count','41'),
('release_state','BLOCKED_DQ');
~~~

Aggregate actuals into matching text format:

~~~sql
CREATE TEMP VIEW dq_skew_actual_summary AS
SELECT 'events'::text AS label,
       count(*)::text AS actual_value
FROM dq_skew_salted_events
UNION ALL
SELECT 'customers',
       count(DISTINCT customer_id)::text
FROM dq_skew_salted_events
UNION ALL
SELECT 'hot_events',
       count(*)::text
FROM dq_skew_salted_events
WHERE customer_id='HOT'
UNION ALL
SELECT 'amount_sum',
       sum(amount_usd)::numeric(12,2)::text
FROM dq_skew_salted_events
UNION ALL
SELECT 'hot_amount',
       sum(amount_usd)::numeric(12,2)::text
FROM dq_skew_salted_events
WHERE customer_id='HOT'
UNION ALL
SELECT 'invalid_amount_id',
       min(event_id)::text
FROM dq_skew_salted_events
WHERE amount_usd <= 0
UNION ALL
SELECT 'late_id',
       min(event_id)::text
FROM dq_skew_salted_events
WHERE NOT (
    extract(epoch FROM received_at-event_at)
        BETWEEN 0 AND 300
)
UNION ALL
SELECT 'partial_group_count',
       count(*)::text
FROM dq_skew_partial_groups
UNION ALL
SELECT 'final_group_count',
       count(*)::text
FROM dq_skew_final_groups
UNION ALL
SELECT 'release_state',
       release_state
FROM dq_skew_release_gate;
~~~

~~~sql
SELECT
    coalesce(e.label,a.label) AS metric,
    e.expected_value,
    a.actual_value
FROM dq_skew_golden_summary AS e
FULL JOIN dq_skew_actual_summary AS a
  ON a.label=e.label
WHERE e.expected_value
      IS DISTINCT FROM a.actual_value;
~~~

Expected: **0 rows**. **Note:** `MIN(event_id)` is a shorthand strictly valid here because we proved one failing ID per rule. With multiple defects in production, compare **the full sorted affected-ID set or a canonical digest/anti-join**, pairing counts with exact ID sets.

### 7.10. Simple Session Assertion Block

~~~sql
DO $$
BEGIN
    IF (SELECT count(*) FROM dq_skew_group_mismatches) <> 0
    THEN
        RAISE EXCEPTION
          'Salted and unsalted customer groups mismatch';
    END IF;

    IF (SELECT count(*) FROM dq_skew_expected_ids) <> 100
    THEN
        RAISE EXCEPTION 'Manifest expected 100 IDs';
    END IF;

    IF (SELECT count(*) FROM dq_skew_partial_groups) <> 44
       OR (SELECT count(*) FROM dq_skew_final_groups) <> 41
    THEN
        RAISE EXCEPTION 'Partial/final group inventory changed';
    END IF;

    IF (SELECT release_state
        FROM dq_skew_release_gate) <> 'BLOCKED_DQ'
    THEN
        RAISE EXCEPTION 'DQ release gate changed unexpectedly';
    END IF;
END $$;
~~~

This serves as a **regression oracle drill**, not a hardcoded production policy that always expects `BLOCKED_DQ`. Once source bugs are fixed in new datasets, publish **new approved expected fixtures** rather than disabling gates.

### 7.11. Mutation A — Dropping `E085` to Shrink Workload

~~~sql
BEGIN;

DELETE FROM dq_skew_raw_events
WHERE event_id='E085';

SELECT
    missing_salted_ids,
    salted_rows,
    late_count,
    release_state
FROM dq_skew_release_gate;

ROLLBACK;
~~~

Inside the transaction: **`missing_salted_ids=1, salted_rows=99, late_count=0, release_state=BLOCKED_INCOMPLETE_OR_DUPLICATE`**. Classic anti-pattern: **the timeliness defect appears to vanish only because the defective record was dropped**, not because data improved. Rollback restores `E085` and the baseline.

### 7.12. Mutation B — Keeping All Events While Editing `E059`'s Amount

~~~sql
BEGIN;

UPDATE dq_skew_raw_events
SET amount_usd=10.00
WHERE event_id='E059';

SELECT
    bad_amount_count,
    release_state
FROM dq_skew_release_gate;

SELECT * FROM dq_skew_group_mismatches;

ROLLBACK;
~~~

Inside the transaction, positive-amount flips to PASS while `release_state` stays **`BLOCKED_DQ` due to late `E085`**. Both unsalted and salted views read the mutated input, so **`group_mismatches` stays 0**, yet golden workload/summary tables **catch the drift** (shard 2 amount `235 → 250`, total `985 → 1000`). This demonstrates why an **independent golden fixture** is mandatory alongside A/B comparison.

### 7.13. Mutation C — Duplicate Deliveries Are Not Duplicate Business Events

The fixture raw table's `PRIMARY KEY (event_id)` blocks duplicate inserts. To test **delivery attempts**, create a separate temporary attempt table without mutating canonical raw:

~~~sql
BEGIN;

CREATE TEMP TABLE dq_skew_delivery_attempts AS
SELECT
    event_id,
    source_partition,
    amount_usd
FROM dq_skew_raw_events;

INSERT INTO dq_skew_delivery_attempts
SELECT
    event_id,
    source_partition,
    amount_usd
FROM dq_skew_raw_events
WHERE event_id='E010';

SELECT
    count(*) AS delivery_attempts,
    count(DISTINCT event_id) AS logical_event_ids,
    count(*)-count(DISTINCT event_id)
        AS extra_delivery_attempts
FROM dq_skew_delivery_attempts;

ROLLBACK;
~~~

Expected: **101 attempts, 100 logical IDs, 1 extra attempt**. If a consumer applies 101 business effects from 100 logical events, that signals an **idempotency/uniqueness bug**. Retain raw attempts and a durable inbox ledger instead of deleting retries to make counts look clean.

### 7.14. Limitations of the PostgreSQL Fixture

- `TEMP` tables illustrate semantics rather than modeling schedulers, Kafka, Spark, Flink, or distributed workers.
- Work-shard counts `25/25/25/25` represent **expected data routing**, not live CPU or wall-clock benchmarks.
- PostgreSQL optimizers plan differently from streaming engines; real benchmarks demand `EXPLAIN (ANALYZE, BUFFERS)` on non-sensitive production-scale inputs tracking memory and spills.
- Exact `numeric(12,2)` arithmetic holds for the fixture; production must enforce currencies, precision, overflow, rounding, and minor/major unit rules.
- Source `P0` still owns 70 events because `source_partition` remains immutable.
- Event-ID numeric suffixes are a fixture convention, not a general-purpose string hashing scheme.
- Amount and timeliness rules here are **per-event rule facts**; windowed checks require carrying event-time window keys across both partial and final stages.

## 8. Java 17: Splitting the Hot Group, Merging Accurately, and Checking Invariants

The Java 17 program below uses **`record`, `BigDecimal`, `Instant`, `Duration`, `Map`/`Set`**, and explicit assertions. It acts as an **exact computation fixture**, not a distributed scheduler benchmark. The code preserves both **`sourcePartition`** (physical ingestion provenance) and **`workShard`** (downstream routing) without modifying raw events.

### 8.1. Self-Contained Program

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public final class SkewQualityInspector {
    record Event(
        String eventId,
        int eventNum,
        int sourcePartition,
        String customerId,
        BigDecimal amountUsd,
        Instant eventAt,
        Instant receivedAt
    ) {}

    record PartialKey(
        String customerId,
        int workShard
    ) {}

    record Summary(
        long eventCount,
        BigDecimal amountSum,
        long nonpositiveCount,
        long lateCount
    ) {
        Summary merge(Summary other) {
            return new Summary(
                eventCount + other.eventCount,
                amountSum.add(other.amountSum),
                nonpositiveCount + other.nonpositiveCount,
                lateCount + other.lateCount);
        }
    }

    static final String BATCH_ID =
        "SKEW-FIXTURE-20261120";
    static final Instant BASE =
        Instant.parse("2026-11-20T10:00:00Z");
    static final int WORK_SHARD_COUNT = 4;

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static void checkMoney(
            BigDecimal amount,
            String expected,
            String label) {
        check(
            amount.compareTo(new BigDecimal(expected)) == 0,
            label + " actual=" + amount
                + " expected=" + expected);
    }

    static Event event(int n) {
        check(n >= 1 && n <= 100, "Event number range");
        String id = "E" + String.format(
            Locale.ROOT, "%03d", n);
        String customerId = n <= 60
            ? "HOT"
            : "C" + String.format(
                Locale.ROOT, "%03d", n - 60);

        int partition = n <= 70 ? 0
            : n <= 80 ? 1
            : n <= 90 ? 2 : 3;

        BigDecimal amount = new BigDecimal(
            n == 59 ? "-5.00" : "10.00");

        Instant eventAt = BASE.plusSeconds(n);
        Instant receivedAt = eventAt.plusSeconds(
            n == 85 ? 600 : 60);

        return new Event(
            id, n, partition, customerId,
            amount, eventAt, receivedAt);
    }

    static List<Event> buildFixture() {
        List<Event> rows = new ArrayList<>();
        for (int n = 1; n <= 100; n++) {
            rows.add(event(n));
        }
        return List.copyOf(rows);
    }

    static Set<String> expectedIds() {
        // Manifest fixture is independent of received rows;
        // never derive expected IDs from the source stream itself.
        Set<String> ids = new HashSet<>();
        for (int n = 1; n <= 100; n++) {
            ids.add("E" + String.format(
                Locale.ROOT, "%03d", n));
        }
        return Set.copyOf(ids);
    }

    static Summary fromEvent(Event e) {
        Duration lag = Duration.between(
            e.eventAt(), e.receivedAt());
        boolean validLatency = !lag.isNegative()
            && lag.compareTo(
                Duration.ofSeconds(300)) <= 0;

        return new Summary(
            1,
            e.amountUsd(),
            e.amountUsd().signum() <= 0 ? 1 : 0,
            validLatency ? 0 : 1);
    }

    static Summary zero() {
        return new Summary(
            0, BigDecimal.ZERO, 0, 0);
    }

    static Map<String, Summary> unsalted(
            List<Event> events) {
        Map<String, Summary> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(
                e.customerId(),
                fromEvent(e),
                Summary::merge);
        }
        return result;
    }

    static int workShard(Event e) {
        // Stable mapping by event identity;
        // fixture salt algorithm v1.
        return (e.eventNum() - 1) % WORK_SHARD_COUNT;
    }

    static Map<PartialKey, Summary> partial(
            List<Event> events) {
        Map<PartialKey, Summary> result =
            new HashMap<>();
        for (Event e : events) {
            PartialKey key = new PartialKey(
                e.customerId(), workShard(e));
            result.merge(
                key,fromEvent(e),Summary::merge);
        }
        return result;
    }

    static Map<String, Summary> finalizeGroups(
            Map<PartialKey, Summary> partial) {
        Map<String, Summary> result = new TreeMap<>();
        for (Map.Entry<PartialKey, Summary> entry
                : partial.entrySet()) {
            // Strip physical salt: return to business grain.
            result.merge(
                entry.getKey().customerId(),
                entry.getValue(),
                Summary::merge);
        }
        return result;
    }

    static Summary total(
            Map<String, Summary> grouped) {
        Summary result = zero();
        for (Summary s : grouped.values()) {
            result = result.merge(s);
        }
        return result;
    }

    static Map<Integer, Long> sourceLoads(
            List<Event> events) {
        Map<Integer, Long> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(e.sourcePartition(),1L,Long::sum);
        }
        return result;
    }

    static Map<Integer, Long> workLoads(
            List<Event> events) {
        Map<Integer, Long> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(workShard(e),1L,Long::sum);
        }
        return result;
    }

    static Map<Integer, BigDecimal> workAmounts(
            List<Event> events) {
        Map<Integer, BigDecimal> result = new TreeMap<>();
        for (Event e : events) {
            result.merge(
                workShard(e),
                e.amountUsd(),
                BigDecimal::add);
        }
        return result;
    }

    static Set<String> failingAmountIds(
            List<Event> events) {
        Set<String> ids = new TreeSet<>();
        for (Event e : events) {
            if (e.amountUsd().signum() <= 0) {
                ids.add(e.eventId());
            }
        }
        return ids;
    }

    static Set<String> lateIds(
            List<Event> events) {
        Set<String> ids = new TreeSet<>();
        for (Event e : events) {
            Duration lag = Duration.between(
                e.eventAt(),e.receivedAt());
            if (lag.isNegative()
                    || lag.compareTo(
                        Duration.ofSeconds(300)) > 0) {
                ids.add(e.eventId());
            }
        }
        return ids;
    }

    static void verifyExpectedIds(
            List<Event> events,
            Set<String> expected) {
        Set<String> actual = new HashSet<>();
        for (Event e : events) {
            check(
                actual.add(e.eventId()),
                "Duplicate logical event " + e.eventId());
        }
        check(
            actual.equals(expected),
            "Expected ID coverage mismatch");
    }

    static boolean isUnique(
            List<Event> deliveries) {
        Set<String> ids = new HashSet<>();
        for (Event e : deliveries) {
            if (!ids.add(e.eventId())) {
                return false;
            }
        }
        return true;
    }

    public static void main(String[] args) {
        List<Event> source = buildFixture();
        Set<String> expected = expectedIds();

        verifyExpectedIds(source,expected);
        check(source.size() == 100, "100 source events");

        Map<Integer,Long> originalLoads =
            sourceLoads(source);
        Map<Integer,Long> balancedLoads =
            workLoads(source);

        // Golden workloads independent of computed maps.
        check(
            originalLoads.equals(
                Map.of(0,70L,1,10L,2,10L,3,10L)),
            "Source P0=70, P1..P3=10");

        check(
            balancedLoads.equals(
                Map.of(0,25L,1,25L,2,25L,3,25L)),
            "Four shards must have 25 events");

        Map<Integer,BigDecimal> shardAmounts =
            workAmounts(source);
        checkMoney(
            shardAmounts.get(0),"250.00",
            "Shard 0 amount");
        checkMoney(
            shardAmounts.get(1),"250.00",
            "Shard 1 amount");
        checkMoney(
            shardAmounts.get(2),"235.00",
            "Shard 2 has E059");
        checkMoney(
            shardAmounts.get(3),"250.00",
            "Shard 3 amount");

        Map<String,Summary> baseline =
            unsalted(source);

        Map<PartialKey,Summary> partial =
            partial(source);
        Map<String,Summary> optimized =
            finalizeGroups(partial);

        check(
            partial.size() == 44,
            "4 HOT partials plus 40 cold partials");
        check(
            baseline.size() == 41,
            "41 business customers expected");
        check(
            optimized.size() == 41,
            "Salt removed from final business grain");

        // Summary equality uses BigDecimal values with
        // the same decimal source and merge arithmetic.
        check(
            baseline.equals(optimized),
            "Per-customer raw and salted results differ");

        Summary hot = optimized.get("HOT");
        check(
            hot != null && hot.eventCount() == 60,
            "HOT must still count 60 events");
        checkMoney(
            hot.amountSum(),"585.00",
            "HOT sum must preserve E059");
        check(
            hot.nonpositiveCount() == 1,
            "HOT invalid amount count");
        check(hot.lateCount() == 0,
            "HOT late count");

        for (int shard = 0; shard < 4; shard++) {
            Summary p = partial.get(
                new PartialKey("HOT", shard));
            check(
                p != null && p.eventCount() == 15,
                "HOT workload count for shard " + shard);
        }

        Summary all = total(optimized);
        check(all.eventCount() == 100, "Total events");
        checkMoney(
            all.amountSum(),"985.00",
            "Diagnostic amount sum");
        check(
            all.nonpositiveCount() == 1,
            "Exactly one invalid amount");
        check(
            all.lateCount() == 1,
            "Exactly one late event");

        Set<String> badAmounts =
            failingAmountIds(source);
        Set<String> late =
            lateIds(source);

        check(
            badAmounts.equals(Set.of("E059")),
            "Bad amount affected IDs");
        check(
            late.equals(Set.of("E085")),
            "Late event affected IDs");
        check(
            source.stream()
                .allMatch(e -> e.customerId() != null
                    && !e.customerId().isBlank()),
            "Customer completeness 100 of 100");

        // Redelivery test: identical logical events must be
        // deduplicated via durable business event identity.
        List<Event> attempts = new ArrayList<>(source);
        attempts.add(source.get(9)); // E010 repeated
        check(attempts.size() == 101,
            "101 delivery attempts");
        check(!isUnique(attempts),
            "Raw deliveries contain duplicate E010");

        Set<String> acceptedIds = new HashSet<>();
        int duplicateAttempts = 0;
        for (Event e : attempts) {
            if (!acceptedIds.add(e.eventId())) {
                duplicateAttempts++;
            }
        }
        check(
            acceptedIds.equals(expected)
                && duplicateAttempts == 1,
            "100 accepted IDs and 1 replay attempt");

        // Source quality verdict stays unchanged by load balancing.
        String releaseState =
            all.nonpositiveCount() > 0
             || all.lateCount() > 0
                ? "BLOCKED_DQ" : "PASS_RELEASE";
        check(
            releaseState.equals("BLOCKED_DQ"),
            "Do not release invalid/late records");

        // Mutation oracle: dropping E085 leaves 99 rows;
        // even as late count drops to 0, manifest must catch gap.
        List<Event> missing = new ArrayList<>(source);
        missing.removeIf(e -> e.eventId().equals("E085"));
        check(missing.size() == 99,
            "Mutation event count");
        check(
            lateIds(missing).isEmpty(),
            "Without E085, late count incorrectly looks clean");
        boolean missingDetected = false;
        try {
            verifyExpectedIds(missing,expected);
        } catch (AssertionError expectedFailure) {
            missingDetected = true;
        }
        check(missingDetected,
            "Manifest must reject skipped E085");

        System.out.println("BATCH=" + BATCH_ID);
        System.out.println(
            "SOURCE_LOADS=P0:70 P1:10 P2:10 P3:10");
        System.out.println(
            "WORK_SHARDS=0:25 1:25 2:25 3:25");
        System.out.println(
            "HOT_GROUP=60_EVENTS AMOUNT=585.00");
        System.out.println(
            "PARTIAL_GROUPS=44 FINAL_GROUPS=41");
        System.out.println(
            "TOTAL=100_EVENTS AMOUNT=985.00");
        System.out.println(
            "AMOUNT_POSITIVE=99/100 FAIL:E059");
        System.out.println(
            "TIMELINESS=99/100 FAIL:E085");
        System.out.println(
            "REDELIVERY=101_ATTEMPTS_100_UNIQUE_IDS");
        System.out.println("RELEASE_STATE=" + releaseState);
        System.out.println(
            "SOURCE_SNAPSHOT=SOURCE-v1");
    }
}
~~~

### 8.2. Expected Output

~~~text
BATCH=SKEW-FIXTURE-20261120
SOURCE_LOADS=P0:70 P1:10 P2:10 P3:10
WORK_SHARDS=0:25 1:25 2:25 3:25
HOT_GROUP=60_EVENTS AMOUNT=585.00
PARTIAL_GROUPS=44 FINAL_GROUPS=41
TOTAL=100_EVENTS AMOUNT=985.00
AMOUNT_POSITIVE=99/100 FAIL:E059
TIMELINESS=99/100 FAIL:E085
REDELIVERY=101_ATTEMPTS_100_UNIQUE_IDS
RELEASE_STATE=BLOCKED_DQ
SOURCE_SNAPSHOT=SOURCE-v1
~~~

The program is engineered to **throw `AssertionError`** on any shift in expected inventory, work-shard counts, amounts, business-group summaries, or affected IDs. **Never mistake this for a runtime benchmark**; performance proof demands large workloads measuring real system resources.

### 8.3. Technical Points to Note

- **`BigDecimal`** parses decimal strings directly, preventing floating-point drift in reconciliations.
- **`Instant`/`Duration`** measure latency from `event_at` to `received_at`, never system wall clock.
- **Immutable records** preserve event attributes; `sourcePartition` remains untouched by `workShard`.
- **`Summary.merge`** preserves exact `COUNT`/`SUM`/violation counts across shards.
- **`Map.equals`** checks exact equality per group key and summary — vastly stronger than scalar totals.
- **Expected ID set** spans `E001…E100` independently of received rows.
- **Deterministic `workShard`** routes repeated appearances of an event identically.
- **Delivery attempts** differ from accepted logical events; `E010` retry registers without inflating business effects.
- **Missing data remains a defect** even when failing counts drop; mutating away `E085` proves a single rule count cannot replace completeness.

### 8.4. Avoiding Subtle Bugs When Merging Partial States

`Summary.merge` must be **associative** over its fields; `BigDecimal` addition, integer counts, and violation counters are order-independent within exact decimal scale. For algorithms relying on order, sessionization, `MAX_BY(timestamp)`, or latest-by-sequence, order-blind merges **break**. Distributed floating-point sums can also drift slightly by addition order; enforce explicit rounding/decimal contracts rather than exact bitwise equality on floats.

### 8.5. This Java Fixture Does Not Replace a Distributed Engine

This **single-process** program simulates routing and grouping via maps. It does not launch Spark, Flink, or Kafka, nor test shuffle throughput, resource isolation, checkpoints, or state backends. Production needs load testing, partition-assignment telemetry, offset/watermark coverage, and engine-specific chaos/retry drills.

## 9. Streaming, Watermarks, and State Skew

### 9.1. Hot Partitions Delay Watermarks and Quality Evidence

In batch, a slow worker stretches job finish time. In streaming, a hot `P0` builds consumer lag, evaluating `P0` events late and **stalling the watermark**. Multi-partition operators often advance watermarks at the pace of the slowest partition. Thus **result arrival speed** differs from **true event-time freshness**.

Track independently:

~~~text
source_partition
latest_source_offset / committed_offset
source_event_watermark / consumer_watermark
max_event_at_seen / last_processed_event_at
consumer_lag_records / lag_seconds
checkpoint_duration_ms / checkpoint_alignment_ms
state_bytes / state_entries / pending_timers
per_rule_evaluation_delay / publication_delay
~~~

**Never mark every unarrived event as missing**: while source is not `FINAL` or within allowed lateness/cutoffs, hold as `PENDING`/`UNKNOWN`. If a partition truly goes silent, **idle partition detection** lets watermarks advance — yet setting idle timeouts too aggressively on a throttled partition misclassifies healthy slow records as late.

### 9.2. Salting Must Travel Together with Window Identity

To sum `HOT` events over 5-minute windows:

1. Fix **UTC `event_at`**, window `[start, end)`, allowed lateness, and timezone contract.
2. Partial keys must contain **`(customer_id, window_start, window_end, salt_bucket)`**.
3. Final keys collapse back to **`(customer_id, window_start, window_end)`**, stripping salt while keeping window boundaries.
4. Preserve consistent **event ID sets** and deduplicate per window/business identity.
5. Apply late arrivals/retractions via **revisioned updates** rather than silently mutating sealed `FINAL` history.
6. Never fold events from different windows into one group solely because `customer_id` matches.

Grouping by processing time instead of event-time contracts causes **skew lag to push identical business operations into different buckets on replay**, drifting numbers on unchanged source inputs.

### 9.3. State TTL and Late Data

Hot keys retain **large states**, multiplied across concurrent active windows. Design for:
- Product-approved watermarks and allowed lateness.
- State TTL covering deduplication, corrections, and replay windows.
- Checkpoints/savepoints keeping sufficient retention and `salt_version` migration support.
- Bounded state or incremental summaries spilling to disk cleanly.
- Handling **late events** with explicit reason codes, quarantine/side-outputs, and replay policies.
- Retaining original `event_id`, source offset, window, and first processing time for lineage.
- Never silently purging evidence just because state size hits budget caps.

If TTL expires too early, a replay of `E010` behaves like a fresh event — triggering duplicate charges or fake uniqueness alerts. If TTL runs too long, state memory blows budgets. **Deduplication retention is simultaneously a correctness and cost decision**, not a mere tuning knob.

### 9.4. Backpressure Corrupts Verification When Dropping Silently

When queues back up, use bounded buffering, controlled autoscaling, micro-batching, or upstream backpressure. If pipelines **drop events silently** to maintain throughput, dashboards turn green while completeness silently breaks. Always:
- Count accepted, rejected, retried, quarantined, and policy-dropped events.
- Reconcile source manifests/offsets against observed/expected ID sets.
- Track error rates, lag, and reasons, alerting before thresholds breach.
- Never fake "freshness" by publishing early subsets labeled as full populations.
- Label incomplete consumer releases `PROVISIONAL`/`PARTIAL`, exposing coverage, watermarks, and expected missing IDs.

### 9.5. Hot-Key Joins and Row Multiplication Fan-Out

Joining a salted fact side against an unnormalized reference dimension explodes cardinality. If `HOT` holds 60 orders and the dimension accidentally holds **two active `HOT` rows**, a `LEFT JOIN` outputs:

\[
60\times 2 + 40\times 1 = \mathbf{160\ output\ rows}
\]

from just 100 source events — distorting any downstream amount sum.

Isolated SQL fixture demonstrating the failure:

~~~sql
CREATE TEMP TABLE dq_skew_demo_dim (
    customer_id text NOT NULL,
    reference_version text NOT NULL
);

INSERT INTO dq_skew_demo_dim VALUES
('HOT','v1a'),
('HOT','v1b');

INSERT INTO dq_skew_demo_dim
SELECT
    'C' || lpad(n::text,3,'0'),
    'v1'
FROM generate_series(1,40) AS n;

SELECT
    count(*) AS joined_rows,
    count(DISTINCT r.event_id) AS distinct_source_events
FROM dq_skew_raw_events AS r
LEFT JOIN dq_skew_demo_dim AS d
  ON d.customer_id=r.customer_id;
~~~

Expected: **`joined_rows=160`**, **`distinct_source_events=100`**. This is a **broken-cardinality reference example**, never an approved join pattern. Filter effective times/versions down to at most one valid row per key or handle many-to-many under approved contract.

### 9.6. Fixing Skewed Joins Safely

- Assert **join cardinality expectations** (`1:1`, `N:1`, `N:M`) and monitor per-key fan-out.
- Broadcast **small, unique, versioned dimensions** where RAM and engines permit.
- Under salted skew joins, **replicate the small side intentionally across salt buckets** without multiplying business matches.
- **Pre-aggregate** fact rows ahead of joining where business semantics allow.
- Check **null/invalid join keys** and unknown references instead of grouping every NULL into one "hot customer" labeled valid.
- Verify distinct source event IDs, output counts, match rates, and sums pre vs post join.
- On slowly changing dimensions, enforce **effective-time lookup** version bounds ahead of routing optimizations.

### 9.7. NULL Keys Can Become Hot Keys Too

If 40% of events carry `customer_id=NULL`, `GROUP BY customer_id` forms **one giant NULL group**. Never generate synthetic customer IDs to break up NULL skew; log `CUSTOMER_REQUIRED_MISSING` while keeping null identity visible to DQ rules. You can split an error-processing lane by `event_id` while counting global missing/invalid metrics accurately — **never disguise NULLs as real customers**.

## 10. Controlled Performance Evaluation

### 10.1. Balanced Row Counts Are Only Step One

Post-salting, the fixture balances to `25/25/25/25` rows/shard. Real experiments must check every row:

| Metric | Baseline | Salted candidate | Acceptance criterion |
|---|---|---|---|
| Source partition counts | `70/10/10/10` | **Unchanged** | Never alter raw provenance |
| Downstream work rows | Skewed by key/partition | `25/25/25/25` in fixture | Workload spreads cleanly |
| Hot partial state size | One group of 60 | Four groups of 15 | Caps per-task memory/state hotspot |
| Final groups | 41 | 41 | Business grain preserved |
| Total logical events | 100 | 100 | Zero losses or duplicates |
| Per-customer summaries | Oracle | Exact equality | Aggregations unchanged |
| Invalid amount IDs | `E059` | `E059` | Violations preserved |
| Late event IDs | `E085` | `E085` | Timeliness preserved |
| Diagnostic amount | `985.00` | `985.00` | Full reconciliation |
| Source ingest lag | Measure live | Measure live | Downstream salting need not cut upstream lag |
| CPU, memory, shuffle, spill | Measure live | Measure live | Net cost stays within budget |
| End-to-end p50/p95/p99 latency | Measure live | Measure live | Real SLA improvement |

Mathematical expectations in the fixture **are not live CPU timings**. Stating "cut max shard load from 70 to 25 rows" differs sharply from claiming "runtime dropped 64.3%."

### 10.2. Benchmark on Identical Populations and Hardware

Fair comparison demands:
1. Identical **source snapshots, expected IDs, rule versions, reference snapshots, as-of times, and cutoffs**.
2. Identical output schemas and exactness/approximation guarantees.
3. Identical workers/CPU/RAM, or full disclosure of capacity changes.
4. Counting shuffle, network, CPU, spills, checkpoints, serialization, and autoscaling overhead.
5. Separating warmup from steady state; recording trials, confidence bounds, and tail behavior.
6. Measuring upstream `P0` ingestion ahead of shuffles, not merely downstream aggregates.
7. Sweeping across **multiple skew ratios and multi-hot-key shapes**, not just 60% single-key `HOT`.
8. Passing DQ correctness gates prior to performance comparisons: **fast candidates that drop events are disqualified**.

### 10.3. Simple Capacity Model

A rough lower bound:

\[
T_{\mathrm{job}}\ \gtrsim\
\max_i
\left(
N_i \times C_i
\right)
+
T_{\mathrm{shuffle}}
+
T_{\mathrm{final}}
+
T_{\mathrm{checkpoint}}
\]

where \(N_i\) is rows reaching worker \(i\) and \(C_i\) is average cost/event. Treat this as **intuition**, not an exact bound where pipeline stages overlap; live telemetry validates actual runtime.

If `HOT` events cost 5× as much as cold events, balanced `25` rows/shard still requires checking **`HOT` counts per shard** and total weighted cost, not `COUNT(*)` alone. Because the fixture sends `15 HOT + 10 cold` to every shard, weighted cost balances evenly when `HOT` events share uniform complexity.

### 10.4. When to Measure Skew by Bytes or CPU Instead of Row Counts

- Widely varying payload sizes: measure **sum of payload bytes**.
- Divergent lookup/reference complexity: measure **CPU-time/event and query count/event**.
- Large stateful window operations: measure **state bytes, checkpoint bytes, and timer counts**.
- Expensive DQ rules: measure **validation duration/rule** and **failed-record handling cost**.
- Streaming backpressure: measure **lag seconds, receive-to-validate delay, and watermark lag**.
- Sparse partitions: track empty expected partitions explicitly so denominators remain honest.

Dashboards displaying solely max/avg row counts misjudge whether adding workers will actually help.

### 10.5. Thresholds and Alerts Should Never Be Arbitrary

Track **`max/mean`, CV, and hot-key share**, investigating whenever coupled with **SLA breaches, rising lag, spills/GC, or slow checkpoints**. Tune thresholds to baseline scale and cost: 100 rows at skew `2.8` finishes instantaneously, whereas a billion-row stream skewed `1.3` can overload workers.

An operational alert should include:

~~~text
data_product / batch_id / run_id
source_snapshot_id / expected manifest / source_final
skew_metric / numerator / denominator / threshold_version
slow_partition / hot_key (pseudonymous) / window
observed_rows / observed_bytes / CPU / state_bytes / lag
DQ coverage / failed_ids / unknowns / release_gate
optimizer_version / salt_version / worker_count
owner / severity / escalation / evidence_ref
~~~

Keep raw sensitive keys out of logs unnecessarily, and identify the **first affected stage** (source read, shuffle, partial group, final group, or join).

### 10.6. Sizing Salt Bucket Count

For a `HOT` key with \(N_{\text{hot}}\) events targeting at most \(L\) events per partial bucket:
\[
K_{\min}
=
\left\lceil
\frac{N_{\text{hot}}}{L}
\right\rceil.
\]

With 60 `HOT` events capped at 15/partial, \(K_{\min}=4\). Still, this is merely an **event-count lower bound**, not a global optimum. Huge \(K\) inflates partial groups, shuffles, checkpoints, final merge cost, and rescaling complexity. Pick \(K\) using **measured budgets, key spread, worker slots, and final-merge cost**; version salt algorithms and migrate state cleanly whenever changing \(K\).

### 10.7. Rollback Criteria for Unsatisfactory Optimizations

Halt and roll back whenever:
- Missing expected IDs or duplicate business effects rise.
- Customer amounts or DQ metrics diverge from the unsalted oracle.
- Dropped rows mask timeliness or accuracy violations.
- Upstream `P0` ingestion stays stalled while shuffle cost climbs sharply.
- State migrations lack salt/window version compatibility.
- Checkpoint, recovery, or late-event SLAs degrade.
- Performance telemetry contradicts correctness evidence.

**Correctness gates outrank performance gains.** If a bad optimization releases corrupted data downstream, execute an incident and audited replay/restatement — don't merely flip config back.

## 11. Anti-Patterns: Fast Execution Producing Wrong DQ Results

### 11.1. Excluding the Hot Key from Evaluation

Seeing `HOT` consume 60% of rows, an engineer writes:

~~~sql
-- WRONG: silently drops 60% of eligible events,
-- and hides E059's amount violation.
SELECT count(*)
FROM dq_skew_raw_events
WHERE customer_id <> 'HOT';
~~~

Results drop to **40 rows** instead of 100, and invalid amounts vanish to 0 because `E059` belongs to `HOT`. That is a **coverage regression**, not clean data. Split **`HOT`'s workload** while retaining all 60 events in the eligible population.

### 11.2. Summing Per-Shard `DISTINCT` Counts

Suppose `E010` replays onto another shard or crosses salt versions mid-migration. Summing shard-local distinct counts exceeding 100 overcounts any event appearing on two shards. Enforce **global ID sets or exact per-`event_id` deduplication** with full provenance; sketches require disclosed error bounds and stay off exact uniqueness gates.

### 11.3. Averaging Unweighted Partial Averages

In the fixture each `HOT` partial holds 15 events, whereas real batches skew unevenly. Suppose two partials have:
- Partial A: 1 record with `amount=100` → `AVG = 100`.
- Partial B: 9 records with `amount=10` → `AVG = 10`.

Averaging 100 and 10 yields **55** (wrong). True average is:

\[
\frac{1\times100+9\times10}{1+9}
=\frac{190}{10}=\mathbf{19}.
\]

Partial states for `AVG` must propagate **`SUM=190, COUNT=10`**, never bare averages.

### 11.4. Merging Medians by Averaging Partial Medians

Consider two sets:
- `A = [1, 2, 3]` → median `2`.
- `B = [100, 101, 102]` → median `101`.

The average of medians is `51.5`, matching the combined median of `[1, 2, 3, 100, 101, 102]` **purely by coincidence**. Now try:
- `A = [1, 2, 100]` → median `2`.
- `B = [3, 4, 5]` → median `4`.
- Average of medians = `3`.
- Combined `[1, 2, 3, 4, 5, 100]` has median **`3.5`**.

Averaging partial medians is never a general merge algorithm. Merge **exact distributions or bounded quantile sketches**.

### 11.5. Replicated Joins Multiplying Output Rows

Replicating hot keys or dimensions without verifying uniqueness multiplies output rows. As Section 9.5 demonstrated, 100 source events turned into **160 joined rows** due to two active `HOT` dimension rows. Verify **expected join cardinality, effective-time uniqueness, and `event_id` conservation** rather than chasing join throughput alone.

### 11.6. Random Salting on Replays

If `E010` first lands in shard 1 and its retry lands in shard 3, shard-local deduplication treats the retry as brand new. Replace randomness with a **versioned deterministic hash** backed by global idempotency. **Deterministic sharding never replaces durable deduplication**, especially across rescaling or expired TTLs.

### 11.7. Treating Quarantine Drops as Eliminated Defects

When a hot worker encounters error spikes and quarantines bad records to lighten downstream load, still **count rejected and quarantined IDs** against expected manifests and govern partial release explicitly. Never "fix" `E059` by hiding it from denominators to print `AMOUNT_POSITIVE 99/99 PASS`.

### 11.8. Tweaking Cutoffs or Watermarks to Hide Reporting Lag

When `P0` lags, shifting watermarks arbitrarily either marks healthy records late or drops trailing records. Keep separate:
- **Source event-time lateness** against business SLAs.
- **Processing delays** from backpressure, queues, and checkpoints.
- **Reference maturity** confirming source `FINAL` state.
- **Allowed lateness** under product contracts.

Never turn a failing DQ rule into PASS by tweaking clocks without **versioning the rule and logging governance sign-off**.

### 11.9. Checking Global Sums While Missing Per-Key Swaps

Two customers swapping dollar amounts preserve batch total `985` while **misattributing balances**. Verify **per-customer `event_count`, sums, violation counters, and affected IDs** plus event-to-customer lineage.

### 11.10. Changing `K` Without Versioning State

Scaling salt buckets `4 → 8` shifts which shard owns an event. Reading prior checkpoints under new routing drops or duplicates counts. Require **`salt_version`, epochs, explicit state migrations, dual-runs, and parity gates** — never silently mutate `K`.

## 12. Testing and Incident Runbook for Hot-Key Spikes

### 12.1. Regression and Fault-Injection Matrix

| Test | Intentional condition | Expected |
|---|---|---|
| T01 | Baseline 100 events | Source counts `70/10/10/10`; `HOT` = 60 |
| T02 | Enable 4 deterministic salt buckets | Work loads `25/25/25/25` |
| T03 | `E059 amount=-5` | `AMOUNT_POSITIVE` `99/100` FAIL; affected `E059` |
| T04 | `E085` received at `600s` | `TIMELINESS` `99/100` FAIL; affected `E085` |
| T05 | Drop `E085` to slash lag | Manifest missing 1; `BLOCKED_INCOMPLETE` |
| T06 | Duplicate delivery `E010` | 101 attempts, 100 logical events; idempotent accept |
| T07 | Replay `E010` under random salt | Must never double business effects |
| T08 | Stage-1 partials + final merge | 44 partials, 41 final business groups |
| T09 | Emit `HOT#0..HOT#3` as customers | Blocked for violating business grain |
| T10 | Drop one `HOT` partial | `HOT` count diverges from 60; sum mismatches |
| T11 | Duplicate one `HOT` partial | `HOT` count/sum diverges; reconciliation FAILS |
| T12 | Duplicate one cold event | Global uniqueness FAILS |
| T13 | Swap amounts between two cold customers | Global sum stays equal; per-key oracle FAILS |
| T14 | Edit `E059` to `+10` | Golden summary/shard amount mismatches; DQ metric shifts |
| T15 | One source partition holds zero rows | Partition inventory still displays the zero partition |
| T16 | `P0` has 70 rows yet less CPU than `P1` | Must not blindly blame slow worker on row skew |
| T17 | `HOT` has two active reference rows | `LEFT JOIN` outputs 160 rows from 100 events |
| T18 | Add shard-local `DISTINCT` counts | Reject when global IDs overlap across shards |
| T19 | Unweighted average of partial `AVG`s | Regression catches `55` vs exact `19` |
| T20 | Averaging partial medians | Regression catches `3` vs exact `3.5` |
| T21 | Shift cutoff without bumping rule version | Gate warns of incomparable contracts |
| T22 | Rescale `4 → 8` salts mid-checkpoint | Migration/version gate blocks blind state reuse |
| T23 | Slow `P0` while source not `FINAL` | `UNKNOWN`/`PENDING`, never PASS |
| T24 | `P0` shard restarts and replays same event | Zero extra business effects |
| T25 | Rule checker crashes inside `HOT` shard | `ERROR`/`NOT_RUN`, never reuses old PASS |
| T26 | State TTL expires ahead of retry | Deduplication/replay policy blocks double counts |
| T27 | Hot `customer_id=NULL` | Required-field FAIL; no fabricated customer ID |
| T28 | All rules PASS while 1 expected shard lacks evidence | `HOLD`/`BLOCKED`, never `FINAL` publish |
| T29 | Salted parity passes yet shuffle cost spikes | Roll back for failing performance target |
| T30 | Faster job drops 1 event | Correctness gate FAILS; reject optimization |

Fault-injection tests must **fail for the right reason**; checking merely "threw any exception" hides wrong mechanisms. Bind expected outcomes to **affected IDs, counts, group keys, rule versions, and run IDs**.

### 12.2. Slow-Processing Investigation Runbook

1. Pin **batch/window, evaluation run, source/reference snapshots, rule versions, and expected ID manifest**.
2. Confirm **source `FINAL`/watermark** status, distinguishing lag from missing data.
3. Profile **source rows/bytes per partition** and Top-K keys.
4. Measure **CPU/event, state bytes, join fan-out, shuffle spills, and checkpoint lag**.
5. Classify root cause: upstream routing skew, downstream group skew, sluggish worker/node, or heavy rule.
6. Assess whether computations support mergeable partial states; pick salting, broadcast, preaggregation, or state tuning at the proper tier.
7. Run **canary/dual-run** on identical snapshots tagging optimizer and salt versions.
8. Reconcile **ID sets, per-key summaries, rule metrics, affected IDs, and business effect counts**.
9. Measure **end-to-end latency, CPU, memory, network, cost, and quality gates**.
10. Promote via change control only once both correctness and performance targets pass.
11. If issues arise, roll back routing/state per runbook and replay with **idempotency and audit**.
12. Complete postmortem covering root cause, detection gap, SLO impact, and remediation owner.

### 12.3. Separating Short-Term Relief from Long-Term Fixes

| Situation | Immediate relief | Long-term prevention |
|---|---|---|
| `P0` source lag climbing | Backpressure, curb retry storms, scale consumer capacity if contract allows | Re-architect producer routing / partitioning strategy |
| `HOT` group dominates state | Salt downstream and preaggregate mergeable metrics | Design engine-aware heavy-hitter handling |
| Join fan-out from duplicate dims | Block/quarantine duplicate dimension keys | Enforce referential constraints and versioned lookups |
| Heavy spills / long checkpoints | Throttle concurrency, tune micro-batches, enable disk spill | Bound state, tune checkpoints, plan capacity |
| High DQ CPU on hot key | Incremental checks where semantics remain exact | Profile rules and compile/vectorize validators |
| Late events piling up | Route to quarantine/side-output preserving full evidence | Unify event-time, watermark, and TTL policies |
| Optimization drops/dups data | Roll back immediately and replay idempotently | Enforce golden oracles + mutation/chaos tests in CI |

Never "mitigate" by deleting failing raw rows or shrinking denominators. For hot customers, **accuracy matters far more than shaving a few seconds off reporting**.

### 12.4. Deployment Gates and Audit Evidence Recording

A release verdict for an optimization should capture:

~~~text
change_id / optimization_version / salt_version
source_snapshot_id / source_final / expected_manifest_id
rule_version / validator_build / reference_snapshot_id
baseline_workload_profile / candidate_workload_profile
top_hot_keys / shard_counts / bytes / CPU / state_size
baseline_result_digest / candidate_result_digest
per_customer_mismatch_count / affected_id_mismatch_count
missing_ids / extra_ids / duplicate_effect_count
source_lag / checkpoint_time / p95_latency / spill_bytes
error_reasons / exception_approval / rollback_plan
owner / evaluated_at / decision_id / evidence_refs
~~~

Because the fixture hits two DQ failures, **`release_gate` remains `BLOCKED_DQ`** even though grouping reconciliation and shard balance pass. Controlled rollouts may deploy optimized **code into staging** to continue catching bugs without **publishing bad data to consumers**.

### 12.5. Post-Deployment Monitoring

Track baseline vs candidate side by side:
- Source partition and processing shard splits, **covering zero-row expected partitions**.
- Hot-key share and number of heavy hitters, not just `HOT` alone.
- Source/consumer lag, ingestion throughput, and watermark advancement.
- CPU/event, wall time, shuffle bytes, checkpoint/state size, and retry rate.
- Exact DQ rule numerators/denominators, missing IDs, duplicate effects, and affected ID sets.
- Active salt algorithm/version and bucket count per run.
- Rollback count, state-migration incidents, and late-event reconciliations.

If speed rises alongside higher **`unknown` evaluations** because slow tasks were skipped, reject the optimization. If downstream latency drops while source `P0` lag stays flat, report honestly that **the downstream bottleneck cleared while upstream source lag persists**.

### 12.6. When Are Approximations Acceptable?

**Sampling, heavy-hitter sketches, and approximate quantiles** help **spot trends and guide performance debugging** when bounded uncertainty is accepted. Yet exact rules covering **business uniqueness, audit reconciliations, exact failure counts, and affected customer lists** demand exact evidence or formally governed tolerances with escalation paths. Any approximation requires **version, error bounds, confidence, and scope**, never replacing an exact PASS silently.

## 13. Practice Exercises

### Exercise 1 — Partition Skew vs Hot-Key Skew

Distinguish a source partition holding 70/100 events from a business key `HOT` holding 60/100 events. Why measure both before choosing salting?

### Exercise 2 — Computing Max/Mean

Four source partitions hold `[70, 10, 10, 10]` rows. Compute mean and max/mean. Why must an empty partition remain in inventory?

### Exercise 3 — Coefficient of Variation (CV)

Compute population coefficient of variation for `[70, 10, 10, 10]`. Explain how to interpret CV without automatically concluding the pipeline breaches SLA.

### Exercise 4 — Heavy-Hitter Share

`HOT` owns 60 of 100 events alongside 40 cold customers owning 1 event each. What are the hot-key share and total distinct business customers?

### Exercise 5 — Customers Inside Source Partition `P0`

`P0` holds `E001…E070`, where `E001…E060` belong to `HOT` and the rest to `C001…C010`. How many rows and distinct customers reside in `P0`?

### Exercise 6 — Diagnostic Source Amount

Given 100 events (99 at `10` USD plus `E059` at `-5` USD), compute total sum and explain why it cannot pass as approved revenue.

### Exercise 7 — `HOT` Total Amount

`HOT` contains 60 events (59 at `10` USD plus `E059` at `-5` USD). What is `HOT`'s diagnostic total?

### Exercise 8 — Validity Rule

Compute numerator/denominator for `AMOUNT_POSITIVE`, affected ID, and verdict. May you drop `HOT` from eligibility because the group is huge?

### Exercise 9 — Timeliness Rule

`E085` has `received_at - event_at = 600s` while all others sit at `60s`. Inclusive SLA is `300s`. Count passing events, failing events, and failing IDs.

### Exercise 10 — Data Loss vs Timeliness

Dropping `E085` to lower latency makes timeliness look `99/99 PASS`. Why is that conclusion invalid, and which check catches it?

### Exercise 11 — Deterministic Salt Modulo 4

Under `work_shard = (event_num − 1) % 4`, assign shards to `E001, E002, E059, E060, E085`. Why must salting rely on stable identity?

### Exercise 12 — Work-Shard Load

60 `HOT` events split evenly across 4 shards, and 40 cold events split evenly. How many `HOT` and cold events hit each shard, and what is the new `max/mean`?

### Exercise 13 — Shard Monetary Sums

Which of the 4 shards holds `E059`? Compute diagnostic sums per shard and verify they sum to `985`.

### Exercise 14 — Partial Groups vs Final Groups

`HOT` splits across 4 salt buckets while 40 cold customers produce one partial each. How many partial groups and final business groups exist? May you publish 4 `HOT` customer rows?

### Exercise 15 — Comparing Per-Key Aggregates

Suppose final salted `HOT` reports `event_count=59` while `amount_sum` coincidentally equals `585`. Did optimization succeed? List required invariants.

### Exercise 16 — Do `COUNT` and `SUM` Merge?

Two partials report counts `(15, 15)` and amounts `(150, 135)`. What are the merged count and sum? Which conditions break partial summation?

### Exercise 17 — Unweighted Averages

Partial A holds 1 record (`amount=100`); Partial B holds 9 records (`amount=10`). What is the exact average, and why is averaging partial averages wrong?

### Exercise 18 — Merging Medians

`A = [1, 2, 100]` and `B = [3, 4, 5]`. Compute both individual medians, their average, and the exact combined median. Can medians merge by averaging?

### Exercise 19 — Per-Shard `DISTINCT`

One event ID lands in two shards due to retry or rescaling. Can summing shard-local distinct counts exceed global distinct? Name exact alternatives.

### Exercise 20 — Join Fan-Out

`HOT` has 60 records, dimension holds 2 active `HOT` rows, and 40 cold customers hold 1 dimension row each. How many output rows and unique source event IDs come from `LEFT JOIN`?

### Exercise 21 — Upstream Bottleneck

After downstream salting, work shards show `[25, 25, 25, 25]`, yet Kafka `P0` still receives 70 events with heavy lag. Is source ingestion skew solved? What must change?

### Exercise 22 — CPU Skew Despite Balanced Counts

All four work shards process 25 events, yet Shard 1 burns 3× more CPU than peers. Give at least three causes and metrics to check before increasing salt buckets.

### Exercise 23 — Random Salt on Replay

`E010` retries into a different shard. What bug strikes shard-local dedup? Does deterministic hashing eliminate every duplicate alone?

### Exercise 24 — Rescaling from 4 to 8 Buckets

Why does changing `K` mid-checkpoint corrupt state and idempotency? Outline required versioning and migration steps.

### Exercise 25 — Windowed Group Identity

To sum amounts per customer over 5-minute event-time windows, which fields must partial and final keys contain?

### Exercise 26 — Stalled Watermarks and Idle Partitions

An empty partition stalls the global watermark. How do you distinguish genuine end-of-data from a jammed consumer? What risk comes from overly short idle timeouts?

### Exercise 27 — State TTL and Redeliveries

An old event replays after deduplication TTL expires. Can duplicate business effects occur? What guards beyond salting protect against it?

### Exercise 28 — NULL Hot Key

40% of events carry `customer_id=NULL`, forming a massive group. Should you assign `UNKNOWN_CUSTOMER_001` to balance load and pass completeness? What should you do instead?

### Exercise 29 — Byte Skew vs Cost Skew

Partition A holds 70 rows of 100 bytes; Partition B holds 10 rows of 1 MB. Which hits heavier I/O? Why are row counts insufficient?

### Exercise 30 — Limits on Parallel Speedup

At `2 ms/event` across 4 workers, compare ideal runtimes for `[70, 10, 10, 10]` vs `[25, 25, 25, 25]`. Why won't real execution speed up 2.8× automatically?

### Exercise 31 — Golden Oracles vs Two Self-Consistent Views

You alter `E059` from `-5` to `10` in raw. Unsalted and salted sums both move to `1000` and stay equal. Why must a golden fixture still flag a mismatch?

### Exercise 32 — Release Gate Constraints

After salting, per-customer mismatches = 0 and all 100 expected IDs exist, yet `E059` fails amount and `E085` fails timeliness. What is `release_state`, and may you publish simply because shards balanced?

### Exercise 33 — Sampling and Approximations

When do sampled profiling and heavy-hitter sketches help performance? Why must exact uniqueness and audit affected-IDs avoid unbounded approximations?

### Exercise 34 — Minimum Salt Buckets

`HOT` has `N=60` events capped at `L=12` per partial. Under count-only sizing, what is minimum `K`? Why avoid raising `K` endlessly?

### Exercise 35 — Designing a Regression Gate

Design verification checks for migrating `GROUP BY customer_id` to a salted two-stage aggregate over 1M events/day. Cover snapshots, expected IDs, arithmetic invariants, DQ rules, benchmarks, memory, watermarks, checkpoints, rollbacks, and audit.

### Answers and Walkthroughs

1. **Partition skew** measures workload across sources `P0..P3`; **hot-key skew** measures `customer_id` concentration when grouping. They can coincide or appear independently. When bottlenecks sit pre-shuffle, downstream salting will not relieve `P0` ingestion lag.
2. Mean = **25**, max/mean = **`70/25 = 2.8`**. Empty expected partitions must remain in denominators and idle/missing monitoring rather than vanishing from `GROUP BY`.
3. Population stddev = `sqrt(675) ≈ 25.9808`; **`CV ≈ 1.0392`**. Read this as substantial row skew while measuring live CPU, lag, spills, and SLAs before declaring an outage.
4. `HOT` share = **60%**; distinct customers = **`1 + 40 = 41`**. Event-level DQ denominator remains `100`.
5. `P0` carries **70 rows** and **11 customers** (`HOT` plus `C001…C010`).
6. **`99×10 − 5 = 985.00` USD**. Because `E059` is non-positive, `985.00` is diagnostic volume, not validated revenue.
7. `HOT` amount = **`59×10 − 5 = 585.00` USD**.
8. **`99/100`, FAIL, affected `E059`**. Never drop `HOT` from eligible scope; shard its execution while retaining all 60 events.
9. **`99/100` on-time, 1 FAIL (`E085`)**, since `E085` lagged 600s > 300s while all others stayed at 60s.
10. Dropping `E085` makes timeliness look like PASS, yet the manifest expects **100** while observing only **99**. Expected-ID coverage catches missing `E085` and blocks release.
11. **`E001→0, E002→1, E059→2, E060→3, E085→0`**. Stable identities guarantee deterministic re-routing on replay; randomizing per attempt splits state and breaks dedup.
12. **`15 HOT + 10 cold = 25` rows/shard**; `max/mean = 25/25 = 1`. Row counts balance downstream without automatically balancing CPU.
13. `E059` sits in **shard 2**; sums are **`[250, 250, 235, 250]`**, totaling **`985` USD**.
14. **44 partial groups** (`HOT×4 + 40 cold`), **41 final business groups** (`HOT×1 + 40 cold`). Never publish `HOT#salt` as separate customers.
15. **Failed.** `HOT` must preserve `count=60, amount=585, invalid_amount=1, late=0`; reconcile ID sets, per-group stats, and affected IDs rather than sums alone.
16. Count = **30**, sum = **285**. Merging adds cleanly only when partials form an exact **disjoint partition** of the target grain/window/unit without double-counting or drops.
17. Exact AVG = **`(100 + 9×10)/10 = 19`**, never `(100+10)/2 = 55`; propagate both **`SUM` and `COUNT`**.
18. Median A = 2, median B = 4, average = 3; combined `[1,2,3,4,5,100]` median = **`3.5`**. Averaging medians fails in general.
19. **Yes**, events spanning multiple shards inflate summed local distincts. Enforce global deduplication, ID unions, or keyed state (using sketches only with approved tolerances).
20. **160 joined rows** yet still **100 distinct source event IDs**; enforce dimension uniqueness/effective-time bounds or handle explicit cardinality rules.
21. **No.** Source `P0` still swallows 70 rows. Address producer routing/keys, consumer throughput, offsets, and safe partitioning migrations if ordering permits.
22. Heavy payloads, slow reference lookups, dense invalid records, GC/spills, or degraded node hardware. Inspect CPU/event, bytes/event, state size, lookup latency, GC, I/O, network, and shard balance before bumping `K`.
23. Local dedup per shard treats retries as brand-new events, multiplying side effects. Deterministic salting gives stable routing yet **never replaces durable global idempotency**, especially across rescaling or expired TTLs.
24. Changing `K` sends events to new shards while checkpoints retain old state — risking drops or double counts. Version salts/epochs, migrate checkpoints, dual-run, and reconcile exact IDs.
25. Partial key: **`(customer_id, window_start, window_end, salt_bucket)`**; final key: **`(customer_id, window_start, window_end)`**, enforcing event-time rules and dedup identity.
26. Check source manifests, producer offsets, consumer lag, event timestamps, and partition idleness telemetry. Over-eager idle timeouts on slow partitions prematurely advance watermarks and flag healthy events late.
27. **Yes** if an expired deduplication window lets old replays look fresh. Enforce durable inbox/effect ledgers, stable IDs, epochs/versions, and replay/rebuild policies.
28. **No.** `NULL` customers still fail required-field checks. Split an error lane by stable `event_id` if needed while keeping exact invalid/null metrics and never inventing customer IDs.
29. A holds **7,000 bytes**; B holds **10 MB** at 1 MB/event. B dominates I/O despite far fewer rows, while CPU tracks per-event processing cost.
30. Idealized **140 ms** baseline vs **50 ms** balanced (`25 × 2 ms`), a **2.8×** ratio. Shuffle, serialization, final merges, checkpoints, scheduling, and unequal per-event CPU break naive ratios; benchmark live.
31. Both unsalted and salted views evaluated the **mutated raw data** identically yet drifted from the **golden source fixture** (`985` total, shard 2 = `235`, `E059` violation). Independent immutable golden baselines catch silent drift.
32. **`BLOCKED_DQ`**, due to `E059` amount failure and `E085` timeliness breach. Balanced load is a performance metric, never a data-quality waiver.
33. Sampling and sketches help profile heavy hitters and forecast capacity with explicit error bounds. Exact uniqueness and affected-ID audits need global exact keys or explicitly governed tolerances — never declare exact PASS from unbounded sketches.
34. \(K_{\min}=\lceil60/12\rceil=\mathbf5\) as a count floor. Hash imbalance may still push a bucket above 12, and huge `K` inflates shuffle, state, checkpointing, and final-merge overhead; size via live profiling.
35. Capture **source snapshots, expected manifests, source/reference/rule versions, event-time cutoffs, and stable key/salt versions**; run unsalted vs salted on **identical IDs**; assert per-customer counts/sums, exact distinct IDs, violations/affected ID sets, expected coverage, reference accuracy, and watermark/late handling; measure CPU, memory, shuffle, checkpoints, p95 lag, throughput, and cost; pass golden fixtures, mutation/replay drills, approvals, and rollback/state-migration plans pre-release.

## 14. Checklist for Skew Mitigation in DATA_QUALITY

- [ ] Defined **batch/window, `source_snapshot`, manifest, `rule_set`, and as-of**.
- [ ] Explicitly separated **source partitions, processing shards, business keys, and evaluation grain**.
- [ ] Partition inventories include **zero-row expected partitions**, not just partitions returned by `SELECT`.
- [ ] Measured **row count, bytes, CPU/event, state size, queue lag, and checkpoints**.
- [ ] Profiled **Top-K hot keys** with event counts, distinct IDs, and shares.
- [ ] Separated **data skew** from slow workers, GC/disk/network bottlenecks, or expensive rules.
- [ ] Calibrated skew alert thresholds from live baselines/SLOs rather than universal rules of thumb.
- [ ] Verified **source `FINAL`/watermark/cutoffs**, holding `UNKNOWN` when evidence lags.
- [ ] Picked tier-appropriate fixes: producer routing, consumer scaling, shuffle salting, preaggregation, join tuning, or incremental state.
- [ ] Never claimed downstream salting fixes **upstream source `P0` bottlenecks**.
- [ ] Enforced stable event identities scoped by tenant/source and correction versions.
- [ ] Used **deterministic**, versioned salt functions under documented routing contracts.
- [ ] Sized salt count `K` using hot-key volumes, per-event cost, worker slots, and final-merge overhead.
- [ ] Planned **state/checkpoint migrations and rollbacks** before changing `K`.
- [ ] Included **event-time window identities** across both partial and final keys in windowed aggregations.
- [ ] Stripped physical salt post-merge to restore exact business grain.
- [ ] Merged only mathematically additive structures (`COUNT`, `SUM`, `MIN`, `MAX`, and `SUM+COUNT` for `AVG`).
- [ ] Applied exact or formally bounded mergeable algorithms for medians, quantiles, distincts, and ordered state.
- [ ] Never averaged unweighted partial averages or medians.
- [ ] Enforced global deduplication and idempotency pre/post-retry rather than local `DISTINCT`.
- [ ] Verified reference uniqueness, effective-time versions, and join fan-out safeguards.
- [ ] Never replicated hot fact rows blindly while losing join cardinality parity.
- [ ] Never fabricated customer IDs for `NULL` keys to dissolve NULL hot groups.
- [ ] Preserved the **full expected event ID set** without dropping hot, late, or invalid events.
- [ ] Verified **`raw rows = salted rows = expected logical IDs`** per policy.
- [ ] Verified **per-customer `COUNT`, `SUM`, and violation counters**, never global sums alone.
- [ ] Retained exact **affected ID sets**, not scalar failure counts alone.
- [ ] Audited all six DQ dimensions within contract scope: completeness, validity, accuracy, consistency, uniqueness, timeliness.
- [ ] Kept **data quality verdicts** strictly separate from **performance skew/lag telemetry**.
- [ ] Maintained **independent golden oracles**, rule numerators/denominators, and expected ID manifests.
- [ ] Added mutation drills covering **missing `E085`, invalid `E059`, duplicate `E010`**, and lost hot-key partials.
- [ ] Measured CPU, network, shuffle, spills, and state post-salting, beyond shard row counts.
- [ ] Never waived quality violations as a reward for performance gains.
- [ ] Preserved watermarks, allowed lateness, TTLs, checkpoints, and late-event audit trails in streaming.
- [ ] Kept quarantine/replay metadata with stable IDs, owners, reason codes, and retention.
- [ ] Enforced release gates blocking **`INCOMPLETE`, `RECONCILIATION MISMATCH`, and `DQ FAIL`/`UNKNOWN`**.
- [ ] Rolled out via canary/dual-run on identical inputs verifying per-key equality.
- [ ] Monitored **source partitions and downstream work shards** independently.
- [ ] Alerted on spikes in hot-key shares, lag, checkpoints, or error rates.
- [ ] Documented rollback, state migration, and downstream consumer reconciliation runbooks.
- [ ] Protected **PII, payload evidence, and raw keys** across logs and telemetry.
- [ ] Persisted optimizer/salt versions, snapshot/run IDs, and full audit trails on every run.

**Conclusion:** **Handling partition skew and oversized key groups** in DATA_QUALITY is far more than shifting work from busy workers to idle ones. Pinpoint whether **bottlenecks sit upstream at the source or downstream**, identify heavy hitters, apply mergeable mitigations, **preserve business grain and event identity**, and verify via SQL and Java that **100 events remain 100 events, `HOT` remains 60 events, diagnostic volume stays 985 USD, and `E059` and `E085` are still caught**. Downstream salting splits `HOT` into four partial groups balancing 25 events per work shard, while **source `P0` still holds 70 events** — two distinct engineering problems. A performance optimization wins only when **live benchmarks lower cost or latency while every quality invariant, coverage metric, lineage link, replay guard, and publication gate stays intact**.
