# Critical Sections and Invariants to Protect

## 1. Why Are Critical Sections Needed?

A multithreaded program can allow multiple threads to access the same data structure concurrently. For example, two requests might update an account balance at the same time, two workers might pop items from a queue simultaneously, or multiple threads might modify a list of connections. If operations interleave at the wrong moment, the structure can fall into an invalid state even when every individual instruction is valid on its own.

A section of code that must execute under coordination rules to prevent shared state corruption is called a **critical section**. A critical section is typically protected by a mutex, lock, monitor, or an equivalent synchronization mechanism.

Something deeper than a code block that needs protection is an **invariant**: a condition that must always hold at boundaries where other components are allowed to observe the state. For example, the sum of two account balances must be conserved after a transfer transaction; the item count in a queue must match the underlying storage structure; a resource cannot simultaneously be granted to two exclusive owners.

This lesson belongs to the **Synchronization** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtimes independently of any specific programming language. "Runtime" in this lesson refers to the runtime of **programs and software in general**, not tied to a single programming language. These principles apply to threads, processes, workers, tasks, native runtimes, virtual machines, and services with shared state.

**Key takeaway:** identify the invariant first, then determine the critical section and the synchronization mechanism required. A lock is only useful if every access path capable of breaking the invariant follows the same protection rule.

## 2. What Is an Invariant?

An **invariant** is a condition that must hold true for the state of a system at points considered valid states. An invariant may involve a single variable, multiple data fields, relationships between objects, or resource ownership.

Examples:

| Component | Invariant to Maintain |
| --- | --- |
| **Account** | Balance must not fall below the allowed limit; total funds between source and destination accounts are conserved during an internal transfer |
| **Queue** | Logical item count equals the number of nodes currently managed by the queue; head/tail accurately reflect the structure |
| **Connection pool** | Number of in-use connections plus idle connections does not exceed the pool limit |
| **Reference count** | Counter accurately reflects the number of strong owners/references per contract |
| **Job state** | A job cannot simultaneously be in two mutually exclusive states such as completed and running |
| **Inventory** | Stock quantity is non-negative and each unit of stock is allocated only within available inventory |

An invariant often spans **multiple operations**. If only individual writes are protected without protecting the relationship across fields, the overall state can still become invalid.

### Invariant vs. Input Validation

Input validation checks whether incoming data is accepted. An invariant describes the condition the system must maintain after accepting and processing data. A function may validate inputs properly yet still break an invariant if it updates shared state unsafely.

## 3. Stable State and Intermediate State

During a multi-step operation, state may temporarily fail to satisfy an invariant while updates are in progress. This is acceptable provided that:

1. Other threads cannot observe that intermediate state.
2. The operation finishes restoring the invariant before releasing the protection mechanism.
3. If an error, exception, or cancellation occurs, the system has a recovery path so that an invalid state is never exposed.

Example of transferring money from A to B:

    lock(A and B)
    A.balance = A.balance - amount
    B.balance = B.balance + amount
    unlock(A and B)

Between the two writes, the total balance temporarily drops by `amount`. If no thread is allowed to observe the state during that interval, the invariant can be considered maintained at boundaries outside the transaction. If the lock is released after debiting A but before crediting B, another thread can observe an invalid state.

**An invariant must hold at state publication boundaries**, and the critical section must span the entire sequence of changes needed to transition from one valid state to another.

## 4. What Is a Critical Section?

A **critical section** is an execution region that accesses or modifies shared resources whose correctness depends on controlling concurrent access.

A critical section may:

- Read shared state to make a decision and then update that state.
- Perform multiple writes that must be treated as a single unified logical change.
- Update a data structure with multiple interrelated fields.
- Transfer ownership of a resource.
- Check a condition and then consume a resource indivisibly.

A critical section does not have to be a separate function or a specially named block. It is a **semantic synchronization boundary**. The same data structure can have multiple distinct critical sections, provided all access paths obey the same invariant and protocol.

### Check-Then-Update Example

    if inventory.available >= quantity:
        inventory.available -= quantity
        create_reservation(quantity)

If two threads run this code concurrently, both may read enough stock before either thread deducts inventory. Both create reservations, and the system oversells inventory.

The critical section must include both the **condition check and the update**. Locking only the stock deduction after the check does not resolve the race.

## 5. Mutual Exclusion: Only One Party Enters the Critical Section

**Mutual exclusion** guarantees that at any given time only one thread may enter a critical section protected by the same lock.

Model:

    Thread A                 Thread B
       |                        |
       v                        v
    lock(L)                  lock(L)
       |                        |
    critical section         wait
       |                        |
    unlock(L)                   |
                                v
                             lock(L)
                                |
                             critical section
                                |
                             unlock(L)

A mutex is commonly used to implement mutual exclusion. While Thread A holds the lock, Thread B must wait or receive a failure/temporarily-unavailable result depending on the API.

Mutual exclusion prevents protected operations from interleaving in ways that break invariants. It does not automatically protect data if another access path bypasses the lock.

## 6. Locks Must Protect Invariants, Not Just a Single Line

A common mistake is locking individual writes while the logic requiring protection is a sequence of operations.

Insufficient example:

    lock(counter_lock)
    current = counter
    unlock(counter_lock)

    current = current + 1

    lock(counter_lock)
    counter = current
    unlock(counter_lock)

Two threads can still read the same value and overwrite each other's result. The lock must enclose the entire read-modify-write operation, or use an appropriate atomic operation if the invariant involves only a single value.

Example:

    lock(counter_lock)
    counter = counter + 1
    unlock(counter_lock)

### Practical Rules

- Protect both the check step and the step that acts on the check result.
- Protect the entire group of updates needed to preserve relationships across fields.
- Do not release the lock midway if the state is in an intermediate form observable by another thread.
- Ensure all read paths that require a consistent view also follow the synchronization protocol.

## 7. Example: Transferring Money Between Two Accounts

Suppose a system has two accounts A and B. Transferring `amount` from A to B must maintain:

- Non-negative balance per business policy.
- Unchanged total balance before and after the transaction, assuming no fees or other adjustments.
- Each transaction is applied only once.

### Wrong Approach: Locking Each Account Separately Without Protecting the Whole Transaction

    lock(A)
    A.balance = A.balance - amount
    unlock(A)

    lock(B)
    B.balance = B.balance + amount
    unlock(B)

Another thread can read A after the debit but before B is credited. Another transaction can interleave and make decisions based on the intermediate state.

### Principle-Based Correct Approach

    acquire locks for A and B
    validate A.balance >= amount
    A.balance -= amount
    B.balance += amount
    record transaction
    release locks

The entire operation needed to preserve the invariant is protected as one logical unit. In real-world systems, durable transactions, rollback, idempotency, and storage failure handling are also required; an in-memory mutex does not replace a database transaction.

### Locking Multiple Resources

If multiple transactions lock two accounts, a consistent lock order is required—such as always locking in ascending account ID order. If Thread 1 locks A then waits for B, while Thread 2 locks B then waits for A, the two threads can deadlock.

## 8. Example: Linked List Invariants

A linked list may have the following fields:

- `head`: first node.
- `tail`: last node.
- `size`: number of nodes.

Invariants:

- If `size` is 0, both `head` and `tail` are null/empty.
- If `size` is greater than 0, both `head` and `tail` point to valid nodes.
- `tail.next` must be null/empty in a singly linked list.
- Counting nodes starting from `head` must match `size`.

When appending a node to the end of the list, the program may need to:

1. Create a new node.
2. If the list is empty, update `head`.
3. If non-empty, link `tail.next` to the new node.
4. Update `tail`.
5. Increment `size`.

If another thread reads the list between step 3 and step 4, it may see the old `tail` while the link has already changed. If step 5 is skipped, `size` no longer matches the node count.

A lock must protect the entire structural modification, unless the structure is designed with a specialized concurrent algorithm having appropriate invariants and memory reclamation.

## 9. Producer-Consumer Queue Invariants

A queue may use a ring buffer with:

- `read_index`: position the consumer will read from.
- `write_index`: position the producer will write to.
- `count` or a rule distinguishing full vs. empty.
- Data at each slot.

Some invariants might be:

- The consumer does not read a slot not yet published by the producer.
- The producer does not overwrite a slot still holding an item not yet taken by the consumer.
- `read_index` and `write_index` always stay within buffer bounds.
- `count` is always between 0 and `capacity`.

If the queue uses a shared mutex, producer and consumer update both data and metadata inside the critical section. If a lock-free queue is used, the algorithm must guarantee these invariants via atomics, ordering, and a dedicated protocol; one cannot simply remove the lock while keeping ordinary updates unchanged.

## 10. Reads May Also Require a Protected Region

Not only writes need synchronization. A thread reading multiple fields while another thread updates them may observe a combination of values that does not correspond to any valid state.

Example:

    // Thread A
    account.balance = new_balance
    account.status = new_status

    // Thread B
    print(account.balance, account.status)

If B reads the new `balance` but the old `status`, it may misinterpret the account state. If two fields must be observed as a consistent snapshot, readers must also use the same lock, a snapshot/version protocol, or an appropriate synchronization mechanism.

### Read Lock and Write Lock

A read-write lock allows multiple readers concurrently when no writer is active, while a writer requires exclusive access. This mechanism can be useful for read-heavy, write-light workloads, but it carries overhead and a risk of writer starvation depending on policy.

Do not use a read-write lock merely because there are many reads. Measure the cost and check the semantics of the library/runtime.

## 11. Do Atomic Operations Replace Critical Sections?

An atomic operation guarantees that an operation on a value executes atomically per the runtime/CPU contract. It fits certain simple invariants:

- Incrementing/decrementing a counter.
- Toggling a status flag.
- Updating a pointer or index using compare-and-swap.

However, per-field atomics do not automatically protect multi-field invariants.

For example, an object has:

    available
    reserved

Invariant:

    available + reserved = total

If the two fields are updated using two separate atomics, a reading thread can still observe an intermediate combination where the sum does not equal `total`. A mechanism protecting the entire change, a consistent snapshot, or a carefully designed multi-field atomic algorithm is required.

### When Are Atomics Appropriate?

- State can be represented by a single atomic variable.
- The update can be performed via a single read-modify-write primitive.
- There is no need to protect a long sequence of operations or multiple related structures.
- Memory ordering and memory reclamation are well understood.

If multiple operations must be combined to maintain an invariant, a mutex is usually easier to verify.

## 12. Lock Granularity

**Lock granularity** describes the scope of data or work protected by a single lock.

| Type | Characteristics | Trade-offs |
| --- | --- | --- |
| **Coarse-grained lock** | One lock protects a large data region or multiple structures | Easy to reason about, few locks; but many threads may wait on one another |
| **Fine-grained lock** | Many smaller locks protect independent parts | Can increase concurrency; but complicates lock ordering and deadlock risk |
| **Per-object lock** | Each object has its own lock | Reduces contention across objects; increases metadata and management cost |
| **Striped lock** | A pool of locks distributed by key/hash | Balances lock count and contention; unrelated keys may share the same lock |

### How to Choose Granularity?

- Start from the invariant: which fields must change together?
- Identify which operations can run independently.
- Keep critical sections short while still covering the full invariant.
- Avoid performing I/O, uncontrolled callbacks, or long external calls while holding a lock.
- Only split locks when there is evidence of contention and you can prove invariants remain protected.

A critical section that is too wide reduces concurrency; one that is too narrow can expose intermediate state.

## 13. Lock Hold Time and External Work

A lock should be held only as long as needed to protect shared state. Holding a lock during network calls, file writes, database waits, or external callbacks can block other threads for a long time.

A generally better organization:

1. Read needed data and determine the work inside the protected region.
2. Update state or mark work in progress per the invariant.
3. Release the lock.
4. Perform I/O or lengthy work outside the lock.
5. Reacquire the lock to publish results if needed, checking version/state to ensure the result is still valid.

However, I/O cannot always be moved outside a lock if the external operation must be atomic with in-memory state. In that case, an appropriate transaction, state machine, or durable protocol is required.

## 14. Lock Ordering and Deadlock

**Deadlock** can occur when threads hold locks needed by other threads while waiting for locks held by those threads.

Example:

    Thread A: lock(L1) -> wait(L2)
    Thread B: lock(L2) -> wait(L1)

Neither thread can make progress.

### Lock Ordering Rule

If an operation needs multiple locks, define a global order, for example:

    acquire lock with lower resource ID first
    acquire lock with higher resource ID second

Every code path must follow the same order. This eliminates a common cause of circular wait.

### Ways to Reduce Risk

- Keep lock hold times short.
- Do not invoke untrusted callbacks while holding a lock.
- Avoid waiting on I/O or joining threads inside a critical section.
- Use timeouts/try-lock where appropriate with explicit failure handling.
- Document lock ownership and lock ordering in documentation/diagnostics.
- Use deadlock detection tools or thread dumps when incidents occur.

## 15. Releasing Locks Safely on Error

If a thread acquires a lock and encounters an exception, early return, or cancellation without releasing the lock, other threads may be blocked indefinitely.

A critical rule is that **locks must be released on every exit path**. Depending on the environment, you can use:

- RAII/scope guard.
- try/finally.
- defer/cleanup handler.
- Lock guard or context manager.

Pseudocode:

    lock(mutex)
    try:
        update_shared_state()
    finally:
        unlock(mutex)

Avoid manually managing scattered lock/unlock pairs if the runtime provides safe scope-based cleanup.

### Exception Safety of Invariants

Releasing a lock on time is still insufficient if an exception occurs after only partially updating state. Ensure one of these strategies:

- Perform changes that can be rolled back.
- Prepare new data first, then commit inside the protected region.
- Use a transaction with atomic commit.
- If rollback is impossible, mark the state as broken/errored and prevent other threads from using it as valid state.

## 16. Condition Variables: Waiting for an Invariant Condition

A **condition variable** allows a thread to sleep until a condition on shared state may have changed. It is typically used together with a mutex.

Example of a consumer waiting for a non-empty queue:

    lock(mutex)
    while queue.is_empty():
        condition.wait(mutex)
    item = queue.pop()
    unlock(mutex)

Producer:

    lock(mutex)
    queue.push(item)
    condition.signal()
    unlock(mutex)

The consumer uses a loop to check the condition because:

- Spurious wakeups may occur.
- Another thread may consume the item before the newly awakened consumer reacquires the lock.
- A signal only indicates that the condition may have changed; it does not guarantee the condition still holds when the thread resumes.

The `wait` operation typically releases the mutex while sleeping and reacquires the mutex before returning control to the thread. Specifics depend on the API.

**Always check the predicate while holding the mutex**, rather than treating a signal as proof that the condition is definitely true.

## 17. How Does a Semaphore Differ from a Mutex?

| Mechanism | Primary Purpose | Mental Model |
| --- | --- | --- |
| **Mutex** | Protects a critical section via exclusive ownership | One thread holds the lock; others must wait |
| **Semaphore** | Coordinates a count of permits/slots or signaling | A counter allowing a certain number of operations/consumers to proceed |
| **Condition variable** | Waits on a predicate over shared state | Thread sleeps until signaled, then rechecks the condition |
| **Event** | Signals an event/state | One or more threads wait for the signal per API semantics |
| **Read-write lock** | Allows multiple readers or a single writer | Fits read-heavy, write-light state if overhead is acceptable |

A semaphore does not inherently have mutex-like ownership. One thread may post/release a semaphore per protocol even if it was not the thread that waited previously. Using the wrong primitive can make invariants hard to reason about.

## 18. Reentrant Locks and Nested Calls

A **reentrant mutex/lock** allows the same thread to reacquire a lock it already holds, typically by tracking an acquisition count. This can be useful when a function holding a lock calls another function that also needs the same lock.

However, a reentrant lock does not automatically make logic safer:

- It can hide complex nested call relationships.
- A callee function can observe intermediate state that the caller has not finished updating.
- Invoking an external callback while holding a reentrant lock can still cause deadlock with another lock or unintended reentrancy.
- The lock must be released the exact number of times it was acquired.

If an invariant holds only after the outer function finishes, having a nested function reenter and read state mid-way can still be buggy even without another thread interleaving.

## 19. Reader-Writer Locks and Starvation Risk

A read-write lock allows multiple concurrent readers when no writer holds the lock. A writer requires exclusive ownership to modify data.

It can be helpful when:

- Reads occur significantly more often than writes.
- Read duration is long enough for shared reader concurrency to outweigh overhead.
- Readers do not hold the lock too long.

However, priority policies must be examined:

- **Reader preference:** new readers can keep entering, potentially starving waiting writers if readers arrive continuously.
- **Writer preference:** writers are prioritized, which can make readers wait.
- **Fair/FIFO policy:** attempts to serve in arrival order, but may increase overhead.

**Starvation** occurs when a thread is repeatedly denied access even though the system continues making progress. Choosing a primitive requires evaluating both correctness and liveness.

## 20. Critical Sections and Liveness

A synchronization design must address both:

- **Safety:** invalid states never occur; invariants are protected.
- **Liveness:** work can continue making progress; threads do not hang indefinitely or starve.

A mutex can protect invariants while the program still suffers from poor liveness if locks are held too long, deadlocks occur, or starvation happens.

Related concepts:

| Concept | Meaning |
| --- | --- |
| **Deadlock** | Parties wait on one another and none can proceed |
| **Starvation** | A thread repeatedly fails to get an opportunity to make progress |
| **Livelock** | Threads remain active, repeatedly yielding or changing state without completing work |
| **Priority inversion** | A high-priority thread waits on a lock held by a low-priority thread, while medium-priority threads prevent the low-priority thread from running |

Not every liveness issue can be fixed by swapping mutexes. Scheduler policy, lock hold times, lock ordering, and workload must be analyzed.

## 21. When Are Locks Not Needed?

Not all data needs a critical section:

- **Thread-local state:** each thread has its own copy and shares no mutable state.
- **Immutable data:** data does not change after publication; multiple threads can read concurrently if lifetime is safe.
- **Ownership transfer:** only one party has update rights at any time.
- **Message passing:** one component owns the state and other parties send requests via messages.
- **Atomic single-variable update:** the invariant involves only one value and an atomic primitive suffices.
- **Partitioned state:** each shard/key is owned exclusively by one worker, avoiding direct sharing.

Reducing shared mutable state often simplifies synchronization. Still, data publication, object lifetime, and ownership transfer mechanisms must be verified.

## 22. Inter-Process Synchronization

Critical sections do not arise only among threads in the same process. Multiple processes can map the same shared memory and concurrently update a data structure.

This requires primitives designed for **inter-process synchronization**, such as:

- Process-shared mutex.
- Shared semaphore.
- Atomic operations supported across shared memory by the platform.
- File locks or transactions when state resides in files.
- Message passing protocols or database transactions.

Never assume an ordinary intra-process mutex will synchronize properly across processes. Check the OS/runtime API attributes and supported scope.

If a process crashes while holding a lock or updating a shared structure, the system needs recovery rules: robust mutexes, owner-death detection, journals, version/checksum validation, or reinitializing the shared region. Locking primitives do not automatically restore invariants broken mid-update.

## 23. How to Identify Critical Sections from Invariants

A practical process:

1. **List shared state:** variables, objects, queues, maps, counters, resources, and related metadata.
2. **Write invariants as verifiable statements:** e.g., head/tail/size must be consistent; balance is non-negative; used slots do not exceed capacity.
3. **List every operation that can alter an invariant:** create, delete, reserve, release, enqueue, dequeue, transfer.
4. **Identify read paths requiring consistent snapshots:** not only writers, but readers may need coordination too.
5. **Define transaction boundaries:** which operations must be treated as an indivisible logical change?
6. **Choose a primitive:** mutex, RW lock, atomic, condition variable, semaphore, transaction, or message passing.
7. **Set lock scope:** enclose checks, updates, and state publication.
8. **Define cleanup/rollback:** handle exceptions, cancellations, and thread/process termination.
9. **Verify lock ordering:** prevent circular wait when using multiple locks.
10. **Test concurrently:** stress tests, race detectors, invariant assertions, and fault injection where appropriate.

### Example Table

| Structure | Invariant | Operations Requiring Coordination |
| --- | --- | --- |
| Account | Valid balance and transfer preserves total | Validate, debit, credit, commit |
| Queue | Never read empty slot or overwrite unconsumed slot | Check empty/full, read/write slot, update index |
| Connection pool | Total in-use + idle does not exceed max | Check capacity, create/acquire/release connection |
| Linked list | Consistent head/tail/size/links | Insert, remove, update head/tail/size |
| Job registry | A job has one valid state per state machine | Claim, start, complete, cancel, retry |

## 24. Diagnosing Critical Section Bugs

### Symptoms and Investigation Directions

| Symptom | Possible Cause | Evidence to Look For |
| --- | --- | --- |
| Wrong counter or quantity | Non-atomic read-modify-write | Operation traces, race detector |
| Corrupted data structure | Lock does not cover multi-field updates | Invariant assertions, crash dumps |
| Thread waits indefinitely | Deadlock or unreleased lock | Thread dumps, lock ownership, lock order |
| A thread waits very long | Starvation or lock contention | Lock wait times, scheduler traces |
| Throughput drops as threads increase | Critical section too wide or contention | Lock profile, critical-section duration |
| Queue reports empty while items exist | Check and pop uncoordinated | Producer/consumer traces, queue invariants |
| Inconsistent read data | Reader does not use the same synchronization protocol | Read/write paths, memory ordering |
| Failure after an exception | Partially updated state or unreleased lock | Exception paths, cleanup, transaction logs |

### Tools and Techniques

- **Thread dump:** inspect running, blocked, or waiting threads.
- **Lock profiling:** measure lock wait time, hold time, and contention.
- **Race detector:** detect certain unsynchronized conflicting memory accesses.
- **Invariant assertions:** verify structural conditions before/after operations in debug/test builds.
- **Stress testing:** run multiple threads under diverse schedules and inputs.
- **Fault injection:** trigger exceptions, timeouts, or task cancellations at intermediate points to test cleanup/rollback.

A stress test that fails to reproduce a bug does not prove a critical section is correct. Invariants and synchronization protocols must be verified across every access path.

## 25. Applied Example: Limiting Connections in a Pool

Suppose a connection pool has a limit of 20 connections. Its state includes:

- `available`: number of idle connections.
- `in_use`: number of borrowed connections.
- `creating`: number of connections currently being created.

Invariant:

    available + in_use + creating <= 20

When a thread wants to acquire a connection:

1. If `available > 0`, take one connection and update `available`/`in_use`.
2. If no idle connection exists and the total is below the limit, mark one slot as `creating`.
3. If the limit is reached, wait or return an error per policy.
4. Once creation finishes, transition `creating` to `in_use` or `available` depending on the recipient.
5. When returning a connection, transition `in_use` to `available`, or close it if no longer valid.

If checking total connections and incrementing `creating` are not inside the same protected region, multiple threads can concurrently observe available capacity and create connections beyond the limit. Therefore, checking and reserving the slot must execute as one coordinated operation.

## 26. Critical Section Design Checklist

- [ ] Identified which mutable data is shared across which threads/processes.
- [ ] Explicitly written down invariants to maintain.
- [ ] Listed all operations capable of breaking invariants.
- [ ] Critical section covers check-then-act and related updates.
- [ ] Readers needing consistent snapshots follow the synchronization protocol.
- [ ] No access path bypasses the lock/atomic protocol.
- [ ] Locks are released on all success, error, exception, and cancellation paths.
- [ ] State can roll back or recover if an operation stops midway.
- [ ] Acquisition order for multiple locks is consistently defined.
- [ ] Critical sections do not hold locks across long I/O waits or external callbacks.
- [ ] Selected primitive matches thread vs. process scope.
- [ ] Tests cover invariants, races, deadlocks, and contention.

## 27. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "A critical section is just a few lines writing data." | It must cover the entire sequence of operations needed to preserve the invariant, which may include reads and checks. |
| "Only writers need locks." | Readers also need coordination if they must observe a consistent snapshot. |
| "Locking each write is enough." | Multiple writes can form a multi-field invariant; the entire logical transaction must be protected. |
| "Per-variable atomics protect every invariant." | Individual atomics do not automatically protect relationships across multiple variables. |
| "Having a mutex means every access is safe." | All relevant access paths must follow the same protocol. |
| "Holding locks longer is safer." | Holding locks too long increases contention and deadlock risk; hold only as long as needed to protect invariants. |
| "Releasing a lock automatically makes state valid." | If an exception leaves updates half-done, state must be rolled back or marked errored before exposure. |
| "A condition signal guarantees the predicate is true." | A woken thread must reacquire the lock and recheck the predicate in a loop. |
| "Semaphores and mutexes are the same." | A mutex protects exclusive ownership; a semaphore coordinates permit counts or signaling. |
| "Reentrant locks eliminate all deadlocks." | They only change how the same thread reacquires a lock; deadlocks with other locks can still happen. |
| "Shared memory automatically means synchronized." | Shared mappings do not protect invariants or ordering on their own. |
| "Passing stress tests proves correctness." | Thread scheduling bugs can be rare; reasoning from invariants and synchronization contracts is required. |

## 28. Self-Check

**Question 1.** What is an invariant? Give an example of an invariant spanning multiple data fields.

**Question 2.** Why must the critical section for a money transfer include both debiting the source account and crediting the destination account?

**Question 3.** Two threads check inventory before deducting stock. Why is locking only the deduction insufficient?

**Question 4.** A queue has `head`, `tail`, and `size`. Why must `insert` protect multiple updates as one logical unit?

**Question 5.** Can an atomic increment replace a mutex in all cases where a counter and a related status field are updated?

**Question 6.** Why is a condition variable typically used with a loop checking a predicate?

**Question 7.** Two threads acquire two locks in opposite orders. What bug can this cause? What is one way to prevent it?

**Question 8.** If an exception occurs between two writes inside a critical section, is merely releasing the lock sufficient?

**Question 9.** A thread holds a lock and performs a long network I/O call. What impacts can this cause?

**Question 10.** Is shared memory between two processes automatically protected by ordinary intra-process mutexes in each process?

### Suggested Answers

1. An invariant is a condition that must hold at valid state boundaries. For example, `available + in_use + creating` must not exceed the pool limit.
2. Because the total balance and transaction state must transition from one valid state to another; releasing the lock between the two writes exposes an invalid intermediate state.
3. Both threads can read sufficient stock and both deduct it; check and act must be coordinated within the same protected region.
4. Because `head`, `tail`, `size`, and node links are interdependent; partial updates can leave the structure inconsistent.
5. **No.** Atomic increment protects the counter but does not preserve invariants between the counter and another status field; a lock or multi-field protocol is required.
6. Because spurious wakeups can occur or the predicate may have changed before the thread reacquires the lock; the condition must be rechecked.
7. It can cause **deadlock** due to circular wait. Define a global lock ordering and ensure all threads follow it.
8. **No.** The invariant must be restored/rolled back or marked as an error state before other threads observe it; the lock must still be released safely.
9. Other threads can be blocked for a long time, contention increases, throughput drops, and deadlocks can occur if I/O or callbacks require other locks.
10. **No.** A primitive configured/supported for inter-process synchronization is required, and every process must obey the same protocol.

## 29. Key Takeaways

When designing a critical section, ask:

1. **What state is shared?** Which threads/processes can access it?
2. **What is the invariant?** Which condition must hold after each logical operation?
3. **Which steps belong together?** Are check, update, publish, and cleanup protected as a single unit?
4. **Does everyone follow the lock protocol?** Do readers, writers, callbacks, and error paths bypass protection?
5. **What if an operation fails midway?** Is there rollback, cleanup, or a recovery state?
6. **Is liveness preserved?** Are there deadlocks, starvation, or excessively long lock holds?

A critical section is a synchronization boundary controlling access to shared state; an invariant is the condition state must satisfy at valid boundaries. Good design starts by explicitly stating invariants, identifying all operations that could break them, and choosing the right lock, atomic, condition variable, transaction, or message-passing mechanism. Scoping locks properly prevents threads from observing invalid intermediate states; locking too narrowly leaves invariants exposed, while locking too broadly reduces concurrency and increases wait times.

For **the runtime of programs and software in general**, invariant-driven thinking avoids guesswork locking, properly protects data structures and transactions, and balances safety, liveness, and performance in concurrent systems.
