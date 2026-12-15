# Passing Context Across Multiple Service Layers with Explicit Bounded Scope

> **Chapter:** ScopedValue Applications
>
> **Version:** Java 25 — **JEP 506: Scoped Values** has become a permanent API. This hands-on lesson uses the finalized Java 25 API, focusing on a read-only request context across a service call chain. The asynchronous section clearly distinguishes supported inheritance mechanisms from executor/thread boundaries that require explicit context propagation.

## 1. The Problem: Multiple Layers Need the Same Request Context

An order request passes through multiple layers:

1. The HTTP adapter receives the request and determines the tenant information from the authenticated identity.
2. `OrderService` validates the order and calls `InventoryService`.
3. `InventoryService` records the activity and calls `WarehouseService`.
4. Deep layers need the correlation ID, tenant, and locale to write logs, select business rules, or format notifications.

Passing three context parameters through every method bloats many signatures even when those methods do not actually process the context. Storing them in mutable global variables risks concurrent requests reading the wrong data. `ScopedValue` solves a specific problem: **passing a value in a read-only downward direction across nested calls, within an execution scope that has an explicit start and end**.

### Practice Objectives

After this lesson, you will be able to:

- Create a `ScopedValue` as a key for a context shared within a module.
- Bind the context at the request boundary using `ScopedValue.where(...).run(...)`.
- Read the context across multiple service layers without adding parameters to every method.
- Handle unbound cases and ensure bindings are restored after exceptions.
- Use nested scopes to temporarily swap context and then return to the outer context.
- Explicitly rebind context when submitting tasks to an asynchronous executor.
- Distinguish `ScopedValue` from `ThreadLocal`, framework contexts, and data sent over the network.

## 2. What Is ScopedValue and When Should You Use It?

`ScopedValue<T>` is a key that shares a value with methods invoked directly or indirectly within a **dynamic scope**. You create a key, bind the key to a value for an operation, and methods running inside that operation can call `get()` to read the value.

~~~java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

void handleRequest() {
    ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
        serviceA();
    });
}

void serviceA() {
    serviceB();
}

void serviceB() {
    System.out.println(REQUEST_ID.get()); // req-42
}
~~~

In this example, `serviceA()` and `serviceB()` do not take `requestId` as a parameter, yet they still read the binding established by the caller. When the operation finishes, the binding returns to its previous state. If an exception escapes the operation, scope restoration still takes place.

### Key Characteristics to Remember

| Characteristic | Practical Meaning |
| --- | --- |
| **Dynamic scope** | The value is active while the bound operation and its nested calls are executing. |
| **One-way transmission** | The caller sets it; the callee reads it. The callee has no API to overwrite the current binding within the same scope. |
| **Per-thread binding** | Each thread has its own binding. It is not a global variable automatically shared across all threads. |
| **Nested rebinding** | The same key can be rebound in a child scope; when the child scope ends, the prior binding is restored. |
| **Automatic cleanup** | No need to call `remove()` after each request; `run()`/`call()` manages the binding lifecycle. |
| **Final API as of Java 25** | Usable without enabling preview features. |

`ScopedValue` is not a place to store mutable state across layers. The bound value should be an immutable object; if business state must be modified, use a service, repository, or state-management object with an explicit contract.

## 3. Designing the Context: Grouping Related Values into One Record

A request might need a correlation ID, a tenant, and a locale. Instead of creating three separate `ScopedValue`s, group them into a single record:

~~~java
// File: RequestContext.java
package com.example.orders.context;

import java.util.Locale;
import java.util.Objects;

public record RequestContext(
        String correlationId,
        String tenantId,
        Locale locale) {

    public RequestContext {
        correlationId = requireText(correlationId, "correlationId");
        tenantId = requireText(tenantId, "tenantId");
        locale = Objects.requireNonNull(locale, "locale");
    }

    private static String requireText(String value, String name) {
        Objects.requireNonNull(value, name);
        if (value.isBlank()) {
            throw new IllegalArgumentException(name + " must not be blank");
        }
        return value;
    }
}
~~~

`record` keeps the data structure concise and makes its components `final`. However, a record is only shallowly immutable: if you add a `List`, `Map`, or mutable object, make a defensive copy and use immutable collections before binding.

**Choose minimal data:** correlation ID, authenticated tenant, and locale are easy-to-observe examples. Do not put passwords, bearer tokens, session secrets, or the entire HTTP request into the context. The tenant ID must come from server-side authentication/authorization results; do not trust an arbitrary client-supplied header.

## 4. Encapsulating the Key and Context Access API

Create a single class that owns the key. Keep the `ScopedValue` `private static final` so external code cannot bind or access the key directly:

~~~java
// File: RequestContexts.java
package com.example.orders.context;

import java.lang.ScopedValue;
import java.util.Objects;
import java.util.Optional;

public final class RequestContexts {

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestContexts() {
    }

    public static void runWith(RequestContext context, Runnable operation) {
        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(operation, "operation");

        ScopedValue.where(CURRENT, context).run(operation);
    }

    public static RequestContext current() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException("No request context is bound"));
    }

    public static Optional<RequestContext> find() {
        return CURRENT.isBound()
                ? Optional.of(CURRENT.get())
                : Optional.empty();
    }
}
~~~

### Why Not Make the Key Public?

A `ScopedValue` also acts as a **capability**: any code holding a reference to the key can read its value when bound. Therefore:

- Keep the key `private` inside the class that owns the context.
- Expose only the necessary accessors such as `current()` or `find()`.
- Treat `runWith` as an API for adapters at the request/job boundary; restrict where it can be called using application package/module boundaries. Never expose the raw key or open the binder to every consumer.
- If a module only needs the correlation ID, consider exposing a narrow accessor instead of the entire object containing sensitive fields.

`runWith` validates both `context` and `operation` before binding. In this example, the method is `public` so an adapter in another package can call it; real codebases should restrict calling rights to trusted boundary classes. `current()` expresses a mandatory context contract; `find()` is useful when the same service may be called outside a request, such as from a batch job or admin task.

## 5. Passing Context Across Multiple Service Layers

We use three layers: an adapter that creates the context, `OrderService` that processes the order, and `InventoryService` that reads the same context. The example uses plain Java to focus on JDK semantics; Spring or Jakarta annotations can be added at the adapter layer in a real application.

### 5.1. The Services

~~~java
// File: WarehouseService.java
package com.example.orders.service;

import com.example.orders.context.RequestContexts;

public class WarehouseService {

    public void checkAvailability(String sku, int quantity) {
        var context = RequestContexts.current();

        System.out.printf(
                "warehouse check: request=%s tenant=%s sku=%s quantity=%d%n",
                context.correlationId(),
                context.tenantId(),
                sku,
                quantity);
    }
}
~~~

~~~java
// File: InventoryService.java
package com.example.orders.service;

import com.example.orders.context.RequestContexts;

public class InventoryService {

    private final WarehouseService warehouse;

    public InventoryService(WarehouseService warehouse) {
        this.warehouse = warehouse;
    }

    public void reserve(String sku, int quantity) {
        var context = RequestContexts.current();

        System.out.printf(
                "inventory reserve: request=%s locale=%s%n",
                context.correlationId(),
                context.locale());

        warehouse.checkAvailability(sku, quantity);
    }
}
~~~

~~~java
// File: OrderService.java
package com.example.orders.service;

import com.example.orders.context.RequestContexts;

public class OrderService {

    private final InventoryService inventory;

    public OrderService(InventoryService inventory) {
        this.inventory = inventory;
    }

    public void placeOrder(String sku, int quantity) {
        var context = RequestContexts.current();

        System.out.printf(
                "order accepted: request=%s tenant=%s%n",
                context.correlationId(),
                context.tenantId());

        inventory.reserve(sku, quantity);
    }
}
~~~

The services do not receive `RequestContext` via constructors or per-method parameters. They read the currently active context. In a real system, use this pattern only for **cross-cutting context with a clear lifecycle**; data that directly drives business results should remain explicit parameters.

### 5.2. Binding at the Request Boundary

~~~java
// File: CheckoutEndpoint.java
package com.example.orders.web;

import com.example.orders.context.RequestContext;
import com.example.orders.context.RequestContexts;
import com.example.orders.service.OrderService;

import java.util.Locale;

public class CheckoutEndpoint {

    private final OrderService orders;

    public CheckoutEndpoint(OrderService orders) {
        this.orders = orders;
    }

    public void handle(
            String correlationId,
            String authenticatedTenantId,
            String sku,
            int quantity) {

        var context = new RequestContext(
                correlationId,
                authenticatedTenantId,
                Locale.forLanguageTag("vi-VN"));

        RequestContexts.runWith(
                context,
                () -> orders.placeOrder(sku, quantity));
    }
}
~~~

`authenticatedTenantId` in the example represents a tenant already verified by the authentication/authorization layer. If obtained from an HTTP header, it must be cross-checked against the authenticated identity before constructing the context. The correlation ID also needs length limits and character validation to avoid log injection.

Execution flow:

~~~mermaid
sequenceDiagram
    participant H as HTTP Adapter
    participant C as RequestContexts
    participant O as OrderService
    participant I as InventoryService
    participant W as WarehouseService
    H->>C: runWith(context, operation)
    C->>O: placeOrder(...)
    O->>C: current()
    C-->>O: RequestContext
    O->>I: reserve(...)
    I->>C: current()
    C-->>I: RequestContext
    I->>W: checkAvailability(...)
    W->>C: current()
    C-->>W: RequestContext
    W-->>H: Call completes
    Note over C,H: When operation finishes, the binding is restored
~~~

Because the methods run synchronously on the same thread, the binding remains active throughout the call chain. There is no need to pass the context as a parameter through every layer.

## 6. Reading Safely When Context Might Not Exist

`ScopedValue.get()` throws `NoSuchElementException` if the key is not bound on the current thread. That is appropriate when the context is mandatory, yet a service may also be called from batch jobs, tests, or the command line.

Three common ways to read:

~~~java
// Context is mandatory:
RequestContext required = RequestContexts.current();

// Check before using:
var optional = RequestContexts.find();
if (optional.isPresent()) {
    audit(optional.get().correlationId());
}

// Or use a fallback value:
String requestId = RequestContexts.find()
        .map(RequestContext::correlationId)
        .orElse("system-task");
~~~

At the direct API level, `ScopedValue` provides:

| Method | Result |
| --- | --- |
| `get()` | Returns the current value; throws `NoSuchElementException` if unbound. |
| `isBound()` | Indicates whether the key is currently bound on the current thread. |
| `orElse(other)` | Returns the value or a fallback value. |
| `orElseThrow(supplier)` | Returns the value or throws the exception produced by the supplier. |

Do not use silent fallbacks for security context. If tenant or principal is mandatory, a missing binding must fail the request clearly rather than assigning a default tenant.

## 7. Nested Scope: Temporarily Swapping Context and Restoring

A nested call may need a different context—for example, an internal sub-task needing a child correlation ID to separate logs. `ScopedValue` supports **rebinding**:

~~~java
var outer = new RequestContext("req-100", "tenant-a", Locale.forLanguageTag("vi-VN"));
var inner = new RequestContext("req-100-audit", "tenant-a", Locale.forLanguageTag("vi-VN"));

RequestContexts.runWith(outer, () -> {
    System.out.println(RequestContexts.current().correlationId());
    // req-100

    RequestContexts.runWith(inner, () -> {
        System.out.println(RequestContexts.current().correlationId());
        // req-100-audit
    });

    System.out.println(RequestContexts.current().correlationId());
    // req-100: outer binding is restored
});
~~~

Scopes on the same thread nest cleanly. When the inner operation ends, the previous binding returns. This avoids saving the old value, assigning the new value, and having to remember manual restoration.

**Do not use nested scopes to switch identities or tenants arbitrarily.** Any tenant switch requires an independent authentication/authorization step; rebinding is a Java scoping mechanism, not an authorization mechanism.

## 8. Cleanup on Return or Exception

`ScopedValue.where(key, value).run(operation)` manages the binding lifecycle. When the operation finishes normally or throws an exception, the binding returns to its pre-call state.

~~~java
var context = new RequestContext(
        "req-exception",
        "tenant-a",
        Locale.forLanguageTag("vi-VN"));

try {
    RequestContexts.runWith(context, () -> {
        if (RequestContexts.find().isEmpty()) {
            throw new IllegalStateException("Context should be bound");
        }
        throw new IllegalArgumentException("Simulated failure");
    });
} catch (IllegalArgumentException expected) {
    System.out.println("Request failed as expected");
}

System.out.println(RequestContexts.find().isEmpty()); // true
~~~

If `runWith` is called inside another scope, the outer binding is still restored after an exception. Thus you do not need `finally { CURRENT.remove(); }` as in some `ThreadLocal` patterns.

However, binding cleanup **does not roll back business side effects**. Database transactions, message publications, file writes, and HTTP calls still need their own transaction/compensation/retry mechanisms.

## 9. ScopedValue and Asynchrony: No Automatic Propagation to Every Executor

This limitation must be understood before applying `ScopedValue` in real services:

- `ScopedValue` bindings are **per-thread**.
- Synchronous calls on the same thread observe the current binding.
- Never assume `ExecutorService`, `CompletableFuture`, library callbacks, or arbitrary thread pools automatically inherit bindings.
- `StructuredTaskScope` has a mechanism to inherit scoped-value bindings for subtasks, but in **JDK 25, Structured Concurrency is still a preview API**. Do not rely on it as a finalized Java 25 API if production requirements permit only stable features.

### 9.1. Passing Context Explicitly When Submitting Tasks

When submitting work to a regular executor, capture the context while inside the scope and rebind it inside the task:

~~~java
RequestContext captured = RequestContexts.current();

executor.execute(() ->
        RequestContexts.runWith(
                captured,
                () -> invoiceService.generate(invoiceId)));
~~~

`captured` is an immutable record so it can be shared safely. The task running on the worker thread gets its own scope; when the task ends, the binding on the worker thread is restored. Do not keep a `ScopedValue` binding alive beyond the task lifecycle.

With `CompletableFuture`, you can wrap it similarly:

~~~java
RequestContext captured = RequestContexts.current();

CompletableFuture<Void> future = CompletableFuture.runAsync(
        () -> RequestContexts.runWith(
                captured,
                () -> reportService.refresh(reportId)),
        executor);
~~~

This is **explicit propagation**: at the task-submission boundary, we snapshot the immutable context and establish a binding on the worker. It is clearer and easier to test than assuming every async framework understands `ScopedValue`.

### 9.2. Virtual Threads Do Not Mean Every Task Automatically Receives Context

Virtual threads have been a finalized feature since Java 21 and remain useful in Java 25. `ScopedValue` is designed to work well with lightweight threads, yet that **does not mean every arbitrarily spawned thread or virtual thread automatically inherits all bindings**.

When creating standalone threads or submitting tasks via an executor, verify the contract of the concurrency construct being used. If there is no supported inheritance mechanism, explicitly rebind the context inside the task as shown above.

### 9.3. StructuredTaskScope Is Preview in Java 25

The Java SE 25 API specifies that creating a `StructuredTaskScope` captures current scoped-value bindings; subtasks forked within that scope inherit those bindings. However, `StructuredTaskScope` remains **preview in Java 25**. If experimenting with it, you must enable preview for the target release at both compile time and runtime, and accept that the API may change.

~~~java
// Illustrates the idea; NOT production code using finalized Java 25 APIs.
// StructuredTaskScope is preview in JDK 25.
//
// ScopedValue.where(CURRENT, context).run(() -> {
//     try (var scope = StructuredTaskScope.open()) {
//         var first = scope.fork(() -> serviceA());
//         var second = scope.fork(() -> serviceB());
//         scope.join();
//         // Read results using the exact JDK's preview API.
//     }
// });
~~~

If your project does not allow preview features, use an existing executor with explicit propagation, or wait until Structured Concurrency becomes finalized in a future JDK release and re-evaluate.

## 10. Comparing ScopedValue with ThreadLocal

`ThreadLocal` remains a valid Java API; it has not been deprecated simply because `ScopedValue` arrived. The two mechanisms solve different needs:

| Criterion | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Primary purpose | Read-only data propagation within a dynamic scope | Storing state associated with individual threads |
| Updates from callee | No API to set the current binding; changes require a nested scope via carrier | Can call `set()` from any code holding the key |
| Lifecycle | Tied to `run()`/`call()`, automatically restored on scope exit | Can persist on the thread until changed or removed |
| Nested context | Built-in rebinding and automatic restoration of prior binding | Must manually save/restore for safe nesting |
| Sharing with structured child tasks | Supported via the `StructuredTaskScope` mechanism | `InheritableThreadLocal` has separate rules and copy costs; executor reuse easily causes surprises |
| Suitable data | Immutable context: correlation, locale, verified tenant | Mutable state genuinely tied to a thread or a library with a `ThreadLocal` contract |

**Do not mechanically replace every `ThreadLocal` with `ScopedValue`.** If a library requires mutable per-thread state, or a framework manages an internal `ThreadLocal` with its own lifecycle, follow the library's contract. Choose `ScopedValue` when the problem is "caller binds a context, callee reads it, scope exits and auto-restores."

## 11. Framework Integration and System Boundaries

### 11.1. Does Not Automatically Replace Security or Tracing Contexts

A Spring/Jakarta application may already manage request state, security principals, transactions, logging MDC, or tracing context. The JDK's `ScopedValue` does not automatically synchronize with those abstractions.

- **Authentication/authorization:** continue using the framework's security mechanisms; include only minimal immutable info in your context when there is a clear reason.
- **Tracing:** use the tracing framework's instrumentation/propagation to pass trace context over HTTP/RPC; `ScopedValue` does not generate `traceparent` on its own.
- **Transactions:** do not put an `EntityManager`, JDBC connection, or mutable transaction object into the context as a substitute for a transaction manager.
- **Logging MDC:** if you want the correlation ID to appear in logs, integrate with the logging framework and ensure cleanup; binding a `ScopedValue` does not write to MDC automatically.

If a newer framework version offers official `ScopedValue` integration, follow that exact version's documentation. Otherwise, an adapter at the request/task boundary can read the context and rebind purposefully.

### 11.2. ScopedValue Does Not Cross the Network

A scope exists only within the Java process and threads/tasks with an appropriate inheritance mechanism. When calling another service over HTTP, gRPC, or a message broker, you must serialize permitted metadata into protocol fields/headers and re-verify it at the receiving service.

Do not serialize the entire `RequestContext` object by default. Transmit only required fields, follow applicable standards (such as W3C Trace Context for tracing), and never trust tenant/principal data merely because it arrived in a header.

## 12. Testing Scope Behavior

Important tests not only verify that `get()` returns the right value, they also confirm that bindings do not leak into subsequent operations.

JUnit 5 example:

~~~java
// File: RequestContextsTest.java
package com.example.orders.context;

import static org.junit.jupiter.api.Assertions.*;

import java.util.Locale;
import org.junit.jupiter.api.Test;

class RequestContextsTest {

    private RequestContext context(String id) {
        return new RequestContext(id, "tenant-a", Locale.forLanguageTag("vi-VN"));
    }

    @Test
    void bindsValueForTheWholeOperation() {
        RequestContexts.runWith(context("req-1"), () ->
                assertEquals("req-1",
                        RequestContexts.current().correlationId()));

        assertTrue(RequestContexts.find().isEmpty());
    }

    @Test
    void restoresOuterBindingAfterNestedScope() {
        RequestContexts.runWith(context("outer"), () -> {
            assertEquals("outer",
                    RequestContexts.current().correlationId());

            RequestContexts.runWith(context("inner"), () ->
                    assertEquals("inner",
                            RequestContexts.current().correlationId()));

            assertEquals("outer",
                    RequestContexts.current().correlationId());
        });
    }

    @Test
    void clearsBindingWhenOperationThrows() {
        assertThrows(IllegalArgumentException.class, () ->
                RequestContexts.runWith(context("req-fail"), () -> {
                    assertTrue(RequestContexts.find().isPresent());
                    throw new IllegalArgumentException("expected");
                }));

        assertTrue(RequestContexts.find().isEmpty());
    }

    @Test
    void requiredContextFailsWhenNotBound() {
        assertThrows(IllegalStateException.class,
                RequestContexts::current);
    }
}
~~~

### Testing Propagation Across an Executor

An integration test can create a single-thread executor, submit a task from within a scope, and verify the worker reads the context after rebinding:

~~~java
var executor = Executors.newSingleThreadExecutor();
try {
    RequestContexts.runWith(context("req-async"), () -> {
        var captured = RequestContexts.current();
        var result = CompletableFuture.supplyAsync(() -> {
            var value = new AtomicReference<String>();
            RequestContexts.runWith(captured,
                    () -> value.set(RequestContexts.current().correlationId()));
            return value.get();
        }, executor);

        assertEquals("req-async", result.join());
    });
} finally {
    executor.shutdown();
}
~~~

This test proves **the application-written propagation wrapper**, not that the executor automatically inherits scopes. In real tests, prefer `try/finally` or try-with-resources to shut down the executor and apply timeouts to prevent CI hangs.

## 13. Common Pitfalls

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `NoSuchElementException` from `get()` | Method called outside scope or on an unbound thread | Bind at entry point; use `isBound`/`orElse` for flows where context is optional. |
| Context works in controller but is lost in executor | Binding is per-thread; task runs on another worker | Snapshot immutable context and rebind inside the task. |
| Subsequent request reads previous request's context | Usually another state-management bug, e.g., uncleaned `ThreadLocal`; standard `ScopedValue` scopes auto-restore | Inspect all `ThreadLocal` code, static mutable state, and async adapters. |
| Nested operation loses outer context | Manual stack management or binding at the wrong scope | Use nested `ScopedValue.where(...).run(...)`; never manually set/remove. |
| Context can be mutated from deep layers | Bound value is a mutable object | Use records/immutable values, defensive copies of collections, and avoid exposing mutable objects. |
| Too many `ScopedValue` keys | Splitting every context field into separate bindings | Group related values into one immutable record; create only necessary keys. |
| Framework security/MDC lacks data | Framework does not auto-integrate with custom application keys | Configure adapters/integration per framework docs; do not assume automatic sync. |
| Remote service does not receive correlation | `ScopedValue` exists only inside the current JVM | Propagate metadata via standardized, validated protocol/headers. |
| Code using `StructuredTaskScope` fails to compile by default | This API is still preview in JDK 25 | Use only in PoCs with preview flags; use finalized mechanisms for stable production code. |

## 14. Adoption and Operational Criteria in a Codebase

`ScopedValue` fits well when most of the following conditions hold:

1. Data is **read-heavy, rarely or never mutated** during an operation.
2. There is a clear boundary for binding (request, job, transaction orchestration) and the scope does not outlive the operation.
3. Multiple layers need to read the same data, while passing parameters would bloat signatures without adding clarity.
4. Clear rules exist for async work: supported inheritance or explicit rebinding.
5. Keys are encapsulated, data is minimal, and no unnecessary secrets are included.

Avoid using it for:

- State that needs to be written/modified across multiple layers.
- Shared caches, application configuration, or data spanning multiple requests.
- Entity/transaction/session objects with their own lifecycles.
- Data that must cross the network without protocol serialization.
- Replacing framework contexts without official integration.

### Pre-Production Checklist

- [ ] Use JDK 25+; `ScopedValue` is a finalized API, do not enable `--enable-preview`.
- [ ] Declare the key `private static final` in the context-owning class.
- [ ] Bind at a clear boundary using `where(...).run(...)` or `call(...)`.
- [ ] Value is immutable (or all access is properly synchronized).
- [ ] Clear behavior defined when context is absent.
- [ ] Test normal return, exception, nested scope, and unbound cases.
- [ ] For executors/async, rebind context in the worker or use a supported inheritance mechanism.
- [ ] Do not assume virtual threads or arbitrary executors automatically receive bindings.
- [ ] Do not confuse preview `StructuredTaskScope` in Java 25 with a finalized API.
- [ ] Do not place secrets, tokens, or unnecessary PII in the context or logs.
- [ ] Do not mechanically replace framework transactions, security, tracing, MDC, or context.
- [ ] Measure the workload if the goal is performance improvement; do not assume `ScopedValue` is always faster in every scenario.

## 15. Hands-On Exercises

### Exercise A — Passing Context Across Three Layers

Create `RequestContext` with `correlationId`, `tenantId`, and `Locale`. Create `OrderService`, `InventoryService`, and `WarehouseService`. Bind the context in an adapter and read it in all three layers.

**Acceptance criteria:** none of the three context fields are passed as method parameters; `tenantId` must be a verified value; after the operation completes, `RequestContexts.find()` has no binding.

### Exercise B — Nested Rebinding

Bind context `req-parent`, open a child scope `req-child`, then read the context after the child scope completes.

**Acceptance criteria:** inside the child scope it reads `req-child`; after returning it reads `req-parent`.

### Exercise C — Exception Cleanup

Throw an exception inside `runWith`. Catch the exception in the caller and verify there is no remaining binding from the finished operation.

**Acceptance criteria:** the exception still propagates to the caller and the scope is restored automatically.

### Exercise D — Async Executor

Submit a task to an `ExecutorService` from inside a request scope. Try two versions: without rebinding context and with rebinding using a captured immutable context.

**Acceptance criteria:** explain why executor automatic inheritance must not be relied upon; the explicit propagation version reads the right correlation ID and does not leak bindings to subsequent tasks.

### Exercise E — Framework Boundaries

In a Spring application, identify where the framework creates request context, where the security principal is authenticated, and where tracing context is propagated. Design an adapter that puts only minimal values into `ScopedValue`.

**Acceptance criteria:** do not replace `SecurityContext`, transaction managers, or W3C trace propagation with a custom `ScopedValue` key.

## 16. Official Documentation

1. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): goals, scope, and finalizing Scoped Values in JDK 25.
2. [Java SE 25 — ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `get`, `isBound`, `orElse`, `orElseThrow`, nested rebinding, and thread semantics.
3. [Java SE 25 — ScopedValue.Carrier API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `run`, `call`, combining multiple bindings, and restoring bindings after an operation.
4. [Java SE 25 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): scoped-value binding inheritance in structured subtasks; API remains preview in Java 25.
5. [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads finalized since Java 21; distinguishing thread lifecycles from context-propagation mechanisms.
6. [Java SE 25 — ThreadLocal API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html): comparison when mutable per-thread state is needed.

**Remember:** `ScopedValue` is not a new global variable. It is a **read-only binding with dynamic scope and self-restoring lifecycle**. Bind an immutable context at the entry point, read it in service layers, create nested scopes when needed, and handle async boundaries deliberately. That is how you keep request context clear without turning every method into a manual state-passing or management chore.
