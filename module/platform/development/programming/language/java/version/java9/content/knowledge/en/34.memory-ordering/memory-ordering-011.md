# Choosing Blocking vs. Busy-Waiting Based on Real Workloads in Java

When a thread must wait for a condition, there are two common strategies:

- **Blocking:** the thread suspends execution until a signal, data, or resource becomes available. The scheduler can allocate the CPU to other threads.
- **Busy-waiting (spinning):** the thread repeatedly checks a condition in a loop. The thread reacts quickly when the condition changes, yet consumes CPU for the entire wait duration.

There is no single best strategy for every workload. Blocking is generally suited to long, indeterminate waits or busy systems. Spinning is only worth considering when wait times are very short and predictable, wakeup latency is critical, and the CPU still has spare cores to run the signaling thread.

Java provides synchronization primitives for blocking and, since Java 9, `Thread.onSpinWait()` as a hint for spin loops. This method does not synchronize data on its own, does not yield the CPU like `yield()`, and does not put a thread into a blocking wait state.

## 1. Two Waiting Strategies

### Blocking

A thread invokes a waiting API. When the condition is not satisfied, the API does not keep running a polling loop in Java code. The thread may be parked or wait on a JVM/OS synchronization mechanism.

Example:

~~~java
BlockingQueue<Job> queue = new ArrayBlockingQueue<>(100);
Job job = queue.take();
~~~

If the queue is empty, `take()` waits until an element arrives or the thread is interrupted. While waiting, the thread does not repeatedly poll the queue.

Advantages:

- Does not burn CPU continuously during long waits.
- Fits indeterminate wait durations or waits depending on I/O, users, network, and other work.
- Lets the scheduler use the CPU for threads that have work to do.
- Often improves overall throughput when the number of waiting threads is large.

Costs:

- Waking a thread incurs latency from the scheduler, runtime, and synchronization mechanism.
- Transitions between runnable and blocked states can incur scheduling and context-switch overhead.
- When events arrive extremely quickly, the cost of parking and unparking may exceed the actual wait duration.

Do not assume every blocking wait necessarily triggers an immediate system call or context switch. Details depend on the JVM, operating system, primitive, and scheduler state.

### Busy-Waiting (Spinning)

A thread repeatedly checks a condition until the condition becomes true:

~~~java
while (!ready) {
    Thread.onSpinWait();
}
~~~

The thread keeps running and consuming CPU inside the loop. When the condition changes, it can detect it on the very next read without waiting for the scheduler to wake it.

Advantages:

- Can reduce latency when wait times are very short.
- Avoids park/unpark overhead if the condition changes almost instantaneously.
- Can fit certain low-level synchronization structures where threads hold the CPU for a very brief duration.

Costs and risks:

- Consumes CPU continuously while performing no useful work.
- Can slow down the producer thread if spinning occupies a CPU core the producer needs.
- When many threads spin, CPU contention increases latency across the whole system.
- Increases power usage, heat, and load in container/VM environments.
- Unsuitable for long waits, I/O waits, or conditions with unpredictable completion times.

Spinning does not make a condition occur sooner. It merely shifts waiting cost from sleep/scheduling time to CPU time.

## 2. What Does Thread.onSpinWait() Do?

Java 9 added:

~~~java
Thread.onSpinWait();
~~~

This is a hint to the runtime and processor that the current thread is inside a spin loop. The JVM can map this hint to an instruction suited to the CPU architecture or optimize for a busy-wait pattern.

Key points to remember:

- The method does not guarantee the thread will yield, sleep, park, or give up the CPU to another thread.
- The method does not establish a happens-before relationship and does not provide memory visibility.
- Calling or not calling the method must not alter the correctness of the algorithm.
- It can be called repeatedly inside a spin loop; if the runtime lacks a suitable optimization, the call may still have no noticeable effect.
- Use it only after choosing a spin strategy; it does not turn a long wait loop into an efficient design.

Example:

~~~java
while (!ready) {
    Thread.onSpinWait();
}
~~~

`onSpinWait()` is a hint. The `ready` condition must still be read using a mechanism with appropriate memory semantics, such as `volatile`, `AtomicBoolean`, or a `VarHandle` access mode.

## 3. Spin Conditions Must Be Safely Published

A spin loop reading a plain field can be optimized in ways that never observe changes from another thread. The following example is unsafe:

~~~java
boolean ready; // plain field shared between two threads

while (!ready) {
    Thread.onSpinWait();
}
~~~

If another thread writes `ready` without a synchronization relationship, the program has a data race. The waiting thread is not guaranteed to see the new value; the compiler may optimize the read under JMM rules.

Use `volatile` for a simple flag:

~~~java
private static volatile boolean ready;

// Producer thread
ready = true;

// Consumer thread
while (!ready) {
    Thread.onSpinWait();
}
~~~

A volatile write synchronizes-with a volatile read observing that value. Writes before the volatile write are published to the reading thread.

You can use `AtomicBoolean`:

~~~java
AtomicBoolean ready = new AtomicBoolean();

while (!ready.get()) {
    Thread.onSpinWait();
}

// Producer thread
ready.set(true);
~~~

Or use `VarHandle` with acquire/release access modes if a low-level memory protocol is needed. Do not choose plain access just because a loop needs to be fast; optimizations violating the JMM are invalid optimizations.

Also distinguish visibility from atomicity. A volatile flag can publish data written before it, but does not make a compound operation like `count++` atomic.

## 4. Commonly Used Blocking APIs

Choose the primitive that directly expresses the condition the thread must wait on.

| Need | Suitable API | Behavior |
|---|---|---|
| Waiting for an element in a queue | `BlockingQueue.take()` | Waits until the queue has an element |
| Waiting for a condition under a lock | `Condition.await()` | Releases lock and waits for signal, then reacquires lock |
| Waiting on a monitor | `Object.wait()` | Releases monitor and waits for `notify`/`notifyAll` or other condition |
| Waiting for a completion signal | `CountDownLatch.await()` | Waits until the latch reaches 0 |
| Waiting for a permit | `Semaphore.acquire()` | Waits until a permit is available |
| Waiting for a task result | `Future.get()` | Waits for result or error |
| Low-level park/unpark | `LockSupport.park()` | Parks thread until unparked, interrupted, or another return |

Blocking APIs typically support interruption. If a method throws `InterruptedException`, decide explicitly whether the caller propagates the exception or restores interrupt status:

~~~java
try {
    queue.take();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Do not swallow interrupts and keep waiting indefinitely. Interrupts are commonly used to ask workers to stop or cancel work.

### Condition Waits Must Check in a Loop

With `Object.wait()` or `Condition.await()`, always recheck the condition inside a loop:

~~~java
synchronized (lock) {
    while (!ready) {
        lock.wait();
    }
    usePublishedValue();
}
~~~

`wait()` can return due to spurious wakeups, notifications intended for multiple waiters, or a signal that does not make the desired condition true. The loop ensures the thread proceeds only when the predicate truly holds.

With `Condition`:

~~~java
lock.lock();
try {
    while (!ready) {
        condition.await();
    }
    usePublishedValue();
} finally {
    lock.unlock();
}
~~~

A thread calling `await()` releases the lock while waiting and reacquires it before the method returns. The signaling side must update the predicate under the same lock and then call `signal()` or `signalAll()`.

### Do Not Use sleep or yield as a Synchronization Mechanism

- `Thread.sleep()` suspends the thread for a duration; it does not release held monitors and creates no happens-before relationship with other threads.
- `Thread.yield()` is only a hint to the scheduler. The scheduler may ignore this hint.
- Polling with `sleep()` can increase latency because the thread only rechecks after the sleep interval; polling still requires a proper visibility mechanism.

If an event can be expressed via a queue, latch, semaphore, or condition, use that primitive instead of guessing timings with `sleep`.

## 5. When to Choose Blocking?

Prefer blocking when:

- Wait durations can be long or unpredictable.
- Waiting threads outnumber signaling threads.
- The application has many threads waiting simultaneously.
- The CPU is already busy or cores must be reserved for producers, request handlers, and useful work.
- Waiting on I/O, data from a queue, task results, or user input.
- Saving CPU, power, and overall throughput matters more than a few microseconds of wakeup latency.

Producer-consumer example:

~~~java
BlockingQueue<Task> tasks = new ArrayBlockingQueue<>(256);

// Worker
while (!Thread.currentThread().isInterrupted()) {
    Task task = tasks.take();
    process(task);
}

// Producer
tasks.put(nextTask);
~~~

The queue coordinates waiting when empty and backpressure when full. The producer can block at `put()` when the queue reaches capacity, preventing submission rate from outpacing consumption indefinitely.

For I/O, generally use appropriate blocking APIs or asynchronous APIs. Do not spin continuously waiting on sockets, files, or network responses: wait times can be orders of magnitude longer than CPU cycles.

## 6. When to Consider Busy-Waiting?

Spinning is only worth considering when most of the following hold:

- Wait times are usually very short with a measurable distribution.
- Wakeup latency matters more than CPU cost.
- The producer thread can run concurrently on a different core.
- The number of spinning threads is small and bounded.
- The condition is read via `volatile`, atomic, or `VarHandle` with proper memory ordering.
- The spin loop has a clear exit path, including interrupt or timeout if needed.
- Benchmarks on production-like hardware and load demonstrate real benefit.

Example of a readiness flag for a very short operation:

~~~java
private static volatile boolean ready;

static void awaitReady() {
    while (!ready) {
        if (Thread.currentThread().isInterrupted()) {
            return;
        }
        Thread.onSpinWait();
    }
}
~~~

If the wait lasts longer than expected, the spin loop continues consuming CPU. `onSpinWait()` itself does not automatically switch to blocking.

Do not use spinning merely to avoid `synchronized`. Modern locks have internal optimizations; hand-written spin locks can be unfair, cause starvation, and make cancellation hard to handle.

## 7. Busy-Waiting, Blocking, and Hybrid Strategies

In some very latency-sensitive workloads, you can spin briefly and then fall back to blocking. The idea:

1. Check the condition a bounded number of times.
2. If the condition is already true, proceed immediately.
3. If still false, register to wait using an appropriate primitive.
4. After waking up, recheck the condition in a loop.

A hybrid strategy helps only if most events arrive during the short spin window and the rest are handled safely by blocking. It is more complex because you must avoid races between the final check and registering to wait.

Do not combine spinning and parking using an unsynchronized protocol. JDK synchronizers already handle these races. If a low-level hybrid algorithm is required, build on primitives with clear contracts and dedicated concurrency tests.

### Bounded Spin

If writing a spin loop yourself, set an explicit bound:

~~~java
for (int attempt = 0; attempt < MAX_SPINS; attempt++) {
    if (ready) {
        return;
    }
    Thread.onSpinWait();
}

// After the limit, transition to a synchronized waiting mechanism.
awaitWithCondition();
~~~

This is only a sketch: `awaitWithCondition()` must coordinate properly with the producer so no signal is missed between the last check and the start of waiting. That synchronization cannot be replaced by an arbitrary `sleep` call.

## 8. Impact of CPU Load and Core Count

The same spin loop can perform well on an idle machine yet poorly when CPUs are saturated.

### CPU Has Spare Cores

If the consumer spins on one core while the producer runs on another core, the producer can update the condition without losing CPU time to the consumer. In that case, a short spin can reduce observed latency.

### Single-Core or Oversubscribed CPU

If the spinning consumer hogs the CPU, the producer may not get scheduled promptly enough to update the condition. The consumer burns CPU while delaying the very event it is waiting for.

In containers, allocated CPU quota may be lower than the host machine's logical processor count. In VMs, CPU time may be shared with other workloads. Do not rely on the physical core count visible outside the deployment environment.

### Multiple Consumers Spinning Together

Multiple spin loops put pressure on cache coherence and the memory subsystem. If all read a frequently written variable, cache-line transfers can slow down both producer and consumers.

Measure CPU utilization, throughput, and latency together; looking only at one thread's response time can hide system-wide cost.

## 9. Fairness, Starvation, and Cancellation

Spinning does not provide fairness on its own. High-priority threads or threads given more CPU by the scheduler can keep running while the signaling thread is delayed. A spin loop without a timeout can also run forever if the producer fails or the event never arrives.

For every waiting mechanism, specify:

- Which condition ends the wait.
- Whether there is a deadline or timeout.
- Whether the thread can be interrupted or cancelled.
- How waiters are released if the producer terminates without signaling.
- Whether any lock or resource needed by the producer is held while waiting.

With blocking APIs, handle `InterruptedException` properly. With spinning, check `Thread.currentThread().isInterrupted()` or a cancellation flag with proper visibility yourself. `Thread.onSpinWait()` does not check for interrupts on the application's behalf.

Do not spin while holding a lock that the signaling thread needs to acquire. That is an easy way to cause deadlock or starvation.

## 10. Measure Before Choosing

Do not pick a strategy based on a single trial run. Compare using benchmarks representative of actual workloads:

- **Wait duration:** distribution of time from wait start until the condition holds.
- **Latency:** especially p95, p99, and tail latency.
- **CPU utilization:** CPU time consumed while waiting.
- **Throughput:** work items completed per second.
- **Context switches and scheduling delay:** cost of waking up and waiting to run.
- **Power/thermal:** important on dense servers, laptops, and embedded devices.
- **Contention:** number of threads simultaneously waiting or updating the condition.

Use JMH or a controlled benchmark harness for microbenchmarks; then validate in an integration environment with realistic load, CPU quotas, and subscriber/thread counts. Avoid drawing conclusions from benchmarks measuring a single thread on an idle machine.

## 11. Runnable Java Example: BlockingQueue and Volatile Spin

The program below illustrates two independent waiting styles:

- A consumer uses `BlockingQueue.take()` to wait for a job.
- Another consumer spins on a volatile flag; the producer publishes `payload` before setting the flag. `Thread.onSpinWait()` is only a hint for the spin loop.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class WaitStrategyExample {
    private static volatile boolean ready;
    private static int payload;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(1);

        Thread blockingConsumer = new Thread(() -> {
            try {
                System.out.println("blocking received=" + queue.take());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        blockingConsumer.start();
        queue.put("job");
        blockingConsumer.join();

        Thread spinningConsumer = new Thread(() -> {
            while (!ready) {
                if (Thread.currentThread().isInterrupted()) {
                    return;
                }
                Thread.onSpinWait();
            }
            System.out.println("spin received=" + payload);
        });

        Thread producer = new Thread(() -> {
            payload = 42;
            ready = true;
        });

        spinningConsumer.start();
        producer.start();

        producer.join();
        spinningConsumer.join();
    }
}
~~~

Save in `WaitStrategyExample.java`, compile, and run with Java 17 or later:

~~~shell
javac --release 17 -Xlint:all WaitStrategyExample.java
java WaitStrategyExample
~~~

Exact stdout output:

~~~text
blocking received=job
spin received=42
~~~

Explanation:

1. The first consumer calls `take()`. If the queue is empty, it blocks until the producer puts a job into the queue.
2. The second consumer repeatedly reads the volatile `ready`. While the flag is false, `onSpinWait()` hints to the runtime/CPU to optimize the spin loop.
3. The producer writes `payload` first and then writes volatile `ready = true`.
4. When the consumer reads `true`, the volatile write/read establishes a synchronizes-with relationship. Thus, it sees `payload` equal to `42` even though `payload` is an ordinary field.
5. `join()` makes `main` wait for both threads to terminate before the program exits.

This example demonstrates correctness and API syntax; it does not prove that spinning is faster than blocking. Comparing performance requires separate benchmarks with appropriate wait durations, CPU loads, and hardware.

## 12. Common Pitfalls

- **Spinning on a plain shared field:** creates a data race and does not guarantee seeing updates; use `volatile`, atomics, or `VarHandle`.
- **Thinking `onSpinWait` yields the CPU:** it is only a hint, not `yield`, `sleep`, or `park`.
- **Spinning for indeterminate wait times:** CPU may be wasted over long periods.
- **Using `sleep` to replace signals:** `sleep` adds polling latency and creates no happens-before relationship.
- **Using `yield` to wait for a condition:** the scheduler may ignore `yield`; there is no guarantee the waiter will wake promptly.
- **Holding a lock while spinning:** can prevent the producer from acquiring the lock to update the condition.
- **Forgetting interrupts or timeouts:** spin loops can run forever when the event never arrives.
- **Assuming `volatile` makes compound operations atomic:** `volatile` guarantees visibility/ordering, not automatic atomicity for `count++`.
- **Spinning on a saturated CPU:** consumers can contend for CPU with producers and slow both down.
- **Adding more spinning threads to reduce latency:** oversubscription can increase contention, scheduling delay, and tail latency.
- **Using a tiny benchmark for production conclusions:** measure on production-like loads, CPU quotas, and hardware.
- **Hand-rolling a hybrid wait without a protocol:** can miss signals between checking the condition and registering to block; use JDK primitives or fully prove the algorithm.

## 13. Official References

- [Thread — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): `onSpinWait`, `sleep`, `yield`, `interrupt`, `start`, and `join`.
- [BlockingQueue — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/BlockingQueue.html): blocking wait operations and memory consistency effects.
- [LockSupport — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): `park`/`unpark` and notes on spurious returns.
- [JEP 285: Spin-Wait Hints](https://openjdk.org/jeps/285): goals and design of `Thread.onSpinWait` in Java 9.
- [Java Language Specification — Chapter 17](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html): Java Memory Model, `volatile`, and happens-before.