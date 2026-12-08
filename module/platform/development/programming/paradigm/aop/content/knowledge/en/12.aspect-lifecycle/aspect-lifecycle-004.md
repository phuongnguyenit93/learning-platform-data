# When Aspects Are Created, Initialized, and Disposed

## 1. Why Understand the Aspect Lifecycle?

In **Aspect-Oriented Programming (AOP)**, an **aspect** organizes cross-cutting concerns such as auditing, timing, access control, and tracing. **Pointcuts** select interceptable *join points*; **advice** describes the behavior executed there. However, the phrase “an aspect” does not by itself clarify **how long the object holding advice state lives, when it is created, and who disposes of it**.

These are three distinct activities:

1. **Creation/instantiation:** an instance of the aspect component, interceptor, or state holder exists; fields receive default values and the constructor or equivalent mechanism may run.
2. **Initialization:** preparing configuration, dependencies, and resources needed for advice, such as counters, metrics sinks, or per-target state. This may happen in the constructor or in a separate step.
3. **Disposal/cleanup:** stopping acceptance of new operations when appropriate, closing resources, flushing under control, unregistering interceptors, and dropping owning references. This **is not synonymous with merely waiting for garbage collection (GC)**.

**There is no single lifecycle applicable to all AOP tools.** One weaving engine may support a shared instance, instances bound per object, or a dynamic control-flow scope; a proxy may be created whenever a factory runs; stateless advice may not need a special instance. You must read the actual instantiation and ownership model of the technology in use.

### Opening scenario

A system times repeated calls to `paymentService.pay()`. If the aspect stores `startedAt` in a shared field, two concurrent requests can overwrite each other's timestamps. If it creates a metrics client **per invocation** without closing it, the system leaks resources. If it closes a shared metrics client as soon as one target stops, other targets fail. All three are failures of **choosing the wrong lifecycle and owner** rather than pointcut syntax errors.

This article focuses on **general AOP aspect lifecycles**: instance creation timing, initialization, state, scopes, threading, cleanup, proxies/weaving, classloaders, asynchrony, and testing. The standalone Java 17 example is a **JDK-proxy simulation of lifecycle-managed scopes**, not a bytecode weaver.

## 2. Five Timestamps Commonly Conflated

An AOP flow may pass through these milestones:

~~~text
T0: Define aspect, pointcuts, and advice in source/config
 |
T1: AOP integration: build-time weaving / load-time weaving / proxy creation
 |
T2: Create an aspect instance or state holder, if the model requires one
 |
T3: Initialize resources, complete registration, and become ready for calls
 |
T4: Join point occurs -> advice executes (multiple times)
 |
T5: End scope usage, cleanup/disposal; GC may occur later
~~~

**Weaving time is not necessarily aspect instance creation time.** Compile-time weaving can finish before the program runs; woven code only creates instances or invokes advice when a class is initialized or a join point occurs. Load-time weaving can transform classes before method execution; transforming bytecode also does not automatically mean “the aspect constructor runs exactly once at class load.”

Conversely, a proxy might be created at startup yet **invoke advice** only when requests arrive. A proxy created by a factory on demand may be created later. A **stateless** aspect might use static functions or a shared object with no resources needing closure.

Therefore, separate at least four questions:

- **Installation:** when are pointcuts and advice installed/compiled/woven into the execution path?
- **Instantiation:** when and how many instances/state holders are created?
- **Invocation:** how many times does an advice actually run, and in what scope?
- **Disposal:** which event ends ownership and who is responsible for cleanup?

Do not answer these by guessing based on the word “Aspect” or “singleton.” **Scope depends on the engine and configuration**, not a universal AOP rule.

## 3. Basic Lifecycle and Meaning of Each Phase

| Phase | Possible activities | Risk if misunderstood |
| --- | --- | --- |
| **Definition** | Writing pointcuts, advice, ordering rules | Thinking definition alone executes advice |
| **Installation/weaving** | Bytecode transformation, proxy creation, interceptor registration | Pointcut not applied to the right call path |
| **Creation** | Allocating instances, setting default fields | Creating more instances than expected |
| **Initialization** | Constructor, dependency injection, opening bounded resources | Object exposed for use before ready |
| **Activation** | Advice runs at join point | Confusing advice count with instance count |
| **Operation** | Multiple calls, concurrency, retries, nested invocations | Shared state overwritten or not thread-safe |
| **Deactivation** | Stop selecting/invoking advice, stop admitting new requests | In-flight calls still using resources |
| **Disposal** | Cleanup, close, flush, unregister | Resource leaks, data loss, or closing too early |
| **GC/unloading** | JVM collects objects/classloaders when unreferenced | Not a promise of cleanup timing |

A constructor runs once **per created object**, yet there can be many objects. A `before` advice can run thousands of times on **the same aspect instance**. Conversely, per-invocation state can be created every time advice runs. To verify, count **constructors, advice entries, and closes** independently.

## 4. Scope Determines Instance Count and Lifecycle

Aspect/state management models can be generalized as follows. Specific names in engines may vary; use these solely as **architectural scope patterns**, without claiming APIs for every library.

| Scope/strategy | One instance exists for | Typical creation milestone | Possible disposal milestone |
| --- | --- | --- | --- |
| **Application/global** | An application region or a registry | Startup or first use | Shutdown / closing registry |
| **Per-type / classloader** | A class or classloader scope | During class initialization or lazy lookup | Classloader scope ends; explicit cleanup if holding resources |
| **Per-target** | A managed business object | When target is instrumented or proxy is created | When target/handle is unregistered, closed, or reclaimed |
| **Per-proxy** | A separately created wrapper | When factory creates proxy | When wrapper owner closes/destroys |
| **Per-invocation** | One advice/join-point invocation | Upon entering call scope | `finally` or after completion per definition |
| **Per-control-flow** | A dynamic call chain with start/end points | Upon entering selected control flow | Upon leaving flow, including exceptional exit |
| **Pooled / keyed** | A pool of reusable or keyed instances | Pre-created or on demand | When pool/key expires and no users remain |
| **Stateless/static** | May not need a dedicated stateful instance | Depends on compilation/invocation | Usually no state-tied cleanup, though external dependencies may have it |

**One instance per target does not mean one invocation.** A target can receive many requests. **One shared instance does not mean advice runs only once.** Instance and invocation are two separate axes.

### 4.1. Global or singleton-like aspect

A shared state holder can avoid expensive resource initialization and centralize metrics. It is also dangerous when storing **per-call** data in mutable fields:

~~~java
// Pseudocode of a problematic structure: a shared field
class SharedTimer {
    long startedAt;

    void before() {
        startedAt = System.nanoTime();
    }

    void after() {
        record(System.nanoTime() - startedAt);
    }
}
~~~

This is a **non-standalone snippet** because `record` is undefined. If two threads interleave `before`, they may use the wrong start timestamp. Store per-invocation data in local variables, properly scoped context, or suitable concurrency structures. For shared counters, `AtomicLong`/`LongAdder` may be necessary, depending on metric semantics and accuracy requirements.

### 4.2. Per-target aspect

A per-target aspect can hold configuration tied to the observed object: tenant policy, target technical identity, or dedicated resources. However, per-target state can lead to:

- Instance count growing with target count rather than request count.
- A target reused many times shares state, requiring thread-safety.
- If a registry holds strong references to targets forever, targets cannot be GC'd.
- If the aspect retains the target, using `WeakHashMap<Target,Aspect>` **does not always avoid leaks**: the aspect value holding a strong back-reference to the key target creates a retention path through the map.
- When a target closes, reference counts or in-flight calls must be managed before releasing resources.
- With nested proxies, “per target” could be interpreted as the inner object or outer proxy — clarify via ownership.

### 4.3. Per-invocation aspect or context

Creating a separate scope per call prevents data mixing under concurrency and recursion. Yet you do not need to create a network client, thread pool, or expensive resource **every time** if a thread-safe shared client works. Typically, short-lived context holds start time, invocation ID, and per-call counters, while the metrics sink is a longer-lived dependency.

Pattern:

~~~java
long start = System.nanoTime();
try {
    return proceed();
} finally {
    recordElapsed(System.nanoTime() - start);
}
~~~

This is illustrative Java pseudocode, not standalone (`proceed`/`recordElapsed` must be supplied). `start` is a per-call local variable, avoiding cross-thread sharing. If `recordElapsed` throws inside `finally`, it can mask the original result/exception: sink errors must follow an appropriate policy.

### 4.4. Per-control-flow

A dynamic control-flow scope can begin when a main processing step starts and encompass nested join points inside it. This concept may bear different names in different AOP technologies. It **is not automatically synonymous with per-thread**, nor does it guarantee following asynchronous continuations across threads.

Example:

~~~text
enter checkout() -> context A created
  validate()     -> uses context A
  reserve()      -> uses context A
leave checkout() -> context A disposed

enter checkout() again -> context B created
~~~

If `checkout` calls itself (recursion), the design must define whether one scope covers the outer flow or nested scopes are separate; there is no universal rule. If work moves to an executor thread, context propagation must be explicitly designed rather than relying on `ThreadLocal` crossing every thread automatically.

## 5. “When Is the Aspect Created?” Depends on Actual Runtime

Strategies you may encounter:

- **Eager creation:** registry/factory creates instances at startup to catch config errors early.
- **Lazy creation:** instance is created on the first call or target needing advice.
- **On-demand proxy:** wrapper is created when the factory provides an object to a caller.
- **Class initialization:** static holder is initialized by the JVM at class initialization, not necessarily when the class file is loaded.
- **Instrumented code lookup:** woven code retrieves the aspect instance from a registry or factory; when the registry creates it depends on the design.
- **Per-flow creation:** instance is created when the relevant control flow starts.
- **Explicit ownership:** caller creates an advice/handler object and passes it into a factory; lifecycle follows the code managing that object.

**Class loading differs from class initialization.** In Java, a class can be loaded/defined without having executed static initialization yet. Avoid concluding “the load-time weaver transformed the class, so all aspect constructors have already run.”

Similarly, compile-time woven classes **do not necessarily** instantiate aspects at JVM startup. Weaving enables interception; runtime code and contracts decide instance creation.

## 6. Constructor, Initialization, and Readiness State

An instance being created does not mean it is ready for use. Steps may include:

~~~text
allocate
  -> initialize fields
  -> run constructor
  -> wire validated dependencies
  -> register for interception
  -> expose to callers
~~~

This is a **design lifecycle**, not a mandatory rule of Java or every engine. Java object construction order has its own rules for superclasses/field initializers, yet at the application level you must care about **not publishing an instance before initialization completes**.

### 6.1. Early or late resource initialization?

**Early:** fails fast if metrics endpoints or config are missing, yet lengthens startup and may allocate unused resources.

**Late:** reduces startup work, yet initialization failures may surface on the first request. If multiple threads lazy-create concurrently, ensure only one object is created or handle multiple attempts properly; never use an unsynchronized boolean flag assuming it is safe.

### 6.2. Do not let `this` escape before the constructor finishes

Registering a callback/interceptor carrying `this` with another system inside the constructor before all fields are initialized can let another thread invoke advice on an unready object. If callbacks can fire immediately, separate `construct`, `initialize`, and `register` with clear readiness conditions.

### 6.3. Constructor failures

If a constructor or init hook throws an exception:

- Targets/registries must not publish the incomplete instance.
- Resources already allocated before the error must have proper cleanup, such as try/catch or local resource ownership.
- Do not mark the aspect as “initialized” if the init step did not succeed.
- Clarify whether initialization retries are allowed: for stateful resources, retries may require cleaning up from the previous failure.

## 7. Distinguishing Aspect Lifecycle from Target, Proxy, and Join Point Lifecycles

Four entities/phenomena do not necessarily share the same lifespan:

~~~text
Application lifespan:   |---------------------------------------|
Global aspect:          |---------------------------close------|
Target #1:                  |-------------|
Proxy for target #1:        |---------------close|
Invocation #1:                 |-|
Invocation #2:                       |-|
Target #2:                             |-------------|
~~~

- A target can be created before its proxy.
- A proxy can stop being used before the target is GC'd.
- A shared aspect can serve many targets and outlive them.
- A per-target aspect can be created with the proxy and closed with the proxy's owner.
- A per-invocation scope opens/closes **many times** while the target stays alive.
- A join point is an **execution point**, not a Java object bound to have its own lifecycle.

In a bytecode weaving engine, the concept of a “proxy instance” may not exist on the call path at all. Do not design disposal around “when the proxy dies” if advice is installed directly into classes using an independent state registry.

## 8. Standalone Runnable Java 17 Example: Three Scopes, Two Targets, Three Calls

This program uses a **JDK interface proxy**, **not** bytecode weaving. It simulates three scopes to verify creation and cleanup timing:

1. `GlobalTrace` is created once, used by both targets, and closed at the end of the application region.
2. `TargetAspect` is created separately when a `ManagedJob` is set up, bound to one target.
3. `InvocationScope` is created **each time a call passes through the proxy**, closed immediately after the call via `try-with-resources`, even if the target throws an exception.

The code also illustrates `AtomicBoolean` so `ManagedJob.close()` is idempotent within demo scope; `Method.invoke` unwraps `InvocationTargetException` to preserve business exceptions. The example runs **sequentially** and closes owners after all invocations finish. In concurrent applications, a `closed` flag alone is **not** enough for graceful shutdown; you must wait for running calls to finish before closing resources they use.

Create `AspectLifecycleDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.concurrent.atomic.AtomicBoolean;

public final class AspectLifecycleDemo {
    interface Job { String run(int units); }

    static final class Core implements Job {
        public String run(int units) {
            System.out.println("BUSINESS run " + units);
            if (units <= 0) throw new IllegalArgumentException("units must be positive");
            return "ok:" + units;
        }
    }

    static final class GlobalTrace implements AutoCloseable {
        GlobalTrace() { System.out.println("GLOBAL create+init"); }
        void before() { System.out.println("GLOBAL before"); }
        public void close() { System.out.println("GLOBAL close"); }
    }

    static final class TargetAspect implements AutoCloseable {
        final String name;
        TargetAspect(String name) {
            this.name = name;
            System.out.println("TARGET create+init " + name);
        }
        void before() { System.out.println("TARGET before " + name); }
        void returning() { System.out.println("TARGET returning " + name); }
        void throwing(Throwable t) {
            System.out.println("TARGET throwing " + name + " " + t.getClass().getSimpleName());
        }
        public void close() { System.out.println("TARGET close " + name); }
    }

    static final class InvocationScope implements AutoCloseable {
        final String name;
        InvocationScope(String name) {
            this.name = name;
            System.out.println("CALL open " + name);
        }
        public void close() { System.out.println("CALL release " + name); }
    }

    static final class ManagedJob implements AutoCloseable {
        final TargetAspect aspect;
        final Job proxy;
        final AtomicBoolean closed = new AtomicBoolean();
        ManagedJob(String name, Job target, GlobalTrace global) {
            aspect = new TargetAspect(name);
            proxy = (Job) Proxy.newProxyInstance(
                    Job.class.getClassLoader(),
                    new Class<?>[]{Job.class},
                    (p, method, args) -> {
                        if (closed.get()) throw new IllegalStateException("proxy closed");
                        try (InvocationScope scope = new InvocationScope(name)) {
                            global.before();
                            aspect.before();
                            try {
                                Object result = invoke(target, method, args);
                                aspect.returning();
                                return result;
                            } catch (Throwable error) {
                                aspect.throwing(error);
                                throw error;
                            }
                        }
                    });
        }
        Job api() { return proxy; }
        public void close() {
            if (closed.compareAndSet(false, true)) aspect.close();
        }
    }

    static Object invoke(Job target, Method method, Object[] args) throws Throwable {
        try {
            return method.invoke(target, args);
        } catch (InvocationTargetException error) {
            throw error.getCause();
        }
    }

    public static void main(String[] args) {
        try (GlobalTrace global = new GlobalTrace()) {
            try (ManagedJob first = new ManagedJob("A", new Core(), global);
                 ManagedJob second = new ManagedJob("B", new Core(), global)) {
                System.out.println("CALLER " + first.api().run(2));
                try {
                    second.api().run(0);
                } catch (IllegalArgumentException error) {
                    System.out.println("CALLER " + error.getMessage());
                }
                System.out.println("CALLER " + first.api().run(1));
            }
        }
    }
}
~~~

Commands for JDK 17 or later:

~~~bash
javac --release 17 -encoding UTF-8 AspectLifecycleDemo.java
java AspectLifecycleDemo
~~~

Output verified by compiling and running the real program:

~~~text
GLOBAL create+init
TARGET create+init A
TARGET create+init B
CALL open A
GLOBAL before
TARGET before A
BUSINESS run 2
TARGET returning A
CALL release A
CALLER ok:2
CALL open B
GLOBAL before
TARGET before B
BUSINESS run 0
TARGET throwing B IllegalArgumentException
CALL release B
CALLER units must be positive
CALL open A
GLOBAL before
TARGET before A
BUSINESS run 1
TARGET returning A
CALL release A
CALLER ok:1
TARGET close B
TARGET close A
GLOBAL close
~~~

### 8.1. Why is there one `GLOBAL` but two `TARGET`s?

`main()` creates one `GlobalTrace` in the outer try-with-resources. Both `ManagedJob` instances use that same object, so only **one** `GLOBAL create+init` line appears. Each `ManagedJob` constructor creates its own `TargetAspect`, yielding `TARGET create+init A` and `TARGET create+init B`.

Three calls to `run()` create no additional `GlobalTrace` or `TargetAspect`. **The number of advice executions does not necessarily equal the number of aspect instances.**

### 8.2. Why are there three `CALL open` and three `CALL release` lines?

Every call through the proxy creates a new `InvocationScope`. Two calls on A and one call on B correspond to three scopes. `try-with-resources` closes the scope upon leaving the block, even during `run(0)` which throws `IllegalArgumentException`.

This simulates **per-invocation context** via Java object lifetimes, without claiming every AOP engine creates a Java object per join point.

### 8.3. Why does `TARGET close B` appear before `TARGET close A`?

In Java try-with-resources, resources in the same header are closed **in reverse declaration order**. `second` was created after `first` and closes before `first`. After the inner scope finishes, `GlobalTrace` in the outer scope is closed last.

Why does this matter? If `TargetAspect` relies on `GlobalTrace` as a shared sink, target aspects must close while the sink is still alive. The example's owner-scope structure enforces that closing order.

### 8.4. Is the business exception altered?

No. `Core.run(0)` throws `IllegalArgumentException`; `invoke()` unwraps the `InvocationTargetException` produced by Reflection; the handler prints `TARGET throwing`, `InvocationScope.close()` runs, and the caller catches the exact original exception type. **You do not need to catch and swallow business exceptions just to clean up.**

Note: if a resource's `close()` also throws an exception, Java try-with-resources attaches it as a **suppressed exception** when a primary error already exists. A cleanup implementation with complex side effects must also test disposal failures rather than assuming `close` is always harmless.

### 8.5. Illustrative limitations of the demo

- Instance lifetimes are explicitly managed by code; this does not prove a specific weaver supports `per-target` or `per-control-flow` in its pointcut language.
- `GlobalTrace` is not truly a JVM singleton; it is simply an object created once in the example. Running `main()` twice creates two objects.
- The proxy only sees calls going through `api()`; direct target calls do not get the scopes/advice created by this proxy.
- `AtomicBoolean` makes `close` idempotent in the demo code, yet **does not stop an invocation that already passed the check from racing with `close`**.
- `TargetAspect.throwing()` only prints the error type; the code does not alter the target's result or exception.
- Synchronous log printing is for learning; production must consider I/O cost, sensitive data, and thread safety.
- If a method returns a `CompletableFuture`, the `InvocationScope` in this handler closes when the Future is **returned**, not waiting for the work inside to complete.

## 9. Lazy Instance Initialization: Cost and Safety

If an aspect instance is created **the first time a join point matches**, consider:

1. Can the same first match happen on multiple threads simultaneously?
2. Does the factory guarantee single initialization for the intended scope?
3. If initialization fails, should subsequent calls retry or remember the failed state?
4. If the target disappears before the first call, did the aspect need to be created?
5. If a policy is disabled and re-enabled, is the old object reused or recreated?
6. If the aspect holds closeable resources, who holds ownership when the factory creates it lazily?

Double-checked locking is only safe when implemented strictly per Java Memory Model rules, e.g., a `volatile` field with proper initialization flow. If there is no need to write concurrency primitives yourself, prefer a lazy holder/factory with clear guarantees.

Avoid letting advice check `if (client == null) client = new Client()` on an unsynchronized shared field. Two requests can create two clients, leak one, or publish a partially initialized instance.

## 10. Cleanup: GC Does Not Replace `close()`

Java **garbage collection** determines memory reclamation for unreachable objects. GC makes no promise about the exact time an object is collected. Resources like sockets, file descriptors, threads, executors, batch buffers, or subscriptions should have **explicit closing paths** when needed.

Concepts to distinguish:

- **Object unreachable:** the program has no remaining strong reference path to access the object.
- **Resource disposed:** socket/file/client/subscription has been closed per contract.
- **Classloader unloadable:** the entire classloader and its associated classes are no longer kept alive.
- **Advice deactivated:** new calls no longer trigger advice per registry/pointcut.
- **In-flight invocation completed:** calls that already started using the resource have truly finished.

An aspect can be deactivated while in-flight calls remain. Closing resources immediately at deactivation time can cut off running calls from their sink or context. Therefore, real shutdown often needs:

~~~text
STOP_ACCEPTING_NEW_CALLS
        |
WAIT_FOR_IN_FLIGHT_TO_FINISH (with bounded deadline)
        |
FLUSH / CLOSE PER-TARGET RESOURCES
        |
CLOSE SHARED RESOURCES
        |
UNREGISTER / RELEASE REFERENCES
~~~

This is a **conceptual procedure**; exact implementation depends on the resources and registration mechanism. Do not assume `AtomicBoolean closed` alone implements an entire graceful shutdown sequence.

## 11. Resource Ownership: Who Creates Must Close

A useful principle is tying cleanup responsibility to the **owner** that established the lifecycle:

| Resource | Possible scope to consider | Typical owner/disposal |
| --- | --- | --- |
| Shared metrics client | Application/global | Application registry or service manager |
| Target-specific config parameters | Per-target | Target proxy manager or factory |
| Stopwatch start time | Per-invocation | Local scope, ends in `finally` |
| Trace span | Per-invocation / async task | Span owner, ends at proper completion event |
| Subscription/listener | Per-target or application | Component that registered the subscription |
| Executor/thread pool | Usually long-lived controlled shared scope | Executor owner calls shutdown |
| Batch log buffer | Per sink instance | Sink owner flushes then closes |
| Security context | Per request/control-flow | Request context owner, with exact cleanup |

Do not let per-invocation advice close a shared client: subsequent requests will fail. Nor should a per-target aspect hold **a request context permanently in a field**, because the target can serve many different requests.

### 11.1. Can multiple owners call close?

Design **one clear logical owner**. If circumstances allow `close()` to be called multiple times, `close` should have an idempotent contract or clear repeat-call handling; however, an idempotent `close` does not imply safety when called concurrently with `use()`.

### 11.2. When cleanup also fails

If leaving advice due to a business exception and `close()` throws another error, preserve the original error semantics. Try-with-resources supports suppressed exceptions in appropriate cases. If writing `finally` manually, check whether cleanup errors can mask the initial error.

For observability sinks under a **fail-open** policy, cleanup errors can be reported to a separate channel without breaking business logic; if a policy is mandatory, define failure semantics explicitly. Never catch all `Throwable` and silently ignore them.

## 12. Concurrency: A Shared Aspect Instance Is Not Thread-Safe by Default

If an aspect serves multiple targets or invocations, **mutable fields** can be accessed concurrently. Rules:

- **Per-invocation state:** store in advice local variables, or a context object not arbitrarily shared.
- **Per-target state:** created per target yet still needs protection if the same target is called by multiple threads.
- **Shared counters:** use appropriate atomic/concurrent data structures.
- **Immutable configuration:** prefer immutable config safely published.
- **External clients:** share only if the library contract allows concurrent calls.
- **Shutdown:** do not just set a boolean and close the sink; account clearly for in-flight invocations.
- **Recursion:** an advice instance can be reentered on the same thread, so a shared `currentInvocation` field risks corruption even without multithreading.
- **ThreadLocal:** needs cleanup in `finally` when using thread pools; does not automatically cross async tasks/threads.

### Timing start timestamp

Buggy pattern:

~~~java
class SharedTimingState {
    long started;
    void enter() { started = System.nanoTime(); }
    long exit() { return System.nanoTime() - started; }
}
~~~

This is a buggy logic example; there is no standalone test program. If thread A calls `enter`, thread B writes `started`, and then thread A calls `exit`, A's elapsed time uses B's timestamp.

The scope-correct approach is a local `long started` inside an `around` or a properly contracted per-invocation object. You do not necessarily create a new **aspect instance** just to get per-invocation state; a shared aspect can use local variables.

## 13. Per-Control-Flow Aspects and `ThreadLocal` Issues

A control-flow scope can bind to an ongoing operation, such as “during transaction X processing.” Yet Java has:

- Nested method calls.
- Recursion.
- Thread pools.
- `CompletableFuture` and callbacks.
- Virtual threads or other execution contexts, depending on JDK.
- Cancellation, timeouts, exceptional completion.

A `ThreadLocal` only binds state to a specific thread; it does not automatically represent “logical context X” across schedulers and async boundaries. If using `ThreadLocal` to simulate control flow, ensure:

~~~java
Context previous = context.get();
try {
    context.set(current);
    runWork();
} finally {
    if (previous == null) context.remove();
    else context.set(previous);
}
~~~

This is **non-standalone illustrative Java** because `Context`, `context`, and `runWork()` are undefined. The “save previous / restore in finally” pattern is vital when nested contexts exist. Still, it **does not solve** propagating context across different threads; doing that requires dedicated propagation per executor/task semantics.

In particular, never let a control-flow aspect assume it always ends when a method returns a Future. **Method return** can happen before **task completion**.

## 14. Asynchrony: When Is Disposal Actually Correct?

Suppose:

~~~java
CompletableFuture<String> loadAsync() {
    return CompletableFuture.supplyAsync(() -> compute());
}
~~~

This snippet is **non-standalone** because `compute()` is undefined.

If around advice opens an invocation scope before `proceed` and closes it in `finally` right when `proceed` returns the `CompletableFuture`, it cleaned up the scope of **method return**, not the scope of **the task until completion**.

To manage lifecycle until completion:

1. Define completion events clearly: successful, exceptional, or cancellation.
2. Attach appropriate callbacks/handles to the Future or async abstraction.
3. Do not close resources still needed by callbacks before completion.
4. Ensure cleanup runs exactly once if completion and cancellation race.
5. Determine who owns resources if the caller cancels/abandons the Future.
6. Avoid blocking with `join()` inside after-returning just to close resources; doing so can break async APIs.

Illustrative example:

~~~java
long start = System.nanoTime();
CompletableFuture<String> future = startAsync();
future.whenComplete((result, error) -> {
    long nanos = System.nanoTime() - start;
    observeCompletion(result, error, nanos);
});
~~~

This is not a standalone program (`startAsync` and `observeCompletion` must be implemented). `whenComplete` returns a new stage; errors from the callback can affect dependent stages. If retaining resources for a callback, ensure that completion callback cannot be lost under policy and errors of the callback itself are handled.

**Do not conflate** “method invocation lifecycle” and “asynchronous operation lifecycle”; the choice depends on the metrics/audits the aspect is responsible for.

## 15. Heterogeneous Proxies, Weaving, and Object Lifecycles

### 15.1. With proxies

Factories typically own or issue proxies; handler state may be bound to the proxy, the target, or a separate registry. Observation scope is limited to **paths where callers use the proxy**.

If a caller holds the raw target and invokes it directly, the proxy handler has no invocation to open/close context. A target can continue existing after the proxy is closed. Specify clearly whether `close()` affects the proxy/handler, the real target, or both, avoiding closing a shared target unintentionally.

### 15.2. With code/bytecode weaving

Advice can be attached to method executions or other join points when classes are woven. A woven method can run without a wrapper proxy. Advice state may live in generated fields, registries, helper classes, or engine-managed structures.

Therefore, do not claim “every woven target automatically gets its own aspect constructor.” A weaver may instantiate per-object, use a singleton, or hold no state, depending on supported instantiation models.

### 15.3. With load-time weaving

Class transformation usually occurs before the JVM defines the class. Yet aspect instances may be created later. If a class was already loaded before the transformer was set up, regular LTW may not instrument it; retransformation/redefinition support, if available, is a separate mechanism with limitations.

### 15.4. With multiple classloaders

In the JVM, class identity is tied to **class name and defining classloader**. If a static holder is declared in a class defined by two different classloaders, separate copies of the class and static state can exist. Thus “one singleton for the whole JVM” is often too strong: say **one instance within a specific registry/classloader scope** as actually supported.

If a global registry holds strong references to classloaders or classes from an unloaded plugin, unloading can be blocked. Proper cleanup must unregister aspects/transformers/callbacks and drop unneeded references.

## 16. Ordering and Teardown Sequence

A system has multiple layers:

~~~text
Application
  SharedMetrics
    TargetAspect #1
      InvocationScope #A
    TargetAspect #2
      InvocationScope #B
~~~

If `InvocationScope` still records metrics upon closing, the shared sink must **stay alive** until all related scopes finish. A sensible closing order is typically:

1. Stop admission / new calls.
2. Wait for in-flight calls to complete or reach a defined deadline.
3. Close any owned per-invocation/per-flow contexts.
4. Close per-target registrations/aspects.
5. Flush and close shared services.
6. Unregister and release remaining references.

This is a **design-oriented** sequence; some resources may need a different closing order. What matters is building a **dependency graph**: if A needs B during `close()`, do not close B before A.

In the `AspectLifecycleDemo` example, try-with-resources' resource list closes in reverse order: target B, then target A, and finally global. That demonstrates cleanup order **is determined by owner scopes**, rather than the JVM magically closing aspects in a fixed order.

## 17. Memory Leak Risks and Registry Management

A per-target instance registry can become a place keeping targets alive indefinitely.

Hazards include:

- `Map<Target, Aspect>` as a normal map holding strong keys and values.
- `WeakHashMap<Target, Aspect>` where the aspect value retains the target key itself; weak keys cannot let entries disappear if map-reachable values point back to keys.
- Handlers registered on a global event bus without unregistering.
- `ThreadLocal` retaining context on long-lived thread pools.
- Static caches keyed by classloader or `Class<?>` preventing plugin classloaders from unloading.
- Future callbacks holding references to targets, aspects, and payloads until completion; if the Future never completes, they stay alive.
- An aspect creating a new executor/thread and failing to shut it down.
- A proxy forgotten to be disposed even though it holds subscriptions/resources.

**The best solution starts with ownership and scope**, not merely adding weak references. Identify what creates instances, who knows when targets are no longer used, and when references must be removed from registries.

## 18. When Do You Need `close()` or a Disposal Hook?

Not every aspect needs dedicated cleanup.

**No owned resources:** advice only reads parameters and writes thread-safe counters to an application-owned sink; per-invocation scope can end at method return without creating an `AutoCloseable` every time.

**Dedicated resources:** if the aspect owns files, sockets, listeners, subscriptions, or private buffers, clear cleanup rules are required. `AutoCloseable` is a convenient Java choice, though not a mandatory API across all AOP engines.

**Borrowed shared resources:** an aspect merely **borrowing** a metrics client must not close the client when one target finishes. The application owner closes it at shutdown.

**Asynchronous work:** if advice opens a span for a long-running task, close at completion/cancellation per contract rather than when the task-creating method returns.

With retries/timeouts/cancellations, define which event ends the scope to avoid double-close or leaks.

## 19. Testing Lifecycle by Scope

Keep **three separate counters**:

- `createdCount`: number of instances/state holders successfully created.
- `adviceEntryCount`: number of times advice was entered.
- `closedCount`: number of instances/resources closed per contract.

For example, with one global, two targets, and three invocations:

| Scope | Expected creations | Expected activations | Expected closes |
| --- | ---: | ---: | ---: |
| GlobalTrace | 1 | 3 `before` calls | 1 |
| TargetAspect A | 1 | 2 `before` calls | 1 |
| TargetAspect B | 1 | 1 `before` call | 1 |
| InvocationScope | 3 | 3 | 3 |

Remember “advice printed a log” is not proof there is only one instance. To test scope, give **instances** and **invocations** distinct identifiers in tests, avoiding relying on `hashCode` as absolute proof of identity.

### 19.1. Essential test matrix

| Test case | Expectation |
| --- | --- |
| Create factory without calling methods | Matches eager/lazy policy, zero advice invocations |
| Call one target twice | Per-target instance reused if scope requires |
| Create two targets | Two independent per-target states, shared dependency not recreated |
| Method succeeds | Open/close invocations balanced, return preserved |
| Method throws exception | Close still runs, original exception not lost |
| Advice fails during init | Unready instance not published; opened resources cleaned up |
| Close called twice | Idempotent per contract, does not close resources twice |
| Close concurrent with invocation | Clear admission stop and in-flight wait rules |
| Recursive calls | Nested contexts do not overwrite state |
| Multiple threads on same target | Shared/per-target state properly synchronized |
| Raw target access bypassing proxy | Proxy advice not expected to run |
| Method returns incomplete Future | Method-return scope and task-completion scope distinguished |
| Classloader unloaded | Registries and callbacks do not retain old references |
| Toggle aspect at runtime | No registration/state leaks across config changes |
| Shutdown | Per-target closes before shared sink if needed |
| Two advice sharing resource | Shared resource not closed by non-owning advice |

### 19.2. Testing disposal failures

Test cases where closing a resource fails, especially when the target already threw an exception. With Java try-with-resources, inspect the primary error and `getSuppressed()` to understand cleanup exceptions. If writing `finally` manually, ensure policy does not accidentally mask the business root cause.

### 19.3. Testing lazy initialization under concurrency

Multiple concurrent requests hitting the first call can expose races absent in single-threaded tests. Use concurrency tests with barriers or latches to verify only the intended number of instances are created and nobody receives a half-initialized object. Do not use a short `Thread.sleep()` and claim it is a complete race test.

## 20. Safe Design Practices

An actionable workflow:

1. **Define scope policy:** application, per-target, per-invocation, or per-flow; do not pick by annotation name.
2. **Identify the owner:** who creates the aspect/state holder and who calls dispose?
3. **Separate installation from instance creation:** when is the weaver/proxy set up and when is state created?
4. **List dependencies and resources:** which components are shared, which are owned?
5. **Choose eager or lazy init:** weigh startup, init errors, and instance counts.
6. **Keep per-invocation data in short scopes:** local vars/context, not global mutable fields.
7. **Define concurrency and reentrancy:** if per-target is shared across threads, how is it synchronized?
8. **Choose shutdown protocol:** reject new invocations, wait for in-flight, close from inner scopes up to outer owners.
9. **Distinguish method return from async completion:** when should the scope close?
10. **Control classloaders/registries:** unregister callbacks, clear caches, and avoid reference cycles through maps.
11. **Preserve business behavior:** observational advice does not alter return values, exceptions, or target call counts.
12. **Integration-test the actual interception path:** a unit test calling the advice method directly does not prove proxy/weaving attachment.
13. **Record lifecycle metrics:** instances created/closed, active scopes, queues, errors, and resource usage.
14. **Test enable/disable/redeploy:** avoid leaving old handlers running alongside new ones unintentionally.

For large systems, maintain an explicit **lifecycle owner registry** rather than letting individual advice pieces open and close resources in a scattered manner.

## 21. Common Misconceptions

1. **“Weaving happens at build time, so the aspect instance is also created at build time.”** False; those are two different moments.
2. **“One aspect definition means only one instance.”** Depends on scope and engine.
3. **“A singleton aspect runs only once.”** A shared instance can be invoked thousands of times.
4. **“Per-target means per-invocation.”** A target usually handles many calls.
5. **“Once the constructor finishes, all dependencies are ready.”** Separate init or registration steps may remain.
6. **“GC will call close immediately when unused.”** GC does not guarantee timely resource cleanup.
7. **“A `WeakHashMap` always prevents per-target state leaks.”** False when values retain keys or other references exist.
8. **“A `closed` flag is enough for graceful shutdown.”** No; in-flight invocations and cleanup races still exist.
9. **“ThreadLocal follows context across Futures and executors.”** Not automatically on every async path.
10. **“Method returning a Future means the task is finished.”** No; completion-scoped lifetime can be longer.
11. **“Every exception logged in advice is a target error.”** It could be an init, sink, or cleanup error.
12. **“A shared aspect can store a shared `startedAt`.”** Unsafe under concurrency/reentrancy.
13. **“Using a proxy changes target bytecode and target lifecycle.”** Not necessarily; the wrapper has its own owner.
14. **“LTW instantiates every aspect upon classload.”** There is no universal rule.
15. **“When one instance closes, the shared metrics client should close too.”** Only the shared client's owner decides that.
16. **“Running advice unit tests proves the real lifecycle.”** Integration tests through actual proxy/weaving paths and application/container owners are needed.
17. **“Classloaders are unrelated to singletons.”** Static state of classes from different defining loaders can be separate.
18. **“Closing an aspect doesn't need to consider cleanup errors.”** Cleanup can throw and mask primary errors or cause data loss.
19. **“Per-control-flow scope is just per-thread.”** Logical context and physical threads are not always the same scope.
20. **“Event count equals aspect instance count.”** Events, advice entries, target invocations, and created instances are distinct counts.

## 22. Self-Check Questions

**Question 1.** An aspect is woven at compile-time; when does its instance constructor run?  
**Answer:** Depends on the tool's runtime instantiation mechanism; it does not run at build time by default.

**Question 2.** One global instance, two targets, three calls: must the advice run count equal one?  
**Answer:** No. The instance is created once, yet advice can run three times or per selected join points.

**Question 3.** Is a per-target aspect always thread-safe?  
**Answer:** No. Two threads can concurrently call the same target and the same aspect state.

**Question 4.** Why not keep stopwatch start time in a field of a shared aspect?  
**Answer:** Concurrent or reentrant calls can overwrite the timestamp, yielding wrong elapsed times. Use local/per-invocation context.

**Question 5.** An aspect owns a socket. Is GC a sufficiently reliable disposal mechanism?  
**Answer:** No. Have a lifecycle owner and close explicitly per contract.

**Question 6.** Why does `TARGET close B` come before `TARGET close A` in the example?  
**Answer:** Java try-with-resources closes resources in reverse declaration order upon exiting scope.

**Question 7.** Does a target exception prevent `InvocationScope` from being closed?  
**Answer:** Not in the example: try-with-resources guarantees closing when leaving the block under normal Java mechanics.

**Question 8.** Can you use an `AtomicBoolean closed` and immediately close the sink in a multithreaded app?  
**Answer:** Insufficient. Invocations already started may still be using the sink; you need in-flight waiting and synchronization policies.

**Question 9.** With `CompletableFuture`, should context close on method return or task completion?  
**Answer:** Depends on scope meaning. Close on return if measuring method return; manage until completion/cancellation if measuring the whole task.

**Question 10.** Does `WeakHashMap<Target,Aspect>` automatically prevent leaks if `Aspect` holds a strong `Target` reference?  
**Answer:** Not guaranteed; the value can keep the key reachable through the map. Inspect the entire reference path.

**Question 11.** Why might a static holder class not be a single JVM-wide singleton?  
**Answer:** Classes defined separately by different classloaders can have separate static state.

**Question 12.** How do you prove lifecycle correctness in a real AOP system?  
**Answer:** Count creation/advice entry/disposal separately, and run integration tests through actual proxy/weaving paths covering success, throw, lazy init, concurrency, shutdown, async, and bypass.

## 23. Summary

**Aspect lifecycle is not just when advice runs.** You must clearly separate **pointcut/weaving installation time**, **instance creation time**, **resource initialization time**, **number of calls triggering advice**, and **scope/resource disposal time**. Application, per-target, per-invocation, per-control-flow, and stateless scopes each have distinct strengths and risks; there is no universal creation/destruction rule across all AOP engines.

Proper design stems from **ownership**: per-invocation state stays in short scopes; per-target state is managed per target; shared resources live until all consumers finish. Cleanup must be explicit and safe under errors and concurrency, not left to GC. For async work, distinguish method return from task completion; for weaving/proxies, verify actual instance lifecycles and intercepted join point paths. **The strongest proof is integration tests measuring creation, advice invocation, and disposal independently, while confirming results, exceptions, and business execution counts remain unaltered outside the contract.**
