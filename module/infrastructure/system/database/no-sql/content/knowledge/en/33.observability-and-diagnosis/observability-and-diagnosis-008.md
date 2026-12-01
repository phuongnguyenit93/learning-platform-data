# Identifying Hot Spots, Large Partitions, and Uneven Distribution

A 12-node NoSQL cluster does not automatically provide 12× the capacity of a single node. If 50% of write traffic hits **one partition key**, if a **huge data partition** forces queries to scan many SSTables and tombstones, or if 60% of data lands on one **physical shard**, some nodes can saturate while others sit nearly idle. Adding more nodes then only increases cost without fixing the actual bottleneck.

To operate NoSQL effectively, you must identify three categories of issues:

1. **Hot spots:** a key, partition, shard, index, or endpoint receiving disproportionate traffic or cost.
2. **Large/wide partitions:** a logical data unit accumulating excessive rows, columns, bytes, versions, or tombstones.
3. **Skew/imbalance:** uneven data, request rates, CPU, disk, IOPS, network, or data ownership across nodes.

These phenomena relate to one another yet are **not synonymous**. A partition can be huge yet rarely read. A key occupying only a few bytes can run red-hot receiving 100,000 writes/sec. A shard holding little data can still overload if it owns popular keys.

This lesson belongs to the **Observability and Diagnosis** chapter of **Database No SQL**. The focus is building a disciplined reasoning chain:

**Observe symptoms → isolate the affected layer → measure skew → identify the key/partition/query shape driving load → verify root cause → pick the right remediation → re-measure and prevent recurrence.**

> **Principle:** never conclude "we lack resources" just because one node has high CPU, and never conclude "balanced" just because node counts or partition counts look even. Measure **actual work and latency per failure domain**, side by side with data size and access patterns.

---

## 1. A Realistic Scenario

Suppose a commerce service uses MongoDB for orders, Cassandra for event history, Redis for caching, and a search index.

The overview dashboard shows:

```text
Total requests: 60,000/s
Cluster average CPU: 38%
Average disk usage: 52%
API p99: 1,200 ms, breaching the 200 ms SLO
```

Seeing 38% average CPU, it is tempting to assume the cluster has ample headroom.

Yet inspecting per-node metrics reveals:

| Node | CPU | Reads/s | Writes/s | Disk used | p99 read |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 95% | 25,000 | 3,200 | 48% | 1,250 ms |
| B | 28% | 4,000 | 350 | 51% | 35 ms |
| C | 32% | 5,000 | 390 | 54% | 40 ms |
| D | 30% | 4,500 | 420 | 49% | 38 ms |
| E | 25% | 3,700 | 340 | 57% | 33 ms |
| F | 27% | 3,800 | 370 | 53% | 36 ms |

These numbers are **hypothetical examples**. The clue to investigate is not average CPU, but that **Node A exhibits dramatically higher load and latency**.

Several causes are possible:

- One product is read heavily and every `GET` lands on the same Redis slot.
- One giant tenant routes all its queries to a partition owned by Node A.
- Shard A holds more data than other shards.
- Node A is compacting or warming a cold cache.
- Client routing favors Node A abnormally.
- Node A hosts a large index shard running an expensive full-text query.
- A shared resource such as NIC or disk—not CPU—is constrained.
- Network issues to A trigger driver retries, amplifying request pressure.

You need evidence to distinguish these cases before changing architecture.

---

## 2. Terminology: Key, Logical Partition, Shard, Replica, and Node

| Term | Meaning | Example |
| --- | --- | --- |
| **Logical key** | Identifier of an item/document or value | `product:sku-001` |
| **Partition key** | Value governing logical data grouping/routing | `(tenantId, customerId)` |
| **Logical partition** | Dataset sharing one partition key | All orders of customer 42 |
| **Physical shard/tablet/token range** | Distribution unit inside the storage cluster | One chunk/range on shard A |
| **Replica** | Data copy maintained by the engine | One of three Cassandra replicas |
| **Node/host** | Machine/process holding resources | MongoDB shard member, Cassandra node |
| **Coordinator/router** | Component routing or merging results | `mongos`, Cassandra coordinator |
| **Cache slot** | Key routing unit in a cache cluster | Redis Cluster hash slot |
| **Index shard** | Partition of a search index | OpenSearch primary shard |
| **Failure domain** | Group that can fail together | Host, rack, AZ, region |

### 2.1. Why Use the Exact Unit?

A Cassandra table has millions of logical partitions across only dozens of nodes. A Redis hash slot holds many keys. A MongoDB shard can be a multi-node replica set. Saying "10 partitions" without specifying what kind of partition makes diagnosis ambiguous.

### 2.2. Counting Replicas Differs From Counting Owners

A partition with `RF=3` does not mean three replicas split writes evenly or each write costs one-third. Replication follows distinct consistency and write paths; analyze per engine and consistency level.

---

## 3. Four Skew Dimensions to Separate

Examine at least four distributions:

1. **Capacity:** bytes, records, and partitions per shard, node, and disk.
2. **Traffic:** reads/s, writes/s, requests/s, and payload bytes/s.
3. **Work:** rows/keys examined, CPU, IOPS, compaction, and index updates.
4. **Latency and errors:** p95/p99, timeouts, throttling, retries, and queues.

Example:

```text
Node A: 10% disk bytes, 50% read QPS, 80% CPU
Node B: 30% disk bytes, 10% read QPS, 15% CPU
```

B holds more data, yet A is the **hot spot breaching the SLO**.

### 3.1. Balanced Storage Does Not Guarantee Balanced Load

Hash partitioning may spread records evenly, yet one viral key still draws most requests.

### 3.2. Balanced Load Does Not Guarantee Balanced Storage

Two nodes handle identical QPS, yet one sits at 90% disk and risks filling up during compaction, backups, or rebuilds.

### 3.3. Balanced CPU Does Not Guarantee Balanced Latency

A node with high network RTT, deep queues, or high disk latency can have terrible p99 despite low CPU.

---

## 4. Classifying Hot Spots

| Type | Symptom | Example | Investigation path |
| --- | --- | --- | --- |
| **Hot read key** | High GET/s on one key | Viral product | Cache locality, read copies |
| **Hot write key** | High Update/INCR/s on one key | View counter, stock | Write authority, contention |
| **Hot logical partition** | One partition key draws heavy queries | Large tenant | Partition-key model, bucketing |
| **Wide/large partition** | Many rows/cells/bytes in one partition | 8-year customer history | Partition width, TTL, bucketing |
| **Hot physical shard** | One shard bears high CPU/IOPS/QPS | Multiple hot keys co-located | Placement, rebalancing |
| **Hot replica** | One replica serves more reads than peers | Client prefers one replica | Read preference, routing |
| **Hot index range** | Writes cluster at head/tail of index | Monotonic range shard key | Shard/range-key design |
| **Hot secondary index** | Low-cardinality GSI/index key | `status=ACTIVE` | Index partition-key skew |
| **Hot coordinator** | One node handles heavy fan-out | Skewed client routing | Client/driver load balancing |
| **Hot cache slot** | Redis slot holds a very hot key | `catalog:global` | Slot owner and hash tags |
| **Noisy tenant** | One tenant consumes most resources | Enterprise bulk job | Quotas, isolation |
| **Hot endpoint** | Continuous API polling/retries | `/orders/status` | Client behavior, rate limits |
| **Background pressure** | Compaction/index builds concentrated on node | Rebuilds/search merges | Schedulers and resource budgets |

A symptom like "Node A CPU 98%" does not tell you which type it is. Determine whether CPU is serving reads, writes, compaction, indexing, or retries.

---

## 5. How Do Hot Keys and Hot Partitions Differ?

A **hot key** may be a tiny single value, whereas a **hot partition** is a dataset sharing a routing key.

Redis example:

```text
GET product:sku-001   40,000/s
GET product:sku-002       70/s
GET product:sku-003       50/s
```

A single key absorbs almost all load.

Cassandra example:

```text
Partition (tenant=t1, customer=c42):
  2,400,000 clustering rows
  4,000 SELECTs/s with range scans
```

This can be both a **wide partition** and a **hot logical partition**.

### 5.1. Hot Does Not Mean Large

```text
Key size: 256 bytes
Reads: 80,000/s
```

The risk is CPU, network, queues, or lock contention—not running out of disk.

### 5.2. Large Does Not Mean Hot

```text
Partition size: 18 GiB
Reads: 2 queries/day
```

Not a QPS hot spot, yet it still poses risks for repairs, compaction, backups, timeouts when queried, and disk imbalance.

### 5.3. Track Both Heat and Size

A 2×2 classification grid:

```text
                         ACCESS LOAD
                  Low                     High
Capacity    +------------------+-------------------------+
  Small     | Normal           | Hot small key           |
            +------------------+-------------------------+
  Large     | Large cold       | Large + hot partition   |
            +------------------+-------------------------+
```

Mitigations across these four quadrants differ completely.

---

## 6. Query Architecture and Where Hot Spots Emerge

```mermaid
flowchart TD
    A[Java/API clients] --> B[Load balancer]
    B --> C[NoSQL driver/coordinator]
    C --> D{Partition routing}
    D --> E[Shard A / replica set]
    D --> F[Shard B / replica set]
    D --> G[Shard C / replica set]
    E --> H[Index / storage / cache]
    F --> I[Index / storage / cache]
    G --> J[Index / storage / cache]
    E -.-> K[High QPS / p99 / throttle]
    H -.-> L[Wide partition / tombstones]
    C -.-> M[Scatter-gather / retry fan-out]
```

Hot spots can emerge at:

- The load balancer or connection pool before storage.
- The coordinator due to client routing or fan-out.
- The primary/leader handling writes.
- A replica serving reads.
- A specific shard, chunk, or partition.
- A cache primary owning a hot slot.
- An index segment for a common value/range.
- Network, disk, or shared host resources contended by multiple workloads.

**Not every hot spot stems from a bad partition key.**

---

# Part I — Measurement Models and Quantifying Skew

## 7. Measuring Load Across Multiple Axes

A per-node/shard observation record might look like:

```json
{
  "window": "2026-11-14T09:00:00Z/60s",
  "engine": "cassandra",
  "cluster": "orders-prod",
  "node": "node-07",
  "datacenter": "dc1",
  "readOpsPerSec": 8100,
  "writeOpsPerSec": 930,
  "readBytesPerSec": 41000000,
  "writeBytesPerSec": 8000000,
  "cpuPercent": 88,
  "diskUsedPercent": 63,
  "diskReadIops": 4200,
  "readP99Millis": 170,
  "timeoutsPerSec": 12,
  "estimated": false
}
```

This is an **illustrative schema, not official Cassandra output**.

### 7.1. Never Compare Request Rates Alone

A query reading 1 key is not equivalent to one scanning 100,000 rows. Include `docsExamined`, `rowsScanned`, `bytesRead`, SSTables/tombstones, or CPU cost.

### 7.2. Units Must Be Explicit

- `ops/s`: operations per second.
- `MiB/s`: bytes at a defined I/O layer.
- `p99 ms`: latency percentile of **which requests**?
- `CPU%`: per core, process, container, or host?
- `diskUsed%`: does it include compaction headroom?

### 7.3. Never Fabricate Zeros

If the engine does not expose exact per-partition bytes read, mark the metric **unknown/estimated**. Never record `partitionBytesRead=0` just because telemetry is unavailable.

---

## 8. Hot-Key Share

Let \(q_k\) be the request rate of key \(k\), and \(Q=\sum q_k\) be the total request rate in the same window and scope.

\[
H_k = \frac{q_k}{Q}.
\]

Example:

```text
Total GET/s:         100,000
GET/s hot key X:      35,000
H_X:                   35%
```

A key accounting for 35% of reads is a prime candidate, especially if all calls hit the same owner.

### 8.1. The Ratio Is Valid Only Within One Consistent Set

If the numerator counts `GET`s while total \(Q\) includes `SET`s, the ratio is wrong. Align operation type, cluster, region, and time window.

### 8.2. Rate Does Not Capture Total Work

Weight each operation type:

\[
W_k \approx q_{r,k}\cdot c_r(k)
        + q_{w,k}\cdot c_w(k).
\]

Where \(c_r,c_w\) are cost estimators in shared units (CPU time, I/O cost, or normalized service units). This separates keys that are hot from **frequency** vs. **per-call cost**.

### 8.3. Cold Keys Can Still Be Slow

A massive partition queried just 5 times/sec at 2 seconds per read still ties up in-flight slots and causes timeouts. Never rely solely on top-QPS.

---

## 9. Max-to-Mean Load Ratio

Given \(n\) nodes and selected load \(x_i\) on node \(i\):

\[
\overline{x}=\frac{1}{n}\sum_{i=1}^{n}x_i.
\]

A simple imbalance metric:

\[
I_{\max/\mathrm{mean}}=
\frac{\max_i x_i}{\overline{x}}.
\]

If six nodes receive:

```text
A: 30,000 reads/s
B:  6,000 reads/s
C:  6,000 reads/s
D:  6,000 reads/s
E:  6,000 reads/s
F:  6,000 reads/s
```

Total 60,000, mean 10,000, so:

\[
I_{\max/\mathrm{mean}} = 30{,}000/10{,}000=3.
\]

The busiest node handles **three times the average**.

### 9.1. No Single Threshold Fits Every Cluster

`I=1.5` can be critical near saturation, yet harmless when every node sits at 10% capacity. Evaluate alongside SLOs and headroom.

### 9.2. Heterogeneous Node Capacities

If Node A has double the capacity of Node B, comparing raw QPS misleads. **Normalize by sustainable capacity.**

---

## 10. Normalizing by Real Capacity

Suppose Node A serves 18,000 GET/s against a 20,000 target capacity, and Node B serves 9,000 GET/s against a 10,000 target capacity. Raw QPS differs, yet both sit at 90% of target budget.

\[
U_i = \frac{\mathrm{load}_i}{\mathrm{sustainableCapacity}_i}.
\]

| Node | Load | Sustainable capacity | Utilization relative to budget |
| --- | ---: | ---: | ---: |
| A | 18,000 | 20,000 | 90% |
| B | 9,000 | 10,000 | 90% |
| C | 12,000 | 30,000 | 40% |

**Sustainable capacity** must come from benchmarks meeting p99 SLOs under realistic payloads and topology—not latency-blind max-throughput stress tests.

### 10.1. CPU% Is Not the Only Capacity

A node can saturate NIC bandwidth before CPU, or exhaust IOPS/connections before memory. Track multiple bottlenecks:

\[
U_i^{*}
=
\max(U_{\mathrm{CPU}},U_{\mathrm{IOPS}},
U_{\mathrm{network}},U_{\mathrm{connections}}).
\]

This is a **heuristic to spot the tightest resource ceiling**, not a standard engine metric.

### 10.2. Reserve Headroom for Failover

If an AZ or replica goes down, traffic shifts onto surviving nodes. A cluster that looks "fine when healthy" without `N-1` headroom collapses on failover.

---

## 11. Coefficient of Variation and Gini Coefficient

To track imbalance over time or compare data layouts, distribution statistics help.

Coefficient of variation:

\[
CV=\frac{\sigma}{\mu},
\]

where \(\sigma\) is standard deviation and \(\mu\) is the positive mean of the same metric.

- Small `CV`: nodes are closer together on that metric.
- Large `CV`: wider dispersion.
- Undefined/unhelpful when the mean is zero.

Another metric is the **Gini coefficient**:

\[
G = \frac{
\sum_{i=1}^{n}\sum_{j=1}^{n}|x_i-x_j|
}{
2n\sum_{i=1}^{n}x_i
}.
\]

For non-negative loads, \(G\) near 0 indicates even distribution; higher values indicate heavier concentration.

### 11.1. Never Turn Statistical Metrics Into the Sole Goal

A cluster with low Gini where every node sits at 95% CPU is still overloaded. A cluster with high Gini at tiny total QPS may have zero operational impact.

### 11.2. Compare Within the Same Scope

Do not compare Gini across 3 cache nodes in Region A and 12 storage nodes in Region B without stating scope. Heterogeneous nodes require normalized load.

### 11.3. QPS Distribution Differs From Byte Distribution

Disk usage Gini can be near 0 while reads/s Gini is high. Keep dashboards tracking multiple resources.

---

## 12. p95/p99 and Observation Windows

A hot spot lasting just 30 seconds can still trigger API failures.

Monitor across windows:

- **10–30 seconds:** catches flash crowds, retry storms, failovers.
- **1–5 minutes:** operational alerting without hyper-sensitivity to noise.
- **1 hour/day:** cyclical workloads, growth, and long-term skew trends.
- **Per event:** deploys, sales, campaigns, backfills, compaction.

### 12.1. A 1-Hour Average Hides Incidents

```text
09:00-09:01: 100,000 writes/s on partition A
09:01-10:00:   2,000 writes/s on A
```

The hourly average looks calm, yet that first minute caused queuing and throttling.

### 12.2. Measure Latency at the Right Endpoint and Shard

Cluster-wide p99 can mask one severely impacted small tenant; per-tenant-tier, query-shape, and per-shard metrics expose it.

### 12.3. Never Infer Causation From Correlation Alone

Hot-key QPS and CPU rising together do not prove causality by themselves. A background compaction might have triggered retries. Check timelines, traces, operation breakdowns, and canaries.

---

## 13. How Do You Measure a Large Partition?

A **large partition** can be described using multiple dimensions:

- Physical/logical partition bytes.
- Number of clustering rows or nested entries.
- Number of cells/columns.
- Tombstones and obsolete versions.
- Number of SSTables/segments spanning that partition.
- Duration to read a typical range.
- Bytes decompressed/scanned per query.
- Impact on repair, streaming, and compaction duration.

### 13.1. `COUNT(*)` Alone Is Not Enough

100,000 tiny rows differ drastically from 100,000 rows containing large blobs.

### 13.2. On-Disk Size Differs From Read Size

Compression, page/block boundaries, and metadata make `storageBytes` differ from raw JSON/CQL value sums.

### 13.3. A Large Partition Is Not Automatically a Failure

Danger thresholds depend on engine version, read/write patterns, compaction, TTLs, disk/network speed, and SLOs. Define thresholds by **observed latency and repair/capacity limits**, not a memorized magic number.

---

## 14. "Capacity × Traffic" Heatmap

An investigative plot can map:

- X-axis: `partitionSizeBytes` or `rowsPerPartition`.
- Y-axis: `readsPerSecond + weightedWritesPerSecond`.
- Point size: p99 or bytes read/s.
- Color/group: node, shard, tenant tier.

```text
Y: Workload
^           C: hot & large
|                 *
|       B: hot small
|            *
|
|                               D: large cold
|                                     *
|  A: ordinary
|     *
+----------------------------------------------> Partition size
```

### 14.1. Role of Each Quadrant

- **A — small/cold:** no action needed.
- **B — small/hot:** cache read copies, coalesce requests, or fix write contention.
- **C — large/hot:** top priority for partition redesign, indexing/ranges, bucketing, TTL/tombstones, and capacity.
- **D — large/cold:** watch disk balance, repairs/backups, compaction, and surprise query risk.

### 14.2. Never Plot Every Key in Production Metrics

Millions of key labels explode cardinality. Use sampling, heavy-hitter sketches, quantiles, and top-K focused on hot spots.

---

## 15. Essential Dashboard Signals

| Layer | Metric | Question |
| --- | --- | --- |
| Request/API | QPS, p95/p99, errors | Where are users impacted? |
| Query shape | Calls/s, scanned/returned, bytes | Which queries create work? |
| Logical key | Top read/write ops, bytes | Which keys are hot? |
| Logical partition | Reads/writes, size, row count, tombstones | Which partitions are large/hot? |
| Physical shard | Disk bytes, QPS, CPU, IOPS, queues, p99 | Which shards are saturated? |
| Replica | Contacts, lag, read preference, state | Is load skewed across replicas? |
| Cluster | Max/mean normalized load, Gini/CV, N-1 | Is the cluster truly balanced? |
| LSM storage | SSTables/read, compaction, tombstones | Read amplification / I/O? |
| Index | Index size/entries/hot read-write ranges | Is an index bottlenecking? |
| Cache | Hit/miss, hot keys/slots, evictions | Is the hot spot in L1/L2? |
| Network | Bytes/s, RTT, retransmits, cross-AZ | Is the network congested? |
| Security | Rate-limit rejects, noisy tenants | Is traffic abusive? |

Metrics must be tagged with the right **engine, version, collection/table, node/shard, datacenter**, and time window.

---

# Part II — Collecting Signals Without Breaking the System

## 16. Heavy Hitters: Finding Hot Keys Among Millions

Never put `cacheKey` or `userId` into metric labels for every request—your metrics backend will suffer cardinality explosion.

Approaches:

1. **Bounded, redacted access-log sampling**.
2. **Top-K key tracking** over an observation window.
3. **Count-Min Sketch** for frequency estimation.
4. **Space-Saving / HeavyKeeper** to retain hot candidates.
5. **Engine-specific hot-partition insights** where available.
6. **Aggregated query shapes** when exact keys aren't needed.

### 16.1. Sampling Can Miss Brief Hot Keys

A 0.1% sample rate cannot reliably catch a 1-second flash burst. Tune sampling windows and prioritize bounded capture on errors/throttles.

### 16.2. Sketches Have Error Bounds

Count-Min Sketch can overestimate counts due to hash collisions. Cross-check with candidate tracking before topology changes.

### 16.3. Count by Operation

Separate `GET` and `SET` on the same key. Combined `calls/s` will not tell you whether to add read replicas or redesign writes.

### 16.4. Protect Sensitive Information

Keys often hold emails, user IDs, session tokens, or tenant identifiers. Hash with governance/access controls or group categories instead of exposing raw keys on shared dashboards.

---

## 17. Measuring "Work" Instead of Counting Requests

Suppose:

```text
Key A: 50,000 GET/s, 100-byte payload
Key B:    200 GET/s, each GET scans 5 million rows
```

A has higher request rate, yet B likely burns far more CPU and I/O.

An evaluation model:

\[
\mathrm{estimatedWork}(k)
=
q_k \cdot \mathrm{costPerQuery}(k).
\]

Depending on the engine, cost can use:

- `totalDocsExamined` / `totalKeysExamined` from explain.
- DynamoDB `ScannedCount` and `ConsumedCapacity`.
- Cassandra tombstone/SSTable/bytes telemetry.
- Search index candidates visited and query/fetch cost.
- Response bytes, server CPU time, and cache disk bytes.

**Never convert everything into "rows"**, as engines count very different units.

### 17.1. When Per-Key Cost Is Unavailable

Combine sampled traces, query-shape stats, and node-aggregate metrics to estimate. Mark `estimated=true` along with confidence and assumptions.

### 17.2. Never Attribute All Node I/O to One Key

Compaction, backups, replication, and other queries also consume I/O. Attribute node I/O deltas per query only with workload isolation or a sound attribution model.

---

## 18. Building Heatmaps by Shard, Node, and AZ

Hierarchy:

```text
cluster
  region
    AZ / rack
      physical node
        shard / tablet / token ranges
          logical partitions / keys
```

Some issues surface at only one level:

- **Node:** 92% disk used, compaction backlog.
- **Shard:** 75% of query traffic.
- **AZ:** high network egress / cross-AZ cost.
- **Tenant:** owns 60% of partition sizes or reads.
- **Key:** one viral item.
- **Time range:** writes piling into the "current month" partition.

### 18.1. Dashboards Must Show Max, Not Just Average

```text
cluster_avg_cpu = 42%
cluster_max_cpu = 98%
max_to_mean_cpu = 2.33
```

Alerts watching only averages miss the 98% node.

### 18.2. Account for Node Capacity

With mixed hardware, use normalized load instead of comparing raw IOPS mechanically.

### 18.3. Alert per Failure Domain

One AZ hosting too many hot shards may run fine until another AZ fails and headroom disappears; inspect placement and replica topology.

---

## 19. Spotting Changes on a Timeline

A clear timeline shows:

```text
09:00  Backend deployment v23
09:03  Query rate increases 3x
09:04  Shard A CPU increases to 95%
09:05  Retries increase 2x
09:06  p99 becomes 1.5s
```

You might suspect a deploy regression, yet still verify:

- Which query shapes or code paths changed.
- Metrics *before* retries climbed.
- Storage and compaction timelines.
- Real organic traffic vs. client retry amplification.
- Safe canary/rollback validation.

### 19.1. Avoid Confusing Cause and Effect

Retry storms worsen hot spots, yet often **start from** an underlying disk or network fault. Cutting retries relieves pressure without fixing the root cause.

### 19.2. Post-Deploy Shifts

New indexes, altered read preferences, cache invalidations, background migrations, or schema changes can shift routing and spark unexpected hot spots.

---

## 20. Tracing a Slow Query

Example query path:

```text
HTTP GET /orders/customer-42
       |
       v
Java repository
       |
       v
Coordinator
       |
       +--> Replica A:  12 ms
       +--> Replica B: 680 ms
       |
       v
Merge + serialize: 4 ms
```

If Replica B dominates p99, check B for:

- Hot partition or queue?
- Disk I/O or compaction?
- GC pauses?
- Network RTT?
- Replica lag or read repair?
- Imbalanced client replica selection?

### 20.1. One Trace Is Not Cluster-Wide Statistics

A single trace proves what happened on one path, not every query. Pair sample traces with histograms and per-node metrics.

### 20.2. Read Traces by Actual Contacts

One logical read may contact multiple replicas or issue retries; never assume contact counts from the initial request alone.

---

# Part III — Large Partitions, Wide Partitions, and Storage Amplification

## 21. Why Do Partitions Grow Large?

Common causes:

1. Low-cardinality partition keys, such as `country`.
2. Grouping all orders of a tenant/customer into one partition **with no time bound**.
3. Using `status=ACTIVE` as a routing key across too many records.
4. Time-series data appending indefinitely into the same bucket.
5. Unbounded growth of nested arrays or blobs.
6. TTL/deletes leaving tombstones in storage depending on engine.
7. Retaining full version histories inside one partition.
8. Lacking retention or archival policies for aged data.

### 21.1. Growth Decoupled From Current Traffic

A customer generating 1,000 orders/day accumulates over 1 million orders in three years. Current queries only ask for the newest 20 orders, yet the engine must still manage the massive partition.

### 21.2. Data Shape Matters

A partition holding 500,000 tiny rows differs from one holding 5,000 giant nested values; check bytes/row, rows/partition, and query ranges.

---

## 22. Impact of Large Partitions

Oversized partitions cause:

- Read latency from scanning many storage fragments or cells.
- High heap/CPU cost decoding and merging versions.
- Heavy tombstone scanning to retrieve a few live rows.
- SSTable read amplification and costly compaction.
- Slow repairs and streaming.
- Difficult rebalancing and data redistribution.
- Backups/restores missing RTO targets.
- Blocked shard splits/placement when partitions cannot split cleanly.
- Resource contention with neighboring partitions on the same node.
- Severe hot spots whenever a huge partition is also hot.

### 22.1. Not All Engines Behave Identically

Cassandra wide partitions, MongoDB large documents/range chunks, DynamoDB hot item collections, and Redis big keys have **distinct architectures and limits**. Never apply one universal size cap.

### 22.2. Repair and Compaction Are Part of Operational SLOs

Rarely read partitions can still cause incidents during repair, streaming, or compaction. Monitor background tasks alongside foreground p99.

---

## 23. Cassandra: Wide Partitions and Tombstones

In Cassandra, the partition key places rows across replica sets; clustering columns sort rows within each partition.

Example:

```sql
CREATE TABLE app.events_by_customer (
    tenant_id text,
    customer_id text,
    event_time timestamp,
    event_id timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY (
        (tenant_id, customer_id),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

This is an **illustrative schema**, assuming keyspace `app` exists. If each customer accumulates millions of events, a single logical partition grows huge.

### 23.1. Reading Recent Rows Often Scans a Clustering Range

```sql
SELECT event_time, event_id, event_type
FROM app.events_by_customer
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'customer-42'
LIMIT 20;
```

The query specifies the full partition key, yet `LIMIT 20` does not guarantee scanning only 20 storage cells when tombstones, multiple versions, or multiple SSTables exist.

### 23.2. Hot Spots in Cassandra

- One partition key constantly read/written.
- One node/coordinator absorbing heavy traffic.
- One replica suffering slow disk or CPU.
- Wide partitions packed with tombstones.
- Token ownership or data-size skew across nodes.
- Growing pending compactions causing latency spikes.

### 23.3. Tombstones Are a Read Cost

Deleted or TTL-expired rows leave markers governed by retention and compaction semantics. Queries must scan past enough markers to gather live rows, so "20 returned" can involve scanning thousands of tombstones.

---

## 24. Cassandra: Diagnostic Signals and Tools

In authorized environments, inspect:

```bash
nodetool status
nodetool tablestats app.events_by_customer
nodetool tablehistograms app events_by_customer
```

Check parameter names and formats for your exact Cassandra version. These illustrate command families—**never assume identical syntax or output across versions**.

### 24.1. `nodetool status`

Shows node state, data ownership, and token/ring layout per deployment topology. Never use the "Owns" column alone to claim traffic is balanced.

### 24.2. Table Statistics

Inspect storage bytes, SSTable counts, partition-size metrics/histograms, tombstones, read/write latencies, and compaction indicators supported by your version.

### 24.3. Table Histograms

Partition-size and read-latency distributions reveal far more than averages. p99 or max partition sizes expose outliers.

### 24.4. Selective Tracing

```sql
TRACING ON;

SELECT event_time, event_type
FROM app.events_by_customer
WHERE tenant_id = 'tenant-a'
  AND customer_id = 'customer-42'
LIMIT 20;

TRACING OFF;
```

Tracing exposes coordinator/replica steps, though not always exact "bytes read per query". Never leave full tracing enabled broadly in production without evaluating overhead.

### 24.5. Hot Partition Samplers

Some versions/distributions offer top-partition sampling tools (such as `nodetool toppartitions`). Availability and flags vary; use only on confirmed supported versions with bounded duration, load, and permissions.

---

## 25. Cassandra: Fixing Wide Partitions With Bucketing

If one customer partition accumulates years of events, consider monthly bucketing:

```sql
CREATE TABLE app.events_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_month text,
    event_time timestamp,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Example:

```text
(tenant-a, customer-42, 2026-09)
(tenant-a, customer-42, 2026-10)
(tenant-a, customer-42, 2026-11)
```

### 25.1. Benefits

- Caps logical partition growth per bucket.
- Simplifies time-based archival and retention.
- "Recent events" queries often hit only the current bucket.

### 25.2. Costs

- 12-month history reads must query 12 partitions or a separate read model.
- The current bucket can still become a **hot write partition**.
- Application logic must handle month boundaries, timezones, and late-arriving events.
- Bucket granularity must be chosen from real workload profiles.

### 25.3. Time Bucketing Does Not Always Split Hot Writes

If all writes target the current month, that monthly bucket still runs hot. You may need sub-buckets via an appropriate key/hash and bounded read merging—while still protecting invariants.

---

## 26. Cassandra: Compaction and Partition-Size Skew

LSM storage accumulates SSTables; stale data and tombstones await merging per compaction strategy.

Associated issues:

- Growing compaction backlogs → high disk bytes and IOPS.
- Many SSTables per read → high read amplification.
- Large partitions dragging out repair and streaming.
- Uneven per-node disk usage starving some nodes of headroom.
- Ingestion rates outpacing sustainable compaction throughput.

### 26.1. Compaction Incidents Are Not Always Caused by Hot Keys

Data may be evenly distributed while cluster-wide ingestion outpaces compaction. Compare read/write mix, SSTable sizes, disk bandwidth, and compaction settings before changing partition keys.

### 26.2. Never Trigger Heavy Maintenance Mid-Incident

Running manual compaction, repairs, or full scans while node I/O is saturated can worsen outages. Follow version-appropriate runbooks, maintenance windows, and concurrency limits.

---

# Part IV — MongoDB Sharding

## 27. MongoDB: Uneven Chunk and Range Distribution

In MongoDB sharded clusters, documents distribute according to **shard keys** and chunk/range placement per version and configuration.

Causes of skew:

- Skewed distribution of shard-key values.
- Monotonically increasing range keys concentrating writes on the "latest" range.
- One massive tenant or customer.
- Oversized/indivisible chunks or ranges due to key characteristics.
- Throttled or backlogged balancer migrations.
- Queries missing shard-key predicates → scatter-gather.
- Read preferences routing heavy reads to specific shards/replicas.

### 27.1. Capacity and Throughput Are Different Problems

The balancer helps distribute storage/placement per implementation mechanics, yet **cannot split one logical hot key across multiple write owners**.

### 27.2. Monotonic Hot Spots

If a shard key uses increasing timestamps, new writes hammer the upper-bound chunk on one shard even if historical data spans the cluster.

### 27.3. Hashed Shard Keys Have Trade-Offs

Hashed keys spread writes across many distinct keys, yet complicate range queries and locality on the original key. Never assume hashed keys are universally optimal.

---

## 28. MongoDB: Investigating Routing and Query Work

In an authorized lab/admin environment:

```javascript
sh.status();

db.orders.find({
  tenantId: "tenant-a",
  customerId: "customer-42"
})
.sort({ createdAt: -1 })
.limit(20)
.explain("executionStats");
```

`sh.status()` applies only to sharded clusters with proper permissions; interpret `explain` output against your exact query, engine, and version.

Key fields:

```text
winningPlan
executionStats.nReturned
executionStats.totalKeysExamined
executionStats.totalDocsExamined
executionStats.executionTimeMillis
per-shard execution details if available
```

### 28.1. How Many Shards Did One Query Touch?

Check targeted routing and per-shard stats. Without the shard key, even a 1-document lookup can scatter-gather across every shard.

### 28.2. Even a Single Targeted Shard Can Be Slow

If that shard holds giant documents or scans 2 million docs, shard targeting alone isn't enough; tune indexes and query shapes.

### 28.3. Never Use `explain` as Continuous Production Profiling

`explain` adds overhead and can behave differently from normal execution. Run selectively during troubleshooting and cross-check with profiler and query metrics.

---

## 29. MongoDB: Inspecting Tenant/Key Distribution in a Lab

You can aggregate document counts by tenant:

```javascript
db.orders.aggregate([
  {
    $group: {
      _id: "$tenantId",
      documents: { $sum: 1 }
    }
  },
  {
    $sort: {
      documents: -1
    }
  },
  { $limit: 10 }
]);
```

### 29.1. Critical Warning

This is a **potentially very expensive analytical query** on large datasets. Run it only in labs, offline replicas/analytics environments, or approved rate-limited pipelines. Never run this full scan on an overloaded production cluster.

### 29.2. Document Count Does Not Equal Bytes

A tenant with 10,000 huge documents can consume more storage than one with 100,000 tiny documents. Pair counts with schema-aware size metrics/estimates.

### 29.3. Document Count Does Not Equal Heat

Tenant A might hold 40% of documents while generating 2% of QPS; Tenant B holds 1% of documents while generating 60% of QPS. Combine request telemetry and per-shard load.

---

## 30. MongoDB: When Chunk/Shard Skew Is Hard to Fix

If one shard holds far more data than peers, ask:

1. Is it shard-key distribution or placement policy?
2. Is the balancer running and completing migrations?
3. Are zones or data-residency constraints pinning chunks?
4. Do shards have heterogeneous capacity?
5. Are chunks/ranges hard to split or move?
6. Are there jumbo/oversized ranges per engine/version?
7. Is resharding safe within SLOs?
8. Is the hot spot concentrated writes on one shard key or many independent hot keys?

### 30.1. The Balancer Cannot Split Hot Writes on One Key

A single document or routing key receiving excessive writes usually requires **changing the access pattern or aggregate model**; moving chunk ownership merely shifts the hot spot to another shard.

### 30.2. Changing a Shard Key

Resharding/migration carries I/O, temporary disk, traffic, and operational risk. Test on realistic workloads with canaries, rollbacks, and post-change query routing verification.

### 30.3. Indexes Can Have Hot Spots Too

A range index on a monotonically increasing field concentrates updates at one end of the B-tree even when collection chunks look balanced. Watch write paths and index/page pressure, not just chunk counts.

---

# Part V — DynamoDB, Redis, and Search

## 31. DynamoDB: Hot Partition Keys and Adaptive Capacity

In DynamoDB, hammering one popular partition key or a low-cardinality GSI partition key can trigger throttling even while the table as a whole has spare capacity.

Example:

```text
PK = TENANT#LARGE
SK = ORDER#...
```

One huge tenant driving most traffic into one key range skews the access pattern.

### 31.1. Adaptive Capacity Helps Within Limits

DynamoDB dynamically shifts capacity across partitions under certain conditions, yet **never assume a single hot item or access pattern scales infinitely**. Limits depend on item size, consistency, physical partition ceilings, and traffic shape.

### 31.2. Hot Item vs. Hot Item Collection

One item receiving constant updates or conditional writes faces write contention. A partition key spanning many sort-key items may split across physical partitions depending on service constraints.

### 31.3. GSI Hot Spots

Even when the base table has a well-distributed PK, a GSI keyed by `status="ACTIVE"` concentrates index writes/reads. Monitor **every GSI** alongside the base table.

### 31.4. `Scan` Generates Broad Load, Not Necessarily a Hot Key

A full-table scan can throttle across many partitions. Never mistake scan pressure for a single hot partition key based solely on aggregate throttle metrics.

---

## 32. DynamoDB: Observing With CloudWatch and Contributor Insights

Key signals:

- Consumed read/write capacity and utilization trends.
- Throttling metrics by table, index, and operation where available.
- Successful request latency and error rates.
- GSI-specific metrics.
- Item sizes, request counts, and access patterns.
- **CloudWatch Contributor Insights for DynamoDB** when enabled and supported, surfacing top accessed and throttled keys per product scope.

### 32.1. Enablement and Data Access Governance

Contributor Insights carries enablement, quota, and cost implications and can expose identifiers in operational views. Enable only per policy and verify permissions and retention.

### 32.2. Distinguish Total Capacity Exhaustion From Hot Keys

If table consumed capacity nears its limit and throttling spreads across many keys, overall capacity is short. If aggregate headroom exists while specific keys throttle, suspect partition-key concentration or cell hotness.

### 32.3. Never Convert `ConsumedCapacity` Directly Into Bytes

DynamoDB capacity units depend on operation type, item size, and consistency. They measure **API capacity/billing cost**, not physical disk bytes scanned per query.

### 32.4. Keyed Queries Can Still Read Too Many Items

Finding 20 `PAID` orders by reading 5,000 items and discarding most via `FilterExpression` drives high `ScannedCount`—a sign of **read amplification**, not just a hot partition.

---

## 33. DynamoDB: Remodeling When One Tenant Runs Too Hot

Options depending on invariants:

- Partition-key sharding/bucketing for independent records.
- Routing read patterns to GSIs or read models with better-distributed partition keys.
- Caching reads that tolerate staleness.
- Write sharding for append events/counters **when aggregation semantics allow**.
- Adjusting capacity provisioning and quotas.
- Isolating massive tenants onto dedicated workloads or tables when economics justify it.

### 33.1. Write Sharding Introduces Read Fan-Out

Example:

```text
PK = TENANT#t1#BUCKET#0
PK = TENANT#t1#BUCKET#1
PK = TENANT#t1#BUCKET#2
```

Writes spread cleanly, yet reading across the whole tenant requires querying and merging multiple buckets. Pick bucket counts from measured throughput and bounded query budgets.

### 33.2. Never Shard an Invariant Across Independent Buckets

The last seat or a payment charge cannot be "independently confirmed" across 10 buckets without a shared authority. Key splitting is safe only when aggregation and coordination protocols are explicitly designed.

---

## 34. Redis Cluster: Hot Keys, Hot Slots, and Big Keys

Redis Cluster hashes each key into a hash slot owned by a primary per current slot assignment.

```text
GET catalog:sku-001 -> slot S -> primary A
GET catalog:sku-002 -> slot T -> primary B
```

One key taking 50,000 GET/s can saturate Primary A while B and C sit idle.

### 34.1. Adding Nodes Does Not Split One Hot Key

Moving slot `S` to node `D` merely moves the hot load from A to D. You must change the **read serving path**: L1 local caching, read replicas per consistency policy, or logical read copies.

### 34.2. Hash Tags

Keys sharing a `{tag}` hash into the same Redis Cluster slot. While useful for multi-key commands, hash tags can **accidentally pin hot keys** onto one primary.

### 34.3. Big Keys Are Not Hot Keys

A rarely accessed 200 MiB Redis value creates memory, network, and serialization risk when touched, not high-QPS heat. A 100-byte key taking 100,000 GET/s is a hot key despite tiny size.

---

## 35. Redis: Diagnostic Tools and Limits

In authorized environments:

```bash
redis-cli INFO commandstats
redis-cli INFO stats
redis-cli INFO memory
redis-cli SLOWLOG GET 10
redis-cli MEMORY USAGE catalog:sku-001
redis-cli CLUSTER KEYSLOT catalog:sku-001
```

Some commands apply only to Redis Cluster deployments and depend on permissions.

### 35.1. What Does `MEMORY USAGE` Measure?

Estimated server RAM occupied by the key—**not bytes read from disk or sent over the wire per `GET`**.

### 35.2. What Does `SLOWLOG` Measure?

Server-side command execution times exceeding the configured threshold—not full network round-trip latency. Low-QPS slow commands and high-QPS hot keys are distinct problems.

### 35.3. `redis-cli --bigkeys`

Scans the keyspace to find large keys, adding scan load; run only during approved windows and never unbounded on an overloaded cluster.

### 35.4. `redis-cli --hotkeys`

Hot-key discovery depends on Redis version and eviction frequency tracking (such as LFU-based metadata). Never assume it is always available or returns exact QPS on every Redis cluster.

### 35.5. Never Use `MONITOR` by Default

`MONITOR` adds heavy overhead and exposes sensitive keys/values. Prefer sampling, telemetry, or tightly bounded inspection.

---

## 36. Redis: Distributing Reads While Preserving Correctness

Options:

| Scenario | Approach to evaluate | Trade-offs |
| --- | --- | --- |
| Read-hot, rare updates | L1 local cache | Staleness/TTL, per-instance RAM |
| Read-hot exceeding one primary | Read replicas or logical copies | Replica lag, versioned fan-out |
| Synchronized TTL expiry | Single-flight, jitter, refresh-ahead | Refresh coordination |
| Write-hot counter | Sharded counter / aggregation | Read fan-out, eventual totals |
| Big key | Split fields/values, chunk data | Greater code/model complexity |
| Hot slot from many keys | Rebalance slots/placement | Verify actual mapping |
| Noisy tenant | Rate limits / isolated pools | Quotas and fairness |
| Cache miss storm | Bounded origin fallback | Throttling/stale policies |

### 36.1. Consistency Note

Read replicas and L1 caches can serve stale values. Never rely on stale caches for authorization, booking confirmation, payments, or strict invariants.

### 36.2. Copies Do Not Auto-Synchronize Versions

With 6 logical copies, updates arrive at slightly different times. Enforce origin revisions, invalidation/TTLs, and minimum-version routing per contract.

### 36.3. Single-Flight Helps Mainly on Misses

If the Redis primary is saturated by **cache hits**, miss coalescing does nothing for hit load. Add L1 caching or distribute read serving.

---

## 37. OpenSearch/Elasticsearch: Hot Index Shards

Search indexes split into primary shards and replicas. One shard can:

- Hold more documents/bytes than peers.
- Receive most queries via routing.
- Absorb update-heavy ingestion.
- Suffer segment merge and refresh pressure.
- Consume heavy heap during queries, filters, and aggregations.
- Suffer because one node hosts multiple hot shards.

### 37.1. Key Metrics

- Documents and store size per shard.
- Search query/fetch rates and latencies.
- Indexing rates and latencies.
- Threadpool queues and rejections.
- JVM heap/GC, CPU, disk IOPS, and network.
- Segment counts and merge times.
- Shard allocation/relocation and replica placement.
- Query profiling for slow requests.

### 37.2. Counting Shards Is Not Enough

Two shards both at 20 GiB can still have one serving 80% of search queries. Storage looks balanced while traffic is severely skewed.

### 37.3. Never Split a Large Index Shard Reflexively

Splitting, reindexing, and rollover carry cost and constraints. Evaluate query routing, shard counts, heap overhead, segment merges, and storage topology first.

---

## 38. Search Cluster: Diagnostic Questions

In appropriate environments, inspect admin/query endpoints:

```http
GET /_cat/shards?v
GET /_nodes/stats
GET /_cluster/health
```

For a slow query, enable profiling where supported:

```json
{
  "profile": true,
  "query": {
    "term": {
      "tenantId.keyword": "tenant-a"
    }
  },
  "size": 20
}
```

### 38.1. Profiling Carries Overhead

Use only during targeted investigation, never on every production query. Match example query shapes and field mappings to your real index.

### 38.2. Separate Query and Fetch Phases

A query may have cheap scoring yet fetch huge `_source` documents, or run heavy aggregations while returning one summary. Inspect phase-level costs.

### 38.3. Vector Search

In kNN/ANN search, `k=20` does not mean only 20 vector nodes were visited. Candidate counts, `efSearch`/`numCandidates`, filters, and recall trade-offs drive CPU and memory. Diagnose hot spots per index shard and query filter.

---

# Part VI — Finding Root Causes via Queries and Application Behavior

## 39. Query Shapes and Fan-Out

An API might frequently run:

```text
SELECT ... WHERE status = 'ACTIVE'
```

on a table partitioned by `tenantId/customerId`. Without routing/index support for `status`, the query scans broadly.

In MongoDB sharded clusters, queries omitting the shard key scatter-gather. In Cassandra, CQL lacking a partition key may be rejected or require a dedicated access path. In DynamoDB, `FilterExpression` does not replace a partition-key `Query`.

### 39.1. Hot Spots Are Not Always From Hot Keys

A query hitting 20 shards every call creates **high cluster-wide load** or saturates coordinators. Looking solely for hot partition keys misses the cause.

### 39.2. `LIMIT 20` Does Not Guarantee Reading 20

The database may scan huge candidate sets, paginate, sort, or skip tombstones to return 20 rows. Track `examined`, bytes read, and physical shard fan-out.

### 39.3. Use Explain and Traces

- MongoDB: `explain("executionStats")` + per-shard stats.
- Cassandra: tracing, table metrics, and query modeling.
- DynamoDB: `Count`, `ScannedCount`, `ConsumedCapacity`.
- Search: query profiles and shard metrics.

Never treat counters from different engines as identical units.

---

## 40. Retry Storms Turn Small Faults Into Major Hot Spots

Example:

```text
Normal: 5,000 reads/s
Node slow: timeout rate increases
Client retry 3 times immediately
Effective attempts: up to 15,000 reads/s
Node even slower
More retries...
```

Numbers illustrate the simple upper bound; real rates depend on retry successes, cancellations, and backoff.

### 40.1. Why Does It Become a Positive Feedback Loop?

Timeouts rise → clients send more attempts → queues lengthen → timeouts rise further. A node initially suffering modest disk latency becomes a raging hot spot under retry traffic.

### 40.2. Measure Attempts, Not Just Logical Requests

If an API accepts 5,000 requests/s while the driver sends 12,000 DB attempts/s, client-request metrics severely understate backend load.

### 40.3. Mitigations

- Retry budgets and exponential backoff with jitter.
- Circuit breakers and bulkheads.
- Sensible timeouts and end-to-end deadlines.
- Rate limiting and admission control.
- Client load balancing avoiding unhealthy nodes.
- Idempotency and unknown-outcome reconciliation for writes.

**Never auto-retry non-idempotent writes just because a response timed out.**

---

## 41. Reads vs. Writes on One Key: Distinct Remedies

A hot read key:

```text
GET catalog:product:X  40,000/s
SET catalog:product:X       2/s
```

benefits from L1 caches, read replicas, or logical read copies.

A hot write key:

```text
INCR views:video-X     40,000/s
GET views:video-X         50/s
```

behaves completely differently.

### 41.1. Read Hot Spots

Options:

- Serve reads from local L1 cache.
- Spread reads across replicas under an appropriate freshness policy.
- Maintain multiple logical cache copies while checking physical placement.
- Use CDN/edge caching for public content.
- Replace aggressive client polling with push/event notifications.
- Coalesce concurrent requests on cache misses.

### 41.2. Write Hot Spots

Needs:

- Reviewing business invariants and atomicity.
- Append-only event partitioning or sharded counters where valid.
- Designing partition keys/buckets.
- Rate-limiting write bursts.
- Decoupling index/update fan-out.
- Tuning capacity and writer scheduling.

### 41.3. Never Shard Last-Item Stock Like a View Counter

The last ticket cannot be "split into 10 independent confirming buckets" without an escrow or reservation authority. Keep uniqueness and oversell prevention at an authoritative boundary.

---

## 42. Data-Size Skew Differs From Topology Placement Skew

Some shards hold more bytes due to:

- Skewed key-range distributions.
- One huge tenant dominating the dataset.
- Varying index sizes.
- Different TTL/retention across partitions.
- Tombstones and compaction lag.
- Zone placement constraints.
- Varying compression ratios.
- Newly added nodes not yet fully bootstrapped/rebalanced.

### 42.1. Measure at Least Three Signals

```text
logicalDataBytes
physicalStorageBytes
freeDiskHeadroom
```

Logical size rarely equals physical bytes due to indexes, replicas, compaction, and compression.

### 42.2. 80% Disk Risk Depends on the Engine

Nodes need headroom for compaction, replication catch-up, snapshots, and recovery. Safety thresholds must fit the storage engine and ops plan rather than a blanket constant.

### 42.3. Rebalancing Temporarily Increases Load

Migrating ranges, chunks, or replicas consumes network, disk I/O, and compaction. Unthrottled rebalancing during a hot incident worsens p99; enforce rate caps and maintenance plans.

---

# Part VII — Java and Application Observability

## 43. Java 17: Computing Imbalance Metrics From Node Samples

Standalone Java program taking simulated node samples and computing max/mean and normalized utilization. Numbers illustrate formulas, not benchmarks.

```java
import java.util.Comparator;
import java.util.List;

public final class PartitionSkewAnalyzer {

    record NodeLoad(
        String node,
        long readsPerSecond,
        long sustainableReadsPerSecond,
        double diskUsedPercent
    ) {
        NodeLoad {
            if (readsPerSecond < 0
                    || sustainableReadsPerSecond <= 0) {
                throw new IllegalArgumentException(
                    "Invalid load/capacity"
                );
            }
        }

        double normalizedLoad() {
            return (double) readsPerSecond
                / sustainableReadsPerSecond;
        }
    }

    static void summarize(List<NodeLoad> samples) {
        if (samples == null || samples.isEmpty()) {
            throw new IllegalArgumentException("No samples");
        }

        double mean = samples.stream()
            .mapToLong(NodeLoad::readsPerSecond)
            .average()
            .orElseThrow();

        NodeLoad rawHotNode = samples.stream()
            .max(Comparator.comparingLong(
                NodeLoad::readsPerSecond
            ))
            .orElseThrow();

        NodeLoad capacityHotNode = samples.stream()
            .max(Comparator.comparingDouble(
                NodeLoad::normalizedLoad
            ))
            .orElseThrow();

        double imbalance = mean > 0
            ? rawHotNode.readsPerSecond() / mean
            : Double.NaN;

        System.out.printf(
            "mean=%.1f reads/s, max/mean=%.2f%n",
            mean, imbalance
        );
        System.out.printf(
            "maxRawNode=%s (%d reads/s)%n",
            rawHotNode.node(),
            rawHotNode.readsPerSecond()
        );
        System.out.printf(
            "maxUtilNode=%s (%.1f%% of budget)%n",
            capacityHotNode.node(),
            100.0 * capacityHotNode.normalizedLoad()
        );
    }

    public static void main(String[] args) {
        summarize(List.of(
            new NodeLoad("A", 30000, 32000, 51.0),
            new NodeLoad("B", 6000, 10000, 49.0),
            new NodeLoad("C", 6000, 10000, 54.0),
            new NodeLoad("D", 6000, 10000, 52.0),
            new NodeLoad("E", 6000, 10000, 53.0),
            new NodeLoad("F", 6000, 10000, 56.0)
        ));
    }
}
```

### 43.1. What Does This Program Measure?

- Mean reads/s across nodes.
- Node with highest raw reads/s.
- Max/mean imbalance ratio.
- Node consuming the largest share of its read budget.

### 43.2. Never Treat Raw QPS as Total Truth

It excludes writes, bytes per op, scan amplification, IOPS, compaction, cross-AZ traffic, throttles, and error retries. Real systems must combine multiple dimensions.

### 43.3. Never Infer Per-Key Load From Node Metrics Alone

A hot node may reflect many keys or background operations. Use heavy-hitter or per-query telemetry to drill down.

---

## 44. Java Metrics: Avoiding Key Cardinality Explosion

Logical example using a hypothetical metrics facade:

```java
// Java pseudocode example, not tied to a specific framework.
metrics.increment(
    "nosql.query.requests",
    tags(
        "engine", "cassandra",
        "queryShape", "orders-by-customer",
        "operation", "READ",
        "tenantTier", "enterprise"
    )
);

metrics.observe(
    "nosql.query.latency.ms",
    elapsedMillis,
    tags(
        "engine", "cassandra",
        "queryShape", "orders-by-customer"
    )
);
```

### 44.1. Never Do This per Request

```java
// Never create labels per customer or order:
tags("customerId", customerId);
tags("partitionKey", rawPartitionKey);
```

Millions of values explode metric cardinality and leak identifiers.

### 44.2. Track Top-K Separately

A sampler or heavy-hitter collector can retain top partitions over a 60-second window and ship them to an access-controlled analytical sink with separate retention rather than minting permanent time series per key.

### 44.3. Correlation IDs

When investigating slow queries, link:

```text
traceId
queryShape
logicalRequestId
databaseAttemptId
shard/node ID
operation type
latency
retries
responseBytes
```

Never log full document contents or secrets just for diagnostics.

### 44.4. Separate Requests From Attempts

One logical HTTP request can trigger multiple database attempts. Counting every attempt as a user request obscures retry amplification.

---

## 45. Java: Finding Top-K Keys With Bounded Buckets

An experimental collector can count keys inside a **fixed sample** and return top-K. This Java 17 snippet illustrates the logic for lab data; high-cardinality production traffic should use bounded heavy-hitter algorithms or streaming sketches to avoid retaining every key in RAM.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Comparator;

public final class TopKeysLab {
    record Access(String key, String operation) {}
    record KeyHits(String key, long count) {}

    static List<KeyHits> topReads(
            List<Access> sampledEvents,
            int topK) {
        if (topK < 1) {
            throw new IllegalArgumentException("topK >= 1");
        }

        Map<String, Long> counts = new HashMap<>();

        for (Access event : sampledEvents) {
            if ("READ".equals(event.operation())) {
                counts.merge(event.key(), 1L, Long::sum);
            }
        }

        return counts.entrySet().stream()
            .map(e -> new KeyHits(e.getKey(), e.getValue()))
            .sorted(Comparator.comparingLong(
                KeyHits::count
            ).reversed())
            .limit(topK)
            .toList();
    }
}
```

### 45.1. Sampling Bias

If keys are sampled or masked unevenly, top-K may not reflect total traffic. State sample rates, time windows, and confidence.

### 45.2. Avoid Long-Term Raw Key Storage

Hash or group sensitive keys appropriately; never store auth tokens or session keys in sample collectors.

### 45.3. Per-Operation Top-K

Separate top `READ`, `WRITE`, `DELETE`, `SCAN`, and `AGGREGATE` keys, since remedies differ.

---

# Part VIII — Multi-Step Diagnostic Workflow

## 46. Step 1: Identify Symptoms and Scope

Before "hunting hot keys", define:

```text
Breached SLO:
  GET /v1/orders/customer/* p99 > 200 ms

Scope:
  enterprise tenant, region ap-southeast-x
  time: after 09:15 rollout

Resources:
  node-07 CPU 96%, IOPS 90% budget
  other nodes CPU 25-40%
```

Values are hypothetical. Pinning failure domain and time window keeps you from inspecting the wrong cluster or mistaking a local fault for a global one.

### 46.1. Never Redesign Architecture Without a Baseline

Emergency rate limiting may stop bleeding, yet root-cause analysis needs baseline query shapes, p99, error rates, and per-node work.

### 46.2. Check Recent Changes

Deploys, index changes, resharding, added replicas, compaction, query-plan regressions, cache TTL edits, migrations, or a brand-new tenant can all introduce skew.

---

## 47. Step 2: Locate the Hot Node, Hot Shard, or Hot Partition

Follow a structured drill-down:

```text
Cluster p99 rises
       |
       v
Max node normalized load?
       |
       +--> One node / AZ stands out
       |         |
       |         v
       |    Hot shard, replica, or node?
       |         |
       |         v
       |    Top keys / query shapes / partition sizes
       |
       +--> All nodes hot together
                 |
                 v
          Broad scans / traffic growth
          shared infrastructure overload
```

### 47.1. Capacity Skew or Traffic Skew?

If A handles 10,000 ops/s and B 5,000 ops/s while A is twice as strong, raw imbalance does not explain the SLO breach. Compare utilization against sustainable capacity.

### 47.2. One Hot Node Does Not Prove One Hot Key

Node A might host 50,000 medium-hot keys due to placement skew. Inspect key-contribution distributions.

### 47.3. All Nodes Hot Can Still Come From One Query Shape

A scatter-gather query burns CPU across every shard. That calls for query/index redesign, not repartitioning a hot key.

---

## 48. Step 3: Check Large Partitions and Scan Amplification

When p99 spikes on a logical partition, inspect:

- Partition size in bytes and rows.
- Live rows, expired/deleted rows, and tombstones.
- SSTables/index segments per read.
- Bytes read vs. bytes returned.
- Query ranges and clustering order.
- Read/write heat.
- Single-partition vs. multi-partition fan-out.
- Query plans and explain traces.

### 48.1. Returning 20 Rows After Scanning 100,000

This signals a **mismatch between access pattern and storage layout**, not merely "a slow database".

### 48.2. Is the Partition Indivisible?

If a single-partition model forces every query onto one key, redesign with bucketing, salting, or read projections. Adding nodes under the same key won't split the work.

---

## 49. Step 4: Check Clients and Adjacent Layers

Not all latency originates in storage:

- Saturated API connection pools.
- Slow Java GC or serialization.
- Misconfigured driver local DC or read preference.
- Overly aggressive retry policies.
- DNS, service discovery, or pinned hosts funneling traffic to one node.
- Cache miss storms suddenly overheating the origin.
- High cross-AZ or cross-region network RTT.
- TLS and connection churn.
- N+1 query loops.

### 49.1. N+1 Fan-Out

An API returning 100 orders makes 100 extra DB calls to fetch customers. One logical endpoint request generates 101 DB calls. Track **database attempts per logical request**.

### 49.2. Cold Caches After Rollout

When 100 Java instances restart simultaneously with empty L1 caches, they storm the origin for hot keys. Use single-flight, prewarming, and bounded origin access rather than just adding storage nodes.

---

## 50. Step 5: Pick Fixes by Verified Root Cause

| Verified root cause | Candidate fixes | Risks / trade-offs |
| --- | --- | --- |
| Small hot read key | L1 cache, read replicas, replicated cache copies | Staleness and invalidation |
| Hot write counter | Sharded counters / event aggregation | Read lag / fan-out on totals |
| Wide time-series partition | Time bucketing, archival, TTLs | Multi-bucket queries |
| Giant tenant | Partition sub-buckets, isolation | Read merging, capacity quotas |
| Monotonic MongoDB shard range | Redesign shard key / range strategy | Resharding and query routing |
| Redis hot slot from many keys | Slot rebalancing | Logical hot key remains |
| Single Redis hot key | L1 / read copies / replicas | Versioned updates / consistency |
| DynamoDB GSI hot key | Redesign GSI key cardinality / read model | Write fan-out and query changes |
| Cassandra tombstones | TTL/delete policy, data model, compaction | Repair and retention semantics |
| Search hot shard | Routing, rollover, reindex, shard sizing | Resource cost and relevance |
| Broad scan | Indexes, partition keys, query rewrites | Index write/storage overhead |
| Retry storm | Backoff, retry budgets, circuit breakers | Availability vs. latency trade-offs |
| Cache avalanche | SWR, single-flight, bounded fallback | Staleness bounds and origin budget |
| Placement imbalance | Rate-limited rebalancing / reallocation | Migration I/O and headroom |
| Noisy tenant | Rate limits, quotas, resource isolation | Fairness and product expectations |

### 50.1. No Universal Silver Bullet

Replicating reads fits hot reads, yet never grant independent write authority to data needing strong consistency. Splitting partitions shrinks partition size while increasing query fan-out.

### 50.2. Intervene Around Measurable Hypotheses

Example: "Cut Redis primary `GET`s by 60% using a 2-second L1 TTL; staleness bounded under 2 seconds for public data; p99 under 100 ms; origin QPS stays within budget." Validate metrics against the hypothesis after rollout.

---

## 51. Step 6: Verify After Optimization

Do not ask only "Did CPU drop?"—verify:

1. How hot-key share of traffic shifted.
2. Whether max/mean normalized load dropped.
3. Whether endpoint/tenant p95/p99 improved.
4. How total throughput and cost changed.
5. Whether rows examined and bytes read dropped.
6. Whether failover timing and `N-1` headroom are sufficient.
7. Whether replica lag or stale reads increased.
8. Whether write amplification or index storage grew.
9. Whether cross-tenant authorization remains intact.
10. Whether a new hot spot appeared on another bucket or read model.

### 51.1. Risk of Shifting the Hot Spot

A new read model might shift expensive reads onto a hot aggregation counter. Measure the **entire data path**, not only the component you tuned.

### 51.2. Risk of Losing Freshness

Adding cache replicas can introduce version lag causing stale reads. Cutting CPU while breaking a business invariant is not a successful optimization.

---

# Part IX — Capacity Planning and Prevention

## 52. Sizing Capacity for Node/Replica Loss

Suppose 4 read copies each sustain 8,000 GET/s within SLO, serving a hot key at 24,000 GET/s total.

Healthy state:

\[
24{,}000 / 4 = 6{,}000\ \mathrm{GET/s/copy}.
\]

After losing one copy:

\[
24{,}000 / 3 = 8{,}000\ \mathrm{GET/s/copy}.
\]

In the failure state, every surviving copy sits right at its ceiling with zero headroom for bursts or retries.

### 52.1. Real Deployments Need Margin

To cap utilization at 70%:

\[
Q_{\mathrm{safe}} = 8{,}000 \times 0.7 = 5{,}600.
\]

To stay at or below 5,600/copy after losing one copy:

\[
N-1 \geq \lceil 24{,}000/5{,}600 \rceil = 5
\]

so you need \(N\geq6\) copies in an idealized evenly balanced model.

### 52.2. Replica Placement Must Respect Fault Domains

Six copies in one AZ do nothing when that AZ fails. Size across topology and acceptable failure domains.

### 52.3. Writes Behave Differently

Raising RF improves durability/availability and some read capacity, yet adds replication work. Never apply the read-copy formula to write-hot workloads.

---

## 53. Tenant-Driven Skew Scenarios

Suppose 1,000 tenants, distributed as:

```text
tenant-A: 45% requests, 50% data
tenant-B: 20% requests, 15% data
Remaining 998 tenants: 35% requests, 35% data
```

Hashing `tenantId` across shards still leaves whichever shard owns `tenant-A` as a bottleneck.

### 53.1. Why Random Hashing Does Not Solve It

Hashing spreads **distinct tenant keys**, yet all `tenant-A` traffic still hits one key if all its data shares one partition. Adding shards simply relocates `tenant-A` onto another shard.

### 53.2. Options

- Partition `tenant-A` further by customer, time bucket, or subpartition.
- Tenant-specific isolation or service tiers.
- Cache hot read projections.
- Isolate analytics jobs from interactive/write paths.
- Enforce quotas and concurrency budgets.
- Review shard placement and read preferences.
- Redesign queries so they don't scan entire tenants.

### 53.3. Never Hardcode `"tenant-A"` Forever

Tenants grow and shrink; use dynamic load-based detection and thresholds instead of waiting for operators to memorize tenant names.

---

## 54. Temporal Hot Spots: The Current Bucket

Time-series data often looks like:

```text
2026-09: few writes, mostly history
2026-10: few writes, occasional reads
2026-11: 95% of writes hit the current bucket
```

Time bucketing bounds partition size yet **creates a write hot spot on the current bucket** if the key stops at month.

### 54.1. Adding Sub-Buckets

```text
PK = (tenantId, yyyyMM, subBucket)
```

Derive `subBucket` from a well-distributed attribute or valid hash to spread writes. Readers merge across sub-buckets with bounded fan-out.

### 54.2. Late Events

Late-arriving events for last month must land in the bucket matching event time/business rules rather than blindly using `now()`.

### 54.3. Never Use Time Buckets as Uniqueness Authority

If the same booking ID could land in two buckets across timezone boundaries or retries, enforce unique IDs / conditional checks at an authoritative store.

---

## 55. Long-Term Imbalance Warning Signs

Watch weekly/monthly trends:

- Max shard/node disk usage growing faster than average.
- 99th-percentile partition size climbing steadily.
- One tenant claiming an ever-larger share of QPS.
- Compaction backlogs failing to drain after peaks.
- New-node bootstrap and repair times lengthening.
- Hot-key share climbing despite flat total traffic.
- Read amplification rising after schema or query changes.
- One AZ hosting too many primaries or hot shards.
- Query p99 creeping upward with data age at flat request rates.
- High cache hit rate while one slot saturates CPU/NIC.

### 55.1. Watch the Slope

If max partition size grows 5% per week, plan archival or bucketing before reaching timeout territory.

### 55.2. Query Plan Regressions

An altered index or optimizer plan change can jump `examined` counts 100×. That is a hot spot caused by **workload cost shifting**, not sudden data skew.

---

# Part X — Testing and Runbooks

## 56. Designing Skew-Aware Benchmarks

Uniform random-key benchmarks fail to represent production if real traffic follows Zipf distributions or has hot tenants.

Test at minimum:

| Scenario | Distribution | What to observe |
| --- | --- | --- |
| Uniform baseline | Near-uniform keys | Baseline aggregate capacity |
| One hot read key | 30% of GETs on one key | Owner CPU/NIC and L1 effectiveness |
| One hot write key | 30% of writes on one key | Contention, p99, timeouts |
| One large partition | Millions of rows in one partition | Range scans, tombstones, repairs |
| Tenant skew | One tenant sends 50% of QPS | Routing and quotas |
| Monotonic keys | 90% of writes hit current range | Range/shard hot spot |
| Cold cache | Full app/cache restart | Origin avalanche |
| Node/AZ failure | Lose one failure domain | `N-1` headroom |
| Compaction overlap | Foreground + background I/O | p99 and disk saturation |
| Scan-heavy workload | Queries missing routing keys | Fan-out, CPU, I/O |
| Search hot spot | One index shard takes 60% of queries | Threadpools, merges, heap |

### 56.1. Measure Work Alongside QPS

At equal QPS, record `rowsExamined`, `bytesRead`, `shardsTouched`, `per-node max`, `p99`, retries, throttling, and error budgets.

### 56.2. Open-Loop Load

When testing saturation, use open-loop generators issuing requests on an independent arrival schedule; closed-loop generators drop offered load whenever the server slows down. Set safety caps to avoid unintentional outages.

### 56.3. Cold vs. Warm

Warm runs can mask physical I/O. Test cold caches, rolling restarts, and replica loss to expose worst-case paths.

---

## 57. Fault Injection: Testing Load Skew Under Failures

Faults to test in controlled environments:

1. Losing a cache primary owning a hot key.
2. Slow disk on one Cassandra replica.
3. Active MongoDB shard migration.
4. Network partition or high latency on one AZ.
5. Loss of Redis L2 sending all reads to the origin.
6. Driver connection pool pinned to Node A.
7. OpenSearch shard relocating or merging.
8. Large tenant launching a batch job during peak hours.
9. Growing compaction backlog.
10. CDC read-model lag driving fallback queries onto the origin.
11. Broken backoff triggering a retry storm.
12. Index/plan change spiking examined counts.

### 57.1. Verify Root Behavior Alongside Outcomes

Do not stop at "responses still returned after losing a node". Check p99, stale data, throttling, compensating traffic, retry budgets, and authoritative data consistency.

### 57.2. Bound Blast Radius

Never run destructive partition or network injection in production without approvals, runbooks, canaries, and rollback plans.

---

## 58. Emergency Runbook When One Node Overheats

### Phase A — Confirm

1. Identify timestamp, services, SLOs, and impacted tenants.
2. Compare max vs. mean node CPU, IOPS, network, disk, and p99.
3. Inspect per-shard/per-replica read/write QPS, bytes, and throttles.
4. Check deployment, index, cache, and compaction timelines.
5. Identify top query shapes and top keys/partitions via bounded telemetry.
6. Sample per-query plans/traces where safe.
7. Distinguish hot key, large partition, scan fan-out, node hardware fault, and retry amplification.

### Phase B — Protect Resources

8. Stop retry storms and trim unnecessary concurrency.
9. Enforce rate limits/quotas on abusive traffic or non-essential batch jobs.
10. Protect the origin with bulkheads and admission control.
11. Use stale cache/fallback **only** where staleness is permitted.
12. Never weaken consistency or drop uniqueness on bookings or payments.
13. Preserve headroom for replica failover and repair.

### Phase C — Fix Root Cause

14. Hot read: consider L1 caches, read copies, or replica routing.
15. Hot write: review write authority, sharded counters, or bucketing.
16. Wide partition: fix keys, ranges, TTLs, retention, or archival models.
17. Shard skew: rebalance/reallocate within rate limits.
18. Scans: add indexes, change read models, or rewrite queries.
19. Faulty node: replace or repair per engine runbook.
20. Compaction: drain backlogs and tune I/O scheduling safely.

### Phase D — Verify

21. Measure p95/p99, error rates, and max/mean normalized load.
22. Verify query work and top-key share dropped.
23. Validate data correctness and authorization.
24. Test `N-1`/failover in a controlled environment.
25. Confirm the hot spot did not simply migrate to another index, cache, or read model.
26. Document root cause, countermeasures, dashboards, and regression tests.

---

## 59. Common Misconceptions

### 59.1. "Cluster average CPU is low so the cluster is healthy"

False. One hot node can break p99 for a user cohort while peers sit idle.

### 59.2. "Adding shards always splits a hot key"

False. One logical key still routes to a single owner.

### 59.3. "A hot partition is always a large partition"

False. A tiny partition hammered by intense read/write rates is still hot.

### 59.4. "A large partition is always hot"

False. It can be cold yet still threaten repairs, compaction, and surprise queries.

### 59.5. "Even disk usage means even workload"

False. Storage size and read/write rates are independent.

### 59.6. "Even QPS means even node load"

False. Query cost, payload sizes, cache hits, and background jobs vary.

### 59.7. "`LIMIT 20` reads only 20 rows"

False. Queries may scan countless entries/tombstones or sort before limiting output.

### 59.8. "One hot replica means a bad partition key"

It might be driver read preferences, networking, compaction, or host capacity.

### 59.9. "One shard is hot, so just move a chunk"

If one hot key dominates that chunk, moving it merely moves the hot spot.

### 59.10. "High quorum automatically balances read load"

False; contacted replicas and routing depend on exact consistency and read paths.

### 59.11. "Enabling Redis LFU scales a hot key infinitely"

LFU keeps hot keys in RAM; it does not split single-key request processing.

### 59.12. "Redis big keys and hot keys are the same"

False. Size and access frequency are independent dimensions.

### 59.13. "MongoDB hashed shard keys always beat range keys"

Hashing spreads distinct keys yet complicates range queries; one logical hot key still bottlenecks.

### 59.14. "Wider Cassandra partitions are better because there are fewer partitions"

Wide partitions raise tombstone scan, read amplification, and repair/compaction risks.

### 59.15. "DynamoDB adaptive capacity solves every single-key hot spot"

Never assume that. Per-item, physical partition, and access-pattern limits still apply.

### 59.16. "A GSI cannot run hot if the base table is balanced"

False. A GSI has its own key schema and distribution.

### 59.17. "Partition size equals record count times average size"

Only a rough estimate; compression, indexes, cells, and payload skew create wide gaps.

### 59.18. "Per-raw-key metrics are always better"

They cause cardinality explosions and leak IDs/PII.

### 59.19. "`SLOWLOG` records every hit to a hot Redis key"

False. It logs only commands exceeding the slow threshold, not total QPS per key.

### 59.20. "`MEMORY USAGE` is the bytes transferred per `GET`"

False. It estimates server RAM occupied by the key.

### 59.21. "Full production tracing is free"

Tracing and profiling add overhead and security risks. Use controlled sampling.

### 59.22. "Rebalancing adds no load"

Migrations and streaming consume I/O, network, and disk headroom, worsening active incidents.

### 59.23. "Sharded counters work for last-item inventory"

Not without protecting invariants, escrow, or reservation authority.

### 59.24. "Monthly bucketing always eliminates write hot spots"

If all writes hit the current month's key, the hot spot persists.

### 59.25. "High cache hit rate proves no key is too hot"

A Redis primary can still saturate CPU or NIC serving 100% cache hits.

### 59.26. "An `IXSCAN` query is guaranteed cheap"

Index range scans can traverse huge numbers of entries and drive heavy I/O.

### 59.27. "Adding indexes has zero write cost"

Index updates, storage, and compaction all cost resources; measure the write path too.

### 59.28. "Lower p50 proves the hot spot is gone"

p99, retries, throttles, `N-1` headroom, and per-tenant metrics must improve too.

### 59.29. "Just add a cache without fixing the origin query"

Cache failovers or evictions send the full storm straight back to the expensive origin query.

### 59.30. "Permissions don't matter when inspecting top tenants"

Operational metrics can expose sensitive IDs; enforce access control, retention, and pseudonymization.

---

## 60. Hands-On Exercises

### Exercise 1 — Hot Key or Large Partition?

Key A is 250 B taking 100,000 GET/s. Partition B is 8 GiB with 1 read/day.

**Question:** Which is a hot key and which is a large cold partition?

**Hint:** A is hot by frequency; B is large yet cold.

### Exercise 2 — Max/Mean

Six nodes handle reads/s: 30,000, 6,000, 6,000, 6,000, 6,000, 6,000. Compute the mean and max/mean.

**Hint:** Mean 10,000; ratio 3.

### Exercise 3 — Capacity Normalization

Node A runs 18,000/20,000 sustainable QPS; Node B runs 9,000/10,000.

**Question:** Which node has higher normalized load?

**Hint:** Both are at 90%.

### Exercise 4 — Hot-Key Share

Total 75,000 GET/s; key K receives 15,000 GET/s. Compute \(H_K\).

**Hint:** 20%.

### Exercise 5 — Average CPU

10 nodes: 1 node at 98% CPU, 9 nodes at 25% CPU.

**Question:** Why can't average CPU prove the cluster is healthy?

**Hint:** The hot node can still cause timeouts for the partitions it owns.

### Exercise 6 — Bytes vs. QPS

Key X: 20,000 reads/s × 100 bytes. Key Y: 200 reads/s × 5 MiB.

**Question:** Which key poses higher network throughput pressure when transferring full payloads?

**Hint:** Compute bytes/s, not just QPS.

### Exercise 7 — Logical vs. Physical

200 logical partitions live across 8 physical shards. Can you emit metric `partitionsTouched=8`?

**Hint:** No; distinguish logical partitions from physical shards.

### Exercise 8 — Replica Contacts

A partition has `RF=3`, and a query contacts 2 replicas per read policy. Does that mean the query touched 2 logical partitions?

**Hint:** No; still 1 logical partition, 2 replica contacts under that assumption.

### Exercise 9 — Cassandra Wide Partition

A customer has 3 million rows in one partition. The API wants only the 20 newest events.

**Question:** Which factors should you inspect before choosing time bucketing?

**Hint:** Clustering, tombstones, SSTables/read, partition-size histograms, query ranges, and heat.

### Exercise 10 — Tombstone Scanning

A query returns 10 rows yet the engine scans tens of thousands of tombstones.

**Question:** Why doesn't `LIMIT 10` make the query cheap?

**Hint:** The engine must skip tombstones to locate live rows.

### Exercise 11 — Monthly Bucketing

A tenant writes 50,000 events/s into `(tenantId, currentMonth)`.

**Question:** Does monthly bucketing immediately relieve hot writes?

**Hint:** Not if all writes still target the current-month bucket.

### Exercise 12 — Sub-Buckets

Add `subBucket=hash(eventId)%N` to the partition key. What do you gain and lose?

**Hint:** Writes spread better; reads must fan out/merge `N` buckets and handle ordering.

### Exercise 13 — MongoDB Monotonic Key

Shard key is ascending `createdAt`, concentrating new writes on the tail range.

**Question:** Which type of skew occurs?

**Hint:** Hot write range; revisit key design or read/write distribution strategy.

### Exercise 14 — MongoDB Shard Routing

A query omits the shard key yet returns one document.

**Question:** Why might it still touch multiple shards?

**Hint:** Scatter-gather; check `explain` and per-shard details.

### Exercise 15 — Data Skew vs. Traffic Skew

Shard A: 10 GiB, 35,000 QPS. Shard B: 60 GiB, 2,000 QPS.

**Question:** Does adding disk to B help p99 on A?

**Hint:** No; the bottleneck is traffic/cost on A.

### Exercise 16 — Redis Hash Tags

Many keys share `{catalog}` in Redis Cluster.

**Question:** Why can one slot run hot?

**Hint:** Hash tags force all those keys into the same slot/primary.

### Exercise 17 — Redis Big Keys

`MEMORY USAGE` of a key is 30 MiB.

**Question:** Can you conclude it receives high GET/s or that every GET reads 30 MiB from disk?

**Hint:** No; you need request rates and operation types.

### Exercise 18 — Read Replicas

Using Redis replicas to read a hot key. Which risks must be documented?

**Hint:** Replica lag, routing, `N-1` capacity, stale reads.

### Exercise 19 — DynamoDB GSI

Base table PK has high cardinality; GSI PK has only three status values.

**Question:** Why can the GSI run hot?

**Hint:** Low-cardinality keys concentrate index writes and reads.

### Exercise 20 — DynamoDB Throttling

The table as a whole has spare capacity, yet one hot key throttles.

**Question:** Where should you investigate?

**Hint:** Per-key contributions, GSIs, adaptive-capacity limits, and partition-key access.

### Exercise 21 — Retry Storms

Each logical request retries three times. The API receives 4,000 requests/s.

**Question:** How can backend attempts/s exceed 4,000?

**Hint:** Measure real retry attempts, not just user requests; if each request runs three total attempts, that is 12,000 attempts/s.

### Exercise 22 — Noisy Tenants

One tenant drives 70% of writes. How do you protect remaining tenants?

**Hint:** Quotas/rate limits, bulkheads, isolation, and partition-key redesign.

### Exercise 23 — Cache Avalanche

L1 + Redis cache are lost, hitting the origin with 50,000 GET/s simultaneously.

**Question:** Which measures dampen the impact?

**Hint:** Single-flight, bounded fallback, SWR where valid, prewarming, and rate limits.

### Exercise 24 — Search Hot Shards

OpenSearch has 10 shards all ~20 GiB, yet one shard handles 60% of queries.

**Question:** Why is disk rebalancing insufficient?

**Hint:** Data sizes are balanced while query routing/traffic is skewed.

### Exercise 25 — Metric Cardinality

Why shouldn't `partitionKey` be a Prometheus label across 20 million partitions?

**Hint:** Cardinality explosion and privacy. Use top-K, sketches, or sampling.

### Exercise 26 — Tracing

One Cassandra trace shows only Replica B is slow.

**Question:** Can you conclude all queries are slow because of B?

**Hint:** Not yet; cross-check sampled traces and per-node metrics.

### Exercise 27 — Rebalancing During an Incident

A hot node sits at 95% disk IOPS; an operator wants to trigger cluster-wide migration immediately.

**Question:** What is the risk?

**Hint:** Migration adds I/O, network, and compaction; enforce throttling, headroom, and runbooks.

### Exercise 28 — Failover Capacity

4 read copies, each safe up to 8,000 GET/s, total load 24,000. Lose one copy—what is the new average load per surviving copy?

**Hint:** 8,000, leaving zero headroom.

### Exercise 29 — Skewed Load Tests

Uniform benchmark achieves 20 ms p99, yet production with one giant tenant suffers 800 ms p99.

**Question:** What is the test suite missing?

**Hint:** Hot tenants, large partitions, Zipf skew, bursts, realistic read/write mix, and per-shard sampling.

### Exercise 30 — Capstone Diagnostic Design

A Java car-rental app uses MongoDB for bookings, Cassandra for trip history, DynamoDB for customer read tables, Redis cache, and OpenSearch for vehicle search. Production p99 jumps after an ad campaign.

Design a diagnostic report covering:

1. SLO scope, time window, and tenant/region.
2. Per-node CPU, IOPS, network, disk, p99, and retry attempts.
3. Max/mean normalized load, CV, or Gini if useful.
4. Top read/write keys, query shapes, and PII-safe hot partition IDs.
5. Rows, documents, and index entries examined.
6. Logical partitions, shards, and replicas contacted.
7. Partition-size histograms, large rows, tombstones, and SSTables.
8. MongoDB `explain` and sharding routing.
9. Cassandra table metrics and tracing.
10. DynamoDB GSIs, Contributor Insights, and capacity.
11. Redis slot, big-key, and hot-key observations.
12. OpenSearch shard, index, and profile metrics.
13. Retry storm, cache cold-start, and client polling analysis.
14. At least three evidence-backed root-cause hypotheses.
15. Mitigations per hot read, hot write, large partition, or placement issue.
16. Benchmark, `N-1` failover, and data-access governance plans.
17. Verification and rollback metrics.

**Hint:** The report must explain **why Node A does disproportionate work**, not merely list CPU and conclude "buy bigger machines".

---

## 61. Observability and Diagnosis Checklist

### A. Define the Exact Imbalance Type

1. Identify the NoSQL origin of truth and topology.
2. Separate key, logical partition, physical shard, replica, and node.
3. Separate hot reads, hot writes, large partitions, and placement skew.
4. Separate data bytes, QPS, work units, latency, and error rates.
5. Scope every metric to the right region, AZ, tenant, and time window.

### B. Observe

6. Show max/mean normalized load and headroom on dashboards, not averages alone.
7. Track per-node, per-shard, and per-replica CPU, disk, IOPS, and network.
8. Track partition-size distributions/histograms where supported.
9. Run top-K read/write or heavy-hitter sampling safely.
10. Track query-shape latency and scanned/returned counters.
11. Track retry, timeout, throttle, and queue metrics.
12. Track compaction, tombstones, SSTables, and GC indicators.
13. Track per-tenant workload/tier metrics with bounded cardinality.
14. Document whether metrics are direct or estimated and their exact scope.

### C. Find Root Cause

15. Correlate deploy, reshard, cache, maintenance, and traffic timelines.
16. Check hot-key shares and normalized utilization.
17. Inspect per-shard skew, routing fan-out, and replica read preferences.
18. Investigate partition width, tombstones, TTLs, and large payloads.
19. Inspect query plans, indexes, ranges, and scan amplification.
20. Separate retry storms from the original fault.
21. Distinguish node hardware/network faults from data-model hot spots.
22. Check background compaction and repair jobs.
23. Never assume "has an index" means a query is cheap.
24. Never assume evenly distributed keys mean evenly distributed work.

### D. Remediate

25. For hot reads, evaluate L1 caches, read replicas, read copies, or edge caching.
26. For hot writes, protect invariants before bucketing or sharding.
27. For large partitions, choose time buckets, retention, and archival matching workloads.
28. For shard/placement skew, rebalance with rate limits and headroom.
29. For scan-heavy queries, update indexes, access patterns, or read models.
30. For noisy tenants, enforce quotas, isolation, and rate limits.
31. For cache stampedes, apply single-flight, TTL jitter, and bounded fallback.
32. Never trust stale caches for payments, inventory, or authorization.
33. Size throughput across failure domains and `N-1`.
34. Measure new read and write costs after schema changes.

### E. Verify and Operate

35. Compare p95/p99, errors, and max normalized utilization before and after.
36. Measure rows examined, bytes read, fan-out, and top-key share.
37. Test uniform vs. skewed loads, cold caches, bursts, and failovers.
38. Verify correctness, consistency, and multi-tenant authorization.
39. Test canaries, rollbacks, and capacity/compaction impacts.
40. Maintain runbooks for incidents and growing partition trends.
41. Never enable full-cluster tracing that overloads production.
42. Never leak raw IDs or PII through metrics or logs.

### Action Selection Matrix

| Dominant signal | Likely diagnosis | Mitigation to validate |
| --- | --- | --- |
| One small key takes 40% of GET/s | Hot read key | L1/read copies/replicas, reduce polling |
| One item takes 60,000 updates/s | Hot write key | Write authority, sharded counter if valid |
| Partition has millions of rows, high tombstones | Wide partition | Time buckets, TTL policy, compaction |
| One shard has high CPU/p99, even disk | Traffic skew or expensive query | Per-shard query/key attribution |
| One node's disk is multiples of peers | Placement or data-size skew | Shard balance / data-model review |
| One timestamp range absorbs nearly all writes | Monotonic hot range | Routing / shard-key strategy |
| One Redis slot hot while peers idle | Hot slot | Inspect hash tags/placement, read replication |
| High Redis cache hit yet CPU saturated | Hit-path bottleneck | L1/read copies, payload/network tuning |
| DynamoDB table has headroom yet keys throttle | Hot partition key / GSI | Contributor Insights, schema/adaptive limits |
| High Cassandra read p99 on large partition | Tombstones / SSTables / wide partition | Table metrics, traces, bucketing |
| High OpenSearch shard p99/rejections | Hot search/index shard | Query profile, routing, merge/shard layout |
| `GET` returns 20 items yet scans heavily | Read amplification | Indexes, partition keys, read model |
| Node lags, retries spiral upward | Retry amplification | Backoff, breakers, origin diagnosis |
| All app caches restart simultaneously | Cold-cache stampede | Prewarm, single-flight, bounded fallback |
| One tenant consumes 70% of cluster | Noisy tenant | Rate limits, quotas, isolation |
| Headroom vanishes when one node drops | Insufficient `N-1` capacity | Replicas/copies, traffic budgets, topology |

**Conclusion:** Detecting **hot spots, large partitions, and uneven distribution** is a matter of **observing at the right layer and in the right units** across NoSQL systems. Separate **data volume** from **access load**, distinguish **logical partitions** from **physical shards**, and measure **max/mean normalized load, partition-size histograms, top hot keys, examined work, I/O bytes, p99, retries, and throttling** over time. Hot read keys typically call for distributing read serving; hot write keys demand write redesigns that still protect invariants; wide partitions require examining clustering, tombstones, retention, and bucketing; shard skew calls for placement and routing analysis. Sound optimization is not "throw nodes at it until the red disappears", but **pinpointing what creates disproportionate work, measuring the cause, testing controlled interventions, and verifying performance, correctness, and fault tolerance together**.
