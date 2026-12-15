# The Problem of Context Propagation Across a Call Chain

In a Java application, data for a single request often needs to be used across multiple layers: the controller receiving the request, the service handling business logic, the repository accessing data, and the logging component. Data such as a request ID, current user, tenant, or tracing information may be needed in a method deep inside the call chain.

The direct approach is to add that data as a parameter to every intermediate method. This is explicit, but it can force many method signatures to carry a parameter they do not use themselves. `ThreadLocal` has historically been used to avoid passing parameters across many layers, yet it can be modified by any code with access and has a lifetime tied to the thread. For context that only needs to flow one way from the start of processing to downstream calls within a well-defined window, `ScopedValue` provides a better-suited model.

`ScopedValue` is an official API starting in Java 25 under JEP 506 and remains stable in Java 26. This feature was introduced during Project Loom's development through preview rounds from Java 21 to Java 24. This article uses the final API and avoids methods or examples that existed only in earlier preview releases.

## 1. Why does context propagation across a call chain become difficult?

Suppose a request needs a `requestId` for logging at the repository layer. With explicit parameter passing, every intermediate method must declare and forward the parameter:

```java
Response handle(RequestContext context) {
    return orderService.loadOrders(context);
}

List<Order> loadOrders(RequestContext context) {
    return orderRepository.findOrders(context);
}

List<Order> findOrders(RequestContext context) {
    logger.info("requestId={}", context.requestId());
    return queryDatabase();
}
```

This style has the advantage that dependencies are visible in method signatures. However, if multiple layers merely forward `context` without reading it, their signatures expand because of a requirement in a deeper layer. When the context grows to include `tenantId`, `traceId`, `principal`, or locale, the parameter count can keep growing.

Another option is using `ThreadLocal` to store context per thread. Downstream code can read the data without receiving parameters, but the code must manage when values are set and removed. If `remove()` is forgotten in a thread-pool environment, data from a previous request can linger on the thread and be read erroneously by the next task.

`ScopedValue` solves the case of one-way data propagation within a bounded execution scope. The entry-point method establishes the binding; directly or indirectly called methods can read the value using the same key. When the execution scope ends, the binding is automatically restored.

## 2. `ScopedValue` works like an implicit parameter

A `ScopedValue<T>` is a key with data type `T`. Keys are usually declared `static final` so that methods within the same class or permitted classes can read the context.

The following example passes `RequestContext` from the processing entry point to the repository layer without adding parameters to intermediate methods:

```java
public class RequestContextDemo {
    private record RequestContext(String requestId, String userId) { }

    private static final ScopedValue<RequestContext> REQUEST_CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        RequestContext context = new RequestContext("req-42", "user-17");
        System.out.println(handle(context));
    }

    private static String handle(RequestContext context) {
        return ScopedValue.where(REQUEST_CONTEXT, context)
                .call(RequestContextDemo::serviceLayer);
    }

    private static String serviceLayer() {
        return repositoryLayer();
    }

    private static String repositoryLayer() {
        RequestContext context = REQUEST_CONTEXT.get();
        return "request=" + context.requestId()
                + ", user=" + context.userId();
    }
}
```

Output:

```text
request=req-42, user=user-17
```

`handle()` opens a new scope with `ScopedValue.where(...).call(...)`. While `serviceLayer()` and the methods it invokes execute, `REQUEST_CONTEXT.get()` returns the bound context. `serviceLayer()` does not need to know `RequestContext` exists; only the method that actually needs the data reads the key.

`ScopedValue` can be thought of as an implicit parameter: the data follows the call chain within the dynamic scope, while methods that do not need the data do not have to change their signatures.

## 3. Core API operations

### Creating a key with `newInstance()`

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
```

A new key is initially unbound on every thread. `ScopedValue` belongs to package `java.lang`, so no import statement is required.

### Binding data with `where()`

`where(key, value)` creates a `ScopedValue.Carrier` containing a mapping between the key and the value. Then call `run()` if the operation returns no result, or `call()` if it needs to return a result:

```java
ScopedValue.where(REQUEST_ID, "req-100")
        .run(() -> processRequest());

String result = ScopedValue.where(REQUEST_ID, "req-101")
        .call(() -> loadResponse());
```

Multiple keys can be bound in the same carrier by chaining `where()` calls:

```java
private static final ScopedValue<String> CURRENT_TENANT =
        ScopedValue.newInstance();

ScopedValue.where(REQUEST_ID, "req-102")
        .where(CURRENT_TENANT, "tenant-a")
        .run(() -> processRequest());
```

`Carrier` is immutable and thread-safe. Each call to `where()` creates a new carrier with the added mapping or replaces the mapping for the corresponding key.

### Reading values with `get()`

```java
String requestId = REQUEST_ID.get();
```

`get()` returns the value bound for the current thread. If the key is unbound, the method throws `NoSuchElementException`. Therefore, call `get()` only when the execution flow guarantees a binding exists, or check beforehand with `isBound()`.

### Checking or providing a fallback value

```java
if (REQUEST_ID.isBound()) {
    log(REQUEST_ID.get());
}

String requestId = REQUEST_ID.orElse("background-task");
```

`orElse(value)` returns the bound value or the fallback value if the key is unbound. `orElseThrow(...)` allows throwing an application-specified exception when a binding is missing:

```java
String requestId = REQUEST_ID.orElseThrow(
        () -> new IllegalStateException("Missing request context"));
```

In the stable API from Java 25 onward, the fallback argument to `orElse()` must not be `null`.

## 4. Dynamic scope and nested bindings

A Scoped Value binding has a *dynamic scope*. It remains active while the operation passed to `run()` or `call()` executes, including methods invoked directly and indirectly during that time.

When the operation finishes normally or throws an exception, the binding automatically reverts to its prior state. If the key was previously unbound, it returns to the unbound state. The developer does not need to call `remove()`.

```java
private static final ScopedValue<String> CURRENT_USER =
        ScopedValue.newInstance();

static void demonstrateRebinding() {
    ScopedValue.where(CURRENT_USER, "alice").run(() -> {
        printCurrentUser(); // alice

        ScopedValue.where(CURRENT_USER, "service-account").run(() -> {
            printCurrentUser(); // service-account
        });

        printCurrentUser(); // alice
    });
}

static void printCurrentUser() {
    System.out.println(CURRENT_USER.get());
}
```

The inner binding temporarily overrides the outer binding for the nested execution. When the inner `run()` finishes, the outer value is restored. This is *rebinding*, which is useful when a layer needs to temporarily switch context for a sub-operation.

This scope is not the lexical scope of curly braces in the source code. It is determined by the runtime execution of the call starting from `run()` or `call()`. A method can read the value only if it has access to the key and executes within the corresponding binding scope.

## 5. Comparing parameter passing, `ThreadLocal`, and `ScopedValue`

| Criterion | Method parameter | `ThreadLocal` | `ScopedValue` |
| --- | --- | --- | --- |
| Access mechanism | Must be passed through method signatures | Read per current thread | Read via key within binding scope |
| Mutability | Depends on the object's type and access | Can call `set()` from any code with the key | Binding has no `set()` operation; supports rebinding in nested scopes |
| Lifetime | Follows the passed reference | Follows the thread or until `remove()` | Follows the `run()` or `call()` scope |
| End-of-use management | Follows application logic | Must be cleared manually when needed | Automatically restored when the scope ends |
| Best suited for | Direct, explicit dependencies | Mutable state bound to a thread | One-way, time-bounded context propagation |

`ThreadLocal` remains a valid Java API and is not deprecated. It can still fit mutable state specifically bound to a thread. However, for contextual data that needs to pass from caller to callee without letting downstream code alter the binding, `ScopedValue` is usually easier to control.

An important difference is lifetime. Thread pools reuse threads across many tasks; if a task sets a `ThreadLocal` value without removing it, the next task may see stale data. A Scoped Value is bound for an execution scope and automatically restored when that scope ends, reducing the risk of forgetting cleanup.

Do not replace every method parameter with a Scoped Value. If a method has a direct dependency used across only a few layers and it belongs in the API contract, passing parameters remains clearer. Scoped Value is useful when data crosses many intermediate layers that do not need to know about or process that data.

## 6. Thread boundaries and asynchronous context propagation

A Scoped Value binding is per-thread. Within one thread, methods called inside the binding scope can read the value. An independent thread or a task running on an executor does not automatically receive a binding just because it was created while the parent thread had a Scoped Value bound.

### Inheritance in Structured Concurrency

Scoped Values support propagating bindings to child tasks created with `StructuredTaskScope`. When a scope is opened, the owning thread's current bindings are captured. Threads running tasks spawned via `fork()` in the scope inherit those bindings. The scope ensures the parent thread does not leave its scope before child tasks finish.

However, distinguish the status of the two APIs: `ScopedValue` has been stable since Java 25, whereas `StructuredTaskScope` remains Preview in Java 26 under JEP 525. If a project uses `StructuredTaskScope`, it must opt into and enable the corresponding JDK preview flag. Do not describe all of Structured Concurrency as a stable API simply because Scoped Values are finalized.

When sharing a binding across multiple threads, the value itself should be an immutable object. `ScopedValue` does not make the bound object deeply immutable. If the value is a mutable object, threads can still observe mutations to that object; when mutable state must be shared, design appropriate synchronization.

### Executors and independent threads

With `ExecutorService`, `CompletableFuture`, or independently created threads, pass context explicitly or rebind inside the submitted task. Example:

```java
RequestContext captured = REQUEST_CONTEXT.get();

executor.execute(() ->
        ScopedValue.where(REQUEST_CONTEXT, captured)
                .run(() -> performBackgroundWork()));
```

The snippet reads the context in the current thread and then creates a new binding directly inside the task running on the executor. Calling `executor.execute(...)` inside a `run()` that has a Scoped Value bound does not automatically propagate the binding to the thread pool.

Do not use Scoped Value as a channel to send results back from a child task to the caller. It is suited for one-way data from a parent scope to downstream calls. Results, mutable state, and messages between tasks still require return values, queues, or appropriate synchronization mechanisms.

## 7. What data should you bind?

Scoped Value fits contextual information that stays relatively stable during an operation:

- Request ID (`requestId`) or correlation ID (`correlationId`).
- Authenticated user identity or an immutable principal.
- Tenant ID and tenant-based routing metadata.
- Tracing context or request locale.
- Metadata needed for logging, auditing, or cross-layer policies.

Design immutable context data types, such as using a `record` whose components are also immutable:

```java
record RequestContext(
        String requestId,
        String tenantId,
        String userId) { }
```

`record` prevents fields from being reassigned after construction, though it does not make mutable objects referenced inside deeply immutable. When context is shared across multiple threads, use immutable data or protect any mutable access with appropriate synchronization.

A `ScopedValue` object should also be treated as a capability or key for accessing data. Only code with access to the key can read the value. Therefore, you should typically declare the key `private static final` in a context-managing class and provide controlled accessor methods rather than exposing the key across the entire application.

Avoid binding a mutable object used as shared state, an accumulator updated from many places, or a resource whose ownership passes between threads. Those requirements need dedicated lifecycle design and synchronization.

## 8. Java version status and notes for current code

Scoped Values went through the following milestones:

| Version | JEP | Status |
| --- | --- | --- |
| Java 20 | JEP 429 | Incubator |
| Java 21 | JEP 446 | First preview |
| Java 22 | JEP 464 | Second preview |
| Java 23 | JEP 481 | Third preview |
| Java 24 | JEP 487 | Fourth preview |
| Java 25 | JEP 506 | Official, no preview required |
| Java 26 | — | Stable API |

Some examples online were written for earlier preview rounds. When using a modern JDK, keep in mind:

- Starting in Java 24, `callWhere()` and `runWhere()` were removed. Use the fluent API `ScopedValue.where(key, value).call(...)` or `.run(...)`.
- Starting in Java 25, `orElse(null)` is no longer valid. Provide a non-null fallback value or use `orElseThrow()`.
- Starting in Java 25, `--enable-preview` is not needed to use `ScopedValue`.
- If a project targets Java 23 compilation level, Scoped Values are still Third Preview and require enabling preview. You cannot merely install a newer JDK and use the finalized syntax if the project's source/release level remains 23.

Example commands when testing preview on JDK 23:

```shell
javac --enable-preview --release 23 Main.java
java --enable-preview Main
```

With JDK 25 or later, use the official API without enabling preview:

```shell
javac Main.java
java Main
```

## 9. When should you use Scoped Values?

| Situation | Recommended choice |
| --- | --- |
| A few methods need the same data and dependencies should be explicit | Explicit parameter passing |
| Contextual data needs to cross many call layers without changing intermediate signatures | `ScopedValue` |
| Per-thread mutable data with a thread-bound lifetime | Can use `ThreadLocal` with explicit lifecycle management |
| Contextual data needed by child tasks in Structured Concurrency | `ScopedValue` combined with `StructuredTaskScope`, noting StructuredTaskScope remains Preview in Java 26 |
| Tasks running on an executor or independent thread | Pass context explicitly or rebind inside the task |
| Need to share mutable state or send results between threads | Use synchronization, queues, or appropriate return types |

Scoped Values make one-way context propagation across a call chain bounded and predictable. Bind at processing boundaries, use immutable context types, keep keys within the required access scope, and read values only inside the binding scope. For direct dependencies, method parameters remain the clearest expression; for thread-bound mutable state, `ThreadLocal` still has its own place.

## References

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — finalization status of the feature in Java 25.
- [ScopedValue (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html) — binding semantics, dynamic scope, rebinding, key access, and cross-thread inheritance limits.
- [ScopedValue.Carrier (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — combining multiple bindings and executing with `run()` or `call()`.
- [Oracle Java 26 Core Libraries Guide: Structured Concurrency](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html) — task scope lifecycle and how child tasks inherit Scoped Values.
- [StructuredTaskScope (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — Preview status and binding inheritance rules when opening scopes and forking tasks.
- [JDK 26 Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html) — confirmation that Structured Concurrency remains Preview in Java 26.
- [Oracle Java 25 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — confirmation that Scoped Values became a standard library feature in Java 25.
