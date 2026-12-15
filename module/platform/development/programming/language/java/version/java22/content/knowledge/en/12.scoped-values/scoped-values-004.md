# Binding Values with ScopedValue.where and Executing Within run or call Scope

`ScopedValue` allows a method to pass data unidirectionally to deeply called methods without forwarding the data through every parameter. The caller creates a binding using `ScopedValue.where(key, value)`, then executes a task within the scope of the binding using `Carrier.run()` or `Carrier.call()`. When the task finishes, the binding is automatically restored or returns to the unbound state.

Scoped Values went through multiple experimental releases in Java: incubator in JDK 20 (JEP 429), and preview in JDK 21 (JEP 446), JDK 22 (JEP 464), JDK 23 (JEP 481), and JDK 24 (JEP 487). JEP 506 finalized the API in JDK 25. On JDK 25 and JDK 27, `ScopedValue`, `ScopedValue.Carrier`, `run()`, and `call()` are final APIs in `java.base`, requiring neither `--enable-preview` nor an incubator module.

## 1. When Is ScopedValue Needed?

Normally, Java passes data through method parameters. This remains the clearest way when a method directly needs a value. However, in a deep call chain, perhaps only the first method and a callback at the end need to know the request ID, current user, or tracing information. Intermediate methods must accept and forward parameters even when they do not use them.

For example, a request flow might pass through a controller, service, repository, and finally reach a logging component. If every method had to accept `requestId`, the signatures of many classes would depend on the same contextual detail.

`ScopedValue` creates a binding within a dynamic execution scope. Methods called directly or indirectly inside that scope can read the value through the same `ScopedValue` key, provided they have access to the key.

| Need | Suitable Approach |
| --- | --- |
| A method needs an explicit input value | Regular parameter passing. |
| Multiple deep methods in the same task need to read a shared context passed only from caller to callee | `ScopedValue`. |
| Mutable state tied to a thread and updated at multiple points | Consider `ThreadLocal` or an appropriate state mechanism; `ScopedValue` does not provide `set()`/`remove()`. |
| Passing context across an executor task without automatic inheritance | Wrap the task with `Carrier.run()` or `Carrier.call()`. |

## 2. API Components

`ScopedValue<T>` is a key of type `T`. Create a key using `ScopedValue.newInstance()`. A new key is initially unbound on any thread.

`ScopedValue.where(key, value)` creates a `ScopedValue.Carrier` containing a mapping between the key and value. A Carrier can accumulate multiple mappings by chaining `where` calls. Bindings take effect only when `run()` or `call()` is called on the carrier.

| API | Role |
| --- | --- |
| `ScopedValue.newInstance()` | Creates a new `ScopedValue` key, initially unbound. |
| `ScopedValue.where(key, value)` | Creates a Carrier containing one binding. |
| `Carrier.where(key, value)` | Creates a new Carrier with an added or replaced binding for that key. |
| `Carrier.run(Runnable)` | Runs a task without a return value within the binding scope. |
| `Carrier.call(ScopedValue.CallableOp)` | Runs a task with a return value within the binding scope. |
| `ScopedValue.get()` | Reads the key's binding on the current thread. |
| `ScopedValue.isBound()` | Checks whether the key is currently bound on the current thread. |
| `ScopedValue.orElse(value)` | Reads the value if bound; otherwise returns the default value. |
| `ScopedValue.orElseThrow(supplier)` | Reads the value if bound; otherwise throws the exception created by the supplier. |

`Carrier` is immutable and thread-safe. Each call to `where` returns a new Carrier; it does not modify the original Carrier. If the Carrier already has a mapping for the same key, the subsequent `where` call replaces the value in that new Carrier.

## 3. Using run to Execute Tasks Without a Return Value

`run()` accepts a `Runnable`. While `Runnable.run()` and the entire chain of methods it calls are executing, the keys in the Carrier are bound to their corresponding values on the current thread.

The following example uses an immutable `record` to group request information:

```java
public final class ScopedValueRunExample {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String userId) {}

    public static void main(String[] args) {
        RequestContext context = new RequestContext("req-42", "user-17");

        ScopedValue.where(CURRENT_REQUEST, context)
                .run(ScopedValueRunExample::handleRequest);
    }

    private static void handleRequest() {
        loadOrder();
    }

    private static void loadOrder() {
        RequestContext context = CURRENT_REQUEST.get();
        System.out.printf("request=%s, user=%s%n",
                context.requestId(), context.userId());
    }
}
```

`main` creates the context and binds it to `CURRENT_REQUEST`. `handleRequest()` and `loadOrder()` do not need to accept extra parameters, yet `loadOrder()` can still read the context via `CURRENT_REQUEST.get()`.

`ScopedValue` belongs to the `java.lang` package, so no separate import is needed. The example can be compiled and run on JDK 25 and later, including JDK 27, without enabling preview:

```bash
javac --release 25 ScopedValueRunExample.java
java ScopedValueRunExample
```

## 4. Using call to Execute Tasks with a Result

When a task needs to return a result, use `Carrier.call()`. `call()` accepts a `ScopedValue.CallableOp`, returns the value produced by the task, and allows exceptions from the task to propagate back to the caller.

```java
public final class ScopedValueCallExample {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String userId) {}

    public static void main(String[] args) {
        RequestContext context = new RequestContext("req-73", "user-21");

        String auditLine = ScopedValue.where(CURRENT_REQUEST, context)
                .call(ScopedValueCallExample::createAuditLine);

        System.out.println(auditLine);
    }

    private static String createAuditLine() {
        RequestContext context = CURRENT_REQUEST.get();
        return "request=" + context.requestId()
                + ", user=" + context.userId();
    }
}
```

`call()` returns the `String` produced by `createAuditLine()`. If the task can throw a checked exception, `CallableOp` allows declaring and propagating that exception to the caller; the method calling `call()` must handle or declare the corresponding exception.

Choose based on the task's result:

- Use `run()` when you only need to perform an action, such as handling a request or logging.
- Use `call()` when you need to receive a result, such as building a response, computing a sum, or querying data.

## 5. Binding Multiple Values by Chaining where

A Carrier can hold multiple bindings. Call `where` again on the Carrier to add another key:

```java
import java.util.Locale;

public final class MultipleBindingsExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<Locale> CURRENT_LOCALE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-88")
                .where(CURRENT_LOCALE, Locale.forLanguageTag("vi-VN"))
                .run(MultipleBindingsExample::handleRequest);
    }

    private static void handleRequest() {
        System.out.println("request=" + REQUEST_ID.get());
        System.out.println("locale=" + CURRENT_LOCALE.get());
    }
}
```

Inside `handleRequest()`, both keys are bound. A Carrier can also be created beforehand and have `run()` or `call()` invoked later:

```java
var requestBindings = ScopedValue.where(REQUEST_ID, "req-88")
        .where(CURRENT_LOCALE, Locale.forLanguageTag("vi-VN"));

requestBindings.run(MultipleBindingsExample::handleRequest);
```

A Carrier is just an immutable set of mappings. Creating a Carrier does not activate the bindings; bindings begin when `run()` or `call()` is called.

If multiple fields always belong to the same context, group them into a `record` or equivalent immutable type and bind a single `ScopedValue`. Scoped Values are designed to be used with a relatively small number of keys; grouping the context keeps the API readable and avoids creating too many independent keys.

## 6. Nested Scopes and Rebinding

A key that is currently bound can be rebound in a nested dynamic scope. The new value is active only for the duration of the inner `run()` or `call()`. When the inner scope ends, the outer scope's value is restored.

```java
public final class RebindingExample {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-A").run(() -> {
            printTenant(); // tenant-A

            ScopedValue.where(TENANT, "tenant-B")
                    .run(RebindingExample::printTenant); // tenant-B

            printTenant(); // tenant-A is restored
        });
    }

    private static void printTenant() {
        System.out.println(TENANT.get());
    }
}
```

The flow can be understood as follows:

```text
Unbound
    |
    +-- run(TENANT = tenant-A)
            |
            |-- get() -> tenant-A
            |
            +-- run(TENANT = tenant-B)
            |       |
            |       +-- get() -> tenant-B
            |       |
            |       +-- inner scope ends
            |
            +-- get() -> tenant-A
            |
            +-- outer scope ends
    |
    +-- returns to unbound
```

Rebinding is useful when a request passes through a processing step that needs to temporarily switch tenant, locale, or security context. The inner processing sees the new value; afterward, the caller continues with the old value.

## 7. Bindings Are Restored Even When Exceptions Occur

When a `run()` or `call()` task finishes normally or throws an exception, all bindings established by that scope are restored. If there was a prior binding for the same key, the previous value is restored; if there was no prior binding, the key returns to the unbound state.

```java
public final class ExceptionScopeExample {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-A").run(() -> {
            try {
                ScopedValue.where(TENANT, "tenant-B").run(() -> {
                    System.out.println(TENANT.get()); // tenant-B
                    throw new IllegalStateException("request failed");
                });
            } catch (IllegalStateException ex) {
                System.out.println(ex.getMessage());
            }

            System.out.println(TENANT.get()); // tenant-A
        });
    }
}
```

There is no need to call `remove()` in `finally`. Restoring bindings is part of the semantics of `run()` and `call()`. Exceptions still propagate back to the caller according to standard Java rules; `ScopedValue` does not swallow or handle task errors on its own.

## 8. Reading a Key When Unbound

`get()` is valid only when the key is bound on the current thread. If unbound, `get()` throws `NoSuchElementException`.

```java
private static final ScopedValue<String> CURRENT_USER =
        ScopedValue.newInstance();

static void printCurrentUser() {
    if (CURRENT_USER.isBound()) {
        System.out.println(CURRENT_USER.get());
    } else {
        System.out.println("No user context");
    }
}
```

If the unbound case has a valid default value, `orElse()` can be used:

```java
String user = CURRENT_USER.orElse("anonymous");
```

If the binding is required to exist, use `orElseThrow()` to report a meaningful error:

```java
String user = CURRENT_USER.orElseThrow(
        () -> new IllegalStateException("Missing user context"));
```

`isBound()` clearly distinguishes two cases: the key is unbound vs. the key is bound to a value. In context design, avoid binding `null` so that checking and reading values remain easy to understand.

## 9. How Is ScopedValue Tied to Threads?

`ScopedValue` bindings are per-thread. If two threads execute two different Carriers with the same key, each thread reads the value it bound within its own scope.

Do not assume that a binding automatically appears in every new thread, executor, or asynchronous callback. Java documentation describes sharing bindings to child threads in structured cases, specifically `StructuredTaskScope`. However, `StructuredTaskScope` is still in preview on JDK 27 under JEP 533 (seventh preview). Therefore, do not use it as a stable API or include `StructuredTaskScope` code in the default runnable examples in this article.

### Explicitly Propagating Bindings to an Executor

With a regular executor, you can hold the Carrier and wrap the task with `run()` or `call()` when the task actually runs on a worker thread. This uses the stable `ScopedValue` API without relying on preview inheritance mechanisms:

```java
import java.util.concurrent.Executors;

public final class ExecutorPropagationExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        var bindings = ScopedValue.where(REQUEST_ID, "req-91");

        try (var executor = Executors.newFixedThreadPool(2)) {
            var future = executor.submit(
                    () -> bindings.run(ExecutorPropagationExample::handle));
            future.get();
        }
    }

    private static void handle() {
        System.out.println("request=" + REQUEST_ID.get());
    }
}
```

Here, the Carrier is created on the calling thread, but `bindings.run(...)` is executed on a worker thread. The binding is established for the worker while `handle()` runs and restored afterward. If the `bindings.run(...)` wrapper is removed and only `ExecutorPropagationExample::handle` is submitted, do not expect the worker to be able to read `REQUEST_ID`.

## 10. Comparing ScopedValue with ThreadLocal

| Aspect | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Goal | Pass data unidirectionally from caller to callee. | Store state tied to a thread. |
| Lifecycle | Binding is bounded by `run()` or `call()`. | Value persists on the thread until changed or removed. |
| Changing value | No `set()`; create a new binding with a Carrier in a new scope. | Can call `set()` from anywhere with the key. |
| Cleanup | Automatically restored when the scope ends. | Often must call `remove()` in time, especially when using thread pools. |
| Read scope | Code with a reference to the key running within the binding scope. | Code with a reference to the `ThreadLocal` on the current thread. |
| Suitable use cases | Request context, principal, tenant, locale, or tracing context passed downward only. | Mutable state that truly belongs to a thread. |

`ScopedValue` does not automatically make the bound object immutable. If the value is a mutable object shared across multiple threads, the application must still ensure synchronized access. Using a `record` with immutable components is a suitable choice for many kinds of request context.

## 11. Design Principles and Common Mistakes

1. **Keep key visibility narrow.** Declare `private static final ScopedValue<Context>` when possible. `ScopedValue` acts as a capability: only code with access to the key can read the value.
2. **Bind at task boundaries.** Establish the context when beginning to handle a request or job; let inner methods read it as needed.
3. **Prefer immutable values.** The binding cannot be mutated within the current scope, but the bound object can still be mutable.
4. **Group context sensibly.** If multiple fields always travel together, group them into a `record` and bind one key instead of creating too many `ScopedValue` instances.
5. **Use run or call appropriately.** `run()` for tasks without a return value; `call()` for tasks with a result.
6. **Do not read outside the scope.** Use `get()` when the binding is required; use `isBound()`, `orElse()`, or `orElseThrow()` as appropriate.
7. **Propagate explicitly through executors.** Wrap tasks with `Carrier.run()` or `Carrier.call()` if worker threads need the context.
8. **Do not confuse with StructuredTaskScope.** On JDK 27, `StructuredTaskScope` is still in preview; using it requires enabling preview for the exact JDK and accepting that the API may change. Stable examples should use `ScopedValue` alone or pass context explicitly.

## 12. API History and Migration Notes

| JDK | JEP | Status |
| --- | --- | --- |
| JDK 20 | JEP 429 | Incubator. |
| JDK 21 | JEP 446 | First preview. |
| JDK 22 | JEP 464 | Second preview. |
| JDK 23 | JEP 481 | Third preview. |
| JDK 24 | JEP 487 | Fourth preview; API moved to fluent style. |
| JDK 25 | JEP 506 | Final API. |
| JDK 27 | — | Stable API, no preview flags needed. |

An important change during the preview process was removing `ScopedValue.runWhere()` and `ScopedValue.callWhere()`. The current API uses `ScopedValue.where(key, value)` to create a Carrier, then calls `Carrier.run()` or `Carrier.call()`. When reading examples from JDK 20–23, do not copy those old preview methods into modern applications.

Structured Concurrency is a separate feature. On JDK 27, `StructuredTaskScope` is still in its seventh preview under JEP 533. `ScopedValue` being stable does not make `StructuredTaskScope` stable; if `StructuredTaskScope` is used in a JDK 27 project, preview must still be enabled for that JDK version. The JDK 27 Javadoc for `Carrier.run()` and `Carrier.call()` also notes `StructureViolationException` (preview) when a task creates a `StructuredTaskScope` without closing the scope before finishing. When using `ScopedValue` without creating a `StructuredTaskScope`, the stable examples in this article do not require preview.

## References

- [JEP 429: Scoped Values (Incubator)](https://openjdk.org/jeps/429) — incubator stage in JDK 20.
- [JEP 446: Scoped Values (Preview)](https://openjdk.org/jeps/446) — first preview in JDK 21.
- [JEP 464: Scoped Values (Second Preview)](https://openjdk.org/jeps/464) — preview in JDK 22.
- [JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481) — preview in JDK 23.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — preview in JDK 24 and change to fluent API.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — API finalization in JDK 25.
- [ScopedValue, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — binding, rebinding, per-thread behavior, and current API status.
- [ScopedValue.Carrier, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `where`, `run`, and `call`.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — preview status of Structured Concurrency in JDK 27.
- [Preview Features, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html) — list of preview APIs in JDK 27.
