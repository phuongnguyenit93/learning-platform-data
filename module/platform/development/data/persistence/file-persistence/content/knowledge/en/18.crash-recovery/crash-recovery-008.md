# Designing a Read-Only Mode When Consistency Cannot Be Guaranteed

When an application detects potentially inconsistent data after a crash, it must decide whether to continue serving. Continuing writes without knowing which state is committed can corrupt data further, overwrite with stale versions, or turn a recoverable error into permanent data loss. A safer option is transitioning the store into **read-only degraded mode**: blocking all mutations, preserving evidence for investigation, and permitting reads solely from a verified state.

Crucially, read-only mode does not magically make data consistent. If the application cannot prove a valid snapshot or log prefix, it must not serve partial data as though it were complete. When no trustworthy view exists, the correct state is unavailable: reject both business reads and writes until data is recovered.

Design must therefore distinguish three situations:

1. **Fully verified:** store is consistent; both reads and writes are allowed.
2. **Verified consistent view exists, yet safe writes cannot be guaranteed:** serve reads from that view, block writes.
3. **No consistent view can be verified:** do not serve business data; keep store isolated/unavailable for recovery.

## Why Is Read-Only Degraded Mode Needed?

Suppose an application uses an append-only log, indexes, and a manifest. After a power outage, startup detects:

- The log has a truncated final frame.
- The index snapshot passes its checksum, yet its checkpoint is ahead of the durable log tail.
- The active manifest references a generation missing a file.

If the application opens the writer and accepts updates anyway, it might append past an invalid tail, erasing the boundary between old and new bytes. If it rebuilds indexes from unverified data, it could publish corrupt state and continue writing over it. Once new data is appended or a bad index is published, recovering pre-incident state becomes much harder.

Read-only mode protects the store from further mutations while:

- Allowing administrators or monitoring systems to inspect verified state.
- Preserving logs, snapshots, manifests, and temp files for recovery.
- Allowing exports of trustworthy data or creating diagnostic copies per policy.
- Explicitly signaling that the service is degraded and writes are suspended.
- Preventing background jobs, compaction, or cleanup from accidentally altering evidence.

It is especially valuable when the application can read a previously committed generation while unable to guarantee the latest generation can be safely published.

## Read-Only Does Not Mean "Read Anything Present"

A read-only mode is safe only when served data has a clear trust boundary. Do not simply catch write errors and keep reading arbitrary files on disk.

For example:

| Post-Crash Condition | Can Serve Read-Only? | Condition |
|---|---|---|
| `CURRENT` points to verified old generation; new generation is only staging | Yes | Readers pin the old generation; staging is ignored |
| Valid snapshot at sequence S; log after S has incomplete tail | Possibly | Use snapshot S and only the verified log prefix after S; ignore partial frame |
| Log has mid-file checksum error, older snapshot valid | Possibly at older checkpoint | Older snapshot and all dependencies still exist and verify independently |
| Index corrupted, yet log complete and valid | Possibly after safe rebuild | Rebuild index in separate staging or copy; do not mutate original store in degraded mode |
| Active manifest corrupted, no manifest/commit record proves active generation | No | Never guess generation from filename or timestamp |
| Multiple files at mismatched versions without shared commit point | No | Cannot prove a consistent dataset |
| Uncertain whether another writer is still active | Not yet | Must fence or verify ownership before reading a stable snapshot |

If only partial data is valid, a dedicated diagnostic API can expose information about that portion. Never return business results missing records without explicitly flagging scope and checkpoint. For standard APIs, refusing requests is better than creating an illusion of completeness.

## Distinguishing Consistency Failures from Availability Failures

Read-only mode addresses unsafe writes. It does not guarantee every read query succeeds accurately.

- **Consistency uncertainty:** unable to determine which state committed or whether files agree.
- **Write safety uncertainty:** read state is verified, yet safe execution of new writes cannot be guaranteed.
- **Availability failure:** no snapshot/prefix is trustworthy enough to serve queries.
- **Durability uncertainty:** a publish may have occurred in the running process while survival across power loss remains unconfirmed.

For instance, `CURRENT` was atomically moved to a new generation, yet the subsequent directory metadata sync failed. Within the running process, the new pointer is logically published; however, after power loss, durability of the new directory entry cannot be guaranteed under contract. Do not return "uncommitted" and retry as a new transaction. Look up the transaction ID and stay read-only or outcome-unknown until state is verified.

## Storage Service State Model

Do not represent total state with a single boolean `readOnly`. Applications must distinguish startup, recovery, normal operation, degraded, and unavailable:

| State | Business Reads | Business Writes | Meaning |
|---|---|---|---|
| STARTING | Not yet | Not yet | Opening store and validating configuration |
| RECOVERING | Not yet, except dedicated diagnostic API | Not yet | Scanning logs, verifying snapshot/journal |
| READY_READ_WRITE | Yes | Yes | Consistency and write protocol verified |
| READY_READ_ONLY | Yes, from verified view | No | Safe committed view exists, cannot write safely |
| UNAVAILABLE | No | No | No trustworthy view to serve |
| STOPPING | Per shutdown policy | Reject new writes | Closing store |

Typical state transitions:

~~~text
STARTING
   |
   v
RECOVERING
   |
   +-- full consistency + writer safe --> READY_READ_WRITE
   |
   +-- verified view, writer unsafe ---> READY_READ_ONLY
   |
   +-- no verified view --------------> UNAVAILABLE

READY_READ_WRITE
   |
   +-- detected write-safety issue ---> READY_READ_ONLY
   |
   +-- consistency cannot be proven --> UNAVAILABLE

READY_READ_ONLY
   |
   +-- restart/explicit verified recovery --> RECOVERING
~~~

Within a single process lifetime, `READY_READ_ONLY` should fail closed: never automatically revert to read-write just because a transient I/O error clears. Re-enabling writes requires a full recovery or verified restart. If online recovery is supported, it must run a dedicated protocol verifying every invariant before enabling the writer.

## Conditions for Entering Read-Only Mode

Enter read-only mode when any of the following occur:

- Recovery cannot finish the write-ahead log or establish transaction commits, yet a verified older snapshot exists.
- An I/O error occurs during force, rename, or manifest publication leaving commit outcome uncertain.
- Inter-process lock required for single-writer exclusivity cannot be acquired.
- `FileStore` becomes read-only, runs out of space, or reports write errors.
- Indexes need rebuilding yet in-place rebuild is unsafe; reads can rely on verified logs or snapshots.
- A consistency check finds an invariant mismatch, yet an earlier generation remains proven valid.
- A new schema version cannot safely migrate yet, while compatible readers can still read older snapshots.

Not every failure allows read-only. If a checksum fails mid-log and no valid earlier snapshot exists, transition to `UNAVAILABLE`. If unsure whether another process can write to the same files, fence that process before treating any snapshot as stable.

### Transition to Read-Only Promptly

When detecting an error threatening consistency, follow this sequence:

1. Stop accepting new write requests.
2. Block background write paths such as compaction, in-place index rebuilds, cleanup, migrations, and scheduled jobs.
3. Wait for or safely cancel in-flight operations; classify the outcome of each in-flight transaction.
4. Close writer channels or put the writer into fenced state.
5. Coordinate with other processes to ensure no external writer remains.
6. Pin reason code and last verified checkpoint/generation.
7. Transition to `READY_READ_ONLY` if a trustworthy read view exists; otherwise transition to `UNAVAILABLE`.
8. Emit health/metrics/alerts so operators know the service is degraded.

Do not merely flip a variable `readOnly = true` while another writer can still append. Mode transitions must synchronize with the admission gate and writer lifecycle.

## Operations That Must Be Blocked

Read-only must be enforced at the storage service level, not just by hiding UI buttons or disabling a single write endpoint. All mutation paths must pass through the same gate:

- Creating, updating, and deleting entities.
- Appending logs, writing journals, and commit markers.
- Updating indexes or checkpoint metadata.
- Compaction, segment rotation, and snapshot publication.
- Schema or format migrations.
- Cleanup of temp files, old generations, or tombstones.
- Background retries and repair jobs.
- Replica synchronization writes or batch imports.
- Administrative tasks that modify store contents.

Read operations such as queries, exports of verified snapshots, and health checks can continue per policy. A diagnostic API may inspect raw files, provided it labels them raw data rather than verified business results.

Some OS activities like access-time updates may occur during reads; those are not business writes initiated by the storage engine. Where legal or forensic requirements demand preserving byte-for-byte metadata, configure mount/`FileStore` options appropriately and work on forensic copies.

## Blocking Writers Within the Same JVM

To transition safely from read-write to read-only, wait for all active mutations to finish or resolve outcomes. A `ReentrantReadWriteLock` can serve as an admission gate:

- Each mutation holds the gate's read lock throughout its commit lifecycle.
- Transitioning to read-only acquires the write lock, waiting for earlier mutations to exit.
- Once the write lock is held, update mode and reason.
- Subsequent mutations proceed only after the gate releases; they then observe read-only mode and are rejected.

An in-JVM gate does not replace a single-writer queue or `FileLock`. It coordinates mutation paths only within one JVM.

~~~java
import java.io.IOException;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

enum StoreMode {
    STARTING,
    RECOVERING,
    READY_READ_WRITE,
    READY_READ_ONLY,
    UNAVAILABLE,
    STOPPING
}

final class ReadOnlyStoreException extends IOException {
    ReadOnlyStoreException(String message) {
        super(message);
    }
}

record VerifiedReadView(String generationId, long checkpointSequence) {}

final class StoreAdmission {
    private final ReentrantReadWriteLock gate =
        new ReentrantReadWriteLock(true);
    private final Lock mutationPermit = gate.readLock();
    private final Lock observationPermit = gate.readLock();
    private final Lock transitionPermit = gate.writeLock();

    private volatile StoreMode mode = StoreMode.STARTING;
    private volatile String reason = "startup";
    private volatile VerifiedReadView readView;

    void beginRecovery() {
        transitionPermit.lock();
        try {
            if (mode != StoreMode.STARTING
                    && mode != StoreMode.READY_READ_ONLY) {
                throw new IllegalStateException(
                    "Cannot begin recovery from mode=" + mode);
            }
            mode = StoreMode.RECOVERING;
            reason = "recovery_in_progress";
            readView = null;
        } finally {
            transitionPermit.unlock();
        }
    }

    void completeVerifiedRecovery() {
        transitionPermit.lock();
        try {
            if (mode != StoreMode.RECOVERING) {
                throw new IllegalStateException(
                    "Store is not in RECOVERING state");
            }
            mode = StoreMode.READY_READ_WRITE;
            reason = "verified";
            readView = null;
        } finally {
            transitionPermit.unlock();
        }
    }

    <T> T mutate(IoSupplier<T> operation) throws IOException {
        mutationPermit.lock();
        try {
            if (mode != StoreMode.READY_READ_WRITE) {
                throw new ReadOnlyStoreException(
                    "Store does not accept writes: mode=" + mode
                    + ", reason=" + reason);
            }
            // Must wait until transaction completes/outcome is known
            // before releasing the permit.
            return operation.get();
        } finally {
            mutationPermit.unlock();
        }
    }

    void enterReadOnly(
            String failureReason,
            VerifiedReadView verifiedView) {
        if (verifiedView == null
                || verifiedView.generationId() == null
                || verifiedView.generationId().isBlank()
                || verifiedView.checkpointSequence() < 0) {
            throw new IllegalArgumentException(
                "A verified read view is required");
        }
        transitionPermit.lock();
        try {
            if (mode != StoreMode.READY_READ_WRITE
                    && mode != StoreMode.RECOVERING) {
                throw new IllegalStateException(
                    "Cannot transition to read-only from mode=" + mode);
            }
            readView = verifiedView;
            mode = StoreMode.READY_READ_ONLY;
            reason = failureReason;
        } finally {
            transitionPermit.unlock();
        }
    }

    void enterUnavailable(String failureReason) {
        transitionPermit.lock();
        try {
            readView = null;
            mode = StoreMode.UNAVAILABLE;
            reason = failureReason;
        } finally {
            transitionPermit.unlock();
        }
    }

    StoreMode mode() {
        return mode;
    }

    String reason() {
        return reason;
    }

    VerifiedReadView readView() {
        observationPermit.lock();
        try {
            if (mode != StoreMode.READY_READ_ONLY || readView == null) {
                throw new IllegalStateException(
                    "No verified read-only view available");
            }
            return readView;
        } finally {
            observationPermit.unlock();
        }
    }

    @FunctionalInterface
    interface IoSupplier<T> {
        T get() throws IOException;
    }
}
~~~

This example is a process-level gate. In real implementations, `operation.get()` must await the commit future/receipt rather than simply enqueueing a request and returning. Releasing the permit immediately after enqueueing allows mode transitions while requests remain queued, letting the writer mutate bytes after the store already reported read-only.

`enterReadOnly` requires a verified `VerifiedReadView` and stores the generation/checkpoint readers are permitted to use. Without such a view, the supervisor must invoke `enterUnavailable`; never fabricate a dummy empty read view just to keep serving.

Never call `enterReadOnly()` synchronously inside an operation holding `mutationPermit`, as upgrading a read lock to a write lock causes self-deadlock. Signal the supervisor instead; once the mutation exits the gate, the supervisor executes the transition. `completeVerifiedRecovery()` may be called only after recovery fully verifies manifests, logs, indexes, invariants, and writer ownership; never call it merely because an I/O error subsided.

If the writer runs on a separate thread, transition must close admission, wait for accepted commands to complete or classify outcomes, and then stop the writer. Pending uncommitted requests must be rejected or return retryable/outcome-unknown status keyed by transaction ID.

When opening files to serve read-only, open channels read-only and retain no open write channels in the background:

~~~java
try (FileChannel channel = FileChannel.open(
        verifiedGenerationFile,
        StandardOpenOption.READ)) {
    // Read from verified generation.
}
~~~

Opening a channel with `READ` does not block other processes from modifying the file. The served generation must be immutable per protocol, and any other writers must be fenced or coordinated via locks/coordinators. If indexes need rebuilding or logs need truncating, write results into staging/separate copies; never turn repair into a covert write against a store claiming to be read-only.

## Coordinating Writers in Other Processes

JVM locks do not block separate processes from writing to the same file. If multiple processes can open the store, read-only mode takes effect only when all writers are fenced.

Coordination options:

- Use a stable lock file with `FileLock`; every writer must hold an exclusive lock across its write lifecycle or defined commit scope.
- Use a single storage coordinator/service owning write rights; other processes send requests over IPC/RPC.
- Use leases with monotonically increasing fencing tokens/epochs so stale writers cannot commit after ownership transfers.
- If recovery cannot acquire ownership, never assume the other process died; transition to unavailable or wait per deadline.

`FileLock` is advisory and coordinates only compliant processes. A writer ignoring locks can still modify files. When entering read-only due to suspected consistency issues, verify lock ownership and fencing before opening a generation for serving.

An expired lease does not automatically halt a lagging old process. Fencing tokens must be checked at the commit point; writers bearing stale tokens must be rejected. For simple file stores, a single writer daemon is far easier to control than multi-process direct writers.

## Selecting Which Data May Be Read

Upon entering read-only, the application must pin a concrete read view:

### View from a Committed Generation

If `CURRENT` points to a published generation and every file in that generation verifies cleanly, pin that generation and read exclusively from it. Staging generations or generations unreferenced by the manifest must be ignored.

### View from a Snapshot Checkpoint

If the log tail is truncated yet a snapshot at S remains valid, serve snapshot S. If a valid log prefix exists after S, you may replay that prefix into a temporary view; serve only when every frame in the prefix is verified with no sequence/transaction gaps.

### View from a Backup

Backups may be used only with manifests/checkpoints and integrity verification. Explicitly report backup timestamp and sequence so APIs/ops know how stale the data may be. Never mix an index backup with live logs unless proven to belong to the same generation.

### No Trustworthy View

Transition to `UNAVAILABLE`. Never return an empty list, zero balance, or `NOT_FOUND` just because the reader cannot open data. Synthetic defaults can trick clients into wrong business actions.

## API Contract in Read-Only Mode

Clients need to know the service is read-only and may retry later. Never return success for a rejected write command.

HTTP example:

| Request | Behavior |
|---|---|
| GET against verified view | Return data with degraded/checkpoint metadata if needed |
| POST/PUT/PATCH/DELETE | Reject prior to side effects; commonly `503 Service Unavailable` or domain-specific code |
| Write accepted prior to mode transition | Return receipt if committed; if outcome unknown, instruct querying transaction ID |
| Health/liveness | Running process may still report healthy liveness |
| Health/readiness | Report not-ready or degraded per deployment policy |
| Data export | Export only verified generation/checkpoint with source metadata attached |

`503` typically fits when a service temporarily cannot accept writes; `Retry-After` can guide client backoff. `423 Locked` is sometimes used for locked resources, though read-only due to recovery is not necessarily an HTTP lock. Choose stable status codes aligned with your existing API contract and return machine-readable error codes such as `STORE_READ_ONLY`.

Read responses can include metadata:

~~~json
{
  "data": {"...": "..."},
  "storeMode": "READ_ONLY",
  "consistency": "VERIFIED_SNAPSHOT",
  "checkpointSequence": 120450,
  "generation": "gen-0042",
  "degradedReason": "LOG_TAIL_INCOMPLETE"
}
~~~

Never return `consistency: VERIFIED_SNAPSHOT` if state is merely unverified salvaged data. If data may be stale, surface checkpoint/age so clients do not mistake it for current state.

## Recording Reason Codes and Observability

Avoid logging only a generic "storage read-only" message. Record stable reason codes and diagnostic metadata:

| Reason Code | Meaning | Remediation Direction |
|---|---|---|
| RECOVERY_INCOMPLETE | Recovery has not finished establishing state | Resume recovery on copy or halt service |
| LOG_TAIL_INCOMPLETE | Final frame truncated | Verify valid prefix and truncate on maintenance copy |
| CHECKSUM_MISMATCH | Frame/snapshot checksum mismatch | Quarantine, compare with backup |
| MANIFEST_MISMATCH | Manifest disagrees with generation | Verify commit point/backup |
| INDEX_REBUILD_REQUIRED | Index untrustworthy | Rebuild in staging or copy |
| LOCK_UNAVAILABLE | Cannot prove writer ownership | Fence writer or go unavailable |
| FORCE_FAILED | Cannot confirm durability | Outcome unknown; check transaction ID |
| FILESYSTEM_READ_ONLY | `FileStore` rejects writes | Serve verified view read-only |
| DISK_FULL | Insufficient capacity for safe writes | Block writes, free space per runbook |
| SCHEMA_UNSUPPORTED | No compatible writer/reader | Stay read-only if older reader remains valid |

Metrics should include:

- Transitions to read-only/unavailable.
- Timestamp and most recent reason code.
- Generation/checkpoint currently served.
- Rejected write requests.
- In-flight transactions at transition time.
- Readers pinning older generations.
- Duration spent in degraded mode.
- Failed recovery/rebuild attempts.
- Free disk space and force/rename errors.

Never log sensitive payloads or full record contents in diagnostic logs. Retain offsets, sequences, transaction IDs, and checksums needed for investigation.

## Protecting Evidence and Repair Workflow

Once in read-only due to suspected corruption, do not automatically repair original files while serving readers. A safe repair procedure typically follows:

1. Stop writers and verify no process retains write privileges.
2. Record reason code, generation, sequence, offset, and lock status.
3. Take a forensic copy or backup of the entire store, including logs, indexes, manifests, journals, and temp files.
4. Compute copy checksums and record collection timestamp metadata.
5. Run scans/recovery on the copy or a separate staging directory.
6. Compare against backups/replicas and identify the last committed prefix/generation.
7. Produce a new recovered generation and verify cross-file invariants.
8. Force data and publish manifest per protocol.
9. Run consistency checks and test restarts on the recovered copy.
10. Reopen read-write only after the recovery report confirms completeness.

When truncating tails, rebuilding indexes, or migrating formats, execute on a copy/staging first. Never delete corrupted bytes or orphan files before preserving evidence unless runbook policy has explicit, approved justification.

## Do Not Automatically Revert to Read-Write

A transient write error vanishing does not prove the store is consistent. For instance, a failed `force()` can leave an indeterminate outcome; immediately retrying a new write can create duplicate events. A manifest with a bad checksum does not become valid merely because a subsequent read stopped failing.

Returning to read-write should require:

- Verifying store ID and generation.
- Verifying manifests, snapshots, log frames, and checksums.
- Determining the last committed sequence/offset.
- Replaying all required log portions.
- Checking that indexes match data and business invariants hold.
- Confirming no stale writer or expired lease/fencing token remains.
- Verifying `FileStore` can write, force, and publish per durability contract.
- Writing a recovery report and opening a new writer at the established checkpoint.

This can be implemented via controlled restart: the process starts in `RECOVERING`, completes all checks, and only then enters `READY_READ_WRITE`. If checks fail, it remains read-only or unavailable. Never let a simple health check flip modes automatically.

## Testing Read-Only Mode

Test cases must prove that when consistency cannot be guaranteed, no write path leaks through:

1. Recovery finds a valid snapshot with a truncated log tail; serve only verified snapshot/prefix and reject writes.
2. Active manifest is missing a file; if an earlier verified generation exists, serve it read-only; otherwise enter unavailable.
3. Mid-log checksum failure with no matching snapshot; serve no partial business data.
4. Write request in flight when transition begins; transition awaits completion or outcome classification before reporting read-only.
5. New write request arrives post-transition; rejected prior to enqueueing or mutating bytes.
6. Background compaction, cleanup, index rebuilds, and migrations are all blocked.
7. Second process attempts to write; locks/fencing block the stale writer.
8. Force fails after append; transaction marked outcome unknown and retries check the same ID.
9. GET APIs return accurate checkpoint/generation; write APIs return stable error codes.
10. Readiness reports degraded/unavailable per policy; liveness continues reflecting process health.
11. Restarting from read-only mode re-runs recovery and enables read-write only after all invariants pass.
12. Exports in read-only read only verified generations without modifying the source store.

Use fault injection to fail at every write/force/rename point and inspect on-disk bytes after launching a fresh process. Tests that merely mock `readOnly = true` do not prove writer queues, background tasks, and external processes are truly fenced.

## Mode Decision Workflow

1. **Halt write intake:** close admission gate immediately upon detecting errors affecting consistency or durability.
2. **Await in-flight transactions:** classify as committed, uncommitted, or outcome unknown.
3. **Fence all writers:** including in-JVM threads, external processes, and background tasks.
4. **Verify read view:** locate latest committed generation/snapshot/prefix and inspect all dependencies.
5. **Select mode:** `READY_READ_ONLY` if a valid view exists; `UNAVAILABLE` if no trustworthy view exists.
6. **Advertise clearly:** expose reason code, checkpoint, generation, and boundaries of served data.
7. **Protect evidence:** retain logs, journals, manifests, temp files, and backups.
8. **Repair on staging:** rebuild/truncate/restore without altering the served view.
9. **Re-verify:** consistency, durability, lock ownership, and schema.
10. **Open writes in a controlled way:** transition to read-write only after verified recovery.

## Conclusion

Read-only degraded mode is a protective barrier when an application cannot guarantee new writes will preserve consistency. It should serve data solely from a verified generation, snapshot, or prefix; lacking a trustworthy read view, it must become unavailable rather than returning incomplete data as though complete. Mode transitions require blocking admission, resolving in-flight transactions, halting background writers, and fencing other processes. Attach reason codes/checkpoints to health checks and responses, preserve evidence for staging-based repair, and re-enable read-write only after verifying manifests, logs, indexes, invariants, and durability. In doing so, failures stay contained in a controlled degraded state instead of snowballing into data corruption from continued writes.
