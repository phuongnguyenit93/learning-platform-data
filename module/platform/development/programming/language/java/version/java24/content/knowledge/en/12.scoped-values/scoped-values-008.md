# Designing an Immutable Request Context and Controlling Key Access

> **Chapter:** Scoped Values  
> **Learning module:** `JAVA_VERSION_JAVA24` — exploring Java 24 capabilities useful for building systems on modern JDKs, distinguishing standard APIs from previews, selecting appropriate applications, and testing compatibility.  
> **Updated:** November 29, 2026. **Scoped Values are Fourth Preview in JDK 24** ([JEP 487](https://openjdk.org/jeps/487)) and **became a standard API starting in JDK 25** ([JEP 506](https://openjdk.org/jeps/506)). JDK 27 continues to provide `java.lang.ScopedValue` as a standard API. This lesson prioritizes designs and syntax still applicable on JDK 25–27; JDK 24 information is kept to explain the upgrade path, and continuing new system development dependent on old previews is not recommended.

## 1. Problem: Passing Request Information Without Scattering Parameters Across the Application

In an HTTP or RPC service, multiple layers may need parts of the same information: **request ID**, authenticated principal identifier, verified tenant, deadline, confirmed permissions, or locale choice. For example:

```text
HTTP filter / RPC interceptor
       │ authenticates, creates RequestContext
       ▼
Controller ──► Service ──► Repository
       │          │           │
       └─ needs requestId for logging, tracing
                  └─ needs principal/permission for access checks
```

If a context object is passed through every parameter list, intermediate methods must know about and forward information they do not use. If a mutable global `static` or an uncleaned `ThreadLocal` is used, there is a risk of retaining stale context across requests, especially with executors and thread pools.

`ScopedValue<T>` is a **key for accessing a value temporarily bound within a dynamic execution scope** (*dynamic scope*). When code within the scope has access to the key object, it can read the value via `get()`; upon leaving the scope, the binding is automatically restored or removed, even if an exception occurs.

A sound design must satisfy four conditions simultaneously:

1. **Request context data is immutable or safe to share**, containing no references to mutable structures that other code could alter.
2. **Keys are encapsulated**: keep `ScopedValue` in a `private static final` field and expose only the accessors genuinely needed.
3. **Bindings are established only by a trusted layer**, after authenticating and validating request claims; never let external input choose principals or permissions on its own.
4. **Lifecycle is tied to the request**: the scope begins right at the request boundary and ends before the request returns; async tasks have an explicit context-propagation strategy.

**Scoped Values do not replace authentication/authorization, do not encrypt data, and are not a security sandbox.** They help code pass data one-way and reduce the chance of callees mutating a caller's binding; authorization decisions still belong to the business security layer.

## 2. API Status Across JDK Releases

| JDK | JEP / Status | Syntax Example | Appropriate Build Command |
|---|---|---|---|
| **24** | [JEP 487](https://openjdk.org/jeps/487) — **Fourth Preview** | `ScopedValue.where(KEY, value).run(...)/call(...)` | Use JDK 24 itself with `--enable-preview --release 24`; JVM at runtime also requires `--enable-preview`. |
| **25** | [JEP 506](https://openjdk.org/jeps/506) — **Standardized** | `ScopedValue.where(...).run/call` syntax is standard. | Compile with `javac --release 25`, no preview flag needed solely for Scoped Values. |
| **26–27** | `java.lang.ScopedValue` API continues to be supported | `newInstance`, `where`, `get`, `isBound`, `orElse`, `orElseThrow`, `Carrier.run/call` | Use the actual `--release` level; this API requires no preview flag. |

Earlier preview rounds prior to Java 24 had convenience factories with different names. **Do not use obsolete preview examples** such as `ScopedValue.runWhere(...)` or `ScopedValue.callWhere(...)` when writing new code: in Java 24+, the stable idiom is `ScopedValue.where(key, value).run(...)` and `.call(...)`.

Distinguish **Scoped Values (standard)** from **Structured Concurrency (still preview in JDK 27)** (JEP 533). You can use Scoped Values on JDK 25+ without Structured Concurrency; only the examples below using `StructuredTaskScope` require enabling preview for the exact JDK version.

## 3. Key, Value, and Dynamic Scope Model

### 3.1. Create Keys Once, Vary Values Per Request

```java
// Declared in the class responsible for managing request context
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

void handle(String validatedRequestId) {
    ScopedValue.where(REQUEST_ID, validatedRequestId)
               .run(() -> process());
}

void process() {
    System.out.println(REQUEST_ID.get());
}
```

Do not confuse three distinct entities:

| Component | Purpose | Lifecycle |
|---|---|---|
| **`ScopedValue<T>` key** | Key identity used to look up an active binding. | Typically lives with the class/module via a `private static final` field. |
| **Value `T`** | Data snapshot of one request, e.g., `RequestContext`. | Created fresh per request; do not use objects whose data is mutated across requests. |
| **Binding in `Carrier.run/call`** | Attaches a key to a value for the **current thread** within the dynamic scope. | Active only while running the wrapped operation; upon exit, removed or restored to prior binding. |

There is no need to call `ScopedValue.newInstance()` for **each request**. The recommended pattern is a small set of static keys managed by a trusted class; each request gets its **own value** and calls `where(...)`. The JDK 27 Javadoc also encourages keeping the number of keys small; bundling related metadata into a record can make more sense than creating dozens of keys and looking them up repeatedly.

### 3.2. `run`, `call`, and Reading When Unbound

```java
private static final ScopedValue<String> TRACE =
        ScopedValue.newInstance();

static String makeResponse() {
    return "request=" + TRACE.get();
}

static void example() {
    ScopedValue.where(TRACE, "req-101").run(() -> {
        System.out.println(makeResponse());
    });

    String response = ScopedValue.where(TRACE, "req-102")
            .call(() -> makeResponse());
    System.out.println(response);
}
```

`run(Runnable)` is for operations returning no result; `call(ScopedValue.CallableOp)` returns a result and can propagate exceptions from that operation. `ScopedValue.Carrier` is an **immutable** mapping of keys to values; calling `where(...)` creates a new Carrier rather than modifying the existing mapping.

When the key is unbound on the current thread:

- `KEY.isBound()` returns `false`.
- `KEY.get()` throws `NoSuchElementException`.
- `KEY.orElse(defaultValue)` returns the default value if the key is unbound.
- `KEY.orElseThrow(() -> new IllegalStateException(...))` lets you report a clearer error at application boundaries.

The Javadoc permits `ScopedValue.where(KEY, null)`: the key is **still bound**, while `get()` returns `null`. For **request contexts**, **reject null in application code** and use the *unbound* state to represent "not inside a request"; this avoids ambiguity between "binding exists as null" and "no binding."

### 3.3. Automatic Restoration Upon Exit, Even on Exceptions

```java
ScopedValue.where(TRACE, "req-error").run(() -> {
    if (!TRACE.isBound()) {
        throw new AssertionError("Must have binding");
    }
    // Business code may throw an exception here.
});

// After run(), TRACE returns to its prior state.
System.out.println(TRACE.isBound()); // false if unbound initially
```

If the lambda throws an exception, the binding is still removed as the stack unwinds; the caller can handle errors outside `run`/`call`. Never leak a `ScopedValue.Carrier` reference to an async system expecting the dynamic scope to extend indefinitely.

## 4. Designing a Truly Immutable `RequestContext`

### 4.1. A Record Does Not Mean Deep Immutability

A Java `record` generates `final` fields for its components, yet **does not freeze referenced objects**. Here is an incorrect example:

```java
// Violates immutability contract if roles can be mutated.
record UnsafeContext(String requestId, java.util.Set<String> roles) {}

var mutableRoles = new java.util.HashSet<String>();
mutableRoles.add("orders:read");
var ctx = new UnsafeContext("req-1", mutableRoles);
mutableRoles.add("orders:write"); // The value seen via ctx also changes.
```

A better pattern: copy collections before storing them in the context, validate fields, and avoid holding objects with mutable state:

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

record RequestContext(
        String requestId,
        String principalId,
        Set<String> permissions,
        Instant deadline) {

    RequestContext {
        requestId = Objects.requireNonNull(requestId, "requestId");
        principalId = Objects.requireNonNull(principalId, "principalId");
        permissions = Set.copyOf(
                Objects.requireNonNull(permissions, "permissions"));
        deadline = Objects.requireNonNull(deadline, "deadline");

        if (requestId.isBlank() || principalId.isBlank()) {
            throw new IllegalArgumentException("ID must not be blank");
        }
    }
}
```

In this design `String` and `Instant` are immutable; `Set.copyOf` creates an unmodifiable set of immutable `String`s. If a component is `byte[]`, `List<MutableUser>`, `Map<String, MutableSession>`, or `AtomicReference`, merely calling `List.copyOf`/`Map.copyOf` **still does not guarantee deep immutability** of each element; create a semantically sound snapshot or change the design.

**Do not place credentials, access tokens, mutable internal sessions, DB transactions, or open streams** into a widely shared context. If sensitive details such as principal/tenant are included, only authorized code should have an accessor; loggers should log only a normalized request ID rather than printing `RequestContext.toString()`, since a record's default `toString()` outputs every component.

### 4.2. What Should Be Bundled into Context, and What Should Be Passed Explicitly?

| Data | Suitable for one-way context? | Notes |
|---|---|---|
| Correlation/request ID | **Yes** | Use an identifier generated/validated by a trusted layer; do not log raw unvalidated headers. |
| Locale or immutable deadline | **Yes** | Does not replace I/O timeouts; the deadline should still be checked where operations execute. |
| Authenticated principal ID, tenant ID | **Conditionally** | Store only the required snapshot and restrict accessors; never let clients assert identity directly. |
| Verified permission list | **Conditionally** | Immutable snapshot; must account for updates/revocation per policy; does not replace service/resource checks. |
| Mutable connection/transaction/response | **No** | Manage lifecycle via parameters, framework-specific contexts, or `try-with-resources`. |
| Tokens, passwords, private keys | **No** | Risk of accidental reads/logging and propagation across layers; use proper secret storage/delegation. |
| Mutable state for returning results from callee to caller | **Unsuitable** | ScopedValue targets **one-way** propagation; use return values, parameters, collectors, or valid synchronization. |

## 5. Complete Example: Encapsulating the Key and Providing Minimal Accessors

The example below places the key object in a **`private static final` field**, without returning the key to external code. To illustrate authorization, permissions come from a **simulated authenticated boundary**; in a real web app, authentication code must extract claims from a verified session/token rather than trusting caller input directly.

File `ScopedRequestContextDemo.java` — runs with **Java 25+ without preview**:

```java
import java.util.Objects;
import java.util.Set;

public final class ScopedRequestContextDemo {
    // Capability key: never expose via a public getter.
    private static final ScopedValue<RequestContext> ACTIVE =
            ScopedValue.newInstance();

    private record RequestContext(
            String requestId,
            String principalId,
            Set<String> permissions) {
        RequestContext {
            requestId = Objects.requireNonNull(requestId);
            principalId = Objects.requireNonNull(principalId);
            permissions = Set.copyOf(Objects.requireNonNull(permissions));
            if (requestId.isBlank() || principalId.isBlank()) {
                throw new IllegalArgumentException("Invalid ID");
            }
        }
    }

    // Only code at the proper trust boundary invokes this method.
    private static String handleVerifiedRequest(
            String requestId,
            String verifiedPrincipalId,
            Set<String> verifiedPermissions) {
        var snapshot = new RequestContext(
                requestId, verifiedPrincipalId, verifiedPermissions);

        return ScopedValue.where(ACTIVE, snapshot)
                .call(ScopedRequestContextDemo::readOrder);
    }

    private static RequestContext currentInternal() {
        return ACTIVE.orElseThrow(
                () -> new IllegalStateException("Missing request context"));
    }

    // Exposes only metadata needed for tracing.
    public static String currentRequestId() {
        return currentInternal().requestId();
    }

    // Permission policy checked at a trusted layer.
    private static void requirePermission(String permission) {
        if (!currentInternal().permissions().contains(permission)) {
            throw new SecurityException("Missing permission " + permission);
        }
    }

    private static String readOrder() {
        requirePermission("orders:read");
        return "OK (" + currentRequestId() + ")";
    }

    public static void main(String[] args) {
        System.out.println(handleVerifiedRequest(
                "req-101", "user-1", Set.of("orders:read")));
        System.out.println(handleVerifiedRequest(
                "req-102", "user-2", Set.of("orders:read")));

        // No binding remains after each request completes.
        System.out.println("Bound after requests? " + ACTIVE.isBound());

        try {
            handleVerifiedRequest("req-403", "user-3", Set.of("profile:read"));
        } catch (SecurityException denied) {
            System.out.println("Denied");
        }
        System.out.println("Bound after error? " + ACTIVE.isBound());
    }
}
```

Expected output:

```text
OK (req-101)
OK (req-102)
Bound after requests? false
Denied
Bound after error? false
```

Notable points:

1. `ACTIVE` lives for the entire lifetime of the class, but each call to `handleVerifiedRequest` creates a **new `RequestContext`** and binds it only during `call(...)`.
2. `currentRequestId()` is a narrow API for logging/tracing; it **does not return `ScopedValue<RequestContext>`** or full principal/permissions details.
3. `currentInternal()` and `requirePermission(...)` are private, so only trusted code evaluates permissions; callers cannot fetch or alter the key binding from outside the class.
4. Context does not linger after the request finishes, even when `SecurityException` is thrown.
5. This is a demonstration of **controlling access to context**. Production systems must check tokens/sessions/tenants/resources, permission revocation status, and auditing at the proper security boundary; `permissions.contains(...)` here is only an illustrative policy.

## 6. A Key Is a Capability: Controlling Who Can Read and Bind

### 6.1. Keep the Key Private; Do Not Let Callees Arbitrarily Rebind

Oracle's Javadoc refers to a `ScopedValue` object as a **capability/key**: code can only read a key's binding if it holds a **reference to that exact key object** and a binding is active on the running thread.

Recommended:

```java
private static final ScopedValue<RequestContext> ACTIVE =
        ScopedValue.newInstance();

// An accessor with narrow scope and clear control logic.
public static String requestIdForLogging() {
    return ACTIVE.get().requestId();
}
```

Not recommended:

```java
// DO NOT DO THIS: arbitrary code can hold the key and open nested scopes.
public static final ScopedValue<RequestContext> ACTIVE =
        ScopedValue.newInstance();

// DO NOT DO THIS: exposes the capability directly.
public static ScopedValue<RequestContext> rawKey() {
    return ACTIVE;
}
```

Anyone with the key can call `KEY.get()` **and** perform `ScopedValue.where(KEY, fakeContext).run(...)` to **temporarily rebind** in an inner dynamic scope. ScopedValue has no `set()` method on an active binding, yet **rebinding is a valid feature**. Therefore, do not misread "ScopedValue is read-only" as "anyone holding the key cannot alter the visible value."

### 6.2. Java Access Control and Application Security Layers Differ

| Mechanism | What does it protect? | What does it not protect against? |
|---|---|---|
| `private static final ScopedValue<...>` | Ordinary Java code outside the class/nest cannot access the key object directly; reference is final. | Does not replace user permissions; does not turn the JVM into a sandbox against code with instrumentation/deep reflection privileges. |
| JPMS `exports` and restricting `opens` | Limits package APIs and deep reflection via the module graph. | Does not authenticate HTTP requests; if packages/modules are overly opened, protection weakens. |
| Narrow `requestId()` accessor | Returns only permitted data, hiding the rest of the context. | Does not guarantee the request ID is safe to log if unvalidated initially. |
| Trusted binding boundary | Prevents external code from arbitrarily choosing principals/permissions. | Does not verify identity if upstream auth logic is flawed. |
| Immutable context snapshot | Prevents receiving code from mutating fields/collections and affecting the active request. | Does not protect against data leaks via logging, reflection, or overly broad API responses. |

**Production design:** keep keys inside a managed package/module; public APIs should allow starting requests only from authenticated components and return minimal metadata. If running untrusted plugins in the same JVM with elevated privileges, `private` is not an absolute wall; use process/service isolation, true sandboxing, and proper permission policies.

### 6.3. Do Not Confuse Context with Resource Authorization

Even when `currentInternal().permissions().contains("orders:read")` is true, a request may **still not** be allowed to read another tenant's orders. The service/resource layer must still verify ACLs, ownership, tenant isolation, current policy versions, and revoked permissions. Context merely carries a **point-in-time snapshot of authentication/request identification**; final authorization policy should never be defined solely by whether a key is bound.

## 7. Nested Scopes and Rebinding: What Happens to Request Context?

ScopedValue uses **dynamic scoping**. A new binding for the same key in a nested scope **shadows the outer binding**, and once the nested scope finishes, the previous binding is restored:

```java
private static final ScopedValue<String> TRACE = ScopedValue.newInstance();

static void demonstrateNestedScopes() {
    ScopedValue.where(TRACE, "outer").run(() -> {
        System.out.println(TRACE.get()); // outer

        ScopedValue.where(TRACE, "inner").run(() -> {
            System.out.println(TRACE.get()); // inner
        });

        System.out.println(TRACE.get()); // outer
    });
    System.out.println(TRACE.isBound()); // false
}
```

For trace metadata, nested rebinding can serve a sub-operation needing its own correlation ID. For **security identity or permissions**, however, rebinding to a principal with broader privileges is sensitive behavior; only code at a trusted boundary should perform it and only for an explicit business reason. Never pass the key to a service so it can grant itself permissions in a child scope.

### 7.1. Binding Restoration Flow

```mermaid
flowchart TD
    A["No binding for TRACE"] --> B["where(TRACE, outer).run(...)"]
    B --> C["TRACE.get() → outer"]
    C --> D["where(TRACE, inner).run(...)"]
    D --> E["TRACE.get() → inner"]
    E --> F["Exit inner → restore outer"]
    F --> G["Exit outer → unbound"]
```

This is **scope semantics**, not continuous global variable mutation. If a nested operation throws an exception, Java still restores the binding before the exception propagates outward.

### 7.2. Multiple Keys or One Record?

```java
ScopedValue.where(TRACE_ID, "r-42")
           .where(LOCALE, java.util.Locale.forLanguageTag("vi-VN"))
           .run(() -> process());
```

This binds multiple keys through a single Carrier; apply this when data items have **different owners and read permissions**. If every layer needs a cohesive snapshot, a single `ScopedValue<RequestContext>` can be easier to manage. However, **do not lump sensitive data into one record and then grant all callers access to read the entire record**; choose grouping by access boundaries, not merely line count.

## 8. Cross-Thread Context Propagation: Not All Threads Inherit Automatically

Bindings are **per-thread**. On the same thread, deeper method calls do not need context passed as a parameter. However, when crossing threads:

- Calling `Thread.startVirtualThread(...)` or `new Thread(...)` inside a scope **does not mean** ScopedValue bindings propagate automatically to the new thread in a way guaranteed for all threads.
- `CompletableFuture.supplyAsync(...)`, thread-pool executors, or framework callbacks **do not automatically** carry the calling thread's ScopedValues. Never depend on incidental framework behavior.
- **Structured Concurrency** with `StructuredTaskScope` provides structured inheritance: a scope **opened inside a binding** captures bindings at open time, and subtasks created by `fork` receive those bindings. They finish within the scope's lifecycle; `close()` guarantees child threads have terminated before the outer binding is removed.
- Value objects are shared across threads; if a value is mutable, proper synchronization is mandatory. **Prefer immutable records** to prevent races.

### 8.1. Inheritance Example with JDK 27 `StructuredTaskScope`

**Note:** Only `ScopedValue` is standard. `StructuredTaskScope` **remains preview in JDK 27**, so this example must use `--enable-preview`. File `ScopedInheritance27.java`:

```java
import java.util.concurrent.StructuredTaskScope;

public final class ScopedInheritance27 {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static String subtask(String source) {
        return REQUEST_ID.get() + ":" + source;
    }

    public static void main(String[] args) throws Exception {
        String combined = ScopedValue.where(REQUEST_ID, "req-42")
                .call(() -> {
                    // Open scope INSIDE the request binding.
                    try (var scope = StructuredTaskScope.<String>open()) {
                        var a = scope.fork(() -> subtask("A"));
                        var b = scope.fork(() -> subtask("B"));
                        scope.join();
                        return a.get() + " | " + b.get();
                    }
                });
        System.out.println(combined);
        System.out.println(REQUEST_ID.isBound()); // false
    }
}
```

Expected output:

```text
req-42:A | req-42:B
false
```

Run with **an actual JDK 27**:

```bash
javac --enable-preview --release 27 ScopedInheritance27.java
java --enable-preview ScopedInheritance27
```

If you create `StructuredTaskScope` **before** opening the binding and then `fork` under a binding that differs from the captured one, structural verification can report `StructureViolationException`. Always open the scope inside the inherited binding, then `fork`, `join`, and `close` before the request ends. Do not use examples from JDK 24's `StructuredTaskScope.ShutdownOnSuccess` preview rounds as a template for JDK 27 because that API has changed.

### 8.2. Crossing into Executors/Async Callbacks: Prefer Explicit Passing

If you must submit a task to an executor outside a structured scope, pass **a non-sensitive snapshot** or only the exact data the task needs via **method parameter**, or actively rebind at a trusted entrypoint:

```java
// Design example: task needs only requestId for tracing.
String stableRequestId = currentRequestId();
executor.submit(() -> processWithRequestId(stableRequestId));
```

This snippet assumes `executor` and `processWithRequestId` are already defined in the application. Do not pass an entire security context to a background task that outlives the HTTP request, unless there are explicit rules for lifetime, identity delegation, and revocation. Do not enqueue `ScopedValue.Carrier` for reuse across later requests — scoped bindings are designed for controlled call structures.

## 9. Comparing `ScopedValue`, `ThreadLocal`, and Explicit Parameters

| Criterion | `ScopedValue<T>` (JDK 25+) | `ThreadLocal<T>` | Method parameter |
|---|---|---|---|
| How is the value accessed? | Via key and binding in dynamic scope. | Via thread's thread-local map; code holding key can `get/set/remove`. | Present in method signature, passed by caller. |
| Who modifies the binding? | No setter on current binding; code holding key can **rebind in a nested scope**. | Any code holding the `ThreadLocal` key can `set`/`remove`. | Caller passes a different object; receiver can mutate if object is mutable. |
| Lifecycle | Bounded by `where(...).run/call`, auto-restored on exit. | Can persist with the thread until `remove` or thread termination. | Follows parameters and program stack/heap references. |
| Leak risk across thread pools | No binding persists past scope; still must manage thread handoffs properly. | High if `remove()` is forgotten on reused threads. | Not an implicit context, though objects can still be retained unintentionally. |
| Propagation across structured subtasks | Supported inheritance with `StructuredTaskScope` (separate preview). | `ThreadLocal` is not normally inherited; `InheritableThreadLocal` has different semantics and higher cost. | Must pass manually via lambda/constructor. |
| Ease of auditing read access | Encapsulating key and accessors limits where it is accessed. | Key encapsulation helps too, though setters affect stored state. | Directly visible in signatures; ideal for security-critical APIs. |
| Best suited for | One-way immutable context passed down application-controlled call chains. | State that genuinely must stick to a thread with managed lifecycle. | Data that is a core business dependency or critical boundary. |

**Selection rule:** If a transaction-handling method needs `tenantId` to decide which records may be read, passing `tenantId` explicitly and enforcing permissions at the boundary can be easier to audit than relying on an implicit context. Use ScopedValue for **cross-cutting metadata** (correlation, tracing, authenticated context metadata) where few intermediate methods need to understand that data.

## 10. Testing Request Isolation, Rebinding, and Security Flaws

A thorough Scoped Values test does not just verify what value is read; it also ensures **no residue from previous requests**.

| Test case | What to verify |
|---|---|
| Requests A and B run sequentially on the same thread | A reads A, B reads B; when each ends, key is unbound if initially unbound. |
| A and B run concurrently on two virtual threads | Each thread sees only its own binding; no shared global mutable state. |
| Nested scope rebinds tracing key | Inner reads inner; exiting inner restores outer; after outer, key is unbound. |
| Exception occurs mid-request | Binding is removed/restored by the scope's cleanup mechanism, no `ThreadLocal.remove()` needed. |
| Read outside request | `get()` throws `NoSuchElementException`, or accessor throws a meaningful `IllegalStateException`. |
| Missing business permission | Rejected by trusted layer; no code relies on key presence alone to grant permission. |
| Mutable collection passed to record | Snapshot does not change when the input collection is mutated later. |
| `where(KEY, null)` | API allows null bindings; application context policy must explicitly reject/check it. |
| Key accidentally returned by API | Inspect public source/APIs; avoid methods returning `ScopedValue<?>` or full credential-bearing context. |
| Manual executor/`CompletableFuture` | Do not assume inheritance; test explicit propagation and task lifespan. |
| `StructuredTaskScope` inside binding (JDK 27 preview) | Children read the same snapshot; parent waits for them to finish before scope is torn down. |
| Two tenants using the application together | Cross-tenant data checks at resource layer, not only in ScopedValue accessors. |

### 10.1. A Simple Concurrency Test Without Preview

You can run two independent virtual threads, **each opening its own binding**; this tests isolation without depending on Structured Concurrency:

```java
import java.util.concurrent.CountDownLatch;

public class IndependentBindings {
    private static final ScopedValue<String> REQ = ScopedValue.newInstance();

    static Thread start(String requestId, CountDownLatch ready,
                        CountDownLatch release) {
        return Thread.startVirtualThread(() ->
            ScopedValue.where(REQ, requestId).run(() -> {
                ready.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
                System.out.println(REQ.get());
            })
        );
    }

    public static void main(String[] args) throws InterruptedException {
        var ready = new CountDownLatch(2);
        var release = new CountDownLatch(1);
        Thread a = start("request-A", ready, release);
        Thread b = start("request-B", ready, release);
        ready.await();
        release.countDown();
        a.join();
        b.join();
        System.out.println(REQ.isBound()); // false on main thread
    }
}
```

The two output lines `request-A`/`request-B` may swap order due to scheduling, yet each thread always reads **the binding it set itself**. This example **does not demonstrate automatic inheritance** from parent to child: each virtual thread has its own `ScopedValue.where(...)`.

### 10.2. Design Flaws to Catch During Code Review

| Anti-pattern | Why is it dangerous? | Replace with |
|---|---|---|
| `public static final ScopedValue<AuthCtx> KEY` | External code can read and rebind context in nested scopes. | `private static final`; narrow read APIs, trusted binder. |
| `record Context(Set<Role> roles)` with mutable set | Record only stores the reference; roles can change mid-request. | `Set.copyOf` with immutable elements, defensive snapshot. |
| Public `bind(String user, Set<String> roles)` accepting raw input | Callers can claim to be admin. | Bind only after authentication/claims verification. |
| `return CONTEXT.get()` in public logging API | Exposes principal, roles, or unnecessary metadata. | Return validated request ID, hiding sensitive details. |
| Relying on `isBound()` to permit sensitive operations | Treats any bound request as authorized. | Authorization at the resource/service layer. |
| Pushing `RequestContext` with mutable session into background queue | Context outlives request; stale data/permissions may be misused. | Pass minimal values, delegate explicitly, and enforce deadlines. |
| Believing `Thread.startVirtualThread` inherits every key | No general inheritance semantics like `StructuredTaskScope`. | Bind inside child, or use version-appropriate `StructuredTaskScope`. |
| Calling `ScopedValue.get()` when unbound | Hard-to-diagnose `NoSuchElementException` in deep layers. | Enforce entrypoint and meaningful `orElseThrow` accessor. |
| Retaining `Carrier` to "keep context for app lifetime" | Breaks per-request scope expectations, risking identity/permission reuse. | Bind at the request boundary via `where(...).run/call`. |

## 11. Implementation Guide for HTTP Filters and RPC Interceptors

A common architecture:

```mermaid
flowchart TD
  A["Receive HTTP/RPC request"] --> B["Authenticate token/session"]
  B --> C{"Valid claims?"}
  C -->|"No"| D["401/403, do not bind security context"]
  C -->|"Yes"| E["Create immutable RequestContext"]
  E --> F["ScopedValue.where(KEY, ctx).call(...)"]
  F --> G["Controller / Service / Repository"]
  G --> H["Read only via needed accessors"]
  H --> I["Service checks permissions at resource boundary"]
  I --> J["Close I/O, complete child tasks"]
  J --> K["Exit scope, binding auto-restores"]
```

Follow this sequence:

1. **Authenticate input**: verify token/session signature, expiry, tenant, audience, and claim validity according to your system.
2. **Create snapshot**: generate/normalize request ID, determine principal/permissions from a trusted source, copy mutable data, set deadline.
3. **Open scope at the right boundary**: after authentication, wrap the entire synchronous request call chain in `where(KEY, context).call(...)`.
4. **Narrow read access**: expose `requestIdForLogging()` for telemetry; enforce business permissions via authorization services without exporting raw keys.
5. **Handle concurrency explicitly**: if using `StructuredTaskScope`, open the scope inside the binding and wait for children to finish; if using other executors, pass a minimal snapshot explicitly.
6. **Close resources and scope**: complete responses, DB connections, streams, and child tasks within the scope; exceptions should still flow to the proper HTTP/RPC exception mapper.
7. **Monitor**: track metrics for unbound access, permission denials, propagated context errors, request timeouts, and tenant isolation. Never log the entire context object.

Do not bundle a database transaction into the request context merely so repositories can access it implicitly; transactions have rollback/commit policies and distinct lifecycles that a transaction manager should normally govern. ScopedValue handles **metadata propagation**, not I/O, cancellation, or transaction management.

## 12. Java 24 Upgrades and Compilation

### 12.1. Standard Scoped Values Code on JDK 25+

For `ScopedRequestContextDemo.java`:

```bash
java --version
javac --version
javac --release 25 ScopedRequestContextDemo.java
java ScopedRequestContextDemo
```

You can replace `--release 25` with `--release 27` when the product supports only Java 27 and the matching compiler is available. **No `--enable-preview` is needed solely for `ScopedValue`**.

### 12.2. Checking Against Java 24 Fourth Preview

If you must maintain and verify code on **JDK 24 itself**:

```bash
# Use only with java and javac genuinely belonging to JDK 24:
javac --enable-preview --release 24 -Xlint:preview ScopedRequestContextDemo.java
java --enable-preview ScopedRequestContextDemo
```

In JDK 24, `ScopedValue` is preview; preview classes have version constraints. **Do not run JDK 27's `javac --enable-preview --release 24` to re-enable JDK 24 preview**. When upgrading to JDK 25+, rebuild with the appropriate target and **remove preview flags unless other preview features remain in use**.

### 12.3. When Also Using Structured Concurrency

On JDK 27, ScopedValues are standard while `StructuredTaskScope` remains preview, so specifically for `ScopedInheritance27.java`:

```bash
javac --enable-preview --release 27 ScopedInheritance27.java
java --enable-preview ScopedInheritance27
```

Do not copy JDK 24 `StructuredTaskScope` source (such as `ShutdownOnSuccess`) to JDK 27; its preview API has changed across multiple rounds. Propagating scoped values in structured child tasks remains a current concept, yet you must check the signatures of the **actual release**.

### 12.4. Decision Matrix

| Project condition | Choice |
|---|---|
| Running Java 25+ and need immutable request metadata across many methods | Use `ScopedValue<RequestContext>` with an encapsulated key and bind at the request boundary. |
| Must support Java 17/21 | Use explicit parameters or framework context/`ThreadLocal` cleaned up properly by lifecycle; do not depend directly on `ScopedValue` on older Java runtimes. |
| Only 1–2 methods need the data | Method parameters are usually clearer and easier to test. |
| Heavy virtual thread usage | ScopedValues can fit one-way data better than ThreadLocal; still benchmark the application and address unstructured async code. |
| Using `StructuredTaskScope` on JDK 27 | Requires preview flags for **`StructuredTaskScope`**, ensure child tasks complete within the binding, and keep context immutable. |
| Holds sensitive permissions or multi-tenant data | Bind only after auth, never leak keys or full contexts, enforce separate resource/ACL checks, handle expiry/revocation. |

## 13. Exercises and Self-Check Questions

**Exercise 1 — Scope:** Declare `private static final ScopedValue<String> REQUEST_ID`, bind `req-1` inside `run`, and read it with `get()`. Then call `get()` outside the scope. Explain why `NoSuchElementException` is thrown, and why `isBound()` returns `false`.

**Exercise 2 — Defensive copy:** Use a `HashSet<String>` as roles when creating a record; after binding, mutate the original set. Compare a record without `Set.copyOf` against a record with a defensive copy, and explain why the first version can cause authorization bugs.

**Exercise 3 — Capability:** Why does `public static ScopedValue<AuthCtx> key()` defeat the idea of restricting access? Write a `currentRequestId()` API that hides principal/permissions and permits only the authentication layer to bind context.

**Exercise 4 — Nested scope:** Bind `TRACE=outer`, then inside a nested scope bind `TRACE=inner`, and throw an exception. Describe the value read inside the nested scope, outside the nested scope yet inside outer, and after outer finishes.

**Exercise 5 — Concurrency:** In JDK 27, use `StructuredTaskScope.open()` **inside** a binding and fork two subtasks reading the request ID. Explain why every task sees the snapshot, yet Structured Concurrency still requires preview even though ScopedValues are standard.

**Exercise 6 — Security audit:** A public API lets clients pass `principalId` and `Set.of("admin")` and binds them directly. Identify the issue, propose extracting identity from an authentication filter, checking scope/authorization at the resource layer, and preventing logs from exposing sensitive details.

**Exercise 7 — Choosing versions:** Write the compile commands for Java 24 with preview and Java 25 without preview for the same scoped value example. Explain how to drop obsolete preview configurations when upgrading a project while retaining flags for any remaining preview features.

## 14. Conclusion for Modern JDK Adoption

Scoped Values address the need for **one-way data propagation with a clear scope that is hard to leak across requests**. The sustainable pattern on JDK 25–27 is to keep one or a small number of `private static final ScopedValue<T>` keys, **bind an immutable snapshot** via `ScopedValue.where(...).run/call(...)` at a trusted request boundary, and expose only the accessors genuinely needed.

Access to **the key** is a matter of **Java encapsulation and capability**; access to **business data** is a matter of **authentication, authorization, and tenant isolation**. Both must be managed; a private key does not replace a proper authorization system, and a record holding collections does not automatically ensure deep immutability.

When crossing threads, never assume bindings propagate automatically across executors/`CompletableFuture`. You can use inheritance with `StructuredTaskScope` for your target JDK, keeping in mind that the Structured Concurrency API remains preview in JDK 27. In legacy Java 24 code, ScopedValues were Fourth Preview; when deploying on JDK 25+, they are standard and **require no separate preview flag**. Always test request isolation, errors, concurrency, auth, and lifecycle on the actual runtime.

## 15. Official Sources

1. [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — status in JDK 24 and goal of passing immutable data.
2. [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506) — standardization in JDK 25.
3. [Oracle Java SE 24 — `ScopedValue` (Preview)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) — semantics of the Fourth Preview round.
4. [Oracle Java SE 25 — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — standard API, capability key, and rebinding.
5. [Oracle Java SE 27 — `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — per-thread binding, inherited structured tasks, immutability, and `orElseThrow`.
6. [Oracle Java SE 27 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — immutable mappings, `run/call/where`, and scope restoration.
7. [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) and [Oracle JDK 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — inheritance in subtasks, scope/owner rules.
8. [Oracle Java SE 25 — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — confirms Scoped Values are a standard API.
9. [Oracle JDK 27 — `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--release` and `--enable-preview` when using separate still-preview features.
10. [Oracle JDK 27 — Java Platform Module System](https://docs.oracle.com/en/java/javase/27/core/java-platform-module-system.html) — module boundaries, `exports`/`opens`, and controlling package accessibility.

> **Practical limitation:** Java examples must be compiled with the exact JDK versions stated; standalone illustrative snippets in the lesson are not all complete runnable files. This STEP 4 deliverable completes content translation and file output only; domain Content QA, real authentication system testing, and benchmarks belong to separate verification steps.
