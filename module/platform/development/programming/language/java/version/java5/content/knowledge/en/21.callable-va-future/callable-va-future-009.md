# FutureTask Combining Runnable and Future

## 1. One Object That Can Both Run and Retrieve Results

Normally, Java distinguishes two roles:

- **Runnable** describes work that can run via the run() method, without returning a result through the method signature.
- **Future<V>** represents a result that will be available in the future, allowing status checks, waiting for results, or requesting cancellation.
- **Callable<V>** describes a computation that can return a value and throw checked exceptions.

**FutureTask<V>** combines the ability to run and the ability to hold a result. It implements **RunnableFuture<V>**, and RunnableFuture extends both Runnable and Future<V>. Therefore, the same FutureTask object can be handed to a thread or executor to run, while also being retained to retrieve the result, check errors, and cancel work.

This is an API from Java 5 that remains practical in modern Java, especially when you need to represent a computation with a result while actively controlling how it runs. The lesson focuses on the relationship between Callable, Runnable, Future, and FutureTask, the single-run lifecycle, exception handling, cancellation, interrupts, and memory consistency.

After this lesson, you can:

- Explain that FutureTask<V> is a RunnableFuture<V> and can be used on both sides.
- Choose the appropriate constructor with Callable<V> or Runnable plus a predetermined result.
- Run FutureTask using Thread or ExecutorService.execute().
- Use get(), get(timeout, unit), isDone(), isCancelled(), and cancel() with proper semantics.
- Distinguish computation errors, wait timeouts, and task cancellation.
- Understand done(), single-execution semantics, and the limits of runAndReset().
- Explain the happens-before relationship when another thread calls FutureTask.get().
- Know when to use FutureTask and when the CompletableFuture API is more suitable.

## 2. Foundational Types: Runnable, Callable, Future, and RunnableFuture

| Type | Role | Main method | Has return result? |
| --- | --- | --- | --- |
| Runnable | Describes runnable work | void run() | No |
| Callable<V> | Describes computation with a result | V call() throws Exception | Yes |
| Future<V> | Handle representing a future result | get(), cancel(), isDone() | Provides a way to retrieve the result |
| RunnableFuture<V> | Combines runnable task with result handle | run() along with Future methods | Yes |
| FutureTask<V> | Concrete implementation of RunnableFuture<V> | run(), get(), cancel() | Yes |

Relationship diagram:

~~~text
              Runnable                 Future<V>
                  \                       /
                   \                     /
                    +-- RunnableFuture<V>+
                              |
                              v
                         FutureTask<V>
                              ^
                              |
                         Executor / Thread
                         gọi run() để chạy
~~~

Callable<V> is not a parent interface of FutureTask. Instead, FutureTask's constructor takes a Callable<V> as the computation. Then FutureTask itself acts as a RunnableFuture<V>.

Simple example:

~~~java
Callable<Integer> computation = () -> 20 + 22;
FutureTask<Integer> task = new FutureTask<>(computation);

// FutureTask là Runnable:
new Thread(task).start();

// FutureTask đồng thời là Future:
Integer result = task.get();
System.out.println(result); // 42
~~~

The task object is both passed to the Thread(Runnable) constructor and has get() called on it to retrieve the result. There is no need to create a separate wrapper to hold the Callable and another object to hold the Future state.

## 3. Two Common Constructors

FutureTask<V> provides two ways to construct a task:

~~~java
FutureTask(Callable<V> callable)
FutureTask(Runnable runnable, V result)
~~~

### 3.1. Use Callable When the Computation Produces a Result

~~~java
Callable<String> callable = () -> {
    // Thực hiện công việc có thể ném checked exception.
    return "report-ready";
};

FutureTask<String> task = new FutureTask<>(callable);
~~~

When completing normally, the value returned from call() becomes the result of the FutureTask. If the computation throws an exception, that result is stored as a failure; the thread retrieving the result will receive ExecutionException from get().

### 3.2. Use Runnable When You Want to Attach a Fixed Result

~~~java
Runnable runnable = () -> saveAuditRecord();

FutureTask<String> task =
        new FutureTask<>(runnable, "AUDIT_SAVED");
~~~

Runnable does not return a result. The second constructor lets you supply a separate result value, which is returned when run() completes normally. This value is not a result returned by Runnable.run(); it is the result passed when creating the FutureTask.

### 3.3. Which Constructor to Choose?

| Need | Constructor |
| --- | --- |
| Compute and return a value produced inside the task | FutureTask<>(Callable<V>) |
| Run a side effect and only need a fixed result upon completion | FutureTask<>(Runnable, V) |
| Run a task needing neither a result nor a Future handle | Can use Runnable directly with Executor |

Do not use the Runnable constructor with a dummy result just to turn every task into a Callable. Choose the type that accurately expresses the contract of the work.

## 4. How Is FutureTask Executed?

Because FutureTask implements Runnable, it can be handed to a Thread:

~~~java
FutureTask<Integer> task = new FutureTask<>(() -> 6 * 7);
Thread worker = new Thread(task, "calculation-worker");
worker.start();

Integer result = task.get(); // 42
~~~

Or handed to an executor:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.FutureTask;

public final class FutureTaskExecutorDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        FutureTask<Integer> task = new FutureTask<>(() -> 6 * 7);

        try {
            executor.execute(task);
            System.out.println(task.get()); // 42
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Here execute(task) is used because FutureTask is already a RunnableFuture. The executor accepts it as a runnable task; the caller retains the task object itself to retrieve the result.

### Why Does the Example Use execute Instead of submit?

ExecutorService.submit(Runnable) also accepts FutureTask, since FutureTask is a Runnable. However, submit creates/returns an outer Future handle for running that Runnable. If you call:

~~~java
FutureTask<Integer> task = new FutureTask<>(() -> 42);
Future<?> outer = executor.submit(task);
~~~

then there are two different handles:

- task.get() returns the Integer 42 of the computation inside FutureTask.
- outer.get() only waits for the Runnable task to finish; the value of the outer Future is typically null because the chosen overload is submit(Runnable).

This approach is not invalid, but easily causes confusion. When you have created a FutureTask yourself and want to use its own result, executor.execute(task) is clearer.

## 5. Lifecycle: FutureTask Is a One-Shot Computation

FutureTask is designed to represent a computation with a completion state. A single run can:

- Complete normally and store the result.
- Complete abnormally because the computation threw an exception.
- Be cancelled before or while running.

Conceptual model:

~~~text
                  NEW
                   |
                   | run()
          +--------+---------+
          |                  |
          v                  v
      COMPLETED           RUNNING
          |                  |
          |            +-----+------+
          |            |            |
          |            v            v
          |        SUCCESS       FAILURE
          |            |            |
          +------------+------------+
                       |
                       v
                 TERMINAL STATE

          cancel() có thể chuyển task chưa
          hoàn tất sang trạng thái CANCELLED.
~~~

The diagram is a learning model, not the JDK's public list of internal states. What to rely on in the API is:

- isDone() returns true when the computation has finished, including normal completion, completion with exception, or cancellation.
- isCancelled() indicates the Future was cancelled.
- get() retrieves the result if completed normally; if failed or cancelled, it reports the corresponding error.
- Calling run() multiple times does not make the computation execute again after FutureTask has already finished or been claimed by a thread to run.

If two threads call run() simultaneously on one FutureTask, internal mechanisms ensure the computation is not executed twice as two independent runs. A FutureTask is not a reusable task queue for infinite repeated runs.

## 6. Retrieving the Result with get()

get() waits for the computation to complete and returns the result:

~~~java
FutureTask<String> task =
        new FutureTask<>(() -> "document-created");

new Thread(task).start();

String result = task.get();
System.out.println(result);
~~~

If the task has not started or is running, the caller may have to wait. If it has completed normally, get() returns the same stored result. Multiple calls to get() after completion can all receive the same result; FutureTask does not consume the result like dequeuing an item from a queue.

Important exceptions:

| Situation | Result of get() |
| --- | --- |
| Task completes normally | Returns value V |
| Task computation throws an exception | Throws ExecutionException, cause in getCause() |
| Task is cancelled | Throws CancellationException |
| Thread waiting on get is interrupted | Throws InterruptedException |

InterruptedException here means the thread waiting for the result was interrupted. It does not automatically mean the computation was cancelled. If the application wants to cancel the task, call cancel(...) according to separate policy.

## 7. get(timeout, unit): Limiting Wait Time

A caller may not want to wait indefinitely:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    String result = task.get(2, TimeUnit.SECONDS);
    System.out.println(result);
} catch (TimeoutException e) {
    System.out.println("Computation chưa hoàn tất trong thời hạn chờ");
}
~~~

Timeout only limits how long the caller waits for the result. If two seconds pass without the task finishing:

- get(timeout, unit) throws TimeoutException.
- FutureTask does not automatically transition to cancelled.
- The computation may continue running.
- The caller can wait again, continue processing, or call cancel(true) if business logic decides to cancel.

Do not confuse get's timeout with task execution timeout. To bound work duration, design cancellation, timeouts on I/O operations, and deadlines at the business layer.

## 8. Computation Exceptions Are Propagated Through Future

An important advantage of FutureTask is that errors occurring in the worker thread can be observed by the caller via get():

~~~java
FutureTask<Integer> task = new FutureTask<>(() -> {
    throw new IllegalStateException("invalid input");
});

new Thread(task).start();

try {
    Integer value = task.get();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.out.println(cause.getClass().getSimpleName());
    System.out.println(cause.getMessage());
}
~~~

The caller receives ExecutionException; the original exception is in getCause(). This enables the coordinating thread to handle errors without the task having to print to the console itself or share a mutable error variable.

Distinguish:

- **Task error:** saved by FutureTask and observed via ExecutionException.
- **Waiting error:** InterruptedException or TimeoutException originating from the get operation.
- **Task cancelled:** CancellationException when retrieving the result.
- **Configuration or submission error:** for example, an already-shutdown executor may reject the task with RejectedExecutionException before the computation executes.

Do not catch ExecutionException and ignore it. Log the cause in a controlled way, translate into an appropriate business error, or perform a retry if the operation is idempotent and retry policy allows.

## 9. Cancellation and the Meaning of cancel(true)

FutureTask.cancel(boolean mayInterruptIfRunning) requests cancelling the computation:

~~~java
boolean cancelled = task.cancel(true);
~~~

- cancel(false) does not request interrupting a running thread. If the task has not started, it can be prevented from running; if already running, the code may continue while the Future carries the cancelled state.
- cancel(true) requests interrupting the running thread if the implementation can identify the executing worker. The task must cooperate with interrupts.
- If the task has already completed or been cancelled, a new cancel call may return false.
- After successful cancellation, isCancelled() and isDone() return true; get() throws CancellationException.

**Interrupt is not a mechanism to forcibly terminate a thread.** If the computation does not check interrupts and does not call interrupt-supporting blocking APIs, it may continue performing side effects after FutureTask has been cancelled in terms of state.

Example of a cooperatively cancellable task:

~~~java
Callable<Integer> work = () -> {
    int total = 0;
    while (!Thread.currentThread().isInterrupted()) {
        total += processOneBatch();
        if (batchLimitReached(total)) {
            break;
        }
    }
    return total;
};
~~~

If the task catches InterruptedException, it should clean up resources and exit per contract; if unable to propagate the exception outward, it usually needs to restore the interrupt status via Thread.currentThread().interrupt() before exiting. Do not clear the interrupt flag and continue an infinite loop.

Calling cancel(true) also does not guarantee rolling back side effects that already occurred. For payments, file writes, or remote service calls, design idempotency, transactions, and compensation separately; cancellation is only a thread-execution control signal.

## 10. done(): Hook When FutureTask Transitions to a Terminal State

FutureTask allows subclasses to override the done() method. This hook is invoked when the computation completes, fails, or is cancelled:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.FutureTask;

final class LoggingFutureTask<V> extends FutureTask<V> {
    LoggingFutureTask(Callable<V> callable) {
        super(callable);
    }

    @Override
    protected void done() {
        if (isCancelled()) {
            System.out.println("Task was cancelled");
        } else {
            System.out.println("Task reached a terminal state");
        }
    }
}
~~~

done() is useful for bookkeeping, metrics, or signaling completion. It is called on the thread completing the computation or the thread performing the cancellation; therefore:

- Keep the hook short; do not perform long I/O or wait for other tasks.
- Do not assume the hook always runs on a fixed worker thread.
- Do not use the hook as a guarantee that the task succeeded; check status or read the result if distinguishing success from failure is needed.
- If retrieving the result inside done(), the Future is already in a terminal state so get() will not wait on computation; however, ExecutionException and CancellationException still must be handled.

In many applications, subclassing FutureTask is unnecessary. Only use done() when there is a bookkeeping need tied directly to the task's lifecycle with a clear contract.

## 11. runAndReset(): Extension Case, Not a Normal Rerun Way

FutureTask has a protected runAndReset() method intended for subclasses. It executes the computation without saving the result as a completed state; if it runs successfully without being cancelled, the task can return to a state ready for a subsequent execution.

This mechanism serves specialized designs such as a computation triggered repeatedly by a subclass. It is not a public API for callers to arbitrarily rerun an already-completed FutureTask.

Remember:

- runAndReset() is protected, not called directly from ordinary user code.
- The run's outcome is not published through get() like a completed Future.
- If the computation fails or the task is cancelled, the state does not simply revert as before.
- Subclasses must design triggering, synchronization, and the repetition lifecycle carefully.

For periodic work in modern applications, usually consider ScheduledExecutorService instead of building a repetition mechanism based on runAndReset(). Choosing a higher-level API makes timing, cancellation, and shutdown contracts clearer.

## 12. Memory Consistency: get() Establishes a Happens-Before Relationship

Future is not just a storage box for a result. Future's memory consistency contract specifies that:

> Actions taken by the computation happen-before actions subsequent to the corresponding Future.get() call in another thread.

Example:

~~~java
final class ResultBox {
    int value;
    String label;
}

FutureTask<ResultBox> task = new FutureTask<>(() -> {
    ResultBox result = new ResultBox();
    result.value = 42;
    result.label = "ready";
    return result;
});

new Thread(task).start();

ResultBox result = task.get();
System.out.println(result.value); // 42
System.out.println(result.label); // ready
~~~

Writes to the result object inside the computation happen-before reads after get() returns under Future's happens-before relationship. The thread receiving the result can observe updates made before the computation completed.

This does not make the result object immutable or forever thread-safe. If the caller shares result with other threads and multiple threads continue modifying fields, a suitable synchronization protocol is still required. Future's relationship guarantees publication of the completed result, not automatic protection of all subsequent changes.

If the caller does not call get() or use another synchronization mechanism, do not deduce that just because the worker printed "done", all shared data has been safely published.

## 13. FutureTask Is Thread-Safe, Yet Data Inside the Task Must Still Be Protected

FutureTask coordinates its own state safely across multiple threads. That does not make objects accessed by the computation automatically thread-safe.

~~~java
List<String> shared = new ArrayList<>();

FutureTask<Void> first = new FutureTask<>(() -> {
    shared.add("A");
    return null;
});

FutureTask<Void> second = new FutureTask<>(() -> {
    shared.add("B");
    return null;
});
~~~

If the two tasks run concurrently, the two modifications to ArrayList are unprotected and can race. Giving each task its own FutureTask does not synchronize the shared collection.

Options include:

- Collect independent results through each Future and merge them on the coordinating thread.
- Use an appropriate concurrent collection.
- Guard operations with the same monitor or Lock.
- Avoid sharing mutable state between computations.

Furthermore, do not submit subtasks into the same pool and wait for their Futures when all workers are already occupied by parent tasks. This situation can cause thread starvation or deadlock. FutureTask does not expand the pool itself or guarantee that a waiting task will be assigned a worker.

## 14. Comparing FutureTask with CompletableFuture

CompletableFuture was added in Java 8 and is the modern API for composing asynchronous computations. FutureTask remains useful when you want a task object that is both runnable and has a Future handle, yet the two APIs have different goals.

| Criterion | FutureTask<V> | CompletableFuture<V> |
| --- | --- | --- |
| Role | Runnable + Future for a single computation | Future + CompletionStage, supports processing chains |
| Execution | Call run() or pass to Thread/Executor | Typically uses supplyAsync()/runAsync() or manual completion |
| Result | One final result, retrieved via get() | Can chain multiple stages, transform, and combine results |
| Callback | Has done() hook when subclassed | Has stages such as thenApply(), thenCompose(), whenComplete() |
| Manual completion | No public API equivalent to complete(value) | Has complete()/completeExceptionally() |
| Rerunning | One-time computation; runAndReset() is only for specialized subclasses | Each stage has its own lifecycle; new pipelines can be constructed |
| Best fit | Integrating a Runnable/Callable with a Future handle | Asynchronous pipelines, combining multiple results, callbacks, and per-stage error handling |

CompletableFuture example:

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> result =
        CompletableFuture.supplyAsync(() -> 20 + 22)
                .thenApply(value -> value * 2);

System.out.println(result.join()); // 84
~~~

Do not convert every FutureTask to CompletableFuture just because the API is newer. If you need a specific task that can be handed directly to an executor with a handle to cancel/get, FutureTask expresses that well. If you need a pipeline with multiple dependent steps or combining multiple asynchronous sources, CompletableFuture is usually a better fit.

## 15. Common Mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Thinking FutureTask is only a Future | Misses out on handing it directly to Thread/Executor | Remember FutureTask implements RunnableFuture |
| Calling get() immediately after creating the task without running it | Caller may wait indefinitely | Ensure the task is handed to a thread/executor or run() is called |
| Calling submit(task) and reading the wrong outer Future | outer.get() usually returns null with the Runnable overload | Use execute(task) and read task.get() when wanting FutureTask's result |
| Thinking get's timeout automatically cancels the task | Computation may continue running | Call cancel per policy and design tasks to cooperate with interrupts |
| Thinking cancel(true) forcibly stops the thread | Task may ignore interrupts and continue side effects | Check interrupts, use interruptible APIs, and clean up |
| Ignoring ExecutionException | Loses the actual computation error | Read getCause() and handle per contract |
| Swallowing InterruptedException | Loses the calling thread's cancellation/wait signal | Propagate or restore interrupt status |
| Reusing FutureTask as a repeating task | Subsequent run() calls do not execute a new computation | Create a new FutureTask or use an appropriate scheduling API |
| Overriding done() and performing long I/O | Holds the completing/cancelling thread for a long time | Keep the hook short and offload heavy work to another executor when needed |
| Thinking FutureTask protects shared objects | Tasks can still race on shared collections/fields | Use locks, atomics, or concurrent collections |
| Thinking FutureTask runs automatically when created | Constructor only sets up the computation and initial state | Call run() or hand it to an executor/thread |

## 16. Practice Exercises

An application needs to calculate the sum of values in a data file. The work may take several seconds and needs to allow the caller to wait at most three seconds before deciding whether to keep waiting.

~~~java
Callable<Long> computation = () -> calculateFileTotal(file);
FutureTask<Long> task = new FutureTask<>(computation);

executor.execute(task);
~~~

**Questions:**

1. Why can task be passed directly to execute(Runnable)?
2. After the executor runs task, which API does the caller use to wait at most three seconds?
3. If get(3, TimeUnit.SECONDS) throws TimeoutException, is task automatically cancelled?
4. If the caller calls cancel(true), what must be present inside computation so it stops cooperatively?
5. If calculateFileTotal throws IOException, which exception does the caller receive from get()?
6. If task writes data into a result object before returning, which memory relationship guarantees the caller can read it after get()?
7. Why should you not call executor.submit(task) and assume the returned Future is a Future of type Long?

### Guided Answers

1. FutureTask<Long> implements RunnableFuture<Long>, and this interface extends Runnable and Future<Long>.
2. Use task.get(3, TimeUnit.SECONDS).
3. No. Timeout only ends the caller's wait; the task may continue running.
4. The task needs to check interrupts or use blocking/I/O operations supporting interrupts, while releasing resources in finally.
5. ExecutionException; the IOException cause is retrieved via getCause().
6. Actions of the computation happen-before actions following the corresponding Future.get() call.
7. submit(Runnable) is selected; the outer Future represents completion of the Runnable and typically has result null. Use execute(task) and read task.get() to get FutureTask's Long.

## 17. Checklist for Using FutureTask in Applications

Before introducing FutureTask into code:

1. **Choose the right task contract:** Use Callable if the computation produces a result; use Runnable + result if the result is predetermined.
2. **Determine who runs the task:** Direct Thread or ExecutorService; do not leave the task in the NEW state and forget to start it.
3. **Hold the right Future handle:** If creating FutureTask manually, use it directly to call get/cancel; avoid confusing it with the outer Future from submit(Runnable).
4. **Set a wait policy:** unbounded get or timed get; does timeout lead to cancellation or simply switching to another plan?
5. **Handle all exceptions:** InterruptedException, ExecutionException, CancellationException, and TimeoutException.
6. **Design cooperative cancellation:** The task must have interrupt check points and resource cleanup.
7. **Keep the done hook short:** Do not block the task-completing thread with heavy callbacks.
8. **Do not reuse arbitrarily:** One FutureTask represents one computation; create a new task for a new run.
9. **Protect shared state:** A thread-safe FutureTask does not make external data automatically thread-safe.
10. **Rely on memory consistency:** Use get or another synchronization mechanism to publish results to reading threads.
11. **Choose the right API:** FutureTask for a single runnable task; CompletableFuture for asynchronous pipelines; ScheduledExecutorService for scheduled execution.

FutureTask<V> is a useful bridge between a runnable computation (Runnable) and a waitable/retrievable result (Future<V>). Understanding its constructors, single-run lifecycle, error and cancellation handling, as well as the happens-before relationship of get(), helps design safe asynchronous code. This API remains suitable in modern Java when fine control over a specific task is needed; for multi-stage pipelines, consider higher-level abstractions instead of forcing FutureTask into every role.
