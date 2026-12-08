# TS.MRANGE, Sample Merging, and Time-Based Aggregation in Redis

Monitoring systems continuously record samples of temperature, CPU, API latency, power usage, traffic volume, or IoT device signals. When the number of series reaches thousands or millions, applications need to query not just a single sensor, but also answer questions such as: **what is the average temperature every two minutes in the north zone**, **which server had the highest value in each window**, or **how many valid samples were collected in the past hour?**

In the Redis ecosystem, **RedisTimeSeries** provides dedicated commands for time series. **TS.MRANGE** queries multiple time series simultaneously by **labels**, **AGGREGATION** collapses each series' samples into time buckets, and **GROUPBY ... REDUCE** aggregates across series sharing the same group. Without distinguishing these three layers, dashboards can easily display a calculation that is technically valid yet semantically wrong.

This lesson belongs to the **Specialized Data Types** chapter of the Redis module, connecting knowledge of key design, TTL and retention, Java clients, replication, Redis Cluster, performance monitoring, and troubleshooting.

## 1. RedisTimeSeries and the Goal of TS.MRANGE

A time series is stored under one Redis key containing **(timestamp, value)** samples:

- **Timestamp** is an integer in **milliseconds since Unix epoch**.
- **Value** is a floating-point measurement.
- **Labels** are name–value metadata for the **entire series**, such as metric=temp, site=lab, zone=north.
- **Sample** differs from label: timestamp/value belong to each measurement point, whereas labels identify and select series.

~~~text
ts:lab:temp:A
  labels: metric=temp, site=lab, zone=north, device=A
  1710000000000 -> 20
  1710000060000 -> 22
  1710000120000 -> 24
  1710000180000 -> 26
~~~

Important commands:

| Command | Purpose |
| --- | --- |
| **TS.CREATE** | Create a time series, configure labels and retention |
| **TS.ADD** | Add one sample to a series |
| **TS.MADD** | Add multiple samples |
| **TS.RANGE** | Read one series over a time range |
| **TS.MRANGE** | Read multiple series selected by labels |
| **TS.MREVRANGE** | Read multiple series in reverse time order |
| **TS.GET / TS.MGET** | Read the latest sample of one or more series |
| **TS.INFO** | Inspect metadata, retention, and compaction |
| **TS.CREATERULE** | Create an aggregation rule into another series |

RedisTimeSeries is not present by default on every minimal Redis server. `TS.*` commands require the Time Series capability in your Redis build/distribution.

## 2. Checking the Environment and Initializing Study Data

On local or staging Redis:

~~~bash
redis-cli COMMAND INFO TS.CREATE
redis-cli COMMAND INFO TS.ADD
redis-cli COMMAND INFO TS.MRANGE
redis-cli MODULE LIST
~~~

COMMAND INFO shows whether commands are registered. MODULE LIST can help on module-based builds, but is not the sole check on builds with built-in Time Series. Cross-check version, ACLs, and Redis Cluster topology as well.

### 2.1. Three Simulated Sensors

Use only keys prefixed with **ts:lab:** in a test environment:

~~~bash
redis-cli DEL ts:lab:temp:A ts:lab:temp:B ts:lab:temp:C

redis-cli TS.CREATE ts:lab:temp:A \
  LABELS metric temp site lab zone north device A

redis-cli TS.CREATE ts:lab:temp:B \
  LABELS metric temp site lab zone north device B

redis-cli TS.CREATE ts:lab:temp:C \
  LABELS metric temp site lab zone south device C
~~~

Write four samples one minute apart for each sensor:

~~~bash
redis-cli TS.ADD ts:lab:temp:A 1710000000000 20
redis-cli TS.ADD ts:lab:temp:A 1710000060000 22
redis-cli TS.ADD ts:lab:temp:A 1710000120000 24
redis-cli TS.ADD ts:lab:temp:A 1710000180000 26

redis-cli TS.ADD ts:lab:temp:B 1710000000000 18
redis-cli TS.ADD ts:lab:temp:B 1710000060000 20
redis-cli TS.ADD ts:lab:temp:B 1710000120000 22
redis-cli TS.ADD ts:lab:temp:B 1710000180000 24

redis-cli TS.ADD ts:lab:temp:C 1710000000000 30
redis-cli TS.ADD ts:lab:temp:C 1710000060000 32
redis-cli TS.ADD ts:lab:temp:C 1710000120000 34
redis-cli TS.ADD ts:lab:temp:C 1710000180000 36
~~~

Reference dataset for this lesson:

| Timestamp (ms) | Relative minute | A: north | B: north | C: south |
| --- | ---: | ---: | ---: | ---: |
| 1710000000000 | 0 | 20 | 18 | 30 |
| 1710000060000 | 1 | 22 | 20 | 32 |
| 1710000120000 | 2 | 24 | 22 | 34 |
| 1710000180000 | 3 | 26 | 24 | 36 |

**1710000000000** is a multiple of **120000**, so epoch-aligned 2-minute bucket examples have easy-to-verify boundaries. Values are simulated data, uniformly in degrees Celsius.

## 3. TS.MRANGE Syntax

Abbreviated syntax to identify the main option groups:

~~~redis
TS.MRANGE fromTimestamp toTimestamp
  [LATEST]
  [FILTER_BY_TS timestamp ...]
  [FILTER_BY_VALUE min max]
  [WITHLABELS | SELECTED_LABELS label ...]
  [COUNT count]
  [ALIGN align]
  [AGGREGATION aggregator bucketDuration
    [BUCKETTIMESTAMP start|end|mid] [EMPTY]]
  FILTER filterExpr ...
  [GROUPBY label REDUCE reducer]
~~~

Option details can vary by RedisTimeSeries version. Key components to understand:

| Component | Meaning |
| --- | --- |
| **fromTimestamp / toTimestamp** | Bound the time range |
| **FILTER** | Select time series matching labels |
| **FILTER_BY_TS** | Filter samples by specific timestamps |
| **FILTER_BY_VALUE** | Filter samples by value range |
| **WITHLABELS** | Return labels alongside data |
| **SELECTED_LABELS** | Return only specified labels |
| **COUNT** | Limit number of result samples/buckets |
| **ALIGN** | Align bucket start offset |
| **AGGREGATION** | Roll up over time within each time series |
| **GROUPBY ... REDUCE** | Roll up across time series sharing a label |

### 3.1. Reading All Sensors

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  WITHLABELS FILTER metric=temp site=lab
~~~

This query selects A, B, and C because all three share metric=temp and site=lab, returning samples in the specified time range. No need to list all three keys.

### 3.2. Reading Only the North Zone

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER metric=temp site=lab zone=north
~~~

Results include only A and B. **FILTER zone=north selects series labeled north**, rather than filtering individual samples by historical sensor location.

### 3.3. Do Not Confuse TS.RANGE with TS.MRANGE

~~~bash
redis-cli TS.RANGE ts:lab:temp:A 1710000000000 1710000180000
~~~

TS.RANGE takes a single known input key. TS.MRANGE selects multiple keys using the label index and can group them; its cost scales with the number of matched series and does not stay free as series count grows large.

## 4. Designing Labels for Accurate FILTER Queries

Common labels in telemetry data:

~~~text
metric = temp
unit   = celsius
site   = lab
zone   = north
device = A
tenant = tenant42
~~~

A sound labeling policy:

1. Keep **metric and unit** consistent; do not mix temperature with humidity.
2. Keep zone and site names in consistent enums/casing.
3. Include a mandatory tenant label when sharing multi-tenant infrastructure.
4. Avoid writing requestId as a label unless you genuinely need to query by requestId.
5. Do not arbitrarily change historical device labels if relabeling makes past samples appear to belong to a new zone.
6. Never store secrets/passwords/tokens in labels.

### 4.1. Filters Are Not Authorization Checks

If `tenant=tenant42` exists, the Java API must derive `tenant42` from the authenticated identity and enforce the query constraint. Allowing users to pass arbitrary filters lets them query another tenant's data.

**The label index is a lookup mechanism, not an access-control boundary.** Redis ACLs, key separation, and API authorization still must be enforced.

### 4.2. Cardinality Cost

A system with 10,000 devices × 5 metrics can create 50,000 series. Creating a separate time series per request causes key counts and label metadata to grow rapidly.

Use stable identifiers per device and metric type paired with retention/compaction, rather than turning every individual event into a new series.

## 5. AGGREGATION Merges Samples into Time Buckets

An aggregation divides the timeline into equal-length buckets of **bucketDuration** and applies an aggregator to each series' samples within that bucket.

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab
~~~

**120000** means 120,000 ms = 2 minutes. For A:

~~~text
Bucket 0: [1710000000000, 1710000120000)
  Samples: 20, 22
  avg = 21

Bucket 1: [1710000120000, 1710000240000)
  Samples: 24, 26
  avg = 25
~~~

Per-series aggregation table:

| Series | Bucket starting 1710000000000 | Bucket starting 1710000120000 |
| --- | ---: | ---: |
| A | 21 | 25 |
| B | 19 | 23 |
| C | 31 | 35 |

At this step, **A and B have not been merged into north yet**. Each series has its own result.

### 5.1. Buckets Are Half-Open Intervals

Each bucket is described as:

\[
[b,\;b+d)
\]

where b is the bucket start timestamp and d is duration.

A sample at exact timestamp b+d belongs to the next bucket, not the previous one. Distinguish the TS.MRANGE query range from `fromTimestamp` to `toTimestamp` from bucket boundaries: querying up to an endpoint does not force a bucket to end at that endpoint.

~~~mermaid
flowchart LR
    A["Minute 0: 20"] --> B["Bucket 0: minutes [0,2)"]
    C["Minute 1: 22"] --> B
    D["Minute 2: 24"] --> E["Bucket 1: minutes [2,4)"]
    F["Minute 3: 26"] --> E
    B --> G["avg = 21"]
    E --> H["avg = 25"]
~~~

A bucket with fewer samples than expected still aggregates over the samples present; Redis does not fabricate missing measurements.

## 6. Aggregators and Measurement Semantics

| Aggregator | Computation | Suitable scenario |
| --- | --- | --- |
| **avg** | Arithmetic mean over samples | Average temperature/latency per sample |
| **sum** | Sum of values in bucket | Event counts or addable measurements |
| **min** | Minimum sample | Lower bound, lowest temperature |
| **max** | Maximum sample | Spikes, peak temperature |
| **count** | Sample count | Ingestion frequency |
| **first** | Earliest value in bucket | Start-of-period state |
| **last** | Latest value in bucket | End-of-period state |
| **range** | max - min | Fluctuation span |
| **std.p / std.s** | Population / sample standard deviation | Spread |
| **var.p / var.s** | Population / sample variance | Variability analysis |

Some versions support additional specialized aggregators. In production, verify **aggregator names and missing/NaN handling** on your deployed RedisTimeSeries build.

### 6.1. Sample AVG Is Not Always Time AVG

If a sensor sends 10 samples during minute one and 1 sample during minute two, `avg` weights minute one much more heavily. If the domain needs weighting by how long each value held, design an appropriate **time-weighted average** method.

### 6.2. SUM of Temperatures Is Rarely Useful

Adding 20°C + 22°C = 42 does not represent "room temperature" in any useful physical sense. AVG, min, or max are usually more appropriate.

Conversely, if each sample is orders placed within **non-overlapping intervals**, SUM can represent total orders in the bucket.

### 6.3. Count Is Sample Count, Not Device Count

If one sensor records 100 times in a bucket, `AGGREGATION count` returns 100. It does not mean 100 sensors or 100 seconds were measured.

## 7. GROUPBY ... REDUCE Merges Across Multiple Series

TS.MRANGE supports grouping results by label:

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  WITHLABELS \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE avg
~~~

This command has two logical steps:

1. **AGGREGATION avg 120000**: computes the 2-minute average for each sensor.
2. **GROUPBY zone REDUCE avg**: at each bucket timestamp, averages across sensors in the same zone.

Manual calculation for the first bucket:

~~~text
A (north) = (20 + 22) / 2 = 21
B (north) = (18 + 20) / 2 = 19
C (south) = (30 + 32) / 2 = 31

north = (21 + 19) / 2 = 20
south = 31
~~~

Next bucket:

~~~text
A (north) = (24 + 26) / 2 = 25
B (north) = (22 + 24) / 2 = 23
C (south) = (34 + 36) / 2 = 35

north = (25 + 23) / 2 = 24
south = 35
~~~

Expected result table:

| Group | Bucket start | REDUCE avg |
| --- | --- | ---: |
| north | 1710000000000 | 20 |
| north | 1710000120000 | 24 |
| south | 1710000000000 | 31 |
| south | 1710000120000 | 35 |

Group key formatting and RESP structures can vary between versions/clients. When verifying, check **zone, timestamp, and values** first rather than hardcoding exact CLI formatting text.

### 7.1. Difference Between FILTER and GROUPBY

- **FILTER zone=north** selects series labeled north before computation.
- **GROUPBY zone** partitions the FILTER-selected series into groups by zone value.
- If FILTER only selects north, GROUPBY does not bring south back.

### 7.2. Aligning Timestamps Before REDUCE

Reducers combine points sharing identical output timestamps. If raw series are written at different timestamps, GROUPBY on raw samples may not yield the intended "same-minute average."

**AGGREGATION with the same bucketDuration and ALIGN** brings series onto comparable timestamps.

## 8. REDUCE sum, min, max, avg: Picking the Right Computation Layer

You can change the reducer:

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE min
~~~

For north, the min of the **bucket averages** is **19** in bucket 0 and **23** in bucket 1.

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE max
~~~

For north, the results are **21** and **25**.

Do not treat REDUCE min over AVG values as equivalent to "min of all raw samples in the zone." To get the min of raw samples, use the appropriate aggregation/reduction from the start.

### 8.1. Sum of Counts

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION count 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE sum
~~~

In the demo dataset, each series has **two samples per bucket**. North has two sensors, so **total sample count = 4** per bucket; south has one sensor, total = 2.

### 8.2. Unit and Metric Must Be Consistent

Never group series whose values mix **temperature °C**, **humidity %**, and **energy kWh**. Label filters must narrow to the exact metric/unit before GROUPBY.

## 9. The Average-of-Averages Trap

This is an especially dangerous pitfall when devices report at different frequencies.

Suppose in the same bucket:

~~~text
Sensor A: 1 sample with value 20
Sensor B: 3 samples with values 30, 30, 30
~~~

Using AGGREGATION avg followed by GROUPBY zone REDUCE avg gives:

\[
\frac{20+30}{2}=25
\]

Whereas the average across **all four samples** is:

\[
\frac{20+30+30+30}{4}=27.5
\]

**25** weights each sensor equally. **27.5** weights each sample equally. Neither is universally right without stating the exact question.

### 9.1. How to Compute Sample-Weighted Average

Compute per-bucket sum and sample count, then sum across sensors:

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION sum 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE sum

redis-cli TS.MRANGE 1710000000000 1710000180000 \
  AGGREGATION count 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE sum
~~~

In Java:

~~~text
weightedAverage(zone, bucket) =
    totalSum(zone, bucket) / totalCount(zone, bucket)
~~~

Divide only when **totalCount > 0**. Join the two results by **(zone, timestamp)** rather than by list index, because buckets may be missing.

**Consistency limit:** two separate TS.MRANGE calls may observe data changing between calls. If an exact snapshot is needed, design a data cutoff or dedicated preaggregation mechanism.

### 9.2. Sample Average Differs from Time-Weighted Average

A sensor emitting many samples during a sharp spike skews sample average higher than time-weighted average. If duration weighting is needed, define interpolation, valid intervals, and version-appropriate specialized aggregators.

Do not assume `avg` in RedisTimeSeries automatically performs every form of weighted averaging.

## 10. ALIGN and Bucket Boundaries

With the same bucket duration, different alignment anchors partition samples differently.

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab
~~~

**ALIGN 0** aligns to the Unix epoch. The lesson dataset chose a starting timestamp divisible by 120000, so two 2-minute buckets start at:

~~~text
1710000000000
1710000120000
~~~

Some versions support aligning by explicit timestamp or query start/end. Check the options accepted by your deployed version.

### 10.1. Why Does ALIGN Affect Results?

If a query starts 30 seconds offset and aligns to query start, bucket boundaries no longer match even minutes as with ALIGN 0. Boundary samples can fall into adjacent groups, changing AVG.

Standardize **bucket duration**, **ALIGN**, **time zone interpretation**, and **display timestamp rules** across every dashboard.

### 10.2. ALIGN Does Not Modify Source Data

ALIGN affects only how buckets are partitioned during aggregation. TS.ADD keeps the stored timestamps untouched.

## 11. BUCKETTIMESTAMP: Representing Results at Start, Mid, or End of Bucket

The AGGREGATION option can choose the representative timestamp:

~~~redis
AGGREGATION avg 120000 BUCKETTIMESTAMP start
AGGREGATION avg 120000 BUCKETTIMESTAMP mid
AGGREGATION avg 120000 BUCKETTIMESTAMP end
~~~

- **start** represents the bucket by its start timestamp.
- **mid** represents the bucket by its midpoint timestamp.
- **end** represents the bucket by its end timestamp per RedisTimeSeries semantics.

Changing BUCKETTIMESTAMP **does not change which samples belong to a bucket** and does not create a new sensor measurement at that timestamp.

### 11.1. Aligning Charts

If one dashboard plots points at bucket start and another plots at bucket end, two curves look shifted despite using identical data. This is particularly misleading when combining RedisTimeSeries metrics with other telemetry systems.

Document clearly in the API: aggregated timestamps represent **bucket start/mid/end**, not necessarily an actual measurement timestamp.

## 12. COUNT, FILTER_BY_TS, and FILTER_BY_VALUE

### 12.1. COUNT Caps Returned Points

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  COUNT 2 FILTER metric=temp site=lab
~~~

COUNT limits the number of returned points per matched series. When combined with AGGREGATION, check the running version's semantics to understand whether the limit applies to raw or aggregated results.

Never expose endpoints allowing unbounded COUNT or multi-year raw queries.

### 12.2. FILTER_BY_VALUE Filters Samples by Value

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER_BY_VALUE 22 30 \
  FILTER metric=temp site=lab
~~~

On the demo set:

- A returns samples 22, 24, 26.
- B returns 22 and 24.
- C returns 30; samples 32, 34, 36 fall outside the range.

When combining FILTER_BY_VALUE with AVG, remember you are selecting **raw samples meeting the condition**, not buckets whose average meets the condition. To filter by **bucket AVG**, compute the aggregate first and filter results in Java.

### 12.3. FILTER_BY_TS Selects Specific Timestamps

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER_BY_TS 1710000000000 1710000120000 \
  FILTER metric=temp site=lab
~~~

This retrieves samples matching the two requested timestamps within the query bounds. FILTER_BY_TS differs from the `fromTimestamp/toTimestamp` range and from label FILTER.

## 13. EMPTY and Interpreting Buckets Without Samples

An offline sensor can leave gaps:

~~~text
Minute:      0   1   2   3   4   5
Sensor A:   20  21   -   -  24  25
~~~

If a 2-minute bucket has no samples, default output may **omit that bucket**. The **EMPTY** option can include empty buckets in results according to the aggregator and RedisTimeSeries version semantics.

~~~redis
TS.MRANGE 1710000000000 1710000300000
  AGGREGATION avg 120000 EMPTY
  FILTER metric=temp site=lab
~~~

### 13.1. Missing Is Not Zero

- **0°C** is a real measured value.
- **No sample** means the device did not send or data was discarded.
- **Undefined average** must never automatically become zero.

Filling zeros artificially pulls average temperature downward. APIs can return missing/null/gap, forward-fill within a valid staleness threshold, conditionally interpolate, or mark the sensor offline.

### 13.2. Groupby on Sparse Data

If north has A reporting while B is silent in a bucket, REDUCE avg may compute over only the series that still have results at that timestamp. Thus, the group average changes due to both **values** and **participating sensor count**.

Track reporting device counts and define explicit policies for missing sensors, especially for safety alerts.

## 14. LATEST and Compaction Rules

RedisTimeSeries allows creating compacted series from source series with **TS.CREATERULE**.

### 14.1. Creating Raw and Aggregate Series

~~~bash
redis-cli DEL ts:lab:raw:cpu ts:lab:avg1m:cpu

redis-cli TS.CREATE ts:lab:raw:cpu \
  LABELS metric cpu layer raw site lab device hostA

redis-cli TS.CREATE ts:lab:avg1m:cpu \
  LABELS metric cpu layer avg1m site lab device hostA

redis-cli TS.CREATERULE ts:lab:raw:cpu ts:lab:avg1m:cpu \
  AGGREGATION avg 60000
~~~

Here two series share the same metric with **different layers**, enabling APIs to pick raw or aggregate without double counting.

### 14.2. Unfinished Compaction Buckets

Compaction rules typically materialize aggregated data once a bucket meets RedisTimeSeries completion criteria. The current bucket may still be receiving samples, so the destination series does not yet contain finalized output like closed buckets.

**LATEST** in supported scenarios exposes the latest value of an incomplete compaction bucket:

~~~bash
redis-cli TS.MRANGE - + LATEST \
  FILTER metric=cpu layer=avg1m site=lab
~~~

Do not treat LATEST as a way to fetch all newest samples from a raw series. Its semantics relate to compaction and should be verified with a small dataset on your exact version.

### 14.3. Late Data

If a sensor sends historical samples after a bucket has closed, verify how your RedisTimeSeries version handles updating compaction results. For critical metrics, you may need rebuild/recomputation or sufficiently long raw retention for reconciliation.

## 15. Retention, Duplicate Timestamps, and Lifecycle

### 15.1. RETENTION Differs from Redis EXPIRE

~~~redis
TS.CREATE ts:lab:short
  RETENTION 86400000
  LABELS metric temp site lab zone north
~~~

**86400000 ms** equals one day. RETENTION defines the policy for keeping **old samples** inside the time series per server semantics.

By contrast:

~~~bash
redis-cli EXPIRE ts:lab:short 3600
~~~

sets a TTL on the **entire Redis key**. After one hour, the whole time series can be deleted, not just old samples.

### 15.2. Duplicate Timestamps

Each timestamp normally maps to one sample in a series. If a producer resends the same timestamp with a different value, RedisTimeSeries handles it via the configured **duplicate policy** or `ON_DUPLICATE` when supported.

Cases to consider:

- Retrying the same event after a timeout.
- Two sensors/producers writing to one series.
- Wanting first/last or min/max/sum on duplicate timestamps.

If `sum` is used when data is actually a retried event, values will be **double-counted**. Distinguish domain duplicates from independent concurrent measurements.

### 15.3. Writing Historical Samples

Data may arrive late after network recovery. Applications must account for retention bounds and compaction update behavior rather than assuming every historical sample will be accepted and retroactively update all stored aggregates.

## 16. Gauges, Cumulative Counters, and Per-Interval Event Counts

Three data categories commonly aggregated incorrectly:

| Metric type | Example | Usually meaningful aggregators |
| --- | --- | --- |
| **Gauge** | Temperature, RAM in use | avg, min, max, last |
| **Cumulative counter** | Total HTTP requests since startup | Delta/rate handling resets, not sum of raw counters |
| **Delta per interval** | Requests generated within each minute | sum of non-overlapping intervals |

### 16.1. Why Summing Cumulative Counters Is Wrong

~~~text
T0: 1000 requests since app start
T1: 1050 requests since app start
T2: 1090 requests since app start
~~~

The SUM of those numbers is **3140**, not requests served during the period. The increase from T0 to T2 is **90** assuming no counter reset and valid measurement conditions.

If a container restarts at T1, the counter can reset to 0; rules are required to detect resets and compute rate/delta.

### 16.2. SUM of Deltas Works When Intervals Do Not Overlap

If T1 records 5 requests for minute one and T2 records 7 requests for minute two, summing the two deltas gives **12 requests in 2 minutes**, provided intervals do not overlap and no samples are missing.

**Value units must be part of the data contract**, not merely inferred from the metric name.

## 17. Performance, Memory, and Cardinality

TS.MRANGE reads multiple series in one command, yet still processes data proportional to the matched series and selected ranges.

Cost factors:

1. Number of series matching FILTER.
2. Number of samples in from/to.
3. Bucket duration and aggregator.
4. Number of groups and series entering GROUPBY.
5. With WITHLABELS, extra metadata returned.
6. COUNT and response payload size.
7. Using raw vs. compacted series.
8. Key distribution across Redis Cluster.
9. Missing data, sample filtering, and generating empty buckets.

### 17.1. Do Not Load Full History on Every Refresh

~~~redis
TS.MRANGE - + FILTER metric=temp
~~~

is far too broad when there are tens of thousands of series and months of telemetry.

Better practices:

- Select only the displayed time window.
- Use 1-minute, 5-minute, or 1-hour AGGREGATION matching chart resolution.
- Narrow metric/site/tenant tightly.
- Use compaction for long history.
- Cap COUNT or time windows at the API layer.
- Monitor matched series counts and p95/p99 latency.

### 17.2. Label Metadata Cost

Many short series can consume substantial RAM for keys/label indexes. Measure **series cardinality**, sample counts, retention duration, compression, label index, and Redis overhead.

Do not estimate RAM simply as sample count × 16 bytes, because encoding, chunks, keys, and management metadata must also be accounted for.

## 18. Redis Cluster, Replication, and Reliability

A series key belongs to a single hash slot. Label-based TS.MRANGE may need to locate multiple series across different slots.

**Distributed multi-range and cross-shard GROUPBY capabilities depend on RedisTimeSeries version and distribution/topology.** Do not assume a TS.MRANGE sent to any node always aggregates every key across every shard without verifying.

Hash tag example:

~~~text
ts:{site-lab}:temp:A
ts:{site-lab}:temp:B
ts:{site-lab}:temp:C
~~~

Keys sharing the same hash tag land in the same slot, though if a site has millions of series this can cause a **hot slot**. Sharding decisions must balance grouped-query needs against load distribution.

### 18.1. Snapshots and Replica Lag

When devices write across multiple shards, a query's data may not represent an atomic cluster-wide snapshot at a single instant. Redis replication is normally asynchronous; after failover, recent samples not yet persisted or replicated may not match what clients just saw.

For near-real-time dashboards, slight lag may be tolerable; for billing, auditing, or legal SLAs, maintain an authoritative source of truth and reconciliation procedures.

### 18.2. Persistence and Aggregated Data

AOF/RDB, raw retention, compaction rules, and backups all affect recoverability. Do not treat a successful TS.ADD response as proof that every replica and every aggregate is durable.

## 19. Java/Spring Data Redis: Sending TS.MRANGE

Java applications can use a dedicated RedisTimeSeries client or send raw commands via `RedisConnection` if the driver supports it.

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class TimeSeriesQueryService {
    private final StringRedisTemplate redis;

    public TimeSeriesQueryService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] b(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object avgByZone(long fromMs, long toMs) {
        if (fromMs < 0 || toMs < fromMs) {
            throw new IllegalArgumentException("Invalid range");
        }

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "TS.MRANGE",
                b(Long.toString(fromMs)),
                b(Long.toString(toMs)),
                b("WITHLABELS"),
                b("ALIGN"), b("0"),
                b("AGGREGATION"), b("avg"), b("120000"),
                b("FILTER"), b("metric=temp"), b("site=lab"),
                b("GROUPBY"), b("zone"), b("REDUCE"), b("avg")
            )
        );
    }
}
~~~

**Object** is a low-level result that may contain nested arrays/bytes depending on RESP and client version. Production code must parse typed responses rather than returning raw `Object` directly to frontends.

Suggested DTOs:

~~~java
import java.util.List;

public record Bucket(long timestampMs, double value) {}

public record GroupSeries(
    String zone,
    List<Bucket> buckets
) {}
~~~

These record types are **application domain models**, not fixed RedisTimeSeries return types.

### 19.1. Weighted Average in Java

~~~java
public final class MetricMath {
    private MetricMath() {}

    public static double mean(double sum, double count) {
        if (!Double.isFinite(sum) ||
                !Double.isFinite(count) || count <= 0.0) {
            throw new IllegalArgumentException("Invalid sum/count");
        }
        return sum / count;
    }
}
~~~

With two TS.MRANGE calls fetching **AGGREGATION sum REDUCE sum** and **AGGREGATION count REDUCE sum**, join results by **group and bucketTimestamp**, never by index because buckets may be missing.

### 19.2. Input Validation

- **Instant.toEpochMilli()** produces milliseconds; never send Unix seconds.
- A 2-minute bucket is **120000**, not 120.
- Check `from <= to` and cap query window duration.
- Allowlist user-supplied labels and enforce the tenant filter.
- Cap maximum returned series/samples.
- Do not retry endlessly if a multi-year query overloads Redis.
- Validate numeric types and reject non-finite values.

## 20. Diagnosing Unexpected Results

~~~bash
redis-cli TS.INFO ts:lab:temp:A
redis-cli TS.RANGE ts:lab:temp:A 1710000000000 1710000180000

redis-cli TS.MRANGE 1710000000000 1710000180000 \
  WITHLABELS FILTER metric=temp site=lab

redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE avg

redis-cli INFO memory
redis-cli INFO stats
redis-cli SLOWLOG GET 10
~~~

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Unknown command TS.MRANGE | Missing Time Series or ACL | Check command/version |
| One series missing | Wrong FILTER label or expired key | TS.INFO, verify labels and retention |
| Only north visible, south missing | FILTER excludes south | Review conditions and GROUPBY |
| Zone AVG differs from hand calculation | AVG of AVG, uneven sample counts | Compute weighted average via sum/count |
| Misaligned buckets | Different ALIGN or bucket duration | Standardize alignment |
| Unexpected aggregated timestamp | BUCKETTIMESTAMP start/mid/end | Verify result timestamp convention |
| Missing bucket | Sensor offline or sparse data | Distinguish missing vs. 0, inspect EMPTY |
| COUNT drops trailing points | Result count limit | Design appropriate range and limits |
| LATEST differs from raw | Compaction bucket not finalized | Check rule and version |
| Cumulative counter sum huge | Summing cumulative values | Compute delta/rate handling resets |
| High latency | Too many matched series/samples | Tighter FILTER, larger buckets, compaction |
| Cluster results missing shards | Time Series topology lacks assumed support | Check routing/cluster-wide capability |
| Missing samples after failover | Insufficient replication/persistence | Reconcile against source data |

**Verification principle:** calculate 2–3 buckets by hand, compare against raw TS.RANGE, then cross-check TS.MRANGE AGGREGATION and GROUPBY. A smooth-looking chart does not prove the math is right.

## 21. Comprehensive Practice

Run only on local or staging Redis in namespace **ts:lab:**.

### Exercise 1 — Create Three Series and Inspect Raw Data

Run the commands from Section 2, then:

~~~bash
redis-cli TS.INFO ts:lab:temp:A
redis-cli TS.RANGE ts:lab:temp:A 1710000000000 1710000180000
redis-cli TS.RANGE ts:lab:temp:B 1710000000000 1710000180000
redis-cli TS.RANGE ts:lab:temp:C 1710000000000 1710000180000
~~~

Verify each series contains four samples.

### Exercise 2 — Use Label Filters

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER metric=temp site=lab zone=north
~~~

Why are only A and B returned?

### Exercise 3 — 2-Minute AVG per Sensor

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab
~~~

Prediction:

~~~text
A = 21, 25
B = 19, 23
C = 31, 35
~~~

### Exercise 4 — AVG by Zone

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  ALIGN 0 AGGREGATION avg 120000 \
  FILTER metric=temp site=lab \
  GROUPBY zone REDUCE avg
~~~

Verify north **20, 24**, south **31, 35**.

### Exercise 5 — Min/Max of Bucket Averages

Replace REDUCE avg with REDUCE min and then max. For north, explain why:

~~~text
Bucket 0: min=19, max=21
Bucket 1: min=23, max=25
~~~

These are not min/max across all raw samples in the zone.

### Exercise 6 — FILTER_BY_VALUE

~~~bash
redis-cli TS.MRANGE 1710000000000 1710000180000 \
  FILTER_BY_VALUE 22 30 \
  FILTER metric=temp site=lab
~~~

Predict qualifying samples; then add AGGREGATION avg and explain why the result is no longer the full-period average.

### Exercise 7 — Simulating Missing Samples

Create sensor D with zone=north logging samples only at minute 0 and minute 3. Compare 1-minute and 2-minute bucket AVG queries, test EMPTY if supported, and explain the difference between **missing**, **zero**, and **bucket average**.

### Exercise 8 — Average of Averages

Create one series with a single sample 20 and one series with three samples 30 in the same bucket. Compute REDUCE avg after AGGREGATION avg (**25**) versus weighted average of all samples (**27.5**). State when each metric should be used.

### Exercise 9 — Compaction and LATEST

Create raw/avg1m, TS.CREATERULE with avg 60000, write samples across multiple buckets, and compare source/destination TS.RANGE. Try LATEST to observe incomplete buckets per your current RedisTimeSeries capability.

### Exercise 10 — Designing a 100,000-Sensor Dashboard

Suppose there are 100,000 sensors, each emitting one sample every 10 seconds, 7-day raw retention, and 1-year aggregate retention. Propose metric/site/zone/device/tenant labels, label indexing, compaction, GROUPBY and reducer choices, missing-data handling, weighted averages, sharding, and a backup plan.

### Self-Assessment Questions

1. How does TS.MRANGE differ from TS.RANGE in selecting series?
2. Does label FILTER apply to each sample or the whole time series?
3. Why must metric, unit, and zone be standardized in labels?
4. What calculation does `AGGREGATION avg 120000` perform?
5. How is a time bucket a half-open interval?
6. At what timestamps does `GROUPBY zone REDUCE avg` aggregate across series?
7. Why is the first bucket AVG for north equal to 20?
8. How does AVG of AVGs differ from the overall sample average when sample counts are unequal?
9. How do you compute a weighted average using SUM/COUNT?
10. Why is summing cumulative counters usually wrong?
11. Does ALIGN change the source data or bucket partitioning?
12. Does `BUCKETTIMESTAMP mid/end` modify original samples?
13. How does FILTER_BY_VALUE differ from label FILTER?
14. How should COUNT be bounded when building an API?
15. Why must missing buckets not automatically be converted to 0?
16. How does LATEST relate to compaction rules?
17. How do RETENTION and EXPIRE differ?
18. What duplicate policy/idempotency considerations apply to duplicate timestamps?
19. Does TS.MRANGE automatically aggregate across the entire Redis Cluster on every topology?
20. How must raw Java commands parse RESP types and handle time units?
21. How do replication/failover affect recoverability of recent samples?
22. Why should calculations on small datasets be verified by hand before going to production?

**Key points:** **TS.MRANGE** uses **FILTER labels** to fetch multiple series, **AGGREGATION** rolls up samples into buckets within each series, and **GROUPBY ... REDUCE** merges results across series sharing the same label value. Results are meaningful only when the system defines consistent units, bucket alignment, missing-data handling, and per-device vs. per-sample averaging policy. For large-scale data and Java production workloads, also add retention, compaction, query caps, tenant enforcement, Redis Cluster observability, and incident recovery.
