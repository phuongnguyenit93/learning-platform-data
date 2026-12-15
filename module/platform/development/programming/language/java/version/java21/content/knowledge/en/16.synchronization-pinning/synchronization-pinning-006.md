# Evaluating ReentrantLock for Measured Bottlenecks on JDK 21

`ReentrantLock` is an explicit locking mechanism in `java.util.concurrent.locks`. On JDK 21, it is worth evaluating when profiling data shows virtual threads getting pinned in `synchronized` regions with blocking operations, or when the application needs capabilities not provided by intrinsic monitors, such as interruptible lock acquisition, timeouts, `tryLock()`, or multiple `Condition`s.

You should not replace every `synchronized` with `ReentrantLock` just because the application uses virtual threads. `synchronized` remains a simple and sound choice for many short state-protection regions. Switching locks only makes sense when a bottleneck has been identified, synchronization correctness can be preserved, and benchmarks demonstrate improvement under a representative workload.

## Why Is ReentrantLock Worth Considering with Virtual Threads on JDK 21?

In JDK 21, a virtual thread can be pinned to its carrier when it performs a blocking operation while executing inside a `synchronized` block or method, or when making a native call. When pinned, the virtual thread cannot unmount from the carrier during that blocking interval. The carrier is held and cannot run other virtual threads during that time.

`ReentrantLock` implements waiting based on primitives such as `LockSupport.park()`. When a virtual thread must wait to acquire a lock or wait on a `Condition`, the park mechanism integrates with the virtual thread scheduler, so the virtual thread can typically unmount and yield its carrier. This avoids monitor-related pinning in those corresponding cases.

| Scenario | `synchronized` on JDK 21 | `ReentrantLock` |
| --- | --- | --- |
| Virtual thread blocks inside a `synchronized` block/method | Can be pinned to carrier | Waiting for the lock via park can unmount from carrier |
| Virtual thread performs blocking while inside a locked region | Can be pinned to carrier | Holding `ReentrantLock` itself does not cause monitor pinning; the blocking operation must still be evaluated separately |
| Need to try acquiring the lock immediately or wait with a timeout | No direct API equivalent | Provides `tryLock()` and `tryLock(timeout, unit)` |
| Need interruptible lock waiting | No monitor wait equivalent to `lockInterruptibly()` | Provides `lockInterruptibly()` |
| Lock management | JVM automatically releases monitor when exiting block/method | Code must call `unlock()` properly |

This does not mean `ReentrantLock` eliminates all pinning. If a virtual thread calls native code or enters another `synchronized` block while blocking, those pinning causes still remain. Furthermore, a virtual thread can unmount when waiting on I/O while holding a `ReentrantLock`, but the lock itself remains held; other tasks needing that lock must still wait. Releasing the carrier does not mean releasing the resource or increasing throughput.

## First Identify the Exact Type of Bottleneck

There are at least three issues commonly lumped together as "slow locks," but they require different treatments:

1. **Carrier pinning:** virtual threads are held on carriers when blocking inside `synchronized` or native code. JFR can help identify pinning events.
2. **Lock contention:** multiple tasks compete for the same data region. Even with `ReentrantLock`, only one owner can enter the critical section at a time; switching lock types does not automatically increase parallelism of that region.
3. **Overly long critical sections:** the lock is held while performing I/O, calling services, or executing long computations. Consider reducing lock scope and moving external work outside, rather than merely swapping lock APIs.

Before changing anything, record lock wait time, lock hold time, number of pinned virtual threads, busy carriers, and the impact on latency/throughput. Without evidence that monitor pinning or lock contention affects operational goals, keeping `synchronized` is usually easier to maintain.

## Example: A synchronized Region with a Blocking Operation

Suppose a cache protects data with a monitor, yet inside the same locked region calls an external service:

```java
record Customer(String id) {}

interface CustomerService {
    Customer fetch(String customerId) throws InterruptedException;
}

final class CustomerCache {
    private final CustomerService customerService;
    private Customer cached;

    CustomerCache(CustomerService customerService) {
        this.customerService = customerService;
    }

    synchronized Customer load(String customerId) throws InterruptedException {
        if (cached != null && cached.id().equals(customerId)) {
            return cached;
        }

        // Assume this call may wait a long time on I/O.
        cached = customerService.fetch(customerId);
        return cached;
    }
}
```

If a virtual thread blocks in the `fetch()` call while still executing inside the `synchronized` method, it can be pinned to its carrier on JDK 21. In addition to pinning, the monitor is held for the entire service call duration, preventing other requests from entering that region.

`ReentrantLock` can be evaluated if synchronization cannot be removed and pinning has been measured. However, the first step should be checking whether I/O can be moved outside the locked region. For instance, using the lock for short state checks/updates while performing network operations outside the lock often reduces both lock hold duration and pinning risk.

## Using ReentrantLock Correctly

Unlike `synchronized`, `ReentrantLock` requires explicit lock release. The fundamental pattern always puts `unlock()` in `finally`:

```java
import java.util.concurrent.locks.ReentrantLock;

final class Inventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int available;

    Inventory(int initialQuantity) {
        this.available = initialQuantity;
    }

    boolean reserve(int quantity) throws InterruptedException {
        lock.lockInterruptibly();
        try {
            if (quantity <= 0 || available < quantity) {
                return false;
            }

            available -= quantity;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

`lockInterruptibly()` waits to acquire the lock while allowing the wait to be cancelled via interruption. If the thread is interrupted before or during the wait, the method throws `InterruptedException` and does not grant the lock for that call. Once the lock is acquired, every exit path in `try` goes through `finally` to call `unlock()`.

Do not call `unlock()` if the lock was not acquired. Do not place `unlock()` after a `return` inside the `try` block, as it may then fail to execute. Only the thread currently owning the `ReentrantLock` may unlock it; calling it from the wrong owner throws `IllegalMonitorStateException`.

## Choosing Between lock, lockInterruptibly, and tryLock

`ReentrantLock` provides multiple ways to wait. Choose the API according to the task's policy:

| API | Behavior | When Appropriate |
| --- | --- | --- |
| `lock()` | Waits until the lock is acquired; does not abort waiting solely due to an interrupt | The critical section must execute and interruption is not a stop condition while waiting |
| `lockInterruptibly()` | Waits to acquire the lock but can throw `InterruptedException` | Task must respond to cancellation while waiting for the lock |
| `tryLock()` | Attempts to acquire the lock immediately, returning `false` if unavailable | Can skip, retry, or take another execution path when busy |
| `tryLock(timeout, unit)` | Waits up to the specified duration; interruptible | Must bound the wait time for the lock |

Example of bounding wait time:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

final class TimedInventory {
    private final ReentrantLock lock = new ReentrantLock();
    private int available = 10;

    boolean reserve(int quantity) throws InterruptedException {
        if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
            return false; // Failed to acquire lock within deadline.
        }

        try {
            if (quantity <= 0 || available < quantity) {
                return false;
            }
            available -= quantity;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

Non-blocking `tryLock()` can be useful for optional processing paths. However, repeatedly retrying in a loop without backoff can cause busy-waiting and consume CPU. `tryLock(timeout, unit)` is better suited when a clear deadline is needed.

## Fairness and Reentrancy

By default, `new ReentrantLock()` creates a non-fair lock. When the lock is released, whichever thread the scheduler picks can acquire the lock next; a thread that has waited a long time may be bypassed by another thread. Fair mode can be requested:

```java
ReentrantLock fairLock = new ReentrantLock(true);
```

A fair lock favors the longest-waiting thread in the lock's queue when contention occurs. This can reduce the risk of a thread starving, but typically lowers throughput and does not guarantee OS CPU scheduling order. The zero-argument `tryLock()` can still barge ahead and acquire the lock even if other threads are waiting on a fair lock; if fairness must be respected, consider the timed overload.

`ReentrantLock` is a reentrant lock. The thread currently holding the lock can call `lock()` again without deadlocking itself; the number of locks must be balanced by an equal number of `unlock()` calls. This property is similar to the reentrancy of intrinsic monitors.

## Using Condition to Wait on a Business Condition

`ReentrantLock` can create multiple `Condition`s, allowing groups of threads to wait on different conditions under the same lock. This is more flexible than a monitor having only a single wait set.

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;

final class MessageQueue {
    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Deque<String> messages = new ArrayDeque<>();

    void put(String message) {
        lock.lock();
        try {
            messages.addLast(message);
            notEmpty.signal();
        } finally {
            lock.unlock();
        }
    }

    String take() throws InterruptedException {
        lock.lockInterruptibly();
        try {
            while (messages.isEmpty()) {
                notEmpty.await();
            }
            return messages.removeFirst();
        } finally {
            lock.unlock();
        }
    }
}
```

`await()` must only be called while the thread holds the lock. It temporarily releases the lock while waiting and reacquires the lock before returning or throwing `InterruptedException`. The condition must be checked in a `while` loop, not an `if`, because a thread can wake up due to a spurious wakeup, because another thread changed the state before it reacquired the lock, or because multiple threads were woken up together. After waking and reacquiring the lock, the thread must recheck the condition. `signal()` wakes one waiter; `signalAll()` wakes all waiters on that condition.

With virtual threads, waiting on a `Condition` uses the park mechanism and can allow unmounting from the carrier. Even so, critical sections before and after `await()` must remain short and properly protect shared state.

## ReentrantLock Does Not Replace Shortening Critical Sections

A common design mistake is holding a lock while calling HTTP, querying a database, or waiting on an external resource. `ReentrantLock` can let the virtual thread unmount while waiting on a supported blocking operation, but the lock still belongs to that thread. Other tasks needing the lock will continue to wait.

Prefer capturing needed data in a short locked region, performing I/O outside the lock, and returning to update state if necessary:

```java
CustomerSnapshot snapshot;

lock.lock();
try {
    snapshot = currentCustomer.snapshot();
} finally {
    lock.unlock();
}

RemoteResult result = customerService.fetchDetails(snapshot.id());

lock.lock();
try {
    currentCustomer.apply(result);
} finally {
    lock.unlock();
}
```

This example is only suitable if data can change during I/O and the application has a way to check versions or handle conflicts. You cannot arbitrarily split a critical section if doing so breaks business invariants. Redesign the transaction or use version checks when concurrent updates occur.

## Costs and Risks of Switching from synchronized

`ReentrantLock` brings additional capabilities, but also imposes more responsibility on the code author:

- Must release the lock the exact number of times and on the right thread; forgetting `unlock()` can leave other tasks waiting indefinitely.
- `tryLock()` or `lockInterruptibly()` forces the application to decide explicitly how to handle timeouts and cancellation.
- Fairness can reduce throughput; do not enable it just because it sounds fairer.
- `Condition` requires managing predicates, `await()`, and `signal()` properly; wrong ordering can create missed-signal bugs or infinite waits.
- Inconsistent lock ordering across multiple locks can create deadlocks.
- Switching locks does not solve contention caused by overly long critical sections or algorithms requiring serialization.

`synchronized` has the advantage of automatically releasing the monitor when exiting the block, including on exceptions. For short state-protection regions with no measured pinning and no need for advanced features, keeping `synchronized` is usually easier to read and less error-prone.

## Metrics-Driven Evaluation Workflow on JDK 21

1. **Establish a baseline.** Run a representative workload and record throughput, p95/p99 latency, CPU, concurrent task count, and lock wait time.
2. **Gather pinning evidence.** Use Java Flight Recorder, inspect `jdk.VirtualThreadPinned` events and stack traces to identify where virtual threads are pinned. Distinguish pinning from ordinary lock contention.
3. **Identify the root cause.** Inspect blocking operations inside `synchronized` regions, native calls, lock hold duration, and number of contending threads.
4. **Try a small change.** If interruptible/timed waiting is needed or monitor pinning must be avoided, replace only the relevant region with `ReentrantLock`; preserve invariants and cleanup with `finally`.
5. **Benchmark under identical conditions.** Compare both approaches with the same critical section, task count, data, and load level. JMH can be used for isolated measurement, along with load tests/JFR for end-to-end behavior.
6. **Evaluate trade-offs.** Compare latency, throughput, CPU, pinning counts, wait times, and code complexity. Test both low and high contention cases.
7. **Keep or revert based on results.** Only keep `ReentrantLock` if the measured improvement is meaningful and maintenance cost is acceptable.

Do not use a single microbenchmark to conclude every workload will be faster. Results depend on core count, contention level, critical section duration, fairness, I/O type, and application deployment.

## When Should You Choose ReentrantLock?

| Observed Symptom | Approach to Consider |
| --- | --- |
| JFR shows virtual threads pinned while blocking inside a `synchronized` region | Check whether blocking can be moved outside the lock; if not, benchmark `ReentrantLock` for that specific region |
| Task needs cancellation while waiting for the lock | Consider `lockInterruptibly()` |
| Lock wait must have a deadline | Consider `tryLock(timeout, unit)` and define a clear fallback |
| Need multiple wait condition groups on the same lock | Consider `Condition` |
| Need to keep code simple for a short protection region with no measured issue | Keep `synchronized` |
| Long lock hold duration due to I/O or external work | Shorten the critical section or change the design before swapping lock types |

`ReentrantLock` is a useful tool on JDK 21 when there is evidence of pinning or when lock-waiting control is needed. It allows virtual threads to wait via a park mechanism that can unmount, while offering flexible timeouts, interruption, and conditions. The decision to use it must be based on profiling and benchmarking, because the lock still serializes the protected data region and requires explicit unlock management.
