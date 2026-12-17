# Priority Inversion, Lock Contention, and Lock Convoys

When multiple threads access a shared resource concurrently, programs commonly use locks or synchronization mechanisms to protect state. Yet locks affect more than correctness. They also impact wait time, responsiveness, and CPU utilization. A high-priority thread can be forced to wait on a low-priority thread holding a lock; many threads can contend over the same lock; or a freshly woken thread may wait again because another thread grabbed the lock first.

Three phenomena must be distinguished:

- **Priority inversion:** a high-priority thread is blocked indirectly by a low-priority thread, sometimes because a medium-priority thread keeps occupying the CPU so the lock holder cannot run to release the lock.
- **Lock contention:** multiple threads attempt to acquire the same lock around the same time, forcing some threads to wait.
- **Lock convoy:** a group of threads queue on the same lock; upon release, waking and transferring ownership across threads creates an extended waiting chain that degrades throughput.

This lesson belongs to the **Synchronization** chapter of the **RUNTIME_FUNDAMENTALS** module. "Runtime" in this scope refers to the runtime of **programs and software in general**, not tied to a single programming language. These phenomena can appear in multithreaded applications, operating systems, runtimes, services, and real-time systems. Specific mutex implementations, schedulers, and priority policies depend on the platform.

## 1. Why Are Locks and Synchronization Needed?

Multiple threads can concurrently access shared state such as:

- Counters or balances.
- In-memory data structures.
- Work queues.
- Allocator or runtime metadata.
- I/O resources, devices, or connections.

Without synchronized read/write rules, data can suffer races, lost updates, or inconsistent state.

A **mutex (mutual exclusion lock)** generally ensures at most one thread owns the lock and may enter its critical section at a time. Other threads must wait until the lock is released.

~~~text
lock(shared_state)
    read shared_state
    update shared_state
unlock(shared_state)
~~~

This snippet is pseudocode. The goal is protecting a region requiring logical atomicity. However, each acquire and release carries overhead: state checks, metadata updates, memory synchronization, queueing threads, waking threads, and rescheduling.

Locks are vital for correctness, yet poor lock design introduces latency and limits scalability.

## 2. What Is Priority Inversion?

**Priority inversion** occurs when a high-priority thread must wait on a low-priority thread, causing the system's intended priority order to stop reflecting actual forward progress.

A classic scenario involves three threads:

- **L (Low):** low priority, currently holding mutex M.
- **H (High):** high priority, needs mutex M and therefore blocks.
- **M (Medium):** medium priority, does not need mutex M yet remains runnable.

Sequence of events:

1. L acquires mutex M and begins its critical section.
2. H becomes runnable, needs M, and blocks because L holds the lock.
3. M becomes runnable.
4. Because M outranks L, the scheduler runs M and can preempt L.
5. L gets no CPU time, so it cannot finish its critical section and release M.
6. H remains blocked despite having higher priority than both M and L.

~~~mermaid
sequenceDiagram
    participant L as L: low priority
    participant H as H: high priority
    participant M as M: medium priority
    L->>L: L acquires mutex M and holds lock
    H->>L: H requests mutex M
    L-->>H: H blocks, waiting for lock
    M->>M: M becomes runnable and executes
    Note over L,H: L lacks CPU to release lock
    Note over H,M: H waits despite highest priority
    M-->>M: M completes or blocks
    L->>L: L resumes, finishes critical section
    L-->>H: L releases mutex M
    H->>H: H acquires lock and continues
~~~

This is priority inversion: H's work is delayed by M because M prevents L from running. M never touches the lock H needs, yet still stretches H's wait time.

## 3. Why Is Priority Inversion Dangerous?

Priority inversion makes a critical thread's completion time depend on lower-priority threads' activity. In real-time systems or systems with strict latency targets, this can cause missed deadlines.

Examples:

- A high-priority device-control thread needs a lock guarding device state.
- A low-priority background thread updates that state while holding the lock.
- A medium-priority logging or UI thread consumes CPU.
- The device-control thread cannot proceed until the background thread runs again and releases the lock.

Without bounded wait times, worst-case response time analysis becomes difficult. A high-priority thread can be delayed far longer than the actual critical section duration.

### 3.1. Direct vs. Indirect Priority Inversion

- **Direct priority inversion:** H waits on a lock held by L; wait duration includes at least the time L needs to finish and release the lock.
- **Indirect priority inversion:** one or more intermediate threads like M keep L from running, extending H's wait even though those threads do not need the lock.

In indirect inversion, delay can depend on the workload of many unrelated threads and is much harder to predict.

### 3.2. Priority Inversion Is Not Deadlock

Priority inversion and deadlock are distinct:

| Phenomenon | Characteristics |
| --- | --- |
| **Priority inversion** | High-priority thread is delayed by a low-priority thread via locks or scheduling. Threads can still proceed once conditions shift. |
| **Deadlock** | A group of threads wait on each other in a dependency cycle; no thread in the cycle can advance on its own to break the wait. |
| **Starvation** | A thread repeatedly fails to obtain resources or CPU because other threads always take precedence. |
| **Lock contention** | Multiple threads compete for the same lock; a contention state, not necessarily a bug or deadlock. |

A system can experience several at once. Prolonged lock contention can cause starvation; priority inversion can arise while a thread waits on a lock; deadlock can halt part of a system completely.

## 4. Priority Inheritance

**Priority inheritance** temporarily boosts the priority of a thread holding a lock so it can run and release the lock sooner.

In the L, H, and M example:

1. L holds mutex M.
2. High-priority H blocks requesting mutex M.
3. The system detects L owns the lock H is waiting on.
4. L's effective priority is raised to at least H's priority per policy.
5. L can be scheduled ahead of M.
6. L finishes its critical section and releases the lock.
7. H acquires the lock; L's temporary priority is restored according to remaining waiters/locks.

~~~mermaid
flowchart TD
    A["Low-priority L holds mutex"] --> B["High-priority H waits for mutex"]
    B --> C["Priority inheritance boosts L's effective priority"]
    C --> D["L runs ahead of medium-priority M"]
    D --> E["L finishes critical section and releases lock"]
    E --> F["H acquires mutex and proceeds"]
    F --> G["L's temporary priority restored per remaining state"]
~~~

Priority inheritance does not grant H the lock instantaneously. It lets the lock holder run sooner to shorten how long the lock stays held.

### 4.1. Base Priority vs. Effective Priority

A thread can have:

- **Base priority:** its originally configured priority level.
- **Effective priority:** the priority the scheduler currently uses, which can shift due to inheritance or other policies.

Once no waiters require priority inheritance, effective priority reverts to base priority or to a level inherited from another lock the thread still holds.

### 4.2. Chained Priority Inheritance

A thread may hold lock A while waiting on lock B held by another thread. If a high-priority thread waits on A, priority may need to propagate down the ownership chain:

~~~text
H waits for Lock A owned by L1
L1 waits for Lock B owned by L2

H's priority may propagate:
H -> L1 -> L2
~~~

This is a **priority inheritance chain**. The system must update effective priorities across all involved owners so the tail of the chain can run and unwind resource holdings.

### 4.3. Limits of Priority Inheritance

Priority inheritance mitigates one form of inversion without solving everything:

- Does not algorithmically shorten critical sections.
- Does not prevent deadlocks.
- Cannot guarantee release if the owner hangs or blocks indefinitely on I/O.
- Adds waiter tracking and priority update overhead.
- Works only if the mutex, runtime, and scheduler support and enable it properly.
- Does not resolve contention among threads of equal priority.

Inheritance must therefore pair with short critical sections, avoiding unnecessary blocking, and proper timeouts/error policies.

## 5. Priority Ceiling Protocol

**Priority ceiling** refers to a family of synchronization protocols designed to bound priority inversion and aid wait-time analysis in prioritized systems. Each mutex or resource is assigned a ceiling based on the highest priority of any thread that might use that resource.

Depending on the variant, when a thread acquires the lock, its effective priority may rise to that ceiling; some protocols also enforce eligibility rules before allowing a thread to enter a critical section.

Goals:

- Reduce the chance of medium-priority threads delaying high-priority threads via lock owners.
- Bound lock waiting chains and certain deadlock forms within the corresponding protocol model.
- Enable worst-case blocking bounds analysis in real-time systems.

Never assume all mechanisms called "ceiling" behave identically. Variants such as immediate ceiling and original priority ceiling protocols follow different rules. Consult documentation for the specific RTOS or system in use.

### 5.1. Conceptual Example

Suppose mutex M may be used by threads of priorities 3, 5, and 8. M's ceiling is set to the highest priority among them. When a thread acquires M, the protocol can raise its effective priority to the ceiling to prevent unrelated threads from preempting in ways that trigger priority inversion.

Numbers merely illustrate priority order; some systems use smaller numbers for higher priorities. Verify the convention of the specific scheduler.

## 6. What Is Lock Contention?

**Lock contention** happens when multiple threads want ownership of the same lock over overlapping intervals. One thread obtains the lock; the others must wait, spin, or queue depending on the implementation.

Contention increases when:

- Many workers frequently access the same shared structure.
- Critical sections are long.
- A lock guards too wide a data scope.
- A thread holds a lock across I/O or high-latency operations.
- Update frequency is high.
- Worker count exceeds CPU capacity or floods concurrent requests.
- One global lock guards many unrelated operations.

Example:

~~~text
Worker 0 ----\
Worker 1 -----\
Worker 2 ------> [ one shared mutex ] ---> shared state
Worker 3 -----/
Worker 4 ----/
~~~

Even if each worker holds the lock for only a few instructions, acquiring it millions of times adds significant wait time. If critical sections are long, one worker can stall all others substantially.

### 6.1. Contention vs. Uncontended Lock Cost

An uncontended mutex can take a very short fast path: check and acquire atomically. Once held, the slow path may need to:

- Enqueue the thread on a wait queue.
- Transition the thread to blocked state.
- Invoke the scheduler or OS primitive.
- Wake the thread when released.
- Re-contend for lock ownership.

The slow path under contention costs far more than an uncontended lock acquisition.

### 6.2. Critical Section Length and Frequency

Contention depends on both lock hold duration and acquisition frequency. A brief critical section called at extreme frequency can still build queues.

Conversely, a long critical section used rarely by a single thread may produce negligible contention. Measure actual workloads rather than merely counting mutexes.

## 7. What Is a Lock Convoy?

A **lock convoy** is a condition where multiple threads queue behind a lock and repeatedly take turns acquiring it. When the holder unlocks, a waiter is woken or selected while others keep waiting. If this repeats with heavy scheduling/wakeup overhead, throughput can collapse and overall latency rise.

A common pattern:

1. Multiple workers wait on a mutex.
2. One worker is woken upon release.
3. The woken worker may still wait for CPU or re-contend for the lock.
4. The scheduler switches back and forth among workers.
5. Ownership keeps cycling while many workers remain queued.

~~~mermaid
flowchart TD
    A["Multiple workers request same mutex"] --> B["One worker holds lock"]
    B --> C["Remaining workers queue up"]
    C --> D["Lock is released"]
    D --> E["A waiter is woken / contends"]
    E --> F{"Acquired lock?"}
    F -- "Yes" --> G["Worker runs critical section"]
    F -- "No" --> C
    G --> D
~~~

A convoy does not necessarily mean the mutex implementation is broken. It usually signals that a synchronization point has become a focal bottleneck where wakeup/scheduling overhead consumes significant time.

### 7.1. Lock Convoys vs. Thundering Herd

**Thundering herd** occurs when many threads or processes are woken simultaneously for a single event or resource, yet only one or a few can proceed. The rest must go back to sleep or contend fruitlessly.

Some lock implementations wake one waiter; others wake multiple waiters depending on primitive and policy. When too many threads wake at once to fight over one lock, scheduling and cache traffic spike.

Lock convoys and thundering herds can relate, yet are not synonymous:

- Convoys emphasize the chain of threads waiting and passing lock ownership around.
- Thundering herds emphasize waking many parties simultaneously for a scarce resource opportunity.

### 7.2. Fairness vs. Throughput

A fair mutex can serve waiters roughly in FIFO or queued order. This reduces starvation, though it can lower throughput if the head waiter is not yet running or its CPU is busy.

An unfair mutex can let a newly arriving thread grab a just-released lock ahead of older sleeping waiters. This sometimes raises throughput because an already-running thread preserves cache locality, at the risk of delaying queued waiters longer.

No policy is universally best. Weigh fairness, latency, throughput, and deadline needs.

## 8. How Can the Three Phenomena Combine?

Priority inversion, lock contention, and lock convoys describe different dimensions:

| Phenomenon | Focus | Diagnostic Question |
| --- | --- | --- |
| **Priority inversion** | Relationship between priorities and lock ownership | Why is a high-priority thread blocked by a low-priority thread? |
| **Lock contention** | Many threads competing for one lock | Which lock has high waiter counts or long wait times? |
| **Lock convoy** | Chain of waiting, waking, and ownership handoff around a lock | Why are many workers continuously waiting and handing off with low throughput? |

One global lock can create contention. If a high-priority waiter blocks on a low-priority owner and a medium-priority thread preempts the owner, priority inversion emerges. If dozens of waiters continually wake and re-queue, a convoy can form simultaneously.

## 9. Design Causes That Commonly Create Contention

### 9.1. One Lock Guarding Too Much Data

If a single mutex protects an entire large structure, independent operations on unrelated parts still serialize behind each other. Overly broad lock scope limits concurrency.

### 9.2. Holding Locks During I/O Waits

A thread acquires a lock and then calls a network service, reads files, or waits on hardware. Meanwhile, other threads cannot access the protected resource even though the in-memory work needing the lock is done.

### 9.3. Doing Heavy Work Inside Critical Sections

Long computations, memory allocations, logging, or calling external callbacks while holding a lock stretch hold duration and introduce unpredictable dependencies.

### 9.4. Updating Global State Too Frequently

A shared counter, registry, or queue updated on every step becomes a hotspot. Adding more workers drives up lock demand proportionally.

### 9.5. Nesting Multiple Locks

Holding lock A while waiting for lock B stretches A's hold duration. If another thread acquires B then waits for A, deadlocks can follow. Even without deadlocks, lock chains increase wait time and complexity.

## 10. Reducing Lock Hold Time

An often effective measure is moving work that does not need protection outside the lock.

Before:

~~~text
lock(state)
    read state
    perform_expensive_calculation()
    call_external_service()
    update state
unlock(state)
~~~

After extracting unprotected work:

~~~text
lock(state)
    snapshot = copy_required_fields(state)
unlock(state)

result = perform_expensive_calculation(snapshot)
call_external_service(result)

lock(state)
    apply_update_if_still_valid(state, result)
unlock(state)
~~~

The second approach shortens hold duration, though it must handle state changing between the snapshot and the final update. Version checks, optimistic validation, or retries may be required.

Never move work outside a lock if doing so breaks required atomicity. Identify which invariants must remain protected end-to-end.

## 11. Strategies to Reduce Lock Contention

### 11.1. Narrow Lock Scope

Protect only the data and operations that genuinely require synchronization. Avoid wrapping an entire function in one lock when only a few reads/writes need protection.

### 11.2. Sharding or Lock Striping

Partition state into independent shards, each with its own lock. Workers accessing different shards progress concurrently.

The trade-off is that multi-shard operations require a defined lock acquisition order; many locks also increase metadata and complexity.

### 11.3. Per-Thread or Per-Worker State

Each worker updates local data and merges results at defined intervals. This keeps shared updates off the hot path, while requiring careful handling of aggregate reads and local state lifetimes.

### 11.4. Read-Write Locks

When reads dominate writes, an RW lock lets multiple readers proceed concurrently while writers take exclusive control.

However, RW locks carry higher management overhead than simple mutexes in some workloads; writers can starve under continuous readers, or readers wait on writers depending on policy. Benchmark against real read/write ratios.

### 11.5. Immutable Snapshots and Copy-on-Write

If data is frequently read and rarely updated, create immutable snapshots so readers access data without long locks. On updates, build a new version and publish it safely.

The trade-off is copy cost, memory usage, and reclaiming older versions safely.

### 11.6. Message Passing and Single-Owner

Instead of multiple threads locking a structure, assign ownership to one worker/actor. Other threads send update requests via messages.

This removes direct lock sharing at the cost of queueing, communication overhead, and backpressure management. If the single owner falls behind, the queue can become the bottleneck.

### 11.7. Atomic Operations

Simple updates like incrementing a counter can replace mutexes with atomics when semantics fit. However, atomics cannot replace locks when protecting multi-variable or multi-step invariants.

Atomic contention can still run high if many cores hammer the same cache line. Sharding or local accumulation may still be needed.

## 12. Mitigating Priority Inversion Risk

### 12.1. Use Priority-Inheritance Mutexes When Needed

In systems with explicit thread priorities—especially real-time systems—select primitives supporting priority inheritance if latency or worst-case blocking requires it.

Verify:

- Does the mutex support that protocol?
- Is the protocol enabled at initialization?
- Is chained inheritance supported?
- What are the priority restoration rules?
- Are there limits on mutex types or usage contexts?

### 12.2. Use Priority Ceiling When Modeling Permits

Priority ceiling helps bound blocking in systems with well-known resource sets and thread priorities. Set ceilings accurately across all threads using the resource and obey the RTOS/OS protocol.

### 12.3. Keep Critical Sections Short and Bounded

Avoid I/O, event waits, potentially blocking allocations, or uncontrolled code while holding locks. In real-time systems, establish analyzable upper bounds on lock hold durations.

### 12.4. Avoid Sharing Locks Unnecessarily Across Priority Tiers

Separate data by priority level, or pass messages/queues between background threads and real-time threads. This prevents critical threads from blocking behind background state holders.

### 12.5. Do Not Use Spinlocks for Critical Sections That Can Block

Spinlocks keep waiting threads burning CPU. If the owner gets preempted or blocks on I/O, waiters waste CPU without speeding up lock release. Spinlocks fit only ultra-short regions with controlled execution and preemption conditions.

## 13. Fairness, Starvation, and Mutex Policies

Mutexes can implement different waiter selection policies:

- **FIFO-like fairness:** longest-waiting thread may be prioritized.
- **Priority-based wakeup:** highest-priority waiter is chosen first.
- **Unfair / barging:** newly arriving threads can take the lock ahead of waiting threads.
- **Adaptive mutex:** spins briefly before blocking if the lock remains unavailable.

Policies affect throughput, latency, and starvation:

| Policy | Potential Benefit | Trade-Off |
| --- | --- | --- |
| FIFO-like | Predictable ordering, reduces some starvation | Can lower throughput if front waiter is not yet running. |
| Priority-based | Suits prioritized workloads | Low-priority threads may wait long if high-priority ones keep arriving. |
| Unfair | Exploits cache locality and cuts handoff overhead | Older waiters can be delayed. |
| Adaptive spin-then-block | Avoids sleep/wake when lock frees quickly | Spinning wastes CPU if owner does not run soon. |

Never assume a mutex is fair or priority-ordered unless the API documentation guarantees it.

## 14. Lock Convoys and Wakeup Costs

When a lock is released, the runtime/OS wakes one or more waiters. A woken thread still needs CPU to run and retry acquisition. If CPUs are busy, it sits in the run queue; if another thread grabs the lock first, the woken waiter goes back to waiting.

A handoff cycle can involve:

1. Owner calls unlock.
2. Primitive updates lock state.
3. A waiter is woken up.
4. Scheduler moves the waiter to runnable state.
5. Waiter gets scheduled onto a CPU.
6. Waiter attempts to acquire the lock.
7. If acquired, waiter becomes owner; otherwise it returns to the queue.

When critical sections are very short, wakeup and scheduling costs can dwarf the protected work itself.

### 14.1. Reducing Unnecessary Wakeups

Design approaches:

- Wake only as many waiters as newly freed resource units permit.
- Use semaphores or counting primitives when multiple resource slots exist rather than one mutex.
- Batch multiple updates under one lock acquisition.
- Use queues with workload-appropriate handoff mechanics.
- Avoid waking all workers when only one can advance.

Primitive choice must preserve semantics. Do not swap a mutex for a semaphore solely to cut wakeups if an exclusive invariant must hold.

## 15. Deadlocks and Lock Ordering

Reducing contention must never compromise safety rules when taking multiple locks.

Classic deadlock:

~~~text
Thread A: lock(L1) -> wait for L2
Thread B: lock(L2) -> wait for L1
~~~

Each thread holds one lock and waits for the other. Neither can progress to release its held lock.

Define a global acquisition order—such as always acquiring L1 before L2. All threads obeying the same order avoid this wait cycle across those locks.

Priority inheritance does not fix deadlocks. It can boost owners' priorities, yet cannot break a dependency cycle where no thread can unlock.

## 16. Example: A Global Lock in a Worker Pool

Suppose a service uses multiple workers handling requests. Every worker updates a shared registry:

~~~text
function process_request(request):
    result = compute(request)

    lock(registry_mutex)
        registry.add(result)
        update_global_statistics(result)
        write_audit_record(result)
    unlock(registry_mutex)

    return result
~~~

If `write_audit_record` performs I/O or waits on an external service, the mutex remains held long. Other workers cannot update the registry even though adding to it is tiny.

One design alternative:

~~~text
result = compute(request)
audit_message = build_audit_message(result)

lock(registry_mutex)
    registry.add(result)
    update_global_statistics(result)
unlock(registry_mutex)

audit_queue.submit(audit_message)
~~~

Audit writing moves to a separate queue. Semantics must be verified: if audits must persist durably before returning a response, the queue needs acknowledgements or a matching commit mechanism. Separating I/O out of the lock cuts hold time without sacrificing business guarantees.

## 17. Example: Priority Inversion in a Device Controller

A device uses three threads:

- Thread H handles control events with tight deadlines.
- Thread L updates device configuration under a mutex.
- Thread M processes telemetry at medium priority.

If H needs the mutex held by L, H waits. If M stays continuously runnable and outranks L, L may never run to release the lock. H is delayed even though control events are the highest-priority work.

Mitigations:

- Use mutexes with priority inheritance or ceiling protocols if platform-supported.
- Keep configuration-update critical sections brief and free of I/O.
- Separate telemetry data from control state.
- Route update requests via a message queue to a single state-owning thread.
- Measure worst-case blocking time and test deadlines under competing load.

Do not merely raise H's priority. While H is blocked on a lock, raising H's priority does not make owner L run faster; you must address the relationship among owner, waiter, and scheduler.

## 18. Measuring Contention and Convoys

To pinpoint bottleneck locks, measure from multiple angles:

| Metric | Meaning |
| --- | --- |
| **Lock wait time** | Total or distribution of time threads wait for a lock. |
| **Lock hold time** | How long a thread holds the lock. |
| **Waiter count** | Threads waiting on a lock at observation time. |
| **Acquisition rate** | Frequency of lock acquisitions. |
| **Wakeup / handoff count** | Count of wakeups and ownership transfers around a lock. |
| **Owner thread** | Which thread holds the lock when waiters block. |
| **Owner scheduling delay** | Time owner sits runnable before getting CPU. |
| **Priority distribution** | Priorities of owners and waiters. |
| **CPU utilization / run queue** | Whether owner or waiters are waiting for CPU. |
| **Throughput / tail latency** | End impact on work and users. |

### 18.1. Distinguishing Wait Time from Hold Time

If hold time is high, check whether the critical section does too much work or blocks on I/O. If hold time is low yet wait time is high, acquisition rates, waiter counts, or scheduling/wakeup overhead may be high.

If a low-priority owner blocks a high-priority waiter, investigate priority inversion. If many waiters repeatedly wake and re-sleep, inspect for lock convoys or thundering herds.

### 18.2. Using Tracing and Profiling

Tools can capture:

- Lock acquire/release events.
- Block/unblock timestamps.
- Thread scheduling and context switches.
- Call stacks at lock acquisition.
- Lock owner or lock address.
- CPU priority and owner runnable duration.

Event names and granularity depend on the OS/runtime. Instrumentation itself adds overhead; configure appropriately and avoid drawing absolute conclusions from heavily instrumented runs.

## 19. Diagnostic Workflow

When a service slows down or high-priority threads miss deadlines, walk through:

1. **Identify the symptom:** throughput drop, p99 spike, missed deadlines, or blocked thread group?
2. **Locate hot locks:** which lock has many waiters or high cumulative wait time?
3. **Measure hold time:** how long does the owner hold it and what runs inside?
4. **Identify the owner:** which thread holds the lock while waiters block?
5. **Compare priorities:** does the owner have lower priority than waiters or intermediate threads?
6. **Check the scheduler:** is the owner runnable yet starved of CPU?
7. **Check lock chains:** is the owner waiting on another lock?
8. **Spot convoys:** are waiters waking repeatedly without winning the lock?
9. **Check load:** are worker counts, CPU quotas, run queues, or I/O slowing the owner?
10. **Apply controlled changes:** shorten critical sections, shard, enable inheritance, or switch primitives if semantics permit.
11. **Re-measure:** confirm throughput, tail latency, and correctness improved.

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| High-priority thread waits on low-priority owner | Priority inversion | Inspect owner, waiter, intermediate threads, and inheritance support. |
| Many workers wait on one global lock | Lock contention | Measure wait/hold times and locate centralized update hotspots. |
| Waiters wake and go back to sleep | Convoy, barging, or thundering herd | Check wakeups/handoffs and mutex policy. |
| High CPU with little forward progress | Spin contention or tight critical-section loops | Profile spin loops, atomics, and lock acquisitions. |
| Owner holds lock during I/O | Critical section contains blocking ops | Move I/O outside protected region if semantics permit. |
| One waiter waits very long despite frequent releases | Starvation or unfair mutex | Inspect fairness, priorities, and waiter ordering. |
| Threads wait in a cycle | Deadlock | Build wait-for graph and check lock ordering. |
| Latency rises as workers increase | Contention/convoy/oversubscription | Compare queue depth, wait times, and throughput. |

## 20. Selecting Synchronization Primitives by Need

| Primitive / Pattern | When Appropriate | Notes |
| --- | --- | --- |
| **Mutex** | Single thread needs exclusive state access | Control hold time and ownership. |
| **Priority-inheritance mutex** | Prioritized systems needing reduced inversion | Must be supported/configured by platform. |
| **Priority-ceiling protocol** | Real-time systems with analyzable resources and priorities | Must adhere to the exact protocol variant. |
| **Read-write lock** | Many readers, few writers | Watch for writer/reader starvation and overhead. |
| **Semaphore / counting primitive** | Managing finite resource or slot counts | Do not replace mutexes when exclusive invariants apply. |
| **Condition variable / event** | Waiting for a state condition to change | Always recheck conditions upon waking. |
| **Atomic operation** | Small state updates with matching semantics | Do not replace locks for multi-step invariants. |
| **Message passing / single owner** | Avoiding multi-thread state mutation | Queues and owners can still become bottlenecks. |
| **Sharding / per-worker state** | Partitionable independent state | Requires merging and local data lifecycle management. |

Never choose primitives solely by name or performance hype. Understand semantics, fairness, memory ordering, blocking behavior, and priority-inheritance support of the concrete API.

## 21. Common Misconceptions

**"High-priority threads always run ahead of low-priority threads."** False. If a high-priority thread blocks on a lock, it cannot run; the lock-holding thread must run to release it.

**"Raising the waiter's priority fixes priority inversion."** False. The waiter is blocked; you must affect the owner or change the lock design.

**"Priority inheritance eliminates lock contention."** False. It only lets the owner run at higher effective priority when needed; other waiters still wait.

**"Priority inheritance solves deadlocks."** False. It does not break cyclic lock dependencies.

**"Lock contention is always a bug."** False. Modest contention is a normal cost of protecting state. It becomes a problem when it creates a bottleneck or violates latency targets.

**"Smaller critical sections are always better."** They must be short while still protecting invariants. Over-splitting locks increases complexity and deadlock risk.

**"Lock convoy and thundering herd are the same phenomenon."** False. They can relate, yet highlight different aspects of queueing and wakeups.

**"FIFO mutexes always yield the highest throughput."** False. Strict fairness can raise handoff overhead or let a delayed head waiter block others.

**"Spinlocks are faster than mutexes."** Not always. When owners are preempted or critical sections are long, spinlocks waste substantial CPU.

**"Atomics can replace every mutex."** False. Atomics fit single operations; multi-step or multi-variable invariants may still need locks.

## 22. Self-Check Questions

**Scenario 1.** Low-priority thread L holds a lock; high-priority H waits for it; medium-priority M needs no lock yet runs continuously. Why is H delayed?

M preempts L so L cannot run to release the lock. H is blocked on L's lock, so medium-priority work indirectly delays high-priority work. This is priority inversion.

**Scenario 2.** How does priority inheritance help in the scenario above?

When H waits on L's lock, the system temporarily boosts L's effective priority so L runs ahead of M, completes its critical section, and releases the lock. H can then continue.

**Scenario 3.** Multiple workers wait on one mutex, waking, acquiring, and releasing in turn. Which phenomenon should be examined?

Lock contention; if repeated queueing, wakeups, and handoffs incur high overhead, a lock convoy may be forming.

**Scenario 4.** A mutex is released, yet the woken waiter does not run immediately. What can increase as a result?

The waiter still waits for the scheduler to allocate CPU. Repeated wakeups and context switches can worsen wakeup/scheduling overhead and convoys.

**Scenario 5.** One thread holds lock A and waits for B; another holds B and waits for A. Can priority inheritance fix this automatically?

No. That is deadlock from a wait cycle. Lock ordering or ownership design must change to break the cycle.

**Scenario 6.** Wait time is high while hold time is low. What should you inspect?

Inspect acquisition frequency, waiter counts, scheduling/wakeup overhead, fairness, barging, and multiple workers hammering hot state.

**Scenario 7.** Why avoid performing network I/O inside a critical section?

I/O has unpredictable latency and can block long, keeping locks held while other threads stall. Move I/O outside protected regions whenever business invariants allow.

## Summary

**Priority inversion** stems from interactions among priorities, lock owners, and the scheduler; priority inheritance or priority ceiling can bound blocking on platforms supporting those protocols. **Lock contention** is competition when multiple threads need a lock concurrently; **lock convoys** are chains of waiting, waking, and ownership handoff where scheduling overhead can overwhelm useful work.

Mitigating these issues requires identifying owners and waiters, measuring hold and wait times, shortening critical sections, avoiding I/O under locks, partitioning state, picking fitting primitives, and enforcing lock ordering. For prioritized or deadline-sensitive workloads, also examine priority inheritance, ceiling protocols, and worst-case blocking. **Good synchronization protects correctness while bounding wait times**, rather than merely preventing concurrent data access.
