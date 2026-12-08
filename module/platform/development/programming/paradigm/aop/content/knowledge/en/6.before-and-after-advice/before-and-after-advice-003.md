# Advice on Exceptions and Error Context

## 1. Why is exception-handling advice core to AOP?

In Aspect-Oriented Programming (**AOP**), **advice** is behavior combined at **join points** selected by a **pointcut**. Many cross-cutting policies must react differently between two outcomes:

- Method **returns normally**: increment success counts, measure duration, close the trace with status OK.
- Method **ends with an exception**: record a failure event, attach the error type, clean up context, and preserve the error so the caller decides how to handle it.

The advice type commonly called **after-throwing advice** or **advice on throwing an exception** serves the second case. This is a general AOP concept; **syntax names, join point kinds, ability to access the exception, and ordering semantics among advices depend on the language/tool**. Do not infer that all AOP systems share the same API.

After this lesson, you will be able to:

1. Distinguish **before**, **after-returning**, **after-throwing**, **after/finally**, and **around** across both success and failure completion flows.
2. Determine when an exception actually **escapes the join point** versus when it is caught and handled inside the target.
3. Read error context: exception type, message, cause, suppressed exceptions, join point, arguments, correlation ID, and trace information; distinguish what should and should not be logged.
4. Write error-observing advice that **does not swallow errors, change their type, or mask the original error** outside a declared intent.
5. Explain limits of proxies, reflection, weaving, and where errors occur in a multi-advice chain.
6. Distinguish a method that **throws an exception immediately** from an asynchronous API that **returns a handle and fails later**.
7. Run a Java 17 example demonstrating after-throwing, cleanup, checked exceptions, and runtime exceptions.

## 2. Basic model: join point and exception path

Suppose a `send()` method is selected by a pointcut. Simplified possible states:

```text
caller
  |
  v
before advice
  |
  v
target.send()
  |
  +---- returns normally ----------> after-returning advice
  |                                   |
  |                                   v
  |                              after/finally
  |
  +---- throws exception outward --> after-throwing advice
                                      |
                                      v
                                 after/finally
                                      |
                                      v
                            caller receives exception
```

This diagram illustrates **trigger conditions**, not a fixed order among multiple aspects in all tools. An individual advice may run at multiple points, an *around* advice may wrap various calls, and actual ordering depends on the engine's precedence rules.

### 2.1. Easily confused advice types

| Behavior type | Occurrence condition | Practical value |
| --- | --- | --- |
| **Before** | Before the join point proceeds into the intercepted part, if selected. | Open trace, mark start, attach correlation ID. |
| **After returning** | The selected point **completes normally**. | Record success, inspect result details if tool supports it. |
| **After throwing** | The selected point **ends with an escaping exception**, often filterable by error type. | Count errors, record error metadata, mark span failed. |
| **After/finally** | The point ends by returning **or** throwing per tool semantics. | Clean up resources/context; record total duration for both success/failure. |
| **Around** | Surrounds the selected part, able to call `proceed` or equivalent. | Coordinate before/after, catch exceptions, decide intentional continuation. |

The name `after throwing` describes **the outcome observed by the join point**. It does not mean the advice runs only when a `throw` statement appears directly in the target's source. A method may call a library that throws an error, and that error escapes through the method; conversely, a method may `throw` and then `catch` and handle it successfully before returning.

### 2.2. Important example: exception caught inside target

```java
String load() {
    try {
        return readRemote();
    } catch (java.io.IOException ex) {
        return "cached";
    }
}
```

If `readRemote()` throws `IOException` but `load()` catches the error and returns `"cached"`, then **the method execution of `load()` completes normally**. After-throwing advice attached to **execution of `load()`** will typically not see `IOException` escaping. After-returning advice for `load()` may run.

A tool supporting join points at **execution of `readRemote()`**, **call to `readRemote()`**, or **exception handlers** can observe a different event if the corresponding pointcut and weaving are configured. This is why you must specify the **join point kind** rather than vaguely stating "advice will see every exception occurring inside the function."

### 2.3. What if before advice throws an exception?

For example, a before advice validates or logs and then throws an error **before the target starts**. The caller may see the call fail even though the target did not run. However, after-throwing advice attached strictly to **target execution** and an outermost advice in the chain may see different failure points. Ordering and coverage determine which advice runs when another advice fails.

Do not claim "every after-throwing advice definitely catches every error in the chain." Sketch the advice layers and test on the real engine.

## 3. Error types and states to distinguish

### 3.1. Errors from the target

These are errors raised inside business code or by functions the target calls, and **not handled before exiting the join point**.

Example:

```java
void dispatch(String id) {
    if (id == null) {
        throw new IllegalArgumentException("missing id");
    }
    // process
}
```

Observing advice can record `IllegalArgumentException`, yet should not override the caller's business handling decision. If the error type must be converted, there should be a published contract regarding the type and cause information.

### 3.2. Errors from the advice itself

Calling `metrics.recordFailure(ex)` may throw an exception if the metrics backend fails. If the advice throws a new error when the target already threw an earlier one, the caller risks seeing only the **telemetry system's error**, masking the original error.

Therefore, establish a clear policy:

- **Best-effort observability:** logging/metric errors generally must not alter the business outcome; they can be caught and reported via a controlled fallback channel.
- **Mandatory policy:** an audit event that must be durably stored may require failing if writing fails; this is a decision affecting contracts, transactions, and data guarantees.
- **Do not swallow the original error:** advice must not silently return normally unless a recovery feature is intentionally designed and tested.

### 3.3. Errors from the interception mechanism

Failures when creating proxies, looking up methods, resolving metadata, weaving bytecode, loading classes, or evaluating pointcuts are not necessarily target errors. Grouping all exceptions into the same "business operation failed" bucket skews metrics and diagnostics.

For example, with Java reflection, `Method.invoke` uses `InvocationTargetException` to wrap exceptions thrown by the target method. If the reflection call fails **before entering the target**, the error type may differ. Advice needs to know which error source it is observing to avoid mis-unwrapping causes or misreporting.

### 3.4. Asynchronous errors

An API may return a `CompletableFuture`/promise immediately without throwing, and then the future completes with failure. **Method return** and **work completion** are two distinct milestones:

```text
method submit() returns CompletableFuture -> normal return
                                          -> task runs later
                                          -> future completes exceptionally
```

An after-throwing advice placed at **execution of `submit()`** does not automatically observe failures occurring later in the future. Recording end-to-end failures requires hooks/callbacks at the completion event, handling cancellation and wrapping exceptions according to the asynchronous abstraction in use.

## 4. After-throwing semantics: selecting by outcome and error type

### 4.1. Distinguishing "throw occurred" from "throw escaped"

A `throw` can be handled right inside the target:

```java
int parseOrDefault(String value) {
    try {
        return Integer.parseInt(value);
    } catch (NumberFormatException ex) {
        return 0;
    }
}
```

`parseOrDefault("xyz")` still **returns 0 normally**. After-throwing advice on the execution of `parseOrDefault` should not record "this method threw `NumberFormatException` outward." If you want to count fallback occurrences, add an explicit signal in the handling logic or observe another suitable join point if supported by the tool.

In models that have *exception handler join points*, the catch point is a distinct point kind; it is not synonymous with after-throwing across the entire execution.

### 4.2. Filtering exceptions by type

Many AOP systems support conditions so advice reacts only to a specific exception type or inheritance hierarchy:

```text
join point: execution of operation
when throwing: IOException
advice: recordTechnicalFailure(...)
```

This is **pseudocode**, not universal syntax. Verify whether the filter mechanism uses subtype relationships or exact types only, and whether it supports binding the exception object.

If a method throws `IllegalArgumentException` while the pointcut/advice only accepts `IOException`, that advice may **not run**, even though the call still failed. From the absence of an after-throwing log, **you cannot infer the method succeeded**.

### 4.3. Which point does matching belong to: call, execution, or proxy invocation?

- **Method execution:** Tracks exceptions escaping execution of the body per supporting model.
- **Method call:** Tracks exceptions observed by a specific call site, if the tool supports call join points.
- **Proxy invocation:** Tracks exceptions passing through a wrapper/proxy handler; does not automatically cover calls bypassing the proxy.
- **Constructor / field / handler join point:** Usable only if the tool provides that exact point kind.

The same exception can pass through multiple selected points. If advice records metrics at both call and execution, a single business error can produce **multiple records**. Decide whether the metric counts **exceptions crossing a boundary**, **invocation failures**, or **logical operation failures**.

## 5. What does error context contain?

A good error record aids diagnostics without leaking data or unintentionally modifying behavior. Categorize it by source.

### 5.1. Join point context

Depending on tool capabilities, advice may have access to:

- **Kind:** method call, method execution, or other event.
- **Signature:** method name, declaring type, parameter/return types.
- **Target/this:** reference to the target object or the object receiving the call; these two concepts can differ at call sites or proxies.
- **Arguments:** parameters bound at the time the join point occurs.
- **Annotation/metadata:** markers, monitoring levels, or policies placed on the declaration.
- **Location:** source/bytecode location if the engine exposes positional info.
- **Timing:** start and end timestamps, retry counts, attempt IDs.

**Not every engine exposes all of these fields to advice.** Do not read a method name from a stack trace and assume it equals official join point metadata. Stack traces can change due to inlining, reflection, generated code, and debug symbol availability.

### 5.2. Exception context

In Java, commonly used fields include:

| Field | Meaning | Notes |
| --- | --- | --- |
| `ex.getClass().getName()` | Exception type name. | Typically suitable for error grouping with lower cardinality than free-form messages. |
| `ex.getMessage()` | Error message generated by code. | May contain private data, inputs, tokens, or paths. Filter/sanitize before recording. |
| `ex.getCause()` | Underlying exception linked to the current error. | May form a cause chain; guard against infinite loops when traversing custom structures. |
| `ex.getSuppressed()` | Secondary errors recorded alongside the primary error. | Important in cleanup/try-with-resources; does not replace the primary exception. |
| `ex.getStackTrace()` | Frames showing the runtime path leading to the Throwable. | Has performance cost and sensitive details; log selectively rather than dumping in full on every occurrence. |

A Throwable can be wrapped in multiple layers. Do not look only at the outer `getMessage()` and conclude the root cause; likewise, do not blindly strip every wrapper layer, because a wrapper class may be part of the **API contract**.

### 5.3. Business and tracing context

A useful error event typically needs:

- **Operation name:** a stable name for the observed operation.
- **Correlation/trace ID:** links logs belonging to the same request or task.
- **Attempt ID:** distinguishes each retry attempt within a single logical operation.
- **Result category:** validation, transient I/O, timeout, cancellation, or unclassified error.
- **Time / environment:** timestamp, service/module/version at necessary granularity.
- **Outcome:** success/failure/cancelled, **consistently defined**.

Do not store raw request bodies, passwords, API keys, payment cards, health records, or unnecessary identifying data. Use an allowlist for permitted metadata. If you must log an exception message, evaluate whether it might contain user input.

### 5.4. Thread-bound context does not automatically follow async tasks

A `ThreadLocal` correlation ID may work within the same thread, yet is not automatically guaranteed to propagate across executors, callbacks, or coroutines. Error advice on another thread can log missing trace IDs or retain stale context if lifecycle management is neglected. For async systems, design context propagation and cleanup according to your system's concurrency abstraction, testing success, failure, and cancellation paths alike.

## 6. Preserving errors: the most important principle for observational advice

### 6.1. Forward the original exception by default

In an advice meant solely for observation, the desired behavior is typically:

```text
try:
    return proceed()
catch error:
    recordErrorBestEffort(error)
    throw same error
```

The pseudocode above only conveys the idea. `proceed()`, exception binding, advice ordering, and rethrowing details depend on the tool.

If an aspect turns an `IOException` into a `RuntimeException` without an explicit contract, the caller may lose the ability to handle expected errors. If an aspect swallows the error and returns a default value, "success" metrics may increment even though the operation actually failed. If a method declares checked exceptions, any conversion must conform to Java's compile-time and runtime contracts.

### 6.2. Do not let logging mask the original exception

This is an *illustrative idea only*, not a standalone program:

```java
try {
    return proceed();
} catch (Throwable original) {
    try {
        recordError(original);
    } catch (RuntimeException telemetryFailure) {
        // Illustrative policy: ignore telemetry failure to preserve original error.
    }
    throw original;
}
```

In a real implementation, pay attention to which `Throwable` types can be thrown per the around advice contract and build mechanism. This snippet assumes `proceed` and the enclosing method allow throwing `Throwable`.

Do not arbitrarily catch every `Throwable` in application code and resume running normally. An `Error` in Java can indicate a critical failure such as out-of-memory; telemetry policies should avoid heavy allocations or complex operations in such states. Catching to **observe and immediately rethrow** is very different from **swallowing and recovering**.

### 6.3. Do not let `finally` alter the outcome unintentionally

```java
try {
    return compute();
} finally {
    cleanup();
}
```

If `compute()` throws an error and `cleanup()` also throws an error, the cleanup error can become the error observed by the caller, masking the compute error. Final advice carries a similar risk. For critical cleanup operations, design how to **prioritize the original error**, attach secondary errors, or ensure cleanup does not throw out-of-contract exceptions.

In Java, **try-with-resources** uses *suppressed exceptions* rules to preserve the primary error from the `try` body when closing a resource also fails. If you write similar around advice yourself, pay attention to `Throwable.addSuppressed` and edge cases; do not arbitrarily alter library semantics or blindly swallow all cleanup failures.

## 7. Java 17 practice: observing after-throwing and context via dynamic proxy

The following example uses a **Java JDK dynamic proxy** to simulate an interface-based AOP mechanism. The `@Observed` annotation is placed on an interface method. The handler selects calls through the proxy bearing that marker, printing behavior before, after returning, after throwing, and during cleanup.

**Limitation:** This is not a comprehensive AOP engine. The handler only intercepts calls **passing through the proxy** and inspects the interface `Method` for annotations. It does not intercept field access, constructors, direct calls to the target, or self-invocation.

Create file **`ErrorAdviceDemo.java`**:

```java
import java.io.IOException;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;

public class ErrorAdviceDemo {
    @Retention(RetentionPolicy.RUNTIME)
    @Target(ElementType.METHOD)
    @interface Observed { }

    interface Sender {
        @Observed
        String send(String id) throws IOException;
        String health();
    }

    static final class RealSender implements Sender {
        @Override
        public String send(String id) throws IOException {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("id required");
            }
            if ("NETWORK".equals(id)) {
                throw new IOException("remote unavailable");
            }
            System.out.println("TARGET send " + id);
            return "SENT " + id;
        }

        @Override
        public String health() {
            System.out.println("TARGET health");
            return "UP";
        }
    }

    static Sender observed(Sender target) {
        return (Sender) Proxy.newProxyInstance(
                Sender.class.getClassLoader(),
                new Class<?>[] { Sender.class },
                (proxy, method, args) -> {
                    boolean selected = method.isAnnotationPresent(Observed.class);
                    if (selected) {
                        System.out.println("ADVICE before " + method.getName());
                    }

                    try {
                        Object result = method.invoke(target, args);
                        if (selected) {
                            System.out.println("ADVICE returning " + method.getName());
                        }
                        return result;
                    } catch (InvocationTargetException wrapped) {
                        Throwable original = wrapped.getCause();
                        if (selected) {
                            System.out.println("ADVICE throwing "
                                    + original.getClass().getSimpleName()
                                    + ": " + original.getMessage());
                        }
                        throw original;
                    } finally {
                        if (selected) {
                            System.out.println("ADVICE finally " + method.getName());
                        }
                    }
                }
        );
    }

    public static void main(String[] args) throws IOException {
        Sender target = new RealSender();
        Sender proxy = observed(target);

        System.out.println("RESULT " + proxy.send("OK"));
        System.out.println("RESULT " + proxy.health());

        try {
            proxy.send("NETWORK");
        } catch (IOException ex) {
            System.out.println("CALLER IOException: " + ex.getMessage());
        }

        try {
            proxy.send("");
        } catch (IllegalArgumentException ex) {
            System.out.println("CALLER IllegalArgumentException: "
                    + ex.getMessage());
        }

        System.out.println("RESULT " + target.send("DIRECT"));
    }
}
```

Compile and run:

```bash
javac ErrorAdviceDemo.java
java ErrorAdviceDemo
```

Output **in exact order**:

```text
ADVICE before send
TARGET send OK
ADVICE returning send
ADVICE finally send
RESULT SENT OK
TARGET health
RESULT UP
ADVICE before send
ADVICE throwing IOException: remote unavailable
ADVICE finally send
CALLER IOException: remote unavailable
ADVICE before send
ADVICE throwing IllegalArgumentException: id required
ADVICE finally send
CALLER IllegalArgumentException: id required
TARGET send DIRECT
RESULT SENT DIRECT
```

### 7.1. Analysis across the three paths

**Normal return path:** `proxy.send("OK")` runs before → target → returning → finally. Neither `IOException` nor `IllegalArgumentException` occurs along this path, so there is no `ADVICE throwing`.

**Checked exception path:** `proxy.send("NETWORK")` enters the target, which throws `IOException`. Reflection creates `InvocationTargetException` as a wrapper. The handler extracts `wrapped.getCause()`, logs its type and message, and **throws the exact original exception**. Because `Sender.send` declares `throws IOException`, the proxy can propagate this checked exception to the caller per contract. `finally` still runs.

**Runtime exception path:** `proxy.send("")` throws `IllegalArgumentException`. The handler processes it similarly, and the caller sees the exact runtime exception type. There is no `TARGET send ...` line because validation failed before that print statement.

**Unselected path:** `proxy.health()` passes through the handler, but `@Observed` is absent on `health`, so no `ADVICE` lines are printed. `target.send("DIRECT")` calls the target directly without going through the proxy, so no `ADVICE` lines are printed even though the interface method is annotated.

### 7.2. Why not catch every exception and call it a "target error"?

The handler catches only `InvocationTargetException` to identify errors **originating from what `Method.invoke` called**. If `method.invoke` fails due to another reflection/infrastructure condition, that catch block does not mislabel the error as a business error. `finally` still runs for exceptions thrown inside `try`; thus the demo uses it to illustrate cleanup. In a real system, classify infrastructure/advice errors separately so target error rates are not distorted.

The example also **does not** handle failures if `System.out.println` inside the advice fails. If you need a guarantee that "telemetry does not affect functionality," production code must use a safe output channel and an appropriate error policy rather than assuming `println` always succeeds.

### 7.3. Checked exceptions and dynamic proxies

Java dynamic proxies have an important rule: a checked exception escaping an `InvocationHandler` that is **not declared** by the corresponding interface method may be wrapped in `java.lang.reflect.UndeclaredThrowableException`. Therefore, do not assume every `Throwable` thrown by a handler reaches the caller with its original exception class.

In the demo, `IOException` **is declared** by `send(String)`, and `IllegalArgumentException` is an unchecked exception, so forwarding them is valid. If you remove `throws IOException` or use an interface not declaring that checked exception, test what type the caller actually receives.

### 7.4. Notes on class names, runtime, and annotations

- The file name must be `ErrorAdviceDemo.java` because the public class is `ErrorAdviceDemo`.
- The `@Observed` annotation uses `RetentionPolicy.RUNTIME` so reflection can look it up.
- The annotation is placed on the **interface method**, and the handler reads the `Method` passed to the proxy for that interface. If you move the marker solely to the implementation class, `method.isAnnotationPresent(Observed.class)` in this example **does not automatically look up other declarations**.
- The code uses standard Java features, is compatible with JDK 17+, and needs no AOP library outside the JDK.

### 7.5. Extended practice exercises

Try these one by one, predicting stdout before each run:

1. Remove `@Observed` from the `send` interface method: the handler still calls the target, but prints no `ADVICE` lines.
2. Call `target.send("NETWORK")` inside a `try/catch`: the caller receives `IOException` with no advice because it bypassed the proxy.
3. Change the target condition so one branch **catches `IOException` internally and returns a fallback**: the proxy's after-throwing does not run on the fallback branch; after-returning may run.
4. Write another handler that logs the error after catching and then returns a dummy value: evaluate why that is a **contract change**, no longer pure observation.
5. Add another advice/wrapper outside the proxy: experiment with the log order when the target fails and when an advice layer itself throws.

## 8. Around advice and the "proceed" rule

Some AOP models provide **around advice**, letting you wrap execution via an operation typically called `proceed`. Pseudocode:

```text
around selected join point:
    context = startContext()
    try:
        result = proceed()
        context.markSuccess()
        return result
    catch error:
        context.markFailure(error)
        throw same error
    finally:
        context.close()
```

**Points to remember:**

- `proceed` may continue into inner advices before reaching the target; it does not necessarily invoke the target directly.
- Calling `proceed` 0, 1, or multiple times depends on engine capabilities and design intent; it can prevent the target from running or run it repeatedly.
- `catch` inside around can observe errors escaping from **inner layers**, including both the target and other advices, not only exceptions thrown directly in the target's source.
- Advice can turn an exception into a result or convert its type, but this is a semantic change requiring a contract and test cases.
- `finally` is a suitable place to close context provided cleanup does not corrupt the original exception.

### 8.1. Counting errors and retry

If an around advice calls `proceed` multiple times to retry, an inner after-throwing advice may record **each failed attempt**, whereas an outermost advice only sees the final success. The two counters have different meanings:

- **Attempt failure count:** number of failed attempts.
- **Logical operation failure count:** number of operations that ultimately failed after all attempts.

Choose the metric to measure and advice placement according to that meaning. For operations with side effects (transferring money, creating invoices, emitting events), automatically retrying from an aspect can execute the operation multiple times and corrupt data without idempotency, backoff, timeouts, and valid retry conditions.

## 9. Multiple advices: who sees which error?

Suppose two around advices A and B wrap a target:

```text
A.before
  B.before
    target()
  B.after / B.catch
A.after / A.catch
```

When the target throws an error:

1. B on the inner layer may record the error first.
2. If B **rethrows the error**, A can record the same error.
3. If B **catches and returns a fallback**, A may see normal completion.
4. If B **replaces the original error with a new error**, A sees the error type thrown by B.
5. If A logs the error after B, a single logical failure can produce **two records** at different observation layers.

The A/B ordering cannot be inferred from the order of source files; it is governed by the AOP mechanism and precedence configuration. When multiple aspects exist, define clearly:

- Which advice owns logging, tracing, transactions, or retries?
- How many records are emitted for **one attempt** versus **one logical operation**?
- Which layer has authority to transform exceptions?
- Is the advice inside or outside the transaction boundary and commit point?
- If an advice throws an error, do outer advices observe it?

### 9.1. Transaction semantics example

A method may **return normally** while the transaction has not yet committed. If a "success" advice sits inside the transaction boundary, the success log can appear **before** the commit fails at the outer layer. To record durable success, you must observe the actual commit/outbox point or published transaction mechanism; after-returning of a method does not by itself prove data was durably persisted.

This point is a classic illustration of why **join points and advice ordering** determine error-observation semantics.

## 10. Error context in logging, tracing, and auditing

### 10.1. A suggested record structure

An error event might include fields such as:

```text
event = "operation_failed"
operation = "payment-authorize"
outcome = "failure"
error.type = "IOException"
error.category = "dependency"
trace_id = "<id propagated in context>"
attempt = 2
duration_ms = <measured value>
```

This is an **illustrative data template**, not a mandatory standard or output of the Java program above. In production, `trace_id` must come from a valid context; do not generate a brand-new ID per advice layer and break correlation.

Do not use the full `error.message` as a metric label because it usually causes very high cardinality and may contain user data. For metrics, prefer controlled error types/operation groups; for detailed logs, apply redaction and retention rules.

### 10.2. Distinguishing audit from error logs

**Error logs** typically serve diagnostics and can be best-effort. **Audits** may be mandatory evidence for sensitive actions, requiring controls for durability, ordering, tamper resistance, and transactional relationship.

If policy requires an audit record to be written successfully before the operation is considered complete, an aspect merely calling a logger does not create that guarantee. You need an appropriate storage/transaction contract. Advice can be the trigger point, but it does not replace data consistency design.

### 10.3. Do not log sensitive data from exceptions

Exceptions can contain SQL text, internal file paths, tokens, user info, and request payloads. Do not automatically serialize all arguments, targets, or stack traces on every error. Use an allowlist of safe fields and filtering/redaction; control who can access logs and how long they are retained.

### 10.4. Classification and alert severity

Not every exception is an operational incident requiring an alert. `IllegalArgumentException` from invalid input may be a caller issue; `IOException` from a dependency may be an infrastructure error; cancellation may be expected behavior. Classify based on API contracts and context, not solely exception class names.

When measuring error rates, define the denominator: total invocations, total requests, total attempts, or total logical operations. Do not mix counts from different advice layers into one metric without deduplication rules.

## 11. Asynchrony: failure after the method returns

Consider an API returning `CompletionStage<String>`:

```java
CompletionStage<String> fetchAsync(String key)
```

There are at least three cases:

1. **Throws synchronously before returning:** execution of `fetchAsync` ends with a throw; corresponding after-throwing can run.
2. **Returns a stage already completed exceptionally:** the `fetchAsync` call **returns normally** with a stage object; the error resides in the stage's completion state.
3. **Returns an incomplete stage, then fails later:** also a normal method return, with future failure occurring later.

An advice aiming to observe the **final failure of the task** must register a hook on completion using the appropriate abstraction, such as `whenComplete` on `CompletionStage` in Java, while avoiding altering results/cancellation or causing unintended side effects. Conceptual example:

```java
CompletionStage<String> stage = fetchAsync(key);
stage.whenComplete((value, failure) -> {
    if (failure != null) {
        // record async outcome; account for exception wrapping
    }
});
```

The snippet above is **non-standalone illustrative code**, assuming `fetchAsync` and `key` exist; do not run it directly as a standalone program. `whenComplete` and combinators have rules regarding callback errors and dependent stages; handle those separately if the goal is strictly non-intrusive observation. Moreover, error representations from `join()`, `get()`, or async chains may include wrappers; do not strip or alter exceptions arbitrarily.

## 12. Correctness when attaching advice via pointcuts

Good after-throwing advice does not just have correct catch logic; it must also **be applied in the right places**.

### 12.1. Testing selected and excluded points

- **Positive:** a method selected by the pointcut throws an exception outward; failure advice records exactly one occurrence per contract.
- **Negative success:** the same method returns normally; no failure recorded.
- **Negative out-of-pointcut:** another method throws an error; it is not handled by this advice.
- **Internally caught:** target catches error and returns fallback; after-throwing on target execution does not run.
- **Direct target:** when using proxies, calls bypassing the proxy do not run the handler.
- **Self-invocation:** simple proxies may not intercept calls to another method on `this`; weaving may differ.
- **Error before target:** before advice or proxy creation fails; verify which after-throwing layer sees it.
- **Multiple advices:** ordering, duplicate counting, exception replacement, and propagation are tested.
- **Checked exceptions:** does the caller receive the right type or `UndeclaredThrowableException` at a dynamic proxy boundary?
- **Async:** distinguish synchronous errors from stages completing exceptionally.
- **Telemetry failure:** do logger/metrics errors mask the original error?

### 12.2. Concrete test case matrix

| Scenario | Target execution ends | Expected failure advice | Expected caller outcome |
| --- | --- | --- | --- |
| Selected method returns `"OK"` | Normal | Does not run. | Receives `"OK"`. |
| Selected method throws `IOException` | Throws outward. | Runs, if matcher permits this type. | Receives exception per contract. |
| Selected method throws `IllegalArgumentException` | Throws outward. | Runs unless filtering strictly for `IOException`. | Receives runtime exception. |
| Target catches exception and returns fallback | Normal. | Does not run for that execution. | Receives fallback. |
| Method outside pointcut throws | Throws outward. | This specific advice does not run. | Still receives error via normal path. |
| Proxy bypassed | Target may throw. | Proxy handler does not run. | Receives exception directly from target. |
| Method returns stage then stage fails | Method returns normally. | Synchronous after-throwing does not run automatically. | Handles error at stage. |
| Logging advice itself throws | Target may have failed. | Depends on advice region/mechanism. | Needs policy so original error is not unintentionally masked. |

## 13. Common mistakes and fixes

**Mistake 1 — "If there is a `throw` in source code, after-throwing definitely runs."** False if the exception is caught internally before escaping the join point. Choose the right point kind and trace error propagation.

**Mistake 2 — "After-finally and after-throwing are the same."** After/finally applies to both outcomes, whereas after-throwing targets exception outcomes. Cleanup must account for both success and failure.

**Mistake 3 — "Error-logging advice should swallow exceptions so the request doesn't fail."** That changes the contract. For observational logging/metrics, preserve the original error by default and let the caller decide.

**Mistake 4 — "Use `ex.getMessage()` as the sole error code."** Messages can vary by input or version and contain secrets. Use stable classifications and sanitized metadata.

**Mistake 5 — "One error produces only one after-throwing record."** If multiple advices, multiple join points, or multiple attempts observe it, record counts may exceed one. Define counting scope and correlation.

**Mistake 6 — "After-throwing advice covers every error in the system."** False if the point is unselected, the call path bypasses the proxy, the error occurs outside the hook region, or the exception type does not match.

**Mistake 7 — "`finally` is always safe."** Cleanup can throw and mask the original error. Establish a policy preserving the primary error and handling secondary ones.

**Mistake 8 — "An async method returning a future means it succeeded."** It only indicates the task creation/submission call returned; final state requires observing completion.

**Mistake 9 — "A reflection-wrapped exception is a new business error type."** With `Method.invoke`, `InvocationTargetException` wraps the target error; unwrapping requires understanding call contracts and checked exception rules.

**Mistake 10 — "Having an annotation means advice runs."** An annotation is just metadata. You still need a matching pointcut, join point kind, and a weaving/proxy mechanism actually on the call path.

## 14. Knowledge self-check

**Question 1.** `process()` catches `IOException` from `read()` and returns cached data. Does after-throwing on the execution of `process` run?

**Answer:** Not for the internally handled `IOException`, because the execution of `process` returns normally. An advice on another point, if supported, may observe `read`'s error.

**Question 2.** Why should after-throwing advice be designed to rethrow the exact original `Throwable`?

**Answer:** To preserve the target's contract, caller's handling capabilities, cause chain, and error classification; converting or swallowing errors is a behavioral change that must be intentional.

**Question 3.** An interface method declares `throws IOException`. A JDK proxy handler receives `InvocationTargetException` from `Method.invoke`. What should it do so the caller receives `IOException`?

**Answer:** Call `getCause()` to obtain the `IOException` and rethrow that cause. If it throws a checked exception not declared by the interface method, the proxy may wrap it in `UndeclaredThrowableException`.

**Question 4.** A logger's own error occurs in `finally` after the target threw an error. What is the biggest risk?

**Answer:** The logger exception can mask the target error, causing the caller and metrics to receive the wrong root cause.

**Question 5.** When the target catches and retries three times internally before returning normally, does after-throwing attached to the outer target execution record three attempt errors?

**Answer:** No, if the attempt errors are all caught internally and the execution ultimately returns normally. To count attempts, attach hooks at the appropriate scope or emit metrics explicitly inside the retry mechanism.

**Question 6.** A `CompletableFuture` is returned normally and then completes exceptionally. Is failure advice on the method execution sufficient to detect it?

**Answer:** No. You must observe the future's completion state; do not equate a normal return with a successful task.

**Question 7.** Why are separate trace ID and attempt ID needed when observing errors?

**Answer:** Trace ID links multiple events of the same request/flow, while attempt ID distinguishes individual retry attempts. A single logical operation can consist of multiple attempts.

**Question 8.** If two around advices both record exceptions, and the inner advice turns the error into a fallback result, what will the outer advice see?

**Answer:** Depends on ordering/nesting; if the inner layer catches and returns a fallback, the outer layer usually observes normal completion instead of the handled target error.

## 15. Checklist before applying to production

1. **Boundary:** Which join point is selected? Method call or execution, proxy or weaving?
2. **Outcome:** Are return, throw, cancellation, and async completion distinguished?
3. **Error type:** Which `Throwable` does after-throwing observe? Does it filter by exception class?
4. **Context:** Which of method/target/arguments/metadata/correlation ID are supported by the engine?
5. **Privacy:** Are secrets, sensitive data, and uncontrolled messages stripped?
6. **Contract preservation:** Does the advice unintentionally change results, exceptions, causes, or timing?
7. **Advice failures:** Are logging/metrics/audit failures handled by an explicit policy?
8. **Cleanup:** Are original errors preserved and resources released on both success and failure?
9. **Ordering:** Do multiple advices, transactions, retries, and audits execute in the intended order?
10. **Testing:** Are cases covered for success, target throw, internal target catch, bypass, advice throw, async, and checked exceptions?

## Conclusion

**Advice on exceptions** centralizes observation and technical handling policies for join points that **end with an escaping error**. Using it properly requires specifying the **join point kind**, **the path the exception actually takes**, **accessible context**, and **contracts to preserve**. After-throwing does not mean "every `throw` statement in source," after/finally does not mean errors only, and an async method result does not mean the final state of the work. A reliable design knows exactly where advice runs and where it does not, preserves original exceptions when merely observing, protects sensitive data, and verifies both success and failure via tests.
