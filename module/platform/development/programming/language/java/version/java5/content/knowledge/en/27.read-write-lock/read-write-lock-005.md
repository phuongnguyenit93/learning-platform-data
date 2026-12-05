# Fairness Policies and Writer/Reader Starvation Risks

## 1. Why Does ReadWriteLock Need a Fairness Policy?

`ReadWriteLock` allows multiple threads to read at the same time, while write operations require exclusive access. This organization is useful when data is read frequently and updated less often. However, when readers and writers contend, an important question arises: **which thread gets granted the lock next?**

If the system continuously receives new readers, a waiting writer may have to wait for a long time. Conversely, if writers arrive continuously and the policy always prioritizes writers, readers can be delayed. This is the fairness problem in lock acquisition and can lead to **starvation**: a thread waits for a very long time even though its work is completely valid.

Java 5 provides `ReentrantReadWriteLock` with two policies:

- **Non-fair:** the default mode, making no guarantee on lock-grant order among contending threads; usually offers higher throughput.
- **Fair:** attempts to grant the lock in roughly FIFO waiting order, taking reader groups and writers into account; helps reduce the risk of one type of thread starving due to new threads continuously barging in.

Fairness is a choice about lock admission policy, not a real-time guarantee. A selected thread may still not run immediately due to the OS scheduler, busy CPUs, or other tasks.

This lesson belongs to the **ReadWriteLock** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on `ReentrantReadWriteLock` fairness, reader/writer starvation risks, the effect of `tryLock()`, the trade-off between throughput and wait time, and how to measure and choose a policy in modern Java. This is a Java 5 API that remains applicable.

## 2. ReentrantReadWriteLock Has Two Modes

Creating a non-fair lock:

~~~java
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock lock =
    new ReentrantReadWriteLock();
~~~

The default constructor is equivalent to `new ReentrantReadWriteLock(false)`. If unspecified, non-fair mode is used.

Creating a fair lock:

~~~java
ReentrantReadWriteLock fairLock =
    new ReentrantReadWriteLock(true);
~~~

The argument `true` requests the fair policy. Both lock views can be obtained from the same object:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReentrantReadWriteLock rwLock =
    new ReentrantReadWriteLock(true);

Lock readLock = rwLock.readLock();
Lock writeLock = rwLock.writeLock();
~~~

Readers use `readLock`; writers use `writeLock`. Fairness is configured on `ReentrantReadWriteLock`, so both views follow the policy of a single lock object.

`ReadWriteLock` is an interface specifying the read/write lock pair, but has no fairness parameter in the interface. The specific policy depends on the implementation. When choosing fair/non-fair with this standard API, `ReentrantReadWriteLock` is typically used.

## 3. Non-fair: Higher Throughput, but Order Is Not Guaranteed

In non-fair mode, a newly arriving thread can acquire the lock ahead of a thread already waiting, if the lock state permits. Cutting in front of older waiters is commonly called **barging**.

With a read-write lock, this can be advantageous when many readers arrive continuously: a new reader can join the running reader group instead of waiting behind each writer, helping preserve concurrent read capacity. However, a waiting writer can be repeatedly delayed by new readers.

An illustrative scenario:

~~~text
Writer W đang chờ write lock
       |
       v
Reader R1 đang giữ read lock
       |
       +---- R1 nhả read lock
                    |
                    v
             Reader R2 mới đến
             có thể chen vào trước W
                    |
                    v
             W tiếp tục phải chờ
~~~

If new reader threads keep arriving while a writer waits, the writer's wait time can stretch out. The API does not guarantee that the writer will be granted the lock after a fixed number of readers.

Non-fair should not be understood as "always prioritize readers." It does not define a fixed service order for every situation. Depending on load and scheduling, either readers or writers can experience long delays.

## 4. Fair: Granting Locks Roughly in Waiting Order

When created via `ReentrantReadWriteLock(true)`, contending threads use a policy close to first-come, first-served.

When the current owner releases the lock, the fair policy selects:

- The longest-waiting writer; or
- The group of readers that has been waiting longer than all waiting writers.

This allows multiple readers to be granted the read lock together when their reader group stands ahead of writers in the queue. If a writer is already waiting before a new reader, the new reader usually has to wait instead of cutting in front of the writer.

Conceptual example:

~~~text
Hàng đợi chờ theo thứ tự:
  R1 -> R2 -> W1 -> R3

Khi khóa hiện tại được nhả:
  R1 và R2 có thể được cấp read lock cùng nhóm
  W1 chờ đến khi nhóm reader nhả khóa
  R3 đứng sau W1 nên không chen vào trước W1
~~~

This is a visual description of the admission policy, not a real-time execution schedule. When threads are actually executed on the CPU is still determined by the runtime and the operating system.

### Fair Does Not Mean Each Thread Runs One at a Time

The read lock can be granted to multiple readers at once. If a group of readers stands ahead of a writer, they can receive the read lock together. Therefore, read-write lock fairness is not strict single-turn FIFO per independent execution; it must respect the shared nature of the read lock.

## 5. Writer Starvation and Reader Starvation

**Writer starvation** occurs when a writer waits for the write lock while new readers continuously receive the read lock before the writer gets a chance to run. This situation easily appears in read-heavy, write-infrequent systems with a continuous read load.

**Reader starvation** can occur when readers are continuously delayed by writers or by improper lock coordination. In non-fair mode, the API does not guarantee that no reader or writer will be delayed indefinitely.

Example of writer starvation:

~~~text
Reader A giữ read lock
Reader B được cấp read lock
Writer W chờ write lock
Reader C đến và được cấp read lock trong non-fair mode
Reader D đến...
W vẫn chưa thể lấy write lock
~~~

Example of a reader waiting long:

~~~text
Writer A giữ write lock
Reader R chờ read lock
Các writer khác tiếp tục cạnh tranh
R có thể bị trì hoãn tùy chính sách cấp khóa
~~~

Fair mode is designed to reduce situations where a long-waiting thread is repeatedly overtaken by later-arriving threads. It does not guarantee every task completes within a deadline and does not prevent starvation causes outside the lock, such as hung threads, CPU starvation, or a critical section holding the lock for too long.

## 6. Configuring Fair and Non-Fair on the Same Data Type

Example of a read-heavy, write-infrequent cache:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class UserCache {
    private final Map<String, String> data =
        new HashMap<String, String>();

    private final ReentrantReadWriteLock rwLock;

    private final Lock readLock;
    private final Lock writeLock;

    UserCache(boolean fair) {
        rwLock = new ReentrantReadWriteLock(fair);
        readLock = rwLock.readLock();
        writeLock = rwLock.writeLock();
    }

    String get(String key) {
        readLock.lock();
        try {
            return data.get(key);
        } finally {
            readLock.unlock();
        }
    }

    void put(String key, String value) {
        writeLock.lock();
        try {
            data.put(key, value);
        } finally {
            writeLock.unlock();
        }
    }
}
~~~

Two configurations can be created:

~~~java
UserCache throughputFirst = new UserCache(false);
UserCache boundedWaiting = new UserCache(true);
~~~

The variable names merely express design intent, not quantitative guarantees. `false` does not guarantee higher throughput on every workload; `true` also does not guarantee a fixed upper bound on wait time.

Both configurations must use the proper read/write lock pair for every access to `data`. No code path may modify the `HashMap` directly outside the write lock or read shared data without the corresponding read lock.

## 7. Fairness Has a Throughput and Latency Cost

Fair mode reduces the ability of new threads to barge past older waiters, but this can decrease throughput. Some reasons:

- Fewer opportunities to utilize a ready new thread when an older waiter has not yet been scheduled on a CPU.
- New readers may have to wait for a writer standing ahead in the queue.
- Maintaining admission order reduces flexibility when load changes.
- A group of older waiters can increase latency for new requests even when they could be processed quickly.

Non-fair mode usually achieves higher throughput because it allows barging. In exchange, some threads may wait longer, especially under continuous and imbalanced load.

| Criterion | Non-fair | Fair |
|---|---|---|
| Lock grant order | No guarantee on waiting order | Close to waiting order |
| New thread barging ahead of waiters | Can occur | Restricted by queue |
| Starvation risk from barging | Higher | Significantly reduced |
| Throughput | Usually higher | Can be lower |
| Wait time | Can vary widely | Fairer, but no deadline |
| Suitability | Throughput matters, uneven waiting acceptable | Want to reduce the risk of some threads starving |

Do not choose fair simply because "fair is always better." Measure under realistic workloads and consider latency SLOs for both readers and writers.

## 8. Untimed tryLock Can Bypass Fairness

A surprising detail: in a fair `ReentrantReadWriteLock`, calling `tryLock()` without a timeout can still acquire the lock immediately if the lock is available, even when other waiters have been waiting longer.

Example:

~~~java
ReentrantReadWriteLock lock =
    new ReentrantReadWriteLock(true);

Lock writeLock = lock.writeLock();

if (writeLock.tryLock()) {
    try {
        updateState();
    } finally {
        writeLock.unlock();
    }
}
~~~

This is an immediate acquisition attempt that does not queue according to the fair policy. Therefore, if an application repeatedly calls untimed `tryLock()`, those attempts can barge ahead of waiting threads and diminish the effectiveness of fairness.

If you need to attempt lock acquisition while still respecting the fair policy, use the timed overload:

~~~java
if (writeLock.tryLock(0, TimeUnit.SECONDS)) {
    try {
        updateState();
    } finally {
        writeLock.unlock();
    }
}
~~~

The timed overload can throw `InterruptedException`. A timeout of 0 allows an immediate check while still going through the fairness rules of the timed overload. If the thread is interrupted, handle it according to the interruption contract.

Do not mechanically replace every `tryLock()` with the timed overload. Choose according to requirements: whether the fair queue must be respected, whether the caller can receive a checked exception, and what a timeout means for the business logic.

## 9. Fairness Cannot Fix an Overly Long Critical Section

A thread holding the write lock for a long time blocks all other readers and writers, even if the lock is configured as fair. Fairness only adjusts who is granted the lock next once the lock becomes available; it cannot force an owner to release the lock.

Bad example:

~~~java
writeLock.lock();
try {
    updateInMemoryState();
    callRemoteService();
    writeAuditFile();
} finally {
    writeLock.unlock();
}
~~~

If network calls or file writes are slow inside the lock region, all readers must wait. Fair mode does not make I/O operations faster.

Separate the I/O part from the lock region whenever possible:

~~~java
RemoteData remote = callRemoteService();

writeLock.lock();
try {
    applyRemoteData(remote);
} finally {
    writeLock.unlock();
}

writeAuditFile();
~~~

This example is valid only if fetching remote data first and updating later still preserves business invariants. If state can change during the remote call, check the version or condition before committing.

Short lock hold times often have a much larger impact on latency than merely switching fair/non-fair.

## 10. Fairness Does Not Mean Business Priority

A fair lock does not know which task is more important. It does not understand:

- Payment requests matter more than statistics requests.
- VIP users need to be served first.
- Tasks with closer deadlines should run first.
- Writers have higher urgency than readers.

Fairness cares about lock waiting order according to the implementation's policy. If business priority is needed, place that decision in an admission layer or scheduler before tasks contend for the lock.

Do not use a fair lock as a priority queue. Nor should you create overlapping locks per user type without a consistent model of protected data and lock acquisition order.

## 11. Reentrancy, Downgrade, and Upgrade Limits

`ReentrantReadWriteLock` supports reentrancy:

- A thread holding the write lock can reacquire the write lock.
- A thread holding the read lock can reacquire the read lock.
- A thread holding the write lock can acquire the read lock, then release the write lock and continue holding the read lock. This is **lock downgrading**.
- A thread holding only the read lock cannot upgrade directly to the write lock by waiting on `writeLock().lock()`; doing so can deadlock because its own read lock prevents the writer from acquiring the lock.

Downgrade example:

~~~java
writeLock.lock();
try {
    updateState();

    // Lấy read lock trước khi nhả write lock.
    readLock.lock();
} finally {
    writeLock.unlock();
}

try {
    readUpdatedState();
} finally {
    readLock.unlock();
}
~~~

Between acquiring the read lock and releasing the write lock, there is no gap for another writer to alter the data. The current thread continues reading under the read lock after publishing the updated state.

Do not try to upgrade a read lock to a write lock by holding the read lock and calling `writeLock().lock()`. If an update is needed, release the read lock, acquire the write lock, and re-check the condition because state may have changed during the transition.

Fairness does not change these ownership and reentrancy rules.

## 12. Fairness Does Not Guarantee OS Scheduler Fairness

A fair `ReentrantReadWriteLock` adjusts lock-grant order based on the waiting queue. It does not control the operating system's thread scheduler.

A thread can be selected to acquire the lock yet still not run because:

- The CPU is busy or throttled by quota.
- The thread has low scheduler priority.
- The JVM is paused for GC or a safepoint.
- The thread gets blocked by another resource after acquiring the lock.
- A previous task held the lock for too long.

Therefore, a fair lock is not a real-time system and does not guarantee "every thread waits at most 100 ms." If deadlines are required, use timed acquisition, check timeout outcomes, and design business fallbacks.

Also distinguish fairness from thread priority. `Thread.setPriority()` is not a way to control the grant order of `ReentrantReadWriteLock`; do not use thread priority as a substitute for a fairness policy.

## 13. Observing Contention and Wait Times

`ReentrantReadWriteLock` provides useful observation methods:

| Method | Meaning |
|---|---|
| `isFair()` | Indicates whether the lock is configured as fair |
| `isWriteLocked()` | Whether a writer currently holds the write lock |
| `getReadLockCount()` | Estimated total number of active read holds across the lock |
| `getReadHoldCount()` | Number of times the current thread holds the read lock |
| `getWriteHoldCount()` | Number of times the current thread holds the write lock |
| `hasQueuedThreads()` | Whether any thread is waiting to acquire the lock |
| `getQueueLength()` | Estimated number of threads waiting |
| `hasQueuedThread(thread)` | Checks whether a specific thread is in the queue |

Metric recording example:

~~~java
int readers = rwLock.getReadLockCount();
boolean writerActive = rwLock.isWriteLocked();
boolean queued = rwLock.hasQueuedThreads();
int waiters = rwLock.getQueueLength();

recordLockMetrics(
    readers,
    writerActive,
    queued,
    waiters
);
~~~

Queue and reader counts are estimated observations at the time of the call, not atomic snapshots, and can change immediately afterward. Use them for monitoring, diagnostics, and trend analysis; do not use them as conditions controlling correctness.

### Measuring Actual Wait Time

You can measure the duration from just before calling acquire until the lock is obtained:

~~~java
long start = System.nanoTime();

readLock.lock();
try {
    long waitNanos = System.nanoTime() - start;
    recordReadWaitNanos(waitNanos);

    readSharedState();
} finally {
    readLock.unlock();
}
~~~

Measure similarly for writers. You should record separately:

- Reader wait time and writer wait time.
- Hold time for the read lock and write lock.
- Timeout counts if using timed `tryLock`.
- Business operation throughput and latency.
- Reader/writer ratio and critical section length.

Measure percentiles p50, p95, and p99 instead of only averages. A low average can hide a group of writers experiencing very high wait times.

## 14. How to Choose Fair or Non-Fair

You can use the following questions to decide:

| Question | Suggestion |
|---|---|
| Is the system very read-heavy, write-infrequent, and throughput-focused? | Start measuring with non-fair |
| Do writers have wait-time SLOs and must not suffer prolonged delays? | Evaluate fair mode |
| Is reader/writer starvation observed in production? | Inspect lock hold times, load, and test fair mode |
| Does the critical section frequently perform I/O? | Shorten the lock region before changing fairness |
| Is untimed `tryLock()` used on a fair lock? | Check for barging risk |
| Do tasks have hard deadlines? | Fairness is not enough; use timed acquisition and fallbacks |
| Are there multiple business priority tiers? | Handle at the scheduler/admission layer, do not rely on a fair lock |

A reasonable process:

1. Start with the simple policy suited to the workload.
2. Measure read/write wait times under representative load.
3. Check whether writers or readers experience abnormally long waits.
4. If signs of admission-related starvation appear, test fair mode.
5. Compare throughput, p95/p99 latency, and CPU utilization.
6. Choose the policy based on SLOs and measured results.

Do not change fairness while the lock is in use. The fairness mode is chosen when constructing `ReentrantReadWriteLock`; to change policies, replace the lock object through a safe transition procedure ensuring every thread uses the same new lock and no thread accesses state through the old lock.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking a fair lock guarantees a maximum wait time | Confusing fairness with a deadline | Measure wait times and use timeouts/fallbacks |
| Thinking non-fair always prioritizes readers | Wrong assumption about grant order | Understand non-fair makes no order guarantees |
| Using a fair lock while holding the write lock too long | Readers are still blocked for a long time | Shorten the critical section |
| Calling untimed `tryLock()` and expecting fair ordering | Can barge ahead of waiters | Use timed `tryLock` when fairness must be respected |
| Enabling fairness assuming it is always better | Throughput may drop | Benchmark both modes |
| Measuring only average wait time | Hides tail latency | Track p95/p99 separately for readers and writers |
| Treating a fair lock as a priority scheduler | Does not reflect business priorities | Handle priority at the admission layer |
| Holding the read lock while waiting for the write lock | Can deadlock on upgrade | Release read lock, acquire write lock, and re-check |
| Thinking a fair lock controls the OS scheduler | A selected thread may still not run yet | Distinguish lock fairness from thread scheduling |
| Using queue introspection to decide correctness | Metrics can be stale right after reading | Use introspection only for monitoring |

## 16. Practice Example: Comparing Configurations and Measuring Wait Times

The following example creates a cache configurable as fair/non-fair and measures read lock wait time. The same measurement pattern can be applied to the write lock:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

final class MeasuredCache {
    private final ReentrantReadWriteLock rwLock;
    private final Lock readLock;
    private final Lock writeLock;
    private String value;

    MeasuredCache(boolean fair, String initialValue) {
        rwLock = new ReentrantReadWriteLock(fair);
        readLock = rwLock.readLock();
        writeLock = rwLock.writeLock();
        value = initialValue;
    }

    String read() {
        long start = System.nanoTime();

        readLock.lock();
        try {
            long waited = System.nanoTime() - start;
            recordReadWait(waited);
            return value;
        } finally {
            readLock.unlock();
        }
    }

    boolean write(String newValue, long timeoutMillis)
            throws InterruptedException {

        long start = System.nanoTime();

        if (!writeLock.tryLock(timeoutMillis, TimeUnit.MILLISECONDS)) {
            recordWriteTimeout();
            return false;
        }

        try {
            long waited = System.nanoTime() - start;
            recordWriteWait(waited);
            value = newValue;
            return true;
        } finally {
            writeLock.unlock();
        }
    }

    private void recordReadWait(long nanos) {
        // Gửi metric read wait time.
    }

    private void recordWriteWait(long nanos) {
        // Gửi metric write wait time.
    }

    private void recordWriteTimeout() {
        // Ghi nhận timeout để theo dõi.
    }
}
~~~

Instantiate two variants for benchmarking:

~~~java
MeasuredCache nonFair =
    new MeasuredCache(false, "initial");

MeasuredCache fair =
    new MeasuredCache(true, "initial");
~~~

For a meaningful comparison, use the same data, reader/writer ratio, processing duration, and producer load. Run long enough to observe tail latency; do not draw conclusions from a single short run or a single log ordering.

This example only illustrates how to measure wait times and timeouts. Metric methods must be wired to a real observability system; avoid synchronous logging inside the critical section because logging itself can alter lock hold times.

## 17. Self-Check Exercises

### Exercise 1 — Default Mode

Does `new ReentrantReadWriteLock()` create a fair or non-fair lock?

**Answer:** Non-fair. To request fair mode, pass `true` to the constructor.

### Exercise 2 — Writer Starvation

A system has readers arriving continuously while a writer waits. Why can non-fair mode cause the writer to wait for a very long time?

**Answer:** New readers can barge ahead of older waiters under the non-fair policy, leaving the write lock without an opening to be granted.

### Exercise 3 — What Does Fair Mode Guarantee?

Does a fair `ReentrantReadWriteLock` guarantee every thread runs within a fixed time?

**Answer:** No. It tries to grant the lock in roughly FIFO waiting order and may grant a group of readers at once. The thread scheduler and lock hold times still affect execution timing.

### Exercise 4 — tryLock

A fair lock has waiters queued. A new thread calls untimed `tryLock()`. Can it acquire the lock ahead of the waiters?

**Answer:** Yes. Untimed `tryLock()` does not obey fairness and can barge. Use the timed overload if obeying the fair policy is required.

### Exercise 5 — Throughput

Why can fair mode reduce throughput?

**Answer:** It restricts new threads from barging in and must respect roughly FIFO waiter order. This can reduce flexibility, increase wait time for new requests, and increase coordination overhead.

### Exercise 6 — Critical Section

A writer holds the write lock while calling a network API that takes two seconds. Will enabling fair mode stop readers from having to wait two seconds?

**Answer:** No. Fairness does not force an owner to release the lock. Consider moving I/O outside the lock region or shortening the write lock hold time if invariants allow.

### Exercise 7 — Reader to Writer Upgrade

A thread holds the read lock and calls `writeLock().lock()`. Can it safely upgrade directly?

**Answer:** You should not do this. The thread's own read lock prevents the writer from acquiring the lock, so it can deadlock. Release the read lock, acquire the write lock, and re-check the condition.

### Exercise 8 — Choosing Metrics

Which metric better reveals writer starvation: total throughput or p99 writer wait time?

**Answer:** p99 writer wait time directly reveals writer tail latency. You still need to inspect throughput, reader wait time, and lock hold times to understand the root cause.

## 18. Key Takeaways for Modern Java

**The fairness of `ReentrantReadWriteLock` determines how contending threads are granted read/write locks.** The default constructor uses non-fair mode, which usually achieves higher throughput without guaranteeing waiting order; under continuous load, readers or writers can suffer prolonged delays. Fair mode attempts to serve threads in roughly FIFO order and can grant an entire group of readers standing ahead of a writer, helping reduce starvation risk from barging.

Fair mode does not guarantee deadlines, does not control the OS scheduler, and does not fix long critical sections. Untimed `tryLock()` can bypass fairness; use the timed overload if respecting the queue is needed. Measure read/write wait times, lock hold times, throughput, and p95/p99 latency separately before selecting a policy.

Choose fair or non-fair based on reader/writer service requirements and workload metrics. Keep lock regions short, avoid I/O while holding locks, never attempt to upgrade a read lock to a write lock directly, and never use fairness as a business priority mechanism. These are the principles for using `ReadWriteLock` safely and predictably in modern Java.
