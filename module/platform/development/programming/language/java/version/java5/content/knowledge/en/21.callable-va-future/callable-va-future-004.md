# ExecutionException and Unwrapping the Root Cause

When a task runs asynchronously via ExecutorService, an error occurring inside the task is not necessarily thrown directly on the thread that submitted the task. With Future, the thread retrieving the result typically observes errors through **ExecutionException when calling Future.get()**. This exception acts as a wrapper indicating that the computation completed but failed; the underlying cause thrown by the task can be retrieved using getCause().

To handle this properly, task errors must be distinguished from the waiting thread being interrupted, wait timeout expiration, or future cancellation. This is an important skill when using Callable, ExecutorService, and Future in modern Java.

This lesson belongs to the **Callable and Future** chapter of the JAVA_VERSION_JAVA5 module. These APIs have existed since Java 5 and are still used. The content focuses on reading the cause chain, preserving stack traces, classifying errors, and making appropriate retry/cancellation policies.

## 1. Why Does Future.get() Throw ExecutionException?

Callable<V> can return a value or throw an exception:

```java
Callable<String> task = () -> {
    throw new IOException("Không đọc được dữ liệu");
};
```

When the task runs in an executor, a worker thread executes call(). If call() throws an exception, the computation's result is marked as completed abnormally. When another thread calls future.get(), it receives ExecutionException instead of receiving IOException directly.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<String> future = executor.submit(() -> {
        throw new IOException("Không đọc được dữ liệu");
    });

    future.get();
} catch (ExecutionException e) {
    System.out.println(e.getClass().getSimpleName());
    System.out.println(e.getCause().getClass().getSimpleName());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} finally {
    executor.shutdown();
}
```

Illustrative output:

```text
ExecutionException
IOException
```

ExecutionException is a checked exception used by Future.get() to represent that **the task terminated due to an error**. It preserves the failing exception as its cause so the caller can analyze it.

Key points:

- get() can wait for the task to complete; when the task fails, it throws ExecutionException.
- getCause() returns the exception or throwable that caused the computation to fail.
- ExecutionException does not mean the task was interrupted or cancelled.
- If the task completes normally, get() returns the result; there is no ExecutionException.

## 2. Reading the Underlying Error with getCause()

ExecutionException inherits the cause mechanism from Throwable. Therefore, the first step in handling it is reading:

```java
catch (ExecutionException e) {
    Throwable cause = e.getCause();
    // Phân loại lỗi do task gây ra.
}
```

Example of a task calling another service layer:

```java
Callable<String> task = () -> {
    try {
        return readRemoteData();
    } catch (IOException e) {
        throw new IllegalStateException("Không thể tải cấu hình", e);
    }
};
```

The error chain might look like:

```text
ExecutionException
    └── IllegalStateException: Không thể tải cấu hình
            └── IOException: Connection reset
```

In this case:

- future.get() throws ExecutionException.
- e.getCause() returns IllegalStateException.
- e.getCause().getCause() returns IOException.

**Direct cause** and **deepest root cause** are two different concepts. getCause() only retrieves the direct cause. If the application has multiple layers wrapping exceptions, you must walk further down the getCause() chain to find deeper causes.

Do not assume the deepest throwable is always the error that should be displayed to the user. Wrapper layers may add important business context such as which operation failed, which resource ID was involved, or which boundary encountered the error.

## 3. Cause Chain: Preserving Context Across Layers

An application usually has multiple layers:

```text
HTTP/API layer
    |
    v
Service layer
    |
    v
Repository layer
    |
    v
Database / File / Remote service
```

Each layer can add context by wrapping the original exception:

```java
try {
    return repository.loadConfig();
} catch (SQLException e) {
    throw new ConfigurationException(
        "Không thể tải cấu hình ứng dụng", e
    );
}
```

When this task is submitted and the error passes through Future.get(), the cause chain can be:

```text
ExecutionException
  -> ConfigurationException
       -> SQLException
```

The calling layer can:

1. Use ConfigurationException to decide business policy at the service layer.
2. Use SQLException to classify infrastructure causes or database error codes.
3. Log the entire chain so context is not lost.

Taking only the deepest exception's message can lose information added by upper layers. Conversely, logging only ExecutionException.getMessage() is usually insufficient for diagnosis because the wrapper's message does not necessarily contain the full cause.

## 4. Distinguishing ExecutionException from Other Exceptions from Future.get()

Future.get() can throw several kinds of exceptions, each representing a different situation:

| Exception | Meaning | Did the task necessarily fail? |
| --- | --- | --- |
| ExecutionException | Computation ended abnormally due to an error inside the task | Yes, the task completed with an error |
| InterruptedException | Thread calling get() was interrupted while waiting | No; the task may still be running |
| TimeoutException | Deadline of get(timeout, unit) expired before a result arrived | No; the task may continue running |
| CancellationException | Future was cancelled | Future is in cancelled state; task may have stopped or be responding to interrupt |

Example:

```java
try {
    Result result = future.get(2, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    handleTaskFailure(e.getCause());
} catch (TimeoutException e) {
    handleWaitTimeout();
} catch (CancellationException e) {
    handleCancellation();
}
```

Do not lump all of them into one "task failed" branch. InterruptedException is about **the waiting thread**, TimeoutException is about **the wait deadline**, and ExecutionException is about **the computation result**.

## 5. InterruptedException Is Not the Task's Root Error

When a thread calls future.get(), it may be waiting. If another thread calls interrupt() on that waiting thread, get() throws InterruptedException.

```java
try {
    Result result = future.get();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} catch (ExecutionException e) {
    handleTaskFailure(e.getCause());
}
```

The waiting thread being interrupted **does not by itself prove the computation inside the future failed**. The Future may still be running and may complete later. If policy requires stopping the task, the caller must request cancellation separately via future.cancel(true) or use a suitable stopping mechanism.

When catching InterruptedException without propagating it, restore the interrupt status using Thread.currentThread().interrupt() after performing appropriate cleanup. Do not convert InterruptedException into ExecutionException or treat it as the cause of a task error.

## 6. TimeoutException Does Not Mean the Task Failed

get(timeout, unit) limits the time **the calling thread waits for a result**:

```java
try {
    Result result = future.get(3, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    System.out.println("Chưa có kết quả trong 3 giây");
}
```

After three seconds, the future is not automatically cancelled. The task may:

- Be executing normally and complete later.
- Be waiting on I/O or another resource.
- Have completed right after the calling thread timed out.
- Be hung due to a design flaw or external dependency.

If the application wants to cancel the task after a timeout, call future.cancel(true) separately and understand that interrupt is a cooperative request, not a guarantee of immediate termination.

**Be cautious when retrying:** a timeout from get does not prove the first execution failed. If a non-idempotent transaction is resubmitted, the system might perform the operation twice. A request ID/idempotency key or status confirmation mechanism is needed before retrying.

## 7. CancellationException Differs from ExecutionException

A future can be cancelled:

```java
Future<String> future = executor.submit(longRunningTask);

boolean cancelled = future.cancel(true);
```

Once the future is in the cancelled state, calling get() will throw CancellationException directly; it is not ExecutionException wrapping a cancellation error.

Distinction:

- ExecutionException: the task ran and the computation terminated abnormally.
- CancellationException: the caller observed a cancelled future.
- cancel(true): requests interrupt if the task is running; the task needs to cooperate to finish.
- cancel(false): requests cancellation without requesting to interrupt a running worker.

Cancelling a future does not mean business operations inside have rolled back. If the task already sent a request to an external system or wrote data, cancelling the future does not automatically undo side effects that already occurred.

## 8. Classifying Cause by Exception Type

After obtaining the direct cause, classify it by **error types meaningful to the application**:

```java
try {
    return future.get();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();

    if (cause instanceof IOException) {
        IOException io = (IOException) cause;
        throw new ServiceUnavailableException(
            "Không thể đọc dữ liệu từ nguồn ngoài", io
        );
    }

    if (cause instanceof IllegalArgumentException) {
        throw new InvalidRequestException(
            "Tham số tác vụ không hợp lệ", cause
        );
    }

    throw new TaskFailedException(
        "Tác vụ bất đồng bộ thất bại", cause
    );
}
```

The example uses classic instanceof syntax so it is readable across many Java versions. With newer JDKs, pattern matching for instanceof can be used to reduce manual casting.

When classifying:

- Prioritize business exceptions defined by the API.
- Distinguish input errors, infrastructure errors, and unexpected errors.
- Preserve the cause when creating upper-layer exceptions using constructors that accept a cause.
- Do not turn all errors into a single generic message if the system needs different retry or response behavior.

If getCause() returns null (which can happen with a manually constructed ExecutionException), handle it as an error without a cause instead of calling getCause() further and raising a NullPointerException.

## 9. Unwrapping the Deepest Root Cause

If displaying or classifying errors at a deep layer is needed, the cause chain can be traversed. Helper example:

```java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

static Throwable rootCause(Throwable error) {
    if (error == null) {
        return null;
    }

    Set<Throwable> seen =
        Collections.newSetFromMap(new IdentityHashMap<>());
    Throwable current = error;

    while (current != null && seen.add(current)) {
        Throwable next = current.getCause();
        if (next == null || seen.contains(next)) {
            return current;
        }
        current = next;
    }
    return current;
}
```

For a normal acyclic cause chain, the helper returns the deepest throwable. The identity set is a defensive measure when working with custom exceptions having unusual cause graphs; it avoids infinite traversal if the chain contains a cycle.

Usage:

```java
catch (ExecutionException e) {
    Throwable directCause = e.getCause();
    Throwable root = rootCause(directCause);

    logger.error("Tác vụ xử lý dữ liệu thất bại", e);
    if (root != null) {
        logger.error("Nguyên nhân sâu nhất: {}", root.toString());
    }
}
```

Log the entire ExecutionException to preserve the stack trace and wrapper layer context. The root cause log line is only supplemental information; it does not replace the full stack trace.

### The Root Cause Is Not Always the Best Diagnosis

Example:

```text
ExecutionException
  -> PaymentProcessingException: Thanh toán đơn ORD-42 thất bại
       -> SocketTimeoutException: Read timed out
```

The root cause is SocketTimeoutException, but the ORD-42 information in PaymentProcessingException is valuable for business investigation. When logging, preserve the whole chain; when deciding on retries, consider both infrastructure error type and business state.

## 10. Original Exception, Suppressed Exceptions, and Stack Trace

The cause chain is not the only place holding errors that occurred during processing. Java also has **suppressed exceptions** via Throwable.getSuppressed().

Try-with-resources example:

```java
try (InputStream input = Files.newInputStream(path)) {
    throw new IOException("Lỗi khi đọc nội dung");
}
```

If closing the resource also fails, the exception raised during closing can be attached as a suppressed exception on the primary exception. When this task fails via Future:

- ExecutionException.getCause() returns the task's primary exception.
- cause.getSuppressed() can contain errors arising during cleanup.
- Stack traces of the primary exception and suppressed exceptions help pinpoint both operational errors and resource release errors.

When logging, pass the entire throwable to the logging framework:

```java
catch (ExecutionException e) {
    logger.error("Tác vụ bất đồng bộ thất bại", e);
}
```

Avoid logging only:

```java
logger.error(e.getMessage());
```

Logging only the message loses the stack trace and may lose the cause chain, making error tracing harder. Also avoid logging the same throwable at every layer without new context, as it can create duplicate logs.

## 11. Errors When Tasks Are Submitted with submit vs. execute

The two ways of submitting tasks to an executor have different ways of observing exceptions:

| Submission method | Task error | How the caller observes it |
| --- | --- | --- |
| submit(Callable) | Exception is stored in the Future's computation | Calling Future.get() receives ExecutionException |
| submit(Runnable) | Exception is stored in the Future | Calling Future.get() receives ExecutionException |
| execute(Runnable) | Unchecked exception can escape the task on the worker thread | No Future; handled via uncaught exception/handler and executor hooks |

For tasks submitted via submit, if nobody calls get() or otherwise checks result status, errors may go unnoticed in the calling thread. That is why systems usually store and collect futures, or design separate callbacks/monitoring.

With ThreadPoolExecutor, the afterExecute(Runnable, Throwable) hook can receive the Throwable directly when a task run via execute throws an error. For tasks submitted via submit, exceptions are usually held internally by FutureTask; the hook's Throwable parameter may be null even though the task failed. If observing errors from submitted tasks in the hook is required, check whether the future has completed and retrieve the exception in a way that does not block the worker.

Do not rely on worker thread logs to replace result management mechanisms at the calling layer.

## 12. Comparing Future.get() with CompletableFuture

CompletableFuture adds ways to compose multiple asynchronous stages. It still supports Future, but the error-observation API has an important difference:

| Way to get result | When computation fails |
| --- | --- |
| Future.get() | Throws ExecutionException |
| CompletableFuture.get() | Throws ExecutionException per Future contract |
| CompletableFuture.join() | Throws CompletionException (unchecked) |

Example:

```java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> {
        throw new IllegalStateException("Dữ liệu không hợp lệ");
    });

try {
    future.join();
} catch (CompletionException e) {
    Throwable cause = e.getCause();
    System.out.println(cause);
}
```

join() does not declare checked exceptions, making it convenient when composing pipelines, but errors are reported via CompletionException. If using get() on the same future, the caller works under the Future contract and handles ExecutionException.

Stages like exceptionally, handle, and whenComplete allow handling errors inside the pipeline. When receiving an exception, a CompletionException wrapper may be encountered; check the cause chain before deciding to forward, recover, or transform the error.

Do not blindly unwrap every exception layer. A wrapper layer may hold context or signify an important API boundary. Only unwrap wrappers that the application contract defines as technical wrappers.

## 13. Cause-Based Retry Policy

Not every error inside ExecutionException should be retried. The decision must be based on **error type**, **operation idempotency**, and **state that already occurred in external systems**.

| Error group | Typically appropriate action |
| --- | --- |
| Input/validation error | Do not retry; fix data or return error to caller |
| Configuration or permission error | Do not retry continuously; fix configuration/permissions |
| Transient connection error, external service timeout | May retry with limits if operation is idempotent and uses backoff |
| Concurrent update conflict | Re-read state and apply business policy; do not retry infinitely |
| Programming error like NullPointerException | Do not retry like an infrastructure error; record and fix root cause |
| InterruptedException on waiting thread | Respect interrupt; do not treat as task failure to retry |
| TimeoutException from Future.get(timeout, ...) | Task may still be running; determine state before resubmitting |
| CancellationException | Handle per cancellation request; do not rerun automatically without policy |

A retry pattern must enforce limits:

```java
int maxAttempts = 3;

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return executor.submit(callable).get();
    } catch (ExecutionException e) {
        Throwable cause = e.getCause();
        if (!isTransient(cause) || attempt == maxAttempts) {
            throw new TaskFailedException("Task thất bại", cause);
        }
        backoff(attempt);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new TaskInterruptedException(e);
    }
}
```

The snippet is an illustrative skeleton; isTransient and backoff must be defined per system. In a real implementation, manage executor, timeout, cancellation, and avoid resubmitting while a previous task may still be running.

**Especially for write or payment operations:** if it is unknown whether the previous task succeeded in the external system, retrying can create duplicate side effects. Use an idempotency key, transaction ID, or state-query mechanism to resolve uncertainty.

## 14. A Centralized Error-Handling Function

An application can centralize error classification logic in one place rather than repeating it at every get() call site:

```java
static RuntimeException translateExecutionFailure(
        String operation, ExecutionException failure) {
    Throwable cause = failure.getCause();

    if (cause instanceof IOException) {
        return new ExternalServiceException(
            operation + " thất bại do lỗi I/O", cause
        );
    }

    if (cause instanceof IllegalArgumentException) {
        return new InvalidTaskInputException(
            operation + " nhận dữ liệu không hợp lệ", cause
        );
    }

    return new AsyncTaskException(
        operation + " thất bại", cause == null ? failure : cause
    );
}
```

The classes ExternalServiceException, InvalidTaskInputException, and AsyncTaskException are application-defined business exceptions. The function preserves the cause so stack traces continue to trace back to the original error.

At the call site:

```java
try {
    return future.get();
} catch (ExecutionException e) {
    logger.error("Operation thất bại", e);
    throw translateExecutionFailure("load-customer", e);
}
```

Only convert exceptions to unchecked exceptions when appropriate for the API signature or calling layer. If the current layer can declare business checked exceptions, return or throw checked exceptions instead of forcing every error into a runtime exception.

## 15. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Reading only ExecutionException.getMessage() | Loses original error info and stack trace | Read getCause() and log the full throwable |
| Mistaking InterruptedException for a task error | Mishandles waiting thread and may lose stop signal | Restore interrupt or propagate |
| Mistaking TimeoutException for task failure | Retry may duplicate side effects | Check task state and idempotency |
| Confusing CancellationException with ExecutionException | Wrong cancellation policy and error handling | Classify cancelled state separately |
| Taking only root cause and discarding wrapper exceptions | Loses business context across layers | Keep cause chain and log original throwable |
| Catching ExecutionException and returning null | Hides error, caller thinks task succeeded | Throw business error or return a result type expressing failure clearly |
| Retrying every exception | Repeats validation or programming bugs | Only retry transient errors per policy |
| Never calling Future.get() and never observing the task | Errors from submit may be missed | Collect futures or have completion observation mechanisms |
| Assuming cancel equals rollback | External side effects may already have occurred | Design cancellation and compensation separately |
| Wrapping an exception while dropping the cause | Breaks traceability chain | Use constructor accepting cause |

## 16. Practice Exercises

### Exercise 1: Identify the Direct Cause

```java
Future<String> future = executor.submit(() -> {
    throw new IllegalStateException(
        "Service lỗi", new IOException("Connection reset")
    );
});
```

When future.get() throws ExecutionException:

1. What exception type does getCause() return?
2. What is the deepest root cause?

**Answer:** the direct cause is IllegalStateException; the deeper cause is IOException with message Connection reset.

### Exercise 2: Classify Exceptions

A thread calls future.get(1, TimeUnit.SECONDS) and receives TimeoutException. Can we conclude the task failed?

**Answer:** No. Only the caller's wait time expired. The task may still be running or complete later. To stop it, request cancellation separately and handle the possibility that side effects already occurred.

### Exercise 3: Restore Interrupt

```java
try {
    future.get();
} catch (InterruptedException e) {
    // TODO
}
```

**Answer:** if not propagating the exception up to the caller, perform appropriate cleanup and then call Thread.currentThread().interrupt(). Do not treat this exception as the computation's cause.

### Exercise 4: Choose Errors to Retry

A task can throw IOException, IllegalArgumentException, or NullPointerException.

**Suggested answer:** consider retrying only IOException if it is a transient I/O error and the operation can be safely retried. Do not retry input data errors or programming bugs by default. Enforce attempt limits and backoff.

## 17. Rules for Applying in Modern Java

1. When Future.get() throws ExecutionException, read getCause() to obtain the direct throwable thrown by the task.
2. Distinguish the direct cause from the deepest root cause; preserve wrapper layers that carry business context.
3. Classify ExecutionException, InterruptedException, TimeoutException, and CancellationException separately.
4. When catching InterruptedException, propagate it or restore the interrupt flag; do not attribute it as a task error.
5. Upon timeout, do not assume the task stopped; consider cancellation, external system state, and idempotency before retrying.
6. Log the full throwable to preserve stack trace, cause chain, and suppressed exceptions; avoid logging only the message.
7. Only retry transient errors under policies with limits, backoff, and protection against duplicate side effects.
8. With CompletableFuture, understand the difference between get() and join(); check ExecutionException or CompletionException according to the API called.
9. Manage futures and executors intentionally so asynchronous errors are not missed and resources are closed at the right lifecycle stage.

ExecutionException is the error-notification boundary between an asynchronous computation and the result-receiving thread. Reading getCause() properly, preserving the cause chain, and distinguishing task errors from waiting/cancellation states help Java applications handle errors accurately, investigate easily, and avoid retries that cause unintended side effects.
