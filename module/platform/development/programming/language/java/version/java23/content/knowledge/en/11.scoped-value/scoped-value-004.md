# Creating Keys with `ScopedValue.newInstance()`

`ScopedValue<T>` is an API in `java.lang` for passing a value to directly or indirectly invoked methods without adding parameters to every intermediate method. To use it, we first create a **typed key** via `ScopedValue.newInstance()`, then bind the key to a value within an execution scope using `ScopedValue.where(key, value).run(...)` or `.call(...)`.

Keys are typically declared once in a `private static final` field. Each request or task binds a different value to the same key. A key is not a mutable container like `ThreadLocal`; it is the capability to access the value currently bound in the active dynamic scope.

## 1. Feature status across Java versions

Scoped Values went through the following stages:

| Version | JEP | Status |
| --- | --- | --- |
| JDK 20 | JEP 429 | Incubator API |
| JDK 21 | JEP 446 | First preview |
| JDK 22 | JEP 464 | Second preview |
| JDK 23 | JEP 481 | Third preview |
| JDK 24 | JEP 487 | Fourth preview |
| **JDK 25** | **JEP 506** | **Stable API** |

Scoped Values have been stable since **JDK 25** and continue in JDK 26 and JDK 27. On JDK 25 and later, `--enable-preview` is not required to call `ScopedValue.newInstance()`, `ScopedValue.where(...)`, `Carrier.run(...)`, or `Carrier.call(...)`.

Older preview examples may use different API calls, such as `ScopedValue.runWhere(...)` or `ScopedValue.callWhere(...)`. Those two calls are not part of the current stable API. The current API uses the fluent form on Carrier:

```java
ScopedValue.where(KEY, value).run(() -> doWork());
```

Always follow the API in the target JDK's Javadoc. Do not copy preview examples verbatim if they use methods that were removed from the API before standardization.

## 2. What does `ScopedValue.newInstance()` create?

Method declaration in the API:

```java
public static <T> ScopedValue<T> newInstance()
```

The method creates a new `ScopedValue<T>` object that is initially **unbound on every thread**. The type parameter `T` specifies the data type the key represents. This type is checked at compile time, allowing code that reads the value to avoid manual casting.

Example of creating a key for request information:

```java
record RequestContext(String requestId, String tenantId) { }

final class RequestContextKeys {
    private static final ScopedValue<RequestContext> REQUEST_CONTEXT =
        ScopedValue.newInstance();
}
```

In the declaration above:

- `ScopedValue<RequestContext>` specifies that the key is associated with a value of type `RequestContext`.
- `newInstance()` creates a new key with no value yet.
- `static` creates a key shared at class scope rather than creating a key per request.
- `final` ensures the reference variable always points to the same key.
- `private` restricts which code can access the key directly.

Java infers `T` from the type on the left-hand side. If there is no context for inference, the type can be specified explicitly:

```java
ScopedValue<RequestContext> contextKey =
    ScopedValue.<RequestContext>newInstance();
```

Each call to `newInstance()` creates a distinct key. Two keys with the same `String` type parameter are still two separate keys:

```java
private static final ScopedValue<String> USER_ID = ScopedValue.newInstance();
private static final ScopedValue<String> TENANT_ID = ScopedValue.newInstance();
```

`USER_ID` and `TENANT_ID` both hold `String` values, yet their bindings are independent. Do not call `newInstance()` on every request if invoked methods need to access the same key; create a stable key once and change only the value bound per scope.

## 3. A key is a capability

A `ScopedValue` object serves as both the key in the mapping and the capability to read the bound value. Code must have access to the key reference to call `get()` on it. Therefore, standard Java access modifiers such as `private`, package-private, `protected`, and `public` are also part of the security design.

Common declaration pattern:

```java
record RequestContext(String requestId, String tenantId) { }

final class RequestContextAccess {
    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    static RequestContext current() {
        return CURRENT.get();
    }

    static void with(RequestContext context, Runnable action) {
        ScopedValue.where(CURRENT, context).run(action);
    }
}
```

Only the class and code permitted by the class can read the key directly. If the key is exposed publicly, any code holding the reference can read the value within the corresponding scope. If controlled data sharing is needed, provide intentional accessor methods instead of exposing the key broadly.

## 4. Binding a key with `ScopedValue.where(...)`

`newInstance()` only creates the key. To associate a key with a value, use:

```java
ScopedValue.where(KEY, value).run(operation);
```

`ScopedValue.where(key, value)` creates a `ScopedValue.Carrier` containing the mapping between key and value. `run(Runnable)` executes the operation with that mapping bound for the current thread. While the operation runs, methods with access to the key can call `KEY.get()` to read the value.

Complete example:

```java
public class RequestContextDemo {

    private record RequestContext(String requestId, String tenantId) { }

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    private static void processRequest() {
        RequestContext context = CURRENT.get();
        System.out.println("Request: " + context.requestId());
        auditTenant();
    }

    private static void auditTenant() {
        // This method does not need to take RequestContext as a parameter.
        System.out.println("Tenant: " + CURRENT.get().tenantId());
    }

    public static void main(String[] args) {
        var context = new RequestContext("req-42", "acme");

        ScopedValue.where(CURRENT, context).run(RequestContextDemo::processRequest);
    }
}
```

`processRequest()` calls `auditTenant()`, yet does not need to pass `RequestContext` through every method signature. Both methods can read the same binding because they run within the dynamic scope established by `run(...)`.

## 5. Binding scopes terminate automatically

A binding exists for the duration of the operation passed to `run(...)` or `call(...)`. When the operation finishes normally or throws an exception, the binding is removed; if the key had an outer binding, the previous value is restored.

```java
// Placed inside a method of RequestContextDemo from the previous example,
// where CURRENT and RequestContext are already declared.
var outerContext = new RequestContext("req-outer", "acme");
var innerContext = new RequestContext("req-inner", "beta");

ScopedValue.where(CURRENT, outerContext).run(() -> {
    System.out.println(CURRENT.get().requestId()); // outerContext

    ScopedValue.where(CURRENT, innerContext).run(() -> {
        System.out.println(CURRENT.get().requestId()); // innerContext
    });

    System.out.println(CURRENT.get().requestId()); // outerContext is restored
});
```

Binding the same key again in a nested scope is called *rebinding*. When the inner scope ends, the outer binding automatically reappears. There is no need to manually call `remove()` or restore it by hand as with `ThreadLocal`.

The scope also closes when the operation throws an exception. `run(...)` and `call(...)` propagate the operation's exception to the caller after restoring the binding.

## 6. Reading values with `get()`, `isBound()`, and fallback methods

Once a key has been created, the current binding can be read with the following methods:

| Method | Behavior |
| --- | --- |
| `get()` | Returns the value bound on the current thread; throws `NoSuchElementException` if the key is unbound |
| `isBound()` | Returns `true` if the key currently has a binding on the current thread |
| `orElse(other)` | Returns the bound value, or `other` if unbound |
| `orElseThrow(exceptionSupplier)` | Returns the bound value, or throws the exception created by the supplier if unbound |

Example checking an optional binding:

```java
// In RequestContextDemo from the example above:
if (CURRENT.isBound()) {
    System.out.println(CURRENT.get().requestId());
} else {
    System.out.println("No request context");
}
```

If the context is required, calling `get()` directly helps catch errors when code is invoked outside a scope. If a sensible default exists, `orElse(...)` can be used:

```java
final class CorrelationContext {
    private static final ScopedValue<String> CORRELATION_ID =
        ScopedValue.newInstance();

    static String current() {
        return CORRELATION_ID.orElse("system-operation");
    }
}
```

`where(key, value)` allows binding `null`. In that case, `isBound()` still returns `true`, and `get()` returns `null`. Hence, `isBound()` distinguishes an unbound state from a bound `null` value. In application design, prefer non-null context values to avoid ambiguity between missing data and empty data.

## 7. Using `call(...)` when an operation returns a result

`run(...)` fits a `Runnable`, meaning an operation that returns no value. If a result needs to be returned, use `call(...)` on Carrier:

```java
// Placed inside a method of RequestContextDemo from the example above:
String tenant = ScopedValue.where(CURRENT,
        new RequestContext("req-42", "acme"))
    .call(() -> CURRENT.get().tenantId());
```

`call(...)` takes a `ScopedValue.CallableOp`, a functional interface for an operation that returns a result and can throw an exception. The return type is inferred from the lambda expression. The binding still exists only while the operation runs and is restored when the operation ends.

## 8. Binding multiple keys with `Carrier`

An operation may need several pieces of information, such as request context and locale. Separate keys can be created and mappings chained using `where(...)`:

```java
import java.util.Locale;

record RequestContext(String requestId, String tenantId) { }

final class ResponseRenderer {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
        ScopedValue.newInstance();
    private static final ScopedValue<Locale> CURRENT_LOCALE =
        ScopedValue.newInstance();

    static void render(RequestContext requestContext) {
        var bindings = ScopedValue.where(CURRENT_REQUEST, requestContext)
            .where(CURRENT_LOCALE, Locale.forLanguageTag("vi-VN"));

        bindings.run(ResponseRenderer::renderResponse);
    }

    private static void renderResponse() {
        System.out.println(CURRENT_REQUEST.get().tenantId());
        System.out.println(CURRENT_LOCALE.get());
    }
}
```

`ScopedValue.Carrier` is immutable and thread-safe. Calling `where(...)` on a Carrier returns a new Carrier with the additional mapping or replaces an existing key's mapping; the original Carrier is unmodified. A Carrier can be used to group bindings and then execute an operation with `run(...)` or `call(...)`.

If many related values must be passed, consider grouping them into a `record` such as `RequestContext` and binding a single key. This clarifies the context's meaning and reduces the number of active scoped values.

## 9. How do ScopedValue and ThreadLocal differ?

`ScopedValue` fits when passing a value one way from a caller to callees within an execution scope. `ThreadLocal` is better suited for thread-bound state that needs to be updated over a thread's lifetime.

| Criterion | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Assignment | Bound via `where(...).run(...)` or `.call(...)` | `set(...)` on the current thread |
| Lifetime | Bounded by dynamic scope | Can persist until `remove()` is called or the thread ends |
| Mutation from callee | Callee only reads the binding through the key | Callee can change the value using `set(...)` |
| Nesting scopes | Rebinding automatically restores the previous value | Must manually manage old values and restoration |
| Purpose | One-way, time-bounded context propagation | Per-thread mutable state |

For request context, authenticated principals, correlation IDs, or locales that must be read across multiple call layers, `ScopedValue` is typically a better choice than `ThreadLocal`. Do not convert every `ThreadLocal` to `ScopedValue` mechanically if the logic genuinely needs per-thread mutable state.

## 10. Sharing with child threads and value immutability

Bindings are defined per thread. Scoped Values support binding inheritance in concurrency constructs with clear scopes, where child threads are created and finish while the parent thread's scope remains alive. With `StructuredTaskScope`, bindings are captured when the scope is created and inherited by forked child tasks.

In JDK 27, `StructuredTaskScope` remains a separate preview API. That does not make `ScopedValue` a preview feature: `ScopedValue` has been stable since JDK 25, while using Structured Concurrency must follow that API's own preview status and corresponding JDK configuration.

When values are shared across threads, use immutable objects or ensure all mutable accesses are properly synchronized. `ScopedValue` limits the duration and scope of the reference's binding; it **does not automatically make the bound object immutable**.

## 11. Common mistakes when creating and using keys

- **Creating a key on every call:** separate `newInstance()` calls produce distinct keys. Reading code must hold the exact same key that was bound; create stable keys in `static final` fields.
- **Assuming `newInstance()` also assigns a value:** the method only creates an unbound key. Values are supplied with `ScopedValue.where(key, value)`.
- **Calling `get()` outside scope:** if the key is unbound on the current thread, `get()` throws `NoSuchElementException`. Use `isBound()`, `orElse()`, or `orElseThrow()` when handling unbound cases.
- **Exposing keys unnecessarily:** any code holding the key can read the binding. Restrict access with `private` or an appropriate visibility level.
- **Using mutable objects without synchronization:** bindings do not protect an object's contents. Prefer records and immutable objects for context.
- **Using `ScopedValue` like a mutable global variable:** values exist only within the dynamic scope; callees cannot update the binding via `set()`.
- **Using APIs from old previews:** use the current fluent syntax `ScopedValue.where(key, value).run(...)` or `.call(...)`.
- **Creating too many active keys:** Scoped Values are designed for a relatively small number of keys. Group related fields into a context record where appropriate.

## 12. Configuration and compatibility

`ScopedValue` resides in module `java.base` and package `java.lang`, so no extra dependencies or `import` statements are needed in standard Java code.

Example compilation with the stable API:

```bash
javac --release 25 -d out RequestContextDemo.java
java -cp out RequestContextDemo
```

You can use JDK 25, JDK 26, or JDK 27. Do not pass `--enable-preview` for `ScopedValue` when using these stable APIs. If combining with another preview API such as Structured Concurrency, enable preview solely for that API and use the corresponding JDK.

## 13. Workflow for designing a ScopedValue key

1. Identify the kind of context to propagate and declare a concrete type `T`.
2. Create the key once with `ScopedValue.newInstance()`; typically `private static final`.
3. Keep key visibility to the smallest scope consistent with the architecture.
4. At the start of a request or task, create the binding with `ScopedValue.where(key, value)`.
5. Choose `run(...)` for operations without a return value or `call(...)` for operations with a return value.
6. In callees, use `get()` or appropriate fallback APIs to read the context.
7. Prefer immutable values; if multiple related fields are needed, group them into a record.
8. Only use binding inheritance via StructuredTaskScope when accepting Structured Concurrency's separate preview status in the target JDK.

`ScopedValue.newInstance()` creates a typed, unbound key. When the key is kept stable, its visibility is properly restricted, and values are bound via `where(...).run(...)` or `.call(...)`, methods deep in the call chain can read context without adding extra parameters. Bindings terminate automatically with the scope, making data lifecycles clearer and easier to control.

## References

- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — `newInstance`, `get`, `isBound`, `where`, per-thread binding, rebinding, and key access.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — immutable mappings, `where`, `run`, and `call`.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — making Scoped Values a stable API in JDK 25.
- [JDK 25 Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — confirming Scoped Values as a JDK 25 library feature.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — preview status prior to API stabilization.
