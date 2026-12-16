# Coordinating Locks With Multi-Object Update Transactions

A business operation may update multiple objects stored across multiple files. For example, transferring funds must debit the source account balance, credit the destination account balance, and record the transaction. If two requests transfer funds or update the same account concurrently, both can read the same old version and overwrite each other's outcomes. If the process crashes midway through writing the files, data may also reflect only half of the transaction.

Locks serialize conflicting operations in a controlled order. However, locking only coordinates access within the scope it guards; it does not by itself turn multiple file writes into an atomic transaction. A proper design combines lock scope, lock acquisition ordering, commit protocols, durability, and recovery. This lesson presents how to coordinate those mechanisms in Java using `Path`, `FileChannel`, `ReentrantLock`, and `FileLock`.

## 1. Identifying Which Objects Belong to a Transaction

Before choosing locks, identify the full set of resources an operation may read or modify. For instance, transferring funds from account `A-100` to `B-200` may involve:

- The source account state file.
- The destination account state file.
- The transaction record file or journal.
- Lookup indexes by transaction ID or account ID.
- The manifest/generation used to publish the new data version.

This resource set is the transaction scope. Locks must protect the entire potentially conflicting read-modify-write region, from reading the data used to compute outcomes until commit is confirmed.

For example, if you lock only during the file write, two requests can both read a balance of 100:

```text
Request 1 reads balance = 100
Request 2 reads balance = 100
Request 1 computes 100 - 30 = 70
Request 2 computes 100 - 20 = 80
Request 1 writes 70
Request 2 writes 80
```

The final result is 80; the first transaction is lost even though both writes succeeded. Locks must be acquired before reading the version that the transaction will modify.

### 1.1. Distinguishing Atomicity, Isolation, and Durability

Three properties are commonly confused:

| Property | Question to Answer | Typical Mechanism |
|---|---|---|
| Atomicity | After a crash, is the transaction treated as all-or-nothing? | Write-ahead journal, commit record, manifest/pointer switch. |
| Isolation | Can two concurrent transactions observe or overwrite each other's state? | Locks, version checks, snapshot isolation. |
| Durability | After reporting success, is data durable per contract? | `FileChannel.force`, write ordering, filesystem-specific sync. |

`ReentrantLock` or `FileLock` primarily provides isolation/coordination. They do not replace journals or commit protocols for atomicity, and they do not replace `force()` for durability.

### 1.2. Locks Must Cover Both Reads and Writes

A transaction typically involves:

1. Identify all potentially affected objects/files.
2. Acquire all locks in a uniform order.
3. Read the current versions and verify business conditions.
4. Compute changes in a temporary area.
5. Write data according to the commit protocol.
6. Confirm commit.
7. Publish the new state to readers.
8. Release locks.

Never release a lock immediately after writing the first file while the second file and commit marker remain unfinished. Other readers or writers could observe an incomplete state.

## 2. Choosing Lock Granularity

Broader lock scopes make coordination easier to reason about, but reduce parallelism. Narrower lock scopes increase concurrency, yet require identifying every potential conflict accurately.

| Lock Type | Scope | Advantages | Limitations |
|---|---|---|---|
| Global store lock | Entire data store | Simple, easy to prove no competing writers. | Every transaction waits on all others. |
| Partition lock | One partition or shard | Independent partitions run in parallel. | Cross-partition transactions need coordination protocols. |
| Per-object lock | One account/customer/order | Unrelated transactions run concurrently. | Multi-object transactions must acquire multiple locks safely. |
| Striped lock | Multiple objects share a fixed lock pool | Bounded lock memory. | Unrelated objects can serialize due to hash collisions. |

For small stores or infrequent operations, a global lock is a sensible starting point. When higher throughput is needed, move to partition or per-object locks after transaction scopes and commit protocols are clear.

### 2.1. Per-Object Locks and Lock Registries

A `ConcurrentHashMap<ObjectId, ReentrantLock>` can manage locks by object ID. This is simple to implement, though the registry can grow unboundedly if the system continually creates new IDs without cleaning up old locks.

Lifecycle management options:

- Use striped locks of a fixed size; collisions reduce concurrency without corrupting data.
- Use a reference-counted registry and evict entries only when no holder or waiter remains.
- Scope object IDs to partitions and manage lock lifecycles per partition.

Never remove a lock from a registry merely because `isLocked()` returns `false`: another thread may have just obtained a reference to that lock instance before calling acquire. Lifecycle tracking must account for both holders and waiters.

### 2.2. Read Locks and Write Locks

When there are many readers and few writers, `ReentrantReadWriteLock` lets multiple readers access an object concurrently while writers require an exclusive lock. Readers in a multi-object transaction must still acquire all read locks in the same global order; writers need corresponding write locks.

Read-write locks only protect threads within a single JVM. They do not coordinate other processes. Furthermore, if readers hold locks long or lock fairness is poorly matched, writers can starve. Choose fairness and timeouts based on workload rather than treating fairness as an absolute latency guarantee.

## 3. Acquiring Multiple Locks in a Fixed Order

Deadlocks can occur when two transactions acquire the same locks in opposite orders:

```text
Transaction 1: holds lock A, waits for lock B
Transaction 2: holds lock B, waits for lock A
```

Neither transaction can progress. The standard way to eliminate circular waits is defining a global ordering and always acquiring locks in that order.

For example, canonicalize object IDs and sort ascending:

```text
Request 1 needs [B-200, A-100] -> acquire [A-100, B-200]
Request 2 needs [A-100, B-200] -> acquire [A-100, B-200]
```

When releasing, generally unlock in reverse order for clean stack-like lock verification.

### 3.1. Locking by Canonical Key

Ordering must rely on a stable, unique identifier with deterministic comparison rules. Never use caller input order, `HashMap` iteration order, `hashCode()`, or timestamps.

If IDs are case-insensitive, canonicalize using versioned business rules before comparing. Avoid relying implicitly on the default locale because behavior can vary across machines. If two unnormalized IDs represent the same object, they must map to the exact same lock key.

### 3.2. Avoid Acquiring Extra Locks Out of Order

Once a transaction holds lock key `M`, never arbitrarily acquire key `A` if `A` precedes `M` in the global order. If you discover additional resources are needed:

- Release all held locks and restart with the complete lock set; or
- Design the transaction scope upfront so all locks are acquired at the start.

Never hold a partial lock set while waiting for an earlier-ordered additional lock.

### 3.3. Timeouts and Interruption

If a transaction waits too long for locks, `tryLock(timeout, unit)` can return a retryable error instead of blocking forever. If a thread is interrupted while acquiring multiple locks, release all already-acquired locks in reverse order and propagate the interruption to the caller.

Never retry infinitely. Retries need attempt bounds, backoff, and idempotency keys so a single request does not generate duplicate transactions.

## 4. Java: Managing Multiple Locks Within One JVM

The example below uses a per-object key lock registry and acquires locks in canonical order. It illustrates single-JVM coordination; production registries need bounded lifecycle management as discussed above.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class ObjectLockManager {
    private final ConcurrentMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<>();

    LockScope acquire(Collection<String> objectIds)
            throws InterruptedException {
        List<String> keys = new ArrayList<>();
        for (String id : objectIds) {
            keys.add(canonicalKey(id));
        }
        keys.sort(Comparator.naturalOrder());

        List<String> unique = new ArrayList<>();
        String previous = null;
        for (String key : keys) {
            if (!key.equals(previous)) {
                unique.add(key);
                previous = key;
            }
        }

        List<ReentrantLock> acquired = new ArrayList<>();
        boolean handedOff = false;
        try {
            for (String key : unique) {
                ReentrantLock lock = locks.computeIfAbsent(
                        key, ignored -> new ReentrantLock());
                lock.lockInterruptibly();
                acquired.add(lock);
            }
            LockScope scope = new LockScope(acquired);
            handedOff = true;
            return scope;
        } finally {
            if (!handedOff) {
                unlockReverse(acquired);
            }
        }
    }

    private static String canonicalKey(String objectId) {
        if (objectId == null || objectId.isEmpty()) {
            throw new IllegalArgumentException("objectId is required");
        }
        // Replace with official domain canonicalization rules.
        return objectId;
    }

    private static void unlockReverse(List<ReentrantLock> acquired) {
        for (int i = acquired.size() - 1; i >= 0; i--) {
            acquired.get(i).unlock();
        }
    }

    static final class LockScope implements AutoCloseable {
        private final List<ReentrantLock> acquired;
        private boolean closed;

        private LockScope(List<ReentrantLock> acquired) {
            this.acquired = new ArrayList<>(acquired);
        }

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                unlockReverse(acquired);
            }
        }
    }
}
```

Use `try-with-resources` to guarantee locks are released on return or exception:

```java
try (ObjectLockManager.LockScope ignored =
         lockManager.acquire(List.of("B-200", "A-100"))) {
    transferUnderLocks("A-100", "B-200", 2500L);
}
```

`List.of` requires Java 9 or later. For Java 8, pass `Arrays.asList(...)`. Never hand off work holding a lock to another thread or pass `LockScope` across async boundaries; a `ReentrantLock` must be unlocked by the thread that acquired it.

## 5. Coordinating Multiple Processes With FileLock

`ReentrantLock` only coordinates threads inside a single JVM. If two Java processes open the same storage root, each process has its own lock registry; they do not see each other's locks.

NIO's `FileLock` can coordinate processes via a stable lock file:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

static void withStoreLock(Path lockPath,
                          ReentrantLock jvmMutex,
                          IOAction action)
        throws IOException, InterruptedException {
    jvmMutex.lockInterruptibly();
    try {
        try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE);
             FileLock lock = channel.lock()) {
            action.run();
        }
    } finally {
        jvmMutex.unlock();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
```

This is a whole-file exclusive lock. `jvmMutex` must be a stable mutex shared by every thread in the process when acquiring this lock file. In practice, the process acquires the JVM mutex first and then acquires `FileLock`, holding both for the duration required by the transaction. When using a store-wide lock as the transaction lock, acquire it before reading state and hold it until commit; locking only around an append operation will not prevent two processes from computing from a stale version.

### 5.1. FileLock Is Not an Automatic Transaction Lock

Points to remember:

- `FileLock` is typically implemented as an advisory lock on many systems; all writers must obey the same protocol.
- A lock file must have a stable path and never be deleted/recreated while another process might hold the lock.
- Within the same JVM, overlapping lock regions can throw `OverlappingFileLockException` rather than blocking like `ReentrantLock`.
- Lock behavior on network filesystems depends on provider, OS, and mount configuration; test in the actual target environment.
- `FileLock` does not automatically force file contents to the storage device.

Avoid using separate lock files per object when a transaction updates multiple objects unless a global multi-file lock ordering rule is enforced. If per-object process locks are needed, lock filenames must derive deterministically from safe canonical keys, and every process must use the exact same mapping.

### 5.2. Acquiring Multiple FileLocks in the Same Order

If a transaction must lock files `A` and `B`, every process must sort lock paths in the exact same order before opening and locking. Never let process 1 lock `A` then `B` while process 2 locks `B` then `A`.

A simpler alternative uses a single store-wide `FileLock` to guard commits while using per-object `ReentrantLock` instances to increase concurrency inside each JVM. This lowers inter-process deadlock risk, though commits from separate processes remain serialized.

## 6. Combining JVM Locks and Process Locks

When an application supports multiple threads and multiple processes, two tiers can be combined:

1. Acquire in-JVM `ReentrantLock`/per-object locks in canonical object key order.
2. Acquire `FileLock` on a stable lock file or corresponding lock files in the same order.
3. Read the latest versions from storage after holding the required locks.
4. Execute the transaction and commit.
5. Release `FileLock`, then release JVM locks in reverse order.

Acquiring JVM locks first prevents threads in the same process from colliding on overlapping `FileLock` regions and avoids `OverlappingFileLockException`. If holding a store-wide lock before reading state, the entire transaction serializes and per-object locks may be unnecessary. If preparing in parallel and acquiring the global lock only at commit phase, the transaction must re-read versions under that lock and recompute or abort if versions changed; never commit results computed from stale state.

### 6.1. System-Wide Lock Ordering Rules

If using fine-grained process locks, define a single hierarchy, for example:

```text
Partition JVM locks (ascending ID)
  -> Object JVM locks (ascending key)
  -> Partition FileLocks (ascending ID)
  -> Object FileLocks (ascending key)
  -> Journal writer mutex/FileLock
```

Every code path must obey this order and never circle back to acquire an earlier-tier lock. If choosing a store-wide transaction lock instead of per-object `FileLock` instances, a simpler order is `JVM store mutex -> store FileLock -> object locks`; every transaction must follow that exact order. A helper that acquires an object lock first and then invokes a service acquiring the store lock can deadlock against another code path acquiring the store lock first.

### 6.2. Never Call External Code While Holding Locks

Avoid making HTTP calls, sending emails, waiting on user input, or performing unrelated I/O while holding locks. These have unpredictable latency and block other transactions. Prepare inputs first, commit state, and then dispatch external side effects via an outbox/separate worker.

## 7. Commit Protocols for Multi-File Updates

Suppose a transaction must update two object files and a transaction index. Overwriting three files sequentially cannot achieve atomicity simply by calling `Files.move(..., ATOMIC_MOVE)` on each file: a crash after the second move can leave mixed old and new states.

There are two common design paths.

### 7.1. Write-Ahead Journal With Commit Records

Write a transaction description to a journal before applying changes to primary files:

```text
BEGIN tx-781
PUT account-A version=18 payload=...
PUT account-B version=24 payload=...
PUT transaction-index tx-781 -> sequence=781
COMMIT tx-781 checksum=...
```

Recovery only applies transactions with a valid `COMMIT`. If the process crashes before the commit record, prepared records are not treated as committed transactions. Once the commit record is forced, recovery can replay to finish updating primary files.

The journal needs clear framing, transaction IDs, record lengths, checksums, and boundaries. If a transaction spans multiple records, replay all of them only after verifying the commit record. Post-commit applies must be idempotent—for instance, writing an explicit target version or tracking applied transaction IDs.

### 7.2. Immutable Files and a Single Manifest Pointer

Another approach writes new versions of all object files and indexes under immutable names, then creates a new manifest referencing all of them. A single current pointer is updated only after every file is forced and validated.

```text
generation-18/
  account-A.v18
  account-B.v24
  transactions.idx
  manifest.json
current.manifest -> generation-18 + manifest hash
```

Readers pin the manifest once and open all files from that same generation. Switching the pointer is the commit point; never update separate pointers per object.

### 7.3. Choosing the Right Protocol

| Criterion | Journal Commit | Immutable Generation + Manifest |
|---|---|---|
| Frequent writes | Suits small appends and crash replay. | May create many versioned files and new manifests. |
| Recovery | Replay committed transactions. | Select the generation referenced by the committed pointer. |
| Readers | Need replay/visibility rules or consistent versioning. | Pin an immutable generation. |
| Cleanup | Compact/archive journal per checkpoint. | Clean up old generations after readers/retention allow. |
| Commit point | Forced commit record. | Atomic/commit-protocol pointer switch. |

Never mix the two protocols haphazardly. If combining them, explicitly define which journal commit is the source of truth and which manifests/indexes are derived data.

### 7.4. Serializing Appends to a Shared Journal

Even when two transactions update disjoint objects, both may append to the same journal file. Never let multiple threads/processes interleave partial `BEGIN`, `PUT`, and `COMMIT` writes without framing and serialization. If a transaction's records must be contiguous, the journal writer must hold an in-JVM mutex and an appropriate process lock from sequence assignment until the commit frame finishes and is forced.

One option is a **single-writer queue**: coordinators submit prepared transactions to a single journal writer; the writer assigns sequences, appends the entire transaction, forces the commit record, and returns results. Across multiple processes, use one journal writer process or a `FileLock` guarding the append/commit section. The append lock must be acquired after object locks in the global order, and code holding the journal lock must never call back into code acquiring object locks.

If a store-wide `FileLock` serves as the transaction lock from before reading state, it already serializes transactions and protects journal appends. If using per-object `FileLock` instances so independent transactions prepare concurrently, a dedicated journal writer lock is still needed to serialize sequences and appended bytes. `StandardOpenOption.APPEND` alone does not turn multiple writes into an atomic multi-record transaction.

## 8. Sequence of a Multi-Object Update Transaction

A transaction coordinator can follow this sequence:

1. Canonicalize and identify all object IDs to be modified.
2. Pick a locking strategy and acquire locks in that strategy's order: fine-grained acquires JVM object locks then process object locks in ascending order; store-wide acquires JVM store mutex then store `FileLock` before any object locks (if still needed).
3. Read current state/versions after holding all locks covering the transaction scope.
4. Check business conditions and optimistic versions if used.
5. Compute all changes in temporary memory; publish nothing yet.
6. Write the transaction journal or immutable object versions.
7. Force required data per durability contract.
8. Write/force the commit record or new generation manifest.
9. Publish the commit point.
10. Finish applying object files or keep the store in a recovery-required state until replay/apply completes; readers must never read partially updated base files.
11. Update the in-memory cache in a single consistent publication step.
12. Release all process locks and JVM locks in reverse order.

If a pre-commit step fails, abort and clean up temporary files per policy. If the commit point succeeded while cache update failed, never roll back committed files by writing old versions; rebuild the cache from the journal/manifest and resume serving.

## 9. Java Example: Coordinator and Transaction Journal

The example below focuses on coordination ordering. The journal and storage classes are abstractions; implementations must ensure appends have framing/checksums and `commit()` returns only after the commit record is forced per durability contract.

```java
import java.io.IOException;
import java.util.List;

final class TransferService {
    private final ObjectLockManager objectLocks;
    private final TransactionJournal journal;
    private final AccountStore accounts;

    TransferService(ObjectLockManager objectLocks,
                    TransactionJournal journal,
                    AccountStore accounts) {
        this.objectLocks = objectLocks;
        this.journal = journal;
        this.accounts = accounts;
    }

    void transfer(String fromId, String toId, long amountMinor)
            throws IOException, InterruptedException {
        if (fromId == null || toId == null
                || amountMinor <= 0 || fromId.equals(toId)) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (ObjectLockManager.LockScope ignored =
                 objectLocks.acquire(List.of(fromId, toId))) {
            Account from = accounts.read(fromId);
            Account to = accounts.read(toId);

            if (from.balanceMinor() < amountMinor) {
                throw new IllegalStateException("Insufficient funds");
            }

            Account nextFrom = from.withBalance(
                    Math.subtractExact(from.balanceMinor(), amountMinor));
            Account nextTo = to.withBalance(
                    Math.addExact(to.balanceMinor(), amountMinor));

            String transactionId = journal.newTransactionId();
            journal.commitTransfer(
                    transactionId, from, nextFrom, to, nextTo, amountMinor);

            // Visible state must be published under the same commit protocol.
            try {
                accounts.applyCommittedAndPublish(
                        transactionId, nextFrom, nextTo);
            } catch (IOException applyFailure) {
                accounts.markRecoveryRequired();
                throw applyFailure;
            }
        }
    }
}
```

In this example, `journal.commitTransfer` is the durable commit point. `accounts.applyCommittedAndPublish` must be idempotent: it applies both object files per the committed journal and consistently publishes the cache. If applying one file fails after commit, the store must block readers/writers depending on base files or serve from a committed overlay until recovery finishes; never release locks and let readers see half a transaction. If only cache publication fails after durable files are fully applied, rebuild the cache from committed state. When multiple processes exist, the coordinator must also hold an appropriate `FileLock` from before reading state until commit completes, or rely on a single journal writer service and a versioning/locking protocol obeyed by all processes.

Production implementations must also verify overflow, currency, account status, transaction ID uniqueness, and idempotency on caller retries after timeouts. Never use `double` for money; the example uses minor currency units in `long`.

`markRecoveryRequired()` must block readers/writers relying on base files or switch readers to a committed overlay until replay finishes. The coordinator example only illustrates in-JVM object locking; across multiple processes, hold `FileLock` from before reading state through commit completion, or use a single journal writer service plus a locking protocol obeyed by every process.

## 10. Optimistic Version Checks Complementing Locks

Locks do not replace version checks when data can be changed by a non-compliant writer, a restore, or a stale process. Each object can store a monotonically increasing version:

```text
account-A version 17 -> 18
account-B version 23 -> 24
```

When preparing to commit, the transaction verifies that the initially read versions are still current. On mismatch, abort/retry from the start. With a journal, expected/new versions should be recorded in the transaction record so replay catches out-of-order applies.

Version checks alone do not provide multi-object atomicity. If account A commits while account B conflicts, a journal/manifest protocol is needed so the transaction is not partially published.

## 11. How Do Readers Observe Consistent State?

Writer locks help only if readers also obey the visibility protocol. If a reader opens file A before commit and file B after commit, it can observe states from different transactions.

Common approaches:

- Readers acquire shared locks for all objects in the same order, read all of them, and release locks.
- Readers read an immutable manifest/generation once and use only files in that generation.
- Readers use MVCC/versioned files, selecting the same transaction sequence or snapshot timestamp across all objects.
- Readers read in-memory state only after the coordinator atomically swaps a root state reference post-commit.

Never expose mutable object references outward if callers can mutate state outside locks/coordinators. Use immutable value objects or defensive copies at API boundaries.

### 11.1. Never Let the Cache Get Ahead of Commit

Never update account A in the cache before writing the journal for account B. If commit fails, the cache would display uncommitted state. Prepare new states in local variables, commit durably, and then publish root state or map updates under a synchronization boundary.

### 11.2. Read-Only Transactions

Read-only transactions can use shared locks or snapshot views. If they read multiple related objects, ensure all objects come from the same snapshot/generation. Reading individual files at arbitrary instants can produce an inconsistent view even when every individual file is valid.

## 12. Rollback, Abort, and Recovery

Before the commit point, a transaction can abort by discarding temporary files or writing an abort marker if the journal format requires it. After the commit point, the transaction is considered succeeded per contract; never delete the commit record merely because a cache refresh or cleanup step errored.

To reverse an already-committed transaction, create a compensating transaction with a new ID and records describing the inverse change. Never edit committed journal history.

### 12.1. Crash Recovery

At startup:

1. Acquire the exclusive recovery lock.
2. Read the manifest or scan the journal per defined format.
3. Verify checksums, transaction IDs, sequences, and commit boundaries.
4. Replay committed transactions in order.
5. Ignore or clean up uncommitted transactions per recovery policy.
6. Complete applying any unfinished object files from the journal, or select the committed generation.
7. Rebuild derived caches/indexes.
8. Transition the service to `READY` only after state is consistent.

Recovery must be idempotent. If recovery crashes again, the next startup can still tell which transactions were applied. Use versions or applied transaction IDs to avoid applying the same change twice.

### 12.2. Crash Point State Table

| Crash Point | Possible Remaining State | Recovery Action |
|---|---|---|
| After acquiring locks, before writing | No durable changes. | Locks release automatically on process exit; run normal recovery. |
| While writing temp/object records | Some temporary files or journal prepare. | Do not treat as committed; clean or ignore by transaction ID. |
| After forcing prepare, before commit | Durable prepare without commit. | Do not apply transaction; abort/clean up. |
| After forcing commit record | Transaction committed; object files may be incomplete. | Keep store unavailable or serve committed overlay; replay to finish all objects. |
| After applying object files, before cache publish | Disk/journal committed and base files complete, stale cache. | Rebuild or refresh cache from committed state. |
| During cleanup | Temporary or old files left over. | Idempotent cleanup; never delete data referenced by commits. |

## 13. Deadlocks, Starvation, and Lock Contention

Fixed lock ordering eliminates circular-wait deadlocks, but does not eliminate all stalls. A transaction might hold locks too long, block on slow I/O, or call external code.

Monitor:

- Lock acquisition wait time.
- Lock hold duration.
- Count of lock timeouts/interruptions.
- Retry count due to version conflicts.
- Frequently contended lock keys/partitions (avoid logging sensitive data).
- Number of transactions waiting on global `FileLock`.

Reduce contention by preparing payloads and pure computations before acquiring locks if they do not depend on current state; once locked, re-read versions and check preconditions. Keep critical sections short, avoid network I/O, and avoid serializing large payloads while holding global locks when possible.

If a transaction must update multiple partitions, consider a global transaction coordinator or redesign so one partition owns the commit decision. Never split a transaction into independent commits if business invariants demand all-or-nothing.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Locking only during file writes | Lost updates when two requests read stale state. | Lock before reading and hold through commit. |
| Using per-object locks in caller-supplied order | Deadlocks among multi-object transactions. | Canonicalize and globally sort lock keys. |
| Using `ReentrantLock` across multiple processes | Other processes do not see in-JVM locks. | Use `FileLock` or a single-writer protocol. |
| Using `FileLock` without a JVM mutex | Threads in the same JVM hit overlapping lock exceptions. | Acquire JVM lock before process lock. |
| Assuming multiple atomic moves form a transaction | Crash between moves leaves mixed old/new files. | One commit record or one shared manifest pointer. |
| Releasing locks after writing the first object | Other readers/writers observe partial states. | Hold locks through the commit point and publication. |
| Updating cache before journal commit | RAM exposes non-durable state. | Commit first, publish cache afterward. |
| Infinite retries on timeout | Increases contention and risks duplicate business effects. | Timeouts, backoff, and idempotency keys. |
| Evicting lock registry entries while unlocked | Can create two lock instances for the same object. | Track waiters/holders or use striped locks. |
| Making HTTP calls inside critical sections | Extends lock hold time, risks starvation. | Use outbox/workers post-commit. |

## 15. Testing Lock Coordination and Multi-File Transactions

Key tests:

| Scenario | What to Verify |
|---|---|
| Two transfers sharing a source account | No lost updates; results follow commit order. |
| Two transfers A→B and B→A | No deadlocks thanks to fixed lock ordering. |
| Two transactions on disjoint objects | Can run concurrently when lock granularity permits. |
| Thread interrupted while acquiring second lock | First lock is released; no lock leaks. |
| Lock timeout | Transaction stays uncommitted and caller gets retryable error. |
| Two processes updating the same store | `FileLock`/single-writer protocol prevents competing commits. |
| Process crash before commit | No changes treated as committed. |
| Process crash after commit | Recovery completes all objects from the transaction journal. |
| Cache publish fails after commit | Recovery/reload rebuilds cache from committed state. |
| Duplicate retry with same transaction ID | Business operation is not applied twice. |
| Unexpected external object version change | Version check detects conflict. |
| Reader reads two objects during commit | Reader sees consistent state per lock/generation protocol. |
| Two builders/processes acquire locks in opposite order | Tests verify all code paths obey the same lock order. |

Concurrency tests should use barriers/latches to force two threads to read or acquire concurrently at exact points. Process-level tests should launch two separate JVMs against the same test directory, because threads within one JVM do not verify inter-process `FileLock`.

Inject faults before/after prepare writes, forces, commit records, each object apply step, cache publication, and cleanup. After each restart, compare recovered state against the set of committed transactions rather than checking only that individual files exist.

## 16. Design Checklist

- [ ] Transaction scope lists all affected objects, files, indexes, and metadata.
- [ ] Locks are acquired before reading state used to compute changes.
- [ ] Lock granularity suits throughput and partition boundaries.
- [ ] Lock keys are canonicalized, deduplicated, and sorted in global order.
- [ ] Locks are released in reverse order across all success/failure/interruption paths.
- [ ] No additional lock preceding an already-held lock is ever acquired.
- [ ] Timeout/interruption policies and bounded retries are in place.
- [ ] JVM locks and process locks are separated and acquired in proper order.
- [ ] Stable lock files are never deleted/recreated while processes may hold locks.
- [ ] Readers follow the same visibility protocol.
- [ ] Multi-file atomicity relies on journal commits or one shared manifest pointer.
- [ ] Prepared data is forced before the commit point per durability contract.
- [ ] Commit records/manifests contain transaction IDs, versions, checksums, and boundaries.
- [ ] Apply/replay is idempotent and detects duplicate transactions.
- [ ] Caches are published only after commit.
- [ ] Recovery distinguishes uncommitted from committed transactions.
- [ ] External side effects are emitted via an outbox post-commit.
- [ ] Thread concurrency, multi-process, deadlock, crash, and retry tests exist.

## Conclusion

Multi-object update transactions must lock the entire transaction scope from before reading until after committing. When acquiring multiple locks, canonicalize object keys and always acquire in a global order to avoid deadlocks; release in reverse order and handle timeouts/interruptions cleanly. `ReentrantLock` coordinates threads within one JVM, while `FileLock` coordinates processes when every writer obeys the same protocol.

Locks do not turn multiple files into an atomic transaction. Use a write-ahead journal with commit records or immutable files plus a single manifest pointer as the commit point. Publish caches only after commit, keep readers on a consistent view, and recover by replaying committed transactions idempotently. When lock scope, lock ordering, and commit protocols are designed together, Java applications can update multiple objects safely without lost updates, deadlocks, or partially written states.
