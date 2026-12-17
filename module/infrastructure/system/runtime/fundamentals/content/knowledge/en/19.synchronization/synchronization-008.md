# Lock Ordering, Lock Scope, and Deadlock Prevention

## 1. Why Does Lock Ordering Matter?

When multiple threads access shared data concurrently, locks restrict how many threads can enter a critical section at the same time. However, a program can use every individual lock properly and still stall if threads acquire multiple locks in inconsistent orders or hold locks too long.

For example, Thread A holds lock L1 and waits for L2; Thread B holds L2 and waits for L1. Neither can continue to release the lock it holds. This state is **deadlock**. Another system might not deadlock yet still respond sluggishly because locks are held across I/O waits, callbacks, or expensive work.

Synchronization design therefore must answer three questions:

- **Lock ordering:** if an operation needs multiple locks, in what order must they be acquired?
- **Lock scope:** where does holding a lock start and end?
- **Deadlock prevention:** how do we eliminate wait cycles or detect and handle them when risk arises?

This lesson belongs to the **Synchronization** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independently of Programming Languages** module. "Runtime" here refers to the runtime of programs and software in general, not specific to one programming language. Principles apply to threads, processes, workers, runtime tasks, devices, and service systems; exact locking APIs depend on the operating system, runtime, and libraries.

After this lesson, learners can:

- Describe deadlocks and the necessary conditions leading to them.
- Establish global lock ordering and apply lock hierarchies.
- Distinguish lock scope from the lifetime of protected data.
- Keep critical sections short and avoid invoking unpredictable operations while holding locks.
- Use try-lock, rollback, and backoff correctly.
- Analyze wait-for graphs, wait cycles, and deadlock detection approaches.
- Distinguish prevention, avoidance, detection, and recovery.
- Identify risks with nested locks, callbacks, condition variables, and reader-writer locks.

## 2. What Does a Lock Protect?

A lock typically protects an **invariant**—a condition that must always hold for shared state. For example, a queue structure might have `head`, `tail`, and `count`; when updating one field, the others must be updated consistently so the structure does not corrupt.

A lock protects more than a single variable. It can protect:

- Multiple fields that must transition together as a consistent state.
- A data structure with internal links or indices.
- Relationships between data and metadata.
- A rule that only one thread may perform an operation at a time.

~~~text
Without lock:
Thread A reads count
Thread B reads count
Thread A updates head and count
Thread B updates tail and count
=> queue invariant can be broken

With lock:
lock(queue)
    read/update head, tail, count
unlock(queue)
~~~

A lock is effective only when all relevant access paths obey the same protocol. If one thread reads or writes protected data without acquiring the lock, invariants can still be violated.

### 2.1. Lock Ownership

With standard mutexes, only one thread can own the lock at a time. The owning thread may enter the critical section; other threads wait or take the failure branch.

Other primitives carry different semantics:

- Semaphores count available slots/resources and do not necessarily tie ownership to a thread.
- Read-write locks permit multiple readers or a single writer according to policy.
- Spinlocks keep waiting threads spinning rather than sleeping.
- Distributed locks coordinate access across processes/hosts and must handle leases, timeouts, and network failures.

Do not use the word "lock" as though every primitive shares identical rules for ownership, reentrancy, fairness, and release timing.

## 3. What Is a Deadlock?

A **deadlock** is a state in which a group of execution units cannot make progress because each unit is waiting for a condition or resource that can only be released by another unit in the same group. No member in the wait cycle can advance on its own to break the impasse.

Two-mutex example:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant L1 as Lock L1
    participant L2 as Lock L2
    A->>L1: acquire
    B->>L2: acquire
    A->>L2: wait for L2
    B->>L1: wait for L1
    Note over A,B: A waits for B to release L2; B waits for A to release L1
~~~

Thread A cannot release L1 while blocked trying to acquire L2. Thread B cannot release L2 while waiting on L1. Without timeouts, cancellation, or external intervention, both remain stuck.

Deadlocks can involve mutexes, semaphores, hardware devices, connections, database transactions, queue slots, or inter-service protocols. Locks are a common example, not the sole source.

## 4. The Four Coffman Conditions

The classic model describes four conditions that must hold simultaneously for deadlock to occur in a resource system:

1. **Mutual exclusion:** resources can be used exclusively by only one unit at a time.
2. **Hold and wait:** a unit holding at least one resource waits to acquire additional resources.
3. **No preemption:** resources cannot be arbitrarily taken away from the holder; the holder must release them voluntarily per protocol.
4. **Circular wait:** a chain of units exists where each waits for a resource held by the next unit in the chain.

~~~mermaid
flowchart TD
    A["Mutual exclusion"]
    B["Hold and wait"]
    C["No preemption"]
    D["Circular wait"]
    E["Deadlock can occur"]
    A --> E
    B --> E
    C --> E
    D --> E
~~~

Under this model, eliminating at least one condition prevents that class of deadlock. This forms the basis of prevention strategies. Real-world systems do not always consist solely of simple exclusive resources, so resource types and release rules must be modeled accurately.

### 4.1. Analyzing an Example Under the Four Conditions

When A holds L1 and waits for L2, and B holds L2 and waits for L1:

- Mutual exclusion: each mutex permits only one owner.
- Hold and wait: each thread holds one mutex while requesting the other.
- No preemption: neither thread can forcibly strip a mutex from another owner.
- Circular wait: A waits on B, B waits on A.

All four conditions are present, enabling deadlock.

## 5. Global Lock Ordering

A simple and effective prevention technique is defining a **total order** across locks. Every thread acquiring multiple locks must do so in the exact same order regardless of where the operation begins.

Example convention:

\[
L_1 < L_2 < L_3 < L_4
\]

If an operation needs L1 and L3, it acquires L1 before L3. If another needs L2 and L3, it acquires L2 before L3. No thread may hold L3 and then wait for L1 or L2.

~~~mermaid
flowchart LR
    A["L1"] --> B["L2"] --> C["L3"] --> D["L4"]
    E["Op needing L1 and L3"] --> A
    A --> C
    F["Op needing L2 and L4"] --> B
    B --> D
~~~

When every wait edge points upward along the same strict order, no wait cycle can form. This is the core argument behind a lock hierarchy.

### 5.1. Application Rules

- Assign stable ranks or ordering to each lock category.
- When multiple locks are needed, sort by rank and acquire in ascending order.
- Never acquire a lower-ranked lock while holding a higher-ranked lock.
- Document any exceptions explicitly and verify them via code review or debug tooling.
- Apply the same rules across callbacks, cleanup, and error paths—not just happy paths.

Ranks can derive from resource tier, object type, or stable IDs. Avoid using memory addresses that can shift if doing so yields unstable ordering across runs.

### 5.2. Locking Two Objects of the Same Type

Transferring data from object A to object B may require locking both objects. If one thread locks A then B while another locks B then A, deadlock still happens even though both locks belong to the same class.

One solution is ordering by an immutable ID:

~~~text
first  = object with smaller ID
second = object with larger ID

lock(first)
lock(second)
    transfer data
unlock(second)
unlock(first)
~~~

Two threads operating on pair A/B acquire them in the same order and never create opposing wait edges. Ensure IDs are unique and immutable over the objects' lifetimes.

## 6. Lock Hierarchy in Layered Systems

In large applications, locks span many subsystems: configuration, caches, sessions, queues, devices, and logging. If each team picks orders independently without coordination, cross-subsystem call paths can introduce cycles.

Example hierarchy:

| Rank | Lock Group | Rule |
| ---: | --- | --- |
| 10 | Registry/global metadata | Can be acquired before object locks. |
| 20 | Container locks | Acquired after registry, before element locks. |
| 30 | Object/record locks | Acquired after container locks. |
| 40 | Local cache locks | Acquired after objects if required by protocol. |

Ranks shown are illustrative. Actual design must reflect real system dependencies.

### 6.1. Nested Calls and Hidden Lock Ordering

A function may acquire locks internally without the caller realizing it. If the caller already holds another lock, the resulting sequence can violate the hierarchy.

~~~text
caller:
    lock(L2)
    update_registry()   # internally acquires L1
    unlock(L2)

update_registry:
    lock(L1)
    ...
~~~

If the order requires L1 before L2, that call chain violates the ordering. APIs must therefore document which locks they acquire, or be structured so callers invoke them outside held locks.

Good practice separates functions expecting the caller to hold a lock from functions that acquire locks themselves, naming and documenting contracts clearly to prevent surprise nested locking.

## 7. Lock Scope

**Lock scope** is the interval between when a thread acquires a lock and when it releases it. Scope should cover exactly the operations needed to preserve invariants without spilling into work that does not need locking.

~~~text
lock(state_lock)
    check state
    update related fields
unlock(state_lock)

send logs / network calls / formatting outside lock
~~~

An overly wide lock scope shrinks concurrency and raises wait times. An overly narrow scope can expose state mid-update.

### 7.1. Critical Sections Must Protect Invariants

Do not size scope merely by line count. Determine:

- What state must appear consistent when read?
- Which operations must occur as a single atomic unit?
- Can data be prepared outside the lock and committed briefly inside?
- Can a snapshot be copied out and processed after releasing the lock?
- Could downstream callbacks or calls access the same state?

The right scope is wide enough that invariants never break. Optimizing hold duration comes only after preserving consistency.

## 8. Why Keep Critical Sections Short?

The longer a lock is held, the higher the chance other threads must wait. While waiting, workers sit idle, queues grow, and request latency increases.

Operations generally best avoided while holding a lock unless truly necessary:

- Waiting on I/O, network, devices, or timers.
- Calling remote services.
- Awaiting futures, tasks, or callbacks.
- Heavy allocations or operations with unbounded duration.
- Synchronous logging to targets that can block.
- Invoking uncontrolled external code.
- Acquiring additional locks outside the defined hierarchy.

Not every allocator or logging call is always slow; the issue is their unpredictable latency and hidden lock dependencies. If such an operation must run inside a critical section, understand its effects and prove no wait cycles arise.

### 8.1. Prepare Outside the Lock, Commit Inside

A useful pattern:

1. Read/copy needed data under the lock.
2. Release the lock.
3. Compute or perform I/O outside the lock.
4. Reacquire the lock.
5. Verify version/state still matches assumptions.
6. Commit the result briefly.

Because state can change while the lock was released, recheck versions or preconditions before committing. Never apply a stale snapshot blindly as if it remained unchanged.

## 9. Acquiring Multiple Locks Safely

When an operation needs multiple locks, several patterns apply:

### 9.1. Hierarchical Acquisition

Acquire each lock in the established rank order. This is straightforward when the whole system maintains a stable ordering.

### 9.2. All-or-Nothing Acquisition via Try-Lock

Another pattern acquires the first lock and tries subsequent ones. If a later lock cannot be obtained, release all held locks and retry later.

~~~text
loop:
    if not try_lock(L1):
        backoff
        retry

    if try_lock(L2):
        perform operation
        unlock(L2)
        unlock(L1)
        done

    unlock(L1)
    backoff
~~~

Try-lock avoids holding L1 while blocked waiting on L2, yet does not guarantee fairness. Multiple threads can repeatedly collide and back off, producing **livelock** or starvation without a sound retry strategy.

### 9.3. Backoff and Jitter

After a failure, a thread can wait an increasing duration with randomized jitter before retrying. This reduces synchronized retry collisions across threads.

Backoff needs caps, deadlines, and cancellation policies. Unbounded retries without limits prevent deadlock yet still fail to finish work.

## 10. Deadlock Prevention, Avoidance, Detection, and Recovery

Four distinct approaches:

| Strategy | Core Idea | Example |
| --- | --- | --- |
| **Prevention** | Design so at least one Coffman condition cannot arise. | Lock hierarchy eliminates circular wait. |
| **Avoidance** | Grant resources only if the resulting state stays safe under a known model. | Banker-style resource allocation using declared max demands. |
| **Detection** | Allow flexible requests and periodically search for wait cycles. | Wait-for graphs or resource allocation graphs. |
| **Recovery** | When deadlock is detected, choose a way to break the wait state. | Abort tasks, roll back transactions, preempt recoverable resources. |

### 10.1. Prevention

Prevention is often easy to apply in codebases via lock ordering, limiting held locks, avoiding hold-and-wait, or swapping primitives. The trade-off is reduced flexibility or API refactoring.

### 10.2. Avoidance

Avoidance requires knowing or estimating each task's resource demands in advance. The system grants requests only if remaining safe. This suits certain bounded-resource systems with predictable workloads, but struggles when demands shift dynamically or resources cannot be pre-declared.

### 10.3. Detection and Recovery

A system can permit dynamic allocation and inspect wait graphs. When a cycle appears, it executes recovery: killing a task, rolling back a transaction, or forcing resource release. Recovery is not always safe; actions that already caused external side effects may be impossible to roll back.

## 11. Wait-For Graphs and Cycle Detection

A **wait-for graph** models each thread/task as a node. Directed edge A → B means A is waiting for a resource held by B. If the graph contains a cycle, the tasks in that cycle may be deadlocked under a single-instance mutex model.

~~~mermaid
flowchart LR
    A["Thread A"] --> B["Thread B"]
    B --> C["Thread C"]
    C --> A
~~~

The cycle A → B → C → A shows A waiting on B, B waiting on C, and C waiting on A. When each edge corresponds to an exclusive resource no holder in the cycle can release, this represents a deadlock.

### 11.1. Resource Allocation Graphs

A resource allocation graph represents both tasks and resources:

- Edge task → resource: task is requesting/waiting on the resource.
- Edge resource → task: resource is currently granted to the task.

With a single instance per resource type, a graph cycle is both necessary and sufficient for deadlock in the standard model. With multiple instances of a resource type, a cycle warrants deeper analysis and is not always sufficient on its own to prove deadlock.

### 11.2. Snapshots Can Miss Transient Deadlocks

Deadlocks can form and dissolve if timeouts, cancellation, or recovery mechanisms free resources. Observing zero cycles in one wait-for graph snapshot does not prove the system never deadlocks. Combine tracing, wait durations, and acquire/release histories.

## 12. Condition Variables and Unlock-While-Waiting Rules

Condition variables allow a thread to wait until a condition over shared state becomes true. Waiting coordinates releasing the mutex while sleeping and reacquiring it before returning to the caller, per API contract.

~~~text
lock(mutex)
while queue_is_empty:
    condition.wait(mutex)

item = queue.pop()
unlock(mutex)
~~~

When a producer adds an item, it updates the queue under the same mutex and notifies the condition. Consumers must check the condition in a loop because:

- Spurious wakeups may occur.
- Another thread may grab the item before the consumer resumes.
- Notification does not guarantee the condition still holds upon waking.

Avoid waiting on a condition while holding additional locks if doing so could create a cycle with the signaling thread. Analyze which locks are held, which are released, and lock order upon return from wait.

## 13. Read-Write Locks and Upgrade Deadlock Risks

Read-write locks let multiple readers hold read locks concurrently, whereas writers need exclusive access per primitive semantics. They help read-heavy, write-light workloads, though they risk starving writers or readers depending on policy.

### 13.1. Upgrading from Read to Write

A dangerous pattern occurs when two threads hold read locks and both request upgrades to write locks. Each waits for the other reader to release while both keep holding their read locks. This causes deadlock.

Solutions depending on the API:

- Release the read lock, acquire the write lock, and recheck the data.
- Use a primitive offering atomic upgrades with clear semantics.
- Use a separate lock coordinating upgrade rights so only one thread attempts to upgrade at a time.
- Switch to snapshot/versioning designs if suitable.

Releasing read before acquiring write means state may have changed in between; always recheck conditions after obtaining the write lock.

### 13.2. Writer Starvation

If new readers continually enter while a writer waits, the writer can be delayed indefinitely. Some RW locks favor writers, some favor readers, and some make no fairness guarantees. Select primitives based on workload patterns and latency requirements.

## 14. Reentrant Locks and Nested Locking

A **reentrant lock** lets the same thread reacquire a lock it already owns using an acquisition counter. This helps when nested calls reuse the same lock.

However, reentrancy does not solve multi-lock deadlocks. One thread can still hold L1 and wait for L2 while another holds L2 and waits for L1. Reentrant locks can also disguise overly wide lock scopes or subtle call dependencies.

A non-reentrant mutex can deadlock immediately if the same thread tries to reacquire it without unlocking first. Never assume mutexes are reentrant; verify the primitive type.

## 15. Aligning Lock Scope with Resource Lifetimes

Locks must be released along every exit path after a successful acquire:

- Normal completion paths.
- Error return paths.
- Early returns.
- Exceptions or runtime errors.
- Cancellation.
- Timeouts.

Some environments offer scope guards, RAII, `defer`, or equivalent constructs tying release to scope exit. Whatever mechanism is used, ensure locks are released exactly once and never released if acquisition failed.

~~~text
lock(mutex)
try:
    update state
    if error:
        return error
finally:
    unlock(mutex)
~~~

This is pseudocode. In practice, use structured cleanup abstractions so return/exception paths never skip unlocking. Never structure cleanup in a way that unlocks a mutex the current thread does not own.

### 15.1. Do Not Hold Locks Across Async Boundaries

An async operation can suspend and resume on a different worker thread. Holding a lock across `await`/`yield` can:

- Hold the resource across long I/O periods.
- Block other tasks needing the same lock.
- Violate thread-ownership rules of certain mutexes.
- Cause deadlocks when continuations require a blocked worker.

Normally, take a snapshot under the lock, release the lock before awaiting, then reacquire and revalidate state before committing. If exclusive access genuinely must span an async workflow, use primitives explicitly designed for async coordination—such as async mutexes/semaphores—and analyze cancellation and lifetimes.

## 16. Callbacks and External Calls While Holding Locks

Calling callbacks inside a critical section is risky because callbacks may:

- Call back into the object and try to reacquire the same lock.
- Acquire another lock out of order.
- Wait on I/O or tasks requiring the held lock.
- Execute uncontrolled plugin or third-party code.
- Raise errors that complicate cleanup.

A safer pattern copies the callback list or needed state under the lock, releases the lock, and invokes afterward:

~~~text
lock(registry_lock)
callbacks = copy_registered_callbacks()
unlock(registry_lock)

for callback in callbacks:
    callback(event)
~~~

If callbacks can be unregistered concurrently, copies need clear lifetime semantics: shared ownership, generation-checked handles, or waiting for active callbacks to complete. Never retain raw pointers to freed callbacks.

## 17. Lock Granularity

**Lock granularity** describes how much data a single lock protects.

- **Coarse-grained lock:** one lock covers a large state region.
- **Fine-grained lock:** multiple locks cover smaller pieces.

| Criterion | Coarse-Grained | Fine-Grained |
| --- | --- | --- |
| Initial design | Generally simpler. | More complex; requires rules across locks. |
| Parallelism | Can be low when operations share one lock. | Can be higher on independent regions. |
| Deadlock risk | Fewer multi-lock interactions, though long waits can still occur. | Increases lock-order cycle risk when taking multiple locks. |
| Management cost | Fewer locks/metadata. | More locks and synchronization operations. |
| Scalability | Can become a bottleneck. | Scales well when partitioned properly. |

Splitting locks finely is not automatically faster. Fine-grained locking can increase metadata contention, false sharing, acquire/release overhead, and testing complexity. Start from invariants and measure before splitting.

## 18. Avoiding Hold-and-Wait by Protocol Design

One prevention technique requires tasks to acquire all needed resources up front, or refrain from holding one resource while waiting for the next.

For example, if a task needs two locks and cannot get the second, it releases the first and retries. This eliminates holding one lock while waiting on another, though it risks livelock under heavy contention.

Some resources cannot be acquired upfront because needs are discovered dynamically during execution. In those cases, a lock hierarchy or transaction/rollback scheme is often more practical.

## 19. Timeouts, Cancellation, and Try-Lock

Timeouts bound how long an operation waits. However, timeouts do not solve deadlocks by themselves:

- A thread can time out yet continue holding other locks if cleanup is flawed.
- Multiple threads can time out together and retry synchronously, causing livelock.
- Overly short timeouts trigger false failures under normal load.
- Timeouts do not automatically undo external side effects already executed by a transaction.

When using try-lock or timed-lock, define:

1. On failure, which locks are currently held?
2. Are all partially acquired locks released?
3. How is partially modified state rolled back?
4. Do retries have caps and backoff?
5. On cancellation, who is responsible for releasing?

## 20. Deadlocks Beyond Mutexes

Deadlocks occur in broader system components as well:

- Two processes waiting on messages from each other.
- Two services holding resource/transaction locks while calling one another.
- A producer waiting for queue space while a consumer waits on data from another producer.
- Two tasks awaiting each other's futures/promises.
- A worker pool exhausting all workers blocked waiting on new tasks scheduled onto that very pool.
- Two transactions locking database records in opposite orders.

### 20.1. Thread-Pool Starvation Deadlock

Suppose a pool has two workers. Both workers run parent tasks, and each parent submits a child task to the same pool and blocks waiting for its result. Both workers are tied up by parents; child tasks sit queued with no free worker to run them.

This is called thread-pool starvation or thread-starvation deadlock. Fixes include avoiding blocking workers when awaiting children, using async continuations, separating pools, using work-stealing schedulers with helping, or provisioning enough workers for the load model.

## 21. Database Transactions and Deadlocks

Database transactions can hold locks across multiple rows or tables. If transaction A locks row X then Y while transaction B locks Y then X, they deadlock just like two mutexes.

Database engines usually run deadlock detectors and pick one transaction as a victim to roll back. Applications must handle deadlock errors with bounded retries and ensure operations are idempotent or protected against duplicates.

Risk drops when accessing records in a deterministic key order, keeping transactions short, and avoiding waiting on users or external services inside active locked transactions.

### 21.1. Retrying Transactions Must Not Duplicate External Side Effects

If a transaction sent an email, charged an external payment service, or wrote an external file before being rolled back, retrying the whole transaction can duplicate those effects. Use an outbox pattern, idempotency keys, distributed coordination, or compensation workflows as needed. Deadlock recovery must account for state outside the database transaction.

## 22. Detecting and Diagnosing Deadlocks

When a system hangs or certain requests never complete, gather:

- Which thread/task holds which lock?
- Which thread/task waits on which lock?
- Who owns each lock?
- Actual acquisition order across call stacks?
- Are callbacks, I/O, awaits, or queue waits occurring while holding locks?
- Are there cycles in the wait-for graph?
- Are any other tasks still making progress?
- Does the deadlock happen deterministically or only under heavy load?

### 22.1. Lock Tracing

Record events for acquire attempts, successes/failures, wait starts, releases, thread IDs, lock IDs, and stack traces. Correlating events lets tools reconstruct wait-for graphs or flag lock-order inversions.

Logging must provide enough detail without drastically altering timing. Synchronous logging inside critical sections can introduce extra contention or deadlocks if the logger uses its own locks.

### 22.2. Deadlock Detectors

A detector can track wait edges and find cycles via graph algorithms. With lock hierarchies, instrumentation can track acquired ranks and warn whenever a thread acquires a lower rank than one currently held.

Detectors do not replace sound design: they may detect issues only after stalling occurs, miss short transient windows, or impose overhead. Using them selectively in debug/test and telemetry catches bugs earlier.

## 23. Common Misconceptions

**"Using every mutex properly guarantees no deadlocks."** False. Deadlocks arise from inconsistent acquisition orders across multiple mutexes.

**"Ordering locks within each function is enough."** Insufficient if nested calls acquire hidden locks or callbacks cross into other subsystems. System-wide global ordering is needed.

**"Holding locks too long only hurts speed, not correctness/deadlock."** False. Waiting on I/O, callbacks, or other tasks while holding locks can introduce wait cycles.

**"Try-lock always prevents deadlock."** False. It prevents blocking on a single step, but retrying without backoff can cause livelock or starvation.

**"Timeouts guarantee deadlocks resolve themselves."** False. Timeouts still require cleanup and retry policies; tasks may immediately re-enter the same cycle.

**"Any cycle in a resource graph always proves deadlock."** False. With multiple instances of a resource type, a cycle alone may be inconclusive; instance counts and states must be checked.

**"Reentrant mutexes solve lock ordering."** False. They only alter same-thread reacquisition of one lock; wait cycles across multiple threads/locks remain possible.

**"Fine-grained locking always boosts performance."** False. More locks can increase overhead, contention, and deadlock risk.

**"GC or async runtimes automatically prevent deadlocks."** False. Garbage collection and task scheduling do not break resource wait cycles on their own.

## 24. Self-Check Scenarios

**Scenario A — Two Locks in Reverse Order.** Thread A acquires L1 then waits for L2; Thread B acquires L2 then waits for L1. Which Coffman condition stands out most clearly? **Circular wait**, alongside mutual exclusion, hold-and-wait, and no preemption.

**Scenario B — Lock Hierarchy.** Convention specifies L1 before L2 before L3. In what order must an operation needing L1 and L3 acquire them? **L1 then L3.**

**Scenario C — Object Pairs.** Two threads transfer data between A/B and B/A. How do you avoid deadlock? **Order both objects by a stable ID so every thread locks them in the same order.**

**Scenario D — I/O in a Critical Section.** A thread holds a state lock during a network wait. Why is this dangerous? **The lock stays held long, increasing contention and risking wait cycles if I/O completion requires the same lock.**

**Scenario E — Callbacks.** A callback runs while a registry lock is held and calls back into the registry. What is the risk? **Deadlock from reacquiring a non-reentrant mutex or violating nested lock order.**

**Scenario F — Try-Lock.** Two threads acquire L1, try L2; on failure both release L1 and retry immediately. What can happen? **Livelock or starvation due to repeated collisions.** Backoff/jitter and priority rules can help.

**Scenario G — Read-to-Write Upgrade.** Two readers hold read locks and both wait to upgrade to write locks. Why can this deadlock? **Each holds a read lock preventing the other from obtaining the write lock.**

**Scenario H — Wait-For Graph.** A waits on B, B waits on C, C waits on A. What does the graph show? **A wait cycle**, indicating deadlock in a single-instance mutex model.

**Scenario I — Worker Pool.** All workers run parent tasks and block awaiting child tasks on the same pool. Why don't children run? **No free worker remains to execute children; this is thread-pool starvation/deadlock.**

**Scenario J — Database Retries.** A transaction is chosen as a victim and rolled back. The app retries, having already sent an email prior to rollback. What is the risk? **Duplicate emails; idempotency or separating external effects via outbox/compensation is needed.**

## 25. Key Takeaways

Deadlocks typically arise when multiple units hold resources and wait on one another. The four Coffman conditions help diagnose root causes; a **lock hierarchy** prevents circular wait by requiring all threads to acquire multiple locks in a consistent order. **Lock scope** must be wide enough to protect invariants yet short enough to avoid holding locks across I/O, callbacks, awaits, or unprotected work.

When multiple locks are required, enforce global ordering or bounded try-lock/rollback/backoff protocols. Use wait-for graphs to locate cycles; distinguish prevention, avoidance, detection, and recovery. Always consider error paths, cancellation, callbacks, read-write locks, worker pools, and transactions. These principles apply to the runtime of programs and software in general, independent of programming language.
