# Thread Snapshots, Wait-For Graphs, and Deadlock Detection

When a program has multiple concurrent threads or tasks, the system can stall even though the process remains alive and CPU usage is not necessarily high. One thread may wait on a mutex held by another thread; the thread holding that mutex waits on another resource; or a group of tasks waits on each other in a cycle. If no thread in the group can proceed to release the resources the rest require, the system enters a **deadlock**.

To investigate, collect snapshots of thread/task states, stack traces, lock details, and wait relationships. From that data, you can construct a **wait-for graph** to see which thread waits on which thread or resource. A cycle in the graph is a major indicator, though it must be interpreted according to resource type and the synchronization model in use. A process with many waiting threads is not automatically deadlocked; it may also be waiting on I/O, suffering starvation, short on workers, or experiencing high contention.

This lesson belongs to the **Debugging** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not tied to a single programming language. Concepts apply to OS threads, workers, tasks, fibers, coroutines, processes, and distributed services; specific tools and state names depend on the runtime, OS, and platform.

## 1. What Is Deadlock?

Deadlock is a state in which a set of operations cannot proceed because each operation waits for a condition or resource that can only be released by another operation in the same set. No member can advance to break the wait.

Example:

~~~
Thread A:
    lock(LockA)
    wait_for(LockB)

Thread B:
    lock(LockB)
    wait_for(LockA)
~~~

Thread A holds `LockA` and waits for `LockB`. Thread B holds `LockB` and waits for `LockA`. Each holds a resource the other needs; neither can proceed.

### 1.1. Deadlock Does Not Mean the Process Crashed

During a deadlock:

- The process may remain alive.
- Other threads may still run or process unrelated work.
- Deadlocked threads typically consume negligible CPU while sleeping for locks.
- Health checks may fail because requests do not complete, even though the process has not exited.
- Recent logs may contain no exceptions or crash reports.

Therefore, inspect states and wait relationships rather than looking solely for crash errors.

### 1.2. Deadlock Can Affect Only Part of a System

One group of threads can deadlock while other threads keep running. For example, workers handling one job type hang while health endpoints and monitoring threads stay responsive. This causes partial service degradation instead of a total outage.

## 2. Distinguishing Deadlock from Other Waiting States

Many symptoms resemble deadlock yet require different investigations:

| Phenomenon | Description | Distinguishing Signs |
| --- | --- | --- |
| Deadlock | Operations wait on each other in an unbreakable cycle | Wait-for graph has a cycle over exclusive resources |
| Lock contention | Multiple threads compete for the same lock | An owner holds the lock and usually releases it eventually |
| Starvation | A thread continually fails to get resources or CPU | Not necessarily cyclic; other work continues progressing |
| Livelock | Threads stay active, continually yielding/changing state without completing | CPU or event activity can be high, yet work makes no progress |
| I/O wait | Thread waits on file, network, or device | Wait target is I/O or a completion event, not a lock cycle |
| Thread-pool starvation | Tasks wait for an available worker while all workers are busy/waiting | May have no lock cycle; inspect pool and task dependencies |
| Long-running operation | A thread is executing lengthy work | Stacks show progress or active computation/I/O |

A thread in `WAITING` or `BLOCKED` describes only its state at the moment of observation. Concluding deadlock requires identifying wait relationships and release feasibility.

## 3. What Is a Thread Snapshot?

A thread snapshot records the states of threads at a point in time or across a brief capture window. Depending on the tool, a snapshot can contain:

- Thread ID and thread name.
- Current state: running, runnable, blocked, waiting, timed waiting, or equivalent.
- Stack traces and call frames.
- Which locks a thread holds, if provided by the runtime/provider.
- Which lock, monitor, semaphore, or condition a thread waits on.
- CPU time, priority, and affinity if the tool can extract them.
- Associated task, worker, or activity.
- Process, runtime, and capture timestamp metadata.

Thread snapshots are often called thread dumps, thread stack dumps, or part of a process dump. These terms are not strictly synonymous across platforms: a process dump may include memory and native state, whereas a thread dump may contain only stacks and metadata.

### 3.1. A Snapshot Is a Photograph, Not a Video

A snapshot shows state at collection time. By itself, it does not reveal:

- How long a thread has been in that state.
- Whether the thread made progress just beforehand.
- Who held the lock prior to the snapshot.
- The exact ordering of concurrent events.
- Whether an operation finishes right after capture.

When suspecting deadlock, take multiple snapshots spaced at reasonable intervals and compare states, stacks, lock owners, and wait targets. A group of threads maintaining identical wait relationships across multiple captures is much stronger evidence than a single snapshot.

### 3.2. Snapshots May Not Be Strictly Simultaneous

Some tools pause or coordinate threads to capture state; others collect threads sequentially. State can shift during capture. Thus, collected data may reflect a short window rather than an absolute atomic instant across the whole process.

Record the capture mechanism, start/end timestamps, and tool/runtime versions to understand snapshot limitations.

## 4. Thread States and Their Debugging Meaning

State names vary between OSes and runtimes, but can be grouped conceptually:

| State Group | General Meaning | Investigation Question |
| --- | --- | --- |
| Running | Actively executing on CPU | What work is the thread doing? |
| Runnable/Ready | Able to run, waiting for CPU | Is there CPU contention or quota throttling? |
| Blocked | Cannot proceed until a condition is met | Which lock or resource is it waiting on? |
| Waiting | Voluntarily waiting for an event/condition | Who will wake this thread? |
| Timed waiting | Waiting with a deadline/timeout | Is the timeout actually handled? |
| I/O pending | Waiting for an I/O operation to complete | Is there a completion event or downstream response? |
| Terminated | Ended | Was the thread the owner of a still-held resource? |

Do not map states mechanically from one runtime to another. For instance, `BLOCKED` may explicitly mean waiting on a monitor in one runtime, while another platform represents the equivalent via a kernel wait or `futex`.

### 4.1. Runnable Does Not Mean Running

A runnable thread may be waiting for the OS scheduler to allocate CPU time. If CPU quotas are throttled or host contention is high, threads can stall without waiting on any lock. This is not a lock-cycle deadlock.

### 4.2. Waiting Does Not Prove Deadlock

A thread may wait on a condition variable, future, I/O completion, timer, or message. Determine who is responsible for signaling/completing that condition and whether that actor can run.

## 5. Reading a Thread's Stack Trace

A stack trace shows the active call chain or where the thread paused. When investigating deadlock, look at:

- Top frames or frames near the wait point.
- Functions acquiring locks or waiting on conditions.
- Call paths leading into critical sections.
- Callbacks or re-entrant calls back into other components.
- Calls to external dependencies.
- Native/system frames if the stack crosses out of the runtime.

Illustrative example:

~~~
Thread A:
  Service.update()
  Cache.refresh()
  MutexB.lock()          <- waiting

Thread B:
  Logger.flush()
  Cache.invalidate()
  MutexA.lock()          <- waiting
~~~

The stacks suggest two threads waiting on two different mutexes. However, stacks alone do not tell which thread holds which mutex; you need lock ownership or a wait graph.

### 5.1. Native and Managed Frames

A stack can interleave runtime frames, native library frames, kernel boundaries, and application code. When symbols are absent or binaries are stripped, some frames may display only raw addresses or incomplete names.

Accurate interpretation requires matching symbol files/build IDs, module versions, and architecture for the captured process.

### 5.2. Stacks May Not Identify Lock Instances

Two different mutexes can be locked in the exact same function. Function names alone cannot confirm they are the same resource instance. You need lock addresses/IDs, object identities, or equivalent runtime metadata if provided.

## 6. Lock Ownership and Wait Targets

To build a wait-for graph, determine:

- Which thread currently holds the resource.
- Which threads wait on the resource.
- Whether the resource is exclusive or multi-slot.
- Whether the wait has a timeout.
- Under what conditions the resource is released.

Resources that can be involved:

- Mutexes or monitors.
- Read/write locks.
- Semaphores.
- Condition variables.
- Events or completion objects.
- Futures/promises or task dependencies.
- Connection pool slots.
- Worker pool slots.
- File/device locks or transaction locks.

Not every wait involves a lock. A task waiting on a future depends on another task; a worker waiting on a connection depends on a pool. A wait graph is useful when it models the true dependency type.

### 6.1. The Lock Owner May Not Be Running

A thread holding a lock may be:

- Executing inside the critical section.
- Preempted and waiting for CPU.
- Waiting on another lock.
- Performing I/O while still holding the lock.
- Blocked inside a callback or dependency.
- Terminated abnormally, leaving lock state corrupted depending on implementation.

If the owner waits on another resource, keep tracing down the wait chain.

### 6.2. Recursive and Reentrant Locks

Some locks allow the same thread to re-acquire a lock it already holds. With recursive locks, acquire and release counts must balance. Seeing a thread own a lock multiple times does not by itself prove deadlock.

Reentrant locks also do not eliminate deadlocks between two threads or across multiple locks acquired in inconsistent order.

## 7. Wait-For Graphs

A wait-for graph represents wait relationships among threads/tasks. In a simple model where each exclusive resource is held by one thread, draw an edge:

**Thread A → Thread B** if A waits on a resource currently owned by B.

Example:

~~~
Thread A -> Thread B
Thread B -> Thread C
Thread C -> Thread A
~~~

Three threads form a cycle. If every edge is an unbreakable wait and the resources are exclusive, the cycle represents a deadlock.

### 7.1. Graphs with Resource Nodes

A more detailed model uses two node types:

- Thread/task nodes.
- Resource/lock nodes.

Edges:

- Thread → Resource: the thread requests/waits for the resource.
- Resource → Thread: the resource is currently held by the thread.

Example:

```mermaid
flowchart LR
    A["Thread A"] -->|"waits for"| L2["Lock B"]
    L2 -->|"owned by"| B["Thread B"]
    B -->|"waits for"| L1["Lock A"]
    L1 -->|"owned by"| A
```

This graph shows Thread A waiting for Lock B owned by Thread B, and Thread B waiting for Lock A owned by Thread A.

### 7.2. Reducing to a Thread-to-Thread Graph

If every lock has a single owner, two edges passing through a resource can be collapsed into one thread-to-thread edge. This reduction simplifies cycle detection.

For semaphores or multi-slot pools, model instance counts/capacities accurately. A naive single-edge reduction can yield false conclusions if other slots remain available or can be released.

## 8. Cycle Detection

In a wait-for graph with exclusive resources and a single owner per resource, a cycle is a necessary and sufficient condition for deadlock within that model.

Example:

```text
A -> B
B -> C
C -> A
```

Cycle A → B → C → A means A waits on B, B waits on C, and C waits on A.

### 8.1. Not Every Cycle in a Raw Graph Is a Deadlock

If a graph mixes dependency types, has timeouts, cancellations, multi-slot resource pools, or edges representing non-mandatory logical relationships, a cycle might not produce an actual deadlock.

Verify:

- Is every edge an active, current wait?
- Does the resource have an exclusive owner?
- Could another owner or slot fulfill the request?
- Can timeouts or cancellations break the wait?
- Can an external actor satisfy the condition?
- Can owner threads progress and release resources?

### 8.2. Semaphores and Multi-Instance Resources

With a semaphore of N permits, a thread waiting for a permit does not necessarily wait on one specific thread. If a permit can be released by an activity outside the cycle, a cycle in a simplified graph may be insufficient for diagnosis.

With multi-instance resource types, use allocation/request graphs or deeper resource-state analysis accounting for available and allocated instances.

## 9. The Four Coffman Conditions for Deadlock

Classic deadlocks are explained by four conditions holding simultaneously:

1. **Mutual exclusion:** at least one resource can be used by only one activity at a time.
2. **Hold and wait:** an activity holds at least one resource while waiting to acquire others.
3. **No preemption:** resources cannot be forcibly taken away; owners must release them voluntarily per contract.
4. **Circular wait:** a closed chain of waiting exists.

Breaking at least one condition in the model prevents deadlocks covered by that model.

### 9.1. Examples of Breaking Conditions

| Condition | Possible Countermeasure |
| --- | --- |
| Mutual exclusion | Use immutable/shared-read state or shareable resources when semantics allow |
| Hold and wait | Acquire all needed resources atomically, or release held ones before waiting on others |
| No preemption | Use leases, timeouts, or safe reclamation mechanisms for reclaimable resources |
| Circular wait | Enforce a global lock order and always acquire in that order |

Not every resource can be shared or preempted. For example, you cannot arbitrarily strip a mutex from a thread mid-mutation of a data structure without breaking invariants.

## 10. Lock Ordering and Inconsistent-Order Deadlocks

A common cause is two code paths acquiring the same locks in opposite orders:

~~~
Path 1: Lock A -> Lock B
Path 2: Lock B -> Lock A
~~~

If both paths execute concurrently, one can hold A and wait for B while the other holds B and waits for A.

### 10.1. Enforcing a Global Order

You can assign a strict ordering to locks:

~~~
Lock A < Lock B < Lock C
~~~

Every code path must acquire locks in ascending order. If a lower-order lock is needed while holding a higher-order lock, redesign the flow or release the current lock under a safe protocol.

### 10.2. Lock Hierarchy

For large systems, documentation should describe:

- Which lock protects which object or subsystem.
- Which locks are allowed to nest.
- Acquisition order.
- Whether callbacks or external dependencies may be called while holding a lock.
- Which locks must never be held across I/O or task waits.

A lock hierarchy helps reviewers catch hazards before bugs reach production.

## 11. Deadlocks from Callbacks and Reentrant Calls

A function may hold an internal lock and invoke a caller-provided callback. The callback calls back into another API of the same library and tries to acquire the lock held by the outer call.

Example:

~~~
library_operation():
    lock(L)
    update_state()
    invoke_user_callback()
    unlock(L)

user_callback():
    library_query()  // attempts to acquire L
~~~

The outer call releases `L` only after the callback returns; the callback waits on `L`. This is a single-thread deadlock—no second thread is needed.

### 11.1. Mitigating Risk

- Avoid invoking external code while holding internal locks whenever possible.
- Snapshot the state needed by the callback and release the lock before calling it.
- Clearly specify which APIs are safe to call inside callbacks.
- Use event queues or message passing instead of synchronous callbacks where suitable.
- Do not rely on recursive mutexes to mask unsafe state transitions.

## 12. Deadlocks with Condition Variables, Futures, and Tasks

Not all deadlocks involve two mutexes.

### 12.1. Condition Variables

A thread may wait on a condition variable while another thread is expected to update a predicate and signal. Verify:

- Is the predicate protected by the proper mutex?
- Does waiting release the mutex according to condition-wait semantics?
- Can the signal be sent before the waiter begins waiting?
- Is the predicate re-checked in a loop?
- Can the thread exit or time out?

Condition variables generally require checking the predicate in a loop because wakeups do not guarantee the condition currently holds.

### 12.2. Future/Task Dependencies

A worker may synchronously wait on a future whose producing task is queued onto the same pool when no free workers remain. This produces thread-pool starvation or a structural dependency deadlock.

Example:

~~~
Worker 1: waits for Task B
Task B: queued, needs Worker 1 or another occupied worker
~~~

If all workers are blocked waiting on child tasks in the same pool, no worker remains to run child tasks. Inspect queues, pool capacity, and dependency graphs—not just lock graphs.

### 12.3. Thread-Pool Starvation

Pool starvation can look identical to deadlock: every worker is busy waiting on other work, queued tasks exist, yet no worker can run them. Expanding the pool may temporarily hide the symptom, but better fixes avoid blocking waits inside workers, separate pools, or use async continuations.

## 13. Deadlocks Across Multiple Processes or Services

Deadlocks can span multiple processes or services:

- Service A holds a database transaction lock and waits for a callback from Service B.
- Service B holds another resource or transaction and calls back into Service A.
- Two services wait on each other over synchronous RPC.
- A workflow holds a lease/resource while waiting on an operation that finishes only after the lease is released.

### 13.1. Distributed Wait-For Graphs

Nodes can represent processes, transactions, service operations, or resources; edges represent active wait dependencies. Correlation IDs and trace contexts across services are required to link operations.

One service cannot directly see another service's internal locks. Coordinate telemetry, transaction diagnostics, and distributed tracing.

### 13.2. Timeouts Limit Wait Duration Without Solving Every Deadlock

A timeout can end an RPC or lock wait, but if the server-side operation keeps running, resources remain held. Cancellation must propagate to the execution site and terminal state must be confirmed.

For transactions, rollback or abort must adhere to database semantics. Do not assume a client timeout proves the transaction rolled back.

## 14. Safely Capturing Thread Snapshots

When suspecting deadlock, choose capture methods with minimal workload impact that still collect enough data.

General workflow:

1. Record timestamp, process ID, instance ID, and runtime version.
2. Capture thread snapshots or dumps using platform-supported tools.
3. Save stack traces, thread states, and lock ownership if available.
4. Record CPU, memory, queue depth, and request latency at the same time.
5. Repeat captures after an interval for comparison.
6. Protect dump files since they may contain sensitive data.

### 14.1. Capturing Can Pause or Slow the Process

Some tools pause processes/threads or require runtime safepoint coordination. Capturing memory dumps can consume significant time and disk space. In production, start with lighter thread snapshots if they suffice to answer the question.

### 14.2. Do Not Capture Unboundedly

Set capture count limits, intervals, maximum sizes, and retention policies. Many consecutive large dumps can fill disks or worsen an ongoing outage.

### 14.3. Record How Snapshots Were Taken

Save:

- Tool and version.
- Command or capture mode.
- Start/end timestamps.
- Process/runtime version.
- Enabled filters and providers.
- Whether a pause/safepoint occurred if known.
- Tool warnings or dropped events.

This metadata aids comparison and reproduction.

## 15. Building a Wait-For Graph from Snapshots

A practical workflow:

1. List threads/tasks and their states.
2. Identify threads waiting on locks, conditions, futures, or resources.
3. Determine the owner or producer responsible for satisfying the wait.
4. Add edges from waiters to owners/producers.
5. Repeat until chains end at an advancing activity or form a cycle.
6. Verify resource types, ownership, timeouts, and release feasibility.
7. Compare against subsequent snapshots to confirm the relationship persists.

### 15.1. Wait Table Before Drawing the Graph

You can construct a table:

| Waiter | Wait Target | Owner/Producer | Stack Location | Timeout? |
| --- | --- | --- | --- | --- |
| Thread A | Lock B | Thread B | Cache.refresh | No |
| Thread B | Lock A | Thread A | Logger.flush | No |

From this table, reduce to A → B and B → A.

### 15.2. Verify Ownership

If the tool does not report lock owners, proceed carefully. You can infer from code paths or add instrumentation in a reproduction environment, but never assign ownership solely because a function name appears in a stack.

For native locks, you may need a debugger, symbols, and runtime/kernel details to match resource addresses and owners.

## 16. Example: Two-Mutex Deadlock

Two subsystems both need to update the cache and logger:

~~~
Thread A:
    acquire(CacheLock)
    update_cache()
    acquire(LoggerLock)
    write_log()
    release(LoggerLock)
    release(CacheLock)

Thread B:
    acquire(LoggerLock)
    format_cache_status()
    acquire(CacheLock)
    read_cache()
    release(CacheLock)
    release(LoggerLock)
~~~

If Thread A holds `CacheLock` and waits for `LoggerLock`, while Thread B holds `LoggerLock` and waits for `CacheLock`, the wait-for graph has a cycle:

```mermaid
flowchart LR
    A["Thread A"] -->|"waits for LoggerLock"| B["Thread B"]
    B -->|"waits for CacheLock"| A
```

### 16.1. Remediation Direction

- Enforce acquiring `CacheLock` before `LoggerLock` on every call path, if contracts permit.
- Avoid calling the logger while holding `CacheLock`; build a log record/snapshot and release the lock first.
- Shorten critical sections.
- Avoid callbacks or I/O inside locked regions.
- Add lock-order assertions in test builds if supported by the platform.

After fixing, audit every code path acquiring both locks, not just the two observed stacks.

## 17. Example: Thread-Pool Starvation Without a Lock Cycle

Suppose a pool has two workers:

~~~
Worker 1: runs ParentTask, synchronously waits on ChildTask A
Worker 2: runs ParentTask, synchronously waits on ChildTask B
Queue: ChildTask A, ChildTask B
~~~

Both workers are occupied by waiting parent tasks; child tasks need workers from the same pool and never execute. This is pool starvation/structural deadlock even without a mutex cycle.

### 17.1. Remediation Direction

- Never block a worker waiting synchronously on child tasks in the same pool.
- Use async continuations or composition instead of synchronous waits.
- Isolate blocking workloads onto a separate pool.
- Use a scheduler with work-stealing or helping semantics if appropriate.
- Bound task nesting depth and test for pool starvation.

Increasing pool size may hide the scenario under light load, but it is not guaranteed to solve unbounded nesting.

## 18. Supporting Tools and Data Sources

Specific tools depend on the platform; pick tools based on the needed evidence:

| Tool/Source | Useful Data | Limitations |
| --- | --- | --- |
| Thread dump/stack snapshot | Thread states and stacks | May lack lock owners or native details |
| Process/core dump | Memory, threads, and native state | Large, sensitive, and may require symbols |
| Runtime diagnostic API | Lock, task, GC, or scheduler metadata | Depends on runtime/version and providers |
| Debugger | Thread contexts, stacks, lock objects, memory | Can pause process and needs matching symbols |
| OS tracing | Thread scheduling, futexes, waits, syscalls | Does not inherently understand runtime abstractions |
| Profiler | CPU, blocking, contention, and call paths | Sampling may miss short events |
| Distributed tracing | Cross-service/request dependencies | Useful only if context propagates and spans are complete |
| Application telemetry | Queues, pools, lock timings, operation IDs | Requires instrumentation without excessive overhead |

No single tool is always sufficient. Thread snapshots locate wait points; OS tracing confirms kernel blocks; application tracing identifies which request created the dependency.

## 19. Remediation and Recovery After Confirming Deadlock

Before intervening, weigh the value of preserving evidence against user impact.

Options:

- Capture additional snapshots or dumps to preserve evidence.
- Cancel specific operations if APIs support safe cancellation.
- Abort transactions or release leases per contract.
- Restart an isolated worker/process if recovery is impossible.
- Restart the whole service as a last resort when impact is broad.
- Disable the deadlock-inducing feature or code path via config if possible.

### 19.1. Do Not Force-Unlock Arbitrarily

Force-unlocking a mutex held by another thread can leave data structures half-mutated and cause memory corruption or elusive bugs. Use only recovery mechanisms designed for that resource type.

### 19.2. Recovery Requires Idempotency and Side-Effect Checks

If restarting a worker when a request's commit status is unclear, retries may execute side effects twice. Check operation IDs, idempotency keys, transaction status, or reconciliation before re-running work.

### 19.3. Post-Recovery Verification

- Do request/queue backlogs drop?
- Do lock owners and wait graphs clear?
- Do workers resume completing tasks?
- Are any transactions or resources left dangling?
- Does the incident recur along the same code path?

## 20. Preventing Deadlocks

Design practices that reduce risk:

- Enforce global lock acquisition ordering.
- Keep critical sections short.
- Avoid I/O, callbacks, and external calls while holding locks.
- Do not synchronously wait on child tasks within a saturable worker pool.
- Use timeouts/cancellations with clear semantics for expirable waits.
- Prefer immutable data, message passing, or single-owner models where fitting.
- Design a lock hierarchy and document ownership.
- Minimize lock nesting.
- Instrument lock wait/hold durations.
- Run concurrency and fault-injection tests.

### 20.1. Timeouts Do Not Replace Lock Ordering

Timeouts help threads escape waits, but if operations continually time out and retry, the system can still stall or enter livelock. Lock ordering prevents cycles by design; timeouts are an extra safeguard.

### 20.2. Try-Lock and Rollback

One strategy attempts to acquire locks in order, releasing held locks and backing off if a lock is unavailable. Apply backoff/jitter or fair policies to prevent threads from continually colliding into livelock.

## 21. Measurement and Diagnostics

Useful metrics and metadata:

| Category | Metrics |
| --- | --- |
| Thread | Thread count, state, CPU time, age, and stack snapshots |
| Lock | Owner, waiter count, wait duration, hold duration, and lock identity |
| Wait graph | Node/edge counts, cycle count, resource types, and cycle members |
| Worker pool | Active/idle workers, queue depth, rejected tasks, and task age |
| Task | Enqueue/start/complete times, dependencies, and cancellation status |
| Process | Process ID, runtime version, restart count, and uptime |
| Request | Correlation/trace ID, endpoint, duration, and status |
| OS/host | CPU ready/wait, throttling, context switches, and kernel waits |
| Capture | Tool/version, timestamp, capture duration, warnings, and dump size |

### 21.1. Symptoms and Possible Causes

| Symptom | Possible Cause | Check Direction |
| --- | --- | --- |
| Many hung requests, low CPU | Deadlock or I/O wait | Thread snapshots, wait targets, and owners |
| Two threads BLOCKED on two locks | Lock-order inversion | Build wait-for graph and verify owners |
| Worker pool full, queue not draining | Pool starvation or blocked tasks | Task dependencies, worker stacks, and queue age |
| One thread stalls while system progresses | Starvation or lock contention | Wait durations and scheduler/lock fairness |
| High CPU without output | Livelock or retry loop | Profiles, event sequences, and operation progress |
| Runnable threads not executing | CPU quota/host scheduler contention | OS scheduler and throttling metrics |
| One snapshot has a cycle, next has none | Transient deadlock broken or incomplete graph | Check timeouts, cancellations, and event history |
| Deadlock appears only on callbacks | Reentrancy or callback under lock | Callback stacks and lock ownership |
| Deadlock spans services | RPC/transaction dependency cycle | Distributed traces, transaction waits, correlation IDs |
| Duplicate side effects after restart | Unclear operation commit state | Idempotency and transaction reconciliation |

### 21.2. Investigation Workflow

1. Determine scope of impact: one request, one pool, one process, or multiple services.
2. Record process/runtime version, timestamp, and relevant workload.
3. Capture one thread snapshot; take follow-up captures if the process stays alive.
4. Group threads by state and stack location.
5. Identify waiters, wait targets, and owners/producers.
6. Build a wait-for graph and detect cycles.
7. Check resource capacity, timeouts, cancellations, and external dependencies.
8. Distinguish lock deadlocks from pool starvation, I/O waits, starvation, and livelock.
9. Preserve needed dumps/traces, then choose the least disruptive recovery.
10. Fix root causes, add tests, and verify cycles are gone.

## 22. Common Misconceptions

**"Many WAITING threads mean deadlock."** False. Threads may be waiting on I/O, timers, conditions, or upcoming messages.

**"Low CPU proves deadlock."** False. Processes may be idle, waiting on networks, or blocked by a slow dependency.

**"One BLOCKED thread is enough to find the root cause."** Insufficient. You need to know which resource is blocking it and who owns it.

**"Every cycle in a graph is a deadlock."** False if resources have multiple instances, timeouts, cancellations, or edges that are not mandatory waits.

**"Thread dumps are always perfect simultaneous snapshots."** Not necessarily. Captures may execute sequentially or alter timing.

**"Timeouts always solve deadlocks."** False. Underlying operations may keep running; retries can trigger livelock or duplicate side effects.

**"Increasing thread pool size permanently fixes pool starvation."** False. Unbounded task nesting or blocking dependencies can exhaust even larger pools.

**"You can force-unlock to keep the process running."** Unsafe if protected data structures are mid-update.

**"Restarting fixed the bug."** Restarting only restores service temporarily. If lock ordering or dependency cycles remain, deadlock can recur.

## 23. Self-Check

**Question 1.** How does deadlock differ from lock contention?

**Answer:** Contention is competition for a resource and resolves when the owner releases the lock; deadlock is a wait cycle where no participant can advance to break the cycle.

**Question 2.** What data do thread snapshots typically provide?

**Answer:** Thread ID/state, stack traces, and depending on the tool, lock ownership, wait targets, workers/tasks, and runtime metadata.

**Question 3.** What does an edge A → B mean in a wait-for graph?

**Answer:** Activity A waits on a resource or condition currently owned/controlled by B in the graph model.

**Question 4.** When is a cycle strong evidence of deadlock?

**Answer:** When edges represent active waits, resources have exclusive ownership, no alternative slots exist, timeouts/cancellations cannot break the wait, and owners cannot progress to release.

**Question 5.** What are the four Coffman conditions?

**Answer:** Mutual exclusion, hold and wait, no preemption, and circular wait.

**Question 6.** Why can thread-pool starvation look like deadlock?

**Answer:** Every worker can block waiting on child tasks while child tasks sit in the queue with no free workers left to run them.

**Question 7.** Why should you avoid force-unlocking a mutex?

**Answer:** The owner may be mid-update on shared data; stripping the lock breaks invariants and causes corruption.

**Question 8.** Why are multiple snapshots needed?

**Answer:** A single snapshot reflects only one instant; multiple snapshots show whether wait relationships persist or are transient.

**Question 9.** After an RPC times out, can you assume the server stopped the operation?

**Answer:** No. Cancellation must be propagated and confirmed; check transaction or side-effect status before retrying.

**Key Takeaway:** Thread snapshots show where threads/tasks are and what they wait on; wait-for graphs connect waiters to owners or producers to spot cycles. With exclusive resources and clear ownership, cycles strongly indicate deadlock; with multi-slot semaphores, futures, I/O, or distributed dependencies, use finer-grained models. Distinguish deadlocks from contention, starvation, livelock, and thread-pool starvation. Capture multiple snapshots, record tool/runtime versions, verify lock identities, and check timeouts/cancellations before concluding. Do not force-unlock arbitrarily; recovery must preserve state and prevent duplicate side effects. These principles apply to the runtime of programs and software in general, independent of programming language.
