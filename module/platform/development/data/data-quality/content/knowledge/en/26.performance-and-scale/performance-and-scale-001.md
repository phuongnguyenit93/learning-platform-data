# Estimating Read, Compute, and Result Storage Costs for Quality Checks

A data pipeline processes **100 million events per day**. The quality team writes 12 separate check queries, each re-reading nearly the same set of columns. The cluster reports "job SUCCESS", yet scan, CPU, and shuffle costs climb steadily with the number of rules. Operations proposes 1% sampling to save 99% of resources; finance objects because even a single event recorded with money twice can corrupt settlement results.

Both concerns are valid, but they speak to **different layers of cost and risk**. To optimize safely, we must estimate **how much data is read**, **how much CPU/memory/network each check consumes**, **what evidence must be stored**, and **which parts are allowed to be sampled or approximated**. In particular, we must separate **the cost of running checks** from **the decision of whether the data may be used**.

This lesson, **"Estimating Read, Compute, and Result Storage Costs for Quality Checks"**, belongs to the **Performance and Scale** chapter of the **DATA_QUALITY** module. Following the module's direction, quality must cover **completeness, validity, accuracy, consistency, uniqueness, and timeliness** through profiling, rules/metrics, anomaly detection, quarantine handling, pipeline monitoring, and SQL/Java — not merely format checks. This lesson turns those checks into **a resource budget model with explicit assumptions, measurements, confidence bounds, and quality-preserving optimization options**.

> **Core message:** "Reading fewer bytes" does not automatically mean "a cheaper job," and "a cheaper job" does not mean "adequate control." Good design separately measures **I/O, CPU, memory/shuffle, network, persistence, retry, latency, and detection risk**, then decides which checks must be **exact, full-population, fail-closed**, and which can be **incremental, pushdown, or approximate**.

All prices, durations, compression ratios, and error rates in this lesson are **illustrative assumptions for practice**, not current cloud provider rate cards or performance guarantees for a specific database.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Calculate **raw/logical bytes, compressed bytes, projected bytes, and physical bytes read** and distinguish them from billed bytes.
2. Model costs for **full scan, filter pushdown, column projection, partition pruning, incremental checks, and fused scans**.
3. Estimate CPU for parse/validation, hashing, regex, UDFs, reference joins, aggregates, and windows.
4. Identify costs of **cardinality, shuffle, hash state, skew, spilling, replication, checkpointing, and network egress**.
5. Calculate storage budgets for **metric rollups, failed-row evidence, quarantine payloads, profile sketches, audit logs, raw snapshots, and intermediate results** by retention policy.
6. Distinguish **exact uniqueness/key reconciliation** from distinct estimates such as HyperLogLog, and understand the limits of sampling.
7. Build a **workload cost model** with clear units and assumptions; perform sensitivity analysis across compression, rule count, and run frequency.
8. Use **PostgreSQL 15+** to analyze `EXPLAIN (ANALYZE, BUFFERS)` and write fused/reconciliation checks on a small fixture.
9. Use **Java 17+** to compute costs with `BigDecimal`, validate units/ratios, and verify sample cases automatically.
10. Choose a cost-effective architecture **without bypassing hard gates**, complete with a latency/cost/coverage report and a calibration plan using real measurements.

## 2. Cost Map of a Data Quality Run

A quality run can pass through:

```text
SOURCE OBJECT / TABLE / EVENT LOG
  │
  ├── Discover source snapshots + verified manifest
  ├── Read metadata and selected partitions/columns
  ▼
I/O + DECODE
  read bytes ── decompress ── parse ── normalize
  │
  ├── Row-local rules: null, domain, type, arithmetic
  │
  ├── Grouped rules: uniqueness, frequency, coverage
  │       └── hash state / sort / shuffle / spill
  │
  ├── Cross-dataset rules: reference and fact parity
  │       └── index lookup / broadcast / join / shuffle
  │
  ├── Time-dependent rules: watermark, windows, SCD
  │       └── retained state / historical versions
  ▼
QUALITY DECISIONS + METRICS
  │
  ├── Persist metric/reason counts, lineage, hashes
  ├── Persist quarantine and restricted error evidence
  ├── Publish pass/block/unknown with audit
  └── Alerts, exports, retries, restatements
```

We break costs down into:

\[
C_{\mathrm{total}} =
C_{\mathrm{read}}+
C_{\mathrm{compute}}+
C_{\mathrm{network}}+
C_{\mathrm{state/storage}}+
C_{\mathrm{orchestration}}+
C_{\mathrm{failure/retry}}+
C_{\mathrm{operations}}.
\]

This is a **classification scheme**; monetary line items do not necessarily **add independently**: for instance, a query service may **already bundle CPU fees into the bytes-scanned rate**. Never add an extra compute fee line item if the actual pricing table already includes it.

### 2.1. Distinguishing Monetary Cost from Resource Cost

| Resource | Quantities to measure | Drivers of growth |
|---|---|---|
| **Read I/O** | GB/TB physical read, request count, read latency | Repeated scans, missing pruning, small files |
| **Decode/CPU** | CPU seconds, rows/second, cycles/event | JSON parsing, regex, UDFs, normalization |
| **Shuffle/network** | Bytes sent/received, partitions, skew | Exact distinct, join/group by business key |
| **Memory** | Peak working set, spill bytes, GC | Distinct hash tables, sorts, stateful windows |
| **Write I/O** | Metric/evidence/fact bytes, write requests | Storing full rule detail for every event |
| **Retention/storage** | GB-days/GB-month, replica/index overhead | Raw snapshots, quarantine, historical audit |
| **Latency** | p50/p95/p99, freshness deadline | Sequential scans, skew, checkpoints and retries |
| **Reliability** | Retry count, restart cost, incomplete windows | Job failures, missing measurement |
| **Quality risk** | Missed hard errors, false negatives | Uncontrolled sampling/approximation |

**Do not treat `SQL execution time` alone as the total cost.** A query that runs quickly thanks to cache still incurs cache and data storage costs; a job with low bytes billed can still consume massive CPU due to regex/UDFs.

## 3. Variables and Units Used in the Model

| Symbol | Meaning | Unit |
|---|---|---|
| \(N\) | Unique business events to check in the period | events |
| \(w\) | Average raw/logical record size | byte/event |
| \(c\) | Compression ratio: compressed/raw | Dimensionless, \(0<c\le1\) in example |
| \(p\) | Share of compressed bytes for required columns | Dimensionless, \(0<p\le1\) |
| \(a\) | Read amplification factor on projected compressed bytes | Dimensionless, \(a\ge1\) in model |
| \(K\) | Number of checks re-scanning the same population independently | scans |
| \(f\) | Number of scans after fusing/grouping rules | scans |
| \(q\) | Share of unique events routed to quarantine | events/events |
| \(D\) | Retention period for data/results | days |
| \(R\) | Number of rules requiring aggregate metric persistence | rules |
| \(P\) | Number of partitions/windows measured per day | partitions/day |
| \(e\) | Estimated bytes per aggregate metric record | bytes/record |
| \(t\) | Measured CPU time per event for a rule group | CPU second/event |
| \(H\) | Number of active parallel CPU cores | cores |
| \(\eta\) | Empirical parallel efficiency | Dimensionless, \(0<\eta\le1\) |
| \(r\) | Extra storage factor for replicas/indexes/metadata by tier | Dimensionless |
| \(u_s\) | Assumed price per TB read/billed | USD/TB |
| \(u_w\) | Assumed price per worker-hour | USD/worker-hour |

**Convention:** 1 GB in arithmetic examples = \(10^9\) bytes, 1 TB = \(10^{12}\) bytes = 1,000 GB. 1 GiB = \(2^{30}\) bytes, 1 MiB = \(2^{20}\) bytes. Never mix GB with GiB, or logical bytes with compressed bytes, when calculating bills.

### 3.1. Do Not Mix "Row Counts"

A batch may have:

```text
delivery_attempts       = 100,020,000
unique_source_events    = 100,000,000
assessed_unique         = 100,000,000
accepted_unique         =  99,800,000
quarantined_unique      =     200,000
published_fact_events   =  99,800,000
```

Here, 20,000 delivery attempts are retries of the same identity; they are **not** 20,000 new business events. Raw landing size may include attempts, whereas the curated unique snapshot size model uses \(N=100\,000\,000\). Before estimating, explicitly state **whether you are calculating bytes of landing attempts or of the deduplicated unique snapshot**.

## 4. Reference Workload: 100 Million Events/Day

Suppose a deduplicated data snapshot has:

```text
unique events per day                  100,000,000
average logical event size             480 B
compressed-to-logical size ratio        0.25
compressed column bytes required        35%
read amplification factor               1.20
independent row-local rule scans        12
optimized fused full scans             1
time partitions per day                24 hourly
quality metric rules retained          20
metric retention                        30 days
quarantined unique share                0.2%
quarantine retained                     30 days
raw snapshot retained                   30 days
```

The compression ratio, column share, and read amplification are all **assumptions that must be measured on the actual file format, object layout, and engine**. The 35% share **does not** mean reading 35% of rows; it describes the share of **compressed column bytes** when the engine reads only selected columns. Do not apply it directly to whole-file compressed JSON lines that do not support column pruning.

### 4.1. Overview of Results to Verify Manually

| Quantity | Value computed from assumptions |
|---|---:|
| Raw logical per day | **48 GB** |
| Entire compressed snapshot | **12 GB** |
| Selected columns compressed | **4.20 GB** |
| Physical read for one full scan (estimated) | **5.04 GB** |
| 12 separate full scans | **60.48 GB** |
| Fused into one scan | **5.04 GB** |
| Read bytes reduction | **55.44 GB / 91.67%** |
| Read of one of 24 hourly partitions | **0.21 GB** |
| 200,000 quarantine events/day at 0.2% | **96 MB logical/day** |
| Estimated compressed quarantine | **24 MB/day** |
| 30 days of compressed raw snapshots | **360 GB** |
| 30 days of compressed quarantine | **0.72 GB** |
| 20 rules × 24 partitions × 30 days | **14,400 metric records** |
| Metrics at 1 KiB/record before overhead | **14,745,600 bytes ≈ 14.06 MiB** |

These numbers do not yet include **write amplification, indexes/replicas, state, logs, metadata, retries, archives/versions, request pricing, or network egress**.

## 5. Computing Logical and Compressed Data Volume

With \(N=100\,000\,000\), \(w=480\) bytes:

\[
B_{\mathrm{logical}} = N\times w
=48\,000\,000\,000\text{ bytes}=48\text{ GB}.
\]

With compression factor \(c=0.25\):

\[
B_{\mathrm{compressed}} =
B_{\mathrm{logical}}\times c
=48\times0.25=12\text{ GB}.
\]

Crucially, **480 B/event** must be measured from the right population and serialization. If raw JSON includes field names while dictionary-encoded Parquet holds only a subset of columns, those two quantities do not have the same meaning.

### 5.1. How to Measure Average Size Reliably

Do not just pick 10 events of similar size. Profile:

- p50/p95/p99 payload bytes by source, tenant, and schema version;
- file format, codec, row group, and compression settings;
- null rates, field cardinality, and text/array/JSON lengths;
- skew across peak/off-peak hourly partitions;
- sources that frequently send attachments or nested records;
- bytes of metadata, dictionaries/indexes, and deleted rows.

**Average row size** is useful for total capacity, but p99 payloads can cause **OOM or skew** on workers when a few records are huge.

### 5.2. Compressed Bytes Do Not Always Equal Billed Bytes

In some systems, query billing is based on **logical bytes scanned**; in others, on **physical bytes processed**, slot-time, or worker-hours. The result \(12\text{ GB}\) is only an estimated file size and does not automatically determine the bill.

**All monetary formulas below use an explicit hypothetical rate card**, never replacing real pricing.

## 6. Column Projection and Read Amplification

Suppose the rules being checked need only columns corresponding to **35% of the snapshot's compressed bytes**:

\[
B_{\mathrm{projection}} =
12\text{ GB}\times0.35=4.2\text{ GB}.
\]

If row groups, page metadata, object range requests, and engine factors require reading \(a=1.2\) times as much:

\[
B_{\mathrm{physical\ read}}=
4.2\times1.2=\boxed{5.04\text{ GB}}.
\]

**This is an estimation model, not a universal formula for every storage engine.** Different engines report different metrics:

- compressed file bytes on disk;
- physical bytes actually read from storage;
- logical bytes decompressed;
- bytes billed;
- memory traffic after decoding.

Do not sum those metrics as four separate costs if they represent the same data stream at different layers.

### 6.1. Which Columns Do Local Rules Need?

| Rule | Minimum columns needed | Optimization potential |
|---|---|---|
| `event_id IS NOT NULL` | event_id | Projection, vectorized filter |
| `amount_minor > 0` | event_type, amount_minor | Predicate/domain logic, vectorization |
| `currency IN (...)` | currency | Dictionary encoding, column scan |
| `event_at within window` | event_at, window key | Partition pruning, metadata stats |
| `merchant_id effective` | merchant_id, event_at + reference | Lookup/broadcast/hash join |
| `exact distinct event_id` | tenant, source, event_id | Hash aggregate/sort/shuffle |
| `source completeness` | verified manifest + unique source keys | Manifest-independent denominator |
| `accepted→fact parity` | event key, value/currency, revision | Two-sided compare; may shuffle |
| `freshness` | source schedule and commit/event timestamps | Metadata/checkpoint may suffice |
| `distribution drift` | category/group fields + baseline version | Grouped aggregation, sketch |

**Do not assume all 12 rules read the same 35% of columns.** When rules require different column sets, compute the **union of required columns** when fusing scans. Fusing 12 queries in a way that expands the column share from 35% to 80% may still save I/O, but the reduction **will not be 91.67%**.

### 6.2. Optimization Expression for Multiple Scans

If each rule \(i\) reads column share \(p_i\), the approximate total is:

\[
B_{\mathrm{separate}} \approx
B_{\mathrm{compressed}}\,
a\sum_{i=1}^K p_i.
\]

If rules are fused by cohort and the union of columns has share \(p_{\cup}\):

\[
B_{\mathrm{fused}} \approx
B_{\mathrm{compressed}}\,a\,p_{\cup}.
\]

In the example where **every scan has the same** \(p_i=p_{\cup}=0.35\), we get \(K\times5.04\). If \(p_{\cup}\) differs, re-measure it; never blindly apply a \(1/K\) factor to every job.

## 7. Cost of Multiple Independent Checks

With **12 scans**, each reading 5.04 GB:

\[
B_{\mathrm{naive}}=12\times5.04=60.48\text{ GB}.
\]

If **row-local rules can be fused** into **a single read pass**:

\[
B_{\mathrm{fused}}=1\times5.04=5.04\text{ GB}.
\]

Bytes read drop by:

\[
60.48-5.04=55.44\text{ GB}.
\]

Reduction ratio:

\[
1-\frac{5.04}{60.48}
=1-\frac{1}{12}
=91.6667\%.
\]

**Do not infer that runtime also drops by 91.67%.** The CPU for all 12 predicates still has to execute, joins/shuffles still remain, and a fused query can raise peak memory or contention.

### 7.1. Rules Suitable for Fusing

Checks sharing **the same event grain, snapshot, and as-of**:

```sql
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
      WHERE event_id IS NULL
    ) AS null_event_id,
    COUNT(*) FILTER (
      WHERE amount_minor<=0
    ) AS invalid_sale_amount,
    COUNT(*) FILTER (
      WHERE currency_code NOT IN ('VND','USD')
    ) AS unsupported_currency,
    COUNT(*) FILTER (
      WHERE event_at < :window_start
         OR event_at >= :window_end
    ) AS invalid_event_time
FROM raw_unique_snapshot
WHERE batch_id=:batch_id;
```

This is **pseudo-SQL to illustrate the concept**: `:window_start` is an application-supplied parameter. In the PostgreSQL fixture section, queries use real table names and concrete timestamps.

### 7.2. Fusing Rules Has Limits

Do not force every check into one giant query:

- Exact uniqueness requires grouping/shuffling by key.
- Effective-dated reference checks require joins, possibly broadcast or partitioned.
- Source completeness requires an **independent source manifest**.
- Accepted→published parity reads **two different datasets**.
- Distribution drift requires a baseline with matching version and cohort.
- Error sampling or ML inference may consume far more CPU/GPU than vectorized logic.
- Separate **security/settlement hard gates** from SLA sampling to preserve correctness.
- A single query can trigger **spills, an oversized DAG, or a wide failure blast radius**.

Prefer **compatible fusing**, then benchmark. A good design minimizes scans **while** keeping each metric, denominator, rule version, and reason clear.

## 8. Partition Pruning and Incremental Scans

The 100 million events are split evenly across **24 hourly partitions** (an assumption only; real volume may be skewed). Each partition represents:

\[
100\,000\,000/24 \approx
4\,166\,667\text{ events}.
\]

Cost to read one partition:

\[
5.04/24 =0.21\text{ GB}.
\]

If a monitor only needs **the newly closed hour** instead of re-scanning the entire day, assumed read I/O drops **24x**: from 5.04 GB down to 0.21 GB per run.

### 8.1. Comparing Hourly Execution Schedules

Two designs:

**Design A:** Every hour re-scans all 24 prior hours, 24 times/day:

\[
24\times5.04=120.96\text{ GB/day}.
\]

**Design B:** Every hour scans one new hourly partition and retains required aggregates/state:

\[
24\times0.21=5.04\text{ GB/day}.
\]

A potential **24x read reduction** exists **only if** checks can update incrementally without re-reading history. If exact uniqueness is required across all 30 days, you must maintain **state/a key index** or cross-check history; never conclude scanning only the new hour is enough.

### 8.2. When Does Incremental Fail?

- The source modifies historical data via CDC/upserts.
- Late arrivals land in an already-closed partition.
- Reference snapshots receive effective-dated corrections.
- Rule version changes, requiring re-evaluation over the whole population.
- A unique business ID can collide **across days**, not just within a day.
- Global distributions/quantiles require full history or mergeable state.
- Consumers request restatement of older windows.

Incremental execution requires a **change log**, an **impacted-partition tracker**, **watermark/finality**, and a **revalidation policy**. "Not re-scanning" is safe only when you can prove **no dependency invalidates past results**.

### 8.3. File Pruning Does Not Happen Automatically from `WHERE date=...`

PostgreSQL declarative partition pruning depends on **a properly partitioned table** and matching predicates. Object storage may rely on partition folders, row-group stats, manifests, or engine-level pruning. A `part_id` column on a regular heap table **is only a filter column**, not automatic partition pruning. Always verify in practice via explain plans and profile metrics.

## 9. Read Amplification, Small Files, and Metadata Impact

Suppose each hour has one large file; the engine can read ranges and vectorize efficiently. If instead each hour contains **50,000 tiny files**:

- List/open file requests surge.
- Metadata and scheduling overhead soar.
- Many object range requests become inefficient.
- Compressed page blocks fail to match predicates.
- The coordinator bears heavy load while worker time is spent opening files.
- Over-fragmented data hurts caching and compaction.

Optimizations usually include **compaction**, file sizing, row-group sizing, partition design, and retention, but **never mutate immutable raw evidence** without lineage/versioning. Produce a **compacted derivative** with hashes/manifests and retain the source snapshot long enough for RCA/replay.

### 9.1. Changing File Size Also Changes Write Cost

Compaction saves future read requests, but you pay:

\[
C_{\mathrm{compaction}}
=
C_{\mathrm{read\ original}}+
C_{\mathrm{write\ compacted}}+
C_{\mathrm{temporary\ storage}}.
\]

If data is read only once, compaction may never pay back. If the same file is read 100 times, it likely pays off. Calculate the **break-even point** from expected reads rather than guessing.

## 10. Per-Event Check CPU

If each event takes \(t=2.5\) microseconds of total CPU for a group of vectorized checks, across 100 million events:

\[
100\,000\,000\times
2.5\mu s
=250\text{ CPU-seconds}.
\]

With 8 actually active CPU cores and a measured parallel efficiency of \(\eta=0.6\):

\[
T_{\mathrm{compute\ idealized}}
\approx\frac{250}{8\times0.6}
=52.08\text{ seconds}.
\]

**This estimates only the predicate-processing CPU portion**, not full job runtime. Joins, network shuffles, queueing, I/O, commits, and GC can make wall-clock time much longer.

### 10.1. As Rule Count Grows

If each independent rule has cost \(t_i\), total CPU is roughly:

\[
T_{\mathrm{CPU}} \approx
N\sum_i t_i+
T_{\mathrm{hash}}+
T_{\mathrm{join}}+
T_{\mathrm{aggregation}}+
T_{\mathrm{serialize}}.
\]

Fusing scans mainly removes **repeated reads and decoding**; rule-evaluation CPU does not vanish. When multiple rules reuse a parse or normalization step, you can **cache intermediate expressions**, provided semantic versions and null handling match.

### 10.2. Common CPU-Heavy Checks

| Rule type | Resource risk |
|---|---|
| Simple null/range checks | Usually cheap, easy to vectorize |
| Large regex/UDF/JSONPath | High CPU and allocation, cache misses |
| Locale-sensitive parsing | Branching, exceptions, locale dependence |
| Hash/checksum/fingerprint | CPU scales with bytes and payload size |
| Exact distinct/group by | Hash state, sorting, shuffle/spill |
| Reference temporal join | Lookups, skew, effective-date matches |
| Statistical drift per segment | Many groups, baseline state/quantiles |
| Embedding/ML anomaly inference | CPU/GPU usage and model loading, batching |
| Reconciliation across datasets | Two-source joins, network/storage |
| Window freshness/late events | Stateful operators, watermark/state expiry |

**Bad data is not necessarily cheaper than good data.** A parser that throws an exception for every malformed row can slow down dramatically during an error spike.

## 11. Hash, Distinct, Join, and Shuffle Costs

Exact uniqueness is often written as:

```sql
SELECT tenant_id, source_system, event_id,
       COUNT(*) AS multiplicity
FROM raw_events
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*)>1;
```

At a scale of 100 million keys, a hash aggregate **does not hold only a 16-byte business key**. It also stores hash-table entries, pointers, flags, allocator overhead, GC pressure, load factor, state, and skew.

Rough illustrative estimate:

```text
unique keys                         100,000,000
key bytes in encoded representation          16
hash entry + metadata overhead               48
assumed working set per key                  64 bytes
approximate aggregate hash state          6.4 GB
```

\[
100\,000\,000\times64
=6.4\text{ GB}.
\]

**6.4 GB is an illustrative assumption**, not a memory specification for PostgreSQL, Java, or Spark. One system may keep a 24B encoded key, while another adds far more metadata or spills sooner. Real memory cost must be measured against hash table load, distinct key count, and runtime overhead.

### 11.1. Hash Partitioning

If 8 workers split keys evenly, average working set before overhead is:

\[
6.4/8=0.8\text{ GB/worker}.
\]

However, if one tenant or key skews the distribution, a hot worker can hold much more than the average. Add:

- network serialization;
- shuffle write/read buffers;
- hash/sort spills;
- temporary disk;
- retransmission;
- retries when a worker fails.

A system capped at 1 GB/worker may still spill even with a theoretical 0.8 GB average because runtime structures and buffers are not yet counted.

### 11.2. Shuffle Volume

If each event key must cross the network for grouping, transmitted size is not just 16B. Assuming a **32B serialized record** with metadata:

\[
100\,000\,000\times32
=3.2\text{ GB}
\]

before replication, compression, headers, retries, and rebalancing. You can reduce this via **partial aggregation/combiners** when semantics allow; for near-unique keys, combiners barely help because almost no duplicates collapse locally.

### 11.3. Reference Join: Broadcast or Shuffle?

A small, stable reference table can be **broadcast** to workers; cost is ~`reference_size × worker_count`, avoiding shuffling all facts. However:

- if the reference has many versions or large SCD history, broadcast can exhaust RAM;
- skewed `merchant_id` values can trigger join fan-out;
- **0 or >1 effective matches** for the same event must BLOCK/quarantine per policy;
- the reference cache must pin `reference_snapshot_id`;
- broadcast does not prove business mapping correctness.

Choose join algorithms based on **measured size, cardinality, skew, and semantics**, not merely because "the reference table looks small."

## 12. Approximate Distinct: Cheap, Yet Does Not Prove Uniqueness

HyperLogLog (HLL) is an example sketch that uses tiny memory to **estimate** cardinality. With \(m=2^{14}=16\,384\) registers, the theoretical standard relative error under ideal HLL approximation is:

\[
\mathrm{RSE}\approx\frac{1.04}{\sqrt{m}}
=\frac{1.04}{128}
=0.8125\%.
\]

At one byte per register, registers take roughly **16 KiB**, before headers, merging representations, and implementation overhead. This number is a **statistical approximation**, not a hard error guarantee under arbitrary distributions.

### 12.1. When Is HLL Appropriate?

Reasonable uses:

- alerting on **cardinality drift** over very large sets;
- estimating distinct merchants/regions;
- exploratory profiling dashboards;
- high-level trend tracking;
- hot-path early warning ahead of exact verification.

**Do NOT use HLL alone to:**

- certify "no duplicated event IDs";
- prove receipt of every expected manifest key;
- release financial settlement;
- guarantee no single customer was double-counted;
- replace exact source→fact key parity.

If a source has 100 million IDs, a **0.8125% standard error corresponds proportionally to a scale of ~812,500 IDs** (for intuition). A handful of critical duplicate IDs lies completely within uncertainty. Never cite an HLL estimate = 100,000,000 to declare exact uniqueness PASS.

### 12.2. Hybrid Architecture

```text
ALL events
  │
  ├── cheap sketch / trend
  │     └── WARN on drift, estimate, sample size
  │
  └── exact identity/index/manifest check
        ├── enforced for settlement-critical keys
        ├── verify cross-window duplicates
        └── BLOCK on proven conflict/fan-out
```

A **Bloom filter** can avoid reading storage on most probes, but Bloom filters have **false positives**, so positives must be verified against an authoritative key store; never let a "Bloom negative" substitute for manifest completeness unless design and key scope guarantee it.

## 13. When Sampling Cuts CPU vs When It Fails to Cut I/O

A 1% sample of 100 million events has an expected count of **1 million events**. However:

- If the engine **reads all 5.04 GB and then filters `random() < 0.01`**, physical scan bytes can **still stay around 5.04 GB**.
- If sampling happens truly at the **storage/partition/row-group level** and stays representative, bytes read can drop.
- If you sample 1% via `hash(event_id) % 100 = 0` without a supporting index or layout, the database may still scan the entire table.
- If you sample only "easy-to-read" partitions, you risk **bias**, missing the time periods or tenants causing errors.
- For key completeness, individual transaction accuracy, or privacy checks, sampling cannot guarantee detection of hard failures.

### 13.1. Probability of Missing Rare Errors

Suppose each event is selected independently with probability \(p=0.01\). Given \(b\) deterministic bad events, the probability of **selecting zero bad events** is:

\[
P(\mathrm{miss\ all})=(1-p)^b.
\]

If there are only **10 critical bad events** in 100 million:

\[
0.99^{10}\approx0.9044
=90.44\%.
\]

That means a 1% sample has roughly a **90% chance of missing all 10 events** under independent random sampling. Even with 100 bad events, `0.99^{100} ≈ 36.60%` remains very high.

**Conclusion:** sampling is valuable for exploratory profiling and trend tracking with reported uncertainty; it **never** replaces full-population hard gates for privacy, financial amounts, critical key uniqueness, or business-critical reference integrity.

### 13.2. Stratified Sampling Also Carries Accountability

When sampling by source/tenant/weekday/partition, record:

- stratum definition/version;
- sample seed and extraction method;
- sample size/coverage per stratum;
- weighting when computing global rates;
- confidence intervals and minimum sample size;
- explicit notes for unobserved strata;
- distinction between **sample observation** and **source-authoritative result**.

An unsampled stratum must never be reported as PASS.

## 14. Comparing Full Scan, Incremental, and Sampling by DQ Goal

| Purpose | Appropriate optimization | Cannot be skipped |
|---|---|---|
| Null/type/domain rules on new events | Fused/vectorized incremental | Every event in the committed source population |
| Source completeness | Manifest + expected-cycle inventory + distinct source keys | Missing source/partition evidence |
| Within-batch uniqueness | Exact group/index on business key | Same-ID/different-hash conflict |
| Cross-batch uniqueness | Indexed global state/canonical event ledger | Cross-window duplicates/corrections |
| Amount accuracy for settlement | Exact per-key source/ledger/fact reconciliation | Every critical event and currency |
| Reference validity | Cached/broadcast reference snapshot + exact matches | 0/1/n effective SCD matches |
| Distribution drift | Sketch/quantile/stratified sample with confidence | Baseline compatibility and separate hard failures |
| Timeliness | Schedule/commit metadata, watermark state | Missing updates even when raw rows are absent |
| Quarantine monitoring | Aggregate counts + restricted per-event evidence | Ability to repair/replay exact affected keys |
| Investigation | Immutable raw/lineage snapshots | Evidence hashes, policy versions, access controls |

To optimize, **first eliminate repeated scans and unneeded columns**, next **apply controlled state**, and only then consider approximation/sampling if approved by the risk owner.

## 15. What Evidence Must Be Stored and Where?

Quality check outputs can span several tiers:

1. **Aggregate metric:** `rule_id, observed_total, failed_unique, denominator, window, version, status`.
2. **Per-partition/cohort metrics:** which source failed, when, sample size/baseline.
3. **Per-event decision:** ACCEPTED/QUARANTINED, primary reason, rule version, source key.
4. **Detailed violations:** one event may violate multiple rules; store event–rule associations as needed.
5. **Quarantine payload:** raw object reference, bytes, or access-controlled snapshot.
6. **Evidence and audit:** source manifest/hash, reference version, run ID, code digest, owner, approval, outbox revision.
7. **Intermediate state:** sketches, dedup indexes, CDC checkpoints, join state, sort/spill temp.
8. **Monitoring traces:** execution duration, scan bytes, CPU, shuffle, spill, incident IDs.

**You do not need to duplicate the entire raw payload in every violation row.** You can store a **restricted immutable raw reference + event key + rule reason + hash**, provided the referenced raw data survives for the full RCA/replay retention window. Once the raw data is purged, a dangling pointer is no longer recoverable evidence.

### 15.1. Aggregate Metrics Are Tiny Compared to Raw Data

With 20 rules, 24 hourly partitions/day, and 30-day retention:

\[
N_{\mathrm{metric}}=20\times24\times30=14\,400
\]

metric rows.

If each row is **1 KiB = 1,024 bytes**:

\[
B_{\mathrm{metric}}=
14\,400\times1024
=14\,745\,600\text{ bytes}
\approx14.0625\text{ MiB}.
\]

This is a **logical record storage estimate**, before indexes, replicas, data-type overhead, compression, and audit revisions. A metric carrying a 10,000-bin histogram or long JSON failure samples can be vastly larger than 1 KiB.

### 15.2. Quarantine Payload

At error rate \(q=0.002\) over 100 million unique events:

\[
N_{\mathrm{quarantine}}=
100\,000\,000\times0.002
=200\,000\text{ events/day}.
\]

If each is 480B logical:

\[
B_{\mathrm{quarantine,logical}}=
200\,000\times480=
96\,000\,000\text{ bytes}
=96\text{ MB/day}.
\]

Assuming quarantine compresses at roughly \(c=0.25\):

\[
B_{\mathrm{quarantine,compressed}}\approx
24\text{ MB/day}.
\]

Over 30 days:

\[
24\text{ MB/day}\times30=720\text{ MB}
=0.72\text{ GB}.
\]

**Not all quarantine data compresses like raw data**: failing records may contain long payloads, stack traces, nested fields, and multiple reasons; storing a per-rule copy makes volume grow with total violations rather than unique failed events.

### 15.3. Raw Snapshots and Versions

At 12 GB compressed/day and 30-day retention:

\[
B_{\mathrm{raw,steady}}=
12\times30=360\text{ GB}.
\]

This is storage **at steady state with 30 days of data**, not first-month average usage starting from an empty bucket. With raw attempts, incremental corrections, multiple revisions, replicas, and backups, the storage footprint grows. Track **live, obsolete, versioned, replicated, and recoverable bytes** separately.

## 16. Retention Is More Than Storage Cost

A sample policy might specify:

| Data type | Assumed duration | Rationale |
|---|---|---|
| Detailed query plan/profile | 14 days | Performance tuning |
| Aggregate per-rule metrics | 90 days | Trends, SLA, and investigation |
| Incident evidence manifest | Per policy/audit | Explaining decisions and sources |
| Full raw snapshots | 30 days | Replay/source parity |
| Quarantine payload | 30 days or per regulation | Remediation, privacy constraints |
| Key/decision/lineage index | Per correction lifecycle | Exact dedup/restatement |
| Temporary shuffle/spill | Until job completes + recovery policy | Never retain indefinitely |
| Approved release records | Per business/legal policy | Consumer revision audit |

**Do not treat these durations as default legal advice.** Organizations must evaluate compliance, right-to-erasure obligations, privacy, expected incident discovery windows, and investigability. Shortening retention can break defect reproducibility; extending it increases cost, access surface, and sensitive-data exposure.

### 16.1. Do Not Forget Storage Amplification

Given logical evidence volume \(B\):

\[
B_{\mathrm{physical}}\approx
B\times r+
B_{\mathrm{indexes}}+
B_{\mathrm{metadata}}+
B_{\mathrm{versions}}+
B_{\mathrm{temporary}}.
\]

Storing 3 equal-sized replicas implies \(r\approx3\), though many cloud services bundle durability into the unit rate without explicit multiplication. **Do not double-count the replica factor** when converting to billing if the provider already bakes it in.

### 16.2. Tiered Retention Budgeting

A common pattern:

- **Hot:** a few days of raw + event decisions for fast queries; higher cost/GB.
- **Warm:** per-partition aggregates/quarantine refs, selective indexes; less frequent queries.
- **Cold/archive:** immutable snapshots and audit evidence with restore limits; cheaper per GB, higher restore cost/latency.

To decide whether to keep 90 days of raw data hot or cold, model **investigation probability, replay frequency, restore/egress fees, and recovery SLAs** — not just the lowest per-GB storage price.

## 17. Calculating Scan Cost Under a Hypothetical Tariff

**Illustrative assumption:** a billing component charges **5 USD/TB processed**, with **1 TB = 1,000 GB**, and in this model billed bytes equal estimated GB read.

- 12 scans: \(60.48/1000\times5=\$0.3024\) per daily run.
- One scan: \(5.04/1000\times5=\$0.0252\) per daily run.
- Difference: **0.2772 USD/run**.
- Across 30 runs: **8.316 USD** difference for that scan component.

This is a **unit-calculation example**, not pricing for PostgreSQL or any specific cloud tool. Minimum per-query charges, caching, logical-byte billing, slot pricing, or free tiers can change actual invoices substantially.

### 17.1. Calculating Compute Cost by Worker-Hours

Suppose a service — **different or the same architecture with an independent worker-hour fee** — has:

```text
workers                 = 8
price per worker-hour   = $0.40
naive observed runtime  = 30 minutes
fused observed runtime  = 12 minutes
```

\[
C_{\mathrm{worker,naive}}=
8\times0.40\times\frac{30}{60}
=\$1.60.
\]

\[
C_{\mathrm{worker,fused}}=
8\times0.40\times\frac{12}{60}
=\$0.64.
\]

This saves **0.96 USD/run** on the **worker component**. If a hypothetical tariff genuinely bills **both scan and worker-hours independently**, total variable cost is:

```text
naive   = $0.3024 + $1.6000 = $1.9024/run
fused   = $0.0252 + $0.6400 = $0.6652/run
savings = $1.2372/run
30 runs = $37.116 estimated savings
```

**Never add both components when actual pricing does not bill them separately.** The 30→12 minute runtime here is a **hypothetical benchmark result**, not derived from the 91.67% I/O reduction. If a real benchmark shows the fused query runs slower due to spills, use that measured runtime.

### 17.2. Stored Volume and Monthly Charges

Given steady-state raw 360 GB, compressed quarantine 0.72 GB, and metrics 14.75 MB, apply **tier-specific unit prices** (hot/warm/cold), request fees, backups, and restores. A simple formula is:

\[
C_{\mathrm{storage/month}}=
\sum_{\mathrm{tier}}
\mathrm{avg\ billed\ GB\!-\!month}_{tier}
\times\mathrm{price}_{tier}.
\]

**Steady 360 GB does not equal 360 GB-month in the first month starting from an empty bucket.** Compute average GB-days across the billing cycle and exact retention policy.

## 18. Break-Even Point of an Optimization

An optimization such as materialized daily profiles carries build/write cost while reducing subsequent scans.

Assume hypothetically:

```text
cost to build profile once             = $2.00
cost to read base dataset per report   = $0.30
cost to read materialized profile      = $0.02
```

Each subsequent report read against the profile saves \(0.30-0.02=0.28\) USD.

Number of reports needed to break even:

\[
n_{\mathrm{break-even}}\ge
\frac{2.00}{0.28}
\approx7.1429.
\]

Since report count is an integer, **at least 8 reports** are needed per profile while all assumptions hold.

**Never** evaluate rule v2, manifest v3, or reference v4 using a v1 materialized profile once semantics have changed. If 5% of windows per day require rebuilds due to late corrections, include recomputation/revalidation cost.

### 18.1. Materialization Introduces Stale-Data Risk

If a profile is built at 10:15 but the source delivers late events at 10:25, a dashboard queried at 10:30 could read stale numbers. The aggregate must carry:

```text
source_snapshot_id
manifest_version
rule_version
reference_version
cohort/window
as_of
finality_status
computation_run_id
metric_definition_version
checksum/evidence_ref
```

Once invalidated, **never** serve a cache hit as quality PASS; report `STALE_PROFILE`/`UNKNOWN` and recompute impacted partitions.

## 19. Ranking Optimization Options by Cost and Risk

| Measure | Benefit source | Cost / limitation | Recommended usage |
|---|---|---|---|
| Column projection | Cuts storage reads/decoding | Easy to omit rule-required fields | First choice when dependencies are explicit |
| Partition pruning | Fewer files/rows read | Partition design, skew/late data | First choice for independent windows |
| Fuse row-local rules | Avoids repeated scans/decoding | Query complexity, column union | First choice within same snapshot |
| Partial aggregates | Cuts shuffle | Must merge properly and preserve grain | Grouped metrics |
| Broadcast reference snapshot | Avoids fact shuffle | RAM, versioning, SCD overlap | When reference is small enough |
| Incremental with change log | Avoids history re-scans | State/index, correction handling | When event/version semantics exist |
| Indexed exact keys | Cuts full exact distinct cost | Index write/storage/maintenance | Uniqueness hard gate |
| HLL/approximate profiles | Low memory and fast | Statistical error | Trends, never replacing hard uniqueness |
| Sampling | Less compute if storage supports it | Misses critical rare errors, bias | Exploratory/risk-approved metrics |
| Materialized summaries | Cheap dashboard queries | Staleness/invalidation | Repeated reporting |
| Shorter retention | Smaller storage footprint | Loss of RCA/recovery evidence | Only after policy/risk review |
| Async/deferred checks | Cuts hot-path latency | Risks publishing before checking | Never for settlement hard gates |
| Compression/compaction | Fewer read bytes/requests | CPU/write cost | When read savings exceed build cost |
| Cache reuse | Avoids repeated access | Eviction, stale versions | Immutable snapshot/version |
| More workers | Can lower latency | Higher cost, skew, overhead | Driven by benchmark/SLO, not just N |

**Optimization priority is not one-size-fits-all.** With a small source and many rules, fusing pays off immediately. With huge datasets and many windows, partitioning and incremental processing dominate. For exact cross-window uniqueness, state/index maintenance often dominates cost.

## 20. PostgreSQL 15+: Building a Small Fixture to Measure the Right Grain

The following SQL snippets target an **isolated test database/schema**. They **must not run in production**, do not generate real data, and do not benchmark 100 million rows. A small fixture verifies **exact counts, manifests, retries, and key parity** before scaling the cost model to large volumes.

The fixture has:

```text
batch_id                  B01
source                   ORDER_API
tenant                   T1
window                   [10:00Z,10:10Z)
source_cutoff             10:16Z
manifest expected         12 unique (P0=6, P1=6)
raw delivery attempts     12
raw business unique       10
identical retries          2 (E003,E008)
partition observed         P0=6, P1=4
accepted unique            8
quarantined unique         2
decision coverage          10/10=100%
source receipt             10/12=83.3333%
observed error rate        2/10=20%
usable coverage            8/12=66.6667%
accepted fact keys         8
accepted fact sum          36000 VND
```

### 20.1. Source Manifest Table with Expected Partitions

```sql
CREATE TABLE dqperf_manifest (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    part_id TEXT NOT NULL,
    expected_unique BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    source_cutoff TIMESTAMPTZ NOT NULL,
    manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,part_id
    ),
    CHECK (expected_unique>=0)
);
```

### 20.2. Table Storing All Delivery Attempts

```sql
CREATE TABLE dqperf_delivery (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    delivery_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,delivery_id
    ),
    CHECK (BTRIM(event_id)<>''),
    CHECK (BTRIM(payload_fingerprint)<>'')
);
```

In this environment `event_id` is namespaced under `tenant+source`. If production uses another key, verify the source contract before writing `DISTINCT`/`GROUP BY`. `payload_fingerprint='h-E001'` is a **test label**, not an actual SHA-256 digest; production data requires a raw-bytes digest and typed-payload consistency.

### 20.3. Decisions and Accepted-Only Fact Table

```sql
CREATE TABLE dqperf_decision (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    primary_reason TEXT,
    rule_version TEXT NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,event_id
    ),
    CHECK (
      disposition IN ('ACCEPTED','QUARANTINED')
    ),
    CHECK (
      (disposition='ACCEPTED'
        AND primary_reason IS NULL)
      OR
      (disposition='QUARANTINED'
        AND primary_reason IS NOT NULL)
    )
);

CREATE TABLE dqperf_fact (
    batch_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    publication_revision BIGINT NOT NULL,
    PRIMARY KEY (
      batch_id,tenant_id,source_system,event_id
    ),
    CHECK (publication_revision>0)
);
```

**Never treat a fact-table PK as complete source verification**: missing manifest records may still exist. The fact table also requires amount/currency validation and consumer-aligned reference versions.

### 20.4. Storing Versioned Metric Rollups

```sql
CREATE TABLE dqperf_metric_result (
    run_id TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    part_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    metric_version TEXT NOT NULL,
    numerator NUMERIC(20,0),
    denominator NUMERIC(20,0),
    ratio NUMERIC(20,10),
    measurement_status TEXT NOT NULL,
    quality_status TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        run_id,batch_id,part_id,metric_id
    ),
    CHECK (
      numerator IS NULL OR numerator>=0
    ),
    CHECK (
      denominator IS NULL OR denominator>=0
    ),
    CHECK (
      measurement_status IN (
        'FINAL','UNKNOWN','EMPTY_VALID',
        'MISSING_MEASUREMENT'
      )
    ),
    CHECK (
      quality_status IN (
        'PASS','WARN','BLOCK','UNKNOWN'
      )
    )
);
```

A metric row should include `run_id, source_snapshot/manifest_ref, rule_version, as_of` or reference an **immutable run manifest**. This schema is **minimal for demonstration**; production requires full identity/tenant/source keys, append-only revisions/audit, and protection for rows already consumed downstream.

## 21. PostgreSQL: Seeding 12 Deliveries, 10 Unique Events

### 21.1. Manifest P0/P1

```sql
INSERT INTO dqperf_manifest VALUES
('B01','T1','ORDER_API','P0',6,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-B01-v1'),
('B01','T1','ORDER_API','P1',6,TRUE,TRUE,
 '2026-12-10T10:16:00Z','manifest-B01-v1');
```

### 21.2. Ten First Deliveries

```sql
INSERT INTO dqperf_delivery (
    batch_id,tenant_id,source_system,delivery_id,
    event_id,part_id,merchant_id,event_at,
    received_at,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    'B01','T1','ORDER_API',
    'D'||LPAD(i::TEXT,3,'0'),
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=6 THEN 'P0' ELSE 'P1' END,
    CASE WHEN i=10 THEN 'M_UNKNOWN'
         ELSE 'M_OK' END,
    TIMESTAMPTZ '2026-12-10T10:00:00Z'
      + i*INTERVAL '30 seconds',
    TIMESTAMPTZ '2026-12-10T10:12:00Z'
      + i*INTERVAL '1 second',
    CASE WHEN i=9 THEN -9000
         ELSE i*1000 END,
    'VND','h-E'||LPAD(i::TEXT,3,'0')
FROM GENERATE_SERIES(1,10) AS g(i);
```

P0 contains `E001..E006`; P1 contains `E007..E010`. E009 carries a negative amount per the fixture (invalid SALE), and E010 references an unmapped merchant `M_UNKNOWN` by assumption; this does not imply negative values are always invalid across all event types such as REFUND.

### 21.3. Two Benign Duplicate Deliveries

```sql
INSERT INTO dqperf_delivery (
    batch_id,tenant_id,source_system,delivery_id,
    event_id,part_id,merchant_id,event_at,
    received_at,amount_minor,currency_code,
    payload_fingerprint
)
SELECT
    batch_id,tenant_id,source_system,
    'R'||delivery_id,event_id,part_id,merchant_id,
    event_at,
    TIMESTAMPTZ '2026-12-10T10:14:00Z',
    amount_minor,currency_code,payload_fingerprint
FROM dqperf_delivery
WHERE batch_id='B01'
  AND tenant_id='T1'
  AND source_system='ORDER_API'
  AND event_id IN ('E003','E008')
  AND delivery_id LIKE 'D%';
```

All 12 deliveries have `received_at ≤ 10:16Z`. Both retries preserve event ID, partition, merchant, amount, currency, and fingerprint. No conflicting event identity exists.

### 21.4. Decisions: Eight Accepted, Two Quarantined

```sql
INSERT INTO dqperf_decision (
    batch_id,tenant_id,source_system,event_id,
    disposition,primary_reason,rule_version,
    evaluated_at
)
SELECT
    'B01','T1','ORDER_API',
    'E'||LPAD(i::TEXT,3,'0'),
    CASE WHEN i<=8
         THEN 'ACCEPTED'
         ELSE 'QUARANTINED' END,
    CASE
      WHEN i=9 THEN 'INVALID_SALE_AMOUNT'
      WHEN i=10 THEN 'UNKNOWN_MERCHANT_REFERENCE'
      ELSE NULL
    END,
    'dq-orders-v1',
    TIMESTAMPTZ '2026-12-10T10:17:00Z'
FROM GENERATE_SERIES(1,10) AS g(i);
```

### 21.5. Eight Accepted-Only Fact Rows

```sql
WITH unique_delivery AS (
    SELECT DISTINCT ON (
      batch_id,tenant_id,source_system,event_id
    )
      batch_id,tenant_id,source_system,event_id,
      amount_minor,currency_code
    FROM dqperf_delivery
    WHERE batch_id='B01'
    ORDER BY
      batch_id,tenant_id,source_system,event_id,
      received_at,delivery_id
)
INSERT INTO dqperf_fact (
    batch_id,tenant_id,source_system,event_id,
    amount_minor,currency_code,publication_revision
)
SELECT
    r.batch_id,r.tenant_id,r.source_system,r.event_id,
    r.amount_minor,r.currency_code,1
FROM unique_delivery r
JOIN dqperf_decision d
  ON d.batch_id=r.batch_id
 AND d.tenant_id=r.tenant_id
 AND d.source_system=r.source_system
 AND d.event_id=r.event_id
WHERE d.disposition='ACCEPTED';
```

**Precondition before `DISTINCT ON` in production:** verify same-ID attempts have identical payloads; conflicts must BLOCK under the source contract rather than picking the first row. The fixture guarantees identical retries by convention. The fact table is a **test candidate**, not proof that output passed a real publication gate.

## 22. SQL: Measuring Identity Conflicts and Per-Partition Completeness

### 22.1. Counting Unique Business Keys in One Pass

```sql
WITH keyed AS MATERIALIZED (
  SELECT
    event_id,
    MIN(part_id) AS part_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT part_id) AS partition_versions,
    COUNT(DISTINCT payload_fingerprint)
      AS fingerprint_versions,
    COUNT(DISTINCT (
      merchant_id,event_at,amount_minor,currency_code
    )) AS typed_versions
  FROM dqperf_delivery
  WHERE batch_id='B01'
    AND tenant_id='T1'
    AND source_system='ORDER_API'
    AND received_at<=
      TIMESTAMPTZ '2026-12-10T10:16:00Z'
  GROUP BY event_id
)
SELECT
  COUNT(*) AS unique_events,
  SUM(attempts) AS delivery_attempts,
  SUM(attempts-1) AS extra_attempts,
  COUNT(*) FILTER (
    WHERE partition_versions>1
       OR fingerprint_versions>1
       OR typed_versions>1
  ) AS conflicting_ids
FROM keyed;
```

Expected:

```text
unique_events      = 10
delivery_attempts  = 12
extra_attempts     = 2
conflicting_ids    = 0
```

**Cost implication:** `GROUP BY event_id` must hold or sort keys; `MATERIALIZED` in PostgreSQL 15 forces `keyed` to be computed once inside this query, though it **does not** automatically make external rules reuse it. `COUNT(DISTINCT composite)` can be costlier than `MIN/MAX` because it needs distinct aggregation. If `keyed` must be persisted across downstream stages, evaluate materialization/index cost and versioning/finality.

### 22.2. Joining Against All Manifest-Expected Partitions

```sql
WITH keyed AS (
  SELECT
    event_id,MIN(part_id) AS part_id,
    COUNT(DISTINCT part_id) AS partition_versions,
    COUNT(DISTINCT payload_fingerprint) AS hashes
  FROM dqperf_delivery
  WHERE batch_id='B01'
    AND tenant_id='T1'
    AND source_system='ORDER_API'
    AND received_at<=
      TIMESTAMPTZ '2026-12-10T10:16:00Z'
  GROUP BY event_id
),
counted AS (
  SELECT
    part_id,COUNT(*) AS observed_unique,
    COUNT(*) FILTER (
      WHERE partition_versions>1 OR hashes>1
    ) AS conflicting_ids
  FROM keyed
  GROUP BY part_id
)
SELECT
  m.part_id,m.expected_unique,
  COALESCE(c.observed_unique,0) AS observed_unique,
  m.expected_unique-COALESCE(c.observed_unique,0)
    AS missing_unique_count,
  ROUND(
    COALESCE(c.observed_unique,0)::NUMERIC
    / NULLIF(m.expected_unique,0),6
  ) AS receipt_ratio,
  COALESCE(c.conflicting_ids,0) AS conflicts,
  CASE
    WHEN NOT m.manifest_closed OR NOT m.manifest_verified
      THEN 'UNKNOWN_MANIFEST'
    WHEN COALESCE(c.conflicting_ids,0)>0
      THEN 'BLOCK_IDENTITY_CONFLICT'
    WHEN COALESCE(c.observed_unique,0)<>m.expected_unique
      THEN 'BLOCK_SOURCE_GAP_OR_EXTRA'
    ELSE 'PASS_SOURCE_PARTITION'
  END AS gate
FROM dqperf_manifest m
LEFT JOIN counted c ON c.part_id=m.part_id
WHERE m.batch_id='B01'
  AND m.tenant_id='T1'
  AND m.source_system='ORDER_API'
ORDER BY m.part_id;
```

Output:

```text
P0  expected=6 observed=6 missing=0
    receipt=1.000000 PASS_SOURCE_PARTITION
P1  expected=6 observed=4 missing=2
    receipt=0.666667 BLOCK_SOURCE_GAP_OR_EXTRA
```

**Never infer the event IDs of the two missing records** if the manifest only holds counts. Also check for **unexpected observed partitions** missing from the manifest: a `LEFT JOIN` starting from the manifest will not surface them. Production must guarantee a complete inventory and two-way reconciliation.

### 22.3. Finding Partitions Absent from the Manifest

```sql
WITH observed_parts AS (
    SELECT DISTINCT part_id
    FROM dqperf_delivery
    WHERE batch_id='B01'
      AND tenant_id='T1'
      AND source_system='ORDER_API'
)
SELECT o.part_id AS unexpected_part
FROM observed_parts o
LEFT JOIN dqperf_manifest m
  ON m.batch_id='B01'
 AND m.tenant_id='T1'
 AND m.source_system='ORDER_API'
 AND m.part_id=o.part_id
WHERE m.part_id IS NULL;
```

The fixture returns no rows. If unexpected partitions appear, **BLOCK and triage the source partition contract** rather than ignoring them to save scan bytes.

## 23. SQL: Fusing Rule-Local Metrics and Key Decision Coverage

### 23.1. Combining Checks Over One Deduplicated Snapshot

```sql
WITH unique_raw AS MATERIALIZED (
    SELECT DISTINCT ON (
      batch_id,tenant_id,source_system,event_id
    )
      event_id,part_id,merchant_id,event_at,
      amount_minor,currency_code
    FROM dqperf_delivery
    WHERE batch_id='B01'
      AND tenant_id='T1'
      AND source_system='ORDER_API'
    ORDER BY
      batch_id,tenant_id,source_system,event_id,
      received_at,delivery_id
)
SELECT
    part_id,
    COUNT(*) AS unique_raw,
    COUNT(*) FILTER (
      WHERE event_id IS NULL
    ) AS null_event_ids,
    COUNT(*) FILTER (
      WHERE amount_minor<=0
    ) AS nonpositive_sale_amount,
    COUNT(*) FILTER (
      WHERE merchant_id='M_UNKNOWN'
    ) AS unknown_merchant_stub,
    COUNT(*) FILTER (
      WHERE currency_code<>'VND'
    ) AS unexpected_currency,
    COUNT(*) FILTER (
      WHERE event_at<
          TIMESTAMPTZ '2026-12-10T10:00:00Z'
         OR event_at>=
          TIMESTAMPTZ '2026-12-10T10:10:00Z'
    ) AS outside_window
FROM unique_raw
GROUP BY part_id
ORDER BY part_id;
```

Expected: P0 has **6 unique**, P1 has **4 unique**, and P1 has `nonpositive_sale_amount=1` and `unknown_merchant_stub=1`. Checks on the same source snapshot execute in **one aggregate query**, but **before deduplication you must verify payload conflicts** as in Section 22.1.

**Important:** `merchant_id='M_UNKNOWN'` is strictly an **illustrative fixture rule**. In a real system, merchant validity is determined against a **pinned reference snapshot and effective time**, not a string literal.

### 23.2. Reconciling Raw→Decisions Key Set

```sql
WITH raw_keys AS (
    SELECT DISTINCT
      tenant_id,source_system,event_id
    FROM dqperf_delivery
    WHERE batch_id='B01'
),
decisions AS (
    SELECT tenant_id,source_system,event_id
    FROM dqperf_decision
    WHERE batch_id='B01'
),
diff AS (
    SELECT
      CASE
        WHEN r.event_id IS NULL THEN 'DECISION_WITHOUT_RAW'
        WHEN d.event_id IS NULL THEN 'RAW_WITHOUT_DECISION'
        ELSE 'MATCH'
      END AS reason
    FROM raw_keys r FULL OUTER JOIN decisions d
      ON r.tenant_id=d.tenant_id
     AND r.source_system=d.source_system
     AND r.event_id=d.event_id
)
SELECT reason,COUNT(*) AS keys
FROM diff
GROUP BY reason
ORDER BY reason;
```

Expected `MATCH=10`, with zero missing or extra decisions.

### 23.3. Quarantine and Acceptance Rates

```sql
SELECT
  COUNT(*) AS assessed_unique,
  COUNT(*) FILTER (
    WHERE disposition='ACCEPTED'
  ) AS accepted_unique,
  COUNT(*) FILTER (
    WHERE disposition='QUARANTINED'
  ) AS quarantined_unique,
  ROUND(
    COUNT(*) FILTER (
      WHERE disposition='QUARANTINED'
    )::NUMERIC / NULLIF(COUNT(*),0),6
  ) AS quarantine_rate
FROM dqperf_decision
WHERE batch_id='B01'
  AND tenant_id='T1'
  AND source_system='ORDER_API';
```

Expected `10 assessed, 8 accepted, 2 quarantined, 0.200000 rate`. The two records not yet received from the source according to the manifest are **not** included in the denominator of the observed quarantine rate.

## 24. SQL: Exact Accepted→Fact Key/Value Parity

```sql
WITH raw_unique AS (
    SELECT DISTINCT ON (
      batch_id,tenant_id,source_system,event_id
    )
      batch_id,tenant_id,source_system,event_id,
      amount_minor,currency_code
    FROM dqperf_delivery
    WHERE batch_id='B01'
    ORDER BY
      batch_id,tenant_id,source_system,event_id,
      received_at,delivery_id
),
accepted AS (
    SELECT r.tenant_id,r.source_system,r.event_id,
           r.amount_minor,r.currency_code
    FROM raw_unique r
    JOIN dqperf_decision d
      ON d.batch_id=r.batch_id
     AND d.tenant_id=r.tenant_id
     AND d.source_system=r.source_system
     AND d.event_id=r.event_id
    WHERE d.disposition='ACCEPTED'
),
facts AS (
    SELECT tenant_id,source_system,event_id,
           amount_minor,currency_code
    FROM dqperf_fact WHERE batch_id='B01'
),
comparison AS (
    SELECT
      CASE
        WHEN a.event_id IS NULL
          THEN 'EXTRA_FACT_KEY'
        WHEN f.event_id IS NULL
          THEN 'MISSING_FACT_KEY'
        WHEN a.amount_minor IS DISTINCT FROM f.amount_minor
          OR a.currency_code IS DISTINCT FROM f.currency_code
          THEN 'VALUE_MISMATCH'
        ELSE 'MATCH'
      END AS parity
    FROM accepted a FULL OUTER JOIN facts f
      ON a.tenant_id=f.tenant_id
     AND a.source_system=f.source_system
     AND a.event_id=f.event_id
)
SELECT parity,COUNT(*) AS keys
FROM comparison GROUP BY parity
ORDER BY parity;
```

Expected **MATCH=8** with no other reasons.

### 24.1. A Simple Count Can Miss Bugs

If accepted has `E001..E008` and fact has `E002..E009`, both tables have 8 rows. `COUNT` matches, yet `E001` is missing and `E009` is extra. A **`FULL OUTER JOIN`** checking amounts and currencies catches this defect, even though it costs more than `COUNT(*)`.

**This is a mandatory cost for hard-integrity use cases.** Never substitute HLL/cardinality estimates or aggregate checksums when per-key parity must be proven.

## 25. SQL: Materializing Metrics with Identity and Idempotency

### 25.1. Aggregating by Reconciled Partition

```sql
WITH keyed AS MATERIALIZED (
  SELECT
    event_id,MIN(part_id) AS part_id,
    COUNT(DISTINCT part_id) AS part_versions,
    COUNT(DISTINCT payload_fingerprint) AS hash_versions
  FROM dqperf_delivery
  WHERE batch_id='B01'
    AND tenant_id='T1'
    AND source_system='ORDER_API'
    AND received_at<=
      TIMESTAMPTZ '2026-12-10T10:16:00Z'
  GROUP BY event_id
),
observed AS (
  SELECT
    part_id,COUNT(*) AS observed_unique,
    COUNT(*) FILTER (
      WHERE part_versions>1 OR hash_versions>1
    ) AS conflicts
  FROM keyed
  GROUP BY part_id
)
INSERT INTO dqperf_metric_result (
  run_id,batch_id,part_id,metric_id,metric_version,
  numerator,denominator,ratio,
  measurement_status,quality_status,evidence_ref,
  observed_at
)
SELECT
  'dq-run-B01-policy-v1',
  m.batch_id,m.part_id,'source.receipt_coverage','v1',
  COALESCE(o.observed_unique,0),
  m.expected_unique,
  COALESCE(o.observed_unique,0)::NUMERIC
    / NULLIF(m.expected_unique,0),
  CASE
    WHEN NOT m.manifest_closed
      OR NOT m.manifest_verified
      OR m.expected_unique=0
      THEN 'UNKNOWN'
    ELSE 'FINAL'
  END,
  CASE
    WHEN NOT m.manifest_closed
      OR NOT m.manifest_verified
      OR m.expected_unique=0
      THEN 'UNKNOWN'
    WHEN COALESCE(o.conflicts,0)>0
      OR COALESCE(o.observed_unique,0)
         <>m.expected_unique
      THEN 'BLOCK'
    ELSE 'PASS'
  END,
  m.manifest_ref,
  TIMESTAMPTZ '2026-12-10T10:16:00Z'
FROM dqperf_manifest m
LEFT JOIN observed o ON o.part_id=m.part_id
WHERE m.batch_id='B01'
  AND m.tenant_id='T1'
  AND m.source_system='ORDER_API'
ON CONFLICT (
  run_id,batch_id,part_id,metric_id
) DO NOTHING;
```

Expected two metric rows:

```text
P0  numerator=6  denominator=6  ratio=1.000000  PASS
P1  numerator=4  denominator=6  ratio=0.666667  BLOCK
```

**`ON CONFLICT DO NOTHING` only prevents duplicate inserts for the same `run_id`**; it does not prove "same run ID, same bytes." Production must **compare checksums/evidence/policy** on conflict to detect `RUN_ID_REUSED_WITH_DIFFERENT_EVIDENCE`. Never `UPDATE` historical metrics already consumed downstream.

### 25.2. Store Minimal Yet Reproducible Evidence

A metric row should hold **metric/value/denominator/status** plus an **immutable reference** to the run manifest (source snapshot, code digest, rule version, reference snapshot, execution start/end). There is no need to copy 100 million raw events into every metric row.

**Never discard all per-event decisions/quarantine records if replay policy needs them.** A 98% metric alone cannot identify which event IDs need remediation.

## 26. PostgreSQL: Measuring Actual Plans Instead of Trusting Estimated Costs

### 26.1. Using `EXPLAIN` Safely

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS,
    VERBOSE,
    SETTINGS
)
SELECT
    part_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT event_id) AS distinct_events
FROM dqperf_delivery
WHERE batch_id='B01'
  AND tenant_id='T1'
  AND source_system='ORDER_API'
GROUP BY part_id;
```

**`ANALYZE` actually executes the SQL statement**, so use it only on **safe `SELECT` queries** in examples. Never run `EXPLAIN ANALYZE DELETE/UPDATE/INSERT` in production thinking it only reads the plan; DML still mutates data. On very large tables, `EXPLAIN ANALYZE` also adds overhead and load, requiring an isolated environment or approved maintenance window.

### 26.2. What to Read from a Plan?

| Field / signal | Question to ask |
|---|---|
| Seq Scan / Index Scan | Did it read the whole table or only the target slice? |
| Actual rows vs estimated rows | Did the optimizer understand cardinality or misestimate? |
| Buffers shared hit/read/dirtied | Were there cache hits, physical page reads, or writes? |
| Temp read/write | Did sorts/hashes spill to disk? |
| Sort Method / Hash Batches | Is there memory pressure? |
| Execution Time | How long did the backend spend running the query? |
| Planning Time | Is planning cost significant with many files/partitions? |
| Parallel workers | Did parallelism actually engage? |
| Loops | Did a nested loop iterate excessively? |
| Partition Pruning | Were irrelevant partitions eliminated? |
| I/O timing (if enabled) | Read/write latency waiting on storage |
| Settings | How `work_mem`/parallelism shaped the plan |

**PostgreSQL `BUFFERS` reports relation/cache/temp block counts**, not **cloud bytes billed**. A cache hit does not mean the data cost nothing to store or warm up. `EXPLAIN` on a 10-event fixture verifies logic; never linearly extrapolate a few milliseconds to 100 million events while ignoring skew, shuffles, and memory pressure.

### 26.3. Does an Index Help Right Away?

An example index matching batch/event lookups:

```sql
CREATE INDEX dqperf_delivery_batch_event_idx
ON dqperf_delivery (
    batch_id,tenant_id,source_system,event_id
);
```

However, indexes add **storage overhead and write amplification**; for a full scan over a large batch, the planner may still prefer a sequential scan. If filters target time ranges, an index or partition on `received_at` may merit evaluation; **judge via actual measured `EXPLAIN` plans**. Never create every conceivable index and call it optimization.

### 26.4. The Fixture Table Is Not Natively Partitioned

`dqperf_delivery.part_id` is an illustrative column. `WHERE part_id='P1'` on this table **does not mean the engine performed partition pruning**. Production may adopt declarative partitioning or suitable sorted/object layouts, always weighing index/partition overhead and source snapshot/effective rules.

## 27. SQL: Computing the Byte and Budget Model with `NUMERIC`

### 27.1. Computing Raw→Compressed→Scan and Savings

```sql
WITH inputs AS (
  SELECT
    100000000::NUMERIC AS n_events,
    480::NUMERIC AS logical_bytes_per_event,
    0.25::NUMERIC AS compression_ratio,
    0.35::NUMERIC AS projected_column_share,
    1.20::NUMERIC AS read_amplification,
    12::NUMERIC AS independent_scans,
    1::NUMERIC AS fused_scans,
    24::NUMERIC AS hourly_partitions,
    5::NUMERIC AS hypothetical_usd_per_tb
),
bytes AS (
  SELECT
    i.*,
    n_events*logical_bytes_per_event/1e9
      AS raw_logical_gb,
    n_events*logical_bytes_per_event
      *compression_ratio/1e9
      AS compressed_gb,
    n_events*logical_bytes_per_event
      *compression_ratio*projected_column_share
      *read_amplification/1e9
      AS read_gb_per_full_scan
  FROM inputs i
)
SELECT
  raw_logical_gb,
  compressed_gb,
  read_gb_per_full_scan,
  read_gb_per_full_scan*independent_scans
    AS naive_read_gb,
  read_gb_per_full_scan*fused_scans
    AS fused_read_gb,
  read_gb_per_full_scan/hourly_partitions
    AS hourly_incremental_read_gb,
  ROUND(
    (1-fused_scans/independent_scans)*100,4
  ) AS estimated_reduction_pct,
  ROUND(
    read_gb_per_full_scan*independent_scans
      /1000*hypothetical_usd_per_tb,6
  ) AS naive_scan_usd,
  ROUND(
    read_gb_per_full_scan*fused_scans
      /1000*hypothetical_usd_per_tb,6
  ) AS fused_scan_usd
FROM bytes;
```

Expected: `48, 12, 5.04, 60.48, 5.04, 0.21 GB`; scan bill `0.3024 / 0.0252 USD`. This is a **data-model query**, not a direct measurement of database bytes or real billing.

### 27.2. Computing Metric and Quarantine Footprints

```sql
WITH p AS (
  SELECT
    100000000::NUMERIC AS unique_per_day,
    480::NUMERIC AS raw_bytes_per_event,
    0.25::NUMERIC AS compression_ratio,
    0.002::NUMERIC AS quarantine_rate,
    20::NUMERIC AS rule_count,
    24::NUMERIC AS partitions_per_day,
    30::NUMERIC AS retained_days,
    1024::NUMERIC AS metric_bytes_per_row
)
SELECT
    unique_per_day*quarantine_rate
      AS quarantined_events_per_day,
    unique_per_day*quarantine_rate
      *raw_bytes_per_event/1e6
      AS quarantine_logical_mb_per_day,
    unique_per_day*quarantine_rate
      *raw_bytes_per_event*compression_ratio/1e6
      AS quarantine_compressed_mb_per_day,
    unique_per_day*quarantine_rate
      *raw_bytes_per_event*compression_ratio
      *retained_days/1e9
      AS quarantine_compressed_gb_30d,
    unique_per_day*raw_bytes_per_event
      *compression_ratio*retained_days/1e9
      AS raw_compressed_gb_30d,
    rule_count*partitions_per_day*retained_days
      AS metric_rows_30d,
    rule_count*partitions_per_day*retained_days
      *metric_bytes_per_row AS metric_bytes_30d,
    rule_count*partitions_per_day*retained_days
      *metric_bytes_per_row/1048576
      AS metric_mib_30d
FROM p;
```

Expected `200000, 96MB, 24MB, 0.72GB, 360GB, 14400, 14745600B, 14.0625MiB`. **Never assume 1 KiB/row is the physical size** when metrics include long JSON payloads, hash lists, or replicas.

## 28. Java 17+: Estimator with Units and Assertions

The Java 17 example below does not call cloud pricing APIs or touch production data. It computes the hypothetical model using `BigDecimal`/`BigInteger`, rejects invalid inputs, and asserts the core outputs.

- **GB/TB use decimal units**.
- Metrics use **binary KiB/MiB**.
- Scan and worker fees are summed only when **the hypothetical rate card truly bills both separately**.
- Quarantine is measured at the **unique-event** grain, not per rule-violation occurrence.
- Job durations of 30 and 12 minutes are **benchmark assumptions**, not automatic consequences of fewer scans.

```java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.math.MathContext;
import java.util.Objects;

public final class DataQualityCostEstimator {
    private static final MathContext MC =
        MathContext.DECIMAL64;
    private static final BigDecimal GB =
        new BigDecimal("1000000000");
    private static final BigDecimal TB_GB =
        new BigDecimal("1000");
    private static final BigDecimal MIB =
        new BigDecimal("1048576");
    private static final BigDecimal SIXTY =
        new BigDecimal("60");

    record Inputs(
        BigInteger eventsPerDay,
        long logicalBytesPerEvent,
        BigDecimal compressionRatio,
        BigDecimal projectedShare,
        BigDecimal readAmplification,
        int independentScans,
        int fusedScans,
        int hourlyPartitions,
        BigDecimal quarantineShare,
        int metricRules,
        long metricBytesPerRow,
        int retentionDays,
        BigDecimal hypotheticalScanUsdPerTB,
        int workers,
        BigDecimal workerUsdPerHour,
        int naiveMinutes,
        int fusedMinutes
    ) {}

    record Estimate(
        BigDecimal logicalGB,
        BigDecimal compressedGB,
        BigDecimal readGBPerScan,
        BigDecimal naiveReadGB,
        BigDecimal fusedReadGB,
        BigDecimal hourlyReadGB,
        BigDecimal reductionPct,
        BigDecimal naiveScanUSD,
        BigDecimal fusedScanUSD,
        BigDecimal naiveWorkerUSD,
        BigDecimal fusedWorkerUSD,
        BigDecimal rawRetentionGB,
        BigDecimal quarantineRetentionGB,
        BigInteger metricRows,
        BigDecimal metricBytes,
        BigDecimal metricMiB
    ) {}

    static BigDecimal bd(long value) {
        return BigDecimal.valueOf(value);
    }

    static void require(
        boolean condition,String message
    ) {
        if (!condition)
            throw new IllegalArgumentException(message);
    }

    static void validate(Inputs i) {
        require(i.eventsPerDay().signum()>0,
            "eventsPerDay must be > 0");
        require(i.logicalBytesPerEvent()>0,
            "bytes/event must be > 0");
        require(i.compressionRatio().signum()>0
            && i.compressionRatio().compareTo(
                BigDecimal.ONE)<=0,
            "compressionRatio must be in (0,1]");
        require(i.projectedShare().signum()>0
            && i.projectedShare().compareTo(
                BigDecimal.ONE)<=0,
            "projectedShare must be in (0,1]");
        require(i.readAmplification().compareTo(
            BigDecimal.ONE)>=0,
            "readAmplification >= 1");
        require(i.independentScans()>0
            && i.fusedScans()>0
            && i.fusedScans()<=i.independentScans(),
            "scan counts invalid");
        require(i.hourlyPartitions()>0
            && i.metricRules()>0
            && i.metricBytesPerRow()>0
            && i.retentionDays()>0,
            "partitions/rules/retention invalid");
        require(i.quarantineShare().signum()>=0
            && i.quarantineShare().compareTo(
                BigDecimal.ONE)<=0,
            "quarantine share must be in [0,1]");
        require(i.hypotheticalScanUsdPerTB().signum()>=0,
            "scan price cannot be negative");
        require(i.workers()>0
            && i.workerUsdPerHour().signum()>=0
            && i.naiveMinutes()>=0
            && i.fusedMinutes()>=0,
            "worker price/duration invalid");
    }

    static Estimate calculate(Inputs i) {
        validate(i);
        BigDecimal n=new BigDecimal(i.eventsPerDay());
        BigDecimal rawBytes=n.multiply(
            bd(i.logicalBytesPerEvent()),MC
        );
        BigDecimal compressedBytes=rawBytes.multiply(
            i.compressionRatio(),MC
        );
        BigDecimal logicalGB=rawBytes.divide(GB,MC);
        BigDecimal compressedGB=compressedBytes.divide(
            GB,MC
        );
        BigDecimal readGB=compressedBytes.multiply(
            i.projectedShare(),MC
        ).multiply(
            i.readAmplification(),MC
        ).divide(GB,MC);

        BigDecimal naiveGB=readGB.multiply(
            bd(i.independentScans()),MC
        );
        BigDecimal fusedGB=readGB.multiply(
            bd(i.fusedScans()),MC
        );
        BigDecimal hourlyGB=readGB.divide(
            bd(i.hourlyPartitions()),MC
        );
        BigDecimal reductionPct=BigDecimal.ONE.subtract(
            fusedGB.divide(naiveGB,MC)
        ).multiply(new BigDecimal("100"),MC);

        BigDecimal naiveScanUSD=naiveGB.divide(
            TB_GB,MC
        ).multiply(i.hypotheticalScanUsdPerTB(),MC);
        BigDecimal fusedScanUSD=fusedGB.divide(
            TB_GB,MC
        ).multiply(i.hypotheticalScanUsdPerTB(),MC);

        BigDecimal naiveWorkerUSD=bd(i.workers()).multiply(
            i.workerUsdPerHour(),MC
        ).multiply(bd(i.naiveMinutes()),MC).divide(
            SIXTY,MC
        );
        BigDecimal fusedWorkerUSD=bd(i.workers()).multiply(
            i.workerUsdPerHour(),MC
        ).multiply(bd(i.fusedMinutes()),MC).divide(
            SIXTY,MC
        );

        BigDecimal days=bd(i.retentionDays());
        BigDecimal rawRetention=compressedGB.multiply(
            days,MC
        );
        BigDecimal quarantineRetention=compressedGB.multiply(
            i.quarantineShare(),MC
        ).multiply(days,MC);

        BigInteger metricRows=BigInteger.valueOf(
            i.metricRules()
        ).multiply(BigInteger.valueOf(
            i.hourlyPartitions()
        )).multiply(BigInteger.valueOf(
            i.retentionDays()
        ));
        BigDecimal metricBytes=new BigDecimal(
            metricRows
        ).multiply(bd(i.metricBytesPerRow()),MC);
        BigDecimal metricMiB=metricBytes.divide(
            MIB,MC
        );

        return new Estimate(
            logicalGB,compressedGB,readGB,
            naiveGB,fusedGB,hourlyGB,reductionPct,
            naiveScanUSD,fusedScanUSD,
            naiveWorkerUSD,fusedWorkerUSD,
            rawRetention,quarantineRetention,
            metricRows,metricBytes,metricMiB
        );
    }

    static void equalDecimal(
        BigDecimal actual,String expected,String label
    ) {
        if (actual.compareTo(
            new BigDecimal(expected))!=0)
            throw new AssertionError(
                label+" expected="+expected+
                " actual="+actual
            );
    }

    static void ensure(
        boolean condition,String label
    ) {
        if (!condition)
            throw new AssertionError(label);
    }

    public static void main(String[] args) {
        Inputs input=new Inputs(
            new BigInteger("100000000"),
            480,
            new BigDecimal("0.25"),
            new BigDecimal("0.35"),
            new BigDecimal("1.20"),
            12,1,24,
            new BigDecimal("0.002"),
            20,1024,30,
            new BigDecimal("5"),
            8,new BigDecimal("0.40"),
            30,12
        );

        Estimate x=calculate(input);

        equalDecimal(x.logicalGB(),"48",
            "raw logical GB");
        equalDecimal(x.compressedGB(),"12",
            "compressed GB");
        equalDecimal(x.readGBPerScan(),"5.04",
            "single physical scan GB");
        equalDecimal(x.naiveReadGB(),"60.48",
            "12 scans GB");
        equalDecimal(x.fusedReadGB(),"5.04",
            "fused scan GB");
        equalDecimal(x.hourlyReadGB(),"0.21",
            "hourly incremental GB");

        equalDecimal(x.naiveScanUSD(),"0.3024",
            "scan pricing naive");
        equalDecimal(x.fusedScanUSD(),"0.0252",
            "scan pricing fused");
        equalDecimal(x.naiveWorkerUSD(),"1.6",
            "naive worker cost");
        equalDecimal(x.fusedWorkerUSD(),"0.64",
            "fused worker cost");

        equalDecimal(x.rawRetentionGB(),"360",
            "raw 30-day retention GB");
        equalDecimal(x.quarantineRetentionGB(),"0.72",
            "quarantine 30-day retention GB");
        ensure(x.metricRows().equals(
            BigInteger.valueOf(14400)),
            "metric rows 14400");
        equalDecimal(x.metricBytes(),"14745600",
            "metric bytes");
        equalDecimal(x.metricMiB(),"14.0625",
            "metric MiB");

        BigDecimal totalNaive=x.naiveScanUSD().add(
            x.naiveWorkerUSD()
        );
        BigDecimal totalFused=x.fusedScanUSD().add(
            x.fusedWorkerUSD()
        );
        equalDecimal(totalNaive,"1.9024",
            "illustrative combined cost naive");
        equalDecimal(totalFused,"0.6652",
            "illustrative combined cost fused");

        // Sensitivity: doubling the rule scans
        // doubles the naive scan volume, not the fused one.
        Inputs moreRules=new Inputs(
            input.eventsPerDay(),
            input.logicalBytesPerEvent(),
            input.compressionRatio(),
            input.projectedShare(),
            input.readAmplification(),
            24,1,input.hourlyPartitions(),
            input.quarantineShare(),
            input.metricRules(),
            input.metricBytesPerRow(),
            input.retentionDays(),
            input.hypotheticalScanUsdPerTB(),
            input.workers(),
            input.workerUsdPerHour(),
            input.naiveMinutes(),
            input.fusedMinutes()
        );
        Estimate y=calculate(moreRules);
        equalDecimal(y.naiveReadGB(),"120.96",
            "24 independent scans");
        equalDecimal(y.fusedReadGB(),"5.04",
            "one fused scan");

        System.out.println(
            "READ: naive "+x.naiveReadGB()+
            " GB, fused "+x.fusedReadGB()+" GB"
        );
        System.out.println(
            "SCAN: $"+x.naiveScanUSD()+
            " vs $"+x.fusedScanUSD()
        );
        System.out.println(
            "WORKER: $"+x.naiveWorkerUSD()+
            " vs $"+x.fusedWorkerUSD()
        );
        System.out.println(
            "STORAGE: raw30d "+x.rawRetentionGB()+
            " GB; quarantine30d "+
            x.quarantineRetentionGB()+" GB"
        );
        System.out.println(
            "METRICS: "+x.metricRows()+
            " records, "+x.metricMiB()+" MiB"
        );
        System.out.println(
            "PASS: arithmetic, units, inputs, "
            + "sensitivity and retention"
        );
    }
}
```

### 28.1. Limitations of the Java Model

1. Does not predict **runtime** from scan count; worker-minutes are hypothetical inputs that must be measured empirically.
2. Compression ratio, projection share, and read amplification are constants; real values depend on **schema mix, row groups, codecs, query plans, caching, and distribution**.
3. Data of **100 million unique events** differs from landing attempts; if raw logs contain retries, model them separately.
4. Assumes quarantine compresses at the same ratio as the source; production quarantine may carry larger payloads/error metadata.
5. The 1 KiB metric row is a logical estimate, excluding indexes and replication.
6. Scan fees and worker-hour fees **are not necessarily additive** in real services.
7. Does not capture **network shuffle, spill, cross-region egress, checkpoints, retries, or ingestion writes**.
8. `MathContext.DECIMAL64` serves model calculations; official financial reporting should apply approved precision/rounding policy.
9. Inputs omit data versions; a production tool must store dataset/partition/rule/run versions and measurement evidence.
10. Model outputs must be compared against **observed resource telemetry** and recalibrated; they never replace benchmarks.

## 29. Real Measurement and Error Calibration

A benchmark cycle can include:

1. **Define workload:** rule list, source window, grain, source manifest, expected partitions, and consumer purpose.
2. **Pin data:** snapshot ID, schema/reference/rule versions, physical file layout, and cache state.
3. **Run baseline:** independent scans in the same execution environment; record counts, retries, and cost.
4. **Run optimized:** fusion, partition pruning, broadcast/cache, or stateful incremental execution.
5. **Verify correctness:** exact key/value/rule outcomes and consumer readiness **remain unchanged**.
6. **Measure I/O:** bytes read, remote requests, hit/read buffers, and decompressed bytes if exposed.
7. **Measure CPU:** worker CPU-seconds, wall-clock time, core utilization, and UDF/regex cost.
8. **Measure shuffle/memory:** bytes exchanged, skew, peak memory, and spill bytes.
9. **Measure writes:** metric/quarantine/fact/evidence bytes and output row counts.
10. **Measure latency:** p50/p95/p99 job duration, time-to-detect, and publish cutoff margin.
11. **Measure failures:** retries, OOMs, timeouts, missing measurements, and recovery cost.
12. **Test across cohorts:** normal, high-load, late arrivals, bad-data spikes, and schema/reference changes.
13. **Estimate billing:** apply actual rate cards, currencies, and billing units, eliminating double counting.
14. **Set guardrails:** if cost drops while completeness, hard gates, or latency fail, reject the optimization.

### 29.1. Building a Benchmark Comparison Table

| Metric | Assumed naive | Assumed fused | Must verify |
|---|---:|---:|---|
| Full-scan data read | 60.48 GB | 5.04 GB | Measure actual read I/O |
| Job wall time | 30 minutes | 12 minutes | Assumed, not derived from GB |
| Worker-hour cost | \$1.60 | \$0.64 | Only if billed by worker-hour |
| Scan-usage cost | \$0.3024 | \$0.0252 | Only if billed by these bytes |
| Exact source key coverage | 100% checked scope | **Unchanged** | Manifest/key identity |
| Accepted→fact key diff | 0 | **Must remain 0** | Full outer parity |
| Rule reason distribution | Baseline | **Unchanged** | Per rule version/cohort |
| Alert detection latency | Baseline | Within SLO | Missing/critical cases |
| Memory peak / spill | Measure live | Measure live | Never extrapolate by read ratio |

**Success criterion:** reduce cost **while** keeping decision parity, coverage, hard gates, and timeliness within approved bounds.

## 30. Painful Incidents: Over-Optimization Dropping Errors

### 30.1. Dropping Exact Uniqueness Because HLL Was "Lighter"

A dataset had a few critical duplicate transactions. HLL returned an estimate close to expected, the query ran fast, and the dashboard stayed green. Settlement double-paid.

**Lesson:** HLL is strictly for trends/profiling; exact uniqueness and **idempotent storage/business grain** are mandatory at critical boundaries.

### 30.2. Scanning Only the New Partition and Missing Late Corrections

A correction arrived two days late, altering an amount or an SCD valid-time reference. The incremental job inspected only today's partition, leaving historical facts wrong undetected.

**Lesson:** A change log and dependency tracker must bring impacted historical windows into revalidation and restatement.

### 30.3. 1% Sampling for Privacy Rules

Out of 100 million events, 10 had cross-tenant leaks; under the simple model, a 1% sample had roughly a **90.44% chance of missing all of them**. The query was cheap, but the risk was unacceptable.

**Lesson:** Hard privacy and access checks must be enforced via permissions, keys, and policy across the entire boundary — never sampled profiling alone.

### 30.4. Storing Only Aggregate Metrics and Deleting Error Evidence

A metric reported `invalid_amount_count=200000`, yet raw retention had expired and no event keys or rule versions remained. Remediation or classification proof became impossible.

**Lesson:** Compact metric storage must be paired with **evidence retention sufficient for RCA/remediation**, without necessarily duplicating full payloads everywhere.

### 30.5. Over-Fusing Queries Causing Spills

One giant query fused nulls, regexes, exact distinct, a temporal reference join, and multi-cohort quantiles. Full scans dropped, yet hash joins and shuffles spilled 500 GB and wall time got worse.

**Lesson:** Fuse **row-local compatible rules** first; split the DAG at boundaries needing distinct state, and measure peak memory/shuffle. Never idolize "one single query."

### 30.6. Caching the Wrong Version

Metrics computed under `rule-v3`/`ref-v5` were reused after changing rules and references. The query skipped reading data and ran instantly, yet every result was wrong.

**Lesson:** Cache keys must include **source snapshot + rule/reference/schema versions + cohort/window + metric definition/as-of**; invalidation is part of architecture cost.

## 31. Cost-Aware Quality Gates and Readiness

Resource optimization cannot replace quality policy:

```text
metric execution
    ├── EXECUTION_PASS
    ├── EXECUTION_FAIL
    └── MISSING_MEASUREMENT
              │
              ▼
measurement evidence
    ├── FINAL
    ├── PROVISIONAL
    ├── UNKNOWN
    └── NOT_COMPARABLE
              │
              ▼
contract gates
    ├── SOURCE_MANIFEST / UNIQUE IDENTITY
    ├── CRITICAL VALIDITY / ACCURACY
    ├── REFERENCE INTEGRITY
    ├── ACCEPTED ↔ FACT KEY/VALUE PARITY
    ├── TIMELINESS
    └── SECURITY / PRIVACY
              │
              ▼
consumer-specific readiness
    READY / READY_WITH_LIMITATIONS / BLOCK / UNKNOWN
```

A system can **complete every SQL check accurately and quickly** yet detect missing source data, resulting in consumer `BLOCK`. **Execution PASS is not Data READY.**

### 31.1. Prioritizing Hard Gates Under a Budget

If the compute budget is too small to run full exact checks before the Finance cutoff, do not quietly switch to sampling and publish. Valid options include:

- scale capacity or adjust the execution window;
- build an exact incremental index/state with a correctness proof;
- apply column projection, partition pruning, and cheap rule fusion;
- delay publication and report an SLA breach;
- publish a preview marked with limitations for authorized consumers;
- amend the future contract with formal approval and effective date.

**Never** alter the semantics of a critical gate just to fit a budget without consumer and data-owner sign-off.

## 32. A Practical Consolidated Budget Specification

Create an estimation record:

```yaml
estimate_id: dq-cost-orders-daily-v1
dataset: orders_curated
source_snapshot_family: ORDER_API
source_grain: tenant+source+event_id
window: 1_day
as_of: finalized_daily_snapshot
assumptions:
  unique_events_per_day: 100000000
  bytes_per_unique_event_logical: 480
  compression_ratio: 0.25
  projected_compressed_share: 0.35
  read_amplification: 1.20
  independent_scans: 12
  fused_scans: 1
  partitions_per_day: 24
  quarantine_unique_share: 0.002
  metric_rules_per_partition: 20
  metric_bytes_per_row: 1024
  retention_days: 30
estimated:
  logical_raw_gb_per_day: 48
  compressed_raw_gb_per_day: 12
  read_gb_per_full_scan: 5.04
  naive_read_gb: 60.48
  fused_read_gb: 5.04
  metrics_rows_30d: 14400
  metrics_mib_30d: 14.0625
  quarantine_compressed_gb_30d: 0.72
  raw_compressed_gb_30d: 360
pricing:
  status: HYPOTHETICAL_ONLY
  scan_usd_per_tb: 5
  worker_usd_per_hour: 0.40
  warnings:
    - verify billing units and avoid double counting
    - request/egress/replication/retry not included
correctness_constraints:
  - verified_source_manifest
  - exact_critical_event_identity
  - no_critical_security_or_amount_rule_failure
  - accepted_to_published_exact_key_value_parity
  - no_missing_measurement_as_pass
  - versioned_metrics_and_evidence
benchmark_required:
  - actual_read_bytes
  - cpu_seconds
  - shuffle_and_spill_bytes
  - memory_peak
  - output_and_evidence_storage_bytes
  - p95_latency_and_failed_runs
  - exact_decision_parity
```

Record an **assumption owner**, last measured date, confidence range, and review deadline on real estimation records. Never let an outdated estimate govern budgets after source schemas or data distributions shift sharply.

## 33. Sensitivity Analysis: Which Variables Drive Rapid Budget Growth?

### 33.1. Event Volume

If \(N\) doubles from 100M to 200M while \(w,c,p,a\) stay constant, modeled read GB **scales linearly** from 5.04 to 10.08 GB/full scan. Yet hash state, skew, or spills can grow **nonlinearly**, pushing runtime beyond 2×. Re-benchmark whenever crossing memory or cache thresholds.

### 33.2. Rule Count

Going from 12 to 24 **independent same-column scans** doubles naive read volume:

\[
24\times5.04=120.96\text{ GB}.
\]

If all rules still fuse into one scan without changing the column union, reads stay **5.04 GB**, though rule-evaluation CPU and metric output increase. Never assume total cost stays flat.

### 33.3. Compression Ratio

If \(c\) improves from 0.25 to 0.20 with all else fixed:

\[
48\times0.20\times0.35\times1.2
=4.032\text{ GB/full scan}.
\]

Read bytes fall by roughly 20%; **decompression CPU may increase** under heavier codecs. Measure total runtime and compute cost together.

### 33.4. Quarantine Rate

If \(q\) rises from 0.2% to 2%:

- failed events/day: 200,000 → 2,000,000;
- assumed compressed quarantine/day: 24 MB → 240 MB;
- 30 days: 0.72 GB → 7.2 GB;
- per-event investigations, indexing, and alert load also climb.

During an error spike, error-detail persistence can become the bottleneck. Apply quotas and backpressure **without dropping affected keys** or reporting 0 errors when storage fills.

### 33.5. Retention

Extending metrics retention from 30 to 90 days (20 rules × 24 partitions, 1 KiB/metric):

\[
20\times24\times90=43\,200
\]

rows; logical size:

\[
43\,200\times1024=44\,236\,800\text{ bytes}
=42.1875\text{ MiB}.
\]

This remains an estimate before storage overhead. If each metric embeds a list of 1,000 event IDs, footprint can grow by orders of magnitude.

## 34. Testing Correctness of the Model and Optimizations

| Test | Input or change | Expected result |
|---|---|---|
| P01 | 100M events × 480B | 48 GB logical |
| P02 | Compression factor 0.25 | 12 GB compressed |
| P03 | Projection 0.35, amplification 1.2 | 5.04 GB/full scan |
| P04 | 12 independent scans | 60.48 GB |
| P05 | One fused scan | 5.04 GB |
| P06 | 12→1 scans | 91.6667% read reduction |
| P07 | 24 hourly partitions | 0.21 GB/hourly scan |
| P08 | Repeated daily full scan each hour | 120.96 GB/day |
| P09 | Incremental one hourly partition each hour | 5.04 GB/day if independent |
| P10 | Late correction to old partition | Revalidate affected historical state |
| P11 | Global exact distinct across days | Hour-only scan alone insufficient |
| P12 | 100M distinct keys × 64B state | ~6.4 GB theoretical |
| P13 | 100M shuffle records × 32B | ~3.2 GB before overhead |
| P14 | HLL 2^14 registers | ~0.8125% theoretical RSE |
| P15 | Critical 10 bad events, 1% random sample | ~90.44% miss-all probability |
| P16 | Sample after full table scan | Read bytes may not decrease |
| P17 | Sample before physical read | Needs valid unbiased storage-level method |
| P18 | Exact identity conflict | BLOCK, not approximate PASS |
| P19 | Manifest expected 12 / raw 10 | Source coverage 83.333%, BLOCK |
| P20 | 12 attempts / 10 unique | Retry 2, conflict 0 |
| P21 | Manifest P0=6/P1=6, raw 6/4 | P1 gap 2, cannot offset |
| P22 | Accepted 8 / quarantine 2 | Decision coverage 100% |
| P23 | Quarantine 2 / raw 10 | Error rate 20% |
| P24 | Accepted 8 / expected 12 | Usable coverage 66.667% |
| P25 | Accepted fact keys 8, total 36000 | Exact parity |
| P26 | Fact loses one key and gains one | Full outer diff catches it |
| P27 | Fact amount wrong, count same | Value mismatch BLOCK |
| P28 | Source manifest unverified | UNKNOWN, cannot price away |
| P29 | Metric collector missing window | MISSING_MEASUREMENT |
| P30 | Metric bytes 20×24×30×1024 | 14,745,600 B |
| P31 | Quarantine 0.2% of 100M | 200k events/day |
| P32 | Quarantine 480B × 0.25 | 24 MB compressed/day |
| P33 | 30-day quarantine | 0.72 GB |
| P34 | Raw 12 GB/day × 30 | 360 GB steady |
| P35 | Scan price \$5/TB, naive 60.48 GB | \$0.3024 hypothetical |
| P36 | Scan price \$5/TB, fused 5.04 GB | \$0.0252 hypothetical |
| P37 | 8 workers × \$0.40 × 30m | \$1.60 worker component |
| P38 | 8 workers × \$0.40 × 12m | \$0.64 worker component |
| P39 | Naive scan+worker if independently billed | \$1.9024 |
| P40 | Fused scan+worker if independently billed | \$0.6652 |
| P41 | Different billing basis includes compute in scan | Do NOT sum twice |
| P42 | Rule union projection becomes 80% | Recalculate fused read |
| P43 | Hash table spills to disk | Include temp I/O and duration |
| P44 | Rule/reference version changes | Invalidate materialized metric |
| P45 | Error count grows while evidence quota full | BLOCK/alert storage, no silent loss |
| P46 | Change serialization/codec | Re-measure w/c/a |
| P47 | Finance hard amount rule fails while sample passes | Finance BLOCK |
| P48 | Ops preview approved with limited scope | Hard gates still enforced |
| P49 | Query uses `EXPLAIN ANALYZE INSERT` | May cause writes; avoid production |
| P50 | Run ID reused with different evidence | Reject, never silently overwrite |
| P51 | Dataset file count increases 100× | Check request/planning overhead |
| P52 | Status FINAL with no source manifest | Evidence contradiction / UNKNOWN |
| P53 | Missing unexpected-partition check | Test detects extra partitions |
| P54 | Sample cohorts skewed by tenant | Stratified/weighted tests |
| P55 | Reference SCD join fans out | Reject before publication |
| P56 | Source self-declares expected=actual | Fail authoritative evidence check |
| P57 | p95 latency breaches cutoff despite low cost | Optimization NOT ACCEPTED |
| P58 | Benchmark decisions match only aggregate totals | Require per-key/rule parity |
| P59 | Historical incident needs raw beyond retention | RCA evidence loss detected |
| P60 | Same code, different input snapshot | Not comparable cost/correctness run |

**Prioritize:** unit tests for arithmetic/units; SQL integration tests for metric/key parity; workload benchmarks for plans/spills/runtime; end-to-end staging tests for publication and alert latency. An optimization is accepted only when **correctness parity and hard gates** hold across approved test cases.

## 35. Exercises with Answers

### 35.1. Exercise A — Raw and Compressed Size

100 million unique events, 480 logical bytes/event, compressed to 25%.

**Answer A:** Raw \(100\text{M}\times480=48\) decimal GB; compressed \(48\times0.25=12\) GB. Never call 12 GB "billed logical bytes" if the billing engine charges on logical uncompressed bytes.

### 35.2. Exercise B — Column Projection and Amplification

12 GB compressed snapshot, 35% required columns, read amplification 1.2.

**Answer B:** Projected \(12\times0.35=4.2\) GB; estimated physical read \(4.2\times1.2=5.04\) GB/full scan. All factors are assumptions to be measured.

### 35.3. Exercise C — Fusing 12 Checks

12 separate rules scan the same 5.04 GB; fuse into one read over the same columns.

**Answer C:** Naive 60.48 GB, fused 5.04 GB; saving 55.44 GB, ~91.67% read bytes. Do not conclude CPU or runtime also fell by 91.67%.

### 35.4. Exercise D — When Column Union Expands

Each individual rule read 35% of columns; after fusing, the union requires **80% of compressed bytes** out of 12 GB; amplification 1.2.

**Answer D:** Fused read \(12\times0.80\times1.2=11.52\) GB, **not 5.04 GB**. Relative to naive 60.48 GB it still saves 48.96 GB (~80.95%), yet CPU/memory must be benchmarked.

### 35.5. Exercise E — Incremental Partitioning

Full daily scan 5.04 GB, 24 uniform hourly partitions. Monitor runs hourly.

**Answer E:** One hourly scan 0.21 GB. Scanning the full day 24 times = 120.96 GB/day; 24 hourly incremental scans = 5.04 GB/day, assuming uniform split and independent checks. Cross-window exact duplicates or late corrections require additional state/revalidation.

### 35.6. Exercise F — Exact Distinct Memory

100 million keys, estimated 16B key and 48B hash-entry overhead.

**Answer F:** \(100\text{M}\times64\text{B}=6.4\) GB theoretical working set. Across 8 uniform workers that is 0.8 GB/worker before other overheads, though skew/spills can raise peaks substantially.

### 35.7. Exercise G — Shuffle

100 million serialized keys × 32B over the network.

**Answer G:** 3.2 GB before compression, replication, protocol headers, and retries. Measure network I/O and spill; combiners help little when keys are near-unique.

### 35.8. Exercise H — Can HLL Replace Exact Checks?

An HLL with \(m=16\,384\) registers is proposed to certify "no duplicate keys" in settlement.

**Answer H:** HLL has ~0.8125% theoretical RSE and low memory, yet **cannot prove exact uniqueness**. Keep the exact business-key/index/reconciliation gate; use HLL for trends/drift.

### 35.9. Exercise I — 1% Sample Missing Rare Errors

There are exactly 10 critical bad events; each is sampled independently with \(p=1\%\).

**Answer I:** Probability of missing all is \(0.99^{10}\approx90.44\%\). A 1% sample is unsuitable as a security or settlement hard gate.

### 35.10. Exercise J — Quarantine Footprint

0.2% of 100 million unique events are quarantined, 480B logical/event, compression 0.25, 30-day retention.

**Answer J:** 200k events/day, 96 MB logical/day, 24 MB compressed/day, 0.72 GB compressed over 30 days before reason metadata, indexes, replicas, and write versions.

### 35.11. Exercise K — Metrics Retention

20 rules × 24 partitions/day × 30 days, 1 KiB/metric.

**Answer K:** 14,400 rows, 14,745,600 bytes, roughly 14.0625 MiB. This is a per-row logical estimate, not measured physical storage.

### 35.12. Exercise L — Hypothetical Scan Fee

\$5/TB processed, naive 60.48 GB vs fused 5.04 GB, using 1,000 GB/TB.

**Answer L:** Naive \$0.3024; fused \$0.0252; difference \$0.2772/run; across 30 runs \$8.316 saved on the scan component alone. Never treat as real cloud pricing.

### 35.13. Exercise M — Worker-Hours

8 workers × \$0.40/worker-hour; naive 30 minutes, fused 12 minutes.

**Answer M:** Naive \$1.60, fused \$0.64, saving \$0.96/run. If scan and worker fees are billed **independently**, total naive = \$1.9024, fused = \$0.6652; otherwise never add them twice.

### 35.14. Exercise N — Source Fixture and Retries

Manifest P0=6/P1=6. Raw 12 delivery attempts yet 10 unique business IDs; E003/E008 retries are identical.

**Answer N:** Expected unique 12, observed unique 10; source coverage 10/12 ≈ 83.3333%; 2 extra attempts, 0 identity conflict. P0=6/6, P1=4/6; under a per-partition completeness gate, P1 BLOCKS.

### 35.15. Exercise O — Decisions and Accepted Facts

Raw unique 10, accepted 8, quarantined 2, 0 pending, fact 8 exact key/value parity.

**Answer O:** Decision coverage \(10/10=100\%\), observed error rate \(2/10=20\%\), usable vs manifest \(8/12\approx66.667\%\). Fact parity PASS **does not** make source completeness PASS.

### 35.16. Exercise P — Matching Key Counts While Wrong

Accepted has E001..E008; fact has E002..E009. Both have 8 rows.

**Answer P:** `COUNT` matches yet exact key parity FAILS: missing E001, extra E009. Never replace `FULL OUTER JOIN` with a count-only check; if E009 was quarantined, this is also a projection/publication violation.

### 35.17. Exercise Q — Materialization Investment Cost

Building a profile once costs \$2.00; reading the source per report costs \$0.30; reading the profile costs \$0.02.

**Answer Q:** Savings per report \$0.28; break-even \(2/0.28\approx7.1429\), requiring **8 reports**. Must account for invalidation/rebuilds when snapshots or rules change.

### 35.18. Exercise R — Cheap Job Missing the SLA

Fusing rules cuts read bytes by 80%, yet hash aggregation spills, pushing p95 runtime from 9 to 24 minutes against a 15-minute consumer deadline.

**Answer R:** Reject the optimization if the 15-minute deadline is binding. Split the hash/join stage, allocate more memory/partitioning, mitigate skew, or adopt an indexed state with a correctness proof; re-measure end-to-end, not just the bill.

### 35.19. Exercise S — Choosing Which Checks May Sample

A: distribution of optional marketing segments. B: cross-tenant PII access. C: per-key settlement amount. D: exploratory category drift.

**Answer S:** A and D may use stratified sampling/approximation with confidence intervals and baseline versioning if approved by the owner. B and C are hard gates requiring exact enforcement/checks across the authoritative scope; sampling is insufficient.

### 35.20. Exercise T — Reviewing a Budget Sheet

A sheet uses N=100M, w=480B, c=0.25, p=0.35, a=1.2, K=12; calculates raw=48 GB, compressed=12 GB, scan=60.48 GB; then claims "savings \$1.20/GB" with no pricing source and omits retention/skew.

**Answer T:** Byte calculations match the assumptions, but the dollar claim is **unsubstantiated**. Demand pricing sources, billing units, and effective dates, strip double counting, add worker-hours/shuffle/spill/requests/storage/retries, add confidence bounds, collect live cost telemetry, and prove hard-gate parity.

## 36. Practical Runbook for Optimizing Check Costs

1. **Freeze scope:** source, tenant, partitions, window, as-of, event identity, consumer contract, and hard gates.
2. **Measure the dataset:** unique events vs attempts, raw bytes, compressed bytes, file count, source manifest, and row-size distribution.
3. **Catalog rules:** row-local/grouped/join/temporal, required columns, rule versions, and output evidence needs.
4. **Estimate baseline:** scan count, physical read, CPU, hash/shuffle, write bytes, and retention.
5. **Pin denominators** for every metric; verify expected source/partition inventory independently.
6. **Pick initial optimizations:** column projection + partition pruning + compatible row-local fusion.
7. **Verify the exact path:** business identity, manifest, amounts, references, and accepted→published parity.
8. **Run a pilot** on an immutable representative snapshot containing rare errors and skew.
9. **Compare both options** on identical hardware, cache, and source versions, with enough repetitions to capture latency distribution.
10. **Measure live:** read physical/billed bytes, CPU, memory, shuffle, spill, network, storage writes, and retries.
11. **Compare correctness:** all metrics, reason codes, affected key sets, consumer readiness, and timing.
12. **Price accurately:** confirm billing model, unit prices, GB/GiB units, daily runs, and retention.
13. **Run sensitivity:** double N, rule count, q, late corrections, file counts, and query concurrency.
14. **Set budgets/alerts:** cost/run, cost/million unique events, cost/partition, p95 latency, and missing checks.
15. **Test rollback/faults:** rule version changes, snapshot/reference corrections, storage failures, and worker restarts.
16. **Roll out via canary/shadow:** compare old/new outputs; never grant READY from an unverified optimization.
17. **Monitor post-rollout:** cost drift, count mismatches, spills, exceptions, and collector health.
18. **Document assumptions:** approver, last measured date, confidence range, and next calibration date.

### 36.1. Sample Cost Report

```text
Workload: 100M unique events/day, 24 hourly partitions
Raw logical: 48 GB/day
Compressed snapshot: 12 GB/day
Projected physical read: 5.04 GB/full scan
Naive: 12 independent scans, 60.48 GB
Optimized: 1 compatible fused scan, 5.04 GB
Read reduction: 91.67% (estimate)
CPU/runtime: benchmark required
Hash/temporal/reference exact gates: separate measured costs
Metric persistence: 14,400 rows / 14.06 MiB for 30d
Quarantine: 200k/day / 0.72 GB compressed for 30d
Raw retention: 360 GB compressed at steady 30d
Billing scenario: scan price $5/TB hypothetical only
Scan component: $0.3024 -> $0.0252 per daily run
Worker scenario: 8 workers at $0.40/h,
  30min -> 12min (hypothetical measured durations)
  worker component: $1.60 -> $0.64
Correctness constraints:
  exact unique business identity, manifest coverage,
  critical validity/security and amount checks,
  accepted↔fact exact key/value parity,
  no missing measurement as PASS
Action:
  benchmark physical scan, CPU, shuffle/spill, latency,
  production billing units and evidence retention
```

## 37. Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Estimating cost from row counts without bytes | Wrong due to nested payloads/compression | Profile row sizes and actual file bytes |
| Treating raw logical = compressed = billed | Wrong units/charges | Separate all three measurements |
| Confusing GB with GiB | Arithmetic/billing drift | Label decimal vs binary explicitly |
| Counting scans while ignoring CPU/joins | Wrong runtime predictions | Measure CPU/shuffle/spill |
| Adding scan and compute fees when already bundled | Double counting | Understand the billing model |
| Assuming 12 rules = 12 scans regardless of fused plan | Inflated I/O estimate | Check EXPLAIN / engine profiles |
| Assuming fused always reads 35% columns | Underestimates column union | Compute union of required columns |
| Assuming fused cuts CPU 12× | Unrealistic runtime expectations | Rule CPU still executes |
| Looking only at average event size | OOM on p99 payloads | Analyze tail sizes and skew |
| Treating JSON column filters as column pruning | Still reads whole JSON files | Fix layout or measure live |
| Treating `WHERE part_id` as native partition pruning | No pruning actually occurs | Inspect actual execution plans |
| Re-scanning full history for hourly checks | Unnecessary I/O growth | Use stateful incremental checks with finality |
| Letting incremental checks ignore late events | Unchecked data drift | Use CDC/impacted-partition revalidation |
| Using `COUNT(DISTINCT)` without sizing memory | Spills/timeouts | Use indexes, state, and partitioning |
| Using HLL to prove zero duplicates | False negatives | Enforce exact hard gates |
| 1% sampling for privacy checks | Misses rare failures | Enforce full boundary security |
| Sampling after a full scan expecting lower reads | I/O stays high | Sample at storage/physical source level |
| Ignoring baseline sample size | False certainty in thresholds | Track confidence/version/fallback |
| Substituting observed counts for source expected | Completeness auto-PASSES | Require a verified manifest |
| Mixing delivery retries with unique events | Wrong grain | Deduplicate with conflict preflight |
| Forgetting zero-row partitions | Missing sources vanish silently | `LEFT JOIN` against expected inventory |
| Persisting only aggregate counts | Cannot fix/replay affected keys | Keep restricted per-event evidence |
| Duplicating raw payloads across every rule | Storage explosion | Use immutable raw refs + reason index |
| Cutting retention without review | Loses RCA capability | Require risk/legal/owner sign-off |
| Letting quarantine spikes fill evidence storage | Silent drops | Enforce quotas/backpressure/fail-closed alerts |
| Reusing metric cache after rule changes | Fast query, wrong quality status | Versioned cache keys and invalidation |
| Checking only `COUNT` of fact vs accepted | Key/value mismatches slip through | Run exact full outer reconciliation |
| Running `EXPLAIN ANALYZE` DML on production | Mutates live data | Restrict to safe SELECT test environments |
| Saving cost while p95 misses cutoff | Consumer SLA breach | Optimize end-to-end |
| Measuring only successful runs, ignoring retries | Underestimates resources | Account for failed/repeated run costs |
| Green dashboard when collector is dead | Unmeasured pipeline | Monitor the monitor |
| Treating illustrative pricing as real tariffs | Unfounded budget | Verify real bills and active rate cards |
| Equating "lower query cost" with "data READY" | Bypassed hard gates | Separate readiness policy |
| Omitting run/snapshot/rule versions | Unfair benchmark comparisons | Record immutable comparison evidence |

## 38. Key Takeaways

**Estimating read, compute, and result-storage costs for quality checks** begins with **population and business grain**, then separates **logical/raw bytes, compressed bytes, required columns, read amplification, scan counts, per-rule CPU, exact hash/joins, shuffle/spill, metric/quarantine evidence, and retention**. Formulas serve as **initial assumptions**; actual resources and bills must be verified against execution plans, telemetry, source snapshots, and billing policies.

In the 100 million unique events/day example, **48 GB raw logical → 12 GB compressed → 5.04 GB physical read per full scan**. Fusing 12 same-column scans saves **60.48 − 5.04 = 55.44 GB (91.67% read estimate)**, yet CPU/shuffle must still be measured while preserving **exact uniqueness, reference, amount, and fact parity**. Across 20 rules × 24 partitions × 30 days, metrics total roughly **14,400 rows / 14.06 MiB**, and 200,000 quarantine events/day require an estimated **0.72 GB compressed over 30 days**; raw snapshots occupy **360 GB at 30-day steady state** before replicas and indexes. Monetary cost should only be computed once **actual rate cards and billing units** are known, never double-counting scan and compute fees.

**Never substitute sampling, sketches, or stale caches for mandatory evidence of source completeness, security, financial amounts, and business-key parity.** An optimization is approved only when **cost or latency improves while outcomes and consumer readiness remain accurate, backed by sufficient evidence for auditing and future remediation**.
