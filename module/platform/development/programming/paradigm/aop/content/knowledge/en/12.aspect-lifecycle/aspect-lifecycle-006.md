# Relationship Between Aspect Lifecycle and Intercepted Target Objects

## 1. Core Mindset

In **Aspect-Oriented Programming (AOP)**, an aspect describes or implements a cross-cutting concern: logging, metrics, tracing, execution policies, timing, resource control, or error handling at **join points** selected by pointcuts. The **target object** is the object whose operations are observed or wrapped by the AOP mechanism in use.

An easily overlooked question is:

> **How long does an aspect instance live, across which targets is it shared, is its state isolated per call, and who is responsible for freeing it when the target's lifecycle ends?**

There is no single answer across all AOP tools. Some systems use one aspect instance across many targets; some support binding an aspect instance per target/receiver; some manage state only within an invocation; and some models attach state to a control flow or execution context. An aspect declared once can even be **woven into multiple join points** without requiring a separate Java aspect object per activation.

### Learning objectives

After this lesson, you will:

1. Distinguish **aspect definition**, **aspect instance**, **target**, **proxy**, **advice invocation**, and **per-call state**.
2. Understand differences among **application/module**, **classloader**, **proxy**, **target**, **thread**, **control-flow scope**, and **single invocation** lifecycles.
3. Analyze common scope models: **shared/per-system**, **per-target**, **per-receiver**, **per-control-flow**, and **per-call/per-invocation** without assuming every engine supports all of them.
4. Know why **aspect instance count**, **target object count**, **proxy object count**, and **advice execution count** do not have to be equal.
5. Understand implications for **state, thread safety, reentrancy, memory retention, cleanup, async context, exceptions, and testing**.
6. Compare lifecycles when using **proxies/decorators** versus **source/bytecode weaving**.
7. Run a **self-contained Java 17** example simulating shared aspect state, per-target aspect state, and per-invocation state via JDK dynamic proxies.
8. Design an explicit ownership policy: which instance is created when, who holds references, when state is cleaned up, and what is guaranteed when targets stop running.

**Scope:** This is foundational and advanced AOP knowledge **in general**, without extrapolating a specific instantiation/lifecycle mechanism into a mandatory rule across all tools.

## 2. Six Entities to Distinguish

| Entity | Nature | Must it live alongside the target? |
| --- | --- | --- |
| **Aspect definition** | Declaration of behavior type and pointcuts/advice; may be a class, config, or build-time spec. | No. |
| **Aspect instance** | A runtime embodiment holding aspect logic/state if the model needs an instance. | No. May outlive, be shorter-lived than, or be shared by many targets. |
| **Target object** | The object performing the primary business work. | An object with its own application lifecycle. |
| **Proxy/wrapper** | Intermediary receiving calls; may hold target and interceptors. | May have the same or a different lifecycle from the target. |
| **Advice execution** | One execution of advice behavior on a matching join-point occurrence. | Can happen many times during a target's life. |
| **Per-invocation context** | Temporary state such as start time, trace ID, argument snapshot for one run. | Usually lives only until the run ends; async can extend to task completion. |

Example: an application has **2 targets**, **2 proxies**, **1 shared aspect instance**, and **1,000 advice executions** in one minute. There is no contradiction here. The number 1,000 is **advice execution count**, not aspect creation count.

### 2.1. Declaring an aspect does not mean a runtime instance already exists

One system may analyze pointcuts at compile time and inject logic into bytecode; another creates interceptors at runtime; another generates wrapper classes. Consequently, the moments “aspect declared,” “aspect registered,” “instance created,” “target woven,” and “advice executed” can all differ.

Do not assume **registering an aspect once** means **creating one instance per target**. Nor assume every advice run allocates a fresh aspect instance.

### 2.2. An aspect is not the target

An aspect usually provides **cross-cutting policy**, not a copy of a business object. If a target is destroyed or becomes unreachable, a shared aspect can keep serving other targets. Conversely, an aspect bound specifically to a target may lose its reason to exist once the target and its binding are released.

### 2.3. Interception scope is not instance scope

A very broad pointcut may select hundreds of methods, yet the engine uses **one aspect instance** to serve them all. A narrow pointcut may select only one method, yet that method is invoked concurrently by many targets and may need multiple state instances. Distinguish:
- **Which points are selected?** Pointcut/join-point scope.
- **Who owns aspect state?** Instantiation/association scope.
- **Which events actually happen?** Runtime occurrence.
- **How long is state kept?** Lifetime/ownership.

## 3. Related Lifecycles

### 3.1. Application or module lifecycle

An aspect instance created at application/module startup can serve until module shutdown. It usually fits **stateless** behavior or properly synchronized/bounded state like counters, config snapshots, or thread-safe metrics aggregators.

If an aspect retains references to short-lived request/target objects in an application-long field, it can accidentally **extend their lifetime**. Long lifetimes help reuse logic, yet demand strict state discipline.

### 3.2. Classloader lifecycle

An engine may cache metadata, aspect instances, or registries per classloader. With plugins/hot reloading, old classloaders may need to be reclaimed; a global registry holding `Class`, `Method`, aspect instances, or proxies from an old module can contribute to preventing that.

Thus “singleton” must clarify singleton **within what scope**: a process, module, classloader, registry, or runtime configuration. Do not infer singleton means unique across all classloaders/processes.

### 3.3. Target lifecycle

A target can be created per request, per session, per worker, or live long as a service. If the AOP model binds aspects **per target**, aspect instance counts can grow as target counts grow. Still, when they are initialized and destroyed depends on how association and ownership are implemented.

### 3.4. Proxy lifecycle

A proxy can hold strong references to a target and an interceptor list. If the proxy lives long while the target is logically expired, the target may remain **reachable** via the proxy. Conversely, when a proxy is merely a wrapper sharing the same service lifetime, that can be completely valid ownership.

“Proxy was created” does not mean the target body was modified, and “proxy is no longer used” does not guarantee the target is GC'd immediately if references exist elsewhere.

### 3.5. Thread/control-flow lifecycle

An aspect or context may be organized per thread or per control flow. These are two **different** concepts: a thread-pool thread can handle many requests, and a logical async task can migrate across many threads. Thread-local state does not automatically become per-logical-request state.

### 3.6. Single invocation lifecycle

An `around advice` can create a local `startNanos` variable per invocation; when `proceed()` returns or throws, the temporary state is usually no longer needed. Using local state prevents mixing start times between concurrent calls without needing extra aspect instances per call.

If a method returns a pending future, **invocation lifetime** can end before **task lifetime**. State observing completion may need to outlive the call, yet should retain only a minimal snapshot with a clear cleanup policy.

## 4. Models for Associating Aspects with Targets

These are common **conceptual models** in AOP research/implementations; syntax names and instantiation conditions vary across engines.

| Model | Relationship to target | State characteristics | Key questions |
| --- | --- | --- | --- |
| **Shared / per-system** | One aspect instance shared across many targets/points. | Shared instance fields. | Thread safety, target grouping, reference leaks? |
| **Per-target** | Each qualifying target has its own state/aspect. | Fields per target. | What association defines the target; cleanup on target expiry? |
| **Per-receiver / per-this** | Bound to the receiver at a join point kind. | May differ from per-target if `this` and `target` differ. | Which join-point kind supplies the receiver? |
| **Per-control-flow** | One instance/context per specified control flow. | State per selected execution run. | How do recursion, nested flow, and async propagation work? |
| **Per-invocation** | State or instance per advice execution. | Not shared across calls if designed right. | Allocation/cost and task lifetime? |
| **Per-thread** | A value/aspect attached to a thread. | Reused on the same thread. | Thread pools, `ThreadLocal` cleanup, thread migration? |

Some AOP engines provide instantiation primitives like per-object or per-control-flow; many others **lack such scopes**, requiring developers to implement them manually using wrappers, mappings, or contexts. Never write a scope expression as if it were guaranteed in every tool.

### 4.1. Shared aspect state: one instance, many targets

~~~text
            +-----------------+
Target A -->|                 |
            |  Shared Aspect  | --> advice on selected join points
Target B -->|                 |
            +-----------------+
~~~

A shared aspect can hold immutable config and a total counter across all targets. If the aspect contains a mutable `lastRequest` field, request A can overwrite B's state while keeping references to old requests alive longer than needed.

**Appropriate when:** the concern is uniform across targets, state does not need per-target separation, or shared state is designed safely/bounded.

**Caution:** instance state is shared across threads; multiple advice executions can run concurrently. A plain `int count++` counter is not guaranteed atomic under concurrent execution.

### 4.2. Per-target state: binding one instance to one target

~~~text
Target A --> Aspect state A
Target B --> Aspect state B
Target C --> Aspect state C
~~~

Example: counting invocations of **each target**, or attaching a context sharing the target's lifetime. State creation may be lazy on the first join point, eager upon wrapper creation, or orchestrated by the engine.

**Never assume:** “creating the target definitely creates the aspect instance immediately.” Some systems allocate only when the pointcut first needs it or when an association is established.

A per-target mapping does not automatically guarantee state release. If a global `Map<Target,Aspect>` uses strong keys without removal, the map can retain targets indefinitely. If using weak keys, values might still retain keys indirectly; inspect retained paths.

### 4.3. Per-this differs from per-target in multi-receiver contexts

In some join-point models, `this` is the current object at the call site, while `target` is the object receiving the invoked behavior. For **method call join points**, the two roles can differ; for **method execution**, semantics depend on the runtime and tool.

Conceptual example:

~~~text
Caller C ----calls----> Target T.method()
   |
   +-- this = C in supported call-site models
                     target = T
~~~

State bound to the caller (per-this) **is not the same as** state bound to the callee (per-target). When designing per-object aspects, state the join point kind, receiver meaning, and identity rules.

### 4.4. Per-control-flow: lifetime by execution run, not fixed object

Aspect state can start when a particular control flow is selected and serve join points inside that flow. If the same target is invoked by two different control flows, two different states can coexist.

~~~text
Flow 1: operation A -> helper -> target X
         [context flow-1]

Flow 2: operation B -> helper -> target X
         [context flow-2]
~~~

Clarify when control flow **begins and ends**, nested/recursive flow handling, and how the engine manages context. Especially in async apps, a logical operation hopping threads may no longer fit simple call-stack notions; do not assume control-flow aspects cross `CompletableFuture`/executors.

### 4.5. Per-invocation: isolating per-call state without always creating new aspects

If you only need timing:

~~~text
around:
    started = monotonicClock()
    try:
        return proceed()
    finally:
        observeDuration(monotonicClock() - started)
~~~

Just a local `started` variable provides **dedicated state per invocation**. You do not need to instantiate a new `TimingAspect` per call just to avoid concurrent data races.

Conversely, if an engine supports true instance-per-invocation, instantiation has different costs and lifecycles. **Per-invocation data** and **per-invocation aspect instances** are two designs that may or may not overlap.

### 4.6. Is per-thread the same as per-request?

No. With thread pools, thread T1 can process request A and then request B. If an advice's `ThreadLocal<Context>` is not properly `remove()`d or restored per scope, request B can see A's context. An async request can also use T1 and T2; a value attached only to T1 does not automatically move to T2.

Thus per-thread fits when **thread-affine state is truly needed**, not as the default way to model every logical request.

## 5. One Target Can Have Many Aspects; One Aspect Can Serve Many Targets

AOP configurations are rarely simple 1:1 relationships.

~~~text
                         +-- Tracing aspect (shared)
Target A --> Proxy A ----|
                         +-- Metrics aspect (shared)
                         +-- State A (per-target)

                         +-- Tracing aspect (shared)
Target B --> Proxy B ----|
                         +-- Metrics aspect (shared)
                         +-- State B (per-target)
~~~

A call on Proxy A can trigger both tracing and metrics; a call on Proxy B does too. If an aspect is shared, both targets update aggregate totals. If an aspect has per-target state, A's and B's values stay isolated.

Yet **aspect count does not determine advice count**: if A calls the same method 50 times, advice may run 50 times; if B is never called, state B may never change. If target A is called directly bypassing the proxy, the handler may miss that call even though the target body runs.

### 5.1. Proxy creation timing can differ from target creation timing

A wrapper may be built when the app wires dependencies while the target already existed. Another target may be created per request and wrapped immediately. A proxy might represent multiple targets via routing logic, depending on the mechanism. Proxy count does not have to equal target count.

### 5.2. Does a pre-runtime woven aspect need proxy-like instances?

Not necessarily. Source/bytecode weaving can insert calls to shared logic, static state, or an engine-defined instantiation model. Transformed points do not have to store separate references to a specific aspect object. So when asking about “aspect lifecycle,” know whether the engine manages **configuration/logic** or **state-bearing aspect objects**.

## 6. Ownership: Who Holds References to Whom?

Runtime lifecycle with GC does not depend solely on when constructors run. It depends on **reachability** and the ownership graph.

A proxy may hold:
- Target.
- Handler.
- Aspect/interceptor instances.
- Method metadata, annotation caches, or configuration.

An aspect may hold:
- Target → state registry.
- Listeners/subscriptions.
- Context in `ThreadLocal`.
- Callbacks for incomplete futures.
- Metrics buffers/caches.
- Unintentionally long-lived last arguments/results/Throwables.

~~~text
Long-lived registry
  -> shared aspect
      -> Map<Target, PerTargetState>
          -> Target A
              -> Large object graph
~~~

Even after business logic finishes using Target A, a strong reference in the registry can keep A reachable. **GC does not delete a strongly referenced object merely because the domain considers it expired.**

### 6.1. “Matching lifecycles” does not happen automatically

Logically binding state to a target does not ensure the state is GC'd together with the target. If a global map holds strong target keys, targets can stay alive via the map. If aspect state holds a back-reference to the target, simply switching to a weak-key map still requires checking retention paths through values.

Synchronized lifecycles must be enforced by **reference ownership**, remove/close policies, or association structures with proper semantics — not merely by the label “per-target.”

### 6.2. Logical destruction differs from physical collection

An object can be **closed/disposed/unregistered** at a deterministic time and GC'd only at an indeterminate time later. For resources like file descriptors, sockets, or listeners, use explicit contract-based cleanup instead of waiting for GC. If an aspect manages a shared resource, **do not close it when one short-lived target ends** while other targets still need it.

### 6.3. Do not retain the whole target if you only need an identifier

A per-target aspect might only need to record metrics by **operation type name or bounded ID**, instead of storing target objects in a long-lived map. If per-target identity distinction is needed, consider explicitly assigned IDs, weak associations, or valid lifecycle cleanup; avoid using `System.identityHashCode` as an absolute unique or cross-process stable ID.

## 7. Concurrency When an Aspect Instance Is Shared

A singleton/shared aspect can receive many concurrent invocations. Buggy example:

~~~java
class UnsafeTimingAspect {
    long startedNanos;

    void before() {
        startedNanos = System.nanoTime();
    }

    long after() {
        return System.nanoTime() - startedNanos;
    }
}
~~~

This is a **non-standalone snippet**. If thread A writes `startedNanos`, then thread B overwrites it, A measures duration wrongly. You do not necessarily need a per-target aspect to fix this: a **local variable** in around advice isolates each call; if shared counters are needed, use appropriate concurrency primitives.

### 7.1. When is synchronization needed?

- **Immutable config:** safe to share once properly published.
- **Shared counters:** use `LongAdder`, atomic variables, or proper synchronization.
- **Multi-field correlated state:** must preserve invariants, not just make each field atomic.
- **Caches:** consider thread-safe data structures, eviction, and cardinality.
- **Per-target state:** can still be accessed by multiple threads calling the same target; per-target is not automatically thread-safe.
- **Per-invocation local state:** usually the simplest way to avoid data mixing across calls.

### 7.2. Per-target can still have races

If 100 threads invoke one singleton target concurrently, that target's dedicated state is still shared across 100 calls. An `int count++` counter in a per-target aspect can lose updates. Per-target scoping solves **grouping state by object**, not **synchronizing concurrent operations**.

### 7.3. Reentrancy and recursion

A target's aspect may itself trigger a method matching the same pointcut when advice calls a logger, metrics sink, or helper:

~~~text
target invocation
  -> advice
      -> metrics.record()
          -> advice
              -> metrics.record()
                  -> ...
~~~

Whether state is shared or per-target, recursion can still occur. Separate instrumentation from affected pointcuts, define nested scopes, and avoid holding locks across `proceed()` if deadlock is possible.

## 8. Runnable Java 17: Shared, Per-Target, and Per-Invocation State

The program **`AspectTargetLifetimeDemo.java`** uses JDK dynamic proxies to simulate three **explicitly designed** scopes. This is **not** an AOP engine supporting every per-object/per-control-flow policy; it simply makes visible **who owns state** and **which state is reused across different targets/calls**.

Design:

- Two targets `RealJob("A")` and `RealJob("B")`.
- Both proxies receive the same `AspectState("shared")`.
- Each target proxy gets its own state: `AspectState("target-A")` or `AspectState("target-B")`.
- Each handler invocation creates one `AspectState("call")`.
- Advice layers wrap in order **shared → per-target → per-call → target**.
- A direct call to target A illustrates proxy bypass.
- A throwing call illustrates cleanup/propagation across all three layers.

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

public class AspectTargetLifetimeDemo {
    interface Job {
        String run(String id);
    }

    static final class RealJob implements Job {
        private final String name;

        RealJob(String name) {
            this.name = name;
        }

        @Override
        public String run(String id) {
            System.out.println("TARGET " + name + " " + id);
            if ("FAIL".equals(id)) {
                throw new IllegalStateException("job failed");
            }
            return name + ":" + id;
        }
    }

    @FunctionalInterface
    interface Proceed {
        Object call() throws Throwable;
    }

    static final class AspectState {
        final String scope;
        int seen;

        AspectState(String scope) {
            this.scope = scope;
        }

        Object around(String operation, Proceed next) throws Throwable {
            seen++;
            System.out.println("ADVICE " + scope + " #" + seen
                    + " " + operation);
            try {
                Object value = next.call();
                System.out.println("RETURN " + scope);
                return value;
            } catch (Throwable original) {
                System.out.println("THROW " + scope + " "
                        + original.getClass().getSimpleName());
                throw original;
            }
        }
    }

    static Object invokeTarget(Job target, Method method, Object[] args)
            throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException wrapped) {
            throw wrapped.getCause();
        }
    }

    static Job proxied(Job target, AspectState shared, AspectState perTarget) {
        return (Job) Proxy.newProxyInstance(
                Job.class.getClassLoader(),
                new Class<?>[] { Job.class },
                (proxy, method, args) -> {
                    AspectState perCall = new AspectState("call");
                    return shared.around(method.getName(),
                            () -> perTarget.around(method.getName(),
                                    () -> perCall.around(method.getName(),
                                            () -> invokeTarget(target, method, args))));
                }
        );
    }

    public static void main(String[] args) {
        RealJob targetA = new RealJob("A");
        RealJob targetB = new RealJob("B");

        AspectState shared = new AspectState("shared");
        AspectState stateA = new AspectState("target-A");
        AspectState stateB = new AspectState("target-B");

        Job proxyA = proxied(targetA, shared, stateA);
        Job proxyB = proxied(targetB, shared, stateB);

        System.out.println("CALLER " + proxyA.run("first"));
        System.out.println("CALLER " + proxyB.run("second"));

        try {
            proxyA.run("FAIL");
        } catch (IllegalStateException ex) {
            System.out.println("CALLER caught " + ex.getMessage());
        }

        System.out.println("CALLER " + targetA.run("DIRECT"));
        System.out.println("COUNTS shared=" + shared.seen
                + " A=" + stateA.seen
                + " B=" + stateB.seen);
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac AspectTargetLifetimeDemo.java
java AspectTargetLifetimeDemo
~~~

Expected stdout:

~~~text
ADVICE shared #1 run
ADVICE target-A #1 run
ADVICE call #1 run
TARGET A first
RETURN call
RETURN target-A
RETURN shared
CALLER A:first
ADVICE shared #2 run
ADVICE target-B #1 run
ADVICE call #1 run
TARGET B second
RETURN call
RETURN target-B
RETURN shared
CALLER B:second
ADVICE shared #3 run
ADVICE target-A #2 run
ADVICE call #1 run
TARGET A FAIL
THROW call IllegalStateException
THROW target-A IllegalStateException
THROW shared IllegalStateException
CALLER caught job failed
TARGET A DIRECT
CALLER A:DIRECT
COUNTS shared=3 A=2 B=1
~~~

### 8.1. Why does `shared.seen` increase from 1 to 3?

Both proxies share **the exact same `shared` reference**. Three invocations through proxies (`A:first`, `B:second`, `A:FAIL`) all enter `shared.around`, so the counter reaches 1, 2, 3. The program did not create three shared aspect instances; these are **three calls on one instance**.

### 8.2. Why do per-target A and B count separately?

`stateA` is passed into `proxyA`, and `stateB` into `proxyB`. Only two calls go through proxy A so `stateA.seen=2`; only one call goes through proxy B so `stateB.seen=1`. The two targets have distinct identities, and the demo simulates a dedicated state owner per proxy-target association.

**Note:** This code has no automatic registry looking up aspects by target. Per-target binding is programmed explicitly when calling `proxied`; a real AOP engine may use a different association strategy.

### 8.3. Why does per-call always print `#1`?

Each time the handler receives an invocation, it creates **a new `new AspectState("call")`**. Each instance serves only that single call, so `seen` starts at 0 and becomes 1. This **simulates instance-per-invocation**, not a recommendation to create new aspects for every call in production.

If only measuring duration, a local `startedNanos` variable is usually sufficient and avoids allocations.

### 8.4. Why does one error produce three THROW lines?

The advice layers are nested as:

~~~text
shared.around(
    targetA.around(
        call.around(
            target.run("FAIL")
        )
    )
)
~~~

Target throws `IllegalStateException`. The `call` layer catches to observe then rethrows; `target-A` catches the same error then rethrows; `shared` does the same. Thus there are **three THROW logs for one exception crossing three boundaries**.

This is not equivalent to three independent business failures. When measuring metrics, decide whether to count **attempts**, **advice boundaries**, or **logical operations**, avoiding double-counting simply because multiple aspects observe one failure.

### 8.5. Does `targetA.run("DIRECT")` increment the shared count?

No. This call **bypasses the proxy**, so none of the three handler/advice layers run; the target still returns `A:DIRECT`. Hence at the end counters are `shared=3, A=2, B=1`, excluding the direct call.

This limitation belongs to the **JDK delegating proxy demo**. Do not assume direct bytecode weaving at method execution also skips direct-target calls.

### 8.6. Why doesn't the demo use multiple threads?

`AspectState.seen` is an unsynchronized mutable `int`. In this **sequential program**, output is deterministic and teaches scoping. With multiple threads hitting `shared` or one `perTarget`, `seen++` can race. In real applications, use concurrency-safe counters like `LongAdder` or `AtomicInteger` and protect complex invariants.

### 8.7. The demo cannot prove GC or automatic disposal

Creating `AspectState("call")` each time only illustrates **association/usage scope**. There is no `finalize`, `System.gc()`, or check that “the object was reclaimed”: GC has non-deterministic timing. Moreover, `shared`, `stateA`, `stateB`, proxies, and targets still have references in `main`. You cannot use the `COUNTS` line as proof objects were cleared from the heap.

## 9. Lifecycle with Proxies vs. Weaving

### 9.1. Delegating proxy

A proxy handler usually holds references to the target and interceptors. Structure may look like:

~~~text
Application object graph
  -> Proxy
      -> Handler
          -> Target
          -> Aspect A (shared or per-proxy)
          -> Aspect B
~~~

While the proxy remains reachable, the target usually remains reachable via the handler. If a shared aspect resides in a global registry, it can persist even when a particular proxy stops being used.

When the target is created, the proxy might not exist yet. When the proxy is built, the aspect object might not be created at that same instant (it may already exist/be shared). When the proxy is GC'd, a shared aspect is not necessarily GC'd.

### 9.2. Class-based proxy

Some mechanisms generate subclass/code-generated proxies. Associations between interceptors, proxy instances, and target bodies can differ from delegating interface proxies. In particular, self-invocation, `final` methods, `private` methods, and receiver semantics must be checked per specific engine.

Do not state a rule that “every class proxy has one aspect instance per object.” That belongs to the instantiation model and how the engine wires interceptors.

### 9.3. Source/bytecode/load-time weaving

A weaver can inject advice logic into target methods or call sites. The target class then carries hooks without needing a separate proxy object. Aspect instances may be created and managed in another registry, either shared or scoped.

Therefore, **the lifecycle of a woven target class** and **the lifecycle of an aspect instance** do not have to be coupled through a proxy → handler → target chain.

### 9.4. Load-time instrumentation and classloader lifecycle

A class transformed at load time does not mean the transformer instance lives alongside every target instance. The transformer may perform a one-time transformation while targets are instantiated repeatedly later. Furthermore, an aspect/method metadata registry holding references to old classloaders can affect plugin unloading.

## 10. When Associations Begin and End

Instead of guessing, turn scope management into four independent questions:

1. **Creation trigger:** is aspect state created on aspect registration, target creation, proxy creation, first pointcut match, or every invocation?
2. **Association key:** what shares the same state — process/module, target identity, receiver identity, thread, control flow, or invocation ID?
3. **Lifetime boundary:** when does the association lose meaning — end of request, target close, module unload, task completed/cancelled, or application shutdown?
4. **Cleanup owner:** who performs remove/unregister/close and handles cleanup errors?

### 10.1. Eager and lazy creation

**Eager:** create state as soon as the target/proxy/registry is built. Object counts are predictable and errors surface early, yet state is created for targets that never hit a selected join point.

**Lazy:** create on the first matching occurrence. Saves upfront initialization, yet requires handling first-use races, especially when multiple threads hit a target simultaneously for the first time. Two threads might both try to create state; the engine or registry must define atomic/publication semantics.

### 10.2. Cleanup is more than deleting a map entry

If a per-target aspect registers listeners or opens resources, when the association ends it must detach listeners, cancel tasks, close resources, or flush state appropriately. Never merely delete a mapping while leaving external registrations holding references to the aspect and target.

### 10.3. Target shutdown does not always call aspect shutdown

A target can be reclaimed by GC with no deterministic user-level callback. Do not rely on `finalize` as a trustworthy lifecycle hook; Java finalization is deprecated and has no timing guarantees. For resources requiring cleanup, use explicit **close/dispose** or a higher-level owner.

### 10.4. Shared aspect shutdown cannot vaguely depend on the last target

If a shared aspect serves many targets, it should not close a metrics exporter when target A ends while B still uses it. Define shutdown at the module/application level, use reference counting if truly needed, or have an independent owner manage shared resources.

## 11. Strategies for Holding Per-Target State

### 11.1. State stored inside the wrapper

A decorator/proxy object holds state for the target it wraps. With strictly one proxy per target and a controlled object graph, this is simple. Yet if two separate proxies are created for **the same target**, you can end up with two independent states despite sharing a target. When “per-target identity” state is needed, wrapper-resident state may fail expectations.

### 11.2. Registry map keyed by target identity

A map can look up state by target object:

~~~text
TargetIdentity -> AspectState
~~~

Consider:
- Identity or equality? Should two distinct targets where `equals()` is true share state?
- Strong or weak keys?
- Do values retain the target?
- When are entries removed?
- Is the registry thread-safe and bounded?
- Do multiple classloaders/modules register into it?

Using `WeakHashMap` with equality semantics is not automatically equivalent to identity-based weak association; strong value back-references to keys can also prevent keys from being collected. If identity semantics are required, choose a fitting structure and test it.

### 11.3. State created when the target constructor runs

Some systems can attach state as the object is constructed or when a constructor hook fires. Yet not all proxy AOP intercepts constructors; with JDK interface proxies, the target constructor has already finished before a proxy wraps the target.

Hence you cannot state “a per-target aspect is initialized in the target constructor” as a general rule. That is an engine/application decision.

### 11.4. Stable identity needed for both task and target

If a target is a long-lived object serving many tasks, a per-target aspect alone cannot distinguish concurrent tasks A and B. Combine **per-target shared config** with **per-invocation context**:

~~~text
Target-associated aspect:
    immutable policy
    bounded metrics state

Each invocation:
    trace ID
    startedNanos
    error/outcome
~~~

This is usually much better than putting `currentRequest` or `lastStart` into a shared field of a per-target aspect.

## 12. Async: Target Lifetime, Invocation Lifetime, and Task Lifetime

A method may return a `CompletionStage<Result>` immediately while work finishes later:

~~~text
T0 target method invoked
T1 around advice begins
T2 method returns stage          <-- invocation boundary ends
T3 worker processes task
T4 stage completes               <-- task boundary ends
T5 callback records final outcome
~~~

T0–T5 are illustrative milestones, not a mandatory sequence: the stage might already be complete before T2 or the callback might run on another thread.

### 12.1. A per-target aspect can still serve many concurrent tasks

A singleton service can return many futures. A per-target aspect instance is still **one** instance, yet each task needs its own trace ID/timer/outcome. Using a `currentFuture` or `startTime` field causes tasks to overwrite each other's state.

### 12.2. Per-call state may need to outlive method return

If measuring only invocation latency, cleaning up when `proceed()` returns the stage may be right. If measuring end-to-end latency, a minimal snapshot (`startNanos`, `operationId`) must survive until completion.

Do not capture entire join-point objects, arguments, targets, or requests if the callback only needs an ID and timestamp. If a future never completes, callbacks can retain data long-term; implement timeouts/deadlines, quotas, and monitoring.

### 12.3. Thread-local does not automatically span the task

A `ThreadLocal` used by around advice on the caller thread must be cleared/restored within its corresponding scope. Worker threads do not automatically receive that value. Calling `ThreadLocal.remove()` in a completion callback on a worker **does not clear the caller thread's value**.

For task context, use supported propagation or snapshot/restore per thread matching each lifecycle; never leave request context lingering in a thread pool while awaiting futures.

### 12.4. Cancellation differs from object disposal

A cancelled future may complete in a cancelled state while underlying I/O or submitted work has not necessarily stopped. Detaching callbacks, closing resources, and releasing aspect state must align with **actual cancellation and ownership contracts**, not just the status of a handle.

## 13. Error Paths and Aspect State

### 13.1. Exceptions do not automatically destroy a shared aspect

If an invocation on target A throws `IllegalStateException`, the shared aspect can continue serving target B. Advice can record the failure and rethrow; this does not mean the aspect instance's lifecycle has ended.

In the Java 17 example, after `proxyA.run("FAIL")`, `shared.seen=3`; B remains its own separate target state. `catch` in an aspect is for observation/policy enforcement, not necessarily disposal.

### 13.2. Errors can leave stale state if cleanup is missing

If advice sets a `ThreadLocal`, opens a span, or acquires a lock before `proceed()`, and the target throws while cleanup lives only on the return branch, resources/context can leak. Use `finally` or a proper scope abstraction to clean up on both returns and throws.

### 13.3. Advice's own errors can mask target errors

If the target throws and the advice's logger/cleanup also throws, the caller may see the instrumentation error instead of the original error. Best-effort observability policies usually prioritize preserving target exceptions; mandatory auditing may demand a different contract. Whichever policy you choose, specify responsibility clearly and test error paths.

### 13.4. Mutable state after a failure

A per-target aspect's state can survive thousands of invocations, including failures. If one call leaves state stuck in an “in-progress” condition without resetting, subsequent calls can suffer.

Design must separate:
- **Intentional historical state:** counts, rolling metrics, bounded error records.
- **Temporary invocation state:** start time, currently active request.
- **Resource state:** open/closed, reference count, listener registrations.

Do not lump everything into long-lived mutable fields merely because “the aspect manages it.”

## 14. Memory Retention and Classloader Issues

### 14.1. Shared aspect unintentionally retaining targets

A long-lived aspect with fields:

~~~java
Object lastTarget;
Object lastArguments;
Throwable lastError;
~~~

This illustrates a hazard, not a standalone program. Even a single reference can keep an entire large object graph alive. With a `List<Object[]>` storing all args, retention grows with invocation count.

Snapshot minimal data such as operation name, error type, bounded ID, or aggregate metrics rather than retaining targets/requests/Throwables unnecessarily.

### 14.2. Per-target associations using strong keys

~~~text
GlobalRegistry
   -> Map<Target,AspectState>
         -> Target
         -> State
~~~

Without a removal policy, every new target can remain forever. Although conceptually “per-target,” the actual lifetime becomes **per-application-retained-forever**.

### 14.3. Proxies and aspects can form reference cycles

For example, proxy holds handler, handler holds target, target holds a back-reference to proxy. A cycle under tracing GC **is not a leak by itself** if the entire cycle is unreachable from GC roots. The problem is a long-lived registry or thread holding one node of the cycle, keeping the entire graph reachable.

Do not fix this with an extreme “never have cycles” rule, but with proper ownership and cleanup.

### 14.4. Plugin unloading

A static host aspect registry holding `Class` metadata or proxies from an old plugin classloader can prevent the old classloader from being reclaimed. If the system allows unloading/reloading, provide lifecycle hooks to remove registrations/caches and inspect retained paths.

### 14.5. Do not equate `close` with GC

An aspect/target closed per contract may still be reachable and not yet GC'd. Deterministic tests should check **resources are closed**, listeners unregistered, registry entries removed, and pending task counts dropped. Never write assertions forcing `System.gc()` to clean up within a short deadline.

## 15. Choosing Scope by Requirements Instead of Habit

| Need | Scope to consider | Why | What to verify |
| --- | --- | --- | --- |
| Immutable config shared across all services | Shared/module scope | Less duplication, clear ownership | Safe publication, module lifetime |
| Count total calls across many targets | Shared counter | Defines aggregate metric | Concurrency, cardinality |
| Count separately per target identity | Per-target association or stable key | Separates metrics by object | Identity vs. equality, cleanup |
| Measure duration of each call | Local per-invocation state | Avoids mixing invocations | Errors/`finally` and async boundary |
| Trace a logical request across methods | Control-flow/task context | Correlates multiple join points | Recursion, executors, context propagation |
| A module-wide resource | Module/shared owner | Not closed when one target stops | Shutdown and reference ownership |
| Target-specific resource | Per-target owner with explicit close | Aligns resource with target | Dispose when target is unused |
| Data needed until future completion | Task-scoped minimal snapshot | End-to-end duration/outcome | Timeouts, cancellation, pending retention |
| Temporary per-thread policy | Scoped `ThreadLocal` if truly needed | Thread-internal context | Remove/restore and thread pools |

Do not create a per-target aspect simply because a method belongs to a class, nor use a singleton merely because it is easy to configure. Choose based on the **semantic unit of state** and **execution constraints**.

### 15.1. Quick selection questions

- Does advice state depend on **target identity**?
- Should two targets see the same counter/cache?
- Do two concurrent invocations on the same target need independent state?
- Are there async tasks outliving the method call?
- Are there plugin/module unloads or short-lived targets?
- Are there caller paths bypassing proxies?
- Does cleanup involve external resources or only GC-managed values?

If the answer is “state only measures one call,” prefer local state. If “each target has its own dataset,” consider per-target while ensuring cleanup. If “the whole app shares one policy,” a shared instance may suffice when thread-safe.

## 16. Essential Lifecycle Test Suite

### 16.1. Positive scope tests

1. Create target A and target B with a shared aspect; call A, B, A and assert the shared counter reaches 3.
2. Create separate per-target states; assert A counts 2 and B counts 1.
3. For per-call state, assert each run gets a fresh context carrying no data from prior runs.
4. Call the target directly without the proxy; assert handler state is unchanged in the JDK proxy model.
5. Create two proxies for **the same target** if applicable; verify whether per-proxy semantics differ from expected per-target identity.

### 16.2. Error/cleanup tests

- Target throws: does advice record failure accurately and propagate the right exception?
- Does cleanup in `finally` run on both success and failure?
- If advice logging itself fails, does it accidentally mask the target error?
- After failure, does shared/per-target state remain valid for subsequent calls?
- With nested/reentrant advice, is the prior context restored accurately?

### 16.3. Concurrency tests

- Multiple threads calling one shared aspect.
- Multiple threads calling **the same** target with a per-target aspect.
- One target processing multiple concurrent async tasks.
- Lazy per-target state creation when multiple threads make the first call simultaneously.
- Registry does not grow unboundedly or race.

Use synchronization/latches to coordinate tests rather than relying on `Thread.sleep` as sufficient proof of interleaving. A passing sequential test does not prove `int++` is concurrency-safe.

### 16.4. Lifecycle/ownership tests

- Closing one target does not close shared resources still needed by other targets.
- Registry removes state when targets/modules are disposed per contract.
- Unregister listeners/subscriptions on completion/error/cancellation/shutdown.
- Pending futures have deadlines/quotas and do not retain entire request object graphs.
- Plugin classloaders are not retained by host registries after unload.
- Do not assume deterministic GC; verify owners/registrations/counters and use profilers when needed.

### 16.5. Advice execution is not aspect construction count

Instrument two counters:
- **Aspect instances created**.
- **Advice invocations executed**.

With 1 shared instance and 100 calls, the result may be 1 instance and 100 invocations. For per-target, measure associations per target and advice counts per association. Counting constructor logs instead of advice logs leads to wrong conclusions.

## 17. Troubleshooting Guide When Lifecycle Behaves Unexpectedly

### Scenario A — “A's state leaks into B”

Check whether a shared aspect instance stores `currentTarget`, `lastResult`, or `startedNanos` in fields. If per-target association is genuinely needed, fix the key. If only per-call state is needed, convert fields into locals.

### Scenario B — “Target state grows forever and is never freed”

Inspect static registries, strong-key maps, listeners, callbacks, proxy references, and pending tasks. Trace retained paths from GC roots. Do not just look at aspect object counts and blame GC.

### Scenario C — “Aspect is created twice for one target”

There may be two separate proxies for the same target, two registries, two classloaders, duplicated configuration, or an association rule not keyed by target identity. Map out the object graph and verify identities instead of guessing from class names.

### Scenario D — “Target closed yet aspect still exists”

If a shared aspect serves B/C, it **should remain**. If per-target state for A stays alive via mappings/listeners, that may be retention to fix. Before reporting a leak, confirm the designed scope and what “still exists” means.

### Scenario E — “Another thread reads the wrong context”

You may be using `ThreadLocal` with a thread pool without removing/restoring, or async callbacks lack context propagation. A per-target aspect does not fix per-task context automatically.

### Scenario F — “Direct target calls don't increment metrics”

If metrics live in a proxy handler while code bypasses the proxy, the target body runs without advice. This is an **interception path mismatch**, not necessarily an expired aspect instance. Check wiring and self-invocation.

### Scenario G — “Multiple error logs for one exception”

Multiple nested advice layers can each catch and rethrow one error. These may be multiple observation events for a single failure, not multiple newly created aspect objects. Design metrics distinguishing failures by boundary, attempt, or logical operation.

## 18. Common Mistakes

**“An aspect class always has exactly one object per JVM.”** False. Depends on instantiation models and classloader/module scope.

**“Aspect instances are created when the target constructor runs.”** Not by default. Creation can be eager, lazy, at proxy creation, or managed by a registry/weaver.

**“One target always has one proxy.”** False. There may be zero proxies, multiple wrappers, or one shared routing proxy depending on structure.

**“A per-target aspect is thread-safe.”** False. One target can be called concurrently by multiple threads.

**“Per-thread state equals per-request state.”** False with thread pools and async tasks.

**“1,000 advice calls means 1,000 aspect instances.”** False. One instance can serve many calls.

**“If a target is GC'd, a shared aspect is GC'd too.”** False if a higher-level owner keeps the aspect alive to serve other targets.

**“A per-target association definitely disappears with the target.”** False if a registry strongly retains both.

**“Object cycles are always leaks.”** False if the cycle is unreachable from GC roots; live reference paths are the problem.

**“Using WeakHashMap guarantees targets aren't retained.”** False if values hold strong back-references to keys or other holders retain keys.

**“Method returning a future means invocation state covers the entire task.”** False; separate method return from completion.

**“Creating a new per-call aspect is the only way to keep state from mixing.”** False. Local variables or scoped contexts are usually simpler.

**“A shared aspect holding `lastRequest` is harmless.”** False if requests are large, carry private data, or run concurrently.

**“`finalize` is a reliable shutdown event.”** False. Critical cleanup requires explicit mechanisms.

**“Using proxies guarantees every call gets advice.”** False if callers hold raw targets or self-calls skip the proxy.

## 19. Applied Exercises with Answers

### Exercise 1 — Two targets, one aspect

Targets A and B share one aspect with a counter. A is called 3 times, B twice, all through handlers. What can the shared counter be?

**Answer:** 5 if every invocation matches and advice counts once per match. You do not need 5 aspect instances.

### Exercise 2 — Two proxies wrapping the same target

Proxies P1 and P2 both wrap target T, yet each proxy receives a new `AspectState`. Is this definitely “per-target identity”?

**Answer:** No. Two proxies own two separate states despite sharing the same target. This is per-proxy/per-wrapper association in that design. Per-target identity requires mapping/ownership ensuring the same T uses the same state.

### Exercise 3 — Per-target under concurrency

Target T is invoked by 50 threads; its per-target aspect has `int seen` and `seen++`. Is `seen` guaranteed to reach 50?

**Answer:** No; `seen++` is not atomic. Per-target scope does not automatically provide thread safety.

### Exercise 4 — Shared duration

A shared aspect stores `startTime` in a field and computes duration at method return. Why is this wrong?

**Answer:** Two concurrent invocations can overwrite the start time. Put timestamps in per-invocation local state or the appropriate scope.

### Exercise 5 — Target expired while map remains

A global map stores `target → aspectState` and never deletes entries. Is the target guaranteed to be GC'd once the request finishes?

**Answer:** Cannot be assumed; a strong-key map can keep the target reachable. Proper lifecycle/eviction is needed.

### Exercise 6 — ThreadLocal in a pool

One thread handles request A then request B; advice forgets `remove()`. What are the risks?

**Answer:** B can see A's context, leaking data/metrics and retaining A's objects longer than needed. With nested scopes, restore previous values properly.

### Exercise 7 — Async completion

A method returns `CompletionStage` immediately, while work finishes 2 seconds later. What state should persist until completion?

**Answer:** If measuring end-to-end, keep a small snapshot such as ID/timestamp/outcome context until the terminal event; do not retain full args, targets, or caller `ThreadLocal` by default.

### Exercise 8 — One exception, three THROW logs

Why did the example print `THROW call`, `THROW target-A`, and `THROW shared` even though the target threw only one error?

**Answer:** The error exited through three nested advice layers. Each layer observed the same Throwable; these are not three independent failures.

### Exercise 9 — Direct target call

Calling target A directly after creating proxy A; why didn't `shared.seen` increase?

**Answer:** The call path bypassed the JDK dynamic proxy handler, so advice inside the handler never received the invocation.

### Exercise 10 — Plugin unload

A host registry retains `Method` objects from a logically unloaded plugin classloader. What can happen?

**Answer:** The registry can keep old metadata/classloaders reachable, hindering memory reclamation. Cache scoping and cleanup on plugin stop are required.

## 20. Aspect Lifecycle Design Checklist

1. **Definition:** Is the aspect woven configuration/logic or a stateful runtime object?
2. **Creation:** When is an instance created and what trigger decides it?
3. **Association:** Is state bound to application, module, target, receiver, thread, control flow, or invocation?
4. **Identity:** Is per-target determined by object identity or equality?
5. **Ownership:** Who holds references to aspects, targets, proxies, and registries?
6. **Cleanup:** Who performs `close/remove/unregister` and at what milestone?
7. **GC:** Are strong references keeping targets alive beyond their need?
8. **Concurrency:** Do shared/per-target aspects receive concurrent calls?
9. **Per-call data:** Are timing/trace/error values in local contexts or wrongly placed in shared fields?
10. **Reentrancy:** Are nested advice, recursion, and context restoration handled accurately?
11. **Async:** Do invocation return and task completion differ?
12. **Threads:** Is `ThreadLocal` used with thread pools and executors?
13. **Exceptions:** Do advice failures and target failures clean up and preserve contracts?
14. **Proxy paths:** Do all callers needing advice actually go through proxies?
15. **Weaving:** If not using proxies, are classes/join points actually woven?
16. **Observability:** Are instance counts, association counts, and advice execution counts tracked separately?
17. **Performance:** Are instance/cache entry counts and allocations appropriate for real load?
18. **Lifecycle tests:** Are success, error, shutdown, unload, concurrency, and async cases tested?
19. **Security:** Are requests/targets/Throwables containing sensitive data accidentally retained?
20. **Compatibility:** Do scopes and associations change when adding proxies, modules, classloaders, or upgrading engine versions?

## Conclusion

**The lifecycle of an aspect and the lifecycle of its intercepted object do not coincide by default.** One aspect instance can serve multiple targets; one target can be bound to dedicated state; multiple advice invocations can execute on the same instance; and per-invocation state can be managed with local variables without allocating new aspect instances.

Sound design starts by asking **which unit owns the state** — application, target, receiver, logical flow, thread, or invocation — then specifying **creation trigger, association key, owner, cleanup, and concurrency contract**. With proxies, you must also prove invocations pass through the handler; with weaving, verify the engine truly installs hooks at the right join points. With asynchrony, separate method call completion from task completion. A clear lifecycle model prevents mixed state, memory retention, context leaks, and false assumptions that “aspects are automatically created and destroyed with targets.”
