# ExecutorCompletionService and Collecting Results in Completion Order

## 1. Why Collect Results in Completion Order?

When an application submits multiple independent tasks to a thread pool, their execution times usually vary. A task querying a cache may finish very quickly, while a task reading data from an external service takes much longer.

If you store `Future` objects in submission order and call `get()` sequentially, the caller may have to wait for the first task even though later tasks have already completed. This approach creates **head-of-line blocking** on the result-collecting thread.

`ExecutorCompletionService<V>` solves that problem by placing completed `Future` objects into a completion queue. The caller retrieves the next Future using `take()` or `poll()`, then calls `get()` to receive the result or handle errors.

This API belongs to `java.util.concurrent`, was introduced in Java 5, and remains relevant in modern Java when results need to be collected in completion order. It coordinates `Executor`/`ExecutorService`, `Callable`, and `Future` without forcing the caller to build a custom completion-notification queue.

This lesson belongs to the **Callable and Future** chapter of the `JAVA_VERSION_JAVA5` module. The content focuses on the contract of `CompletionService`, how to use `ExecutorCompletionService`, completion order, errors and cancellation, managing the result queue, and operational limitations to know.

## 2. CompletionService and ExecutorCompletionService

`CompletionService<V>` is an interface combining two things:

1. Accepting tasks for execution and returning the corresponding `Future<V>`.
2. Providing a way to retrieve completed `Future` objects in the order they were placed onto the completion queue.

`ExecutorCompletionService<V>` is the standard implementation backed by an `Executor`. Common usage:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
CompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

Future<String> submitted = completion.submit(task);
Future<String> finished = completion.take();
String result = finished.get();
```

Role of each object:

| Component | Responsibility |
| --- | --- |
| `ExecutorService` | Executes tasks and manages workers/thread pool |
| `CompletionService<V>` | Provides API to submit and retrieve completed Futures |
| `ExecutorCompletionService<V>` | Pushes completed Futures into the completion queue |
| `Future<V>` | Tracks status, retrieves results, observes errors, or requests cancellation |
| Completion queue | Stores completed Futures for the caller to pull |

**The completion queue is not the executor's work queue.** The work queue holds tasks waiting for a worker to execute; the completion queue holds Futures of tasks that have finished. The two queues have different purposes and lifecycles.

### 2.1. Key Methods

`CompletionService<V>` provides these methods:

| Method | Meaning | Waiting behavior |
| --- | --- | --- |
| `submit(Callable<V>)` | Submits a task returning a result | Does not wait for result |
| `submit(Runnable, V result)` | Submits a Runnable task with a caller-supplied result value | Does not wait for result |
| `take()` | Retrieves the next completed Future | Waits if no Future has completed yet |
| `poll()` | Retrieves a completed Future if available | Returns `null` immediately if none available |
| `poll(timeout, unit)` | Waits up to the specified time to retrieve a completed Future | Bounded wait |

`submit` returns a `Future<V>` so the caller can keep a handle for each individual task. That Future will also appear in the completion queue when the computation completes per the service's mechanism.

`take()` and `poll()` **only retrieve the Future**, not directly returning the value `V`. The caller still calls `get()` on the retrieved Future to read the result or see whether the task failed/was cancelled.

### 2.2. Completion Order Differs from Submission Order

Suppose three tasks are submitted in order A, B, C:

```text
Thứ tự gửi:       A  ->  B  ->  C
Thời gian chạy:   lâu   nhanh   vừa
Thứ tự hoàn tất:  B  ->  C  ->  A
```

When calling `completion.take()` repeatedly, the caller receives Futures in the completion order recorded in the completion queue, e.g., B, C, A in the scenario above.

This does **not** mean:

- Tasks were started in completion order.
- Later-submitted tasks always run first.
- All tasks completing at the same time have a deterministic order.
- Tasks finish in business priority order.

If multiple tasks complete almost simultaneously, the order in which they are placed into the completion queue depends on completion timing and internal coordination; do not rely on a fixed order among concurrent tasks.

## 3. Why Retrieving Futures in Submit Order Can Cause Unnecessary Waiting

The usual approach is storing a list of Futures in submission order:

```java
List<Future<String>> futures = new ArrayList<Future<String>>();
futures.add(executor.submit(slowTask));
futures.add(executor.submit(fastTask));

for (Future<String> future : futures) {
    System.out.println(future.get());
}
```

If `slowTask` takes 10 seconds while `fastTask` takes 100 milliseconds, the caller can wait nearly 10 seconds at `futures.get(0).get()` before receiving the fast result that was ready long ago.

This is not a bug in `Future`; it is a consequence of the caller choosing to wait in submission order.

`ExecutorCompletionService` lets you invert that perspective: whichever task finishes first, the caller receives and processes it first:

```java
for (int i = 0; i < taskCount; i++) {
    Future<String> completed = completion.take();
    System.out.println(completed.get());
}
```

This approach is useful when:

- Tasks are independent and processing times vary.
- Whichever result arrives first can be processed immediately.
- The application wants to update progress per completed result.
- The caller needs to detect errors early instead of being held back by a slow Future at the head of the list.

If business logic strictly requires preserving input order, the caller can still use completion service to collect results early, temporarily store them by index, and then emit results in the original order. Completion service only changes how completion notifications are received; it does not alter business ordering requirements itself.

## 4. Retrieving Results with take, poll, and Timed poll

### 4.1. take(): Waiting Until a Future Completes

`take()` waits if the completion queue is currently empty. When a task completes, the method returns the corresponding Future.

```java
Future<String> completed = completion.take();
String value = completed.get();
```

`take()` can throw `InterruptedException` if the caller thread is interrupted while waiting. The caller must propagate the exception upward or restore the interrupt flag if handling locally.

`take()` fits a result-collecting worker when the application knows tasks are running and wants to wait for the next result without continuous polling.

### 4.2. poll(): Checking Immediately Without Waiting

`poll()` returns the next completed Future if present; if the completion queue has no elements yet, it returns `null`:

```java
Future<String> completed = completion.poll();

if (completed != null) {
    String value = completed.get();
    handle(value);
} else {
    updateOtherWork();
}
```

Use `poll()` when the caller has other work to perform and does not want to block. Do not write a loop calling `poll()` continuously without useful work or waiting intervals, as it can cause busy waiting.

### 4.3. poll(timeout, unit): Bounded Waiting

`poll(timeout, unit)` waits at most the chosen duration:

```java
Future<String> completed =
        completion.poll(500, TimeUnit.MILLISECONDS);

if (completed == null) {
    System.out.println("Chưa có tác vụ hoàn tất trong khoảng chờ");
} else {
    System.out.println(completed.get());
}
```

The method can throw `InterruptedException`. A `null` value only states that **no Future completed within the wait window**, not proving that the remaining tasks failed or were cancelled.

### 4.4. Comparing the Three Retrieval Methods

| API | When is it suitable? | Outcome when no completion yet |
| --- | --- | --- |
| `take()` | Want to wait for the next result | Continues waiting |
| `poll()` | Want to check immediately and do other work | `null` |
| `poll(timeout, unit)` | Want bounded waiting | `null` when time expires |

Do not confuse `poll`'s timeout with `Future.get(timeout, unit)`'s timeout:

- `completion.poll(timeout, unit)` limits how long to wait for **a completed Future to appear in the completion queue**.
- `future.get(timeout, unit)` limits how long to wait for **the result of that specific Future**.

The two operations wait for two different conditions.

## 5. Complete Example: Collecting Results in Completion Order

The following example uses `CountDownLatch` to control the order in which tasks are permitted to complete. Thus, the illustrative output does not depend on guessing thread execution times.

Create file `CompletionOrderDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class CompletionOrderDemo {

    private static Callable<String> waitingTask(
            final String name,
            final CountDownLatch gate) {

        return new Callable<String>() {
            @Override
            public String call() throws InterruptedException {
                gate.await();
                return name;
            }
        };
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {

        ExecutorService executor = Executors.newFixedThreadPool(3);
        CompletionService<String> completion =
                new ExecutorCompletionService<String>(executor);

        CountDownLatch releaseA = new CountDownLatch(1);
        CountDownLatch releaseB = new CountDownLatch(1);
        CountDownLatch releaseC = new CountDownLatch(1);

        try {
            // Gửi theo thứ tự A, B, C.
            Future<String> futureA =
                    completion.submit(waitingTask("A", releaseA));
            Future<String> futureB =
                    completion.submit(waitingTask("B", releaseB));
            Future<String> futureC =
                    completion.submit(waitingTask("C", releaseC));

            // Chỉ cho C hoàn tất trước.
            releaseC.countDown();
            System.out.println("completed=" + completion.take().get());

            // Tiếp theo cho B hoàn tất.
            releaseB.countDown();
            System.out.println("completed=" + completion.take().get());

            // Cuối cùng cho A hoàn tất.
            releaseA.countDown();
            System.out.println("completed=" + completion.take().get());

        } finally {
            // Mở mọi gate để không giữ worker chờ nếu có lỗi ở caller.
            releaseA.countDown();
            releaseB.countDown();
            releaseC.countDown();

            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```bash
javac CompletionOrderDemo.java
java CompletionOrderDemo
```

Output:

```text
completed=C
completed=B
completed=A
```

Analysis:

1. Caller submits A, B, C in that exact order.
2. Each task waits on a separate latch, so it cannot finish until the corresponding gate opens.
3. Caller opens gate C first; task C completes and its Future is placed in the completion queue.
4. `take()` retrieves the completed Future, `get()` reads result C.
5. Caller sequentially opens gates B and A, receiving B then A.
6. `finally` opens all gates to prevent workers from staying stuck if the caller encounters an error or is interrupted while waiting.

The example uses three workers so tasks A, B, C can wait simultaneously on three gates. If only one worker were used, the first task would block subsequent tasks in the work queue and prevent the example from demonstrating the intended behavior.

The variables `futureA`, `futureB`, `futureC` are kept to illustrate that `submit` also returns individual Futures to the caller. In larger programs, these handles are useful if a specific task needs to be cancelled; the current example does not need to invoke them because it actively opens all gates.

## 6. Handling Results and Exceptions of Each Future

`CompletionService.take()` does not return a result of type `V` and does not directly throw a task's business exception. It returns a completed `Future<V>`. The caller calls `get()` on that Future to observe the outcome.

A task can:

- Complete normally and `get()` returns `V`.
- Throw an exception and `get()` throws `ExecutionException`, with the root cause retrieved via `getCause()`.
- Be cancelled and `get()` throws `CancellationException`.

Example collecting results while recording errors:

```java
for (int i = 0; i < taskCount; i++) {
    Future<Result> completed = completion.take();

    try {
        Result result = completed.get();
        store(result);
    } catch (ExecutionException ex) {
        logFailure(ex.getCause());
    } catch (CancellationException ex) {
        logCancellation(ex);
    }
}
```

`take()` and `get()` have different exceptions:

| Call | Exception to watch for | Meaning |
| --- | --- | --- |
| `completion.take()` | `InterruptedException` | Caller was interrupted while waiting for a completed Future |
| `completion.poll(timeout, unit)` | `InterruptedException` | Caller was interrupted during a bounded wait |
| `completed.get()` | `ExecutionException` | Task failed |
| `completed.get()` | `CancellationException` | Task was cancelled |
| `completed.get(timeout, unit)` | `TimeoutException` | Specific Future has not reached a terminal state within the wait time |

If the caller is interrupted, it is usually right to stop the collection loop, cancel remaining tasks per application policy, and propagate/restore the interrupt:

```java
try {
    Future<Result> completed = completion.take();
    return completed.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Bị ngắt khi chờ kết quả", ex);
}
```

Do not catch `InterruptedException` and ignore it. Preserving the interrupt signal properly allows the task management layer to stop or shut down properly.

### 6.1. One Failed Task Does Not Stop the Entire Completion Service

`ExecutorCompletionService` does not automatically cancel other tasks when one task fails. The failed Future is still placed into the completion queue; the caller can retrieve it, call `get()`, and decide whether to continue collecting remaining results or cancel the rest of the work.

Two common policies:

- **Collect all:** record each task's error, continue taking remaining Futures, and build an aggregate report.
- **Fail-fast:** upon encountering a critical error, cancel remaining Futures and finish early.

If choosing fail-fast, save the Futures returned from `submit` in a list so cancellation can be requested. Also remember `cancel(true)` only requests an interrupt; tasks must cooperate with interruption.

## 7. Tracking Multiple Tasks with a Future List

A common pattern is saving Futures immediately upon submission to track each job:

```java
List<Future<Result>> submitted =
        new ArrayList<Future<Result>>();

for (Callable<Result> task : tasks) {
    submitted.add(completion.submit(task));
}

try {
    for (int i = 0; i < submitted.size(); i++) {
        Future<Result> completed = completion.take();

        try {
            Result result = completed.get();
            consume(result);
        } catch (ExecutionException ex) {
            report(ex.getCause());
        } catch (CancellationException ex) {
            reportCancelled();
        }
    }
} catch (InterruptedException ex) {
    for (Future<Result> future : submitted) {
        future.cancel(true);
    }
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Dừng thu thập kết quả", ex);
}
```

The `submitted` list holds handles in submission order, whereas the completion queue returns handles in completion order. The two purposes do not conflict:

- The list is used to cancel or inspect individual tasks.
- The completion service is used to process results as early as possible.

In a real application, handle exceptions according to the enclosing method's contract; the example above illustrates coordination, not a complete utility class for every shutdown policy.

### 7.1. Knowing How Many Results to Collect

`CompletionService` has no `size()` or `isTerminated()` method to tell the total number of submitted tasks. The caller usually tracks the count of successfully submitted tasks itself and collects that exact number of Futures.

Do not rely solely on the completion queue currently being empty to conclude all tasks are finished. The queue can be empty because tasks are still running, have not been submitted yet, were removed from the executor, or the caller already retrieved all currently available completions.

If tasks are submitted dynamically while the collection loop is running, an explicit rule is needed for when to stop accepting tasks and the termination condition for the collection loop.

## 8. Completion Queue and Capacity Limits

Common constructor:

```java
CompletionService<Result> completion =
        new ExecutorCompletionService<Result>(executor);
```

When using this constructor, `ExecutorCompletionService` creates an unbounded default completion queue (a `LinkedBlockingQueue`). Completed Futures stay in the queue until the caller retrieves them.

This is convenient, yet has a consequence: if the producer submits a huge number of tasks while the caller does not drain results, the completion queue can retain many Futures and associated result objects, increasing memory usage.

### 8.1. Constructor Accepting a Custom Completion Queue

There is an overload:

```java
ExecutorCompletionService(
    Executor executor,
    BlockingQueue<Future<V>> completionQueue
)
```

This parameter allows specifying the queue that stores completed Futures. However, per the API contract, the supplied queue **is assumed to be unbounded**. If adding a completed Future to the queue fails, that Future will not be retrievable by the caller through the completion service.

Therefore, do not pass a small-capacity `ArrayBlockingQueue` expecting it to provide safe backpressure. When the queue is full, publishing the completed Future can fail and the caller loses the ability to collect that Future via the service.

**The completion queue is not a mechanism to limit the number of tasks waiting to execute.** If load control is needed, design admission control, limit outstanding tasks, or use an executor/work queue with an appropriate policy. Do not confuse the completed-results queue with the thread pool's work queue.

### 8.2. Keeping Outstanding Task Count Reasonable

If a data source can generate unbounded or very many tasks, do not submit everything at once and let the completion queue accumulate results. An active-task window can be applied:

1. Submit at most N initial tasks.
2. Take one completed Future.
3. Process the result and release unnecessary references.
4. Submit the next task to maintain at most N outstanding tasks.
5. Stop when the input source is exhausted and all Futures have been collected.

This bounds the number of active tasks and unprocessed results by design. N should be chosen based on CPU, I/O, memory capacity, and downstream service limits.

## 9. Rejection, Shutdown, and Executor Lifecycle

`ExecutorCompletionService` does not own the lifecycle of the executor passed to its constructor. The application still needs to manage the executor:

```java
executor.shutdown();

if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
    executor.shutdownNow();
}
```

Points to note:

- `submit` can throw `RejectedExecutionException` if the executor is already shut down or a rejection policy triggers.
- If a submit is rejected, the caller must not count that task toward the number of Futures to collect.
- `shutdown()` stops accepting new tasks while continuing to process already-accepted tasks.
- `shutdownNow()` attempts to interrupt workers and returns unstarted tasks; it does not guarantee every running computation stops immediately.
- Completion service does not automatically shut down the executor when the caller stops collecting results.

If using a rejection handler that silently drops tasks such as `DiscardPolicy`, a Future returned from `submit` may never complete or appear in the completion queue. In that case, a loop waiting for N Futures may wait forever. For important tasks, prefer an observable rejection policy such as `AbortPolicy` or explicitly design how dropped tasks are cancelled/marked.

`CallerRunsPolicy` can cause a task to execute in the calling thread when the executor is saturated and not shut down. Thus, `completion.submit(task)` can spend time right in the caller if that policy activates; do not assume submit always returns instantaneously.

## 10. Cancellation and Completed Futures

The caller can keep the Future returned from `submit` and request cancellation:

```java
Future<Result> future = completion.submit(task);

// Khi yêu cầu không còn cần thiết:
boolean accepted = future.cancel(true);
```

When retrieving a cancelled Future from the completion queue, calling `get()` throws `CancellationException`. The caller must handle this case instead of assuming every retrieved Future has a successful result.

If the caller cancels some Futures yet still waits for the initial completion count, understand the lifecycle of the executor and task wrapper. With a normally operating executor, a cancelled Future can be placed into the completion queue when the wrapping task finishes. If the executor is shut down with shutdownNow and removes unrun tasks from the work queue, do not assume every unstarted Future will be notified by the completion service in the way the caller expects. When stopping everything, coordinate cancellation, shutdown, and an explicit exit condition for the collection loop.

Cancelling a Future does not roll back side effects that already occurred and does not guarantee workers stop instantaneously. Tasks should check interrupts, clean up resources, and be idempotent if retries are possible.

## 11. Memory Consistency When Submitting and Collecting Results

APIs in `java.util.concurrent` have important memory consistency contracts:

- Actions in a thread prior to submitting a task to an `ExecutorService` happen-before actions of that task.
- Actions taken by the computation happen-before actions following a successful `Future.get()` in another thread to retrieve the result.

Therefore, input data set up before submit can be read by the task per the executor contract; results written by the task before completing can be read by the caller after `get()` returns.

`ExecutorCompletionService` adds a way to receive completed Futures; it does not make arbitrary mutable data shared after submission thread-safe. If the producer keeps modifying the input object while the worker reads it, or the caller and worker keep modifying the result together after `get()` returns, those accesses still require separate synchronization.

A usually better design is passing immutable inputs, having each task produce its own result, and publishing the result only after the computation finishes.

## 12. Application Example: Aggregating Results from Multiple Sources

Suppose a system needs to fetch inventory info from multiple warehouses. Response times differ per warehouse, so the UI can display results as soon as one warehouse replies.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class InventoryAggregation {

    static final class Inventory {
        final String warehouse;
        final int quantity;

        Inventory(String warehouse, int quantity) {
            this.warehouse = warehouse;
            this.quantity = quantity;
        }
    }

    static Callable<Inventory> query(final String warehouse, final int quantity) {
        return new Callable<Inventory>() {
            @Override
            public Inventory call() throws Exception {
                // Đại diện cho I/O; thời gian phản hồi có thể khác nhau.
                return new Inventory(warehouse, quantity);
            }
        };
    }

    public static void main(String[] args)
            throws InterruptedException {

        ExecutorService executor = Executors.newFixedThreadPool(3);
        CompletionService<Inventory> completion =
                new ExecutorCompletionService<Inventory>(executor);

        int submitted = 0;

        try {
            completion.submit(query("north", 12));
            submitted++;

            completion.submit(query("central", 7));
            submitted++;

            completion.submit(query("south", 19));
            submitted++;

            for (int i = 0; i < submitted; i++) {
                Future<Inventory> finished = completion.take();

                try {
                    Inventory result = finished.get();
                    System.out.println(
                        result.warehouse + "=" + result.quantity
                    );
                } catch (ExecutionException ex) {
                    System.err.println("Query failed: " + ex.getCause());
                } catch (java.util.concurrent.CancellationException ex) {
                    System.err.println("Query cancelled");
                }
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

The example only simulates sources returning results; in a real application, the body of `call()` would invoke an I/O client with appropriate timeouts, authentication, and retry policies. Because completion time depends on scheduling, the print order of the three warehouses is not fixed to submission order.

An important detail is that `submitted` only increments after `submit` succeeds. If a submit throws `RejectedExecutionException`, the count of tasks to collect is not incremented for that attempt. In systems needing partial submission handling, clearly decide how to collect tasks already accepted before a later submission is rejected.

## 13. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Thinking `take()` returns result `V` | Cannot read the value directly | Receive `Future<V>` and call `get()` |
| Thinking retrieval order equals submission order | Processes results under false assumptions | Understand the queue returns in completion order |
| Calling `get()` along a Future list right after submit | May wait on slow tasks first | Use `CompletionService.take()` to retrieve ready results |
| Not handling `ExecutionException` | Misses task errors | Inspect `getCause()` and decide to continue or fail-fast |
| Not handling `CancellationException` | Confuses cancelled tasks with succeeded tasks | Handle cancellation as a separate state |
| Busy polling with a `poll()` loop | Consumes CPU when no result is ready | Use `take()` or `poll(timeout, unit)` |
| Thinking poll's timeout cancels the task | Worker may still keep running | Call cancel if policy requires and task cooperates with interrupt |
| Using a bounded completion queue and waiting for all Futures | Completed Futures may fail to enqueue and become unretrievable | Use default queue or ensure completion queue satisfies the unbounded contract |
| Thinking the completion queue is the work queue | Confuses running tasks with finished results waiting for processing | Manage executor work queue and completion queue separately |
| Using a rejection policy that silently drops tasks | Collection loop may wait for Futures that never complete | Use observable rejection and track successful submit counts |
| Not keeping the Future when cancellation is needed | No handle for individual tasks | Save the Future returned from submit |
| Not managing the executor | Worker threads stay alive after application no longer needs them | shutdown, awaitTermination, and shutdownNow per policy |
| Thinking completion service guarantees business ordering | Results may be processed in completion order instead of input order | Store indices and reorder if business logic requires |

## 14. Self-Check Exercises

Suppose three tasks A, B, C are submitted in that order. Actual completion times are B first, C next, A last.

Answer the following:

1. If `completion.take()` is called three times, in what order does the caller receive Futures?
2. Does `take()` return the `Callable`'s result directly or a different object?
3. If the first retrieved Future contains a task throwing `IOException`, does the exception surface at `take()` or `get()`?
4. If you want to check whether any Future is completed right now without waiting, which method do you use?
5. If you want to wait at most 200 milliseconds for a completed Future to appear, which method do you use?
6. Is the completion queue the queue holding tasks waiting for a worker to run?
7. Why should you not pass a small-capacity `ArrayBlockingQueue` as the completion queue expecting it to bound outstanding tasks?
8. If the executor rejects a submission via `AbortPolicy`, does the caller receive a Future for the rejected submission?
9. If `DiscardPolicy` causes a submitted task to be silently dropped, what can happen to a loop waiting for N Futures?
10. When multiple tasks complete simultaneously, can we rely on a fixed order among them?
11. If task C needs to be cancelled while still collecting results of A and B, which object should be retained?
12. Does completion service automatically shut down the executor once all results have been retrieved?

**Answers:**

1. B, C, A in the given scenario.
2. Returns `Future<V>`; call `get()` on the Future to retrieve the result.
3. `take()` returns the Future; `get()` throws `ExecutionException` with `IOException` as cause.
4. `poll()`.
5. `poll(200, TimeUnit.MILLISECONDS)`.
6. No. The completion queue stores Futures of already-completed computations.
7. The constructor treats the completion queue as unbounded; if adding a completed Future fails, that Future cannot be retrieved through the service. Nor does it bound the work queue or running task count.
8. No. The rejected submit call throws `RejectedExecutionException` before returning a Future for that attempt.
9. The caller may wait forever because the dropped task's Future never enters a completed state to appear in the completion queue.
10. No. When multiple completions happen simultaneously, no tie-breaker order is guaranteed.
11. Keep the `Future<?>` returned from `completion.submit(taskC)` and call `cancel(true)` per cancellation policy.
12. No. The executor has its own lifecycle; the application or component owning the executor must shut it down appropriately.

## 15. References

- [Java SE API — CompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionService.html): contract for submitting and retrieving completed Futures.
- [Java SE API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): standard implementation, completion queue, and constructors.
- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): status, results, cancellation, and memory consistency.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown, and memory-consistency effects.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): blocking queue contract and memory effects.

**Key takeaway:** `ExecutorCompletionService` lets callers receive `Future` objects in completion order rather than submission order. Use `take()` to wait, `poll()` to check immediately, and `poll(timeout, unit)` for bounded waiting; then call `Future.get()` to obtain results or handle errors. The completion queue holds completed results, not the work queue; manage outstanding task count, rejection, cancellation, and executor lifecycle separately.
