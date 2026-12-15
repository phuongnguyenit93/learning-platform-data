# ScopedValue in Java 25: Error Propagation, Exceptions, and Preserving Context on Termination

In a modern Java application, many methods need access to a **request ID**, caller, tenant, or diagnostic metadata, even though intermediate methods should not declare extra parameters. `ScopedValue` lets you bind a value to a **bounded execution scope** so deeper methods can read it. When the task finishes, the `ScopedValue` binding is automatically **removed or restored to the enclosing binding**, even when the task throws an exception.

This is especially important on failure paths: you do not want a second request to accidentally read the first request's ID after a thread is reused, nor do you want to catch an exception only to find diagnostic context unexpectedly gone. This lesson belongs to the **ScopedValue** chapter of the `JAVA_VERSION_JAVA25` module and focuses on **execution order, exception propagation, context scope, and designing error-handling boundaries**.

**Current scope:** `java.lang.ScopedValue` became an official API in **Java 25** under **JEP 506 — Scoped Values**, requiring no `--enable-preview`. Examples use only stable Java 25 APIs; `StructuredTaskScope` remains a **preview API in Java 25** and is mentioned only as a conditional integration capability, not a mandatory lab component. Do not use `ScopedValue.where(...).runWhere(...)` or patterns from older preview versions when writing Java 25 applications.

## 1. Objectives and Mental Model

After this lesson, you will be able to:

1. Explain how `ScopedValue.where(KEY, value).run(...)` and `.call(...)` begin and end a **dynamic scope**.
2. Distinguish **exception propagation** from **binding scope**: exceptions travel up to the caller, whereas bindings stay active only within the defined scope.
3. Place `try/catch/finally` properly to log with context without leaking context after the task completes.
4. Prove bindings are **restored** across nested scopes, even when an inner scope throws an exception.
5. Deliberately choose among `isBound()`, `get()`, `orElse(...)`, and `orElseThrow(...)`.
6. Distinguish checked exceptions, unchecked exceptions, and exceptions wrapped by executors/futures.
7. Understand that bindings are **per-thread** and do not implicitly cross new threads, `ExecutorService`, asynchronous callbacks, or message brokers.
8. Test that failures do not leak context into subsequent tasks, without relying on preview APIs in mandatory examples.

### Quick Visualization

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as ScopedValue binding
    participant B as Business operation
    C->>S: where(REQUEST, ctx).run(...)
    S->>B: Executes with REQUEST=ctx
    B--xS: Throws IllegalStateException
    Note over S: Binding is restored/removed
    S--xC: Propagates that same exception
    Note over C: Outside scope: REQUEST no longer holds ctx
```

**Two things are simultaneously true:** exceptions propagate outward according to normal Java rules; context in `ScopedValue` does **not** outlive the scope simply because an exception occurred. If you need the request ID for error reporting outside the scope, preserve it explicitly or handle/log inside the scope.

## 2. Starting with the Official Java 25 API

Create a reusable key:

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();
```

`ScopedValue.newInstance()` returns a strongly typed **key**, initially **unbound** on all threads. Calling `ScopedValue.where(REQUEST_ID, "req-123")` creates a `Carrier` containing the mapping; **only when `run(...)` or `call(...)` is invoked is the mapping established for the task's execution on the current thread**.

| Java 25 API | Behavior |
|---|---|
| `ScopedValue.newInstance()` | Creates a new key, initially unbound. |
| `ScopedValue.where(key, value)` | Creates a `Carrier` with one mapping; does not run any task yet. |
| `carrier.where(otherKey, value)` | Returns a new `Carrier` adding/replacing a mapping; leaves the old carrier unchanged. |
| `carrier.run(Runnable)` | Runs a `void` task inside the scope, restoring bindings on completion or exception. |
| `carrier.call(ScopedValue.CallableOp)` | Runs a value-returning task; can propagate **checked exceptions** from the task. |
| `key.get()` | Reads the current thread's binding; throws `NoSuchElementException` if unbound. |
| `key.isBound()` | Returns `true` if the key has a binding on the current thread. |
| `key.orElse(fallback)` | Uses fallback only when **unbound**, not when bound to `null`. |
| `key.orElseThrow(supplier)` | Throws an application-defined exception when unbound. |

These are the official Java SE 25 APIs. Some preview-era tutorials used different method names; avoid them when targeting Java 25.

### 2.1. Minimal Example: Normal Completion

Create `NormalScopeDemo.java`:

```java
public class NormalScopeDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println("Before: " + REQUEST_ID.isBound());

        ScopedValue.where(REQUEST_ID, "req-101").run(() -> {
            System.out.println("Inside: " + REQUEST_ID.get());
            performBusinessOperation();
        });

        System.out.println("After: " + REQUEST_ID.isBound());
    }

    private static void performBusinessOperation() {
        System.out.println("Service sees: " + REQUEST_ID.get());
    }
}
```

Run with Java 25:

```bash
java --version
java NormalScopeDemo.java
```

Expected:

```text
Before: false
Inside: req-101
Service sees: req-101
After: false
```

`REQUEST_ID` is declared `static final` so methods in the class can share the same key. The **value** `req-101` is not a global variable: it is bound only while the lambda runs. Using `static final ScopedValue<...>` does not mean data is shared across all requests.

## 3. When a Task Throws an Exception: What Happens?

Per the Java SE 25 API, `Carrier.run(...)` and `Carrier.call(...)` guarantee that when the task finishes—**normally or via an exception**—every binding in the carrier is restored to its pre-scope state. If the key was previously unbound, it becomes **unbound**. If an enclosing scope had bound the key, the enclosing scope's binding is restored.

### 3.1. Runtime Exceptions Escape, Bindings Do Not

Create `ExceptionScopeDemo.java`:

```java
public class ExceptionScopeDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        try {
            ScopedValue.where(REQUEST_ID, "req-failed").run(() -> {
                System.out.println("Before error: " + REQUEST_ID.get());
                throw new IllegalStateException("Payment failed");
            });
        } catch (IllegalStateException ex) {
            System.out.println("Caller caught error: " + ex.getMessage());
            System.out.println(
                "In catch outside scope, bound? "
                    + REQUEST_ID.isBound());
        }

        System.out.println("After catch: " + REQUEST_ID.isBound());
    }
}
```

Expected output:

```text
Before error: req-failed
Caller caught error: Payment failed
In catch outside scope, bound? false
After catch: false
```

**Order matters:** error is thrown inside the operation → operation exits → binding is removed or restored → exception continues propagating to the caller → `catch` **outside** `run` executes. Thus, an outer `catch` must never assume `REQUEST_ID.get()` is still valid.

`ScopedValue` does not swallow, alter, or wrap `IllegalStateException` into another exception type. If you see a wrapper such as `ExecutionException`, recognize it was produced by another coordination layer like `Future.get()`, not by `ScopedValue.Carrier.run`.

### 3.2. A `catch` **Inside** the Scope Still Sees Context

You can catch errors right inside the `run` lambda:

```java
ScopedValue.where(REQUEST_ID, "req-102").run(() -> {
    try {
        doWorkThatMayFail();
    } catch (IllegalArgumentException ex) {
        System.err.println(
            "Request " + REQUEST_ID.get()
                + " rejected: " + ex.getMessage());
        throw ex;
    }
});

private static void doWorkThatMayFail() {
    throw new IllegalArgumentException("Invalid item code");
}
```

These snippets belong **inside a class** declaring `REQUEST_ID`; when testing standalone, place the helper method in that class and call `ScopedValue.where(...)` from another method.

The inner `catch` block can read `REQUEST_ID.get()` because it is still inside the dynamic scope. After `throw ex`, the binding is restored before the exception reaches any outer `catch`. **Which boundary catches the error determines where context is still readable.**

### 3.3. What If the Operation Has a `finally` Block?

A `finally` block inside the lambda body still runs while the binding is active:

```java
ScopedValue.where(REQUEST_ID, "req-103").run(() -> {
    try {
        process();
    } finally {
        System.out.println(
            "Cleanup log with context: " + REQUEST_ID.get());
    }
});
```

`finally` executes while unwinding out of the task body; afterward, `run` finishes restoring the binding. Never think `ScopedValue` automatically closes `InputStream`s, rolls back transactions, or releases sockets: it only guarantees **binding lifetime**, whereas real resources still need `try-with-resources`, transaction managers, or dedicated cleanup.

## 4. Checked Exceptions with `Carrier.call(...)`

`Carrier.run(...)` takes a `Runnable`, so the lambda cannot directly throw **checked exceptions** like `IOException` unless handled or wrapped. For operations that return a result and may throw checked exceptions, Java 25 provides `Carrier.call(ScopedValue.CallableOp<...>)`, parameterized by the exception type.

Create `CheckedFailureDemo.java`:

```java
import java.io.IOException;

public class CheckedFailureDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        try {
            String result = ScopedValue.where(REQUEST_ID, "req-201")
                .call(() -> loadReport());
            System.out.println(result);
        } catch (IOException ex) {
            System.err.println("Failed to read report: " + ex.getMessage());
            System.out.println(
                "Request context still bound? " + REQUEST_ID.isBound());
        }
    }

    private static String loadReport() throws IOException {
        String requestId = REQUEST_ID.get();
        throw new IOException("Cannot read data for " + requestId);
    }
}
```

Expected: the `IOException` reaches the matching `catch` block and `REQUEST_ID.isBound() == false` once `call` exits. **`call` does not convert `IOException` into `RuntimeException`**. Here `loadReport()` deliberately raises an error without reading a real file to verify exception propagation.

### 4.1. Comparing `run` and `call`

| Scenario | API to Use | Key Points |
|---|---|---|
| Run work without a return value | `where(...).run(() -> ...)` | Lambda matches `Runnable`; unchecked exceptions still propagate. |
| Compute and return a result | `where(...).call(() -> value)` | Returns value after scope ends. |
| Work throwing checked exceptions | `where(...).call(() -> methodThrowsIOException())` | Exception type is inferred/propagated via generics. |
| Handle checked exceptions inside lambda | `run` with internal `try/catch` | Needs a clear handling policy; never swallow errors arbitrarily. |
| Task termination under all outcomes | Both `run` and `call` | Automatically restores bindings on return or exception. |

**Be careful with `finally`:** if cleanup code in `finally` throws a new exception, Java lets that exception replace the original exception per standard rules. Use `try-with-resources` and check suppressed exceptions when managing resources. That is standard Java exception behavior, not a special `ScopedValue` feature.

## 5. Restoring Bindings Across Nested Scopes

`ScopedValue` supports **rebinding**: an inner scope on the same thread temporarily binds a key to a new value. When the inner scope ends, the outer binding returns, even if the inner scope throws an exception.

Create `NestedFailureDemo.java`:

```java
public class NestedFailureDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "outer-301").run(() -> {
            System.out.println("1. " + REQUEST_ID.get());

            try {
                ScopedValue.where(REQUEST_ID, "inner-302").run(() -> {
                    System.out.println("2. " + REQUEST_ID.get());
                    throw new IllegalStateException("Inner scope error");
                });
            } catch (IllegalStateException ex) {
                System.out.println("3. " + REQUEST_ID.get());
                System.out.println("   Error: " + ex.getMessage());
            }

            System.out.println("4. " + REQUEST_ID.get());
        });

        System.out.println("5. " + REQUEST_ID.isBound());
    }
}
```

Output:

```text
1. outer-301
2. inner-302
3. outer-301
   Error: Inner scope error
4. outer-301
5. false
```

This demonstrates **structured nested restoration**, not “clearing the key globally”. Because the exception is caught in the outer scope, execution can proceed with `outer-301`. When the outer scope finishes, the key becomes unbound.

### 5.1. What If the Outer Scope Does Not Catch the Error Either?

The exception continues unwinding past the outer scope. As it unwinds, **each** scope restores its own binding:

```java
try {
    ScopedValue.where(REQUEST_ID, "outer").run(() -> {
        ScopedValue.where(REQUEST_ID, "inner").run(() -> {
            throw new IllegalArgumentException("Deep failure");
        });
    });
} catch (IllegalArgumentException ex) {
    System.out.println("After both scopes: " + REQUEST_ID.isBound());
}
```

Expected output is `false`. You never need `REQUEST_ID.remove()` because **`ScopedValue` has no `set/remove` mechanism like `ThreadLocal`**. Closing the scope on method exit is part of the API contract.

### 5.2. Do Not Hold a `Carrier` Thinking It Is a Permanent Binding

`ScopedValue.where(KEY, value)` creates an **immutable `Carrier`**, rather than setting a value right away:

```java
var carrier = ScopedValue.where(REQUEST_ID, "later");
System.out.println(REQUEST_ID.isBound()); // false

carrier.run(() -> {
    System.out.println(REQUEST_ID.get()); // later
});

System.out.println(REQUEST_ID.isBound()); // false
```

`Carrier.where(...)` returns a new carrier without mutating the original one. You can reuse a carrier across controlled synchronous operations, but do not rely on it to propagate bindings across threads or persist indefinitely.

## 6. Unbound Context and Context-Reading Errors

`ScopedValue.get()` **requires an active binding**. Calling it outside a scope throws `java.util.NoSuchElementException`. For a service layer whose contract mandates context, this signals a programming error to catch early; for optional operations, use `isBound` or `orElse`.

Example:

```java
import java.util.NoSuchElementException;

public class MissingContextDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(REQUEST_ID.isBound());    // false
        System.out.println(REQUEST_ID.orElse("none")); // none

        try {
            REQUEST_ID.get();
        } catch (NoSuchElementException ex) {
            System.out.println("No request context");
        }

        try {
            REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Missing request context"));
        } catch (IllegalStateException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

| API | When bound to `"req-1"` | When unbound |
|---|---|---|
| `isBound()` | `true` | `false` |
| `get()` | `"req-1"` | Throws `NoSuchElementException` |
| `orElse("default")` | `"req-1"` | `"default"` |
| `orElseThrow(() -> error)` | `"req-1"` | Throws provided exception |

### 6.1. Binding `null` Is Different from Unbound

The Java 25 API **allows** `ScopedValue.where(KEY, null)` when `KEY` has a reference type. In that case:

```java
ScopedValue.where(REQUEST_ID, (String) null).run(() -> {
    System.out.println(REQUEST_ID.isBound()); // true
    System.out.println(REQUEST_ID.get() == null); // true
    System.out.println(REQUEST_ID.orElse("fallback") == null); // true
});
```

`orElse("fallback")` returns the fallback only when **unbound**; it does not treat a `null` binding as “absent”. For request context used in observability or authorization, **reject `null` at the boundary** with `Objects.requireNonNull` so deeper code does not face ambiguity.

## 7. Errors and Diagnostic Context: Choosing Where to Catch Exceptions

A production system typically has at least three places where errors are handled:

1. **Deep layer** where the error originates: knows business specifics, without necessarily knowing HTTP or request IDs.
2. **Boundary layer inside `ScopedValue.where(...).run/call`**: still has request context, making it ideal for attaching safe metadata to logs or exceptions.
3. **Caller outside `run/call`**: receives the exception after the binding has already been restored; should not expect to read request context via `ScopedValue.get()`.

Diagram:

```mermaid
flowchart TD
    A["HTTP/CLI handler: creates RequestContext"]
    B["where(REQUEST, context).call(...)"]
    C["Service / repository"]
    D{"Operation throws error?"}
    E["Catch/log inside scope still reads REQUEST"]
    F["Carrier restores binding when task exits"]
    G["Outer catch receives exception without binding"]
    H["Response/log uses explicitly captured context"]
    A --> B --> C --> D
    D -->|"Yes"| E --> F --> G --> H
    D -->|"No"| F
```

### 7.1. Boundary Layer Example Preserving Context for Error Responses

Create `RequestBoundaryDemo.java`:

```java
import java.util.Objects;

public class RequestBoundaryDemo {

    record RequestContext(String requestId, String tenant) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenant, "tenant");
        }
    }

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        RequestContext context = new RequestContext("req-401", "tenant-a");

        try {
            ScopedValue.where(CURRENT, context).run(() -> {
                try {
                    processOrder();
                } catch (IllegalStateException ex) {
                    // Still inside dynamic scope: CURRENT is readable.
                    System.err.println(
                        "Error requestId=" + CURRENT.get().requestId()
                            + " code=ORDER_FAILED");
                    throw ex;
                }
            });
        } catch (IllegalStateException ex) {
            // Outside dynamic scope: CURRENT is now unbound.
            System.err.println(
                "Response error requestId=" + context.requestId());
        }

        System.out.println("Context after request: " + CURRENT.isBound());
    }

    private static void processOrder() {
        if (!"tenant-a".equals(CURRENT.get().tenant())) {
            throw new IllegalStateException("Invalid tenant");
        }

        throw new IllegalStateException("Unable to process order");
    }
}
```

In this example, the caller holds the `context` variable **explicitly** to build the response after the scope ends. That is not a `ScopedValue` “leak”: the `RequestContext` object is simply normal Java data already held by the caller; only the **per-thread binding** disappeared.

**Design point:** if the caller needs the request ID outside the scope, pass it as an explicit variable, return value, or via an exception holding a safe diagnostic code. Never try to keep a binding alive longer just for logging convenience.

### 7.2. Should Exceptions Carry a Request ID?

Business exceptions may carry an error code and technical correlation ID, but avoid embedding tokens, credentials, personal data, or access rights. In large systems, distinguish:

- **User-facing message**: concise, free of internal details.
- **Operations log**: permitted technical info, severity, request ID.
- **Exception cause**: preserve the underlying cause chain for investigation without masking system faults.
- **Tracing span**: record errors via instrumentation APIs; `ScopedValue` **does not create spans on its own**.

When logging across layers, avoid logging duplicate stack traces; pick one primary logging boundary while other layers add only necessary metadata.

## 8. ScopedValue Does Not Auto-Close Resources or Roll Back Transactions

Automatic binding restoration **does not mean** external state is reverted. In the code below, a file stream is opened alongside business operations: if an error is thrown, you still need proper file-closing and rollback mechanisms.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class ResourceDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static long countBytes(Path file) throws IOException {
        return ScopedValue.where(REQUEST_ID, "file-job-501").call(() -> {
            try (var input = Files.newInputStream(file)) {
                System.out.println("Reading in " + REQUEST_ID.get());
                return input.transferTo(java.io.OutputStream.nullOutputStream());
            }
        });
    }
}
```

`try-with-resources` closes `input` even if `transferTo(...)` throws `IOException`. `ScopedValue.Carrier.call` restores the binding after the lambda exits, whether it returns a `long` or throws. **These are two independent responsibilities**:

| Component | What It Guarantees |
|---|---|
| `try-with-resources` | Closes `AutoCloseable` per Java rules; tracks suppressed exceptions. |
| Transaction manager | Commits or rolls back data per transaction boundaries and configured policies. |
| `ScopedValue.Carrier.run/call` | Restores/removes scoped bindings on the current thread. |
| Tracing/logging library | Manages spans/MDC per its own scopes/configuration, **not** automatically via `ScopedValue`. |

**Never** use `ScopedValue` as a replacement for database transactions, mutexes, secret managers, or distributed context propagation.

### 8.1. Cleanup Order, Suppression, and Bindings

When an exception occurs in `try-with-resources`, Java may attach exceptions from `close()` to the primary exception's `getSuppressed()`. As the error propagates out of `Carrier.call`, the binding is still restored. In a `catch` **outside** `call`, you can inspect `ex.getSuppressed()`, yet you cannot read `REQUEST_ID.get()` unless an enclosing scope exists.

To log with scoped context after resource closing finishes, place a `try/catch` **inside the lambda** wrapping the `try-with-resources` block, log, and rethrow the exception.

## 9. Multiple Contexts and Immutable Carriers

A request may need both an ID and a business environment. You can declare two `ScopedValue` instances, though the JDK recommends keeping the **number of keys small**; typically a single immutable `record` holding multiple fields is simpler and more efficient.

Multi-key example:

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

private static final ScopedValue<String> TENANT =
    ScopedValue.newInstance();

// This snippet runs inside a method of the same class:
ScopedValue.where(REQUEST_ID, "req-601")
    .where(TENANT, "tenant-a")
    .run(() -> {
        System.out.println(REQUEST_ID.get());
        System.out.println(TENANT.get());
    });
```

Both bindings are restored at the `run` boundary, even if the operation throws. `Carrier.where(...)` returns a new immutable carrier, **without altering the old carrier**.

In real applications, prefer grouping cohesive fields into a record:

```java
record RequestContext(
    String requestId,
    String tenantId,
    String operation
) {
    RequestContext {
        java.util.Objects.requireNonNull(requestId);
        java.util.Objects.requireNonNull(tenantId);
        java.util.Objects.requireNonNull(operation);
    }
}

private static final ScopedValue<RequestContext> CURRENT =
    ScopedValue.newInstance();

// Placed inside a method:
var context = new RequestContext("req-602", "tenant-a", "checkout");
ScopedValue.where(CURRENT, context)
    .run(() -> serviceLayer());
```

Records are not automatically deeply immutable if they hold mutable lists or maps. When passing across calls or threads, use immutable components or safe defensive copies. Never attach a shared mutable `ArrayList` assuming `ScopedValue` eliminates race conditions.

## 10. Preserving Context Isolation Across Sequential Requests on the Same Thread

In a thread pool, one thread may handle request A and then request B. Time-bounded bindings ensure request A is not left behind once `run/call` exits.

Create `SequentialRequestsDemo.java`:

```java
import java.util.List;

public class SequentialRequestsDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        for (String id : List.of("req-A", "req-B")) {
            try {
                ScopedValue.where(REQUEST_ID, id).run(() -> {
                    System.out.println("Start " + REQUEST_ID.get());
                    if ("req-A".equals(id)) {
                        throw new IllegalStateException("A failed");
                    }
                    System.out.println("Success " + REQUEST_ID.get());
                });
            } catch (IllegalStateException ex) {
                System.out.println("Caught outside: " + ex.getMessage());
            }

            System.out.println("Unbound after " + id
                + ": " + !REQUEST_ID.isBound());
        }
    }
}
```

Expected output:

```text
Start req-A
Caught outside: A failed
Unbound after req-A: true
Start req-B
Success req-B
Unbound after req-B: true
```

The crucial point is that each request **opens its own scope**. Even when A fails, B never reads A's ID.

### 10.1. Cleanup Responsibility Compared with `ThreadLocal`

| Property | `ScopedValue` Java 25 | `ThreadLocal` |
|---|---|---|
| Binding duration | Bounded by `run/call` and nested scopes | Persists until `remove()` or thread ends |
| Mid-scope update | Rebind in an inner scope; no direct `set` | `set` on the current thread |
| Cleanup after exception | API restores bindings when operation exits | Programmer must `remove` in `finally` as needed |
| Propagation to arbitrary async tasks | Not automatic for arbitrary `ExecutorService` | `ThreadLocal` also does not auto-propagate; `InheritableThreadLocal` has separate rules |
| Intended use | Unidirectional read context, structured lifetime | Thread-bound state requiring mutation/custom lifetime |

`ThreadLocal` still has valid use cases; the goal is not removing it from every application. For caller-to-callee read-only context with clear scope boundaries, `ScopedValue` reduces the risk of forgotten cleanup. Conversely, `ScopedValue` is not a variable to be freely updated mid-request.

## 11. Across New Threads or Executors, Context Does Not Follow Automatically

Per the Java 25 API, bindings are established **for the current thread**. They do not become global variables across threads or automatically flow into every `CompletableFuture`/`ExecutorService`. When handling asynchronous exceptions, it is essential to know **which task holds the context** and how exceptions are delivered back to the caller.

### 11.1. Using an Executor: Pass Context Explicitly and Open a Scope Inside the Task

Create `ExecutorFailureDemo.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Callable;

public class ExecutorFailureDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args)
            throws InterruptedException {

        String capturedRequestId = "req-701";

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Callable<String> task = () ->
                ScopedValue.where(REQUEST_ID, capturedRequestId).call(() -> {
                    System.out.println("Worker sees: " + REQUEST_ID.get());
                    throw new IllegalStateException("Downstream failed");
                });
            var future = executor.submit(task);

            try {
                future.get();
            } catch (ExecutionException ex) {
                System.out.println(
                    "Cause type: " + ex.getCause().getClass().getSimpleName());
            }

            // Binding does not exist on the calling main thread.
            System.out.println("Main bound? " + REQUEST_ID.isBound());
        }
    }
}
```

Expected output:

```text
Worker sees: req-701
Cause type: IllegalStateException
Main bound? false
```

**Do not confuse exception wrappers:** `ExecutionException` is thrown by `Future.get()` when a task completes exceptionally; `ScopedValue.Carrier.call` propagated `IllegalStateException` out of the task and restored the binding on the worker. With `CompletableFuture.join()`, task failures appear wrapped in `CompletionException`. That is concurrency API semantics, not `ScopedValue`.

**If the thread calling `future.get()` is interrupted:** Java throws `InterruptedException`; in production code, restore the interruption flag after handling or propagate the exception per contract. Never swallow interrupts leaving background work unmonitored.

### 11.2. Structured Concurrency: Optional Extension in Java 25

Java 25 includes `StructuredTaskScope` in **preview**. When using that API properly, subtasks forked inside the scope can **inherit scoped bindings** captured when opening the scope, and the parent scope does not close before subtasks finish. This is a structured property, not a default rule for arbitrary executors.

Because **SPECIAL_NOTE requires using only currently applicable knowledge**, the main lab **does not depend on** preview `StructuredTaskScope`, does not require `--enable-preview`, and omits preview code from production examples. For applications requiring stable Java 25, pass context explicitly into tasks (as in section 11.1) or use verified framework propagation infrastructure.

### 11.3. Over HTTP / Message Brokers

When work leaves the JVM, bindings are not serialized across the network. To correlate operations across services, design headers or event metadata such as `correlationId`/`traceparent` according to standards and security policies; the receiving side opens a **new scope** after validating and normalizing that metadata.

Do not treat `ScopedValue` as a transport protocol. Tracing contexts, MDC logging, and distributed baggage have separate lifecycles; build explicit mappings if connecting them to application request context.

## 12. When a Callback Executes After the Scope Has Ended

A common mistake is creating a callback inside `run` and invoking it **after `run` has already returned**. `ScopedValue` has **dynamic scope**, not lexical closures that “freeze” bindings.

Example:

```java
import java.util.NoSuchElementException;

public class EscapedCallbackDemo {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        Runnable callback =
            ScopedValue.where(REQUEST_ID, "req-801").call(() ->
                (Runnable) () ->
                    System.out.println(REQUEST_ID.get())
            );

        try {
            callback.run(); // Now outside the original scope.
        } catch (NoSuchElementException ex) {
            System.out.println("Callback no longer has binding");
        }
    }
}
```

**Why does it fail?** The closure captures the `REQUEST_ID` **key**, not the binding from the ended dynamic scope. Even though the callback was constructed while bound, it must run **inside an active binding scope** to read `get()`.

How to fix when a callback needs the ID later:

```java
String capturedId =
    ScopedValue.where(REQUEST_ID, "req-802").call(() -> REQUEST_ID.get());

Runnable callback = () ->
    ScopedValue.where(REQUEST_ID, capturedId)
        .run(() -> System.out.println("Late task: " + REQUEST_ID.get()));

callback.run();
```

Here we **capture an immutable value** while the scope is active and **create a new scope** when the callback runs. Manage lifetime, access permissions, and storage of captured values; if sensitive, do not let callbacks retain them indefinitely.

## 13. Regression Testing: Success, Exceptions, Nesting, and Executors

The JUnit 5 test suite below guards the most critical invariant: **once a scope exits, bindings must be restored whether the operation succeeds or fails**. Create `ScopedValueFailureTest.java`:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class ScopedValueFailureTest {

    private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

    @Test
    void normalExitClearsBinding() {
        String value = ScopedValue.where(REQUEST, "A")
            .call(() -> REQUEST.get());

        assertEquals("A", value);
        assertFalse(REQUEST.isBound());
    }

    @Test
    void uncheckedExceptionDoesNotLeakBinding() {
        IllegalStateException thrown = assertThrows(
            IllegalStateException.class,
            () -> ScopedValue.where(REQUEST, "B").run(() -> {
                assertEquals("B", REQUEST.get());
                throw new IllegalStateException("failed");
            })
        );

        assertEquals("failed", thrown.getMessage());
        assertFalse(REQUEST.isBound());
    }

    @Test
    void checkedExceptionFromCallDoesNotLeakBinding() {
        IOException thrown = assertThrows(
            IOException.class,
            () -> ScopedValue.where(REQUEST, "C")
                .call(() -> {
                    assertEquals("C", REQUEST.get());
                    throw new IOException("I/O failed");
                })
        );

        assertEquals("I/O failed", thrown.getMessage());
        assertFalse(REQUEST.isBound());
    }

    @Test
    void innerFailureRestoresOuterBinding() {
        ScopedValue.where(REQUEST, "outer").run(() -> {
            assertThrows(
                IllegalArgumentException.class,
                () -> ScopedValue.where(REQUEST, "inner").run(() -> {
                    assertEquals("inner", REQUEST.get());
                    throw new IllegalArgumentException("invalid");
                })
            );

            assertEquals("outer", REQUEST.get());
        });

        assertFalse(REQUEST.isBound());
    }

    @Test
    void unboundGetThrowsNoSuchElementException() {
        assertFalse(REQUEST.isBound());
        assertThrows(NoSuchElementException.class, REQUEST::get);
        assertEquals("fallback", REQUEST.orElse("fallback"));
    }

    @Test
    void nullBindingIsNotTheSameAsUnbound() {
        ScopedValue.where(REQUEST, (String) null).run(() -> {
            assertTrue(REQUEST.isBound());
            assertNull(REQUEST.get());
            assertNull(REQUEST.orElse("fallback"));
        });

        assertFalse(REQUEST.isBound());
    }
}
```

Run using a build tool configured with JUnit 5 and JDK 25. These tests are illustrative; STEP 4 only authors documentation, so **they have not been compiled/run in the learner's workspace yet**.

### 13.1. Testing `catch` Inside vs. Outside Scope

When adding more tests, note the two positions:

```java
ScopedValue.where(REQUEST, "D").run(() -> {
    try {
        throw new IllegalArgumentException("fail");
    } catch (IllegalArgumentException ex) {
        assertEquals("D", REQUEST.get()); // Catch inside the scope.
    }
});

assertFalse(REQUEST.isBound()); // After scope ends.
```

If `assertEquals("D", REQUEST.get())` were placed in a `catch` outside `run`, the test **should fail** due to being unbound. That is intended semantics, not an API bug.

### 13.2. Testing Against Leaks to Subsequent Requests

Execute two consecutive `ScopedValue.where(...)` calls **on the same thread**: request A throws an error, and request B reads B's binding. Assert the key is unbound after each scope. If async callbacks run through a worker pool, add an integration test verifying a task binds context explicitly, followed by another unbound task confirming it cannot see the previous context.

## 14. Common Errors and Remedies Table

| Symptom | Cause | Resolution |
|---|---|---|
| `NoSuchElementException` from `KEY.get()` | Key is **unbound** on the current thread. | Ensure the call is inside `where(...).run/call` or use `orElseThrow` with a clear message. |
| Missing request ID inside outer `catch` | Operation has exited; binding was restored by design. | Catch/log inside the scope or retain an explicit ID copy at the boundary. |
| Inner scope throws, then outer scope reads wrong ID | Read at wrong point or code uses external state rather than `ScopedValue`. | Test nested rebinding; use `KEY.get()` in the proper dynamic scope. |
| `Future.get()` throws `ExecutionException` | Task exception wrapped by the future. | Inspect `getCause()`; do not blame `ScopedValue` for the wrapper. |
| Delayed callback sees no context | Callback runs after `run/call` finished. | Capture required values and create a new binding inside the callback. |
| Async worker lacks binding | Arbitrary `ExecutorService` does not auto-inherit. | Bind explicitly inside the task or use verified framework propagation. |
| Context is `null` even though `isBound()==true` | `where(key, null)` creates a valid null binding. | Validate non-null at ingress when required by contract. |
| `orElse(...)` does not return fallback | Key is bound (including bound to null). | Check `isBound` and clarify null semantics. |
| Logs after exiting scope lack correlation ID | `ScopedValue` does not automatically write to MDC or logs. | Log inside the scope or pass explicit metadata. |
| Resource leaked on exception | Mistakenly assuming binding restoration closes resources. | Use `try-with-resources` and proper transaction management. |
| `Carrier.where(...)` does not “update” key | Carrier is an immutable mapping and hasn't run yet. | Invoke `run/call` on the new carrier; do not treat `where` as global set. |
| Preview example fails to compile on Java 25 GA | Used JDK 21–24 preview `ScopedValue` APIs or disabled preview `StructuredTaskScope`. | Use Java 25 `where(...).run/call`; keep preview topics separate. |
| Many `ScopedValue` keys make code hard to follow | Context split arbitrarily across too many keys. | Group related data into an immutable record where suitable. |
| External system errors lack request ID | JVM bindings do not cross the network. | Place correlation metadata in protocol headers; open a new scope on the receiver. |

**Do not fix missing context by extending lifetimes indefinitely.** The purpose of `ScopedValue` is clearly bounding when data may be observed. If a task genuinely needs context after the request finishes, define an explicit data transfer contract and independent task lifecycle.

## 15. Capstone Practice Exercises

### Exercise A — Failure Without Leaking Bindings

Create a `ScopedValue<String> REQUEST_ID`, have task A throw `IllegalArgumentException` inside `run`, and then run task B on the **same thread**. Measure `isBound()` before, during, and after both runs, demonstrating B cannot read A.

**Criteria:** A still propagates the exception to caller; on exiting `run`, key is unbound; B sees only B's binding once its new scope starts.

### Exercise B — Checked Exceptions in `call`

Create `readConfig() throws IOException`. Invoke it via `ScopedValue.where(...).call(...)`. Inside the helper, read `REQUEST_ID.get()` and throw `IOException`; catch the exact exception outside and confirm the key is unbound. Explain why `run` with a lambda directly throwing a checked exception does not work.

### Exercise C — Nested Scopes and Rebinding

Create an outer scope `tenant-a` and an inner scope `tenant-b`, throw an exception inside the inner scope, and catch it in the outer scope. Record the sequence of observed values and confirm the outer scope still holds `tenant-a` before completing.

### Exercise D — Delayed Callback

Create a `Runnable` inside a scope, invoke it outside the scope, and observe `NoSuchElementException`. Fix it by capturing the immutable ID and calling `where(...).run(...)` when the callback executes. Explain the risk of retaining sensitive data inside callbacks for too long.

### Exercise E — Executor and Exception Wrapper

Submit a task via `Executors.newVirtualThreadPerTaskExecutor()`, binding `REQUEST_ID` **inside the task**. Intentionally throw an error; on the calling thread, inspect `ExecutionException.getCause()`. Run a second unbound task and verify it sees no context from the first task.

### Exercise F — Production Error-Handling Model

Place `RequestContext` in an immutable record and bind it at the entry point. Have a deep service throw a business exception. Design the boundary to catch/log inside the scope, then return an outer error/response using the explicitly retained ID. Do not print secrets, and do not confuse `ScopedValue` with spans, MDC, or transactions.

## 16. Acceptance Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| SV-01 | `where(KEY, "A").run(...)` succeeds | Sees A in scope; unbound after scope. |
| SV-02 | `run` throws `IllegalStateException` | Caller catches same exception type; unbound after scope. |
| SV-03 | `call` throws `IOException` | Checked exception propagates; binding is restored. |
| SV-04 | `catch` inside `run` | Active context is still readable. |
| SV-05 | `catch` outside `run` | Binding from exited scope is gone. |
| SV-06 | Inner scope rebinds and throws | Outer scope sees its previous value again. |
| SV-07 | Both nested scopes exit via error | Key reverts to its initial state. |
| SV-08 | `get()` when unbound | Throws `NoSuchElementException`. |
| SV-09 | `orElse("fallback")` when unbound | Returns fallback. |
| SV-10 | `where(KEY, null)` | `isBound()==true`; `get()==null`. |
| SV-11 | `try-with-resources` in `call` throws | Resource closes, binding restores. |
| SV-12 | Request A fails, request B runs next | B cannot see A before opening a new scope. |
| SV-13 | `Future.get()` on failed task | Throws `ExecutionException`; cause is the task's error. |
| SV-14 | Callback created in scope, called after scope | Old binding is gone; needs capture/new bind. |
| SV-15 | Task in executor without bind | Does not assume inherited context. |
| SV-16 | Executor task binds explicitly | Worker reads that task's exact context. |
| SV-17 | Runs on JDK 25 GA without preview | All stable examples compile/run per lab project. |
| SV-18 | Inspect logs/traces and error payloads | No leaked tokens, secrets, or dynamic IDs in metric labels. |

**Deliverables:** `NormalScopeDemo`, `ExceptionScopeDemo`, `CheckedFailureDemo`, `NestedFailureDemo`, `ExecutorFailureDemo`, test code `ScopedValueFailureTest`, actual JDK 25 execution output, and result table SV-01..SV-18. For file and executor exercises, record test conditions and separate environment errors from `ScopedValue` semantic errors.

### Self-Check Questions

1. What happens to the binding if `Carrier.run` throws `IllegalStateException`?
2. Why can't a `catch` outside `run` rely on `KEY.get()` to retrieve the old request ID?
3. If `catch` is inside the lambda, is context still present? Why?
4. How does `Carrier.call` differ from `run` regarding return values and checked exceptions?
5. If an inner scope binds `"inner"` and throws an error, what value will the outer scope read?
6. Why doesn't calling `where(...)` alone establish an active binding?
7. Which exception does `get()` throw when unbound? When should you use `orElseThrow`?
8. What is the difference between a `null` binding and being unbound?
9. Does `ScopedValue` automatically close files, roll back transactions, or finish trace spans?
10. When a task runs on an `ExecutorService`, what guarantees it can read context?
11. Why can `Future.get()` throw `ExecutionException` when the underlying operation threw `IllegalStateException`?
12. Does a callback created inside a scope retain the binding when invoked later?
13. Why prefer an immutable record to group multiple context fields?
14. Why is Java 25 `StructuredTaskScope` not a required part of this stable lab?

**Completion criteria:** you can explain and prove that **exceptions propagate normally while `ScopedValue` bindings restore when a dynamic scope ends**, including nested scopes; write error-handling boundaries without leaking request context; and handle executors/callbacks explicitly instead of assuming context automatically follows every task.

## 17. Official References

- [Java SE 25 API — ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html)
- [Java SE 25 API — ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
- [Java SE 25 API — ScopedValue.CallableOp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html)
- [OpenJDK JEP 506 — Scoped Values (finalized feature in Java 25)](https://openjdk.org/jeps/506)
- [Java SE 25 API — StructuredTaskScope (preview, reference only for contrast)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [Oracle Java Language Guide — Java 25 language changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)

**Key takeaway:** `ScopedValue` manages **binding lifetime**, not the lifetime of every related resource. `Carrier.run/call` automatically restores bindings on both success and failure; exceptions still propagate per Java rules. Good design **logs while still inside the scope, carries diagnostic data outward explicitly, opens a fresh scope at async boundaries, and never lets context outlive the work that owns it**.
