# TS.ADD, TS.RANGE, and Range Queries in Redis TimeSeries

> **Chapter:** Specialized Data Types  
> **Scope:** RedisTimeSeries, storing time-stamped measurements with `TS.ADD`, range reads with `TS.RANGE`, data filtering, aggregation, retention, duplicate timestamp policies, multi-series queries, compaction, Redis Cluster, and Java Jedis.  
> **Module context:** `DATABASE_ENGINE_KEY_VALUE_REDIS` — Redis is a key–value system supporting structures such as String, Hash, Set, Sorted Set, and Streams. TimeSeries extends the ability to store time-ordered measurements, especially useful when designing monitoring, IoT, and operational analytics systems.

A server emits its temperature every 10 seconds, a Java service reports processing latency every minute, or a power system logs wattage over time. When you need to ask "how did temperature fluctuate between 08:00 and 09:00?", the requirement is no longer reading a single value by key. The application needs **a sequence of timestamped samples**, time-range selection, and sometimes minute- or hour-level rollups.

RedisTimeSeries provides a dedicated data type for this task. A series stores samples shaped as **`(timestamp, value)`**, where timestamp is **milliseconds since Unix epoch** and value is typically represented as a floating-point number. `TS.ADD` appends samples, `TS.RANGE` queries samples within a range, and other commands read the latest value, filter by labels, aggregate, and store compacted series.

Example:

```text
Key: metrics:server17:cpu

Timestamp (ms)       Value (%)
1000                 20.0
1500                 24.0
2000                 30.0
2500                 32.0
3000                 28.0

TS.RANGE key 1500 2500
→ [(1500,24), (2000,30), (2500,32)]
```

**Key points:** `TS.ADD` is not a general-purpose event log like Streams; `TS.RANGE` is not SQL with every imaginable operator; and TimeSeries retention differs from ordinary TTL on a Redis key. This lesson clarifies those guarantees and limits.

## 1. Learning Objectives

Upon completing this lesson, you can:

- Check whether a Redis endpoint supports `TS.ADD`, `TS.RANGE`, and the required RedisTimeSeries commands.
- Explain the series model, millisecond timestamps, measurement units, labels, and key naming.
- Use `TS.CREATE`/`TS.ADD` to build time-series data.
- Read with `TS.RANGE` using `fromTimestamp`, `toTimestamp`, `-`/`+` symbols, and `COUNT`.
- Use `FILTER_BY_TS` and `FILTER_BY_VALUE` to narrow samples.
- Compute `avg`, `sum`, `min`, `max`, and `count` per bucket, understanding `ALIGN` and empty buckets.
- Choose retention, handle duplicate timestamps, and handle out-of-order samples.
- Distinguish `TS.RANGE`, `TS.REVRANGE`, `TS.GET`, `TS.MRANGE`, and compaction rules.
- Write Java Jedis code to write and read a range, handle errors, and instrument operational metrics.
- Analyze memory cost, Redis Cluster constraints, access permissions, and data-loss risks.

## 2. Is Redis TimeSeries Available on Every Redis?

Do not infer from "Redis connected successfully" that `TS.*` commands are supported. Systems prior to Redis 8 may require the **RedisTimeSeries** component distributed via Redis Stack, a module, or a licensed product. Redis Open Source 8 integrated TimeSeries capabilities, yet managed endpoints, actual binaries, and user ACLs must still be verified.

In an authorized environment:

```redis
PING
INFO server
COMMAND INFO TS.ADD TS.RANGE TS.CREATE TS.MRANGE
```

A `PING` returning `PONG` only confirms connectivity, not that TimeSeries is ready. `COMMAND INFO` helps verify command presence; the application user can still be denied by ACL. On some older Redis versions, `MODULE LIST` helps identify loaded modules; however, **do not use `MODULE LIST` as the sole criterion** to conclude whether integrated Redis 8 features exist.

### 2.1. Smoke Test in a Learning Namespace

If RedisTimeSeries is available and writes are permitted:

```redis
TS.CREATE lab:ts:003:smoke
TS.ADD lab:ts:003:smoke 1000 10
TS.RANGE lab:ts:003:smoke - +
TS.INFO lab:ts:003:smoke
```

Expected results:

- `TS.CREATE` succeeds when the key does not exist yet.
- `TS.ADD` returns timestamp `1000`.
- `TS.RANGE` returns sample `(1000, 10)`.
- `TS.INFO` provides series configuration and metadata.

Do not create a Redis key with the same name as a String/Hash and then call `TS.ADD`, as it will fail with a type error. If a command reports `unknown command` or `NOPERM`, stop the corresponding exercise and verify version, edition, and ACL before changing Java code.

## 3. TimeSeries vs. String, Hash, Sorted Set, and Streams

| Structure | Model | Strengths | Limitations for time-series metrics |
| --- | --- | --- | --- |
| String | One value per key | Fast read of latest value, simple TTL | Does not store range history unless manually designed |
| Hash | Multiple fields → value | Fits multi-metric snapshots | Not a specialized time index |
| Sorted Set | Member + score | Can use timestamp as score, range by score | Must manually handle payload, duplicate timestamps, compression, aggregation |
| Streams | Entry ID + field–value | Event log, consumer groups, ACK, replay | Not optimized by default for numeric time samples and downsampling |
| TimeSeries | Timestamp → numeric value samples | Ranges, sample retention, compaction, labels | Does not replace business transactions or full event logs |

A TimeSeries fits **a consistent quantitative measurement over time**. For temperature, CPU, humidity, requests per minute, or IoT readings, `TS.ADD` and `TS.RANGE` express requirements far more clearly than a custom set of keys.

If you need to distribute order events to multiple workers with retries/ACKs/consumer groups, **Streams** are a better fit. If you must store monetary transactions exact to the smallest unit and maintain multi-table relations, consider a transactional database instead of using TimeSeries floating-point numbers as a ledger.

### 3.1. What Does a Sample Mean?

```text
Series: sensors:room17:temperature_c
  (time_ms=1700000000000, value=25.2)
  (time_ms=1700000060000, value=25.5)
  (time_ms=1700000120000, value=25.1)
```

The application must define:

- Is timestamp the **measurement time at the device** or the **arrival time at the server**?
- Is value in °C, °F, %, milliseconds, or count?
- Can the same timestamp be sent multiple times? On duplicates, which value wins?
- Is a missing measurement treated as 0 or unknown?
- How long must raw samples be kept? Should aggregates be kept longer?
- When a device disconnects and sends old backlog data, what is the acceptance policy?

Policy answers to these questions are just as important as memorizing commands.

## 4. Timestamps: Milliseconds, Time Zones, and Time Sources

`TS.ADD` uses **Unix timestamps in milliseconds**, not seconds and not ISO-8601 strings.

```text
Unix epoch:    1970-01-01T00:00:00Z
Milliseconds:  1700000000000
Seconds:       1700000000
```

If Java receives an `Instant`, convert it as:

```java
import java.time.Instant;

long timestampMs = Instant.parse("2023-11-14T22:13:20Z").toEpochMilli();
```

Do not multiply by 1000 twice, do not pass `System.nanoTime()` because it is not Unix epoch, and do not store a +07:00 offset-adjusted display time into the timestamp field without understanding UTC conversion.

### 4.1. Two Ways to Obtain Timestamps

```redis
TS.ADD lab:ts:003:explicit 1700000000000 25.5
TS.ADD lab:ts:003:server-time * 25.5
```

- Explicit timestamp: follows the time supplied by the producer, suitable for sensor data with event time.
- `*`: Redis assigns the timestamp from the server clock at command execution time, suitable for certain metrics needing ingestion time.

The command's return value is the **timestamp of the added/updated sample** per semantics and policy, not necessarily the client machine's clock. To handle out-of-order events safely, you typically need verified source timestamps/sequences.

### 4.2. Same Timestamp Sent Multiple Times

Logically, a series holds **at most one value per timestamp**. If a producer resends the same timestamp, the outcome depends on the **duplicate policy**, rather than automatically creating two independent samples like a Stream. You can block, keep the first value, overwrite with the last value, or apply an aggregation per policy.

If multiple distinct measurements genuinely occur in the same millisecond, consider:
- Splitting series by sensor or measurement type.
- Choosing timestamp resolution matching the source characteristics.
- Using an event log if **every event—even with identical timestamps—must be preserved**.
- Defining clearly how measurements merge if selecting `SUM`, `MIN`, or `MAX` policies.

## 5. TS.CREATE: Declaring a Series, Retention, and Labels

Basic syntax:

```redis
TS.CREATE key
  [RETENTION retentionPeriod]
  [ENCODING COMPRESSED|UNCOMPRESSED]
  [CHUNK_SIZE size]
  [DUPLICATE_POLICY policy]
  [LABELS label value ...]
```

Written on one line in `redis-cli`:

```redis
TS.CREATE lab:ts:003:room17:temp RETENTION 86400000 DUPLICATE_POLICY BLOCK LABELS site lab room 17 metric temperature unit celsius
```

Where:

- `RETENTION 86400000`: raw data time window of **24 hours in milliseconds**, relative to the series' largest timestamp and TimeSeries retention mechanics.
- `DUPLICATE_POLICY BLOCK`: rejects writes matching an already-present timestamp.
- `LABELS ...`: metadata allowing series selection in multi-series queries.
- `ENCODING COMPRESSED`: data can be compressed per TimeSeries mechanics; this does not mean business payloads are encrypted or secured.

**Do not treat RETENTION as Redis key TTL.** It manages sample history by timestamp inside the series. Key TTL, if set via `EXPIRE`, can delete the entire series along with all its samples and settings.

### 5.1. Why Pre-Create a Series Instead of Letting TS.ADD Auto-Create?

`TS.ADD` can auto-create a series when the key does not exist, but `TS.CREATE` helps guarantee from the start:

- Exact retention window.
- Duplicate timestamp policy.
- Label metadata.
- Chunk size/encoding tailored to the workload.
- Ownership scope and key naming conventions.

For production, establish a provisioning/schema migration step for critical series rather than letting the first client auto-create them with uncontrolled defaults.

### 5.2. TS.ALTER Is Not a Sample-Adding Command

`TS.ALTER` edits an existing series' configuration (e.g., retention, labels, duplicate policy). Meanwhile, `TS.ADD` adds samples. `RETENTION`/`LABELS` options passed to `TS.ADD` **only take effect when creating a new series**; when the series already exists, they do not overwrite previously set configuration. To modify retention or labels of an existing series, use `TS.ALTER` within proper scope.

## 6. TS.ADD: Adding Samples to a Series

Core syntax:

```redis
TS.ADD key timestamp value
  [RETENTION retentionPeriod]
  [ENCODING COMPRESSED|UNCOMPRESSED]
  [CHUNK_SIZE size]
  [DUPLICATE_POLICY policy]
  [ON_DUPLICATE policy]
  [LABELS label value ...]
```

Version-dependent options also include `IGNORE` and others; check the documentation for your actual endpoint. The three required arguments are:

| Argument | Meaning | Example |
| --- | --- | --- |
| `key` | TimeSeries key name | `lab:ts:003:cpu` |
| `timestamp` | Unix milliseconds or `*` | `1000` |
| `value` | Floating-point number representing the sample | `23.5` |

Example with deterministic output on a new key:

```redis
TS.CREATE lab:ts:003:cpu
TS.ADD lab:ts:003:cpu 1000 20
TS.ADD lab:ts:003:cpu 1500 24
TS.ADD lab:ts:003:cpu 2000 30
TS.ADD lab:ts:003:cpu 2500 32
TS.ADD lab:ts:003:cpu 3000 28
TS.ADD lab:ts:003:cpu 3500 26
```

The `TS.ADD` calls return timestamps `1000`, `1500`, `2000`, `2500`, `3000`, and `3500` in order. Sample set:

```text
t(ms)   v
1000    20
1500    24
2000    30
2500    32
3000    28
3500    26
```

Crucially, Redis allows multiple samples at different timestamps, but a series holds only one logical value at **each timestamp**. `TS.ADD` does not count invocations or store all retry attempts like a message queue.

### 6.1. Auto-Creating a Series in One Command

```redis
TS.ADD lab:ts:003:new 1000 25.5 RETENTION 60000 LABELS metric temperature room 18
TS.INFO lab:ts:003:new
```

If `lab:ts:003:new` does not exist yet, Redis creates the series and adds the sample with the given options. If the series **already exists**, creation-only options such as `RETENTION` and `LABELS` do not update the existing settings. Therefore, do not use this pattern as a way to "reset retention on every write."

### 6.2. Writing Late Data and Timestamp Order

TimeSeries allows writing samples with non-monotonically increasing timestamps under certain conditions. For example, if a series holds samples at `1000` and `2000`, a sample at `1500` can be inserted into its proper chronological position as long as it does not violate retention or other rules.

```redis
TS.CREATE lab:ts:003:late
TS.ADD lab:ts:003:late 1000 10
TS.ADD lab:ts:003:late 3000 30
TS.ADD lab:ts:003:late 2000 20
TS.RANGE lab:ts:003:late - +
```

`TS.RANGE` displays in timestamp order `1000, 2000, 3000`, **not** the order commands arrived at Redis. If the business needs to know which sample **arrived at Redis first**, TimeSeries alone does not retain a full ingest-order event log.

## 7. TS.RANGE: Querying a Time Range

Core syntax:

```redis
TS.RANGE key fromTimestamp toTimestamp
  [LATEST]
  [FILTER_BY_TS timestamp ...]
  [FILTER_BY_VALUE min max]
  [COUNT count]
  [[ALIGN align] AGGREGATION aggregator bucketDuration [BUCKETTIMESTAMP mode] [EMPTY]]
```

Where:

- `fromTimestamp` and `toTimestamp` are Unix milliseconds.
- `-` denotes the earliest timestamp in the series; `+` denotes the latest.
- The query range is **inclusive on both ends**: `[fromTimestamp, toTimestamp]`.
- Results default to **ascending timestamp order**.
- You do not need to pass a timestamp that has an exact sample on the boundary; Redis returns all samples falling inside the range.

Example on key `lab:ts:003:cpu` from Section 6:

```redis
TS.RANGE lab:ts:003:cpu 1500 3000
```

Expected:

```text
[(1500,24), (2000,30), (2500,32), (3000,28)]
```

Read everything:

```redis
TS.RANGE lab:ts:003:cpu - +
```

Expected: six samples from timestamp 1000 to 3500 in ascending order. Samples outside the range are not returned.

### 7.1. `-` and `+` Are Not Real-Time Minus/Plus Signs

In `TS.RANGE` syntax, `-` and `+` are special tokens for the series' start/end bounds. Do not pass `"+"` as a timestamp string for arithmetic in Java.

### 7.2. Empty Data Is Not the Same as a Wrong Key Type

If the series exists yet the queried range has no samples, the result may be an empty list. Calling `TS.RANGE` on a non-existent key, or on an ordinary String/Hash key, can return an **error**. Clients must distinguish:

1. Valid query with no samples in range.
2. TimeSeries key does not exist.
3. Wrong key type or missing command/ACL.
4. Timeout, connection drop, or server error.

Do not substitute `0` into charts merely because Redis returned no samples. **No sample** usually means "unknown/missing data," which differs from "measured value equals 0."

### 7.3. When Reading the Latest Value

`TS.GET key` reads the sample with the largest stored timestamp in the series, whereas `TS.RANGE key - +` can return the entire history. Do not use a full-range query for an endpoint that only needs the latest temperature:

```redis
TS.GET lab:ts:003:cpu
```

If the application needs *the latest sample measured within the last 30 seconds*, check the returned timestamp against a trusted clock; "latest in Redis" does not automatically mean "fresh according to SLO."

## 8. TS.REVRANGE and COUNT: Picking Recent Samples

`TS.REVRANGE` queries in **descending** timestamp order:

```redis
TS.REVRANGE lab:ts:003:cpu - + COUNT 2
```

Expected:

```text
[(3500,26), (3000,28)]
```

Whereas:

```redis
TS.RANGE lab:ts:003:cpu - + COUNT 2
```

Expected:

```text
[(1000,20), (1500,24)]
```

`COUNT 2` limits **the number of reported samples** in non-aggregated queries. Thus, `RANGE`/`REVRANGE` ordering determines whether earliest or latest samples are prioritized.

**Do not mistake `COUNT` for an absolute cost cap on every query.** With aggregation, `COUNT` caps **the number of returned buckets**; the server still reads the data necessary to compute buckets across the range. When deep pagination or millions of samples are needed, design time cursors, window caps, and API row limits instead of unbounded `TS.RANGE - +`.

### 8.1. Timestamp-Based Pagination

One pattern for iterating through history:

1. Call `TS.RANGE key start end COUNT batchSize`.
2. Read the timestamp of the last sample returned.
3. In the next iteration, use `start = lastTimestamp + 1` so the last returned sample is not repeated.
4. Stop when the range ends or no samples remain.

This approach makes sense when timestamps are integer milliseconds and each timestamp has at most one sample. **This is not a snapshot**: if a writer inserts an older sample after you have passed that timestamp, pagination may skip it. For systems needing stable snapshots, design checkpoint/reconciliation strategies or store data in an appropriately transactional system.

## 9. FILTER_BY_TS and FILTER_BY_VALUE

These two options narrow results **within the selected time range**.

### 9.1. Fetching Only Specific Timestamps

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 FILTER_BY_TS 1500 2500 3500
```

Expected:

```text
[(1500,24), (2500,32), (3500,26)]
```

`FILTER_BY_TS` filters by **exact timestamps**, not "every 500 ms step." Each timestamp must have a sample and lie within `[fromTimestamp, toTimestamp]`.

Do not pass unbounded lists of timestamps; if you simply want regular 1-minute intervals, bucket aggregation is usually more appropriate.

### 9.2. Fetching Samples Within a Value Range

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 FILTER_BY_VALUE 25 32
```

Expected:

```text
[(2000,30), (2500,32), (3000,28), (3500,26)]
```

This filter retains samples whose values fall within the requested bounds. It does not build a general-purpose floating-point search index over the entire series; Redis still scans the time range and filters matching samples.

### 9.3. Filtering Occurs Before Aggregation

When combining `FILTER_BY_VALUE` or `FILTER_BY_TS` with `AGGREGATION`, Redis documentation specifies **filtering samples first, then aggregating**. Thus:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 FILTER_BY_VALUE 25 32 AGGREGATION avg 1000
```

does not mean "average every sample per bucket and then keep buckets whose average is 25..32." It means "discard samples outside 25..32 first, then average the remaining samples in each bucket." The two interpretations can yield completely different results.

## 10. Aggregation: Turning Many Samples into Bucket Points

A dashboard chart often needs one value per minute rather than 600 raw samples per second. `TS.RANGE` supports direct aggregation:

```redis
TS.RANGE key from to AGGREGATION avg bucketDuration
```

`bucketDuration` is in **milliseconds**:

| Bucket duration | Meaning |
| --- | --- |
| `1000` | 1 second |
| `60000` | 1 minute |
| `300000` | 5 minutes |
| `3600000` | 1 hour |
| `86400000` | 24 hours |

Common aggregators:

| Aggregator | Purpose | Business example |
| --- | --- | --- |
| `avg` | Average of samples in the bucket | Average temperature |
| `sum` | Sum of samples in the bucket | Total requests per sampling interval (if input data is additively meaningful) |
| `min` | Minimum value | Lowest voltage |
| `max` | Maximum value | Peak CPU |
| `count` | Number of valid samples | Collection completeness |
| `first` | Sample with smallest timestamp | Start-of-period value |
| `last` | Sample with largest timestamp | End-of-period value |
| `range` | `max - min` | Fluctuation amplitude |
| `std.p`, `std.s` | Standard deviation (population/sample) | Dispersion |
| `twa` | Time-weighted average | Irregularly sampled metrics, if version supports |

Newer Redis versions may add aggregators and NaN handling; check documentation for the running endpoint.

### 10.1. One-Second Aggregation Example

Given samples:

```text
1000 → 20
1500 → 24
2000 → 30
2500 → 32
3000 → 28
3500 → 26
```

Call:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 AGGREGATION avg 1000
```

Expected:

```text
(1000, 22)   // (20+24)/2
(2000, 31)   // (30+32)/2
(3000, 27)   // (28+26)/2
```

Buckets align to Unix epoch `0` by default, so the three buckets correspond to `[1000,2000)`, `[2000,3000)`, and `[3000,4000)`. **Buckets are half-open intervals**, whereas `TS.RANGE 1000 3500` selects samples inclusively on both ends; selected samples are then placed into the appropriate buckets.

### 10.2. COUNT with Aggregation

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 AGGREGATION max 1000 COUNT 2
```

Expected first two reported buckets:

```text
[(1000,24), (2000,32)]
```

`COUNT 2` with aggregation means **two buckets**, not two raw samples. If an endpoint renders a 24-hour chart with 1-minute buckets, cap expected bucket counts and return UI-appropriate formats.

### 10.3. Choosing Aggregations Based on Data Units

Some aggregations are **semantically wrong** even when Redis returns valid numbers:

- `sum` of **CPU utilization %** over one minute is not "% CPU of that minute."
- `avg` of a monotonically increasing total counter is not requests/second rate.
- `sum` of instantaneous power readings is not directly energy consumed if sampling intervals are irregular.
- `avg` of irregularly logged temperatures differs from `twa` in cases needing time weighting.

Define metric semantics (gauge, counter, event count, rate), unit, and sampling interval before choosing an aggregator.

## 11. ALIGN and Representative Bucket Timestamps

By default, buckets originate at timestamp `0`. Yet a dashboard may want buckets aligned to shift starts, measurement cycles, or API anchors. The `ALIGN` option shifts the bucket alignment anchor:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 ALIGN 1000 AGGREGATION avg 2000
```

With the 6 initial samples, 2000 ms buckets start at `1000` and `3000`:

```text
[1000,3000): 20,24,30,32 → avg = 26.5 → bucket timestamp = 1000
[3000,5000): 28,26       → avg = 27   → bucket timestamp = 3000
```

**Without** ALIGN in this example:

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 AGGREGATION avg 2000
```

The default bucket `[0,2000)` averages 22, while `[2000,4000)` averages 29. Both calculations are correct under **two different bucket partitions**.

### 11.1. ALIGN start and end

You can use `ALIGN start` or `ALIGN -` with a **concrete** `fromTimestamp`, and `ALIGN end` or `ALIGN +` with a concrete `toTimestamp`. Open bounds `-`/`+` cannot serve as alignment anchors without an actual timestamp.

```redis
TS.RANGE lab:ts:003:cpu 1000 3500 ALIGN start AGGREGATION avg 2000
```

To display days accurately in Vietnam time, do not merely add or subtract hour strings. Bucket rules for Unix milliseconds and time zones must be defined at the application layer; for time zones with daylight saving time, a "local day" is not always exactly 24 absolute hours.

### 11.2. BUCKETTIMESTAMP and EMPTY

Some RedisTimeSeries versions support `BUCKETTIMESTAMP` to pick the representative timestamp of a bucket and `EMPTY` to emit buckets with no samples. Exact values/options must be checked against your server version.

`EMPTY` is useful when the UI wants to know **intervals with no data**, though you should not default to filling `0` to represent "no sample." If gaps must be interpolated, define clear business rules at the query/display layer or data pipeline.

## 12. Duplicate Timestamp Policies: BLOCK, FIRST, LAST, MIN, MAX, SUM

Measurements may be resent when a client times out. If a timestamp matches an existing sample, Redis applies the series' `DUPLICATE_POLICY` or the `ON_DUPLICATE` option for that **specific `TS.ADD` call**.

| Policy | Behavior when timestamp exists | When suitable |
| --- | --- | --- |
| `BLOCK` | Reject duplicate write; return error | Measurements with unique timestamps; detect faulty writers |
| `FIRST` | Keep initial value, discard later write | Only the first reported value is accepted |
| `LAST` | Use most recently sent value for the timestamp | Sensors sending corrections |
| `MIN` | Keep smaller value | Minimum measurement at a timestamp |
| `MAX` | Keep larger value | Maximum measurement at a timestamp |
| `SUM` | Add new value to existing value | Sources with intentional additive contributions at the same timestamp |

### 12.1. Experiment on a Separate Series

```redis
TS.CREATE lab:ts:003:duplicate DUPLICATE_POLICY BLOCK
TS.ADD lab:ts:003:duplicate 1000 21
TS.ADD lab:ts:003:duplicate 1000 22
TS.RANGE lab:ts:003:duplicate - +
```

The second write at the same timestamp is expected to error due to `BLOCK`; sample `1000` remains `21`.

Use a single-call override:

```redis
TS.ADD lab:ts:003:duplicate 1000 22 ON_DUPLICATE LAST
TS.RANGE lab:ts:003:duplicate - +
```

The sample value becomes `22`. `ON_DUPLICATE LAST` does not permanently change the series' `DUPLICATE_POLICY`.

### 12.2. SUM Can Double-Count on Retry

Suppose a producer sends an event count of `5` at timestamp 1000, receives no response due to a timeout, and resends that exact point:

```text
TS.ADD count 1000 5 → Redis already received
TS.ADD count 1000 5 → client retry
```

With `SUM`, the value at timestamp 1000 becomes `10`. This is **not idempotent**, even though each individual command executes atomically in Redis.

Choose `SUM` only when independent additive contributions genuinely share a timestamp and producers enforce idempotency/sequence tracking if a contribution might be resent. For billing/ledgers, use a transactional database keyed by business event ID; do not rely solely on timestamp as a deduplication key.

### 12.3. Duplicate Timestamps Are Not Duplicate Business Events

Two different devices sending the same timestamp are **two separate sources**, so they belong in different series or dimensions. One device resending the same `event_id` while accidentally changing the timestamp to retry time creates **two samples with different timestamps**. TimeSeries does not provide an event-ID uniqueness constraint like a database unique constraint.

## 13. RETENTION: Sample Age by Largest Timestamp, Not EXPIRE

Retention is very easy to misunderstand.

Suppose:

```redis
TS.CREATE lab:ts:003:retained RETENTION 3000
TS.ADD lab:ts:003:retained 1000 10
TS.ADD lab:ts:003:retained 2000 20
TS.ADD lab:ts:003:retained 4000 40
TS.ADD lab:ts:003:retained 6000 60
TS.INFO lab:ts:003:retained
```

`RETENTION 3000` corresponds to a **3000 ms window measured from the highest timestamp** in the series. As new timestamps increase, samples too old relative to the highest watermark can be dropped by RedisTimeSeries chunk/retention management.

If the wall-clock time is years after demo sample timestamps, that **does not cause all samples to vanish upon a read query**. Retention is primarily driven by sample writes/updates on the series; chunk-based cleanup may affect exactly when old samples are freed from memory.

### 13.1. Do Not Use RETENTION as a 3-Second Arrival TTL

| Property | `RETENTION 3000` on series | `EXPIRE key 3` |
| --- | --- | --- |
| Time base | Largest sample timestamp | Redis clock when TTL is set |
| Unit | **Milliseconds** | **Seconds** |
| Deletion scope | Old samples in a series; series key stays | Entire Redis key (and all samples/metadata) |
| Trigger timing | Driven by retention rules and writes | When key expires via key expiration |
| Purpose | Cap sample history | Key lifecycle |

You cannot use `TS.RANGE` to auto-renew retention or key TTL. If a long-running series must retain 30 days of raw data, design a 30-day retention in **milliseconds**, paired with compaction to keep 1-hour rollups for 1 year if needed.

### 13.2. Inserting Data Older Than Retention

When adding a sample whose timestamp falls outside retention relative to the current largest timestamp, `TS.ADD` may return an error instead of accepting it. Therefore, an IoT device returning online after a long outage with an old backlog will not necessarily be accepted into a short-retention series.

Handle this by policy:
- Accept old data within an allowed window.
- Route older backlog data into another historical store (if required by the business).
- Do not replace timestamps with "ingestion time" merely to bypass retention if preserving event time matters.
- Record metrics for rejected samples, timestamp skew, and source lag.

### 13.3. RETENTION 0 and Memory Growth

In standard configurations, retention `0` means **do not automatically trim samples by age**. A series receiving 1 sample/second can accumulate tens of millions of samples over time. Without retention, budget RAM, persistence, replicas, and archival plans.

Do not rely on Redis eviction policies as a safe substitute for retention if data cannot be lost arbitrarily.

## 14. Querying Multiple Series by Labels: TS.MRANGE

`TS.RANGE` queries **one series key**. If the application needs series across a group, such as temperatures of all rooms at a site, use `TS.MRANGE` and label metadata.

### 14.1. Creating Two Labeled Series

```redis
TS.CREATE lab:ts:003:siteA:room1 RETENTION 0 LABELS site labA room 1 metric temperature unit celsius
TS.CREATE lab:ts:003:siteA:room2 RETENTION 0 LABELS site labA room 2 metric temperature unit celsius

TS.ADD lab:ts:003:siteA:room1 1000 20
TS.ADD lab:ts:003:siteA:room1 2000 22
TS.ADD lab:ts:003:siteA:room2 1000 24
TS.ADD lab:ts:003:siteA:room2 2000 26
```

A query:

```redis
TS.MRANGE 1000 2000 WITHLABELS FILTER site=labA metric=temperature
```

Logically returns two series and their corresponding samples; RESP2/RESP3 wire structures may differ. `FILTER` uses **series labels**, does not filter per sample, and does not automatically contain every application metadata field.

### 14.2. TS.QUERYINDEX and Label Grouping

```redis
TS.QUERYINDEX site=labA metric=temperature
```

This returns TimeSeries keys matching the labels. Never use `KEYS *` to discover series in production when label indexing is available.

To aggregate multiple series by room/metric type, `TS.MRANGE` supports `GROUPBY label REDUCE reducer` in compatible versions:

```redis
TS.MRANGE 1000 2000 WITHLABELS FILTER site=labA metric=temperature GROUPBY site REDUCE avg
```

On group `site=labA`, the per-timestamp reducer outputs the average across rooms, e.g., `22` at `1000` and `24` at `2000`. When timestamps do not align, understand how Redis handles missing samples/buckets; do not assume all series share the same sampling interval.

### 14.3. When to Use AGGREGATION vs. GROUPBY?

The two operations address orthogonal dimensions:

- `AGGREGATION avg 60000`: **collapses along time** within each series into 1-minute buckets.
- `GROUPBY site REDUCE avg`: **collapses across series** sharing label `site`.
- Combining them (on supported versions): aggregates over time per series, then reduces across series within each group.

Asking "each room's average temperature per minute" differs from "the average across all rooms per minute." Define dimensions, sampling, and missing-data rules clearly before applying reducers.

### 14.4. Limiting Fan-Out

A `TS.MRANGE - + FILTER metric=temperature` across tens of thousands of series can return massive payloads. Labels aid discovery but **do not guarantee low cost** when filters are broad. Bound site/tenant, time window, `COUNT`/aggregation, and max matched series; measure under production-like workloads.

## 15. Compaction: Storing Aggregated Buckets in a Separate Series

If dashboards repeatedly request full-day raw data just to compute `avg 1 minute`, query cost can be high. RedisTimeSeries offers **compaction rules** via `TS.CREATERULE` to populate aggregated series automatically.

```mermaid
flowchart LR
    A[Raw sample producer] --> B[(Raw TimeSeries)]
    B -->|TS.CREATERULE avg 1000 ms| C[(Compacted TimeSeries)]
    B --> D[TS.RANGE raw for investigation]
    C --> E[TS.RANGE for chart rendering]
```

### 15.1. Simple Compaction Example

On a test Redis instance:

```redis
TS.CREATE lab:ts:003:{temp-lab}:raw
TS.CREATE lab:ts:003:{temp-lab}:avg-1s
TS.CREATERULE lab:ts:003:{temp-lab}:raw lab:ts:003:{temp-lab}:avg-1s AGGREGATION avg 1000

TS.ADD lab:ts:003:{temp-lab}:raw 1000 10
TS.ADD lab:ts:003:{temp-lab}:raw 1500 20
TS.ADD lab:ts:003:{temp-lab}:raw 2000 30

TS.RANGE lab:ts:003:{temp-lab}:raw - +
TS.RANGE lab:ts:003:{temp-lab}:avg-1s - +
```

With samples arriving as above, bucket `[1000,2000)` averages 15 and may be finalized once sample `2000` opens the next bucket. The open bucket `[2000,3000)` **does not necessarily appear** in the compaction series yet as a completed bucket.

### 15.2. LATEST and Open Buckets

```redis
TS.RANGE lab:ts:003:{temp-lab}:avg-1s - + LATEST
```

`LATEST` allows reporting the value of the newest compaction bucket **that may still be partial** if it falls inside the query range. It does not act like a new `TS.ADD` and does not guarantee that bucket will stop changing as further raw samples arrive.

On a raw non-compaction series, `LATEST` has no special meaning equivalent to "read latest of every series"; `TS.GET` is clearer when only the newest sample is needed.

### 15.3. Compaction Does Not Automatically Backfill History

`TS.CREATERULE` aggregates only **new samples added after the rule is created**. If you create a rule after already ingesting millions of raw points, do not assume historical data automatically backfills to the destination. You need a dedicated, controlled migration/backfill process if old reports must be complete.

Do not make ad-hoc manual writes to a destination series managed by a compaction rule: subsequent updates may overwrite them or leave raw and aggregate data inconsistent.

### 15.4. Redis Cluster and Two Compaction Keys

`TS.CREATERULE` involves both **sourceKey and destKey**. In Redis Cluster, hash tags are needed so both keys map to the same **hash slot**:

```text
metrics:{room17}:raw
metrics:{room17}:avg-1m
```

If placed in different slots, compaction may fail or silently stop updating aggregates as expected. Do not put every series in the system under one shared hash tag, as that creates a hot node.

## 16. Designing Series Names, Labels, and Cardinality Scale

One convention:

```text
metrics:<tenant>:<service>:<entity>:<metric>:<unit>
```

Example:

```text
metrics:tenant42:api:node17:latency_ms
metrics:tenant42:api:node17:cpu_percent
metrics:tenant42:room:room17:temperature_c
```

Metadata labels:

```text
tenant=tenant42
service=api
node=node17
metric=latency
unit=ms
environment=prod
```

**Series cardinality** grows by the product of dimensions:

```text
1,000 devices × 20 metrics × 4 environments × 5 tags
= can become a very large number of distinct series if each combination creates a key
```

Avoid creating labels with high-cardinality, ever-changing values like `request_id`, `trace_id`, raw URLs, or arbitrary timestamps if doing so generates new series/indexes per request. High-cardinality fields generally suit event logs/tracing better.

### 16.1. Do Not Share One Series Across Different Metrics/Units

A single series must not sometimes store temperature °C, sometimes humidity %, and sometimes voltage V. Although all are floating-point numbers, `avg`/`max` across them is meaningless. Each metric and unit must be clearly defined in keys/labels and schemas.

### 16.2. Labels Are a Data Index, Not Authorization

`TS.MRANGE ... FILTER tenant=tenant42` is a query predicate. It **does not replace** tenant authentication and authorization at the API layer. The service must derive the tenant from a verified session/token rather than concatenating user-supplied parameters directly into `FILTER` to read another tenant's data.

Redis ACLs protect command/key rights of the **Redis client**. If a service account can access multiple series, the application must still enforce end-user authorization.

## 17. Java Jedis: Writing Samples and Reading Ranges

Modern Jedis versions provide RedisTimeSeries APIs such as `tsAdd`, `tsRange`, `tsGet`, and classes `TSElement`, `TSRangeParams`. Signatures and advanced aggregation options can vary across versions. The example below uses only basic APIs documented in Jedis.

```java
import java.util.List;
import java.util.Objects;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.timeseries.TSElement;

public final class TemperatureService {
    private static final String KEY = "metrics:room17:temperature_c";
    private final JedisPool pool;

    public TemperatureService(JedisPool pool) {
        this.pool = Objects.requireNonNull(pool);
    }

    public long record(long timestampMs, double temperatureC) {
        if (timestampMs < 0 || !Double.isFinite(temperatureC)) {
            throw new IllegalArgumentException("Invalid sample");
        }
        try (Jedis jedis = pool.getResource()) {
            // Requires RedisTimeSeries enabled on the server.
            // Key can be pre-created with TS.CREATE for retention and labels.
            return jedis.tsAdd(KEY, timestampMs, temperatureC);
        }
    }

    public List<TSElement> range(long fromMs, long toMs) {
        if (fromMs < 0 || toMs < fromMs) {
            throw new IllegalArgumentException("Invalid time range");
        }
        if (toMs - fromMs > 86_400_000L) {
            throw new IllegalArgumentException("Range is too large");
        }

        try (Jedis jedis = pool.getResource()) {
            return jedis.tsRange(KEY, fromMs, toMs);
        }
    }
}
```

Example using `TSElement` imported from `redis.clients.jedis.timeseries`; common methods:

```java
List<TSElement> samples = service.range(1000L, 3500L);
for (TSElement sample : samples) {
    System.out.printf(
        "timestampMs=%d value=%s%n",
        sample.getTimestamp(),
        sample.getValue()
    );
}
```

**Operational essentials:**

- `JedisPool` follows the application lifecycle; never create a new `JedisPool` per HTTP request.
- Try-with-resources returns connections to the pool when done.
- Validate timestamps, values, time-range caps, and maximum returned sample counts.
- Configure ACL/TLS, connect timeouts, command timeouts, and metrics from environment config.
- Duplicate/retention/WrongType/unknown command errors differ from timeout/network errors. Retries must not blindly mutate data.
- For Redis Cluster, use a cluster-aware client and verify TimeSeries APIs in your exact Jedis version.
- If an endpoint needs aggregation, consider `TSRangeParams` with server-side aggregation/filtering rather than pulling millions of samples into Java just to average them.

### 17.1. Writing with Server-Assigned Time

If the application wants the Redis server's timestamp, it can invoke `TS.ADD key * value` via the corresponding API or command interface. When using typed Jedis APIs, check how the client represents `*` or provides an appropriate overload. Do not substitute `System.currentTimeMillis()` and claim it matches Redis's clock if clock skew between the JVM and Redis matters.

### 17.2. Floating-Point Warning for Monetary Workloads

In TimeSeries, values are interpreted as double-precision floating-point numbers; monetary figures requiring exact minor-unit precision should be kept as integers in the transactional source, pushing only appropriate aggregated metrics to TimeSeries. Never use TimeSeries floats as an exact-precision ledger.

## 18. Performance: Bounding Query Ranges and Write Cost

RedisTimeSeries uses chunks to store/compress samples and support time-based range queries.

Per Redis documentation:

- `TS.ADD` has documented complexity `O(1)` without compaction rules, or `O(M)` where `M` is the number of attached rules.
- `TS.RANGE` has documented complexity `O(n/m + k)`, where `n` is the number of data points, `m` relates to chunk size, and `k` is the number of points in the queried range.

This is the algorithmic model; real-world latency also depends on:
- Number of samples actually returned.
- Range span and number of chunks accessed.
- Compression/encoding and CPU.
- Number of compaction rules.
- Label/filter fan-out of `TS.MRANGE`.
- Network, RESP encoding, Java serialization, and GC.
- Redis persistence, replication, competing CPU load, and memory pressure.

### 18.1. Do Not Return Full Raw Samples for a 1-Day Graph

For instance, a device sending 10 samples per second:

```text
10 samples/second × 86,400 seconds/day = 864,000 samples/day
```

If a dashboard only has 1,000 horizontal pixels, returning nearly a million points wastes resources and may not improve UX. Use aggregation matching display resolution, such as 1–5 minutes or a precomputed compaction tier.

An API guard rule:

```text
maxWindowMs     = 86_400_000
maxReturnedRows = 5_000
minBucketMs     = chosen by window length and SLO
```

These values are only examples. Measure against actual write rates, data sizes, and chart requirements.

### 18.2. Do Not Optimize with COUNT While Forgetting Aggregation

`TS.RANGE key start end COUNT 100` fetches **the first 100 samples in the range**, not 100 evenly representative samples across the whole range. To show trends across the full range, use `AGGREGATION avg/max/min bucketDuration` or defined downsampling.

### 18.3. Compression and Chunk Size

`ENCODING COMPRESSED` usually saves memory at the expense of some CPU depending on workload. `CHUNK_SIZE` affects allocation and efficiency when out-of-order samples or range queries occur. No single chunk size fits every series; benchmark on real data, especially comparing many small series against fewer long series.

## 19. Redis Cluster and Multi-Series Requirements

A TimeSeries is **one Redis key**. In Redis Cluster, each key belongs to one hash slot at a time. Samples within the same series are not automatically distributed across multiple nodes simply because the cluster has multiple nodes.

```text
metrics:tenant42:node17:cpu -> one key / one slot
metrics:tenant42:node18:cpu -> may be in another slot
metrics:tenant43:node19:cpu -> may be in another slot
```

Key points:

- `TS.ADD`/`TS.RANGE` access one key; cluster-aware clients route to the node owning that key.
- `TS.MRANGE`/`TS.QUERYINDEX` use label filtering, whose behavior varies across versions and cluster topologies; check multi-key documentation and actual distributed capabilities.
- `TS.CREATERULE` involves source/destination keys and therefore needs hash tags **in the same slot**; otherwise compaction may fail or silently fail to update as expected.
- A hot series receiving heavy `TS.ADD` traffic on one key can become a hotspot; split by tenant/device/partition when necessary.
- If aggregating across series residing on different nodes, clarify consistency semantics, partial failures, and fan-out cost.

Never place thousands of devices under one `{all}` hash tag for query convenience, as all keys will land in one slot and skew load.

## 20. Correctness with Measurements, Retries, and Retention

### 20.1. Bad Data and NaN

Traditional RedisTimeSeries releases accept finite floating-point numbers and reject Infinity. Redis 8.6+ added handling for **NaN** and version-specific aggregations. Do not assume every server accepts NaN or every aggregator handles it identically.

To reduce surprises, Java applications should validate `Double.isFinite(value)` unless the business has clear conventions for NaN, sensor quality, and matching schema/version support.

### 20.2. Clock Skew and Late Data

If two devices have clocks drifting 5 minutes apart, a chart may display samples out of order even though Redis sorts timestamps "correctly." Use trusted timestamp sources, monitor clock skew, and decide whether to fall back to ingestion time.

### 20.3. Duplicate Policies Do Not Guarantee Exactly-Once

Even though a single `TS.ADD` on one series is atomic, "write measurement to Redis → write to another database → return HTTP response" is not a distributed transaction. On timeout, the client may be unsure whether Redis executed the write. Resending with a new timestamp creates a new sample; `SUM` can double-add on the same timestamp.

Use an external event ID/sequence outside TimeSeries if the domain genuinely requires message-level deduplication. For approximate sensor telemetry, minor discrepancy may be acceptable; for billing metrics or regulatory retention, higher accuracy and auditing are required.

### 20.4. Persistence, Backup, and Failover

RedisTimeSeries lives inside Redis and is subject to AOF/RDB, replication, failover, and `maxmemory` policies. A `TS.ADD` returning a timestamp does not prove the sample has replicated to every replica or fsynced to disk under all configurations. Design according to durability requirements, actual configuration, and replay capability from source.

For data requiring full recovery, use an authoritative event log/data store to rebuild TimeSeries when needed. A compaction series can be reconstructed from raw **only while raw retains enough history**, because rules do not backfill automatically.

## 21. Monitoring and Diagnostics

| Goal | Command / metric | What to observe |
| --- | --- | --- |
| What is the series config? | `TS.INFO key` | Retention, labels, chunk size/type, sample count, rules |
| Latest sample? | `TS.GET key` | Newest timestamp in the series |
| Data in current window? | `TS.RANGE key start end` | Actual samples; never turn missing samples into 0 |
| How many series per label? | `TS.QUERYINDEX ...` | Cardinality per tenant/metric |
| How much RAM used? | `MEMORY USAGE key`, `INFO memory` | Distinguish payload size and overhead |
| Server latency? | `INFO commandstats`, `SLOWLOG GET` | Excludes full client RTT |
| Ingest lag? | App metric: `now - eventTimestamp` | Clock skew, backlog, offline devices |
| Anomalous values? | Metric validation/alerts | NaN, Infinity, spikes |
| Data loss via retention? | Rejected sample/retention metrics | Overly old samples or misconfiguration |
| Label fan-out? | Count matched series and returned samples | Query payload explosion |
| Is compaction updating? | `TS.INFO` source/dest, `TS.RANGE` dest | Unclosed bucket or cross-slot rule |

Example on test Redis:

```redis
TS.INFO lab:ts:003:cpu
TS.GET lab:ts:003:cpu
TS.RANGE lab:ts:003:cpu 1000 3500
INFO memory
INFO commandstats
SLOWLOG GET 10
```

Do not conclude a heavy `TS.RANGE` means Redis is "slow" if the real bottleneck is Java loading millions of samples to render a chart. Measure p50/p95/p99 of Redis commands and end-to-end API latency separately.

### 21.1. Symptoms and Remediation

| Symptom | Cause | Check |
| --- | --- | --- |
| `unknown command TS.ADD` | Server/edition lacks TimeSeries | Server build, module/built-in, ACL |
| `NOPERM` | User not authorized for TimeSeries | Redis ACL/role, service identity |
| `TS.ADD` reports duplicate | Timestamp exists, policy BLOCK | `TS.INFO`, producer data, `ON_DUPLICATE` |
| `TS.ADD` rejects old sample | Outside retention relative to max timestamp | Retention, max timestamp, clock skew |
| `TS.RANGE` empty | No samples in range | ms vs. seconds, namespace, time bounds |
| `TS.RANGE` key error | Missing key or wrong type | `TYPE`, `EXISTS`, provisioning |
| Last bucket missing in compaction | Bucket not closed yet | `LATEST` and bucket bounds |
| Aggregation diverges from dashboard | Different ALIGN, unit, or metric type | Inspect raw samples, bucket start, time zone |
| `TS.MRANGE` missing series | Label mismatch, series uncreated | `TS.INFO`/`TS.QUERYINDEX` |
| `TS.CREATERULE` not updating in Cluster | Source/dest in different hash slots | Hash tags, rules, logs, and version |
| RAM grows indefinitely | RETENTION 0, high cardinality | `TS.INFO`/`INFO memory` and labels |
| Chart has gaps | Device lost samples or data trimmed | Distinguish missing, zero, and retention |

## 22. Hands-On Lab with Expected Outcomes

**Prerequisites:** dedicated test Redis, server with RedisTimeSeries and permissions for `TS.*`. Use only `lab:ts:003:...` keys, never touch production Redis, and never run `FLUSHDB`/`FLUSHALL`. If you ran this exercise earlier, use a fresh environment or clean up the lesson's exact keys after confirming ownership.

### 22.1. Create Raw Series and Read Full Range

```redis
TS.CREATE lab:ts:003:lab-raw DUPLICATE_POLICY BLOCK LABELS purpose lesson metric temperature
TS.ADD lab:ts:003:lab-raw 1000 20
TS.ADD lab:ts:003:lab-raw 1500 24
TS.ADD lab:ts:003:lab-raw 2000 30
TS.ADD lab:ts:003:lab-raw 2500 32
TS.ADD lab:ts:003:lab-raw 3000 28
TS.ADD lab:ts:003:lab-raw 3500 26
TS.RANGE lab:ts:003:lab-raw - +
```

**Expected:** six samples in ascending timestamp order, starting at `(1000,20)` and ending at `(3500,26)`.

### 22.2. Range Is Inclusive on Both Bounds

```redis
TS.RANGE lab:ts:003:lab-raw 1500 3000
TS.RANGE lab:ts:003:lab-raw 1501 2999
```

- First command: `1500,2000,2500,3000`.
- Second command: `2000,2500`.

This confirms `TS.RANGE` uses **closed bounds** on sample timestamps.

### 22.3. COUNT and REVRANGE

```redis
TS.RANGE lab:ts:003:lab-raw - + COUNT 2
TS.REVRANGE lab:ts:003:lab-raw - + COUNT 2
TS.GET lab:ts:003:lab-raw
```

Expected respectively:
- `RANGE`: earliest two samples.
- `REVRANGE`: latest two samples, in descending order.
- `GET`: sample with largest timestamp, `(3500,26)`.

### 22.4. Exact Filtering by Timestamp and Value

```redis
TS.RANGE lab:ts:003:lab-raw 1000 3500 FILTER_BY_TS 1000 2500 3500
TS.RANGE lab:ts:003:lab-raw 1000 3500 FILTER_BY_VALUE 26 30
```

Expected:
- `FILTER_BY_TS`: `(1000,20)`, `(2500,32)`, `(3500,26)`.
- `FILTER_BY_VALUE`: `(2000,30)`, `(3000,28)`, `(3500,26)`.

### 22.5. Aggregation and ALIGN

```redis
TS.RANGE lab:ts:003:lab-raw 1000 3500 AGGREGATION avg 1000
TS.RANGE lab:ts:003:lab-raw 1000 3500 AGGREGATION max 1000
TS.RANGE lab:ts:003:lab-raw 1000 3500 ALIGN 1000 AGGREGATION avg 2000
```

Expected:
- 1-second average: `(1000,22)`, `(2000,31)`, `(3000,27)`.
- 1-second max: `(1000,24)`, `(2000,32)`, `(3000,28)`.
- 2-second average aligned at 1000: `(1000,26.5)`, `(3000,27)`.

### 22.6. Duplicate Policies BLOCK and LAST

```redis
TS.ADD lab:ts:003:lab-raw 1000 99
TS.RANGE lab:ts:003:lab-raw 1000 1000
TS.ADD lab:ts:003:lab-raw 1000 99 ON_DUPLICATE LAST
TS.RANGE lab:ts:003:lab-raw 1000 1000
```

The first command is expected to error due to `BLOCK`; after the `LAST` override, the sample at timestamp 1000 becomes 99. Re-running aggregation afterward will show the corresponding bucket changed value. Never run overrides on real data without understanding overwrite consequences.

### 22.7. Testing Multiple Series and Label Filters

```redis
TS.CREATE lab:ts:003:lab-room1 LABELS site lesson room 1 metric temp
TS.CREATE lab:ts:003:lab-room2 LABELS site lesson room 2 metric temp
TS.ADD lab:ts:003:lab-room1 1000 20
TS.ADD lab:ts:003:lab-room2 1000 24

TS.QUERYINDEX site=lesson metric=temp
TS.MRANGE 1000 1000 WITHLABELS FILTER site=lesson metric=temp
```

Expected: returns both created series and their samples. Do not assume ordering across label-matched series unless guaranteed by API/version.

### 22.8. Testing Compaction with Source and Destination in the Same Slot

```redis
TS.CREATE lab:ts:003:{lab-rule}:raw
TS.CREATE lab:ts:003:{lab-rule}:avg
TS.CREATERULE lab:ts:003:{lab-rule}:raw lab:ts:003:{lab-rule}:avg AGGREGATION avg 1000

TS.ADD lab:ts:003:{lab-rule}:raw 1000 10
TS.ADD lab:ts:003:{lab-rule}:raw 1500 20
TS.ADD lab:ts:003:{lab-rule}:raw 2000 30

TS.RANGE lab:ts:003:{lab-rule}:avg - +
TS.RANGE lab:ts:003:{lab-rule}:avg - + LATEST
```

Observe the closed bucket at `1000` and that bucket `2000` may still be partial. Distinguish outputs with and without `LATEST`. Redis docs note that compaction processes only samples added after rule creation.

### 22.9. Clean Up the Lesson's Exact Keys

```redis
UNLINK lab:ts:003:smoke lab:ts:003:explicit lab:ts:003:server-time
UNLINK lab:ts:003:room17:temp lab:ts:003:cpu lab:ts:003:new
UNLINK lab:ts:003:late lab:ts:003:duplicate lab:ts:003:retained
UNLINK lab:ts:003:siteA:room1 lab:ts:003:siteA:room2
UNLINK lab:ts:003:{temp-lab}:raw lab:ts:003:{temp-lab}:avg-1s
UNLINK lab:ts:003:lab-raw lab:ts:003:lab-room1 lab:ts:003:lab-room2
UNLINK lab:ts:003:{lab-rule}:raw lab:ts:003:{lab-rule}:avg
```

Clean up keys belonging to the lesson's test namespace after confirming ownership. Never use `KEYS *`, wildcard deletions, `FLUSHDB`, or `FLUSHALL` on a shared Redis instance.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Passing Unix seconds to `TS.ADD` instead of milliseconds | Samples placed far off real time | Convert via `Instant.toEpochMilli()`, verify units |
| Mixing server and sensor timestamps without convention | Late data and skewed charts | Define event time vs. ingestion time |
| Using `TS.RANGE - +` for every dashboard request | Loads excessive raw data | Bound ranges, aggregate/downsample |
| Assuming `TS.RANGE 1000 2000` excludes timestamp 2000 | Off-by-one range boundary | Range includes both endpoints |
| Thinking `COUNT 100` samples evenly across the range | Chart omits the tail | Use bucket aggregation |
| Computing `sum` of CPU% | Meaningless business total | Define metric type, unit, and aggregator |
| Forgetting `ALIGN` when comparing shift buckets | Groups misaligned | Define alignment anchor and time zone |
| Using `RETENTION 3600` thinking it means 1 hour | Actually 3.6 seconds | Retention is in milliseconds |
| Thinking retention equals `EXPIRE` | Wrong deletion or retention lifecycle | Separate per-series sample retention from key TTL |
| `TS.ADD` with LABELS on an existing key expecting label updates | Old label index unchanged | Use `TS.ALTER` when needed |
| Using `SUM` on retried identical samples | Double counting | Idempotency and suitable duplicate policy |
| Ignoring out-of-order samples | Latest/event-time assumptions break | Choose timestamp and retention per source |
| Creating a rule after raw history already exists | Compaction misses old data | Backfill separately, create rules on time |
| Compaction source/dest in different slots | Rules fail/miss rollups on Cluster | Hash tag for same slot |
| Treating the latest point as still "fresh" | Device may be offline | Check age against SLO |
| Creating a series per request ID | High cardinality, growing RAM | Design bounded labels/cardinality |
| Returning missing-key errors as value 0 | Masks missing data | Distinguish absent/empty/zero |
| Treating Redis TimeSeries as a transaction ledger | Double counts/retention unsuitable | Authoritative transaction DB, audit, and idempotency |

## 24. Self-Check Questions

**Q1.** A Redis server responds `PONG`. Can you conclude `TS.ADD`/`TS.RANGE` are supported? What must you check?

**Q2.** What could be wrong with `TS.ADD series 1700000000 25` if the producer intended a Unix timestamp in 2023? What is the right conversion in Java?

**Q3.** Given samples `(1000,20)`, `(1500,24)`, `(2000,30)`, `(2500,32)`, `(3000,28)`, `(3500,26)`, how many samples does `TS.RANGE key 1500 3000` return?

**Q4.** How do `TS.RANGE key - + COUNT 2` and `TS.REVRANGE key - + COUNT 2` differ?

**Q5.** Does `FILTER_BY_TS 1500 2500` mean "sample every 1000 ms"? If not, what does it do?

**Q6.** Does `FILTER_BY_VALUE 25 32` combined with `AGGREGATION avg 1000` filter by bucket average after averaging?

**Q7.** With the samples in Q3, what value does `AGGREGATION avg 1000` return for bucket timestamp 2000?

**Q8.** How does `ALIGN 1000 AGGREGATION avg 2000` differ from omitting ALIGN?

**Q9.** Do `RETENTION 60000` and `EXPIRE key 60` have the same meaning?

**Q10.** A sensor is offline for 2 days, while the series has 1-hour retention. Why might a very old timestamp be rejected when sent as backfill?

**Q11.** How do `DUPLICATE_POLICY BLOCK` and `ON_DUPLICATE LAST` differ? Which option affects only a single call?

**Q12.** If `TS.ADD` with `SUM` is retried after a timeout, why might the counter become wrong?

**Q13.** When you need all series with `site=labA`, should you issue `TS.RANGE` per key found via `KEYS *`, or query using labels?

**Q14.** Does `TS.CREATERULE` automatically compute all raw data **before** the rule was created? Is the newest bucket always considered complete?

**Q15.** Why must compaction source and destination belong to the same hash slot on Redis Cluster?

**Q16.** What advantages does TimeSeries have for numeric sensor data over Redis Streams? When are Streams more suitable?

**Q17.** `TS.GET` returns the latest sample, but its timestamp is 2 hours behind current time. Is that enough to display "device online"?

**Q18.** What aggregation dimensions does `TS.MRANGE` GROUPBY/REDUCE combined with AGGREGATION solve?

**Answer hints:** (1) No; check commands, version/module, and ACL on the actual endpoint. (2) Seconds confused for milliseconds; `Instant.toEpochMilli()`. (3) Four samples because both bounds are inclusive. (4) Start vs. end of series in ascending/descending order. (5) No; selects only the exact listed timestamps. (6) No; filters samples before aggregating. (7) `(30+32)/2 = 31`. (8) Shifts bucket origin, changing how samples are grouped. (9) No; retention follows max timestamp while key TTL follows the wall clock. (10) Outside retention window of current max timestamp. (11) Series policy vs. single `TS.ADD` override. (12) Two contributions may be summed; idempotency is required. (13) `TS.MRANGE`/`TS.QUERYINDEX` with labels and bounded scope. (14) No automatic backfill; last bucket may be partial, use `LATEST` as needed. (15) Multi-key rules require same slot. (16) TimeSeries for samples/ranges/aggregations; Streams for events, consumer groups, ACK/replay. (17) No; must check freshness/health. (18) Over time within each series and across series by label.

## References

- [Redis Time series — data structure overview and sample model](https://redis.io/docs/latest/develop/data-types/timeseries/)
- [Redis TS.ADD — timestamp, retention, duplicate policy, and errors](https://redis.io/docs/latest/commands/ts.add/)
- [Redis TS.CREATE — retention, compression, chunk size, and labels](https://redis.io/docs/latest/commands/ts.create/)
- [Redis TS.ALTER — modifying series configuration](https://redis.io/docs/latest/commands/ts.alter/)
- [Redis TS.RANGE — range queries, FILTER, COUNT, AGGREGATION, ALIGN, LATEST](https://redis.io/docs/latest/commands/ts.range/)
- [Redis TS.REVRANGE — reverse range queries](https://redis.io/docs/latest/commands/ts.revrange/)
- [Redis TS.GET — getting the latest sample](https://redis.io/docs/latest/commands/ts.get/)
- [Redis TS.INFO — series configuration and state](https://redis.io/docs/latest/commands/ts.info/)
- [Redis TS.MRANGE — querying multiple series by labels](https://redis.io/docs/latest/commands/ts.mrange/)
- [Redis TS.QUERYINDEX — finding series by labels](https://redis.io/docs/latest/commands/ts.queryindex/)
- [Redis TS.CREATERULE — compaction rules](https://redis.io/docs/latest/commands/ts.createrule/)
- [Redis TimeSeries configuration — retention and duplicate defaults](https://redis.io/docs/latest/develop/data-types/timeseries/configuration/)
- [Redis TimeSeries development — compaction, retention, and late data](https://redis.io/docs/latest/develop/data-types/timeseries/development/)
- [Redis Jedis API — RedisTimeSeriesCommands, tsAdd, and tsRange](https://javadoc.io/static/redis.clients/jedis/8.0.1/redis/clients/jedis/timeseries/RedisTimeSeriesCommands.html)
- [Redis Cluster specification — hash slots and multi-key operations](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis persistence — RDB/AOF and durability](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)

**Takeaway:** `TS.ADD` adds a numeric sample to a TimeSeries at a **millisecond** timestamp, while `TS.RANGE` retrieves samples in a **closed-interval** timestamp range with optional filtering/bucket aggregation. To use them correctly, define **timestamp semantics, measurement units, duplicate policies, retention, query limits, labels, and compaction**, while protecting correctness across producer retries, late-arriving data, cluster/failover, and the distinction between time-series measurements and event logs or transaction ledgers.
