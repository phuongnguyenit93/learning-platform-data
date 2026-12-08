# Scoping Behavior by Call Chain Instead of Single Code Location

## 1. Core Mindset: Same Method, Different AOP Behavior by Path

In **Aspect-Oriented Programming (AOP)**, a **pointcut** selects *join points* where the AOP mechanism can intervene; **advice** defines the behavior running at selected points. Many familiar rules inspect only code location or signature, such as "every execution of method `reserve()`." In practice, however, the same `reserve()` may need a different policy when called from a **checkout** workflow compared to when run from a maintenance job or a separate inspection API.

For example:

~~~text
Path A: checkout(orderId)       Path B: nightlyRepair()
             |                            |
             v                            v
        validate()                     reserve()
             |
             v
          reserve()
             |
             v
          audit()
~~~

At those `reserve()` invocations, **the implementation location can be identical**, yet the **dynamic calling context** differs:

- When `reserve` is inside an active call chain initiated by `checkout`, we may want to attach a special trace span or check invariants specific to the checkout workflow.
- When `reserve` runs standalone or from `nightlyRepair`, checkout-specific advice **should not run**.

The idea of **scoping behavior by call chain (dynamic control-flow scoping)** is:

> Select a target join point `Q` **only when** a selected root join point `P` is present in the active call chain, instead of looking solely at `Q`'s code location.

Logically:

~~~text
Q  AND  insideDynamicControlFlow(P)
~~~

For example:

~~~text
Q = execution(reserve(..))
P = execution(checkout(..))

Observe reserve only when a checkout is active on the current call chain.
~~~

This is a **conceptual model**, not mandatory syntax across every AOP engine. Some pointcut languages call dynamic flow selectors `cflow(P)` and `cflowbelow(P)`; other tools may use different names/APIs or context propagation mechanisms, or may not support this feature.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **code-location selectors** from **dynamic control-flow selectors**.
2. Determine accurately when a flow `P` starts/ends and which join point `Q` belongs to that flow.
3. Distinguish logic that includes the root (`cflow`) from logic that excludes the current root (`cflowbelow`).
4. Understand the impact of recursion, nested roots, exceptions, proxy bypasses, and thread/async boundaries.
5. Simulate the mechanism in Java 17, without mistaking the simulation for a real bytecode weaver.
6. Design flow-stateful advice that is safe regarding performance, concurrency, and cleanup.
7. Write integration tests proving which points are **selected** and which are **not selected**.

## 2. Static Code Location and Dynamic Call Chain Are Different Questions

A location- or structure-based pointcut typically cares about:

- Join point kind: call or execution, field get/set, constructor, etc., if supported by the engine.
- Method owner/type, method name, return type, parameters, modifiers.
- Annotations or metadata provided by the engine.
- Lexical location, such as code residing in a given type/block.
- Caller relationships described from static structure in applicable models.

A control-flow pointcut additionally asks:

- **At the moment this join point executes**, which call/root `P` is on the **dynamic call stack**?
- Where did the flow start, and is it still open or has it left scope?
- Does target `Q` occur while the flow is active?
- If multiple nested roots exist, which root or how many roots does `Q` belong to?

Comparison table:

| Criterion | Location/Signature Selection | Dynamic Control-Flow Selection |
| --- | --- | --- |
| Information source | Usually based on static join point and its metadata | Additionally relies on **active** call history |
| Same method `reserve` from two workflows | Usually matches equally if signature is identical | Can match in checkout, not match in repair |
| Needs to know if current root is on stack? | Not necessarily | Yes |
| Matching at build-time | Can evaluate static portion early | Flow condition usually must be evaluated at runtime |
| Coverage scope | Join points instrumented/matched by the tool | Intersection of instrumented join points and runtime condition |
| Async/thread hop | Depends on root join point/code layer | Must consider propagation of dynamic context |
| Runtime cost | Can be low when using static matching only | May need to maintain depth/context or check stack |
| Risks | Matching too broadly by signature | Scope leaks, flow confusion, overhead, and wrong propagation |

**Dynamic control flow is not the same as a static call graph.** A call graph describes edges that *can* appear; the dynamic call stack reflects only call frames *currently executing*. A path present in source code that is not taken on a particular request does not make the flow active.

## 3. Three Diagrams for Reading Flow Scope

### 3.1. Target Running Outside Any Root

~~~text
main
  └── reserve()           <- Q present, P=checkout inactive
~~~

`Q` matches by method name, but `Q AND cflow(P)` is false.

### 3.2. Target Running Below the Root

~~~text
main
  └── checkout()          <- P begins
        ├── validate()
        ├── reserve()     <- Q in flow P
        └── audit()       <- could be another Q
      checkout() returns  <- P ends
~~~

When `reserve()` runs, `checkout()` is still on the dynamic call stack. Therefore `cflow(P)` is true for `reserve`; if target Q does not coincide with the root, this case is also `cflowbelow(P)`.

### 3.3. Root Has Returned, Target Runs Again

~~~text
main
  ├── checkout()          <- P has ended
  └── reserve()           <- Q afterward, P no longer active
~~~

The fact that `checkout` **once** occurred is insufficient to put later `reserve` calls inside the checkout flow. Flow is a **dynamic, time-bounded scope**, not a "checkout was called once" flag.

## 4. Combining Root `P` and Target `Q`

Pointcut construction should separate two roles:

- **P = root selector:** a join point kind opening the scope, e.g., execution of `checkout(..)`.
- **Q = target selector:** a join point kind that advice wants to intercept, e.g., execution of `reserve(..)`.
- **C = dynamic flow condition:** at `Q`, is an instance of root `P` active?

We want the **intersection**:

~~~text
SelectedJoinPoints = Match(Q) ∩ WithinActiveFlow(P)
~~~

Some useful logical operations:

~~~text
Q AND cflow(P)
Q AND cflowbelow(P)
Q AND cflow(P1) AND NOT cflow(P2)
(Q1 OR Q2) AND cflow(P)
~~~

This is **conceptual** syntax. Availability of `AND`, `NOT`, `OR`, context variables, and parameter binding depends on the actual pointcut language. Avoid assuming it applies to every engine.

### 4.1. Do Not Make `P` Too Broad

If `P` selects a generic wrapper enclosing every request, nearly every `Q` in the application is inside the flow. The dynamic condition then ceases to narrow usefully while still adding checking overhead.

If `P` is too narrow or bypassed by a proxy, real flows that need observation may never open, preventing advice from running.

### 4.2. Do Not Make `Q` Too Broad

A `Q` matching **every method execution** inside checkout can generate huge event volume, including helpers, logging, instrumentation, and libraries supported by the engine. This easily raises overhead and causes recursion of the advice itself.

Narrow **both P and Q**, and include negative tests (negative coverage) for disallowed join point kinds.

## 5. Intersection Between Target Q and Dynamic Flow P

With a **single root occurrence P**, `cflow(P)` can select P itself and join points inside; `cflowbelow(P)` selects the part below, not **the occurrence itself that started that scope**. When there is **P nested inside P**, the inner P is a descendant of the outer P, so at inner P `cflowbelow(P)` can be true. Do not simplify this to "exclude every method with the same name as P."

~~~text
P checkout(outer)            cflow: yes; below: no (if no ancestor P)
  Q reserve()                cflow: yes; below: yes
  P checkout(inner)          cflow: yes; below: yes (due to outer)
    Q reserve()              cflow: yes; below: yes
outside Q reserve()          cflow: no; below: no
~~~

## 6. Applying to Business Paths Rather Than Code Names Alone

The goal of this article is **the same Q, selected only when a specific P remains on the actual call path**. Combine `Q AND cflow(P)` or `Q AND cflowbelow(P)` if the engine provides those designators, then test both the checkout flow and calls to Q from other workflows. Pair with a **sufficiently narrow Q pointcut** to avoid applying advice to every join point inside P. Too broad a root P makes the flow condition lose its selectivity.

This is a general semantic description; call-vs-execution, nested roots, binding capabilities, and proxy/weaving observability still require testing per technology. The focus ahead is **designing a policy based on actual paths**, not re-teaching a pointcut definition table.

## 7. Practical Example: Enabling Dedicated Auditing in the Checkout Flow

Suppose `reserve(resourceId)` is a reused API:

~~~text
API A:
  checkout() -> reserve() -> persist()

API B:
  performMaintenance() -> reserve() -> persist()
~~~

Requirement: record audit `RESERVATION_IN_CHECKOUT` only when `reserve` is called from checkout, and do not record this event when reserve is inside maintenance.

Instead of duplicating two implementations `reserveForCheckout()` and `reserveForMaintenance()`, one can express:

~~~text
Q = execution(reserve)
P = execution(checkout)

observe(Q) only if cflow(P)
~~~

Advantages:

- Target `reserve` does not need to know every caller workflow.
- The aspect can express **contextual intent**, rather than package-based intent.
- Auditing is scoped to the specific logical operation.
- Multiple Q join points inside the same P can be observed.

Considerations:

- If the audit requirement is security-mandatory, **do not rely solely** on a flow that can be bypassed via proxy/raw target/cross-thread calls.
- If the checkout flow calls an async API, stack-based control-flow conditions may not cross to worker threads.
- If `reserve` is simultaneously called in another flow nested inside checkout, the dynamic scope still has P on the stack; add extra conditions if that is not the intent.

## 8. Complete Java 17 Example: Nested Roots, Out-of-Flow Calls, and Exceptions

The **CallFlowScopeDemo.java** program uses Java 17 and **JDK interface proxies** to simulate two layers of interception:

1. A proxy for `Checkout.checkout()` opens a flow scope using `Flow.inRoot()`.
2. A proxy for `Steps.step()` checks whether any checkout root is active on the **current thread** and prints the conditional pointcut status.
3. `CheckoutCore("outer")` additionally calls `checkout("inner")` **through the installed proxy**, creating two nested roots.
4. `outer` also spawns a new thread calling `Steps.step()`; the new thread does not automatically inherit the outer thread's ThreadLocal context.
5. `checkout("bad")` throws an exception, yet `finally` still pops the root and removes the ThreadLocal when the stack is empty.
6. When calling `Steps.step()` outside checkout, the flow condition is false.

**Note on simulation semantics:** the line `ROOT enter ... below=...` checks whether the current root has **a root ancestor**; whereas `POINT step ... below=...` treats `step` as a non-root descendant, so `below=true` whenever at least one root is active. This illustrates `cflow`/`cflowbelow` relationships, **not a complete pointcut implementation or bytecode weaving**.

Create the file `CallFlowScopeDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayDeque;
import java.util.Deque;

public final class CallFlowScopeDemo {
    @FunctionalInterface interface Action<T> { T run() throws Throwable; }
    interface Steps { void step(String name); }
    interface Checkout { String checkout(String id); }

    static final class Flow {
        private final ThreadLocal<Deque<String>> roots =
                ThreadLocal.withInitial(ArrayDeque::new);

        <T> T inRoot(String name, Action<T> action) throws Throwable {
            Deque<String> stack = roots.get();
            stack.push(name);
            System.out.println("ROOT enter " + name
                    + " cflow=true below=" + (stack.size() > 1)
                    + " depth=" + stack.size());
            try {
                return action.run();
            } finally {
                System.out.println("ROOT exit " + name);
                stack.pop();
                if (stack.isEmpty()) roots.remove();
            }
        }

        void report(String name) {
            Deque<String> stack = roots.get();
            boolean active = !stack.isEmpty();
            System.out.println("POINT step " + name
                    + " cflow=" + active
                    + " below=" + active
                    + " depth=" + stack.size());
            if (!active) roots.remove();
        }

        int depth() {
            Deque<String> stack = roots.get();
            int count = stack.size();
            if (count == 0) roots.remove();
            return count;
        }
    }

    static Object invoke(Object target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapper) {
            throw wrapper.getCause();
        }
    }

    static final class StepCore implements Steps {
        public void step(String name) {
            System.out.println("BODY step " + name);
        }
    }

    static Steps observe(Steps target, Flow flow) {
        return (Steps) Proxy.newProxyInstance(
                Steps.class.getClassLoader(),
                new Class<?>[] { Steps.class },
                (proxy, method, args) -> {
                    if ("step".equals(method.getName())) {
                        flow.report((String) args[0]);
                    }
                    return invoke(target, method, args);
                });
    }

    static final class CheckoutCore implements Checkout {
        private final Steps steps;
        Checkout nestedProxy;

        CheckoutCore(Steps steps) { this.steps = steps; }

        public String checkout(String id) {
            steps.step("begin-" + id);
            if ("outer".equals(id)) {
                System.out.println("NESTED result=" + nestedProxy.checkout("inner"));
                Thread child = new Thread(() -> steps.step("new-thread"));
                child.start();
                try {
                    child.join();
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("interrupted", error);
                }
            }
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("invalid order");
            }
            steps.step("end-" + id);
            return "ok:" + id;
        }
    }

    static Checkout scope(Checkout target, Flow flow) {
        return (Checkout) Proxy.newProxyInstance(
                Checkout.class.getClassLoader(),
                new Class<?>[] { Checkout.class },
                (proxy, method, args) -> {
                    if (!"checkout".equals(method.getName())) {
                        return invoke(target, method, args);
                    }
                    String id = (String) args[0];
                    return flow.inRoot(id, () -> invoke(target, method, args));
                });
    }

    public static void main(String[] args) {
        Flow flow = new Flow();
        Steps steps = observe(new StepCore(), flow);
        CheckoutCore core = new CheckoutCore(steps);
        Checkout checkout = scope(core, flow);
        core.nestedProxy = checkout;

        steps.step("outside");
        System.out.println("RESULT " + checkout.checkout("outer"));
        steps.step("outside-again");

        try {
            checkout.checkout("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("CAUGHT " + error.getMessage());
        }
        steps.step("after-error");
        if (flow.depth() != 0) {
            throw new AssertionError("flow leaked");
        }
        System.out.println("ASSERT depth=0");
    }
}
~~~

Compile/run on JDK 17 or higher:

~~~bash
javac --release 17 -encoding UTF-8 CallFlowScopeDemo.java
java CallFlowScopeDemo
~~~

**Exact output** verified with the compiler and JVM:

~~~text
POINT step outside cflow=false below=false depth=0
BODY step outside
ROOT enter outer cflow=true below=false depth=1
POINT step begin-outer cflow=true below=true depth=1
BODY step begin-outer
ROOT enter inner cflow=true below=true depth=2
POINT step begin-inner cflow=true below=true depth=2
BODY step begin-inner
POINT step end-inner cflow=true below=true depth=2
BODY step end-inner
ROOT exit inner
NESTED result=ok:inner
POINT step new-thread cflow=false below=false depth=0
BODY step new-thread
POINT step end-outer cflow=true below=true depth=1
BODY step end-outer
ROOT exit outer
RESULT ok:outer
POINT step outside-again cflow=false below=false depth=0
BODY step outside-again
ROOT enter bad cflow=true below=false depth=1
POINT step begin-bad cflow=true below=true depth=1
BODY step begin-bad
ROOT exit bad
CAUGHT invalid order
POINT step after-error cflow=false below=false depth=0
BODY step after-error
ASSERT depth=0
~~~

### 8.1. Why Does `outside` Not Belong to the Flow?

`steps.step("outside")` is called when no `checkout()` through the root proxy is active. `Flow.report` sees an empty stack and prints `cflow=false below=false depth=0`. Target `StepCore.step` still runs.

This shows that **not matching the flow does not necessarily mean not executing the business method**. In the program, the `Steps` proxy still observes the call site and prints `false` for learning; an actual `Q AND cflow(P)` pointcut can choose **not to run specialized advice** on those calls.

### 8.2. Why Does Root `outer` Have `below=false`?

`Flow.inRoot("outer")` pushes the first root onto the stack, so `depth=1`. That first root occurrence belongs to `cflow(P)` yet **does not lie below another occurrence of P**. Hence `below=false` for the **root event**.

Afterward, `step("begin-outer")` is a join point Q distinct from the root. It runs **below the active checkout**, so `below=true` even though there is only one root and `depth=1`.

### 8.3. Why Does Root `inner` Have `below=true`?

`CheckoutCore` calls `nestedProxy.checkout("inner")` from inside `checkout("outer")`. The root proxy is entered again, the stack has `["inner","outer"]`, `depth=2`.

`inner` is both its own root P and **lies below root `outer`**, so `cflowbelow(P)` can be true at the inner root. This case easily exposes the misconception `cflowbelow(P) = cflow(P) && !P`.

### 8.4. Why Does the New Thread Have `cflow=false` Even Though Created Inside Checkout?

`outer` creates a new Java thread and calls `steps.step("new-thread")` on that thread. `Flow` uses a regular `ThreadLocal`, so the child thread **does not inherit the root stack** of the caller thread.

The output `POINT step new-thread cflow=false...` is the expected result for this simulation mechanism. One should not generalize that **every** AOP system or distributed tracing loses context across async: some systems have explicit propagation mechanisms or different flow models. You must know the exact contract of the technology in use.

### 8.5. Why Does the Flow Not Leak When the Target Throws an Error?

`checkout("bad")` opens a root, runs one `step`, and then throws `IllegalArgumentException`. `Flow.inRoot()` uses `finally` to pop the root even when `action.run()` throws, and calls `roots.remove()` when the stack is empty.

Afterward, `steps.step("after-error")` has `cflow=false` again; `ASSERT depth=0` confirms the scope is no longer active.

Forgetting `finally/remove` can cause a reused thread pool worker to carry wrong context from a previous request, resulting in **incorrect behavior scoping** or data leaks.

### 8.6. Proxy vs. Weaving in the Example

- `scope(...)` is a **JDK interface proxy**; the root is opened because the caller actually invokes **`checkout` through the proxy**.
- `observe(...)` is also a proxy; `step` is observed because `CheckoutCore` holds the `Steps` proxy.
- If a caller holds a raw `CheckoutCore` or creates a raw `StepCore`, the corresponding proxy layer can be bypassed.
- `nestedProxy` is passed into the core so nested checkout goes through the root wrapper; calling `this.checkout(...)` inside the target usually bypasses the outer wrapper.
- This simulation code **does not automatically recognize join points via pointcut syntax and does not transform bytecode**.
- An AOP engine weaving `execution(checkout)` may behave differently from a proxy regarding self-invocation, yet you must still verify capabilities and actual scope.

**The verified lesson is dynamic root stack conditions and cleanup**, not a guarantee that all AOP tools share the same `ThreadLocal` implementation.

## 9. Why Is `ThreadLocal` Useful Yet Insufficient?

`ThreadLocal` gives each thread its own state stack. Using a stack instead of a single `boolean` handles nested roots:

~~~text
enter outer: [outer]
enter inner: [inner, outer]
exit inner:  [outer]
exit outer:  []
~~~

If using only `boolean active = true/false`:

~~~text
outer sets true
  inner sets true
  inner finally sets false  <- WRONG: outer is still active
outer continues            <- treated as outside flow
~~~

Techniques that can be used:

- **Depth counter:** increment on root enter, decrement on exit; sufficient if only knowing how many roots of the same kind are active.
- **Stack:** stores each root's identity/context, used when exact request ID, parent scope, and nested lifecycle are needed.
- **Immutable context token:** passed explicitly across async boundaries where applicable.
- **Scoped execution context:** a runtime abstraction with explicit lifecycle, whose propagation capability depends on the API.
- **Instrumentation-provided state:** the engine manages flow itself without the application writing ThreadLocal.

**Cleanup must be symmetric**. With `ThreadLocal` in thread pools, `remove()`/restoring the previous value when leaving scope is critical. A value holding payloads, user info, or classloaders for too long can cause memory leaks and cross-request context exposure.

### 9.1. Why Not Use a `static boolean` Variable?

Because all threads can share the same flag. Request A running checkout sets it true, and request B calling reserve independently could also be treated as inside checkout. `volatile` only provides visibility; it does not turn a global flag into per-call-chain state.

### 9.2. Should `InheritableThreadLocal` Be Used?

Do not treat it as a default solution. `InheritableThreadLocal` can copy values when a child thread is **created**, yet in thread pools threads are pre-created and reused, so it **is not reliable context propagation** for logical task boundaries. It can also carry context for too long or outside intended scope.

## 10. Dynamic Control Flow Differs from Business Relationships

A call flow can span many steps:

~~~text
checkout()
  validation()
    loadUser()
  reserve()
    persist()
  notify()
~~~

A root `checkout()` can encompass all of them, including library code if pointcut Q selects it and the engine can instrument it. However, **being below the checkout root does not mean all operations belong to the same transaction**.

- Control-flow scope is a **call relationship**.
- Transaction scope is a **resource commit/rollback relationship**.
- Trace scope is an **observation relationship of logical operations**.
- Security scope is a **trusted authorization relationship**.
- Async operation scope can outlive the root method return.

A flow pointcut does not automatically create a database transaction, guarantee verified identity, or prevent another caller from bypassing security code.

If strict authorization is required, place enforcement at a trustworthy boundary, without relying solely on whether a method has `checkout` on the stack across all call paths.

## 11. Recursion, Nested Roots, and Per-Flow State

### 11.1. Recursion with the Same Root Selector

~~~text
process(level=3)   <- P root #1
  process(level=2) <- P root #2, below #1
    process(1)     <- P root #3, below both #1 and #2
~~~

If using `cflow(P)`, all three method executions can match. With `cflowbelow(P)`, root #1 is not below itself, whereas roots #2 and #3 lie below outer roots.

A `depth` counter indicates how many root occurrences are active, but does not identify **which root** when actor/order/request contexts must be distinguished. For per-flow logic, use a stack or context frames with distinct identifiers.

### 11.2. Per-Flow Aspect Instantiation Differs from Per-Invocation

An engine may provide an aspect instance existing for **one root control flow**, shared across child join points, and cleaned up when the root finishes. This does not mean creating a new instance on **every** `reserve` invocation.

For example, a trace context with `traceId` created at `checkout` and shared by `reserve` and `persist`. If `checkout` is nested, you must define whether inner uses outer's trace or creates a child span/context.

Do not assume every AOP engine provides this scope kind. It can be simulated with an explicit context object, provided real ownership and propagation exist.

### 11.3. A Root Can Appear Inside Advice

If an around advice on Q calls a method that also matches P, a new flow can open **inside advice code**. If an around advice on P calls P itself without a guard, recursion can occur.

Cases to test:
- advice makes a logging/metrics call that re-enters the pointcut;
- nested root opened on an exceptional path;
- root opened and target returns early;
- root opened yet `proceed` is not called (short-circuit);
- outer root remains active after inner root finishes.

## 12. Exceptions and Flow Exit Paths

A root P can terminate via:

- Normal return.
- Throwing an exception.
- Around advice at root catching an exception and returning a fallback.
- Advice short-circuiting before calling target.
- Target/inner advice throwing an error during cleanup.

**Principle:** flow scope must end according to the **root lifecycle actually defined by the engine**, not only on successful completion. With self-written implementations, use `try/finally` and restore/remove context.

Conceptual Java pattern:

~~~java
Context previous = current.get();
current.set(next);
try {
    return proceed();
} finally {
    if (previous == null) current.remove();
    else current.set(previous);
}
~~~

This is non-standalone pseudocode; `Context`, `current`, `next`, and `proceed` must be supplied. It illustrates **restoring the previous context** when leaving a nested scope, rather than crudely assigning null.

### 12.1. Errors in Advice Before the Root

If advice defines a root scope before `proceed` but context initialization throws an exception, you must know whether the scope was already installed into ThreadLocal and what cleanup is needed. Do not `push` and then call untrusted logic **before entering the `try/finally` region**.

### 12.2. Cleanup Can Also Throw

If `close()` of a resource in the flow throws an error, it can mask the exception from the target. Good cleanup distinguishes primary errors from secondary errors, using appropriate contracts (`try-with-resources` supports suppressed exceptions in Java-defined cases).

### 12.3. Which Flow Is Active When After Callbacks Run?

If `around(P)` advice is still inside `try` before popping, operations in its `afterReturning` or `finally` may **still be inside flow P** depending on organization. If Q is called from cleanup logic itself, Q may also satisfy the dynamic condition.

To exclude advice-internal logging from Q, design the pointcut to exclude instrumentation regions or move work after context restoration, depending on the goal. Do not assume the root ends right when the target method returns if outer advice still holds the scope.

## 13. Thread Hops, Async, and Distributed Calls: The Hardest Boundary

Traditional synchronous call stack:

~~~text
Thread A:
  checkout()
    reserve()
      persist()
  return
~~~

With an async handoff:

~~~text
Thread A: checkout()
            submit(task) --------+
          return                |
                                v
Thread B:                   reserve()
                               persist()
~~~

At the moment Thread B runs `reserve`, Thread B's stack **does not contain Thread A's `checkout()` frame**. `checkout` may even have returned. Under the physical call-stack definition of cflow, `reserve` does not belong to P's active flow on Thread B.

### 13.1. To Flow Across Async, Scope Must Be Redefined

**Logical operation context** can be used to carry `operationId`, security principal, trace IDs, deadlines, etc. to task B. However, this is **an additional propagation mechanism**, not automatically synonymous with `cflow(P)`.

Questions to answer:

1. Where is context captured before `submit`?
2. Does the task receive context via parameter, wrapper, scheduler API, or what abstraction?
3. If the task runs after the root method returns, how long does the context remain valid?
4. Can that context be used to **open a new logical root**, or only as tracing data?
5. Who restores/removes context on the worker thread after the task?
6. When cancellation/retry occurs, which context ends and which resources are closed?
7. Does the context contain secrets or personal information whose propagation must be restricted?

### 13.2. Async Method Return Does Not Equal Operation Completion

A method returning `CompletableFuture<T>` can finish **right after scheduling the task**. Around advice wrapping the method can pop the control-flow scope on method return, while real work is still pending. If auditing must track the whole operation, pick another lifecycle attached to Future completion/cancellation.

Do not call `join()` in advice just to extend stack scope if doing so turns an async API into a blocking one and risks deadlock.

### 13.3. Distributed Tracing Is a Correlation Link, Not a Shared Stack

Service A calls Service B over HTTP. B does not have A's Java call stack. A trace context can be sent via request headers to link spans, yet that does not make a JVM-local `cflow(checkout)` pointcut in B automatically true. B must have an explicit policy based on authenticated/permitted context.

## 14. Call Join Points and Execution Join Points Change Flow Boundaries

In some AOP models:

- A **call join point** sits at the **caller site making the call**.
- An **execution join point** sits at the **execution body of the callee**.

With `P=call(checkout(..))` and `P=execution(checkout(..))`, the flow root can begin at slightly different logical points. Likewise, `Q=call(reserve(..))` differs from `Q=execution(reserve(..))`.

Consequences:

- If only **caller call sites** are instrumented, calls not coming through woven callers may not be selected.
- If **callee execution** is instrumented, every entry into the woven callee can be selected, including direct calls.
- With **proxies**, JDK `InvocationHandler` observes only calls through the proxy. It does not automatically equate to all call/execution join points in an AOP language.
- If `checkout()` calls `this.checkout()`, the outer proxy can be bypassed on the internal call; execution weaving may still see it if the class is woven.

Therefore, when choosing P/Q, specify the **join point kind**, not just the method name.

## 15. Weaver/Proxy Coverage Is a Prerequisite Before Speaking of Flow

Even if the flow concept is right, if a join point is not instrumented then advice will not run:

| Scenario | Question to check |
| --- | --- |
| JDK interface proxy | Does the caller actually hold proxies for both P and Q? |
| Subclass proxy | Are method overrides/dispatch valid? |
| Compile-time weaving | Does the final artifact contain all join points to observe? |
| Binary/post-compile weaving | Are raw and woven outputs mixed? |
| Load-time weaving | Was the transformer installed before target classes were defined? |
| Separate classloader | Do runtime P/Q classes belong to selected loaders? |
| `final`, `private`, `static` methods | Does the engine support them or only proxied methods? |
| Constructor/field | Does the pointcut model define those join point kinds? |
| Native/JDK internals | Can they be validly instrumented in the current runtime? |

A proxy wrapper may intercept `checkout` calls yet **not see `reserve` if reserve is called via a raw target**. Hence testing "`checkout` opens flow correctly" does not prove `Q AND cflow(P)` has proper coverage.

## 16. Performance Optimization for Dynamic Control-Flow Pointcuts

A purely static pointcut can be optimized by the engine at compile/load-time. A dynamic flow condition may require **runtime checks** or maintaining context/counters.

Costs can come from:

- Many Q join points being instrumented and having to check an active flag/depth.
- Root enter/exit having to push/pop context.
- `ThreadLocal` lookups, allocations, or context object creation.
- Stack inspection in implementations using call-stack scanning.
- Advice running multiple times in nested flows.
- Async context capture/restore.
- Logging/metrics/I/O inside advice, sometimes more expensive than matching itself.

Do not claim `cflow` always carries a fixed complexity across all tools. One engine may optimize with counters/markers; another uses a different strategy, giving the same expression different overhead.

### 16.1. Narrow `Q` First

Instead of matching every method and asking "is it inside checkout?", select a narrow `Q` such as only operations genuinely needing auditing. This reduces the number of join points capable of executing the dynamic check.

### 16.2. Keep Context Lightweight

A flow scope needing only an identifier, depth, and a few immutable properties can be cheaper than a resource-heavy object. Avoid creating HTTP clients/loggers on every Q invocation.

### 16.3. Avoid Infinite Logging from Self-Interception

If advice calls a logger whose methods also match Q, recursion can occur. Separate advice implementation from domain join points, and write negative coverage tests.

### 16.4. Measure Cost on Realistic Workloads

Measure `Q` hit frequency, flow active ratio, allocation rate, p95/p99 latency, and throughput. Compare against an uninstrumented baseline or static-pointcut-only baseline. Do not use a single-threaded microbenchmark to conclude production performance under concurrency.

## 17. When to Use Dynamic Flow vs. Explicit Context Passing?

| Problem | Potentially suitable approach |
| --- | --- |
| Adding tracing/logging to **synchronous** helper calls below a root | Dynamic control-flow pointcut if engine supports it |
| Selecting Q when method belongs to a specific synchronous workflow | `Q AND cflow(P)` or equivalent |
| Logic required to hold across async/thread/distributed boundaries | Explicit/context propagation with clear ownership |
| Mandatory authorization for all callers | Enforce at trust boundary, do not rely solely on stack root |
| Auditing by business commit | Attach event to commit/outbox boundary instead of method flow alone |
| Per-request timing | Per-invocation local state or context propagation |
| Tracking nested/recursive operations | Stack frames or scoped context supporting nesting |
| Every method in a package needs the same behavior | Static structural pointcut may be simpler |
| Control flow too broad with heavy hot path | Consider narrowing Q or redesigning |

**More dynamic is not always better.** If the intent is "every method of a type," a static pointcut is easier to understand and usually incurs less runtime work. Flow conditions add value only when **runtime context is what distinguishes the requirement**.

## 18. Testing: Proving Both Positive and Negative Coverage

Minimum test table for `P=checkout` and `Q=reserve/step`:

| Case | Flow P active? | Expectation for Q |
| --- | --- | --- |
| Standalone `reserve` | No | Does not trigger `cflow(P)` advice |
| `checkout → reserve` | Yes | Triggers |
| `checkout → helper → reserve` | Yes | Triggers even without direct call |
| `checkout` returns then `reserve` | No | Does not trigger |
| Nested `checkout(inner)` | Has outer P ancestor | Inner root can be selected by `cflowbelow(P)` |
| Multi-level recursion | Multiple P frames | Accurate scope/depth, no leaks |
| Target throws | Yes before exit | Cleanup; next call must have no flow |
| Around advice at root catches/recovers | Depends on root lifecycle | Scope ends at the right place |
| `checkout` via raw target bypassing proxy | Does not open proxy scope | Test detects missing coverage |
| `reserve` via raw target bypassing Q proxy | Invisible to Q proxy | Do not pretend Q advice ran |
| Child thread using normal ThreadLocal | Does not automatically have context | Does not trigger flow per simulation |
| Explicit propagation configured | Per contract | Test capture/restore, timeout, and cancellation |
| Two concurrent requests | Separate scope per thread/task | No cross-request flow mixing |
| One root call runs `proceed` twice | Can produce 2 downstream flows | Count Q invocations clearly |
| Q has another overload | Per pointcut signature | Does not mis-match |

### 18.1. What Assertions Should Be Included?

- **Caller outcome:** original result/exception preserved if advice is observational only.
- **Root depth/context:** changes properly on P enter and exit.
- **Advice event count:** Q in flow runs the expected number of times.
- **Target execution count:** do not use advice count as business count if retry/cache applies.
- **Negative coverage:** Q outside flow records no flow-specific events.
- **Exception cleanup:** after errors, ThreadLocal/stack is clean.
- **Concurrency:** two different flows do not mix root IDs.
- **Async propagation:** do not infer from logical relations that thread stack contains P.

### 18.2. Why Is Testing Only One Q Call Inside Checkout Insufficient?

It fails to prove:
- Standalone `reserve` will not receive advice.
- Exceptions do not keep scope active indefinitely.
- Nested roots work properly.
- A callback on another thread has/lacks context as designed.
- Real AOP code is wired through the proper proxy or woven artifact.

Correctness of flow-based AOP lies at the **boundaries**; you must test entering, exiting, and crossing boundaries.

## 19. Common Errors

1. **"Same method means advice must always run the same way."** Not with dynamic flow; caller context can differ.
2. **"Static call graph suffices to prove P is active."** No; dynamic stack contains only calls currently underway.
3. **"`cflow(P)` only selects child methods."** Usually also includes root P.
4. **"`cflowbelow(P)` is just `cflow(P) && !P`."** Wrong for nested/recursive P.
5. **"Having P in request history keeps the flow active forever."** No; once root exits, scope must close.
6. **"A single `boolean active` suffices for all nested roots."** Wrong if inner exit turns off outer flow.
7. **"A `static boolean` accurately tracks flow across multiple threads."** Wrong; global context mixes requests.
8. **"ThreadLocal automatically follows every Future and executor."** No.
9. **"Child threads always inherit the right logical control-flow scope."** No; propagation needs an explicit contract.
10. **"A cflow pointcut is also a transaction."** There is no atomic commit/rollback from stack relations alone.
11. **"If a pointcut matches Q, any proxy sees self-invocation."** Not for many wrappers.
12. **"Compile-time weaving has no runtime conditions."** Flow conditions are still evaluated at runtime.
13. **"Once a root proxy opens a flow, every Q is instrumented."** Q still has its own coverage.
14. **"`cflowbelow` always excludes every P occurrence."** Not when P is nested below another P.
15. **"Flow cleanup is needed only on normal return."** Wrong; exceptional exits must also pop/restore.
16. **"Leaving ThreadLocal intact in a worker pool is harmless."** Easily leaks memory and context across requests.
17. **"Control-flow selectors have identical syntax in all engines."** No; capabilities/semantics differ.
18. **"Only root method name is needed, not call/execution kind."** No; kind affects coverage.
19. **"Broader Q is safer."** Overly broad Q can instrument advice/logging itself.
20. **"cflow is always as fast as static matching."** No guarantee; runtime checks exist.
21. **"Basing security solely on checkout being on the stack is enough."** Dangerous with bypasses/async and other trust boundaries.
22. **"Method returning a Future means the whole operation finished."** No; the task may continue.
23. **"ThreadMX/stack trace at any instant always shows exact context."** Instrumentation and async can alter context.
24. **"Every nested root must create an aspect instance."** Depends on engine scope/lifecycle.
25. **"Only direct children belong to cflow."** No; grandchildren and deeper calls also lie below root while flow is active.
26. **"Advice returning a fallback keeps P active for later calls."** Not once the root has left scope.
27. **"Whenever Q is in the same type as P, it is in cflow(P)."** No; type relationship does not prove dynamic ancestry.
28. **"A `cflow=true` log proves every method is woven."** No; Q coverage must be tested per group.

## 20. Self-Check Questions

**Question 1.** `reserve()` is called once from `checkout()` and once independently. Does the code point `reserve` change?  
**Answer:** Not necessarily. However, the dynamic control-flow condition can be true in the checkout call and false in the independent call.

**Question 2.** Does `cflow(P)` include root P?  
**Answer:** In the common semantics of this model, yes.

**Question 3.** Does `cflowbelow(P)` include the first root P?  
**Answer:** Not if it does not lie below any other P occurrence.

**Question 4.** In `checkout outer → checkout inner`, can the inner root match `cflowbelow(P)`?  
**Answer:** Yes, because the inner root lies **below the outer root**, even though it also belongs to P.

**Question 5.** Why does `boolean active` fail with nested roots?  
**Answer:** Inner exit can set false while outer is still active; a counter/stack or restoring previous context is needed.

**Question 6.** If checkout throws, what must the flow condition be on the subsequent call?  
**Answer:** False once the root has exited; scope must clean up in `finally`.

**Question 7.** If a `reserve` runs in a child thread created from checkout, does ThreadLocal normally see P automatically?  
**Answer:** No; a new thread has its own context unless designed propagation is present.

**Question 8.** Does a distributed trace context sent to another service make `cflow(P)` on the remote side automatically true?  
**Answer:** No. Tracing context is data sent over the network, not a shared call stack across two JVMs.

**Question 9.** Why must Q be restricted separately from P?  
**Answer:** Q decides which join point kinds can receive advice; overly broad Q causes overhead, recursion, and event noise.

**Question 10.** Distinguish dynamic flow condition from lexical location in one short sentence.  
**Answer:** Lexical selects based on code position/structure; dynamic flow selects based on calls **currently active** at execution time.

**Question 11.** In the `CallFlowScopeDemo` example, why does `ROOT enter inner` have `below=true`?  
**Answer:** Because `inner` is called through the proxy while the `outer` root is still active, making the inner root a descendant of the outer root.

**Question 12.** Why does `POINT step new-thread` have `cflow=false`?  
**Answer:** The demo uses a standard ThreadLocal and does not pass the stack to the new thread.

**Question 13.** Can a `cflow` condition be used as the sole means to protect permissions?  
**Answer:** Not when proxy bypasses, async boundaries, or call paths not going through the root exist; permissions must be enforced at trustworthy boundaries.

**Question 14.** An instrumented method Q is called after checkout has returned. Is it still inside the flow?  
**Answer:** No, unless another root P is active in the context under consideration.

## 21. Application Process

1. **Define P clearly:** what is the real workflow root, call or execution join point?
2. **Define Q clearly:** which methods/operations need advice only when inside P?
3. **Choose inclusive/exclusive:** include the root or only descendants? Check nested roots.
4. **Determine interception mechanism:** do proxies, code weaving, or other instrumentation have sufficient coverage?
5. **Design context scope:** depth/stack/owner, when to push/pop, how to clean up on exceptions.
6. **Analyze recursion/nesting:** does inner root need its own context or share outer's?
7. **Analyze async/thread hops:** is explicit propagation needed or only synchronous scope supported?
8. **Do not use flow as security/transaction proof without verifying** real boundaries.
9. **Narrow P and Q:** avoid matching everything and filtering at runtime.
10. **Test positive and negative paths:** same Q inside/outside P; root return/throw; nested P; multithreading.
11. **Test on final artifact/deployment:** classloaders, agents, proxy references, and precedence.
12. **Measure overhead:** instrumented join point count, Q frequency, memory/context cleanup, and latency.
13. **Document semantics:** is flow lifetime stack-based or logical-task-based, who propagates and who disposes?
14. **Monitor drift:** when called from new workflows or migrated to async, update scope tests.

## 22. Summary

**Scoping behavior by call chain instead of single code location** lets you express a contextual AOP intent: **select join point Q when it occurs inside the dynamic control flow of an active root P**. Conditions using `cflow(P)` typically include the root and descendants; `cflowbelow(P)` typically excludes the root occurrence itself, yet can still select a P nested below another P.

The decisive factor is **time and call-stack relationship**, not merely method signature or a call graph diagram. Therefore the design must properly handle nested/recursive roots, exception cleanup, per-flow state, proxy/weaving coverage, thread/async boundaries, and runtime overhead. Java `ThreadLocal` + stack can simulate the idea for a synchronous flow, yet does not turn into a pointcut engine or cross-system context propagation by itself.

Combine **root selector P, target selector Q, and a clearly scoped dynamic condition**, then test both cases where Q lies inside P and cases where it must stay outside. When the same method is reused across multiple workflows, the flow-based perspective helps define accurately **when** advice truly makes sense, rather than applying an overly broad policy to every call.
