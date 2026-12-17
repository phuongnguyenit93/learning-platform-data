# Identifying Lock Contention, Spin, and Retry Loops

An application can burn very high CPU while completing far fewer requests than expected. A common cause is multiple threads fighting for access to the same resource, continuously polling a condition, or retrying failed operations. In those situations, CPU time goes into lock waiting, spinning, or retrying instead of making useful forward progress.

These three phenomena are related yet distinct. **Lock contention** happens when multiple threads need the same lock and must wait on one another. **Spin** is a waiting strategy that repeatedly polls a condition instead of sleeping or parking, typically burning CPU while waiting. A **retry loop** re-attempts a failed operation due to internal contention or transient downstream errors; without limits and backoff, retries amplify load and turn into a hot loop.

Effective runtime resource management requires diagnosing the exact cause before choosing a remedy. Adding threads or CPU cores will not fix an oversized critical section, an unbounded spin loop, or an unrestricted retry policy. This lesson covers symptoms, measurement, diagnostic tools, and mitigation techniques.

## Learning Objectives

After this lesson, learners will be able to:

- Explain lock contention, critical sections, spin/busy-wait loops, and retry loops.
- Distinguish threads waiting on locks from threads spinning and burning CPU.
- Interpret Java thread states and recognize the limits of inferring behavior from Thread.State alone.
- Use thread dumps, Java Flight Recorder (JFR), profilers, and OS metrics to locate contention points.
- Measure lock wait time, lock hold time, retry counts, and their impact on throughput and latency.
- Reduce contention by shrinking critical sections, reducing sharing, partitioning data, and choosing appropriate concurrency primitives.
- Design bounded retries with backoff, jitter, deadlines, and idempotency guarantees.

## 1. What Is Lock Contention?

A lock is a synchronization mechanism protecting shared data or state. When a thread acquires the lock, it enters the protected code region (the critical section). Other threads needing that same lock must wait until it is released.

Lock contention occurs when multiple threads simultaneously request the same lock and wait times become significant. A lock can be completely correct for thread safety yet act as a severe performance bottleneck when too much work funnels through it.

Example:

~~~java
public final class Account {
    private long balance;

    public synchronized void deposit(long amount) {
        balance += amount;
    }

    public synchronized long balance() {
        return balance;
    }
}
~~~

Here, deposit and balance on the same instance share the same intrinsic monitor. When many threads rapidly invoke both methods, they must serialize through that monitor. For tiny operations, overhead may remain small; as thread count rises or critical sections lengthen, waiting time can grow dramatically.

Distinguish two metrics:

- **Lock wait time:** how long a thread waits to acquire the lock.
- **Lock hold time:** how long a thread retains the lock after acquiring it.

Long hold times force other threads to wait longer. Even with brief hold times, high acquisition/release frequency across many threads introduces heavy synchronization overhead.

Heavily contended locks typically manifest as high waiter counts, rising wait durations, higher CPU or latency, and flat throughput.

## 2. Why Does Lock Contention Happen?

Common root causes include:

**Oversized critical sections.** Code holds a lock while performing work that needs no protection—such as calling APIs, querying databases, reading files, or running heavy computations.

**Coarse-grained locking over unrelated data.** Independent operations on distinct keys or accounts are forced behind a single global lock.

**High update frequency.** Many threads concurrently mutate one shared counter, cache entry, queue, or state object.

**Nested locks.** Operations acquire multiple locks in inconsistent order, lengthening hold times and risking deadlocks.

**Skewed workloads.** One hot key or heavy tenant drives concentrated traffic onto a single data partition.

**I/O inside a lock.** A thread holds a lock while waiting on network or database I/O, blocking other threads that only need in-memory state.

**GC, scheduling, or long pauses.** A lock-holding thread is paused while others wait. Runtime pauses or CPU starvation inflate observed lock hold durations.

Not every lock should be eliminated—locks preserve correctness. The goal is keeping synchronized regions minimal, choosing proper protection granularity, and measuring contention cost.

## 3. Spin and Busy-Wait

Spinning means waiting by repeatedly checking a condition in a loop until it becomes true. Because the thread neither parks nor sleeps, it continues consuming CPU while waiting.

Illustrative busy-wait example:

~~~java
while (!ready) {
    // Poll state repeatedly.
}
process();
~~~

If ready stays false for a noticeable period, the thread loops continuously and burns CPU. When multiple threads wait this way, each can consume CPU cycles without doing useful work.

Some systems briefly spin before parking because park/wakeup overhead exceeds spinning for a few cycles when a lock is about to be released. This is adaptive spinning, which helps only under narrow conditions: very short critical sections, the owner actively running on another core, and imminent lock release.

Excessive spinning causes serious harm:

- Waiting threads consume CPU and compete directly with the lock-holding thread.
- On low-core hosts or containers with small CPU quotas, spinners starve the lock owner of CPU needed to release the lock.
- Multiple spinners inflate run queues, context switches, and cache-coherence traffic.
- CPU utilization appears high while throughput stays low because cycles go to polling.
- If the condition never changes, the loop becomes a logic bug or sustained CPU waste.

### Thread.onSpinWait()

Since Java 9, Thread.onSpinWait() hints to the runtime/CPU that the thread is inside a spin loop:

~~~java
while (!ready) {
    Thread.onSpinWait();
}
~~~

This is an optimization hint, not a sleep, yield, or park. It does not guarantee CPU surrender and cannot replace proper synchronization or timeouts. Moreover, ready must be safely published across threads—e.g., via volatile, AtomicBoolean, or a lock—otherwise a thread may never observe updates.

~~~java
private volatile boolean ready;

void awaitReady() {
    while (!ready) {
        Thread.onSpinWait();
    }
}
~~~

This snippet can still spin forever if ready never flips to true. In typical application code, use CountDownLatch, Condition, BlockingQueue, Future, or timed waits instead of hand-rolled busy-waits.

## 4. Distinguishing Lock Waiting, Spinning, and Blocking

Threads appear in different states depending on how synchronization is implemented:

| Phenomenon | Likely Java Thread.State signal | CPU while waiting |
|---|---|---|
| Waiting on intrinsic monitor | BLOCKED | Usually negligible CPU while waiting for monitor |
| Waiting on Condition/LockSupport.park | WAITING or TIMED_WAITING | Usually parked, not continuously burning CPU |
| Thread.sleep | TIMED_WAITING | Runs no application code while sleeping |
| Spin loop | Typically RUNNABLE | Can burn CPU continuously |
| Executing active work | RUNNABLE | Likely burning CPU |
| Native I/O wait | May still show RUNNABLE depending on API/JVM | Typically waiting in kernel, not necessarily using CPU |

You cannot conclude a thread is using CPU from RUNNABLE alone. RUNNABLE covers running threads, scheduler-queued threads, and in some cases threads inside native calls. Combine CPU time, OS thread states, stack traces, and profiler data.

Intrinsic monitors via synchronized show waiting threads in BLOCKED. ReentrantLock typically relies on AQS and LockSupport; waiters park and appear in WAITING or TIMED_WAITING. Exact behavior varies by implementation and JDK version.

A WAITING thread is not automatically experiencing lock contention—it may be waiting on a queue, latch, future, or business condition. Likewise, a RUNNABLE thread is not necessarily spinning. Read stack traces to spot loops, lock APIs, or blocking calls.

## 5. What Is a Retry Loop?

Retrying means re-attempting an operation after a failure. Retries are helpful for transient errors such as network timeouts, connection resets, throttling, or retryable update conflicts.

Retry loops become harmful when:

- There is no maximum attempt limit.
- There is no delay between attempts.
- Non-recoverable errors are retried.
- Many clients retry simultaneously after an outage.
- Requests keep retrying after their overall deadline has expired.
- Non-idempotent operations are re-sent after an ambiguous outcome.
- Multi-layer retries multiply call volume exponentially.

Example of a hot retry loop:

~~~java
while (true) {
    try {
        return callRemoteService();
    } catch (TransientException exception) {
        // Retry immediately.
    }
}
~~~

When a service is already overloaded, tight retry loops worsen the outage. Application CPU rises from exception handling, request construction, logging, and scheduling; downstream services absorb extra load; concurrent client retries trigger a retry storm.

### Retries from CAS Contention

Another kind of retry arises in lock-free algorithms and atomic updates. A thread reads a value, computes a new value, and issues compare-and-set (CAS). If another thread modified the value before CAS succeeds, the operation must retry.

~~~java
AtomicInteger counter = new AtomicInteger();

void increment() {
    while (true) {
        int current = counter.get();
        int next = current + 1;

        if (counter.compareAndSet(current, next)) {
            return;
        }
        // CAS failed: reload and retry.
    }
}
~~~

CAS avoids traditional blocking locks in some scenarios, yet it is neither free nor universally faster. When many threads update one variable concurrently, CAS fails repeatedly, causing retry loops and cache-line bouncing. Lock-free structures can still suffer heavy CPU contention.

If you only need statistical counters where non-linearizable reads are acceptable, LongAdder reduces multi-writer contention. If exact linearizable values are required for transactions or strict invariants, choose primitives based on correctness rather than blindly swapping AtomicInteger for LongAdder.

## 6. Backoff, Jitter, and Deadlines for Retries

Controlled retries typically combine several safeguards:

- **Max attempts:** cap total attempts.
- **Backoff:** increase delay between attempts, usually capped exponential backoff.
- **Jitter:** add randomness to wait intervals so clients do not retry in lockstep.
- **Deadline:** stop retrying once remaining request budget is insufficient.
- **Error classification:** retry only recoverable transient errors.
- **Idempotency:** ensure retries do not trigger duplicate side effects, using idempotency keys where needed.
- **Circuit breaker / rate limit:** halt or throttle calls when a dependency suffers sustained failures.

Illustrative bounded retry with backoff and jitter:

~~~java
Result callWithRetry() throws TransientException, InterruptedException {
    int maxAttempts = 4;
    long delayMillis = 50;
    long maxDelayMillis = 500;

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return callRemoteService();
        } catch (TransientException exception) {
            if (attempt == maxAttempts) {
                throw exception;
            }

            long jitteredDelay = ThreadLocalRandom.current()
                .nextLong(Math.max(1, delayMillis / 2), delayMillis + 1);

            try {
                Thread.sleep(jitteredDelay);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw interrupted;
            }

            delayMillis = Math.min(maxDelayMillis, delayMillis * 2);
        }
    }

    throw new IllegalStateException("Unreachable");
}
~~~

This snippet demonstrates attempt caps, capped exponential backoff, and jitter. Production implementations should also enforce an overall deadline and retry only verified transient exceptions. Guard against overflow when multiplying large delays, and when handling request deadlines, check remaining budget before sleeping and before starting the next attempt.

Not every operation is safe to retry. A payment charge, email send, or order creation may have succeeded server-side even though the client timed out. Re-sending without an idempotency key risks double execution. Retry only when business contracts and protocols support it.

## 7. How Lock Contention, Spin, and Retries Drive CPU Higher

These three behaviors can form a reinforcing loop:

1. Multiple threads enter the same critical section.
2. Some threads block on locks while others spin or loop on CAS waiting for state.
3. Failed operations trigger immediate retries.
4. Runnable thread count climbs, forcing the scheduler to split CPU across competing work.
5. Lock-holding threads slow down due to shared CPU and cache-line contention.
6. Lock hold durations stretch, forcing other threads to wait even longer.
7. Throughput falls, latency spikes, clients retry more aggressively, and load climbs further.

This creates an amplification loop. Simply enlarging thread pools adds more contenders. Simply adding CPU may postpone failure without fixing a global lock or unbounded retry policy.

### Amplification Loop Diagram

~~~mermaid
flowchart TD
    A[High concurrent requests] --> B[Lock contention]
    B --> C[Wait, spin, or CAS retry]
    C --> D[CPU and run queue rise]
    D --> E[Owner holds lock longer]
    E --> F[Latency and timeouts rise]
    F --> G[Clients retry more]
    G --> A
~~~

Break the cycle at one or more points: cut contenders, shrink critical sections, bound concurrency, introduce backoff, stop retrying overloaded dependencies, or shard data to reduce sharing.

## 8. Diagnosing from Symptoms

| Symptom | Likely cause | Evidence to gather |
|---|---|---|
| High CPU, one repeating method dominates samples | Spin loop or CAS retry | CPU profile, JFR execution samples, repeating stack traces |
| Many BLOCKED threads on one monitor | Intrinsic monitor contention | Thread dumps showing monitor owner and stack traces |
| Many WAITING/TIMED_WAITING in LockSupport.park | Waiting on ReentrantLock, Condition, or queue | Stack traces, JFR ThreadPark, lock metrics |
| High CPU, low throughput, frequent CAS failures | Atomic contention or false sharing | CPU profile, retry counters, hardware/cache profiles if available |
| Spike in dependency calls after timeouts | Retry storm | Attempts/request, retry rate, dependency error rate |
| Rising latency with low CPU | Threads waiting on locks, I/O, pools, or dependencies | Thread dumps, pending pool requests, wait durations |
| p95/p99 worsens as workers increase | Contention or queueing | Lock wait/hold times, run queue, queue depth, CPU throttling |
| Deadlock | Unbreakable lock wait cycle | Thread dumps, deadlock detection, lock ownership graph |

Never rely on a single snapshot. Take multiple thread dumps spaced a few seconds apart to see whether stacks repeat and threads progress. Combine them with CPU profiles and application telemetry to separate useful work, lock waiting, and retries.

## 9. Reading Thread Dumps to Find Lock Contention

Thread dumps expose thread states, stack traces, and often lock owner or awaited monitor details.

For intrinsic monitors, output often resembles:

~~~text
"worker-17" BLOCKED
  - waiting to lock <0x00000000...> (a java.lang.Object)
  - locked <0x00000000...> (a java.lang.Object)
  at com.example.Cache.update(Cache.java:84)
  at com.example.RequestHandler.handle(RequestHandler.java:42)

"worker-03" RUNNABLE
  - locked <0x00000000...> (a java.lang.Object)
  at com.example.Cache.refresh(Cache.java:51)
~~~

This format is illustrative; exact output depends on JDK release. Look for multiple threads waiting on the same monitor and inspect the stack trace of the thread currently holding it.

With ReentrantLock, waiting threads may appear at LockSupport.park or AQS classes. Dumps do not always display the exact same waiting-to-lock syntax as intrinsic monitors. Inspect stack traces, ownable synchronizer owners when printed, and JFR events to confirm.

Capture a thread dump via:

~~~bash
jcmd <PID> Thread.print -l
~~~

Depending on platform, jstack or other JVM management tools can also be used. Take multiple spaced snapshots for comparison. If one thread consistently holds a lock inside an I/O call, the critical section is enclosing a blocking wait.

Thread dumps can identify deadlocks when the JVM detects a cycle. Yet lock contention is not deadlock: contention degrades performance while threads still slowly make progress.

## 10. Using Java Flight Recorder and Profilers

Java Flight Recorder (JFR) excels at observing behavior over time. Relevant events include:

- `jdk.JavaMonitorEnter`: wait duration acquiring an intrinsic monitor, subject to configuration and thresholds.
- `jdk.JavaMonitorWait`: Object.wait activity.
- `jdk.ThreadPark`: thread parks, commonly linked to LockSupport, AQS, or wait primitives.
- `jdk.ExecutionSample`: stack trace samples of executing threads.
- `jdk.ThreadCPULoad` and other CPU/thread events depending on JDK version.

Example starting a brief recording:

~~~bash
jcmd <PID> JFR.start name=contention settings=profile duration=60s filename=contention.jfr
~~~

Once finished, open the recording in Java Mission Control to inspect lock instances, wait durations, stack traces, and correlated events. Event names, thresholds, and captured fields depend on JDK version and profile settings; if events are disabled or thresholds too high, brief contention may be missed.

ThreadMXBean can also query thread states, CPU time, and lock contention. When supported by the JVM, `setThreadContentionMonitoringEnabled(true)` enables tracking of BLOCKED and WAITING durations; evaluate overhead before leaving it enabled continuously. `getThreadInfo` returns awaited locks and owners, while `findDeadlockedThreads` detects JVM-observable deadlock cycles. Deadlock APIs do not replace regular contention metrics: a heavily contended lock that still makes progress is not a deadlock.

CPU profilers such as JFR or async-profiler pinpoint CPU-burning methods. If stack traces repeatedly appear inside a while loop, CAS loop, or retry handler, spinning or hot retries may be occurring. Lock profiling highlights wait durations and lock-holding call sites.

Distinguish CPU profiles from lock profiles: CPU profiles show where threads burn CPU; lock profiles show where threads spend time blocked or waiting. An application can have low CPU alongside severe lock wait times.

## 11. OS-Level and JVM-Level Metrics

### OS Metrics

On Linux, useful commands include:

~~~bash
pidstat -w -t -p <PID> 1
pidstat -u -t -p <PID> 1
perf stat -e context-switches,cpu-migrations -p <PID>
~~~

- pidstat -w tracks context switches per process/thread.
- pidstat -u tracks CPU usage per thread.
- perf stat measures context switches and CPU migrations if kernel/system permissions permit.

Normalize metrics over time or request counts. Elevated context switches can stem from blocking I/O, wake-ups, or scheduler pressure—not solely lock contention.

### JVM and Application Metrics

- Thread counts, thread states, and per-thread CPU time.
- Lock wait time and lock hold time.
- Failed lock acquisitions or CAS retry counts.
- Retries per request and per dependency.
- Queue depth, active workers, and rejected tasks.
- Request throughput, p50/p95/p99 latency, and error rates.
- Dependency timeouts, pending pool connections, and connection acquire latency.
- Container CPU utilization, run queue, and CPU throttling.

If CPU is high while thread count is flat, a few threads may be spinning or running heavy compute. If CPU is low while latency is high, threads may be parked/blocked or waiting on dependencies. Always inspect CPU time and wait time side by side.

## 12. Reducing Lock Contention

### 12.1. Shrink Critical Sections

Hold locks only around code mutating or reading protected state. Never perform network calls, database queries, file I/O, or arbitrary callbacks under a lock.

Problematic example:

~~~java
synchronized (cacheLock) {
    CacheEntry entry = cache.get(key);
    RemoteValue remote = remoteClient.fetch(key);
    cache.put(key, remote);
    return remote;
}
~~~

The thread holds cacheLock throughout the remote call, forcing requests for completely different keys to wait.

Separate I/O from the locked block:

~~~java
CacheEntry cached;

synchronized (cacheLock) {
    cached = cache.get(key);
}

if (cached != null) {
    return cached.value();
}

RemoteValue remote = remoteClient.fetch(key);

synchronized (cacheLock) {
    CacheEntry current = cache.get(key);
    if (current != null) {
        return current.value();
    }
    cache.put(key, new CacheEntry(remote));
    return remote;
}
~~~

This shrinks lock hold duration, though it can allow duplicate concurrent remote fetches for the same cache-miss key. If single-flight semantics per key are required, coordinate per key via Future/CompletableFuture, a loading cache, or partitioned locks—never trade one global lock for uncontrolled duplicate work.

### 12.2. Partition Locks and Data

When independent operations need not synchronize with each other, avoid a single global lock. Options include:

- Per-key or per-partition locking.
- Striped locks with a bounded stripe count.
- Sharding data so each thread group updates its own shard.
- Actor or single-writer message queues serializing updates per entity.
- Immutable snapshots or copy-on-write for read-heavy, write-rare workloads.

Partitioning cuts contention per lock, though you must manage multi-lock ordering, shard balance, and hot keys.

### 12.3. Choose Appropriate Synchronization Primitives

- synchronized: simple, easy to audit, often sufficient for tiny critical sections.
- ReentrantLock: supports tryLock, timeouts, interruptible acquisition, and configurable fairness.
- ReadWriteLock: improves concurrency for read-heavy workloads; writers can starve depending on fairness and traffic.
- StampedLock: offers optimistic reads with a stricter non-reentrant contract requiring validation and fallback handling.
- AtomicLong/AtomicReference: suited for simple atomic updates; heavy multi-writer access on one variable still contends.
- LongAdder: suited for high-write statistical counters; not a drop-in replacement when linearizable reads are needed.
- ConcurrentHashMap: handles concurrent map access well; callbacks inside compute methods must remain brief and non-blocking.

No primitive eliminates contention magically. Pick based on data invariants, read/write ratios, critical section length, and fairness needs.

## 13. Reducing Spin and Hot Retries

**Replace busy-waits with proper waiting mechanisms.** Use BlockingQueue, CountDownLatch, Semaphore, Condition, Future, or event-driven I/O when threads do not need continuous polling.

**Use timeouts.** Timed lock waits or deadlines prevent requests from holding resources forever. With ReentrantLock, tryLock(timeout, unit) lets callers fail fast or fall back when a lock cannot be acquired in time.

~~~java
if (lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} else {
    throw new ServiceBusyException();
}
~~~

A thread interrupted during tryLock can throw InterruptedException. Callers must handle or propagate interruption per contract—never swallow interrupts silently.

**Add backoff to CAS loops when appropriate.** Under heavy contention, consider reducing writers per variable, partitioning state, or switching structures. Thread.onSpinWait is merely a brief spin hint, not a complete backoff strategy.

**Bound retries.** Assign every request a max attempt count and overall deadline. Retry only transient errors; never retry validation, authorization, or invalid-input errors.

**Apply exponential backoff and jitter.** Prevent synchronized retry waves across clients. Add circuit breakers and rate limits to protect struggling dependencies.

**Ensure idempotency.** When unsure whether a prior attempt succeeded, require idempotency keys or deduplication before resending.

**Avoid multi-layer retry amplification.** If client, gateway, service, and database wrapper all retry independently, calls multiply exponentially. Designate one retry owner and propagate deadlines/attempt budgets downstream.

## 14. Deadlock, Livelock, and Starvation

These conditions are frequently confused with simple contention:

- **Contention:** threads compete for a resource; the system still progresses, albeit slowly.
- **Deadlock:** threads wait on one another in a cycle; none can proceed.
- **Livelock:** threads stay active and keep changing state yet continuously yield or collide without finishing work.
- **Starvation:** one thread or request group is perpetually denied locks, CPU, or resources because other tasks dominate.

Deadlocks usually stem from inconsistent multi-lock ordering. Livelocks emerge when threads repeatedly retry or back off in lockstep without jitter. Starvation occurs with unfair locks, scheduler priorities, or skewed workloads.

Preventive measures include:

- Enforcing a global lock-acquisition order.
- Keeping critical sections short and free of uncontrolled callbacks.
- Using timeouts and tryLock where appropriate.
- Using backoff and jitter to break synchronized retry livelocks.
- Monitoring tail wait times, not just averages.
- Considering fairness when starvation cannot be tolerated.

Fair locks are not always faster; they curb starvation at the cost of extra overhead and potentially lower throughput. Enable fairness only when requirements and measurements justify it.

## 15. Practical Diagnostic Workflow

A structured investigation can proceed as follows:

1. **Identify symptoms:** high CPU, elevated latency, falling throughput, timeouts, or affected endpoints.
2. **Correlate with load:** inspect request rate, thread counts, active workers, queue depth, and CPU quota.
3. **Capture multiple thread dumps:** space them seconds apart to see repeating stacks and whether threads are BLOCKED, parked, or RUNNABLE.
4. **Capture JFR or CPU profiles:** locate hot methods, monitor contention, thread parks, CAS loops, and retry handlers.
5. **Measure lock wait and hold times:** identify contended locks, long-running owners, and code inside critical sections.
6. **Measure retries:** track attempts per successful request, transient errors, backoff delays, and per-dependency retry rates.
7. **Isolate the cause:** separate internal lock contention, spin/CAS contention, dependency retry storms, CPU saturation, and I/O waits.
8. **Test a small targeted fix:** shrink critical sections, partition locks, cap concurrency, or add backoff.
9. **Benchmark and compare:** hold workload, CPU quota, and data constant; compare throughput, p95/p99, CPU time, lock waits, and retries.
10. **Monitor post-deployment:** confirm sustained improvement under peak load and during dependency faults.

Never optimize from a single metric. High context switches alone do not prove lock contention; high CPU alone does not prove spinning; high retry counts may merely reflect a slow dependency. Combine multiple lines of evidence.

## 16. End-to-End Example: Shared Cache and Slow Dependency

Suppose an API reads from an in-memory cache. On a cache miss, the service calls an external API and updates the cache. Initially, the entire lookup-fetch-update flow sits inside one synchronized block. When the external API slows down, the first thread holds the lock for a long time; other requests pile up BLOCKED. Client timeouts trigger retries, multiplying both lock contenders and outbound dependency calls.

Investigation steps:

- Thread dumps show many threads waiting on the same monitor inside the cache service.
- The lock-holding thread's stack sits inside remoteClient.fetch.
- JFR confirms high JavaMonitorEnter durations alongside long remote call latencies.
- Metrics show retries per request climbing right as the dependency degrades.

Remediation:

1. Move the remote call outside the critical section.
2. Use per-key single-flight coordination so concurrent misses for the same key share one fetch.
3. Bound concurrent remote calls and align timeouts with request deadlines.
4. Add backoff, jitter, max attempts, and a circuit breaker for transient errors.
5. Track cache hit/miss, lock wait, remote latency, and retry counts.
6. Benchmark with hot keys and high concurrency to verify the global lock bottleneck is gone.

This scenario illustrates how lock contention, retry loops, and dependency latency compound into a single systemic incident. Trace the entire causal chain before tweaking locks or thread pools.

## 17. Review Checklist

- [ ] Identified locks or shared state accessed concurrently by multiple threads.
- [ ] Critical sections contain no I/O, network calls, or unnecessary long work.
- [ ] Collected lock wait time and hold time metrics for key hotspots.
- [ ] Distinguished BLOCKED, WAITING, TIMED_WAITING, and RUNNABLE using stack traces.
- [ ] Confirmed no unbounded busy-waits or spin loops without exit conditions.
- [ ] Thread.onSpinWait used strictly as a hint inside intentional short spins.
- [ ] Retries enforce max attempts, backoff, jitter, and overall deadlines.
- [ ] Only transient errors are retried, and operations satisfy idempotency.
- [ ] No uncoordinated multi-layer retry amplification.
- [ ] Concurrency and queues are bounded toward dependencies.
- [ ] Root cause verified with JFR, profilers, and thread dumps.
- [ ] Throughput, p95/p99, CPU, lock waits, and retry rates compared before and after.
- [ ] Deadlock, livelock, and starvation monitored where workload warrants.

## Conclusion

Lock contention occurs when threads queue behind a shared synchronization region. Spinning keeps threads runnable while polling conditions, burning CPU without forward progress. Retry loops re-attempt failures; without caps and backoff, they amplify load into retry storms and overwhelm dependencies.

Diagnose by combining thread dumps, JFR, CPU profilers, lock wait/hold metrics, context switches, run queues, and retry rates. Remediate by shrinking critical sections, reducing sharing or partitioning locks, replacing busy-waits with proper wait primitives, and designing bounded retries with backoff, jitter, deadlines, and idempotency. Adjust concurrency only after measuring and pinpointing the real bottleneck.
