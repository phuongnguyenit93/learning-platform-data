# `cflow` and `cflowbelow` Pointcuts in AspectJ: Understanding Dynamic Control Flow in AOP

## 1. Problem: Same Method, Different Calling Contexts

In Aspect-Oriented Programming (AOP), an ordinary pointcut can select join points by method name, declaring type, annotation, or operation kind. However, many cross-cutting policies depend not only on **which method is executing**, but also on **which control path brought the program to that method**.

For example, a method `store.write(...)` is called in two situations:

- Branch A: `processOrder() → reserve() → store.write()`.
- Branch B: `adminRepair() → store.write()`.

If you want to record specialized telemetry **only when the write occurs inside order processing**, a pointcut selecting only `execution(* Store.write(..))` is too broad. You need an additional condition: at the moment `write` runs, the control stack must still be inside the dynamic scope opened by `processOrder`.

AspectJ provides two related pointcut designators:

- **`cflow(P)`**: selects join points within the *dynamic control flow* of a join point matching `P`, **including the opening join point itself**.
- **`cflowbelow(P)`**: selects join points **below** a join point matching `P` in the dynamic control flow, **excluding that opening join point itself**.

`P` stands for a pointcut expression. This is a **pointcut determined by dynamic execution context**, not merely finding calls located textually in source code.

Visual example:

~~~text
main()
  |
  +-- processOrder()         <-- P = execution(processOrder)
  |     |
  |     +-- reserve()
  |     |     |
  |     |     +-- store.write()
  |     |
  |     +-- validate()
  |
  +-- adminRepair()
        |
        +-- store.write()
~~~

During an execution where `processOrder()` is active:

- `cflow(P)` is true at `processOrder()` **and** at join points inside the execution flow originating beneath it.
- `cflowbelow(P)` is true at `reserve()`, `store.write()`, `validate()`, and other join points beneath it, but **not true at the opening `processOrder()` itself**.
- `adminRepair()` and `store.write()` called by `adminRepair()` after `processOrder()` finishes do not belong to that flow.

**Note:** the diagram above shows only representative methods. The actual set of join points also depends on which join point kinds the weaver supports and what the rest of the pointcut selects.

## 2. Prerequisite Concepts to Know

| Concept | Meaning |
| --- | --- |
| **Join point** | Execution event location selectable by AspectJ: method call, method execution, constructor execution, field access, etc., depending on pointcut form |
| **Pointcut** | Expression selecting a set of join points to apply advice |
| **Advice** | Code attached to selected join points, e.g., before, after, around |
| **`execution(...)`** | Matches execution of a method body with a matching signature |
| **`call(...)`** | Matches a method call site on the caller side |
| **`within(...)`** | Condition based on the lexical type containing the join point code |
| **`withincode(...)`** | Condition based on the source code of an enclosing method/constructor |
| **`cflow(P)`** | Condition on the call stack/dynamic control flow opened by `P`, including the entry join point |
| **`cflowbelow(P)`** | Condition on dynamic control flow below `P`, excluding the entry join point |
| **`thisJoinPoint`** | Runtime join point info inside advice |
| **`thisJoinPointStaticPart`** | Static portion of join point info, useful when avoiding unnecessary detailed object construction |

**Key distinction:** `within` and `withincode` reflect **static/lexical location**. `cflow` and `cflowbelow` reflect the **path actually executed**.

For example, `store.write()` may be called from many different methods; the same execution join point at `Store.write` is sometimes in `cflow(processOrder)` and sometimes not. The condition changes with the ongoing invocation, not because the method name changes.

## 3. Basic Syntax and Composition

Some sample expressions:

~~~aspectj
// Selects all join points in the dynamic control flow of
// executing a zero-argument processOrder method:
cflow(execution(void OrderService.processOrder()))

// Selects only join points below that execution:
cflowbelow(execution(void OrderService.processOrder()))

// Selects only Repository method executions occurring
// inside the processOrder control flow:
execution(* Repository.*(..))
    && cflow(execution(void OrderService.processOrder()))

// Selects only executions below processOrder:
execution(* Repository.*(..))
    && cflowbelow(execution(void OrderService.processOrder()))
~~~

These are **illustrative AspectJ syntax fragments**, not a complete `.aj` file. Class/method names are hypothetical; signatures in pointcuts must match the real program.

The last two lines are examples using the **`&&`** operator to take the intersection of two conditions:

1. Method-wise: the current join point must be an execution in the `Repository.*(..)` set.
2. Control-flow-wise: the current join point must lie in `cflow` or `cflowbelow` of `OrderService.processOrder()`.

**Do not confuse** `cflow(P)` with "finding all methods `P` could possibly call" via static analysis. AspectJ evaluates control-flow membership at runtime. Call paths not executed, untaken `if` branches, or methods that have already returned do not create membership at that moment.

## 4. Exact Distinction Between `cflow` and `cflowbelow`

Suppose entry pointcut `P` matches execution of `outer()`. When called:

~~~text
main
 └─ outer                   P matches here
     └─ inner
         └─ leaf
~~~

We observe only executions of the three methods `outer`, `inner`, and `leaf`:

| Execution join point | `cflow(P)` | `cflowbelow(P)` | Why |
| --- | --- | --- | --- |
| Opening `outer()` | Yes | **No** | `cflow` includes entry; `cflowbelow` excludes entry |
| `inner()` inside `outer` | Yes | Yes | Lies below active entry |
| `leaf()` inside `inner` | Yes | Yes | Belongs to child branch of the same entry |
| `other()` after `outer` returns | No | No | Entry is no longer on the dynamic control flow |

This can be expressed as:

~~~text
cflow(P)      = { entry(P) } ∪ { join points below entry(P) }
cflowbelow(P) =                { join points below entry(P) }
~~~

The formula is a **mental model for a single entry activation**. When recursion or nested `P` activations occur, multiple active entries must be considered simultaneously; an inner join point may be the entry for the inner activation while still lying **below** another outer `P` entry.

### How Does It Differ from `cflow(P) && !P`?

It is tempting to think:

~~~aspectj
cflowbelow(P)
~~~

is always equivalent to:

~~~aspectj
cflow(P) && !P
~~~

However, **do not substitute mechanically**, especially when `P` can match multiple nested/recursive join points. `!P` excludes **any current join point matching P**. Conversely, an inner join point matching `P` can still lie beneath another `P` entry that began earlier, so `cflowbelow(P)` can be true at that nested join point. Understand "below" in terms of the **control-flow relationship to an active entry**, not simply negating a method label.

## 5. Complete Example: Java 17 + AspectJ Counting Join Points

The following example uses **AspectJ compile-time weaving** to observe three methods in a small Java program. The structure consists of one Java file and one aspect file. The program uses no application libraries; it only requires an AspectJ distribution compatible with the running JDK, including the `ajc` compiler and `aspectjrt.jar` runtime.

Design point: the two advice increment two independent counters rather than both printing logs at every join point. As a result, the example **does not depend on the execution order of two before advice** matching the same join point; the final output is unambiguous and verifiable.

### 5.1. File `FlowDemo.java`

~~~java
public class FlowDemo {
    // Package-private so an aspect in the same package can update them.
    static int cflowHits = 0;
    static int belowHits = 0;

    void outer() {
        inner();
    }

    void inner() {
        leaf();
    }

    void leaf() {
        // No side effects; serves only as an execution join point.
    }

    void outside() {
        // Execution outside outer()'s control flow.
    }

    public static void main(String[] args) {
        FlowDemo demo = new FlowDemo();

        demo.outer();
        demo.outside();

        System.out.println("cflow=" + cflowHits);
        System.out.println("cflowbelow=" + belowHits);
    }
}
~~~

From `main()`, the program traverses `outer → inner → leaf`. Only after `outer` returns is `outside` called. `outside` is not counted in `outer`'s control flow.

### 5.2. File `FlowCounterAspect.aj`

~~~aspectj
public aspect FlowCounterAspect {
    // Entry point of the control-flow scope to observe.
    pointcut root():
        execution(void FlowDemo.outer());

    // Count only these three specific execution join points.
    pointcut tracked():
        execution(void FlowDemo.outer())
        || execution(void FlowDemo.inner())
        || execution(void FlowDemo.leaf());

    // Includes outer() execution itself and descendants.
    before(): tracked() && cflow(root()) {
        FlowDemo.cflowHits++;
    }

    // Includes only descendants below outer() execution.
    before(): tracked() && cflowbelow(root()) {
        FlowDemo.belowHits++;
    }
}
~~~

This is **real AspectJ code**: `pointcut` and `before()` belong to aspect language syntax, not plain Java syntax. The `ajc` compiler is required to weave the aspect; `javac FlowCounterAspect.aj` is invalid.

### 5.3. Compile and Run

Place both files in the same directory. You need an AspectJ release capable of running with the JDK in use, with the `ajc` executable added to `PATH`, and you must know the location of `aspectjrt.jar` from that same distribution.

~~~bash
ajc -d out FlowDemo.java FlowCounterAspect.aj

# macOS / Linux: example runtime path via ASPECTJ_HOME
java -cp "out:$ASPECTJ_HOME/lib/aspectjrt.jar" FlowDemo
~~~

On Windows PowerShell, replace the classpath separator with a semicolon:

~~~powershell
ajc -d out FlowDemo.java FlowCounterAspect.aj
$runtimeJar = Join-Path $env:ASPECTJ_HOME "lib/aspectjrt.jar"
java -cp "out;$runtimeJar" FlowDemo
~~~

**Precondition:** `ASPECTJ_HOME` must point to a distribution containing `lib/aspectjrt.jar`; if AspectJ was installed via Maven/Gradle or the JAR is placed elsewhere, use the actual runtime path. Compiler and runtime must be compatible. If the compiler requires specifying source/target levels, configure a Java level matching the `ajc` version in use; the example uses only simple Java syntax to minimize language-version dependencies.

### 5.4. Expected Output

~~~text
cflow=3
cflowbelow=2
~~~

Exact explanation:

| Moment | Join point selected by `tracked()`? | In `cflow(root())`? | In `cflowbelow(root())`? |
| --- | --- | --- | --- |
| Executing `outer()` | Yes | Yes | No |
| Executing `inner()` | Yes | Yes | Yes |
| Executing `leaf()` | Yes | Yes | Yes |
| Executing `outside()` | **No** | No | No |
| Executing `main()` | **No** | No | No |

Thus `cflowHits` increments three times and `belowHits` increments twice. No statement inside the three method bodies increments any counter; every change originates from the two **before advice** woven into the corresponding execution join points.

**Condition for this result:** both files must be compiled/woven in the same configuration. If Java is compiled with `javac` alone or unwoven classes are run, both counters stay 0; that indicates the aspect **did not participate**, not that `cflow` matched incorrectly.

## 6. Why Add `tracked()` Alongside `cflow(root())`?

A standalone pointcut:

~~~aspectj
before(): cflow(root()) {
    // ...
}
~~~

can apply to **a very large number of join points** within the control scope, depending on the weaving level and the join points AspectJ can observe. In the example aimed at counting exactly three method executions, we use:

~~~aspectj
tracked() && cflow(root())
~~~

This helps:

- **Clarify measurement**: counts only executions of `outer`, `inner`, and `leaf`, without counting constructors, method calls, field accesses, or other hooks.
- **Narrow advice scope**: does not run on every join point simply because it lies in the control flow.
- **Explain semantics accurately**: `cflow` is the context condition, while `tracked` is the event kind/location condition.
- **Simplify testing**: exact increment counts can be predicted for a deterministic run.

In real programs, context conditions are commonly combined with resource conditions:

~~~aspectj
execution(* AuditStore.save(..))
    && cflow(execution(void BatchRunner.runBatch(..)))
~~~

It says: "apply policy at `AuditStore.save` execution **only while inside the dynamic execution flow opened by `runBatch`**." It does **not** say that every method called by `runBatch` is permitted or that `save` is guaranteed to be called.

## 7. Why Do `execution` and `call` Give Different Results?

AspectJ distinguishes:

- `call(ReturnType Type.method(..))` matches the **call site** of a method, on the *caller* side.
- `execution(ReturnType Type.method(..))` matches **execution of the method body**, on the *callee* side.

Diagram:

~~~text
Caller.someMethod()
   |
   +-- [call join point] ---> Target.method()
                                 |
                                 +-- [execution join point]
                                 |    body...
                                 +-- return
~~~

Using `cflow(call(...))` sets the entry at the **call join point**. Using `cflow(execution(...))` sets the entry at the **execution join point**. The two can enclose different parts of the invocation process due to advice, dispatch, and woven regions; relying solely on method name does not guarantee they are the same entry.

In section 5's example, `execution` was chosen intentionally to work with an explicit execution entry rather than depending on a specific caller. When expressing *where a call originates*, consider `call` or lexical conditions. When expressing *that an operation is actually running on the callee*, `execution` is usually easier to reason about.

**Limitation:** a class calling into an unwoven library can produce different join points than when all bytecode is woven. Matching a `call` depends on the call site being instrumented; matching `execution` depends on the body/implementation being weaveable. Verify against the actual build/runtime.

## 8. How Does `cflow` Differ from `within` and `withincode`?

Suppose method `audit.log` is called from both `OrderService.place` and `MaintenanceTool.repair`.

| Pointcut | Basis of Decision | What It Does Not Express |
| --- | --- | --- |
| `within(OrderService)` | Join point lies lexically inside that type | Does not automatically select methods of other classes merely because OrderService called them |
| `withincode(* OrderService.place(..))` | Join point lies in the lexical code of `place` | Does not follow the entire deep call chain across other classes |
| `cflow(execution(* OrderService.place(..)))` | Current join point belongs to dynamic control flow opened by `place` execution | Does not require the join point to be a specific execution kind |
| `cflowbelow(execution(* OrderService.place(..)))` | Same as above, but strictly below entry | Does not match the opening entry itself |
| `execution(* AuditStore.log(..)) && cflow(...)` | Execution of `log` occurs within the matching control flow | Does not match `log` on a call path outside the flow |

For example, `OrderService.place` calls `Inventory.reserve`, which then calls `AuditStore.log`. `withincode(* OrderService.place(..))` does not select `AuditStore.log` execution because it **does not lie in the lexical code of `place`**. However, `cflow(execution(* OrderService.place(..)))` can be true at `AuditStore.log` while `place` execution remains active.

Both lexical and dynamic conditions can be combined, but do not substitute one for the other if business requirements depend on the call stack.

## 9. Recursion and Multiple Nested Activations

Consider:

~~~text
outer(level=2)           <- entry A
  |
  +-- outer(level=1)     <- entry B; also lies below A
        |
        +-- leaf()
~~~

Suppose `P` matches both `outer` executions. When `outer(level=1)` begins:

- It is the **entry join point** of activation B.
- It simultaneously lies **below entry A**, which is still active.
- Therefore `cflowbelow(P)` can be true at the `outer(level=1)` execution, even though `P` also matches this join point.

This is why `cflowbelow(P)` should not always be replaced with `cflow(P) && !P`. Under recursion, the two expressions can yield different match sets.

Similarly, if pointcut `P` selects multiple distinct entry methods that can nest, `cflow` reflects **actual activations**, without assuming only a single entry exists for the entire program. When storing state in advice, account for each activation, recursion depth, and ownership, avoiding mixing context across nested entries.

If a concern should run only at the outermost entry, a separate pointcut/guard may be needed to exclude recursion or mark scope; do not assume `cflowbelow` inherently means "once for the entire workflow."

## 10. Passing Data from an Entry Pointcut to Inner Join Points

An important capability of `cflow` is **passing/binding context** matched at the entry to advice inside the dynamic flow, using properly defined pointcut parameters.

Illustrative AspectJ pattern:

~~~aspectj
pointcut batchEntry(String jobId):
    execution(void BatchRunner.run(String))
    && args(jobId);

before(String jobId):
    execution(* AuditStore.record(..))
    && cflow(batchEntry(jobId)) {
    System.out.println("In batch: " + jobId);
}
~~~

This is a **syntax illustration**, not a complete file because `BatchRunner` and `AuditStore` are not declared. Idea: when `run(String)` is called with `jobId="J-42"`, advice on `AuditStore.record` inside the dynamic flow can receive the `jobId` belonging to the matching entry.

Distinguish:

- `args(jobId)` in `batchEntry` pulls the parameter from the **entry join point**.
- `execution(* AuditStore.record(..))` selects the **current join point** where advice will run.
- `cflow(batchEntry(jobId))` is a runtime condition and **binds** the dynamic entry's data to the advice.

This can support workflow correlation/auditing without adding a `jobId` parameter to every intermediate method. However, do not use context captured from an untrusted argument as grounds for granting permissions without authentication/authorization; `cflow` does not turn caller-supplied data into a trusted identity.

## 11. Combining with `before`, `after`, and `around`

`cflow`/`cflowbelow` are **pointcut designators**, not separate advice kinds. They can be combined with any advice supported by the AOP engine:

~~~aspectj
before(): execution(* Store.save(..))
          && cflow(execution(void OrderService.place(..))) {
    // Record the start time of save inside the order placement flow.
}
~~~

This is a syntax snippet, not a standalone program.

An **around advice** can block `proceed()` when a join point lies in a selected control flow, such as enforcing a storage-layer policy during import processing. However:

- Every `proceed()` must obey the join point's return/exception contract.
- Omitting `proceed()` can skip the target method's side effects.
- Calling `proceed()` multiple times can repeat effects, requiring a retry/idempotency contract.
- Advice sitting inside a short-circuiting around advice may not run.
- Ordering of advice matching the same join point affects context, metrics, and security.

Do not treat `cflow` as a strong enough safeguard to claim "no one can call Store.save outside the order flow." If paths outside the flow still reach a sensitive resource, access control policies need enforcement covering all entry paths.

## 12. Synchronous, Asynchronous, and Thread Boundaries

`cflow` describes an **active dynamic control flow**. It does not automatically create a mechanism to propagate scopes or principals across all asynchronous boundaries.

Example:

~~~text
Thread A:
  runBatch()
    |
    +-- executor.submit(task)
    |
    +-- return

Thread B (later):
  task.run()
    |
    +-- AuditStore.record()
~~~

Once `runBatch` submits the task and returns, `task`'s execution on Thread B **does not automatically belong to the dynamic control flow of `runBatch` execution on Thread A**. Passing a `Runnable` or `CompletionStage` to an executor does not keep AspectJ `cflow(runBatch)` active on the worker method. Traditional `cflow` follows the dynamic execution thread context, which is not equivalent to distributed tracing or an automatically propagated context token.

Consequences:

1. Advice `before(): save() && cflow(batchEntry())` can run for a **synchronous** save inside `batchEntry`, yet will not run for a worker's save on another thread.
2. `after returning` advice on an entry method can fire when the entry returns a **handle**, not when the task completes.
3. `CompletableFuture.thenApply(...)` may run on a different thread or at a different time; do not infer `cflow` membership from business logic diagrams.
4. When using executors, an explicitly designed context-propagation model is required, or a matching entry join point should be placed **on the worker itself**.
5. Do not view `ThreadLocal` as an automatic context-transfer solution. Context carrying security/transactions also needs proper lifetime, permissions, and cleanup.

Redesigned example:

~~~text
submit(jobId, work)
    |
    +-- wrap task with explicit context
           |
           +-- worker.run()
                   |
                   +-- entry join point on worker
                   +-- method to observe/control
~~~

Here you can place the root pointcut on a woven `worker.run`, or use scoped explicit context managed by a trusted layer. There is no need to try forcing a `cflow` of an already-returned method to "live forever" across another thread.

## 13. `cflow` and Transaction, Authorization, and Tracing Contexts

### 13.1. Transaction

A transaction is a **resource and transaction-manager** scope, not just a call-stack scope. A pointcut `cflow(execution(* OrderService.place(..)))` can identify methods running inside a use case's call flow, yet **does not create a transaction by itself**, does not prove a connection has enlisted in a transaction, and does not guarantee rollback/commit if calls are asynchronous or use another resource.

If transaction advice is attached at an entry join point, you must check ownership, propagation, rollback policy, commit timing, and real resources. `cflow` only helps select context for applying advice; it does not replace a transaction coordinator.

### 13.2. Authorization

A storage method may require authorization on every entry path. Protecting it only when `cflow(execution(* Controller.action(..)))` allows calls from CLI, batch, or direct service paths to bypass the flow unchecked. Security should **fail closed** and have unbypassable enforcement points. `cflow` is better suited as an *additional* contextual condition than as the sole barrier for sensitive resources.

### 13.3. Tracing and Correlation

`cflow` is useful for attaching telemetry to join points running synchronously within a scope. However, tracing across services, processes, and threads requires trace-context propagation mechanisms; `cflow` does not automatically carry a trace ID across networks or workers. Do not equate "inside cflow" with "belonging to the same distributed business request."

### 13.4. Retry and Caching

If an around advice retries a method inside an entry, join points can appear multiple times within the same control flow; advice using `cflow` triggers for **each actual execution**. If an outer cache returns early, inner methods do not run and produce no join points to match. `cflow` does not guarantee that a method will execute.

## 14. Runtime Overhead and Controlling Scope

Pointcuts based on signatures/lexical positions typically have many conditions resolvable at weave time. `cflow`/`cflowbelow` require checking **dynamic control-flow state** when runtime reaches the join point; the tool may generate entry/exit tracking code or apply specialized optimization strategies.

Therefore:

- Do not place an ultra-broad `cflow` condition across all join points when only a small set of operations is needed.
- Combine it with concrete static conditions such as `execution(* Store.save(..))` to narrow the observation scope.
- Prefer a root `P` with clear business meaning; avoid root pointcuts matching too many hard-to-control events.
- Measure actual overhead if join points run extremely frequently, such as tiny operations inside hot loops.
- Use appropriate compiler/weaver diagnostics to check which join points are actually woven.
- Watch nested entries and recursion if policies hold state; avoid global state that is not thread-safe.
- Pay attention to class-loader lifecycles and build config: an unwoven aspect has no effect despite valid syntax.

There is no single fixed overhead across all AspectJ versions, JDKs, and pointcuts. Cost depends on compilation mode, matched point scope, advice count, weave configuration, tool optimizations, and workload characteristics.

## 15. Debugging: Why Did the Pointcut Not Match?

When advice using `cflow` or `cflowbelow` does not run as expected, check in order:

1. **Did entry `P` actually match?** `execution` and `call` differ; method signatures must be exact.
2. **Which classes were woven?** Compile-time, post-compile, or load-time weaving affects only configured classes/modules.
3. **Was the target join point selected?** `execution(* Repository.*(..))` might be too narrow even when `cflow` is true.
4. **Is the join point inside the same dynamic flow?** An entry that already returned, work running on an executor, or a call from another path all make the condition false.
5. **Are there method variants/overloads/bridges?** Pointcut signatures must account for the actual method selected.
6. **Did another advice short-circuit?** If the method did not run, no execution join point occurs.
7. **Is there recursion/nested root?** The `cflowbelow` match set may differ from intuition.
8. **Are multiple threads running concurrently?** Logs from two threads can interleave; do not use global log order as sole evidence.
9. **Are there conflicting instrumentation/agents?** Weave order and bytecode transforms can alter matchability.
10. **Does runtime `aspectjrt.jar` match the woven code?** Wrong or missing runtime libraries can cause runtime failures.

**Quick test technique:** create one before advice selecting only `root()`, then one before advice selecting `tracked()` without `cflow`, and finally add `cflow(root())`. Comparing match points step-by-step separates errors in the entry, the target join point, or the dynamic condition. This is a debugging approach, not advice to log sensitive data unboundedly in production.

## 16. Common Conceptual Mistakes

| Misconception | Correction |
| --- | --- |
| "`cflow` is the list of methods `P` can call" | It inspects the **ongoing** control flow, not the entire possible call graph |
| "`cflowbelow` is an alias for `cflow(P) && !P`" | Differs when `P` is nested/recursive |
| "`cflowbelow` selects the entry method itself" | It excludes the opening entry, unless a join point is an inner entry lying below another entry |
| "`cflow` propagates scope through `CompletableFuture`" | Does not automatically follow workers/threads or distributed flows |
| "Having `cflow` advice means the target method always runs" | Caches/other around advice can short-circuit; an unexecuted event cannot match |
| "`call` and `execution` share the same boundary" | Call sits on the caller side; execution sits on the callee side |
| "`withincode` is like `cflow`" | One is lexical; the other is dynamic |
| "A `cflow` alone guarantees a transaction" | Requires a transaction manager and real resources |
| "A `cflow` secures every call path" | Paths outside the flow are unselected; enforcement needs full coverage |
| "AspectJ is plain Java syntax" | `aspect`, `pointcut`, and advice need an appropriate compiler/weaver |
| "If the compiler succeeds, the aspect is definitely applied right" | Must verify join points/weaving and runtime behavior |
| "Every call shares a single global cflow" | Must account for control-flow context per execution/thread and nesting |

## 17. Meaningful Learning Tests

### 17.1. For the Section 5 Example

- **Test A — `root` entered once:** `outer → inner → leaf`; result `cflow=3`, `cflowbelow=2`.
- **Test B — `outside` after `root`:** `outside` does not increment counters because it is outside `tracked()` and outside any active `cflow`.
- **Test C — calling `inner()` directly from `main`:** if `main`'s body calls only `inner()`, no `outer` execution opens the flow, so both counters remain 0.
- **Test D — calling `outer()` twice sequentially:** each adds 3 and 2; after two calls, expect 6 and 4.
- **Test E — excluding the aspect file from weaving:** counters remain 0, demonstrating the difference between original Java logic and woven advice.

### 17.2. Paths to Test in Real Applications

| Test | Objective |
| --- | --- |
| Entry `P` starts then child method runs on same thread | Dynamic pointcut works properly |
| Child method called from a different entry | No false positives |
| Target method called after entry returns | Flow is no longer active |
| Recursion or nested entry `P` | Distinguish `cflowbelow` from simple negation |
| Synchronous call throwing an exception | Scope ends properly as stack unwinds |
| Async task on executor | Do not assume `cflow` automatically follows the task |
| Method overloads or unwoven libraries | Understand coverage clearly |
| Other cache/retry/transaction advice present | Exact join point counts and advice ordering |
| Multi-threaded load | Counters/log correlation do not mix contexts |
| Weaving config changes | Tests fail if the aspect stops being active |

When measuring with counters shared across multiple threads, appropriate synchronization/atomic structures are required; `static int` fields in the demo are strictly for deterministic single-threaded cases. In production, metrics also need operation names and correlation keys so concurrent control flows are not conflated.

## 18. When to Use `cflow` and When Not To

**Consider using it** when a concern depends on a synchronous calling context, such as:

- Tagging logs/metrics of child methods only when invoked from a specific business operation.
- Adding deep profiling for operations occurring within a workflow.
- Passing info from an entry method to advice running on child methods (if policy allows).
- Distinguishing the same method called from multiple use cases by dynamic call stack.
- Using `cflowbelow` when enforcing a policy **only on inner parts**, avoiding applying advice to the entry itself.

**Do not use it as the sole solution** when the goal is:

- Protecting a resource that must be checked on **every** entry path.
- Tracking across threads, processes, HTTP, message brokers, or long continuations after method return.
- Building distributed transactions or guaranteeing rollback/commit across multiple resources.
- Replacing explicitly managed context propagation for user identity, tenant, or correlation ID in background tasks.
- Selecting a fixed set of methods based solely on name/type/annotation: static pointcuts may be simpler.

**Selection principle:** if the question is "which type/method does the join point belong to?", use signature/lexical pointcuts. If the question is "is this join point **occurring during execution initiated by method X**?", then `cflow` or `cflowbelow` fits.

## 19. Self-Assessment Checklist

Before using `cflow`/`cflowbelow`, answer:

1. Does entry `P` select the right **call** or **execution** join point?
2. Should advice match the **entry itself**? If yes, choose `cflow`; if not, consider `cflowbelow`.
3. Is the target join point set properly constrained with `execution/call/within`?
4. Is there recursion or multiple nested entries `P`?
5. Can the target method be called outside that flow or after the entry returns?
6. Are there async tasks, thread switches, or callbacks altering the dynamic scope?
7. Has the weaving mechanism instrumented the right classes and join points?
8. Could any preceding advice skip `proceed()`, retry, or alter outcomes?
9. If used for authorization/transactions, is there real enforcement/resource transaction outside the `cflow` condition?
10. Have negative cases **outside the flow** and cases **below the entry** been tested?
11. Are runtime overhead and log/metric cardinality measured accurately under workload?
12. Are lexical scope and dynamic control-flow scope clearly distinguished in docs/tests?

## 20. Summary

`cflow(P)` and `cflowbelow(P)` showcase AspectJ's power to select join points based on **dynamic control flow**. `cflow` includes the opening join point selected by `P`; `cflowbelow` selects join points occurring **below** that entry. Combined with `execution(...)` or `call(...)`, they let you apply advice conditionally on how an operation was reached, rather than relying on method names alone.

Three limitations to remember: **(1)** dynamic flow is not a lexical call graph; **(2)** recursion/nesting makes `cflowbelow` different from simple negation of `P`; **(3)** they neither propagate context across asynchronous threads automatically nor replace real security/transaction mechanisms. Used at the right time, these two pointcuts clearly illustrate AOP's strength: separating cross-cutting policies according to **active execution context**, with well-defined semantics and scope.
