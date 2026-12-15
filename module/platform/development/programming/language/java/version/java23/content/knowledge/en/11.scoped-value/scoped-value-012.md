# Keeping Contextual Data Small, Clearly Owned, and Easy to Test

`ScopedValue` makes it easy to pass contextual data across multiple call layers without adding parameters to every intermediate method. However, if you pack too much data into one context, expose keys across the whole application, or bind at an unclear scope, code becomes hard to understand and test—just like using a global variable.

A maintainable approach is to keep the context small and immutable, group values that always travel together into a `record`, restrict key access, and bind the context at the boundary of a business operation. Lower layers only read the data they need. When `run()` or `call()` finishes, the binding is automatically restored, even when an exception occurs.

`ScopedValue` has been a stable API since Java 25 under JEP 506 and remains stable in JDK 27. This article uses the current API `ScopedValue.where(...).run(...)` and `ScopedValue.where(...).call(...)`; it does not use old preview methods such as `runWhere()` or `callWhere()`.

## 1. Why does context need to be small and well-bounded?

In a web request, multiple layers may need a few shared pieces of information:

- `requestId` for logging and trace correlation.
- `tenantId` for scoping data access.
- `userId` or principal for audit logging.
- Locale for formatting messages.

These values may be needed in a deep layer even though intermediate methods do not use them directly. This is a natural fit for `ScopedValue`.

Conversely, avoid putting everything related to a request into one large context. For example, an `HttpServletRequest`, a mutable transaction object, a repository, a service, a full entity graph, or a large cache typically has its own lifecycle and ownership. Binding them solely to avoid passing parameters turns the context into an unruly state bag.

A good context should answer three questions:

1. **Which data truly needs implicit propagation?** Keep only metadata required across multiple layers.
2. **Who creates and binds the data?** Usually the request boundary or the application service starting the operation.
3. **When does the data expire?** When the operation passed to `run()` or `call()` completes.

If a value is used by only one or two methods, an explicit parameter is usually clearer. `ScopedValue` helps when data crosses many intermediate layers that do not need to re-declare the parameter.

## 2. Grouping related values into a record

Scoped Values are designed for a relatively small number of bindings. If a group of values is always passed together, create a named context type and bind a single key instead of creating one `ScopedValue` per field.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

record RequestContext(
        String requestId,
        String tenantId,
        String userId,
        Locale locale,
        Set<String> permissions) {

    RequestContext {
        Objects.requireNonNull(requestId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(userId);
        Objects.requireNonNull(locale);
        permissions = Set.copyOf(permissions);
    }
}
```

This record groups small, well-defined values that normally travel together in a request. `Set.copyOf()` creates an unmodifiable copy of the permission set, preventing callers from retaining a mutable reference and altering contents after the context is built.

`record` provides only shallow immutability (*shallow immutability*). Components of type `String` and `Locale` are immutable; if a record contains a `List`, `Map`, array, or mutable object, make defensive copies or choose appropriate immutable data types. Do not assume declaring a `record` automatically makes every object inside immutable.

### Choosing the right number of fields

| Put in context | Keep outside context |
| --- | --- |
| Request ID, correlation ID | Large business DTOs used in only one layer |
| Tenant ID, authenticated user ID | Entire HTTP request/response |
| Selected locale or timezone | Large entity graphs or collections |
| Immutable tracing metadata | Mutable connections, transactions, or sessions |
| Normalized, immutable permission set | Services, repositories, or dependency injection containers |

You do not need a single generic `RequestContext` for every kind of task if tasks have different data and lifecycles. You can use small records tailored per boundary, such as `RequestContext`, `JobContext`, or `MessageContext`, so type names convey clear meaning.

## 3. Keeping keys under clear ownership

A `ScopedValue` object is both the key and the capability to read the bound value. Only code with access to the key can call `get()` on it. Therefore, do not expose the key across the entire application unless necessary.

A simple pattern is to encapsulate the key and access operations within a single class:

```java
import java.lang.ScopedValue;

final class RequestContextScope {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestContextScope() { }

    static RequestContext current() {
        return CURRENT.get();
    }

    static boolean isBound() {
        return CURRENT.isBound();
    }

    static <R, X extends Throwable> R callWith(
            RequestContext context,
            ScopedValue.CallableOp<? extends R, X> operation) throws X {
        return ScopedValue.where(CURRENT, context).call(operation);
    }

    static void runWith(RequestContext context, Runnable operation) {
        ScopedValue.where(CURRENT, context).run(operation);
    }
}
```

The `CURRENT` key is `private static final`. Code outside the class cannot bind another value directly to the key; it can only use the methods provided by the owning class. In large applications, you can restrict `current()`, `callWith()`, and `runWith()` to an appropriate package or module instead of making them public by default.

Do not return the key from a public getter, store the key in a global registry, or pass the key to untrusted plugins. Controlling key access is part of security design, especially when the context holds user identity or tenant metadata.

## 4. Binding at the operation boundary

The layer receiving the request or the application service initiating a use case is typically the right place to construct the context. It then opens the scope with `callWith()` or `runWith()`. Lower layers read the context only when genuinely needed.

```java
import java.util.Locale;

final class OrderEndpoint {
    Response handle(CreateOrderRequest request, AuthenticatedUser user) {
        RequestContext context = new RequestContext(
                request.requestId(),
                user.tenantId(),
                user.userId(),
                Locale.forLanguageTag(request.languageTag()),
                user.permissions());

        return RequestContextScope.callWith(context,
                () -> OrderService.create(request.order()));
    }
}

final class OrderService {
    static Response create(OrderDraft draft) {
        RequestContext context = RequestContextScope.current();

        Audit.log(
                context.requestId(),
                context.userId(),
                "create-order");

        return OrderRepository.insert(context.tenantId(), draft);
    }
}
```

In this example, `OrderEndpoint` owns when the context is bound. `OrderService` reads the fields it needs but cannot mutate the binding. `OrderDraft` is still passed as a parameter because it is the direct business input of the use case.

This boundary also clarifies the lifecycle. When `OrderService.create()` completes, `callWith()` restores the previous binding. If this is the outermost request, the key returns to the unbound state.

### Using `call()` or `run()`?

- Use `call()` when the operation has a result to return to the caller.
- Use `run()` when the operation only performs work and returns no result.

The `Carrier` created by `where()` is immutable and thread-safe. You can chain multiple bindings with `.where(key, value)`. However, creating a `Carrier` does not open a scope by itself; bindings take effect only when `run()` or `call()` is called on the carrier.

Avoid holding a carrier containing request context inside a singleton or shared cache after the request finishes. A Carrier can retain references to bound values; holding it past the business lifecycle can prolong object retention unnecessarily.

## 5. Do not use Scoped Value to replace every parameter

Scoped Value is a form of implicit parameter, yet not all data should become context. Distinguish direct input data from cross-cutting metadata.

| Kind of data | Appropriate way to pass |
| --- | --- |
| `orderId` that the method processes directly | Method parameter |
| `OrderDraft` that is the primary input of the use case | Method parameter |
| `requestId` needed for logging across many layers | Scoped Value |
| `tenantId` used by many layers to scope data | Scoped Value or explicit parameter depending on security boundaries |
| Query result to return to caller | Return value or result type |
| Mutable state updated by multiple tasks | Synchronized design, aggregate, or dedicated storage |

If you use Scoped Value for every dependency, method signatures look shorter, yet real dependencies become hidden. A `calculatePrice()` method should take the price, quantity, and pricing policy it operates on directly. Only metadata that genuinely needs to cross many layers belongs in the context.

For sensitive data such as permissions, do not use context to bypass authorization checks. Scoped Value helps carry authenticated information; every operation must still enforce access policies appropriate to the requested resource.

## 6. Keeping context immutable and avoiding shared mutable state

Scoped Value bindings are per-thread. When a value is shared with child threads in a supported concurrency construct, the bound object must be immutable or all accesses must be properly synchronized.

This design is unsafe:

```java
final class MutableRequestContext {
    String tenantId;
    final List<String> auditEvents = new ArrayList<>();
}
```

If this object is bound and multiple tasks mutate `auditEvents` concurrently, Scoped Value does not protect the list from race conditions. It manages the binding of the reference, not synchronization of the object's contents.

Instead, use a context record and defensively copy mutable collections with `List.copyOf()` or `Set.copyOf()` directly in the constructor. If you need to update context for a nested segment of processing, construct a new value and rebind it in the child scope:

```java
RequestContext outer = RequestContextScope.current();
RequestContext inner = new RequestContext(
        outer.requestId(),
        outer.tenantId(),
        outer.userId(),
        outer.locale(),
        Set.of("read", "elevated-audit"));

RequestContextScope.callWith(inner, () -> {
    performPrivilegedStep();
    return null;
});

// After callWith(), the outer context is active again.
```

Do not mutate a shared context object. Rebinding makes it explicit that a sub-operation is using a different view or metadata, while the caller preserves the original context.

## 7. Keeping the number of Scoped Values reasonable

The API documentation notes that Scoped Values are designed for a relatively small number of bindings. The binding lookup mechanism uses a per-thread cache; when an application cycles through too many keys, the cache hit rate can drop.

Accordingly, if a request always needs `requestId`, `tenantId`, `userId`, and `locale`, consider binding one `ScopedValue<RequestContext>` instead of four separate keys. This also helps readers recognize that they belong to the same unit of context.

Do not merge values with different lifecycles or ownership just to reduce key count. For instance, request context and transaction context may have separate boundaries. Choose structure based on domain relationships first, then consider the number of bindings.

Do not design applications around a fixed cache size number or tune internal system properties to compensate for having too many keys. Cache size is a JDK implementation detail; the durable design is to keep the number of bindings reasonable and benchmark real workloads when needed.

## 8. Testing Scoped Value without leaking state

Because bindings end automatically when `run()` or `call()` completes, each test can construct its own context per case. There is no need for a `tearDown()` step calling `remove()` as with `ThreadLocal`.

Example using JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Locale;
import java.util.Set;
import org.junit.jupiter.api.Test;

class RequestContextScopeTest {
    private RequestContext sample(String requestId, String tenantId) {
        return new RequestContext(
                requestId,
                tenantId,
                "user-1",
                Locale.US,
                Set.of("read"));
    }

    @Test
    void contextIsAvailableOnlyInsideTheBinding() {
        RequestContext context = sample("req-1", "tenant-a");

        String tenant = RequestContextScope.callWith(
                context,
                () -> RequestContextScope.current().tenantId());

        assertEquals("tenant-a", tenant);
        assertFalse(RequestContextScope.isBound());
    }

    @Test
    void nestedBindingRestoresTheOuterContext() {
        RequestContext outer = sample("req-outer", "tenant-a");
        RequestContext inner = sample("req-inner", "tenant-b");

        String result = RequestContextScope.callWith(outer, () -> {
            String before = RequestContextScope.current().tenantId();

            String nested = RequestContextScope.callWith(
                    inner,
                    () -> RequestContextScope.current().tenantId());

            String after = RequestContextScope.current().tenantId();
            return before + "/" + nested + "/" + after;
        });

        assertEquals("tenant-a/tenant-b/tenant-a", result);
        assertFalse(RequestContextScope.isBound());
    }

    @Test
    void bindingIsRestoredWhenTheOperationThrows() {
        RequestContext context = sample("req-error", "tenant-a");

        assertThrows(IllegalStateException.class,
                () -> RequestContextScope.callWith(context, () -> {
                    assertEquals("tenant-a",
                            RequestContextScope.current().tenantId());
                    throw new IllegalStateException("simulated failure");
                }));

        assertFalse(RequestContextScope.isBound());
    }

    @Test
    void readingAnUnboundContextFailsFast() {
        assertFalse(RequestContextScope.isBound());
        assertThrows(java.util.NoSuchElementException.class,
                RequestContextScope::current);
    }
}
```

These tests verify four important properties: the value is present inside the bound scope, nested bindings restore the outer value, exceptions do not leak bindings, and reading a required context outside a scope fails fast cleanly.

### Independent and parallel testing

Bindings are managed per thread. Tests running on different threads have independent bindings, yet you should still avoid sharing mutable contexts across tests. Never use a mock static mutable context and mutate its fields in each test; bind a fresh record per test case.

For an optional context, you can check `isBound()` or use `orElse(defaultValue)`. For required contexts such as tenant or authenticated principal, let `get()` fail or use `orElseThrow()` to catch missing setup in tests. Do not use defaults like `"anonymous"` to mask a test or request missing mandatory context.

## 9. Propagating context to asynchronous tasks

Scoped Value is not automatically inherited by every thread or every task in an executor. If submitting work to an `ExecutorService`, capture the current context and rebind inside the task body:

```java
RequestContext captured = RequestContextScope.current();

executor.execute(() ->
        RequestContextScope.runWith(captured, () -> {
            BackgroundJob.process();
        }));
```

Passing it explicitly at the task submission boundary shows readers which context transfers to background work. It also prevents a thread pool from accidentally reusing a previous request's binding.

In Structured Concurrency, child tasks created via `StructuredTaskScope` can inherit bindings captured when the scope is opened. However, Structured Concurrency remains Preview in JDK 27 under JEP 533; if used, enable the corresponding preview flag. Never infer that all asynchronous APIs or `CompletableFuture` automatically propagate Scoped Values.

If a background task can outlive the request, decide explicitly which data may live past the request. Pass only the small context snapshot needed, not an entire large request object or short-lived resources.

## 10. Design and testing checklist

- Context contains only metadata that must cross multiple layers.
- Direct business data continues to be passed via parameters or return values.
- Values that always travel together are grouped into a small record.
- The record uses immutable types or defensively copies mutable collections.
- Keys are `private static final` in the owning class; do not expose keys unnecessarily.
- The request boundary or application service is responsible for binding context.
- Use `run()` or `call()` to bound lifetime; do not manage cleanup manually.
- Do not use Scoped Value as a return-value channel or for sharing mutable state.
- For independent executors, pass context and rebind explicitly.
- Test bound, unbound, nested rebinding, and exception scenarios.
- Do not use fallbacks to mask missing mandatory context.
- Keep the number of bindings reasonable; do not rely on internal JDK cache details.

## 11. Status across Java versions

Scoped Values went through the following milestones:

| Version | JEP | Status |
| --- | --- | --- |
| Java 20 | JEP 429 | Incubator |
| Java 21 | JEP 446 | First preview |
| Java 22 | JEP 464 | Second preview |
| Java 23 | JEP 481 | Third preview |
| Java 24 | JEP 487 | Fourth preview |
| Java 25 | JEP 506 | Official, no preview required |
| Java 26–27 | — | Stable API |

Some older examples use `ScopedValue.runWhere()` or `ScopedValue.callWhere()`. Those two methods were removed in Java 24 so the API consistently uses the fluent form `ScopedValue.where(key, value).run(...)` or `.call(...)`. Java 25 also disallows `null` as a default value in `orElse()`; provide a meaningful fallback or use `orElseThrow()`.

With JDK 25 and later, the stable API can be used without `--enable-preview`. If a project still compiles at Java 23 or 24, Scoped Values in those releases remain in Preview and require enabling preview accordingly. Do not extrapolate from JDK 25's final status to assume lower source levels also have the stable API.

## References

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — design rationale and official status from Java 25 onward.
- [ScopedValue (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, per-thread binding, capability, rebinding, inheritance in StructuredTaskScope, and guidance on keeping binding counts small.
- [ScopedValue.Carrier (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — immutable carrier, combining multiple bindings via `where()`, and executing via `run()` or `call()`.
- [StructuredTaskScope (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — binding inheritance rules and Preview status of Structured Concurrency.
- [Oracle Java 25 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — confirming Scoped Values became a standard feature in Java 25.
