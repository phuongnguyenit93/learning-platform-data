# Distinguishing Post-Completion Behavior from Always-Cleanup Behavior in AOP

In Aspect-Oriented Programming (**AOP**), an **advice** can run before, after, or around a join point. On the "after" side, three situations are very easily confused:

1. The main operation **returns normally**: there is a successful completion (even if it returns `null` or is a `void` method).
2. The main operation **ends with an exception**: there is no normal return value for that call.
3. Regardless of which branch is taken, some work **must be cleaned up upon leaving scope**: releasing owned resources, closing a measurement context, or restoring temporary state.

AOP models commonly express these respectively as **after-returning**, **after-throwing**, and **after/finally**. In this lesson, "behavior after normal completion" refers to **after-returning**, whereas "always-cleanup" refers to **finally**-style behavior once the control scope has been established. The name `after completion` in some libraries can mean *both success and error branches*, so you must inspect the **actual semantics**, not rely solely on the name.

An observation aspect may want to record processing time on both branches, yet only report "success" when the method actually returns normally. Confusing these two ideas leads to inaccurate logs, resource leaks, or inadvertently masking business exceptions.

## 1. Learning objectives

After this lesson, you will be able to:

- Accurately distinguish **before**, **after-returning**, **after-throwing**, **after/finally**, and **around** in the context of a call ending.
- Explain why "after a method finishes" is not automatically synonymous with "after a method succeeds."
- Choose appropriate advice for recording outcomes, auditing, timing, exception handling, and resource cleanup.
- Describe execution order when multiple advices are nested, along both the return path and the exception-throwing path.
- Identify when `finally` takes effect and scenarios where it cannot guarantee actual cleanup.
- Preserve **return results, original exceptions, and execution counts** for observational-only advice.
- Distinguish a method **returning an async task object** from when the async work actually completes.
- Write and read a runnable Java 17 example, accurately matching outputs for success, failure, and proxy-bypassed calls.

## 2. Mental model: one entry point, multiple exit paths

Suppose there is a `reserveTicket(id)` function:

```text
Caller
   |
   v
[Before advice: log start]
   |
   v
[Reserve ticket operation]
   |
   +---- Returns normally ---------> [After-returning: log success]
   |                                        |
   +---- Throws exception ---------> [After-throwing: log failure]
                                            |
                                   [After/finally: cleanup]
                                            |
                                   Return result or throw error
```

The diagram above depicts **two outcome branches converging into the cleanup step**, not that both the return branch and error branch run. One normal execution travels through one of the two outcome branches, and then executes the established cleanup. If an earlier advice throws or redirects control before cleanup is established, the coverage will differ.

### 2.1. Meaning comparison table

| Behavior type | Run condition | What data can it access? | Use when |
| --- | --- | --- | --- |
| **Before** | Before the selected point | Arguments, metadata, related objects | Recording start, checking preconditions before continuing |
| **After-returning** | Inner operation/chain returns normally | Return value if mechanism supports it | Recording success, observing valid outcomes |
| **After-throwing** | Inner operation/chain ends with an exception | Thrown exception if supported | Recording failure, classifying errors |
| **After/finally** | When leaving protected scope, normally or via exception | Some context data; does not automatically have both return/error | Releasing resources, ending contexts |
| **Around** | Surrounds point and decides forwarding | Arguments before, result/error after continuing | Coordinating exact order, timing, lifecycle-bound resources |

**Note on terminology:** Many models call unconditional advice `after` or `after finally`; other APIs use the name `after completion`. Conversely, "completed successfully" usually describes **after-returning**. Check the technology's contract to avoid misreading the word "completion."

### 2.2. Normal completion is not necessarily business success

A method can return normally yet report failure via data:

```java
record PaymentResult(boolean approved, String reason) {}

PaymentResult charge() {
    return new PaymentResult(false, "DECLINED");
}
```

This is a syntactically standalone Java snippet without a `main` program. `charge()` **returns normally**, so in control-flow semantics it matches **after-returning**. However, `approved=false` indicates that payment was declined in the business domain.

Therefore:

- **After-returning** describes how the call ended, without automatically confirming business success.
- **After-throwing** describes ending due to an exception, without deciding whether that error is recoverable.
- **After/finally** describes cleanup upon leaving scope, without implying the operation committed, was confirmed, or was accepted by the user.

If you need to record "payment succeeded," inspect the **result contract or confirmed business event**, rather than relying simply on whether the method did not throw.

## 3. From how it ends to choosing the behavior

Instead of memorizing long definitions for each advice, reason from **the outcome at the exact join point being observed**. A synchronous call has two main exit paths: returning normally (*normal completion*) or exiting with an exception (*exceptional completion*). These two paths lead to different recording behaviors, yet **both may need to release resources owned by the advice**.

~~~text
Join point selected and actually traversing interception mechanism
    |
    +-- Returns normally -------> after-returning (observe result)
    |                               |
    |                               +--> after/finally (clean scope)
    |
    +-- Throws out of boundary -> after-throwing (observe error)
                                    |
                                    +--> after/finally (clean scope)
~~~

The diagram describes conceptual conditions, **not promising the syntactic order of separate advices across all tools**. With around advice implemented using `try/catch/finally`, control flow can be read directly from nested blocks. If an inner advice throws or transforms an error, outer layers observe **the outcome of the entire inner layer**, not necessarily the original outcome of the target.

### 3.1. Return branch: knows *it returned*, not yet *business success*

After-returning is selected when the join point completes normally; `null`, `false`, `Result.failure(...)`, or numeric `0` are still **normal returns** if no exception escapes. A `void` method can also complete normally, though there is no result object to obtain like a regular return value. Result binding mechanisms and `void` method matching must be checked for the specific AOP tool.

If you only need to count how many times a method completed normally, after-returning can fit. If you want to record that an order was **durably saved** or a payment **confirmed**, you must observe the business state or corresponding confirmation boundary; a normal return is not enough.

After-returning is commonly used to observe results. If emitting metrics/logs from the advice itself throws an error, the caller can still encounter a failure **after the target already returned successfully**. Hence advice errors must have their own policy and not be assumed harmless.

### 3.2. Throw branch: tracks *errors escaping the boundary*, not every error ever raised

After-throwing reacts when a matching exception **escapes the selected join point**. If the target catches an `IOException` internally and returns fallback data, the outer method completes normally: after-throwing on that method does not automatically run merely because a `throw` happened deep inside.

Java has `Throwable`, `Exception`, `RuntimeException`, and `Error`, yet how error types are bound/filtered depends on the technology. Observing an error differs from swallowing, replacing, or recovering from it. When advice is strictly responsible for recording, preserve the target's exception object/meaning per contract; a new exception thrown by a logger or formatter can mask the root cause.

### 3.3. Scope-exit branch: clean up the right resources regardless of return or throw

After/finally is meant for work needed when **leaving the protected scope**, never emitting `SUCCESS` just because cleanup ran. The key condition is that the advice actually covered that scope; if the pointcut did not match, the original body was not forwarded, the JVM stopped abruptly, or the operation never left scope, you cannot promise "always runs" in an absolute sense.

For a resource owned by the advice itself, a minimal pattern:

~~~java
// Java illustration; Resource and proceed() are not defined.
Resource resource = openAdviceResource();
try {
    return proceed();
} finally {
    resource.close();
}
~~~

If `openAdviceResource()` fails, there is no resource to close yet. If the advice must open **multiple** resources sequentially, you must protect already-opened resources if a subsequent open fails. With `AutoCloseable`, `try-with-resources` usually expresses ownership and *suppressed exceptions* rules more clearly than a hand-written `finally`.

## 4. The decisive difference: recording status vs. returning ownership

A result logger and a context cleaner do not share the same completion criteria. When the target returns normally, observation logic can inspect the return value; when the target throws, the error recorder can inspect the exception; however, **cleaning up context, locks, or resources acquired by advice must cover both**.

In the ticket-reservation example:

- `reserveTicket("T-1")` returns `ReservationResult(rejected=true)`: after-returning can run because the method returned normally; after-throwing does not run at this boundary; cleanup still needs to run.
- `reserveTicket("T-2")` throws `IllegalStateException` to the caller: after-throwing can run if the pointcut and error type match; after-returning at the same boundary does not run; cleanup still needs to run.
- An audit advice fails while emitting an event: this is an **error originating from the advice**. What the caller observes depends on the wrapping structure, error policy, and advice ordering.
- A connection passed in by the caller must remain usable after the call returns: advice must not automatically close that connection just because after/finally ran. Ownership dictates where cleanup happens.

Therefore, write two distinct contracts: **when an event is recorded** and **who is responsible for closing/restoring which resource**. Avoid turning the same "after" branch into a default place that simultaneously logs success, records errors, and closes every resource.

## 5. Three questions before choosing advice

1. **Which boundary is being observed?** Method call, method execution, or proxy invocation; returning a `CompletionStage` may only return a handle rather than signify completion of the background task. Outcomes are evaluated at the *chosen boundary*, not by a vague sense of "the request is done."
2. **Along which path does the call leave the boundary?** Normal return (including `null`, `void`, or a failure-reporting result), escaping exception, or continuing asynchronously. Choosing after-returning/after-throwing must rest on this path.
3. **Who owns the resources and how must cleanup errors be handled?** Cleanup can fail; with ordinary `try/finally`, an error in `finally` can mask a pending return or exception. Do not arbitrarily swallow serious cleanup errors, and do not let an optional telemetry failure unintentionally change the business outcome.

The following sections use a **control-flow matrix, a three-branch Java 17 example, and real resource scenarios** to verify these decisions. The core of this lesson is distinguishing **outcome observation milestones** from **resource release responsibilities** within the same execution flow.

## 6. Comparison via a control-flow matrix

| Scenario in inner operation | After-returning | After-throwing | After/finally |
| --- | --- | --- | --- |
| Returns `"OK"` | Yes | No | Yes |
| Returns `null` normally | Yes per completion semantics; binding must fit | No | Yes |
| `void` method completes normally | Yes unless advice demands an invalid value binding | No | Yes |
| Returns `Result.failure` normally | Yes | No | Yes |
| Throws `IllegalArgumentException` | No | Yes if matching exception condition | Yes |
| Throws `IOException` | No | Yes if matching exception condition | Yes |
| Prior advice blocks and never runs the point | Depends on scope and whether inner chain was entered | Depends on scope | Only if the advice's `finally` structure was established |
| Method returns pending `CompletableFuture` | Can observe that the future-creating call returned | Not solely because the future might fail later | Cleans up the future-creating call scope, not necessarily after async work |

This is a **conceptual matrix**. An advice expression can be further constrained by pointcuts, bound value types, or join point kinds; the table does not assert that a declared advice automatically applies at every point.

### 6.1. Method completion is not transaction completion

A method can return before an external transaction, disk write, network send, or background work is confirmed. Logging `SUCCESS` in after-returning **does not prove** data committed or the recipient accepted it.

If you need a "ticket booking confirmed" event, pick a **business boundary with an explicit commitment** or result data expressing confirmation status; do not infer it from the generic lifecycle of a call.

## 7. Standalone Java 17 example: three branches and one cleanup step

This example uses a **JDK dynamic proxy** to illustrate additional behavior around an interface method. This code **does not transform the target class's bytecode** and does not intercept direct calls, constructors, or all AOP join point types. It strictly clarifies the order of before, after-returning, after-throwing, and finally, and runs completely on Java 17 or higher.

Create file `AdviceCompletionDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AdviceCompletionDemo {
    interface TicketPort {
        String book(String ticketCode);
    }

    static final class TicketService implements TicketPort {
        @Override
        public String book(String ticketCode) {
            if (ticketCode == null || ticketCode.isBlank()) {
                throw new IllegalArgumentException("Empty ticket code");
            }
            return "BOOKED:" + ticketCode;
        }
    }

    private static Object invokeTarget(Method method, Object target, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException ex) {
            throw ex.getCause();
        }
    }

    static TicketPort withAdvice(TicketPort target) {
        return (TicketPort) Proxy.newProxyInstance(
                TicketPort.class.getClassLoader(),
                new Class<?>[] { TicketPort.class },
                (proxy, method, args) -> {
                    if (!method.getName().equals("book")) {
                        return invokeTarget(method, target, args);
                    }

                    System.out.println("[BEFORE] book");
                    System.out.println("[ACQUIRE] context");
                    try {
                        Object result;
                        try {
                            result = invokeTarget(method, target, args);
                        } catch (Throwable error) {
                            System.out.println("[AFTER_THROWING] "
                                    + error.getClass().getSimpleName());
                            throw error;
                        }

                        System.out.println("[AFTER_RETURNING] " + result);
                        return result;
                    } finally {
                        System.out.println("[CLEANUP] context");
                    }
                });
    }

    public static void main(String[] args) {
        TicketPort observed = withAdvice(new TicketService());

        System.out.println("CALLER " + observed.book("T-7"));

        try {
            observed.book(" ");
        } catch (IllegalArgumentException error) {
            System.out.println("CALLER_ERROR " + error.getMessage());
        }

        System.out.println("DIRECT " + new TicketService().book("T-9"));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 AdviceCompletionDemo.java
java AdviceCompletionDemo
```

Exact output:

```text
[BEFORE] book
[ACQUIRE] context
[AFTER_RETURNING] BOOKED:T-7
[CLEANUP] context
CALLER BOOKED:T-7
[BEFORE] book
[ACQUIRE] context
[AFTER_THROWING] IllegalArgumentException
[CLEANUP] context
CALLER_ERROR Empty ticket code
DIRECT BOOKED:T-9
```

### 7.1. Analysis of the success path

1. The proxy receives `observed.book("T-7")`, prints `[BEFORE]`, and logs the illustrative context-creation step.
2. `invokeTarget` forwards the call to the target method; the target returns `BOOKED:T-7`.
3. No error occurs in the target body, so the inner `catch` branch does not run. The `[AFTER_RETURNING]` line is printed.
4. Before `return result` actually exits `try`, the `finally` block prints `[CLEANUP]`.
5. The caller receives the result and then prints `CALLER BOOKED:T-7`.

`[ACQUIRE] context` and `[CLEANUP] context` are solely a **resource-lifecycle simulation**, not a real resource open/close system. The goal is to see the exact timing of cleanup.

### 7.2. Analysis of the exception path

With `observed.book(" ")`, `ticketCode.isBlank()` is `true`, so the target throws `IllegalArgumentException`.

- Reflection wraps the target error in `InvocationTargetException`; `invokeTarget` unwraps `getCause()` and rethrows the original cause.
- The inner `catch` block prints `[AFTER_THROWING] IllegalArgumentException`, then rethrows the exact same error object.
- The outer `finally` block still prints `[CLEANUP]` before the exception reaches the caller.
- The caller catches the exception and prints the message `Empty ticket code`.
- There is no `[AFTER_RETURNING]` for the failing call.

### 7.3. Why does the direct call have no advice?

`new TicketService().book("T-9")` uses the target object directly without going through the proxy. Thus it prints only `DIRECT BOOKED:T-9`. This is a limitation of the **proxy mechanism being demonstrated**, not a claim that every weaving mechanism skips direct calls.

An appropriate bytecode-transformation mechanism can intercept at other execution points; each technology has its own join point model and combination scope.

### 7.4. Why place cleanup in the outer `finally`?

The chosen structure is:

```text
before
acquire
try:
    try:
        result = proceed-to-target
    catch error:
        after-throwing(error)
        throw error
    after-returning(result)
    return result
finally:
    cleanup
```

This is **structural pseudocode**, avoiding writing the cleanup twice. It guarantees cleanup runs when the inner segment ends via `return` or `throw` within the `try` scope, per standard Java semantics. The `[AFTER_RETURNING]` line sits **outside the catch block for the target**, so if recording success itself fails, we do not mislabel it as an error produced by the target method.

If `[ACQUIRE]` is a real resource allocation that can fail, restructure acquisition/management so only successfully acquired resources are cleaned up; do not mechanically rely on the placement of these two `println` statements.

## 8. Real resource boundary example: try-with-resources

In Java, a usually clearer choice for lifecycle-managed objects is **try-with-resources**. It safeguards closing resources that opened successfully and has different close-error handling rules from a manual `finally`.

Standalone example, saved as `ResourceAdviceDemo.java`:

```java
public class ResourceAdviceDemo {
    static final class TraceScope implements AutoCloseable {
        TraceScope() {
            System.out.println("OPEN");
        }

        @Override
        public void close() {
            System.out.println("CLOSE");
        }
    }

    static String run(boolean fail) {
        try (TraceScope ignored = new TraceScope()) {
            if (fail) {
                throw new IllegalArgumentException("Target failed");
            }
            return "OK";
        }
    }

    public static void main(String[] args) {
        System.out.println("RESULT " + run(false));
        try {
            run(true);
        } catch (IllegalArgumentException error) {
            System.out.println("ERROR " + error.getMessage());
        }
    }
}
```

Commands:

```bash
javac -encoding UTF-8 ResourceAdviceDemo.java
java ResourceAdviceDemo
```

Output:

```text
OPEN
CLOSE
RESULT OK
OPEN
CLOSE
ERROR Target failed
```

This is an example of **Java's cleanup mechanism** to apply when building resource-holding advice. It is not a full aspect or proof that all AOP systems support automatic resource management identically. If `close()` throws an error when the `try` body has also thrown, Java try-with-resources can retain the `try`-body error as the primary error and attach the close error as a **suppressed exception**.

### 8.1. Advice must own the right resources

An advice should only close resources it owns or is contractually responsible for closing. For instance, if the caller passes in an `InputStream` and retains ownership, advice must not automatically close the stream merely because the call ended. Conversely, if advice opens a measurement scope itself, it must restore that scope according to its defined lifecycle.

Ask: "Who allocates? Who owns? Under what conditions may it be closed? What if it is already closed?" before turning cleanup behavior into a cross-cutting policy.

## 9. Ordering when there are multiple advices and aspects

When aspects nest, before order and after order are not necessarily identical. Suppose:

```text
Outer(
   Inner(
      Task()
   )
)
```

If both Outer and Inner log before, after success, and cleanup, the normal path can follow the structure:

```text
Outer before
Inner before
Task
Inner after-returning
Inner finally
Outer after-returning
Outer finally
```

When Task throws an error:

```text
Outer before
Inner before
Task throws
Inner after-throwing
Inner finally
Outer after-throwing
Outer finally
```

This is the **A(B(Task)) model order** with surrounding blocks structured as shown. Default precedence across multiple aspects must not be inferred from class names or source-file ordering; consult the rules of the mechanism in use and verify by running a program.

### 9.1. An inner advice can change the outcome observed by an outer advice

If Inner catches an error and returns a fallback value, Outer may see the **normal return path** of the inner chain, even though Task threw an error. In that case:

- Inner may run its own error-handling logic.
- Outer may run after-returning because what it observes is **`Inner(Task)`** completing normally.
- There is no contradiction: the two advices are observing **two different boundaries**.

Similarly, if Inner returns a result yet Inner's after-returning throws an error, Outer may enter the after-throwing branch. Analyzing this accurately requires knowing the **control boundary each advice wraps**.

### 9.2. Retry and duration timing

```text
Timing(Retry(Task))  -> duration of entire retry sequence
Retry(Timing(Task))  -> duration per individual attempt (if each passes through Timing)
```

Releasing resources per attempt versus across the whole sequence differs as well. A per-call scope inside a retry must be cleaned up on each attempt; a scope covering the entire request may need to wrap the outside. Do not place cleanup at the wrong lifecycle boundary and assume `finally` fixes that design.

## 10. Asynchrony: "returned" does not mean "work completed"

This is one of the hardest mistakes to spot.

A method can quickly return `CompletableFuture<Result>`, an object representing ongoing work:

```java
CompletableFuture<String> loadAsync() {
    return CompletableFuture.supplyAsync(() -> slowOperation());
}
```

This is **illustrative code**; `slowOperation()` must be defined in a real program.

In a **method-call** interception mechanism, after-returning can run **as soon as `loadAsync()` returns the future object**, even though the inner task is still running and may succeed or fail later.

If `finally` closes a resource that the work inside the future still needs, you can **close it prematurely**.

### 10.1. Two meanings of "completion"

| Event | What is known | What is uncertain |
| --- | --- | --- |
| `loadAsync()` returns a future | Creating/returning the future object ended normally | Whether the async task has finished yet |
| Future completes successfully | Async result is available | Not necessarily whether external operations like payment systems were confirmed in business terms |
| Future completes exceptionally | Async computation reported an error | No successful task result |
| Advice scope around the call ends | Synchronous call lifecycle closed | Resources used by async work may still need to stay alive |

To track the **asynchronous outcome**, a policy may need to attach a callback to the future or use a context-aware mechanism defined by the architecture. For instance, `whenComplete((value, error) -> ...)` is invoked when the future completes; how `error` is represented may include wrapping exceptions from the future mechanism.

### 10.2. Choosing cleanup timing with async

- If a resource only serves **creating the future**, it can close when the method returns.
- If a resource serves **the task inside the future**, its lifecycle must be managed through actual completion while properly transferring ownership to the task.
- If context is tied to the current thread, handing work off to another thread can lose context; a dedicated propagation and restoration mechanism is needed.
- If the callback can run on another thread, cleanup must be thread-safe and avoid double-closing.

Do not rely solely on a `finally` surrounding the future-creating method to claim "all async work has been cleaned up." Cleanup scope must correspond to the **actual resource lifecycle**.

## 11. Auditing, logging, and the meaning of success

An audit policy often needs to answer "who did what, when, and which outcome was confirmed." Using lifecycle advice without defining success criteria easily produces inaccurate events.

For example, `submitOrder()` can:

1. Return a request ID for deferred processing (synchronous return, business work not yet complete).
2. Throw an error due to invalid input (throw).
3. Return a `REJECTED` result normally (return, yet business rejected).
4. Complete processing successfully and data is confirmed (business success).

After-returning only confirms that **items 1, 3, and 4 took the normal return path**; it does not distinguish whether business confirmation occurred unless you inspect the result contract.

### 11.1. Recording events at the right boundary

- For technical logs: you can combine before + after-returning/after-throwing + finally to track every call outcome.
- For timing: you can capture a start timestamp and use `finally` to record duration, whether success or error, provided the scope is properly enclosed.
- For an "order issued" event: rely on **confirmed business state**, not merely a return.
- For resources: close at the owning boundary matching the right lifecycle; do not close the caller's objects when the contract forbids it.
- For access control: if validation fails in before, ensure the main work does not run; do not wait until after-returning to decide whether it was permitted.

## 12. Cleanup failures: designing and handling intentionally

### 12.1. Losing the original error

The following code carries risk:

```java
try {
    operation();
} finally {
    throw new IllegalStateException("Cleanup failed");
}
```

This is an **illustrative snippet**; `operation()` is undefined. If `operation()` already threw another error, the error from `finally` can replace the original error. If `operation` returned normally, the caller still receives the cleanup exception.

This is not always wrong in business terms: there are cases where failing to close a resource genuinely must cause the operation to fail. However, that decision must be designed intentionally, not arise accidentally from logging code.

### 12.2. May cleanup errors be ignored?

There is no "ignore all cleanup errors" rule applicable everywhere:

- For critical resources, close/flush errors can cause data loss and must be reported.
- For best-effort metrics, telemetry failure should not necessarily fail the business operation.
- For mandatory auditing, write failure can alter authorization to proceed and requires a mechanism more reliable than a few log lines.

Distinguish **operational obligations**, **reliability**, and **API contracts**, then clearly decide how to preserve the primary exception, attach secondary errors, or fail the operation.

### 12.3. Cleanup does not mean rollback

`finally` can call `unlock()` or `close()`. It **does not automatically undo** data updates that already occurred. Transaction rollback depends on the transaction mechanism and business boundaries; if the work already sent network requests or emitted events, those side effects may already have taken place.

Do not write `after/finally` and assume the system "reverts to initial state" when throwing an error. Those are two separate responsibilities.

## 13. Testing each branch of advice

Testing only successful calls is insufficient. An adequate test suite should cover:

| Scenario | What to verify |
| --- | --- |
| Target returns normal result | After-returning and cleanup run; after-throwing does not run |
| Target throws exception | After-throwing and cleanup run; original error reaches caller |
| Target returns `null` or `void` | Not mistaken for throw; appropriate return binding |
| Target returns `Result.failure` object | Business success not inferred merely from normal return |
| Before advice throws | Verify which scope was established and which resources need cleanup |
| After-returning advice throws | Observe outward exception and cleanup; not misattributed as target error |
| Cleanup throws | Verify whether original error is preserved or masked per desired policy |
| Call outside pointcut | Out-of-scope advice does not run |
| Call bypassing proxy or unwoven class | Note mechanism limits |
| Two nested aspects | Verify order and scope of each advice |
| Task returns future before completing | Distinguish method return from future completion |
| Multiple concurrent threads | Per-call contexts and resources do not interfere |

### 13.1. Detecting double cleanup or missing cleanup

If the same operation is wrapped by two resource-management layers, there may be two `close()` calls or out-of-order state restoration. If advice cleans up only after success, resources can leak when exceptions are thrown.

A good test should count **acquires/releases** of resources and their exact conditions, rather than merely checking that a log line appeared.

### 13.2. Systematic diagnostics

When cleanup fails to run or runs incorrectly:

1. Check whether the pointcut matches the intended point and the join point kind is supported.
2. Check whether code was woven or real calls traverse the proxy/interceptor.
3. Check whether the advice establishes the `try/finally` region **before** any point that can raise an error.
4. Identify whether the error came from the target, earlier advice, later advice, or cleanup.
5. Check whether multiple aspects are altering the control flow.
6. Check whether the resource lifecycle ends synchronously or asynchronously.
7. Check corresponding return, throw, cancellation, and abnormal termination paths.
8. Check whether after-returning is labeling rejected results as "business success."
9. Check whether logging/auditing exposes sensitive data or masks original errors.

## 14. Common mistakes

| Misconception or bug | Consequence | Fix |
| --- | --- | --- |
| Assuming "after" always means "success" | Wrong status logged on error branch | Distinguish after-returning, after-throwing, after/finally |
| Using after-returning to close all resources | Leaks when target throws | Use `finally` scope / close resources per lifecycle |
| Logging "SUCCESS" because method did not throw | Confuses `Result.failure` or pending work | Inspect result contract and confirmation boundary |
| Using after-throwing for cleanup while forgetting normal path | Leaks or missing restoration on success | Separate cleanup into behavior covering both branches |
| Thinking `finally` always runs on every crash | False expectations on forcible VM halt | Design out-of-process resource recovery when needed |
| Placing `try` after multiple allocation steps | Already-allocated resources uncleaned if later step fails | Design explicit allocation/release ordering |
| Throwing/returning in `finally` without considering impact | Masks original exception or alters result | Handle cleanup errors intentionally |
| Closing the caller's resource | Errors on subsequent usage | Define ownership clearly |
| Thinking `finally` around a future-returning function means future is done | Closes prematurely, loses context | Tie cleanup to actual completion if resource outlives async call |
| Ignoring multiple nested aspects | Wrong order of timing, retry, cleanup | Specify precedence and test runtime paths |
| Testing only success branch | Misses leaks and masked errors | Test return, throw, advice errors, and bypasses |

## 15. Practice exercises with answers

### Exercise 1 — Choosing the right advice

You want to record the processing duration of every call in a group of methods, including failed calls; at the same time, you want to log the result size when returning normally.

**Answer:** You can start timing in a scope before the call and end timing with `finally`-style behavior, while using after-returning to observe the result size. If the result is `null` or `void`, follow the appropriate binding contract. Do not use after-returning as the sole place to stop the clock because the throw branch would be missed.

### Exercise 2 — Rejected result

`authorize()` returns `AuthorizationResult(false)` without throwing an exception. Does after-throwing run because "authentication failed"?

**Answer:** No. In control-flow terms, the method returned normally. After-returning is the matching branch; determining whether it was allowed or rejected requires inspecting the value inside the result object.

### Exercise 3 — Cleanup and original error

A call throws `IOException` and then `finally` throws `IllegalStateException`. Is the caller guaranteed to receive `IOException`?

**Answer:** No. In ordinary Java `try/finally`, an exception from `finally` can replace the original exception. You may need to design primary error preservation and secondary error recording; try-with-resources provides useful suppressed exception rules when `AutoCloseable` resources are used appropriately.

### Exercise 4 — Error before entering protected region

An advice allocates resource A successfully, fails allocating B, and only then plans to enter `try/finally` to close A/B. Is A guaranteed to be closed?

**Answer:** No. If the error occurs before entering `try`, that `finally` section has not been established. Structure scopes so each successfully allocated resource has a closing path if a later step fails.

### Exercise 5 — Still-running Future

`sendAsync()` returns an incomplete `CompletableFuture`. After-returning advice prints `SUCCESS` and `finally` closes a connection the task inside the future still uses. What problems exist?

**Answer:** The function returned a future, yet the task is not necessarily successful. The `SUCCESS` log can be misleading, and the connection may close prematurely. Distinguish completion of the synchronous call from completion of the asynchronous work and tie ownership/cleanup to the real lifecycle.

### Exercise 6 — Two around layers

Given `Outer(Inner(Task))`. Task returns `OK`, yet Inner's after-returning throws an error. Does Outer necessarily run after-returning?

**Answer:** No. Outer observes the `Inner(Task)` chain; when Inner throws, Outer can enter its after-throwing branch even though Task returned `OK`. Consider the boundary each advice wraps, not just Task's body outcome.

### Exercise 7 — Retry and finally

A retry advice calls a task three times; each attempt creates its own tracking scope. Should you clean up the scope per attempt or once on the outside?

**Answer:** If each attempt owns its own scope, it must be cleaned up **per attempt**, even when that attempt fails and is retried. A shared scope for the entire request can sit outside the retry chain if that is its defined lifecycle. Do not let a per-attempt scope linger across subsequent attempts unintentionally.

## 16. Key takeaways

- **After-returning** is tied strictly to **normal return**; this does not yet guarantee business success.
- **After-throwing** is tied to the **exception-throwing path**; error data differs from success result data.
- **After/finally** aims to **clean up when leaving a protected scope**, typically covering both return and throw, though it does not promise to run on every process crash.
- Cleanup is only correct when **scope and resource ownership** are defined; cleanup errors can mask original errors if handled carelessly.
- **Multiple nested aspects** alter ordering; an outer advice observes the outcome of the inner chain, which may differ from the direct target outcome.
- For async tasks, **the method returning a future** and **the future actually completing** are two distinct points in time.
- For observational-only advice, **preserve results, exceptions, and execution counts**, and test success, errors, cleanup failures, and bypass paths alike.
