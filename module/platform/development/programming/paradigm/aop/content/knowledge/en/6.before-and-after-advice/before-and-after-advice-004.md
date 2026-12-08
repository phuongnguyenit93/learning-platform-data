# Advice on Completion Regardless of Success or Failure in AOP

> **Learning objective:** Understand advice that runs when leaving a join point along both the normal completion branch and the exception-throwing branch (*after/finally advice*); distinguish it from advice that runs only before, only after success, only after failure, and around advice; learn how to design cleanup, measurement, and observation operations without corrupting program results or masking exceptions.

## 1. Why is an advice that runs on both branches needed?

Suppose a program wants to record that an operation has **finished**, regardless of whether the operation returned an expected value or threw an error. If the recording statement is placed merely after the business call, then when the call throws an exception, execution may never reach that recording line.

~~~java
String result = processOrder();
System.out.println("Operation finished");
~~~

This is an **illustrative snippet**, not a standalone runnable program. If `processOrder()` throws an exception, the subsequent `println` statement does not run along the normal execution path.

AOP thinking identifies a **cross-cutting concern**: marking completion, releasing an observation scope, closing a measurement, or cleaning up context across many execution points. When applied to join points selected by a pointcut, **after/finally advice** expresses: *"Execute this behavior when the observed activity leaves its corresponding scope, regardless of normal or abnormal completion."*

This is useful for observation, state cleanup, and restoring shared context. However, you must understand precisely **which activity finished**, **which boundary an exception crosses**, **which advice gets triggered**, and **cases where no normal exit ever occurs**.

## 2. Positioning after/finally advice in the AOP component model

Related concepts:

| Concept | Role | Example |
|---|---|---|
| **Join point** | Point/event recognized by the AOP model | An execution of method `charge()` |
| **Pointcut** | Condition selecting a set of join points | Selects payment operations to observe |
| **Advice** | Additional behavior at selected points | Logs start/end markers |
| **Aspect** | Module organizing a cross-cutting concern | Tracks transaction duration |
| **Weaving** | How advice is combined with the original program | Inserts/connects observation logic at suitable points |

After/finally advice is **a type of advice**, meaning it answers *"when does the additional behavior run relative to the join point?"* It does not answer *"which points are selected?"*; that question belongs to the **pointcut**.

Suppose a pointcut selects executions of `charge()` and `refund()`. The same after/finally advice can be applied when each selected execution exits its scope, whether returning normally or throwing an exception.

**There is no single uniform syntax across all AOP systems.** Names like *after*, *finally*, *after (finally)*, *after-returning*, and *after-throwing* may be documented differently depending on the model. This lesson uses **after/finally** to denote advice intended to run on **both exit paths**; when implementing, always verify your tool's actual contract.

## 3. Two completion modes to distinguish

For a join point representing ordinary method execution, there are two main completion types to observe:

1. **Normal completion:** the method runs to the end or executes `return`; the caller continues with the result (which may be `void`).
2. **Exceptional completion:** the method or an inner activity throws an exception, and the exception exits the boundary of the observed join point.

Conceptual model:

~~~text
                   Enter selected join point
                              |
                              v
                     Execute original body
                              |
                 +------------+-------------+
                 |                          |
                 v                          v
           Normal return            Exit via exception
                 |                          |
                 +------------+-------------+
                              |
                              v
                     After/finally advice
                              |
                 +------------+-------------+
                 |                          |
                 v                          v
         Caller receives result     Exception continues
         per original contract      propagating per original contract
~~~

The diagram depicts **the ideal case where the advice itself does not alter the outcome**, and an activity actually gets the chance to exit its scope via one of the two paths above.

**Not every "error somewhere" counts as exceptional completion of the join point.** If a method catches an exception internally and returns a normal value, the outer join point **completed normally**. If an asynchronous task throws an error on another thread after the scheduling method already returned, the original method join point does not retroactively become an exceptional exit either.

## 4. Comparing before, after-returning, after-throwing, after/finally, and around

| Conceptual advice type | When does it run? | What to remember |
|---|---|---|
| **Before** | Before entering the selected activity, per tool-defined boundary | Does not prove the original body will subsequently succeed |
| **After-returning** | When the observed activity completes normally | Appropriate for boundary-level normal completion, not necessarily business success |
| **After-throwing** | When the observed activity exits via an exception recognized by the mechanism | Reflects only exceptions **exiting** the selected scope |
| **After/finally** | When the observed activity leaves scope normally **or** via exception | Appropriate for recording completion, cleanup, or restoring context |
| **Around** | Surrounds the selected activity, typically able to control continuing the original | Can simulate finally behavior via `try/finally`, though not every around preserves the original flow |

After/finally is **not** "after-returning plus after-throwing" in the sense of forcing the tool to execute two independent advices. In terms of **intended trigger conditions**, after/finally covers both exit types. Organization and ordering mechanisms may differ.

### 4.1. A common confusion example

An operation `pay()` returns a `PaymentResult.failed()` object without **throwing an exception**. From a method-execution perspective, that is a **normal return**. An after-returning advice can run even though the business result is "failed."

Conversely, an operation might succeed in business terms while another advice throws an exception during coordination. What gets observed as "exited with exception" depends on the advice composition boundary. Therefore, distinguish **business status** from **how the method terminated**.

## 5. Why is after/finally useful for cross-cutting concerns?

In an application with dozens of operations, the same policy may need to record completion time or restore state at many locations. If every method writes its own `try/finally` blocks, the policy becomes scattered and inconsistent.

An after/finally advice can centralize behavior:

- Mark `operation finished` as soon as a selected boundary is exited.
- Update a counter of **scope completions**, regardless of normal return or exception.
- Finish a duration measurement paired with a corresponding start timestamp.
- Clear or restore temporary context tied to that exact call scope.
- Clean up resources **created and owned by the policy layer itself**, under an explicit contract.
- Record an "exited operation" event without assuming success.

These are suitable examples when behavior applies across many join points and can be expressed as a policy independent of business logic. If cleanup requires deep understanding of the internal state of a specific transaction, hiding it inside an aspect can make the program harder to reason about and verify.

## 6. Java `try/finally` thinking to understand after/finally advice

In Java, a `finally` block executes when control leaves a `try` block normally, including via `return` or throwing an exception, **provided execution actually traverses the corresponding unwinding mechanism**.

Short example:

~~~java
static int calculate() {
    try {
        return 7;
    } finally {
        System.out.println("finish");
    }
}
~~~

This snippet is **isolated illustrative code**, not a standalone file. When calling `calculate()` normally, `finally` runs **before** the caller receives `7`.

With an exception:

~~~java
static void fail() {
    try {
        throw new IllegalArgumentException("invalid");
    } finally {
        System.out.println("finish");
    }
}
~~~

If the caller calls `fail()`, the `finish` message appears while the exception continues propagating, provided the `finally` block completes normally.

This is a **semantic analogy**. After/finally advice does not have to be implemented by the tool using literal `try/finally` syntax in source code. An AOP engine may weave bytecode, handle at call sites, wrap calls, or use other mechanisms. It must respect the limits of the corresponding join point model.

### 6.1. "Regardless of success or failure" has a scope

A sound statement is:

> When a join point **is selected, is observed by the mechanism, and leaves scope along a path supported by the advice**, after/finally advice aims to run on both the normal completion path and the exception-throwing path.

Do not promise that advice runs **after every conceivable crash**. For instance, a forcibly terminated process, an immediately halted JVM, power loss, or an infinite loop may prevent any scope-exit event from occurring to trigger after/finally.

## 7. Complete Java 17 example: normal and exception outcomes

The following example uses plain Java with no external library dependencies. An `invokeObserved` method acts as a wrapper simulating **before advice**, **after-returning**, **after-throwing**, and **after/finally** for a synchronous call.

**This is a conceptual simulation program**, not a self-weaving AOP implementation. In real AOP, a pointcut selects join points and a weaving mechanism attaches the corresponding advice.

Save file `FinallyAdviceDemo.java`:

~~~java
import java.util.concurrent.Callable;

public class FinallyAdviceDemo {
    static <T> T invokeObserved(String operation, Callable<T> work)
            throws Exception {
        System.out.println("[before] " + operation);
        try {
            T result = work.call();
            System.out.println("[after-returning] " + operation);
            return result;
        } catch (Exception error) {
            System.out.println("[after-throwing] " + operation
                    + ": " + error.getMessage());
            throw error;
        } finally {
            System.out.println("[after-finally] " + operation);
        }
    }

    public static void main(String[] args) throws Exception {
        int value = invokeObserved("success", () -> {
            System.out.println("[business] success");
            return 42;
        });
        System.out.println("[caller] value=" + value);

        try {
            invokeObserved("failure", () -> {
                System.out.println("[business] failure");
                throw new IllegalStateException("boom");
            });
        } catch (IllegalStateException error) {
            System.out.println("[caller] caught=" + error.getMessage());
        }
    }
}
~~~

Compile and run with Java 17 or newer:

~~~bash
javac FinallyAdviceDemo.java
java FinallyAdviceDemo
~~~

Exact stdout:

~~~text
[before] success
[business] success
[after-returning] success
[after-finally] success
[caller] value=42
[before] failure
[business] failure
[after-throwing] failure: boom
[after-finally] failure
[caller] caught=boom
~~~

### 7.1. Reading the success run line by line

1. Wrapper prints `[before] success`.
2. Business lambda runs and prints `[business] success`.
3. `work.call()` returns `42`, so the `after-returning` branch runs.
4. Before the wrapper function actually returns `42`, `finally` runs and prints `[after-finally] success`.
5. Only then can the caller print `[caller] value=42`.

This shows that **after/finally advice precedes the caller receiving the result** in this wrapper, even though the `return result` statement lies inside `try`.

### 7.2. Reading the failure run

1. Lambda prints `[business] failure`, then throws `IllegalStateException("boom")`.
2. Wrapper catches the exception in `catch (Exception error)`, prints the `after-throwing` branch, and rethrows **that same exception**.
3. `finally` still runs and prints `[after-finally] failure`.
4. Caller catches the exception and prints `[caller] caught=boom`.

This illustrates that **after/finally runs on both branches**. It does not swallow the original exception; `throw error` preserves the exception object in this situation.

### 7.3. Limitations of the demo program

- `Callable<T>` lets the lambda throw `Exception`. The `catch (Exception)` block in the example **does not catch `Error` subclasses**, yet `finally` can still run when an `Error` causes normal unwinding.
- The `after-returning` part is a `println` statement inside `try`; if that recording operation itself throws an error, the wrapper's `catch` branch would catch it too. Thus this is an easy-to-follow simulation **on the happy path**, not a guarantee of the exact exception-classification mechanism of every AOP system when multiple advices combine.
- No pointcut is automatically applied; only calls going through `invokeObserved` receive the additional behavior.
- Real advice may be configured in a different order, surround a different scope, or enforce different constraints on exceptions and return values. Always rely on the contract of the AOP mechanism in use.

## 8. What does "completion" mean depending on which join point has advice?

Do not treat "completion" as a generic event for the whole system. Choose the exact join point kind.

| Point kind per supporting model | Along which boundary is "completion" interpreted? |
|---|---|
| **Method execution** | The observed method body execution completes normally or throws an exception |
| **Method call** | The call activity observed at the call site leaves scope per tool semantics |
| **Constructor execution** | The corresponding constructor execution scope finishes; not automatically synonymous with full object lifecycle success |
| **Field get/set** | Field access activity completes if the model permits intercepting that point kind |
| **Event at another boundary** | Depends on the event and how the tool defines its lifecycle |

An AOP model that only supports method invocation via proxy **does not automatically intercept constructors, field accesses, or every internal call**. After/finally advice cannot run at a point kind that the tool does not recognize at all.

### 8.1. Method call and execution differ

A method can be called from multiple sites. Advice at a call site and advice at method execution can surround different regions; if both exist, combining nested calls may produce multiple recordings.

The entry/exit timing of a join point should not be inferred from a method name without specifying the **point kind** and **weaving scope**.

## 9. After/finally does not guarantee "success"

An operation can return normally while its business status is failure:

~~~java
record PaymentResult(boolean accepted, String reason) {}

PaymentResult pay() {
    return new PaymentResult(false, "insufficient balance");
}
~~~

This is an illustrative Java snippet, not a standalone program. The `pay()` method in the example **returns normally** with `accepted=false`. After-returning advice attached to method execution can be triggered; after/finally can run as well.

If you want to record two metrics—**completed calls** and **accepted payments**—you need two different criteria:

- **Completed calls:** counted upon leaving the exact scope.
- **Business-successful payments:** inspecting the `PaymentResult.accepted()` contract where the result can be determined, if the mechanism permits and observation is appropriate.

An exception can also be caught and handled **inside** the method. If the method ultimately returns normally, after-throwing at the outer method boundary does not automatically run for the internally handled exception.

**Takeaway:** "After completion" is **control-flow** semantics; "success" may be **business** semantics. The two concepts require separate documentation and testing.

## 10. Key question: does after/finally see exceptions caught internally?

Consider:

~~~java
int load() {
    try {
        return parseValue();
    } catch (IllegalArgumentException error) {
        return -1;
    }
}
~~~

This is an illustrative snippet. If `parseValue()` throws `IllegalArgumentException`, the `load()` method can return `-1` normally. An after/finally advice placed on **method execution of `load()`** still runs because the method completes; however, that **does not prove an exception escaped through the `load()` join point**.

An after-throwing advice at the `load()` boundary itself generally has no exception to observe in this case, because the exception was already handled internally.

Conversely, if advice is attached to the join point corresponding to `parseValue()` and the exception escapes from that method itself, advice at the `parseValue()` boundary can see the failure path.

Therefore, always state clearly: **"which point did the exception escape from?"** You cannot rely on a single after/finally log line to conclude where an error originated or the final status of the entire request.

## 11. Final advice can accidentally mask the original exception

In Java, if a `finally` block throws an exception itself, it can replace a pending return result or a propagating exception.

Isolated example:

~~~java
static int example() {
    try {
        return 5;
    } finally {
        throw new IllegalStateException("logging failed");
    }
}
~~~

This method **does not return `5` normally**; the exception inside `finally` replaces the return. This is why an observational after/finally advice must be particularly careful.

Another case:

~~~java
static void exampleFailure() {
    try {
        throw new IllegalArgumentException("business failed");
    } finally {
        throw new IllegalStateException("cleanup failed");
    }
}
~~~

The `cleanup failed` exception replaces the `business failed` exception path in this snippet. Do not assume both exceptions are automatically preserved side by side when writing a `finally` block like the above.

### 11.1. Principles when writing observational advice

For advice meant purely for logging or metrics, the goal is usually **not altering business behavior**. Design it so logger/telemetry failures do not arbitrarily mask the root cause. Error policy choice depends on how mandatory the observation is: best-effort recording, routing errors to another channel, or intentionally failing the operation.

If cleanup is **mandatory to preserve safety/correctness**, do not automatically swallow every cleanup exception. When multiple errors occur, error reporting must be clearly defined and tested.

### 11.2. Why avoid `return` inside `finally`?

~~~java
static int badExample() {
    try {
        throw new IllegalStateException("root problem");
    } finally {
        return 10;
    }
}
~~~

This snippet intentionally illustrates an **anti-pattern**. In Java, a `return` inside `finally` suppresses a pending exception path and causes the caller to receive `10`. Advice simulating after/finally must not accidentally do the same by overriding results or discarding original behavior.

## 12. After/finally vs. try-with-resources

Java has **try-with-resources**, a resource management construct invoking `AutoCloseable.close()` as soon as scope exits. When both the main body and `close()` throw errors, Java uses **suppressed exceptions** to typically retain the primary exception while storing the resource-closing error as a secondary suppressed exception.

Example:

~~~java
try (var stream = openStream()) {
    consume(stream);
}
~~~

This is non-standalone conceptual code; `openStream` and `consume` are undefined. It illustrates **resource ownership**: code that opens the stream can manage its lifecycle in place via try-with-resources.

After/finally advice can be useful when an aspect owns a **per-call context** requiring cleanup across many methods. However, it should not arbitrarily replace intentional business resource management in the owning layer.

For instance, a connection or stream opened inside a business branch that must close under its own contract should generally be managed at that ownership boundary. An aspect that only knows a method "finished" might **not know** which resources remain valid or need to be handed off to the caller.

## 13. Thread-bound context cleanup: using `finally` properly

A natural fit for the before + after/finally pattern is **temporarily setting a context** (such as a correlation ID for tracing) on entering an activity and **restoring the previous context** upon leaving.

Difficulty arises with **nested** calls: an inner layer should not simply wipe out the outer layer's context. You must save the state prior to entry and restore it accurately on exit.

### 13.1. Standalone runnable Java 17 program

Save file `ContextCleanupDemo.java`:

~~~java
import java.util.concurrent.Callable;

public class ContextCleanupDemo {
    private static final ThreadLocal<String> CONTEXT = new ThreadLocal<>();

    static <T> T withContext(String value, Callable<T> operation)
            throws Exception {
        String previous = CONTEXT.get();
        CONTEXT.set(value);

        try {
            return operation.call();
        } finally {
            if (previous == null) {
                CONTEXT.remove();
            } else {
                CONTEXT.set(previous);
            }
        }
    }

    static String context() {
        return String.valueOf(CONTEXT.get());
    }

    public static void main(String[] args) throws Exception {
        System.out.println("before=" + context());

        withContext("outer", () -> {
            System.out.println("outer-enter=" + context());

            withContext("inner", () -> {
                System.out.println("inner=" + context());
                return null;
            });

            System.out.println("outer-restored=" + context());
            return null;
        });

        System.out.println("after-outer=" + context());

        try {
            withContext("failure", () -> {
                System.out.println("failing=" + context());
                throw new IllegalStateException("boom");
            });
        } catch (IllegalStateException error) {
            System.out.println("caught=" + error.getMessage());
        }

        System.out.println("after-error=" + context());
    }
}
~~~

Run:

~~~bash
javac ContextCleanupDemo.java
java ContextCleanupDemo
~~~

Exact stdout:

~~~text
before=null
outer-enter=outer
inner=inner
outer-restored=outer
after-outer=null
failing=failure
caught=boom
after-error=null
~~~

### 13.2. Lessons from the example

- Before entering the scope, `ThreadLocal` has no value on the current thread, so `String.valueOf(null)` produces the string `"null"`.
- The `inner` scope retains `previous="outer"`, and later **restores outer** rather than removing it.
- When the `outer` scope finishes, the previous value was null, so `remove()` avoids retaining an unneeded value on the thread.
- The `failure` call throws `IllegalStateException`; `finally` still restores the previous value, so the caller sees `after-error=null`.

This is a **plain Java wrapper** illustrating cleanup behavior similar to after/finally. It does not self-weave and only runs when the caller invokes `withContext`.

### 13.3. Warning regarding asynchrony

`ThreadLocal` is bound to the **current thread**. When an operation submits a task to run on another thread, the completion of the task-submitting call and the actual completion of the work are **not synonymous**. Do not assume the context in the example propagates to other threads, especially when using thread pools or other concurrency models.

If context must travel across asynchronous tasks, you need a dedicated **propagation/detachment and cleanup** mechanism at the task-execution boundary itself; after/finally on the initial scheduling method does not automatically manage work lifecycle on other threads.

## 14. Before and after/finally must pair the same scope

When before creates temporary state, after must clean up **the corresponding state**.

A common bug:

~~~text
before: increment context depth
after-finally: set depth = 0
~~~

If join points are nested, resetting to 0 in the inner branch corrupts the outer branch's state. You need a **stack** structure, balanced counters, or a save-and-restore mechanism.

Similarly, if after/finally reads a start timestamp to compute duration, ensure each **execution** has its own start record. Never use a single simple global variable for concurrent requests.

### 14.1. "Once before, once after" is not automatically guaranteed across multiple aspects

If the before pointcut and after pointcut differ, or another advice prevents the original body from running, an imbalance can occur. An **around** boundary using `try/finally` wrapping the exact continued execution sometimes expresses the entry/exit pair more clearly, though it still must obey the AOP mechanism's semantics.

When multiple advices exist, entry/exit points and actual execution order must be verified. Do not use advice names as proof that every execution branch is covered.

## 15. Ordering of multiple advices: which after/finally runs first?

Suppose two aspects apply to the same join point:

- One aspect measures duration.
- One aspect sets trace context and cleans up the context on exit.

If the duration-measuring aspect sits **outside** the context aspect, the measurement may include trace setup/teardown overhead. If it sits inside, the measurement may exclude those steps.

Nesting model:

~~~text
outer.before
    inner.before
        business
    inner.after-finally
outer.after-finally
~~~

This is the order when **wrappers are nested as diagrammed**. AOP tools may have their own precedence rules or ordering configurations; do not infer order merely from class names or declaration times.

### 15.1. Exceptions from an inner advice

If an inner advice throws an error during cleanup, an outer advice may see an exit path different from the original exception, depending on composition semantics. This matters when designing timers, loggers, and error-handling policies.

Test **both when the original body throws an error** and **when an advice itself raises an error**, rather than testing only success-branch output.

## 16. Not every failure triggers after/finally

The phrase "regardless of success or failure" has a prerequisite: **the observed join point must have been triggered and have an exit path handled by the tool**.

Situations to distinguish:

1. **Pointcut does not select the point:** the call does not match the name, signature, or dynamic condition → this pointcut's after/finally does not run.
2. **Point outside the join point model:** the tool does not support that point kind (e.g., field access when only method proxies exist) → there is no point to attach advice to.
3. **Bypasses weaving/runtime path:** the caller invokes the target object directly instead of the required proxy → the proxy mechanism does not observe it.
4. **Point never actually executes:** the code branch is not taken → no corresponding invocation occurs.
5. **Error occurs before the selected point:** e.g., argument evaluation throws before constructor execution begins → after/finally on constructor execution has no started activity to handle.
6. **Activity never finishes:** a method waits indefinitely or an infinite loop never exits scope → no "after" event occurs.
7. **Process terminates abnormally:** runtime is forcibly killed, power fails, or termination skips normal unwinding → no guarantee cleanup runs.
8. **An enclosing around advice skips the original body:** the original execution point may never occur; whether an after advice runs depends on the exact scope and how advices are organized.

Do not turn after/finally into a mechanism **guaranteeing durable event delivery** across every scenario. For auditing requirements that cannot lose records even on process crashes, use transactional storage or an appropriate durable design.

## 17. Completion advice and async tasks: completion of what?

Suppose:

~~~java
Future<?> future = executor.submit(() -> performLongJob());
~~~

This is an illustrative Java snippet, not a standalone program. If after/finally advice is attached to the **scheduling or submit method**, it may run when the method returns the `Future`, while the actual work has not finished yet.

Distinct timestamps:

~~~text
T0: enter submit(...)
T1: submit(...) returns Future   ← method execution ends
T2: task starts on worker
T3: task completes / fails       ← work lifecycle ends
~~~

After/finally at `submit`'s join point reflects boundary **T1**. To observe **T3**, you need a join point or callback/completion mechanism aligned with the task's lifecycle.

A method can return a `CompletionStage` or an object representing an asynchronous activity. Returning that representative object normally does not mean the task will complete successfully. Advice attached to method return does not inherently know the final outcome of the task unless the mechanism provides an additional state-tracking contract.

## 18. Completion advice and resource cleanup: who owns the resource?

Cleanup should follow **ownership**. An aspect can create a timer or context scope in before/around and clean it up in after/finally. However, if a resource is opened by business logic and its reference is returned for the caller to keep using, an advice that "sees the method finished" must not arbitrarily close that resource.

For example, `openStream()` returns an `InputStream` that the caller must read after the call returns. If after/finally closes the stream as soon as the method returns, the caller receives an unusable resource.

Therefore, do not equate:

- **Ending a method call.**
- **Ending resource ownership.**
- **Ending an entire transaction or request.**

After/finally is placed correctly when the cleanup scope **truly ends together with the join point**. If the lifecycle is longer, a different boundary is needed.

## 19. Dynamic conditions in pointcuts can make `finally` counts differ from expectations

A pointcut might select `processOrder` only when the argument `priority=true`. Calls to `processOrder(false)` still execute business logic, yet do not match the pointcut and **do not run that pointcut's after/finally advice**.

Conceptual pseudocode:

~~~text
pointcut observed:
    execution(processOrder(boolean priority))
    AND priority = true

after-finally observed:
    record("selected invocation finished")
~~~

This is **not the syntax of a specific AOP tool**. Meaning: after/finally occurs when the **selected join point** leaves scope. You cannot use the count of recorded lines to deduce total calls to `processOrder` if the pointcut covers only a subset.

Besides dynamic conditions, weaving scope can also limit observation. The number of advice occurrences must be interpreted relative to the **set of join points actually selected and traversing the interception mechanism**.

## 20. Designing a duration timer with after/finally

A useful example is measuring synchronous duration:

~~~text
before:
    t0 = monotonicTime()

after-finally:
    elapsed = monotonicTime() - t0
    recordElapsed(elapsed)
~~~

The pseudocode above is a conceptual model. In Java, a source for elapsed-interval timing is `System.nanoTime()`; its value measures **elapsed differences** rather than wall-clock calendar timestamps.

Checklist items:

- Each selected join point invocation has its **own `t0`**, including nested and concurrent calls.
- `t0` must be created at the right boundary and remain accessible when after/finally runs.
- Duration reflects **the portion enclosed by the advice**, not automatically the entire business lifecycle.
- Ending with an exception still has a duration; classifying success/failure requires extra information.
- If the logger/metrics fail, they must not inadvertently mask a business exception.
- The overhead of the measurement system itself should be evaluated on high-frequency join points.

Do not print a specific duration number as if it were deterministic stdout: timings depend on the machine and runtime environment.

## 21. Common mistakes when designing after/finally advice

### 21.1. Labeling "SUCCESS" when only exit is known

Wrong: after/finally always logs `SUCCESS`. That causes the exception branch to be reported as successful too.

Fix: log `FINISHED` if only scope exit is known; log success/failure based on **valid result/exception information**.

### 21.2. Leaving `ThreadLocal` behind after the call finishes

If before sets context and after/finally fails to clear/restore it, a thread pool may reuse the thread carrying stale context. Fix with a scoped save-and-restore structure and test both error and nested branches.

### 21.3. Operations in `finally` losing the original exception

Logging, serializing data, or closing resources can itself fail. You need an explicit error-handling contract to avoid unintentionally replacing the primary cause.

### 21.4. Assuming after/finally always runs once

An infinite loop never exits; an around advice can skip the original body; a pointcut may not match; a mechanism may observe points at multiple wrapper layers. Count occurrences according to the **exact join point and exact runtime path**.

### 21.5. Confusing method return with async work completion

If a method returns a handle to running work, the method's after/finally only observes the method. To measure the work, identify the task completion boundary.

### 21.6. Cleaning up resources without ownership

An aspect automatically closing returned objects or resources still used by the caller can break the API contract. Cleanup must align with resource ownership.

### 21.7. Ignoring multiple advice ordering

An aspect modifying context and an aspect reading context can interact differently depending on entry/exit order. Specify boundaries, ordering, and test combined behavior.

## 22. Process for designing and verifying an after/finally advice

1. **State the exact goal:** recording "left scope", cleaning context, measuring duration, or enforcing which policy?
2. **Select the join point kind:** method execution, method call, or another kind supported by the tool?
3. **Define the pointcut:** which points are included, excluded, and which dynamic conditions could prevent the advice from running?
4. **Identify the completion boundary:** normal return, exception escaping the join point, or a longer lifecycle like an async task?
5. **Determine data/resource ownership:** after/finally only cleans up state belonging to that exact scope.
6. **Design the advice's error policy:** if cleanup/logging itself fails, what happens, and is the root cause preserved?
7. **Account for nesting, concurrency, and aspect order:** do you need save-and-restore context, per-invocation data, or precedence configuration?
8. **Test the return branch:** advice runs the right number of times, caller receives the untouched result.
9. **Test the throw branch:** advice runs the right number of times, original exception and error type are not lost unintentionally.
10. **Test non-matches and non-woven paths:** do not misinterpret missing advice as a successful call.
11. **Test async lifecycles if applicable:** are method completion and task completion distinguished?
12. **Observe in a realistic environment:** document the AOP tool, supported join point kinds, and weaving scope; do not extrapolate from a plain Java wrapper example to every tool.

A good after/finally policy must be **accurate in scope, accurate in timing, and safe on errors**, not merely emit two log lines in a trivial example.

## 23. Self-check exercises

### Exercise 1. Normal return

A `getTotal()` method returns `0` normally. The pointcut selects that method. Does after/finally advice run?

**Answer:** under standard after/finally semantics, yes, when the observed join point completes normally. The value `0` does not turn the call into a failure.

### Exercise 2. Exception escaping a method

A method throws `IllegalArgumentException` to the caller. What roles do after-returning, after-throwing, and after/finally play?

**Answer:** after-returning attached to the method boundary **is not triggered for the throw path**; after-throwing fits the exception path; after/finally aims to run when exiting scope on this path. The specific mechanism determines detailed ordering and conditions.

### Exercise 3. Internally handled exception

Method `load()` catches an exception and returns `-1`. Is an after-throwing advice attached to `load()` triggered because "there was an error inside"?

**Answer:** Not for that reason alone. At `load()`'s boundary, the method returns normally. After/finally still runs when the method exits scope.

### Exercise 4. Non-terminating loop

A selected method gets stuck in an infinite loop. Has after/finally definitely run?

**Answer:** Not yet. There has been no normal or exceptional scope exit to trigger "after" behavior.

### Exercise 5. Exception from advice

A business operation throws `IllegalStateException("business")`, and then logging inside `finally` throws `IllegalArgumentException("log")`. Is the caller guaranteed to receive the original business error?

**Answer:** No. If written directly in a Java `finally` that throws a new exception, that error can replace the propagating exception. You need an explicit error/cleanup policy and tests.

### Exercise 6. Asynchronous task

An `enqueue()` method returns quickly while a worker processes the job several minutes later. What does after/finally on `enqueue` signify?

**Answer:** It signifies that the execution of `enqueue` left its scope; it does not prove the worker has finished or succeeded.

### Exercise 7. Nested context

An outer advice sets context `"outer"`; an inner advice sets `"inner"`. Inner finishes. Which value should be restored?

**Answer:** The previous value **`"outer"`**, rather than clearing everything, if the contract requires nested context.

### Exercise 8. Non-matching pointcut

Method `saveDraft()` is not in a pointcut selecting `submit*`. Must that pointcut's after/finally advice run because the method finished?

**Answer:** No. Only join points **selected and observed by the interception mechanism** fall within that advice's scope.

## 24. Key takeaways

- **After/finally advice** expresses behavior upon leaving a selected join point, on both **normal return** and **exceptional exit** per tool semantics.
- **After-returning**, **after-throwing**, and **after/finally** have distinct meanings; do not say "after" while ignoring the differences.
- "Completion" refers only to **the observed boundary**, not automatically "business success," "entire request completion," or "async task completion."
- After advice runs, **return values and original exceptions** should be preserved per contract; code in `finally` that throws can alter that.
- When cleaning up, follow **resource ownership**, **context scope**, and safety under **nested/concurrent calls**.
- **Pointcuts** decide which points have advice; **weaving** and runtime paths decide which points are actually observed. Activity outside the join point model will not be covered by a broad after/finally advice.
- Non-exiting flows, process termination, and tasks outliving the method carry no guarantee that "final advice will run."

Always ask two questions when designing: **"Which exact activity finished?"** and **"If this advice itself fails, are the original activity's result and exception still preserved properly?"** That is the line between a verifiable after/finally advice and technical behavior that can silently corrupt the program.
