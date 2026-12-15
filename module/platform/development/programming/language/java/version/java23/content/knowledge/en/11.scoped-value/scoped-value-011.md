# Choosing `ScopedValue`, Explicit Parameters, or `ThreadLocal` Based on Need

All three approaches can let a method access data created elsewhere, yet they solve different problems. **Explicit parameters are the default choice when data is a direct input to a method. `ScopedValue` fits one-way propagation of contextual data across many call layers within a bounded execution scope. `ThreadLocal` remains useful for mutable state tied to each thread or for compatibility with existing APIs, provided its lifecycle is managed carefully.**

`ScopedValue` became an official API in Java 25 under JEP 506. The examples in this article use the stable API of Java 25 and later, without `--enable-preview`. Java 23 was merely one of the preview releases before the API was finalized.

## 1. Quick selection table

| Need | Recommended choice | Why |
| --- | --- | --- |
| Method needs the data to perform its core job | Explicit parameter | Dependencies are visible in the signature; easy to read, test, and reuse. |
| Many intermediate call layers need to read the same context without mutating it | `ScopedValue` | Propagates one way within a dynamic scope; automatically restores binding when the scope ends. |
| Mutable state exclusive to each thread, e.g., buffers or legacy library integration | `ThreadLocal` | Each thread has its own value and can update it with `set`. |
| Passing data between independent tasks or across executors/message queues | Parameters, task objects, or messages | Data travels explicitly with the task; does not assume the next thread shares context. |
| Request context needs to be read across many layers | `ScopedValue` | Avoids adding the same parameter to every intermediate method. |

Do not choose simply because an API looks shorter or faster. Evaluate whether the data is a direct input, who is allowed to mutate it, its lifetime, and the task's thread boundaries.

## 2. Status across Java versions

| Version | JEP | Status |
| --- | --- | --- |
| Java 20 | JEP 429 | Incubator API. |
| Java 21 | JEP 446 | First preview. |
| Java 22 | JEP 464 | Second preview. |
| Java 23 | JEP 481 | Third preview. |
| Java 24 | JEP 487 | Fourth preview. |
| Java 25 | JEP 506 | Official, no longer preview. |

For new projects, use `ScopedValue` with the official API from Java 25 onward. Do not copy preview-era examples verbatim if they use old APIs. The current API creates bindings via `ScopedValue.where(key, value).run(...)` or `.call(...)`; the old preview methods `runWhere(...)` and `callWhere(...)` are no longer part of the current API.

## 3. Explicit parameters: the default choice

If a method needs `RequestContext` to do its work, pass the context as a parameter:

```java
record RequestContext(String requestId, String tenantId) {}

static void handleRequest(RequestContext context) {
    validate(context);
    loadOrders(context);
    writeAuditLog(context);
}

static void writeAuditLog(RequestContext context) {
    System.out.println("request=" + context.requestId());
}
```

A reader looking at the signature `handleRequest(RequestContext context)` immediately sees what data the method depends on. This approach has clear advantages:

- Dependencies are visible in the API without knowing about a global-like context variable.
- Unit tests are easy to write because tests pass the needed data directly.
- Methods can be called from another thread, executor, or callback by passing the data along with the task.
- Data mutation is easy to control: each method receives only what it needs.

If only a few methods use the data, or the data is an essential part of the method contract, there is no need to introduce `ScopedValue` or `ThreadLocal`.

When several values always travel together, group them into a `record` or context class rather than adding a long list of separate parameters. This keeps dependencies explicit without making signatures overly long.

## 4. `ScopedValue`: one-way context propagation across many call layers

Suppose a request crosses multiple layers: controller calls service, service calls repository, repository calls audit. Only a few deep layers need `requestId` or `tenantId`; intermediate layers do not use them.

`ScopedValue` lets you establish a binding for an execution scope. Methods invoked directly or indirectly within that scope can read the value via the key without accepting a context parameter.

```java
import java.lang.ScopedValue;

record RequestContext(String requestId, String tenantId) {}

final class RequestContextHolder {
    private RequestContextHolder() {}

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    static void handle(RequestContext context) {
        ScopedValue.where(CURRENT, context).run(() -> processRequest());
    }

    private static void processRequest() {
        loadOrders();
        writeAuditLog();
    }

    private static void loadOrders() {
        RequestContext context = CURRENT.get();
        System.out.println("Load tenant: " + context.tenantId());
    }

    private static void writeAuditLog() {
        RequestContext context = CURRENT.get();
        System.out.println("Audit request: " + context.requestId());
    }
}
```

`CURRENT` is the key to access the value; `where(CURRENT, context)` creates a `Carrier` containing the binding; `run(...)` executes the work with that binding. When the lambda completes, the binding automatically reverts to its prior state, even if the work throws an exception.

`ScopedValue` fits when data has these properties:

- Set by the caller and read by callees.
- Lifecycle bound to a specific operation or processing branch.
- Rarely changes during the operation; ideally an immutable object.
- Needed across many call layers while most intermediate layers do not need to handle it directly.

This is an **implicit method parameter**: convenient for cross-layer context, yet the dependency does not appear in the signatures of methods reading it. Therefore, use it only when the benefit of avoiding multi-layer parameter forwarding outweighs the cost to explicitness.

## 5. `run(...)`, `call(...)`, reading bindings, and nested scopes

Use `run(...)` when the block of work returns no result:

```java
ScopedValue.where(CURRENT, context).run(() -> processRequest());
```

Use `call(...)` when a result needs to be returned:

```java
String result = ScopedValue.where(CURRENT, context)
    .call(() -> buildResponse());
```

A key can be read only when bound in the current thread. `get()` throws `NoSuchElementException` if there is no binding. If the binding is optional, check `isBound()`, or use `orElse(...)` / `orElseThrow(...)` per the application contract.

Nested bindings are supported. An inner binding takes effect only inside that nested scope; upon returning, the outer value is restored:

```java
ScopedValue.where(CURRENT, outerContext).run(() -> {
    processOuterRequest();

    ScopedValue.where(CURRENT, innerContext).run(() -> {
        processNestedRequest();
    });

    // CURRENT points back to outerContext here.
    writeOuterAuditLog();
});
```

This is an important difference from `ThreadLocal`: you do not have to manually save the old value and restore it in `finally` when creating a nested scope.

## 6. Grouping multiple values into one context

The API lets a `Carrier` hold multiple bindings:

```java
ScopedValue.where(REQUEST_ID, requestId)
    .where(TENANT_ID, tenantId)
    .where(TRACE_ID, traceId)
    .run(() -> processRequest());
```

However, the API documentation recommends keeping the number of active `ScopedValue` keys small. If values always travel together, group them into a `record` and bind a single key:

```java
record RequestContext(String requestId, String tenantId, String traceId) {}

private static final ScopedValue<RequestContext> CURRENT =
    ScopedValue.newInstance();
```

This also keeps related values aligned under one lifecycle and one data contract.

## 7. `ThreadLocal`: per-thread private state

`ThreadLocal<T>` provides an independent value for each thread. Code running in the thread can read or change the value using `get()` and `set()`:

```java
private static final ThreadLocal<String> CURRENT_REQUEST =
    new ThreadLocal<>();

static void handleRequest(String requestId) {
    CURRENT_REQUEST.set(requestId);
    try {
        processRequest();
    } finally {
        CURRENT_REQUEST.remove();
    }
}

static void writeAuditLog() {
    String requestId = CURRENT_REQUEST.get();
    System.out.println("Audit request: " + requestId);
}
```

`ThreadLocal` remains a valid Java API and is not a legacy API. It fits cases that genuinely need per-thread mutable state, such as reusable buffers or integrating libraries designed around `ThreadLocal`.

For example, `DecimalFormat` holds mutable state and is not designed for multiple threads to share a single instance. A per-thread formatter is a fitting use case:

```java
import java.text.DecimalFormat;
import java.math.BigDecimal;

private static final ThreadLocal<DecimalFormat> MONEY_FORMAT =
    ThreadLocal.withInitial(() -> new DecimalFormat("#,##0.00"));

static String formatMoney(BigDecimal amount) {
    return MONEY_FORMAT.get().format(amount);
}
```

Here, the formatter is reused by tasks running sequentially on the same worker thread. Because it does not retain data from a specific request, it can stay as a per-thread cache; if the stored value is a heavy resource or request-bound state, clean it up with `remove()` when the request ends.

However, for request context that only needs one-way propagation, `ThreadLocal` carries risks:

- The value can be mutated via `set()` by any code with access to the key.
- The binding does not end automatically when the processing method finishes. The value persists until `remove()` is called or the thread terminates.
- With thread pools, a worker thread is reused for the next request. If `remove()` is forgotten, a later request can mistakenly read the previous request's context.
- `ThreadLocal` is tied to the thread, not a logical operation. When work moves between threads, the value does not follow automatically.

Always use `try/finally` to call `remove()` where value ownership ends. If the design has nested scopes, save and restore the previous binding rather than unconditionally calling `remove()`.

## 8. `ScopedValue` and thread boundaries

`ScopedValue` bindings are per-thread. Synchronous calls on the same thread see the current binding. Sharing to child threads is supported in structured cases: when using `StructuredTaskScope`, bindings active when the scope opens are inherited by subtasks created via `fork(...)`.

There is a point to distinguish in the current JDK: `ScopedValue` has been stable since Java 25, while `StructuredTaskScope` remains a preview API in JDK 27. Therefore, do not assume all of structured concurrency is a stable API just because `ScopedValue` is finalized.

Bindings also **do not propagate automatically** across arbitrary asynchronous boundaries. Do not assume a task submitted to an `ExecutorService`, `CompletableFuture`, or an arbitrary thread will receive the caller's context. When handing work off to an independent task, pass context explicitly with the task, or establish the binding inside that task if the architecture permits.

If a `ScopedValue` value is shared across multiple threads, the object itself should be immutable; otherwise, all mutable accesses must be properly synchronized. The binding does not automatically make the bound object immutable or thread-safe.

## 9. Detailed comparison

| Criterion | Explicit parameter | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- | --- |
| Scope | Per call/method | Bounded dynamic scope | Per thread |
| Reading data | Via parameter | `get()` on key | `get()` on variable |
| Changing binding | Pass new value or return result | Cannot mutate current binding; can rebind in nested scope | `set()` at any time |
| Auto-cleanup on exit | Not applicable | Yes, even when throwing an exception | No; requires `remove()` |
| Dependency visibility | Most explicit | Implicit via key | Implicit via variable |
| Read-only context | Very suitable | Very suitable across many layers | Possible, but more mutable than needed |
| Per-thread mutable state | Not the primary purpose | Unsuitable for bindings changing continuously | Suitable |
| Across threads | Pass with the task | Supports inheritance in supported constructs | Does not propagate automatically with plain `ThreadLocal` |

## 10. Design mistakes to avoid

**Using `ScopedValue` for data needing continuous updates.** Bindings are designed to be one-way. If state must change across steps, return results, pass an object with clear ownership, or use an appropriate state mechanism.

**Using `ScopedValue` to hide all parameters.** If a method has clear business inputs, keep those inputs in its signature. Do not turn every dependency into implicit context.

**Binding too many individual keys.** Group related values into a context record when they share a lifecycle.

**Binding a mutable object and letting multiple threads mutate it.** `ScopedValue` provides neither synchronization nor object immutability.

**Forgetting `ThreadLocal.remove()` in worker pools.** Values can persist across multiple tasks on the same worker and leak context between requests.

**Using `InheritableThreadLocal` as a general context propagation mechanism.** It copies values at thread creation time, not per task submitted to a pool; pre-created worker threads may miss new contexts, while new threads may retain copies beyond the intended scope.

**Using old preview APIs for Scoped Values.** On Java 25+, use `ScopedValue.where(...).run(...)` or `.call(...)`; do not rely on preview examples using `runWhere(...)` or `callWhere(...)`.

## 11. Decision workflow

1. Identify which methods truly need the data. If it is a direct input, pass a parameter.
2. If many intermediate layers do not use the data yet deep callees need to read the same immutable context, consider `ScopedValue`.
3. If each thread needs its own mutable state area or must integrate with thread-local-based APIs, use `ThreadLocal` and manage `remove()`.
4. Define where the context starts and ends. With `ScopedValue`, place the binding at the operation boundary; with `ThreadLocal`, ensure cleanup on every execution path.
5. Identify concurrency boundaries. Pass context along with tasks when moving to an executor or independent task; rely on `ScopedValue` inheritance only within constructs supported by the API.
6. Use immutable context types and grant key access only to code that needs to read it.

## References

- [JEP 506 – Scoped Values](https://openjdk.org/jeps/506): API finalized in Java 25.
- [Java SE 27 API – `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): dynamic scope, `where`, `run`, `call`, rebinding, per-thread binding, and inheritance.
- [Java SE 27 API – `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html): grouping multiple bindings and executing `run`/`call`.
- [Java SE 27 API – `ThreadLocal`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html): per-thread values, `set`, `get`, and `remove`.
- [Java SE 27 API – `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): scoped-value binding inheritance; this API remains preview in JDK 27.
- [Oracle Java 25 – Scoped Values](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): guide to using Scoped Values in the core libraries.
- [Oracle Java 24 – Thread-Local Variables](https://docs.oracle.com/en/java/javase/24/core/thread-local-variables.html): issues around mutable state, lifetime, and thread pools when using ThreadLocal.
