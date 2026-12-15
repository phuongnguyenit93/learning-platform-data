# Java 7 — Exception Rethrowing: Tracing Exception Paths and Method Contracts

## Lesson Objectives

In Java, a `throw e;` statement inside `catch` can **rethrow the exact exception object just caught** (rethrow). Since Java 7, the compiler also supports **precise rethrow**: in certain situations where an exception is caught using a broad type like `Exception` without reassigning the catch variable, the compiler can still infer more accurately which checked exceptions can escape.

What needs to be learned is not merely syntax. When inspecting code that rethrows exceptions, you must verify **the control-flow path** and **the method contract**: where an exception is created, caught, logged, rethrown, where resources are closed, whether the caller handles or translates it, and which methods must declare `throws`.

After this lesson, you will be able to:

1. Trace the path from `throw` in a lower layer to `catch` in the caller, including `finally`.
2. Distinguish `throw e` (rethrowing the original object) from `throw new ...(..., e)` (wrapping/translating while preserving the cause).
3. Write proper `throws` signatures for checked exceptions, distinguishing them from unchecked exceptions.
4. Explain Java 7's **precise rethrow** and the condition under which a catch variable is considered effectively final.
5. Verify **the success path, error paths, cleanup flow, exception type, cause, suppressed exceptions**, and cases the compiler must reject.
6. Evaluate when rethrowing is genuinely useful and when to let an exception propagate naturally, translate it into an application-layer error, or handle it at the boundary.

All complete examples compile with **`javac --release 17`** and run on JDK 17+; these rules remain current. There is no need to use an old Java environment or legacy APIs.

## 1. Foundation: "Rethrowing" Differs from "Catching" and "Fully Handled"

Consider a simple call flow:

```text
main() / API boundary
    |
    v
service.load()
    |
    v
repository.read()
    |
    +-- success ---------------> return value
    |
    +-- throw IOException ----> service catch
                                  |
                                  +-- throw e ---> caller catch
```

On the success path, each method can return normally. On the error path:

1. At the `throw` point, the running expression and statement **complete abruptly**; normal statements below along the same path do not automatically continue.
2. Java searches for a matching `catch` handler in enclosing `try` blocks. If none exists yet, the exception propagates up to the calling method.
3. When a handler catches the exception, the catch variable, e.g., `e`, references the thrown error object.
4. If the handler executes `throw e;`, execution inside the handler **completes abruptly once more**, and Java searches for a handler in an outer scope.
5. Applicable `finally` blocks along the control-transfer path execute according to Java rules. If a `finally` block itself completes abruptly (e.g., throws a new exception), the previous reason for abrupt completion can be replaced.
6. The caller catches, handles, or lets the exception continue propagating to the next layer.

The term "rethrow" only describes **throwing again**; it does not guarantee the caller has recovered from the error. If an exception is caught and a fake value is returned or the error is ignored, that behavior is **swallowing**, not rethrowing.

### Distinguishing Four Actions Inside a Catch

| Code Inside `catch` | Primary Meaning | What the Caller Sees |
| --- | --- | --- |
| `throw e;` | Rethrows **the exact caught object** | Original type and cause travel upward, per the checked exception contract |
| `throw new DomainException("...", e);` | Translates to a new exception object/type and preserves cause | Caller receives `DomainException`; can trace the original via `getCause()` |
| `return FALLBACK;` | Completes with a normal value | Caller sees the fallback, receives no exception on this path |
| `handle(e);` then exits catch | Treated as fully handled if not thrown onward | Caller continues normally after `try/catch` |

There is no single answer for all codebases. Which approach to choose depends on **the API contract**: what the caller can recover from, whether the error is an expected state, and where the boundary is responsible for reporting.

## 2. Experiment A — Tracing and Verifying the Exact Path with `throw e`

The goal is to observe the exact sequence: caller calls service → service enters `try` → `IOException` occurs or does not occur → service `catch` → service `finally` → caller receives value or catches error.

Save **all** of the following code to `RethrowTraceDemo.java`:

```java
import java.io.IOException;

public final class RethrowTraceDemo {
    private static String load(boolean fail) throws IOException {
        System.out.println("service:begin");
        try {
            if (fail) {
                throw new IOException("disk unavailable");
            }
            System.out.println("service:success");
            return "DATA";
        } catch (IOException e) {
            System.out.println("service:rethrow " + e.getClass().getSimpleName());
            throw e;
        } finally {
            System.out.println("service:finally");
        }
    }

    public static void main(String[] args) {
        for (boolean fail : new boolean[]{false, true}) {
            System.out.println("caller:case=" + (fail ? "fail" : "ok"));
            try {
                String result = load(fail);
                System.out.println("caller:value=" + result);
            } catch (IOException e) {
                System.out.println("caller:catch=" + e.getMessage());
            }
        }
    }
}
```

Run from the directory containing the file:

```bash
javac --release 17 -encoding UTF-8 RethrowTraceDemo.java
java RethrowTraceDemo
```

**Exact output:**

```text
caller:case=ok
service:begin
service:success
service:finally
caller:value=DATA
caller:case=fail
service:begin
service:rethrow IOException
service:finally
caller:catch=disk unavailable
```

### 2.1. Success Path

With `fail=false`:

```text
caller -> load -> service:begin -> service:success
       -> return DATA (pending) -> finally -> caller:value=DATA
```

- `catch (IOException e)` does **not** run because no `IOException` was thrown from `try`.
- Method `load`'s `finally` still runs as `try` prepares to complete via `return`.
- The caller only receives the result and prints `caller:value=DATA` **after** `finally` completes.

### 2.2. Exception Path

With `fail=true`:

```text
caller -> load -> service:begin -> throw IOException
       -> service:catch -> throw e -> service:finally
       -> caller:catch=...
```

- The `service:success` line does not run because the exception occurred before it.
- `catch` in `load` sees the `IOException` object, records an observation, and executes `throw e`.
- `finally` runs while the exception continues propagating outward.
- The caller catches the exception only after `load` completes abruptly; the `caller:value=...` line does not run in the failure case.
- `load` declares `throws IOException`: the checked exception can exit the method, and the caller must catch or further declare it.

**Important:** Along the normal execution paths in this example, `finally` runs whether `return` or `throw` occurs. Do not state unconditionally that "finally always runs"; forcibly killing the JVM, severe environment errors, or certain ways of terminating the program can prevent it. Likewise, do not `return`/`throw` from `finally` as it can lose the original result or error.

### 2.3. Why Doesn't `throw e` "Catch Itself Again"?

`throw e` is inside the `catch` body, so it does not loop back to the same `catch` in an infinite cycle. The exception exits the current handling scope and continues searching for a handler in enclosing/caller scopes. If additional handling is needed at the same layer, design it explicitly; never assume a catch will re-handle an error it threw itself.

## 3. Method Contract: Checked, Unchecked, `throws`, and Caller

**The method signature** is what the compiler and caller rely on to know which constraints must be handled. Consider:

```java
private static String load(boolean fail) throws IOException
```

That is an **illustrative signature used in `RethrowTraceDemo`**. `IOException` is a checked exception; if an execution path can let it escape, the compiler requires the method to declare `throws IOException` (or an appropriate supertype) or catch and handle it before exiting.

| Aspect | Checked Exception | Unchecked Exception |
| --- | --- | --- |
| Classification | Typically a subclass of `Exception` outside `RuntimeException` | `RuntimeException` and its subtypes, plus `Error` types |
| Handling at caller | Must catch or re-declare if the compiler sees it can be thrown | No compiler requirement for `catch`/`throws` |
| Is `throws` valid? | Yes; expresses a compile-time constraint | May be written for documentation, but not required under checked rules |
| On `throw e` | May need to declare the checked type again | No checked declaration requirement solely for rethrowing |
| When wrapper is `RuntimeException` | Does not demand `throws` at that boundary | Caller must still know the contract via docs/tests/design |

`throws` does not mean the method **always** throws an exception; it describes the checked exceptions that **can escape** under type-checking rules. Conversely, a method declaring no checked exceptions can still throw unchecked exceptions.

### 3.1. Compiler Error: Rethrowing Without Declaring

This is an **intentionally invalid file**, created separately as `UnreportedRethrow.java` to test the error:

```java
import java.io.IOException;

public final class UnreportedRethrow {
    static void run() {
        try {
            throw new IOException("offline");
        } catch (IOException e) {
            throw e; // INTENTIONALLY INVALID: run() does not declare throws IOException
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 UnreportedRethrow.java
```

**Expected:** compilation fails because `IOException` can escape `run()`, yet the method neither catches/handles it nor declares `throws IOException`. Adding `throws IOException` to `run()` only satisfies `run`'s signature; callers of `run` must also catch or declare accordingly. Specific `javac` message wording may vary by version.

### 3.2. Contract Passing Through a Method Chain

```java
static void repository() throws IOException {
    throw new IOException("source error");
}

static void service() throws IOException {
    repository();
}

static void controller() {
    try {
        service();
    } catch (IOException e) {
        // Decision at boundary, e.g., return an appropriate error code.
    }
}
```

These are **illustrative methods**, meant to be placed in the same class importing `IOException`, without a standalone `main`. `repository` and `service` both let the checked exception propagate upward. `controller` takes responsibility for catching it, so it does not need `throws IOException` on this execution path.

Adding a `catch (IOException e) { throw e; }` inside `service` without logging anything, adding context, or managing cleanup generally **adds no value**. Letting the exception propagate naturally is simpler and less prone to duplicate logging.

### 3.3. Checking Public API and Override Contracts

A public method using checked exceptions should describe meaningful errors for callers rather than declaring `throws Exception` "for convenience." When overriding a method, Java's checked exception rules further restrict which checked exceptions an override may declare: you cannot arbitrarily broaden the contract to a checked exception type incompatible with the parent method.

Refactoring exceptions in a method already used by clients requires checking **whether caller code compiles**, API documentation, and actual boundary handling. Changing checked to unchecked may not cause compile errors in callers, yet still alters an important behavior/contract.

## 4. Java 7 Precise Rethrow: Broad Catch, Exact Path Inference

An interesting scenario: a `try` block can throw `IOException` or `ParseException`. You catch with `catch (Exception e)`, inspect generally, and then **rethrow variable `e` itself**. Since Java 7, when the catch exception variable is considered **effectively final** (not reassigned), the compiler can determine **the checked exceptions that can actually be thrown and caught by that catch**, instead of forcing the method to declare `throws Exception` just because the declared type of `e` is `Exception`.

### Complete Program: `PreciseRethrowDemo.java`

```java
import java.io.IOException;
import java.text.ParseException;

public final class PreciseRethrowDemo {
    private static void process(String mode)
            throws IOException, ParseException {
        try {
            if ("io".equals(mode)) {
                throw new IOException("io");
            }
            if ("parse".equals(mode)) {
                throw new ParseException("parse", 0);
            }
            System.out.println("worker:ok");
        } catch (Exception e) {
            System.out.println("worker:observed=" + e.getClass().getSimpleName());
            throw e;
        }
    }

    public static void main(String[] args) {
        for (String mode : new String[]{"ok", "io", "parse"}) {
            System.out.println("caller:case=" + mode);
            try {
                process(mode);
                System.out.println("caller:success");
            } catch (IOException e) {
                System.out.println("caller:IOException");
            } catch (ParseException e) {
                System.out.println("caller:ParseException");
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PreciseRethrowDemo.java
java PreciseRethrowDemo
```

Output:

```text
caller:case=ok
worker:ok
caller:success
caller:case=io
worker:observed=IOException
caller:IOException
caller:case=parse
worker:observed=ParseException
caller:ParseException
```

### 4.1. Reading the Contract Along the Path

- `try` in `process` can throw two checked exceptions: `IOException` and `ParseException`.
- `catch (Exception e)` catches matching exceptions, logs the actual type of the thrown object, and executes `throw e`.
- `e` is not reassigned, so under the precise rethrow rule, the signature `throws IOException, ParseException` is sufficient for **the checked exceptions thrown along this path**. There is no need to change it to `throws Exception`.
- The caller uses two separate catches and sees the original error type; no new exception is created on `throw e`.
- The `ok` case throws no error, simply prints `worker:ok`, and then the caller prints `caller:success`.

This illustrates a language mechanism, **not a recommendation to catch broad `Exception` everywhere**. In new code, if you genuinely want to catch only these two types for shared handling, `catch (IOException | ParseException e)` expresses a narrower, clearer scope.

### 4.2. The Effectively Final Condition

`Exception e` in a single catch is not declared `final`, yet can be **effectively final** if there is no reassignment after initialization when the error is caught.

**Intentionally invalid example when expecting precise rethrow:**

```java
import java.io.IOException;
import java.text.ParseException;

public final class ReassignedCatch {
    static void work() throws IOException, ParseException {
        try {
            if (System.nanoTime() > 0) {
                throw new IOException("offline");
            }
            throw new ParseException("bad", 0);
        } catch (Exception e) {
            e = new Exception("replacement");
            throw e; // INTENTIONALLY INVALID: e is no longer effectively final
        }
    }
}
```

Compiling this file with `javac --release 17 -encoding UTF-8 ReassignedCatch.java` will **FAIL**: `e` was reassigned, so the compiler no longer applies precise rethrow to limit checked types to `IOException` and `ParseException`; the new value has type `Exception`, which is broader than the current `throws` contract.

Do not "fix" this by catching `Throwable` or immediately widening to `throws Exception` if the goal is keeping the exact contract. Keep the original exception object and rethrow it, or define an appropriate wrapper/domain exception when you **truly want** translation.

### 4.3. Multi-Catch and Precise Rethrow Are Not Identical

```java
catch (IOException | ParseException e) {
    throw e;
}
```

In a multi-catch, parameter `e` is **implicitly `final`** and cannot be reassigned. The two types are declared explicitly, have no direct parent–child relationship, and `throw e` can keep the checked exception contract at these two types.

```java
catch (Exception e) {
    throw e;
}
```

In a broad single catch, precise rethrow requires the compiler to analyze **what types `try` can actually throw** and the effectively final condition; you cannot assume `throws Exception` is always needed or always unnecessary in every context. If `try` gains another path throwing a different checked exception, the contract may also need to change.

The multi-catch variable reassignment example below is **invalid even if the signature declares a broad type**, because the variable is implicitly final:

```java
catch (IOException | ParseException e) {
    e = new IOException("replacement"); // INTENTIONALLY INVALID
    throw e;
}
```

The snippets in the two `catch` blocks above are merely **illustrative syntax fragments**, not standalone classes.

## 5. Rethrow the Original Object or Translate the Exception?

Before writing `throw e;`, answer: **should the caller handle the original exception type?**

- **Yes:** keep the original checked exception if the caller can handle it, the method signature already promised that type, or extra logging/metrics in the current layer are useful.
- **No:** when the service layer wants to provide a business-level abstraction, translate into an exception fitting the API and **preserve `cause`**.
- **Nothing to do yet:** if the current layer has no useful logic, do not add a catch; let the exception propagate on its own.
- **Fully recoverable:** if policy genuinely allows a fallback and preserves correctness, complete with a normal result instead of throwing onward.

| Style | Object Thrown to Caller | Checked/Unchecked Type Caller Faces | Preserving Error Evidence |
| --- | --- | --- | --- |
| `throw e;` | Original `e` object itself | Per `e`'s type and checked exception analysis | Same exception and existing stack trace |
| `throw new QueryException("failed", e);` | New `QueryException` object | Per `QueryException` (unchecked in the example) | Cause keeps `e`; new stack trace at wrapping point |
| `throw new QueryException("failed", null);` | New object without cause | Per wrapper | **Loses original causal link** |
| No catch, let propagate | Exception from callee | Same as callee, per contract | Does not alter original object |
| `return FALLBACK;` | No exception escapes on this path | Normal value | Acceptable only when contract permits fallback |

**Do not** extract a vague message from a low-level error and create a new exception dropping the cause. If an exception crosses many layers and each layer wraps it again, stack traces grow long while insight barely increases; wrap at meaningful abstraction boundaries with a clear reason.

### 5.1. Complete Program: `TranslationDemo.java`

```java
import java.io.IOException;
import java.text.ParseException;

public final class TranslationDemo {
    static final class QueryException extends RuntimeException {
        QueryException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private static String fetch(String mode)
            throws IOException, ParseException {
        if ("io".equals(mode)) {
            throw new IOException("offline");
        }
        if ("parse".equals(mode)) {
            throw new ParseException("bad record", 0);
        }
        return "READY";
    }

    private static String query(String mode) {
        try {
            return fetch(mode);
        } catch (IOException | ParseException e) {
            throw new QueryException("query failed", e);
        }
    }

    public static void main(String[] args) {
        for (String mode : new String[]{"ok", "io", "parse"}) {
            try {
                System.out.println(mode + "=" + query(mode));
            } catch (QueryException e) {
                System.out.println(mode + "=" + e.getClass().getSimpleName()
                        + "; cause=" + e.getCause().getClass().getSimpleName());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TranslationDemo.java
java TranslationDemo
```

Output:

```text
ok=READY
io=QueryException; cause=IOException
parse=QueryException; cause=ParseException
```

### 5.2. Reading Which Layer Is Responsible for What

- `fetch` can throw checked `IOException` or `ParseException`; its signature lists both types accurately.
- `query` catches both types and translates to `QueryException`; because this domain class extends `RuntimeException`, `query` **is not required** to declare `throws` under checked exception checks. Still, this remains part of the **behavioral contract** that must be documented and tested.
- The caller does not need to import or catch the two low-level checked exception types; it can catch `QueryException` and query `getCause()` when diagnostics are needed.
- `new QueryException("query failed", e)` **is not rethrowing the same object**. It creates a new exception whose cause is the original exception.
- If a public API requires distinct recovery for the two error types, collapsing them into a single `QueryException` may lose API-level distinction. Translation decisions must match caller needs.

### 5.3. When to Translate to a Checked Domain Exception?

There is no rule forcing all exceptions to be unchecked. You can create `RequestLoadException extends Exception` and declare `throws RequestLoadException` if callers by design **must consider** how to handle it. In Java, choosing checked vs. unchecked is an API design decision; the compiler only enforces the defined contract, without judging business correctness on its own.

## 6. `finally`, Closing Resources, and Suppressed Exceptions on Error Paths

Exception propagation does not only pass through `catch`: cleanup also affects the path. Distinguish three concepts:

1. `finally` runs when leaving a `try` on normal Java execution paths, including `return` or `throw`.
2. If a `finally` block **throws an exception or returns itself**, control can be overridden, losing the original cause.
3. With **try-with-resources** (also introduced in Java 7 and still recommended for `AutoCloseable`), an error from `close()` can be preserved as a **suppressed exception** instead of masking the primary error in the `try` body.

### 6.1. Complete Program: `SuppressedFlowDemo.java`

```java
import java.io.IOException;

public final class SuppressedFlowDemo {
    private static final class SampleResource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            System.out.println("resource:close");
            throw new IOException("close failed");
        }
    }

    private static void run() throws IOException {
        try (SampleResource resource = new SampleResource()) {
            System.out.println("work:start");
            throw new IllegalStateException("work failed");
        }
    }

    public static void main(String[] args) {
        try {
            run();
        } catch (Exception e) {
            System.out.println("caught=" + e.getClass().getSimpleName()
                    + ":" + e.getMessage());
            System.out.println("suppressed=" + e.getSuppressed().length);
            for (Throwable t : e.getSuppressed()) {
                System.out.println("suppressedCause="
                        + t.getClass().getSimpleName() + ":" + t.getMessage());
            }
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SuppressedFlowDemo.java
java SuppressedFlowDemo
```

Output:

```text
work:start
resource:close
caught=IllegalStateException:work failed
suppressed=1
suppressedCause=IOException:close failed
```

### 6.2. Explaining the Exception Flow

- In `run`, the `try` body throws `IllegalStateException("work failed")`.
- On exiting `try`, try-with-resources invokes `close()`; closing throws an additional `IOException("close failed")`.
- Java preserves the error **occurring inside the try body** as the primary exception in this situation; the resource-closing error is attached to `getSuppressed()` on the primary exception.
- The caller catches `IllegalStateException` and sees one suppressed exception of type `IOException`.
- `run` declares `throws IOException` because `close()` can throw checked `IOException`, even if in this experiment the concrete execution path threw unchecked `IllegalStateException` from the `try` body.
- **Suppressed exceptions differ from cause:** `getCause()` describes a causal relationship (usually when wrapping), whereas `getSuppressed()` holds secondary errors occurring during resource processing/closing. Do not treat them as the same.

For `AutoCloseable` file/stream/database resources, use try-with-resources rather than writing manual cleanup in `finally` where appropriate. When debugging error paths, check the primary exception, cause chain, and suppressed exceptions.

### 6.3. Anti-pattern: Throwing/Returning from `finally`

```java
try {
    throw new IllegalStateException("primary");
} finally {
    throw new IllegalArgumentException("cleanup");
}
```

The snippet above is a **dangerous illustration**, not meant to be run in applications. Because `finally` throws a new exception itself, the `primary` exception can be replaced by `cleanup`. Returning from `finally` can likewise drop a propagating exception or alter the return value. Avoid letting `finally` complete abruptly; use try-with-resources where possible.

## 7. Verifying Paths with a Matrix, Not Just Looking at Catch

When writing tests for rethrowing, verify **success values**, **exception types**, **side-effect order**, **object/cause/suppressed**, and **caller compilability**.

| Path | Error Creation / Throw Site | Catch in Callee | Cleanup | What Caller Observes |
| --- | --- | --- | --- | --- |
| `RethrowTraceDemo` success | No error | Does not run | `service:finally` | `DATA` |
| `RethrowTraceDemo` failure | `new IOException("disk unavailable")` | `throw e` | `service:finally` | Catches `IOException` with same message |
| `PreciseRethrowDemo` / `io` | `IOException` | Broad catch, rethrow | No custom cleanup | Caller catches `IOException` |
| `PreciseRethrowDemo` / `parse` | `ParseException` | Broad catch, rethrow | No custom cleanup | Caller catches `ParseException` |
| `PreciseRethrowDemo` / `ok` | No error | Does not run | No custom cleanup | `caller:success` |
| `TranslationDemo` / `io` | `IOException` | Wrapped into `QueryException` | No custom cleanup | `QueryException` with cause `IOException` |
| `TranslationDemo` / `parse` | `ParseException` | Wrapped into `QueryException` | No custom cleanup | `QueryException` with cause `ParseException` |
| `SuppressedFlowDemo` | `IllegalStateException` in try body | No catch in `run` | `close()` throws `IOException` | Primary is `IllegalStateException`, suppressed is `IOException` |

In real services, add tests for which callers must retry or reject, which callers may ignore, and confirm logs/metrics are recorded **once at the appropriate boundary**. If code has side effects (writing to database, sending emails, updating state), test that side effects after `throw` do not accidentally run and retries do not execute a non-idempotent operation multiple times.

### 7.1. Handler Lookup Diagram

```text
Encounter throw X at an execution point?
  |
  +-- No --> continue or return (finally applies when exiting try)
  |
  +-- Yes --> search for matching catch in try enclosing the throw site
                |
                +-- Matching catch found
                |      |
                |      +-- Handled completely --> continue after try/catch/finally
                |      |
                |      +-- throw e --> continue searching for handler in outer scope
                |      |
                |      +-- throw wrapper(e) --> new type travels up; X is in cause
                |
                +-- No matching catch --> unwind to outer scope/caller
                            |
                            +-- execute applicable cleanup/finally
                            +-- caller catches or continues propagating
```

This is a guiding diagram. Actual rules also encompass the ordering of `try`/`catch`/`finally`/resource closing and cases where cleanup fails. Therefore combine the diagram with **traced output** and `javac` verification.

### 7.2. Verifying "Same Object" on Rethrow

If you genuinely need to test that an outer handler receives the original exception itself, keep a reference to the exception in the test and compare with `==`. `throw e` creates no new object. Conversely, when wrapping, the exception reaching the caller is a new object; `e.getCause()` must point to the original exception if the constructor passed `cause`.

Do not use `getClass().getSimpleName()` to prove **object identity**, because two distinct exception objects can still share the same class. Each check answers a different question:

- `getClass()`: what is the exception's runtime type?
- `getMessage()`: what is the error's contextual message?
- `getCause()`: where did the wrapped error originate?
- `getSuppressed()`: were any secondary errors retained?
- `==`: is it the exact same object originally thrown?

## 8. Compiler Verification: Cases That Must FAIL

A lesson on method contracts must include **negative compile tests**, because runtime tests cannot prove the compiler is properly guarding checked exceptions.

### Case A — `throw e` Escapes Method Without `throws`

In `UnreportedRethrow.java` from Section 3, `run()` does not declare `throws IOException` while the catch rethrows `e`. `javac` must reject it. This is a **compile-time** error, not an error appearing after running the application.

### Case B — Broad Catch Reassigned, Losing Precise Rethrow

In `ReassignedCatch.java` from Section 4, `e = new Exception("replacement")` makes the catch variable no longer effectively final. With a signature declaring only `IOException, ParseException`, the compiler must reject `throw e` because the checked exception type that can escape is broader.

### Case C — Multi-Catch Variable Is Implicitly Final

Try the file `MultiCatchReassign.java`:

```java
import java.io.IOException;
import java.text.ParseException;

public final class MultiCatchReassign {
    static void work() throws IOException, ParseException {
        try {
            if (System.nanoTime() > 0) {
                throw new IOException("offline");
            }
            throw new ParseException("bad", 0);
        } catch (IOException | ParseException e) {
            e = new IOException("new"); // INTENTIONALLY INVALID
            throw e;
        }
    }
}
```

The result of `javac --release 17 -encoding UTF-8 MultiCatchReassign.java` is **FAIL** because reassigning `e` is disallowed in multi-catch. Unlike a single catch of type `Exception`, a multi-catch parameter is **implicitly final by the language**; it cannot be "fixed" by broadening `throws`.

### Proper Practice

- Save **each intentionally invalid example in a separate file**.
- Run `javac --release 17 -encoding UTF-8 <FileName>.java`.
- Observe a **non-zero exit code** and matching diagnostic content. Message wording may differ across JDKs.
- Do not mix intentionally invalid files with the four valid programs and then assume the valid programs cannot run.
- After each case, fix the error according to the contract: declare the right checked type, do not reassign the catch parameter, or translate with cause when needed.

## 9. Common Mistakes When Tracing Exceptions

### 9.1. `catch` Followed Only by `throw e` at Every Layer

```java
try {
    service();
} catch (IOException e) {
    throw e;
}
```

This is an **illustrative fragment**, assuming `service()` can throw `IOException`. If the handler performs no observation, cleanup, translation, or new policy, catching and immediately rethrowing is usually **redundant**. Letting the exception propagate naturally makes the path clearer.

### 9.2. "Once Caught, the Caller Is Safe"

Incorrect. `throw e` causes the method to complete abruptly; the caller must still handle or continue propagating it. If the final caller does not catch it, the exception can reach the uncaught exception handler and the thread terminates per runtime rules. Tests must cover the final boundary, not just the first `catch` block.

### 9.3. Broadening `throws Exception` to Silence Compile Errors

An overly broad signature can force callers to handle unnecessary error types and obscure the specific contract. If `try` only throws `IOException` and `ParseException` and `throw e` satisfies precise rethrow, keep the signature **narrow and meaningful**. Declare other types only if the design and compiler analysis truly require them.

### 9.4. Catching `Exception` and Swallowing the Error

```java
catch (Exception e) {
    return "OK";
}
```

If work truly failed, returning `"OK"` corrupts system state. Even with precise rethrow, `catch (Exception e)` is a broad catch area; use it intentionally with clear knowledge of `try`'s exceptions. Do not use it to replace an error policy or hide bugs.

### 9.5. Forgetting That `finally` Can Replace an Exception

A `throw`/`return` from `finally` can prevent the caller from ever seeing the original error. When closing resources can throw exceptions, try-with-resources usually preserves **the primary exception** and places close errors into `suppressed`. Inspect both `getCause()` and `getSuppressed()` when diagnosing.

### 9.6. Confusing Rethrow with Wrap

`throw e` keeps the caught object and type; `throw new IllegalStateException("...", e)` creates a new type with the original cause. Callers catch by **the wrapper type** if translated; catching `IOException` will not automatically catch a new `QueryException` merely because its `getCause()` is `IOException`.

### 9.7. Duplicate Logging in Service, Controller, and Job Runner

An exception can traverse many layers. If every layer logs the full stack trace and rethrows, logs generate multiple records for the same error. Establish a convention: where context is added, where metrics are recorded, where final logging occurs, and where responses are returned. Avoid logging sensitive details in messages.

### 9.8. Assuming Every `IOException` Is Retriable

Whether an exception is checked or unchecked does not suffice to determine retriability. Check whether the operation has side effects, is idempotent, has deadlines/backoff/max-attempts, and whether the failure is transient or permanent. Rethrowing preserves information, yet does not automatically make a retry safe.

### 9.9. Testing Only One Error Input

A code path can have branches for: no error, body error, cleanup error, translated error, and unexpected runtime exception. Test different paths and different output/cause shapes rather than checking just one log line.

## 10. Project Workflow for Reviewing Method Contracts

To review a method that rethrows without unintended scope changes:

1. **Write down the initial signature:** name, return type, `throws`, public API, override/interface contract; note key callers.
2. **Map a small call-chain graph:** where exceptions arise, where `try`/`catch` sits, where `finally`/resources exist, and where callbacks/callers receive errors.
3. **Classify paths:** success, each checked failure type, unchecked failures, cleanup failures, translation, recovery.
4. **Determine per-layer policy:** can it handle? Observe and rethrow? Wrap into a domain exception? Or not catch?
5. **Cross-check the `throws` signature:** the compiler must see all escaping checked exceptions; overriding methods must not arbitrarily add checked exceptions.
6. **If using precise rethrow:** verify the catch parameter is not reassigned; checked exceptions from `try` that can escape match the declared set.
7. **Check resource cleanup:** appropriate try-with-resources, no accidental `return`/`throw` from `finally`; suppressed exceptions are not ignored during debugging.
8. **Write traced tests:** verify sequence before catch, inside catch, finally, caller; exception type, message, cause, suppressed, and side effects.
9. **Run negative compile tests:** ensure the compiler actually blocks missing `throws` / catch reassignment cases.
10. **Review final behavior:** if a refactor only aims to shorten code, it must not accidentally change the error type callers need to catch, response types, or retry decisions.

### Contract Decision Table

| Condition | Action to Consider | Required Evidence |
| --- | --- | --- |
| Callee throws checked exception, caller understands and can handle it | Propagate or `throw e` when adding value | `throws`, caller catch, error tests |
| Callee throws checked exception, current layer can handle it completely | Catch and return contract-compliant result | Success and fallback tests, valid data |
| Caller should only know domain errors | Wrap/translate with cause | Wrapper type, `getCause()`, API docs |
| Broad catch only logs then rethrows | Use precise rethrow if compliant, or narrow catch | Narrow checked signature, compiler PASS |
| Cleanup can also fail | Try-with-resources, check suppressed | Tests for try-body error and close error |
| Nothing needed at intermediate layer | Remove redundant catch, let propagate | Build/tests and contract unchanged |

### Practice Exercises

**Exercise 1 — Trace:** Draw the two paths of `RethrowTraceDemo` before running. Why does `service:finally` appear before `caller:value=DATA` on the success path and before `caller:catch=...` on the failure path?

**Exercise 2 — Contract:** Remove `throws IOException` from `load`. Predict where the compiler reports an error; put it back, then try replacing `IOException` with `RuntimeException` in a separate example to observe the checked/unchecked difference.

**Exercise 3 — Precise rethrow:** Change `PreciseRethrowDemo` from `catch (Exception e)` to `catch (IOException | ParseException e)`. Do the `throws` signature and stdout change? Why does multi-catch express the catch scope more clearly?

**Exercise 4 — Catch reassignment:** Try `ReassignedCatch.java`. Explain why `e = new Exception(...)` stops the compiler from inferring precise rethrow as before.

**Exercise 5 — Identity and cause:** In `TranslationDemo`, check that `getCause()` has the original class. Create a separate experiment for `throw e` and compare identity using `==`. Why is comparing classes insufficient to conclude it is the same object?

**Exercise 6 — Suppressed:** Keep `SuppressedFlowDemo` as-is, except let the body complete normally while `close()` still fails. Predict the primary exception type now and compare with the earlier case where the body threw an error.

**Exercise 7 — Boundary:** A public API does not want to expose storage details, yet callers can distinguish "bad input" from "connection error." Design at least two domain exception types or error codes that preserve cause. Why is merging all errors into one vague message a weak contract?

### Final Checklist

- [ ] Clearly distinguished success, checked exceptions, unchecked exceptions, and cleanup failures.
- [ ] Know exactly where exceptions are thrown, which catch catches them, where `throw e` happens, and who the final caller is.
- [ ] Every method allowing checked exceptions to escape declares appropriate `throws` or handles them per Java rules.
- [ ] When using precise rethrow, the catch variable is not reassigned; do not infer overly broad `throws Exception`.
- [ ] When translating exceptions, the wrapper carries domain semantics and preserves `cause`.
- [ ] No `throw`/`return` in `finally` that masks the original error.
- [ ] Checked `getSuppressed()` when resource closing can also fail.
- [ ] No redundant catches, empty catches, duplicate logs, or blind retries.
- [ ] Four sample programs compile and produce expected output; intentionally invalid cases are rejected by `javac`.
- [ ] Public APIs and callers preserve expected contracts after changes.

## Official Documentation Still Applicable to Modern Java

- [Java Language Specification 17 — Chapter 11: Exceptions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-11.html): checked exception analysis, exception propagation, and method requirements.
- [Java Language Specification 17 — §14.20: `try`, `catch`, and `finally`](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20): control-flow behavior and precise rethrow.
- [Java Language Specification 26 — §14.20: Try Statements](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20): cross-checking rules still in force in recent specifications.
- [Oracle Java Tutorial — Catching Multiple Exception Types and Rethrowing Exceptions](https://docs.oracle.com/javase/8/docs/technotes/guides/language/catch-multiple.html): source describing precise rethrow introduced in Java 7; refer to current JLS for verification.
- [Java Platform API — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getCause()`, `getSuppressed()`, and error details.

**Key takeaway:** `throw e` keeps propagating **the exact exception object being caught**. To properly verify a method, trace the entire path `try` → `catch` → `finally`/close → caller, inspect the **`throws` signature**, exception type, `cause`, and `suppressed`. Java 7's precise rethrow helps keep checked exception signatures **sufficiently narrow**, though it does not replace clear contract design and testing every path.