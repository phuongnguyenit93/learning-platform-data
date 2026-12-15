# Designing a Request Context with Correlation ID, Tenant, and Caller Information

## 1. The Problem: Three Values Passing Through a Single Processing Cycle

Suppose a Java application processes an order-read request across the layers **HTTP entry point → use case → repository → audit logger**. During each processing cycle, deeply nested components sometimes need to know:

- **Correlation ID (`correlationId`):** links log lines or records related to the same request or business flow.
- **Tenant (`tenantId`):** identifies the data scope of a customer/organization in a multi-tenant system.
- **Caller (`caller`):** the authenticated identity and the permissions required for access decisions.

Passing all three parameters through every method can "pollute" intermediate APIs with parameters unrelated to their business responsibilities. Replacing them with global variables or arbitrary `ThreadLocal` usage makes it easy to forget cleanup when a thread is reused, leading to incorrect correlation IDs in logs or—even worse—mixed tenant contexts.

**Java 25 `ScopedValue`** allows binding a **value to a bounded execution scope**. Methods called **synchronously** inside that scope can read the value via a shared key without passing it through all method signatures.

```mermaid
flowchart LR
    A["HTTP / message entry<br/>Authenticate + authorize"] --> B["Validate correlation ID<br/>Select authorized tenant"]
    B --> C["Immutable RequestContext"]
    C --> D["ScopedValue.where(KEY, context)<br/>.call(...) / .run(...)"]
    D --> E["Business service"]
    E --> F["Repository: tenant isolation"]
    E --> G["Audit / telemetry"]
    D -.-> H["Binding automatically ends when<br/>call/run completes"]
```

**Critical security point:** `ScopedValue` is a context-propagation mechanism, **not** an authentication or authorization mechanism. If an application binds an unverified `tenantId` into a `ScopedValue` and then trusts it, the security vulnerability still exists even though the API guarantees dynamic scoping.

The lesson **“Designing a Request Context with Correlation ID, Tenant, and Caller Information”** belongs to the **ScopedValue Applications** chapter of module `JAVA_VERSION_JAVA25`. It focuses on how to use an API that is **permanent in Java 25**, along with modern practices for observability, multi-tenancy, and security. Other Java 25 topics such as compact source files, module imports, flexible constructors, KDF, AOT cache, and JFR serve as the broader module context, not prerequisites for `ScopedValue`.

### Learning Objectives

After this lesson, you will be able to:

1. Design an immutable `RequestContext` containing a correlation ID, tenant ID, and authenticated caller.
2. Open and close a binding using `ScopedValue.where(...).run(...)` or `.call(...)`.
3. Understand `get()`, `isBound()`, `orElseThrow(...)`, nested rebinding, and restoration behavior when an exception occurs.
4. Place authentication, tenant resolution, and permission checks **before** the context-creation boundary.
5. Distinguish propagation within a synchronous call stack from asynchronous/executor workflows.
6. Connect the context with logs/traces without leaking caller information or creating high-cardinality metric labels.
7. Write tests that detect binding leaks and cross-tenant access errors.

## 2. Official Status of ScopedValue in Java 25

**JEP 506 — Scoped Values** was finalized as a **permanent** feature in **Java SE 25**. The API lives in `java.lang.ScopedValue` in the `java.base` module, so standard Java 25 source code can use the name `ScopedValue` without an explicit import. **You do not need `--enable-preview` solely to use `ScopedValue` in Java 25.**

Core operations of the stable Java 25 API:

| API | Meaning |
| --- | --- |
| `ScopedValue.newInstance()` | Creates an initially unbound `ScopedValue<T>` key |
| `ScopedValue.where(key, value)` | Creates a `ScopedValue.Carrier` representing a key → value mapping |
| `carrier.run(Runnable)` | Executes code returning `void` with the carrier's bindings |
| `carrier.call(ScopedValue.CallableOp)` | Executes code returning a result; can propagate exceptions |
| `key.get()` | Reads the value bound to the key **on the current thread**; throws `NoSuchElementException` if unbound |
| `key.isBound()` | Checks whether the key currently has a binding |
| `key.orElse(other)` / `orElseThrow(...)` | Reads with a fallback or a clear, meaningful exception |
| `carrier.where(otherKey, otherValue)` | Creates a new carrier with an additional binding; does not mutate the existing carrier |

A short example using only finalized Java 25 features:

```java
// ScopedHello.java
public class ScopedHello {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void work() {
        System.out.println("requestId=" + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-42")
                .run(ScopedHello::work);

        System.out.println("bound after run: " + REQUEST_ID.isBound());
    }
}
```

Expected output:

```text
requestId=req-42
bound after run: false
```

Run with JDK 25:

```bash
java --version
javac --release 25 ScopedHello.java
java ScopedHello
```

**Do not assume API names from older previews** by default. This lesson uses the `ScopedValue.where(...).run/call` and `ScopedValue.Carrier` model as documented in Java SE 25.

### 2.1. The Concepts of "Dynamic Scope" and "Per-Thread Binding"

A binding is in effect **for the duration of the task** passed to `run`/`call`, including methods invoked directly or indirectly on the **same thread**. When the task completes normally or throws an exception, the binding is **restored to its previous value** (or becomes unbound again).

This differs from `ThreadLocal.set(...)`: `ScopedValue` does not store a value on a thread and require the author to remember `remove()`. Instead, the scope is bounded by the start and end of a single invocation.

However, the binding is still **per-thread**. Do not assume that tasks running on an `ExecutorService`, `CompletableFuture`, a newly spawned thread, or an arbitrary virtual thread automatically inherit the value. Cross-thread inheritance in Java is tied to structured concurrency constructs with strict lifecycle management; specifically, `StructuredTaskScope` **is still a preview feature in Java 25**, so this lesson does not use it in non-preview production code snippets.

### 2.2. One Context Record, One ScopedValue Key

The Javadoc recommends avoiding large numbers of `ScopedValue` keys used in rotation; if multiple attributes are needed, group them into a small object. For the three request attributes, use:

```java
private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();
```

Make `RequestContext` an immutable `record` whose internal collections are also copied immutably. The `CURRENT` key can be `private static final` inside the context-management class to prevent arbitrary bindings from being created across packages.

**A key is a capability.** Anyone holding a reference to the key can access its corresponding binding; keeping the key private restricts visibility of the value through the API. However, a public `current()` method still allows any caller permitted to invoke that method to read the context, so you must control API exposure and **never place tokens, passwords, or raw credentials in the record**.

## 3. Designing RequestContext with Clear Semantics and Invariants

### 3.1. Three Attributes, Three Distinct Purposes

| Field | Where does it come from? | Rules | What to avoid |
| --- | --- | --- | --- |
| `correlationId` | Validated header or server-generated ID | Allowed characters, length limit, stable across the request | Trusting arbitrary client strings; using it as authentication proof |
| `tenantId` | Verified identity / authorized tenant selection decision | Non-empty, canonical, access verified | Assigning directly from a self-declared client `X-Tenant-ID` |
| `caller` | Auth middleware/service that verified the identity | Stable subject, verified permissions/roles | Putting raw JWTs, session tokens, or passwords into the context |

`correlationId` **is not synonymous** with a trace ID. A trace ID is created or accepted by the tracing system in its own format and is subject to sampling and propagation rules; a correlation ID is an application-chosen identifier for log lookup and responses. You can attach the correlation ID to trace attributes if policy allows, but **do not replace trace context propagation** by merely copying the correlation ID.

`tenantId` should not automatically become a metric label: if the system has thousands of tenants, cardinality and information leakage can grow sharply. Prefer general labels such as `operation`, `result`, and `environment`; tenant details should appear only in policy-compliant logs, audits, or traces.

### 3.2. Immutable Record and Copying Roles

The example below uses types available in Java 25 without any framework dependencies:

```java
import java.util.Objects;
import java.util.Set;

record Caller(String subjectId, Set<String> permissions) {
    Caller {
        subjectId = requireText(subjectId, "subjectId");
        permissions = Set.copyOf(
                Objects.requireNonNull(permissions, "permissions"));
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }
}

record RequestContext(
        String correlationId,
        String tenantId,
        Caller caller) {

    RequestContext {
        correlationId = requireText(correlationId, "correlationId");
        tenantId = requireText(tenantId, "tenantId");
        caller = Objects.requireNonNull(caller, "caller");
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }
}
```

This example uses the **unnamed package** for ease of experimentation; in a real system, place `Caller`/`RequestContext` in an appropriate module package and restrict visibility. `Set.copyOf(...)` prevents direct mutation of the permission set through an external collection. `String` is immutable, `Caller` is a record, and `RequestContext` contains only immutable components; if extended with a mutable `List` or `Map`, apply an appropriate *defensive copy*.

**Do not confuse an "immutable record" with automatic security.** `tenantId` can still hold an unauthorized value if the request entry blindly trusts a spoofed header. The record enforces data structure invariants, whereas **authentication + authorization** determine what content is allowed to be bound.

## 4. Establishing Context at the Request Trust Boundary

### 4.1. Mandatory Order at the Request Entry Point

At an HTTP/gRPC/message consumer boundary, it is generally best to proceed in this order:

1. **Authenticate:** verify the token/session/signature using the existing mechanism and produce a `VerifiedIdentity`. Never manually decode a JWT while skipping signature, issuer, audience, or expiry checks.
2. **Authorize tenant selection:** if the client requests `tenant-a`, ensure the caller is permitted to operate within that tenant. Never treat `X-Tenant-ID` or a tenant in the URL as self-authorizing.
3. **Determine correlation ID:** accept a valid header within character/length limits, or generate a new ID; discard or normalize untrusted headers to prevent log injection.
4. **Build immutable context:** include only minimal, verified data.
5. **Bind and execute:** `ScopedValue.where(CURRENT, context).call(() -> service.handle(...))`; all synchronous business work for the request should run inside the lambda.
6. **End scope:** let the binding automatically restore when the lambda returns or throws. Never retain a global carrier/binding for the next request.

```mermaid
sequenceDiagram
    participant Client
    participant Boundary as Request Boundary
    participant Auth as Authentication/Authorization
    participant Scope as ScopedValue binding
    participant Service
    participant Store as Tenant-aware Repository
    Client->>Boundary: request + token + tenant selector
    Boundary->>Auth: verify identity, authorize tenant
    Auth-->>Boundary: verified caller and permitted tenant
    Boundary->>Boundary: validate/generate correlation ID
    Boundary->>Scope: where(CURRENT, RequestContext).call
    Scope->>Service: process
    Service->>Scope: CURRENT.get()
    Service->>Store: query with authorized tenantId
    Store-->>Service: tenant-scoped result
    Service-->>Scope: result
    Scope-->>Boundary: binding restored
    Boundary-->>Client: response + safe correlation ID
```

**Fail-closed design:** if there is no verified identity or the caller is not permitted to access the target tenant, reject the request **before opening a binding**. For system jobs without an end user, define an **authenticated/authorized service identity** with explicit, limited permissions rather than spoofing `admin` or using `tenantId="default"` to bypass checks.

### 4.2. Standalone Java 25 Example: VerifiedIdentity → RequestContext → Service

The following example is a **runnable single-file Java program** with no framework dependencies. `VerifiedIdentity` is assumed to be the output verified by an external authentication layer; the code here demonstrates **tenant authorization at the entry point** and how the binding is consumed down in the service. `readOrder` simulates a service method and **is not a real database query**.

```java
// RequestBoundaryDemo.java — JDK 25, no preview required
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;

public final class RequestBoundaryDemo {

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private static final Pattern SAFE_CORRELATION =
            Pattern.compile("[A-Za-z0-9][A-Za-z0-9._-]{0,63}");

    record VerifiedIdentity(
            String subjectId,
            Set<String> permissions,
            Set<String> authorizedTenants) {

        VerifiedIdentity {
            subjectId = requireText(subjectId, "subjectId");
            permissions = Set.copyOf(permissions);
            authorizedTenants = Set.copyOf(authorizedTenants);
        }
    }

    record Caller(String subjectId, Set<String> permissions) {
        Caller {
            subjectId = requireText(subjectId, "subjectId");
            permissions = Set.copyOf(permissions);
        }
    }

    record RequestContext(
            String correlationId,
            String tenantId,
            Caller caller) {

        RequestContext {
            correlationId = requireText(correlationId, "correlationId");
            tenantId = requireText(tenantId, "tenantId");
            caller = Objects.requireNonNull(caller);
        }
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
        return value;
    }

    private static String correlationId(String proposed) {
        return proposed != null
                && SAFE_CORRELATION.matcher(proposed).matches()
                ? proposed
                : UUID.randomUUID().toString();
    }

    static String handle(
            VerifiedIdentity verified,
            String requestedTenant,
            String proposedCorrelation,
            String orderId) {

        Objects.requireNonNull(verified, "verified identity required");

        // The client-supplied selector is ONLY a tenant selection request.
        // Access rights are determined by the verified identity.
        if (requestedTenant == null
                || !verified.authorizedTenants().contains(requestedTenant)) {
            throw new SecurityException("Tenant access denied");
        }

        var context = new RequestContext(
                correlationId(proposedCorrelation),
                requestedTenant,
                new Caller(verified.subjectId(), verified.permissions()));

        return ScopedValue.where(CURRENT, context)
                .call(() -> readOrder(orderId));
    }

    private static String readOrder(String orderId) {
        RequestContext ctx = CURRENT.get();

        if (!ctx.caller().permissions().contains("orders:read")) {
            throw new SecurityException("Missing orders:read");
        }

        // Real data must be filtered by tenant in the repository/DB.
        // Here we only print demo output without calling a database.
        return "request=" + ctx.correlationId()
                + "; tenant=" + ctx.tenantId()
                + "; order=" + orderId;
    }

    public static void main(String[] args) {
        var verified = new VerifiedIdentity(
                "user-7",
                Set.of("orders:read"),
                Set.of("tenant-a"));

        System.out.println(handle(
                verified, "tenant-a", "req-42", "ORD-100"));

        System.out.println("Scope after response: "
                + CURRENT.isBound());
    }
}
```

Compile/run:

```bash
javac --release 25 RequestBoundaryDemo.java
java RequestBoundaryDemo
```

Expected output:

```text
request=req-42; tenant=tenant-a; order=ORD-100
Scope after response: false
```

**Example limitations:** `main` constructs a mock `VerifiedIdentity` for demonstration; **never use that approach for production authentication**. In a real HTTP server, the identity must be produced by trusted authentication middleware. `readOrder` merely displays the context; a real repository must enforce tenant isolation via query predicates, database policies, or appropriate Row-Level Security, not just by printing a `tenant` string.

### 4.3. Tenant Selector and Per-Resource Permission Requirements

A caller may be permitted to access multiple tenants. A `tenant` header or route parameter is then a **tenant selection request** that must be checked against the authorized tenant list. Checking `authorizedTenants.contains(requestedTenant)` in the example is illustrative; production systems may require organizational relationship policies, per-tenant roles, per-resource permissions, and evaluation of permission changes during processing.

Never pass a client-supplied tenant directly into the context:

```java
// DO NOT do this: a client-supplied tenant becomes trusted context.
ScopedValue.where(CURRENT,
        new RequestContext(headerId, headerTenant, headerCaller))
        .run(() -> loadSensitiveData());
```

The bug here **is not caused by ScopedValue**; it is a *trust boundary* bug. `ScopedValue` will faithfully propagate forged data if the application supplies forged data to it.

### 4.4. One Private Key; Controlled Read API

In multi-package code, you can place the key in a central class:

```java
package com.example.context;

import java.util.Objects;
import java.util.function.Supplier;

public final class RequestScope {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestScope() { }

    public static RequestContext current() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException(
                        "No trusted request context bound"));
    }

    // Only the trust boundary should be allowed to call scope-creation methods.
    public static void run(RequestContext context, Runnable action) {
        ScopedValue.where(
                CURRENT, Objects.requireNonNull(context, "context"))
                .run(action);
    }

    public static <R> R call(
            RequestContext context, Supplier<R> action) {
        return ScopedValue.where(
                CURRENT, Objects.requireNonNull(context, "context"))
                .call(action::get);
    }
}
```

This snippet assumes `RequestContext` is in the same package or imported. **This is an API sketch**, and visibility must be adjusted so arbitrary modules cannot invoke `RequestScope.run` with a fabricated context. For example, keep the factory/binder package-private inside the entry-point module, while services receive only a *read-only* interface with the necessary information. Avoid turning a `public static run(...)` helper into a **caller/tenant impersonation** vector.

`call(Supplier<R>)` is a convenience wrapper for work that does not throw checked exceptions; the underlying `Carrier.call(ScopedValue.CallableOp)` API allows propagating exceptions according to its own signature. Only use the wrapper once exception handling and access control are properly accounted for by design.

## 5. Binding Lifetime, Rebinding, and Error Behavior

### 5.1. No Context Leakage on Completion or Exception

Unlike manual `ThreadLocal` management, `ScopedValue` automatically restores the binding after `run`/`call`, even when the lambda throws an error:

```java
// ScopeLife.java
public class ScopeLife {
    private static final ScopedValue<String> ID =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        try {
            ScopedValue.where(ID, "req-1").run(() -> {
                System.out.println(ID.get());
                throw new IllegalStateException("business failure");
            });
        } catch (IllegalStateException expected) {
            System.out.println("Caught: " + expected.getMessage());
        }

        System.out.println("Is bound? " + ID.isBound());
    }
}
```

Output:

```text
req-1
Caught: business failure
Is bound? false
```

Binding cleanup performed by the API **does not** automatically clean up database transactions, file handles, spans, MDC, or external resources. Each resource-management system still requires its own `try-with-resources`/`finally` and lifecycle boundaries.

### 5.2. Rebinding in Nested Scopes

Within an existing scope, you can create a new binding for the **same key** in a child scope. After the child scope exits, the outer binding is restored:

```java
// NestedScope.java
public class NestedScope {
    private static final ScopedValue<String> REQUEST_TAG =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_TAG, "outer").run(() -> {
            System.out.println(REQUEST_TAG.get());

            ScopedValue.where(REQUEST_TAG, "inner").run(() -> {
                System.out.println(REQUEST_TAG.get());
            });

            System.out.println(REQUEST_TAG.get());
        });

        System.out.println(REQUEST_TAG.isBound());
    }
}
```

Output:

```text
outer
inner
outer
false
```

Rebinding is meant for an **intentional** need such as an authorized sub-flow. **Do not turn rebinding into an arbitrary way to "switch tenants" mid-request.** Code deep in the repository layer should never rebind a different `tenantId` to bypass access control; tenant-switching authority must be verified at a trust boundary.

### 5.3. Unbound Keys, Null Bindings, and Misuse

- Calling `get()` when a key is unbound throws `NoSuchElementException`. That is a useful signal if a service **must** be invoked inside a request scope.
- `orElse(defaultValue)` is appropriate for **truly optional** data; never use a default tenant or default `"admin"` to mask a missing context binding.
- `where(key, null)` can create a binding with a `null` value. `isBound()` can still return `true` even though `get()` returns `null`. Hence this context design uses `Objects.requireNonNull(context)` and a record with required non-blank fields.
- Do not call `ScopedValue.newInstance()` per request to create a **new key**; a key should have a stable identity kept private inside the context manager. Each request only creates a new `RequestContext` value and binds it.

## 6. Data Access and Tenant Isolation: Binding Does Not Replace Authorization

A request context carrying `tenantId` tells service/repository layers which tenant is being served. However, **being able to read the tenant from `ScopedValue` does not automatically protect data**. The access boundary itself must enforce the required checks.

### 6.1. Keep Business Parameters Explicit

```java
Order findOrder(String orderId);
```

`orderId` is a business parameter, so pass it explicitly in the signature. A correlation ID, on the other hand, is typically a cross-cutting concern read by a logging adapter; the verified tenant is read at the repository/transaction boundary. Some domain APIs require the tenant explicitly to clarify the contract—in that case, still pass `tenantId` if it improves correctness or makes unit tests clearer. **Do not use `ScopedValue` to hide all parameters.**

A repository reading an order needs to filter by **tenant and order**, for example:

```sql
SELECT order_id, status
FROM orders
WHERE tenant_id = :tenant_id
  AND order_id = :order_id;
```

`:tenant_id` must originate from an **authorized** context; `:order_id` is business data. Use parameterized queries / prepared statements—never concatenate input strings into SQL. Across JPA, JDBC, R2DBC, and caching layers, verify that every data access path applies the tenant filter. Database Row-Level Security appropriate to your DBMS can add defense in depth; `ScopedValue` does not configure RLS on its own.

### 6.2. Non-Database Data Leak Paths

| System | When must it be partitioned by tenant? | Example |
| --- | --- | --- |
| Cache | When resource IDs can collide across tenants | Key includes tenant + resource ID |
| Idempotency | When multiple tenants use the same client idempotency key | Namespace by tenant |
| Object storage | When object keys can collide or buckets are shared | Dedicated prefixes / IAM policies |
| Message routing | When workers consume multiple tenants | Tenant in metadata verified at consumer |
| Audit | When logs/audits contain subject and resource | Restrict read permissions and retention |
| Database session | When using session variables/roles for RLS | Set and reset state per transaction/connection |

For example, a cache key `order:ORD-42` could return the wrong data if two tenants both have an order `ORD-42`. An internal structure like `tenant-a:order:ORD-42` separates scopes; however, do not expose these internal IDs through public APIs if they are sensitive.

### 6.3. Never Rebind to Another Tenant to Bypass Checks

Rebinding is **syntactically legal in Java**, so developers must verify permissions before switching contexts:

```java
// Anti-pattern: unauthorized code switches the tenant itself.
ScopedValue.where(CURRENT, unverifiedOtherTenantContext)
        .run(() -> repository.readAll());
```

If there is a genuine admin use case requiring a tenant switch, design a **dedicated authorized entry point** and audit the reason, scope, and resource. Expose binder APIs only to trusted components; combining a private key with code review/encapsulation reduces the chance of context spoofing, though it is not a sandbox against malicious code running in the same JVM.

## 7. Synchronous and Asynchronous Propagation

### 7.1. Same Thread: Nested Method Calls See the Binding

```java
ScopedValue.where(CURRENT, context).run(() -> {
    controller.handle(); // -> service -> repository -> audit
});
```

As long as all processing stays on the **same thread** inside the dynamic extent, deeper methods can read `CURRENT.get()`. That is the primary use case for `ScopedValue`.

However, web framework callbacks can switch threads, and parts of processing may continue after `run` finishes. For reactive pipelines such as Reactor, use the **framework's context mechanism** and supported bridges. Never assume calling `ScopedValue.get()` on any thread will see the original request.

### 7.2. ExecutorService Does Not Automatically Inherit Bindings

Example runnable on JDK 25, no preview APIs required:

```java
// ExecutorScopeDemo.java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorScopeDemo {
    private static final ScopedValue<String> ID =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        try (ExecutorService pool = Executors.newSingleThreadExecutor()) {
            ScopedValue.where(ID, "req-42").run(() -> {
                Callable<Boolean> plainProbe = ID::isBound;
                var withoutPropagation = pool.submit(plainProbe);
                String captured = ID.get();

                Callable<String> rebindProbe = () ->
                        ScopedValue.where(ID, captured).call(ID::get);
                var withExplicitPropagation = pool.submit(rebindProbe);

                try {
                    System.out.println(withoutPropagation.get());
                    System.out.println(withExplicitPropagation.get());
                } catch (Exception ex) {
                    throw new IllegalStateException(ex);
                }
            });
        }
    }
}
```

Expected output:

```text
false
req-42
```

The thread pool worker does not see the binding created on the submitting thread. In the second task, the program **captures** the value and opens a new binding inside the worker. For real requests, capture the **immutable `RequestContext`** if needed, and keep these tasks within a controlled request lifecycle. The pattern above awaits `Future.get()` before the outer scope ends, avoiding tasks that hold request privileges indefinitely.

### 7.3. Virtual Threads and Structured Concurrency

`ScopedValue` can be bound in a virtual thread just like in a platform thread, but spawning arbitrary threads/virtual threads **does not guarantee automatic context inheritance**. The `StructuredTaskScope` API provides inheritance of scoped bindings for subtasks with managed lifetimes, **but `StructuredTaskScope` is still preview in Java 25**. Because this lesson uses only finalized features, it **does not include preview APIs in the main runnable code**.

A `CompletableFuture.supplyAsync` or `ExecutorService.submit` task likewise does not automatically receive a `ScopedValue` from the submitting thread. Choose explicit context passing or an official framework adapter, then reopen the scope where the task runs if appropriate.

### 7.4. After the Response or Across a Message Queue

A background job should not continue using the full `Caller`/permissions of an HTTP request after the response has completed, because permissions may change and the job has a different lifecycle.

For queues or job schedulers:

1. Persist a minimal, normalized message/job payload (e.g., correlation ID, tenant selector, task type) without raw JWTs or secrets.
2. Have the consumer verify the message source, the service identity's permissions, and tenant processing rights at **consumption time**.
3. Construct an appropriate `JobContext` and bind a **new** scope for the job execution.
4. Clean up the lifecycle of transactions, log MDC, spans, and resources independently of `ScopedValue`.
5. For requests crossing HTTP/gRPC between processes, use allowed headers and distributed tracing propagation; **`ScopedValue` bindings do not cross the network**.

| Execution Pattern | Recommendation |
| --- | --- |
| Synchronous controller → service → repository on same thread | `ScopedValue` is a sound choice for cross-cutting context |
| Short executor task awaited within the request | Capture immutable context, rebind in a controlled manner |
| Reactive/continuation switching threads | Framework context propagation |
| Async job with independent lifecycle | Job identity + message metadata, re-verify permissions and open a new scope |
| Multiple processes/services | Protocol headers and trace propagation; do not treat in-JVM bindings as a protocol |
| Task requiring different permissions | Dedicated service principal/permissions; do not assume request privileges |

## 8. Correlation ID, Logs, Traces, and Metrics: Link Without Equating

### 8.1. Correlation ID Is Not Trace ID

A request may carry:

```text
correlationId = req-42
traceId       = 9f6cf33ea95c492da9e81004f0ce8a71
spanId        = d1e1f66234be0a3c
```

A correlation ID is an application identifier used to find related logs and audits. Trace ID and span ID belong to the tracing system and require the corresponding exporter, sampling, context propagation, and backend. Having a `ScopedValue` binding does not prove that a trace collector is receiving data.

If passing a correlation ID through HTTP headers, restrict characters and length as in `RequestBoundaryDemo`. Use supported tracing libraries to propagate trace headers and create spans; do not treat the correlation ID as a parent trace ID.

### 8.2. ScopedValue Does Not Automatically Populate MDC

Loggers using **MDC (Mapped Diagnostic Context)** normally have their own mechanism. An adapter and cleanup are required; for example, with **SLF4J** (an external library outside Java SE):

```java
// Snippet in an application already integrated with SLF4J.
RequestContext ctx = RequestScope.current();

try (var ignored = org.slf4j.MDC.putCloseable(
        "correlationId", ctx.correlationId())) {
    service.process();
}
```

`MDC.putCloseable` manages its corresponding MDC entry when the block exits, but it **does not automatically propagate MDC or `ScopedValue` across other threads**. When reactive code or executors switch threads, inspect the actual framework's logging/tracing context mechanism.

Never log raw `RequestContext.toString()`: the record may contain a tenant ID, subject ID, and permission list. Log only permitted fields with appropriate access control, redaction, and retention.

### 8.3. Never Put Per-Request IDs in Prometheus Labels

| Attribute | Structured logs | Trace attributes | Metric labels |
| --- | --- | --- | --- |
| `correlationId` | May be logged if character-validated | May be attached per policy | **No**: high cardinality |
| `tenantId` | Only when purposeful and access-controlled | Consider sensitivity | **Not by default**; risks cardinality/leakage |
| `caller.subjectId` | Protected audit logs only | Restricted | **No** |
| `permissions` or raw token | Do not log in full | No | **No** |
| `operation`, `result`, `environment` | Usually suitable | Usually suitable | Usually suitable due to bounded value sets |

`ScopedValue` does not encrypt values. In particular, the fact that every service can easily read `caller` does not mean you can automatically dump all caller data into logs, metrics, or baggage.

## 9. Integrating into Real Applications Without Overstepping ScopedValue's Scope

### 9.1. Choosing Where to Place the Binding

In a servlet/MVC application, the binding point is typically the **request adapter** layer after authentication and tenant authorization have established a trusted identity, but before invoking the synchronous controller/use case. Ensure that:

- Authentication and tenant selector validation have completed.
- All synchronous processing needing the context executes inside the `run/call` lambda, including error paths and required auditing.
- The binding closes before the request-serving thread returns to the pool.
- If the web framework uses async mechanisms or callbacks running on other threads, bridging is handled explicitly; do not assume `filterChain.doFilter` wraps every asynchronous completion.
- Log/MDC/tracing contexts are closed and restored using their own mechanisms.

Pseudocode showing **ordering**, independent of a specific framework's API names:

```java
// PSEUDOCODE: concrete adapter must be tailored to the framework.
VerifiedIdentity caller = authenticateAndVerify(request);
String tenant = authorizeTenant(caller, request.requestedTenant());
String id = normalizeOrGenerateCorrelationId(request.correlationHeader());

RequestContext context = buildImmutableContext(id, tenant, caller);

return requestScope.call(context, () -> controller.process(request));
```

This example **does not imply** that writing an arbitrary `requestScope` fully configures Spring Security, Jakarta Servlet, or Reactor. When integrating with a framework, use that framework's actual lifecycle APIs, especially for async paths. Java 25 provides `ScopedValue`, while authentication middleware, request lifecycle, and context bridging remain the responsibility of the application/framework.

### 9.2. One Context or Multiple Keys?

The Java 25 Javadoc recommends keeping the **number of `ScopedValue`s small**, because binding lookup and per-thread caching have their own cost. For three attributes sharing the request lifecycle, a `RequestContext` record makes the contract easier to maintain than three separate keys.

If there is a piece of data with a different lifecycle—for example, a `deadline` specific to an internal operation—you can use a separate key or pass an explicit parameter rather than stuffing everything into `RequestContext`. Do not turn the context into a "service locator" holding connections, HTTP request bodies, transaction managers, mutable maps, or oversized objects.

### 9.3. When to Choose ThreadLocal or Explicit Parameters

| Option | Use when | Risks / limitations |
| --- | --- | --- |
| `ScopedValue<RequestContext>` | One-way, immutable context tied to a dynamic scope | Does not propagate automatically across unstructured threads/executors; key access must be controlled |
| Explicit method parameters | Data is central to the business contract, needs easy testing and review | Intermediate layers may have to accept parameters solely to forward them |
| `ThreadLocal<T>` | Compatibility is required with APIs/libraries having specialized, controlled lifecycles | Mutable per thread, must be removed/restored properly; leak-prone with thread pools |
| Framework context (Reactor, tracing, security context) | Reactive/async flows or when the framework already provides appropriate propagation | Not automatically unified with `ScopedValue`; requires a supported adapter |
| Message/job metadata | Crossing processes or request lifetimes | Source, permissions, and data must be re-verified when the consumer receives it |

`ScopedValue` is not simply a "new `ThreadLocal` for every situation." It is designed for **one-way data from caller to callee** within a managed dynamic scope—ideal for an immutable request context, but unsuitable as a mutable state store modified by multiple layers.

## 10. Minimum Test Suite for RequestContext

### 10.1. Lifecycle Unit Tests: Bound, Restored, Exception

JUnit 5 example using only the official `ScopedValue` API:

```java
// ScopedLifecycleTest.java
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ScopedLifecycleTest {
    private static final ScopedValue<String> ID =
            ScopedValue.newInstance();

    @Test
    void missingScopeFailsClearly() {
        assertFalse(ID.isBound());
        assertThrows(NoSuchElementException.class, () -> ID.get());
    }

    @Test
    void valueExistsOnlyWithinCall() {
        String result = ScopedValue.where(ID, "req-A")
                .call(ID::get);

        assertEquals("req-A", result);
        assertFalse(ID.isBound());
    }

    @Test
    void nestedScopeRestoresPreviousValue() {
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
    void exceptionDoesNotLeakBinding() {
        assertThrows(IllegalStateException.class, () ->
                ScopedValue.where(ID, "req-error").run(() -> {
                    throw new IllegalStateException("failure");
                }));

        assertFalse(ID.isBound());
    }
}
```

These tests verify **binding lifetime**. They do not by themselves verify authentication, tenant isolation, or off-database data paths.

### 10.2. Testing Rejection of Unauthorized Tenants

Assuming `RequestBoundaryDemo` from Section 4 is in the same package as the test (or intentionally exported):

```java
import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RequestBoundaryTest {

    @Test
    void rejectsUnauthorizedTenantBeforeBinding() {
        var caller = new RequestBoundaryDemo.VerifiedIdentity(
                "user-7", Set.of("orders:read"), Set.of("tenant-a"));

        assertThrows(SecurityException.class,
                () -> RequestBoundaryDemo.handle(
                        caller, "tenant-b", "req-test", "ORD-1"));
    }

    @Test
    void acceptsAuthorizedTenantWithVerifiedCaller() {
        var caller = new RequestBoundaryDemo.VerifiedIdentity(
                "user-7", Set.of("orders:read"), Set.of("tenant-a"));

        String result = RequestBoundaryDemo.handle(
                caller, "tenant-a", "req-test", "ORD-1");

        assertTrue(result.contains("tenant=tenant-a"));
    }

    @Test
    void enforcesOperationPermission() {
        var caller = new RequestBoundaryDemo.VerifiedIdentity(
                "user-7", Set.of("orders:list"), Set.of("tenant-a"));

        assertThrows(SecurityException.class,
                () -> RequestBoundaryDemo.handle(
                        caller, "tenant-a", "req-test", "ORD-1"));
    }
}
```

The tests above only verify the boundary logic **illustrated in the snippet**. In a real system, you need integration tests with authentication middleware, tenant-aware repositories, and data for two tenants sharing the same `orderId`. Tests must ensure tenant A cannot read or modify tenant B's resources even when caches, message consumers, or alternate code paths are exercised.

### 10.3. Verifying Threads Do Not Mix Requests

Submit two tasks to a thread pool, each binding its own context; results must preserve their respective values and not leak into subsequent work:

```java
// ConcurrentScopeTest.java
import java.util.concurrent.Callable;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ConcurrentScopeTest {

    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    @Test
    void independentTasksKeepTheirOwnValues() throws Exception {
        try (var pool = Executors.newFixedThreadPool(2)) {
            Callable<String> aTask = () ->
                    ScopedValue.where(TENANT, "tenant-a").call(TENANT::get);
            Callable<String> bTask = () ->
                    ScopedValue.where(TENANT, "tenant-b").call(TENANT::get);
            var a = pool.submit(aTask);
            var b = pool.submit(bTask);

            assertEquals("tenant-a", a.get());
            assertEquals("tenant-b", b.get());

            Callable<Boolean> unboundProbe = TENANT::isBound;
            var nextTask = pool.submit(unboundProbe);
            assertFalse(nextTask.get());
        }
    }
}
```

The two tasks may finish in any order; because each task binds and closes its own scope, `nextTask` must not observe a leftover value. This check is useful, though it does not replace load/stress tests for paths involving thread hopping and cancellation.

### 10.4. Staging Tests for Logging, Async, and Tenant Isolation

A minimal suite should verify:

1. Request missing auth → rejected before binding.
2. Valid auth but unauthorized tenant → 403 or corresponding permission error, no data returned.
3. Oversized correlation header or one containing newlines → replaced with a safe ID; raw header never written to logs.
4. Two consecutive requests on the same worker thread → logs/audits never carry the previous request's correlation ID or tenant.
5. Service exception → scope ends; transaction and MDC are cleaned up independently.
6. Async task without configured propagation → clearly reports missing context rather than falling back to a default tenant.
7. Job from a queue → identity is re-verified and a fresh `JobContext` is opened.
8. Repository/cache → data between tenants A and B never mixes when `orderId` collides.
9. Logging/tracing → no exposure of permissions or subject tokens; metric labels contain no correlation IDs.
10. Tested with the JDK 25 compiler and source level 25, without relying on preview APIs.

## 11. Troubleshooting Table

| Symptom | Common Cause | Where to Check |
| --- | --- | --- |
| `NoSuchElementException` from `CURRENT.get()` | Service called outside a scope or on a different thread | Trace callers; inspect scope boundaries and thread hops |
| `isBound() == true` but `get() == null` | Code bound `null` | Reject null contexts; enforce record invariants |
| Previous request's tenant appears in new request | Uncleaned `ThreadLocal`/MDC, static mutable state, or buggy wrapper | Distinguish values in `ScopedValue` vs. MDC; test with reused threads |
| Correlation ID disappears inside `CompletableFuture` | Executor does not auto-inherit bindings | Controlled capture/rebind or use framework context |
| Trace has a different ID than correlation ID | Two distinct identification mechanisms | Inspect trace propagation; do not force them to be identical |
| Auth passes yet wrong tenant is accessed | Tenant selector was not authorized; repo/cache not partitioned | Inspect trust boundaries and data access policies |
| Endpoint logs requests but produces no traces | Sampling/exporter/tracing instrumentation misconfiguration | Separate tracing checks from `ScopedValue` |
| Metrics explode in time series count | High-cardinality `correlationId`/`userId`/`tenantId` placed in labels | Use bounded tags; move details to appropriate audits/logs |
| Context missing in reactive requests | Thread switches inside the pipeline | Use framework context/adapters; do not assume same thread |
| Post-response job uses old caller privileges | `Caller` snapshot kept beyond its lifecycle | Use a service identity and re-authorize the job |
| `ScopedValue.where` fails to compile | Older JDK/source level or incompatible preview snippet | Check `java --version`, `javac --version`, and Java 25 API |
| `StructuredTaskScope` requires `--enable-preview` | Structured concurrency is still preview in Java 25 | Do not use preview in production baselines unless approved |

## 12. Practical Scenario: A Multi-Tenant Order API

### 12.1. Context

A hypothetical API receives:

```text
GET /tenants/tenant-a/orders/ORD-100
Authorization: Bearer [token]
X-Correlation-ID: req-42
```

`[token]` is merely an illustrative placeholder, not a real token. Authentication middleware verifies the token and returns `subjectId=user-7`, permission `orders:read`, authorized for `tenant-a`. The request boundary constructs `RequestContext` and executes the use case inside a scope. The repository must query the pair `tenant_id + order_id`; logs use the validated correlation ID; tracing bridging is handled separately.

**Correct flow:**

```mermaid
flowchart TD
    A["Request + token"] --> B{"Authentication valid?"}
    B -->|"No"| X["401 / reject"]
    B -->|"Yes"| C{"Tenant authorized?"}
    C -->|"No"| Y["403 / reject"]
    C -->|"Yes"| D["Validate correlation ID"]
    D --> E["Immutable RequestContext"]
    E --> F["ScopedValue.where(...).call(use case)"]
    F --> G["Permission check + tenant-aware repository"]
    G --> H["Response / audit"]
    H --> I["Scope auto restored"]
```

Suppose two consecutive requests run on the same platform thread: request A for `tenant-a` and request B for `tenant-b`. When `A` finishes, A's binding is restored; when B is bound, the service must see **only context B**. If MDC still shows A's ID, the cause is likely **MDC cleanup**, not `ScopedValue` retaining the old binding.

### 12.2. Incident Drills

1. Client replaces `tenant-a` with `tenant-b` even though the identity is only granted `tenant-a`. Expect **rejection before binding**.
2. Client sends a 500-character correlation ID containing `\\n`. Expect **server to generate a new ID** and not use the raw header as a log key.
3. Use case throws `IllegalStateException` midway. Expect the exception to propagate per HTTP handling and `ScopedValue` to no longer be bound outside the scope.
4. Service submits a task to an executor without capture/rebind. Expect the worker **not to see the context** and not to fall back to a default tenant.
5. A cache key contains only `orderId`. Expect a test with two tenants having the same `orderId` to catch the isolation bug even though the `ScopedValue` binding is correct.
6. A post-response job reuses the old `Caller`. Expect the design fix to use a service identity and authorization aligned with the job lifecycle.

### Self-Assessment Questions

1. Why use a single `ScopedValue<RequestContext>` instead of three separate keys in most request handlers?
2. How do `correlationId` and `traceId` differ?
3. Can a tenant ID from a header be bound immediately after format validation? Why or why not?
4. Does an immutable `record RequestContext` automatically guarantee tenant authorization?
5. How do `get()` and `orElseThrow(...)` help detect services running outside a scope?
6. When a nested scope ends, what happens to the outer binding?
7. Does an exception thrown inside `run` cause the binding to persist forever?
8. Does `ExecutorService.submit` inherit `ScopedValue` by default?
9. Why is `StructuredTaskScope` not used as a permanent feature of Java 25?
10. Why are tenant-aware queries and caches still needed even when the repository reads `CURRENT.get().tenantId()`?
11. Why should correlation IDs not be added to Prometheus metric labels?
12. What must be done when transitioning from an HTTP request to an independent background job?

## 13. Implementation Checklist and References

### 13.1. Code Review Checklist

- [ ] Toolchain, IDE, and build use Java 25 / appropriate source level; preview is not enabled solely for `ScopedValue`.
- [ ] `RequestContext` contains at minimum the correlation ID, authorized tenant, and caller snapshot with no raw secrets.
- [ ] Correlation ID has length/character limits; invalid IDs are rejected or replaced with server-generated IDs, preventing log injection.
- [ ] Tenant selection is **authorized** against the verified identity before binding.
- [ ] The `ScopedValue` key is `private static final`, without calling `newInstance()` per request.
- [ ] Binder/`current()` have appropriate visibility; untrusted code cannot create a "trusted" scope.
- [ ] `where(...).run/call` wraps the exact synchronous processing lifetime without keeping a global carrier.
- [ ] Exceptions do not leak bindings; log MDC, spans, transactions, and database resources have independent lifecycle cleanup.
- [ ] Async/executor/reactive thread hops are handled explicitly; post-response jobs have their own identity.
- [ ] Repositories, database RLS/caches/idempotency, and queues all enforce tenant isolation.
- [ ] Logs/traces do not expose caller permissions or secrets; metric tags remain low-cardinality.
- [ ] Tests cover unauthorized tenants, reused threads, nested scopes, exceptions, async execution, and two-tenant data isolation.

### 13.2. Official Java 25 References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): feature finalized in Java 25, one-way transmission and dynamic scope principles.
- [Java SE 25 API — java.lang.ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `get`, `isBound`, `orElse`, rebinding, per-thread semantics, and inheritance notes.
- [Java SE 25 API — ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `run`, `call`, and binding restoration mechanics.
- [Java SE 25 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): **preview feature in Java 25**, referenced to understand cross-thread inheritance limits, not used in permanent examples.
- [Java SE 25 Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): checking feature status when upgrading JDK versions.

**Conclusion:** In Java 25, `ScopedValue` is the official tool for passing an **immutable `RequestContext`** through a synchronous call chain within a managed scope. Good context design starts with **authentication, tenant authorization, and correlation ID validation**, and only then creates the binding. The binding does not replace data isolation, tracing, log context, access control, or context propagation across asynchronous boundaries. By cleanly separating these responsibilities and thoroughly testing the lifecycle, applications can reduce cross-cutting parameter clutter, keep execution flows easy to follow, and prevent context leakage across requests.
