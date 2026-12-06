# Append-Only Logs and Snapshots from a Storage Perspective

## 1. Why Keep Change History and Create State Snapshots?

A Java application can persist an object's current state by updating a SQL row: inventory for book `BOOK-JAVA` is 7 copies. That is convenient for current queries, yet if an operator asks "Why did it drop from 10 copies to 7?", the number `7` cannot answer on its own.

Another approach is keeping an **append-only log**: every receipt, sale, or inventory adjustment writes a new record. From those records, the application can reconstruct stock at any point in time. However, once a log holds millions of entries, rebuilding from scratch on every startup is slow. A **snapshot** captures state at a known milestone, allowing recovery to start from that milestone and apply only newer changes.

This lesson belongs to the **Storage Models** chapter of `DATA_PERSISTENCE_FUNDAMENTALS`. The focus is on storage mechanics rather than a single framework: how records are ordered, what durable writes mean, what a snapshot cut signifies, how to detect missing/duplicate/out-of-order entries, and how to recover from failures. Learners should also connect this to schemas, queries/indexes, transactions, isolation and concurrency in Java, as well as format evolution, security, backups, and performance.

### Learning Objectives

You should be able to:

1. Distinguish application-level append-only logs from database write-ahead logs and audit logs.
2. Design IDs, versions, ordering, record framing, and size bounds to read logs back safely.
3. Create snapshots with a **consistent cut** and replay subsequent changes accurately.
4. Explain crash scenarios before/after commit, partial writes, duplicates, out-of-order events, and corrupted snapshots.
5. Choose storage, compaction, and backup strategies without breaking history or recoverability.
6. Implement a Java + SQL example with explicit transaction boundaries.

## 2. Three Conceptual Layers: State, Log, and Snapshot

Consider SKU `BOOK-JAVA` starting with 10 copies.

| Version | Change | Stock After Change |
| --- | ---: | ---: |
| 0 | Initial stock | 10 |
| 1 | Sold 3 | 7 |
| 2 | Restocked 5 | 12 |
| 3 | Sold 2 | 10 |
| 4 | Adjusted -1 | 9 |

This can be represented as a log:

```text
stream = BOOK-JAVA
version 1  | delta = -3 | quantity_after = 7
version 2  | delta = +5 | quantity_after = 12
version 3  | delta = -2 | quantity_after = 10
version 4  | delta = -1 | quantity_after =  9
```

Here, the initial stock `10` may be stored as an explicit initialization event, a baseline record at version `0`, or a baseline snapshot. **You must record the starting point** if you intend to reconstruct state solely from the log.

Each component plays a distinct role:

- **Current state:** the latest value serving business operations, e.g., `quantity = 9`.
- **Append-only log:** the sequence of accepted changes. To fix a mistake, typically append a **compensating record** rather than editing historical entries.
- **Snapshot:** state at a specific version, e.g., `{version: 2, quantity: 12}`, derived from an authoritative source.
- **Checkpoint:** metadata recording up to which offset/version processing has durably completed; it may accompany a snapshot or a log consumer. A checkpoint **does not necessarily** contain full state.
- **Projection:** derived read view, such as per-SKU stock totals or sales reports. A snapshot may capture a projection, which does not turn the snapshot into the full log.

A snapshot at `version = 2` combined with events `3` and `4` yields the final state:

```text
Snapshot: quantity = 12, lastAppliedVersion = 2
    + event v3: -2
    + event v4: -1
    = quantity 9, lastAppliedVersion = 4
```

Replaying event `v2` by mistake produces the wrong result. Skipping `v3` also produces the wrong result. Thus **cut point and ordering** are core parts of the storage structure, not incidental details.

## 3. What Does Append-Only Really Mean?

A logical append-only log offers a contract: committed records are not mutated in place; new changes are added at the end of the sequence or of a defined *stream*. This aids traceability and replay, yet it does not mean bytes on disk never physically move. A storage engine may rewrite pages, merge segments, compress, tier, or compact data per policy.

### 3.1. Log Families to Distinguish

| Type | What Is Written? | Purpose | Can It Rebuild Business State Alone? |
| --- | --- | --- | --- |
| Domain event log | Business-meaningful changes, IDs, and ordering | Replay, integration, history | Yes, **if** all required changes and initial state are recorded |
| Database Write-Ahead Log (*WAL*) | Engine-internal operations needed for storage recovery | Transaction durability, crash recovery, replication | Usually not a business event API; do not treat as a domain event log |
| Audit log | Who did what, when, and with what outcome | Investigation, compliance, traceability | Only if contents are complete with a replay contract; usually do not assume so |
| Transactional outbox | Events destined for other systems, written in the same transaction as source state | Avoid losing message-publish intent if app crashes | Typically serves integration; may lack details needed to rebuild source state |
| Derived-data update log | Mutations for caches, search, projections | Replica synchronization | Depends on format, retention, and origin |

**WAL is not event sourcing.** A DB uses WAL to guarantee transactions even when the application issues plain `UPDATE`s. Conversely, an application can implement an event log in a SQL table inside a DB that itself runs on WAL. These operate at two different layers.

**Event sourcing is not mandatory** just because you keep an append-only log. A system may keep current state as its authoritative source and write changes to a full audit log in the same transaction. Treating a log as the sole source of truth requires guaranteeing full state reconstruction alongside event upgrade, retention, ordering, and conflict rules.

### 3.2. Why Not Overwrite Old Records to Fix Errors?

Suppose a transaction deducted 4 copies instead of 3. Directly editing the old event causes consumers that already read it—and snapshots built from it—to diverge from the rewritten history. Usually it is better to append an adjustment event `+1` citing its reason and referencing the erroneous event, when policy allows.

However, **append-only is no excuse to keep sensitive data forever**. When deletion or masking is required, designs must account for data scrubbing, compaction, retention bounds, encryption key management, and replicas. Business history and privacy/security obligations must be balanced in design.

## 4. Structure of a Reliable Log Record

An event containing only `"-3"` is far too ambiguous. To be readable and reconcilable years later, records need explicit metadata.

Logical example:

```json
{
  "eventId": "2f1fd683-7e52-45de-b859-9e6bc421f2e4",
  "streamId": "BOOK-JAVA",
  "streamVersion": 3,
  "eventType": "InventoryAdjusted",
  "schemaVersion": 1,
  "requestId": "d3ba6516-e5df-4a0f-bd1f-fb246a9d65f1",
  "delta": -2,
  "quantityAfter": 10,
  "occurredAt": "2026-11-21T09:30:00Z"
}
```

Field roles:

| Field | Role |
| --- | --- |
| `eventId` | Identifies a single event for deduplication or troubleshooting |
| `streamId` | Groups events belonging to an independently ordered unit |
| `streamVersion` | Monotonically increasing version to detect gaps or out-of-order entries within a stream |
| `eventType` | Semantic meaning of the change, decoupled from table names or serialization details |
| `schemaVersion` | Guides the decoder on interpreting that payload version |
| `requestId` | Links to a logical request to handle retries after timeouts |
| `delta` | Quantity change; type, bounds, and unit must be unambiguous |
| `quantityAfter` | Post-application check value; optional if the format defines invariants differently |
| `occurredAt` | Reference timestamp; **should not be used alone as global ordering** |

Across multiple streams, version `3` of `BOOK-JAVA` cannot be directly compared to version `3` of `BOOK-SQL`. If business logic requires cross-stream ordering, establish an explicit global sequencing or transaction boundary.

### 4.1. Event Keys, Ordering, and Version Gaps

For each stream, the simple contract is consecutive `v1, v2, v3, ...`. On append, accept an event only if its expected version matches the current version. On replay, the reader validates:

```text
snapshot.version = 2
expect next = 3
read event version 3 -> OK, expect 4
read event version 5 -> GAP (missing v4), halt and report error
read event version 3 -> DUPLICATE/OLD, do not blindly apply again
```

**Critical warning:** an auto-increment database ID **is not automatically commit order**. Two transactions may receive `id = 100` and `id = 101`, yet `101` commits before `100`; sequences can also leave gaps after rollbacks. Using `MAX(id)` as a checkpoint and skipping smaller IDs can miss late-committing transactions. Use per-stream sequential versions guarded on write, log-broker-committed offsets, or a snapshot protocol with an explicit **consistent cut**.

### 4.2. On-Disk Representation: Framing and Integrity

In a binary file, an illustrative frame looks like:

```text
+----------------- Header -----------------+---- Payload ----+
| magic | formatVersion | length | checksum | event bytes     |
+------------------------------------------+----------------+

magic         4 bytes: format identifier
formatVersion 2 bytes: payload interpretation version
length        4 bytes: payload size
checksum      4 bytes: CRC32C of payload
payload       length bytes: schema-defined data
```

Multi-byte fields must fix endianness; strings must specify charset (e.g., UTF-8). Readers must validate `length >= 0` and an upper bound **before allocating memory**, read exact byte counts, reject unknown headers/schemas, verify checksums, and validate business fields.

Checksums like CRC32C detect accidental write/transmission corruption; they **do not prove authenticity** against deliberate tampering. If tamper resistance is needed, use MACs/digital signatures, access controls, and proper key management.

For file-based logs, split data into size-bounded `segment` files with metadata so readers never scan one giant file from byte zero. You may keep an index mapping offsets or versions to file positions, ensuring the index can also be rebuilt or recovered consistently after crashes.

## 5. Appending to the Log: Atomicity, Ordering, and Durability

An append passes through at least four stages:

1. Receive command and validate permissions and business rules.
2. Write the event to a buffer, DB, or file.
3. Persist durably per the commit contract.
4. Return success acknowledgement to the client.

Do not confuse stage 2 with stage 3. A `write` or `flush` call can return while bytes still sit in OS or device caches. With plain files, design `FileChannel.force(...)` or equivalent sync calls and understand filesystem/hardware limits. With DBs, post-`COMMIT` durability depends on engine commit/WAL/replication settings and deployment topology.

### 5.1. Single Writer or Multiple Writers?

When concurrent threads/processes append, the system must protect version assignment and ordering:

- **Single writer per partition/stream:** serializes writes in one place, simplifying ordering while requiring failover handling.
- **Optimistic concurrency:** commands supply `expectedVersion`, appending only if source version still matches; otherwise return conflict and decide whether to retry.
- **Transactional lock:** DB locks the current row while updating head and inserting the event in one transaction.
- **Partitioned by stream:** different SKUs can write concurrently; operations touching multiple streams need dedicated transactions or coordination workflows.

Relying on an in-JVM `AtomicLong` fails across multiple processes or restarts. Version generators require durable state and proper concurrency control.

### 5.2. Crash Risks During Append

```text
Crash before writing any bytes:
    No new event; safe to retry using request ID.

Crash mid-header or mid-payload:
    File tail may contain an incomplete frame.

Crash after writing bytes but before durability boundary:
    Reader after restart may or may not see the event.

Crash after durable commit but before sending response:
    Client does not know if event was persisted; look up by request ID.
```

Recovery may discard an **incomplete tail** if the protocol establishes that unacknowledged tails were never confirmed and the writer halts at the valid commit point. Never silently skip a corrupted frame **in the middle** of a log and continue as if nothing happened; doing so breaks ordering, checksums, and invariants.

If `v4` was acknowledged yet `v3` is missing, recovery must treat this as an integrity failure or restore from another authoritative copy. "Reading 99% of events" is unacceptable when the missing 1% skews inventory counts.

### 5.3. Exactly-Once Effects and Idempotency

When a commit response is lost, clients may retry the same request. A common defense assigns a unique `requestId` to each logical command and persists it with the event. On retry:

- Look up the existing request and return the committed result after verifying matching actor and request parameters.
- If absent, execute under a uniqueness constraint or concurrency lock.
- On unique constraint conflict, roll back and query the committed result.

A log can record each event once via unique constraints, yet **downstream consumers** can still reprocess an event after a dropped ACK. Consumers therefore need their own idempotency, such as recording processed `eventId`s in the same transaction as projection updates.

## 6. What a Snapshot Is—and Is Not

A snapshot records valid state at a **cut point** of a log or state source. It typically includes:

- Stream or dataset identifier.
- Last applied version/offset **inclusive**.
- State values needed to resume computation.
- Snapshot schema/format version.
- Creation metadata, byte size, checksum, and encryption details.
- Verification/recovery metadata if stored externally.

Example:

```json
{
  "snapshotSchemaVersion": 1,
  "streamId": "BOOK-JAVA",
  "lastAppliedVersion": 2,
  "quantity": 12,
  "createdAt": "2026-11-21T10:00:00Z"
}
```

Replay semantics must be unambiguous: a snapshot with `lastAppliedVersion = 2` **already includes** `v1` and `v2`. Readers apply only events with version **strictly greater than 2** in order.

**A snapshot is not an independent backup.** Snapshots shorten state reconstruction time; if snapshot and log live on the same failing storage, both can be lost together. Backups require isolated copies, point-in-time recovery, access controls, key management, and restore drills.

### 6.1. Consistent Cut

Suppose a snapshot is taken while a writer concurrently commits `v5`. Outcomes:

- Snapshot reads state at `v4` and records checkpoint `4`: valid.
- Snapshot reads state at `v5` and records checkpoint `5`: valid.
- Snapshot reads **state including `v5` but records checkpoint `4`**: invalid; `v5` replays twice.
- Snapshot reads state at `v4` but records checkpoint `5`: invalid; `v5` is skipped.

Capture **state values and checkpoint from the same consistent slice**. For a single DB row holding `quantity` and `version`, one `SELECT` reading both columns from the same row inside a consistent snapshot suffices. Across multiple tables or streams, use an appropriate snapshot/repeatable-read transaction or a barrier/watermark protocol. Never use wall-clock timestamps as an exact cut point.

### 6.2. Full vs. Incremental Snapshots

- **Full snapshot:** writes complete state at a milestone. Simple recovery, higher I/O and storage cost.
- **Incremental snapshot/checkpoint:** stores only changes since the prior milestone. Lower incremental write cost, requires an intact **dependency chain** and ordered recovery rules.
- **Per-stream snapshot:** snapshots each SKU independently; convenient when streams are independent.
- **System-wide snapshot:** must preserve cross-dataset relationships, transactions, and aligned checkpoints. Snapshotting tables at arbitrary separate times can capture impossible states.

**Choose based on business invariants.** Transferring stock between two warehouses must decrement warehouse A and increment warehouse B together; snapshotting each warehouse at different moments skews total stock. System-wide recovery requires snapshots taken on a consistent cut including or excluding each cross-stream transaction atomically.

## 7. Safe Snapshot Creation and Publication Workflow

A snapshot pipeline may follow these steps:

1. Select a durably confirmed checkpoint and consistent state slice.
2. Build the snapshot in memory or a temporary file with schema version, applied milestone, and state payload.
3. Write completely and compute a checksum; never treat an incomplete file as a valid snapshot.
4. Perform read-back or post-write verification per reliability needs.
5. **Publish** the snapshot by updating the manifest/"current snapshot" pointer only after validation passes.
6. Retain previous snapshots at least until the new snapshot and recovery path are verified, per retention policy.
7. Only then consider pruning old logs if no consumer, audit obligation, or backup requires them.

### 7.1. Snapshots Inside the Same Database

If the current-state table updates `quantity` and `version` atomically, a snapshot table can be populated via `INSERT ... SELECT` on the same row. The DB reads a consistent row version within that statement.

```sql
INSERT INTO inventory_snapshots (sku, last_version, quantity)
SELECT sku, version, quantity
FROM inventory_heads
WHERE sku = 'BOOK-JAVA'
ON CONFLICT (sku, last_version) DO NOTHING;
```

Here `ON CONFLICT` is PostgreSQL syntax. If a writer updates the source concurrently, the snapshot captures value and version together under DB MVCC/statement snapshot rules. Verify continuity between the checkpoint and events selected for replay.

### 7.2. Snapshots in Files or Object Storage

When storing snapshots outside the DB, maintain a manifest:

```text
snapshotKey: inventory/BOOK-JAVA/v000004.snap
streamId: BOOK-JAVA
lastAppliedVersion: 4
snapshotSchemaVersion: 1
checksumSha256: <hash of the exact snapshot bytes>
status: VERIFIED
```

Workers write to a unique temporary key/name, verify stored bytes, and then update the manifest so readers select it. A JDBC transaction **does not** automatically roll back an external object upload. If the app crashes between upload and manifest update, recovery looks up the object and checksum under the deterministic key, completes publication, or cleans up orphans per workflow.

On filesystems, replacing snapshots commonly uses a temp file, data sync, and atomic `rename` if supported on the same filesystem. However, **atomic rename differs from post-power-loss durability**; directory/metadata sync depends on the platform. Never assume every OS or object store shares identical durability semantics.

### 7.3. Stream Checkpoints vs. Consumer Checkpoints

- A **stream snapshot checkpoint** records state applied up to stream version `V`.
- A **consumer checkpoint** records events processed up to offset `O`.

Do not assume `V = O` when they belong to different ordering spaces. For example, a dashboard consumer tracks broker offsets across many streams, whereas a stock snapshot tracks a single SKU's version. Before pruning old log segments, check **every consumer still needing events**, not just one stream's snapshot.

## 8. Replay: Restoring from Snapshot and Applying the Log Tail

Per-stream recovery flow:

```mermaid
flowchart TD
    A[Start stream recovery] --> B[Select VERIFIED snapshot]
    B --> C{Readable, checksum & schema valid?}
    C -- No --> D[Try older snapshot or alternative recovery source]
    C -- Yes --> E[Initialize state and lastAppliedVersion]
    D --> E
    E --> F[Read events with version > checkpoint]
    F --> G{Valid event ID, order, format, checksum?}
    G -- No --> H[Halt, raise error, investigate/restore]
    G -- Yes --> I[Apply event, verify invariants]
    I --> J{More events?}
    J -- Yes --> F
    J -- No --> K[Reconcile with head and publish recovered state]
```

If no valid snapshot exists, you can start from the baseline initialization event or baseline snapshot **when the full log history is intact**. Never treat "snapshot missing" as a reason to default stock to `0` blindly.

### 8.1. Java 17: Replay with Gap and Drift Detection

The pure Java example below assumes events for one SKU have been read from storage **sorted by ascending streamVersion**. It validates version continuity, arithmetic overflow, and non-negative inventory invariants.

```java
import java.util.List;

record InventorySnapshot(
        String sku,
        long lastAppliedVersion,
        long quantity
) {}

record InventoryEvent(
        String sku,
        long streamVersion,
        long delta,
        long quantityAfter
) {}

record RecoveredInventory(
        String sku,
        long version,
        long quantity
) {}

public final class InventoryReplayer {
    private InventoryReplayer() {}

    public static RecoveredInventory replay(
            InventorySnapshot snapshot,
            List<InventoryEvent> events) {

        if (snapshot.lastAppliedVersion() < 0 || snapshot.quantity() < 0) {
            throw new IllegalArgumentException("Invalid snapshot");
        }

        long version = snapshot.lastAppliedVersion();
        long quantity = snapshot.quantity();

        for (InventoryEvent event : events) {
            if (!snapshot.sku().equals(event.sku())) {
                throw new IllegalStateException("Event belongs to another stream");
            }

            long expectedVersion = Math.addExact(version, 1);
            if (event.streamVersion() != expectedVersion) {
                throw new IllegalStateException(
                    "Missing, duplicate, or out-of-order event at v"
                    + event.streamVersion());
            }

            quantity = Math.addExact(quantity, event.delta());
            if (quantity < 0 || quantity != event.quantityAfter()) {
                throw new IllegalStateException(
                    "Inventory invariant or quantityAfter mismatch");
            }

            version = event.streamVersion();
        }

        return new RecoveredInventory(snapshot.sku(), version, quantity);
    }
}
```

This code illustrates **replay verification**, not a full log engine. Prior to calling it, the read layer must verify checksums, schemas, sizes, signatures if present, permissions, and fetch events with `version > snapshot.lastAppliedVersion`. If newer events remain unread due to pagination, only publish state matching the checkpoint actually applied; never claim to be caught up without verifying the tail end.

To support idempotent duplicate handling in consumers, do not simply `continue` on any older version; check verified event IDs/checkpoints so out-of-order events or mismatched payloads with reused IDs are never masked. For strict authoritative streams, any gap must halt recovery.

### 8.2. Concrete Replay Example

```text
Snapshot: { sku=BOOK-JAVA, lastAppliedVersion=2, quantity=12 }

Event v3: delta=-2, quantityAfter=10  -> valid
Event v4: delta=-1, quantityAfter=9   -> valid

Result: version=4, quantity=9

If Event v3 is missing:
Event v4 arrives when expected=3 -> ordering error, DO NOT publish quantity=11.
```

Validating `quantityAfter` catches certain discrepancies even when quantities stay non-negative. However, it does not replace log authenticity verification; an attacker able to alter both events and verification fields could forge an internally consistent sequence.

## 9. SQL Example: Storing Head, Log, and Snapshots in One DB

To study transactional mechanics, current state, append-only events, and snapshots can live in one relational DB. This is **one implementation pattern**, not a requirement for every log-based architecture.

### 9.1. Illustrative PostgreSQL Schema

```sql
CREATE TABLE inventory_heads (
    sku         VARCHAR(80) PRIMARY KEY,
    quantity    BIGINT NOT NULL CHECK (quantity >= 0),
    version     BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE inventory_log (
    sku            VARCHAR(80) NOT NULL
                   REFERENCES inventory_heads(sku),
    stream_version BIGINT NOT NULL CHECK (stream_version > 0),
    request_id     UUID NOT NULL UNIQUE,
    delta          BIGINT NOT NULL CHECK (delta <> 0),
    quantity_after BIGINT NOT NULL CHECK (quantity_after >= 0),
    occurred_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (sku, stream_version)
);

CREATE TABLE inventory_snapshots (
    sku                  VARCHAR(80) NOT NULL
                         REFERENCES inventory_heads(sku),
    last_version         BIGINT NOT NULL CHECK (last_version >= 0),
    quantity             BIGINT NOT NULL CHECK (quantity >= 0),
    snapshot_format      SMALLINT NOT NULL DEFAULT 1,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (sku, last_version)
);

INSERT INTO inventory_heads (sku, quantity)
VALUES ('BOOK-JAVA', 10);
```

Here `inventory_heads` acts as a fast-read table and holds the per-stream update version. Events are appended in the same transaction as the head for reconciliation/reconstruction. If the head is meant to be a completely rebuildable cache, record **the initial 10 copies in the log or baseline snapshot v0** durably. Without an initial baseline, replaying deltas alone cannot derive initial stock.

Here foreign keys from log/snapshots to head assume active SKUs are not physically deleted before history retention expires. If heads must be deleted while preserving logs, redesign relationships/metadata rather than cascading deletes through history.

### 9.2. Updating Head and Appending Event Together

Selling three copies must update `inventory_heads` and insert one event **in the same transaction**:

```sql
BEGIN;

UPDATE inventory_heads
SET quantity = quantity - 3,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE sku = 'BOOK-JAVA'
  AND quantity >= 3
RETURNING version, quantity;

-- Assume version=1, quantity=7 returned.
-- If not exactly one row: ROLLBACK, do not INSERT event.

INSERT INTO inventory_log (
    sku, stream_version, request_id, delta, quantity_after
) VALUES (
    'BOOK-JAVA',
    1,
    '11111111-1111-4111-8111-111111111111',
    -3,
    7
);

COMMIT;
```

In application code, pass `version` and `quantity` into `INSERT` directly from `UPDATE ... RETURNING` rather than hardcoding illustrative values. If inserting into the log fails due to a duplicate request or DB error, rollback undoes the head update too. Under concurrent transactions for the same SKU, the DB coordinates row locks and isolation on `UPDATE`, assigning sequential versions per committed change.

Table constraints catch many bugs, yet cannot prevent other code paths from bypassing service rules if direct DB writes exist. When strict auditing is needed, restrict direct write privileges, centralize transaction APIs, use triggers or stored procedures as appropriate, and reconcile periodically.

### 9.3. Java/JDBC: Same Connection, Same Transaction

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class InventoryService {
    private final DataSource dataSource;

    public InventoryService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long adjust(String sku, long delta, UUID requestId)
            throws SQLException {
        if (delta == 0) {
            throw new IllegalArgumentException("Delta must be non-zero");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                long version;
                long quantityAfter;

                String update = """
                    UPDATE inventory_heads
                    SET quantity = quantity + ?,
                        version = version + 1,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE sku = ?
                      AND quantity + ? >= 0
                    RETURNING version, quantity
                    """;

                try (PreparedStatement statement =
                        connection.prepareStatement(update)) {
                    statement.setLong(1, delta);
                    statement.setString(2, sku);
                    statement.setLong(3, delta);

                    try (ResultSet rows = statement.executeQuery()) {
                        if (!rows.next()) {
                            throw new IllegalStateException(
                                "SKU not found or insufficient stock");
                        }
                        version = rows.getLong("version");
                        quantityAfter = rows.getLong("quantity");
                    }
                }

                String append = """
                    INSERT INTO inventory_log
                        (sku, stream_version, request_id, delta, quantity_after)
                    VALUES (?, ?, ?, ?, ?)
                    """;

                try (PreparedStatement statement =
                        connection.prepareStatement(append)) {
                    statement.setString(1, sku);
                    statement.setLong(2, version);
                    statement.setObject(3, requestId);
                    statement.setLong(4, delta);
                    statement.setLong(5, quantityAfter);
                    if (statement.executeUpdate() != 1) {
                        throw new SQLException("Failed to append event");
                    }
                }

                connection.commit();
                return quantityAfter;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

Notes:

- `PreparedStatement` binds parameters instead of concatenating user input.
- `UPDATE ... RETURNING` is PostgreSQL syntax; the snippet uses Java 17 text blocks. Other DBs/drivers may require different syntax or retrieval mechanisms.
- The DB enforces `quantity + delta >= 0` at update time. If `BIGINT` addition overflows, PostgreSQL raises an error and rolls back rather than silently wrapping.
- `version` and `quantityAfter` come from the update statement and are appended on the same `Connection` prior to `commit`.
- `UNIQUE(request_id)` prevents a retried request from appending a second event. On duplicate errors, roll back and **look up the existing result by request ID**, verifying matching SKU, delta, and actor. This snippet omits that idempotent lookup branch.
- On network loss during `commit`, calling `rollback` in `catch` does not prove the commit failed; callers must reconcile by `request_id` against the authoritative store.
- Never keep a database transaction open while exporting large snapshots or uploading to object storage; isolate those into separate workflows.

### 9.4. Creating a Snapshot and Reading the Log Tail

Persisting a snapshot inside the DB:

```sql
INSERT INTO inventory_snapshots (sku, last_version, quantity)
SELECT sku, version, quantity
FROM inventory_heads
WHERE sku = 'BOOK-JAVA'
ON CONFLICT (sku, last_version) DO NOTHING;
```

Restoring a SKU from its latest snapshot:

```sql
SELECT last_version, quantity
FROM inventory_snapshots
WHERE sku = 'BOOK-JAVA'
ORDER BY last_version DESC
LIMIT 1;
```

Assuming `last_version = 2` and `quantity = 12`:

```sql
SELECT stream_version, delta, quantity_after
FROM inventory_log
WHERE sku = 'BOOK-JAVA'
  AND stream_version > 2
ORDER BY stream_version ASC;
```

Readers must select a **verified** snapshot and read events from a consistent slice sufficient for the target milestone. If replaying concurrently with live DB writes, decide which target checkpoint you are reconstructing and read inside an appropriate snapshot transaction, or capture a target version and scan up to it. Never claim to have caught up to latest state if the source keeps receiving writes.

## 10. Log Cleanup: Compaction, Retention, and Recovery

Append-only logs grow over time. Snapshots, segmentation, and cleanup policies curb storage growth, yet **deleting old logs affects permissions, auditing, and recoverability**.

### 10.1. Compaction Is Not Arbitrary Deletion

A compaction process may:

- Collapse multiple events into a verified milestone snapshot.
- Retain events from the earliest replay point onward.
- Remove superseded duplicates or old segments **once assured** no consumers or retention rules require them.
- Preserve index/manifest metadata documenting what was compacted.

If the log serves as **business history or audit evidence**, a snapshot cannot answer "Who adjusted stock, when, and why?" You may need long-term retention or queryable cold storage; keeping only snapshots discards intermediate changes.

### 10.2. Preconditions Before Deleting Old Segments

A safe cleanup workflow checks:

1. Replacement snapshot or checkpoint is **durably persisted and verified by reading**.
2. Subsequent records remain intact to replay from that milestone.
3. No slow consumers lag behind or require replay from older offsets.
4. No retention, reconciliation, investigation, or legal hold mandates keeping history.
5. Backups, replicas, and restore procedures account for pruned segments.
6. Cleanup is stateful and retry-safe; never bulk-delete purely by age.

For example, if a `v100` snapshot exists while a consumer is still at `v80`, deleting `v81–v100` when that consumer cannot bootstrap from the snapshot leaves it unable to catch up. With multiple streams, track watermarks per consumer/partition and design bootstrap points accordingly.

### 10.3. Hot and Cold Log Tiers

Aged logs can move to object storage or cold archives alongside schema versions, indexes, and checksums. When historical inspection is needed, download segments, verify integrity, and spin up an isolated read view. Cold tiers carry distinct retrieval latency and fees; reflect them in recovery SLAs.

**Do not confuse snapshots with backups or archives:** snapshots optimize replay starting points; backups protect against loss; archives satisfy long-term low-access retention. All three can work together, each with different goals and deletion rules.

## 11. Schema Evolution: Old Logs and Snapshots Must Stay Readable

Append-only logs carry a vital trait: old events may be replayed long after the producing application version was upgraded. Renaming fields or enum values casually breaks replay even when stored bytes are intact.

Suppose version 1 emitted:

```json
{"schemaVersion":1,"type":"StockChanged","delta":-3}
```

Version 2 adds a reason:

```json
{"schemaVersion":2,"type":"StockChanged","delta":-3,"reason":"SALE"}
```

New readers must know how to interpret v1 events missing `reason`, e.g., assigning `UNKNOWN` if business rules permit—never fabricating `SALE` for all historical events. When schemas change units, field names, nested structures, or stream IDs, write tested converters and verify against sample datasets.

### 11.1. Compatibility Rules

| Change | Replay Risk | Mitigation |
| --- | --- | --- |
| Add optional field | Old reader ignores or rejects | Ignore unknown fields and supply defaults |
| Rename/change field type | New reader misparses old data | Versioned decoder or upcaster |
| Change event meaning | Same name computes different state | Introduce a new event type or explicit conversion |
| Add enum state | Old consumer does not recognize new code | Handle unknown values and coordinate rollout |
| Change time/money units | Silent miscalculations | Record units explicitly and validate on migration |
| Snapshot schema changes | Old snapshots fail deserialization | Versioned snapshot reader or rebuild from intact log |
| Prune old events too early | No source left to rebuild if decoder had bugs | Align retention with recovery and backups |

**Snapshots need their own versioning** separate from events: snapshots hold current state while events describe deltas. The two structures need not evolve at the same pace.

### 11.2. Asynchronous Rollouts Across Services

In multi-service environments, new writers may emit events while old readers still run. Maintain compatibility matching deployment strategy, test against historical data upfront, and use a schema registry if architecture warrants it. Active logs and cold archives often contain multiple coexisting schema versions.

If a v2 snapshot is written and recovery falls back to a v1 reader, decide upfront whether backward reads are supported. Never assume an application upgrade can roll back anytime once new data uses an incompatible schema.

## 12. Consistency Across Multiple Records and Systems

### 12.1. Multi-Stream Transactions

Suppose 3 copies move from warehouse A to warehouse B. Appending `-3` to log A and failing before appending `+3` to log B breaks total inventory.

Within one relational DB, update both heads and insert both events inside **one transaction**, acquiring locks in deterministic order to reduce deadlocks. Across two independent services/DBs, local transactions cannot span both. Use a stateful saga/workflow with completion criteria and compensation, or an explicit distributed transaction protocol. Snapshots across warehouses must also align on a meaningful cut if used for global inventory recovery.

### 12.2. External Events: Outbox and Consumers

When publishing events to a broker or search index:

```text
DB Transaction:
    update inventory_heads
    append inventory_log
    append outbox_events
COMMIT

Outbox worker:
    read outbox
    publish event
    await ACK
    mark progress

Consumer:
    check if eventId already processed
    update projection and checkpoint in same transaction
```

If the worker publishes an event and loses the ACK, it retries. A transactional outbox guarantees **publication intent commits atomically with source state**; it does not deliver end-to-end "exactly once" across systems. Consumers still need deduplication and ordering handling.

### 12.3. Read Freshness

Read snapshots or caches can lag behind the source log. For critical business checks like "are 3 copies still available to sell?", check the authoritative source atomically during the update rather than reading a stale reporting snapshot. A snapshot at `v100` does not stop a writer from having committed `v105`; it is a **historical milestone**, not a freshness guarantee.

## 13. Security, Retention, Privacy, and Integrity

Logs are invaluable for forensics, yet often hold more sensitive data than current-state tables because they preserve past values. Protections required:

- **Authorization:** separate permissions for appending, replaying, viewing history, exporting snapshots, pruning segments, and deleting data. Read access to current stock does not imply permission to read full history.
- **Encryption:** protect data in transit and at rest, retaining keys long enough to match log retention; snapshots and segments may span different stores.
- **Payload minimization:** exclude passwords, tokens, unnecessary personal data, or secret payloads from events ("putting everything in logs for debugging").
- **Integrity:** checksums catch accidental corruption; signatures/MACs guard against tampering; verify chain/manifest integrity per policy when stronger proof is needed.
- **Retention:** specify how long records stay, when compaction runs, when deletion occurs, and how rules propagate to backups, caches, replicas, and cold archives.
- **Data deletion requests:** cannot be satisfied by deleting only a current-state row if data remains in an append-only log. Plan upfront via data minimization, isolating PII outside events, re-encrypting/purging history per policy, and handling replicas.
- **Admin auditing:** log compaction and manifest edits must themselves be audited to avoid unmonitored deletion paths.

Using an append-only log **does not automatically provide tamper-proof immutability**. If legal or technical immutability is required, use dedicated write-once storage and independent controls rather than relying on an application convention that "only runs INSERT".

## 14. Performance: When Do Snapshots Pay Off?

Suppose replaying one event takes average time `t` and there are `N` events. Reconstruction time scales roughly with the number of applied events, excluding I/O, verification, and initialization. With a snapshot at version `S`, events to replay drop to roughly `N - S`.

```text
Without snapshot:
    [v1][v2][v3]...[v999999][v1000000] -> replay ~1,000,000 events

With snapshot at v999000:
    [snapshot v999000] + [v999001]...[v1000000] -> replay ~1,000 events
```

However, snapshots incur read/write, checksum, storage, and cleanup overhead. Snapshotting too often adds I/O and contention; snapshotting too rarely stretches recovery times. Measure and tune cadence to event rate, state size, target RTO, and growth.

### Metrics to Monitor

| Signal | What It Reflects |
| --- | --- |
| Append rate (events/s, bytes/s) | Write load and segmentation/I/O needs |
| p95/p99 commit confirmation latency | User-facing latency and fsync/transaction pressure |
| Replay duration, events replayed | Startup/recovery duration and snapshot effectiveness |
| Snapshot create/read/verify duration | Overhead of capturing and loading snapshots |
| Consumer/checkpoint lag | Whether slow consumers block log pruning |
| Gaps, checksum failures, invalid schemas | Risk of data loss or corruption |
| Log, snapshot, index, backup sizes | Storage cost and growth trajectory |
| Retries, duplicate events, deadlocks | Failure rates and write contention |
| Recovery drill RTO/RPO | Real-world post-failure recoverability |

Loading a huge snapshot can be slower than replaying a few thousand tiny events; base decisions on measurements. For per-stream snapshots, watch tiny-file proliferation and metadata overhead; for system-wide snapshots, watch write duration and consistent-cut coordination.

### 14.1. Indexing and Partitioning

In SQL log tables, primary key `(sku, stream_version)` supports reading a SKU's tail in version order. If frequent lookups query by `request_id`, the unique constraint also creates a lookup index in most DBs. Extra indexes slow appends, so add them sparingly.

For file logs, segment indexes jump directly to offsets; in partitioned brokers, ordering is typically guaranteed **within a partition**, not globally across all partitions. Pick partition keys matching invariant and ordering boundaries.

## 15. Common Mistakes

| Mistake | Why It Breaks | How to Avoid |
| --- | --- | --- |
| Treating `MAX(auto_increment_id)` as global commit order | IDs can be assigned before commit, leaving gaps/out-of-order commits | Use per-stream versions or offsets/consistent cuts with explicit contracts |
| Capturing snapshot state and checkpoint at different times | Replays events twice or skips events | Capture atomically from a consistent cut |
| Writing frames without length/checksum/bounds | Undetected truncated files, risk of huge allocations | Framing, bounds validation, checksums, and limits |
| Equating `flush` with durable commit | Bytes may still sit in caches | Use verified DB/filesystem durability primitives |
| Letting multiple writers increment versions in RAM | Races and lost ordering on restart | Durable locks, transactions, or sequencers |
| Mutating old events to "fix history" | Snapshots and consumers diverge | Append compensating adjustment events per contract |
| Deleting logs right after taking a snapshot | Consumers, audits, or backups may still need old logs | Check watermarks, retention, and restore drills |
| Treating snapshots as independent backups | Losing the storage loses both log and snapshots | Maintain separate backups and run restore drills |
| Ignoring schema versions | New code misinterprets legacy events | Versioned event and snapshot decoders |
| Retrying after timeout without request ID | Risks applying business actions twice | Unique `requestId` and commit lookup |
| Recovering by skipping corrupted mid-log events | Breaks state completeness and ordering | Halt, raise error, restore from trusted copy |
| Retaining PII forever because log is append-only | Violates deletion and data-minimization policies | Plan retention, access control, and minimization upfront |

## 16. Comprehensive Hands-On Lab

Build a Java 17 + PostgreSQL prototype managing per-SKU inventory. Start with one SKU, then expand to multiple SKUs. You do not need to write a full binary storage engine if the goal is learning transactions and replay.

### Part A — Write Setup and Verification

1. Create `inventory_heads`, `inventory_log`, and `inventory_snapshots` per the example.
2. Seed initial stock `10` and durably record baseline initialization/snapshot `v0`.
3. Apply changes `-3, +5, -2, -1`, observing `version` increment from 1 to 4.
4. Confirm final `quantity` is 9 and every event has the right `quantity_after`.
5. Attempt to subtract stock below zero; the transaction must not emit a new event.
6. Resend an identical `requestId`; business state must not mutate a second time.
7. Run two concurrent requests against the same SKU; verify no duplicate versions or negative quantities.
8. Inject a failure in `INSERT inventory_log` after updating the head; verify full rollback.

### Part B — Snapshots and Replay

1. After version 2, create snapshot `{last_version: 2, quantity: 12}`.
2. Read `v3` and `v4` in order and replay to recover quantity 9.
3. Remove `v3` from test data: the reader must halt on the version gap rather than silently returning a result.
4. Inject a duplicate or out-of-order event: the reader must detect it.
5. Corrupt snapshot `quantity` without changing its checkpoint: catch via checksum/authoritative reconciliation rather than trusting the file blindly.
6. Repeatedly take snapshots while a writer is active, confirming `quantity` and `last_version` always reflect the same slice.
7. Replay up to a fixed target version while the DB continues receiving new writes.

### Part C — Fault Injection and Recovery

1. Write a test file with framed records containing header, length, payload, and checksum.
2. Truncate the file mid-final-frame: reader flags incomplete tail and recovers only per policy.
3. Flip one byte in a middle frame: reader halts on checksum mismatch without skipping past it.
4. Simulate worker crash after writing an external snapshot before updating the manifest; resume by deterministic key and verify checksum.
5. Back up logs alongside snapshots and schema versions, restore, and reconcile against head.
6. Define log-pruning rules when a consumer remains at an earlier checkpoint.

### Part D — Performance Evaluation and Design Decisions

| Benchmark / Check | What to Record |
| --- | --- |
| Replay without snapshot | Event count, duration, and memory usage |
| Replay with snapshot | Snapshot milestone, tail events replayed, duration |
| Snapshot creation | Size, write duration, and verification duration |
| Concurrent writes | Conflict count, p95/p99 commit latency, version continuity |
| Log growth | Bytes/event, daily size, index overhead |
| Post-failure recovery | Last confirmed event, valid tail, potential data loss window |

### Self-Evaluation Questions

1. How do domain event logs and database WALs differ in purpose?
2. Why does append-only not mean bytes on disk stay physically immutable forever?
3. Which events are already included in snapshot `v100`, and from where must replay start?
4. Why is reading state at `v101` while recording checkpoint `v100` a bug?
5. Why is `MAX(id)` on a SQL sequence insufficient as a global commit watermark?
6. Can an event with a valid CRC still cause a business error or duplicate processing?
7. If connectivity drops right at `COMMIT`, what determines whether to re-append?
8. After taking a snapshot, what conditions must hold before deleting old log segments?
9. Does storing snapshots on the same disk as the log protect against disk failure?
10. When event schemas evolve, how must legacy readers, old snapshots, and cold archives be handled?
11. Why is a shared transaction required when transferring stock between two SKUs or two tables?
12. If a consumer receives an already-processed event after a dropped ACK, what prevents double-counting stock?

This lesson is complete when you can explain and verify the cycle **log records changes → snapshot anchors state at a milestone → tail replay restores state**, while articulating durability, ordering, consistency, and retention conditions. Appending and snapshotting are only reliable with explicit contracts for **versions, commits, formats, failures, recovery, security, and data lifecycle**.
