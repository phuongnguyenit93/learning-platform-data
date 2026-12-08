# Continuing Original Behavior via proceed or Equivalent Mechanisms in Around Advice

> **Goal:** Understand the role of `proceed` — or an equivalent continuation mechanism — in **around advice** in Aspect-Oriented Programming (AOP). Understand why calling `proceed` is usually how execution flow is allowed to continue; how the continuation point may pass through other advice before reaching business behavior; and the consequences of not calling it, calling it once, calling it multiple times, passing different arguments, replacing the return value, or handling exceptions.

## 1. The problem: wrapping advice must decide whether to continue

In simpler advice types, execution timing is fixed: run before the original part begins, after the original part completes normally, or when it ends with an exception.

**Around advice** differs in that it wraps a selected operation and can **decide when, under what conditions, and how execution flow continues**. That allows it to implement policies such as:

- Timing and observing both before and after an execution.
- Checking conditions and then permitting or denying the next operation.
- Logging before a call, after returning, and on error.
- Wrapping an execution boundary in `try/finally` to clean up context.
- With **mechanisms that permit it**, adjusting arguments, returning a replacement result, or re-executing the continuation.

The key mechanism is commonly represented by a call to `proceed()`, `next()`, `continuation.invoke()`, `invocation.proceed()`, or an equivalent interface. These are **conceptual** names, not mandatory syntax across all AOP implementations.

Short model:

~~~text
Caller
  |
  v
[ Around advice: before ]
  |
  | proceed()
  v
[ Next execution part: other advice and/or original part ]
  |
  v
[ Around advice: after ]
  |
  v
Caller
~~~

**Key takeaway:** In a chain with multiple advice, `proceed` usually means **continuing to the next link**, not necessarily **calling the original method directly and immediately**.

## 2. Identifying the exact continuation before proceeding

A **join point** is an execution location where interception can occur; a **pointcut** selects a set of join points; **weaving/interception** determines whether advice is actually wired into the call path. Once **around advice** receives control, the **`proceed` (continuation)** operation hands off to the remainder of the advice chain and may eventually reach the target. It does not inherently call the target directly.

Before reading a `proceed` call, check three independent things:

1. **Which execution point is selected?** Do the pointcut and AOP mechanism actually cover this call?
2. **Which advice sits inside?** The continuation may pass through another advice before reaching business logic.
3. **Does the current layer call proceed, and how many times?** An inner advice may short-circuit, throw an error, or repeat continuation if the mechanism allows.

An aspect organizes pointcuts/advice for a cross-cutting concern; it does not change these questions. In this lesson, the focus is on **the semantics of calling proceed**. Lessons on not calling it, altering arguments, retry, and exception handling apply this same boundary to their specific contracts.

## 3. Basic conceptual syntax

An around advice pattern can be expressed as:

~~~text
around selectedJoinPoint:
    before()
    result = proceed()
    after()
    return result
~~~

This is **pseudocode**, not a standalone Java program or a specific aspect language.

Meaning:

1. `before()` runs when the advice receives control.
2. `proceed()` allows the next operation in the interception chain to execute.
3. If the next part **returns normally**, the variable `result` receives the outcome.
4. `after()` runs after `proceed` returns normally.
5. `return result` passes the result back to the outer calling layer.

This pattern **does not yet** capture the full error branch: if `proceed()` throws an exception, the `after()` statement immediately following it is skipped under normal control flow. Handling both exit paths requires appropriate `try/catch/finally`.

### 3.1. Pattern preserving results and exceptions

~~~text
around selectedJoinPoint:
    before()
    try:
        result = proceed()
        afterSuccess(result)
        return result
    catch error:
        afterFailure(error)
        throw error
    finally:
        afterExit()
~~~

Illustrative intent:

- Do not silently swallow exceptions from the next part.
- Record **success** only after the next part returns normally.
- Record **failure** only for exceptions that actually escape that boundary.
- `afterExit` targets both exit paths if proper unwinding occurs.

The pattern above is a **logical idea**; it does not assert that all tools support this exact syntax or that all exception types share the same semantics. If `afterSuccess`, `afterFailure`, or `afterExit` itself raises an error, that can alter the final outcome. An explicit error policy is needed.

## 4. Proceed is a continuation, not just a re-call to the same method name

When multiple around advice exist, the chain may look like this:

~~~text
Caller
  |
  v
Around A
  |  A.proceed()
  v
Around B
  |  B.proceed()
  v
Original operation
  |
  v
Around B receives result
  |
  v
Around A receives result
  |
  v
Caller receives result
~~~

If A logs "A before", B logs "B before", the original part prints "business", then B prints "B after", and A prints "A after", the expected order is:

~~~text
A before
B before
business
B after
A after
~~~

In this nesting:

- `A.proceed()` transfers control to **B**, not necessarily straight into business logic.
- `B.proceed()` then advances to **the original part** if no further inner wrapping advice remain.
- Results and exceptions unwind back up through the wrapping layers, like a call stack.
- Ordering policies determine who is the outer/inner layer; **never guess order** from aspect names or declaration positions unless the mechanism specifies so.

Think of `proceed` as a "continuation" handed to the advice: it represents the remainder of processing that the advice may allow to proceed under contract.

## 5. Three basic scenarios: zero calls, one call, multiple calls

### 5.1. Not calling proceed

~~~text
around selectedJoinPoint:
    if forbidden():
        return rejection
    return proceed()
~~~

If `forbidden()` holds and the advice returns immediately, the continuation is not executed **in models allowing such short-circuiting**.

Potential consequences:

- The original business logic **does not run** on this pass.
- Advice **lying inside the continuation** also do not run.
- Advice **lying outside** the current advice can still run their post-processing after receiving the result.
- The caller receives the replacement value if the join point kind and contract permit.

Extreme caution is warranted: if a pointcut is too broad or rejection logic is wrong, advice may accidentally skip critical business operations. Not every join point kind allows returning an arbitrary value when skipping proceed.

### 5.2. Calling proceed once

~~~text
around selectedJoinPoint:
    before()
    result = proceed()
    after()
    return result
~~~

This is the most common form for preserving original behavior under an observational policy: **a single continuation**, returning the result unchanged, without intentionally altering the original execution count.

However, a single `proceed` at an outer layer **does not guarantee** the original part runs exactly once: an inner advice may skip it, throw its own error, or—if the mechanism allows—proceed multiple times. Only by verifying the whole chain can you conclude how many times business logic runs.

### 5.3. Calling proceed multiple times

~~~text
around selectedJoinPoint:
    first = proceed()
    second = proceed()
    return second
~~~

This is **conceptual pseudocode**, not syntax or guaranteed behavior for every AOP system. Some mechanisms around join points support multiple continuations; some allow only one, or impose strict limits depending on point kind.

If each `proceed` restarts the remainder of the chain, the original part **may run multiple times**: two data writes, two outgoing requests, two debits, or two published events. Retry is only reasonable when the operation is **idempotent** or has proper deduplication guarantees. Multiple proceed must not be treated as a default safe retry mechanism.

## 6. Java 17: building an around/continuation chain in pure Java

The following is a **runnable educational model**. We define:

- `Invocation`: a unit of execution continuation.
- `Around`: a link receiving the continuation to the remaining chain.
- `run(...)`: constructs the chain by letting the current advice call the next link; when out of advice, it calls the business function.
- `trace`: an around advice observing before, after-success, exception, and finally.
- `audit`: an inner around advice.
- `block`: an around advice returning a replacement without calling next.

**This program does not weave into Java bytecode and is not the syntax of any specific AOP library.** It accurately illustrates the `proceed/next` model using Java 17 functions.

Save the file **`ProceedChainDemo.java`**:

~~~java
import java.util.List;

public class ProceedChainDemo {
    @FunctionalInterface
    interface Invocation {
        String proceed() throws Exception;
    }

    @FunctionalInterface
    interface Around {
        String invoke(Invocation next) throws Exception;
    }

    static String run(List<Around> chain, int index, Invocation original)
            throws Exception {
        if (index == chain.size()) {
            return original.proceed();
        }
        Around current = chain.get(index);
        return current.invoke(() -> run(chain, index + 1, original));
    }

    public static void main(String[] args) throws Exception {
        Around trace = next -> {
            System.out.println("trace before");
            try {
                String result = next.proceed();
                System.out.println("trace success " + result);
                return result;
            } catch (Exception error) {
                System.out.println("trace error " + error.getMessage());
                throw error;
            } finally {
                System.out.println("trace finally");
            }
        };

        Around audit = next -> {
            System.out.println("audit before");
            String result = next.proceed();
            System.out.println("audit after");
            return result;
        };

        Invocation success = () -> {
            System.out.println("business success");
            return "OK";
        };

        String value = run(List.of(trace, audit), 0, success);
        System.out.println("caller result " + value);

        Invocation failure = () -> {
            System.out.println("business failure");
            throw new IllegalStateException("boom");
        };

        try {
            run(List.of(trace, audit), 0, failure);
        } catch (IllegalStateException error) {
            System.out.println("caller caught " + error.getMessage());
        }

        Around block = next -> {
            System.out.println("blocked");
            return "DENIED";
        };

        String denied = run(List.of(trace, block, audit), 0, success);
        System.out.println("caller result " + denied);
    }
}
~~~

Compile and run:

~~~bash
javac ProceedChainDemo.java
java ProceedChainDemo
~~~

**Exact stdout:**

~~~text
trace before
audit before
business success
audit after
trace success OK
trace finally
caller result OK
trace before
audit before
business failure
trace error boom
trace finally
caller caught boom
trace before
blocked
trace success DENIED
trace finally
caller result DENIED
~~~

### 6.1. Reading the success pass

The chain `[trace, audit]` is passed into `run`.

1. `trace` prints `trace before`.
2. `trace` calls `next.proceed()`, transferring control to `audit`.
3. `audit` prints `audit before`, then calls next.
4. Since no advice remain, `run` calls `original.proceed()`.
5. Business logic prints `business success` and returns `"OK"`.
6. `audit` receives the result, prints `audit after`, and returns the value unchanged.
7. `trace` receives `"OK"`, prints `trace success OK`, then `finally` prints `trace finally`.
8. The caller receives and prints `caller result OK`.

`audit after` appears before `trace success OK` because **audit sits inside trace**.

### 6.2. Reading the failure pass

`failure` throws `IllegalStateException("boom")`. Advice `audit` has no catch/finally, so `audit after` **does not appear**. The exception propagates up to `trace`; `trace` logs the error, rethrows it, and runs `finally`. The caller catches the exact exception type and prints `caller caught boom`.

From this we learn:

- `proceed()` can either **return** or **throw an exception**.
- Statements placed **after** `proceed` run only when execution reaches them.
- `finally` is useful for handling scope exit on both normal and exceptional paths.
- If an advice throws a new exception itself, the original error may be replaced; the example above avoids doing so.

### 6.3. Reading the block case

The final chain is `[trace, block, audit]`.

- `trace` starts and calls `next.proceed()`.
- `block` prints `blocked` and returns `"DENIED"` **without calling next**.
- Therefore `audit` and `success` **do not run**.
- The outer `trace` still receives a normal return value `"DENIED"`, prints `trace success DENIED`, and then `trace finally`.

Subtle point: **"trace success" in the program only means the continuation returned normally**, not that the original business behavior ran or that a business transaction succeeded. This is why observability systems must distinguish normal return, short-circuit, business status, and original execution outcomes.

## 7. Not calling proceed does not mean stopping the entire world

An around advice skipping `proceed` only affects **the continuation inside it** according to the AOP system's composition model.

The following behaviors **can still happen**:

- Outer wrapping advice receiving the result, processing, or logging it.
- Operations already executed before entering the current advice.
- Asynchronous tasks already dispatched elsewhere.
- Caller-side code after receiving the replacement value.
- Other join points not belonging to this chain.

Hence, a short-circuited point is not a command to "cancel the entire request" unless the application's result and contract truly mean that.

If using short-circuiting for access control, you must ensure safety across **every entry path** and every dispatch mechanism. A pointcut can miss join points or a call can bypass weaving, so a single advice must not be treated as sufficient proof of a mandatory security policy.

## 8. Calling proceed multiple times: demonstration and risks

To visualize the difference between one and two continuations, use the second Java 17 program. The program **defines its own** continuation capable of being called multiple times; it does not assert that all real-world AOP tools permit this.

Save the file **`RepeatProceedDemo.java`**:

~~~java
public class RepeatProceedDemo {
    @FunctionalInterface
    interface Invocation {
        String proceed();
    }

    @FunctionalInterface
    interface Around {
        String invoke(Invocation continuation);
    }

    static String apply(Around advice, Invocation original) {
        return advice.invoke(original);
    }

    public static void main(String[] args) {
        int[] calls = {0};

        Invocation operation = () -> {
            int count = ++calls[0];
            System.out.println("business invocation " + count);
            return "value-" + count;
        };

        Around twice = next -> {
            String first = next.proceed();
            System.out.println("first=" + first);
            String second = next.proceed();
            System.out.println("second=" + second);
            return second;
        };

        String result = apply(twice, operation);
        System.out.println("caller=" + result);
        System.out.println("count=" + calls[0]);
    }
}
~~~

Run:

~~~bash
javac RepeatProceedDemo.java
java RepeatProceedDemo
~~~

**Exact stdout:**

~~~text
business invocation 1
first=value-1
business invocation 2
second=value-2
caller=value-2
count=2
~~~

In the model defined by this program, each `next.proceed()` re-executes the `operation` lambda. Thus the number of business runs equals **2** even though the caller only called `apply(...)` once.

**Do not apply this reasoning mechanically to every advice runtime.** Some AOP systems restrict continuation call counts, have special semantics for constructors and field accesses, or use invocation state that cannot be safely replayed. For real retries, you must study the continuation contract and the business logic's idempotency.

### 8.1. Repeating can repeat inner advice as well

If the continuation comprises `[audit, business]`, calling it multiple times may run **both audit and business multiple times**. At a boundary with multiple aspects, this makes record counts, measurement counts, and business execution counts differ from initial expectations.

Do not count only the outer advice's `proceed`; examine **the complete continuation call tree**.

## 9. Proceed and the principle of preserving method contracts

An around advice used on an operation returning a result should consider the following properties:

### 9.1. Return value

If the original part returns an `Order`, a logging-only advice should normally **return that exact `Order`**. Returning `null`, a value of another type, or a replacement object can violate the API or cause errors in the caller.

In models allowing result transformation, transformation must be **intentional with a clear contract**, not an accidental side effect.

### 9.2. Exceptions

If `proceed` throws an exception, a standard observational advice should record it and **rethrow the appropriate exception**. Swallowing the error can turn a failed task into a fake normal state; wrapping arbitrarily can break contracts the caller relies on.

If the goal is converting errors into a controlled result form, design this as an explicit **error policy** tested against the permitted exception types.

### 9.3. Invocation count

A standard timing advice should avoid calling `proceed` twice. If retrying, you must account for re-execution permissions, side effects, transactions, timeouts, and duplicate data risks.

### 9.4. Arguments

If the mechanism allows calling the continuation with new arguments, the advice must preserve types, order, count, and invariants. Do not assume every join point kind allows argument modification, or that `proceed(newArgs)` syntax works identically across tools.

### 9.5. Object and thread context

Target object, receiver, caller, and thread context can be distinct pieces of information. When altering conditions or moving `proceed` onto another thread, advice semantics and context relationships may change. Unless the tool documents asynchronous continuation, do not rely on it as a default.

## 10. Proceed with modified parameters

Some AOP models allow around advice to **resupply arguments** upon continuing. Others only support continuing with the original arguments or impose specific binding rules.

Conceptual illustration:

~~~text
around selectedCall(originalArguments):
    checked = normalizeAndValidate(originalArguments)
    return proceed(checked)
~~~

This is **pseudocode**, not unified syntax. Questions to clarify:

- Can argument **values** be changed?
- Can argument **count**, **types**, or **target object** be changed?
- At **which point** do the new arguments take effect: call site, execution, or a continuation spanning multiple advice?
- If another advice sits inside, does it observe **the original arguments** or **the replaced arguments**?
- Does the change affect dynamic pointcut evaluation and selection conditions of subsequent advice?

You should not secretly normalize/transform data inside an advice "registered on every method" without a business contract. Type or semantic mismatches can introduce subtle bugs.

### 10.1. Distinguishing readable data from modification rights

A model's ability to **read** arguments at a join point does not imply the right to **replace** arguments upon proceed. Both capabilities must be checked separately in the tool documentation.

## 11. Around advice and exception flow

Consider the model:

~~~text
around:
    before()
    result = proceed()
    after()
    return result
~~~

If `proceed` throws an exception, `after()` is skipped. To observe errors:

~~~text
around:
    before()
    try:
        result = proceed()
        afterSuccess(result)
        return result
    catch error:
        recordFailure(error)
        throw error
    finally:
        restoreContext()
~~~

**Do not assume `finally` is guaranteed under every absolute catastrophe:** if the process is forcibly terminated, an error prevents VM unwinding, or an operation never returns/throws, there is no such guarantee.

### 11.1. Exceptions originating inside advice

If `afterSuccess()` throws an error itself, the caller may receive an error from the advice instead of the normal business result. If `restoreContext()` in `finally` throws an error itself, it may mask the original propagating exception.

For best-effort logging/metrics, an error-handling policy is needed so observation does not arbitrarily break business logic. For cleanup operations mandatory for correctness, you should not simply swallow all errors; you need a clear contract regarding primary exceptions and secondary error details.

### 11.2. Returning inside finally is an anti-pattern

In Java, a `return` or `throw` originating from `finally` can override a pending outcome. Around advice models performing cleanup should avoid returning new values inside the cleanup section unless there is a very explicit outcome-conversion policy.

## 12. Advice chaining: who calls whom, and entry/exit order?

Suppose there are three around advice:

- **A** sets trace context.
- **B** checks access policy.
- **C** measures timing.
- **Original** runs business logic.

One nesting order could be:

~~~text
A.before
  B.before
    C.before
      Original
    C.after
  B.after
A.after
~~~

However, with a "deny if unauthorized" policy, if **B does not call proceed**:

~~~text
A.before
  B.before
  B.denied
A.after
~~~

Then **C does not run** and Original does not run, yet A still gets a chance to run its post-processing if A transferred control to B and B returned normally.

### 12.1. Importance of ordering

If the requirement is "every denial must also be timed," you must choose an appropriate metrics boundary — placing it outside the advice capable of blocking, or selecting a different observation point. If metrics sit inside the skipped branch, they receive no data for denials.

If the requirement is "every denied request must be audited," you cannot arbitrarily place auditing inside a blocking advice and still expect every case to appear in the audit log.

**Pointcuts determine the set of candidate points**, whereas **ordering** determines the nesting structure and actual coverage of each advice in a chain.

## 13. Not proceeding and replacement returns: power comes with constraints

An around advice can short-circuit in some models. However, replacing behavior is only safe when its meaning is well-defined:

- For a **boolean-returning method**, is `false` a valid denial?
- For an **object-returning method**, is `null` within contract?
- For a **`void` method**, short-circuiting means not executing business logic; is the caller informed?
- For **constructor execution**, can initialization be skipped or the object replaced? This depends on the mechanism and runtime constraints; do not assume it works like an ordinary method.
- For **field get/set**, values and side effects may follow model-specific rules.

If a point does not allow replacing the result or skipping the original operation, a Java lambda simulation does not make that operation valid in a real AOP system.

### 13.1. Fake results can mislead

Suppose advice does not proceed and returns a fake `PaymentResult.success()` while no payment occurred. The caller may believe money was transferred. Therefore, short-circuiting usually must return a result reflecting **accurately that business logic did not execute**, or throw a contracted denial error, depending on design.

In systems with side-effecting operations, the short-circuit choice must be tested on both allow and deny branches.

## 14. Calling proceed multiple times for retry: conditions to do it safely

Retry around a join point is a commonly cited advanced use case. However:

1. **Does the tool allow multiple proceed?** Some continuations are one-shot only.
2. **Which join point is retried?** Method execution, method call, or the entire inner chain?
3. **Were there side effects before the failure?** Sending email, writing to DB, or emitting messages may have partially occurred.
4. **Is the original behavior idempotent?** Is re-executing multiple times for the same input safe?
5. **Are there attempt limits and timeouts?** Prevent infinite retries.
6. **Are there backoff and error classification?** Invalid data errors should not be retried like transient network errors.
7. **Is there impact on transactions, locks, and context?** Each retry may need a new transaction scope.
8. **Do inner advice re-run?** They may produce duplicate logs/audits.

Controlled pseudocode:

~~~text
around retryableOperation:
    attempts = 0
    while attempts < maxAttempts:
        attempts = attempts + 1
        try:
            return proceed()
        catch retryableError:
            if attempts == maxAttempts:
                throw retryableError
            waitBeforeNextAttempt()
~~~

This pseudocode makes sense only if the mechanism allows repeating the continuation and the business contract satisfies the conditions above. It should not be treated as a copy-paste formula for every operation.

## 15. Proceed in a timing and context-cleanup wrapper

A common usage pattern:

~~~text
around selectedOperation:
    saved = captureContext()
    start = monotonicClock()
    try:
        installContext()
        return proceed()
    finally:
        elapsed = monotonicClock() - start
        recordElapsed(elapsed)
        restore(saved)
~~~

Purpose:

- Capture the start timestamp at the exact enclosing boundary.
- Let the inner part execute with the necessary context.
- Whether the inner part returns or throws, finalize the measurement and restore context.
- Return the original result or let the exception propagate without cleanup interfering with the flow.

In Java, `System.nanoTime()` is suitable for computing **elapsed intervals**, not directly for representing wall-clock timestamps.

### 15.1. Do not use global variables per invocation

If two threads execute the same method, sharing a static `startTime` variable can mix durations across threads. With nested calls, a single `ThreadLocal` without a stack structure can also be overwritten.

Depending on the tool, per-invocation context may be provided individually. If writing your own wrapper, you can use local variables in a lambda/closure or a properly scoped save-and-restore structure.

### 15.2. Cleanup does not mean closing every business resource

An aspect should only clean up what **it owns**. For instance, an `openStream()` method returns a stream for the caller to consume; an around advice should not close that stream immediately when the method returns, unless the API contract specifies so.

The end of a **method call** and the end of a **resource lifecycle** can differ.

## 16. Proceed and return values: synchronous versus asynchronous

For a synchronous method:

~~~java
String result = service.calculate();
~~~

`proceed` typically continues until the next part returns `String` or throws an error, per tool semantics.

For an asynchronous method:

~~~java
CompletionStage<String> pending = service.calculateAsync();
~~~

These two lines are **illustrative Java snippets**, not complete programs. If the original part returns a `CompletionStage`, `proceed` returning **the handle object** does not mean the task has finished. Around advice code after `proceed` can run before the task's final status is determined.

Distinguish:

~~~text
T0: enter around
T1: proceed() returns a handle / future
T2: around returns handle to caller
T3: async work finally completes or fails
~~~

A policy needing measurement through **T3** must use an appropriate completion observation boundary, such as a safe callback or another architectural completion point. Never assume `proceed` waits for all async tasks.

## 17. Proceed is not a replacement for transaction control

A method can perform multiple operations before failing:

~~~text
1. Write record A
2. Send message B
3. Throw exception
~~~

If around advice catches the error and calls `proceed` again, step 1 or 2 may be repeated. Retry does not automatically roll back side effects that already happened.

When atomicity or consistency is needed, you must design transactions, idempotency keys, outboxes, or appropriate compensating mechanisms **within the business and infrastructure contract**. AOP can organize interception points, but does not create atomic transactions merely by having `proceed`.

Similarly, if around advice blocks execution without the caller knowing, business data may end up in a "fake success" state. This is an architectural decision, not merely a syntax issue.

## 18. Distinguishing proceed from calling the original method directly via reflection

An interception model may provide an object representing the original call. Yet the following two operations are **not automatically equivalent**:

~~~text
proceed()
~~~

and:

~~~text
reflectivelyInvoke(targetMethod, target, originalArgs)
~~~

Because:

- `proceed` can pass through **subsequent advice** in the chain.
- Direct reflection may **bypass** some advice or take a different call path.
- Reflection has its own access, boxing, varargs, and exception-wrapping rules.
- If invoked improperly on a proxy, a reflection call can cause repeated interception or recursion.
- Weaving mechanisms at method call/execution may differ from continuing via a reflection call.

In the Java 17 example in section 6, `next.proceed()` is the continuation built by the model. You should not replace it with calling the method directly by name while assuming advice ordering stays intact.

### 18.1. Risk of infinite recursion

If advice on `placeOrder` calls **`placeOrder` itself through the same interception path** instead of calling the valid continuation, the call may trigger the same advice again:

~~~text
advice → call intercepted method → advice → call intercepted method → ...
~~~

That easily leads to stack overflow or unintended repeated side effects. The right approach is to use the AOP framework's official continuation mechanism according to contract, rather than mimicking it by calling the method by name.

## 19. Dynamic pointcuts and the proceed pipeline

A pointcut can include contextual conditions: matching only when tier = `"VIP"`. In some models, the point is matched before around advice receives control; afterward the advice continues per tool semantics.

If advice is permitted to change arguments in `proceed`, verify:

- Is the outer pointcut condition evaluated **before** or **after** the replacement?
- Do inner advice pointcuts see the **replaced values**?
- Is there a mechanism binding the original arguments?
- Can dynamic conditions be re-evaluated on each call in multiple proceed?

There is no universal answer across all AOP models. **Point selection conditions** and **continuation conditions** must be distinguished in both timing and data.

## 20. Common mistakes with proceed

### 20.1. Forgetting to call proceed

An advice that logs "before" and returns can skip business behavior. If the goal is only timing, this is usually a severe bug.

**Fix:** in purely observational cases, structure `try/finally` and invoke the continuation exactly once, unless there is a documented reason.

### 20.2. Not returning the result from proceed

A method with a result whose advice calls `proceed()` and then returns `null` can break contracts or cause caller errors.

**Fix:** preserve the exact return value or define an intentional transformation policy.

### 20.3. Swallowing exceptions

Advice that `catch`es all errors and returns a fake "success" value leaves the caller unaware that the operation failed.

**Fix:** define clearly which errors are translated and which must be rethrown; test the throw branch too.

### 20.4. Unintentionally calling proceed twice

For example, an advice calls `proceed` to "fetch data," then calls it again to "actually execute." If the continuation re-runs the inner part, business work has been duplicated.

**Fix:** remember that `proceed` **executes**, it is not a metadata query call.

### 20.5. Assuming one proceed guarantees one business execution

Inner advice can short-circuit or retry themselves. Therefore, one `proceed` at the outer layer does not guarantee the original part runs exactly once.

**Fix:** test whole-chain composition and the actual execution count of the original part.

### 20.6. Placing observational advice inside blocking advice

If an outer authorization advice short-circuits, inner metrics/audit will not run. That may be a measurement-scope bug.

**Fix:** identify the event to observe (requested, authorized, executed, or completed) and place boundaries accordingly.

### 20.7. Believing every join point has the same replacement capabilities

Some AOP systems allow around on method execution, but not on constructors or special point kinds. Some allow modifying arguments, while others do not.

**Fix:** verify the specific join point kind and proceed semantics; do not generalize from lambda demos.

### 20.8. Ignoring overhead

Advice running at high-frequency points can increase cost due to logging, condition checks, object allocations, or retries.

**Fix:** design tight pointcuts, measure cost under realistic conditions, and avoid adding slow tasks onto hot paths unnecessarily.

## 21. Writing tests for around advice using proceed

A reliable test suite needs to separate **selection behavior** from **continuation behavior**:

| Scenario | Outcome to verify |
| --- | --- |
| Pointcut does not match | Advice does not run; business logic follows normal path |
| Observational around, original returns normally | Proceed runs as designed; return value intact |
| Original throws exception | Advice handles per contract; caller gets exact error or intentional translation |
| Short-circuit | Original part does not run; rejection result matches contract |
| Multiple nested around | Before and after order matches chain order |
| Inner advice short-circuits | Outer advice can still see normal return; inner parts beyond block do not run |
| Multiple proceed (if supported) | Original run count and side effects match requirements |
| Dynamic conditions / exclusions | Advice triggers only for the right point set |
| Call path outside weaving | Do not infer false coverage when calls bypass interception |
| Concurrent/nested calls | Timing/context state stays isolated per invocation |

### 21.1. Measuring original execution count

A test should increment a counter **right inside business code**, not merely count advice log lines. This reveals cases where around ran, yet the original part was skipped or called multiple times.

### 21.2. Testing exceptions thrown by advice itself

Do not test only when business logic throws errors. Test cases where the logger, serializer, cleanup, or inner advice throws an error to see which exception ultimately reaches the caller and whether the original error is masked.

### 21.3. Checking runtime limits

If the tool only intercepts through proxies, test both calls via the proxy and direct calls to the target. If the tool weaves code, verify the scope of processed classes/call sites. A logically correct pointcut is not enough to prove every path receives advice.

## 22. Accurate design process for around advice

1. **Define the goal:** purely observe, or intentionally block/modify/retry?
2. **Choose join point:** method call, method execution, constructor, or another kind? Does the tool support around at that point?
3. **Define pointcut:** which points are selected, and are there exclusions or dynamic conditions?
4. **Describe continuation:** where does `proceed` transfer; which advice are in the chain and in what order?
5. **Determine continuation count:** one, zero, or multiple; if multiple, does the mechanism permit it and is business logic safe?
6. **Define return/throw contract:** are results and exceptions preserved?
7. **Determine context:** how can arguments/receiver/caller be read or modified?
8. **Design cleanup:** use `finally` with proper scope and avoid masking original errors.
9. **Consider async:** does proceed return a handle or wait for work completion?
10. **Measure performance:** avoid expensive logging/state reads at every join point.
11. **Write test cases:** success, throw, short-circuit, nested advice, duplicate invocation, unwoven paths.
12. **Document implementation semantics:** never assume similarly named APIs share the exact same contract.

## 23. Practice exercises

### Exercise 1: Reading order

Given the chain `A → B → business`. Both A and B print "before", call `proceed`, and then print "after". What is the output order?

**Answer:**

~~~text
A before
B before
business
B after
A after
~~~

### Exercise 2: Advice B does not proceed

In the same chain, B returns `"DENIED"` without calling proceed. A still calls `proceed` to enter B. Does business run?

**Answer:** no. A can receive `"DENIED"` and then run A's post-`proceed` code. This is a short-circuit at B, not the entire program halting.

### Exercise 3: Does one proceed guarantee business runs?

Advice A calls `proceed` once. Inner advice B can retry or block. Is business guaranteed to run exactly once?

**Answer:** no. A only commits to handing off to the continuation once. B can alter the execution count of deeper parts if the model allows.

### Exercise 4: Exception

Advice has the structure:

~~~text
before()
result = proceed()
after()
return result
~~~

If `proceed` throws an exception, is `after()` called?

**Answer:** no on the normal path. To record scope exit regardless of error or success, `finally` or an equivalent after/finally mechanism is required.

### Exercise 5: Retry

An around advice calls `proceed()` twice when the first fails. The original part debits money before throwing an exception. Is this safe?

**Answer:** cannot be concluded safe. The debit may already have happened; the second attempt may debit again. You need idempotency, transaction boundaries, a retry policy, and verification that the mechanism permits multiple proceed.

### Exercise 6: Timing asynchronous code

`proceed()` returns an incomplete `CompletionStage`, and the advice records duration immediately afterward. What does that duration measure?

**Answer:** time until the method returns the handle object, not automatically until the task completes. To measure task duration, completion status must be observed at a different boundary.

### Exercise 7: Re-calling the intercepted method

Why can calling `target.interceptedMethod()` inside advice differ from `proceed()`?

**Answer:** that is a new call path, which might trigger the advice again or bypass the current chain; `proceed` represents the continuation of the join point currently being handled per tool contract. Self-calling can create unintended recursion.

### Exercise 8: Changing the return value

An observational around advice uses:

~~~text
proceed()
return null
~~~

on a method declared to return `String`. What is the risk?

**Answer:** the caller may receive an out-of-contract null; the real value is lost. With other models/types, type-conversion or unboxing errors may also arise. Observational advice should normally return the original result unchanged.

## 24. Memory checklist

- Around advice **holds control authority** over the next part of the selected join point.
- `proceed` or an equivalent continuation **transfers control to the remainder of the chain**, not necessarily straight to business logic immediately.
- **No proceed** can short-circuit; **one proceed** does not prove original ran once; **multiple proceed** can repeat inner parts when supported by the tool.
- Preserve **return value, exception, execution count, and business contract** if advice is meant only for observation.
- Combining `try/catch/finally` helps distinguish success, error, and cleanup; **errors raised by advice itself** can also change outcomes.
- Ordering of around advice determines which layers are **outer/inner** and what data/logs are seen when inner advice short-circuits.
- Capabilities to alter arguments, skip the original part, retry, or intercept constructors/field accesses **depend on the AOP model and mechanism semantics**.
- An asynchronous method returning a future does not mean all work finished when `proceed` returned.
- Pointcuts and weaving still decide which join points actually have advice; proceed only applies after around advice receives control.

**The most important question when reading an around advice:** "Which layers does this `proceed` call continue into, how many times might the original part run, and what happens to the result or exception when control returns?"
