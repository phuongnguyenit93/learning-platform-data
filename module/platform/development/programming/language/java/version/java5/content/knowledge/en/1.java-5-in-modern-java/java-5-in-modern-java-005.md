# Overview of java.util.concurrent

> **Scope:** This lesson belongs to the **Java 5 in Modern Java** chapter of module `JAVA_VERSION_JAVA5`. Java 5 laid the foundation for high-level concurrent programming via `java.util.concurrent`, `java.util.concurrent.atomic`, and `java.util.concurrent.locks`. The lesson focuses on concepts, APIs, and practices **that remain useful in Java today**; APIs introduced in later versions are explicitly noted when they appear.

## 1. Why Is `java.util.concurrent` Needed?

Applications often have to perform multiple pieces of work that can run concurrently: receiving HTTP requests, calling other services, processing data, writing logs, aggregating results. If developers manually create and coordinate a `Thread` for each piece of work, they must personally handle the entire thread lifecycle, resource limits, result passing, error reporting, and data synchronization.

`java.util.concurrent` provides **building blocks with clear contracts** to solve those problems. Four central questions are:

1. **Who executes the work?** `Executor`, `ExecutorService`, thread pools.
2. **How do we know when work finishes, fails, or is cancelled?** `Callable`, `Future`, timeouts, and cancellation.
3. **How do tasks share or exchange data?** Concurrent collections, `BlockingQueue`, locks, atomic variables.
4. **How do we coordinate and guarantee observing the right data?** Synchronizers and *happens-before* relationships of the Java Memory Model (JMM).

Distinguish three concepts often lumped together:

| Concept | Meaning | Key takeaway |
| --- | --- | --- |
| **Concurrency** | Multiple tasks make interleaved progress, possibly having to wait for each other or for I/O | Does not necessarily run at the exact same instant |
| **Parallelism** | Multiple tasks genuinely run simultaneously across multiple CPU cores | Most useful when work can be split and enough CPU is available |
| **Thread safety** | Concurrent access does not break invariants or cause incorrect results under the designed contract | Having multiple threads can still be wrong due to *data races*, ordering, or locking |

**Foundational principle:** Start from *tasks*, *data ownership*, and *resource limits*. Creating more threads does not automatically create more processing capacity.

## 2. Map of API Groups That Remain Practical

| Group | Representative APIs | Practical role |
| --- | --- | --- |
| **Task execution** | `Executor`, `ExecutorService`, `Executors`, `ThreadPoolExecutor` | Separates submitting tasks from how threads are arranged; controls lifecycle and concurrency level |
| **Asynchronous results** | `Runnable`, `Callable<V>`, `Future<V>`, `FutureTask<V>` | Tracks completion, retrieves results, receives errors, cancels, or sets wait timeouts |
| **Scheduling** | `ScheduledExecutorService`, `ScheduledFuture`, `TimeUnit` | Runs after a delay or runs periodically |
| **Shared collections** | `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `CopyOnWriteArrayList` | Shares data with concurrency guarantees suited to each structure |
| **Exchange and throttling** | `BlockingQueue`, `ArrayBlockingQueue`, `LinkedBlockingQueue` | Connects producer–consumer, waits when needed, sets capacity to create *backpressure* |
| **Task coordination** | `CountDownLatch`, `Semaphore`, `CyclicBarrier` | Waits for a group to finish, limits resources, or meets at a barrier point |
| **State protection** | `Lock`, `ReentrantLock`, `ReadWriteLock`, `Condition` | Protects a sequence of operations requiring consistency, controls waiting and signaling |
| **Atomic variables** | `AtomicInteger`, `AtomicLong`, `AtomicReference` | Safely updates single variables without explicit locks in appropriate cases |

The key ideas above appeared in Java 5 and remain foundational. Modern Java added **`CompletableFuture` (Java 8)** to compose asynchronous steps, **`LongAdder` (Java 8)** for highly contended counters, **`ForkJoinPool` (Java 7)** for divide-and-conquer problems, and **virtual threads (Java 21)** for many I/O-waiting tasks. They add options without diminishing the value of `ExecutorService`, `Future`, `BlockingQueue`, and memory guarantees.

## 3. From `Runnable`/`Callable` to `ExecutorService`/`Future`

### Separating Work Definition from Execution Site

- `Runnable.run()` represents work with no direct return value and no declared checked exceptions.
- `Callable<V>.call()` represents work returning `V` and able to throw checked exceptions.
- `Executor.execute(Runnable)` requests executing a task; this interface **does not return a `Future`**.
- `ExecutorService.submit(...)` returns a `Future` immediately upon accepting the task, **without waiting for the task to finish**.

Typical workflow:

```text
Ứng dụng tạo task
        |
        v
ExecutorService.submit(task) -----> Future<T> trả về ngay
        |                                  |
        v                                  v
Executor bố trí thực thi             get(timeout), cancel(), isDone()
        |
        v
Task chạy, trả kết quả hoặc lỗi --> Future biểu diễn trạng thái hoàn thành
```

`Future.get()` **blocks the calling thread** until a result is ready, the task is cancelled, or it fails; the timeout overload can throw `TimeoutException`. If the task throws an exception, `get()` throws `ExecutionException` and the cause is in `getCause()`. A cancelled task causes `get()` to throw `CancellationException` (unchecked). `Future.cancel(true)` requests an interrupt if the task is running, **without guaranteeing it will stop**; the task must cooperate with interruption.

### Complete Example: Running a Task and Retrieving a Result with Timeout

The following example uses modern Java syntax and runs on **JDK 19+** (`ExecutorService` supports `AutoCloseable` starting in Java 19):

```java
import java.util.concurrent.*;

public class FutureExample {
    public static void main(String[] args) {
        try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
            Future<Integer> future = executor.submit(() -> {
                TimeUnit.MILLISECONDS.sleep(150); // Giả lập chờ I/O
                return 21 * 2;
            });

            try {
                Integer result = future.get(1, TimeUnit.SECONDS);
                System.out.println("Kết quả: " + result);
            } catch (TimeoutException e) {
                future.cancel(true);
                System.err.println("Tác vụ vượt thời gian chờ");
            } catch (InterruptedException e) {
                future.cancel(true);
                Thread.currentThread().interrupt(); // Giữ tín hiệu ngắt
            } catch (ExecutionException e) {
                System.err.println("Tác vụ thất bại: " + e.getCause());
            }
        } // close(): ngừng nhận task và chờ executor kết thúc
    }
}
```

Key points to understand:

- The lambda `() -> ...` is Java 8 syntax; the `Callable`/`Future` design dates back to Java 5.
- `get(1, SECONDS)` sets a **caller wait timeout** and does not automatically cancel the task on expiration; hence the example calls `cancel(true)` explicitly.
- `ExecutorService.close()` may **wait a long time** if tasks do not finish. For service systems, an explicit timeout and shutdown strategy is needed.
- On **Java 5–18**, do not use try-with-resources to close `ExecutorService`; call `shutdown()` in `finally`, and use `awaitTermination(...)`/`shutdownNow()` in a controlled way when waiting or forced cancellation is required.
- When calling `submit(Runnable)` without keeping or reading the `Future`, exceptions thrown inside the task can be missed at the error-observation layer. Establish a policy for handling results and errors.

### Executor Lifecycle Cannot Be Ignored

| Method | Meaning |
| --- | --- |
| `shutdown()` | Stops accepting new work; already-accepted work still gets processed; **does not wait** for completion |
| `awaitTermination(timeout, unit)` | Waits after shutdown has been requested, returns `true` if the executor terminates within the deadline |
| `shutdownNow()` | Attempts to interrupt running tasks and returns tasks that had not started; **does not guarantee** all tasks stop |
| `close()` (Java 19+) | Initiates an orderly shutdown and waits for the executor to terminate |

For code managing a long-lived executor, the common sequence is `shutdown()` → bounded wait → `shutdownNow()` if timed out → preserve interrupt status when the caller is interrupted. Avoid creating a new executor per request without a clear reason; determine which component owns and shuts down the executor.

## 4. Choosing an Execution Strategy by Workload Type

| Need | Sensible choice | Limitations to consider |
| --- | --- | --- |
| CPU computation, many tasks but parallelism must be bounded | Pool of platform threads sized near CPU capacity, measure load to tune | Excess threads cause CPU contention and context switching |
| Background work using long-lived threads, needing a queue and overload policy | `ThreadPoolExecutor` with a **bounded** queue and explicit `RejectedExecutionHandler` | Must decide when queue is full: reject, wait, or throttle input |
| Many network/database waiting tasks on JDK 21+ | `Executors.newVirtualThreadPerTaskExecutor()` | Virtual threads reduce thread cost while waiting, **not** connection limits or external service throughput |
| Repeating work on a relative schedule | `ScheduledExecutorService` | Must handle periodic task errors, stop schedules, and handle time drift |
| Composing multiple dependent steps and transforming results | `CompletableFuture` (Java 8+) or suitable orchestration | Pick explicit executors for CPU-heavy/blocking steps; avoid circular waiting across tasks |

**Important warning about factories:** `Executors.newFixedThreadPool(n)` limits worker count, but uses an **unbounded queue**. Under sustained load, queued work can grow sharply and consume memory. `newCachedThreadPool()` can create a very large number of threads under load spikes. Therefore, do not treat a factory method as the default solution for systems with uncontrolled traffic.

When you need to **limit both concurrency and queued tasks**, you can create a pool with a bounded queue:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.AbortPolicy()
);

// Khi 4 worker bận và 100 chỗ đợi đã đầy,
// lời gọi execute/submit mới có thể ném RejectedExecutionException.
// Thành phần sở hữu executor phải shutdown/close nó khi kết thúc.
```

This is an **illustrative configuration**, not fixed optimal numbers. Measure queue length, wait time, rejection rate, execution duration, and capacity of external dependencies. `CallerRunsPolicy` can slow down the submitter by having it execute the task under overload, but evaluate whether blocking the calling thread is appropriate for the application; after the executor is shut down, this policy does not process new tasks.

### Periodic Tasks: Fixed Rate and Fixed Delay

`ScheduledExecutorService` supports `schedule(...)`, `scheduleAtFixedRate(...)`, and `scheduleWithFixedDelay(...)`:

- **Fixed rate:** attempts to stick to points spaced by one period; if the previous run takes longer than the period, the next run may be delayed. Executions of **the same periodic task** do not overlap in `ScheduledThreadPoolExecutor`.
- **Fixed delay:** waits a fixed interval **after the previous run finishes** before running again.
- A periodic task throwing an unhandled exception can cause subsequent scheduled runs to stop. Log and handle errors, keep the `ScheduledFuture` for cancellation, and shut down the scheduler at the proper time.

These APIs schedule by **relative delay**, not as a cron tool based on time zones and business calendars.

## 5. Sharing Data: Concurrent Collections and Queues

### `ConcurrentHashMap` and Atomic Operations

`ConcurrentHashMap` lets multiple threads read/update a map concurrently without locking the entire map from application code. However, a `get()` → compute → `put()` sequence **does not automatically become an atomic transaction** just because individual calls are thread-safe.

Example counting events by type using `merge` (Java 8+):

```java
ConcurrentHashMap<String, Integer> counts = new ConcurrentHashMap<>();
counts.merge("SUCCESS", 1, Integer::sum); // Cập nhật theo key một cách nguyên tử
```

If many threads contend on the same counter, `LongAdder` (Java 8+) can be used:

```java
ConcurrentHashMap<String, LongAdder> counts = new ConcurrentHashMap<>();
counts.computeIfAbsent("SUCCESS", key -> new LongAdder()).increment();
long approximateNow = counts.get("SUCCESS").sum();
```

`sum()` may observe results while other threads are still updating, so it is **not an atomic snapshot**. Functions passed to `compute*`/`merge` should be short, not recursively update the same map, and avoid I/O or long blocking tasks. `ConcurrentHashMap` does not allow `null` keys/values; iterating over the map during updates does not inherently provide a point-in-time consistent snapshot.

### `BlockingQueue` and Backpressure

`BlockingQueue` decouples producers from consumers. `put()` waits when the queue is full, and `take()` waits when the queue is empty. Setting a bounded capacity helps detect and manage incoming load faster than processing capacity.

```java
BlockingQueue<String> queue = new ArrayBlockingQueue<>(200);

// Trong producer; 'event' là dữ liệu cần đưa vào:
boolean accepted = queue.offer(event, 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Áp dụng chính sách rõ ràng: báo quá tải, retry có giới hạn, v.v.
}

// Trong consumer, ở luồng thực thi khác:
String nextEvent = queue.take(); // Chờ tới khi có phần tử
```

These are **two snippets in two different roles**, not a standalone runnable program to copy and execute directly. You need to add a consumer shutdown mechanism (such as a status flag paired with interruption, or a carefully designed termination signal) and specify what happens to unprocessed items on shutdown.

Other options: `ConcurrentLinkedQueue` provides a non-blocking queue, suitable when separate coordination already exists; `CopyOnWriteArrayList` is useful when **reads are very frequent and writes are very rare** because each write copies the backing storage structure. Do not treat every concurrent collection as a drop-in replacement for all shared-access problems.

## 6. Synchronization: Locks, Atomics, and Coordinators

### When to Use `synchronized`, `Lock`, `Atomic*`?

| Problem | Suitable tool | Notes |
| --- | --- | --- |
| Protecting an invariant spanning **multiple fields/steps** | `synchronized` or `ReentrantLock` | Every related read/write path must follow the same locking rule |
| Needing `tryLock`, timed lock waiting, or multiple wait conditions | `ReentrantLock`, `Condition` | Always `unlock()` in `finally` after successfully acquiring the lock |
| Atomic operations on **a single variable** | `AtomicInteger`, `AtomicLong`, `AtomicReference` | Does not automatically preserve invariants across multiple independent variables |
| Counting events under high contention | `LongAdder` (Java 8+) | Value read during concurrent updates is not a transactional snapshot |
| Many reads, few writes, with actual performance measurement | `ReadWriteLock` | More complex and not always faster than a simple lock |

Example of proper lock lifecycle:

```java
private final ReentrantLock lock = new ReentrantLock();
private int balance;

void deposit(int amount) {
    lock.lock();
    try {
        balance += amount;
    } finally {
        lock.unlock();
    }
}
```

This is a **class-member snippet**, illustrating how to protect state; real code must validate `amount` and protect all other operations on `balance` under the same rule. For simple critical sections, `synchronized` remains readable and correct.

### Synchronizers Solve Different Problems

- **`CountDownLatch(n)`**: one or more threads wait for `n` `countDown()` events; suitable for waiting for a group of tasks to start or complete. A latch is **single-use** and cannot be reset.
- **`Semaphore(k)`**: manages `k` permits; commonly used to limit concurrent calls to an API or active connections. You must `release()` the exact number of permits successfully acquired, typically in `finally`.
- **`CyclicBarrier(n)`**: `n` parties wait together at a barrier point, after which the barrier can be reused for the next round. Fits phased algorithms with a stable participant count.
- **`Condition`**: a wait condition bound to a `Lock`; when checking state predicates, use a `while` loop to re-check after waking up.

Do not use a tool merely because it is "thread-safe". For instance, `Semaphore` limits the number of actively running operations, yet **does not limit requests already queued elsewhere**. To bound memory, you must also bound incoming requests or queues.

## 7. Java Memory Model: Correctness Is Not Just Having Locks

Threads may observe memory writes at different times without proper synchronization relationships. The JMM defines conditions under which a write is guaranteed to be visible to another thread via the **happens-before** relationship. This is a relationship of ordering and data visibility, and **does not** mean two actions necessarily execute back-to-back in real time.

Key guarantees that remain valid:

1. A monitor **unlock** (`synchronized`) happens-before a **subsequent lock** on the same monitor; `Lock.unlock()` and matching `Lock.lock()` carry equivalent synchronization guarantees.
2. A write to a **`volatile`** variable happens-before a subsequent `volatile` read of that same variable; `volatile` provides proper visibility/ordering but **does not** turn `count++` into an atomic operation.
3. Actions before **submitting a task** to an `Executor`/`ExecutorService` happen-before task execution begins; actions inside the task happen-before processing **after `Future.get()` retrieves the result**.
4. Actions before a producer **places an element into a concurrent collection** happen-before actions after a consumer accesses/retrieves that corresponding element.
5. Method pairs such as `Semaphore.release()` → `acquire()` and `CountDownLatch.countDown()` → `await()` establish memory guarantees per their API contracts.

Compare the following two snippets:

```java
// Sai khi nhiều thread cùng chạy mà không có bảo vệ phù hợp:
volatile int count;
void increment() { count++; } // đọc + cộng + ghi là nhiều bước

// Đúng cho một bộ đếm đơn lẻ:
AtomicInteger safeCount = new AtomicInteger();
void incrementSafely() { safeCount.incrementAndGet(); }
```

You cannot declare a local variable `volatile`; the snippet above shows **fields/methods inside a class**. The `volatile` keyword suits certain status flags or references needing safe publication; managing state across multiple fields requires a consistent synchronization protocol or immutable data design.

## 8. Connecting Java 5 Foundations to Modern Java Programming

| Foundation | How to leverage in modern Java |
| --- | --- |
| `ExecutorService` + `Future` (Java 5) | Still the core interface for execution, cancellation, timeouts, and lifecycle; in JDK 19+ usable with `try-with-resources` |
| Concurrent collections and synchronizers (Java 5) | Still essential for building pipelines, load throttling, data sharing, and coordination |
| `Atomic*` (Java 5) | Still suited to single-variable updates; `LongAdder` (Java 8) expands options for heavily contended counters |
| `CompletableFuture` (Java 8) | Used when chaining steps, fan-out/fan-in, error handling, and pipeline result transformations |
| Virtual threads (Java 21) | Uses a low-cost *thread-per-task* model for primarily I/O-bound waiting tasks; still requires timeouts and limits on external services/resources |

**Design decision example:** A service needs to query 500 records from a partner API. On Java 21+, each I/O request can run on a virtual thread created by `newVirtualThreadPerTaskExecutor()`; add `Semaphore(20)` to cap concurrent active API calls at 20 and configure timeouts on the HTTP client. If input arrival rate is unbounded, you must still limit **queued work**. For CPU-heavy tasks, a pool with parallelism suited to resources is usually a better starting point. In both cases, handle per-task errors and release resources on shutdown.

## 9. Design Mistakes to Spot Early

1. **Equating thread-safe with logic-safe:** `ConcurrentHashMap` does not make a read–modify–write sequence atomic; use `merge`, `compute`, locks, or another design matching invariants.
2. **Unbounded queues or request counts:** a fixed pool does not prevent the queue from growing without bound. Design backpressure and work rejection before running out of memory.
3. **Waiting on `Future.get()` without a timeout strategy:** a hung dependency can block the calling thread indefinitely.
4. **Ignoring interrupts:** blocking tasks must handle `InterruptedException`; if you decide to stop handling at the current layer, restore the interrupt flag with `Thread.currentThread().interrupt()` when not rethrowing the exception.
5. **Thinking `cancel(true)` or `shutdownNow()` is a forced-kill command:** both typically only request interruption, so tasks must cooperate.
6. **A task waiting on another task in the same saturated pool:** can cause starvation/deadlock when no free worker remains to run the awaited task.
7. **Forgetting to close executors or schedulers:** background resources and tasks may continue living beyond their intended lifecycle.
8. **Reading `sum()` or iterating a concurrent map as a transactional snapshot:** during concurrent updates, those observations may not reflect a single point in time.
9. **Using virtual threads as a substitute for load limits:** cheaper I/O waiting does not mean databases, external APIs, or memory are infinite.

## 10. Checklist for Applying to a Real Feature

Before implementing a concurrent feature, ask yourself:

- Are tasks **CPU-bound or I/O-bound**? What is actually limiting throughput?
- Who **owns the executor** and is responsible for closing it? What happens when the application stops?
- Are there **limits** on running tasks, queued tasks, connections, and payload sizes?
- How does the caller wait for results? Are **timeouts, cancellation, errors, and retries** defined?
- What data is shared? Is **immutable data, a concurrent collection, an atomic, or a lock** used to preserve which invariants?
- Is there a way to measure **queue length, latency, failures, rejections, and active tasks** to know when the system is overloaded?

### Self-Check Questions

1. Why can `Executors.newFixedThreadPool(8)` still cause memory pressure under continuous load?
2. How do `Future.get(200, MILLISECONDS)` and `future.cancel(true)` solve two different problems?
3. Why is `volatile int requests; requests++;` not a thread-safe counter?
4. When do you need `CountDownLatch`, and when do you need `Semaphore`?
5. With thousands of HTTP calls on Java 21+, what is the benefit of virtual threads, and which resources must still be bounded?

## Authoritative References

- [Javadoc `java.util.concurrent` — Overview and Memory Consistency Properties](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
- [Javadoc `ExecutorService` — Lifecycle, `Future`, shutdown, `close()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Javadoc `Executors` — Factory methods and virtual threads](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html)
- [Javadoc `ThreadPoolExecutor` — Queuing, rejection, and resource limits](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)
- [Javadoc `ConcurrentHashMap` — Atomic updates](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Javadoc `ScheduledExecutorService` — Task scheduling](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html)

**Takeaway:** `java.util.concurrent` is a toolkit for designing **work, coordination, data access, and resource limits**. Mastering these Java 5 contracts helps you use both traditional thread pools and newer modern Java capabilities accurately.
