# Binding Lifetime and Context Restoration After Leaving Scope

## 1. Why Does the Lifecycle of `ScopedValue` Matter?

In a Java application, details such as the current tenant, request correlation ID, processing session, or read-only configuration often need to be used by many methods called deep in the call stack. Passing a `RequestContext` object through every parameter list can force many intermediate methods to accept data they never use themselves. Storing values in a global variable or attaching data arbitrarily to a thread without lifecycle management increases the risk of **context leakage between two requests**.

**`ScopedValue` (JEP 506) became an official API in Java 25**. It creates a key of type `ScopedValue<T>` and lets you bind a value to that key **for the execution duration of a defined block of work**. When that block finishes—even via an exception—the value automatically reverts to the prior binding, or becomes **unbound** if there was none beforehand.

The lesson **“Binding Lifetime and Context Restoration After Leaving Scope”** belongs to the **ScopedValue** chapter in the **JAVA_VERSION_JAVA25** module. The module covers Java 25 capabilities still applicable in modern Java: compact source files, module imports, flexible constructor bodies, `ScopedValue`, KDF API, AOT cache, JFR observability, and JDK upgrade evaluation. This lesson focuses on **dynamic scope, binding/rebinding, and context restoration** rather than teaching preview concurrency APIs.

### After This Lesson, You Will Be Able To

1. Distinguish a **`ScopedValue` key**, a **bound value**, a **`Carrier`**, and an **active binding**.
2. Use the official Java 25 APIs: `ScopedValue.newInstance()`, `where(...).run(...)`, `where(...).call(...)`, `get()`, `isBound()`, and `orElse(...)`.
3. Accurately predict state before, during, and after `run`/`call`, including when nested scopes rebind the same key.
4. Explain the restoration mechanism on early returns or when a method throws an exception.
5. Check out-of-scope read errors, passing tasks to other threads, and reusing a created `Carrier`.
6. Design unidirectional context, prefer immutable data, and know when to use explicit parameters or `ThreadLocal`.
7. Write JUnit 5 tests verifying **no binding remains** after the scope exits.

**Prerequisites:** JDK 25 or a compiler/runtime supporting official `java.lang.ScopedValue`; compile with `javac --release 25`. The primary examples **do not require `--enable-preview`**. Do not use obsolete preview API patterns from Java 21–24 such as `ScopedValue.runWhere(...)` or `ScopedValue.callWhere(...)`.

## 2. Three Concepts to Distinguish

| Concept | Example | Meaning |
|---|---|---|
| **`ScopedValue<T>` key** | `private static final ScopedValue<String> TENANT = ScopedValue.newInstance();` | Identity object where authorized code can read context; the key itself starts with no binding |
| **`ScopedValue.Carrier`** | `ScopedValue.where(TENANT, "north")` | Planned mapping `TENANT -> "north"`; immutable, does not bind to the thread yet |
| **Active binding** | `carrier.run(() -> process())` | While `process()` and synchronous callees run, `TENANT.get()` resolves to the bound value on the current thread |

A common mistake:

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

void incorrect() {
    ScopedValue.where(TENANT, "north"); // Only creates a Carrier; runs nothing.
    System.out.println(TENANT.get());  // NoSuchElementException if previously unbound.
}
```

The right way:

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

void correct() {
    ScopedValue.where(TENANT, "north").run(() -> {
        System.out.println(TENANT.get()); // north
    });
    System.out.println(TENANT.isBound()); // false if previously unbound
}
```

`where` is **not like** `ThreadLocal.set`: it does not store a value onto a thread immediately when called. A `Carrier` describes which bindings a job should run with; `run` or `call` executes that job inside a dynamic scope.

### 2.1. Dynamic Scope vs. Lexical Scope

*Lexical scope* depends on where variables are declared in source code. A `ScopedValue`'s *dynamic scope* depends on the **actual chain of method calls occurring while the binding remains active**:

```mermaid
sequenceDiagram
    participant Caller as runRequest()
    participant Carrier as ScopedValue.Carrier
    participant Service as handle()
    participant Repo as load()
    Caller->>Carrier: where(CONTEXT, ctx).run(...)
    Note over Carrier,Repo: Binding is active on the current thread
    Carrier->>Service: handle()
    Service->>Repo: load()
    Repo-->>Service: CONTEXT.get() = ctx
    Service-->>Carrier: return
    Carrier-->>Caller: run completes
    Note over Caller: Reverts to previous binding or unbound
```

A `private static final` key can live for the application's entire lifetime, whereas a per-request binding does **not** live for that lifetime. That is the core distinction preventing one request's data from carrying over into the next.

### 2.2. Current Java 25 APIs

| API | Effect | Key Points |
|---|---|---|
| `ScopedValue.newInstance()` | Creates a new, initially unbound key | Typically declared `private static final` |
| `ScopedValue.where(key, value)` | Creates an immutable `Carrier` with one mapping | **Does not start the binding yet** |
| `carrier.where(key2, value2)` | Creates a new `Carrier` with an added/replaced mapping | Does not modify the old `Carrier` |
| `carrier.run(Runnable)` | Runs a void task | Automatically restores binding afterward |
| `carrier.call(CallableOp<R,X>)` | Runs a task with a return value or checked exception | Returns result/propagates exception and restores |
| `key.get()` | Reads the active binding | Throws `NoSuchElementException` if unbound |
| `key.isBound()` | Checks whether a binding exists | Separates state check from value |
| `key.orElse(defaultValue)` | Reads binding or returns fallback if unbound | Does not create a new binding |
| `key.orElseThrow(supplier)` | Reads or throws a caller-chosen exception | Ideal when context is mandatory |

**Note on `null`:** `where(key, null)` is allowed by the API, so “bound” does not necessarily mean “`get()` is non-null”. In business code, avoid binding null: use non-null immutable objects and express missing state via `isBound()` or meaningful exceptions. Most examples in this lesson keep values non-null to avoid ambiguity.

## 3. Normal Lifecycle: Before — During — After

A complete single-key demo:

```java
// File: ScopeLifecycle.java (Java 25)
public final class ScopeLifecycle {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    private static void logRequest() {
        System.out.println("callee sees: " + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        System.out.println("before: " + REQUEST_ID.isBound());

        ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
            System.out.println("inside: " + REQUEST_ID.get());
            logRequest();
        });

        System.out.println("after: " + REQUEST_ID.isBound());
        System.out.println("fallback: " + REQUEST_ID.orElse("no-request"));
    }
}
```

Run on JDK 25:

```bash
javac --release 25 ScopeLifecycle.java
java ScopeLifecycle
```

Expected output:

```text
before: false
inside: req-42
callee sees: req-42
after: false
fallback: no-request
```

Timeline view:

```text
t0     REQUEST_ID is unbound                     -> isBound() = false
t1     where(...) creates a Carrier              -> still unbound
t2     carrier.run(...) starts                   -> binding req-42 is established
t3     main -> lambda -> logRequest()            -> get() = req-42
t4     lambda completes                          -> binding is removed
t5     code after run(...)                       -> isBound() = false
```

Binding restoration is an **API guarantee**: there is no need to call `remove()`, `clear()`, or set `REQUEST_ID` to null at the end of a scope. In fact, there is no `ScopedValue.set(...)` counterpart to `ThreadLocal.set(...)` allowing code deep in the stack to arbitrarily overwrite the current scope's value.

### 3.1. `run` Returns Nothing, `call` Returns a Result

When the task needs to return a value:

```java
public final class CallExample {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    private static String createResult() {
        return "processed:" + REQUEST_ID.get();
    }

    public static void main(String[] args) {
        String result = ScopedValue.where(REQUEST_ID, "req-43")
            .call(CallExample::createResult);

        System.out.println(result);                 // processed:req-43
        System.out.println(REQUEST_ID.isBound());    // false
    }
}
```

`call` is a method on `ScopedValue.Carrier`, **not** directly on the `ScopedValue` key. `CallableOp` represents a value-returning operation that may throw checked exceptions, unlike `run`'s `Runnable`.

### 3.2. Fallback or Fail-Fast?

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

static String optionalTenantLabel() {
    return TENANT.orElse("public");
}

static String requiredTenant() {
    return TENANT.orElseThrow(
        () -> new IllegalStateException("Missing tenant in scope"));
}
```

For operations *not needing a tenant*, a fallback is reasonable. When tenant is a security/data-routing requirement, **never silently pick a default tenant**: throw an exception with a clear diagnostic message. `get()` when unbound throws `NoSuchElementException`; `orElseThrow` lets you embed business meaning in the error.

## 4. Nested Scopes: Nearest Binding Takes Precedence

A key can be rebound in an inner dynamic scope. The new binding **shadows** the outer scope's binding while the inner scope is active; when the inner scope ends, the outer binding is **accurately restored**.

```java
// File: NestedScopes.java
public final class NestedScopes {
    private static final ScopedValue<String> REGION =
        ScopedValue.newInstance();

    private static void show(String point) {
        System.out.println(point + " = " + REGION.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REGION, "outer").run(() -> {
            show("outer-before");

            ScopedValue.where(REGION, "inner").run(() -> {
                show("inner");
            });

            show("outer-after");
        });

        System.out.println("after-all = " + REGION.isBound());
    }
}
```

Output:

```text
outer-before = outer
inner = inner
outer-after = outer
after-all = false
```

Visualized:

```mermaid
flowchart TB
    A["Unbound"] --> B["Outer: REGION=outer"]
    B --> C["Inner: REGION=inner"]
    C --> D["Exit inner: reverts to REGION=outer"]
    D --> E["Exit outer: reverts to unbound"]
```

The word *rebind* does not mean mutating the value inside a `ScopedValue` object. It simply establishes a new binding in a **narrower** scope.

### 4.1. Shadowing Does Not Mutate the Parent

If the child scope calls a deep method, that method only sees `inner`. Yet once the child scope ends, the parent still sees `outer`. Code in the child cannot execute a “set global context” command to force the outer binding to become `inner`.

This is very helpful for impersonated internal requests, sub-workers running alternate-tenant tasks, or tests needing to temporarily override a correlation ID.

### 4.2. Do Not Confuse Value and Reference

`ScopedValue` holds a **reference to a value**; it does not freeze the entire object graph. If you bind an `ArrayList` and a child method mutates the list's contents, the parent still observes changes to that same object even after the nested binding is removed. **Restoring a binding** does not undo mutations inside the referenced object.

Therefore, prefer `record`, `String`, and immutable values or snapshots (`List.copyOf(...)`) for context. When sharing across threads, use immutable context or synchronize access according to concurrency rules.

## 5. Multiple Keys and Immutable `Carrier`

A request often carries multiple metadata fields. Multiple keys can be bound in **one** dynamic scope:

```java
// File: MultipleBindings.java
public final class MultipleBindings {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
    private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        var carrier = ScopedValue.where(REQUEST_ID, "req-101")
            .where(TENANT, "tenant-a");

        System.out.println(REQUEST_ID.isBound()); // false
        System.out.println(TENANT.isBound());     // false

        carrier.run(() -> {
            System.out.println(REQUEST_ID.get()); // req-101
            System.out.println(TENANT.get());     // tenant-a
        });

        System.out.println(REQUEST_ID.isBound()); // false
        System.out.println(TENANT.isBound());     // false
    }
}
```

**Two rules:**

- `where(...).where(...)` creates an immutable `Carrier` containing multiple mappings; actual bindings appear only during `run`/`call` execution.
- Bindings within the same `Carrier` are established simultaneously for the operation and restored together when it ends. If a key was already bound in an outer scope, it returns to that outer value; if previously unbound, it becomes unbound again.

### 5.1. `Carrier.where` Creates a New Instance Without Modifying the Old One

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();

static void demonstrate() {
    var base = ScopedValue.where(TENANT, "alpha");
    var override = base.where(TENANT, "beta");

    System.out.println(base.get(TENANT));     // alpha: mapping in Carrier
    System.out.println(override.get(TENANT)); // beta: mapping in Carrier
    System.out.println(TENANT.isBound());     // false: before run/call
}
```

`Carrier.get(key)` and `ScopedValue.get()` are **two different operations**: `Carrier.get` reads a mapping stored inside the `Carrier` object; `TENANT.get()` reads the binding active on the running thread. Before `run`/`call`, only the `Carrier` holds the mapping.

### 5.2. Avoid Overusing Too Many Keys

The JDK 25 specification notes that the per-thread lookup cache for scoped values is small; alternating across too many keys can degrade cache effectiveness. For business contexts that carry multiple fields with the same lifetime, wrapping them in a `record RequestContext(...)` and binding **one key** is usually easier to maintain and control.

## 6. Binding Restoration on Early Return or Exception

A major advantage of `ScopedValue` over manually managed `ThreadLocal` is **never worrying about forgetting `remove()` in a `finally` block** to terminate context. The API structures lifetime directly: exiting `run`/`call` ends that scope's bindings.

### 6.1. Early Return Still Restores

```java
// File: EarlyExit.java
public final class EarlyExit {
    private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

    private static void process(boolean skip) {
        ScopedValue.where(REQUEST, "req-early").run(() -> {
            if (skip) {
                System.out.println("skip: " + REQUEST.get());
                return; // Only exits the Runnable.
            }
            System.out.println("process: " + REQUEST.get());
        });

        System.out.println("after run: " + REQUEST.isBound());
    }

    public static void main(String[] args) {
        process(true);  // skip, after run: false
        process(false); // process, after run: false
    }
}
```

Regardless of which branch exits the lambda, the binding is automatically removed upon completion. If an outer binding exists for the same key, the inner operation **restores the outer value** rather than unbinding it completely.

### 6.2. Runtime Exceptions Propagate While Bindings Still Restore

```java
// File: ExceptionCleanup.java
public final class ExceptionCleanup {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        try {
            ScopedValue.where(REQUEST_ID, "req-error").run(() -> {
                System.out.println("before error: " + REQUEST_ID.get());
                throw new IllegalStateException("simulated processing error");
            });
        } catch (IllegalStateException expected) {
            System.out.println("caught: " + expected.getMessage());
        }

        System.out.println("isBound after catch: " + REQUEST_ID.isBound());
    }
}
```

Expected output:

```text
before error: req-error
caught: simulated processing error
isBound after catch: false
```

Sequence: error occurs inside lambda → `run` terminates abnormally and **restores the scope** → exception propagates to the outer `catch`. Therefore, the outer `catch` must not assume `REQUEST_ID.get()` is still valid if the key was unbound beforehand.

**Exceptions are not swallowed.** `ScopedValue` only manages context lifetime; it does not log, retry, roll back databases, or handle business errors on its own.

### 6.3. Checked Exceptions via `call`

`ScopedValue.Carrier.call` takes a `ScopedValue.CallableOp`, which can declare checked exceptions. Example:

```java
// File: CheckedFailure.java
import java.io.IOException;

public final class CheckedFailure {
    private static final ScopedValue<String> OPERATION =
        ScopedValue.newInstance();

    private static String load(String filename) throws IOException {
        return ScopedValue.where(OPERATION, "read-" + filename).call(() -> {
            if (filename.isBlank()) {
                throw new IOException("Blank filename");
            }
            return "loaded:" + OPERATION.get();
        });
    }

    public static void main(String[] args) {
        try {
            load("");
        } catch (IOException expected) {
            System.out.println(expected.getMessage());
        }
        System.out.println(OPERATION.isBound()); // false
    }
}
```

`call` returns a value on success, throws the checked exception on failure, and **either way** restores the previous binding. Unlike `run(Runnable)`, `call` is the right choice for operations that return values or throw checked exceptions.

### 6.4. Failure in an Inner Scope Preserves the Outer Binding

```java
// File: NestedFailure.java
public final class NestedFailure {
    private static final ScopedValue<String> USER = ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(USER, "outer-user").run(() -> {
            try {
                ScopedValue.where(USER, "temporary-user").run(() -> {
                    System.out.println(USER.get()); // temporary-user
                    throw new IllegalArgumentException("fail inner");
                });
            } catch (IllegalArgumentException expected) {
                System.out.println(USER.get()); // outer-user
            }
        });

        System.out.println(USER.isBound()); // false
    }
}
```

In the `catch` **inside the outer scope**, the key is back to `outer-user`. Outside the entire outer scope, the key becomes unbound. This commonly arises when an inner operation temporarily switches context to invoke another service that might fail.

### 6.5. No Automatic “Data Rollback”

`ScopedValue` restores the **key → reference association**, not every side effect performed during the operation:

| Effect Inside Scope | Reverted Automatically on Scope Exit? |
|---|---|
| `ScopedValue` binding | **Yes**: unbound or previous binding |
| Local variables in calling code | Not automatically changed |
| Field mutations inside bound object | **No**; mutable objects keep changes |
| File/database writes | **No**; requires separate transactions/compensation |
| Sent HTTP requests or messages | **No**; side effect has already occurred |
| Emitted logs/spans | **No**; logs/telemetry have independent lifecycles |

Never treat “exiting scope” as proof that business data rolled back or external resources closed. Continue using `try-with-resources`, transactions, and proper cleanup mechanisms.

## 7. Reading Context Out of Scope: Unbound vs. Null

Every newly created `ScopedValue` is **unbound** until an operation establishes a binding for the current thread. After the operation exits, the binding reverts to its prior state.

### 7.1. `get()` Throws If Unbound

```java
// File: UnboundAccess.java
import java.util.NoSuchElementException;

public final class UnboundAccess {
    private static final ScopedValue<String> ID = ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(ID.isBound()); // false
        System.out.println(ID.orElse("anonymous")); // anonymous

        try {
            System.out.println(ID.get());
            throw new AssertionError("Should not reach here");
        } catch (NoSuchElementException expected) {
            System.out.println("No active binding");
        }
    }
}
```

`get()` does not return an assumed default value or `null` when **unbound**. `NoSuchElementException` accurately signals “not inside a dynamic scope binding this key”.

If a key **was bound to `null`**, then `isBound()` is `true` and `get()` returns `null`. That is why `get() == null` must not be used to check whether a key is bound.

### 7.2. Choosing Read Mechanisms by Contract

| Scenario | Recommendation |
|---|---|
| Code inside a scope where context is mandatory | `get()` or `orElseThrow(...)` |
| Code that may run both outside and inside a request | `isBound()` before reading, or `orElse(default)` |
| Missing context is a security/logic error | `orElseThrow(() -> new IllegalStateException(...))` |
| Context is a clear field/parameter passable directly | Prefer method parameters; `ScopedValue` is unnecessary |

For tenant identifiers or authorization context, avoid falling back to a default tenant that lets code process user data under the wrong scope. Values must be **validated at the boundary** before binding for trusted methods to consume.

### 7.3. `Carrier` Is Not a Permanent “Active Binding Snapshot”

A previously constructed `Carrier` can be reused to run a **new** operation:

```java
private static final ScopedValue<String> LABEL = ScopedValue.newInstance();

static void carrierCanBeReused() {
    var carrier = ScopedValue.where(LABEL, "task-A");

    carrier.run(() -> System.out.println(LABEL.get())); // task-A
    System.out.println(LABEL.isBound());                // false

    carrier.run(() -> System.out.println(LABEL.get())); // task-A
    System.out.println(LABEL.isBound());                // false
}
```

A `Carrier` is an immutable mapping, not an active thread-resident context. **Each `run`/`call` starts a fresh dynamic scope.** If the value references a mutable object, both runs share that object; hence prefer immutable data, especially when a `Carrier` is reused concurrently.

## 8. You Cannot “Preserve a Scope” by Returning a Callback to Run Later

A lambda closes over the **key**, not over the thread's dynamic binding. If you create a callback inside a scope, return it outside, and invoke it after the scope has ended, the callback will not see the old value.

```java
// File: DelayedWork.java
public final class DelayedWork {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        Runnable later = ScopedValue.where(REQUEST_ID, "req-once")
            .call(() -> (Runnable) () ->
                System.out.println(REQUEST_ID.orElse("unbound")));

        later.run(); // unbound, not req-once
    }
}
```

Reason: `REQUEST_ID` is a key, not a local variable holding `"req-once"`. The binding is only valid while `call` is running. When `later.run()` executes, no old binding remains to read.

If an asynchronous task needs context, **take an immutable data snapshot** while still inside the scope and **create a new binding when the task executes**:

```java
// Short illustration, assuming REQUEST_ID is a valid ScopedValue<String>:
String snapshot = REQUEST_ID.get(); // Called while still in scope.
Runnable later = () ->
    ScopedValue.where(REQUEST_ID, snapshot)
        .run(() -> processWithCurrentRequest());

// later only has the binding while the Runnable is executing.
```

The snippet above fits inside a class defining `REQUEST_ID` and `processWithCurrentRequest()`; it is not a standalone Java file. The snapshot is an explicit value with clear provenance, not “automatic ThreadLocal propagation”. Retain only information genuinely permitted to cross task boundaries, avoiding mutable objects or sensitive data that becomes stale by execution time.

## 9. Threads, Virtual Threads, and Inheritance Limits

### 9.1. Per-Thread Bindings, Not Global Variables

When two threads share a `static final` key, each thread maintains its own binding without overwriting the other:

```text
Thread A: where(TENANT, "A").run(...) -> TENANT.get() = "A"
Thread B: where(TENANT, "B").run(...) -> TENANT.get() = "B"
After each run on each thread         -> reverts to each thread's prior binding
```

This isolation comes from **binding structure**, not from `ScopedValue` making mutable objects thread-safe. If both threads bind the same mutable object, mutating it still requires standard synchronization.

### 9.2. New Threads and Standard Executors Do Not Auto-Inherit Bindings

Do not assume `new Thread(...)`, `Thread.ofVirtual()`, `Executors.newSingleThreadExecutor()`, or `CompletableFuture.supplyAsync(...)` automatically inherits the submitting thread's binding. The API rule is **per-thread** binding; inheritance only has specific guarantees under appropriate structured constructs, never unconditional implicit forwarding to arbitrary threads.

A JDK 25 demo **using no preview APIs**:

```java
// File: ExecutorBoundary.java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ExecutorBoundary {
    private static final ScopedValue<String> CORRELATION =
        ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        try (ExecutorService pool = Executors.newSingleThreadExecutor()) {
            String observed = ScopedValue.where(CORRELATION, "req-900")
                .call(() -> pool.submit(
                    () -> CORRELATION.orElse("no-binding")
                ).get());

            System.out.println(observed); // no-binding
            System.out.println(CORRELATION.isBound()); // false
        }
    }
}
```

The worker code reads the fallback because the worker thread does not share the submitting thread's dynamic binding. Sharing the same static key is not enough to populate a value on the worker.

### 9.3. Explicit Propagation: Pass a Snapshot and Rebind in the Worker

When you control task submission, pass context explicitly:

```java
// File: ExplicitPropagation.java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ExplicitPropagation {
    private static final ScopedValue<String> CORRELATION =
        ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        try (ExecutorService pool = Executors.newSingleThreadExecutor()) {
            String result = ScopedValue.where(CORRELATION, "req-901")
                .call(() -> {
                    String snapshot = CORRELATION.get();
                    return pool.submit(() ->
                        ScopedValue.where(CORRELATION, snapshot)
                            .call(() -> "worker:" + CORRELATION.get())
                    ).get();
                });

            System.out.println(result); // worker:req-901
            System.out.println(CORRELATION.isBound()); // false
        }
    }
}
```

On the worker thread, the **new** binding exists only during the worker's `call` and is removed immediately upon completion. This code uses neither `InheritableThreadLocal` nor preview flags. In production, verify whether the snapshot is an immutable DTO, whether its validity/authorization still holds, and avoid passing expired information to delayed tasks.

### 9.4. Inheritance via Structured Concurrency: Version-Specific Limits

The Java 25 Javadoc notes that `ScopedValue` bindings can be **inherited by subtasks in `StructuredTaskScope`**: bindings are captured when opening the task scope and threads forked inside inherit them, while structure guarantees subtasks finish before the parent exits the scope.

However, **`StructuredTaskScope` is a *preview* API in Java 25 (JEP 505)**. Following the guideline to teach stabilized and currently applicable knowledge, this lesson **does not use preview code for core exercises** and does not recommend enabling `--enable-preview` just to demo `ScopedValue`. On newer JDKs, check the **exact Javadoc of that release** instead of copying `StructuredTaskScope` syntax from an older preview round.

Keep the two cases distinct:

- `ScopedValue` applies only within the current thread and dynamic scope; arbitrary executors **do not automatically inherit**.
- Only when a structured concurrency API **is supported by your runtime** and guarantees binding transfer do subtasks conforming to scope boundaries inherit per that contract.

### 9.5. Do Not Make Assumptions About Logging/Tracing

`ScopedValue` does not automatically replace distributed tracing or push correlation IDs into SLF4J MDC, HTTP headers, OpenTelemetry spans, or JFR events. Connecting them requires intentional adapters/instrumentation. **Restoring a ScopedValue binding** does not mean loggers or tracers were cleaned up if those libraries maintain separate contexts.

## 10. Practical Example: A Read-Only Per-Request Context

A solid pattern is building an immutable object at the boundary, binding it strictly for the request's execution, letting service/repository code read needed details, and letting the binding end automatically.

### 10.1. Self-Contained Java 25 Example

```java
// File: RequestFlow.java
import java.util.Objects;

public final class RequestFlow {
    record RequestContext(String requestId, String tenantId) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            if (requestId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("IDs must not be blank");
            }
        }
    }

    private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

    private static String repositoryLayer() {
        var ctx = CONTEXT.orElseThrow(
            () -> new IllegalStateException("Missing request context"));
        return "report:" + ctx.tenantId() + ":" + ctx.requestId();
    }

    private static String serviceLayer() {
        return repositoryLayer(); // Does not need context as a parameter.
    }

    static String handle(String requestId, String tenantId) {
        var context = new RequestContext(requestId, tenantId);
        return ScopedValue.where(CONTEXT, context)
            .call(RequestFlow::serviceLayer);
    }

    public static void main(String[] args) {
        System.out.println(handle("request-A", "tenant-A"));
        System.out.println(CONTEXT.isBound());

        System.out.println(handle("request-B", "tenant-B"));
        System.out.println(CONTEXT.isBound());
    }
}
```

Illustrative output:

```text
report:tenant-A:request-A
false
report:tenant-B:request-B
false
```

In this example, both requests run **sequentially on the same thread**. Once the first `handle` returns, the binding reverts to unbound. Hence, the second `handle` cannot accidentally inherit the prior request ID or tenant.

The essence of this pattern is passing **immutable context** unidirectionally to callees. If code needs to update business data, return results explicitly or write through components with proper contracts; do not misuse `ScopedValue` as a mutable global variable.

### 10.2. Where to Open and Close the Scope

```mermaid
flowchart TD
    A[Receive command / HTTP request] --> B[Verify identity and metadata]
    B --> C[Build immutable RequestContext]
    C --> D["where(CONTEXT, ctx).call(...)"]
    D --> E[Handler / Controller]
    E --> F[Service]
    F --> G[Repository or client]
    D --> H[Exit operation: restore binding]
```

Bindings should open at a boundary with a **clear** lifetime. Do not open a new scope inside every method just to “keep context alive”. Nested rebinding is useful when intentionally changing context temporarily, provided tenant or access rights are verified beforehand.

### 10.3. Trust and Security Considerations

`ScopedValue` is neither an authentication mechanism nor a security isolation boundary. If a user can supply `tenantId`, **authenticate and authorize** before constructing the context; the binding only carries already-accepted data to trusted code.

Keys should generally be `private static final`. Code with access to the key can read the binding and create a new nested binding, though it cannot alter the outer scope's existing binding. Never treat nested rebinding as an automatic way to change system permissions.

Avoid putting tokens, passwords, or sensitive data into logs/JFR merely because a context object holds them. For trace correlation, pick safe identifiers and configure observability policies separately.

## 11. Comparison with Still-Supported `ThreadLocal`

`ThreadLocal` was not removed in Java 25. However, for **read-only context during a single execution**, it requires programmers to guarantee cleanup themselves.

```java
// ThreadLocal example: manual scope cleanup on completion.
private static final ThreadLocal<String> REQUEST = new ThreadLocal<>();

static void handleWithThreadLocal() {
    REQUEST.set("request-A");
    try {
        doWork();
    } finally {
        REQUEST.remove();
    }
}
```

If `finally` is omitted and the thread is reused in a pool, the old context can persist into the next turn. With nested `set(...)`, calling `remove()` does not restore the outer value; you must save and restore the prior value by hand.

| Property | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Primary purpose | Pass context unidirectionally in a dynamic scope | Store per-thread state |
| Setting value | `where(...).run/call` | `set(...)` |
| Changing current value directly | No `set`; rebinding via nested scope | Yes |
| Termination | Reverts automatically to prior binding | Needs manual `remove`/restore |
| Nested binding | Built-in and restored automatically | Must implement restore logic manually |
| Standard thread pool | Does not auto-inherit binding | `ThreadLocal` typically does not auto-inherit either |
| Shared mutable value | Still requires immutability/synchronization | Still requires it |
| Best used when | Read-only request/operation context | Per-thread mutable state or library-managed lifecycles |

In systems using logging MDC, transaction managers, security contexts, or OpenTelemetry, frameworks may manage their own lifecycles. Do not replace them wholesale with `ScopedValue` without understanding framework contracts, especially across async boundaries.

## 12. Regression Testing with JUnit Jupiter

A good test asserts that **after exiting the scope the context is restored**, not just the value inside the scope.

```java
// File: ScopedValueLifetimeTest.java
import static org.junit.jupiter.api.Assertions.*;

import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ScopedValueLifetimeTest {
    private static final ScopedValue<String> TRACE =
        ScopedValue.newInstance();

    @Test
    void existsOnlyDuringRun() {
        assertFalse(TRACE.isBound());

        ScopedValue.where(TRACE, "trace-A").run(() -> {
            assertTrue(TRACE.isBound());
            assertEquals("trace-A", TRACE.get());
        });

        assertFalse(TRACE.isBound());
        assertEquals("no-trace", TRACE.orElse("no-trace"));
    }

    @Test
    void nestedScopeRestoresOuter() {
        ScopedValue.where(TRACE, "outer").run(() -> {
            assertEquals("outer", TRACE.get());

            ScopedValue.where(TRACE, "inner").run(() -> {
                assertEquals("inner", TRACE.get());
            });

            assertEquals("outer", TRACE.get());
        });

        assertFalse(TRACE.isBound());
    }

    @Test
    void exceptionStillRestoresBinding() {
        assertThrows(IllegalStateException.class, () ->
            ScopedValue.where(TRACE, "failed").run(() -> {
                assertEquals("failed", TRACE.get());
                throw new IllegalStateException("boom");
            })
        );

        assertFalse(TRACE.isBound());
    }

    @Test
    void creatingCarrierDoesNotBindCurrentThread() {
        var carrier = ScopedValue.where(TRACE, "prepared");

        assertFalse(TRACE.isBound());
        assertEquals("prepared", carrier.get(TRACE));

        carrier.run(() -> assertEquals("prepared", TRACE.get()));
        assertFalse(TRACE.isBound());
    }

    @Test
    void getFailsWhenUnbound() {
        assertFalse(TRACE.isBound());
        assertThrows(NoSuchElementException.class, TRACE::get);
    }

    @Test
    void callReturnsResultAndRestores() {
        String result = ScopedValue.where(TRACE, "value")
            .call(() -> "[" + TRACE.get() + "]");

        assertEquals("[value]", result);
        assertFalse(TRACE.isBound());
    }
}
```

These tests use only official Java 25 `ScopedValue` APIs and need no `--enable-preview`. Your project needs JUnit 5/Jupiter dependencies and an appropriate test runner configured. Sharing the same `static final` key across multiple tests does not share bindings across threads: bindings are per-thread. However, **other** global mutable data still needs isolation if tests run in parallel.

If you want to use only JDK 25, you can run the standalone files from sections 3, 4, and 6:

```bash
javac --release 25 ScopeLifecycle.java NestedScopes.java ExceptionCleanup.java
java ScopeLifecycle
java NestedScopes
java ExceptionCleanup
```

Each file must be created matching its example; do not put multiple differently named `public class` declarations in the same file.

## 13. Diagnosing Incorrect Context Reads

| Symptom | Likely Cause | Solution |
|---|---|---|
| `NoSuchElementException` from `get()` | Key is unbound at call site | Place operation inside `where(...).run/call`; use `orElseThrow` when needed |
| Called `where` yet `isBound()` is still false | `where` only creates a `Carrier` | Execute `run` or `call` |
| Key is unbound after `run` | Expected behavior if no outer binding existed | Do not treat the key as global storage |
| Reads outer value after nested scope | Restoration working per contract | Distinguish “restore” from “set” |
| `get()` returns null while `isBound()` is true | Active binding has value `null` | Avoid null; use validated immutable context |
| Returned callback loses context when invoked later | Original scope has ended | Snapshot data and rebind when the callback runs |
| Worker in `ExecutorService` lacks context | Bindings do not cross executors automatically | Explicit propagation via `where(...).call` in worker |
| Context object changed value after scope | Mutable object shared by reference | Use records/snapshots/synchronization |
| Outer `catch` does not see failed binding | `run/call` restored before propagating error | Log inside the scope or return error/context explicitly |
| `ScopedValue.runWhere` does not exist | Copied obsolete preview API | Use `ScopedValue.where(key, value).run(...)` |
| Preview enabled despite using only `ScopedValue` | Configuration carried over from older preview JDK | Remove the flag for stable JDK 25 |
| MDC lacks request ID while `ScopedValue` has it | No adapter connecting the two systems | Configure logging/tracing integration and cleanup separately |

### Diagnostic Flow

```mermaid
flowchart TD
    A["ScopedValue.get fails or wrong"] --> B{"Inside run/call?"}
    B -->|No| C["Bind at boundary then call methods in scope"]
    B -->|Yes| D{"On a different thread?"}
    D -->|Yes| E["Snapshot/rebind in worker or use matching concurrency contract"]
    D -->|No| F{"Nested rebind on same key?"}
    F -->|Yes| G["Reads nearest binding, verify outer restore"]
    F -->|No| H["Check key identity and actual method invoked"]
    C --> I["Assert before / inside / after"]
    E --> I
    G --> I
    H --> I
```

## 14. Capstone Practice and Acceptance Criteria

### Assignment

Build a program handling two sequential requests on the same thread using `record RequestContext(requestId, tenantId)` and `ScopedValue<RequestContext>`:

1. Request A has `request-a`/`tenant-a`.
2. A deeper service reads the context via `get()` without passing parameters down the call chain.
3. Open an inner scope temporarily binding a `tenant-override` context, intentionally throw an exception, and catch it in the outer scope.
4. In the outer scope after `catch`, assert the tenant is still `tenant-a`.
5. After A finishes, assert the key is unbound.
6. Request B has `request-b`/`tenant-b` and does not see A.
7. Create a callback inside B, invoke it **after B completes**, and explain why the key is unbound.
8. Submit a task to a standard executor, confirm the worker does not auto-inherit the binding; pass an immutable snapshot and rebind explicitly.

Expected checks:

```text
Java compiler/runtime: 25.x
ScopedValue JEP 506 final: YES
--enable-preview: NOT REQUIRED

Before A: false
Inside A: tenant-a
Inside nested: tenant-override
After inner exception, still in A: tenant-a
After A: false
Inside B: tenant-b
After B: false
Delayed callback: unbound
Executor without propagation: unbound
Executor with explicit binding: request-b
After worker task: original worker binding restored
```

This is a **sample output template**, not output from an actual execution. In a real application, never allow overriding tenant/identity solely because code can open a nested scope; authorization must be enforced separately.

### Checklist

| Criterion | Evidence |
|---|---|
| Key clearly defined | `private static final ScopedValue<RequestContext>` |
| Bound properly | `ScopedValue.where(...).run/call`, no `runWhere` |
| Inside scope | `isBound()==true`, `get()` equals bound value |
| After normal scope | Binding restored or unbound |
| After exception | Exception not swallowed and binding restored |
| Inner scope | Inner value present only during inner operation |
| Context data | Immutable `record`/snapshot, not implicitly safe with mutable references |
| Delayed callback/task | Understands why it does not carry dynamic binding automatically |
| Executor | Rebinds in worker if explicit propagation is needed |
| Logging/tracing | Does not assume `ScopedValue` syncs with MDC/spans |
| Testing | Assertions before, inside, and **after** operation |
| Java 25 API | No dependency on preview features or removed syntax |

## 15. Official References and Applicability Scope

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): goals, rebinding, and final status in Java 25.
- [Java SE 25 — `java.lang.ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `get`, `isBound`, `orElse`, `orElseThrow`, and per-thread bindings.
- [Java SE 25 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): immutable mappings, `run`/`call`, exception handling, and restoration.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): `ScopedValue` is an official API.
- [Java SE 25 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): reference only for inheritance in structured concurrency; **`StructuredTaskScope` remains preview in Java 25**.
- [Java SE 25 — Preview API List](https://docs.oracle.com/en/java/javase/25/docs/api/preview-list.html): check APIs requiring preview flags.
- [Java SE 25 — `ThreadLocal`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html): `set/get/remove` and per-thread lifecycle.

*Currency scope: 27/11/2026.* `ScopedValue` is a finalized Java 25 API and remains relevant in modern Java. When implementing other components such as structured concurrency or framework propagation, consult your **actual JDK/framework version** rather than copying preview code from older releases.
