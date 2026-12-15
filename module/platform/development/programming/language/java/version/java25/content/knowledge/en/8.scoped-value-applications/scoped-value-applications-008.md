# Evaluating Context-Passing Overhead and Avoiding Turning ScopedValue into Global State

## 1. Background and Objectives

This lesson belongs to the **ScopedValue Applications** chapter of module **JAVA_VERSION_JAVA25**. Java 25 introduces several capabilities for modern Java development such as compact source files, module import declarations, flexible constructor bodies, `ScopedValue`, Key Derivation Function APIs, AOT caches, and runtime observation with JFR. Here we focus on **JEP 506 — Scoped Values**, which became a permanent feature in Java 25.

`ScopedValue` solves a specific problem: passing contextual data across multiple method calls without adding the same parameter to the entire method chain. For instance, a request passes through an HTTP filter, controller, service, pricing, audit, and logger; many layers need `requestId`, `tenantId`, or `locale` to emit logs and format messages.

Passing every value through all methods bloats signatures. Using `ThreadLocal` or mutable static variables can let data outlive the request scope, complicate asynchronous control, and create hidden dependencies.

`ScopedValue` provides a **dynamically scoped** alternative: bind a value for the execution duration of an operation; methods invoked within that scope that have access to the key can read the value. When the operation ends—normally or via an exception—the binding is restored to its previous state.

**Java 25 status:** `ScopedValue` is an official API as of JEP 506, no longer preview. `ScopedValue` itself does not require `--enable-preview`. However, `StructuredTaskScope`, used to inherit bindings into child tasks, is in its fifth preview in Java 25 (JEP 505); only the structured-concurrency examples require the preview flag.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish explicit parameter passing, `ThreadLocal`, and `ScopedValue` in terms of readability, lifecycle, and overhead.
2. Explain why a `static final` key does not equate to global request state.
3. Build immutable contexts and restrict key access as a capability.
4. Bind, read, check status, and rebind `ScopedValue` in nested scopes.
5. Recognize context-propagation limits across threads, executors, virtual threads, and structured task scopes.
6. Design fair JMH benchmarks to measure bind/get/unbind overhead rather than claiming `ScopedValue` is always faster.
7. Interpret benchmark results, cache behavior, and per-request allocation costs without guessing.
8. Avoid stuffing all business data into a hidden context, retaining request references in long-lived objects, or turning keys into system-wide public APIs.

## 2. Understanding ScopedValue Properly: Static Key, Bounded Binding

### 2.1. A Binding Lives Within a Dynamic Scope

Basic example using the Java 25 API:

~~~java
import java.lang.ScopedValue;

class ScopedGreeting {

    private static final ScopedValue<String> NAME =
        ScopedValue.newInstance();

    static void greet() {
        System.out.println("Hello " + NAME.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(NAME, "Duke").run(ScopedGreeting::greet);
    }
}
~~~

When executed, `NAME` is bound to `"Duke"` for the duration of `run`. `greet()` takes no `name` parameter yet reads the binding through key `NAME`.

After `run` finishes, the binding reverts to its previous state. If `NAME` was previously unbound, it becomes unbound again. Restoration occurs whether `run` completes normally or throws an exception.

A method that needs to return a result can use `call`:

~~~java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static String createAuditMessage() {
    return "request=" + REQUEST_ID.get();
}

static String audit(String requestId) {
    return ScopedValue.where(REQUEST_ID, requestId)
        .call(ScopedGreeting::createAuditMessage);
}
~~~

`run` accepts a `Runnable`; `call` accepts a `ScopedValue.CallableOp` and returns a result. There is no need to write `try/finally` manually to unbind.

### 2.2. Key and Value Are Two Distinct Things

~~~text
private static final ScopedValue<RequestContext> CURRENT
       |
       +-- key/capability used to access the binding

On the executing thread:
  CURRENT -> RequestContext(requestId="r-42", tenant="tenant-a")

On another thread:
  CURRENT may be unbound or hold its own separate binding
~~~

- The `ScopedValue` object is the **key** identifying a binding.
- A specific request value is associated with the key on the **current thread** within the corresponding execution scope.
- The key can be `static final` so methods within the same class/nest access it uniformly.
- The key itself does not store a single mutable request context shared across all requests.
- The same key can hold different values on two threads; each thread observes its own binding.

The Javadoc recommends treating a `ScopedValue` as a **capability**: code holding the key can read the value when bound. Therefore, restrict visibility—typically `private static final` inside a class or nest—and expose controlled facade methods.

### 2.3. Why Is It Not Global State?

| Design | Where Data Is Held | Lifecycle | Primary Risk |
| --- | --- | --- | --- |
| `static volatile RequestContext CURRENT` | One JVM-wide shared field | Never auto-terminates | Requests overwrite each other, race conditions, cross-user data leaks |
| `ConcurrentHashMap<Thread, Context>` | Global per-thread registry | Manual cleanup required | Memory leaks, stale threads, mistimed cleanup |
| `ThreadLocal<Context>` | Per-thread binding | Can outlive the method | Must call `remove()` properly; thread-pool reuse |
| `ScopedValue<Context>` | Per-thread binding in dynamic scope | Auto-restored when `run`/`call` exits | Must restrict key, value, and scope; does not auto-propagate across arbitrary async boundaries |

**A `static` key is not a `static` value.** If the key is private, immutable, and data is bound via `where(...).run/call(...)`, each request gets an isolated binding for its defined duration. Conversely, a mutable `static` field storing the current request directly is global state and unsafe under concurrent requests.

## 3. Three Context-Passing Approaches and Their Trade-offs

### 3.1. Explicit Parameter Passing

~~~java
record RequestContext(String requestId, String tenantId) {}

String buildInvoice(RequestContext context) {
    return pricingService.calculate(context);
}

String calculate(RequestContext context) {
    return auditService.describe(context);
}

String describe(RequestContext context) {
    return "request=" + context.requestId();
}
~~~

**Advantages:**

- Dependencies are explicit in method signatures.
- Easy to unit test, call from multiple contexts, and read when context is genuinely required business data.
- No implicit lookups or hidden keys.
- Compiler enforces type checking and requires callers to supply the data.

**Costs:**

- Every intermediate layer must accept and forward the parameter even if that layer does not use it.
- Multiple contexts can make method signatures long.
- Adding fields to a context or introducing a new context may require updating many methods/callers.

Parameter passing is not outdated. For **direct business inputs** (such as `OrderId` to compute an order), explicit passing usually remains the best choice.

### 3.2. ThreadLocal

~~~java
private static final ThreadLocal<RequestContext> CURRENT =
    new ThreadLocal<>();

static void handle(RequestContext context) {
    CURRENT.set(context);
    try {
        service.process();
    } finally {
        CURRENT.remove();
    }
}

static RequestContext current() {
    return CURRENT.get();
}
~~~

`ThreadLocal` also lets deep methods read data without adding parameters. However, the data's lifetime is tied to the thread and **does not vanish automatically when the business method finishes**. Forgetting `remove()` allows a thread pool to reuse the worker and expose stale data to the next request.

`ThreadLocal` is not always wrong. It still fits genuinely thread-bound data or legacy library integrations that require it. Yet for passing data one-way from caller to callee within a clear scope, the Java 25 Javadoc recommends considering `ScopedValue`.

### 3.3. ScopedValue

~~~java
private static final ScopedValue<RequestContext> CURRENT =
    ScopedValue.newInstance();

static void handle(RequestContext context) {
    ScopedValue.where(CURRENT, context).run(service::process);
}

static RequestContext current() {
    return CURRENT.get();
}
~~~

`CURRENT.get()` succeeds only when the key is bound on the current thread. If unbound, `get()` throws `NoSuchElementException`. Use `isBound()`, `orElse(...)`, or `orElseThrow(...)` when bindings may be optional.

`ScopedValue` offers no arbitrary `set` operation across layers. Binding creation is centralized at the boundary and restored automatically by the dynamic scope. This reduces the chance of a deep method silently altering a caller-established context.

### 3.4. Selection Table by Need

| Need | Option to Consider First | Rationale |
| --- | --- | --- |
| Mandatory business input to a method | Explicit parameter | Clear dependencies, easy testing |
| Cross-cutting data read across layers, one-way flow | `ScopedValue` | Auto-restoring scope, no signature plumbing |
| Legacy library integration requiring thread-bound state | Lifecycle-managed `ThreadLocal` | Compatibility with existing APIs |
| Propagating data to child tasks in structured concurrency | `ScopedValue` + `StructuredTaskScope` (JDK 25: preview) | Bindings inherited per task scope |
| Propagating data to arbitrary executors/thread pools | Framework context propagation or explicit passing | `ScopedValue` does not auto-inherit across arbitrary thread hops |
| Dependency is part of a service's public contract | Explicit parameter or object dependency | Avoids hiding business requirements |

## 4. Building an Immutable RequestContext and Limiting Capabilities

### 4.1. Defining an Immutable Record

~~~java
import java.util.Locale;
import java.util.Objects;

public record RequestContext(
    String requestId,
    String tenantId,
    Locale locale
) {
    public RequestContext {
        requestId = Objects.requireNonNull(requestId, "requestId").strip();
        tenantId = Objects.requireNonNull(tenantId, "tenantId").strip();
        locale = Objects.requireNonNull(locale, "locale");

        if (requestId.isEmpty()) {
            throw new IllegalArgumentException("requestId must not be blank");
        }
        if (tenantId.isEmpty()) {
            throw new IllegalArgumentException("tenantId must not be blank");
        }
    }
}
~~~

Components in this example are `String` and `Locale`, both well-suited as immutable data. If a record includes a `Map` or `List`, apply defensive copies (e.g., `Map.copyOf`, `List.copyOf`) and ensure elements are immutable too. A record alone does not provide deep immutability.

### 4.2. Wrapping the Key in a Facade

~~~java
import java.lang.ScopedValue;
import java.util.Objects;

public final class RequestContextScope {

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    private RequestContextScope() {}

    public static void run(RequestContext context, Runnable action) {
        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");
        ScopedValue.where(CURRENT, context).run(action);
    }

    public static <R, X extends Throwable> R call(
            RequestContext context,
            ScopedValue.CallableOp<? extends R, X> action) throws X {

        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");
        return ScopedValue.where(CURRENT, context).call(action);
    }

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static boolean isBound() {
        return CURRENT.isBound();
    }
}
~~~

The facade keeps the key `private`. Callers establish scopes via `run` or `call` and read the context via `current()`; callers cannot obtain the key to rebind arbitrarily everywhere.

To narrow read rights even further, place the facade and consuming services in a package/module with explicit visibility. Avoid making the key `public` merely so code everywhere can invoke `ScopedValue.where(...)`.

### 4.3. Bind at the Boundary, Read in Deep Layers

~~~java
import java.util.Locale;

class RequestHandler {

    private final OrderService orderService = new OrderService();

    void handle(String requestId, String tenantId) {
        RequestContext context = new RequestContext(
            requestId,
            tenantId,
            Locale.forLanguageTag("vi-VN")
        );

        RequestContextScope.run(context, () -> orderService.process());
    }
}

class OrderService {

    private final PricingService pricingService = new PricingService();

    void process() {
        RequestContext context = RequestContextScope.current();
        pricingService.calculate();

        System.out.println(
            "request=" + context.requestId()
                + ", tenant=" + context.tenantId()
        );
    }
}

class PricingService {

    void calculate() {
        String requestId = RequestContextScope.current().requestId();
        System.out.println("pricing for " + requestId);
    }
}
~~~

This snippet simplifies dependency construction to focus on scoping. In real Spring applications, use constructor injection for `OrderService` and `PricingService`; `ScopedValue` does not replace a DI container.

**Principle:** the boundary constructs the context once, and layers needing cross-cutting info read it through the facade. Business methods still accept direct business data—such as `orderId`, `amount`, or `pricingPolicy`—via explicit parameters.

## 5. Dynamic Scope, Nested Binding, and Restoration

### 5.1. Nested Binding

An inner scope can rebind the same key to a new value:

~~~java
private static final ScopedValue<String> TENANT =
    ScopedValue.newInstance();

static void demo() {
    ScopedValue.where(TENANT, "tenant-A").run(() -> {
        System.out.println(TENANT.get()); // tenant-A

        ScopedValue.where(TENANT, "tenant-B").run(() -> {
            System.out.println(TENANT.get()); // tenant-B
        });

        System.out.println(TENANT.get()); // tenant-A
    });
}
~~~

When the inner scope ends, the prior binding is restored. That is why `ScopedValue` should be thought of as scoped data rather than a global slot to update.

### 5.2. Restoration on Exception

~~~java
private static final ScopedValue<String> REQUEST =
    ScopedValue.newInstance();

static void failingOperation() {
    ScopedValue.where(REQUEST, "r-100").run(() -> {
        throw new IllegalStateException("boom");
    });
}

static void mainDemo() {
    try {
        failingOperation();
    } catch (IllegalStateException expected) {
        // Binding was already restored when run exited.
    }

    if (!REQUEST.isBound()) {
        System.out.println("No request context is bound");
    }
}
~~~

No `finally { REQUEST.remove(); }` is needed as with `ThreadLocal`. The API manages the binding lifecycle automatically.

### 5.3. When to Use get, isBound, and orElse?

| API | When to Use |
| --- | --- |
| `get()` | Context is mandatory; missing binding indicates a programming or boundary bug |
| `isBound()` | Need to distinguish whether code is executing inside or outside a request scope |
| `orElse(defaultValue)` | Valid fallback exists, such as a default locale |
| `orElseThrow(...)` | Want a clear, domain-specific exception when mandatory context is absent |

Do not abuse `orElse(null)` for mandatory context. It turns a scope-setup bug into a `null` detected later, making root causes harder to trace.

## 6. Passing Context Across Concurrency: A Crucial Limitation

### 6.1. Bindings Are Per-Thread, Not Per-JVM

The Java 25 Javadoc specifies that bindings are per-thread. Two threads can use the same key while reading different values. Binding on thread A does not automatically make that value visible on thread B.

| Execution Transfer | Auto-Inherits Binding? | How to Handle |
| --- | --- | --- |
| Synchronous method call on same thread | Yes | Dynamic scope remains active |
| Rebind in nested scope on same thread | Yes; inner and outer values restored properly | Use `where(...).run/call(...)` |
| `Thread.startVirtualThread(...)` or standalone thread | Do not assume auto-inheritance | Pass context explicitly or use a supported structured construct |
| `ExecutorService.submit(...)` / thread pool | Does not auto-propagate per task | Pass context/wrapper or use framework propagation |
| `CompletableFuture.supplyAsync(...)` | No automatic inheritance guarantee | Use an appropriate executor/context wrapper |
| `StructuredTaskScope.fork(...)` in Java 25 | Inherits bindings captured when opening the scope | JDK 25 `StructuredTaskScope` API remains preview |

In particular, do not confuse virtual threads with structured tasks. Being a virtual thread does not cause `ScopedValue` bindings to propagate automatically to that thread. Inheritance is explicitly documented for `StructuredTaskScope`.

### 6.2. StructuredTaskScope Is Preview in Java 25

Illustrative example:

~~~java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

private static final ScopedValue<RequestContext> CURRENT =
    ScopedValue.newInstance();

static Report loadDashboard(RequestContext context)
        throws InterruptedException {

    return ScopedValue.where(CURRENT, context).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(() -> loadProfile());
            var permissions = scope.fork(() -> loadPermissions());

            scope.join();

            return new Report(profile.get(), permissions.get());
        }
    });
}
~~~

When the scope opens while `CURRENT` is bound, tasks created via `fork` inherit that binding. Child tasks can read `CURRENT.get()` without passing context through every lambda/method.

**JDK 25 status:** `ScopedValue` is finalized (JEP 506), whereas `StructuredTaskScope` is in its fifth preview (JEP 505). Compiling and running this combined snippet on JDK 25:

~~~bash
javac --release 25 --enable-preview -d out DashboardTasks.java
java --enable-preview -cp out DashboardTasks
~~~

The preview flag is required solely because of `StructuredTaskScope`. A program using only `ScopedValue` does not need `--enable-preview`. Check the target JDK's JEP/Javadoc before upgrading; never copy previous preview APIs blindly.

### 6.3. Bindings Are Captured When Opening the Scope

`StructuredTaskScope` captures active bindings when the scope is created. The JDK checks bindings on `fork` to ensure tasks do not inherit a configuration different from the captured one. This aligns binding lifetimes with child-task lifetimes.

Tasks within the scope must complete before the scope closes. Opening a scope and letting tasks outlive it or failing to await properly violates structured concurrency. `ScopedValue` is not meant to ship context into background jobs that outlive the request.

### 6.4. Shared Values Must Be Immutable or Synchronized

The Javadoc requires values shared across threads to be immutable objects, or all accesses to be appropriately synchronized.

Good:

~~~java
record RequestContext(String requestId, String tenantId) {}
~~~

Requires caution:

~~~java
record UnsafeContext(
    String requestId,
    java.util.Map<String, String> mutableAttributes
) {}
~~~

If the map remains mutable and multiple child tasks modify it concurrently, automatic binding inheritance does not make the map thread-safe. Use `Map.copyOf` and immutable values, or an explicit synchronized design if mutation is truly necessary.

## 7. Evaluating Overhead: Never Assume ScopedValue Is Automatically Faster

### 7.1. Different Cost Profiles

| Passing Mechanism | Call-Site / Boundary Cost | Read Cost | Lifecycle Cost |
| --- | --- | --- | --- |
| Explicit parameter | Pass reference through each method | Read local/parameter | No bind/unbind |
| `ThreadLocal` | `set` at entry and `remove` at exit | Per-thread `get` | Must clean up promptly; can retain data too long |
| `ScopedValue` | Create binding/`Carrier` and enter dynamic scope | `get`; initial lookup may search enclosing scopes | Auto-restored when scope ends |
| `ScopedValue` + `StructuredTaskScope` | Bind context and open task scope | Children read inherited binding | Overhead of opening/joining/closing task scope and spawning threads/tasks |

Actual cost depends on:

- Call-chain depth and how often methods read the context.
- Number of active bound keys and how they are accessed in rotation.
- Scope creation/closing frequency relative to `get` count.
- Whether a new value record is allocated per request or an immutable value is reused.
- Whether child tasks are forked or execution stays synchronous.
- Thread type, scheduler, executor, JDK build, CPU, and application load.
- JIT warmup, allocation rate, GC, and actual business work.

**There is no universal rule that `ScopedValue` is always faster than parameter passing.** Passing parameters is typically very cheap and readily inlined/optimized by the JIT. `ScopedValue` offers structural clarity and lifecycle safety; any performance claims must be measured on matching workloads.

### 7.2. Cache Details in JDK 25

The Java 25 Javadoc Implementation Note states:

1. The first `get()` may search enclosing scopes to locate the innermost binding.
2. The result is cached in a **small per-thread cache**.
3. Subsequent `get()` calls for the same key are typically very fast on a cache hit.
4. If a program cycles through too many `ScopedValue` keys, cache hit rates can drop and performance degrade.
5. This design makes binding inheritance via `StructuredTaskScope` very fast; inheritance cost is essentially copying a pointer.

The Javadoc also notes a default cache of 16 entries in the JDK 25 reference implementation and several tuning system properties. These are **implementation details**, not an API contract applications should depend on. Never tune `java.lang.ScopedValue.cacheSize` or `jdk.preserveScopedValueCache` simply because a tiny benchmark looks slow; measure key counts, cache behavior, and memory footprint on your target JDK/vendor first.

### 7.3. Grouping Multiple Values into One Record

When passing multiple cross-cutting fields, the Javadoc recommends grouping them into a single record and binding one `ScopedValue` rather than binding many individual keys.

~~~java
record ExecutionContext(
    String requestId,
    String tenantId,
    java.util.Locale locale,
    String correlationId
) {}

private static final ScopedValue<ExecutionContext> CONTEXT =
    ScopedValue.newInstance();
~~~

Then:

~~~java
ScopedValue.where(CONTEXT, context).run(() -> {
    auditService.write();
    pricingService.calculate();
});
~~~

Benefits:

- Fewer keys bound and accessed in rotation.
- One value object can enforce invariants centrally.
- Easier to review the context contract and test.
- Can be an immutable record with immutable components.

Do not turn the record into a global catch-all bag. Add fields only when they are genuinely cross-cutting, needed across layers, and governed by clear access controls.

## 8. Fair Benchmarking with JMH

### 8.1. What Should Be Measured?

Design three equivalent variants:

1. **Explicit parameter:** pass the same reference through a chain of intermediate methods.
2. **`ScopedValue`:** bind once at the boundary, read at the bottom layer via `get()`.
3. **`ThreadLocal`:** `set` at boundary, read at bottom layer, `remove` in `finally`.

Use the same `RequestContext` and identical work at the leaf layer. Do not introduce logging, I/O, database, network, or unrelated allocations into one variant without matching them in the others.

### 8.2. Example Benchmark Skeleton

This is an illustrative JMH benchmark to expand into a dedicated benchmark project:

~~~java
import java.lang.ScopedValue;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class ContextAccessBenchmark {

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    private final ThreadLocal<RequestContext> local =
        new ThreadLocal<>();

    private final RequestContext context =
        new RequestContext("r-42", "tenant-a", Locale.ROOT);

    @Benchmark
    public void explicitParameter(Blackhole blackhole) {
        blackhole.consume(explicitLayer1(context));
    }

    @Benchmark
    public void scopedValue(Blackhole blackhole) {
        ScopedValue.where(CURRENT, context)
            .run(() -> blackhole.consume(scopedLayer1()));
    }

    @Benchmark
    public void threadLocal(Blackhole blackhole) {
        local.set(context);
        try {
            blackhole.consume(threadLocalLayer1());
        } finally {
            local.remove();
        }
    }

    private static String explicitLayer1(RequestContext c) {
        return explicitLayer2(c);
    }

    private static String explicitLayer2(RequestContext c) {
        return explicitLayer3(c);
    }

    private static String explicitLayer3(RequestContext c) {
        return c.requestId();
    }

    private static String scopedLayer1() {
        return scopedLayer2();
    }

    private static String scopedLayer2() {
        return scopedLayer3();
    }

    private static String scopedLayer3() {
        return CURRENT.get().requestId();
    }

    private String threadLocalLayer1() {
        return threadLocalLayer2();
    }

    private String threadLocalLayer2() {
        return threadLocalLayer3();
    }

    private String threadLocalLayer3() {
        return local.get().requestId();
    }

    record RequestContext(
        String requestId,
        String tenantId,
        Locale locale
    ) {}
}
~~~

This benchmark measures **one boundary and one deep read** across the three models. It does not measure a complete web application, structured child tasks, or arbitrary key counts and depths. The JIT may inline the method chain; that is real-world optimization behavior worth preserving—do not disable inlining just to force predetermined numbers.

### 8.3. How to Run and Record Evidence

Use a standalone JMH project per the official OpenJDK JMH guide; do not merely drop `jmh-core` into an application project and click Run in an IDE.

After generating a benchmark project from the archetype and building the executable benchmark JAR:

~~~bash
java -jar target/benchmarks.jar ContextAccessBenchmark -rf json -rff scoped-value-results.json
~~~

The example annotations specify warmup, measurement, and forks. For real runs, record:

- JDK vendor, version/build, and JVM flags.
- OS/kernel, CPU model, core count, memory, and power mode.
- JMH version, warmup/measurement iterations, fork count, thread count.
- Workload, number of context reads, call-chain depth, and key count.
- Throughput/average time or sample-time distributions depending on the question.
- Allocation rate and GC behavior if comparing memory overhead.
- Raw JSON/CSV results, not just screenshots of a single number.

**Never benchmark using `System.nanoTime()` around one call or inside a JUnit test.** A brief run is skewed by JIT compilation, class loading, GC, CPU scheduling, and background noise. JMH is purpose-built for JVM microbenchmarking with proper warmup, forks, and harness generation to avoid common pitfalls.

### 8.4. Benchmarking Distinct Scenarios Separately

| Scenario | Question | Do Not Mix With |
| --- | --- | --- |
| Bind + get + unbind in one request | Synchronous scope overhead | Thread creation |
| Many `get` calls in the same scope | Cache behavior and read frequency | I/O or network |
| Rotating through many `ScopedValue` keys | Cache hit/miss with multiple keys | Single fixed key |
| Propagating context to structured child tasks | Scope/fork/join and inheritance overhead | Simple single-get benchmark |
| `ThreadLocal` in a thread pool | Set/get/remove cost and cleanup bugs | `InheritableThreadLocal` spawning new threads |
| End-to-end HTTP request | Application-level impact | Single-method microbenchmarks |

When benchmarking inheritance, compare identical task counts and payloads. Because `StructuredTaskScope` is preview in JDK 25, explicitly document `--enable-preview`, JDK build, and API version in results. Never conclude that `ScopedValue` inheritance costs the same as thread creation; those are two separate costs.

## 9. Avoiding Turning ScopedValue into Global State

### 9.1. Anti-Patterns to Avoid

| Anti-Pattern | Problem | Redesign Approach |
| --- | --- | --- |
| App-wide public static `ScopedValue` key | Any code holding the key can read/rebind; capability spreads unchecked | `private static final` and a restricted facade |
| One context holding everything: request, session, entities, services, tokens | Context bloats, mixes mutable data and dependencies | Include only truly cross-cutting immutable metadata |
| Storing request context in `static volatile` | Value shared across all requests | Bind `ScopedValue` per request scope |
| Using `ScopedValue` to replace all method parameters | Business dependencies become hidden | Use only for implicit cross-cutting data |
| Binding context at app startup and keeping it forever | Scope too broad; loses clear request boundaries | Bind at each operation/request boundary |
| Putting `HttpServletRequest` or mutable JPA entities in context | Retains request resources and mutable state too long | Extract small, immutable values |
| Capturing context into a singleton or background job | Scope ends while another object retains the reference | Pass explicit snapshots or create dedicated job contexts |
| Using one key for unrelated data categories | Hard to review access rights and invariants | Split contexts by domain/capability with clear purpose |

### 9.2. A Private Key Is a Capability

~~~java
public final class TenantContext {

    private static final ScopedValue<String> TENANT_ID =
        ScopedValue.newInstance();

    private TenantContext() {}

    public static void runFor(String tenantId, Runnable action) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }

        ScopedValue.where(TENANT_ID, tenantId.strip()).run(action);
    }

    public static String requireTenantId() {
        return TENANT_ID.get();
    }
}
~~~

This is an illustrative facade. In multi-module applications, place it in an appropriate infrastructure/context module and export only required APIs. Never export the `TENANT_ID` key itself.

**Security limitation:** a private key limits which code can access it via ordinary Java APIs, yet does not turn the value into a cryptographic secret. Context can still be logged, returned from methods, or captured into closures/objects. Never use `ScopedValue` as a secret vault, omit passwords/access tokens unless strictly needed, and avoid logging sensitive contexts.

### 9.3. Never Retain Data Longer Than Its Scope

Pattern to avoid:

~~~java
class GlobalAuditQueue {
    private RequestContext lastSeen; // Long-lived state retaining the latest request.

    void submit() {
        lastSeen = RequestContextScope.current();
        // enqueue this object into a worker running after the request
    }
}
~~~

The end of a `ScopedValue` scope does not magically clear references already copied into `GlobalAuditQueue`. For background work, construct an immutable message/job containing only required fields and pass it explicitly to the job. Never rely on a request binding to supply context to work outliving the request.

### 9.4. Never Hide Business Dependencies

Example of a hard-to-read service:

~~~java
// Unclear what the method needs the tenant for; dependency is hidden.
void charge(Order order) {
    String tenant = TenantContext.requireTenantId();
    // ...
}
~~~

If the tenant directly determines ownership and business correctness, consider:

~~~java
void charge(TenantId tenantId, Order order) {
    // Business dependency is explicit.
}
~~~

`ScopedValue` works well for logging, correlation, locale, or cross-cutting metadata; never use it to conceal core inputs of business logic. When a tenant affects security boundaries, permission checks need explicit contracts and independent tests.

## 10. Real-World Scenarios and How to Handle Them

### 10.1. Synchronous Request on One Thread

Construct the context in an HTTP filter/interceptor; bind around the downstream chain; services/loggers read through the facade. When the chain returns or throws, the binding is restored.

If a framework invokes a callback after the scope has exited, that callback cannot assume the binding still exists. Inspect both where the callback is created and when it executes.

### 10.2. Async Servlets or Executors

A request may leave its initial thread via async dispatch, executors, or callbacks. `ScopedValue` is per-thread and does not automatically cross every boundary. Use framework-supported context propagation or package the needed snapshot into the task. Never extrapolate `StructuredTaskScope` behavior to conclude that `ExecutorService` inherits bindings automatically.

### 10.3. Reactive Pipelines

A reactive pipeline can hop across multiple threads while executing. `ScopedValue` does not automatically become Reactor's context. For Reactor/WebFlux apps, use Reactor Context or integrated context propagation, bridging into `ScopedValue` only at appropriate synchronous boundaries. Never call `CURRENT.get()` on an arbitrary scheduler thread expecting it to see the originating thread's request context.

### 10.4. Virtual Threads

A virtual thread is still a thread under per-thread binding semantics. `ScopedValue` fits well with scoped request/task models and can reduce reliance on `ThreadLocal`. Yet virtual threads do not automatically imply structured concurrency; only tasks spawned inside an inheritance-supporting construct receive bindings per the JDK 25 API.

### 10.5. Background Jobs / Message Consumers

A job processed after a request finishes must have its own context, for example:

~~~java
record JobContext(String jobId, String tenantId) {}
~~~

When the worker starts, open a fresh scope from message/job metadata. Never attempt to reuse a closed request's binding. With message brokers, header/metadata propagation must be explicitly defined in the producer/consumer contract.

## 11. Testing Scope, Isolation, and Design Mistakes

Tests must verify both that the right values are read and that values never leak across scopes or threads.

### 11.1. Testing Binding and Restoration

JUnit 5 example:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.lang.ScopedValue;
import org.junit.jupiter.api.Test;

class ScopedValueTest {

    private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

    @Test
    void bindingIsVisibleOnlyInsideScope() {
        assertFalse(REQUEST.isBound());

        ScopedValue.where(REQUEST, "r-1").run(() -> {
            assertTrue(REQUEST.isBound());
            assertEquals("r-1", REQUEST.get());
        });

        assertFalse(REQUEST.isBound());
    }

    @Test
    void nestedBindingRestoresOuterValue() {
        ScopedValue.where(REQUEST, "outer").run(() -> {
            assertEquals("outer", REQUEST.get());

            ScopedValue.where(REQUEST, "inner").run(() ->
                assertEquals("inner", REQUEST.get())
            );

            assertEquals("outer", REQUEST.get());
        });
    }

    @Test
    void bindingIsRestoredWhenOperationFails() {
        assertThrows(IllegalStateException.class, () ->
            ScopedValue.where(REQUEST, "r-error").run(() -> {
                assertEquals("r-error", REQUEST.get());
                throw new IllegalStateException("expected");
            })
        );

        assertFalse(REQUEST.isBound());
    }

    @Test
    void getOutsideScopeFails() {
        assertThrows(
            java.util.NoSuchElementException.class,
            REQUEST::get
        );
    }
}
~~~

This test uses only finalized `ScopedValue` in Java 25, requiring no preview flags.

### 11.2. Testing Isolation Between Two Threads

Because bindings are per-thread, tests can run two threads with distinct values. Use synchronization to avoid timing-dependent tests:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.lang.ScopedValue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class ScopedValueThreadIsolationTest {

    private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

    @Test
    void eachThreadReadsItsOwnBinding() throws InterruptedException {
        var ready = new CountDownLatch(2);
        var release = new CountDownLatch(1);
        var resultA = new AtomicReference<String>();
        var resultB = new AtomicReference<String>();

        Thread a = Thread.ofPlatform().start(() ->
            ScopedValue.where(REQUEST, "A").run(() -> {
                ready.countDown();
                await(release);
                resultA.set(REQUEST.get());
            })
        );

        Thread b = Thread.ofPlatform().start(() ->
            ScopedValue.where(REQUEST, "B").run(() -> {
                ready.countDown();
                await(release);
                resultB.set(REQUEST.get());
            })
        );

        ready.await();
        release.countDown();
        a.join();
        b.join();

        assertEquals("A", resultA.get());
        assertEquals("B", resultB.get());
    }

    private static void await(CountDownLatch latch) {
        try {
            latch.await();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new RuntimeException(ex);
        }
    }
}
~~~

`Thread.ofPlatform()` is a current Java API; this test solely proves bindings are not shared between two independent threads. It **does not** show that independent threads automatically inherit a parent thread's context.

### 11.3. Testing StructuredTaskScope (Preview)

In a separate test using JDK 25 preview, bind a context, open `StructuredTaskScope`, and fork a task. The child reads the same binding; after the scope exits, the parent thread's binding remains intact. Compile and run this test with `--enable-preview` because of `StructuredTaskScope`, not because of `ScopedValue`.

When testing, do not merely assert the child's output. Verify:
- Bindings are captured when opening the scope.
- Child tasks see the right context at fork time.
- Nested rebinding inside a child task does not alter the parent task's binding.
- The task scope is structurally joined and closed.
- The context value is immutable or all mutable access is synchronized.

### 11.4. Testing No Context Leakage to the Next Request

In integration tests using a thread pool, run request A and request B on the same worker where possible; after each request, verify the boundary closed and the subsequent request sees only its own binding. If code uses `ThreadLocal`, verify `remove()` across both success and exception paths. With `ScopedValue`, verify bindings are restored when `run`/`call` exits.

## 12. Design and Operations Checklist

### Before Adding ScopedValue

- [ ] Identify which data is genuinely cross-cutting and needed across layers.
- [ ] Keep explicit parameters for direct business data.
- [ ] Define an immutable record/context containing only required fields.
- [ ] Place the key `private static final` in an appropriate facade/module.
- [ ] Choose a clear binding boundary (request, command, or job).
- [ ] Map out synchronous, executor, reactive, and structured-concurrency paths.

### During Implementation

- [ ] Use `run` or `call` to establish dynamic scopes.
- [ ] Use `get` for mandatory context; `orElse` only when a fallback makes sense.
- [ ] Do not make the key public unnecessarily.
- [ ] Never store context in singletons, mutable static fields, or long-lived objects.
- [ ] Never pass mutable payloads into bindings shared across tasks without synchronization.
- [ ] Never assume executors, `CompletableFuture`, or reactive schedulers auto-propagate bindings.
- [ ] If using `StructuredTaskScope` on Java 25, document preview status and build/run flags.

### When Evaluating Performance

- [ ] Benchmark explicit parameter, `ScopedValue`, and `ThreadLocal` with matching payloads and call chains.
- [ ] Measure bind/unbind plus `get`; never measure a single `get` in isolation.
- [ ] Include warmup, multiple measurement iterations, and multiple forks.
- [ ] Run JMH in a controlled environment rather than relying on JUnit or IDE timings.
- [ ] Keep synchronous benchmarks separate from fork/join benchmarks.
- [ ] Record JDK build, JVM flags, OS, CPU, JMH config, and raw results.
- [ ] Measure real workloads before modifying cache/system properties.

## 13. Comprehensive Practice Exercise

**Scenario:** an order-service application has layers Controller → OrderService → PricingService → AuditService. Every layer needs `requestId` and `tenantId` for logging, while only `OrderService` needs `orderId` for business logic.

### Part A — Context Design

1. Create `RequestContext` as a record with `requestId`, `tenantId`, and `Locale`.
2. Validate required values; use only immutable types.
3. Create `RequestContextScope` with a `private static final` key.
4. Implement `run` and `call` methods to bind context at the boundary.
5. Expose a `current()` method for code within the module to read context.

**Pass** when the key is not public, the context holds no mutable request/session objects, and no static field holds the active request.

### Part B — Comparing the Three Passing Approaches

1. Implement the same call chain passing `RequestContext` as a parameter.
2. Reimplement using `ThreadLocal` with `set/get/remove`.
3. Reimplement using `ScopedValue`.
4. Keep leaf-layer logic and context inputs identical.
5. Build a trade-off table covering signatures, cleanup, binding, and visibility.

**Pass** when you can explain why explicit parameters remain ideal for business data while `ScopedValue` excels for cross-cutting context.

### Part C — Nested Scopes and Errors

1. Bind `tenant-A`, then rebind `tenant-B` in a nested scope.
2. Confirm that after the inner scope ends, the outer value is restored.
3. Throw an exception inside the lambda and confirm the binding is cleared.
4. Call `get()` outside the scope and observe `NoSuchElementException`.
5. Run two independent threads with distinct bindings.

**Pass** when no test depends on scheduler ordering and every assertion validates the proper scope.

### Part D — Performance Evaluation

1. Create a JMH benchmark comparing all three approaches as in Section 8.
2. Measure bind/get/unbind and parameter passing across the same number of layers.
3. Run warmup/measurement/forks on JDK 25.
4. Save raw results and machine specifications.
5. Experiment with increasing the number of `ScopedValue` keys accessed in rotation; observe cache trends.
6. Write a scoped conclusion: what the benchmark measures and what it does not represent.

**Pass** when you refrain from claiming `ScopedValue` is faster unless backed by measurements, and avoid comparing a single `get` against the entire per-request cost of another approach.

### Part E — Concurrency and Boundaries

1. Write a `StructuredTaskScope` example on JDK 25 where two child tasks read a shared immutable context.
2. Enable preview only for sources/tasks using `StructuredTaskScope`.
3. Write a separate executor/`CompletableFuture` example proving bindings do not auto-inherit.
4. Design context propagation across async boundaries using snapshots or framework propagation.
5. Close scopes before the request boundary exits.

**Pass** when you clearly distinguish finalized `ScopedValue` from preview `StructuredTaskScope` in Java 25.

## 14. Self-Assessment Questions

1. Is `ScopedValue` final or preview in JDK 25? Which JEP confirms that status?
2. Why does a `private static final` key not mean the request value is global state?
3. Is a `ScopedValue` binding scoped by JVM, by thread, or by method call?
4. What happens when `run` or `call` exits normally or via an exception?
5. What does `get()` do outside a binding? When should you use `isBound` or `orElse`?
6. Why should a key be treated as a capability with restricted visibility?
7. Which data should be passed via explicit parameters instead of `ScopedValue`?
8. How can `ThreadLocal` retain data after a method finishes? Why do thread pools make cleanup bugs harder to notice?
9. Does `ScopedValue` automatically propagate to every thread, executor, `CompletableFuture`, or reactive scheduler?
10. In Java 25, which API inherits `ScopedValue` bindings for child tasks, and what is its preview status?
11. Why must values shared with child tasks be immutable or synchronized?
12. How does the Java 25 Javadoc describe `ScopedValue`'s cache? Why should you not rely on default entry counts as an API contract?
13. Why is grouping multiple metadata fields into one immutable record often better than creating many keys?
14. How should explicit parameters, `ThreadLocal`, and `ScopedValue` be benchmarked under equivalent workloads?
15. Why should you never measure performance with a single `System.nanoTime` call or inside JUnit?
16. Which sources of skew do JMH warmups, measurements, and forks mitigate?
17. Is a benchmark measuring only `ScopedValue.get()` sufficient to evaluate full-request context-passing overhead?
18. Why can a request context captured into a singleton survive after the binding ends?
19. How do you safely pass metadata to a background job running after a request?
20. What signs indicate `ScopedValue` is being misused as a global service locator?

## 15. References

- [Java SE 25 API — ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): per-thread bindings, dynamic scope, capabilities, rebinding, caching, and comparison with `ThreadLocal`.
- [OpenJDK JEP 506 — Scoped Values](https://openjdk.org/jeps/506): design rationale and finalized status in Java 25.
- [Java SE 25 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): binding inheritance in task scopes; JDK 25 preview API.
- [OpenJDK JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview status and goals of structured concurrency in Java 25.
- [Java SE 25 API — ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `run`, `call`, mappings, and binding restoration.
- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): creating benchmark projects, warmups, forks, measurements, and saving results.
- [OpenJDK JMH Samples](https://github.com/openjdk/jmh/tree/master/jmh-samples/src/main/java/org/openjdk/jmh/samples): examples and caveats when writing JVM benchmarks.
