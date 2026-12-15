# Reading Values, Checking Bindings, and Handling Missing Values

When handling a request in a Java application, many methods deep in the call stack may need the same information, such as a request ID, locale, or tenant. Passing this parameter through every intermediate method can make signatures hard to read; storing it in a global variable can mix data between requests. **`ScopedValue<T>`** lets you bind a value within a *dynamic scope*, and read it from methods invoked inside that scope.

However, a very common mistake is calling `REQUEST_ID.get()` when no binding exists. The program will not return `null` by default: **`get()` throws `NoSuchElementException` if the scoped value is not bound on the current thread**. Java 25 provides clearer alternatives: `isBound()`, `orElse(…)`, and `orElseThrow(…)`. Which one to choose depends on whether missing context is permissible or violates a mandatory application invariant.

The lesson **“Reading Values, Checking Bindings, and Handling Missing Values”** belongs to the **ScopedValue** chapter of the **JAVA_VERSION_JAVA25** module. Its scope is modern Java 25, relating to concise program design, application context management, virtual threads, tracing, and JDK upgrade compatibility; it avoids examples from changed preview releases. **JEP 506 — Scoped Values became a final feature in Java 25**, so the core examples do not require `--enable-preview`. Structured Concurrency remains in preview in JDK 25 and is mentioned only as a bounded binding-propagation mechanism, not as a required dependency for exercises.

> **Note:** code listings in this lesson are standalone examples for **JDK 25**. Create each file with its exact name before running. This is a conceptual knowledge guide, not a compilation or benchmark report. The request ID, tenant, and user examples are placeholder data and must not be used as a real authentication system.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Create a `ScopedValue<T>` with `newInstance()` and bind it via `ScopedValue.where(key, value).run(…)` or `call(…)`.
2. Explain why a binding **is only active within the dynamic scope of the current thread**, rather than being a permanently assigned field.
3. Accurately distinguish four methods: `get()`, `isBound()`, `orElse(T)`, and `orElseThrow(Supplier)`.
4. Distinguish the three states: **unbound**, **bound to a non-null value**, and **bound to null**.
5. Choose fallbacks for optional context and fail-fast behavior for mandatory context, especially security-relevant tenants or principals.
6. Understand nested bindings, restoration of previous bindings on scope exit, and behavior when a callback throws an exception.
7. Write JUnit tests covering bound/unbound states, null bindings, rebinding, and multiple keys.
8. Avoid confusion with `ThreadLocal`, `Optional`, virtual threads, or framework context propagation.

## 2. The Right Mental Model: Keys, Bindings, and Dynamic Scope

A `ScopedValue<T>` is a **key** used to look up a value within a thread's scope. The key object is not a box holding a freely reassignable variable.

```mermaid
flowchart TD
    K["ScopedValue<String> REQUEST_ID<br/>unique key"] --> S["ScopedValue.where(REQUEST_ID, 'req-01')"]
    S --> R["Carrier.run(callback)"]
    R --> A["service()"]
    A --> B["repository()"]
    B --> V["REQUEST_ID.get()<br/>→ req-01"]
    R --> E["Callback finishes"]
    E --> U["Binding is removed<br/>REQUEST_ID.isBound() → false"]
```

Complete example:

```java
// File: BasicScopedValue.java
public class BasicScopedValue {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void saveOrder() {
        System.out.println("Processing " + REQUEST_ID.get());
    }

    static void handleRequest() {
        saveOrder();
    }

    public static void main(String[] args) {
        System.out.println(REQUEST_ID.isBound()); // false

        ScopedValue.where(REQUEST_ID, "req-01").run(() -> {
            System.out.println(REQUEST_ID.isBound()); // true
            handleRequest();
        });

        System.out.println(REQUEST_ID.isBound()); // false
    }
}
```

Run with JDK 25:

```bash
javac --release 25 BasicScopedValue.java
java BasicScopedValue
```

Output:

```text
false
true
Processing req-01
false
```

Key takeaways:

- `ScopedValue.newInstance()` creates a key that is **unbound** across all threads.
- `ScopedValue.where(REQUEST_ID, "req-01")` creates a `ScopedValue.Carrier` describing the mapping.
- `Carrier.run(…)` **executes the callback** with the key bound on the current thread.
- Methods called deeper by the callback, such as `saveOrder()`, look up the same binding without receiving it as a parameter.
- When `run(…)` finishes, the binding is automatically removed. **Do not call `remove()` as with `ThreadLocal`**, and there is no equivalent `set()` operation on the key.

**Important checkpoint:** creating a `Carrier` alone does not change `REQUEST_ID.isBound()` on the thread. Binding occurs when running `run(…)` or `call(…)`.

## 3. Four Methods for Reading and Checking State

The following table is based on the Java SE 25 `java.lang.ScopedValue` API.

| API | When **bound** | When **unbound** | When to use |
|---|---|---|---|
| `T get()` | Returns current value | Throws `NoSuchElementException` | On execution paths where context **must already exist** |
| `boolean isBound()` | `true` | `false` | Branching based on binding state |
| `T orElse(T other)` | Returns bound value | Returns `other` | Optional context value with a valid fallback |
| `T orElseThrow(Supplier<? extends X>)` | Returns bound value | Throws exception created by supplier | Mandatory context; clearer diagnostic errors |

There are **no** instance methods `getOrDefault(…)`, `set(…)`, `remove(…)`, or `orElseGet(…)` on Java 25 `ScopedValue`. Nor is there a no-argument **`orElseThrow()`** like in `java.util.Optional`: with `ScopedValue`, you must pass an exception supplier.

### 3.1. Bound Scenario

```java
// File: BoundAccess.java
public class BoundAccess {

    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(LOCALE, "vi-VN").run(() -> {
            System.out.println(LOCALE.isBound());
            System.out.println(LOCALE.get());
            System.out.println(LOCALE.orElse("en-US"));
            System.out.println(LOCALE.orElseThrow(
                    () -> new IllegalStateException("Missing locale")));
        });
    }
}
```

Output:

```text
true
vi-VN
vi-VN
vi-VN
```

When bound, `orElse("en-US")` **does not return the fallback value**, and `orElseThrow(…)` **does not invoke the exception supplier**. It returns the active value per contract.

### 3.2. Unbound Scenario

```java
// File: UnboundAccess.java
import java.util.NoSuchElementException;

public class UnboundAccess {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(REQUEST_ID.isBound()); // false
        System.out.println(REQUEST_ID.orElse("no-request")); // no-request

        try {
            REQUEST_ID.get();
        } catch (NoSuchElementException ex) {
            System.out.println("get(): unbound");
        }

        try {
            REQUEST_ID.orElseThrow(() ->
                    new IllegalStateException("Request context is required"));
        } catch (IllegalStateException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

Output:

```text
false
no-request
get(): unbound
Request context is required
```

`NoSuchElementException` is an unchecked exception. If code calls `get()` on an optional path without handling it, an error will surface at runtime. For clean design, decide **upfront** whether a key is mandatory or optional.

## 4. Deciding Between `get()`, `isBound()`, and Fallbacks

Just because `get()` can throw does not mean every call should be replaced with `orElse(…)`. If context is mandatory, a fallback can mask a bug.

```mermaid
flowchart TD
    A["Need to read ScopedValue"] --> B{"Is context mandatory?"}
    B -- "Yes" --> C{"Prefer a custom error message?"}
    C -- "Yes" --> D["orElseThrow(() -> new IllegalStateException(...))"]
    C -- "No" --> E["get(); unbound → NoSuchElementException"]
    B -- "No" --> F{"Is there a valid fallback?"}
    F -- "Yes" --> G["orElse(fallback)"]
    F -- "No / need different behavior" --> H["isBound() → handle two branches"]
```

| Context Type | Choice | Reason |
|---|---|---|
| Default locale for CLI | `LOCALE.orElse("vi-VN")` | Missing locale can safely use a default |
| Request ID for auxiliary logging | `REQUEST_ID.orElse("standalone")` | Tasks running outside a request can still be logged |
| Tenant used to scope customer data | `TENANT.orElseThrow(…)` | Missing tenant must **fail safely**, never pick an arbitrary tenant |
| Principal/authorization context | `PRINCIPAL.orElseThrow(…)` | Never grant privileges via a default |
| Optional correlation header | `if (TRACE.isBound()) { … }` | Choose whether to instrument or skip |
| Analyzing bound-null cases | `isBound()` + `get()` | Must distinguish “bound to null” from unbound |

**Security rule:** for tenant, identity, or access permissions, “missing value” does not mean default access. Validate inputs at the system boundary, create scopes intentionally, and **fail closed** when a mandatory scope is absent.

## 5. `get()`: Direct Reading and Understanding Missing Binding Errors

If a method is designed to run strictly **inside** a specific scope, calling `get()` concisely expresses that contract:

```java
// File: RequiredRead.java
public class RequiredRead {

    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    static String tablePartition() {
        return "orders_" + TENANT.get();
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "shop-vn").run(() -> {
            System.out.println(tablePartition()); // orders_shop-vn
        });

        // Do not call tablePartition() outside the scope on valid paths.
    }
}
```

Here `get()` communicates *“this method requires a tenant context”*. If anyone calls the method outside the scope, `NoSuchElementException` indicates a caller contract violation.

### 5.1. Why You Should Not Catch and Silently Continue

The following snippet is an **anti-pattern**, especially when context affects authorization or data isolation:

```java
// ONLY illustrates how NOT to write a secure tenant check:
static String unsafeTenant() {
    try {
        return TENANT.get();
    } catch (java.util.NoSuchElementException ex) {
        return "public"; // Could access the wrong data partition!
    }
}
```

A better approach is to make the requirement explicit:

```java
static String requiredTenant() {
    return TENANT.orElseThrow(() ->
            new IllegalStateException(
                    "Tenant context has not been established"));
}
```

When inspecting logs or traces in production, a specific error message makes it easier to locate the code path missing the bind step. However, **never log tokens, passwords, or sensitive data** in exception messages.

### 5.2. Do Not Use `get()` to Check Presence

Calling `get()` and catching `NoSuchElementException` solely to check whether a key is bound is unnecessary. Java 25 provides `isBound()`, which is clearer and avoids using exceptions for normal control flow.

## 6. `isBound()`: Branching When a Value May Be Absent

`isBound()` returns a boolean for the **calling thread**, not system-wide state:

```java
// File: ConditionalRead.java
public class ConditionalRead {

    private static final ScopedValue<String> TRACE_LABEL =
            ScopedValue.newInstance();

    static String logPrefix() {
        if (TRACE_LABEL.isBound()) {
            return "[" + TRACE_LABEL.get() + "]";
        }

        return "[background]";
    }

    public static void main(String[] args) {
        System.out.println(logPrefix()); // [background]

        ScopedValue.where(TRACE_LABEL, "req-42").run(() -> {
            System.out.println(logPrefix()); // [req-42]
        });

        System.out.println(logPrefix()); // [background]
    }
}
```

This is a fitting use case because the task may run inside or outside a request, and lacking a label does not compromise business correctness.

### 6.1. Should You Check `isBound()` Before Every `get()`?

**No.** For a mandatory key, inserting conditionals at every layer duplicates code and hides design errors. Use `get()` or `orElseThrow(…)` once the caller commits to providing the scope.

For optional context requiring distinct branching logic, `isBound()` is appropriate. If you only want a fallback value, `orElse(…)` is shorter and clearer.

### 6.2. Scope and Stability of the Check

Within a synchronous execution block that stays on the same thread and does not create another nested binding, checking:

```java
if (REQUEST_ID.isBound()) {
    String id = REQUEST_ID.get();
    // use id
}
```

is reasonable. However, `ScopedValue` does not make objects inside the binding immutable, and **does not guarantee context automatically propagates to another thread**. If a method hands off work to a separate executor in between, the new thread might have no binding even though the original thread just observed `isBound()` as `true`.

## 7. `orElse(T)`: Valid Fallbacks for Optional Values

`orElse(other)` returns the bound value; if unbound, it returns `other`. Conceptually it resembles `Optional.orElse(…)`, though it is **not identical in type or state semantics**.

```java
// File: OptionalLocale.java
public class OptionalLocale {

    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    static String effectiveLocale() {
        return LOCALE.orElse("vi-VN");
    }

    public static void main(String[] args) {
        System.out.println(effectiveLocale()); // vi-VN

        ScopedValue.where(LOCALE, "en-US").run(() -> {
            System.out.println(effectiveLocale()); // en-US
        });

        System.out.println(effectiveLocale()); // vi-VN
    }
}
```

Fallbacks must follow your application's contract:

- **Allowed:** default display locale, number formatting, log labels for batch jobs.
- **Evaluate carefully:** region/partition if it affects business outcomes.
- **Should not be defaulted automatically:** tenant, principal, permissions, or mandatory security settings.

### 7.1. The Fallback Is Evaluated Before Calling `orElse(…)`

Java evaluates method arguments **before** invoking the method:

```java
// This always calls expensiveDefault(), even when KEY is already bound:
String value = KEY.orElse(expensiveDefault());
```

If constructing the fallback is expensive or has side effects, do not expect `orElse(…)` to evaluate it lazily.

Java 25 **does not have** `ScopedValue.orElseGet(Supplier)`. If you genuinely need a lazy fallback, write an explicit branch:

```java
String value = KEY.isBound()
        ? KEY.get()
        : expensiveDefault();
```

Or wrap that logic in a helper method. Do not assume `ScopedValue.orElseGet(…)` exists just because `Optional` has it.

### 7.2. When the Fallback Is a Record

For multi-attribute contexts, group them into a record with valid defaults:

```java
record FormattingContext(String locale, String zone) {}

private static final ScopedValue<FormattingContext> FORMAT =
        ScopedValue.newInstance();

static FormattingContext currentFormat() {
    return FORMAT.orElse(new FormattingContext("vi-VN", "Asia/Ho_Chi_Minh"));
}
```

This snippet illustrates **display context**. Do not use the same fallback pattern to fake a tenant or security principal. To avoid allocating a record on every call, store the immutable fallback in a `private static final` constant.

## 8. `orElseThrow(Supplier)`: Mandatory Context with Meaningful Errors

When data must come from a controlled boundary, `orElseThrow(…)` expresses a clear fail-fast policy:

```java
// File: RequiredContext.java
public class RequiredContext {

    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();

    static String currentTenant() {
        return TENANT_ID.orElseThrow(() ->
                new IllegalStateException(
                        "Tenant scope is required before reading data"));
    }

    static void queryOrders() {
        String tenant = currentTenant();
        System.out.println("Querying for tenant: " + tenant);
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT_ID, "team-a").run(() -> {
            queryOrders();
        });
    }
}
```

Here, the exception supplier is invoked only when **no binding exists**. Choosing `IllegalStateException` makes sense if a method is called out of context, or the application can define a custom exception (such as `MissingRequestContextException`) and translate it into a log/response at the boundary.

### 8.1. Do Not Confuse with `Optional.orElseThrow()`

`java.util.Optional` has a no-argument `orElseThrow()` overload. In the **Java 25** `ScopedValue` API, the valid form is:

```java
// Valid in Java 25 ScopedValue:
String value = TENANT_ID.orElseThrow(
        () -> new IllegalStateException("Missing tenant"));
```

Do not write:

```java
// Invalid: Java 25 ScopedValue has no no-argument overload.
String value = TENANT_ID.orElseThrow();
```

If you only want the default `NoSuchElementException`, call `TENANT_ID.get()`. When you want an operationally helpful error message, pass a supplier.

### 8.2. Exceptions Can Be Any Custom Type

`orElseThrow(Supplier<? extends X>)` is generic over `X extends Throwable` and declares `throws X`. If the supplier creates a **checked exception**, the calling method must catch it or declare `throws` accordingly.

Short example:

```java
import java.io.IOException;

static String tenantFromScope(ScopedValue<String> tenant)
        throws IOException {

    return tenant.orElseThrow(() ->
            new IOException("Missing tenant context"));
}
```

Only use checked exceptions if that matches the caller's contract. For programming configuration errors or missing required internal scopes, unchecked exceptions are usually simpler.

## 9. Three Distinct States: Unbound, Bound-Null, and Bound-Value

This is a **very important** detail of the Java 25 API: `ScopedValue.where(key, value)` **allows `value` to be `null`**. When that happens, the key is still considered **bound**.

| State | `isBound()` | `get()` | `orElse("fallback")` | `orElseThrow(…)` |
|---|---:|---|---|---|
| Unbound | `false` | Throws `NoSuchElementException` | `"fallback"` | Throws custom exception |
| Bound to `"abc"` | `true` | `"abc"` | `"abc"` | `"abc"` |
| Bound to `null` | `true` | `null` | **`null`** | **`null`**, does not throw |

Test it:

```java
// File: BoundNull.java
public class BoundNull {

    private static final ScopedValue<String> NAME =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(NAME.isBound());   // false
        System.out.println(NAME.orElse("guest")); // guest

        ScopedValue.where(NAME, null).run(() -> {
            System.out.println(NAME.isBound()); // true
            System.out.println(NAME.get() == null); // true

            // Already bound: does not use "guest" even though value is null.
            System.out.println(NAME.orElse("guest") == null); // true

            // Does not throw because the key has a binding.
            System.out.println(NAME.orElseThrow(
                    () -> new IllegalStateException()) == null); // true
        });

        System.out.println(NAME.isBound()); // false
    }
}
```

**Three states must not be collapsed into two.** `isBound()` checks **whether a binding exists**, not whether `get() != null`.

### 9.1. Need a Non-Null Value? Add Explicit Checks

If your contract requires non-null values, there are two places to enforce it:

**At the boundary before binding** (preferred):

```java
String validatedTenant = java.util.Objects.requireNonNull(
        incomingTenant, "tenantId must not be null");

ScopedValue.where(TENANT_ID, validatedTenant).run(() -> {
    service();
});
```

**At the read site**, to guard invariants:

```java
static String currentTenant() {
    String tenant = TENANT_ID.orElseThrow(() ->
            new IllegalStateException("Tenant is not bound"));

    return java.util.Objects.requireNonNull(
            tenant, "Tenant is bound but null");
}
```

These snippets illustrate logic inside a class declaring `TENANT_ID` and `service()`; they are not standalone files on their own. For security, **thoroughly validate** that the tenant string is valid and authenticated rather than merely non-null.

### 9.2. Should You Bind `null` to Indicate Missing Information?

Usually **no**, as it obscures the meaning of the scope. If missing context is normal, leave the key **unbound** or use a record/value type with an explicit state. If you need to distinguish “explicitly determined to have no data” from “scope not created”, design an explicit domain type rather than relying on implicit `null`.

## 10. Nested Binding: Closest Value Wins, Then Restores

A key can be rebound in an inner scope. Java resolves the **nearest binding on the dynamic call stack** of that thread.

```java
// File: NestedBinding.java
public class NestedBinding {

    private static final ScopedValue<String> LANGUAGE =
            ScopedValue.newInstance();

    static void printLanguage(String stage) {
        System.out.println(stage + ": " + LANGUAGE.orElse("unbound"));
    }

    public static void main(String[] args) {
        printLanguage("outside");

        ScopedValue.where(LANGUAGE, "vi-VN").run(() -> {
            printLanguage("outer");

            ScopedValue.where(LANGUAGE, "en-US").run(() -> {
                printLanguage("inner");
            });

            printLanguage("after inner");
        });

        printLanguage("after outer");
    }
}
```

Output:

```text
outside: unbound
outer: vi-VN
inner: en-US
after inner: vi-VN
after outer: unbound
```

```mermaid
flowchart TD
    A["No binding"] --> B["Outer run<br/>LANGUAGE = vi-VN"]
    B --> C["Inner run<br/>LANGUAGE = en-US"]
    C --> D["Inner ends<br/>returns to vi-VN"]
    D --> E["Outer ends<br/>unbound"]
```

**Rebinding is not `set()`:** inner code opens a new scope; it does not mutate the outer scope's binding. When the inner callback returns, the old binding automatically reappears. This property prevents forgetting to restore state as often happens with mutable thread-local data.

### 10.1. When the Inner Scope Throws an Exception

Even if the callback throws an error, stack unwinding restores the binding:

```java
// File: ExceptionRestoration.java
public class ExceptionRestoration {

    private static final ScopedValue<String> MARKER =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(MARKER, "outer").run(() -> {
            try {
                ScopedValue.where(MARKER, "inner").run(() -> {
                    throw new IllegalStateException("lab failure");
                });
            } catch (IllegalStateException expected) {
                System.out.println(MARKER.get()); // outer
            }
        });

        System.out.println(MARKER.isBound()); // false
    }
}
```

There is no need to call `MARKER.remove()` in a `finally` block. `run(…)` itself manages the binding's lifetime. Business errors still need handling according to application policy; `ScopedValue` only manages **context lifetime**.

## 11. `Carrier.run()`, `Carrier.call()`, and Multiple Simultaneous Bindings

`ScopedValue.where(key, value)` creates a `ScopedValue.Carrier`. From there:

- `run(Runnable)` runs a non-returning callback with the bindings applied to the current thread.
- `call(ScopedValue.CallableOp)` runs a value-returning callback; exceptions from the callback propagate out.
- `where(otherKey, value)` on a Carrier creates a **new Carrier** with an additional or replaced mapping for an existing key.
- `Carrier.get(key)` reads a **mapping on the Carrier**, unlike `key.get()` which reads the thread's binding. The two calls must not be conflated.

### 11.1. Binding Multiple Values

```java
// File: MultipleBindings.java
public class MultipleBindings {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    static String format() {
        return REQUEST_ID.get() + " / " + LOCALE.get();
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-8")
                .where(LOCALE, "vi-VN")
                .run(() -> {
                    System.out.println(format());
                });

        System.out.println(REQUEST_ID.isBound()); // false
        System.out.println(LOCALE.isBound()); // false
    }
}
```

Output inside the callback is `req-8 / vi-VN`. If a key was omitted from the chain and the callback attempts to call `get()` on it, it can still throw `NoSuchElementException`.

### 11.2. Returning a Result with `call(…)`

```java
// File: CallWithResult.java
public class CallWithResult {

    private static final ScopedValue<Integer> RATE =
            ScopedValue.newInstance();

    static int estimate(int base) {
        return base * RATE.get();
    }

    public static void main(String[] args) {
        int result = ScopedValue.where(RATE, 3)
                .call(() -> estimate(25));

        System.out.println(result); // 75
        System.out.println(RATE.isBound()); // false
    }
}
```

In practice, `call(…)` fits when you want to temporarily bind context and **return computed data**, instead of mutating a variable outside the callback.

### 11.3. Reading a Carrier Does Not Mean It Is Bound to the Thread

```java
// File: CarrierMapping.java
public class CarrierMapping {

    private static final ScopedValue<String> KEY =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.Carrier carrier =
                ScopedValue.where(KEY, "configured");

        System.out.println(carrier.get(KEY)); // configured
        System.out.println(KEY.isBound());    // false

        carrier.run(() -> {
            System.out.println(KEY.get()); // configured
        });

        System.out.println(KEY.isBound()); // false
    }
}
```

This is a vital distinction when debugging: the mapping exists in the `Carrier`, yet **the thread context has not changed before running the callback**. Carriers are immutable and thread-safe; calling `where(…)` produces a new carrier without modifying the old one.

## 12. Real-World Case: Request Context with Optional and Mandatory Fields

A multi-tenant application may need request ID, tenant ID, and locale. Instead of creating a separate key for each attribute and passing them through many methods, group them into an immutable record.

```java
// File: RequestContextDemo.java
import java.util.Objects;

public class RequestContextDemo {

    record RequestContext(String requestId,
                          String tenantId,
                          String locale) {

        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(locale, "locale");
            if (tenantId.isBlank()) {
                throw new IllegalArgumentException("Invalid tenant");
            }
        }
    }

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    static String optionalLocale() {
        return CURRENT.isBound()
                ? CURRENT.get().locale()
                : "vi-VN";
    }

    static String requiredTenant() {
        return CURRENT.orElseThrow(() ->
                new IllegalStateException(
                        "Missing mandatory request context"))
                .tenantId();
    }

    static void loadOrderSummary() {
        System.out.println(
                "tenant=" + requiredTenant() +
                ", locale=" + optionalLocale());
    }

    public static void main(String[] args) {
        System.out.println(optionalLocale()); // vi-VN

        RequestContext context =
                new RequestContext("req-25", "team-a", "en-US");

        ScopedValue.where(CURRENT, context).run(() -> {
            loadOrderSummary();
        });

        System.out.println(CURRENT.isBound()); // false
    }
}
```

Output:

```text
vi-VN
tenant=team-a, locale=en-US
false
```

**Why use a record?**

1. The context has a clear set of properties and verifiable invariants.
2. Bindings are designed as read-only data; records have no setters.
3. Scopes have fewer keys and are easier to maintain.
4. `requiredTenant()` still fails fast when context is missing rather than defaulting to a tenant that could expose data.

**However**, this code only demonstrates passing already-verified data: it does **not** perform authentication or authorization. Tenant IDs must be determined and authorized at the application boundary. Any tenant name sent by a client must never be trusted blindly.

### 12.1. Optional Context in Batch Jobs

A background job sometimes runs outside an HTTP request, so `CURRENT.isBound()` can be `false`. If the job only needs a display locale, a default is fine. But if the job reads tenant data, it must be bound to a valid tenant or have a separate API for multi-tenant administrative tasks; never fall back silently to a default value.

### 12.2. Avoiding a “God Context”

Do not stuff all configuration, database connections, repositories, transactions, tokens, and mutable caches into one huge `RequestContext`. Even in a record, nested components can be mutable objects. `ScopedValue` only guarantees that the binding does not change within the same scope; **it does not make bound objects immutable or thread-safe**.

## 13. The Current Thread vs. Every Other Thread

Java SE 25 defines `ScopedValue` bindings as **per-thread**. This applies to both platform threads and virtual threads according to `ScopedValue` semantics.

If a thread binds a key and starts another thread with `Thread.ofVirtual().start(…)`, do not expect the child thread to see the binding simply because it was started while the scope was active.

```java
// File: ThreadBoundary.java
public class ThreadBoundary {

    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args)
            throws InterruptedException {

        ScopedValue.where(REQUEST, "req-parent").run(() -> {
            System.out.println("parent=" + REQUEST.get());

            Thread worker = Thread.ofVirtual().start(() -> {
                System.out.println(
                        "worker bound=" + REQUEST.isBound());
            });

            try {
                worker.join();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(ex);
            }
        });
    }
}
```

Illustrative output:

```text
parent=req-parent
worker bound=false
```

**There is no implicit inheritance** with `Thread.start()`, `Executors.newVirtualThreadPerTaskExecutor()`, or a `CompletableFuture.supplyAsync(…)` running on an arbitrary executor. Avoid thinking of `ScopedValue` as a kind of `InheritableThreadLocal`.

### 13.1. When You Need to Explicitly Pass Context to an Independent Thread

Pass an **immutable value** via parameter or capture and open a new scope on the target thread:

```java
// File: ExplicitPropagation.java
public class ExplicitPropagation {

    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args)
            throws InterruptedException {

        ScopedValue.where(REQUEST, "req-parent").run(() -> {
            String id = REQUEST.get();

            Thread child = Thread.ofVirtual().start(() ->
                    ScopedValue.where(REQUEST, id).run(() -> {
                        System.out.println("child=" + REQUEST.get());
                    }));

            try {
                child.join();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(ex);
            }
        });
    }
}
```

From Java's perspective, that is a **new binding on the target thread**, not a default inheritance mechanism. Pass only valid context as needed, and do not pass sensitive data or mutable objects across uncontrolled boundaries.

### 13.2. Special Case: Structured Concurrency

The `StructuredTaskScope` API supports **inheriting scoped value bindings** under structured lifecycle conditions: the scope is opened while the parent binding is active, child tasks are forked inside the scope, and `join`/`close` follow API rules.

However, **Structured Concurrency is still in preview in JDK 25**. For content focused on stabilized knowledge, we do not require learners to enable preview flags or use that API to read `ScopedValue`. Keep the distinction clear:

- **ScopedValue (JEP 506): final** in JDK 25.
- **StructuredTaskScope / Structured Concurrency:** preview in JDK 25; if adopted in a modern project, verify the status and API of your **target JDK version**.

Do not assume every child thread inherits `ScopedValue` automatically just because `StructuredTaskScope` supports it in **one special case**.

## 14. How Does ScopedValue Differ from ThreadLocal and Optional?

### 14.1. Compared with `ThreadLocal`

| Criterion | `ScopedValue<T>` | `ThreadLocal<T>` |
|---|---|---|
| Primary goal | Pass data unidirectionally in a dynamic scope | Store per-thread state |
| Assigning a value | `where(…).run/call` creates a bounded binding | `set(…)` can change the value |
| End of scope | Automatically restores/unbinds | Must manage `remove()`/restoration |
| Reading when absent | `get()` throws an exception | `get()` typically returns `null` if there is no initial value |
| Default when missing | `orElse(…)` | Can use `withInitial(…)` |
| Nested override | Rebinding restores automatically | Must save/restore manually if using `set` |
| Relation to child threads | Per-thread; structured inheritance when supported by API | `InheritableThreadLocal` is a separate mechanism |
| Ideal data type | Read-only, immutable context | State requiring updates on the same thread |

`ThreadLocal` **does not automatically become legacy** just because `ScopedValue` is final. It still suits libraries and frameworks needing mutable per-thread state with proper cleanup routines. `ScopedValue` is better for **one-way transmission** of context that does not need mutation.

### 14.2. Compared with `Optional<T>`

`Optional` represents the presence or absence of a value as a regular Java object. `ScopedValue` represents a **per-thread, scoped binding**, not a container you pass around freely like `Optional`.

Familiar traps:

- `Optional.orElseGet(Supplier)` exists, whereas `ScopedValue.orElseGet` **does not**.
- No-arg `Optional.orElseThrow()` exists, whereas `ScopedValue.orElseThrow()` **does not** in Java 25.
- `Optional` does not normally contain `null`; `ScopedValue` **can be bound to `null`**.
- `Optional.isPresent()` checks the value inside the Optional; `ScopedValue.isBound()` checks whether a binding exists **on the current thread**.

Do not pick `ScopedValue` thinking it is “like a more global Optional”. They are very different abstractions.

## 15. JUnit Tests for Bound, Unbound, and Fallback States

To verify these contracts independently, you can use JUnit 5. The tests below require no JDK 25 preview features; only Java 25 source/target and the project's JUnit dependency.

```java
// File: ScopedValueAccessTest.java
import static org.junit.jupiter.api.Assertions.*;

import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ScopedValueAccessTest {

    private static final ScopedValue<String> KEY =
            ScopedValue.newInstance();

    @Test
    void unboundAccessors() {
        assertFalse(KEY.isBound());

        assertEquals("fallback", KEY.orElse("fallback"));

        assertThrows(NoSuchElementException.class,
                () -> KEY.get());

        assertThrows(IllegalStateException.class,
                () -> KEY.orElseThrow(
                        () -> new IllegalStateException("missing")));
    }

    @Test
    void boundAccessors() {
        ScopedValue.where(KEY, "present").run(() -> {
            assertTrue(KEY.isBound());
            assertEquals("present", KEY.get());
            assertEquals("present", KEY.orElse("fallback"));
            assertEquals("present", KEY.orElseThrow(
                    () -> new IllegalStateException("missing")));
        });

        assertFalse(KEY.isBound());
    }

    @Test
    void nullBindingIsStillBound() {
        ScopedValue.where(KEY, null).run(() -> {
            assertTrue(KEY.isBound());
            assertNull(KEY.get());
            assertNull(KEY.orElse("fallback"));
            assertNull(KEY.orElseThrow(
                    () -> new IllegalStateException("missing")));
        });
    }

    @Test
    void nestedBindingRestoresOuterValue() {
        ScopedValue.where(KEY, "outer").run(() -> {
            assertEquals("outer", KEY.get());

            ScopedValue.where(KEY, "inner").run(() -> {
                assertEquals("inner", KEY.get());
            });

            assertEquals("outer", KEY.get());
        });

        assertFalse(KEY.isBound());
    }

    @Test
    void exceptionDoesNotLeakBinding() {
        assertThrows(IllegalStateException.class,
                () -> ScopedValue.where(KEY, "temporary").run(() -> {
                    throw new IllegalStateException("boom");
                }));

        assertFalse(KEY.isBound());
    }
}
```

### 15.1. Why Separate These Test Cases?

`unboundAccessors()` verifies not only exceptions but also the **correct fallback**. `nullBindingIsStillBound()` distinguishes null from unbound—the detail people get wrong most often. `exceptionDoesNotLeakBinding()` verifies scope lifetime on exception paths, something manual mutable thread-local storage easily misses.

### 15.2. Multi-Threaded Testing

To test concurrency, start two separate threads, have each bind the same key to a different value, and assert each thread's result. **Do not share a mutable object as the value** without synchronization; a `ScopedValue` key having thread-specific bindings does not make the bound object itself thread-safe.

## 16. Designing APIs for Libraries or Services

When designing reusable Java APIs, **explicitly document** which context is mandatory and which is optional. Do not force clients to guess by inspecting `NoSuchElementException` stack traces.

Example helper API:

```java
// File: ContextAccess.java
import java.util.Objects;

public final class ContextAccess {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private ContextAccess() {}

    public static void withinRequest(
            String requestId,
            Runnable operation) {

        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(operation, "operation");

        ScopedValue.where(REQUEST_ID, requestId).run(operation);
    }

    public static String requiredRequestId() {
        return REQUEST_ID.orElseThrow(() ->
                new IllegalStateException(
                        "Operation requires request context"));
    }

    public static String optionalRequestId() {
        return REQUEST_ID.orElse("background");
    }
}
```

Caller:

```java
// File: ContextClient.java
public class ContextClient {
    public static void main(String[] args) {
        System.out.println(ContextAccess.optionalRequestId());

        ContextAccess.withinRequest("req-100", () -> {
            System.out.println(ContextAccess.requiredRequestId());
        });

        System.out.println(ContextAccess.optionalRequestId());
    }
}
```

Run when both files are in the same directory:

```bash
javac --release 25 ContextAccess.java ContextClient.java
java ContextClient
```

Output:

```text
background
req-100
background
```

This design keeps the key `private static final` and only exposes permitted operations. Any code able to read the key can access the value bound on the thread; hence **keys act as capabilities**, requiring careful consideration of access rights and API boundaries.

### 16.1. Do Not Use ScopedValue to Replace Authentication

A well-designed context API can carry an already-verified tenant or user, but **does not authenticate** the entity itself. Never bind `String userId` and treat it as proof of authorization. At the HTTP/message boundary, you still need authentication, authorization, validation, and policy-driven data sharing limits.

### 16.2. Prefer Immutable Values

The binding itself cannot be changed with `set()`, but if you bind an `ArrayList`, deeper methods can still mutate the list. For request contexts, prefer `record`, immutable collections, and value objects. If a context is shared with child tasks, API users must ensure values are immutable or all accesses are properly synchronized.

## 17. Common Pitfalls When Reading ScopedValue

| Symptom | Cause | Resolution |
|---|---|---|
| `get()` throws `NoSuchElementException` | Key is unbound on the current thread | Open a scope in the right place or use a fallback if allowed |
| `isBound() == false` despite creating a Carrier | Carrier only stores mappings without running `run`/`call` | Execute the callback inside the scope |
| `get() == null` while `isBound() == true` | Bound to null | Validate non-null at the boundary; do not confuse with unbound |
| `orElse("x")` still returns null | Key is bound to null | Handle bound-null explicitly or adjust design |
| `orElseThrow(…)` does not throw when value is null | Key is bound | Check `Objects.requireNonNull` if contract requires non-null |
| Cannot find `orElseGet(…)` | `ScopedValue` is not `Optional` | Use `isBound() ? get() : fallbackFactory()` |
| Compiler rejects `orElseThrow()` | Missing Supplier; JDK 25 API has no no-arg overload | Pass a supplier or use `get()` |
| `get()` fails after `where(…).run(…)` finishes | Scope has ended | Read only inside the callback or return data via `call(…)` |
| Nested scope reads unexpected outer value | Closest binding takes precedence | Verify rebind placement and callback boundaries |
| Background worker lacks context | Bindings are per-thread; executors do not auto-inherit | Pass values explicitly or use a supported context mechanism |
| Tracing lacks correlation despite bound request ID | `ScopedValue` does not replace MDC/OTel context | Configure your tracing framework's propagation |
| `ScopedValue` fails to compile | JDK/compiler source level is too old | Check `javac -version` and `--release 25` |
| JDK 24 preview code fails to compile | Preview API changed in final release | Use `ScopedValue.where(…).run/call` from Java 25 |
| Tests leak context to other cases | Code may use `ThreadLocal`/runner outside scope, or tests run on wrong threads | Check boundaries and framework cleanup; `ScopedValue` cleans up its own scopes |
| App gets an unclear default tenant | Using fallback for access control | Replace with fail-fast and boundary verification |

### 17.1. Troubleshooting `NoSuchElementException`

```mermaid
flowchart TD
    A["KEY.get() throws NoSuchElementException"] --> B{"Is KEY mandatory?"}
    B -- "No" --> C["orElse(fallback) or isBound()"]
    B -- "Yes" --> D["Check if caller invoked where(...).run/call"]
    D --> E{"Reading on the same thread/scope?"}
    E -- "No" --> F["Inspect executor, async boundary,<br/>context propagation"]
    E -- "Yes" --> G["Check if scope ended,<br/>or wrong key instance"]
    G --> H["orElseThrow with clear message<br/>+ contract tests"]
    C --> I["Verify fallback is safe,<br/>not masking security bugs"]
```

Another often-overlooked cause is **creating two distinct `ScopedValue` keys** with the same type and variable name in two classes. Calling `ScopedValue.newInstance()` twice creates two independent keys. Binding key A does not give key B a value on `get()`. Manage keys centrally through an API with proper visibility instead of re-instantiating them on each read.

## 18. Practice Exercises

### Exercise 1 — Observe State Before, During, and After a Scope

Create a key `ScopedValue<String> CODE`. Print `isBound()` and `orElse("none")` before the callback, inside `run(…)` bound to `"A"`, and after the callback. Record all three expected outputs and explain why `remove()` is unnecessary.

### Exercise 2 — Handling a Missing Request ID

Write two methods:

- `optionalRequestId()` returning `"background"` when unbound.
- `requiredRequestId()` throwing `IllegalStateException` with a clear message when unbound.

Run both methods outside and inside a scope, comparing outputs and exceptions.

### Exercise 3 — The Bound-Null Difference

Bind `null` to a `ScopedValue<String>`, then inspect `isBound()`, `get()`, `orElse("fallback")`, and `orElseThrow(…)`. Afterward, add a validation layer disallowing `null`.

### Exercise 4 — Nested Scopes

Bind `LOCALE = "vi-VN"`, then enter an inner scope with `LOCALE = "en-US"`. Print values at the three stages outer → inner → outer. Try throwing an exception in the inner scope and verify outer is still restored.

### Exercise 5 — Two Keys in One Carrier

Create `REQUEST_ID` and `TENANT_ID`. Chain `ScopedValue.where(REQUEST_ID, …).where(TENANT_ID, …).call(…)` to return a string combining both keys. Verify both keys are unbound after `call(…)`.

### Exercise 6 — Carrier Map vs. Thread Binding

Create `var carrier = ScopedValue.where(KEY, "x");`. Check `carrier.get(KEY)` and `KEY.isBound()` **before** calling `carrier.run(…)`. Explain why the results differ.

### Exercise 7 — Passing to a Virtual Thread

Bind a key on the main thread, start a thread with `Thread.ofVirtual().start(…)`, and check `isBound()`. Next, capture an immutable value from the outer scope and rebind it in the child thread. Document both outcomes and the trust boundaries to keep in mind.

### Exercise 8 — Fixing Misused Optional API Calls

Fix the invalid code:

```java
// Invalid: not Java 25 ScopedValue APIs.
String value = REQUEST_ID.orElseGet(() -> "background");
String required = REQUEST_ID.orElseThrow();
```

Corrected version:

```java
String value = REQUEST_ID.orElse("background");

String required = REQUEST_ID.orElseThrow(() ->
        new IllegalStateException("Missing request scope"));
```

### Exercise 9 — Designing a Safe Tenant Context

Design a record-based request context containing a verified tenant ID and an optional locale. When no scope exists, locale may use a default, while tenant must raise an error. Show where validation occurs and write tests covering unbound, bound-null, and bound-value states.

### Exercise 10 — Separating APIs from Framework Tracing

In a service using `ScopedValue` for request IDs, introducing a thread pool breaks trace correlation. Diagnose the root cause using thread boundaries and explain why simply adding `ScopedValue` **does not automatically configure OpenTelemetry/MDC**. Distinguish passing business request IDs from framework trace context propagation.

## 19. Completion Checklist

- [ ] Use JDK 25 and verify `ScopedValue` is final without `--enable-preview`.
- [ ] Create keys with `ScopedValue.newInstance()`, typically kept `private static final`.
- [ ] Bind using `ScopedValue.where(key, value).run/call`, never looking for `set()/remove()`.
- [ ] Understand that `get()` throws `NoSuchElementException` when the key is unbound.
- [ ] Use `isBound()` to check binding presence on the **current thread**.
- [ ] Use `orElse(T)` when a valid fallback exists, knowing the fallback argument is eagerly evaluated.
- [ ] Use `orElseThrow(Supplier)` for mandatory context with a clear error message.
- [ ] Do not confuse `ScopedValue.orElseThrow(Supplier)` with `Optional`'s no-arg `orElseThrow()`.
- [ ] Distinguish unbound, bound-null, and bound-value.
- [ ] Validate non-null when the contract requires it; avoid using `null` as an implicit state.
- [ ] Understand nested rebinding and scope restoration whether the callback succeeds or throws.
- [ ] Distinguish `Carrier.get(key)` from `key.get()` on a thread.
- [ ] Do not expect executors or standalone virtual threads to auto-inherit bindings.
- [ ] Distinguish final `ScopedValue` from preview Structured Concurrency in JDK 25.
- [ ] Never use a `"public"` or default tenant fallback if it affects authorization.
- [ ] Prefer immutable contexts and protect key visibility.
- [ ] Write JUnit tests for unbound, null binding, nested binding, and exception restoration.
- [ ] Do not treat `ScopedValue` as an automatic solution for tracing, logging MDC, authentication, or security.

## Official References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): goals, design, and official status of Scoped Values in JDK 25.
- [Java SE 25 — ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `newInstance()`, `get()`, `isBound()`, `orElse()`, `orElseThrow()`, and `where()`.
- [Java SE 25 — ScopedValue.Carrier API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `run()`, `call()`, `where()`, `get(key)`, immutable mappings, and lifecycle.
- [Java SE 25 — NoSuchElementException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/NoSuchElementException.html): exception thrown when reading an unbound key.
- [Java SE 25 — ThreadLocal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html): comparison with mutable per-thread state goals.
- [Java SE 25 — Optional](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Optional.html): contrasting `Optional.orElseGet()` and `Optional.orElseThrow()`.
- [JDK 25 — Release Notes](https://openjdk.org/projects/jdk/25): context on stable vs. preview APIs when upgrading JDKs.

## Conclusion

**Reading a `ScopedValue` properly is more than just calling `get()`.** You must know whether a binding is active on the current thread and scope, whether a bound value can be `null`, and whether missing data allows a default or must be treated as an error. In Java 25, the four core tools are **`get()` for mandatory paths**, **`isBound()` for branching**, **`orElse(…)` for valid fallbacks**, and **`orElseThrow(…)` for fail-fast clarity**.

Combined with `ScopedValue.where(…).run/call`, you get a way to pass context without lengthening parameter lists, with short lifetimes and automatic post-callback restoration. Still, context belongs to a specific thread and scope, does not cross arbitrary executors automatically, does not make objects immutable, and does not replace authentication or tracing systems. Mastering **unbound / bound-null / bound-value**, choosing fallbacks by business contract, and testing error paths form the foundation for using `ScopedValue` safely in modern Java applications.
