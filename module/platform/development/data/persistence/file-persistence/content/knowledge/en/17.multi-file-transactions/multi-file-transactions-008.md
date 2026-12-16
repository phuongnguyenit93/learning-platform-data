# Detecting Incomplete Transactions After Restart

When a business operation must update multiple files, one write may finish while the next write has not yet started or is only partially written. If the process stops midway, the data directory can hold inconsistent versions: one file already contains new data, another still holds old data, temporary files remain, and transaction metadata has not been updated.

Upon restart, the application cannot simply check whether files exist and proceed. It must determine which transactions started, which prepared all required data, which committed, and which remain incomplete. Detection must rely on **structured transaction metadata, commit states, checksums, and deterministic recovery rules**.

This lesson falls under **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file storage in Java with `Path`, `Files`, record formats, and directory organization. For multi-file transactions, this requires coordinating journals or manifests, temporary file writes, data synchronization, locking, verification, and crash recovery. The goal is for the next startup to distinguish committed data from partially written data.

## 1. Why Do Multi-File Transactions Need State Detection After Restart?

Suppose a user profile update operation must change three files:

- `user.dat` storing profile details.
- `permissions.dat` storing access permissions.
- `index.dat` storing ID-to-location or version mappings.

If the application writes each file sequentially, a failure can happen after `user.dat` is updated but before `permissions.dat` and `index.dat` complete.

~~~text
State before transaction:
  user.dat        = version 41
  permissions.dat = version 41
  index.dat       = version 41

Write progress:
  user.dat        = version 42  ✓
  permissions.dat = writing     ...
  index.dat       = not written

Crash / power loss

State upon restart:
  user.dat        = possibly version 42
  permissions.dat = old or partially written
  index.dat       = version 41
~~~

Each single-file replacement can be designed atomically, yet three replacements do not automatically form an atomic transaction. If readers open each path directly, they can observe a version combination that was never a valid business state.

The application needs rules that answer three questions:

1. Was the transaction started?
2. Was all required data written and verified?
3. Is there durable evidence that the transaction committed?

Only after answering these can startup recovery decide whether to proceed, roll back staging, rebuild metadata, or halt for investigation.

## 2. Distinguishing Existing Files, Valid Files, and Committed Transactions

These three concepts are not equivalent:

- **Existing file:** a path can be opened or metadata indicates a name entry exists.
- **Valid file:** contents pass checks for format, version, length, checksum, and business invariants.
- **Committed transaction:** the transaction protocol recorded a commit point per defined rules and can recover that state after restart.

A temporary file can exist with a valid checksum without belonging to a committed transaction. Conversely, a commit record may have been recorded while a referenced data file is missing or corrupted due to device error; that is corruption requiring recovery, not an uncommitted transaction to be deleted.

Never use file timestamps as sole proof. Clocks can shift, timestamp granularity varies, and copy/restore operations can preserve or alter timestamps. Likewise, never treat the absence of `.tmp` files in a directory as proof that every transaction completed.

## 3. What Must Transaction Metadata Store?

Every transaction needs a unique identifier and metadata sufficient to identify the dataset owned by the transaction.

A transaction descriptor may include:

| Field | Purpose |
|---|---|
| `transactionId` | Identifies the transaction and supports idempotent retries |
| `formatVersion` | Defines metadata structure |
| `sequence / generation` | Defines commit order |
| `operationType` | Business operation or update group |
| `expectedBaseGeneration` | Base version read by the transaction to prevent lost updates |
| `artifact list` | List of data files belonging to the transaction |
| `relativePath` | Normalized relative path inside the store |
| `length` | Expected size of each artifact |
| `checksum` | Verifies artifact contents |
| `state` | `BEGIN`, `PREPARED`, `COMMITTED`, or `ABORTED` state |
| `createdAt` | Diagnostic timestamp, not commit proof |
| `checksum metadata` | Detects truncated or corrupted transaction metadata |

Never store arbitrary caller-supplied absolute paths inside manifests. Use IDs or convention-based relative paths, verify they do not escape the root directory, and reject invalid path components. If tampered metadata points outside the data store, recovery could read or delete unintended files.

Conceptual metadata representation:

~~~text
transactionId: TX-2026-0042
generation: 42
baseGeneration: 41
state: PREPARED
artifacts:
  - path: objects/user-42.dat
    length: 812
    checksum: 9f...
  - path: objects/permissions-42.dat
    length: 256
    checksum: a1...
  - path: objects/index-42.dat
    length: 128
    checksum: 3c...
~~~

This is an illustrative schema only. Actual encoding can be binary frames, JSON, CBOR, or an application-defined format. Whatever format is chosen, metadata must include versioning, size bounds, checksums, and strict parsing rules.

## 4. Choosing a Single Source of Truth for Transaction State

If state is written in multiple places without clear commit ordering, recovery metadata itself can become contradictory. Choose a single source of truth:

- **Write-ahead journal:** transaction states are appended sequentially to a journal; recovery reads the journal to reconstruct state.
- **Immutable commit manifest:** each transaction or generation has a complete manifest; the existence and validity of that manifest per protocol serves as commit proof.
- **Root manifest pointing to snapshots:** readers read one committed manifest to find all snapshot artifacts.

For a file store, a manageable approach uses a journal for transaction state alongside generation-scoped immutable artifacts. The journal is the source of truth for commit; the snapshot manifest is created or updated as an index so readers locate the right file set.

Avoid maintaining two independent sources of truth and hoping both stay updated together. For instance, if the journal says `COMMITTED` while a flag inside a file says `PREPARED`, you must have an explicit rule deciding which wins and how to repair the other.

## 5. Transaction State Model

A simple state machine:

~~~text
                 BEGIN
                   |
                   v
              PREPARING
                   |
          All artifacts written
              and verified?
              /       \
            No        Yes
             |         |
             v         v
           ABORT    PREPARED
                       |
                Commit record
                  forced?
                   /     \
                 No      Yes
                  |       |
                  v       v
               ABORT   COMMITTED
                           |
                    Rebuild/Publish
                     read manifest
~~~

States should carry concrete semantics:

| State | Meaning | Decision After Restart |
|---|---|---|
| `BEGIN` | Transaction registered | Not yet considered committed |
| `PREPARING` | Artifacts being created | Inspect staging and handle as incomplete transaction |
| `PREPARED` | All artifacts written, forced, and verified | Uncommitted; apply abort policy or proceed if commit intent exists |
| `COMMITTED` | Commit point durably recorded per protocol | Must retain and recover new state |
| `ABORTED` | Transaction canceled per protocol | Clean up staging after verifying safety |

Never promote `PREPARED` to `COMMITTED` just because all temporary files are valid. `PREPARED` states that data is ready; `COMMITTED` states that the business operation decided to publish it.

If the system must automatically roll forward a transaction after a crash, it must durably write a `COMMIT_INTENT` state before starting interruptible publication steps. Recovery can then resume that exact decision. Without commit intent, the simple and safe policy is to treat `PREPARED` as uncommitted and discard staging.

## 6. Recoverable Multi-File Write Protocol

A protocol based on a journal and immutable artifacts can follow this sequence:

1. Acquire the transaction or store lock so only one writer coordinates commits.
2. Read the current generation and check `expectedBaseGeneration`.
3. Write a `BEGIN` record to the journal and force the journal.
4. Create artifacts under unique names containing the transaction ID or generation.
5. Write all bytes of each artifact, call `force(true)`, close, and verify checksums.
6. Ensure artifact names are published in the staging/objects directory per platform metadata sync requirements.
7. Write a `PREPARED` record listing artifacts, sizes, and checksums; force the journal.
8. Write a `COMMIT` record containing the transaction ID and generation; force the journal.
9. Update the manifest/current pointer via an atomic replacement if supported by the provider.
10. Sync directory metadata if needed to confirm durability of the manifest name.
11. Return confirmation to the caller per the chosen durability level.
12. Clean up unreferenced artifacts in a separate step once retention allows.

In this model, the forced `COMMIT` record is the **commit decision point**: beyond it, the transaction must not abort. `CURRENT` is the **snapshot publication point for readers**. If a crash happens after step 8 but before step 9, the transaction has committed while readers may still see the old generation. Startup recovery must rebuild or update the manifest/`CURRENT` from the journal before opening the store for normal requests. The writer holds the lock throughout this interval and returns confirmation only after reaching the promised publication level. Readers read a complete manifest rather than assembling live paths themselves.

If the platform does not provide required directory metadata synchronization via portable Java APIs, scope guarantees to tested supported environments. Never claim forcing a data file automatically makes new filenames or renames durable across all filesystems.

## 7. Why Use Immutable Artifacts and Snapshot Manifests?

If an application overwrites `user.dat`, `permissions.dat`, and `index.dat` directly in sequence, readers can see part of the new version. Using immutable generation-scoped names separates data from publication time:

~~~text
store/
  journal/
    transactions.log
  objects/
    user-g42.dat
    permissions-g42.dat
    index-g42.dat
  manifests/
    snapshot-g41.manifest
    snapshot-g42.manifest
  CURRENT
~~~

A snapshot manifest contains the artifact list forming a consistent state. For example, `snapshot-g42.manifest` points to all three generation-42 files.

Publication workflow:

1. Write and force all generation-42 artifacts.
2. Verify artifacts.
3. Write the generation-42 manifest to a temporary file.
4. Force the temporary manifest file.
5. Move the manifest to the immutable name `snapshot-g42.manifest`.
6. Record `COMMIT` in the journal per protocol order.
7. Replace `CURRENT` using a temporary file containing the committed manifest name.
8. Force and move `CURRENT` per provider capabilities.
9. Readers open `CURRENT` once, read the manifest name, and then read only the artifacts listed by that manifest.

Commit ordering and manifests must stay consistent with the chosen source of truth. If the journal is the source of truth, `COMMIT` must be forced before `CURRENT` publishes the new generation. If a crash occurs between those two steps, recovery rebuilds `CURRENT`. If the commit manifest is the source of truth, do not maintain a separate journal claiming the same state; avoid two competing commit points.

When using the journal as the source of truth, immutable manifests should contain enough information to rebuild `CURRENT` and can be regenerated from `PREPARED` if the manifest name is lost before directory metadata sync finishes. Never acknowledge a transaction at a higher durability tier before the artifacts and required filename metadata achieve platform-supported synchronization.

Never overwrite artifacts of an old generation while readers may still be using them. Retain old generations per retention policy and clean up only when no readers or backups need them.

## 8. Journals Need Framing and Checksums

A journal is also a file that can be truncated mid-write. Never store each state as an arbitrary text line assuming the last line is always complete.

A journal frame may include:

~~~text
+----------+---------+----------+--------------+----------+
| Magic    | Version | Length   | Transaction  | Payload  |
+----------+---------+----------+--------------+----------+
| 4 bytes  | 2 bytes | 4 bytes  | ID / sequence| N bytes  |
+----------+---------+----------+--------------+----------+
| Type     | Checksum                                      |
+----------+----------------------------------------------+
~~~

Each frame should contain:

- Record type: `BEGIN`, `PREPARED`, `COMMIT`, or `ABORT`.
- Transaction ID.
- Monotonically increasing sequence.
- Schema-versioned payload.
- Bounded length.
- Checksum to detect truncated or altered records.

When scanning the journal, accept only complete frames with valid checksums. If EOF sits mid-way through the final frame, identify an incomplete tail. If a checksum fails mid-journal, treat it as serious corruption and halt recovery or switch to backup; never silently truncate all subsequent data.

If appending `COMMIT` and forcing throws an error, the state may be `UNKNOWN`. Do not return success; on restart, scan the journal and verify whether a complete, valid `COMMIT` frame exists. Callers retry with the same transaction ID to avoid duplicate transactions.

## 9. Rules for Identifying Incomplete Transactions After Restart

After acquiring an exclusive lock, recovery reads the journal from the beginning or a verified checkpoint and reconstructs the state machine for each transaction ID.

| Journal Evidence | Artifacts | Classification | Action |
|---|---|---|---|
| No `BEGIN` | Unreferenced temp files present | Orphan staging | Quarantine or clean up per ownership rules |
| `BEGIN`, no `PREPARED` | Missing or partial artifacts | Incomplete preparation | `ABORT` and clean up staging after recording |
| `PREPARED`, no `COMMIT` | All artifacts valid | Prepared but uncommitted | Abort or await decision per policy; do not assume committed |
| Valid `COMMIT` | All artifacts valid | Committed | Keep data, rebuild manifest/index if needed |
| Valid `COMMIT` | Missing artifact or bad checksum | Committed data corruption | Halt serving affected data, recover from backup or replica |
| Valid `ABORT` | Leftover staging | Aborted with leftovers | Safely clean up staging |
| Truncated `COMMIT`/`ABORT` at tail | Artifacts may already exist | Unknown commit outcome | Scan up to last valid frame, treat transaction as lacking valid commit |
| Mid-journal error | Any | Journal corruption | Halt automatic recovery and require controlled intervention |

This table assumes the journal is the source of truth. If the design chooses commit manifests as the source of truth, replace the rules accordingly by inspecting commit manifests and referenced artifacts.

## 10. Startup Recovery Sequence

Recovery must run before opening the store for new write requests. A typical sequence:

1. Open the store and acquire the exclusive startup/recovery lock.
2. Verify root directories, permissions, and storage configuration files.
3. Read the journal checkpoint if present and verify its checksum and generation.
4. Scan the journal past the checkpoint in sequence order.
5. Reconstruct the state machine per transaction ID.
6. Verify artifacts of every `COMMITTED` transaction.
7. Classify uncommitted transactions and orphaned staging.
8. Roll forward derived updates from `COMMIT`, such as `CURRENT` or indexes.
9. Abort and clean up staging of uncommitted transactions per policy.
10. Write a new checkpoint if supported by the protocol.
11. Force recovery changes that must be durable.
12. Release the lock and only then allow normal requests.

Never allow new writers to run concurrently with recovery if both mutate the journal, manifests, or generations. If multiple instances start together, the recovery lock must be a stable inter-process lock so only one process executes recovery.

## 11. Pseudocode for Journal Replay

The snippet below shows state classification after the journal has been parsed into valid records. Frame reading, checksum verification, and lock management must be implemented separately.

~~~java
enum TxState {
    BEGUN,
    PREPARED,
    COMMITTED,
    ABORTED
}

final class TxProgress {
    TxState state;
    PreparedDescriptor prepared;
    long lastSequence;
}

static Map<String, TxProgress> replay(List<JournalRecord> records) {
    Map<String, TxProgress> transactions = new HashMap<>();

    for (JournalRecord record : records) {
        TxProgress tx = transactions.computeIfAbsent(
            record.transactionId(),
            ignored -> new TxProgress()
        );

        switch (record.type()) {
            case BEGIN -> {
                if (tx.state != null) {
                    throw new IllegalStateException("Duplicate BEGIN");
                }
                tx.state = TxState.BEGUN;
            }
            case PREPARED -> {
                requireState(tx, TxState.BEGUN);
                tx.prepared = record.preparedDescriptor();
                tx.state = TxState.PREPARED;
            }
            case COMMIT -> {
                requireState(tx, TxState.PREPARED);
                verifyCommitMatchesPrepared(record, tx.prepared);
                tx.state = TxState.COMMITTED;
            }
            case ABORT -> {
                if (tx.state == TxState.COMMITTED) {
                    throw new IllegalStateException(
                        "Cannot ABORT an already COMMITTED transaction"
                    );
                }
                tx.state = TxState.ABORTED;
            }
        }

        tx.lastSequence = record.sequence();
    }

    return transactions;
}
~~~

This pseudocode assumes each transaction has exactly one `BEGIN`, at most one `PREPARED`, and one final outcome. Production systems must define rules for duplicate records, duplicate sequences, reused transaction IDs, and out-of-order records. Never ignore an invalid state transition and proceed as though the journal were valid.

If the journal uses `COMMIT_INTENT` for roll-forward, add that state to the state machine and enforce that it is forced before any publish step. Never infer commit intent merely from finding some written artifacts.

## 12. Verifying Artifacts Referenced by Manifests

For every artifact in `PREPARED` or a manifest, recovery must verify:

- Relative path does not escape the root.
- File exists and is an allowed file type.
- Size matches metadata.
- Header and format version are supported.
- Payload parses completely.
- Checksum matches.
- Generation inside the artifact matches the generation in the manifest.
- Related artifacts belong to the same transaction or snapshot.
- Cross-artifact business invariants hold.

Do not check file size alone. A file of the right size can still contain wrong bytes. Do not rely solely on checksums if checksums omit headers or critical metadata.

For large files, stream checksum computation to avoid loading entire contents into the heap. Verification results can be cached keyed by immutable file identity and checksum, provided the cache is invalidated whenever an artifact could be modified.

## 13. Deciding Rollback vs. Roll-Forward

Recovery requires an explicit policy, not ad-hoc guesses.

**Rollback or aborting staging** applies when:

- No valid `COMMIT` exists.
- No durable `COMMIT_INTENT` was recorded.
- The transaction can be retried from the start using its transaction ID.
- Staging artifacts have not been published to readers.

**Roll-forward** applies when:

- `COMMIT` was durably recorded while derived publication steps remain incomplete.
- The protocol has durable `COMMIT_INTENT` specifying recovery must finish.
- All referenced artifacts are valid and manifests/indexes can be rebuilt.

Never roll back a `COMMITTED` transaction just because `CURRENT` has not yet updated. `COMMIT` is the logical decision; `CURRENT` may simply be a derived index needing rebuild.

Never roll forward a transaction that only has `PREPARED` if the protocol lacks commit intent. Doing so could turn an operation canceled by the caller into a published business change.

## 14. Idempotency When Recovery Runs Multiple Times

Recovery itself can crash midway. The next startup must rerun without corrupting already-recovered state.

Operations that should be idempotent:

- Rebuilding generation `G`'s manifest from the same artifact set.
- Creating an index if absent or replacing it with a newly verified index.
- Marking `ABORTED` if a transaction lacks a final state and policy dictates abort.
- Deleting staging proven unreferenced.
- Writing a checkpoint with explicit sequence and checksum.

Never generate a different new generation each time recovery runs for the same `COMMIT` without reason. Use stable generations and transaction IDs to recognize already-applied outcomes.

If cleanup fails, log it for retry on the next run. Cleanup must not mutate the commit source of truth. Never delete artifacts of a committed transaction merely because a temporary index has not yet updated.

## 15. Locking During Detection and Recovery

Recovery modifies the journal, manifests, and indexes and may clean up staging. Therefore, an exclusive lock on the store or transaction scope is required.

- Use an in-JVM lock to coordinate threads within the same process.
- Use a stable sidecar `FileLock` to coordinate multiple processes.
- Acquire locks before replay and hold them throughout state-modifying steps.
- All normal writers must obey the same locking protocol.
- Readers may open the store only after recovery finishes, or must read independent committed snapshots.

Never delete the sidecar lock file during staging cleanup. Never treat the mere existence of a `.lock` file as proof that a prior process still holds the lock. `FileLock` is managed by the OS; the sidecar file can remain after the lock is released.

If multiple independent transactions can recover in parallel, you must prove they do not concurrently modify the journal or `CURRENT`. Without a clear partitioning design, a single store-wide lock is simpler and safer.

## 16. Checkpoints to Reduce Replay Time

When the journal grows long, replaying from the start on every startup can be slow. A checkpoint can hold the transaction state or applied generation up to a specific sequence.

A checkpoint should include:

- Format version.
- Last applied journal sequence.
- Current generation.
- Snapshot of recoverable state.
- Checksum.
- Transaction ID or reference info if needed.

Checkpoint creation workflow:

1. Acquire appropriate locks to block conflicting commits.
2. Build a temporary checkpoint from valid replayed state.
3. Fully write and force the checkpoint.
4. Verify the checksum.
5. Publish the checkpoint via an atomic move or designed commit marker.
6. Only then consider the checkpoint valid.
7. Retain the journal long enough to recover if the checkpoint is invalid.

At startup, verify the checkpoint first and replay the journal from the next sequence onward. If the checkpoint is corrupted or sequences mismatch, fall back to an older checkpoint or replay from the beginning per policy.

Never delete old journal entries before the new checkpoint is verified and contains enough data for recovery. If trimming the journal, a separate segment/manifest protocol is needed to avoid losing commit points.

## 17. Classifying Orphan Files and Safe Cleanup

A directory may contain:

- Artifacts of `COMMITTED` transactions.
- Artifacts of uncommitted `PREPARED` transactions.
- Temporary files from crashes before writes completed.
- Files unreferenced by any journal or manifest.
- Artifacts of older generations still used by readers or backups.

Never delete based solely on `.tmp` suffixes or file age. Cleanup should rely on the reference set built from the journal, manifests, reader leases, and retention policies.

A cleanup workflow:

1. Acquire the cleanup or store lock.
2. Build the set of artifacts referenced by `COMMITTED` snapshots.
3. Exclude artifacts still protected by readers/backups.
4. Identify staging belonging to `ABORTED` or uncommitted transactions.
5. Move files needing quarantine into a quarantine area if investigation is required.
6. Delete in small batches and log results.
7. Never touch sidecar lock files or the authoritative journal.

If a file is unreferenced yet transaction state is unclear due to journal corruption, retain it and report an error. The cost of keeping extra data is typically lower than the risk of accidentally deleting unique data.

## 18. Critical Crash Windows

| Crash Point | Remaining Evidence | Classification After Restart |
|---|---|---|
| Before `BEGIN` is forced | Transaction may not exist in journal | Unconfirmed request; check for orphan staging if any |
| After `BEGIN`, before artifacts finish | `BEGIN`, missing or partial artifacts | `PREPARING`; abort/cleanup |
| After writing artifacts, before `PREPARED` | `BEGIN` and artifacts may be valid | Uncommitted; inspect then abort per policy |
| After `PREPARED`, before `COMMIT` | `PREPARED` and all artifacts valid | Prepared but uncommitted |
| While writing `COMMIT` | Journal tail may be truncated | Invalid `COMMIT`; handle as uncommitted |
| After forcing `COMMIT`, before `CURRENT` | Valid `COMMIT`, old `CURRENT` | Committed; rebuild `CURRENT` |
| While replacing `CURRENT` | Old or new `CURRENT` depending on atomic move | Read referenced manifest; recovery repairs if needed |
| After `CURRENT`, before caller response | Transaction may have committed | Caller times out; retry with same transaction ID |
| During cleanup | Commit remains, some staging may remain | Run idempotent cleanup again |

This matrix holds only if write and force ordering match the defined protocol. Changing the ordering requires rebuilding the corresponding crash matrix.

## 19. Testing Incomplete Transaction Detection

Do not test only the case where all files are written successfully. Stop the process at every boundary and confirm recovery classifies correctly.

| Scenario | Fault Injection | Expected Outcome |
|---|---|---|
| Crash before `BEGIN` | Stop before journal append | No commit; no data published |
| Crash after `BEGIN` | Stop before first artifact | Transaction identified as incomplete |
| Crash mid-artifact | Stop after partial bytes | Faulty artifact not referenced by commit manifest |
| Crash after forcing artifacts | Stop before `PREPARED` | Valid artifacts, but transaction uncommitted |
| Crash after `PREPARED` | Stop before `COMMIT` | Recovery aborts or waits per policy; never auto-commits |
| Truncated `COMMIT` frame | Stop mid-commit record write | Parser drops incomplete final frame |
| Crash after forcing `COMMIT` | Stop before updating `CURRENT` | Recovery rolls forward manifest/`CURRENT` |
| Missing artifact of `COMMIT` | Delete an artifact in test copy | Recovery reports committed corruption, does not silently abort |
| Bad checksum | Mutate byte in artifact | Artifact rejected |
| Truncated journal tail | Truncate file mid-last frame | Replay up to last valid frame and handle tail |
| Mid-journal corruption | Mutate byte in mid-log frame | Recovery halts or uses backup per policy |
| Second crash during recovery | Kill while rebuilding `CURRENT` | Next run executes idempotently |
| Two concurrent startups | Start two processes on same store | Only one process performs recovery |
| Retry transaction ID | Resend request after timeout | No duplicate transaction created |
| Cleanup failure | Deny deletion of a staging file | Commit state unchanged; cleanup can retry |

Use a dedicated test data directory. Never simulate power loss or kill processes against production stores. Use fault injection for controlled stops after each step.

## 20. Observability and Diagnostics

When recovery runs, log:

- Transaction ID and generation.
- Last verified journal sequence.
- Counts of `BEGIN`, `PREPARED`, `COMMITTED`, and `ABORTED` transactions.
- Count of verified artifacts.
- Counts of checksum mismatches and missing files.
- Last valid journal offset.
- Counts of orphan staging items retained, quarantined, or deleted.
- Recovered generation manifest.
- Replay duration and index rebuild duration.
- Force, move, directory sync, or cleanup errors.

Never log sensitive payloads. Use transaction IDs and normalized relative paths for diagnostics.

If the journal is corrupted mid-log or a `COMMITTED` transaction's artifact is invalid, escalate status to a critical error. Never report startup success while the store is missing part of its committed data.

## 21. Design Checklist Before Implementing Recovery

- Choose a single source of truth for commit state.
- Define the state machine and valid state transitions.
- Give each transaction a unique ID and clear generation.
- Give each artifact a relative path, length, version, and checksum.
- Write and force artifacts before writing `PREPARED`.
- Write and force the commit record before returning durable acknowledgement.
- Readers use manifest snapshots to observe a consistent multi-file set.
- Recovery runs under an exclusive lock before accepting new writes.
- Distinguish uncommitted `PREPARED` from `COMMITTED` requiring roll-forward.
- Never infer commit from timestamps or file existence.
- Handle incomplete journal tails differently from mid-journal corruption.
- Treat missing artifacts of `COMMITTED` transactions as corruption.
- Recovery can rerun multiple times without duplicating effects.
- Cleanup relies on states and reference sets, not file age alone.
- Checkpoints replace replay only once written, forced, and verified.
- Test every crash window and `UNKNOWN` state.

## 22. Principles to Uphold in Source Code

- A single atomic move does not turn multiple files into an atomic transaction.
- Write artifacts under immutable names to prevent readers from observing partially replaced data.
- Use a journal or commit manifest as the single source of truth.
- Write `BEGIN`/`PREPARED`/`COMMIT` in the defined order and force at required boundaries.
- Consider `COMMITTED` committed only when the commit record/manifest is valid per protocol.
- Use transaction IDs for idempotent retries and recovery.
- Verify lengths, checksums, versions, generations, and cross-artifact relationships.
- Readers open one snapshot manifest and read only that snapshot's artifacts.
- Recovery runs before normal writers resume.
- Use in-JVM locks and sidecar `FileLock` when multiple threads/processes access the store.
- Never delete staging or generations still referenced.
- Never automatically skip mid-journal corruption or corrupted committed artifacts.
- Distinguish uncommitted failures from corrupted committed data.
- Test crashes at every write, force, commit, and publish boundary.
- Document directory metadata synchronization limitations of the deployment platform.

Detecting incomplete transactions after restart is the problem of reconstructing state from durable evidence. When the journal has framing, transaction IDs, commit states, and checksums; artifacts are written immutably; readers use snapshot manifests; and recovery runs under an exclusive lock, the application can determine which transactions to abort, which to roll forward, and which committed transactions need derived structures repaired. Thus, a crash across multiple file writes does not force the system to guess business state from leftover files.
