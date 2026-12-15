# Creating ScopedValue Keys and Designing Key Access Scope

> **Chapter:** ScopedValue  
> **Module Scope:** `JAVA_VERSION_JAVA25` — covers Java 25 capabilities that remain useful in modern Java development, where `ScopedValue` supports call-scoped context propagation; it can be combined when designing applications with virtual threads, structured tasks, observability, and multi-layered business logic.  
> **Problem Statement:** Create `ScopedValue<T>` keys properly; distinguish between **key**, **binding**, **value**, and **dynamic scope**; proactively plan who can create bindings, who can read them, where scopes start/end, and how they behave across different execution flows.  
> **Currency Constraint:** Focuses on the **final API per JEP 506 in Java 25**, still current as of **27/11/2026**. Do not use `ScopedValue.where(key, value, Runnable)` or older preview APIs from previous JDKs; cases where `StructuredTaskScope` is not yet final in JDK 25 are explicitly noted and not made a mandatory dependency of this lesson.

`ScopedValue` solves a very practical problem: at the request entry point, the application already knows `requestId`, `tenantId`, and some verified context info, yet many methods further down only need to **read** that information. Passing three parameters through every layer sometimes makes APIs noisy; keeping them in `ThreadLocal` requires careful lifetime management and value cleanup. `ScopedValue` provides a **binding with an explicit execution scope**, readable from deeper methods without declaring intermediate parameters.

The core idea: **a `ScopedValue` key is not a variable holding a global value**. A key can live for the entire lifetime of the application, whereas a binding is only active within the dynamic scope of a call and for threads permitted to inherit the binding via an appropriate mechanism.

## 1. Understanding the Four Concepts Clearly

| Concept | In Java 25 | Key Takeaway |
|---|---|---|
| **Key / scoped value object** | `ScopedValue<RequestInfo> CURRENT = ScopedValue.newInstance();` | Represents **key identity**, does not hold a global value |
| **Value** | `new RequestInfo("req-01", "shop-a")` | Object accessed via the key; should be immutable, especially if shared with child threads |
| **Binding** | `ScopedValue.where(CURRENT, info)` | Mapping from **key to value** placed into a `Carrier` |
| **Dynamic scope** | `carrier.run(operation)` / `carrier.call(operation)` | Execution span during which the binding is active; ends whether the operation succeeds or throws an exception |

Model:

```mermaid
flowchart TD
    A["Create key CURRENT (unbound)"] --> B["Receive and authenticate request"]
    B --> C["Create immutable RequestInfo"]
    C --> D["ScopedValue.where(CURRENT, info).run(...)"]
    D --> E["Gateway / Service"]
    E --> F["Repository / Adapter reads CURRENT.get()"]
    F --> G["Exit run/call"]
    G --> H["Key CURRENT remains, binding expires"]
```

Distinguish carefully:

- `newInstance()` **creates a key**, with no value yet; calling `CURRENT.get()` immediately will fail.
- `where(key, value)` **creates a `Carrier`** with a mapping; only calling `run`/`call` executes code within a bound scope.
- `get()` looks up the active binding **for the current thread**.
- After `run`/`call` finishes, the previous binding is **automatically restored**; no `remove()` is needed.
- `ScopedValue` keeps the binding stable within a scope, but **does not make the referenced object immutable**. If the value is a mutable object, methods can still modify that object.

## 2. Final APIs to Know in JDK 25

All APIs in the table are **official** in `java.lang.ScopedValue` and `java.lang.ScopedValue.Carrier`, requiring no `--enable-preview`.

| API | Purpose | Behavior to Remember |
|---|---|---|
| `ScopedValue.newInstance()` | Creates a new key | Key is initially unbound on all threads |
| `ScopedValue.where(KEY, value)` | Creates a `Carrier` with one mapping | Does not execute any code block yet |
| `carrier.where(KEY2, value2)` | Creates a **new Carrier** with multiple mappings | Carrier is immutable; does not mutate the previous one |
| `carrier.run(Runnable)` | Runs code without returning a result | Binding lives strictly for the duration of the call |
| `carrier.call(CallableOp)` | Runs code and returns a result | Operation exceptions are propagated; binding is restored |
| `KEY.get()` | Reads the current binding value | Throws `NoSuchElementException` if unbound |
| `KEY.isBound()` | Checks if a binding exists on the current thread | Use when the binding is optional |
| `KEY.orElse(defaultValue)` | Reads or returns fallback | If **bound to `null`**, result is still `null` |
| `KEY.orElseThrow(exceptionSupplier)` | Reads or throws a business-meaningful exception | Useful for reporting missing request context |
| `carrier.get(KEY)` | Reads the mapping prepared on the Carrier | **Different** from `KEY.get()`, independent of active binding |

**Note on old APIs:** Preview documentation prior to Java 25 might write `ScopedValue.where(KEY, value, () -> ...)`. In Java 25, the official form is **`ScopedValue.where(KEY, value).run(() -> ...)`**; the same applies to `call(...)`.

### When to Use `run` vs. `call`?

Use `run` when the operation does not need to return a value:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void doLogging() {
    System.out.println("request=" + REQUEST_ID.get());
}

public static void main(String[] args) {
    ScopedValue.where(REQUEST_ID, "req-100")
            .run(() -> doLogging());
}
```

Use `call` when the operation returns a value:

```java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

static String loadLabel() {
    return "tenant=" + TENANT.get();
}

public static void main(String[] args) {
    String label = ScopedValue.where(TENANT, "shop-a")
            .call(() -> loadLabel());
    System.out.println(label);
}
```

**These snippets illustrate members of a class**, not standalone Java files per snippet. The next section provides a complete, runnable sample project.

## 3. Designing the Key: private, static, final, and Meaningful Name

A common way to create a key in Java 25:

```java
private static final ScopedValue<RequestInfo> CURRENT_REQUEST =
        ScopedValue.newInstance();
```

**Every modifier has a reason:**

- **`private`:** A key is a form of **capability**; code with a reference to the key can read the binding, and where applicable, create a new binding using `ScopedValue.where(...)`. Keep the key private and expose only controlled accessors.
- **`static`:** A stable key reused across requests; do **not** create a new key per read or per service call.
- **`final`:** Prevents reassigning the key to another instance after class initialization, keeping key identity consistent.
- **`ScopedValue<RequestInfo>`:** The generic type expresses the contract; group related context values into an immutable record instead of creating dozens of separate keys.
- **Name `CURRENT_REQUEST`:** Clearly conveys semantic scope; avoid generic names like `VALUE` or `DATA` in multi-module codebases.

Do not confuse `private static final` with **globally shared bindings**: the key is shared, while threads/dynamic scopes hold their own mappings. With two concurrent requests, each can call `CURRENT_REQUEST.get()` to receive **the value for its own scope**, not a single JVM-wide “current request”.

### Do Not Expose Keys Arbitrarily

Compare two options:

```java
// Can be rebound anywhere if there is no protective layer.
public static final ScopedValue<RequestInfo> CURRENT_REQUEST =
        ScopedValue.newInstance();
```

```java
// Restricts key ownership.
private static final ScopedValue<RequestInfo> CURRENT_REQUEST =
        ScopedValue.newInstance();

public static RequestInfo requireCurrent() {
    return CURRENT_REQUEST.orElseThrow(
            () -> new IllegalStateException("No request context")
    );
}
```

The second option **hides key identity**, though it does not automatically create an authorization system. If you expose a public `runWith(...)` method allowing any caller to attach an unverified `RequestInfo`, callers can still spoof context. **Binding privileges** should be restricted to a gateway/trusted boundary that has verified identity/tenant. Meanwhile, `requireCurrent()` accessors are also data-reading capabilities; avoid exposing more sensitive data than callers actually need.

## 4. Complete Project: Two Layers, One Centrally Owned Key

Create two files in the same directory:

```text
scoped-values-lab/
  RequestContexts.java
  RequestContextDemo.java
```

Use JDK 25 or later. No external libraries and **no preview flags** required.

### 4.1. File `RequestContexts.java`: Key Owner

```java
import java.util.Objects;
import java.util.function.Supplier;

public final class RequestContexts {

    private static final ScopedValue<RequestInfo> CURRENT =
            ScopedValue.newInstance();

    private RequestContexts() {
    }

    public record RequestInfo(String requestId, String tenantId) {
        public RequestInfo {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");

            if (requestId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException(
                        "requestId/tenantId must not be blank");
            }
        }
    }

    // In production, restrict bind APIs to a trusted boundary.
    public static void runWith(RequestInfo info, Runnable operation) {
        Objects.requireNonNull(info, "info");
        Objects.requireNonNull(operation, "operation");
        ScopedValue.where(CURRENT, info).run(operation);
    }

    public static <R> R callWith(
            RequestInfo info, Supplier<R> operation) {
        Objects.requireNonNull(info, "info");
        Objects.requireNonNull(operation, "operation");
        return ScopedValue.where(CURRENT, info)
                .call(operation::get);
    }

    public static RequestInfo requireCurrent() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException(
                        "Request context is not bound"));
    }

    public static boolean isBound() {
        return CURRENT.isBound();
    }

    public static String currentTenantId() {
        return requireCurrent().tenantId();
    }
}
```

In this lab, `runWith` and `callWith` are `public` so the two standalone files in the default package can call them easily. **When moving to a real application**, place them in a context module with a public read API, while write/bind APIs are only callable by trusted boundary code (e.g., a package-private binder or dedicated gateway). Other business modules only need `currentTenantId()` or a verified snapshot.

**Records are shallowly immutable:** `String` is immutable, so this pattern is safe for concurrent reads. If a record contains a `Map`, `List`, or mutable object, make defensive copies or use immutable representations before binding; `record` itself does not make nested elements immutable.

### 4.2. File `RequestContextDemo.java`: Using Context in Deep Layers

```java
public class RequestContextDemo {

    static String queryOrderSummary() {
        // Suppose this is a repository/adapter layer far from the HTTP boundary.
        String tenant = RequestContexts.currentTenantId();
        return "orders for " + tenant;
    }

    static String service() {
        // No need to receive tenantId as a parameter in every layer.
        return queryOrderSummary();
    }

    public static void main(String[] args) {
        var first = new RequestContexts.RequestInfo(
                "req-001", "shop-a");
        var second = new RequestContexts.RequestInfo(
                "req-002", "shop-b");

        System.out.println("before=" + RequestContexts.isBound());

        String firstResult =
                RequestContexts.callWith(first, RequestContextDemo::service);

        String secondResult =
                RequestContexts.callWith(second, RequestContextDemo::service);

        System.out.println(firstResult);
        System.out.println(secondResult);
        System.out.println("after=" + RequestContexts.isBound());
    }
}
```

Compile and run from `scoped-values-lab`:

```bash
javac --release 25 RequestContexts.java RequestContextDemo.java
java RequestContextDemo
```

Expected output:

```text
before=false
orders for shop-a
orders for shop-b
after=false
```

**Output explanation:**

1. `RequestContexts` creates the key **once** when the class initializes.
2. `callWith(first, ...)` creates the binding `CURRENT → first` for the execution of `service()` and `queryOrderSummary()`.
3. When `call` returns, the previous binding is restored (unbound in this demo).
4. `callWith(second, ...)` creates an independent binding to `second` despite using the **same `CURRENT` key**.
5. Afterward, `CURRENT` remains a static final key, but is **unbound** on the calling thread.

Here you can see the core principle: **keys are long-lived, bindings are short-lived**.

## 5. Designing Dynamic Scopes Around Business Boundaries

An appropriate scope typically starts after authenticating/validating a request and ends once a logical unit of work finishes.

```mermaid
sequenceDiagram
    participant Client as HTTP client
    participant Gateway as Trusted gateway
    participant Service as OrderService
    participant Adapter as ReportAdapter
    Client->>Gateway: request + identity
    Note over Gateway: Authenticate and create RequestInfo
    Gateway->>Service: ScopedValue.where(...).call(...)
    Service->>Adapter: calculateReport()
    Note over Adapter: Reads CURRENT.get() in the same scope
    Adapter-->>Service: report
    Service-->>Gateway: result
    Note over Gateway: call completes, binding is restored
    Gateway-->>Client: response
```

### Choosing Where to Bind

**Do:** bind at the entry point where information has been verified, wrapping the entire synchronous business call that needs the context.

```java
// Illustration inside an authenticated gateway, not a standalone file.
// verifiedIdentity is data checked by the authentication layer.
var info = new RequestContexts.RequestInfo(
        requestId, verifiedIdentity.tenantId());

OrderResult result = RequestContexts.callWith(
        info, () -> orderService.process(command));
```

Here `OrderResult`, `orderService`, and `verifiedIdentity` are application-defined components. Do not take a tenant directly from an unverified `X-Tenant-Id` HTTP header and treat binding with `ScopedValue` as proof of authorization. **Context propagation is not authorization.**

**Don't:** bind inside every DAO/helper, create arbitrary overlapping scopes, or let a long-running worker keep a scope active across unrelated jobs.

### Design Scopes per “Unit of Work”, Not “Entire Application”

For instance, a synchronous HTTP request can use one dynamic scope lasting until the service call finishes. In a batch runner, each record/job can have its own scope; in a CLI, each command/logical transaction execution can have a scope. The endpoint should be obvious right in the code:

```java
RequestContexts.runWith(jobInfo, () -> processOneJob(job));
```

Do not open `runWith` in `main` and hold a “current user” context across thousands of different jobs; requests/jobs should be isolated.

## 6. Reading Keys: Required, Optional, and Distinguishing Unbound from Null

JDK 25 supports these operations:

```java
private static final ScopedValue<String> REGION =
        ScopedValue.newInstance();

static String requireRegion() {
    return REGION.orElseThrow(
            () -> new IllegalStateException("Region context is required"));
}

static String optionalRegion() {
    return REGION.orElse("global");
}
```

- If unbound, `REGION.get()` throws `NoSuchElementException`.
- `REGION.isBound()` returns `false` if no binding exists.
- `REGION.orElse("global")` returns the fallback when unbound; use only for **genuinely optional** values.
- `REGION.orElseThrow(...)` provides a clearer fail-fast message when context is **mandatory**.

### Binding to Null: Valid but Easy to Misunderstand

In JDK 25, `ScopedValue.where(KEY, null)` is **permitted**. While a `null` binding is active, `KEY.isBound()` is **`true`** and `KEY.get()` returns `null`. This is different from being **unbound**.

```java
private static final ScopedValue<String> OPTIONAL_NOTE =
        ScopedValue.newInstance();

static void inspect() {
    System.out.println(OPTIONAL_NOTE.isBound());
    System.out.println(OPTIONAL_NOTE.orElse("default"));
}

public static void main(String[] args) {
    inspect(); // false, default

    ScopedValue.where(OPTIONAL_NOTE, (String) null)
            .run(() -> inspect()); // true, null
}
```

**Design rule:** generally **reject `null` in trusted binders** and use types that explicitly express missing data. For security permissions, never use `orElse("admin")` or a high-privilege fallback when unbound — missing context must fail closed.

## 7. Nested Scopes and Controlled Rebinding

Suppose a request defaults to tenant `shop-a`, but a sub-operation is permitted to run under tenant `shop-b` based on a verified business decision. Nested dynamic scopes allow temporarily **rebinding the same key** and then restoring the outer value.

```java
public class NestedScopeDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    static void print(String stage) {
        System.out.println(stage + "=" + TENANT.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "shop-a").run(() -> {
            print("outer-before");

            ScopedValue.where(TENANT, "shop-b").run(() -> {
                print("inner");
            });

            print("outer-after");
        });

        System.out.println("bound-after=" + TENANT.isBound());
    }
}
```

Run:

```bash
java NestedScopeDemo.java
```

Output:

```text
outer-before=shop-a
inner=shop-b
outer-after=shop-a
bound-after=false
```

A nested scope **does not permanently alter** the outer binding. Think of it like a **stack** of bindings: the innermost binding is read first, and exiting the inner scope restores the outer one.

**Privilege warning:** the ability to rebind is why keys should be hidden or binder APIs restricted. If `TENANT` were a public key, any library could temporarily set a different tenant in a sub-call. Nested rebinding is a technical mechanism, **not** an automatic impersonation permission check. The code owning the key must validate any tenant switch against application policy.

## 8. Binding Multiple Keys Using `Carrier`

A request may require separate tenant and trace label contexts:

```java
public class MultiKeyDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static String describe() {
        return TENANT.get() + "/" + REQUEST_ID.get();
    }

    public static void main(String[] args) {
        var carrier = ScopedValue.where(TENANT, "shop-a")
                .where(REQUEST_ID, "req-009");

        String label = carrier.call(MultiKeyDemo::describe);
        System.out.println(label);
        System.out.println("bound-outside=" + TENANT.isBound());
    }
}
```

`Carrier` is **immutable**; `where` returns a new `Carrier` instead of modifying the previous one. `Carrier.get(KEY)` retrieves the **mapping's value**, even before `run`/`call` is invoked, whereas `KEY.get()` only reads the thread's active binding.

This has security implications: **do not store or pass a Carrier containing sensitive data to untrusted code**. A Carrier retains references to its mapped values even before the execution scope starts.

### When to Group Multiple Fields into One Record?

The JDK 25 Javadoc recommends using a **relatively small number of keys**, because the per-thread cache for scoped values is finite in size. If several fields are typically bound and read together, prefer a record:

```java
record OperationContext(
        String requestId,
        String tenantId,
        String environment
) {}

private static final ScopedValue<OperationContext> CONTEXT =
        ScopedValue.newInstance();
```

Do not create a separate `ScopedValue` for hundreds of headers/request attributes just because you can. At the same time, do not cram data from different security domains into a single “God Context” object and allow everywhere to read all of it. Design based on **trust level, unit of work, and least-privilege access**.

## 9. Access Boundaries: Keys as Capabilities

Java 25 documentation describes a `ScopedValue` object as a **capability/key**. Anything holding a reference to the key can read its value when bound. Therefore, API boundaries must be defined before shipping to production.

### Three Common Designs

| Design | Pros | Risks | When to Use |
|---|---|---|---|
| `public static final ScopedValue<Context> KEY` | Easy to access across many classes | Other code can read/rebind; hard to control | Only for non-sensitive keys with a well-defined API and risk review |
| `private static final KEY` + public `current()` | Hides key; controls reading | If `current()` returns full sensitive context, read access is still too broad | Common for trusted modules and minimal contexts |
| `private static final KEY` + public `tenantId()`/`traceLabel()`, restricted binder | API exposes only genuinely needed data | Extra facade design effort, may require splitting modules by ownership | Preferred for multi-tenant/security-sensitive systems |

**Example of a tighter facade:**

```java
public final class TenantContext {
    private static final ScopedValue<String> VERIFIED_TENANT =
            ScopedValue.newInstance();

    private TenantContext() {}

    // Package-private: only trusted code in the same package can bind.
    static void runAsVerified(String tenantId, Runnable operation) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        ScopedValue.where(VERIFIED_TENANT, tenantId)
                .run(operation);
    }

    public static String requireTenantId() {
        return VERIFIED_TENANT.orElseThrow(
                () -> new IllegalStateException(
                        "Verified tenant context is missing"));
    }
}
```

This is a **design pattern**, not a guarantee that the tenant was verified. The authentication/gateway layer must call `runAsVerified` **after** verification; package-private only restricts access within a Java package and is **not** a security sandbox against untrusted code running in the same JVM. For critical module boundaries, combine JPMS `exports`/dependency policies, code reviews, and authorization tests.

### Do Not Put Secrets or Privileges Arbitrarily into Context

`ScopedValue` can carry a reference to a verified principal/identity. It does not encrypt values, hide data from logs or heap dumps, verify signatures, or replace authorization checks. Do not store raw bearer tokens, passwords, or private keys in the value merely for downstream convenience; prefer minimal data.

If the value contains a mutable object to which multiple parts of the application hold references, a `private` key does not stop holders of that reference from mutating the object. Hence, combine **immutable context + restricted reader APIs**.

## 10. Thread Confinement and Virtual Threads: Execution Scope Does Not Auto-Propagate to All Threads

`ScopedValue` bindings are **per-thread**. In JDK 25, calling `Thread.startVirtualThread(...)` or submitting a `Runnable` to an `ExecutorService` does not mean the new task automatically receives all scoped values from the parent thread.

**Control example using final virtual threads (no preview needed):**

```java
public class ThreadBoundaryDemo {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) throws InterruptedException {
        ScopedValue.where(REQUEST, "req-parent").run(() -> {
            System.out.println("parent=" + REQUEST.get());

            Thread child = Thread.startVirtualThread(() -> {
                System.out.println("child-bound=" + REQUEST.isBound());
            });

            try {
                child.join();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(e);
            }
        });
    }
}
```

Expected:

```text
parent=req-parent
child-bound=false
```

Seeing `child-bound=false` does not mean `ScopedValue` is broken; it reflects that **there is no automatic binding transfer** to arbitrary threads. Cross-thread value transfer must be designed intentionally according to the concurrency model.

### Intentionally Passing a Context Snapshot

When you genuinely need to run a task on an independent virtual thread, **pass the value as a parameter** and bind it separately in the child thread:

```java
public class ExplicitChildDemo {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) throws InterruptedException {
        ScopedValue.where(REQUEST, "req-007").run(() -> {
            String snapshot = REQUEST.get();

            Thread child = Thread.startVirtualThread(() -> {
                ScopedValue.where(REQUEST, snapshot).run(() -> {
                    System.out.println("child=" + REQUEST.get());
                });
            });

            try {
                child.join();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(e);
            }
        });
    }
}
```

**Safe design:** snapshots should be immutable, minimal, and free of unnecessary secrets. If the child task outlives the originating request, evaluate whether to pass that context or create an independent job context; do not extend access privileges simply because you can rebind.

### Structured Concurrency: Inheritance Exists, Do Not Misuse the Preview API

The JDK 25 Javadoc states that scoped values can be **inherited within a structured task scope**: tasks created with `StructuredTaskScope.fork` inherit bindings captured when creating the `StructuredTaskScope`. However, **Structured Concurrency is a separate preview feature in JDK 25 (JEP 505)**.

- `ScopedValue` is **final**: ready for immediate use.
- `StructuredTaskScope` in JDK 25 is **preview**: compiling/running code using it requires `--enable-preview`, and the API may continue evolving in future JDKs.
- This lesson **does not require** `StructuredTaskScope` to avoid teaching a preview API as a stable one.
- Virtual threads are not synonymous with structured concurrency; threads created directly with `Thread.startVirtualThread` do not perform structured inheritance.

When designing request concurrency, explicitly test parent/child scopes, join/cancel, exceptions, and scenarios where a task fails to finish before the outer scope exits. Do not infer from the word “scoped” that bindings propagate across all thread pools, HTTP calls, or message brokers.

## 11. Exceptions, Scope Rollback, and Correctness on Failure

One advantage of `ScopedValue` is not needing `finally { remove(); }` as in some `ThreadLocal` patterns. If the operation throws an exception, the binding is still restored when exiting `run`/`call`.

```java
public class ExceptionScopeDemo {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println("before=" + USER.isBound());

        try {
            ScopedValue.where(USER, "demo-user").run(() -> {
                System.out.println("inside=" + USER.get());
                throw new IllegalStateException("task failed");
            });
        } catch (IllegalStateException expected) {
            System.out.println("caught=" + expected.getMessage());
        }

        System.out.println("after=" + USER.isBound());
    }
}
```

Output:

```text
before=false
inside=demo-user
caught=task failed
after=false
```

What gets **rolled back** here is the **binding**, not database transactions or object state mutations. If the operation writes files, updates a database, or mutates an object, `ScopedValue` does not automatically revert those side effects.

### Checked Exceptions in `call`

`Carrier.call` accepts a `ScopedValue.CallableOp`, allowing the operation to return a result and throw exceptions. If the operation throws a checked exception, the caller must handle it or declare `throws` per Java rules. `run(Runnable)` does not allow throwing checked exceptions directly from a lambda without wrapping or handling them.

Do not catch every `Throwable` and return a default value simply because context is missing; if a mandatory tenant or principal is missing, report a clear error and **stop processing**.

## 12. Comparison with `ThreadLocal`: Choosing by Data Model

| Criterion | `ScopedValue` in Java 25 | `ThreadLocal` |
|---|---|---|
| Primary purpose | Pass **mostly read-only, unidirectional** data via dynamic scope | Thread-bound state, updatable multiple times |
| Creating a binding | `where(KEY, value).run/call` | `set(value)` |
| When it expires | Automatically restored upon leaving the scope | Persists until `remove`/re-set or thread termination |
| Can a callee permanently assign a new value in outer scope? | No; temporary nested rebinding is possible | `set` changes the value on the current thread |
| Immutability of bound object? | **Not guaranteed automatically** | Not guaranteed automatically |
| Propagated to arbitrary executor/thread? | Not by default | `ThreadLocal` generally no; `InheritableThreadLocal` has different semantics and caveats |
| Compatibility with virtual threads / structured tasks? | Designed for this model | Usable, but requires evaluating memory cost and lifetime |
| Replacement suitability | Ideal for read-only request metadata | Better suited if mutable thread-confined state is genuinely needed |

**Do not mechanically replace every `ThreadLocal` with `ScopedValue`.** Contexts that genuinely need continuous mutation or are managed by frameworks with their own mechanisms may still need `ThreadLocal` or framework APIs. Conversely, for request IDs, localization options, or immutable execution policies passed unidirectionally, `ScopedValue` usually models lifetime more cleanly.

### Relationship with MDC and Distributed Tracing

`ScopedValue` does not automatically put `traceId` into SLF4J MDC, create OpenTelemetry spans, or propagate over HTTP/gRPC message headers. In an observability setup, you can use `ScopedValue` for internal application context while still using tracer SDKs/context propagation for traces and logging integrations for MDC.

Do not use a single `ScopedValue` to replace security context, transaction context, trace context, and tenant context all at once just because they are all called “context”. Each domain needs its own ownership contract, inheritance rules, and security policy.

## 13. Testing: Proving Scopes Do Not Leak

At minimum, verify these properties:

1. The key is unbound before entering the entry scope.
2. Indirect calls at deep layers observe the expected value.
3. Two sequentially processed requests do not affect each other.
4. Nested rebinding restores the outer value.
5. When an operation throws an exception, the key is no longer bound outside the scope.
6. New threads do not automatically receive the binding unless structured inheritance is used.
7. Missing mandatory context fails closed instead of falling back to high privileges.

JUnit 5 example (place in a test project with JUnit dependencies; not required for the framework-free demo):

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RequestContextsTest {
    @Test
    void contextIsNotVisibleAfterCall() {
        var info = new RequestContexts.RequestInfo(
                "req-101", "shop-a");

        assertFalse(RequestContexts.isBound());

        String tenant = RequestContexts.callWith(
                info, RequestContexts::currentTenantId);

        assertEquals("shop-a", tenant);
        assertFalse(RequestContexts.isBound());
    }

    @Test
    void aSecondCallDoesNotSeePreviousTenant() {
        var first = new RequestContexts.RequestInfo("r1", "tenant-1");
        var second = new RequestContexts.RequestInfo("r2", "tenant-2");

        assertEquals("tenant-1",
                RequestContexts.callWith(
                        first, RequestContexts::currentTenantId));

        assertEquals("tenant-2",
                RequestContexts.callWith(
                        second, RequestContexts::currentTenantId));

        assertFalse(RequestContexts.isBound());
    }

    @Test
    void exceptionDoesNotLeakBinding() {
        var info = new RequestContexts.RequestInfo("r3", "tenant-3");

        assertThrows(IllegalArgumentException.class, () ->
            RequestContexts.runWith(info, () -> {
                assertEquals("tenant-3",
                        RequestContexts.currentTenantId());
                throw new IllegalArgumentException("expected");
            })
        );

        assertFalse(RequestContexts.isBound());
    }
}
```

For applications using thread pools, run monitored stress/multi-request tests: deliberately interleave different tenants, verify every read sees the correct tenant, and confirm scopes do not outlive their work. Single-threaded test results are insufficient to prove concurrency correctness.

## 14. Common Mistakes When Creating Keys

| Mistake | Why It Is Dangerous | Fix |
|---|---|---|
| Calling `newInstance()` each time to create a key and calling `get` on another | Keys are matched by identity; the binding stays on the old key | Create a stable `private static final` key at the owner |
| Exposing `public static final KEY` without policy | Other code can read/rebind arbitrarily | Hide the key; design a read facade and trusted binder |
| Calling `get()` when unbound | Throws `NoSuchElementException` | Be explicit: `orElseThrow` if mandatory; `orElse`/`isBound` if optional |
| Treating immutable binding as immutable object | Mutable objects can still be modified via reference | Use a record + immutable fields, defensive copies |
| Binding inside every helper method | Overlapping scopes, unclear ownership, difficult auditing | Bind once at a trusted work-unit boundary |
| Assuming `Thread.startVirtualThread` inherits bindings | Child is not under structured inheritance | Pass a snapshot and rebind intentionally, or use version-appropriate structured mechanisms |
| Binding tenant from an unverified header | `ScopedValue` does not verify identity | Authenticate/authorize at the gateway before binding |
| Keeping a scope open indefinitely on a long-lived worker | Data gets attached to wrong work-units or stale context | Give each request/job a clear outer scope |
| Using null binding instead of unbound without a documented contract | `isBound=true` while `get=null` causes confusion | Usually reject `null` in the binder |
| Assuming `call` rolls back side effects | Only the binding is restored | Use separate transaction/compensation mechanisms |
| Overusing hundreds of tiny keys | Cache and lookups may degrade, design becomes hard to follow | Group related fields into an immutable context record |
| Using preview API `StructuredTaskScope` without enabling preview | Compile failure and coupling to non-final JDK 25 APIs | Teach final `ScopedValue` independently; if opting into preview, pin JDK/toolchain clearly |

## 15. Checklist for Designing a Production Key

Before creating a new `ScopedValue<T>`, answer these questions:

- [ ] **What is the value?** Is it truly immutable metadata needed across multiple layers, or should it be a method parameter?
- [ ] **Who owns the key?** Is there a clear owning class/module with a `private static final` key?
- [ ] **Who is allowed to bind?** Only authenticated entry boundaries, or any caller?
- [ ] **Who is allowed to read?** Can you expose only minimal accessors instead of the whole object?
- [ ] **Where does the scope start and end?** Does it wrap the exact work unit and auto-restore on failure?
- [ ] **Is nested rebinding valid?** What impersonation/tenant-switch policy is required?
- [ ] **Are tasks running on other threads?** Have propagation strategy, lifetime, and immutability/synchronization rules been defined?
- [ ] **Are there secrets or PII?** Can they be replaced by an opaque ID or less sensitive snapshot?
- [ ] **Are you accidentally replacing tracer/MDC/security contexts?** Those contexts have separate lifecycles.
- [ ] **What will you test?** Unbound, two requests, nested, exception, cross-thread, missing context, unauthorized binder.

Additional practice exercise: extend `RequestContexts.RequestInfo` with a verified `Locale` or `ZoneId`, design minimal accessors, and use `callWith` to format a report across three layers. Next, have another thread read the key without propagation and explain why it is unbound. Finally, create a nested scope changing the locale for an authorized operation and prove the outer value is restored.

## 16. Official References

1. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): goals, **final status in JDK 25**, one-way transmission property, and dynamic scope design.
2. [Java SE 25 — `java.lang.ScopedValue` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `get`, `isBound`, `orElse`, `orElseThrow`, rebinding, inheritance, and security guidance.
3. [Java SE 25 — `ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): immutable carrier, `run`, `call`, `where`, and state after exceptions.
4. [Java SE 25 — Scoped Values (Core Libraries)](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): explains passing context without parameters across layers.
5. [Java SE 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): Scoped Values is finalized, distinguishing it from Stable Values which remains preview in JDK 25.
6. [Java SE 25 — `java.lang.Thread` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): creating virtual threads and thread boundaries.
7. [Java SE 26 — `java.lang.ScopedValue` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html): cross-reference confirming the feature remains and providing compatibility guidance in the next JDK release.

**Key takeaway:** Create a **stable, clearly owned** `ScopedValue` key; let only trusted code bind it; let only code that needs it read it; and choose `run`/`call` so the dynamic scope matches the work unit and automatically restores on exit. Final `ScopedValue` in Java 25 solves **unidirectional context propagation within an execution scope**—it does not automatically grant access control, make objects immutable, or propagate data across all threads or networks.
