# Ensuring Idempotent Apply and Undo Operations

A multi-file transaction may be interrupted after replacing some files but before completing the remaining ones. When the application restarts, recovery must decide whether to continue applying the missing parts (roll-forward) or revert the changes already made (rollback). Recovery itself may also stop again and have to rerun. Therefore, every apply or undo step must be designed so that repeated execution does not alter the already-achieved outcome.

An **idempotent** operation has the same observable result whether executed once or multiple times with the same identifier and the same inputs. In file-based storage, this typically requires transaction IDs, expected before/after states, checksums, immutable backups, a journal, and replacement steps capable of recognizing completion.

Idempotency does not by itself create multi-file atomicity. It lets recovery resume safely after a crash, while the consistency observed by readers still requires publication pointers, immutable generations, locks, or a reader-aware protocol. This lesson explains how to design both roll-forward and rollback paths so they can rerun after a process stops at any boundary.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage in Java using `Path`, `Files`, record formats, directory layout, atomic writes, fsync, inter-process locking, integrity checks, crash recovery, and backups. The examples use Java 11 or later; transaction journal and manifest codecs are application-provided components.

## Objectives

After this lesson, you will be able to:

- Explain idempotency in apply, undo, and recovery.
- Distinguish retrying the same transaction from creating a new transaction.
- Design transaction IDs, idempotency keys, and input fingerprints.
- Store before-images, after-images, checksums, and preconditions for each file.
- Build a state machine with durable commit/abort decisions.
- Apply each replacement in a way that detects prior completion.
- Undo safely without overwriting changes from a newer owner.
- Run recovery repeatedly and handle ambiguous states.
- Use journals, `FileLock`, and JVM locks to coordinate processes.
- Test crashes after every apply/undo step and prove stable outcomes.

## 1. Why Must Recovery Be Idempotent?

Suppose a customer address change transaction needs to update three files:

~~~text
customers/C-1001.json
indexes/by-city.idx
manifest.json
~~~

The writer replaced the customer profile and index, then stopped before writing the manifest. When recovery runs, it cannot assume the entire transaction has not run yet. The first two files may already be in the new state.

If recovery blindly re-executes commands, it might:

- Replace an already-correct file with a temporary file that no longer exists.
- Append the same journal record multiple times.
- Increment a counter or sequence a second time.
- Delete a file recreated by another process.
- Restore an old before-image over a valid newer change.

Recovery must compare the current state of each artifact against the states expected by the transaction. If an artifact is already in the target state, mark that step complete. If the artifact is still in the source state, apply the change. If it is in a third, unexpected state not predicted by the transaction, halt and report a conflict rather than overwriting.

## 2. Idempotency Does Not Mean Every File API Is Inherently Idempotent

Different file APIs behave differently when called again:

| Operation | Safe to Call Again? | Reason |
|---|---|---|
| Overwrite the same bytes to the same file | Can yield the same content, but needs concurrency control and truncation | A partial write can leave mixed contents. |
| Append a record | Usually no | Retrying can create duplicate records. |
| Create file with `CREATE_NEW` | Not in the sense of repeated success | Subsequent call gets `FileAlreadyExistsException`. |
| Move temp file to target | Not automatically | Subsequent call may find the source gone. |
| Delete file | Can be designed idempotently via `deleteIfExists` | Must still verify the transaction owns the file. |
| Restore backup by copying | Not automatically | Could overwrite a newer state. |
| Write `COMMIT` to journal | Not automatically | Blind retry can create duplicate commit records. |

Therefore, you cannot simply pick an API and call it idempotent. Idempotency is a property of the **protocol**: identifying the transaction, checking before/after states, handling retries, and recording progress.

## 3. Defining Before and After States for Each File

For every file modified by a transaction, record its expected states:

- Did the file exist before the transaction?
- If so, what was the prior checksum or version?
- What checksum/version should the new file have?
- Where is the staging file located?
- Where is the before-image stored if rollback is needed?
- Must the file be created, replaced, or deleted?

Example metadata for a file replacement:

~~~json
{
  "transactionId": "tx-7b2d...",
  "operation": "REPLACE",
  "target": "customers/C-1001.json",
  "beforeExists": true,
  "beforeSha256": "sha256:old...",
  "afterSha256": "sha256:new...",
  "stagedPath": "staging/tx-7b2d/customer.json",
  "backupPath": "backups/tx-7b2d/customer.json"
}
~~~

Recovery compares the actual content against the two known states:

| Current Target State | Interpretation | Apply |
|---|---|---|
| Hash equals `afterHash` | Replacement already completed | Skip as already applied. |
| Hash equals `beforeHash` | Not yet applied | Verify staged file then replace. |
| Missing, `beforeExists=false` | Initial state of a new file | Verify staged file then create. |
| Missing, `beforeExists=true` | Unexpected data loss or another protocol step | Halt, report conflict/recovery error. |
| Hash differs from both `beforeHash` and `afterHash` | External modification or corruption | Halt, do not overwrite. |

Hash comparisons must use a consistent algorithm and encoding. For large files, compute hashes via streaming. You can pair version/generation with the hash to avoid confusion when identical contents belong to a different generation.

## 4. Transaction ID and Idempotency Key

**Transaction ID** identifies one execution of a storage transaction. **Idempotency key** identifies a business request that a caller may resend when unsure whether the previous attempt succeeded.

Example:

- Caller sends an order update request with idempotency key `K`.
- Service generates transaction ID `T` and durably maps `K -> T` in the journal.
- Caller times out after storage commits but before receiving the response.
- Caller resends the same `K` and payload.
- Service locates `T`, checks its state, and returns the committed outcome; it creates no new transaction.

If the same idempotency key arrives with a different payload fingerprint, reject the request. Otherwise, a key could inadvertently be reused for a different operation.

A mapping entry may include:

| Field | Purpose |
|---|---|
| `idempotencyKey` | Stable key from the caller or business layer. |
| `transactionId` | Unique ID of the storage transaction. |
| `requestHash` | Fingerprint of payload and significant parameters. |
| `state` | Current transaction state. |
| `resultRef` | Reference to published outcome/manifest. |
| `createdAt` | Operational metadata, never used alone to decide commit. |

Never generate a fresh UUID on every retry of the same request without checking the idempotency key. Doing so turns a retry into a distinct transaction and can apply the business effect twice.

## 5. State Machine: Decide First, Execute After

A recoverable protocol must durably record the transaction decision before executing steps that recovery would have to continue. Example:

~~~text
NEW
 |
 v
PREPARING
 |
 v
PREPARED
 | \
 |  \ ABORT_DECIDED
 |   v
 |  UNDOING
 |   |
 |   v
 |  ABORTED
 |
 +---- COMMIT_DECIDED
          |
          v
       APPLYING
          |
          v
       COMMITTED
~~~

Meanings:

- `PREPARING`: staging, before-images, and metadata are being created.
- `PREPARED`: all data required to apply or undo is ready and synced per protocol.
- `COMMIT_DECIDED`: roll-forward decision durably recorded; recovery must continue applying.
- `APPLYING`: files are being transitioned to the after-state.
- `COMMITTED`: all files and publication state completed per protocol.
- `ABORT_DECIDED`: rollback decision durably recorded.
- `UNDOING`: files are being restored to the before-state.
- `ABORTED`: rollback finished.

The crucial point is that after `COMMIT_DECIDED`, recovery never arbitrarily switches to rollback just because apply encounters a transient error. It continues rolling forward or holds the transaction in an intervention-required state. Similarly, after `ABORT_DECIDED`, recovery continues undoing. Never let multiple processes reach conflicting decisions.

Before a durable decision exists, policy may choose to abort an incompletely prepared transaction. That rule must be explicitly defined and enough information persisted to distinguish undecided transactions from committed/aborted ones.

## 6. Preparing Everything Before Recording PREPARED

Before marking `PREPARED`, the writer must prepare every piece of data recovery might need:

1. Acquire the transaction lock to exclude competing writers or recovery.
2. Verify the current base generation or version.
3. Create staged files for each change.
4. Write all bytes, force, and close staged files.
5. If rollback requires old content, create immutable before-images/backups and force them.
6. Compute sizes, checksums, format versions, and dependencies for each file.
7. Write the transaction manifest describing before/after states and apply/undo ordering.
8. Force the transaction manifest.
9. Append `PREPARED` to the journal and force the journal.

Only then does the transaction hold enough information for recovery. If backups are not yet durable when the writer begins replacing original files, rollback may become impossible.

### Before-Images Must Remain Untouched

Backups used for undo must not be modified in place while the transaction runs. Place them under a transaction-specific directory:

~~~text
transactions/
  tx-7b2d/
    manifest.json
    staged/
      customer.json
      index.bin
    before/
      customer.json
      index.bin
~~~

Do not delete the transaction directory immediately after writing `COMMIT`/`ABORT` if it is still needed for auditing, idempotency key deduplication, or backup recovery. Retention must account for the caller retry window and journal retention policy.

## 7. Applying One File Idempotently

For a replace operation, the approach is:

1. If `target` already has `afterHash`, treat the apply step as complete.
2. If `target` holds `beforeHash` or is absent matching initial state, verify the staged file.
3. If the staged file has `afterHash`, atomically move it to `target`.
4. Verify `target` after the move.
5. If `target` matches neither `beforeHash` nor `afterHash`, halt due to conflict.

The Java example below assumes the caller holds the exclusive transaction lock and paths are validated to remain inside the managed root:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.attribute.BasicFileAttributes;

void applyReplacement(Path target, Path staged,
                      boolean beforeExists,
                      String beforeHash, String afterHash)
        throws IOException {
    String currentHash = regularFileHashOrNull(target);
    if (currentHash != null) {
        if (currentHash.equalsIgnoreCase(afterHash)) {
            return; // Previous run already completed the replacement.
        }
        if (!beforeExists || !currentHash.equalsIgnoreCase(beforeHash)) {
            throw new IOException("Target changed outside this transaction: " + target);
        }
    } else if (beforeExists) {
        throw new IOException("Expected before-image is missing: " + target);
    }

    requireRegularFile(staged);
    if (!sha256(staged).equalsIgnoreCase(afterHash)) {
        throw new IOException("Staged content does not match transaction manifest");
    }

    Files.move(staged, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);

    if (!sha256(target).equalsIgnoreCase(afterHash)) {
        throw new IOException("Applied target failed checksum verification");
    }
}

void requireRegularFile(Path path) throws IOException {
    if (Files.isSymbolicLink(path)
            || !Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Expected a regular file: " + path);
    }
}

String regularFileHashOrNull(Path path) throws IOException {
    BasicFileAttributes attributes;
    try {
        attributes = Files.readAttributes(
                path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException missing) {
        return null;
    }
    if (attributes.isSymbolicLink() || !attributes.isRegularFile()) {
        throw new IOException("Expected a regular file: " + path);
    }
    return sha256(path);
}
~~~

`sha256` is implemented with `MessageDigest` and a streaming buffer. This code assumes `target` and `staged` reside on the same filesystem and the provider supports `ATOMIC_MOVE`. If the provider does not support atomic move, never silently fall back to copy/delete when the transaction requires atomic replacement.

If the process crashes after the move but before recording the progress record, the next recovery reads `target`, sees `afterHash`, and returns success without needing the staged file anymore. If it crashes before the move, `target` still has `beforeHash` and the staged file remains available for retry.

### Never Record Progress Before the Operation Completes

The `APPLIED` journal record for a file must be appended only after the replacement completes and reaches required durability. If `APPLIED` is written before the move and a crash happens, recovery might skip a file that was never replaced. If a crash happens after the move but before `APPLIED`, the file's hash lets recovery detect completion.

## 8. Applying Files in Dependency Order

A multi-file transaction may have an apply order:

1. Create new blobs/attachments.
2. Create new records referencing the blobs.
3. Create new indexes.
4. Create the manifest describing the generation.
5. Publish the pointer.

Each step must be individually idempotent. Recovery walks the dependency order and skips steps already in the after-state. Never apply the manifest/pointer before every artifact it references is ready.

If files are independent, they can be applied in parallel provided per-step outcomes are tracked and commit happens only when all complete. When dependencies exist, preserve topological order. When undoing, generally walk in reverse order so references are removed before deleting referenced payloads.

A simpler alternative is immutable generations: write all artifacts into a new generation, then replace only one pointer. Repeated apply then mainly consists of verifying the generation and publishing the pointer, avoiding in-place replacement of multiple live files.

## 9. Undo Must Also Be Idempotent

Undo cannot simply copy a backup over the target. The target may already have been rolled back, may still be in the before-state, or may have been altered by another actor. Rules:

- If `target` already equals `beforeHash`, undo is complete; skip.
- If `target` equals `afterHash`, restore the before-image.
- If the file did not originally exist and `target` equals `afterHash`, delete `target`.
- If `target` is absent and originally did not exist, undo is complete.
- If `target` has a hash differing from both `beforeHash` and `afterHash`, halt due to conflict.

Example for a file that existed prior to the transaction:

~~~java
void undoReplacement(Path target, Path backup,
                     String beforeHash, String afterHash,
                     Path restoreTemp) throws IOException {
    String currentHash = regularFileHashOrNull(target);
    if (currentHash != null) {
        if (currentHash.equalsIgnoreCase(beforeHash)) {
            return; // Already rolled back in a previous run.
        }
        if (!currentHash.equalsIgnoreCase(afterHash)) {
            throw new IOException("Cannot undo: target has an unexpected version");
        }
    } else {
        throw new IOException("Cannot undo: expected applied target is missing");
    }

    requireRegularFile(backup);
    if (!sha256(backup).equalsIgnoreCase(beforeHash)) {
        throw new IOException("Backup does not match before-image");
    }

    copyAndForce(backup, restoreTemp);
    if (!sha256(restoreTemp).equalsIgnoreCase(beforeHash)) {
        throw new IOException("Restored staging file failed verification");
    }

    Files.move(restoreTemp, target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING);

    if (!sha256(target).equalsIgnoreCase(beforeHash)) {
        throw new IOException("Undo result failed checksum verification");
    }
}
~~~

`copyAndForce` must write to a transaction-owned temporary file, force its contents, close, and verify before moving. If `restoreTemp` remains after a crash, the helper can check its hash and reuse it; if contents are invalid, delete/recreate only while the transaction holds the lock and verified the file belongs to this transaction.

### Undoing a Newly Created File

If the manifest records `beforeExists=false`, undo deletes `target` only when it strictly matches the `after-state` created by the transaction:

~~~java
void undoCreatedFile(Path target, String afterHash) throws IOException {
    String currentHash = regularFileHashOrNull(target);
    if (currentHash == null) {
        return; // Already deleted or never created.
    }
    if (!currentHash.equalsIgnoreCase(afterHash)) {
        throw new IOException("Refusing to delete a file not owned by this transaction");
    }
    Files.deleteIfExists(target);
}
~~~

If `target` was replaced with different contents, do not delete it. That is a conflict requiring policy handling. Hash checking and deletion still require an exclusive lock; if another writer could alter `target` between the two operations, use locks or immutable generations to eliminate TOCTOU races.

## 10. Undoing in Reverse Order

If apply proceeds `A -> B -> C`, undo typically runs `C -> B -> A`. Example:

~~~text
Apply:
  1. Create attachment
  2. Update record referencing attachment
  3. Update index
  4. Publish manifest

Undo:
  1. Restore old manifest/pointer
  2. Restore old index
  3. Restore old record
  4. Delete new attachment if no longer referenced
~~~

Reverse ordering avoids leaving active metadata pointing to deleted artifacts. For a complex dependency graph, compute undo order by reversing the edges of the apply graph. If dependency cycles exist, design a different transaction protocol or bundle artifacts into a single generation published together.

## 11. Commit/Abort Decisions Must Be Durable

A journal may contain:

| Record | When Written | Meaning |
|---|---|---|
| `BEGIN` | When creating transaction | Identifies transaction and base version. |
| `FILE_PLAN` | After determining before/after | Describes file, hashes, staged path, and backup path. |
| `PREPARED` | After staging and backup are forced | Eligible for decision. |
| `COMMIT_DECIDED` | Before applying | Recovery must roll forward. |
| `FILE_APPLIED` | After each replacement | Records progress; recovery still verifies files. |
| `COMMITTED` | After all applies and publication | Transaction complete. |
| `ABORT_DECIDED` | Before undoing | Recovery must continue rolling back. |
| `FILE_UNDONE` | After each undo | Records undo progress. |
| `ABORTED` | After all undos | Transaction rolled back. |

Every journal record needs a transaction ID, monotonically increasing sequence, length, version, and checksum. Appends must handle partial writes. Force the journal after decision records before relying on them.

Progress records are merely hints telling recovery how far execution got; actual file states must still be verified. This handles the crash window after a file move but before `FILE_APPLIED`.

## 12. Distinguishing Failures Before and After the Decision Point

| Failure Point | Recovery Rule |
|---|---|
| Before `PREPARED` | Transaction lacks full data to apply; clean staging by ownership after verifying no active writer. |
| After `PREPARED`, undecided | Apply fixed policy: abort or await decision; never guess from staging files. |
| After `COMMIT_DECIDED` | Roll forward only; reapply remaining missing files. |
| During `APPLYING` | Compare each file's before/after hash and continue. |
| After all applies, before `COMMITTED` | Verify full after-state and publication, then record `COMMITTED`. |
| After `ABORT_DECIDED` | Continue undoing in reverse order only. |
| During `UNDOING` | Compare each file's before/after hash and continue rolling back. |
| After all undos, before `ABORTED` | Verify full before-state then record `ABORTED`. |

Never infer commit merely from seeing a few new files. Decisions must come from valid, durable journal records. If the journal is truncated at the end, the parser may drop the incomplete trailing record per format; mid-journal checksum errors require halting and recovering from checkpoints/backups.

## 13. Repeated Recovery and Transaction Idempotency

Recovery can execute as follows:

1. Acquire the exclusive recovery lock so two recoveries never process the same transaction concurrently.
2. Parse the journal and verify sequences/checksums.
3. Determine the latest valid state of each transaction.
4. Inspect the transaction manifest, staging, and backups.
5. If `COMMIT_DECIDED`, call apply for each file in order.
6. If `ABORT_DECIDED`, call undo in reverse order.
7. Verify the entire after-state or before-state.
8. Write `COMMITTED` or `ABORTED` and force the journal.
9. Clean up staging/backups only when retention and idempotency windows allow.
10. Release the recovery lock.

If recovery crashes again, the next run repeats the exact same procedure. Files already in their target states are skipped. Unchanged files proceed. Files in unexpected states raise conflicts rather than being blindly overwritten.

Recovery must enforce timeouts, logging, and retry limits. A corrupted file or unavailable storage must not cause an infinite retry loop. Hold the transaction in `NEEDS_ATTENTION`/`RECOVERY_BLOCKED` if safe progress is impossible.

## 14. Example Hash Verification Helper

A streaming hash helper can support before/after verification:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

String sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException impossible) {
        throw new IllegalStateException("SHA-256 is required by the JRE", impossible);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    StringBuilder hex = new StringBuilder(64);
    for (byte value : digest.digest()) {
        hex.append(String.format("%02x", value & 0xff));
    }
    return hex.toString();
}
~~~

In production code, hex conversion can be optimized without calling `String.format` per byte. Check file types, symbolic links, root containment, and locks before hashing. Hashes only verify bytes against a trusted manifest; they do not prove contents are semantically valid at the business level.

## 15. File States and Create/Delete Operations

Not every transaction replaces an existing file. For new files:

- Apply: if the file already has `afterHash`, treat as created; if absent, create from the staged file; if present with another hash, report conflict.
- Undo: if the file does not exist, treat as deleted; if it has `afterHash`, delete it; if it has another hash, report conflict.

For deleted files:

- Prepare: save a before-image and force the backup before deleting.
- Apply: if the file is already absent, treat as deleted; if its hash equals `beforeHash`, delete it; if its hash differs, report conflict.
- Undo: if the file already equals `beforeHash`, treat as restored; if absent, restore backup; if it has another hash, report conflict.

For renames, record both source path and target path with expected hashes. Recovery must handle: source present / target absent; source absent / target matches hash; both present; both absent; target has different contents. Never assume a second rename will succeed identically to the first.

## 16. Idempotency Does Not Replace Locking and Fencing

Two concurrent recovery processes could both observe `target` at `beforeHash` and both attempt to apply. One moves the staged file first; the other sees the staged path missing or the target changed. Protocols need locks to serialize recovery and writers.

Coordination layers:

- JVM locks to coordinate threads within the same process.
- `FileLock` on a stable lock file to coordinate separate processes.
- Transaction IDs and fencing/generations to prevent stale owners from publishing after losing authority.
- Before/after hashes to identify completed steps or conflicts.

`FileLock` does not protect against processes violating the protocol when locking is advisory. Every writer, recovery worker, and maintenance tool must obey the same protocol. When using leases across multiple hosts, require fencing tokens verified at commit time; heartbeats or timestamps alone are insufficient.

## 17. Post-Commit Errors and Caller Retries

A common sequence:

1. Storage writes `COMMITTED` and forces the journal.
2. The service stops before returning the response to the caller.
3. The caller times out and retries the exact same request.

If the service creates a new transaction, the same business operation could be applied twice. With an idempotency key:

1. Look up the key in the journal/idempotency catalog.
2. Compare `requestHash`.
3. If the key is `COMMITTED`, return the saved outcome.
4. If the key is `APPLYING`, wait or return an in-progress status; do not create a new transaction.
5. If the key is `ABORTED`, follow explicit retry policy.
6. If the key does not exist, create a transaction and durably record the mapping.

Retain idempotency records for at least the caller retry window and business retention policy. Deleting keys too early can cause a late retry to be treated as a new request.

"Exactly once" cannot be guaranteed through retries and file writes alone. In practice, systems achieve at-least-once processing combined with transaction IDs, idempotency keys, and idempotent operations to produce an effective once-only business outcome.

## 18. External Side Effects and the Outbox Pattern

A file transaction may need to send an email, emit an event, or call another service. You cannot include arbitrary network calls inside a filesystem atomic transaction. If an email is sent and the process crashes before recording the sent status, recovery may send it again.

A common pattern is the transactional outbox:

1. Write business changes and an outbox event within the same generation/transaction file protocol.
2. Publish the transaction.
3. A worker reads unprocessed outbox events and sends them with a stable event ID.
4. Consumers use the event ID as an idempotency key.
5. Record delivery/ack status under a separate protocol.

An outbox ensures events are never detached from local storage state; event delivery may still repeat, so consumers need deduplication/idempotency. Never mark an event sent before receiving confirmation per the broker/service contract.

## 19. Conflicts and Manual Recovery

If `target` has a hash matching neither `beforeHash` nor `afterHash`, possible causes include:

- Another writer modified the file without obeying locks.
- An operator edited the file manually.
- The transaction manifest or backup mismatches.
- Storage corruption or path mapping bugs.
- A newer transaction already applied while an older transaction is recovering.

In this case:

1. Halt automatic apply/undo of the affected transaction.
2. Preserve the journal, staging, backups, and current file.
3. Log an issue with transaction ID, path, expected hashes, and actual hash.
4. Identify the latest generation/owner and commit history.
5. Take a forensic copy before intervening.
6. Choose restore, merge, or rebase via an audited decision.
7. Record a resolution record so recovery does not repeat the same conflict.

Never use "last writer wins" based on file timestamps. Timestamps are not a reliable commit ordering.

## 20. Crash Matrix for Apply and Undo

| Crash Point | Possible Remaining State | Rerun Behavior |
|---|---|---|
| After creating staged files, before `PREPARED` | Undecided transaction | Verify owner; clean up or resume prepare per policy. |
| After `PREPARED`, before `COMMIT_DECIDED` | Complete data, no decision | Apply undecided policy, e.g., abort. |
| After `COMMIT_DECIDED`, before first file | All files still in before-state | Begin applying. |
| After atomic move, before `FILE_APPLIED` | One file in after-state | Hash matches `afterHash`, so skip that step. |
| After some `FILE_APPLIED` records | Partial set of new files | Continue applying remaining files in before-state. |
| After all files, before `COMMITTED` | All in after-state, journal unclosed | Verify all then record `COMMITTED`. |
| After `ABORT_DECIDED`, before undo | All or some files in after-state | Begin undoing in reverse order. |
| After restoring backup, before `FILE_UNDONE` | File already in before-state | Hash matches `beforeHash`, so skip. |
| After all undos, before `ABORTED` | All in before-state | Verify then record `ABORTED`. |
| During cleanup | Temp/backup files may remain | Rerun cleanup idempotently per ownership and retention. |

The crash matrix must match the actual protocol. If using generation pointers instead of in-place replacements, apply/undo states differ: a new generation may exist unpublished, or the pointer may have switched before the response was sent.

## 21. Testing Idempotency and Recovery

Do not test apply/undo only once. Call them repeatedly and inject crashes at every boundary:

1. Apply the same transaction twice; final states and hashes must match.
2. Crash after move before progress record; recovery must detect the file is already applied.
3. Crash after progress record; recovery must not reapply in a way causing duplicate side effects.
4. Undo the same transaction twice; before-state stays stable.
5. Crash after restoring backup before `FILE_UNDONE`; next run must skip the restored file.
6. Create a new file, apply, then undo multiple times; file must be absent at the end.
7. Delete a file, apply, then undo multiple times; original contents must be restored.
8. Replace target with a third hash; apply/undo must stop and report conflict.
9. Run two concurrent recovery processes; only one process may drive the transaction.
10. Retry with the same idempotency key and same payload; no new transaction created.
11. Retry with the same key and different payload; request must be rejected.
12. Stop service after `COMMITTED` before response; caller retry receives old outcome.
13. Truncate the journal tail; recovery must not interpret partial records as commit decisions.
14. Corrupt a mid-journal checksum; recovery must halt and require repair.

Use fault-injection hooks or separate processes to stop at exact points. Killing a process does not simulate power loss; journal and file durability must still be tested on the target filesystem/storage.

## 22. Operational Metrics and Logs

Track:

- Count of transactions in `PREPARING`, `PREPARED`, `APPLYING`, `UNDOING`, and blocked states.
- Average and p95/p99 apply/undo durations.
- Count of recovery skips for already-completed steps.
- Count of before/after hash conflicts.
- Count of transaction retries via idempotency keys.
- Count of truncated or checksum-invalid journal records.
- Storage footprint of staging, before-images, and retention.
- Count of transactions needing manual intervention.
- Age of unfinished transactions, without using age alone to reclaim locks automatically.

Logs should include transaction ID, masked/hashed idempotency key per policy, relative file ID, sequence, and state transitions. Avoid logging sensitive payloads or unnecessary absolute paths.

## 23. Common Mistakes

### Retrying Appends Without Event IDs

Every retry creates a new record. Use stable transaction/event IDs and deduplicate on replay.

### Recording `FILE_APPLIED` Before Replacing the File

A crash leaves the journal claiming completion while the target is stale. Record progress after applying and verifying.

### Relying Solely on Progress Records

A crash can occur after moving the file but before recording progress. Recovery must inspect actual target hashes.

### Blindly Undoing by Copying Backup Over Target

Target may already belong to a newer transaction. Compare `afterHash`/`beforeHash` and halt on a third state.

### Failing to Save Before-Images

Rollback cannot restore overwritten contents. Prepare and force backups before `PREPARED`.

### Switching a Commit Decision to Abort on Transient Apply Errors

After `COMMIT_DECIDED`, recovery must continue rolling forward or report blocked. Decisions must not flip across runs.

### Deleting Journals/Backups Immediately After Response

Callers may retry after timeouts, or audits/recovery may need them. Retain idempotency records and backups per retention.

### Confusing Idempotency With Atomicity

Safe repeated applies do not prevent readers from seeing mid-flight states. Generations/pointers, read locks, or transaction-aware readers are still required.

## 24. Design Workflow

1. Assign transaction IDs and idempotency keys; bind keys to request fingerprints.
2. List every file, dependency, before-state, and after-state.
3. Create staged files and before-images; force and verify them.
4. Write the transaction manifest and durable `PREPARED`.
5. Write `COMMIT_DECIDED` or `ABORT_DECIDED`; never flip decisions afterward.
6. Apply in dependency order or undo in reverse order.
7. Each file step checks before/after hashes to detect completion.
8. Record progress after successful operations; recovery still verifies actual files.
9. Verify the entire target state before writing `COMMITTED`/`ABORTED`.
10. Retain journals, backups, and idempotency keys per retention.
11. Stop and quarantine upon detecting a third state/conflict.
12. Test repeated apply/undo, crashes, and caller retries.

## Practice Exercise

Build a transaction that replaces two files: a customer record and a customer index. Each transaction has an ID, idempotency key, request hash, `beforeHash`, `afterHash`, staged files, and before-images. Record `PREPARED` after staging/backups are forced. Record `COMMIT_DECIDED` before applying.

Implement per-file apply with these rules: if `target` already equals `afterHash`, skip; if `target` equals `beforeHash`, replace with the staged file; on any other state, report conflict. Record `FILE_APPLIED` after moving and verifying. Inject a fault right after moving but before the progress record, then run recovery repeatedly to prove no work is lost or duplicated.

Next, implement `ABORT_DECIDED` and reverse-order undo. If `target` already equals `beforeHash`, skip; if it equals `afterHash`, restore the before-image; if it matches neither, quarantine the transaction. Run undo twice and verify the final hashes do not change.

Finally, simulate a caller timeout after `COMMITTED` before the response. Resend the same idempotency key and payload, verifying the service returns the old transaction result. Resend the same key with a different payload and verify rejection. Write a crash matrix, state machine, and report documenting blocked recovery cases requiring operator intervention.
