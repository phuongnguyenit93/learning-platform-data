# Reducing Sharing, Lock Acquisition Order, and Safe Lock Lifetimes

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners explore how CPUs, memory, processes, threads, and operating systems cooperate to execute programs. When multiple threads access data concurrently, the system must ensure concurrent operations do not corrupt shared state. Locks are a common synchronization mechanism, yet locks alone are not enough: good design requires minimizing shared state, establishing consistent acquisition orders across multiple locks, and managing the lifetimes of locks and the data they protect.

This lesson focuses on three practical questions: which data sharing can be avoided, in what order should multiple locks be acquired when needed, and how to ensure locks remain alive and are properly released throughout the lifetimes of objects and threads.

## 1. Why Does Sharing State Increase Complexity?

A local variable belongs to a single function call or execution thread. If only one thread has access to that variable, the program generally needs no synchronization. Conversely, when multiple threads can read and write the same data region, results depend on how operations interleave.

For example, two threads concurrently increment a counter:

~~~text
counter = 10

Thread A: read counter        -> 10
Thread B: read counter        -> 10
Thread A: compute 10 + 1      -> 11
Thread B: compute 10 + 1      -> 11
Thread A: write counter       -> 11
Thread B: write counter       -> 11
~~~

The final result is 11 despite two increments. Incrementing is not necessarily an atomic action; it can comprise reading, computing, and writing. When steps of two threads interleave, an update is lost. This is a **race condition**. When outcomes depend on uncontrolled execution schedules, bugs can appear intermittently and prove hard to reproduce.

A mutual exclusion lock (mutex) can protect the updating code segment:

~~~text
acquire(counter_lock)
try:
    counter = counter + 1
finally:
    release(counter_lock)
~~~

At any time only one thread holds the lock, so two update operations cannot interleave inside the protected segment. However, every lock also incurs cost: threads may wait, acquiring and releasing requires synchronization operations, and many threads contending together can limit scalability.

A useful design principle is to **minimize mutable shared state**. If data does not need to be shared, do not put it into shared state. If data can be immutable after creation, multiple threads can read without write locks. If a thread can own data during a phase, restrict access according to that ownership.

## 2. Reduce Sharing Before Adding Locks

Reducing sharing reduces the number of points where threads can conflict. This is often the simplest way to cut both concurrency bugs and synchronization overhead.

### 2.1. Keep Data Thread-Local

If each thread processes its own data, keep that data in local variables or in a state region owned exclusively by that thread. For instance, when processing a batch of requests, each thread can use its own temporary buffer and only send the final result to an aggregator.

~~~text
worker():
    local_result = create_local_result()

    for item in assigned_items:
        process(item, local_result)

    publish_completed_result(local_result)
~~~

During processing, threads do not write into the same buffer. Aggregation happens at an explicitly synchronized point or by passing results through a thread-safe queue.

This suits batch processing, parallel computation, and tasks whose input data splits into independent pieces. Clearly define who owns the data after handoff so two threads do not continue modifying the same object.

### 2.2. Prefer Immutable Data

Immutable data does not change after initialization. Multiple threads can read the same immutable object without coordinating writes, because no writes occur after the object is published.

For example, a server configuration loaded at startup can be constructed as an immutable structure. Request threads only read that configuration. When an update is needed, the system builds a new version and publishes a reference to the new version safely; threads using the old version finish cleanly with consistent data.

Note that an object is truly immutable only if sub-objects it references are also never modified in ways visible to readers. A class with an immutable reference field pointing to a shared mutable list is not completely immutable.

### 2.3. Pass Messages Instead of Mutating the Same Object

With message passing, one thread sends data to a queue; a receiving thread pulls messages and updates state it owns. Instead of multiple threads writing to one structure, each state has one responsible updater.

~~~text
Producer threads
    |
    | send messages
    v
Thread-safe queue
    |
    | receive one message at a time
    v
State-owning worker
    |
    v
Owned mutable state
~~~

The queue still needs internal synchronization, yet business-state mutation is centralized. This model is often easier to reason about when each entity or partition has one owning thread. It is also the basis of many actor designs and event-processing systems.

Message passing does not automatically eliminate all race conditions. Define whether messages can be resent, processed twice, processed out of order, or dropped when the queue is full. If two consumers process the same message, the target state may still need synchronization or exclusive-delivery guarantees.

### 2.4. Partition Data and Write Ownership

If large state cannot be consolidated under one owner, partition it into shards. Each shard has its own lock or owning thread. For example, per-user counters can be sharded by user ID; two operations on different users do not wait on the same global lock.

Fine-grained locking boosts concurrency when threads typically operate on independent pieces. In return, it increases the number of locks to manage and cases requiring multiple locks at once. Coarse-grained locking is simpler to understand and easier for protecting invariants, yet can force unrelated operations to wait on each other.

| Design | Advantage | Cost or risk |
| --- | --- | --- |
| One lock protecting entire state | Simple, few lock orders to manage | High contention, reduced concurrency |
| One lock per shard | Independent shards proceed in parallel | Requires rules for multi-shard operations |
| One owning thread per shard | Clear write ownership, fewer business locks | Requires queues, routing, and message handling |
| Immutable data | Safe multi-thread reads, easy sharing | Updates must build and publish a new version |

Choose granularity based on actual access patterns. If threads frequently update multiple parts simultaneously, fine-grained partitioning can sharply increase coordination overhead.

### 2.5. Keep Critical Sections Short and Clear

A critical section is the code region accessing lock-protected state. It should contain only operations requiring atomicity on that state.

For example, instead of holding a lock while writing logs to disk:

~~~text
acquire(lock)
try:
    update_shared_state()
    write_log_to_disk()
finally:
    release(lock)
~~~

snapshot the data to log while holding the lock, then release the lock before performing I/O:

~~~text
acquire(lock)
try:
    update_shared_state()
    log_snapshot = copy_required_fields()
finally:
    release(lock)

write_log_to_disk(log_snapshot)
~~~

The second approach is safe only if `log_snapshot` retains no references to data that could be modified or freed after releasing the lock. Copying only a pointer to a shared object still lets another thread mutate that object during log writing.

Avoid holding locks during slow or unpredictable operations such as network calls, file I/O, waiting for user input, sleeping, awaiting another task, or calling callbacks supplied by external code. These prolong lock hold times and may call back into code attempting to acquire the same lock.

## 3. Which Invariant Does a Lock Protect?

A lock needs a clearly documented protection scope. The key question is not merely "which variable has a lock?" but "which conditions must always hold true when threads observe the state?"

For example, a queue may have fields `items` and `count`. Its invariant is that `count` equals the number of elements in `items`. If a thread updates `items` and unlocks before updating `count`, another thread can observe an inconsistent state. Thus, both fields must be updated in the same locked region.

Practical rules:

- Document the invariants protected by the lock.
- Every read or write path to related state must obey the same synchronization protocol.
- Do not let another function mutate internal fields directly while bypassing the lock.
- Do not return pointers or references allowing state modification after the lock is released, unless another ownership or synchronization mechanism guarantees safety.
- Document which locks must be held when calling an internal function.

If some operations lock while others read the same data unlocked, the lock no longer protects the invariant. In some cases an atomic variable works for a single simple field, yet a single atomic variable does not protect relationships spanning multiple fields.

In languages with defined memory models, releasing a lock and the next successful acquisition on the same mutex create a synchronization relation so prior updates are observed by the subsequent thread. This is part of why mutexes both exclude concurrent access and establish data visibility. This property only holds when threads actually use the same lock per the defined protocol.

## 4. Deadlock When Acquiring Multiple Locks

Deadlock occurs when a group of threads wait on one another such that none can proceed. A common cause is threads acquiring the same set of locks in different orders.

Suppose there are two locks `L1` and `L2`:

~~~text
Thread A                 Thread B
--------                 --------
acquire(L1)              acquire(L2)
                         |
                         v
                         acquire(L1) -> waits
acquire(L2) -> waits
~~~

Thread A holds `L1` and waits for `L2`. Thread B holds `L2` and waits for `L1`. Each thread holds a resource the other needs, so both block.

### 4.1. Four Conditions Leading to Deadlock

The four Coffman conditions are commonly used to explain deadlock:

1. **Mutual exclusion:** at least one resource can only be used by one thread at a time.
2. **Hold and wait:** a thread holding a resource continues waiting for another resource.
3. **No preemption:** the system does not arbitrarily take a held resource from a thread to give to another.
4. **Circular wait:** a chain of threads exists where each waits for a resource held by the next, looping back to the start.

With ordinary mutexes, mutual exclusion is intentional. A common design breaks circular wait by enforcing a consistent lock acquisition order. Other systems use timeouts, try-locking and releasing held locks on failure, or redesigning ownership to avoid holding multiple resources simultaneously.

### 4.2. Establish a Global Lock Order

Assign each lock a rank or position in a global ordering. Every thread must acquire locks in ascending order and must never acquire a lower-ranked lock while holding a higher-ranked lock.

Example:

~~~text
L1 rank = 10
L2 rank = 20
L3 rank = 30

Valid: acquire(L1) -> acquire(L2) -> acquire(L3)
Invalid: acquire(L3) -> acquire(L1)
~~~

If all threads follow the same order, a circular wait cycle cannot form: every edge in the cycle would have to go from a lower rank to a higher rank, and a cycle cannot increase in rank endlessly and return to the initial rank.

This rule must apply system-wide, including locks acquired indirectly inside called functions. A function seemingly just updating a cache may acquire an extra cache lock; if the caller holds a higher-ranked lock, overall order can invert. Therefore, document locking contracts of internal functions and avoid calling uncontrolled code while holding locks.

### 4.3. Sorting Objects When Locking Multiple Records

A common example is transferring money between two accounts. Each account has a lock protecting its balance. If a thread transferring from A to B locks A then B, while another transferring from B to A locks B then A, the two threads can deadlock.

An order can be chosen based on a stable identifier of the accounts:

~~~text
transfer(source, destination, amount):
    if source == destination:
        return

    (first, second) = sort_by_stable_id(source, destination)

    acquire(first.lock)
    try:
        acquire(second.lock)
        try:
            verify_balance(source, amount)
            debit(source, amount)
            credit(destination, amount)
        finally:
            release(second.lock)
    finally:
        release(first.lock)
~~~

Whether the transfer goes A to B or B to A, both threads lock in the same identifier order. Balance verification and updates occur while both locks are held, so no thread interleaves mid-operation to alter related state.

The identifier used for sorting must be stable and unique within the ordering scope. If using object addresses, a total-order comparison guaranteed by the language or runtime is required; never assume arbitrary pointer comparison produces a valid total order. In real systems, immutable IDs are easier to manage.

### 4.4. Built-in Multi-Mutex Locking Mechanisms

Some libraries provide functions to acquire multiple locks in a deadlock-avoiding manner. For instance, since C++17, `std::scoped_lock` can lock multiple mutexes in one operation:

~~~cpp
{
    std::scoped_lock guard(accountA.mutex, accountB.mutex);
    transfer_balance(accountA, accountB, amount);
} // mutexes are released when guard leaves scope
~~~

Library primitives avoid reimplementing lock-ordering logic everywhere, yet do not eliminate design obligations. Still check any other locks `transfer_balance` might acquire, avoid uncontrolled callbacks inside the locked region, and ensure both objects and mutexes stay alive for the entire guard scope.

## 5. Lock Lifetimes Must Align with Data Lifetimes

A lock is meaningful only while it exists and every thread accessing the same data uses that exact lock. Lifetime bugs commonly arise when an object is destroyed while another thread still holds or waits on its lock, when a lock is initialized too late, or when unlock code is skipped on an error branch.

### 5.1. Initialize Before Publishing Objects

A mutex must be completely initialized before the object is shared with other threads. Do not publish a pointer or reference to a partially constructed object and let another thread invoke methods on it.

Similarly, if a lock protects multiple fields, initial fields and state must be set up before the object becomes concurrently accessible. Initializing a mutex does not automatically make all other initialization operations safe if the object was published prematurely.

### 5.2. Automatic Release via Scope Constructs

A frequent bug is acquiring a lock and hitting a return branch or exception that skips the unlock statement:

~~~text
acquire(lock)

if invalid_input:
    return          // forgot release(lock)

update_state()
release(lock)
~~~

When a lock is left unreleased, other threads may wait forever. A safer approach binds release to execution scope (scope-bound cleanup). In C++, RAII uses guard objects; in Python, `with` can be used; in Java, `synchronized` or `Lock` with `try`/`finally` blocks is common.

C++ example:

~~~cpp
void update_state() {
    std::lock_guard<std::mutex> guard(state_mutex);
    // update fields protected by state_mutex
} // guard automatically releases lock here, even when exiting via exception
~~~

Guards ensure the lock is released on normal function returns or when unwinding due to exceptions. Keep guards scoped tightly to what is needed; creating a guard in an overly broad scope holds the lock longer than necessary.

### 5.3. Locks Must Not Be Arbitrarily Copied

Mutexes are typically synchronization resources that cannot be copied in the usual sense. If copying an object containing a mutex creates a fresh mutex, the two copies have separate locks yet might point to shared data. Each copy then believes it protects the data, while threads no longer mutually exclude each other.

For objects containing a mutex, explicitly define copy and move policies. Either disallow copying, or define copying to produce independent data with a new mutex. If an object is shared via an owning pointer, share that same object and mutex protecting the state rather than creating copies with disconnected locks.

### 5.4. Do Not Destroy Locks While Still in Use

Never destroy a mutex, the object it protects, or the memory holding them while any thread holds the lock, waits on the lock, or could initiate an access. Destroying such an object can lead to undefined behavior, use-after-free, or hard-to-reproduce bugs.

A safe shutdown sequence typically includes:

1. Mark the object or service as closing to reject new work.
2. Signal waiting threads that they should exit or finish pending work.
3. Wake threads waiting on conditions if condition variables are used.
4. Wait for threads to terminate via `join` or the corresponding lifecycle mechanism.
5. Only after no operation can possibly access the object, free data and mutexes.

For example, a service with worker threads reading a queue must not destroy the queue and mutex immediately after setting a stop signal. It must confirm workers have woken up, exited their loops, and terminated before freeing resources.

### 5.5. Do Not Let References Escape the Lock Scope

Suppose a method acquires a lock and returns a reference to an element in an internal list. After the method unlocks, the calling thread uses that reference while another thread might delete or modify the list. The lock protected finding the element, not the duration of using the reference.

Safer alternatives include:

- Returning an independent copy of the data to read.
- Providing a method that executes the entire operation on the data inside the locked region.
- Using an owning object with a clearly managed lifetime paired with proper synchronization.
- Using an immutable snapshot so callers can continue reading after unlocking.

Never let a pointer or reference escape a locked region unless its user has a guarantee that the object remains alive and unmutated safely.

## 6. Scenarios That Easily Break Lock Contracts

### 6.1. Calling Callbacks While Holding a Lock

A callback may call back into the current object, acquire another lock, or wait on a thread needing the current lock. This creates deadlocks or unpredictably extends lock hold times.

If possible, copy needed data inside the locked region, release the lock, and then invoke the callback. If the callback must run while holding the lock, the contract must explicitly specify what the callback is permitted to do and which lock order must be obeyed.

### 6.2. Re-acquiring the Same Mutex

Ordinary mutexes do not allow a thread to acquire the same mutex it already holds. If function A holds the lock and calls function B, and B tries to acquire the same lock, the thread can wait on itself. This is a reentrancy deadlock.

Recursive mutexes allow the same thread to acquire a lock multiple times, yet using them can obscure tangled nested call designs. Choose them only when reentrant semantics are genuinely required and lock/unlock counts are carefully managed. Usually, split functions into a locked internal helper and a locking public wrapper, or redesign to avoid re-locking the same lock.

### 6.3. Holding a Lock While Waiting on a Condition

If a thread holds a lock and waits for an event that only another thread can produce after acquiring that same lock, the two threads block each other. With a condition variable, the waiting thread must release the mutex while waiting and reacquire it before continuing. Check the condition in a loop because threads can wake spuriously or state can change before the thread reacquires the lock.

~~~text
acquire(lock)
try:
    while not condition_is_true():
        wait(condition_variable, lock)

    consume_available_work()
finally:
    release(lock)
~~~

The `wait` function in this model releases the mutex upon entering the wait and reacquires it before returning control to the thread. Recheck the condition under the same mutex to avoid missing changes between checking and sleeping.

### 6.4. Intentional Use of Timeouts or `try_lock`

`try_lock` tests lock acquisition without blocking indefinitely; timeouts bound wait durations. They are useful when the application has a fallback path if the lock is busy. However, merely replacing `lock` with `try_lock` does not fix deadlock if the program holds one lock while repeatedly polling another without releasing what it holds.

One strategy to avoid circular waiting is attempting to acquire locks per a plan, releasing all held locks on failure, and retrying later. Pair this with suitable backoff or randomization to prevent threads from repeating in lockstep and causing livelock, where threads continually yield without completing work.

## 7. Performance and Correctness Must Be Balanced

A lock design can be correct yet still slow. When many threads contend for the same mutex, they wait on each other and most time can go to synchronization. Signs to monitor include lock wait time, lock hold time, contention counts, throughput, and latency across load levels.

Do not simply add more threads when a system is slow. If all threads contend on a single global lock, adding threads can worsen performance. Consider:

- Reducing shared-state accesses by batching local updates before merging.
- Splitting state by lock or ownership when operations are truly independent.
- Shortening critical sections and moving I/O or heavy processing outside.
- Using data structures suited to the access pattern, such as specialized queues or read-heavy/write-light structures.
- Measuring wait and hold times to identify which lock is genuinely bottlenecking.

Also distinguish lock contention from **false sharing**. False sharing happens when threads update different variables that reside on the same cache line, causing cache coherence to generate unnecessary transfers. Two variables needing no shared mutex can still degrade performance via false sharing. This is a data-layout and cache issue, distinct from a race condition.

For simple data, atomic operations can sometimes replace mutexes. However, when an invariant spans multiple fields or steps, per-field atomics may fail to protect the overall state. Choose a lock-free approach only after clearly specifying the algorithm, memory relations, and observable intermediate states.

## 8. Process for Designing and Reviewing Locks

When designing a component with shared state, follow this process:

1. **List mutable state:** identify fields read or written by multiple threads.
2. **Reduce sharing:** move data to local scope, immutability, single ownership, or message queues where appropriate.
3. **Define invariants:** record which fields and conditions must be protected as a unit.
4. **Select synchronization primitives:** mutex, read-write lock, atomic, or message passing based on access patterns.
5. **Establish lock ordering:** assign ranks or stable IDs; check all nested call paths and locked resources.
6. **Bind lifetimes:** initialize before publication, use guards to unlock, and destroy only after all threads stop accessing.
7. **Audit locked regions:** check for I/O, callbacks, waits, slow operations, and references escaping the lock.
8. **Test concurrently:** test multiple threads, operation orderings, high loads, error paths, shutdown, and restarts.
9. **Observe at runtime:** monitor lock wait times, hold times, deadlocks, starvation, and latency.

Useful code-review questions:

- Can any thread access this field without using the same mutex?
- Can any call path acquire locks in a different order?
- Does a lock-holding function call callbacks or wait on I/O?
- On exceptions or early returns, do guards release locks?
- Can the object be destroyed while workers still use or wait on the lock?
- Are references to internal data used after releasing the lock?
- Can ownership transfer or immutable data eliminate locks?

## 9. Integrated Example: Updating Two Accounts

Consider a service processing transfers between accounts. Each account has a balance and its own mutex. A transaction must check the source balance, debit the source, and credit the destination as a consistent operation.

Locking only the source account allows another thread to read or update the destination account mid-transaction. Locking in transfer direction allows A-to-B and B-to-A transfers to deadlock. Destroying an account while a transaction runs allows mutexes and balances to be accessed after their lifetimes end.

A safe design combines these principles:

- Each account owns a mutex protecting its own balance.
- Two-account transactions acquire both mutexes in stable identifier order.
- Both balances are checked and updated inside the same locked region.
- Guards automatically release both locks when the function exits or errors.
- Account objects are kept alive for the entire duration of the transaction.
- Service shutdown stops accepting new transactions, waits for in-flight transactions to finish, and only then destroys accounts.

When these conditions hold, two independent transactions can run concurrently if they involve disjoint account pairs; transactions sharing an account serialize on the relevant locks. This is an intentional trade-off between consistency and parallelism.

## 10. Key Points to Remember

Reducing shared state shrinks contention points and makes systems easier to reason about. When mutable data must be shared, locks must protect clear invariants and all threads must follow the same access protocol. When multiple locks are needed, a consistent global order eliminates the circular wait that causes deadlock.

Lock lifetimes are tightly coupled to the lifetimes of data and the threads using it. Initialize before publishing, release automatically by scope, never let references outlive lock protection, and free objects only after all threads stop accessing them. Combining these principles keeps multithreaded systems correct, scalable, and safely stoppable.

### Self-Check Questions

1. Why can immutable data be read by multiple threads without mutexes protecting reads?
2. How does splitting one coarse lock into multiple fine locks improve concurrency, and what new risks does it introduce?
3. Describe a scenario where two threads acquiring two mutexes in reverse order causes deadlock.
4. Why can global lock ordering break the circular wait condition?
5. What bug can occur when a function returns a reference to internal data after releasing a mutex?
6. Why must all workers finish before destroying an object containing a mutex?
7. Which exit paths of lock-holding code do RAII or `try`/`finally` help handle?
8. Distinguish lock contention from false sharing.
