# Reflection, Context Packing, and Memory Allocation in AOP

In *aspect-oriented programming* (AOP), a business call can be intercepted at a *join point* so that advice can observe or alter its behavior. To do so, the AOP engine may have to locate the target method via **reflection**, pack the method and arguments into an **invocation context**, and allocate objects or temporary buffers. These are three related yet **distinct** cost sources: not every AOP mechanism uses reflection, not every advice requires a context object, and not every object created in source code becomes an actual heap allocation after JVM optimizations.

This lesson explains these mechanisms at a general AOP level, how to manage context data lifetimes, how to measure actual allocations, and how to optimize without breaking advice semantics.

## 1. Placing Reflection and Context Properly in AOP

- **Join point:** a point in program execution where intervention can occur; the join point set depends on the AOP model, such as method execution or method calls.
- **Pointcut:** selects join points where advice applies using static or dynamic conditions.
- **Advice:** logic running before, after, on error, or around the original work at a join point.
- **Proxy:** one way to route calls through an intermediate dispatch layer. Another mechanism can insert instructions into bytecode via *weaving*.
- **Invocation context:** data bound to **one specific execution**: method/join point, target object, arguments, advice chain state, correlation data, or result/exception.
- **Reflection:** the ability to inspect or invoke program elements via runtime metadata, such as `java.lang.reflect.Method` and `Method.invoke`.

Diagram of a typical implementation:

```text
Caller
  │
  ▼
Proxy / entry point
  │  look up join point metadata
  │  prepare arguments and context
  ▼
Advice 1  →  Advice 2  →  Target Method
   ▲             ▲              │
   └─────────────┴──── return / throw
  │
  ▼
Caller
```

In this diagram, the runtime may use reflection to invoke the target. However, a proxy may also call the method directly or use *method handles*; a woven program may execute advice as ordinary Java/bytecode instructions inside the method body. Never assume that every arrow on the call path entails a `Method.invoke` call or an object allocation.

### Distinguishing Initialization Cost from Per-Call Cost

| Work | Typical Timing | Performance Implication |
|---|---|---|
| Reading annotations, analyzing types, building pointcuts | Initialization / class loading; sometimes runtime | Affects startup and metadata caching |
| Finding or creating `Method` objects, advice chains, proxy classes | Setup or first call; depends on implementation | Can be amortized across many calls |
| Evaluating dynamic pointcuts | May repeat at every join point | Affects hot paths if conditions are complex |
| Creating `Object[]` arrays, boxing arguments | When calls must represent arguments as objects | Can create allocation/GC pressure |
| Creating context holding method, target, args, chain index | Often per invocation, if required by implementation | Affects allocation rate and retention |
| Executing advice and invoking target | Each actual activation | CPU, exception handling, I/O, locking per advice content |
| Releasing references and context resources | Upon completion or cleanup | Determines whether data stays alive too long |

A single call may create **one shared context for the entire chain** or **multiple separate contexts per advice**. The two models have very different resource behaviors. Read the tool's execution path or profile allocations rather than inferring from the number of advices.

## 2. How Does Reflection Appear?

Java reflection provides APIs such as `Class<?>`, `Method`, `Constructor<?>`, `Field`, and `Annotation`. In method-level AOP, metadata is used to know method names, parameter types, annotations, or pointcut decisions. Invoking the target can be done via:

```java
Method method = target.getClass().getMethod(
    "calculate", int.class, int.class
);
Object result = method.invoke(target, 100, 15);
```

This is an **illustrative snippet**, valid only when `target` has a public `calculate(int, int)` method; it is not a standalone program.

`Method.invoke` has important characteristics:

1. Accepts target and parameters as `Object` or `Object[]` at the API boundary, so primitive values may require boxing and primitive results are returned via wrappers.
2. Has dynamic dispatch overhead and access/invocation rules depending on the JDK, call-site state, and current optimization level.
3. If the target method itself throws an exception, `Method.invoke` typically wraps it in `InvocationTargetException`; preserving target exception semantics requires handling `getCause()` properly.
4. For instance methods, the target object must match the declaring type; argument count and value types must be compatible.
5. Java module/access rules still apply. Do not arbitrarily use `setAccessible(true)` to bypass encapsulation; certain accesses can be rejected with `InaccessibleObjectException`.

### Should `Method` Be Looked Up on Every Call?

If the pointcut already knows the target method during setup, looking it up via `getMethod(...)` on every invocation is usually redundant work. Immutable metadata can be prepared and cached per method or per class and reused.

```text
Without cache:
call → look up Method → inspect metadata → create context → invoke target

With proper cache:
startup/first use → look up Method + prepare metadata
call              → fetch prepared metadata → create context (if needed) → invoke target
```

**Caching metadata does not mean caching all contexts.** `Method` or immutable advice lists can be shared across invocations; arguments, results, exceptions, `proceed()` indices, and re-invocation state usually belong to individual invocations. Mistakenly sharing these causes request leaks, corrupted parameters, and thread races.

Caching also has costs: resident memory, invalidation across different class loaders, and risk of retaining `Class`/`Method`/class loaders unnecessarily. Cache keys must account for class loaders and method signatures where appropriate; two classes with the same name loaded by different class loaders are distinct types.

### How Do Reflection, Method Handles, and Direct Calls Differ?

| Call Path | Characteristics | What to Check |
|---|---|---|
| Ordinary static/virtual Java call | Call site has richer type info | Inlineability and target type stability |
| `Method.invoke` | Passes through reflection API, args/result as objects | Boxing, argument array, exception wrapper, JIT, and JDK |
| `MethodHandle.invoke` / `invokeExact` | Invokes via handle with defined method type | Creation/adaptation cost, exact signature types, call site |
| Woven bytecode | Advice can reside directly in transformed code | Code size, class loading, inlining, and join point scope |

There is no immutable speed ranking across all JDKs and workloads. Across Java versions, reflection implementations and JVM optimizations have evolved. Replacing `Method.invoke` with method handles solely believing it is "guaranteed faster" may yield no gain if actual call logic, type adaptation, or the advice chain is the bottleneck.

## 3. What Does Context Data Contain?

Context serving advice needs to answer: **which invocation is being processed, with what data, at what step, and with what outcome?**

A conceptual structure:

```text
InvocationContext
├── method / joinPoint metadata   ← often shareable
├── target                        ← reference to target object
├── arguments[]                   ← invocation-specific data
├── current interceptor index     ← invocation-specific state
├── start time / correlation id   ← observability data
├── attributes/map                ← extra values if needed
└── outcome / throwable           ← completion or failure
```

For a timing advice, there is no need by default to allocate a `Map<String, Object>`, copy all parameters, fetch all annotation names, and capture stack traces. Keeping only the start timestamp and required identity info suffices in many cases. Conversely, audit advice may need additional fields explicitly required by data specifications.

### Marshalling/Packing Cost

Packing context often includes several steps:

- Representing arguments via `Object[]` or a list, possibly boxing `int`, `long`, `double`, and other primitives.
- Creating a wrapper or invocation identity object.
- Obtaining method name, annotation info, or call-site descriptor symbols.
- Creating tag/attribute maps, correlation strings, metric labels, or argument snapshots.
- Creating closures/lambdas capturing references needed when interceptors continue or run asynchronously.
- If necessary, creating defensive copies to prevent data mutation between advices.

These steps can cause **CPU overhead**, **allocations**, **GC pressure**, and **retention**. They can exist independently: copying data burns CPU even if some structures are reused; holding a reference to a large object can keep substantial memory alive even when the context itself is tiny.

### References, Shallow Copies, and Deep Copies

`Object[] snapshot = args.clone()` creates a copy of the **array** containing references; it **does not deep copy** the referenced objects.

For example, if `args[0]` is a mutable `List`, both the original array and the cloned array can still point to that exact same list. An advice mutating the list can affect what another advice sees, despite cloning the array. Do not call `args.clone()` a completely immutable snapshot.

Three common options:

1. **No copy:** saves time/memory, but advices must honor a no-mutation contract or accept argument mutations.
2. **Shallow copy:** protects the argument array structure, not deep mutable state inside elements.
3. **Deep copy or conversion to immutable DTO:** costs extra CPU/memory and may be infeasible for resources, streams, or cyclic object graphs; apply only when isolation is truly needed.

If an advice modifies arguments and then calls `proceed()`, that may be an intentional AOP feature. "Optimizing" by cloning or removing argument clones without checking the contract can alter business outcomes.

## 4. Memory Allocation: Allocation vs. Retained Memory

Distinguish four concepts:

- **Allocation count:** number of objects/arrays created according to an appropriate measurement.
- **Allocated bytes/op:** bytes allocated per execution; used to assess object-creation pressure.
- **Allocation rate:** bytes allocated per second. A small amount per call can become significant at high frequencies.
- **Retained heap:** memory still reachable after the call finishes. A context retained in a map, queue, ThreadLocal, or closure can increase live heap even if total allocations are modest.

Arithmetic example (purely **hypothetical**, not a JVM benchmark): each call allocates 400 extra bytes, and the app processes 250,000 calls/sec:

```text
400 bytes/call × 250,000 calls/s
= 100,000,000 bytes/s
≈ 95.37 MiB/s
```

This is **additional allocation rate**, not that heap necessarily grows by 100 MB every second. If objects quickly lose references, GC can reclaim them. Still, high allocation rates can increase collection frequency, GC CPU load, or push up p99 latency under load.

If a context holds a reference to a 10 MB object inside a queue, retention cost can be dominated by the **referenced object**, not the size of the context itself.

### Does the JVM Always Create Objects as Written in Source?

No. The JVM uses escape analysis and other optimizations to eliminate allocations or inline calls when it can prove an object need not exist as an observable heap entity. Effectiveness depends on the JVM, JDK, code path, and JIT state. Writing `new InvocationContext(...)` means the code *expresses* a new object under Java semantics, yet **does not guarantee a profiler will see an actual heap allocation every time**.

Conversely, in a call path hard to inline, with polymorphic callbacks or objects escaping into storage, the JVM may fail to eliminate allocations. Therefore, computing bytes/op by summing record/class field sizes is a design estimate, not a substitute for measurement.

### ThreadLocal and Asynchronous Execution Flows

Some systems attach correlation data for advice via `ThreadLocal` to avoid passing parameters down the chain. This is convenient for synchronous threads but carries risks:

- Thread pool threads are reused: failing to clear values lets previous invocation data leak into subsequent operations.
- ThreadLocal values can keep large objects reachable longer than intended.
- If work transfers to another executor/thread, `ThreadLocal` values **do not automatically propagate** to the new thread in general. Inheritable mechanisms or explicit propagation have specific semantics.
- With async processing, context lifetime may outlive the original stack frame; it must neither be cleared too early while tasks still need it nor retained indefinitely.

Synchronous pattern with explicit cleanup:

```java
// Illustrates lifecycle management pattern only, not a standalone program.
String previous = CURRENT_TRACE.get();
CURRENT_TRACE.set(traceId);
try {
    return invocation.proceed();
} finally {
    if (previous == null) {
        CURRENT_TRACE.remove();
    } else {
        CURRENT_TRACE.set(previous);
    }
}
```

Names `CURRENT_TRACE`, `traceId`, and `invocation` above are hypothetical placeholders. Restoring the previous value preserves semantics for nested calls; `remove()` prevents leaving stale values on reused threads. Real code needs an explicit context propagation strategy when crossing to async execution.

## 5. Java 17+ Example: Seeing Reflection and Context Creation Clearly

The following example uses **JDK dynamic proxy** to intercept an interface call. The handler creates a context object and a shallow snapshot of the argument array, then invokes the target via reflection. A counter confirms **packing logic executed**; it is not a tool to measure post-JIT heap allocations.

Create file `AopContextDemo.java`:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicInteger;

public class AopContextDemo {
    public interface Calculator {
        int subtract(int left, int right);
    }

    static final class CalculatorImpl implements Calculator {
        @Override
        public int subtract(int left, int right) {
            return left - right;
        }
    }

    record InvocationContext(Method method, Object[] arguments) {
        // Record holds a reference to the array; it does not auto-clone it.
    }

    public static void main(String[] args) {
        Calculator target = new CalculatorImpl();
        AtomicInteger contextsPrepared = new AtomicInteger();

        InvocationHandler handler = (proxy, method, arguments) -> {
            // New Object[] is a shallow copy, not a deep copy of child objects.
            Object[] snapshot = arguments == null
                ? new Object[0]
                : arguments.clone();

            InvocationContext context =
                new InvocationContext(method, snapshot);
            contextsPrepared.incrementAndGet();

            try {
                return context.method().invoke(
                    target, context.arguments()
                );
            } catch (InvocationTargetException exception) {
                // Propagate the actual cause from the target method.
                throw exception.getCause();
            }
        };

        Calculator intercepted = (Calculator) Proxy.newProxyInstance(
            Calculator.class.getClassLoader(),
            new Class<?>[] { Calculator.class },
            handler
        );

        System.out.println("Direct: " + target.subtract(100, 15));
        System.out.println("Proxy: " + intercepted.subtract(100, 15));
        System.out.println("Contexts: " + contextsPrepared.get());
    }
}
```

Compile and run with JDK 17 or higher:

```bash
javac AopContextDemo.java
java AopContextDemo
```

Expected exact stdout:

```text
Direct: 85
Proxy: 85
Contexts: 1
```

Step-by-step walkthrough:

1. Direct call `target.subtract(100, 15)` returns 85 without going through the handler.
2. Call `intercepted.subtract(...)` passes through the dynamic proxy; the handler receives the `Method` object and arguments at the handler boundary.
3. The handler clones the argument array into `snapshot`, creates an `InvocationContext` holding `method` and the snapshot array, and increments the counter.
4. `context.method().invoke(target, context.arguments())` invokes the target method via reflection.
5. The `int` return value is represented as an object at the reflection/proxy boundary and returned to the caller as a primitive matching the interface signature.
6. If the target method throws an exception, the code catches `InvocationTargetException` and rethrows its cause. Checked exceptions not permitted by the interface may still be wrapped by Java's dynamic proxy mechanism per its contract.

**What the example does NOT prove:** "every proxy call always performs exactly one heap allocation" or "array cloning costs X ns". The handler shows **a design that intentionally allocates extra objects**; whether the JVM optimizes them away requires profiling in a real environment. If merely observing a join point, another proxy might neither clone the array nor create an `InvocationContext`. In the example, `record` only makes **field references** immutable; elements of `arguments` and objects inside them can still be modified. The snippet also does not implement full production proxy handling for `equals/hashCode/toString`.

## 6. How Can an Interceptor Chain Multiply Packing Overhead?

Suppose a call passes through three interceptors:

```text
Proxy
  │
  ├─ Shared context (method, target, args)
  │     │
  │     ├─ LoggingInterceptor
  │     ├─ SecurityInterceptor
  │     └─ TimingInterceptor
  │            └─ Target
  │
  └─ return result or exception
```

If all three interceptors only read a shared context, packing overhead may mostly come from initializing that context and per-interceptor state (if any). However, if each interceptor builds its own new map, copies `Object[]`, stringifies arguments, and creates span objects, total allocations can be vastly higher.

Do not mechanically deduce "N interceptors = N contexts" or "each interceptor = one reflection call". Most implementations invoke the target only once at the **end of the chain**. When an *around* advice calls `proceed()` multiple times, the execution path changes: the target method may re-run, and the number of allocated contexts/objects may vary according to the implementation's contract.

### Shared Metadata, Isolated Invocation State

| Data Type | When Is Sharing Safe? | When Should It Not Be Shared? |
|---|---|---|
| `Method`, method signature | Metadata identifies the exact method/class loader and access rights | Cache keyed only by name mixing overloads/class loaders |
| Interceptor list | Immutable list, interceptors designed to be thread-safe | Interceptor storing per-call mutable state on a singleton |
| Pointcut matcher | Static/immutable match result for specific class/method | Condition inspecting per-invocation arguments or state |
| `Object[] arguments` | Only under contracts permitting sharing / no mutation | Reusing a shared array across threads or calls |
| `nextIndex` / `proceed()` state | Belongs to one invocation and lifecycle-managed properly | Reusing a context instance across concurrent calls |
| Result / exception | Passed to relevant advice of that same call | Stored in shared field without locks or per-call keys |
| Correlation / trace context | Controlled immutable snapshot propagation | Holding references beyond request lifetime or leaking across threads |

The optimization goal is not simply "fewest objects", but **fewest unnecessary allocations while keeping per-invocation data isolated and lifecycle-correct**.

## 7. Sources of Unintended Long-Lived Memory Retention

Even a 64-byte context can cause an indirect memory leak if it retains references to large object graphs. Notable patterns:

**1. Global map storing contexts by ID without eviction:** every request adds an entry; the map grows monotonically, retaining arguments, targets, or exceptions. Requires an explicit lifecycle policy, cleanup on both success/error paths, and capacity bounds.

**2. ThreadLocal on thread pools:** values remain after request processing; the next request on the same thread may read stale data and memory stays alive. Nested contexts must restore parent values; root contexts must call `remove()`.

**3. Unbounded async queues:** advice emits events carrying contexts or closures capturing target/args; if producers outpace consumers, the queue grows. Requires backpressure, bounded buffers, and explicit drop/sampling policies.

**4. Logging by retaining raw objects:** instead of extracting safe fields into a small DTO, events hold entire objects containing large graphs or sensitive data. Logging/tracing should bound depth, size, and allowed fields.

**5. Class/method caches ignoring class loaders:** long-lived caches can inadvertently retain class loaders of unloaded modules/plugins; define cache lifetimes, weak references where truly appropriate, and invalidation rules.

**6. Retaining `Throwable`/stack traces:** keeping an exception in memory can retain cause/suppressed chains and attached data; generating or stringifying stack traces every call also burns CPU. Do not catch errors just to store them indefinitely.

These retention sources affect **retained heap**, not just allocation/op. A heap dump or retained-size analysis reveals the actual reference chains preventing GC.

## 8. Measuring Allocations and Overhead Under Control

Measure at **at least two levels**:

- **Microbenchmarks:** isolate differences among direct calls, proxy without context, proxy with context, context cloning arrays, context building maps, and reflection/alternative call paths. Measure ns/op and bytes/op under a fixed JDK config.
- **System load:** run a representative workload to see effects on throughput, CPU, p95/p99, heap, collections, pauses, and contention. A very short call may show high relative overhead despite tiny absolute cost; conversely, retention and GC may surface only after sustaining load for minutes.

A useful measurement matrix:

| Variant | What Must Stay Identical | What Is Compared? |
|---|---|---|
| Direct target call | Same input, same output | Baseline |
| Proxy calling target directly | Same business semantics | Proxy/handler entry cost |
| Proxy calling target via reflection | Same business semantics | Reflection dispatch portion if comparison is valid |
| Proxy + small context | Same method and args | Context object / initialization |
| Proxy + clone `Object[]` | Same call semantics | Cost of shallow copy |
| Proxy + dynamic map/tags | Same required context contents | CPU/allocation for dynamic metadata |
| Proxy + multiple no-op advices | Only forwarding added | Sensitivity to interceptor depth |
| Call after appropriate weaving | Same join point set and side effects | Characteristics of an alternative implementation |

Use JMH to avoid common microbenchmark pitfalls:

1. Run sufficient warm-up iterations and measurement iterations, and multiple JVM forks when appropriate.
2. Ensure results are actually consumed, e.g., via `Blackhole`, to avoid dead-code elimination.
3. Pin JDK, VM flags, machine load, inputs, context size, and call-site polymorphism.
4. Observe both throughput/latency and allocations via suitable profilers, e.g., JMH GC profiler (`-prof gc`) or JFR allocation events where appropriate.
5. Do not put `System.out.println`, file writes, or synchronous trace shipping inside pure mechanism benchmarks; if measuring advice with I/O, treat it as a separate case and measure end-to-end.
6. For async data, document context propagation, production/consumption rates, queue capacity, retention duration, and drop/backpressure policies.
7. Observe p50/p95/p99 and GC under realistic load because tail latency may reflect queueing/retention rather than a single reflection call.

### Reading Results Properly

Example with **hypothetical** values:

```text
Direct                 30 ns/op     0 B/op
Proxy + reflection     75 ns/op    32 B/op
Proxy + context       105 ns/op    64 B/op
Proxy + context + map 260 ns/op   200 B/op
```

These numbers only illustrate how to read the table, **not actual measurements**. In this hypothetical example, do not hastily conclude reflection "always costs 45 ns" on every machine: variants can also differ in boxing, call sites, JIT optimizations, or dispatch branches. To draw conclusions for a production system, profile the specific hot path and document experimental conditions.

Near-zero bytes/op does not mean zero CPU overhead. Low CPU overhead paired with high allocated bytes/op can still cause GC pressure at high throughput. Low allocation rate paired with steadily growing heap calls for investigating retention, caches, or queues rather than trying to shave a tiny `Object[]` array.

## 9. Ways to Reduce Cost While Preserving Semantics

### 9.1. Move Static Work Off the Hot Path

- Analyze pointcuts, annotations, and method signatures at startup if conditions are genuinely static.
- Cache `Method`, method handles, interceptor lists, or immutable join point descriptors with proper lifecycles/cache keys.
- Avoid scanning annotations, walking entire class hierarchies, or building metadata strings when all info is already known ahead of time.
- Resolve metadata in a class-loader-aware manner; do not turn caches into unbounded class retainers.

### 9.2. Design Minimal Contexts

- For timing advice, create only fields needed for timing; do not construct maps/tags/stack traces by default for every invocation.
- Prefer shareable immutable metadata and small per-invocation state.
- Clone/snapshot arguments only when data integrity genuinely requires it; document shallow vs. deep copying.
- Avoid building strings on hot paths solely to pass internal context; prefer numbers or IDs where appropriate.
- If considering object pooling, prove via benchmarks that gains outweigh reset costs, synchronization, lifetime bugs, and retention. Short-lived objects are handled well by the JVM/GC; pooling is not always beneficial.

### 9.3. Reduce Cost Inside Advice

- Defer stringification/log formatting until actually needed for emission.
- Extract selected fields instead of serializing entire object graphs.
- Cap tag, message, stack trace, and event queue sizes.
- Move heavy I/O or synchronization off the hot path when contracts allow, paired with clear backpressure and error policies.
- Avoid having multiple independent advices duplicate argument copies or metadata construction if a single safe snapshot can be used.

### 9.4. Preserve Data Lifecycles

- Never share per-invocation data carelessly across threads.
- Clean up ThreadLocals in `finally` or equivalent lifecycles, including on exceptions.
- For async callbacks, define who owns the context, when it expires, and how it is released.
- If advice can retry, short-circuit, or call `proceed()` multiple times, snapshotting and cleanup must reflect the real contract rather than assuming the target always runs once.

### 9.5. Choose AOP Mechanisms According to Goals and Constraints

Dynamic proxies, bytecode-generated proxies, decorators, and weaving have different dispatch/allocation profiles. Some applications need runtime interception flexibility; others prioritize low allocation and choose weaving. Before switching, ensure you still capture the right join points, preserve advice ordering, argument/result/exception semantics, and observability. If switching mechanisms causes previously unintercepted internal calls to be intercepted, benchmark deltas no longer reflect the same functionality.

## 10. Common Mistakes

1. **"AOP = reflection."** False. Reflection is an optional technique; proxies with direct calls, method handles, or weaving can be used instead.
2. **"Using reflection means looking up `Method` from scratch every call."** False. Pre-prepared, cached metadata can be used; lookup differs from `invoke`.
3. **"A record makes context completely immutable."** False. Record reference fields are final, yet referenced mutable objects can still be mutated.
4. **"Cloning `Object[]` protects all parameters."** False. Array cloning is a shallow copy.
5. **"Every interceptor must receive a fresh argument array."** False. Depending on engine architecture, the entire chain can share one context.
6. **"`new` in source always equals one allocation in a profiler."** Uncertain. The JIT can inline or eliminate allocations when eligible.
7. **"If GC reclaims quickly, there is no memory cost."** False. High allocation rates can still raise GC CPU/pauses; retained references are a separate issue.
8. **"ThreadLocal is per-request memory automatically cleaned at request end."** False. Values follow thread lifetime, not request lifetime; thread pools require cleanup.
9. **"A bigger Method cache is always better."** Uncertain. Caches can keep class loaders and metadata alive unnecessarily.
10. **"Optimizing by skipping snapshots is always safe."** Untrue if advice relies on argument snapshots, audit snapshots, or mutation-independent semantics.
11. **"Summing object field sizes measures bytes/op."** Insufficient. Object headers, alignment, reference width, escape analysis, TLABs, and JVM optimizations all affect actual figures.
12. **"Measuring reflection alone tells you the cost of all advice."** False. Advice can be dominated by log formatting, I/O, locking, serialization, or context construction.

## 11. Three Practical Scenarios

**Scenario A — small math function called millions of times:** every proxy call constructs `Object[]`, context, a tag map, and invokes the target via reflection. Start with JMH + an allocation profiler, then test removing the dynamic map, caching metadata, or using a minimal context. Verify both variants produce identical outputs and advice semantics.

**Scenario B — tracing with an executor:** advice captures `InvocationContext` inside an async callback. If callbacks back up in a queue, contexts keep large arguments alive; heap and p99 climb even though reflection dispatch is tiny. Use small payloads, bounded queues, backpressure, and clear propagation/cleanup.

**Scenario C — modules frequently swapping class loaders:** a global cache keyed by class name stores `Method` values. Over multiple reloads, old metadata remains reachable; profilers show class-loader/metaspace or heap growth. Tie cache entries to loader lifetimes, evict promptly, and never conflate same-named classes across loaders.

## 12. Self-Check Questions

1. **What is the difference between reflection and context?** Reflection looks up/invokes program elements via metadata; context is the data packet for one invocation. They can appear together without strictly depending on each other.
2. **Why does caching `Method` still leave allocations/op?** Because argument arrays, contexts, tags, or advice data may still be created per call; caching metadata eliminates only part of the work.
3. **Does cloning the argument array make a context thread-safe?** Not sufficiently if elements contain mutable objects or the context holds shared chain continuation state.
4. **Difference between 100 MiB/s allocation and 100 MiB retained heap?** Allocation rate measures temporary data creation speed; retained heap measures data still reachable. They require different measurements.
5. **Why can an async queue be more dangerous than the context itself?** Queues hold references to many contexts and their object graphs; if unbounded, data accumulates faster than it is drained.
6. **When to use JMH vs. system load testing?** JMH isolates mechanism-level costs; system load tests reveal contention, GC, throughput, and realistic tail latency.
7. **Should reflection be replaced with method handles by default?** No. Benchmark with identical semantics on the target JDK, including lookup/adaptation and call-site performance.
8. **Which optimization most easily breaks functionality?** Dropping snapshots, reusing invocation state across threads, losing propagation, or altering cleanup lifecycles without checking advice contracts.

**Remember:** Three separate questions must be answered: **how the target method is invoked**, **what data is created/packed each call**, and **how long that data stays alive**. Only by separating reflection, CPU, allocation, GC, and retention does AOP optimization gain an empirical basis without trading away correctness.
