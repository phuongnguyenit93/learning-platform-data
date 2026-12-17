# Busy Waiting, Blocking Waiting, and Choosing by Resource Hold Time

## Learning Objectives

In the **Synchronization** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independently of Programming Languages**, this lesson helps you:

1. Distinguish busy waiting (spinning) from blocking waiting (parking).
2. Understand CPU, context-switching, wake-up, and latency costs when work must wait for a resource.
3. Distinguish resource hold time, wait time, and overall processing time.
4. Choose spinning, blocking, or adaptive waiting based on lock hold time, contention level, and whether the owner can run.
5. Understand risks such as starvation, priority inversion, oversubscription, lost wakeups, and unnecessary CPU consumption.
6. Measure and tune waiting policies against real workloads rather than applying a fixed threshold to every scenario.

> **Scope:** "Runtime" in this module refers to the execution environment of **programs and software in general**, not tied to any specific programming language. Examples apply to threads, tasks, processes, locks, semaphores, and shared resources. Implementation details of spin, park, wakeup, timeout, and memory ordering depend on the runtime, operating system, compiler, and hardware.

## 1. Why Must Work Wait?

When multiple tasks need the same resource concurrently, the system must decide who uses it first and what the remaining parties do while waiting.

Examples:

- Two threads concurrently update a data structure protected by a mutex.
- Multiple workers concurrently need a slot in a connection pool.
- A task waits for data from a queue.
- A process waits for a device or I/O operation to finish.
- A thread waits for a state condition changed by another thread.

While unable to proceed, work can either:

- **Busy wait:** keep running and repeatedly check the condition.
- **Block:** yield the CPU and transition to a non-runnable state until a wake-up event or timeout occurs.

These two approaches carry different costs. Busy waiting spends CPU to minimize reaction latency; blocking saves CPU while waiting but incurs costs to put the thread to sleep and wake it back up.

Neither is universally superior. The decision depends on expected wait duration, how long the owner holds the resource, available CPUs, contention level, system load, and latency requirements.

## 2. Busy Waiting (Spinning)

**Busy waiting** is a technique where a thread keeps executing a loop to check whether a condition is satisfied or a resource is ready.

Conceptual example:

~~~text
while resource_not_ready:
    check_again()

use_resource()
~~~

If the condition changes right after another thread finishes a brief piece of work, spinning can let the waiting thread notice the change quickly without going through a full park/wakeup cycle.

### Spin Locks

A spin lock is a lock where a thread failing to acquire ownership keeps trying in a loop:

~~~text
while failed_to_acquire_lock_atomically():
    pause_or_yield_hint()

critical_section()
unlock()
~~~

In a proper implementation, lock acquisition must be atomic with appropriate memory ordering. The loop must not merely read/write an ordinary variable without synchronization, as that can cause data races or prevent observing updates under the memory model.

Hint instructions such as `pause` or processor relax on certain architectures can reduce loop pressure and improve hardware behavior. They do not turn spinning into sleeping and do not replace atomic operations.

### Advantages

- Can react rapidly when a lock is released shortly afterward.
- Avoids certain parking, scheduler handoff, and wake-up costs.
- Can be useful for very short critical sections with low contention where the owner is running on another CPU.
- Can fit ultra-low-latency environments or contexts where normal blocking is unavailable.

### Costs and Risks

- Consumes CPU throughout the entire wait duration.
- Increases heat, power draw, and pipeline/cache pressure.
- Can slow down the owner if waiters compete for CPU or memory bandwidth.
- When the lock is held long, the loop wastes many CPU cycles.
- Under oversubscription, waiters can occupy CPUs that the owner needs to run and release the lock.
- Multiple waiters spinning simultaneously can create contention on the cache line holding the lock.

Spinning is especially dangerous when resource hold time is unbounded or the owner can block, be preempted, or wait on I/O.

## 3. Blocking Waiting (Blocking / Parking)

**Blocking waiting** is when a thread signals it cannot continue and yields the CPU to the scheduler. The thread returns to runnable state only when woken up, when the condition changes, or upon timeout.

~~~text
try_acquire_resource()
    if not acquired:
        register_wait()
        park_thread()

    when woken:
        recheck_condition()
        try_acquire_resource()
~~~

While the thread is parked, the scheduler can assign CPU to other work. When the resource becomes available, an unlock, signal, completion event, or timeout moves the thread back onto the runnable queue.

### Advantages

- Does not continuously burn CPU while waiting.
- Suits waits that may be long or unpredictable.
- Allows the system to serve other work while a thread waits.
- Reduces pressure when there are many waiters or the system is oversubscribed.

### Costs and Risks

- Parking and waking incur state management, scheduler, and potentially system-call costs.
- A woken thread does not necessarily run immediately; it still waits for CPU scheduling.
- Can incur context switches and degraded cache locality.
- If the condition changes right as the thread parks, the synchronization mechanism must ensure wake-up signals are not lost.
- Waking many threads simultaneously can trigger a thundering herd and fresh contention.

Blocking does not necessarily mean every wait enters the kernel. Runtimes can manage wait queues in user space and park using OS primitives only when needed.

## 4. Comparing Spin vs. Block

| Criterion | Busy Waiting (Spin) | Blocking Waiting (Block/Park) |
| --- | --- | --- |
| CPU during wait | Keeps running loop | Yields CPU once parked |
| Reaction latency | Can be very low if condition changes soon and waiter runs | Includes wake-up and scheduler CPU allocation cost |
| Cost on long waits | High due to continuous CPU burn | Usually lower CPU consumption |
| Large waiter count | Easily causes contention and wasted CPU | Manages many waiters better, though wake-ups still have cost |
| Owner preempted | Waiter may spin while owner is not running | Waiter sleeps; scheduler can run owner or other work |
| Energy usage | Typically higher while waiting | Typically more power-efficient on longer waits |
| Appropriate cases | Very short waits, owner actively running, low contention | Long/unpredictable waits, many waiters, or CPU needed elsewhere |

Do not compare only the cost of one spin iteration against one context switch. Compare the **total cost of the entire scenario**: how long the owner holds the lock, probability of early release, park/wakeup cost, post-wakeup CPU wait time, and impact on other tasks.

## 5. Hold Time vs. Wait Time

To choose a waiting policy, distinguish:

- **Hold time:** how long a task holds a resource after acquiring it.
- **Wait time:** how long a task waits before acquiring permission.
- **Critical-section time:** time spent executing code protected by the lock; usually part of hold time.
- **End-to-end latency:** time from task start to completion, including queueing, resource waiting, processing, and I/O.

Example:

~~~text
Thread A:
    acquire lock
    update 3 fields in memory
    release lock

Thread B:
    begin waiting for lock
    ...
    acquire lock
~~~

If A's update takes only a few hundred nanoseconds or a few microseconds while the owner actively runs, spinning may pay off. If A holds the lock while reading files, calling RPCs, or waiting on another task, hold time becomes unpredictably long; spinning is generally unsuitable.

### Hold Time Does Not Always Equal Code Time Inside the Lock

An owner can be preempted mid-critical-section, take a page fault, suffer cache misses, receive interrupts, or be delayed by the scheduler. Thus, actual lock hold duration can far exceed the CPU time required to execute those instructions.

When evaluating spinning, inspect the hold-time distribution under real load rather than just averages in simple benchmarks.

## 6. Choosing Based on Hold Time and Expected Wait Time

A practical rule of thumb:

- If the resource is normally released very quickly, the owner is actively running, and the waiter has its own CPU, brief spinning can avoid park/wakeup costs.
- If hold times are long or highly variable, or the owner may block or be preempted, blocking is usually more appropriate.
- If wait time is unknown beforehand, an adaptive mechanism can spin briefly and then park.

| Scenario | Approach to Consider | Rationale |
| --- | --- | --- |
| Very short critical section, low contention | Short spin or fast-path lock | High likelihood wait finishes before parking |
| Owner running on another CPU about to release | Short spin | Waiter can grab lock rapidly without wakeup |
| Owner preempted or sharing CPU with waiter | Block/park is usually safer | Spinning can starve owner of CPU needed to proceed |
| Long or unpredictable hold time | Block/park | Avoids burning CPU while waiting |
| Many waiters contending for one lock | Block/queue-based lock or adaptive policy | Avoids all waiters spinning on one cache line |
| Fewer CPUs than runnable workers | Block/park usually beneficial | Reduces CPU competition and lets owner run |
| Very low latency required, controlled load | Experiment with spin/adaptive spin | Trades CPU and power to reduce tail latency |

Numbers like "a few microseconds" are not universal thresholds. A threshold that works well on one CPU, OS, and workload may perform poorly on another platform.

## 7. Adaptive Spinning: Spin First, Park Later

Many synchronization mechanisms use a hybrid strategy:

1. Attempt to acquire the lock via fast path.
2. If unsuccessful, spin for a bounded number of iterations or duration.
3. If still unavailable, register as a waiter and park.
4. Upon waking, try acquiring the lock again.

```mermaid
flowchart TD
    A["Attempt to acquire lock"] --> B{"Acquired?"}
    B -->|Yes| C["Enter critical section"]
    B -->|No| D["Bounded spin"]
    D --> E{"Lock released?"}
    E -->|Yes| A
    E -->|No| F["Register waiter and park"]
    F --> G["Woken up"]
    G --> A
```

Adaptive spinning capitalizes on locks that are usually released quickly without spinning forever when waits drag on.

### What Do Adaptive Thresholds Depend On?

An implementation may consider:

- Recent wait-time/hold-time history.
- Spin success counts vs. park counts.
- Effective CPU count and oversubscription level.
- Number of waiting threads.
- Whether the owner is currently running, if exposed by the runtime.
- System load and latency/throughput targets.

Not every runtime can observe the owner or leverage all these signals. Spin limits may be fixed, heuristic-driven, or internally tuned.

## 8. Why Can Spinning Slow Down the Owner?

Suppose Thread A holds a lock while Thread B spins waiting. If A and B run on two separate logical CPUs, B consumes its own CPU. However, if both contend for the same CPU or the system has only one CPU allocated:

1. B executes the spin loop.
2. A needs CPU time to finish the critical section and release the lock.
3. The scheduler may have to preempt B to run A.
4. If B keeps getting priority or many waiters spin, A's execution can be delayed.

This explains why spin locks can work well under low contention yet degrade terribly under oversubscription.

### SMT and Cache Contention

Two logical CPUs can share one physical core or microarchitectural resources. A waiter spinning on an SMT sibling can starve execution resources needed by the owner. Multiple waiters repeatedly reading the same lock cache line also generate coherence traffic.

Some spin locks use queueing so each waiter spins on its own location, reducing contention on a single cache line. However, queue locks add metadata and require careful node/lifetime management.

## 9. How Blocking, Parking, and Wakeup Work

A blocking wait mechanism typically coordinates three actions:

1. **Wait registration:** the system records that a thread/task is waiting on a condition or resource.
2. **Parking:** transitions the thread to non-runnable or suspends the task.
3. **Waking:** the party changing state emits a signal, unlock, or completion so the waiter can resume.

```mermaid
sequenceDiagram
    participant W as Waiter
    participant Q as Wait queue / runtime
    participant O as Owner
    W->>Q: Register wait
    W->>Q: Park
    O->>O: Finish and release resource
    O->>Q: Signal / wake
    Q-->>W: Move waiter to runnable
    W->>W: Scheduled onto CPU
    W->>O: Retry acquiring resource
```

Waking does not mean the waiter immediately owns the lock. It merely means the waiter can run again. Another thread may acquire the resource first, so the waiter must recheck conditions and retry.

### Spurious Wakeups and Condition Rechecking

Some primitives can wake a waiter even when the desired condition is false, or signals may arrive before state changes again. Consequently, condition waiting generally requires a loop:

~~~text
lock(mutex)
while not predicate():
    wait(condition, mutex)
use_shared_state()
unlock(mutex)
~~~

`wait` typically releases the mutex atomically upon entering sleep and reacquires it before returning, per primitive contract. After waking, code rechecks the predicate because a signal only indicates state may have changed.

Never write logic assuming "receiving a signal guarantees the condition is true" unless the API explicitly guarantees it.

## 10. Lost Wakeups: Coordination Bugs Between Checking and Parking

A **lost wakeup** happens when a waiter misses a wake-up signal because checking the condition, registering the wait, and parking were not properly coordinated.

A conceptual failure sequence:

1. Waiter checks and sees the condition is not ready.
2. Before the waiter registers its wait, the owner updates the condition and sends a signal.
3. No waiters are registered at the moment of the signal.
4. Waiter registers and parks.
5. No further signals occur; the waiter can sleep indefinitely despite the condition being true.

```mermaid
sequenceDiagram
    participant W as Waiter
    participant O as Signaler
    W->>W: Check predicate = false
    O->>O: Set predicate = true
    O->>W: Signal before W registers
    W->>W: Register wait and park
    Note over W: No more signals; waiter is stuck
```

How to avoid:

- Protect the predicate and waiting operation with the same mutex per condition variable contract.
- Use atomic wait/compare-and-park primitives such as futex-style APIs or equivalents.
- With atomic waits, follow the API's exact value-check and wake rules.
- Never split condition checking and sleep registration without a protocol closing the gap between the two steps.

## 11. Condition Variables, Semaphores, and Atomic Waits

Different primitives carry different semantics:

| Primitive | Purpose | Mental Model |
| --- | --- | --- |
| **Mutex** | Protects critical sections and invariants | One owner at a time per lock policy |
| **Condition variable** | Waits on a predicate over protected state | Wait in a loop; signal/broadcast reports possible state change |
| **Semaphore** | Manages permit/resource counts or counted signals | Wait decrements permit; post/release increments permit |
| **Atomic wait/notify** | Waits for an atomic value to change without continuous spinning | Runtime/OS can park until value differs or notified |
| **Event/future completion** | Waits for an event or completion result | May support one or multiple waiters per API |

Do not use a condition variable as an event counter without an accompanying predicate or state. Signals may not be saved for later waiters; semaphores are usually better when retaining permit/signal counts under counting semantics.

Atomic wait/notify also requires rechecking the value after waking. A notify does not automatically mean the business condition is met.

## 12. Fairness: Who Gets Woken or Acquires Next?

A lock may not guarantee FIFO service to waiters. After a lock is released, a newly arriving thread may win the race and take the lock ahead of a thread that has waited long.

Common policies:

- **Unfair/competitive:** favors fast paths and throughput; sleeping waiters may wait longer.
- **FIFO/fair queue:** serves in registration order or close to it.
- **Adaptive handoff:** owner transfers ownership directly or wakes waiters heuristically.
- **Priority-aware:** selects based on priority levels or scheduler policy.

Fairness reduces starvation but carries costs: a woken thread may not be running yet, lock handoff reduces opportunities for threads already on CPU, and FIFO can cause head-of-line blocking when the front waiter is delayed.

If the system requires bounded waiting or per-workload SLAs, pick primitives and policies with matching guarantees instead of assuming all mutexes are fair.

## 13. Priority Inversion and Unrunnable Owners

A critical factor when choosing spin vs. block is the owner's state:

1. Thread L (low priority) holds a lock.
2. Thread H (high priority) waits for the lock.
3. Thread M (medium priority) runs continuously on the scheduler.
4. L gets no CPU to finish and release the lock; H keeps waiting.

This is priority inversion. If H spins while L cannot run, H also burns CPU and can worsen the situation.

Some systems support **priority inheritance**: temporarily boosting the owner's priority so it can run and release the lock. This depends on the scheduler and lock primitive; not all locks support it.

When an owner may be preempted for long or has lower priority than waiters, spinning is usually counterproductive. Consider the scheduler, priority policies, and whether the owner can keep making progress.

## 14. Busy Waiting Is Not Always Waiting on a Lock

Busy waiting can be used to wait on:

- A device status bit.
- A register change.
- An atomic flag.
- A ring buffer slot.
- A completion counter.
- A condition inside a real-time control loop.

In certain embedded or driver contexts, brief busy waiting may be necessary because sleeping is invalid in the current context or wake-up latency is unacceptable.

However, if the condition can change only when another thread runs, spinning on the same CPU or inside a critical section can prevent the progress-making party from running. Always understand who updates the predicate and what CPU resources that party has.

### Periodic Polling vs. Interrupts/Events

Polling checks state periodically; interrupts or events notify when state changes. Polling can be simple and responsive if periods are short, yet consumes CPU and hurts power efficiency. Interrupts/events cut polling overhead at the expense of handler cost and dispatch latency.

The choice depends on the device, event frequency, deadlines, and OS/driver support.

## 15. Wait Times, Percentiles, and Contention

Wait times typically have skewed distributions: most lock acquisitions are very fast, while a few wait much longer. Averages can mask tail latency.

Measure:

| Metric | Meaning |
| --- | --- |
| **Hold time p50/p95/p99** | Resource hold duration across percentiles |
| **Wait time p50/p95/p99** | Time waiters spend waiting to acquire the resource |
| **Spin duration** | Total time or iterations spent spinning before acquiring or parking |
| **Spin success rate** | Share of waiters acquiring the lock during the spin phase |
| **Park count / wake count** | How often threads sleep and get woken |
| **Wake-to-run latency** | Delay from wake-up until actually scheduled to run |
| **Contention rate** | Frequency of multiple parties competing for a resource |
| **CPU time while waiting** | CPU consumed during waits |
| **Throughput and tail latency** | Net impact on capacity and processing experience |

If spin success rate is low while spin duration is high, the system is burning CPU before still having to park. If wake-to-run latency is high, the bottleneck may lie in the scheduler or oversubscription rather than the lock itself.

## 16. Benchmarking and Policy Selection

To compare spinning, blocking, and adaptive waiting:

1. Use the same critical section and data.
2. Test both low-contention and high-contention loads.
3. Vary worker counts relative to effective CPUs.
4. Simulate owners running steadily, getting preempted, and holding resources long.
5. Measure hold time, wait time, spin duration, parks/wakeups, and CPU time.
6. Measure throughput alongside p95/p99 latency.
7. Repeat on real hardware and deployment configurations.
8. Check power/thermal impact if power budgets apply.

Never benchmark only a single-threaded lock/unlock loop. That cannot reveal contention, scheduler interaction, wakeups, or delayed-owner behavior.

### Selection Examples

| Scenario | Starting Direction to Test | What to Verify |
| --- | --- | --- |
| Lock guarding a few in-RAM ops, low contention | Fast-path mutex or adaptive spin | Does spinning cut p99 without notably raising CPU? |
| Lock held across network queries or I/O | Blocking lock or redesign to avoid holding lock while waiting | Does owner hold the resource throughout I/O? |
| More workers than allocated CPUs | Blocking/parking, limit concurrency | Are waiters starving the owner of CPU? |
| Driver waiting on hardware bit with tight deadline | Bounded poll/spin if API and context allow | Are deadlines, timeouts, and safe exits present? |
| Fluctuating load, unstable wait times | Adaptive wait or tuned blocking primitive | Does the adaptive threshold behave well across load levels? |

## 17. Common Design Mistakes

| Mistake | Why Is It Dangerous? | Fix |
| --- | --- | --- |
| Unbounded spinning | Can burn CPU endlessly if owner stops progressing | Use bounded spin then park; add timeouts where suitable |
| Spinning on the same CPU as owner | Waiter can prevent owner from running | Use block/park or scheduler-aware policies |
| Waiting while holding another lock | Creates wait cycles and deadlocks | Shorten critical sections, enforce lock ordering |
| Non-atomic check-predicate-then-park | Can cause lost wakeups | Use proper mutex/condition protocol or atomic wait API |
| Assuming wakeup equals condition true | Spurious wakeups or another waiter may win | Check predicate in a loop |
| Waking all waiters unnecessarily | Creates thundering herds and contention | Signal only needed waiters if semantics allow |
| Unbounded wait times | Tasks can hold resources or hang forever | Deadlines, timeouts, cancellation, and cleanup |
| Measuring only averages | Tail latency and starvation stay hidden | Track p95/p99, fairness, and max wait times |

## 18. Practical Principles

1. **Measure hold time first:** resource hold duration is the primary input for choosing spin vs. block.
2. **Consider owner runnability:** spinning helps only when the owner can proceed and release shortly.
3. **Bound spinning:** cap spin iterations or time, then park if unchanged.
4. **Never hold locks across I/O:** redesign so sync resources are not held while waiting on network, disk, or external services.
5. **Match primitive to semantics:** mutexes guard critical sections, condition variables wait on predicates, semaphores count permits, atomic waits watch values.
6. **Prevent lost wakeups:** combine predicate checking, wait registration, and parking atomically.
7. **Recheck after waking:** being woken does not mean you hold the resource.
8. **Evaluate fairness and priority:** ensure vital waiters are not starved and owners are not blocked from running.
9. **Measure both CPU and latency:** lowering wait time at the cost of higher CPU or slowing other tasks may not be an improvement.
10. **Benchmark realistic workloads:** contention, effective CPUs, scheduler, and hardware all shift outcomes.

## 19. Self-Check Exercises

**Question 1.** How does busy waiting differ from blocking waiting?

**Suggested Answer:** Spinning keeps running to poll a condition and consumes CPU; blocking/parking yields CPU to other work and waits to be woken up.

**Question 2.** Why can spinning fit very short critical sections?

**Suggested Answer:** If the owner is actively running and about to release the lock, a waiter can acquire it immediately while avoiding park/wakeup overhead.

**Question 3.** Why can spinning slow a system down under oversubscription?

**Suggested Answer:** Waiters burn CPU cycles that the owner needs to run and release the lock; many runnable workers also drive up context switching and contention.

**Question 4.** How do hold time and wait time differ?

**Suggested Answer:** Hold time is how long an owner holds a resource; wait time is how long a waiter waits before acquiring access.

**Question 5.** What is the idea behind adaptive spinning?

**Suggested Answer:** Spin briefly within bounds to catch locks released quickly; if still unavailable, park to conserve CPU.

**Question 6.** Why must condition variables normally be used inside a predicate-checking loop?

**Suggested Answer:** Spurious wakeups can occur, signals do not guarantee the condition still holds, or another waiter may have consumed the resource first.

**Question 7.** When can a lost wakeup occur?

**Suggested Answer:** When a waiter checks a condition, a signal fires before the waiter registers/parks, and the waiter goes to sleep with no new signal arriving.

**Question 8.** If an owner holds a lock while waiting on an RPC, should spin or block be preferred?

**Suggested Answer:** Spinning should generally be avoided because hold time can be long and unpredictable. Better yet, avoid holding locks across RPCs; if waiting is unavoidable, blocking is more suitable.

**Question 9.** Does waking up mean the waiter already owns the lock?

**Suggested Answer:** No. Waking only moves the waiter back to runnable state; it must be scheduled onto a CPU and try acquiring the resource again.

## 20. Key Takeaways

**Busy waiting** uses CPU to check a condition continuously; **blocking waiting** yields CPU and waits to be woken. Spinning can reduce latency when a resource is released soon, the owner is running, and contention is low. Blocking fits longer, variable waits or many waiters. Adaptive mechanisms can spin briefly before parking.

Distinguish **hold time** from **wait time**, assess whether the owner can keep running, and measure CPU time, wakeup latency, throughput, and p95/p99. Never spin indefinitely, never hold locks across I/O, and always use wait/notify protocols that prevent lost signals. **A good waiting policy matches the resource hold times and scheduler behavior of the actual workload.**
