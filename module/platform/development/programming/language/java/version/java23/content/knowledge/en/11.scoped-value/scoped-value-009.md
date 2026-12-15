# Context Lifecycle and Exception Handling

## Objectives

After this lesson, you will be able to:

- Identify the exact moments when a `ScopedValue` binding starts and ends.
- Explain how bindings are restored when `run()` or `call()` completes normally or throws an exception.
- Trace nested bindings when an exception arises in an inner scope.
- Use `call()` to preserve checked exceptions thrown by the bound operation.
- Combine Scoped Values with `try/finally` and try-with-resources in the proper order.
- Recognize thread boundaries and avoid letting context outlive a task's lifecycle.

## Current API status

`ScopedValue` propagates data from a caller to directly or indirectly invoked methods within an execution window. Intermediate methods do not need to accept and forward extra parameters, yet code must have access to the `ScopedValue` key to read the value.

Scoped Values were incubated in JDK 20, previewed from JDK 21 through JDK 24, and became a stable API in JDK 25 via JEP 506. Examples in this article use the current fluent API:

```java
ScopedValue.where(CONTEXT, value).run(() -> operation());
ScopedValue.where(CONTEXT, value).call(() -> operationWithResult());
```

Older preview examples using `runWhere(...)` or `callWhere(...)` are no longer part of the stable API. Do not enable `--enable-preview` when using `ScopedValue` on JDK 25 or later.

## Lifecycle of a binding

A `ScopedValue` is a key. The key itself can be long-lived, commonly declared in a `private static final` field. A binding is a temporary association between a key and a value in the executing thread.

`ScopedValue.where(key, value)` creates a `Carrier` describing a mapping. Creating a Carrier does not activate the binding yet. The binding takes effect only when `run()` or `call()` is invoked on that Carrier.

Basic lifecycle:

1. The caller creates or receives the context to propagate.
2. `where(key, value)` creates a Carrier containing the mapping.
3. `run()` or `call()` starts the operation with the mapping bound in the current thread.
4. Methods invoked during that execution can read the value via `key.get()`.
5. When the operation finishes, the binding is restored to its state prior to entering the scope.

```mermaid
sequenceDiagram
    participant Caller
    participant Carrier
    participant Body as Runnable / CallableOp
    participant Callee
    Caller->>Carrier: where(CONTEXT, value)
    Caller->>Carrier: run() / call()
    Carrier->>Body: activate binding in current thread
    Body->>Callee: invoke deeper method
    Callee->>Callee: CONTEXT.get()
    Callee-->>Body: result
    Body-->>Carrier: return or throw
    Carrier->>Carrier: restore previous binding
    Carrier-->>Caller: return result or propagate exception
```

Dynamic scope spans the call flow executed inside the body of `run` or `call`, even across multiple layers and synchronous callbacks. It ends when the passed operation completes. Thus, a binding does not live forever simply because the key is `static`.

## Normal completion and binding restoration

The following example shows that the key is bound only while the body of `run()` executes:

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void handleRequest() {
    System.out.println(REQUEST_ID.isBound()); // false

    ScopedValue.where(REQUEST_ID, "req-100").run(() -> {
        System.out.println(REQUEST_ID.get()); // req-100
        writeAuditLog();
    });

    System.out.println(REQUEST_ID.isBound()); // false
}

static void writeAuditLog() {
    System.out.println("Audit request: " + REQUEST_ID.get());
}
```

While `writeAuditLog()` runs, it reads `req-100` because this call lies within the dynamic scope of `run()`. When the lambda ends, the binding is restored. If the key had no prior binding, it returns to the unbound state; if there was an outer binding, the outer value is restored.

`Carrier` is immutable and thread-safe. Calling `where()` on a Carrier creates a new Carrier with an added mapping or replaces the mapping for that key; that operation neither opens a scope nor mutates the original Carrier.

## When the body of `run()` throws an unchecked exception

If the operation throws a `RuntimeException` or `Error`, the exception propagates out to the caller according to standard Java rules. Before the caller receives the exception, the scope's binding is restored.

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void runWithFailure() {
    try {
        ScopedValue.where(REQUEST_ID, "req-500").run(() -> {
            System.out.println(REQUEST_ID.get()); // req-500
            throw new IllegalStateException("database unavailable");
        });
    } catch (IllegalStateException ex) {
        System.out.println(ex.getMessage());
        System.out.println(REQUEST_ID.isBound()); // false
    }
}
```

Output:

```text
req-500
database unavailable
false
```

There is no need to write a `finally` block to call `remove()` or clear the binding. The mechanism of `run()` already restores the binding whether the operation body completes normally or exits via an exception.

## Checked exceptions: choosing `call()`

`run()` accepts a `Runnable`, and `Runnable.run()` declares no checked exceptions. If the operation needs to throw a checked exception, use `call()` with `ScopedValue.CallableOp`.

`CallableOp<T, X extends Throwable>` lets the operation return `T` and throw an exception of type `X`. `Carrier.call()` propagates that exception directly to the caller without requiring it to be wrapped in a `RuntimeException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

private static final ScopedValue<String> JOB_ID =
    ScopedValue.newInstance();

static String readJobFile(Path path) throws IOException {
    return ScopedValue.where(JOB_ID, "job-42").call(() -> {
        String job = JOB_ID.get();
        String content = Files.readString(path);
        return job + ": " + content;
    });
}
```

If `Files.readString(path)` throws an `IOException`, `call()` restores the binding and then propagates the `IOException` out of `readJobFile`. The caller can handle it with `catch (IOException ex)` or continue declaring `throws IOException`.

Example catching the error at the caller:

```java
try {
    String result = readJobFile(Path.of("input.txt"));
    System.out.println(result);
} catch (IOException ex) {
    System.err.println("Could not read file: " + ex.getMessage());
}

System.out.println(JOB_ID.isBound()); // false
```

Do not catch exceptions inside the lambda solely to restore the ScopedValue. Only catch locally if you can recover, add context, or translate the error per the application's contract.

## Exceptions in nested scopes

When a key is already bound, an inner scope can rebind the same key to a different value. This is rebinding. When the inner scope ends, the previous binding is restored, even if the inner scope exits via an exception.

```java
private static final ScopedValue<String> REGION =
    ScopedValue.newInstance();

static void nestedFailure() {
    ScopedValue.where(REGION, "apac").run(() -> {
        System.out.println(REGION.get()); // apac

        try {
            ScopedValue.where(REGION, "eu").run(() -> {
                System.out.println(REGION.get()); // eu
                throw new IllegalArgumentException("region failed");
            });
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
            System.out.println(REGION.get()); // apac
        }

        System.out.println(REGION.get()); // apac
    });

    System.out.println(REGION.isBound()); // false
}
```

Sequence of events:

1. The outer scope binds `REGION = "apac"`.
2. The inner scope rebinds to `"eu"`.
3. The exception exits the inner lambda; the `"eu"` binding is restored back to `"apac"`.
4. The `catch` block lies inside the outer scope, so it still reads `"apac"`.
5. When the outer scope completes, the key returns to the unbound state.

If the exception is not caught inside, it continues exiting the outer scope. At that point, the outer scope also restores its binding before the exception reaches the caller. Each scope is responsible for restoring the mappings it established.

## Multiple keys in the same scope

A Carrier can contain multiple mappings. When `run()` or `call()` completes, all mappings in the Carrier are restored on the current thread.

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();

static void process() {
    System.out.println(REQUEST_ID.get() + " / " + USER_ID.get());
}

static void handle() {
    var carrier = ScopedValue.where(REQUEST_ID, "req-100")
                             .where(USER_ID, "alice");

    try {
        carrier.run(() -> {
            process();
            throw new IllegalStateException("stop");
        });
    } catch (IllegalStateException ignored) {
        // Both bindings were already restored before entering catch.
    }

    System.out.println(REQUEST_ID.isBound()); // false
    System.out.println(USER_ID.isBound());    // false
}
```

A Carrier is not an active context store. It merely holds mappings so a scope can be opened on a `run()` or `call()` invocation. You can keep a Carrier for reuse, and each invocation creates an independent binding window.

## Combining with `finally` and try-with-resources

ScopedValue is responsible for restoring bindings. It does not replace the application's resource-release mechanisms. If the operation body opens a file, connection, or lock, you must still use try-with-resources or `try/finally` according to that resource's contract.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

private static final ScopedValue<String> TRANSACTION_ID =
    ScopedValue.newInstance();

static String readFirstLine(Path path) throws IOException {
    return ScopedValue.where(TRANSACTION_ID, "tx-900").call(() -> {
        try (var reader = Files.newBufferedReader(path)) {
            return reader.readLine();
        }
    });
}
```

Order of completion:

1. The `call()` body opens the reader.
2. The lambda reads the data.
3. The try-with-resources block closes the reader, whether reading succeeded or threw an exception.
4. The lambda returns the result or propagates the exception outward.
5. `call()` restores the `TRANSACTION_ID` binding.
6. The caller receives the result or exception.

If both reading and `close()` throw exceptions, try-with-resources follows standard Java rules: the exception thrown in the body is the primary exception, and the exception from `close()` is recorded as suppressed. ScopedValue does not alter these exception suppression rules.

Similarly, if a `finally` block releases resources or records state, a `finally` block inside the lambda runs before `run()` or `call()` completes and restores the binding. Do not put binding cleanup in `finally`; reserve `finally` for resources and genuine business cleanup actions.

## Thread boundaries and asynchronous tasks

A ScopedValue binding is per-thread. It is active on the thread executing `run()` or `call()` and within that thread's call chain. If the operation body submits a task to a regular executor, do not assume the task on another thread automatically receives the binding.

Example of binding explicitly inside a virtual thread:

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

static void submit(String requestId) throws InterruptedException {
    Thread worker = Thread.ofVirtual().start(() ->
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            processRequest();
        })
    );

    worker.join();
}

static void processRequest() {
    System.out.println(REQUEST_ID.get());
}
```

The task establishes the executing thread's own binding. When the task completes, the binding is restored in that virtual thread. Binding inheritance via `StructuredTaskScope` is described in the Javadoc for structured task models, yet the `StructuredTaskScope` API remains in preview in JDK 27; if your requirement is to use only stable APIs, do not rely on that preview mechanism.

When values are shared across threads, the object should be immutable or all mutable accesses must be properly synchronized. ScopedValue bounds the binding lifetime; it does not automatically make the bound object thread-safe.

## Common pitfalls

- **Thinking bindings persist after `run()` or `call()`:** bindings are only active during the dynamic scope; afterward the key returns to its previous state.
- **Manually calling `remove()` or setting the binding to null in `finally`:** ScopedValue has no `set/remove` API; the runtime restores bindings. Use `finally` for resources and business cleanup.
- **Catching exceptions too early just to reset context:** there is no need to do so. Exceptions propagate per standard Java rules and bindings are still restored.
- **Using `run()` for checked exceptions:** `Runnable` declares no checked exceptions. Use `call()` when the operation can throw checked exceptions.
- **Thinking an inner scope loses the outer scope's binding:** rebinding is restored in nested order, even when the inner scope throws an exception.
- **Catching an exception outside the scope and expecting to read the old binding:** the binding is already restored before the exception reaches an outer `catch`.
- **Confusing Carrier with an active scope:** a Carrier only holds mappings; `run()` or `call()` activates the binding.
- **Assuming bindings propagate automatically through every executor:** bindings are per-thread. Establish context explicitly in tasks running on other threads.
- **Using mutable objects unsafely:** a clearly bounded binding lifecycle does not mean the object inside is immutable or thread-safe.

## Conclusion

The lifecycle of a ScopedValue is tied to the dynamic scope created by `Carrier.run()` or `Carrier.call()`. When an operation completes normally or throws an exception, the binding is restored to its previous state; nested rebinding also restores from inner to outer. `call()` fits operations returning a result and checked exceptions because exceptions propagate with their exact types to the caller. Use try-with-resources or `finally` to release resources, let ScopedValue manage bindings automatically, and rebind context when crossing to another thread. These rules belong to the stable API from JDK 25 onward.

## References

- [Java SE 25 API — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, per-thread binding, rebinding, and restoration on normal or exceptional completion.
- [Java SE 25 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `run()`/`call()` contract, exception propagation, and mapping restoration.
- [Java SE 25 API — `ScopedValue.CallableOp`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html) — operations returning a result and capable of throwing an exception of type `X`.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — finalization of Scoped Values in JDK 25 and development history.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — final preview round before API stabilization.
