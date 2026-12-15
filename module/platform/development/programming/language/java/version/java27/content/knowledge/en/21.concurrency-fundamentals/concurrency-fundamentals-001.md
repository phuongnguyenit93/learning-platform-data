# Threads, Tasks, Thread States, and Thread Safety in Java 27

**Concurrency** allows a program to have multiple pieces of work making progress over the same period of time. Java supports this model with `Thread`, **task** abstractions such as `Runnable`/`Callable`, and coordination APIs in `java.util.concurrent`. The difficulty is not only running multiple tasks: when they access shared data together, the program must control **thread safety**, cross-thread visibility, execution ordering, and task cancellation.

In Java 27, both **platform threads** and **virtual threads** are official Java SE APIs. This article uses knowledge that applies today, including virtual threads (stable since Java 21), `ExecutorService` closeable with `try-with-resources`, `AtomicInteger`, `synchronized`, `volatile`, and the Java Memory Model. No preview flags need to be enabled to run the valid examples presented.

## 1. How do concurrency, parallelism, thread, and task differ?

| Term | Meaning | Key Point to Remember |
| --- | --- | --- |
| **Concurrency** | Multiple tasks making interleaved progress over time | Does not require multiple tasks to execute at the exact same instant |
| **Parallelism** | Two or more pieces of work actually running simultaneously on multiple processing resources | Depends on CPU, core count, runtime, and scheduling |
| **Thread** | An execution flow with its own call stack and running state; a `java.lang.Thread` object | Can be a **platform** or **virtual** thread |
| **Task** | Describes a unit of work, such as a `Runnable` lambda or `Callable<Result>` | A task does not necessarily correspond one-to-one with a long-lived thread |
| **Executor** | A component that accepts and schedules tasks | Helps separate business logic from thread management |
| **Thread safety** | The property of ensuring correct behavior when multiple threads use a type concurrently according to its contract | Does not mean "faster speed" or "never blocking" |

For example, an application receiving 500 HTTP requests may have 500 **tasks** waiting on I/O while very few threads are actively occupying CPU at any single moment. Conversely, processing 8 independent parts of a CPU-heavy computation can run in **parallel** when enough processor cores are available.

**Design principle:** first determine *which work can be independent*, *which data is shared*, and *who is responsible for awaiting/canceling/reclaiming resources*, and only then choose an appropriate thread or executor.

## 2. Creating and running threads in Java 27

`Thread` represents a flow of execution. Calling `start()` on an unstarted thread schedules that thread to execute its task. You cannot call `start()` twice on the same `Thread`.

### 2.1. Platform thread

A platform thread is typically bound to an operating system thread for its active lifetime. For long-running tasks or systems with moderate thread scale requirements, platform threads remain a valid choice.

```java
// File: PlatformThreadDemo.java
public class PlatformThreadDemo {
    public static void main(String[] args) throws InterruptedException {
        Runnable task = () -> System.out.println(
                "Task running on " + Thread.currentThread().getName());

        Thread worker = Thread.ofPlatform()
                .name("report-worker")
                .unstarted(task);

        System.out.println("Before start: " + worker.getState()); // NEW

        worker.start();
        worker.join(); // Wait for worker to finish

        System.out.println("After join: " + worker.getState()); // TERMINATED
    }
}
```

Explanation:

1. `Runnable` describes the work via its `run()` method.
2. `Thread.ofPlatform().unstarted(task)` creates an **unstarted** thread, so its initial state is `NEW`.
3. `worker.start()` requests asynchronous execution, which can run concurrently with the main thread.
4. `worker.join()` causes the main thread to **wait for worker to finish**; when `join()` returns normally, worker is in `TERMINATED`.
5. There is no print ordering guarantee between two threads except at synchronized points. Here, `join()` simply ensures the "After join" line is printed after the worker completes.

**Do not confuse `run()` with `start()`.** Calling `task.run()` only executes the method on the calling thread; it **does not create a new thread**. For a `Thread` already attached to a task, you should also not call `worker.run()` expecting a new thread to be spawned. In particular, Java SE 27 specifies that calling `run()` directly on a **virtual thread** does not execute that virtual thread's task; always use `start()` or the builder's `start(task)`.

### 2.2. Virtual thread — lightweight threads for many I/O-waiting tasks

Virtual threads are `Thread` instances scheduled by the Java runtime onto a pool of platform threads called *carriers*. When a virtual thread performs a waiting operation supported by the runtime, it can usually **yield its carrier** to other work.

```java
// File: VirtualThreadDemo.java
public class VirtualThreadDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread task = Thread.ofVirtual()
                .name("io-request")
                .start(() -> {
                    System.out.println(
                            "Virtual = " + Thread.currentThread().isVirtual());
                    try {
                        Thread.sleep(50);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                });

        task.join();
    }
}
```

Besides the builder, you can use `Thread.startVirtualThread(runnable)` or `Executors.newVirtualThreadPerTaskExecutor()`. Virtual threads have been a stable feature since **Java 21**, so `--enable-preview` is not needed in Java 27.

| Characteristic | Platform thread | Virtual thread |
| --- | --- | --- |
| Scheduling | Primarily by the operating system | Java runtime schedules over carrier threads |
| Resource cost | Usually higher, backed by an OS thread | Lighter; suited for many waiting tasks |
| Workloads to consider | CPU tasks, traditional thread management, specialized tasks | Many requests/tasks waiting on blocking I/O |
| Is a `Thread`? | Yes | Yes |
| Same thread-safety requirements for shared data? | Yes | **Yes** |
| `isDaemon()` | Depends on the platform thread's configuration | Virtual threads are always daemon threads |
| Guarantees faster code on a single CPU? | No | **No**; the goal is scaling throughput while waiting |

Virtual threads do not automatically make CPU computations faster and **do not make an application with unsynchronized shared data safe**. By default, virtual threads do not keep the JVM alive once all non-daemon threads have terminated; wait for or manage task lifecycles explicitly.

**Java 27 and pinning:** some guides written for JDK versions prior to Java 24 advised replacing all `synchronized` blocks because virtual threads could become *pinned* while waiting inside a monitor. This changed with **JEP 491 (JDK 24)**: `synchronized` no longer causes pinning in the old way by default. Executing `native` code or foreign functions can still pin a virtual thread and affect scalability. Rely on the documentation and diagnostic tools of the JDK you are using, and do **not** replace `synchronized` with another lock type solely because of outdated advice.

### 2.3. Do not pool virtual threads

With virtual threads, the recommended model is **one virtual thread per task**, not a fixed pool of virtual threads. If at most 20 connections to an API/DB are allowed, limit the number of concurrent operations using the resource via a `Semaphore`, connection pool, or appropriate backpressure policy, rather than pooling virtual threads to simulate a resource limit.

With platform threads, a thread pool still makes sense to control OS thread overhead and the number of concurrently running tasks. This distinction is critical when choosing an `ExecutorService`.

## 3. Runnable, Callable, and ExecutorService: separating work from threads

`Runnable` and `Callable<V>` both represent work, not a specific thread:

| Interface | Method | Result | Checked exception |
| --- | --- | --- | --- |
| `Runnable` | `void run()` | Returns no value | `run()` does not declare `throws` for checked exceptions |
| `Callable<V>` | `V call() throws Exception` | Returns a result of type `V` | May throw checked exceptions |
| `Future<V>` | `get()`, `cancel(...)`, `isDone()` | Represents the result of a submitted task | `get()` may wait and throw `ExecutionException`/`InterruptedException` |

An `ExecutorService` accepts tasks and is responsible for executing them. Depending on the implementation, it may use a pool of platform threads or create a new virtual thread for each task.

### 3.1. Example of two concurrent tasks returning results

```java
// File: ExecutorTasksDemo.java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ExecutorTasksDemo {
    static int slowSquare(int input) throws InterruptedException {
        Thread.sleep(30); // Simulate an I/O-waiting operation
        return input * input;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Future<Integer> a = executor.submit(() -> slowSquare(3));
            Future<Integer> b = executor.submit(() -> slowSquare(4));

            int total = a.get() + b.get();
            System.out.println(total); // 25
        }
    }
}
```

In this example:

- Two `Callable<Integer>` tasks are submitted to the executor. Each task gets its own virtual thread per the contract of `newVirtualThreadPerTaskExecutor()`.
- `submit` returns a `Future<Integer>`. `Future.get()` waits for the result and propagates any errors appropriately to the caller.
- `try-with-resources` closes the executor when exiting the block. `ExecutorService.close()` initiates shutdown and **waits for tasks to complete** per its contract, rather than abandoning tasks after `main` exits.
- `slowSquare` only simulates latency; actual completion time and execution order are non-deterministic.

`synchronized` is not needed for these two tasks because each task uses its own input data and returns an independent result; the main thread only sums the results **after `get()`**.

### 3.2. Choosing an executor for your needs

| Need | Typically Suitable API |
| --- | --- |
| Independent tasks with many I/O-waiting operations | `Executors.newVirtualThreadPerTaskExecutor()` |
| Limiting the number of platform threads executing concurrently | `Executors.newFixedThreadPool(n)` |
| Running scheduled or periodic work | `ScheduledExecutorService` |
| Small fork/join-style tasks, primarily CPU-bound | `ForkJoinPool` or an executor designed for CPU workloads |
| Custom tuning of queues, rejection, and load limits | `ThreadPoolExecutor` or a specific backpressure architecture |

Do not use `Executors.newCachedThreadPool()` by default for unbounded traffic: the number of platform threads can surge rapidly under bursty load. `newFixedThreadPool(n)` bounds the **worker threads**, but this factory uses an unbounded queue; it **does not solve backpressure on its own**. Production designs require bounding queued tasks, timeouts, metrics, and overload-handling strategies.

### 3.3. Exceptions in tasks

When using `submit(Callable)` or `submit(Runnable)`, errors from the task are delivered through `Future.get()` as an `ExecutionException` (with the root cause in `getCause()`). If you do not call `get()` or otherwise observe the result, errors can go unnoticed.

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Integer> result = executor.submit(() -> {
        throw new IllegalArgumentException("bad input");
    });

    try {
        result.get();
    } catch (java.util.concurrent.ExecutionException e) {
        System.out.println(e.getCause().getMessage()); // bad input
    }
}
```

The snippet above is an example fragment that must be placed inside a method declaring `throws InterruptedException` (or handling it accordingly). `execute(Runnable)` and `submit(...)` have different error-reporting mechanisms; set up error logging/observability for each model rather than expecting every exception to surface automatically on the main thread.

## 4. Lifecycle and the six Thread.State values

`Thread.State` in Java SE 27 has exactly **six states**:

| State | Meaning | Example |
| --- | --- | --- |
| `NEW` | Thread has been created, but `start()` has not yet been called | `Thread.ofPlatform().unstarted(task)` |
| `RUNNABLE` | Thread is eligible to run or is currently executing in the JVM | After `start()`, when not blocked waiting in any of the other Java states |
| `BLOCKED` | Waiting to acquire a monitor lock to enter `synchronized` | Another thread holds the same monitor |
| `WAITING` | Waiting indefinitely for another event | `join()` without timeout, `Object.wait()`, `LockSupport.park()` |
| `TIMED_WAITING` | Waiting up to a specified amount of time | `Thread.sleep(...)`, `join(timeout)`, `Object.wait(timeout)` |
| `TERMINATED` | Execution method finished normally or abnormally | Task has finished running and the thread has exited |

The diagram illustrates **common branches**, not every internal state transition:

```text
NEW --start()--> RUNNABLE --------------------> TERMINATED
                  │    ▲
                  │    │ monitor available / wakeup
                  ├--> BLOCKED       (waiting for monitor)
                  ├--> WAITING       (join, wait, park)
                  └--> TIMED_WAITING (sleep, timed join/wait)
```

Things not to misunderstand:

1. `RUNNABLE` **does not guarantee CPU usage at the exact moment `getState()` is called**. The thread may be queued by the scheduler or waiting on an OS resource.
2. `BLOCKED` is not a general name for all types of I/O blocking. This state is specifically for waiting on a **monitor lock**.
3. `getState()` is an **instantaneous snapshot**, documented as designed for monitoring, **not** for writing synchronization algorithms based on polling state.
4. `WAITING` and `TIMED_WAITING` only describe the Java waiting category; they do not provide a fairness ordering among threads.
5. With virtual threads, states are still described by `Thread.State`. Do not infer that each virtual thread occupies its own OS thread or that every state change must correspond one-to-one with an OS state change.

### 4.1. Observing states deterministically

Only the two checkpoints before `start()` and after `join()` have simple, predictable output:

```java
// File: ThreadStateDemo.java
public class ThreadStateDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofPlatform().unstarted(
            () -> System.out.println("Working"));

        System.out.println(worker.getState()); // NEW
        worker.start();
        worker.join();
        System.out.println(worker.getState()); // TERMINATED
    }
}
```

If you observe `getState()` immediately after `start()`, you may see different states depending on execution scheduling. Do not use `Thread.sleep(100)` to "force" another thread into `BLOCKED`/`WAITING`: waiting time is **not** a reliable synchronization mechanism.

### 4.2. A thread cannot be restarted after TERMINATED

```java
Thread task = Thread.ofPlatform().unstarted(() -> {});
task.start();
task.join();

// task.start(); // IllegalThreadStateException
```

If you want to run the same logic multiple times, create a new task and resubmit it through an executor, or create a new `Thread` object. Do not make the system depend on restarting a terminated `Thread`.

## 5. Thread safety: why do multi-threaded programs go wrong?

Three core issues when using shared mutable state:

- **Atomicity:** is the operation treated as an indivisible action that cannot be interleaved? For example, `count++` actually consists of a read, an add, and a write.
- **Visibility:** is one thread guaranteed to see a value recently written by another thread? The Java Memory Model does not guarantee free data propagation across ordinary variables without synchronization relationships.
- **Ordering:** the compiler, CPU, and JVM can reorder operations within permitted bounds; multi-threaded logic must rely on valid **happens-before** relationships.

### 5.1. Data race with count++

An unprotected counter:

```java
final class UnsafeCounter {
    int count;

    void increment() {
        count++; // read → add → write; not atomic
    }

    int get() {
        return count;
    }
}
```

Suppose two threads both read `count = 5`, both add to get `6`, and both write it back. After two increments the value ought to be `7`, yet the result can be just `6`. This is a **lost update**, a form of bug caused by a data race.

```text
                Shared value count = 5
Thread A: read 5 ── +1 ── write 6
Thread B:   read 5 ── +1 ── write 6
                                  └── Result 6 instead of 7
```

An incorrect program can still **occasionally** print the right result because threads are scheduled differently across runs. Running an example hundreds of times does not prove an implementation is thread-safe; you must reason from synchronization contracts.

### 5.2. Java Memory Model and happens-before

*Happens-before* describes when write/read effects are guaranteed with respect to visibility and ordering across threads. Key relationships under JLS §17.4.5 and the concurrency APIs:

| Relationship | What Is Guaranteed |
| --- | --- |
| Within one thread | Earlier operations in program order happen-before later operations of that same thread |
| `Thread.start()` | Actions occurring before `start()` happen-before actions in the started thread |
| Successful `Thread.join()` | Actions of the terminated thread happen-before actions after the point another thread detects completion via `join()` |
| `synchronized` monitor | Unlocking a monitor happens-before a subsequent lock on **the same monitor** |
| `volatile` | A write to a volatile variable happens-before a subsequent read of **the same variable** per synchronization rules |
| `Future.get()` | Actions performed by the task happen-before actions following retrieval of the result via `get()` |
| Concurrent queues / collections | Carry memory guarantees documented specifically in each structure's Javadoc |

**Happens-before does not mean "the scheduler is guaranteed to run thread A before thread B".** It describes synchronization relationships between actions. For example, calling `start()` establishes a memory visibility relationship with the task, but the started thread may still have to wait for CPU scheduling. Race conditions cannot be fixed simply by increasing a `sleep` duration.

## 6. First-choice strategy: limit shared mutable state

Before reaching for locks, consider designing data so that contention does not arise:

1. **Immutable objects:** records or objects with immutable components, properly constructed and safely published.
2. **Thread confinement:** each task owns local variables or private collections; it only returns results when done.
3. **Message passing:** exchange items through a data transfer structure with synchronization guarantees, such as `BlockingQueue`.
4. **State ownership:** a single component is responsible for mutating state; other components send requests or read snapshots.

Example with a simple record:

```java
record InvoiceLine(String code, long quantity, long unitPriceCents) {
    long totalCents() {
        return Math.multiplyExact(quantity, unitPriceCents);
    }
}
```

`InvoiceLine` holds only a `String` and immutable primitives. Multiple threads can read the same record after it is safely published without needing dedicated synchronization for reads.

**Note:** a record does not automatically make all data inside it immutable. If a component is a mutable `List<String>`, you can make a defensive copy with `List.copyOf` when constructing the record. For objects containing deeply nested mutable state, verify the immutability of all shared data.

### 6.1. Publishing objects properly

`final` fields have rules supporting safe initialization under JLS §17.5, but that is not a license to hand an incompletely initialized object to another thread. Avoid letting `this` *escape* from a constructor, or starting a background thread inside a constructor that might read fields before invariants are complete.

When you need to share an object after construction, use a publication mechanism with a clear happens-before relationship, such as putting it into a concurrent queue, passing it to a thread before `start()`, or storing it in properly synchronized state.

## 7. Three basic tools for shared state: synchronized, volatile, atomic

### 7.1. synchronized — protecting invariants of a code region

`synchronized` uses a monitor so only one thread holds the lock at a time. When **all operations involving the same state** are protected by the right monitor, it protects both the atomicity of a block of statements and visibility across matching unlock/lock actions.

```java
final class SafeCounter {
    private int count;

    synchronized void increment() {
        count++;
    }

    synchronized int get() {
        return count;
    }
}
```

The two `synchronized` instance methods in the example use **the monitor of the same `SafeCounter` object**. If another method accesses `count` without going through proper monitor/synchronization, the thread-safety contract is broken.

`synchronized` is also useful for multi-field invariants:

```java
final class Wallet {
    private long balanceCents;

    Wallet(long initialBalanceCents) {
        if (initialBalanceCents < 0) {
            throw new IllegalArgumentException("negative balance");
        }
        this.balanceCents = initialBalanceCents;
    }

    synchronized boolean withdraw(long amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (amountCents > balanceCents) {
            return false;
        }

        balanceCents -= amountCents;
        return true;
    }

    synchronized long balanceCents() {
        return balanceCents;
    }
}
```

The balance check and deduction reside in the **same critical section**; splitting them into two separate steps without synchronizing the whole operation would allow two threads to spend the same funds. This covers thread-safety logic; real business logic also requires durable storage/transactions, authentication, and retry handling.

### 7.2. volatile — guaranteeing visibility, not making count++ atomic

`volatile` is generally suitable for a **single status flag** read/written from multiple threads:

```java
final class StopSignal {
    private volatile boolean stopRequested;

    void requestStop() {
        stopRequested = true;
    }

    boolean shouldStop() {
        return stopRequested;
    }
}
```

One thread writing `requestStop()` and another checking `shouldStop()` receive the visibility guarantees of a volatile variable. However, `volatile` **does not turn a read–modify–write sequence into an atomic operation**:

```java
final class NotAnAtomicCounter {
    volatile int value;

    void increment() {
        value++; // STILL susceptible to lost updates
    }
}
```

Do not write a `while (!stop) {}` loop to wait indefinitely in real programs: that is a *busy-wait*, wasting CPU. For blocking tasks, prefer interruption, `BlockingQueue`, `CountDownLatch`, or an appropriate signaling mechanism.

### 7.3. AtomicInteger — atomic increment/update of a single variable

For an independent counter that does not need a lock protecting a multi-field invariant:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    int incrementAndGet() {
        return count.incrementAndGet();
    }

    int get() {
        return count.get();
    }
}
```

`incrementAndGet()` guarantees the increment is atomic. Under heavy write contention and when aiming for aggregate statistics, consider `LongAdder`:

```java
java.util.concurrent.atomic.LongAdder requests =
        new java.util.concurrent.atomic.LongAdder();

requests.increment();
long observed = requests.sum();
```

`LongAdder` targets good performance when many threads update concurrently, but `sum()` is **not an atomic snapshot** if concurrent updates are still occurring. If you must protect an invariant like "this value is exact at the moment of decision," use a mechanism with stronger guarantees.

### 7.4. ReentrantLock — when explicit lock control is needed

`ReentrantLock` adds APIs such as `tryLock()`, `lockInterruptibly()`, and multiple conditions. If used, **always unlock in a `finally` block**:

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    void increment() {
        lock.lock();
        try {
            value++;
        } finally {
            lock.unlock();
        }
    }

    int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Do not use locks just to "make code faster" when there is no need. Use `synchronized` first if it is simple and correct; `ReentrantLock` is useful when advanced control is required.

## 8. Complete example: 4 tasks safely incrementing a counter

The following program uses `ExecutorService`, `AtomicInteger`, and `Future`. Although the increment order among workers is non-deterministic, **the total value after all finish is guaranteed**.

```java
// File: AtomicCounterDemo.java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicCounterDemo {
    public static void main(String[] args) throws Exception {
        final int workers = 4;
        final int incrementsPerWorker = 10_000;
        AtomicInteger count = new AtomicInteger();

        try (ExecutorService executor = Executors.newFixedThreadPool(workers)) {
            List<Future<?>> futures = new ArrayList<>();

            for (int w = 0; w < workers; w++) {
                futures.add(executor.submit(() -> {
                    for (int i = 0; i < incrementsPerWorker; i++) {
                        count.incrementAndGet();
                    }
                }));
            }

            for (Future<?> future : futures) {
                future.get(); // Wait and check for errors from each task
            }
        }

        System.out.println("Total = " + count.get()); // Total = 40000
    }
}
```

If you replace `AtomicInteger` with an `int` wrapped in a mutable holder and use `++` without protection, the result **can be less than 40,000** due to lost updates; occasionally it might still equal 40,000, so never treat "running once and seeing the right answer" as proof of safety.

If the tasks mostly wait on I/O, we can switch the executor to `newVirtualThreadPerTaskExecutor()` **without changing the requirement to protect `count`**: the thread type does not fix a data race.

## 9. Coordinating tasks with concurrent collections and high-level synchronizers

For many classes of problems, high-level concurrency APIs are easier to understand and less error-prone than using `wait()/notify()` directly:

| API | Purpose | Notes |
| --- | --- | --- |
| `BlockingQueue<E>` | Producer–consumer, waiting when empty/full depending on implementation | Use a **bounded** queue if backpressure is needed |
| `ConcurrentHashMap<K,V>` | Map for concurrent access | Use `compute`/`merge` for per-key updates; separate operations do not form a whole-Map transaction |
| `CountDownLatch` | Wait for a number of events to complete | One-shot, cannot be reset |
| `Semaphore` | Limit concurrent operations accessing a scarce resource | Balance `acquire()/release()` properly |
| `CompletableFuture` | Compose async results across stages | Avoid unclear blocking or side effects; manage executors explicitly |
| `Future` | Observe result, await, or cancel a task | `get()` can block and throw exceptions |

### 9.1. BlockingQueue enables coordinated data transfer

```java
// File: QueueHandoffDemo.java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class QueueHandoffDemo {
    public static void main(String[] args) throws Exception {
        BlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

        try (ExecutorService executor =
                Executors.newVirtualThreadPerTaskExecutor()) {

            Future<?> producer = executor.submit(() -> {
                queue.put("ready");
                return null;
            });

            Future<String> consumer = executor.submit(() -> {
                return queue.take();
            });

            producer.get();
            System.out.println(consumer.get()); // ready
        }
    }
}
```

`ArrayBlockingQueue<>(2)` has a maximum capacity of two elements; `put()` can wait when full, and `take()` can wait when empty. These methods carry transfer/visibility guarantees per the `BlockingQueue` contract, so you do not need to add an extra lock to protect the data inside the queue itself.

The demo keeps tasks small. In real systems, you need a policy for **stopping producers/consumers** during long runs, timeouts, and interrupt handling so they do not wait indefinitely.

### 9.2. ConcurrentHashMap: atomic updates per key

```java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> counts = new ConcurrentHashMap<>();

counts.merge("north", 1, Integer::sum);
counts.merge("north", 1, Integer::sum);

System.out.println(counts.get("north")); // 2
```

`merge` performs a single-key update according to the Map's thread-safety contract. However, writing `if (map.get(key) == null) map.put(key, value)` as two separate operations can race when multiple threads update concurrently. `ConcurrentHashMap` does not automatically turn **arbitrary multi-statement sequences** into atomic transactions.

## 10. Proper interruption and task cancellation

`Thread.interrupt()` is a **cooperative request**: it sets the interrupted status or causes certain waiting operations to react with `InterruptedException`. It is **not** a command that forcibly stops a thread immediately.

### 10.1. Runnable example

```java
// File: CooperativeCancellationDemo.java
public class CooperativeCancellationDemo {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = Thread.ofVirtual().start(() -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    System.out.println("Working...");
                    Thread.sleep(1_000);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt(); // Preserve cancellation signal
            } finally {
                System.out.println("Cleanup done");
            }
        });

        Thread.sleep(100);
        worker.interrupt();
        worker.join();
    }
}
```

Output: `Cleanup done` is always printed if the worker executes through `finally`; the `Working...` line may appear a different number of times depending on scheduling. If the interrupt arrives before the worker starts running, `Thread.sleep` may throw immediately. Do not rely on `sleep(100)` as a synchronization mechanism; it merely simulates a program wanting to cancel work.

When methods like `Thread.sleep`, `join`, or `BlockingQueue.take` throw `InterruptedException`, the thread's interrupted status has usually been **cleared** when raising the error. If the current layer does not rethrow `InterruptedException`, you can **restore the flag** with `Thread.currentThread().interrupt()` before exiting or delegating per your cancellation policy. Never swallow the exception and loop infinitely.

### 10.2. Future.cancel(true) does not guarantee forced termination

Given `Future<?> future`:

```java
boolean accepted = future.cancel(true);
```

`cancel(true)` **requests** task cancellation and may interrupt the running thread if the implementation supports it. If the code does not respond to interrupts or is in an uninterruptible section, the task may continue running for some time. `cancel(false)` avoids requesting an interrupt on an already running task while still able to cancel a task that has not started.

Do not use unsafe, deprecated forced-stop APIs such as `Thread.stop()`, `Thread.suspend()`, or `Thread.resume()` to manage new tasks. Build cooperative cancellation, timeouts, and resource cleanup in `finally`/try-with-resources.

### 10.3. Do not use interrupts as business data signals

Interrupts are intended for lifecycle/cancellation. If you want to signal that "a new message arrived," send data through a `BlockingQueue`, `Future`, or an appropriate synchronization signal. Do not use thread state, `sleep`, or interrupts to invent an unverifiable messaging protocol.

## 11. Deadlock, starvation, and why thread safety is more than synchronized

A program can have no obvious data races yet still **make no progress**:

- **Deadlock:** threads wait on locks held by one another, and none can proceed.
- **Starvation:** a thread/task lacks the chance to run or acquire resources for a long time.
- **Livelock:** threads continuously react to each other without completing their goal.
- **Contention:** multiple threads compete for the same resource, reducing throughput.

Example deadlock pattern:

```text
Thread A: holds lock X, waits for Y
Thread B: holds lock Y, waits for X

A ──waits──> Y (held by B)
B ──waits──> X (held by A)
⇒ no progress
```

Design measures:

1. When multiple locks are needed, acquire them in a **consistent global order**.
2. Keep critical sections small; avoid calling network I/O, user callbacks, or potentially long-blocking methods while holding a lock unless necessary.
3. Use timeouts or `tryLock` when the problem requires detecting stalls and exiting cleanly.
4. Avoid nested locks if ownership or message-passing designs can replace them.
5. Observe using thread dumps, queue metrics, and JFR to identify bottlenecks instead of adding arbitrary `sleep` calls.

**Important:** `Thread.sleep` **does not release a held `synchronized` monitor**. `Object.wait` releases the monitor according to specific rules, but must be called while owning the monitor and inside a condition-checking loop. For new Java 27 code, generally prefer abstractions such as `BlockingQueue`/`CountDownLatch` over hand-rolled wait/notify protocols unless genuinely needed.

## 12. Virtual threads do not solve every concurrency problem

Virtual threads increase the ability to handle **many I/O-waiting tasks**, but do not replace core principles:

- **Shared data:** both virtual threads and platform threads require appropriate synchronization/atomics/concurrent collections.
- **Resource limits:** creating many virtual threads does not make DB connections, API quotas, or memory infinite. Use `Semaphore` or application-level limits.
- **CPU-bound:** millions of virtual threads performing heavy CPU calculations do not give the CPU more cores; appropriate parallelization matching processor count is what helps.
- **ThreadLocal:** can exist with virtual threads, but having each virtual thread carry its own state becomes expensive at large scale; consider passing explicit parameters where appropriate.
- **Lifecycle protection:** virtual threads are daemon threads; wait for them with `join` or manage them through an executor/task scope with a clear lifecycle.
- **Native/foreign code:** can cause a virtual thread to pin during certain operations and reduce scalability.
- **Error retrieval:** do not ignore `Future` results or task exceptions.

**Design takeaway:** classify the workload before choosing thread counts; use virtual threads for many blocking I/O tasks, while shared data still requires the same thread-safety contracts as before.

## 13. Testing and observing concurrency bugs

Concurrency bugs can disappear when adding `println` or running a debugger because execution scheduling changes. More reliable approaches:

1. Read and state the **invariant**: for example, "balance is non-negative" or "each transaction is recorded only once."
2. List every read/write path to mutable data and ensure they are protected by the same synchronization strategy.
3. Use `Future.get()`, `join()`, `CountDownLatch`, or queues to coordinate tests; **do not use `sleep` as proof of completion**.
4. When testing multiple tasks, capture exceptions and fail the test if a worker fails; do not merely log them.
5. Create stress tests with many iterations, varying concurrency levels, and diverse inputs; correct results across a few runs do not disprove every race.
6. Benchmark with realistic workload/CPU/I/O profiles; avoid claiming virtual threads will always be faster.
7. Use thread dumps and Java Flight Recorder (JFR) to inspect lock waits, I/O, and bottlenecks; treat states as observational signals, not coordination mechanisms.

### 13.1. getState and threadId in diagnostics

`Thread.getState()` returns a snapshot intended for monitoring. In current Java, `Thread.threadId()` is the proper API to read a thread's identifier; avoid `Thread.getId()` because it has been deprecated since Java 19.

```java
Thread current = Thread.currentThread();
System.out.println(current.threadId());
System.out.println(current.getName());
System.out.println(current.getState());
System.out.println("Virtual = " + current.isVirtual());
```

Do not use `threadId`, thread names, or `getState()` as synchronization keys or to decide "the task is surely finished." Use `join`, `Future`, or a completion signal that carries a happens-before relationship.

## 14. Common mistakes table in Java 27

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Calling `run()`, but work does not run concurrently | `run` does not substitute for `start` | Use `start`/builder `start`/executor |
| `IllegalThreadStateException` when calling `start()` | A Thread can only be started once | Create a new Thread or submit a new task |
| Seeing `RUNNABLE`, yet no CPU usage observed | RUNNABLE does not guarantee active CPU execution at that instant | Interpret `Thread.State` as a JVM snapshot |
| `count++` result is lower than expected | Lost updates from non-atomic read–modify–write | Use `AtomicInteger`, `synchronized`, or a lock |
| Putting `volatile` on a counter still loses increments | Volatile solves visibility, not compound atomicity | Use atomic updates |
| Locking one method while another reads/writes directly | Inconsistent state protection | Use the same monitor/lock or an immutable design |
| Using `Thread.sleep(...)` to wait for a task to finish | Sleep only delays the caller | Use `join()` or `Future.get()` |
| `Future.get()` hangs for a very long time | Task waiting on I/O/lock or lifecycle bug | Use timeouts, cancellation, metrics, and inspect thread dumps |
| Canceled task keeps running | Interrupt is a cooperative signal | Handle InterruptedException, check the flag, clean up |
| `catch (InterruptedException e) {}` | Swallowing the interrupt signal | Propagate or restore `Thread.currentThread().interrupt()` |
| Many virtual threads, yet DB still bottlenecks | External non-CPU resource limits still apply | Limit concurrent connections/tasks with a Semaphore and connection pool |
| Virtual-thread code blindly replaces all `synchronized` | Relying on pre-JDK 24 pinning guidance | Follow Java 27/JEP 491 guidance; optimize only with observed data |
| Map is ConcurrentHashMap, yet multi-step logic still races | Individual thread-safe operations do not make a sequence atomic | Use `compute/merge` or enforce transaction/invariant control |
| App exits before virtual task prints its result | Virtual threads are daemon; no wait for completion | `join` or manage ExecutorService with try-with-resources |
| Exception from a `submit`-ted task is unseen | Future result was ignored | Call `get`/attach logging and error handling |
| Deadlock from acquiring locks in reverse order | Each thread holds a lock and waits for the other's | Establish lock ordering, avoid nested locks, design timeouts |

## 15. Production readiness checklist for concurrent code

- **Define tasks and owners:** who creates, who awaits completion, who cancels, and who releases resources?
- **Match thread type to workload:** platform pool for bounded-worker workloads; virtual per task for many I/O-waiting operations.
- **Do not confuse threads with tasks:** prefer declaring `Runnable`/`Callable` and an appropriate executor over manually managing thousands of `Thread` objects.
- **Understand the six states:** `NEW`, `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING`, `TERMINATED`; do not use `getState()` as a synchronization condition.
- **Isolate data first:** use immutable records, local variables, or message passing whenever possible.
- **Protect all shared mutable state:** verify atomicity, visibility, ordering, and happens-before relationships.
- **Pick the right tool:** `volatile` for simple flags; atomics for single variables; `synchronized`/`ReentrantLock` for invariants; concurrent collections/queues for data transfer.
- **Do not use sleep to await results:** `join()`, `Future.get()`, `BlockingQueue`, and `CountDownLatch` provide explicit contracts.
- **Handle interrupts cooperatively:** never swallow `InterruptedException`; never use forced thread-stopping APIs.
- **Bound load:** queues/capacities/DB connections remain finite even when using virtual threads.
- **Monitor errors and progress:** track exceptions, deadlocks, starvation, CPU, queue length, and blocked time.
- **Test intentionally:** test races, cancellation, timeouts, cleanup, failing tasks, and executor shutdown.
- **Follow current Java 27 documentation:** avoid applying outdated virtual-thread pinning advice or deprecated APIs.

## Official References

- [`Thread` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html) — platform/virtual threads, `start`, `join`, interruption, `threadId`, and lifecycle.
- [`Thread.State` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.State.html) — the six JVM states and their exact meanings.
- [`Runnable` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runnable.html) — resultless task.
- [`Callable<V>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Callable.html) — task with result and checked exceptions.
- [`ExecutorService` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — submit, shutdown/close, `Future`, and memory relationships.
- [`Executors` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — platform/virtual thread executor factories.
- [`Future<V>` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Future.html) — completion, `get()`, cancellation, and error propagation.
- [`AtomicInteger` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — atomic counter updates.
- [`ConcurrentHashMap` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) — concurrent map operations.
- [`CountDownLatch` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html) — completion coordination.
- [JLS Java SE 27 — Chapter 17: Threads and Locks](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-17.html) — Java Memory Model, happens-before, synchronization, and `final` field semantics.
- [Oracle Java SE 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — choosing virtual threads, scheduling, throughput, pinning, and I/O workloads.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444) — standardization of virtual threads in Java 21.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — monitor improvements and virtual-thread pinning changes introduced in JDK 24.
