# Memory Visibility Guarantees After Future.get Completes

`Callable` and `Future` let one thread hand off work to an executor and receive results from the executing thread. Beyond waiting for a result, `Future.get()` also carries important significance for the **Java Memory Model (JMM)**: actions taken by the asynchronous computation happen-before actions subsequent to the corresponding `get()` in the result-receiving thread.

This guarantee allows the submitting thread to read state written by the task before completion, even when those fields are not declared `volatile`. However, it does not turn every returned object into an immutable one, does not protect ongoing changes after the task completes, and does not apply in the way programmers often infer from `isDone()` or a timeout.

This lesson focuses on using `Future`'s memory consistency contract: publishing input data upon submit, reading results after `get()`, handling failed or cancelled tasks, understanding limits of mutable objects, and designing tests that do not rely on delays.

## 1. Future's Memory Contract

Since Java 5, `Future<V>` represents the result of an asynchronous task. A thread calling `get()` may have to wait for the task to complete; after the result is returned, it can use data produced by the task under the API's memory contract.

`Future`'s memory consistency contract states:

> Actions taken by the asynchronous computation happen-before actions subsequent to the corresponding `Future.get()` in another thread.

Interpretation:

- The task performs write operations while running.
- The task completes and the result is published through `Future`.
- The receiving thread calls `get()` and obtains the result.
- Read operations after `get()` can observe memory effects of the task that occurred before task completion under the happens-before relationship.

This is a synchronization guarantee explicitly documented in the API, independent of whether the thread pool runs on the same CPU.

```text
Thread submitter                     Worker thread
----------------                     -------------
prepare input
    |
    | submit(task)
    |  happens-before
    +--------------------------------> execute Callable.call()
                                       write result fields
                                       return result
    <--------------------------------+
    | Future.get() returns
    |
    v
read result fields

Các hành động trong task
    happens-before
các hành động sau Future.get() trả kết quả
```

This diagram represents two directions of memory relationships:

1. Under the `ExecutorService` contract, actions in the submitting thread prior to submit happen-before actions in the executed task.
2. Under the `Future` contract, actions of the asynchronous computation happen-before actions subsequent to `Future.get()` in the receiving thread.

Thus, `submit()` and `get()` form a useful data-publication boundary for producer/worker/consumer patterns.

## 2. Example: Reading Non-Volatile Fields After Future.get

Suppose a task builds a report with multiple fields. The calling thread submits the task, waits on `get()`, and then reads the result:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureVisibilityDemo {
    static final class Report {
        int total;
        String status;
    }

    public static void main(String[] args) throws Exception {
        final int input = 40;
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Report> future = executor.submit(
                    new Callable<Report>() {
                        public Report call() {
                            Report report = new Report();
                            report.total = input + 2;
                            report.status = "READY";
                            return report;
                        }
                    });

            Report report = future.get();
            System.out.println(report.total);  // 42
            System.out.println(report.status); // READY
        } finally {
            executor.shutdown();
        }
    }
}
```

In the example:

- `Report.total` and `Report.status` do not need to be declared `volatile` solely to publish values written in the task to the thread reading after `future.get()`.
- `get()` returns after the computation completes normally; field writes before the task completes happen-before reads after `get()`.
- `Future<Report>` holds a typed result, so the caller does not have to cast from `Object`.
- The `input` variable is `final` so it can be used by the anonymous inner class under Java 5 syntax.

**Condition:** no other thread concurrently modifies `report.total` or `report.status` after the task completes. `Future.get()` publishes state created prior to completion; it does not automatically synchronize future modifications.

### 2.1. No Need to Add volatile Solely to Read Completed Results

This example does not need:

```java
static final class Result {
    int value;
}

// Callable ghi result.value rồi return result.
// Caller gọi Future.get(), sau đó đọc result.value.
```

If all writes are performed inside the task before completion and the caller only reads after `get()`, the happens-before relationship has already published the data. Adding `volatile` to every field is usually unnecessary for this result-passing path.

That **does not mean volatile is useless in result objects**. If multiple threads continue updating the same fields after returning the result, an appropriate synchronization mechanism is needed for subsequent updates.

## 3. ExecutorService.submit Also Publishes Input Data

The memory relationship does not only go from worker back to caller. The `ExecutorService` contract specifies that actions in a thread prior to submitting a `Runnable` or `Callable` happen-before actions in that task.

Example:

```java
final class Request {
    String customerId;
    int quantity;
}

final Request request = new Request();
request.customerId = "C-100";
request.quantity = 3;

Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        // Các giá trị đã thiết lập trước submit được công bố cho task.
        return request.quantity;
    }
});

Integer quantity = future.get();
```

Fields assigned before `submit()` are published to the task under the executor's memory consistency effect. It is unnecessary to mark every input field `volatile` just to pass data that remains immutable after submission.

However, if the submitting thread continues modifying `request` concurrently while the task reads it, that is a different interaction. The pre-submit relationship only publishes operations occurring before submit; it does not protect concurrent or post-submit writes.

### 3.1. Choose One of Two Data Ownership Contracts

To avoid races on inputs:

- **Transfer of ownership:** after submit, the caller does not modify the input object until the task finishes.
- **Snapshot:** create a suitable copy before submit so the task uses dedicated data.

With nested mutable objects, copying only the outermost reference does not necessarily create an independent snapshot. Consider inner mutable elements and their ownership.

## 4. Complete Happens-Before Chain: Preparing, Executing, and Reading Results

For a task submitted via `ExecutorService` and retrieved via `Future.get()`, one can reason:

```text
Submitter thread:
  write input fields
       |
       | program order
       v
  executor.submit(callable)
       |
       | memory consistency effect
       v
Worker thread:
  Callable.call()
  read input fields
  write output fields
  complete computation
       |
       | Future memory consistency effect
       v
Submitter thread:
  Future.get() returns
  read output fields
```

This chain has two boundaries:

1. **Before the task:** submit publishes actions that occurred before sending the task to the worker.
2. **After the task:** `get()` publishes actions inside the task to the result-receiving thread.

Because of this, an asynchronous pipeline can pass data between stages without manually creating `volatile` flags solely to signal task completion.

Do not infer that `submit()` synchronizes changes occurring after the call, or that `get()` makes other threads see subsequent changes. Each HB edge only covers actions lying properly before and after the contract boundary.

## 5. get() Differs from isDone(): Status Check Does Not Replace Retrieving Results

`Future.isDone()` returns `true` when the task has completed, whether normally, via exception, or via cancellation. This method is useful for checking status, yet does not replace the result-retrieval operation.

```java
if (future.isDone()) {
    // Chưa lấy kết quả hoặc exception.
    // Gọi get() để nhận kết quả và sử dụng hợp đồng publication.
    Integer result = future.get();
}
```

When you need to read the result and rely on `Future`'s memory consistency guarantee, call `get()`. Do not design a data-publication mechanism by merely polling `isDone()` and then reading a shared variable without separate synchronization.

### 5.1. Polling isDone Is Not the Preferred Waiting Way

The following pattern is usually unnecessary:

```java
while (!future.isDone()) {
    // Lặp và kiểm tra liên tục.
}
Integer result = future.get();
```

Busy loops waste CPU and offer no benefit over calling `get()` if the caller can wait. If bounded waiting is needed, use `get(timeout, unit)`; if reacting when multiple tasks complete is needed, consider `CompletionService` or an appropriate API.

`isDone()` is suitable for UI status displays, observing progress, or logic branches that do not need the result immediately. It is not a synchronization primitive to guard an arbitrary data protocol.

## 6. get() Can Wait, Return Results, or Throw Exceptions

`Future.get()` has three important outcome categories:

| Task state | Behavior of `get()` | Meaning |
| --- | --- | --- |
| Completed normally | Returns result of type `V` | Caller can read the result after receiving it |
| Completed with exception | Throws `ExecutionException` | Root cause is in `getCause()` |
| Cancelled | Throws `CancellationException` | No normal result to receive |

Additionally, if the waiting thread is interrupted, `get()` can throw `InterruptedException`. This is a state of **the waiting thread**, distinct from an exception thrown by the task.

### 6.1. Task Failed: Reading the Cause from ExecutionException

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        throw new IllegalStateException("invalid input");
    }
});

try {
    Integer result = future.get();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Task failed: " + cause);
}
```

When `get()` reports `ExecutionException`, the computation completed abnormally. Actions the task performed before throwing the error belong to the completed computation; the caller can handle the error after `get()` returns the exception. Do not confuse `ExecutionException` with `IllegalStateException` thrown directly by the thread calling `get()`.

### 6.2. InterruptedException Belongs to the Waiting Thread

```java
try {
    Integer result = future.get();
    use(result);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Chuyển tín hiệu dừng lên tầng gọi hoặc kết thúc xử lý.
} catch (java.util.concurrent.ExecutionException ex) {
    handleTaskFailure(ex.getCause());
}
```

When `get()` is interrupted while waiting, the caller did not receive a normal result. If not propagating `InterruptedException` upward, restore interrupt status so higher layers can still recognize the stop signal.

## 7. get(timeout, unit): Timeout Does Not Mean the Task Stopped

The timed overload keeps the caller from waiting indefinitely:

```java
try {
    Integer result = future.get(2, java.util.concurrent.TimeUnit.SECONDS);
    use(result);
} catch (java.util.concurrent.TimeoutException ex) {
    // Chưa có kết quả trong 2 giây.
}
```

If `get(timeout, unit)` returns a result, the caller receives the completed result and benefits from `get()`'s memory consistency guarantee. If it throws `TimeoutException`, the task may still be running; timeout only states that the caller did not receive a result within the deadline.

Do not treat timeout as a cancel command:

- The task may still continue and write data after the caller has timed out.
- The caller can decide to wait longer, cancel the task, or return a pending status.
- If cancelling, consider whether `cancel()` succeeded and whether the task cooperates with interrupts.
- Do not close resources the task may still be using merely because `get(timeout)` timed out.

### 7.1. Timeout Then Calling get Again

```java
try {
    Integer result = future.get(100, TimeUnit.MILLISECONDS);
    use(result);
} catch (TimeoutException firstTimeout) {
    // Có thể chờ thêm theo chính sách khác.
    Integer result = future.get(2, TimeUnit.SECONDS);
    use(result);
}
```

If the second `get()` returns a result, actions after that call are guaranteed under the Future contract. Do not rely on the timing of the first timeout to read result variables that the task might still be updating.

## 8. cancel and Limitations of the Publication Guarantee

`Future.cancel(mayInterruptIfRunning)` requests cancelling a task:

- `cancel(false)` does not request interrupting a running task; it can cancel an unstarted task.
- `cancel(true)` may send an interrupt to the executing thread if the task is running.
- Returning `true` means the cancellation request was accepted in terms of Future state, not guaranteeing running code stopped immediately.
- `get()` on a cancelled Future throws `CancellationException`.

An easy misconception: if `cancel(true)` occurs while the task is running, `get()` may throw `CancellationException` before task code actually exits. The task may still be running while handling the interrupt and continuing to perform cleanup operations.

Therefore:

- Do not treat `get()` throwing `CancellationException` as proof that all side effects of the task have finished.
- If confirmation that the worker stopped is needed, design a separate completion signal with an explicit contract, or manage executor/task lifecycles appropriately.
- Do not read mutable state that the task may still write after cancellation without separate synchronization.

Example of a task cooperating with interruption:

```java
Callable<Void> task = new Callable<Void>() {
    public Void call() throws Exception {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
            }
            return null;
        } finally {
            releaseResources();
        }
    }
};
```

Tasks should have interrupt check points, use blocking APIs that respond to interrupts, and release resources in `finally`. Do not use `Thread.stop()` to force termination; that is not a safe way to manage cancellation in modern Java.

## 9. Future Publishes Data, It Does Not Make Results Immutable

`Future.get()` returns a reference to the result object. It does not automatically create a deep copy:

```java
final class MutableReport {
    int total;
}

Future<MutableReport> future = executor.submit(
        new Callable<MutableReport>() {
            public MutableReport call() {
                MutableReport report = new MutableReport();
                report.total = 10;
                return report;
            }
        });

MutableReport report = future.get();
report.total = 20; // Caller có thể sửa object nếu API cho phép.
```

After `get()`, the caller sees the value `total = 10` that the task wrote before completing. Yet `MutableReport` is still a mutable object; the caller can modify it, and if it is further shared with other threads, synchronization is needed for those reads/writes.

### 9.1. Designing Immutable Results

A simple approach is creating results with only `final` fields, providing no setters, and not exposing mutable references:

```java
final class ReportResult {
    private final int total;
    private final String status;

    ReportResult(int total, String status) {
        this.total = total;
        this.status = status;
    }

    int total() {
        return total;
    }

    String status() {
        return status;
    }
}
```

Immutable objects reduce synchronization needs after publication. If the result contains collections or mutable objects, copy appropriately or return an immutable representation; merely marking a reference field `final` does not make the object it points to immutable.

### 9.2. Do Not Let Results Escape Before the Future Completes

If a task saves the result object into a static variable or external callback before `call()` completes, other threads may observe the object through another shared path unprotected by `Future.get()`.

Choose one clear publication path:

- Return the result via `Future` and read after `get()`.
- Pass the result through a concurrent queue with a memory consistency contract.
- Publish via a volatile reference or the same monitor/lock.

Do not simultaneously return via Future and read early through an ordinary variable assuming both paths carry the same guarantees.

## 10. FutureTask Also Follows the Future Contract

`FutureTask<V>` is an implementation of `RunnableFuture<V>`: it can be executed by a thread or executor and allows retrieving the result via `get()`.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.FutureTask;

Callable<String> callable = new Callable<String>() {
    public String call() {
        return "completed";
    }
};

FutureTask<String> task = new FutureTask<String>(callable);
Thread worker = new Thread(task);
worker.start();

String result = task.get();
System.out.println(result); // completed
```

`FutureTask` provides Future's state and completion mechanism. When `get()` returns a result, the caller gets `Future`'s memory consistency guarantee. There is no need to add a regular flag manually to announce that the task finished.

`FutureTask` also supports `cancel()`; the caveats regarding cancellation and whether the task actually stopped in Section 8 still apply.

## 11. Using Future to Test Publication Properly

A test can verify data returned by a task without adding `sleep`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class FuturePublicationCheck {
    static final class State {
        int code;
        String message;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<State> future = executor.submit(new Callable<State>() {
                public State call() {
                    State state = new State();
                    state.code = 200;
                    state.message = "OK";
                    return state;
                }
            });

            State state = future.get();
            if (state.code != 200 || !"OK".equals(state.message)) {
                throw new AssertionError("Incorrect task result");
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

This test confirms:

- The task completed normally.
- The result was retrieved through Future.
- The caller observed the fields set by the task before returning.

It does not prove that an arbitrary shared variable outside Future is also safe. If a test harness adds latches or synchronized blocks around the data path, identify the HB edges created by the harness before drawing conclusions about production mechanisms.

## 12. Common Confusions

| Confusion | Reality | How to handle |
| --- | --- | --- |
| `get()` only retrieves the return value | `get()` is also a memory consistency boundary | Read task-written data after `get()` completes |
| `isDone()` is equivalent to `get()` | `isDone()` only reports status; does not fetch result/exception | Call `get()` when needing the result and publication guarantee |
| `get(timeout)` timing out means task stopped | Task may continue running | Handle timeout separately; only cancel when policy requires |
| `cancel(true)` kills thread immediately | It requests an interrupt, task must cooperate | Check interrupts and release resources |
| `CancellationException` proves task exited | Future may become cancelled before task code exits | Have a separate stop signal if termination confirmation is required |
| Result fields must be volatile | `get()` publishes task operations prior to completion | Do not add volatile just to replace an already-existing HB edge |
| `get()` makes returned object immutable | It returns a reference; object can still be mutable | Use immutable results or synchronize subsequent modifications |
| Submit also publishes post-submit modifications | Only pre-submit actions are published to the task per contract | Do not concurrently modify input after submit |
| `ExecutionException` is an error of the thread calling get | It wraps errors thrown by the task | Read `getCause()` and handle the original error |
| `InterruptedException` is a task error | It reports the waiting thread was interrupted | Propagate exception or restore interrupt |
| Future completed means executor terminated | Future only represents one task | Manage executor shutdown/await separately |

## 13. Practice Exercises

### Exercise 1 — Can Non-Volatile Fields Be Read?

A `Callable` creates an object with field `int value`, assigns `value = 42`, and returns the object. A thread calls `Future.get()` and reads `value`. Does `value` need to be declared volatile just to be read after `get()`?

**Answer:** no. Actions inside the task before completion happen-before actions after the corresponding `get()`. If no other thread modifies the field after the task completes, the caller reads the published value.

### Exercise 2 — Is isDone Enough?

Thread A polls `future.isDone()`. When seeing `true`, it reads an ordinary variable that the task updated.

**Answer:** do not use `isDone()` as an arbitrary data publication mechanism. Call `future.get()` to retrieve the result and rely on Future's memory consistency contract; if reading via another shared path, separate synchronization is needed.

### Exercise 3 — Does Timeout Stop the Task?

`future.get(100, MILLISECONDS)` throws `TimeoutException`. The caller closes the database connection that the task is using.

**Answer:** unsafe if the task is still running. Timeout does not automatically cancel the task. Decide to wait further or cancel per policy, confirming the task has stopped before closing resources it is still using.

### Exercise 4 — Cancellation and Future.get

A task is running; the caller calls `future.cancel(true)`. Then `future.get()` throws `CancellationException`. Can we conclude `finally` inside the task has finished running?

**Answer:** no. The Future may report cancelled before the worker actually exits. If confirmation that cleanup finished is needed, use a separate completion signal or manage termination at the executor/task level.

### Exercise 5 — Mutable Result

A task returns `List<String>` and the caller receives it via `get()`. Another thread keeps modifying the list while the caller reads it. Does Future protect the list from races?

**Answer:** no. Future publishes state prior to task completion; it does not make the list immutable and does not synchronize later changes. Return an immutable snapshot/collection or use an appropriate synchronization mechanism/concurrent collection.

## Key Takeaways

- Actions of an asynchronous computation happen-before subsequent actions following the corresponding `Future.get()` in the receiving thread.
- `ExecutorService.submit()` publishes actions in the submitting thread prior to submit to the task; `Future.get()` publishes actions of the task prior to completion.
- After `get()` returns the result, the caller can read state written by the task without adding `volatile` solely for that result-passing path.
- `isDone()` does not replace `get()` when needing to retrieve results and rely on the memory consistency contract; timeout does not mean the task stopped.
- `ExecutionException`, `CancellationException`, and `InterruptedException` represent different situations; handle the exact cause and interrupt status properly.
- `cancel(true)` only requests an interrupt; the task must stop cooperatively. A cancelled Future does not necessarily mean worker code has exited.
- Future publishes references and state prior to completion; it does not turn mutable objects into immutable ones and does not protect subsequent modifications.
