# Dynamic Scope, Nested Bindings, and Value Restoration

`ScopedValue` passes a value from a caller to methods invoked deep down the call stack without adding parameters to every intermediate method. The value is bound for the duration of a `run()` or `call()` operation. The binding's scope follows the actual call chain on the current thread; when the operation finishes normally or throws an exception, the binding automatically reverts to its prior state.

A method can create a new binding for the same `ScopedValue` in a nested operation. The new value shadows the outer value within that nested scope. When the inner operation ends, the outer value is restored. This mechanism is called *rebinding* and forms the basis for establishing temporary contexts such as switching to a different tenant, principal, or processing mode for a segment of work.

## Status and versions

Scoped Values went through preview rounds before becoming a stable API:

| Java version | JEP | Status |
|---|---|---|
| Java 20 | JEP 429 | Incubator API |
| Java 21 | JEP 446 | First preview |
| Java 22 | JEP 464 | Second preview |
| Java 23 | JEP 481 | Third preview |
| Java 24 | JEP 487 | Fourth preview |
| Java 25 | JEP 506 | Official, no longer preview |
| Java 26 and Java 27 | — | Stable API inherited from Java 25 |

`ScopedValue` belongs to `java.base`, package `java.lang`. Starting in Java 25, the `where()`, `run()`, and `call()` examples in this article do not need `--enable-preview`. This is the recommended API when one-way contextual data propagation within a bounded execution scope is needed.

`StructuredTaskScope` is a separate topic under Structured Concurrency. In JDK 27, this API remains in preview; the section at the end on binding inheritance to child tasks is marked clearly to avoid confusion with the already stable ScopedValue feature.

## What is dynamic scope?

Dynamic scope (*dynamic scope*) is determined by the sequence of methods actually executed while a binding is active. It differs from lexical scope (*lexical scope*), which is determined by the declaration site in source code.

Suppose a request flows through these methods:

```text
handleRequest()
    └── service()
          └── repository()
                └── writeAuditLog()
```

If `handleRequest()` runs inside `ScopedValue.where(REQUEST_ID, id).run(...)`, the methods `service()`, `repository()`, and `writeAuditLog()` can read `REQUEST_ID.get()` on the same thread, provided they have access to the `REQUEST_ID` key object. Intermediate methods do not need to accept `requestId` as a parameter.

The dynamic scope starts when `run()` or `call()` begins executing the passed operation. It ends when that operation returns or throws an exception. Calling `where()` alone does not create an active binding; `where()` creates a `Carrier` describing the mappings, while `run()`/`call()` executes the operation with those mappings.

### Example: reading context from a deeply called method

```java
public final class DynamicScopeDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private DynamicScopeDemo() { }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-2048")
                .run(DynamicScopeDemo::handleRequest);

        System.out.println("Bound after request: " + REQUEST_ID.isBound());
    }

    private static void handleRequest() {
        service();
    }

    private static void service() {
        repository();
    }

    private static void repository() {
        writeAuditLog();
    }

    private static void writeAuditLog() {
        System.out.println("Audit request " + REQUEST_ID.get());
    }
}
```

Output:

```text
Audit request req-2048
Bound after request: false
```

`writeAuditLog()` does not receive `requestId`, yet it still reads the binding because it is called within the dynamic scope of `run()`. When `run()` ends, the key returns to the unbound state on the current thread.

## Rebinding: creating a new binding in a nested scope

Suppose the current request is running under user `alice`. During a section of processing, an operation needs to run under the service account `support-bot`. The same key can be rebound in a nested `run()`:

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void handleRequest() {
    ScopedValue.where(USER, "alice").run(() -> {
        System.out.println(USER.get()); // alice

        runAsService();

        System.out.println(USER.get()); // alice
    });
}

static void runAsService() {
    ScopedValue.where(USER, "support-bot").run(() -> {
        System.out.println(USER.get()); // support-bot
        writeAuditLog();
    });
}

static void writeAuditLog() {
    System.out.println("Audit user: " + USER.get());
}
```

Output:

```text
alice
support-bot
Audit user: support-bot
alice
```

In `runAsService()`, the `support-bot` binding shadows the `alice` binding. `writeAuditLog()` is called inside the nested scope, so it reads `support-bot`. After the inner `run()` ends, the outer scope's `alice` binding is automatically restored.

Rebinding does not modify the value bound in the outer scope. It creates a separate binding for a nested execution block. There is no need to save the old value in a variable and reassign it manually in a `finally` block.

## Multiple keys in the same scope

An operation may require several contextual values, such as tenant and user. Mappings can be accumulated in a `Carrier`:

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void processRequest() {
    ScopedValue.where(TENANT, "tenant-acme")
            .where(USER, "alice")
            .run(() -> {
                System.out.println(TENANT.get()); // tenant-acme
                System.out.println(USER.get());   // alice
                loadOrders();
            });
}

static void loadOrders() {
    System.out.printf("Load orders for %s in %s%n", USER.get(), TENANT.get());
}
```

`Carrier` is immutable and thread-safe. Each call to `where()` on a `Carrier` creates a new `Carrier`; the original object is unmodified. If the `Carrier` already has a mapping for a key, a subsequent `where()` on that `Carrier` replaces the mapping in the new Carrier.

This differs from rebinding in dynamic scope:

- `carrier.where(KEY, value)` constructs a new set of mappings before executing an operation.
- `ScopedValue.where(KEY, value).run(...)` inside an already running operation creates a nested dynamic scope and temporarily shadows the active binding.

Group related fields into an immutable `record` and bind one ScopedValue if the context has multiple attributes:

```java
record RequestContext(String requestId, String tenantId, String userId) { }

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

static void handle(RequestContext context) {
    ScopedValue.where(CONTEXT, context).run(() -> service());
}

static void service() {
    RequestContext context = CONTEXT.get();
    repository(context.tenantId());
}
```

The Javadoc notes that ScopedValue is designed for a relatively small number of keys. A context object reduces the number of keys to bind and groups data sharing a lifecycle into a single clear type.

## Restoring bindings when an operation ends

`run()` and `call()` guarantee that bindings in the Carrier are restored when the operation ends normally or via an exception. If the key was previously unbound, after the operation finishes it returns to the unbound state. If the key already had a binding from an outer scope, the previous binding is restored.

| Situation | State after operation finishes |
|---|---|
| Key was unbound before `run()` | Unbound |
| Key was bound to `outer`, nested operation binds `inner` | Reverts to `outer` |
| `run()` returns normally | Binding established by `run()` is removed |
| `run()` throws an exception | Binding established by `run()` is removed; exception is propagated |
| `call()` returns a result | Binding is removed/restored, result is returned |
| `call()` throws an exception | Binding is removed/restored, exception is propagated |

### Restoring after an exception in a nested scope

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void demonstrateExceptionRestore() {
    ScopedValue.where(USER, "alice").run(() -> {
        try {
            ScopedValue.where(USER, "temporary-user").run(() -> {
                System.out.println(USER.get()); // temporary-user
                throw new IllegalStateException("operation failed");
            });
        } catch (IllegalStateException ex) {
            System.out.println("Caught: " + ex.getMessage());
        }

        System.out.println(USER.get()); // alice
    });

    System.out.println(USER.isBound()); // false
}
```

Output:

```text
temporary-user
Caught: operation failed
alice
false
```

The exception exits the inner `run()`, so the `temporary-user` binding ends. Because the exception is caught inside the outer scope, the outer operation continues with the `alice` binding. When the outer `run()` finishes, the key becomes unbound.

### Using `call()` when a result needs to be returned

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static String greeting() {
    return ScopedValue.where(USER, "alice")
            .call(() -> "Hello, " + USER.get());
}
```

`call()` returns `Hello, alice`, and then the `USER` binding is restored to how it was before the call. `CallableOp` allows the operation to return a result and throw an exception; `call()` propagates that exception out after restoring the binding.

## Distinguishing unbound from a binding with value `null`

The API allows `where(key, null)`, so a ScopedValue can be bound while having a `null` value. `get()` returns the bound value; if the key is unbound, `get()` throws `NoSuchElementException`. When you need to distinguish the two states, use `isBound()`:

```java
private static final ScopedValue<String> OPTIONAL_LABEL =
        ScopedValue.newInstance();

ScopedValue.where(OPTIONAL_LABEL, null).run(() -> {
    System.out.println(OPTIONAL_LABEL.isBound()); // true
    System.out.println(OPTIONAL_LABEL.get() == null); // true
});

System.out.println(OPTIONAL_LABEL.isBound()); // false
```

`orElse(other)` returns the bound value or the fallback value when unbound; the `other` argument must not be `null`. If a missing binding is an error, use `get()` or `orElseThrow()` instead of inventing a default value that might hide a flow bug.

## Dynamic scope is per-thread

A ScopedValue binding is tied to the current thread. Synchronous calls deep down the stack on the same thread read the active binding. Creating a new `Thread`, submitting a task to an `ExecutorService`, or running a callback on an executor does not automatically propagate the binding to that thread.

The JDK supports binding inheritance in structured concurrency: when a `StructuredTaskScope` is opened while bindings are active, the scope captures those bindings and child tasks forked within the scope can read them. This structure keeps child tasks within the lifetime of the parent operation. However, `StructuredTaskScope` remains in preview in JDK 27; only ScopedValue itself is a stable API. If the application has not adopted preview APIs, pass context explicitly or use your framework's context propagation mechanism.

The bound object should be immutable if shared across multiple tasks. ScopedValue controls the binding lifecycle; it does not automatically make a mutable object thread-safe.

## Best practices to follow

1. **Bind at operation boundaries.** For example, establish request context at the start of a request or principal at the start of a unit of work.
2. **Keep keys with appropriate visibility.** Typically declare `private static final ScopedValue<Context>`; the key object is the capability to access the bound data.
3. **Use rebinding for temporary changes.** Rebind the same key in nested `run()`/`call()` when part of the work needs a different context; then let the API restore the outer value.
4. **Do not manage restoration manually.** There is no need for `remove()` or manually reassigning old values; `run()` and `call()` handle both normal and exceptional exits.
5. **Group related context.** Use an immutable `record` if multiple attributes share a lifecycle, rather than creating too many separate ScopedValues.
6. **Prefer immutable data.** If values are inherited across structured tasks, every concurrent reader should see an immutable object or properly synchronized access.
7. **Do not assume bindings propagate automatically across executors.** Clearly identify thread boundaries and how context is passed to asynchronous tasks.
8. **Use parameters when data is a direct input.** ScopedValue is helpful for cross-cutting context across layers; it does not replace all method parameters.
9. **Use `isBound()` when null carries meaning.** `get() == null` is not enough to conclude a key is unbound.

## Compiling and running

ScopedValue has been an official API since Java 25. Examples using only `ScopedValue`, `Carrier`, `run()`, and `call()` can be compiled without enabling preview:

```bash
javac --release 25 ScopedValueScopeDemo.java
java ScopedValueScopeDemo
```

If using JDK 26 or 27, replace the `--release` level with your project's target version. Only examples using `StructuredTaskScope` need preview enabled on JDK 27; do not enable preview for ordinary ScopedValue examples.

## References

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — finalization of Scoped Values in Java 25.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, per-thread binding, rebinding, null, and read APIs.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — immutable Carrier, `where()`, `run()`, and `call()`; including restoration rules on completion or exception.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — limitations and rules for inheriting scoped-value bindings into subtasks; the API remains preview.
