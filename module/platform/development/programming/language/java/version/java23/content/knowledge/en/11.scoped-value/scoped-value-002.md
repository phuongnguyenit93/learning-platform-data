# Practical Guide to the Official `ScopedValue` API in Java 25 and Later

## Objectives

After this lesson, you will be able to:

- Create a `ScopedValue` and bind a value using `ScopedValue.where(...).run(...)` or `call(...)`.
- Read the value in methods invoked directly or indirectly within the dynamic scope.
- Use `Carrier` to bind multiple values, nest bindings, and understand how outer bindings are restored.
- Choose `get()`, `isBound()`, `orElse()`, or `orElseThrow()` according to requirements.
- Use Scoped Values with virtual threads without relying on preview mechanisms.
- Distinguish the stable API from JDK 25 onward from older examples and Structured Concurrency, which is still in preview.

## Feature status in modern Java

`ScopedValue` enables a method to pass data to methods deeper in the call chain without adding parameters to every intermediate method. Data is bound for a bounded execution window; methods invoked during that window can read the value if they have access to the corresponding `ScopedValue` object.

Scoped Values went through an incubator phase in JDK 20, four preview rounds from JDK 21 to JDK 24, and were finalized by JEP 506 in JDK 25. Starting in JDK 25, the API in `java.lang` is stable and does not require `--enable-preview`.

| Version | JEP | Status |
|---|---|---|
| JDK 20 | JEP 429 | Incubator under the name Scoped Values. |
| JDK 21 | JEP 446 | First preview. |
| JDK 22 | JEP 464 | Second preview. |
| JDK 23 | JEP 481 | Third preview. |
| JDK 24 | JEP 487 | Fourth preview; API made fluent via `Carrier`. |
| JDK 25 onward | JEP 506 | Stable API. |

Because the API changed during the preview rounds, when upgrading old code pay attention to examples that use `runWhere(...)` or `callWhere(...)`. These are methods from earlier preview releases and are not part of the current stable API. The current syntax is `ScopedValue.where(key, value).run(...)` or `.call(...)`.

## Creating a ScopedValue

`ScopedValue<T>` is a typed key. Initially, the key is not bound in any thread. The standard declaration is a `private static final` field:

```java
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();
```

`newInstance()` creates a new key. From that point on, code with access to the key can read the value whenever the key is bound in the current thread.

Keep keys narrowly scoped, usually `private static final` in the class that owns the context. A `ScopedValue` object acts as a capability: code must have access to the key to read the value. Do not expose the key publicly unless you want every part of the application to access that context.

## Binding values with `run()` and `call()`

`ScopedValue.where(key, value)` creates a `ScopedValue.Carrier` holding a mapping between the key and the value. Call `run(...)` when the operation does not return a result; call `call(...)` when the operation needs to return a result.

```java
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();

static void writeAuditLog() {
    System.out.println("Audit user: " + USER_ID.get());
}

static void handleRequest() {
    ScopedValue.where(USER_ID, "user-42")
               .run(() -> writeAuditLog());
}
```

During the execution of `run`, `writeAuditLog()` and any methods it calls can read `USER_ID`. When `run` finishes, the binding is restored to its previous state. If the key was previously unbound, it returns to the unbound state.

For operations that need to return a value, use `call`:

```java
static String currentUser() {
    return USER_ID.get();
}

static String handleRequest() {
    return ScopedValue.where(USER_ID, "user-42")
                      .call(() -> "Handled by " + currentUser());
}
```

`call` returns the result of the lambda. Both `run` and `call` restore the binding whether the operation finishes normally or throws an exception; there is no need to call `remove()` manually or write a `finally` block to clear the binding.

## Hands-on example: propagating request context across layers

In a web application, multiple layers may need to know the request ID and user ID for logging, authorization checks, or database queries. Passing these two values through every intermediate method would force many method signatures to change. Scoped Value allows binding a context object at the request entry point and reading it in deeper methods.

```java
public class RequestContextDemo {
    record RequestContext(String requestId, String userId) {}

    private static final ScopedValue<RequestContext> REQUEST_CONTEXT =
        ScopedValue.newInstance();

    static String handle(String requestId, String userId) {
        var context = new RequestContext(requestId, userId);

        return ScopedValue.where(REQUEST_CONTEXT, context)
                          .call(() -> controller());
    }

    static String controller() {
        return service();
    }

    static String service() {
        var context = REQUEST_CONTEXT.get();
        return "request=" + context.requestId()
            + ", user=" + context.userId();
    }

    public static void main(String[] args) {
        System.out.println(handle("req-100", "alice"));
        System.out.println(REQUEST_CONTEXT.isBound());
    }
}
```

Output:

```text
request=req-100, user=alice
false
```

`handle` creates the context and binds it before calling controller. Controller calls service without accepting the context as a parameter. Service reads the context through the key. After `call` finishes, `REQUEST_CONTEXT.isBound()` in `main` returns `false` because the binding exists only within the dynamic scope of the `call` invocation.

This approach fits request metadata, trace IDs, authenticated user information, or the locale of an operation. Values should be encapsulated in an immutable record or object for easier management.

## Reading values: `get`, `isBound`, `orElse`, and `orElseThrow`

The read methods serve different purposes:

| Method | Behavior |
|---|---|
| `get()` | Returns the value bound in the current thread; throws `NoSuchElementException` if the key is unbound. |
| `isBound()` | Checks whether the key is bound in the current thread. |
| `orElse(other)` | Returns the bound value or the default value if unbound. |
| `orElseThrow(supplier)` | Returns the bound value or throws an exception created by the supplier. |

Example:

```java
static String currentUserOrGuest() {
    return USER_ID.orElse("guest");
}

static String requireUser() {
    return USER_ID.orElseThrow(
        () -> new IllegalStateException("No user is bound")
    );
}
```

Choose `get()` when a binding is mandatory and a missing binding indicates a flow error. Choose `orElse()` when there is a valid default value. Choose `orElseThrow()` when you want to report a specific business error. `isBound()` is useful when a code branch genuinely needs to distinguish between having a binding and not having one.

## Binding multiple values with `Carrier`

`Carrier` groups multiple mappings before running an operation. Carrier's `where(...)` method returns a new Carrier; Carrier is immutable and thread-safe.

```java
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();
private static final ScopedValue<String> TRACE_ID =
    ScopedValue.newInstance();

static void process() {
    System.out.println(USER_ID.get());
    System.out.println(TRACE_ID.get());
}

static void handle() {
    var bindings = ScopedValue.where(USER_ID, "alice")
                              .where(TRACE_ID, "trace-2026-001");

    bindings.run(() -> process());
}
```

A Carrier does not change when `where` is called again. This makes it possible to build a set of mappings upfront and then use it with `run` or `call`. Avoid creating too many individual ScopedValues if values are normally passed together; grouping related fields into a context record is usually easier to manage.

## Nesting bindings and restoring previous values

Scoped Values support rebinding in nested dynamic scopes. When a key is already bound, inner code can bind that key to a new value for a nested call. When the nested call finishes, the outer value is restored.

```java
private static final ScopedValue<String> REGION =
    ScopedValue.newInstance();

static void showRegion() {
    System.out.println(REGION.get());
}

static void nestedExample() {
    ScopedValue.where(REGION, "apac").run(() -> {
        showRegion(); // apac

        ScopedValue.where(REGION, "eu").run(() -> {
            showRegion(); // eu
        });

        showRegion(); // apac
    });
}
```

The inner binding is only effective during the nested call. When the inner `run` finishes, the binding returns to `apac`; when the outer `run` finishes, the key returns to the unbound state. Restoration also works when the lambda throws an exception.

## Working with virtual threads

A ScopedValue binding belongs to the current thread. It works with platform threads and virtual threads; when a virtual thread executes within a dynamic scope, code on the call chain of that virtual thread itself can read the value.

Do not assume a binding is automatically propagated to every thread or every executor task. If you spawn tasks with an `ExecutorService` or standalone virtual threads, bind the context directly inside the task:

```java
record RequestContext(String requestId) {}

private static final ScopedValue<RequestContext> REQUEST =
    ScopedValue.newInstance();

static void processRequest() {
    System.out.println(REQUEST.get().requestId());
}

static void submitTask(RequestContext context) throws InterruptedException {
    Thread worker = Thread.ofVirtual().start(() ->
        ScopedValue.where(REQUEST, context).run(() -> processRequest())
    );

    worker.join();
}
```

Here, the virtual thread binds the context itself before calling `processRequest`. This is an explicit way to pass data when using standalone virtual threads.

The Java 27 Javadoc describes binding inheritance when creating child threads with `StructuredTaskScope`. However, `StructuredTaskScope` is still marked as preview in JDK 27. If a project requires using only stable APIs, do not depend on this preview mechanism; bind explicitly inside the task as in the example above. When a future JDK version finalizes Structured Concurrency, you can re-evaluate based on that version's Javadoc.

When sharing values across threads, the bound object should be immutable. `ScopedValue` makes the binding scoped and read-only through its API, but it does not automatically make the bound object immutable. A record with a field referencing an `ArrayList` can still hold a mutable list.

## Comparing ScopedValue and ThreadLocal

| Criterion | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Primary goal | One-way data passing from caller to callee within a dynamic scope. | Storing per-thread data; readable and updatable. |
| Updating binding | No `set`; bindings are created via `Carrier.run/call`. | Has `set`, `get`, `remove`. |
| Lifecycle | Automatically restored when `run/call` finishes, even on exception. | Can outlive the task if not cleaned up. |
| Scope | Per-thread and dynamic scope. | Per-thread. |
| Suitable data | Immutable context such as request metadata, identity, trace ID. | Mutable state genuinely tied to a thread when there is a clear need. |

ScopedValue is usually a better fit when you only need one-way context propagation, especially in applications using many virtual threads. ThreadLocal still has a role for mutable thread-bound state; do not replace it mechanically when code genuinely needs to update a value over a thread's lifetime.

## Design principles and common pitfalls

- **Bind at operation boundaries:** place `where(...).run/call(...)` at the entry point of a request, transaction, or task so the dynamic scope accurately reflects the business lifecycle.
- **Keep keys narrowly scoped:** use `private static final` when multiple classes in the same module need to read the context; avoid exposing keys more broadly than security requirements allow.
- **Prefer immutable objects:** records are a good choice for encapsulating related values, provided the components themselves also have appropriate immutability guarantees.
- **Do not use ScopedValue like a mutable variable:** there is no `set` or `remove`; when a nested call needs a different context, use rebinding through a new Carrier.
- **Do not read outside scope:** `get()` throws `NoSuchElementException` if unbound. Choose `orElse` or `orElseThrow` when you need to handle the unbound state.
- **Do not assume automatic propagation to executors:** rebind inside the task if it runs on another thread outside a structured inheritance mechanism.
- **Do not use old preview examples:** avoid `runWhere`/`callWhere` and verify imports and API signatures against JDK 25 or later.
- **Do not bind too many fragmented keys:** group values that normally travel together into a context record to keep call sites clear and avoid overusing ScopedValue.

## Conclusion

ScopedValue is a stable API starting in JDK 25, suited for passing immutable context down to methods within a dynamic scope without forwarding parameters through every call layer. Create keys with `newInstance`, bind with `where(...).run/call`, read with `get` or the default-checking methods, and let the runtime restore bindings when the operation ends. For standalone virtual threads, bind the context inside the task; do not rely on StructuredTaskScope if your project only accepts stable APIs, since that feature remains in preview in JDK 27. This is the practical usage aligned with modern Java.

## References

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — finalization of Scoped Values in JDK 25.
- [Java SE 27 API — `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — API contract, dynamic scope, per-thread binding, rebinding, inheritance, and read methods.
- [Java SE 27 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `where`, `run`, `call`, and Carrier immutability and thread safety.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — final preview changes in JDK 24 before the API was finalized.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — confirmation that Scoped Values were introduced as a standard feature in JDK 25.
