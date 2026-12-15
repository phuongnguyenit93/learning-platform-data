# Passing Immutable Context by Dynamic Scope and Comparing with ThreadLocal

Within a request, multiple processing layers may need the same information such as a request ID, current user, tenant, or locale. If these values are passed through every method call, many method signatures must carry extra parameters just to forward the context. `ThreadLocal` used to be the common way to avoid that, but values can outlive the request and must be cleaned up manually.

`ScopedValue` provides a way to pass contextual data by **dynamic execution scope**. The caller binds a value to a key while running a block of work; methods called directly or indirectly within that block can read the value. When the block ends, the binding is automatically restored or returns to the unbound state.

Scoped Values were standardized in Java 25 under JEP 506. On JDK 25 LTS and JDK 27, `ScopedValue` is a final API, requiring no preview flags. In Java 22, this feature was still in preview; older preview APIs are of historical significance only and are not used in the current examples of this article.

## 1. What Problem Does ScopedValue Solve?

Suppose a request passes through a controller, service, and repository. All three layers need the request ID for logging:

```text
HTTP request
    |
    v
Controller
    |
    v
OrderService
    |
    v
OrderRepository
```

If the request ID is passed as a parameter, each intermediate method must receive and forward that value, even if it does not directly use it:

```java
controller.handle(requestId);
service.createOrder(requestId);
repository.insertOrder(requestId);
```

With `ScopedValue`, the caller binds the context once. Methods within the call scope can read the key when needed:

```java
ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    controller.handle();
});
```

`controller`, `service`, and `repository` do not need to declare a `requestId` parameter just for forwarding. They access the same `REQUEST_ID` key during request processing.

## 2. Declaring and Using ScopedValue

Create a key with `ScopedValue.newInstance()`. Typically, the key is declared in a `private static final` field to restrict which components can access the data:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
```

Bind a value within a scope using `ScopedValue.where(key, value).run(...)`:

```java
ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    System.out.println(REQUEST_ID.get());
});
```

When `run` finishes, the binding `req-42` automatically expires. Calling `REQUEST_ID.get()` when the key is not bound on the current thread throws `NoSuchElementException`.

Commonly used methods:

| API | Meaning |
| --- | --- |
| `ScopedValue.newInstance()` | Creates a key initially unbound to any value |
| `ScopedValue.where(key, value)` | Creates a `Carrier` containing a binding to run within a scope |
| `Carrier.run(Runnable)` | Runs a task that does not return a result with the configured bindings |
| `Carrier.call(CallableOp)` | Runs a task that returns a result with the configured bindings |
| `get()` | Gets the value bound on the current thread; throws `NoSuchElementException` if unbound |
| `isBound()` | Checks whether the key is currently bound on the current thread |
| `orElse(other)` | Gets the value if bound; otherwise returns the default value |
| `orElseThrow(supplier)` | Gets the value or throws the exception created by the supplier |

### 2.1. Complete Example with Request Context

An immutable record can group multiple contextual values under a single key:

```java
public class ScopedValueRequestExample {
    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String userId, String tenantId) {}

    public static void main(String[] args) {
        var context = new RequestContext("req-42", "user-7", "tenant-a");

        ScopedValue.where(CONTEXT, context).run(
                ScopedValueRequestExample::handleRequest
        );
    }

    private static void handleRequest() {
        validateUser();
        createOrder();
    }

    private static void validateUser() {
        RequestContext context = CONTEXT.get();
        System.out.println("Validate user " + context.userId());
    }

    private static void createOrder() {
        RequestContext context = CONTEXT.get();
        System.out.printf("Create order for %s, request=%s, tenant=%s%n",
                context.userId(), context.requestId(), context.tenantId());
    }
}
```

Output:

```text
Validate user user-7
Create order for user-7, request=req-42, tenant=tenant-a
```

`CONTEXT` is bound only at the start of the request. Downstream methods can read the same `RequestContext` without accepting and forwarding it through every parameter.

## 3. Dynamic Scope and Automatic Binding Restoration

A binding exists for the execution duration of `run` or `call`, including methods called directly and indirectly from that operation. When the operation completes normally or throws an exception, the binding is restored to its previous state.

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void process() {
    ScopedValue.where(USER, "alice").run(() -> {
        System.out.println(USER.get()); // alice
        service();
    });

    System.out.println(USER.isBound()); // false if there was no prior binding
}

static void service() {
    repository();
}

static void repository() {
    System.out.println("Repository user=" + USER.get()); // alice
}
```

There is no need to call `remove()` in `finally`. The API's scoping mechanism restores the binding when the operation finishes, even if an exception propagates outward.

### 3.1. Nested Bindings (Rebinding)

A key can be rebound in a child scope. When the child scope ends, the previous value is restored:

```java
private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

static void nestedScopes() {
    ScopedValue.where(REQUEST_ID, "outer-request").run(() -> {
        System.out.println(REQUEST_ID.get()); // outer-request

        ScopedValue.where(REQUEST_ID, "inner-request").run(() -> {
            System.out.println(REQUEST_ID.get()); // inner-request
        });

        System.out.println(REQUEST_ID.get()); // outer-request
    });
}
```

This is useful when handling a subtask with its own context, such as calling an internal service with a secondary correlation ID. After the subtask finishes, the parent scope's request ID remains in effect.

### 3.2. Running an Operation with a Return Value Using call

If the operation needs to return a result, use `call`:

```java
public class ScopedValueCallExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static String buildResponse() {
        return "Completed request " + REQUEST_ID.get();
    }

    public static String executeRequest() {
        return ScopedValue.where(REQUEST_ID, "req-42")
                .call(ScopedValueCallExample::buildResponse);
    }

    public static void main(String[] args) {
        System.out.println(executeRequest());
    }
}
```

`call` returns the result of the operation. If the operation throws an exception, the exception is propagated to the caller and the binding is still restored.

## 4. Reading a Value When Binding Presence Is Unknown

`get()` is suitable when the program requires the context to be present. If the absence of a binding is a valid situation, use `isBound`, `orElse`, or `orElseThrow`:

```java
if (REQUEST_ID.isBound()) {
    System.out.println("Request: " + REQUEST_ID.get());
}

String requestId = REQUEST_ID.orElse("no-request");

String requiredRequestId = REQUEST_ID.orElseThrow(
        () -> new IllegalStateException("Request context is missing")
);
```

Do not use `orElse` to hide a design bug if every execution path is required to be inside a request scope. When a missing binding is an error, `get()` or `orElseThrow()` helps detect the problem early.

## 5. Binding Multiple ScopedValues with Carrier

If you need to pass a few distinct values, you can chain multiple `where` calls to build a `Carrier`:

```java
private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();
private static final ScopedValue<String> USER_ID = ScopedValue.newInstance();

static void handle() {
    ScopedValue.where(REQUEST_ID, "req-42")
            .where(USER_ID, "user-7")
            .run(() -> {
                System.out.println(REQUEST_ID.get());
                System.out.println(USER_ID.get());
            });
}
```

`Carrier` is immutable and thread-safe. Each call to `where` returns a new carrier; the previous carrier is not modified.

The API documentation recommends using only a small number of active `ScopedValue` keys. If you need to pass multiple related fields, group them into a record like `RequestContext` in the earlier section and bind the record with a single key. This also keeps the context structured and easier to validate.

## 6. Comparing ScopedValue with ThreadLocal

`ThreadLocal` stores a separate value for each thread. Code on that thread can read, change, or remove the value using `get()`, `set()`, and `remove()`. This is a useful model for mutable per-thread state, but it requires careful management when used to pass request context.

| Criterion | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Suitable purpose | Unidirectional passing of contextual data in a dynamic scope | Storing per-thread state |
| How values are attached | `where(key, value).run/call(...)` | `set(value)` |
| Changing binding inside scope | No `set` operation; can rebind in a nested scope | Can call `set` at any time |
| Lifecycle | Automatically ends or restores when the scope ends | Can live until the thread ends or `remove()` is called |
| Cleanup | Managed by scope | Developers must call `remove()` in time when the value is no longer needed |
| Reading in call chain | Methods with access to the key can call `get()` | Methods with access to the ThreadLocal variable can call `get()` |
| Sharing with child tasks | Inherited in `StructuredTaskScope` | Regular `ThreadLocal` does not propagate automatically to other threads; `InheritableThreadLocal` has its own mechanism |
| State of stored object | The binding cannot be replaced in scope, but the inner object can still be mutable | The value can be replaced or modified via `set()` and operations on the object |

### 6.1. ThreadLocal Cleanup Example

With `ThreadLocal`, request context is typically set and removed using `try/finally`:

```java
public class ThreadLocalContextExample {
    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    static void handleRequest(String requestId) {
        try {
            REQUEST_ID.set(requestId);
            service();
        } finally {
            REQUEST_ID.remove();
        }
    }

    static void service() {
        System.out.println("Request=" + REQUEST_ID.get());
    }
}
```

If a thread pool is used and `remove()` is forgotten, the thread may be reused for the next request while the old value remains. That can leak context across tasks or retain data longer than expected.

With `ScopedValue`, the same scenario is expressed with a scope:

```java
public class ScopedValueContextExample {
    private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

    static void handleRequest(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(
                ScopedValueContextExample::service);
    }

    static void service() {
        System.out.println("Request=" + REQUEST_ID.get());
    }
}
```

When `run` finishes, the binding is restored. No manual cleanup operation is needed.

### 6.2. When Should ThreadLocal Still Be Used?

Not every `ThreadLocal` needs to be replaced with `ScopedValue`. `ThreadLocal` remains appropriate when:

- A library or framework requires a `ThreadLocal` API.
- Per-thread mutable state is needed, such as a reusable buffer or unshared working object.
- The value is designed to live for the thread's lifetime rather than for a single request or dynamic call.
- `set`/`remove` operations are needed to manage state according to a component's own rules.

If using `ThreadLocal` in a thread pool, clearly define who is responsible for calling `remove()` and ensure cleanup even when exceptions occur.

## 7. ScopedValue and Multithreading

A `ScopedValue` binding is per-thread. When a thread calls `run` or `call`, the binding is active on that thread. Do not assume that a new thread created with `new Thread(...)` or a task submitted to an `ExecutorService` will automatically receive the current binding.

### 7.1. Binding Inheritance in StructuredTaskScope

`ScopedValue` supports sharing context with subtasks in `StructuredTaskScope`. When the scope is opened, it captures the current bindings; threads running subtasks created with `fork` inherit those bindings. The scope closes only after the subtasks finish, preventing bindings from being restored while child tasks are still using them.

**Version constraint:** `ScopedValue` has been a final API since Java 25, but `StructuredTaskScope` is still a preview API on JDK 27 (JEP 533). Therefore, inheritance via `StructuredTaskScope` requires enabling preview when compiling and running the application on JDK 27. Do not assume that `ScopedValue` itself is still in preview.

If a project decides to try Structured Concurrency on JDK 27, preview must be enabled for the exact release:

```bash
javac --enable-preview --release 27 -d out Main.java
java --enable-preview -cp out Main
```

The commands above illustrate the preview requirement of `StructuredTaskScope`; the `ScopedValue` part still uses the final API. Because `StructuredTaskScope` is still in preview, its signatures and behavior may change in a future Java release. Applications needing long-term compatibility can use `ScopedValue` within a single thread without depending on `StructuredTaskScope`.

### 7.2. Shared Values Must Be Safe

A binding cannot be replaced within the current scope, but that does not make the bound object immutable. For example, if an `ArrayList` is bound, methods accessing it can still modify that list.

When sharing across subtasks, use immutable objects such as records containing only immutable values, or synchronize all accesses to mutable objects. Do not use `ScopedValue` to share a mutable context and assume the API will automatically protect the data from race conditions.

## 8. Design Considerations for ScopedValue

1. **Use keys with clear access scope.** Typically declare keys in `private static final` fields; expose only read methods or wrappers to open scopes when needed.
2. **Bind values at task boundaries.** For example, bind the context when receiving a request, running a job, or processing a message.
3. **Prefer immutable objects.** A binding only fixes the key-value mapping within the scope; it does not make the object deeply immutable.
4. **Do not create too many keys.** Group related context fields into a record when multiple values need to be passed.
5. **Do not hold bindings across arbitrary asynchronous tasks.** Regular executors or threads do not automatically inherit bindings; pass context explicitly or use a verified structured scope.
6. **Distinguish final and preview APIs.** `ScopedValue` is final as of Java 25; `StructuredTaskScope` is still preview on JDK 27.
7. **Do not use APIs from older preview releases.** Current examples must use `ScopedValue.where(...).run(...)` or `.call(...)`, not old preview method names that were removed during API finalization.

## 9. Choosing ScopedValue or ThreadLocal?

| Need | Option to Consider |
| --- | --- |
| Passing request ID, user context, or tenant context down a call chain | `ScopedValue` |
| Passing immutable context into indirectly called methods | `ScopedValue` |
| Using context in subtasks of `StructuredTaskScope` | `ScopedValue`; note that `StructuredTaskScope` is preview on JDK 27 |
| Storing a mutable buffer private to each thread | `ThreadLocal` may be suitable |
| Integrating with a library that already requires `ThreadLocal` | Continue using `ThreadLocal` per the library's contract |
| Needing to pass data to an executor task without a structured scope | Pass context explicitly through the task or use an appropriate context propagation mechanism; do not assume `ScopedValue` inherits automatically |

## 10. API Status by Java Version

| Version | Scoped Values Status | Notes |
| --- | --- | --- |
| Java 21 | Preview | Initial experimental phase |
| Java 22 | Second Preview | JEP 464; do not use old preview APIs in current examples |
| Java 23–24 | Continued Preview | API refined before finalization |
| Java 25 | Final under JEP 506 | No `--enable-preview` required for `ScopedValue` |
| Java 27 | Final | JDK 27 is the latest feature release as of 2026-11-25; JDK 25 is the latest LTS |

`StructuredTaskScope` is a separate API with its own lifecycle. On JDK 27, it remains in preview under JEP 533. Combining the two APIs does not change the final status of `ScopedValue`.

## 11. References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506)
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html)
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
- [StructuredTaskScope — Java SE 27 API (Preview)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [ThreadLocal — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html)
- [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html)
