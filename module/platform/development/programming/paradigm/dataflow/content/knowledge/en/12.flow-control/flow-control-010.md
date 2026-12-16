# Persistent Buffers, Spill-to-Disk, and Usage Limits in Dataflow

In a dataflow pipeline, producer and consumer speeds rarely stay equal at all times. A producer may emit data in bursts, while a consumer processes slower due to CPU, I/O, external services, or sudden traffic spikes. Buffering helps absorb this mismatch. However, keeping data solely in RAM risks losing data on crash, while letting buffers grow unboundedly risks exhausting memory. That is where **persistent buffers**, **spill-to-disk**, and **usage limits/quotas** come in.

This lesson belongs to the **Flow Control** chapter of the **DATAFLOW_PROGRAMMING** module. We will design multi-tier buffers, distinguish OS page-cache writes from durable acknowledgements, organize on-disk logs/segments, handle recovery and consumption acknowledgements, and enforce capacity limits per workflow, tenant, and system. Examples connect to backpressure, schedulers, distributed processing, Java 17, and Reactive Streams.

## 1. Why does a pipeline need buffers?

A simple pipeline consists of a producer, a queue, and a consumer:

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Buffer"]
    Q --> C["Consumer"]
~~~

A producer might emit 8,000 events/second in a burst while the consumer processes only 5,000 events/second. The buffer holds the difference so the consumer can catch up after the burst ends.

Buffers typically serve multiple goals:

- **Decoupling speeds:** the producer does not wait for the consumer to process every record individually.
- **Absorbing bursts:** holding data temporarily exceeding consumption speed.
- **Throttling:** capping waiting records or bytes to avoid exhausting resources.
- **Recovery:** preserving accepted data across restarts or crashes according to the committed durability level.
- **Isolation:** decoupling producer and consumer across time, processes, or machines.

A useful buffer must answer three questions: where does the data reside, when is the system permitted to acknowledge receipt, and what happens when no space remains?

### 1.1. Buffers do not increase long-term throughput

Suppose a producer emits an average of 6,000 records/second while a consumer processes only 4,000 records/second. Backlog grows at roughly 2,000 records/second. A larger buffer only postpones when it fills; it does not make the consumer process faster.

If load exceeds capacity over an extended period, the system must:
- Increase consumer capacity if possible.
- Slow down or pause the producer.
- Reject new work.
- Downsample or drop data if business rules permit.
- Route backlog to storage with explicit capacity and policies.

**Spill-to-disk extends backlog absorption within bounds—it is not a replacement for backpressure.**

## 2. Distinguishing in-memory queues, spill-to-disk, and persistent buffers

Three related concepts that are not synonymous.

| Mechanism | Where does data live? | On process crash | Primary purpose |
| --- | --- | --- | --- |
| In-memory queue | Process RAM | Unprocessed data is usually lost | Fast exchange between stages |
| Spill-to-disk | RAM combined with on-disk files/segments when needed | Recoverable only if format and state are durably persisted | Reduce RAM pressure, absorb large bursts |
| Persistent buffer/queue | Durable log or storage, often with RAM index/cache | Can recover unacked records per durability contract | Decouple producer/consumer and survive restarts |
| Replicated durable queue | Durable storage across multiple nodes | Can tolerate node failures per configuration | Cluster-level durability and availability |

A spill-to-disk queue may only use temporary files to relieve RAM; if on restart the process does not know which files remain valid or files were not flushed, it is not necessarily a persistent queue.

Conversely, a persistent queue may write every record to a durable log upfront and use RAM as a cache/index. It need not wait for RAM to fill before writing to disk.

### 2.1. Multi-tier buffer architecture

~~~mermaid
flowchart LR
    P["Producer"] --> A["Admission control"]
    A --> M["Memory buffer"]
    M --> C["Consumer"]
    M -->|"reaches spill threshold"| D["Disk segments / durable log"]
    D --> R["Replay / read"]
    R --> C
    C --> K["Ack / checkpoint"]
    K --> G["Segment cleanup"]
~~~

A hybrid design can:
1. Receive a record and check quotas.
2. Assign an ID or sequence number.
3. Write the record to a durable log if zero data loss is required.
4. Keep hot records or an index in RAM.
5. Let the consumer read in contract order.
6. Have the consumer acknowledge processed/committed records.
7. Update checkpoints and delete segments only when no records still need retention.

For systems prioritizing speed and tolerating crash data loss, memory-first with spill near thresholds can work. For critical data, define the durability boundary before replying to the producer that the record is safely accepted.

## 3. Durability: written does not mean durable

When a record is written, it can sit at various layers:

1. Application buffer.
2. Operating system page cache.
3. Storage controller or device cache.
4. Physical storage media.
5. Copies on other nodes if replication is enabled.

A successful file write call does not automatically mean data survives power loss. In Java, `FileChannel.force(true)` asks the OS to flush file updates down to the storage device per the API and platform contract. Ultimate guarantees still depend on the filesystem, device, caches, and hardware configuration.

### 3.1. Common acknowledgement levels

| Level | Condition for returning ACK | Trade-offs |
| --- | --- | --- |
| Enqueued in memory | Record entered RAM | Fast, lost on process crash |
| Written to OS cache | Write call completed into OS layer | Can be lost on power outage |
| Local durable append | Forced/flushed per local storage policy | Increases write latency |
| Replicated durable | Sufficient replicas acknowledged per quorum/policy | Costs network and resources |
| Processed/committed | Consumer completed side effects and committed per contract | Slower, requires sink coordination |

Producer ACK and consumer ACK are two distinct milestones:

- **Producer ACK:** the buffer system accepted the record at the advertised durability level.
- **Consumer ACK:** the record has been processed up to the specified commit boundary.

Never share a single ambiguous ACK signal when the two sides need two different guarantees.

### 3.2. Batch flush

Calling force on every record can incur high I/O overhead. Some systems batch multiple records and force them together:
- Increases write throughput.
- Reduces flush frequency.
- Lengthens the window in which newly written records are not yet forced.
- Must ensure ACK is returned only after the batch reaches the required durability level.

Policies can trigger on bytes, record count, or time—for instance, flush at 1 MiB or after at most 20 ms. These are illustrative values; tune based on latency targets and maximum acceptable loss.

## 4. Durable log and segment structure

A common layout is an **append-only log**: new records are appended sequentially to the end of a file instead of random in-place updates.

~~~mermaid
flowchart LR
    A["Append record 101"] --> S1["Segment 0001"]
    B["Append record 102"] --> S1
    C["Append record 103"] --> S1
    D["Segment full"] --> S2["Segment 0002"]
    S1 --> I["Index / checkpoint"]
    S2 --> I
~~~

A log record may include:
- Payload length.
- Record type or format version.
- Sequence/offset.
- Serialized payload.
- Checksum to detect data corruption.

Example frame layout:

~~~text
+----------------+----------------+------------------+----------------+
| length (4 byte)| sequence (8 B) | payload (N byte) | checksum (4 B) |
+----------------+----------------+------------------+----------------+
~~~

A segment is a file containing many consecutive frames. When a segment hits its size or record limit, the writer opens a new segment. Segments enable:
- Efficient sequential reads.
- Recovery from an offset.
- Bulk deletion once records are acknowledged.
- Scoped compaction and error checking.
- Time- or size-based retention management.

### 4.1. Sequences and offsets

Each record should carry stable identifiers:
- `queueId`: buffer or partition.
- `sequence`/`offset`: position in the log.
- `recordId`: business ID or idempotency key.
- `createdAt`: creation timestamp.
- `schemaVersion`: payload version.
- `checksum`: data integrity verification.

Monotonic offsets within a partition tell the consumer what to read next and where checkpoints have committed. Never assume offsets across two different partitions form a global order.

### 4.2. Checksums and format versions

Checksums detect truncated or corrupted frames. Format versions let readers decode older schemas/formats after new deployments.

When evolving formats:
- Maintain readability of old segments across the retention window.
- Version headers or frames.
- Support migration or compaction if legacy formats cannot remain supported long-term.
- Never reinterpret old bytes without a version marker.

## 5. Spill-to-disk: when and how to write?

Spill-to-disk moves part of the data from RAM to storage when memory buffers hit a threshold. Several strategies exist.

### 5.1. Memory-first with spill at threshold

~~~mermaid
flowchart TD
    I["New record"] --> Q{"RAM below soft limit?"}
    Q -->|"Yes"| M["Place in RAM"]
    Q -->|"No"| D["Write spill segment"]
    M --> C["Consumer"]
    D --> C
~~~

Pros:
- Frequently and quickly consumed records stay in RAM.
- Short bursts are absorbed without touching disk for everything.
- Lower I/O under normal load.

Trade-offs:
- On crash, records still in RAM can be lost.
- Moving between RAM and disk must preserve ordering.
- Must manage segments and cleanup.
- If spilling is slower than the producer, the queue still fills.

### 5.2. Disk-first with memory cache

Records are appended to the durable log first; RAM holds only an index or a handful of records near the head of the queue.

Pros:
- Simpler durability boundary.
- Recovery can replay the log.
- Memory does not grow linearly with backlog.

Trade-offs:
- I/O sits on the primary write path.
- Requires caches/indexes for efficient reads.
- Must design compaction, checkpointing, and segment deletion.

### 5.3. Tiered hybrid

Some systems use:
- RAM for actively processed or newest records.
- SSD/local disk for short-term backlog.
- Brokers or object storage for long-term backlog.
- Databases/data lakes for archiving.

Do not give each tier conflicting ordering rules. If old records live on disk while newer ones sit in RAM, the consumer must know which record comes first. Keep logical global/partition offsets intact and vary only storage placement, never logical sequence.

### 5.4. Do not spill arbitrary records

If a buffer has FIFO semantics, choosing which records to spill must preserve order. For example, if record 100 spilled to disk while record 101 stayed in RAM, reading 101 before 100 violates FIFO.

Options include:
- Spill contiguous segments without reordering.
- Use sequence indexes and merge reads by offset.
- Spill only closed segments while leaving active records undisturbed.
- Explicitly document if the system exposes a priority queue instead of FIFO.

## 6. Usage limits: quotas and watermarks

Buffers require multi-dimensional limits. Setting only a RAM limit is insufficient if spilling can fill the disk.

### 6.1. Types of quotas

| Quota | What it bounds | Reason |
| --- | --- | --- |
| Memory bytes | RAM allocated to records/indexes | Prevent OOM |
| Disk bytes | Total segment storage size | Protect storage |
| Record count | Unprocessed record count | Stop queue bloat from tiny records |
| Max record size | Size of a single payload | Block oversized payloads |
| Per-queue quota | Capacity per queue | Prevent one queue from starving others |
| Per-tenant quota | Capacity per tenant | Isolate load across tenants |
| Global quota | Total resources across node/cluster | Protect the overall system |
| Max age / retention | Age of retained records | Stop stale data from persisting forever |
| In-flight limit | Records actively being processed | Bound concurrent work |

Check both bytes and record count. One million tiny records create heavy index overhead; one giant record can blow memory or serialization limits.

### 6.2. Soft, high, and hard watermarks

A three-threshold policy is easy to operate:

| Threshold | Illustrative value | Behavior |
| --- | ---: | --- |
| Soft watermark | 70% of quota | Alert, throttle, prioritize consumers |
| High watermark | 85% of quota | Pause producers or restrict admission |
| Hard limit | 100% of quota | Refuse additional data per policy |

Percentages are not universal standards; tune them to write speed, reaction latency, reserve space, and SLAs. Waiting until 100% to act can leave zero space for metadata, checkpoints, or cleanup operations.

### 6.3. Per-tenant quotas and fairness

Suppose three tenants share a 100 GB buffer. If tenant A takes 95 GB, tenants B and C may be starved despite normal load.

Allocation strategies:
- Hard quotas per tenant.
- Soft quotas allowing borrowing of idle capacity.
- Reservations for critical workloads.
- Fair scheduling so small-tenant consumers still receive resources.
- Priority- or SLA-based admission control.

Quotas must count total real storage consumed, including payloads, headers, indexes, segment overhead, replication, and temporary copies during compaction.

## 7. Sizing required buffer capacity

Size buffers from arrival rates, processing rates, record sizes, and burst durations to absorb.

Given:
- \(\lambda_p\): producer rate (records/s).
- \(\lambda_c\): consumer rate (records/s).
- \(t\): burst duration or overload period to withstand.
- \(s\): average record size (bytes).

When \(\lambda_p > \lambda_c\), backlog grows roughly as:

\[
B_{\mathrm{records}} = (\lambda_p - \lambda_c)t
\]

Minimum raw payload capacity:

\[
B_{\mathrm{bytes}} = (\lambda_p - \lambda_c)t \cdot s
\]

In practice, multiply by an overhead factor for headers, indexes, alignment, checksums, replication, and safety headroom.

### 7.1. Quick sizing example

Producer emits 5,000 records/s, consumer handles 4,000 records/s, must absorb mismatch for 10 minutes; average record is 2 KiB:

\[
(5000-4000)\times600 = 600{,}000 \text{ records}
\]

\[
600{,}000\times2048
=1{,}228{,}800{,}000 \text{ bytes}
\approx 1.14 \text{ GiB}
\]

This covers raw payloads only. Adding headers, indexes, replication, compaction, and safety reserve requires more capacity. If the producer keeps outpacing the consumer beyond 10 minutes, backlog keeps growing.

### 7.2. Forecasting time to hard limit

Given current backlog \(Q\) bytes, remaining quota \(D\) bytes, write rate \(w\) bytes/s, and consumption rate \(r\) bytes/s, when \(w>r\):

\[
T_{\mathrm{full}} = \frac{D}{w-r}
\]

This assumes steady rates. Real systems should use windowed rates, burst forecasts, free disk space, and cleanup speeds. Act early whenever time-to-hard-limit drops below the time required to shed load or expand storage.

## 8. Backpressure and policies when buffers fill

When a buffer approaches capacity, producers need throttling signals. If producers cannot slow down, the system must choose how to handle new data.

| Policy | Behavior | Appropriate when |
| --- | --- | --- |
| Block producer | Write waits until space opens | Producer can wait without holding dangerous locks/resources |
| Reactive demand | Request more only while capacity remains | Pipeline supports backpressure |
| Pause/flow control | Ask source to pause | Broker or source supports pause |
| Reject | Refuse new records with explicit error/rule | Caller can retry or handle errors |
| Drop newest | Discard incoming record | Telemetry may drop per contract |
| Drop oldest | Delete old record to keep new data | Business explicitly prioritizes freshness |
| Coalesce | Merge updates into latest state | State-snapshot data |
| Spill to durable storage | Route backlog to disk/broker | Quotas and storage can absorb it |

**No single policy fits all data.** For transactions, payments, audits, or control commands, dropping breaks business rules. For continuous telemetry, coalescing or dropping may be acceptable if documented in the contract.

### 8.1. Backpressure with Reactive Streams

Reactive Streams uses demand: subscribers call `request(n)` to ask for at most `n` items. An operator can request more only while slots remain within its memory/disk budget.

~~~text
available = maxInFlight - inFlight

if memoryBelowSoftLimit and diskBelowHighWatermark:
    request(min(available, batchSize))
else:
    stop requesting upstream

onRecordConsumed:
    release slot
    if below resumeWatermark:
        request more
~~~

If upstream does not support backpressure or the source is an uncontrollable callback, the adapter needs a bounded queue and an explicit queue-full policy. Never assume calling `request` automatically throttles every external source.

### 8.2. Hysteresis to avoid rapid toggling

If you pause at 85% quota and resume immediately at 84%, the producer can thrash between pause and resume as load hovers near the threshold.

Use two thresholds:
- Pause above the high watermark, e.g., 85%.
- Resume below the low watermark, e.g., 65%.

The gap creates hysteresis, stabilizing behavior. Exact values depend on response latency and load volatility.

## 9. Policies when disk fills or storage fails

Spill-to-disk introduces an extra failure domain. Scenarios to handle:

- Disk runs out of space.
- Filesystem remounts read-only.
- I/O errors or sudden latency spikes.
- Segment checksum corruption.
- Missing permissions or unmounted volumes.
- File descriptor exhaustion.
- Unable to write checkpoints.
- Compaction temporarily needs extra space while quota is full.

### 9.1. Do not wait for 100% disk usage

Reserve space for:
- Checkpoints and metadata.
- Temporary files during compaction/rotation.
- Operational logs and crash reports.
- Data currently undergoing acknowledgement/cleanup.
- Post-restart recovery.

If a queue consumes the entire volume, the very operations needed to free or recover the queue may fail to write.

### 9.2. When a write fails

The procedure should:
1. Never return producer ACK for a record that did not meet the durability contract.
2. Preserve or roll back admission state appropriately.
3. Emit disk/quota alerts.
4. Pause or reject per policy.
5. Never delete unacknowledged records just to free space, unless the contract permits drops.
6. Resume only once free capacity and health return to safe levels.

If a producer received an ACK before durability succeeded, a subsequent write failure causes silent data loss. Place ACKs strictly at the committed durability boundary.

## 10. Consumer ACK, checkpoints, and segment cleanup

A persistent buffer cannot delete a record simply because the consumer read it from a file. The consumer might crash after reading and before writing results to the sink.

Distinguish:
- **Read position:** consumer fetched the record for processing.
- **Processed position:** processing logic finished.
- **Committed position:** side effects were durably written per contract.
- **Acknowledged position:** buffer may consider the record completed.
- **Reclaimable segment:** every record in the segment is acknowledged and no longer needed for replay.

~~~mermaid
sequenceDiagram
    participant Q as Durable buffer
    participant C as Consumer
    participant S as Sink
    Q->>C: Record offset 120
    C->>S: Write result
    S-->>C: Commit succeeded
    C->>Q: ACK offset 120
    Q->>Q: Update checkpoint
    Q->>Q: Delete segment once all records are acked
~~~

ACKing before sink commit risks losing results on crash. Committing at the sink and crashing before ACK causes replay and potentially duplicate side effects. Pair with idempotency or transactions.

### 10.1. Offset-based checkpoints

In a FIFO partition, the checkpoint can track the highest contiguously committed offset. If offsets 120 and 122 finished while 121 has not, you cannot advance the checkpoint to 122 if strict ordered replay is required. Only once 121 completes can the checkpoint advance past 122.

### 10.2. Segment cleanup and compaction

Delete a segment only when:
- All records in the segment are acknowledged.
- No consumer group still needs to read the segment.
- Checkpoints are durably saved.
- No snapshot/backup or recovery policy still requires that segment.

If a segment contains a mix of acked and unacked records, retain it or compact active records into a new segment. Compaction needs temporary space; include that space in quotas.

## 11. Java 17 example: append-only disk spool with checksums

The code below illustrates the core mechanics of a single-process disk spool file: appending framed records sequentially, forcing the file, and scanning records on startup. It highlights why records need lengths and checksums.

This example is **not a complete production durable queue**: it lacks consumer checkpoints, multi-process locking, segment rotation, compaction, encryption, replication, or sink transactions. Add those before handling critical data.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;
import java.util.zip.CRC32C;

public class DiskSpool implements AutoCloseable {
    private static final int MAX_RECORD_BYTES = 4 * 1024 * 1024;

    record Entry(long offset, byte[] payload, long nextOffset) {}

    private final FileChannel channel;

    public DiskSpool(Path path) throws IOException {
        channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE
        );
        channel.position(channel.size());
    }

    public synchronized long append(byte[] payload) throws IOException {
        if (payload.length > MAX_RECORD_BYTES) {
            throw new IllegalArgumentException("Record too large");
        }

        long offset = channel.size();

        CRC32C crc = new CRC32C();
        crc.update(payload, 0, payload.length);

        ByteBuffer frame = ByteBuffer.allocate(
            Integer.BYTES + payload.length + Integer.BYTES
        );
        frame.putInt(payload.length);
        frame.put(payload);
        frame.putInt((int) crc.getValue());
        frame.flip();

        channel.position(offset);
        while (frame.hasRemaining()) {
            channel.write(frame);
        }

        // Request flush of file contents and metadata per JVM/OS API.
        channel.force(true);
        return offset;
    }

    private static void readFully(
            FileChannel channel, ByteBuffer buffer, long position)
            throws IOException {
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer, position);
            if (count < 0) {
                throw new EOFException("Incomplete frame");
            }
            if (count == 0) {
                continue;
            }
            position += count;
        }
    }

    public synchronized List<Entry> recover() throws IOException {
        List<Entry> entries = new ArrayList<>();
        long offset = 0;
        long size = channel.size();

        while (offset < size) {
            // A truncated header at EOF means an incomplete trailing frame.
            if (size - offset < Integer.BYTES) {
                channel.truncate(offset);
                channel.force(true);
                break;
            }

            ByteBuffer lengthBuffer = ByteBuffer.allocate(Integer.BYTES);
            readFully(channel, lengthBuffer, offset);
            lengthBuffer.flip();
            int length = lengthBuffer.getInt();

            if (length < 0 || length > MAX_RECORD_BYTES) {
                throw new IOException("Invalid record length at " + offset);
            }

            long frameSize = Integer.BYTES + (long) length
                + Integer.BYTES;

            // Partially written trailing frame: truncate incomplete tail.
            if (size - offset < frameSize) {
                channel.truncate(offset);
                channel.force(true);
                break;
            }

            ByteBuffer payloadBuffer = ByteBuffer.allocate(length);
            readFully(channel, payloadBuffer, offset + Integer.BYTES);
            byte[] payload = payloadBuffer.array();

            ByteBuffer crcBuffer = ByteBuffer.allocate(Integer.BYTES);
            readFully(
                channel, crcBuffer, offset + Integer.BYTES + length
            );
            crcBuffer.flip();
            int storedCrc = crcBuffer.getInt();

            CRC32C crc = new CRC32C();
            crc.update(payload, 0, payload.length);
            if ((int) crc.getValue() != storedCrc) {
                throw new IOException("Checksum mismatch at " + offset);
            }

            long nextOffset = offset + frameSize;
            entries.add(new Entry(offset, payload, nextOffset));
            offset = nextOffset;
        }

        channel.position(channel.size());
        return entries;
    }

    @Override
    public synchronized void close() throws IOException {
        channel.close();
    }

    public static void main(String[] args) throws Exception {
        Path path = Path.of("spool.log");

        try (DiskSpool spool = new DiskSpool(path)) {
            spool.append("event-A".getBytes(StandardCharsets.UTF_8));
            spool.append("event-B".getBytes(StandardCharsets.UTF_8));

            for (Entry entry : spool.recover()) {
                String value = new String(
                    entry.payload(), StandardCharsets.UTF_8
                );
                System.out.println(entry.offset() + ": " + value);
            }
        }
    }
}
~~~

Illustrative output:

~~~text
0: event-A
15: event-B
~~~

Exact offsets depend on frame size: 4-byte length + payload + 4-byte checksum. `recover` scans sequentially, validates length and checksum, and truncates an incomplete trailing frame. If a complete frame has a mismatched checksum, the code throws an error instead of silently skipping mid-log corruption.

### 11.1. Additions needed for production

- Persist ACK checkpoints durably and replay only unacknowledged records.
- Include sequence/record IDs and idempotency.
- Implement segment rotation and total disk usage bounds.
- Enforce access control, encryption, and retention.
- Define file locking if multiple processes may open the file.
- Guard recovery against huge files or malformed metadata.
- Establish backup/replication strategies and test filesystem/device behavior.
- Handle force/close errors and partial write failures.
- Use transactions/outboxes if records represent business mutations committed alongside a database.

This code illustrates single-file append/recovery. It does not provide exactly-once consumer guarantees or handle ACKs.

## 12. Security, retention, and sensitive data

On-disk buffers persist real data, often longer than it ever stays in RAM. Therefore, ensure:
- File and directory permissions scoped to the service account.
- Encryption at rest if required by data classification or policy.
- Never dump secrets/tokens into payload logs or diagnostics.
- Define retention/TTL and delete segments per policy.
- Handle secure deletion within filesystem/storage capabilities; unlinking a filename does not necessarily overwrite all physical copies.
- Enforce per-tenant quotas and access controls.
- Never leave spool files lingering indefinitely after a workflow is cancelled.
- Control backups/snapshots since they can retain data after source segments are deleted.

If payloads contain personal data, document who can read it, retention duration, purpose, and deletion request handling per policy.

## 13. Reference configuration for a multi-tier buffer

Illustrative configuration example:

~~~yaml
buffer:
  mode: hybrid
  ordering: fifo
  memory:
    softLimitBytes: 268435456       # 256 MiB
    hardLimitBytes: 536870912       # 512 MiB
  disk:
    directory: /var/lib/dataflow/spool
    segmentBytes: 67108864          # 64 MiB
    quotaBytes: 10737418240         # 10 GiB
    reserveBytes: 1073741824        # 1 GiB
    forcePolicy: batch
    flushIntervalMs: 20
  admission:
    softWatermarkPercent: 70
    pauseWatermarkPercent: 85
    resumeWatermarkPercent: 65
    hardLimitAction: reject
  limits:
    maxRecordBytes: 4194304         # 4 MiB
    maxRecords: 500000
    maxInFlight: 128
    maxAgeSeconds: 86400
  recovery:
    replayUnacked: true
    checksum: CRC32C
    checkpointIntervalRecords: 100
~~~

Field names and numbers are design examples, not a standard framework schema. When implementing, clarify:
- Does the quota cover temporary files and compaction?
- Are hard limits enforced before or after serialization?
- Does `maxAgeSeconds` delete unacknowledged records, or only terminal ones?
- How many duplicate replays can `checkpointIntervalRecords` allow at most?
- How does batch flushing bound ACK latency?
- When free disk drops below reserve, does the queue pause or reject?

In particular, never auto-delete unacknowledged records solely due to TTL expiration if business rules require complete processing. TTL and retention must align with business contracts.

## 14. Operational observability and alerting

Recommended metrics:

| Metric | Meaning |
| --- | --- |
| `buffer_memory_bytes` | RAM used by buffer/index |
| `buffer_disk_bytes` | Disk space consumed by the queue |
| `buffer_records_pending` | Number of unacknowledged records |
| `buffer_oldest_record_age_seconds` | Age of the oldest unprocessed record |
| `spill_bytes_total` | Total spilled bytes |
| `spill_write_latency_seconds` | Spill write latency |
| `durable_flush_latency_seconds` | Force/flush latency |
| `buffer_quota_utilization` | Fraction of quota in use |
| `buffer_rejected_total` | Rejected records |
| `producer_blocked_seconds` | Time producers spent blocked |
| `consumer_lag_records` | Record backlog |
| `recovery_replayed_total` | Records replayed after restart |
| `checksum_failure_total` | Data integrity error count |
| `disk_free_bytes` | Remaining free disk space |

Do not base alerts solely on disk percentage:
- Queue utilization high and steadily climbing.
- Oldest record age exceeding SLA.
- Free disk dropping rapidly.
- Consumer rate persistently below producer rate.
- Rising flush latency or I/O errors.
- Spill bytes rising while backlog does not shrink.
- Abnormal recovery replays or checksum failures.
- One tenant repeatedly hitting quotas.

Avoid high-cardinality `recordId`, `workflowId`, or `tenantId` labels in metrics. Use traces and structured logs to investigate individual records.

## 15. Testing buffers and failure scenarios

A persistent buffer must be tested under both normal load and process/storage failures.

| Scenario | What to verify |
| --- | --- |
| Short producer burst | RAM hits threshold, spilling triggers, consumer catches up |
| Producer sustainably faster than consumer | Backpressure/admission triggers before hard limit |
| Process crash after append, before producer ACK | Recovery preserves record per durability contract |
| Consumer crash after read, before sink commit | Record replays; side effects are neither lost nor duplicated out of policy |
| Sink commits but buffer ACK not written | Replay occurs; idempotency handles duplicates |
| Disk full | Producer never receives ACK for non-durable records |
| Truncated trailing frame | Recovery handles incomplete tail per policy |
| Mid-segment checksum mismatch | Signals error/quarantine, never silently skips |
| Compaction needs temporary space | Sufficient reserve exists, cleanup does not deadlock itself |
| Tenant A exceeds quota | Other tenants retain resources per policy |
| Consumer pauses | Buffer hits watermark and upstream throttles |
| Restart with multiple segments | Ordering, offsets, and checkpoints recover accurately |
| Workflow cancellation | Records/tasks retained or cleaned up per retention contract |

### 15.1. Crash testing at critical boundaries

Simulate crashes at these moments:
1. After serialization, before append.
2. Mid-way through writing a frame.
3. After append, before force.
4. After force, before producer ACK.
5. After consumer read, before sink commit.
6. After sink commit, before consumer ACK.
7. After checkpoint, before segment deletion.

Each point must have an explicit expected outcome: loss, replay, controlled duplicate, or committed success. Durability cannot be evaluated merely by restarting after a clean write.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating spill-to-disk as a persistent queue | Data loss on crash or unclear replay files | Define format, checkpoints, recovery, and durability |
| Letting buffers grow unboundedly | OOM or disk full | Quotas, watermarks, and admission control |
| Bounding only RAM | Disk fills up | Global disk quotas and reserves |
| ACKing on RAM insertion while promising durability | Data loss on crash | ACK only after advertised durability level |
| Consumer ACK before sink commit | Lost side effects | ACK after commit or use proper transactions |
| Deleting segments merely because they were read | Loss of uncommitted records | Clean up by committed offset |
| Spilling arbitrary records breaking FIFO | Consumer sees wrong order | Segment/offset order and resequencing |
| Setting only a 100% hard limit | No room left for cleanup/checkpoints | Soft/high watermarks and disk reserve |
| Infinite retries when disk is full | Amplifies load and log spam | Backoff retries, pause/reject |
| Thinking buffers fix sustained overload | Backlog keeps growing | Raise consumer capacity or throttle admission |
| Using TTL to expire unacked records | Lost business data | Separate retention from pending record expiry |
| Skipping checksums | Silent data corruption | Frame checksums and recovery validation |
| One shared quota without fairness | One tenant monopolizes storage | Per-tenant quotas and fair scheduling |

## 17. Self-practice exercises

**Exercise 1 — Calculate backlog.**

A producer emits 7,000 records/s; a consumer processes 5,500 records/s. If the mismatch lasts 8 minutes, how many records does the backlog grow by?

*Hint:* \((7000-5500)\times480=720,000\) records.

**Exercise 2 — Calculate disk quota.**

Expected backlog is 720,000 records with an average size of 1.5 KiB. How much raw payload storage is needed? Why must the actual quota be larger?

*Hint:* \(720,000\times1,536=1,105,920,000\) bytes, roughly 1.03 GiB. Add headers, indexes, segment overhead, replication, and reserve.

**Exercise 3 — Producer ACK.**

A queue appends a record into OS page cache and returns ACK. Later the machine loses power and the record vanishes. What was wrong with the ACK contract?

*Hint:* The ACK implied stronger durability than actually achieved. Force/replicate before ACK or explicitly document data-loss exposure.

**Exercise 4 — Spill and FIFO.**

Record 10 spilled to disk; record 11 remains in RAM. Why must the consumer not read 11 before 10?

*Hint:* Under a FIFO contract, changing storage tiers must not alter logical order. Use offsets and a resequencer.

**Exercise 5 — Disk full.**

Disk quota hit its hard limit, yet the producer keeps sending records. Name two appropriate policies and conditions for choosing each.

*Hint:* Pause/block if the source supports it and can wait; reject if the caller can retry. Drop only when business contracts allow data loss.

**Exercise 6 — Consumer ACK.**

A consumer reads a record, commits to the database, and crashes before ACKing. What can happen after recovery?

*Hint:* The record replays; the database may receive duplicate side effects. Use idempotency keys or appropriate transactions/outboxes.

**Exercise 7 — Buffer not shrinking.**

Disk usage grows continuously even though spilling works properly. Which metrics help diagnose the cause?

*Hint:* Producer/consumer rates, pending records, oldest age, quota utilization, spill bytes, flush latency, consumer lag, and non-reclaimable segments.

## Conclusion

**Persistent buffers** survive restarts under a durability contract; **spill-to-disk** moves backlog out of RAM to absorb larger bursts; **usage limits** cap RAM, disk, record counts, payload sizes, data age, and per-tenant resources. All three must coordinate with admission control, backpressure, and buffer-full policies.

A reliable design explicitly defines producer ACK and consumer ACK boundaries, log/segment structure, checksums, checkpoints, recovery, idempotency, and data-deletion rules. Buffers absorb mismatches only for finite intervals. If producers sustainably outpace consumers, the system must still shed load, scale capacity, or reject work before hitting hard limits.
