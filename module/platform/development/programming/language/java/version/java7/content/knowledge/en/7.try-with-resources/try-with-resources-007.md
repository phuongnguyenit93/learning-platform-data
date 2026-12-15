# Java 7 — try-with-resources: Relationship with catch, finally, and return

## 1. Nature of try-with-resources

**Try-with-resources** (TWR), introduced in Java 7 and continuing in use in modern Java, is a `try` construct for managing the lifecycle of objects implementing `AutoCloseable`. The key point is not merely “automatically calling `close()`”, but that **resource closing happens at a deterministic point in the control flow**, even when the `try` body throws an exception or executes `return`.

The full syntax can include `catch` and `finally`:

```java
try (ResourceType resource = acquire()) {
    use(resource);
} catch (SomeException ex) {
    handle(ex);
} finally {
    finishUnrelatedWork();
}
```

This is **illustrative code**, not a standalone compilable program because `ResourceType`, `acquire`, `use`, `SomeException`, `handle`, and `finishUnrelatedWork` represent a project's API. In real code, `ResourceType` must be a subtype of `AutoCloseable`, and checked exceptions from initialization/`try` body/`close()` must be caught or declared via `throws`.

**Rule to remember:** For a single TWR statement, execution conceptually proceeds as:

1. Initialize resources in the `try (...)` parentheses.
2. Execute the `try { ... }` body.
3. **Automatically close** initialized resources, whether the body completes normally or is exiting via `return`/exception.
4. If an exception needs catching, enter the matching `catch` **after attempting to close resources**.
5. Run `finally` if declared, after the `try` body and/or `catch`.
6. Complete the pending action: return a value, propagate an exception, or continue execution.

A simple diagram:

```text
Initialize resources
       │
       ▼
    try body ─── normal / return / throw
       │
       ▼
Auto-close resources (reverse open order)
       │
       ├── Unhandled exception remains ──► matching catch (if any)
       │                                         │
       └─────────────────────────────────────────┘
                                                 │
                                                 ▼
                                              finally
                                                 │
                                                 ▼
                                  Continue / return / propagate
```

*Note:* This is a **conceptual diagram**. If initializing a second resource fails, previously initialized resources are still closed; errors from initialization and closing also participate in the exception/suppression mechanism.

### 1.1. Why Does `finally` No Longer Handle Closing Resources?

Before TWR, developers had to place `close()` in `finally` themselves and handle additional errors that could occur inside `close()` itself. For resources implementing `AutoCloseable`, let TWR handle closing. `finally`, if needed, is reserved for **other** actions such as recording state, releasing a condition outside `AutoCloseable`, or updating monitoring metrics.

Not every program needs all three blocks: a TWR without `catch` and `finally` is completely valid if the method lets exceptions propagate to its caller.

## 2. Order: try body → close → catch → finally

Consider a short example:

```java
try (var reader = java.nio.file.Files.newBufferedReader(path)) {
    return reader.readLine();
} catch (java.io.IOException ex) {
    reportReadFailure(ex);
    return null;
} finally {
    recordFinishedAttempt();
}
```

This is **illustrative code inside a method**; `path`, `reportReadFailure`, and `recordFinishedAttempt` must be declared. `var` requires Java 10+, so it was not available on JDK 7; yet TWR and the rule of closing before `catch`/`finally` are from Java 7 and still apply. In complete runnable code later, the lesson uses explicit resource types to avoid confusion.

If `reader.readLine()` succeeds and `reader.close()` also succeeds, the return value is computed, the resource closes, `finally` executes, and only then does the method complete `return`. The `catch` block does not run.

If `readLine()` throws `IOException`, closing the resource is attempted first; afterward `catch (IOException)` handles the error and `finally` still runs. If `close()` also throws an error, the close exception becomes a **suppressed** exception on the primary read exception.

If `readLine()` succeeds yet `close()` throws `IOException`, **the `catch` block can still receive the error from `close()`**. This is especially important when the `try` body has a `return`: it might seem the method already returned, when in reality closing must still complete first.

### 2.1. A Single `catch` Can Receive Errors from Three Places

With TWR:

```java
try (var resource = open()) {
    perform(resource);
} catch (java.io.IOException ex) {
    handle(ex);
}
```

This is a structural example inside a method with appropriate APIs. The `IOException` caught by `catch` could originate from:

- **Initialization:** `open()` fails; if earlier resources were created, Java closes them.
- **Processing:** `perform(resource)` throws an error.
- **Closing:** `resource.close()` throws an error, when there was no prior primary exception from execution.

Do not assume every `IOException` in `catch` came from a “read” operation in the `try` body. When exact error origin must be identified, preserve the exception and stack trace, add controlled context, or split processing phases per the business contract.

### 2.2. Can Resources Be Used Directly in `catch`/`finally`?

A resource **declared directly in `try (Type r = ...)`** is scoped to the resource specification and the `try` body; you cannot simply refer to `r` by name from an outer `catch` or `finally`. This example is intentionally invalid:

```java
try (java.io.BufferedReader reader =
         java.nio.file.Files.newBufferedReader(path)) {
    reader.readLine();
} finally {
    // Scope error: reader is not accessible by name here.
    System.out.println(reader);
}
```

Normally there is no need to keep a reference in `finally` because TWR handles closing. Since Java 9, a **previously declared `final`/effectively final** variable can be placed in the resource specification as `try (existingReader)`. That does not alter the close/`catch`/`finally` order and does not permit continuing to read the resource after it has closed.

## 3. `return` Inside `try`: Pending Value, Does Not Skip Close

The most commonly misunderstood rule: **`return` in a TWR body does not jump out of the method immediately**. Java evaluates the return expression, then closes the resource and runs `finally` before the return completes, unless exit is replaced by an exception or another abrupt completion.

Simple example with a resource closing cleanly:

```java
static String firstLine(java.nio.file.Path file) throws java.io.IOException {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(file)) {
        return reader.readLine();
    }
}
```

This is a **complete method to place inside a class**, not a standalone runnable program since there is no `main`. On a successful read, Java still calls `reader.close()` before returning the read string. If reading or closing throws `IOException`, the method can throw the error under `throws IOException` instead of returning a string.

Do not write:

```java
try (java.io.BufferedReader reader =
         java.nio.file.Files.newBufferedReader(file)) {
    String line = reader.readLine();
    reader.close(); // Do not close manually: TWR will still auto-close.
    return line;
}
```

This snippet is also illustrative only; **avoid calling `close()` manually in a TWR body** unless there is a specific reason. Closing manually before automatic management can trigger double-close or cause subsequent operations on the resource to fail, and not all `AutoCloseable` implementations guarantee safe repeated closes.

### 3.1. Two Branches to Distinguish

| What Happens When the `try` Body Hits `return value;` | Outcome |
| --- | --- |
| Every resource closes cleanly; `finally` completes normally | Method returns the already-computed `value`. |
| `close()` throws an exception and there was no prior primary error | The pending `return` is **discarded**; the close exception can be handled by `catch` or propagate outward. |
| `close()` throws an exception; a matching `catch` handles it and executes `return fallback;` | The original return is no longer in effect; when `finally` completes normally, the result from `catch` is returned. |
| `finally` throws a new exception | The new exception can **override** the pending return or exception; avoid unless intentional. |
| `finally` executes `return other;` | The value from `finally` can **override** both the prior return and any exception; do not design code this way. |

Thus, “having `return` in `try` guarantees returning that value” is **false**. Completing resource closing is part of finishing TWR.

### 3.2. When Is the Return Expression Evaluated?

In:

```java
int result = 7;
try (MyResource resource = openResource()) {
    return result;
}
```

This is an illustrative snippet inside an `int`-returning method with application-defined resource class/method. The expression `result` is evaluated when `return` is encountered, after which Java closes the resource. Changing the local variable's value in another operation does not “recompute” the already-evaluated return expression. However, if `close` throws an error, the return action may fail to complete.

When returning an **object reference**, that object itself may still be mutable; having evaluated the reference does not freeze the object or prevent it from being modified. That is an aliasing/mutability concern distinct from try-with-resources.

## 4. `catch` Runs After Auto-Close, Even When the Error Comes from Close

Consider a custom resource:

```java
static final class TestResource implements AutoCloseable {
    @Override public void close() throws java.io.IOException {
        throw new java.io.IOException("close failed");
    }
}
```

This is a **class declaration to place inside an enclosing class**, simulating a close failure.

```java
static String attempt() {
    try (TestResource resource = new TestResource()) {
        return "ready";
    } catch (java.io.IOException ex) {
        return "fallback";
    }
}
```

This is a **method placed in the same class declaring TestResource**. The result is `"fallback"`, **not** `"ready"`: when Java tries to close the resource, `close()` throws `IOException`, cancelling the pending return; `catch` catches the error and picks a different value.

A `catch` block can have its own `return` or `throw`, yet `finally` on the same TWR statement still executes after `catch` during normal JVM execution. Therefore, do not rely on a `return` inside `catch` to “skip” `finally` logic.

## 5. Relationship with `finally`: Still Executes After Auto-Close and `catch`

A TWR statement can have a `finally`:

```java
try (java.io.BufferedReader reader =
         java.nio.file.Files.newBufferedReader(path)) {
    process(reader);
} catch (java.io.IOException ex) {
    report(ex);
} finally {
    reportAttemptFinished();
}
```

This is an illustrative structure inside a method. The exact order is:

- Read/process inside `try`.
- Close `reader` via TWR.
- If an error is thrown, select the matching `catch`.
- Execute `reportAttemptFinished()` in `finally`.
- Then continue or exit the method.

Even if `try` or `catch` has a `return`, `finally` still runs before the return completes under normal Java execution flow. If `finally` completes normally, it **does not replace** the pending return value or exception.

**Exception to keep in mind:** `finally` is not guaranteed to run if the entire JVM terminates abnormally, such as when the process is forcibly killed. Never use `finally` as an absolute data-durability guarantee when a system loses power or is killed.

### 5.1. Do Not `return` Inside `finally`

**Intentionally flawed design** example:

```java
static int dangerous() {
    try {
        throw new IllegalStateException("original failure");
    } finally {
        return 0; // Masks the original exception.
    }
}
```

The code above compiles, yet `finally` completes with `return 0`, causing the caller **not to see `IllegalStateException`**. In real code, avoid `return`/`break`/`continue` and unintended exceptions from `finally` because they can override the original exit reason. TWR eliminates most reasons to close resources directly in `finally`, reducing this risk.

### 5.2. Where Is `finally` Still Useful?

- Recording the end of an attempt, provided the recording cannot disrupt a pending error flow.
- Ending a state/condition not represented by an `AutoCloseable`, if genuinely necessary.
- Adding simple telemetry whose error handling is controlled.

For cleanup of a resource **that can implement `AutoCloseable`**, prefer TWR. If `finally` cleanup itself risks throwing an exception, design it so it does not accidentally mask the original error; in many cases, turning the cleanup into a lifecycle-managed resource is safer and cleaner.

## 6. When Both `try` Body and `close` Throw Errors: Primary and Suppressed

A major feature of TWR since Java 7 is preserving the **primary exception** and storing **resource-closing errors** as *suppressed exceptions* when a prior exception exists.

Suppose:

```java
try (FailingClose resource = new FailingClose()) {
    throw new IllegalStateException("body failed");
} catch (IllegalStateException ex) {
    System.out.println(ex.getMessage()); // "body failed"
    for (Throwable extra : ex.getSuppressed()) {
        System.out.println(extra.getMessage());
    }
}
```

This is an illustrative snippet inside a method with a `FailingClose` class implementing `AutoCloseable` and throwing in `close()`. When `try` throws `IllegalStateException` and then `close` throws an error, **the error in the `try` body is kept as primary**, while the close error is attached to `ex.getSuppressed()`. Thus the program does not lose the root cause the way a manual `finally` closing resources can.

Distinguish between:

- **`ex.getCause()`:** a causal relationship established by code/API.
- **`ex.getSuppressed()`:** secondary exceptions attached to a primary error, typically from automatic resource closing.

A `Throwable` can have both a cause and suppressed exceptions. If logged with an API accepting the `Throwable` itself, a proper logging system can print both cause and suppressed; logging only `getMessage()` is insufficient for diagnosis.

### 6.1. When There Is No `try`-Body Error Yet Multiple Closes Fail

If two resources `A`, `B` are initialized in that order, Java closes **B first, A second**. If the `try` body completes normally yet both closes throw errors, **B's** close error typically becomes the primary exception; **A's** close error is attached as suppressed.

Conversely, if the `try` body already threw an error, the body's exception is primary; B's and A's close errors appear in the suppressed list in that order. Resources are still attempted to be closed in order even when `B.close()` encounters an error.

## 7. Complete Java 17+ Program Illustrating All Three Flows

This example intentionally simulates self-closing resources, with or without throwing exceptions, so stdout **does not depend on the filesystem, database, network, or wall-clock time**.

Create the file **`ResourceFlowDemo.java`**:

```java
import java.io.IOException;

public class ResourceFlowDemo {
    static final class NamedResource implements AutoCloseable {
        private final String name;
        private final boolean failOnClose;

        NamedResource(String name, boolean failOnClose) {
            this.name = name;
            this.failOnClose = failOnClose;
            System.out.println("open " + name);
        }

        @Override
        public void close() throws IOException {
            System.out.println("close " + name);
            if (failOnClose) {
                throw new IOException("closing " + name);
            }
        }
    }

    static String normalReturn() {
        try (NamedResource resource = new NamedResource("normal", false)) {
            System.out.println("body normal");
            return "ok";
        } catch (IOException ex) {
            return "not expected";
        } finally {
            System.out.println("finally normal");
        }
    }

    static String failedClose() {
        try (NamedResource resource = new NamedResource("failed", true)) {
            System.out.println("body return pending");
            return "will be cancelled";
        } catch (IOException ex) {
            System.out.println("catch " + ex.getMessage());
            return "fallback";
        } finally {
            System.out.println("finally failed");
        }
    }

    static void bodyAndCloseFail() throws IOException {
        try (NamedResource first = new NamedResource("A", true);
             NamedResource second = new NamedResource("B", true)) {
            System.out.println("body throws");
            throw new IllegalStateException("body error");
        } catch (IllegalStateException ex) {
            System.out.println("catch " + ex.getMessage());
            for (Throwable suppressed : ex.getSuppressed()) {
                System.out.println("suppressed " + suppressed.getMessage());
            }
        } finally {
            System.out.println("finally both");
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.println("result normal = " + normalReturn());
        System.out.println("result failed = " + failedClose());
        bodyAndCloseFail();
    }
}
```

Compile and run:

```bash
javac --release 17 ResourceFlowDemo.java
java ResourceFlowDemo
```

**Exact stdout:**

```text
open normal
body normal
close normal
finally normal
result normal = ok
open failed
body return pending
close failed
catch closing failed
finally failed
result failed = fallback
open A
open B
body throws
close B
close A
catch body error
suppressed closing B
suppressed closing A
finally both
```

### Flow-by-Flow Analysis

**Flow 1 — `normalReturn()`:**

1. Prints `open normal` on initialization.
2. Prints `body normal`, then hits `return "ok"`.
3. Before actually returning `"ok"`, TWR calls `close()` and prints `close normal`.
4. Because closing succeeded, `catch` does not run; `finally` prints `finally normal`.
5. Only afterward does `main` print `result normal = ok`.

**Flow 2 — `failedClose()`:**

1. Prints `open failed` and `body return pending`.
2. `return "will be cancelled"` prepares to return a result, yet `close()` prints `close failed` and throws `IOException("closing failed")`.
3. The close exception **replaces the return flow**, is caught by `catch (IOException)`, prints `catch closing failed`, and chooses `return "fallback"`.
4. `finally` still prints `finally failed`.
5. Finally `main` receives and prints `result failed = fallback`. The string `"will be cancelled"` never becomes the return value of this call.

**Flow 3 — `bodyAndCloseFail()`:**

1. Initializes A then B, hence the log shows `open A`, `open B`.
2. The `try` body prints `body throws` and throws `IllegalStateException("body error")`.
3. Auto-close runs **B then A**; both throw `IOException`, yet they are attached as suppressed onto the body error.
4. `catch (IllegalStateException)` prints `catch body error` and the two suppressed messages in order `closing B`, `closing A`.
5. Finally, `finally` prints `finally both`. The method can complete normally because `catch` handled the primary error; declaring `throws IOException` remains a valid method contract.

**Conclusion from code:** TWR closes resources **before** `catch`/`finally` at the same level run, does not skip close on `return`, and does not lose the primary error when closing resources also fails.

## 8. Scenarios and Behavioral Order to Remember

| Status in `try` Body | Resource Close | `catch` | `finally` | Observable Outcome |
| --- | --- | --- | --- | --- |
| Runs to end, no error | Succeeds | Does not run | Runs if present | Continues after statement. |
| Runs to end, no error | Throws exception | Matching `catch` runs if present | Runs if present | Close exception is the error to handle or propagate. |
| `return value` | Succeeds | Does not run | Runs if present | Returns `value` (if `finally` does not override). |
| `return value` | Throws exception | Matching `catch` may run | Runs if present | Pending return is replaced by exception; `catch` may decide another return. |
| Body throws exception E | Close succeeds | Catches E if present | Runs if present | E is handled or propagated. |
| Body throws E | Close also throws F | Catches E if present | Runs if present | E is normally primary; F is in `E.getSuppressed()`. |
| Body throws E | Close throws F | `catch` only matches F, not E | Runs if present | `catch` F cannot handle E; E continues propagating unless replaced by another behavior. |
| Initializing later resource fails | Earlier resource is closed | `catch` matching init error if present | Runs if present | Does not enter `try` body; does not leave initialized resources behind. |
| `catch` has `return result` | Resources already closed | Pending return | `finally` still runs | Returns from `catch` if `finally` completes normally. |

The table assumes Java continues normal execution and the `finally` block itself does not throw a new exception or execute `return` to alter the outcome. When `finally` completes abruptly, standard control-flow replacement rules still apply just as with ordinary `try/catch/finally`.

## 9. Multiple Resources: Open/Close Order and `catch` Scope

TWR allows multiple resources:

```java
try (java.io.InputStream in = java.nio.file.Files.newInputStream(source);
     java.io.OutputStream out = java.nio.file.Files.newOutputStream(target)) {
    in.transferTo(out);
} catch (java.io.IOException ex) {
    handleCopyFailure(ex);
} finally {
    recordCopyFinished();
}
```

This is illustrative code inside a method with `source`, `target`, `handleCopyFailure`, and `recordCopyFinished`. `InputStream.transferTo` is from Java 9 and runs on JDK 17+; TWR reverse-closing logic has existed since Java 7.

Sequence when all initializations succeed:

1. Create `in`.
2. Create `out`.
3. Run `in.transferTo(out)`.
4. Close `out`.
5. Close `in`.
6. If there is an unhandled exception, enter `catch`.
7. Run `finally`.

If creating `out` fails, `in` **is still closed automatically** before `catch` handles the initialization error. If closing `out` fails, Java still attempts to close `in`. If the initial error came from `transferTo`, close errors become suppressed.

In real file-copying code, you must consider overwrite mode, atomicity, cleanup of the destination file on copy failure, and permissions. **TWR manages closing resources; it does not guarantee a business operation is an atomic transaction or succeeded.**

## 10. Checked Exceptions from Close: Must Be Accounted for in Method Design

`AutoCloseable.close()` may declare `throws Exception`; `java.io.Closeable.close()` declares `throws IOException`. An implementation can narrow or declare no checked exceptions. The compiler analyzes declared types and the `try` body to determine which checked exceptions must be caught or declared.

Example:

```java
static String readHeader(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

This method is valid because `throws IOException` covers errors from reading and closing the reader. **No `catch` is needed** if the caller takes responsibility for handling it.

Conversely, the following illustrative code is intentionally wrong regarding the checked-exception contract:

```java
static String unsafeHeader(java.nio.file.Path path) {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

It fails to compile because it neither catches nor declares `IOException` that could arise from opening/reading/closing. Having a `return` does not remove this obligation.

A practical note: with a resource whose `close()` is declared to throw the very broad `Exception`, the method may have to handle that type even if the `try` body throws nothing; consider implementing `Closeable` or overriding `close()` with an appropriate exception type if the resource's domain permits.

## 11. `catch` Is Still Needed to Translate Errors into Business Meaning

TWR only manages lifecycles; it does not decide which errors to surface in an API/UI. For instance, a content-reading method might choose to keep `IOException` for the caller to handle, or wrap it into a business error with a cause:

```java
static String loadRequiredConfig(java.nio.file.Path path) {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    } catch (java.io.IOException ex) {
        throw new IllegalStateException(
                "Unable to load required configuration", ex);
    }
}
```

This is a method suitable for placing in a Java class. It intentionally converts `IOException` into an unchecked exception at a required-configuration boundary while **preserving the original error via the `cause` parameter**. In real implementations, use unchecked exceptions only if they fit the API contract and the system's startup policy.

Key points about the relationship with TWR:

- If an error occurs inside the `try` body, TWR still closes the reader before `catch` receives `IOException`.
- If an error originates from `close`, `catch` can also catch and wrap that error.
- If multiple errors occurred, the primary and suppressed exceptions are preserved on `ex`; the new wrapper holds `ex` as its cause so diagnostics are not lost.

**Do not wrap using only `ex.getMessage()`**: doing so breaks the cause chain and can hide suppressed exceptions. If you only want to log, pass the `Throwable` itself to the appropriate logging API.

## 12. Comparison with Traditional try-catch-finally

Manual closing in `finally` as below easily suffers from exception-priority bugs:

```java
java.io.InputStream in = java.nio.file.Files.newInputStream(path);
try {
    process(in);
} finally {
    in.close();
}
```

This is illustrative code inside a method with `path`, `process`, and an appropriate `throws IOException` signature. If `process(in)` throws error E and `in.close()` throws error F, a manual `finally` close can cause F to **overwrite E** in the propagated exception flow. Do not manually recreate complex suppression logic for resources that can use TWR.

Using TWR:

```java
try (java.io.InputStream in =
         java.nio.file.Files.newInputStream(path)) {
    process(in);
}
```

If the body throws E and `close()` throws F, TWR preserves E as primary and attaches F as suppressed. And if the body succeeds yet close fails, F becomes the propagated exception—which is appropriate because closing a resource can be a critical failure step.

**Do not use both TWR and `finally { resource.close(); }` for the same resource.** Repeated closing can raise errors, obscure ownership, and defeat the purpose of TWR. Clarify who owns the resource lifecycle.

## 13. Common Mistakes When Combining catch, finally, and return

**Mistake 1 — “If there is a `return` in `try`, `close()` does not run.”** False. Auto-close runs before `return` completes.

**Mistake 2 — “`catch` runs before the resource is closed.”** False for `catch` blocks on the same TWR: resources have already been closed or attempted to be closed before `catch` executes.

**Mistake 3 — “If the `try` body throws nothing, `catch` will never run.”** False. Errors from initialization or `close` can also trigger `catch`.

**Mistake 4 — “`finally` is where you must call `close()` for resources placed in `try(...)`.”** False. TWR already manages closing; `finally` can be used for other responsibilities if needed.

**Mistake 5 — “`return` in `finally` just makes code cleaner.”** False. It can mask original exceptions or overwrite return values from `try`/`catch`.

**Mistake 6 — “If both body and close throw exceptions, close becomes the primary error.”** Incorrect for normal TWR: the body error is kept as primary; close errors go into suppressed.

**Mistake 7 — “Checking `getCause()` alone reveals all errors during closing.”** No. Resource-closing errors normally appear in `getSuppressed()` on the primary error, not automatically in `cause`.

**Mistake 8 — “`catch (IOException)` definitely catches only errors in the `try` body.”** False: it can also receive errors from a resource initializer or `close`.

**Mistake 9 — “After catching `IOException`, all resources can still be used.”** False. Auto-close was already attempted before `catch` ran; resources declared in the `try` parentheses are not even in scope inside `catch`.

**Mistake 10 — “TWR guarantees the program has no resource errors.”** No. TWR helps manage closing resources, yet a resource can still fail to open, operations can fail, close can fail, or the process can be terminated by infrastructure failures outside the JVM.

## 14. Checklist for Project Code

1. **Does the resource implement `AutoCloseable`?** Use TWR when you own its lifecycle and need it closed on scope exit.
2. **How many resources?** Write initialization order clearly; remember they close in reverse order.
3. **Is there a `return` inside?** Accept that close and `finally` run before the return completes; code must account for potential close failures.
4. **Is there a `catch`?** Catch appropriate exceptions from initialization, body, and close; avoid catching broadly and silently ignoring errors.
5. **Is there a `finally`?** Use only when there is work beyond closing resources; avoid unintended returns/throws that lose the original error.
6. **Can multiple errors occur?** Log the `Throwable` when needed and inspect suppressed exceptions so close errors are not missed.
7. **Are all checked exceptions declared?** Account for `close()`, not just calls in the `try` body.
8. **Crossing an abstraction boundary?** When wrapping, preserve cause: `new DomainException("context", ex)` instead of keeping only the message.
9. **Are close-failure paths tested?** Test both body failure and close failure, as well as a pending return cancelled by a close exception.
10. **Does it match the target JDK?** TWR is from Java 7, existing-variable syntax `try(existingVariable)` starts in Java 9, and `var` in resource declarations starts in Java 10. In modern applications, use a supported JDK and choose syntax matching your `--release` level.

## 15. Self-Check Questions

**1.** In `try (R r = ...) { return "ok"; }`, is `close()` called? — **Yes.** Close runs before the return completes. If close throws an error, the return can be replaced.

**2.** When the `try` body throws `IllegalStateException` and close throws `IOException`, which `catch` receives the primary exception? — A `catch` matching **`IllegalStateException`**; `IOException` normally resides in `getSuppressed()` on the primary error.

**3.** Does a TWR's `finally` run before or after auto-close? — **After** resources are closed / attempted to be closed, and after `catch` if a matching `catch` executed.

**4.** If resource B opens after A, in what order do they close? — **B then A**. If opening B fails, already-initialized A is still closed.

**5.** `return 1;` in `try`, `return 2;` in `finally`. Which value is returned? — **2**, if `finally` reaches that return; this is a design bug to avoid because it overrides the prior flow.

**6.** Reading a file succeeds, then `close()` throws `IOException`. Can the TWR's `catch` catch the error? — **Yes.** An error from close can cancel a pending return or cause the statement to fail.

**7.** Is TWR required to have a `catch`? — **No.** You only need to handle or declare checked exceptions per contract; TWR auto-closes even without `catch`/`finally`.

**8.** Is logging `ex.getMessage()` enough to preserve suppressed exceptions? — **No**. Keep/log the `Throwable` itself or pass it as `cause` when wrapping.

**9.** Should you close the same resource once in the `try` body and again in `finally`? — **No.** Manage the lifecycle consistently through TWR to avoid double-close.

**10.** TWR helps manage closing, yet does it guarantee file writes succeeded and transactions committed? — **No**. Operation outcomes, commit/rollback, and error handling still require dedicated design.

## Official Documentation

- [Java Language Specification 17, §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): resource initialization/close order, suppressed exception mechanism, relationship with `catch`/`finally`.
- [Java Language Specification 17, §14.20.2 — Execution of try-finally](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.2): control-flow rules and how `finally` can replace the initial exit behavior.
- [Java SE 17 API — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): resource-closing contract and notes when `close()` throws exceptions.
- [Java SE 17 API — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getCause()` and `getSuppressed()`.
- [dev.java — Catching and Handling Exceptions](https://dev.java/learn/catching-and-handling-exceptions/): modern approach to `try`/`catch`/`finally`/`try-with-resources`.

**Remember:** In TWR, **resources are closed before `catch`/`finally`**. A `return` in `try` is a **pending** result that can be replaced by a close failure. If both the `try` body and close fail, **the primary error is kept and close errors are suppressed**. Let TWR manage closing, use `catch` to handle exceptions properly, and use `finally` only when additional non-close work is truly required.