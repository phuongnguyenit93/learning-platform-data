# Recovering Incomplete Transactions According to the Designed Protocol

A process can stop at any moment: while writing a temp file, after forcing contents, mid-way through creating a manifest, right before swapping the `CURRENT` pointer, or right after swapping the pointer but before recording the result in the journal. Upon restart, the application must determine which transactions committed, which did not commit, and which data must be redone or discarded.

Crash recovery is the process of returning the data store to a consistent state per the defined protocol. Recovery cannot rely solely on filenames, modification times, or whether a generation directory looks complete. It must rely on durable milestones such as journal records, manifests, generations, commit sequences, and the active pointer.

In Java durable file persistence, an appropriate design writes new contents to a staging area or immutable blobs, verifies contents, writes a candidate generation manifest, durably logs commit intent, and then publishes `CURRENT` using a tested replacement mechanism. Upon restart, recovery reconciles the journal against `CURRENT` and the manifest to decide redo, abort, or halt to resolve a conflict.

## 1. Goals of Crash Recovery

Recovery must answer four questions:

1. Which transactions were started?
2. Which transactions prepared sufficient data to commit?
3. Did the commit point occur?
4. Which files or metadata must be finalized, retained, quarantined, or reclaimed?

A multi-file transaction is considered committed only when its shared publication point is confirmed. If the system uses generations and manifests, that point is usually `CURRENT` pointing to the new generation's manifest. The mere existence of a blob or manifest does not prove a transaction committed.

Specific goals:

- Never publish a partially written set of files.
- Never drop a committed transaction just because the process stopped before logging the final outcome.
- Never apply a transaction that lacks a durable commit decision.
- Be able to run recovery multiple times without duplicating changes.
- Detect corrupted journals, manifests, or blobs instead of silently ignoring them.
- Open readiness for requests only after storage state has been verified.

## 2. Distinguishing Prepare, Commit, and Cleanup

A transaction should be divided into phases with clear boundaries:

~~~text
BEGIN
  |
  v
PREPARE
  - write new files/blobs
  - verify checksums and schema
  - create candidate manifest
  - force required data
  |
  v
PREPARED
  |
  v
COMMIT INTENT
  - write commit decision to journal
  - force journal
  |
  v
PUBLISH
  - replace CURRENT with candidate pointer
  |
  v
COMMITTED
  - reconcile actual pointer
  - write terminal record to journal
  |
  v
CLEANUP
  - clean up staging/orphans per retention
~~~

The three stages have distinct meanings:

| Stage | Meaning | Treated by Readers as Current Data? |
|---|---|---|
| Prepare | New contents are being written and verified | No |
| Commit | Shared pointer has switched to the new generation | Yes |
| Cleanup | Reclaims unreferenced data | Does not alter commit decision |

Never delete old data before the new commit is verified. Cleanup can run later, retry multiple times, and must never alter committed transaction state.

## 3. Choosing a Verifiable Commit Point

Under a generation/manifest protocol, `CURRENT` is the publication point:

~~~text
CURRENT -> generation 70

Transaction tx-71:
  blobs written and forced
  manifest generation 71 verified
  journal wrote COMMIT_INTENT

Atomic replace CURRENT:
  CURRENT -> generation 71

Transaction tx-71 is committed
~~~

Recovery does not need to guess by timestamp. It inspects `CURRENT`:

- If `CURRENT` points to the candidate's exact generation and transaction ID, the commit occurred.
- If `CURRENT` still points to the base generation, commit has not been published.
- If `CURRENT` points to another generation, inspect parent-generation lineage and commit sequence; never blindly overwrite a newer pointer.

If the system uses another protocol—such as redo/undo journaling on mutable files—clearly define the commit record or equivalent transaction marker. Never mix two definitions of commit in the same store.

## 4. Transaction State Machine

A minimal state machine:

~~~text
NEW
 |
 v
PREPARING
 |
 v
PREPARED
 |
 v
COMMITTING
 |
 v
COMMITTED

PREPARING / PREPARED
       |
       +----> ABORTED

COMMITTING
       |
       +----> CONFLICT (only when unable to confirm or proceed safely)
~~~

Meaning:

| State | Required Evidence | Recovery Action |
|---|---|---|
| NEW | Transaction ID and base generation | Discard empty transaction or resume if protocol permits |
| PREPARING | Partial staging/blobs | Do not publish; clean up or resume from verified checkpoint |
| PREPARED | Candidate manifest and all blobs valid | Not yet committed if commit intent is absent |
| COMMITTING | Commit intent has been forced | Reconcile `CURRENT`; redo publish or finalize recording |
| COMMITTED | `CURRENT` confirms candidate | Keep generation; clean up later |
| ABORTED | Durable abort decision | Clean up candidate per retention |
| CONFLICT | Base or invariant no longer valid | Do not auto-publish; requires rebase or dedicated handling |

States in the journal are evidence of progress, yet not every state alone decides the final outcome. In particular, a `COMMITTING` record may be durably written while `CURRENT` has not yet switched, or `CURRENT` may have switched without `COMMITTED` being written in time. Recovery must reconcile the journal with the actual commit point.

## 5. How Much Must the Journal Record?

An append-only journal lets recovery see which steps a transaction traversed. A record may include:

| Field | Purpose |
|---|---|
| formatVersion | Framing and journal schema version |
| recordSequence | Ordering of records within the journal |
| transactionId | Identifies the transaction |
| recordType | BEGIN, PREPARED, COMMIT_INTENT, COMMITTED, ABORTED |
| baseGeneration | Generation read by the transaction |
| targetGeneration | Candidate generation |
| commitSequence | Expected commit order |
| manifestPath | Path to candidate manifest |
| manifestDigest | Verifies the manifest |
| payloadLength | Payload length |
| checksum | Detects corrupted or partially written records |

Never serialize arbitrary Java objects assuming compatibility across application versions. The journal format needs explicit framing, encoding, versioning, and size limits.

## 6. Durable Journal Writing Rules

A commit intent record must be written and forced before the application begins publishing `CURRENT`:

1. Serialize the record according to format version.
2. Write the header including magic, version, record type, and payload length.
3. Write the transaction ID and payload.
4. Write the checksum.
5. Force the journal channel per durability policy.
6. Execute publication only after `force` succeeds.

This ordering establishes the invariant:

~~~text
COMMIT_INTENT durable
        happens-before
CURRENT publication
~~~

If `CURRENT` is replaced before `COMMIT_INTENT` is durable, a crash can leave a newly published generation with no journal proof of the commit decision. That makes it hard for recovery to distinguish a valid commit from an anomalous state.

If the journal is buffered in application memory, flush buffers to the `FileChannel` before calling `force`. Closing a stream does not substitute for calling `force` at the commit boundary.

## 7. Distinguishing Partially Written Records from Journal Corruption

An append-only journal can end with an incomplete record when a process or machine stops abruptly. Readers must distinguish:

- Final header missing bytes.
- Final payload shorter than `payloadLength`.
- Final checksum mismatch.
- Bad record in the middle of the journal followed by additional bytes or records.

Policy:

| Situation | Handling |
|---|---|
| EOF immediately after a valid record | Journal ends normally |
| EOF inside final header | Treat as torn tail; keep last valid offset |
| EOF inside final payload | Treat as torn tail; keep last valid offset |
| Checksum mismatch on final record | Quarantine or halt per format; truncate only if protocol identifies this as an incomplete tail with length evidence |
| Checksum mismatch mid-journal | Corruption; halt recovery and preserve artifacts |
| Duplicate or invalid sequence jump | Corruption or protocol conflict |

Never scan ahead for magic bytes and skip damaged regions to continue as if the journal were sound. A single corrupted byte can misalign framing and cause recovery to misread transactions.

If only an incomplete tail exists, the application may truncate to the ending offset of the last valid record after saving a copy or recording diagnostics per policy. Never truncate without proving record boundaries.

## 8. Starting Recovery Under an Exclusive Lock

Recovery must not run concurrently with other writers. Before reading and modifying the journal or `CURRENT`:

1. Create or open a stable recovery lock file.
2. Acquire a local mutex inside the JVM.
3. Acquire an exclusive inter-process `FileLock`.
4. Reject write requests and keep the service in not-ready state.
5. Run recovery in exact order.
6. Verify `CURRENT`, manifest, and required data.
7. Durably record recovery results.
8. Release the lock and only then open readiness.

The lock file must reside at a stable path separate from data files or `CURRENT` that may be replaced. Never delete or rename the lock file to handle stale locks. If a writer does not follow the same protocol, `FileLock` cannot protect the store from that writer on filesystems using advisory locking.

## 9. General Recovery Sequence

An implementable sequence:

~~~text
Process starts
    |
    v
Acquire recovery lock
    |
    v
Set readiness = NOT_READY
    |
    v
Validate storage root and CURRENT
    |
    v
Read journal to last valid record
    |
    v
Reconcile every non-terminal transaction
    |
    v
Verify active manifest and referenced files
    |
    v
Rebuild derived indexes/caches
    |
    v
Persist recovery completion marker
    |
    v
Release lock and set readiness = READY
~~~

The recovery marker can record the verified generation, last journal sequence, and completion timestamp. Markers are only advisory aids; each startup must still check essential invariants and must never trust a marker if `CURRENT` or the journal changed afterward.

## 10. Decision Algorithm for an Incomplete Transaction

Suppose a transaction stores:

- `baseGeneration` and `baseCommitSequence`;
- `targetGeneration` and `targetCommitSequence`;
- `transactionId`;
- `manifestDigest`;
- latest state in the journal.

Recovery reads `CURRENT` and applies:

| Actual `CURRENT` | Journal State | Decision |
|---|---|---|
| Points to candidate with matching transaction | COMMITTING | Commit occurred; append COMMITTED |
| Points to candidate with matching transaction | COMMITTED | Verify idempotently, do not reapply data |
| Still points to base generation | COMMITTING | Verify candidate; if intent and all artifacts valid, redo publish |
| Still points to base generation | PREPARED | No durable commit intent; abort candidate per default protocol |
| Still points to base generation | PREPARING | Do not publish; clean up staging or resume from verified checkpoint |
| Points to descendant generation whose chain includes candidate | COMMITTING | Transaction committed and was inherited by a newer generation; finalize metadata |
| Points to another generation without verifiable descendant lineage | Any | Conflict/unknown; do not overwrite `CURRENT` |

Do not compare generation numbers alone. Verify transaction ID, manifest digest, and parent/ancestor relationships. A generation with a higher sequence that does not descend from the candidate may originate from another writer or a replaced store.

## 11. When Does Recovery Perform Redo?

Redo means re-executing an action that already has a durable commit decision yet did not finish on storage.

In the manifest protocol:

- `COMMIT_INTENT` has been forced.
- Candidate manifest and all blobs have been verified.
- `CURRENT` still points to the base generation.
- The base generation is still the active generation.

Recovery can republish the candidate pointer. If the publish operation already occurred while the process missed the result, read `CURRENT` first; if the pointer already points to the candidate, do not publish again.

Redo must be idempotent. Running twice must not create another transaction, allocate a new sequence, or alter blob contents. Transaction ID and commit sequence stay unchanged during recovery.

## 12. When Does Recovery Perform Abort?

If a transaction reached only `PREPARING` or `PREPARED` without a durable `COMMIT_INTENT`, the default protocol treats the transaction as uncommitted. Recovery keeps the old `CURRENT` and marks the candidate abandoned/`ABORTED`. If the application has a business requirement to resume a `PREPARED` candidate, it must make a new commit decision and force `COMMIT_INTENT` before publishing; never infer that decision solely from the candidate's existence.

Staging cleanup should not delete immediately while determining state. First durably record the abort decision; then clean up per retention. If the process stops mid-cleanup, the next recovery run can resume.

Never abort a transaction merely because the `COMMITTED` record is missing. If `COMMIT_INTENT` was forced and `CURRENT` already points to the candidate, the transaction is committed even if the terminal journal record was not written.

## 13. COMMITTING State and Ambiguous Publish Outcomes

A common scenario:

1. Journal writes `COMMIT_INTENT` and `force` succeeds.
2. Writer invokes atomic move to replace `CURRENT`.
3. OS/provider executes the move.
4. I/O error or process crash occurs before the writer writes `COMMITTED`.

On restart, the journal still says `COMMITTING`. Recovery must read `CURRENT`:

- If `transactionId`, generation, and manifest digest match the candidate, write `COMMITTED`.
- If `CURRENT` is still base, verify the candidate and redo publish.
- If `CURRENT` is a descendant generation, verify the chain and mark the transaction inherited.
- If `CURRENT` is unreadable or lineage cannot be determined, halt and report `UNKNOWN`.

Never blindly retry by writing a new pointer with a different sequence. That can produce two logical commits for the same transaction.

## 14. Java: Data Model for Recovery Decisions

Example using `record` and `enum` to model information read from the journal and `CURRENT`:

~~~java
enum TxState {
    PREPARING,
    PREPARED,
    COMMITTING,
    COMMITTED,
    ABORTED
}

enum RecoveryAction {
    MARK_COMMITTED,
    REPUBLISH_CANDIDATE,
    ABORT_CANDIDATE,
    ALREADY_TERMINAL,
    CONFLICT,
    UNKNOWN
}

record TxRecord(
        String transactionId,
        TxState state,
        long baseSequence,
        String baseGeneration,
        long targetSequence,
        String targetGeneration,
        String manifestDigest) {
}

record CurrentPointer(
        long commitSequence,
        String generation,
        String transactionId,
        String manifestDigest) {
}
~~~

The example uses `record` (Java 16+) and switch expressions (Java 14+); for Java 11, replace `record` with an immutable class and switch expressions with switch statements. The decision function below illustrates the direct cases. Descendant-chain verification and checksum checks must be performed by the repository before calling this function:

~~~java
static RecoveryAction decide(
        TxRecord tx,
        CurrentPointer current,
        boolean currentDescendsFromCandidate) {

    boolean pointsToCandidate =
            tx.transactionId().equals(current.transactionId())
            && tx.targetGeneration().equals(current.generation())
            && tx.manifestDigest().equals(current.manifestDigest());

    if (pointsToCandidate) {
        if (tx.state() == TxState.ABORTED) {
            return RecoveryAction.CONFLICT;
        }
        return tx.state() == TxState.COMMITTED
                ? RecoveryAction.ALREADY_TERMINAL
                : RecoveryAction.MARK_COMMITTED;
    }

    if (currentDescendsFromCandidate) {
        return tx.state() == TxState.ABORTED
                ? RecoveryAction.CONFLICT
                : RecoveryAction.MARK_COMMITTED;
    }

    boolean stillAtBase =
            tx.baseSequence() == current.commitSequence()
            && tx.baseGeneration().equals(current.generation());

    if (!stillAtBase) {
        return RecoveryAction.CONFLICT;
    }

    return switch (tx.state()) {
        case COMMITTING -> RecoveryAction.REPUBLISH_CANDIDATE;
        case PREPARING, PREPARED -> RecoveryAction.ABORT_CANDIDATE;
        case COMMITTED -> RecoveryAction.UNKNOWN;
        case ABORTED -> RecoveryAction.ALREADY_TERMINAL;
    };
}
~~~

This is pure decision logic based on verified metadata, without directly reading files or publishing. `currentDescendsFromCandidate` may be `true` only after reading and verifying the parent manifest chain from `CURRENT` back to the candidate. If the pointer lacks `transactionId`, compare equivalent commit metadata fields defined by the format, never inferring from generation names alone.

## 15. Executing Idempotent Recovery

A recovery function must verify state before each operation:

~~~java
static void recoverOne(
        TxRecord tx,
        CurrentPointer current,
        RecoveryRepository repository) throws IOException {

    RecoveryAction action = decide(
            tx,
            current,
            repository.currentDescendsFrom(tx));

    switch (action) {
        case MARK_COMMITTED -> {
            repository.verifyPublishedCandidate(tx);
            repository.appendCommittedIfAbsent(tx);
        }
        case REPUBLISH_CANDIDATE -> {
            repository.verifyPreparedCandidate(tx);
            repository.publishIfCurrentStillAtBase(tx);
            repository.verifyPublishedCandidate(tx);
            repository.appendCommittedIfAbsent(tx);
        }
        case ABORT_CANDIDATE -> {
            repository.appendAbortedIfAbsent(tx);
            repository.scheduleCandidateCleanup(tx);
        }
        case ALREADY_TERMINAL -> {
            // No data changes needed.
        }
        case CONFLICT, UNKNOWN ->
                throw new IOException(
                        "Cannot automatically recover transaction "
                        + tx.transactionId() + ": " + action);
    }
}
~~~

`RecoveryRepository` is an illustrative interface for application-specific storage operations. `publishIfCurrentStillAtBase` must inspect `CURRENT` under the commit lock and must not overwrite if the base has changed. `appendCommittedIfAbsent` and `appendAbortedIfAbsent` must be idempotent on `transactionId` and record type.

If recovery stops after publish but before appending `COMMITTED`, the next run sees `CURRENT` pointing to the candidate and only appends the terminal record. If recovery stops after appending `ABORTED` but before cleanup, the next run simply resumes cleanup.

## 16. Verifying Manifest and Data Before Redo

Never publish a candidate solely because the journal contains `COMMIT_INTENT`. Recovery must verify:

- The manifest exists and matches the digest recorded in the journal.
- The manifest has matching `transactionId`, base generation, and target generation.
- Every referenced blob exists.
- Blob sizes and checksums match the manifest.
- Schema version is supported.
- Logical paths do not escape the root.
- Cross-file invariants still hold.
- Commit sequence matches base and sequence-allocation rules.

If any artifact is missing or corrupted, do not publish the candidate. Record the corruption, preserve the latest valid `CURRENT`, and transition the service to not-ready or degraded per policy.

## 17. Reading CURRENT and Handling Bad Pointers

`CURRENT` is the authoritative source for the active snapshot. Recovery must distinguish:

- Missing file.
- Empty file.
- Invalid framing.
- Bad checksum.
- Non-existent manifest path.
- Manifest exists with digest mismatch.
- Permission or transient I/O errors.

Never treat every `CURRENT` read error as "no data yet." If the store previously had commits and `CURRENT` vanished, this situation requires restoring from a pointer backup or verified backup.

If `CURRENT.prev` or dual pointer slots exist, verify each pointer, manifest, and referenced data. Select only a valid pointer per defined sequence and chain rules. If no pointer proves a committed state, halt and require manual recovery procedures.

## 18. Recovery of an Append-Only Journal

When reading the journal:

1. Start from offset 0.
2. Verify magic and format version.
3. Read record header and bounded payload length.
4. Verify enough bytes exist before allocating payload.
5. Verify checksum.
6. Verify record sequence increments per rules.
7. Update the transaction state map.
8. Remember the ending offset of the last valid record.

Payload length must be bounded so a corrupted journal cannot force excessive memory allocation. Never use a length from a file without checking for negative values, overflow, or configured bounds.

If an incomplete tail is found, save those bytes to a diagnostic file and truncate to `validEndOffset` per protocol. If an error lies in the middle of the journal, do not skip records; halt and preserve the journal for investigation.

## 19. Snapshotting the Journal to Shorten Recovery

A journal can grow very large. Applications can create a recovery checkpoint or snapshot of transaction metadata:

- Write a checkpoint containing the last applied journal sequence.
- Record states of non-terminal transactions.
- Force the checkpoint.
- Publish the checkpoint via temp file and atomic move.
- Only after the checkpoint is verified should old journal entries be archived or truncated per retention.

Checkpoints must have checksum, format version, and sequence. If a checkpoint is corrupted, read the journal from an older checkpoint or from the beginning if the full journal remains available.

Never truncate the journal before the new checkpoint is durable and verified. If a checkpoint is published, the old journal is deleted prematurely, and the checkpoint turns out corrupted, the system may lose all recovery evidence.

## 20. Recovering Mutable Data via Undo/Redo

Not every store uses immutable generations. If the protocol writes directly over data files, the journal must hold enough information to undo or redo:

| Kind | Required Data | Recovery Method |
|---|---|---|
| Undo logging | Old value or pre-update image | Revert uncommitted transactions |
| Redo logging | New value or replayable operation | Replay committed transactions |
| Undo/redo logging | Both old and new values | Undo uncommitted transactions, redo committed transactions |

WAL requires relevant log records to be durable before the corresponding data page/file is written per protocol. If data is written before its log record, a crash can leave recovery unable to tell what to undo or replay.

Across multiple files, undo/redo must share a common transaction ID and commit record. If each file has its own independent log without a shared commit decision, files can recover to mismatched states.

If you chose the generation/manifest protocol, do not layer an independent undo protocol onto immutable blobs. Simply clean up unreferenced candidates; never mutate contents of committed generations.

## 21. Transactions with External Side Effects

Committing a manifest governs only data inside the file store. It does not by itself guarantee an external email, webhook, or payment call executes exactly once.

If a transaction must emit events:

- Write an outbox event into the same generation/manifest as the business data.
- After commit, a worker reads the outbox and dispatches the event.
- Use `transactionId`/`eventId` as an idempotency key.
- Record delivery status and retry with backoff.
- Consumers must also handle duplicate events.

Never emit external events before data commits hoping to roll back external effects if the process stops. Recovery must be able to tell which events were committed to the outbox and which remain to be dispatched.

## 22. Recovering Multiple Transactions in Order

If the journal contains multiple transactions:

1. Read records in `recordSequence` order.
2. Group records by `transactionId`.
3. Verify dependency order across transactions.
4. Reconcile `CURRENT` with the current commit sequence.
5. Process transactions in logical commit order or dependency chain.
6. Do not redo an old transaction if `CURRENT` has already passed it without verifying ancestry.
7. Write terminal states idempotently.

Never process transactions in lexicographical order of `transactionId` or directory listing order. Those orders do not represent commit order.

If transaction 51 committed and transaction 52 did not, recovery must preserve generation 51. If transaction 52 is a valid descendant of 51 and has been published, transaction 51 is still considered committed even though `CURRENT` now points to 52.

## 23. Distinguishing Corruption, Conflicts, and Transient Errors

Not all recovery failures are alike:

| Kind | Example | Action |
|---|---|---|
| Transient I/O | Volume temporarily disconnected, permission service not ready | Retry with limit, stay not-ready |
| Torn tail | Final journal record lacks bytes | Truncate to valid offset per protocol |
| Corruption | Bad checksum mid-journal, broken manifest | Halt automatic recovery, preserve artifacts |
| Conflict | `CURRENT` advanced onto another branch | Do not overwrite; rebase or intervene |
| Missing artifact | Manifest references non-existent blob | Halt and restore from backup |
| Unknown commit outcome | Move failed and pointer unreadable | Do not blindly retry; reconciliation or operator |

Retry transient errors with bounded retries and backoff. Never retry infinitely during startup such that the service never reports a clear state.

## 24. Readiness and Serving Modes After Recovery

The service should stay `NOT_READY` throughout recovery. Once recovery completes:

- `READY` if `CURRENT`, manifest, required blobs, and indexes are verified.
- `DEGRADED` if only part of data can be served per defined policy and requests are restricted.
- `NOT_READY` if commit outcome is unknown, primary data is corrupted, or critical invariants remain unverified.

Liveness indicates only that the process is alive. Never substitute liveness for readiness. Never accept new writes while recovery is still repairing the journal or reconciling `CURRENT`.

If retaining an old snapshot for read serving while rebuilding indexes, ensure that snapshot remains valid and is protected from cleanup. When switching to a new generation, the data snapshot and index snapshot must share the same generation ID.

## 25. Testing Crash Recovery

Tests must simulate the process stopping at every boundary, not merely throwing exceptions within a single method. Launch a child process, send a stop signal or terminate it right after a designated checkpoint, and then launch another process to run recovery.

Points to test:

- After `BEGIN` but before writing blobs.
- Mid-way through writing blobs.
- After forcing blobs but before manifest.
- Mid-way through writing manifest.
- After manifest is forced but before `PREPARED`.
- After `PREPARED` but before `COMMIT_INTENT`.
- After forcing `COMMIT_INTENT` but before publishing `CURRENT`.
- Immediately after atomic move of `CURRENT`.
- After publish but before `COMMITTED` record.
- After `COMMITTED` but before cleanup.
- During truncating a torn journal tail.
- During writing a recovery checkpoint.
- When `CURRENT` is missing or has a bad checksum.
- When manifest references a missing or corrupted blob.
- Two processes attempting recovery simultaneously.
- Writer starting while recovery holds the lock.

In every test, verify:

- `CURRENT` points to a valid generation.
- Readers observe either the complete old transaction or the complete new transaction.
- No transaction lacking commit intent is auto-published.
- Already-published transactions are not marked aborted.
- Running recovery a second time produces no further change.
- Referenced blobs and generations are not cleaned up.

## 26. Crash-Point Matrix and Expected Outcomes

| Stopping Point | Remaining Evidence | Recovery Outcome |
|---|---|---|
| Before `BEGIN` | No transaction record | Nothing to recover |
| After `BEGIN` | Transaction has no candidate | Abort or discard empty record |
| Mid-`PREPARING` | Incomplete staging | Do not publish; clean up later |
| After `PREPARED` | Candidate valid, no commit intent | Abort candidate; no commit decision |
| After `COMMIT_INTENT` | Candidate valid, `CURRENT` still base | Redo publish |
| After atomic move | `CURRENT` points to candidate, journal still `COMMITTING` | Append `COMMITTED` |
| After `COMMITTED` | Pointer and terminal record match | Do not redo; clean up if eligible |
| During cleanup | Transaction terminal, orphans remain | Continue idempotent cleanup |

This matrix holds only when the protocol ensures `COMMIT_INTENT` is forced before publish and `CURRENT` is the sole commit point. If ordering or commit point differs, update the matrix accordingly.

## 27. Common Pitfalls

- **Relying on filename or timestamp to decide commit:** does not prove a transaction was published. Rely on journal and commit pointer.
- **Assuming missing `COMMITTED` means uncommitted:** `CURRENT` may have already switched. Reconcile first.
- **Publishing before forcing `COMMIT_INTENT`:** a crash can create newly published data lacking a durable commit decision.
- **Redoing every `PREPARED` transaction:** `PREPARED` does not mean committed. Require commit intent per protocol.
- **Aborting every `COMMITTING` transaction:** the transaction may already be published. Inspect `CURRENT` first.
- **Retrying move without reading the pointer:** can create duplicate commits or overwrite a newer generation.
- **Skipping corrupted mid-journal records:** can break transaction ordering. Halt when framing is broken.
- **Cleaning up before writing terminal state:** a crash can leave recovery unable to tell why artifacts were removed.
- **Using only a local mutex across multiple processes:** recovery and writers from another JVM could run concurrently.
- **Opening readiness before rebuilding indexes:** requests could read new data via stale indexes.
- **Deleting old generations immediately after recovery:** readers or rollbacks may still need them.

## 28. Recommended Operational Procedure

A recovery procedure can execute:

1. Start the process in `NOT_READY` state.
2. Acquire local recovery mutex and exclusive `FileLock` on a stable lock file.
3. Verify root, permissions, `CURRENT`, and backup pointers.
4. Read the journal to the last valid record; identify torn tails or corruption.
5. Truncate tail only when protocol proves valid offset and diagnostic artifacts have been saved.
6. Group transactions by ID and reconstruct the state machine from record sequences.
7. Verify manifest/blobs of each candidate needing recovery.
8. Reconcile `COMMIT_INTENT` with `CURRENT`, base generation, target generation, and ancestry.
9. Redo publish for transactions with valid intent while `CURRENT` remains at base.
10. Append `COMMITTED` if `CURRENT` already points to the candidate.
11. Abort transactions lacking commit intent per policy.
12. Halt and report conflict/unknown if pointer or journal lacks sufficient proof.
13. Verify active manifest and all referenced data.
14. Rebuild derived indexes/caches from the active generation.
15. Write recovery checkpoint or completion marker per protocol.
16. Release the lock and open readiness only when all required invariants hold.
17. Clean up orphans later per retention, pins, and transaction state.

## Conclusion

Recovering incomplete transactions must rest on a state machine and durable evidence. The journal records transaction ID, base/target generation, and commit intent; candidate data and manifest must be forced and verified prior to publication; `CURRENT` is the commit point recovery uses to distinguish redo from abort. When the pointer has switched yet the journal lacks `COMMITTED`, recovery completes the metadata rather than re-running the transaction. When the pointer remains at base and commit intent is valid, recovery redoes publication after verifying the candidate. Every step must be idempotent, run under an exclusive lock, and keep the service not-ready until data and indexes are consistent.
