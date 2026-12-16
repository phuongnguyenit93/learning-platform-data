# Synchronizing Read-Modify-Write Operations as a Business Unit

A business operation often consists of multiple steps: reading the current state, checking preconditions, computing the new state, and writing the result. When multiple threads perform these steps concurrently on a file or an object, having each individual read or write call be thread-safe is not enough. Two threads can read the same version, compute their own results, and the later write overwrites the earlier write's changes. This is a lost update.

In file-backed persistence applications, the entire read-modify-write sequence must be synchronized as a business unit. The lock must be acquired before reading the state to be updated and released only after the result has been committed according to the storage protocol. That way, threads within the same JVM serialize potentially conflicting updates, preserve invariants, and avoid overwriting each other's changes.

## 1. Why Individual Thread-Safe Calls Are Not Enough

Suppose the initial balance is 100. Two threads deposit 10 and 20 concurrently. Both execute three steps:

1. Read balance.
2. Add the deposit amount.
3. Write the new balance.

An execution schedule can unfold like this:

```text
Thread A                     Thread B
--------                     --------
read balance = 100
                             read balance = 100
calculate 110
                             calculate 120
write balance = 110
                             write balance = 120
```

The final result is 120, whereas the correct balance should be 130. Neither write operation was necessarily corrupted; the bug lies in the fact that the entire business operation was not executed as a single unit.

### 1.1. Read-Modify-Write Is a Compound Operation

A read-modify-write operation consists of multiple dependent steps. The value written must be computed from the latest state at the moment the operation gains permission to update.

Other examples:

- Withdrawing money must check the balance and update the balance inside the same synchronized region.
- Reserving inventory must check the remaining quantity and decrement it in the same transaction.
- Incrementing a sequence must read the current sequence, issue the new number, and store the next record as one unit.
- Updating an index must stay synchronized with changes to the data the index represents.

If only the `write` statement is locked, threads can still read the same stale state before writing sequentially. The lock must span reading, checking, computing, and writing.

### 1.2. Business Invariants Define the Lock Scope

Start by asking: which values must always remain consistent with one another? If balance, sequence, and transaction list together describe an account, updates altering those fields must be protected as a single unit.

Example invariants:

- Balance is non-negative.
- Each transaction ID is applied at most once.
- Journal sequence increases monotonically.
- Debit and credit totals in a transaction balance out.
- The index only points to committed records.

The lock scope must cover all data needed to check and maintain these invariants.

## 2. The Critical Section Must Cover the Entire Business Operation

A critical section is a block of code that only one thread may execute at a time for the same protected resource. For a read-modify-write operation on an object, the basic sequence is:

```text
Acquire lock
    Read current state
    Validate business rules
    Calculate next state
    Persist next state
    Publish next in-memory state
Release lock
```

The lock is acquired before reading. If the lock is acquired after reading, two threads can still take the same stale snapshot and sequentially write two different results.

Locks only need to serialize potentially conflicting operations. If two accounts are completely independent, separate locks allow them to be updated in parallel. If a transfer transaction moves funds between two accounts, both must be locked in a consistent order to avoid deadlocks.

## 3. Using `synchronized` to Protect Compound Operations

Java can use `synchronized` on a method or a block. When a thread enters a `synchronized` region associated with the same monitor, other threads must wait until that monitor is released.

Example of an account object holding in-memory state and persisting snapshots to a repository:

```java
import java.io.IOException;

final class AccountService {
    private final Object stateLock = new Object();
    private final AccountRepository repository;
    private AccountState current;

    AccountService(AccountRepository repository, AccountState initial) {
        this.repository = repository;
        this.current = initial;
    }

    public AccountState deposit(long amountMinor) throws IOException {
        synchronized (stateLock) {
            if (amountMinor <= 0) {
                throw new IllegalArgumentException("Amount must be positive");
            }

            AccountState next = current.withBalance(
                    Math.addExact(current.balanceMinor(), amountMinor));

            repository.saveAtomically(next);
            current = next;
            return next;
        }
    }

    public AccountState readCurrent() {
        synchronized (stateLock) {
            return current;
        }
    }
}
```

`deposit` executes under the same private monitor as `readCurrent`. Another thread cannot interleave between reading `current`, computing `next`, writing the snapshot, and updating `current`. A private monitor also prevents callers from accidentally locking on the service object from outside.

The example assumes `AccountState` is immutable and `saveAtomically` returns normally only after the commit protocol succeeds. If the repository can throw an error after on-disk state was published while durability remains uncertain, the service must mark the state as needing recovery instead of continuing to serve updates from the stale cache.

### 3.1. `synchronized` on Methods and Blocks

The following two forms use the monitor of the current object:

```java
public synchronized void update() {
    // critical section
}
```

Equivalent in lock scope to:

```java
public void update() {
    synchronized (this) {
        // critical section
    }
}
```

A block lets you place work that does not require locking outside. For example, request syntax validation can run before acquiring the lock if validation does not depend on mutable state. However, balance or sequence checks must stay inside the locked region because they depend on the current state.

### 3.2. Do Not Lock on Public Objects

Avoid `synchronized (this)` if the service object is widely shared and external callers might synchronize on it themselves. Avoid locking on `String`, boxed primitives, or objects shared from elsewhere; those objects can be locked unexpectedly.

A private monitor can be used instead:

```java
private final Object stateLock = new Object();

public AccountState deposit(long amountMinor) throws IOException {
    synchronized (stateLock) {
        // read, validate, calculate, persist, publish
    }
}
```

The monitor must remain stable throughout the resource's lifecycle. Do not reassign `stateLock` after threads have started using it.

## 4. Using `ReentrantLock` When More Explicit Lock Control Is Needed

`ReentrantLock` belongs to `java.util.concurrent.locks`. It provides operations such as `lock`, `lockInterruptibly`, `tryLock`, a fairness option, and `Condition`.

Example:

```java
import java.io.IOException;
import java.util.concurrent.locks.ReentrantLock;

final class LockedAccountService {
    private final ReentrantLock lock = new ReentrantLock();
    private final AccountRepository repository;
    private AccountState current;

    LockedAccountService(AccountRepository repository, AccountState initial) {
        this.repository = repository;
        this.current = initial;
    }

    public AccountState deposit(long amountMinor) throws IOException {
        lock.lock();
        try {
            if (amountMinor <= 0) {
                throw new IllegalArgumentException("Amount must be positive");
            }

            AccountState next = current.withBalance(
                    Math.addExact(current.balanceMinor(), amountMinor));

            repository.saveAtomically(next);
            current = next;
            return next;
        } finally {
            lock.unlock();
        }
    }
}
```

`unlock()` must be inside `finally`. If serialization, file writing, or business validation throws an exception, the lock is still released. Forgetting `unlock()` can cause all subsequent threads to wait indefinitely.

### 4.1. `lock` and `lockInterruptibly`

- `lock()` waits until the lock is acquired; an interrupted thread keeps waiting and its interrupt status is preserved according to the method's contract.
- `lockInterruptibly()` allows waiting for the lock to be aborted by an interrupt and throws `InterruptedException`.
- `tryLock()` attempts to acquire the lock immediately and returns `false` if unavailable.
- `tryLock(timeout, unit)` waits up to a bounded duration and can be interrupted.

If a task is cancellable, `lockInterruptibly` or `tryLock` with a timeout may be appropriate. When catching `InterruptedException`, usually restore the interrupt flag if not propagating the exception:

```java
try {
    lock.lockInterruptibly();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    throw new IOException("Interrupted while waiting for account lock",
            interrupted);
}
```

Never call `tryLock()` and proceed with the update when it returns `false`. If the lock cannot be acquired, return a busy status, enqueue the request, or retry according to business policy.

### 4.2. Fair Locks

`new ReentrantLock(true)` requests an approximately FIFO fairness policy among waiting threads. Fairness can reduce the risk of a thread waiting too long, though it usually reduces throughput. A fair lock also does not guarantee business ordering among requests arriving from multiple machines or processes.

Choose fairness based on latency requirements and actual measurements; do not enable it merely because the name sounds safer.

## 5. Locks Must Be Shared by All Update Paths to the Same Resource

A common mistake is each service or repository creating its own lock:

```java
final class AccountWriterA {
    private final Object lock = new Object();
}

final class AccountWriterB {
    private final Object lock = new Object();
}
```

The two locks above are two different monitors. Even when protecting the same file `account-42.dat`, they do not prevent A and B from writing concurrently.

Every update path to the same resource must share one locking mechanism within the JVM. Common options:

- A single singleton service owning the repository and lock.
- A shared lock registry mapping storage IDs to locks.
- A fixed number of lock stripes mapping multiple IDs onto preallocated locks.
- A single-writer executor receiving all write commands and processing them sequentially.

### 5.1. Per-Resource Locking

If the system has many independent accounts, a global lock serializes all updates even when they do not conflict. Locking per storage ID lets different accounts proceed in parallel.

Conceptual example:

```java
private final ConcurrentHashMap<String, ReentrantLock> locks =
        new ConcurrentHashMap<>();

private ReentrantLock lockFor(String accountId) {
    return locks.computeIfAbsent(accountId, ignored -> new ReentrantLock());
}
```

All operations on the same `accountId` then fetch the lock from this registry. The lock must be acquired before loading state and held until after commit.

The simple registry above can grow without bound when the ID count is large. Do not arbitrarily remove a lock from the map right after `unlock()`: another thread might already hold a reference to the old lock while a third thread creates a new lock for the same ID. Then two locks exist simultaneously and no longer protect the same resource.

If the ID set is large, fixed-size lock striping can be used:

```java
private final ReentrantLock[] stripes;

LockTable(int stripeCount) {
    if (stripeCount <= 0) {
        throw new IllegalArgumentException("stripeCount must be positive");
    }
    this.stripes = new ReentrantLock[stripeCount];
    for (int i = 0; i < stripeCount; i++) {
        this.stripes[i] = new ReentrantLock();
    }
}

private ReentrantLock lockFor(String id) {
    int index = Math.floorMod(id.hashCode(), stripes.length);
    return stripes[index];
}
```

Multiple IDs may share a stripe and occasionally block each other unnecessarily, but the lock count is bounded and identical IDs always map to the same lock within the same configuration. All array elements must be initialized before use, and the stripe count/mapping must stay stable for the lifetime of the process.

### 5.2. Lock by Instance or by File?

Per-instance locking is only correct when a single instance manages that resource. If the same path is opened by two repository instances, each instance having its own lock will not synchronize with the other.

Choose a canonical lock identifier, typically a storage ID or a path normalized under one consistent rule. If two aliases can point to the same file, map them to the same resource key before acquiring the lock.

## 6. Locking Read, Validation, Computation, and Write Together

The following example is still wrong even though the write part is locked:

```java
AccountState current = repository.load();
AccountState next = current.withBalance(current.balanceMinor() + amount);

synchronized (stateLock) {
    repository.saveAtomically(next);
}
```

Two threads can load `current` before either enters the monitor. Writes are then serialized, yet both still write results based on the same stale state.

The entire sequence must be moved inside the critical section:

```java
synchronized (stateLock) {
    AccountState current = repository.load();
    validate(current, command);
    AccountState next = apply(current, command);
    repository.saveAtomically(next);
}
```

If `current` is already cached in memory, reading the cache must also stay inside the locked region, or else use a versioned immutable snapshot design with an appropriate atomic update mechanism.

## 7. Keeping In-Memory State and File State Consistent

When a service both keeps an in-RAM cache and stores snapshots on disk, update ordering is critical.

### 7.1. Compute New State Without Mutating the Current State

Prefer immutable objects to compute `next`:

```java
AccountState next = current.withBalance(newBalance);
```

Do not mutate an object currently being read by other threads before persistence succeeds. If the write fails, the cache may have transitioned to the new state while the disk still holds the old state.

### 7.2. Persist First, Publish Cache Afterward

A common sequence:

1. Hold the lock.
2. Read the current state.
3. Validate preconditions and construct `next`.
4. Write `next` via the repository's durable/atomic protocol.
5. Assign `current = next` only after the repository confirms commit.
6. Release the lock.

Readers using the same lock will not observe intermediate state. If readers only read an immutable reference via `volatile`, they may see either the old or new version; both are consistent, provided the object is never mutated after publication.

### 7.3. When the Write Outcome Is Uncertain

Some failures appear after the operation has already modified storage—for example, a move occurred but the directory metadata sync step failed, or `force` returned an error after bytes were written. In such cases, you cannot always assume on-disk data is still the old version.

Do not continue handling subsequent requests using the old cache as if nothing happened. Mark the store as needing recovery, block new writes, re-read the manifest/journal/checksums to determine whether the commit occurred, and resynchronize the cache. A stable transaction ID lets the caller retry without applying business logic twice.

## 8. Why `volatile` and `AtomicLong` Do Not Replace Business Locks

`volatile` guarantees visibility of written values across threads and enforces happens-before rules, but it does not turn multiple operations into a single atomic unit.

When a thread releases a monitor by exiting a `synchronized` block, prior operations are published to a subsequent thread that acquires the same monitor. `ReentrantLock` provides the corresponding memory synchronization relationship between `unlock()` and the next successful `lock()` on the same lock. This relationship guarantees in-memory visibility; it does not flush data to disk.

Example:

```java
private volatile long balance;

void deposit(long amount) {
    balance = balance + amount;
}
```

The `balance + amount` expression consists of a read, addition, and write. Two threads can still read the same value and overwrite each other.

`AtomicLong.addAndGet` performs an atomic numeric update on that single variable:

```java
long updated = balance.addAndGet(amount);
```

However, it does not automatically synchronize a transaction spanning multiple fields such as balance, sequence, transaction ID, and journal. When these fields must be saved together, a critical section or a full transaction/versioning algorithm is required.

### 8.1. `ConcurrentHashMap` Also Has Limited Scope

`ConcurrentHashMap` protects map operations and provides methods like `compute` for a single key. It does not automatically create a transaction across the map, journal files, and snapshots.

Do not put slow I/O or non-idempotent side effects inside a `compute` function just to leverage map atomicity. Use a lock/transaction service that explicitly manages both in-memory state and on-disk commits.

### 8.2. CAS and Optimistic Updates

For purely in-memory state, `AtomicReference.compareAndSet` can attempt to swap an immutable versioned snapshot. If CAS fails, re-read and recompute.

However, if the operation writes to files, do not perform side effects before CAS and repeat the whole operation when CAS fails; that can write duplicates. To use optimistic concurrency with persistence, you need a commit protocol with an expected version, a transaction ID, and a way to determine the outcome after errors. For many file-based applications, explicit locking around the entire read-modify-write is easier to verify.

## 9. Transferring Between Two Accounts: Locking Multiple Resources

A transfer transaction must update both source and target accounts. Locking each account individually without a fixed order can cause deadlocks:

```text
Thread A: lock account-1, wait for account-2
Thread B: lock account-2, wait for account-1
```

The standard solution is to sort resource IDs and acquire locks in the same order across every code path:

```java
String firstId = sourceId.compareTo(targetId) <= 0
        ? sourceId : targetId;
String secondId = sourceId.compareTo(targetId) <= 0
        ? targetId : sourceId;

ReentrantLock first = lockFor(firstId);
ReentrantLock second = lockFor(secondId);

first.lock();
try {
    boolean secondAcquired = second != first;
    if (secondAcquired) {
        second.lock();
    }
    try {
        // Read both states, validate, compute, and commit the transaction.
    } finally {
        if (secondAcquired) {
            second.unlock();
        }
    }
} finally {
    first.unlock();
}
```

If both IDs are identical, acquire the lock only once. In real systems, committing across two accounts also requires a persistence protocol ensuring a crash cannot debit one without crediting the other. In-JVM locks only prevent other threads from interleaving; they do not turn two files into a durable transaction. A shared transaction journal, intent/commit records, or manifest generations may be needed to recover both sides.

## 10. Do Not Hold Locks During Unnecessary Operations

Overly broad locks reduce throughput and can cause deadlocks. Conversely, narrowing a lock by moving a state-dependent step outside breaks correctness.

Perform before acquiring the lock if independent of current state:

- Checking request format.
- Validating signatures or tokens independent of account state.
- Parsing payloads and enforcing size limits.
- Preparing immutable data that does not alter business outcomes.

Must execute inside the lock if dependent on the state being updated:

- Reading current balance/version/sequence.
- Checking remaining balance or quota.
- Checking whether a transaction ID has already been applied.
- Computing the new state.
- Committing the related journal/snapshot/index.
- Publishing the new cache and version.

Do not make HTTP calls, send emails, or invoke arbitrary callbacks inside a critical section. External operations can be slow, call back into the service, or fail independently. Commit state first, then emit events/outbox entries under an appropriate protocol.

With file persistence, I/O stays inside the critical section when needed to protect the read-modify-write sequence. To reduce lock hold time, serialize state-independent parts beforehand, use per-key locks, partitions, or a single-writer queue. Never remove the commit step from synchronization merely to shorten lock duration.

## 11. Boundary Between In-JVM Locks and Inter-Process Locks

`synchronized` and `ReentrantLock` only coordinate threads sharing the same lock object in a single JVM. If two Java processes open the same data directory, each process has its own locks and cannot see the other's locks.

For multiple processes, `FileLock` or another inter-process locking mechanism may be needed. Yet `FileLock` does not replace in-JVM locks:

| Mechanism | Scope | Role |
|---|---|---|
| `synchronized` | Threads in the same monitor/JVM | Protects shared code regions or state. |
| `ReentrantLock` | Threads sharing the same lock instance/JVM | Supports timeouts, interruptibility, fairness, and `Condition`. |
| `FileLock` | Cross-process coordination per provider/filesystem | Locks a file or file region for processes obeying the same protocol. |

Within the same JVM, overlapping `FileLock` requests can throw `OverlappingFileLockException` rather than waiting like an inter-thread mutex. Thus, a common pattern when multiple threads and multiple processes exist is:

1. Acquire the in-JVM lock by storage ID.
2. Acquire `FileLock` on a stable lock file.
3. Execute read-modify-write and commit.
4. Release `FileLock`.
5. Release the in-JVM lock.

All processes must acquire locks in the same order to prevent deadlocks. The lock file must have a stable path; do not delete and recreate it while another process may hold the lock. `FileLock` is often advisory, so all writers must follow the protocol. Network filesystems can have different semantics; test on the deployment environment.

## 12. Deadlocks, Reentrancy, and Lock Ordering

Deadlocks happen when threads hold resources needed by other threads and wait indefinitely. Common causes:

- Acquiring multiple locks in different orders across code paths.
- Calling another service while holding a lock, where that service acquires locks in reverse order.
- Waiting on a `Future` or callback that requires the lock currently held.
- Holding a lock during I/O or network calls without timeouts.

Mitigations:

1. Define a global lock order by resource ID or resource type.
2. Keep critical sections as small as possible while still covering the full business operation.
3. Avoid calling uncontrolled code inside a lock.
4. Use timeouts/`tryLock` when business logic allows returning a busy status.
5. Record wait times and hold times to detect contention.

`ReentrantLock` allows a thread holding a lock to reacquire the same lock without self-deadlocking, yet reentrancy does not fix wrong acquisition order across multiple resources. Every successful `lock()` must have a matching `unlock()`.

## 13. Testing Concurrent Read-Modify-Write

Sequential tests cannot detect lost updates. Controlled contention must be created and the final result verified.

Conceptual example: initialize balance to 0, launch multiple workers, each depositing 1 unit N times. The expected result equals the total number of deposits:

```java
int workers = 8;
int depositsPerWorker = 1_000;
long expected = (long) workers * depositsPerWorker;
```

Tests should use `CountDownLatch` or a barrier so workers start nearly simultaneously, wait for all futures to complete, and then read back the committed state. Do not use `Thread.sleep` to try triggering race conditions because outcomes depend on the scheduler.

Scenarios to test:

| Scenario | Result to verify |
|---|---|
| Multiple threads update the same account | No lost updates; sequence and balance are accurate. |
| Multiple threads update different accounts | Can run in parallel without using the wrong lock. |
| Two service instances in the same JVM write the same ID | Share one lock registry or one repository owner. |
| Exception during serialization/write | Lock is always released; cache does not publish uncommitted state. |
| Error after publish point but before durability confirmation | Store enters recovery-required state; does not continue with stale cache. |
| Bidirectional transfers between two accounts | No deadlock; total balance invariant holds. |
| Thread interrupted while waiting for lock | Cancellation behavior and interrupt status match contract. |
| Multiple processes updating concurrently | Separate tests for `FileLock` and actual target provider. |

Beyond load tests, perform fault injection at key points: after read, after validation, after computation, mid-write, after force, and after publish. Test restart/recovery to verify on-disk state and cache state after failure.

## 14. Common Design Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Locking only the write call | Threads can still read the same stale state. | Lock from before read until after commit. |
| Reading before acquiring the lock | Snapshot may already be stale when writing begins. | Read the latest state inside the critical section. |
| Each repository instance has its own lock | Two instances in the same JVM do not coordinate. | Use a shared owner/lock registry per resource. |
| Using `volatile` for addition | Read-modify-write still has a race. | Use a lock or atomic operation covering the full invariant. |
| Using `AtomicLong` for multi-field transactions | Only one variable is updated atomically. | Protect the entire state transition with a lock/transaction. |
| Updating cache before persisting | Write failure causes RAM and disk to diverge. | Compute immutable `next`, persist, then publish. |
| Releasing lock before force/commit | Subsequent thread can read non-durable state. | Hold the lock until commit is confirmed. |
| Making network calls inside a lock | Holds lock too long; risks deadlocks and timeouts. | Separate side effects from the critical section. |
| Using `FileLock` as a thread mutex | Overlapping locks in the JVM can throw exceptions. | Combine JVM locks and `FileLock` in a consistent order. |
| Removing lock registry entry right after unlock | Another thread may hold the old lock while a new entry is created. | Use a lifecycle-managed registry or lock striping. |

## 15. Checklist for Designing a Read-Modify-Write Unit

- [ ] Identify all fields and invariants that must be updated together.
- [ ] Acquire the lock before reading the current state.
- [ ] Keep state-dependent validation, computation, and writing inside the same critical section.
- [ ] All code paths updating the same resource share one lock within the JVM.
- [ ] Appropriate lock granularity: per-resource/partition or single writer.
- [ ] Every `lock()` is paired with `unlock()` inside `finally`.
- [ ] Multiple locks are acquired in a fixed order.
- [ ] No network calls or uncontrolled callbacks inside the critical section.
- [ ] New state is computed separately; cache is published only after successful commit.
- [ ] Errors with indeterminate outcomes trigger recovery rather than continuing with stale state.
- [ ] Distinguish in-JVM locks from inter-process `FileLock`.
- [ ] Multi-process readers/writers adhere to the same locking and commit protocol.
- [ ] Include transaction ID/version/sequence to prevent duplicate updates and detect stale state.
- [ ] Test multi-threading, multi-instance, exceptions, and crash recovery.

## Conclusion

Synchronizing read-modify-write operations means treating the entire process of reading state, checking invariants, computing results, and committing as one business unit. Locking only the write portion is insufficient because threads can still compute from stale state. Acquire the lock before reading and release it after committing; choose `synchronized`, `ReentrantLock`, a per-resource lock registry, or a single writer depending on your load model.

With file persistence, compute new state without mutating the current cache, write under a safe protocol, and only then publish in-memory state. `volatile`, `AtomicLong`, and `ConcurrentHashMap` are useful within their own scopes but do not by themselves create multi-field transactions or on-disk commits. Finally, in-JVM locks only protect threads within the same process; if multiple processes exist, add `FileLock` or an inter-process mechanism alongside a consistent recovery protocol. When these boundaries are clear, the system avoids lost updates, preserves invariants, and maintains consistent state under concurrent requests.
