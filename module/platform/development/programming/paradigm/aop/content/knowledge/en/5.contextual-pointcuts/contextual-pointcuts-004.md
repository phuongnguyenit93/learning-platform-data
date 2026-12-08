# Selecting by Control Flow of a Call

## 1. The problem: the same method, different calling contexts

A **pointcut** in Aspect-Oriented Programming (AOP) selects the **join points** where a cross-cutting behavior should apply. Many basic pointcuts select using static information: method name and signature, declaring type, visibility, or annotations. Sometimes, however, the requirement is not **which method**, but **within which processing flow that method is called**.

For example, an application has a `reserve()` operation to hold inventory. This method may run in two situations:

- Called **inside a `checkout()` execution** to complete an order.
- Called **directly** from another business flow unrelated to payment checkout.

If an event-logging policy wants to observe inventory reservation only during checkout, a pointcut selecting every `reserve()` by name is too broad. We want to express:

> “Select the `reserve()` join point **when it lies within the dynamic control flow of a selected `checkout()` call**.”

This is the idea behind **control-flow pointcuts**. A common pair of concepts is `cflow(P)` and `cflowbelow(P)`, where `P` is a pointcut specifying the **starting point** of the observed scope. Not every AOP tool supports these operators or syntax; in this lesson, they are used to explain *semantics* before examining implementation limits.

## 2. What is “control flow”?

**Dynamic control flow** refers to what is actually executing along active call-and-return chains at the current moment. If `checkout()` calls `reserve()`, and `reserve()` calls `audit()`, then while `audit()` runs synchronously, both `checkout()` and `reserve()` are still active on the outside.

~~~text
Caller
  |
  v
checkout()             <- starting point P
  |
  +--> reserve()
  |      |
  |      +--> audit("reserve")
  |
  +--> audit("checkout")
  |
  v
return
~~~

Another `audit()` call from outside `checkout()` may reach the **exact same method**, yet it does not lie in this control flow.

Distinguish:

| Characteristic | Static signature matching | Dynamic control-flow matching |
| --- | --- | --- |
| Primary question | “Which method/point is this?” | “Inside which call chain is this point running?” |
| Deciding data | Type, name, modifiers, annotations, etc. | Call-stack state and active starting point |
| Two calls to the same method | Usually give the same result for static conditions | One may match while the other does not |
| Evaluation time | Can be determined ahead of time in many cases | Depends on runtime execution path |
| Cost | Can heavily optimize static information | May require tracking execution-flow activity |
| Purpose | Select API groups, classes, and technical roles | Select behavior while inside a specific business process |

Do not confuse “control flow” with **data flow** or “a graph showing where one method *might potentially* call another”. Static call graphs indicate possibility; cflow cares about **which calls are actually active** at the exact moment a join point occurs.

## 3. Semantics of `cflow(P)`

Let `P` be a pointcut selecting the join points that act as the **root** of the tracked flow. In an AOP model supporting this concept:

**`cflow(P)` selects join points occurring within the control flow of a join point matching `P`, including the matching point `P` itself.**

This means:

1. When no join point matching `P` is active, an outside join point is not selected merely for sharing a name with a future call.
2. Upon entering a root join point matching `P`, that root **is in `cflow(P)`**.
3. While the root has not exited, join points occurring below it along synchronous calls can belong to `cflow(P)`.
4. When the root finishes normally or exits via exception, the scope of that activation ends; subsequent join points no longer belong to that scope unless another root is active.

Example with `P` as “execution of `checkout()`”:

~~~text
POINT checkout              cflow(P) = true
  POINT reserve             cflow(P) = true
    POINT audit             cflow(P) = true
  POINT audit               cflow(P) = true
RETURN FROM checkout

POINT reserve (called alone) cflow(P) = false
  POINT audit                cflow(P) = false
~~~

The diagram illustrates conceptual semantics. It does not dictate the join point kinds of any particular technology; for example, “method call” may be viewed as a point at the caller, while “method execution” sits at the callee.

If you need to observe **only `audit()` calls during checkout**, the composite pointcut can be described as:

~~~text
isAuditJoinPoint AND cflow(checkoutStart)
~~~

Here `isAuditJoinPoint` selects the target points to observe, while `checkoutStart` defines the **contextual scope**. These two roles differ: omitting `isAuditJoinPoint` could select every join point inside checkout.

## 4. How `cflowbelow(P)` differs

**`cflowbelow(P)`** describes join points **strictly below an active join point matching `P`**, **excluding that activation's root point `P` itself**.

With `P` selecting external entries into `checkout()`:

| Join point | `cflow(P)` | `cflowbelow(P)` | Reason |
| --- | --- | --- | --- |
| Entry into root `checkout()` | Yes | No | `cflow` includes the root; `cflowbelow` excludes that root itself |
| `reserve()` called inside `checkout()` | Yes | Yes | Lies lower than the active root |
| `audit()` called deeply from `reserve()` | Yes | Yes | Still on the stack under the root |
| `audit()` called directly outside checkout | No | No | No active root |
| `reserve()` after checkout returns | No | No | Root scope has ended |

### 4.1. Why exclude the root point?

Some policies apply **only to sub-operations** of a task, not directly to the starting point itself. For instance, you may want to measure all inventory and audit operations performed *below checkout* without counting `checkout()` itself in a join-point counter. In that case `cflowbelow(P)` expresses the intent more accurately than `cflow(P)`.

### 4.2. Recursion and multiple nested roots

With recursion, `checkout()` can call another `checkout()` while the outer one has not finished. The **inner `checkout()`** is still a join point matching `P`, yet it simultaneously **lies below the outer root matching `P`**. Therefore, under dynamic flow semantics, a join point labeled `P` can still belong to `cflowbelow(P)` because it lies under **another root**.

Do not state overly simply that “every point matching `P` is excluded by `cflowbelow(P)`” in all cases. A more accurate phrasing is **it excludes the root point of the scope being evaluated; nested points matching `P` can lie below an outer root**.

### 4.3. Do not treat “below” as one direct level

`cflowbelow(P)` does not select only direct child calls. A join point several layers deep (`checkout → reserve → audit → persist`) can still match because it lies in the lower part of the same control flow. If the requirement is to select only the **immediate callee** of a call, that is a different problem and is not solved by “below” alone.

## 5. Combining control-flow pointcuts with target selection

A common mistake is writing only the scope rule and forgetting the target selection condition. Example goal:

> “Record metrics for `reserve()` executions occurring while `checkout()` is running, without recording metrics for every other method of checkout.”

Conceptual description:

~~~text
P = execution(checkout(...))
Q = execution(reserve(...))

selected = Q AND cflowbelow(P)
~~~

The words `execution`, `AND`, and ellipsis notation in the sketch are **explanatory notation**, not guaranteed common syntax across all AOP engines.

Meaning: `Q` specifies *the kind of join point to advise*; `cflowbelow(P)` specifies *the required context when it occurs*. If `reserve()` runs from another call path, `Q` still matches, yet the context condition is false, so it is not selected. If `audit()` runs inside checkout, the context matches, yet `Q` is false, so it is also excluded from this composite pointcut.

Other combinations can be used when supported:

| Description | Intended result |
| --- | --- |
| `Q AND cflow(P)` | Select `Q` while in `P`'s flow, possibly including the root if the root also matches `Q` |
| `Q AND cflowbelow(P)` | Select `Q` strictly below root `P` |
| `Q AND NOT cflow(P)` | Select `Q` when **not** in `P`'s flow |
| `(Q OR R) AND cflow(P)` | Select `Q` or `R`, but only within `P`'s context |
| `Q AND cflow(P) AND inBoundary(B)` | Select `Q` within `P`'s flow and the defined boundary `B` |

A broad negation `NOT cflow(P)` can select countless unrelated join points. Always constrain it with a target selector like `Q` so the rule expresses intent accurately and avoids overhead.

## 6. Runnable Java 17+ example: simulating cflow and cflowbelow

The following example uses a **JDK dynamic proxy** and a **`ThreadLocal` tracking the depth of active `checkout()` calls** to *visually simulate* the root of a control flow. This is **not a full AOP engine** and does not imply `cflow` is a built-in Java API. It demonstrates how a **context-aware selector** changes outcomes across different invocations.

So that internal calls also pass through the proxy, `Core` receives a `calls` reference pointing to the proxy interface. Calling `this.reserve()` directly would prevent the proxy from observing that call. This model tracks only **synchronous calls through the proxy on the same thread**.

Create file `ControlFlowPointcutDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public final class ControlFlowPointcutDemo {
    interface Operations {
        String checkout(String id);
        String reserve(String id);
        void audit(String event);
    }

    static final class Core implements Operations {
        private Operations calls;

        void bind(Operations calls) {
            this.calls = calls;
        }

        @Override
        public String checkout(String id) {
            System.out.println("CORE checkout");
            calls.reserve(id);
            calls.audit("checkout " + id);
            if ("bad".equals(id)) {
                throw new IllegalArgumentException("invalid order");
            }
            return "done " + id;
        }

        @Override
        public String reserve(String id) {
            System.out.println("CORE reserve");
            calls.audit("reserve " + id);
            return "reserved " + id;
        }

        @Override
        public void audit(String event) {
            System.out.println("CORE audit " + event);
        }
    }

    static final class FlowHandler implements java.lang.reflect.InvocationHandler {
        private final Operations target;
        private final ThreadLocal<Integer> checkoutDepth =
                ThreadLocal.withInitial(() -> 0);

        FlowHandler(Operations target) {
            this.target = target;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            int depthAtEntry = checkoutDepth.get();
            boolean isCheckout = method.getName().equals("checkout");
            boolean inCheckoutFlow = isCheckout || depthAtEntry > 0;
            boolean strictlyBelowCheckout = depthAtEntry > 0;

            System.out.println("POINT " + method.getName()
                    + " cflow=" + inCheckoutFlow
                    + " cflowbelow=" + strictlyBelowCheckout);

            if (isCheckout) {
                checkoutDepth.set(depthAtEntry + 1);
            }
            try {
                try {
                    return method.invoke(target, args);
                } catch (InvocationTargetException wrapped) {
                    throw wrapped.getCause();
                }
            } finally {
                if (isCheckout) {
                    if (depthAtEntry == 0) {
                        checkoutDepth.remove();
                    } else {
                        checkoutDepth.set(depthAtEntry);
                    }
                }
            }
        }
    }

    public static void main(String[] args) {
        Core core = new Core();
        Operations operations = (Operations) Proxy.newProxyInstance(
                Operations.class.getClassLoader(),
                new Class<?>[] { Operations.class },
                new FlowHandler(core));
        core.bind(operations);

        operations.audit("outside");
        System.out.println("RESULT " + operations.checkout("A-1"));
        System.out.println("RESULT " + operations.reserve("B-2"));
        try {
            operations.checkout("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("ERROR " + error.getMessage());
        }
        operations.audit("after-error");
    }
}
~~~

Compile and run commands:

~~~bash
javac --release 17 -encoding UTF-8 ControlFlowPointcutDemo.java
java ControlFlowPointcutDemo
~~~

Exact output, verified with Java 17 language target:

~~~text
POINT audit cflow=false cflowbelow=false
CORE audit outside
POINT checkout cflow=true cflowbelow=false
CORE checkout
POINT reserve cflow=true cflowbelow=true
CORE reserve
POINT audit cflow=true cflowbelow=true
CORE audit reserve A-1
POINT audit cflow=true cflowbelow=true
CORE audit checkout A-1
RESULT done A-1
POINT reserve cflow=false cflowbelow=false
CORE reserve
POINT audit cflow=false cflowbelow=false
CORE audit reserve B-2
RESULT reserved B-2
POINT checkout cflow=true cflowbelow=false
CORE checkout
POINT reserve cflow=true cflowbelow=true
CORE reserve
POINT audit cflow=true cflowbelow=true
CORE audit reserve bad
POINT audit cflow=true cflowbelow=true
CORE audit checkout bad
ERROR invalid order
POINT audit cflow=false cflowbelow=false
CORE audit after-error
~~~

### 6.1. Explaining five key segments

1. **`audit("outside")`:** no `checkout()` is active, so both `cflow` and `cflowbelow` are `false`.
2. **The `checkout("A-1")` point:** this is the newly selected root, so `cflow=true` yet `cflowbelow=false`. The depth counter is incremented before calling the target.
3. **Nested `reserve()` and `audit()`:** while checkout remains active, calls via the proxy lie **below the root**, so both flags are `true`. Even `audit("checkout A-1")`, called directly from checkout, belongs to `cflowbelow`.
4. **Standalone `reserve("B-2")`:** it has the same signature as `reserve("A-1")` yet is not under an active checkout; thus both flags are `false`. That is the core value of contextual pointcuts.
5. **`checkout("bad")` with exception:** in `finally`, the counter is restored, and afterward `audit("after-error")` runs outside with both flags `false`. Forgetting cleanup on error would falsely attach later calls to the old flow.

### 6.2. Why use a counter instead of a boolean?

If `checkout()` makes a nested call to another `checkout()`, setting a flag to `true` on entry and `false` on exit would be wrong: the inner checkout finishing would clear the state while the outer checkout is still running. **Depth counting** and restoring `depthAtEntry` in `finally` manage nested scopes more safely.

The example considers only one root `checkout()` and handles `cflowbelow` via `depthAtEntry > 0`. In a real AOP engine, matching roots, precedence, and computing points in flow may be implemented differently; do not treat this proxy example as a specification for all tools.

### 6.3. Limitations of the example

- Intercepts only methods called through the `Operations` interface proxy.
- The root selector here compares the name `checkout`; real applications must inspect signatures/overloads/annotations to avoid false matches.
- Data in `ThreadLocal` belongs to the **current thread** and does not automatically follow tasks switching threads.
- Proxies observe method entries and do not automatically detect constructors, field accesses, direct calls to targets, or join points supported deeper by bytecode weaving.
- There is no separate advice; the program prints selection results in the handler to illustrate semantics. To enforce a policy, combine the context condition with a target join point selector and place advice there.

## 7. Difference between cflow and static call graphs

Suppose code can follow two paths:

~~~text
Path A: checkout() -> reserve() -> audit()
Path B: adminTask() -> reserve() -> audit()
~~~

Looking only at source or a call graph, both paths have `reserve()` calling `audit()`. A static pointcut selecting `audit()` matches both. However, `cflow(checkout)` is **true only along Path A while a checkout is actually active**.

Nor does the fact that `checkout()` once created a task mean everything happening later lies on checkout's stack. **Data provenance** and **the current control stack** are two different relationships. To follow a request across async tasks or queues, you may need correlation IDs or context propagation rather than relying solely on `cflow` over a synchronous stack.

Questions that help pick the right approach:

- “In which class is a method declared?” → static metadata pointcut.
- “Is a method called while `checkout()` is still on the call path?” → control-flow pointcut.
- “Does a task share the same request ID as the initial checkout even if run later on another thread?” → needs correlation/distributed context; do not assume `cflow` suffices.
- “Is an argument the same object that appeared in the root call?” → an identity/value-flow problem distinct from merely tracking the call stack.

## 8. Recursion, reentrancy, and exceptions

### 8.1. Recursion and nesting

In recursive algorithms, the root `P` can be activated multiple times before the first invocation returns. With a simple boolean flag, an inner completion would wipe out the outer state. A stack or **depth counter** is the right model for representing how many root scopes are active.

**`cflowbelow(P)` is not simply NOT P.** An inner activation of `P` can simultaneously belong to set `P` and lie below an outer `P`. When writing pointcuts for recursion, decide whether you want to apply at **every level** or only the **topmost entry** of the call chain.

### 8.2. Exceptions and cleanup

When a root call throws an exception, `finally` cleanup blocks should execute for entered scopes. If the mechanism manages cflow itself, you rely on its scope-termination contract; when simulating it as in the example, state updates must live inside `try/finally`.

Note: if logging advice itself throws an exception, it can disrupt stack unwinding. When the goal is purely measurement, maintain an independent error policy for logging/metrics so the original exception is not accidentally masked.

### 8.3. Repeated calls into the target and advice ordering

If the same join point is wrapped by multiple `around` advices, each may call `proceed` or alter execution paths. With retries, a target may execute multiple times under the same root or under different roots, depending on where retry advice sits. Thus, **cflow tracks actual activations**, not the caller's “execute only once” intent.

Verify advice ordering and target execution counts when caches, retries, authorization, or transactions are present—especially when cross-cutting policies have side effects.

## 9. Cflow with asynchrony, threads, coroutines, and distributed tasks

Dynamic control flow of synchronous calls typically rests on call-stack state when the join point occurs. Moving to **another thread, a later callback, an event loop, or another process** does not guarantee keeping the active stack intact. Example:

~~~text
Thread A:
checkout()
  submitAsync(task)
  return                  <- checkout scope ends

Thread B (later):
task()
  reserve()
  audit()
~~~

On Thread B, you cannot look at the name `reserve()` and conclude `cflow(checkout)` holds on Thread A's call stack. If you must continue tracking “the same checkout operation”, consider **explicit context propagation** across tasks: request ID, trace ID, or a workflow token, with clear lifecycle and cleanup rules.

Distinguish:

| Mechanism | Tracks | Appropriate when |
| --- | --- | --- |
| Control-flow pointcut | Join points below an active root | Synchronous calls/tasks within an observable execution path |
| Thread-local state | Data bound to a thread | Context needed on the current thread; must handle pools/reuse |
| Context propagation | Context transferred across tasks/threads | Async tasks needing correlation preserved |
| Distributed tracing | Span/trace relationships across processes | Tracking distributed flows over networks and services |

Different AOP technologies may extend or interpret flow scopes in their own models. **Do not assume an operator named `cflow` automatically crosses threads or processes.** Assume that capability only when the specific tool's documentation and tests confirm it.

`ThreadLocal` must also be cleared or restored at proper boundaries, especially with thread pools reusing threads. Otherwise, subsequent unrelated calls may be wrongly selected.

## 10. Limitations by AOP technology

### 10.1. Not every pointcut engine supports `cflow`

Some engines support only signature matching, annotations, or proxy-based invocations. Others support dynamic pointcut conditions without `cflow` or `cflowbelow` syntax. A bytecode weaving engine may offer a richer pointcut language, yet you must still verify actual join-point coverage.

A minimal capability check:

1. Does the tool have dynamic flow operators or only static metadata?
2. Does the operator support the required root join point kind (call/execution)?
3. Does it clarify **inclusion vs. exclusion of the root**?
4. Does weaving scope cover all methods/classes needing observation?
5. Are there limits from classloaders, modules, proxies, self-invocations, `private`, or `final`?
6. Does it preserve semantics across exceptions, recursion, thread switches, and nested pointcuts?
7. How are runtime conditions evaluated and what is the estimated cost?

### 10.2. Method call differs from method execution

Some AOP models distinguish:

- **Call join point:** where caller code issues the call to a method.
- **Execution join point:** where the method body executes on the callee side.

The point chosen as root `P` determines where the cflow boundary begins and ends. Choosing a call join point may place certain surrounding locations in a different scope than an execution join point. Choose the root kind matching your observation intent and do not arbitrarily treat the two as equivalent.

### 10.3. Proxies and self-invocation

Proxies typically observe only calls **passing through the proxy**. A call `this.reserve()` inside the target can bypass the proxy, preventing it from creating a proxy-level join point even though it occurs on the Java call stack. When deep observation is needed, verify tool capabilities and real call paths; do not let “cflow seems right” hide interception limits.

In the runnable example, `Core` intentionally calls `calls.reserve()` and `calls.audit()` via the proxy so nested points are visible. That is an illustrative technique, not a design requirement for every codebase.

### 10.4. Runtime overhead

A static-metadata pointcut can often be decided ahead of time. A dynamic control-flow pointcut generally needs to know “is root `P` currently active?”, leading to state maintenance, checks at join points, or extra work upon entering/exiting selected regions.

Actual cost depends on the engine, join point count, implementation approach, and call frequency. Do not assert that `cflow` always carries a fixed high cost; instead, measure actual overhead under representative load, constrain target selector `Q`, and avoid unnecessary broad negations/conditions.

### 10.5. Do not obscure business contracts

If an operation is permitted only during checkout due to a **business invariant**, consider expressing that invariant in the API and business logic. Control-flow pointcuts are better suited for **context-dependent cross-cutting policies** like auditing/metrics/tracing rather than turning advice presence into the sole safeguard for domain data when boundaries might be bypassed.

## 11. Designing a maintainable control-flow pointcut

A practical workflow:

1. **Define the policy:** what logs, metrics, or observations are needed? Write one sentence stating context, e.g., “audit inventory operations only within synchronous checkout processing”.
2. **Choose root `P`:** the join point clearly representing “checkout starts”; distinguish call/execution and overloads, avoiding overly broad name matches.
3. **Choose target `Q`:** which methods or join points inside the flow need advice? `Q` prevents attaching advice to every point below the root.
4. **Decide `cflow` vs. `cflowbelow`:** should the root join point itself be included in the selected set?
5. **List matching and non-matching paths:** single-level nesting, multi-level nesting, standalone calls, recursion, thrown errors, `this` self-calls, async work.
6. **Verify tool capabilities:** contextual pointcuts, weaving, proxies, runtime binding, visibility, and modules/classloaders.
7. **Measure side effects:** does advice change outcomes, execution counts, exceptions, latency, or log volume?
8. **Test along real execution paths:** test the same `reserve` method when called from checkout vs. called independently; verify cleanup after errors.

Example test table for `Q AND cflowbelow(P)` with `P=checkout`, `Q=reserve`:

| Scenario | Expectation |
| --- | --- |
| `checkout → reserve` on an observable call path | Matches |
| `checkout → helper → reserve` multi-level | Matches |
| `reserve` called independently | Does not match |
| `reserve` called after checkout returns | Does not match |
| `checkout` is the root but does not match `reserve` | Does not match `Q` |
| `checkout` throws error, then `reserve` called independently | Does not match; cleanup must be correct |
| Recursive checkout | Clarify relationship with outer root |
| `checkout` spawns a task on another thread | Tool-model dependent; do not assume same cflow |
| `this.reserve()` bypasses proxy | Do not expect proxy to emit join point for reserve |

### When a flow has multiple roots

If two `checkout()` calls are nested, `cflow(checkout)` can be true because **at least one root** is active. If a policy requires associating events strictly with *one* specific checkout instance, booleans/depths cannot distinguish root identities. You then need a context token or stack of **task identifiers**, along with safe propagation/restoration rules.

This is the difference between checking **“inside a checkout?”** and **“inside checkout with ID X?”**. The second requires context binding or extra policy beyond pure cflow operators.

## 12. Common misconceptions

- **Thinking cflow selects methods by name:** it selects based on dynamic flow state; it usually must be paired with a target pointcut by name/signature.
- **Confusing `cflow` with `cflowbelow`:** the first includes the root point; the second selects points below the root.
- **Thinking `cflowbelow` selects only direct children:** it can select points many levels deep on the stack.
- **Treating `cflowbelow(P)` as `NOT P`:** recursion/nesting shows this is false.
- **Reading source call graphs and inferring runtime cflow:** call possibility does not prove that call is currently active.
- **Setting boolean flags without restoring on error:** state leaks to subsequent calls, especially dangerous on thread pools.
- **Ignoring self-invocation or direct call paths:** proxies do not observe every call on a target.
- **Assuming an async task stays on the original stack:** explicit context propagation is required to track across threads.
- **Using `NOT cflow(P)` too broadly:** can apply advice across the whole system unintentionally.
- **Believing all tools share identical cflow syntax:** pointcut models, join point kinds, and weaving mechanisms vary.
- **Placing critical business rules solely in contextual advice:** obscures domain rules and risks bypass on uninstrumented paths.

## 13. Self-check questions

**Q1.** `reserve()` is called directly and also called from `checkout()`. Can a pointcut based solely on the `reserve()` signature distinguish the two situations?  
**Answer:** No. The signature is identical; you need a control-flow context condition or equivalent runtime context.

**Q2.** Pointcut `P` selects `checkout()`. Does this root point itself belong to `cflow(P)` and `cflowbelow(P)`?  
**Answer:** It belongs to `cflow(P)`, but not `cflowbelow(P)` with respect to *that same root activation*. If another `checkout` is nested beneath an outer root, it can belong to `cflowbelow(P)` via the outer root.

**Q3.** Does an `audit()` called three levels deep under checkout belong to `cflowbelow(P)`?  
**Answer:** Possibly yes, if it is a tool-observable join point and the root flow is still active; “below” is not limited to one level.

**Q4.** Checkout creates a `CompletableFuture` and returns, while `reserve()` runs later on another thread. Can we assume `cflow(checkout)` holds at `reserve()`?  
**Answer:** No. The dynamic call stack may already have ended or reside on a different thread; check tool contracts and context-propagation mechanisms if task correlation is needed.

**Q5.** Why are `finally` and a depth counter needed in the example?  
**Answer:** `finally` guarantees state restoration on error paths; the depth counter preserves nested root scopes that a simple boolean would corrupt.

## 14. Summary

**Control-flow pointcuts** select join points based on **active runtime calling context** rather than solely on signatures or declaration locations. Conceptually, `cflow(P)` includes the root matching `P` and points in its execution flow; `cflowbelow(P)` selects points strictly beneath the root. In practice, combine them with target selection conditions, choose the right root join point kind, preserve state across exceptions/recursion, and understand the limits of proxies, weaving, threads, and async tasks. Testing both in-flow and out-of-flow paths is essential to prove advice applies as intended.
