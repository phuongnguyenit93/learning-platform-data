# invokeAny and Obtaining the First Successful Result

## 1. Context and Goals

Java 5 introduced `Callable`, `Future`, and `ExecutorService` to the standard library to organize asynchronous work with results. Besides submitting individual tasks with `submit()`, `ExecutorService` also has `invokeAny()`: submitting a group of tasks and receiving the result of **one successfully completed task**.

This API is suitable when there are multiple independent ways to produce the same kind of result, such as querying multiple replicas of a service and using the first valid response, trying multiple fallback data sources, running multiple search strategies, or sending requests to multiple providers sharing the same contract.

`invokeAny()` is not simply "running the first task in the list". It executes the supplied `Callable` tasks, waits for one task to complete successfully, returns that task's result, and requests cancellation of incomplete tasks. If every task fails, the call throws `ExecutionException`.

After this lesson, you can:

- Use both overloads of `invokeAny()` with and without timeout.
- Understand "one successful result" and how failed tasks are handled.
- Distinguish `invokeAny()` from `invokeAll()`, `submit()`, and `ExecutorCompletionService`.
- Handle `InterruptedException`, `ExecutionException`, `TimeoutException`, and cancelled tasks.
- Design cancellable tasks, avoid uncontrolled side effects, and avoid deadlock when calling from a worker of the same executor.

## 2. Signatures and How It Works

`ExecutorService` provides two forms:

~~~java
<T> T invokeAny(Collection<? extends Callable<T>> tasks)
        throws InterruptedException, ExecutionException;

<T> T invokeAny(
        Collection<? extends Callable<T>> tasks,
        long timeout,
        TimeUnit unit)
        throws InterruptedException, ExecutionException, TimeoutException;
~~~

| Component | Role |
| --- | --- |
| `Collection<? extends Callable<T>> tasks` | Group of tasks capable of producing a result of type `T`. |
| `T` | Result type of a successful task. |
| Untimed overload | Waits until one task succeeds or all tasks fail. |
| Timed overload | Waits at most the specified time; if no task succeeds, throws `TimeoutException`. |
| Return value | The result of one successfully completed task. |

The flow can be visualized as:

~~~text
Caller
  |
  | invokeAny(tasks)
  v
ExecutorService gửi các Callable
  |
  +------ Task A -------- thất bại
  |
  +------ Task B -------- chạy tiếp
  |
  +------ Task C -------- thành công: trả kết quả C
  |                         |
  |                         +--> yêu cầu hủy tác vụ chưa hoàn tất
  |
  +------ Task D -------- bị yêu cầu hủy nếu chưa hoàn tất
  |
  v
Caller nhận kết quả của C
~~~

This is a conceptual diagram. Actual execution order depends on the executor, worker count, and duration of each task. Tasks can start almost concurrently; order in the collection does not determine which task wins.

### One Successful Result, Not Necessarily the First Task Submitted

Suppose the collection contains A, B, and C in that order:

- A starts first but takes a long time.
- B finishes quickly but throws an exception.
- C finishes after B and returns a valid result.

`invokeAny()` can return C's result. B's failure does not cause the call to terminate immediately while other tasks might still succeed.

If multiple tasks complete successfully around the same time, the API only commits to returning the result of **one successful task**; do not rely on a specific tie-breaking rule or ordering among concurrent tasks.

## 3. Complete Example: Choosing the First Successful Response

The following example uses Java 5 syntax with anonymous classes and `Callable<String>`. Three replicas are queried in parallel: the first replica is slow, the second replica fails fast, and the third replica returns a valid result.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.ExecutionException;

public class InvokeAnyDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        Collection<Callable<String>> candidates =
                new ArrayList<Callable<String>>();

        candidates.add(new Callable<String>() {
            public String call() throws Exception {
                return queryReplica("replica-A", 700, false);
            }
        });
        candidates.add(new Callable<String>() {
            public String call() throws Exception {
                return queryReplica("replica-B", 100, true);
            }
        });
        candidates.add(new Callable<String>() {
            public String call() throws Exception {
                return queryReplica("replica-C", 250, false);
            }
        });

        try {
            String response = executor.invokeAny(
                    candidates, 2, TimeUnit.SECONDS);
            System.out.println("Kết quả được chọn: " + response);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Luồng gọi bị interrupt");
        } catch (ExecutionException e) {
            System.err.println("Không có replica nào thành công: "
                    + e.getCause());
        } catch (TimeoutException e) {
            System.err.println("Hết thời gian chờ kết quả");
        } finally {
            executor.shutdownNow();
        }
    }

    private static String queryReplica(
            String replica, long delayMillis, boolean fail)
            throws Exception {
        try {
            Thread.sleep(delayMillis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw e;
        }
        if (fail) {
            throw new Exception(replica + " không phản hồi hợp lệ");
        }
        return "Dữ liệu từ " + replica;
    }
}
~~~

In the illustrative timing scenario:

1. `replica-B` fails after about 100 ms. `invokeAny()` notes the failure and continues waiting.
2. `replica-C` succeeds after about 250 ms. C's result is returned.
3. `replica-A` has not completed, so it is requested to be cancelled.

Timings in the example are only illustrative. In real applications, network latency and thread scheduling are non-deterministic; do not write tests depending on this exact millisecond ordering.

### Short Lambda Example in Modern Java

With Java 8 or later, it can be written concisely:

~~~java
Collection<Callable<String>> candidates = Arrays.asList(
        () -> queryPrimary(),
        () -> queryReplica(),
        () -> queryBackup()
);

String result = executor.invokeAny(candidates, 1, TimeUnit.SECONDS);
~~~

Lambdas only shorten how `Callable` instances are created; the semantics of result selection, failure, and task cancellation remain the same.

## 4. How Are Failures Handled?

`invokeAny()` looks for a task that completes **without throwing an exception**. One task failing does not necessarily make the entire call fail:

| Individual task outcome | Behavior of `invokeAny()` |
| --- | --- |
| One task succeeds, others still running | Returns that successful result; requests cancelling incomplete tasks. |
| One task fails, others incomplete | Continues waiting for remaining tasks. |
| Some tasks fail, one succeeds | Returns the successful result. |
| All tasks fail | Throws `ExecutionException`; the cause of one failure is preserved in `getCause()`. |
| No task succeeds before timeout | Timed overload throws `TimeoutException`. |
| Waiting thread is interrupted | Throws `InterruptedException`. |

Example handling when all sources fail:

~~~java
try {
    String result = executor.invokeAny(candidates);
    use(result);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    logFailure("Tất cả nguồn đều thất bại", cause);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

`ExecutionException` is an error at the `invokeAny()` call level: no task provided a successful result. `getCause()` lets you inspect the cause of one task error; do not assume it aggregates all exceptions from all tasks.

### A null Value Can Still Be a Successful Result

`Callable<T>` can return `null`. If a task completes normally and returns `null`, that still counts as **success** under `invokeAny()`'s contract. Therefore:

- Returning `null` is not synonymous with all tasks failing.
- If business logic needs to distinguish "no data" from "task succeeded", use an explicit result type such as `Optional<T>` (Java 8+) or a stateful result object.
- Do not rely solely on a `null` value as a signal inferring that no task succeeded.

## 5. Timed Overload

When a group of tasks may be slow or unresponsive, the timed overload prevents the caller from waiting indefinitely:

~~~java
try {
    String result = executor.invokeAny(
            candidates,
            500,
            TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (TimeoutException e) {
    System.err.println("Không có kết quả thành công trong thời hạn");
} catch (ExecutionException e) {
    System.err.println("Tất cả tác vụ đều thất bại: " + e.getCause());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
~~~

Timeout applies to **the entire call waiting for a result**, not a separate timeout for each `Callable`. If the deadline expires without a successful task, `invokeAny()` throws `TimeoutException` and requests cancellation of incomplete tasks.

Points to remember:

- `timeout` and `unit` together describe one duration; use `TimeUnit` to avoid manual unit conversions.
- A timeout less than or equal to 0 does not grant useful wait time; if no successful result is already ready, the call expires.
- Timeout does not guarantee all external activity stops at that exact moment.
- If a task calls network or I/O APIs, set timeouts on those APIs as well. Not every I/O library handles interrupts the same way.

Do not set timeouts so short that most tasks are always cancelled before having a chance to finish. Choose deadlines based on SLAs and measure actual system latency.

## 6. Cancelling Remaining Tasks: Best-Effort, Not Rollback

When `invokeAny()` obtains a successful result or terminates with an error/timeout, incomplete tasks are requested to be cancelled. `Future`'s cancellation mechanism usually relies on interrupting running tasks.

That **does not mean cancelled tasks definitely stop immediately**:

- A task waiting in an interruptible operation like `Thread.sleep()` usually receives `InterruptedException`.
- A task with a long loop should check `Thread.currentThread().isInterrupted()` periodically.
- A task calling external libraries may not respond to interrupts in time.
- If a task already wrote data to a database, sent an email, or created side effects before being cancelled, those side effects are not automatically undone.

Example of a task cooperating with interrupts:

~~~java
Callable<String> cancellable = new Callable<String>() {
    public String call() throws Exception {
        while (!Thread.currentThread().isInterrupted()) {
            doOneSmallStep();
        }
        throw new InterruptedException("Đã nhận yêu cầu hủy");
    }
};
~~~

If `doOneSmallStep()` can block for a long time, it also needs a timeout or appropriate cancellation mechanism. Checking the interrupt flag only after a call that might hang forever is not enough.

### Side Effects of Losing Tasks

Suppose three tasks all write to the same external system before returning a result. `invokeAny()` may return the result from task C, yet A or B may already have completed a side effect before the cancellation request arrived.

Therefore, the "race multiple sources, take one result" model is best suited when tasks:

- Primarily read data or perform independent computations.
- Can be safely cancelled.
- Produce no side effects, or side effects are idempotent and controlled.
- Have timeouts for I/O and external resources.

If tasks execute payments, send commands, or update non-repeatable state, do not duplicate tasks just to pick the fastest result without idempotency mechanisms, business locks, or transaction coordination.

## 7. Comparing invokeAny, invokeAll, submit, and CompletionService

These APIs address different needs:

| API | Result received | When does caller continue? | Remaining tasks |
| --- | --- | --- | --- |
| `submit(callable)` | One `Future<T>` for one task. | When submit returns; waits for result later via `get()`. | Manages only the submitted task. |
| `invokeAny(tasks)` | One successful value `T`. | When one task succeeds or all fail. | Incomplete tasks are requested to be cancelled. |
| `invokeAll(tasks)` | `List<Future<T>>`. | When all tasks complete, or timeout on timed overload. | On timed overload, incomplete tasks are cancelled. |
| `ExecutorCompletionService<T>` | `Future<T>` in completion order via queue. | Caller retrieves each result via `take()`/`poll()`. | Caller decides when to stop, cancel, or keep collecting results. |

### When to Use invokeAny?

Use when only **one successful result** is needed and you do not need to know exactly which task produced it. This is a concise API for "first successful result".

### When to Use invokeAll?

Use when results from all tasks are needed, such as querying multiple independent parts and then aggregating:

~~~java
List<Future<String>> futures = executor.invokeAll(candidates);
for (Future<String> future : futures) {
    try {
        System.out.println(future.get());
    } catch (ExecutionException e) {
        logFailure("Một tác vụ thất bại", e.getCause());
    }
}
~~~

`invokeAll()` waits for the whole batch to finish; it does not stop as soon as one task succeeds.

### When You Need to Know Which Task Finished

`invokeAny()` only returns the value `T`, not the `Future` of the winning task. If source, metadata, or completion order is needed, `ExecutorCompletionService` is more suitable:

~~~java
ExecutorCompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

List<Future<String>> submitted = new ArrayList<Future<String>>();
for (Callable<String> task : candidates) {
    submitted.add(completion.submit(task));
}

int remaining = candidates.size();
String winner = null;
boolean found = false;

while (remaining > 0 && !found) {
    Future<String> completed = completion.take();
    remaining--;
    try {
        winner = completed.get();
        found = true; // Kể cả khi kết quả hợp lệ là null
    } catch (ExecutionException e) {
        logFailure("Tác vụ vừa hoàn tất thất bại", e.getCause());
    }
}

if (found) {
    for (Future<String> future : submitted) {
        if (!future.isDone()) {
            future.cancel(true);
        }
    }
    use(winner);
} else {
    logFailure("Không có tác vụ nào thành công", null);
}
~~~

The snippet only retrieves one completion; a full application needs to continue draining other completions, handle errors, define stop conditions, and cancel remaining `Future` objects if only one success is needed. `CompletionService` gives finer control, in exchange for the caller managing task lifecycles manually.

## 8. Avoiding Deadlock When Calling invokeAny from the Same Executor

An easy design mistake is a task running inside an executor calling `invokeAny()` on **that very same executor** to submit child tasks.

Dangerous example with a single-thread executor:

~~~java
final Collection<Callable<String>> childTasks =
        Collections.<Callable<String>>singletonList(
                new Callable<String>() {
                    public String call() {
                        return "child result";
                    }
                });

ExecutorService executor = Executors.newSingleThreadExecutor();

executor.submit(new Runnable() {
    public void run() {
        // Tác vụ cha đang chiếm worker duy nhất.
        // Các Callable con được gửi vào cùng executor nhưng không có worker chạy.
        // Lời gọi invokeAny sẽ chờ các tác vụ con và có thể deadlock.
        try {
            executor.invokeAny(childTasks);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }
});
~~~

The sole worker is blocked inside `invokeAny()`, while child tasks sit in the queue with no free worker to run them. With a fixed pool, the same problem can occur if all workers are occupied by parent tasks and each parent task waits for child tasks on the same pool.

How to avoid:

- Call `invokeAny()` from a coordinating thread outside the executor running the child tasks.
- Use a separate executor for the child task group if a nested model is genuinely needed.
- Avoid letting all workers of a pool wait for work that can only run on that same pool.
- When possible, design a flatter processing flow instead of nesting blocking calls.

## 9. Input Errors and Exceptions to Know

| Exception | Common cause | How to handle |
| --- | --- | --- |
| `InterruptedException` | Caller thread was interrupted while waiting. | Restore interrupt flag if not handling further; exit or propagate cancellation signal upward. |
| `ExecutionException` | All tasks failed, no successful result. | Inspect `getCause()` and apply fallback policy. |
| `TimeoutException` | Timed overload expired before any task succeeded. | Return timeout status, retry with limits, or use another fallback source. |
| `RejectedExecutionException` | Executor did not accept the task, e.g., already shut down or rejection policy triggered. | Check executor lifecycle and handle load/rejection. |
| `IllegalArgumentException` | Task collection is empty. | Validate the input list before calling. |
| `NullPointerException` | Collection, task element, or `TimeUnit` invalid per API contract. | Validate inputs; do not place `null` into the task collection. |

`invokeAny()` requires at least one `Callable`. If the list is empty, no candidate can succeed, so the API reports `IllegalArgumentException`. A `Callable` returning `null` is still normal completion, different from a `null` task element in the input collection.

## 10. Designing a Safe Competing-Task Group

Before sending the same kind of request to multiple sources, determine:

1. **What result counts as success?** `Callable.call()` must return normally only when the result meets valid criteria.
2. **Which errors can be ignored?** For example, a transient replica error can count as a failed candidate; configuration or security errors may need immediate reporting at the business layer.
3. **Can it be safely cancelled?** Tasks must respond to interrupts or have I/O timeouts.
4. **Are there side effects?** Ensure competing tasks do not jointly execute a non-repeatable operation.
5. **Is there an overall deadline?** Use the timed overload and set corresponding timeouts on network/database clients.
6. **Is knowing the winning source required?** If so, return an object containing both source and value, or use `ExecutorCompletionService`.
7. **Who owns the executor?** The component creating the executor is usually responsible for shutting it down; do not close a shared executor managed by another component.

Example wrapping source and result in the same type:

~~~java
final class LookupResult {
    private final String source;
    private final String value;

    LookupResult(String source, String value) {
        this.source = source;
        this.value = value;
    }

    String source() {
        return source;
    }

    String value() {
        return value;
    }
}
~~~

Each `Callable<LookupResult>` returns both source and data. `invokeAny()` still chooses only one successful result, yet the caller can identify the winning source through the `source` field.

## 11. Self-Check Exercises

**Question 1.** Three `Callable` tasks are submitted in order A, B, C. A completes after 500 ms, B fails after 100 ms, C succeeds after 200 ms. Which result can `invokeAny()` return?

**Answer:** C's result. B failed so it does not end the call; C is the first successful task in this scenario.

**Question 2.** If a task returns `null` without throwing an exception, does that count as success?

**Answer:** Yes. `null` is a normal return value; the caller needs an explicit result type if it wants to distinguish a "no data" state.

**Question 3.** When all `Callable` tasks throw exceptions, what does `invokeAny()` throw?

**Answer:** `ExecutionException`. One failure's cause can be inspected via `getCause()`.

**Question 4.** Does `invokeAny(tasks, 300, TimeUnit.MILLISECONDS)` give a separate 300 ms timeout for each task?

**Answer:** No. This is the overall wait deadline for the `invokeAny()` call.

**Question 5.** After one task succeeds, are the remaining tasks guaranteed to have stopped immediately?

**Answer:** No. They are requested to be cancelled; running tasks must cooperate with interrupts or timeout mechanisms. Side effects that already occurred do not roll back automatically.

**Question 6.** Why is `invokeAny()` unsuitable if the caller needs a list of all results?

**Answer:** It only returns one successful value and cancels incomplete tasks. Use `invokeAll()` if results for the entire batch are needed.

**Question 7.** Why can a task in a single-thread executor calling `invokeAny()` on that same executor deadlock?

**Answer:** The parent task holds the sole worker and waits for child tasks; child tasks sit in the queue with no free worker to run them.

## Key Takeaways

`ExecutorService.invokeAny()` runs a group of `Callable<T>` tasks and returns the result of **one successfully completed task**. Failed tasks do not stop remaining candidates from continuing; only when every task fails is `ExecutionException` received. The timed overload limits wait time with `TimeoutException`. When the call finishes, incomplete tasks are requested to be cancelled, yet interrupts do not roll back side effects and do not force every task to stop immediately. Use `invokeAny()` when only one result is needed; choose `invokeAll()` if all results are needed, or `ExecutorCompletionService` if processing in completion order and identifying each task is required.

### References

- [Java SE API — `ExecutorService.invokeAny`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#invokeAny(java.util.Collection)): untimed overload, successful result, and cancelling incomplete tasks.
- [Java SE API — `ExecutorService.invokeAny` with timeout](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#invokeAny(java.util.Collection,long,java.util.concurrent.TimeUnit)): timeout and exceptions.
- [Java SE API — `Callable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): task with result and capability to throw exceptions.
- [Java SE API — `ExecutorCompletionService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): collecting results in task completion order.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): status, retrieving results, and requesting task cancellation.
