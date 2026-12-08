# Time Series: Samples, Labels, and Retention Policies in Redis

A Java service may emit thousands of measurements over time: API latency, error rate, CPU, active learners, processed transactions, or server-room temperature. If every measurement were a separate Redis key, the application would have to manage key names, sort timestamps, execute range queries, and purge old data itself. **Redis TimeSeries** provides a specialized model to store **timestamp–value** pairs, attach **labels** to each series, and apply **retention** to limit history.

This lesson belongs to the **Specialized Data Types** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module. Unlike String counters, Hashes, Sets, Sorted Sets, or Streams, a time series is optimized for questions such as: "how did this metric change over a time interval?", "what are the metrics of servers belonging to the same service?", and "how long should detailed samples be kept?". The goal is to know how to create series, write and read samples, query by labels, handle duplicate timestamps, distinguish sample retention from key-level TTL, aggregate over time windows, and operate safely via Redis CLI or a Java client.

**Three core concepts:** a *sample* is a measurement at a point in time; a *label* describes a series for filtering/grouping; *retention* is a policy for retaining sample history by **timestamp**, not a promise to delete the key after N seconds from creation.

## 1. Checking Redis TimeSeries Capability

Commands like `TS.CREATE`, `TS.ADD`, `TS.RANGE`, and `TS.MRANGE` do not exist in every older core Redis installation. These commands belong to **Redis TimeSeries**, provided via Redis Stack/modules or Redis distributions that support TimeSeries. Successfully connecting to Redis with `PING` **does not prove** the server supports TimeSeries.

Verify on the **exact server** the application will use:

```redis
PING
INFO server
COMMAND INFO TS.CREATE
COMMAND INFO TS.ADD
COMMAND INFO TS.RANGE
COMMAND INFO TS.MRANGE
```

| Item to check | Why it matters |
| --- | --- |
| `redis_version` in `INFO server` | This is the **server** version, not the `redis-cli` tool version |
| `COMMAND INFO TS.ADD` | Confirms the server recognizes TimeSeries commands |
| Actual module/edition and configuration | Some environments support TimeSeries via module; others have it built in |
| Redis ACL | Permissions to write samples/read labels may be restricted |
| Java client | Your Jedis/Lettuce/Spring Data Redis version may not expose full `TS.*` APIs |

If the server returns `ERR unknown command 'TS.CREATE'`, you cannot fix it merely by adding a Java library; you need a **Redis server that supports TimeSeries** or an alternative storage solution. If commands are denied by ACL, coordinate with administrators to grant least-privilege permissions rather than arbitrarily opening permissions on production Redis.

The lab sections at the end of this lesson use **Redis Stack Server in Docker**, without publishing ports to the host. Command syntax and newer options can vary by version; before real-world deployment, check the command documentation for the server version you are running.

## 2. Model of a Time Series and a Sample

For example, `lab:ts:cpu:node-a` stores CPU utilization for a node:

```text
Redis key: lab:ts:cpu:node-a

Timestamp (ms)    Value (% CPU)
1000              40
2000              50
3000              60

Labels for the entire series:
  tenant=acme
  metric=cpu
  service=learning
  node=a
```

A sample generally takes the form:

\[
(\text{timestamp},\ \text{value})
\]

In Redis TimeSeries:

- **Timestamp** is Unix time in **milliseconds** since 1970-01-01 00:00:00 UTC. Use `*` in `TS.ADD` to have Redis use the **server's** current time.
- **Value** is a numeric value, typically handled as a **double**. The lesson uses integers for easy manual verification, but the storage type is not Java `int`.
- **One series is one Redis key**. Samples are data stored inside that key.
- **Labels belong to the series**, not to each sample. If a node changes roles, decide whether to create a new series or update metadata rather than assuming an individual sample has a different label.
- Samples are queried by timestamp; adding a late-arriving sample does not mean it sits at the end according to when the application sent it.

Timestamps `1000`, `2000`, and `3000` in the examples are **simulated numbers for practice**, not representing the current wall-clock time. They are still useful because TimeSeries retention relies on the **largest timestamp among samples in the series**, not directly on the wall clock when running the lab.

### How Does TimeSeries Differ from Familiar Redis Types?

| Structure | Data unit | Suitable query pattern |
| --- | --- | --- |
| String + `INCR` | A single current counter | Increasing total requests, no per-timestamp history needed |
| Hash | Multiple fields of an object | Current state of a server |
| Sorted Set | Unique member and score | Leaderboards, event sets by score/ID |
| Stream | Entries with ID and data fields | Event log, fan-out, and consumer groups |
| **TimeSeries** | Many `(timestamp, value)` samples in a series | Time ranges, windowed averages, sample retention, label queries |

A TimeSeries does not replace Streams when multi-field event payloads or consumer-group workflows are required. Conversely, Streams do not natively provide commands to compute 60-second averages like TimeSeries.

## 3. TS.CREATE: Creating a Series with Retention, Encoding, and Labels

Common syntax:

```text
TS.CREATE key
  [RETENTION retention_milliseconds]
  [ENCODING COMPRESSED | UNCOMPRESSED]
  [CHUNK_SIZE bytes]
  [DUPLICATE_POLICY BLOCK | FIRST | LAST | MIN | MAX | SUM]
  [LABELS label value [label value ...]]
```

The lines above are an **explanatory template**; when typing in interactive `redis-cli`, put the entire command on one line.

Create three sample series:

```redis
TS.CREATE lab:ts:cpu:node-a RETENTION 600000 ENCODING COMPRESSED LABELS tenant acme metric cpu service learning node a
TS.CREATE lab:ts:cpu:node-b RETENTION 600000 ENCODING COMPRESSED LABELS tenant acme metric cpu service learning node b
TS.CREATE lab:ts:cpu:node-c RETENTION 600000 ENCODING COMPRESSED LABELS tenant beta metric cpu service billing node c
```

`TS.CREATE` returns `OK` on success. `RETENTION 600000` specifies **600,000 milliseconds = 10 minutes** of sample history per TimeSeries rules; `COMPRESSED` stores compressed chunks; `LABELS` defines key–value pairs for multi-series queries.

| Attribute | Purpose | Notes |
| --- | --- | --- |
| `RETENTION 600000` | Retains a ~10-minute history window | Not `EXPIRE key 600` |
| `RETENTION 0` | Does not expire samples by retention | Data can grow unbounded without another policy |
| `ENCODING COMPRESSED` | Uses chunk sample compression | Usually a sensible starting choice |
| `ENCODING UNCOMPRESSED` | Uses uncompressed chunks | Benchmark if there is a specific reason |
| `CHUNK_SIZE` | Initial allocation size for chunks | Do not arbitrarily set very large for millions of sparse series |
| `DUPLICATE_POLICY` | How duplicate timestamps are handled | Affects retries and repeated submissions |
| `LABELS` | Metadata index for series | Categorizes tenant, metric, node, service; does not store samples |

**Creating a duplicate key:** if the key already exists, `TS.CREATE` returns an error; do not blindly delete the key to "fix" it before verifying whether it holds real data. Inspect with `EXISTS` and `TS.INFO` before planning a migration.

**TS.ADD can auto-create a series** if the key does not exist yet, but configuration options passed in that call only take effect upon series creation. In serious systems, pre-initialize schemas/labels/retention to prevent an arbitrary request from accidentally creating a series missing metadata.

## 4. TS.ADD, TS.MADD: Writing One or Multiple Samples

### 4.1. Writing Samples with Explicit Timestamps

```redis
TS.ADD lab:ts:cpu:node-a 1000 40
TS.ADD lab:ts:cpu:node-a 2000 50
TS.ADD lab:ts:cpu:node-a 3000 60

TS.ADD lab:ts:cpu:node-b 1000 20
TS.ADD lab:ts:cpu:node-b 2000 30
TS.ADD lab:ts:cpu:node-b 3000 40

TS.ADD lab:ts:cpu:node-c 1000 90
TS.ADD lab:ts:cpu:node-c 2000 95
```

Each `TS.ADD` returns the timestamp of the written sample. All three keys are configured with `RETENTION 600000`, so the simulated 1000–3000 ms range is **not trimmed** by retention.

### 4.2. Writing Using Redis Server Clock

```redis
TS.CREATE lab:ts:requests:live RETENTION 3600000 LABELS tenant acme metric requests service learning
TS.ADD lab:ts:requests:live * 12
TS.GET lab:ts:requests:live
```

`*` instructs the server to fill in the **write-time** timestamp in milliseconds. This is simple for measurements taken at ingestion time; however, if a sensor collects data at 10:00 and sends it at 10:05, using `*` records **Redis arrival time**, not **measurement time at the source**.

For telemetry, clearly define whether timestamp means *event time*, *measurement time*, or *ingestion time*. Do not mix all three in the same series without documentation.

### 4.3. TS.MADD: Writing Multiple Samples in One Call

```redis
TS.CREATE lab:ts:errors:node-a LABELS tenant acme metric errors node a
TS.CREATE lab:ts:errors:node-b LABELS tenant acme metric errors node b
TS.MADD lab:ts:errors:node-a 1000 1 lab:ts:errors:node-b 1000 2 lab:ts:errors:node-a 2000 3
```

`TS.MADD` accepts a list of **key timestamp value** triples and returns the corresponding timestamps. It reduces round trips compared to sending sequential `TS.ADD` commands. However:

- Keys must already be initialized as required by the command/version; do not use `TS.MADD` in place of metadata migration.
- Samples may be rejected by retention or duplicate policies.
- In Redis Cluster, multi-key operations have partitioning constraints; do not assume a single `TS.MADD` can write to arbitrary series across different hash slots.
- Ensure already-sent samples are not duplicated on timeout retries by establishing idempotency via timestamp and duplicate policy.

## 5. TS.GET, TS.RANGE, TS.REVRANGE: Reading Samples Over Time

### TS.GET Retrieves the Sample with the Largest Timestamp

```redis
TS.GET lab:ts:cpu:node-a
TS.GET lab:ts:cpu:node-b
```

With the data in Section 4, `TS.GET ... node-a` returns **(3000, 60)**, and node-b returns **(3000, 40)**. This is the sample with the **largest available timestamp**, not necessarily the packet most recently received by the application if data arrives out of order.

### TS.RANGE Queries a Time Range

```redis
TS.RANGE lab:ts:cpu:node-a 1000 3000
TS.RANGE lab:ts:cpu:node-a 1500 2500
TS.RANGE lab:ts:cpu:node-a - +
TS.REVRANGE lab:ts:cpu:node-a 1000 3000
```

| Command | Returned samples |
| --- | --- |
| `TS.RANGE ... 1000 3000` | (1000,40), (2000,50), (3000,60) |
| `TS.RANGE ... 1500 2500` | (2000,50) |
| `TS.RANGE ... - +` | All remaining samples, ascending by timestamp |
| `TS.REVRANGE ... 1000 3000` | (3000,60), (2000,50), (1000,40) |

`TS.RANGE` uses **millisecond timestamps**, not Sorted Set ranks. Symbols `-` and `+` represent unbounded time bounds. Both endpoints are inclusive in standard bound forms. `TS.REVRANGE` reverses the **result order**, while its arguments still represent **fromTimestamp** followed by **toTimestamp**.

### Limiting Returned Data

```redis
TS.RANGE lab:ts:cpu:node-a - + COUNT 2
TS.REVRANGE lab:ts:cpu:node-a - + COUNT 2
```

`COUNT 2` limits the number of samples in the response; the first command returns the two oldest samples in range, and the second returns the two newest samples. On large series, avoid pulling full history into Java just to render a 100-point chart.

If a key does not exist or is not a time series, the response may be an error or empty depending on the command and state; check `EXISTS`, `TYPE`, `TS.INFO` and handle errors properly, **never silently mapping every error to a measurement value of 0**.

## 6. RETENTION Policy: Retaining Samples, Not Key TTL

This is the most important part of the lesson.

**`RETENTION n` sets a history window of n milliseconds relative to the largest timestamp written to that series.** When a new sample advances the largest timestamp, TimeSeries may discard samples that are too old relative to the new watermark. It does **not** mean "each sample expires exactly n wall-clock milliseconds after arrival" and does **not** mean Redis deletes the whole key after n milliseconds.

### 6.1. Experiment You Can Predict by Hand

```redis
DEL lab:ts:retention:short
TS.CREATE lab:ts:retention:short RETENTION 2000 LABELS tenant lab metric latency
TS.ADD lab:ts:retention:short 1000 10
TS.ADD lab:ts:retention:short 2000 20
TS.ADD lab:ts:retention:short 3000 30
TS.RANGE lab:ts:retention:short - +
TS.ADD lab:ts:retention:short 4500 45
TS.RANGE lab:ts:retention:short - +
TS.INFO lab:ts:retention:short
```

Interpretation:

| Largest written timestamp | Retention | Older than retention window | Expected remaining samples |
| ---: | ---: | --- | --- |
| 3000 ms | 2000 ms | Samples before ~1000 ms | 1000, 2000, 3000 |
| 4500 ms | 2000 ms | Samples before ~2500 ms | 3000, 4500 |

After adding the sample at 4500, samples 1000 and 2000 fall outside the 2000 ms window; `TS.RANGE` is expected to keep only **(3000,30)** and **(4500,45)**. **There is no need to wait 2 real wall-clock seconds** to see the change because this experiment operates on sample timestamps.

Try sending a sample that is too old relative to the latest timestamp:

```redis
TS.ADD lab:ts:retention:short 1000 99
```

The command is rejected because the timestamp falls outside current retention relative to the newest sample, rather than "re-inserting an expired sample." Do not use a short-retention series to arbitrarily backfill historical data without changing the policy.

### 6.2. What Happens When No New Samples Arrive?

Suppose a sensor stops sending at 10:00. If the largest timestamp does not advance, retention is **not a wall-clock timer** that deletes samples right at 10:10. In standard TimeSeries configurations, trimming old samples by retention is tied to timestamp advancement on new writes.

Thus, an idle series can keep its last samples far longer than "10 minutes from now" as a beginner might interpret it. To manage **the lifespan of an entire inactive key**, you need a different mechanism, such as key-level TTL, a metadata/series cleanup job, or dedicated lifecycle management.

### 6.3. What Does `RETENTION 0` Mean?

`RETENTION 0` typically means **no sample age limit via retention**. It is not equivalent to `EXPIRE key 0` (deleting the key) and does not guarantee infinite memory. If samples keep arriving, RAM and persistence/replication grow accordingly; you must have another retention or compaction/downsampling strategy.

## 7. Comparing Retention, TTL, and Downsampling

These three lifecycle mechanisms serve different purposes:

| Mechanism | Typical command | Unit | Scope of impact |
| --- | --- | --- | --- |
| **Sample retention** | `TS.CREATE ... RETENTION 600000` | **Timestamp** milliseconds | Discards samples that are too old within a series as the data watermark advances |
| **Key TTL** | `EXPIRE key 600` | Redis clock seconds | Deletes the **entire TimeSeries key** upon expiration |
| **Downsampling/compaction** | `TS.CREATERULE ... AGGREGATION avg 60000` | Bucket milliseconds | Populates **another series** containing window-aggregated samples |

### The Same Series Can Have Both Retention and TTL

```redis
TS.CREATE lab:ts:ttl:demo RETENTION 60000 LABELS tenant lab metric requests
TS.ADD lab:ts:ttl:demo 1000 10
EXPIRE lab:ts:ttl:demo 300
TTL lab:ts:ttl:demo
TS.INFO lab:ts:ttl:demo
```

In this example:

- `TS.INFO` shows `retentionTime = 60000`, a 60-second history window **by sample timestamp**.
- `TTL` is roughly **300 seconds**, meaning the key is expected to expire in real time.
- If the key expires before retention trims the history, **the entire series along with its labels and samples** disappears.

### Avoid Confusing TTL with "Each Sample Lives 5 Minutes"

An application writing samples continuously might set `EXPIRE key 300` **once** upon creation and accidentally lose the key after 5 minutes even while new data is arriving. Conversely, refreshing TTL on every write keeps the series alive but **does not replace sample retention**. Choose intentionally:

- Series should only exist while a device is alive: key-level TTL can help, provided heartbeat and stop-sending behavior are defined.
- Series needs 7 days of history: use timestamp-based retention and size data volume.
- Keep detailed data short-term and aggregated data long-term: create a separate compaction series with its own retention.

Do not apply the same TTL policy to all metrics if groups of data have different retention/audit requirements.

## 8. TS.INFO and TS.ALTER: Inspecting and Modifying Configuration

`TS.INFO` describes series metadata and state:

```redis
TS.INFO lab:ts:cpu:node-a
TS.INFO lab:ts:retention:short
```

Notable fields to read:

| TS.INFO field | Purpose |
| --- | --- |
| `totalSamples` | Number of samples currently remaining in the series |
| `firstTimestamp`, `lastTimestamp` | First/last timestamps still stored |
| `retentionTime` | Retention in **milliseconds** |
| `chunkCount`, `chunkSize`, `chunkType` | Chunk organization, compression, and allocation info |
| `duplicatePolicy` | Policy for handling duplicate timestamps |
| `labels` | Registered list of name–value pairs |
| `memoryUsage` | Estimated memory occupied by the series |
| `sourceKey`, `rules` (if any) | Relationship between source and compaction series |

`totalSamples` is not the same as total points sent since day one: older samples may have been trimmed by retention, overwritten by duplicate timestamps, or deleted.

### Changing Retention of an Existing Series

```redis
TS.ALTER lab:ts:cpu:node-a RETENTION 3600000
TS.INFO lab:ts:cpu:node-a
```

This command changes retention to **3,600,000 ms = 1 hour**, without changing labels or duplicate policy unless those options are passed. However, changing retention **does not restore previously discarded samples**, nor should you assume all samples outside a new shorter window are purged immediately upon `TS.ALTER`. Verify trimming behavior as new data continues to arrive.

### TS.ALTER LABELS Can Drop Existing Labels

Very important warning: **the LABELS list passed to `TS.ALTER` replaces the existing labels list**, rather than automatically appending a new pair.

Suppose a series currently has `tenant=acme`, `metric=cpu`, `service=learning`, `node=a`. The command:

```redis
TS.ALTER lab:ts:cpu:node-a LABELS tenant acme metric cpu service learning node a region south
TS.INFO lab:ts:cpu:node-a
```

keeps the four old labels and adds `region=south` because **all of them were re-listed**. But if you only call:

```text
TS.ALTER lab:ts:cpu:node-a LABELS region south
```

then `tenant`, `metric`, `service`, and `node`—omitted from the new list—can be **removed from the label index**. The snippet above is a warning, not a step to run in the lab if you want to keep testing tenant queries. Before migrating labels, inspect `TS.INFO`, build the complete labels list, and test `TS.QUERYINDEX`.

## 9. Labels: Series-Level Metadata and Query Index

A **label** is a name–value pair such as `tenant=acme`, `metric=cpu`, `node=a`, `service=learning`. Labels are stored and indexed to filter **TimeSeries keys**, not attached independently to individual samples.

```text
lab:ts:cpu:node-a -> tenant=acme, metric=cpu, service=learning, node=a, region=south
lab:ts:cpu:node-b -> tenant=acme, metric=cpu, service=learning, node=b
lab:ts:cpu:node-c -> tenant=beta, metric=cpu, service=billing, node=c
```

### Naming Labels by Domain

| Label | Example | Meaning |
| --- | --- | --- |
| `tenant` | `acme` | Customer/data scope |
| `metric` | `cpu`, `requests`, `latency_ms` | Metric type and unit |
| `service` | `learning`, `billing` | Originating service |
| `node` | `a`, `b` | Measurement source |
| `env` | `dev`, `prod` | Environment |
| `region` | `south` | Deployment region |

Labels should use **stable, standardized** values. Avoid creating labels with random values such as a request UUID per series unless truly needed for querying, as this increases series/metadata count and index cardinality.

### TS.QUERYINDEX Filters Series Lists by Labels

```redis
TS.QUERYINDEX tenant=acme
TS.QUERYINDEX tenant=acme metric=cpu
TS.QUERYINDEX service=learning metric=cpu
TS.QUERYINDEX tenant=beta metric=cpu
```

Expected results:

- `tenant=acme metric=cpu` selects **node-a** and **node-b**.
- `tenant=beta metric=cpu` selects **node-c**.
- Multiple label conditions combine with logical **AND**.

Returned key lists are not guaranteed to be sorted; do not write Java code relying on returned key ordering. The filter `label=value` matches the exact label value rather than performing a substring search inside sample payloads.

Advanced filter expressions may support `label=(v1,v2)` or `label!=value`, subject to syntax constraints requiring **at least one positive equality matcher like `label=value` or a value list**. Never assemble filter expressions directly from untrusted HTTP input or allow users to query another tenant's labels.

**ACL note:** tools that enumerate the label index can expose key names/metadata more broadly than the value payloads an application is allowed to read. Do not treat labels as an authorization boundary; enforce tenant filtering and access control across multiple layers.

## 10. TS.MGET and TS.MRANGE: Viewing Multiple Series by Labels

### TS.MGET: Latest Sample of Selected Series

```redis
TS.MGET WITHLABELS FILTER tenant=acme metric=cpu
```

This selects **the two series node-a and node-b** by labels and returns the **latest sample** of each series along with label information. With our fixture:

| Series | Latest sample |
| --- | --- |
| `lab:ts:cpu:node-a` | (3000, 60) |
| `lab:ts:cpu:node-b` | (3000, 40) |

`WITHLABELS` requests labels in the result; if metadata is unnecessary, avoid increasing payload size needlessly. `TS.MGET` does not combine two series into an average; it returns the sample of **each series**.

### TS.MRANGE: Multiple Series Over the Same Time Range

```redis
TS.MRANGE 1000 3000 WITHLABELS FILTER tenant=acme metric=cpu
```

This command returns samples in the timestamp range **1000–3000** for both series. Unlike `TS.RANGE` (one key), `TS.MRANGE` accepts **timestamps followed by a FILTER labels clause**, rather than a single fixed key.

### Grouping Multiple Nodes by a Shared Label

Because node-a and node-b have samples at identical timestamps, they can be grouped by `service`:

```redis
TS.MRANGE 1000 3000 FILTER tenant=acme metric=cpu GROUPBY service REDUCE avg
```

The `service=learning` group produces three average points:

| Timestamp | node-a | node-b | Average |
| ---: | ---: | ---: | ---: |
| 1000 | 40 | 20 | 30 |
| 2000 | 50 | 30 | 40 |
| 3000 | 60 | 40 | 50 |

Here `GROUPBY service REDUCE avg` **aggregates across multiple series at the same timestamp**. It does not mean automatically averaging **over time**. If nodes report misaligned timestamps or different sampling frequencies, consider **bucket AGGREGATION first**, followed by GROUPBY/REDUCE.

**Redis Cluster warning:** TimeSeries commands that query multiple keys via the label index have deployment characteristics and limits different from single-key commands. Test against your exact Redis Cluster version and Redis product; do not assume a multi-series command has full cluster-wide querying identical to a single-node lab.

## 11. Time-Window Aggregation: Buckets and Resolution

A dashboard usually does not need all 60,000 samples in an hour. Use `AGGREGATION` to compute one point per **bucket**:

```redis
TS.RANGE lab:ts:cpu:node-a 1000 3000 AGGREGATION avg 2000
TS.RANGE lab:ts:cpu:node-a 1000 3000 AGGREGATION max 2000
```

With `bucketDuration = 2000 ms` and default alignment from timestamp 0:

```text
Bucket [0,2000):     sample timestamp 1000 = 40
Bucket [2000,4000):  samples 2000 = 50 and 3000 = 60
```

| Bucket start | AVG | MAX |
| ---: | ---: | ---: |
| 0 | 40 | 40 |
| 2000 | 55 | 60 |

The timestamp of an aggregated point defaults to the **start of the bucket**, so `0` in the table above is **not the timestamp of a source sample**. Buckets do not necessarily start at the `fromTimestamp` argument. To align to a different anchor, check the `ALIGN` option; to use bucket end/midpoint timestamps, some versions support `BUCKETTIMESTAMP`.

Common aggregations:

| Aggregation | Meaning |
| --- | --- |
| `avg` | Average of samples in the bucket |
| `sum` | Sum of sample values |
| `min` / `max` | Minimum/maximum value |
| `count` | Number of samples in the bucket |
| `first` / `last` | Sample value at the earliest/latest timestamp in the bucket |
| `range` | Difference `max − min` |
| `twa` | Time-weighted average on supported versions |

**Do not confuse `sum` with a business cumulative total.** If a metric is CPU %, summing three percentages usually makes no reporting sense. If a metric is a monotonically increasing counter, calculating requests in an interval typically requires accounting for **counter delta, resets, missing samples, and rate**; summing raw counter values directly gives wrong results.

### Irregular Sampling Intervals

If node A emits samples every second while node B emits every minute, a simple average across all samples heavily biases toward node A. Before choosing `avg`, clarify:

1. Reporting resolution (1 second, 1 minute, or 1 hour).
2. Whether to use `twa` for time-weighted averaging.
3. Whether an empty bucket should be **omitted**, left null, or interpolated.
4. Desired accuracy and limits of data trimmed by retention.

Do not automatically fill missing intervals with 0 when 0 means "CPU idle" rather than "sensor disconnected."

## 12. Downsampling: Keep Detailed Data Short, Aggregated Data Long

For high-volume data, a common strategy is:

```text
Raw samples every 1 second
    ├── RETENTION: a few hours / a few days
    └── Compaction into 1-minute windows
              └── RETENTION: a few weeks / a few months
```

`TS.CREATERULE` creates an **automatic aggregation** rule from a source series to a pre-created destination series:

```text
TS.CREATERULE sourceKey destKey AGGREGATION avg bucketDuration
```

### Independent Compaction Lab (Separate from Section 4 Fixture)

```redis
TS.CREATE lab:ts:compact:raw RETENTION 7000 LABELS tenant lab metric latency stage raw
TS.CREATE lab:ts:compact:avg RETENTION 20000 LABELS tenant lab metric latency stage avg
TS.CREATERULE lab:ts:compact:raw lab:ts:compact:avg AGGREGATION avg 2000

TS.ADD lab:ts:compact:raw 1000 20
TS.ADD lab:ts:compact:raw 1500 22
TS.ADD lab:ts:compact:raw 2500 24
TS.ADD lab:ts:compact:raw 4000 28

TS.RANGE lab:ts:compact:raw - +
TS.RANGE lab:ts:compact:avg - +
TS.INFO lab:ts:compact:raw
TS.INFO lab:ts:compact:avg
```

With 2000 ms buckets:

- Bucket `[0,2000)` has values **20, 22**, average **21**.
- Bucket `[2000,4000)` has **24**, average **24**.
- Sample at timestamp `4000` **opens the next bucket** and closes the previous one; the new bucket remains open.

The expected compaction result at this point contains **(0,21)** and **(2000,24)**. The latest bucket's value may **not appear yet** while that bucket is still open; supported versions offer the `LATEST` option on certain read commands to inspect an open bucket according to their rules.

**Important warnings:**

- The destination series must be created **before** creating the rule.
- Rules normally aggregate only **samples added after rule creation**. Do not expect automatic backfill of all pre-existing raw data.
- Do not manually write to the compaction destination series: subsequent aggregations may overwrite it or cause inconsistencies.
- Retention of the raw series and aggregate series are **two separate policies**.
- Raw data removed by retention cannot be reconstructed intact solely from the averaged series.

If historical backfill is required when deploying a new rule, plan a controlled recomputation and ingestion from the authoritative system; do not assume `TS.CREATERULE` alone completes historical migration.

## 13. Duplicate Timestamp Policies and Late-Arriving Data

In real-world telemetry, retries, duplicate packets, or multiple collectors can send **two samples with the same timestamp**. A series needs an explicit rule:

| Policy | When a sample with the same timestamp exists | Example use case |
| --- | --- | --- |
| `BLOCK` | Return an error instead of overwriting | Detect re-sent measurement events |
| `FIRST` | Keep the first value, ignore later writes | Disallow late sources from altering measurements |
| `LAST` | Overwrite with the most recently sent value | Allow corrections |
| `MIN` | Keep the smaller value | Record minimum at a timestamp |
| `MAX` | Keep the larger value | Record maximum at a timestamp |
| `SUM` | Add to the existing value | Sum intentional contributions; **unsafe for blind retries** |

### Illustrating LAST

```redis
TS.CREATE lab:ts:duplicates RETENTION 60000 DUPLICATE_POLICY LAST LABELS tenant lab metric pressure
TS.ADD lab:ts:duplicates 1000 10
TS.ADD lab:ts:duplicates 1000 12
TS.RANGE lab:ts:duplicates - +
TS.INFO lab:ts:duplicates
```

The result keeps **one** sample at timestamp 1000 with value **12**. With `BLOCK`, the second write errors. With `TS.ADD`, you can use `ON_DUPLICATE` to override the policy for a **single call**:

```redis
TS.ADD lab:ts:duplicates 1000 9 ON_DUPLICATE MAX
TS.RANGE lab:ts:duplicates - +
```

Because the override policy is `MAX`, the value at 1000 stays **12** instead of dropping to 9; the series' default policy remains `LAST`.

**Do not confuse duplicate timestamps with late-arriving timestamps:** a sample at timestamp 1500 arriving after 2000 still has a **different** timestamp and can be inserted in chronological order if within retention. Samples too old relative to the largest timestamp may be rejected. Some versions also support `IGNORE` settings for nearly-duplicate samples; verify the exact server version and conditions before using them.

### Idempotency and Retries in Java

- For an absolute measurement event, `LAST` may work, though late corrections can overwrite confirmed numbers.
- For additive metrics, `SUM` on duplicate timestamps can **double-count** when a client retries after a network timeout.
- If a sensor has a unique event ID besides timestamp, Redis TimeSeries alone does not automatically store that ID per sample; the application may need a separate deduplication store or transaction logic.
- Do not choose a duplicate policy just to "make commands succeed"; it must match measurement semantics.

## 14. Optimizing Memory, Labels, and Series Count

TimeSeries compresses samples into **chunks** and indexes labels, but storing unbounded measurements is not free.

| Issue | Consequence | Mitigation |
| --- | --- | --- |
| `RETENTION 0` on high-frequency metrics | Unbounded history growth | Choose sensible retention, downsample, or archive |
| Creating a series per request ID | Many keys, label/chunk overhead, high cardinality | Partition series only along queried dimensions |
| Frequently changing labels | Hard-to-manage index and metadata | Use stable labels, clear versioning/migration |
| `TS.RANGE key - +` on huge series | Very large responses | Bound time range, `COUNT`, or AGGREGATION |
| `TS.MRANGE` scanning thousands of series | Increased CPU and bandwidth | Selective label filters, bounded reports |
| Too many compaction rules | Higher sample write cost and memory | Pick only needed rollup tiers |
| Unsuitable `CHUNK_SIZE` | Wasted memory or excessive chunks | Benchmark; keep defaults until measured |
| Confusing sample retention with key TTL | Entire series lost or retained unexpectedly | Check both `TS.INFO` and `TTL` |

Diagnostic commands:

```redis
TS.INFO lab:ts:cpu:node-a
TYPE lab:ts:cpu:node-a
MEMORY USAGE lab:ts:cpu:node-a
INFO memory
INFO stats
```

`TYPE` shows the Redis/TimeSeries module type of the key, not a standard `zset` or `stream`. `MEMORY USAGE` reflects a single key and may exclude total label/module index overhead, replication buffers, and AOF/RDB. To optimize, measure p95/p99 of `TS.ADD`/`TS.MRANGE`, duplicate error rate, series count, sample count, memory, and recovery time.

### High Cardinality Is Dangerous

With `1000` nodes × `20` metric types × `10` tenants × `4` environments, you can reach **800,000 series**. Even a series with only a few samples incurs metadata/index/chunk overhead. Thus, avoid creating new labels for every HTTP request, dynamic URL, or session ID when the goal is only an overview dashboard.

Partition by **tenant, service, metric, and node** according to actual reporting needs; if you need discrete per-request events, Streams or a dedicated observability system may be better suited.

## 15. Redis Cluster, Replication, and Data Safety

### One Series Is One Redis Key

A TimeSeries key in Redis Cluster maps to one hash slot. Multiple Java workers writing samples to **the same key** can still create a **hot key** on one shard; adding more clients does not split that series across the cluster. You can split by node or service, while multi-series queries will require the coordination/aggregation mechanisms supported by your Redis product.

For `TS.MADD` and multi-series commands using the label index, test on the **exact Cluster mode/module/edition**, as multi-key routing and distributed querying carry specific limits. Do not infer from single-key `TS.RANGE` working that cluster-wide `TS.MRANGE` behaves identically to a single-node lab.

### Do Not Confuse Monitoring Data with Authoritative Business Data

- Redis persistence (RDB/AOF) and replication depend on configuration; TimeSeries does not automatically guarantee full backups.
- A replica may lag behind the primary right after a sample write.
- TTL, eviction, administrative actions, or incidents can cause keys/series to disappear.
- Sample retention discards history **intentionally**; do not use it in place of an immutable long-term audit store.
- If measurements drive billing, maintain separate source event logging, deduplication, reconciliation, and recovery mechanisms.

**Label security and tenants:** the filter `tenant=acme` is a data selection condition, not a per-tenant ACL system. A Redis account with broad label-query rights can see keys/metadata of other tenants. Restrict permissions, enforce tenant identity at the application layer, and consider infrastructure isolation when strict isolation is required.

## 16. Java Integration: Designing the Flow

Clients such as **Jedis**, **Lettuce**, or **Spring Data Redis** can use TimeSeries via dedicated APIs or command execution interfaces depending on client version. Because signatures vary, the snippet below is **pseudocode**, not verbatim compilable code:

```java
// Pseudocode: method names vary by Jedis/Lettuce/Spring Data Redis version.
String key = "edu:v1:ts:{tenant-acme}:cpu:node-a";

// Idempotent migration/init: TS.CREATE runs only if the series does not exist.
timeSeries.ensureCreated(
    key,
    retentionMillis = 3_600_000L,
    labels = Map.of(
        "tenant", "acme",
        "metric", "cpu",
        "service", "learning",
        "node", "a"
    )
);

// Measurement time (event time) recorded in UTC milliseconds.
long measuredAtMillis = sensorMeasurement.timestampMillis();
double cpuPercent = sensorMeasurement.cpuPercent();

timeSeries.add(key, measuredAtMillis, cpuPercent);

var points = timeSeries.range(key, fromMillis, toMillis);
var latest = timeSeries.get(key);
var metadata = timeSeries.info(key);

// Verify policy, limits, and tenant bounds before returning API response.
```

**Do not run pseudocode verbatim**: Java does not support named parameter assignments like `retentionMillis = ...` in standard calls. In real implementations, use the client's actual API, proper timestamp types, and parse outputs according to the returned structure. Note:

1. Use UTC milliseconds; never mix Unix seconds with milliseconds (**1000×** off).
2. Validate measurement values, units, valid bounds, and past/future timestamps.
3. Define duplicate policy and retries before allowing collectors to send real data.
4. Standardize labels; never accept an arbitrary `tenant` from an unauthenticated HTTP body.
5. Ensure migrations do not blindly call `TS.CREATE` on existing keys.
6. Monitor retention errors, timeouts, disconnects, replication, and p95/p99 latency.
7. Do not create millions of per-request keys just to store a single measurement.

### Reporting APIs Should Separate Three Layers

```mermaid
flowchart TD
    A["Java telemetry producer"] --> B["Validate timestamp, value, labels"]
    B --> C["TS.ADD / TS.MADD"]
    C --> D["TimeSeries keys + retention"]
    D --> E["TS.RANGE / TS.MRANGE / aggregation"]
    E --> F["Dashboard + alerting"]
    D --> G["Longer-retained compaction series"]
    G --> F
```

An application filtering `TS.MRANGE` by label does not guarantee access control by itself. The API layer must bind the tenant from an authenticated identity, cap returned time ranges, and apply timeouts/rate limits on expensive queries.

## 17. Complete Lab: Create, Read, Filter, and Retention

The commands below are **instructions for learners to run themselves**, not operations executed while authoring this document. Practice only on a dedicated Redis instance. With Docker:

```bash
docker pull redis/redis-stack-server:latest
docker run --name redis-ts-lab --rm -d redis/redis-stack-server:latest
docker exec redis-ts-lab redis-cli PING
docker exec -it redis-ts-lab redis-cli
```

The container does not publish the Redis port to the host. The `latest` tag is convenient for labs but can change; when deploying or needing reproducible results, **pin a tested image tag/digest**. After the last command, you are inside interactive `redis-cli`; enter the `redis` lines below. If the container name already exists, verify ownership before stopping/removing it.

### Exercise A — Create Two Series with Different Labels

```redis
TS.CREATE lab:ts:exercise:a RETENTION 5000 LABELS tenant lab metric latency node a service learning
TS.CREATE lab:ts:exercise:b RETENTION 5000 LABELS tenant lab metric latency node b service learning
TS.ADD lab:ts:exercise:a 1000 10
TS.ADD lab:ts:exercise:a 2000 20
TS.ADD lab:ts:exercise:a 3000 30
TS.ADD lab:ts:exercise:b 1000 30
TS.ADD lab:ts:exercise:b 2000 40
TS.ADD lab:ts:exercise:b 3000 50
TS.GET lab:ts:exercise:a
TS.RANGE lab:ts:exercise:a - +
```

**Expected:** `TS.GET a` returns (3000,30); `TS.RANGE a` has three samples 10, 20, 30. Both series share `tenant=lab, metric=latency, service=learning` but differ in `node`.

### Exercise B — Query by Labels and Aggregate Two Sources

```redis
TS.QUERYINDEX tenant=lab metric=latency
TS.MGET WITHLABELS FILTER tenant=lab metric=latency
TS.MRANGE 1000 3000 FILTER tenant=lab metric=latency GROUPBY service REDUCE avg
```

**Expected:** `QUERYINDEX` selects the two exercise keys a/b; `MGET` returns (3000,30) for a and (3000,50) for b. `MRANGE ... GROUPBY service REDUCE avg` returns the learning group with three samples **(1000,20), (2000,30), (3000,40)**.

### Exercise C — Update Labels Properly

```redis
TS.ALTER lab:ts:exercise:a LABELS tenant lab metric latency node a service learning region south
TS.INFO lab:ts:exercise:a
TS.QUERYINDEX tenant=lab metric=latency
```

**Expected:** a gains `region=south`; b keeps its original labels. Because `TS.ALTER LABELS` replaces the **entire list**, re-specify existing labels when adding just one label. Avoid calling `TS.ALTER ... LABELS region south` alone and accidentally dropping labels needed for shared queries.

### Exercise D — Timestamp-Based Retention Without Waiting for the Clock

```redis
TS.CREATE lab:ts:exercise:retention RETENTION 1000 LABELS tenant lab metric retention_test
TS.ADD lab:ts:exercise:retention 1000 1
TS.ADD lab:ts:exercise:retention 1500 2
TS.ADD lab:ts:exercise:retention 2500 3
TS.RANGE lab:ts:exercise:retention - +
TS.INFO lab:ts:exercise:retention
```

At latest timestamp 2500, sample 1000 is **too old** for the 1000 ms window, so the expected result keeps **(1500,2), (2500,3)**. Explain why this experiment does not require waiting 1 real wall-clock second for data to be trimmed.

### Exercise E — Compare Key-Level TTL with Sample Retention

```redis
EXPIRE lab:ts:exercise:retention 90
TTL lab:ts:exercise:retention
TS.INFO lab:ts:exercise:retention
```

**Expected:** `TTL` is roughly 90 seconds, whereas `retentionTime` in `TS.INFO` is **1000 ms**. The two fields describe **two distinct lifecycles**. Once the whole key expires, all samples and labels disappear.

### Clean Up Exact Test Scope

```redis
UNLINK lab:ts:cpu:node-a lab:ts:cpu:node-b lab:ts:cpu:node-c lab:ts:requests:live lab:ts:errors:node-a lab:ts:errors:node-b lab:ts:retention:short lab:ts:ttl:demo lab:ts:compact:raw lab:ts:compact:avg lab:ts:duplicates lab:ts:exercise:a lab:ts:exercise:b lab:ts:exercise:retention
```

`UNLINK` removes only the **specified keys**; the count of removed keys may be lower than listed if you did not run every example or a key already expired. Never use `FLUSHDB`/`FLUSHALL` on a shared Redis instance. Exit the CLI with `exit`, then stop your lab container with `docker stop redis-ts-lab` from the host terminal.

## 18. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `ERR unknown command 'TS.CREATE'` | Server does not support TimeSeries | `COMMAND INFO TS.CREATE`, Redis/Stack build in use |
| Timestamps appear decades off | Unix seconds used instead of milliseconds | Standardize UTC timestamps ×1000 |
| `TS.ADD` reports duplicate sample | Two writes at same timestamp with `BLOCK` policy | Check `TS.INFO duplicatePolicy`, inspect retries |
| `TS.ADD` of old sample errors on retention | Timestamp outside window relative to latest timestamp | Check `lastTimestamp` and `retentionTime` |
| Series does not "expire" 10 min after stopping writes | Confused sample retention with key-level TTL | Check `TS.INFO` and `TTL`; define key lifecycle |
| `TS.QUERYINDEX` cannot find series | Missing/wrong labels or partial `TS.ALTER LABELS` | `TS.INFO`, check filter |
| `MGET`/`MRANGE` returns other tenants | Label filter lacks tenant restriction | Bind tenant from authenticated account |
| AVG across two nodes differs from expectation | Misaligned timestamps, empty buckets, inconsistent units | Check timestamps, `AGGREGATION`, and combination rules |
| Newly created compaction lacks historical data | Rules process only samples arriving **after rule creation** | Plan backfill and deployment timing |
| Latest compaction bucket missing | Bucket not yet closed by sample in next bucket | Check `TS.INFO`/`LATEST` per version |
| Data lost after `EXPIRE` | TTL deleted the entire series | Do not set TTL if series must persist continuously |
| Memory grows despite retention set | Timestamp not advancing, many series/labels, many rules, or high sample rate | `TS.INFO`, `MEMORY USAGE`, `INFO memory` |
| `WRONGTYPE`/`TSDB` error | Key is not TimeSeries or invalid config/syntax | `TYPE key`, `TS.INFO key`, server version docs |

## 19. Self-Check Questions

1. What parts make up a TimeSeries sample? Are timestamps in **seconds** or **milliseconds**?
2. Why does `TS.CREATE ... LABELS tenant acme metric cpu` attach labels to the **series** rather than each sample?
3. Does `TS.GET` fetch the latest sample by Java arrival time or by **largest timestamp**?
4. How do `RETENTION 600000` and `EXPIRE key 600` differ even though both suggest 10 minutes?
5. If no new samples arrive, is retention guaranteed to delete samples after exactly 10 wall-clock minutes? Why or why not?
6. On a series with 2000 ms retention, after adding a sample at timestamp 4500, do samples at timestamps 1000, 2000, and 3000 remain?
7. Does `TS.ALTER key LABELS region south` keep other labels on the key? How do you add a label without deleting old ones?
8. What different data types do `TS.QUERYINDEX tenant=acme metric=cpu` and `TS.MRANGE ... FILTER tenant=acme metric=cpu` return?
9. Why is `TS.MRANGE ... GROUPBY service REDUCE avg` not automatically the same as `TS.RANGE ... AGGREGATION avg 60000`?
10. When two samples with the same timestamp are sent due to retry, what different risks do `LAST`, `BLOCK`, and `SUM` introduce?
11. Why does creating a new compaction rule not guarantee inclusion of historical data written before rule creation?
12. A system has 1000 nodes, 20 metrics, and 10 tenants. How would you size series count, labels, retention, and memory?
13. If a metric is a monotonically increasing request counter, why is `AGGREGATION sum` over raw counter values not necessarily total requests in the interval?
14. When measurements belong to a sensitive tenant, why is the label `tenant=acme` not considered a complete authorization policy?

**Takeaway:** Redis TimeSeries stores **(millisecond timestamp, numeric value)** samples in a key, attaches **series-level labels** for multi-series queries, and uses **RETENTION** to keep history relative to the latest sample timestamp. `TS.CREATE` declares configuration; `TS.ADD`/`TS.MADD` write samples; `TS.GET`/`TS.RANGE` read one series; `TS.QUERYINDEX`/`TS.MGET`/`TS.MRANGE` select multiple series by labels; `TS.INFO`/`TS.ALTER` inspect and update configuration; `TS.CREATERULE` creates compaction. **Sample retention, key-level TTL, and downsampling are three distinct mechanisms**. When operating with Java and Redis Cluster, always check capabilities, time/units, duplicate timestamps, labels, memory, retention, and authoritative data sources before trusting reports.

### Official Reference Documentation

- [TS.CREATE — retention, labels, encoding, and duplicate policy](https://redis.io/docs/latest/commands/ts.create/).
- [TS.ADD — timestamp, ON_DUPLICATE, and updating samples](https://redis.io/docs/latest/commands/ts.add/).
- [TS.RANGE — range queries and aggregation](https://redis.io/docs/latest/commands/ts.range/).
- [TS.QUERYINDEX — filtering keys by labels](https://redis.io/docs/latest/commands/ts.queryindex/).
- [TS.MRANGE — multi-series queries, GROUPBY/REDUCE](https://redis.io/docs/latest/commands/ts.mrange/).
- [TS.ALTER — note on replacing all LABELS](https://redis.io/docs/latest/commands/ts.alter/).
- [TS.CREATERULE — creating compaction](https://redis.io/docs/latest/commands/ts.createrule/).
