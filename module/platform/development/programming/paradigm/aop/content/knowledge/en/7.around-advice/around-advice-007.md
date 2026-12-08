# Catching, Translating, or Propagating Exceptions in AOP Around Advice

## 1. Objective and context

In **Aspect-Oriented Programming (AOP)**, **around advice** can wrap a join point selected by a pointcut, execute behavior before/after, and — if the AOP mechanism supports it — decide whether to continue to the original processing. The continuation operation is usually described by the concept `proceed`.

When the continued portion throws an exception, around advice can:

- **Propagate** that exception so the caller sees the original error.
- **Translate** it into another error type suited to the application boundary, usually preserving the original error as `cause`.
- **Catch and recover** with a fallback value when the business contract allows.
- **Retry** the continued processing, if repeating is safe.
- **Add diagnostic context** or handle secondary errors from logging/cleanup.

This power introduces risks: an original operation that already completed might be reported as failed solely because advice running afterward failed; a primary error might be masked by an auditing error; a mistimed retry might duplicate side effects.

**This lesson covers general AOP at both foundational and advanced levels.** Snippets containing `around`, `pointcut`, and `proceed` below are **pseudocode**, not a universal standard syntax across tools. Java 17 examples are provided separately to observe control flow without depending on any framework.

## 2. Where does around advice sit in the execution flow?

A mental model:

```text
Caller
  |
  v
Around advice
  |-- before work
  |
  |-- proceed() ----------------------------+
  |                                         |
  |                                    Inner advice
  |                                         |
  |                                    Original business code
  |                                         |
  |<----------- result or exception --------+
  |
  |-- handle result/error
  |-- finally if present
  v
Caller receives final result or exception
```

**Important point:** `proceed()` typically continues to **the remainder of the advice chain and join point**, not necessarily calling the business method directly. Hence an exception thrown from `proceed` may originate from:

1. The business method body.
2. An advice at an inner layer.
3. The interception mechanism or intermediate adapter.
4. Resources used inside the wrapped execution.

You should not conclude "business failed" solely from catching an error at `proceed`.

### 2.1. Basic pattern for synchronous operations

```text
around selectedOperation(context):
    beforeStep(context)
    try:
        result = proceed(context)
        afterSuccessStep(result)
        return result
    catch error:
        reportFailure(error)
        throw error
    finally:
        finishStep()
```

This is pseudocode. Written this way, it **also catches errors from `afterSuccessStep`**, not just errors from `proceed`. If recording a success metric fails, `reportFailure` is still called even though business logic succeeded. The `try/catch` scope must be designed intentionally.

## 3. Propagating the original exception: rethrow/propagate

When an aspect primarily performs logging or measurement, preserving the original exception is often the right choice:

```text
around operation:
    try:
        return proceed()
    catch original:
        recordErrorAccordingToPolicy(original)
        throw original
```

Conceptually, `throw original` **rethrows the exact same error object**, so the caller handles it per the original contract. Having observed the error in advice does not erase the root cause.

Java illustration using an ordinary wrapper:

```java
static String passthrough(java.util.concurrent.Callable<String> work)
        throws Exception {
    try {
        return work.call();
    } catch (Exception original) {
        System.out.println("observed:" + original.getClass().getSimpleName());
        throw original;
    }
}
```

This is a valid Java snippet when placed inside a class; it is not a standalone program with `main`. `Callable.call()` acts solely as an illustrative continuation, **not an AOP engine's around advice API**.

Advantages of propagation:

- Callers do not have to change their existing error-handling paths.
- Original error type and message are preserved.
- Additional observation is possible without turning the error into a different business condition.
- Avoids accidentally turning input errors into system errors, or vice versa.

Potential drawback: if the application contract **must hide infrastructure errors** from callers, raw propagation can leak details or couple outer layers to vendor APIs. In such cases, consider translation.

### 3.1. What if the logger also throws an error?

Suppose `recordErrorAccordingToPolicy` throws `AuditFailure` before `throw original` runs. The original error can be completely masked.

For optional telemetry, you may decide logging errors must never replace business errors. For mandatory auditing, requirements may differ. There is no single policy valid everywhere; derive it from the contract rather than relying on an existing `catch`.

## 4. Converting exceptions: translation and wrapping

**Exception translation** means an application boundary publishes a more meaningful error type in place of a low-level error.

Example: translating a resource-access error into "service temporarily unavailable":

```text
around applicationBoundary:
    try:
        return proceed()
    catch LowLevelUnavailable original:
        throw ApplicationUnavailable("cannot complete request", cause=original)
```

The snippet above is pseudocode, not universal constructor syntax. In Java, preserving the root cause looks like:

```java
try {
    return remoteClient.fetch();
} catch (java.io.IOException original) {
    throw new IllegalStateException("remote data unavailable", original);
}
```

This snippet assumes `remoteClient.fetch()` exists. `IllegalStateException`'s constructor receives `original` as its cause, so callers or diagnostic systems can invoke `getCause()`.

Comparison:

| Handling approach | Caller receives | Cause information |
| --- | --- | --- |
| `throw original` | Original error | Remains the original object |
| `throw new ApplicationFailure("...", original)` | New application error | Has `cause` pointing to original error |
| `throw new ApplicationFailure("...")` | New application error | May lose link to root cause |
| `return fallback` | Normal value | Error handled internally; must have contract |
| `retry proceed()` | Result from next attempt or error | Risk of repeating original part |

### 4.1. Translation does not mean replacing every error with one generic error

An anti-pattern:

```text
catch anyError:
    throw ServiceUnavailable()
```

This can turn security errors, missing data, programming bugs, and infrastructure failures into one identical message. Callers then struggle to tell input fixes apart from login issues or retryable failures.

Map **specific error types with known semantics**; for unknown errors, consider propagating or handling at a boundary with fuller context.

### 4.2. Keeping cause internally does not mean exposing every detail to end users

A system can retain causes and stack traces in controlled observability channels while returning safe messages and stable error codes to clients. Never print passwords, tokens, payment data, or sensitive query details in responses.

## 5. Catching and recovering with a fallback

Around advice can turn an exception into a **fallback result**, but only when policy permits.

Reasonable example: an optional recommendation lookup allowed to return valid cached data when the external source temporarily fails.

```text
around optionalRead:
    try:
        return proceed()
    catch TemporaryReadFailure:
        return validCachedValue
```

Do not apply mechanically to:

- Money transfers with unknown status.
- Order creations that already produced side effects.
- Authorization changes.
- Mandatory audit writes.
- Inventory updates or non-idempotent writes.

**A fallback does not prove the original part did not run.** If the error occurred after partial execution or side effects, a caller receiving a fallback may misinterpret system state.

A valid fallback must:

1. Match the return type and contract.
2. Match business semantics without faking success.
3. Follow freshness and consistency rules if using cache.
4. Provide a way to recognize degraded mode when needed.
5. Be tested under both normal recovery and repeated failures.

## 6. How do errors before and after `proceed` differ?

Consider:

```text
around operation:
    auditStart()            // error here happens before original part
    result = proceed()      // error from inner chain
    auditSuccess(result)    // error here happens after result exists
    return result
```

The boundaries carry different consequences:

| Error timing | Did original part run? | Risk |
| --- | --- | --- |
| `auditStart` throws | Not yet, if blocked before `proceed` | Caller may get an auxiliary error instead of running business logic |
| `proceed` throws | Possibly yes or no | Must distinguish error source and side-effect state |
| `auditSuccess` throws | Continued part already returned normally | Caller receives an error even though the original part may have finished |
| `finally` throws | Depends on prior path | Masks the propagating result or error |

Real-world example: an order-update command succeeds, yet a metric-recording advice afterward throws an exception. If the caller retries merely because it saw an exception, the update command may execute again.

### 6.1. Narrowing `try/catch` scope

To catch only errors escaping from the continued part:

```text
around operation:
    auditStartAccordingToPolicy()

    try:
        result = proceed()
    catch continuationError:
        auditContinuationFailureAccordingToPolicy(continuationError)
        throw continuationError

    auditSuccessAccordingToPolicy(result)
    return result
```

This does not automatically handle errors in `auditStart` and `auditSuccess`; it simply makes the boundary clearer. To distinguish errors from business logic versus child advice, source identification at the respective layer is still required.

## 7. Standalone Java 17 example: propagate, translate, fallback

Plain Java does not natively provide aspect and pointcut declaration syntax. To study exception-control mechanics, we use a manual wrapper resembling an around advice alongside a business object.

Save the file `AroundExceptionFlowDemo.java`:

```java
public class AroundExceptionFlowDemo {
    interface Operation {
        String run(String mode);
    }

    static final class BusinessFailure extends RuntimeException {
        BusinessFailure(String message) {
            super(message);
        }
    }

    static final class ApplicationFailure extends RuntimeException {
        ApplicationFailure(String message, Throwable cause) {
            super(message, cause);
        }
    }

    static final class BusinessOperation implements Operation {
        int calls;

        @Override
        public String run(String mode) {
            calls++;
            System.out.println("business:" + mode);

            if (!"ok".equals(mode)) {
                throw new BusinessFailure("backend:" + mode);
            }

            return "OK:" + mode;
        }
    }

    static String around(Operation target, String mode) {
        System.out.println("around:enter:" + mode);

        try {
            String result;

            try {
                result = target.run(mode);
            } catch (BusinessFailure original) {
                System.out.println("around:caught:" + original.getMessage());

                if ("translate".equals(mode)) {
                    throw new ApplicationFailure(
                            "operation unavailable", original
                    );
                }

                if ("fallback".equals(mode)) {
                    System.out.println("around:recover:" + mode);
                    return "CACHED";
                }

                throw original;
            }

            System.out.println("around:success:" + result);
            return result;
        } finally {
            System.out.println("around:exit:" + mode);
        }
    }

    public static void main(String[] args) {
        BusinessOperation target = new BusinessOperation();

        for (String mode : new String[] {
                "ok", "propagate", "translate", "fallback"
        }) {
            System.out.println("case:" + mode);

            try {
                String result = around(target, mode);
                System.out.println("caller:result:" + result);
            } catch (RuntimeException error) {
                System.out.println("caller:error:"
                        + error.getClass().getSimpleName()
                        + ":" + error.getMessage());

                if (error.getCause() != null) {
                    System.out.println("caller:cause:"
                            + error.getCause().getClass().getSimpleName()
                            + ":" + error.getCause().getMessage());
                }
            }
        }

        System.out.println("business:calls:" + target.calls);
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac AroundExceptionFlowDemo.java
java AroundExceptionFlowDemo
```

Output:

```text
case:ok
around:enter:ok
business:ok
around:success:OK:ok
around:exit:ok
caller:result:OK:ok
case:propagate
around:enter:propagate
business:propagate
around:caught:backend:propagate
around:exit:propagate
caller:error:BusinessFailure:backend:propagate
case:translate
around:enter:translate
business:translate
around:caught:backend:translate
around:exit:translate
caller:error:ApplicationFailure:operation unavailable
caller:cause:BusinessFailure:backend:translate
case:fallback
around:enter:fallback
business:fallback
around:caught:backend:fallback
around:recover:fallback
around:exit:fallback
caller:result:CACHED
business:calls:4
```

### 7.1. Analysis

- `ok`: the original part returns a result, the wrapper forwards it and runs `finally`.
- `propagate`: the wrapper catches `BusinessFailure` to log info and rethrows **the same error**.
- `translate`: the wrapper constructs a new `ApplicationFailure`, keeping `BusinessFailure` as `cause`.
- `fallback`: the wrapper catches the error and returns `CACHED`. This is **recovery assumed to be permitted**; never apply it indiscriminately to all business operations.
- `business:calls:4`: all four scenarios invoked the original part **exactly once**, including fallback.

The example intentionally omits real weaving or pointcuts. It illustrates how `try/catch/finally` behaves when modeling around advice branches.

## 8. Rethrow, wrap, suppress, and swallow are not the same

| Action | Effect |
| --- | --- |
| **Rethrow** | Keeps the initial error for the caller |
| **Wrap** | Caller receives a new error, potentially carrying the original cause |
| **Translate** | Maps error semantics to the application layer's contract |
| **Add suppressed** | Keeps secondary errors alongside the primary error |
| **Swallow** | Consumes the error without rethrowing; can mislead the caller into thinking it succeeded |
| **Recover/fallback** | Intentionally returns a substitute value |
| **Retry** | May cause the original part to run again |

Catching an error does not alter business state by itself. Returning a fallback or wrapping an error is a separate decision; base it on requirements rather than a habit of "catching everything so the system doesn't crash."

### 8.1. Cause of a new exception

Java supports creating a new exception carrying the underlying cause:

```java
RuntimeException translated =
        new IllegalStateException("application error", original);
```

This snippet assumes `original` is a `Throwable`. `translated.getCause()` points to `original`. Preserving cause helps tracing, though outer layers do not have to display raw stack traces to end users.

### 8.2. Suppressed for secondary errors

If business logic threw error `B` and cleanup throws error `C`, you can prioritize propagating `B` while attaching `C` as suppressed:

```java
try {
    doOriginalWork();
} catch (RuntimeException original) {
    try {
        recordFailure(original);
    } catch (RuntimeException reportingError) {
        original.addSuppressed(reportingError);
    }
    throw original;
}
```

This Java snippet assumes the two helper methods exist. This policy fits when `recordFailure` is a **secondary action** that must not mask the primary error; mandatory auditing may demand a different policy.

Never call `addSuppressed` to suppress an exception into itself: Java forbids self-suppression.

## 9. Errors in `finally` can mask the original error

Java snippet:

```java
static void example() {
    try {
        throw new IllegalArgumentException("original");
    } finally {
        throw new IllegalStateException("cleanup");
    }
}
```

Calling this function makes the caller receive `IllegalStateException("cleanup")`, without automatically receiving `IllegalArgumentException("original")` as suppressed. When adding cleanup to around advice, specify how to handle cleanup failures when a primary error already exists.

### 9.1. Comparison with `try-with-resources`

Java's `try-with-resources` mechanism keeps the exception from the `try` body as **primary** and adds resource-closing errors as suppressed when both fail.

```java
try (SomeResource resource = acquireResource()) {
    performOperation();
}
```

This is an illustrative snippet with hypothetical types/methods. Do not infer from `try-with-resources` semantics that a manual `finally` in advice automatically saves secondary errors the same way.

### 9.2. Cleanup can be a mandatory action

If a cleanup error indicates the system lost a critical invariant, do not hide it merely to prioritize the business error. Classify severity and explicitly decide which error the caller receives, and which goes into cause/suppressed or monitoring channels.

## 10. Catching an error from `proceed` is insufficient to identify the error source

Consider the chain:

```text
OuterAudit(
    InnerMetrics(
        BusinessOperation
    )
)
```

`BusinessOperation` returns normally, yet `InnerMetrics` throws `MetricFailure` in its post-processing. When `OuterAudit` calls `proceed`, it observes an exception.

To outer, this is a **continuation failure**, not automatically a "business failure." If outer converts every error into `DomainFailure`, it can make an auxiliary logging error look like a business failure.

Tests should clearly establish:

- Did the business body run?
- Had the body already returned normally?
- Which advice produced the error?
- Through how many layers was the error translated?
- Which type does the caller receive and is `cause` traceable?

## 11. Ordering of multiple aspects affects observed errors

An outer advice may receive values/errors after inner has transformed them:

| Inner handling | Outer receives from `proceed` |
| --- | --- |
| Rethrows `BusinessFailure` | `BusinessFailure` |
| Wraps as `ApplicationFailure(cause=BusinessFailure)` | `ApplicationFailure` |
| Returns fallback | Normal result |
| Throws metrics error after success | `MetricFailure` |

Conversely, an error created by outer **after inner finished** cannot be retroactively caught by inner. Therefore, when designing audit/transaction/retry/error translation, know the effective ordering among advice.

**Do not rely on declaration order in a file as a global guarantee.** AOP tools may apply their own precedence rules; read the tool contract and test scenarios where multiple advice match.

## 12. Retry is a strong flow-altering behavior

Pseudocode:

```text
around operation:
    try:
        return proceed()
    catch TransientFailure:
        return proceed()
```

Some tools permit calling `proceed` again; others impose restrictions. If multiple calls are allowed, the original part **may execute multiple times**.

Critical hazard:

```text
Attempt 1:
  business finishes and persists order
  inner advice recording metric throws error

Outer catch:
  mistakes it for a transient business error
  calls proceed a 2nd time

Attempt 2:
  business may persist the order again
```

Safe retries require:

1. Proper error classification; never retry every `Exception`.
2. Knowing whether the operation has side effects and whether it is idempotent.
3. Bounding attempt counts, time, backoff, and stop conditions.
4. Tracing every attempt for investigation.
5. Distinguishing errors originating **before**, **during**, and **after** the original part.
6. Testing "business succeeded yet post-processing failed."

An around advice intended only for monitoring must not initiate retries on its own without business design approval.

## 13. Checked and unchecked exceptions in Java

In Java, checked exceptions normally must be declared or handled; `RuntimeException` and `Error` belong to the unchecked branches. An advice around a Java call may face restrictions on throwing a checked exception across a method signature that does not declare it.

Example:

```java
interface Lookup {
    String find(String key);
}
```

If around advice wants to throw a new `java.io.IOException` across `find`'s boundary, whether that is valid or wrapped depends on the AOP language, weaving/proxy mechanism, and signature contract. There is no universal rule that every checked exception thrown by advice reaches the caller unwrapped.

An intentional translation option:

```java
try {
    return loadExternal();
} catch (java.io.IOException original) {
    throw new IllegalStateException("external data unavailable", original);
}
```

This assumes `loadExternal()` exists. It preserves `cause` inside a new unchecked type, though it still **changes the error contract** and warrants consideration.

### 13.1. Do not swallow every `Throwable`

`catch(Throwable)` can intercept severe environment errors. Swallowing `OutOfMemoryError` and returning `null` cannot be considered a reliable recovery strategy. Catch well-defined error groups, and if a mechanism forces accepting `Throwable`, classify and rethrow intentionally.

### 13.2. Reflection can introduce technical wrapper errors

If an interceptor uses `Method.invoke`, exceptions from the target are typically wrapped in `InvocationTargetException`. Reading `getCause()` may then be necessary. This is a property of implementations using Java reflection, not a rule that all AOP engines leak reflection exceptions to callers.

## 14. Asynchronous errors fall outside a synchronous `catch`

Suppose a method returns `CompletableFuture<Result>`:

```text
Caller
  |
  v
around -> proceed() returns incomplete Future
  |
  v
around returns Future
  |
  v
task runs later -> Future completed / failed
```

A synchronous `try/catch` around `proceed()` sees only errors thrown **during that immediate call**. Errors raised later may be stored inside the future and surface when the future completes exceptionally.

To transform asynchronous errors, observe the corresponding **completion stage**. Illustrative Java snippet:

```java
CompletableFuture<String> normalized = original.handle((value, error) -> {
    if (error == null) {
        return value;
    }
    throw new IllegalStateException("async operation failed", error);
});
```

Assume `original` is a declared `CompletableFuture<String>` with proper imports. `normalized` is a **new stage**; when the callback throws an error, that stage fails per API semantics. `error` may itself be a wrapper depending on the completion path; inspect the cause chain.

Test at minimum: normal completion, failed completion, cancellation, timeout, callback failure, completion on another thread, and per-request context.

## 15. Exceptions and side effects do not imply each other

Never use an exception from around advice to conclude:

- The transaction rolled back.
- The order was not created.
- The payment was not sent.
- An external system has not processed the request.
- An async task definitely did not complete.

When advice throws **after** business logic, side effects may already be durably confirmed. When advice throws **before**, the original part may not have run. When `proceed` throws, partial processing may already have occurred.

In systems requiring retries, provide request IDs / idempotency keys or status-lookup endpoints so callers do not have to guess from exception types alone.

## 16. Security, auditing, and auxiliary errors

There is no universal rule that logging errors can always be ignored. Classify concerns:

| Aspect | If the advice itself errors | Considerations |
| --- | --- | --- |
| Optional metrics | May preserve business result/error | Avoid telemetry breaking the business path |
| Diagnostic logging | May log on secondary channel or bound errors | Prevent logger from causing recursion |
| Mandatory audit | May have to reject or confirm status | Satisfy legal/business requirements |
| Authorization | Must not implicitly allow when check errors | Fail-open/fail-closed must be contracted |
| Error translator | Preserve cause and stable error codes | Do not leak sensitive data |
| Retry | May re-invoke operation | Idempotency, error classification |
| Cleanup | May generate secondary errors | Primary/cause/suppressed |

Do not automatically log all parameters in error handlers. They may contain tokens, secrets, or personal data; even `toString()` can be expensive or throw errors. Use correlation IDs and fields sufficient for tracing instead.

## 17. Testing each branch of around advice independently

An effective strategy writes independent cases with expected outcomes:

| Case | Business called? | Around action | Caller expects |
| --- | --- | --- | --- |
| Success | 1 time | Forwards result | Original result |
| Error to preserve | 1 time | Rethrow | Same original error |
| Error to translate | 1 time | Wrap | New error type, exact cause |
| Error with fallback | 1 time | Return fallback | Valid value |
| Before errors | 0 times | Does not proceed | Before error |
| After errors | Business ran | Post-step throws | Must not mistake business as unrun |
| Concurrent cleanup error | Depends on case | Keeps primary/secondary info | Primary/cause/suppressed per contract |
| Inner advice errors | Depends on case | Outer observes | No mislabeling of source |
| Retry | Possibly multiple | Calls proceed again | Valid count, no duplicate side effects |
| Async failure | Task runs later | Handles completion | Proper stage and cause |

### 17.1. Testing identity of propagated errors

In Java, when the contract requires rethrowing the exact object, assert identity rather than comparing only messages:

```java
RuntimeException original = new IllegalArgumentException("bad");
// After calling the wrapper in a test:
boolean sameObject = (caught == original);
```

This is an illustrative snippet assuming `caught` is the captured error. For wrapping, verify `translated.getCause() == original` if that is the design.

### 17.2. Testing non-matching pointcut paths

An error translator meant specifically for payment operations must not accidentally alter errors from loggers or other infrastructure tasks. Test join points **that must not be intercepted**, as well as how the tool handles internal calls.

### 17.3. Testing advice ordering

Build two mock advice (one translating errors, one auditing) with defined ordering; verify whether audit sees the error before or after translation. This catches misclassification bugs when deploying nested aspects.

## 18. Concurrency, recursion, and reentrancy

A per-invocation error-handling around advice must not store `currentError` in an unmanaged shared mutable variable. Concurrent requests can overwrite each other's cause, retry counts, or correlation IDs.

With recursion, multiple frames of the same join point kind can coexist. Keep retry counters or context per invocation, never assuming only one error is being handled at any moment.

If error-reporting advice uses a logger that itself matches the same pointcut, an advice loop can form. Narrow the pointcut scope or use properly designed reentrancy guards; a naive global flag can mistakenly block independent invocations.

## 19. Exception-policy design workflow

1. **Define the business contract:** which operation, which side effects, which errors must callers know?
2. **Select the right join point and pointcut:** method call or execution, what weaving scope?
3. **List error sources:** before, continuation, inner advice, after, cleanup, async completion.
4. **Define priority rules:** which error is primary and should cause/suppressed be kept?
5. **Specify catchable error groups:** avoid catch-all handlers that swallow bugs and severe errors.
6. **Pick rethrow/translate/fallback/retry per group:** never apply one policy to every error.
7. **Design reporting:** never let optional logging mask primary errors; prevent data leaks.
8. **Specify checked/unchecked handling:** consistent with Java and the AOP mechanism in use.
9. **Test real execution paths:** including internal calls, multiple advice, error scenarios, and side effects.
10. **Test concurrent/async:** context and errors belong to the right invocation/stage.

## 20. Common mistakes

**"Once an error is caught, you can return a default value."** No. Fallbacks can hide side effects or report false success.

**"Catching `proceed` always catches business errors."** No. Inner advice or interception itself can also be the source.

**"Wrapping with a new exception without saving cause is fine."** It can erase critical diagnostic data.

**"If business throws an error, after/cleanup cannot throw a second error."** It can, and the second error may mask the primary error.

**"If the caller gets an exception, business definitely did not run."** False for errors in post-execution steps.

**"Retrying every exception improves reliability."** It can unsafely repeat side effects.

**"Checked exceptions from advice propagate unchanged in all tools."** There is no universal guarantee.

**"One around catch automatically handles all `CompletableFuture` errors."** Synchronous catching differs from handling async completion errors.

**"Multiple aspect order is always declaration order."** Verify actual precedence.

**"A logger is safe because it only observes."** A logger can throw errors, leak data, and re-trigger pointcuts.

## 21. Practice questions

**1.** `proceed` throws `BusinessFailure`, around advice runs `throw original`. What does the caller receive?

Normally the caller receives the exact same `BusinessFailure` object unless an outer advice transforms it further.

**2.** Around advice creates `ApplicationFailure("unavailable", original)`. How does it differ from `ApplicationFailure("unavailable")`?

The first retains `original` as `cause`; the second can lose direct linkage to the root error.

**3.** Business creates an order successfully, and an after-step throws `MetricFailure`. Should we retry immediately?

Cannot conclude yes. You must check whether the order was created and whether idempotency exists; a metric failure does not mean business logic did not execute.

**4.** Inner advice converts `IOException` into `DomainFailure`. Which error does outer catch from `proceed`?

Outer sees `DomainFailure` produced by inner, unless another layer converts it again. It can trace back to `IOException` if `cause` was kept.

**5.** A Future completes with an error after the method already returned. Will a synchronous catch around `proceed` definitely catch it?

No. You must handle completion of the corresponding Future/stage.

**6.** Why is catching around `logSuccess` error-prone?

Because errors from logging itself get classified as `proceed` or business errors, even though the original part may have succeeded.

**7.** If the body threw a primary error and cleanup also throws, how should it be handled?

Define a priority policy; you may keep the primary error and attach the cleanup error via suppressed when appropriate, preventing secondary errors from accidentally masking the primary error.

## 22. Pre-deployment checklist

- [ ] Distinguish rethrow, wrap, translate, fallback, and retry.
- [ ] Catch only contract-defined error types.
- [ ] Know which advice layers `proceed` wraps.
- [ ] Scope `try/catch` accurately to the error source being classified.
- [ ] Preserve cause/suppressed per policy.
- [ ] Prevent optional logging/metrics from accidentally masking primary errors.
- [ ] Distinguish errors before versus after creating side effects.
- [ ] Fallbacks are valid and do not fabricate false success.
- [ ] Retries are safe, bounded, and idempotent.
- [ ] Checked/unchecked exceptions match Java/AOP tool rules.
- [ ] Test every error path and multi-aspect ordering.
- [ ] Test non-matching targets, self-invocation, and weaving limits.
- [ ] Handle asynchronous completion properly.
- [ ] Avoid leaking secrets from args/exceptions in logs.
- [ ] Avoid sharing error or retry state across invocations.

## 23. Conclusion

**Around advice can catch, translate, or propagate exceptions, yet each choice alters the contract at the wrapped boundary.** Propagation fits when keeping original errors; translation fits when a stable error model is needed while keeping causes; fallbacks and retries are valid only when business logic and side effects permit.

Reliable design requires pinpointing **error source, occurrence timing, advice ordering, and actual original execution state**. Only then does around advice add cross-cutting value without misleading callers about business outcomes.
