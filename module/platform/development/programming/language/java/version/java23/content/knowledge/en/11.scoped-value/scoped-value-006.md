# Reading with `get` and Handling Unbound States

`ScopedValue<T>` enables passing a value across method calls within the same dynamic scope without adding parameters to every intermediate method. When code needs to read the value, it calls `get()`. If the key is not bound in the current thread, `get()` throws `NoSuchElementException`; the method does not automatically return `null` or a default value.

Scoped Values had their third preview in Java 23 under JEP 481 and were finalized in Java 25 under JEP 506. Therefore, current guidance should use the stable API from JDK 25 onward, without old preview syntax or enabling `--enable-preview` for this feature.

## 1. A ScopedValue can be bound or unbound

Creating a key with `ScopedValue.newInstance()` produces a `ScopedValue` that is initially unbound. Binding is established within an execution scope via `ScopedValue.where(key, value).run(...)` or `.call(...)`:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    // REQUEST_ID is bound during this execution.
    System.out.println(REQUEST_ID.get());
});

// The run scope has ended, so REQUEST_ID is unbound again.
```

The binding is effective on the thread executing the body of `run` or `call`. Methods called directly or indirectly within that scope can read the same value if they can access the key. When the body completes normally or throws an exception, the binding ends and the previous value is restored; if there was no outer binding, the key returns to the unbound state.

This state is per thread. `isBound()` answers whether the key is currently bound on the current thread, not whether the key has ever been bound somewhere in the application.

## 2. `get()` when unbound throws `NoSuchElementException`

`get()` is the right choice when a method's contract guarantees that callers always invoke it inside a scope where the key is bound. If that condition is not met, the API throws `java.util.NoSuchElementException`:

```java
import java.util.NoSuchElementException;

private static final ScopedValue<String> USER =
        ScopedValue.newInstance();

static void printUser() {
    System.out.println(USER.get());
}

public static void main(String[] args) {
    try {
        printUser();
    } catch (NoSuchElementException exception) {
        System.out.println("USER is not bound");
    }

    ScopedValue.where(USER, "linh").run(() -> System.out.println(USER.get()));
}
```

Output:

```text
USER is not bound
linh
```

Avoid calling `get()` and catching `NoSuchElementException` everywhere merely to select a default value. If the absence of a binding is a normal situation, use `orElse()` or check `isBound()` to express the intent more clearly. Only catch exceptions at boundaries where errors need to be translated into appropriate responses or messages.

## 3. Choosing a read strategy based on the method contract

`ScopedValue` provides three common ways to handle cases where a key might not be bound:

| API | When key is bound | When key is unbound | Use when |
| --- | --- | --- | --- |
| `get()` | Returns the bound value | Throws `NoSuchElementException` | A binding is mandatory and callers guarantee that condition |
| `isBound()` | Returns `true` | Returns `false` | Branching based on the presence of a binding is needed |
| `orElse(other)` | Returns the bound value | Returns `other` | A valid replacement value exists |
| `orElseThrow(supplier)` | Returns the bound value | Throws the exception created by the supplier | A binding is required and an application-contract exception is needed |

### Using `isBound()` when two branches are needed

```java
static void logRequestContext() {
    if (REQUEST_ID.isBound()) {
        System.out.println("Request: " + REQUEST_ID.get());
    } else {
        System.out.println("No request context");
    }
}
```

Reading `get()` inside the `isBound()` branch shows that the value is only accessed when a binding is present. Avoid writing `REQUEST_ID.get() != null` to check state: a binding can hold `null`, so checking for `null` is not equivalent to checking whether a binding exists.

### Using `orElse()` when a fallback exists

```java
static String currentRequestId() {
    return REQUEST_ID.orElse("background-task");
}
```

If `REQUEST_ID` is not bound on the current thread, the method returns `"background-task"`. If the key is bound, the method returns the bound value. `orElse()` does not create a new binding and does not make the key bound after the call.

Choose a fallback that makes business sense. For example, a label like `"anonymous"` can be used for tasks without a user, but you should not fabricate a fake user ID if later steps use that ID for authorization or audit logging.

### Using `orElseThrow()` when a missing binding is a business error

```java
static String requiredRequestId() {
    return REQUEST_ID.orElseThrow(
            () -> new IllegalStateException("Request context is required"));
}
```

`orElseThrow()` returns the value when the key is bound. When unbound, the supplier is invoked to create the exception to throw. This lets the method emit an exception type matching its contract rather than letting `NoSuchElementException` from `get()` surface as a default low-level error.

The supplier is invoked only when the key is unbound, so exception creation does not happen on the success path. Do not pass `null` as the supplier.

## 4. Complete example: reading request context under three policies

The example below uses the stable API on Java 25 and later. One method reads an optional ID using a fallback, while another requires the ID and throws a business exception when no binding exists:

```java
import java.util.NoSuchElementException;

public class ScopedValueReadExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static String currentRequestId() {
        return REQUEST_ID.orElse("no-request");
    }

    static String requiredRequestId() {
        return REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Request ID is required"));
    }

    static void processRequest() {
        System.out.println("Bound: " + REQUEST_ID.isBound());
        System.out.println("get: " + REQUEST_ID.get());
        System.out.println("fallback: " + currentRequestId());
        System.out.println("required: " + requiredRequestId());
    }

    public static void main(String[] args) {
        System.out.println("Initially bound: " + REQUEST_ID.isBound());
        System.out.println("Fallback outside scope: " + currentRequestId());

        try {
            REQUEST_ID.get();
        } catch (NoSuchElementException exception) {
            System.out.println("get outside scope: NoSuchElementException");
        }

        try {
            requiredRequestId();
        } catch (IllegalStateException exception) {
            System.out.println("required outside scope: " + exception.getMessage());
        }

        ScopedValue.where(REQUEST_ID, "req-2026-0042")
                .run(ScopedValueReadExample::processRequest);

        System.out.println("Bound after scope: " + REQUEST_ID.isBound());
    }
}
```

Output:

```text
Initially bound: false
Fallback outside scope: no-request
get outside scope: NoSuchElementException
required outside scope: Request ID is required
Bound: true
get: req-2026-0042
fallback: req-2026-0042
required: req-2026-0042
Bound after scope: false
```

The example illustrates all three contracts: `get()` reports an error if the caller violates the binding assumption; `orElse()` allows continuing with a fallback; `orElseThrow()` turns a missing binding into a meaningful application exception. After `run` finishes, the binding automatically expires.

## 5. Nested bindings and restored values

An inner scope can rebind the same key to a different value. Inside the inner scope, `get()` reads the nearest binding; when the inner scope ends, the outer binding is restored:

```java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

ScopedValue.where(TENANT, "tenant-a").run(() -> {
    System.out.println(TENANT.get()); // tenant-a

    ScopedValue.where(TENANT, "tenant-b").run(() -> {
        System.out.println(TENANT.get()); // tenant-b
    });

    System.out.println(TENANT.get()); // tenant-a
});

System.out.println(TENANT.isBound()); // false
```

As a result, there is no need to save the old value and manually reassign it as commonly done with mutable state variables. Scope boundaries handle binding restoration even when the scope body exits via an exception.

## 6. Distinguishing unbound from binding `null`

The API allows `ScopedValue.where(key, null)`. This case differs from an unbound key:

```java
private static final ScopedValue<String> LABEL =
        ScopedValue.newInstance();

ScopedValue.where(LABEL, null).run(() -> {
    System.out.println(LABEL.isBound());       // true
    System.out.println(LABEL.get() == null);   // true
    System.out.println(LABEL.orElse("other") == null); // true
});
```

When a key is bound to `null`, `isBound()` still returns `true`; `get()` and `orElse("other")` return `null` because the binding exists. Therefore, do not use a null check to infer bound/unbound status.

In application design, it is usually best to avoid binding `null` unless `null` carries clear domain meaning. Absence can be represented by not creating a binding, or by binding an explicit type such as `Optional<T>` when multiple states must be distinguished. On the Java 25+ API, the fallback parameter `other` of `orElse()` cannot be `null`; `orElse(null)` throws `NullPointerException`.

## 7. Common pitfalls

- **Assuming `get()` returns `null` when unbound:** it actually throws `NoSuchElementException`.
- **Calling `get()` outside dynamic scope:** call it directly only when the method contract guarantees a binding exists; otherwise choose `isBound`, `orElse`, or `orElseThrow`.
- **Using `get() != null` to check for a binding:** a binding can hold `null`; use `isBound()`.
- **Using `orElse(null)`:** a `null` fallback is invalid on the stable API from Java 25 onward; choose a meaningful fallback value or use `orElseThrow`.
- **Assuming bindings exist application-wide:** bindings are looked up per current thread and active dynamic scope.
- **Assuming bindings remain active after `run` or `call`:** when execution finishes, bindings are restored to their prior state.
- **Letting fallbacks mask configuration bugs:** if a request context or security principal is mandatory, use `orElseThrow` so errors surface clearly instead of silently running with default values.
- **Using syntax from the Java 23 preview:** the API was finalized in Java 25; new code should use the current stable signatures and binding style.

## 8. Choosing the right method

| Question | Read method |
| --- | --- |
| Is the method only valid inside a bound scope? | `get()` |
| Can the binding be present or absent and require two branches? | `isBound()`, then read with `get()` in the bound branch |
| Can a missing binding use a substitute value? | `orElse(fallback)` |
| Is a missing binding a contract violation needing a custom exception? | `orElseThrow(() -> exception)` |
| Need to distinguish bound-null from unbound? | `isBound()`; avoid using null as a state signal |

Choose the reading policy right where the data is consumed. Doing so clarifies whether the binding is mandatory, optional, or allowed to hold `null`, while ensuring missing-context errors surface at the right boundary.

## References

- [ScopedValue — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): official contract for `get`, `isBound`, `orElse`, `orElseThrow`, and binding scope.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): current API, exceptions when unbound, and per-thread binding semantics.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506): feature finalized in Java 25.
- [JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481): preview status of Scoped Values in Java 23.
- [Scoped Values — Java SE 25 Core Libraries Developer's Guide](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): concepts and usage of Scoped Values in Java libraries.
