# Deadlock, Livelock, and Starvation in Work Coordination

## Learning objectives

In the **Concurrency and Parallelism** chapter of **RUNTIME_FUNDAMENTALS — Exploring Runtime Independently of Programming Languages**, this lesson helps you:

1. Distinguish deadlock, livelock, and starvation based on waiting state, progress, and fairness.
2. Explain the four classic conditions that can lead to deadlock and how to model waiting relationships with graphs.
3. Identify stuck scenarios involving locks, semaphores, queues, I/O, transactions, and shared resources.
4. Choose deadlock prevention, detection, and recovery approaches suited to a system.
5. Understand why retries, backoff, priorities, and scheduling policies can create livelock or starvation.
6. Design coordination mechanisms that make progress, bound waiting times, and ensure tasks are not starved indefinitely.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not belonging to a single programming language. These phenomena can occur among threads, processes, tasks, transactions, workers, services, or devices. Exact API names and guarantees around locks, timeouts, cancellation, or schedulers depend on the platform.

## 1. When multiple tasks must coordinate

In concurrent systems, multiple tasks may need to share a resource or wait for each other's results:

- Two threads need locks to update data structures.
- Multiple requests compete for a connection in a connection pool.
- A transaction holds a record lock while waiting for another lock.
- A worker waits for a message while a producer waits for queue space.
- Two services synchronously call each other and both wait for a response.
- A task needs CPU, memory, a device, or access rights currently held by another task.

Coordination protects data and controls resource usage. However, if waiting relationships are not designed carefully, the system can lose its ability to make progress.

Three commonly confused phenomena:

| Phenomenon | What is happening? | Does the system keep doing useful work? |
| --- | --- | --- |
| **Deadlock** | A group of tasks wait for each other or resources such that no member of the group can release its holdings | The group is stuck; other parts of the system may still run |
| **Livelock** | Tasks remain active, changing state or retrying, yet continuously obstruct each other | Activity occurs without achieving useful progress |
| **Starvation** | A task is continually delayed or denied resources due to policy or competition | Other tasks progress, while one party waits excessively or indefinitely |

The common symptom is a task failing to meet its goal on time. The difference lies in whether it is blocked, spinning fruitlessly, or continually bypassed by other tasks.

## 2. What is deadlock?

**Deadlock** occurs when a group of tasks cannot continue because each task is waiting for an event or resource that can only be provided by another task in the same group, with no mechanism breaking that wait cycle.

A simple two-lock example:

~~~text
Thread A                         Thread B
--------                         --------
holds Lock 1                     holds Lock 2
waits for Lock 2                 waits for Lock 1
cannot release Lock 1            cannot release Lock 2
~~~

Thread A can only continue once it acquires Lock 2. Thread B can only continue once it acquires Lock 1. Yet each thread holds the lock the other needs. Without timeouts, cancellation, preemption, or a cycle-breaking mechanism, both can remain stuck indefinitely.

~~~mermaid
flowchart LR
    A["Thread A<br/>holds Lock 1"] -->|"waits for"| L2["Lock 2"]
    L2 -->|"held by"| B["Thread B"]
    B -->|"waits for"| L1["Lock 1"]
    L1 -->|"held by"| A
~~~

Deadlocks do not exclusively involve mutexes. A task may wait for:

- A semaphore or slot in a pool.
- A message that the resource holder will never send.
- An RPC response from a service waiting on the caller's own request.
- Another transaction holding a lock.
- A device or resource that cannot be granted until another task completes.

## 3. Four classic conditions for deadlock

In the classical resource model, deadlock can occur when four conditions hold simultaneously, commonly called the **Coffman conditions**:

| Condition | Meaning | Example |
| --- | --- | --- |
| **Mutual exclusion** | At least one resource can only be used by one task at a time | A mutex has only one owner |
| **Hold and wait** | A task holds at least one resource while waiting for additional resources | A thread holds Lock A and waits for Lock B |
| **No preemption** | Resources cannot be safely taken from their owner; the owner must release them voluntarily | A lock is released only when the thread unlocks |
| **Circular wait** | A chain of tasks exists where each waits for a resource held by the next, forming a loop | A waits for B, B waits for C, C waits for A |

In this model, all four conditions holding together is a necessary condition for deadlock to form. To prevent this class of deadlock, a design can break at least one condition.

Note: this is the classical resource model. Deadlocks in message protocols, distributed systems, or callback chains may require broader wait-relationship models, though they can still be analyzed by looking for dependency cycles with no forward progress path.

### Breaking each condition

**Mutual exclusion:** if a resource can be safely shared, design it to be immutable or read-only. Not every resource can be shared concurrently; mutable data usually still needs synchronization.

**Hold and wait:** require tasks to acquire all needed resources before starting, or release held resources before waiting for others. This can reduce resource utilization and is not always practical.

**No preemption:** for safely recoverable resources, the system can revoke or roll back holdings when the next resource cannot be acquired. Do not apply arbitrarily to locks or operations with irreversible side effects.

**Circular wait:** establish a global ordering for resource acquisition and require every task to acquire resources in that same order. This is a widely used deadlock prevention technique.

## 4. Resource allocation graphs and wait-for graphs

When a system has many threads and resources, reading isolated logs is often insufficient to see wait cycles. Relationships can be modeled with graphs.

### Resource allocation graph

A resource allocation graph uses:

- Task/process/thread nodes.
- Resource nodes.
- Request edges from task to resource: the task is requesting the resource.
- Allocation edges from resource to task: the resource is currently granted to that task.

~~~mermaid
flowchart LR
    P1["Process A"] -->|"request"| R2["Resource 2"]
    R1["Resource 1"] -->|"allocated"| P1
    P2["Process B"] -->|"request"| R1
    R2 -->|"allocated"| P2
~~~

With a single instance per resource type, a cycle in the resource allocation graph indicates deadlock in the basic model. When a resource type has multiple instances, a cycle indicates the possibility of deadlock rather than proving it; instance counts and remaining requests must also be analyzed.

### Wait-for graph

To simplify, a **wait-for graph** can be constructed:

- Each node is a task.
- An edge A → B means A is waiting for a resource or event that B holds or must release.

~~~mermaid
flowchart LR
    A["Task A"] --> B["Task B"]
    B --> C["Task C"]
    C --> A
~~~

A cycle in a wait-for graph is a direct indicator of a wait loop. In real systems, verify whether edges reflect true ownership/wait relationships; edges can change as tasks time out, cancel, retry, or transfer resources.

## 5. Deadlocks can happen outside locks

### Semaphores and resource limits

A group of workers may hold different semaphore slots and wait for remaining slots. Without consistent resource acquisition rules, a wait cycle can still form.

### Connection pools

One request holds Connection A and calls a function requiring Connection B. Another request holds Connection B and waits for Connection A. If the pool runs out of slots, everyone can wait on each other even though the database is healthy.

### Queues and producer-consumer

A producer may hold a lock while pushing into a full queue; the consumer needs that same lock to pop an item. The producer waits for queue space while the consumer waits for the lock held by the producer. This is a deadlock caused by combining locks and queues.

### Nested RPCs or callbacks

Service A synchronously calls B; B calls back into A and waits for a reply. If A can only process the callback after the initial request finishes, the two sides can form a wait cycle.

### Transactions and record locks

Transaction A locks record 1 and waits for record 2. Transaction B locks record 2 and waits for record 1. The database may detect the cycle and abort one transaction, but the application still must handle retries and idempotency.

### Distributed deadlocks

Wait cycles can span multiple processes or services. No single process sees the full relationship; traces, correlation IDs, timeouts, and resource state from multiple components are required to reconstruct the wait-for graph.

## 6. Preventing deadlocks via resource ordering

A common rule is defining a **global lock order**:

~~~text
Lock A < Lock B < Lock C < Lock D

Every thread must acquire locks in ascending order.
No thread may acquire Lock C and then go back to acquire Lock A.
~~~

Example:

~~~text
Thread A:
    lock(Lock A)
    lock(Lock B)
    update()
    unlock(Lock B)
    unlock(Lock A)

Thread B:
    lock(Lock A)
    lock(Lock B)
    read()
    unlock(Lock B)
    unlock(Lock A)
~~~

Because every thread acquires Lock A before Lock B, no cycle can form solely from reversing the order of these two locks.

In systems with many resource types, assign a rank to each type and require all code paths to follow the ranking. Account for hidden locks inside libraries, callbacks, and nested calls; enforcing order in only a few spots may not suffice.

### Reduce lock hold time

- Hold locks only over the segment needed to preserve invariants.
- Avoid RPCs, disk reads, or I/O waits while holding locks whenever possible.
- Avoid invoking arbitrary callbacks while holding locks; callbacks might acquire other locks or re-enter the current component.
- Never hold locks across waits for user input, timers, or other tasks.
- Use immutable structures or snapshots to shorten read duration under a lock.

Reducing hold times lowers contention and deadlock exposure, though it does not eliminate cycles if acquisition orders still conflict.

## 7. Prevention, avoidance, and detection

Three approaches have distinct goals:

| Approach | Idea | When Suitable |
| --- | --- | --- |
| **Prevention** | Design so at least one Coffman condition cannot hold | Application controls lock ordering, ownership, and resource structure |
| **Avoidance** | Grant resources only if the post-allocation state remains safe under a known demand model | System knows maximum demand and resource instance counts upfront |
| **Detection and recovery** | Allow resource requests, periodically detect wait cycles, and break them | Databases, multi-transaction systems, or resources hard to pre-schedule |

### Avoidance and safe state

The Banker's algorithm is a classic example: the system tracks available resources, allocated resources, and maximum demand per process. Before granting a request, it checks whether a completion sequence exists in which every process can obtain its remaining needed resources.

If the post-allocation state is unsafe, the system defers the request. An unsafe state does not mean deadlock has already occurred; it means the system can no longer guarantee a completion sequence under the algorithm's assumptions.

In general applications, maximum demand is hard to know upfront, so Banker-style avoidance is not always practical.

### Detection and recovery

A system can monitor a wait-for graph or lock/transaction wait structures. Upon detecting a cycle, it must choose how to break it:

- Abort and roll back a transaction or task.
- Preempt a recoverable resource.
- Ask a task to release resources and retry later.
- Restart a component if no smaller recovery path exists.

Victim selection must weigh rollback cost, priority, completed work, held resources, and repeat risk. Always aborting the same task can turn a deadlock into starvation.

## 8. Timeouts and cancellation: useful, not a universal deadlock cure

Timeouts bound how long a task waits for a resource or response. Upon expiration, the caller can cancel, roll back, or return an error.

Timeouts help:

- Prevent indefinite waits in APIs supporting bounded waiting.
- Detect unresponsive dependent services.
- Free workers or connections if operations can be safely cancelled.
- Create opportunities to retry after state recovers.

However, timeouts do not automatically break deadlocks if:

- Threads cannot be cancelled or do not check cancellation.
- Resources remain held after the caller stops waiting.
- An operation already caused side effects whose outcome is unknown to the caller.
- Parties time out nearly simultaneously and retry in lockstep, causing livelock.

When timing out, clearly specify who cleans up, who rolls back, which resources are freed, and whether retrying is safe.

## 9. What is livelock?

**Livelock** occurs when tasks keep running and continuously reacting to each other, yet their actions prevent either side from completing useful work.

Example of two workers following the rule "if you encounter a conflict, step aside":

~~~text
Worker A: sees B -> yields -> retries
Worker B: sees A -> yields -> retries
Worker A: sees B -> yields -> retries
Worker B: sees A -> yields -> retries
...
~~~

Neither worker is blocked; both continuously change state. Yet if both always yield at the same time, neither gets through.

### Livelock vs. deadlock

| Sign | Deadlock | Livelock |
| --- | --- | --- |
| Task state | Usually blocked/waiting | Usually runnable/active, repeatedly retrying or changing state |
| CPU activity | Can be low for the stuck group | Can be high due to repeated retries and reactions |
| System state | Wait cycle unable to advance on its own | Activity occurs without achieving goals |
| Remediation | Break wait cycle, reorder resources, roll back | Break synchronized cadence, reduce lockstep retries, use backoff/jitter or coordination |

High CPU utilization alone does not prove livelock; verify that work is repeating without making business progress.

## 10. Causes and mitigations for livelock

### Synchronized retries

Two parties encounter a transient conflict, wait the same fixed interval, and retry. If both start together, they may keep colliding in lockstep.

### Breaking collisions with backoff

**Exponential backoff** increases wait duration after each failure; **jitter** adds randomness so parties do not retry at the same instant.

~~~text
delay = min(max_delay, base_delay * 2^attempt)
wait = random_between(0, delay)
retry_after(wait)
~~~

This is pseudocode. Bound retry attempts, total wait time, and request deadlines. Backoff does not guarantee success if the resource is permanently overloaded or the failure is permanent.

### Other mitigations

- Use tokens, leases, or a leader so only one party acts at a time.
- Establish consistent priorities or resource acquisition order.
- Use queues to serialize conflicting operations.
- Cap retries and transition to observable failure states.
- Use idempotency keys so retries do not duplicate side effects.
- Apply jitter to timeouts rather than having every client time out at the exact same mark.

## 11. What is starvation?

**Starvation** occurs when a task can keep waiting or is continually delayed because resources are consistently awarded to other tasks. The system as a whole makes progress, yet one task or group of tasks fails to receive needed resources within a reasonable time.

Examples:

- A scheduler always picks high-priority tasks; low-priority tasks never run under sustained high load.
- Readers continuously enter a read-write lock; a waiting writer never acquires write access.
- A request stays at the back of a queue because newer work jumps ahead.
- A transaction is repeatedly chosen as the deadlock victim and rolled back on conflicts.
- One tenant consumes most of a connection pool, leaving another tenant without slots.

Starvation does not require a wait cycle. A task may simply be repeatedly overtaken by others.

### Starvation and deadlock

- Deadlock: a group of tasks is trapped in a wait cycle; that group cannot advance on its own.
- Starvation: a task is starved while other tasks continue to be processed.

A system can suffer both simultaneously in different parts. For example, two transactions deadlock while another request starves because it keeps losing pool access.

## 12. Fairness and anti-starvation policies

**Fairness** describes how a system distributes opportunities to use resources across tasks. Fairness does not necessarily mean every task receives identical CPU time or identical completion latency; it must align with the system's goals and contracts.

Common policies:

| Policy | How It Works | Pros | Trade-offs |
| --- | --- | --- | --- |
| **FIFO queue** | Serves in queue arrival order | Easy to reason about, reduces bypassing | One slow job can delay subsequent jobs |
| **Aging** | Gradually raises priority as a task waits longer | Reduces starvation of low-priority tasks | Aged tasks can preempt urgent tasks |
| **Round-robin** | Alternates granting a quantum or service turn | Shares opportunities among tasks | May be suboptimal for workloads with differing costs |
| **Weighted fair scheduling** | Allocates by weight/group | Supports quotas and multi-tenancy | Requires tuning weights and monitoring |
| **Bounded waiting** | Caps how many times other tasks can bypass | Provides bounded-wait guarantees within model limits | Can reduce throughput or flexibility |
| **Admission control** | Limits how many tasks are accepted | Prevents unbounded queue and resource monopolization | May reject or defer new load |

Not every lock or scheduler guarantees fairness. A primitive may prioritize throughput over FIFO order; read the API contract instead of guessing from its name.

## 13. Priority inversion: when high priority waits for low priority

**Priority inversion** occurs when a high-priority task is blocked by a resource held by a low-priority task. If a medium-priority task continuously occupies the CPU, the low-priority owner cannot run to release the lock; the high-priority task therefore keeps waiting.

Example:

1. Task L (low priority) acquires a mutex.
2. Task H (high priority) needs that mutex and blocks.
3. Task M (medium priority) is continuously scheduled, preventing L from getting CPU to finish and release the mutex.
4. H must wait for L even though H has higher priority than M.

One technique is **priority inheritance**: temporarily elevating the priority of the lock holder to the needed level so it can run and release the lock. **Priority ceiling** is another policy setting a priority ceiling on resources per system rules.

These techniques address a specific form of priority inversion; they do not automatically solve all deadlocks or starvation. Examine the scheduler, lock type, and platform real-time rules.

## 14. Detecting and measuring the three phenomena

Do not rely on a single metric. Combine task state, resource relationships, and business progress.

| Signal/Metric | Deadlock | Livelock | Starvation |
| --- | --- | --- | --- |
| Thread/task state | Multiple tasks blocked waiting on each other | Tasks active/runnable, retrying constantly | One task waits long; other tasks keep running |
| Wait-for graph | Contains a deadlock cycle | Usually no corresponding resource wait cycle | May have no cycle |
| CPU usage | Can be low for the stuck group | Can be high from repeated work | Depends on the starved task's workload |
| Retry count | Not necessarily rising | Often rises sharply | May be unrelated |
| Wait time | Some tasks wait unboundedly | Tasks do not block long yet never finish | One task has abnormally high wait time |
| Progress counter | Flat for the deadlocked group | Activity rises without useful progress | Overall progress rises, one task/tenant stalls |

### Investigation workflow

1. Identify tasks, threads, processes, or requests that are not completing.
2. Record start times, wait durations, current states, and deadlines.
3. Gather lock owners, semaphore counts, queue capacities, connections, and resource handles.
4. Build a wait-for graph if deadlock is suspected; locate cycles and verify each edge.
5. If CPU/activity is high, inspect retries, rollbacks, collisions, and loop states for livelock.
6. If other tasks finish while one waits long, inspect fairness, priorities, queue order, and quotas for starvation.
7. Correlate logs/traces by correlation ID across threads or services.
8. Document reproduction conditions, cycle-breaking steps, and consequences of cancellation/retry.

### Watchdogs and progress indicators

A watchdog can alert when a task holds a lock too long or fails to advance a progress counter. However, a legitimate heavy data-processing task can also run long; alerts should rely on deadlines and expected progress, not just a single fixed timeout threshold.

## 15. Recovering once deadlock or starvation occurs

### Deadlock recovery

- Identify the cycle and involved resources.
- Pick a task/transaction that can be rolled back safely.
- Release resources and notify the aborted party.
- Retry with backoff, attempt limits, and idempotency.
- Record root cause to fix resource acquisition order or coordination structure.

Do not arbitrarily kill a thread holding a lock unless the runtime guarantees resource consistency after thread termination. Forcible termination mid-update can leave data inconsistent.

### Livelock recovery

- Break synchronized retry rhythms using backoff/jitter.
- Elect a coordinator or use a token.
- Cap retries and transition to a handleable error state.
- Reduce contention via queues or resource partitioning.
- Ensure each retry reflects changed conditions or a valid reason.

### Starvation recovery

- Adjust fairness or aging.
- Cap priority advantages and prevent high-priority tasks from monopolizing resources indefinitely.
- Reserve minimum quotas per tenant or work class.
- Break long jobs into smaller chunks or enforce quanta.
- Check whether queues allow one task to be continually bypassed.

After recovery, verify work was not duplicated, resources are properly closed, and data state remains consistent.

## 16. Safe coordination design patterns

### Acquire locks in a fixed order

Enforce a consistent lock order across the codebase and related libraries. When multiple locks are needed, acquire them in ascending order; release in reverse order or per lock contract.

### Keep lock scopes small

Avoid holding locks across I/O, RPCs, callbacks, or waits on other tasks whenever possible. Move data preparation outside the lock; protect only the necessary read/write steps.

### Use queues and clear ownership

Instead of sharing mutable state, transfer messages or ownership through queues. Bound queue sizes and define full-queue handling rules.

### Use timeouts with cleanup

Every wait operation that could hang should carry an appropriate deadline. On timeout, free resources, roll back, or mark state so other parties do not keep waiting for a result that will never arrive.

### Bound retries and add jitter

Retries must have budgets, deadlines, and backoff. If multiple parties retry together, add jitter or arbitration to avoid livelock.

### Ensure fairness where needed

If the system requires bounded waiting, pick queues/schedulers/locks with appropriate policies or build measurable fairness mechanisms.

## 17. Combined examples

### Example A — Deadlock from reversed lock order

Two threads update two structures A and B. Thread 1 locks A then B; Thread 2 locks B then A. Under concurrent execution, each thread can hold one lock and wait for the other.

**Fix:** define an order A before B across all code paths, or route operations to a single owner thread/transaction with clear ordering.

### Example B — Livelock from lockstep retries

Two clients contend for an exclusive resource. On receiving a conflict error, both wait exactly 100 ms and retry. If synchronized in timing, they can keep colliding and failing together.

**Fix:** exponential backoff with jitter, retry caps, idempotency keys, and optionally a queue/coordinator.

### Example C — Starvation in a read-write lock

A writer thread needs a lock to update a structure. The system has a continuous stream of new readers; the lock allows incoming readers ahead of the waiting writer. The writer can be delayed indefinitely.

**Fix:** use a writer-preference or FIFO policy if appropriate; evaluate effects on reader latency and overall fairness.

### Example D — Starvation from scheduler priority

A low-priority task stays runnable, yet CPU is continually granted to newly arriving high-priority tasks. The low-priority task is neither blocked nor in a wait cycle, yet never gets enough CPU to finish.

**Fix:** use aging, quotas, round-robin, or cap high-priority workload volume.

## 18. Self-check exercises

**Question 1.** What are the four Coffman conditions for deadlock?

**Suggested answer:** Mutual exclusion, hold and wait, no preemption, and circular wait.

**Question 2.** Two threads each hold one lock and wait for the other's lock. Which phenomenon is this?

**Suggested answer:** Deadlock, if no timeout, preemption, or recovery mechanism breaks the wait cycle.

**Question 3.** Why can enforcing a lock acquisition order prevent deadlocks?

**Suggested answer:** If every task only acquires resources along a global order, no wait chain can loop back to an earlier resource in that order.

**Question 4.** Two workers continually yield to each other and retry without either finishing. Which phenomenon is this?

**Suggested answer:** Livelock; workers remain active, yet their actions prevent useful progress.

**Question 5.** If one task is continually overtaken by other tasks while the system continues processing work, what might this be?

**Suggested answer:** Starvation; check fairness, priorities, queue policies, and quotas.

**Question 6.** Does a timeout automatically guarantee a deadlock is resolved?

**Suggested answer:** No. Safe cleanup/cancellation/rollback and resource release are required; if a caller merely stops waiting while resources remain held, the wait cycle can persist.

**Question 7.** Why can retrying with a fixed wait interval create livelock?

**Suggested answer:** Parties can retry in sync and keep colliding at the same instant. Backoff with jitter breaks synchronized cadence.

**Question 8.** How does priority inversion differ from starvation?

**Suggested answer:** Priority inversion occurs when a high-priority task is blocked by a resource held by a low-priority task; starvation is a task being denied resources long enough due to competition or policy. Priority inversion can cause prolonged waiting, but the two concepts are not identical.

**Question 9.** Does a cycle in a resource allocation graph always prove deadlock when resources have multiple instances?

**Suggested answer:** No. With multiple instances, a cycle may only indicate potential deadlock; instance counts, allocated resources, and remaining requests must be checked.

## 19. Key takeaways

**Deadlock** is a wait cycle preventing a group of tasks from advancing on their own; **livelock** is tasks staying active yet obstructing each other; **starvation** is a task being starved while other work continues advancing. The three phenomena require different diagnostics and remedies.

For safe coordination, control resource acquisition ordering, shorten lock hold durations, avoid waiting on I/O or callbacks while holding resources, pair timeouts with cleanup, cap retries, and choose suitable fairness policies. When incidents occur, map wait relationships, measure real progress, and verify resource state before rolling back or retrying.
