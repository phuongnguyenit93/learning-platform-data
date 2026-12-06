# Memory Visibility on Thread Start and Join

## 1. The Problem: Passing Data into a Thread and Receiving Results from a Thread

A Java program often creates a thread to handle background work. The calling thread that creates the task needs to **publish input data** to the worker; after the worker finishes, the calling thread needs to **read the result** without encountering errors caused by memory caching or operation reordering.

Example:

```java
final class Calculation extends Thread {
    int result;

    @Override
    public void run() {
        result = 21 * 2;
    }
}

public class JoinVisibilityDemo {
    public static void main(String[] args) throws InterruptedException {
        Calculation worker = new Calculation();

        worker.start();
        worker.join();

        System.out.println(worker.result); // 42
    }
}
```

In the example, `result` does not need to be declared `volatile` or read via `synchronized`, because two memory relationships are guaranteed by the Java Memory Model:

- Operations in the calling thread **before calling `start()`** happen before operations in the newly started thread.
- Operations of the worker **before the thread terminates** happen before another thread **returns successfully from `join()`** on that worker.

These two guarantees are an important part of the Java Memory Model (JMM), existing since Java 5 and still valid in modern Java. They allow passing initial state and retrieving results after the worker completes without relying on assumptions about CPU speed or thread scheduling.

## 2. Happens-before: The Foundational Rule of JMM

**Happens-before** is an ordering relationship between actions in the Java Memory Model. If action A happens-before action B, the memory effects of A are guaranteed to be visible in order at B.

This relationship does not simply mean “A happens earlier on the wall clock”. The JMM defines it using rules such as:

1. **Program order:** within a single thread, actions are ordered according to program order.
2. **Synchronizes-with:** certain synchronization actions create a relationship between threads, for example writing/reading the same volatile variable, unlocking/locking the same monitor, starting a thread, and detecting thread termination.
3. **Transitivity:** if A happens-before B and B happens-before C, then A happens-before C.

Conceptual diagram:

```mermaid
flowchart TD
    A["Hành động A"] -->|"program order / synchronizes-with"| B["Hành động B"]
    B -->|"happens-before"| C["Hành động C"]
    A -. "tính bắc cầu" .-> C
```

The JMM helps determine what a thread is allowed to observe when multiple threads access the same data. When there is a happens-before relationship from a write operation to a read operation, the reading thread has a guarantee of visibility of that write operation.

**Not having happens-before does not mean a read is guaranteed to be wrong**, but a program has no right to rely on happening to run correctly on one machine, one JVM, or one test run. If two threads access the same variable with at least one write operation and there is no appropriate ordering relationship, the program may have a data race.

## 3. Memory Relationship Created by Thread.start()

According to the JMM, **a call to `Thread.start()` happens-before any action in the started thread**.

This creates a very useful data publication point: the creating thread can initialize an object and set fields before `start()`; the worker can read those values when running.

```java
final class JobConfig {
    int batchSize;
    String destination;

    JobConfig(int batchSize, String destination) {
        this.batchSize = batchSize;
        this.destination = destination;
    }
}

public class StartPublicationDemo {
    public static void main(String[] args) {
        final JobConfig config =
                new JobConfig(500, "archive");

        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(config.batchSize);
                System.out.println(config.destination);
            }
        });

        worker.start();
    }
}
```

The main thread creates and sets up `config` before calling `worker.start()`. By program order, those initialization operations precede the start call; by the start relationship, they happen-before the operations in the worker. Therefore, the worker can see `batchSize = 500` and `destination = "archive"` without needing to mark these fields as volatile just to pass initial state.

### 3.1. Relationship Chain

```mermaid
sequenceDiagram
    participant M as Luồng main
    participant W as Worker

    M->>M: config.batchSize = 500
    M->>M: config.destination = "archive"
    M->>W: worker.start()
    Note over M,W: start() happens-before mọi hành động trong worker
    W->>W: đọc batchSize và destination
```

A distinction needs to be made:

- Data written **before** the `start()` call is published to the worker.
- A write operation in main **after** `start()` is not automatically published to the worker by that same start relationship.
- `start()` does not guarantee the worker runs immediately before main continues; it only creates the thread and establishes the memory relationship according to the JMM.

## 4. Fully Initialize Before Calling start: Avoiding this Escape

A design mistake is starting a thread from a constructor when the object has not finished initializing. In that case, the worker might start reading some fields before the constructor finishes setting them.

Example to avoid:

```java
class UnsafeService {
    int port;

    UnsafeService() {
        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(port);
            }
        });

        worker.start();       // this đã thoát ra ngoài
        port = 8080;          // ghi sau start, không được cạnh start công bố
    }
}
```

Here the thread is started before `port` is assigned. The assignment after `start()` is not in the happens-before chain from main to the worker. The worker may read the default value `0`.

A clearer approach is to initialize completely before creating and starting the worker:

```java
class SafeService {
    private final int port;

    SafeService(int port) {
        this.port = port;
    }

    void startWorker() {
        final SafeService service = this;

        Thread worker = new Thread(new Runnable() {
            @Override
            public void run() {
                System.out.println(service.port);
            }
        });

        worker.start();
    }
}
```

The constructor completes before the caller invokes `startWorker()`; the object initialization operations therefore precede `start()` in the calling thread's program order. Organizing it this way avoids publishing `this` while the object's state is still incomplete.

**Practical rule:** create the object, assign all required state, and only then pass the reference to the worker and call `start()`.

## 5. start() Differs from run(): Calling run() Does Not Create a New Thread

`Thread` has a `run()` method, but calling `run()` directly does not start a new thread. It is just a normal method call on the current thread.

```java
Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        System.out.println(Thread.currentThread().getName());
    }
});

worker.run();   // Chạy trên luồng đang gọi, thường là main.
worker.start(); // Khởi động một luồng mới.
```

| Invocation | What happens | JMM start relationship |
|---|---|---|
| `worker.run()` | Method body executes directly on the calling thread | None; no new thread is started |
| `worker.start()` | JVM starts a new thread to execute `run()` | Yes; the start call happens-before actions in the new thread |

If `run()` is called before `start()`, the body has already executed synchronously on the calling thread; this does not replace the data publication relationship created by `start()`. A `Thread` object can only be started once; calling `start()` again after it has already started will throw `IllegalThreadStateException`.

## 6. Memory Relationship Created by join()

`Thread.join()` allows one thread to wait for another thread to terminate. When a thread **returns normally from `join()`** on a terminated thread, all actions of the waited-on thread happen-before subsequent actions in the waiting thread.

This is the mechanism for retrieving results after a worker completes:

```java
final class ReportWorker extends Thread {
    int total;

    @Override
    public void run() {
        total = 100 + 200 + 300;
    }
}

public class JoinResultDemo {
    public static void main(String[] args) throws InterruptedException {
        ReportWorker worker = new ReportWorker();

        worker.start();
        worker.join();

        // Đọc sau khi join trở về bình thường.
        System.out.println(worker.total); // 600
    }
}
```

`total` does not need `volatile` in this example because main only reads after the worker has terminated and main has joined successfully. The happens-before relationship guarantees the worker's write to `total` is visible at the read after join.

### 6.1. Happens-before Chain When Receiving Results

```mermaid
sequenceDiagram
    participant W as Worker
    participant M as Luồng main

    W->>W: total = 600
    W->>W: Hoàn tất run() và kết thúc
    M->>W: worker.join()
    W-->>M: join() trở về bình thường
    Note over W,M: Các hành động trong worker happens-before các hành động sau join
    M->>M: đọc worker.total
```

`join()` does not need to be called immediately after `start()`. The worker may terminate before the main thread calls join; if the thread has already terminated, join returns immediately, and the memory relationship still applies.

## 7. Combining start and join into a Two-Way Data Passing Chain

The two happens-before edges form an easy-to-understand model:

1. Main initializes input.
2. Main calls `start()`.
3. Worker reads input, processes it, and writes output.
4. Worker terminates.
5. Main calls `join()` and waits for return.
6. Main reads output.

```text
Luồng main                           Worker
-----------                          ----------------------
input = 21
start()  --------------------------> đọc input
                                     output = input * 2
join()    <------------------------- kết thúc
đọc output

Quan hệ:
- Ghi input trước start
  happens-before đọc input trong worker.
- Ghi output trong worker
  happens-before đọc output sau join.
```

Complete example:

```java
final class CalculationTask implements Runnable {
    final int input;
    int output;

    CalculationTask(int input) {
        this.input = input;
    }

    @Override
    public void run() {
        output = input * 2;
    }
}

public class StartJoinChain {
    public static void main(String[] args) throws InterruptedException {
        final CalculationTask task = new CalculationTask(21);
        Thread worker = new Thread(task);

        worker.start();
        worker.join();

        System.out.println(task.output); // 42
    }
}
```

This chain is a direct example of **safe publication of input** and **visibility of output results**. It does not require the result variable to be volatile when read only after a successful join.

## 8. Transitivity: Chaining Multiple happens-before Edges

Happens-before is transitive. If:

- A happens-before B.
- B happens-before C.

then A happens-before C.

In the start/join example:

- Writing input before `start()` happens-before the worker reading input.
- The worker writing output before terminating happens-before main returning from `join()`.
- Operations in main after join follow operations before join in program order.

Therefore, main can observe the result that the worker wrote. Similarly, if after join main publishes the result to a third thread via `start()` or another synchronization mechanism, the relationship can continue to be chained across new edges.

Transitivity should not be understood as a global mechanism that makes **every thread in the JVM** automatically see all data. It applies only along the happens-before edges actually established.

## 9. join() Is Not Equivalent to Timeout join()

There are variants:

```java
worker.join();
worker.join(1000);
worker.join(1000, 500000);
```

- `join()` waits indefinitely until the worker terminates.
- `join(millis)` waits at most the specified number of milliseconds.
- `join(millis, nanos)` adds nanosecond timeout precision within API limits.

**A `join(timeout)` call returning normally does not necessarily mean the worker has terminated.** It may return because the wait timed out.

```java
class TimedWorker extends Thread {
    int result;
    boolean completed;

    @Override
    public void run() {
        try {
            Thread.sleep(2000);
            result = 42;
            completed = true;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
}

TimedWorker worker = new TimedWorker();
worker.start();
worker.join(1000);

if (worker.isAlive()) {
    System.out.println("Worker vẫn đang chạy hoặc chưa kết thúc");
} else {
    // Thread đã kết thúc; kiểm tra tác vụ có hoàn tất thành công không.
    if (worker.completed) {
        System.out.println("Kết quả: " + worker.result);
    } else {
        System.out.println("Worker kết thúc mà không tạo kết quả");
    }
}
```

If `isAlive()` returns `true` after a timeout, there is no completion guarantee for the worker yet and the result should not be read as if the task were finished. If a thread has been started and another thread detects that it has terminated (for example `isAlive()` returns `false`), the JMM has a synchronization rule for that termination-detection action.

`join(0)` means wait indefinitely just like `join()`, not a 0-millisecond timeout.

## 10. InterruptedException: Being Interrupted While Waiting on join

`join()` can throw `InterruptedException` if **the thread calling join** is interrupted while waiting. When the exception is thrown, the waiting thread may not have waited for the worker to terminate.

```java
try {
    worker.join();
    System.out.println(worker.result); // Chỉ chạy nếu join trở về bình thường.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Không được mặc định worker đã kết thúc tại đây.
}
```

Some rules:

- `InterruptedException` indicates that the wait operation was interrupted.
- When the exception is thrown, the interrupt status of the calling thread has typically been cleared; if you do not handle it further and want to preserve the interrupt signal, call `Thread.currentThread().interrupt()` again.
- If the method can declare exceptions, you can propagate `InterruptedException` to the caller so the caller decides the policy.
- Do not read the result as the final result if waiting was interrupted and the worker is still running.
- If you must wait until completion regardless of interruption, design a wait loop and record the interrupt to restore the status afterward; do not silently swallow the interrupt.

Pattern for propagating the exception upward:

```java
static int awaitResult(CalculationTask task, Thread worker)
        throws InterruptedException {
    worker.join();
    return task.output;
}
```

This pattern is simple and clear: only return the result after join returns normally.

## 11. isAlive() and Detecting Thread Termination

`isAlive()` returns `true` when the thread has been started and has not yet terminated; it returns `false` if the thread has not been started or has already terminated. Therefore, the value `false` alone **does not distinguish** a thread that has never run from a thread that has finished.

```java
Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        // Xử lý công việc.
    }
});

System.out.println(worker.isAlive()); // false: chưa start

worker.start();
worker.join();

System.out.println(worker.isAlive()); // false: đã kết thúc
```

In the JMM, a thread can determine that another thread has terminated by calling `join()` or calling `isAlive()` and receiving `false` (after the other thread has been started). The final action of the terminating thread synchronizes with that termination-detection action.

For code that needs a result, `join()` is usually clearer because it both waits and establishes the continuation point. `isAlive()` is only a state check; calling `isAlive()` once while it is still `true` does not wait and does not guarantee the final result.

## 12. start and join Do Not Provide Mutual Exclusion

This is a very important limitation: the two start/join edges guarantee **visibility and ordering at their respective boundaries**, but do not lock data for the entire duration while the two threads run concurrently.

Example:

```java
class SharedCounter {
    int value;
}

SharedCounter counter = new SharedCounter();

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        counter.value++;
    }
});

worker.start();

// Main cũng thay đổi cùng biến trong khi worker có thể đang chạy.
counter.value++;

worker.join();
System.out.println(counter.value);
```

The two increments `counter.value++` are read-modify-write operations, not atomic. Main and worker can interleave, causing one increment to be lost. `join()` only guarantees main waits for the worker to terminate and sees the worker's actions after join returns; it does not fix a race condition that occurred during concurrent execution.

When multiple threads need to update state together, use an appropriate mechanism:

- `synchronized` or `Lock` to protect critical sections.
- `AtomicInteger`, `AtomicLong`, or an appropriate atomic class for atomic operations on a variable.
- `volatile` for cases requiring visibility/ordering of a single variable, though it does not make read-modify-write operations like `count++` atomic.
- Concurrent data structures when multiple operations need to be coordinated.

## 13. Writes After start Are Not Published Back to the Worker

The start relationship only guarantees that actions before the creating thread's start call happen-before actions in the worker. It does **not** create a reverse edge for operations that the creating thread performs after start.

Example:

```java
class SharedConfig {
    int port;
}

SharedConfig config = new SharedConfig();

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        System.out.println(config.port);
    }
});

worker.start();
config.port = 8080; // Ghi sau start; không được cạnh start công bố.
```

The worker may read the default value or the new value depending on execution scheduling and other synchronization relationships. This is a data race if there is no coordination mechanism.

### 13.1. Using CountDownLatch to Publish Data After start

`CountDownLatch` (available since Java 5) provides a memory relationship: actions before `countDown()` happen-before actions after another thread returns successfully from the corresponding `await()`.

```java
import java.util.concurrent.CountDownLatch;

class SharedConfig {
    int port;
}

final SharedConfig config = new SharedConfig();
final CountDownLatch ready = new CountDownLatch(1);

Thread worker = new Thread(new Runnable() {
    @Override
    public void run() {
        try {
            ready.await();
            System.out.println(config.port);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
});

worker.start();

config.port = 8080;
ready.countDown(); // Công bố các thao tác ghi trước đó.
```

The worker waits on `await()`; after main writes the configuration and calls `countDown()`, the worker is allowed to proceed and sees the published value. The latch mechanism both creates a synchronization point and clearly expresses the intent “only process after the configuration is ready”.

## 14. Worker Terminates Due to Exception: join Does Not Propagate the Exception to the Caller

If `run()` throws an unchecked exception, the thread will terminate; `join()` can still return normally after that thread terminates. However, `join()` **does not rethrow the worker's exception** to the calling thread.

If you need to propagate error results, store the error in a synchronized shared channel or use a result-returning task API such as `Future`.

Example with a simple holder, read only after join:

```java
class Worker extends Thread {
    int result;
    RuntimeException failure;

    @Override
    public void run() {
        try {
            result = 10 / 2;
        } catch (RuntimeException ex) {
            failure = ex;
        }
    }
}

Worker worker = new Worker();
worker.start();
worker.join();

if (worker.failure != null) {
    throw worker.failure;
}

System.out.println(worker.result); // 5
```

Because main reads `failure` and `result` after a successful join, the writes in the worker are published to main. In real systems, it is better to encapsulate the result and error into one clear type and avoid sharing multiple mutable fields without rules.

If the worker does not catch the exception and lets the thread terminate abnormally, `UncaughtExceptionHandler` can be used to log/observe the error; however, the handler also does not turn the exception into a return value of `join()`.

## 15. ExecutorService and Future: Same Principles, Higher-Level Task API

`Thread.start()` and `join()` remain valid APIs. However, modern applications usually manage tasks through `ExecutorService` and retrieve results with `Future` to avoid manually creating and managing individual thread lifecycles.

Java 5 introduced `ExecutorService`, `Callable`, and `Future`. The API provides memory consistency guarantees:

- Actions in the calling thread before submitting a `Runnable`/`Callable` to `ExecutorService` happen-before actions of the task.
- Actions in the task happen-before the action of retrieving the result via `Future.get()`.

Example:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureVisibilityDemo {
    public static void main(String[] args)
            throws Exception {
        final int input = 21;

        ExecutorService executor =
                Executors.newSingleThreadExecutor();

        try {
            Future<Integer> future = executor.submit(
                    new Callable<Integer>() {
                        @Override
                        public Integer call() {
                            return input * 2;
                        }
                    });

            int result = future.get();
            System.out.println(result); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

`Future.get()` waits for the result if the task has not completed yet, and can report errors via `ExecutionException` if the task fails. It is both the point of receiving the result and the memory synchronization point published by the API.

If you only need to run a task and get a result, `ExecutorService`/`Future` is usually easier to manage than creating threads manually. If you need to study thread lifecycle relationships directly or build specialized thread management components, `start/join` remains an essential foundation to understand.

## 16. Comparing start/join with Other Synchronization Mechanisms

| Mechanism | Point creating memory relationship | Suitable when |
|---|---|---|
| `Thread.start()` | Actions before start of creating thread happen-before actions in new thread | Publishing initial state to worker |
| `Thread.join()` | Actions in terminated thread happen-before another thread returning successfully from join | Reading results after worker completes |
| `volatile` | Volatile write happens-before subsequent corresponding volatile read in synchronization order | Single state needing visibility between threads |
| `synchronized` | Monitor unlock happens-before subsequent lock on the same monitor | Protecting critical sections and multi-field invariants |
| `Lock` | Corresponding unlock/lock operations create synchronization guarantees by contract | Needing locks with extra features such as tryLock or interruptible lock |
| `CountDownLatch` | Actions before countDown happen-before actions after successful await | One thread signaling that data/work is ready |
| `Future.get()` | Task actions happen-before successful result retrieval operation | Receiving the result of a submitted task |

These mechanisms **do not completely replace each other**. Start/join fits the lifecycle of a thread; volatile fits communication through a variable; locks protect critical sections; latches and Future coordinate tasks according to a protocol.

## 17. Common Mistakes When Using start and join

| Mistake/misconception | Why it is wrong | How to fix |
|---|---|---|
| Calling `run()` and thinking a new thread was created | `run()` is just a method call on the current thread | Call `start()` |
| Writing configuration after `start()` and expecting the worker to always see it | Writes after start are not on the start publication edge | Write before start or use latch/volatile/lock |
| Reading results immediately after `start()` | Worker may not have run or finished writing yet | Wait for `join()` or `Future.get()` |
| Using `join(timeout)` and assuming the worker is done | Timeout may expire before the worker terminates | Check `isAlive()` after timeout |
| Getting `InterruptedException` yet still reading results | Waiting thread may have exited join before worker terminated | Propagate the exception, or re-wait according to a clear policy |
| Thinking `join()` locks data while the worker runs | Join only waits and creates a visibility edge after completion | Use lock/atomic for concurrent updates |
| Thinking exceptions in the worker are rethrown by join | Join does not propagate exceptions of the target thread | Use Future or a separate error-reporting channel |
| Reusing a single Thread object to start multiple times | A Thread instance can only be started once | Create a new Thread or submit tasks to an executor |
| Seeing `isAlive() == false` and assuming the task finished running | An unstarted thread also returns false | Know the lifecycle state; use join after start when waiting is needed |

## 18. Safe Design Workflow for a One-Time Task

When using `Thread` directly, you can check against this workflow:

1. **Create input data:** complete the fields the worker needs to read.
2. **Create the task:** pass references to the initialized state; avoid letting `this` escape while the constructor is still running.
3. **Start:** call `start()` exactly once. Actions before start are published to the worker.
4. **Do not access mutable state arbitrarily:** if main continues modifying the same object while the worker is running, establish a separate synchronization protocol.
5. **Wait for completion:** call `join()` if you need to wait for a specific thread to terminate.
6. **Handle interrupts:** do not assume the worker has terminated if join is interrupted.
7. **Read results and errors:** only read final results after a successful join; check error state if the worker can fail.
8. **Choose the right abstraction:** if you need to manage multiple tasks, cancellation, timeouts, or retrieve results/exceptions, consider `ExecutorService` and `Future`.

This workflow helps separate three concerns: **publishing input, coordinating during execution, and collecting output**.

## 19. Practice Exercises

### Exercise A — Verifying Visibility from start

Create a `Config` class with a non-volatile `int port` field. In main, create the object and assign `port = 8080`, then pass the object to a worker via `start()`. The worker reads and prints `port`.

Explain why the write before start is visible in the worker according to the JMM. Try moving the assignment after `start()` and explain why the same guarantee no longer holds.

### Exercise B — Reading Results After join

Create a worker that writes three fields `count`, `status`, and `message` in `run()`. Main starts the worker, joins, and then reads all three fields. Explain why the fields do not need to be volatile if there are no other concurrent accesses and main only reads after a successful join.

### Exercise C — Timeout and Interrupt

1. Create a worker that sleeps for a few seconds and then writes a result.
2. Main calls `join(100)`.
3. Check `isAlive()` and explain why it may still be `true`.
4. Try interrupting main while joining; handle `InterruptedException` and explain why you must not assume the worker has terminated.

### Exercise D — Proving run Differs from start

Log the thread name from inside `run()`. Call `run()` directly and then call `start()` on a new Thread. Compare the thread names and execution order.

### Exercise E — Finding a Race Condition

Have two threads increment the same `int count` field. Even if main joins both before reading, explain why the result can still miss increments. Fix it with `synchronized` or `AtomicInteger` and state the guaranteeing mechanism.

### Exercise F — Comparing with Future

Write the same sum calculation task using `ExecutorService.submit(Callable)`. Retrieve the result via `Future.get()`. Compare thread management, exception retrieval, and memory consistency relationships with `start/join`.

**Completion criteria:** accurately describe the two happens-before edges, distinguish data written before/after start, read results only after join completes, understand timeouts/interrupts, and not confuse visibility with atomicity.

## 20. Key Takeaways

- **`Thread.start()`:** actions in the calling thread before the start call happen-before any action in the started thread. This is the publication point for initial state to the worker.
- **`Thread.join()`:** actions in the waited-on thread happen-before subsequent actions of another thread when that thread returns normally from join after the thread has terminated.
- **`join(timeout)`:** may return because the timeout expired; check `isAlive()` before treating the work as completed.
- **Interrupt:** if join is interrupted, the calling thread may not have waited until the worker terminated; handle and propagate the interrupt signal properly.
- **`run()` differs from `start()`:** calling run directly does not create a new thread and does not create the JMM start relationship.
- **Visibility differs from atomicity:** start/join does not protect read-modify-write operations while threads are running concurrently.
- **Writes after start:** are not automatically published to the worker; volatile, locks, latches, or an appropriate synchronization mechanism are needed.
- **Worker exceptions:** join does not propagate exceptions to the caller; use a separate error channel or Future when results and errors need to be retrieved.
- **Modern Java:** start/join remain valid; for multiple tasks, ExecutorService/Future generally provide a clearer way to manage tasks and retrieve results.

### Standard References

- [Java Language Specification — Section 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
- [Java API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html)
- [Java API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html)
- [Java API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html)
