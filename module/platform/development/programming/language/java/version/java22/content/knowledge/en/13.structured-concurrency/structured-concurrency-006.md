# Error Propagation, Cancelling Remaining Tasks, and Proper Interruption Handling

## Scope and Version Used

This lesson belongs to the **Structured Concurrency** chapter of the **JAVA_VERSION_JAVA22** module, dedicated to learning features present in Java 22 that remain useful in modern Java. It focuses on three coupled responsibilities: surfacing subtask errors to the parent task, cancelling work that is no longer needed, and responding properly to thread interruption requests.

Structured Concurrency was already a preview API in Java 22; Java 22 was not the API's first appearance. The mechanism for managing a group of tasks with a bounded lifetime still applies, though the API changed across preview rounds. Context can be cross-checked in [Java 22's `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

**The reference milestone for this article is 2026-11-25. Examples use JDK 27**, where Structured Concurrency is still in its seventh preview. The article uses `StructuredTaskScope.open()` and Java 27's exception mechanism, not older preview API variants as templates for new code. This status is confirmed in [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

Unless noted otherwise, all explanations below use the default policy of `StructuredTaskScope.open()`: **all tasks must succeed; if one task fails, cancel the rest**.

## 1. Distinguishing Errors, Task Cancellation, and Interruption

Suppose a method building an offer summary needs to fetch price and check inventory concurrently. If price cannot be read, the combined result cannot be constructed successfully; the waiting inventory-check task is also no longer needed.

Three distinct events occur in this scenario:

| Event | Meaning |
| --- | --- |
| Price task fails | The subtask's invocation ends with an exception or error. |
| Scope is cancelled | The work group is requested to stop incomplete tasks. |
| Thread receives interruption | The thread is sent a cooperative signal to stop or cancel its current activity. |

A subtask failing does not mean the JVM threw that same exception directly onto the parent thread. Under JDK 27's default policy, the parent receives `ExecutionException` when calling `join()`, while the subtask's failure lies in `getCause()`.

Similarly, requesting cancellation does not mean every thread has stopped immediately. The scope sends interruptions to threads executing incomplete tasks; code in those tasks must respond to the signal. If they ignore interruption, closing the scope still has to wait.

The default contract and the relationship between cancellation, `join()`, and `close()` are described in [Java 27's `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

## 2. Error Propagation Flow Under the All-Must-Succeed Policy

On the success path, the parent forks tasks, calls `join()`, and then reads the results of succeeded tasks. On the failure path, the typical progression is:

```text
Parent task                    Price task              Inventory task
    │                               │                       │
    ├─ fork ───────────────────────>│                       │
    ├─ fork ───────────────────────────────────────────────>│
    ├─ join: wait for outcome       │                       │
    │                               └─ throws IOException   │
    │                                      │                │
    │                         scope records error & cancels │
    │                                      └─ interrupt ───>│
    │                                                       ├─ exits wait
    ├─ join throws ExecutionException                       ├─ cleans up
    ├─ close: waits for child threads to finish             └─ finishes
    └─ handles error after scope is closed
```

The diagram shows necessary relationships, not an absolute ordering between when `join()` throws and when the inventory task cleans up. The subtask may finish before the parent begins `close()`, or the parent may have to wait further.

The guarantee is that once `close()` has completed, the scope's subtask threads have finished. Therefore, place error handling for the whole operation **outside `try-with-resources`** if that layer needs to act after the task group has been cleaned up.

Under the default policy, the chosen error is that of the first failing task per the API contract. If multiple tasks fail close together, do not infer the chosen error from `fork` call order. Nor does the scope automatically provide a list containing all concurrent errors.

## 3. Complete Example: One Task Fails, Remaining Task Is Interrupted

The following example simulates price lookup failing while the inventory task waits on an event. `CountDownLatch` coordinates the example without guessing which task is scheduled first.

Save as `FailureCancellationDemo.java` in a learning environment with JDK 27:

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class FailureCancellationDemo {
    record Offer(String price, String inventory) {
    }

    static Offer loadOffer()
            throws InterruptedException, ExecutionException {
        CountDownLatch inventoryStarted = new CountDownLatch(1);

        try (var scope = StructuredTaskScope.open()) {
            var price = scope.fork(() -> loadPrice(inventoryStarted));
            var inventory = scope.fork(() -> loadInventory(inventoryStarted));

            scope.join();

            return new Offer(price.get(), inventory.get());
        }
    }

    static String loadPrice(CountDownLatch inventoryStarted)
            throws InterruptedException, IOException {
        inventoryStarted.await();
        throw new IOException("price-service-unavailable");
    }

    static String loadInventory(CountDownLatch inventoryStarted)
            throws InterruptedException {
        try {
            inventoryStarted.countDown();

            // Simulate a waiting operation with no result yet.
            // Nobody counts down this latch; interruption ends the wait.
            CountDownLatch inventoryResult = new CountDownLatch(1);
            inventoryResult.await();
            return "in-stock";
        } finally {
            System.out.println("inventory: đã dọn dẹp");
        }
    }

    public static void main(String[] args) {
        try {
            System.out.println(loadOffer());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.out.println("Luồng xử lý yêu cầu đã bị ngắt");
        } catch (ExecutionException e) {
            System.out.println("Yêu cầu thất bại: " + e.getCause());
        }
    }
}
```

Compile and run using tools from the same JDK 27:

```shell
javac --enable-preview --release 27 FailureCancellationDemo.java
java --enable-preview FailureCancellationDemo
```

Without external interruption, the expected output is:

```text
inventory: đã dọn dẹp
Yêu cầu thất bại: java.io.IOException: price-service-unavailable
```

In the example, `inventoryStarted` signals that the inventory task has entered its work body. `loadPrice` only throws after this signal. If the interrupt arrives before `inventoryResult.await()` starts waiting, the wait method still observes the interrupted status and throws `InterruptedException`.

Latches are created fresh per execution, avoiding signal reuse across two requests. Wait, wakeup, and interruption contracts of latches are documented in [Java 27's `CountDownLatch`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CountDownLatch.html).

`loadInventory` lets `InterruptedException` propagate and uses `finally` for cleanup. The print line merely marks cleanup timing in the example; a real application must release resources owned by the task. The error line from `main` appears afterward because `loadOffer` closed the scope before returning the error to `main`.

Both `price.get()` and `inventory.get()` lie strictly on the successful `join()` path. They are not executed when price lookup fails. Result-reading preconditions are defined in [Java 27's `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

## 4. Catching the Right Error on the Right Thread

### 4.1. Subtask Errors Travel Through `ExecutionException`

`ExecutionException` is the wrapper that delivers a task's failure to the site receiving the outcome. To classify the root error, inspect `getCause()` and preserve the cause chain when translating exceptions. The basic contract is described in [Java 27's `ExecutionException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutionException.html).

For example, when the application layer decides to translate the error into its own exception, the following preserves diagnostic traces:

```java
catch (ExecutionException e) {
    throw new IllegalStateException("Không tổng hợp được kết quả chào hàng", e);
}
```

This is a `catch` snippet used in a method wrapping the `loadOffer` call, not a standalone program. Keeping the wrapper exception preserves the stack trace at the join site; the inner `cause` still points back to the subtask.

Do not use just `new IllegalStateException(e.getMessage())`, as that discards the cause chain. Nor should you return an empty success result for every subtask failure: failure of mandatory data must continue to surface as request failure.

### 4.2. Direct `InterruptedException` Indicates the Parent Thread Was Interrupted

When `join()` throws `InterruptedException` directly, the interrupted thread is the one calling `join()`. It has been asked to stop waiting; the application must handle this signal according to the caller layer's contract.

`join()` stopping due to interruption should not be considered sufficient to finish cancelling all child work. In the `try-with-resources` pattern, the exception causes control flow to leave the `try` block, then `close()` cancels incomplete work and waits for child threads to finish.

If you catch interruption right inside the `try` block and continue normally, the program may prolong work after a cancellation request. Only retry `join()` when the application has an explicit intent to keep waiting; the contract allowing retries after interruption is not a default excuse to ignore stop signals.

### 4.3. A Cause of `InterruptedException` Does Not Prove the Parent Was Interrupted

A subtask can receive an interrupt on its own and finish with `InterruptedException`. If that failure is chosen by the scope policy as the result error, the parent can receive an `ExecutionException` with `InterruptedException` in its `cause`.

That is information about the **child thread**. Do not automatically call `Thread.currentThread().interrupt()` on the parent just because `InterruptedException` appears in the child error's cause chain. The parent should restore its own interrupt signal only when the parent thread itself is actually handling its own interruption.

| Signal at Parent | Interpretation |
| --- | --- |
| `join()` throws `InterruptedException` directly | The parent thread was interrupted while waiting. |
| `ExecutionException` with an I/O error cause | The selected subtask failed due to an I/O error. |
| `ExecutionException` with `InterruptedException` cause | A subtask ended by interruption; do not infer the parent's interrupt status. |
| `ExecutionException` with `CancelledByTimeoutException` cause | Under JDK 27's default policy, the scope's time limit expired. |

If a child failure, timeout, and parent interruption occur close together, do not rely on a fixed winning order for business logic. Handle each API-returned outcome properly and still ensure scope closure.

## 5. Handling `InterruptedException` According to the Current Layer's Contract

Interruption is a cooperative mechanism: each thread has an interrupt status set by `interrupt()`. Many blocking methods can throw `InterruptedException` and clear the interrupt status before throwing. Distinguish propagating the exception from preserving the interrupt status for subsequent code. These rules are documented in [Java 27's `InterruptedException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/InterruptedException.html).

### 5.1. If the Method Allows Throwing, Propagate the Interruption

`loadOffer` in the example declares:

```java
static Offer loadOffer()
        throws InterruptedException, ExecutionException
```

When `join()` is interrupted, the method lets `InterruptedException` propagate after resources are closed. This is an explicit contract: the caller layer knows the activity was asked to stop.

There is no need to add a `catch` just to rethrow the exact same exception. Nor is there a mandatory rule to restore the flag before every propagation of `InterruptedException`; the checked exception itself transmits the signal to the layer responsible for handling it.

### 5.2. If You Cannot Propagate, Restore the Flag and End Work

A `Runnable` callback does not declare checked exceptions. When calling `loadOffer` inside such a callback, you can apply the following pattern. This snippet reuses declarations from `FailureCancellationDemo`:

```java
Runnable requestJob = () -> {
    try {
        Offer offer = loadOffer();
        System.out.println(offer);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return;
    } catch (ExecutionException e) {
        throw new IllegalStateException("Xử lý yêu cầu thất bại", e);
    }
};
```

`return` ends the callback after a stop request. Restoring the flag and then continuing an infinite retry loop is still a poor response to cancellation: subsequent blocking calls would immediately get interrupted again and create an error loop.

At a thread-ownership boundary, the application may have a dedicated termination policy. For library code or callbacks where external callers still observe thread state, restoring the flag prevents the signal from being lost.

### 5.3. If Wrapping into Another Exception, Still Preserve the Interrupt Signal

A layer that cannot throw checked exceptions may need to translate into its own exception. In that case, preserve the cause and restore the flag before throwing:

```java
catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Yêu cầu đã bị ngắt", e);
}
```

Renaming the exception type does not remove the responsibility to handle interruption. Conversely, catching general `Exception` and returning a default value easily hides both cancellation signals and real errors; separate the interruption branch when the contract needs to distinguish them.

## 6. Writing Subtasks That Cooperate with Cancellation

### 6.1. For Blocking Operations, Let Interruption Escape

Methods like `CountDownLatch.await()`, `Thread.sleep()`, or interruptible waits on concurrency primitives allow a task to respond to interruption. If the task already declares `throws InterruptedException`, you can usually let the exception propagate and clean up in `finally` or `try-with-resources`.

A pattern to avoid is:

```java
try {
    Thread.sleep(10_000);
} catch (InterruptedException e) {
    // Ignore and continue working as if there were no cancellation request.
}
```

The issue lies in losing the stop signal and continuing work. For I/O APIs, read the specific contract: not every blocking operation throws `InterruptedException`; some mechanisms throw an I/O exception or provide a separate cancellation method. Configuring library timeouts and cancellation support remains the application's responsibility.

### 6.2. For Computational Loops, Check Interrupt Status

Compute-only code may not call any interruptible methods. In that case, it must actively check interrupt status at appropriate points:

```java
static long sumUntil(long upperBound) throws InterruptedException {
    long sum = 0;

    for (long value = 0; value < upperBound; value++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Phép tính đã bị hủy");
        }
        sum += value;
    }

    return sum;
}
```

This is an example of cancellation checkpoints, not an optimal summation algorithm. In real work, check between data chunks small enough that cancellation response latency is acceptable.

`isInterrupted()` reads the status without clearing it. `Thread.interrupted()` reads **and clears** the current thread's interrupt status, so do not substitute it unthinkingly. Both behaviors are specified in [Java 27's Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html).

### 6.3. Cleanup Is Also Part of Cancellation Latency

A task can respond to interruption very quickly and then perform cleanup that takes too long. Keep cleanup bounded to releasing resources owned by the task; avoid spawning a retry loop or waiting indefinitely on another service merely to finish a task being cancelled.

If cleanup itself throws an exception, the error visible from the task may change or gain suppressed exceptions depending on the resource-management structure. Preserve the full cause chain when logging errors so information about both main work and cleanup is not lost.

## 7. `join` and `close` Have Different Roles When Interrupted

`join()` is where the outcome is received according to the scope policy; it can stop waiting with `InterruptedException`. When it throws this exception, the calling thread's interrupt status has been cleared per contract.

`close()` is the lifecycle barrier. It cancels remaining running work and waits for child threads to finish. If the parent thread is interrupted again while `close()` is waiting, the method continues waiting and completes with the interrupt status set.

Waiting behavior when closing a scope is also described at [Java 26's `StructuredTaskScope.close`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html#close()); this article cross-references only the still-applicable lifecycle rules, not older preview error-handling signatures.

Two practical consequences:

1. You cannot use an additional interrupt as a way to force `close()` to abandon child threads.
2. Do not assume that the interruption that caused `join()` to throw will always have its flag automatically restored by `close()`. If that signal was cleared by `join()` and no new interrupt occurred during closing, the layer catching `InterruptedException` must still execute its own propagation or restoration policy.

At the same time, `close()` does not replace the obligation to call `join()` after forking. Skipping `join()` and relying on `close()` can lead to `IllegalStateException` after the scope closes. The `fork`, `join`, and `close` operations belong to the scope-owning thread.

## 8. Timeout Is a Distinct Cancellation Reason, Not Parent Interruption

JDK 27 allows opening a scope with a time limit via `withTimeout(Duration)`. The limit starts when the scope opens, so the time spent forking work is also included in that interval. Configuration is documented at [`StructuredTaskScope.Configuration`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html).

The snippet below illustrates a timeout; `import java.time.Duration` is required and it must be placed in a method declaring `throws InterruptedException, ExecutionException`, alongside the imports already in the complete example:

```java
try (var scope = StructuredTaskScope.open(
        config -> config.withTimeout(Duration.ofMillis(500)))) {
    var slowTask = scope.fork(() -> {
        Thread.sleep(10_000);
        return "done";
    });

    scope.join();
    System.out.println(slowTask.get());
} catch (ExecutionException e) {
    if (e.getCause()
            instanceof StructuredTaskScope.CancelledByTimeoutException) {
        System.out.println("Đã hết thời hạn của scope");
    } else {
        throw e;
    }
}
```

Under Java 27's default policy, `join()` reports timeout via `ExecutionException` whose cause is `StructuredTaskScope.CancelledByTimeoutException`. This is an outcome of the scope's deadline, not proof that the parent thread received an interruption; do not set the parent's interrupt flag in the timeout branch. The role of this exception is detailed at [Java 27's `CancelledByTimeoutException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.CancelledByTimeoutException.html).

The 500 ms mark bounds when expiration-triggered cancellation begins, not a guarantee that the enclosing method returns in exactly 500 ms. Subtasks still must respond to interrupts and finish cleanup before `close()` completes.

If the application already has a deadline for the entire request, child scopes need to use the remaining time. Creating a fresh full timeout at every layer can cause total elapsed time to exceed the original budget. Cancellation response latency also depends on I/O libraries, compute segments between interrupt checks, and cleanup.

## 9. Nested Scopes and Choosing Error Policies

A subtask can open its own task scope to break work into smaller tasks. Using `try-with-resources` at each layer:

```text
Outer scope
├─ Task A
│  └─ Inner scope
│     ├─ A1
│     └─ A2
└─ Task B
```

If B fails, the outer scope can interrupt the thread running A. If A is waiting on the inner scope's `join()`, it receives the interruption, exits the `try` block, closes the inner scope, and waits for A1 and A2 to finish before A itself finishes.

Therefore, cancellability must be preserved across layers. A `catch` in A that swallows interruption can stall the entire task tree. Also keep work belonging to the request within the scope tree; a thread or job spun off externally does not automatically receive all lifecycle guarantees of the scope.

Whether to cancel when one branch fails depends on business requirements. For mandatory data like price and inventory in the example, the default policy fits. If only one successful result among equivalent sources is needed, `Joiner.anySuccessfulOrThrow()` has a different policy: one branch failing is not enough to conclude the whole operation failed.

Do not generalize “one task fails, cancel all” to every `Joiner`. The joiner decides how results are selected and when cancellation triggers; a custom joiner can even choose a different exception. Policies and conditions are described at [Java 27's `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

When a branch returns a fallback instead of throwing, the scope sees that branch as succeeded. Do this only for failures from which the business contract genuinely permits recovery. Interruption and request cancellation must keep their meaning of stopping work, rather than being converted into a fallback result to keep running.

## 10. Decisions to Make Clear Before Deploying to a Service

**Place scope ownership at the site that aggregates results.** That method decides which branches are mandatory, which are allowed to have missing results, and which errors must propagate to the caller layer. Subtasks are responsible for doing the work, responding to interrupts, and cleaning up resources they own.

**Distinguish root cause from consequence when observing errors.** One service-call failure can lead to multiple sibling branches receiving interruptions. If every interrupted branch is logged as an independent root failure, monitoring will fire multiple alerts for a single incident. Retain the error that triggered cancellation, branch identity, and request context; interruption from cancelling remaining branches is task-lifecycle information.

**Do not read every handle as if all have outcomes after cancellation.** `Subtask.State` has `SUCCESS`, `FAILED`, and `UNAVAILABLE`; there is no guarantee that a cancelled task will always have an exception to read. Access results or errors only when the state and access contract allow it. States are defined at [`StructuredTaskScope.Subtask.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html).

**Separate cancellation from undoing external side effects.** If a task has already written data or sent a state-mutating request to another service, interruption does not automatically reverse what occurred. Those operations still need transactional contracts, safe idempotency, or business compensation mechanisms.

| Error-Prone Pattern | Consequence | Proper Organization |
| --- | --- | --- |
| Catching general `Exception` and returning an empty success | Mandatory errors and interruption can be hidden | Separate interruption and recover only from failures permitted by contract. |
| Catching `InterruptedException`, logging, and retrying forever | Task fails to cooperate when scope cancels | Propagate or restore flag and terminate per contract. |
| Calling `interrupt()` on parent because child error's cause is `InterruptedException` | Generates an interrupt signal on the wrong thread | Distinguish child exceptions from direct parent interruption. |
| Assuming `isCancelled()` means all threads have stopped | Proceeding while cleanup is still running | Rely on scope close completion to determine lifecycle end. |
| Expecting `close()` to stop waiting when interrupted | Method still waits for tasks that refuse to stop | Ensure tasks and cleanup respond to cancellation. |
| Reading every `Subtask.get()` after a failed `join()` | May hit state errors instead of results | Read only on paths and states permitted by contract. |
| Using scope timeout as an absolute return-time guarantee | Request can exceed budget waiting on cleanup | Account for cancellation response and cleanup time in design. |
| Keeping request work in a detached thread | Work can continue after scope closes | Put that work inside a task scope, or design it as a job with its own explicit lifecycle. |
