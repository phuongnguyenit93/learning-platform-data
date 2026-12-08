# Starvation, Livelock, Priority Inversion, and Priority Inheritance

In multithreaded systems, protecting shared data solves only part of the synchronization problem. A program must also ensure threads have a chance to progress, resources are distributed fairly, and critical tasks can finish on time. A lock can protect data completely correctly yet still cause a thread to wait indefinitely. Two threads can repeatedly yield to each other without either completing work. A high-priority task can be delayed by a low-priority task holding a lock.

This lesson focuses on four phenomena related to liveness and scheduling:

- **Starvation:** a task is repeatedly denied CPU or needed resources while the system and other tasks continue progressing.
- **Livelock:** tasks stay active, changing state or reacting to one another, yet make no useful progress.
- **Priority inversion:** a high-priority task must wait for a resource held by a low-priority task, and may be further delayed by medium-priority tasks.
- **Priority inheritance:** a mechanism temporarily raising the priority of a resource-holding task so it can release the resource sooner for a waiting high-priority task.

These phenomena occur in operating systems, multithreaded servers, embedded systems, real-time systems, and distributed services. They relate to liveness, scheduling policies, lock management, and system reliability.

## 1. Distinguishing Safety and Liveness

A concurrent program must satisfy two classes of properties:

- **Safety:** bad things do not happen. For instance, two threads do not concurrently write to a data structure in a way that corrupts its invariants.
- **Liveness:** good things eventually happen. For instance, a request gets processed, a waiting thread eventually receives a lock, or a task finishes before its deadline.

A mutex can guarantee mutual exclusion to protect a critical section. However, mutual exclusion alone does not guarantee fairness or bounded waiting time. If the lock-granting policy allows one thread to continually acquire the lock ahead of others, the system remains safe, yet some threads can suffer starvation.

Starvation, livelock, and priority inversion can all degrade liveness, though their causes differ:

| Phenomenon | What is happening | Prominent symptom |
|---|---|---|
| Starvation | A task is not granted enough resources or CPU to move forward | The task waits very long while other tasks still finish |
| Livelock | Tasks keep reacting or retrying without completing work | CPU or system activity continues, yet useful state does not advance |
| Priority inversion | A high-priority task is blocked by a resource held by a low-priority task | Latency of a critical task depends on lower-priority tasks |

To avoid confusion, distinguish them from deadlock. In deadlock, a group of tasks waits on each other in a dependency cycle and none in the group can continue. In starvation, the system can still finish plenty of other work. In livelock, tasks keep changing state, yet their actions fail to move the system toward the desired outcome.

## 2. Starvation: A Task Left Unserved

### 2.1. Concept and Causes

Starvation occurs when a task fails to receive a needed resource for an unbounded time or beyond acceptable bounds, even though resources continue being granted to other tasks.

The scarce resource can be:

- **CPU:** the scheduler always picks higher-priority threads, preventing low-priority threads from running.
- **Locks:** one thread repeatedly wins a mutex ahead of a thread waiting longer.
- **Data access rights:** a reader-preferring reader-writer lock policy can indefinitely delay writers while new readers keep entering.
- **I/O or queues:** higher-priority requests continually jump ahead of an older request.
- **Connections or workers:** one request group consumes the entire pool while another request type gets no chance to be served.

Starvation is not necessarily caused by a bug in the lock algorithm. It can stem from scheduling or resource-distribution policies designed to maximize throughput for one class of tasks.

### 2.2. Example: Writer Starvation in a Reader-Writer Lock

Suppose a data structure allows multiple readers to read concurrently while writers need exclusive access. Under a reader-preferring policy, while a writer waits, newly arriving readers are still allowed in as long as an active reader remains.

If reader threads arrive continuously, the active reader count may never drop to 0. The writer waits indefinitely even if each reader holds the lock only briefly.

Illustrative scenario:

1. Reader A acquires the read lock.
2. Writer W arrives and waits for the write lock.
3. Reader B arrives; the policy lets B take the read lock because A is still reading.
4. Reader A finishes, but Reader C arrives and is permitted to read.
5. A continuous stream of new readers replaces old ones, leaving W no gap to acquire the write lock.

A writer-preferring policy prevents this by blocking new readers once a writer is waiting. However, if writers arrive continuously, readers can suffer starvation instead. Therefore, policy selection must reflect system requirements, such as maximum latency bounds per request type.

### 2.3. Fairness and Bounded Wait Times

A synchronization mechanism is called FIFO-fair when tasks are served in queue arrival order, within defined conditions and cancellation rules. Some mutexes do not promise FIFO; a newly woken thread may have to contend again against newly arriving threads. This phenomenon is called barging.

Common concepts used to evaluate fairness:

- **Bounded waiting:** after a task starts waiting, the number of times other tasks can go ahead of it is bounded.
- **FIFO fairness:** tasks are served in queuing order.
- **Aging:** a task's priority gradually increases with wait time to reduce starvation risk.
- **Quotas or fair scheduling:** each task group receives a share of resources according to defined weights or budgets.

Strict fairness is not always optimal. FIFO can reduce throughput if a head-of-line request blocks for a long time and stalls fast requests behind it. Conversely, throughput-maximizing policies can make some tasks wait long. Systems must specify maximum wait bounds, real-time needs, and required fairness levels.

### 2.4. Ways to Reduce Starvation

Common measures include:

1. **Use fair queues when ordering guarantees are required.** Ticket locks or queue locks such as MCS let threads line up in a clear order. Weigh overhead and platform traits.
2. **Apply aging to schedulers or priority queues.** Long-waiting tasks gradually gain priority so they eventually run.
3. **Limit lock hold durations.** Keep critical sections short; avoid I/O, network waits, or unbounded operations while holding locks.
4. **Design explicit reader-writer policies.** Prioritize waiting writers or alternate turns so both readers and writers get opportunities.
5. **Partition resource budgets.** Use quotas, admission control, or separate pools for workloads needing distinct service levels.
6. **Measure wait-time distributions.** Track median, p95, p99, and maximum values; looking only at average wait time can mask starved tasks.

## 3. Livelock: Continuous Activity Without Progress

### 3.1. Concept

Livelock occurs when tasks keep running and reacting to one another, yet their actions prevent work from completing. Unlike deadlock, tasks are not necessarily idle in a waiting state. They may continually release locks, alter state, retry, or yield.

An everyday analogy is two people walking toward each other in a narrow hallway. The first steps left to give way; the second also steps left. Both switch right together, continuing to block each other. Both are actively moving, yet neither gets past.

In concurrent programs, livelock typically emerges when threads attempt to avoid deadlock by releasing resources and retrying, yet apply identical reaction rules and repeatedly collide.

### 3.2. Example: Two Threads Repeatedly Yielding Locks

Suppose two threads need locks A and B. To avoid deadlock from differing lock orders, each tries acquiring both locks without blocking. If the second lock fails, the thread releases the first and retries immediately.

If both threads run nearly in sync, they may repeat this sequence:

1. Thread T1 acquires lock A; Thread T2 acquires lock B.
2. T1 fails to get B, so it releases A.
3. T2 fails to get A, so it releases B.
4. Both immediately retry at the same time.
5. T1 gets A again and T2 gets B again; the cycle repeats.

Neither thread is hard-blocked, yet neither completes its work. CPU usage can spike from the continuous retry loop.

### 3.3. Distinguishing Livelock from Busy Waiting

Busy waiting is a waiting strategy where a thread repeatedly polls a condition instead of sleeping or blocking. Busy waiting can waste CPU, yet is not automatically livelock.

For example, a spinlock uses busy waiting briefly when the lock holder is expected to release soon. If the waiting thread eventually acquires the lock, the system progresses. Only when multiple threads continually change state and obstruct one another so no task finishes is it livelock.

Monitor progress at the work level: completed requests, committed transactions, retry counts, and final outcomes. High CPU utilization alone does not prove livelock.

### 3.4. Measures to Avoid Livelock

- **Backoff:** after each failure, wait for an interval before retrying.
- **Random jitter:** add random variance to wait durations so threads desynchronize and avoid repeated collisions.
- **Bounded exponential backoff:** progressively increase wait time after failures while capping maximum wait to avoid unbounded latency.
- **Deterministic tie-breaking:** designate one thread or request as preferred during conflicts based on ID, ordering, or token.
- **Set retry limits and deadlines:** if unable to finish within the time budget, stop retrying and return a handleable error.
- **Use reservations or a coordinator:** when multiple sides repeatedly contend, a coordinator can grant execution turns sequentially.
- **Keep retries idempotent:** in distributed systems, use idempotency keys or deduplication so retries do not duplicate side effects.

Pseudocode example for retry with backoff and jitter:

    delay = initial_delay

    while before_deadline():
        if try_acquire_all_resources():
            perform_work()
            release_resources()
            return SUCCESS

        release_any_acquired_resources()
        sleep(random_between(delay * 0.5, delay * 1.5))
        delay = min(delay * 2, maximum_delay)

    return TIMEOUT

This snippet illustrates the strategy. In production implementations, use a monotonic clock for deadlines, ensure all acquired resources are released, and handle cancellation while waiting. Never retry infinitely, as that can turn transient conflicts into prolonged livelock.

## 4. Priority Inversion

### 4.1. Concept

Priority inversion occurs when a high-priority task must wait for a resource held by a lower-priority task. While the high-priority task waits, a medium-priority task can occupy the CPU and prevent the low-priority task from running to release the resource.

The name "priority inversion" describes a scenario where priorities no longer reflect actual execution progress. A high-priority task can be delayed by lower-priority tasks, or even by multiple medium-priority tasks unrelated to the needed resource.

This phenomenon is especially critical in real-time systems. A control task with a tight deadline can miss its deadline even when overall CPU capacity is ample, simply because it waits on a lock held by a less critical task.

### 4.2. Classic Three-Task Example

Suppose there are three tasks:

- **L:** low priority, currently holding mutex M.
- **H:** high priority, needing mutex M.
- **M:** medium priority, not needing mutex M, yet runnable on the CPU.

Sequence:

1. L runs first and acquires mutex M.
2. H becomes ready, is scheduled, and requests mutex M. Because L holds the lock, H blocks.
3. M becomes ready. Because M has higher priority than L, the scheduler chooses M to run.
4. M keeps occupying the CPU. L cannot run to finish its critical section and release the mutex.
5. H remains waiting despite having the highest priority.

If M continuously has work, H can be blocked indefinitely. This is unbounded priority inversion relative to L's critical section duration.

Relationship diagram:

    H (high priority)  ---- waits for mutex M ----+
                                                  |
    L (low priority)   ---- holds mutex M --------+---- L must run to unlock
                                                  |
    M (medium priority) ---- occupies CPU, delays L

The key point is that H does not need the mutex to run M. Yet M indirectly delays H by preventing L from releasing the mutex.

### 4.3. How Does Priority Inversion Differ from Deadlock?

In the example above, there is no lock-wait cycle among H, L, and M. L can still proceed if given CPU; M can finish and yield CPU; then L unlocks and H continues. Hence, this is not deadlock.

Priority inversion might last briefly, yet in real-time systems, a single delay past a deadline can be a serious failure. Severity depends on deadlines, occurrence frequency, and ability to bound wait times.

### 4.4. Common Causes

- Low-priority task holds a mutex for a long time while a high-priority task needs the same mutex.
- Medium-priority tasks have continuous workloads, starving the lock-holding task of CPU.
- Critical sections perform I/O, slow memory allocation, or wait on another event.
- Nested lock chains create priority dependencies across multiple tasks.
- A synchronization primitive lacks priority inheritance or ceiling protocol support where real-time guarantees are required.
- Scheduler configuration and priority levels mismatch resource hold times.

Not every time a high-priority task waits on a mutex is severe priority inversion. If the lock holder runs promptly and unlocks within a short, known bound, the delay may fit within design budgets. What must be verified is whether medium-priority tasks or scheduling policies push wait times past expected bounds.

## 5. Priority Inheritance

### 5.1. Principle

Priority inheritance is a protocol that mitigates priority inversion. When a high-priority task is blocked on a mutex held by a low-priority task, the system temporarily boosts the effective priority of the mutex holder to at least the priority of the waiting task.

Once boosted, the scheduler can run the lock holder ahead of medium-priority tasks. It finishes its critical section, unlocks the mutex, and lets the high-priority task proceed. When no waiters remain requiring the inherited priority, the lock holder's effective priority is restored per protocol rules.

Distinguish between:

- **Base priority:** the original priority configured for the task.
- **Effective priority:** the actual priority used by the scheduler at that moment, which may exceed base priority due to inheritance or other mechanisms.

Priority inheritance does not turn a low-priority task into a permanently high-priority task. It boosts priority only temporarily to free the resource blocking a higher-priority task.

### 5.2. Progression with Priority Inheritance

Using the same three tasks L, M, and H:

1. L acquires mutex M.
2. H requests mutex M and blocks.
3. The kernel sees H waiting on the mutex held by L, so it raises L's effective priority to H's level.
4. L can now be scheduled ahead of M.
5. L completes its critical section and releases the mutex.
6. H receives the mutex and resumes work.
7. L's priority is restored according to remaining waiters and protocol rules.

This eliminates the delay caused by medium-priority tasks preempting the holder of the mutex H needs. H must still wait for the remainder of L's critical section, so lock hold times still need to be bounded.

### 5.3. Transitive Inheritance

Priority inversion can span multiple mutexes. Suppose:

- H waits for mutex A held by L1.
- L1 waits for mutex B held by L2.

If the system supports transitive priority inheritance, H's priority propagates through L1 to L2. L2 is boosted to release B; L1 continues and releases A; then H runs.

If the protocol only boosts the direct lock holder without propagating through dependency chains, an intermediate task can still be delayed and prolong H's wait. Thus, when designing systems with nested locks, verify the platform's inheritance protocol and propagation support.

### 5.4. Using Priority Inheritance with POSIX Mutexes

POSIX Threads defines mutex protocols that can request priority inheritance via mutex attributes. The C example below illustrates configuration:

    pthread_mutexattr_t attr;
    pthread_mutex_t lock;

    pthread_mutexattr_init(&attr);
    pthread_mutexattr_setprotocol(&attr, PTHREAD_PRIO_INHERIT);
    pthread_mutex_init(&lock, &attr);
    pthread_mutexattr_destroy(&attr);

    /* Threads use lock to protect shared data regions. */

This is a conceptual example. Production code must check return values of every call, handle platforms that do not support the requested protocol, and destroy the mutex cleanly in its lifecycle. Scheduler policy selection, priority privileges, and system configuration also affect real-time behavior.

Not all mutexes enable priority inheritance by default. Configure explicitly and verify the OS genuinely supports the protocol in the deployment environment.

## 6. Priority Ceiling Protocol

### 6.1. Concept of Priority Ceilings

The priority ceiling protocol is a family of protocols for controlling resource access in prioritized systems. Each resource is assigned a **priority ceiling**, typically the highest priority of any task that may use that resource.

The idea is to adjust priority or locking eligibility as soon as a task acquires a resource, preventing other tasks from forming unpredictable blocking chains. Common variants include:

- **Original Priority Ceiling Protocol (PCP):** uses a system ceiling to decide whether a task is permitted to lock the next resource; granting locks depends on currently locked resources and the requesting task's priority.
- **Immediate Ceiling Priority Protocol (ICPP), also called ceiling emulation:** when a task acquires a resource, its effective priority immediately rises to that resource's ceiling.

Specific blocking conditions and priority-boosting mechanics differ across variants. When analyzing real-time systems, use the exact protocol definition implemented by the kernel or library.

### 6.2. Why Use Ceilings?

Ceiling protocols can offer several benefits:

- Limit how many times a high-priority task can be blocked by low-priority critical sections.
- Prevent certain forms of deadlock from nested locks when protocol conditions are followed.
- Aid worst-case blocking time analysis in real-time scheduling.
- Boost resource holders earlier, preventing medium-priority tasks from preempting during critical windows.

In return, ceilings require knowing upfront the set of tasks that may use each resource and their priorities. If a ceiling is misconfigured or a task accesses a resource outside the model, analytical guarantees may no longer hold.

### 6.3. Comparing Inheritance and Ceiling

| Criterion | Priority inheritance | Priority ceiling |
|---|---|---|
| When priority rises | When a high-priority task blocks on the mutex | Per ceiling rules when a task acquires the resource or passes lock checks |
| Upfront knowledge needed | Runtime waiter and owner relationships | Maximum priority among tasks that may use each resource |
| Objective | Help owner release mutex for high-priority waiter | Control blocking and support bounded scheduling analysis |
| Nested locks | Needs transitive inheritance support along owner chains | PCP variants define rules coordinating nested resources |
| Design cost | Applies flexibly to actual contention | Needs accurate resource modeling and ceiling configuration |

No protocol automatically fixes overly long critical sections or poor lock design. They help control priority effects on wait times; developers must still bound resource hold times and verify behavior on target platforms.

## 7. Designing Synchronization to Guarantee Liveness

### 7.1. Choose Primitives Matching Fairness Requirements

Simple mutexes suffice when only mutual exclusion is needed and the platform's wait policy meets requirements. When FIFO or bounded waiting is required, pick a primitive with documented fairness guarantees or build an explicit queue.

Ticket locks use a ticket-issuing counter and a serving counter. Each thread takes a ticket and waits its turn. MCS locks have each thread spin on its own node and wake up sequentially in queue order. These mechanisms can reduce starvation and cache contention in some workloads, yet carry different overhead and behavior depending on core count, NUMA topology, and critical section duration.

Do not build custom complex locks if platform mutexes already meet requirements. Determine upfront whether FIFO, bounded waiting, low latency, or throughput is needed to pick the right mechanism.

### 7.2. Keep Critical Sections Short and Bounded

Long critical sections inflate wait times for all other threads. While holding a mutex, avoid:

- Network calls or file I/O with unbounded durations.
- Waiting on other condition variables or semaphores in ways creating hard-to-control dependency chains.
- Memory allocations that may block for long durations.
- Invoking external callbacks without knowing whether they acquire additional locks.
- Running loops over unbounded amounts of data.

You can snapshot needed data under lock, release the lock, do slow work outside, and reacquire the lock to update if needed. When doing so, verify versions or conditions to ensure data did not change in ways invalidating the stale result.

### 7.3. Design Retries That Progress

A retry loop needs termination conditions and contention-reduction strategies. Use monotonic deadlines, retry count caps, backoff, and jitter where appropriate. If an operation may execute multiple times, ensure idempotency or duplicate-request detection.

In distributed systems, many clients retrying on fixed intervals can synchronize and cause livelock or thundering herds. Randomized backoff and retry budgets reduce the chance clients repeatedly collide at the same instant.

### 7.4. Analyze Lock Ordering and Priorities

Enforcing consistent lock ordering reduces deadlocks. However, consistent lock ordering does not automatically eliminate priority inversion. In systems with deadlines, additionally analyze priority levels, lock hold times, and PI/ceiling protocols.

Key principles:

- Record the set of locks each task may acquire.
- Identify pairs of tasks that may wait on the same resource.
- Measure critical-section durations under peak load.
- Avoid making high-priority tasks wait on locks held by tasks with unbounded runtime.
- If using nested locks, confirm the inheritance protocol propagates priority through the entire chain.
- Set ceilings accurately for the tasks permitted to use a resource when using PCP/ICPP.

## 8. Diagnosing in Running Systems

### 8.1. Data to Collect

Aggregate CPU metrics are insufficient to spot starvation, livelock, or priority inversion. Measure at the task, queue, and resource levels:

- Wait time to acquire each mutex, semaphore, or pool slot.
- Wait-time distributions: p50, p95, p99, maximum, and threshold-breach counts.
- Failed lock attempts, retries, yields, and backoffs.
- Counts of accepted, waiting, completed, canceled, and timed-out tasks.
- Queue depth, head-of-line wait time, and how many times a request was bypassed.
- Base priority, effective priority, running/waiting state, and owner/waiter TIDs.
- Lock hold duration and currently held lock chains.
- Deadline misses, response times, and throughput per priority class.

Logs should record monotonic clock timestamps, task IDs, resource IDs, states, and wait reasons. Avoid excessive synchronous logging inside critical sections because observation itself alters timing.

### 8.2. Distinguishing Symptoms

| Observation | Possibility to check | Further evidence |
|---|---|---|
| One thread waits on a lock very long while others finish | Starvation or fairness policy | Lock grant order, bypass count, maximum wait time |
| High CPU, rising retries, flat completed transactions | Livelock | Retry states, colliding task pairs, commit count |
| High-priority task waits on low-held mutex; medium task runs | Priority inversion | Owner, waiter, effective priority, and lock hold time |
| One request group stays at queue tail | Admission or queue policy starvation | Priority policy, quotas, request age, dispatch history |
| Wait time spikes steeply as load grows | Contention or overload | Queue depth, utilization, lock hold time, arrival rate |

### 8.3. Investigation Process

1. **Identify non-progressing tasks.** Use request IDs, TIDs, or transaction IDs to trace a specific job from start to finish.
2. **Identify the awaited resource or step.** Distinguish waiting on CPU, mutex, I/O, worker pool, connections, or external service replies.
3. **Find resource owners.** If waiting on a mutex, identify the lock-holding thread and any other locks that thread waits on.
4. **Compare priorities and runtime.** Check base priority, effective priority, runnable state, and which tasks occupy the CPU.
5. **Check actual progress.** Track completed jobs and commit states, not merely thread wakeups or retry counts.
6. **Build a reproducing workload.** Use reader/writer loads, high/low-priority tasks, and background threads to reproduce the event sequence.
7. **Change one policy.** Test fairness, backoff, priority inheritance, or ceilings in a test environment; re-measure wait times and deadlines.
8. **Check side effects.** Evaluate throughput, CPU, latency of other task classes, and potential starvation elsewhere.

### 8.4. Intentional Testing

To test for starvation, keep one thread waiting long while other threads continuously request the same resource. Record how many times others are served first and the maximum wait time.

To test for livelock, create two tasks contending for two resources using the same retry strategy. Count retries relative to completed transactions. Millions of retries with few commits warrant investigation.

To test for priority inversion, have task L hold a mutex for a measured critical section, then have H request the mutex while M runs continuously. Compare how long H is blocked with priority inheritance disabled vs. enabled on supported platforms. Tests require explicitly configured schedulers and priorities; results on a dev machine do not replace deadline analysis on the target system.

## 9. Application Scenarios

### 9.1. Real-Time Control Thread Waiting on a Logging Thread

A device has a high-priority control thread needing to read shared state. A low-priority logging thread acquires a mutex to update a buffer. When the control thread needs the same mutex, it blocks. If medium-priority UI or communication threads run continuously, the logging thread may not get CPU time to unlock.

This is priority inversion. Use a mutex supporting priority inheritance or ceiling, while moving slow log writes out of the critical section. An even better design copies log data into a non-blocking queue or separate buffer during a brief lock, letting the logging thread process it later.

### 9.2. Server with Indefinitely Waiting Writers

A server reads configuration frequently and updates it only when a writer arrives. Under a reader-preferring read-write lock, a steady stream of readers can prevent writers from ever acquiring the lock.

Solutions include using a waiting-writer-preferring policy, alternating queues, or updating configuration via immutable snapshots swapped with an atomic pointer. The choice depends on update frequency, consistency needs, and read latency.

### 9.3. Many Clients Retrying Simultaneously

A downstream service becomes temporarily overloaded. Many clients send requests, get errors, and retry after the exact same fixed delay. Clients arrive together again, causing load spikes, failing again, and retrying together once more.

This can create a system-wide non-progress loop. Backoff with jitter, retry budgets, circuit breakers, and concurrency limits spread retry times and ease load. Ensure requests carry idempotency keys if retries can repeat write operations.

## 10. Self-Check Questions

1. Why does mutual exclusion not automatically guarantee bounded waiting?
2. How can a writer suffer starvation in a reader-preferring reader-writer lock?
3. How does livelock differ from deadlock and busy waiting?
4. Why can two threads releasing locks and retrying immediately continue colliding?
5. In the priority inversion example, why can a medium-priority task delay a high-priority task?
6. Does priority inheritance change base priority or effective priority?
7. Why is transitive inheritance important when using nested locks?
8. How do priority ceiling and priority inheritance differ in when and how priority rises?
9. Why is measuring CPU utilization alone insufficient to detect starvation?
10. Which metrics should be tracked to verify retries produce useful progress?

Learners who master these phenomena can evaluate a synchronization mechanism not only by whether it protects data correctly, but also by its ability to ensure tasks are served, complete their work, and meet time bounds under realistic contention.
