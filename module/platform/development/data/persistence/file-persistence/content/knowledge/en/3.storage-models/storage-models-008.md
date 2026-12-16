# Designing Deletion Records and Data Lifecycle

In a file-based data store, deleting a record is not as simple as calling `Files.delete()` on the file holding that record. When an application deletes an object, several components may still hold copies: snapshots, logs, indexes, in-memory caches, backups, or exported replicas. Deleting only the current file means restoring an older snapshot can bring the data back. Removing traces too early also strips the system of the ability to tell a never-existent record apart from a deleted one.

One solution is writing a **tombstone** (a deletion marker record). A tombstone signifies that an identifier was deleted at a specific version or sequence position. The application uses this marker to hide the record from normal queries, prevent stale data from being replayed, and decide when physical purging is safe. Tombstones are part of the storage model, so they must be designed alongside record formats, logs, snapshots, backups, and recovery rules.

In Java, `Path` and `Files` help organize data files; `FileChannel` supports writing, locking, and sync requests; versioning, sequence numbers, and integrity checks determine which states remain valid after a failure. This lesson focuses on managing the lifecycle from when a record is active, to being marked deleted, reaching retention expiration, and being physically purged.

## 1. Logical Deletion vs. Physical Purge

Two operations are often loosely called "deletion" yet serve different goals:

- **Logical delete:** records that the record is no longer considered active. Data may remain on disk to support recovery, auditing, synchronization, or retention compliance.
- **Physical purge:** removes data from storage locations within managed scope according to a defined policy. Depending on device and filesystem, unlinking a filename does not mean every old bit is immediately overwritten.

For example, a customer record might transition from active to deleted. Normal queries no longer return that record, yet the log keeps a deletion event so that when restoring an older snapshot, the system knows to keep the record deleted. After the recovery window expires, data can enter the purge pipeline. Tombstones can remain in compacted form until every old copy capable of resurrecting the data has expired.

| Aspect | Logical Delete | Physical Purge |
|---|---|---|
| Purpose | Change business state and block normal access | Remove data from designated storage regions |
| Primary data | May remain for recovery or reconciliation | Content within purge scope is removed per policy |
| Reversibility | May allow restoration within a defined window | Usually irreversible if no copies remain |
| Impact on backups | Tombstones must be applied when restoring old backups | Backups holding data may need to expire, be rewritten, or be handled separately |
| Completion proof | Tombstone written and confirmed per protocol | Purge steps and verification checks completed |

Do not treat `Files.delete(path)` as the whole data deletion workflow. This method removes a file entry according to filesystem semantics; it does not automatically update logs, snapshots, backups, indexes, or external replicas.

## 2. What Does a Tombstone Represent?

A tombstone is an event or state record meaning: **this identifier was deleted at this version**. It needs enough information for the system to identify the deleted object, the ordering of the delete operation, and the data version it targets.

A reference structure:

```json
{
  "recordType": "TOMBSTONE",
  "formatVersion": 1,
  "key": "customer:42",
  "generation": 3,
  "targetRevision": 12,
  "sequence": 781,
  "deletedAt": "2026-12-09T02:30:00Z",
  "requestId": "delete-req-9f21"
}
```

Field meanings:

- `recordType` distinguishes deletion events from ordinary data records.
- `formatVersion` specifies how to decode the tombstone.
- `key` is the stable identifier of the deleted object.
- `generation` distinguishes separate lifecycles if a key can be recreated.
- `targetRevision` indicates which data version the delete targets.
- `sequence` is the ascending order in the log or data store.
- `deletedAt` serves auditing and retention calculation; it should not be the sole source for determining update order.
- `requestId` helps detect duplicate requests when callers retry after timeouts.

Not every system needs all of these fields. Choose the minimal set sufficient for recovery and policy enforcement. For example, a single-process store might only need key, generation, and sequence. With multiple write sources or replicas, source info, versions, or transaction IDs may be needed.

Never rely solely on timestamps to decide which record is newer. Clocks across machines can drift, system time can be adjusted, and two events can share the same timestamp resolution. Store-assigned sequence numbers, ascending revisions, or an explicit version comparison rule are far more reliable for application order.

`deletedAt` should also not automatically equal the purge timestamp. Logical deletion time, recovery window expiration, and physical purge time are three distinct milestones. If retention policy needs a separate eligibility timestamp, express it explicitly—such as `purgeEligibleAt`—and compute it per published policy.

## 3. Record Lifecycle

A common lifecycle can be described with the following states:

```text
             create / write
   [ABSENT] --------------> [ACTIVE]
                               |
                               | write tombstone and confirm
                               v
                          [TOMBSTONED]
                               |
                               | retention expired, no hold,
                               | all old copies handled
                               v
                        [PURGE_ELIGIBLE]
                               |
                               | purge data and verify
                               v
                           [PURGED]
```

Operational meaning of states:

| State | Meaning | Read and Write Rules |
|---|---|---|
| `ABSENT` | No record or evidence of existence | Can be created if identifier is not held by an active tombstone |
| `ACTIVE` | Record is active | Queried and updated by revision |
| `TOMBSTONED` | Logically deleted | Hidden from normal queries; stale updates cannot resurrect it |
| `PURGE_ELIGIBLE` | Eligible to begin purging | Must check retention, legal holds, and related copies before deleting |
| `PURGED` | Content in purge scope has been processed | Retain minimal proof or marker if needed to prevent old data resurrection |

`PURGE_ELIGIBLE` indicates eligibility, not proof that purging finished. If the process stops mid-file deletion, the next run must be able to resume or verify status without prematurely marking it complete.

Some systems require additional states such as `LEGAL_HOLD`, `PURGING`, or `RESTORE_PENDING`. Holds can be modeled as an independent attribute rather than a mutually exclusive state; what matters is that every transition into purging checks for holds. If an object is held under legal or business requirements, the scheduler must not purge it even after normal retention expires.

## 4. Persist Tombstones Before Confirming Deletion

If an application deletes the data file first and writes the tombstone afterward, a crash in between can leave the system with neither data nor any indication the record was deleted. Conversely, if the tombstone is written and confirmed before cleaning up data, recovery knows to continue treating the record as deleted.

A safe sequence is typically:

1. Acquire a lock or coordination mechanism to serialize changes for that identifier.
2. Read current state and revision; verify the delete request is still valid.
3. Construct a tombstone containing key, generation, target revision, and new sequence.
4. Write the full tombstone to the log or state file.
5. Request data sync per the store's durability guarantee, such as `FileChannel.force(true)`.
6. Only after writing and syncing succeed, confirm the delete request as accepted.
7. Clean up active data or move data to a pending-purge region per policy.

If the sync step fails, the application must not return a "durably deleted" status. It can return an error so the caller retries. Because responses can be lost after a successful write, deletes should be idempotent: retrying with the same `requestId` or same delete target must not produce multiple divergent business effects.

Writing a tombstone is a data transaction. If deleting an object affects multiple files or indexes, define the transaction boundary. You can write a primary deletion event containing a transaction ID and rebuild indexes from the log; or use prepare/commit records so recovery knows whether the transaction completed. Never assume multiple `Files.delete()` calls across multiple files form an atomic transaction.

## 5. Log Format and Validating Deletion Records

Tombstones are commonly appended to a log to preserve change history. A record can have a binary frame containing length, payload, and checksum:

```text
+----------+----------------------+------------+
| length   | tombstone payload    | checksum   |
+----------+----------------------+------------+
```

The `length` field gives the payload byte count; checksum detects altered or truncated payloads. Payloads can be UTF-8 JSON or a versioned binary format. On read, the application should:

- Verify length is within allowed bounds before allocating memory.
- Verify enough bytes exist for payload and checksum.
- Check `formatVersion`, event type, and required fields.
- Validate key, generation, revision, and sequence.
- Detect duplicate, regressive, or skipped sequences per store rules.
- Never apply an incomplete record as a committed deletion event.

The following example illustrates framing and appending a serialized tombstone to a log. The code assumes the application already holds an in-JVM lock for the corresponding store; the inter-process lock file has a stable name and all writers follow the same protocol.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32C;

static byte[] frame(byte[] payload) {
    CRC32C crc = new CRC32C();
    crc.update(payload, 0, payload.length);

    ByteBuffer frame = ByteBuffer.allocate(
            Integer.BYTES + payload.length + Integer.BYTES);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.putInt((int) crc.getValue());
    return frame.array();
}

static void appendTombstone(
        Path journal, Path lockPath, byte[] encodedTombstone)
        throws IOException {
    byte[] bytes = frame(encodedTombstone);

    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock();
         FileChannel log = FileChannel.open(
                journal,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE,
                StandardOpenOption.APPEND)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            log.write(buffer);
        }
        log.force(true);
    }
}
```

The method accepts `encodedTombstone` already serialized and validated by the caller. `frame` adds length and CRC32C. `appendTombstone` locks a separate stable file, writes the entire frame, and requests log sync before returning. In production implementations, add an in-JVM lock because overlapping file lock regions in the same process can throw `OverlappingFileLockException`; create parent directories, bound payload size, and handle filesystems where locking is unsupported.

`CRC32C` is available since Java 9. If the application must run on Java 8, use `CRC32` or a compatible checksum library, and fix the algorithm in the format specification so every program version computes and checks identically.

During recovery, if the end of the log is truncated, stop at the last valid record boundary and handle the tail per policy. If a checksum fails mid-log, do not arbitrarily skip it and apply later events because they may depend on lost state. Preserve the corrupted file for investigation and recover from a verified snapshot or backup.

## 6. Reading Data When Tombstones Exist

When building current state from snapshots and logs, the application must merge events in deterministic order. For the same key and generation, the record with the newer sequence or revision determines current state under the chosen conflict rule.

Example:

| Sequence | Event | Revision | Result After Applying |
|---:|---|---:|---|
| 100 | `PUT customer:42` | 10 | Active record |
| 108 | `UPDATE customer:42` | 11 | Active record at revision 11 |
| 115 | `DELETE customer:42` | 12 | Tombstone takes effect; record hidden |
| 117 | `UPDATE customer:42` | 11 | Rejected as stale update |

Normal queries should exclude tombstoned records. Administrative or recovery operations can read tombstones for auditing, retention processing, or state inspection. Never return deleted data to normal read paths merely because an old payload file still sits on disk.

If a snapshot holds an `ACTIVE` record while a newer log has a matching tombstone, the final state must be `TOMBSTONED`. If the snapshot already includes tombstones through sequence 115, only events after 115 need replaying. This is why snapshot and log sequences must be managed consistently.

## 7. Preventing Old Data Resurrection

A common bug occurs when tombstones are discarded before every old copy becomes ineligible for replay. Then an old snapshot or backup can contain an active record while the system lacks a deletion marker to override it. Deleted records reappear even though users never recreated them.

To prevent this scenario:

1. Tie tombstones to a specific key and generation.
2. Use sequences or revisions to distinguish newer operations from older ones.
3. When restoring a backup, replay tombstones ordered after the snapshot before opening queries and writes.
4. Retain tombstones until every snapshot, segment, replica, or backup usable for recovery already reflects the deletion state or has expired per policy.
5. If tombstones must be compacted out of detailed logs, retain watermarks or compact markers sufficient to block re-importing old data.

### Recreating the Same Identifier

Some domains allow recreating an object with the same key after deletion. In that case, an old tombstone must not shadow the valid new record, nor should the new record legitimize a stale update.

Use a monotonically increasing `generation` whenever a new lifecycle begins. For example, `customer:42` in generation 3 was deleted; if recreation is permitted, the new record uses generation 4. The generation-3 tombstone applies only to generation 3. A stale update event targeting generation 3 cannot overwrite generation 4.

If key reuse is disallowed, keep the deleted identifier as a reserved key or purged marker per policy. Rules must be explicit so two processes do not recreate the same identifier after tombstones are collected.

### Concurrent Deletion and Updates

Suppose one process reads revision 11 to update, while another process deletes the record at revision 12. If the update writes later without checking revision, it can resurrect the record. Use locking or revision-based compare-and-set: an update succeeds only if the current revision still matches what it read and the state is not tombstoned. Deletes must likewise verify target revision and advance sequence under the same protocol.

Never rely solely on file modification times to arbitrate races. Timestamps can collide or skew; rules based on sequences, revisions, generations, and locks are far more testable.

## 8. Organizing Files by Lifecycle

In a file-based store, storage areas can be organized by role:

```text
store/
├── active/
│   └── customer-42.json
├── journal/
│   └── segment-000781.log
├── snapshots/
│   └── snapshot-000750.json
├── tombstones/
│   └── delete-index.jsonl
├── pending-purge/
├── backups/
└── locks/
    └── store.lock
```

This is a reference layout. Tombstones can reside in the shared journal rather than a separate directory; snapshots can also store deletion states alongside active states. Pick a single source of truth or specify clearly how derived indexes are rebuilt. If both writing tombstones to the journal and updating a separate `tombstones/` file, define which file is authoritative and how to reconcile drift if the process stops between the two operations.

A simple approach treats the event journal as the authoritative source, while `active/`, indexes, and tombstone lists are rebuildable derived data. Then deletion events are written once to the journal; remaining structures update according to applied sequences. If the process stops mid-way, the next startup replays the journal to rebuild derived structures.

Filenames should be based on normalized keys or internal IDs, never raw user-entered strings. When mapping keys to paths, prevent path traversal and ensure normalized paths remain inside the store's root directory. Never let a key containing `../` or path separators write or delete files outside the storage area.

## 9. Retention, Recovery Windows, and Legal Holds

After a tombstone is written, data may continue existing for a period to support accidental-delete recovery, auditing, or retention requirements. The store needs clear policies on:

- Recovery window allowing deletion undo.
- Retention period for logs and snapshots.
- Backup retention period and how backups containing deleted data are handled.
- Legal hold or investigation conditions that pause purging.
- Related data components to delete alongside the primary object, such as indexes, attachments, caches, and exports.
- Who or which process is authorized to approve and execute purging.

Do not hardcode retention periods as scattered constants in source code. Place policies in one versioned location, record effective timestamps, and clarify how policy changes apply. When retention changes, specify whether the new policy applies retroactively to previously deleted records or only to new deletions.

`deletedAt` marks when the deletion event was recorded. `purgeEligibleAt` can be computed from `deletedAt` plus the recovery window, yet the purge job must still check holds and dependent conditions. Reaching a timestamp does not mean all purge criteria are satisfied.

## 10. Safe Purging and Tombstone Garbage Collection

Purging may involve multiple steps: removing data from active storage, cleaning indexes, deleting auxiliary files, expiring backups, updating snapshots, and finally compacting or removing detailed tombstones. These steps may not be atomic across the whole store. Therefore, the workflow needs progress state and safe idempotent re-execution.

A reference workflow:

1. Select tombstones past their eligibility window with no legal hold.
2. Check that no active transaction or job is using the object.
3. Verify all replicas or legacy import sources have received the deletion state, if applicable.
4. Identify backups still holding the payload and handle them per retention policy.
5. Move the object into `pending-purge` or record a purge-started event so work can resume after a crash.
6. Delete the payload and derived files within scope; check results and record per-component errors.
7. Record a purge-completed event or corresponding state after mandatory steps are verified.
8. Collect detailed tombstones only when every old data source capable of resurrecting the record has been handled; retain watermarks if needed.

If the process stops during step 6, the next run inspects each component: missing files count as done, remaining files are retried per policy, permission or I/O errors remain incomplete for handling. `Files.deleteIfExists()` helps with idempotent retries, but does not replace error logging and verifying the full purge scope.

### When Can Tombstones Be Discarded?

Never discard a tombstone merely because it is old or recorded in the current snapshot. Define a **garbage-collection watermark**: every snapshot and log allowed for recovery already includes the deletion event, or precedes a boundary where recovery is required to reapply tombstones.

If offline backups might be restored months later, tombstones must be retained or tracked in an independent deletion ledger during that span. One option is that restoring any backup always replays the latest deletion ledger before opening the service for queries. Then detailed tombstones and watermarks can be managed independently, provided the ledger is never lost alongside old backups.

## 11. Backups and Restoring After Deletion

Backups may contain payloads of deleted records because copies were taken before deletion occurred. Thus, the restore workflow must enforce a policy for applying deletion state. A reference workflow:

1. Restore the snapshot into a staging area before allowing the application to serve queries.
2. Verify checksums, format version, and snapshot consistency.
3. Read logs or the deletion ledger with sequences newer than the snapshot.
4. Apply tombstones by key, generation, and revision.
5. Re-verify indexes and derived data so they do not reference deleted records.
6. Publish the restored store only after reaching the required watermark and passing validation.

If a backup is restored without replaying tombstones, deleted data can reappear. Therefore, explicitly track which backup pairs with which logs, the snapshot's highest sequence, and where the deletion ledger lives. Never delete the ledger before old backups expire or are processed through a controlled restore workflow.

If policy requires removing data from backups as well, specify how to do so for each backup type. For immutable backups, you may have to wait out retention expiration or rewrite a sanitized backup; never claim purging is complete while copies outside control boundaries still contain payloads required by policy to be erased.

## 12. Deleting a File Is Not Secure Overwriting

`Files.delete(path)` removes a file entry according to filesystem semantics. You cannot assume old content is immediately overwritten. SSDs use wear leveling, remapping, and garbage collection; overwriting the same path does not guarantee writing to the exact old physical cells. Filesystem snapshots, backups, journals, or storage controllers may also retain data.

When requirements call for making data unrecoverable, distinguish:

- **Application removal:** data no longer appears in queries or APIs.
- **Managed-store purge:** files and copies within managed boundaries are handled per policy.
- **Device-level secure erasure:** stricter technical requirements depending on hardware, filesystem, and encryption mechanisms.

For data encrypted from inception, destroying the per-object or per-region encryption key (*crypto-erasure*) can be an option when key architecture supports it. This requires ensuring no recoverable key copies remain and that data was encrypted with the proper key from the start. Destroying a key shared across many objects makes unrelated data unreadable; therefore, key scopes must be designed carefully.

Do not place unnecessary sensitive data inside tombstones. Tombstones may outlive payloads to prevent resurrection, so store only internal identifiers, versions, sequences, and minimal policy metadata. If the key itself is sensitive data, consider using surrogate identifiers or keyed hashes instead of storing personal info directly.

## 13. Testing Lifecycle and Failure Points

Tests must cover both business state and file state after every step. Use separate temporary directories per test to avoid affecting real data.

| Scenario | Outcome to Verify |
|---|---|
| Delete an active record | Tombstone written and confirmed; normal queries no longer return the record |
| Resend the same delete request | Idempotent result with no duplicate side effects |
| Crash before tombstone is synced | Application does not report durable deletion; recovery handles incomplete record per rule |
| Crash after tombstone is synced, before deleting payload | Record stays hidden; cleanup job can resume |
| Log has truncated tail | Only valid records applied and tail handled cleanly |
| Stale update arrives after tombstone | Update rejected by revision/generation |
| Allowed key recreation | New generation becomes active without old-generation tombstone shadowing it |
| Purge interrupted mid-way | Next run resumes and does not mark complete prematurely |
| Legal hold active | Does not transition to purge |
| Restore old backup | Newer tombstones applied before opening service |
| Tombstone garbage collection | No permitted snapshot, replica, or backup can resurrect data |
| File deletion fails due to permissions or I/O | Incomplete status recorded and retryable |

Also test consistency across logs, snapshots, indexes, and data directories. A valid tombstone in the log while an index still returns the deleted record is a lifecycle bug. Likewise, deleting a payload successfully while leaving no trace for restores to block old data from coming back is a design flaw.

## 14. Design Checklist

Before implementing tombstones and purging, answer these questions:

- Which identifier is marked deleted: key, generation, or a specific version?
- Which authoritative data source holds tombstones, and what is its format version?
- Which sequence or revision determines event ordering?
- When is the application allowed to confirm a delete request succeeded?
- How are late updates or duplicate delete requests handled?
- Where are recovery windows, retention, and legal holds checked?
- How are snapshots, logs, replicas, indexes, and backups synchronized with deletion state?
- Which condition determines when a tombstone is safe to garbage-collect?
- Which files and copies does purging cover, and how is completion verified?
- Does the restore workflow apply the deletion ledger before opening queries?

A small file store can start with an append-only log containing `PUT` and `DELETE` events, periodic snapshots, and a restore procedure replaying events in sequence order. When retention expires, a purge task can delete payloads and compact logs after snapshots and backups are handled. Larger stores may need generations, watermarks, multiple segments, legal holds, and an independent deletion ledger.

Tombstones allow a system to remember a deletion event after original data is no longer active. Data lifecycle rules define when that event takes effect, when payloads can be purged, and when deletion markers can be collected. When these milestones are managed with revisions, sequences, retention policies, and clear recovery procedures, a storage system can handle repeated deletes, mid-operation crashes, and backup restores without accidentally resurrecting deleted data.
