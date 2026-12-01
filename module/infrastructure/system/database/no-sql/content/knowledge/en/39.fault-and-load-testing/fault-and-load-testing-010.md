# Testing Skewed Data, Hotspots, and Growing Large Partitions

## 1. When Total Capacity Has Headroom Yet One Slice of Data Overloads

Suppose a Java system uses an eight-node NoSQL cluster. Monitoring shows cluster-average CPU at just 35%, free disk space remaining, and total requests per second below what was measured in test runs. Yet a subset of customers keeps hitting timeouts when viewing orders.

Deeper investigation reveals:

- One large tenant drives 65% of all write traffic.
- All of those requests hit the same partition key.
- The node owning that partition has nearly exhausted its CPU and I/O while peers sit idle.
- The partition holds years of history; `SELECT latest 20` queries scan or evaluate huge volumes of old rows or tombstones.
- Client retries after timeouts pile even more load onto that exact hot region.
- Meanwhile, the prior benchmark generated uniformly random keys and never caught the problem.

The bottleneck is not the **total number of nodes**, but **data distribution, access distribution, and processing limits at the smallest unit of distribution**.

This lesson belongs to the **NoSQL Database** module, **Fault and Load Testing** chapter, focusing on **"Testing Skewed Data, Hotspots, and Growing Large Partitions."**

> **Principle:** Never measure only total QPS, average CPU, and cluster-wide storage. Deliberately generate **skew**, **hot keys**, **hot ranges**, and **large partitions**, then measure tail latency, errors, fault tolerance, data correctness, and operational cost per **key, partition, node, and tenant**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish *data skew* from *workload/access skew*.
2. Identify hot keys, hot tenants, hot shards, hot ranges, hot partitions, and hot physical nodes.
3. Explain why growing partitions cause trouble even when average QPS is modest.
4. Select test datasets mirroring real distributions instead of uniform traffic alone.
5. Generate Zipf-like, Pareto/80–20, time-series, monotonically increasing keys, and bursty workloads.
6. Quantify skew using max/mean, partition size percentiles, top-K share, Herfindahl concentration, and per-node load heat.
7. Separate single-partition limits from cluster-wide, coordinator, index, compaction, and downstream consumer limits.
8. Test scale-out, resharding, salting, time bucketing, and partition splits with before/after criteria.
9. Evaluate engine-specific mechanics across Cassandra, DynamoDB, MongoDB, Redis Cluster, Bigtable, and search/document engines.
10. Combine load testing with correctness checks: zero lost events, zero duplicate side effects, intact CAS invariants, and zero resurrected deletes.
11. Design *open-loop* benchmarks avoiding coordinated omission and measure p99/p99.9 under overload.
12. Run node failures, rebalances, and hot-partition migrations with safe stop conditions.
13. Write test reports capturing baselines, workload fingerprints, reproducibility, and data-modeling decisions.

## 2. Definitions: "Skew" Exists at Multiple Layers

| Phenomenon | Description | Common Symptoms |
|---|---|---|
| **Data skew** | Some partitions hold far more bytes/records than others | Max partition size is multiples of median |
| **Access skew** | Some keys/partitions receive most requests | Top 1% of keys drive most QPS |
| **Write skew** | Writes concentrate on one owner/leader/partition | Write latency/queue on one node spikes |
| **Read skew** | Specific items are read continuously | Hot cache key, read fan-out, contention |
| **Tenant skew** | A few giant tenants dwarf the rest | One tenant drives 50–90% of traffic |
| **Temporal skew** | Traffic concentrates in time | Traffic storms right at top of minute/hour/day |
| **Range hotspot** | Monotonically increasing keys push writes to the newest range | Last range/chunk/tablet runs hot |
| **Hot logical key** | One single key absorbs heavy updates | CAS conflicts, serial bottlenecks |
| **Hot shard/slot** | Many hot keys land in the same distribution unit | Abnormally high shard/slot QPS |
| **Hot coordinator** | Coordination point saturates even when data partitions balance | High coordinator queue/CPU |
| **Large partition** | One partition holds too many rows/bytes/cells | Slow reads, heavy compaction/streaming |
| **Large item/document** | One individual record is oversized | Item/document size caps, network/read amplification |

### 2.1. Data Skew Does Not Automatically Mean Access Skew

A partition holding 500 GB of cold history may rarely be queried, while a 10 KB partition absorbs 100,000 updates/s. Both need different tests and different fixes.

### 2.2. Many Hot Keys Do Not Guarantee Multiple Hot Partitions

A tenant may have one million distinct order keys while the partition key is just `tenantId`. In such schemas/engines, the entire workload still hits one logical partition. Conversely, that same tenant can be spread across partitions via composite keys, buckets, or hashing.

### 2.3. Cluster Mean Hides Node Maximum

Consider eight nodes with CPU `[95, 25, 25, 25, 25, 25, 25, 25]%`. The mean is roughly 34%, yet the first node is nearly saturated. Tests must record `max(node_cpu)`, the full distribution, and which node owns the hot slice.

### 2.4. Do Not Equate "Partition" Across Engines

- DynamoDB physical partitions are service-managed; logical partition-key grouping differs from physical storage partitions.
- Cassandra partitions are defined by the CQL partition key.
- MongoDB shard keys/ranges and replica-set members follow their own semantics.
- Redis Cluster maps the keyspace into 16,384 hash slots; a single key always maps to one slot.
- Bigtable tablets/ranges split by row-key ranges.
- Elasticsearch/OpenSearch index shards are major distribution units, while custom routing keys can funnel documents into one shard.

When saying "hot partition," specify **which logical unit, which owner, and which limit** is being tested.

## 3. Why Uniform Benchmarks Easily Mislead

Suppose a load test runs:

```text
1,000,000 uniformly random IDs
8 nodes
100,000 requests/s
Roughly equal QPS/node
p99 latency = 15 ms
```

Production looks like:

```text
Tenant A: 70% writes
Tenant B: 12%
Tenant C:  6%
Remaining tenants: 12%
```

Same 100,000 requests/s total, yet if `tenantId` is the partition key and Tenant A is unsplit, one owner receives 70,000 requests/s—exceeding its single-owner ceiling.

### 3.1. Comparing Total Load

Under ideal balance across \(N\) independent owners:

\[
\lambda_{\text{ideal}} \approx \frac{\lambda_{\text{total}}}{N}
\]

Yet if the hottest partition receives fraction \(p_{\max}\) of requests and a single owner serves its writes:

\[
\lambda_{\text{hottest}} \approx p_{\max}\lambda_{\text{total}}
\]

If \(p_{\max}=0.7\), adding two more nodes without splitting the hot partition still leaves roughly 70% of writes on that hot path.

### 3.2. Bottleneck Upper Bound

Suppose a single logical partition's safe throughput is \(C_p\) and its traffic share is \(p_{\max}\). Holding traffic shape fixed:

\[
\lambda_{\text{total}} \lesssim \frac{C_p}{p_{\max}}
\]

This is a **limiting-condition estimate**, not an official quota for any specific database. Replica topology, batching, retries, indexes, and server scheduling alter real capacity.

### 3.3. Read Replication Helps Reads, Not Single-Key Write Authority

Adding read replicas scales read throughput where supported. However, if every update to an item serializes through one key, leader, or conditional-write bottleneck, replicas cannot turn one key into multiple independent write authorities.

### 3.4. Skew Can Be Temporal

Daily request totals may look balanced while 95% of writes hit one campaign in the 30 minutes before launch. Benchmarks modeled on 24-hour averages miss that burst completely.

## 4. Partition Size Model

A partition holding \(R\) records of average size \(s\) bytes plus index/tombstone/metadata overhead \(h\):

\[
S_{\text{logical}} \approx R \cdot s + h
\]

Physical storage is further shaped by compression, compaction, replication factor, fragmentation, indexes, and engine layout.

### 4.1. Growth Rate

If a partition receives \(g\) records per day of roughly \(s\) bytes each:

\[
S(t) \approx S_0 + g\cdot s\cdot t
\]

For instance, Tenant A writes 200,000 events/day at 1 KB logical size each:

- 1 day: ~200 MB logical data.
- 30 days: ~6 GB.
- 365 days: ~73 GB.

These are decimal estimates before compression, indexes, replication, and retention. Without time bucketing or archiving, an unbounded partition becomes painful to stream, repair, or query.

### 4.2. Not All Large Partitions Slow Down Equally

Some engines optimize latest-few-row lookups via clustering/sort keys; others scan much more data. Evaluate **query paths, tombstone counts, row widths, index strategies, compaction, and growth**, not just byte size.

### 4.3. Large Partitions Differ from Large Documents

In MongoDB, an individual document has a strict BSON size limit. One tenant having millions of documents on one shard is a placement/throughput issue—quite distinct from one document growing a massive array.

### 4.4. Retention Does Not Equal Immediate Disk Reclamation

TTLs, tombstones, compaction delays, and backup retention keep physical bytes on disk long after data expires logically. Test storage headroom and compaction after churn—not just visible row counts.

## 5. Defining Test Scenarios Around Falsifiable Hypotheses

A strong benchmark begins with a falsifiable hypothesis:

> "At 30,000 total writes/s, when one tenant receives 60% of requests and its partition holds 10 million records, the system keeps write p99 below the approved threshold without breaching retry limits or violating invariants."

Specify:

- **What:** key distribution, record shapes, partition sizes, read/write mix.
- **Where:** node/region/shard counts, replication factor, client topology.
- **When:** warm-up, steady state, bursts, rebalance, failures.
- **How:** open-loop arrival rate, concurrency, payloads, read consistency.
- **Observe:** per-key/partition/node metrics, p99, errors, correctness.
- **Pass:** SLO thresholds, zero data loss, safety gates.
- **Stop:** disk, quorum, latency, lag, and hardware budgets.
- **Repeat:** seeds, config snapshots, driver versions, baselines.

### 5.1. Never Let Benchmarks Alter Production Unintentionally

Use staging/test clusters with synthetic data, least-privilege credentials, endpoint allowlists, rate/cost caps, and cleanup plans. When shadowing production traffic, use **read-only replays or sanitized traces**—never duplicate real payments or notifications.

### 5.2. Run a Uniform Baseline Before Skew

Run a uniform workload at the exact same total offered load, payload sizes, and key cardinality to capture a baseline. Then vary one skew dimension at a time where possible while holding other variables constant.

### 5.3. Separate Capacity Tests from Resilience Tests

Capacity tests find sustainable throughput; resilience tests add node failures, hot-owner crashes, or streaming under skew. You can combine them, provided phases and outcomes are reported separately.

## 6. Data Distributions to Simulate

### 6.1. Uniform Distribution

Every key has roughly equal probability:

\[
P(k_i) = \frac{1}{K}
\]

Useful as a baseline, yet unrepresentative of multi-user/tenant apps where a few items dominate.

### 6.2. Single Hot Key

For example, 50% of writes hit `inventory:campaign-42` while 50% spread across 999,999 keys. This tests conditional update conflicts, serialization, max single-item throughput, and retry storms.

### 6.3. Pareto / 80–20

For example, the top 20% of keys generate 80% of traffic. "80–20" is **just one test parameter**, not a rigid law—test top 1% taking 30%, 50%, or 90% depending on your app.

### 6.4. Zipf-Like

A rank-frequency distribution:

\[
P(i) = \frac{i^{-\alpha}}{\sum_{j=1}^{K}j^{-\alpha}}
\]

where \(i=1\) is the hottest key and \(\alpha \ge 0\). \(\alpha=0\) yields uniform; larger \(\alpha\) sharpens skew. Zipf is not the only shape—validate against real workloads.

### 6.5. Monotonic / Increasing Keys

Keys such as:

```text
event:2026-11-14T10:00:00.001
event:2026-11-14T10:00:00.002
event:2026-11-14T10:00:00.003
...
```

funnel new writes into the **latest range** on range-partitioned engines—creating a hot range even though every key is unique. Exact impact depends on each engine's hashing vs. range splitting.

### 6.6. Time-Bucket Rollover

A system switches from `tenantA#2026-11-14` to `tenantA#2026-11-15` right at midnight. Many clients rolling over together spike the brand-new partition; test rollover boundaries, TTLs, late-arriving events, and cross-bucket reads.

### 6.7. "Whale" Tenants

One tenant holds 1 TB and drives 10,000 writes/s while 1,000 small tenants hold 10 MB and drive 1 write/s each. Test fairness, noisy neighbors, capacity reservations, and per-tenant rate limits.

### 6.8. Bursty / Diurnal / Seasonal

Traffic peaks at rush hours, campaign drops, or batch ingests. Test burst duration, ramp rates, post-burst recovery, and backlog draining; a 1-second spike differs completely from a 1-hour sustained overload.

### 6.9. Unpartitioned Queries (Scatter-Gather)

An API query missing a partition/shard key fans out across all shards. When one shard stalls, overall latency tracks the slowest shard. Test realistic ratios of targeted vs. scatter-gather queries.

## 7. Separate Data Size from Access Frequency

Use a 2×2 matrix:

| | Low Access | High Access |
|---|---|---|
| **Small partition** | Cold-key baseline | Hot key / contention |
| **Large partition** | Storage / compaction / repair / cold scans | Most dangerous combined case |

### 7.1. Large Partition, Low Traffic

Tests compaction, backup/restore, node rebalancing, snapshot sizes, TTL/tombstone buildup, and occasional full-range queries.

### 7.2. Small Partition, Heavy Writes

Tests CAS conflicts, per-partition write ceilings, queue depth, client retries, and cross-tenant fairness.

### 7.3. Large Partition, Heavy Reads

Tests pagination, index selectivity, cache churn, read amplification, p99, and memory pressure—comparing wide scans against point lookups.

### 7.4. Large Partition, Heavy Writes

Tests growth rates, mutation throughput, compaction, index maintenance, read tail latency, migration/draining, and eventual deletions.

## 8. Designing the Test Dataset

Do not merely state "generate 10 million records"; model sizes and distributions explicitly.

```yaml
dataset:
  seed: 5602026
  tenants: 10000
  totalRecords: 50000000
  partitionClasses:
    - name: tiny
      fractionOfPartitions: 0.80
      targetRecordsPerPartition: [1, 200]
    - name: medium
      fractionOfPartitions: 0.18
      targetRecordsPerPartition: [201, 30000]
    - name: large
      fractionOfPartitions: 0.019
      targetRecordsPerPartition: [30001, 1000000]
    - name: whale
      fractionOfPartitions: 0.001
      targetRecordsPerPartition: [1000001, 10000000]
  payload:
    minBytes: 128
    p50Bytes: 1024
    p99Bytes: 32768
    maxBytes: 131072
  retention:
    ttlFraction: 0.20
    deletedFraction: 0.08
  patterns:
    - "append-only events"
    - "updates to hot aggregate"
    - "out-of-order events"
    - "variable-size documents"
```

This config is **illustrative**, not a file format consumed by any generic benchmark tool. A generator must enforce these ranges, ratios, and total caps—never assume a YAML file guarantees 50 million rows by itself.

### 8.1. Check the "Whale" Size

One whale partition with 10 million records × 2 KB spans tens of gigabytes logically. Size disk, heap, and streaming headroom for the generator rather than holding everything in the Java runner's RAM.

### 8.2. Data Age and Tombstones

Separate hot actively updated data from expired/deleted history. A partition that is 99% tombstones queries very differently from one with the same count of live rows.

### 8.3. Secondary Index Shapes

Test fields with good vs. poor selectivity, dominant common values, lots of `NULL`/empty/missing fields, and large arrays if supported; those indexes can become hotspots themselves.

### 8.4. Reproducible Inputs

Persist seeds, generator versions, key→tenant→partition maps, payload sizes, schema versions, and fixture manifests. Never run unseeded `Math.random()` across threads and expect reproducible skew.

## 9. Inspect Real Data Before Choosing Skew

Useful observation sources:

- Per-tenant request counts, bytes read/written.
- Top-K partition keys (via safe sampling).
- Partition/range/slot owner metrics.
- PII-redacted query logs.
- Request heatmaps over time.
- Storage-size distributions.
- Index/selectivity estimates.
- Per-partition CDC/outbox throughput.
- Broker partition offsets and consumer lag.
- Compaction, tombstone, and repair statistics.

### 9.1. Never Copy Raw PII into Benchmarks

Hash or synthesize tenant IDs and pick bucket classes while preserving distribution shapes and payload sizes. Benchmarks need hot-tenant behavior, not real user identities.

### 9.2. Sampling Bias

Slow-query logs record only slow queries; inferring overall traffic skew from them introduces bias. Pair them with access counters/traces using explicit sampling rules, and account for driver/LB caches hiding reads.

### 9.3. One Day Is Not Enough

Skew shifts by season, hour, campaign, or extreme events. Maintain multiple profiles: average day, peak hour, flash sale, month-end batch, compaction window, and post-outage recovery.

## 10. Metrics Quantifying "How Skewed?"

### 10.1. Max/Mean and Max/Median

For per-node QPS \(q_i\):

\[
SkewRatio_{\text{mean}}=\frac{\max_i(q_i)}{\frac{1}{N}\sum_i q_i}
\]

If the busiest node in a 10-node cluster absorbs 60% of traffic, max/mean ≈ 6.

Max/median becomes erratic when many nodes sit near zero; always report median, percentiles, and min alongside it to avoid infinite/undefined ratios.

### 10.2. Top-K Share

\[
TopKShare=\frac{\sum_{i=1}^{K}q_{(i)}}{\sum_i q_i}
\]

with \(q_{(i)}\) sorted descending. For example, top 1% of keys taking 72% of QPS signals strong skew, depending on key cardinality and business intent.

### 10.3. Herfindahl–Hirschman Index (HHI)

With \(p_i\) as traffic share to key/partition \(i\):

\[
HHI=\sum_i p_i^2
\]

Uniform across 100 keys gives `HHI = 0.01`. One key absorbing 100% gives `HHI = 1`. Higher HHI means stronger concentration; it is descriptive, not a direct SLO.

You can also compute *effective number of equally loaded keys*:

\[
N_{\text{effective}}=\frac{1}{HHI}
\]

This measures effective concentration, **not** physical partition count or real throughput capacity.

### 10.4. Partition Size Percentiles

Track `size_p50`, `size_p90`, `size_p99`, `size_max`, top-K sizes, and growth rates of the largest partitions. A 100 KB median paired with a 50 GB max hides severe operational risk.

### 10.5. Multi-Axis Heat Table

Example table:

| Node | Logical Partitions | Bytes | Read QPS | Write QPS | Write p99 | CPU |
|---|---:|---:|---:|---:|---:|---:|
| A | 2000 | 2.1 TB | 1,200 | 1,100 | 15 ms | 40% |
| B | 2100 | 2.2 TB | 1,100 | 1,200 | 16 ms | 43% |
| C | 1900 | 2.0 TB | 1,000 | 11,000 | 420 ms | 96% |
| D | 2050 | 2.1 TB | 1,100 | 1,100 | 16 ms | 41% |

Byte storage looks balanced while Node C absorbs concentrated writes. Never judge balance from storage bytes alone.

## 11. Offered Load and Completed Throughput Are Distinct Variables

Benchmarks must separate:

- **Offered load:** requests/s the generator intends to send.
- **Arrival rate:** requests/s actually initiated.
- **Completed throughput:** valid successes/s.
- **Errors/rejects:** timeouts, 429/503s, conditional conflicts, validation failures.
- **Retries:** attempt counts and retry amplification.
- **Latency:** end-to-end per contract, not just DB server execution time.

### 11.1. Closed-Loop Hides Overload

If every virtual client waits for a response before sending the next request, slowing the DB lowers the send rate, reducing pressure unintentionally. That introduces **coordinated omission** unless latency histograms account for waiting/scheduled arrivals.

### 11.2. Open-Loop

Dispatch requests by scheduled arrival distribution independent of response time within safe caps. When the DB slows down, queues/lag grow; measure from **scheduled arrival** to completion to capture true offered-load experience.

### 11.3. Do Not DDoS Shared Staging

Open-loop tests need max in-flight caps, abort thresholds, bounded backlogs, per-tenant quotas, and operator approval. Never let a generator allocate unbounded futures until it OOMs and falsely blames the database.

### 11.4. Retry Amplification

When failed requests retry:

\[
A_{\text{retry}}=\frac{\text{total attempts}}{\text{original logical operations}}
\]

Doubling attempts on a hot key deepens the bottleneck. Test backoff + jitter, retry budgets, idempotency keys, and circuit breakers; report *logical success rate* separately from *attempt success rate*.

## 12. Measure Tail Latency by Cohort

One cluster-wide p99 hides a hurting small tenant cohort or a single hot partition.

### 12.1. Useful Dimensions

- Operation type: point read, range read, conditional update, insert, delete, scan.
- Key class: hottest 1, hot 10, warm, cold.
- Partition size class: tiny/medium/large/whale.
- Tenant class: whale/medium/small.
- Owner/zone/shard/range/slot.
- Workload phase: baseline, hot, burst, failover, recovery.
- Result: success, throttled, conflict, timeout, canceled.
- Query plan/index path.

### 12.2. Never Put Raw Partition Keys in Metric Labels

Prometheus-style metrics have strict cardinality limits. Use low-cardinality classes/buckets and route sampled/anonymized top-K data to protected logs/traces. Never turn every user ID into a label.

### 12.3. Sample Stratified SLOs

```text
Targeted GET p99       < 30 ms (at accepted load)
Conditional UPDATE p99 < 80 ms
Hot-tenant UPDATE p99  < 120 ms
Read error rate        < 0.1%
Write error rate       < 0.05%
No violated inventory invariants
No unbounded retry queue
```

Thresholds are illustrative; real tests must derive them from product targets and define p99 calculation rules (measurement window, sample count, whether errors count in latency or separately).

## 13. Multi-Phase Test Plan

Instead of a single "100k QPS for 10 minutes" blast, run a sequence:

| Phase | Distribution | Load | Illustrative Duration | Question |
|---|---|---|---|---|
| 0. Baseline | Uniform | 40% target | 10 min | Is the cluster healthy? |
| 1. Warm-up | Uniform | 70% | 15 min | Are caches/JIT/compaction stable? |
| 2. Pareto | Top 20%=80% | 70% | 20 min | How does skew affect metrics? |
| 3. Hot key | Key 1 gets 50% writes | 70% | 15 min | Serial bottleneck? |
| 4. Whale | Huge top partition | 70% | 30 min | Read amplification/tombstones? |
| 5. Monotonic | Increasing keys | 70% | 20 min | Range hotspot/splits? |
| 6. Burst | Zipf + 2× burst | 140% | 5 min | Backpressure and recovery? |
| 7. Scale-out | Keep hot profile | 70% | Per data move | Does adding nodes help? |
| 8. Failure | One owner fails | 70% | Controlled | Quorum/routing/retries? |
| 9. Cooldown | Uniform | 40% | 20 min | Do queues, compaction, lag drop? |

This is a **structural template**, not a mandate to run every phase on any arbitrary cluster. Failure phases require isolated staging and stop conditions; 140% load requires safe overload capacity.

### 13.1. Compare Before/After Under Identical Profiles

If pre-split ran at 80% load and post-split ran at 20%, lower p99 proves nothing. Keep offered load, read/write mix, dataset snapshot, replication semantics, and client configs equivalent.

### 13.2. Run Long Enough to Expose Background Effects

A two-minute phase only tests warm caches; large-partition issues surface during compaction, TTL expiration, repair, or stream rebalancing. Separate warm-up from steady-state measurements.

### 13.3. Abort on Invariant Violations

If an inventory test spots negative stock or a duplicate payment, that is a **safety failure**—stop pushing throughput for benchmark points and preserve operation IDs/logs/metrics for root-cause analysis.

## 14. Generating Seeded Zipf Workloads in Java 17

Reproducible benchmarks require seeded deterministic generators separating *logical operations* from *attempts/retries* and sampling keys with realistic skew.

### 14.1. A Rank-Based Sampler

This Java 17 example precomputes a Zipf CDF over a configured key count; each `rank` maps to a key. Its purpose is **modeling distributions**, not calling a database directly.

```java
import java.util.Arrays;
import java.util.SplittableRandom;

public final class ZipfSampler {
    private final double[] cdf;
    private final SplittableRandom random;

    public ZipfSampler(int numberOfKeys,
                       double alpha,
                       long seed) {
        if (numberOfKeys < 1) {
            throw new IllegalArgumentException("numberOfKeys");
        }
        if (!Double.isFinite(alpha) || alpha < 0) {
            throw new IllegalArgumentException("alpha");
        }

        this.random = new SplittableRandom(seed);
        this.cdf = new double[numberOfKeys];

        double total = 0.0;
        for (int i = 1; i <= numberOfKeys; i++) {
            total += Math.pow(i, -alpha);
        }

        double cumulative = 0.0;
        for (int i = 1; i <= numberOfKeys; i++) {
            cumulative += Math.pow(i, -alpha) / total;
            cdf[i - 1] = cumulative;
        }
        cdf[numberOfKeys - 1] = 1.0;
    }

    // Returns rank in [0, numberOfKeys).
    public int nextRank() {
        double u = random.nextDouble(); // [0, 1)
        int pos = Arrays.binarySearch(cdf, u);
        if (pos >= 0) {
            // When a random value equals a boundary,
            // choose that bucket.
            return pos;
        }
        return -pos - 1;
    }
}
```

This uses `O(K)` memory, `O(K)` precompute, and `O(log K)` per sample—unsuitable for building a CDF across billions of keys. For huge cardinalities, use alias tables, inverse-CDF approximations, tenant/rank stratification, or sampling from anonymized traces.

### 14.2. Mapping Ranks to Keys

```java
ZipfSampler sampler = new ZipfSampler(
    100_000,
    1.15,
    5602026L
);

for (int i = 0; i < 10; i++) {
    int rank = sampler.nextRank();
    String key = "order-" + rank;
    System.out.println(key);
}
```

For production-like tests, `rank → key` mapping must mirror the real partitioning schema. If ranks represent entity IDs while the partition key is `tenantId`, map entities back to tenants with realistic distributions.

### 14.3. Thread Safety

`SplittableRandom` is not thread-safe for concurrent sharing. Give **each worker its own sampler** with deterministically derived seeds or split streams; sharing one instance breaks randomness assumptions and reproducibility.

### 14.4. Same Seed Does Not Guarantee Identical Parallel Interleaving

Even with deterministic random sequences, OS thread scheduling shifts global interleaving. For strict replay, record a pre-generated request schedule (`operationId`, `intendedArrival`, `tenant/key`, `operationType`) or partition work deterministically across workers.

### 14.5. Metrics Verifying Generator Distribution

Before benchmarking, log:

```text
requested key count: 100000
alpha: 1.15
seed: 5602026
observed top1 share: ...
observed top10 share: ...
observed HHI: ...
observed effective cardinality: ...
requests generated: ...
```

Without verifying the *actually generated* distribution, a generator bug can silently send uniform load while the report claims "Zipf."

## 15. Two-Tier Generators: Hot Tenant and Hot Entity

Realistic multi-tenant traffic usually requires two levels:

```text
Pick tenant by traffic share
  -> Pick operation type
     -> Pick entity/key within tenant
        -> Build corresponding payload
```

### 15.1. Why Zipf on `orderId` Alone Can Mislead

Suppose individual `orderId`s spread evenly across shards, whereas production partitions by `tenantId`. Zipf over `orderId` creates scattered hot entities, while reality funnels all of them into one hot tenant partition.

### 15.2. Example Profile

```yaml
trafficProfile:
  name: "whale-tenant-checkout"
  totalOfferedQps: 20000
  tenantWeights:
    whaleA: 0.60
    whaleB: 0.15
    others: 0.25
  operations:
    pointRead: 0.35
    rangeReadLatest50: 0.20
    conditionalUpdate: 0.35
    insertEvent: 0.10
  withinTenant:
    keyPopularity: "zipf-like"
    alpha: 1.1
  burst:
    multiplier: 1.8
    durationSeconds: 120
```

This illustrative profile requires an actual implementation. Expand `others` across many distinct tenant IDs rather than funneling all 25% into one bucket.

### 15.3. Separate Hot Reads from Hot Writes

One item may receive 70% of reads while writes scatter evenly—or vice versa. Mixing them masks bottlenecks. Run at least three profiles: read-heavy, write-heavy, and mixed.

### 15.4. Transactions and Batches

Give multi-item batches/transactions realistic key correlation. A 20-key batch inside one shard behaves very differently from a batch spanning 20 shards in latency and coordination overhead.

## 16. Growing Large Partitions Over Time

Pre-seeding 1 million records statically does not fully capture the dynamics of **active growth**.

### 16.1. Append-Only History

```text
T0: tenant A has 100,000 events
T1: add 100,000 events
T2: add 1,000,000 events
T3: add 5,000,000 events
T4: query latest, query historical range, delete old
```

At each stage, measure partition bytes, read latency, write latency, compaction/index overhead, backup/repair time, and RTO.

### 16.2. Growth + Churn

A system may delete 80% of old rows while physical storage keeps growing due to tombstones and lagging compaction. Interleave inserts, updates, TTL expirations, and deletes; track both **logical rows** and **physical bytes**.

### 16.3. Large Payload Tails

Document sizes skew heavily: `p50=1 KB`, `p99=128 KB`. Sending only 1 KB payloads yields overly optimistic disk, network, serialization, and GC numbers. Mirror the payload size distribution.

### 16.4. Oversized Records

Test payloads exceeding engine document/item limits in test environments and confirm the app rejects or splits per contract. Never expect a NoSQL engine to shard one giant document across thousands of partitions automatically.

### 16.5. Larger Data Demands Broader Query Testing

- Latest-N via clustering/sort keys.
- Full end-to-end pagination.
- Date-range scans.
- Aggregations and counts.
- Secondary index lookups.
- Single-row/field updates.
- Batched deletes/TTLs.
- Backup, restore, repair, and rebalancing.

Never run a single point `GET` and conclude large partitions are harmless.

## 17. Querying Large Partitions: Practical Pitfalls

### 17.1. Unbounded Partition Scans

A query returning a tenant's entire history causes:

- Server memory/CPU spikes.
- Heavy network transfer.
- Client heap/GC pressure.
- Timeouts and retries.
- Cross-tenant noisy-neighbor impact.

Tests must enforce max rows/bytes, streaming pagination, and cancellation/deadlines.

### 17.2. Offset Pagination

Fetching page 100,000 by offset forces many engines to skip massive row counts with degraded performance. Keyset/continuation-token pagination usually scales better, yet requires consistency testing under concurrent inserts/updates.

### 17.3. Hot Historical Ranges

Events may be queried over "last 30 days," yet the partition key covers the whole tenant. Years of older rows inflate scan, index, and compaction costs even when the API asks for a short slice.

### 17.4. Tombstone-Heavy Reads

In LSM storage, reads must skip past tombstones/obsolete versions before returning live rows. Test **identical visible row counts** across varying tombstone ratios rather than live row counts alone.

### 17.5. Read Amplification During Compaction/Rebalancing

During disk compaction or shard movement, p99 climbs. Test under background maintenance rather than only on idle clusters, keeping stop conditions active to protect data.

## 18. Testing Hot Partitions in Cassandra

In Cassandra, the partition key determines token placement, and a logical partition can accumulate huge row/cell counts via clustering columns. Defining a "wide partition" depends on bytes, rows, tombstones, and access paths—there is no single magic threshold for every version and hardware profile.

### 18.1. A Schema Prone to Giant Partitions

```sql
CREATE TABLE events_by_tenant (
    tenant_id text,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC);
```

If Tenant A emits hundreds of millions of events keyed solely by `tenant_id`, every event lands in one logical partition. Clustering order speeds up latest-N reads yet leaves growth, compaction, streaming, and movement risks intact.

### 18.2. Time-Bucketing Pattern

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id text,
    day_bucket date,
    event_time timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC);
```

Partitioning by `(tenant_id, day_bucket)` bounds growth per day. **Yet if one tenant emits 20 million events/day**, even a daily bucket grows huge; hourly buckets or numeric striping may be required.

### 18.3. Minimum Before/After Checks

- Partition size p50/p99/max per tenant/bucket.
- Latest-N reads, date ranges, and pagination.
- Write p99 and tombstone warnings.
- Compactions, pending tasks, SSTable counts.
- Streaming/rebuild/decommission under realistic load.
- Per-DC RF, CL consistency, client retry rates.
- Query fan-out when spanning multiple day buckets.
- Data completeness after splits/migrations.

### 18.4. Token Skew and Key Cardinality

If partition keys have low cardinality, adding nodes cannot split one logical partition across independent write owners. Higher RF creates replica copies, not horizontal sharding of one tenant key.

### 18.5. Tombstones and TTLs

TTL-heavy event histories generate heavy tombstones and compaction load. Time-Window Compaction Strategy (TWCS) can help specific append-only time-series workloads; verify version, config, and query behavior rather than applying TWCS blindly to data with out-of-window updates.

### 18.6. Testing Anti-Entropy Repair

Huge partitions slow down repairs and streaming. Measure repair duration, disk/network I/O, snapshot sizes, and node replacement under skewed data—not merely query latency when healthy.

### 18.7. Do Not Rely on Full-Partition `COUNT(*)` as a Primary Test

Large `COUNT` queries burn cluster resources. Use partition metadata/metrics, ingest ledgers/manifests, or approved sampling; reserve full scans for quota-bounded test runs.

## 19. Testing Hot Keys and Hot Logical Partitions in DynamoDB

DynamoDB manages partition keys and physical partitions automatically. Adaptive capacity, split-for-heat, and on-demand modes absorb many patterns, yet a **hot item** or concentrated workload still faces limits tied to operation semantics, item size, indexes, and service constraints.

### 19.1. Concentrating Schema

```text
PK = TENANT#A
SK = ORDER#<id>
```

All orders for Tenant A share one logical partition-key value; physical placement and throughput depend on table/indexing and service behavior. Do not assume all requests sharing a partition key hit one rigid ceiling independent of sort keys—measure against your real workload and table mode.

### 19.2. Hot Items

```text
PK=INVENTORY#FLASHSALE
SK=STATE
```

All clients conditionally update the same item. Even with adaptive partitioning, mutations on **the exact same logical item** hit serialization and conflict ceilings. Test conditional failures, retries, logical success rates, and inventory invariants.

### 19.3. Write Sharding / Striping

Key pattern for append-only events:

```text
PK = TENANT#A#BUCKET#2026-11-14#STRIPE#03
SK = EVENT#<time>#<eventId>
```

Each event routes to a deterministic stripe via `eventId`/hash or policy. This spreads writes while forcing tenant/day queries to fan out across stripes, merge/sort, deduplicate, and paginate.

### 19.4. Testing GSI Hotspots

A well-distributed base table can still suffer a low-cardinality GSI partition key like `status="NEW"` or `campaignId="HOT"`. GSI writes and index maintenance trigger throttling and backpressure on the base table. Measure table and index capacity/latency separately.

### 19.5. Testing Capacity Modes

On-demand and provisioned modes enforce different scaling and burst policies. Benchmarks must record mode, prior load history, warm-up, and throttling rather than treating one request count as a universal quota.

### 19.6. Test DynamoDB Against the Real Managed API

DynamoDB Local helps verify condition logic yet does not faithfully simulate physical partition throughput, adaptive capacity, production throttling, or managed scaling. Hot-partition load tests need an approved AWS sandbox with rate and cost guards.

### 19.7. Acceptance Criteria

- Zero data loss or duplicate effects.
- Zero invalid inventory states.
- Per-tenant throttle budgets respected.
- GSI projection freshness within SLA.
- Consistent read/write policies upheld.
- Response p99 within SLO.
- Throughput scaling measured against shard counts and workload fingerprints.

## 20. MongoDB: Shard-Key Skew and Jumbo Ranges

In a MongoDB sharded cluster, balance depends on shard key choice, cardinality, chunk/range distribution, and the balancer. Replica-set secondaries scale reads/fault tolerance without splitting a single shard's primary writes.

### 20.1. Monotonically Increasing Range Shard Keys

An ever-increasing `createdAt` shard key funnels inserts into the highest range. Test sequential inserts, chunk splits/migrations, balancer progress, and write p99 on the shard holding the hottest range.

### 20.2. Hashed Shard Keys

Hashing spreads distinct values across shards and avoids monotonic range hotspots in many workloads. However, **identical shard-key values** still map to the same hash/routing unit; one hot tenant or key cannot be split simply by adding nodes.

### 20.3. Low Cardinality

A `status` shard key with 4 values balances poorly; a dominant `NEW` value creates a hot shard and huge indivisible chunks. Check cardinality and query targeting before picking a shard key.

### 20.4. Large / Jumbo Ranges

Skewed value distributions and chunk limits can produce chunks too big to split or move. Monitor balancer logs, chunk migration errors, per-range data size, and shard disk pressure—never test only on tiny 4-chunk clusters.

### 20.5. Query Targeting

A highly dispersed shard key improves write spread while forcing queries without the shard key to scatter-gather. Test both targeted point reads and scatter-gather queries instead of picking a shard key on write throughput alone.

### 20.6. Resharding Is a Business Migration

Changing shard keys on a live write workload involves protocols, capacity headroom, consistency, index constraints, and roll-forward/recovery plans. Benchmark resharding under skewed traffic, CDC/change streams, and before/after queries.

### 20.7. Measure per Shard, Not Just per `mongod` Process

Each shard is a replica set where primary and secondaries carry different roles. Per-node CPU alone hides shard primary write saturation when read preferences route reads elsewhere. Track sharded metadata, per-shard operations, and read/write concerns.

## 21. Redis Cluster: Slots and Hot Keys

Redis Cluster assigns keys across 16,384 hash slots owned by masters. A hot key maps to **one slot** and its owning master. Adding a master without resharding changes nothing for that traffic.

### 21.1. Hot Keys Are Invariant Under Resharding

```text
GET campaign:FLASHSALE
INCR campaign:FLASHSALE:views
```

If one key sees 100,000 ops/s, moving its slot to another master merely moves the hotspot—**it never splits the key itself**. Use local caches, sharded counters, aggregation, or domain-appropriate read fan-out.

### 21.2. Hot Slots Across Multiple Keys

One slot can host multiple hot keys. Equal slot counts per master do not prove equal bytes or QPS. Measure distribution per slot, master CPU/latency, and keyspace/command mixes.

### 21.3. Hash Tags

Keys sharing `{tenantA}` hash into the same slot under Redis Cluster rules. That enables multi-key operations within one slot, yet tagging every entity with the tenant creates a hot slot for whale tenants.

### 21.4. Large Keys Differ from Large Partitions

A giant Redis hash, list, or set spikes memory, reply sizes, command latency, and replication overhead. Test incremental `HSCAN` vs. `HGETALL` and measure memory/network—never run blocking full-key commands in production.

### 21.5. Expiration and Eviction

Hot keys can be evicted under memory limits or expire via TTL; test cache-miss storms hitting the source DB. Track hit ratios, backend amplification, warm-up, and TTL distributions.

### 21.6. Failover of a Hot Owner

When a hot master fails over, replica promotion and client redirects/reconnects can spark retry storms. Account for Redis Cluster's asynchronous replication data-loss semantics; never assume every ACKed counter increment is durably preserved across failovers unless guaranteed by the architecture.

## 22. Bigtable/HBase and Range-Sorted Storage

Sorted-key wide-column engines split ranges/tablets/regions. Sequential or timestamp-prefixed row keys funnel all new writes into the "last" range.

### 22.1. Anti-Pattern Example

```text
20261114T100000Z#tenantA#event1
20261114T100001Z#tenantA#event2
20261114T100002Z#tenantA#event3
```

The hotspot arises not from repeating one key, but because consecutive new keys land in one physical range.

### 22.2. Spreading Techniques

- Hash prefix derived from entity/event ID.
- Controlled salting or striping.
- Reversing key components where access patterns allow (not for every query).
- Explicit splits/range placement where supported.
- Time buckets paired with high-cardinality prefixes.

### 22.3. Tradeoffs

Adding a hash prefix forces time-range scans for a tenant to query multiple buckets and merge results. Measure **total fan-out cost and read p99**, not just write p99.

### 22.4. Tablet Splits Are Not Magic

Even with auto-splitting, a workload constantly writing to the newest range keeps creating a new hotspot after every split. Measure **sustained distribution** and latency across splits.

## 23. Elasticsearch/OpenSearch: Routing Skew and Shard Imbalance

An index with many primary shards using `tenantId` as a routing key funnels all of a whale tenant's documents into one shard.

### 23.1. Large Routed Shards

- Indexing lag and merge backlogs.
- Elevated search p99 on one shard.
- Disk watermarks and blocked relocations.
- High heap and segment counts.
- Hard-to-rebalance oversized shards.
- Single-tenant queries constrained to one overloaded shard.

### 23.2. Shard Count Does Not Equal Linear Throughput

Adding shards helps parallelism for some workloads while increasing metadata, heap, and coordination overhead. If routing pins a whale tenant to one shard, adding shards will not split that tenant's queries.

### 23.3. Search Read Amplification

A search fanning out to all shards has p99 bound by the slowest shard. Test hot routed queries, wildcard aggregations, background indexing, and refreshes/merges simultaneously.

### 23.4. Derived Data Correctness

Search indexes are usually projections. When reindexing or rebalancing under load, verify `sourceVersion`, deletes, missing/duplicate document IDs, and source-target watermarks; "cluster green" reflects allocation health, not business correctness.

## 24. When Caches Skew Data in Subtle Ways

Caches create two distinct regimes:

- **Hot cache hit:** one key gets heavy reads while the source DB stays mostly shielded.
- **Hot cache miss:** the hot key expires or evicts, sending thousands of simultaneous requests straight to the source DB.

### 24.1. Cache Stampedes

When a hot key's TTL expires, many clients recompute from the database together. Test:

- TTL expiration right during a traffic burst.
- Cold start of the entire cache cluster.
- Cache invalidation on source updates.
- Backend QPS amplification.
- Single-flight / request coalescing behavior.
- Stale-while-revalidate policies if allowed by domain.
- Negative caching / bypass behavior on missing values.

### 24.2. `NULL` and Negative Caching

For missing keys, caches may store a sentinel. Test that sentinels never collide with real values and that negative-cache TTLs do not hide newly created entities past freshness limits.

### 24.3. Watch Cache Consistency

"Cache all reads" makes p99 look great while serving out-of-contract stale data. Verify versions, TTLs, and invalidation—especially for inventory, pricing, and authorization.

## 25. When an Index, Coordinator, or Queue Is the Real Hotspot

Not every bottleneck is solved by changing the shard key.

### 25.1. Concentrated Coordinators

A misbalanced ingress node, leader, or API pod receives skewed traffic from a poor load balancer. DB partitions look balanced while request queues choke upstream.

### 25.2. Global Secondary Indexes

Base-table partitioning is clean while a secondary index keys only on `status`, concentrating index writes and lookups.

### 25.3. Shared Quotas

Account/region quotas or shared pool limits can throttle the whole workload. Separate `throttled due to table/index/account` from per-partition hotspots using official metrics.

### 25.4. External Dependencies

Requests funneling through one payment provider, lock manager, or single Kafka partition bottleneck there. Capture distributed traces/spans so low DB latency isn't overlooked when API p99 spikes.

### 25.5. Java Thread Pools

Client connection pools and executors with unbounded queues generate internal tail latency. Measure pool waits, in-flight counts, GC, retry amplification, and serialization CPU.

## 26. Correctness Under Load: High QPS with Wrong Data Is Still Failure

A workload hitting 20,000 req/s while dropping updates, creating duplicates, or letting inventory go negative has failed. Pair load tests with a **business correctness oracle**, not just HTTP 2xx counts.

### 26.1. Inventory Invariant

Starting with 100 units and zero restocks/releases:

\[
available + confirmedReservations = 100,\quad available \ge 0
\]

Enforce these invariants via conditional writes, transactions, or escrow per architecture—never merely check them post-test.

### 26.2. Operation Ledgers and Unknown Outcomes

Each logical command should carry a stable `operationId`, e.g.:

```json
{
  "operationId": "load-560-000001",
  "tenantId": "synthetic-whale",
  "entityId": "inventory:campaign42",
  "command": "reserve",
  "quantity": 1,
  "expectedVersion": 187
}
```

Post-load, classify:

- Logical operations submitted.
- Confirmed commits and conditional rejections.
- Timeouts/`UNKNOWN` outcomes requiring reconciliation.
- Effects present in the authoritative ledger.
- Duplicate operation IDs or effects.
- Source version monotonicity.
- Derived projection completeness up to watermark.

Never classify timeouts as "unwritten": the write may have committed while the ACK dropped.

### 26.3. CAS Conflicts Are Not Always Infrastructure Errors

On a hot item, competing clients updating an old version and getting conditional failures are **the invariant guard working as designed**. Reports must separate condition conflicts, throttling, infrastructure timeouts, and business rejections.

### 26.4. Retry Amplification

Post-timeout retries must reuse the exact same operation ID and dedup/transaction guard. Generating a new operation ID per retry can double business effects while making HTTP "success" counts look clean.

### 26.5. CDC Correctness

Hot partitions make outbox/Kafka consumers lag. Reconcile the source ledger against targets using event IDs, `sourceVersion`, and per-partition checkpoints. `lag=0` does not by itself prove zero historical gaps.

## 27. Verifying Consistency Under Hot Data

Overload tests must keep **production read/write semantics**:

- Cassandra: real consistency levels and LWTs per operation.
- MongoDB: real read concern, write concern, and read preference.
- DynamoDB: eventual vs. strong reads per table/API/index.
- Redis Cluster: async replication and failover semantics.
- Search/read models: eventual indexing/refresh and CDC freshness.

### 27.1. Never Weaken Consistency for Pretty Throughput

If production mandates majority-ACKed writes, benchmarking local single-replica writes tests a completely different safety and latency contract.

### 27.2. Stale Reads Differ from Lost Writes

A lagging replica returning `v11` instead of `v12` may comply with eventual reads. Proving data loss requires an authoritative read path and knowledge of acknowledged guarantees.

### 27.3. Read-Your-Writes

After committing `v12`, read back via the client/session. If the API promises read-your-writes, tests must use the required read/session policy rather than expecting eventual secondary reads to return the latest write.

### 27.4. Monotonic Reads During Rebalance

A client reading `v12` and then `v11` across different replicas violates session monotonicity if promised. Verify session watermarks, routing, and fallbacks.

### 27.5. Cross-Tenant Fairness

A whale tenant must not monopolize connection pools and starve small tenants. Track p99, throttle/error rates, and completed operations per tenant class.

## 28. End-to-End Pipeline Freshness and Backlogs

```mermaid
flowchart LR
  A["HTTP API"] --> B["NoSQL source"]
  B --> C["CDC / Outbox"]
  C --> D["Kafka topics"]
  D --> E["Java projector"]
  E --> F["Search / Read model"]
```

Database scale-out may look healthy while the broker partition for a whale tenant or a single projector worker chokes.

### 28.1. Three Milestones

```text
T_commit  : source commit
T_publish : event available for consumption
T_apply   : target applied event
```

Where clocks have reliable semantics:

\[
L_{\text{freshness}} = T_{\text{visible}}-T_{\text{commit}}
\]

Across multiple partitions or skewed clocks, rely on source offsets/watermarks and canary event IDs rather than untrusted wall-clock timestamps.

### 28.2. Hot Kafka Partitions

When broker key is `tenantId`, all events for a whale tenant land in one Kafka partition. Adding consumer workers does not parallelize a single partition within one consumer group.

### 28.3. Splitting Keys While Preserving Ordering

If splitting one aggregate's events across stripes, enforce version guards, sequencing/merge rules, or aggregate-level ordering. Never change partition keys purely for QPS at the cost of breaking business event ordering.

### 28.4. Measure Backlog Drain After Bursts

Report:

- Peak backlog depth.
- Age of oldest unprocessed event.
- Time to return within freshness SLO.
- Duplicate and dead-letter counts.
- Missing source positions.
- Projection revision matches.

## 29. Testing Scale-Out After Adding Nodes

An experiment:

1. Measure uniform and skewed baselines at \(N\) nodes.
2. Keep the skewed workload fixed and scale to \(N+\Delta N\).
3. Wait for data movement and replica catch-up to finish per protocol.
4. Verify RF, CL, quorum, and owner placement.
5. Re-run with the exact same offered load and dataset profile.
6. Compare completed QPS, p99, errors, hot-owner resource usage, and retries.
7. Measure migration impact, cost, and throughput.
8. Run a separate fault drill after redundancy is restored.

### 29.1. Scaling Efficiency

\[
S=\frac{\text{Committed throughput after}}{\text{Committed throughput before}}
\]

Compare under identical SLO, error, and correctness gates. An unsplittable hot key can keep \(S \approx 1\) even after doubling node count.

### 29.2. Balanced Bytes Do Not Equal Balanced Load

Disk usage per shard may look even while a hot tenant stays pinned to one owner; measure read/write QPS and latency per owner and key class.

### 29.3. When Replication Settings Also Change

If adding nodes while simultaneously raising RF or quorum, multiple variables changed. Document exact per-run semantics or test separately.

## 30. Testing During Rebalance or Node Replacement

```text
steady skew
 -> start shard/token/slot movement
 -> streaming/source-target catch-up
 -> ownership/routing handoff
 -> replica stabilization
 -> post-change steady skew
```

### 30.1. Data-Movement Metrics

- Network bytes/s and total bytes transferred.
- Disk I/O and compaction/merge backlogs.
- Destination disk headroom.
- Ownership/routing metadata state.
- Client redirects, retries, and pool wait times.
- Under-replicated ranges and replica lag.
- CDC connector positions.
- Cache warm-up post-cutover.

### 30.2. Huge Partitions Are Hard to Move

An oversized partition streams slowly, blows time budgets, or fills destination disks. Benchmark data movement using skewed sizes rather than uniform synthetic partitions.

### 30.3. Adding a Node Does Not Help Immediately

Some engines keep serving from the source owner until handoff completes. Measure when p99 actually improves rather than equating "new node UP" with instant throughput gain.

### 30.4. Never Force-Remove Just to Finish a Benchmark

If decommissioning is still streaming data, force-removal risks losing copies. Use documented recovery steps in staging with explicit risk approval.

## 31. Failure Tests When a Hot Owner Fails

A uniform cluster may survive losing one node while a skewed cluster collapses: losing the node carrying 60% of traffic pushes retry storms onto the new replica/owner.

### 31.1. Hot-Owner Failure Checks

- Which node/slot/shard/token owns the hot partition?
- Do required replicas and quorum survive?
- Are client backoff, jitter, and rate limits effective?
- Are there acknowledged writes with `UNKNOWN` outcomes?
- How long does cache rewarming take?
- Do small tenants stay served within SLO?
- How long do target CDC/read models take to catch up?
- What are p99 and error rates during outage and recovery?

### 31.2. Network Partition Tests

Losing quorum can reject writes to protect safety. Report availability and correctness separately instead of forcing 200s by lowering guarantees.

### 31.3. Failure-Domain Placement

If all replicas sit in one AZ, losing that AZ wipes out the entire replica set for the hot partition. Verify rack/AZ awareness, not just RF.

### 31.4. Never Run Ad Hoc Destructive Tests in Production

Fault injection belongs in staging with matching RF/topology, synthetic data, approved kill switches, and independent observability.

## 32. Salting, Striping, and Time Bucketing: Test the Downsides Too

### 32.1. Stripe Routing

\[
stripe=hash(entityId)\bmod S
\]

With \(S\) stripes, partition key becomes:

```text
tenantId#dayBucket#stripe
```

With a balanced hash and enough entities, writes spread evenly. However, queries must now locate records across stripes.

### 32.2. Do Not Blindly Split Hot Counters

A counter taking 100,000 increments/s can split into 32 subcounters summed on read. Yet if an invariant requires "total never exceeds 1,000," independent stripes risk overselling; use escrow/preallocated quotas, coordinators, or appropriate transaction protocols.

### 32.3. Time Bucketing

```text
tenantA#2026-11-14
tenantA#2026-11-15
```

Bounds historical partition growth, though a single flash-sale day may still grow huge. Test daily vs. hourly buckets against extreme tenant profiles.

### 32.4. Read Fan-Out

Querying 90 days × 16 stripes touches 1,440 logical partitions. Enforce bounded parallelism, merged keyset pagination, deduplication, and timeouts; measure read p99 and cost after improving writes.

### 32.5. Routing Versions and Migration

Changing stripe count `8 → 32` shifts `hash(id) % S` for most keys. Use layout versions, backfill + CDC catch-up, dual-reads, or controlled cutovers—never change `S` abruptly and orphan existing records.

### 32.6. Acceptance Criteria

- Did max-owner p99 and CPU drop?
- Did top-K share and HHI across partitions drop?
- Is the largest partition size bounded?
- Do fan-out read SLOs still pass?
- Zero duplicate or missing events?
- Consistency and atomic invariants preserved?
- Cost per committed operation acceptable?

## 33. When Not to Split a Hot Key

Not every hotspot can be split into multiple keys while keeping business semantics intact.

### 33.1. Global Atomic Invariants

A single inventory pool must prevent overselling. Splitting writes across 32 independent counters does not enforce a non-negative global sum. Options to evaluate include serial authoritative updates, preallocated escrow quotas, bounded partitioned reservations, or a controlled allocator.

### 33.2. Transaction Boundaries

An aggregate kept in one item enables single-item atomic updates. Splitting across items introduces cross-partition transactions with higher cost and availability complexity. Benchmarks must measure the full commit path, not isolated single-shard writes.

### 33.3. Ordering

`CREATED → PAID → REFUNDED` requires strict ordering and version guards. Striping an event stream can apply `REFUNDED` before `PAID` if consumers run concurrently without sequence semantics.

### 33.4. Alternatives When Not Splitting

- Per-tenant/per-key rate limiting and fairness.
- Batching/coalescing.
- Queuing to smooth burst throughput.
- Read caching / read replicas per contract.
- Reducing write amplification and unnecessary indexes.
- Preallocated escrow quotas.
- Separate SLAs for strictly serialized operations.
- Bounded backpressure and load shedding.

### 33.5. Safety Over QPS

Any optimization boosting throughput 5× while causing double charges or oversells is a **FAIL**, not a valid optimization.

## 34. Decision Table for Handling Skew

| Symptom | Likely Cause | Approaches to Test and Tradeoffs |
|---|---|---|
| One tenant drives most writes | Tenant-scoped partition key | Bucketing/striping, tenant quotas; higher fan-out |
| One item updated constantly | CAS/serial hot key | Batching/escrow/queuing; changes invariant boundaries |
| Latest range overloaded | Monotonically increasing keys | Hash prefixes/salts/splits; loses range locality |
| Cassandra partition tens of GB | Unbounded history | Time buckets/archiving/TTL; cross-bucket reads |
| Hot `status` GSI | Low-cardinality index key | Composite index/query redesign; backfill needed |
| Redis key with millions of members | Unbounded collection | Chunked keys/bounded scans; higher update complexity |
| Hot Redis slot | Hash-tag colocation | Rethink hash tags; multi-key constraints |
| Oversized search shard | Imbalanced routed tenant | Index/routing/reindex strategy; migration cost |
| Simultaneous cache expirations | Stampede | Single-flight/jitter/stale policy; staleness risk |
| Overloaded CDC Kafka partition | Tenant/event key | Repartition event flow; ordering risks |
| Adding nodes does not lift QPS | Single-key/owner/coordinator limit | Trace critical path; redesign |
| Very slow node replacement | Streaming giant partitions | Bounded size/headroom; migration planning |
| Tail latency climbs on deletes | Tombstones/compaction | TTL/retention/compaction tuning |
| Adding stripes slows reads | Excess fan-out | Read models/aggregates/cursors; higher cost |
| Retry storm kills service | Unbounded timeout retries | Budgets/jitter/breakers/idempotency |

## 35. Sample k6 Script Testing an HTTP API Under Skewed Load

You can use k6 to drive arrival-rate load against an **authorized load-test environment**. This is a guide example, not a script to point casually at production.

```javascript
import http from 'k6/http';
import { check } from 'k6';

const base = __ENV.BASE_URL;
if (!base || !base.includes('loadtest.internal')) {
  throw new Error('Explicit load-test BASE_URL required');
}

export const options = {
  scenarios: {
    skewed_reads: {
      executor: 'constant-arrival-rate',
      rate: 300,
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 40,
      maxVUs: 100,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(99)<500'],
  },
};

function chooseSyntheticKey() {
  if (Math.random() < 0.50) return 'hot-1';
  return 'cold-' + Math.floor(Math.random() * 9999);
}

export default function () {
  const id = chooseSyntheticKey();
  const res = http.get(base + '/synthetic/orders/' + id, {
    tags: { key_class: id === 'hot-1' ? 'hot' : 'cold' },
  });
  check(res, {
    'response code valid': r => r.status === 200,
  });
}
```

### 35.1. Limitations of This Example

- `Math.random()` does not guarantee deterministic replay. For strict replay, use a pre-seeded trace or PRNG.
- Substring-checking `BASE_URL` is *illustrative only*: real safeguards need endpoint allowlists, IAM/network blocks against production, and rate/cost caps.
- Arrival-rate executors require checking `dropped_iterations` and achieved rates; if k6 runs short of VUs, the DB never receives the intended offered load.
- Latency from scheduled arrival to completion differs from HTTP execution latency once started; watch for coordinated omission.
- This script tests reads only; it proves nothing about concurrent write correctness or replica failover.

### 35.2. Extending the Scenario

Build synthetic write scenarios with stable operation IDs and an authoritative verifier. Run separate skew, burst, and cooldown phases without triggering real external emails or payments.

## 36. Honest Before/After Comparison Tables

An **illustrative** report:

| Profile | Offered Writes/s | Completed Writes/s | Hot-Owner p99 | Error/Throttle | Integrity |
|---|---:|---:|---:|---:|---|
| Uniform | 20,000 | 19,980 | 20 ms | 0.1% | Pass |
| Zipf α=1.1 | 20,000 | 17,000 | 280 ms | 15% | Pass |
| Single key 60% | 20,000 | 9,000 | 1,200 ms | 55% | Pass |
| 16 stripes | 20,000 | 19,500 | 75 ms | 2.5% | Pass |
| 16 stripes + owner failure | 20,000 | 14,000 | 450 ms | 30% | Pass |

Numbers only illustrate reporting format—**they are not real measurements from any engine**. Marking Integrity `Pass` requires manifest/test evidence and a verified cutoff.

### 36.1. Apply Locked SLO Thresholds

If business SLOs require `p99 <= 100 ms` and `error <= 1%`, only the uniform run passes in this table. The 16-stripe profile still has 2.5% errors and cannot be declared a pass.

### 36.2. Never Let Mean Mask p99

A slow partition might hit only 1% of traffic, leaving mean latency low. Report p95/p99/p99.9 by class, sample counts, and error distributions.

### 36.3. Run-to-Run Statistics

One fast run proves nothing if variance is high. Repeat across seeds and profiles, record test versions/cluster state, and compare medians/tails alongside confidence and measurement caveats.

### 36.4. Cost and Fan-Out

Boosting write throughput with stripes can increase read fan-out, router CPU, and index/CDC costs. Report cost per logical **committed** operation rather than raw attempts/s.

## 37. Runbook for Testing Skew on Staging

### 37.1. Preflight

1. Verify exact test account, cluster, and network.
2. Confirm generator credentials lack DDL/admin rights.
3. Seed synthetic datasets/fixtures; record seed and schema version.
4. Snapshot topology: nodes, shards, RF, CL, zones, indexes, TTLs.
5. Verify backup/cleanup plans and cost caps for long runs.
6. Set total offered load, ramp-up, and stop conditions.
7. Lock acceptance SLOs and correctness invariants.
8. Enable server, client, and CDC observability.
9. Run a low-load baseline smoke test.
10. Assign an operator authorized to abort if shared resources are impacted.

### 37.2. During Each Phase

- Drive load per the recorded schedule.
- Measure offered, started, completed, retries, and conflicts.
- Record hot/medium/cold key classes and owner mappings.
- Capture p99/throughput/errors across stages.
- Watch queues, compaction, replication, and CDC lag.
- Verify canary operations and application invariants.
- Never reset counters mid-phase without recording it.
- End the phase once steady state or clear overload is observed.

### 37.3. Post-Phase

- Stop launching new operations.
- Wait for in-flight requests up to deadline.
- Reconcile timeouts and `UNKNOWN` outcomes via the ledger.
- Run the data verifier at a consistent cutoff.
- Check source-to-target projection completeness.
- Observe cooldown and backlog draining.
- Save reports, evidence, and manifests.
- Clean up synthetic data and revoke temporary credentials.

### 37.4. Stop Conditions

Example rules:

```yaml
stopIf:
  - "committed operation invariant violation"
  - "unexpected cross-tenant read/write"
  - "under-replicated ranges beyond risk budget"
  - "disk headroom below approved threshold"
  - "unbounded request queue/retry amplification"
  - "p99/error rate exceeds agreed safety gate"
  - "CDC missing source position cannot be reconciled"
  - "load generator tries to access non-test environment"
```

Never adopt illustrative lesson thresholds as default production settings.

## 38. Causal Bottleneck Analysis

A classic hotspot failure chain:

```mermaid
flowchart TD
  A["Whale tenant / hot key"] --> B["One logical partition owner"]
  B --> C["Write queue / CAS conflicts"]
  C --> D["p99 latency rises"]
  D --> E["Client timeouts + retries"]
  E --> B
  C --> F["CDC lag / compaction pressure"]
  F --> G["Stale read model"]
```

The test aims to connect the evidence chain:

- `TopKShare`/HHI climbs.
- Per-owner operations and queues climb.
- Owner CPU/disk/lock/CAS metrics spike abnormally.
- Latency spikes align with hot traffic.
- Retry attempts per logical operation climb.
- Switching between uniform and skewed profiles reproduces and clears the symptoms.

### 38.1. Do Not Conclude from Single Correlations

90% CPU coinciding with high p99 does not prove CPU is the bottleneck; index/lock/disk waits or GC can drive both. Use flame graphs, profiles, queue metrics, and controlled experiments where permitted.

### 38.2. Separate Root Cause from Amplification

The hot key is the root cause; the retry storm is the amplifier. Cutting retries restores short-term availability without splitting the partition. Report both short-term mitigations and long-term data-modeling fixes.

## 39. Testing Large Partitions with "Rare Yet Dangerous" Queries

Beyond everyday traffic, test infrequent heavy operations:

- Full tenant exports.
- Per-tenant GDPR/privacy deletions.
- Secondary index rebuilds.
- Schema backfills.
- Scanning tombstone-heavy ranges.
- Backing up/restoring a whale tenant.
- Streaming/moving ranges during node removal.
- Querying 5-year histories.
- Deep pagination to distant pages.
- Multi-day/multi-tenant counts and aggregations.
- Full-scan verification/reconciliation jobs.

### 39.1. These Operations Rarely Appear in Normal Traces

A 30-minute benchmark of hot `GET`s does not prove the cluster can decommission a node holding huge partitions tomorrow.

### 39.2. Enforce Resource Bounds

Exports and full scans need bounded batch sizes/parallelism, throttling, cancellation, memory caps, and checkpoint/resume. Never load a 100 GB partition into the Java heap.

### 39.3. Measure Completion Time

For rare batch jobs, request p99 is insufficient. Track job duration, bytes scanned, records/s, error recovery, checkpoint durability, and foreground SLO impact.

## 40. Testing Migration from Old Partition Key to New Key

Example migration:

```text
Old: PK = tenantId
New: PK = tenantId#dayBucket#stripe
```

### 40.1. Controlled Migration Path

1. Freeze contract/routing version and source authority.
2. Provision target collections, tables, and indexes.
3. Snapshot or scan the source at watermark \(W\).
4. Backfill keys using deterministic mapping.
5. Replay CDC from \(W\) so concurrent writes are never lost.
6. Compare stable IDs, revisions, and delete markers.
7. Test dual-read/projection logic and pagination.
8. Canary traffic on a subset of tenants.
9. Perform controlled cutover with rollback/roll-forward plans.
10. Decommission the old path only after retention/gap checks pass.

### 40.2. Faults to Inject Deliberately During Migration Tests

- Backfill interrupted at 70%.
- An event replayed twice.
- Event `v11` arriving after `v12`.
- Delete occurring between snapshot and CDC.
- A tenant crossing midnight bucket rollover.
- Stripe count changing during a rolling deploy.
- Old reader and new writer running concurrently.
- Client cursor holding an old routing version.
- Source and target returning different query orders.
- Node owning the new hotspot dropping connectivity.

### 40.3. Post-Migration Data Manifest

Verify `(tenantId, entityId, sourceVersion, deletedFlag)` at a consistent cutoff; matching row counts never prove one entity wasn't lost while another duplicated.

### 40.4. Never Rush Source Cleanup

The target may look full in one scan while CDC still has log gaps or unapplied tombstones. Source cleanup is its own approved operation with evidence—never an automatic post-copy step.

## 41. Multi-Tenant and Noisy-Neighbor Testing

A NoSQL cluster often serves thousands of tenants of vastly different sizes. The goal is upholding service policies, not necessarily giving every tenant identical QPS.

### 41.1. Illustrative Profile

- Tenant A: 65% QPS.
- Tenant B: 15%.
- 10 medium tenants: 15%.
- 5,000 small tenants: 5%.

### 41.2. Questions to Answer

- When Tenant A bursts, how much does p99 rise for B and small tenants?
- Does per-tenant rate limiting stop A before DB queues saturate?
- Can Tenant A exhaust all connections or partition quotas?
- Does data/model isolation hold when A splits across stripes?
- Does fair scheduling starve batch jobs?
- Do read-only degraded modes or retry caps shrink blast radius?

### 41.3. Throttling Is Not Automatically Failure

If Tenant A exceeds its contract quota and receives policy `429`s to protect B, that can be correct behavior. Verify `Retry-After`/backoff, idempotency, and total valid committed throughput.

### 41.4. Security Invariants Still Hold Under Load

Test concurrent multi-tenant access while routes and indexes shift. A request from B must never read or mutate A's records—even across driver retries, cache misses, or cursors resumed post-rebalance.

## 42. Observability and Alerting as Skew Grows Gradually

A partition does not become "too big" overnight if growth is measured continuously.

### 42.1. Essential Dashboard Panels

- Top-K tenant QPS/byte classes.
- Top-K logical partition sizes and growth rates.
- Max/median/p99 per-shard requests.
- Hot-owner CPU, disk I/O, and queues.
- Replication lag and under-replicated ranges.
- Compaction, tombstone, and repair backlogs.
- Cache hit ratio, stampedes, and miss amplification.
- Per-partition CDC lag and oldest event age.
- Query/read amplification, scanned bytes per returned row.
- p99 latency by hot/cold/tenant class.
- Connection pool waits, retries, and circuit-breaker trips.
- Retention, archive, and deletion backlogs.
- Scale-out efficiency post-change.
- Cost per committed operation.

### 42.2. Growth Forecasting

If the largest partition grows \(g\) GB/day toward a safe operational ceiling \(S_{\max}\):

\[
T_{\text{remaining}}\approx
\frac{S_{\max}-S_{\text{current}}}{g}
\]

This estimate assumes steady growth and an \(S_{\max}\) grounded in engine/hardware benchmarks—never confuse a self-imposed threshold with a vendor limit.

### 42.3. Trend- and Budget-Based Alerts

A large partition may be benign if rarely queried and within stream/recovery SLOs. Combine size, read latency, repair duration, disk headroom, daily growth, and business criticality into alerting rules.

### 42.4. Metric Cardinality

Never attach raw tenant IDs or user IDs to high-volume metric labels; use bucketing, exemplars, or access-controlled high-cardinality logs complying with privacy and security policies.

## 43. Common Pitfalls When Benchmarking Skew

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Uniform keys only | Misses hot tenants | Zipf/Pareto/whale profiles |
| Checking average CPU only | Hides saturated nodes | Max and per-owner telemetry |
| Measuring only successful QPS | Misses offered load and retries | Track attempts vs. logical completions |
| Testing 1 key / 1 record | Misses large-partition issues | Model growth and size distributions |
| Large data with zero traffic | Misses access skew | Cross-test size × QPS matrix |
| Closed-loop clients ignoring omissions | Load drops when DB slows | Open-loop + arrival schedule evidence |
| Not measuring generator saturation | Blames DB unfairly | Track dropped iterations and in-flight counts |
| Adding nodes and claiming linear scale | Hot key still pinned to one owner | Compare same-skew before/after |
| Checking bytes/shard only | QPS remains skewed | Track ops/shard/slot |
| Adding stripes without testing reads | Excessive read fan-out | Measure query p99 and cost |
| Blindly striping inventory counters | Overselling | Invariant-aware escrow/coordination |
| Expiring all key TTLs together | Cache stampede | Jitter and single-flight |
| Lowering CL/quorum for benchmarks | Changes safety contract | Keep production semantics |
| Retrying with a fresh `operationId` | Duplicate effects | Stable IDs and idempotent replay |
| Skipping node failover | Recovery storms unmeasured | Sandbox fault scenarios |
| Ignoring CDC | Source passes while projections lag | Per-partition watermarks |
| Skipping deletes/tombstones | Data resurrection | Versioned deletion ledgers |
| Relying on row counts alone | Missing + duplicate cancel out | Stable ID manifests |
| Unthrottled concurrent full-scan verifier | Verifier creates new hotspot | Bounded verification |
| Single seed only | Overfits one distribution | Multiple reproducible runs |
| Not saving configs/versions | Unreproducible results | Test manifests and artifacts |
| No acceptance SLOs | Subjective pass/fail | Explicit pass/fail gates |
| Generating load against prod | Live outage risk | Isolated authorized targets |

## 44. End-to-End Lab: From Uniform Load to a Whale Tenant

Suppose an order-management system has:

- Java API with create/update order.
- Cassandra storing `events_by_tenant`.
- DynamoDB managing `inventory` via conditional updates.
- Redis Cluster as cache.
- Kafka carrying outbox events.
- Search index as read model.

Lab goal: **measure the impact when 1 tenant grows huge**, fix the data model to preserve availability, and prove zero correctness violations.

### 44.1. Initial Design

```text
Cassandra:
  partition key = tenant_id
  clustering key = event_time, event_id

DynamoDB:
  inventory key = campaign_id

Redis:
  cache key = tenant:{tenantId}:summary

Kafka:
  event partition key = tenant_id
```

Initial distribution:

```text
10,000 tenants
50 million historical events
200 concurrent clients
80% point read, 20% writes
uniform traffic
```

Then introduce the whale tenant:

```text
tenant=WHALE:
  60% events/writes
  30% reads
  history +10 million events over load fixture
  high delete/TTL churn
```

Figures illustrate how to structure a lab—never run this scale on a laptop or shared environment.

### 44.2. Pre-Test Predictions

- Cassandra's tenant partition balloons.
- Conditional updates on the campaign inventory key turn into a hot item.
- Redis summary key runs hot and stampedes on expiry.
- Kafka's tenant partition builds a backlog.
- Source DB write p99 and target freshness degrade far worse than cluster-average CPU suggests.

Document hypotheses and expected failure modes **before** running.

### 44.3. Illustrative Acceptance Criteria

- Committed throughput meets target offered load.
- Write and read p99 stay within agreed budgets.
- Zero inventory oversells.
- Duplicate logical effects = 0.
- Zero missing source events up to watermark `W`.
- Other tenants retain their fairness SLO.
- Largest partition stays within size/growth budget.
- Node replacement/repair completes within agreed recovery window.
- Sandbox and external side effects remain isolated.

### 44.4. Step-by-Step Execution

1. Build the uniform dataset and save a checkpoint snapshot.
2. Run baseline warm-up and steady state.
3. Generate seeded skewed requests.
4. Grow the whale partition in phases.
5. Capture metrics and the operation ledger.
6. Trigger Redis cache expiration mid-burst.
7. Stop load and verify source, events, and projections.
8. Design Cassandra day/hour buckets + stripes.
9. Decouple summary cache/read models from the hot mutation path.
10. For inventory, alter concurrency strategy only if stock invariants stay intact.
11. Backfill from old keys, replay CDC, and validate.
12. Re-run the exact same workload/seed and compare metrics and cost.
13. Drill hot-owner failure in staging.
14. Document residual bottlenecks and follow-up remediations.

### 44.5. Why Changing Cassandra's Partition Key Alone Is Not Enough

Even once Cassandra history is bucketed, the DynamoDB inventory hot item and Kafka tenant partition can still bottleneck. Optimize the **end-to-end critical path**, not just one datastore.

### 44.6. Lab Reporting Format

```yaml
exercise: "skew-and-large-partition"
dataset:
  seed: 5602026
  totalRows: 50000000
  whaleTenantFraction: 0.60
  payloadProfile: "representative-mixed-sizes"
cluster:
  engineVersions: "record-exact-versions"
  nodesAndZones: "record-topology"
  consistency: "record-per-operation"
load:
  arrivalModel: "open-loop"
  expectedQps: 20000
  actualStartedQps: "measured"
  completedCommittedQps: "measured"
skew:
  topOneKeyShare: "measured"
  topOneTenantShare: "measured"
  partitionSizeP99Bytes: "measured"
  largestPartitionBytes: "measured"
outcomes:
  hotWriteP99Ms: "measured"
  coldReadP99Ms: "measured"
  retryAmplification: "measured"
  maxQueueDepth: "measured"
  cdcLagAtPeak: "measured"
  backlogDrainSeconds: "measured"
  correctness: "PASSED/FAILED/UNVERIFIED"
evidence:
  requestSchedule: "artifact-reference"
  operationLedger: "artifact-reference"
  sourceTargetManifest: "artifact-reference"
  tracesAndMetrics: "artifact-reference"
decision:
  rollout: "go/no-go"
  knownRisks: "documented"
```

## 45. Hands-On Exercises

### Exercise 1 — Distinguish Two Types of Skew

One partition holds 50 GB of history yet sees rare queries; another holds 10 KB and takes 50,000 writes/s.

**Task:** Classify data skew vs. access skew and propose distinct metrics and tests.

### Exercise 2 — Average CPU Hiding a Hotspot

Eight nodes show CPU `[95,25,25,25,25,25,25,25]%`.

**Task:** Compute the mean, explain why cluster-wide metrics fail here, and identify which node to investigate.

### Exercise 3 — Hot Partition Capacity

One partition handles at most 3,000 writes/s within SLO and receives 60% of traffic.

**Task:** Estimate the upper bound on total writes/s holding distribution fixed before other limits bind.

### Exercise 4 — Top-K Share

Out of 1 million requests, the top 10 keys receive 700,000 requests.

**Task:** Compute the top-10 share and explain why counting physical shards cannot explain throughput.

### Exercise 5 — HHI

Four keys carry traffic shares `0.4, 0.3, 0.2, 0.1`.

**Task:** Compute HHI and effective key count; compare against 4 uniform keys.

### Exercise 6 — Zipf Alpha

Generate 100,000 requests across 1,000 keys with `α=0`, `0.8`, and `1.2`.

**Task:** Measure top-1 share, top-10 share, and p99 on a test cluster.

### Exercise 7 — Seeded Generator

Use the lesson's Java 17 `ZipfSampler`.

**Task:** Verify repeatability with one worker and one seed; explain why multi-threaded interleaving may not stay deterministically identical.

### Exercise 8 — Coordinated Omission

A client sends the next request only after the previous response finishes.

**Task:** Explain why request rate drops when the server slows down; design an open-loop test with bounded in-flight load.

### Exercise 9 — Offered vs. Actual

A generator targets 20,000 QPS yet starts only 12,000 and completes 10,000.

**Task:** Report all three numbers accurately, locate client vs. server bottlenecks, and account for dropped requests.

### Exercise 10 — Retry Amplification

1 million logical commands trigger 2.4 million attempts.

**Task:** Compute retry amplification and describe the risk if each retry mints a new `operationId`.

### Exercise 11 — Whale Tenant

One tenant drives 70% of writes while 9,999 tenants share 30%.

**Task:** Build a two-tier tenant→entity profile and test fairness for 10 small tenants.

### Exercise 12 — Large Partition Growth

A tenant generates 200,000 events/day at 1 KB average payload.

**Task:** Estimate 30-day and 365-day growth, adding index, compaction, and RF headroom.

### Exercise 13 — Churn and Tombstones

A partition holds 10 million historical rows, 80% TTL-expired.

**Task:** Measure logical vs. physical size, tombstone-heavy read latency, and compaction/repair impact.

### Exercise 14 — Cassandra Schema

Given `PRIMARY KEY((tenant_id), event_time)`, Tenant A accumulates 50 million events.

**Task:** Design `(tenant_id, day_bucket)`, state when striping becomes necessary, and test read fan-out.

### Exercise 15 — Cassandra CL

RF=3, app uses `LOCAL_QUORUM`. When the hot replica/node drops, a surviving replica lags.

**Task:** Design availability/safety tests preserving the consistency contract without silently downgrading CL.

### Exercise 16 — DynamoDB Hot Item

One flash-sale inventory item receives 10,000 conditional updates/s.

**Task:** Separate adaptive partitioning from single-item update conflicts; propose batching/escrow if stock invariants permit.

### Exercise 17 — DynamoDB GSI

Base primary keys balance well, yet a GSI partition key is `status` where 95% of items are `NEW`.

**Task:** Explain the GSI hotspot and test a composite index key along with query tradeoffs.

### Exercise 18 — MongoDB Range Hotspot

Shard key `createdAt` increases monotonically.

**Task:** Build a monotonic-load benchmark and inspect chunk/range distribution and balancer latency.

### Exercise 19 — MongoDB Hashed Key

Switch to a hashed shard key on `tenantId`.

**Task:** Why can a single hot tenant hotspot still persist? Design an alternative partitioning scheme and test query targeting.

### Exercise 20 — Redis Hash Tags

All keys for Tenant A include `{tenantA}`.

**Task:** Analyze how multi-key convenience trades off against a slot hotspot; choose an alternative fitting operations.

### Exercise 21 — Redis Large Key

A Redis hash holds 2 million fields and the API calls `HGETALL`.

**Task:** Assess response, memory, and network risks; test bounded scanning and schema splitting.

### Exercise 22 — Bigtable Monotonic Row Keys

All row keys start with an ascending timestamp.

**Task:** Why does the final tablet stay hot, and how does adding a hash prefix alter range scans?

### Exercise 23 — OpenSearch Routed Tenant

A large tenant holds 40% of documents and custom routing places all of them on one primary shard.

**Task:** Measure shard size, indexing, and search p99; test an alternative routing strategy and verify `sourceVersion`.

### Exercise 24 — Cache Stampede

A hot cache key TTL expires while 5,000 readers are active.

**Task:** Compare backend QPS before and after adding single-flight, TTL jitter, and bounded fallbacks.

### Exercise 25 — Read Fan-Out

One query spans 90 days × 16 stripes.

**Task:** Calculate max partitions touched; propose merge pagination and bounded concurrency.

### Exercise 26 — Splitting Inventory Counters

Someone proposes splitting a 1,000-unit stock counter into 32 subcounters to boost QPS.

**Task:** Prove how the non-negative global invariant can break; design escrow quotas or authoritative reservations.

### Exercise 27 — CDC Partition Hotspot

Kafka keys by `tenantId`, and a whale tenant produces 70% of events.

**Task:** Explain why adding consumers does not split one partition; design event partitioning with ordering/version guards.

### Exercise 28 — Overload and Recovery

A 3× burst for 5 minutes builds a 2-million-event backlog.

**Task:** Measure backlog drain time, freshness SLO, and reconciliation of missing source positions.

### Exercise 29 — Scale-Out Fails to Scale

Expanding from 4 to 8 nodes lifts QPS by only 3%.

**Task:** Narrow down hot keys, coordinators, GSIs, caches, and CDC, then propose an experiment to test each hypothesis.

### Exercise 30 — Rebalancing a Large Partition

A 150 GB partition must stream during node removal.

**Task:** Model bandwidth/disk headroom, stop conditions, and post-change data manifests.

### Exercise 31 — Hot-Owner Failover

The owner serving 60% of writes crashes mid-peak.

**Task:** Measure quorum/availability, retries, unknown commits, idempotency, small-tenant p99, and recovery.

### Exercise 32 — Count Matches, Keys Drift Post-Migration

After changing shard keys, global row counts match while 1,000 IDs vanished and 1,000 IDs duplicated.

**Task:** Design a same-watermark ID manifest, revision/checksum checks, and reconciliation workflow.

### Exercise 33 — Mixed-Size Workload

Real data has `p50=1 KB` and `p99=128 KB`, yet the benchmark sends 1 KB payloads exclusively.

**Task:** List false conclusions across network, disk, GC, streaming, and read amplification.

### Exercise 34 — Multi-Phase Suite

**Task:** Design 9 phases covering uniform, Pareto, Zipf, hot key, whale, monotonic, burst, scale-out, and fault injection; specify seeds, metrics, expected results, and stop gates.

### Exercise 35 — Full-Stack Project

A Java API uses Cassandra as source, DynamoDB for inventory, Redis for caching, Kafka CDC, and an OpenSearch read model.

**Task:** Write a test charter, generator, data-growth profiles, business invariants, per-system metrics, end-to-end watermark verifier, report, and improved partition architecture.

## 46. Design and Execution Checklist

### Workload Definition

- [ ] Distinguished data skew from access skew?
- [ ] Identified hot keys/tenants/partitions/ranges/shards/nodes?
- [ ] Defined partition/shard units per the **real engine**?
- [ ] Specified tenant/key/partition counts and record sizes?
- [ ] Modeled top-K share, Zipf, Pareto, and monotonic profiles?
- [ ] Included realistic read/write/scan/query mixes?
- [ ] Included traffic peaks/bursts and time growth?
- [ ] Included TTLs, deletes, updates, and historical churn?
- [ ] Included indexes and downstream CDC workloads?
- [ ] Covered large-partition and large-item boundary cases?

### Data Generation

- [ ] Generator seeded and versioned?
- [ ] Entity→tenant→partition mapping accurate?
- [ ] Dataset manifest and representative scale recorded?
- [ ] Payload size distribution matches p50/p99/max?
- [ ] Zero raw PII or production credentials?
- [ ] Included tiny/medium/large/whale partitions?
- [ ] Simulated growth over time instead of bulk seeding only?
- [ ] Tested TTLs, tombstones, and compaction?
- [ ] Verified the **actually generated** distribution?

### Load Execution

- [ ] Offered, arrived, and completed QPS tracked separately?
- [ ] Generator free of CPU/VU/connection bottlenecks?
- [ ] Checked for coordinated omission?
- [ ] In-flight, backlogs, and timeouts bounded?
- [ ] p95/p99/p99.9 measured per key/tenant/operation class?
- [ ] Per-node/shard/slot/partition telemetry captured?
- [ ] Max CPU/I/O/queue tracked, not just cluster means?
- [ ] Retry amplification and condition conflicts tracked?
- [ ] Small-tenant fairness verified?
- [ ] Cooldown/backlog drain phase included?
- [ ] Stop conditions and abort owner assigned?

### Large Partitions and Migrations

- [ ] Size p50/p99/max and growth forecast recorded?
- [ ] Latest-N, historical range, pagination, and full scans tested?
- [ ] Tombstone-heavy and large-payload tests included?
- [ ] Repair/streaming/rebalance/backup impact measured?
- [ ] RF/CL/quorum/failure domains verified?
- [ ] Time buckets, stripes, or hash prefixes tested where relevant?
- [ ] Read fan-out and cursor merge complexity measured?
- [ ] Routing versions and dual-read/backfill/CDC plans ready?
- [ ] Splitting keys never broke atomic, ordering, or global invariants?
- [ ] Post-migration source-target manifest verified?
- [ ] No forced source removal/cleanup prior to readiness?

### Engine-Specific Checks

- [ ] Cassandra partitions, keyspaces, CL, repair, and tombstones verified?
- [ ] DynamoDB hot items, adaptive capacity, GSIs, and capacity modes tested on real service where needed?
- [ ] MongoDB shard keys, ranges, chunk balancer, and query targeting measured?
- [ ] Redis 16,384 slots, hash tags, hot keys, large keys, and failover tested?
- [ ] Bigtable/HBase row-key range hotspots tested?
- [ ] Search shard routing, index allocation, and `sourceVersion` tested?
- [ ] Cache stampedes and backend load amplification measured?
- [ ] Kafka source offsets, consumer lag, and ordering tested?

### Correctness and Acceptance

- [ ] Stable operation IDs and commit outcome ledger present?
- [ ] CAS/transaction/escrow invariants checked?
- [ ] Timeouts and unknown commits reconciled?
- [ ] Retries create zero duplicate business effects?
- [ ] Zero lost events or CDC gaps up to watermark?
- [ ] Deletes/tombstones never resurrect?
- [ ] Same-cutoff IDs/revisions/checksums verified post-migration?
- [ ] Tenant authorization and cross-tenant isolation tests pass?
- [ ] Business p99/error SLOs and recovery budgets met?
- [ ] Report retains seeds, configs, topology, versions, and evidence?
- [ ] Before/after compared under identical workload fingerprints?
- [ ] Untested scope limitations documented explicitly?

## 47. References

When implementing benchmarks for a specific product, consult documentation for your **exact server and driver version**, as shard placement, adaptive capacity, quotas, admin tools, and partition limits evolve across releases.

- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — partition keys, clustering, compaction, repair, and metrics.
- [Apache Cassandra Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/) — query-driven partition design.
- [AWS DynamoDB Developer Guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Introduction.html) — partition keys, adaptive capacity, capacity modes.
- [DynamoDB Best Practices for Partition Keys](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html) — partition key distribution.
- [DynamoDB Global Secondary Indexes](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/GSI.html) — index keys and consistency.
- [MongoDB Sharding](https://www.mongodb.com/docs/manual/sharding/) — shard keys, balancer, routing.
- [MongoDB Shard Key Considerations](https://www.mongodb.com/docs/manual/core/sharding-choose-a-shard-key/) — cardinality, frequency, monotonic patterns.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — slots and hash tags.
- [Redis Latency Monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/) — latency diagnostics.
- [Cloud Bigtable Schema Design](https://cloud.google.com/bigtable/docs/schema-design) — row keys, hotspots, and scan patterns.
- [Apache HBase Reference Guide](https://hbase.apache.org/book.html) — regions, row-key design, compaction.
- [Elasticsearch Shards and Replicas](https://www.elastic.co/guide/en/elasticsearch/reference/current/scalability.html) — shard distribution and scaling.
- [OpenSearch Documentation](https://docs.opensearch.org/latest/) — shard allocation, routing, and index performance.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/) — broker partitions, consumer groups, and offset handling.
- [Grafana k6 Documentation](https://grafana.com/docs/k6/latest/) — arrival-rate executors, metrics, thresholds.
- [Java 17 SplittableRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/SplittableRandom.html) — pseudo-random generators.
- [OpenTelemetry](https://opentelemetry.io/docs/) — client, service, and database span traces/metrics.
- [Google SRE Books](https://sre.google/books/) — SLO/error budgets, overload, capacity, and incident response.
- [Designing Data-Intensive Applications](https://dataintensive.net/) — replication, partitioning, load skew, and correctness.

This material uses illustrative models and commands. Never treat example figures, configs, or thresholds as official quotas for Cassandra, DynamoDB, MongoDB, or Redis. Capacity and failure tests must run in approved environments with explicit resource caps.

## 48. Conclusion

In NoSQL systems, **skewed data and hotspots cannot be detected reliably from average CPU or aggregate QPS alone**. One single key, one giant tenant, one newest key range, or one partition growing over years can dictate p99 latency, availability, compaction, replica repair, and recovery time for the entire cluster.

A trustworthy testing methodology includes:

1. **Realistic workload modeling:** distinguish data skew, access skew, tenant skew, temporal skew, and hot ranges; use uniform as baseline, then drive Pareto/Zipf/monotonic/burst profiles.
2. **Measuring by real distribution unit:** key, logical partition, token, shard, slot, physical owner, tenant, and downstream event partition.
3. **Testing large-partition growth:** hot writes, history, TTLs/tombstones, scans, repairs, rebalances, backups, and migrations.
4. **Honest load measurement:** offered vs. started vs. completed ops, open-loop / coordinated omission checks, retry amplification, p99/p99.9, and generator saturation checks.
5. **Zero compromise on correctness:** verify operation IDs, CAS/transactions/escrow, `sourceVersion`, tombstones, source-to-target CDC watermarks, and tenant isolation.
6. **Before/after under equal conditions:** adding nodes or stripes succeeds only when it cools hotspots without breaking read SLOs, invariants, cost budgets, or recovery behavior.
7. **Controlled fault drills:** hot-partition owners can crash at peak; measure quorum, retries, failover, and backlog draining safely without endangering production.
8. **Evidence-based decisions:** size distributions, hot-owner resource metrics, per-class latency, query fan-out, and reproducible reports matter far more than "the benchmark ran."

Before approving any new partition-key design, ask:

> **"If one tenant suddenly sends most of the traffic, one partition grows tenfold, hot cache keys expire simultaneously, and the node holding that data fails, does the system preserve data correctness, serve other tenants within SLO, and recover using a rehearsed runbook?"**

Only when answered with **realistic workload data, reproducible benchmarks, invariant checks, per-partition observability, and controlled fault experiments** does a team turn "a scalable NoSQL system" from a wish into a verified engineering property.









