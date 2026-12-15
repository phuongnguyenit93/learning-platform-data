# Reading Bindings with `get`, `isBound`, `orElse`, and `orElseThrow`

> **Updated November 29, 2026.** `ScopedValue<T>` appeared in **Java 24** as a **fourth preview** ([JEP 487](https://openjdk.org/jeps/487)). Starting in **Java 25 (JEP 506)**, Scoped Values became an **official API**, and remain present in **JDK 26–27**. This lesson uses the stable syntax on **JDK 25 LTS and later**, **without** needing `--enable-preview`. Older preview syntax is mentioned only to help identify code that needs upgrading; non-LTS Java 24 should not be chosen as the foundation for new projects unless special constraints apply.

## 1. Context: What Is a Binding and Why Must It Be Read Properly?

Suppose an application processes a request across several layers: controller → service → repository → logger. A value such as **request ID**, **tenant ID**, or observability context needs to be passed down to methods deep in the call stack. It could be passed via explicit parameters, but doing so sometimes forces intermediate methods to accept data they do not actually use.

`ScopedValue` enables passing **one-way read-only context** to methods invoked inside a **dynamic scope**, without adding extra parameters to every intermediate layer.

```text
Request handler
  └─ ScopedValue.where(REQUEST_ID, "req-42").run(...)
       ├─ service()
       │    └─ audit() ──► REQUEST_ID.get() == "req-42"
       └─ repository()
            └─ log() ────► REQUEST_ID.get() == "req-42"
  └─ after run(...): REQUEST_ID returns to unbound
```

**Distinguishing two concepts:**

- **`ScopedValue<T>` is the key** used for lookup; created via `ScopedValue.newInstance()`. The key is usually held in a `private static final` field.
- **A binding** is the **key → value** mapping during an execution span and for the **current thread**. It is established when executing `ScopedValue.where(key, value).run(...)` or `.call(...)`, not by mutating the contents of the key itself.

The methods `get()`, `isBound()`, `orElse(T)`, and `orElseThrow(Supplier)` all **read the current binding** of that key on the running thread. They **do not** create a new binding, wait for other tasks, or read globally from a shared data table.

### Learning Objectives

After this lesson, you will be able to:

1. Choose accurately among **`get`**, **`isBound`**, **`orElse`**, and **`orElseThrow`** based on the business contract.
2. Distinguish **unbound**, **bound to a normal value**, and **bound to `null`**.
3. Use `where(...).run/call` to create bindings, and understand nested **rebind** and automatic restoration on scope exit, even when exceptions occur.
4. Design request contexts with minimal mutable state, clear access boundaries, and thorough testing.
5. Distinguish **Scoped Values (official since Java 25)** from **Structured Concurrency (still preview in JDK 27)** when sharing bindings across threads.

## 2. API Table: Four Ways to Read a Binding

The following signatures belong to `java.lang.ScopedValue<T>` in the [Java SE 25 Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), and continue to exist in [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html).

| Method | If **bound** | If **unbound** | When to use |
|---|---|---|---|
| `T get()` | Returns the current value. | Throws **`NoSuchElementException`**. | Binding is **mandatory**; a missing binding is a programming or configuration bug. |
| `boolean isBound()` | `true`, even if the bound value is `null`. | `false`. | You need to know **whether a binding exists**, not just its value. |
| `T orElse(T other)` | Returns the bound value, **ignoring** `other`. | Returns `other`. | **Optional** context with a clear fallback. |
| `<X extends Throwable> T orElseThrow(Supplier<? extends X>) throws X` | Returns the bound value, **without calling the supplier**. | Calls the supplier to create and throw an exception of type `X`. | You need a **domain-meaningful exception type** when a binding is missing. |

Example:

```java
private static final ScopedValue<String> TRACE_ID = ScopedValue.newInstance();

String id = TRACE_ID.get(); // requires bound; if unbound, throws NoSuchElementException
boolean available = TRACE_ID.isBound();
String label = TRACE_ID.orElse("no-trace");
String required = TRACE_ID.orElseThrow(
        () -> new IllegalStateException("Missing trace ID"));
```

These are **isolated statements** demonstrating the signatures. If executed when `TRACE_ID` is unbound, the `get()` line will throw an exception before reaching subsequent lines. The complete program below demonstrates testing each branch.

### Important Note: `orElse` Is Not Like `Optional.ofNullable(...).orElse(...)`

**A binding can hold `null`.** While `ScopedValue.where(TRACE_ID, (String) null).run(...)` is executing:

| Read call | Result |
|---|---|
| `TRACE_ID.isBound()` | `true` |
| `TRACE_ID.get()` | `null` |
| `TRACE_ID.orElse("fallback")` | **`null`**, not `"fallback"` |
| `TRACE_ID.orElseThrow(() -> new IllegalStateException())` | **`null`**, no exception thrown |

The fallback condition is **having no binding**, **not "the value is null."** To guarantee a **non-null** value, validate explicitly and avoid binding `null` at the context-creation boundary, for example by using `Objects.requireNonNull(value)` before `where(...)`.

## 3. Creating a Binding Before Reading: `newInstance`, `where`, `run`, and `call`

Create a key:

```java
private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();
```

When newly created, the key is **unbound for all threads**. To bind it for a block of work:

```java
ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    System.out.println(REQUEST_ID.isBound()); // true
    System.out.println(REQUEST_ID.get());     // req-42
});

System.out.println(REQUEST_ID.isBound());     // false (if previously unbound)
```

`ScopedValue.where(...)` creates a `ScopedValue.Carrier` representing the key → value mapping. The binding only **takes effect during execution** of `Carrier.run(Runnable)` or `Carrier.call(CallableOp)`, and inside deeper methods called from there; merely creating a `Carrier` without calling `run/call` **does not** activate the binding.

Two options:

| Call | Result | When to use |
|---|---|---|
| `ScopedValue.where(KEY, value).run(() -> { ... })` | Executes an action without returning a result. | Logging, processing a request that does not return directly from the scope. |
| `ScopedValue.where(KEY, value).call(() -> expression)` | Returns the result computed by the lambda; can propagate valid exceptions. | Computing a response/result or calling code with checked exceptions. |

```java
String message = ScopedValue.where(REQUEST_ID, "req-42")
        .call(() -> "Processing " + REQUEST_ID.get());

System.out.println(message); // Processing req-42
```

You can bind **multiple keys at once**, convenient for request ID and tenant ID:

```java
ScopedValue.where(REQUEST_ID, "req-42")
        .where(TENANT_ID, "tenant-a")
        .run(() -> handleRequest());
```

The code above assumes `TENANT_ID` is an already-declared `ScopedValue<String>` and `handleRequest()` is an application method. Anywhere with access to the keys and **within the dynamic scope** can read the values. Once the scope exits, previous bindings are restored.

### A Binding Is Not an Arbitrarily Mutable Global Variable

- `ScopedValue` **has no `set` or `remove` methods** like `ThreadLocal`.
- Child code wanting a different value must create a **nested scope** with `where(...).run/call` (*rebinding*).
- When the nested scope exits, the outer binding reappears; when the outer scope exits, the key reverts to its prior state.
- If an exception is thrown out of `run/call`, binding restoration still occurs according to the scope structure; there is no need to write `finally` to call `remove()` for the ScopedValue itself.

## 4. Complete Example: Every Read Method, Rebinding, `null`, and Cleanup

Create the file **`ScopedReadDemo.java`** (UTF-8):

```java
import java.util.NoSuchElementException;

public final class ScopedReadDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();

    static void show(String label) {
        System.out.println(label + ": bound=" + REQUEST_ID.isBound()
                + ", value=" + REQUEST_ID.orElse("guest"));
    }

    static String requireRequestId() {
        return REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Missing request ID"));
    }

    static void service() {
        show("service");
        System.out.println("tenant=" + TENANT_ID.orElse("public"));
        System.out.println("required=" + requireRequestId());
    }

    public static void main(String[] args) {
        show("outside");

        try {
            REQUEST_ID.get();
        } catch (NoSuchElementException ex) {
            System.out.println("unbound get -> "
                    + ex.getClass().getSimpleName());
        }

        try {
            requireRequestId();
        } catch (IllegalStateException ex) {
            System.out.println("unbound orElseThrow -> "
                    + ex.getClass().getSimpleName());
        }

        ScopedValue.where(REQUEST_ID, "req-42")
                .where(TENANT_ID, "shop-a")
                .run(() -> {
                    show("outer");
                    service();
                    ScopedValue.where(REQUEST_ID, "req-inner")
                            .run(() -> show("inner"));
                    show("restored outer");
                });

        show("after run");

        ScopedValue.where(REQUEST_ID, (String) null).run(() -> {
            System.out.println("null bound=" + REQUEST_ID.isBound());
            System.out.println("null get=" + REQUEST_ID.get());
            System.out.println("null orElse="
                    + REQUEST_ID.orElse("fallback"));
            System.out.println("null orElseThrow="
                    + REQUEST_ID.orElseThrow(
                            () -> new IllegalStateException("unbound")));
        });

        try {
            ScopedValue.where(REQUEST_ID, "req-failed").run(() -> {
                show("before failure");
                throw new IllegalStateException("simulated");
            });
        } catch (IllegalStateException ex) {
            System.out.println("caught=" + ex.getMessage());
        }

        show("after failure");
    }
}
```

Run on **JDK 25 LTS and later** (no preview needed):

```bash
java -version
javac -version
javac --release 25 ScopedReadDemo.java
java ScopedReadDemo
```

Output:

```text
outside: bound=false, value=guest
unbound get -> NoSuchElementException
unbound orElseThrow -> IllegalStateException
outer: bound=true, value=req-42
service: bound=true, value=req-42
tenant=shop-a
required=req-42
inner: bound=true, value=req-inner
restored outer: bound=true, value=req-42
after run: bound=false, value=guest
null bound=true
null get=null
null orElse=null
null orElseThrow=null
before failure: bound=true, value=req-failed
caught=simulated
after failure: bound=false, value=guest
```

**Analysis:** before `run(...)`, `REQUEST_ID` is unbound; in the outer scope, both keys are bound; in the inner scope, only `REQUEST_ID` is **rebound** and `TENANT_ID` retains its old value; after the inner scope, control returns to the outer scope; after the outer scope, it returns to unbound. When bound to `null`, all four read methods follow the rule of **bound with a null value**. In the exception-throwing section, the binding is also restored.

## 5. Choosing the Right Read Method by Usage Contract

There is no single "best method for all cases." The choice depends on whether the **context is mandatory or optional**, and how errors should be reported.

### 5.1. `get()` for Pre-Established Mandatory Assumptions

```java
static String currentRequestId() {
    return REQUEST_ID.get();
}
```

Suitable when the method is called **only inside a request scope**, and a missing binding indicates the program violated its contract. `get()` avoids fallback handling or constructing a custom exception, though it throws **`NoSuchElementException`**, not `IllegalStateException` or `NullPointerException`, when the key is unbound.

**Do not** write:

```java
// INCORRECT understanding: get never waits for another thread to bind it.
String id = REQUEST_ID.get(); // outside where(...).run(...) -> error
```

If a function might be called **outside** a request scope (e.g., from a scheduler, CLI, or background job), consider `orElse` or `orElseThrow` to state the policy clearly.

### 5.2. `isBound()` to Detect Binding State

```java
static void auditIfAvailable() {
    if (REQUEST_ID.isBound()) {
        System.out.println("trace=" + REQUEST_ID.get());
    } else {
        System.out.println("trace=unavailable");
    }
}
```

This technique makes sense when **the existence of a binding** is what needs checking. On the same thread and without exiting or changing dynamic scope between the two calls, `isBound()` indicates that `get()` can be called without throwing **`NoSuchElementException` for being unbound**. However, the returned value **can still be `null`**. If you require a non-null string, enforce data constraints separately.

Do not use `isBound()` as a "lock" to synchronize multiple threads or guess global state: each thread has its own current binding.

### 5.3. `orElse(other)` for Simple Defaults

```java
static String traceLabel() {
    return REQUEST_ID.orElse("no-trace");
}
```

Well-suited for **optional values** such as log labels, locale preferences, or request IDs with a fallback. When bound, the bound value always wins. When unbound, `"no-trace"` is used.

**Note on argument eagerness:** `orElse(T other)` accepts a **value**, not a `Supplier`. Therefore:

```java
String value = REQUEST_ID.orElse(expensiveDefault());
```

`expensiveDefault()` is evaluated **before** calling `orElse`, even when `REQUEST_ID` is bound. If the fallback is costly, use an explicit conditional:

```java
String value = REQUEST_ID.isBound()
        ? REQUEST_ID.get()
        : expensiveDefault();
```

Here `expensiveDefault()` is an illustrative function that must be defined by the application. If `null` can be bound, this approach also returns `null` when bound, matching the binding semantics.

### 5.4. `orElseThrow(exceptionSupplier)` for Meaningful Business Errors

```java
static String requireTenant() {
    return TENANT_ID.orElseThrow(
            () -> new IllegalStateException("Tenant context is missing"));
}
```

The advantage is that the error clearly states the cause: the code required a tenant context that the caller failed to establish. The `Supplier` is called **only when unbound**; avoid expensive computations or side effects inside the supplier when its sole purpose is constructing the exception.

The generic signature supports throwing **checked exceptions**:

```java
static String requiredToken() throws java.io.IOException {
    return REQUEST_ID.orElseThrow(
            () -> new java.io.IOException("Missing token binding"));
}
```

Here the example only illustrates the **ability to throw a checked exception**; it does not recommend placing sensitive tokens in a widely accessible key. The method declares `throws IOException` because when unbound, the supplier constructs an `IOException`. When bound, the method returns the value **without invoking the supplier**.

| Intent | Preferred choice |
|---|---|
| Binding is a precondition guaranteed by the caller | `get()`; treat unbound as a programming error |
| Must distinguish "bound to null" from "unbound" | `isBound()` followed by `get()` when needed |
| Use a precomputed default when unbound | `orElse(defaultValue)` |
| Missing binding is a specific error with clear description | `orElseThrow(() -> new ...Exception(...))` |
| Value may be bound but must not be null | Validate at input via `Objects.requireNonNull(value)` before `where`, or validate after reading |

## 6. Real-World Case: Immutable Request Context

A strong pattern for an application using many virtual threads is creating an **immutable record** holding the fields tied to the same request, then binding that record to a single `ScopedValue`. This groups related fields into a meaningful unit and avoids maintaining unnecessary extra keys.

Create the file **`RequestContextDemo.java`**:

```java
import java.util.Objects;

public final class RequestContextDemo {
    record RequestContext(String requestId, String tenantId) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            if (requestId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("Context must not be blank");
            }
        }
    }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    static String persistOrder(String orderCode) {
        RequestContext ctx = CONTEXT.orElseThrow(
                () -> new IllegalStateException("No request context"));
        return "[" + ctx.tenantId() + "] order=" + orderCode
                + " trace=" + ctx.requestId();
    }

    static void handle(String requestId, String tenantId, String orderCode) {
        var ctx = new RequestContext(requestId, tenantId);
        ScopedValue.where(CONTEXT, ctx).run(() -> {
            System.out.println(persistOrder(orderCode));
        });
    }

    public static void main(String[] args) {
        handle("req-100", "shop-a", "A01");
        System.out.println("context still bound=" + CONTEXT.isBound());
    }
}
```

Run:

```bash
javac --release 25 RequestContextDemo.java
java RequestContextDemo
```

Output:

```text
[shop-a] order=A01 trace=req-100
context still bound=false
```

Design points to preserve:

- **Construct context at the trust boundary** after validating the request and identifying the tenant. A binding does not replace **authentication/authorization**: a value read from a user-supplied header does not automatically become a trusted identity.
- **Keep the key `private static final`:** only code with access to the key reference can read the binding. Do not expose the key to libraries that do not need it.
- **Keep the bound value immutable:** the record contains `String`s and no internal mutable data structures. If a record contains a `Map` or `List`, create an unmodifiable copy rather than assuming `final` fields automatically make the inner contents immutable.
- **Do not log secrets:** request ID is an example of observability data; if context holds tokens, passwords, or sensitive identifiers, apply proper data-security policies.
- **Do not let context outlive its scope:** do not return a callback scheduled to run after `run(...)` completes and expect it to still read the old request's binding.

## 7. Per-Thread Binding: Does It Propagate Automatically to Other Virtual Threads?

`ScopedValue` **reads the binding of the current thread**, not a global value. A binding on thread A does not implicitly take effect on thread B merely because both hold a reference to the key.

For example, two independent threads can bind the **same key** to two different values without interfering with each other:

```java
private static final ScopedValue<String> REGION =
        ScopedValue.newInstance();

// Thread A
ScopedValue.where(REGION, "hcm").run(() -> process());

// Thread B (in another independent task)
ScopedValue.where(REGION, "hn").run(() -> process());
```

`process()` is an application method reading `REGION.get()`; the two snippets are **conceptual examples**, not a standalone runnable Java file. In each thread, the value comes from the binding within its own dynamic scope.

### Do Not Expect Automatic Inheritance in Arbitrary Threads

Do not assume:

```java
ScopedValue.where(REGION, "hcm").run(() -> {
    Thread.ofVirtual().start(() -> {
        // Do not assume REGION.get() == "hcm".
        // A virtual thread started this way does not receive the binding automatically.
    });
});
```

**Virtual threads are an official API since Java 21**, yet manually starting a virtual thread via `Thread.ofVirtual().start(...)` or submitting work to an `ExecutorService` **does not automatically propagate** every ScopedValue binding from the submitting thread to the executing thread. If you need that data in another thread without relying on preview APIs, **pass the data explicitly** to the task and rebind it inside the task when appropriate.

### Inheriting Bindings via Structured Concurrency

`StructuredTaskScope` supports structured **ScopedValue binding inheritance**: when the scope is opened, the owner's current bindings are captured; subtasks forked with `fork` inside the scope inherit those bindings. Child threads must finish before the parent completely exits the scope, so the parent binding never disappears while a subtask still depends on it.

However, distinguish **two stability levels**:

| Capability | Status as of November 29, 2026 | How to apply |
|---|---|---|
| `ScopedValue`, `where`, `get`, `isBound`, `orElse`, `orElseThrow` | **Official since Java 25**; still applies on JDK 27. | Main code in this lesson runs with `javac --release 25`, no preview needed. |
| Virtual threads (`Thread.ofVirtual`, virtual thread executor) | **Official since Java 21**. | Stable to use; you must explicitly handle how context is passed between tasks. |
| `StructuredTaskScope` | **Still preview on JDK 27**, JEP 533; API signatures have changed across multiple JDKs. | Use only when `--enable-preview` is acceptable and tested on the exact JDK version. |

This lesson intentionally omits a preview `StructuredTaskScope` example from the `--release 25` non-preview programs. If your application uses Structured Concurrency, check the Javadoc for the **exact JDK you compile with**, and ensure shared values are **immutable or properly synchronized**. Inheriting a reference to an object **does not make that object thread-safe**.

## 8. Comparing `ScopedValue` with `ThreadLocal` and Parameter Passing

There is no need to convert every program using parameters or `ThreadLocal` to `ScopedValue`. The goal is to choose the model with the best-fitting **lifecycle, access control, and mutability**.

| Aspect | Explicit parameter passing | `ScopedValue` | `ThreadLocal` |
|---|---|---|---|
| How it is read | Via method parameters. | Via key `get`, `orElse`, ... within dynamic scope. | `ThreadLocal.get()` per thread. |
| How values are supplied | Pass arguments at each call site. | `where(key, value).run/call` creates a scoped binding. | `set(value)` on the current thread. |
| Modification in child functions | Depends on object/parameter design; does not necessarily alter caller parameters. | **No `set`**; can perform **nested rebinding** for a narrower dynamic scope. | Any child function with a reference to the key can call `set` and mutate the current thread's state. |
| Cleanup | Follows object/parameter lifetime. | Binding auto-restores on exit from `run/call`, even on exceptions. | Requires managing `remove`/`finally` or timely cleanup. |
| Observability | Visible in signatures, easy for static analysis. | Depends on having the key and being inside the right dynamic scope. | Depends on thread-local state; can be hard to track if threads are reused. |
| Cross-thread inheritance | Only when explicitly passing arguments. | Structured inheritance via `StructuredTaskScope` (currently still preview). | `InheritableThreadLocal` has its own rules, not equivalent to structured inheritance. |
| When to prefer | Core business data that APIs should display explicitly. | Read-only context passed across many layers with clear entry/exit lifecycle. | Mutable thread-local state needed in well-evaluated cases. |

`ScopedValue` is typically suited for **one-way transmission** of context data: caller binds → child functions read. It is not an absolute replacement for **method parameters**, **state variables**, **transaction managers**, or **authorization mechanisms**. If a function must change data so that the caller sees the update, use return values, synchronized objects, or another abstraction; do not attribute a `set` capability to ScopedValue that it does not have.

### Lifecycle Must Be Bounded to a Request/Operation

In a multi-request server, create the `ScopedValue` key **once** but bind it **differently per request**:

```text
Key REQUEST_ID (static final)
  ├─ Request A: where(REQUEST_ID, "A").run(...) ──► "A"
  ├─ Request B: where(REQUEST_ID, "B").run(...) ──► "B"
  └─ Outside both run scopes                     ──► unbound
```

Do not create a new key at every log statement and expect other layers to know that key; `ScopedValue` is a **lookup identifier**, and readers must use the **exact same key instance**. At the same time, do not keep a **binding** alive indefinitely in a background task: doing so forfeits the benefits of a bounded lifecycle.

## 9. Test Matrix for the Four Read Methods

The following cases should be included in unit tests when writing a library or application using `ScopedValue`:

| Input / state on **current thread** | `get()` | `isBound()` | `orElse("fallback")` | `orElseThrow(() -> custom)` |
|---|---|---|---|---|
| No binding | Throws `NoSuchElementException` | `false` | `"fallback"` | Throws `custom` created by supplier |
| Bound `"A"` | `"A"` | `true` | `"A"` | `"A"`; supplier **does not run** |
| Bound `""` (empty string) | `""` | `true` | `""` | `""` |
| Bound `null` | `null` | **`true`** | **`null`** | **`null`**, does not throw |
| Rebind from `"A"` to `"B"` in nested scope | `"B"` | `true` | `"B"` | `"B"` |
| After `"B"` scope exits while outer `"A"` remains open | `"A"` | `true` | `"A"` | `"A"` |
| After outer scope exits when previously unbound | Throws `NoSuchElementException` | `false` | `"fallback"` | Throws `custom` |

### Testing Laziness of `orElseThrow`

To guarantee the supplier is not invoked when bound, you can use an `AtomicInteger` in a short test:

```java
import java.util.concurrent.atomic.AtomicInteger;

static void checkSupplierIsLazy() {
    ScopedValue<String> key = ScopedValue.newInstance();
    AtomicInteger calls = new AtomicInteger();

    ScopedValue.where(key, "ok").run(() -> {
        String value = key.orElseThrow(() -> {
            calls.incrementAndGet();
            return new IllegalStateException("Should not be called");
        });
        if (!"ok".equals(value)) {
            throw new AssertionError("Wrong value");
        }
    });

    if (calls.get() != 0) {
        throw new AssertionError("Supplier ran for a bound key");
    }
}
```

This is a **test helper method**, meant to be placed in a class and invoked from a test runner. `AtomicInteger` here only verifies the supplier call count, **not** state intended to be shared across threads in production.

### Testing Scope Exit on Errors

```java
ScopedValue<String> key = ScopedValue.newInstance();
try {
    ScopedValue.where(key, "working").run(() -> {
        if (!key.isBound()) throw new AssertionError();
        throw new IllegalArgumentException("bad input");
    });
} catch (IllegalArgumentException expected) {
    // Handle business error in the example only.
}
if (key.isBound()) throw new AssertionError("Binding leaked");
```

This pattern checks an important invariant: exceptions **do not** leave a dangling binding after `run` exits. If the application uses multiple nested scopes, also test **restoring the outer scope's binding**.

### Common Misconceptions

| Symptom / assumption | Why is it wrong? | Fix |
|---|---|---|
| "`get()` returns `null` when unbound." | `get` throws `NoSuchElementException` if unbound. | Use `orElse`, `orElseThrow`, or check `isBound`. |
| "`isBound() == true` means there is a non-null string." | It can be bound to `null`. | Check for null separately or validate before binding. |
| "`orElse("guest")` uses guest if bound to null." | The fallback is used **only when unbound**. | Define the needed null semantics; avoid automatically treating null as missing binding. |
| "`orElseThrow(...)` always runs the supplier." | The supplier runs only if unbound. | Use it for exceptions needed when a binding is missing; do not rely on supplier side effects. |
| "`ScopedValue.where(...)` immediately updates the thread." | `where` creates a carrier; the binding takes effect when `run/call` executes. | Wrap all processing requiring the context inside `run` or `call`. |
| "Values in `ScopedValue` are strictly immutable." | The binding has no `set`, **but the referenced object can still be mutable**. | Prefer immutable records/data, or synchronize if mutable objects are genuinely shared. |
| "Plain virtual threads automatically inherit every binding." | There is no automatic inheritance rule for arbitrary threads. | Pass context explicitly or use version-appropriate `StructuredTaskScope` if preview is acceptable. |
| "Java 24's Scoped Values are still preview on JDK 25+." | JEP 506 standardized the API starting in Java 25. | Use the stable JDK 25+ API without adding `--enable-preview` just for Scoped Values. |

## 10. From Java 24 Preview to Actively Maintained JDKs

| Environment | Scoped Values Status | Sensible Current Usage |
|---|---|---|
| **JDK 24** | **JEP 487 — Fourth Preview** | Only when historical code needs testing specifically on JDK 24; compile with `javac --enable-preview --release 24 ...` and run `java --enable-preview ...`. Do not treat preview designs as cross-version stability contracts. |
| **JDK 25 LTS** | **JEP 506 — Final** | Compile `javac --release 25 ...`, run `java ...`. No preview flag needed for `ScopedValue`. |
| **JDK 26, 27** | `ScopedValue` remains a **standard API** | Keep `--release 25` if a Java 25 binary/API baseline is needed; check support policies and test application runtime. |
| **JDK 21 LTS** | No **official ScopedValue API** yet (only an older preview existed) | If targeting Java 21 without preview, use explicit parameter passing or `ThreadLocal` properly; do not put Java 25 final `ScopedValue` into code targeting `--release 21`. |

**Upgrade note:** the read methods `get`, `isBound`, `orElse`, and `orElseThrow` retain stable names and semantics in the JDK 25–27 Javadoc, yet you **cannot** use `--release 24` to build a Java 24 preview-compatible artifact from a program depending on the final Java 25 API. Always compile and test on the exact **minimum runtime** committed to.

An upgrade evaluation must also look beyond `ScopedValue`: if the application combines Structured Concurrency, `StructuredTaskScope` **remains preview on JDK 27** and requires a separate API/flag upgrade plan. The finalization of **Stream Gatherers** and **Class-File API** in Java 24, or improvements to virtual threads, AOT, and post-quantum cryptography, **do not** alter the semantics of reading a ScopedValue binding.

## 11. Self-Check Exercises

1. Given `ScopedValue<String> key = ScopedValue.newInstance();`, which method would you use if a missing binding must throw `IllegalStateException("Missing tenant")` instead of `NoSuchElementException`?
2. In `ScopedValue.where(key, null).run(...)`, does `key.isBound()` return `false`? What does `key.orElse("fallback")` return? Explain.
3. Write a function `currentLanguage()` that returns `"vi"` when the key is unbound, and returns the bound value when bound.
4. Use nested `where(key, "outer").run(...)` and `where(key, "inner").run(...)` to demonstrate that `get` always returns the **nearest** binding in the dynamic scope.
5. Try throwing an exception inside the inner scope and check the binding upon returning to outer and after outer completes. Is calling `remove` necessary?
6. Write a test proving `orElseThrow` **does not invoke the supplier when bound** but does invoke it when unbound; pay attention to distinguishing the supplier's exception from `get`'s `NoSuchElementException`.
7. Why does a `private static final ScopedValue<Map<String,Object>>` key **not** automatically make the `Map`'s contents immutable or thread-safe?
8. Should an application creating a virtual thread with `Thread.ofVirtual().start(...)` blindly call `key.get()` inside that thread? If not, what ways of propagating context fit a Java 25 LTS baseline?
9. When a library still targets Java 21 LTS, can you use the official `ScopedValue` from Java 25 by adding `--enable-preview` without raising the baseline? Why or why not?

## 12. Official Documentation

- [Oracle — `ScopedValue` API, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): contract for `get`, `isBound`, `orElse`, `orElseThrow`, binding, rebinding, null, and per-thread behavior.
- [Oracle — `ScopedValue` API, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): verification that the four methods continue to apply on current JDKs.
- [Oracle — `ScopedValue.Carrier`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): usage of `run`, `call`, multiple bindings, and scope properties.
- [Oracle — Scoped Values, Java SE 25 Core Libraries](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): overview guide and path to the final JEP.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms Scoped Values became a standard feature under [JEP 506](https://openjdk.org/jeps/506).
- [Oracle — JDK 24 Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html): confirms JEP 487, Scoped Values **Fourth Preview** in Java 24.
- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): historical source for Java 24, not a guide for preview usage on newer JDKs.
- [Oracle — `StructuredTaskScope`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): governs ScopedValue inheritance into subtasks; note this is a **preview** API, distinct from final `ScopedValue`.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): distinguishes stable virtual threads from structured inheritance still tied to Structured Concurrency preview.

**Key takeaway:** The four read methods inspect **the current binding on the thread**, not a global value. `get()` returns the value or throws `NoSuchElementException` if unbound; `isBound()` checks only whether a binding exists; `orElse(default)` falls back only when **unbound**; `orElseThrow(supplier)` creates an exception only when **unbound**. **Bound to `null` is still bound.** Starting in **JDK 25**, these APIs are official and usable without preview; design short scopes, trusted contexts, and limit shared mutable data.
