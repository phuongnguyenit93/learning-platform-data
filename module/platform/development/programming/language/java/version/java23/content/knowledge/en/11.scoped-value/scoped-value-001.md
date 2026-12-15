# Scoped Values (`ScopedValue`) in Java

`ScopedValue` is an API in `java.lang` used to pass a value from a caller to methods invoked deep down the call chain without adding parameters to every intermediate method signature. The value exists only within a well-defined execution scope, can be read within that scope, and automatically reverts to an unbound state when the scope ends.

This API is well suited for contextual data that is typically read-only within a request or a task, such as a request ID, tenant, authenticated user, locale, or tracing information. It is especially useful when an application uses many virtual threads and needs to propagate context with a clear lifecycle.

## Feature status and recommended version

Scoped Values went through several preview rounds before becoming a finalized API:

| Version | JEP | Status |
|---|---|---|
| Java 23 | JEP 481 | Third preview |
| Java 24 | JEP 487 | Fourth preview |
| Java 25 | JEP 506 | Finalized, no longer preview |
| Java 26 and Java 27 | — | Stable API inherited from Java 25 |

In Java 23, Scoped Values are still in preview, so experimental code must enable preview features. Starting in Java 25, `ScopedValue` is an official API in module `java.base`, package `java.lang`; programs using this API alone do not need `--enable-preview`. Therefore, the examples in this article use the stable API finalized in Java 25 and continuing in JDK 27.

One point to keep separate is `StructuredTaskScope`: this is the Structured Concurrency API and remains a preview feature in JDK 27. The section below on binding inheritance to child tasks notes this limitation explicitly. Preview does not need to be enabled when using `ScopedValue` within the same thread.

## Why is ScopedValue needed?

Suppose a request flows through a controller, service, repository, and some utility classes. Many methods in the middle do not need to know `requestId` or `tenantId`, yet a method deep down the stack needs those values for logging or enforcing data policies.

There are two common approaches:

- Passing parameters through every method. This is transparent and remains a good choice when data is a direct input to the methods, but the signatures of many methods can bloat just to forward context.
- Using `ThreadLocal`. This allows deep methods to read data bound to the current thread, but any code with access to the variable can mutate it. Its lifecycle also depends on calling `remove()` at the right time; with thread pools, stale data can remain on the thread and affect subsequent tasks.

`ScopedValue` offers an alternative whose lifecycle is bound to an operation. Calling code establishes the binding at the start of processing; methods invoked within that scope can read the value; when the operation finishes, the binding is automatically restored. The API does not provide a `set()` operation for a downstream method to arbitrarily change the caller's binding.

## Execution model

A `ScopedValue<T>` is a typed key. Code declares the key, typically as a `private static final` field, and then binds the key to a value within a `run()` or `call()` operation. Methods invoked directly or indirectly within that operation can read the value using `get()` if they have access to the key.

Bindings have the following characteristics:

1. **Per current thread:** each thread has its own bindings. Two threads can use the same key while reading two different values.
2. **Dynamically scoped:** the binding exists for the duration of the operation passed to `run()` or `call()`, including nested calls on that thread.
3. **Self-restoring:** when the operation finishes normally or throws an exception, the binding is removed or reverted to the previous binding.
4. **Nestable bindings:** an inner scope can rebind the same key. When the inner scope finishes, the outer scope's value is restored.
5. **Read-only from the receiver's side:** `ScopedValue` has no `set()`. Receiving code can read the data but cannot change the current binding through this API.

`ScopedValue` is a key for accessing data, so access to the key object itself is also access to the bound value. Limit the visibility of keys according to need, rather than exposing every key to the entire application.

## Core API

| API | Meaning |
|---|---|
| `ScopedValue.newInstance()` | Creates a new key, initially unbound in all threads. |
| `ScopedValue.where(key, value)` | Creates a `Carrier` containing a key–value mapping. |
| `Carrier.where(key, value)` | Creates a new `Carrier` from an existing mapping and adds or replaces the mapping for that key. |
| `Carrier.run(Runnable)` | Runs an operation without a return value with the bindings in the `Carrier`. |
| `Carrier.call(CallableOp)` | Runs an operation with a return value with the bindings in the `Carrier`. |
| `get()` | Reads the bound value on the current thread; throws `NoSuchElementException` if unbound. |
| `isBound()` | Checks whether the key is currently bound on the current thread. |
| `orElse(other)` | Returns the bound value or the default value when unbound. |
| `orElseThrow(supplier)` | Returns the bound value or throws an exception created by the supplier. |

`Carrier` is immutable and safe to share across threads. Each call to `where()` on a `Carrier` creates a new `Carrier`; it does not modify the old object. Bindings only take effect when `run()` or `call()` is invoked.

Starting in Java 25, `orElse(null)` is no longer valid. Use a non-null default value, check `isBound()`, or use `orElseThrow()` if the context is required. `get()` also does not return `null` to indicate an unbound state; the unbound case is signaled by `NoSuchElementException`.

## Example: propagating request context across layers

The example below binds a context object at the start of request processing. The `loadOrders()` method does not take `RequestContext` as a parameter, yet it can still read the request ID and tenant because it runs within the same binding scope.

```java
public final class RequestContextDemo {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private record RequestContext(
            String requestId,
            String tenantId,
            String userId) {}

    private RequestContextDemo() {}

    public static void main(String[] args) {
        var context = new RequestContext("req-2048", "tenant-acme", "user-17");

        ScopedValue.where(CURRENT, context).run(RequestContextDemo::handleRequest);

        // The binding has ended after run() returns.
        System.out.println("Context still bound: " + CURRENT.isBound());
    }

    private static void handleRequest() {
        RequestContext context = CURRENT.get();
        System.out.printf("Handling request %s for tenant %s%n",
                context.requestId(), context.tenantId());

        loadOrders();
    }

    private static void loadOrders() {
        RequestContext context = CURRENT.get();
        System.out.printf("Reading orders for user %s, request %s%n",
                context.userId(), context.requestId());
    }
}
```

Sample output:

```text
Handling request req-2048 for tenant tenant-acme
Reading orders for user user-17, request req-2048
Context still bound: false
```

This example shows that `ScopedValue` fits context that spans across a call chain. The value is set once at the request boundary, and components that need it can read it directly. There is no need to add parameters solely to forward context through intermediate layers.

### When the operation needs to return a result

If the operation needs to return a value, use `call()`:

```java
String summary = ScopedValue.where(CURRENT, context)
        .call(() -> buildSummary());
```

`call()` returns the result of the lambda and still restores the binding when the lambda completes, even if the lambda throws an exception. `run()` fits operations that do not return a value; `call()` fits operations that produce a result.

### Binding multiple values

Multiple mappings can be accumulated in the same `Carrier`:

```java
ScopedValue.where(REQUEST_ID, requestId)
        .where(TENANT_ID, tenantId)
        .run(() -> processRequest());
```

However, avoid creating too many individual ScopedValue keys. The API's per-thread lookup cache is designed for a relatively small number of keys. If several fields together form a context, group them into an immutable `record` and bind a single `ScopedValue<Context>`, as in the request example above.

## Nested scopes and rebinding

An inner scope can temporarily replace the value of an outer scope. This is *rebinding*:

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

ScopedValue.where(USER, "alice").run(() -> {
    System.out.println(USER.get()); // alice

    ScopedValue.where(USER, "service-account").run(() -> {
        System.out.println(USER.get()); // service-account
    });

    System.out.println(USER.get()); // alice
});
```

The value `service-account` is only in effect within the inner scope. When the inner `run()` finishes, the outer scope's `alice` binding is restored. This mechanism is useful when a portion of work needs to run under a temporary context without altering the enclosing request's context.

## Using ScopedValue with multiple threads

By default, a binding applies only to the current thread. Creating a new thread with `new Thread(...)`, `Thread.ofVirtual().start(...)`, submitting a task to an `ExecutorService`, or using any arbitrary executor does not automatically make the binding available in the new execution thread. `ScopedValue` should not be viewed as an automatic context propagation mechanism for all asynchronous tasks.

Bindings can be inherited in a structured model through `StructuredTaskScope`: a scope opened while bindings are active captures those bindings; tasks created with `fork()` inside the scope can read the captured values. The scope guarantees that child tasks finish before the parent task's scope is closed, preventing bindings from ending prematurely while child tasks are still running.

The illustrative example below uses `StructuredTaskScope`:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void loadInParallel(String requestId) throws Exception {
    ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            scope.fork(() -> loadCustomer());
            scope.fork(() -> loadOrders());
            scope.join();
            return null;
        }
    });
}
```

In `loadCustomer()` and `loadOrders()`, code can call `REQUEST_ID.get()` to read the same request ID. This applies to child tasks forked in the scope that was opened under that binding. A thread created independently elsewhere does not receive this binding.

**Version note:** `StructuredTaskScope` is still in preview in JDK 27 (JEP 533). To try the example above with JDK 27, preview must be enabled at both compile and run time:

```bash
javac --release 27 --enable-preview Example.java
java --enable-preview Example
```

The `ScopedValue` part in the example is a stable API; the preview flag is only required because of `StructuredTaskScope`. If your project does not adopt preview features yet, pass the necessary data via parameters or use a context propagation mechanism supported by the framework for the executor in use.

When a value is shared across multiple threads, the bound object should be immutable. If the object can be mutated concurrently, all accesses must be properly synchronized. `ScopedValue` gives the binding a well-defined scope; it does not automatically make a mutable object thread-safe.

## ScopedValue vs. ThreadLocal

| Criterion | `ScopedValue` | `ThreadLocal` / `InheritableThreadLocal` |
|---|---|---|
| Intended purpose | One-way sharing of contextual data to downstream calls | Storing mutable, per-thread state |
| Updating the value | Bound via `where(...).run()` or `where(...).call()`; no `set()` | `set()` can be called multiple times |
| Lifecycle | Tied to the operation's scope and automatically restored when it finishes | Persists until `remove()` is called or the thread terminates |
| Read scope | Calls on the same thread within the dynamic scope; `StructuredTaskScope` tasks have specific inheritance rules | Each thread has its own copy; `InheritableThreadLocal` can pass values when creating child threads |
| Shared data | Should use immutable data or synchronize if shared across threads | Can hold per-thread mutable state |
| Suitable examples | Request ID, tenant, principal, tracing context, locale | Per-thread mutable buffers or legacy libraries requiring thread-bound state |

Not every `ThreadLocal` needs to be replaced. If the goal is to store mutable state that genuinely belongs exclusively to a thread, `ThreadLocal` still has its place. If the goal is to pass a read-only value tied to the lifecycle of an operation, `ScopedValue` is usually a better fit and reduces the risk of forgetting to clean up state after a request.

## Best practices to follow

1. **Declare keys with narrow visibility.** Typically use `private static final ScopedValue<Context>`. Only widen access when other components genuinely need to read the context.
2. **Bind at business boundaries.** For example, bind the request context at the start of a request, transaction metadata at the start of a transaction operation, or tracing context where a span begins.
3. **Prefer immutable values.** Use a `record` or read-only object for request context. If shared across threads, the data must be immutable or synchronized.
4. **Use `get()` for required context.** When a missing binding is a programming error or a processing flow bug, let `get()` throw `NoSuchElementException` or use `orElseThrow()` with a domain-specific exception.
5. **Use fallbacks intentionally.** `orElse()` is meant for genuinely optional context. Fallbacks can mask the fact that a new task failed to receive a binding, so avoid using them for required data.
6. **Group related data.** Instead of creating dozens of keys, group request metadata into a single context object and bind one key.
7. **Keep parameters explicit when appropriate.** If only one or two methods need the data, parameters are usually easier to understand and test than an implicit dependency.
8. **Check thread boundaries.** When transitioning from sequential processing to an executor, callback, or asynchronous task, explicitly determine whether context is passed by parameter, a framework mechanism, or `StructuredTaskScope`.
9. **Measure performance for your application.** The API is designed for efficient lookup and binding inheritance in structured tasks; that does not replace benchmarking on real workloads.

## When to choose each approach?

| Situation | Recommended option |
|---|---|
| Data is a direct input to a method | Method parameter |
| Read-only context needed across many layers in the same request or task | `ScopedValue` |
| Context needs to be shared with structured child tasks | `ScopedValue` combined with `StructuredTaskScope` (currently still preview in JDK 27) |
| Mutable state exclusive to one thread or a library requiring `ThreadLocal` | `ThreadLocal`, with careful lifecycle management |
| Tasks running on an executor or independent thread without a suitable inheritance mechanism | Pass context explicitly or use your framework's context propagation mechanism |

## Compiling and running

For programs using only `ScopedValue`, set the minimum compatibility level to Java 25 or higher. For example, using JDK 27 to compile for Java 25:

```bash
javac --release 25 RequestContextDemo.java
java RequestContextDemo
```

`--enable-preview` is not needed for `ScopedValue`. Only enable preview when the program simultaneously uses a preview API such as `StructuredTaskScope` in JDK 27.

## References

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — decision finalizing the feature in Java 25.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — API, binding lifecycle, rebinding, and performance notes.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — how to accumulate bindings and execute `run()` / `call()`.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — status of JDK 27 features.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — rules for ScopedValue binding inheritance in child tasks; the API remains preview.
