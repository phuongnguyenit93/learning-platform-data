# Busy Waiting, Polling, and Non-Terminating Loops

## 1. Why Can Wait Loops Become a CPU Incident?

Applications frequently need to wait for a condition: data arriving in a queue, a worker finishing, an order status changing, a connection becoming ready, or an external service responding. How an application waits directly affects its CPU cost, latency, scalability, and energy consumption.

A loop that continuously checks a condition without yielding the CPU can consume nearly an entire core while making zero useful progress. If multiple threads do this simultaneously, they can exhaust the container's CPU quota, slow down real requests, and starve tasks that genuinely need CPU time.

Within **RUNTIME_RESOURCE_MANAGEMENT**, computation costs must be managed alongside threads, memory, files, sockets, and pools. This lesson focuses on three common behaviors:

- **Busy waiting:** a thread repeatedly checks a condition in a loop and keeps running while the condition remains false.
- **Polling:** an application checks state periodically, typically pausing between checks.
- **Non-terminating loops:** loops with no reachable exit condition, no response to cancellation, or no ability to exit during system shutdown.

These three concepts can overlap. An unbounded polling loop degrades into busy waiting if there is no pause. An infinite loop can be valid in an event loop or worker service if it has explicit waiting, shutdown, and error-handling mechanisms. What matters is whether the loop makes progress, consumes reasonable CPU, and exits cleanly when required.

## 2. How Does Busy Waiting Work?

Busy waiting waits by repeatedly executing a check:

    while (!condition) {
        // keep checking
    }

While the condition remains false, the thread stays runnable and executing. The CPU continuously reads state, evaluates branches, and jumps back to the top of the loop. If the condition only changes after I/O or an update from another thread, most CPU cycles are wasted on redundant checks.

Example:

    while (!dataReady) {
        // no useful work
    }

If `dataReady` does not change for one second, the loop can execute millions of iterations depending on CPU and JIT behavior. Reading a simple variable is not zero-cost: instructions, cache coherence, branch prediction, and resource contention with other threads all add up.

### 2.1. Impact on CPU and Other Threads

Busy waiting causes several consequences:

1. **CPU consumption:** the waiting thread keeps receiving CPU slices from the scheduler.
2. **Reduced throughput:** threads serving real requests or actual work must compete for CPU.
3. **Increased latency:** critical work must wait for scheduler time allocation.
4. **Higher power and heat:** the CPU stays active continuously without progress.
5. **Increased cache and memory bus contention:** multiple cores reading/writing shared state can bounce cache lines between cores.
6. **Cascading effects:** when CPU is occupied, GC, I/O completion, health checks, and administrative tasks slow down too.

A single busy-waiting thread will not necessarily push host CPU to 100% on a multi-core machine. Still, it consumes a sizable fraction of capacity. Inside a container granted only one or two vCPUs, a single busy-wait loop can consume most of the permitted CPU budget.

### 2.2. Busy Waiting and Zero-Progress Loops

A loop can run extremely fast without advancing system state:

    while (queue.isEmpty()) {
        // takes no work, does not block, does not pause
    }

If the queue stays empty for long periods, the thread burns CPU just re-checking emptiness. This is classic busy waiting.

Another loop might perform a small amount of work without an exit condition:

    while (true) {
        refreshStatus();
    }

If `refreshStatus()` calls an external service continuously, the loop consumes not only CPU but also network capacity and downstream capacity. If the function throws unhandled exceptions, the worker can die or spin through errors at high speed.

A `while (true)` loop is not automatically wrong. Daemon workers, event loops, or message consumers may legitimately run for the service's lifetime. However, such loops must have wait points, shutdown conditions, error bounds, and mechanisms to stop in-flight work.

## 3. Polling: Periodic Checks Have Costs

Polling checks state on a schedule. Instead of keeping the CPU spinning continuously, the application waits for an interval before checking again.

Example:

    while (!isReady()) {
        Thread.sleep(100);
    }

This cuts CPU usage compared to busy waiting, yet still carries costs:

- Every poll invokes the check function, reads state, or sends a request.
- State can change right after a check, forcing the application to wait until the next interval to detect it.
- Short polling intervals increase check frequency and dependency load.
- Long polling intervals increase detection latency.
- Multiple clients polling on synchronized intervals can create load spikes (thundering herd).

### 3.1. Latency vs. Polling Frequency

Suppose a worker checks state every 100 ms. If state changes immediately after a check, the worker may take nearly 100 ms to notice. If it checks once every second, calls drop, but detection latency can approach one second.

When state changes randomly and independently of the polling schedule, average detection delay is roughly half the interval. This is an approximation; system load, scheduler delays, and check execution time can shift actual delays.

| Check Interval | Checks per Second per Worker | Approximate Max Interval Detection Delay |
|---:|---:|---:|
| 1 ms | 1,000 | 1 ms |
| 10 ms | 100 | 10 ms |
| 100 ms | 10 | 100 ms |
| 1 second | 1 | 1 second |
| 5 seconds | 0.2 | 5 seconds |

The table reflects only interval-induced cost and delay. It excludes dependency call time, scheduler jitter, and timeouts.

### 3.2. In-Memory Polling vs. Network Polling

Polling an in-memory variable costs far less than an HTTP request, yet thread count and frequency still matter. Polling over a network additionally burdens sockets, connection pools, servers, and storage layers.

For instance, 2,000 clients polling an endpoint once per second generate about 2,000 requests/second even when no state has changed. If each client polls 10 times per second, traffic jumps to roughly 20,000 requests/second. Small interval tweaks multiply load dramatically.

When monitoring remote state, evaluate webhooks, event streams, message brokers, long polling, or subscriptions if supported. If polling is unavoidable, bound frequency, concurrency, timeouts, and backoff.

### 3.3. Unbounded Polling Can Overload Dependencies

A loop that re-checks immediately after receiving an incomplete result can hammer dependencies nonstop:

    while (!remoteJob.isComplete()) {
        remoteJob.fetchStatus();
    }

Here, each check may open a network request, consume a connection, and read a response. If the job runs for minutes, the client generates vast redundant traffic. With many concurrent jobs, load scales as job count times polling frequency.

Introduce delays or switch to notifications. If state cannot change faster than once per second, polling thousands of times per second adds zero useful information.

## 4. Non-Terminating Loops

A non-terminating loop is one whose exit condition does not exist, cannot be reached, or is not properly observed. Bugs stem from logic errors, shared state, exceptions, or missing shutdown paths.

### 4.1. Exit Conditions That Never Change

Example:

    boolean stopped = false;

    Thread worker = new Thread(() -> {
        while (!stopped) {
            doWork();
        }
    });

If `stopped` never changes, the loop cannot finish. In real code, state lives in shared fields or objects; reading threads must be guaranteed to observe updates made by other threads.

### 4.2. Visibility Bugs Preventing Threads from Seeing Stop Signals

The Java Memory Model permits compilers and CPUs to optimize memory reads and writes. If one thread writes a variable while another reads it without a happens-before relationship, the reading thread is not guaranteed to observe the new value.

Incorrect example:

    class Worker {
        private boolean stopped;

        void stop() {
            stopped = true;
        }

        void run() {
            while (!stopped) {
                doWork();
            }
        }
    }

If `stop()` executes on a different thread, unsynchronized reads of `stopped` constitute a data race. The worker may continue reading a stale value longer than expected; the JIT may also optimize the loop so updates are never observed.

`volatile` can be used for a simple flag:

    class Worker {
        private volatile boolean stopped;

        void stop() {
            stopped = true;
        }

        void run() {
            while (!stopped) {
                doWork();
            }
        }
    }

`volatile` guarantees visibility and memory ordering for the flag variable. It does not make compound operations atomic, does not wake threads blocked on I/O, and does not replace resource cleanup.

For state requiring atomic updates or coordinated transitions, use `AtomicBoolean`, locks, conditions, or appropriate synchronization primitives.

### 4.3. Conditional Loops with No Progress

A loop may have a syntactically valid exit condition yet never update the state driving it:

    int index = 0;

    while (index < items.size()) {
        process(items.get(index));
        // forgot to increment index
    }

This bug often hides when the progression update sits inside a rare or error branch. During code review, identify what moves the loop toward termination and verify no branch can bypass that step.

Another variant is infinite retries on unrecoverable errors:

    while (true) {
        try {
            connect();
            break;
        } catch (IOException error) {
            log(error);
        }
    }

If the target service is down, the loop continuously attempts connections, logs errors, and burns CPU and network capacity. Retries require max attempt caps, deadlines, backoff, and classification of retryable errors.

### 4.4. Long-Running Event Loops Still Need Wait Points

An event loop may run throughout the application's entire lifecycle. Yet when no events exist, it must block or park so CPUs can serve other work. An event loop repeatedly spinning over an empty queue is busy waiting.

Event-loop libraries typically provide selectors, pollers, or native wait mechanisms. When using a framework, follow its event-loop model and avoid adding custom spin loops to wait for results.

## 5. Replacing Busy Waiting with Proper Wait Mechanisms

Choose a waiting mechanism based on signal source, latency needs, load, and cancellation support.

### 5.1. BlockingQueue for Producer-Consumer

When threads wait for work, `BlockingQueue.take()` blocks while empty and wakes when an element arrives or the thread is interrupted.

    void consume(BlockingQueue<Job> queue) {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = queue.take();
                process(job);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

Producers enqueue work:

    queue.put(job);

The queue manages synchronization between producers and consumers. Consumers avoid polling `isEmpty()`. Define a clear shutdown policy: interrupt consumers, send poison pills, or hook into framework lifecycle controls. If using poison pills, account for consumer counts and ensure stop signals are not stuck behind unprocessed backlog.

### 5.2. wait/notify with Guarded Conditions

With intrinsic monitors, waiting threads enter `synchronized` and call `wait()`. `wait()` releases the monitor while waiting and wakes when another thread calls `notify`/`notifyAll` or upon a spurious wakeup.

    synchronized (monitor) {
        while (!ready && !stopped) {
            monitor.wait();
        }

        if (stopped) {
            return;
        }

        consumeReadyData();
    }

The updating thread must use the same monitor:

    synchronized (monitor) {
        ready = true;
        monitor.notifyAll();
    }

Always check the condition inside a `while` loop, never an `if`, because a thread can wake while the condition remains false. Updating the predicate and notifying inside the same synchronized block prevents lost notifications. `notifyAll()` is usually safer when multiple waiters wait for different conditions on the same monitor; upon waking, each checks its own predicate.

### 5.3. Condition with Lock

`Condition` provides waiting and signaling bound to a `Lock`:

    lock.lock();
    try {
        while (!ready && !stopped) {
            condition.await();
        }

        if (stopped) {
            return;
        }

        consumeReadyData();
    } finally {
        lock.unlock();
    }

State-updating thread:

    lock.lock();
    try {
        ready = true;
        condition.signalAll();
    } finally {
        lock.unlock();
    }

`await()` releases the lock while waiting and reacquires it before returning. Use a `while` loop to re-check predicates after spurious wakeups. On shutdown, update `stopped` and signal waiters so they can exit.

### 5.4. Semaphore and CountDownLatch

`Semaphore` fits when waiting for permits or bounding concurrency. `acquire()` blocks when no permits remain; `release()` returns a permit. Ensure permits are released in `finally` if operations fail.

`CountDownLatch` fits when a group of tasks must finish before a thread proceeds. `await()` waits until the counter reaches zero. A latch cannot be reset; for recurring cycles, use `Phaser` or `Condition`.

These primitives move waiting from CPU loops into runtime-managed synchronization.

### 5.5. Selector for Multi-Socket I/O

With NIO, `Selector` allows a single thread to wait for events across many channels. Instead of spinning one thread per socket, an event loop blocks in `select()` until channels are ready or woken up.

When using selectors, handle timeouts, `wakeup()`, channel closure, and event-loop shutdown. Avoid calling `selectNow()` continuously in a loop without delays unless strictly justified by latency requirements; doing so creates busy polling at the I/O layer.

### 5.6. Futures and Callbacks

For asynchronous tasks, register callbacks to receive completion notifications instead of polling future state continuously.

    CompletableFuture<Result> future = startAsyncWork();

    future.whenComplete((result, error) -> {
        if (error != null) {
            handleFailure(error);
        } else {
            handleResult(result);
        }
    });

Callbacks must handle exceptions and resource ownership. Do not hold connections, files, or buffers while awaiting a future unless necessary. If callers have deadlines, enforce timeouts and cancellation; callbacks do not automatically cancel underlying work.

## 6. When Polling Is Reasonable

Polling is not always wrong. It can be appropriate when the data source lacks push notifications, state changes infrequently, each check is cheap, and detection latency can be bounded predictably.

Well-behaved polling should include:

- An interval matched to real state change rates.
- Delays between checks.
- A deadline or maximum attempt count.
- Cancellation and shutdown support.
- Concurrency limits to avoid exceeding dependency capacity.
- Backoff on errors or unchanged state.
- Jitter when multiple clients might synchronize intervals.
- Metrics on check counts, errors, wait duration, and completion times.

### 6.1. Exponential Backoff

When an operation is unready or fails transiently, increase wait intervals exponentially up to a cap:

    delay = min(initialDelay * 2^attempt, maxDelay)

For example, delays can grow from 100 ms to 200 ms, 400 ms, 800 ms, capping at 2 seconds. This reduces attempts when dependencies are slow or unavailable.

Do not let delays grow unbounded or exceed request deadlines. When state can become ready quickly, `maxDelay` must balance load against detection latency.

### 6.2. Jitter to Prevent Synchronized Polling

If thousands of clients start polling simultaneously, identical backoff schedules can keep them hitting the server in synchronized waves. Jitter adds randomness to delays to spread requests over time.

A simple approach picks an actual delay between 50% and 100% of the computed backoff. For retries, full jitter or equal jitter can follow system policy. The goal is flattening synchronized load spikes, not introducing unbounded random delays.

### 6.3. Polling with Deadline and Cancellation

The example below illustrates polling state with a deadline, growing delays, and interruption handling:

    Result waitForCompletion(Deadline deadline)
            throws InterruptedException, TimeoutException {

        long delayNanos = TimeUnit.MILLISECONDS.toNanos(20);
        long maxDelayNanos = TimeUnit.SECONDS.toNanos(1);

        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Polling cancelled");
            }

            Result result = checkStatus();
            if (result.isComplete()) {
                return result;
            }

            long remaining = deadline.remainingNanos();
            if (remaining <= 0) {
                throw new TimeoutException("Deadline exceeded");
            }

            LockSupport.parkNanos(Math.min(delayNanos, remaining));

            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Polling cancelled");
            }

            delayNanos = Math.min(delayNanos * 2, maxDelayNanos);
        }
    }

`Deadline` and `checkStatus()` are illustrative abstractions, not standard Java APIs. In production code, `checkStatus()` also needs a timeout less than or equal to remaining time. `LockSupport.parkNanos()` can return early due to spurious wakeups or interrupts; the loop must therefore re-check the condition, deadline, and cancellation state.

When catching `InterruptedException` in a caller without rethrowing, restore the interrupt flag if the contract expects it. Never swallow it and keep polling as if nothing happened.

## 7. Busy Spin: Specialized Low-Latency Cases

In rare ultra-low-latency scenarios such as trading systems, busy spinning may be intentional when threads expect to wait only tens or hundreds of nanoseconds. This is a specialized optimization requiring benchmarking on target hardware.

A spin loop can use `Thread.onSpinWait()`:

    while (!conditionMet()) {
        Thread.onSpinWait();
    }

`Thread.onSpinWait()` hints to the runtime and CPU that the thread is inside a spin-wait loop. It can help processor architectures optimize spin behavior, but it does not block the thread, yield the CPU, or terminate the loop.

Consider busy spinning only when:

- Expected wait times are extremely short with measured distributions.
- Latency outweighs throughput or CPU consumption.
- Dedicated cores or ample CPU headroom exist.
- Critical threads will not suffer starvation.
- Clear timeouts, cancellation, or exit conditions exist.
- Benchmarks compare it against parking, blocking, or event-driven alternatives.

Never use busy spinning for network operations, database queries, file waits, user input, or tasks with indeterminate completion times. `Thread.yield()` is likewise not a reliable waiting mechanism: the scheduler may ignore the hint and keep running the thread.

## 8. Retry Loops and Error Recovery Loops

Retries are loops intended to reattempt failed operations. If unbounded, retry loops become overload amplifiers when dependencies degrade.

### 8.1. Classify Errors Before Retrying

Not all errors are recoverable via retries. For example:

- Transient errors such as connection resets or service-unavailable responses may be retried per policy.
- Authentication or authorization failures typically do not resolve on retry.
- Invalid input errors require fixing the input rather than retrying as-is.
- Ambiguous timeouts can cause duplicate operations if the server already processed the prior request.

Classify errors, cap retry counts, and use idempotency keys when operations cause side effects. Without knowing whether the prior attempt completed, retries risk duplicate transactions.

### 8.2. Combine Backoff, Jitter, and Deadlines

A retry policy should specify:

- Maximum attempt count.
- Progressive backoff.
- Jitter to avoid synchronization.
- Overall deadline.
- Allowlist of retryable errors.
- Concurrency caps or retry budgets.
- Metrics on retry rate and final outcomes.

Do not let every layer retry independently multiple times. For instance, an API gateway retrying 3 times, a service retrying 3 times, and a database client retrying 3 times can multiply attempts to 27 for one initial action. Place retries at the right layer and account for total attempts end to end.

### 8.3. Circuit Breakers and Backpressure

When a dependency fails continuously, a circuit breaker pauses outbound calls to avoid piling on load. After a cooldown period, limited probe requests test whether the dependency has recovered.

Backpressure throttles producer submission rates or queued work so load stays within capacity. This protects systems far better than letting countless retry loops contend for CPU and connections.

## 9. Measuring CPU Cost and Detecting Busy Waiting

High CPU alone does not prove busy waiting. High CPU can come from valid workloads, expensive algorithms, GC, serialization, or retries. Combine metrics with profiling.

### 9.1. Process and Container CPU

Monitor:

- JVM process CPU usage.
- Container CPU usage and quota.
- CPU throttling time or throttled period counts if provided by the platform.
- Available vCPUs for the container.
- Request rate, throughput, latency, and error rate.
- Thread count and thread states.

If container CPU stays pinned near quota without rising throughput, look for threads burning CPU without producing useful work. If the container is throttled, latency can degrade even without extra incoming requests.

### 9.2. Per-Thread CPU Time

Java `ThreadMXBean` reports per-thread CPU time when supported and enabled by the JVM and platform. Comparing thread CPU time deltas against wall-clock time deltas spots threads burning CPU continuously.

Example:

    ThreadMXBean bean = ManagementFactory.getThreadMXBean();

    if (bean.isThreadCpuTimeSupported()) {
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long cpuNanos = bean.getThreadCpuTime(threadId);
    }

This reads cumulative CPU time at a single instant; computing utilization requires taking two samples separated by an interval and dividing CPU time delta by wall-clock time delta. API support and permissions can vary by JVM.

### 9.3. Thread Dumps and Profilers

Thread dumps reveal whether threads are `RUNNABLE`, `WAITING`, `TIMED_WAITING`, or `BLOCKED`. However, `RUNNABLE` alone does not prove continuous CPU usage; correlate with CPU time or profiling.

Profilers or Java Flight Recorder (JFR) reveal which methods burn CPU and hot-thread stack traces. Busy waiting typically shows a repeated stack trace inside the same condition check or retry loop. Capture profiles during actual incidents and compare against normal baselines.

### 9.4. Distinguishing Bottleneck Patterns

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| High CPU, many RUNNABLE threads | Busy loop, heavy computation, or retries | CPU profile and per-thread CPU time |
| Low CPU, high latency | Blocked threads, I/O waits, or pool exhaustion | Thread dumps, pool metrics, and I/O metrics |
| High CPU but low throughput | Spin loops, contention, retry storms, or GC | JFR, lock profile, retry rate, and GC logs |
| Container CPU throttled | Exhausting CPU quota | Container CPU throttling metrics |
| One core maxed, others idle | Single hot thread or event loop | Per-thread CPU time and profiler |
| Requests slow as polling increases | Polling frequency overloading dependency | Request rate, polling interval, and server latency |

## 10. Troubleshooting Workflow for CPU-Consuming Loops

When high CPU or non-terminating workers appear, proceed systematically:

1. Identify which process/container consumes CPU and compare against quota.
2. Capture thread dumps and identify likely hot `RUNNABLE` threads.
3. Use a CPU profiler or `ThreadMXBean` to confirm which threads actually consume CPU.
4. Read stack traces to locate loops, polling, retries, or repeated checks.
5. Determine whether the wait condition can be replaced by `BlockingQueue`, `Condition`, `Selector`, callbacks, or events.
6. If polling is mandatory, enforce intervals, backoff, jitter, deadlines, and cancellation.
7. Check stop-flag visibility and shutdown paths.
8. Verify tasks actually terminate and release resources.
9. Compare CPU, throughput, latency, and dependency load before and after the fix.

Never just drop `sleep()` into a loop and consider the issue resolved. Understand why the thread waits, where state signals originate, and what mechanism wakes the thread when work arrives.

## 11. Loop and Wait-Mechanism Review Checklist

When reviewing a worker, retry loop, or polling task, ask:

- What condition keeps the loop running, and what terminates it?
- Does each iteration make progress or await a fresh signal?
- When idle, does the thread block/park or keep burning CPU?
- Are any network, file, or database operations invoked continuously?
- Does the polling interval fit realistic state-change frequency and SLAs?
- Are deadlines, max attempts, or total time limits enforced?
- Do retries include error classification, backoff, jitter, and idempotency?
- Do stop flags have proper visibility via `volatile`, atomics, or locks?
- Are blocked threads woken up on shutdown or cancellation?
- Is `InterruptedException` handled properly without being swallowed?
- Could multiple clients poll in lockstep and cause a thundering herd?
- Are metrics or profiles in place to catch CPU time producing zero throughput?
- Are slow dependencies, disconnects, empty queues, and shutdown tested?

## 12. Operational Conclusion

Busy waiting has niche value in ultra-short, measured spin loops, but is an expensive mistake for general waiting. Polling may be necessary when systems lack event notifications, yet requires sensible intervals, deadlines, backoff, and load limits. Service-lifetime loops must have explicit wait points and shutdown mechanisms.

When CPU spikes, check whether threads are doing real work or merely re-checking conditions. When polling, calculate total request volume across all clients. When loops appear infinite, verify exit conditions, memory visibility, and cancellation paths. These checks keep compute costs controlled and preserve CPU for value-generating work.
