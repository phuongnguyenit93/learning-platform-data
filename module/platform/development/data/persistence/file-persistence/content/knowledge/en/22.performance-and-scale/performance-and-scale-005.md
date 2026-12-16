# Batching Write Requests to Reduce Synchronization Overhead

In a file-based store, each `force()` call or equivalent sync operation can incur substantial overhead: the application must wait for the filesystem and storage device to finish their work before proceeding. If every record is written and forced individually, synchronization overhead can exceed serialization and payload write costs, especially when records are small and write frequency is high.

Write batching and group commit allow multiple requests to share a single write or a single sync. Instead of calling `force` after every record, the writer collects a group of records, writes them in order, writes a commit boundary, and calls `force` once. Only after `force` succeeds does the application acknowledge that requests in the group have reached the committed durability level.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, batching must integrate with append-only logs, record framing, sequence numbers, checksums, inter-process locking, backpressure, and crash recovery. The goal is to increase throughput while preserving ordering, transaction boundaries, and unambiguous acknowledgement semantics.

## 1. The Cost of Forcing After Every Record

A naive writer might work like this:

~~~text
Request A -> encode -> write -> force -> ACK A
Request B -> encode -> write -> force -> ACK B
Request C -> encode -> write -> force -> ACK C
~~~

Every request waits for its own sync round-trip. In workloads with many small records, the writer constantly pays device-wait overhead instead of utilizing continuous write capacity.

An intuitive approximate model for throughput:

~~~text
Maximum sync-bound throughput
    ≈ records per group commit / duration of one sync
~~~

This is merely an intuitive model. Actual throughput also depends on serialization time, byte volume, filesystem, cache, device, contention, queueing, and `force` duration. Batching does not make the device faster; it amortizes synchronization cost across multiple requests.

## 2. Distinguishing Write Batching and Group Commit

These two techniques are often used together but address different costs:

| Technique | What Is Batched | Primary Benefit |
|---|---|---|
| Write batching/coalescing | Multiple frames into a larger buffer or fewer writes | Reduces `write` calls and per-record processing overhead |
| Group commit | Multiple transactions sharing a single `force` | Reduces storage synchronization waits |

You can coalesce bytes yet still force after every request; that cuts write calls without reducing sync counts. Conversely, you can write multiple buffers consecutively and then call `force` once; that achieves group commit even though write calls remain numerous.

A solid design typically caps batches by both record count and total bytes, then issues one `force` for the committed group.

## 3. Group Commit Flow

A common architecture uses multiple producers feeding a single sequential writer:

~~~text
Producer A ----\
Producer B -----+--> Bounded queue --> Single writer
Producer C ----/                         |
                                         v
                                  Collect a batch
                                         |
                                         v
                                Encode framed records
                                         |
                                         v
                                  Append commit data
                                         |
                                         v
                                     force()
                                         |
                                         v
                               Complete request futures
~~~

Producers create requests and enqueue them. The writer takes the first request, then collects additional requests until reaching a threshold or timeout. The writer serializes/validates data, writes the frames in order, writes a commit marker per protocol, calls `force` once, and finally completes the waiting futures.

A single writer keeps append ordering clear and prevents multiple threads from mutating the channel position concurrently. If multiple writers are required, partition the log or enforce explicit serialization/locking; adding threads alone does not automatically scale throughput on a single file.

## 4. Define Commit Boundaries Before Batching

Batching requests does not automatically create transactions. The storage format must specify which bytes prove a record or transaction has committed.

A batch log may use:

~~~text
Batch:
  record frame 1
  record frame 2
  record frame 3
  batch commit marker
~~~

The commit marker should contain enough metadata for recovery to verify:

- Unique batch ID.
- Record count.
- Starting and ending sequence numbers.
- Total byte count or batch length.
- Digest/checksum covering the frames in the batch.
- Format version and marker type.

When recovery reads the log, it applies only batches with complete frames, a valid marker, matching count/sequence, and valid digest. A trailing incomplete region missing a marker or failing verification is treated as uncommitted or quarantined per policy.

## 5. Batch Atomicity vs. Transaction Atomicity

There are two ways to structure boundaries:

**One commit marker per entire batch:** all records in the batch are replayed as a single unit. If the marker is valid, apply all; if the batch is incomplete, apply none. This is simple when records are independent and can share a commit boundary.

**One commit marker per transaction, one force across multiple transactions:** each transaction retains its own boundary; the writer writes frames and markers for several consecutive transactions and calls `force` once. Recovery identifies each transaction by its own marker while callers share a single sync.

Example:

~~~text
Transaction A: frames A1, A2, COMMIT-A
Transaction B: frames B1, COMMIT-B
Transaction C: frames C1, C2, C3, COMMIT-C
                         |
                         v
                    force() once
~~~

The second approach fits when requests from different callers carry independent transaction boundaries. Never merge multiple transactions into one atomic batch if business rules require independent commit outcomes.

## 6. ACK Semantics: When May Success Be Returned?

Group commit preserves durability only if the application acknowledges at the right moment:

~~~text
enqueue request
    |
    v
write frames
    |
    v
write commit marker
    |
    v
force succeeds
    |
    v
complete future / ACK
~~~

If ACK happens before `force`, the application provides buffered/asynchronous durability: a crash can lose requests for which callers already received success. That may be acceptable for certain workloads, provided it is explicitly named and documented.

Common acknowledgement modes:

| Mode | ACK Timing | Data-Loss Risk |
|---|---|---|
| `SYNC_PER_REQUEST` | After the request's individual `force` | Lowest per policy, but high sync cost |
| `GROUP_COMMIT` | After the shared group `force` | Requests in the group are acknowledged after the shared sync |
| `ASYNC_BUFFERED` | After entering queue or buffer | Data-loss window until the next `force` |

Never label `ASYNC_BUFFERED` as a durable commit. APIs should expose durability modes so callers choose what matches their requirements.

## 7. Choosing Batch Size and Wait Time

Batches that are too small keep `force` counts high. Batches that are too large increase latency, buffered memory, recovery work, and the blast radius of a corrupt batch.

Commonly combined thresholds:

- `maxRecords`: maximum requests in one batch.
- `maxBytes`: maximum total encoded frame size.
- `maxDelay`: maximum time to wait for additional requests after the first request.
- `maxQueueDepth`: cap on pending requests in the system.

Example starting values for benchmarking, not universal production settings:

| Parameter | Illustrative Test Range | Impact |
|---|---:|---|
| `maxRecords` | 32–256 | Larger batches amortize `force` over more requests |
| `maxBytes` | 256 KiB–2 MiB | Bounds memory and bytes written per round |
| `maxDelay` | 1–5 ms | Caps wait time for the first request in a batch |
| `maxQueueDepth` | Sized to memory budget | Prevents producers from exhausting RAM when storage slows |

Measure p50/p95/p99 latency, throughput, actual batch size, force duration, queue wait, and queue-full events. Tune settings from real SLAs and workloads, not average throughput alone.

## 8. Flush Policy When a Batch Is Not Full

The writer must not wait until `maxRecords` is reached before writing. Under low traffic, the first request could be delayed indefinitely.

Standard rule:

1. When the queue is empty, the first arriving request starts the `maxDelay` deadline.
2. Collect requests until reaching `maxRecords`, `maxBytes`, or `maxDelay`.
3. If the next request would exceed `maxBytes`, hold it for the next batch.
4. During shutdown, stop accepting new requests and flush the remaining batch.
5. If prioritized or deadline-bearing requests exist, apply explicit policy while preserving published commit order.

Never reset the timer indefinitely whenever a new request arrives; under continuous traffic, the batch might never flush. Compute the deadline from when the first request enters the batch.

## 9. Coalescing Multiple Frames into One Buffer

If each record is encoded into its own `ByteBuffer`, the writer can copy frames into a bounded batch buffer:

~~~text
ByteBuffer batch:
  [length][header][payload][checksum]
  [length][header][payload][checksum]
  [length][header][payload][checksum]
~~~

Coalescing reduces `write` calls. Compute total size using overflow-checked addition and reject oversized batches before allocating. Never allocate buffers based on untrusted total lengths from requests.

If a batch exceeds a single `ByteBuffer`, write it in multiple chunks or use gathering writes. Even with multiple `write` calls, you can still call `force` once after writing the entire batch and its commit marker.

## 10. Java Example: Writing a Batch and Forcing Once

This example assumes:

- A single writer owns the channel.
- Recovery and the writer coordinate via an outer lock.
- `recordBytes` holds already-encoded and validated frames.
- `commitMarker` has been constructed with the proper batch ID, count, sequence range, and digest.
- The channel is opened `READ`/`WRITE` and its position is managed by the writer.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
}

static long appendBatchAndSync(
        FileChannel channel,
        ByteBuffer recordBytes,
        ByteBuffer commitMarker) throws IOException {

    long startOffset = channel.size();
    channel.position(startOffset);

    writeFully(channel, recordBytes);
    writeFully(channel, commitMarker);

    // One sync covering all batch bytes and the marker.
    channel.force(true);
    return channel.position();
}
~~~

`force(true)` requests syncing both file content and metadata per the `FileChannel` contract. `force(false)` requests syncing only content; use it when metadata does not require synchronization under the durability policy. Because appending changes file size, this example uses `true` to request metadata synchronization. API guarantees also depend on storage type; Java docs do not promise identical guarantees on remote filesystems. Creating or renaming files also requires platform-specific consideration of directory-entry durability.

This snippet illustrates only the core mechanics, not a complete writer. Hold an exclusive writer lock across reading size, setting position, writing frames, writing the marker, and forcing. Never let another thread interleave writes on the same channel.

## 11. Writing Multiple Transactions and Forcing Once

If each request is an independent transaction, the writer can write frames and commit markers for each transaction, then force after the entire group:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.util.List;

static void appendGroup(
        FileChannel channel,
        List<CommittedUnit> units) throws IOException {

    channel.position(channel.size());
    for (CommittedUnit unit : units) {
        writeFully(channel, unit.recordFrames());
        writeFully(channel, unit.commitMarker());
    }
    channel.force(true);
}
~~~

This example requires an application-defined `CommittedUnit` type holding the encoded buffer and its marker. It reuses `writeFully` from the prior example. Recovery checks each marker by transaction ID and digest. Callers are acknowledged only after the shared `force` succeeds; individual markers preserve per-transaction boundaries during replay.

If a later transaction's marker is valid while an earlier transaction in the same log is corrupted, recovery must not arbitrarily skip the corrupted part to apply the later transaction. Stop at the invalid tail or follow designed repair rules.

## 12. Handling Partial Writes

A single `FileChannel.write(buffer)` call must never be assumed to write the entire buffer. Code must keep writing while `buffer.hasRemaining()` is true.

If `write` throws an `IOException` mid-batch:

- Do not write a commit marker for any transaction with incomplete frames.
- Do not acknowledge requests in the batch.
- Mark the writer/store as needing recovery if the tail state is uncertain.
- Do not resume appending at the same offset without verifying the tail.
- Retain transaction IDs so callers can query outcomes after restart.

On blocking file channels, the write loop normally progresses; with other abstractions, handle zero-byte returns per the provider's contract. Never issue a single `write` call and assume all bytes were stored.

## 13. Force Failures and Uncertain Outcomes

If `force()` throws an `IOException`, you cannot always conclude the batch definitely did not commit. Part or all of the data may have reached storage even though the application never received confirmation.

Rules:

1. Never acknowledge success if `force` did not return successfully.
2. Never automatically re-append the same request under a new ID.
3. Retain batch IDs and idempotency keys.
4. Mark the writer as needing recovery or verification before accepting further writes.
5. On restart, scan the log and validate frames, markers, counts, and digests.
6. If the transaction committed, return the committed outcome when the caller retries with the same idempotency key.
7. If no valid commit exists, allow retry per policy.

This is why idempotency keys must be persisted alongside records or transaction metadata. Exactly-once semantics cannot be guaranteed merely by retrying a `write` call.

## 14. Crash Recovery for Batches

A simple crash matrix:

| Crash Point | Possible Remaining Data | Recovery |
|---|---|---|
| Before writing frames | No batch bytes | Request uncommitted; retry with same ID |
| Mid-frames | Incomplete tail | Stop before batch lacking a valid marker |
| After frames, before marker | Record bytes may be complete but uncommitted | Do not apply batch; quarantine/truncate tail per policy |
| Mid-marker | Invalid marker | Do not apply batch |
| After marker, before force | Partial or complete bytes may exist | Verify marker, digest, and durability protocol; outcome unconfirmed to caller |
| Force succeeded, before ACK | Batch satisfies durability policy | Recovery recognizes commit; retry with same ID returns prior outcome |
| After ACK | Batch acknowledged | Normal replay |

Recovery never relies solely on file size or marker magic bytes. It verifies length, count, sequence, transaction ID, and digest. If the log uses a shared batch marker, every frame in the batch must pass verification before applying.

## 15. Does One Force Make All Preceding Bytes Atomic?

No. `force()` requests synchronizing changes to storage; it does not turn multiple bytes or multiple records into one atomic operation. A crash can still leave a partially written tail or incomplete state.

Commit boundaries must be encoded in the format:

- Frames carry lengths and checksums.
- Transactions/batches carry IDs and sequences.
- Commit markers carry counts and digests.
- Recovery applies only units with valid markers.
- Incomplete tails are halted, quarantined, or truncated per protocol.

Checksums detect byte mismatches; commit markers define logical boundaries. They solve different problems and usually work together.

## 16. Preserving Ordering Across Requests

If request A is enqueued before B, a sequential writer usually writes A before B. With concurrent producers submitting simultaneously, the system must define ordering:

- Order in which the writer dequeues requests.
- Whether sequence numbers are assigned at enqueue time or when the writer begins processing.
- Whether dependent transactions are permitted in the same batch.
- Whether callers require read-your-writes after ACK.
- Whether multiple partitions have independent ordering or a global order.

If sequences are assigned before enqueueing, requests can arrive out of sequence order if a producer pauses. If global ordering is required, assign sequences at the serialization point or use a dedicated sequencer.

## 17. Backpressure: Never Let Queues Grow Unboundedly

Batching boosts throughput, but whenever storage lags behind producers, queues fill up. Unbounded queues turn an I/O bottleneck into an out-of-memory heap failure.

A bounded queue needs an explicit full policy:

- Block producers until capacity frees up.
- Return an overload error so callers retry with backoff.
- Enforce deadlines and reject expired requests.
- Bound queued bytes, not only request counts.
- Reserve quotas for critical requests if explicit priorities exist.

Never silently drop an already-accepted request. If rejected prior to enqueueing, return a clear result so the caller knows it was not committed.

## 18. Tuning Latency vs. Throughput

Batching introduces tradeoffs:

| Increasing Parameter | Potential Benefit | Cost/Risk |
|---|---|---|
| `maxRecords` | Amortizes one `force` across more requests | Earlier requests in batch wait longer |
| `maxBytes` | Fewer syncs for the same total bytes | Larger buffers and longer recovery tails |
| `maxDelay` | More batching opportunity under light traffic | Raises low-load latency |
| `queue capacity` | Absorbs short bursts | Increases memory footprint and wait times |

Measure end-to-end request latency, not just `force()` duration. A large batch can cut force counts yet hurt p99 due to queue wait or serialization time.

If workloads mix latency-sensitive requests and bulk imports, consider separate queues/priorities while still preserving commit order and preventing starvation.

## 19. Byte-Based Batch Sizing Matters More Than Record Count

100 records of 100 bytes each differ vastly from 100 records of 1 MiB each. Bounding only record count is therefore insufficient.

The writer should:

1. Estimate encoded size before admitting a request into a batch.
2. Reject single requests exceeding `maxRecordSize`.
3. Avoid adding a request if total bytes would exceed `maxBytes`; hold it for the next batch.
4. Sum sizes using `Math.addExact` or equivalent overflow checks.
5. Bound both queued bytes and batch bytes.

If payloads are compressed, enforce limits on both uncompressed and compressed sizes to avoid memory pressure or decompression bombs on readback.

## 20. Multi-Process Coordination

A single writer thread only guarantees serialization within one JVM. If two processes append to the same file concurrently:

- Both may read the same `channel.size()` and overwrite the same offset.
- Frames from the two processes can interleave.
- Commit markers no longer cover contiguous byte groups.
- One process's `force` does not establish commit order relative to the other process.

Options:

- One process owns the file and receives requests over IPC.
- Acquire an exclusive `FileLock` around position/write/marker/force.
- Split the log into dedicated partitions with one writer per partition.

`FileLock` must be respected by every process. Within a single JVM, add internal locking to avoid `OverlappingFileLockException`. Never delete a lock file while processes might still hold locks on it.

## 21. Batch Force and Creating New Files

When appending to an existing file, `FileChannel.force(true)` requests synchronizing file content and metadata per contract. When rotation creates a new segment, namespace changes occur as well:

1. Create the new segment with a unique name.
2. Write the header and initial data.
3. `force` the segment.
4. Publish the segment in the manifest per protocol.
5. Synchronize directory entries per platform capabilities if durability demands it.

Forcing segment contents does not automatically make directory entry creation/renames durable. Java SE lacks a portable directory-sync API across all filesystems; use platform-specific implementations or document the limitation.

## 22. Shutdown and Flush

During graceful shutdown:

1. Stop accepting new requests.
2. Reject or wait for in-flight producer enqueues up to a deadline.
3. Flush the current batch.
4. Call `force` per durability policy.
5. Complete futures for committed requests.
6. Close channels and release locks.

If shutdown times out, never acknowledge unforced requests. Log transaction IDs with uncertain outcomes so callers can retry with idempotency keys.

Shutdown hooks do not replace crash recovery; processes can be killed or lose power without hooks running.

## 23. Metrics for Evaluating Batching

Track at minimum:

- Committed request count.
- Batch count and average requests per batch.
- Average and maximum bytes per batch.
- Force count and p50/p95/p99 force duration.
- Time requests spend in queue.
- End-to-end latency p50/p95/p99.
- Queue depth and queued bytes.
- Queue-full/rejection/backpressure events.
- Partial write and force failure counts.
- Transactions with unknown outcome after errors.
- Recovery tails, quarantined batches, or rollbacks.

If average batch size stays at 1, batching is having no effect. If batch size is large while p99 violates SLA, lower `maxDelay`/`maxBytes` or segregate workloads.

## 24. Example Batch Policy Model

A configuration can be modeled as:

~~~java
import java.time.Duration;

record BatchPolicy(
        int maxRecords,
        long maxBytes,
        Duration maxDelay,
        int maxQueueRecords,
        long maxQueueBytes) {

    BatchPolicy {
        if (maxRecords <= 0
                || maxBytes <= 0
                || maxDelay == null
                || maxDelay.isNegative()
                || maxDelay.isZero()
                || maxQueueRecords <= 0
                || maxQueueBytes <= 0) {
            throw new IllegalArgumentException("Invalid batch policy");
        }
        if (maxBytes > maxQueueBytes) {
            throw new IllegalArgumentException(
                    "maxBytes cannot exceed maxQueueBytes");
        }
    }
}
~~~

This is a configuration model, not a scheduler implementation. The writer must ensure the deadline runs from the first request, the queue is bounded by both count and bytes, and shutdown flushes cleanly.

## 25. Testing Group Commit

Scenarios to verify:

1. A lone request flushes after `maxDelay`.
2. Rapidly arriving requests coalesce into batches.
3. Batches flush upon hitting `maxRecords`.
4. Batches flush upon hitting `maxBytes`.
5. Requests exceeding `maxRecordBytes` are rejected before writing.
6. Full queues trigger backpressure/rejection per policy.
7. Every request is acknowledged only after `force` succeeds.
8. `force` failures do not acknowledge and mark outcomes unknown.
9. Crashes between frames and commit markers do not replay partial records.
10. Crashes after `force` but before ACK allow idempotent retries without duplicates.
11. Separate transactions retain distinct commit markers when sharing one `force`.
12. Partial writes are handled by the write loop.
13. Multiple processes do not interleave writes under the lock protocol.
14. Shutdown flushes pending batches.
15. Segment rotation and manifest publication have dedicated durability tests.
16. Large batches stay within memory budgets.
17. Sequence ordering and inter-request dependencies are preserved.

Measure throughput and p50/p95/p99 latency before and after batching on the same filesystem, device, and dataset. Testing on temporary filesystems does not fully represent production storage.

## 26. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Forcing after every record on small-record workloads | Repeated sync overhead | Group commit |
| Writing batches without commit markers | Recovery cannot tell valid tails | Framing, digests, and commit boundaries |
| ACKing before `force` while calling it durable | Callers rely on false durability guarantees | ACK after `force` or expose async mode explicitly |
| Treating every batch as one atomic transaction | Breaks independent transaction boundaries | Separate markers per transaction if needed |
| Calling `write` once and assuming full write | Partial writes corrupt frames | Loop while buffer has remaining bytes |
| Unbounded queues | Heap grows when storage stalls | Bounded queues and backpressure |
| Limiting only record count | One huge record bloats the batch | Enforce byte limits |
| Retrying failed `force` with a new ID | Can create duplicates | Recovery and idempotency keys |
| Multiple processes reading `channel.size()` concurrently | Overwrites or interleaved frames | Single owner or `FileLock` |
| Treating `force` as transaction atomicity | Tail may be partially written | Commit markers and recovery |

## 27. Implementation Checklist

- [ ] Define durability mode and ACK timing.
- [ ] Define transaction boundaries prior to batching requests.
- [ ] Use a single writer or equivalent serialization protocol.
- [ ] Bound batches by record count, bytes, and `maxDelay`.
- [ ] Use bounded queues with backpressure.
- [ ] Coalesce frames when beneficial, checking for overflow before allocation.
- [ ] Write frames and commit markers in defined order.
- [ ] Call `force` once per group commit per durability policy.
- [ ] ACK only after `force` succeeds when durability is promised.
- [ ] Include idempotency keys for retries after uncertain outcomes.
- [ ] Have recovery verify counts, sequences, lengths, and digests.
- [ ] Handle partial writes, `force` failures, and incomplete tails.
- [ ] Coordinate multiple processes via a single owner or `FileLock`.
- [ ] Flush pending batches during graceful shutdown.
- [ ] Measure throughput, queue wait, and p99 latency on target storage.

## 28. Self-Check

1. How does write batching differ from group commit?
2. Why can forcing after every record limit throughput?
3. When may a caller be acknowledged if the API promises durable writes?
4. How do a batch commit marker and a transaction commit marker differ?
5. Why does `force` not make multiple records one atomic operation?
6. Which fields must recovery verify before replaying a batch?
7. What happens if `force` throws an `IOException` after the marker was written?
8. How do idempotency keys solve retries after uncertain outcomes?
9. Why must queues bound both request count and total bytes?
10. Why is a single writer thread insufficient to coordinate multiple processes?

Batching write requests amortizes write and `force` overhead, but it is safe only when the system clearly defines transaction boundaries, commit markers, and ACK timing. Cap batches by record count, byte size, and wait time; use bounded queues for backpressure; write frames and markers before forcing per durability policy. When `force` fails or crashes occur prior to ACK, recovery and idempotency keys must determine whether each transaction committed so callers can retry safely without creating duplicates.
