# Designing Create, Update, and Delete Records

An append-only log stores changes by **appending new records to the end of the file** rather than modifying old records in place. For each business entity, create, update, and delete operations are represented as distinct events. When rebuilding the current state, the application reads the log in order and applies the events sequentially.

This design preserves change history, makes it possible to audit who changed data, recover after crashes, and rebuild indexes. In return, the log grows over time, readers must handle multiple versions of the same entity, and delete operations must be represented explicitly. If a record is deleted merely by removing it from memory or deleting an auxiliary file, a subsequent replay could cause the entity to reappear.

A reliable design must explicitly define frame structure, operation types, entity identifiers, sequences, versions, payloads, checksums, and replay rules. This lesson uses three event types—`CREATE`, `UPDATE`, and `DELETE`—where `CREATE`/`UPDATE` payloads contain a full snapshot of the entity, and `DELETE` creates a tombstone recording that the entity was deleted.

## How Does an Append-Only Log Work?

Each operation produces a new frame at the end of the file:

```text
records.log
+----------------+----------------+----------------+----------------+
| CREATE A       | UPDATE A       | CREATE B       | DELETE A       |
+----------------+----------------+----------------+----------------+
       seq=1           seq=2           seq=3           seq=4
```

The current state does not necessarily reside at a fixed position in the log. It is computed by replaying events in sequence order:

```text
CREATE A {name: "An", balance: 100}
UPDATE A {name: "An", balance: 150}
CREATE B {name: "Bình", balance: 80}
DELETE A

State after replay:
  A -> tombstone (deleted)
  B -> {name: "Bình", balance: 80}
```

The log is the ordered source of history. An in-memory index or map can hold the latest state for fast lookups, while the index itself can be rebuilt from the log if lost or corrupted.

## Defining the Semantics of the Three Operations

Before choosing a byte format, you must define the business meaning of each operation. The example below uses full snapshots for `CREATE` and `UPDATE`:

| Operation | Validity Condition | Record Content | Replay Result |
|---|---|---|---|
| `CREATE` | ID has never existed in the identifier scope | Initial snapshot, `entityVersion = 1` | Creates a new active state |
| `UPDATE` | Entity is active and current version matches update condition | Full snapshot after update, version incremented by one | Replaces current snapshot with new snapshot |
| `DELETE` | Entity is active and current version is valid | Tombstone, typically no business payload needed | Marks the ID as deleted |

Example:

```text
seq=101 CREATE customer-42 entityVersion=1 payload={...}
seq=109 UPDATE customer-42 entityVersion=2 payload={...}
seq=114 UPDATE customer-42 entityVersion=3 payload={...}
seq=121 DELETE customer-42 entityVersion=4 payload=<empty>
```

`sequence` is the global order within the log. `entityVersion` is the version of the individual entity. These two values answer different questions: `sequence` tells you whether an event was written earlier or later; `entityVersion` tells you how many valid changes the entity has undergone.

### Full Snapshot or Delta?

There are two ways to represent updates:

- **Snapshot event:** the payload contains the entire new state of the entity. Replay simply replaces the current state with the latest snapshot. This makes recovery straightforward and reduces dependence on prior history, though it may write redundant data.
- **Delta/event:** the payload contains only the change, such as `balance += 50` or `address changed`. Replay must apply the exact reducer in the exact order. This saves bytes and carries richer semantics, but depends on every prior event and the processing logic version.

Do not mix both semantics without a format field explicitly indicating which is used. This lesson uses snapshots for `UPDATE` to keep replay examples simple and avoid having to interpret historical changes.

If deltas are used, events should describe clear business intent—such as `Deposit(amount=50, currency="VND")`—rather than an arbitrary patch without application rules. Reducers must be versioned and kept compatible so older logs still replay accurately after application upgrades.

## Entity Identifiers and Idempotency

Each record needs a stable `entityId`. Do not use display names or list positions as IDs because those values can change. UUIDs, application-generated IDs, or immutable business keys are generally more suitable.

In addition to `entityId`, each logical request should have a unique `eventId` or `requestId`. A caller may time out after the writer successfully appended and forced the record, but before receiving the response. When the caller retries with the same request ID, the system looks up the log or index to return the old result rather than appending the business operation again.

Idempotency rules:

1. Each logical request has a `requestId` that remains stable across retries.
2. `requestId` is stored in the frame and kept in the replayed index.
3. If the same request ID reappears with identical content, return the previously committed receipt.
4. If the same request ID appears with a different payload or entity, report a conflict; do not silently treat it as a valid retry.
5. Duplicate checking and appending must be serialized so two concurrent retries do not create two events.

Storing request IDs solely in an in-memory `HashMap` is insufficient because the map is lost on process restart. The source of truth must be rebuildable from the log or a durable snapshot/manifest.

## Designing Frames for CREATE, UPDATE, and DELETE

A frame must contain enough information for the reader to determine boundaries, event type, and content without guessing. An illustrative big-endian layout:

| Relative Offset | Size | Field | Meaning |
|---:|---:|---|---|
| 0 | 4 bytes | Magic | Identifies the frame, e.g., `FLOG` |
| 4 | 2 bytes | Format version | Frame encoding version |
| 6 | 1 byte | Operation | `1=CREATE`, `2=UPDATE`, `3=DELETE` |
| 7 | 1 byte | Flags | Feature flags; unknown bits must be handled per specification |
| 8 | 8 bytes | Sequence | Event order in the log |
| 16 | 16 bytes | Event ID | UUID of the request/event |
| 32 | 4 bytes | Entity ID length | Byte length of the UTF-8 ID |
| 36 | 4 bytes | Payload length | Byte length of payload |
| 40 | 8 bytes | Entity version | New version of the entity |
| 48 | 8 bytes | Timestamp | Event creation time in Unix epoch milliseconds |
| 56 | variable | Entity ID | UTF-8 encoded ID |
| next | variable | Payload | Snapshot or operation-specific content |
| end | 4 bytes | CRC32 | Checks bytes from start of frame through end of payload |

The fixed header in this example is 56 bytes long. Total frame size is:

\[
56 + entityIdLength + payloadLength + 4
\]

`CREATE` and `UPDATE` carry snapshot payloads. `DELETE` has an empty payload in this example; if you need to store a deletion reason or actor, you can add metadata inside the payload or a versioned extension field.

Mandatory rules:

- Byte order is fixed as big-endian.
- `entityIdLength` must be greater than 0 and not exceed a limit, e.g., 1 KiB.
- `payloadLength` must be non-negative and not exceed the application limit, e.g., 16 MiB.
- Sequence starts at a positive value and increases monotonically.
- Entity version starts at 1 and increments by exactly one after each valid change.
- CRC32 covers header, entity ID, and payload; it does not cover the CRC field itself.
- The reader must validate lengths before allocating buffers.
- The reader must reject unsupported operation codes or format versions.

CRC32 helps detect accidental byte corruption, not intentional tampering. If the log can be modified by untrusted actors, an HMAC or digital signature with protected keys is required.

## State Transition Rules During Replay

Replay is where a sequence of events is determined to be valid or not. You should not simply read frames and overwrite a map by ID while ignoring operation types or versions.

| Current State | Event | Condition | New State |
|---|---|---|---|
| ID unseen | `CREATE v1` | Version equals 1 | Active with new snapshot |
| Active vN | `UPDATE vN+1` | Exact next version | Active with new snapshot |
| Active vN | `DELETE vN+1` | Exact next version | Tombstone vN+1 |
| Active | `CREATE` again | ID already exists | Conflict or invalid log |
| ID unseen | `UPDATE` | Missing prior CREATE | Conflict or invalid log |
| Tombstone | `UPDATE` | Entity already deleted | Reject; do not resurrect |
| Tombstone | Repeated `DELETE` | Same request ID | Idempotent if exact same event |
| Tombstone | `CREATE` same ID | ID was already used | Reject or require new generation/ID |

Disallowing ID reuse after deletion prevents an old event or a slow replica from resurrecting a deleted entity. If business logic strictly requires ID reuse, add a `generation` or incarnation ID and treat each creation as a new logical entity.

### Why Does DELETE Need a Tombstone?

If you simply delete the state from the map, replay will have no record that the ID ever existed and was deleted. An old replica or a late-arriving update event could make the entity reappear.

A tombstone is a durable deletion record:

```text
DELETE entityId=customer-42 entityVersion=4
```

During replay, the map keeps a `DELETED` status instead of removing the key completely. Tombstones also allow APIs to distinguish "entity was deleted" from "entity never existed".

Do not purge tombstones from all snapshots while there is still a chance an old log, slow replica, or restored backup could reintroduce earlier events. Remove tombstones only when the system has an explicit watermark/retention guarantee proving no old data source can replay or sync into the current store.

## Java Example: Representing and Encoding an Event Record

The following code illustrates defining operations and encoding frames according to the layout above. The code uses Java 17 or later for `record`; byte order is set explicitly.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.zip.CRC32;

enum Operation {
    CREATE(1), UPDATE(2), DELETE(3);

    final int code;

    Operation(int code) {
        this.code = code;
    }
}

record LogEvent(
    long sequence,
    UUID eventId,
    Operation operation,
    String entityId,
    long entityVersion,
    long timestampMillis,
    byte[] payload
) {
    LogEvent {
        if (sequence <= 0 || entityVersion <= 0) {
            throw new IllegalArgumentException("sequence/version must be positive");
        }
        if (eventId == null || operation == null || entityId == null
                || entityId.isBlank() || payload == null) {
            throw new IllegalArgumentException("Invalid event fields");
        }
        if (operation == Operation.DELETE && payload.length != 0) {
            throw new IllegalArgumentException("DELETE must have an empty payload");
        }
        payload = payload.clone();
    }

    @Override
    public byte[] payload() {
        return payload.clone();
    }
}

final class LogCodec {
    static final byte[] MAGIC = { 'F', 'L', 'O', 'G' };
    static final short FORMAT_VERSION = 1;
    static final int FIXED_HEADER = 56;
    static final int CRC_SIZE = Integer.BYTES;
    static final int MAX_ENTITY_ID_BYTES = 1024;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    private LogCodec() {}

    static byte[] encode(LogEvent event) {
        byte[] entityId = event.entityId()
            .getBytes(StandardCharsets.UTF_8);
        byte[] payload = event.payload();

        if (entityId.length == 0 || entityId.length > MAX_ENTITY_ID_BYTES) {
            throw new IllegalArgumentException("Invalid entityId length");
        }
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("payload too large");
        }

        int totalLength = Math.addExact(
            Math.addExact(FIXED_HEADER, entityId.length),
            Math.addExact(payload.length, CRC_SIZE)
        );
        ByteBuffer buffer = ByteBuffer.allocate(totalLength)
            .order(ByteOrder.BIG_ENDIAN);

        buffer.put(MAGIC);
        buffer.putShort(FORMAT_VERSION);
        buffer.put((byte) event.operation().code);
        buffer.put((byte) 0); // Flags currently undefined.
        buffer.putLong(event.sequence());
        buffer.putLong(event.eventId().getMostSignificantBits());
        buffer.putLong(event.eventId().getLeastSignificantBits());
        buffer.putInt(entityId.length);
        buffer.putInt(payload.length);
        buffer.putLong(event.entityVersion());
        buffer.putLong(event.timestampMillis());
        buffer.put(entityId);
        buffer.put(payload);

        CRC32 crc = new CRC32();
        crc.update(buffer.array(), 0, buffer.position());
        buffer.putInt((int) crc.getValue());
        return buffer.array();
    }
}
```

The `LogEvent` constructor checks basic conditions and clones the payload so callers cannot mutate bytes after creating the event. In a real application, you must also validate time bounds, ID rules, operation/version, and payload schema before encoding.

## Appending Frames and Confirming Writes

A frame is appended by writing the entire buffer at the end of the log. `FileChannel.write()` may write fewer bytes than remaining, so you must loop until the buffer is exhausted. If durable confirmation is needed, call `force(true)` before returning the receipt.

```java
static long appendUnderExclusiveWriter(
        FileChannel log,
        LogEvent event) throws IOException {

    byte[] encoded = LogCodec.encode(event);
    ByteBuffer buffer = ByteBuffer.wrap(encoded);

    long offset = log.size();
    log.position(offset);
    while (buffer.hasRemaining()) {
        log.write(buffer);
    }

    log.force(true);
    return offset;
}
```

The method name emphasizes a critical requirement: the caller must guarantee only one writer is authorized to append at this time. This can be achieved using a single-writer thread in the JVM, combined with a JVM lock and `FileLock` if multiple processes write. If multiple processes share the log, a shared lock must be acquired before reading sequence/offset and held through the append step; locking only the `write()` call is insufficient.

Sequences in this example are assigned by the writer. On restart, the writer must recover the highest sequence from the valid part of the log before accepting requests. If multiple processes can write, the sequence must be read/updated under the same inter-process locking protocol. Do not reset the sequence to 1 when continuing to append to an existing log.

If `write()` or `force()` throws an error, you cannot always conclude that no bytes were written. The caller does not receive `DURABLE`; recovery must scan the log and look up `eventId` to determine whether the event was committed. Retries use the same event ID to avoid applying the change twice.

## Replaying and Rebuilding the Current State

The reader scans the log from start to finish in byte order. For each frame, it:

1. Reads the complete fixed header.
2. Checks magic and format version.
3. Reads length fields and validates limits before allocating.
4. Reads the complete entity ID, payload, and checksum.
5. Recomputes CRC32 and compares.
6. Verifies the sequence increments per the rules.
7. Verifies the event ID has not been applied or is a valid duplicate retry.
8. Applies the `CREATE`/`UPDATE`/`DELETE` state transition.
9. Updates the index and the last verified sequence.

Pseudocode:

```text
state = empty map
seenEvents = empty set
lastSequence = 0

for each verified frame in byte order:
    require frame.sequence > lastSequence

    if frame.eventId already exists:
        require same event content
        skip duplicate application
    else:
        current = state[frame.entityId]

        CREATE: require current is absent and version == 1
                state[id] = ACTIVE(snapshot)
        UPDATE: require current is ACTIVE
                require version == current.version + 1
                state[id] = ACTIVE(newSnapshot)
        DELETE: require current is ACTIVE
                require version == current.version + 1
                state[id] = TOMBSTONE(version)

        remember frame.eventId
    lastSequence = frame.sequence
```

The pseudocode must be adjusted if the log uses delta events, transaction batches, or allows sequence gaps. If sequences are designed to be contiguous, the reader should detect gaps; if gaps are possible due to reservation or retries, checking monotonicity and well-defined commit rules is sufficient.

### Do Not Skip Mid-Log Errors

If the last frame is truncated due to a crash, recovery can identify the incomplete tail and truncate the log back to the offset of the last valid frame per policy. However, if a CRC fails in the middle of the log, do not automatically skip that frame and continue with subsequent frames: later events may depend on the missing state. Stop, quarantine the log, or restore from a backup/journal.

Before truncating the tail, hold exclusive ownership of the log and verify that it truly is an incomplete tail. If another writer is still active, truncating could delete data currently being written.

## CREATE: Creating a New Entity

`CREATE` begins the lifecycle of an ID. The payload should contain the full initial state or a creation event with enough information for the reducer to build state.

Example snapshot:

```json
{
  "customerId": "customer-42",
  "name": "An",
  "status": "ACTIVE",
  "creditLimit": 5000000
}
```

Rules:

- ID does not yet exist in committed history.
- Entity version starts at 1.
- Event ID is unique and stored to handle retries.
- Payload passes schema validation before appending.
- If `CREATE` is retried with the same request ID, return the old receipt.
- If same ID with a different request ID, reject or handle per business policy; do not overwrite the existing entity.

If you need to recreate a deleted entity, prefer a new ID. If an ID must be reused, add a generation to distinguish old and new lifecycles.

## UPDATE: Updating an Entity

`UPDATE` must identify which entity is being updated and which version is being modified. Without version checking, two callers can update based on the same stale snapshot and overwrite each other's changes.

An update request can carry `expectedVersion`:

```text
entityId       = customer-42
expectedVersion= 2
newVersion     = 3
operation      = UPDATE
payload        = full snapshot after update
```

The writer appends only if the current state is still at version 2. If it has already advanced to version 3, the request must receive a conflict or be recomputed based on the new state. `expectedVersion` can live in the payload or frame metadata; what matters is that reader and writer apply the exact same rule.

### Full Snapshot Update

With full snapshots, each `UPDATE` replaces the entire current state. Replay is simple and can reconstruct the latest state without running complex business logic.

### Delta Update

With deltas, the payload describes the change. For example, `IncreaseBalance(500)` can be replayed via addition. Deltas save storage space, but require stable reducers, versioned event schemas, and exact ordering. A future reducer change could make the same log yield different results if backward-compatible logic is not maintained.

Do not mix snapshots and deltas under the same operation code without a `payloadKind` or version field specifying the semantics.

## DELETE: Deleting with a Tombstone

In an append-only log, deleting does not mean editing or removing old records. The application appends a `DELETE` event:

```text
seq=121
operation=DELETE
entityId=customer-42
entityVersion=4
payloadLength=0
```

During replay, the state becomes a tombstone. Normal queries do not return active entities, yet the system still knows the ID once existed and was deleted.

Tombstones are useful for:

- Preventing old `UPDATE` events from resurrecting the entity.
- Distinguishing `NOT_FOUND` from `DELETED` if business logic requires it.
- Syncing across replicas or importing backups by watermark.
- Preserving an audit trail of deletion time and actor.
- Recovering after a crash without inferring state from a missing record.

Do not physically erase old payloads immediately upon appending a tombstone. Removing old data belongs to a separate compaction/retention workflow. If regulations require erasing personal data, the append-only log needs key-based encryption, crypto-shredding, or controlled physical-erasure compaction; a tombstone alone only hides data from the current state and does not erase old bytes from the device.

## Handling Duplicate Events and Update Ordering

Duplicate events can appear when callers retry, workers redeliver messages, or recovery replays a batch whose ACK was not received. Distinguish:

- **Same event ID, same content:** retry of the same operation; do not apply a second time.
- **Same event ID, different content:** conflict or critical error; reject.
- **Different event IDs, same entity version:** two competing updates; only one event is committed for that version.
- **Sequence lower than an already-applied event:** out-of-order data or duplicate; handle per log rules, never silently overwrite.

With a single writer, sequences are assigned in append order. With multiple writers, a protocol coordinating sequences and write regions is required; `AtomicLong` inside one JVM cannot generate global sequences across multiple processes.

If the log is split into multiple partitions, sequences may only be meaningful within each partition. In that case, do not infer global ordering across partitions without timestamps/causal metadata or a dedicated coordinator.

## Multi-Event Transactions

A single frame can act as a logical commit unit if the reader only applies complete frames with valid checksums and the writer only ACKs after forcing per contract. However, appending bytes is not physically atomic: a crash can leave the last frame truncated. If a transaction needs to update multiple entities, appending multiple frames sequentially does not automatically form a shared transaction; crashing after the first frame can leave a partially updated state.

If multi-record transactions are needed, batch markers can be used:

```text
BEGIN_TX txId=T-77 expectedRecords=2
  UPDATE account-A ...
  UPDATE account-B ...
COMMIT_TX txId=T-77
```

Replay applies the events in the batch only when a valid `COMMIT_TX` is found and checksum/record counts match. If a crash occurs before the commit marker, discard the entire uncommitted batch. The writer must force in the proper order and ACK only after the commit marker is forced.

Another approach is writing a new snapshot generation for all related state and then publishing the manifest atomically. The choice depends on transaction size, replay cost, and acceptable complexity.

## Compaction and Snapshots

An append-only log grows unboundedly without a compaction policy. Over time, a single entity may accumulate hundreds of `UPDATE`s while only the final snapshot is needed for the current state.

Compaction can:

1. Select a checkpoint sequence `S`.
2. Replay the log up to `S` and create a snapshot of the current state, including tombstones that still need to be retained.
3. Write the snapshot to a temporary file, force, and verify.
4. Publish the new snapshot generation.
5. Write a manifest containing the snapshot generation and `lastIncludedSequence = S`.
6. Only after the manifest is durably published and backups are valid, remove log segments older than `S` per policy.

After restart, the reader loads the snapshot and replays events with sequences greater than the checkpoint. Do not delete tombstones if replicas, backups, or old segments could still reintroduce old events.

Compaction should not run concurrently with the writer in a way that could miss new events. You can lock the writer while finalizing the checkpoint, or use segment rotation: close the current segment at sequence `S`, switch the writer to a new segment, and have the compactor process the closed segments.

## Syncing, ACKs, and Crash Recovery

An event should only be acknowledged as durable after the complete frame has been written and forced per contract. `write()` can write partially; `force(true)` requests syncing file content and metadata, though it does not make a frame an atomic transaction.

If a crash occurs:

| Crash Timing | Potential Remaining State | Recovery Action |
|---|---|---|
| Before append | No new frame | Caller can retry |
| Mid-frame | Tail may be truncated | Stop at last valid frame; truncate tail per policy |
| After write, before force | Bytes may remain in cache or be partially written | Do not treat as durable; scan/checksum on restart |
| After force, before ACK | Event may be durable, but caller is unaware | Look up event ID, return old receipt on retry |
| After durable ACK | Event must be recovered per durability contract | If missing, this is a critical storage contract failure |

If `force` fails, the outcome may be indeterminate: part of the data may have been written. Do not ACK durable and do not immediately rewrite the same request as a new event. Recovery must check for the event ID before deciding to retry.

## Indexes and Fast State Reads

Replaying the entire log on every lookup can be slow. Applications typically maintain an index mapping `entityId` to the latest snapshot, last offset, or tombstone.

An index is derived data. You can persist the index to a separate file for fast startup, provided it includes a checkpoint sequence and checksum. When the index is corrupted or its sequence mismatches the log, rebuild it from the snapshot/log instead of blindly trusting the index.

If the index updates asynchronously, the API must distinguish between durable events and events searchable via the index. If callers need immediate read-after-write, the writer can update the index within the same coordination scope before completing the future, or the read API can wait until the index reaches the required sequence.

## Schema Versioning and Compatibility

Logs can outlive the application version that wrote them. Each frame should have a format version; payloads can also have their own schema versions. When evolving schemas:

- Keep readers for old versions still within retention.
- Convert old payloads to the current model during replay.
- Do not alter the semantics of an old event without versioning the reducer.
- Reject unsupported versions instead of guessing structure.
- Check unknown flags and fields per compatibility policy.
- During compaction, you may write snapshots in the new schema, provided you save the checkpoint and ensure post-checkpoint logs remain readable.

Format version describes how to read the frame; schema version describes how to interpret the business payload. The two versions can evolve independently.

## Security and Data Bounds

Logs must be treated as untrusted data when read from disk, even when written solely by internal processes. Files can be truncated, corrupted, tampered with, or restored from old backups.

Readers must:

- Bound `entityIdLength` and `payloadLength` before allocating.
- Check frame size addition for integer overflow.
- Validate magic, format version, operation, flags, and checksum.
- Validate entity ID encoding and business rules.
- Never execute payloads as code or deserialize untrusted Java objects.
- Use allowlists for serializers and schemas.
- Restrict log write permissions to trusted processes only.

CRC32 detects accidental corruption but does not protect against intentional modification. If origin authentication is needed, use HMAC/digital signatures. If payloads contain sensitive data, consider authenticated encryption with versioned key management.

## Testing CREATE, UPDATE, and DELETE Design

Test cases should include:

1. New `CREATE` yields entity version 1; a second `CREATE` with the same ID is rejected.
2. `UPDATE` requires exact expected version; stale version updates receive a conflict.
3. `DELETE` creates a tombstone; queries do not return an active entity.
4. `UPDATE` after `DELETE` is rejected and does not resurrect the entity.
5. Retrying the same event ID and content does not apply twice.
6. Same event ID with a different payload is rejected.
7. Frame truncated at every byte position; recovery accepts only the valid prefix.
8. Invalid CRC at the last frame vs. mid-log exhibits different behavior per policy.
9. Duplicate, decreasing, or skipped sequences are detected according to defined rules.
10. Crash after force but before ACK; retry returns the old receipt.
11. Compaction preserves required tombstones and does not drop post-checkpoint events.
12. Multi-frame transactions missing a commit marker are not partially replayed.
13. Corrupted snapshots/indexes can be rebuilt from the log.
14. Oversized payloads or negative lengths are rejected prior to allocation.

Tests must verify state after closing the process and reopening the log, not only in-memory results immediately after appending.

## Record Design Process

Before implementing, answer:

1. **Which identifiers are stored?** Choose an immutable entity ID and an event/request ID for idempotency.
2. **Is UPDATE a snapshot or delta?** Define semantics and schema versioning.
3. **Does DELETE use a tombstone?** Define retention period and purge conditions.
4. **Where are sequences assigned?** Single writer or coordinator; never use a local counter across multiple processes.
5. **Do frames have clear boundaries?** Magic, version, length, payload, and checksum.
6. **What does replay validate?** Operation transitions, entity versions, event IDs, and sequences.
7. **When is ACK sent?** After write or after force/commit; how do callers retry?
8. **How are multi-record transactions handled?** Commit markers or manifests if all-or-nothing is required.
9. **What if the log grows unboundedly?** Snapshots, segment rotation, and checkpointed compaction.
10. **How are crash recovery and backups tested?** Verify incomplete tails, tombstones, and ACKed events.

## Conclusion

In an append-only log, `CREATE` initializes an entity, `UPDATE` records a new state or delta, and `DELETE` records a tombstone so replay does not resurrect deleted data. Every event needs an entity ID, event ID, sequence, entity version, schema-bound payload, and checksum. Readers must validate frames before applying state transitions in order; writers must serialize appends and ACK only at the committed durability milestone. Snapshots, indexes, and compaction speed up reads and bound log size, while preserving checkpoints and necessary tombstones for accurate recovery. Defining the semantics of these three operations clearly from the start ensures history can be replayed, audited, and recovered consistently.
