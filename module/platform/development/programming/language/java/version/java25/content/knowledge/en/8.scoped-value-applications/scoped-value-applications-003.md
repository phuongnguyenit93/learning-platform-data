# Restricting Sensitive Data and Access to Context Keys

**Scoped Values** are an official API as of Java 25 (JEP 506), allowing a value to be bound to a **dynamic execution scope** so that methods called within that scope can read it without passing parameters through every layer. This mechanism is useful for request context, tenant context, correlation metadata, and read-only information during a single processing cycle.

However, a `ScopedValue<T>` key is not a secret vault, authentication system, or sandbox boundary. Permission to read or establish a binding depends on **who holds a reference to the key**, how the application exposes access APIs, and what code runs within the scope. A bound value may also contain sensitive data, be retained longer than expected, or be written to logs. This lesson belongs to the **ScopedValue Applications** chapter of **Java 25** and focuses on **“Restricting Sensitive Data and Access to Context Keys.”**

The lesson uses only the finalized Scoped Values API in Java 25; it does not rely on preview Structured Concurrency or outdated context-passing techniques. The goal is to design narrow keys, minimal values, short scopes, and explicit access controls.

## 1. Security Model: The Key Is a Capability, the Binding Is a Scope

A Scoped Value key is created via:

```java
private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();
```

This snippet involves two distinct elements:

- **Key** (`CURRENT`) is the object that identifies the binding. Code must hold a reference to the key to call `get()`, `isBound()`, or create a binding with `ScopedValue.where(key, value)`.
- **Value** (`RequestContext`) is the data associated with the key inside a dynamic scope. Calls executing within that scope can read the active binding.

Consequently, a reference to the key acts as a **capability in the application's API design**: whoever possesses the key can read bindings and create scope bindings for that key. This capability is governed by ordinary Java access rules (`private`, package-private, `public`, module boundaries)—it is not a sandbox mechanism against malicious code already running in the same JVM.

```mermaid
flowchart TD
    A["Trusted boundary: authenticate request"] --> B["Create validated RequestContext"]
    B --> C["ScopedValue.where(KEY, context).run(...)"]
    C --> D["Calls inside dynamic scope"]
    D --> E["Read via exposed accessor"]
    C --> F["Completion or exception"]
    F --> G["Previous binding is restored"]
    H["Code without KEY reference"] -.->|Cannot bind key directly| C
```

**Do not make the key public merely for calling convenience.** If a `public static final ScopedValue<RequestContext>` field is widely shared, any code able to access that field can create scope bindings for the key and read bindings within its own scope. This allows context spoofing inside any call branch controlled by that code.

## 2. Keeping Keys Private and Exposing Only Narrow Read APIs

A foundational design keeps the key `private static final` and provides only read methods:

```java
package com.acme.context.api;

import java.util.Objects;
import java.util.regex.Pattern;

public record RequestContext(
        String tenantId,
        String subjectRef,
        String correlationId) {

    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{8,64}");

    public RequestContext {
        tenantId = requireIdentifier(tenantId, "tenantId");
        subjectRef = requireIdentifier(subjectRef, "subjectRef");
        correlationId = requireIdentifier(correlationId, "correlationId");
    }

    private static String requireIdentifier(String value, String field) {
        Objects.requireNonNull(value, field);
        if (!SAFE_ID.matcher(value).matches()) {
            throw new IllegalArgumentException(field + " is invalid");
        }
        return value;
    }
}
```

```java
package com.acme.context.internal;

import java.util.Optional;
import java.util.Objects;
import java.lang.ScopedValue;
import com.acme.context.api.RequestContext;

public final class RequestScope {
    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestScope() {}

    public static RequestContext current() {
        if (!CURRENT.isBound()) {
            throw new IllegalStateException("No RequestContext in scope");
        }
        return CURRENT.get();
    }

    public static Optional<RequestContext> currentIfBound() {
        return CURRENT.isBound()
                ? Optional.of(CURRENT.get())
                : Optional.empty();
    }

    // Only code in package com.acme.context.internal can establish bindings.
    static void runWith(RequestContext context, Runnable action) {
        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");
        ScopedValue.where(CURRENT, context).run(action);
    }
}
```

This design demonstrates that:

1. Key `CURRENT` cannot be accessed directly from other packages.
2. Code in the internal package can call `RequestScope.current()`; consuming modules see only narrow accessors such as `RequestContextAccess.tenantId()`.
3. Establishing bindings is restricted via package-private `runWith(...)`; the trusted boundary in `com.acme.context.internal` is responsible for calling it.
4. `RequestContext` is a record containing immutable `String`s, preventing a module from mutating context fields after binding.

`RequestContext` is `public` in the example so modules can receive results from accessors; **that does not make the key public**. In a JPMS project, you can export the context-reading API package while keeping the implementation/binder in an internal package or module. If a public API returns a sensitive object, any caller permitted to call that API can still read the object's fields; design the granularity appropriately.

**Note on the sample API:** `runWith` is package-private, so the boundary calling it must reside in package `com.acme.context.internal`. A real project can place the authentication adapter in that same package or design a reviewed narrow facade; never make the key public just to solve wiring.

## 3. Key Access Scope and API Exposure Patterns

| Key Declaration | Who Can Reference the Key? | Design Risk |
| --- | --- | --- |
| `private static final` in a class | Only code inside the class (and Java-permitted nestmates) | Suitable for hiding both bind and read operations |
| Package-private `static final` | Code within the package | The package becomes a trust domain; avoid placing untrusted plugins in the same package |
| `public static final` | Any code able to see the class and field | Any caller can create its own bindings for the key |
| Returning the key via a public getter | Any caller receiving the reference | Equivalent to exposing the capability, even if the backing field is private |
| Keeping the key private, exposing only accessors | Callers can read only the data returned by accessors | Suitable for least privilege, though accessors still need data controls |

**The key name is not a secret.** Renaming variables, obfuscating names, or hiding the key in an obscure class does not create security. What matters is **not handing out the key reference to code that does not need bind/read rights**, and not exposing accessors that return more data than necessary.

A public accessor like `RequestScope.current()` means every module can read the entire `RequestContext` in scope. If a module only needs the tenant, consider an API that returns only the tenant identifier or an interface exposing just the needed operations. Do not hand out an object packed with sensitive data just to extract a single field.

### Distinguishing Read Permission from Binding Permission

`ScopedValue` has no setter on an active binding; however, code holding the key can **create a new scope** with `ScopedValue.where(...)`. Inside that new scope, the key's binding is set to the supplied value, and upon leaving the scope, the outer binding is restored.

Therefore:

- Expose only **getters/accessors** if callers only need to read.
- Keep binding APIs at the trusted boundary, never accepting an arbitrary `RequestContext` from an external request.
- Do not let business modules arbitrarily bind tenant/subject values to bypass security-layer checks.
- Do not treat a `private` key as proof that no code in the JVM can ever access the data.

## 4. Bind Data After Authentication, Never Derive Authority from Headers

A common design flaw is reading `X-Tenant-ID` directly from an HTTP header and binding it as the tenant context. A client-sent header **does not prove** the user is authorized to access that tenant.

The proper flow should be:

1. Authenticate the identity from the session/token using the security framework.
2. Verify that the principal is allowed to operate in the tenant requested.
3. Obtain the tenant and subject reference from a trusted source (principal/authorization service).
4. Validate the correlation ID against format/length rules; if untrusted, generate an internal ID.
5. Build a minimal `RequestContext`.
6. Bind the context only around the processing that needs it.

Boundary example in the internal package `com.acme.context.internal`:

```java
package com.acme.context.internal;

import java.util.Objects;
import com.acme.context.api.RequestContext;

public final class AuthenticatedContextBoundary {
    private AuthenticatedContextBoundary() {}

    public static void runAs(
            VerifiedIdentity identity,
            String correlationId,
            Runnable action) {

        Objects.requireNonNull(identity, "identity");
        Objects.requireNonNull(action, "action");

        // VerifiedIdentity is created by a trusted authentication layer,
        // never constructed directly from arbitrary headers.
        RequestContext context = new RequestContext(
                identity.authorizedTenantId(),
                identity.subjectReference(),
                correlationId);

        RequestScope.runWith(context, action);
    }
}
```

`VerifiedIdentity` is an illustrative security-layer type; projects must substitute an actual authenticated and permission-checked principal. `runAs` should only be callable from the trusted boundary. If any module can invoke it with a self-constructed object, the name `runAs` provides no security guarantee.

**`ScopedValue` does not replace authorization.** On every resource access operation, the application must still verify that the user is permitted to perform that action on the specific tenant/resource. The context merely delivers verified data to downstream layers; it does not block cross-tenant queries on its own.

## 5. Choosing Minimal Data: Do Not Put Secrets into the Context

`ScopedValue` should contain only data **needed by methods inside the scope**. That same data can be read by any code with access to the key running inside the dynamic scope.

| Data | Should It Be Bound Directly? | Recommendation |
| --- | --- | --- |
| Verified Tenant ID | Yes, if multiple layers need the tenant | Verify at boundary, use minimal identifier |
| Subject reference / pseudonymous ID | Yes, when needed for audit/authorization | Limit readers, avoid exposing PII |
| Normalized Correlation ID | Usually appropriate | Do not use as authentication proof or metric label |
| Locale / time zone | Usually appropriate | Small, non-sensitive values |
| Full list of roles/permissions | Consider carefully | Bind only what is needed; verify freshness and source |
| Entire security principal | Usually avoid | Use a narrow view/interface containing only required data |
| HTTP request/session object | Avoid | Long/unpredictable lifecycle, retains excessive data and resources |
| Password, raw bearer token, refresh token | No | Never place credentials in ambient context |
| Private key, secret key, cryptographic key material | No | Use dedicated key-management/cryptographic APIs |
| JPA `EntityManager`, transaction/session object | Avoid | Use appropriate transaction/resource management |
| Large event payload or entire request body | No | Pass business data via an explicit, controlled contract |

### Why You Should Not Store Tokens or Secrets

- Any code granted key access can retrieve the value.
- The value may appear in heap dumps, debuggers, crash dumps, or diagnostic tools.
- `toString()`, exception logs, or debug statements can accidentally print objects containing the data.
- A lambda/task might retain a reference longer than the intended scope.
- `ScopedValue` **does not zeroize memory** when a scope ends.

If a task needs a credential, fetch it just-in-time from a secret manager or credential provider through a narrowly scoped API; never place raw secrets into a shared context simply to avoid passing parameters.

## 6. An Immutable Binding Does Not Mean the Referenced Object Is Immutable

`ScopedValue` provides a **binding that cannot be altered within the bound scope**. That does not automatically make the referenced object immutable:

```java
import java.util.ArrayList;
import java.util.List;

final class MutableContext {
    final List<String> roles = new ArrayList<>();
}
```

If a `MutableContext` is bound, code holding a reference can still call `roles.add(...)` inside the scope. Threads or tasks seeing that same object can observe mutated state or hit races if misused.

Prefer records with immutable components:

```java
import java.util.Set;

public record AccessContext(
        String tenantId,
        String subjectRef,
        Set<String> authorities) {

    public AccessContext {
        authorities = Set.copyOf(authorities);
    }
}
```

`Set.copyOf(...)` creates an unmodifiable snapshot of the input authority set. However, if element types are mutable, copying only the collection is a **shallow copy**; use immutable elements or create an appropriate deep snapshot.

Do not update roles/tenant/permissions mid-request by mutating the bound object. When authorization changes, create a new context at a new processing boundary or query permission state according to application policy.

## 7. Nested Scopes, Binding Restoration, and Exception Cleanup

A key safeguard of Scoped Values is that bindings are bounded by the dynamic scope. When a scope exits normally or via an exception, the prior binding is restored automatically.

```java
import java.lang.ScopedValue;

public class NestedScopeDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();

    private static void printTenant(String phase) {
        System.out.println(phase + ": " + TENANT.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "tenant-A").run(() -> {
            printTenant("outer");

            ScopedValue.where(TENANT, "tenant-B").run(() -> {
                printTenant("inner");
            });

            printTenant("outer-restored");
        });

        System.out.println("bound after scope: " + TENANT.isBound());
    }
}
```

Output:

```text
outer: tenant-A
inner: tenant-B
outer-restored: tenant-A
bound after scope: false
```

The example shows:

- In the outer scope, `TENANT.get()` returns `tenant-A`.
- The inner scope can rebind the **same key** to `tenant-B`.
- When the inner scope ends, the outer binding is restored.
- After the outer scope finishes, `isBound()` returns `false` on the current thread.

### Exceptions Do Not Leak Bindings to Subsequent Scopes

```java
private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

static void process(String id) {
    ScopedValue.where(REQUEST, id).run(() -> {
        if (id.equals("bad")) {
            throw new IllegalStateException("Processing error");
        }
        System.out.println(REQUEST.get());
    });
}

public static void main(String[] args) {
    try {
        process("bad");
    } catch (IllegalStateException expected) {
        System.out.println("Error caught");
    }
    System.out.println(REQUEST.isBound()); // false in outer scope
}
```

**Binding cleanup is not zeroization.** After the scope ends, the thread no longer holds an active binding for the key, yet the object may still be referenced by local variables, task queues, log events, caches, or the heap until collected by GC. Never store sensitive context in a long-lived collection and assume the dynamic scope erased it.

## 8. Accessor Control and Module-Level Isolation

In a multi-module application, avoid giving every module its own public key containing the same full context. Doing so creates multiple sources of truth, multiple binding paths, and ambiguity over which module owns authentication.

One possible layout:

| Component | Responsibility | Permissions |
| --- | --- | --- |
| `security-boundary` | Authenticates principal, checks tenant access | Allowed to create context and bind scopes |
| `context-api` | Exposes minimal context types and read accessors | Allowed to read exposed fields |
| `orders` | Uses tenant/subject needed for order processing | Cannot arbitrarily create tenant bindings |
| `inventory` | Checks warehouse access per tenant | Cannot read tokens or full principal |
| `notifications` | Uses correlation metadata needed for logs/audit | Does not receive credentials just to emit logs |

In JPMS, you can use:

```java
// module-info.java of the module providing the context API
module com.acme.context {
    exports com.acme.context.api;
}
```

The implementation keeps the key in an unexported package:

```text
com.acme.context
├── module-info.java
└── com/acme/context
    ├── api
    │   ├── RequestContext.java
    │   └── RequestContextAccess.java
    └── internal
        ├── RequestScope.java
        └── AuthenticatedContextBoundary.java
```

This is an **illustrative layout**; adjust packages and module descriptors to fit your project. If another module needs to invoke the binder, provide a dedicated boundary API and perform identity/authorization validation inside it; do not export the `internal` package merely for wiring convenience.

Example of a narrow read facade placed in the exported package:

```java
package com.acme.context.api;

import com.acme.context.internal.RequestScope;

public final class RequestContextAccess {
    private RequestContextAccess() {}

    public static String tenantId() {
        return RequestScope.current().tenantId();
    }

    public static String correlationId() {
        return RequestScope.current().correlationId();
    }
}
```

Other modules see only the two exposed read operations. They cannot obtain a key reference or call the package-private binder. Do not add accessors for subject/authorities if consuming modules do not need them.

Access modifiers and module exports reduce the attack surface at the source/module level. They **do not protect against code already permitted to run in the same process**, privileged agents, debuggers, heap dumps, or vulnerabilities in trusted code. For untrusted plugins, separate process/container/security-boundary isolation is required.

## 9. Do Not Turn Context into an Implicit Authorization Mechanism

Suppose a service reads the current tenant:

```java
public Order findOrder(String orderId) {
    RequestContext context = RequestScope.current();
    return repository.findByTenantAndId(
            context.tenantId(), orderId)
        .orElseThrow(OrderNotFoundException::new);
}
```

This keeps tenant filtering consistent, yet you must still verify that:

1. `context.tenantId()` was constructed from an authenticated identity, not an arbitrary header.
2. The principal is permitted to access that tenant under current policy.
3. The repository actually enforces the tenant predicate on all query paths; no "find by ID" method bypasses the tenant.
4. Background tasks, scheduled jobs, and message consumers do not automatically carry a user's request context.
5. Administrative/cross-tenant actions have separate policies, separate audits, and explicit permissions.

Never write:

```java
// SECURITY DESIGN FLAW:
if (RequestScope.current().tenantId() != null) {
    // Allow every operation simply because a context exists.
}
```

The presence of a context only proves a binding exists in scope; it does not prove the principal is authorized to perform the action. **Authentication, authorization, and context propagation are three distinct concerns.**

## 10. Scoped Values and Asynchronous Processing

`ScopedValue` is designed for data whose **lifetime is tied to an execution flow**. It is not an automatic data-transfer mechanism across every kind of async boundary.

| Boundary | Should Current Binding Automatically Appear? | Design Approach |
| --- | --- | --- |
| Synchronous method call within scope | Yes | Read via accessor/key |
| Nested scope on same thread | Yes, per active binding | When child scope ends, outer scope is restored |
| Child thread via a mechanism supporting context inheritance | Per semantics of thread-creation API and JDK version | Use only after verifying lifecycle/ownership |
| Thread pool executor with pre-existing workers | **Do not expect it** | Pass minimal context into task, rebind around handler |
| `CompletableFuture` callback running on another executor | Not by default | Pass explicit task context and establish scope in callback |
| Message broker or different process | No | Pass safe metadata in message/headers, re-verify at consumer |
| Replay after restart | No | Persist durable event/correlation ID in event/publication metadata |

Example for an executor: capture a **validated** context into the task payload, then open a new scope when the task executes:

```java
package com.acme.context.internal;

import java.util.concurrent.Executor;
import com.acme.context.api.RequestContext;

record NotificationTask(RequestContext context, String eventId) {}

final class NotificationDispatcher {
    private final Executor executor;

    NotificationDispatcher(Executor executor) {
        this.executor = executor;
    }

    void submit(NotificationTask task) {
        executor.execute(() ->
            RequestScope.runWith(task.context(), () -> {
                handle(task.eventId());
            })
        );
    }

    private void handle(String eventId) {
        RequestContext context = RequestScope.current();
        // Use only fields verified by the boundary.
        System.out.println(
                context.correlationId() + " -> " + eventId);
    }
}
```

This example assumes `NotificationDispatcher` resides in `com.acme.context.internal` and can therefore call package-private `RequestScope.runWith`. In a real project, only trusted adapters should be permitted to create scopes. `NotificationTask` should hold only required fields; do not package raw requests, access tokens, or full principals to send over a queue.

With frameworks offering dedicated context propagation (such as Micrometer Context Propagation), you must configure and test the exact executor being used. That mechanism does not replace durable metadata propagation across a message broker or restart.

### Structured Concurrency Is Not a Prerequisite for ScopedValue

Scoped Values are a finalized API in Java 25. **Structured Concurrency in JDK 25 is still preview**, so this lesson does not use that preview API as a mandatory foundation for production examples. When an application deliberately adopts preview features, it must enable/pin the toolchain and re-verify the API against the target JDK; basic `ScopedValue` design does not need preview features to bind and read within a synchronous scope.

## 11. Logging, Metrics, and Tracing Must Not Leak Context

A secure context can still leak at the observability layer if the application logs entire objects or attaches arbitrary IDs to metric tags.

| Channel | Should Record | Avoid Recording |
| --- | --- | --- |
| Structured logs | Module, action, outcome, validated correlation ID if permitted | Passwords, bearer tokens, full principals, raw requests |
| Trace attributes | Operation, module, event type; controlled lookup ID if policy allows | Secrets, access tokens, entire context objects |
| Metric tags | Module, event type, outcome with bounded value sets | User IDs, order IDs, tokens, high-cardinality correlation IDs |
| Error messages | Error category and sanitized info | Serialized full context or exceptions containing secrets |
| Audit records | Principal reference, tenant, action, decision, and timestamp per policy | Raw credentials and data unnecessary for auditing |

For example, instead of:

```java
logger.info("request context={}", RequestScope.current());
```

use an allowlist of fields:

```java
RequestContext context = RequestScope.current();
logger.info("request accepted: tenantRef={}, correlationId={}",
        context.tenantId(), context.correlationId());
```

Log these fields only when log policy permits and they are properly minimized/pseudonymized. A tenant ID can also be sensitive data or cause high cardinality in large systems. For metrics, prefer **tenant tier/region buckets** with small value sets rather than individual tenant IDs.

If using MDC to include the correlation ID in logs, insert only validated fields, set/clear them within the matching scope, and verify nothing leaks to the next thread-pool task. `ScopedValue` and MDC are separate mechanisms; a `ScopedValue` binding does not automatically update MDC.

## 12. Security Risks and Controls

| Risk | Example | Control |
| --- | --- | --- |
| Caller spoofs binding | Arbitrary code opens scope for tenant B and calls service | Hide key, keep binder at trusted boundary, check authorization |
| Overly broad accessor leaks data | Every module reads the full principal | Return minimal views/interfaces, restrict module/package visibility |
| Credentials retained too long | Binding raw JWT or private key in request context | Never bind secrets; retrieve from secret manager when needed |
| Mutable context | Module A edits authorities while Module B uses them | Immutable records, defensive copies, no post-bind mutation |
| Async data leak | Task closure retains full context or MDC | Pass minimal metadata, bind/cleanup in worker |
| Cross-tenant access | Trusting tenant ID from header | Authenticate principal, authorize tenant, apply tenant filter in repository |
| Log/trace leakage | Printing full context/exceptions/payloads | Field allowlists, redaction, access control, retention |
| Cardinality explosion | Attaching user/correlation IDs to metrics | Use bounded tags; keep detailed IDs in access-controlled logs/traces |
| Assuming scope erases secrets | Thinking `run` exit zeroizes memory | Never store secrets; manage lifecycle with dedicated crypto APIs |
| Same-JVM code reads data | Authorized plugin invokes accessors | Do not use `ScopedValue` as a sandbox; isolate processes if needed |

### Minimal Threat Boundary Model

```mermaid
flowchart TD
    U["Untrusted HTTP / Message input"] --> V["Validate format"]
    V --> A["Authenticate principal"]
    A --> Z["Authorize tenant/action"]
    Z --> C["Build minimal immutable context"]
    C --> S["Bind private ScopedValue key"]
    S --> M["Business modules read narrow accessor"]
    M --> R["Repository applies tenant constraint"]
    M --> L["Redacted logs / low-cardinality metrics"]
    U -.->|Never bind headers/tokens directly| S
```

If authentication or authorization fails, never open a scope carrying an identity or tenant as if the request were accepted. Emit rejection audits using a safe schema and never treat client-supplied correlation IDs as identity proof.

## 13. Testing Access Control and Context Lifecycle

A test that merely confirms `CURRENT.get()` returns the expected string is insufficient. You must verify **who may bind, who may read, what data is stored, and when the binding ends**.

| ID | Test Case | Expected Result |
| --- | --- | --- |
| S01 | Call accessor when unbound | Returns unbound state or throws defined exception; never fabricates a dummy context |
| S02 | Bind valid context | Code in scope reads only granted fields |
| S03 | Nested scope with same key | Inner scope value temporarily overrides; outer scope restores |
| S04 | Scope ends via exception | Binding restored; no value remains in outer scope |
| S05 | Caller sends spoofed tenant header | Cannot alter tenant derived from verified principal |
| S06 | Subject lacks rights on tenant | Authorization rejects even if context holds a tenant ID |
| S07 | Module without bind rights | Cannot access private/package-private key or binder directly |
| S08 | Context constructed from mutable input collection | Snapshot cannot be mutated via the original collection after binding |
| S09 | Thread pool handles two consecutive requests | Context from prior task does not leak to next task |
| S10 | Message/replay after restart | Durable metadata re-verified and rebound; does not rely on old scope |
| S11 | Log/trace/error output | No tokens, passwords, secrets, or full context outside allowlist |
| S12 | Metrics export | No subject/event/correlation IDs in high-cardinality tags |
| S13 | Authorized heap dump/debug review | No raw credentials stored inside context |
| S14 | Expired context or revoked permissions | New tasks re-evaluate policy; do not reuse stale permission snapshots indefinitely |

### Example Test for Nested Scopes and Cleanup

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class RequestScopeTest {
    @Test
    void nestedBindingRestoresOuterValue() {
        var outer = new RequestContext("tenant_A", "subject_1", "request_0001");
        var inner = new RequestContext("tenant_B", "subject_2", "request_0002");

        RequestScope.runWith(outer, () -> {
            assertEquals("tenant_A", RequestScope.current().tenantId());

            RequestScope.runWith(inner, () ->
                    assertEquals("tenant_B",
                            RequestScope.current().tenantId()));

            assertEquals("tenant_A", RequestScope.current().tenantId());
        });

        assertTrue(RequestScope.currentIfBound().isEmpty());
    }

    @Test
    void exceptionDoesNotLeakBinding() {
        var context = new RequestContext(
                "tenant_A", "subject_1", "request_0001");

        assertThrows(IllegalStateException.class, () ->
                RequestScope.runWith(context, () -> {
                    assertEquals(context, RequestScope.current());
                    throw new IllegalStateException("test");
                }));

        assertTrue(RequestScope.currentIfBound().isEmpty());
    }
}
```

The test uses `RequestScope` from Section 2, where the test package has access to `runWith`. If the binder is kept in a separate internal package, test through the **public trusted boundary** or place the test in the permitted package according to project conventions; never make a key public just to make testing easier.

## 14. Pre-Production Design Checklist

Before binding data into a Scoped Value, answer:

**Regarding the key and API**

- Where is the key created once? Does it genuinely need to be `static final`?
- Who holds references to the key? Can the key be hidden so only accessors are exposed?
- Is the bind API restricted to the trusted boundary, or can arbitrary modules set any context?
- Which modules are allowed to read each field? Can a narrower view be returned?

**Regarding the data**

- Is the value truly needed across the entire dynamic scope?
- Does it contain passwords, tokens, key material, full principals, request/session objects, or mutable objects?
- Can a pseudonymous subject reference replace PII?
- Might the data be logged, serialized, placed in trace/metric tags, or cached?
- When the scope ends, do any references still retain the object?

**Regarding authorization and asynchrony**

- Is the context built from an authenticated principal and an authorized tenant?
- Do repositories/services enforce permissions at execution time?
- Do task executors, callbacks, or message consumers receive explicit metadata and open a new scope?
- Do retries/replays carry durable event IDs / correlation IDs without retaining old trace contexts?
- Can authorization policies change between attempts, and are they re-checked when that happens?

**Regarding operations**

- Do logs use an allowlist of fields and clean up MDC?
- Do metric tags have bounded value sets?
- Are there tests for nested scopes, exception cleanup, tenant spoofing, and context leaks?
- Are heap dump, debugger, and incident access governed by access controls and retention limits?

If you cannot answer "who is permitted to bind this value and why?", do not expose the key in a public API yet.

## 15. Capstone Practice Exercise

### Scenario

A Java 25 application has modules `orders`, `inventory`, and `notifications`. Each HTTP request belongs to a tenant. Services need the tenant ID to filter orders, the subject reference for auditing, and the correlation ID to correlate logs. The development team is considering placing the JWT, full principal, and request object into a public `ScopedValue` for convenience across modules.

### Tasks

1. **Classify the data:** separate tenant ID, subject reference, correlation ID, JWT, refresh token, request object, and permissions into "may consider binding," "do not bind," or "retrieve only via a dedicated provider."
2. **Design the key:** create a `private static final ScopedValue<RequestContext>`, keep the key in an internal package, and expose read-only accessors.
3. **Design the boundary:** extract tenant/subject from the authenticated principal, verify the user has access to the tenant, validate the correlation ID, and construct an immutable record.
4. **Bind and read:** open the scope at the trusted boundary and read the context in `orders`/`inventory` services; ensure code cannot select a tenant directly from request headers.
5. **Test nested scopes:** bind tenant A, open a scope for tenant B, exit scope B, and prove tenant A is restored.
6. **Test errors:** throw an exception mid-processing and verify no binding remains in the outer scope.
7. **Test async:** dispatch a task through a thread pool, pass minimal context into the task, and rebind inside the worker; verify a subsequent task does not see the prior task's ID.
8. **Test retry/replay:** persist event ID / correlation ID in allowed metadata; after simulating a restart, re-authenticate the consumer and open a fresh scope.
9. **Observability review:** allowlist logging, low-cardinality metrics, traces free of tokens or full context objects.
10. **Write a threat model:** document trusted code, untrusted inputs, capability keys, authorization checks, data retention, and same-JVM access boundaries.

### Deliverable Template

| Deliverable | Required Evidence | Status |
| --- | --- | --- |
| Context schema | Immutable record, minimal fields, validation | Not started |
| Key/accessor design | Private key, restricted binder, narrow accessors | Not started |
| Authentication boundary | Tenant/subject from trusted, authorized principal | Not started |
| Lifecycle tests | Nested scope, exception cleanup, unbound access | Not started |
| Async/replay tests | Explicit context passing, new scope, durable event ID | Not started |
| Security review | No extra credentials/PII, no full-context logging | Not started |
| Metrics/log review | No dynamic IDs in tags, MDC cleaned up | Not started |
| Threat model | Who binds/reads, which permissions, what boundaries | Not started |

**Completion criteria:** the learner can explain why a key is a capability, demonstrate that only the trusted boundary can establish bindings, prove each module receives only the data it needs, and enforce tenant authorization where resources are accessed. After a scope finishes or throws an exception, bindings must be restored; across executors or restarts, context must be passed via minimal metadata and bound in a new scope. No tokens or secrets appear in shared context, logs, traces, or metric tags.

## References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): official API status in Java 25, goals, and dynamic binding scope.
- [Java SE 25 API — ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `get`, `isBound`, and `Carrier`.
- [Java 25 Language and API Documentation](https://docs.oracle.com/en/java/javase/25/docs/api/): cross-checking APIs for the target JDK.
- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261): module encapsulation and source/API access boundaries.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data not to log, content controls, and log protection.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lifecycle management, access control, and secret storage.

**Conclusion:** Scoped Values allow passing data within a bounded execution scope, but security depends on **who holds the key, the bind/read APIs, the context's source, and what data is stored**. Keep keys private, expose minimal accessors, construct contexts from authenticated identities, prefer immutable values, and avoid unnecessary credentials or PII. When a scope ends, the binding is restored but memory is not zeroized; across executors or restarts, pass only required metadata and open a new scope. This design preserves the convenience of Java 25 without turning `ScopedValue` into a secret-sharing channel or an implicit authorization mechanism.
