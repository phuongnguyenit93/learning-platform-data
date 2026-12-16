# Designing Business Invariants to Preserve After Every Update

A file-based storage system is only trustworthy when data continues to obey business rules after every update. Writing all bytes, performing an atomic rename, or calling `FileChannel.force(true)` does not guarantee that on its own. Those operations handle saving and publishing data; the application must still define which states are valid, validate changes before committing, and recover to a valid state after a crash.

A business invariant is a condition that must always hold true for every accepted state. For example, an account balance cannot be negative; each transaction is applied at most once; transaction sequence numbers increase continuously; the sum of ledger entries matches the balance. Durable storage design must turn those conditions into concrete validation rules across write paths, read paths, recovery, and testing.

## 1. What Is a Business Invariant?

An invariant is an assertion that must remain true before and after every valid operation. If an operation violates that assertion, the operation must be rejected or the data must be quarantined for handling.

Examples in an e-wallet system:

- An account balance is never negative.
- Each transaction has a unique ID within the account's scope.
- An already-recorded transaction must never be applied a second time.
- The entry sequence number increments by exactly one after each committed transaction.
- The post-transaction balance equals the prior balance plus the transaction delta.
- The account currency does not arbitrarily change during an entry.

These conditions can be written as expressions:

\[
balance \geq 0
\]

\[
balance_{n} = balance_{n-1} + delta_{n}
\]

\[
sequence_{n} = sequence_{n-1} + 1
\]

For an account with initial balance \(B_0\), after \(n\) entries:

\[
B_n = B_0 + \sum_{i=1}^{n} delta_i
\]

Formulas describe only part of the contract. The application must also check transaction IDs, currencies, business limits, authorization, and object states.

### 1.1. Distinguishing Invariants, Preconditions, and Postconditions

These three related concepts play different roles:

| Concept | Meaning | Example |
|---|---|---|
| Invariant | Always true for every committed state. | Non-negative balance. |
| Precondition | Must be true before a command is allowed to run. | Account exists; withdrawal amount is greater than 0. |
| Postcondition | Must be true after a command completes successfully. | New balance equals old balance minus withdrawal amount. |

Preconditions and postconditions describe a single state transition. Invariants verify that the resulting state remains valid. A command can satisfy preconditions yet still produce an invalid state if transition logic has a bug; therefore, verify both postconditions and invariants.

### 1.2. Classifying Invariants

When analyzing domain rules, classify them by scope to know where each must be checked:

| Category | Example | Validation Scope |
|---|---|---|
| Single field | `quantity >= 0`, non-blank code. | On decode and before creating new state. |
| Cross-field | `start <= end`, `balance = opening + totalDelta`. | Across the whole object or related record. |
| Cross-record | No duplicate transaction IDs, contiguous sequences. | When updating indexes and replaying the journal. |
| Cross-object | Total debited equals total credited, minus defined fees. | Within the same transaction boundary. |
| Lifecycle | Canceled orders cannot ship; settled transactions cannot be edited. | When validating state transitions. |
| Time-based | Daily limits are not exceeded. | When evaluating time windows and updating counters. |

Not every rule can be checked with a single `if` statement. Some rules depend on historical data or multiple files. Clearly identify which data is the source of truth and what commit boundary encompasses related data.

## 2. Start from Business Rules, Not File Structures

Before choosing JSON, CSV, binary records, or directory layouts, write the state contract. A helpful process includes:

1. List business objects and their valid states.
2. List commands that can modify state.
3. Express invariants as testable assertions or conditions.
4. Identify which data must be updated together.
5. Choose a single commit point for each business change.
6. Identify states that can appear if the process stops at each step.
7. Design how to detect, reject, or recover from each failure state.

For example, for a withdrawal operation, the contract might be:

| Component | Rule |
|---|---|
| Input | Non-blank `transactionId`; `amountMinor > 0`; valid account and currency. |
| Preconditions | Account is active; transaction not yet applied; sufficient balance. |
| State transition | `newBalance = oldBalance - amountMinor`. |
| Post-update invariants | `newBalance >= 0`; sequence increments by one; unique transaction ID. |
| Postcondition | Exactly one debit entry exists and balance reflects that entry. |
| Retry | Same `transactionId` and same payload returns prior result; same ID with different payload must be rejected. |

Writing the contract upfront surfaces critical questions: are negative balances allowed, can transactions be canceled after commit, can retries happen, can two processes withdraw concurrently, and which data must be mutually consistent at once.

## 3. A Verifiable Data Model

To illustrate, suppose the application persists an account in Java. Monetary amounts are represented in the currency's minor unit, such as cents or dong, as a `long`; never use `float` or `double` for monetary arithmetic.

An in-memory state might look like:

```java
import java.util.Map;

record AppliedDebit(
        String transactionId,
        long amountMinor,
        long sequence,
        long balanceAfterMinor) {}

record AccountState(
        String accountId,
        String currency,
        long balanceMinor,
        long sequence,
        Map<String, AppliedDebit> appliedDebits) {

    AccountState {
        appliedDebits = Map.copyOf(appliedDebits);
    }
}

record DebitCommand(
        String accountId,
        String currency,
        String transactionId,
        long amountMinor) {}
```

`appliedDebits` illustrates an index for looking up applied transactions. In large systems, this index can be rebuilt from the journal or snapshotted under a bounded policy; it is not strictly necessary to keep the entire history in every snapshot write.

### 3.1. Validating Decoded State

Never trust data merely because it parses into Java objects. A syntactically valid JSON file can still contain a negative balance, a negative sequence, or an invalid currency.

```java
static void validateState(AccountState state) {
    if (state.accountId() == null || state.accountId().isBlank()) {
        throw new IllegalStateException("Missing account ID");
    }
    if (state.currency() == null || state.currency().isBlank()) {
        throw new IllegalStateException("Missing currency");
    }
    if (state.balanceMinor() < 0) {
        throw new IllegalStateException("Negative balance");
    }
    if (state.sequence() < 0) {
        throw new IllegalStateException("Negative sequence");
    }

    for (Map.Entry<String, AppliedDebit> entry
            : state.appliedDebits().entrySet()) {
        AppliedDebit debit = entry.getValue();
        if (!entry.getKey().equals(debit.transactionId())) {
            throw new IllegalStateException("Transaction index mismatch");
        }
        if (debit.amountMinor() <= 0 || debit.sequence() <= 0) {
            throw new IllegalStateException("Invalid debit record");
        }
    }
}
```

This checks structure and partial invariants. When a journal exists, the application must also verify the relationship across every entry, prior balance, and post balance. Checking only that the final object has `balance >= 0` is insufficient to catch a tampered or skipped historical entry.

### 3.2. Validating State Transitions Before Writing

Business logic should be a deterministic function: accept current state and command, return new state or reject. This function should not write files itself so it can be unit-tested independently.

```java
import java.util.HashMap;
import java.util.Map;

static AccountState debit(AccountState current, DebitCommand command) {
    if (!current.accountId().equals(command.accountId())) {
        throw new IllegalArgumentException("Wrong account");
    }
    if (!current.currency().equals(command.currency())) {
        throw new IllegalArgumentException("Currency mismatch");
    }
    if (command.transactionId() == null
            || command.transactionId().isBlank()) {
        throw new IllegalArgumentException("Missing transaction ID");
    }
    if (command.amountMinor() <= 0) {
        throw new IllegalArgumentException("Amount must be positive");
    }

    AppliedDebit previous = current.appliedDebits()
            .get(command.transactionId());
    if (previous != null) {
        if (previous.amountMinor() != command.amountMinor()) {
            throw new IllegalArgumentException(
                    "Transaction ID was reused with different content");
        }
        // Same ID and same content: caller returns the previously recorded result.
        return current;
    }

    long nextBalance;
    long nextSequence;
    try {
        nextBalance = Math.subtractExact(
                current.balanceMinor(), command.amountMinor());
        nextSequence = Math.addExact(current.sequence(), 1);
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Numeric overflow", overflow);
    }

    if (nextBalance < 0) {
        throw new IllegalArgumentException("Insufficient funds");
    }

    AppliedDebit applied = new AppliedDebit(
            command.transactionId(),
            command.amountMinor(),
            nextSequence,
            nextBalance);

    Map<String, AppliedDebit> nextApplied =
            new HashMap<>(current.appliedDebits());
    nextApplied.put(command.transactionId(), applied);

    AccountState next = new AccountState(
            current.accountId(),
            current.currency(),
            nextBalance,
            nextSequence,
            nextApplied);

    validateState(next);
    return next;
}
```

`Math.subtractExact` and `Math.addExact` detect integer overflow. If arithmetic overflows and wraps silently, a huge amount could produce an invalid balance that ordinary business checks fail to catch properly. For currencies, clearly define minor units, value bounds, and rounding rules at the domain layer.

The function above returns the existing state when receiving an already-applied transaction. In real applications, callers should fetch and return the persisted result of that transaction to the client rather than creating a new entry. If the same ID is submitted with a different amount, account, or currency, treat it as a data conflict.

## 4. Invariants Must Be Checked at All Four Points

A common mistake is validating input only when a user submits a command. Data can also become invalid due to write bugs, concurrent writers, hardware faults, manual edits, or incomplete recovery. Validate at these four boundaries:

| Timing | Action Needed | Goal |
|---|---|---|
| On command receipt | Validate format, permissions, preconditions, and limits. | Reject invalid commands upfront. |
| Before commit | Compute next state and verify all relevant invariants. | Never persist an invalid state transition. |
| On read or startup | Verify schema, checksum, sequence, and cross-record relationships. | Never load corrupted data into memory as valid state. |
| After recovery | Re-verify final state and rebuilt indexes. | Resume serving only once state is consistent. |

Pre-commit checks protect new data. Read-time checks protect the application against corrupted or stale data. These two layers complement each other; do not drop one because you have the other.

## 5. Choosing a Source of Truth and Commit Boundary

When storing one object in one file, the application can write a new version to a temporary file, sync content, and atomically rename. When an update must change multiple files, you cannot assume a sequence of `Files.write` or `Files.move` calls forms a transaction.

Designate a single source of truth. Example for an account:

- The journal is the source of truth holding committed entries.
- The snapshot holds state computed from a prefix of the journal to speed up startup.
- The transaction ID index speeds up retry lookups, but can be rebuilt from the journal.
- Reports or other caches are derived data and can be regenerated.

When a snapshot or index is corrupted, the application can rebuild it from the journal. This reduces the number of objects that must commit together in a single business update.

### 5.1. Using a Journal as the Source of Truth

A journal record might contain:

```text
magic | formatVersion | recordLength | sequence
      | transactionId | accountId | currency
      | deltaMinor | balanceAfterMinor | checksum
```

On replay, the application verifies:

1. Supported magic number and version.
2. Length is within allowed bounds and sufficient bytes exist.
3. Checksum matches the payload.
4. Sequence equals the previous sequence plus one.
5. Transaction ID has not appeared previously.
6. Currency and account ID match the journal's scope.
7. `balanceAfterMinor` equals `previousBalance + deltaMinor` and is non-negative.

Checksums catch many forms of accidental corruption; they do not authenticate the author if someone can modify both payload and checksum. When tamper-resistance is required, use keyed authentication with separate key management.

### 5.2. Snapshots Are Derived Data

A snapshot may hold `accountId`, `currency`, `balanceMinor`, `sequence`, checkpoint info, and checksum. It must specify up to which journal sequence the snapshot reflects.

At startup:

1. Read the latest snapshot and validate format, checksum, and invariants.
2. Determine which journal sequence follows the checkpoint.
3. Replay valid records with subsequent sequences.
4. Re-check invariants after each record and on the final state.
5. If the snapshot is invalid, rebuild from an earlier good checkpoint or from the complete journal.

Never pair a newer snapshot with an older journal or a journal from a different generation. Storing generation/checkpoint IDs and checksums helps detect mis-pairing.

## 6. Invariant-Preserving Update Workflow

With a journal-as-source-of-truth model, a withdrawal can follow this sequence:

1. Acquire a stable write lock for the account or journal.
2. Read a valid snapshot and replay the remaining journal to obtain the latest state.
3. Validate the command and look up `transactionId`. If already applied with identical content, return the prior result; if the ID was used with different content, reject.
4. Compute the next state in memory and verify all invariants.
5. Construct a complete journal record with new sequence, delta, post-balance, and checksum.
6. Write the entire record to the journal; call `FileChannel.force(true)` per the chosen durability contract.
7. After the journal commits, update the snapshot via a temporary file and atomic publish workflow.
8. Return the transaction result per the published commit point.

The commit point of this model is when the journal record is written and sync requested under environment assumptions. The snapshot is updated afterward and may lag; if snapshot update fails, the application can still recover state from the journal. Report snapshot operational errors separately—never misinterpret a post-commit snapshot failure as a rolled-back business transaction.

If `force(true)` fails or the process dies before returning to the caller, transaction outcome may be unknown to the caller. On restart, inspect the journal. Callers should retry with the same `transactionId`; idempotency determines whether the transaction committed and prevents double application.

### 6.1. Lock Before Reading and Modifying

Two processes could both read a balance of 100,000, each withdraw 80,000, and each see the command as valid. If both write based on the stale state, total withdrawals will exceed the balance.

Therefore, the lock scope must cover reading the latest state, validating the command, constructing the record, and committing. Use a stable lock file rather than locking the data file and then replacing that very file via rename:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runWithWriterLock(Path lockPath, IoAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock ignored = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}
```

This is an illustrative skeleton. All writers must follow the same locking protocol. `FileLock` has OS- and filesystem-dependent semantics; threads in the same JVM can hit `OverlappingFileLockException` when requesting overlapping lock regions, so in-process synchronization may also be needed. Test on network filesystems if multiple machines access concurrently.

### 6.2. Version-Based Update Control

In addition to locking, each snapshot can carry a `version` or `sequence`. An update command can specify the version the client read. If the current version differs from what the client sent, the application rejects or asks the client to re-read.

This is optimistic concurrency control. It detects updates based on stale data, though it does not replace locking when writes can occur concurrently. With multi-writer models, combine locking or an atomic commit mechanism with version checks.

## 7. Atomic Writes and Multi-File Updates

### 7.1. Single State File

If the entire business state lives in one file, you can write the new version to a temporary file in the same directory, call `force(true)`, and use `Files.move` with `ATOMIC_MOVE` if supported by the provider. This ensures readers observe either the old or new version rather than partially written content.

However, atomic move does not by itself guarantee directory metadata is durable after power loss. Some platforms require syncing the parent directory via a separate mechanism. Standard Java offers no uniform cross-OS directory fsync; clearly document platform limits and do not claim durability guarantees stronger than the steps executed.

### 7.2. Multiple Files Belonging to One Transaction

Suppose a transfer must update two accounts and a history file. Writing three files sequentially risks crashing after the second file, leaving one side debited and the other uncredited. The total-balance invariant breaks.

Two common design approaches:

**A shared transaction journal:** write one record containing all sides of the transaction—such as debit account A and credit account B—inside a single envelope with length and checksum. Apply the record only when the entire envelope is valid. Account snapshots are rebuilt from the journal. The commit point is the synced shared record.

**Immutable generations and manifest:** create all files of the new generation under unique names; write and sync each file; build a manifest listing generation, file list, sizes, and checksums; write a temporary manifest, sync it, and publish the manifest atomically. Readers only use the generation referenced by the active manifest. Old generation files are retained until the new generation is verified and no readers still need them.

Manifests identify a group of files belonging to one version. Durability of swapping the manifest still depends on atomic move, directory metadata sync, and the specific filesystem. If those steps cannot be guaranteed, document the protection level and maintain a matching recovery protocol.

Never use a `done=true` flag in a separate file as though it automatically makes other files transactional. A commit flag is only meaningful when the protocol clearly specifies which data must be written first, how it is verified, and how to recover if either the flag or data is partially written.

## 8. Recovering While Preserving Invariants

Restarting is not merely loading files into objects. It is when the application determines which data is committed, what is incomplete, and which state can be trusted.

### 8.1. Scanning the Journal

When reading the journal, accept a record only if framing, length, checksum, sequence, and business invariants are all valid. If the last record was truncated by a crash during append, the application can stop at the last valid record and handle the tail per defined policy.

Never automatically skip a corrupted record in the middle of the journal and keep applying subsequent records. Doing so can produce a state where sequence and balance no longer relate properly. Mid-journal errors usually require halting startup, quarantining data, and recovering from backup or a controlled repair procedure.

### 8.2. Distinguishing Incomplete Tails from Corrupted Data

| Situation | How to Detect | Handling |
|---|---|---|
| EOF before a complete header | Insufficient bytes for final header. | Treat as incomplete trailing write if all prior records are valid. |
| Header has length but incomplete payload | Remaining bytes fewer than declared length. | Do not apply record; quarantine or truncate tail per policy. |
| Bad checksum on final record | Full payload present but checksum mismatches. | Do not commit that record; preserve evidence and handle bad tail. |
| Bad checksum mid-journal | Subsequent records still exist. | Halt recovery; do not skip silently. |
| Skipped or duplicate sequence | Does not equal previous sequence plus one. | Halt and diagnose missing, duplicate, or mismatched generation. |
| Post-balance mismatches math | `balanceAfter != previousBalance + delta`. | Treat as invariant violation; do not resume serving. |

Checksums detect byte corruption with high probability depending on the algorithm, but do not replace business validation. A byte-valid record with a valid checksum can still record a withdrawal causing a negative balance.

### 8.3. Idempotent Recovery

Recovery itself can be interrupted mid-way. Design it to be safe to re-run:

- Keep the source journal intact until the new snapshot is written, synced, and verified.
- Snapshots must record an explicit sequence/checkpoint.
- Replay starting from the next checkpoint; never re-apply records already included in the snapshot.
- Delete or rotate old journals only after the new manifest/checkpoint is published and recoverable.
- If a cleanup step fails, subsequent startups can retry it without altering business outcomes.

These steps make recovery idempotent. Running it again never creates duplicate entries or alters balances a second time.

## 9. Idempotency and Caller Retries

In file-based systems, failures can occur after data commits but before the caller receives a response. The caller does not know whether the command succeeded and may retry.

A stable `transactionId` per business intent handles this:

1. The caller generates the ID once and keeps it across retries.
2. The writer checks for the ID in the journal or index.
3. If the ID does not exist, validate the command and commit.
4. If the ID already exists with identical content, return the saved result.
5. If the ID exists with different content, reject as a conflict.

Never generate a new ID per retry; otherwise, a withdrawal request could be applied multiple times. Also avoid storing only a `processed` boolean without original content and result, because the application needs to distinguish valid retries from improper ID reuse.

Idempotency alone does not prevent two writers from writing concurrently. ID lookup and record append must happen inside the same lock scope or atomic commit protocol; otherwise, two writers could both see the ID as absent and both write.

## 10. Testing Invariants by State and by Failure

Tests should not merely assert that a function returns the right balance on the happy path. They must prove that all valid paths preserve invariants while failure paths never publish invalid state.

### 10.1. Unit Tests for State Transitions

Test these cases:

- Valid withdrawal decreases balance accurately.
- Overdrawing balance is rejected and prior state remains unchanged.
- Zero or negative amounts are rejected.
- Duplicate transaction ID with identical content does not advance sequence.
- Duplicate transaction ID with different amount is rejected.
- `long` overflow is detected.
- Mismatched currency or account ID is rejected.

### 10.2. Property-Based Testing

Generate random sequences of valid deposit/withdrawal commands and assert after each step:

- `balance >= 0`.
- `sequence` increments exactly with the count of newly accepted transactions.
- Each `transactionId` appears at most once in the ledger.
- `balance = openingBalance + sum(delta)`.
- Replaying the full journal produces the exact same in-memory state.

Property-based testing is valuable because it uncovers long operation sequences that handwritten examples easily miss.

### 10.3. Fault Injection and Crash Testing

Inject failures before writing header, mid-payload, while writing checksum, before `force`, after `force`, while creating a temporary snapshot, after move, and during manifest update. After each simulated crash, restart and verify:

- Uncommitted transactions do not alter business state.
- Committed transactions are applied exactly once.
- Snapshots can be rebuilt from the journal.
- No negative balances or invalid sequences are ever published.
- Corrupted files are detected and handled per policy.

Killing a process is not equivalent to power loss: the kernel and storage hardware may continue flushing data after a process exits. Test power loss or storage faults in suitable environments if the contract requires surviving them.

### 10.4. Multi-Writer Testing

Run multiple threads and multiple processes submitting commands concurrently. Afterward, replay the journal and verify total balance, sequence continuity, ID uniqueness, and all other invariants. Include scenarios where two writers submit the same transaction ID, two writers nearly drain the balance simultaneously, and a writer dies while holding the lock.

## 11. Common Pitfalls

| Pitfall | Consequence | Correct Design |
|---|---|---|
| Validating only inputs, not post-transition state. | Calculation bugs can persist invalid state. | Check preconditions, postconditions, and invariants. |
| Writing multiple files sequentially and treating them as one transaction. | Mid-sequence crash leaves files out of sync. | Use a shared journal or generations + manifest. |
| Updating the snapshot before the journal. | Snapshot can contain uncommitted state. | Commit journal first; snapshot is derived data. |
| Using timestamps as sequence numbers. | Timestamps can collide, go backward, or be rounded. | Use an application-managed monotonic counter. |
| Generating a new transaction ID on retry. | One business intent can be applied multiple times. | Keep ID stable and validate transaction content. |
| Checking ID then writing without locking. | Two writers can both pass the check. | Wrap check and commit under the same locking protocol. |
| Skipping a corrupted record mid-journal. | Replayed state can become silently wrong. | Halt, quarantine, and recover from a trusted source. |
| Deleting the journal right after writing a snapshot. | Recovery source lost if snapshot is not durable yet. | Clean up only after the new checkpoint is published and verified. |
| Treating checksums as business validation. | Byte-valid records can still be logically invalid. | Verify checksums and business invariants separately. |

## 12. Pre-Production Design Checklist

- [ ] All critical invariants are expressed as testable conditions.
- [ ] Preconditions, postconditions, and valid states are defined.
- [ ] One clear source of truth exists for committed data.
- [ ] Commit boundaries encompass all data that must change together.
- [ ] Next state is computed and validated before writing.
- [ ] Numeric types and arithmetic for business data check for overflow.
- [ ] Sequences/generations and transaction IDs prevent duplicates and detect gaps.
- [ ] Locking protocol covers reading state, validation, and commit.
- [ ] Journal includes framing, length limits, versioning, and checksums.
- [ ] Snapshots record explicit checkpoints and can be rebuilt from the source of truth.
- [ ] Recovery validates both byte integrity and business invariants.
- [ ] Retries reuse the same ID and return the committed result.
- [ ] I/O errors, crashes, required power-loss scenarios, and concurrent writers have been tested.
- [ ] Backups and restores preserve a consistent generation.

## Conclusion

Business invariants define which states are allowed to exist after every update. Applications must specify them as concrete conditions, validate commands before committing, validate new states, and re-verify on read or recovery. For file-based persistence, choosing a single source of truth, replayable journals, checkpointed snapshots, inter-process locking, and stable transaction IDs keeps those rules intact across failures and retries.

Atomic writes and data syncing protect the act of saving; invariants, commit boundaries, and recovery protect business meaning. Only when both halves are designed together can an application ensure every accepted update leaves a valid, verifiable, and recoverable state.
