# Reading Values, Checking Bindings, and Handling Unbound Keys

`ScopedValue` allows passing a value along a call context without adding parameters to every intermediate method. A `ScopedValue<T>` key is created in an *unbound* state. When work needs to be performed, the program binds the key to a value within an execution scope using `ScopedValue.where(key, value).run(...)` or `.call(...)`. Methods called directly or indirectly within that scope can read the value using `get()`.

When reading a key, it is important to distinguish three situations: the key is bound to a value; the key is unbound on the current execution thread; and the key is bound, but the value is `null`. The APIs `isBound()`, `get()`, `orElse(...)`, and `orElseThrow(...)` support different ways of handling these cases.

`ScopedValue` was standardized in JDK 25 via JEP 506 and continues as a stable API on JDK 27. JDK 27 is the latest feature release as of 2026-11-25; JDK 25 is the latest LTS. The examples in this article use the stable API and do not require `--enable-preview`.

## 1. Creating a Key and Binding a Value Within a Scope

A key is usually declared `private static final` so that only authorized code can read the value:

```java
import java.lang.ScopedValue;

public class RequestContext {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            processRequest();
        });
    }

    private static void processRequest() {
        System.out.println("Processing request " + REQUEST_ID.get());
    }
}
```

`ScopedValue.newInstance()` creates a key initially unbound to any value. `where(REQUEST_ID, requestId)` creates a `Carrier` containing the key-to-value mapping. `run(...)` executes the `Runnable` while that mapping is active.

While `processRequest()` runs, `REQUEST_ID.get()` reads the bound value. When `run(...)` finishes, the key returns to its previous state. If the key was unbound before calling `run(...)`, it is unbound again after `run(...)` ends. There is no need to call `remove()` or manually restore the value as when managing `ThreadLocal`.

## 2. Reading with `get()` and Checking with `isBound()`

`get()` returns the value bound to the key on the current thread. If the key is unbound, `get()` throws `NoSuchElementException`.

```java
import java.lang.ScopedValue;
import java.util.NoSuchElementException;

public class ReadScopedValue {
    private static final ScopedValue<String> USER = ScopedValue.newInstance();

    static void printUser() {
        if (USER.isBound()) {
            System.out.println("User: " + USER.get());
        } else {
            System.out.println("No user context is bound");
        }
    }

    public static void main(String[] args) {
        printUser(); // No user context is bound

        ScopedValue.where(USER, "duke").run(() -> printUser());
        // User: duke

        printUser(); // No user context is bound
    }
}
```

`isBound()` returns `true` when the key has a binding on the current thread, regardless of what the bound value is. It does not check whether the value is non-`null`.

Use `isBound()` when the program needs to branch based on binding state. If by business contract the value must exist, you can call `get()` directly or use `orElseThrow(...)` to report a meaningful error.

## 3. Using `orElse(...)` When a Default Value Is Needed

`orElse(other)` returns the bound value if the key has a binding; if the key is unbound, it returns `other`.

```java
import java.lang.ScopedValue;

public class ScopedValueFallback {
    private static final ScopedValue<String> LOCALE = ScopedValue.newInstance();

    static String currentLocale() {
        return LOCALE.orElse("vi-VN");
    }

    public static void main(String[] args) {
        System.out.println(currentLocale()); // vi-VN

        ScopedValue.where(LOCALE, "en-US").run(() ->
            System.out.println(currentLocale()) // en-US
        );

        System.out.println(currentLocale()); // vi-VN
    }
}
```

In the example, `vi-VN` is the default value when no locale context is present. When the binding `en-US` is present, that value takes precedence. After the scope ends, the default is used again.

The `other` argument of `orElse(...)` must be non-`null`. As of JDK 25, passing `null` to `orElse(...)` causes a `NullPointerException`. If you need to represent a nullable value, design that state explicitly and use `isBound()` along with `get()` instead of `orElse(null)`.

## 4. Using `orElseThrow(...)` When Binding Is Mandatory

If a method can only operate when a request context, user context, or transaction context is present, throw an exception with a specific message when the key is unbound:

```java
import java.lang.ScopedValue;

public class RequiredContext {
    private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

    static String currentTenant() {
        return TENANT.orElseThrow(() ->
            new IllegalStateException("Tenant context is not bound")
        );
    }

    static void queryDatabase() {
        String tenant = currentTenant();
        System.out.println("Query database for tenant " + tenant);
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-42").run(RequiredContext::queryDatabase);

        // Calling queryDatabase() outside the binding scope throws IllegalStateException.
    }
}
```

`orElseThrow(...)` invokes the exception supplier only when the key is unbound. When bound, it returns the bound value without creating an exception. This approach fits when a missing context is a programming error or a control-flow violation, rather than a situation needing a fallback.

## 5. Distinguishing an Unbound Key from a Key Bound to null

The `ScopedValue.where(key, value)` API allows `value` to be `null`. Therefore, binding state and value content are two separate concepts:

```java
import java.lang.ScopedValue;

public class NullScopedValue {
    private static final ScopedValue<String> OPTIONAL_NAME = ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(OPTIONAL_NAME.isBound()); // false

        ScopedValue.where(OPTIONAL_NAME, null).run(() -> {
            System.out.println(OPTIONAL_NAME.isBound()); // true
            System.out.println(OPTIONAL_NAME.get());    // null
            System.out.println(OPTIONAL_NAME.orElse("fallback")); // null
        });

        System.out.println(OPTIONAL_NAME.isBound()); // false
    }
}
```

When a key has been bound to `null`, `isBound()` still returns `true`, `get()` returns `null`, and `orElse("fallback")` also returns `null` because a binding exists. `orElse(...)` uses the fallback value only when the key is unbound.

In application design, it is usually best to avoid binding `null` for mandatory context. Validate data before binding using `Objects.requireNonNull(...)` or in the constructor of the context type. If `null` is genuinely a valid state, explicitly define how that state is read and checked.

## 6. Validating Data Before Binding

Do not bind an invalid context and leave methods deep in the call chain to discover the error on their own. Construct a valid context object first, then bind that object to `ScopedValue`.

The following example uses records to group request ID, tenant, and user into an immutable value:

```java
import java.lang.ScopedValue;
import java.util.Objects;

public class RequestContextDemo {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
        ScopedValue.newInstance();

    record User(String id, String role) {
        User {
            id = requireText(id, "user id");
            role = requireText(role, "user role");
        }
    }

    record RequestContext(String requestId, String tenantId, User user) {
        RequestContext {
            requestId = requireText(requestId, "request id");
            tenantId = requireText(tenantId, "tenant id");
            user = Objects.requireNonNull(user, "user");
        }
    }

    private static String requireText(String value, String field) {
        String normalized = Objects.requireNonNull(value, field).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return normalized;
    }

    static void handle(RequestContext request) {
        Objects.requireNonNull(request, "request");

        ScopedValue.where(CURRENT_REQUEST, request).run(() -> {
            authorize();
            loadOrder();
        });
    }

    private static RequestContext currentRequest() {
        return CURRENT_REQUEST.orElseThrow(() ->
            new IllegalStateException("Request context is not bound")
        );
    }

    private static void authorize() {
        RequestContext request = currentRequest();
        if (!request.user().role().equals("ADMIN")) {
            throw new SecurityException("User is not allowed to access this operation");
        }
    }

    private static void loadOrder() {
        RequestContext request = currentRequest();
        System.out.printf(
            "Loading orders for tenant %s, request %s%n",
            request.tenantId(), request.requestId()
        );
    }

    public static void main(String[] args) {
        User user = new User("u-17", "ADMIN");
        RequestContext request = new RequestContext("req-900", "tenant-42", user);

        handle(request);

        System.out.println(CURRENT_REQUEST.isBound()); // false
    }
}
```

Constraints are checked in the constructors of `User` and `RequestContext`. If the request ID or tenant ID is blank, or the user is null, creating the context fails before `ScopedValue.where(...)` is called. As a result, every method within the binding scope can assume that `CURRENT_REQUEST.get()` returns a validated context.

Records provide *shallow immutability*. If a record contains collections or mutable objects, make defensive copies or ensure those components cannot be modified unexpectedly. When sharing context across multiple threads, values should be immutable or all mutable accesses must be properly synchronized.

## 7. Combining Multiple Keys in One Scope

When several independent values need to be passed, multiple `where(...)` calls can be chained on the same `Carrier`:

```java
import java.lang.ScopedValue;

public class MultipleScopedValues {
    private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();
    private static final ScopedValue<String> USER_ID = ScopedValue.newInstance();

    static void handle(String requestId, String userId) {
        ScopedValue.where(REQUEST_ID, requestId)
            .where(USER_ID, userId)
            .run(() -> {
                System.out.println("Request: " + REQUEST_ID.get());
                System.out.println("User: " + USER_ID.get());
            });
    }
}
```

All bindings in the carrier are active within the same `run(...)` scope. For multiple closely related values such as request ID, tenant, user, and locale, it is usually easier to manage by grouping them into a `RequestContext` record and binding a single key. The JDK also recommends using a relatively small number of scoped values.

## 8. Rebinding in Nested Scopes

A key can be rebound in a child scope. The inner binding shadows the outer binding while the child scope runs; when the child scope ends, the previous value is restored.

```java
import java.lang.ScopedValue;

public class ScopedValueRebinding {
    private static final ScopedValue<String> USER = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(USER, "alice").run(() -> {
            System.out.println(USER.get()); // alice

            ScopedValue.where(USER, "support-agent").run(() ->
                System.out.println(USER.get()) // support-agent
            );

            System.out.println(USER.get()); // alice
        });

        System.out.println(USER.isBound()); // false
    }
}
```

Rebinding is useful when part of the processing needs to temporarily replace context, such as running an operation under a different service identity or locale. There is no need to save and restore values using mutable variables; the execution scope mechanism takes care of that.

Bindings are also restored when an operation terminates with an exception. Therefore, use `run(...)` or `call(...)` as explicit boundaries for work requiring context, rather than trying to keep bindings alive after a method returns.

## 9. Using `call(...)` When Returning a Result

`run(...)` fits operations that do not return a result. If the work needs to return a value, use `call(...)`:

```java
import java.lang.ScopedValue;

public class ScopedValueCall {
    private static final ScopedValue<String> USER = ScopedValue.newInstance();

    static String greeting(String user) {
        return ScopedValue.where(USER, user).call(() ->
            "Hello, " + USER.get()
        );
    }

    public static void main(String[] args) {
        System.out.println(greeting("duke")); // Hello, duke
        System.out.println(USER.isBound());    // false
    }
}
```

`call(...)` returns the result from the `CallableOp` and still limits the binding to the operation's execution time. If the callback throws an exception, the exception propagates to the caller and the binding is restored when the scope ends.

## 10. Thread Scope and Limitations with Structured Concurrency

A `ScopedValue` binding is **per-thread**: `get()` reads the binding of the current thread. Methods called within the same call chain on that thread can read the value. Do not assume bindings automatically propagate to every thread created with `new Thread`, executors, or thread pools.

The JDK supports scoped value inheritance in structured concurrency scenarios. Specifically, when using `StructuredTaskScope`, current bindings are captured when the scope is opened and inherited by threads executing subtasks forked within the scope. Values shared between threads must be immutable or properly synchronized.

**Version constraint to note:** `ScopedValue` is a stable API as of JDK 25, but `StructuredTaskScope` is still a preview API in JDK 27 (JEP 533, Seventh Preview). If experimenting with this integration, preview must be enabled at both compile and run time:

```bash
javac --enable-preview --release 27 -d out src/PreviewStructuredTaskDemo.java
java --enable-preview -cp out PreviewStructuredTaskDemo
```

No preview flags are needed to use `ScopedValue` alone. The examples in this article use only the stable `ScopedValue` API and do not depend on `StructuredTaskScope`.

## 11. How Do ScopedValue and ThreadLocal Differ?

`ScopedValue` fits unidirectional data passing from caller to called methods within a scope. `ThreadLocal` remains useful when each thread truly needs its own mutable state or needs a value that persists across multiple tasks on the same thread.

| Criterion | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Primary purpose | Pass context from caller to callee within a bounded scope. | Store state attached to each thread. |
| Changing value | Caller creates binding; callee reads value, and can create nested scopes to rebind. | Code with access can call `set()` to change the value. |
| Lifecycle | Binding automatically expires when `run(...)`/`call(...)` finishes. | Value persists until replaced or `remove()`; in thread pools, cleanup must be managed. |
| When suitable | Request context, security identity, locale, transaction metadata passed unidirectionally. | Mutable state genuinely private to a thread or integrating with APIs requiring `ThreadLocal`. |

Do not mechanically replace every `ThreadLocal` with `ScopedValue`. Choose based on lifecycle and mutability requirements. For context that only needs to be passed down during an operation, `ScopedValue` makes the scope and end point clearer.

## 12. Common Mistakes When Reading and Checking Bindings

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `get()` when the key is unbound | Throws `NoSuchElementException`. | Use `isBound()`, `orElse(...)`, or `orElseThrow(...)` per the contract. |
| Treating unbound as synonymous with a null value | Cannot distinguish no binding from a binding whose value is null. | Check `isBound()` before reading if null is a valid state. |
| Using `orElse(null)` | Throws `NullPointerException` on JDK 25+. | Use a non-null fallback or check `isBound()` and `get()`. |
| Binding context before validation | Methods deep in the call chain may receive invalid data. | Create and validate the context object before `where(...)`. |
| Letting too many components hold key access unnecessarily | Expands ability to read context beyond the intended scope. | Keep the key `private static final` and expose only controlled read methods. |
| Assuming bindings automatically propagate to every thread | Other threads may see the key as unbound. | Pass data explicitly or use structured concurrency; note `StructuredTaskScope` is still preview on JDK 27. |
| Binding a mutable object and sharing across multiple threads | Race conditions can occur. | Prefer immutable values or synchronize mutable accesses. |
| Creating too many keys for small context fields | Increases binding lookup overhead and complicates management. | Group related values into a record and bind a single key. |

## 13. Compiling and Running on Current JDKs

The `ScopedValue` examples in this article can be compiled with JDK 25 or JDK 27 without preview:

```bash
javac --release 25 -d out src/RequestContextDemo.java
java -cp out RequestContextDemo
```

If the project uses JDK 27:

```bash
javac --release 27 -d out src/RequestContextDemo.java
java -cp out RequestContextDemo
```

Only when the program also uses a preview API such as `StructuredTaskScope` on JDK 27 should `--enable-preview` be added to both commands. Do not enable preview just to use `ScopedValue`.

## 14. Checklist for Choosing Value-Reading APIs

- Use `get()` when the binding is guaranteed to exist by the method's contract.
- Use `isBound()` when branching on binding state is needed, especially when `null` values are allowed.
- Use `orElse(nonNullDefault)` when unbound is a normal case and a valid fallback value exists.
- Use `orElseThrow(...)` when missing context is an error that needs to be reported clearly.
- Validate values before binding; prefer records or immutable types for context.
- Use `run(...)` for operations without a return value and `call(...)` when a result is needed.
- Keep keys within the necessary access scope and do not assume bindings propagate to all threads.
- Use the stable `ScopedValue` API from JDK 25; recognize `StructuredTaskScope` as preview on JDK 27.

## 15. Conclusion

To read and handle `ScopedValue` properly, first determine whether the key has a binding on the current thread. `get()` reads the value and throws `NoSuchElementException` when unbound; `isBound()` checks for binding existence; `orElse(...)` provides a non-null fallback; `orElseThrow(...)` reports an error when mandatory context is missing.

Distinguish unbound keys from bindings containing `null`, validate context before binding, and keep values immutable if shared across threads. Bindings exist only within the `run(...)` or `call(...)` scope, can be rebound in nested scopes, and are automatically restored when the scope ends. `ScopedValue` is a stable API as of JDK 25; `StructuredTaskScope` remains preview on JDK 27 and must be treated as a separate constraint.

## References

- [JEP 506 – Scoped Values (JDK 25)](https://openjdk.org/jeps/506)
- [ScopedValue – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html)
- [JEP 533 – Structured Concurrency (Seventh Preview, JDK 27)](https://openjdk.org/jeps/533)
- [StructuredTaskScope – Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
