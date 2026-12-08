# Object-Bound Aspect Lifecycle When Supported by the Tool in AOP

> **Goal:** Understand how certain Aspect-Oriented Programming (AOP) models bind **an aspect instance to a specific object**, instead of sharing a single instance across the entire application. Distinguish singleton, per-object, per-this, per-target, per-proxy, per-invocation, per-type, and per-control-flow. Identify when state is created, reused, and released, along with risks regarding object identity, concurrency, garbage collection, and pointcut coverage. The Java 17 examples use plain Java for illustration; do not assume all AOP tools share the same API or exact semantics.

## 1. Why Do We Need a Per-Object Aspect Lifecycle?

Suppose an application manages two workers, A and B. We want to count observed operations separately for each worker.

~~~text
A.run("x")
A.run("y")
B.run("z")
~~~

If the aspect has only a single counter, the calls are numbered 1, 2, and 3. If we want to **count per object**, the result must be A #1, A #2, and B #1.

The problem does not lie in the syntax for running advice before or after, but in the **lifecycle of the instance holding the advice state**. Some AOP systems support binding an aspect instance to each qualifying object; others provide only a shared interceptor, forcing the developer to manage state manually.

Key point to remember: **one state per object** does not mean **creating a new state on every call**. Calls to the same object usually want to **reuse** that object's state.

## 2. Three Levels to Keep Separate

| Level | Meaning | Example |
|---|---|---|
| **Aspect type** | Definition of the cross-cutting concern and advice | A Counter aspect type |
| **Aspect instance** | A concrete object holding the state of the aspect type | Counter dedicated to A |
| **Advice invocation** | One execution of advice at a selected point | The second call to A |

Diagram:

~~~text
CounterAspect (definition)
     |
     +--- Aspect instance for A: count=2
     |           |              |
     |       invocation 1   invocation 2
     |
     +--- Aspect instance for B: count=1
                 |
             invocation 1
~~~

Confusing aspect instance with advice invocation often leads developers to create a new counter on every call, making the count always equal 1. Confusing aspect instance with aspect type can lead developers to use static variables, mixing A and B's state together.

## 3. Related AOP Concepts

A **join point** is a point or event in the execution model that the AOP mechanism can recognize. A **pointcut** is a condition selecting those points. **Advice** is the additional behavior. **Weaving** or an equivalent interception mechanism ensures advice runs at the right boundary. **Aspect instance lifecycle** decides which instance is used when advice runs.

Four distinct questions must be answered:

1. Does the tool support the join point kind that needs observation?
2. Does the pointcut select the point during this execution?
3. Does the call path go through a proxy or woven code?
4. If advice runs, which aspect instance receives the call?

A per-target registry only answers question #4. It cannot add a join point kind the tool does not support, nor can it automatically route direct calls to the target back through a proxy.

## 4. Common Lifecycle Strategies

| Strategy | State sharing scope |
|---|---|
| Singleton | One shared instance within a scope defined by the model |
| Per-object | One instance for each qualifying object |
| Per-target | One instance per object acting as the target of the join point |
| Per-this | One instance per object acting as `this` of the join point |
| Per-proxy | A separate state for each proxy or wrapper object |
| Per-invocation | A new state/context for each execution |
| Per-control-flow | One state for a selected control-flow scope |
| Per-type | One instance per type/type scope |

The names per-this and per-target are terms encountered in certain AOP languages; **there is no guarantee every tool exposes the exact same instantiation options**.

A timing observation aspect might use **per-object** state to store total duration and **per-invocation** state to store each call's start timestamp. Two lifecycles can coexist within a single design.

## 5. Singleton Aspect vs. Per-Object

A singleton can hold:

~~~text
total = 0
on every selected join point:
    total = total + 1
~~~

When A is called twice and B is called once, the total is 3. This is the right result if the goal is **global statistics**.

If the goal is per-object statistics, an association by A and B is needed. A singleton holding a map from object to state can **partially simulate** per-object behavior, yet you still have to handle object identity, cleanup, concurrency, and mapping creation timing yourself.

Do not assume a singleton-with-map is completely equivalent to native per-object aspect instantiation: the AOP engine may specify different association timing, different APIs to look up aspect instances, and different garbage collection behavior.

## 6. Per-This and Per-Target Can Be Two Different Policies

Some join point models distinguish:

- **This**: the object the model designates as `this` at the join point.
- **Target**: the object the model designates as target/receiver.

At a method-call join point, `this` may refer to the object executing the call, while `target` is the receiver being called. At a method-execution join point, the two roles may differ or coincide according to the model's rules.

~~~text
Caller C   -------- call -------->   Target T
    |                                 |
  per-this(C)                       per-target(T)
~~~

Therefore, per-this does not automatically mean per-target. In particular, **the `this` of a join point** is not necessarily the Java `this` variable in the code snippet the reader is looking at.

Some join point kinds have no suitable receiver instance, such as static methods. Do not assume every point has a target object to bind an aspect instance to.

## 7. Per-Proxy Differs from Per-Target

Two proxies can delegate to the same business object A.

~~~text
Proxy P1 -----+
              +----> Target A
Proxy P2 -----+
~~~

If state lives inside P1 and P2, each proxy may count separately starting from 1. If the policy is **a single aspect instance per A**, both proxies must share an association keyed by target identity.

A chain of nested proxies wrapping proxies also raises the question of which proxy counts as the target at each layer. Do not loosely say “per-object” without specifying whether the **key object** is the nearest proxy, the final target, or the `this` object in the join point model.

## 8. Per-Invocation Differs from Per-Object

Per-object state persists across multiple calls on the same object. Per-invocation state is solely for a single dynamic occurrence.

Example:

~~~text
State bound to Worker A:
    totalCalls = 12
    totalDurationNanos = 10000000

Current call:
    startNanos
    currentError
    safeArgumentSummary
~~~

If you put each call's `startNanos` into a shared field on aspect A, concurrent or nested calls can overwrite each other's timestamps.

The solution is to keep temporary state **in local variables or an invocation context**, while aggregate metrics can reside in the per-object aspect instance.

## 9. Per-Control-Flow, Per-Type, and Per-Thread

**Per-type** binds state to a class or type scope, not to each instance of that class. Two distinct objects of the same type can share type state.

**Per-control-flow** binds state to a single execution within a selected control-flow region, not to an object living across many requests.

**Per-thread** binds state to a thread; a thread pool can reuse the same thread for multiple requests, while an asynchronous operation can migrate across multiple threads.

~~~text
Thread T1: A.run(), B.run()
Thread T2: A.run()

Per-object:  two calls to A can share State A
Per-thread:  T1 and T2 do not share thread state
Per-call:    each run has its own context
~~~

Do not use `ThreadLocal` as a default per-target solution: `ThreadLocal` answers “which thread am I on?”, not “which object am I operating on?”.

## 10. When Does the Lifecycle Begin?

A per-object instantiation model may operate lazily:

~~~text
T0: Target A is created
T1: A exists, no matching join point yet
T2: A join point satisfies the association condition on A
T3: Aspect instance for A is created or retrieved
T4: Advice runs using that instance
T5: Subsequent matching occurrences reuse the instance
T6: Association ends per contract -> eligible for reclamation
~~~

This is **a conceptual model**, not a mandatory sequence across all engines.

Do not assume every `new target` immediately triggers `new aspect instance`. A tool might instantiate only when the association pointcut matches for the first time. An object might never be bound if it never hits a corresponding point.

## 11. The Association Pointcut Can Differ from the Advice Pointcut

Some models distinguish:

1. **Condition to create or bind the aspect instance to an object**.
2. **Join points where advice inside that instance should run**.

Pseudocode:

~~~text
associationCondition:
    target is Worker
    AND there is a matching run(...) execution

adviceCondition:
    another operation point on the already-associated target
~~~

This is not the syntax of any specific AOP tool.

This helps explain cases where object A has existed for a long time yet the advice still has no state; perhaps the association pointcut never matched. Conversely, the fact that an aspect instance exists does not mean every method of A is selected by advice.

## 12. Java 17 Example #1: One State per Wrapper

The first example uses a plain Java decorator to prove that two wrappers around the same target **do not automatically share a counter**.

Save as **PerWrapperLifecycleDemo.java**:

~~~java
public class PerWrapperLifecycleDemo {
    interface Task {
        String run(String value);
    }

    static final class RealTask implements Task {
        private final String name;

        RealTask(String name) {
            this.name = name;
        }

        @Override
        public String run(String value) {
            System.out.println("[business] " + name + " " + value);
            return name + ":" + value;
        }
    }

    static final class ObservedTask implements Task {
        private final Task target;
        private final String wrapperName;
        private int calls;

        ObservedTask(Task target, String wrapperName) {
            this.target = target;
            this.wrapperName = wrapperName;
        }

        @Override
        public String run(String value) {
            int number = ++calls;
            System.out.println("[advice " + wrapperName
                    + "] before #" + number);
            try {
                return target.run(value);
            } finally {
                System.out.println("[advice " + wrapperName
                        + "] after #" + number);
            }
        }
    }

    public static void main(String[] args) {
        Task target = new RealTask("A");
        Task w1 = new ObservedTask(target, "W1");
        Task w2 = new ObservedTask(target, "W2");

        System.out.println("[caller] " + w1.run("x"));
        System.out.println("[caller] " + w1.run("y"));
        System.out.println("[caller] " + w2.run("z"));
    }
}
~~~

Run:

~~~bash
javac PerWrapperLifecycleDemo.java
java PerWrapperLifecycleDemo
~~~

**Stdout:**

~~~text
[advice W1] before #1
[business] A x
[advice W1] after #1
[caller] A:x
[advice W1] before #2
[business] A y
[advice W1] after #2
[caller] A:y
[advice W2] before #1
[business] A z
[advice W2] after #1
[caller] A:z
~~~

### 12.1. Explanation

Both W1 and W2 delegate to the same target A, yet the `calls` field lives **inside each wrapper**. Therefore W1 reaches #2, while W2 starts at #1.

This is **per-wrapper**, not automatically per-target. If the policy requires a single state for A, you must ensure only one wrapper is used or provide a mechanism to associate shared state by target A.

### 12.2. Notes on finally and concurrency

`finally` runs when an operation leaves scope normally or exceptionally during normal unwinding. It is not guaranteed to run if the process is forcibly terminated or the operation never exits. If logging inside `finally` itself throws an error, it can also mask the original exception.

The `int calls` field in the example is not thread-safe. The demo uses sequential calls for deterministic stdout; unsynchronized `++calls` should not be used in multithreaded systems.

## 13. Java 17 Example #2: Registry Keyed by Exact Target Identity

Now two different proxies must access the same state if they point to **the same target object**. We use a synchronized **`IdentityHashMap`** to distinguish object identity from `equals`.

**This is plain Java simulating per-target association**, not an AOP engine weaving bytecode automatically. The registry uses strong references and requires explicit release.

Save as **PerTargetRegistryDemo.java**:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.IdentityHashMap;

public class PerTargetRegistryDemo {
    interface Job {
        String run(String value);
    }

    static final class JobImpl implements Job {
        private final String name;

        JobImpl(String name) {
            this.name = name;
        }

        @Override
        public String run(String value) {
            System.out.println("[business] " + name + " " + value);
            return name + ":" + value;
        }

        @Override
        public boolean equals(Object other) {
            return other instanceof JobImpl;
        }

        @Override
        public int hashCode() {
            return 17;
        }
    }

    static final class State {
        private int calls;

        synchronized int next() {
            return ++calls;
        }
    }

    static final class Registry {
        private final IdentityHashMap<Job, State> states =
                new IdentityHashMap<>();

        synchronized State stateFor(Job target) {
            State state = states.get(target);
            if (state == null) {
                state = new State();
                states.put(target, state);
            }
            return state;
        }

        synchronized void release(Job target) {
            states.remove(target);
        }

        synchronized int size() {
            return states.size();
        }
    }

    static Job wrap(Job target, String label, Registry registry) {
        return (Job) Proxy.newProxyInstance(
                Job.class.getClassLoader(),
                new Class<?>[] {Job.class},
                (proxy, method, args) -> {
                    int n = registry.stateFor(target).next();
                    System.out.println("[advice] " + label + " #" + n);
                    try {
                        return method.invoke(target, args);
                    } catch (InvocationTargetException e) {
                        throw e.getCause();
                    }
                }
        );
    }

    public static void main(String[] args) {
        Registry registry = new Registry();
        JobImpl a = new JobImpl("A");
        JobImpl b = new JobImpl("B");

        System.out.println("a.equals(b)=" + a.equals(b));

        Job a1 = wrap(a, "A", registry);
        Job a2 = wrap(a, "A", registry);
        Job b1 = wrap(b, "B", registry);

        System.out.println("[caller] " + a1.run("x"));
        System.out.println("[caller] " + a2.run("y"));
        System.out.println("[caller] " + b1.run("z"));
        System.out.println("registry size=" + registry.size());

        registry.release(a);
        System.out.println("registry size after release A="
                + registry.size());

        System.out.println("[caller] " + a1.run("again"));
        System.out.println("registry size end=" + registry.size());
    }
}
~~~

Run:

~~~bash
javac PerTargetRegistryDemo.java
java PerTargetRegistryDemo
~~~

**Stdout:**

~~~text
a.equals(b)=true
[advice] A #1
[business] A x
[caller] A:x
[advice] A #2
[business] A y
[caller] A:y
[advice] B #1
[business] B z
[caller] B:z
registry size=2
registry size after release A=1
[advice] A #1
[business] A again
[caller] A:again
registry size end=2
~~~

### 13.1. Why does A get #1 then #2?

Both proxies `a1` and `a2` share the same target object `a`. The registry looks up by the exact reference `a`, so both calls share State A.

`b` is a different object, gets State B, and starts at #1. This is the **per-target** behavior explicitly defined in the demo.

### 13.2. Why does `a.equals(b)` being true still create two states?

The `equals` method in the demo intentionally considers all `JobImpl` instances equal. However, A and B are not the same reference. `IdentityHashMap` uses **identity** rather than logical equality, thereby separating the two objects' states.

Overriding `equals` like this is solely to teach the distinction; it is not an equality pattern to use in real software.

### 13.3. Why does A run again with #1 after release?

`registry.release(a)` removes the old association, yet target `a` and proxy `a1` still exist. When `a1.run("again")` calls `registry.stateFor(a)`, a new State A is created, so the counter restarts.

Lesson: **release timing must match the usage lifecycle**, not merely the end of a single call. Releasing too early can cause a live object to be rebound to a fresh state and lose observation history.

### 13.4. Limitations of the registry demo

`IdentityHashMap` holds strong references to targets. Without release, targets and states can live longer than necessary. `synchronized` protects map operations and counter increments, yet does not automatically provide a safe release protocol when in-flight invocations exist. The handler only observes calls **going through the proxy**.

`Object` methods such as `equals`, `hashCode`, and `toString` on the proxy may be forwarded to the handler under Java Dynamic Proxy rules; the example only calls `run` on the proxy. A production handler must handle those methods separately and avoid recursion.

## 14. Identity Differs from Equality and Business ID

Three forms of identification are often conflated:

1. **Reference identity:** `a` and `b` are literally the same object; checked with `==`.
2. **Logical equality:** `a.equals(b)` is true according to the implementation.
3. **Business identity:** two objects may share the same account number, order number, or entity ID.

A per-object lifecycle based on reference identity treats two distinct instances as two objects, even if they share the same business ID.

If business logic requires shared state by entity ID, that is a **policy keyed by business identity**, which should not be called a per-object runtime instance. An ID might be reused or represented by multiple object copies across many requests.

## 15. Strong References and Memory Leaks

A singleton registry containing a map with strong keys can keep thousands of targets alive that are no longer used by the application:

~~~text
Registry
   |
   +---strong---> Target A
   |
   +---strong---> State A
~~~

The garbage collector cannot reclaim Target A if the Registry still holds a strong reference. This is easy to overlook when using per-target state.

It can be managed through explicit release, properly closed scopes, or a suitable weak association if supported by the tool or data structure. Do not assume the AOP engine automatically cleans up every per-object instance when the target is no longer used.

## 16. WeakHashMap Is Not Automatically a Weak Identity Map

Java's `WeakHashMap` uses **weak keys**, yet still compares keys by **`equals/hashCode`**. It differs from `IdentityHashMap`.

Be mindful that:

- Two objects with `equals=true` can still be merged into a single entry.
- The value may hold a strong reference back to the key itself, preventing the key from being collected.
- `WeakHashMap` is not thread-safe.
- GC does not run at deterministic times.
- An entry disappearing due to GC is not a reliable callback for closing resources.

If the requirement is weak association **by reference identity**, you need a dedicated structure with weak references, identity comparison, reclaimed-key handling, and thread safety, or a proven mechanism from the tool.

## 17. Garbage Collection Does Not Replace Close/Release

Do not rely on when a target or aspect instance is GC'd to:

- Close connections/sockets/files at a mandatory time.
- Guarantee writing a final audit record.
- Commit or roll back transactions.
- Immediately free quota-limited resources.
- Signal that an entire business operation has finished.

GC timing is non-deterministic. A resource requiring timely cleanup must have an explicit scope or close/release mechanism. A per-object aspect lifecycle addresses **state association**, not every kind of resource lifecycle.

## 18. Concurrency on the Same Target

Two threads calling target A concurrently can share the same aspect instance A.

~~~text
Thread T1: A.run("x")
Thread T2: A.run("y")
~~~

If aspect state holds `int calls` and uses unsynchronized `++calls`, the final count can lose updates. You can use `AtomicInteger` for simple counters or `synchronized`/locks for complex invariants.

Per-object **does not mean per-thread**. Each object having one state does not mean only one thread touches that state.

### 18.1. Synchronized does not solve all release races

One thread might fetch State A, another thread releases the mapping, and a third thread creates a new State A. Meanwhile, two states could be active for the same target.

If the contract requires strictly one state across all in-flight calls, you need lifetime management rules, shutdown coordination, or scope-level locking — not just `synchronized` on individual map lookup methods.

## 19. Nested Calls and Reentrancy

A target A can execute `outer` and then call `inner`:

~~~text
A.outer()
    -> A.inner()
~~~

If both are observed by advice on the same aspect A, storing `currentStartTime` or `currentArguments` in a simple aspect field will be overwritten by the inner call.

Therefore, use **local variables or a per-invocation context** for per-call data. Store only **aggregate counters** or long-lived state on aspect A, and protect updates as needed.

Reentrancy bugs can appear even on a single thread; they do not require multithreaded concurrency.

## 20. Self-Invocation and Proxy Limitations

With an interface proxy, the client calls `proxy.outer()`, the handler delegates to `target.outer()`; inside the target, calling `this.inner()` usually **does not pass through the proxy**.

~~~text
Client -> Proxy -> Target.outer()
                       |
                       +-> this.inner()
~~~

A per-target registry may work properly yet never see a separate advice invocation for `inner`.

A method-execution weaving mechanism can observe `inner` if the relevant code has been woven. A subclass proxy may have cases where virtual dispatch hits an override on the proxy instance. Thus, do not claim all self-invocations bypass every kind of AOP.

You must inspect the **join point model, dispatch, and runtime path**, not just the association map.

## 21. Pointcuts and Lifecycle Are Two Independent Layers

A per-target aspect instance does not mean every method of the target is observed by advice.

If the pointcut only selects `run(...)` while the target also has `getName()`, `getState()`, and `reset()`, unmatched calls do not automatically trigger advice invocations. A mechanism might also target method execution while a proxy only provides interception on interface calls.

If object A has not yet hit a join point matching the association pointcut, its aspect instance may **not yet be created** in a lazy model.

Do not use wildcard pointcuts to compensate for join point kinds the tool does not support: broad expressions do not turn constructor or field access into method interception.

## 22. Privacy and Long-Lived State Issues

A per-object aspect can live a long time and retain references to objects, arguments, or exceptions. That carries risks:

- Keeping sensitive data in the heap longer than necessary.
- Accidentally retaining an entire large object graph.
- Storing a `Throwable` carrying a stack trace or references to other objects.
- Using sensitive business IDs as metric labels.
- Confusing core business state with observation state.

Store minimal data such as counts, `aggregateDuration`, or normalized error codes. Arguments, exceptions, and timestamps **of the current call** should stay in a short-lived scope.

Do not use a per-object aspect to hide mandatory business rules behind a proxy boundary that can be bypassed.

## 23. How Many Times Can an Aspect Instance Be Re-Invoked?

Distinguish three counters:

- **Number of times the join point is selected and advice runs.**
- **Number of times continuation/proceed is called.**
- **Number of times the original body actually executes.**

An around advice can short-circuit without calling `proceed`. Another advice can retry the continuation when the mechanism permits. Hence, one advice invocation does not necessarily correspond to one original execution.

If a per-object aspect uses a counter to measure business activity, define **which event** is being counted, and check return values, exceptions, and multiple advice ordering.

## 24. Interaction of Multiple Aspects with Different Lifecycles

A single method execution can be observed by:

~~~text
Singleton Metrics Aspect
     |
Per-target Counter Aspect
     |
Control-flow Trace Aspect
     |
Original method
~~~

This diagram shows an illustrative order, not a default order across AOP systems.

The singleton aspect may measure total invocations, per-target keeps separate A/B statistics, and control-flow holds a request's correlation context. When an outer around advice short-circuits, inner advice may not run and an association might not even be created.

Do not infer how many aspect instances were created from how many times advice appears without verifying instantiation policies and nesting.

## 25. Per-Object Lifecycle Test Matrix

| Scenario | Verification expectation |
|---|---|
| A called twice | Same State A is reused |
| B called first time | Independent State B, starting at 1 |
| Two proxies for same target A | Shared or separate state matching design |
| Two targets `equals=true` but different identity | If identity is required, two states must exist |
| Object has not matched association join point | Is lazy instance created at the right moment? |
| Release then call A again | Reassociation/reset matches contract |
| A called concurrently | Counters/invariants are not corrupted |
| A has nested calls | Per-invocation context is not overwritten |
| Caller calls target directly | Coverage matches actual proxy/weaver |
| Self-invocation | Independent join point present or absent per model |
| Exception from target body | Advice does not swallow or alter error unintentionally |
| Object no longer used | Association does not keep alive forever if reclamation is expected |

Unit tests for a registry only prove **association logic**. Integration tests with the real AOP tool are needed to prove **join point coverage**.

## 26. Common Mistakes

**Mistake 1 — New state per call:** every invocation starts at 1; that is per-call, not per-target.

**Mistake 2 — Shared static variable:** A and B share the same counter even though separate numbers are needed.

**Mistake 3 — Confusing proxy identity with target identity:** two proxies for the same target still get two sets of state.

**Mistake 4 — HashMap instead of IdentityHashMap:** two logically equal objects get merged contrary to semantics.

**Mistake 5 — Treating WeakHashMap as a weak-identity map:** weak keys do not change equality semantics.

**Mistake 6 — Strong-key registry without cleanup:** keeps objects alive and causes memory leaks.

**Mistake 7 — Relying on GC to close resources:** has no guaranteed timing.

**Mistake 8 — `currentStartTime` as a shared aspect field:** concurrent or nested calls overwrite it.

**Mistake 9 — Releasing while in-flight calls remain:** two different states can exist simultaneously for a window.

**Mistake 10 — Confusing `this` and `target`:** caller association differs from receiver association.

**Mistake 11 — Forgetting paths that bypass the proxy:** missing advice invocations even though business logic ran.

**Mistake 12 — Assuming the aspect is created with the target constructor:** models may create lazily on qualifying join points.

**Mistake 13 — Retaining raw arguments and Throwables indefinitely:** sensitive data and object graphs stay alive too long.

**Mistake 14 — Using a per-object aspect as the sole security barrier:** pointcuts or weaving paths may not cover every required entry point.

## 27. Performance and Aspect Instance Count Considerations

If an application has a few long-lived objects, per-object state is usually straightforward. If there are hundreds of thousands of short-lived objects, associating a state with each object can create substantial overhead:

- Allocating new states and looking up mappings.
- Synchronization in the registry.
- Retention of targets and associated data.
- GC, heap footprint, and cleanup.
- Excessive cardinality in logging/metrics.
- Extra overhead on high-frequency methods.

Do not use per-object when only a shared counter by operation kind is needed. Conversely, if requirements genuinely call for independent per-target state, do not replace it with a global singleton merely because it is cheaper.

You can measure live association count, state creation rate, heap/GC pressure, contention, and the discrepancy between business call count and advice count.

## 28. Design Process for a Per-Object Aspect

1. Clearly identify which runtime object the state belongs to.
2. Compare per-object against singleton, per-type, and per-call.
3. Identify join points supported by the tool.
4. Identify `this`/`target`/proxy identity according to the model.
5. Choose the pointcut condition that triggers association.
6. Decide whether instances are created eagerly or lazily.
7. Identify which advice reuses the state.
8. Determine the registry structure or AOP instantiation mechanism.
9. Define cleanup/release lifecycle and garbage collection behavior.
10. Separate aggregate state from per-invocation context.
11. Design for concurrency, nested calls, and release while active.
12. Test two proxies sharing the same target.
13. Test `equals=true` with distinct object identities.
14. Test paths bypassing proxies/weaving.
15. Ensure observational advice does not unintentionally alter return values or exceptions.
16. Measure runtime cost and document unguaranteed limits explicitly.

## 29. Self-Check Questions

### Question 1: Two proxies for the same target

P1 and P2 both wrap A, with each proxy holding its own counter. After one call through each proxy, is target A's counter guaranteed to be 2 in a shared state?

**Answer:** no. P1 could be 1 and P2 could be 1; that is per-wrapper.

### Question 2: Equals and identity

A and B are created separately, yet `equals` returns true. If the lifecycle is keyed by reference identity, do they share state?

**Answer:** no. `IdentityHashMap` helps model that distinction.

### Question 3: Aspect initialized at target `new`

Must every per-object aspect instance appear as soon as the target object is constructed?

**Answer:** no. Many models can instantiate lazily when a qualifying join point matches.

### Question 4: Strong-key registry

A singleton registry holds targets as strong keys. Without release, can targets be kept alive?

**Answer:** yes. The registry holds references to the targets.

### Question 5: Two threads and one counter

Two threads concurrently update an `int calls` field with `++calls`. Is it guaranteed to increment twice?

**Answer:** no. Proper atomic or synchronized primitives are required.

### Question 6: Per-this and per-target

A method-call join point has caller C and target T. Are per-this and per-target guaranteed to select the same object?

**Answer:** no. It depends on the join point model.

### Question 7: Self-invocation

A proxy wraps `A.outer()`, and inside the target it calls `this.inner()`. No inner advice is seen; does that mean `inner` definitely did not run?

**Answer:** no. It may be an internal call not going through the proxy.

### Question 8: Asynchronous timing

Advice measures time from method entry until the method returns a future. Is this the actual completion time of the work?

**Answer:** no. A task completion boundary is needed if measuring the work's full lifecycle.

### Question 9: Cleanup via GC

Should we rely on a per-object aspect being GC'd to close a transaction on time?

**Answer:** no. GC has no deterministic timing; mandatory cleanup requires an explicit mechanism.

### Question 10: Singleton vs. per-target

A singleton with a per-target map can produce per-target counts. Can we claim it is equivalent to every per-target instantiation semantic in AOP?

**Answer:** no. You must verify association timing, APIs, identity, cleanup, pointcuts, and concurrency.

## 30. Conclusion

**A per-object lifecycle** is the association of state or an aspect instance with **a specific object**, within the bounds actually supported by the AOP tool. It does not mean one instance per call, one instance per proxy, or one instance per thread.

To implement it properly, distinguish three separate layers:

1. **Join point kind and pointcut:** which occurrences are selected?
2. **Interception path:** do calls actually go through the proxy or woven code?
3. **Association and lifecycle:** is state bound by `this`, `target`, proxy, or another identity; when is it created, reused, and released?

Per-object state can be valuable for object-specific metrics or policies, yet brings responsibilities regarding concurrency, reentrancy, strong/weak references, memory leaks, and cleanup. By understanding these boundaries, designers can choose between built-in per-object mechanisms from the tool and a registry/decorator solution with an explicit contract, rather than relying on the assumption that “every object automatically gets an aspect.”

**The question to answer when reviewing a design:** *“Which object does this aspect instance belong to, which event creates that association, which calls may reuse the state, and what ensures the association neither lives too long nor disappears too early?”*
