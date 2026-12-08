# Control-Flow-Bound Lifecycle When Supported by the Tool in Aspect/AOP

In **Aspect-Oriented Programming (AOP)**, an **aspect** encapsulates cross-cutting behaviors such as recording duration, tracing a business operation, or counting interception points. A key question is: **how long does the aspect's state live, and is it shared across invocations?**

Some AOP models can create **one aspect instance per selected dynamic control flow**. When a starting point (*entry join point*) matches a condition, the mechanism creates or activates an instance bound to **that entry into the flow**; interception points within the appropriate dynamic scope can share the same instance. When the control flow leaves scope, that instance is no longer the active instance for that flow. This organization is commonly called **per-control-flow aspect lifecycle**, or **`percflow`** in AOP languages that provide a corresponding mechanism.

This is **different** from merely using a **`cflow`** expression to filter a pointcut. `cflow` can check whether a point lies inside a selected call flow, whereas a **per-control-flow instantiation** mechanism decides **to create and manage aspect instances per flow entry**. A system can support control-flow checks **without** supporting per-flow aspect instantiation. Do not assume all proxy/interceptor implementations or all weavers share the same capabilities.

This article covers foundational and advanced Aspect/AOP in general. Syntax examples belonging to a specific AOP language will clearly state their support scope; **plain Java 17** examples simulate the lifecycle to clarify behavior and can be compiled with the JDK without requiring a dedicated weaver.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **aspect definition**, **aspect instance**, and **activation/lifetime** along a control flow.
2. Understand how **dynamic control flow** differs from static source scope and from “an HTTP request” or “a thread” by default.
3. Distinguish pointcuts **`cflow`** and **`cflowbelow`**, **`percflow`**-style instantiation policies, and other instantiation mechanisms.
4. Explain what happens with **nested calls, recursion, exceptions, early returns, and cleanup**.
5. Know when two join points share the same instance, and when a new scope must create/restore an instance.
6. Assess risks of shared global state, `ThreadLocal` leaks, improper async context propagation, and interceptor ordering effects.
7. Read a Java 17 example simulating per-flow instances via a thread-bound stack with deterministic output.
8. Design tests distinguishing **per-flow aspect instances** from **control-flow pointcut filtering alone**, while preserving business results and exceptions.

## 2. Terms to Keep Separate

| Term | Meaning | Example |
| --- | --- | --- |
| **Join point** | Point where the AOP model allows interception | Execution of method `handle()` |
| **Pointcut** | Condition selecting matching join points | “Execution of `dao.load()` while inside `handle()`” |
| **Advice** | Additional behavior running at selected points | Increment counter, write trace |
| **Aspect definition** | Declaration of the aspect and its rules | Declaring a `TraceAspect` |
| **Aspect instance** | A stateful object holding counters/resources | Instance for the first `handle` call |
| **Instantiation policy** | Rule determining how many instances exist and what they bind to | Singleton, per-target, per-control-flow if supported |
| **Dynamic control flow** | Ongoing call chain from an entry point at runtime | `handle → validate → load` |
| **Activation** | Interval during which an instance is active in scope | From entering the corresponding root until exiting it |
| **Scope cleanup** | Removing instance binding from the active context | Popping from stack when root finishes |

**An aspect definition does not mean a single instance.** A technology may use one program-wide instance, multiple per-object instances, or multiple instances per control-flow scope. Nor does simply having a method named `begin` cause an aspect to be created there automatically: root selection conditions and instantiation capabilities must be supported by the tool.

## 3. What Is Dynamic Control Flow?

Consider a synchronous call chain:

```text
main()
  |
  +-- Checkout.handle("A")
        |
        +-- Validation.check()
        |
        +-- Catalog.find()
              |
              +-- Database.read()
```

While `Checkout.handle("A")` **is active on the call stack**, inner points such as `Catalog.find()` or `Database.read()` belong to the **dynamic control flow** starting from `handle("A")`, under an appropriate control-flow checking model.

What differentiates this from filtering **by package name or source location** is that dynamic control flow reflects the **actual runtime call path**:

- A method in the data package can be inside `handle()`'s flow on the first call.
- That same method, when invoked independently from a background job, is **not** inside `handle()`'s flow.
- A method in another package can still participate in the flow if the execution path reaches it.
- When a call starts and ends changes the set of points currently inside the flow.

### 3.1. Example: two calls to the same code in different contexts

```text
Call 1: main -> handle(A) -> dao.load(A)
Call 2: main -> dao.load(B)
```

If the pointcut requires `dao.load` **to be inside the dynamic control flow of `handle`**, Call 1 can match; Call 2 does not match. That selection is based on the **running call stack**, not merely the name of `dao.load`.

A condition like `within(package)` or `withincode(method)` (if supported) usually talks about **static code scope**, and cannot be assumed to replace dynamic flow. Static and dynamic filters can be combined, but they are not identical.

### 3.2. Dynamic flow differs from objects and threads

One `Checkout` instance can handle multiple requests. With a **per-target aspect**, executions on the same target can share an aspect instance under that policy. With a **per-control-flow aspect**, different entries into the root can have **separate instances**, even on the same target.

One thread can also execute **multiple roots sequentially**, or nested roots. Thus “per-control-flow” does not mean “each thread permanently has one aspect instance.”

## 4. `cflow`, `cflowbelow`, and Instantiation Policies

Some AOP languages have the following concepts:

- **`cflow(P)`**: selects points **within the dynamic control flow of a point matching P**, usually including the root point P itself per tool semantics.
- **`cflowbelow(P)`**: selects points **below** P in the dynamic call flow, usually excluding the root point itself.
- **`percflow(P)`**: policy **creating an aspect instance per control flow established from P** if the AOP system supports it.
- **`percflowbelow(P)`**: a per-flow variant for the scope below the root point if supported by the technology; details on creation timing and availability must be checked in that language.

The names listed are **terms/syntax from specific AOP models**, not standard Java keywords, and do not appear in every framework.

### 4.1. A dynamic pointcut does not necessarily create a new instance

Suppose an application-wide shared aspect has advice:

```text
when dao.load() is inside cflow(handle()):
    globalCounter += 1
```

This is **pseudocode**. The `cflow` condition decides **when advice runs**, yet `globalCounter` may still live on **one shared aspect instance**, with no independent counter per `handle()`.

If you want “each entry into `handle()` gets its own counter,” you need **a per-flow instance allocation policy or per-flow state**. Simply adding `cflow` to a pointcut does not turn a shared counter into a per-root counter.

### 4.2. A per-flow instance has a creation point and a deactivation point

General model:

```text
Root join point P entered
          |
          v
Create/activate Aspect instance F1
          |
          +--> join point A -> advice on F1
          |
          +--> join point B -> advice on F1
          |
          +--> join point C -> advice on F1
          |
Root P returns / exits with error
          |
          v
Deactivate association with F1
```

Depending on the mechanism, actual object creation may occur at a specific moment of entry and unbinding may be optimized differently; learners should treat the **logical lifetime** as the core rule.

**Unbinding from the flow** does not mean the JVM immediately destroys the object or invokes an automatic “destructor.” Java uses garbage collection; if references exist elsewhere, the object can still stay alive. Resources like files, locks, or connections still require their own closing rules.

## 5. Nested Control Flows and Recursion

Consider:

```text
handle(outer)                 -> Flow F1
  |
  +-- dao.load()              -> aspect F1
  |
  +-- handle(inner)           -> Flow F2, if P matches again
        |
        +-- dao.load()        -> aspect F2 inside inner scope
  |
  +-- dao.save()              -> back to F1
```

In a **new instance per root entry** policy, the inner root creates F2 even while outer F1 is still active. When inner finishes, the active context returns to F1; F2 is no longer the active instance for outer's subsequent calls.

### 5.1. Why is a stack structure needed?

With nested roots, a single global variable `currentAspect` is insufficient. If inner sets F2 and finishes by setting the variable to `null`, it erases the link to the still-running F1.

An activation **stack** enables:

1. Enter F1 → **push(F1)**.
2. Enter F2 → **push(F2)**.
3. Inner points use **top = F2**, if the policy selects the most recently active instance.
4. Exit F2 → **pop(F2)**.
5. Resume F1 → **top = F1**.
6. Exit F1 → **pop(F1)**.

This is **an implementation model for understanding**, not proof that every tool maintains an identical stack structure in memory.

### 5.2. Does recursion create multiple instances?

If a root method calls itself and the root condition matches on **each execution**, a per-entry policy can create multiple nested activations. However, if the entry point is specified with a condition **below/excluding internal calls** or the mechanism has different semantics, the instance count may differ.

Do not answer “one instance for all recursion” or “definitely one instance per depth” without checking **what join point kind P is** and the specific technology's instantiation rules.

### 5.3. Distinguishing the selected instance from the set of live instances

When F2 is inside F1, both activations are **on the call stack**. Whether advice at a join point applies to F2, F1, or both depends on **aspect instantiation and pointcut semantics**. A custom Java model may pick only **the instance at the top of the stack**. An AOP tool with different advice dispatch rules may require its own interpretation.

Therefore, the Java example later simulates **one specific application style**, without claiming absolute equivalence to every per-flow variant.

## 6. Lifecycle Across Return, Throw, and Around Advice Paths

A root may:

- Return normally;
- Return `null` normally;
- Complete a `void` method;
- Throw an exception;
- Be intercepted by around advice before target execution;
- Be retried multiple times by around advice.

For a flow scope that has **actually been opened**, you must define when to **unbind** on both return and throw paths. Model structure:

```text
onRootEnter:
    flowInstance = activateFlow()
    try:
        return continueInsideRoot()
    finally:
        deactivateFlow(flowInstance)
```

This is **pseudocode**, not a standard AOP API. Placing cleanup in `finally` explains how to balance entry/exit counts on normal Java control paths.

### 6.1. What if an error occurs before initialization?

If instance creation, context binding, or a permission check throws **before the flow is established**, there is no valid instance to unbind. If partial resources were allocated before that error, a separate rollback/cleanup mechanism is needed for what was allocated.

Do not put `pop()` unconditionally in every branch without knowing whether `push()` succeeded; an erroneous pop can delete a parent flow's instance.

### 6.2. What if cleanup itself throws an error?

A `finally` block or cleanup advice throwing a new error can mask the original business exception. For purely observational contexts, the goal should be to **preserve the original result/exception**, log cleanup errors per an appropriate policy, and avoid letting monitoring break the primary contract.

Do not assume a per-flow instance automatically manages closing connections, ending transactions, or rolling back. **Aspect instance lifetime** and **the lifecycle of resources owned by the aspect** are related yet distinct.

### 6.3. Around advice alters observation boundaries

An around advice might skip calling `proceed`, or call it multiple times if the API allows. Then:

- If the root join point **is never entered** because the call is blocked at an outer layer, the corresponding flow may never form.
- If each `proceed` actually re-enters the root, multiple flows/activations may form, depending on join point kind and aspect ordering.
- If the root is opened **outside** a retry block, inner attempts can share one flow.
- If the root lies **inside** retry, attempts can be seen as separate entries.

You must inspect the actual order of the aspect chain before deciding whether a per-flow instance belongs to a **logical request** or **each attempt**.

## 7. Comparison with Other Lifetime Types

| Strategy | Data is bound to | Typical usage pattern |
| --- | --- | --- |
| **Shared/singleton aspect** | One shared instance within a tool-defined scope | Statistical policies without per-request context |
| **Per-target** | One instance per matching target | Counters/state attached to a business object |
| **Per-this** | One instance per `this` object in join point semantics | Tracking context-side object state |
| **Per-type** | One instance per type, when supported by the model | Class-level or type-group statistics |
| **Per-control-flow** | One instance per activation of a selected dynamic flow | Temporary counters for a single processing run |
| **Manual scope** | An application-managed token/context | When the AOP technology lacks per-flow instantiation |

A per-flow aspect does not mean “all data of a web request.” A web request may span multiple threads/tasks or multiple roots; a root may also be triggered by a batch job, scheduler, or desktop program.

**Choose scope by data requirements**, not by a familiar framework name. If you only need a local counter variable inside one method, you do not necessarily need to add AOP state management.

## 8. AspectJ Illustrative Syntax: `percflow` and `cflow`

An example **solely for reading AspectJ language syntax**:

```java
package demo;

public aspect FlowCounter percflow(
        execution(* demo.RequestHandler.handle(..))) {

    private int visits = 0;

    before(): execution(* demo.DataStore.load(..)) {
        visits++;
        System.out.println("loads in this flow=" + visits);
    }
}
```

Class names in `demo` are illustrative; this is **proprietary aspect code, not compilable with regular `javac`**, and requires a compiler/weaver that understands AspectJ syntax along with matching target classes.

Reading the meaning at an architectural level:

1. `execution(* demo.RequestHandler.handle(..))` identifies the **root** used for the instantiation strategy.
2. `percflow(...)` requests a **per-flow aspect instance** as defined by that technology.
3. Field `visits` belongs to the **aspect instance**, not a program-wide static field.
4. Advice on `DataStore.load(..)` observes matching points within that instance's scope of applicability.
5. When no matching flow exists, there is no active instance to execute advice with this scope.

Do not infer from this example that every call to `load` is counted: only points that are woven and fall within the defined scope can trigger the advice.

### 8.1. How is using only `cflow` different?

A shared aspect might have a condition:

```text
pointcut observeLoad:
    execution(DataStore.load(..))
    AND cflow(execution(RequestHandler.handle(..)))
```

This is **pseudocode**. It describes filtering `load` by call flow, yet **does not automatically specify** a separate aspect instance per `handle`. If the goal is an independent counter per root entry, you must use a matching **instantiation policy** or design a manual scope.

### 8.2. `cflowbelow` differs from `cflow` at the root boundary

When deciding whether to include the root point itself or only points below the root, the selection condition must state this clearly. For instance, “count every `handle` inside `handle`'s flow” may **match the root itself**, whereas “count only points inside `handle`” needs an appropriate below-selection.

Do not swap `cflow` and `cflowbelow` just because their names look similar. Exact semantics depend on join point kind, nesting, and the technology's rules.

### 8.3. This is not a rule of all AOP

A proxy mechanism wrapping only interface methods may be unable to create **aspect instances for arbitrary call points on the stack** or intercept arbitrary fields/constructors. When no per-flow policy exists, you can build a **manual scope** or use an explicit tracing model — just do not call it native `percflow` of the tool.

## 9. Runnable Java 17 Example: Simulating Per-Flow Lifecycle

To clearly see **each root entry → dedicated instance → inner join points → cleanup**, this example builds a scope manager using `ThreadLocal<Deque<FlowAspect>>`. It works with plain JDK, with no dependency on an AOP compiler/weaver.

**Illustration scope:** `inFlow` is an **explicit root boundary**, `observe` simulates advice calls at selected points, and `FlowAspect` is a stateful per-flow instance. This is **not** an AOP system automatically discovering join points; it demonstrates one approach to managing activations and restoring parents in synchronous code.

Create `ControlFlowAspectDemo.java`:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ControlFlowAspectDemo {
    static final class FlowAspect {
        private final String label;
        private int events;

        FlowAspect(String label) {
            this.label = label;
            System.out.println("CREATE " + label);
        }

        void observe(String point) {
            events++;
            System.out.println("[" + label + "] " + point + " #" + events);
        }
    }

    private static final ThreadLocal<Deque<FlowAspect>> ACTIVE =
            new ThreadLocal<>();

    static FlowAspect current() {
        Deque<FlowAspect> stack = ACTIVE.get();
        return stack == null ? null : stack.peek();
    }

    static void business(String point) {
        FlowAspect aspect = current();
        if (aspect == null) {
            System.out.println("NO_SCOPE " + point);
        } else {
            aspect.observe("business:" + point);
        }
    }

    static <T> T inFlow(String label, Callable<T> operation)
            throws Exception {
        Deque<FlowAspect> stack = ACTIVE.get();
        if (stack == null) {
            stack = new ArrayDeque<>();
            ACTIVE.set(stack);
        }

        FlowAspect aspect = new FlowAspect(label);
        stack.push(aspect);
        try {
            aspect.observe("entry");
            return operation.call();
        } finally {
            aspect.observe("exit");
            FlowAspect removed = stack.pop();
            if (removed != aspect) {
                throw new IllegalStateException("scope stack corrupted");
            }
            if (stack.isEmpty()) {
                ACTIVE.remove();
            }
            System.out.println("END " + label);
        }
    }

    public static void main(String[] args) throws Exception {
        business("outside");

        inFlow("outer", () -> {
            business("A");
            inFlow("inner", () -> {
                business("B");
                return null;
            });
            business("C");
            return null;
        });

        try {
            inFlow("failed", () -> {
                business("D");
                throw new IllegalArgumentException("invalid");
            });
        } catch (IllegalArgumentException error) {
            System.out.println("CAUGHT " + error.getMessage());
        }
        business("after");

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            inFlow("parent", () -> {
                business("before-task");
                Future<?> future = executor.submit(
                        () -> business("worker"));
                future.get();
                business("after-task");
                return null;
            });
        } finally {
            executor.shutdown();
        }
    }
}
```

Compile and run with Java 17 or later:

```bash
javac -encoding UTF-8 ControlFlowAspectDemo.java
java ControlFlowAspectDemo
```

Exact expected output:

```text
NO_SCOPE outside
CREATE outer
[outer] entry #1
[outer] business:A #2
CREATE inner
[inner] entry #1
[inner] business:B #2
[inner] exit #3
END inner
[outer] business:C #3
[outer] exit #4
END outer
CREATE failed
[failed] entry #1
[failed] business:D #2
[failed] exit #3
END failed
CAUGHT invalid
NO_SCOPE after
CREATE parent
[parent] entry #1
[parent] business:before-task #2
NO_SCOPE worker
[parent] business:after-task #3
[parent] exit #4
END parent
```

### 9.1. Why do `outer` and `inner` have separate counters?

Each `inFlow` call creates a **new `FlowAspect`**. After `CREATE outer`, `outer` is pushed onto the stack. When `inFlow("inner")` runs, the `inner` instance is pushed on top of `outer`. `current()` reads the top element, so `business:B` increments `inner`'s counter.

When `inner` exits, `finally` pops the `inner` instance. The subsequent `business:C` call uses `outer` again, continuing from `#2` to `#3`. This is the **parent activation restoration** mechanism instead of losing the parent context.

### 9.2. Why does the error branch still end the flow?

In `inFlow("failed")`, `operation.call()` throws `IllegalArgumentException`. The `finally` block still records `exit`, pops the instance, and prints `END failed`, then the exception continues propagating to `catch` in `main`.

`NO_SCOPE after` proves there is no active instance left on the main thread after the error. If you forget to pop when throwing, a subsequent independent call could accidentally see the stale instance.

### 9.3. Why does the worker thread print `NO_SCOPE`?

`ExecutorService` runs the lambda on a different thread. The parent thread's `ThreadLocal` **does not automatically propagate** to the executor thread. Therefore `business("worker")` does not see `FlowAspect parent` and prints `NO_SCOPE worker`. `future.get()` ensures the worker line appears before `after-task` in the shown output.

This is a **`ThreadLocal`-based simulation**, not a statement that every form of dynamic `cflow` behaves identically across async boundaries. An AOP or tracing technology with async propagation support may offer its own contract. You cannot assume a per-flow definition survives across thread boundaries simply because the operation was launched inside the root.

### 9.4. Why call `ACTIVE.remove()`?

When the thread's last scope ends, the example calls `ACTIVE.remove()` to detach the `ThreadLocal` reference to the stack. This is an important practice with long-lived thread pools: leaving per-request objects in `ThreadLocal` after processing finishes can retain unnecessary references or leak data into the next request.

If `outer` is still active when `inner` ends, you must not remove the entire `ThreadLocal`; only pop `inner` to keep `parent`.

### 9.5. Limitations of the example

- `inFlow` is called **explicitly**, not inserted automatically by a weaver.
- `business()` serves as a manually observed join point.
- `FlowAspect` holds only a tiny counter; it does not simulate all precedence or advice-dispatching capabilities of every AOP language.
- The program is **not safe to share one mutable `FlowAspect` across multiple threads** without adding concurrency rules; the example intentionally avoids passing it to the worker.
- `Callable<T>` is used to allow verifiable return or throw paths.
- `ThreadLocal` does not provide cross-process tracing and is not synonymous with request scope.
- `ExecutorService` is used in a finite program; `shutdown()` terminates the executor once operations complete.
- The example uses labels without sensitive data; in real systems, logs and retention periods must follow policy.

## 10. Nesting Flow with Proxies and Interceptor Ordering

If an AOP system relies on interceptors around the root method, the position of the flow-creating interceptor determines what scope it wraps.

Suppose:

```text
FlowScope(Retry(Target))
```

`FlowScope` is opened **once** for a logical request outside `Retry`. If `Retry` calls `proceed` twice, both attempts can share **the same scope**, provided the call continues inside `FlowScope` and the instantiation model works that way.

Conversely:

```text
Retry(FlowScope(Target))
```

Each attempt entering `FlowScope` can create **a separate instance**, if the continuation truly re-runs the inner chain. This affects counters and resources.

### 10.1. There is no single precedence right for every case

Placing authorization outside cache lets you check permissions before a cache hit; placing a timing scope outside retry measures the whole sequence; placing a transaction scope inside retry can create a fresh transaction per attempt. Yet the right order depends on the **business contract** and the actual capabilities of the mechanism.

Do not determine aspect lifespan simply because “file A was declared before file B.” Verify precedence/registration and test the actual path.

### 10.2. Starting a flow at method call or method execution?

If the root is selected at the caller's **method call**, the scope can bind to the call site. If the root is at **method execution**, the scope binds to the executed method body. A method proxy usually only sees calls passing through it, whereas a bytecode weaver can select method-call join points in bytecode.

Specify clearly what join point kind the root is. Having the same method name does not prove the root activation is the same.

## 11. Thread Scope, Asynchrony, and Propagation

Synchronous dynamic call-stack scopes usually have clear boundaries: enter the root, call helper functions, then leave the root. Asynchronous work complicates the model:

```text
Thread A:  handle() -> schedule(task) -> return
Thread B:                               task.run()
```

By the time `task.run()` executes, `handle()` on thread A may have already returned. There is no **synchronous call stack** relationship from `handle()` on A to B.

### 11.1. Manual context propagation does not automatically yield per-flow semantics

A program can **capture** a trace ID or context token and pass it to an async task. However:

- If you capture **the entire mutable aspect instance**, two threads can update the same counter, causing a race condition.
- If the parent flow ends and closes resources, a worker using the old instance may access closed resources.
- If the worker is a thread pool, you must restore the previous context and clean up properly to prevent cross-request contamination.
- If the task is cancelled, fails, or runs late, cleanup policy cannot rely solely on the scheduling function's `finally`.
- If propagation passes only an **immutable correlation ID**, a dedicated aspect scope may be needed on the worker thread, with parent/child relationships described explicitly.

A tool supporting async-aware control flow may have different semantics. Check its contract instead of inferring from how synchronous AOP behaves.

### 11.2. Do not equate `cflow` with an HTTP request

An HTTP request can involve multiple async callbacks and threads. One thread can serve many sequential requests. A root call can originate from a command line, batch job, or test.

If the requirement is truly “one state per logical request,” use appropriate **request/context propagation**; per-control-flow solves it cleanly only when its boundaries match the requirement and the technology can maintain the needed scope.

### 11.3. Virtual threads and task structures

Java can use different execution models, including platform threads and virtual threads in supported versions. Storing context per thread does not turn it into a per-logical-request context, especially when tasks fan out or switch threads.

Regardless of thread type, specify **who owns the instance, who propagates context, and when cleanup happens**. Do not infer per-flow instance count from thread count or pooling mechanisms.

## 12. Resources, Object Lifecycle, and Limits of “Ending”

### 12.1. Ending an activation is not immediate memory reclamation

When the root exits, the instance is no longer the active instance in the control flow. If no other references remain, the object may be garbage-collected later. However, **garbage collection does not run reliably on time to release files, locks, or connections**.

If the aspect owns resources, there must be a `close`/`finally` mechanism or corresponding lifecycle management contract.

### 12.2. Per-flow scope is not necessarily a transaction

Starting/ending a per-flow instance does not automatically open or commit a transaction. If an aspect manages transactions, you must also define rollback, post-commit errors, retries, non-database resources, and async behaviors.

Throwing an exception from an inner join point inside the flow also does not prove **all prior effects were rolled back**. Never log “rolled back” simply because the flow scope ended.

### 12.3. Cases where cleanup is not guaranteed

In Java, `finally` runs on normal returns or throws after entering the block, yet is not guaranteed to run if the JVM is forcibly killed, power fails, or the program never leaves that region.

For tasks using `Future`, the method returning the future can return while work is still running. Cleaning up an instance at the future-creating method **is not equivalent** to cleaning up after future completion.

## 13. Performance and Cost of Control-Flow Tracking

Checking `cflow` at frequently called join points can incur overhead to maintain state or inspect context. A per-flow policy must also create, attach, and detach instances at the corresponding root entries.

Potential costs include:

- Marking flow entry/exit points;
- Tracking depth or activation stacks;
- Accessing thread/context-bound state;
- Object instantiation and lifetime management;
- Evaluating dynamic conditions at join points;
- Executing the advice body: logging, network calls, serialization, metric recording.

You cannot conclude `percflow` is always slower than another model without measuring the specific tool and workload. Advice behavior, join point frequency, and weaver optimizations may dominate flow-tracking overhead itself.

### 13.1. Avoid creating unnecessary instances

If you only need to measure the total duration of a single method, a local timing variable inside around advice may already suffice. A per-flow aspect is more useful when **multiple points within the same flow need to share state with its own lifecycle**.

If you only use `cflow` as a filter condition and do not need per-flow state, do not create a new instance just to achieve the same filtering effect.

### 13.2. Do not log every point just to prove lifetime

An overly broad pointcut can increase overhead and leak information. Select only **truly needed join points** with minimal fields, and use dedicated tests to verify scope instead of logging full arguments/results of every method.

## 14. Per-Flow Lifecycle Test Matrix

| Scenario | Expectation |
| --- | --- |
| Join point outside root | No active per-flow instance for that policy |
| First entry into root | Creates or activates instance F1 |
| Two join points in same root | Share F1 per tool semantics |
| Second root entry after F1 ends | New instance F2, does not keep F1's counter |
| Nested roots | Separate instance / outer restoration rules are clear |
| Recursion | Activation count matches root condition |
| Root returns normally | Unbinds instance from scope |
| Root throws exception | Unbinds instance and preserves original exception |
| Root blocked by outer advice | Verify whether the flow was actually entered |
| Retry outside or inside flow scope | Instance/attempt counts match ordering |
| Two concurrent threads | No scope data mixing |
| Reused thread pool thread | No leftover context from prior request |
| Async task scheduled from flow | Do not assume same instance on another thread |
| `null` or `void` result | Do not confuse normal return with exception |
| `cflow` pointcut on singleton | Do not mistake it for a per-flow instance |
| Call bypassing proxy/weaving | Detect unintercepted points |
| Cleanup failure | Does not silently mask business error against contract |

### 14.1. Test instance identity, not just log counts

A log saying “dao.load executed” may appear correctly when using `cflow`, yet does not prove a separate instance existed per root. To verify **per-flow lifecycle**, verify:

1. Within the same flow, points expected to share state see the same instance/counter.
2. Across two separate flows, state is isolated.
3. With nested flows, the expected instance selection rule is enforced.
4. After return/throw, old instances do not “leak” into subsequent calls.
5. Under concurrency, state is not overwritten by other flows.

### 14.2. Diagnosing too few or too many instances

If every `dao.load()` gets a new instance even within a single `handle`, you may be using a self-made **per-join-point** policy rather than per-root. If all `handle` calls write to one counter, the aspect may be a singleton or the data may live in a static field.

If scope only works along certain paths, check the root pointcut, join point kind, dynamic conditions, weaving/proxy coverage, and async paths. **Fixing a pointcut and fixing an instantiation policy are two different fixes.**

## 15. Common Mistakes and How to Avoid Them

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Treating `cflow` as an aspect instantiation directive | Still shares state, counters mix | Distinguish filtering from instantiation |
| Treating per-flow as per-thread | Data from multiple roots on one thread mixes | Bind to root entry/exit, support nesting |
| Using a single global `currentAspect` variable | Concurrent and nested flows overwrite | Use properly scoped context/stack |
| Forgetting to pop on exception | Later thread work uses stale instance | Clean up in `finally` after successful activation |
| Popping wrongly when inner finishes | Outer context is lost | Verify LIFO order / ownership |
| Passing mutable instance across async unsafely | Race conditions or use of closed resources | Pass appropriate data and manage lifecycle separately |
| Assuming `ThreadLocal` auto-propagates to executor | Missing context on worker | Explicit propagation if contract requires |
| Using `cflowbelow` when root itself is needed | Misses root point | Verify boundary conditions of pointcut |
| Ignoring recursion / nested roots | Wrong instance counts | Test activation at each depth |
| Closing resources at end of future-creating method | Async work still uses resources | Clean up upon actual completion |
| Treating object GC as timely resource cleanup | Leaks files/connections/locks | Explicit `close`/`finally` per ownership |
| Assuming proxies intercept all join points | Misses direct calls or field accesses | Verify model/proxy/weaving |
| Logging all arguments for `cflow` debugging | High cost, data exposure | Collect only needed fields, enforce access control |
| Using per-flow for global unpartitioned data | Unnecessary cost and complexity | Choose simplest sufficient lifetime |
| Ignoring Retry and FlowScope ordering | Per-request vs. per-attempt state confused | Test precedence and `proceed` counts |

## 16. Applied Exercises with Answers

### Exercise 1 — Filtering by `cflow` or creating separate state?

A shared aspect has a pointcut selecting `dao.load` inside `cflow(handle)` and a field `int count`. Are two `handle` calls guaranteed to use two separate counters?

**Answer:** No. `cflow` only decides where the condition applies. If the field lives in a singleton aspect, both `handle` calls can update the same field. Independent counters require per-flow instantiation or explicitly managed per-flow state.

### Exercise 2 — Nested root

Flow F1 calls a new root inside that creates F2. F2 finishes; F1 is still running. What is the right way to manage context?

**Answer:** If the model uses a stack, push F2 when entering inner, pop F2 when exiting, and restore F1 on top. Do not set current to null while F1 is still active.

### Exercise 3 — Exception

A root opens flow F1, then the target throws `IllegalArgumentException`. Is cleaning up the flow only in after-returning correct?

**Answer:** No. Exception paths do not run after-returning. The scope must be unbound on all corresponding exit paths, typically using `finally`/after-always behavior or an equivalent supported mechanism, while preserving the original exception.

### Exercise 4 — Thread pool

A root runs on thread A and submits a task to executor thread B. Is the per-flow instance guaranteed to be present on B?

**Answer:** Cannot be assumed. Synchronous dynamic call stack on A does not automatically become B's call stack. A supported propagation mechanism or a new per-task scope is needed, along with cleanup/concurrency management.

### Exercise 5 — Retry

With `FlowScope(Retry(Target))` and `Retry(FlowScope(Target))`, how many instances can each structure create when there are two attempts?

**Answer:** In a model where continuations can re-run the inner chain, the first structure usually opens one flow outside Retry; the second can open one flow per attempt. Exact results must be verified against the join point kind and tool semantics.

### Exercise 6 — Keying state by object or flow?

The same `OrderService` instance handles two separate calls `handle(A)` and `handle(B)`. If state must not be shared between A and B, should you default to per-target or per-flow?

**Answer:** Per-target may share state because the target is the same. Per-flow is more appropriate when A and B are two independent root activations in a supported model. If the requirement is a logical request across async boundaries, design propagation beyond a simple call stack.

### Exercise 7 — Call outside root

`dao.load()` is called directly from `main` without going through `handle()`. Is advice bound per-flow to `handle` guaranteed to run?

**Answer:** No. Without a matching `handle` activation, there is no active per-flow instance for that policy. Meanwhile, a singleton aspect with another pointcut might still observe the call; distinguish definition from scope.

### Exercise 8 — When the object disappears

When flow F1 ends, must the JVM call a destructor and destroy the aspect object immediately?

**Answer:** No. Ending activation unbinds the logical association from the flow; garbage collection happens per JVM policy if the object is no longer reachable. Off-heap resources must be closed according to their own lifecycle.

### Exercise 9 — Cflowbelow

You only want to apply advice to points **inside** the root, not to the root itself. How can `cflow` and `cflowbelow` differ?

**Answer:** In models providing both conditions, `cflowbelow` typically excludes the root point itself and selects points below it; `cflow` typically includes the root. Check the specific technology's semantics and join point kinds.

### Exercise 10 — Proving per-flow

Is a test checking only “every load has a log” sufficient to prove per-flow instances work properly?

**Answer:** No. You must verify identity/state sharing across points within the same root, isolation between two roots, nested/recursive calls, return/throw cleanup, and behavior when threads are reused.

## 17. Key Takeaways

- **Dynamic control flow** is the actual ongoing call relationship, not merely a package location or a specific object.
- **`cflow`/`cflowbelow`** are flow-based point-selection conditions; **`percflow`**, where supported, is a **policy creating aspect instances per flow**.
- A per-flow instance has an **activation-scoped logical lifetime**; it does not mean singleton, per-target, permanent per-thread, or cross-async request scope.
- Nested calls or recursion require **restoring the parent activation**, easily visualized via a stack.
- When the root exits via **return or throw**, the scope binding must be removed on the proper paths; cleanup and releasing external resources are separate responsibilities.
- **Thread/async boundaries** can break synchronous call flows; context does not propagate automatically, and sharing mutable instances across threads requires concurrency safety.
- **Aspect/proxy ordering and `proceed` counts** determine whether a scope wraps an entire logical request or opens per attempt.
- To verify a per-flow lifecycle, measure **instances/state per root**, not merely whether advice logs appear.
