# Creating `ScopedValue` Keys and Defining Key Access Rights in Applications

`ScopedValue` is a mechanism for passing data by execution scope (*dynamic scope*) in Java. A caller can bind a value to a `ScopedValue` key, run an operation within that scope, and methods called directly or indirectly can read the value via the same key. When the operation finishes, the binding is automatically restored or returns to the unbound state.

Scoped Values appeared as an incubator feature in JDK 20, in preview from JDK 21 to JDK 24, and became a final API in JDK 25 via JEP 506. As of 2026-11-25, JDK 27 is the latest feature release and JDK 25 is the latest LTS; `ScopedValue` is stable in both. This article uses only the final syntax: creating keys with `ScopedValue.newInstance()`, binding with `ScopedValue.where(...)`, and executing via `Carrier.run(...)` or `Carrier.call(...)`.

## 1. What Is ScopedValue Used For?

Within a request, multiple classes may need the same contextual information such as request ID, tenant, current user, or locale. If these values are passed via parameters, every intermediate method must accept and forward the parameter even though it does not use the data itself.

`ScopedValue` enables passing data along a call chain without adding parameters to every method:

```text
Request handler
      |
      | bind REQUEST_CONTEXT = context
      v
OrderService
      |
      v
PricingService
      |
      v
AuditService  ---> read REQUEST_CONTEXT.get()
      |
      v
End of scope ---> binding is automatically restored
```

Only code with a reference to the key object can read the value. Intermediate methods that do not need to know about the key can still call downstream methods that use that context.

`ScopedValue` is suited for data passed unidirectionally from caller to callee, typically immutable contextual data. It is not a storage area for methods to arbitrarily mutate values for one another.

## 2. Creating a ScopedValue Key

Create a key using the static method `ScopedValue.newInstance()`:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
```

Key elements:

- `ScopedValue<String>` declares the type of data bound to the key. The compiler checks the type when binding and reading.
- `newInstance()` creates a new key, initially unbound on all threads.
- `static final` keeps a stable key object for methods in the class to share.
- An uppercase constant name indicates that this is a shared context key, not a specific request value.

Usually, create the key once in a `static final` field of the context-managing class. Do not create a new key for each request: if the caller and callee hold two different key objects, they do not access the same binding.

A key can be bound multiple times across different executions. The key object stays the same; the value and duration of the binding are determined by each execution scope.

## 3. Binding a Key and Executing Within a Scope

The final API uses `ScopedValue.where(key, value)` to create a `ScopedValue.Carrier`. A Carrier represents one or more key-value pairs. Once configured, call `run(...)` or `call(...)` to execute an operation with those bindings.

### 3.1. Using `run()` When No Return Value Is Needed

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void handleRequest() {
    ScopedValue.where(REQUEST_ID, "req-42")
            .run(() -> processOrder());
}

static void processOrder() {
    System.out.println("Request: " + REQUEST_ID.get());
}
```

While `processOrder()` and the methods it calls are running, `REQUEST_ID.get()` returns `"req-42"`. When the lambda passed to `run()` completes, the binding is removed from the current scope.

If the lambda throws an exception, the binding is still restored. Therefore, there is no need to write `try/finally` to clear the value manually as with `ThreadLocal`.

### 3.2. Using `call()` When a Result Is Needed

`Carrier.call(...)` executes an operation that returns a result:

```java
private static final ScopedValue<String> TENANT_ID =
        ScopedValue.newInstance();

static Invoice createInvoice(String tenantId) throws IOException {
    return ScopedValue.where(TENANT_ID, tenantId)
            .call(() -> invoiceService.create());
}

static final class InvoiceService {
    Invoice create() throws IOException {
        String tenant = TENANT_ID.get();
        return invoiceRepository.insertForTenant(tenant);
    }
}
```

`call()` returns the `Invoice` produced by the executed operation. If the operation throws `IOException`, the exception propagates back to the caller and the binding still ends with the proper scope.

In the example, `invoiceService` and `invoiceRepository` are dependencies initialized by the application; the main point is that `InvoiceService.create()` reads `TENANT_ID` deep in the call chain.

### 3.3. Combining Multiple Keys

A Carrier can accumulate multiple mappings before running:

```java
private static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();

private static final ScopedValue<Locale> LOCALE =
        ScopedValue.newInstance();

static void handle(RequestContext context, Locale locale) {
    ScopedValue.where(REQUEST, context)
            .where(LOCALE, locale)
            .run(() -> renderResponse());
}
```

Inside `renderResponse()` or the methods it calls, both values can be read using `REQUEST.get()` and `LOCALE.get()`.

`Carrier` is immutable and thread-safe. Each call to `.where(...)` returns a new Carrier with the mapping added or replaced; the previous Carrier is not modified. Bindings only take effect when `run()` or `call()` is called, not at the moment the Carrier is created.

## 4. Reading Values and Handling the Unbound Case

A key can be bound or unbound on the current thread. Choose the reading method based on application requirements:

| Method | Behavior |
| --- | --- |
| `get()` | Returns the value if bound; throws `NoSuchElementException` if unbound. |
| `isBound()` | Returns `true` if the key is currently bound on the current thread. |
| `orElse(other)` | Returns the bound value or the default value `other`. |
| `orElseThrow(supplier)` | Returns the bound value or throws the exception created by the supplier. |

Example:

```java
static String currentRequestId() {
    return REQUEST_ID.orElse("background-task");
}

static RequestContext requireRequestContext() {
    return REQUEST.orElseThrow(
            () -> new IllegalStateException("Request context is missing")
    );
}
```

If the context is mandatory, use `get()` or `orElseThrow()` to catch invalid calls outside the scope. If the context is genuinely optional, use `isBound()` or `orElse(...)` with a meaningful default value.

Do not use `get()` as if the key always has a value. A method might be called from a request handler or from a background job; if the background job does not create a binding, `get()` will throw `NoSuchElementException`.

## 5. Defining Key Access Rights in Applications

A `ScopedValue` object is both a binding identifier key and an access right (*capability*) to the value. Code that holds a reference to the key can read the bound value and can create a nested scope to rebind that key. Therefore, the visibility scope of the key object is a security and architectural decision.

### 5.1. Keeping Keys in `private static final` Fields

Example of a class managing request context:

```java
import java.lang.ScopedValue;
import java.util.Objects;

public final class RequestScope {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestScope() { }

    public static RequestContext current() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException("No request context is bound")
        );
    }

    static <R, X extends Throwable> R callWith(
            RequestContext context,
            ScopedValue.CallableOp<? extends R, X> action
    ) throws X {
        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");

        return ScopedValue.where(CURRENT, context).call(action);
    }
}
```

`CURRENT` is `private`, so other classes cannot obtain the key directly. Components that need to read simply call `RequestScope.current()`. The `callWith(...)` method has package access, restricting where bindings can be established within the same package. Applications can place this method at a request boundary or in a controlled internal module.

`RequestContext` should be an immutable data type, such as a record:

```java
import java.util.Objects;

public record RequestContext(String requestId, String tenantId) {
    public RequestContext {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(tenantId, "tenantId");
    }
}
```

A component in the same package can use the `callWith(...)` boundary to run an operation within the request context:

```java
Receipt receipt = RequestScope.callWith(
        new RequestContext("req-42", "tenant-7"),
        () -> orderService.createReceipt()
);
```

`orderService` and the services it calls can read `RequestScope.current()` without having to pass `RequestContext` through every parameter layer.

If binding from another package is needed, provide a narrow public method with input validation and appropriate permission checks. Do not expose the key object publicly just to allow other components to read the value.

### 5.2. Exposing Only the Necessary Data

A service that only needs the tenant ID can call an accessor returning the tenant ID instead of receiving the entire key or the full scope-managing object:

```java
import java.util.Objects;

public final class TenantContext {
    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();

    private TenantContext() { }

    public static String currentTenantId() {
        return TENANT_ID.orElseThrow(
                () -> new IllegalStateException("Tenant is not bound")
        );
    }

    static void runForTenant(String tenantId, Runnable action) {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(action, "action");
        ScopedValue.where(TENANT_ID, tenantId).run(action);
    }
}
```

Code using `TenantContext.currentTenantId()` can read the current tenant within a valid scope. Only code permitted to call `runForTenant(...)` can establish the binding through the class API.

### 5.3. Do Not Return Keys via Public Getters

Avoid designs like:

```java
public static ScopedValue<RequestContext> currentKey() {
    return CURRENT;
}
```

Returning the key to every caller shares the capability. Any caller can read the binding and create nested bindings with `ScopedValue.where(CURRENT, anotherContext)`. If the goal is only to allow reading part of the data, return that data through a dedicated accessor.

### 5.4. Using Visibility and Module Boundaries Intentionally

Some common choices:

| Key Scope | When Appropriate |
| --- | --- |
| `private static final` | The key belongs internally to one class; the safe default choice. |
| Package-private via a manager class | Multiple trusted classes in the same package need to coordinate. |
| Public accessor returning data | External components need to read the value without holding the key. |
| Public binding boundary with checks | Another module needs to initialize a scope; the boundary must validate data and binding permissions. |

When using Java modules, export only packages containing the required API. Keeping internal packages that hold keys and binding logic unexported limits which components can access the capability. Visibility does not replace user authentication or business permission checks; it only restricts which code can access the key object and binding API.

## 6. Rebinding in Nested Scopes

A key that is already bound can be rebound in a nested dynamic scope. When the inner scope ends, the old value is automatically restored.

```java
private static final ScopedValue<String> USER =
        ScopedValue.newInstance();

static void demonstrateRebinding() {
    ScopedValue.where(USER, "alice").run(() -> {
        System.out.println(USER.get()); // alice

        ScopedValue.where(USER, "admin-service").run(() -> {
            System.out.println(USER.get()); // admin-service
        });

        System.out.println(USER.get()); // alice
    });

    System.out.println(USER.isBound()); // false
}
```

The `"admin-service"` binding is active only inside the nested lambda. After that lambda finishes, the outer `"alice"` binding is visible again. After the outer lambda finishes, the key returns to the unbound state on that thread.

Rebinding is useful when an operation needs to temporarily change context, such as running a step under a different authenticated tenant or principal. Use it only at intentional boundaries; avoid changing context arbitrarily deep inside services, as that makes access control flows hard to trace.

## 7. Per-Thread Bindings and Sharing Across Child Tasks

A `ScopedValue` binding is tied to the thread executing `run()` or `call()`. On the same thread, methods called directly or indirectly see the current binding.

Do not assume that an arbitrary thread or a task submitted to an `ExecutorService` will automatically inherit the calling thread's binding. The Java SE documentation describes inheritance in the structured case: child threads created by `StructuredTaskScope` inherit the bindings captured when the scope is opened. The parent scope completes only after the child tasks in the scope finish.

**Version constraint as of JDK 27:** `ScopedValue` is a final API since JDK 25, but `StructuredTaskScope` is still in its seventh preview under JEP 533 in JDK 27. Therefore, do not include `StructuredTaskScope` in stable examples or treat using it as requiring no preview flags. When experimenting with binding inheritance via structured concurrency, you must use JDK 27 and enable preview in both steps, e.g., `javac --release 27 --enable-preview ...` and `java --enable-preview ...`. The `ScopedValue` examples in this article do not require `--enable-preview`.

When sharing a value across child threads, use immutable objects. If the value has mutable state, all concurrent accesses must be properly synchronized. `ScopedValue` gives bindings an explicit scope; it does not automatically make the bound object immutable or thread-safe.

## 8. ScopedValue and ThreadLocal

`ScopedValue` is generally better suited than `ThreadLocal` when data is passed unidirectionally from caller to callees within an execution scope.

| Criterion | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Setting values | Caller binds via `Carrier.run()` or `Carrier.call()`. | Thread can call `set()` to change the value. |
| Lifecycle | Bounded by dynamic scope; automatically restored when the operation finishes. | Can persist until `remove()` is called or the thread terminates. |
| Data propagation | Unidirectional from caller to callee. | Can be read/written from multiple methods running on the same thread. |
| Access control | The key object acts as a capability. | Any code with a reference to the `ThreadLocal` can call `get/set/remove`. |
| Sharing in concurrency | Supports inheritance in structured task scopes. | Does not automatically propagate values under the same structured scope contract. |

`ThreadLocal` still has appropriate use cases, such as per-thread mutable state or caches tied to thread lifetime. There is no need to replace every `ThreadLocal` with `ScopedValue`. Choose `ScopedValue` when data is read-only context passed from caller to called methods within a bounded scope.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a new key per request | Callee uses a different key and cannot read the caller's binding. | Create one stable key in a `static final` field. |
| Exposing the key field publicly | Any code with the key can read or rebind it in a nested scope. | Keep the key `private`, provide controlled accessors and binding boundaries. |
| Calling `get()` outside a bound scope | Throws `NoSuchElementException`. | Use `orElse`, `orElseThrow`, or check `isBound()` depending on the contract. |
| Assuming the binding persists forever on the thread | Logic may depend on expired data. | Read only within the `run/call` scope; the binding ends after the callback. |
| Using an unsynchronized mutable object | Child threads may race on the data. | Prefer immutable records/objects or synchronize all accesses. |
| Assuming every new thread inherits the binding | Regular threads/executors do not have the `StructuredTaskScope` inheritance contract. | Pass context explicitly or use structured concurrency with verified preview status. |
| Using `runWhere()` or `callWhere()` in new code | Those are API shapes from older preview releases, not the final usage. | Use `ScopedValue.where(key, value).run(...)` or `.call(...)`. |

## 10. Version History and Current Status

Scoped Values went through multiple experimental rounds before becoming a final API:

| JDK | JEP | Status |
| --- | --- | --- |
| 20 | 429 | Incubator in module `jdk.incubator.concurrent`. |
| 21 | 446 | First preview. |
| 22 | 464 | Second preview. |
| 23 | 481 | Third preview. |
| 24 | 487 | Fourth preview; API made fluent using `Carrier.run/call`. |
| 25 | 506 | Final API, no preview flags required. |
| 26–27 | — | Continues as a final API; JDK 27 Javadoc lists `Since: 25`. |

Older snippets may use `ScopedValue.runWhere(...)` or `ScopedValue.callWhere(...)`. Those two methods belong to preview releases before the API was made fluent in JDK 24. In current code, use `ScopedValue.where(...).run(...)` and `ScopedValue.where(...).call(...)`.

## Key Takeaways

- `ScopedValue.newInstance()` creates a typed key, initially unbound.
- Create the key once, usually in a `private static final` field; do not create new keys per request.
- `ScopedValue.where(key, value)` creates a Carrier; `.run()` is for operations returning no result and `.call()` is for when a result is needed.
- `get()`, `isBound()`, `orElse()`, and `orElseThrow()` read the binding on the current thread.
- Bindings have dynamic scope; they automatically end or restore the prior binding when the callback finishes, even if an exception occurs.
- Keys are capabilities. Keep keys private, expose narrow accessors, and control where binding is permitted.
- `ScopedValue` is final as of JDK 25 under JEP 506. Earlier preview/incubator APIs have historical meaning only.
- In JDK 27, `StructuredTaskScope` is still in preview; do not treat inheritance via this API as a stable feature of Structured Concurrency.

## References

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506)
- [JEP 429: Scoped Values (Incubator, JDK 20)](https://openjdk.org/jeps/429)
- [JEP 446: Scoped Values (Preview, JDK 21)](https://openjdk.org/jeps/446)
- [JEP 464: Scoped Values (Second Preview, JDK 22)](https://openjdk.org/jeps/464)
- [JEP 481: Scoped Values (Third Preview, JDK 23)](https://openjdk.org/jeps/481)
- [JEP 487: Scoped Values (Fourth Preview, JDK 24)](https://openjdk.org/jeps/487)
- [JEP 533: Structured Concurrency (Seventh Preview, JDK 27)](https://openjdk.org/jeps/533)
- [Java SE 27 API — `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html)
- [Java SE 27 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
- [Java SE 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle Java SE 27 Core Libraries — Scoped Values](https://docs.oracle.com/en/java/javase/27/core/scoped-values.html)
