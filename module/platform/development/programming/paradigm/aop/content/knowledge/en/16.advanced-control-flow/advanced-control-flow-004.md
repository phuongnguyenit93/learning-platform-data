# Excluding the Aspect's Own Code to Prevent Recursion in AOP

## 1. Core Problem

In **Aspect-Oriented Programming (AOP)**, an **aspect** contains logic handling cross-cutting concerns such as logging, auditing, metrics, or permission checks. A **pointcut** selects **join points** within the tool's model; **advice** executes when a matching join point occurs.

A common bug: advice wants to observe many methods, yet **the code that the advice itself executes** also produces a matching join point. This can cause the aspect to **re-trigger itself** repeatedly.

For example:

```text
Caller -> Business.save()
  -> LoggingAdvice.before()
      -> Logger.write()
          -> LoggingAdvice.before()
              -> Logger.write()
                  -> LoggingAdvice.before()
                      ...
```

Without a stopping condition, the chain can cause a `StackOverflowError`, spike CPU/logs, or create an event storm in an audit writer.

**Excluding the aspect's own code** is a set of techniques that prevent join points originating from the aspect's internal execution path from being unintentionally re-selected by its own advice. However, it must be done accurately: an exclusion that is **too narrow** fails to stop recursion; an exclusion that is **too broad** drops advice on valid nested business calls that need observation.

This article focuses on general AOP from basic to advanced. **AspectJ** syntax examples are explicitly noted as examples of **one specific pointcut language**, not rules for every tool. The pure Java 17 example at the end illustrates two filtering strategies without requiring external weaving tools.

## 2. Learning Objectives

After this lesson, the learner can:

1. Identify a recursion path starting in advice and returning to advice via one or more helpers.
2. Distinguish **valid nested calls** from unintended **self-interception**.
3. Distinguish exclusions based on **lexical code declaration location (lexical scope)**, **type/method group**, and **control flow**.
4. Read accurately the meaning of `within`, `withincode`, `adviceexecution`, `cflow`, and `cflowbelow` in supporting tool syntax.
5. Understand why excluding call sites inside an aspect may fail to exclude **method executions in a helper in another class**.
6. Use narrowly scoped runtime guards and restore state when exceptions occur.
7. Preserve interception for nested business calls without disabling all advice.
8. Test both points that **must be excluded** and points that **must still apply**.
9. Design safely in the presence of multiple aspects, callbacks, async, multithreading, and logging failures.

## 3. Concepts to Keep Separate

| Concept | Question to answer |
| --- | --- |
| **Join point** | Which kind of event can receive advice: call, execution, or another kind? |
| **Pointcut** | At which events does the selection condition hold? |
| **Shadow** | Location in the program capable of producing a join point under static weaving |
| **Advice execution** | Is the execution of advice itself modeled as a join point? |
| **Lexical scope** | **Where** is the code creating the join point declared? |
| **Control flow** | When the join point occurs, **inside which call** is the dynamic stack currently running? |
| **Helper/sink** | Functions serving advice: logs, metrics, audit writers, serializers, etc. |
| **Self-interception** | Advice calls an operation that gets intercepted again by the same advice or related chain |
| **Recursion** | The call graph returns to an already-running component before it finishes |
| **Reentrancy guard** | Runtime condition preventing unwanted re-entry paths |
| **Self-invocation bypass** | Target makes an internal call without going through a proxy, causing advice **not to run** |
| **Proceed** | Around advice continues the inner part (if supported by the tool) |

**Any self-interception can lead to reentrancy**, though not every re-entry causes an infinite loop. For instance, a logger with a bounded counter might terminate, yet the system still records duplicate unintended logs.

**Nested business calls** such as `checkout → reserve → charge` can be completely valid; they must not be filtered out merely because they run while outer advice has not yet finished.

## 4. Call Graphs Help Locate the Source of Recursion

Before fixing a pointcut, draw every edge that advice creates:

```text
Business.service()
    |
    v
TraceAspect.before()
    |
    +--> TraceFormatter.format(args)
    |         |
    |         +--> args.toString()
    |
    +--> AuditSink.write(event)
              |
              +--> Repository.insertAudit(event)
```

If the pointcut selects every execution of `toString`, `write`, or `insertAudit`, those methods can invoke `TraceAspect.before` again.

Points to check:

- **Which helpers does advice reach?**
- **Which class/package do the helpers belong to?**
- **Is the pointcut's join-point kind** call or execution?
- **Does the lexical location** of the selected point lie inside the aspect?
- **Does the control flow** at that point originate from advice?
- Is there a stopping guard condition?
- Is there a second aspect forming a cycle back to the first aspect?

There does not need to be a statement where `TraceAspect.before()` directly calls itself for recursion to happen. A long cycle across two or three classes is still recursion.

## 5. Two Different Positions: Call Site and Execution Body

Suppose advice in `TraceAspect` calls `AuditSink.write`:

```text
TraceAspect code                    AuditSink code
+---------------------+             +-----------------------+
| sink.write(event) --+------------>| write(event)          |
|         ^           |             |   persist(event)      |
|       call site     |             |       ^ execution     |
+---------------------+             +-----------------------+
```

A pointcut selecting a **method-call join point** at the line `sink.write(event)` sees that point as residing **inside the aspect's code**.

A pointcut selecting a **method-execution join point** of `AuditSink.write` has its point occurring inside **code declared in AuditSink**, not the lexical body of the aspect.

Therefore:

- Excluding code **declared inside the aspect** can block the call site on the left.
- It **does not automatically exclude** helper method executions on the right if the helper belongs to another class.
- To exclude the entire helper path triggered by advice, you may need a control-flow condition or more precise exclusion by method/type.

This distinction is especially critical when a broad pointcut selects `execution(* *(..))` or selects multiple join point kinds simultaneously.

## 6. First Prevention Approach: Narrow the Pointcut to Business Operations

A better option is usually to **select exactly the operations that actually need advice**, rather than matching all methods and excluding them in bulk.

For example, the goal is auditing when order-writing operations occur:

```text
Should select:
  OrderService.submit(...)
  PaymentService.capture(...)
  InventoryService.reserve(...)

Not necessarily select:
  AuditSink.write(...)
  TraceFormatter.format(...)
  JsonEncoder.encode(...)
  Logger.debug(...)
```

These lines are **selection descriptions**, not DSL syntax.

Advantages:

- Small set of matching points, easy to review and test.
- Low likelihood of the aspect interfering with its own dependencies.
- Reduces event volume and overhead.
- Less reliance on dynamic guards.
- Easy to report "advised/unadvised" by use case.

Disadvantages:

- When adding new business operations, the selection policy must be updated.
- Some concerns such as application-wide profiling genuinely need broad scope.
- A helper may both be used by advice and be called directly from business code that needs observation.

For a helper serving both roles, excluding it **permanently** by class can be too aggressive; in that case, a condition based on **where the call originated** is valuable.

## 7. Excluding by Lexical Code Location

Some pointcut languages have a condition "the join point lies in code declared in type X," commonly called **lexical selection/exclusion**.

Idea:

```text
businessJoinPoints
AND NOT codeLexicallyInside(MyAspect)
```

This is useful when advice invokes methods right inside the aspect body and those call sites must not trigger further advice.

**However, lexical exclusion does not mean excluding every operation occurring while advice is running.** A method execution of `AuditSink` is declared in `AuditSink`; even when called by the aspect, it still lies outside `MyAspect`'s body.

### 7.1. Lexical and Dynamic Are Different

A single source location can be called in multiple control flows; its lexical scope **does not change** when the caller changes.

```text
Business -> SharedHelper.execute()   [lexical: SharedHelper]
Aspect   -> SharedHelper.execute()   [lexical: SharedHelper]
```

Both have the same method execution declared in SharedHelper. If you want to skip only calls caused by the aspect while still auditing calls from business code, a condition based **solely on the enclosing type of the code** is usually insufficient.

## 8. Illustrative AspectJ Syntax: `within`

**This section uses AspectJ-specific syntax**, not plain `javac` Java, and does not apply automatically to other AOP systems.

In this syntax, `within(TypePattern)` selects join points associated with code **declared inside** types matching the pattern.

Illustrative snippet:

```java
aspect TraceAspect {
    pointcut observedCalls():
        call(* *(..)) && !within(TraceAspect);

    before(): observedCalls() {
        System.out.println("observed call");
    }
}
```

This is an **AspectJ language fragment** needing a corresponding compiler/weaver; it does not run standalone with `javac TraceAspect.java`. It illustrates one idea: selecting method calls while **not selecting** call sites residing inside `TraceAspect`'s declared code.

If advice calls `System.out.println` right inside the aspect body, that call site is excluded by lexical scope.

**Limitation:** suppose the aspect calls `AuditSink.write`, and inside `AuditSink.write` it calls `Repository.save`. Join points in AuditSink/Repository code **do not become lexical code inside TraceAspect** simply because they were called from advice. If the pointcut selects executions/calls outside the aspect, `!within(TraceAspect)` alone may fail to stop the entire cycle.

### 8.1. Do Not Confuse `within` with `target`

A pointcut filtering **the type of receiver/target** is not the same as filtering **where code is declared**. An instance of `AuditSink` may be called inside the aspect body while its target type remains `AuditSink`. You must clarify whether the problem filters by **object**, **source location**, or **execution flow**.

### 8.2. There Is No Universal "Exclude All Aspects" Formula for Every System

Each engine has a different set of join-point kinds. With interface proxies that only intercept calls to managed targets, an advice body may not automatically get proxied if its helpers do not use that proxy; yet if advice calls another proxied service, a cycle can still form. Do not assume `within` is needed or not needed in every engine.

## 9. Illustrative AspectJ Syntax: `withincode`

In some DSLs, instead of excluding an entire type, you can exclude a method or constructor by its **declared lexical location**.

In AspectJ, `withincode(MethodPattern)` constrains join points to lie inside the code of a method matching the signature.

Example **syntax-specific illustrative fragment**, not a standalone runnable program:

```java
pointcut selected():
    call(* *(..))
    && !withincode(* TraceFormatter.format(..));
```

The idea is to exclude call sites **inside the body** of `TraceFormatter.format` per the pattern, without automatically excluding every remote invocation related to the formatter.

**Warning:** the snippet above illustrates the lexical mechanism only. In real designs, verify signatures, packages, visibility, and compiler constraints to ensure the pattern matches the right method.

### 9.1. When Is Lexical Exclusion Sufficient?

It is usually sufficient when:

- The selected points are **call sites** located inside the aspect or a well-defined helper.
- The recursion cycle is created exclusively by those call sites.
- No other execution join points inside helpers continue matching the pointcut.
- Call graph and weaving scope have been verified.
- Negative tests confirm self-interception is gone.

It may be insufficient if **helper execution join points** still match or if the aspect invokes via callbacks/dispatchers creating indirect control paths.

## 10. Excluding by Control Flow

Unlike a lexical filter, **control-flow exclusion** checks whether a join point lies within the execution of a starting point.

Diagram:

```text
Business.save()
   |
   v
TraceAspect advice starts       <-- source of control flow
   |
   +--> Formatter.format()
   |       +--> input.toString()
   |
   +--> Sink.write()
           +--> Repository.append()
   |
   v
Advice ends
```

A policy can state:

> For this tracing aspect, do not apply tracing to join points occurring **inside the control flow of the advice currently emitting the trace**.

Advantages:

- Covers helpers in other classes called deeply across multiple layers.
- Does not require knowing every helper name as the call graph evolves.
- Can preserve instrumentation of the same helper when called **outside** the advice's control flow.

Risks:

- Can exclude **too many** join points: a business callback intentionally invoked by advice also lies in that control flow.
- May require runtime guards and dynamic overhead.
- Does not necessarily remain in effect when work moves to **another thread/task**.
- Requires understanding whether the starting point itself is included.
- Can interact complexly with multiple aspects, recursion, proceed, and exceptions.

**Key point:** control-flow exclusion addresses **call origin** rather than merely **code declaration location**, but requires a clear scope contract.

## 11. Illustrative AspectJ Syntax: `adviceexecution` and `cflow`

AspectJ provides the `adviceexecution()` join-point designator to select **advice execution**. It can be combined with `within` to restrict to **advice belonging to the specific aspect needing protection**.

Illustrative example based on official documentation semantics:

```java
aspect TraceAspect {
    pointcut ownAdvice():
        adviceexecution() && within(TraceAspect);

    before(): call(* *(..)) && !cflow(ownAdvice()) {
        System.out.println("call outside this advice control flow");
    }
}
```

This is an **AspectJ language snippet**, not standalone Java. Meaning:

1. `ownAdvice()` selects only advice-execution join points declared in `TraceAspect`.
2. `cflow(ownAdvice())` selects join points belonging to the control flow of executing that advice.
3. `!cflow(ownAdvice())` excludes call join points occurring **inside the control flow of that advice itself**.
4. Because `within(TraceAspect)` is in `ownAdvice`, the policy does not automatically treat advice of **every aspect** as the control-flow root.

This model can prevent both calls from advice to a logger and deeper calls arising during logger processing, within the **call stack** modeled by the tool.

### 11.1. Why Restrict `ownAdvice`?

If you instead write something like:

```java
call(* *(..)) && !cflow(adviceexecution())
```

it can exclude join points arising while **another aspect** is active. That can unintentionally disable valid instrumentation.

It is better to specify **which control-flow source must actually be avoided**: this aspect's own advice, a logger emission method, or a specific group of callbacks.

### 11.2. Avoid Interpreting `cflow` as Automatic Async Context

In AspectJ semantics, `cflow(P)` relies on the dynamic control flow of join points `P`. Do not infer that a future/callback running on another thread still carries the same cflow as the call stack that created it.

If logical flow must be tracked across async, **context propagation** and task boundaries must be defined separately.

### 11.3. Do Not Treat One Tool's Syntax as the Universal AOP Definition

Some proxy engines do not support `adviceexecution` or `cflow`. In those cases you may need **API/helper-based exclusion**, interceptor configuration, runtime guards, or redesigning observation points.

## 12. `cflow` Versus `cflowbelow`

According to AspectJ semantics:

- `cflow(P)` selects join points in the control flow of `P`, **including** the join point `P` itself.
- `cflowbelow(P)` selects join points **below** it in that control flow, **excluding** `P`.

For example:

```text
P starts                         <-- cflow(P) includes P
    Q                            <-- cflow(P), cflowbelow(P)
        R                        <-- cflow(P), cflowbelow(P)
P ends
```

In the problem of avoiding self-interception, whether to exclude the root join point itself or only descendants is a decision that must be checked precisely. One cannot substitute `cflowbelow` for `cflow` on a hunch that "below" sounds safer.

### 12.1. Reason by Join Point *Kind*

If `P` is `adviceexecution()` while the pointcut being filtered selects only `call` join points, the root advice-execution join point **is not simultaneously a call join point**. Hence the root-inclusion difference might not show up in some combinations, yet remains critical in other pointcut combinations.

Do not combine operators like `call(..) && execution(..)` imagining a single point is both a call and an execution. Normally those are **two distinct join point kinds**.

## 13. Helper-Based Exclusion: When Is It Better Than `cflow`?

Suppose `AuditAspect` calls only a single helper `AuditSink.append` to store events. If this helper **never needs to be audited by the aspect**, it can simply be excluded by type/method.

Description:

```text
eligibleBusinessOperations
AND NOT auditSinkMethods
```

Advantages:

- Easy to read and maintain an exclusion list.
- Can be resolved at weaving time.
- Less runtime logic than a control-flow guard.
- Does not exclude other business calls occurring during advice execution.

Disadvantages:

- If `AuditSink.append` is also called directly by business code and **needs auditing**, type-based exclusion loses that coverage.
- If the helper calls into **another** service still inside the pointcut, excluding just one helper may be insufficient for execution join points.
- New helpers may be introduced during refactoring, creating new cycles.

### 13.1. Combining Narrow Selection and Narrow Guards

A practical strategy:

1. Select **business operations** first, rather than unconditionally matching the entire system.
2. Exclude **instrumentation helpers** if they do not need advice.
3. Add **control-flow exclusion** or dynamic guards only when re-entry paths cannot be safely described by static scope.
4. Test that nested business calls still receive advice.
5. Track advice counts, target counts, and guard skip counts separately.

Do not equate "fewer events" with "fixed correctly" if mandatory business events were lost.

## 14. Runnable Java 17: Static Exclusion and Narrow Control-Flow Guard

Java 17 does not embed a unified AOP pointcut DSL in the language. To simulate the behavior, this example uses a **JDK dynamic proxy**. Two mechanisms are simulated:

- **Static method exclusion:** method `emit` is the log-emitting helper, so the proxy **does not apply advice** to `emit`.
- **Dynamic flow guard:** method `inspect` can still receive advice when an external caller invokes it via the proxy, **but** skips instrumentation when called by advice to assist event emission.

Notably, `outer` calls `inner` through the proxy. `inner` must still receive advice **even when outer advice is already active**, avoiding the mistake "skip all advice whenever depth is greater than 0."

Create the file `AspectExclusionDemo.java`:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AspectExclusionDemo {

    interface Actions {
        String outer(String id);
        String inner(String id);
        void emit(String message);
        String inspect(String key);
    }

    static final class Core implements Actions {
        private Actions self;

        void setSelf(Actions proxy) {
            this.self = proxy;
        }

        @Override
        public String outer(String id) {
            System.out.println("business:outer:" + id);
            return self.inner(id) + "!";
        }

        @Override
        public String inner(String id) {
            System.out.println("business:inner:" + id);
            if ("ERR".equals(id)) {
                throw new IllegalStateException("rejected");
            }
            return "done:" + id;
        }

        @Override
        public void emit(String message) {
            System.out.println("sink:" + message);
        }

        @Override
        public String inspect(String key) {
            System.out.println("business:inspect:" + key);
            return "ok:" + key;
        }
    }

    static Object callTarget(Method method, Core target,
                             Object[] arguments) throws Throwable {
        try {
            return method.invoke(target, arguments);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    public static void main(String[] args) {
        Core target = new Core();

        ThreadLocal<Boolean> emitting =
                ThreadLocal.withInitial(() -> false);
        ThreadLocal<Integer> depth =
                ThreadLocal.withInitial(() -> 0);

        Actions proxy = (Actions) Proxy.newProxyInstance(
                Actions.class.getClassLoader(),
                new Class<?>[] { Actions.class },
                (Object p, Method method, Object[] arguments) -> {
                    String name = method.getName();

                    // Rule 1: event-emitting helper does not receive advice.
                    if ("emit".equals(name)) {
                        System.out.println("filter:static:emit");
                        return callTarget(method, target, arguments);
                    }

                    // Rule 2: do not instrument inspect when triggered by advice.
                    if ("inspect".equals(name) && emitting.get()) {
                        System.out.println("filter:flow:inspect");
                        return callTarget(method, target, arguments);
                    }

                    int level = depth.get();
                    System.out.println("advice:before:" + name
                            + ":d=" + level);
                    depth.set(level + 1);

                    try {
                        boolean oldEmitting = emitting.get();
                        emitting.set(true);
                        try {
                            ((Actions) p).emit("enter:" + name);
                            ((Actions) p).inspect("sink-check");
                        } finally {
                            if (oldEmitting) {
                                emitting.set(true);
                            } else {
                                emitting.remove();
                            }
                        }

                        try {
                            Object result = callTarget(method, target, arguments);
                            System.out.println("advice:after:" + name);
                            return result;
                        } catch (Throwable original) {
                            System.out.println("advice:throw:" + name + ":"
                                    + original.getClass().getSimpleName());
                            throw original;
                        }
                    } finally {
                        if (level == 0) {
                            depth.remove();
                        } else {
                            depth.set(level);
                        }
                        System.out.println("advice:finally:" + name
                                + ":d=" + level);
                    }
                }
        );

        target.setSelf(proxy);

        System.out.println("case:ok");
        System.out.println("caller:" + proxy.outer("A"));

        System.out.println("case:error");
        try {
            proxy.outer("ERR");
        } catch (IllegalStateException error) {
            System.out.println("caller:error:" + error.getMessage());
        }

        System.out.println("case:inspect-external");
        System.out.println("caller:" + proxy.inspect("external"));

        System.out.println("case:direct");
        System.out.println("caller:" + target.inner("DIRECT"));
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac AspectExclusionDemo.java
java AspectExclusionDemo
```

**Deterministic output:**

```text
case:ok
advice:before:outer:d=0
filter:static:emit
sink:enter:outer
filter:flow:inspect
business:inspect:sink-check
business:outer:A
advice:before:inner:d=1
filter:static:emit
sink:enter:inner
filter:flow:inspect
business:inspect:sink-check
business:inner:A
advice:after:inner
advice:finally:inner:d=1
advice:after:outer
advice:finally:outer:d=0
caller:done:A!
case:error
advice:before:outer:d=0
filter:static:emit
sink:enter:outer
filter:flow:inspect
business:inspect:sink-check
business:outer:ERR
advice:before:inner:d=1
filter:static:emit
sink:enter:inner
filter:flow:inspect
business:inspect:sink-check
business:inner:ERR
advice:throw:inner:IllegalStateException
advice:finally:inner:d=1
advice:throw:outer:IllegalStateException
advice:finally:outer:d=0
caller:error:rejected
case:inspect-external
advice:before:inspect:d=0
filter:static:emit
sink:enter:inspect
filter:flow:inspect
business:inspect:sink-check
business:inspect:external
advice:after:inspect
advice:finally:inspect:d=0
caller:ok:external
case:direct
business:inner:DIRECT
caller:done:DIRECT
```

### 14.1. Explaining `filter:static:emit`

The handler receives the `emit` call through the proxy, yet the name filter lets it call the target directly and **not** emit further advice. Thus emitting a log once does not create a log of the log itself.

In production, if overloads/same-named methods exist, distinguish them by exact signature/metadata; filtering by name alone in the demo illustrates the principle, **not a complete pointcut pattern**.

### 14.2. Explaining `filter:flow:inspect`

Each advice sets `emitting=true` within a **short scope while emitting events**. It calls `proxy.inspect("sink-check")`. The handler sees method `inspect` inside this exact scope and **forwards without instrumenting**.

After the emission block, `emitting` is restored to its previous state (or removed), and only then does business code run. Therefore:

- `Core.outer` calling `self.inner` via proxy still gets `advice:before:inner`.
- External caller calling `proxy.inspect("external")` still receives advice, because `emitting` is false.
- A direct call `target.inner` bypasses the proxy so it **has no advice**, per the example's boundaries.

### 14.3. Why Not Wrap the Entire `callTarget` with the Guard?

If `emitting=true` remained active while calling `Core.outer`, the `self.inner` call could be wrongly excluded if the guard applied across all methods. The demo design limits the guard to the **emission phase** and uses it only to exclude `inspect` during that phase.

In practice, there is no rule that every nested business call must receive advice; what matters is **deliberate exclusion by contract**, not turning a recursion-avoidance guard into a way to disable all instrumentation.

### 14.4. Errors and Cleanup

When `inner("ERR")` throws `IllegalStateException`, `callTarget` unwraps reflection's `InvocationTargetException` and rethrows the original error. Inner advice logs `advice:throw:inner` then cleans up depth; outer advice logs `advice:throw:outer` then cleans up depth.

Thanks to `finally`, the subsequent invocation `inspect("external")` starts at `d=0`, uncontaminated by depth from the failed call.

### 14.5. What Does This Example Not Prove?

- JDK proxy **does not use** AspectJ's `within`, `withincode`, or `cflow`; the two manual filters only express **an idea equivalent in goal**.
- There is no bytecode weaving or DSL parser.
- A proxy method call **does not** cover direct calls on the target.
- `ThreadLocal` in the example does not automatically propagate context to async tasks.
- Exclusion/guards do not make the target thread-safe.
- The demo uses single-threaded output; multithreaded runs can interleave.

## 15. Choosing a Runtime Guard: Boolean, Depth, or Invocation Token?

### 15.1. Boolean Guard for Short Emission

If you only need to know "are we currently writing telemetry from advice?", a **per-thread/per-invocation** boolean can suffice for synchronous execution paths.

However, verify:

- Is the scope narrow enough?
- Can nested emission occur while the boolean is already true?
- Is the previous state saved and restored?
- Can an error be thrown before cleanup?
- Is there any risk a guard from one task affects another task?

### 15.2. Depth-Based Guard

A `depth` counts how many invocations are currently active:

```text
enter outer -> depth 1
enter inner -> depth 2
exit inner  -> depth 1
exit outer  -> depth 0
```

Depth is useful for indentation or identifying a root span, **not necessarily suitable for deciding whether to skip advice**. Excluding every invocation with `depth>1` easily drops nested business operations as well.

### 15.3. Invocation Token and Scope Ownership

When multiple aspects share infrastructure, a single boolean does not show who owns the guard state. An explicit scope token or stack enables restoring state accurately when nested callbacks occur:

```text
previousState = guard.capture()
guard.enter("audit-emission")
try:
    sendAudit()
finally:
    guard.restore(previousState)
```

This is **pseudocode**, not a standard Java API.

### 15.4. Global Guards Are Dangerous

An unprotected `static boolean currentlyLogging` can cause races. Even if synchronized, it can cause thread B's request **to lose auditing** merely because thread A is writing a log.

Guards should normally belong to an invocation, thread, or logical task per contract, rather than creating a VM-wide flag.

## 16. What `ThreadLocal` Helps With and What It Does Not

Java 17 provides `ThreadLocal<T>`, suited for certain **synchronous per-thread** state.

Advantages:

- Each thread has its own guard value.
- Can hold per-thread depth or context.
- Easy to clean up via `try/finally`.
- Avoids direct contention between threads accessing the same flag.

Limitations:

- Thread pools **reuse** threads; forgetting `remove` causes subsequent invocations to receive old state.
- Nested calls on the same thread still need a stack/local frame when multiple states exist.
- A logical request can run across **multiple threads**.
- Async futures/callbacks do not necessarily see the guard/context of the task-creating thread.
- `InheritableThreadLocal` does not replace logical-task context propagation, especially with pools.
- A guard variable can stop recursion without guaranteeing successful logging or target thread safety.

### 16.1. Do Not Carry Emission Guards into Business Tasks

Trace ID/correlation ID may need propagating to a new task. However, `emitting=true` only means **advice emission is currently executing in the present scope**. Copying this flag to an async worker can strip instrumentation from valid business work.

Distinguish **business context** from **implementation guard** clearly.

## 17. Exceptions Inside Guards and State Restoration

If the emission helper throws an exception, the guard must be reset:

```java
boolean previous = emitting.get();
emitting.set(true);
try {
    emitEvent();
} finally {
    if (previous) {
        emitting.set(true);
    } else {
        emitting.remove();
    }
}
```

This is an **illustrative Java snippet**; assume `emitting` is a `ThreadLocal<Boolean>` and `emitEvent` is a method that can throw.

### 17.1. Why Restore Previous State Instead of Always Setting False?

If an outer scope already set the guard to true and an inner scope also sets it to true, the inner scope must not clear the outer scope's guard. Restoring `previous` respects **nested ownership**.

### 17.2. Cleanup Errors Can Mask Primary Errors

A `finally` block throwing a new error can replace the exiting exception under Java semantics. Therefore guard cleanup should be simple and avoid I/O or complex helpers. Emitting an error log inside finally when logging itself is selected by advice easily reproduces the exact recursion being fixed.

### 17.3. Distinguish Best-Effort from Mandatory Auditing

For best-effort metrics, exporter errors can be caught and recorded separately so they **do not break** business results. For mandatory auditing, however, a failed audit write may require blocking the operation; this behavior must be designed/documented in the contract, rather than arbitrarily swallowing exceptions.

## 18. When Helpers Reside Directly Inside the Aspect Class

An aspect may contain `formatEvent` or `emitEvent` methods itself. Using `!within(MyAspect)` for **call sites** inside the aspect can suffice for certain join-point selections.

However, distinguish:

- **Call** to `formatEvent` from code outside the aspect: the call site is outside, so `!within(MyAspect)` may still match if that method is called from business code.
- **Execution** of `formatEvent`: code is declared inside the aspect, so a lexical filter can exclude it.
- **Call** made by `formatEvent` itself: the call site is inside the aspect body and can be excluded.
- **Execution** of `Logger.write` in an external class: is not automatically excluded by `!within(MyAspect)`.

The join point kind itself explains why the same lexical expression can yield unexpected results.

### 18.1. Do Not Use Inaccurate Exclusions by Method Name

Excluding every method named `log` across the entire program can accidentally exclude an important `OrderService.log(...)` business method. Prefer patterns with **declaring type**, package, or explicitly designed markers, and add tests when refactoring.

## 19. Recursion Caused by `toString`, Getters, or Serialization

Advice wants to log parameters:

```text
before:
    logger.info("arg=" + arg.toString())
```

If `arg.toString()` itself calls getters/services selected by the pointcut, advice can keep emitting logs from log preparation.

Even if `Logger.write` is excluded, the cycle can reside in **formatting data** before reaching the logger.

Countermeasures:

- Avoid calling `toString()` on complex business objects solely for tracing.
- Log only permitted fields with stable accessors.
- Use serializers/formatters outside the advised scope or with dedicated guards.
- Bound depth when traversing object graphs, prevent cycles, and limit event size.
- Do not perform unexpected API calls/I/O inside formatters.
- Test formatter exception paths when source objects are faulty.

**Do not log full args/results by default**: besides recursion, there is a risk of exposing passwords, tokens, personal data, and financial data.

## 20. Recursion Across Multiple Aspects

A cycle does not have to stay within a single aspect:

```text
AuditAspect
  -> AuthorizationService.check()
       -> SecurityAspect
            -> AuditClient.write()
                 -> AuditAspect
```

If `AuditAspect` excludes only direct calls inside itself, `AuditClient.write` initiated by `SecurityAspect` can still create a cycle back.

Design the **instrumentation dependency graph**:

- Sink/logging adapters should sit in an infrastructure layer with minimal dependence on policy aspects.
- Avoid making authorization of the audit sink depend on auditing itself unless an explicit bootstrap protocol exists.
- Apply one policy to internal operations and another to public operations.
- Tag events by source and guard scopes where needed.
- Test A → B → A cycles, not just A → A.

### 20.1. Excluding All Join Points Whenever Any Advice Is Running Is Too Strong

If you exclude all `cflow(adviceexecution())` without constraining the source aspect, a metrics advice could accidentally disable security advice on a nested business call. Critical security or audit requirements must not disappear simply because another telemetry advice is active.

## 21. Distinguishing Self-Interception from Self-Invocation Bypass

Two phenomena easily confused:

**Self-interception:**

```text
Advice -> helper -> advice -> helper ...
```

The system is intercepted **too much**.

**Self-invocation bypass (in some proxies):**

```text
Caller -> Proxy -> Target.outer()
                    |
                    +-> this.inner()
                        (not through proxy)
```

The system is intercepted **too little**.

If you fix self-interception with a blanket `skipWhenNested` guard, you can worsen self-invocation bypass or create additional audit-skipping paths.

The solution must identify:

- **Receiver** of the call (proxy or target).
- **Join point kind**.
- **Advice trigger point**.
- **Control-flow source**.
- **Coverage goal** of the policy.

## 22. Callbacks, Event Buses, and Unexpected Reentrancy

Advice may publish an event onto an event bus. A listener may call back into a business service observed by the aspect:

```text
TraceAdvice
  -> EventBus.publish()
      -> Listener.onEvent()
          -> BusinessService.execute()
              -> TraceAdvice
```

If the listener is synchronous, the call stack remains inside advice emission. If the event bus runs asynchronously, the listener may run after initial advice has ended or on another thread.

Two issues arise:

1. Skipping every call originating inside advice control flow can **lose valid business events** in synchronous listeners.
2. Relying purely on a ThreadLocal guard may **fail to block** asynchronous listeners, because the guard is not carried across threads.

Do not automatically treat both as bugs. Decide whether **the event handler is an independent operation needing auditing**, and place instrumentation at the appropriate boundary.

### 22.1. Event Loops Need Non-Cyclic Paths Back to Publishers

If an audit event produces another audit event, the system can create an event storm even without recursion on a single call stack. A guard relying only on `cflow` cannot automatically stop **asynchronous queue cycles**.

You may need event type/source markers, idempotency keys, deduplication, attempt limits, acyclic dataflow structures, or dedicated sink policies.

## 23. When Code Has Multiple `proceed` Calls or Retries

An around advice can invoke the continuation more than once if the engine allows:

```text
RetryAround
  -> proceed attempt 1
  -> proceed attempt 2
```

An inner trace aspect can run on both attempts. If a guard is kept on too broadly across RetryAround, attempt 2 can lose instrumentation. If the guard applies only during trace emission, each attempt still gets its own trace.

Distinguish the events:

- **Logical request**: the operation the caller wants to perform.
- **Attempt**: one execution of the continuation.
- **Advice invocation**: one entry into advice.
- **Business execution**: one actual run of the method body.
- **Emission**: one emission of an auxiliary event.

Do not use log line counts to claim how many times business succeeded. One business call can produce multiple events; one advice may skip proceed; one retry can produce extra business executions.

### 23.1. Retrying Errors Raised After Side Effects

If business completes and then an after advice or sink throws an error, an outer retry may execute the business operation a second time. Recursion exclusion does not fix this retry risk; you must control which error types are retried and operation idempotency.

## 24. Exceptions and Error Sources in an Instrumentation Cycle

Suppose:

```text
Business throws E1
  -> ErrorAdvice.log(E1)
       -> Logger throws E2
```

If the handler does not manage it, the caller may see **E2 instead of E1**. Yet for a **best-effort** logging aspect, the contract may require always propagating E1.

Handling approaches:

- Catch sink errors within the scope that handles logging only.
- Prevent error logging from re-entering the very pointcut it triggers.
- When error translation is needed, preserve `cause` or `suppressed` per policy.
- Do not throw a new `Throwable` inside guard cleanup unless necessary.
- Ensure the guard is reset even when `proceed` or the sink fails.
- Do not swallow `Error` or business-domain exceptions unintentionally just to reduce logs.

### 24.1. `finally` Is Not Durable Audit Persistence

`finally` ensures state cleanup during normal Java control flow, yet does not guarantee an event was durably persisted or that cleanup always runs in abnormal VM/process termination scenarios.

## 25. Constructors, Static Initializers, and Initialization Side Effects

Some AOP models can select constructor calls/executions, class initialization, or other join point kinds. If a broad aspect runs during logging infrastructure initialization, it can create a **bootstrap cycle**:

```text
Aspect.initialize()
  -> Logger.initialize()
       -> AdviceTriggeredDuringInitialization()
            -> Logger.initialize() ...
```

Additional issues:

- Singleton/aspect instance not yet fully initialized.
- Helper dependencies not yet ready.
- Static initialization locks can affect liveness.
- Classloaders and modules can make selection conditions behave differently than at steady runtime.
- Logging inside a constructor can invoke `toString`/getters on an object not yet fully initialized.

**Do not blindly apply method-call exclusions to constructors**: each join-point kind has its own semantics. It is better to define bootstrap boundaries and prevent instrumentation helpers from depending back on unready services.

## 26. Debugging When Guards Act Too Aggressively

Symptoms:

- Recursion stops, yet logs for inner business methods vanish.
- `depth=1` or `depth>0` skips everything.
- Request A causes request B not to be instrumented.
- After a sink error, all subsequent invocations on the thread pool lose tracing.
- A security aspect fails to run while a metrics aspect is active.
- Making an event bus async unexpectedly alters event counts.

Procedure:

1. Write down **join points that must receive advice**.
2. Write down **join points that must be excluded**.
3. Distinguish static exclusion from runtime guards.
4. Inspect where the guard is placed: only emission or the entire continuation?
5. Check whether the guard is reset on exceptions.
6. Check whether state is stored per thread, per invocation, or globally.
7. Check same-thread callbacks and async callbacks.
8. Check aspect ordering and whether another advice calls helpers.
9. Use an event collector counting **business / advised / excluded** separately.
10. Run negative tests and positive tests after every pointcut change.

Do not take fewer log lines as proof of a correct fix if required events dropped as well.

## 27. Debugging When Exclusions Are Too Weak

Symptoms:

- Stack trace shows a repeating `Advice → Logger → Advice → Logger` pattern.
- CPU/memory spikes even when business work is minimal.
- One request generates hundreds of identical events.
- Pointcut only excludes `within(Aspect)`, yet helper execution in another class still matches.
- Guard stays false when helper lies outside the intended guard scope.
- Async loops continue after the initial call stack has ended.

Procedure:

1. Identify the join-point kind in the stack: call or execution.
2. Identify the **lexical declaring type** at the point selected by advice.
3. Trace paths from advice to helpers and back.
4. Check whether `!within` excludes **code location** rather than merely **receiver type**.
5. Determine the right control-flow root: own advice execution or emission helper.
6. Check `cflow`/`cflowbelow` and root inclusion per engine semantics.
7. Prefer exact static exclusion if possible.
8. Add narrow dynamic guards when needed, with state rollback via `finally`.
9. Never reproduce infinite loops in production.
10. Run regression tests when upgrading/changing helpers.

## 28. Required Test Matrix

| Test | Expectation |
| --- | --- |
| Caller invokes business across interception boundary | Advice runs exact expected number of times |
| Advice calls excluded logger/helper | Does not trigger its own advice unintentionally |
| Helper called directly from business | Instrumented/uninstrumented strictly per contract |
| Outer business calls inner via proxy | Inner still receives advice if within scope |
| Raw target makes internal `this.inner` call | Reflects proxy mechanism limitations accurately |
| Helper in another class | Lexical exclusion is not mistaken for dynamic exclusion |
| Advice calls helper across multiple layers | Control-flow guard/exclusion stops the cycle |
| Aspect A calls helper triggering Aspect B | Does not create unintended A → B → A cycle |
| Sink throws exception | Guard cleaned up, primary error handled per policy |
| Business throws exception | No depth or context leaks |
| Subsequent invocation on same thread | Guard returns to normal state |
| Two concurrent threads | Guards do not mix; other thread's audit is not dropped |
| Retry calls proceed multiple times | Traces per request/attempt per requirement |
| Synchronous callback | Does not drop valid business events if policy requires them |
| Asynchronous callback | Does not falsely depend on same call stack/thread |
| Init/constructor | Does not create bootstrap cycle |
| Pointcut changes during refactoring | Positive/negative tests detect coverage drift |
| Method overloads / new helpers | Does not mistakenly exclude business methods by similar name |
| Logging args/toString | No recursion, no sensitive data leak |
| Excessive instrumentation | Event volume and overhead within accepted limits |

### 28.1. Testing What to Exclude and What to Keep

To ensure the problem is solved, tests must cover **both sides**:

- **Negative test:** internal sink/helper join points produce no extra advice.
- **Positive test:** eligible nested business join points still trigger advice.

Testing only "no StackOverflowError" is insufficient; a guard disabling the entire aspect would pass that test too.

### 28.2. Do Not Rely on Timestamps as Invocation Identifiers

In concurrent logging, timestamps can collide or logs interleave. Use invocation IDs, parent IDs, and attempt IDs when needed, and separate emitter thread from task identity.

## 29. Common Misconceptions

**"Excluding `within(MyAspect)` always prevents all self-interception."** No. It is a lexical condition; executions of helper classes elsewhere can still match.

**"Excluding aspect code means excluding every method the aspect ever calls."** No. You must examine call sites, executions, and control flow.

**"Condition `!cflow(adviceexecution())` is always best."** No. It can exclude too broadly, including points arising from other aspects; restrict the source and test.

**"`cflow` and `cflowbelow` are identical."** No. In AspectJ, they differ in whether the root join point is included.

**"`call` and `execution` are the same join point."** No. They represent different boundaries in tools supporting both.

**"A global `insideAspect` guard is safe enough."** No. It causes races and can disable advice on other threads.

**"Skipping all nested calls eliminates the bug."** It may eliminate recursion while also dropping logging, security, or auditing of inner business calls.

**"`synchronized` automatically prevents recursion."** No. Java monitors are reentrant on the same thread.

**"ThreadLocal automatically propagates across all async callbacks."** No. Task context propagation must be defined.

**"If inner advice isn't seen, inner didn't run."** False when the target calls itself via `this` without passing through the proxy.

**"Logging-only aspects cannot affect results."** Not guaranteed if formatters/loggers throw errors or alter state/timing.

**"Repeated logs prove business ran multiple times."** No. Count business invocations separately from advice events.

**"One exclusion point holds for every library version."** No. Call graphs and helper classes can change across refactors.

**"A helper call is harmless because it isn't domain logic."** Not certain. It can have side effects, locks, I/O, and trigger other aspects.

## 30. Exercises with Explanations

### Exercise 1: Logging the Log

An advice selects all method-call join points and calls `System.out.println` in its body. Why can recursion occur?

**Answer:** The `println` call from advice itself also belongs to the selected set, causing advice to re-run and call `println` again. In DSLs supporting lexical exclusion, call sites inside the aspect can be excluded; or the matched call set can be narrowed.

### Exercise 2: Lexical Exclusion Is Insufficient

Aspect calls `AuditSink.write`. Sink calls `DatabaseClient.insert`. Pointcut selects execution of `DatabaseClient.insert` and excludes only `!within(AuditAspect)`. Is recursion guaranteed to stop?

**Answer:** No. Execution is declared in DatabaseClient, outside AuditAspect in lexical scope. You need dynamic control flow or exact exclusion of the helper execution.

### Exercise 3: Business and Advice Share a Helper

`SharedHelper.process` is called by both business and advice. To exclude only calls originating from advice, which exclusion should be chosen?

**Answer:** A condition by **control-flow origin** or a properly scoped guard can be more suitable than excluding the entire helper. Verify engine semantics and test both paths.

### Exercise 4: Skipping All Invocations with depth > 0

Outer and inner are both audited operations. If a guard skips every nested invocation, what happens?

**Answer:** Inner's advice is skipped even though audit requirements may require recording it. Exclude only the auxiliary event-emission path causing recursion.

### Exercise 5: A Sink Error Leaves the Guard Set

Logger throws an exception while `emitting=true` and the code has no `finally`. What happens to the next request on the same thread pool?

**Answer:** The guard stays stuck, potentially causing the next request to lose instrumentation. Scoped cleanup in `finally` is required.

### Exercise 6: Difference Between `cflow`/`cflowbelow`

In AspectJ, if pointcut `P` identifies a root join point, does `cflowbelow(P)` select that root itself?

**Answer:** No. `cflow(P)` includes the root and descendants, whereas `cflowbelow(P)` excludes the root.

### Exercise 7: Two Aspects

AuditAspect calls SecurityService; SecurityAspect calls AuditSink; AuditSink is in turn selected by AuditAspect. Can recursion occur?

**Answer:** A multi-aspect cycle can form. Draw the dependency graph, protect sinks, and distinguish which operations truly require auditing.

### Exercise 8: Self-Invocation Bypass

Caller goes through an interface proxy to call target.outer; target calls `this.inner()`. Is inner guaranteed to receive advice?

**Answer:** No for delegation proxies wrapping a separate target, because internal calls do not re-enter the proxy. This differs from self-interception.

### Exercise 9: Async Event Bus

Advice writes an event to a queue; a consumer on another thread processes it and writes another event. Will the producer's `ThreadLocal` guard block this cycle?

**Answer:** Cannot be assumed. The cycle can cross queues/tasks. You need event type/source markers, idempotency/deduplication, or acyclic flow structure.

### Exercise 10: Completion After Retry

Retry invokes business twice, yet the logger records three events. Can one conclude business ran three times?

**Answer:** No. Event count is not equivalent to business execution count. Request/attempt correlation and explicit counters are needed.

## 31. Checklist Before Enabling an Aspect in Production

- [ ] Identify exact **join-point kind** and weaving/proxy boundary.
- [ ] Write down clearly the set of operations needing advice and the set to exclude.
- [ ] Draw the call graph from advice to loggers/metrics/audit/helpers/formatters.
- [ ] Check whether the aspect's own code generates matching join points.
- [ ] Distinguish lexical exclusion from control-flow exclusion.
- [ ] For AspectJ, verify `within`/`withincode`/`adviceexecution`/`cflow`/`cflowbelow` accurately.
- [ ] Do not rely on one DSL's syntax when the engine does not support it.
- [ ] Prefer narrow business pointcuts over wildcards matching every method.
- [ ] Justify helper exclusions so business methods are not accidentally dropped.
- [ ] Wrap only emission/helpers needing reentrancy protection in runtime guards.
- [ ] Do not use global flags that disable advice for other threads.
- [ ] Clean up in `finally`, preserving nested scopes.
- [ ] Use per-invocation local frames/snapshots for depth/timing info.
- [ ] Do not use depth to automatically skip all nested business calls.
- [ ] Test both self-interception and self-invocation bypass.
- [ ] Include tests for exceptions from both sink and business.
- [ ] Do not lose the primary error when a logger/formatter fails unexpectedly.
- [ ] Do not use broad `toString`, reflection, or serialization for logging.
- [ ] Test synchronous callbacks and asynchronous event loops.
- [ ] Have explicit policies for async context/correlation and guard propagation.
- [ ] Check A → B → A cycles across multiple aspects.
- [ ] Check constructors/static initialization if the pointcut covers them.
- [ ] Test advice count, business invocation count, and guard skip count separately.
- [ ] Test concurrency and thread-pool reuse.
- [ ] Define retry attempts and idempotency before combining aspects.
- [ ] Monitor event volume, latency, memory, and instrumentation-related errors.
- [ ] Have a rollback/disable path for the aspect if an event storm appears.
- [ ] Do not treat "no more stack overflow" as enough if business auditing is lost.

## 32. Reference Documentation

The following documents describe **semantics of specific AOP tools**, helping clarify lexical and control-flow exclusion patterns. When using another tool, consult its corresponding documentation:

- [Eclipse AspectJ — Pointcuts](https://eclipse.dev/aspectj/doc/released/progguide/semantics-pointcuts.html): explains `within`, `withincode`, `adviceexecution`, `cflow`, and `cflowbelow`.
- [Eclipse AspectJ — Programming Guide](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): includes `!within` examples to prevent calls inside advice from creating recursion.
- [Eclipse AspectJ — Debugging Pointcuts](https://eclipse.dev/aspectj/doc/latest/pdguide/pointcuts.html): how to inspect pointcut parts, join-point kind errors, lexical scope, and runtime constraints.
- [Java SE 17 — Proxy](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/Proxy.html): JDK dynamic proxies, interfaces, and invocation handlers.
- [Java SE 17 — ThreadLocal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ThreadLocal.html): per-thread state and cleanup lifecycle.

## 33. Conclusion

**Avoiding recursion from aspect self-interception is more than setting an "inside advice" flag.** You must accurately identify **join point origin**, **selected point kind**, **code declaration location**, and **active control flow**.

Lexical exclusion works well for call sites or join points inside the aspect. However, when advice calls helpers in other classes, **helper execution join points** may still match; in that case, an exact helper exclusion or a control-flow condition is required. Tools supporting `adviceexecution` and `cflow` can express these boundaries directly; other proxy models may need handler guards.

A quality solution simultaneously **blocks paths emitting events back into advice**, **preserves necessary nested business advice**, cleans up state on errors, avoids dropping security audits, and includes positive/negative tests proving exact coverage.
