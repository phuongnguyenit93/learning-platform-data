# Handling Temp Files, Orphan Files, and Unpublished Generations

When an application writes data following a safe protocol, it typically creates a temporary file, writes contents, verifies checksums, forces data, and then renames or updates a manifest to publish the new version. If the process stops between steps, the directory may retain temp files, complete data files not yet referenced, or an entire unpublished generation. These files are neither automatically garbage nor automatically committed data.

Recovery must determine transaction status from the journal, commit markers, manifest generations, and predefined rules. It must distinguish files currently in use by a writer, data prepared yet uncommitted, data committed yet missing a projection update, and files genuinely free of dependencies. Merely deleting every `.tmp` file or automatically adopting every complete file as primary data risks deleting active writes or publishing an uncommitted generation.

In **DATA_PERSISTENCE_FILE_PERSISTENCE**, this topic brings together Path, Files, FileChannel, atomic moves, inter-process locks, checksums, manifests, snapshots, and recovery. The objective is a scanning, classification, roll-forward/rollback, and cleanup workflow that can safely repeat across multiple crashes.

## 1. Why Do Files Remain After a Crash?

A typical file replacement procedure includes:

~~~text
1. Create state.dat.tmp-<transaction-id>
2. Write entire new contents
3. Verify length and checksum
4. FileChannel.force(...)
5. Move temp file to new generation
6. Update manifest or current pointer
7. Directory sync per durability policy
8. Acknowledge caller
~~~

A crash can occur after any step. For example:

- Temp file contains only a partial payload.
- Temp file is complete and forced, yet not published.
- New generation was created, yet manifest still points to the old generation.
- Manifest changed, yet directory sync did not complete.
- Manifest committed, yet the process did not finish deleting temp files or old generations.

Each case demands different handling. Recovery cannot decide solely from filenames or modification times.

## 2. Distinguishing Artifact Types

| Artifact | Meaning | Initial Handling |
|---|---|---|
| Active temp | Temp file currently being written by a writer | Do not read/delete as orphan; verify owner/lease |
| Incomplete temp | Temp file missing bytes or failing checksum | Quarantine or delete after confirming no active writer |
| Prepared temp | Complete, verified contents not yet committed | Wait for commit authority to decide publish vs rollback |
| Orphan data file | Data file unreferenced by manifest/index/journal | Check dependencies, backups, and transactions before cleanup |
| Unpublished generation | New generation created yet unreferenced by current manifest | Roll forward only when journal/commit record permits |
| Retired generation | Old generation superseded yet possibly used by readers/backups | Retain until all dependencies clear |
| Stale manifest temp | Temp manifest file from an earlier publish | Reconcile against generation and commit marker |
| Quarantine file | Suspect corrupted or indeterminate artifact | Keep isolated for investigation/recovery |

"Orphan" describes only that an artifact is unreferenced from the active structure. It does not prove the artifact is safe to delete: backups, older readers, or uncheckpointed journals may still depend on it.

## 3. Transaction Identifiers and File Naming Conventions

Temp filenames should include a unique transaction ID or nonce:

~~~text
store/
  data/
    state-000041.dat
    state-000042.dat
  tmp/
    state.tmp-tx-8f21c4
  manifest/
    current.json
    current.tmp-tx-8f21c4
  journal/
    transactions.log
~~~

A transaction ID lets recovery link temps, generations, journal records, and commit markers. Never reuse IDs after rollback; reusing a name risks mistaking an old artifact for the output of a new transaction.

Filenames are not the source of truth. A file named `state-000042.dat` is not guaranteed committed; a `.tmp` file may also hold complete data. Header and journal metadata govern its actual role.

Naming conventions should:

- Use safe IDs, never incorporating arbitrary user-supplied strings directly.
- Enforce length and character bounds to prevent path traversal.
- Include generation/transaction IDs to distinguish creations.
- Never overwrite another transaction's temp file.
- Place temps on the same filesystem as targets when atomic move is needed.
- Record transaction ID in headers or metadata to cross-check filenames.

## 4. Commit Authority: Which Source Decides Published Data?

Before writing recovery logic, designate a single source of truth for commit state. Common options:

- **Journal:** a forced commit record proves the transaction committed.
- **Commit marker:** an immutable marker containing transaction ID, generation, and checksum created in defined order.
- **Manifest/current pointer:** the committed generation manifest defines the active dataset.
- **Transaction catalog:** a catalog storing the state machine and published generation.

Avoid treating multiple independent sources as equal authorities without defined precedence. For example, if the journal is the commit authority, manifests can be rebuilt from the journal; if the manifest is the commit authority, a temp generation unreferenced by the manifest is not considered published.

Sample rule set:

1. New generation files are written and forced.
2. Journal records `PREPARED` with checksum and generation.
3. Journal records `COMMIT` and forces.
4. Manifest is updated to point to the new generation.
5. Directory sync completes per policy.

In this model, journal `COMMIT` is the logical decision. If a crash occurs after `COMMIT` but before manifest update, recovery rolls the manifest forward. If a crash occurs before `COMMIT`, the new generation was never published and can roll back once no active owner remains.

Another system might designate the manifest as commit authority. Recovery must obey that system's rules rather than mechanically applying this example ordering.

## 5. Transaction State Machine

A generation-publishing transaction may have these states:

~~~text
CREATED
   |
   v
WRITING
   |
   v
PREPARED
   |
   v
COMMITTED
   |
   v
PUBLISHED
   |
   v
ACKNOWLEDGED
~~~

- **CREATED:** transaction ID has been allocated.
- **WRITING:** writer is creating temp files.
- **PREPARED:** files are completely written, checksums valid, and required forces done.
- **COMMITTED:** commit authority confirms transaction committed.
- **PUBLISHED:** current manifest/pointer references the new generation.
- **ACKNOWLEDGED:** caller has been notified of success.

Crashes in each state lead to distinct recovery actions. Notably, `PREPARED` does not mean `COMMITTED`, and `COMMITTED` may not yet mean `PUBLISHED` if the manifest is a projection needing roll-forward.

Never record `ACKNOWLEDGED` before durability policy is satisfied. Conversely, a caller receiving an `IOException` does not prove the transaction did not commit; the failure may have happened after commit and before sending the response.

## 6. Classifying Temps by Metadata, Not Just Extensions

Recovery should read temp headers or transaction metadata:

- Magic number and format version.
- Transaction ID.
- Intended generation.
- Payload size.
- Checksum.
- Artifact status or kind.
- Associated sequence/checkpoint.

Then reconcile against journal/manifest to classify. A temp with a valid checksum proves only that bytes match the checksum; it does not prove the transaction committed.

If headers are unreadable or format version is unsupported, never auto-delete. Move the artifact to quarantine or report an error for operator decision. Where data recovery matters, preserving evidence beats premature cleanup.

## 7. Do Not Delete Temps In Use by Writers

Another process may actively be creating a temp file when recovery runs. If recovery deletes files solely because they exceed an age threshold, a writer may still be writing or temporarily paused.

Before handling a temp, recovery must:

1. Acquire a recovery/coordination lock shared with writers.
2. Verify the writer owner or transaction lease is no longer active.
3. Check transaction ID and generation.
4. Reconcile against the journal to determine state.
5. Only then transition the temp to rollback, roll-forward, or quarantine.

Across multiple JVMs, combine an in-JVM lock with `FileLock` on a stable lock file. Every writer and recovery process must follow the same protocol. Within the same JVM, treat `OverlappingFileLockException` as lock contention, not proof of a stale transaction.

If recovery cannot acquire the lock or the filesystem cannot identify owners, defer destructive actions. Timestamps aid diagnostics, not as replacements for leases, locks, or commit records.

## 8. Crash Matrix for Temp Writing and Publishing

Assuming the journal is the commit authority:

| Crash Point | Remaining Artifacts | Recovery Decision |
|---|---|---|
| After `CREATE_NEW`, before writing payload | Empty temp or partial header | Confirm owner dead, roll back temp |
| Mid-way through writing payload | Temp fails length/checksum | Quarantine or delete per policy once no writer exists |
| After write completes, before force | Temp looks complete yet durability unconfirmed | Uncommitted; check journal, typically roll back if no `COMMIT` |
| After force, before `PREPARED` | Temp may be valid yet journal lacks state | Reconcile transaction; do not auto-publish |
| After `PREPARED`, before `COMMIT` | Temp valid, transaction uncommitted | Roll back or retain for retry per policy; never auto-publish |
| After `COMMIT`, before manifest update | New generation committed yet unpublished by current pointer | Roll forward manifest |
| After manifest update, before directory sync | Namespace durability unconfirmed | Check manifest/journal then complete sync or recover |
| After directory sync, before ACK | Data published, caller may lack response | Return committed status on retry via transaction/idempotency ID |
| After ACK, before cleaning old temps | New data active, old artifacts remain | Retain if dependencies exist; otherwise GC |

The matrix must match the exact commit authority and write/force/publish order of your implementation. Never treat this table as universal if your actual protocol differs.

## 9. Roll-Forward and Rollback

Recovery generally has two directions:

**Roll-forward:** finalize a committed transaction. For example, the journal recorded `COMMIT` while the manifest still points to the old generation; recovery verifies the target generation and updates the manifest.

**Rollback:** discard or deactivate an uncommitted transaction. For example, a temp exists without `PREPARED`/`COMMIT` in the journal and the writer died; recovery moves the temp to quarantine or deletes per policy.

Never choose direction solely based on file existence. Follow the commit authority:

~~~text
Journal says COMMIT
    |
    +-- generation valid --> roll-forward publication
    |
    +-- generation missing/corrupt --> stop and report corruption

Journal has no COMMIT
    |
    +-- active owner/lease --> leave untouched
    |
    +-- no owner, incomplete temp --> rollback/quarantine
    |
    +-- no owner, prepared temp --> follow explicit abort/retry policy
~~~

If the journal states committed yet the generation is missing or fails checksum, never silently revert to the old generation as if no commit happened. That may be post-commit data loss; halt or invoke repair/backup per policy.

## 10. Unpublished Generations

Many stores use immutable generations:

~~~text
store/
  generations/
    gen-000041/
    gen-000042/
  CURRENT
~~~

New generations are built in dedicated directories. Once complete, the application publishes by replacing `CURRENT` or the manifest. The existence of a generation directory does not mean it is active.

Recovery must distinguish:

- Generation currently referenced by `CURRENT`.
- Generation committed in the journal yet `CURRENT` not updated.
- Generation actively being built by a writer.
- Complete generation not yet committed.
- Old retired generation still depended upon by readers/backups.
- Orphan generation with no commit record or dependency.

If the journal is commit authority, recovery can roll `CURRENT` forward for committed generations. If a generation is uncommitted, never pick it merely because its generation number is larger.

## 11. Updating the Current Pointer Safely

A current pointer can be a small file containing generation ID and checksum:

~~~text
CURRENT:
generation=42
manifestChecksum=...
~~~

Publication typically proceeds:

1. Write generation 42's manifest to a temp file in the same directory.
2. Force the temp manifest file.
3. Write the commit record per protocol.
4. Move temp manifest to the immutable generation manifest or replace the current pointer.
5. Directory sync per durability policy.

When using `ATOMIC_MOVE`, handle `AtomicMoveNotSupportedException` according to the durability contract. Never silently fall back to copy/delete if atomicity is mandatory. With immutable generations, publishing a small pointer replaces updating many data files at once.

## 12. Orphan Files: When Is Deletion Safe?

A file unreferenced by the current manifest may be:

- A temp file from an uncommitted transaction.
- A committed generation whose manifest projection hasn't updated yet.
- An older segment still in use by readers.
- A file belonging to a valid backup or snapshot generation.
- An artifact created by incomplete compaction.
- A file left behind after a rollback.

Before deleting an orphan, verify:

1. No active writer/transaction owner.
2. No commit record or valid manifest generation referencing it.
3. No active reader lease or backup pin.
4. No journal/recovery dependency.
5. File is not the sole source needed for repair.
6. Retention policy allows deletion.
7. Cleanup decision can be recorded and re-executed idempotently.

If any dependency cannot be ruled out, treat the file as unsafe to delete.

## 13. Quarantining Instead of Deleting Immediately

For artifacts of uncertain state, move them into a quarantine directory:

~~~text
store/
  quarantine/
    tx-8f21c4.state.tmp
    gen-000043/
~~~

Quarantine removes the artifact from normal lookup paths while retaining data for investigation or repair. Moving to quarantine is also a namespace mutation and must obey locks, journaling, and durability policy.

Never move a temp currently held open by a writer. Before quarantining, verify the transaction owner has stopped. If rename is non-atomic on the target filesystem or crosses filesystems, do not treat move as instantaneous.

Quarantine metadata should record reason, transaction ID, discovery time, checksum if readable, and related generation. Never log sensitive payloads.

## 14. Example: Scanning a Temp Directory with Java NIO

The following example only lists candidate temps in a specified directory. It neither deletes nor publishes files. It uses `List.copyOf`, requiring Java 10 or higher:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

static List<Path> findTempCandidates(Path tempDirectory) throws IOException {
    if (tempDirectory == null || !tempDirectory.isAbsolute()) {
        throw new IllegalArgumentException("tempDirectory must be absolute");
    }
    if (!Files.isDirectory(tempDirectory, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Invalid temp directory: " + tempDirectory);
    }

    List<Path> candidates = new ArrayList<>();
    try (DirectoryStream<Path> stream =
                 Files.newDirectoryStream(tempDirectory, "*.tmp-*")) {
        for (Path candidate : stream) {
            if (Files.isRegularFile(candidate, LinkOption.NOFOLLOW_LINKS)) {
                candidates.add(candidate);
            }
        }
    }
    return List.copyOf(candidates);
}
~~~

This method filters for regular files and avoids following symbolic links. It merely builds a list for subsequent recovery classification; never infer which candidate is stale from filename or file age. If the directory holds vast numbers of files, process in batches to bound memory.

## 15. Verifying Candidates Before Processing

For each candidate:

1. Read `BasicFileAttributes` with `NOFOLLOW_LINKS`.
2. Confirm file type and size limits before allocating memory.
3. Read header per known format.
4. Verify magic, version, transaction ID, and generation.
5. Verify length and checksum.
6. Reconcile with journal/manifest/commit markers.
7. Check writer leases, reader leases, and backup dependencies.
8. Choose roll-forward, rollback, quarantine, or defer.

Never use `Files.exists()` as sole proof. It can return `false` when status is indeterminate due to permissions or I/O errors. When performing specific file operations, handle `NoSuchFileException` and corresponding I/O errors directly.

If metadata is invalid, never use lengths taken from the file for unbounded allocations. Set upper limits for headers, payloads, and total frames; check for overflow during size math.

## 16. Idempotency: Recovery Must Be Repeatable

Recovery itself can crash mid-recovery. For example, it may have written `ROLLBACK_STARTED` yet not deleted the temp, or updated `CURRENT` yet not written `PUBLISHED`.

A solid recovery protocol must support re-running:

- Rolling forward a committed generation multiple times yields the exact same `CURRENT`.
- Rolling back an already-deleted temp never breaks other transactions.
- Quarantining does not move the same artifact to a different name on each run.
- Orphan cleanup deletes only verified transactions/generations.
- Commit markers and generation manifests are never reused.
- Recovery logs carry transaction ID and sequence to recognize completed steps.

Operations should yield clear outcomes such as `ALREADY_PUBLISHED`, `ALREADY_QUARANTINED`, `ALREADY_DELETED`, or `RETRY_REQUIRED`, rather than treating every absence as a fatal error.

## 17. Startup Recovery Order

Startup recovery can follow this sequence:

1. Acquire exclusive recovery lock; ensure no other writer is modifying the store.
2. Read and verify current manifest/commit authority.
3. Read journal and determine up to which sequence transactions have committed.
4. Verify the active generation and required dependencies.
5. Roll forward committed transactions whose projections were not updated.
6. Mark or quarantine uncommitted transactions whose owners are dead.
7. Verify indexes/snapshots reference the matching generation.
8. Build list of orphan candidates.
9. Clean up only eligible artifacts; retain indeterminate ones.
10. Force/publish recovery metadata per durability policy.
11. Release recovery lock and allow writers to run.

Never allow writers to start before recovery finishes if writers might reuse filenames, generations, or offsets currently under inspection by recovery.

## 18. Recovery Locks and Multi-Process Coordination

If two processes run startup recovery simultaneously, they could concurrently delete temps or swap manifests. Use a dedicated, stable lock file:

~~~text
store/
  locks/
    recovery.lock
  journal/
  tmp/
  generations/
~~~

Within the same JVM, use a shared `ReentrantLock`; across processes, use `FileLock` on `recovery.lock` if supported by the filesystem. Never delete the lock file after releasing it. If `tryLock()` returns `null`, another process is recovering; wait or report store busy per policy.

`FileLock` does not replace durability. Recovery must still force updated files and sync directory entries as required. On NFS/SMB or container volumes, test lock and rename semantics in the deployment environment.

## 19. Never Use `mtime` as the Sole Decision Maker

Some systems apply rules like "delete temps older than 24 hours." While useful for generating inspection lists, age alone is insufficient for automatic deletion:

- A writer may be paused longer than the threshold.
- System clocks can shift.
- Files copied or restored change timestamps.
- Backups or repair tools may keep files open longer.
- A committed transaction awaiting projection can appear old.

Use `mtime` only as a triage hint, never as commit authority. Combine transaction leases, locks, journals, generations, and dependency catalogs.

## 20. Crash Matrix for Unpublished Generations

| Generation State | Current Pointer | Commit Authority | Action |
|---|---|---|---|
| Being written | Points to old generation | Uncommitted | Wait for owner; if owner dead, roll back/quarantine |
| Complete, valid checksum | Points to old generation | Uncommitted | Do not auto-publish; follow abort/retry policy |
| Committed | Points to old generation | New commit | Roll pointer forward after verifying generation |
| Committed and published | Points to new generation | New commit | Retain new generation; clean old artifacts once dependencies clear |
| New generation corrupted | Points to old or new generation | New commit | Halt and report corruption; repair/backup, do not blindly fall back |
| Old generation retired | Points to new generation | New commit | Wait for reader/backup dependencies before GC |

A larger generation number does not imply newer in a committed sense. Check journal/manifest sequence and checksums.

## 21. Handling Temp Manifests and Corrupted Manifests

The manifest is usually the most critical metadata for locating generations. A temp manifest may be incomplete or complete yet unpublished.

- If the active manifest is valid and the temp manifest has no commit record, keep or clean up the temp per policy; do not replace the current manifest.
- If the journal confirms a new generation committed while the current manifest remains old, build a new manifest from the journal and verified generation.
- If the active manifest is corrupted while the journal and generation suffice to reconstruct it, rebuild per commit authority.
- If neither manifest nor journal provides sufficient basis, halt recovery and require repair/backup.

Never pick the manifest with the highest generation number in a directory without checking commit authority. It could be experimental, a temp file, or an unpublished artifact.

## 22. Limits of Atomic Move and Directory Sync

`Files.move(..., ATOMIC_MOVE)` asks the provider to perform an atomic move if supported. If source and target sit on different filesystems, atomic move is generally unavailable. Keep temps in the same directory or filesystem as targets whenever atomic replacement is required.

If the provider throws `AtomicMoveNotSupportedException`, the application must follow its defined durability contract:

- If atomic publication is mandatory, fail and report error.
- If fallback is allowed, require a dedicated copy/verify/commit protocol and corresponding recovery.
- Never pretend copy-then-delete shares the atomicity of rename.

`FileChannel.force(true)` syncs file contents and metadata per the API contract, yet does not automatically force directory entries after create, rename, or delete. Java SE provides no portable directory force API across platforms. Use native/platform-specific implementations or document the durability boundary.

## 23. Example: Classifying Recovery Decisions

A classification result should express clear actions:

~~~java
enum RecoveryAction {
    DEFER_ACTIVE,
    DEFER_POLICY,
    ROLL_FORWARD,
    ROLLBACK,
    QUARANTINE,
    NO_ACTION,
    STOP_AND_REPORT
}

enum CommitState {
    UNKNOWN,
    PREPARED,
    COMMITTED,
    PUBLISHED
}

static RecoveryAction decide(
        boolean ownerActive,
        boolean artifactValid,
        CommitState commitState,
        boolean referencedByCurrentManifest,
        boolean preparedAbortAuthorized) {

    if (ownerActive) {
        return RecoveryAction.DEFER_ACTIVE;
    }
    if (commitState == CommitState.UNKNOWN) {
        return RecoveryAction.STOP_AND_REPORT;
    }
    if (commitState == CommitState.COMMITTED) {
        if (!artifactValid) {
            return RecoveryAction.STOP_AND_REPORT;
        }
        return referencedByCurrentManifest
                ? RecoveryAction.NO_ACTION
                : RecoveryAction.ROLL_FORWARD;
    }
    if (commitState == CommitState.PUBLISHED) {
        return referencedByCurrentManifest
                ? RecoveryAction.NO_ACTION
                : RecoveryAction.STOP_AND_REPORT;
    }
    if (!artifactValid) {
        return RecoveryAction.QUARANTINE;
    }
    if (commitState == CommitState.PREPARED) {
        return preparedAbortAuthorized
                ? RecoveryAction.ROLLBACK
                : RecoveryAction.DEFER_POLICY;
    }
    return RecoveryAction.STOP_AND_REPORT;
}
~~~

This is solely an example of expressing decisions; real implementations must also check transaction ID, generation, backup/reader dependencies, journal sequence, and commit authority. `UNKNOWN` must halt and report errors if the journal is unreadable or hits I/O errors; never treat it as an uncommitted transaction. `PREPARED` may roll back only when the transaction protocol or operator policy authorizes abort; without a decision, preserve and defer.

## 24. Testing Recovery

Tests should cover:

1. Crash after creating temp but before writing header.
2. Crash mid-payload and mid-checksum.
3. Crash after write completes but before force.
4. Crash after force but before `PREPARED`.
5. Crash after `PREPARED` but before `COMMIT`.
6. Crash after `COMMIT` but before manifest publication.
7. Crash after manifest move but before directory sync.
8. Crash after publish but before ACK.
9. Writer holding temp while recovery starts; recovery must wait or defer.
10. Two processes starting recovery concurrently; only one runs.
11. Complete yet uncommitted generation is never auto-published.
12. Committed generation with old pointer rolls forward.
13. Temp manifest with invalid checksum is quarantined.
14. Orphans with backup pins or reader leases are not deleted.
15. Recovery crashing mid-rollback/cleanup yields correct results when re-run.
16. `AtomicMoveNotSupportedException`, force failures, and directory sync failures handled per policy.
17. Symlinks or paths outside storage root rejected.
18. Unreadable journal/manifest halts recovery safely.

Crash tests can place hooks at each boundary to terminate the process and restart. Killing a process does not fully simulate power loss; power-loss testing requires the target filesystem and storage device.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting all `.tmp` files at startup | Deletes temps of active writers | Recovery lock, owner lease, and transaction ID |
| Publishing temp solely on valid checksum | Publishes uncommitted transaction | Reconcile commit authority |
| Selecting generation with highest number | Picks uncommitted generation | Check journal/manifest sequence |
| Treating unreferenced files as trash | Ignores backup/reader/journal dependencies | Check all dependencies |
| Using `mtime` to declare stale | Deletes temp of paused writer | Use locks/leases and commit metadata |
| Rolling back when journal says `COMMIT` | Loses a committed change | Roll forward per commit authority |
| Rolling forward when generation is corrupted | Publishes invalid data | Halt, quarantine, and repair |
| Running recovery concurrently with writers | Race deleting/renaming temps | Exclusive recovery coordination |
| Skipping directory sync | Namespace misses durability policy | Platform-specific sync or document limitation |
| Non-idempotent recovery | Crash inside recovery makes store unbootable | Record state/intent and design safe repeatable operations |

## 26. Implementation Checklist

- [ ] Every transaction has a unique ID and clear generation.
- [ ] Single commit authority and `PREPARED`/`COMMIT`/`PUBLISH` order defined.
- [ ] Temps carry header, format version, length, and checksum.
- [ ] Temps created with unique names, never overwriting other transactions.
- [ ] Writers and recovery share coordination locks.
- [ ] Never delete temps while owner/lease is active or state unknown.
- [ ] Distinguish prepared, committed, and published.
- [ ] Roll forward only when confirmed by commit authority.
- [ ] Roll back only when transaction is uncommitted and ownerless.
- [ ] Orphans checked for reader, backup, journal, and retention dependencies.
- [ ] Unpublished generations never chosen merely for higher numbers.
- [ ] Artifacts of unclear state quarantined or preserved.
- [ ] Recovery is re-runnable and tracks transaction/GC intent.
- [ ] Test all crash windows, multi-process runs, and target filesystems.

## 27. Self-Check

1. Why does a temp file with a valid checksum not prove it was committed?
2. What role does the commit authority play in deciding roll-forward vs rollback?
3. Distinguish `PREPARED`, `COMMITTED`, and `PUBLISHED`.
4. Why must temps never be deleted solely by `.tmp` suffix or `mtime`?
5. When can a complete yet unpublished generation be rolled forward?
6. Why does recovery need an exclusive lock before scanning and cleaning artifacts?
7. Which components may an orphan file still depend on?
8. If the journal records `COMMIT` yet the target generation is corrupted, what should recovery do?
9. Why must recovery be idempotent when recovery itself can crash?
10. Does `FileChannel.force(true)` guarantee directory entries are durable after rename?

Temp files, orphan files, and unpublished generations are normal leftovers of interrupted multi-step write flows. Reliable recovery must lock the proper scope, verify ownership and metadata, and reconcile with the commit authority before deciding roll-forward, rollback, quarantine, or cleanup. Never delete merely because a file looks old or is unreferenced by the current manifest; clean up only after transactions and all dependencies have been resolved. Idempotent design ensures the same procedure can safely resume if recovery itself is interrupted.
