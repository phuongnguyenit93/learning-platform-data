# Livelock, Starvation, and Fairness Policies

## 1. Task Progress Is Not Just Avoiding Deadlock

A concurrent system can avoid deadlock and still fail to complete work on time. Some threads continuously run, release locks, retry, or yield, yet business state makes no progress. Other threads wait far too long because newer tasks keep overtaking them or because resources are allocated unfairly.

Three phenomena must be distinguished:

- **Deadlock:** a group of threads wait for each other in a dependency cycle; no thread in the group can continue without external intervention.
- **Livelock:** threads remain active and react to one another, but repeated actions prevent useful work from completing.
- **Starvation:** a thread or group of tasks repeatedly fails to receive the CPU, lock, connection, permit, or execution opportunity it needs, while other tasks continue making progress.

**Fairness** is a policy aimed at distributing resource access opportunities or service order among competing parties. Fairness can reduce starvation, though it often trades off throughput, average latency, or flexibility. No single fairness policy suits every resource.

In **RUNTIME_RESOURCE_MANAGEMENT**, both wait times and actual progress must be observed. A pool with high active thread count, CPU usage, or lock activity is not necessarily completing useful work.

## 2. How Do Deadlock, Livelock, and Starvation Differ?

| Phenomenon | Are threads active? | Does useful work progress? | Common symptoms |
|---|---|---|---|
| Deadlock | Involved threads are usually blocked/waiting | No | Wait cycle on locks/resources |
| Livelock | Yes; threads keep running, retrying, releasing, or yielding | None or very little | CPU activity present, but same operations repeat |
| Starvation | Some threads keep running; starved threads may wait continuously | System progresses for other groups | Wait times for certain tasks are very long |
| Slow progress | Yes | Yes, but slowly | Queues, dependencies, or CPU near saturation |

These phenomena can occur together. For example, a continuous retry livelock can consume CPU and starve other requests. A deadlock in one pool can cause queues to grow and starve waiting tasks.

### 2.1. Deadlock: circular waiting

Suppose thread A holds lock X and waits for lock Y, while thread B holds Y and waits for X. Neither can proceed.

~~~mermaid
flowchart TD
    A[Thread A holds Lock X] --> B[Waits for Lock Y]
    C[Thread B holds Lock Y] --> D[Waits for Lock X]
    B --> C
    D --> A
~~~

Deadlocks are typically diagnosed via thread dumps, monitor/lock ownership, and wait cycles. Livelock, by contrast, may show no blocking cycle because threads repeatedly release locks and try again.

### 2.2. Livelock: active without completing

Example of two workers trying to yield to each other:

1. Worker A holds resource X, needs Y.
2. Worker B holds Y, needs X.
3. Seeing the other waiting, both release the resource they hold to avoid deadlock.
4. Both retry nearly simultaneously and reacquire their old resources.
5. The yielding cycle repeats.

Threads remain running, yet neither completes the operation. CPU usage may climb, retry logs may flood, and completed task counts fail to rise accordingly.

### 2.3. Starvation: one party never gets a turn

A non-fair lock can allow newly arriving threads to acquire the lock ahead of a thread that has waited for a long time. If a continuous stream of new requests arrives, the older thread can be delayed practically indefinitely.

Starvation can also happen outside locks:

- A low-priority task is repeatedly preempted for workers by high-priority tasks.
- A large tenant continuously consumes connections or permits.
- A non-fair queue serves fast producers and leaves another group of producers waiting.
- A thread needs CPU but is starved by the scheduler or other workloads.
- Parent tasks hold workers while waiting on child tasks in the same bounded pool.

## 3. Where Does Livelock Typically Arise?

Livelock commonly appears when parties share identical reactive policies and stay synchronized with each other.

### 3.1. Concurrent retries on the same schedule

Two or more clients encounter transient errors and retry after a fixed interval. As soon as the server recovers, all retries hit at once and overload the server again. The server rejects requests, and clients keep retrying in lockstep.

This is a form of retry storm. All clients stay active, yet the system makes no progress because retry load continuously consumes processing capacity.

### 3.2. Acquire/release locks with yielding strategies

A thread acquires the first lock, fails to acquire the second lock, and releases the first lock to avoid deadlock. If multiple threads execute the same strategy and retry immediately, they can collide repeatedly.

### 3.3. Synchronized state updates

Multiple workers read the same version, compute a result, and update via compare-and-set. If all fail and immediately rerun against the same state, they can generate high retry volume while successful transactions barely increase.

### 3.4. Cadence synchronization

Multiple workers use the same polling interval, timeout, or refresh schedule. They repeatedly wake up, check an unready resource, and go back to sleep together. Without jitter or turn distribution, wakeup waves can create recurring contention.

## 4. Livelock Example with Two Locks

The following conceptual snippet illustrates releasing the first lock when failing to acquire the second:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

final class TwoResourceWorker {
    private final Lock left = new ReentrantLock();
    private final Lock right = new ReentrantLock();

    boolean attemptLeftFirst() {
        return attempt(left, right);
    }

    boolean attemptRightFirst() {
        return attempt(right, left);
    }

    private boolean attempt(Lock first, Lock second) {
        if (!first.tryLock()) {
            return false;
        }

        try {
            if (!second.tryLock()) {
                return false;
            }
            try {
                performWork();
                return true;
            } finally {
                second.unlock();
            }
        } finally {
            first.unlock();
        }
    }

    private void performWork() {
        // Update business state once both locks are held.
    }
}
~~~

Suppose two workers share these two locks but call **attempt(left, right)** and **attempt(right, left)** in opposite orders. If both acquire their first lock simultaneously, each can fail to acquire the second, release its held lock, and retry. When retries stay synchronized, they can collide repeatedly. The code does not deadlock because it does not wait for the second lock while holding the first, yet it can still livelock.

The snippet also shows why **tryLock()** is not a complete solution. It avoids indefinite blocking in some designs, but retrying without backoff, deadlines, or an arbitration policy can still cause futile loops.

## 5. Ways to Reduce Livelock

### 5.1. Use global lock ordering

A simple way to prevent multi-lock deadlocks is applying a consistent lock acquisition order. For instance, every thread always acquires the resource with the smaller ID before acquiring the resource with the larger ID.

~~~java
void transfer(Account source, Account target, long amount) {
    Account first = source.id() < target.id() ? source : target;
    Account second = source.id() < target.id() ? target : source;

    synchronized (first) {
        synchronized (second) {
            source.debit(amount);
            target.credit(amount);
        }
    }
}
~~~

Consistent ordering eliminates wait cycles caused by two threads acquiring the same lock pair in reverse order. Ensure IDs used for sorting are unique and stable. For multiple resource types, define a general ordering and apply it across all call paths.

Do not change lock order arbitrarily across methods. One method acquiring A then B while another acquires B then A can create a deadlock even if each method looks sensible on its own.

### 5.2. Use backoff

When retries are unavoidable, add a wait period before the next attempt. Backoff lowers the retry rate and reduces the probability of threads repeatedly colliding.

Several strategies:

- **Fixed backoff:** wait a fixed interval.
- **Exponential backoff:** increase wait time based on failure count.
- **Exponential backoff with jitter:** add randomness to the wait time so threads/clients do not retry in lockstep.
- **Bounded backoff:** cap the maximum wait time so retries do not stretch indefinitely.

Example of exponential backoff with jitter:

~~~java
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

void retryWithBackoff(int attempt) throws InterruptedException {
    long baseMillis = 10;
    long maxMillis = 1_000;

    int exponent = Math.max(0, Math.min(attempt, 10));
    long cap = Math.min(maxMillis, baseMillis << exponent);
    long delay = ThreadLocalRandom.current().nextLong(cap + 1);

    TimeUnit.MILLISECONDS.sleep(delay);
}
~~~

This is a simple example for a random delay from 0 to cap. In production code, check for overflow, bound retry counts, enforce total deadlines, and handle cancellation. Never retry permanent failures such as validation errors or access denied.

Backoff reduces collisions but does not guarantee fairness or success. If one thread is persistently disadvantaged, add ordering, queueing, or admission control.

### 5.3. Add jitter to polling and retry schedules

If many workers poll the same service every 5 seconds, spread poll times using jitter. This reduces synchronized load spikes. Jitter should stay within business latency and deadline bounds.

For scheduled tasks, avoid having all instances run refresh, cleanup, or retries at the exact same moment after deployment. Add a randomized initial delay or distribute schedules by instance/partition.

### 5.4. Bound retries and transition to explicit states

Unbounded retries cause tasks to retain threads, contexts, buffers, and other references. Establish:

- Maximum retry attempts or a total deadline.
- Classification of retryable vs. non-retryable errors.
- Circuit breakers or load shedding when dependencies are unhealthy.
- Terminal states such as failed, expired, or sent-to-dead-letter.
- Metrics for retry count, retry delay, and task age.

When limits are reached, the system must produce an observable outcome instead of continuing an endless loop.

## 6. Lock Starvation and Fairness Policies

A lock with a fairness policy tries to serve waiting threads in an appropriate order, typically favoring threads that have waited longer. The goal is reducing the chance of newly arriving threads continually overtaking older ones.

However, fairness has a cost. A fair lock can reduce throughput by limiting barging and reducing the ability to leverage recently woken threads or warm CPU caches. It also does not guarantee an absolute maximum wait time because the scheduler, GC pauses, I/O, and other resources can still delay threads.

### 6.1. Non-fair and fair ReentrantLock

**ReentrantLock** is non-fair by default. Fair mode can be requested via its constructor:

~~~java
import java.util.concurrent.locks.ReentrantLock;

ReentrantLock nonFairLock = new ReentrantLock();
ReentrantLock fairLock = new ReentrantLock(true);
~~~

With a fair lock, under contention, the lock tends to grant ownership to the longest-waiting thread. This reduces the chance of new threads continuously jumping ahead of the wait queue.

Notes to keep in mind:

- Fairness is a lock-granting policy under contention, not a guarantee that the OS scheduler will run the granted thread immediately.
- Fair locks typically have lower throughput than non-fair locks in some workloads.
- Under zero contention, the difference may be negligible.
- Zero-argument **tryLock()** can acquire the lock even when configured as fair if the lock is free; it bypasses the fairness queue.
- **tryLock(timeout, unit)** honors the lock's fairness policy while waiting.

Do not turn on fair locks everywhere by default. Use them when there is evidence of starvation or a clear fairness requirement, then benchmark throughput and latency.

### 6.2. Fair lock with timeout example

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class Inventory {
    private final ReentrantLock lock = new ReentrantLock(true);

    boolean reserve() throws InterruptedException {
        if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
            return false;
        }

        try {
            return reserveItem();
        } finally {
            lock.unlock();
        }
    }

    private boolean reserveItem() {
        // Update inventory inside a short critical section.
        return true;
    }
}
~~~

Timeout prevents the caller from waiting forever when the lock is held too long. Fair locks reduce queue barging; timeouts protect the caller's deadline. The two mechanisms solve different problems.

### 6.3. Fairness in `synchronized`

Java's intrinsic monitors used by **synchronized** offer no parameter to select fair or non-fair behavior. The JVM makes no FIFO ordering commitment for threads waiting on a monitor.

If an application needs a configurable fairness policy, consider **ReentrantLock** or an appropriate primitive. Do not mechanically convert every `synchronized` block to a fair lock; doing so can complicate code and lower throughput without fixing the real bottleneck.

## 7. Fairness in Semaphores and Queues

### 7.1. Semaphore

**Semaphore** has a constructor accepting a fairness flag:

~~~java
import java.util.concurrent.Semaphore;

Semaphore nonFair = new Semaphore(10);
Semaphore fair = new Semaphore(10, true);
~~~

A fair semaphore enforces service ordering for waiting threads at the semaphore's internal arbitration point. This is useful when multiple groups of requests compete for a limited number of permits.

However, fairness does not replace timeouts, admission control, or total load limits. If all callers are queued without bound, the system can still accumulate tasks and grow heap usage.

An API note: zero-argument **tryAcquire()** can take a permit even if the semaphore is configured as fair when a permit is available. If waiting must follow the fairness policy, use a timed overload or an appropriate `acquire` method.

### 7.2. ArrayBlockingQueue

**ArrayBlockingQueue** has a constructor allowing fairness to be enabled:

~~~java
import java.util.concurrent.ArrayBlockingQueue;

ArrayBlockingQueue<Runnable> fairQueue =
    new ArrayBlockingQueue<>(256, true);
~~~

A fair queue distributes access among waiting producers/consumers in internal FIFO order. The cost can be lower throughput in some workloads.

Queue fairness does not guarantee business fairness between tenants or users if one producer generates many more tasks than another. For tenant isolation, separate queues, quotas, weighted scheduling, or per-tenant admission control may be required.

### 7.3. Executors are not automatically fair at every layer

An executor with a FIFO queue does not mean all requests are served fairly:

- Long-running tasks can occupy workers for a long time.
- One tenant can submit many tasks and fill most of the queue.
- Retried tasks can re-enter the queue multiple times.
- High-priority tasks can continually overtake low-priority tasks.
- Downstream dependencies may allocate connections under a different policy.

Determine at which layer fairness is needed: admission, queueing, worker assignment, permit acquisition, connection acquisition, or CPU execution.

## 8. Starvation Caused by Thread Pools

A common form of starvation happens when tasks hold pool workers while waiting on child tasks submitted to the same pool.

For example, a fixed thread pool has two workers. Two parent tasks occupy both workers, and each submits a child task and calls **Future.get()**. The child tasks sit in the queue, but no worker is free to run them. The parent tasks do not release workers because they are waiting on the child tasks.

~~~mermaid
flowchart TD
    A[Pool with 2 workers] --> B[Parent task A occupies worker 1]
    A --> C[Parent task B occupies worker 2]
    B --> D[Submit child A and wait on Future]
    C --> E[Submit child B and wait on Future]
    D --> F[Child A sits in queue]
    E --> G[Child B sits in queue]
    F --> H[No free workers left]
    G --> H
    H --> I[Thread starvation in executor]
~~~

This can be a thread-starvation deadlock: there is no lock cycle, yet pool workers are exhausted by tasks waiting on other tasks that need the exact same pool.

How to avoid it:

- Do not block workers waiting for child tasks on the same bounded pool unless there is a mechanism guaranteeing worker progress.
- Use separate executors for workloads with different dependencies.
- Use asynchronous composition such as **CompletableFuture** when suitable.
- Limit fan-out and avoid unbounded task trees.
- Monitor queue depth, active workers, task age, and queue wait.
- Set deadlines so parent tasks do not wait indefinitely.

Increasing pool size may mask the symptom in some cases, but does not fix the dependency structure if parent tasks continue to grow.

## 9. Starvation Due to Priorities and Downstream Resources

### 9.1. Priority scheduling

If a system always prefers high-priority tasks, low-priority tasks may never be selected when high-priority workload arrives continuously. This is starvation even though the scheduler is strictly following its configured policy.

Ways to mitigate starvation:

- Use weighted fair scheduling so each group receives a share of capacity.
- Aging: gradually increase the effective priority of long-waiting tasks.
- Assign separate quotas or concurrency budgets per group.
- Reserve a fraction of workers/permits for important background work.
- Enforce deadlines and drop tasks that have lost value.

Java thread priorities are only hints to the underlying scheduler; never use them to guarantee business fairness. When fair distribution across tenants or task classes is needed, implement it at the executor/queue/application layer.

### 9.2. Connection pools and semaphores

One tenant or request class can hold connections longer, forcing other requests to wait. Fair semaphores or queues can distribute permits in wait order, but they do not solve a task holding a permit too long.

Combine:

- Acquisition wait timeouts.
- Query/network timeouts.
- Overall request deadlines.
- Limits on connection hold time.
- Pool metrics: active, idle, pending, acquire wait.
- Quotas or bulkheads per tenant/operation when isolation is required.

Do not hold locks or semaphore permits while performing unnecessary I/O. If critical sections include network/database calls, other tasks can be blocked for the entire dependency wait duration.

## 10. Priority Inversion

Priority inversion happens when a high-priority thread needs a resource held by a low-priority thread. If the low-priority thread is repeatedly preempted for CPU by a medium-priority thread, the high-priority thread may have to wait a very long time.

Example:

1. Low-priority thread acquires a lock.
2. High-priority thread needs the lock and blocks.
3. Medium-priority thread runs continuously, starving the low-priority thread of CPU to release the lock.
4. High-priority thread is indirectly delayed by the medium-priority thread.

Some operating systems support priority inheritance or priority ceiling in certain primitives, but portable Java APIs provide no general guarantee that every monitor/lock applies priority inheritance. Thread priority is also not a reliable cross-platform deadline control mechanism.

Ways to reduce risk:

- Keep critical sections short.
- Avoid I/O, sleep, or long callbacks while holding locks.
- Do not rely on thread priorities in place of resource ownership design.
- Reduce contention via sharding or appropriate data structures.
- If strict deadlines are required, choose a runtime/OS and scheduling mechanism with verified guarantees.

## 11. Fairness and Throughput: Making Deliberate Trade-offs

Fairness can improve worst-case waits or reduce starvation, yet lower throughput in certain workloads. Non-fair policies allow a currently running thread to keep acquiring a freed lock, leveraging warm caches and reducing context switches.

| Goal | Potentially suitable policy | Trade-off |
|---|---|---|
| High throughput, acceptable wait distribution | Default non-fair locks/queues | Some waiters may wait longer |
| Reduce risk of threads being overtaken repeatedly | Fair locks/semaphores | Throughput may be lower |
| Tenant isolation | Separate queues/quotas/workers or weighted scheduling | More configuration and possible idle capacity |
| Deadline protection | Timed acquisition, deadlines, and rejection | Some tasks rejected even if resources free up later |
| Reduce retry storms/livelock | Exponential backoff with jitter and retry budgets | Longer completion times for some tasks |
| Prevent old tasks from starving | Aging or overtaking limits | New tasks may wait longer |

There is no absolute fairness from a single lock alone. End-to-end fairness requires looking at admission, queues, workers, resource permits, and dependencies.

## 12. Measuring Starvation and Task Progress

A thread dump is a snapshot of state at a single point in time. To identify starvation, track time trends and wait distributions.

Recommended metrics:

| Metric | Meaning | Notable signal |
|---|---|---|
| `lock_wait_duration` | Time waiting for a lock | Rising p95/p99 or one thread group waiting very long |
| `lock_hold_duration` | Time holding a lock | One owner holding the lock unusually long |
| `permit_wait_duration` | Time waiting for a semaphore | Some callers repeatedly timing out |
| `queue_wait_duration` | Time a task sits in a queue | Task age rising even while queue keeps processing |
| `task_age` | Time since task was accepted until now | Old tasks not completing |
| `task_completed_total` | Completed task count | Flat despite high thread activity |
| `retry_total` | Retry count | Retries growing faster than successes |
| `retry_attempts` | Attempts per task | Some tasks looping near retry limit |
| `rejected_total` | Rejected task count | Admission is protecting capacity |
| `per_tenant_wait` | Wait per bounded tenant group | One tenant starving or consuming excessive capacity |

Do not use unbounded task IDs, user IDs, or thread IDs as metric labels. Use bounded labels such as component, operation, tenant tier, or priority class; use sampled traces/logs to investigate individual tasks.

### 12.1. Useful progress matters more than CPU activity

A thread can burn CPU continuously inside a retry loop without completing any transactions. Therefore, combine:

- CPU usage and runnable thread count.
- Tasks started, completed, failed, and cancelled.
- Retry/success ratio.
- Queue depth and oldest task age.
- Lock/permit acquire wait and hold times.
- Active connections and hold durations.
- Deadline misses, timeouts, and rejections.

If CPU rises while the completed task rate stays flat, look for retry/livelock, spin loops, contention, or work producing no business progress.

### 12.2. Heartbeats and progress markers

For long-running tasks, a heartbeat shows the worker is alive, but a heartbeat alone does not prove the task is progressing. Also record progress markers such as processed record count, current phase, committed offset, or timestamp of the last completed business step.

Distinguish:

- **Liveness:** thread/process exists and can respond.
- **Progress:** work state is actually advancing toward completion.
- **Completion:** task has reached a terminal success/failure/cancelled state.

A task with steady heartbeats that keeps repeating the same retry step may be livelocked. Detect progress using meaningful counters or checkpoints.

## 13. Designing Timeouts, Deadlines, and Cancellation

Fairness does not eliminate indefinite waiting. A task can be ordered properly and still wait too long because an owner fails to release a resource or a dependency stops responding.

Layers of bounds:

- **Acquire timeout:** maximum wait time for a lock/permit/connection.
- **Operation timeout:** maximum time for a single I/O call or processing step.
- **Request deadline:** total time budget for the entire request.
- **Retry budget:** allowed retry count or total retry duration.
- **Queue expiry:** point at which a task is no longer valuable to start.

On timeout, clearly decide whether the task is cancelled, rejected, or transitioned to another state. Do not automatically retry every timeout, as retries can worsen system overload.

### 13.1. Using `tryLock` with timeout

~~~java
if (lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    recordLockTimeout();
    // Return error or handle according to caller policy.
}
~~~

Timed `tryLock` bounds wait duration. If the thread is interrupted while waiting, the method can throw `InterruptedException`. Callers should propagate interruption or handle cancellation according to contract; never swallow interrupts and retry indefinitely.

### 13.2. Propagate deadlines across steps

Do not grant a fresh full timeout to every step when a request has an overall deadline. For instance, if a request has 500 ms and acquiring a lock uses 500 ms, then the database uses 500 ms, and the HTTP client adds 500 ms, total duration can far exceed the deadline.

Compute remaining time from the shared deadline and pass it to each step. When the deadline expires, stop starting new work, cancel running operations if APIs support it, and release resources in `finally`/`try-with-resources`.

## 14. Verifying Fairness Policies

Before enabling fair locks or changing queue policies, generate a contended workload and measure both throughput and tail wait times.

A procedure:

1. Identify the contended resource and caller groups.
2. Measure baseline under the current policy.
3. Build a workload with representative arrival rate, concurrency, and resource hold times.
4. Record throughput, p50/p95/p99 wait, max wait, task completions, and rejections.
5. Test the fair policy or backoff as an isolated change.
6. Repeat multiple times in the same environment.
7. Test bursts, soak runs, and load recovery behavior.
8. Accept the change when starvation drops and overall SLOs are still met.

Illustrative comparison table:

| Metric | Non-fair | Fair |
|---|---:|---:|
| Throughput | 18,000 ops/s | 16,900 ops/s |
| Median wait | 0.4 ms | 0.8 ms |
| p99 wait | 85 ms | 24 ms |
| Max wait in test | 1.8 s | 190 ms |
| Task timeouts | 35 | 4 |

These illustrative figures show that a fair policy reduces tail wait and timeouts while lowering throughput. That can be a sensible trade-off if service requirements prioritize bounding wait times. Do not treat this example table as a universal expectation; actual results depend on lock hold times, schedulers, CPU, contention, and workload.

## 15. Investigation Example: High CPU with Flat Completed Transactions

A service has 32 workers updating a set of records concurrently. Dashboards show high CPU and rapidly climbing retry counts, while committed transactions stay nearly flat.

Procedure:

1. Identify tasks sharing the same keys or lock sets.
2. Use JFR or a profiler to inspect CPU samples and retry call paths.
3. Capture multiple thread dumps spaced apart to see if workers repeat the same states.
4. Correlate lock wait/hold times, retry counts, and transaction successes.
5. Check whether threads release and acquire locks in synchronized waves.
6. Apply lock ordering, backoff with jitter, or key-based partitioning.
7. Enforce retry budgets/deadlines and monitor success rates after the change.

If threads keep running and retrying without committing, suspect livelock. If only one key/tenant group shows very high wait times while others complete normally, suspect starvation or unfair resource distribution.

## 16. Common Mistakes

- **Equating livelock with deadlock:** livelock involves active execution without useful progress.
- **Assuming fast retries recover faster:** synchronized retries can cause livelock or retry storms.
- **Adding only a fixed sleep:** multiple workers can wake simultaneously and collide again.
- **Enabling fair locks everywhere:** throughput can drop without actual starvation present.
- **Assuming fair locks guarantee deadlines:** schedulers, GC, I/O, and owners can still delay threads.
- **Using untimed `tryLock` in tight retry loops:** avoids blocking, yet can spin/livelock.
- **Omitting retry limits:** tasks can retain contexts and resources indefinitely.
- **Looking only at CPU:** CPU activity does not prove task progress.
- **Inspecting only a single thread dump:** multiple snapshots and time-series metrics are needed to separate long waits from repetition.
- **Letting parent tasks wait on child tasks in the same bounded pool:** can cause thread-starvation deadlock.
- **Using Thread priorities as a fairness policy:** priorities do not guarantee portable service ordering.
- **Holding locks during I/O:** increases hold times and starves waiters.
- **Not measuring per-tenant/operation:** one group can monopolize capacity while others starve.

## 17. Livelock, Starvation, and Fairness Design Checklist

- [ ] Distinguish deadlock, livelock, and starvation using multiple snapshots and progress metrics.
- [ ] Identify the contended resource: lock, permit, worker, queue, CPU, or connection.
- [ ] Apply consistent lock ordering when an operation needs multiple locks.
- [ ] Use backoff with jitter and retry limits for concurrent retry scenarios.
- [ ] Set deadlines and timeouts on acquires/waits.
- [ ] Enable fair locks/semaphores/queues only when requirements and measurements prove benefit.
- [ ] Evaluate throughput alongside p95/p99/max wait and timeouts.
- [ ] Avoid blocking parent tasks waiting for child tasks in the same bounded pool.
- [ ] Bound hold times for locks, permits, and connections.
- [ ] Monitor queue depth, task age, retry/success ratio, and completion rate.
- [ ] Use meaningful progress markers, not heartbeats alone.
- [ ] Test bursts, soak runs, and load recovery after policy changes.
- [ ] Define rejection, cancellation, and recovery handling on deadline expiration.

## 18. Operating Principles

- Deadlock is circular waiting; livelock is repeated activity without progress; starvation is one party lacking resource access opportunities.
- Fairness is a trade-off that must be chosen at the right resource layer.
- Lock ordering eliminates certain wait cycles; backoff/jitter reduces retry collisions.
- Fair **ReentrantLock**, **Semaphore**, or **ArrayBlockingQueue** can reduce overtaking but do not guarantee absolute wait times.
- **synchronized** offers no FIFO fairness option.
- Thread priority is not a reliable business fairness mechanism.
- Timeouts, deadlines, retry budgets, and cancellation prevent tasks from waiting or retrying forever.
- Observe task completions/progress, queue age, wait times, and retry ratios alongside CPU/thread dumps.
- Protect dependencies via admission control and resource hold-time limits.
- Validate fairness under representative workloads and measure both tail latency and throughput.

A healthy concurrent system does more than avoid deadlocks; it ensures tasks have the opportunity to progress and complete within acceptable bounds. Identifying livelock and starvation and applying fairness at the right layer keeps lock contention, retries, queues, and shared resources under control without unintentionally sacrificing throughput.
