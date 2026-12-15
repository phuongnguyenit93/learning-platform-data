# ScopedValue for Scoped Immutable Context

In Java applications, a request often carries a **request ID**, tenant ID, authenticated user info, locale, or observability policies. That data may need to be read deep inside a `controller → service → repository` call chain, even though intermediate methods do not actually process it. Passing parameters through every layer is always explicit, yet can create repetitive parameter lists; storing it in global variables leaks data across requests.

**`ScopedValue<T>`** in Java 27 provides a way to pass **read-only context bounded to an execution scope** (*dynamically scoped, one-way context*). Code at the start of a processing flow binds a **key** to a value, runs a block of work, and the binding automatically ends when that block finishes — even if an exception is thrown. Methods deep inside can read the context if they have access to the key, without adding parameters to every intermediate layer.

This lesson belongs to the chapter **Virtual Threads and Task Context**, module **JAVA_VERSION_JAVA27 — Java 27 and Related Topics**. `ScopedValue` became a **finalized API in JDK 25 (JEP 506)** and remains supported in Java 27: the core examples below **do not require `--enable-preview`**. A related API, `StructuredTaskScope`, remains in **preview in Java 27**, so integration with structured concurrency is explained conceptually rather than used as a required example in a lesson restricted to stable APIs.

## 1. Why is scoped context needed?

Suppose we have calls like these:

```java
String handleRequest(String requestId) {
    return service(requestId);
}

String service(String requestId) {
    return repository(requestId);
}

String repository(String requestId) {
    return "trace=" + requestId;
}
```

If all three layers genuinely use `requestId`, passing the parameter is sensible. Yet when many layers merely **forward** a bundle of context for logging, tracing, or cross-cutting policies, method signatures can become cluttered with non-business concerns.

Another approach is storing context in `ThreadLocal`. That API remains valid and has its own use cases, but for **read-only data flow from caller to callee**, `ScopedValue` expresses the contract more clearly:

- The caller decides the binding **before** running the task.
- Callees may read the current value, but have no `set(...)` method to mutate the active binding.
- Every binding has a **lifecycle tied to the execution block**, without needing to remember `remove()` in `finally`.
- A key can be **rebound** in a nested scope; upon exit, the outer scope's value is automatically restored.

Importantly: this is a context-passing mechanism, **not** a global data store, an automatic security system, or a distributed transaction manager.

## 2. Three components: key, binding, and dynamic scope

One way to visualize it:

```mermaid
flowchart TD
    A["Create ScopedValue key (initially unbound)"] --> B["ScopedValue.where(KEY, value)"]
    B --> C["Carrier.run or Carrier.call"]
    C --> D["Synchronous method calls inside scope"]
    D --> E["KEY.get / isBound / orElse"]
    C --> F["Normal completion or exception"]
    F --> G["Restore previous binding or unbound"]
```

| Concept | Meaning |
|---|---|
| **ScopedValue key** | `ScopedValue<T>` object identifying where context is read; usually a `private static final` field |
| **Binding** | Mapping between a key and a value in the current scope |
| **Carrier** | Object accumulating one or more bindings before executing work |
| **Dynamic scope** | The entire synchronous execution chain inside `run`/`call`, including indirect method calls |
| **Rebinding** | Creating a nested binding for the same key, temporarily shadowing the outer binding |

Dynamic scope differs from the **lexical scope** of local variables. A method defined elsewhere can still read a scoped value when it is **invoked from within** the binding's scope, provided the code has access to the key.

## 3. Creating a key and reading context

Minimal example:

```java
public final class RequestTrace {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static String buildLabel() {
        return "request=" + REQUEST_ID.get();
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-101").run(() -> {
            System.out.println(buildLabel());
        });
    }
}
```

Output:

```text
request=req-101
```

Calling `ScopedValue.newInstance()` creates **an unbound key**, without creating any default value. `ScopedValue.where(REQUEST_ID, "req-101")` returns a `ScopedValue.Carrier`. It is the `run(...)` call itself that establishes the binding **for the executing thread** and runs the task within that scope.

`buildLabel()` takes no `requestId` parameter, yet can read the value via `REQUEST_ID`. Restrict key visibility with `private static final`, then expose only the business accessor methods needed if other classes must read the context.

**Do not confuse them:** `ScopedValue<T>` is a key to access a value; `T` itself does not automatically become immutable. This is an important distinction covered in section 9.

## 4. `run(...)`, `call(...)`, and read operations

Java 27 provides the core API:

| Operation | Purpose | Notes |
|---|---|---|
| `ScopedValue.newInstance()` | Creates a new unbound key | Key is usually held in a static final field |
| `ScopedValue.where(KEY, value)` | Creates a `Carrier` carrying one binding | Does not run the task yet |
| `carrier.run(Runnable)` | Runs a task with no return value | Binding ends automatically after the task |
| `carrier.call(CallableOp)` | Runs a task that returns a value | Exceptions from the task propagate out |
| `KEY.get()` | Reads the current bound value | Throws `NoSuchElementException` if unbound |
| `KEY.isBound()` | Checks whether the key has a binding on the current thread | Does not depend on whether the value is non-`null` |
| `KEY.orElse(fallback)` | Reads if bound, otherwise returns fallback | Does not invoke anything to bind |
| `KEY.orElseThrow(supplier)` | Reads if bound, otherwise throws the supplier's exception | Useful for expressing mandatory context |

Example of `call(...)` returning a string:

```java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

static String tenantLabel() {
    return TENANT.get().toUpperCase(java.util.Locale.ROOT);
}

String label = ScopedValue.where(TENANT, "north")
        .call(() -> "Tenant: " + tenantLabel());

System.out.println(label); // Tenant: NORTH
```

For code outside the class declaring `TENANT`, an appropriate accessor method is needed; the snippet above assumes the lines live in the same class to access the private key.

### 4.1. Unbound state

```java
private static final ScopedValue<String> TRACE =
        ScopedValue.newInstance();

System.out.println(TRACE.isBound());          // false.
System.out.println(TRACE.orElse("none"));     // none.

// TRACE.get(); // Throws NoSuchElementException.
String required = TRACE.orElseThrow(
        () -> new IllegalStateException("Missing trace context"));
```

If context is a **mandatory** part of the contract, use `get()` or `orElseThrow(...)` to surface errors at the point of use rather than silently assigning a default value that could mix up contexts.

### 4.2. Bindings can hold `null`, but avoid it unless needed

The `where(KEY, value)` specification allows `value == null`. In that case:

```java
ScopedValue<String> key = ScopedValue.newInstance();

ScopedValue.where(key, null).run(() -> {
    System.out.println(key.isBound());        // true.
    System.out.println(key.get() == null);    // true.
    System.out.println(key.orElse("default")); // null.
});
```

`orElse(...)` returns the fallback **only when there is no binding**, not when there is a binding to `null`. For request contexts that must always be valid, validate inputs with `Objects.requireNonNull(...)` or validating constructors to avoid two separate ways of representing "missing context."

## 5. Chaining multiple bindings with `Carrier.where(...)`

A request might carry both a request ID and a tenant ID:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
private static final ScopedValue<String> TENANT_ID =
        ScopedValue.newInstance();

static String auditLabel() {
    return TENANT_ID.get() + "/" + REQUEST_ID.get();
}

String label = ScopedValue.where(REQUEST_ID, "req-8")
        .where(TENANT_ID, "shop-a")
        .call(() -> auditLabel());

System.out.println(label); // shop-a/req-8.
```

`ScopedValue.Carrier` is **immutable and thread-safe**. Calling `where(key, value)` on a carrier produces a **new carrier** with the additional binding; it does not mutate the previous carrier. If a key is already present in the carrier, the new carrier's mapping overrides the earlier one.

A carrier only stores the bindings **intended** to be applied; actually attaching the bindings to the thread occurs when calling `run` or `call`. Do not treat creating a carrier as a substitute for starting a scope.

In real programs, if the same group of fields is always passed together, the pattern below is usually better than declaring dozens of separate keys.

## 6. Grouping context into an immutable record

For related fields, use a record describing **a request's context**:

```java
import java.util.Objects;

record RequestContext(String requestId, String tenantId, String locale) {
    RequestContext {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(locale, "locale");
    }
}
```

Then only one key is needed:

```java
private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

static String describeRequest() {
    RequestContext ctx = CONTEXT.get();
    return ctx.tenantId() + " :: " + ctx.requestId();
}

RequestContext ctx = new RequestContext("req-21", "shop-b", "vi-VN");
String result = ScopedValue.where(CONTEXT, ctx)
        .call(() -> describeRequest());
```

A record with `String` components in this example is **observationally immutable**. Grouping related fields:

- Preserves a consistent snapshot of the request context.
- Reduces the number of keys to look up and manage.
- Makes it easy to add validation in the constructor.
- Prevents piecemeal mixing of user info across different requests.

**Note:** records **do not deep-copy automatically**. If a component holds a `List`, `Map`, or mutable object, use defensive copies and ensure inner elements also satisfy the required immutability rules.

## 7. Rebinding in nested scopes

A key can be bound to another value **only within a child scope**:

```java
private static final ScopedValue<String> ROLE =
        ScopedValue.newInstance();

ScopedValue.where(ROLE, "reader").run(() -> {
    System.out.println(ROLE.get()); // reader

    ScopedValue.where(ROLE, "auditor").run(() -> {
        System.out.println(ROLE.get()); // auditor
    });

    System.out.println(ROLE.get()); // reader
});

System.out.println(ROLE.isBound()); // false
```

Binding flow:

```mermaid
flowchart TD
    A["Unbound"] --> B["Outer: ROLE = reader"]
    B --> C["Inner: ROLE = auditor"]
    C --> D["Exit inner: ROLE = reader"]
    D --> E["Exit outer: unbound"]
```

This is **dynamic rebinding**, not a `set` mutating the current value. Code in the inner scope reads only the nearest binding; upon leaving the inner scope, the outer binding remains intact.

One valid use case is temporarily changing a **display context** or an **internal correlation code for a sub-step**. For **security permissions**, never grant higher privileges merely by swapping a `role` string; every authorization decision must rest on actual authentication and authorization checks.

## 8. Scope automatically unwinds even on exceptions

`ScopedValue.Carrier.run(...)` and `call(...)` restore the prior binding when the operation finishes, whether normally or by throwing an exception.

```java
private static final ScopedValue<String> TASK =
        ScopedValue.newInstance();

try {
    ScopedValue.where(TASK, "import").run(() -> {
        System.out.println(TASK.get()); // import
        throw new IllegalStateException("Simulated error");
    });
} catch (IllegalStateException ex) {
    System.out.println("Caught error");
}

System.out.println(TASK.isBound()); // false
```

This reduces the risk of **context leaking into the next request** due to forgetting to clear a `ThreadLocal` reused in a thread pool. However, scoped values do not automatically manage transactions, connections, or file handles: if a task opens those resources, you still need `try-with-resources`, rollbacks, or corresponding cleanup.

### 8.1. Scoped to the call stack, not a "global variable"

If you store a reference to a `Runnable` created inside a scope and **execute it after the scope has ended**, calling `get()` at that later execution time is **not** guaranteed to see the old binding.

```java
private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

Runnable delayed = ScopedValue.where(REQUEST, "req-10")
        .call(() -> (Runnable) () -> System.out.println(REQUEST.isBound()));

delayed.run(); // false: running outside the dynamic scope.
```

A closure can retain references to **value objects** captured by a Java lambda, yet retaining a `Runnable` does not extend the lifetime of a `ScopedValue` binding. If asynchronous work truly needs context, pass an explicit snapshot or use an appropriate structured inheritance mechanism.

## 9. "Immutable binding" does not mean deeply immutable value

Inside a scope, there is no `KEY.set(next)` to arbitrarily update the binding. Yet if `KEY.get()` returns a mutable `ArrayList`, code can still call `list.add(...)`:

```java
ScopedValue<java.util.List<String>> key =
        ScopedValue.newInstance();

var mutable = new java.util.ArrayList<>(java.util.List.of("A"));
ScopedValue.where(key, mutable).run(() -> {
    key.get().add("B"); // Mutates THE SAME OBJECT referenced.
});

System.out.println(mutable); // [A, B].
```

Conclusions:

- ScopedValue protects the **mapping within the dynamic scope**, not the immutability of every attached object.
- If multiple threads can read the same context, use an **immutable object graph**; if it must be mutable, all accesses must be properly synchronized.
- If context holds collections, consider snapshots with `List.copyOf` or `Map.copyOf`; note that they still do not deep-copy mutable elements.
- Do not store frequently changing transaction state, contended counters, or arbitrarily mutable objects in ScopedValue as if it were a lock.

The recommended pattern for request context is **a validated record with immutable components**, bound once at the request boundary and read-only across processing layers.

## 10. Comparison with `ThreadLocal` in Java 27

`ThreadLocal` remains a supported API, not a feature to eliminate at all costs. However, when the requirement is **one-way context passing from caller to callee**, `ScopedValue` usually fits better.

| Criterion | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Establishing context | `where(...).run/call(...)` for a dynamic scope | `set(value)` on the thread |
| Updating after setup | No `set` on current binding; can **rebind in nested scopes** | `set` can be called anytime with key access |
| Lifecycle | Automatically restored when operation ends | Persists until `remove`, overwrite, or thread termination |
| Risk of missed cleanup | Lower thanks to explicit scope | Must manage `remove()`, especially in thread pools |
| Value automatically deeply immutable? | No | No |
| Passing context across threads | Not automatic via plain `Thread.start()`; special support with structured concurrency | `ThreadLocal` is normally not inherited; `InheritableThreadLocal` has separate mechanics |
| Suitable use case | Request/trace/tenant context unchanged along a call flow | Thread-local state that needs to change over time, when design truly requires it |

For example, a `ThreadLocal` passing a request ID in a thread pool needs `finally` cleanup:

```java
private static final ThreadLocal<String> CURRENT_REQUEST = new ThreadLocal<>();

static void process(String requestId) {
    CURRENT_REQUEST.set(requestId);
    try {
        // Call methods that use CURRENT_REQUEST.get().
    } finally {
        CURRENT_REQUEST.remove();
    }
}
```

For the same one-way propagation goal, ScopedValue is usually simpler:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void process(String requestId) {
    ScopedValue.where(REQUEST_ID, requestId)
            .run(() -> performRequest());
}
```

No `remove()` call is needed because the binding ends automatically. If a library depends on a mutable `ThreadLocal` API or genuinely needs to mutate state across stages, redesign the protocol before migrating rather than replacing mechanically.

## 11. Virtual threads: bindings attach to the logical thread, not the carrier thread

**Virtual threads** are a stable API in Java 27. Scoped values can be bound and read on virtual threads just like on platform threads. Each thread running a scope has its **own binding**; do not assume bindings "leak" across virtual threads merely because the JVM may share an underlying OS carrier thread to execute them.

```java
private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

Thread one = Thread.ofVirtual().start(() ->
        ScopedValue.where(REQUEST, "req-A")
                .run(() -> System.out.println(REQUEST.get())));

Thread two = Thread.ofVirtual().start(() ->
        ScopedValue.where(REQUEST, "req-B")
                .run(() -> System.out.println(REQUEST.get())));

one.join();
two.join();
```

The two lines can print **in either order**, yet each line will be `req-A` or `req-B` matching the executing thread's binding. There is no global context variable fought over by the two requests.

### 11.1. Manually created virtual threads do not automatically inherit scoped bindings

This is the easiest point to get wrong:

```java
private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

boolean childBound = ScopedValue.where(REQUEST, "parent-request")
        .call(() -> {
            final java.util.concurrent.atomic.AtomicBoolean seen =
                    new java.util.concurrent.atomic.AtomicBoolean(true);

            Thread child = Thread.ofVirtual().start(() ->
                    seen.set(REQUEST.isBound()));
            child.join();
            return seen.get();
        });

System.out.println(childBound); // false.
```

Even though the parent is inside a binding when starting the child with `Thread.ofVirtual().start(...)`, this is **not** a `StructuredTaskScope`. `ScopedValue` bindings are **not automatically inherited** by threads created in the ordinary way.

If you have a specific reason to pass request context to another thread without using preview APIs, pass an **immutable snapshot** explicitly and **create a new binding in the target thread**:

```java
private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

ScopedValue.where(REQUEST, "req-main").call(() -> {
    String snapshot = REQUEST.get();
    Thread child = Thread.ofVirtual().start(() ->
            ScopedValue.where(REQUEST, snapshot)
                    .run(() -> System.out.println(REQUEST.get())));
    child.join();
    return null;
});
```

This example guarantees the child thread prints `req-main` via an **intentional new binding**. Handle `InterruptedException` when waiting and do not let work escape the request's managed lifecycle. For large volumes of concurrent work, prefer an appropriate structured task-management mechanism; do not spawn a separate thread solely to pass context when a direct call suffices.

## 12. Structured concurrency and inheritance scope

`ScopedValue` is designed to work together with **structured concurrency**: a parent task opens a scope, spawns subtasks inside, and waits for all subtasks to finish before exiting the scope. This enables scoped bindings from the parent task to be inherited by subtasks forked inside a compatible `StructuredTaskScope`.

```mermaid
flowchart TD
    A["Request: bind immutable Context"] --> B["Parent task running"]
    B --> C["StructuredTaskScope opened inside binding"]
    C --> D["Subtask 1: inherits Context"]
    C --> E["Subtask 2: inherits Context"]
    D --> F["join/close: ensures child lifecycles finish"]
    E --> F
    F --> G["Exit parent binding"]
```

**Java 27 status:** `StructuredTaskScope` **remains a preview API**, whereas `ScopedValue` is finalized. Writing code using `StructuredTaskScope` requires accepting the JDK version's preview requirements and tracking spec changes. Because `SPECIAL_NOTE` requires only current stable knowledge, this lesson **does not present `StructuredTaskScope` snippets as production APIs that do not require preview**.

Several important conceptual constraints:

- Bindings active in the parent are **captured when opening the structured task scope** and can be inherited by subtasks created by that scope.
- A subtask can rebind a key inside its own child scope without altering the parent's binding.
- Lifecycle management ensures the parent's binding does not end while subtasks still need that context.
- Do not extrapolate this behavior to `Thread.ofVirtual().start(...)`, an arbitrary executor, a deferred callback, or a `CompletableFuture` with its own execution context.
- Even when bindings are inherited, the shared value itself must still be **immutable** or properly synchronized if accessed by multiple threads.

When evaluating a Java 27 design for long-lived applications, clearly separate the **stable part (ScopedValue)** from the **preview part (StructuredTaskScope)** so you do not introduce unintended preview dependencies.

## 13. Security: keys as capabilities, not identity authentication

A `ScopedValue` key should be treated as a **capability**: code must hold a reference to the key to read the binding. Therefore, keys are usually declared `private static final` and access is wrapped in purposeful methods.

Example:

```java
public final class AuditContext {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private AuditContext() {}

    public static void runWithRequest(String requestId, Runnable action) {
        java.util.Objects.requireNonNull(requestId, "requestId");
        ScopedValue.where(REQUEST_ID, requestId).run(action);
    }

    public static String currentRequestId() {
        return REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Missing request context"));
    }
}
```

Do not expose keys publicly without a clear reason. If a key is public, other code can bind/rebind that key too, not just read it. Still, **hiding the key does not create a complete authorization system**:

- Identity values must come from **trusted authentication**, not client-asserted parameters.
- Before accessing data, check resource permissions against real authorization policies.
- Do not log tokens, passwords, or sensitive data merely because they are held in a ScopedValue.
- Rebinding does not mean a user has been granted new privileges; do not treat an application-assigned `role` string as proof of authorization.
- ScopedValue does not automatically propagate context over HTTP, message queues, or across processes; crossing system boundaries requires explicit formats, validation, and security mechanisms.

## 14. Complete runnable example on JDK 27

Create file `ScopedValueDemo.java`. The example intentionally **uses no preview APIs**:

```java
import java.util.Objects;

public class ScopedValueDemo {
    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String tenantId) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
        }
    }

    static String repository() {
        RequestContext ctx = CONTEXT.get();
        return ctx.tenantId() + ":" + ctx.requestId();
    }

    static String service() {
        return repository();
    }

    public static void main(String[] args) {
        System.out.println("Bound before: " + CONTEXT.isBound());

        RequestContext outer = new RequestContext("req-101", "tenant-A");
        String result = ScopedValue.where(CONTEXT, outer).call(() -> {
            System.out.println("Within: " + service());

            RequestContext inner =
                    new RequestContext("req-102", "tenant-B");
            String nested = ScopedValue.where(CONTEXT, inner)
                    .call(ScopedValueDemo::service);
            System.out.println("Nested: " + nested);

            System.out.println("Restored: " + service());
            return service();
        });

        System.out.println("Result: " + result);
        System.out.println("Bound after: " + CONTEXT.isBound());

        try {
            ScopedValue.where(
                    CONTEXT, new RequestContext("req-error", "tenant-X"))
                    .run(() -> {
                        throw new IllegalStateException("Demo error");
                    });
        } catch (IllegalStateException ex) {
            System.out.println("Error cleaned: " + !CONTEXT.isBound());
        }
    }
}
```

Run:

```bash
java --version
java ScopedValueDemo.java
```

Output:

```text
Bound before: false
Within: tenant-A:req-101
Nested: tenant-B:req-102
Restored: tenant-A:req-101
Result: tenant-A:req-101
Bound after: false
Error cleaned: true
```

The output shows:

1. Before calling `where(...).call(...)`, the key is unbound.
2. Inside the outer scope, `service()` and `repository()` read the same request context without extra parameters.
3. The child scope binds a different context without altering the parent scope.
4. After the child scope ends, the outer context is restored.
5. After the outer scope ends, the key returns to the unbound state.
6. Even when the task throws an exception, the binding is cleaned up.

## 15. Common mistakes and how to handle them

| Mistake | Consequence | Fix |
|---|---|---|
| Calling `KEY.get()` outside a binding | `NoSuchElementException` | Establish scope at the entry point or use `orElseThrow` with a clear message |
| Thinking `ScopedValue.where(KEY, value)` binds immediately | `KEY.get()` still has no context outside `run/call` | Execute `carrier.run(...)` or `carrier.call(...)` |
| Assuming a `null` binding equals unbound | `isBound()` is still `true`, `orElse` may return `null` | Avoid `null` via validation if context must carry a value |
| Trying to call `KEY.set(next)` | ScopedValue has no `set` | Use nested `where(...).run/call(...)` when rebinding is needed |
| Passing a mutable `ArrayList` as shared request context | Value can be mutated even though the binding does not change | Bind immutable records/object graphs and defensive copies |
| Expecting an arbitrary `Thread.ofVirtual().start(...)` to inherit the binding | Child may see an unbound key | Pass an explicit snapshot, bind fresh in child, or use compatible structured concurrency |
| Storing a closure in a scope and running it after the scope ends | No binding remains when the callback runs | Design callback lifecycles and pass context explicitly |
| Assuming ScopedValue propagates context over the network | Requests in another process lack that key/binding | Use explicit propagation protocols, authentication, and data filtering |
| Exposing ScopedValue keys publicly to all code | Other code can bind/rebind the key | Keep keys private and wrap minimal accessor APIs |
| Using ScopedValue as a mutable state store or transaction holder | Unsafe shared state, hard to test | Use only for read-mostly immutable context; use proper state/transaction APIs |
| Replacing every ThreadLocal with ScopedValue without checking the contract | Changes lifecycle and ability to mutate context | Migrate only one-way data-passing use cases |
| Thinking StructuredTaskScope is finalized in Java 27 | Code uses a preview API with special compile/run flags | Distinguish preview APIs from finalized ScopedValue |

## 16. How to test scoped context?

| Case | Expected check |
|---|---|
| Before scope | `isBound() == false` |
| Inside scope with valid value | `get()` returns the exact bound data |
| Access in deep methods | Methods without context parameters still read the right key |
| Nested scope on same key | Sees the nearest inner binding |
| Exit child scope | Parent scope's binding is restored |
| Exit outer scope | Returns to unbound or prior value |
| Task throws exception | Binding is restored and exception propagates |
| Two virtual threads bind different values | Each thread sees its own binding; independent of print order |
| New thread without explicit binding | Does not automatically inherit binding across `Thread.ofVirtual().start` |
| Context contains mutable object | Recognize risk of mutated state despite unchanged mapping |
| Mandatory context missing | Accessor method fails clearly |

Test **isolation between two requests** as well as error-handling paths. In unit tests, each test can invoke an entry point that establishes its own binding and check the result; do not rely on a leftover global scope from an earlier test.

### Exercise 1 — Apply in a request pipeline

Create `record RequestContext(String requestId, String tenantId)` and a `handle(RequestContext)` method that binds the context. Methods `service()` and `repository()` take no context parameters; `repository()` returns `tenantId + "/" + requestId`. Verify two consecutive requests do not leak context.

### Exercise 2 — Nested rebinding

Inside a `tenant-A` scope, open a child `tenant-B` scope and call the same reader method. Explain why exiting the child scope restores `tenant-A`. Try throwing an exception in the child scope and confirm the parent binding is still restored.

### Exercise 3 — Thread boundaries

From inside a bound scope, start an independent virtual thread and check `isBound()` in the child thread. Next, capture an immutable context and rebind it inside the child thread itself. Why do the two checks differ?

### Exercise 4 — Protecting mutable values

Given a `ScopedValue<List<String>>` pointing to an `ArrayList`, explain why a callee can still call `add`. Fix the design using a record holding `List.copyOf(...)`, and note the limitation if elements inside the list remain mutable.

## 17. Checklist for choosing ScopedValue

1. Is the data **one-way context** passed from an entry point to deep methods?
2. Have you identified the exact **task lifecycle** to place `where(...).run/call(...)`?
3. Is the key kept `private static final` when possible to limit bind/rebind rights?
4. Is the value **validated** and appropriately deeply immutable, especially across multiple threads?
5. Do callers handle the **unbound** case explicitly instead of defaulting to unsafe values?
6. If multiple context fields are needed, have you considered **a single record** instead of many separate keys?
7. Can nested scopes rebind and alter behavior? Is that genuinely allowed?
8. Are there callbacks or asynchronous tasks running **outside the scope**? If so, pass context explicitly or manage via an appropriate mechanism.
9. Are you assuming **virtual threads automatically inherit bindings**? Inheritance rules depend on structured mechanisms, not thread creation alone.
10. Have you accidentally introduced the **StructuredTaskScope preview** API into code meant to use only stable Java 27?
11. When using scoped context for identity or tenant, are authentication and authorization enforced outside the binding mechanism?
12. Have you tested nested scopes, exception cleanup, request isolation, and thread boundaries?

**Conclusion:** `ScopedValue` is a clean way to express **read-only context with an explicit lifecycle**, especially valuable in applications with deep call chains and many virtual threads. A binding cannot be arbitrarily mutated by callees via `set`; nested scopes rebind in a controlled manner, and upon exit the binding is automatically restored. It does not automatically solve mutable shared state, authorization, or passing data across arbitrary asynchronous tasks. Use `ScopedValue` for **immutable request/task context**, while keeping thread boundaries and work lifecycles explicit.

## 18. Official references

- [Java SE 27 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): dynamic scope, per-thread binding, rebinding, `get`, `isBound`, `orElse`, and usage guidelines.
- [Java SE 27 — `ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `where`, `run`, `call`, immutable carrier, and automatic binding restoration.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): finalized in JDK 25, design goals and interaction with virtual threads.
- [Java SE 27 — `ThreadLocal` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ThreadLocal.html): comparison with thread-stored context and `remove`.
- [Java SE 27 — `Thread` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): creating and managing virtual threads.
- [Java SE 27 — `StructuredTaskScope` API (PREVIEW)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): structured inheritance of scoped bindings; **API remains preview in Java 27**.
- [Java SE 27 — Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html): verify exactly which APIs remain in preview in Java 27.
