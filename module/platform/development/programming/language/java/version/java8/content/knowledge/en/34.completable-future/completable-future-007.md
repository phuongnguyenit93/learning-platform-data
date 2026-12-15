# CompletableFuture.get(), join(), and Exception Differences in Java 8

In Java 8, `CompletableFuture<T>` represents a result that may complete **later**. Two familiar methods for retrieving the result are `get()` and `join()`. Both return the same value when the task completes normally and both can **block the calling thread** until the future completes. However, when a task fails, is cancelled, or the thread is interrupted, **their exception contracts differ**, directly affecting API design, error handling, and writing tests.

For example, for a future completed exceptionally with `IOException("remote-down")`:

- `future.get()` throws **`ExecutionException`**, whose `getCause()` is `IOException`.
- `future.join()` throws **`CompletionException`**, whose `getCause()` is also `IOException`.
- `get()` has checked exceptions, so Java code must declare or catch `InterruptedException` and `ExecutionException`.
- `join()` uses unchecked exceptions, making syntax shorter, which **does not mean errors are less serious**.
- When a future **is cancelled directly**, both `get()` and `join()` may throw **`CancellationException` directly**, not necessarily through the wrappers above.

This article belongs to the **CompletableFuture** section of the **Java 8** module. All examples use only Java 8 APIs that remain supported in modern Java, adhering to the requirement to avoid deprecated knowledge. The content distinguishes **checked/unchecked**, root exceptions and wrappers, timeouts, interruption, cancellation, `getNow`, `exceptionally`/`handle`/`whenComplete`, `thenCompose`, and safe error-handling choices at synchronous–asynchronous boundaries. There are **5 standalone Java programs**, compiled targeting Java 8 and run to verify output.

## 1. What States Can a CompletableFuture End In?

A `CompletableFuture<T>` can be **uncompleted**, completed **successfully**, completed **exceptionally**, or **cancelled**. These states govern the behavior of `get`, `join`, and dependent callbacks.

| State | Example creation | `get()` | `join()` |
| --- | --- | --- | --- |
| Uncompleted | `new CompletableFuture<>()` | Waits; interruptible | Waits; does not declare `InterruptedException` |
| Succeeded | `completedFuture("OK")` | Returns `"OK"` | Returns `"OK"` |
| Failed with an exception | `completeExceptionally(new IOException(...))` | `ExecutionException` with cause | `CompletionException` with cause |
| Directly cancelled | `cancel(true)` | `CancellationException` | `CancellationException` |
| Dependent stage failed due to cancelled source | `cancelled.thenApply(...)` | Typically `ExecutionException`, cancellation-related cause | Typically `CompletionException`, cancellation-related cause |

An **exceptionally completed** future is still considered **done**. `isDone()` only indicates a result has been decided, **not proving success**. `isCompletedExceptionally()` can be true for cancelled cases as well.

### Completion happens once

Once `complete(value)` or `completeExceptionally(error)` decides the outcome first, subsequent competing completion calls cannot replace the result via normal completion methods. The boolean returned by `complete`/`completeExceptionally` tells you whether that call actually completed the future.

This is not an invitation to use `complete` to arbitrarily steer a running pipeline. Clear future ownership and rules on who is permitted to complete it are needed.

## 2. Core APIs: get, get(timeout), join, and getNow

### `get()`

`CompletableFuture` implements `Future<T>`. Thus `get()` is the Future API with a checked-exception contract:

```java
// Illustrated inside a method with throws or try/catch.
String result = future.get();
```

When the future is unfinished, the calling thread may wait indefinitely if nothing completes or cancels it elsewhere. When the task fails, `get()` throws `ExecutionException`; when the waiting thread is interrupted, it throws `InterruptedException`.

### `get(long timeout, TimeUnit unit)`

The timed version bounds **the caller's wait time**:

```java
String result = future.get(250, TimeUnit.MILLISECONDS);
```

In addition to `InterruptedException` and `ExecutionException`, the method can throw **`TimeoutException`** if no result arrives before the wait time expires. **A `get` timeout does not automatically fail or cancel the future**. The future may complete normally after the caller times out.

### `join()`

```java
String result = future.join();
```

`join()` declares no checked exceptions. If the future completes with an error, it typically throws **`CompletionException`**. If the future is cancelled, it may throw **`CancellationException` directly**. Not having to write `throws` or `catch` does not make errors disappear.

In Java 8 **there is no `join(timeout, unit)` overload**. If you need to bound caller wait time in Java 8, use `get(timeout, unit)` or design timeouts in your pipeline/scheduler; do not use newer APIs and claim the example runs on Java 8.

### `getNow(valueIfAbsent)`

```java
String current = future.getNow("NOT_READY");
```

This is a **non-waiting** operation. If uncompleted, it immediately returns the fallback value. If completed normally, it returns the result. If completed exceptionally, `getNow` **throws an unchecked-path exception** (typically `CompletionException`; direct cancellation throws `CancellationException`), **without using the fallback value to swallow errors**.

**Note:** `getNow` is not equivalent to `exceptionally`. It only provides a value when **not yet completed**, not a recovery mechanism for failures that have occurred.

## 3. Concise Comparison Table

| Criterion | `get()` | `join()` |
| --- | --- | --- |
| Contract membership | `Future.get` | `CompletableFuture` method |
| Can block? | Yes | Yes |
| Success result | Value T | Value T |
| Normal failure | `ExecutionException` | `CompletionException` |
| Root exception | Inside `getCause()` | Inside `getCause()` |
| Checked exceptions? | Yes, `InterruptedException` and `ExecutionException` | No |
| Direct future cancellation | Unchecked `CancellationException` | Unchecked `CancellationException` |
| Direct waiting timeout support? | Yes, `get(long,TimeUnit)` | No in Java 8 |
| When waiting thread is interrupted | May throw `InterruptedException` | Usually keeps waiting, does not throw checked `InterruptedException`; interrupt flag is preserved/re-set |
| Interacting with legacy code requiring Future | Suitable | Not a method on the `Future` interface |
| Convenience in pipelines/sync boundaries | Requires managing checked exceptions | Shorter syntax, yet errors must still be managed |

From the table above, you cannot conclude `join` is always “better” than `get`. Choose based on **exception contract**, **interruption policy**, **timeouts**, and **calling interface type**.

## 4. Root Exceptions and Wrappers: Do Not Catch the Wrong Class

Suppose a file or network task fails with:

```java
IOException root = new IOException("remote-down");
CompletableFuture<String> f = new CompletableFuture<>();
f.completeExceptionally(root);
```

With `get()`:

```java
try {
    f.get();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Return / propagate cancellation status due to interruption.
} catch (ExecutionException e) {
    Throwable rootCause = e.getCause();
    // rootCause is IOException in this case.
}
```

With `join()`:

```java
try {
    f.join();
} catch (CompletionException e) {
    Throwable rootCause = e.getCause();
    // rootCause is IOException in this case.
}
```

The two snippets are **not wholly interchangeable**: `get` provides an explicit interruption-handling branch, whereas `join` omits `InterruptedException` from a checked contract. Both require identifying the cause and mapping it to a business or operational error.

**Distinguish two layers:**

- **Wrapper** `ExecutionException`/`CompletionException` indicates an error occurred inside an asynchronous result observed at a boundary.
- **Cause** such as `IOException`, `IllegalArgumentException`, a business `TimeoutException`, or `IllegalStateException` describes the original root cause (if preserved).

Do not expose the raw full stack trace of the wrapper to end users. At the same time, never strip the cause from logs/traces, or you lose the root trail for diagnostics.

## 5. Program 1 — `get` Throws `ExecutionException`, `join` Throws `CompletionException`

The file **`GetJoinExceptionsDemo.java`** below is a complete program. It verifies success, failure with `IOException`, and an error from a `thenApply`.

```java
import java.io.IOException;
import java.util.concurrent.*;

public class GetJoinExceptionsDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<String> ok =
            CompletableFuture.completedFuture("OK");
        check("OK".equals(ok.get()), "get ok");
        check("OK".equals(ok.join()), "join ok");

        CompletableFuture<String> failed = new CompletableFuture<>();
        failed.completeExceptionally(new IOException("remote-down"));

        String getType = "";
        String getCause = "";
        try {
            failed.get();
            throw new AssertionError("expected get failure");
        } catch (ExecutionException ex) {
            getType = ex.getClass().getSimpleName();
            getCause = ex.getCause().getClass().getSimpleName()
                + ":" + ex.getCause().getMessage();
        }

        String joinType = "";
        String joinCause = "";
        try {
            failed.join();
            throw new AssertionError("expected join failure");
        } catch (CompletionException ex) {
            joinType = ex.getClass().getSimpleName();
            joinCause = ex.getCause().getClass().getSimpleName()
                + ":" + ex.getCause().getMessage();
        }

        check("ExecutionException".equals(getType), "get wrapper");
        check("CompletionException".equals(joinType), "join wrapper");
        check("IOException:remote-down".equals(getCause)
              && getCause.equals(joinCause), "underlying cause");

        CompletableFuture<Integer> stageFailure =
            CompletableFuture.completedFuture(7).thenApply(n -> {
                throw new IllegalArgumentException("invalid-7");
            });

        String stageCause = "";
        try {
            stageFailure.join();
            throw new AssertionError("expected pipeline failure");
        } catch (CompletionException ex) {
            stageCause = ex.getCause().getClass().getSimpleName()
                + ":" + ex.getCause().getMessage();
        }

        check("IllegalArgumentException:invalid-7".equals(stageCause),
              "pipeline cause");

        System.out.println("getOK=" + ok.get());
        System.out.println("joinOK=" + ok.join());
        System.out.println("getType=" + getType);
        System.out.println("getCause=" + getCause);
        System.out.println("joinType=" + joinType);
        System.out.println("joinCause=" + joinCause);
        System.out.println("stageCause=" + stageCause);
        System.out.println("PASS");
    }
}
```

Run with JDK 8:

```bash
javac -encoding UTF-8 GetJoinExceptionsDemo.java
java GetJoinExceptionsDemo
```

Or with a newer JDK using only Java 8 APIs:

```bash
javac --release 8 -encoding UTF-8 GetJoinExceptionsDemo.java
java GetJoinExceptionsDemo
```

**Verified stdout:**

```text
getOK=OK
joinOK=OK
getType=ExecutionException
getCause=IOException:remote-down
joinType=CompletionException
joinCause=IOException:remote-down
stageCause=IllegalArgumentException:invalid-7
PASS
```

**Explanation:**

1. When the future completes successfully, `get` and `join` return the same `"OK"`.
2. The same `IOException` error is wrapped differently depending on the result-retrieval method.
3. An exception thrown inside `thenApply`'s lambda causes the **dependent stage** to complete exceptionally; `join` on that stage throws `CompletionException` with cause `IllegalArgumentException`.
4. The code uses `completeExceptionally` to produce a **deterministic** failure state without real networking or sleeps, so stdout is stable.
5. The test checks both the **wrapper type** and the **root cause**, rather than merely asserting “some exception occurred.”

## 6. Why Do Both `ExecutionException` and `CompletionException` Exist?

The reason lies in API design:

- Java's `Future.get` uses `ExecutionException` as a checked exception to signal **a failed task result**. Calling code must declare or catch it.
- `CompletableFuture.join` uses `CompletionException` as an unchecked exception (a `RuntimeException`), convenient at boundaries where declaring checked exceptions is undesired.
- `CompletableFuture.get` still honors the `Future` contract; it does not turn into `join` merely because the object is a `CompletableFuture`.
- Both types support `getCause()` to inspect the underlying cause.

**Checked does not mean “recoverable user error,”** just as unchecked does not mean “safe to ignore.” Handling depends on **the cause type and contract** of the application layer.

For instance, an `IOException` due to temporarily unavailable storage may lead to a controlled retry; an `IllegalArgumentException` from bad input may be a validation error; while programming bugs should be logged and fixed. Do not decide to retry simply because the wrapper is `CompletionException` or `ExecutionException`.

### What if the root error is already a `CompletionException`?

A stage may have completed exceptionally with a `CompletionException` itself, e.g., when a library or an earlier dependent step already wrapped the error. In that case:

- `join()` may rethrow **that exact stored `CompletionException` instance**.
- `get()` typically creates an `ExecutionException` whose cause is **the inner cause inside the `CompletionException`**, rather than stacking another wrapper layer in the same way `join` preserves it.

Therefore, in complex pipelines do not assume the cause chain is always exactly one level deep, or that every library wraps identically. When diagnosing, traverse the chain carefully and retain the original information.

## 7. Program 2 — `thenCompose` and a Pre-Wrapped `CompletionException`

The file **`CauseAndCompositionDemo.java`** illustrates an async task returning another future, using `thenCompose` instead of blocking with `join` inside a lambda.

```java
import java.io.IOException;
import java.util.concurrent.*;

public class CauseAndCompositionDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    static CompletableFuture<Integer> lengthLookup(String key) {
        if ("valid".equals(key)) {
            return CompletableFuture.completedFuture(key.length());
        }

        CompletableFuture<Integer> failed = new CompletableFuture<>();
        failed.completeExceptionally(
            new IOException("lookup-failed:" + key));
        return failed;
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<Integer> success =
            CompletableFuture.completedFuture("valid")
                .thenCompose(CauseAndCompositionDemo::lengthLookup);

        CompletableFuture<Integer> failure =
            CompletableFuture.completedFuture("missing")
                .thenCompose(CauseAndCompositionDemo::lengthLookup);

        int value = success.get();
        boolean getWrapped = false;
        boolean joinWrapped = false;

        try {
            failure.get();
        } catch (ExecutionException ex) {
            getWrapped = ex.getCause() instanceof IOException;
        }

        try {
            failure.join();
        } catch (CompletionException ex) {
            joinWrapped = ex.getCause() instanceof IOException;
        }

        CompletionException prewrapped =
            new CompletionException(new IOException("prewrapped-io"));
        CompletableFuture<String> wrapped = new CompletableFuture<>();
        wrapped.completeExceptionally(prewrapped);

        boolean getUnwrappedCause = false;
        boolean joinPreservedWrapper = false;

        try {
            wrapped.get();
        } catch (ExecutionException ex) {
            getUnwrappedCause = ex.getCause() instanceof IOException;
        }

        try {
            wrapped.join();
        } catch (CompletionException ex) {
            joinPreservedWrapper = (ex == prewrapped);
        }

        check(value == 5, "compose success");
        check(getWrapped && joinWrapped, "compose failure wrappers");
        check(getUnwrappedCause && joinPreservedWrapper,
              "already wrapped behavior");

        System.out.println("composedSuccess=" + value);
        System.out.println("getWrapsLookupFailure=" + getWrapped);
        System.out.println("joinWrapsLookupFailure=" + joinWrapped);
        System.out.println("getUnwrapsPrewrappedCause=" + getUnwrappedCause);
        System.out.println("joinPreservesPrewrappedException=" +
            joinPreservedWrapper);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 CauseAndCompositionDemo.java
java CauseAndCompositionDemo
```

**Verified stdout:**

```text
composedSuccess=5
getWrapsLookupFailure=true
joinWrapsLookupFailure=true
getUnwrapsPrewrappedCause=true
joinPreservesPrewrappedException=true
PASS
```

**Why use `thenCompose`?** `lengthLookup` returns a `CompletableFuture<Integer>`. Using `thenApply` would produce `CompletableFuture<CompletableFuture<Integer>>`, a nested future. `thenCompose` **flattens two asynchronous stages** into one result future without forcing a worker thread to block extracting data from the child future.

This example completes synchronously via fixtures for reliable output. In real applications, `lengthLookup` may run on async I/O or a dedicated executor, while the stage and `get`/`join` error contracts behave identically.

## 8. `get(timeout)` Is Not the Task's Timeout

Separate two concerns:

- **Caller wait time**: if 250 ms pass without a result, `future.get(250,TimeUnit.MILLISECONDS)` can throw `TimeoutException`.
- **The task's own deadline**: background work must have a corresponding time budget, cancellation, or I/O stop mechanism. Timing out at `get` **does not automatically enforce** that deadline.

Example:

```java
CompletableFuture<String> future = new CompletableFuture<>();

try {
    future.get(100, TimeUnit.MILLISECONDS);
} catch (TimeoutException e) {
    // Caller timed out waiting.
    // Future may still be pending, and complete later.
}
```

If further handling is needed after timeout, decide:

1. Can the caller return an “in progress” status to the user?
2. Is cancelling the work permitted? Who actually has the capability to stop the I/O?
3. Will a late-arriving result be stored, ignored, or trigger a notification?
4. Could a retry create **two concurrently executing tasks**? Is an idempotency key needed?
5. Is the timeout duration taken from a business SLA or configuration rather than an arbitrary hardcoded number?

**Important:** in Java 8, `CompletableFuture` does not have convenience methods `orTimeout` and `completeOnTimeout` introduced in newer Java versions. Do not put them into code required to compile at Java 8 level. You can use `ScheduledExecutorService` or a library timeout mechanism, provided resources and late results are managed properly.

### Distinguishing `TimeoutException` from `get` vs. a root error

A `TimeoutException` thrown directly by `get(timeout)` indicates **the caller waited too long**. By contrast, if the task itself completed exceptionally with a `TimeoutException`, calling `get()` wraps it **inside `ExecutionException`**, or inside `CompletionException` when calling `join()`. These two error sources must be distinguished in telemetry and retry policies.

## 9. Interruption: `get` Is Interruptible, `join` Does Not Declare `InterruptedException`

When a thread is waiting in `get()` on an uncompleted future, `Thread.interrupt()` can terminate the call with **`InterruptedException`**. When that exception is thrown, the interrupt flag is typically cleared by the interruptible wait mechanism.

`join()`, conversely, waits in a way that **does not throw checked `InterruptedException`**. If the thread is interrupted while `join` is waiting, it normally **keeps waiting for the result**, and then preserves/re-sets the interrupt flag.

Do not misinterpret this as “`join` is safer against request cancellation.” Not reacting with a checked exception can make a request-serving thread **wait longer** than desired. If a thread must support shutdown/cancellation via interruption, `get` or a non-blocking design is usually more suitable.

### Rule for restoring the interrupt flag

In production code catching `InterruptedException` that cannot declare/rethrow it, the standard pattern is:

```java
try {
    return future.get();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Waiting interrupted", ex);
} catch (ExecutionException ex) {
    throw new IllegalStateException("Asynchronous task failed",
                                    ex.getCause());
}
```

This is an **illustrative snippet**, not a mandatory rule that every interruption must be converted into `IllegalStateException`. In real services, apply the appropriate exception type/cancellation contract. The crucial rule is **never swallow interruption silently**, especially when the system relies on thread interruption to stop tasks.

**Note:** `Thread.join()` waits for a Java `Thread` to terminate; it **differs** from `CompletableFuture.join()`, despite sharing the name. In the tests below, both appear in their distinct roles.

## 10. Program 3 — Timeout, Interrupting `get`, and Interrupt State on `join`

The file **`TimeoutInterruptionDemo.java`** uses `CountDownLatch` and uncompleted futures to verify behavior without depending on sleeps. Every auxiliary thread is awaited before the program exits.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class TimeoutInterruptionDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<String> pendingGet = new CompletableFuture<>();

        boolean timedOut = false;
        try {
            pendingGet.get(0, TimeUnit.MILLISECONDS);
        } catch (TimeoutException expected) {
            timedOut = true;
        }
        check(timedOut, "get(timeout) must time out");

        CountDownLatch getStarted = new CountDownLatch(1);
        AtomicBoolean getInterrupted = new AtomicBoolean(false);
        AtomicBoolean interruptCleared = new AtomicBoolean(false);

        Thread getWaiter = new Thread(() -> {
            getStarted.countDown();
            try {
                pendingGet.get();
                throw new AssertionError("pending get must be interrupted");
            } catch (InterruptedException expected) {
                getInterrupted.set(true);
                interruptCleared.set(!Thread.currentThread().isInterrupted());
            } catch (ExecutionException other) {
                throw new AssertionError(other);
            }
        }, "get-waiter");

        getWaiter.start();
        getStarted.await();
        getWaiter.interrupt();
        getWaiter.join();

        check(getInterrupted.get() && interruptCleared.get(),
              "get responds to interrupt");

        CompletableFuture<String> pendingJoin = new CompletableFuture<>();
        CountDownLatch joinStarted = new CountDownLatch(1);
        AtomicReference<String> joined = new AtomicReference<>();
        AtomicBoolean joinInterruptRetained = new AtomicBoolean(false);

        Thread joinWaiter = new Thread(() -> {
            joinStarted.countDown();
            joined.set(pendingJoin.join());
            joinInterruptRetained.set(Thread.currentThread().isInterrupted());
        }, "join-waiter");

        joinWaiter.start();
        joinStarted.await();
        joinWaiter.interrupt();
        pendingJoin.complete("READY");
        joinWaiter.join();

        check("READY".equals(joined.get())
              && joinInterruptRetained.get(),
              "join returns normally and preserves interrupt flag");

        System.out.println("timeoutException=" + timedOut);
        System.out.println("getInterrupted=" + getInterrupted.get());
        System.out.println("getInterruptFlagCleared=" + interruptCleared.get());
        System.out.println("joinResult=" + joined.get());
        System.out.println("joinInterruptFlagRetained=" +
            joinInterruptRetained.get());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 TimeoutInterruptionDemo.java
java TimeoutInterruptionDemo
```

**Verified stdout:**

```text
timeoutException=true
getInterrupted=true
getInterruptFlagCleared=true
joinResult=READY
joinInterruptFlagRetained=true
PASS
```

**Interpretation:**

- `get(0, MILLISECONDS)` on a pending future throws `TimeoutException` immediately because there is zero wait budget.
- Another thread waiting in `get()` is interrupted and enters the `InterruptedException` branch.
- `get-waiter`'s interrupt flag after receiving the exception is cleared; in this test that intentionally **measures behavior**, not a production handling pattern.
- `join-waiter` is interrupted before the future completes, yet `join()` still returns `"READY"` once the result is available, and the interrupt status remains recorded.
- The test uses no sleep durations to prove state, avoiding millisecond-level scheduler dependencies.

## 11. `CancellationException`: Special Case Not Wrapped Like Regular Errors

`CompletableFuture.cancel(mayInterruptIfRunning)` attempts to complete the future in cancelled state. For `CompletableFuture`, cancellation is represented as **exceptional completion with `CancellationException`**.

When calling `get` or `join` directly on the cancelled future itself, the exception can be **`CancellationException` directly**, not necessarily `ExecutionException` or `CompletionException`. Therefore:

```java
try {
    future.join();
} catch (CancellationException cancel) {
    // Future was cancelled.
} catch (CompletionException failure) {
    // Other failure; inspect failure.getCause().
}
```

**A dependent stage behaves differently.** If the parent future is cancelled, a stage such as `cancelled.thenApply(...)` typically completes **exceptionally with `CompletionException` whose cause is `CancellationException`**. Thus you cannot always claim “if the source is cancelled, `join` on every stage throws `CancellationException` directly.”

### Does `cancel(true)` stop a running computation?

**Do not believe `cancel(true)` definitely interrupts the background task.** The JavaDoc for `CompletableFuture.cancel` states that the `mayInterruptIfRunning` parameter **has no effect in this implementation**, because interruption is not used to control processing. Cancelling the **future state** does not necessarily stop I/O or CPU work being performed by another library or thread.

If business logic requires stopping real work, you need a cancellation token, I/O-side timeouts, an appropriate Future/Executor, or cooperative cancellation. Do not treat `isCancelled() == true` as proof that a background transaction has stopped.

### `isDone` and `isCompletedExceptionally` after cancel

A directly cancelled future can simultaneously satisfy:

- `isDone() == true`.
- `isCancelled() == true`.
- `isCompletedExceptionally() == true`.

These states do not contradict each other. `isDone` means completed in any form; `isCompletedExceptionally` includes cancellation.

## 12. Program 4 — `cancel`, `getNow`, and Dependent Failure

The file **`CancellationAndGetNowDemo.java`** explicitly checks the fallback case while pending and exceptions when cancelled.

```java
import java.util.concurrent.*;

public class CancellationAndGetNowDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<String> pending = new CompletableFuture<>();
        String before = pending.getNow("NOT_READY");
        pending.complete("READY");
        String after = pending.getNow("NOT_READY");

        check("NOT_READY".equals(before) && "READY".equals(after),
              "getNow is non-blocking");

        CompletableFuture<String> cancelled = new CompletableFuture<>();
        CompletableFuture<Integer> dependent =
            cancelled.thenApply(String::length);

        boolean cancellationAccepted = cancelled.cancel(true);
        boolean getCancelled = false;
        boolean joinCancelled = false;
        boolean getNowCancelled = false;
        boolean dependentWrapped = false;

        try {
            cancelled.get();
        } catch (CancellationException expected) {
            getCancelled = true;
        }

        try {
            cancelled.join();
        } catch (CancellationException expected) {
            joinCancelled = true;
        }

        try {
            cancelled.getNow("FALLBACK");
        } catch (CancellationException expected) {
            getNowCancelled = true;
        }

        try {
            dependent.join();
        } catch (CompletionException ex) {
            dependentWrapped =
                ex.getCause() instanceof CancellationException;
        }

        check(cancellationAccepted && cancelled.isCancelled(),
              "cancelled");
        check(cancelled.isDone() && cancelled.isCompletedExceptionally(),
              "cancelled state");
        check(getCancelled && joinCancelled && getNowCancelled,
              "cancellation exceptions");
        check(dependentWrapped, "dependent wraps cancellation");

        System.out.println("getNowPending=" + before);
        System.out.println("getNowCompleted=" + after);
        System.out.println("cancelAccepted=" + cancellationAccepted);
        System.out.println("isCancelled=" + cancelled.isCancelled());
        System.out.println("isCompletedExceptionally=" +
            cancelled.isCompletedExceptionally());
        System.out.println("getThrowsCancellation=" + getCancelled);
        System.out.println("joinThrowsCancellation=" + joinCancelled);
        System.out.println("getNowThrowsCancellation=" + getNowCancelled);
        System.out.println("dependentCompletionCauseCancellation=" +
            dependentWrapped);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 CancellationAndGetNowDemo.java
java CancellationAndGetNowDemo
```

**Verified stdout:**

```text
getNowPending=NOT_READY
getNowCompleted=READY
cancelAccepted=true
isCancelled=true
isCompletedExceptionally=true
getThrowsCancellation=true
joinThrowsCancellation=true
getNowThrowsCancellation=true
dependentCompletionCauseCancellation=true
PASS
```

**Explanation across three distinct cases:**

1. **Pending** future: `getNow("NOT_READY")` returns the fallback value.
2. **Normally completed** future: `getNow` returns `"READY"`.
3. **Cancelled** future: `getNow` does not return the fallback, throwing `CancellationException` instead. `get`/`join` on the cancelled future itself also throw `CancellationException` directly.
4. A dependent stage on the cancelled future can report the failure via `CompletionException` with cause `CancellationException`, showing that **pipeline position** affects the observed wrapper layer.

Do not convert every `CancellationException` into a “network error” or retry automatically. Cancellation can be a signal intentionally triggered by a user, request, or system.

## 13. Handling Errors in the Pipeline Without Blocking: `exceptionally`, `handle`, `whenComplete`

You do not always need to block first and then handle errors. `CompletableFuture` has stage transformations to **recover**, **record**, or **map** failures.

### `exceptionally`: recover on error

```java
CompletableFuture<Integer> safe =
    upstream.exceptionally(error -> -1);
```

If `upstream` completes normally, the value passes through. If upstream completes exceptionally, the callback is invoked and can return a fallback value of the same type T. This is **a new stage**; it does not turn an already-failed upstream into a success.

Do not use a fallback like `-1` in real applications if `-1` could be mistaken for a valid result or lose information. Choose a domain-meaningful result representation.

### `handle`: map both success and error

```java
CompletableFuture<String> normalized =
    upstream.handle((value, error) ->
        error == null ? "OK:" + value : "FAILED");
```

The `handle` callback receives **the value on success** and **the exception on failure**. It returns a new result and can change to **a different type**. This differs from `exceptionally`, which runs only on error and returns the same type T.

### `whenComplete`: observe side effects without automatically recovering

```java
CompletableFuture<Integer> observed =
    upstream.whenComplete((value, error) -> {
        if (error != null) {
            // Record logs/metrics; do not return a fallback value here.
        }
    });
```

`whenComplete` is for observation, not transforming results. When upstream fails, the stage from `whenComplete` generally **continues failing**. If the `whenComplete` callback itself throws an exception while upstream succeeded, the new stage can fail with that exception. If upstream already failed, the upstream error takes precedence per the method contract.

### Choosing the right goal

| Goal | Operator |
| --- | --- |
| Transform data on success | `thenApply` |
| Start another async step | `thenCompose` |
| Substitute a value on error | `exceptionally` |
| Use both value and error to build a new result | `handle` |
| Record result/error, preserve primary semantics | `whenComplete` |
| Await result at synchronous boundary | `get` or `join` |
| Await with timeout at synchronous boundary | `get(timeout,unit)` |

**Important:** callbacks may run on the stage-completing thread or an executor depending on the variant and pipeline state. Do not run long blocking I/O inside synchronous callbacks without understanding the executor, especially when using the ForkJoin common pool.

## 14. Program 5 — `whenComplete` Does Not Recover, `exceptionally` and `handle` Can Recover

The file **`FailureRecoveryDemo.java`** verifies all three methods above.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class FailureRecoveryDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) throws Exception {
        CompletableFuture<Integer> failed =
            CompletableFuture.completedFuture(5).thenApply(n -> {
                throw new IllegalStateException("bad-transform");
            });

        AtomicBoolean observed = new AtomicBoolean(false);
        CompletableFuture<Integer> observedOnly =
            failed.whenComplete((value, error) -> {
                observed.set(error != null);
            });

        boolean whenCompleteStillFails = false;
        try {
            observedOnly.join();
        } catch (CompletionException ex) {
            whenCompleteStillFails =
                ex.getCause() instanceof IllegalStateException;
        }

        int fallback = failed.exceptionally(error -> -1).join();
        int handled = failed.handle((value, error) ->
            error == null ? value : 0).get();
        int healthy = CompletableFuture.completedFuture(8)
            .thenApply(n -> n * 2).get();

        check(observed.get() && whenCompleteStillFails,
              "whenComplete observes, does not recover");
        check(fallback == -1 && handled == 0 && healthy == 16,
              "recovery operators");

        System.out.println("observedFailure=" + observed.get());
        System.out.println("whenCompleteStillFails=" +
            whenCompleteStillFails);
        System.out.println("exceptionallyFallback=" + fallback);
        System.out.println("handleFallback=" + handled);
        System.out.println("healthyPipeline=" + healthy);
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 FailureRecoveryDemo.java
java FailureRecoveryDemo
```

**Verified stdout:**

```text
observedFailure=true
whenCompleteStillFails=true
exceptionallyFallback=-1
handleFallback=0
healthyPipeline=16
PASS
```

**Key points to understand:**

- Upstream fails because `IllegalStateException` is thrown from `thenApply`.
- `whenComplete` is invoked, recording the error, yet `observedOnly.join()` still throws `CompletionException`.
- `exceptionally` on upstream creates a new stage yielding `-1`.
- `handle` also creates a new result `0` per its specific logic.
- A healthy pipeline does not trigger fallbacks, still yielding `16`.
- Recovery is **intentional and typed**, not a `try/catch` catching all exceptions and returning null.

## 15. Being Careful with Multi-Layered Exception Causes

An application may receive a wrapper chain:

```text
ExecutionException
    -> CompletionException
         -> IOException
```

or:

```text
CompletionException
    -> IllegalArgumentException
```

The exact structure depends on how the library creates the future, whether it completed with a `CompletionException` already, and where in the pipeline the stage is observed.

### Controlled unwrapping principle

If you need to classify causes, you can unwrap **only the wrappers you actually know** while retaining the full exception for diagnostics:

```java
// Standalone illustrative snippet on Throwable manipulation, not
// a program with main().
static Throwable rootOfCompletion(Throwable error) {
    Throwable current = error;
    while ((current instanceof ExecutionException
            || current instanceof CompletionException)
           && current.getCause() != null) {
        current = current.getCause();
    }
    return current;
}
```

This is an **illustrative pattern for async exceptions**, not a universal “get root cause” function for every possible situation on the JVM. In production code, retain the original exception for tracing and restrict unwrapping to application-layer boundaries.

**Do not automatically unwrap `CancellationException` into an error and retry.** Cancellation is a state that may have been intentionally requested by a user or system. Handle it as a control signal when the contract distinguishes cancellation.

### Do not swallow errors by catching `Exception`

The following pattern is an anti-pattern:

```java
// Flawed design in the vast majority of cases.
try {
    return future.join();
} catch (Exception ignored) {
    return null;
}
```

It can turn a severe error into an apparently valid `null` and hide the distinction between “not found,” “task failed,” and “task cancelled.” Design an explicit result type or map exceptions to genuine domain errors.

## 16. Where Should `get`/`join` Be Called?

In an asynchronous architecture, calling `get/join` at **every stage** defeats the purpose of `CompletableFuture`:

```java
// Discouraged: blocking right inside a callback.
CompletableFuture<Integer> result =
    CompletableFuture.completedFuture("key")
        .thenApply(key -> lookupAsync(key).join());
```

The snippet above can block the thread executing the callback. If `lookupAsync` also needs a thread-bounded executor, there is a risk of thread exhaustion, stalls, or deadlock depending on executor design.

Replace with composition:

```java
// Appropriate when lookupAsync returns CompletableFuture<Integer>.
CompletableFuture<Integer> result =
    CompletableFuture.completedFuture("key")
        .thenCompose(key -> lookupAsync(key));
```

**Note:** both snippets assume `lookupAsync` exists in application code; they are not standalone runnable programs. A full runnable demo for `thenCompose` appeared in section 7.

There are three reasonable places to use `get/join`:

1. **True synchronous boundaries:** `main`, CLI tools, or tests needing to await the final result.
2. **Adapter layers required to return synchronous values:** with explicit timeout, interruption, and exception policies.
3. **Stage verification tests:** waiting for a future to complete to assert results/causes, always ensuring the stage can finish or setting timeouts in non-deterministic async tests.

In web/event-loop layers or request-serving executors, avoid prolonged blocking. If the framework supports returning `CompletionStage` or async callbacks, prefer forwarding the asynchronous result per contract.

### `get`/`join` do not turn async work completely synchronous

A stage may have already been running in the background, and `join` merely waits for its outcome. The difference between `get`/`join` lies primarily in **waiting and exception contracts**, not that one method “runs the task” and the other “does not run the task.”

## 17. Managing Timeouts, Interruption, and Cancellation in Services

A synchronous service calling into a `CompletableFuture` needs three separate decisions:

### Maximum wait duration

Use `get(timeout)` when the caller must respond within a deadline. On timeout, decide whether background work continues or is cancelled; never implicitly assume `TimeoutException` means the task stopped.

### Stop requests via interruption

When `InterruptedException` occurs, preserve the cancellation signal and interrupt flag if not rethrowing. Never loop calling `get()` endlessly inside a `catch`, as that can defeat thread shutdown.

### Cancellation requests on the future itself

`CancellationException` may surface directly from `get`/`join` on a cancelled future, or inside a wrapper's cause on a dependent. Map it explicitly to a “cancelled” status instead of labelling it identically to a computation failure.

### Retrying carefully

Retry only for error types and business operations that permit it. If a task timed out at the caller yet kept running, a new retry can cause duplicate work. For side-effecting operations (payments, creating orders, sending emails), require idempotency and clear background outcome states.

### Do not lose stack traces and causes

When mapping errors, pass the cause into the new exception or record trace IDs/stack traces where observable. Return safe messages to users without leaking sensitive internal details, while never erasing diagnostic data from the system.

## 18. Decision Table for Practical Scenarios

| Need | Approach |
| --- | --- |
| Await final result in simple CLI/test, wanting concise syntax | `join()` + handle `CompletionException`/`CancellationException` at boundary |
| Call library via `Future<T>` interface | `get()` |
| Need checked exceptions and explicit interrupt policy | `get()` |
| Need caller wait timeout using Java 8 APIs | `get(timeout,TimeUnit)` |
| Need immediate non-blocking check | `getNow(default)`, understanding errors are still thrown |
| Handle fallback when future fails | `exceptionally` |
| Transform both success and failure | `handle` |
| Log/record metrics on completion | `whenComplete` |
| Chain async operations returning `CompletableFuture` | `thenCompose` |
| Handle cancelled tasks | Recognize `CancellationException` and parent/child stages |
| Need real deadline for I/O | Timeout/cancellation at I/O layer or scheduler; not just `get(timeout)` |
| Avoid blocking executors | Use non-blocking pipelines and synchronize only at boundaries |
| Identify root exception | Inspect `getCause()`, optionally unwrap known wrappers |
| Maintain Java 8 compatibility | Use Java 8 APIs; avoid convenience APIs from newer versions |

### Compared to traditional `Future`

`Future.get` provides one waiting gate for a result. `CompletableFuture` adds the ability to **compose** stages, handle results/errors via callbacks, and coordinate multiple steps. Thus, when using `CompletableFuture`, the strength is not merely swapping `get` for `join`: the strength is **structuring asynchronous processing flows** and deciding how to wait only at the exact necessary boundary.

## 19. Essential Test Matrix

| Test | Setup | Expected |
| --- | --- | --- |
| Completed normal | `completedFuture("OK")` | `get`/`join` return OK |
| Root IOException | `completeExceptionally(new IOException(...))` | `get`: `ExecutionException`; `join`: `CompletionException` |
| Error cause | Inspect wrapper's `getCause()` | Root `IOException` preserved |
| Lambda failure | `thenApply` throws `IllegalArgumentException` | Dependent stage fails exceptionally |
| Prewrapped error | `completeExceptionally(new CompletionException(root))` | `get` sees `ExecutionException` with root; `join` may preserve wrapper |
| getNow pending | Not yet completed | Returns fallback immediately |
| getNow completed | Completed normally | Returns actual value |
| getNow cancelled | Cancelled future | Throws `CancellationException`, no fallback |
| Direct cancellation | `cancel(true)` | `get`/`join` throw `CancellationException` directly |
| Dependent of cancelled stage | `thenApply` attached to cancelled future | `join` may throw `CompletionException`, cause cancellation |
| isDone on cancel | Cancelled future | true |
| isCompletedExceptionally on cancel | Cancelled future | true |
| Timeout pending | `get(0, MILLISECONDS)` | `TimeoutException` |
| Completion after timeout | Future completes after caller timeout | Future can still succeed |
| get interrupted | Thread waiting on pending `get` interrupted | `InterruptedException` |
| Interrupt flag after get | Catch `InterruptedException` | Flag was cleared in test |
| join while interrupted | Thread interrupted, future later completes | `join` returns result, interrupt status retained |
| exceptionally | Failure + fallback | Creates stage with fallback value |
| handle | Failure + mapping | Creates recovered stage |
| whenComplete | Failure + observer | Records error, remains failed |
| Healthy chain | `thenApply` on `completedFuture` | Correct transformed result |
| thenCompose | Callback returns `CompletableFuture` | Does not create nested future |
| Service mapping | Root error vs cancellation | Does not conflate business categories |
| Async executor | Blocking `join` inside callback | Reviewed to avoid stalls/starvation |
| Java 8 compatibility | Compile with `--release 8` | No calls to Java 9+ APIs |

**Do not just test `assertThrows(Exception.class)`**. The lesson's goal is accurately distinguishing **exception classes, causes, and future states**. Use fixture-completed futures for deterministic tests; for real concurrency tests, use latches/synchronization instead of arbitrary sleeps.

## 20. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `join` throws no errors because it lacks `throws` | Runtime exceptions still fail the flow | Catch/propagate per contract |
| Catching only `ExecutionException` when calling `join` | Misses `CompletionException` | Catch the wrapper matching the API |
| Catching only `CompletionException` when future is cancelled | Misses direct `CancellationException` | Handle cancellation separately |
| Catching `InterruptedException` and ignoring it | Thread fails to shut down properly | Restore flag or propagate |
| Using `get()` without a deadline in SLA requests | Can wait forever | `get(timeout)` and deadline policy |
| Assuming `get(timeout)` cancels the task | Work can still keep running | Design cancellation/I/O timeouts |
| Using `getNow(default)` as error recovery | Exceptional completion still throws | `exceptionally`/`handle` |
| Using `whenComplete` to substitute a value on error | Error still propagates | `exceptionally` or `handle` |
| Using `exceptionally` and swallowing every `Throwable` | Masks programming/cancel errors | Classify causes explicitly |
| Using `cancel(true)` as proof the worker stopped | `CompletableFuture` does not force-interrupt tasks | Cooperative cancellation/I/O timeouts |
| Calling `join()` inside callbacks on small pools | Stalls or deadlock | `thenCompose`/non-blocking |
| Retrying every `TimeoutException` | Can duplicate side effects | Idempotency + retry policy |
| Dropping cause when translating exceptions | Loses debugging context | Wrap cause or trace |
| Using `failedFuture` in Java 8 code | API exists from Java 9 | `new CompletableFuture` + `completeExceptionally` |
| Using `orTimeout` in Java 8 code | API exists from Java 9 | `get(timeout)` / suitable scheduler |
| Claiming every async error always has one wrapper | Wrapper depth can vary | Inspect actual chain and unit tests |
| Checking only `isDone` before `get` and assuming success | `isDone` is also true on error/cancel | Check result or completion status |
| Guessing backend task stopped when future is cancelled | Side effects can still occur | Design task lifecycle separately |

## 21. Practical Exercises with Answers

### Exercise 1 — Checked vs. unchecked

**Prompt:** A `CompletableFuture<Integer>` was completed exceptionally with `IllegalStateException("bad")`. Distinguish the exceptions from `get()` and `join()`.

**Answer:** `get` throws `ExecutionException` whose `getCause()` is `IllegalStateException`; `join` throws `CompletionException` whose `getCause()` is also `IllegalStateException`. Do not catch `IllegalStateException` directly as the top-level exception from either API in normal cases.

### Exercise 2 — Cancelled future

**Prompt:** Call `cancel(true)` on an uncompleted future, then call `get` and `join` on that future itself. Do both necessarily throw the wrappers from Exercise 1?

**Answer:** No. Both may throw `CancellationException` directly. `cancel(true)` does not prove the underlying computation was interrupted.

### Exercise 3 — `getNow`

**Prompt:** Future is not yet completed; what does `getNow(99)` return? What if the future completed exceptionally?

**Answer:** Pending returns `99` immediately. If the future completed exceptionally, it may throw an unchecked exception rather than using `99` as an error fallback.

### Exercise 4 — Timeout

**Prompt:** Call `get(100, MILLISECONDS)` and catch `TimeoutException`. Is the future guaranteed to be cancelled?

**Answer:** No. Only the caller ran out of wait time; the future's state may still be pending. A separate policy is needed for continuing/cancelling/retrying work.

### Exercise 5 — Interruption

**Prompt:** A thread waiting on `get` is interrupted. If catching `InterruptedException` and unable to throw further, what should be done?

**Answer:** Typically call `Thread.currentThread().interrupt()` and then handle/propagate the cancellation state per service contract, avoiding swallowing the signal.

### Exercise 6 — When to use `exceptionally`?

**Prompt:** A stage fails, but business rules allow returning a fallback result. Can `whenComplete` replace `exceptionally`?

**Answer:** No. `whenComplete` observes completion, whereas `exceptionally` can produce a successful stage by returning an appropriate fallback.

### Exercise 7 — `thenCompose` or `thenApply`?

**Prompt:** `lookupAsync(id)` returns `CompletableFuture<Order>`. Wanting a `CompletableFuture<Order>` as the final result instead of a nested future, which should be chosen?

**Answer:** Use `thenCompose(id -> lookupAsync(id))`. Never call `join` inside the callback when asynchronous composition is possible.

### Exercise 8 — Cancellation on a dependent

**Prompt:** Stage A is cancelled; stage B was created via `A.thenApply(...)`. Why can `B.join()` throw `CompletionException` instead of `CancellationException` directly?

**Answer:** B is a **dependent stage completed exceptionally** due to upstream cancellation, and the error may be wrapped in `CompletionException`; inspect the cause.

### Exercise 9 — API needing timeout on Java 8

**Prompt:** A synchronous function must wait at most 300 ms to read a `CompletableFuture`'s result. Can `join(300, MILLISECONDS)` be used?

**Answer:** No such overload exists in Java 8. Use `get(300, TimeUnit.MILLISECONDS)` and handle `TimeoutException`, `InterruptedException`, `ExecutionException`, and `CancellationException`.

### Exercise 10 — Translating exceptions for controller layer

**Prompt:** A controller calls a future that failed due to `IOException`. Should the raw `CompletionException` stack trace be returned to the client?

**Answer:** No. Classify the cause, return a safe error code and message per contract; log/trace with context and cause for system diagnostics.

## 22. Self-Check Questions

**1. Which interface does `CompletableFuture`'s `get()` inherit its contract from?**  
`Future<T>`.

**2. On success, do `get` and `join` return different values?**  
No; both return result T.

**3. Which wrapper does `get` throw when a task fails?**  
`ExecutionException` in normal failure cases.

**4. Which wrapper does `join` throw when a task fails?**  
`CompletionException` in normal failure cases.

**5. Why do checked vs. unchecked here not indicate error severity?**  
They reflect API contract design; you must inspect the root cause and business context.

**6. Does `get` have a waiting-timeout overload?**  
Yes: `get(long, TimeUnit)`.

**7. Does Java 8 `join` have a timeout overload?**  
No.

**8. Does `TimeoutException` from `get(timeout)` automatically cancel the future?**  
No.

**9. When directly cancelled, do `get`/`join` always throw the standard wrappers?**  
No, they may throw `CancellationException` directly.

**10. Does `getNow(default)` use `default` to handle an error that already happened?**  
No; `default` applies when the future has not yet completed.

**11. Does `whenComplete` automatically recover?**  
No, it primarily observes completion.

**12. How does `exceptionally` differ from `handle`?**  
`exceptionally` runs on error to provide a fallback of the same type; `handle` receives both value and error and can produce a new type.

**13. When a dependent future fails from source, can the cause pass through multiple wrappers?**  
Yes. Inspect the chain carefully without assuming fixed depth.

**14. Does `CompletableFuture.cancel(true)` guarantee interrupting a running task?**  
No.

**15. When should `thenCompose` be chosen?**  
When a callback returns another `CompletableFuture`/`CompletionStage` and you want to flatten the async pipeline.

## Official Java SE 8 Documentation

- [CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html) — `get`, `join`, `getNow`, `completeExceptionally`, `cancel`, `exceptionally`, `handle`, `whenComplete`, and `thenCompose`.
- [CompletionStage](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionStage.html) — composition contracts and result/error-handling callbacks.
- [Future](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/Future.html) — `get()`, `get(timeout)`, and cancellation.
- [ExecutionException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ExecutionException.html) — checked wrapper of `Future.get`.
- [CompletionException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionException.html) — unchecked wrapper of `CompletableFuture`.
- [CancellationException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CancellationException.html) — cancellation status.
- [TimeoutException](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeoutException.html) — wait timeout expiration.
- [TimeUnit](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/TimeUnit.html) — time units for `get(timeout)`.
- [InterruptedException](https://docs.oracle.com/javase/8/docs/api/java/lang/InterruptedException.html) and [Thread](https://docs.oracle.com/javase/8/docs/api/java/lang/Thread.html) — interrupt signal and interrupt flag.
- [CountDownLatch](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountDownLatch.html) — coordinating concurrency tests without guessing thread scheduling.

**Remember:** `get` and `join` both await results yet differ in **exception contracts**: normal errors come via `ExecutionException` (checked) or `CompletionException` (unchecked), whereas cancellation may throw `CancellationException` directly. `get(timeout)` bounds **wait time** without automatically stopping tasks; `get` responds to interruption while `join` declares no `InterruptedException`. In async applications, prefer `thenCompose` and error-handling stages where appropriate; block only at intentional boundaries and always preserve root causes for diagnostics.
