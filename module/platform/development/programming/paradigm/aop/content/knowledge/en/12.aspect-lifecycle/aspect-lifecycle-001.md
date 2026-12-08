# Shared Aspects and Context-Created Aspects

## 1. Why Does the Aspect Lifecycle Matter?

In **Aspect-Oriented Programming (AOP)**, an *aspect* encapsulates **pointcuts** and **advice** for a cross-cutting concern: logging, auditing, timing, tracing, access control, or error observation. When a join point is selected and advice executes, we usually focus on what the advice *does*. Yet there is another design-defining question:

**Which aspect instance is this advice running on? How long does that instance live, and which executions share its state?**

An aspect can be shared across an entire AOP scope, or have multiple instances bound to **objects, control flows, processing sessions, or individual interceptions**. This choice directly affects:

- **State:** where are counters, caches, correlation IDs, and temporary data stored?
- **Concurrency:** how many threads or tasks can access a single instance simultaneously?
- **Isolation:** can information from one object or request leak into another?
- **Lifecycle:** when is an instance created, how long is it reused, and how is it released?
- **Performance:** instantiation cost, association lookup, synchronization, GC, and retention.
- **Semantics:** do two identical join points share the same advice state or not?

**Core principle:** *the lifecycle of an aspect instance does not necessarily match the lifecycle of the target, proxy, thread, request, or a single method call*. To reason accurately, you must identify the **instantiation model** actually supported by the AOP tool and the application architecture.

> **Scope:** This article explains foundational and advanced AOP in general. Common terms such as *singleton aspect*, *per-object*, *per-target*, *per-control-flow*, and *per-invocation* are used as analytical models. Some tools provide named instantiation policies with their own syntax; others offer only shared aspects or require building scopes manually. There is no single mandatory pointcut syntax or aspect creation mechanism across all AOP engines.

## 2. Distinguishing Aspect Type, Aspect Instance, and Advice Invocation

Three concepts are very easy to confuse:

1. **Aspect type:** the definition containing advice, pointcuts, and helper fields/methods. It is like a behavioral blueprint.
2. **Aspect instance:** a concrete object holding the **instance state** of the aspect type. There may be one or many such objects.
3. **Advice invocation:** a single execution of advice at a matched join point. **Multiple executions** may use **the same aspect instance**, or each may use a different instance depending on the chosen model.

```text
Aspect type: AuditAspect
       |
       +------ instance #A ------> advice run 1
       |                       \--> advice run 2
       |
       +------ instance #B ------> advice run 3
```

Therefore, seeing a log appear three times **does not prove** that three aspect instances were created. Conversely, an aspect instance may exist for a long time without running any advice because no matching join point has occurred.

### Where do fields live?

```java
// Conceptual illustration; not a standalone Java program.
final class CounterAspect {
    private int count;

    void before() {
        count++;
    }
}
```

`count` is an **instance field**. If a single `CounterAspect` is shared, all calls routed to that object mutate the same field. If each target has its own aspect, each object has its own field. However, a **`static` field** remains class-level state within the corresponding class identity / class loader scope, and is not automatically isolated per aspect instance.

Consequently, switching from singleton to per-target **does not isolate a static mutable field** accessed by all instances.

## 3. Overview of Lifecycle Models

| Model | Unit of state sharing | Typical lifetime | What to watch out for |
| --- | --- | --- | --- |
| **Shared aspect** | Many join points/targets within one shared instance | Matches the defined manager/weaver/runtime scope | Concurrency, state leakage, actual scope of “shared” |
| **Per target object** | Each target has its own aspect instance | Tied to target association or registry | Multiple callers/threads can still use the same target |
| **Per object bound at join point** | Each object bound according to engine semantics | Tied to the object and matching join point set | `this` and `target` may differ |
| **Per control flow** | Each dynamic flow starting at a root join point | From flow entry to flow exit | Reentrancy, recursion, async/thread boundaries |
| **Per invocation/join point occurrence** | Each interception gets its own aspect/state | Roughly one advice/chain execution | Allocation cost, no state accumulation across calls |
| **Per task/request/session** | A business scope defined by the application/runtime | Matches the task/request/session | Must have clear carrier, propagation, and cleanup |
| **Per type/class** | One aspect instance per selected type | Matches runtime class/loader and association | Type identity, inheritance, class loader/reload |

These are **design possibilities**, not a guaranteed feature list in every tool. An engine that supports per-object without supporting per-flow is still valid AOP. A proxy handler can also hold a field referencing a singleton aspect or a per-target aspect provider.

### A single call may involve multiple state scopes

For example, request R calls target T on thread W, where the target is invoked through proxy P. The system may simultaneously have:

- A singleton aspect recording overall metrics.
- An aspect instance bound to T.
- A trace context bound to R.
- A temporary timing state created for the current call.

**You do not need to pick a single lifecycle model for the entire application.** What matters is identifying which data belongs to which scope and avoiding mixing state of fundamentally different natures.

## 4. Shared Aspect: One Instance for Many Interception Points

A **shared aspect** uses the same instance to handle many join points within a managed scope. Simple case:

```text
                   Aspect: SharedAudit #1
                   /         |         \
                  v          v          v
Target A.save()    Target B.save()    Target C.delete()
```

Advice executions at A, B, and C may all invoke methods on the `SharedAudit #1` instance. This lifecycle fits well when advice:

- **Does not hold mutable request data** in instance fields.
- Behaves almost like a pure function: takes metadata/arguments/context and emits a result.
- Has caches/metrics **designed for sharing** and properly synchronized.
- Holds immutable dependencies to a thread-safe logger, metrics sink, or policy provider.
- Does not need to remember “the previous call on this specific target” via instance fields.

### “Shared” does not necessarily mean one instance for the entire JVM

A program may have multiple:

- Class loaders defining the same aspect type in different domains.
- Independent weavers or proxy providers.
- Different module layers or plugin generations.
- Separate runtime scopes for a test, application, or plugin.
- Instances manually created by the author via `new` outside the aspect provider mechanism.

Therefore, a “singleton aspect” must specify **which singleton scope** it belongs to. You should not assume as an axiom that “only one aspect object exists across the entire process” when the architecture involves multiple loaders or managers.

### Correct example when stateless

```java
// Illustrative code: example of a stateless advice.
final class LoggingAspect {
    void before(String operationName) {
        System.out.println("begin " + operationName);
    }
}
```

If the instance only contains logic and safe dependencies, it can be shared with low risk. `operationName` itself is a **local variable per call**, not stored in a shared field.

## 5. Stateful Shared Aspect: Risks of Races and Data Mixing

Consider:

```java
// UNSAFE if one instance is used concurrently without synchronization.
final class UnsafeAspect {
    private String currentRequestId;
    private int count;

    void before(String requestId) {
        currentRequestId = requestId;
        count++;
    }

    void after() {
        System.out.println(currentRequestId);
    }
}
```

Two threads can interleave:

```text
Thread A: before("REQ-A") -> currentRequestId = REQ-A
Thread B: before("REQ-B") -> currentRequestId = REQ-B
Thread A: after()         -> reads REQ-B  [WRONG]
```

This does not necessarily crash immediately; it is a **data race** and **logical cross-request contamination**. `count++` is also a read-modify-write operation, not an atomic increment for shared mutable state.

**A shared aspect is unsuitable for holding per-call data in an unscoped instance field.** To store temporary data, prefer:

- Local variables inside an around advice wrapping the call.
- Advice parameters or an immutable context passed explicitly.
- Invocation-bound state if supported by the tool.
- Thread/task context with an explicit carrier and cleanup if implicit propagation is truly needed.
- Concurrency primitives suited for **genuinely shared state**, such as `AtomicLong` or `LongAdder` for certain kinds of counting.

### An atomic counter does not fix request mix-ups

Changing `count` to `AtomicInteger` can solve lost updates on the counter, but **does not** solve `currentRequestId` being overwritten across calls. Thread safety must consider **all data invariants**, not just a single increment.

### Sometimes the right scope is simply a local variable

For a timing concern:

```java
// Around logic illustration; proceed() is a hypothetical tool API.
long startNanos = System.nanoTime();
try {
    return proceed();
} finally {
    recordDuration(System.nanoTime() - startNanos);
}
```

`startNanos` is a local variable per invocation, so even with a shared aspect instance, each distinct execution has its own local state. This is usually simpler than creating a new aspect instance just to store the start timestamp.

## 6. Per-Target Aspect: One Instance Bound to a Target Object

Another model creates or selects a **dedicated aspect instance for each matching target object**.

```text
Target A ------> Aspect[A] ---- calls of A
Target B ------> Aspect[B] ---- calls of B
Target C ------> Aspect[C] ---- calls of C
```

For each target, the aspect can hold:

- A counter of how many times the target has been called.
- A local cache for **that specific target**.
- Precomputed metadata from the target's configuration or type.
- Target-specific observation state.
- Resources tied to the target's lifecycle, if cleanup is properly designed.

### State is isolated per object, not per request

If two threads both call **Target A**, they **still share Aspect[A]**. Per-target **does not make state automatically thread-safe**.

If one request processes multiple targets A and B, it **does not automatically get a single shared per-request aspect instance**. Conversely, if a target is reused across many requests, the aspect bound to that target also lives across many requests. **Per-target ≠ per-request**.

### Association: use identity or equals?

Two target objects may return `true` from `equals()` yet still be two distinct instances. If the goal is **one dedicated aspect per object identity**, a `HashMap<Target,Aspect>` based on `equals/hashCode` can accidentally merge two instances.

An **object identity** binding model must use identity semantics, such as `IdentityHashMap` in a sequential demo; in multithreaded systems, an appropriate identity-aware and thread-safe solution is required.

**Do not treat objects “with the same customer ID” as the same target instance.** Business identity and object identity are two different concepts.

## 7. “Per this” and “per target”: Do Not Equate Them

Some AOP models allow binding an aspect instance to **the object bound as `this`** or **the object bound as `target`** at matching join points.

These two context variables depend on the join point kind and the engine:

- **`this`:** typically refers to the object *within whose context* the join point is occurring.
- **`target`:** typically refers to the receiver/target object of the call or execution.

In certain method call scenarios, the **caller object** and **callee receiver** are two different objects; in certain execution join points, they may be the same executing object. With static contexts, constructors, reflective invocations, or proxies, semantics also depend on the engine's join point model.

Conceptual example:

```text
OrderWorkflow.submit()
     |
     +---- call ----> PaymentService.charge()
          caller object: OrderWorkflow
          target object: PaymentService
```

If the AOP mechanism interprets `this` as the caller context of a **method call join point**, and `target` as the receiver `PaymentService`, “per-this” and “per-target” can produce **two different association schemes**.

**Do not assume a per-object syntax always binds to the target class.** Read the exact binding semantics supported by the engine for each join point kind.

### Is a corresponding aspect created immediately whenever an object is created?

Not necessarily. Some models create the aspect **when the first qualifying join point occurs**, rather than right when the target constructor runs. An object that never passes through the pointcut may **have no aspect instance created at all**. This directly relates to memory footprint and “first-time” semantics.

## 8. Per-Control-Flow Aspect: per-control-flow

**Dynamic control flow** is an ongoing execution chain, such as a call to `Checkout.placeOrder()` and the methods synchronously invoked inside it. Some engines provide aspect instance creation **for each entry into a selected control flow**.

```text
Flow #1: checkout(orderA)
  AspectFlow #1
     -> validate()
     -> reserve()
     -> charge()

Flow #2: checkout(orderB)
  AspectFlow #2
     -> validate()
     -> reserve()
     -> charge()
```

AspectFlow #1 and #2 separate state by **flow entry**, not by target or by thread name itself. What “start” and “end” of a flow mean is determined by the pointcut condition and the engine.

### Flow resides on the synchronous stack

A dynamic control flow typically relies on the active call stack/invocation relationship. If `checkout` submits a `Runnable` to an executor, the worker stack is **different** from the caller stack. You cannot assume the caller flow's aspect instance **automatically transfers** to the worker.

To preserve task/request state across async boundaries, you must design **context propagation** or a dedicated scope API. That is different from the engine natively supporting per-control-flow at synchronous join points.

### Nested flows and recursion

If a root flow calls itself or opens a sub-flow:

```text
checkout(A)            -> Aspect flow A
   |
   +-- checkout(B)     -> Aspect flow B ? or still A ?
   |
   +-- return
```

The answer depends on the tool's **exact instantiation rules** (for instance, distinguishing conditions that include vs. exclude the flow-opening join point itself) and how nested scopes are managed. Do not automatically assume every call with the same name creates a new aspect, nor assume there is only one aspect for the entire recursion.

A proper design should specify:

1. Which join point **initiates** the flow?
2. Which instance do **inner** join points use?
3. When flows nest, does the aspect instance stack layer separately?
4. How do normal return, throw, or cancellation handle cleanup?
5. Does it propagate across threads/tasks or not?

### `per-control-flow` does not mean `ThreadLocal`

An engine might use a thread-attached structure to manage the flow stack, but the **semantics** are *per-flow-entry scope*. `ThreadLocal` is an API for storing values **per thread**; a thread pool can run many sequential flows, and one thread can hold multiple nested scopes. Simply doing `ThreadLocal.set(new Aspect())` without push/pop/restore per flow is insufficient for a proper per-control-flow model.

## 9. Per-Invocation Model: per-invocation

Some systems allow **dedicated state per advice invocation**; if desired, a new handler object can be created for each interception.

```text
Service.process("A") -> Aspect #1 -> state #1
Service.process("B") -> Aspect #2 -> state #2
Service.process("C") -> Aspect #3 -> state #3
```

Advantages:

- Mutable per-call data is not shared with other calls unless it points to a shared resource.
- Simple lifetime within a synchronous advice: create → use → drop reference.
- Suitable for small work state, chain state, or conditions lasting only for one `proceed`.

Trade-offs:

- Allocation and initialization overhead if done very frequently.
- Caches do not accumulate across calls.
- May create many unnecessary instances if a stateless aspect could have been shared.
- A per-invocation object **does not automatically isolate shared dependencies** or mutable target objects.

**You do not always need to create a new aspect to get fresh local state.** A shared around advice with local variables often achieves the same invocation isolation without allocating a whole aspect instance every time.

## 10. Per-Request, Per-Session, or Per-Task Aspect: Context-Managed Scope

In layered applications, developers sometimes want “one aspect instance per request.” This is a **business scope model**, which does not necessarily match an instantiation kind provided by the AOP engine.

```text
Request R1
   -> Task A (thread #1)
   -> Task B (thread #3)
   -> callback (thread #2)

Request R2
   -> Task C (thread #1)
```

One request can hop across multiple threads; one thread can handle multiple requests sequentially. Therefore:

**Per request ≠ per thread; per task ≠ per thread; stack-based per flow ≠ async per request.**

If you want per-request aspect state, you need to:

- Define **request identity** and its start/end lifecycle.
- Create/register aspect state in a **context carrier** or scope manager.
- Explicitly propagate context across executors/callbacks/messages if needed.
- Restore the previous context on workers and clean up in `finally`.
- Handle cancellation, exceptions, timeouts, and retries.
- Prevent thread pools from retaining old request state into new tasks.

### A security warning

Do not put an entire session or credentials into a shared aspect field for “convenient access.” An aspect reading identity from an authenticated context at a required boundary **does not mean** that context itself guarantees authorization. You must prevent cross-request metadata leaks and enforce access control at trusted boundaries.

## 11. Runnable Java 17+ Example: Shared, Per-Target, and Per-Invocation

This example uses **Java Dynamic Proxy** to simulate a small AOP mechanism using only Java SE. Each proxy takes a **`Supplier<AspectState>`** to decide which aspect instance is used **at interception time**.

We sequentially implement:

1. **Shared:** two proxies for two targets use **the same `AspectState`**.
2. **Per-target:** each target has **its own state**, looked up by object identity.
3. **Per-invocation:** each time the handler is invoked, **a new state** is created.
4. **Raw target and self-invocation:** illustrates where proxy advice **has no chance to run**.

There is no full pointcut DSL in the demo; the handler simulates before advice for methods going through the proxy. The demo **does not claim every AOP tool natively supports these exact three policies**. It demonstrates cleanly separating **aspect state lifecycle** from **target/proxy lifecycle**.

### 11.1. File `AspectScopeDemo.java`

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.function.Supplier;

public class AspectScopeDemo {

    interface Service {
        String process(String value);
        String outer(String value);
    }

    static final class Target implements Service {
        private final String id;

        Target(String id) {
            this.id = id;
        }

        @Override
        public String process(String value) {
            System.out.println("target[" + id + "].process " + value);
            return "ok:" + id + ":" + value;
        }

        @Override
        public String outer(String value) {
            System.out.println("target[" + id + "].outer " + value);
            // this points to Target: the internal call bypasses the proxy wrapper.
            return this.process(value + "!");
        }
    }

    static final class AspectState {
        private final String name;
        private int count;

        AspectState(String name) {
            this.name = name;
        }

        void before(String event) {
            count++;
            System.out.println(
                    "advice[" + name + "] #" + count + " " + event);
        }
    }

    static Service wrap(
            Service target,
            Supplier<AspectState> aspectProvider) {
        return (Service) Proxy.newProxyInstance(
                Service.class.getClassLoader(),
                new Class<?>[] { Service.class },
                (proxy, method, arguments) -> {
                    AspectState aspect = aspectProvider.get();
                    aspect.before(
                            method.getName() + ":" + arguments[0]);
                    return callTarget(method, target, arguments);
                }
        );
    }

    static Object callTarget(
            Method method, Service target, Object[] arguments)
            throws Throwable {
        try {
            return method.invoke(target, arguments);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    public static void main(String[] args) {

        Target a = new Target("A");
        Target b = new Target("B");

        System.out.println("== shared ==");
        AspectState shared = new AspectState("shared");
        Service sharedA = wrap(a, () -> shared);
        Service sharedB = wrap(b, () -> shared);

        System.out.println("caller " + sharedA.process("a1"));
        System.out.println("caller " + sharedB.process("b1"));
        System.out.println("caller " + sharedA.outer("a2"));

        System.out.println("== per-target ==");
        // The demo runs sequentially, so IdentityHashMap suffices to illustrate
        // distinguishing two target instances. Do not use as a concurrent map.
        Map<Service, AspectState> perTarget = new IdentityHashMap<>();

        Service scopedA = wrap(a, () -> perTarget.computeIfAbsent(
                a, ignored -> new AspectState("target-A")));
        Service scopedB = wrap(b, () -> perTarget.computeIfAbsent(
                b, ignored -> new AspectState("target-B")));

        System.out.println("caller " + scopedA.process("a3"));
        System.out.println("caller " + scopedA.process("a4"));
        System.out.println("caller " + scopedB.process("b2"));

        System.out.println("== per-invocation ==");
        Service eachCall = wrap(
                a, () -> new AspectState("invocation"));

        System.out.println("caller " + eachCall.process("a5"));
        System.out.println("caller " + eachCall.process("a6"));

        System.out.println("== raw ==");
        System.out.println("caller " + a.process("a7"));
    }
}
```

Run with **JDK 17 or later**:

```bash
javac -encoding UTF-8 AspectScopeDemo.java
java AspectScopeDemo
```

**Expected standard output:**

```text
== shared ==
advice[shared] #1 process:a1
target[A].process a1
caller ok:A:a1
advice[shared] #2 process:b1
target[B].process b1
caller ok:B:b1
advice[shared] #3 outer:a2
target[A].outer a2
target[A].process a2!
caller ok:A:a2!
== per-target ==
advice[target-A] #1 process:a3
target[A].process a3
caller ok:A:a3
advice[target-A] #2 process:a4
target[A].process a4
caller ok:A:a4
advice[target-B] #1 process:b2
target[B].process b2
caller ok:B:b2
== per-invocation ==
advice[invocation] #1 process:a5
target[A].process a5
caller ok:A:a5
advice[invocation] #1 process:a6
target[A].process a6
caller ok:A:a6
== raw ==
target[A].process a7
caller ok:A:a7
```

### 11.2. Reading the shared branch

`sharedA` and `sharedB` wrap **two different targets**, yet `aspectProvider.get()` always returns **the same `shared`**. Thus, the count goes **#1, #2, #3** — it does not reset when switching targets.

However, in `sharedA.outer("a2")`:

- The handler sees `outer` and increments the shared count to #3.
- Target A executes `outer`.
- Target internally calls `this.process("a2!")`.
- The internal call **does not go through the proxy wrapper**, so it **does not add** a line `advice[shared] ... process:a2!`.

Therefore **aspect lifecycle** and **proxy coverage** are two independent axes. Sharing an aspect does not enable a proxy to observe internal method executions inside the target.

### 11.3. Reading the per-target branch

`perTarget` is an `IdentityHashMap` to simulate association by **object identity**. On the first call through `scopedA`, `computeIfAbsent` creates `AspectState("target-A")`. The next call on target A reuses that instance, making the count **#2**. Target B gets its own instance, so its count starts at **#1**.

The demo uses this map **on a single sequential thread**. `IdentityHashMap` is **not thread-safe** and is not a direct implementation recommendation for a multithreaded AOP runtime. In production, you need a scope manager with proper lifecycle, synchronization, and memory retention avoidance strategies.

### 11.4. Reading the per-invocation branch

The supplier creates `new AspectState("invocation")` **each time the handler runs**. Because each newly created state has an initial count of 0, both calls print **#1**. No state accumulates between the two `process` calls.

### 11.5. Reading the raw branch

`a.process("a7")` goes directly to the target without passing through any proxy. Thus, even though target A had shared, per-target, and per-invocation proxies, **the raw call uses none of the aspect states from those three proxies**.

Wrapping a target **does not mutate the target itself** into a proxy and does not revoke existing raw references.

### 11.6. Illustrated per-target model, not automatic AOP

`IdentityHashMap` in the example is a **manually written scope registry**, not a mandatory standard instantiation mechanism. An AOP engine that supports per-object may manage association, GC, and cleanup differently, or create an instance only when a pointcut matches for the first time. The example only illustrates **the consequence of the same target using the same aspect state**.

## 12. Testing Lifecycles: Advice Count Is Not Aspect Instance Count

You can add logging to the `AspectState` constructor to count created objects. However, you should separate two metrics:

1. **Aspect instance created:** an aspect object is created.
2. **Advice invocation count:** how many times advice has executed.

For the program above:

| Scope | Instances serving the demo calls | Advice invocations |
| --- | ---: | ---: |
| Shared | 1 | 3 |
| Per-target | 2 | 3 |
| Per-invocation | 2 | 2 |
| Raw call | 0 new aspect instances used | 0 |

The table counts only the behaviors in the corresponding demo section. The `AspectState` object itself can be initialized earlier, at lookup time, or at interception time depending on how the provider is written. **Do not equate “logged 3 times” with “created 3 aspects.”**

### State lifecycle and target lifecycle differ

Target A is created **before** both the per-target and per-invocation proxies. A's per-target aspect is only created **when the Supplier is called for the first time**. A natively per-target engine may have creation semantics at a different point; you must read the tool's contract rather than inferring from an example.

## 13. When Is an Aspect Instance Created?

Common possibilities:

- **Eager:** the aspect instance is created when the AOP system initializes.
- **Lazy first-match:** the instance is created when the first matching join point occurs.
- **On object association:** the instance is bound to the target when the object is registered/initialized or on the first match.
- **On flow entry:** created when a dynamic control flow begins.
- **On invocation:** created on every advice invocation.
- **On explicit scope begin:** the application opens a request/task scope and creates state.

The key distinction is:

**Time target object is created ≠ time pointcut matches ≠ time aspect is created ≠ time advice runs.**

If aspect initialization has side effects — opening connections, registering listeners, reading config — the eager/lazy choice matters. An aspect created on first match whose target is never called will not trigger that initialization side effect. Conversely, eager initialization may run even if the pointcut never matches.

### Avoid heavy side effects in aspect constructors

A shared aspect may be long-lived, but should not rely on its constructor to automatically open resources without a closing mechanism. A per-invocation aspect can create many instances, so an expensive constructor causes heavy overhead.

It is better to design dependencies/resources with separate ownership and lifecycles: **who allocates, who uses, who closes**, rather than assuming all resources live as long as the aspect.

## 14. When Is an Aspect Instance Destroyed?

Java uses garbage collection based on reachability. **There is no mandatory standard aspect instance destruction callback across all AOP models.** A target-bound aspect can be kept alive for a long time if a registry holds a strong reference to the target or aspect.

Typical cases:

- Shared aspects typically live until the scope manager/provider no longer holds them.
- Per-target aspects can live alongside the target if the association allows them to be GC'd together.
- Per-invocation aspects can be GC'd after the call and all related references end.
- Per-control-flow aspects can become unreachable when the flow ends and the scope stack is cleared.
- Per-request aspects can be retained if context is stored in a thread pool or uncleaned callback.

**The logical end of a scope does not mean the object is immediately GC'd.** GC is not a mechanism that guarantees immediate cleanup of file handles, transactions, or connections.

### Weak references and memory leaks

A per-target registry using a strong `HashMap<Target,Aspect>` can keep both targets and aspects alive indefinitely when the application no longer uses the targets. `WeakHashMap` can be useful in some cases, yet:

- It uses `equals/hashCode` semantics rather than automatically becoming a weak identity map.
- If **the aspect value holds a strong reference back to the target**, the weak key may still fail to be collected as expected due to the reference path through the map value.
- Concurrency and scope consistency still require separate design.
- An AOP engine may manage association/GC in ways not based on an ordinary map.

Do not pick `WeakHashMap` merely thinking “weak stops all leaks.” You must inspect the **reference graph** and system-wide lifetimes.

## 15. Reentrancy: Same Aspect Called Nestedly

**Reentrancy** occurs when an advice or target call causes the same aspect to participate in another join point **before the previous invocation finishes**. This is not necessarily multithreaded concurrency.

```text
Thread A:
  Aspect.before(method A)
      |
      +--> call method B
              |
          Aspect.before(method B)
      |
  Aspect.after(method A)
```

With a shared aspect, all nested calls can access the same instance. If advice uses a `currentOperation` field to store temporary state, call B overwrites it right on **the same thread** — the bug still happens even without a thread race.

### A solution: invocation-stack-scoped state

- Advice local variables if the code wraps the entire invocation.
- Flow-scoped state stack with push/pop and `finally`.
- Context object explicitly attached to the join point chain if the engine supports it.
- Avoid a global “current advice call” field on a singleton.

**Thread-safety does not mean reentrancy-safety.** A `synchronized` method can reacquire the lock during a same-thread recursive call, yet the “current operation” state can still be logically overwritten. Locks do not replace a proper scope model.

## 16. Concurrency: Per-Target Can Still Be Accessed in Parallel

A singleton target used by multiple threads:

```text
Thread 1 --> Target X --> Aspect[X]
Thread 2 --> Target X --> Aspect[X]
Thread 3 --> Target X --> Aspect[X]
```

Although Aspect[X] is **not shared with Target Y**, it is **still shared among the three threads** if they all access X. If it holds a non-atomic mutable counter, lost updates still occur.

Conversely, per-invocation state created for each handler execution can isolate its own fields, but target X can still have races. **Aspect lifecycle does not make the target thread-safe.**

### Choosing concurrency primitives by data semantics

| State to manage | Common suitable approach | Limitations |
| --- | --- | --- |
| Total invocation metrics | `LongAdder` or atomic counter | Does not resolve correlation across multiple fields |
| Shared configuration | Immutable snapshot; safe publication | Reloads must have consistent semantics |
| Shared cache | Concurrent map / dedicated cache | Loader, eviction, TTL, and initialization can race |
| Per-invocation data | Local variable / invocation context | Does not automatically cross async boundaries |
| Per-target data | Per-object association + proper synchronization | Multiple threads can still share the target |
| Per-request data | Explicit context + propagation | Requires clear cleanup, access rights, and lifetime |

**Do not use `volatile int count` expecting `count++` to be atomic**: volatile guarantees certain visibility/ordering properties, but the increment remains a contendable read-modify-write operation.

## 17. Can a Shared Aspect Hold a Cache?

Yes, if the cache **truly belongs to a shared scope**, keys sufficiently distinguish contexts, and access is thread-safe.

For example, a metadata cache keyed by method signature/type is often reusable across invocations. However, **request-dependent business results** should not be cached by method name alone.

### The cache key is part of the scope

If a per-target aspect caches in a `lastResult` field, two calls on the same target with different arguments may return wrong data. If a shared aspect caches by `methodName`, multiple targets with same-named methods get conflated.

A correct cache must consider:

- **Object identity or business identity?**
- Method overloads and signatures.
- Arguments/values affecting the result.
- Request/tenant/permission context if applicable.
- Config version, type loader/module, class generation.
- TTL, invalidation, memory bounds, and concurrency.

**Aspect lifecycle is one dimension of cache lifetime, not a substitute for cache correctness.**

## 18. Static State and Shared Dependencies “Puncture” the Scope

Suppose each target has its own aspect instance:

```java
// Illustrative code:
final class PerTargetAspect {
    private static final java.util.List<String> GLOBAL_EVENTS =
            new java.util.ArrayList<>();

    void before(String name) {
        GLOBAL_EVENTS.add(name);
    }
}
```

Different instances still share **the same `GLOBAL_EVENTS`** within the same class identity. Moreover, `ArrayList` is not thread-safe for concurrent operations. Thus, a “per-target aspect” does not prevent cross-target data mixing if state is kept in static fields or mutable singleton dependencies.

A new aspect instance can also share the same `Logger`, `AuditSink`, `CacheService`, or `PolicyProvider`. This may be intentional and good, yet **you must distinguish the identity of the aspect from the identity of its dependencies**.

### Design rules

- State **specific to an aspect instance** → instance field in the corresponding scope.
- State **specific to each call** → local/invocation context.
- State **specific to a target** → per-target scope or keyed by target.
- **Global/statistical** state → properly synchronized shared component.
- Secrets/request identity → explicit context, never stored in a shared mutable field.

## 19. Binding Aspect to the Proxy or to the Target?

A proxy and a target can be two separate Java objects. If the scope manager uses **proxy identity** as the key, creating two proxies for the same target can spawn two aspect instances. If it uses **target identity** as the key, both proxies can share one aspect.

```text
           Proxy P1 ----+
                        |
                        v
                      Target T
                        ^
                        |
           Proxy P2 ----+
```

**Per-proxy:** `Aspect[P1]` differs from `Aspect[P2]`.

**Per-target:** both paths use `Aspect[T]` under the same target identity.

**Shared:** all use one shared instance, even across different targets.

All three approaches can exist in a custom proxy design. You should not use the term “per-target” while keying by proxy unless the contract defines the proxy itself as the bound target at that join point.

### Nested proxies

If proxy B wraps proxy A, B may have its own aspect and A a different aspect. A call through B can trigger both. The two aspects can have different lifecycles, e.g., shared tracing outside and per-target auditing inside. Precedence must be defined to know what runs before/after and whether any bypass occurs.

## 20. Aspect Lifecycle and Advice Kind

**Before/after/around** describe **timing and interception power**, not **aspect instantiation model**.

A before advice can run on a shared aspect, a per-target aspect, or a per-flow aspect. An around advice can be a singleton while using local state per invocation. Therefore:

- **“Around advice” ≠ “new aspect on every call”.**
- **“After advice” ≠ “aspect destroyed after the method finishes”.**
- **“Before advice running for the first time” ≠ “aspect was definitely just created”.**
- **“Singleton aspect” ≠ “all targets use one single proxy”.**

A complete analysis places choices on **two axes**:

| Axis | Question |
| --- | --- |
| **Advice kind** | Before, after-return, after-throw, finally, around? |
| **Aspect lifecycle** | Shared, per-object, per-flow, per-invocation, or another scope? |

There is also a third axis: **weaving/interception coverage**. Even if the aspect is created with the right scope, if the join point is not intercepted, the advice still will not run.

## 21. Dynamic Pointcuts and Instance Selection Timing

A pointcut may depend on:

- Static method/type metadata.
- Receiver/target object.
- Runtime argument values.
- Control-flow context.
- Annotations or configuration.
- State supported by the engine/hooks.

If the aspect is created **before** dynamic conditions are evaluated, the instance count may differ from an engine that creates instances only **after matching**. If a pointcut condition changes over time, the association may persist even when subsequent calls no longer satisfy the condition.

For example: “create an aspect for target T after the first time the target passes through pointcut P.” Afterwards:

- Some calls to T do not match P and therefore do not run advice.
- The association with T may still remain.
- Later calls to T matching P can reuse the old aspect.

**Do not equate “an association already exists” with “every call on the target triggers advice.”** Matching and aspect instantiation are two mechanisms that must be analyzed separately.

## 22. Per-Control-Flow: Cleanup Must Follow the Stack Properly

One way to illustrate flow scope:

```text
enter Flow A
  push Aspect[A]
  |
  +-- enter Flow B
  |      push Aspect[B]
  |      execute B
  |      pop Aspect[B] in finally
  |
  execute A
  pop Aspect[A] in finally
```

When an exception exits Flow B, cleanup must still pop the right scope so Flow A regains its aspect instance. If you only set a single thread-local variable and forget to restore, Flow A may mistakenly read Aspect[B].

### Scope management pseudocode

```java
// Logic illustration; not a standalone program.
AspectState previous = CURRENT.get();
AspectState current = new AspectState("flow");
try {
    CURRENT.set(current);
    proceed();
} finally {
    if (previous == null) {
        CURRENT.remove();
    } else {
        CURRENT.set(previous);
    }
}
```

This is merely a pattern for saving/restoring **a single context slot** for synchronous flows. A real per-flow engine may use its own stack and differ on which join points instantiate the aspect. Do not conclude this snippet implements all per-control-flow semantics.

## 23. Async/Task Handoff: Do Not Equate Flow with Request

Suppose:

```text
Thread A:
  request R starts
  Aspect[flow-A] created
  submit(task)
  request R returns

Thread B:
  run(task)
    -> target.method()
```

In a model based on **synchronous call paths**, worker B is no longer on stack A. Even though the task logically belongs to request R, it does not automatically receive Aspect[flow-A]. If you need an aspect/state **per request across threads**, you must design a carrier to propagate context from A to B.

You must also decide **whether the aspect state remains valid if the task outlives the request**. If a callback runs after the request ends, holding references to the whole request object or aspect can cause memory retention or access to closed resources.

### Propagation does not equal authorization

A request ID or actor ID passed to a worker is just data. Actual permission checks must rely on verified data at the appropriate boundary. Do not treat “the worker received the same aspect instance” as sufficient proof that security permissions remain valid.

## 24. Per-Type/Class Aspect and Class Loader Identity

Some engines or custom designs can create an aspect instance **per selected runtime type**. This differs from:

- **Per-target:** per object instance.
- **Shared singleton:** one object for the whole scope manager.
- **Per-type:** per `Class<?>` or type association.

If class `Service` is defined by two different class loaders, the JVM treats them as **two distinct runtime types** even with the same binary name. Similarly, module layers or plugins can have separate lifecycles.

A per-type registry must account for:

- Class identity rather than just the class name string.
- Loader/module layer.
- Inheritance/overriding and classes selected by pointcuts.
- Cache invalidation when a class loader unloads/reloads.
- Strong references from the registry to `Class<?>` and loaders causing memory leaks.

**“One aspect per class name”** is not necessarily equivalent to **“one aspect per runtime type”** in modular/plugin systems.

## 25. What If an Aspect Manually Creates Another Aspect?

A shared aspect can call `new SomeAspect()` directly or instantiate an auxiliary helper. However, that new instance is **not automatically registered by the AOP engine** as the aspect instance used for woven join points.

Similarly, a target can be created outside the proxy manager. **Object existence ≠ runtime join point registration/association.**

If the AOP tool manages instances itself, use the official contract to determine:

- Who creates the aspect?
- Who selects the instance at a join point?
- Is manual instantiation allowed?
- Does manually creating an object of the aspect class cause advice to run on that object?
- How is that instance cleaned up?

Do not try to fix a “wrong aspect lifecycle” bug by scattering `new Aspect()` calls in business code, as that may create unused state or distort semantics.

## 26. Memory and Performance: Shared Is Not Always Better

| Criterion | Shared | Per-target | Per-invocation |
| --- | --- | --- | --- |
| Number of aspect instances | Usually few | Proportional to associated targets | Proportional to invocations |
| Creation cost | Low after startup | Per target / first match | Every call |
| Per-target caching ease | Requires a key | Convenient | Usually poor |
| State concurrency | Multiple threads may hit same instance | Multiple threads on same target still share | Separate state instance per invocation |
| Risk of retaining state too long | High with request fields | High if registry retains targets | Low unless escaped |
| Allocation/GC pressure | Usually low | Proportional to targets | Higher on hot paths |
| Cleanup | Follows shared scope | Follows association / target lifetime | Follows invocation / auxiliary lifecycle |
| Debugging scope | Must distinguish target/request in logs | Easy per target | Easy per call |

Do not optimize purely by object count:

- A shared aspect holding an unbounded map can consume far more memory than many small, properly freed aspects.
- Per-invocation allocation can be cheap in some cases but expensive on hot paths.
- Per-target associations must ensure they do not retain references after targets stop being used.
- Advice running on every method call is sensitive to small repeated overhead.

**Measure in practice** with your system's call rate, target count, and lifetimes; do not pick a scope just because its name sounds “lightweight.”

## 27. Choosing Scope by Concern

### 27.1. Stateless request logging

If you only need to log method names and some metadata, a **shared/stateless aspect** is usually appropriate. Per-request data is passed into advice via arguments/context, not stored in mutable fields.

### 27.2. Total invocation metrics

A shared aspect with a **concurrency-safe metric recorder** can fit well. However, metric labels must avoid unbounded cardinality. For per-target-instance metrics, do not use raw `System.identityHashCode` as an unbounded public label.

### 27.3. Target-specific monitoring state

A per-target aspect can hold values specific to a target. Check whether the target is accessed across multiple threads/requests, and whether there is an association cleanup mechanism.

### 27.4. Tracing and correlation

A shared aspect can read the trace context per invocation/task; it does not need to store the trace ID in a shared instance field. If a per-flow model is used, it only reflects the **flow semantics** defined by the engine and does not automatically cross async boundaries.

### 27.5. Retry/fallback

Around advice can keep per-**invocation** retry state (attempt count, deadline) directly in local variables. Do not store `currentRetryAttempt` in a shared aspect field because multiple callers may be retrying concurrently.

### 27.6. Mandatory auditing

Aspect scope **does not guarantee coverage**. Auditing requires verifiable boundaries ensuring all relevant entry points are intercepted; shared/per-target only determines where state resides once advice runs. Do not treat “one aspect instance per request” as a security measure replacing access control.

## 28. Designing Configuration and Dependencies for Clear Lifecycles

An AOP system can separate:

```text
Aspect definition
       |
       v
Aspect instance provider
       |
       +-- shared instance
       +-- instance by target identity
       +-- instance by invocation
       +-- instance by context key
       |
       v
Advice dispatcher
       |
       v
Join point / Target
```

The **instance provider** decides lifecycle. The **advice dispatcher** decides which instance to use when a join point matches. The **pointcut matcher** decides whether the join point is selected. The **target manager** manages business objects. A tool may combine these four components, yet separating them conceptually clarifies debugging.

### Immutable or mutable dependencies?

An aspect instance may hold dependencies such as a logger, policy snapshot, or metrics sink. If a mutable dependency is shared across scopes, it must have a thread-safety contract. Conversely, if each aspect instance opens a heavy resource, per-invocation can create too many resources. Optimize by **separating shared resources from per-instance state**, rather than forcing the entire aspect into the resource's lifecycle.

## 29. When a Shared Aspect Still Needs Per-Call Scope

With a shared around advice, you can pass an invocation context explicitly down the chain:

```text
caller
  -> shared around advice
       create InvocationContext #1
       proceed(context #1)
       cleanup #1

another caller
  -> shared around advice
       create InvocationContext #2
       proceed(context #2)
       cleanup #2
```

This model achieves both:

- **Code/dependency reuse** from the shared aspect.
- **Mutable state isolation** for each invocation.

Some tools provide a join point/context object API, while others require developers to create immutable records or local variables themselves. You do not necessarily have to convert the whole aspect to per-invocation to achieve isolation.

### Not every concern needs stored state

A pure input-validation advice can inspect arguments and throw an error or proceed without any fields. If all data consists of inputs/outputs of a single call, **a stateless shared aspect is usually easier to reason about, easier to test, and less prone to concurrency bugs**.

## 30. Aspect Lifecycle and Exception/Finally

A per-flow or per-invocation aspect instance may own a temporary scope. When the target throws an error:

- Around/after-throwing advice can observe the exception if supported by the mechanism.
- Cleanup must run in `finally` at the proper boundary.
- The scope manager must restore the previous instance if nested.
- Exceptions from cleanup need a policy to avoid accidentally masking target errors.
- Do not retain references to large Throwables or requests after the scope ends.

If an aspect instance still exists after its logical scope ends because a cache or `ThreadLocal` retains a reference, it can cause retention. This does not mean advice continues being invoked; **reference lifetime and permitted usage window are two different concepts**.

## 31. Aspect Lifecycle in Proxies and Bytecode Weaving

A proxy model may hold an aspect instance inside an invocation handler. When creating a proxy, you can decide between a fixed instance or a dynamic `Supplier`. However, direct bytecode weaving at method execution may use **a different instantiation/association mechanism**.

| Question | Proxy/interceptor | Bytecode weaving |
| --- | --- | --- |
| Where does the aspect instance come from? | Handler/provider or proxy dependency | Weaver runtime / engine-managed association |
| Can one instance be shared across many targets? | Yes, if handlers share the same instance | Depends on instantiation mechanism |
| Can an instance be bound per target? | Yes, with custom registry/scope | Yes, if engine supports per-object |
| Do raw target calls run advice? | Usually not through wrapper proxy | Possibly if execution bytecode is woven |
| Is self-invocation observed? | Wrapper proxies usually skip it | Possibly at woven execution/call join points |
| Does `new Aspect()` auto-register? | Not automatically | Not automatically |
| Is lifecycle tightly tied to thread? | Only if the provider defines it so | Depends on engine/context policy |

**Do not equate “aspect instance” with “InvocationHandler object.”** A handler can hold one aspect, multiple aspects, or select aspects dynamically. An aspect can be invoked through multiple handlers.

## 32. Advice Ordering and Aspect Instance Selection

When multiple aspects match, advice ordering can determine **when a provider is requested**. For example:

```text
OuterAround
   |
   +-- if proceed is skipped: InnerAdvice does not run
   |
   +-- if proceed runs: InnerAdvice selects an instance and runs
```

If the inner aspect is created **lazily when its advice is invoked**, the outer advice skipping `proceed` prevents the inner aspect from being created in that case. However, if the inner aspect is created **eagerly**, the instance may already exist even without running advice.

Therefore, you cannot conclude “advice did not run, so the aspect must not have been created” without knowing the initialization model.

### Ordering differs from association

- **Precedence:** which aspect/advice wraps outside and runs before/after?
- **Instantiation:** which instance is used?
- **Pointcut matching:** is the join point selected?
- **Proceed behavior:** are the target and inner advice actually invoked?

They interact, yet must be tested separately.

## 33. Testing Lifecycle: Required Test Matrix

| Scenario | What must be verified |
| --- | --- |
| Two methods on same target, shared aspect | State is shared within the proper scope |
| Two different targets, shared aspect | Total state increments across both targets? |
| Two different targets, per-target | Instances/state separated properly by object identity? |
| Two proxies for one target | Per-proxy vs. per-target scope matches contract? |
| Two objects `equals() == true` but different identity | Registry avoids wrongly merging instances? |
| One target called from two threads | Per-target state is thread-safe? |
| Two requests on same worker | Any context leaked from previous request? |
| One request crossing two threads | Per-request state propagated or recreated properly? |
| Two nested flows | Aspect stack restores outer scope properly? |
| Flow ends with exception | Association/context cleaned up? |
| Recursive/reentrant calls | “Current invocation” state is not overwritten? |
| Around skips proceed | Inner aspect/advice created/executed per semantics? |
| Raw target called directly | Proxy advice bypassed as expected? |
| Self-invocation inside wrapper proxy | Does inner advice actually run? |
| Target GC'd / unregistered | Per-target registry retains target unnecessarily? |
| Plugin/class loader reload | Per-type/per-target cache retains old loader? |
| Eager/lazy aspect creation | Constructor runs at the expected moment? |
| Config/reload | Old instances use new policy or old snapshot? |
| Retry around target | Which instance counts attempts vs. caller calls? |
| Exception from advice | Cleanup and caller outcome match contract? |

A test should observe **instance identity**, **state value**, **advice invocation count**, and **target execution count** separately. If you only see a single log line, it is hard to tell whether it came from an old or new instance.

### Checking instance identity in Java

You can attach a **monotonic test ID** to each `AspectState` within test scope to distinguish objects, or compare `==` between aspect references if the provider exposes them validly. Do not rely on `hashCode()` or `System.identityHashCode` as the **sole** proof of instance uniqueness, because hash collisions can occur.

## 34. Common Mistakes When Choosing Aspect Lifecycle

1. **“An aspect declared once has only one instance in the JVM.”** Not guaranteed; depends on managers, loaders, and instantiation policies.
2. **“One advice execution equals one aspect created.”** Advice invocation differs from aspect creation.
3. **“Per-target is per-request.”** One target can serve many requests.
4. **“Per-target is thread-safe.”** Two threads using the same target can still enter the same aspect simultaneously.
5. **“Per-flow is ThreadLocal.”** Flow scope needs lifecycle/stack management; `ThreadLocal` is merely a thread-attached carrier.
6. **“Per-flow automatically follows an executor.”** Synchronous call stacks do not automatically transfer to workers.
7. **“A singleton aspect cannot use local state.”** Local variables are per-call state, separate from shared fields.
8. **“Using `AtomicInteger` protects all state.”** It only addresses certain single-counter operations.
9. **“Switching the aspect to per-invocation fixes target races.”** Mutable targets or dependencies can still be shared.
10. **“Static fields are isolated per aspect instance.”** Static belongs to class identity, not object instances.
11. **“Per-target map keyed by equals is always right.”** If the scope is object identity, an equals-based map can merge distinct objects wrongly.
12. **“`WeakHashMap` always prevents leaks.”** Strong references via values or other structures can keep keys alive.
13. **“A per-target aspect is created immediately upon `new Target`.”** It may only be created on the first matching join point.
14. **“One proxy has one aspect instance.”** Handlers may use dynamic providers or multiple aspects.
15. **“Having a shared aspect means all raw target calls run advice.”** Proxy coverage is a separate issue.
16. **“When the aspect instance ends, resources close immediately.”** GC does not replace explicit cleanup.
17. **“Request scope is one thread.”** Thread pools, async execution, and callbacks break that assumption.
18. **“A counter metric is enough to verify lifecycle.”** You also need creation count, instance identity, and invocation count.
19. **“Changing lifecycle doesn't affect logic.”** Fields, caches, and ordering can alter outcomes.
20. **“Always using the narrowest scope is optimal.”** Allocation, resource, and association overhead can grow substantially.
21. **“Shared state is always dangerous and wrong.”** Shared immutable/stateless or concurrency-safe state can be a great choice.
22. **“Context-based aspects are definitely supported by the engine.”** You must verify native scope support or build explicit lifecycle management.
23. **“A new class loader still shares the old class loader's singleton instance.”** Class identity and scope providers may differ.
24. **“A per-target instance deletes itself when the target is no longer used.”** The registry and reference graph determine retention.

## 35. Practice Exercises

1. Run `AspectScopeDemo.java` and explain why the shared count increments #1 → #2 → #3 even though calls go through two targets A and B.
2. In the shared branch, reverse the call order to B before A. Predict the count order without changing the number of instances.
3. Add `scopedA.outer("x")` in the per-target branch. Does the count increase for the internal `process("x!")` call? Why or why not?
4. Bypass the proxy and call `a.process("z")` directly; compare the target execution count and advice invocation count.
5. Create a second proxy for target A using the same `perTarget` map. Is `target-A` state still shared? When would keying by proxy change the outcome?
6. Replace `IdentityHashMap` with `HashMap`, while giving two targets equal `equals/hashCode`. Analyze the risk of association merging.
7. Change `AspectState.count` to `AtomicInteger`. What problem does this fix, and what problems remain unfixed?
8. Design a shared aspect that logs each invocation's trace ID using local/context state instead of a mutable `currentTraceId` field.
9. Draw a timeline of two nested calls on the same thread, illustrating why a `currentOperation` field can break even without concurrency.
10. Build a per-flow scope stack using `ThreadLocal<Deque<AspectState>>` and `try/finally`; test nested flows and exceptions.
11. Offload work from a caller flow to an `ExecutorService`. Explain which data does not automatically arrive on the worker and the responsibility of a context carrier.
12. Build a per-request provider for multiple callbacks across multiple threads. Clearly define begin/end, cancellation, and cleanup.
13. Create a per-target registry with weak references. Draw a reference graph where the value points back to the target and show why it can leak.
14. Add a shared aspect containing a method metadata cache. Choose an appropriate cache key in a system with overloads and multiple class loaders.
15. Compare the metric “aspect instances created” with “target method invocations”; in which cases can these two numbers differ drastically?
16. Design an integration test for two targets used concurrently. Verify the per-target aspect isolates state across targets while remaining concurrency-safe on the same target.
17. Analyze an application that reloads plugins repeatedly: how must per-type aspects and caches manage class loader lifecycles?
18. Change the provider in the demo to `() -> new AspectState("new")` for both proxies. Is the actual scope per-target or per-invocation? Explain based on when the provider is called.
19. Add an outer around advice that may skip `proceed`. Is a lazily created inner aspect initialized on the skipped path?
20. Describe a scenario where a shared/stateless aspect should be used instead of per-invocation even though accurate per-call timing is needed.
21. Create a design table for three concerns: logging, per-target auditing, and per-request tracing; choose aspect scope, state scope, and cleanup mechanism.
22. Design a policy for when the target is disposed while the proxy remains alive; identify references that could keep the aspect from being released.
23. Explain why a per-target aspect **does not automatically** prevent `this.inner()` from bypassing a wrapper proxy.
24. Propose a test distinguishing (a) advice not matching, (b) aspect instance already created but advice not running, and (c) lazy aspect not yet created.

**Self-check:** How do aspect type, aspect instance, and advice invocation differ? When can a shared aspect be stateless while still holding per-call local state? Does per-target guarantee multithreaded safety? Why does per-flow not automatically cross an executor? Why is a `static` field not isolated by per-invocation? When a target has two proxies, what determines whether one or two aspect instances are used? When can weak keys still cause a memory leak? How do you test lifecycle without confusing it with log counts?

## Conclusion

**Shared aspects and context-created aspects differ in the scope of state binding and instance lifetime, not merely in the number of times advice is invoked.** Shared aspects suit stateless, immutable, or properly designed shared state; per-target/per-object aspects bind state to corresponding objects yet still require concurrency control; per-flow/per-invocation aspects isolate state in narrower dynamic scopes yet require managing nested scopes, cleanup, and async boundaries. There is no “always best” choice for every concern.

When designing AOP, explicitly decide **when an instance is created, what the association key is, which join points share the same instance, who holds references, who performs cleanup, and how many threads/tasks can access it simultaneously**. Then test **creation count, instance identity, advice invocations, target executions, raw/proxy bypasses, and exception paths**. Separating lifecycle from pointcut matching and weaving/interception coverage is the key to making aspects execute accurately, avoid context leaks, and scale safely.
