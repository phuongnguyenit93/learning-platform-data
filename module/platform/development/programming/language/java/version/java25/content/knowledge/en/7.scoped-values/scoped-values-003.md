# Binding Values with run or call Within an Execution Scope

## 1. Context and Objectives

Within **JAVA_VERSION_JAVA25**, Java 25 introduces capabilities that remain useful when building modern Java applications: compact source files, module import declarations, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT caches, and JFR observability. In the **ScopedValue** chapter, this topic focuses on **binding a value with `run` or `call` within an execution scope** so a chain of methods can receive context without passing parameters through every layer.

**Version scope:** `ScopedValue` was finalized in **JDK 25 under JEP 506 (Final)**. The examples in this lesson use the official `java.lang.ScopedValue` API of Java 25 and **do not require `--enable-preview`**. Older examples using `ScopedValue.runWhere(...)`, `callWhere(...)`, or preview-era API variants are not syntax you should adopt for Java 25 projects.

After completing this lesson, you will be able to:

1. Create a `ScopedValue<T>` **key** and establish bindings within the scope of `run`/`call`.
2. Distinguish **`Carrier.run(Runnable)`** from **`Carrier.call(ScopedValue.CallableOp)`**.
3. Accurately describe **dynamic scope**: a binding is active during direct and indirect calls on the current thread, and is automatically restored upon normal completion or throwing an exception.
4. Handle unbound cases, nested rebinding, and multiple values in a single `Carrier`.
5. Distinguish per-thread binding from **automatic context propagation to async executors**, avoiding false assumptions about inheritance.
6. Evaluate when `ScopedValue` is more appropriate than `ThreadLocal` or explicit parameters, along with safety limits and testability.

## 2. The Problem: Passing Context Through Multiple Method Layers

Suppose each application request carries `requestId` and `tenantId`. The HTTP layer calls a service, the service calls a repository, and then other business methods are invoked. A very explicit way to write this is:

```java
String handle(String requestId, String tenantId) {
    return process(requestId, tenantId);
}

String process(String requestId, String tenantId) {
    return createInvoice(requestId, tenantId);
}

String createInvoice(String requestId, String tenantId) {
    return tenantId + ":" + requestId;
}
```

This is not wrong: **explicit parameters remain the best choice** when context is a primary input to a method and the call chain is short. But when dozens of intermediate methods merely **forward** context unrelated to their direct logic, parameter lists easily become unwieldy.

`ScopedValue` provides a mechanism for **unidirectional context passing within a dynamic scope**:

- **The caller** chooses the value and binds it to a key for a segment of execution.
- Methods invoked within that segment can read the value via the key if they **have access to the key object itself**.
- A callee cannot call `set(...)` to mutate the caller's binding as with `ThreadLocal`; if it needs a different value, it opens a **nested scope**.
- The binding automatically ends when the operation passed to `run` or `call` completes, even if an exception occurs.

```mermaid
flowchart TD
    A["request entry / caller"] --> B["ScopedValue.where(KEY, value)"]
    B --> C["run(...) or call(...)"]
    C --> D["Service A"]
    D --> E["Service B"]
    E --> F["KEY.get(): reads current binding"]
    C --> G["Operation completes / throws"]
    G --> H["Restores previous binding<br/>or becomes unbound"]
```

There is no global mutable variable holding “one requestId shared by all requests”. **The key object can be shared**, while **the bound value is determined per thread and dynamic scope**.

## 3. Java 25 APIs to Remember

`ScopedValue` is in `java.lang`, so no explicit `import` is needed. Create a key with `ScopedValue.newInstance()`:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
```

A key is initially **unbound** to any value. Merely calling `ScopedValue.where(KEY, value)` creates a `ScopedValue.Carrier` holding the mapping—it **does not yet make the value active on the current thread**. The value becomes bound when `run(...)` or `call(...)` is invoked on the Carrier.

| Java 25 API | Role | Key Points |
|---|---|---|
| `ScopedValue.<T>newInstance()` | Creates an unbound key of type `T` | Typically declared `private static final` |
| `ScopedValue.where(KEY, value)` | Creates a `Carrier` with one mapping | Does not bind immediately |
| `carrier.where(OTHER, value)` | Creates a new Carrier with an added/replaced mapping | Carrier is **immutable** |
| `carrier.run(Runnable)` | Binds keys for the duration of a non-returning task | Returns `void` |
| `carrier.call(CallableOp<R, X>)` | Binds keys for the duration of a value-returning task | Returns `R`, can propagate exception of type `X` |
| `KEY.get()` | Reads the bound value on the current thread | Throws `NoSuchElementException` if unbound |
| `KEY.isBound()` | Checks whether the current thread has a binding | Does not check application-wide state |
| `KEY.orElse(defaultValue)` | Reads or returns fallback | Suitable for optional context |
| `KEY.orElseThrow(supplier)` | Reads or throws a custom exception | Suitable when context is an invariant |
| `carrier.get(KEY)` | Reads a mapping **inside the Carrier**, independent of dynamic scope | Throws an error if the Carrier does not contain the key |

The official generic signature of `call` is:

```java
<R, X extends Throwable> R call(
        ScopedValue.CallableOp<? extends R, X> operation) throws X
```

This is **`ScopedValue.CallableOp`**, not `Callable.call()` on a thread pool. This distinction matters when using lambdas that throw checked exceptions.

### Key Naming and Visibility

Keep keys `private static final` whenever possible. The API documentation treats a key as a **capability**: code holding a reference to the key can read its binding. If other classes need to access context, expose a **controlled accessor** instead of making the key public or exposing all context to every module.

## 4. Using `run`: Binding to Execute a Non-Returning Task

A complete single-class example with `main`, runnable on Java 25:

```java
public class RunExample {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handleRequest(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            log("start");
            processInvoice();
            log("done");
        });
    }

    static void processInvoice() {
        log("invoice created");
    }

    static void log(String message) {
        System.out.println("[" + REQUEST_ID.get() + "] " + message);
    }

    public static void main(String[] args) {
        System.out.println("before bound: " + REQUEST_ID.isBound());
        handleRequest("req-101");
        System.out.println("after bound: " + REQUEST_ID.isBound());
    }
}
```

Save as `RunExample.java` and run:

```bash
javac --release 25 RunExample.java
java RunExample
```

Output:

```text
before bound: false
[req-101] start
[req-101] invoice created
[req-101] done
after bound: false
```

Three takeaways:

1. `ScopedValue.where(...)` **does not invoke** `processInvoice()`; `run(...)` is what executes the lambda with the binding active.
2. `processInvoice()` and `log()` read `REQUEST_ID` even though they do not accept `requestId` in their signatures. That is **dynamic scope**, not limited to code within the same lambda block.
3. After `run` returns, `REQUEST_ID` is no longer bound on this thread (assuming it was unbound beforehand). No `remove()` call is needed as with `ThreadLocal`.

**`run` returns no value:** `Runnable.run()` has a `void` return type. When you need a return value from an operation, use `call` instead of mutating an external variable just to capture the result.

## 5. Using `call`: Binding and Returning a Result

Example handling a query with tenant context:

```java
public class CallExample {

    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    static String findInvoice(String number) {
        // Placeholder data demonstrating context usage.
        return TENANT.get() + "/invoice/" + number;
    }

    static String lookup(String tenant, String number) {
        return ScopedValue.where(TENANT, tenant)
                .call(() -> findInvoice(number));
    }

    public static void main(String[] args) {
        String result = lookup("tenant-a", "INV-42");
        System.out.println(result);
        System.out.println("outside: " + TENANT.isBound());
    }
}
```

Output:

```text
tenant-a/invoice/INV-42
outside: false
```

Here `call`:

- Binds `TENANT` for the duration of the lambda.
- Returns the string produced by `findInvoice(...)`.
- Restores the binding to its prior state when the lambda returns.

### `call` Supports Checked Exceptions

Unlike `Runnable`, `ScopedValue.CallableOp<R, X>` lets the lambda throw checked exceptions so the caller can declare or catch them. For example:

```java
import java.io.IOException;

public class CheckedCallExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static String readDocument(String path) throws IOException {
        if (path.isBlank()) {
            throw new IOException("Missing path in " + REQUEST_ID.get());
        }
        return REQUEST_ID.get() + ": " + path;
    }

    static String execute(String path) throws IOException {
        return ScopedValue.where(REQUEST_ID, "req-102")
                .call(() -> readDocument(path));
    }

    public static void main(String[] args) throws IOException {
        System.out.println(execute("report.txt"));
    }
}
```

No `--enable-preview` flag is needed for `call` in Java 25. `IOException` is declared on `execute` and `main` just like any normal checked-exception call. Do not use `run` with a lambda that needs to throw an unhandled checked exception; `Runnable.run()` does not allow it.

## 6. Dynamic Scope: Why Values Are Automatically Restored

**Lexical scope** refers to where code is written inside a block. **Dynamic scope** refers to the actual chain of methods invoked while the operation is still running.

```text
caller
  -> ScopedValue.where(KEY, "A").run(
       service()
         -> repository()
           -> KEY.get()  // A
     )
  -> KEY.isBound() // false, if previously unbound
```

The binding is not permanently attached to `service()`, `repository()`, or every call to `repository()`. It is only active while those methods execute **inside the bound operation on the appropriate thread**.

Example:

```java
public class ScopeLifetimeExample {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    static void show() {
        System.out.println(USER.orElse("<unbound>"));
    }

    public static void main(String[] args) {
        show(); // <unbound>

        ScopedValue.where(USER, "Mai").run(() -> {
            show(); // Mai
        });

        show(); // <unbound>
    }
}
```

A common misconception is treating `Carrier` as a context object whose binding can be “turned on” by storing it in a field. In reality, **a Carrier has no on/off state**; the binding is established temporarily **by calling `run` or `call`**.

## 7. Abnormal Termination: Exceptions Do Not Leak Bindings

A key strength of `ScopedValue` is **structured binding restoration** even when the operation throws an exception.

```java
public class ExceptionExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        try {
            ScopedValue.where(REQUEST_ID, "req-failed").run(() -> {
                System.out.println("inside: " + REQUEST_ID.get());
                throw new IllegalStateException("business failure");
            });
        } catch (IllegalStateException ex) {
            System.out.println("caught: " + ex.getMessage());
        }

        System.out.println("bound after exception: " +
                REQUEST_ID.isBound());
    }
}
```

Output:

```text
inside: req-failed
caught: business failure
bound after exception: false
```

`ScopedValue.Carrier.run` and `call` restore bindings whether the operation exits normally **or** abnormally. There is no need for `REQUEST_ID.remove()` in a `finally` block; `ScopedValue` has no `set`/`remove` like `ThreadLocal`.

**Limitation:** automatic binding cleanup does not mean other resources are automatically cleaned up. Files, connections, transactions, locks, or HTTP responses still require `try-with-resources`, `finally`, or their own lifecycle management per contract.

## 8. Rebinding: Same Key, Different Value in Nested Scopes

Java 25 allows **rebinding** a key in an inner dynamic scope. When the inner scope ends, the outer scope's binding is restored.

```java
public class RebindingExample {
    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    static void printLocale(String phase) {
        System.out.println(phase + ": " + LOCALE.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(LOCALE, "vi-VN").run(() -> {
            printLocale("outer 1");  // vi-VN

            ScopedValue.where(LOCALE, "en-US").run(() -> {
                printLocale("inner"); // en-US
            });

            printLocale("outer 2");  // vi-VN
        });

        System.out.println("bound at end: " + LOCALE.isBound());
    }
}
```

```text
outer 1: vi-VN
inner: en-US
outer 2: vi-VN
bound at end: false
```

```mermaid
flowchart TD
    A["KEY: unbound"] --> B["run: bind vi-VN"]
    B --> C["Outer scope reads vi-VN"]
    C --> D["Nested run: rebind en-US"]
    D --> E["Inner scope reads en-US"]
    E --> F["Inner scope ends, restore vi-VN"]
    F --> G["Outer scope ends, unbound"]
```

There is no in-place mutation of the current binding: `where(LOCALE, "en-US")` simply opens **a new binding for the duration of the nested scope**. This is **scoped shadowing**, not `ThreadLocal.set(...)`.

### When an Inner Scope Throws an Exception

If the inner `run` throws an exception, as stack unwinding leaves the inner scope, the outer scope's `vi-VN` binding is still restored. If the exception continues propagating out of the outer scope, the outer binding is removed as well. The mechanism behaves in **LIFO** order following the stack of dynamic scopes.

## 9. Multiple Keys in a Single `Carrier`

A request often carries multiple attributes. Java 25 supports chaining `where(...)` on `ScopedValue.Carrier`:

```java
import java.util.Locale;

public class MultiBindingExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<Locale> LOCALE =
            ScopedValue.newInstance();

    static String renderGreeting() {
        String message = LOCALE.get().getLanguage().equals("vi")
                ? "Xin chào"
                : "Hello";

        return message + " [" + REQUEST_ID.get() + "]";
    }

    public static void main(String[] args) {
        var carrier = ScopedValue
                .where(REQUEST_ID, "req-103")
                .where(LOCALE, Locale.forLanguageTag("vi-VN"));

        System.out.println(REQUEST_ID.isBound()); // false
        System.out.println(carrier.get(REQUEST_ID)); // req-103

        String greeting = carrier.call(MultiBindingExample::renderGreeting);
        System.out.println(greeting);
        System.out.println(REQUEST_ID.isBound()); // false
    }
}
```

Key points:

- `ScopedValue.where(...)` returns a `Carrier`; `Carrier.where(...)` returns a **new Carrier**.
- `Carrier` is **immutable and thread-safe**. Adding a mapping does not modify the previous Carrier.
- `Carrier.get(KEY)` reads the **mapping stored in the Carrier**, so it can be queried before `run`/`call` binds anything on the thread.
- `KEY.get()` reads the **active binding on the thread**, so before `carrier.call(...)` in the example it has no value yet.
- A Carrier can be reused across multiple calls, though you should not hold a Carrier containing sensitive request context longer than necessary or pass it to untrusted code.

If a Carrier has multiple mappings for the same key, the **last** mapping for that key is used when running the operation; the original Carrier is not mutated.

## 10. Reading When Unbound: `get`, `isBound`, and Fallbacks

A `ScopedValue` key has no implicit default binding. Before or after a dynamic scope, the key may be unbound.

```java
public class LookupExample {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    static String optionalTenant() {
        return TENANT.orElse("public");
    }

    static String requiredTenant() {
        return TENANT.orElseThrow(
                () -> new IllegalStateException("Tenant context is missing"));
    }

    public static void main(String[] args) {
        System.out.println(TENANT.isBound());     // false
        System.out.println(optionalTenant());     // public

        try {
            requiredTenant();
        } catch (IllegalStateException ex) {
            System.out.println(ex.getMessage());
        }

        ScopedValue.where(TENANT, "tenant-a").run(() -> {
            System.out.println(TENANT.get());     // tenant-a
            System.out.println(requiredTenant()); // tenant-a
        });
    }
}
```

| Read Method | When Bound | When Unbound | When to Use |
|---|---|---|---|
| `TENANT.get()` | Returns value | `NoSuchElementException` | When binding is guaranteed |
| `TENANT.isBound()` | `true` | `false` | Check before reading |
| `TENANT.orElse("public")` | Bound value | `"public"` | Context has a valid fallback |
| `TENANT.orElseThrow(...)` | Bound value | Throws supplier's exception | Context is mandatory |

**Do not use fallbacks to mask security errors.** For instance, if `tenantId` determines which data may be accessed, silently defaulting an unbound tenant to `"public"` could query the wrong tenant's data. Fail fast, verify principal/authorization, and keep **carrying context** separate from **enforcing authorization**.

**Null values:** the API allows a binding to hold `null`, but application code should generally use validated non-null values to avoid confusing “bound to null” with “unbound”. Do not use `null` as an implicit signal of missing context.

## 11. Practical Pattern: Immutable Request Context and Controlled Accessors

A clean architectural pattern is **grouping related context into an immutable record**, binding a single key, and providing accessors:

```java
import java.util.Objects;

public final class RequestContexts {

    public record RequestContext(String requestId, String tenantId) {
        public RequestContext {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(tenantId);
            if (requestId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("Missing request context");
            }
        }
    }

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestContexts() {}

    public static RequestContext current() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException("No request context"));
    }

    public static void runWith(RequestContext context, Runnable action) {
        ScopedValue.where(CURRENT, Objects.requireNonNull(context))
                .run(Objects.requireNonNull(action));
    }

    public static <R, X extends Throwable> R callWith(
            RequestContext context,
            ScopedValue.CallableOp<? extends R, X> action) throws X {

        return ScopedValue.where(CURRENT, Objects.requireNonNull(context))
                .call(Objects.requireNonNull(action));
    }
}
```

Using it from an entry point:

```java
public class RequestService {
    String createInvoice() {
        var context = RequestContexts.current();
        return context.tenantId() + ":" + context.requestId();
    }

    public static void main(String[] args) {
        var context = new RequestContexts.RequestContext(
                "req-104", "tenant-a");

        var service = new RequestService();

        String result = RequestContexts.callWith(
                context, service::createInvoice);

        System.out.println(result); // tenant-a:req-104
    }
}
```

Benefits:

1. The key stays **private**; other components only read through `current()`.
2. The context has a clear name, type, and validation; there is no sprawl of uncontrolled keys.
3. `runWith`/`callWith` clearly mark the **boundary** where context starts and ends.
4. When the context structure changes, code only needs to update the record/accessors rather than repeating `where` calls across modules.

**Safety limits:** a record is only immutable if its components are truly immutable or properly protected. Records holding a mutable `List`, mutable `Map`, or token-bearing objects still require defensive copies and data policies. `ScopedValue` **does not automatically encrypt, hide, or authenticate** data.

## 12. Thread Boundaries: Does Not Automatically “Flow” Across Executors

The Java 25 Javadoc defines bindings **per running thread**. They do not automatically follow every `ExecutorService.submit(...)`, `CompletableFuture.supplyAsync(...)`, message queue callback, or `@Async` framework call.

Example using a virtual-thread executor **without** creating a structured task scope:

```java
import java.util.concurrent.Executors;

public class AsyncBoundaryExample {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            ScopedValue.where(REQUEST, "req-parent").run(() -> {
                // Child task runs on a new thread and does not inherit this binding.
                var task = executor.submit(
                        () -> System.out.println(
                                REQUEST.orElse("<not-bound>")));

                try {
                    task.get();
                } catch (Exception ex) {
                    throw new RuntimeException(ex);
                }
            });
        }
    }
}
```

The expected output in the ordinary async task thread is `<not-bound>`. Do not assume that “virtual thread” automatically inherits all dynamically scoped bindings from the calling thread.

### When You Must Run Work Through an Independent Async Executor

Define the **business boundary and required context**, then bind explicitly inside the task rather than assuming the thread pool will forward it:

```java
import java.util.concurrent.Executors;

public class ExplicitAsyncBinding {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            String requestId = "req-async-105";

            var future = executor.submit(() ->
                    ScopedValue.where(REQUEST_ID, requestId)
                            .call(() -> "processed: " + REQUEST_ID.get()));

            System.out.println(future.get());
        }
    }
}
```

Here we **explicitly pass `requestId` into the lambda** and **bind it on the executing thread itself**. This is an explicit, auditable decision; avoid capturing secrets or mutable objects whose lifetime exceeds what is required.

### Structured Concurrency in Java 25

`ScopedValue` supports **structured binding inheritance** with `StructuredTaskScope`, because the parent scope guarantees subtasks complete/close within the proper lifecycle. However, **`StructuredTaskScope` is still a preview API in JDK 25** (JEP 505); using it requires preview configuration and accepting API evolution. Given the requirement to prioritize **stabilized** knowledge, this lesson **does not use preview APIs as mandatory examples**.

For applications adopting structured concurrency in a matching release, consult the JDK documentation on capture and inheritance rules; do not conflate that case with ordinary executors. Observability contexts from OpenTelemetry, Micrometer, Spring, or distributed tracing also have their own propagation mechanisms and must not be assumed to be replaced by `ScopedValue`.

## 13. When to Use `ScopedValue` Instead of `ThreadLocal`?

`ThreadLocal` remains a valid Java API. It has not “been removed,” nor must “every application migrate”—rather, the two APIs fit different data models.

| Criterion | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Core model | Temporary binding in a dynamic scope | Value attached to a thread, with `set`/`remove` |
| Changing value mid-execution | Rebind using a **nested scope** | Can call `set` directly |
| End of lifetime | Auto-restored after `run`/`call` | Requires managing `remove()`/lifecycle |
| Passing down synchronous call chain | Well-suited | Possible |
| Inheritance across ordinary executors | Not automatic | `ThreadLocal` is also not automatic; `InheritableThreadLocal` has separate mechanics and risks |
| Use with structured concurrency | Supports structured binding inheritance | Different model, requires careful evaluation |
| Long-lived mutable per-worker data | Not ideal | May fit depending on design and cleanup |
| Official status as of Java 25 | JEP 506 **final** | Long-standing API, still supported |

**Prefer `ScopedValue`** for unidirectional read-only context tied to an operation's lifetime: request IDs, internal trace metadata, locale, verified tenant context, and other immutable attributes.

**Prefer explicit parameters** if the method genuinely needs that data as a clear business input or the call chain is shallow. **Do not overuse scopes** to replace every parameter and create hidden dependencies that are hard to test.

**Consider keeping `ThreadLocal`** if the system truly needs mutable per-thread state with proper cleanup. When migrating, identify which `ThreadLocal` instances frameworks manage and do not arbitrarily replace security, transaction, or tracing framework mechanisms already in place.

## 14. Performance, Security, and Design Mistakes to Avoid

### Performance and Key Cardinality

The Java 25 Javadoc notes that `ScopedValue.get()` looks up scope bindings and uses a small per-thread cache. The feature is designed for a **relatively small number of keys**, enabling fast access, whereas alternating among many keys can reduce cache effectiveness.

Recommendations:

- Group attributes sharing the same lifetime into **one immutable record/context object** where sensible.
- Do not create a new `ScopedValue.newInstance()` on **every request**; reuse `static final` keys.
- Do not guess performance solely from examples; on real workloads, use JMH/JFR to measure and separate binding overhead from business code cost.
- Do not store a `Carrier` containing sensitive data in global caches or long-lived queues.

### Security and Context Responsibility

`ScopedValue` only helps pass context safely by scope: **it is not an authorization system**, does not automatically filter tenant data, does not encrypt tokens, and does not block all ways of keeping a reference to an object.

For example, at the HTTP layer, authenticate the principal and verify allowed requests/tenants before binding. Merely binding a client-supplied `tenantId` does **not** make queries safe. The typical flow is:

```text
HTTP / RPC boundary
    -> authentication & authorization
    -> validate tenant / request metadata
    -> ScopedValue.where(CONTEXT, validatedContext).call(...)
         -> service
             -> repository
    -> binding automatically restored
```

Never build context from untrusted input and let downstream code treat it as authenticated proof.

### Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `ScopedValue.where(...)` without `run`/`call` | Only creates a Carrier, nothing is bound | Invoke an operation on the Carrier |
| Calling `KEY.get()` before or after the scope | `NoSuchElementException` | Bind at the right boundary; use `isBound`/`orElseThrow` where appropriate |
| Expecting `run` to return a value | `run` returns `void` | Use `call` |
| Using `run` with unhandled checked exceptions | Incompatible with `Runnable` | Use `call` or handle the exception |
| Expecting inner rebinding to permanently mutate outer | Binding is restored by scope | Return results via `call` or explicit parameters |
| Treating a Carrier as the active thread context | Wrong semantics | Distinguish `Carrier.get` from `KEY.get` |
| Expecting ordinary executors to inherit context | Key is unbound on workers | Bind explicitly in the worker or use a supported propagation mechanism |
| Using a mutable context shared across threads | Race conditions | Immutable records or proper synchronization |
| Exposing keys as `public static` without control | Expands read/rebind capability | Keep keys private, expose restricted accessors |
| Using scoped values instead of authorization or transactions | Can create data/semantic vulnerabilities | Keep business checks and lifecycles separate |
| Copying `runWhere`/`callWhere` from preview tutorials | Not valid final Java 25 API | Use `ScopedValue.where(...).run(...)` or `.call(...)` |

## 15. Testing `run` and `call` Behavior

Test **in-scope values, post-scope state, rebinding, and exceptions**. If your project uses JUnit Jupiter, for example:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class ScopedValueTests {
    private static final ScopedValue<String> ID =
            ScopedValue.newInstance();

    @Test
    void runBindsOnlyInsideOperation() {
        assertFalse(ID.isBound());

        ScopedValue.where(ID, "req-test").run(() -> {
            assertTrue(ID.isBound());
            assertEquals("req-test", ID.get());
        });

        assertFalse(ID.isBound());
    }

    @Test
    void callReturnsResultAndRestoresBinding() {
        String result = ScopedValue.where(ID, "req-call")
                .call(() -> "value=" + ID.get());

        assertEquals("value=req-call", result);
        assertFalse(ID.isBound());
    }

    @Test
    void nestedBindingDoesNotOverwriteOuter() {
        ScopedValue.where(ID, "outer").run(() -> {
            assertEquals("outer", ID.get());

            ScopedValue.where(ID, "inner").run(() -> {
                assertEquals("inner", ID.get());
            });

            assertEquals("outer", ID.get());
        });

        assertFalse(ID.isBound());
    }

    @Test
    void exceptionRestoresBinding() {
        assertThrows(IOException.class, () ->
                ScopedValue.where(ID, "req-fail").call(() -> {
                    assertEquals("req-fail", ID.get());
                    throw new IOException("expected");
                }));

        assertFalse(ID.isBound());
    }
}
```

JUnit is not bundled with the JDK; add `junit-jupiter` and an appropriate test runner in your build. No preview APIs are needed at this step. For multi-threaded tests, verify that keys on two independent threads hold distinct values and confirm ordinary executors do not unexpectedly inherit bindings.

## 16. Capstone Practice: One Request, Two Branches, and a Temporary Override

Suppose the system receives request `req-778` under tenant `north`. You need to:

1. Bind both `requestId` and `tenant` using `Carrier.where(...).where(...)`.
2. Use `call` to run a method producing a business result string.
3. Inside it, open a nested `run` with the same `requestId` key bound to `req-778/admin` and print a log.
4. Exit the nested `run` and verify `requestId` returns to `req-778`.
5. After the outer `call`, verify both keys are unbound.

A reference solution:

```java
public class Practice {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    static String process() {
        System.out.println("before inner: " + REQUEST.get());

        ScopedValue.where(REQUEST, REQUEST.get() + "/admin").run(() -> {
            System.out.println("inner: " + REQUEST.get());
        });

        System.out.println("after inner: " + REQUEST.get());
        return TENANT.get() + ":" + REQUEST.get();
    }

    public static void main(String[] args) {
        String result = ScopedValue
                .where(REQUEST, "req-778")
                .where(TENANT, "north")
                .call(Practice::process);

        System.out.println("result: " + result);
        System.out.println("request bound? " + REQUEST.isBound());
        System.out.println("tenant bound? " + TENANT.isBound());
    }
}
```

Output:

```text
before inner: req-778
inner: req-778/admin
after inner: req-778
result: north:req-778
request bound? false
tenant bound? false
```

**Passing criteria:** no mutable globals, no `ThreadLocal.set/remove` calls, no preview flags required, and a clear understanding of which value is observed at each point and why `call` returns a result without retaining the binding.

## 17. Code Review Checklist

- [ ] Use the final **Java 25 / JEP 506** API, not obsolete preview patterns like `runWhere`/`callWhere`.
- [ ] Declare `ScopedValue<T>` keys with narrow visibility, typically `private static final`.
- [ ] Distinguish **Carrier mappings** from **active bindings on a thread**.
- [ ] Use `run` for `void` tasks and `call` for tasks returning a value or throwing checked exceptions.
- [ ] Bindings remain active throughout direct/indirect call chains while the operation executes on the appropriate thread.
- [ ] After the operation finishes (including throwing), bindings revert to their prior state.
- [ ] Nested rebinding only shadows temporarily within the inner scope; it does not mutate the outer binding.
- [ ] For multiple keys, use Carrier chaining or a record context instead of manual repetition in many places.
- [ ] When a key is unbound, choose `get`, `isBound`, `orElse`, or `orElseThrow` deliberately.
- [ ] Do not use default fallbacks to bypass missing security or tenant context errors.
- [ ] Do not assume `ExecutorService`, `CompletableFuture`, or `@Async` automatically inherits bindings.
- [ ] If using `StructuredTaskScope` in Java 25, remember it is still a separate **preview API**.
- [ ] Do not treat `ScopedValue` as a replacement for authentication, authorization, transactions, or tracing propagation.
- [ ] Context shared across threads must be immutable or properly synchronized.
- [ ] Unit tests cover lifetime, rebinding, exceptions, `call` return values, and async boundaries.

### Official References

1. [JEP 506 — Scoped Values (Final in JDK 25)](https://openjdk.org/jeps/506)
2. [Oracle Java SE 25 API — java.lang.ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html)
3. [Oracle Java SE 25 API — ScopedValue.Carrier, run and call](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
4. [Oracle Java SE 25 — Scoped Values Developer Guide](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html)
5. [Oracle Java SE 25 API — ScopedValue.CallableOp](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html)
6. [JEP 505 — Structured Concurrency (Fifth Preview) in JDK 25](https://openjdk.org/jeps/505)
7. [Oracle Java SE 25 API — StructuredTaskScope (Preview)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
