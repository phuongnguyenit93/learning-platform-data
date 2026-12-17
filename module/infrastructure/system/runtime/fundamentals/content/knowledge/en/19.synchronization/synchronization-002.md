# Mutexes, Reentrant Locks, and Read-Write Locks

When multiple execution units access mutable data concurrently, their operations can interleave and produce inconsistent state. A synchronization mechanism must restrict how units enter shared operation regions. A **mutex** provides exclusive access to a single owner at a time. A **recursive mutex** (reentrant lock) allows the current owner to reacquire the same lock under nested counting rules. A **reader-writer lock** allows multiple readers concurrent access, while writers require exclusive access.

All three mechanisms coordinate access to shared resources, yet they carry different contracts and trade-offs. Choosing the wrong lock type can cause deadlocks, starvation, reduced parallelism, or lifetime and visibility bugs. Choosing well begins with the data's invariants, access patterns, and how execution units coordinate.

Within the **RUNTIME_FUNDAMENTALS** module, this material explains the runtime of programs and software in general, independent of any specific programming language. Mutexes, recursive mutexes, and reader-writer locks are standard synchronization concepts at the runtime, operating system, and library layers; API names, fairness policies, and behavioral details depend on the platform.

## 1. Why Are Locks Needed?

### 1.1. Concurrent Access Can Corrupt Shared State

Suppose multiple threads update a counter concurrently:

~~~text
Thread A                         Thread B
--------                         --------
read count = 10
                                 read count = 10
compute 10 + 1
                                 compute 10 + 1
write count = 11
                                 write count = 11
~~~

Two increments happened, yet the final result is 11 instead of 12. This is a lost update: the read-add-write operation was not performed as an atomic unit.

The issue is not limited to counters. Many data structures have invariants spanning multiple fields. If one thread updates half the state while another thread reads or updates the rest, the structure can temporarily or permanently enter an invalid state.

### 1.2. Critical Section

A **critical section** is an operational region accessing shared state that the program must protect against conflicting accesses.

~~~text
Thread A:
  lock(M)
  ┌────────────────────────────────┐
  │ read and update shared state   │
  │                                │
  └────────────────────────────────┘
  unlock(M)

Thread B must wait for M before entering
a critical section protected by the same M.
~~~

A lock does not automatically make an algorithm correct. It merely provides a coordination rule. The programmer must still determine which region needs protection, which data falls under the lock's scope, and which exit paths must release the lock.

### 1.3. Mutual Exclusion

**Mutual exclusion** means that at most one execution unit can enter a region protected by the same mutex at a time. If Thread A holds the mutex, Thread B attempting to acquire that mutex must wait or receive a failure result depending on the operation used.

Exclusion applies only among parties following the same locking protocol. If a code path accesses data without acquiring the mutex, the mutex cannot block that path on its own.

## 2. What Is a Mutex?

### 2.1. Definition

A **mutex** (mutual exclusion lock) is a synchronization primitive that protects a resource or critical section via exclusive ownership. Typically, a thread that acquires the lock becomes its owner; other threads cannot acquire the same mutex until the owner releases it.

Conceptual operations:

- **lock/acquire:** requests the mutex; may wait until acquired.
- **try-lock:** attempts to acquire the mutex and returns immediately if busy.
- **unlock/release:** the owner releases the mutex so another unit can acquire it.

Function names and error results vary across APIs, but the ownership contract must be clearly understood.

### 2.2. Lock Lifecycle

~~~text
Mutex is free
      │
      │ Thread A locks successfully
      ▼
Mutex owned by A
      │
      ├── Thread B lock: must wait or try-lock fails
      │
      │ Thread A unlocks
      ▼
Mutex returns to acquirable state
      │
      ▼
Thread B or another unit acquires the lock
~~~

A mutex typically has its own lifecycle: initialization, usage, and destruction once it is certain no thread holds or waits on it. Destroying an in-use mutex can violate the API contract.

### 2.3. Mutex Ownership

Many standard mutexes enforce the rule that only the thread that acquired the lock may release it. Having another thread call unlock may be invalid behavior, return an error, or exhibit API-dependent behavior.

Ownership helps clarify:

- Who is responsible for releasing the lock?
- Which code path currently holds the lock?
- Can the lock be handed off across threads?
- How is the mutex handled if a thread terminates abnormally?

Never assume every mutex permits unlocking from a different thread. If you need an unowned wake-up or signaling mechanism, choose a primitive with matching semantics such as a semaphore or event instead of misusing a mutex.

### 2.4. Blocking and Try-Lock

A lock operation may block the thread until the mutex becomes available. This avoids CPU-burning spinning, though it can make the thread wait longer.

Try-lock returns immediately:

~~~text
if try_lock(M) succeeds:
    execute critical section
    unlock(M)
else:
    do alternative work or retry later
~~~

Try-lock is useful when an alternative action exists while the lock is busy. However, a tight retry loop without backoff still creates busy waiting and high contention.

### 2.5. Mutexes and Visibility

A mutex does more than prevent two threads from entering a critical section simultaneously. Under a memory model, lock/unlock operations typically establish synchronization relationships: writes performed before the owner releases the lock become visible to the next thread after it acquires the same mutex.

This is why locks can protect both data integrity and update visibility. However, this guarantee holds only when parties use the same mutex and obey the synchronization contract.

## 3. Using Mutexes Properly

### 3.1. Protect the Entire Invariant

Suppose an account has two fields:

~~~text
balance
transaction_count
~~~

A transaction must update both fields together under the same rule. If you lock only while updating `balance` without protecting `transaction_count`, another thread can observe the two fields out of sync.

The lock region must enclose the entire operation required to maintain the invariant, while avoiding extending into work that does not access shared state.

### 3.2. Release the Lock on Every Exit Path

If a function has multiple return branches or can raise errors, every exit path from the critical section must ensure the mutex is released exactly once.

~~~text
lock(M)

try:
    check_condition()
    if invalid:
        return_error
    update_state()
finally:
    unlock(M)
~~~

This is pseudocode expressing intent. In a concrete runtime, use scope guards, `finally`, `defer`, or scoped lock management to reduce the risk of forgetting to unlock on returns, exceptions, or cancellations.

### 3.3. Do Not Hold Locks During Long Work or External Waits

Holding a mutex during network calls, disk reads, user waits, or slow operations can block other threads for a long time. When possible:

1. Acquire the lock to read or copy needed state.
2. Release the lock.
3. Perform I/O or long computations on the private copy/structure.
4. Reacquire the lock to validate conditions and publish results.

Because the lock is released between steps, shared state may have changed. Therefore, verify versions, predicates, or validity conditions before writing results back.

### 3.4. Keep Critical Sections Small Yet Sufficient

A critical section that is too broad reduces parallelism and increases wait times. One that is too narrow may fail to protect invariants or allow dependent steps to interleave.

Identify the invariant first, then lock the exact scope of operations needed to maintain that invariant. Do not optimize solely by minimizing the number of lines inside the lock.

## 4. Recursive Mutexes and Reentrant Locks

### 4.1. The Nested Call Problem

Some programs have a high-level function calling a low-level function, where both need to protect the same state. If the high-level function acquires a mutex and calls the low-level function, and the low-level function tries to lock the very same mutex, a standard non-reentrant mutex can cause the thread to wait on itself.

~~~text
high_level_fn():
    lock(M)
    call low_level_fn()
    unlock(M)

low_level_fn():
    lock(M)       // same thread, same mutex
    ...
    unlock(M)
~~~

With a non-reentrant mutex, the second lock attempt can deadlock because the thread holding the lock is waiting on a lock it already owns.

### 4.2. What Is a Recursive Mutex?

A **recursive mutex** (also called a reentrant mutex in some documentation) allows the current owner to acquire the same mutex multiple times. The runtime tracks the owner and the nested acquisition count (*recursion count*).

- First lock: the thread becomes owner, count increases to 1.
- Subsequent locks by the same owner: count increments further.
- Each unlock: count decrements by one.
- Only when count reaches 0 is the mutex actually released for other owners.

~~~text
Thread A:
  lock(M)       count = 1
    helper fn:
      lock(M)   count = 2
      unlock(M) count = 1
  unlock(M)     count = 0, mutex is released
~~~

Other threads still must wait until the current owner balances all locks with matching unlocks.

### 4.3. What Does a Recursive Mutex Solve?

It avoids self-deadlock in certain nested call chains that need the same mutex. It can be helpful when:

- A public API locks state and then calls a helper that also has a self-locking contract.
- A callback is invoked synchronously while the caller holds the same mutex.
- An object design has multiple nested methods sharing a lock and splitting the locking contract is difficult.

However, a recursive mutex only solves the same owner reacquiring the lock. It does not automatically fix callback design, dependencies, or invoking external code while holding a lock.

### 4.4. A Recursive Mutex Is Not Recursive Data Locking

The term "recursive" refers to the owner being able to acquire the lock repeatedly—not that data is processed recursively or that multiple threads can enter simultaneously.

At any moment, the mutex still has only one owner. Other threads remain excluded until the recursion count returns to zero.

### 4.5. Risks of Using Recursive Mutexes

- **Obscures call structure:** hard to see which functions require the lock and at what layer.
- **Harder lock/unlock balancing:** every nested lock must have an exact matching unlock.
- **Extended lock duration:** an outer function may hold the lock longer than expected since inner functions only decrement the recursion count.
- **Unexpected reentrancy:** callbacks or hooks can re-enter the object while state is half-updated.
- **Does not solve multi-mutex deadlocks:** two threads can still acquire locks in opposite orders.

A recursive mutex may get nested call paths working quickly, but it can hide the fact that an API relies on a lock held by an outer call layer.

### 4.6. When to Consider a Non-Reentrant Design

If you control the API, a clearer design is often:

- Public functions acquire the lock once.
- Internal helpers do not acquire the same lock and explicitly document that the caller must already hold it.
- Separate locked/unlocked function variants using an easily verifiable convention.
- Avoid invoking arbitrary callbacks while state is mid-update.

This makes ownership and lock scope easier to read. Recursive mutexes still have valid uses, but should be an intentional choice when nested contracts genuinely require them.

## 5. Reader-Writer Locks

### 5.1. Core Idea

A **reader-writer lock** (RW lock) distinguishes two access modes:

- **Read/shared lock:** multiple readers can hold the lock concurrently to read data.
- **Write/exclusive lock:** only one writer can hold the lock, with no other conflicting readers or writers.

The goal is to increase parallelism when workloads have many reads and few writes.

~~~text
Multiple readers:
Reader A ──┐
Reader B ──┼──► [ Shared read lock ] ───► Data
Reader C ──┘

Writer:
Writer D ─────► [ Exclusive write lock ] ───► Data
                Waits for conflicting readers/writers
~~~

### 5.2. Compatibility Rules

An RW lock typically follows a compatibility matrix:

| Current Holder | New Read Request | New Write Request |
|---|---|---|
| None | Can be granted | Can be granted |
| One or more readers | Can be granted depending on policy | Must wait |
| One writer | Must wait | Must wait |

Whether new readers may enter while a writer is waiting depends on the implementation. This is an important detail because it affects fairness and starvation.

### 5.3. A Read Lock Does Not Mean Data Is Permanently Immutable

While holding a read lock, a reader is guaranteed by contract that no writer can simultaneously modify the protected data. Once the read lock is released, however, the data may change. If a reader retains pointers or references beyond the locked region, lifetime and consistency must be guaranteed separately.

### 5.4. Write Locks Require Exclusive Access

A writer requires exclusive access because it can mutate structures or data. While a writer holds the lock, new readers and other writers must normally wait.

If writes are very short and reader concurrency is high, an RW lock can reduce contention among readers. If writers are frequent or write durations are long, readers may wait extensively and benefits diminish.

## 6. Reader Preference, Writer Preference, and Fairness Policies

### 6.1. Reader Preference

Some RW locks favor readers: if readers currently hold the lock, newly arriving readers can continue entering even while a writer is waiting.

The upside is high read throughput under continuous reader arrivals. The risk is **writer starvation** if there is never a gap allowing the writer to acquire the lock.

### 6.2. Writer Preference

Some RW locks favor writers: once a writer is waiting, new readers are blocked so existing readers can finish, giving the writer a chance to acquire the lock.

This reduces writer starvation risk, though new readers may wait longer if writers arrive continuously. Exact behavior may be writer-preference, phase-fair, or another variant.

### 6.3. Fair or FIFO Policy

An RW lock may try to serve waiters in arrival order or in alternating phases to balance readers and writers. However, "fair" has no single universal implementation definition; always read the API contract.

| Policy | Priority | Primary Risk |
|---|---|---|
| Reader preference | Maximizes continuous read opportunities | Writer starvation |
| Writer preference | Gives waiting writers forward progress | Reader starvation or elevated read latency |
| FIFO/fair | Balances by order or phase | Can reduce throughput by limiting flexible reader batching |
| No fairness guarantee | Optimized for certain workloads | Unpredictable long tail wait times |

### 6.4. Choosing by Workload

An RW lock can be beneficial when:

- Reads significantly outnumber writes.
- Read sections are long enough that concurrency gains outweigh reader tracking overhead.
- Readers do not hold locks for excessive durations.
- Writers still receive service meeting system requirements.

If read operations are very brief, a plain mutex may be faster because an RW lock must track reader counts, writer status, and wait queues. Benchmark on realistic workloads rather than picking an RW lock solely due to a high read ratio.

## 7. Upgrading and Downgrading Read-Write Locks

### 7.1. Upgrading from Read to Write

A reader may discover it needs to update data and attempt to transition from a read lock to a write lock. This is non-trivial because multiple readers might simultaneously attempt to upgrade.

If multiple readers hold read locks and all wait to upgrade to a write lock, none releases its read lock so a writer can gain exclusive access. Depending on the API, upgrades may be unsupported, require releasing the read lock first, or use a dedicated upgradeable-read mode.

~~~text
Reader A holds read lock ── wants upgrade
Reader B holds read lock ── wants upgrade

Each waits for the other to release read
        │
        ▼
Can deadlock if the API lacks a safe upgrade protocol
~~~

### 7.2. Upgradeable Read Lock

Some systems provide an *upgradeable read* mode that limits how many units may hold that mode. It allows one party to read while retaining the right to upgrade per the API's protocol.

This mode can still cause long waits and should not be assumed supported across all RW locks.

### 7.3. Downgrading from Write to Read

A writer may wish to finish updating while continuing to read the newly written state. Some APIs allow downgrading from a write lock to a read lock atomically or via a defined protocol.

If you must unlock the write lock and then acquire a read lock separately, another writer could slip in between and alter the data. The first thread would then no longer be guaranteed to read the exact version it just wrote.

### 7.4. Safety Rules

- Check whether the API supports upgrade/downgrade.
- Do not build your own upgrade by holding a read lock and waiting for a write lock unless the contract permits it.
- If you must release the read lock before acquiring the write lock, recheck the predicate after acquiring the write lock.
- Use a separate mutex or atomic protocol if check-and-update requires logical atomicity.
- Clearly track the current lock state and mode to avoid unlocking in the wrong mode.

## 8. Deadlocks and Lock Acquisition Ordering

### 8.1. What Is a Deadlock?

**Deadlock** occurs when execution units wait on one another in a cycle such that no unit can proceed to release its held resources.

Two-mutex example:

~~~text
Thread A                         Thread B
--------                         --------
lock(M1)                         lock(M2)
lock(M2)                         lock(M1)
wait for M2                      wait for M1
~~~

A holds M1 and waits for M2; B holds M2 and waits for M1. Neither can continue.

### 8.2. Lock Ordering

One prevention technique is defining a global acquisition order when taking multiple locks. For instance, always acquire M1 before M2:

~~~text
Thread A: lock(M1) -> lock(M2)
Thread B: lock(M1) -> lock(M2)
~~~

When all code paths follow the same order, this type of inverted wait cycle is eliminated. In large systems, ordering can be assigned by hierarchy tier or stable resource ID.

### 8.3. Other Causes of Deadlock

- Holding a lock while waiting on I/O or a callback that may require that same lock.
- Calling external functions while holding a lock that call back into the object.
- Joining a thread that needs a mutex currently held by the joining thread.
- Holding a read lock and attempting an unsupported upgrade.
- Nesting locks in inconsistent orders.

### 8.4. Conditions Commonly Used to Analyze Deadlocks

Deadlocks can form when all four coexist:

1. **Mutual exclusion:** resources cannot be used exclusively by multiple units simultaneously.
2. **Hold and wait:** a unit holds a resource while waiting for another resource.
3. **No preemption:** resources cannot be forcibly reclaimed safely.
4. **Circular wait:** a waiting cycle exists among execution units.

Deadlock prevention usually aims to break at least one necessary condition, such as enforcing lock ordering, avoiding holding multiple locks, or using try-lock with rollback.

## 9. Mutex vs. Recursive Mutex vs. RW Lock: Comparison

| Criterion | Standard Mutex | Recursive Mutex | Reader-Writer Lock |
|---|---|---|---|
| Concurrent owners | One | One | Multiple readers or one writer |
| Nested acquisition by same owner | Typically disallowed | Allowed, tracked via recursion count | Mode/API dependent; upgrade not supported by default |
| Best suited for | Protecting state with reads/writes | Nested APIs requiring the same owner to reacquire | Read-heavy, write-light workloads |
| Typical risks | Deadlock on nested lock or forgotten unlock | Imbalanced recursion count, hidden lock nesting | Starvation, complex upgrade/downgrade |
| Management overhead | Usually simple | Tracks owner and lock count | Tracks readers, writers, and wait policies |

### 9.1. Not Every Synchronization Primitive Is a Mutex

| Primitive | Primary Purpose |
|---|---|
| Mutex | Mutual exclusion, usually with ownership |
| Semaphore | Counts permits/resources or signals; not necessarily tied to an owner |
| Condition variable | Puts threads to sleep until a predicate may change; usually paired with a mutex |
| Spinlock | Waits by repeatedly polling briefly; fits very short regions or specialized contexts |
| Reader-writer lock | Allows multiple readers or one writer by mode |
| Event/latch | Represents a state or event for other parties to wait on/observe |

Choose primitives according to required semantics. Do not use a mutex as a counter, and do not use a semaphore as a mutex if data ownership requires a specific owning thread.

## 10. Scoped Lock Management and Error Handling

### 10.1. Scope-Based Cleanup

A common bug is acquiring a lock and exiting a function via a return branch or exception without unlocking. Other threads may then wait forever.

Runtimes and libraries often provide scope-based lock management:

- RAII or lock guard: acquires the lock on guard creation, releases it when the guard leaves scope.
- Finally/defer: registers an unlock action guaranteed to run upon leaving the supported scope.
- Scoped lock: acquires one or more mutexes and releases them automatically with the guard object's lifetime.

Pseudocode:

~~~text
lock_guard guard(M)

perform_update()
return

On scope exit:
  guard automatically releases M
~~~

### 10.2. Do Not Arbitrarily Copy Ownership Guards

If a guard represents lock ownership, copying the guard could cause two objects to both think they are responsible for unlocking. Some APIs forbid copying and allow only moving; others use distinct types to manage ownership.

Follow the guard's contract and avoid building wrappers that break unique ownership.

### 10.3. Cancellation and Thread Termination

If a thread is cancelled or terminates abnormally while holding a mutex, lock state depends on the primitive and runtime policy. Standard mutexes may remain locked; some robust mutexes with owner-death support notify the next thread that the previous owner died and require state recovery.

Never assume the runtime automatically releases all mutexes when an owner terminates. For critical data, implement recovery procedures or avoid forced termination inside critical sections.

## 11. Robust Mutexes and Recovery After Owner Failure

Some environments offer **robust mutexes**. If an owner dies while holding the lock, the next acquisition may receive a special status indicating that data consistency is not guaranteed.

The recipient must:

1. Recognize that the previous owner terminated abnormally.
2. Inspect and restore data invariants.
3. Mark the state consistent per the API.
4. If recovery is impossible, transition the structure into a broken or unusable state.

A robust mutex does not repair data by itself. It only provides a signal giving the application a chance to recover. Not all mutexes are robust, and exact behavior depends on the OS/API.

## 12. Performance and Contention

### 12.1. Lock Contention

**Lock contention** occurs when multiple execution units attempt to acquire a busy lock simultaneously. As contention rises:

- Threads block and must later be woken up.
- Context switches and wake-ups incur overhead.
- CPU time is spent on synchronization rather than useful work.
- A long critical section can cause many threads to queue up.

### 12.2. Lock Granularity

- **Coarse-grained locking:** a single lock protects a large data region. Simple to reason about, but reduces parallelism.
- **Fine-grained locking:** many locks protect smaller regions. Can increase parallelism, but complicates lock ordering, ownership, and deadlock diagnosis.

Splitting locks too finely does not automatically improve speed. If threads frequently need multiple locks or update related data together, synchronization costs can increase.

### 12.3. When Is an RW Lock Slower Than a Mutex?

An RW lock must track reader/writer state and waiter policies. If read sections are very short, updating reader counters and synchronizing can cost more than a simple mutex.

RW locks can also delay writers, generate heavy cache-line traffic on reader counters, or hurt fairness. Benchmark with read/write ratios, critical section durations, and thread counts representative of real load.

### 12.4. Lock Convoy

A **lock convoy** occurs when multiple threads queue on a lock; upon release, waking and transferring ownership can create a prolonged chain of waiting, especially if the woken thread gets preempted or lacks an immediate CPU.

Mitigating convoys may require shortening critical sections, reducing competing threads, batching updates, using lower-lock data structures, or altering work partitioning. Avoid switching primitives before confirming actual contention.

## 13. Comprehensive Example: Read-Heavy, Write-Infrequent Cache

Suppose a service stores configuration in a cache. Many threads read the configuration to handle requests; a background thread periodically updates it.

### 13.1. Using a Mutex

~~~text
read_config():
    lock(M)
    local = copy(config)
    unlock(M)
    return local

update_config(new_value):
    lock(M)
    config = new_value
    unlock(M)
~~~

This design is simple and easy to reason about. Readers are serialized only during the copy step, while processing after obtaining the copy runs in parallel.

### 13.2. Using a Reader-Writer Lock

~~~text
read_config():
    read_lock(RW)
    local = copy(config)
    read_unlock(RW)
    return local

update_config(new_value):
    write_lock(RW)
    config = new_value
    write_unlock(RW)
~~~

Multiple readers can copy the configuration concurrently. Writers wait for current readers to finish and require exclusive access to swap the data.

### 13.3. What Needs Attention?

- If the config is small and copying is very fast, a mutex may be simple and fast enough.
- If readers are numerous and read sections are long enough, an RW lock can boost parallelism.
- If writers update continuously, readers may wait extensively depending on policy.
- If readers keep references to the configuration after releasing the read lock, the lifetime of that configuration version must be ensured.
- Another option is an immutable snapshot: construct a new version, publish it via synchronization, and reclaim older versions once no readers remain.

This example shows locks must be selected based on access patterns and lifetimes—not merely by the label "read-heavy, write-light".

## 14. Diagnosing Lock-Related Issues

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| Thread waits on lock indefinitely | Deadlock, owner fails to release, or abnormal owner termination | Inspect lock graph, stack traces, and owner state |
| Thread hangs on lock itself | Same thread reacquires a non-reentrant mutex | Check nested call paths and mutex type |
| Writers wait long in RW lock | Reader preference or overly long read sections | Check fairness policy and read lock hold times |
| Readers wait long | Writer preference or continuous writers | Measure wait time percentiles and grant policy |
| Throughput drops as threads increase | Lock contention or oversized critical sections | Measure lock wait time and hold time ratio |
| Bug occurs only on exceptions | Exit path forgets to unlock | Use scope guards/`finally` and audit all error paths |
| Deadlock between two modules | Different acquisition orders across multiple mutexes | Establish a global lock ordering |
| Data still corrupted despite mutex | Some access paths omit the mutex or invariants span outside the lock | Audit all readers/writers and protection boundaries |
| Callback hangs application | Calling external code while holding lock; callback re-enters same state | Avoid callbacks in critical sections or define reentrancy contracts |
| RW lock no faster than mutex | Short read sections, high reader tracking overhead, or writer contention | Benchmark under realistic workloads |

## 15. Process for Selecting and Using Locks

1. **Identify invariants.** Which state must always remain consistent after every critical section?
2. **List readers and writers.** Which components read, which mutate, and are there concurrent updates?
3. **Define ownership.** Who acquires and who releases? Is there ownership transfer?
4. **Choose the minimal primitive.** Mutex for exclusion; recursive mutex only when same-owner nested locking is truly required; RW lock when multiple readers benefit concurrently and writers remain served.
5. **Evaluate fairness.** Can writers or readers starve? Are timeouts or fairness policies required?
6. **Establish lock ordering.** When multiple locks are needed, enforce a consistent order.
7. **Protect every exit path.** Use scope guards/`finally`/`defer` or equivalent mechanisms.
8. **Avoid long waits inside critical sections.** Move I/O and slow work outside lock scope when feasible.
9. **Protect lifetimes.** Do not let readers retain objects past lock release if writers can reclaim them.
10. **Measure contention.** Track wait times, hold times, throughput, and latency before optimizing.

## 16. Self-Check Questions

**Question 1.** What is a mutex used for?

**Answer:** Guaranteeing mutual exclusion for a critical section or shared resource, typically by allowing only one owner to hold the lock at a time.

**Question 2.** Why does a mutex need ownership rules?

**Answer:** To clarify who has the right to release the lock and prevent another unit from releasing a lock it does not own by contract.

**Question 3.** How does a recursive mutex differ from a standard mutex?

**Answer:** The same owner can reacquire a recursive mutex multiple times; the runtime tracks a recursion count and releases the lock only when matching unlocks bring the count back to zero.

**Question 4.** Does a recursive mutex allow multiple threads into the critical section simultaneously?

**Answer:** No. It still has only one owner at a time; reentrancy applies solely to the current owner.

**Question 5.** What cases does a reader-writer lock permit?

**Answer:** Multiple readers can concurrently hold read locks; a write lock generally requires exclusive ownership with no conflicting readers or writers.

**Question 6.** What problem can reader preference cause?

**Answer:** Writers can starve if new readers continuously enter before a waiting writer can acquire the lock.

**Question 7.** Why can upgrading from a read lock to a write lock deadlock?

**Answer:** Multiple readers hold read locks and wait for write locks while none releases its read lock. A safe API upgrade mechanism or a release-reacquire-and-recheck protocol is needed.

**Question 8.** How does a lock ordering rule help prevent deadlock?

**Answer:** If every code path acquires multiple locks in the same order, it eliminates wait cycles caused by opposite-order locking.

**Question 9.** Is an RW lock always faster than a mutex when reads outnumber writes?

**Answer:** No. Reader/writer management overhead and critical section durations can make a mutex faster when reads are very short or contention is low.

**Question 10.** Why use a scope guard or `finally` when working with locks?

**Answer:** To ensure locks are released on every exit path—including returns, exceptions, and errors—preventing other threads from waiting indefinitely.

## 17. Summary of Key Concepts

A **mutex** protects a critical section via exclusive ownership; the owner acquires the lock and must release it once per acquisition. A **recursive mutex** allows the same owner to reacquire the lock nestedly using a recursion count, but does not admit multiple threads simultaneously and can obscure complex lock structures. A **reader-writer lock** permits multiple concurrent readers or one exclusive writer, suiting read-heavy workloads when overhead and fairness policies fit requirements.

Major pitfalls to avoid include forgetting to unlock, wrong-owner unlocking, lock-order deadlocks, reader/writer starvation, unsafe upgrades, and holding locks while waiting on external work. Locks must also align with data lifetimes: releasing a lock does not imply references kept outside remain valid.

Start from invariants and access patterns, select the simplest primitive satisfying the contract, guard every exit path, and measure real contention. That forms the foundation for using mutexes, reentrant locks, and reader-writer locks safely in the runtime of programs and software in general.
