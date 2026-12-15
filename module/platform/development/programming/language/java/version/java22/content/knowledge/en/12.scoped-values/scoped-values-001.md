# From JEP 464 in Java 22 to Final Scoped Values in JDK 25

`ScopedValue` is an API in `java.lang` used to pass data unidirectionally from the point where processing begins to methods called within the same execution flow. The data is bound only for a bounded execution scope; when the scope ends, the binding is automatically restored or removed. This approach fits contexts such as request IDs, current user, tenant, locale, and tracing information.

JEP 464 introduced Scoped Values into Java 22 in its second preview. After subsequent preview rounds, JEP 506 finalized the API in JDK 25. Therefore, when writing modern Java applications, use the finalized API in JDK 25 and later as the standard. The examples below use the final API and do not require enabling preview.

## 1. The Problem Scoped Values Solve

Normally, data is passed through method parameters. This approach is explicit and should be preferred when methods actually need to know that data. However, in a deep call chain, perhaps only the method at the top and a callback at the bottom need the information; intermediate methods must accept and forward the parameter even though they do not use it.

For example, an HTTP request passes through a controller, service, repository, and finally calls a logging library. The `requestId` information is useful at several points, but adding a `requestId` parameter to every intermediate method bloats method signatures and forces many layers to depend on request context details.

`ThreadLocal` is often used to solve this situation by associating data with each thread. That approach can suit state that genuinely belongs to a thread, but it has several points that require management:

- Values can persist after a task finishes if the code does not call `remove()` in time. This is especially prone to context leaks when threads are reused in a thread pool.
- Code at any location with access to the `ThreadLocal` can modify the value, even when the original intent was only to pass information from caller to callee.
- Inheriting thread-local state when creating child threads incurs data copying overhead.

Scoped Values target unidirectional, scoped, and typically immutable data sharing. The caller establishes a binding before invoking a task; methods called inside can read the binding without accepting extra parameters. When the task ends, even if an exception occurs, the binding automatically reverts to its previous state.

## 2. From JEP 464 to the Final API

Scoped Values were developed across multiple stages to finalize their design and API:

| JDK Version | JEP | Status |
| --- | --- | --- |
| JDK 22 | JEP 464 | Second preview; this is the milestone for this lesson. |
| JDK 23 | JEP 481 | Third preview. |
| JDK 24 | JEP 487 | Fourth preview. |
| JDK 25 | JEP 506 | The API is finalized and becomes a permanent feature. |

An important point when reading older documentation is distinguishing JDK 22–24 preview code from the finalized API in JDK 25. The examples in this article use only the JDK 25 API. On JDK 25 and later, `ScopedValue` is a standard API and does not require the `--enable-preview` option to use this feature on its own.

## 3. Main API Components

`ScopedValue<T>` represents a key of type `T`. A key is created with `ScopedValue.newInstance()` and is initially unbound on any thread. In practice, keys are usually declared `private static final` to restrict where they can be accessed.

| API | Role |
| --- | --- |
| `ScopedValue.newInstance()` | Creates a new Scoped Value key, initially unbound. |
| `ScopedValue.where(key, value)` | Creates a `ScopedValue.Carrier` containing a binding between the key and value. |
| `Carrier.run(Runnable)` | Runs a task that does not return a result within the binding scope. |
| `Carrier.call(ScopedValue.CallableOp)` | Runs a task that returns a result within the binding scope. |
| `ScopedValue.get()` | Reads the value currently bound for the current thread. |
| `ScopedValue.isBound()` | Checks whether the key is currently bound on the current thread. |
| `ScopedValue.orElse(value)` | Reads the value if bound; otherwise returns the default value. |
| `ScopedValue.orElseThrow(supplier)` | Reads the value if bound; otherwise throws the exception created by the supplier. |

`where` returns a `Carrier` rather than directly executing a task. `Carrier` is an immutable and thread-safe mapping. You can chain `where` calls on a carrier to add bindings before running a task. The `run` and `call` methods define the boundaries of the dynamic scope.

### Example: Passing Request Context Across a Call Chain

The following example uses an immutable `record` to group request-related information into a single value:

```java
public final class RequestExample {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String userId) {}

    public static void main(String[] args) {
        var context = new RequestContext("req-42", "user-17");

        ScopedValue.where(CURRENT_REQUEST, context)
                .run(RequestExample::handleRequest);
    }

    private static void handleRequest() {
        loadOrder();
    }

    private static void loadOrder() {
        RequestContext context = CURRENT_REQUEST.get();
        System.out.printf("request=%s, user=%s%n",
                context.requestId(), context.userId());
    }
}
```

`main` binds `CURRENT_REQUEST` to the context and calls `handleRequest`. `handleRequest` does not need to accept or forward the context, yet `loadOrder` still reads the value via `CURRENT_REQUEST.get()`. The key is declared `private`, so only code within the appropriate access scope can read it.

`ScopedValue` belongs to the `java.lang` package, so no separate `import` statement is needed. The example can be compiled and run with JDK 25 or later.

### Multiple Bindings in the Same Scope

When you need to pass a few independent values, you can chain multiple `where` calls:

```java
public final class MultiBindingExample {
    private static final ScopedValue<String> USER_ID = ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(USER_ID, "user-17")
                .where(REQUEST_ID, "req-42")
                .run(MultiBindingExample::handleRequest);
    }

    private static void handleRequest() {
        System.out.printf("user=%s, request=%s%n", USER_ID.get(), REQUEST_ID.get());
    }
}
```

Inside `handleRequest` and methods called within it, both keys can be read with `get()`. Each `where` call creates a new carrier with the added mapping; the previous carrier is not modified.

If a context has multiple related fields, group them into an immutable data type such as `record RequestContext` and bind a single Scoped Value. This keeps the code readable and aligns with the internal caching design of Scoped Values, which is optimized for a relatively small number of keys.

## 4. Dynamic Scope and Nested Bindings

A binding exists for the duration of the task executed by `run` or `call`. When the task finishes normally or throws an exception, the binding is removed; if the key already had a binding in an outer scope, the previous value is restored.

Binding the same key again in a nested scope is called *rebinding*:

```java
public final class RebindingExample {
    private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-A").run(() -> {
            printTenant(); // tenant-A

            ScopedValue.where(TENANT, "tenant-B")
                    .run(() -> printTenant()); // tenant-B

            printTenant(); // tenant-A is restored
        });
    }

    private static void printTenant() {
        System.out.println(TENANT.get());
    }
}
```

The inner scope temporarily sees `tenant-B`. When that scope ends, the outer scope continues to see `tenant-A`. There is no need to manually save the old value or call a cleanup operation.

If `get()` is called when the key is not bound on the current thread, Java throws `NoSuchElementException`. When the absence of a binding is a valid state, check `isBound()` or use `orElse()`; if the binding is required to exist, `get()` helps detect errors early.

`call` is used when a task needs to return a result:

```java
public final class CallExample {
    private static final ScopedValue<String> USER_ID = ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        String greeting = ScopedValue.where(USER_ID, "user-17")
                .call(() -> "Hello, " + USER_ID.get());
        System.out.println(greeting);
    }
}
```

`call` returns the result of the task and still restores the binding when the task completes. The functional interface `ScopedValue.CallableOp` allows the task to throw an exception; the exception is propagated back to the caller.

## 5. Scoped Values and Multithreading

A Scoped Value binding is per-thread. Two threads can share the same key while seeing values bound separately on each thread.

Scoped Values also support sharing context in structured concurrency. When a `StructuredTaskScope` is created inside a Scoped Value scope, the bindings at the time the scope is created are captured and inherited by child threads launched with `fork`. Child threads can read the same context without passing each value as a parameter.

There is a version distinction to keep in mind: in JDK 25, Scoped Values are already a final API, while Structured Concurrency is still a preview feature under JEP 505. Therefore, using `ScopedValue` alone does not require enabling preview; code using `StructuredTaskScope` is still subject to the preview requirement of Structured Concurrency in JDK 25. Do not assume that bindings automatically propagate to every arbitrarily created thread or every task submitted to an executor.

Binding a value does not make the bound object immutable. If the value is shared across multiple threads, use an immutable object or guard every access with appropriate synchronization. A `record` with immutable components is a convenient choice for common contexts.

## 6. Comparing ScopedValue with ThreadLocal

| Aspect | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Lifecycle | Tied to the `run`/`call` execution scope; automatically restored on scope exit. | Tied to the thread; requires lifecycle management and typically calling `remove()` when using thread pools. |
| Data flow direction | Suited for unidirectional passing from caller to callee. | Can be read and modified from any location with access. |
| Changing the binding | Set via `where`; nested scopes can rebind and automatically restore. | Can be changed with `set()` and cleared with `remove()`. |
| Sharing with child threads | Supported in clearly scoped constructs such as `StructuredTaskScope`. | Regular `ThreadLocal` does not inherit automatically; `InheritableThreadLocal` has its own mechanism. |
| Suitable use cases | Immutable context that only needs to be passed down deep call chains. | State that truly belongs to a thread and needs to change throughout the thread's lifetime. |

Scoped Values are not a replacement for every `ThreadLocal`. Choose based on purpose: if you need to pass context unidirectionally within a clearly bounded task, prefer Scoped Values; if you need mutable state tied to a thread, `ThreadLocal` can still be appropriate when its lifecycle is managed carefully.

## 7. Principles for Use in Modern Applications

1. **Bind at processing boundaries.** Establish the context when starting to handle a request or task, then let inner methods read it when needed.
2. **Keep key visibility narrow.** Declare keys `private static final` when possible. A `ScopedValue` object acts like a capability: only code with a reference to the key can read its binding.
3. **Prefer immutable values.** Scoped Values limit the lifetime of the binding, but do not prevent the bound object from being mutated.
4. **Group context sensibly.** If multiple fields always travel together, create a `record` or equivalent immutable data type and bind one key instead of creating too many separate keys.
5. **Do not read outside the scope.** Use `get()` when the binding is mandatory; use `isBound()` or `orElse()` when the program accepts an unbound state.
6. **Check boundaries for error handling and concurrency.** Ensure tasks always go through `run`/`call`; if sharing context across child threads, rely only on supported inheritance mechanisms and keep data safe under concurrent access.

Scoped Values are especially useful for request IDs, security principals, tenant IDs, locales, and tracing data. They reduce parameter forwarding across intermediate layers while making the start and end of a context explicit in the source code.

## References

- [JEP 464: Scoped Values (Second Preview)](https://openjdk.org/jeps/464) — feature status in JDK 22.
- [JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481) — preview round in JDK 23.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — preview round in JDK 24.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — feature finalization in JDK 25.
- [ScopedValue, Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — API and binding semantics.
- [ScopedValue.Carrier, Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `where`, `run`, and `call`.
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505) — preview status of Structured Concurrency in JDK 25.
