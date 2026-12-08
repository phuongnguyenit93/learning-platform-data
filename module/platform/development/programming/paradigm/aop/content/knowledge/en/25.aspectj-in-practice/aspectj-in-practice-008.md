# Singleton, `perthis`, `pertarget`, and `percflow` Models in Aspect Lifecycle (AspectJ)

## 1. Why Is Aspect Lifecycle an Architectural Decision?

In Aspect-Oriented Programming (AOP), a **pointcut** selects the *join points* where advice can intervene, while **advice** defines cross-cutting behavior such as metrics, tracing, auditing, logging, or execution policies. Another crucial question is: **which aspect instance executes the advice and owns the fields inside the aspect?**

AspectJ supports these instantiation/association models (*instantiation models*):

- **Singleton (`issingleton()` default):** one aspect instance shared within the scope of one loaded aspect definition.
- **`perthis(P)`:** one aspect instance for each `this` object passing through a join point matching `P`.
- **`pertarget(P)`:** one aspect instance for each `target` object passing through a join point matching `P`.
- **`percflow(P)`:** one aspect instance for each entry into a dynamic control flow starting at a join point matching `P`.

If an aspect holds a `count` field, under singleton it can count all matching join points globally, under `perthis` it counts per calling object, under `pertarget` it counts per receiving object, and under `percflow` it holds state for each execution of a flow. **The same advice and the same field will share state differently under different instantiation models.**

This is a general AOP lesson using AspectJ code-style syntax for concrete illustration. `aspect` and `per...` syntax in `.aj` files require AspectJ compilation/weaving tools; they are not plain Java syntax.

### Concepts That Must Be Kept Separate

1. **Join point:** a point during execution open to intervention, such as a method call or execution.
2. **Pointcut `P` in the per-clause:** where aspect instances are created/associated.
3. **Pointcut `Q` of the advice:** where advice wants to run once a corresponding instance exists.
4. **Aspect instance:** the object holding fields and executing advice; not a business domain object.
5. **Lifecycle:** how long state is shared, when new instances are created, and where instances can be accessed.

Choosing `perthis` does not automatically make every advice per-thread. Choosing `percflow` does not turn an asynchronous multi-threaded request into a single continuous flow. To use them correctly, first understand `this`, `target`, and join point kinds.

## 2. `call`, `execution`, `this`, and `target`

Consider the following Java snippet, purely illustrative:

~~~java
class Client {
    void invoke(Worker receiver) {
        receiver.work();
    }
}

class Worker {
    void work() {}
}
~~~

At the join point `call(void Worker.work())` inside `Client.invoke`:

- `this`: the `Client` object making the call.
- `target`: the `Worker` object receiving the call.

At the join point `execution(void Worker.work())`:

- `this`: the `Worker` object running the `work()` body.
- `target`: also that same `Worker` object for a regular instance method.

Thus the same program can use `perthis(call(...))` to isolate state by caller and `pertarget(call(...))` to isolate state by receiver. However, at many `execution` join points, both objects coincide, so both models can yield similar partitioning.

Calls from a static context may lack an appropriate `this` object; a `this(Client)` pointcut matches only when the actual context has a `Client`. Do not use method names, parameter types, or packages to **infer security permissions**. These constructs only help select join points or identify objects per contract.

### The `cflow` Concept

`cflow(P)` includes join points inside the dynamic control flow starting from `P`, including `P` itself. `cflowbelow(P)` selects the part below `P` while excluding `P` itself.

~~~text
Batch.run()       <- starts P
  step()
  helper()
    step()
Batch.run() exits <- ends flow P
~~~

That is the scope of one active synchronous execution chain, **not** an object living forever or a logical request automatically propagating across executors/RPCs.

## 3. Overview Table of the Four Models

| Model | Code-Style Syntax | Association Key | When Instance Is Created | State Represents |
| --- | --- | --- | --- | --- |
| Singleton | `aspect A { ... }` or `aspect A issingleton() { ... }` | One loaded aspect definition | When aspect initializes in classloader | Entire aspect definition |
| Per-this | `aspect A perthis(P) { ... }` | `this` object at join point `P` | First encounter of `P` for an unassociated object | One executing/calling object |
| Per-target | `aspect A pertarget(P) { ... }` | `target` object at join point `P` | First encounter of `P` for an unassociated target | One operation-receiving object |
| Per-control-flow | `aspect A percflow(P) { ... }` | One entry into `P` | Each time flow `P` begins | One dynamic control flow |

The keyword **singleton** here does not mean a single instance across multiple JVMs, processes, or classloaders. Each aspect definition loaded by a different classloader can have its own singleton instance.

`perthis` and `pertarget` are **per-object** models, not one aspect per invocation. The same object used repeatedly will generally reuse its associated aspect instance. `percflow`, by contrast, can have multiple nested active instances on the same thread.

## 4. Singleton: One Shared Instance

An aspect without a per-clause is singleton by default. Code-style illustration:

~~~java
// AspectJ .aj snippet, not standalone runnable
aspect Calls {
    private long total;

    before(): call(void Worker.work()) {
        total++;
    }

    public long total() {
        return total;
    }
}
~~~

AspectJ provides the accessor `Calls.aspectOf()` to retrieve the instance. The `total` field is shared across all join points observed by the aspect.

**Suitable for:** immutable configuration, shared metrics collectors, stateless utility advice, policy tables not tied to individual requests.

**Unsuitable without synchronization:** `currentUser`, `requestId`, `transactionState`, or mutable fields storing per-call values. Multiple threads can overwrite each other, corrupting counts or leaking context.

`total++` in the example is not atomic: for concurrent updates, use `AtomicLong`/`LongAdder` or proper synchronization. Singleton **is not automatically thread-safe**; viewing system-wide totals across instances also requires an external aggregation layer.

## 5. `perthis(P)`: One Aspect Per `this` Object

Example:

~~~java
// AspectJ .aj snippet, not standalone runnable
aspect ByCaller perthis(
    call(void Worker.work()) && this(Client)
) {
    private int count;

    before(): call(void Worker.work()) && this(Client) {
        count++;
    }

    public int count() {
        return count;
    }
}
~~~

With two `Client` objects `a` and `b`, when `a` calls `Worker.work()` for the first time, AspectJ binds a `ByCaller` instance to `a`. If `a` continues calling the same or another `Worker`, that same instance is reused. When `b` calls, another instance is bound to `b`.

Example:

~~~text
a -> Worker X
a -> Worker Y
b -> Worker X

ByCaller of a: 2
ByCaller of b: 1
~~~

Retrieve the bound instance via `ByCaller.aspectOf(a)` and check existence via `ByCaller.hasAspect(a)` in code-style AspectJ. If `a` has never passed through `P`, there may be no aspect instance yet; `aspectOf(a)` can throw `NoAspectBoundException`.

**Uses:** per-caller object statistics, state of an active caller object, instrumentation for caller objects with matching lifecycles.

**Pitfalls:** if `a` is a singleton object serving all customers, `perthis` still creates state for that single `a`, **not** separate state per customer account. An object shared across multiple threads also causes its `ByCaller` instance to be shared and may require synchronization.

## 6. `pertarget(P)`: One Aspect Per Target Object

Example:

~~~java
// AspectJ .aj snippet, not standalone runnable
aspect ByReceiver pertarget(
    call(void Worker.work()) && target(Worker)
) {
    private int count;

    before(): call(void Worker.work()) && target(Worker) {
        count++;
    }

    public int count() {
        return count;
    }
}
~~~

If two clients `a` and `b` both call `Worker X`, the `ByReceiver` instance bound to `X` records both invocations. If `b` calls `Worker Y`, `Y` has a different aspect instance.

~~~text
a -> X
a -> X
b -> X
b -> Y

ByReceiver of X: 3
ByReceiver of Y: 1
~~~

Access via `ByReceiver.aspectOf(X)` after a match, or check `ByReceiver.hasAspect(X)`.

**Uses:** tracking/policies per target resource object, per-repository-object counters, or independent receivers.

**Pitfalls:** per-target is **per Java object**, not necessarily per external logical resource. Two `Worker` objects might share one connection pool or one remote account; enforcing a quota per `Worker` will not bound total load on that pool/account. Conversely, multiple threads sharing one `Worker` cause that `Worker`'s aspect state to be shared without automatic mutual exclusion.

### When `perthis` and `pertarget` Are Identical

For `execution(void Worker.work())` of an instance method, `this` and `target` are typically both `Worker`. If both per-clauses select that execution, both may bind to `Worker` itself. To demonstrate **the difference**, the complete runnable example below uses `call` inside `Client.invoke`, where caller and receiver differ.

## 7. `percflow(P)`: One Aspect Per Entry into Dynamic Control Flow

Example:

~~~java
// AspectJ .aj snippet, not standalone runnable
aspect PerRun percflow(
    execution(void Batch.run(boolean))
) {
    private int steps;

    before(): execution(void Batch.step()) {
        steps++;
    }

    public int steps() {
        return steps;
    }
}
~~~

Each entry into `Batch.run(boolean)` creates a **new `PerRun` instance**, independent of other entries. When `Batch.step()` runs inside that flow, advice updates the current instance's state. Inside the flow, `PerRun.aspectOf().steps()` can be called.

When the flow finishes, `PerRun.aspectOf()` no longer has a current instance for that flow. Calling it out of scope can throw `NoAspectBoundException`; use `PerRun.hasAspect()` when checking is needed.

### Nested Calls and Recursion

~~~text
run(true)         <- creates F1
  step()          <- F1 counts 1
  run(false)      <- creates F2 nested inside F1
    step()        <- F2 counts 1
    step()        <- F2 counts 2
  return          <- F2 expires; F1 active again
  step()          <- F1 counts 2
return            <- F1 expires
~~~

Both `F1` and `F2` can exist on the same thread during the same time span, yet they are **two instances for two entries into `P`**. This distinguishes `percflow` from "one aspect per thread."

AspectJ also has `percflowbelow(P)`: a flow model starting strictly below `P`, matching cases where you want to exclude the entry join point itself. Distinguish the per-clause used to create instances from the advice pointcut used to select where advice runs.

### Synchronous vs. Asynchronous

`percflow` relies on **dynamic control flow of execution**. When a method returns a `CompletionStage` or publisher and work later runs on another thread, the current synchronous flow may already have ended. Aspect instances under `percflow` do not automatically span executors, asynchronous callbacks, message queues, or other processes.

If the goal is **end-to-end logical request state**, design independent context propagation with explicit cleanup and cancellation. Never use `percflow` as proof of authorization or as a distributed transaction context.

## 8. Complete Runnable Example with Code-Style AspectJ

The program has two clients, two workers, and two nested `Batch` calls. Output clearly reveals the state of each model. The example consists of **two files**: plain Java and AspectJ `.aj`, using Java 17 and a compatible `ajc` tool.

### 8.1 File `AspectLifecycleDemo.java`

~~~java
public class AspectLifecycleDemo {
    public static void main(String[] args) {
        Worker shared = new Worker();
        Worker other = new Worker();
        Client a = new Client();
        Client b = new Client();

        a.invoke(shared);
        a.invoke(shared);
        b.invoke(shared);
        b.invoke(other);

        System.out.println("singleton="
            + SingletonMeter.aspectOf().count());
        System.out.println("perthis.a="
            + PerCallerMeter.aspectOf(a).count());
        System.out.println("perthis.b="
            + PerCallerMeter.aspectOf(b).count());
        System.out.println("pertarget.shared="
            + PerTargetMeter.aspectOf(shared).count());
        System.out.println("pertarget.other="
            + PerTargetMeter.aspectOf(other).count());

        new Batch().run(true);
    }
}

class Client {
    void invoke(Worker receiver) {
        receiver.work();
    }
}

class Worker {
    void work() {}
}

class Batch {
    void run(boolean nested) {
        step();
        if (nested) {
            run(false);
        }
        step();

        System.out.println((nested ? "outer=" : "inner=")
            + PerFlowMeter.aspectOf().steps());
    }

    void step() {}
}
~~~

### 8.2 File `LifecycleAspects.aj`

~~~java
aspect SingletonMeter {
    private int calls;

    before(): call(void Worker.work()) && this(Client) {
        calls++;
    }

    public int count() {
        return calls;
    }
}

aspect PerCallerMeter perthis(
    call(void Worker.work()) && this(Client)
) {
    private int calls;

    before(): call(void Worker.work()) && this(Client) {
        calls++;
    }

    public int count() {
        return calls;
    }
}

aspect PerTargetMeter pertarget(
    call(void Worker.work()) && target(Worker)
) {
    private int calls;

    before(): call(void Worker.work()) && target(Worker) {
        calls++;
    }

    public int count() {
        return calls;
    }
}

aspect PerFlowMeter percflow(
    execution(void Batch.run(boolean))
) {
    private int steps;

    before(): execution(void Batch.step()) {
        steps++;
    }

    public int steps() {
        return steps;
    }
}
~~~

### 8.3 Build and Run

Requires JDK 17 and an AspectJ compiler release supporting Java 17. Both files reside in the same directory; the environment provides `ajc` and `aspectjrt.jar`. Example in a Unix-like shell:

~~~bash
mkdir -p out
ajc -17 -d out AspectLifecycleDemo.java LifecycleAspects.aj
java -cp "out:aspectjrt.jar" AspectLifecycleDemo
~~~

If `ajc` does not pick up the runtime from classpath settings, add `-classpath aspectjrt.jar` to the compile command; `aspectjrt.jar` must be at that path. Windows uses `;` as classpath separator, e.g., `out;aspectjrt.jar`, and directory creation syntax depends on the shell.

Do not replace `ajc` with `javac`: the Java compiler does not understand `aspect` syntax, and the Java file itself must be built alongside the aspects to receive the `aspectOf` accessors generated by AspectJ.

**Expected stdout on a normal run:**

~~~text
singleton=4
perthis.a=2
perthis.b=2
pertarget.shared=3
pertarget.other=1
inner=2
outer=2
~~~

**Explanation:**

1. `a` calls `shared` twice; `b` calls `shared` once and `other` once, totaling four calls to `Worker.work()` in `Client.invoke`. Singleton receives all four.
2. `perthis` binds to objects `a` and `b`, each counting two calls.
3. `pertarget` binds to Workers `shared` and `other`, counting three and one respectively.
4. `Batch.run(true)` creates the outer flow and calls `step()` twice in its flow. It also makes a nested call `run(false)`; the inner flow creates another instance and also calls `step()` twice. Since the print inside the inner flow runs before returning to the outer flow, the last lines are `inner=2` and `outer=2`.
5. Advice only increments counters without printing, so stdout does not depend on relative ordering among advice at the same `Worker` call join point.

The example is designed to be single-threaded and sequential without exceptions or async callbacks, so counts are deterministically deducible. In real programs, multiple threads or broad pointcuts can alter instance counts, order, contention, and live state volume.

## 9. Accessing Instances: `aspectOf` and `hasAspect`

Code-style AspectJ provides the following accessors:

| Model | Retrieve Instance | Check Instance Existence |
| --- | --- | --- |
| Singleton | `A.aspectOf()` | `A.hasAspect()` |
| Per-this | `A.aspectOf(caller)` | `A.hasAspect(caller)` |
| Per-target | `A.aspectOf(receiver)` | `A.hasAspect(receiver)` |
| Per-cflow | `A.aspectOf()` inside flow | `A.hasAspect()` inside flow |

**Remember:** a per-object aspect may not exist yet if the object has never passed through `P`. A per-cflow aspect may not exist outside the active flow `P`. `aspectOf` does not automatically create a valid association for any arbitrary object/context; using it out of context can throw `org.aspectj.lang.NoAspectBoundException`.

Code-style aspects are managed by AspectJ's mechanism and must not be instantiated with `new` to try "attaching" to a target. For annotation-style aspects compiled by a regular Java compiler, compile-time accessors and retrieval utilities differ; the examples here consistently use code-style `.aj`.

## 10. Per-Clause `P` Differing from Advice Pointcut `Q`

Structural example:

~~~java
// Illustrative AspectJ syntax, not standalone runnable
aspect Example pertarget(P) {
    before(): Q {
        // advice at Q within the context of the associated instance
    }
}
~~~

`P` in `pertarget(P)` decides **which objects get associated with the aspect and when the association is created**. `Q` in `before()` decides which join points the advice wants to run at. You cannot assume advice runs at every `Q` if no suitable aspect instance exists yet; nor does `perthis(P)` automatically turn `Q` into `P`.

For instance, an aspect creates an instance when `initialize()` runs and advice observes `process()`. If an object executes `process()` without first passing through `initialize()`, the advice may not run because no instance is bound to it. This might be intended design or a dangerous coverage bug. Test the actual call paths.

In the complete example, `P` and `Q` were chosen identically so learners can observe the rules more easily. In large systems, document both `P` and `Q`, exclusion scopes, and how missing matches are detected during refactoring.

## 11. Lifetime, Memory, and Thread Safety

### 11.1 How Far Is State Shared?

- **Singleton:** fields scoped to the aspect definition/classloader. All matching join points can share state.
- **Perthis/pertarget:** fields bound to the associated object. State remains meaningful while the object/association lives; collection lifetime depends on runtime mechanisms and live references, so do not promise a specific GC moment.
- **Percflow:** fields meaningful within an active dynamic flow; nested flows have separate instances, and upon leaving the flow no current instance remains.

A per-object aspect does not necessarily have low memory overhead: if a program creates millions of distinct objects and each touches `P`, millions of corresponding aspect instances may be created. A `percflow` on a recursive method can create many nested instances, requiring attention to allocation and depth bounds.

### 11.2 Per-Object Is Not Automatically Multi-Thread Safe

Suppose two threads simultaneously call `Worker shared`. `PerTargetMeter.aspectOf(shared)` refers to one shared instance; `calls++` risks lost updates. Likewise, a `Client` object shared across multiple threads makes its `perthis` instance shared mutable state.

For counters updated by multiple threads, consider:

~~~java
// Illustrative Java, not a standalone runnable aspect
private final java.util.concurrent.atomic.LongAdder calls =
    new java.util.concurrent.atomic.LongAdder();

void onCall() {
    calls.increment();
}

long total() {
    return calls.sum();
}
~~~

`LongAdder.sum()` may yield only an approximate snapshot under concurrent updates, yet suits high-throughput metrics. For business logic needing exact transactional accounting, use an appropriate data source/synchronization.

### 11.3 Singleton and Distributed Systems

Even a singleton aspect is not a global singleton across multiple JVMs/processes. For cluster-wide rate limiting, centralized counters, or metric aggregation, you need external coordination or out-of-process aggregation. Choosing a per-clause does not create distributed consistency.

## 12. Recursion, Async, Errors, and Cancellation

**Recursion:** If `P` is the execution of a recursive method, each entry into `P` creates a new `percflow` instance. This is right when each level needs isolated state, yet if you want a single logical operation spanning the whole recursion, mark the outermost entry point or pass explicit context. The `Batch.run` example illustrates nested flows rather than assuming a single state across the entire stack.

**Async:** `CompletableFuture`/`CompletionStage` may complete after the method has returned, sometimes on another thread. `percflow` tied to synchronous control flow does not automatically extend to completion. For multi-subscriber publishers, creating a publisher and subscribing to it are separate units. To track lifecycles, hook into completion/subscription/terminal signals and propagate context explicitly.

**Exception:** If a flow exits via an exception, the current per-flow association must be unbound per runtime rules. When writing stateful advice, always use appropriate cleanup; never swallow the original exception just to update a metric.

**Cancellation:** Canceling a future does not always mean the background work stopped. Do not draw resource-management or authorization conclusions solely because the calling method's `percflow` ended.

**Security:** Models binding instances to `this`/`target` do not prove the current principal or resource ownership. Authorization checks must rely on authenticated identity, action, resource, and real context—never infer permissions from types or instrumented objects.

## 13. Frequent Model Selection Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing `requestId` in a singleton field | Mixes context across threads | Use an appropriate per-request context scope |
| Using `perthis` for users when `Client` is singleton | Merges multiple users into one instance | Key user/permissions by authenticated context |
| Using `pertarget` as a service-wide quota when new `Worker`s are created each time | Quota fragments, losing service-wide limit | Use an admission controller with the right scope |
| Using `percflow` for callbacks on an executor | Current flow instance not found | Propagate async context explicitly |
| Using `perthis` on `execution` expecting caller-distinct partitioning | State may bind to target | Choose call join point and check `this/target` |
| Calling `aspectOf` before first match | `NoAspectBoundException` | Use `hasAspect` or establish clear ordering |
| Making `P` too broad | Creates out-of-scope instances and wastes memory | Review pointcut `P` and match set |
| `Q` matches while `P` hasn't initialized association | Advice has no matching instance | Test `P` and `Q` separately |
| `calls++` in `pertarget` used by multiple threads | Lost updates | Atomics/adders/synchronization |
| Assuming singleton spans multiple classloaders | Wrong system state model | Document classloader/JVM boundaries |

## 14. Design and Testing Checklist

### Singleton

- [ ] One aspect definition has one singleton instance for all join points in scope.
- [ ] Shared fields have appropriate synchronization.
- [ ] No request/user context is stored in global fields.

### Perthis

- [ ] Two distinct caller objects have two aspect instances.
- [ ] One caller invoking multiple targets still uses its caller-bound instance.
- [ ] Right `call`/`execution` join point chosen so `this` has the intended meaning.
- [ ] Cases prior to `P` are handled properly when calling `aspectOf`/`hasAspect`.

### Pertarget

- [ ] Two distinct targets have separate state.
- [ ] Multiple callers to one target share state per target.
- [ ] External resources are not confused with Java object identity.
- [ ] Multiple threads on the same target do not cause unintended races.

### Percflow

- [ ] Each entry into `P` creates isolated state.
- [ ] Nested/recursive flows have properly nested instances.
- [ ] Return or exception ends the scope per lifecycle rules.
- [ ] `aspectOf()` outside a flow is not used as a global instance.
- [ ] Async callbacks are not assumed to carry `percflow` context.

### Overall

- [ ] Use `ajc` to compile/weave code-style AspectJ, with runtime provided when running.
- [ ] Include integration tests through real join points, not only Java class unit tests.
- [ ] Document pointcuts `P` and `Q` separately.
- [ ] Measure allocation, contention, and instance count under realistic workloads.
- [ ] Re-verify coverage whenever method names/packages/signatures change.

## 15. Official References

- [AspectJ Programming Guide – Aspect Instantiation](https://eclipse.dev/aspectj/doc/latest/progguide/progguide.html): singleton, per-object, and per-control-flow models.
- [AspectJ Quick Reference](https://eclipse.dev/aspectj/doc/latest/progguide/quickreference.html): per-clause syntax, `aspectOf` API, and related pointcuts.

## 16. Conclusion

The four models **singleton, `perthis`, `pertarget`, and `percflow`** are four ways to choose **aspect state ownership scope**: the loaded aspect definition, the `this` object, the `target` object, or an entry into a dynamic control flow. Choosing correctly requires knowing whether the join point is `call` or `execution`, whether per-clause `P` has created an association yet, what advice pointcut `Q` selects, whether state is shared across threads, and whether execution crosses async boundaries. Genuinely woven AspectJ examples and scope/nested-flow tests are better verification than guessing from model names.
