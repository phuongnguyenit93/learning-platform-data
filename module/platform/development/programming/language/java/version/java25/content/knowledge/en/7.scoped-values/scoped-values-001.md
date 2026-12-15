# Purpose and Official Status of ScopedValue in Java 25

## Learning Objectives

In Java, data is typically passed through **method parameters**: a request passing through a controller, service, repository, and intermediate layers must forward details such as a request ID or tenant ID. There are values that many methods deep in the call chain need to read, without needing to modify them. **`ScopedValue`** is designed for this exact scenario: **passing context unidirectionally from caller to callee, strictly within a well-defined execution scope**.

In **Java 25**, `java.lang.ScopedValue` is an **official (final/permanent)** API under **JEP 506 — Scoped Values**. You do not need to enable preview features to use `ScopedValue` in JDK 25. This differs from earlier JDK releases that experimented with the API in preview status; this lesson only uses the standardized names and behavior in Java 25.

This lesson belongs to the **ScopedValue** chapter of the **JAVA_VERSION_JAVA25** learning module, focusing on modern Java knowledge that remains applicable in practice. After this lesson, you will be able to:

1. Explain what problem `ScopedValue` solves and why it is not a global variable or a freely mutable `ThreadLocal`.
2. Create a `ScopedValue<T>` key, bind a value using `ScopedValue.where(...).run(...)` or `call(...)`, and read it with `get()`.
3. Understand **dynamic scope**, rebinding, and restoring bindings after a scope completes or throws an exception.
4. Distinguish between the **immutability of a binding** and the mutability of the referenced object.
5. Know the limits of context propagation across threads, executors, virtual threads, and its relation to structured concurrency.
6. Choose appropriate use cases, write tests, identify pitfalls, and evaluate migration from `ThreadLocal`.

> **Environment:** Use JDK 25 or later with the official `java.lang.ScopedValue` API. The code snippets are plain Java and require no third-party libraries. When integrating with web, logging, or tracing frameworks, check that framework's context propagation mechanism; `ScopedValue` does not automatically connect to MDC, OpenTelemetry, or framework executors.

## 1. The Problem: Passing Context Across Multiple Call Layers

Suppose a system processes an order lookup request. The controller receives `requestId` and calls down through several layers:

~~~text
HTTP request
  └─ OrderController.handle(requestId, orderId)
       └─ OrderService.find(requestId, orderId)
            └─ OrderRepository.load(requestId, orderId)
                 └─ AuditLogger.record(requestId, action)
~~~

If every method must accept `requestId`, many signatures will carry a parameter that intermediate layers **do not use**, only forward. This is **explicit parameter passing**, and it remains a clear choice suitable for most business data.

However, for **read-only** context used deep in the call stack—such as a request ID, locale, or temporary processing configuration—passing it through every layer can clutter APIs. Previously, many applications used `ThreadLocal` to store per-thread data without adding parameters to methods.

`ScopedValue` provides a way to **implicitly pass context** with a **lifetime bounded by the call structure**. The caller creates the binding, direct or indirect callees with access to the key can read the value within the scope, and when the scope ends, the binding is automatically restored.

~~~mermaid
flowchart TB
    START["Outside scope<br/>REQUEST_ID is unbound"] --> BIND["ScopedValue.where(REQUEST_ID, req-42).run(...)"]
    BIND --> A["Controller"]
    A --> B["Service"]
    B --> C["Repository"]
    C --> D["Audit reads REQUEST_ID.get()"]
    D --> END["Exit run/call<br/>Previous binding is restored"]
~~~

**Key takeaway:** data follows the **dynamic scope** of executing `run`/`call`, rather than being a mutable variable that persists indefinitely in a thread pool.

## 2. Official Status in Java 25

| Item | Status in Java 25 | What Learners Need to Do |
|---|---|---|
| `java.lang.ScopedValue` | **Official API**, JEP 506 | Use with JDK 25 without preview flags |
| `ScopedValue.where(...)` and `ScopedValue.Carrier` | Official API | Use to create temporary bindings |
| `run`, `call`, `get`, `isBound`, `orElse`, `orElseThrow` | Official API | Use according to Java SE 25 behavior |
| Virtual threads | Official Java feature | Can be combined with `ScopedValue`, but do not assume automatic binding inheritance when creating arbitrary threads |
| `StructuredTaskScope` | **Preview in Java 25** under JEP 505 | Know it as the structured inheritance mechanism, but do not treat preview code as a stable production API |
| `ThreadLocal` | Still a valid Java API | Continue using it when mutable per-thread data or legacy library compatibility is needed; do not treat it as removed |

**Distinguish between the two JEPs:** **JEP 506** finalized `ScopedValue`, whereas **JEP 505** is `Structured Concurrency` in its fifth preview in Java 25. Do not infer that `ScopedValue` is still in preview just because Javadoc examples mention `StructuredTaskScope`.

Some older articles use API forms from the preview era. When learning Java 25, prefer the standard forms:

~~~java
ScopedValue.where(KEY, value).run(() -> work());
~~~

Or:

~~~java
Result result = ScopedValue.where(KEY, value).call(() -> calculate());
~~~

Use the exact current types and signatures in the [Java SE 25 ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), rather than copying unverified experimental patterns.

## 3. API Components

`ScopedValue<T>` is a **key** used to access a value of type `T` currently bound in the active scope. This class resides in `java.lang`, so `import java.lang.ScopedValue;` is not required.

| API | Meaning | Notes |
|---|---|---|
| `ScopedValue.newInstance()` | Creates an unbound `ScopedValue<T>` key | Keys are typically declared `private static final` |
| `ScopedValue.where(KEY, value)` | Creates a `Carrier` containing a key → value mapping | Does not execute code or bind to the thread just by creating the Carrier |
| `carrier.where(OTHER_KEY, value)` | Returns a new `Carrier` with an added/replaced mapping | A Carrier can hold multiple keys |
| `carrier.run(Runnable)` | Runs a void operation with the active bindings | Bindings are restored on completion, even if an exception is thrown |
| `carrier.call(CallableOp)` | Runs an operation returning a result, possibly throwing an exception | Suitable for computations or queries |
| `KEY.get()` | Reads the current binding | Throws `NoSuchElementException` if unbound |
| `KEY.isBound()` | Checks whether the key is bound in the current thread | Does not require exception handling |
| `KEY.orElse(fallback)` | Reads the value or returns fallback if unbound | Does not modify the binding |
| `KEY.orElseThrow(supplier)` | Reads the value or throws an exception from the supplier | Useful when context is mandatory |

There is no `KEY.set(value)` or `KEY.remove()` like in `ThreadLocal`. To change the **binding being read**, open a **nested scope** with a new binding. When the inner scope ends, the previous binding takes effect again.

### 3.1. Key vs. Value

~~~java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
~~~

`REQUEST_ID` is a **key object** that can be reused across many requests. Do not create a new key on every read or store the value in a mutable static field.

For example, two independent requests can use the same `REQUEST_ID` key:

~~~java
ScopedValue.where(REQUEST_ID, "req-A").run(() -> process());
ScopedValue.where(REQUEST_ID, "req-B").run(() -> process());
~~~

`process()` reads the value from the active binding in its dynamic scope, not from a globally updated static field.

## 4. Complete Example: `run`, `get`, `isBound`

Create `ScopedValueIntro.java`:

~~~java
public final class ScopedValueIntro {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println("Before scope: " + REQUEST_ID.isBound());

        ScopedValue.where(REQUEST_ID, "req-42")
                .run(ScopedValueIntro::handleRequest);

        System.out.println("After scope: " + REQUEST_ID.isBound());
    }

    private static void handleRequest() {
        service();
    }

    private static void service() {
        audit();
    }

    private static void audit() {
        System.out.println("Inside scope: " + REQUEST_ID.get());
    }
}
~~~

Compile and run with JDK 25:

~~~bash
java -version
javac -version
javac ScopedValueIntro.java
java ScopedValueIntro
~~~

Output:

~~~text
Before scope: false
Inside scope: req-42
After scope: false
~~~

In the example above, `handleRequest` and `service` **do not accept** `requestId` as a parameter. They do not even need to know about the `REQUEST_ID` key; only `audit` uses the key when it actually needs the data.

`run` does not create a new thread: the operation executes on the **thread calling `run`**. When the lambda or method reference returns, the binding is restored to its previous state.

## 5. `call` and Immutable Data Contexts

If a processing step needs to return a result, use `call`. Group related information into **an immutable record** instead of creating many separate keys:

~~~java
public final class RequestContextExample {

    private record RequestContext(
            String requestId,
            String tenantId,
            String locale
    ) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        RequestContext context =
                new RequestContext("req-99", "tenant-blue", "vi-VN");

        String result = ScopedValue.where(CONTEXT, context)
                .call(RequestContextExample::renderResponse);

        System.out.println(result);
    }

    private static String renderResponse() {
        RequestContext context = CONTEXT.get();
        return "request=" + context.requestId()
                + ", tenant=" + context.tenantId()
                + ", locale=" + context.locale();
    }
}
~~~

Output:

~~~text
request=req-99, tenant=tenant-blue, locale=vi-VN
~~~

`call` returns the result of the operation. `ScopedValue.Carrier` accepts `ScopedValue.CallableOp` so the callback can return data or throw exceptions matching its signature.

**Why use a record?** `RequestContext` groups correlated values into an object with a stable reference. With immutable `String` components, sharing context is easier to reason about. In a real application, validate incoming data at the boundary before constructing the context; a record itself does not perform authentication or authorization.

### 5.1. Binding Multiple Keys When Needed

When pieces of information have different lifetimes or read permissions, you can use multiple keys:

~~~java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

private static final ScopedValue<String> REGION =
        ScopedValue.newInstance();

static void work() {
    ScopedValue.where(REQUEST_ID, "req-100")
            .where(REGION, "ap-southeast")
            .run(() -> {
                System.out.println(REQUEST_ID.get());
                System.out.println(REGION.get());
            });
}
~~~

`Carrier.where(...)` creates a **new Carrier** with an additional mapping; it does not update a global variable and does not bind anything to the thread before `run` or `call` begins.

In many cases, a single `ScopedValue<RequestContext>` is sufficient and avoids the overhead and management of too many individual keys.

## 6. Dynamic Scope and Rebinding

`ScopedValue` ties a value to the **execution lifetime of a dynamic scope**. When a nested scope rebinds the same key, code in the inner scope sees the new value; when exiting the inner scope, code sees the previous value again.

~~~java
public final class RebindingDemo {
    private static final ScopedValue<String> LANGUAGE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(LANGUAGE.isBound()); // false

        ScopedValue.where(LANGUAGE, "vi-VN").run(() -> {
            show("outer");

            ScopedValue.where(LANGUAGE, "en-US").run(() -> {
                show("inner");
            });

            show("outer again");
        });

        System.out.println(LANGUAGE.isBound()); // false
    }

    private static void show(String label) {
        System.out.println(label + ": " + LANGUAGE.get());
    }
}
~~~

Output:

~~~text
false
outer: vi-VN
inner: en-US
outer again: vi-VN
false
~~~

A timeline diagram:

~~~text
Unbound
  └── where(LANGUAGE, "vi-VN").run(...)
        LANGUAGE.get() => vi-VN
        └── where(LANGUAGE, "en-US").run(...)
              LANGUAGE.get() => en-US
        LANGUAGE.get() => vi-VN
Unbound
~~~

This is **rebinding**, not calling `set` to mutate an existing binding. A callee with access to the key can open a nested scope with a new value, but cannot silently alter the caller's binding after the inner scope exits.

### 6.1. What If an Exception Occurs Inside the Scope?

A major advantage is that bindings are restored structurally when the callback completes, **even when it terminates by throwing an exception**.

~~~java
public final class ExceptionDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "outer").run(() -> {
            try {
                ScopedValue.where(REQUEST_ID, "inner").run(() -> {
                    System.out.println(REQUEST_ID.get()); // inner
                    throw new IllegalStateException("Simulated error");
                });
            } catch (IllegalStateException ex) {
                System.out.println(REQUEST_ID.get()); // outer
            }
        });

        System.out.println(REQUEST_ID.isBound()); // false
    }
}
~~~

There is no need to call `remove()` in a `finally` block as in typical `ThreadLocal` management. However, **other resources** such as file handles, sockets, and database transactions still need to be released using appropriate mechanisms; automatic binding restoration is not a resource-closing mechanism.

## 7. Reading Values When Unbound

A `ScopedValue` created via `newInstance()` is initially **unbound**. Calling `get()` outside a scope in Java 25 throws `NoSuchElementException`.

~~~java
import java.util.NoSuchElementException;

public final class MissingBindingDemo {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(USER.isBound());    // false
        System.out.println(USER.orElse("guest")); // guest

        try {
            USER.get();
        } catch (NoSuchElementException ex) {
            System.out.println("No binding");
        }

        String value = ScopedValue.where(USER, "alice")
                .call(() -> USER.orElseThrow(
                    () -> new IllegalStateException("Missing user")));

        System.out.println(value); // alice
    }
}
~~~

Practical rules:

- **`get()`** when you are certain you are inside a bound scope and want to catch programming errors if it is missing.
- **`isBound()`** when your logic allows the context to be either present or absent.
- **`orElse(defaultValue)`** when a sensible fallback value exists.
- **`orElseThrow(supplier)`** when the context is mandatory and you want to throw an exception with clearer business or diagnostic meaning.

Each method only **reads** the binding in the current thread. None of them creates a new binding or modifies external values.

## 8. How Do ScopedValue and ThreadLocal Differ?

`ThreadLocal<T>` remains a supported Java API and has legitimate use cases. The difference lies in **purpose and data lifetime**.

| Aspect | `ScopedValue<T>` | `ThreadLocal<T>` |
|---|---|---|
| Primary goal | Pass **unidirectional, read-only** context from caller → callee | Store per-thread data that can be read/modified |
| Setting a value | Bound inside `where(...).run/call` | `set(value)`, or `initialValue` |
| Modifying binding from callee | No `set`; can rebind in a nested scope | Any callee with the key can `set` on the thread |
| Lifetime | Bounded by dynamic scope; automatically restored | Can persist for the thread's lifetime if `remove` is not called |
| Use in thread pools | Does not assume automatic propagation across tasks | Also does not automatically propagate across tasks; requires manual cleanup |
| Inheritance via structured task scope | Has dedicated support when using structured concurrency | Does not share the same scoped inheritance model |
| Can data be mutable? | Binding reference is stable, **referenced object can be mutable** | Both the reference and the object can be modified |
| When appropriate | Request ID, locale, immutable request context, temporary query config | Legacy integration or per-thread data requiring intentional updates |

Example of `ThreadLocal` in a thread pool:

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

static void process(String id) {
    REQUEST_ID.set(id);
    try {
        // Call logic needing request ID
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

If `remove()` is forgotten, a subsequent task on the same worker thread may read stale data. `ScopedValue` creates a binding for the scope and restores it on exit, reducing the risk of **context leaks across requests reusing threads**.

**Do not mechanically replace every `ThreadLocal` with `ScopedValue`.** If an algorithm truly needs to update per-thread state, an immutable context-passing model will not fully satisfy it. If a framework uses `ThreadLocal`/MDC, you must also check its supported integration and migration mechanisms rather than just renaming classes.

## 9. “Immutable Binding” Does Not Mean “Immutable Object”

A `ScopedValue<List<String>>` can hold a reference to an `ArrayList`. Even though nothing can alter the **binding** outside a nested scope, code that obtains the list can still call `add` or `remove`:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class MutableValueExample {
    private static final ScopedValue<List<String>> ITEMS =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        List<String> items = new ArrayList<>();

        ScopedValue.where(ITEMS, items).run(() -> {
            ITEMS.get().add("A");
        });

        System.out.println(items); // [A]
    }
}
~~~

This example is **syntactically valid**, but it illustrates an **anti-pattern** if the intent is to pass read-only context. Do not claim that `ScopedValue` makes all inner data safe from mutation or race conditions.

Prefer:

~~~java
record RequestContext(String requestId, String tenantId) {}
~~~

For collections, use immutable copies (`List.copyOf`, `Map.copyOf`) where appropriate. If multiple threads read and write a mutable object concurrently, proper synchronization is required just as with any shared Java data.

**Good design:** create an immutable context at the boundary, validate the data, bind it once for the processing flow, and only use `get()` to read. Do not use a mutable object as a workaround for `ScopedValue` lacking `set()`.

## 10. Thread Confinement and Propagation Limits

A `ScopedValue` binding is **bound to the thread** executing `run/call`. Calling deeper methods on the same thread preserves the binding, but that does not mean every newly created thread, `ExecutorService`, asynchronous callback, or scheduler automatically inherits the binding.

### 10.1. Demonstration with a Manually Created Virtual Thread

Virtual threads are an official feature of modern Java. However, a **directly created** virtual thread does not automatically inherit `ScopedValue` bindings from the caller:

~~~java
public final class ThreadBoundaryDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-parent").run(() -> {
            System.out.println("parent: " + REQUEST_ID.get());

            Thread child = Thread.ofVirtual().start(() -> {
                System.out.println("child bound: "
                        + REQUEST_ID.isBound());
            });

            try {
                child.join();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });
    }
}
~~~

Typical output:

~~~text
parent: req-parent
child bound: false
~~~

**Key point:** do not assume context in a parent thread is automatically propagated to every concurrent task. If a self-managed thread needs context, you must pass or bind it explicitly by design while ensuring data lifetime and safety.

### 10.2. Structured Concurrency Is a Special Case

Java SE 25 supports `ScopedValue` binding inheritance in **structured child threads** created by `StructuredTaskScope` via `fork`, under the rule that child tasks complete before the parent leaves the corresponding scope.

However, **`StructuredTaskScope` is still a preview API in Java 25** (JEP 505). Because this lesson prioritizes stabilized knowledge, it does not use `StructuredTaskScope` as a production coding example without preview flags. When a project intentionally experiments with structured concurrency, you must enable preview flags per your JDK documentation and accept potential API changes in future releases.

This distinction is important:

| Way of Creating Work | Can You Rely on Automatic ScopedValue Inheritance? |
|---|---|
| Synchronous method call on the same thread | **Yes**, within the currently bound dynamic scope |
| Nested `ScopedValue.where(...).run(...)` on the same thread | **Yes**, with rebinding and restoration |
| Creating a custom `Thread` or `Thread.ofVirtual()` | **Do not assume so** |
| Submitting a task to a standard `ExecutorService` | **Do not assume so** |
| Forking a child via `StructuredTaskScope` per API rules | **Supports structured inheritance**, but `StructuredTaskScope` is preview in Java 25 |
| Sending a message via Kafka/HTTP to another process | **No**, requires protocol/framework context propagation |

### 10.3. ScopedValue Does Not Replace Distributed Tracing

`ScopedValue` is a mechanism for managing context within the execution of a JVM. It does **not** automatically create traces/spans, inject W3C Trace Context over HTTP, write to MDC, or propagate data to message brokers.

For example, a web framework placing a request context into a `ScopedValue` is an implementation choice of that framework. With callback APIs, executors, Reactor, `CompletableFuture`, or messaging, check the appropriate context propagation mechanism. **Do not conclude that a trace will remain continuous simply because part of the code uses `ScopedValue`.**

## 11. Guidelines for Designing Context in Real Applications

A practical request context design can expose a small public API while keeping the key private inside a manager class:

~~~java
public final class RequestContextScope {

    public record Context(
            String requestId,
            String tenantId
    ) {}

    private static final ScopedValue<Context> CURRENT =
            ScopedValue.newInstance();

    private RequestContextScope() {}

    public static void runWith(Context context, Runnable action) {
        ScopedValue.where(CURRENT, context).run(action);
    }

    public static Context current() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException(
                        "No request context in the current scope"));
    }
}
~~~

Usage example:

~~~java
public final class ServiceExample {

    public static void main(String[] args) {
        var context = new RequestContextScope.Context(
                "req-123", "tenant-blue");

        RequestContextScope.runWith(context,
                ServiceExample::handleRequest);
    }

    private static void handleRequest() {
        String tenantId = RequestContextScope.current().tenantId();
        System.out.println("Processing tenant: " + tenantId);
    }
}
~~~

Here, context consumers can only read via `current()`; the `CURRENT` key is encapsulated in `RequestContextScope`. This helps control where bindings are created, limits arbitrary rebinding by other classes, and makes missing-context errors clearer.

**Security boundary:** do not use `ScopedValue` alone as an authentication or authorization mechanism. Context must be built from verified data; the authorization layer must still validate actions against policies. Do not treat a request ID or tenant ID in the context as absolute proof of security if it has not been verified.

### 11.1. Tool Selection Diagram

~~~mermaid
flowchart TD
    A["Need to pass data across calls?"] --> B{"Is the info part of the explicit business contract?"}
    B -->|Yes| P["Prefer explicit parameters"]
    B -->|No| C{"Read-only within a single dynamic scope?"}
    C -->|Yes| S["Consider ScopedValue"]
    C -->|No| D{"Need updatable per-thread state?"}
    D -->|Yes| T["Consider ThreadLocal / other state structures"]
    D -->|No| E["Redesign data lifetime / ownership"]
    S --> F{"Across threads / processes?"}
    F -->|Yes| G["Design explicit propagation, check concurrency APIs"]
    F -->|No| H["Bind one scope, read along the call chain"]
~~~

Not all context belongs in `ScopedValue`. For parameters directly tied to business outcomes such as `orderId`, `amount`, and `currency`, explicit parameter passing keeps method contracts clear and easy to test. `ScopedValue` is best suited for **auxiliary context needed across many places**.

## 12. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `cannot find symbol: ScopedValue` | JDK/toolchain is below 25 or `--release` is too low | Check `java -version`, `javac -version`, `--release 25` |
| Example asks to enable preview for `ScopedValue` | Documentation refers to an older preview release | Follow Java SE 25 / final JEP 506 documentation |
| Calling `KEY.get()` throws `NoSuchElementException` | No binding exists in the current thread | Create a scope with `where` or handle `isBound`/`orElse` |
| Created `Carrier` but `isBound()` is still false | `where` only prepares the mapping without running `run`/`call` | Execute the callback inside the scope |
| Context is lost across an executor | Scope does not automatically propagate across arbitrary tasks | Pass/bind context explicitly or use appropriate concurrency integration |
| Context holds an unexpected value after an inner call | Inside a nested rebinding scope | Check nested `where` structure and read order |
| Inner data still gets modified | Bound object is mutable | Use an immutable context or synchronize when necessary |
| Assuming `ScopedValue` creates `traceId`/MDC automatically | Confusing context storage with instrumentation | Configure tracing/logging frameworks separately |
| Reading another request's value | Context created/bound improperly at boundary or passed wrongly between tasks | Check ownership, input validation, and lifetime |
| Overusing many keys makes management hard | Scattering context across too many `ScopedValue` instances | Group related values into an immutable record |
| Using `ScopedValue` to share mutable state between threads | Wrong API goal, race condition risk | Use proper state management and synchronization |

Some older examples may use different method names from the preview phase. In Java 25, use **`ScopedValue.where(KEY, value).run(...)`**, **`call(...)`**, and the getters published in Java SE 25 rather than porting unverified old API names.

## 13. Testing Behavior Instead of Just Inspecting Output

Important tests should verify **binding lifetime** and **zero leakage between runs**. A test matrix:

| ID | Setup | Expected Outcome |
|---|---|---|
| S1 | Create key with `newInstance()` | `isBound() == false` |
| S2 | Bind in `run`, call through 3 synchronous methods | `get()` reads the same value |
| S3 | Exit `run` | Binding reverts to previous/unbound state |
| S4 | Outer bind `vi-VN`, nested bind `en-US` | Inner scope reads `en-US`; afterward `vi-VN` is restored |
| S5 | Throw exception in inner scope | Outer binding is still restored |
| S6 | `call` returns data | Return value is correct, binding is gone after `call` |
| S7 | `get()` when unbound | Throws `NoSuchElementException` |
| S8 | `orElse` when unbound | Returns fallback without creating a binding |
| S9 | Use same key in two independent threads with different values | Each thread reads its own binding |
| S10 | Create a standalone virtual thread while parent is bound | Does not read parent's binding by default |
| S11 | Bind reference to a mutable list and mutate it | Mutation is visible, proving binding does not make objects immutable |
| S12 | Process two sequential requests in the same thread pool | Once standard scope exits, previous request's binding is gone |

### 13.1. Verification Example with Plain Java Assertions

~~~java
import java.util.NoSuchElementException;

public final class ScopedValueChecks {
    private static final ScopedValue<String> KEY =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        assert !KEY.isBound();

        ScopedValue.where(KEY, "outer").run(() -> {
            assert KEY.get().equals("outer");

            ScopedValue.where(KEY, "inner").run(() -> {
                assert KEY.get().equals("inner");
            });

            assert KEY.get().equals("outer");
        });

        assert !KEY.isBound();

        try {
            KEY.get();
            throw new AssertionError("get() must throw an exception");
        } catch (NoSuchElementException expected) {
            System.out.println("PASS: unbound");
        }
    }
}
~~~

Run with assertions enabled:

~~~bash
javac ScopedValueChecks.java
java -ea ScopedValueChecks
~~~

In a real project, you can convert cases S1–S12 into JUnit 5 tests. Most importantly, test isolation, restoration, and exception paths; do not just check logs to see if the right request ID printed on the happy path.

## 14. Misconceptions to Eliminate When Learning Java 25

| Claim | Assessment |
|---|---|
| “`ScopedValue` is still preview in Java 25” | **False**: JEP 506 is final |
| “Java 25 requires `--enable-preview` to run `ScopedValue`” | **False** if using only the official `ScopedValue` API |
| “All Structured Concurrency tools are also final in Java 25” | **False**: `StructuredTaskScope` is still preview |
| “`ScopedValue` lets callees call `set` like `ThreadLocal`” | **False**: there is no `set`, only scoped rebinding |
| “When a scope ends, bindings cannot leak because they auto-restore” | **True for bindings**, though objects/context passed wrongly via other mechanisms still carry risk |
| “A bound value automatically becomes immutable” | **False**: objects can be mutable |
| “An arbitrary virtual thread always inherits its parent's context” | **False** |
| “`ScopedValue` automatically propagates tracing headers for HTTP/Kafka” | **False** |
| “`ThreadLocal` is removed or no longer valid in Java 25” | **False**: still supported, just has different trade-offs |
| “Using `ScopedValue` is the only way to pass context” | **False**: explicit parameters are often clearer and more appropriate |

## 15. Capstone Practice Exercises

**Exercise A — Request context.** Create a `RequestContext(requestId, tenantId)` record and a `private static final ScopedValue<RequestContext>`. Write a `handle` method that binds the context, `service` calling `audit`, and `audit` only reading the context. Print `isBound()` before/inside/after the scope and verify the results.

**Exercise B — Rebinding.** Within a scope having `tenantId="tenant-blue"`, create a nested scope with `tenantId="tenant-green"` to run another callback. After the callback completes (including when throwing an exception), verify the outer scope still reads the original tenant.

**Exercise C — Context across threads.** Create a self-managed virtual thread inside a scope and demonstrate that the key's `isBound()` can be false. Then pass an immutable `RequestContext` as a parameter to the task and bind it **inside the task** explicitly. Explain why this is a propagation mechanism you designed rather than automatic inheritance.

**Exercise D — Comparison with `ThreadLocal`.** Write two requests running sequentially on a fixed thread. With `ThreadLocal`, test omitting `remove` in an experiment to observe the risk of stale context; restore it using `try/finally`. With `ScopedValue`, use a scope so manual binding cleanup is unnecessary. Do not deploy deliberate leak experiments into production code.

**Exercise E — Technology evaluation.** List three real scenarios: passing `orderId` to a repository, passing a request ID for audit logs, and storing per-thread mutable state. Choose among explicit parameters, `ScopedValue`, or `ThreadLocal`, explaining API clarity, lifetime, testability, and propagation when async execution is involved.

**Acceptance criteria:** code runs on `javac`/JDK 25 without preview flags; clearly explains the differences between **binding**, **value**, **dynamic scope**, and **thread boundary**; includes at least one test proving restoration after an exception.

## 16. Production Adoption Checklist

Before using `ScopedValue` in a real system:

- **Version:** confirm the project genuinely uses JDK 25+ and does not copy preview APIs from JDK 21–24.
- **Purpose:** the value is auxiliary context that needs to be passed unidirectionally from caller to callees.
- **Ownership:** declare the key `private static final` or encapsulate it behind a controlled API.
- **Data:** prefer immutable records; do not put mutable shared state in the context without synchronization.
- **Lifetime:** bind at a clear boundary; avoid keeping a `Carrier` as a “global session” or extending scopes unnecessarily.
- **Reading:** use `get`, `isBound`, `orElse`, `orElseThrow` depending on whether the context is mandatory.
- **Nested scope:** verify rebinding and restoration, including exception paths.
- **Concurrency:** do not assume automatic propagation across executors, `Thread.ofVirtual`, or message brokers.
- **Structured concurrency:** recognize `StructuredTaskScope` is still preview in Java 25 when considering inheritance.
- **Security:** validate context at input boundaries; do not substitute binding presence for authorization checks.
- **Testing:** test multiple requests, threads, exceptions, absence, and context isolation.
- **Performance:** measure on real workloads; do not claim it is always faster than `ThreadLocal` in every case.
- **Documentation:** link directly to JEP 506 and the Java SE 25 API instead of relying on old preview blogs.

## Official References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): describes the feature finalized in Java 25 and the goals of `ScopedValue`.
- [Java SE 25 API — java.lang.ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): API definitions, binding, rebinding, inheritance, and notes comparing with `ThreadLocal`.
- [Java SE 25 API — ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `where`, `run`, `call`, and the lifecycle of mappings.
- [Oracle Java SE 25 Core Libraries — Scoped Values](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): overview guide to `ScopedValue` in the core libraries.
- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview status of `StructuredTaskScope` in Java 25.
- [Java SE 25 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): structured inheritance, noting the API is still preview.
- [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): feature status of Scoped Values and Structured Concurrency at Java 25 release.
