# Segment Rolling, Log Cleaner, and Storage Capacity Impact

## Lesson Objectives

Kafka stores each partition's data as a log divided into multiple segments. Brokers append records to the active segment; when a segment reaches a size or time threshold, Kafka closes that segment and creates a new one. Switching segments is called a *segment roll*. Closed segments can then be processed by retention or the log cleaner depending on the topic's policy.

Segment rolling, retention, and the log cleaner directly impact disk usage, file count, cleanup latency, and broker I/O load. This lesson explains the segment lifecycle, how the log cleaner compacts data by key, how to choose configurations, and how to estimate storage to avoid running brokers out of disk space.

After this lesson, learners will be able to:

- Describe the structure of log directories, partitions, and segments.
- Explain roll conditions based on size, time, and jitter.
- Distinguish segment rolling, delete retention, and log compaction.
- Explain how the log cleaner selects logs, removes older records, and handles tombstones.
- Assess the impact of segment size and cleanup policies on storage capacity.
- Estimate storage based on ingest rate, retention, replication factor, and headroom.
- Inspect topic configurations, log directories, and signs that the cleaner is falling behind.

## 1. Storage Structure of a Partition

A topic is the logical unit used by producers and consumers. Inside a topic, each partition is an independent log stored on the brokers holding replicas for that partition. A partition is not stored in a single file; the log is split into multiple segments so Kafka can write, read, compact, and delete data in parts.

Example of a partition with segments:

~~~mermaid
flowchart LR
    subgraph LOG[Topic orders - Partition 0]
        S0[Segment base offset 0]
        S1[Segment base offset 120]
        S2[Active segment base offset 245]
        S0 --> S1 --> S2
    end
    S0 --- I0[Log index]
    S1 --- I1[Log index]
    S2 --- I2[Log index]
~~~

Each segment has a base offset, typically reflected in its filename. A segment contains record batches in offset order. The final segment currently receiving new records is called the *active segment*. Earlier segments are closed and can become candidates for retention or compaction.

### 1.1. Commonly seen files

In Kafka's log directory, a partition can contain files such as:

| File | Role |
|---|---|
| `00000000000000000000.log` | Record batches stored in the segment with the corresponding base offset |
| `00000000000000000000.index` | Sparse offset index, helping locate the byte position near a target offset |
| `00000000000000000000.timeindex` | Timestamp index, supporting lookup of records by time |
| `00000000000000000000.txnindex` | Transaction index, used for transaction/aborted transaction information when needed |

Not every segment has every auxiliary file type at all times. Kafka can create or expand indexes while the log is active. Indexes are auxiliary structures for fast lookup, not duplicate copies of record contents.

Example directory layout:

~~~text
/var/lib/kafka/data/
  orders-0/
    00000000000000000000.log
    00000000000000000000.index
    00000000000000000000.timeindex
    00000000000000000120.log
    00000000000000000120.index
    00000000000000000120.timeindex
    00000000000000000245.log
    00000000000000000245.index
    00000000000000000245.timeindex
~~~

The directory name `orders-0` represents partition 0 of the `orders` topic. Actual layouts may also contain checkpoints, metadata, and other files managed by the Kafka version. Do not modify or delete these files directly while the broker is running.

### 1.2. Why does Kafka split logs into segments?

Segments allow Kafka to manage large logs in finite units:

- Brokers append sequentially to the active segment, reducing updates to older files.
- Per-segment indexes help locate records without scanning the entire partition.
- Retention can delete eligible older segments instead of deleting individual records.
- The log cleaner can compact closed segments while the active segment keeps accepting writes.
- Rolling bounds file sizes and establishes clear management boundaries.

A segment is not a new partition. A partition maintains one continuous logical sequence of offsets even though physical data spans multiple segments.

## 2. How Does Segment Rolling Work?

Segment rolling is the process of closing the active segment and creating a new one. Rolling does not mean deleting data. Records in the newly closed segment remain on disk and remain readable by consumers by offset.

~~~mermaid
flowchart TD
    A[Producer sends record] --> B[Broker appends to active segment]
    B --> C{Roll condition met?}
    C -->|No| B
    C -->|Yes| D[Close current segment]
    D --> E[Create new active segment]
    E --> F[Old segment awaits cleanup policy]
    F --> G{cleanup.policy}
    G -->|delete| H[Retention deletes eligible segments]
    G -->|compact| I[Log cleaner compacts segments]
    G -->|compact,delete| J[Both cleaner and retention apply]
~~~

### 2.1. Size-based rolling

`segment.bytes` is a topic configuration specifying the target segment size. When a segment reaches the threshold, Kafka rolls to a new segment. If the topic does not set an override, the broker uses its default `log.segment.bytes`.

Example topic config:

~~~properties
segment.bytes=268435456
~~~

This value equals 256 MiB. This is a roll threshold, not a guarantee that every segment file will be exactly 256 MiB. Appending by record batch, record sizes, and when roll conditions are evaluated can cause actual file sizes to vary.

Smaller segments create more files and indexes. Larger segments reduce file count, but make the retention/compaction unit larger and can make old data wait longer to become a closed segment.

### 2.2. Time-based rolling

`segment.ms` sets the maximum time Kafka allows a segment to remain active before rolling due to age. Brokers have a default setting `log.roll.ms`; topic configs can override it with `segment.ms`.

Example:

~~~properties
segment.ms=3600000
~~~

This equals one hour. Time-based rolling helps topics with low write rates: relying solely on size could leave an active segment open indefinitely, giving earlier segments little opportunity to close for cleanup.

Roll conditions are evaluated as the log receives activity. Do not treat `segment.ms` as a timer guaranteeing a new file is created at the exact millisecond it expires, especially when a topic receives no new records.

### 2.3. Segment jitter

`segment.jitter.ms` adds random jitter to roll timing. At the broker level, there is `log.roll.jitter.ms`.

Jitter prevents scenarios where many partitions created at the same time all roll simultaneously, causing sudden I/O spikes on the broker. This is helpful when a broker hosts many partitions with similar write cadences.

### 2.4. Topic and broker configurations

Common configurations:

| Topic configuration | Broker default configuration | Meaning |
|---|---|---|
| `segment.bytes` | `log.segment.bytes` | Segment size threshold |
| `segment.ms` | `log.roll.ms` | Roll time threshold |
| `segment.jitter.ms` | `log.roll.jitter.ms` | Random roll time jitter |

When debugging, inspect the effective topic configuration rather than only reading `server.properties`. Topic-level settings can override broker defaults.

## 3. How Does Segment Rolling Affect Storage Capacity?

Segment rolling itself does not reduce log disk usage. It merely closes the current file and opens a new one. Disk usage only drops when a cleanup policy actually removes data and the filesystem reclaims those blocks.

Rolling indirectly affects capacity and operations in several ways:

- Creates additional segment and index files, increasing file count and filesystem metadata.
- Creates boundaries allowing retention to delete older segments.
- Creates closed segments so the log cleaner can process them.
- Overly small segments increase index counts, open file handles, and scanning overhead.
- Overly large segments make batch cleanup coarser and increase the data processed in a single pass.

### 3.1. Small segments vs. large segments

| Criterion | Small segments | Large segments |
|---|---|---|
| File count | Many | Few |
| Index and metadata file count | Increases | Relatively lower |
| Roll frequency | Higher | Lower |
| Retention granularity | Finer | Coarser |
| Cleaner unit of work | Smaller, many segments | Larger, fewer segments |
| Potential for clustered I/O bursts | Can increase due to frequent rolls | Can increase when one large segment needs processing |

No single segment size suits every topic. High-throughput topics, low-volume topics, and compacted topics each have different characteristics. Choose thresholds based on traffic, retention, partition count, disk capacity, and cleanup throughput.

### 3.2. Retention deletes by segment

With `cleanup.policy=delete`, Kafka deletes old segments when they satisfy `retention.ms` or `retention.bytes`. Kafka does not routinely excise individual expired records from the middle of an active segment.

As a result:

- Records past retention age can remain until their containing segment becomes eligible for deletion.
- A segment with newer records at its tail may stay retained even though records at the start of the segment are old.
- Segment rolling influences the granularity and timing at which data becomes eligible for deletion.
- `retention.bytes` applies per partition log, not as a single total limit across the whole topic.

Thus, retention is a segment-level storage policy and should not be treated as a promise to delete individual records the instant they expire.

## 4. Log Cleaner and Log Compaction

The log cleaner is a background broker process used to compact logs configured with `cleanup.policy=compact`. Compaction preserves the latest version of records by key within the processed log region, reducing redundant data and supporting restoration of current state.

Example `account-state` topic receiving:

| Offset | Key | Value |
|---:|---|---|
| 0 | `account-1` | `balance=100` |
| 1 | `account-2` | `balance=50` |
| 2 | `account-1` | `balance=130` |
| 3 | `account-1` | `balance=120` |

After compaction, Kafka can discard older versions of `account-1` and keep the latest version `balance=120`, alongside the latest version of `account-2`.

~~~mermaid
flowchart LR
    subgraph BEFORE[Log before compaction]
        A0["0: account-1 = 100"]
        A1["1: account-2 = 50"]
        A2["2: account-1 = 130"]
        A3["3: account-1 = 120"]
        A0 --> A1 --> A2 --> A3
    end
    subgraph AFTER[Remaining records after compaction]
        B1["1: account-2 = 50"]
        B3["3: account-1 = 120"]
        B1 --> B3
    end
    BEFORE -->|Cleaner| AFTER
~~~

Compaction does not turn Kafka into a conventional key-value table. The log preserves the original offsets of surviving records; after older records are removed, offsets can have gaps. Consumers still read by partition offset.

### 4.1. How does the cleaner process logs?

General workflow:

1. The cleaner identifies partitions with `cleanup.policy=compact` and log regions eligible for processing.
2. The cleaner determines the boundary between the clean region and the dirty region.
3. The cleaner builds an offset map from keys to their latest offsets in the region to compact.
4. The cleaner reads closed segments, skipping older records whose keys have newer versions.
5. The cleaner writes compacted segments out to replacement files.
6. Once replacement segments are ready, Kafka swaps out old segments and updates checkpoint state.

The active segment receiving new records is generally not compacted like closed segments. Segment rolling is therefore essential to give the cleaner more processable data.

The cleaner runs in the background and does not necessarily compact immediately after a producer writes a new key. There is lag between when a record is written and when older versions are removed.

### 4.2. Dirty ratio

`min.cleanable.dirty.ratio` controls the ratio of uncompacted log to total examined log required before the cleaner considers the log eligible. A low value can trigger the cleaner more frequently, shortening duplicate lifetime at the cost of higher I/O and CPU. A high value reduces cleanup frequency, allowing older versions to remain on disk longer.

Example topic configuration:

~~~properties
cleanup.policy=compact
min.cleanable.dirty.ratio=0.3
~~~

The value `0.3` is an example for discussion, not a universal optimum. When tuning, observe write rate, key count, dirty log size, and cleaner resources.

### 4.3. Compaction lag

Two time-related configurations:

- `min.compaction.lag.ms`: minimum time a record must remain in the log before it can be compacted. Useful when consumers need a window to observe every intermediate version.
- `max.compaction.lag.ms`: limit on how long an uncompacted record can wait before becoming a cleanup candidate under configured behavior.

These settings do not make the cleaner real-time. The cleaner still needs resources and time to read, build offset maps, and rewrite segments. If the cleaner is overloaded, old data can persist longer than expected.

### 4.4. Tombstones

In a compacted topic, a record with a key and a `null` value is called a tombstone. A tombstone indicates that the key has been logically deleted.

Example:

~~~text
offset=10 key=account-7 value=balance=100
offset=25 key=account-7 value=null
~~~

Once compaction processes the log region, older value versions of `account-7` can be removed. The tombstone is kept for the duration configured by `delete.retention.ms` so consumers have an opportunity to observe the delete signal; after this duration, the cleaner can remove the tombstone as well.

This matters for applications rebuilding state from compacted topics: consumers need the opportunity to read tombstones within the retention window. Do not use a `null` key to represent deletion; a tombstone requires an explicit key and a `null` value.

### 4.5. Which records are retained?

- For the same key, the cleaner retains the latest version in the compacted region.
- Keyless records cannot be deduplicated by key like keyed records.
- Records with distinct keys can all be retained.
- Tombstones are retained temporarily according to `delete.retention.ms`, then can be removed.
- Offsets of surviving records are not renumbered after compaction.

Compaction fits topics representing current state such as configurations, account statuses, or lookup tables. If full business history must be retained for audits or replaying every change, choose an appropriate delete retention or a dedicated historical store.

## 5. Distinguishing `delete`, `compact`, and `compact,delete`

`cleanup.policy` determines how Kafka handles older data:

| Policy | Behavior | Suitable use case |
|---|---|---|
| `delete` | Deletes eligible segments by time/size retention | Event history needing retention over a window |
| `compact` | Retains latest version per key in compacted log | Topics representing current state |
| `compact,delete` | Both compacts by key and enforces retention limits | State topics requiring bounded data age |

For example, an `orders` topic needing seven days of event history can use `delete`. An `account-state` topic keeping the latest state per account key can use `compact`. Do not choose `compact` for event history if business requirements demand keeping every version intact.

## 6. Configuring Segments and Cleaner

### 6.1. Topic-level configuration

Example creating a compacted topic with smaller segments for easier observation in a lab:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic account-state \
  --partitions 3 --replication-factor 1 \
  --config cleanup.policy=compact \
  --config segment.bytes=10485760 \
  --config segment.ms=60000 \
  --config min.cleanable.dirty.ratio=0.3 \
  --config delete.retention.ms=86400000
~~~

In this example:

- `segment.bytes=10485760` equals 10 MiB.
- `segment.ms=60000` sets a one-minute roll threshold.
- `min.cleanable.dirty.ratio=0.3` is an illustrative dirty ratio threshold.
- `delete.retention.ms=86400000` is one day of tombstone retention.
- `replication-factor=1` is only suitable for a single-broker lab with no backup replicas.

Small sizes and short roll times help observe multiple segments faster, but are not recommended production settings.

### 6.2. Broker-level configuration

Some broker settings administrators commonly examine:

~~~properties
# Default segment settings if not overridden by topic.
log.segment.bytes=1073741824
log.roll.ms=604800000
log.roll.jitter.ms=0

# Retention check interval.
log.retention.check.interval.ms=300000

# Cleaner for compacted topics.
log.cleaner.enable=true
log.cleaner.threads=1
log.cleaner.dedupe.buffer.size=134217728
~~~

These values are illustrative configuration examples; cross-check defaults and limits for your exact Kafka version before applying. Not every property needs to be explicitly set in every cluster. Topic configs can override certain broker defaults such as segment size or segment time.

`log.cleaner.threads` controls the number of cleaner threads. Adding threads can increase parallel processing, but also increases CPU, RAM, and disk I/O contention. `log.cleaner.dedupe.buffer.size` is memory used by the deduplication map; if data has a huge number of unique keys, an insufficient buffer can reduce per-pass efficiency.

### 6.3. Viewing effective topic configuration

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name account-state --describe
~~~

Read both topic and broker configurations to understand what values apply. If a topic overrides `segment.bytes`, changing `log.segment.bytes` on the broker will not alter that topic's threshold.

## 7. Estimating Storage Capacity

Required storage depends on ingest rate, retention duration, replication factor, compression, partition distribution, indexes, and workspace needed for cleanup.

### 7.1. Initial estimation formula

Let:

- `R`: post-compression write rate in bytes/second.
- `T`: retention duration in seconds.
- `RF`: replication factor.
- `H`: headroom factor for indexes, metadata, cleaner workspace, and load fluctuations.

Approximate cluster-wide storage for a topic using delete retention:

\[
Storage \approx R \times T \times RF \times (1 + H)
\]

Example topic writing an average of 2 MiB/s, retained for seven days, replication factor three, and 25% headroom:

\[
2 \times 1024^2 \times 604800 \times 3 \times 1.25
\]

The result estimates cluster-wide storage for that topic. When dividing across individual brokers, account for replica placement, partition count, which brokers hold leaders/followers, and actual skew; never assume every broker holds identical disk usage.

This is an initial sizing formula. With multiple topics, calculate each topic and sum them, plus internal topics, metadata, other logs, and operational reserve.

### 7.2. Replication increases physical storage

If a partition has replication factor three, its data is stored on three brokers. Cluster physical storage is therefore larger than the topic's logical size. Raising replication factor improves fault tolerance, but increases disk usage and replication traffic.

### 7.3. Compacted topics have a different storage model

With `cleanup.policy=compact`, steady-state size depends largely on the number of unique keys and the size of each key's latest version, plus:

- Older versions awaiting cleaner processing.
- Tombstones still within their retention window.
- Unclosed active segments.
- Segments being rewritten by the cleaner and space needed during replacement.
- Indexes and metadata for each segment.

Do not size compacted topics solely from the current key set. While the cleaner lags behind, the log can grow significantly larger than the final state dataset.

### 7.4. The cleaner needs spare disk space

During compaction, Kafka reads older segments and writes compacted replacement segments before deleting the old files. During this transition, both old and new data can occupy disk space simultaneously. If a disk is nearly full, the cleaner may lack enough space to finish, causing uncompacted data to keep accumulating.

Therefore, headroom must include peak storage while the cleaner works, not just steady-state usage after cleanup. Avoid setting disk alert thresholds too close to 100%.

## 8. Segment Count and Operational Cost

A rough estimate of segment count:

\[
SegmentCount \approx \frac{RetainedBytesPerPartition}{segment.bytes}
\]

This is only an estimate because the final segment may be partially full, segments can roll by time, and compaction/retention alter segment counts.

With many partitions, segment and index file counts grow proportionally with total partitions on the broker. Too many segments can increase:

- Open files to track and manage.
- Filesystem metadata and directory scan overhead.
- Index file counts and cache overhead.
- Retention checking and cleaner scheduling work.
- Startup, recovery, and log directory verification times in some scenarios.

Conversely, overly large segments slow down incremental cleanup and can increase peak disk usage during compaction. Balance file count, cleanup unit size, and workload traits.

## 9. Observing Storage and Cleaner with Tools

### 9.1. Inspecting topics and partitions

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic account-state
~~~

This command reports partitions, leaders, replicas, and ISR. It does not directly display individual segment sizes, but identifies which brokers host each partition.

### 9.2. Inspecting broker log directories

~~~bash
kafka-log-dirs.sh --bootstrap-server localhost:9092 \
  --describe --broker-list 0
~~~

Substitute broker IDs for your cluster. Output provides log directories, topic-partitions, and log sizes on the broker. Cross-reference with filesystem metrics to pinpoint brokers or volumes growing rapidly.

### 9.3. Inspecting cleanup configurations

~~~bash
kafka-configs.sh --bootstrap-server localhost:9092 \
  --entity-type topics --entity-name account-state --describe
~~~

Verify `cleanup.policy`, `segment.bytes`, `segment.ms`, `min.cleanable.dirty.ratio`, `min.compaction.lag.ms`, `max.compaction.lag.ms`, `delete.retention.ms`, and related retention settings.

### 9.4. Monitoring metrics

Combine JMX/exporters and monitoring systems to track:

- Disk usage and growth rate per broker/log directory.
- Partition count, segment count, and file count in log directories.
- Log cleaner backlog or amount of dirty log awaiting cleanup.
- Cleaner I/O, processing duration, and buffer utilization.
- Broker CPU, heap, garbage collection, and disk latency.
- Under-replicated partitions and replica lag to separate cleanup issues from replication issues.

Exact metric names vary by version and JMX exporter setup. Pull metrics from running brokers and verify MBean/metric mappings before writing fixed alerts.

## 10. Troubleshooting Common Incidents

| Symptom | Possible cause | Verification and resolution |
|---|---|---|
| Disk grows steadily on a `delete` topic | Long retention, segments not eligible yet, slow retention checks, or rising ingest | Check `retention.ms`, `retention.bytes`, segment rolls, and log directories |
| Compacted topic larger than expected | Cleaner backlog, high dirty ratio, high key cardinality, or unexpired tombstones | Check cleaner metrics, compaction lag, dirty log, and key distribution |
| Cleaner uses high CPU/I/O | Too much dirty log, many unique keys, or aggressive cleaner threads | Monitor backlog and disk latency; tune threads/buffers/throttles based on benchmarks |
| Cleaner does not free space | Active segment still open, cleaner has not reached dirty region, or `compact` not enabled | Check `cleanup.policy`, segment rolls, and cleaner status |
| Very high file count | Segments too small, too many partitions, or long retention | Review `segment.bytes`, `segment.ms`, partition count, and filesystem |
| Broker runs out of disk during compaction | Insufficient headroom for replacement segments | Safely reclaim capacity, throttle writes if needed, and check cleaner; never delete log files manually |
| Tombstones vanish before applications observe them | Consumers did not read within `delete.retention.ms` or lag is too large | Tune tombstone retention and ensure consumers catch up within required windows |
| Retention deletes slower than expected | Segments not rolled yet or cleanup check cycle has not run | Check segment age, new traffic, and `log.retention.check.interval.ms` |

Never delete `.log`, `.index`, or `.timeindex` files directly to reclaim disk space. Manual deletion can corrupt logs and metadata managed by the broker. Use retention, reassignment, or supported operational procedures.

## 11. Practical Configuration Selection Workflow

When designing a new topic, proceed in order:

1. **Identify data type:** event history or keyed state. Pick `delete`, `compact`, or `compact,delete` per replay requirements.
2. **Estimate ingest:** measure bytes/second post-compression and peak growth rates.
3. **Choose retention:** determine retention duration and per-partition size limits.
4. **Choose segment settings:** balance `segment.bytes` and `segment.ms` against write rate, partition count, and cleanup latency.
5. **Choose compaction settings:** if using compact, evaluate dirty ratio, min/max compaction lag, tombstone retention, and unique key count.
6. **Account for replication:** multiply logical size by replication factor and distribute across brokers.
7. **Reserve headroom:** account for indexes, cleaner workspace, rebalances/reassignments, and traffic bursts.
8. **Measure in staging:** apply realistic load and observe segment rolls, cleaner throughput, disk usage, and consumer lag.
9. **Configure alerts:** set early alerts on disk utilization, growth rate, cleaner backlog, and replication health.

No single set of segment/cleaner settings fits every topic. Tailor settings to each stream's traits and verify behavior on real brokers before scaling out.

## 12. Hands-On Exercises and Self-Check Questions

### Exercise 1: Observe segment rolling

1. Create topic `segment-lab` with one partition and replication factor one.
2. Set a small `segment.bytes`, such as 1 MiB, in a lab environment.
3. Send enough records for the log to exceed the segment threshold multiple times.
4. Use `kafka-log-dirs.sh` and filesystem inspection to observe log directory size.
5. Explain why segment rolling does not reduce storage immediately.

### Exercise 2: Observe log cleaner

1. Create topic `state-lab` with `cleanup.policy=compact`.
2. Send multiple value versions for the same set of keys.
3. Use keys with different cardinality/spread to compare surviving records after compaction.
4. Observe cleaner metrics and disk usage while the cleaner runs.
5. Explain why disk usage does not drop immediately when a producer writes a new version.

### Exercise 3: Compare `delete` and `compact`

1. Create `events-lab` with `cleanup.policy=delete` and short retention.
2. Create `state-lab` with `cleanup.policy=compact`.
3. Send comparable data to both topics.
4. Track segment counts and sizes across multiple roll/cleanup cycles.
5. Compare which records remain and why the two topics differ in storage usage.

### Self-Check Questions

1. How does a segment differ from a partition?
2. Does segment rolling directly delete data?
3. Why are closed segments important for retention and the log cleaner?
4. Which two roll conditions do `segment.bytes` and `segment.ms` govern?
5. How does `min.cleanable.dirty.ratio` affect cleaner I/O and disk usage?
6. What role do tombstones play in compacted topics?
7. Why does the cleaner need disk headroom while writing replacement segments?
8. How does replication factor affect total cluster physical storage?
9. Why must `retention.bytes` be evaluated per partition?
10. When disk grows steadily, which metrics should be checked before changing configurations?

By understanding segment rolling as the physical boundary of logs, retention as policy-driven segment deletion, and the log cleaner as key-based compaction, operators can forecast capacity, control cleanup I/O, and prevent brokers from exhausting storage.
