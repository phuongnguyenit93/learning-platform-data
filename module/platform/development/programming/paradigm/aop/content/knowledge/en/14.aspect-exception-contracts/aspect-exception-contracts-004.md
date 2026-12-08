# Risks of Swallowing Errors and Masking Root Causes in AOP

> **Objective:** Understand why Aspect-Oriented Programming (AOP) advice can lose error information from the original business logic; distinguish swallowing exceptions, replacing exceptions, losing causes, distorting stack traces, and masking errors via cleanup; and know how to preserve the return/throw contract when composing multiple aspects. The content applies to general AOP, covering weaving and interception models that support the corresponding interception points, without assuming a specific framework.

## 1. When Business Logic Fails Yet the Caller Thinks It Succeeded

A method can signal failure with an exception:

~~~text
Caller -> Around advice -> Original operation
                              |
                              +-- throws IOException
~~~

If an advice whose only job is logging catches the error and returns a normal value:

~~~text
try:
    return proceed()
catch exception:
    log("failure")
    return "SUCCESS"
~~~

then the caller no longer knows that the operation actually failed. This is **swallowing**: the error is caught, and the failure signal is not propagated to the required boundary per contract.

The risk is especially severe when the caller relies on exceptions to decide on retries, rollbacks, audit logging, or halting a workflow. A normal return does not mean the data or operation succeeded at the business level.

However, there is **valid recovery**: a policy might switch to a fallback data source and return a well-defined result. The difference lies in the **operation's contract** and whether the fallback genuinely satisfies that contract—not merely in the presence of a `catch` block.

## 2. Method Contracts Include the Failure Path

A Java method can complete in two ways:

- **Normal completion:** returning a value or finishing normally for `void`.
- **Abrupt completion:** throwing an exception or `Error`.

Example signature:

~~~java
interface Reader {
    String read() throws java.io.IOException;
}
~~~

This is an illustrative declaration snippet, not a standalone program.

Callers of `Reader.read` can distinguish a valid string from an `IOException` to apply different policies. If an advice turns `IOException` into a type-compatible `String` with misleading meaning, the caller will be unable to execute the necessary error-handling branch.

In AOP, advice is not limited to log observation: some around advices may replace return values, skip `proceed`, or translate exceptions. That power makes the **return/throw path** a vital part of the contract when composing aspects.

## 3. Four Concepts Easily Conflated

| Phenomenon | Description | Risk |
|---|---|---|
| **Swallowing** | Catching an exception and failing to propagate failure to the required boundary | Caller believes normal completion occurred |
| **Masking** | A new exception replaces the initial exception | Caller sees the wrong failure point |
| **Lost cause** | Creating a wrapper while dropping the cause reference | Unable to trace the causal chain |
| **Lost stack context** | Throwing a new error or improperly altering stack context | Stack trace points to advice code instead of the error source |

An advice can exhibit several phenomena at once. For example: `Original` throws `IOException`; the advice writes an audit log via a formatter; the formatter throws `IllegalStateException`, which propagates outward without attaching a cause. `Original`'s error is masked, and upstream logs contain only information about the formatter.

To analyze properly, ask: **What was the first error? Which error did the caller see? Who altered the flow between those two moments?**

## 4. Distinguishing Java Error Categories

Java has three major categories:

1. **Checked exceptions:** `Exception` types subject to compiler checking rules, excluding unchecked branches.
2. **Unchecked exceptions:** `RuntimeException` and its subclasses, not required to be declared with `throws`.
3. **Errors:** cases from `java.lang.Error` and subclasses, usually indicating severe conditions or platform failures.

An advice catching `Exception` does not cover every `Error`. An advice catching `Throwable` covers both `Exception` and `Error`, yet **being able to catch does not mean being able to recover**.

In particular, never catch `Throwable` and arbitrarily return a fallback as success, because that can mask `OutOfMemoryError`, `StackOverflowError`, or other severe failures.

Some infrastructure needs `finally` or `catch(Throwable)` to **clean up state and rethrow the exact same error**; that is a different need from swallowing all exceptions. No catch-all guarantees that a logger will still work safely during every JVM failure.

## 5. Advice Can Alter the Original Control Flow

Diagram:

~~~text
Caller
  |
  Trace around
    |
    Audit around
      |
      Recovery around
        |
        Original
~~~

If `Original` throws `IOException`:

- `Recovery` can rethrow `IOException`.
- `Recovery` can translate it into a higher-level error with a cause.
- `Recovery` can perform real fallback and return normally.
- `Recovery` can also swallow `IOException` and return a wrong value.

`Trace` and `Audit` on the outside **only see the outcome from inner layers** and do not automatically know `Original`'s initial exception.

The same error can be recorded by multiple advices at different moments while the caller sees only one error—or even no error at all.

## 6. Short-Circuiting and Swallowing Are Not the Same

Short-circuiting occurs when an advice **does not invoke the rest of the chain**:

~~~text
Guard rejects input
  |
  returns REJECTED
  |
  Original never runs
~~~

No exception from `Original` was swallowed, because `Original` never ran.

Swallowing can occur when `Original` has run and thrown an error:

~~~text
Original executes
  |
  throws IOException
  |
  Recovery catches and returns REJECTED
~~~

Both paths may return `REJECTED`, yet only the second generated an error from the original logic. Distinguishing them matters for auditing, transactions, and execution counting.

When debugging, have a way to tell **whether `Original` was entered**, rather than inferring it from outer advice log lines.

## 7. Swallowing Exceptions Breaks Retries

A caller may retry upon receiving a transient `IOException`:

~~~text
try call operation
if transient IOException:
    retry within bounded policy
~~~

If an inner advice catches `IOException` and returns normally, the caller **receives no exception** and skips retry logic. A system may silently proceed with incomplete data.

Conversely, an advice retrying on its own can also be wrong if the caller or system already has another retry policy. Side effects can repeat when the first attempt actually modified external state before its response was lost.

Do not use error swallowing or retry as a trick to reduce log volume. Understand the **error type, how many times `Original` runs, and idempotency**.

## 8. Swallowing Errors and Transactions

In many designs, normal or exceptional completion is a key signal for the component managing a unit of work. If an advice turns an error into a return, the outer component may make decisions based on the wrong outcome.

~~~text
Begin unit of work
    Original throws E
    Advice catches E and returns OK
Commit decision observes normal return
~~~

This diagram illustrates the risk in **systems that use return/throw as signals**, not a universal commit/rollback rule for every transaction manager.

Moreover, `Original` may already have produced partial side effects before throwing. Catching and returning `OK` does not restore state, does not automatically roll back, and does not guarantee data consistency.

## 9. Exception Masking in `finally`

In Java, `finally` is commonly used for cleanup. However, if `finally` throws a new error while `try` has already thrown a primary error, the new error can **replace the primary error** propagated to the caller.

~~~text
try:
    throw PrimaryIOException
finally:
    throw CleanupIllegalStateException
~~~

The caller may catch only `CleanupIllegalStateException`. If the original exception is not preserved in `cause` or `suppressed`, the traceability chain can be lost.

This situation is especially common in AOP, because after/finally advice frequently calls loggers, serializers, metric sinks, or closes resources. If the cleanup/observability step itself fails, the secondary error can mask the very error the advice set out to observe.

## 10. `finally` Is Not Immune to Failures

Define clearly:

- If `Original` fails and then cleanup fails, which error takes priority?
- Should the cleanup error be attached as suppressed?
- If `Original` succeeds yet cleanup fails, what signal must the caller receive?
- Is cleanup mandatory or best-effort?
- Is there a risk of a formatter, serializer, or log sink masking the original error?
- Does using `finally` in an advice alter the `Error` contract?

An observer solely measuring duration usually wants to preserve `Original`'s error, whereas a resource that must close successfully may have a different error-handling contract. Do not automatically catch and silence all cleanup errors when resource closure is a mandatory business condition.

## 11. `cause` and `suppressed`: Two Different Relationships

In Java, a `Throwable` can hold a **cause**:

~~~text
DomainFailure
    caused by
IOException from storage
~~~

`cause` states that a lower-level error led to the higher-level error being reported.

A `Throwable` can also hold **suppressed exceptions**:

~~~text
Primary IOException
    suppressed:
      CleanupIllegalStateException
~~~

`suppressed` is useful when a secondary error occurs while handling/closing resources and the primary error must remain the thrown exception.

Do not dump every error into `suppressed` indiscriminately; storage choices must reflect semantics. Still, when cleanup fails after `Original` already failed, actively avoid **losing either primary or secondary information**.

## 12. Preserving Stack Traces and Exception Identity

If an advice merely observes, a usually good choice is:

~~~text
catch original E:
    record observation
    throw E
~~~

Rethrowing the same `Throwable` preserves the identity and information carried by that `Throwable`, rather than creating a new exception needlessly.

When translating a low-level error into a domain exception, provide a constructor accepting `cause`:

~~~java
final class DataFailure extends RuntimeException {
    DataFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

This is an illustrative Java declaration.

The caller sees `DataFailure`, while `getCause` still leads to the low-level error. Conversely, `new DataFailure("failed", null)` provides only a new message and can sever the link to the initial `IOException`.

### 12.1. Do Not Turn Logging Additions into Exception Replacement

An advice should not instantiate a new `RuntimeException` merely to prepend a message when the caller contract requires the original `IOException`.

If changing the error type is needed, it must be a **designed, documented, and tested mapping rule**, not an ad-hoc reaction inside a `catch`.

## 13. Checked Exceptions and `throws` Contracts

Consider the API:

~~~java
interface Reader {
    String read() throws java.io.IOException;
}
~~~

Callers of this API can handle `IOException`. A wrapper implementing `Reader` cannot arbitrarily widen its checked exception `throws` clause to generic `Exception` in the overriding declaration.

An aspect woven into an execution path must likewise respect the contract of the language/mechanism used. If an advice converts a checked `IOException` into an unchecked `RuntimeException`, callers can miss the proper `IOException` handling branch.

A conversion mistake might not be caught by the ordinary Java compiler when occurring via reflection/proxies, yet it still changes the **observed API contract**.

## 14. Java Dynamic Proxy and Wrapper Exceptions

Java Dynamic Proxy routes method invocations to an `InvocationHandler`. If the handler uses **`Method.invoke`**, exceptions from the target method are typically wrapped in **`InvocationTargetException`**.

Example handler snippet (**illustrative fragment only**):

~~~java
(proxy, method, args) -> {
    try {
        return method.invoke(target, args);
    } catch (java.lang.reflect.InvocationTargetException wrapped) {
        throw wrapped.getCause();
    }
}
~~~

Rethrowing the original cause avoids returning an unexpected reflection wrapper. However, remember: if the handler throws a checked exception **incompatible with the interface method's `throws` clause**, Java Dynamic Proxy can wrap it in **`UndeclaredThrowableException`**.

That is a rule of one specific proxy mechanism, not a universal rule of every AOP weaving approach.

## 15. Java 17 Example #1: Preserved Errors vs. Swallowed Errors

This example manually composes a **Trace -> Audit -> Original** chain, then inserts a **Swallow** layer in the middle. It illustrates how an outer advice sees an exception or a normal return depending on the inner advice's outcome.

**This is plain Java simulating around advice, not the syntax of an automatic weaving tool.**

Save the file **`AdviceExceptionMaskingDemo.java`**:

~~~java
import java.io.IOException;

public class AdviceExceptionMaskingDemo {
    @FunctionalInterface
    interface Next {
        String proceed() throws IOException;
    }

    interface Around {
        String invoke(Next next) throws IOException;
    }

    static final class Trace implements Around {
        @Override
        public String invoke(Next next) throws IOException {
            System.out.println("[trace] enter");
            try {
                String result = next.proceed();
                System.out.println("[trace] return " + result);
                return result;
            } catch (IOException error) {
                System.out.println("[trace] io " + error.getMessage());
                throw error;
            } catch (RuntimeException error) {
                System.out.println("[trace] runtime "
                        + error.getMessage());
                throw error;
            } finally {
                System.out.println("[trace] finally");
            }
        }
    }

    static final class Audit implements Around {
        @Override
        public String invoke(Next next) throws IOException {
            System.out.println("[audit] enter");
            try {
                String result = next.proceed();
                System.out.println("[audit] return " + result);
                return result;
            } catch (IOException error) {
                System.out.println("[audit] io " + error.getMessage());
                throw error;
            } catch (RuntimeException error) {
                System.out.println("[audit] runtime "
                        + error.getMessage());
                throw error;
            } finally {
                System.out.println("[audit] finally");
            }
        }
    }

    static final class Swallow implements Around {
        @Override
        public String invoke(Next next) throws IOException {
            try {
                return next.proceed();
            } catch (IOException error) {
                System.out.println("[bad] swallowed "
                        + error.getMessage());
                return "FALLBACK";
            }
        }
    }

    static String original(String mode) throws IOException {
        System.out.println("[business] " + mode);
        return switch (mode) {
            case "ok" -> "OK";
            case "io" -> throw new IOException("disk offline");
            case "runtime" ->
                    throw new IllegalArgumentException("invalid amount");
            default -> throw new IllegalArgumentException("unknown mode");
        };
    }

    static void runSafe(String mode) {
        System.out.println("== safe " + mode + " ==");
        try {
            String result = new Trace().invoke(
                    () -> new Audit().invoke(
                            () -> original(mode)));
            System.out.println("[caller] " + result);
        } catch (IOException | RuntimeException error) {
            System.out.println("[caller] "
                    + error.getClass().getSimpleName()
                    + ": " + error.getMessage());
        }
    }

    static void runSwallow() {
        System.out.println("== swallow io ==");
        try {
            String result = new Trace().invoke(
                    () -> new Swallow().invoke(
                            () -> new Audit().invoke(
                                    () -> original("io"))));
            System.out.println("[caller] " + result);
        } catch (IOException error) {
            System.out.println("[caller] IOException: "
                    + error.getMessage());
        }
    }

    public static void main(String[] args) {
        runSafe("ok");
        runSafe("io");
        runSafe("runtime");
        runSwallow();
    }
}
~~~

Compile and run on JDK 17 or newer:

~~~bash
javac AdviceExceptionMaskingDemo.java
java AdviceExceptionMaskingDemo
~~~

**Exact stdout:**

~~~text
== safe ok ==
[trace] enter
[audit] enter
[business] ok
[audit] return OK
[audit] finally
[trace] return OK
[trace] finally
[caller] OK
== safe io ==
[trace] enter
[audit] enter
[business] io
[audit] io disk offline
[audit] finally
[trace] io disk offline
[trace] finally
[caller] IOException: disk offline
== safe runtime ==
[trace] enter
[audit] enter
[business] runtime
[audit] runtime invalid amount
[audit] finally
[trace] runtime invalid amount
[trace] finally
[caller] IllegalArgumentException: invalid amount
== swallow io ==
[trace] enter
[audit] enter
[business] io
[audit] io disk offline
[audit] finally
[bad] swallowed disk offline
[trace] return FALLBACK
[trace] finally
[caller] FALLBACK
~~~

### 15.1. Success Path

`Trace` enters before `Audit`. `Original` returns `OK`; `Audit` logs return/finally, `Trace` logs return/finally, and `Caller` receives `OK`. For pure observers, advices do not alter the result.

### 15.2. Checked `IOException` Path

`Original` throws `IOException`. Both `Audit` and `Trace` record it and rethrow **the exact same exception object**. `Caller` receives `IOException` with message `disk offline`.

This does not mean the error happened multiple times. A single error was observed at two boundaries and thus produced two log lines, while only one `Original` invocation threw.

### 15.3. Unchecked `RuntimeException` Path

`Original` throws `IllegalArgumentException`. Both `Audit` and `Trace` preserve its type and message. `Caller` can continue classifying accurately.

### 15.4. Swallow Path

`Original` throws `IOException`; `Audit` logs it and rethrows. `Swallow` catches it and returns `FALLBACK`, so the outer `Trace` sees only a normal return. `Caller` no longer receives `IOException`.

If `FALLBACK` is a result defined by the API as a valid recovery, the behavior may be right. If `Caller` believes the I/O operation succeeded, it is **dangerous error masking**.

### 15.5. Limitations of the Example

The program orchestrates a manual chain and does not explain how an AOP engine selects pointcuts or assigns precedence. The `catch` clauses illustrate `IOException`/`RuntimeException` without catching `Error`. In real systems, logger errors, retries, transactions, async execution, and authorization policies must be tested separately.

## 16. A Fallback Is Valid Only When It Satisfies the Contract

Catching and returning a result is not inherently wrong. However, to qualify as **recovery**, it requires at least:

- The API permits a substitute value and callers recognize its semantics.
- Only recoverable errors are caught.
- Behavior when `Original` already produced partial side effects is defined.
- No outer rollback/retry expectations are violated.
- Necessary observability data about the failure is captured.
- The fallback does not leak or distort data.
- Errors from the fallback source itself are propagated/reported properly.
- `Error`s are not swallowed as ordinary failures.

A metrics-only advice generally does not own fallback decisions. A fallback policy should belong to a component with **sufficient authority and semantic context**.

## 17. Try-with-Resources and Suppressed Exceptions

Java provides **try-with-resources**, which helps prevent resource-closing errors from masking the primary error in certain cases.

When the `try` body throws `IOException` and `AutoCloseable.close` also throws `IllegalStateException`, `IOException` is kept as the **primary exception**; the close error is added to its **suppressed** list.

This is a sound way of thinking when designing advice cleanup: do not let a secondary failure accidentally erase information about an earlier error.

However, not every resource can be turned into an `AutoCloseable`, and not every secondary failure should be treated identically. Decide according to responsibility boundaries.

## 18. Java 17 Example #2: Masking and Suppressed

This example uses two independent methods:

- **`unsafe`:** `finally` throws a new exception, masking the primary `IOException`.
- **`safe`:** `try-with-resources` preserves the primary `IOException` and attaches the `close` error to `suppressed`.

Save the file **`ExceptionSuppressionDemo.java`**:

~~~java
import java.io.IOException;

public class ExceptionSuppressionDemo {
    @FunctionalInterface
    interface Action {
        void run() throws IOException;
    }

    static final class FailingResource implements AutoCloseable {
        @Override
        public void close() {
            System.out.println("[resource] close");
            throw new IllegalStateException("close failed");
        }
    }

    static void unsafe() throws IOException {
        try {
            System.out.println("[business] fail");
            throw new IOException("primary");
        } finally {
            System.out.println("[cleanup] fail");
            throw new IllegalStateException("cleanup failed");
        }
    }

    static void safe() throws IOException {
        try (FailingResource resource = new FailingResource()) {
            System.out.println("[business] fail");
            throw new IOException("primary");
        }
    }

    static void show(String name, Action action) {
        System.out.println("== " + name + " ==");
        try {
            action.run();
        } catch (Exception error) {
            System.out.println("[caller] "
                    + error.getClass().getSimpleName()
                    + ": " + error.getMessage());
            Throwable[] secondary = error.getSuppressed();
            System.out.println("[caller] suppressed="
                    + secondary.length);
            for (int i = 0; i < secondary.length; i++) {
                Throwable value = secondary[i];
                System.out.println("[caller] suppressed[" + i + "] "
                        + value.getClass().getSimpleName()
                        + ": " + value.getMessage());
            }
        }
    }

    public static void main(String[] args) {
        show("unsafe", ExceptionSuppressionDemo::unsafe);
        show("resource", ExceptionSuppressionDemo::safe);
    }
}
~~~

Run with JDK 17:

~~~bash
javac ExceptionSuppressionDemo.java
java ExceptionSuppressionDemo
~~~

**Exact stdout:**

~~~text
== unsafe ==
[business] fail
[cleanup] fail
[caller] IllegalStateException: cleanup failed
[caller] suppressed=0
== resource ==
[business] fail
[resource] close
[caller] IOException: primary
[caller] suppressed=1
[caller] suppressed[0] IllegalStateException: close failed
~~~

### 18.1. Why Does `unsafe` Lose the Primary?

The `try` body is ready to throw `IOException`, yet `finally` throws `IllegalStateException`. The `finally` error propagates out. In this code, the propagated `Throwable` retains `IOException` neither as cause nor as suppressed, so the caller cannot trace back from the final error to the primary.

### 18.2. Why Does `safe` Preserve the Primary?

The `try-with-resources` statement gives priority to the primary exception from the `try` body and records `close` errors as suppressed. The caller catches `IOException`, while `Throwable.getSuppressed` yields the `IllegalStateException` from `close`.

### 18.3. Applying This to Advice

If an advice handles resources when `Original` fails, avoid a `finally` block containing I/O or serialization that could throw and mask the root cause. When cleanup can also fail, choose a pattern that preserves the primary error and records secondary failures appropriately.

If `Original` succeeds yet cleanup fails, depending on the contract, the cleanup failure may become the primary error of the whole operation. Do not silently swallow failures of mandatory resources.

## 19. Logging Then Rethrowing vs. Logging Then Returning

Two conceptual patterns:

~~~text
Observer:
    catch E
    log E
    throw E
~~~

and:

~~~text
Swallowing:
    catch E
    log E
    return success-shaped value
~~~

The difference is whether the caller still receives a failure signal.

A log line does not replace an exception contract; the caller may rely on the exception type to retry, abort, or mark a transaction as failed.

If policy permits returning a fallback, do not return an indistinguishable `"OK"`; use an API or result clearly indicating a recovered/fallback state.

## 20. Is Logging Full Stack Traces in Every Advice Good?

A single `IOException` may pass through multiple around advices. If `Trace`, `Audit`, `Metrics`, and `Caller` all print full stack traces, operations may see four logs for **one error** and miscount error frequency.

Roles should be clearly assigned:

- An aspect close to the method can increment metrics by error type.
- A boundary aspect can emit one normalized error event.
- A boundary authorized for detailed observability can log the full stack trace.
- An external API can return a safe error code and correlation ID.

There is no universal rule that says "log only once". Rather, know **whether each log represents an error occurrence, an advice observation, or an attempt**.

### 20.1. Stack Traces Can Contain Sensitive Data

Exception messages can contain paths, URLs, identifiers, or raw input substrings. Do not automatically print raw arguments or `Throwable`s to every sink. Apply data classification, redaction, size limits, and appropriate access controls.

## 21. After-Returning and After-Throwing Follow Their Own Boundary

An after-returning advice outside `Recovery` may fire when `Recovery` converts `IOException` into a fallback, because from the outside perspective a **normal completion** occurred.

An outer after-throwing advice does not necessarily see `Original`'s error if it was caught at an inner layer.

~~~text
Original throws IOException
Inner returns FALLBACK
Outer after-returning observes FALLBACK
~~~

Or:

~~~text
Original throws IOException
Inner converts to DomainFailure
Outer after-throwing observes DomainFailure
~~~

This does not prove the pointcut is wrong; it is a **consequence of exception flow** across advice layers.

## 22. Advice Can Fail Before `Original`

A before advice can throw an error while preparing logs or extracting context. In that case, `Original` has not necessarily been called.

~~~text
Before advice
   |
   +-- formatter throws
   |
   +-- Original not reached
~~~

If the caller receives `IllegalArgumentException` from the formatter, that is an advice failure—not evidence that the core business logic threw the same exception type.

To distinguish them, place an **`Original` invocation counter** in minimal test cases; advice logs alone do not prove `Original` executed.

## 23. Retry and Multiple `proceed` Calls

An around advice can retry by invoking the continuation multiple times when the tool permits:

~~~text
Outer Trace
   Retry
     Attempt 1 -> Original throws E
     Attempt 2 -> Original returns OK
Outer Trace sees OK
~~~

Outer `Trace` may record one normal return, while an aspect **inside Retry** records one attempt failure and one attempt success.

Therefore, distinguish:

- Number of caller invocations.
- Number of outer advice entries.
- Number of times Retry invokes the continuation.
- Number of times `Original` actually runs.
- Number of times side effects occur.

Retry is not automatically swallowing, because a later attempt may genuinely succeed. Still, retrying without idempotency and failure bounds can be just as dangerous as swallowing errors.

## 24. Async Errors Do Not Appear on the Same Call Stack

A Java method returning **`CompletableFuture`** can return normally while the future completes exceptionally later:

~~~text
submitAsync() returns future normally
                    |
                    +-- later: task fails
~~~

An around advice measuring only until `submitAsync` returns will not necessarily see exceptions occurring while the task executes.

`CompletableFuture` failures may be wrapped in `CompletionException` on `join`, or `ExecutionException` on `get`. Inspect the **cause chain** to distinguish the wrapper from the original error.

If an `exceptionally` stage catches an error and returns a fallback, downstream stages may complete normally. That too can be valid recovery or error swallowing, depending on the contract.

### 24.1. Do Not Trust That Fire-and-Forget Was Observed

If an advice spawns a background task without observing the future/completion, exceptions inside the task may never reach the caller. A failure sink policy or lifecycle-aware completion callback is needed.

`ThreadLocal` used in synchronous advice does not automatically propagate to every async continuation, so correlation and exception mapping require dedicated design.

## 25. Fail-Open and Fail-Closed for Observability

When logging/metrics/audit sinks fail, policy may choose:

- **Fail-open:** allow business execution to proceed, suited for best-effort telemetry.
- **Fail-closed:** prevent business execution from completing if mandatory observation/control requirements cannot be met.

There is no universal answer. What matters is a reasoned decision:

1. Is the event mandatory?
2. What error signal does the caller need?
3. Can the sink be buffered or retried?
4. Is the risk of losing audit data acceptable?
5. When business logic also fails, how is the primary error preserved?
6. Are there time or resource limits on observation?

A metrics advice should not fail-closed simply because a logger threw an unexpected `RuntimeException`; conversely, a mandatory security policy should not always fail-open merely to avoid throwing exceptions.

## 26. Do Not Arbitrarily `addSuppressed` Every Exception

`suppressed` is very useful, yet must be applied deliberately.

- A `Throwable` cannot suppress itself.
- Some `Throwable`s disable suppression via their constructor.
- Thousands of suppressed errors can grow memory or produce unreadable logs.
- Failures across distinct retry attempts may need reporting under a dedicated aggregate exception.

If creating a domain failure from a low-level failure, `cause` usually expresses causation better. If resource closure fails when a primary `IOException` already exists, `suppressed` may be more appropriate.

Choose the error structure based on **actual relationships**, not to make stack traces look longer.

## 27. Do Not Confuse Weaving Errors with Runtime Advice Errors

An AOP system can fail at multiple layers:

- Pointcut parser/validator rejects an expression.
- Weaver fails to process a class or bytecode.
- JVM fails to load/link transformed classes.
- Advice itself throws at runtime.
- `Original` throws a business error.
- Advice logger/cleanup introduces a secondary error.

A `RuntimeException` whose stack trace names an interceptor does not prove the interceptor caused the error; it may merely be the frame through which `Original`'s error propagated.

Trace cause/suppressed, where the first error originated, and how many times `Original` was entered.

## 28. Minimal Tests for Exception Contracts

| Test Case | What to Verify |
|---|---|
| `Original` returns normally | Observer does not alter return |
| `Original` throws `IOException` | Caller receives exact type or contract-permitted mapping |
| `Original` throws `RuntimeException` | No fake success returned |
| `Original` throws `Error` | Not swallowed by catch-all |
| Advice fails before `proceed` | `Original` did not run and error is classified properly |
| Advice cleanup fails in `finally` | Primary is not masked outside policy |
| Try-with-resources double failure | Secondary appears in `suppressed` |
| Inner `Recovery` returns fallback | Outer sees normal return with clear semantics |
| Inner creates domain exception | Cause chain retains original |
| Multiple `proceed` from Retry | `Original` count and advice count are accurate |
| Java Dynamic Proxy | Reflection wrapper and checked contract honored |
| Future completes exceptionally | Failure observed at completion |
| Log sink fails | Fail-open/fail-closed honors contract |
| Two aspects log the same error | Business error count not multiplied by extra logs |

Do not test only the success path. Swallowing/masking bugs typically surface only when **both `Original` and advice traverse the exceptional flow**.

## 29. Testing Exception Identity, Cause, and Suppressed

In a unit test, you can pre-create an exception `E` for `Original` to throw, then verify the caller receives **the same object** when advice only observes.

Pseudocode:

~~~text
Original throws E
Caller catches C
assert C is same object as E
~~~

If a policy maps the error to `D`:

~~~text
Caller catches D
assert D.getCause() is E
~~~

If secondary cleanup throws `S`:

~~~text
Caller catches E
assert E.getSuppressed() contains S
~~~

These tests are far stronger than merely asserting that an `"[ERROR]"` line appeared. They prove the **error contract at the caller boundary**.

## 30. Investigation Workflow When Root Causes Are Lost

1. Start from the exception **the caller actually receives**.
2. Inspect `getCause` and `getSuppressed` completely.
3. Determine whether `Original` actually ran.
4. List all advices and their outer-to-inner ordering.
5. Inspect every `catch` wrapping continuation calls.
6. Look for `catch` blocks ending in a fallback `return`.
7. Look for `catch` blocks creating new exceptions without forwarding `cause`.
8. Check `finally`, resource closing, serializers, or loggers that may throw.
9. Identify whether the first exception arose in `Original` or in an advice.
10. Check whether reflection/proxies introduce wrappers.
11. Check retry logic, `proceed` counts, and `Original` execution counts.
12. Check async completion if the method returns a future.
13. Cross-check `throws` contracts against domain-level policies.
14. Reproduce double-failure scenarios (`Original` + cleanup).
15. Add regression tests for normal, checked, unchecked, and `Error` paths.

Do not change precedence, `catch`, retry, and fallback all at once. Changing multiple variables simultaneously makes it hard to tell which change fixed the masking.

## 31. Common Mistakes

**Mistake 1 — `catch(Exception)` and returning a default:** hides failure and misleads the caller into believing it succeeded.

**Mistake 2 — `finally` throwing a secondary error:** replaces the primary error with a cleanup error.

**Mistake 3 — Creating `RuntimeException` without `cause`:** loses root-cause diagnostics.

**Mistake 4 — Catching `Throwable` and swallowing `Error`:** can mask critical JVM failures.

**Mistake 5 — Printing only the message:** insufficient stack/cause for diagnosing complex failures.

**Mistake 6 — Printing full stack traces in every advice:** one error causes duplicate logs and potential data leaks.

**Mistake 7 — Failing to unwrap `InvocationTargetException`:** reflection errors mask target errors.

**Mistake 8 — Throwing checked exceptions outside the contract signature:** can trigger unexpected proxy wrappers.

**Mistake 9 — Uncontrolled retries:** repeats side effects after an attempt failed post-mutation.

**Mistake 10 — Treating Future return as task success:** misses async failures happening later.

**Mistake 11 — Treating logger failures as business failures:** confuses error sources.

**Mistake 12 — Catching, calling `printStackTrace`, and not rethrowing:** logging does not satisfy an exception contract.

**Mistake 13 — Unit-testing only individual advices:** misses multi-aspect composition, precedence, and masking.

**Mistake 14 — Leaving fail-open/fail-closed undefined:** system behaves unpredictably when sinks fail.

## 32. Checklist Before Using `catch` in Advice

- [ ] Is this advice an observer or authorized to recover?
- [ ] Does `Original` have an explicit `throws` contract?
- [ ] Is the `catch` overly broad?
- [ ] Could it swallow `Error` or critical `IOException`s?
- [ ] Does returning a fallback carry valid meaning in the API?
- [ ] If translating exceptions, is `cause` preserved?
- [ ] If cleanup also fails, is the primary error protected from masking?
- [ ] Is `suppressed` used appropriately for secondary failures?
- [ ] Are checked exceptions handled properly across proxies?
- [ ] Is `InvocationTargetException` unwrapped when needed?
- [ ] Are async failures observed at the proper completion boundary?
- [ ] Are attempt failures distinguished from request outcomes?
- [ ] Is `Original`'s execution count tested under retry/short-circuiting?
- [ ] Is fail-open/fail-closed decided for logging and auditing?
- [ ] Is sensitive data restricted in exceptions and logs?
- [ ] Are there multi-aspect integration tests for both normal and exceptional paths?

## 33. Self-Check Exercises

### Question 1. Catch and Return OK

`Original` throws `IOException`; the advice catches it and returns `"OK"`. Can the caller still catch `IOException`?

**Answer:** No, if the advice completes normally. This is swallowing unless the API permits that kind of recovery.

### Question 2. Double Error in `finally`

`Original` throws `IOException` A; `finally` throws `IllegalStateException` B. Which error may the caller see?

**Answer:** B can mask A if the code does not preserve the primary error.

### Question 3. `cause` and `suppressed`

A domain exception is triggered by an `IOException`; which relationship usually fits? What if cleanup fails at the same time?

**Answer:** `cause` for the causal chain; `suppressed` is appropriate for preserving secondary cleanup errors while keeping the primary exception thrown.

### Question 4. Outer After-Throwing

An inner advice catches `IOException` and returns a fallback. Is an outer after-throwing advice guaranteed to receive `IOException`?

**Answer:** No. The outer layer may see only a normal return.

### Question 5. Checked Exception Through Dynamic Proxy

A handler directly throws a checked exception outside the interface method's `throws` clause. What can happen?

**Answer:** Java Dynamic Proxy can wrap the error in `UndeclaredThrowableException`.

### Question 6. Catch `Throwable`

An around advice catches `Throwable` and returns a default in all cases. What is the main risk?

**Answer:** Swallowing `Error`, hiding severe conditions, and reporting fake success.

### Question 7. Retry

A call fails after writing a side effect; is retry safe by default?

**Answer:** No. Idempotency, transaction semantics, and error-type restrictions are required.

### Question 8. Future

A method returns a `CompletableFuture` normally, and the task fails later. Does an after-returning advice on the method automatically observe the task failure?

**Answer:** No, if it only observes the moment the method returns.

### Question 9. Logger in `finally`

`Original` throws `IOException`; a logger inside `finally` throws `RuntimeException`. Why does the caller receive the logger error?

**Answer:** The new exception from `finally` can mask the primary error.

### Question 10. Two Different Logs

Inner `Audit` logs an attempt failure, while outer `Trace` logs request success after recovery. Are the two records necessarily contradictory?

**Answer:** No. They observe two different boundaries and two different kinds of outcomes.

## 34. Conclusion

**Swallowing** deprives the caller of the failure signal generated by the original logic. **Masking** lets a new error or wrapper hide the root cause. In AOP, the danger grows because multiple advices can wrap the same join point and alter the return/throw path before the caller sees the outcome.

Core principles:

- An observer should not turn errors into success-shaped returns.
- Logging does not replace an exception contract.
- Each advice sees only what inner layers pass outward.
- `finally`/cleanup can mask the primary error if it throws.
- `cause` and `suppressed` preserve relationships between errors with different roles.
- Java checked exceptions and proxy/reflection must obey the contract.
- Never catch `Throwable` and pretend success.
- Retries and short-circuits alter how many times `Original` runs and which errors are observed.
- Async failures must be observed at the completion boundary.
- Testing error paths is just as important as testing success paths.

**The final question to ask when writing a `catch` in advice:** *Am I genuinely recovering from this error under the contract, or should I merely observe and preserve the failure signal for the next responsible component?*
