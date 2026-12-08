# Memory Leak Risks and Unintended Object Retention in Aspect Lifecycles (AOP)

In **Aspect-Oriented Programming (AOP)**, an **aspect** contains cross-cutting code (*advice*) applied at **join points** selected by **pointcuts**. An aspect may live for the entire application lifecycle, per object, per control flow, or under another instantiation policy if supported by the technology. The mismatch between **the aspect's lifecycle** and **the lifecycle of the data observed by advice** creates risks of *memory leaks* or *unintended retention* (keeping objects alive longer than expected).

For example, an application-wide shared aspect assigns `lastRequest = request` in a field. Once processing finishes, the request should no longer be needed, yet **the aspect still holds a strong reference to the request**. If the request retains a large payload, session, user context, or object tree, those objects remain *reachable* from a *GC root* and are not collected.

The risk is not limited to a single field. Listeners registered on a singleton event bus, `ThreadLocal` values on thread pools, metadata caches keyed by `Class`/`ClassLoader`, asynchronous callbacks, or proxies stored in long-lived registries can all **extend the lifetime of short-lived objects**. Conversely, **not every object staying alive after a call is a leak**: bounded caches and data retained intentionally per contract can still be valid retention.

This lesson presents **general AOP**, distinguishing aspect lifecycle strategies from object/resource lifecycles; it provides reference models, prevention strategies, testing methods, and a standalone runnable Java 17 example. Capabilities of each weaving/proxy mechanism, definitions of per-target/per-flow instances, and cleanup hooks vary by technology; do not assume all AOP tools share identical APIs or automatically reclaim resources for the programmer.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **memory leak**, **unintended object retention**, **temporary memory growth**, and **off-heap/resource leak**.
2. Explain the chain **GC root → strong reference → aspect/proxy/context → short-lived object** that keeps objects reachable.
3. Assess risks in singleton aspects, per-object aspects, per-control-flow aspects, and state stored inside advice.
4. Identify unregistered listeners/callbacks, `ThreadLocal` on thread pools, unbounded caches, and class-loader retention.
5. Understand why simple reference cycles are not necessarily leaks in a JVM using tracing garbage collection.
6. Design **ownership**, lifecycles, register/unregister patterns, `try/finally`, `AutoCloseable`, and appropriate cache bounds.
7. Read a Java 17 example demonstrating an event bus retaining aspects via listeners and how a `ThreadLocal` scope is restored across nesting/throws.
8. Test for leaks using retention measurements and heap analysis, rather than relying on `System.gc()` to assert timely collection.
9. Keep observational advice simple, minimal in sensitive data, and non-intrusive to business results or exceptions.

## 2. What Does Memory Leak Mean in Java?

A Java program is garbage-collected by the JVM, yet GC can only reclaim objects that are **no longer reachable from GC roots** under the collector's model. GC roots include references on running thread stacks, static fields, JNI handles, or other internal roots.

If an object is no longer needed by business logic yet remains reachable from a root via a reference chain, it **is not collected** even though no application logic intends to use it again.

```text
GC ROOT (static holder)
        |
        v
Long-lived Aspect instance
        |
        +--> lastRequest
                  |
                  v
             RequestContext
                  |
                  v
              BigPayload
```

If `lastRequest` still points to `RequestContext` after the call completes, that object and everything it references remain reachable.

### 2.1. A leak does not always mean unbounded growth

A `lastRequest` field retaining **one** last request causes unintended retention without necessarily growing the heap endlessly with request count. In contrast, a `List<Request>` that only adds without removing grows proportionally with call count.

Distinguish:

| Phenomenon | Description | Prudent conclusion |
| --- | --- | --- |
| **Unintended retention** | Data no longer needed is still referenced | Examine lifecycle and ownership |
| **Unbounded growth** | Retained items increase with no proper cap | High risk of running out of memory |
| **Valid cache retention** | Data intentionally retained within budget | Not necessarily a leak |
| **Temporary allocation spike** | Many objects allocated during a burst | May be GC'd later; does not prove a leak |
| **Off-heap/resource leak** | File handles, sockets, direct buffers, connections not returned on time | Can cause failures even if heap stays flat |
| **GC cycle** | A points to B and B points to A, both unreachable from roots | The JVM can reclaim this cycle |

A **reference cycle does not create a leak by itself** on a JVM using tracing GC. The danger is **a reference path to an overly long-lived GC root**.

### 2.2. Do not treat “GC hasn't run yet” as proof of a leak

After a request, the heap may still show old allocations because the JVM had no need to collect or kept committed heap regions. What matters is **objects remaining retained after appropriate GC cycles**, retention paths, age/continued growth, and business contracts.

`System.gc()` is only a request/hint in JVM configurations, guaranteeing neither immediate collection nor that a specific object disappears. Therefore, the runnable example in this article **does not test for leaks by waiting for a `WeakReference` to become null**; it deterministically measures reference structures and registration counts.

## 3. Why Aspect Lifecycles Create Specific Risks

In AOP, developers often write advice thinking of it as code “tacked onto many places,” yet fields on an **aspect instance** can live far longer than local variables of an advice invocation.

Suppose:

```java
class TrackingAspect {
    Object lastArguments;

    void observe(Object[] arguments) {
        lastArguments = arguments;
    }
}
```

This is an illustrative snippet, not a complete aspect. If `TrackingAspect` is an application-long singleton, `lastArguments` continues holding the argument array and its referenced objects **after the business method finishes**. If the array holds requests, payloads, or connections, retention cascades through the object graph.

Fix this by storing **small, immutable, intentional info**, such as call counts, join point kind, or a safely processed ID; or keep data in local variables without exporting it to a long-lived holder.

### 3.1. Each instantiation policy has a different retention scope

| Lifecycle policy | Binds instance to | Risks when holding state |
| --- | --- | --- |
| **Shared/singleton aspect** | One shared instance within technology scope | Fields can retain data from any request; risk of concurrent mixing |
| **Per-target/per-this** if supported | Corresponding target/`this` object | Instance lives with target-holding relation; can form cycles or registry retention |
| **Per-control-flow** if supported | One dynamic control-flow activation | Context not popped/removed on return/throw; wrong nested restore; wrong async propagation |
| **Per-type** if supported | Corresponding type/class | Metadata or caches may retain class loaders past unload time |
| **Per-invocation state** in local vars | Single advice execution | Usually short-lived, unless escaped into callbacks/caches/closures |
| **Custom scope** | Program-issued token or context | Ownership and teardown defined by the program |

The phrase “per-target” **does not guarantee zero leaks**. A global cache mapping target → aspect instance can keep targets alive forever if keys are strongly held. Conversely, an aspect holding a target field while the target holds the aspect creates a cycle, yet **if the entire cycle is unreachable from roots**, GC can still reclaim it.

### 3.2. An aspect instance is not an automatic resource manager

When an aspect instance goes out of scope, Java **does not invoke a reliable real-time destructor** to close sockets or files. A technology may provide lifecycle hooks/callbacks, so verify the specific contract.

Do not equate:

- **Instance no longer active in flow:** no longer used by that flow.
- **Instance no longer reachable:** GC can reclaim it later.
- **Resource closed:** must have explicit `close`/release following ownership.

These three events can happen at **different times**.

## 4. Cause 1: Fields in Shared Aspects Retaining Requests

A singleton aspect is convenient for counters/timing aggregators, yet inappropriate for storing all request objects.

Structurally dangerous code:

```java
final class UnsafeAspect {
    private final java.util.List<Object> requests =
            new java.util.ArrayList<>();

    void before(Object request) {
        requests.add(request);
    }
}
```

This is illustrative code **without a `main` program**. If `before` is called on every request and the list lacks removal/bounded retention, element count grows indefinitely over time. Furthermore, `Object` may be a huge data graph rather than a tiny string.

A better design:

```java
final class CountingAspect {
    private final java.util.concurrent.atomic.LongAdder calls =
            new java.util.concurrent.atomic.LongAdder();

    void before() {
        calls.increment();
    }

    long total() {
        return calls.sum();
    }
}
```

`LongAdder` suits certain high-load concurrent counters. `sum()` may not represent a strictly linearizable snapshot during concurrent updates, so do not use it as transactional proof if strong consistency is required. Yet it avoids retaining **entire requests** just to count calls.

### 4.1. Storing “last request” is still problematic

Even a single `lastRequest` field retains **at least one request** beyond its needed lifetime. If it holds credentials, user data, or streams, the impact goes beyond memory: privacy risks and retained resources.

If you need to inspect recent debug data, enforce **expiration, bounded size, masking of sensitive info, access controls, and purpose limits**. Do not blindly store raw `this`, `target`, or `args`.

### 4.2. Thread safety is an accompanying issue

Fields of a singleton aspect can be read/written concurrently by multiple advice executions. With a `currentRequest` field, request A can read a value written by B; this is simultaneously a functional bug and unintended retention.

Per-invocation local variables do not share that direct interference risk; however, if a local object **escapes** into a future, listener, or cache, its lifetime becomes governed by that holder.

## 5. Cause 2: Registering Listeners/Callbacks Without Unregistering

Advice may register callbacks to observe events, timers, or transaction outcomes:

```text
Global event bus / dispatcher (long-lived)
     |
     v
Registered listener or lambda
     |
     v
Captured aspect / target / request
     |
     v
Payload, session, closure data
```

With a callback like `aspect::onEvent`, the method reference object usually retains **the `aspect` receiver**. While the event bus keeps that callback in a long-lived list, the aspect also stays reachable. If the aspect holds a large payload, **the payload is retained too**.

This form of retention is particularly deceptive because the business call has ended yet the registry still holds on.

### 5.1. Design registrations with closing handles

Ideally, registration APIs return a **cancellable handle**:

```text
registration = bus.register(listener)
try:
    runScopedOperation()
finally:
    registration.close()
```

This is pseudocode. Calling `close` must remove the listener from the registry, handle repeated closes if required by contract, and avoid disrupting other active handlers.

Not every listener is short-scoped: an application-wide listener living until app shutdown can be valid. Yet its manager must define **when to unregister**; you cannot rely on GC to delete a callback strongly held by a registry.

### 5.2. Listeners retaining objects via lambdas

Lambda example:

```java
void subscribe(EventBus bus, RequestContext request) {
    bus.onEvent(event -> audit(request, event));
}
```

This is an **illustrative snippet with undefined types**. The lambda captures `request` and may also capture the receiver or other variables needed by `audit`. If `bus` is long-lived, it keeps `request` alive just as long. Putting this code inside advice does not weaken the capture.

The solution is unregistering at the proper lifecycle point or passing **minimal non-sensitive data** instead of retaining the entire request.

## 6. Cause 3: Uncleaned `ThreadLocal` on Thread Pools

`ThreadLocal` can store context for a synchronous execution flow:

```text
Thread pool worker
   |
   +--> ThreadLocal state
           |
           v
        Context / Aspect instance
           |
           v
       Large request graph
```

Thread pools keep worker threads alive across many requests. If advice calls `set(context)` and forgets `remove()` or restoring the prior value, the context lingers on the thread and is seen by subsequent requests. The issue is **retention and context leakage**, not just heap usage.

### 6.1. Proper cleanup in `finally`

Basic pattern when certain **no parent scope exists**:

```java
CONTEXT.set(context);
try {
    return operation.run();
} finally {
    CONTEXT.remove();
}
```

This is **pseudocode with undefined names**. `finally` covers both normal returns and exceptions after entering `try`. Yet **nested scopes** require more care: if a parent context already exists, you must **restore the parent**, not wipe everything.

### 6.2. Nested scope: save before and restore after

```java
Context previous = CONTEXT.get();
CONTEXT.set(current);
try {
    runBody();
} finally {
    if (previous == null) {
        CONTEXT.remove();
    } else {
        CONTEXT.set(previous);
    }
}
```

This is an illustrative snippet. It lets outer scopes survive after inner scopes finish. However, if `null` can be a **valid context value distinct from “no mapping”**, a clearer state policy or stack structure is required; plain `ThreadLocal.get() == null` cannot distinguish the two.

### 6.3. Why `ThreadLocal` does not equal request scope

One request can span multiple threads; one thread can handle multiple requests sequentially. With executors, `ThreadLocal` values from the submitting thread **do not automatically transfer** to workers.

Even with deliberate propagation, you need rules to **restore prior state on the worker and clean up at task end**. Passing an entire aspect instance with mutable data across threads also demands concurrency control.

### 6.4. `ThreadLocal`'s weak keys do not rescue strong values

Certain JVM `ThreadLocalMap` implementations hold keys weakly yet values strongly. That does not make forgetting `remove()` safe: **values can still be retained** via unexpunged entries, especially on long-lived threads.

Avoid arguing “ThreadLocal gets GC'd automatically when the key disappears,” or “a new ThreadLocal per request needs no cleanup.” Reliable prevention rests on **ownership and teardown**.

## 7. Cause 4: Unbounded Caches in Aspects

Aspects often cache data to reduce reflection or pointcut matching overhead:

- `Method`, `Class`, and annotation metadata;
- Signature parsing results;
- Proxy/target objects;
- Caller information;
- Business results;
- Idempotency keys or tracking data.

An unbounded `static Map<Key, Value>` can retain both keys and values indefinitely. Caching a small fixed set of metadata in a small app can be completely fine; risk arises when **key counts grow unboundedly, objects are large, or class loaders must be unloaded**.

### 7.1. Risks with class loaders

In plugin, container, or hot-reload environments:

```text
Application-wide static cache
   |
   +--> Class<?> or Method
           |
           v
       Class metadata / defining ClassLoader
           |
           v
      Associated classes and data
```

If a cache lives in a long-lived loader while keys/values retain classes loaded by a short-lived loader, old classes/loaders may fail to be freed on time. This is **class-loader retention**, affecting heap or metadata regions depending on JVM internals.

### 7.2. `WeakHashMap` is not an absolute guarantee

Java provides `WeakHashMap` with **weak keys**, yet values are held strongly per map contract and can **reference keys back**. For example:

```text
WeakHashMap weak key -> strongly held value
                              |
                              +--> references the same key
```

If a value strongly holds the key, the key stays reachable from the map via the value; weak keys **cannot break** that retention path.

For long-lived caches, determine:

- Whether keys and values retain objects/class loaders from shorter scopes;
- Whether entries have expiration/size limits;
- How entries are cleared when plugins/modules/targets end;
- Concurrency and atomicity levels during computation/caching;
- Whether data can be recomputed after eviction;
- Whether a cache scoped to the class loader lifecycle is needed instead of a global static one.

### 7.3. Retaining `Method` or `Class` has specific consequences

A `Method` references its declaring class metadata. A global cache storing many `Method` objects from dynamically generated class loaders can retain related metadata longer than desired. Do not apply weak references mechanically; **designing around class ownership and cache scope** is more reliable.

## 8. Cause 5: Long-Lived Proxies, Targets, and Registries

Proxy-based AOP introduces additional reference paths:

```text
Long-lived registry
      |
      v
Proxy
      |
      v
Interceptor chain
      |
      +--> Target
      +--> Aspect instance
      +--> Captured context
```

If a global registry keeps a proxy alive forever, the interceptor chain and target pointed to by the proxy stay alive too. A target holding a back-reference to its proxy forms a **cycle**, yet that cycle is not a leak by itself if unreachable from GC roots.

What matters is what **registries, static singletons, and session maps** actually hold, and whether registries are updated when a module or object reaches the end of its lifecycle.

### 8.1. Per-target aspects can also be retained too long

Some strategies create aspect instances per target or per `this`. If the mechanism maintains a mapping from target to instance and that mapping lives too long, it can keep targets or aspects alive unintentionally.

Do not conclude every per-target policy uses a leaky strong map; instance storage, weak references, and teardown are **implementation details**. Still, verifying target lifetimes and registry mechanics remains necessary.

### 8.2. Self-invocation and bypass paths are not leaks

Calling a target directly or invoking `this.otherMethod()` can bypass a proxy. This is an **AOP coverage bug**, distinct from memory retention. However, it can indirectly cause retention if cleanup advice runs only through the proxy while another path allocates resources without closing them.

Separate “are pointcuts and interception applied properly?” from “which resources/state are being retained?”. Never fix leaks by loosening wildcards without understanding execution paths.

## 9. Cause 6: Callbacks, Futures, and Asynchronous Tasks

Advice may attach a callback after creating a `CompletableFuture`:

```java
future.whenComplete((result, error) -> {
    // This callback may capture context or the aspect instance.
});
```

This is an illustrative snippet. While the future is incomplete and held by a scheduler, queue, or application, the callback and its captured objects stay reachable. Even once the future finishes, **retention depends on task references and implementation**, which cannot be inferred solely from `whenComplete`'s signature.

### 9.1. Synchronous return differs from actual task completion

A method returning a pending `CompletableFuture` has **returned normally**, so after-returning advice around the future-creating method runs before the actual work finishes. Cleaning up context/resources immediately at return can strip the task of context or close resources mid-flight.

Conversely, holding context forever just because you do not know when the future ends causes leaks. Identify the **task owner**, completion callbacks, and appropriate cancellation/timeout conditions.

### 9.2. Task cancellation does not automatically free all references

Cancelling may not immediately halt underlying work or drop registered callbacks. A hung task can retain its stack, local variables, closures, and captured objects. Enforce time budgets, cleanup rules, and termination/reconciliation mechanisms fitting the task's nature.

Never put a `finally` around **the scheduling function** and claim resources of **the asynchronous task** have been released.

## 10. Java 17 Example: Listeners Retaining Aspects and How to Unregister

This example intentionally builds **an application-lifecycle registry** and aspects carrying illustrative payloads. It proves reference retention deterministically via **registered listener counts**, rather than relying on timely GC runs.

The program also includes a **thread-scoped** model that restores parent context and cleans up on errors. This is plain Java simulating aspect data lifecycles; **not a full AOP weaver**.

Save to `AspectRetentionDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public class AspectRetentionDemo {
    static final class EventBus {
        private final List<Consumer<String>> listeners = new ArrayList<>();

        Registration register(Consumer<String> listener) {
            listeners.add(listener);
            return new Registration(this, listener);
        }

        void unregister(Consumer<String> listener) {
            listeners.remove(listener);
        }

        int count() {
            return listeners.size();
        }

        void publish(String event) {
            for (Consumer<String> listener : List.copyOf(listeners)) {
                listener.accept(event);
            }
        }
    }

    static final class Registration implements AutoCloseable {
        private EventBus bus;
        private Consumer<String> listener;

        Registration(EventBus bus, Consumer<String> listener) {
            this.bus = bus;
            this.listener = listener;
        }

        @Override
        public void close() {
            if (bus != null) {
                bus.unregister(listener);
                bus = null;
                listener = null;
            }
        }
    }

    static final class TraceAspect {
        private final String id;
        private final byte[] snapshot = new byte[64 * 1024];

        TraceAspect(String id) {
            this.id = id;
        }

        void onEvent(String event) {
            System.out.println("EVENT " + id + ":" + event);
        }

        String id() {
            return id;
        }
    }

    private static final EventBus GLOBAL_BUS = new EventBus();
    private static final ThreadLocal<TraceAspect> CURRENT =
            new ThreadLocal<>();

    static void withScope(String name, Runnable action) {
        TraceAspect previous = CURRENT.get();
        CURRENT.set(new TraceAspect(name));
        try {
            action.run();
        } finally {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }

    public static void main(String[] args) {
        for (int i = 1; i <= 2; i++) {
            TraceAspect aspect = new TraceAspect("leaky-" + i);
            GLOBAL_BUS.register(aspect::onEvent); // Handle never closed.
        }
        System.out.println("LEAKY retained=" + GLOBAL_BUS.count());
        GLOBAL_BUS.publish("PING");

        EventBus scopedBus = new EventBus();
        for (int i = 1; i <= 2; i++) {
            TraceAspect aspect = new TraceAspect("safe-" + i);
            try (Registration ignored =
                    scopedBus.register(aspect::onEvent)) {
                scopedBus.publish("PING");
            }
            System.out.println("SAFE retained=" + scopedBus.count());
        }

        withScope("outer", () -> {
            System.out.println("CURRENT " + CURRENT.get().id());
            withScope("inner", () ->
                    System.out.println("CURRENT " + CURRENT.get().id()));
            System.out.println("RESTORED " + CURRENT.get().id());
        });
        System.out.println("OUTSIDE "
                + (CURRENT.get() == null ? "none" : "unexpected"));

        try {
            withScope("failed", () -> {
                System.out.println("CURRENT " + CURRENT.get().id());
                throw new IllegalArgumentException("bad input");
            });
        } catch (IllegalArgumentException error) {
            System.out.println("CAUGHT " + error.getMessage());
        }
        System.out.println("AFTER_FAILURE "
                + (CURRENT.get() == null ? "none" : "unexpected"));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 AspectRetentionDemo.java
java AspectRetentionDemo
```

Deterministic stdout produced by the program:

```text
LEAKY retained=2
EVENT leaky-1:PING
EVENT leaky-2:PING
EVENT safe-1:PING
SAFE retained=0
EVENT safe-2:PING
SAFE retained=0
CURRENT outer
CURRENT inner
RESTORED outer
OUTSIDE none
CURRENT failed
CAUGHT bad input
AFTER_FAILURE none
```

### 10.1. Why does `GLOBAL_BUS` retain the aspects?

`GLOBAL_BUS` is static, and `listeners` is a list of strong references. A callback created via `aspect::onEvent` retains the `aspect` receiver. Retention path:

```text
Static GLOBAL_BUS
   -> EventBus.listeners
      -> Consumer callback
         -> TraceAspect
            -> byte[] snapshot
```

In the “leaky” loop, the code does not keep the returned `Registration` to close it; listeners remain in `GLOBAL_BUS`. After the loop ends, the local `aspect` variable is no longer the main reason objects stay alive: **the long-lived registry still retains the callbacks**.

`LEAKY retained=2` **does not measure actual leaked bytes** and does not prove whether the JVM ran GC. It shows the registry holds two registrations, each callback referencing an aspect holding a snapshot.

### 10.2. Why does `try-with-resources` prevent retaining listeners outside scope?

`scopedBus.register(...)` returns a `Registration` implementing `AutoCloseable`. When `try` finishes, Java calls `close()` even if the `try` body throws on guarded control paths. `close()` removes that exact callback from the list.

Thus each iteration prints `SAFE retained=0`. No `System.gc()` is needed, and no claim is made that objects were immediately freed; only the observable guarantee that **the registry no longer retains closed listeners**.

### 10.3. Why is `Registration.close()` idempotent in the example?

After the first close, it sets `bus=null` and `listener=null`. If called again, `if (bus != null)` does not run, preventing double unregistration. This is a convenient pattern for **unregistration handles**.

If a real event bus allows the same listener identity to be registered multiple times, concurrency, or token-based closing, a stronger registration API than `List.remove(listener)` is needed; the example runs sequentially and each listener is a distinct callback.

### 10.4. Why does the inner scope restore outer?

`withScope` saves `previous=CURRENT.get()` before replacing context. When inner ends, `finally` puts back `previous=outer`, making `RESTORED outer` work. When outer ends with no previous value, code calls `CURRENT.remove()`.

If inner always called `CURRENT.remove()`, outer would lose its context before finishing. If cleanup were missing on exceptions, `AFTER_FAILURE` could see stale state on a reused thread.

### 10.5. Limitations to remember

- The example has no AOP compiler, pointcut language, bytecode weaving, or automatic proxies.
- `snapshot` only illustrates memory retention graphs, not real business data.
- Do not use GC to verify physical object lifetimes.
- `EventBus` uses `ArrayList`, unsafe for concurrent registration changes; the program runs sequentially.
- `ThreadLocal` only demonstrates per-thread context and nested scopes; no propagation to executors/async exists.
- Cleaning up a registration does not undo external effects, files, or transactions; each resource has its own contract.
- In real programs, do not store sensitive info inside snapshots or dump it to logs.

## 11. How to Use Strong, Weak, and Soft References?

Java offers several reference types with different semantics. Understand them before blindly replacing every aspect field with `WeakReference`.

| Type | General meaning | Caveats |
| --- | --- | --- |
| **Strong reference** | Keeps object reachable normally | Right when the object genuinely belongs to the holder's lifecycle |
| **WeakReference** | Does not by itself keep object alive solely via the weak ref | Can be cleared whenever GC decides; do not use for data that must stay alive |
| **SoftReference** | May be cleared by collector per memory policy | Does not replace budgeted caches with eviction policies |
| **PhantomReference** | For observing collection stages with `ReferenceQueue` | Not a synchronous resource-closing handle; requires coordinated design |

If data must remain present for an active business task, switching to weak refs can cause **unexpected loss of valid data**. If data is no longer needed, dropping strong references at the **right ownership boundary** is usually simpler and cleaner.

### 11.1. Do not use weak references to dodge cleanup

An unregistered callback left in a registry can still consume resources or execute unwanted logic even if it holds only a weak ref to the target. If the listener runs after the target vanished, it must handle null results; the listener itself may stay in the registry forever.

Weak listeners can be used when the architecture genuinely needs them and APIs support them, yet **explicit unregistration** remains easier to verify.

### 11.2. Weak-key caches with reference cycles through values

With `WeakHashMap<K,V>`, keys are weak yet values are held strongly by the map. If `V` holds `K`, a strong path from map through value to `K` still exists. Programmers must inspect **the whole reference graph**, not just the map type.

## 12. How to Diagnose Leaks in AOP Applications?

A systematic diagnostic approach:

1. **Identify symptoms:** rising post-GC heap usage, growing instance/registration counts, GC latency, OOME, or exhausted off-heap resources.
2. **Create a controlled repeatable workload:** same request set, increasing iterations, no random data variation.
3. **Wait for reasonable steady state:** distinguish short-lived objects from truly retained objects.
4. **Measure retained objects:** aspect instances, request contexts, payloads, callbacks, proxies, cache entries, and thread-local values.
5. **Take heap dumps in an appropriate environment:** watch out for sensitive data in dumps.
6. **Find paths to GC roots:** trace which registry, static field, thread, callback, or class loader keeps supposedly dead objects alive.
7. **Inspect dominator tree / retained size:** which holder is responsible for retaining the whole large graph.
8. **Check after teardown:** were registrations closed, scopes removed, caches evicted, modules unloaded?
9. **Fix at the true owner:** not by calling `System.gc()`, nulling non-owning refs, or merely increasing heap size.
10. **Re-run workload:** compare identical metrics and keep a regression test.

### 12.1. Common JVM diagnostic tools

You can use **Java Flight Recorder (JFR)**, heap dump analyzers, Java Mission Control, or JDK commands like `jcmd` as supported by your environment. Example generic syntax on suitable JDKs:

```bash
jcmd <PID> GC.class_histogram
jcmd <PID> GC.heap_dump heap.hprof
```

`<PID>` is a placeholder to replace with the actual PID; these are **sample diagnostic commands**, not commands to run verbatim. Exact option names, permissions, and overhead must be checked for the JDK/JVM in use. Heap dumps can contain tokens, PII, or business data; create/store/share them only under proper security policies and operational budgets.

A **class histogram** shows object/byte counts per class at snapshot time, yet does not explain **who is retaining** them. Heap analysis with **paths to GC roots** and **retained size** traces back to the responsible registry/cache/aspect.

### 12.2. “Retained size” differs from “shallow size”

A `TraceAspect` object can have a tiny **shallow size** while holding `byte[]`, requests, and many other objects. **Retained size** represents the memory that would become unreachable if a holder were removed from the graph (per dominator analysis). Therefore finding holders with large retained size is usually more informative than inspecting aspect instance size alone.

### 12.3. Measure against baselines across repeated cycles

A good test can:

- Run N requests / open and close scopes;
- Check registration counts return to **0** after each cycle when no long-lived listeners exist;
- Check caches stay within designed budgets;
- Check thread-pool contexts do not leak to subsequent jobs;
- Capture/compare heaps across multiple cycles once the system reaches steady state.

Do not conclude from a single heap snapshot that every large object is leaked. Pair **lifetime expectations** with concrete retention evidence.

## 13. Designing Explicit Ownership to Prevent Leaks

Practical rule: **whatever mechanism creates/registers/holds an object must know the condition that ends its ownership**.

| Object or binding | Who usually owns it? | Ending action to consider |
| --- | --- | --- |
| Per-call listener | Advice/scope that registered it | `unregister` or `Registration.close()` |
| Per-thread context | Scope that opened context | Restore parent or `ThreadLocal.remove()` |
| App-wide metadata cache | Cache management component | Evict by cap/TTL, clear per module |
| Proxy for a target | Container/registry creating the proxy | Drop references when target is no longer used |
| Async callback | Task owner and completion pipeline | Finish/cancel per contract, detach callbacks as appropriate |
| Connection/file/lock | Code that acquired it | `close`/`unlock` on every valid exit path |
| Per-flow aspect instance | Instantiation/scope mechanism | Unbind after return/throw, handle nesting/async |

Not every object needs `close()`. Plain Java objects simply need **not to be strongly held beyond their required lifetime**; finite resources must be closed per their own contracts.

### 13.1. Place state at the narrowest sufficient lifecycle

If advice only needs to measure the duration of **a single call**:

```text
around:
    start = monotonicClock()
    try:
        return proceed()
    finally:
        recordElapsed(monotonicClock() - start)
```

This is pseudocode. `start` can be a **local variable**, needing no field on a singleton aspect. When the call ends, local variables are not retained further unless captured/escaped.

If multiple join points in a dynamic flow need to share state, per-flow scope can fit **when supported by the technology**, provided lifecycle and cleanup are sound.

### 13.2. Separate observational data from original business objects

Instead of storing `RequestContext`, sometimes you only need:

- Allowlisted operation name;
- Correlation ID with clear retention rules;
- Counters or duration totals;
- High-level error labels without payload;
- Values truncated/anonymized per policy.

Retaining raw objects can hold entire data graphs and increase data-exposure risks in heap dumps/logs.

## 14. Relationship with Pointcuts and Weaving Scope

An aspect can have a broad pointcut applying to thousands of join points. That multiplies **registrations or object captures** if advice performs them every time.

Widening a pointcut without adjusting lifecycle cleanup can turn a small leak into a severe leak. Check:

- Which join point kinds are selected (method execution/call/field access if supported);
- How many times advice runs per logical request;
- Whether around advice calls `proceed` multiple times;
- Whether multiple aspects/proxies stack together;
- Which paths bypass cleanup by skipping proxies or unwoven classes;
- If an exception occurs inside `before` advice, whether scope cleanup is already set up.

Do not try to “fix a leak” merely by reducing log frequency without removing **strong retention paths**.

### 14.1. Around advice and retries

```text
Retry(RegisterListener(Target))
RegisterListener(Retry(Target))
```

These two structures can register different numbers of listeners. In the first, each attempt may register a listener; forgetting to close increases retained listeners with attempts. In the second, an outer scope may register once for the whole request if implemented that way.

Ordering here is illustrative; technologies have their own precedence rules. What matters is **every successful registration must have matching teardown by the right owner**.

### 14.2. Exceptions and resource leaks

Advice allocates context, then calls `proceed()`. If the target throws, cleanup placed only in after-returning will not run. A `finally`/after-always behavior fits better when resources must be released on both returns and throws.

Yet if resource allocation happens **before entering the protected region**, an error during partial allocation can miss cleanup. The **acquire → enter protected scope → use → cleanup** discipline must cover partial acquisitions too.

## 15. Concurrent Invocations: Do Not Mix State Across Callers

Singleton aspects are often used concurrently. If one stores an `Object[] lastArgs` or `Request current` in a field, invocations A and B can overwrite each other.

```text
Thread A: before(A) -> aspect.current = A
Thread B: before(B) -> aspect.current = B
Thread A: after()  -> reads B (wrong)
```

This is a **race condition / logic bug** even before GC becomes an issue. If A and B carry sensitive data, shared state can also leak data across users.

Design practices:

- Use local variables for per-call data;
- Use a context scope with explicit teardown when multiple join points must share data;
- Use appropriate concurrent structures for **genuinely global** metrics;
- Minimize object captures and bound retention;
- Verify listeners/registrations can close safely under contention;
- Never share a mutable `ArrayList` like the demo's `EventBus` across threads without synchronization.

## 16. Lifecycle and Leak Testing Matrix by Scenario

| Scenario | What to verify |
| --- | --- |
| 1,000 normal calls | Not left with 1,000 listeners/contexts if meant to be temporary |
| Target throws exception | Context and registrations are cleaned up |
| Before advice throws | Resources allocated prior to error are rolled back properly |
| Nested scope | Inner ending does not clear outer context |
| Thread pool repeats requests | No leftover context from prior request |
| Async task cancelled/timed out | Callbacks/resources handled per ownership |
| Singleton aspect with fields | Does not retain `args`/`target` past lifecycle |
| Per-target aspect | No long-lived registry retaining expired targets |
| Per-flow aspect | Unbinds on root return/throw per technology |
| Proxy registry | Drops proxy/target references on teardown |
| Hot reload module/plugin | Does not retain old class loaders via caches/listeners |
| Multi-key cache | Does not exceed limits/TTL |
| Weak-key cache | Values do not point back to keys unnecessarily |
| Multiple retry attempts | Register/close counts balanced per attempt |
| Logging-only advice | Does not alter business values/exceptions |
| High load and concurrency | No mixed context, no races during cleanup |

### 16.1. Useful assertions

For an event bus with `listenerCount()`, verify:

```text
before = listenerCount()
openScope(); runOperation(); closeScope()
assert listenerCount() == before
```

This is **pseudocode**. For request scopes on thread pools, after a task finishes you can submit a verification task on the same worker under an appropriate test setup to confirm no context lingers. When testing memory retention, checking **paths to root** is stronger than merely counting objects.

### 16.2. When should you not assert objects were GC'd?

If a test demands “within 50 ms after `close()`, `WeakReference.get()` must be null,” the test will be **flaky** because GC makes no timing guarantee. Instead, assert **registrations were detached**, maps/scopes have expected sizes, and heap graphs show no strong paths after teardown in appropriate inspection tools.

Weak references and `ReferenceQueue` are helpful in some tests/analyses, yet design tests so GC timing is not a rigid pass/fail criterion.

## 17. Common Mistakes

| Mistake | Why it is dangerous | How to avoid |
| --- | --- | --- |
| Storing `Object[] args` in a singleton aspect | Retains payloads/requests from a long-lived GC root | Store only minimal data or keep scope-local |
| Appending every request to a debug list | Unbounded growth | Use bounded buffers/metrics |
| Registering listeners without unregistering | Event bus retains callbacks and captured contexts | Registration handles + teardown |
| Forgetting `ThreadLocal.remove()` | Thread pool retains state / mixes requests | `try/finally`, restore parent |
| Inner scope calling `remove()` unconditionally | Loses outer context | Save previous and restore |
| Believing weak keys always prevent leaks | Values can point back to keys | Inspect strong graph and ownership |
| Thinking reference cycles always leak | Misdiagnoses root cause | Check paths to GC roots |
| Caching `Class`/`Method` forever in global maps | Can retain old class loaders | Scope caches to loader/lifecycle with eviction |
| Keeping proxies in uncleaned static registries | Retains targets/interceptors/graphs | Remove proxies per lifecycle |
| Capturing requests in long-lived futures | Retains data/resources too long | Use minimal context, completion/cancellation handling |
| Using `System.gc()` to “fix leaks” | Does not remove strong references | Eliminate unintended retention paths |
| Assuming flow end means object disappears | Confuses deactivation with GC | Separate logical scope from object reachability |
| Relying on GC to close files/sockets | No guaranteed closing time | `AutoCloseable`/`finally` in right scope |
| Testing only success paths | Leaks on throws or `before` failures | Test all exit paths |
| Merely raising heap limits | Masks symptoms without fixing retention source | Analyze retained sizes / paths to root |
| Logging whole objects to diagnose leaks | Leaks data and increases overhead | Truncate, mask data, restrict access |

## 18. Applied Exercises with Answers

### Exercise 1 — Singleton retaining request

A singleton aspect has a `lastRequest` field assigned on every call. After the last call finishes, is that request guaranteed ready for GC?

**Answer:** No. While the aspect stays alive and the field still points to the request, the request remains reachable; the object graph referenced by the request can also stay reachable. It may not grow unboundedly, yet it can be unintended retention.

### Exercise 2 — Listener method reference

`GLOBAL_BUS.register(aspect::onEvent)` is called per request without saving the handle. Why do the aspects not vanish when local variables go out of scope?

**Answer:** The event bus holds the callback, and the callback holds the aspect receiver. The strong path from the global bus keeps the aspects reachable. Unregister according to lifecycle.

### Exercise 3 — Thread pool

Advice calls `CONTEXT.set(request)` and forgets `remove()`. The thread is reused by a pool. What risks arise?

**Answer:** The old request can be retained and a new request can mistakenly read the stale context. Cleanup should be in `finally` and restore parents when nested scopes exist.

### Exercise 4 — Cycle

A target has a field pointing to its proxy, and the proxy points to the target. Is this definitely a memory leak?

**Answer:** No. A cycle by itself can be reclaimed by tracing GC if unreachable from GC roots. Only if a long-lived registry still holds the proxy does the whole cycle stay retained.

### Exercise 5 — WeakHashMap

`WeakHashMap<Class<?>, Metadata>` has `Metadata` values holding the `Class<?>` key back. Do weak keys guarantee the class gets collected?

**Answer:** No. The map holds values strongly; values pointing back to keys create strong paths keeping the class alive. Inspect the full object graph, cache bounds, and class loader lifecycle.

### Exercise 6 — Flow ends

A per-control-flow aspect is unbound from activation when the root returns. Must the object be GC'd immediately and auto-close connections?

**Answer:** No. Unbinding scope is logical behavior; GC timing is unguaranteed and off-heap resources need contract-based cleanup.

### Exercise 7 — Async

Advice creates a future callback capturing the entire request. The future stays pending for a long time. What can be retained?

**Answer:** The callback can keep the request and related objects alive as long as it stays reachable via the future/task/queue. Consider task deadlines, cancellation/completion, and minimal captured data.

### Exercise 8 — Debugging leaks

A heap histogram shows many `RequestContext` instances. Can we conclude a singleton aspect is the culprit?

**Answer:** Not yet. A histogram only gives object counts by class; you must trace **paths to GC roots** and find the real holder/dominator. Retention could be in a cache, listener, queue, `ThreadLocal`, or business code.

### Exercise 9 — Ensuring cleanup

Advice calls `register()` then calls the target, unregistering only in after-returning. What happens if the target throws?

**Answer:** After-returning does not run on the throw path, risking un-unregistered listeners. Use `finally`/after-always or handles with explicit teardown on guarded exit paths.

### Exercise 10 — Retries and registrations

Structure `Retry(Register(Target))` runs two attempts. If each `Register` creates a listener without closing, how many listeners can be added?

**Answer:** In a model where retry re-executes the inner chain twice, two listeners can be added for one logical request. Clean up **per attempt** or organize an outer scope with the right responsibility.

## 19. Key Takeaways

- **An aspect instance and the data it holds can have very different lifecycles.** A long-lived holder can unintentionally retain short-lived objects.
- **GC relies on reachability from roots**; reference cycles do not automatically leak, while statics/listeners/`ThreadLocal`/caches/proxies can create strong retention paths.
- Singleton/per-target/per-flow are **lifecycle strategies**, not automatic guarantees of object reclamation or resource closing.
- **Listeners must be unregistered on time**; `ThreadLocal` must be removed/restored; caches need bounds and ownership; async callbacks need clear scopes.
- **`WeakReference`/`WeakHashMap` do not replace intentional teardown**, and `System.gc()` cannot fix strong retention paths.
- In Java 17, prefer **local variables, `try/finally`, `AutoCloseable`, and minimal observational data** for short scopes.
- To prove a leak source, trace **paths to GC roots and retained sizes** under controlled workloads, rather than staring at total heap numbers alone.
- Observational advice must preserve **business results, exceptions, and execution counts**, avoiding needless request/target retention or logging sensitive data.
