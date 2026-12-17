# Analyzing Deadlocks with Thread Dumps and Dependency Graphs

Deadlock occurs when a group of threads or tasks wait on one another in a cycle such that no member can proceed to release resources. In Java, the most common cause is inconsistent lock acquisition ordering, yet wait cycles can also span `ReentrantLock`, semaphores, connection pools, `Future`s, executors, or library-managed resources.

Thread dumps show whether threads are running or waiting, which locks are held, and which threads are waiting. Wait-for graphs turn that information into a dependency graph to reveal cycles. Analysis must combine multiple snapshots over time, application state, and resource limits; a single thread in `WAITING` or `BLOCKED` state is not enough to conclude deadlock.

## 1. What Is a Deadlock?

Deadlock is a state where a group of threads cannot progress because each thread waits for a condition or resource that can only be freed by another thread within the same group. No thread in the cycle can continue to break the wait.

Classic two-lock example:

- Thread A holds lock X and waits for lock Y.
- Thread B holds lock Y and waits for lock X.

A cannot acquire Y until B releases Y. B cannot acquire X until A releases X. Neither can reach the code that releases its lock.

~~~text
Thread A                 Thread B
--------                 --------
holds Lock X             holds Lock Y
waits for Lock Y  ---->  waits for Lock X
       ^                       |
       |_______________________|
               cycle
~~~

Deadlocks can immobilize part of an application's threads for long periods or indefinitely. If those threads serve requests, borrow connections, or run critical background tasks, throughput drops and queues grow until the system exhausts other resources.

## 2. Four Necessary Conditions for Deadlock

The classic model defines four necessary conditions. If a system breaks at least one condition across all relevant execution paths, deadlock under that model cannot form.

1. **Mutual exclusion:** a resource can be used exclusively by only one thread at a time, such as an intrinsic monitor or exclusive lock.
2. **Hold and wait:** a thread holds at least one resource while continuing to wait for another resource.
3. **No preemption:** resources cannot be forcibly taken from their owner; the owner must release them voluntarily.
4. **Circular wait:** there is a cycle where thread A waits for a resource held by B, B waits for a resource held by C, and eventually some thread waits for a resource held by A.

Not every application needs to prove all four conditions in every scenario, yet this is a useful framework for examining how deadlocks form.

### 2.1. Reversed lock order example

~~~java
final Object accountLock = new Object();
final Object ledgerLock = new Object();

void updateAccount() {
    synchronized (accountLock) {
        synchronized (ledgerLock) {
            updateBalanceAndLedger();
        }
    }
}

void reconcileLedger() {
    synchronized (ledgerLock) {
        synchronized (accountLock) {
            reconcile();
        }
    }
}
~~~

If both methods run concurrently, the first thread can hold `accountLock` and wait for `ledgerLock`; the second holds `ledgerLock` and waits for `accountLock`. Inconsistent lock acquisition order creates a circular wait.

### 2.2. Deadlocks do not involve only two threads

A cycle can involve many threads:

~~~text
T1 holds A, waits for B
T2 holds B, waits for C
T3 holds C, waits for A

T1 -> T2 -> T3 -> T1
~~~

During production investigations, do not search only for pairs of threads with matching stack traces. Cycles can cross multiple components, multiple locks, or multiple resource types.

## 3. Deadlock vs. Easily Confused Wait States

Not every waiting thread is deadlocked. A thread pool worker waiting on an empty queue, a thread waiting on a socket, or a thread waiting on a condition can be normal state.

| Phenomenon | Characteristics | How to distinguish |
| --- | --- | --- |
| Deadlock | Unbreakable dependency cycle | Wait-for graph has a cycle with actual owner/waiter edges |
| Starvation | A thread repeatedly fails to acquire a resource because others are prioritized or monopolize it | Cycle not required; other threads keep progressing |
| Livelock | Threads stay active but continually yield/change state yielding no useful progress | CPU may stay active; logs show repeated retries or yields |
| Thread pool starvation | Tasks wait on other tasks needing workers in the same pool, with all workers occupied | Can create logical deadlock without a monitor lock cycle |
| Slow operation | A thread waits on slow I/O or dependency | Owner/dependency resumes once I/O finishes |
| Long lock contention | Many threads wait on the same lock; owner keeps running and eventually releases | No closed wait cycle |

### 3.1. BLOCKED, WAITING, and TIMED_WAITING

States in a thread dump are clues, not conclusions:

- **BLOCKED:** thread is waiting to acquire an intrinsic monitor, usually for a `synchronized` block/method.
- **WAITING:** thread is waiting indefinitely for another action, e.g., `Object.wait`, `Thread.join`, `LockSupport.park`, or certain locks/conditions.
- **TIMED_WAITING:** thread is waiting with a time bound, e.g., `sleep`, timed `wait`, timed `join`, or `parkNanos`.
- **RUNNABLE:** thread may be running or ready to run; in the JVM, some native/I/O operations also report as `RUNNABLE`.

A `WAITING` thread can be a normal idle worker. A `BLOCKED` thread may just be waiting long on a lock whose owner is doing valid work. Check lock owners, stack traces, related threads, and changes across snapshots.

### 3.2. `Object.wait` differs from monitor waiting

When a thread calls `Object.wait` while owning a monitor, it releases that monitor and waits for notification/timeout/interruption. Therefore, a thread `WAITING` at `Object.wait` no longer holds the monitor it released. However, it may still hold other locks acquired earlier.

This matters when building dependency graphs: never treat every lock appearing near a `wait` call as a resource still held by that thread. Read locked-monitor sections and the waiting API's semantics.

## 4. What Evidence Does a Thread Dump Provide?

A thread dump is a point-in-time snapshot of JVM threads. It typically includes:

- Thread name and ID.
- Thread state.
- Stack trace at dump capture time.
- Monitors the thread is waiting on or owns.
- Certain held ownable synchronizers.
- Wait/owner relationships identifiable by the JVM.
- JVM-detected deadlock details if present.

Thread dumps do not explain business root causes by themselves. They show where threads are and what they are waiting on; analysts must map stack traces to code paths, lock ordering, resource ownership, and dependency states.

### 4.1. Capturing thread dumps with `jcmd`

On HotSpot/OpenJDK, use:

~~~text
jcmd <pid> Thread.print -l
~~~

Depending on JDK version, `-l` adds lock details. The command requires proper permissions to access the process. If the application runs in a container, run inside the right namespace or an environment that can see the JVM PID.

Another option:

~~~text
jstack -l <pid>
~~~

The `-l` flag requests additional lock information in the thread dump. Syntax and permissions depend on JDK/OS; use the tooling bundled with the running runtime.

### 4.2. SIGQUIT on Linux/Unix

With HotSpot on Unix-like systems, sending SIGQUIT to the JVM normally instructs the JVM to print a thread dump to the process standard output/error. Where logs go depends on how the service manages stdout/stderr and container logging.

Never send signals arbitrarily without knowing the log destination or operational runbook. Using `jcmd` is usually easier to control and less error-prone.

### 4.3. Capturing multiple snapshots

A single snapshot shows state at only one instant. To separate deadlock from lock contention or slow I/O, take multiple thread dumps spaced a few seconds apart or aligned with processing durations.

Compare:
- Which threads remain at the exact same stack frames?
- Which threads continue waiting on the exact same locks?
- Do lock owners change?
- Do any threads progress and release locks?
- How do queue depth, request latency, and dependency metrics evolve?

If a lock owner/waiter cycle stays unchanged across multiple snapshots and the JVM reports a deadlock, the evidence is very strong. If the owner keeps executing and stacks advance, it may just be a long critical section.

Do not take dumps continuously at high frequency in production without accounting for overhead, log volume, and data protection procedures.

## 5. Reading a Thread Dump

An illustrative thread dump snippet:

~~~text
"worker-A" #41 prio=5 tid=0x... BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.AccountService.reconcile(AccountService.java:42)
    - waiting to lock <0x00000001> (a java.lang.Object)
    - locked <0x00000002> (a java.lang.Object)

"worker-B" #42 prio=5 tid=0x... BLOCKED
   java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.LedgerService.update(LedgerService.java:77)
    - waiting to lock <0x00000002> (a java.lang.Object)
    - locked <0x00000001> (a java.lang.Object)
~~~

How to read it:

- `worker-A` is waiting on object monitor `0x00000001` and holds `0x00000002`.
- `worker-B` is waiting on object monitor `0x00000002` and holds `0x00000001`.
- The two relationships form a cycle.

Object IDs in a thread dump are diagnostic identifiers within that snapshot, not stable native pointer addresses across multiple dumps. Never compare lock IDs across separate runs as global identifiers.

### 5.1. Finding `waiting to lock` lines

For intrinsic monitors, lines such as `waiting to lock` and `locked` identify awaited and held monitors. Exact labels can vary by JDK version and dump format.

Read the stack trace alongside them to see which method the thread is waiting in and which code path acquired the lock. The top stack frame is normally the wait point; frames below show the call chain leading there.

### 5.2. Finding `parking to wait for` lines

Locks like `ReentrantLock` rely on `AbstractQueuedSynchronizer` and `LockSupport.park`. Thread dumps show threads in `WAITING` or `TIMED_WAITING` with stack frames in `LockSupport`, `AQS`, or `ConditionObject`.

In this case, inspect the `ownable synchronizers` section to find which synchronizer a thread owns and see who is waiting for it. Not every park is a deadlock: idle workers, semaphore waiters, and condition waits also park normally.

### 5.3. Distinguishing lock owner from lock creator

The thread owning a lock at dump time is the thread currently holding synchronization ownership. It may not be the thread that instantiated the lock object. Where an object was constructed does not reveal who holds it right now.

During investigations, focus on ownership at the time of waiting, then trace stacks and code to find the acquisition paths.

## 6. Building a Wait-For Graph

A wait-for graph represents dependency relationships. The simplest form uses threads as nodes and draws edges from each waiting thread to the thread owning the resource it needs.

~~~text
T1 --waits for lock owned by--> T2
T2 --waits for lock owned by--> T3
T3 --waits for lock owned by--> T1
~~~

The cycle `T1 -> T2 -> T3 -> T1` reveals a circular wait. If wait and ownership edges are accurate, no thread in the cycle can advance to release its lock.

### 6.1. Resource allocation graph

A bipartite graph with two node types can also be used:
- Thread/task nodes.
- Resource/lock nodes.

Request edges go from thread to resource. Assignment edges go from resource to owner thread.

~~~text
T1 --> Lock B --> T2 --> Lock C --> T3 --> Lock A --> T1
       request    owner  request    owner  request    owner
~~~

For multi-instance resources, such as a 20-connection pool, model instance counts and owners. A cycle in a simple graph does not always prove deadlock if resources have multiple instances or preemption/timeout mechanisms. Resource semantics must be considered.

### 6.2. Dependency table example

| Thread | Holds | Waiting for | Waiting on owner |
| --- | --- | --- | --- |
| T1 | AccountLock | LedgerLock | T2 |
| T2 | LedgerLock | AuditLock | T3 |
| T3 | AuditLock | AccountLock | T1 |

Graph:

~~~text
T1 -> T2 -> T3 -> T1
~~~

Once a cycle is found, locate the code paths producing that lock acquisition order. Do not merely adjust timeouts to hide the cycle from dashboards; eliminate or control the root cause.

### 6.3. Dependency graphs beyond monitors

In real systems, dependencies can include:
- Intrinsic monitors.
- `ReentrantLock` or `ReadWriteLock`.
- Semaphore permits.
- Connection pool slots.
- Executor workers.
- `Future`/`CompletionStage`.
- Latches, barriers, or conditions.
- Native locks or library-managed resources.

A thread can wait on a connection while holding a lock; the connection holder waits on a `Future` needing a worker; that worker waits on the first lock. Cycles can traverse multiple resource types, not only monitors.

## 7. Deadlocks Across `ReentrantLock` and Ownable Synchronizers

`ReentrantLock` provides exclusive locking controllable via `try/finally` and supports timed/interruptible acquisition. It does not prevent deadlocks if code acquires multiple locks in inconsistent orders.

~~~java
final ReentrantLock accountLock = new ReentrantLock();
final ReentrantLock ledgerLock = new ReentrantLock();

void updateAccount() {
    accountLock.lock();
    try {
        ledgerLock.lock();
        try {
            updateBalanceAndLedger();
        } finally {
            ledgerLock.unlock();
        }
    } finally {
        accountLock.unlock();
    }
}

void reconcileLedger() {
    ledgerLock.lock();
    try {
        accountLock.lock();
        try {
            reconcile();
        } finally {
            accountLock.unlock();
        }
    } finally {
        ledgerLock.unlock();
    }
}
~~~

This example still has reversed lock ordering. Unlocking in `finally` guarantees release when methods exit via exceptions, but cannot break a deadlock while two threads wait on each other.

### 7.1. Thread dumps with ownable synchronizers

`ReentrantLock` and certain other synchronizers are recognized by the JVM as ownable synchronizers. Thread dumps can list synchronizers owned by threads and threads waiting on them.

When analyzing:
1. Locate `WAITING`/`TIMED_WAITING` threads inside AQS or `LockSupport`.
2. Inspect the `locked ownable synchronizers` section.
3. Match awaited synchronizers to owner threads.
4. Add edges to the wait-for graph.
5. Check for cycles and compare with subsequent snapshots.

Do not conclude every thread `WAITING` in `LockSupport` is deadlocked. Semaphores, queues, executors, and conditions also park.

### 7.2. Using `tryLock` with timeouts

When a simple lock order cannot be designed, timed acquisition can help avoid indefinite waits:

~~~java
boolean acquired = accountLock.tryLock(100, TimeUnit.MILLISECONDS);
if (!acquired) {
    return false;
}
try {
    // Perform work requiring accountLock.
} finally {
    accountLock.unlock();
}
~~~

Timeouts turn indefinite waits into handleable outcomes, though they do not fix races or business logic automatically. When acquisition fails, roll back partial work, release previously acquired resources, and decide between backoff retry or error reporting. Never retry immediately in a tight loop.

### 7.3. `lockInterruptibly`

`ReentrantLock.lockInterruptibly` lets a thread be interrupted while waiting for a lock. This is an option when lifecycles support cancellation.

~~~java
try {
    accountLock.lockInterruptibly();
    try {
        updateAccount();
    } finally {
        accountLock.unlock();
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    cancelOperation();
}
~~~

Interruption only works if code and waiting APIs support it. Never assume interrupting will forcibly revoke a lock from its owner or halt an unresponsive native call.

## 8. Deadlocks Across Executors and Futures

No monitor cycle is needed to stall system progress. Thread pool starvation happens when running workers wait on child tasks submitted to the same pool while no free workers remain to run those child tasks.

Example with a single-worker pool:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(1);

Future<Integer> parent = executor.submit(() -> {
    Future<Integer> child = executor.submit(() -> 42);
    return child.get();
});
~~~

The parent task occupies the sole worker and waits on the child `Future`. The child task sits in the queue unable to run because the parent holds the worker. This is a logical deadlock caused by worker dependencies.

### 8.1. Recognizing this in thread dumps

Thread dumps can show workers blocked in `Future.get` or `CompletableFuture.join` while the queue holds unstarted tasks. Thread dumps do not always show the edge from a `Future` to a queued task; supplement with executor metrics, task submission logs, and parent/child relationships.

Signals:
- Active workers equal pool maximum.
- Worker stacks stopped at `Future.get`, `join`, or blocking waits.
- Queue contains tasks that must complete to resolve those futures.
- Zero idle workers to run child tasks.
- Completion rate drops to zero while tasks remain queued.

### 8.2. Prevention

- Avoid blocking waits on child tasks inside the same bounded pool.
- Use asynchronous composition instead of calling `get`/`join` inside workers.
- Separate executors for different dependencies or task types.
- Ensure sufficient worker capacity for the dependency structure if blocking remains unavoidable.
- Never let parent tasks hold locks or connections while waiting on child tasks.
- Monitor active workers, queue depth, task age, and completion rate.

Increasing pool size may hide symptoms in one configuration, yet if nesting is unbounded or all workers can wait on one another, deadlock can recur.

## 9. Deadlocks Across Connection Pools and Semaphores

One request can hold a DB connection and wait on another permit; another request holds that permit and waits on a DB connection. This is a circular wait across two resource pools.

Example:
- T1 acquires a DB connection, then waits on semaphore S.
- T2 acquires semaphore S, then waits on a DB connection.
- DB pool runs out of connections because T1/T2 or similar threads hold them.
- Neither thread can progress to release its resource.

### 9.1. Analyzing acquisition order

For every request path, list the order:
1. Acquire permit.
2. Acquire connection.
3. Acquire lock.
4. Call downstream.
5. Wait on Future/callback.
6. Release each resource.

Compare orders across paths that can run concurrently. If path A acquires resource X then Y while path B acquires Y then X, a circular wait is possible.

### 9.2. Do not hold resources while waiting on unrelated I/O

Release connections after queries before making HTTP calls when transaction semantics permit. Never hold locks while waiting on remote services. Never hold CPU permits while waiting on the network. Shortening resource hold times lowers cycle probability and increases capacity.

### 9.3. Pool timeouts are not a complete fix

Connection acquisition timeouts or semaphore timeouts can help threads escape certain wait states. However, if timeouts trigger immediate retries or resources are not returned in `finally`, the system can still overload or deadlock differently.

Timeouts must coordinate with overall deadlines, retry limits, backoff, and cleanup. When acquisition fails, release all previously acquired resources according to ownership.

## 10. Using `ThreadMXBean` to Detect Deadlocks

The Java Management API provides `ThreadMXBean` to find deadlocks among JVM-managed threads.

~~~java
ThreadMXBean threadMXBean =
        ManagementFactory.getThreadMXBean();

long[] deadlockedIds = threadMXBean.findDeadlockedThreads();

if (deadlockedIds != null) {
    ThreadInfo[] infos =
            threadMXBean.getThreadInfo(deadlockedIds, true, true);

    for (ThreadInfo info : infos) {
        logDeadlockedThread(info);
    }
}
~~~

`findDeadlockedThreads` searches for deadlock cycles involving object monitors and ownable synchronizers tracked by the JVM. `findMonitorDeadlockedThreads` checks only object monitors. The method returns `null` if no deadlock is found at check time.

`ThreadMXBean` is a snapshot, does not replace thread dumps, and does not detect every business dependency or deadlock outside the JVM. It may not know that a request is waiting on an external service quota or that a queued task will never be scheduled.

### 10.1. Enabling periodic checks

Run periodic checks at a moderate interval and alert when deadlocks are found. Do not poll too aggressively; deadlock monitoring and thread dumps carry overhead. Record thread ID, name, state, lock owner, and stack trace alongside timestamps and instance IDs.

If a deadlock is detected:
- Capture a full thread dump.
- Record executor, connection pool, and dependency metrics.
- Preserve snapshots for post-incident analysis.
- Do not automatically restart every instance without a recovery and data-preservation policy.

### 10.2. Limitations with virtual threads

Virtual thread monitoring support and tool output vary across JDK releases. Some traditional thread management APIs were designed around platform threads; do not assume all virtual threads appear identically in older `ThreadMXBean` views or legacy dump formats.

For virtual-thread workloads, use JDK-appropriate tooling, JFR, and executor/application metrics. Dependency analysis still requires semaphore, connection pool, queue, and task lifecycle visibility.

## 11. Production Deadlock Investigation Workflow

A repeatable workflow:

1. **Identify symptoms:** request timeouts, falling throughput, exhausted pools, growing queues, or unresponsive health checks.
2. **Capture scope:** affected instances, endpoints, tenants, start time, and blast radius.
3. **Collect metrics:** thread counts/states, active pools, queue depths, pending connections, CPU, RSS, and latency.
4. **Take a thread dump:** using `jcmd` or the runtime's equivalent tool on the right JVM.
5. **Take follow-up snapshots:** verify which threads/locks stay frozen and whether owners change.
6. **Find lock owners/waiters:** inspect `waiting-to-lock`, `locked monitors`, and `ownable synchronizers`.
7. **Construct the wait-for graph:** connect waiting threads to owners or required resources.
8. **Locate the cycle:** verify the cycle is closed and no thread inside the cycle progresses.
9. **Expand the dependency graph:** add `Future`s, executor queues, semaphores, connection pools, and native resources.
10. **Map to code:** trace stacks back to call sites and resource acquisition order.
11. **Select mitigation:** bounded rollback/retry, stop accepting tasks, controlled restart, or failover per runbook.
12. **Fix root cause:** lock ordering, resource lifecycles, task composition, or concurrency limits.
13. **Reproduce and test:** generate controlled contention and verify the cycle is gone.
14. **Verify post-deploy:** confirm latency, queues, pools, and deadlock alerts return to baseline.

### 11.1. Never just restart and discard evidence

Restarting frees deadlocked threads and temporarily restores service, yet it destroys thread state and can erase crucial evidence. When operations allow, collect dumps, metrics, and logs before restarting.

For deadlocks severely impacting availability, runbooks may prioritize fast recovery. Even then, automate capturing diagnostic artifacts before or alongside restart if it does not delay recovery.

## 12. Deadlock Prevention Measures

### 12.1. Global lock ordering

Define a uniform lock acquisition order. For instance, every code path must acquire `AccountLock` before `LedgerLock`. No method is allowed to invert the order.

Assign lock ranks:
- Lock rank 10: account.
- Lock rank 20: ledger.
- Lock rank 30: audit.

Code may acquire only locks with a higher rank than locks currently held. This convention is easy to review and can be enforced via assertions in test/debug environments.

### 12.2. Minimize nested locks

Hold at most one lock at a time when possible. Split critical sections, copy needed data under lock, and perform I/O outside lock. Do not invoke callbacks or external code while holding locks unless callback behavior is strictly controlled.

### 12.3. Use `tryLock` and controlled timeouts

Timed `tryLock` avoids indefinite waits. On failure, roll back partial work and release acquired resources. Use backoff/jitter if retrying; avoid tight spin loops that spike CPU.

### 12.4. Reduce hold-and-wait

When multiple resources are needed, consider:
- Acquiring all in a fixed order.
- Checking capacity first and acquiring transactionally with rollback.
- Releasing existing resources before waiting for the next resource.
- Moving work to a state machine or async composition so workers/locks are not held while waiting.

No single rule fits every resource; respect transaction semantics and ownership.

### 12.5. Enforce timeouts at resource boundaries

Set timeouts for locks, connection acquisition, semaphores, `Future`s, and I/O. Timeouts make failures bounded and help escape certain cycles, yet require error handling, cleanup, and an overall deadline. Misconfigured timeouts can turn a deadlock into a retry storm.

## 13. Testing Deadlocks and Lock Ordering

Single-threaded unit tests rarely catch deadlocks. Use controlled concurrency tests:

- Use `CountDownLatch` or `CyclicBarrier` to synchronize two threads right before acquiring the second lock.
- Execute code paths with opposite acquisition orders concurrently.
- Add test timeouts so CI suites never hang indefinitely.
- Capture thread dumps upon timeout to preserve evidence.
- Verify new lock orderings across repeated runs and parallel loads.
- Test exception paths to confirm locks always release in `finally`.
- Test cancellation and shutdown while threads wait on locks or resources.

Illustrative test intentionally forcing reversed order:

~~~java
CountDownLatch bothHaveFirstLock = new CountDownLatch(2);

Runnable pathA = () -> {
    synchronized (lockA) {
        bothHaveFirstLock.countDown();
        await(bothHaveFirstLock);
        synchronized (lockB) {
            workA();
        }
    }
};

Runnable pathB = () -> {
    synchronized (lockB) {
        bothHaveFirstLock.countDown();
        await(bothHaveFirstLock);
        synchronized (lockA) {
            workB();
        }
    }
};
~~~

This illustrates the bug, not production code. Both threads hold their first lock and wait on the other lock. Real tests should run in isolated test processes or under watchdogs that collect dumps on timeout, because deadlocked threads cannot terminate on their own.

## 14. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| A `BLOCKED` thread is definitely deadlocked | May just be waiting on an active owner; look for a cycle |
| A `WAITING` thread is stuck | Idle workers or condition waits can be normal |
| Only `synchronized` deadlocks | `ReentrantLock`, semaphores, pools, `Future`s, and external resources can also form cycles |
| A single thread dump is conclusive | Multiple snapshots distinguish transient waits from zero progress |
| `try/finally` prevents deadlock | It ensures unlocking on scope exit, not breaking cycles while waiting |
| Raising thread pool size always fixes it | May merely mask starvation while increasing memory/CPU contention |
| Timeouts fix deadlocks automatically | Timeouts require rollback, cleanup, and bounded retries |
| Restart is a root-cause fix | Restart usually provides temporary recovery and destroys evidence |
| No monitor deadlock means no deadlock | Deadlocks across `Future`s, pools, semaphores, or business dependencies escape monitor detection |

## 15. Operational Checklist

- [ ] Recorded start time, affected instances, and impacted requests.
- [ ] Collected thread counts, thread states, executor queues, and connection pool metrics.
- [ ] Captured thread dump via `jcmd` or appropriate runtime tool.
- [ ] Captured follow-up snapshots to check thread and lock progression.
- [ ] Inspected `waiting-to-lock`, `locked monitors`, and `ownable synchronizers`.
- [ ] Built wait-for graph from owners/waiters rather than guessing from method names.
- [ ] Verified cycle and individual resource semantics.
- [ ] Extended graph to `Future`s, executor queues, semaphores, and connection pools.
- [ ] Preserved diagnostic artifacts before restarting when possible.
- [ ] Fixed lock ordering or resource dependencies and added concurrency tests.
- [ ] Re-measured latency, queue depth, pool waits, and deadlock detection post-deploy.

## 16. Practical Principles

- Read thread dumps together with lock owner/waiter states and stack traces.
- Use multiple snapshots to confirm lack of progress.
- Build wait-for graphs covering both locks and other finite resources.
- Look for cycles instead of merely counting `BLOCKED` or `WAITING` threads.
- Distinguish deadlock from starvation, livelock, pool starvation, and slow I/O.
- Maintain consistent lock acquisition ordering across all code paths.
- Never hold locks, connections, or permits while waiting on unrelated work.
- Use `tryLock`/timeouts/interruption where semantics allow, and always roll back/clean up.
- Avoid blocking waits on child tasks inside the same bounded executor.
- Use `ThreadMXBean` and JFR as complementary diagnostics, not replacements for dependency analysis.
- Collect dumps and metrics before restarting if operational conditions permit.
- Test contention, exceptions, cancellation, and shutdown to confirm cycles do not return.

Deadlocks are diagnosed by connecting wait states to actual resources and owners. Thread dumps provide snapshots of stacks, states, and locks; wait-for graphs clarify cycles; metrics and multiple snapshots confirm whether the system is progressing. Once a cycle is identified, fixing acquisition order or dependency design, shortening resource hold times, and re-testing under load addresses the root cause far more durably than adding threads or restarting processes.
