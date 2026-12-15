# Choosing Between ScopedValue, Explicit Parameters, or ThreadLocal Based on State-Sharing Needs

> **Chapter:** ScopedValue  
> **Module:** `JAVA_VERSION_JAVA25` — Java 25 capabilities that remain relevant in modern Java development, including compact source files, module imports, flexible constructor bodies, ScopedValue, the KDF API, AOT cache, and JFR.  
> **Objective:** Choose the right mechanism to pass data across multiple call layers in a processing flow: explicit parameters, `ScopedValue`, or `ThreadLocal`; understand lifetimes, scope nesting, cross-thread sharing, and risks of misuse.

## 1. The Problem: Data That Must Travel Across Multiple Call Layers

An HTTP request traverses a controller, application service, domain service, repository, and logging. Several pieces of data are used by multiple layers:

- `requestId` for correlating logs and traces.
- `tenantId` for isolating data by tenant.
- `userId` or authenticated principal details.
- Locale, correlation ID, or processing policy information.

There are three common ways to deliver data where it is needed:

1. **Explicit parameters:** pass data through each method's parameter list.
2. **`ScopedValue`:** bind a value for an execution scope; methods called directly or indirectly can read the value via a key.
3. **`ThreadLocal`:** store a value private to the current thread so methods running on that thread can read it.

No single mechanism is best for every situation. The decision depends on the **meaning of the data**, **who is allowed to mutate it**, **lifetime**, **asynchronous execution**, and **debug observability**.

For example, `orderId` is a primary business input to `findOrder`, so it should be a parameter. `requestId` is cross-cutting metadata that intermediate layers do not need to inspect or change, making it a fit for `ScopedValue`. A legacy library that only reads `ThreadLocal` may require keeping that mechanism at the integration boundary.

## 2. How Do the Three Mechanisms Differ?

| Criterion | Explicit Parameters | `ScopedValue` (Java 25 final) | `ThreadLocal` |
|---|---|---|---|
| How accessed | Method receives parameters directly | Method reads key bound in dynamic scope | Method reads variable attached to current thread |
| Who sees the data? | Methods accepting the parameter | Code with access to the key running inside the bound scope | Code with access to the `ThreadLocal` variable on the same thread |
| How value changes | Call method with a different value | Create a new nested binding; outer binding restores when nested scope ends | `set()` writes a new value for the thread |
| End of lifetime | Follows object/variable and call flow | Automatically unbinds when `run`/`call` exits | Does not end automatically when method exits; requires `remove()` or manual management |
| Best suited for | Business inputs, explicit dependencies | Read-only context passed unidirectionally down a call chain | Truly thread-bound state, libraries/frameworks requiring `ThreadLocal` |
| Across other threads | Pass as parameter when creating task | Bindings are per-thread by default; supports inheritance in designated structured concurrency | Not shared automatically; `InheritableThreadLocal` has separate rules |
| Primary risks | Long signatures, plumbing across intermediate layers | Exposed key, mutable values, misconceptions about async scope | State leaks on thread reuse, forgotten cleanup, hidden dependencies |

Keep in mind:

- **Parameters** express dependencies most explicitly in method signatures.
- **ScopedValue** fits context passed unidirectionally within a bounded execution scope.
- **ThreadLocal** fits when state genuinely belongs to a thread or compatibility with `ThreadLocal`-based APIs is required.

`ThreadLocal` remains a current Java API in Java 25. `ScopedValue` does not make `ThreadLocal` obsolete, nor is it a reason to rewrite every thread-local variable onto the new mechanism.

## 3. What Is `ScopedValue` in Java 25?

`ScopedValue` is a standard API in `java.lang`, finalized via **JEP 506 — Scoped Values** in Java 25. It lets a caller bind a value to a key for an execution scope; methods invoked within that scope that have access to the key can read the value without adding extra parameters.

Minimal example:

```java
import java.lang.ScopedValue;

public class ScopedValueDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
                .run(ScopedValueDemo::handleRequest);
    }

    private static void handleRequest() {
        loadOrder();
    }

    private static void loadOrder() {
        System.out.println("requestId = " + REQUEST_ID.get());
    }
}
```

Output:

```text
requestId = req-42
```

`handleRequest()` calls `loadOrder()`. Neither method accepts `requestId` as a parameter, yet `loadOrder()` still reads it because it runs within the dynamic scope established by `ScopedValue.where(...).run(...)`.

Core characteristics of `ScopedValue`:

- Keys are created with `ScopedValue.newInstance()`.
- `where(key, value)` creates a `ScopedValue.Carrier` holding the binding.
- `run(Runnable)` executes a non-returning task with the active binding.
- `call(ScopedValue.CallableOp)` executes a value-returning task.
- `get()` reads the bound value; if the key is unbound on the current thread, `get()` throws `NoSuchElementException`.
- `isBound()`, `orElse(...)`, and `orElseThrow(...)` handle unbound cases.
- When `run` or `call` ends normally or via an exception, the binding reverts to its prior state (unbound or the outer scope's value).

There is no `set()` or `remove()` on `ScopedValue`. The caller establishes the binding when opening the scope; called code reads the value within that scope.

### Java 25 Requires No Preview Flag for `ScopedValue`

`ScopedValue` is a **final API** as of Java 25. It can be used with JDK 25 without `--enable-preview`:

```bash
javac --release 25 ScopedValueDemo.java
java ScopedValueDemo
```

`ScopedValue` examples in Java 21–24 required a preview flag. When learning Java 25, stop copying old guides that ask to enable preview for `ScopedValue` itself. Other APIs, such as `StructuredTaskScope` in Java 25, retain their own preview status; their status does not put `ScopedValue` back into preview.

## 4. Dynamic Scope and Binding Lifetime

A binding lives for a **dynamic scope**: the execution duration of the operation passed to `run` or `call`, including all methods called directly or indirectly during that span.

```java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

static void processRequest() {
    System.out.println(TENANT.get());
}

static void main() {
    ScopedValue.where(TENANT, "tenant-a").run(() -> {
        processRequest(); // Reads tenant-a
    });

    // Binding is already gone here.
    System.out.println(TENANT.isBound()); // false
}
```

Key point: a binding does not persist for the lifetime of an object, request ID, or thread. It exists strictly for the bound execution interval.

### 4.1. Automatic Restoration on Exceptions

```java
private static final ScopedValue<String> OPERATION =
        ScopedValue.newInstance();

static void execute() {
    try {
        ScopedValue.where(OPERATION, "create-order").run(() -> {
            throw new IllegalStateException("database unavailable");
        });
    } catch (IllegalStateException ex) {
        System.out.println(ex.getMessage());
    }

    System.out.println(OPERATION.isBound()); // false
}
```

Even when the operation throws an exception, `run` restores the binding. This is a key advantage over `ThreadLocal`: you never have to remember `remove()` on every exit path just to end a scoped binding.

### 4.2. Nested Binding and Rebinding

An inner scope can rebind the same key. When the inner scope exits, the previous value is restored:

```java
private static final ScopedValue<String> USER =
        ScopedValue.newInstance();

static void main() {
    ScopedValue.where(USER, "alice").run(() -> {
        System.out.println(USER.get()); // alice

        ScopedValue.where(USER, "system").run(() -> {
            System.out.println(USER.get()); // system
        });

        System.out.println(USER.get()); // alice
    });
}
```

This is **rebinding in a nested scope**, not permanently overwriting the outer scope's binding. This pattern helps when an operation must run under a special context (such as a service identity) and then return to the caller's context.

### 4.3. Binding Multiple Values Together

When multiple metadata items are needed, a `Carrier` can accumulate multiple key/value pairs:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

private static final ScopedValue<String> TENANT_ID =
        ScopedValue.newInstance();

static void handle() {
    var carrier = ScopedValue.where(REQUEST_ID, "req-42")
            .where(TENANT_ID, "tenant-a");

    carrier.run(() -> {
        System.out.println(REQUEST_ID.get());
        System.out.println(TENANT_ID.get());
    });
}
```

`ScopedValue.Carrier` is immutable and thread-safe; each `where` call returns a new carrier with the added/replaced mapping. Avoid creating a separate `ScopedValue` for every small field if they always travel together; section 9 illustrates using a single context record to reduce key count.

## 5. When Should You Use Explicit Parameters?

Explicit parameters remain the right default when data is a **true business input** or a dependency that should be visible in the API.

Example:

```java
record RequestContext(String requestId, String tenantId) {}

record OrderId(String value) {}

final class OrderService {
    Order findOrder(OrderId orderId, RequestContext context) {
        // Use tenantId to scope the query.
        return repositoryFind(orderId, context.tenantId());
    }

    private Order repositoryFind(OrderId orderId, String tenantId) {
        // Illustrates querying by orderId + tenantId.
        return null;
    }
}
```

Here `orderId` and `tenantId` determine business outcomes. Passing them explicitly lets readers see immediately which inputs affect the result; compilers and IDEs also help locate all call sites.

**Pros:**

- Dependencies are visible in signatures; no hidden context.
- Easy to unit test: pass test data directly.
- Easy to reuse methods from jobs, batches, CLIs, and message consumers without opening an ambient scope.
- Independent of threads or dynamic scopes.
- Clean for module/API boundaries: caller and callee share an explicit contract.

**Trade-off:** if metadata does not directly drive intermediate method logic yet must pass through 10 intermediate layers solely to reach logging, auditing, or tracing, signatures bloat and pull context through layers that do not care about it. In that case, `ScopedValue` may fit better.

Do not use `ScopedValue` to hide all dependencies. If `tenantId` governs data access rights, make sure business APIs express or verify tenant policies explicitly. You can bind tenant context for convenient logging/auditing, without letting an implicit context variable replace access control in repositories/services.

## 6. When Should You Use `ThreadLocal`?

`ThreadLocal<T>` associates a separate value with **each thread**. Every thread calling `get()`/`set()` has an independent copy; the value persists until modified, removed, or the thread terminates.

Example:

```java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        serviceCall();
    } finally {
        REQUEST_ID.remove();
    }
}

static void serviceCall() {
    System.out.println(REQUEST_ID.get());
}
```

`ThreadLocal` remains useful when:

- A library or framework requires thread-bound data.
- State genuinely belongs to the thread rather than a short-lived request/task.
- You need per-thread mutable storage (e.g., a formatter or buffer safely confined per thread).
- Integrating with legacy APIs that only read `ThreadLocal` and whose contracts cannot change yet.

### 6.1. Risks with Thread Pools

In a thread pool, a worker executes multiple requests sequentially. If the first request calls `set()` without `remove()`, a later request on the same worker can read the previous request's context. This leaks data across users/tenants and causes hard-to-reproduce bugs.

With nested context, calling `remove()` alone may not suffice because it can wipe out the caller's binding. Managing nested `ThreadLocal` manually requires saving the prior value, setting the new one, and restoring it inside `finally`:

```java
private static final ThreadLocal<String> TENANT =
        new ThreadLocal<>();

static void withTenant(String tenant, Runnable action) {
    String previous = TENANT.get();
    TENANT.set(tenant);
    try {
        action.run();
    } finally {
        if (previous == null) {
            TENANT.remove();
        } else {
            TENANT.set(previous);
        }
    }
}
```

This example assumes `null` is not a valid tenant value. If the application needs to distinguish “unbound” from “bound to null”, a more explicit state representation is needed.

### 6.2. `InheritableThreadLocal` Is Not a Universal Task-Propagation Solution

`InheritableThreadLocal` copies values from parent thread to child thread **when the child thread is created**. It does not automatically copy context each time a task is submitted to a thread pool. A pre-created worker thread will not receive context from a request submitting a task later.

Therefore, do not use `InheritableThreadLocal` assuming every executor, `CompletableFuture`, or thread pool automatically forwards request context accurately. When context propagation across async tasks is required, use a mechanism designed for that executor/framework, or capture and pass data explicitly.

## 7. Decision Table: Choosing by Data Nature

| Question | If “Yes” | Option to Consider |
|---|---|---|
| Is the data a business input directly affecting method output? | Caller and callee need a clear contract | **Explicit parameters** |
| Is the data metadata read across many layers during one execution? | Intermediate methods avoid parameter plumbing | **ScopedValue** |
| Must the value be freely mutated throughout a thread's lifetime? | API is designed around per-thread mutable state | **ThreadLocal** |
| Must data follow every executor/thread automatically? | Needs controlled propagation, not just per-thread state | Check framework context propagation or pass task context explicitly |
| Must data survive after the request ends or across restarts? | This is durable state | Persist in a database/message/store; do **not** use `ScopedValue`/`ThreadLocal` |
| Is the method called independently from CLI, HTTP, scheduled jobs, and message consumers? | Context must be clear at each entry point | Explicit parameters or adapters opening scopes at each entry point |
| Only a legacy library reads `ThreadLocal`? | Library API cannot be changed yet | Use `ThreadLocal` in an adapter with tight scoping and cleanup |
| Need to share read-only context with structured child tasks? | Subtasks live within parent scope under a supported model | `ScopedValue` with compatible structured concurrency mechanisms |

**Practical rule:** start with explicit parameters for business data; use `ScopedValue` for scoped, read-only context across call chains; keep `ThreadLocal` when state truly belongs to the thread or library boundaries demand it.

## 8. Real-World Example: Request Context Shared Across Multiple Service Layers

Suppose an application receives an order-creation request. `requestId`, `tenantId`, and `userId` are used for logging/auditing across many layers, without every method needing those three parameters. This is a strong candidate for `ScopedValue`.

### 8.1. Creating an Immutable Context

```java
public record RequestContext(
        String requestId,
        String tenantId,
        String userId) {
}
```

Records express context concisely and discourage post-construction changes. Still, records only guarantee **shallow immutability**: if a component is a mutable `List` or `Map`, callers can mutate its contents. Use immutable components or defensive copies when necessary.

### 8.2. Encapsulating the Key Instead of Exposing It Directly

```java
import java.lang.ScopedValue;
import java.util.Objects;
import java.util.function.Supplier;

public final class RequestContextScope {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestContextScope() {}

    public static <T> T call(
            RequestContext context, Supplier<T> operation) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(operation);

        return ScopedValue.where(CURRENT, context)
                .call(operation::get);
    }

    public static void run(
            RequestContext context, Runnable operation) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(operation);

        ScopedValue.where(CURRENT, context).run(operation);
    }

    public static RequestContext current() {
        return CURRENT.orElseThrow(() ->
                new IllegalStateException("Request context is not bound"));
    }
}
```

The `CURRENT` key is `private static final` and never returned directly. Classes permitted to read context call `RequestContextScope.current()`. This encapsulation restricts access to the key; it is part of capability design, not a substitute for authorization or data validation.

### 8.3. Bind at the Entry Point, Read in Deep Layers

```java
public final class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    public OrderResponse create(
            AuthenticatedPrincipal principal,
            CreateOrderRequest request) {

        RequestContext context = new RequestContext(
                request.requestId(),
                principal.tenantId(),
                principal.userId());

        return RequestContextScope.call(context, () ->
                orders.create(request));
    }
}
```

In the service:

```java
public final class OrderService {
    private final OrderRepository repository;
    private final AuditLog audit;

    public OrderService(OrderRepository repository, AuditLog audit) {
        this.repository = repository;
        this.audit = audit;
    }

    public OrderResponse create(CreateOrderRequest request) {
        RequestContext context = RequestContextScope.current();

        audit.record(
                context.requestId(),
                context.userId(),
                "order.create");

        return repository.insert(
                context.tenantId(),
                request.toOrder());
    }
}
```

`OrderService.create` does not have to receive `RequestContext` when it is purely cross-cutting metadata. Business input `request` remains an explicit parameter. This combines both mechanisms rather than forcing one choice across the entire application.

**Security boundary:** `tenantId` in the context is only data used to enforce policy. Repositories/services must still verify access rights against the authenticated principal and allowed tenants. Never trust a client-supplied `tenantId`; the entry point must derive it from a verified identity.

In real applications, `request.requestId()` above should be an ID generated or validated by trusted middleware; avoid trusting an arbitrary ID from a client payload as a correlation identifier if uniqueness guarantees are required.

## 9. When to Bind One Record Instead of Multiple `ScopedValue` Keys?

`ScopedValue` is designed for a **relatively small number of keys**. The JDK 25 implementation includes a per-thread cache; creating and alternating across too many keys can lower cache hit rates. If fields always travel together, a context record is usually easier to manage than many independent keys.

Avoid creating a separate key for every small attribute like `REQUEST_ID`, `TENANT_ID`, `USER_ID`, `LOCALE`, `REGION`, and `FEATURE_FLAG` when they belong to one unified context. Instead use:

```java
record ExecutionContext(
        String requestId,
        String tenantId,
        String userId,
        Locale locale) {
}

private static final ScopedValue<ExecutionContext> CONTEXT =
        ScopedValue.newInstance();
```

Then bind once:

```java
ExecutionContext context = new ExecutionContext(
        "req-42", "tenant-a", "user-7", Locale.forLanguageTag("vi"));

ScopedValue.where(CONTEXT, context).run(() -> processOrder());
```

Conversely, if two values have **different lifetimes and access permissions**, or one value is needed in only part of the call chain, splitting keys can help narrow access boundaries. Balance key count, data cohesion, and capability boundaries.

## 10. Sharing Across Threads: What Is Automatic and What Is Not?

A `ScopedValue` binding is **per-thread**. On the thread executing `run`/`call`, synchronously invoked methods can read the binding. However, never assume an arbitrary task submitted to another executor automatically receives the submitting thread's binding.

### 10.1. Standard Executors Do Not Auto-Propagate `ScopedValue`

Example making an unsafe propagation assumption:

```java
RequestContextScope.run(context, () -> {
    executor.submit(() -> {
        // Worker does not automatically receive the submitting thread's binding.
        processInBackground();
    });
});
```

`executor` may run on a different worker thread. The binding was established on the thread calling `run`, so worker code does not inherit that value by default. `ThreadLocal` also does not automatically propagate per task onto existing worker threads.

### 10.2. Capture Context and Rebind Inside the Task

If business logic requires propagating context to a task, capture the necessary data at submission time and rebind **inside the task body**:

```java
RequestContext captured = RequestContextScope.current();

executor.submit(() ->
        RequestContextScope.run(captured, () -> {
            backgroundOrderWork();
        }));
```

For value-returning tasks:

```java
RequestContext captured = RequestContextScope.current();

CompletableFuture<Order> future =
        CompletableFuture.supplyAsync(
                () -> RequestContextScope.call(
                        captured,
                        () -> orderService.loadOrder(orderId)),
                executor);
```

This makes explicit exactly which data crosses the async boundary. Capture only genuinely required fields; never retain full request objects, servlet requests, mutable security contexts, or expired resources. Tasks also need timeout/cancellation policies and must not keep using context after the business operation ends.

If a framework already provides context propagation for tracing, security, or observability, use the framework's compatible mechanism instead of building a competing propagation layer.

### 10.3. Structured Concurrency in Java 25: Distinguish Final vs. Preview APIs

`ScopedValue` supports binding sharing in structured concurrency scenarios: bindings are captured when creating a `StructuredTaskScope` and inherited by child threads forked by that scope. The parent scope waits for subtasks to finish before exiting, keeping binding lifetimes structurally bounded.

However, **`StructuredTaskScope` in Java 25 is still a preview API** (JEP 505, fifth preview). `ScopedValue` is final; `StructuredTaskScope` does not become final along with it. If a project intentionally experiments with structured concurrency on JDK 25, preview must be enabled per build/runtime processes while accepting potential API changes. Do not treat `StructuredTaskScope` as a stable production dependency in a lesson requiring only final APIs.

When using `ScopedValue` solely in synchronous call chains or with explicit capture/rebind on executors, you **do not need** `StructuredTaskScope` and do not need `--enable-preview` for `ScopedValue`.

## 11. `ScopedValue` and Virtual Threads

Virtual threads are lightweight Java threads designed to support high volumes of blocking operations concurrently. `ThreadLocal` works on virtual threads, though each virtual thread keeps its own state. When creating huge numbers of virtual threads where each holds many `ThreadLocal` entries or large objects, that memory footprint must be budgeted.

`ScopedValue` suits **read-only, scoped** context in virtual-thread and structured concurrency models because bindings do not require maintaining mutable per-thread maps across the lifetime of reused worker threads. Still:

- `ScopedValue` does not auto-propagate to every manually created virtual thread.
- `Thread.startVirtualThread(...)` or virtual-thread executors are not equivalent to `StructuredTaskScope` structured inheritance.
- When propagation across independent tasks is required, capture data and rebind inside the task, or use framework-supported propagation.
- Do not choose `ScopedValue` assuming it is always faster than `ThreadLocal`. Measure real workloads, key counts, bind/get frequency, and memory retained by contexts.

If existing code uses `ThreadLocal` cleanly without cleanup or propagation bugs, there is no need to migrate solely because you adopt virtual threads. Switch when the data's semantics align better with `ScopedValue`'s immutable scoping.

## 12. Security, Mutability, and Key Visibility

Oracle describes a `ScopedValue` key as a **capability**: code holding the key can read the value when bound. Designing key visibility is therefore critical.

Principles:

1. Declare keys with narrow scope, typically `private static final` in the class or nest responsible for managing context.
2. Expose controlled reader methods (`currentTenant()`, `requestId()`) if other modules genuinely need them, instead of making keys public system-wide.
3. Bind an immutable or read-only context object; `ScopedValue` does not make the bound object immutable on its own.
4. Do not bind credentials, access tokens, or secrets purely for convenient access. If sensitive info must be passed, restrict scope, read rights, and lifetime; prefer opaque handles over raw secrets.
5. Never treat `ScopedValue` as an independent security boundary. Authentication/authorization must still be checked at resource access points.
6. Never allow async callbacks/tasks to retain context longer than the required business lifetime.

### What Is the Risk with Mutable Values?

```java
record MutableContext(Map<String, String> attributes) {}
```

This record is not truly immutable if the inner map can still be modified. Two subtasks reading the same binding while one mutates the map can cause data races or make the other task observe inconsistent state.

Create an immutable copy instead:

```java
record SafeContext(Map<String, String> attributes) {
    SafeContext {
        attributes = Map.copyOf(attributes);
    }
}
```

`Map.copyOf` produces a map unmodifiable via the returned reference; map values should also be immutable for deep safety. For complex data, use immutable objects or synchronize all shared access.

## 13. Comparing Lifecycles via a `ThreadLocal` and `ScopedValue` Example

For the same goal of passing `requestId` to downstream methods, the two APIs differ significantly.

**ScopedValue:**

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void handle(String requestId) {
    ScopedValue.where(REQUEST_ID, requestId).run(() -> {
        serviceCall();
    });
}

static void serviceCall() {
    System.out.println(REQUEST_ID.get());
}
```

When `run` exits, the binding is automatically restored. No manual cleanup call is needed.

**ThreadLocal:**

```java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        serviceCall();
    } finally {
        REQUEST_ID.remove();
    }
}

static void serviceCall() {
    System.out.println(REQUEST_ID.get());
}
```

Here the programmer is responsible for cleaning up state. Omitting `finally` allows a reused worker thread to carry the old `requestId` into the next request. With nested contexts, the previous value must be restored instead of unconditionally calling `remove()`.

| Scenario | ScopedValue | ThreadLocal |
|---|---|---|
| Handler method completes | Binding automatically ends with operation | Value persists until set/removed or thread ends |
| Exception | Binding automatically restored | Must clean up in `finally` |
| Nested scope | New binding nested; outer value restored | Must save and restore previous value manually |
| Updating value within same scope | No `set`; open a new nested binding | Can call `set` anytime |
| Use in executors | Capture and rebind or use supported propagation | Capture/set/remove per task; never rely on stale worker state |

These are differences in **semantics and lifecycle**, not a benchmark. If an application genuinely needs a mutable variable living across the lifetime of a thread, `ThreadLocal` remains the better fit.

## 14. Performance: Optimize After Measuring, Not by API Name Alone

`ScopedValue` is designed for a **relatively small number of keys**. The JDK 25 implementation uses a per-thread cache for recent bindings; alternating across a large number of keys can lower cache hit rates and force lookups to walk enclosing scopes. Grouping values that share a lifetime into one immutable record is therefore usually sensible.

When evaluating performance, measure separately:

- Cost of creating keys/bindings and executing `run`/`call`.
- Number of `get()` calls per request/task.
- Number of simultaneously bound keys and nesting depth.
- Throughput, allocation rate, GC, and p95/p99 latency.
- Number of virtual threads and context memory retained.
- Propagation overhead when submitting to executors.

Do not claim `ScopedValue` is faster than `ThreadLocal` across every workload. Results depend on JDK patch, key count, call-chain depth, thread model, value types, and benchmark setup. Use JMH or representative benchmarks with proper warmup and forks; compare on the same JDK 25 and workload rather than extrapolating from a tiny micro-loop to an entire system.

Do not tune internal `ScopedValue` system properties just because they appear in implementation notes. Start with standard APIs and measure bottlenecks first. If considering implementation-specific properties, verify documentation for your exact JDK vendor/patch and retest after upgrades.

## 15. Testing and Mechanism Selection Checklist

### 15.1. Cases to Test with `ScopedValue`

| Test Case | Expected Behavior |
|---|---|
| `get()` inside bound scope | Returns expected value |
| `get()` when unbound | Throws `NoSuchElementException` |
| `isBound()` outside scope | `false` |
| `orElse(default)` outside scope | Returns default value |
| Scope completes normally | Binding ends or restores outer binding |
| Operation throws exception | Binding is still restored |
| Nested binding with same key | Inner scope sees new value; outer scope sees old value again |
| Two threads bind distinct values | Each thread reads its own binding |
| Task submitted to standard executor | Does not see submitting thread's binding by default |
| Task captures and rebinds explicitly | Task reads the captured context |
| Context contains mutable collection | Check for races and unintended modifications |
| Many keys bound | Evaluate grouping into a single record |

### 15.2. Minimal Test Without Preview

```java
import static org.junit.jupiter.api.Assertions.*;

import java.lang.ScopedValue;
import org.junit.jupiter.api.Test;

class ScopedValueTest {
    private static final ScopedValue<String> KEY =
            ScopedValue.newInstance();

    @Test
    void bindingIsRestoredAfterRun() {
        assertFalse(KEY.isBound());

        ScopedValue.where(KEY, "outer").run(() -> {
            assertEquals("outer", KEY.get());

            ScopedValue.where(KEY, "inner").run(() ->
                    assertEquals("inner", KEY.get()));

            assertEquals("outer", KEY.get());
        });

        assertFalse(KEY.isBound());
    }

    @Test
    void bindingIsRestoredWhenOperationThrows() {
        assertThrows(IllegalStateException.class, () ->
            ScopedValue.where(KEY, "temporary").run(() -> {
                assertEquals("temporary", KEY.get());
                throw new IllegalStateException("expected");
            }));

        assertFalse(KEY.isBound());
    }
}
```

This example requires JUnit Jupiter on the test classpath. Because `ScopedValue` is final in Java 25, tests do not need `--enable-preview`. Each test should use its own key or ensure tests sharing keys do not leak scopes across executions.

### 15.3. Decision Checklist for Code Reviews

- Is the data **business input** or **cross-cutting metadata**?
- If business input, can we pass it as a parameter to keep dependencies explicit?
- If metadata, where does the bound scope begin and end?
- Which methods are permitted to read the key? Is the key exposed more broadly than necessary?
- Is the value immutable, or properly synchronized if shared?
- Are there executors, `CompletableFuture`, or other threads in the call chain?
- Is anyone assuming `ThreadLocal`/`ScopedValue` auto-propagates across tasks?
- With `ThreadLocal`, is `remove()`/restoration guaranteed on every exit path?
- With virtual threads, is the context memory retained per task reasonable?
- Are there benchmarks proving optimization is needed, or is an API being swapped merely out of trend-chasing?

## 16. Practice Exercises and Completion Criteria

### Exercise 1 — Choose Parameters or `ScopedValue`

A method `calculateShipping(Order order, ShippingPolicy policy)` needs `order` and `policy`; a logger five layers deeper needs `requestId`. Identify which data should be parameters and which suits `ScopedValue`. Explain using dependencies and lifetimes.

### Exercise 2 — `ThreadLocal` Leak Bug

A web server uses a 20-worker thread pool. Request A calls `CURRENT_TENANT.set("tenant-A")` and then throws an exception before `remove()`. What tenant does Request B read when running on the same worker afterward? Fix it with `try/finally`, and explain why `ScopedValue` reduces this risk.

### Exercise 3 — Nested Binding

Bind `USER = "alice"`, rebind `USER = "service"` inside, and throw an exception in the inner scope. What value is observed after catching the exception in the outer scope? Write a test proving the outer binding is restored.

### Exercise 4 — Async Propagation

A request binds `requestId` using `ScopedValue` and submits a task to an `ExecutorService`. Why shouldn't the task assume it can read the submitting thread's binding? Write a wrapper capturing `RequestContext` and rebinding it inside the task.

### Exercise 5 — Sharing Mutable Context

A context record containing a mutable `Map<String, Object>` is bound to a `ScopedValue`. Why doesn't the key binding make the map immutable? Propose a way to build an immutable snapshot and identify when synchronization is needed.

### Exercise 6 — Virtual Threads and Preview APIs

Distinguish `ThreadLocal`, `ScopedValue`, and `StructuredTaskScope` in Java 25. Which APIs are final, and which remain preview? Why shouldn't `StructuredTaskScope` be treated as a stable production API in a project without preview enabled?

### Passing Criteria

You have completed this lesson when you can:

1. Explain that `ScopedValue` is a final API as of Java 25, knowing `newInstance`, `where`, `run`, `call`, `get`, `isBound`, `orElse`, and `orElseThrow`.
2. Describe dynamic scope, automatic restoration after return/exception, and nested rebinding.
3. Choose explicit parameters for business data, `ScopedValue` for scoped unidirectional context, and `ThreadLocal` for thread-confined state or required library compatibility.
4. Never confuse per-thread bindings with automatic propagation across executors or arbitrary threads.
5. Design keys with narrow visibility and immutable or properly synchronized values.
6. Manage `ThreadLocal` cleanup and understand thread-pool and virtual-thread behavior.
7. Distinguish final `ScopedValue` from preview `StructuredTaskScope` in Java 25; never require preview flags for `ScopedValue`.
8. Base decisions on semantics and representative benchmarks rather than assumptions about speed.

### References

1. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): design rationale and API finalization in Java 25.
2. [Java SE 25 API — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): binding, dynamic scope, rebinding, per-thread semantics, inheritance, and implementation notes.
3. [Java SE 25 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `where`, `run`, `call`, immutable carrier.
4. [Java SE 25 API — `ThreadLocal`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html): independent per-thread state.
5. [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview status of `StructuredTaskScope` in Java 25.
6. [Oracle Java 25 — Scoped Values guide](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): using `ScopedValue` in core libraries.

> **Currency note:** `ScopedValue` became a standard API in Java 25 and continues as a Java SE API in later JDKs. `ThreadLocal` remains supported; choose by semantics rather than treating it as legacy. `StructuredTaskScope` in Java 25 is still preview, so this lesson only notes compatibility limits and does not make it a mandatory production example.
