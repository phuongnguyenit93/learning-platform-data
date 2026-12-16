# Choosing Between Per-Record, Per-Batch, and Periodic Synchronization

## 1. Why Choose a Synchronization Frequency?

When writing data to a file, an application can typically finish many `write()` calls before asking the operating system to synchronize the data to the storage device. Synchronization commands like `FileChannel.force()` carry their own I/O overhead and latency. Calling it after every record shrinks the window of data not yet requested to be persisted, but can sharply reduce throughput.

A log writing several thousand records per second would trigger thousands of `force()` calls if syncing every single record. Batching multiple records and forcing once shares the synchronization cost across the whole group. In return, records in that group are not confirmed durable until that `force()` call completes.

Three common policies are:

- **Per-record sync:** write one record, `force()`, and only then confirm the record is committed.
- **Per-batch sync (batch/group commit):** write a group of records or byte threshold, `force()` once, and then confirm the entire batch.
- **Periodic sync:** write continuously and `force()` on a fixed time interval; newly written records remain pending synchronization between consecutive `force()` calls.

No single policy fits every workload. The choice must balance three factors:

1. Maximum data loss acceptable to the business.
2. Latency from write to commit confirmation.
3. Throughput and device I/O cost.

## 2. Distinguishing Written, Visible, and Durably Committed

A `write()` call returning normally indicates only that the channel accepted the data per the API contract. When using `BufferedOutputStream` or `BufferedWriter`, data may remain in Java buffers until `flush()` or `close()`.

Once data is pushed down to the operating system, other readers on a local file system can observe the new data. However, the data may still reside in the page cache or device cache.

Therefore, a repository should define distinct states:

| State | Meaning |
| --- | --- |
| Accepted | Application has received the write request |
| Written | Bytes written through the channel, not necessarily forced yet |
| Visible | Readers can observe the data per the system's protocol |
| Durable | Required `force`/`sync` completed per platform contract |
| Committed | Application allows callers to rely on the record per published policy |

An application may acknowledge `Accepted` immediately upon enqueuing a request, yet acknowledge `Durable` only after `force()` succeeds. Avoid using a single boolean `success` if callers need to distinguish these two milestones.

For instance, when an API returns "saved successfully," callers may infer the data will survive a crash. If the system only enqueued the record or wrote it to the page cache, that message promises a stronger guarantee than reality provides.

## 3. Synchronization Levels in Java

Commonly used APIs:

| API | How It Works | Scope |
| --- | --- | --- |
| `BufferedWriter.flush()` | Pushes characters out of writer buffer | Does not request physical sync |
| `BufferedOutputStream.flush()` | Pushes bytes out of stream buffer | Does not request physical sync |
| `FileChannel.force(false)` | Requests syncing modified file content | Suitable when file metadata does not need its own sync request |
| `FileChannel.force(true)` | Requests syncing modified file content and metadata | Used when file metadata is also part of the durability contract |
| `FileDescriptor.sync()` | Requests syncing modified data and metadata of the file descriptor | Used with `FileDescriptor`-based streams |
| `StandardOpenOption.DSYNC` | Requests content sync on updates | Syncs on every write update |
| `StandardOpenOption.SYNC` | Requests content and metadata sync on updates | Syncs on every write update |

`flush()` and `close()` do not replace `force()` or `sync()`. When using `FileChannel` directly, typically select `force(false)` or `force(true)` based on specific requirements. `force(false)` only requests syncing content; metadata such as file size may not be synced by the same request. For an append log, file size determines the EOF position and is part of recoverability, so the examples below use `force(true)`. `force(false)` fits better when metadata is outside the commit contract, such as writing into a pre-allocated file region. Creating directory entries remains a separate issue.

`DSYNC` and `SYNC` are channel open options. They request synchronous behavior on every update operation, which helps when continuous synchronization is desired. However, they can make each `write()` significantly more expensive. They also do not turn a record spanning multiple `write()` calls into an atomic transaction.

## 4. Policy 1: Per-Record Synchronization

Under this policy, the application writes a complete record and calls `force()` before confirming that the record is durable.

~~~text
Write record A
    |
    v
force()
    |
    v
Acknowledge A is durable
    |
    v
Write record B
    |
    v
force()
    |
    v
Acknowledge B is durable
~~~

Example appending a framed record using `FileChannel`:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void appendAndForce(
        FileChannel channel,
        byte[] encodedRecord) throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            throw new IOException("No progress when writing record");
        }
    }

    // Appending changes both log content and file size.
    channel.force(true);
}
~~~

This snippet assumes the channel was opened with `CREATE`, `WRITE`, and `APPEND`, and there is either a single writer or writers coordinated by a locking protocol. `encodedRecord` must already include full header, length, payload, and checksum if required by the format.

`force(true)` requests synchronizing log file metadata alongside content. If this is the initial file creation, the filename entry in the parent directory remains separate metadata; strict durability requirements across power loss require considering platform-appropriate directory synchronization.

The caller must confirm the record reached the chosen durability level only after `appendAndForce()` returns normally. If `force()` throws `IOException`, actual state may be undetermined: part or all of the data may have reached the device without a success confirmation. Do not automatically re-write the same record without deduplication IDs or a recovery check.

### Advantages

- Smallest unforced data window.
- Simple commit definition: `force()` for the record completed.
- Easy to identify which records were acknowledged to callers.
- Suits data where losing a single acknowledged record has severe impact.

### Limitations

- Every record incurs an additional sync operation.
- Throughput may be bottlenecked by device `force` latency.
- Increases synchronous I/O count and can raise p95/p99 latency.
- Under heavy load, many small `force()` calls may miss system I/O coalescing benefits.

This policy typically fits low-volume critical transactions, internal payment confirmations, or logs requiring per-event persistence before replying. Benchmark thoroughly because `force` latency varies widely across devices.

## 5. Policy 2: Per-Batch or Per-Block Synchronization

Instead of forcing after every record, the application groups multiple records into a batch. A batch can close when reaching any threshold:

- Record count reaches N.
- Total size reaches B bytes.
- Wait time reaches T.
- Caller requests an immediate flush/commit.
- Application prepares to close or rotate segments.

~~~text
Record 1 ---+
Record 2    |
Record 3    +--> Write batch --> force() --> Acknowledge entire batch
Record 4    |
Record 5 ---+
~~~

Example writing a group of records followed by a single `force()`:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.List;

static void appendBatchAndForce(
        FileChannel channel,
        List<byte[]> encodedRecords) throws IOException {

    for (byte[] encodedRecord : encodedRecords) {
        ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("No progress when writing batch");
            }
        }
    }

    // One force covers preceding updates written through the channel.
    // Syncs log content and metadata after writing the entire batch.
    channel.force(true);
}
~~~

Confirm durability for the entire batch only after `force()` returns normally. If `force()` fails, never individually confirm records in the batch simply because earlier `write()` calls returned. During recovery, scan framing/checksums to find the last valid record and reconcile against persisted commit state.

### Choosing Batch Thresholds

Do not rely solely on record count. Payload sizes can vary dramatically. For example, 100 tiny records might total a few kilobytes, whereas 100 large records could consume hundreds of megabytes.

You can configure all three limits together:

- `MAX_RECORDS`: maximum records per batch.
- `MAX_BYTES`: maximum total bytes.
- `MAX_WAIT`: maximum wait time from the first record in the batch.

Upon hitting any limit, the writer seals the batch and calls `force()`. Combining size limits with wait timeouts avoids stalling batches indefinitely under low traffic.

### Advantages

- A single `force()` can confirm many records.
- Boosts throughput on workloads with many small writes.
- Bounds I/O size and latency through batch thresholds.
- Easy to implement group commit with a single writer.

### Limitations

- The first record in a batch waits for subsequent records or the timeout.
- If a failure occurs before `force()`, the entire unconfirmed batch may be lost.
- Requires queue management, backpressure, and memory budgeting for batches.
- A failure mid-batch can leave an incomplete trailing record.

## 6. Group Commit and Multi-Caller Acknowledgements

Group commit lets multiple write requests share a single synchronization call. Each caller can receive a distinct sequence number. The writer writes records sequentially, calls `force()` once, and marks all sequences up to that boundary as durable.

~~~text
Caller A --> seq 101 --+
Caller B --> seq 102   |
Caller C --> seq 103   +--> Single writer --> force()
Caller D --> seq 104   |                       |
Caller E --> seq 105 --+                       v
                                       durableSequence = 105
                                       complete futures 101..105
~~~

Two sequences can be maintained:

- `appendedSequence`: the last sequence written through the channel.
- `durableSequence`: the last sequence included in a successful batch `force()`.

A critical invariant is that `durableSequence` must never exceed `appendedSequence`. Only requests with sequences less than or equal to `durableSequence` are confirmed durable.

An API can return a receipt:

~~~java
import java.util.concurrent.CompletionStage;

final class AppendReceipt {
    private final long sequence;
    private final CompletionStage<Void> durable;

    AppendReceipt(long sequence, CompletionStage<Void> durable) {
        this.sequence = sequence;
        this.durable = durable;
    }

    long getSequence() {
        return sequence;
    }

    CompletionStage<Void> durable() {
        return durable;
    }
}
~~~

Callers know the request was accepted and can track when it becomes durable. If the application must reply immediately on enqueue, name that state `accepted` or `queued`—never `durable`.

When a `force()` succeeds, the writer completes the futures belonging to that batch. When `force()` fails, waiting futures must fail exceptionally or transition to an undetermined recovery state; never leave them hanging indefinitely.

## 7. Policy 3: Periodic Time-Based Synchronization

Under this policy, the writer writes continuously but calls `force()` only on a periodic schedule, such as every 100 ms, 500 ms, or 1 second.

~~~text
Write A --- Write B --- Write C --- force()
                                      |
Write D --- Write E --- Write F --- force()
                                      |
Write G --- Write H --- Write I --- force()
~~~

A single-threaded writer loop can implement the idea as follows:

~~~text
pending = list of records written but not yet forced
deadline = timestamp of next force

while application is running:
    wait for new record up to deadline
    if record received:
        write complete record to channel
        add receipt to pending

    if deadline reached or pending hits threshold:
        channel.force(true) // log content and metadata
        if succeeded:
            mark all receipts in pending as durable
            clear pending
        if failed:
            fail pending receipts and stop accepting new writes
        schedule next deadline
~~~

Using a single writer loop ensures writes, `force()`, and `durableSequence` updates execute in the exact same order. Avoid having a scheduler force a channel concurrently with another writer without an explicit synchronization protocol.

If using `ScheduledExecutorService`, both write tasks and force tasks can run on the same single-threaded executor. That way, a force task orders strictly behind write tasks submitted before it. Handle queue overload, I/O errors, and shutdown cleanly so the final batch is never dropped.

### Intervals Are Not Hard Guarantees

A 500 ms interval does not mean every record is guaranteed to be forced within 500 ms. Threads can be delayed, executors can build up backlogs, `force()` itself can take longer, or the OS may be under heavy load.

Actual elapsed time between successful `force()` calls can exceed the configured interval. Thus, the period is an operational target bounding the loss window under normal conditions, not a hard ceiling when the system is overloaded or hardware fails.

### Caller Acknowledgement in Periodic Mode

Two contracts are common:

1. **ACK on write:** callers receive an early response after writing finishes. Callers must understand the data still awaits `force` and may be lost if a failure strikes.
2. **ACK on force:** callers receive a future/receipt right away, but consider the operation succeeded only when the future completes after the next `force`.

The second contract preserves "save succeeded means durable," at the cost of response latency tied to the interval. The first reduces latency but requires callers to tolerate pending durability states.

## 8. Comparing the Three Policies

| Criterion | Per-Record | Per-Batch/Block | Periodic |
| --- | --- | --- | --- |
| `force` frequency | Nearly equal to record count | Once per batch | Roughly once per interval when data exists |
| Commit latency | Low if `force` is fast, I/O-bound | Waits for full batch or timeout | Waits until next `force` |
| Throughput | Can be low for many small records | Usually strong under high load | Strong if many writes coalesce |
| Unforced loss window | Smallest | At most one pending batch | Roughly interval plus execution latency |
| Pending memory | Low | Must hold batch | Must hold records over interval |
| Complexity | Low | Medium | Medium to high |
| Best suited for | Low volume, every record critical | High load, clear batches | Continuous workloads accepting time-based RPO |

In practice, many systems combine batching and intervals: force when reaching N records, B bytes, or T elapsed time—whichever comes first. This is usually easier to keep bounded than relying on a single threshold alone.

## 9. Cost Model and Latency Impact

Suppose:

- λ is the write rate, in records per second.
- N is the maximum records per batch.
- T is the force interval, in seconds.
- L is the average latency of a single `force` call.
- R is the average size of a record.

With per-record forcing, the `force` rate is approximately λ calls per second under continuous load.

With a fixed batch of N records, the `force` rate is approximately λ/N calls per second if batches stay full.

With periodic interval T, the maximum scheduled `force` rate is roughly 1/T calls per second when data is continuously pending; if no new data arrives, forcing can be skipped.

This is an approximate model. Operating system behavior, hardware, data size, caches, load levels, and actual `force` duration can alter real results.

### Batch Latency

If records arrive steadily and batches hold N records, the first record waits close to N/λ seconds for the batch to fill, plus `force` latency. The final record waits much less. At low traffic rates, batches may wait until the timeout expires.

### Periodic Latency

With interval T, a record arriving right after a `force` can wait nearly T seconds under normal conditions, plus `force` latency and queue delay. If the executor backs up, wait times grow longer.

### Throughput

A single `force` carries relatively high fixed overhead compared to a small write. Grouping records amortizes that overhead across many records. However, overly large batches increase latency, memory pressure, and unacknowledged data volume.

Measure at least throughput, p50/p95/p99 commit latency, and bytes awaiting `force`. Never measure only `write()` duration, as that omits the most expensive synchronization phase.

## 10. Choosing Thresholds by RPO and SLA

RPO (Recovery Point Objective) is the maximum amount of data a business tolerates losing measured in time. If forcing only every T seconds, unforced data roughly spans an interval near T under normal conditions.

However, actual RPO can exceed T due to:

- Delayed scheduler or writer threads.
- Overloaded write queues.
- A slow `force` call.
- Device or file system errors.
- Application accepting new writes while the previous `force` is still running.

If required RPO is very tight, per-record forcing or very short batches may be needed. If data can be regenerated, longer intervals may make sense.

Also distinguish local-file RPO from backup/replication RPO. Calling `force` on a single device does not create an independent copy; if the device fails completely, data can still be lost. Backups and replication need separate policies.

## 11. Handling `force` Failures

A `force()` call throwing `IOException` means the application received no confirmation of successful synchronization. You cannot conclude with certainty that zero bytes reached the device; part or all of the data may already exist on storage.

Safe rules:

1. Never mark the pending batch as durable.
2. Stop or pause accepting new writes per error policy.
3. Log the cause, sequence range, file path, and byte count written.
4. During recovery, scan framing and checksums to locate the last valid record.
5. Reconcile committed sequences against written sequences.
6. Retry only with idempotency keys or deduplication mechanisms.

If `write()` fails mid-record, the file may end with an incomplete header or payload. On startup, the reader must detect incomplete records instead of reading them as valid entries.

If `force()` fails after all records were written, a subsequent `force()` attempt might succeed, but it must be coordinated and logged. Never send a durable ACK before a retry succeeds.

## 12. Crash Recovery with Batch and Periodic Modes

An append-only log should frame every record, for example:

~~~text
+--------+---------+----------+----------+----------+
| Magic  | Version | Sequence | Length   | Payload  |
+--------+---------+----------+----------+----------+
| Checksum                                          |
+---------------------------------------------------+
~~~

On startup:

1. Read header and verify `magic`/`version`.
2. Check that `length` is non-negative and within configured limits.
3. Read full payload and checksum.
4. Recompute checksum.
5. Accept valid records and advance sequence.
6. Stop at any truncated record or checksum mismatch.
7. Apply policy: truncate corrupt tail, quarantine damaged region for investigation, or restore from backup.

If a checkpoint file stores `durableSequence`, that checkpoint must itself be persisted durably via an appropriate protocol. Never update a sequence only in memory and assume it survives a crash.

A solid design ensures recovery can identify precisely which records were accepted and which need retrying. Sequence numbers and idempotency keys prevent duplicate processing when callers do not know whether their last request was forced.

## 13. Coordinating Multiple Writers

If multiple threads write to one `FileChannel`, the order of `write` and `force` calls must be defined. If multiple processes append to one file, inter-process locking or a single writer process is required.

A common architecture is:

~~~text
Thread A ----+
Thread B ----+--> Queue --> Single writer --> FileChannel
Thread C ----+                    |
                                  +--> Batch builder
                                  |
                                  +--> force()
                                  |
                                  +--> Complete durable receipts
~~~

A single writer helps:

- Establish strict record ordering.
- Build consistent batches.
- Know precisely which sequences were forced.
- Prevent two threads from mutating pending state concurrently.
- Simplify error handling and shutdown.

If using `FileLock`, every process must obey the same locking convention. `FileLock` does not protect against external programs ignoring locks, does not replace in-memory thread synchronization, and does not sync data to devices.

## 14. Clean Shutdown and Forcing the Final Batch

During normal shutdown, never abandon records waiting for `force`.

A proper shutdown sequence should be:

1. Stop accepting new write requests.
2. Wait for accepted requests to finish `write()`.
3. `force()` the final batch if any pending data remains.
4. Complete or fail any waiting receipts.
5. Close the `FileChannel`.
6. Stop the writer thread and release locks.

If forcing the final batch fails, shutdown must report the error or record necessary recovery state. Never silently close the channel and report success.

Shutdown hooks offer no guarantee against power loss or `kill -9`; the OS may give the application no chance to run hooks. Periodic/batch policies must be designed to withstand sudden process termination.

## 15. Policy Configuration Example

Synchronization policies can be modeled via configuration:

~~~java
enum SyncMode {
    PER_RECORD,
    PER_BATCH,
    PERIODIC
}

final class SyncPolicy {
    private final SyncMode mode;
    private final int maxRecords;
    private final long maxBytes;
    private final long intervalMillis;

    SyncPolicy(SyncMode mode, int maxRecords, long maxBytes, long intervalMillis) {
        if (maxRecords < 1) {
            throw new IllegalArgumentException("maxRecords must be >= 1");
        }
        if (maxBytes < 1) {
            throw new IllegalArgumentException("maxBytes must be >= 1");
        }
        if (intervalMillis < 1) {
            throw new IllegalArgumentException("intervalMillis must be >= 1");
        }

        this.mode = mode;
        this.maxRecords = maxRecords;
        this.maxBytes = maxBytes;
        this.intervalMillis = intervalMillis;
    }
}
~~~

Example configurations:

~~~java
SyncPolicy critical = new SyncPolicy(
        SyncMode.PER_RECORD, 1, 64 * 1024, 1);

SyncPolicy highThroughput = new SyncPolicy(
        SyncMode.PER_BATCH, 500, 4 * 1024 * 1024, 100);

SyncPolicy steadyLog = new SyncPolicy(
        SyncMode.PERIODIC, 1000, 8 * 1024 * 1024, 500);
~~~

These numbers are starting points for experimentation. With `PER_RECORD`, `maxRecords` and interval cease to be primary triggers. With `PER_BATCH`, force upon hitting `maxRecords`, `maxBytes`, or timeout. With `PERIODIC`, force at deadlines and optionally include a `maxBytes` cap to avoid oversized batches.

In real systems, validate configuration against memory bounds, throughput, and RPO. Do not permit overly long intervals or huge `maxBytes` without operational alerts.

## 16. Observability and Metrics

To verify the policy is behaving properly, monitor:

| Metric | Meaning |
| --- | --- |
| `append_records_total` | Total records written through channel |
| `force_calls_total` | Total `force` calls invoked |
| `force_errors_total` | Number of failed `force` calls |
| `force_duration_ms` | Latency of each `force` call |
| `pending_records` | Records awaiting `force` |
| `pending_bytes` | Bytes awaiting `force` |
| `oldest_pending_age_ms` | Age of the oldest waiting record |
| `durable_sequence` | Last sequence forced |
| `appended_sequence` | Last sequence written |
| `commit_latency_ms` | Time from enqueue to durable |
| `batch_records` | Record count per batch |
| `batch_bytes` | Byte size per batch |

Recommended alerts:

- `oldest_pending_age_ms` exceeds SLA threshold.
- `pending_bytes` grows continuously.
- `force_errors_total` increases.
- `durable_sequence` stalls while `appended_sequence` continues climbing.
- `force_duration_ms` spikes sharply.
- Write queue exceeds capacity limits.

When queues saturate, apply backpressure: block callers, reject new requests, or throttle ingestion. Continuing to accept unbounded writes while `force` slows down can grow the heap until out-of-memory failures occur.

## 17. Testing Synchronization Policies

| Scenario | What to Verify |
| --- | --- |
| Force after every record | Caller receives durable only after `force` succeeds |
| Batch reaches record count | Single `force` accurately confirms entire batch |
| Batch reaches byte cap | Memory ceiling respected and `force` runs at boundary |
| Partial batch hits timeout | Batch is still forced |
| Delayed periodic writer | Pending age measured and ACKs are not sent prematurely |
| `force` throws `IOException` | Pending receipts fail or move to undetermined state |
| Partial write or mid-record error | Recovery detects incomplete trailing record |
| Crash before `force` | Records not ACKed durable may be lost |
| Crash after `force` | Committed data verified after restart |
| Shutdown with pending data | Final batch forced before closing |
| Saturated queue | Backpressure keeps memory bounded |
| Multiple writers/processes | Ordering and locking verified |

Killing a process tests recovery only from process crashes. It does not prove power-loss durability because kernel and device caches may remain active. Testing power loss requires dedicated environments, VMs, or test hardware with suitable fault injection.

## 18. Selecting by Workload

| Workload | Initial Policy | Rationale |
| --- | --- | --- |
| Low-volume critical transactions | Per-record | Each success response binds to one `force` |
| High-volume event logs | Batch by count/bytes + timeout | Amortizes `force` cost while bounding latency |
| Telemetry tolerating short gaps | Periodic | Maximizes throughput, accepts time-based RPO |
| Configuration snapshots | Temp + `force` + atomic publish | Publishes a single complete version |
| Rebuildable caches | Periodic or best effort | Avoids frequent `force` overhead |
| Queue/job state | Group commit with sequences and idempotency | Boosts throughput while supporting recovery |

These are starting baselines, not fixed presets. Base final choices on RPO, SLA, record sizes, and benchmarks on actual file systems and hardware.

## 19. Pre-Production Checklist

| Question | Required Outcome |
| --- | --- |
| Are Durable/Committed defined? | Callers know the exact acknowledgement point |
| Is per-record, batch, or periodic chosen? | Policy aligned with RPO and SLA |
| Does batching cap count and bytes? | Pending memory is bounded |
| Is there a timeout for unfilled batches? | Records never wait forever at low traffic |
| Does periodic mode measure real lag? | Pending age and `force` duration tracked |
| Is a single writer coordinating writes? | Clear append/force ordering |
| Are confirmations sent only after `force`? | Never ACK durable prior to successful `force` |
| How are `force` failures handled? | Halt/flag failure and recover safely |
| Do records have framing and checksums? | Incomplete records can be detected |
| Can retries cause duplicates? | Sequence or idempotency keys in place |
| Does shutdown force the final batch? | Pending items flushed before close |
| Is backpressure enforced? | Queues and heap stay bounded |
| Benchmarked on real hardware? | Throughput and p95/p99 commit latency measured |
| Tested crash and restore? | Recovery verified per policy |

Choosing between per-record, per-batch, and periodic synchronization is a decision about the system's commit contract. By clearly defining the durable milestone, batch caps, wait timeouts, caller acknowledgement rules, and recovery procedures, an application can balance durability, latency, and throughput without promising guarantees beyond what its storage stack can uphold.
