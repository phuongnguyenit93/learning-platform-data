# Testing Idempotent Recovery Without Duplicating Changes

Crash recovery frequently needs to re-read a journal, WAL, or event log. A record may be read multiple times because the process stopped after writing data but before writing a checkpoint, or because a message broker redelivered an unacknowledged event. If each re-read applies the change as a new operation, balances can be credited twice, counters incremented repeatedly, duplicate files created, or external side effects triggered multiple times.

The goal of idempotent recovery is simple: given the same valid checkpoint and the same set of committed records, running recovery once or multiple times must yield the same logical state. Achieving this requires stable operation identifiers, explicit commit boundaries, deduplication metadata persisted atomically alongside state, and a checkpoint publication flow that can safely re-run after crashes.

This lesson focuses on testing repeatable recovery without duplicating changes in Java file-based persistence systems. It covers operation IDs, committed logs, checkpoints and dedup indexes, force/publish ordering, external side-effect handling, crash-point testing, fault injection, and invariants that must hold across restarts.

## 1. Why can recovery apply a change multiple times?

Suppose a transaction adds 100 to a balance:

~~~text
balance before: 500
operation: add 100
balance after: 600
~~~

The process may stop at various points:

- After reading the operation but before applying it.
- After updating in-memory state but before writing the checkpoint.
- After writing checkpoint data but before writing the dedup marker.
- After durable commit but before sending an acknowledgement.
- After dispatching an external side effect but before recording that it was sent.

On restart, the system cannot rely on whether the previous process executed a particular line of code. It must rely on durable evidence: which operations committed, which sequence the checkpoint covers, and which operation IDs have already been applied.

If recovery cannot tell uncommitted state apart from committed state, it may drop changes or duplicate them.

## 2. Defining idempotent recovery

A recovery operation is idempotent when re-running it with the same input and commit state does not alter the outcome after the first run.

Given state transition function `F` and state `S`:

~~~text
F(F(S, operation), operation) = F(S, operation)
~~~

This does not mean every write runs strictly once. Recovery may read the same record multiple times; what matters is that the logical change is reflected only once.

Examples:

| Operation | Non-idempotent | Idempotent |
|---|---|---|
| Increment counter | `counter = counter + 1` on every replay | Record operation ID; skip already-applied IDs |
| Create file | Generate a random filename each run | Deterministic filename by operation ID and verify content |
| Write state | Overwrite state unconditionally without version check | Transition only from expected version to next version |
| Send email | Re-send on every recovery | Stable outbox ID and provider supporting idempotency |
| Build index | Append entries repeatedly | Rebuild a fresh snapshot from committed source |

## 3. Distinguishing retry, replay, and duplicate delivery

Several scenarios cause the same operation to appear repeatedly:

- **Retry:** caller resends because no result was received.
- **Replay:** recovery re-reads the journal after restart.
- **Duplicate delivery:** broker or transport delivers the same message multiple times.
- **Rebuild:** an index or snapshot is reconstructed from the log.
- **Failover:** a new process resumes from an old checkpoint when the prior process failed to persist completion state.

Never assume a single invocation because one logical request may traverse multiple independent retry layers. An operation ID must be assigned where a logical request is known to be the same request, and preserved across every retry.

## 4. Operation IDs must be stable

Every logical mutation needs a unique identifier within a defined scope:

~~~text
operationId = payment-req-7f29
streamId    = account-42
sequence    = 1082
payload     = debit 100
digest      = SHA-256(canonical operation bytes)
~~~

The operation ID must be generated before the first write and retained by the caller across retries. If each retry creates a new ID, deduplication cannot recognize it as the same request.

The uniqueness scope must be documented:

- Entire store.
- Single tenant.
- Single stream.
- Single aggregate or account.
- Single producer/consumer pair.

If an ID is unique only within a tenant, the dedup key must include the tenant ID. Never compare raw IDs across independent namespaces.

## 5. Same operation ID with different payload is a conflict

Deduplication must not silently ignore every record bearing the same ID. Compare the digest of the canonicalized payload:

| Operation ID | Digest | Outcome |
|---|---|---|
| `op-10` | `hash-A`, first occurrence | Apply if record is committed |
| `op-10` | `hash-A`, subsequent occurrence | Valid duplicate; skip mutation |
| `op-10` | `hash-B` | Conflict; same ID with different content |

If the same ID carries a different payload, the caller may have misused a key, data may be corrupted, or the protocol may have a bug. Recovery must halt or route the transaction to conflict handling rather than arbitrarily picking the first or last record.

Compute the digest from the read and verified canonical bytes or representation. Never trust a self-reported digest in the file without recomputing it from the payload.

## 6. Distinguish written records from committed records

A record present in a file is not automatically committed. A writer may stop mid-append or prior to writing the commit marker.

A log may use record types such as:

~~~text
OPERATION(operationId, sequence, payload, checksum)
COMMIT(transactionId, lastSequence, digest)
ABORT(transactionId)
~~~

Readers replay only operations belonging to transactions with a valid, durable commit record. Uncommitted tail records are handled per protocol as uncommitted transactions; never apply them solely because bytes exist.

For simple transactions, the operation record and commit marker may reside in one frame designed for completeness checking. For multi-record transactions, the commit record must identify the exact set of records and digest being committed.

## 7. Durable write ordering

A common WAL ordering:

1. Assign a stable operation ID and sequence.
2. Append the framed, checksummed operation record.
3. Force the operation record per durability policy.
4. Append the commit record.
5. Force the commit record.
6. Only then return a success acknowledgement.

If the process halts before step 5, recovery must not consider the transaction committed. If it halts after step 5 but before the acknowledgement, the caller may retry; the stable operation ID lets the store detect the duplicate.

Never return success to the caller before durable commit if the contract promises no data loss on crash. Conversely, returning success before commit and then crashing misleads the caller into assuming durability while recovery may drop the operation.

## 8. Dedup markers must share the commit boundary with state

Suppose a system stores two separate items:

- A state file holding balances.
- A dedup file holding applied operation IDs.

If state updates first and crashes before updating dedup, replay will credit twice. If dedup writes first and crashes before state, replay will skip the operation and drop the change.

Therefore, state and dedup metadata must commit as one logical unit. Options include:

- An immutable generation holding both state and the dedup index.
- A single manifest referencing the state file and dedup file of the same generation.
- Treating the WAL as the source of truth while state and dedup index are rebuildable caches.
- A transaction journal recording commits cleanly so recovery rebuilds both from the same log.

Never update two independent files and assume both updates happen atomically together.

## 9. Checkpoints must store watermarks and dedup state

A checkpoint does not contain only computed data. It must also state how far that data covers:

~~~json
{
  "checkpointVersion": 1,
  "generation": "gen-120",
  "lastCommittedSequence": 1082,
  "stateFile": "state.bin",
  "dedupIndexFile": "applied-operations.bin",
  "stateSha256": "...",
  "dedupIndexSha256": "..."
}
~~~

Checkpoints must guarantee:

- State reflects every committed operation through the watermark.
- The dedup index or operation identity metadata corresponds to that exact watermark.
- The manifest confirms both artifacts share the same generation.
- Checksums and format version are verified.
- `CURRENT` points to the checkpoint only after all artifacts are written and verified.

If a checkpoint contains state up to sequence 1082 while the dedup index stops at 1079, recovery could double-apply operations 1080–1082. If the dedup index leads state, recovery could skip unreflected changes.

## 10. Replay from checkpoints must be deterministic

A recovery workflow:

~~~text
Read CURRENT
    |
    v
Verify checkpoint manifest and files
    |
    v
Load state + dedup metadata at same generation
    |
    v
Read committed log after checkpoint watermark
    |
    v
Validate framing, checksum and commit records
    |
    v
Apply operations deterministically
    |
    v
Build candidate checkpoint in staging
    |
    v
Verify candidate state and dedup metadata
    |
    v
Publish one manifest/CURRENT commit point
~~~

Recovery must not overwrite active state piecemeal during replay. Build a separate candidate generation so crashing mid-replay does not destroy the old checkpoint.

If a crash happens before publishing the candidate, the next run starts from the old checkpoint and replays the same committed log. If a crash happens after publication, `CURRENT` points to the new candidate and its watermark shows which log range has already been covered.

## 11. Replay must be ordered and sequence-checked

For a sequential stream:

- Record sequences less than or equal to the checkpoint watermark are handled per duplicate/covered rules.
- The next record must carry the sequence expected by the protocol.
- A gap inside the committed range is an integrity error.
- Repeated sequences with identical operation ID and digest may be duplicates.
- Identical sequence with a different operation ID or digest is a conflict.

Never skip over a gap and apply later records. Doing so can produce a state corresponding to no valid commit history.

With multiple independent streams, maintain a separate watermark per stream or partition. Never share a single global sequence unless the protocol defines one.

## 12. Java: idempotent reducer for committed operations

The following example shows a pure in-memory reducer. It assumes the parser has already verified checksums, transaction commits, and operation digests before invoking it:

~~~java
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class RecoveryReducer {

    record CommittedOperation(
            String operationId,
            long sequence,
            long delta,
            String payloadDigest) {
        CommittedOperation {
            Objects.requireNonNull(operationId);
            Objects.requireNonNull(payloadDigest);
        }
    }

    record State(
            long balance,
            long lastSequence,
            Map<String, String> appliedDigests) {
        State {
            appliedDigests = Map.copyOf(appliedDigests);
        }
    }

    static State apply(State state, CommittedOperation operation)
            throws IOException {

        String priorDigest =
                state.appliedDigests().get(operation.operationId());

        if (priorDigest != null) {
            if (!priorDigest.equals(operation.payloadDigest())) {
                throw new IOException(
                        "Operation ID reused with different payload");
            }
            if (operation.sequence() == state.lastSequence()) {
                return state;
            }
            if (operation.sequence() < state.lastSequence()) {
                throw new IOException(
                        "Replay suffix has duplicate or out-of-order sequence");
            }

            final long duplicateExpectedSequence;
            try {
                duplicateExpectedSequence =
                        Math.addExact(state.lastSequence(), 1);
            } catch (ArithmeticException overflow) {
                throw new IOException("Sequence overflow", overflow);
            }
            if (operation.sequence() != duplicateExpectedSequence) {
                throw new IOException("Sequence gap or out-of-order");
            }

            // Duplicate committed at a new sequence: do not alter balance,
            // yet advance watermark to replay subsequent records.
            return new State(
                    state.balance(),
                    operation.sequence(),
                    state.appliedDigests());
        }

        if (operation.sequence() <= state.lastSequence()) {
            throw new IOException(
                    "Old operation missing dedup metadata");
        }

        final long expectedSequence;
        try {
            expectedSequence = Math.addExact(state.lastSequence(), 1);
        } catch (ArithmeticException overflow) {
            throw new IOException("Sequence overflow", overflow);
        }

        if (operation.sequence() != expectedSequence) {
            throw new IOException("Sequence gap or out-of-order");
        }

        final long nextBalance;
        try {
            nextBalance = Math.addExact(
                    state.balance(), operation.delta());
        } catch (ArithmeticException overflow) {
            throw new IOException("Balance overflow", overflow);
        }

        Map<String, String> nextDedup =
                new HashMap<>(state.appliedDigests());
        nextDedup.put(
                operation.operationId(), operation.payloadDigest());

        return new State(
                nextBalance,
                operation.sequence(),
                nextDedup);
    }
}
~~~

The reducer consumes the committed log portion after the checkpoint watermark and enforces strictly contiguous sequences. The scanner must skip log entries already covered by the checkpoint before calling the reducer. Re-applying the same operation ID, digest, and sequence is a no-op; the same sequence with a different operation or a backward sequence is an error. If the same operation ID/digest appears at a newly committed sequence, the reducer leaves the balance unchanged while advancing the watermark. If an ID repeats with a different digest, it signals a conflict. If an old sequence lacks dedup metadata, it refuses to guess that the operation was already applied.

This example requires Java 16 or later for `record` and `Map.copyOf`. It illustrates reducer logic rather than a full storage transaction. In a real system, the new state and `appliedDigests` must be persisted into the same candidate generation and published via a single shared commit point.

## 13. Bounds on the dedup index

Storing every operation ID forever can make the dedup index grow without bound. Cost can be bounded via:

- Per-stream sequence watermarks when producers guarantee ordering and no late old operations arrive.
- Retention-bounded dedup windows longer than the maximum retry window.
- Bloom filters for fast lookups backed by an authoritative source before skipping an operation.
- Partitioned dedup indexes by tenant or stream.
- Compaction carrying active operation IDs and watermarks into new checkpoints.

Never evict a dedup entry solely due to age while callers can still retry that operation. Once a dedup window expires, the contract must specify that stale retries are rejected or routed to reconciliation rather than silently re-applied.

## 14. Checkpoint compaction must not forget dedup history

Compaction typically discards old records already folded into a snapshot. If a snapshot retains only final balances while discarding operation IDs/watermarks, replaying an older log could re-apply changes.

A post-compaction checkpoint must preserve one of these pieces of evidence:

- `lastCommittedSequence` for sequential streams.
- A dedup index for operation IDs still within the retry window.
- Transaction IDs and digests for potentially replayable transactions.
- Per-partition epochs/watermarks.

If the protocol allows replay strictly after the watermark, log segments preceding the watermark may be reclaimed once the checkpoint commits and retention allows. Never delete logs before verifying both the checkpoint and dedup metadata.

## 15. Recovery can be re-run multiple times

Consider three consecutive restarts:

~~~text
Run 1:
  load checkpoint 100
  replay 101..120
  build candidate
  crash before CURRENT publish

Run 2:
  load checkpoint 100
  replay 101..120
  publish checkpoint 120
  crash after publish

Run 3:
  load checkpoint 120
  replay records after 120
  no duplicate application of 101..120
~~~

Run 2 is allowed to recompute the operations because Run 1's candidate was never published. Run 3 must recognize that checkpoint 120 already covers those operations. All three runs must produce the exact same final logical state.

Never rely on an in-memory flag such as `recoveryDone` to prove recovery completed. That flag disappears on process restart. Evidence must live in the checkpoint manifest, watermark, and commit records.

## 16. Decoupling data replay from external side effects

Local recovery should be a deterministic computation over committed data. Never send emails, call payment APIs, fire webhooks, or publish messages directly inside the replay loop.

If replay updates state and invokes an external system inline, a crash can happen after the side effect yet before recording the marker. The next recovery run will trigger the side effect again.

Use the transactional outbox pattern:

1. Write both the business state change and the outbox event in the same transaction/generation.
2. Commit both at a single commit point.
3. Have a publisher read unsent outbox events.
4. Dispatch events with a stable idempotency key.
5. Record delivery status after provider acknowledgement.
6. Retry events with uncertain outcomes.

An outbox guarantees events are not lost between state mutation and dispatch scheduling. It typically yields at-least-once delivery; to prevent duplicate side effects, the receiver or provider must also support idempotency.

## 17. Never promise end-to-end exactly-once without protocol support

Between two independent systems, a process can halt after the receiving system performs the side effect but before the sender receives an acknowledgement. The sender cannot know for certain whether the side effect occurred.

Options:

- Receiver supports idempotency keys and returns the prior result on retry.
- Distributed transactions if both sides support the protocol.
- Outbox/inbox with receiver-side deduplication.
- Reconciliation to detect and repair state drift.
- Compensation when a side effect cannot be undone.

Never label bounded retries as exactly-once. If the provider lacks idempotency and offers no way to query outcomes, a local file alone cannot strictly guarantee no duplicate dispatches.

## 18. Consumer-side inbox pattern

Consumers can persist received operation IDs in an inbox alongside local state mutations:

~~~text
receive event
    |
    v
check inbox by eventId
    |
    +-- found same digest --> acknowledge duplicate
    |
    +-- found different digest --> conflict
    |
    v
apply local state change
    |
    v
commit state + inbox marker together
    |
    v
acknowledge message
~~~

If the process halts after commit but before acknowledgement, the broker redelivers. The inbox marker enables the consumer to skip the duplicate. If the marker and state are stored separately without a transaction, duplication bugs resurface.

## 19. Acknowledgement ordering

Two common ordering pitfalls:

| Order | Crash window | Consequence |
|---|---|---|
| Acknowledge before durable commit | After ack, before commit | Message is lost and broker never redelivers |
| Durable commit before acknowledge | After commit, before ack | Message is redelivered; dedup required |

For consumers with an inbox/idempotency store, always perform durable commit first and acknowledge afterward. Duplicate delivery is a normal condition the protocol must handle.

## 20. Testing invariants rather than just checking logs

Recovery tests must inspect final state, not merely whether the process booted cleanly:

- Each valid operation ID affects state at most once.
- Re-running the same operation ID and digest leaves state unchanged.
- Re-running the same operation ID with a different digest raises a conflict.
- No sequence numbers are skipped within the committed range.
- State and dedup watermark belong to the same checkpoint generation.
- `CURRENT` always points to a verified generation.
- Uncommitted transactions do not affect state.
- Committed transactions are never dropped after restart.
- Unconfirmed side effects are retried with the exact same idempotency key.
- Repeated recovery produces identical state hashes.

Compute a state digest from canonical serialization to compare across runs. Serialization must be deterministic; exclude timestamps or unstable `Map` iteration orders from logical digests.

## 21. Crash-point matrix

Place fault injection at every boundary:

| Stop point | Remaining evidence | Expected recovery outcome |
|---|---|---|
| Before appending operation | No record | Not applied |
| Mid-operation-frame | Incomplete tail | Discard tail per framing protocol |
| After operation force, before commit | Uncommitted operation | Not applied |
| Mid-commit-frame | Invalid commit record | Transaction not applied |
| After commit force, before acknowledgement | Transaction committed | Replay or return prior result; never apply twice |
| After in-memory replay, before checkpoint | Old checkpoint intact | Replay again from old checkpoint |
| After writing candidate, before `CURRENT` | Unpublished candidate | Discard or resume candidate per transaction state; never use as current |
| After `CURRENT` publish, before cleanup | New checkpoint committed | Use new checkpoint; cleanup re-runs idempotently |
| After external side effect, before delivery marker | Dispatch outcome unknown | Retry with same idempotency key or reconcile |
| After durable commit, before broker ack | Inbox marker committed | Skip duplicate and re-ack |

Tests must establish the exact bytes/records forced at each point. Calling `Thread.stop` or throwing in-stack exceptions does not fully model process crashes or power loss.

## 22. Controlled fault injection

Define test hooks:

~~~java
enum CrashPoint {
    BEFORE_OPERATION_APPEND,
    AFTER_OPERATION_FORCE,
    AFTER_COMMIT_FORCE,
    AFTER_REPLAY,
    AFTER_CANDIDATE_FORCE,
    AFTER_CURRENT_PUBLISH,
    AFTER_EXTERNAL_SEND
}

@FunctionalInterface
interface FaultInjector {
    void hit(CrashPoint point) throws SimulatedCrash;
}

final class SimulatedCrash extends RuntimeException {
    SimulatedCrash(CrashPoint point) {
        super("Injected crash at " + point);
    }
}
~~~

In unit tests, the injector can throw at a boundary. To test file descriptors, OS caches, locks, and shutdown hooks, add tests running the writer/recovery in a child process and terminating it at the chosen boundary.

Never use fault injectors in production as a substitute for protocols; hooks must be confined to test harnesses or stripped from release builds.

## 23. Testing restarts with child processes

An integration test can:

1. Create a temporary store directory on the test filesystem.
2. Launch a writer process with a fixed transaction ID.
3. Instruct it to run up to a crash point.
4. Wait for the process to signal reaching the boundary.
5. Forcibly terminate the process.
6. Launch a fresh recovery process against the same store.
7. Execute recovery one or more times.
8. Inspect state, watermark, dedup index, and journal.
9. Compare against expected state.

Child processes verify data written to the filesystem and actual JVM termination. However, killing a process is not equivalent to power loss: the OS page cache may still flush data. Verifying power-loss durability requires fault injection at the filesystem/block-device layer or test hardware capable of controlled power cuts.

## 24. Property-based testing for repeated replay

Instead of testing only one fixed sequence, randomly generate:

- Unique and duplicate operation IDs.
- Identical or conflicting payloads under the same ID.
- Contiguous or gapped sequences.
- Transaction commits and aborts.
- Random checkpoint watermarks.
- Crash points across write/publish steps.
- Restart counts from 1 to N.

Primary property:

~~~text
recover(checkpoint, committedLog)
==
recover(checkpoint, committedLog) repeated N times
~~~

Compare state digests, applied operation sets, watermarks, and logical manifest generations. Physical generation IDs may differ if each build creates a new name; compare logical contents and commit lineage rather than raw filenames.

## 25. Testing reused operation IDs

Cases:

| First | Subsequent | Outcome |
|---|---|---|
| `op-A` / `digest-1` at same sequence | `op-A` / `digest-1` at same sequence | Duplicate, no-op |
| `op-A` / `digest-1` at sequence 10 | `op-A` / `digest-1` at sequence 11 | State unchanged; watermark advances to 11 |
| `op-A` / `digest-1` | `op-A` / `digest-2` | Conflict |
| `op-A` / `stream-X` | `op-A` / `stream-Y` | Per defined namespace uniqueness |
| `op-A` / committed | `op-A` / uncommitted retry | No new side effects created |
| `op-A` / aborted | `op-A` retry | Per policy: reuse transaction ID or new attempt ID while retaining logical idempotency key |

Never use timestamps as operation IDs. Two valid requests can share a timestamp, and retries happen at different timestamps.

## 26. Testing dedup retention and compaction

When dedup metadata has a retention window:

- Retries inside the window must be recognized.
- Retries outside the window must be rejected or routed to reconciliation per contract.
- Compaction must preserve necessary watermarks and dedup entries.
- Backup/restore must recover both state and dedup metadata.
- Rolling back to an older checkpoint must recalculate which operations can replay.

Especially critical test: restore an older backup and then receive a message that already committed after that backup. If the backup lacks dedup evidence and the broker can redeliver that message, the system could apply it twice. Replay logs from the backup watermark or maintain an independent idempotency ledger with matching durability.

## 27. Testing multi-operation transactions

A single transaction may contain multiple operations:

~~~text
BEGIN tx-7
  op-1
  op-2
  op-3
COMMIT tx-7
~~~

Recovery must apply the transaction per the chosen semantics:

- Atomic all-or-nothing: apply only if a commit record confirms the entire set of operations.
- Per-operation commit: each operation has its own commit boundary.
- Saga: each step has its own state and compensation.

Never replay `op-1` and `op-2` when the transaction has not committed and `op-3` was partially written. For atomic transactions, the commit record must confirm transaction ID, operation count, and content digest.

## 28. Testing concurrency when multiple recoveries run simultaneously

Two processes must never publish checkpoints from the same base generation without coordination:

~~~text
Recovery A loads checkpoint 100
Recovery B loads checkpoint 100
Recovery A builds candidate 120
Recovery B builds candidate 115
Recovery B publishes after A
~~~

Without locking or compare-and-swap on the base generation, Recovery B can overwrite a newer checkpoint with an older one.

Use a stable recovery lock or a commit protocol verifying `CURRENT` still matches the candidate's base generation. If the base changed, discard the stale candidate or rebase from the new generation.

Tests should launch two recovery processes concurrently and verify that only one candidate can be published from a given base version.

## 29. Testing side effects via outbox

For outbound events:

- Crash before outbox commit: event must not be sent.
- Crash after outbox commit, before send: recovery must send.
- Crash after send, before delivery marker: retry with the same event ID.
- Receiver receives the same event twice: apply only once if inbox/idempotency is supported.
- Same event ID with different payload: conflict.
- Outbox marker marked complete: do not re-send unless policy requires reconciliation.

If a provider lacks idempotency support, tests must reflect this limitation. Query provider status before retrying or route events to manual reconciliation; never claim duplicates are impossible.

## 30. Do not let wall-clock time make recovery non-deterministic

Recovery should not depend on current time to decide whether to apply an operation, unless time is committed data inside the record. Inject a controllable `Clock` in tests for timeout logic, yet base transaction replay decisions on journal state, sequences, and commit markers.

Avoid:

- Dropping operations because timestamps look too old.
- Using file modification times as commit ordering.
- Generating new operation IDs from current time on every recovery.
- Producing varying outputs due to unstable map serialization.

If an operation carries a business timestamp, store it in the payload and preserve it across replays.

## 31. Verify checksums and torn tails before deduplicating

Deduplication applies only after a record has been parsed and verified:

1. Read frame header.
2. Validate length and allocation limits.
3. Read full payload and checksum.
4. Verify checksum.
5. Verify record type/version.
6. Verify commit state.
7. Compute payload digest and operation identity.
8. Only then pass into the reducer/dedup layer.

Never skip a bad checksum simply because the operation ID already exists. A corrupted record could mask a different payload or corrupt log framing.

Incomplete tails may be discarded per protocol if uncommitted. Corruption in the middle of a committed log must halt recovery and trigger investigation; never truncate all trailing bytes after an error just to make the log look valid.

## 32. Comparing state after every recovery run

Construct a canonical state digest containing:

- Generation or logical checkpoint ID.
- Last committed sequence per stream.
- Business state.
- Dedup index or dedup watermark.
- Outbox/inbox state.
- Schema version.

After each recovery run, record the digest and compare against the expected result. Exclude irrelevant transient values such as run timestamps, PIDs, or random staging filenames from the logical digest.

If the business state digest matches yet the dedup index differs, recovery is still not idempotent: a future retry could cause duplicate mutations.

## 33. Common mistakes

- **Generating a new operation ID on retry:** deduplication fails to recognize the same request. Keep the ID stable from the first attempt.
- **Persisting state without watermark/dedup:** replay can re-apply operations already reflected in state.
- **Writing dedup before state:** a crash can lose mutations. Commit both in the same generation.
- **Writing state before dedup:** a crash can duplicate mutations. Use a WAL or atomic checkpoint.
- **Replaying every record in the file:** records may be uncommitted. Verify commit markers.
- **Acknowledging before durable commit:** crashes can drop operations. Commit first, then acknowledge.
- **Triggering side effects during replay:** restarts re-trigger them. Use outbox/inbox and idempotency keys.
- **Expiring dedup history too early:** late retries get re-applied. Define the retry window explicitly.
- **Testing restart only once:** bugs may emerge only on the second recovery run. Run repeatedly.
- **Testing only in-process exceptions:** fails to capture process termination behavior. Use child processes and filesystem fault tests.
- **Allowing concurrent recovery publications:** stale candidates can overwrite newer ones. Use locks or base-generation checks.
- **Comparing only final balances:** dedup/outbox state may be broken even if balances happen to match. Assert all invariants.

## 34. Idempotent recovery testing workflow

A test campaign can execute:

1. Build checkpoint fixtures with valid state, watermarks, and dedup metadata.
2. Build a committed log with operation IDs, sequences, payload digests, and commit records.
3. Add duplicates, conflicts, uncommitted tails, and out-of-order records.
4. Run normal recovery to establish expected state.
5. Inject crashes at every write, force, publish, and acknowledgement boundary.
6. Restart the process on the same store directory.
7. Run recovery one to multiple times.
8. Compare state digests, watermarks, dedup indexes, and outbox states.
9. Run two recovery processes concurrently to test fencing/locking.
10. Restore checkpoints from backup and replay logs past the watermark.
11. Verify stale operation IDs are deduplicated within the retry window.
12. Verify `CURRENT` points only to complete generations.
13. Verify uncommitted transactions do not affect state.
14. Verify side effects retry with identical idempotency keys.
15. Save crash points, data seeds, logs, and results to reproduce failures.

## Conclusion

Recovery can be safely repeated when the same checkpoint and committed log always yield the exact same logical state without duplicating changes. This requires stable operation IDs, payload digests to catch invalid key reuse, commit markers to distinguish written records from committed records, and checkpoints combining state with watermarks/dedup metadata inside a single commit boundary. Replay must be deterministic, checking sequences and checksums before applying mutations. External side effects require outbox/inbox patterns and receiver-side idempotency; end-to-end exactly-once cannot be promised if external systems lack protocol support. Tests must inject crashes at every boundary, restart processes repeatedly, compare state and dedup digests, and verify concurrent recovery and backup restores.
