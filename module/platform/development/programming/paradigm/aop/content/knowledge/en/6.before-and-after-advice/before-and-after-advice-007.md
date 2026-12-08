# Exceptions Originating from Advice and Their Impact on the Original Call in AOP

## 1. Understanding the problem properly

In **Aspect-Oriented Programming (AOP)**, an **aspect** centralizes a cross-cutting concern such as auditing, logging, access control, timing, or error monitoring. A **pointcut** selects **join points** supported by the AOP tool; **advice** contains behavior executed at selected points via weaving or interception.

Advice is not outside the program in the sense of "incapable of failing." **Advice is real executable code**: it can allocate objects, call APIs, access memory, perform I/O, and **throw exceptions**. An exception from advice can change what the original calling code receives, even when the business method body itself had no error.

Distinguish three sources of failure:

1. **Failure of the original business code:** the called method throws an error while processing data.
2. **Failure inside advice:** pre/post/surrounding code at the join point throws an error while logging, auditing, validating, cleaning up, or transforming results.
3. **Failure of the interception mechanism:** weaving configuration, interceptors, reflection, or intermediate components fail. This source requires separate analysis rather than assuming it is a business error.

Depending on advice **timing** and **ordering**, an error can:

- Prevent business logic from **running at all**.
- Occur **after business logic already succeeded**, causing the caller to still receive an exception.
- **Mask** the original business exception.
- Be wrapped in a new exception with a **cause** to preserve origin.
- Be caught by an around advice and **turned into another result**, if the contract and mechanism allow.
- Create a new error in a cleanup layer or outermost advice layer.

The focus is not just "can advice throw an error?", but also: **at which boundary does the error arise, did the original body run yet, what does the caller receive, and how do we avoid losing critical information?**

## 2. Roles to know before tracing exceptions

| Component | Role | Relation to errors |
| --- | --- | --- |
| **Caller** | Calls operation and observes result/exception | Caller contract can be altered by advice |
| **Join point** | Interceptable point in execution model | Determines which boundary is observed |
| **Pointcut** | Selects join points needing advice | Wrong selection can propagate errors unexpectedly |
| **Before advice** | Runs before selected part | Can prevent original body from running if it throws |
| **After returning advice** | Runs after execution completes normally | Advice error can turn an internal success into an external failure |
| **After throwing advice** | Runs on matching exceptional exit path | Can log original error, yet can also throw its own error |
| **After/finally advice** | Runs at completion per tool semantics | Cleanup error can mask prior error |
| **Around advice** | Surrounds and controls continuation | Can forward, catch, replace, or skip result/error if allowed |
| **Weaving/interception** | Combines advice with target code | Determines which call paths actually traverse advice |

**A core principle:** an exception observed at a boundary is not necessarily an exception created by the business logic of that boundary itself. An inner advice may have replaced it before passing it outward.

## 3. Error in before advice: business logic may never have started

Consider a `withdraw()` operation with a policy check before processing:

```text
Caller
  |
  v
Before advice
  |
  +-- check succeeds --> business withdraw() --> result
  |
  +-- throws error ----> caller receives error
                         business withdraw() does not run
```

AOP pseudocode example (**not standalone Java syntax**):

```text
before selectedWithdrawal(context):
    if not authorized(context.actor):
        throw AccessDenied("permission required")
```

If before advice sits on the forwarding path to business logic, it can throw an error and block the next step. Consequences:

- The business body may **not run**, so you must not infer a withdrawal transaction occurred.
- The caller may receive an exception raised by the policy, not from `withdraw()`.
- Another advice sitting **outside** can observe that error; advices **inside** that have not started may not run.
- Caller retry conditions must recognize this as a policy error, rather than treating every error as retryable.

Not every AOP mechanism grants before advice the same control as around advice. However, in models permitting before advice to throw across the join point boundary, it is a natural mechanism for preventing continuation.

### 3.1. Is it always wrong when before advice throws?

No. **Access control or precondition guards** may intentionally throw an exception to reject an operation. This is intentional behavior if documented in the contract.

Conversely, a before advice meant purely for **technical logging** that throws because the log system is temporarily down can halt business operations despite that never being the design goal. Whether logging is mandatory must be decided explicitly: legally required auditing differs from optional telemetry.

### 3.2. How to verify "business did not run"?

In tests, use a counter or fake target recording invocation count. For a valid rejection case, you generally expect:

```text
beforeEntered = 1
businessEntered = 0
callerReceived = AccessDenied
```

This is a hypothetical scenario. If multiple advices are nested, define which counters are measured so you do not confuse one advice not running with all advices not running.

## 4. Error in after-returning advice: success inside, failure outside

Suppose the original body saved an order and returned `"ORDER-123"`. Then after-returning advice throws an error while recording a metric:

```text
Caller
  |
  v
BusinessOperation
  |
  +-- saves order successfully
  |
  +-- returns "ORDER-123"
  |
  v
After returning advice
  |
  +-- metrics client throws MetricFailure
  |
  v
Caller receives MetricFailure, not "ORDER-123"
```

**This is one of the most dangerous scenarios when handling exceptions from advice.** The caller can receive an error even though the business operation produced side effects and completed. If the caller retries unconditionally, a non-idempotent operation risks executing a second time.

Examples:

- Order saved, then metric recording fails.
- Email sent successfully, then event logging fails.
- State transition completed, then out-of-transaction audit write fails.
- Request to external system accepted, then advice throws an error.

Never infer "caller received an exception" means "business did not execute" or "all side effects rolled back." **An exception does not automatically guarantee transaction rollback.**

### 4.1. Does every after-returning advice always run on every result?

No. It only runs on the **normal completion path it is designed to observe**, subject to return-value type conditions if the tool supports corresponding binding/filtering. If an inner advice already turned the result into an error, outer after-returning may not run; an after-throwing flow may then trigger at the appropriate layer.

In this article's examples, "after returning" is used in the general sense; exact placement and interaction with other advices depend on the AOP system.

## 5. Error in after-throwing advice: losing track of the original exception

An after-throwing advice is typically used to record incidents:

```text
BusinessOperation -> throw OriginalFailure
                         |
                         v
                    After throwing advice
                         |
                         +-- recorded ok ----------> rethrow OriginalFailure
                         |
                         +-- itself throws AuditFailure
                                           |
                                           v
                                  Caller sees AuditFailure
                                  (if OriginalFailure not preserved)
```

If the advice completes normally, the after-throwing model usually lets the original exception **continue propagating** per tool semantics. However, if the advice itself throws a new error, the error observed at the outer boundary may differ.

Pseudocode:

```text
afterThrowing operation(error):
    auditSystem.record(error)  // this operation can throw AuditFailure
```

When `auditSystem.record` fails, we have **two problems**: the business error `OriginalFailure` and the audit system error `AuditFailure`. Without a design for preserving causes, the caller or observability system sees only the latter.

### 5.1. After-throwing does not mean "authorized to swallow errors"

In many AOP models, after-throwing advice serves to **observe** the failure branch; it does not turn an error into a successful return. Intentionally catching and converting an error into a fallback result typically requires an **around advice** or an error-handling layer authorized to control continuation.

Do not assume simply writing `return` inside an error-advice body turns the original method into a success. Handling depends on the advice type and tool contract.

### 5.2. Which error takes priority?

If this is **optional telemetry**, you may want to keep `OriginalFailure` as the primary error and record `AuditFailure` as a secondary error. If auditing is **mandatory** such that without a log the entire operation must fail, the policy outcome may differ. Design upfront rather than letting an incidental error in advice dictate priority.

## 6. Error in after/finally advice: the "new" can mask the "old"

An after/finally advice generally aims to clean up or record when the observed part completes. Yet **`finally` does not grant license to throw unchecked, uncontrolled errors**.

Ordinary Java example:

```java
static void example() {
    try {
        throw new IllegalArgumentException("original");
    } finally {
        throw new IllegalStateException("cleanup");
    }
}
```

This is an **illustrative snippet**, not a standalone program. If run, the caller receives `IllegalStateException("cleanup")`; `IllegalArgumentException("original")` is masked unless saved elsewhere.

The same can happen when post-completion advice throws an exception while releasing resources, shipping logs, or updating state.

Scenario table:

| Business part | Completion advice | Possible observed outcome |
| --- | --- | --- |
| Returns normally | No error | Caller receives successful result |
| Returns normally | Throws `CleanupFailure` | Caller receives error from advice |
| Throws `OriginalFailure` | No error | Caller receives original error |
| Throws `OriginalFailure` | Throws `CleanupFailure` | Last error can mask original error |
| Did not start because before failed | Outer advice has finally | Outer advice may run during unwinding |

**Note:** "after/finally advice" in an AOP tool and Java's `finally` block can differ in the **boundaries** they surround. Therefore, the last row depends on which advice already triggered and which wrapping layer it belongs to. There is no general promise that every after advice runs if another before advice already prevented reaching the interception point.

### 6.1. Cleanup can also have side effects

A lock-releasing advice can throw due to infrastructure issues. If cleanup must complete to maintain system invariants, you cannot simply "ignore exceptions to keep logs clean." Classify severe errors and build an appropriate recovery contract.

The common thread remains **preserving causal information** and not burying fail-open/fail-closed decisions inside an arbitrary `catch`.

## 7. Around advice can alter the entire exception path

Around advice controls forwarding to the selected part per tool semantics: continuing (`proceed`), catching errors, altering return values, or skipping forwarding.

Tool-neutral pseudocode:

```text
around selectedOperation(context):
    beforeWork(context)
    try:
        result = proceed(context)
        afterSuccessWork(context, result)
        return result
    catch error:
        afterFailureWork(context, error)
        throw error
    finally:
        finalWork(context)
```

This is **AOP pseudocode**, not standalone Java. In the code above, `catch` also covers `afterSuccessWork`; if after-success itself throws, `catch` catches that error too. Invoking `afterFailureWork` therefore **does not prove the caught error originated from the original business logic**.

This is an important trap when programming around advice.

### 7.1. Distinguish error sources by boundary

If policy requires `afterFailureWork` to run only when the **continued part** fails, pseudocode must split the `try/catch` scope:

```text
around selectedOperation(context):
    beforeWork(context)
    try:
        result = proceed(context)
    catch operationError:
        afterFailureWork(context, operationError)
        throw operationError

    afterSuccessWork(context, result)
    return result
```

The second version distinguishes `proceed` errors from errors in `afterSuccessWork`. Of course, `proceed` may include **inner-layer advices**, not necessarily just the original business body. Finer attribution requires observing the right boundary.

### 7.2. Swallowing errors to return a fallback only when permitted by contract

Pseudocode:

```text
around queryOperation(context):
    try:
        return proceed(context)
    catch KnownTransientReadError:
        return cachedFallback
```

This can be a valid strategy for a read operation with an explicit fallback. For payments, data updates, or permission grants, however, converting exceptions into `success` can mislead the caller and break business contracts.

Questions that must be answered: which errors are recoverable, does the fallback match the expected type/meaning, have side effects already occurred, and does the caller need to know about the incident?

## 8. Runnable Java 17 example: six exception paths

Plain Java has no built-in aspect syntax. To observe the effects of advice errors deterministically, the example uses a **hand-written interceptor** with functions serving before/after-returning/after-throwing/finally roles. It illustrates **control flow**, not an implementation of a specific AOP language, and has no automatic pointcuts or weaving.

Create file `AdviceExceptionDemo.java`:

```java
public class AdviceExceptionDemo {
    interface Service {
        String process(String mode);
    }

    static final class BusinessService implements Service {
        @Override
        public String process(String mode) {
            System.out.println("business:" + mode);
            if ("business-fail".equals(mode) || "audit-fail".equals(mode)) {
                throw new IllegalArgumentException("business failed");
            }
            return "OK:" + mode;
        }
    }

    static void before(String mode) {
        System.out.println("before:" + mode);
        if ("before-fail".equals(mode)) {
            throw new SecurityException("blocked by advice");
        }
    }

    static void afterReturning(String mode, String result) {
        System.out.println("afterReturning:" + mode);
        if ("after-return-fail".equals(mode)) {
            throw new IllegalStateException("after failed");
        }
    }

    static void afterThrowing(String mode, RuntimeException original) {
        System.out.println("afterThrowing:" + mode
                + ":" + original.getClass().getSimpleName());
        if ("audit-fail".equals(mode)) {
            throw new IllegalStateException("audit failed");
        }
    }

    static void afterFinally(String mode) {
        System.out.println("finally:" + mode);
        if ("cleanup-fail".equals(mode)) {
            throw new IllegalStateException("cleanup failed");
        }
    }

    static String intercepted(Service target, String mode) {
        try {
            before(mode);

            String result;
            try {
                result = target.process(mode);
            } catch (RuntimeException original) {
                afterThrowing(mode, original);
                throw original;
            }

            afterReturning(mode, result);
            return result;
        } finally {
            afterFinally(mode);
        }
    }

    public static void main(String[] args) {
        Service service = new BusinessService();
        String[] modes = {
                "ok", "before-fail", "business-fail",
                "after-return-fail", "audit-fail", "cleanup-fail"
        };

        for (String mode : modes) {
            System.out.println("case:" + mode);
            try {
                String result = intercepted(service, mode);
                System.out.println("caller:result:" + result);
            } catch (RuntimeException error) {
                System.out.println("caller:error:"
                        + error.getClass().getSimpleName()
                        + ":" + error.getMessage());
            }
        }
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac AdviceExceptionDemo.java
java AdviceExceptionDemo
```

Expected output:

```text
case:ok
before:ok
business:ok
afterReturning:ok
finally:ok
caller:result:OK:ok
case:before-fail
before:before-fail
finally:before-fail
caller:error:SecurityException:blocked by advice
case:business-fail
before:business-fail
business:business-fail
afterThrowing:business-fail:IllegalArgumentException
finally:business-fail
caller:error:IllegalArgumentException:business failed
case:after-return-fail
before:after-return-fail
business:after-return-fail
afterReturning:after-return-fail
finally:after-return-fail
caller:error:IllegalStateException:after failed
case:audit-fail
before:audit-fail
business:audit-fail
afterThrowing:audit-fail:IllegalArgumentException
finally:audit-fail
caller:error:IllegalStateException:audit failed
case:cleanup-fail
before:cleanup-fail
business:cleanup-fail
afterReturning:cleanup-fail
finally:cleanup-fail
caller:error:IllegalStateException:cleanup failed
```

### 8.1. Why do the six cases produce different outcomes?

| Case | Did business code run? | Error source (if any) | Caller receives |
| --- | --- | --- | --- |
| `ok` | Yes | None | Result `OK:ok` |
| `before-fail` | **No** | Before advice | `SecurityException` |
| `business-fail` | Yes | Business logic | `IllegalArgumentException` |
| `after-return-fail` | Yes, and returned internally | After-returning advice | `IllegalStateException` |
| `audit-fail` | Yes, and threw original error | After-throwing advice | `IllegalStateException` replacing original error |
| `cleanup-fail` | Yes, and returned internally | Finally advice | `IllegalStateException` |

Notice `finally:before-fail`: in the example, **the entire `intercepted` function is wrapped by one Java `finally` block**, including `before`. Do not infer from this that every after/finally advice in every AOP engine runs when another before advice throws; each advice type has its own boundary.

Similarly, `afterThrowing` in this code catches only exceptions from `target.process`, not exceptions from `afterReturning`. This is a **clear boundary design to illustrate error sources**; layering in a real AOP engine depends on its model and precedence order.

### 8.2. Why did `audit-fail` lose the original error?

In `afterThrowing`, we deliberately threw `new IllegalStateException("audit failed")` without **preserving a link** to `original`. Then `throw original` inside `intercepted` could not execute because the advice threw first.

In a real system, losing the link to `IllegalArgumentException("business failed")` makes incident investigation harder. Never build production handling on this trace-losing pattern; it is a **counter-example to demonstrate the harm**.

### 8.3. What should not be inferred from the example?

Do not claim every before/after/around advice uses the exact order or syntax of the Java functions above. The example solely illustrates **equivalent control blocks** and how Java propagates exceptions through `try/catch/finally`. To know the exact behavior of an AOP tool, check that tool's join point kinds, advice syntax, precedence, checked exception rules, and weaving scope.

## 9. Distinguishing "throw", "rethrow", "wrap", "suppress", and "swallow"

When advice encounters an exception, there are several ways to handle it. Use these names accurately:

| Approach | Behavior | Risk / meaning |
| --- | --- | --- |
| **Throw new** | Creates a new error from advice | Caller may see advice error instead of original error |
| **Rethrow original** | Rethrows the same original exception object | Preserves original type and cause; does not necessarily preserve all context |
| **Wrap with cause** | Creates new exception whose `cause` is the original exception | Changes error contract while still linking root cause |
| **Add suppressed** | Attaches secondary error to primary error | Preserves root-cause priority and secondary error info |
| **Swallow** | Catches error and ignores it | Can turn an error into false success or erase incident traces |
| **Return fallback** | Turns error into fallback result | Valid only if contract and safety allow |

Standalone Java snippet within a method scope:

```java
try {
    runOriginal();
} catch (RuntimeException original) {
    throw new IllegalStateException("operation failed", original);
}
```

This is an **illustrative snippet**, assuming a `runOriginal()` method exists. The caller receives `IllegalStateException`, while `getCause()` points to the original error. Wrapping intentionally changes the exception type, so it requires a clear reason.

**A technical distinction:** `Throwable.addSuppressed(secondary)` **does not** change the primary error's cause and **does not** rethrow automatically; it only attaches diagnostic data. You still must rethrow the primary error if that is the desired contract.

## 10. Preserving the original error when observation work fails

When business logic already failed and auxiliary logging/auditing advice also fails, there are usually two goals:

1. Do not let the auxiliary error **mask the root cause**.
2. Do not lose the fact that the auxiliary system also failed.

A general strategy:

```text
try:
    performOriginal()
catch original:
    try:
        reportFailure(original)
    catch reportingError:
        attachSecondaryError(original, reportingError)
    throw original
```

This is **pseudocode**, to be adapted to policies and tools.

In Java, this can be illustrated with the following function (auxiliary snippet, not a standalone program):

```java
static void callPreservingPrimary() {
    try {
        throw new IllegalArgumentException("original failed");
    } catch (RuntimeException original) {
        try {
            throw new IllegalStateException("audit failed");
        } catch (RuntimeException audit) {
            original.addSuppressed(audit);
        }
        throw original;
    }
}
```

The caller receives `IllegalArgumentException`; `getSuppressed()` contains `IllegalStateException` from auditing. Recording suppressed exceptions is a design decision: do not treat every auxiliary failure as safe to proceed with, especially when security or mandatory compliance auditing requires rejecting the activity.

### 10.1. Do not use overly broad catches for every situation

Catching `Throwable` indiscriminately can include critical errors that must never be turned into normal results; catching `Exception` too broadly can swallow error types for which the system lacks a recovery strategy.

Choose exception types compatible with the business contract and platform. Never use an empty `catch` merely to "keep the system running": it erases incident traces and can violate operational requirements.

### 10.2. Be careful when adding suppressed exceptions manually

Never suppress an exception onto itself; in Java, `addSuppressed` forbids self-suppression. Check relationships between error objects and avoid attaching the same error repeatedly.

In many cases, standard `try-with-resources` already supports suppressed exceptions for resource-closing failures: do not reimplement the mechanism manually unless you have genuinely different constraints.

## 11. Java 17 example on primary and suppressed exceptions

The standalone example below illustrates how **Java automatically preserves the primary error** when `AutoCloseable.close()` also fails. This is not an automatic aspect; the mechanism is useful for understanding how to manage cleanup errors coordinated by advice or business code.

Create `SuppressedExceptionDemo.java`:

```java
public class SuppressedExceptionDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() {
            System.out.println("cleanup:close");
            throw new IllegalStateException("close failed");
        }
    }

    public static void main(String[] args) {
        try (Resource resource = new Resource()) {
            System.out.println("business:run");
            throw new IllegalArgumentException("business failed");
        } catch (RuntimeException error) {
            System.out.println("caller:primary:"
                    + error.getClass().getSimpleName()
                    + ":" + error.getMessage());

            for (Throwable secondary : error.getSuppressed()) {
                System.out.println("caller:suppressed:"
                        + secondary.getClass().getSimpleName()
                        + ":" + secondary.getMessage());
            }
        }
    }
}
```

Run:

```bash
javac SuppressedExceptionDemo.java
java SuppressedExceptionDemo
```

Output:

```text
business:run
cleanup:close
caller:primary:IllegalArgumentException:business failed
caller:suppressed:IllegalStateException:close failed
```

When an error occurs inside the `try` body, Java's `try-with-resources` mechanism **preserves the primary exception** and attaches the resource-closing error as suppressed. A manual `finally` throwing a new error does not do this automatically.

**Lesson for aspects:** if advice performs cleanup that can fail, proactively design a policy specifying **which error is primary**, **which error is secondary**, and **what the caller should see**. Do not assume every AOP engine automatically manages suppressed exceptions like `try-with-resources`.

## 12. Checked and unchecked exceptions when advice intervenes

Java distinguishes **checked exceptions** (normally must be declared or handled) and **unchecked exceptions** (`RuntimeException` and subclasses; `Error` is another unchecked branch). This affects what an advice is permitted to throw across a join point.

Example:

```java
interface Lookup {
    String find(String id);
}
```

If `find`'s signature does not declare a checked exception such as `java.io.IOException`, injecting an advice that throws that checked exception across the same boundary **may be invalid or transformed/wrapped** depending on the AOP language, weaving tool, proxy, and method contract.

Some AOP languages enforce rules checking that **advice's checked exceptions** are compatible with the join point signature. Some reflection-based proxy mechanisms have specific rules wrapping undeclared checked exceptions. Thus **there is no general rule** that any advice can throw any checked exception and have the caller see it in its original form.

Recommendations:

- Do not let telemetry-only advice unexpectedly introduce checked exceptions into a published API.
- When wrapping errors into unchecked exceptions, preserve `cause` where appropriate and document the contract change.
- When business-control advice is authorized to reject operations, use a stable error type understood by the caller.
- Test under the actual weaving/interception mechanism, not only with simulated Java helpers.

### 12.1. Why does `Error` need separate treatment?

Environment-level errors such as out-of-memory or linkage errors are not normal business exceptions. Do not apply `catch(Throwable)` to silently turn everything into success. Handling must respect process viability and platform contracts.

## 13. Multiple aspects and precedence: who sees whose error?

When multiple advices apply at the same join point, visualize **surrounding layers**:

```text
Caller
   |
   v
OuterAudit.around
   |
   v
InnerMetrics.around
   |
   v
BusinessOperation
   |
   v
InnerMetrics finishes
   |
   v
OuterAudit finishes
   |
   v
Caller
```

In a configuration with this order:

```text
OuterAudit(InnerMetrics(BusinessOperation))
```

If `InnerMetrics` throws `MetricFailure` after business logic returns a result, `OuterAudit` can observe `MetricFailure` as an error of the `proceed` it wraps, **even though the business body succeeded**.

Conversely, if `OuterAudit` throws an error after the inner layer returns, an advice sitting completely inside cannot automatically observe an event occurring later in the outer layer.

From this:

1. An after-throwing advice at an **outer boundary** can observe advice errors from an inner layer, depending on actual ordering.
2. Do not conclude "after-throwing fired ⇒ original business failed."
3. Advice ordering can affect which error is observed and whether the original body even runs.
4. Verify the tool's specific precedence rules; declaration order in a file is not always the effective order.

### 13.1. When two advices both throw errors

Suppose business throws `B`, inner advice throws `I`, and outer advice throws `O`. If each layer replaces the propagating exception with its own, the caller may ultimately see only `O`. However, if layers preserve `cause` or suppressed exceptions, the error chain can retain `B` and `I`.

Do not guess a fixed order for all advice types; sketch the chain around the selected point and test each exit path.

## 14. Retries and advice errors: risk of duplicating side effects

An around advice might retry `proceed` on error:

```text
around operation:
    try:
        return proceed()
    catch TemporaryFailure:
        return proceed()
```

This is pseudocode; the concrete mechanism must allow calling `proceed` again.

However, if the first error **occurs after business completed**—for instance, from after-returning metrics of an inner advice—retrying at an outer layer can re-invoke **the entire chain**, including business logic that already had side effects.

Money transfer example:

```text
Attempt 1: transfer succeeds -> advice fails recording metric
Retry around chain
Attempt 2: transfer executes a second time
```

This is a major hazard: **a technical error in advice does not prove the business operation is safe to retry**.

You need:

- Error classification by **source** and **phase**.
- Restricting retries strictly to operations confirmed safe to retry.
- Idempotency keys and deduplication mechanisms when side effects exist.
- Attempt limits and backoff policies as needed.
- Tests for "business succeeded yet advice failed," not only "business threw error."

## 15. Transactions and atomicity: advice errors do not equal rollback

Errors occurring in advice can cross transaction boundaries, yet their impact depends on how the application manages transactions:

- Advice fails **before** work starts: business logic has not run.
- Advice fails **inside** an open transaction: may cause the transaction to be marked failed if the transaction mechanism and error handling dictate so.
- Advice fails **after commit** or after external systems confirmed: data may already persist, regardless of the caller receiving an exception.
- Advice writing audits to a **separate data store** may not participate in the same transaction as business data.

There is no universal AOP guarantee that throwing `RuntimeException` from advice automatically undoes every change, especially for network I/O, emails, queues, or distributed systems.

If consistency between business logic and auditing is required, design transaction boundaries, outbox patterns, or reliable coordination rather than relying on throwing an exception.

## 16. Synchronous and asynchronous call paths have different error boundaries

For synchronous functions, advice can throw an error before the method returns and the caller catches it directly at the call site.

For functions returning a future or handle:

```text
Caller -> startTask() -> Future returned
                         |
                         +-- actual work runs later
                             -> Future success / failure
```

Different scenarios:

1. **Before advice throws synchronously:** `startTask()` may not return a future.
2. **After-returning advice throws:** the original method may already have created/scheduled the work, yet the caller does not receive the future as expected.
3. **Async work fails later:** the error may be stored in the future/completion state, not exiting directly at method return.
4. **Advice or callback attached to completion throws:** the stage's status depends on how the callback connects to the pipeline and library contracts.

Do not assume an after-throwing advice on **method execution of the future-creating method** will see errors occurring later in the task. Pick an appropriate completion boundary and handle context propagation across threads/tasks.

### 16.1. Errors inside observation callbacks

A callback logging future failures can itself throw an error. Depending on the specific async API, it may cause **a new completion stage** to fail or follow callback rules. The key is not mixing callback errors with the original task's error.

When testing, keep `taskId`, task errors, and observability errors separate. Draw conclusions only after checking which stage the caller actually awaits/receives.

## 17. Designing an aspect's exception contract

An aspect reused in many places should have a written error policy rather than letting auxiliary logic improvise ad hoc.

### 17.1. Suggested policy matrix

| Concern | If advice fails | Testing focus |
| --- | --- | --- |
| Optional metrics | Can record secondary error and preserve business error/result | Broken metrics do not alter contract |
| Diagnostic logging | Limit impact; never log sensitive data | Logger fails or disk full |
| Mandatory auditing | Follow defined fail-closed/fail-open policy | Reject at right boundary without masking errors |
| Access control | Proactively reject when conditions fail | Target does not run |
| Resource cleanup | Do not lose root cause if one already exists | Primary/suppressed/cause |
| Retry | Retry only classified errors and safe operations | Business succeeded yet post-advice failed |
| Exception translation | Intentional conversion preserving cause | Caller receives exact expected type |

The table is not a mandatory rule set for every system. For instance, mandatory audit data may prohibit dropping records; ignoring audit failures would violate policy there.

### 17.2. What should the caller's contract state?

API documentation or system design should clarify:

- Which errors can come from business conditions versus infrastructure.
- Upon receiving an error, whether side effects may have occurred and how to check state.
- Whether the caller may retry, and if so, which idempotency key to use.
- How the original error is preserved via `cause`, suppressed exceptions, error codes, or trace IDs.
- Under which conditions advice can proactively reject the operation.

If the caller cannot distinguish "never ran" from "already ran yet post-processing failed," the system easily suffers dangerous retry behavior.

## 18. Recording exceptions safely and usefully

An error-recording aspect should gather enough data for tracing without causing unnecessary secondary errors.

Information usually helpful:

- Join point kind and signature of the selected point.
- A correlation ID matching the request/task.
- Error phase: before, business/proceed, after returning, after throwing, finally.
- Exception type and message stripped of sensitive data.
- Cause and suppressed exceptions where appropriate.
- Side-effect status when the system can confirm it.
- Timestamp and invocation identifier.

Do not call `toString()` on all parameters/objects in an error-handling advice: `toString()` itself can throw exceptions, leak sensitive data, or trigger extra I/O. Even logging requires defensiveness commensurate with system criticality.

### 18.1. Do not cause recursive logging errors through pointcuts

If error-handling advice calls a logger that itself matches the active pointcut, the following chain can occur:

```text
business fails
   -> error advice
       -> logger.log()
           -> same pointcut
               -> error advice / logger...
```

Define pointcut scope and reentrancy prevention. The safeguard must not be a careless global flag, as it could disable advice for other invocations running concurrently.

## 19. How to test exception impact of advice

Do not test only "did advice run" or "did caller receive an exception." Verify **right source**, **right business execution count**, **right order**, and **right causal info**.

| Case | Does business run? | What caller must receive per contract |
| --- | --- | --- |
| Normal before, business succeeds | Once | Business result |
| Before intentionally throws | No | Rejection error of right type |
| Unintended logging error in before | Per policy | No lost info and no arbitrary contract breakage |
| Business throws | Once | Original error or error with original cause |
| After-returning throws | Business already ran | Distinguish post-processing error from business failure |
| After-throwing throws new error | Business already failed | Cause/suppressed preserved if policy requires |
| Finally throws after success | Business already ran | Identify cleanup as error source |
| Finally throws when business also failed | Business already failed | Preserve primary error and secondary error |
| Two aspects both match | Per advice chain | Clear ordering and error object |
| Around swallows error | Business may have failed | Accept only contracted fallbacks |
| Around retries | Potentially multiple times | No unintended duplicate side effects |
| Async task fails after return | Work runs later | Exact completion boundary |

### 19.1. Testing business execution count

Use a counter or fake target to verify:

- Before advice rejects: **0 times**.
- After-returning advice throws: **1 time** before caller receives the error.
- Retry advice: confirm `proceed`/original execution count matches policy.
- Advice chain blocked externally: inner advice may not have run, even though its technical pointcut matched.

### 19.2. Testing primary/cause/suppressed

Do not compare only messages. Inspect:

```java
error.getClass()
error.getCause()
error.getSuppressed()
```

These are **three illustrative calls**, not a standalone Java snippet. For cases requiring preservation of the original error, use `assertSame`/identity checks or verify the exact cause chain, rather than only searching for a text string in logs.

### 19.3. Testing unintervened paths

If an aspect should apply only to `PaymentService.pay()`, include negative cases verifying it does **not** apply to helpers, loggers, internal methods, or components outside the policy. Overly broad matching can let an advice error propagate to unrelated subsystems.

### 19.4. Testing multiple threads

If advice stores `currentError` in a shared variable, two concurrent invocations can overwrite each other. Ensure errors, correlation IDs, and processing timestamps stay bound to **the exact invocation**, never unintentionally shared.

## 20. Misconceptions to avoid

**"Advice runs additionally so it cannot affect the outcome."** False. An exception from advice can be the final exception the caller sees.

**"If business returns normally, the caller always receives success."** False when after-returning/finally advice throws or around advice alters the result.

**"Caller receiving an exception means business rolled back."** Not automatically. Side effects, transactions, and external I/O have their own boundaries.

**"After-throwing advice definitely sees every error in the application."** No. It applies only at selected join points and boundaries, per error type/advice type and tool capabilities.

**"An exception seen in after-throwing definitely came from business logic."** No. An inner-layer advice may be the error source.

**"Using `finally` automatically preserves the original exception."** Not with ordinary `finally` if cleanup throws; `try-with-resources` has its own suppressed mechanism.

**"Catching all errors in around and returning null is safe."** No. It can break return type contracts, hide incidents, and mislead the caller.

**"Retrying on any error is always fine."** No. Post-processing advice errors can happen after business logic already succeeded.

**"Checked exceptions from advice always pass to the caller like unchecked exceptions."** Cannot be assumed. Java and AOP tools impose their own limits/contracts.

**"One success case suffices to prove error handling is right."** No. Test before-fail, business-fail, post-processing-fail, cleanup-fail, and multi-aspect combinations.

## 21. Exercises for analyzing exception flows

### Exercise 1 — Before throws error

`before` checks permissions and throws `AccessDenied`; business has not been called. What does the caller catch and what is the business execution count?

**Suggested answer:** caller receives the error from before (or an error converted by an outer advice per contract); business is invoked **0 times** if the error blocks before forwarding.

### Exercise 2 — After-returning throws error

`placeOrder` saved the order successfully, yet after-returning throws `MetricsFailure`. What should the caller do before retrying?

**Suggested answer:** verify order status and require idempotency. Do not assume no order exists merely because the caller received an error. Error model design should distinguish post-processing errors.

### Exercise 3 — Two consecutive exceptions

Business throws `IllegalArgumentException("B")`; after-throwing advice throws `IllegalStateException("A")` with no cause. What does the caller see?

**Suggested answer:** in a chain assuming advice errors propagate outward, the caller sees `IllegalStateException("A")`; error B may be masked. Using `new IllegalStateException("A", original)` allows the caller to trace B via `getCause()`.

### Exercise 4 — `finally` masks error

A `finally` throws `CleanupError` while `OriginalError` is propagating. Without a preservation mechanism, which error reaches the caller?

**Suggested answer:** in ordinary Java `finally`, the new cleanup error can replace the propagating error. Design primary/suppressed/cause if both must be kept.

### Exercise 5 — Around catch too broad

An around advice writes `try { proceed(); logSuccess(); } catch (Exception e) { logBusinessFailure(e); }`. If `logSuccess` throws an error, what goes wrong?

**Suggested answer:** `catch` also catches `logSuccess`'s error, causing the system to misclassify an advice error as a business error. Narrow the catch scope or attribute error sources explicitly.

### Exercise 6 — Dangerous retry

An outer advice retries the entire `proceed` on error. Business completes, and an inner advice throws when emitting a metric. What can happen?

**Suggested answer:** the outer retry can execute business logic a second time, creating duplicate side effects. Classify errors and implement idempotency.

### Exercise 7 — Asynchronous error

A `startTask()` method returns a `Future` normally; the task completes with an error later. Is after-throwing advice on method execution guaranteed to see the task error?

**Suggested answer:** no. It observes the method return/throw boundary; the task's error may reside inside the Future and surface at later completion.

## 22. Checklist for designing exception-safe advice

- [ ] Documented which error types the advice can throw and under what policy.
- [ ] Distinguished errors from before, business/proceed, after-returning, after-throwing, and cleanup.
- [ ] Identified when business logic may already have produced side effects.
- [ ] Specified which error is primary when multiple layers fail together.
- [ ] Established a policy to keep cause/suppressed rather than accidentally masking original errors.
- [ ] No broad catches or error swallowing without a recovery contract.
- [ ] Do not retry operations with side effects merely due to post-processing errors.
- [ ] Checked checked-exception limits per AOP tool and Java signatures.
- [ ] Defined ordering and boundaries when multiple aspects match together.
- [ ] Tested success, before-fail, business-fail, after-fail, and finally-fail paths.
- [ ] Checked call paths outside weaving scope or bypassing proxies if applicable.
- [ ] Checked concurrency, reentrancy, and asynchrony contexts where relevant.
- [ ] Telemetry does not accidentally expose sensitive data or break business operations.
- [ ] Caller has guidance when receiving errors where side effects may already have happened.

## 23. Conclusion

**Advice can change the observable outcome of a call by throwing exceptions, even when the original business code throws none.** Where it arises determines impact: before the operation can prevent the original body from running; after returning can turn success into failure; on the error branch or during cleanup can mask the original exception.

Using AOP safely requires **defining clear boundaries**, **preserving root causes where appropriate**, **classifying errors by source**, **controlling retries and side effects**, and **testing the entire advice chain**, not just testing each method in isolation. That is the difference between an aspect that merely looks convenient on a diagram and an aspect reliable in a real production system.

### References for verifying a specific AOP tool's semantics

- [AspectJ Programming Guide — Advice](https://eclipse.dev/aspectj/doc/released/progguide/semantics-advice.html)
- [AspectJ Programming Guide — The AspectJ Language](https://eclipse.dev/aspectj/doc/latest/progguide/language.html)

The links above help look up definitions and limits of a concrete tool. The diagrams and plain Java examples in this article explain **general AOP principles**, without implying every AOP engine shares the same API or execution order.
