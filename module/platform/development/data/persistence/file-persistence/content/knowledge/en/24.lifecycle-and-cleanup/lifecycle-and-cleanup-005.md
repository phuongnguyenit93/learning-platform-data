# Cleaning Up Leftover Temporary Files After Abnormal Process Termination

When a process is killed, the JVM crashes, power fails, or a container stops abruptly, cleanup steps inside `finally` blocks and shutdown hooks may fail to run. Partially written temporary files, unpublished snapshots, or staging artifacts may remain on disk. If the next startup blindly deletes all `.tmp` files, the application may accidentally delete data belonging to a still-active writer or committed data that had not yet been published.

Cleaning up temporary files after a crash is part of the recovery protocol. Before deleting, the application must determine which transaction a file belongs to, whether the writer is still active, whether the transaction committed, whether the artifact has any dependencies, and whether journal/manifest states are trustworthy. File age and filename only help identify candidates; they do not prove a file is orphaned.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, cleanup must coordinate with `Path`, `Files`, atomic replace, append-only journals, inter-process locking, durability, and crash recovery. The goal is to reclaim unneeded staging files while preserving committed data and evidence required for repair.

## 1. Why Do Temporary Files Remain After a Crash?

A safe write workflow usually creates an intermediate file before replacing the target file:

~~~text
Create temp
    |
    v
Write payload
    |
    v
Force temp
    |
    v
Validate checksum / format
    |
    v
Publish by atomic move
    |
    v
Update manifest / commit state
    |
    v
Cleanup remaining artifacts
~~~

Crashes can occur between any two steps. Examples:

- Crash right after creating temp before finishing writes.
- Crash after writing payload but before `force()`.
- Crash after `force()` but before recording the commit decision.
- Crash after the commit decision but before atomic move.
- Crash after move but before manifest or journal updates.
- Crash after publish but before deleting sidecar metadata.

Each crash point leaves a different state. Recovery must rely on the protocol and commit authority to select the proper action.

## 2. Do Not Delete Based Solely on Filename or File Age

The following rules are unsafe:

~~~java
if (fileName.endsWith(".tmp")) {
    Files.deleteIfExists(path);
}
~~~

Or:

~~~java
if (Files.getLastModifiedTime(path).toMillis() < cutoff) {
    Files.deleteIfExists(path);
}
~~~

A `.tmp` name may belong to an active writer. Timestamps may be altered by copies, restores, clock skew, or manual operations. An old file may be retained for readers/backups; a brand-new file may have been left behind after a crash.

Age thresholds should serve only as a screening filter to find candidates. Deletion decisions need further evidence: recovery lock acquired, no remaining writer owner, transaction in a terminal state or abort permitted, no remaining dependencies, and the artifact matching registered metadata.

## 3. Distinguishing Artifact Types

A staging directory may hold several kinds of files:

| Artifact | Example | Handling |
|---|---|---|
| Temp actively being written | store-a81.tmp | Defer while writer still holds ownership |
| Prepared temp | Payload forced, no commit decision yet | Abort/delete if protocol confirms uncommitted |
| Temp of committed transaction | Commit decision durable, not yet published | Roll forward per protocol |
| Published temp with leftover metadata | Target exists, sidecar uncleaned | Reconcile then clean up redundant artifact |
| Orphan without transaction | File lacks matching journal entry | Quarantine or investigate |
| Corrupt/unreadable file | Invalid header or checksum | Keep evidence, quarantine, or halt |
| File belonging to active generation | Segment/snapshot with reader or backup dependency | Defer until dependencies end |

Do not lump all cases into "old files". Cleanup must understand each artifact's role.

## 4. Putting Transaction IDs in Names and Metadata

Every write should have a unique transaction ID. Temp filenames can use a fixed prefix plus a random token:

~~~text
store-tx-7f3a2c91.tmp
store-tx-7f3a2c91.meta
~~~

Names enable quick candidate discovery but are not proof of ownership. Metadata or the journal must record:

- Store ID and transaction ID.
- Process instance ID or writer epoch.
- Start timestamp and schema/format version.
- Relative temp path inside the staging directory.
- Target generation or destination key.
- Expected length and checksum/digest.
- Sequence range or record count.
- Transaction state and journal sequence.

Do not use PID as the transaction ID. PIDs can be reused after a process exits. Use UUIDs for process instances and transactions, along with writer epochs or fencing tokens if the protocol must block old owners from continuing to write.

## 5. The Journal Is the Commit Authority

Recovery needs to know whether a transaction committed. Do not infer that from whether the temp file has enough bytes or a valid checksum. A valid payload might still be uncommitted.

A usable state machine:

~~~text
BEGIN
  |
  v
WRITING
  |
  v
PREPARED
  |
  +---- abort decision ----> ABORTED
  |
  +---- commit decision ---> COMMIT_DECIDED
                                  |
                                  v
                              PUBLISHED
                                  |
                                  v
                               CLEANED
~~~

Meanings:

- `BEGIN`: transaction ID durably registered before creating temp.
- `WRITING`: writer is writing the artifact.
- `PREPARED`: payload written and verified; no commit decision yet.
- `ABORTED`: protocol decided to cancel the transaction.
- `COMMIT_DECIDED`: commit authority durably recorded; recovery must complete or handle per commit protocol.
- `PUBLISHED`: data published at target location/manifest.
- `CLEANED`: temporary artifacts and unneeded metadata reclaimed.

State can be persisted in an append-only journal. Each transition must have a sequence, transaction ID, checksum, and durability rule. When the journal is unreadable or transitions conflict, state is `UNKNOWN`; never treat `UNKNOWN` as `ABORTED`.

## 6. Write BEGIN Before Creating Temp

To prevent temp files without transaction trails, write a durable `BEGIN` before creating the artifact:

~~~text
1. Allocate transaction ID
2. Append BEGIN(transactionId, tempName, target)
3. Force journal
4. Create temp file
5. Write payload
6. Force temp
7. Verify length and digest
8. Append PREPARED
9. Force journal
10. Append COMMIT_DECIDED
11. Force journal
12. Atomic publish and update manifest
13. Append PUBLISHED
14. Force journal
15. Cleanup temp metadata
~~~

Exact ordering depends on the storage protocol, but the commit decision must be durably recorded authority before recovery considers a transaction eligible for roll-forward. If a temp file appears with no matching `BEGIN`, treat it as an unattributed orphan and quarantine/investigate rather than deleting immediately.

## 7. Recovery Locks and Writer Coordination

Cleanup must not scan directories while writers may be creating, writing, or publishing files. A simple approach uses a store-wide exclusive lock:

1. Every writer must acquire the same lock before modifying store/staging.
2. Recovery acquires the exclusive lock before scanning.
3. If the lock cannot be acquired, another process owns the store; recovery defers.
4. Scan and decide cleanup only when the protocol ensures no active writer remains.

If writers lock per transaction or partition, recovery must acquire the corresponding lock set or use a recovery barrier obeyed by all writers. Never assume a single file's lock protects the entire staging directory.

`FileLock` is typically advisory: every process must obey the protocol. Semantics must be tested on the deployment filesystem, especially network filesystems.

## 8. Using FileLock in Java

The following example acquires a stable lock file before recovery:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runRecoveryUnderLock(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        final FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException exception) {
            throw new IOException(
                    "A thread in this JVM already holds the recovery lock",
                    exception);
        }

        if (lock == null) {
            throw new IOException(
                    "Store is in use by another process; deferring recovery");
        }

        try (lock) {
            performRecovery();
        }
    }
}
~~~

`performRecovery()` is implemented by the application. The example uses `tryLock()` to avoid blocking indefinitely. Within the same JVM, overlapping lock regions may throw `OverlappingFileLockException`; across processes, lock contention typically returns `null`. I/O errors must still propagate to the caller.

Keep lock files stable: do not delete or replace the lock file after releasing. If one process locks an old inode while another creates a new lock file with the same name, the two processes could accidentally lock two distinct file objects on certain filesystems.

## 9. PIDs and Heartbeats Do Not Prove a Writer Is Dead

Do not rely solely on:

- PID no longer exists: PIDs can be reused or belong to different process namespaces.
- PID still exists: the process might no longer own the transaction.
- Overdue heartbeat: the process could be paused, the host slow, or clocks skewed.
- Old mtime: the file may be held long-term by design.

Use OS-managed locks or leases with fencing tokens. Leases must have expiry, renewal, clock assumptions, and fencing rules so old owners cannot continue writing after new owners take over. Without fencing, heartbeats are observational signals only, not safety locks.

## 10. Classifying Candidates with Java NIO

Scanning should inspect only reserved prefixes/namespaces. Never follow symbolic links when reading metadata:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;

static List<Path> listRegularTempCandidates(Path staging)
        throws IOException {
    List<Path> candidates = new ArrayList<>();

    try (DirectoryStream<Path> entries =
                 Files.newDirectoryStream(staging, "store-tx-*.tmp")) {
        for (Path entry : entries) {
            BasicFileAttributes attrs = Files.readAttributes(
                    entry,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);

            if (attrs.isRegularFile()) {
                candidates.add(entry);
            }
        }
    }

    return List.copyOf(candidates);
}
~~~

This example uses `List.copyOf`, requiring Java 10 or later. It only lists regular-file candidates; it does not conclude files are stale, read the journal, or delete files. Symbolic links, directories, or unexpected file types must be logged and handled under a separate security policy.

The staging directory must be protected so attackers cannot swap entries during the recovery scan. If the threat model allows concurrent namespace tampering, consider `SecureDirectoryStream` when supported by the provider and operate relatively through the opened directory handle.

## 11. Verifying Metadata Before Deciding

For each candidate:

1. Verify the path sits inside the configured staging directory.
2. Read attributes with `NOFOLLOW_LINKS`.
3. Confirm file type and owner/permissions per policy.
4. Parse headers/sidecars according to supported format versions.
5. Verify transaction ID, temp name, and store ID match the journal.
6. Verify length, checksum, and target generation.
7. Read the latest transaction state from the journal.
8. Identify dependencies: readers, snapshots, backups, indexes, or migrations.
9. Choose `DEFER`, `ABORT`, `ROLL_FORWARD`, `QUARANTINE`, or `CLEANUP`.

Do not trust file-provided metadata without verifying integrity. If intentional tampering protection is needed, use MACs/signatures or appropriate filesystem permissions; checksums detect only accidental corruption.

## 12. Recovery Decision Table

| Journal state | Artifact | Action |
|---|---|---|
| Writer still holds lock | Any active state | DEFER_ACTIVE |
| BEGIN/WRITING | Temp matching transaction, no commit decision | Abort per protocol then clean up |
| PREPARED | Valid temp, uncommitted | Abort only if protocol permits; otherwise defer |
| ABORTED | Temp still exists, no dependencies | Idempotent cleanup |
| COMMIT_DECIDED | Valid temp, target unpublished | ROLL_FORWARD |
| COMMIT_DECIDED | Target published, manifest needs reconciliation | Complete publish metadata then verify |
| PUBLISHED | Leftover temp/sidecar, no dependencies | Cleanup |
| CLEANED | Artifact reappeared or metadata conflicts | Quarantine and investigate |
| Journal UNKNOWN/corrupt | Any related artifact | STOP or QUARANTINE; never guess |
| No matching journal entry | Unregistered orphan | Quarantine/defer per retention policy |

Specifically, `COMMIT_DECIDED` must never be cleaned up as an abandoned temp. Commit authority requires recovery to finish the transaction or raise an error if impossible.

## 13. How Roll-Forward and Abort Differ

**Abort** applies when the protocol proves the transaction never reached a commit decision. Recovery writes `ABORTED`, forces the journal, and deletes temp and sidecar files after checking no dependencies remain.

**Roll-forward** applies when the commit decision is durable. Recovery verifies the payload, proceeds with atomic move or manifest update under the same transaction ID, verifies the target, and writes `PUBLISHED`. Do not create a new transaction for the same data.

If an artifact is corrupted after a commit decision, do not silently turn it into an abort. That is an integrity failure requiring halting, quarantining, and repairing from backups/independent sources. A committed decision whose payload is invalid requires investigation.

## 14. Quarantining When Evidence Is Insufficient

Quarantine is appropriate when:

- Journal or metadata cannot be read.
- File lacks a matching transaction ID.
- Header, length, or checksum is invalid.
- File type/owner/permissions violate policy.
- Commit state conflicts with the manifest.
- Writer owner or dependencies cannot be determined.

Quarantine should preserve raw original bytes, write investigation metadata, and restrict access permissions. When moving files, use a protected quarantine directory on the same filesystem if atomic move is required. Never modify original file contents during investigation.

If even quarantining is unsafe or the namespace cannot be determined, stop recovery and report an error instead of attempting moves/deletes.

## 15. Cleanup Must Be Idempotent

Recovery itself may crash again. Therefore, any cleanup action must be repeatable:

- `Files.deleteIfExists()` on verified artifacts can run repeatedly.
- Journal transitions must include transaction IDs and sequences to detect already-recorded transitions.
- Quarantine destinations need stable names or deterministic IDs to avoid duplicating artifacts.
- Manifest updates must be idempotent by generation/transaction ID.
- Never delete source before target or quarantine is verified.

If a crash happens after deleting temp but before writing `CLEANED`, the next recovery run sees the file absent and can complete the journal transition. Do not treat file absence as proof a transaction published; cross-check the target and journal.

## 16. Deleting Verified Files

After recovery holds the lock, verifies the transaction is aborted/terminal with no dependencies, and confirms the candidate lies in the dedicated staging directory, it can be deleted:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteVerifiedTemp(Path candidate) throws IOException {
    return Files.deleteIfExists(candidate);
}
~~~

This function is just the final step. Callers must complete all verification and coordination steps before invoking it. Never pass paths taken directly from journals or untrusted inputs without checking root, filename, and file identity.

If deletion fails due to permissions, sharing violations, or I/O errors, record the candidate and retry per policy. Never loop infinitely during startup and block the entire service without time bounds and alerts.

## 17. Do Not Delete Lock Files After Recovery

A lock file is usually a stable entry, such as `store.lock`. Its contents may be empty; its permissions and location must be protected. Processes open the file and lock the needed region.

Do not delete `store.lock` when recovery finishes. Another process may already have that file open and be waiting on the lock. If the file is unlinked and recreated, old and new processes can end up locking different file objects despite sharing the same pathname.

If owner/epoch metadata is needed, update its contents per protocol while holding the lock. Never use lock file deletion to signal lock release; closing/releasing the handle is the release operation.

## 18. Stale Age and Retention Windows

Age thresholds help narrow the candidates needing inspection:

~~~text
now - createdAt > minimumTempRetention
~~~

However, evaluate age only after acquiring the recovery lock and confirming no writer owner remains. Choose retention large enough to cover:

- Maximum transaction write duration.
- Possible pause/retry durations.
- Backup or snapshot completion times.
- Reader lease and migration dependency lifetimes.
- Clock skew across hosts if timestamps are compared across nodes.

Prefer journal-managed timestamps/sequences over file mtime. Never use wall clocks alone as a fencing mechanism.

## 19. Multiple Processes and Network Filesystems

`FileLock` and atomic move semantics depend on the filesystem/provider. For network filesystems, container volumes, or shared mounts:

- Verify locks are enforced across processes and hosts.
- Verify atomic moves are genuinely supported.
- Check directory entry caching/visibility.
- Evaluate force and durability of server-side storage.
- Use a single owner service if lock semantics cannot be guaranteed.
- Use distributed leases with fencing tokens if writers span multiple hosts.

Never use a local PID or mtime from one host to conclude a process on another host is dead. Without reliable coordination, disable automatic cleanup or run it only on a designated node.

## 20. Limits of Physical Deletion

`Files.delete()` removes a directory entry per filesystem semantics; it does not prove bytes vanished from hardware. SSD wear leveling, copy-on-write, snapshots, backups, and journals can retain old copies.

If temp files contain secrets:

- Use encryption-at-rest with proper key management.
- Minimize retention time and access permissions.
- Protect quarantine/backups like primary data.
- Destroy keys or retire artifacts per retention policy if encryption architecture supports it.
- Never advertise `delete` as secure erasure.

Secure erasure is a property of the full storage stack and device policies, not a single Java call.

## 21. Cleanup When Disk Is Nearly Full

Temp files can consume significant space after a crash. Still, mistakenly deleting a committed transaction is worse than temporary space pressure.

Prioritize:

1. Measure usage by staging namespace and artifact type.
2. Clean verified `ABORTED` transactions.
3. Clean `PUBLISHED` artifacts with no remaining dependencies.
4. Quarantine orphans within bounded quotas.
5. Never delete `COMMIT_DECIDED` or `UNKNOWN` just to free disk space.
6. Alert when quarantine/staging exceeds quotas.

If disk exhaustion prevents recovery from writing journal or quarantine metadata, leave data intact and raise an operational error. Reserving dedicated space for recovery metadata may be necessary.

## 22. Observability and Audit

Track:

- Count of temp files by transaction state.
- Total bytes in staging and quarantine.
- Age of oldest candidate.
- Count of aborted, rolled-forward, deferred, and quarantined transactions.
- Count of `UNKNOWN`/corrupt journal entries.
- Lock contention and recovery deferral counts.
- Cleanup failures by exception class.
- Recovery duration and artifacts processed per run.
- Count of temp files lacking matching journal entries.

Audit events should record store ID, transaction ID, relative path, before/after state, action, reason code, process instance/epoch, and timestamp. Never log sensitive payloads or secrets.

## 23. Runbook When Discovering Many Temp Files After a Crash

1. Stop accepting new writes or put the store into recovery mode.
2. Acquire the recovery lock per protocol.
3. Verify the journal is readable and sequences are continuous.
4. Scan the staging directory without following symbolic links.
5. Reconcile each candidate against transaction ID and metadata.
6. Classify as `ACTIVE`, `ABORTED`, `COMMIT_DECIDED`, `PUBLISHED`, or `UNKNOWN`.
7. Abort/clean uncommitted transactions per policy.
8. Roll forward committed transactions.
9. Quarantine orphans or corrupt artifacts.
10. Verify manifests, generations, checksums, and indexes post-recovery.
11. Record audits/metrics and re-enable writers only once the store is consistent.

If many files are corrupt together or the journal has sequence gaps, halt automatic cleanup and inspect the filesystem, hardware, backup/restore state, and writer versions.

## 24. Testing Crash Recovery

Tests should cover:

1. Crash right after `BEGIN` before creating temp.
2. Crash after create before writing payload.
3. Crash mid-payload.
4. Crash after temp force before `PREPARED`.
5. Crash after `PREPARED` before commit decision.
6. Crash after `COMMIT_DECIDED` before atomic move.
7. Crash after move before manifest update.
8. Crash after manifest update before `PUBLISHED`.
9. Crash after `PUBLISHED` before cleanup.
10. Recovery crashing mid-quarantine or mid-delete and re-running idempotently.
11. Recovery deferring when writer holds the lock.
12. Two processes starting recovery simultaneously not running concurrently.
13. Journal `UNKNOWN`/corrupt not automatically deleting candidates.
14. Orphans with no transaction entry getting quarantined.
15. Temp symlinks or unexpected file types not being followed.
16. Already-published targets with leftover temp/sidecar getting reconciled.
17. `COMMIT_DECIDED` transactions rolling forward, not aborting.
18. `ABORTED` artifacts cleaned up without affecting other records.
19. Existing reader/backup dependencies deferring cleanup.
20. Disk-full or permission errors not losing commit evidence.

Test by terminating processes at controlled fault points, then running recovery repeatedly. Verify final data, journals, manifests, artifacts, and audit logs.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting all `.tmp` files on startup | Loses active writer or committed transaction temps | Recovery lock and commit authority |
| Using mtime as orphan proof | Deletes live or dependency files | Age is only a heuristic |
| Relying on PID/heartbeats | PID reuse or pauses cause wrong conclusions | OS locks or fenced leases |
| Cleaning up before acquiring lock | Races with writers/publishers | Recovery barrier before scan |
| Treating `PREPARED` as committed | Publishes undecided data | Distinguish `PREPARED` and `COMMIT_DECIDED` |
| Deleting `COMMIT_DECIDED` temps | Loses committed data | Roll forward |
| Treating `UNKNOWN` as `ABORTED` | Deletes data when journal is corrupt | Stop/quarantine and raise error |
| Deleting lock files after release | Two processes can lock distinct file objects | Keep lock files stable |
| Quarantining after altering original bytes | Loses forensic evidence | Preserve raw artifacts untouched |
| Non-idempotent cleanup | Crash recovery creates duplicates or loses metadata | Stable IDs and checked transitions |
| Treating delete as secure erase | Bytes may linger in snapshots/SSDs/backups | Encryption and retention policies |

## 26. Implementation Checklist

- [ ] Temps have transaction IDs and dedicated namespaces.
- [ ] `BEGIN` is durably written before creating artifacts.
- [ ] Journal has an explicit state machine and commit authority.
- [ ] All writers and recovery obey the same lock/barrier.
- [ ] Lock files are stable, never deleted/replaced after release.
- [ ] PID/mtime/heartbeats are never used as sole proof.
- [ ] Scans use `DirectoryStream` and `NOFOLLOW_LINKS`.
- [ ] Owner, file type, metadata, length, and digest are verified.
- [ ] `ABORTED`, `COMMIT_DECIDED`, `PUBLISHED`, and `UNKNOWN` are distinguished.
- [ ] Committed transactions roll forward.
- [ ] Unattributed or corrupt artifacts are quarantined.
- [ ] Deletion happens only when no writer/reader/backup dependencies remain.
- [ ] Cleanup is idempotent and preserves root exceptions.
- [ ] Quotas, metrics, audits, and runbooks exist.
- [ ] Crashes at every transition and repeated recovery runs are tested.

## 27. Self-Check

1. Why do `.tmp` extensions and mtime not prove a file is orphaned?
2. Why should `BEGIN` be written before creating a temp file?
3. How does `PREPARED` differ from `COMMIT_DECIDED`?
4. How does the recovery lock prevent races with writers?
5. Why are PIDs or heartbeats insufficient to prove a process is dead?
6. When the journal is `UNKNOWN`, how should the application handle temp files?
7. Why do `COMMIT_DECIDED` transactions require roll-forward?
8. Why shouldn't lock files be deleted after releasing `FileLock`?
9. How does idempotent cleanup handle a second crash?
10. Does `Files.delete()` guarantee physical byte erasure from SSDs and backups?

Cleaning up leftover temporary files after a crash must begin with coordination and establishing commit authority. Recovery acquires the lock, reconciles candidates against the journal/manifest, and selects defer, abort, roll-forward, quarantine, or cleanup. File age and names assist discovery only; they never replace transaction proof. Preserve artifacts when state is unclear, make cleanup idempotent, and re-enable writers only after the store is verified consistent.
