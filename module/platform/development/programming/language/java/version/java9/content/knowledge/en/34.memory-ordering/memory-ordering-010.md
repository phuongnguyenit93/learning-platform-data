# Thread.onSpinWait Is Only a Hint for Busy-Wait Loops

## Objectives

- Understand `Thread.onSpinWait()` added in Java 9 and the purpose of the hint.
- Distinguish spin-waiting from yielding the CPU or blocking a thread.
- Understand why the hint does not replace `volatile`, atomic variables, or synchronization.
- Write a busy-wait loop with proper exit conditions and visibility under the Java Memory Model.
- Choose between spinning, hybrid waiting, and signaling/blocking APIs.
- Avoid assuming the hint always improves performance or emits a specific instruction.

## 1. What Is Thread.onSpinWait()?

Java 9 added the static method:

~~~java
Thread.onSpinWait();
~~~

This is a **hint to the runtime** that the current thread is inside a busy-wait (or spin-wait) loop. The runtime may use this hint to improve how the loop executes on the current platform.

~~~java
while (!ready) {
    Thread.onSpinWait();
}
~~~

The thread repeatedly checks the `ready` condition. When the condition becomes `true`, the loop terminates.

`onSpinWait()` does not wait for a fixed duration, does not guarantee the thread will be scheduled sooner, does not yield the CPU like `Thread.yield()`, and does not block like `Thread.sleep()`, `Object.wait()`, `LockSupport.park()`, or `CountDownLatch.await()`. The runtime may ignore the hint; the program must still be correct when the method produces no observable effect.

Treat this as an optimization hint for an already properly designed wait loop, not as a synchronization mechanism or standalone waiting API.

## 2. Busy-Wait and the Effect of the Hint

In a spin loop, the thread keeps running and checking the condition repeatedly. It does not transition to a waiting state simply because the condition is unsatisfied, so it can consume CPU for the entire wait duration.

When `Thread.onSpinWait()` is added inside the loop body, the runtime knows the thread is spinning. On some CPUs/runtimes, the hint may be mapped to a pause instruction or similar behavior. The implementation is platform-dependent and is not guaranteed by the Java API.

The hint can help the CPU execute spin loops more efficiently, reduce certain impacts of continuous polling, or improve performance on some architectures. There is no guarantee that it always lowers latency, power consumption, or increases throughput. Measure on realistic workloads and environments.

## 3. The Hint Does Not Provide Memory Visibility

This is the most important point when using this method.

`Thread.onSpinWait()` is not a volatile read/write, a memory fence, or an operation that establishes a happens-before relationship. It does not make one thread see changes made by another thread.

Incorrect example when sharing an ordinary flag between two threads:

~~~java
class State {
    boolean ready;
}

while (!state.ready) {
    Thread.onSpinWait();
}
~~~

If another thread writes `state.ready = true`, the loop above has no mechanism ensuring the waiting thread observes the new value. The compiler/runtime may optimize the read under the Java Memory Model.

Use a state publication mechanism with appropriate semantics, such as `volatile`:

~~~java
class State {
    volatile boolean ready;
}

while (!state.ready) {
    Thread.onSpinWait();
}
~~~

Or `AtomicBoolean`:

~~~java
AtomicBoolean ready = new AtomicBoolean();

while (!ready.get()) {
    Thread.onSpinWait();
}
~~~

Here, volatile read/write or atomic access provides visibility semantics. `onSpinWait()` is merely a hint inside the loop. Do not replace `volatile`/atomic with a plain variable on the grounds that the hint is called; the hint cannot fix a data race.

## 4. Complete Example: One Thread Publishing State

This example uses a `volatile` flag to publish state. `CountDownLatch` only lets the main thread know the worker has reached the start of the wait loop; it does not replace the volatile flag inside the spin loop.

Create the file **OnSpinWaitDemo.java**:

~~~java
import java.util.concurrent.CountDownLatch;

public class OnSpinWaitDemo {

    private static volatile boolean ready;

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch enteringSpin = new CountDownLatch(1);

        Thread worker = new Thread(() -> {
            enteringSpin.countDown();

            while (!ready) {
                Thread.onSpinWait();
            }

            System.out.println("worker observed ready = " + ready);
        }, "spin-worker");

        worker.start();
        enteringSpin.await();

        // Volatile write publishes the state to the worker.
        ready = true;

        worker.join();
        System.out.println("worker finished = " + !worker.isAlive());
    }
}
~~~

Compile and run with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out OnSpinWaitDemo.java
java -cp out OnSpinWaitDemo
~~~

Exact output:

~~~text
worker observed ready = true
worker finished = true
~~~

The output order is stable because the main thread calls `join()` before printing the second line. The value `ready` is shared via `volatile`. The worker may have checked the flag before or after the main thread wrote `true`; in either case, it does not depend on any effect of the hint to observe the new value.

The example compiles with `--release 9`, since `Thread.onSpinWait()` has existed since Java 9.

## 5. Distinguishing onSpinWait from yield, sleep, and park

| API | Behavior |
|---|---|
| `Thread.onSpinWait()` | Hint to the runtime inside a busy-wait loop; does not block |
| `Thread.yield()` | Hint to the scheduler that the thread is willing to yield its turn; scheduler may ignore |
| `Thread.sleep(time)` | Suspends execution for the requested duration, subject to scheduling/timing |
| `LockSupport.park()` | Can put the thread into a parked state until unparked, interrupted, or otherwise woken per API |
| `CountDownLatch.await()` | Waits on a synchronization condition until the latch opens or the thread is interrupted |
| `Object.wait()` | Waits on a monitor and releases the monitor while waiting |

`yield()` is also a hint, but aimed at the scheduler. `onSpinWait()` is aimed at the runtime/processor while a thread is actively spinning. Do not use these two methods interchangeably.

If an event can take significant time or has no clear bound, blocking or signaling APIs are usually better suited than continuous spinning.

## 6. When Can Spin-Waiting Be Appropriate?

Spin-waiting is sometimes useful when:

- Expected wait times are very short and predictable.
- The waiting thread needs low-latency response.
- The cost of transitioning to a blocked state and waking back up exceeds the expected wait duration.
- The number of spinning threads, CPU load, and contention are controlled.
- The condition is checked with `volatile`, atomic, or a valid synchronization mechanism.

Spin-waiting is not the default choice. If a thread waits long, it can occupy cores needed by useful work, increase power/heat, compete for CPU with the thread that makes the condition true, and reduce throughput when many waiters exist. On an oversubscribed system, spinning can worsen latency.

An unbounded spin loop can also prevent an application from shutting down if the condition never changes. Always identify who updates the condition and how to cancel or time out the wait.

## 7. Combining Spinning with Another Waiting Mechanism

If wait duration is uncertain, you can spin for a bounded interval and then switch to another waiting mechanism. An example illustrating bounded polling before using `LockSupport.parkNanos`:

~~~java
int spins = 0;

while (!ready) {
    if (spins++ < 100) {
        Thread.onSpinWait();
    } else {
        LockSupport.parkNanos(100_000L);
    }

    if (Thread.currentThread().isInterrupted()) {
        throw new IllegalStateException("waiting was interrupted");
    }
}
~~~

This is a policy sketch. In real applications:

- `parkNanos` can return early; always recheck the condition.
- It can return due to an interrupt or a previously granted permit.
- A proper wakeup protocol is needed, such as the producer thread calling `LockSupport.unpark(waiter)`.
- Timeouts, cancellation, and interrupt handling must be defined per API contract.
- Spin counts and park durations must be measured, not chosen arbitrarily from a single machine.

When `CountDownLatch`, `Semaphore`, `Condition`, `BlockingQueue`, or higher-level synchronization APIs can be used, prefer mechanisms that directly express the wait condition and signaling. Those APIs are generally easier to maintain than hand-rolled spin loops.

## 8. Spin Loops in Atomic Algorithms

`onSpinWait()` can also appear in loops retrying an atomic update:

~~~java
while (!atomic.compareAndSet(expected, update)) {
    Thread.onSpinWait();
}
~~~

After each failed CAS, the thread retries following a hint. The hint does not make CAS succeed and does not guarantee reduced contention.

Re-check the expected value or recompute `update` if the algorithm requires it. Do not reuse a stale `expected` value indefinitely if the current value can change.

For lock-free algorithms, distinguish:

- **Correctness:** determined by CAS/atomic semantics, invariants, and memory ordering.
- **Progress:** determined by the algorithm and execution schedule.
- **Performance hint:** `onSpinWait()` may affect performance on some platforms, but does not alter correctness.

A CAS loop can still suffer starvation even when calling `onSpinWait()`. Under high contention, consider backoff, retry limits, or switching to an appropriate lock/queue.

## 9. Busy-Wait Loop Design Rules

Before using `Thread.onSpinWait()`, answer:

1. Which condition terminates the loop?
2. Which thread updates the condition?
3. Which mechanism guarantees visibility and ordering?
4. Could the condition never occur?
5. Is there a timeout or cancellation?
6. How many threads can spin simultaneously?
7. How short is the expected wait time?
8. Is there a blocking/signaling API that expresses the problem better?
9. Have CPU usage, latency, and throughput been measured on the target environment?

If you cannot yet answer the questions on exit conditions and memory visibility, do not put a spin loop into production code.

## 10. Common Pitfalls

### Thinking onSpinWait Makes a Thread Wait or Sleep

The method does not block the thread and sets no wait duration. The loop continues checking the condition.

### Thinking onSpinWait Creates a Memory Fence

The method provides neither volatile semantics nor happens-before. Use `volatile`, atomics, or proper synchronization mechanisms.

### Using a Plain Variable as a Flag Across Multiple Threads

The loop may fail to observe updates. Use a variable with appropriate visibility semantics.

### Using Spin for I/O Operations or Long Waits

A thread can burn CPU while waiting on network, disk, user input, or events of indeterminate timing. Use appropriate asynchronous or blocking APIs.

### Assuming the Hint Always Emits a PAUSE Instruction

The runtime and CPU are free to implement or ignore the hint. Do not write logic that depends on a specific instruction.

### Using onSpinWait Instead of yield

The two hints serve different purposes. `yield` targets the scheduler; `onSpinWait` targets the runtime/processor inside a busy-wait loop.

### Forgetting Exit Conditions and Cancellation

An unbounded spin loop can hold the CPU forever. Design timeouts, interrupts, or cancellation flags if required by the problem.

### Believing onSpinWait Always Makes Programs Faster

The effect depends on workload, CPU, runtime, and contention levels. Measure before drawing conclusions.

## 11. Checklist

- [ ] Understood that `Thread.onSpinWait()` is a hint added in Java 9.
- [ ] Placed the method inside a busy-wait loop with a clear condition.
- [ ] Used `volatile`/atomic or synchronization to ensure visibility.
- [ ] Did not rely on the hint as a memory fence or scheduling mechanism.
- [ ] Evaluated wait duration, number of spinning threads, and contention.
- [ ] Included a timeout/cancellation strategy when needed.
- [ ] Considered a latch, condition, queue, park, or blocking API.
- [ ] Measured latency, throughput, and CPU usage on the target environment.
- [ ] Verified behavior when the runtime ignores the hint.
- [ ] Compiled examples with Java 9+.

## 12. References

- [Java SE 17 API: Thread.onSpinWait](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Thread.html#onSpinWait())
- [JEP 285: Spin-Wait Hints](https://openjdk.org/jeps/285)