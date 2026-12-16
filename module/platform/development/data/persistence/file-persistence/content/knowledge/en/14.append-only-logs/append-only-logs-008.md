# Replaying a Journal to Rebuild In-Memory State

In a Java application that persists data to files, in-memory state is typically only the current representation of data committed to disk. When a process restarts, all in-memory objects, maps, caches, and indexes are lost. The application must read snapshots/checkpoints along with the data journal, verify committed records, and apply them in exact order to rebuild state.

This process is called journal replay. Replay is not reading diagnostic log lines and guessing state. It is a rule-driven recovery step: select a valid starting point, parse records per schema, verify sequences and checksums, apply each change using deterministic logic, and publish state only after the entire recovery range has been validated.

## 1. Where Is In-Memory State Rebuilt From?

A file-persistence system usually has two primary data components:

- **Snapshot:** a capture of state at a specific sequence/checkpoint. Snapshots reduce the number of records that must be replayed.
- **Journal:** a sequence of records describing committed changes after the checkpoint or since system initialization.

If no snapshot exists, the application can start from initial state and replay the entire journal. When the journal grows long, this increases startup time. A snapshot allows starting from a known state at sequence `C` and replaying only records after `C`.

```text
Initial state
       |
       | records 1..100
       v
Snapshot at sequence 100
       |
       | replay records 101..125
       v
In-memory state at sequence 125
```

State after replay must be equivalent to the state the application had committed before stopping. Derived structures such as indexes, lookup caches, or aggregations can be rebuilt from primary state or from the journal according to their own rules.

### 1.1. Snapshots Do Not Replace the Journal

A snapshot is a state checkpoint, whereas the journal holds the history of changes after that checkpoint. If a snapshot at sequence 100 was validly published, recovery does not need to reapply records 1 through 100. However, it must verify that the snapshot truly represents sequence 100 and that the journal continues from the matching sequence.

### 1.2. A Journal Is Not a Diagnostic Log

Replay uses only a journal with a formal schema and commit protocol. Diagnostic logs can be filtered, rotated, written asynchronously, or lost on crash; they do not qualify as a source for state recovery. Diagnostic events can help monitor replay progress, but must never participate in computing business state.

## 2. Startup Recovery Procedure

A typical startup procedure consists of these steps:

1. Read storage root configuration and verify the data directory.
2. Acquire a recovery/exclusive lock to prevent other writers from modifying the journal and snapshot during recovery.
3. Read the manifest or metadata to identify which snapshot generation and journal segments to use.
4. Verify the snapshot: magic, format version, length, checksum, generation, and last applied sequence.
5. Load the snapshot into temporary in-memory state; if no valid snapshot exists, use initial state or a backup selected per recovery policy.
6. Read the journal from the next sequence, verifying framing, checksums, transaction boundaries, and sequence order.
7. Apply each committed record using a deterministic reducer.
8. Check business invariants and rebuild derived indexes/caches.
9. Publish the rebuilt state to the service and transition readiness to `READY`.
10. Release the recovery lock per deployment protocol.

If a mandatory step fails, do not put the service into write-ready state. Depending on policy, the application may abort startup, enter read-only mode if a valid snapshot exists, or require restore/repair. Never expose an in-memory state that was only partially replayed without explicitly marking its bounds.

## 3. Replay Must Process Committed Records in Exact Order

A journal record typically contains:

| Field | Role During Replay |
|---|---|
| `formatVersion` | Selects the corresponding parser or migration/upcaster. |
| `sequence` | Establishes the change's position in history. |
| `transactionId` | Identifies the transaction, supporting retries and duplicate detection. |
| `eventType` | Selects the rule for applying the change. |
| `payloadLength` | Defines payload boundaries and allocation bounds. |
| `payload` | Data needed to update state. |
| `checksum` | Detects altered or truncated records. |
| Commit marker/boundary | Identifies that the record or record group was committed. |

Conceptual format example:

```text
magic | version | length | sequence | transactionId
      | eventType | payload | checksum | commit-marker
```

Actual formats may vary. What matters is that recovery knows for certain which records are complete and committed. If a transaction spans multiple records, there must be a transaction boundary or commit record to replay the whole transaction as a single unit. Never apply half of a transaction and stop mid-way.

### 3.1. Sequences and Application Order

If the journal specifies contiguous sequences, the next record must have sequence equal to `lastAppliedSequence + 1`. Duplicate, skipped, or decreasing sequences must be handled per format/recovery policy; never sort records by timestamp to "fix" order.

Sequences must be assigned under the same synchronization protocol as append/commit. Assigning sequences on one thread and appending out of order on another can cause the journal order to diverge from sequence numbers.

Some systems allow sequence gaps due to aborted records or a global sequence across multiple partitions. In those cases, validation rules must reflect the actual schema; do not enforce contiguity if the format does not promise it.

### 3.2. Replay Only Committed Records

If a record is considered committed only after the frame is complete, its checksum matches, and the commit marker has been forced, recovery must adhere to that exact definition. If there is `BEGIN`, multiple events, and `COMMIT`, apply the event group only after the transaction's commit record is valid.

Do not infer commit merely because bytes exist in the file. A write may have reached the filesystem cache before the process died prior to completing the commit protocol; recovery must rely on the designed framing and commit boundaries.

## 4. Reducers Must Be Deterministic and Repeatable

A reducer is the logic that transitions state from its current version to the next version when applying an event/record.

```text
State(n) + Event(n+1) -> State(n+1)
```

Given the same input state and the same sequence of valid events, the reducer must produce the exact same resulting state. This determinism ensures replay yields consistent results across different machines, subsequent restarts, or tests.

Reducers must not:

- Read the current clock to determine state when the timestamp was not recorded in the event.
- Generate new random IDs during replay.
- Make HTTP calls, send emails, or emit side effects to external systems.
- Read mutable configuration files to reinterpret old events.
- Depend on unstable iteration order of collections.

If business logic needs a timestamp or ID, store that value in the event at commit time. Replay uses the exact stored value rather than regenerating it.

### 4.1. Events Store Needed Outcomes, Not Vague Intents

For instance, a `BalanceSet(120)` record is easier to replay deterministically than `DepositRequested(20)` if fee calculation, exchange rates, or rounding rules can change across versions. If storing command-like events, the reducer must keep historical logic compatible or the event must contain enough data to reproduce the past outcome.

In systems with evolving business rules, events can store computed outcomes such as net credited amount, fee, currency, and rule version. This prevents replaying an old command under new logic from producing a different state.

### 4.2. Do Not Emit Side Effects During Replay

Replay can run again across restarts. If the reducer sends emails or calls a payment service, every recovery can repeat those side effects.

Update only internal state inside the reducer. If post-commit notifications are needed, use an outbox or a separate delivery mechanism with transaction IDs/idempotency keys. Recovery can rebuild outbox state, while delivery workers handle retries independently.

## 5. Example Reducer Rebuilding Account State

A simple example using immutable state and events carrying business outcomes:

```java
final class AccountState {
    private final long balanceMinor;
    private final long lastSequence;

    AccountState(long balanceMinor, long lastSequence) {
        this.balanceMinor = balanceMinor;
        this.lastSequence = lastSequence;
    }

    long balanceMinor() {
        return balanceMinor;
    }

    long lastSequence() {
        return lastSequence;
    }

    AccountState with(long nextBalance, long sequence) {
        return new AccountState(nextBalance, sequence);
    }
}

final class AccountEvent {
    enum Type { BALANCE_SET, DEPOSIT_POSTED, WITHDRAWAL_POSTED }

    final Type type;
    final long amountMinor;
    final long resultingBalanceMinor;

    AccountEvent(Type type, long amountMinor, long resultingBalanceMinor) {
        this.type = type;
        this.amountMinor = amountMinor;
        this.resultingBalanceMinor = resultingBalanceMinor;
    }
}

static AccountState apply(AccountState current,
                          long sequence,
                          AccountEvent event) {
    long expectedSequence = Math.addExact(current.lastSequence(), 1L);
    if (sequence != expectedSequence) {
        throw new IllegalStateException("Unexpected journal sequence");
    }

    long nextBalance;
    switch (event.type) {
        case BALANCE_SET:
        case DEPOSIT_POSTED:
        case WITHDRAWAL_POSTED:
            nextBalance = event.resultingBalanceMinor;
            break;
        default:
            throw new IllegalArgumentException("Unsupported event type");
    }

    if (nextBalance < 0) {
        throw new IllegalStateException("Negative account balance");
    }
    return current.with(nextBalance, sequence);
}
```

This example illustrates a pure reducer and sequence check; a real schema must also validate event types, currencies, amount ranges, transaction IDs, and other invariants. `amountMinor` is kept here to illustrate the payload; if the reducer does not need it, it can be omitted from the model or used for consistency checks.

### 5.1. Why Is Immutable State Helpful?

With immutable state, the reducer produces a new object rather than mutating an object currently in use by readers. If replay fails mid-way, the temporary state has not been published and service state remains untouched. Once replay completes, the application can publish a single reference to the new root state.

For large state, copying the entire object on every record can be expensive. You can use a mutable builder confined strictly to the recovery thread, then freeze or publish an immutable snapshot when finished. Never share a mutating builder with request threads.

## 6. Algorithm for Replaying from Snapshot and Journal

The Java pseudocode below shows the core steps. `Snapshot`, `JournalReader`, `JournalRecord`, and `Reducer` are abstractions over a concrete format:

```java
static RecoveredState replay(Snapshot snapshot,
                             JournalReader journal,
                             Reducer reducer) throws IOException {
    AccountState state = snapshot.state();
    long expectedSequence = Math.addExact(
            snapshot.lastSequence(), 1L);

    for (JournalRecord record : journal.readCommittedAfter(
            snapshot.lastSequence())) {
        if (record.sequence() != expectedSequence) {
            throw new IOException("Journal sequence gap or duplicate at "
                    + record.sequence());
        }

        if (!record.checksumValid()) {
            throw new IOException("Journal checksum mismatch at "
                    + record.sequence());
        }

        state = reducer.apply(state, record);
        validateState(state);
        expectedSequence = Math.addExact(expectedSequence, 1L);
    }

    return new RecoveredState(state, expectedSequence - 1L);
}
```

This is an illustrative skeleton. In a real implementation, `readCommittedAfter` must handle byte framing, transaction boundaries, partial tails, and length bounds before constructing a `JournalRecord`. Do not trust a boolean checksum flag on an object that has not been verified by the parser; the parser itself must verify the raw bytes.

### 6.1. Load Snapshot First, Replay the Tail After

The snapshot must record `lastSequence` or an equivalent checkpoint. Recovery reads only journal records with sequences after the checkpoint. If a journal segment starts at sequence 101 while the snapshot states checkpoint 100, they align. If the snapshot says 120 while the journal segment only has records 101 onward, check whether old segments were retained for backups or the manifest is wrong; never blindly replay record 101 onto state 120.

### 6.2. No Valid Snapshot

If no snapshot exists, you can replay from initial state when the journal is complete from the first sequence. If the journal was already truncated up to a checkpoint and the snapshot is missing/corrupted, state cannot be rebuilt from the remaining journal alone. You must restore a snapshot from backups or another verified generation.

Never select a snapshot solely because its filename has the highest sequence. Select the generation from a committed manifest and verify its checksum/version. The highest-numbered file might be a temporary file or an unpublished snapshot.

## 7. Recovering the Journal Tail and Detecting Corruption

When a process dies mid-append, the end of the journal may contain an incomplete frame. Recovery must distinguish:

- **Incomplete tail:** EOF occurs before completing header/payload/checksum/commit marker per framing. If format and commit protocol permit, truncate back to the last offset of valid records/transactions.
- **Complete record with invalid checksum:** potential corruption, hardware error, or miswrite; do not automatically skip it as a normal tail.
- **Mid-journal corruption:** valid records exist after the corrupted region or sequences cannot continue. Halt and follow the defined repair/restore workflow.
- **Valid record violating business rules:** a valid checksum does not make the payload valid; halt replay and investigate schema/logic.

Truncate the tail only under an exclusive recovery lock and after the parser determines the exact `validEnd`. Keep a copy or save forensic artifacts if policy requires. Never use `readLine()` or search for the last newline if the journal uses binary framing or payloads can contain newlines.

### 7.1. Do Not Skip Corrupted Records to Continue Replay

If record sequence 42 is corrupted while record 43 is present, skipping 42 and applying 43 can produce an invalid state. For example, record 42 creates an account and record 43 deposits money; skipping account creation causes the next record to reference a nonexistent entity.

Recovery should fail closed, mark the store as needing repair, and preserve data for investigation. A record type may be skipped only if the schema explicitly defines it as having no effect on state or provides a valid transaction abort/tombstone mechanism.

### 7.2. Multi-Record Transactions

If a transaction writes multiple events, a structure like this can be used:

```text
BEGIN transaction-9
EVENT sequence-51 ...
EVENT sequence-52 ...
COMMIT transaction-9 checksum-...
```

Replay buffers events by transaction ID and applies them only after a valid commit record. If EOF occurs before `COMMIT`, the transaction is incomplete and must not be applied. If a record inside the transaction has a bad checksum, recovery stops per corruption policy.

## 8. Handling Duplicates and Idempotency

Duplicates can occur due to retries after timeouts, lost responses, or append protocols with ambiguous outcomes. Replay must rely on transaction identification rules:

- If sequences are unique and contiguous, duplicate sequences must be detected.
- An already-applied transaction ID must not trigger business logic a second time.
- If the same transaction ID appears with a different payload, that is a critical conflict, not a valid duplicate.
- If the format permits duplicate delivery, the reducer or dedup index must track which records have already been applied.

One approach is storing `lastAppliedSequence` alongside a set of recent transaction IDs or a rebuildable dedup index. If duplicates must be prevented across full history, the dedup index must have matching retention or the journal schema must guarantee unique transaction IDs.

When a snapshot serves as the replay starting point, any dedup state needed for pre-checkpoint transactions must be stored inside the snapshot or a durable index sharing the same generation. Otherwise, recovery could forget previously applied transactions and treat a retried transaction ID as brand new.

Never use an in-memory-only `HashSet` as the sole source if dedup state must survive restarts. Store transaction IDs in the journal/snapshot or rebuild the index from the journal.

## 9. Rebuilding Derived Indexes and Caches

Once primary state is replayed, applications often need to rebuild query structures:

- Map from account ID to account state.
- Index from transaction ID to sequence/offset.
- Indexes by name, date, or record type.
- Aggregate caches such as record counts or balances by group.
- Lookup tables for relationships between entities.

When these structures are derived data, they can be rebuilt from primary state or the journal. They should not be treated as independent sources of truth without a dedicated synchronization protocol.

Two common approaches:

1. **Rebuild after replay:** build indexes from the recovered primary state. Easy to verify, though it can take extra time and memory.
2. **Rebuild during replay:** each event updates both temporary state and temporary indexes. Faster when designed carefully, though the reducer must keep multiple structures consistent and never publish partially.

If an index is persisted to a file for fast startup, its header must record the source generation/checkpoint and checksum. When checkpoints mismatch or the index is corrupted, discard the index and rebuild from the source of truth. Never use a stale index as if it matched the latest state.

## 10. Versioning and Schema Evolution Over Time

Journals can outlive the application version that wrote them. As schemas evolve, recovery must know how to read legacy records.

Common strategies:

- **Versioned parser:** select the parser based on the record's `formatVersion`.
- **Upcaster:** transform old payloads into the current event model before the reducer applies them.
- **Migration:** produce a new journal/snapshot generation under the new schema while keeping backups.
- **Compatibility window:** maintain readers for legacy versions over a defined period.

For example, version 1 stored `amount` in whole units; version 2 stores `amountMinor` in the currency's smallest unit. An upcaster must convert accurately using legacy rules rather than depending on current configuration or locale.

If an unsupported event type or version is encountered, do not skip it and continue replay unless the format explicitly defines it as a state-neutral extension. Halt recovery and report a compatibility error.

## 11. Replay Is Not Re-Executing Current Commands

A command is an input request such as "deposit 20" or "reserve seat". An event is an accepted, committed result such as "credited 20", "fee 2", "new balance 118". Replay applies committed events, rather than re-invoking command handlers with current dependencies.

Replaying commands with new code can change outcomes because:

- Fee calculation rules changed.
- Exchange rates or current configurations differ.
- Current time differs.
- External reference data changed.
- A dependent service is no longer available.

Therefore, the journal should store enough data to apply the changes decided at commit time. If a design uses a command log, processing logic must be versioned and determinism preserved over time.

## 12. Publishing State After Replay Completes

During replay, the state under construction is only temporary. Request threads must not access it until:

- Snapshot and journal have been verified.
- All required records have been applied.
- The final sequence has been established.
- Business invariants have been satisfied.
- Required indexes/caches are ready or have an explicit lazy-build mechanism.

One approach is keeping the root state in a local variable and assigning it to a single `volatile` field or `AtomicReference` once complete:

```java
private volatile RecoveredState published;

void startRecovery() throws IOException {
    RecoveredState recovered = loadSnapshotAndReplay();
    validateRecoveredState(recovered);
    this.published = recovered;
}

RecoveredState currentState() {
    RecoveredState state = published;
    if (state == null) {
        throw new IllegalStateException("Store is not ready");
    }
    return state;
}
```

This example assumes `RecoveredState` and its entire published object graph are immutable or no longer mutated by the recovery thread. If state is mutable, synchronize all reads/writes and never leak internal references.

### 12.1. Readiness Is an Explicit State

Do not rely merely on constructor completion. A store can expose explicit states:

- `RECOVERING`: verifying and replaying.
- `READY`: ready to accept requests in normal mode.
- `READ_ONLY`: allows reads from a verified snapshot, rejects writes.
- `RECOVERY_REQUIRED`: error detected requiring intervention or restore.
- `FAILED`: cannot start safely.

Health checks and request handlers must reflect this state. Never return empty data as if it were valid state when replay fails.

## 13. Recovery Locks and Multiple Processes

If multiple processes can use the same storage root, startup replay must coordinate with active writers. If process A replays while process B appends to the journal or publishes a snapshot, A can rebuild state from an inconsistent dataset.

A simple workflow:

1. Open the stable lock file.
2. Acquire an exclusive `FileLock` for the entire store or partition.
3. Read manifest/snapshot/journal and replay.
4. Verify the final sequence and generation.
5. Publish state within process A.
6. Release the lock per protocol.

If multiple processes must serve readers concurrently, a shared lock can be used when reading immutable generations while writers take an exclusive lock on commit. However, each process still maintains its own state in RAM. When another process commits after A finishes replaying, A needs a refresh mechanism, sequence polling, subscription, or must reject an unsynchronized multi-writer/multi-reader model.

`FileLock` does not automatically emit notifications that the journal has new records. Locks only coordinate access while held.

## 14. Optimizing Replay Time

When journals grow large, replay can slow down startup. Optimization approaches:

- Create periodic snapshots by sequence or journal size.
- Use compact record framing and a streaming parser instead of loading the entire journal into RAM.
- Use bounded buffers and validate payload length before allocation.
- Build indexes in the same replay pass if it avoids re-reading data.
- Partition the journal when partitions are independent and have no cross-partition transactions needing global order.
- Monitor checkpoint lag to trigger snapshots proactively before recovery takes too long.
- Track progress metrics by sequence, but never write that progress into the source of truth in a way that creates side-effect loops.

Never parallelize replay simply by splitting a file into arbitrary byte chunks. Events can depend on one another; partitions and per-partition ordering must be explicitly defined. If global invariants exist, add a merge/validation step after replay.

### 14.1. New Snapshots Must Align with the Journal

When creating a snapshot, the system needs a consistent checkpoint sequence `C`. The snapshot must contain the exact state after applying up to `C`; the subsequent journal must continue from `C + 1` per schema. You can use locking or snapshot isolation/generation mechanisms to prevent writers from mutating state while the snapshot is taken.

A checkpoint is considered valid only after the snapshot is written, forced, checksum-verified, and published through the manifest. Old journals may be archived/deleted only when backups and retention policies permit.

## 15. Monitoring and Diagnosing Replay

Diagnostic logs/metrics can record:

- Selected snapshot generation and checkpoint sequence.
- Start sequence and final sequence after replay.
- Applied record and transaction counts.
- Duration of parsing, checksum validation, reducer execution, and index rebuild.
- Journal bytes read and incomplete tail bytes found.
- Unsupported event types, sequence gaps, or checksum mismatches.
- Final outcome: `READY`, `READ_ONLY`, `RECOVERY_REQUIRED`, or `FAILED`.

Do not write full business payloads into diagnostic logs. Logs should reference only sequence/transaction IDs and details needed for investigation. If the diagnostic logger is unavailable, recovery must still follow the journal and can report via another metric/health channel.

## 16. Testing Replay and Recovery

Key tests:

| Scenario | Expected Outcome |
|---|---|
| No snapshot, complete journal | Rebuilds exact state from initial state. |
| Snapshot at sequence C and journal from C+1 | Rebuilds state equivalent to replaying full history. |
| Invalid snapshot checksum | Does not load snapshot; uses explicit fallback/restore policy. |
| Record with invalid checksum mid-journal | Halts recovery; does not skip to continue. |
| EOF mid-final-frame | Handles tail per commit/framing policy; does not apply incomplete record. |
| Duplicate or skipped sequence violating schema | Reports error and transitions to recovery-required. |
| Multi-event transaction missing commit marker | Does not partially apply transaction. |
| Duplicate transaction ID with same payload | Handled idempotently per contract. |
| Duplicate transaction ID with different payload | Reports conflict. |
| Legacy event version | Upcasts/migrates accurately or rejects explicitly. |
| Unsupported event type | Never silently skipped. |
| Reducer fails mid-replay | Does not publish temporary state. |
| Diagnostic logger fails | Does not alter replay outcome. |
| Another process appends during recovery | Lock protocol prevents inconsistent changes. |
| Replay completes but index rebuild fails | Enters READY only if index is optional with a rebuild path; otherwise recovery fails. |

Include property-based tests: generate a valid sequence of events, apply them directly in one run, then snapshot at multiple checkpoints and replay the remainder. The final result must match the reference state. Add fault injection at record writes, commit markers, `force`, snapshot publication, and index rebuilds.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Replaying diagnostic logs | Messages lack schema and commit guarantees. | Replay the data journal. |
| Applying records by timestamp | Order can break on clock skew/collisions. | Use sequences and commit order. |
| Replaying uncommitted records | Applies incomplete transactions. | Verify commit boundary before reducer. |
| Reducer making HTTP calls or sending emails | Side effects repeat on every recovery. | Use pure reducers and an outbox. |
| Using current time/randomness during replay | Same journal produces different state. | Record outcomes/time/IDs inside events. |
| Skipping checksum errors to keep going | State may miss dependencies. | Halt and repair/restore per policy. |
| Picking snapshot by largest filename | May pick an unpublished generation. | Pick via manifest and verify checksum. |
| Publishing caches mid-way | Readers see partially replayed state. | Build temporary state then publish once. |
| Appending after a corrupted tail without recovery | New frames attach onto incomplete records. | Determine valid end and repair tail under lock. |
| Treating indexes as source of truth | Stale/corrupted indexes corrupt queries. | Rebuild from state/journal. |

## 18. Replay Design Checklist

- [ ] Snapshot includes generation, format version, checksum, and last applied sequence.
- [ ] Manifest identifies the published snapshot/journal generation.
- [ ] Journal records include framing, sequence, transaction ID, and commit boundary.
- [ ] Only committed records/transactions are applied.
- [ ] Parser validates lengths and bounds before allocating.
- [ ] Replay follows sequence/commit order, not timestamps.
- [ ] Reducer is deterministic, performs no external side effects, and does not use current data to reinterpret history.
- [ ] Legacy event versions have upcasters/migrations or are explicitly rejected.
- [ ] Incomplete tails are distinguished from corruption and checksum mismatches.
- [ ] Multi-record transactions are applied all-or-nothing.
- [ ] Duplicate transaction IDs are handled idempotently and payload conflicts are detected.
- [ ] Derived indexes/caches are rebuilt or verified against checkpoints.
- [ ] State is published only after replay and validation finish.
- [ ] Readiness blocks requests during recovery or when the store is in error.
- [ ] Multiple processes are coordinated using a lock/generation protocol.
- [ ] Tests cover snapshots, replay, corruption, crashes, version migrations, and concurrency.

## Conclusion

Journal replay is the process of rebuilding in-memory state from snapshots/checkpoints and committed changes in the journal. Recovery must validate format, checksums, sequences, and transaction boundaries before applying records. Reducers must be deterministic and free of side effects; derived indexes and caches are rebuilt or validated against matching generations.

Build state in a temporary staging area, hold appropriate locks during recovery, distinguish incomplete tails from corruption, and publish state only when all mandatory steps succeed. Snapshots reduce replay time, yet checkpoints must align with the journal. When properly designed, a Java application can restart and reconstruct consistent state without relying on lost RAM objects or diagnostic logs that carry no recovery guarantees.
