# Distinguishing the Entry Point from Points Below the Call Flow in AOP

When designing **Aspect-Oriented Programming (AOP)** around **dynamic control flow**, sometimes we do not merely want to select a join point by method name or signature, but also want to know: **does the join point currently occurring lie inside processing started by another join point?**

An important confusion is equating the **entry point** with **the points occurring below it**. Two selection styles are commonly expressed by the concepts:

- **`cflow(P)` – control flow of P:** selects a join point matching P that acts as the start of the flow **and** the join points occurring dynamically inside that processing.
- **`cflowbelow(P)` – control flow below P:** selects join points occurring **below** an active match of P, rather than the P occurrence itself that created that scope.

In the simple case with only **one outermost P**, `cflow(P)` includes P and dynamic descendants; `cflowbelow(P)` includes descendants while excluding the outermost P. However, **if another P is called nested/recursively underneath the outer P**, that inner P itself can still be selected by `cflowbelow(P)`: it **lies below the outer P occurrence**, even though it also matches P. Therefore, one should not describe `cflowbelow(P)` as "excluding every join point matching P" in all situations.

These are **general AOP concepts** regarding control-flow scope. The syntactic names above are common in pointcut languages capable of control-flow selection; **not every AOP proxy/interceptor automatically supports the same syntax or set of join points**. This article analyzes the semantics, usage, nested/recursive cases, static–dynamic differences, async handling, and provides a **standalone Java 17** example to visualize the scopes.

## 1. Selecting the Entry Point and Points Below

In AOP, a **join point** is an interception event supported by the model; a **pointcut** selects join points and **advice** runs at selected points if the weaving/interception mechanism actually covers the call path. With a dynamic control-flow pointcut, we must distinguish **the occurrence P that opens the scope** from occurrences **happening below P while P remains active**.

~~~text
Caller
  └─ P: Checkout.process()  ← root
       ├─ validate()         ← below P
       └─ reserve()          ← below P
Caller continues after P finishes → outside P's scope
~~~

The two core questions of this article: **at the occurrence P itself**, is the condition true, and **at an occurrence P nested inside another P**, why can the "below" relation be true? This depends on the *dynamic invocation tree*, not merely method names, source locations, or speculative business relationships.

**Important boundary:** P can be a method call or method execution depending on the tool, and those are not the same join point. In proxies, only paths passing through the proxy are observed; in bytecode weaving, classes/call sites must actually be woven. The following sections use occurrence sets and recursive examples to delineate root vs. descendant precisely.

## 2. Mental Formula: Including the Root vs. Excluding the Root of the Same Scope

Suppose there is an occurrence of join point **p** matching P.

~~~text
                p = start of control flow P
                |
                +--> j1
                |     |
                |     +--> j2
                |
                +--> j3
~~~

Modeling a **control-flow instance** starting at p:

~~~text
cflow_started_at(p)      = {p, j1, j2, j3}
cflowbelow_started_at(p) = {j1, j2, j3}
~~~

This is **set notation to explain meaning**, not the syntax of a specific AOP language. It considers only **one** specific p. When P has multiple occurrences, we must consider the **union of active scopes**.

A runtime criterion:

- `cflow(P)` is true at j if **there exists at least one** join point p matching P such that j is p itself **or** lies below p in dynamic control flow.
- `cflowbelow(P)` is true at j if **there exists at least one** join point p matching P such that j lies **below** p (j is not that p itself).

The subtlety lies in the phrase **"there exists at least one."** A j can itself be the entry point of an inner P scope while simultaneously being a child point of an outer P.

### 2.1 Nested Example

~~~text
P_outer()                      <-- matches P, starts outer flow
  |
  +--> helper()                <-- below P_outer
  |
  +--> P_inner()               <-- also matches P
         |
         +--> nestedWork()     <-- below both P_outer and P_inner
~~~

At `P_outer`: `cflow(P)` holds; `cflowbelow(P)` does not hold when it is the outermost root.

At `P_inner`: `cflow(P)` **and** `cflowbelow(P)` hold, because `P_inner` lies **below P_outer**. One cannot say "every execution of a method matching P is excluded by `cflowbelow(P)`."

At `nestedWork`: both conditions are true.

### 2.2 Distinguishing a Point (Join Point) from a Piece of Code

A method can be called many times. `P_outer` and `P_inner` in the diagram can be the same **recursive method `process()`**, yet they are **two runtime join point occurrences**. They play different root roles depending on the dynamic stack at that moment.

A fixed lookup table by **method name** cannot replace examining **occurrences and active flows**.

## 3. Why Is This Dynamic Control Flow Rather Than Lexical Scope?

Consider the illustrative code:

~~~java
void start() {
    helper();
}

void helper() {
    perform();
}
~~~

This is only a Java snippet, not a standalone program. When `helper()` is actually called from `start()`, the execution of `perform()` lies below start, if P selects execution of `start()`.

However, the same `helper()` can be called from another path:

~~~java
void unrelated() {
    helper();
}
~~~

When calling `unrelated()` directly **without going through start**, `helper()` and `perform()` **are not in cflow(P)**, even though it is **the same source code** and the same method signature.

**Conclusion:** a control-flow pointcut does not just inspect which class/package a method is in or whether it is written inside another method. It examines the **execution path that occurred**, rather than looking solely at source structure.

### 3.1 Compared to Static Code Scope Selection

| Selection type | Basis | Changes with runtime caller? |
| --- | --- | --- |
| Signature/metadata matching | Method name, owner type, annotation, modifier | Usually carries a fixed structural part |
| Lexical scope | Where join point is defined in type/code block | Fundamentally based on source/bytecode structure |
| Dynamic control flow | Whether some P is active on the execution path | Yes |
| Runtime argument/target tests | Arguments and object of the current occurrence | Possibly |
| Proxy boundary | Whether caller actually invokes through instrumented proxy | Possibly |

An expression P can be a **structural pointcut**, while the `cflow(P)` part adds a **dynamic condition**: whether the current join point lies within the execution scope initiated by P.

### 3.2 Static Call Graph Is Not Enough

A static call graph only says `start()` **may** call `perform()`. If an `if` branch is not entered, or the method does not actually run, there will be **no corresponding occurrence** for advice to apply to. A dynamic pointcut does not generate events for methods that never ran.

An indirect call through an interface, synchronous callback, or polymorphic dispatch can still lie in cflow if the actual call occurs **below an active root** and the AOP model observes that join point.

## 4. Distinguishing Method-Call and Method-Execution at the Entry Point

In models having both **method call join points** and **method execution join points**, a single source call can correspond to different points:

~~~text
Caller.method()
    |
    | method-call join point at call site
    v
Target.operation()
    | method-execution join point at target body
    v
  business implementation
~~~

If P selects **call** of `operation()`, the root scope starts at the **call join point**. If P selects **execution** of `operation()`, the root starts at the **execution join point**.

The two scopes often overlap in a normal synchronous call, yet **must not be assumed identical** in all situations:
- A call may go through different dispatch or throw an error before target execution.
- A method-execution may occur from a call site not selected by the model/tool.
- Proxy interception typically observes **calls across the proxy boundary**, not every method execution on all paths.
- Dynamic bytecode weaving may have different join point capabilities than a manual wrapper.

**Specify explicitly which join point kind P selects.** Saying "cflow of function `checkout`" without specifying call or execution can cause tests to misunderstand the root boundary itself.

### 4.1 If P Selects Multiple Methods

For example, P selects `execute` and `retry`. When `retry` runs inside `execute`, an occurrence matching P can lie below another P occurrence. Then **the `retry` occurrence itself** can match `cflowbelow(P)`.

If you want to "exclude only the outermost starting root," you must explicitly define **outermost root** per the problem's contract; do not assume `cflowbelow(P)` excludes every occurrence matching P.

## 5. Complete Java 17 Example: Root, Descendants, and Recursive Root

The following program uses pure Java 17, **without a weaver**. It uses a `ThreadLocal<Integer>` as a counter of P roots **currently active on the current thread**, incrementing when starting a root and decrementing/restoring in `finally`.

We simulate two groups of points:
- **Root event**: execution occurrence of `root(...)`, assumed to match P. At the root, `cflow(P)=true`. `cflowbelow(P)` is true only if there is already an **outer** P root.
- **Other event**: execution occurrence of `leaf(...)`, not matching P. If at least one root is active, both `cflow(P)` and `cflowbelow(P)` are true.

The program also uses a single-thread executor to illustrate that **the caller's `ThreadLocal` does not automatically transfer to another worker thread**. In the sense of a **dynamic call stack**, a task queued to a worker also **is no longer automatically a descendant of the same call stack** just because it was scheduled while the root was active.

Save the whole file as `ControlFlowEntryDemo.java`:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ControlFlowEntryDemo {
    // Number of executions matching P currently enclosing the call path on this thread.
    private static final ThreadLocal<Integer> ROOT_DEPTH =
            ThreadLocal.withInitial(() -> 0);

    static String inspect(String name, boolean isRootP) {
        int depth = ROOT_DEPTH.get();

        boolean inCflow = depth > 0;
        boolean inCflowBelow =
                isRootP ? depth > 1 : depth > 0;

        return name
                + " depth=" + depth
                + " cflow=" + inCflow
                + " cflowbelow=" + inCflowBelow;
    }

    static void leaf(String name) {
        System.out.println(inspect("leaf:" + name, false));
    }

    static void root(
            String name,
            boolean callNestedRoot,
            ExecutorService executor)
            throws Exception {
        int previous = ROOT_DEPTH.get();
        ROOT_DEPTH.set(previous + 1);

        try {
            // This is the simulated root execution occurrence.
            System.out.println(inspect("root:" + name, true));
            leaf(name + "-a");

            if (callNestedRoot) {
                root("inner", false, executor);
            }

            if ("outer".equals(name)) {
                // Another worker does not have the caller's ROOT_DEPTH.
                Future<String> async = executor.submit(
                        () -> inspect("async-worker", false));
                System.out.println(async.get());
            }

            leaf(name + "-b");
        } finally {
            // Close scope cleanly: do not corrupt an outer root.
            if (previous == 0) {
                ROOT_DEPTH.remove();
            } else {
                ROOT_DEPTH.set(previous);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(inspect("outside-before", false));

        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            root("outer", true, executor);
        } finally {
            executor.shutdown();
        }

        System.out.println(inspect("outside-after", false));
    }
}
~~~

Compile/run with JDK 17+:

~~~bash
javac ControlFlowEntryDemo.java
java ControlFlowEntryDemo
~~~

Expected stdout with deterministic order:

~~~text
outside-before depth=0 cflow=false cflowbelow=false
root:outer depth=1 cflow=true cflowbelow=false
leaf:outer-a depth=1 cflow=true cflowbelow=true
root:inner depth=2 cflow=true cflowbelow=true
leaf:inner-a depth=2 cflow=true cflowbelow=true
leaf:inner-b depth=2 cflow=true cflowbelow=true
async-worker depth=0 cflow=false cflowbelow=false
leaf:outer-b depth=1 cflow=true cflowbelow=true
outside-after depth=0 cflow=false cflowbelow=false
~~~

### 5.1 Why Is `root:outer` Not in `below`?

At the first root, `ROOT_DEPTH=1`. The `root:outer` occurrence itself is **the starting point of the scope under consideration**, with no other P above it on the stack. `cflow(P)` is true because it includes the root; `cflowbelow(P)` is false because there is not yet an **upper P root**.

### 5.2 Why Is `leaf:outer-a` Below P?

`leaf` is not root P; however, when it is called, the outer root is still active (`depth=1`). It is a **dynamic descendant**, so both `cflow(P)` and `cflowbelow(P)` are true.

### 5.3 Why Is `root:inner` Still `cflowbelow(P)`?

This is the most important scenario. When `root("inner")` is called inside `root("outer")`, **two occurrences of P are nested** and `depth=2`. `root:inner`:
- Is a **new** P itself, so it starts its own `cflow(P)` scope.
- Simultaneously **lies below the outer P**, so it matches `cflowbelow(P)` when viewing the relation with the outer P.

Hence: `cflowbelow(P)` does not mean "every method that also matches P is unselected." It means "below **some active occurrence of P**"; the same join point can be an inner root and a descendant of an outer root.

### 5.4 Why Is `async-worker` Not Below P?

`executor.submit(...)` takes place while `root:outer` is still active **on the caller thread**, but the callable runs **on another thread pool worker**. The caller's `ThreadLocal` does not automatically transfer to the worker, and the worker's **dynamic call stack** does not contain the caller's execution occurrence P.

This **does not prevent** us from intentionally passing a `traceId` or logical operation context to the task. However, **propagating a logical trace** and **actually being a descendant on the dynamic call stack** are two different concepts. Do not assume `cflow(P)` automatically applies across every executor task unless the model defines how scope extends across async boundaries.

### 5.5 Why Is There a `finally` Block?

The root scope must terminate when the root execution returns **or throws an exception**. `finally` ensures:
- Decrementing the depth when a nested root ends.
- Restoring the outer root depth if one remains.
- Calling `remove()` when no active root remains, preventing ThreadLocal from lingering on a thread pool longer than necessary.

**Limitation:** this is a **hand-built control-flow tracking model**, not a full implementation of all `cflow/cflowbelow` pointcuts. A weaving system may track more complex occurrences, bindings, and join point kinds; here `isRootP` is passed explicitly to illustrate the condition.

## 6. Distinguishing cflow and cflowbelow Using Conceptual Pointcut Expressions

Suppose P selects the execution of an entrypoint:

~~~text
P = execution of Checkout.process(..)

Select cflow(P):
    entrypoint execution itself
    AND every observable join point dynamically inside it

Select cflowbelow(P):
    join points dynamically underneath an active P
    excluding the particular P occurrence that starts that scope
~~~

This is **expressive pseudocode**, not shared syntax across all AOP engines. For the same call sequence:

~~~text
Checkout.process()     <-- cflow yes, cflowbelow no (if outer root)
  Inventory.check()    <-- cflow yes, cflowbelow yes
  Checkout.process()   <-- cflow yes, cflowbelow yes (nested P below outer P)
~~~

### 6.1 When to Use `cflow(P)`

Choose `cflow(P)` when the concern **needs to apply both at the root itself and at join points below it**, within the model's capabilities. For example:
- Creating an observation scope that includes the entrypoint.
- Applying a logging/metrics policy to every join point belonging to the logical operation initiated at P.
- Classifying events inside an operation started at root P.

However, when advice is applied **at P** and calls a helper that is also in the pointcut, consider **instrumentation recursion** and observation cost. Merely choosing `cflow(P)` is not sufficient for security: a direct call outside P's scope can still exist.

### 6.2 When to Use `cflowbelow(P)`

Choose `cflowbelow(P)` when the concern **only makes sense for child operations after an entrypoint has started**, for example:
- Measuring the count of internal method executions underneath a use case, without counting that entrypoint execution itself as an "internal call."
- Applying diagnostic logging only to steps inside a larger operation.
- Separating root latency from child component latency.

**Ask about nested P:** if P can call itself or multiple P occurrences appear in one flow, an inner P can be counted as a point below. If the requirement is to exclude all inner P by signature, you must **add an appropriate exclude condition** or design a dedicated guard/outermost matcher per the contract; do not redefine `cflowbelow(P)`.

## 7. Control Flow and Pointcut Binding

Some AOP models allow P to **bind values** from the initiating join point for downstream advice to use, such as a request ID or validated parameter.

Pseudocode:

~~~text
P(requestId) = execution of Checkout.process(requestId)

for join points in cflow(P(requestId)):
    emit safeEvent(operation, requestId)
~~~

Questions to settle:
1. **Which root occurrence** does the value come from when there are multiple nested P's?
2. Use the nearest root's value, the outermost root's value, or a collection of contexts?
3. If multiple roots match, how does the platform handle binding?
4. Is the value permitted to carry to other advice with respect to security and retention?
5. For mutable parameters, is a snapshot needed so it does not change after the root starts?
6. When the root ends, is the binding properly cleaned up?

**Do not invent** a universal binding rule: a specific AOP language will have its own semantics for `cflow`, parameters, and precedence when multiple pointcuts match.

### 7.1 Nearest Root and Outermost Root Differ

~~~text
P(tenant A)
  helper()
  P(tenant B)
    charge()
~~~

Advice at `charge()` can lie under **both** P occurrences. If there is only one `currentTenant` field, you must specify whether it holds tenant A or B, and how actual permissions must be verified.

A **stack of scoped contexts** can suit custom instrumentation, but security cannot rely solely on a tenant string bound from an untrusted method. For authorization, the authenticated source and principal must be handled independently.

## 8. Common Applications

### 8.1 Tracing: Root Span and Child Spans

In tracing an operation:
- **Root span** is typically created at the entrypoint.
- **Child spans** are created for internal steps.
- A point **below the root** can be a reasonable place to create a child span, avoiding creating an extra root-level span on the same entrypoint.

Crucially: tracing a logical operation **can extend across async and remote boundaries**, whereas dynamic call-stack `cflow` in the strict sense may not. Do not equate parent/child span structure with actual stack frames of a single thread.

### 8.2 Auditing a Use Case

An operation may emit events:
- START at entrypoint.
- ACTION for critical steps below.
- SUCCESS/ERROR when the root finishes.

If auditing requires recording denied requests right at the entrypoint, using only `cflowbelow(P)` can **miss the root itself** and rejections occurring before any child activity. Recording must be designed at the proper boundary, with a safe event schema.

### 8.3 Performance Profiling

If measuring `cflow(P)` and recording metrics for every method, you may **count both the root and child methods**. The sum of method durations can exceed request wall-clock time due to nesting; do not blindly sum them as request latency.

If you want only internal method counts, `cflowbelow(P)` can help exclude the outermost root when there is no nested P. If P is recursive, decide whether nested roots count as internal methods.

### 8.4 Validation and Authorization

A validation policy may only need to apply at the entrypoint. An authorization policy may need to apply to independent child operations as well, even when called outside flow P. Using `cflow(P)` as the **sole condition** for authorization often risks leaking call paths that do not start from P.

Define **mandatory invariants** first, then use dynamic pointcuts to optimize observability or select related activities.

## 9. Semantics with Before, After, Around, and Exceptions

### 9.1 Before Advice

If before advice selects `cflow(P)`, it can run at the root P occurrence as well as other join points in the control flow, depending on combined pointcuts.

If it selects `cflowbelow(P)`, it can run only at points below an active P. With nested P, an inner P occurrence can also be selected.

### 9.2 After-Returning, After-Throwing, and Finally

An **after-returning** advice does not run at a join point ending in an exception, even if that join point is in `cflow(P)`. **After-throwing** applies only when a join point ends by throwing a matching exception; **finally-like advice** serves cleanup for the scope it entered.

Therefore, "not seeing after" does not prove `cflowbelow(P)` is false. The join point may have matched, while the **control path** went through an exception.

### 9.3 Around Advice Can Short-Circuit

An around advice at root P may **not invoke the continuation**:
- Target/root body does not run.
- Expected child join points do not occur.
- Advice selecting points below has no opportunity to execute.

This is not a bug in `cflowbelow(P)` selection, rather **actual control flow never passed through them**.

If an around advice at the root invokes the continuation multiple times (as some models allow), multiple sets of child join points can appear across attempts. Metrics counting child points must distinguish **request**, **attempt**, and **execution**.

### 9.4 Cleanup When the Root Throws an Error

A self-implemented root tracking mechanism using a stack/depth needs cleanup in `finally`. Otherwise, an exception can leave a `P active` marker on a thread pool; subsequent unrelated invocations are falsely treated as inside `cflow(P)`.

If using built-in weaving facilities, verify the lifecycle of control-flow state per the contract. If writing a custom wrapper/handler, testing exception paths and nested restoration is mandatory.

## 10. Recursion, Nested Roots, and Multiple Simultaneous P's

### 10.1 Recursive Root

~~~text
P(n=2)
  |
  +--> P(n=1)
         |
         +--> P(n=0)
~~~

Upon entering the outermost `P(n=2)`: there is no ancestor P, so `cflowbelow(P)` is false at this occurrence.

Upon entering `P(n=1)`: there is an outer P, so `cflowbelow(P)` is true **at the `P(n=1)` occurrence itself**.

Upon entering `P(n=0)`: similarly, because it lies below two P occurrences.

A self-written **boolean `inP`** can indicate whether P is active, but is insufficient if the problem requires distinguishing **depth / nearest root / outermost root**. A depth counter or context stack may be better.

### 10.2 Two Independent P Invocations Over Time

~~~text
P request A enters -> leaves
P request B enters -> leaves
~~~

Once request A has left, A's `cflow(P)` does not continue applying to request B. There is no "permanent P zone" just because the method ran once.

### 10.3 Two Independent Threads

~~~text
Thread T1: P(A) -> child(A)
Thread T2: independentTask(B)
~~~

T2's dynamic call stack does not automatically contain T1's P(A). Do not use a `static boolean inP` field to track cflow process-wide: it can falsely mark T2 and cause races. An AOP mechanism with cflow state must protect **execution scope**; ThreadLocal depth is just a simple illustration for synchronous per-thread stacks.

### 10.4 If P Matches Multiple Different Join Points

A single P can select multiple entrypoints, e.g., `checkout` and `refund`. When `checkout` calls `refund`, `refund` is a **second root** inside the first root. The condition `cflowbelow(P)` at `refund` can be true because `checkout` (matching P) is outside it.

If the requirement is to apply only when a **specific kind** of root calls the child, retain specific root selection info, combine additional pointcuts on the operation, or use a clear policy scope.

## 11. Async, Executors, and Logical Control Flow

A call can spawn an async task:

~~~text
Thread T1:
  P() --------------------- returns
    |
    +-- executor.submit(task)

Thread T2:
  task.run() ---------------------------- completes
~~~

If P is a **method execution** on T1, P can finish before the task on T2 even runs. The task is not on P's dynamic call stack in the traditional sense, even though it originated **business-wise** from P.

Hence distinguish:
- **Dynamic call-flow scope:** relationship within an active call/execution, such as `cflow(P)`.
- **Logical operation context:** trace/correlation/cancellation context that can be intentionally propagated across async tasks or the network.
- **Causal relationship:** the task was scheduled due to P, without necessarily still being on P's runtime stack.

**Do not treat trace ID propagation as a way to "make cflow become true"** unless a specific mechanism has such extended semantics. An AOP pointcut for dynamic cflow and a distributed tracing context serve two different purposes.

### 11.1 If Context Must Be Passed Across Tasks

Conceptual approach:
1. Capture a **minimal, permitted** snapshot at the submission boundary.
2. Wrap the task to activate the snapshot during worker execution.
3. Restore/remove context in `finally`, even on error.
4. Track completion, cancellation, and timeout.
5. Do not use a trace ID as proof of authorization.
6. Do not carry mutable request objects or thread-bound transaction resources arbitrarily across an executor.

This is **logical context propagation** design; it should not be described as AOP `cflowbelow` magically appearing on another thread.

### 11.2 Synchronous Callbacks Differ from Async Callbacks

A callback invoked directly on the **same call stack** while P is still active can lie in P's control flow. A callback placed on a queue to run later on another worker may not lie on that stack. The same callback implementation does not decide membership; **timing and execution path** decide.

## 12. Limitations When Using Proxy-Based AOP

Proxy-based AOP typically intercepts calls that actually pass **through the proxy**. In a delegation model:

~~~text
Client -> Proxy.root() -> Target.root()
                              |
                              +--> this.child()
~~~

The `this.child()` call on the target can **bypass the proxy**. If child is not instrumented at another join point, advice attached to child via the proxy does not run; even though child is dynamically executing inside the business root, the proxy system may **fail to produce an advice-visible join point at child**.

Therefore separate two conditions:
1. **Control-flow semantics:** does child actually occur inside an active root P?
2. **Observability of the AOP model:** is child a join point that this weaving/proxy mechanism can intercept?

If a system only provides proxy interceptors for entrypoints, it may not support `cflow/cflowbelow` pointcuts with the same granularity as a method-execution weaver. Do not infer from conceptual syntax that all private/static/constructor calls are selected.

### 12.1 Call and Execution Under the Same Root

In a call pointcut, caller-side context and the `this` object can differ from the target. In an instance method execution join point, `this` usually relates to the object executing the method. Do not use `this`, `target`, or `args` names from an InvocationHandler to claim equivalence with all cflow pointcuts.

### 12.2 Instrumentation of Advice Helpers

Advice may call a helper that also belongs to the set of join points in cflow P. If the helper point is instrumented:
- Advice invocation count can grow unexpectedly.
- A logger can recursively trigger logging advice.
- Tracing/metrics can generate extra events just from writing logs.

Use narrow pointcuts and permitted exclusions for helpers/infrastructure; at the same time, do not skip mandatory security policies just to reduce cost.

## 13. Performance and Runtime Cost of Control-Flow Selection

A pointcut selecting only method signatures can be largely resolved at compile/weaving time; a **dynamic cflow** condition must inspect runtime state to know whether the root is still active.

Depending on the tool, it may use:
- Per-thread/per-flow counters.
- Stack contexts.
- Runtime tests at candidate join points.
- Instrumentation at entry and exit of P.
- Another equivalent mechanism.

**Do not assume a specific algorithm or cost for all weavers.** In principle, however, checking cflow can add overhead at both the root and evaluated join points, especially if P/pointcuts select too broadly.

### 13.1 Reducing Cost Through Clear Selection

- Choose P as a **meaningful entrypoint**, not every method.
- Evaluate cflow only at **candidate join points** that need observation.
- Avoid deep logging advice across entire foundation libraries.
- Distinguish root metrics from child metrics rather than emitting events for every tiny helper.
- Do not capture raw arguments/return values just to determine flow.
- Measure real cost on realistic workloads, including recursion and exception paths.

### 13.2 Do Not Abuse Global Markers

A shared flag like `static boolean inCheckout` can:
- Be overwritten by another request.
- Turn on falsely on another thread.
- Fail to revert to false if an error occurs.
- Fail to represent nested roots.
- Confuse P A with P B.

Thread-local depth/stack for synchronous flow is a safer model than a global flag in many situations, yet still requires cleanup and does not automatically solve async.

## 14. Scenario Matrix to Test

| Scenario | `cflow(P)` | `cflowbelow(P)` | Point to confirm |
| --- | --- | --- | --- |
| Outermost root P just started | Yes | No | No ancestor P |
| Direct child method of P | Yes | Yes | Child actually runs inside P |
| Multi-level child method | Yes | Yes | P still active |
| Nested/recursive P under another P | Yes | Yes | Inner P is below outer P |
| Child method inside inner P | Yes | Yes | One or more ancestor roots |
| Sibling method after P returns | No | No | Root has finished |
| Same child method called outside P | No | No | Static signature is not enough |
| P ends with an exception | No at subsequent points | No | Proper scope cleanup |
| P short-circuits before calling child | Possibly yes at P | No child occurrence | Do not generate events for unexecuted code |
| Synchronous callback under P | Possibly yes | Possibly yes | Needs instrumented join point |
| Async task on another worker | Not automatic | Not automatic | Dynamic stack differs from logical context |
| P on T1, independent work on T2 | No on T2 | No on T2 | Do not use global flag |
| Direct call bypassing proxy | Depends on supported join points | Depends | Proxy does not see all executions |
| Instrumented helper inside P | Possibly yes | Possibly yes | Watch out for reentrancy/overhead |

**The table describes semantics at observable join points** in a model supporting control-flow selection. Do not conclude that every AOP tool instruments all of those scenarios.

## 15. Diagnostic Method When Advice Selects Wrongly

When root/child calls do not trigger as expected:

1. **Check P:** does it select call or execution? Are signature and overload right?
2. **Check root occurrence:** is this the outermost P or a nested P?
3. **Check execution path:** did child actually occur while P was active?
4. **Check instrumentation capability:** can the current model intercept child's join point?
5. **Distinguish cflow/cflowbelow:** is advice expected at the root or only at points below the root?
6. **Check precedence:** did an outer around advice short-circuit or skip proceed?
7. **Check exceptions:** was after-returning skipped due to an error path?
8. **Check concurrency:** which thread is the flow on? Is a global flag misused?
9. **Check async:** did execution hop to another worker? Are logical traces being confused with cflow?
10. **Check logging:** did advice run while a sink/sampling dropped the event?
11. **Check root cleanup:** did an exception leave a stale active marker for the next request?
12. **Test nested roots:** is inner P properly treated as below outer P?

A safe debugging approach is to log a **minimal event schema**, for example:

~~~text
joinPoint=Checkout.process
matchesP=true
activeRootDepth=1
insideCflow=true
belowActiveRoot=false
~~~

Do not arbitrarily log tokens, passwords, full args, target objects, or raw exception messages. Especially when root/child operate across multiple tenants, debugging must not leak another request's data.

## 16. Common Misconceptions

1. **"`cflow(P)` is only P."** False: it also includes points occurring within the control flow initiated by P.
2. **"`cflowbelow(P)` always excludes every occurrence matching P."** False when P is nested under another P.
3. **"`cflowbelow(P)` and `cflow(P)` are always synonymous."** The outermost root distinguishes the two conditions.
4. **"A method in the same package is below P."** No: dynamic scope is not lexical scope.
5. **"A static call graph edge A→B means B is always in cflow(A)."** No: only when the call path actually executes.
6. **"Root P ran earlier so later calls stay inside P forever."** No: scope ends when the P occurrence exits.
7. **"Two different threads sharing a `static boolean` safely simulate cflow."** No: prone to cross-request races.
8. **"A task submitted in P is automatically in cflow(P) when it runs later."** Not automatically on another worker.
9. **"Propagating trace ID via ThreadLocal makes `cflow` true automatically."** Trace context and dynamic call stack are different.
10. **"A pointcut on a proxy sees all self-invocations."** Not in every proxy model.
11. **"When child is not instrumented, cflowbelow must be false."** Must distinguish actual scope from join point observation opportunity.
12. **"Seeing no after-returning log means the pointcut did not match."** The target may have thrown an error.
13. **"An around that does not proceed still creates hypothetical child points."** No: there are no child occurrences if that part did not execute.
14. **"Counting every method in cflow always equals business call count."** There are helpers, nested roots, retries, and callbacks.
15. **"Adding up all child durations yields root wall-clock time."** Double counting can occur due to nesting.
16. **"A boolean depth suffices for nested roots."** Not if nesting depth or outermost binding is needed.
17. **"Having the same method name means the same join point occurrence."** Occurrences differ at runtime.
18. **"Every AOP framework/proxy has cflow with the same semantics."** Specific capabilities must be checked.
19. **"cflow can serve as the sole security barrier."** Entry paths outside the root can bypass it.
20. **"Because cflow is runtime, pointcut kind for P doesn't matter."** Call vs. execution still alters the root boundary.

## 17. Application Checklist

- [ ] Define root P using **one specific join point kind**.
- [ ] Choose `cflow(P)` if both the root and descendants must be included.
- [ ] Choose `cflowbelow(P)` if the target is points below an active P.
- [ ] Write tests for both the **outermost root** and an **inner P occurrence**.
- [ ] Specify whether nested/recursive roots count as "internal."
- [ ] Distinguish dynamic cflow from lexical scope and static call graph.
- [ ] Check whether advice short-circuits or retries the continuation.
- [ ] Test before, after-success, after-error, and finally according to exact semantics.
- [ ] If tracking depth manually, restore cleanly in `finally` and when nested.
- [ ] Do not use a single global mutable flag to represent P being active.
- [ ] Verify thread and executor boundaries; do not conflate logical trace with cflow.
- [ ] Check actual proxy/weaver coverage for child join points.
- [ ] Watch for pointcuts selecting advice helpers and causing recursion.
- [ ] Measure overhead when roots are long-lived or pointcuts cover too broadly.
- [ ] Minimize logged data and context bindings.
- [ ] Do not place mandatory security invariants solely on an easily bypassed call path.
- [ ] Use regression tests for synchronous, nested recursion, error, and async cases.

## 18. Self-Check Exercises

**Exercise 1.** P selects execution `checkout()`; `checkout()` is called and then `inventory()` inside it. Does `cflow(P)` select the outer checkout execution?

**Answer:** yes. It includes the starting point P and points below according to dynamic cflow semantics.

**Exercise 2.** At that outermost checkout occurrence itself, is `cflowbelow(P)` true if no other P is enclosing it?

**Answer:** no. That occurrence itself is the outermost starting point and does not lie below another P.

**Exercise 3.** `checkout()` recursively calls `checkout()`. Can the inner occurrence match `cflowbelow(P)`?

**Answer:** yes, because it lies below the outer P occurrence. Do not interpret `cflowbelow(P)` as excluding every root by signature.

**Exercise 4.** `inventory()` is also called from `profile()` when no checkout is on the stack. Does that invocation belong to `cflow(P)`?

**Answer:** not just because of matching method name; an active P must be on the relevant execution path.

**Exercise 5.** Checkout submits a task to an executor; the worker runs the task after checkout returns. Is the task by default in checkout's dynamic cflow?

**Answer:** no. Stack paths have separated; if logical context is needed, designed propagation is required, and it is not automatically synonymous with cflow.

**Exercise 6.** An around advice at the root rejects and does not invoke continuation; why does child advice not run?

**Answer:** because the child join points never occurred. A point that was not executed cannot be selected.

**Exercise 7.** Proxy-based AOP intercepts `Checkout.process`, and inside the target it calls `this.validate()`. Why might validate advice not run?

**Answer:** in a delegation model, self-invocation can bypass the proxy. Flow membership must be distinguished from child instrumentation capability.

**Exercise 8.** If you want to count only method executions below the root without counting the outermost root, which option fits when there is no nested P?

**Answer:** `cflowbelow(P)`, possibly combined with a selector for the group of methods to count to avoid unintended helpers.

**Exercise 9.** An exception terminates the root. Why must tracking depth be cleaned up in `finally`?

**Answer:** so as not to retain a false active P state for subsequent invocations, especially on thread pools.

**Exercise 10.** Why can an inner P be both "root" and "below"?

**Answer:** because root/below are **relations between occurrences**. Inner P opens its own scope while simultaneously being a descendant of outer P.

## 19. Conclusion

When applying **control-flow pointcuts** in AOP, you must determine **which point P begins a dynamic scope**, and then decide whether to select **the entry point itself** or **only join points occurring below it**.

- `cflow(P)` includes the root occurrence P and points within that control flow.
- `cflowbelow(P)` selects points lying below **some** active P, typically excluding the outermost root while **still able to select nested/recursive P**.
- Dynamic control flow differs from lexical scope, static call graphs, logical tracing context, and proxy-instrumented scope.
- Usable conditions also depend on actual call paths, nested roots, P's join point kind, exceptions, short-circuits, and async boundaries.
- Business problems require testing **root/child, nested P, outside flow, error, and async**, not just one successful branch.

**Remember:** "entry point" and "point below" are **relative roles of join point occurrences on the execution path**, not fixed labels on a method or class.
