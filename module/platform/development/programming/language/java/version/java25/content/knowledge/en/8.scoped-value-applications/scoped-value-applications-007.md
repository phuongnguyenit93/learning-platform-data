# Migrating Suitable Read-Only Context from ThreadLocal to ScopedValue

## 1. Objective: Migrate the Right Contexts, Never Replace ThreadLocal Mechanically

In Java applications, many processing layers need to read shared metadata for the current execution: request ID, verified tenant, locale, correlation metadata, or verified principal. Passing these values through every parameter of every method can make API signatures verbose and repetitive.

A longstanding approach is **`ThreadLocal`**: set the value at the start of a request, let downstream methods read via the same key, and call `remove()` when finished. That pattern remains supported in Java and still has valid use cases. However, for data that only needs **one-way propagation, read-only within a bounded scope**, Java 25 provides **`ScopedValue`** as a clearer lifecycle model.

The lesson **Migrating Suitable Read-Only Context from ThreadLocal to ScopedValue** belongs to the **ScopedValue Applications** chapter of module **JAVA_VERSION_JAVA25**. It focuses on classifying use cases, migrating boundaries, updating reads, handling nested scopes, and inspecting asynchronous boundaries.

### After This Lesson, Learners Will Be Able To

1. Distinguish which `ThreadLocal`s carry read-only context versus which genuinely hold mutable per-thread state.
2. Replace `set()/try/finally/remove()` pairs with `ScopedValue.where(...).run(...)` or `call(...)`.
3. Design a key with appropriate access visibility and an immutable context object.
4. Handle nested contexts without losing the outer scope's value.
5. Distinguish `ThreadLocal.get()` default behavior from `ScopedValue.get()` when unbound.
6. Pass context across executors explicitly and understand `StructuredTaskScope` inheritance limits in Java 25.
7. Avoid accidentally replacing framework-managed `ThreadLocal`s such as MDC, security context, or transaction context.
8. Write tests proving bindings are restored, context does not leak, and mutable state is not shared without synchronization.

> **Version Scope:** `ScopedValue` is an official API in Java 25 per **JEP 506**. Core examples in this lesson use JDK 25 without `--enable-preview`. **Structured Concurrency** remains preview in JDK 25; that section only explains the relationship and does not require preview APIs to complete the lesson.

## 2. Classifying ThreadLocal Usages Before Migration

Not every `ThreadLocal` should be replaced with `ScopedValue`. Begin by locating declarations like:

~~~java
private static final ThreadLocal<?> CURRENT = new ThreadLocal<>();
~~~

Then trace three things: where it is written, where it is read, and where it is cleared. Never just rename the API while keeping the old design intact.

| Current Usage Pattern | Example | Recommended Action |
| --- | --- | --- |
| Context set once at boundary, read-only across layers | Request ID, locale, immutable request metadata | **Strong candidate for `ScopedValue`** |
| Context intentionally overridden in a nested scope | Locale override for a sub-task | `ScopedValue` with nested binding |
| Mutable per-thread state | Thread-scoped formatter/cache/accumulator | Keep `ThreadLocal` or redesign ownership |
| Value mutated repeatedly by callees | Mutable workflow state | Pass parameters/results or use an explicit state owner |
| Framework-managed state | Logging MDC, security context, transaction context | Use framework integration mechanisms; do not swap internals arbitrarily |
| Context crossing HTTP/message broker | Trace context, cross-service correlation metadata | Use framework/protocol propagation standards |
| Value bound to a long-lived thread | Per-thread cache or legacy library requiring `ThreadLocal` | Evaluate keeping it with strict lifecycle and cleanup |

### 2.1. Signs a ThreadLocal Is a Good Migration Candidate

A use case is typically suitable if all of the following hold:

- There is an easily identified **single setup point**, such as a request filter or command handler.
- Downstream methods primarily call `get()` to read.
- Arbitrary helpers do not need to mutate the value freely.
- Access lifetime can be bounded by a specific execution block.
- The bound object is immutable or shared under explicit synchronization rules.
- When the work finishes, the context should expire naturally.

If existing code calls `set()` across multiple layers, mutates values continuously, or relies on a mutable per-thread cache, redesign before migrating.

## 3. Where Do ThreadLocal and ScopedValue Differ?

### 3.1. The Familiar ThreadLocal Pattern

~~~java
public final class LegacyRequestContext {

    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    private LegacyRequestContext() {
    }

    public static void runWith(String requestId, Runnable action) {
        REQUEST_ID.set(requestId);
        try {
            action.run();
        } finally {
            REQUEST_ID.remove();
        }
    }

    public static String current() {
        String value = REQUEST_ID.get();
        if (value == null) {
            throw new IllegalStateException("No request context");
        }
        return value;
    }
}
~~~

This pattern works, yet its lifecycle depends on every exit path executing cleanup. Forgetting `remove()` in a thread pool can leave a worker holding data from a previous request.

Another point: if `runWith()` is nested, an inner `remove()` clears the outer value as well. Supporting nested scopes cleanly requires the `ThreadLocal` wrapper to save and restore the prior value manually.

### 3.2. The Equivalent ScopedValue Pattern

~~~java
public final class RequestContextScope {

    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    private RequestContextScope() {
    }

    public static void runWith(String requestId, Runnable action) {
        ScopedValue.where(REQUEST_ID, requestId).run(action);
    }

    public static String current() {
        return REQUEST_ID.orElseThrow(
            () -> new IllegalStateException("No request context"));
    }
}
~~~

Boundary usage:

~~~java
RequestContextScope.runWith("req-2025-001", () -> {
    orderService.submit();
});
~~~

In a downstream service:

~~~java
public void submit() {
    String requestId = RequestContextScope.current();
    auditService.record("submit-order", requestId);
}
~~~

Key differences:

- `ThreadLocal.set()` mutates the thread's current slot and can be invoked anywhere holding a reference to the key.
- `ScopedValue.where(key, value).run(action)` creates a **scoped binding**, active only while `action` runs.
- When `action` returns normally or throws an exception, the binding is restored to its previous state.
- There is no `ScopedValue.set()` or `remove()` equivalent; the call structure defines the binding's lifetime.
- `ScopedValue` fits **one-way transmission**: caller binds, callee reads.

### 3.3. Comparison Table

| Criterion | ThreadLocal | ScopedValue |
| --- | --- | --- |
| How it is set | `set(value)` | `where(key, value).run/call(action)` |
| How it is read | `get()` | `get()` |
| Replacing binding in same scope | Can call `set()` again | No; use nested `where` to rebind |
| Ending context | `remove()` / manual management | Auto-restored when action ends |
| Default when unset | `null` or `initialValue()` | `get()` throws `NoSuchElementException` |
| Nested scopes | Must manually save/restore prior value | Built-in nested rebinding |
| Mutable data | Possible, but ownership must be managed | Not forbidden, but not auto-thread-safe; prefer immutable |
| Sharing with `StructuredTaskScope` | Not `ThreadLocal`'s default context model | Bindings captured and inherited per structured scope |
| Sharing with arbitrary executors | Not automatic without dedicated mechanism | Not automatic |
| Typical goal | Per-thread state | One-way context in a dynamic scope |

**`ThreadLocal` is not deprecated or obsolete.** It remains necessary for certain libraries and mutable per-thread use cases. Migration decisions should be driven by data semantics and lifecycle, not merely by which API is newer.

## 4. Moving from set/remove to where/run

Suppose an operation returns no value.

**Before migration:**

~~~java
private static final ThreadLocal<RequestInfo> CURRENT =
    new ThreadLocal<>();

void handle(RequestInfo requestInfo) {
    CURRENT.set(requestInfo);
    try {
        controller.handle();
    } finally {
        CURRENT.remove();
    }
}
~~~

**After migration:**

~~~java
private static final ScopedValue<RequestInfo> CURRENT =
    ScopedValue.newInstance();

void handle(RequestInfo requestInfo) {
    ScopedValue.where(CURRENT, requestInfo).run(
        () -> controller.handle());
}
~~~

Downstream methods continue reading via `CURRENT.get()`:

~~~java
void audit() {
    RequestInfo info = CURRENT.get();
    System.out.println(info.requestId());
}
~~~

Crucial point: the binding is active **only during the lambda execution and synchronous calls made from it**. Never read the value inside the lambda, stash the reference in a static field, or use it after the scope closes while expecting the binding to remain valid.

### 4.1. When Returning a Result, Use call()

`run()` fits `Runnable`. When a return value is needed, use `call()`:

~~~java
private static final ScopedValue<String> TENANT =
    ScopedValue.newInstance();

String result = ScopedValue.where(TENANT, "tenant-a")
    .call(() -> reportService.generate());
~~~

In methods with checked exceptions, declare them per the caller's exception signature or handle them at the boundary. Never swallow every exception into a default return value just to avoid a `throws` clause.

## 5. Building One Context Object Instead of Many Scattered ThreadLocals

Legacy codebases often contain:

~~~java
static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();
static final ThreadLocal<String> TENANT_ID = new ThreadLocal<>();
static final ThreadLocal<Locale> LOCALE = new ThreadLocal<>();
static final ThreadLocal<String> ACTOR_ID = new ThreadLocal<>();
~~~

Mechanically converting these into four separate `ScopedValue`s creates excessive bindings and makes reasoning about the complete context harder. Java 25 documentation likewise recommends grouping multiple values into a single record when they travel together.

### 5.1. Creating an Immutable Record

~~~java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public record RequestContext(
        String requestId,
        String tenantId,
        String actorId,
        Locale locale,
        Set<String> authorities,
        Map<String, String> attributes) {

    public RequestContext {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(actorId, "actorId");
        Objects.requireNonNull(locale, "locale");
        authorities = Set.copyOf(
            Objects.requireNonNull(authorities, "authorities"));
        attributes = Map.copyOf(
            Objects.requireNonNull(attributes, "attributes"));
    }
}
~~~

Records have `final` component fields, while `Set.copyOf` and `Map.copyOf` produce collections that cannot be mutated through collection APIs. Here, elements are immutable `String`s, giving the context a safer read-only structure.

**Note:** a record does not guarantee deep immutability if components hold mutable objects. If `Map<String, UserProfile>` holds mutable `UserProfile` instances, the map itself cannot be modified yet profile objects still can.

### 5.2. One Key for the Entire Request Context

~~~java
import java.util.Objects;

public final class RequestContexts {

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    private RequestContexts() {
    }

    public static void runWith(
            RequestContext context,
            Runnable action) {

        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");

        ScopedValue.where(CURRENT, context).run(action);
    }

    public static RequestContext current() {
        return CURRENT.orElseThrow(
            () -> new IllegalStateException(
                "RequestContext is not bound"));
    }

    public static boolean isBound() {
        return CURRENT.isBound();
    }
}
~~~

Keeping the key `private static final` restricts which code can bind or rebind directly. Other callers can read only via `current()`. This uses `ScopedValue` as a **capability key**: code wanting access to the value must hold access to the key itself or the provided facade.

### 5.3. Using It at the Request Boundary

Example of a controller/application entry point with verified request information:

~~~java
RequestContext context = new RequestContext(
    requestId,
    authenticatedTenant.id(),
    authenticatedPrincipal.id(),
    locale,
    authenticatedPrincipal.authorities(),
    Map.of("channel", "web"));

RequestContexts.runWith(context, () -> {
    orderApplicationService.submit(command);
});
~~~

`requestId` can come from correlation middleware; `tenantId` and `actorId` must come from an **authenticated/authorized principal**. Never use arbitrary client headers directly to establish identity or permissions.

### 5.4. Reading Across Layers

~~~java
public final class OrderAuditService {

    public void record(String operation) {
        RequestContext context = RequestContexts.current();

        System.out.printf(
            "request=%s tenant=%s actor=%s operation=%s%n",
            context.requestId(),
            context.tenantId(),
            context.actorId(),
            operation);
    }
}
~~~

Methods avoid adding three extra context parameters when these fields truly represent cross-cutting metadata. However, business inputs driving computation—such as account ID, order ID, or quantity—should still be passed explicitly through the API.

## 6. Handling Nested Request Contexts

Some valid use cases need a child context: running a sub-task under a different locale, attaching a child correlation ID to a sub-operation, or switching to a tenant scope validated under explicit rules.

`ScopedValue` supports **nested rebinding**:

~~~java
private static final ScopedValue<String> OPERATION =
    ScopedValue.newInstance();

ScopedValue.where(OPERATION, "request").run(() -> {
    System.out.println(OPERATION.get()); // request

    ScopedValue.where(OPERATION, "audit").run(() -> {
        System.out.println(OPERATION.get()); // audit
    });

    System.out.println(OPERATION.get()); // request
});
~~~

When the child scope completes, the outer binding is restored automatically.

### 6.1. Comparing with Nested ThreadLocal

If using `ThreadLocal` and simply calling `remove()` after each invocation, the inner scope wipes out the outer value. To handle nested scopes correctly, you must save the previous value:

~~~java
static void runWithThreadLocal(
        ThreadLocal<String> key,
        String value,
        Runnable action) {

    String previous = key.get();
    key.set(value);

    try {
        action.run();
    } finally {
        if (previous == null) {
            key.remove();
        } else {
            key.set(previous);
        }
    }
}
~~~

This snippet assumes `null` means "unbound." If the system permits `null` values or uses `ThreadLocal.withInitial`, a more accurate way to distinguish initial state from prior values is required.

With `ScopedValue`, you do not write any save/restore boilerplate; nested `where` blocks express the override region cleanly.

### 6.2. Never Use Nested Binding to Bypass Security

A nested context can technically bind a different actor or tenant, yet **that does not prove the caller is allowed to act under that identity**. Only bind principals verified by the security layer, and route any identity/authorization switches through audited impersonation/delegation workflows.

## 7. Handling Missing Context

One migration pitfall is the value returned when unbound.

### ThreadLocal

~~~java
private static final ThreadLocal<String> USER =
    new ThreadLocal<>();

String user = USER.get(); // null if not set
~~~

If using `ThreadLocal.withInitial(...)`, `get()` invokes the initializer and returns a default value.

### ScopedValue

~~~java
private static final ScopedValue<String> USER =
    ScopedValue.newInstance();

String user = USER.get(); // NoSuchElementException if unbound
~~~

The Java 25 API provides explicit read options:

~~~java
String optionalUser = USER.orElse("anonymous");

String requiredUser = USER.orElseThrow(
    () -> new IllegalStateException("User context is required"));
~~~

Or check first:

~~~java
if (USER.isBound()) {
    process(USER.get());
}
~~~

### Choosing a Policy

| Scenario | Usage |
| --- | --- |
| Mandatory request context | `orElseThrow(...)` or `get()`, letting missing-context errors surface loudly |
| Optional metadata | `orElse(defaultValue)` |
| Run logic only when bound | `isBound()` |
| Previously used `withInitial` | Initialize context at the boundary or use `orElse(...)` only if the default is genuinely safe |

Never mechanically turn `ThreadLocal.withInitial(() -> ADMIN)` into `ScopedValue.orElse(ADMIN)`. Privileged defaults are security vulnerabilities. For principals and tenants, missing context should usually **fail closed**.

### Null Values

`ScopedValue.where(key, value)` permits binding `null`; `isBound()` then returns `true` while `get()` returns `null`. Business contexts should avoid `null`, however, because it blurs "bound with no data" and "boundary never established." Prefer non-null objects, `Optional`, or explicit domain states.

## 8. Passing Data into Scope Without Leaking Mutable References

`ScopedValue` fixes the binding, not the object's mutability. When migrating a context from `ThreadLocal` to `ScopedValue`, check whether the bound **referent** genuinely fits a read-only model.

### 8.1. Risk with Mutable Collections

~~~java
var roles = new java.util.ArrayList<String>();
roles.add("reader");

var context = new LegacyContext("req-1", roles);

ScopedValue.where(CONTEXT, context).run(() -> {
    CONTEXT.get().roles().add("admin");
});
~~~

If `LegacyContext.roles()` returns the underlying `ArrayList` directly, the callee mutated the context despite having no API to change the binding. Anyone holding the same reference sees the mutation.

### 8.2. Defensive Copying at the Boundary

~~~java
import java.util.List;
import java.util.Objects;

public record AccessContext(
        String requestId,
        List<String> roles) {

    public AccessContext {
        Objects.requireNonNull(requestId);
        roles = List.copyOf(Objects.requireNonNull(roles));
    }
}
~~~

This copy prevents callers from adding/removing elements through the original list after creating the context, and prevents downstream code from mutating the returned list structure. If elements themselves are mutable objects, ensure they are immutable or copied according to policy.

### 8.3. Rules for Shared Contexts

- Prefer `String`, primitive wrappers, `enum`, `UUID`, `Locale`, and immutable records.
- For `List`/`Set`/`Map`, create snapshots with `copyOf` whenever the boundary needs structural isolation.
- Never bind a mutable request bag and let layers call `put()` arbitrarily.
- Never share a mutable referent across workers without clear synchronization/ownership.
- Never treat `ScopedValue` as a transaction or rollback mechanism.

## 9. Context Propagation Across Async Boundaries

Migrations often break when an application moves from synchronous execution to executors, callbacks, or virtual threads.

### 9.1. Bindings Are Per-Thread

Per the Java 25 API, `ScopedValue` bindings belong to the current thread. Another thread does not automatically inherit bindings merely because it was spawned while a parent was in scope.

Illustrative example with an executor:

~~~java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    ScopedValue.where(REQUEST_ID, "req-async-1").run(() -> {
        Future<Boolean> result = executor.submit(
            REQUEST_ID::isBound);

        try {
            System.out.println(result.get()); // false
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    });
} finally {
    executor.shutdown();
}
~~~

The executor worker executes tasks independently; it does not inherit bindings from the caller. Never assume `Thread.ofVirtual().start(...)`, framework callbacks, or `CompletableFuture.supplyAsync(...)` automatically carry scoped bindings.

### 9.2. Simple Approach: Pass a Snapshot and Rebind in the Worker

~~~java
RequestContext snapshot = RequestContexts.current();

Future<Receipt> future = executor.submit(() ->
    ScopedValue.where(CURRENT, snapshot).call(
        () -> shippingService.createReceipt()));
~~~

In production code, if the key is `private` inside `RequestContexts`, provide a facade method such as `RequestContexts.callWith(snapshot, action)` so workers bind the proper key without exposing direct access.

Facade example:

~~~java
public static <T> T callWith(
        RequestContext context,
        ScopedValue.CallableOp<? extends T, ? extends RuntimeException> action) {

    return ScopedValue.where(CURRENT, context).call(action);
}
~~~

This facade illustrates a return type and unchecked exceptions; if the action throws checked exceptions, declare the corresponding generic exception parameter matching JDK 25's `ScopedValue.CallableOp`/`Carrier.call` signature, or handle exceptions at the boundary. Never swallow errors just to keep a signature simple.

### 9.3. StructuredTaskScope in Java 25

`ScopedValue` supports inheritance in **structured cases**. When using `StructuredTaskScope`, active bindings are captured at task-scope creation and inherited by subtasks forked inside that scope. This lets child tasks read the same context without threading parameters through every layer.

However, in **JDK 25, Structured Concurrency remains preview** (JEP 505). If a project opts into it, it must explicitly enable preview at compile/runtime and accept a preview API for its deployment target. This lesson does not mandate it for production migration; the snapshot + worker rebind pattern works entirely with finalized APIs.

### 9.4. Do Not Unconditionally Propagate Entire Sensitive Contexts

Before sending a snapshot to a worker, ask:

- Does the task need the entire context or only the request ID?
- Will the principal remain valid for the duration of the task?
- Can the task outlive the original request?
- Should trace context be propagated through tracing APIs rather than carrying a manual trace ID?
- Which fields must be stripped or redacted?
- Could a retry reuse stale context after permissions have changed?

Context propagation is a **data-scope and access-control decision**, not just an object copy.

## 10. Do Not Arbitrarily Replace Framework-Managed ThreadLocals

Spring Boot and other frameworks may internally rely on `ThreadLocal` to manage:

- MDC/logging context;
- transaction synchronization;
- security context;
- tracing context and baggage;
- locale or request attributes;
- framework callback/interceptor lifecycles.

Do not swap these internal `ThreadLocal`s for `ScopedValue` solely for codebase uniformity. Frameworks may provide dedicated propagation and cleanup APIs, or still rely on `ThreadLocal` in your current version.

### 10.1. Logging MDC

Many logging backends implement MDC using thread-bound storage. You can hold the request ID in an immutable `RequestContext` and feed the field into structured logs or an MDC adapter aligned with the framework lifecycle.

Never assume:

~~~java
ScopedValue.where(REQUEST_ID, id).run(() -> {
    logger.info("processing");
});
~~~

will automatically populate `%X{requestId}` in every logger. `ScopedValue` does not auto-sync with MDC.

### 10.2. Spring Security

Do not replace `SecurityContextHolder` with `ScopedValue` in Spring Security applications. Use the framework's supported security context propagation mechanisms and ensure authorization checks run against the authenticated principal.

If you want to expose a read-only projection of the principal to business code, construct an immutable context after the security layer verifies identity. That projection is not an authority replacing the framework.

### 10.3. Transactions and Tracing

Transaction contexts must follow the transaction manager; trace contexts must follow Micrometer/OpenTelemetry propagation. `ScopedValue` can carry supplemental metadata down a call tree, but it neither initiates transactions, exports spans, nor injects HTTP headers.

## 11. Organizing a Safe Step-by-Step Migration

Suppose an application has a `ThreadLocal<RequestContext>` set in a request filter and read by service/audit layers.

~~~mermaid
flowchart TD
    A[Inventory ThreadLocals and call sites] --> B{Read-only context within scope?}
    B -- No --> C[Keep ThreadLocal or redesign state]
    B -- Yes --> D[Design immutable RequestContext]
    D --> E[Create ScopedValue key and facade]
    E --> F[Replace boundary set/remove with where/run]
    F --> G[Update downstream reads and nested scopes]
    G --> H[Verify async and framework integrations]
    H --> I[Unit + integration + concurrency tests]
    I --> J[Build, canary deploy, and observe]
    J --> K[Remove legacy ThreadLocal once no consumers remain]
~~~

### Step 1 — Inventory Every Usage of the Key

Locate:

- `ThreadLocal` and `withInitial` declarations.
- All `set()`, `get()`, and `remove()` calls.
- Which methods are called synchronously versus via callbacks/async.
- Places storing references beyond the request.
- Tests or libraries directly referencing the key.

Finding only one `set` and one `remove` does not guarantee every case is safe; inspect the full call graph and exception paths.

### Step 2 — Classify Each Value

Separate data into:

- **Read-only context:** request ID, locale, immutable principal snapshot.
- **Mutable per-thread state:** caches or accumulators.
- **Framework-managed state:** MDC, transactions, security, tracing.
- **Cross-process metadata:** requires protocol serialization/propagation.

Only the first category is a direct migration candidate.

### Step 3 — Create an Immutable Snapshot

Use a record whose constructor checks for nulls and defensively copies collections. Never put mutable request objects, Hibernate-managed entities, or connections into the context just for convenience.

### Step 4 — Place the Binding at the Boundary

A request boundary binds once, wrapping the processing block that needs the context. In a Servlet Filter or web framework, place the boundary at the matching lifecycle callback and ensure synchronous work runs inside the lambda.

Never wrap too small a block if actual callbacks execute after the lambda returns.

### Step 5 — Migrate Downstream Access

Replace `THREAD_LOCAL.get()` with a facade such as `RequestContexts.current()`. Avoid letting every package touch the key directly; encapsulation controls who can read and bind.

### Step 6 — Define Nested Behavior

If legacy code overwrote context for child operations, convert that to targeted nested bindings. Test that exiting the child scope restores the outer context.

### Step 7 — Define Async Behavior

For executors/queues lacking structured inheritance, capture a snapshot where permitted and rebind in the worker. Never pass a mutable context object and share it across workers.

### Step 8 — Test and Roll Out

Run tests for missing context, nested scopes, exceptions, concurrent requests, async workers, retries, and framework integrations. Deploy a canary, monitor for "context not bound" errors, and remove the old `ThreadLocal` only after no consumers remain.

## 12. Complete Example for a Command Handler

Below is a standalone Java 25 example requiring no preview APIs.

~~~java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public class ScopedCommandDemo {

    record CommandContext(
            String requestId,
            String tenantId,
            Locale locale,
            Map<String, String> metadata) {

        CommandContext {
            Objects.requireNonNull(requestId);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(locale);
            metadata = Map.copyOf(metadata);
        }
    }

    private static final ScopedValue<CommandContext> CURRENT =
        ScopedValue.newInstance();

    static void audit(String action) {
        CommandContext context = CURRENT.orElseThrow(
            () -> new IllegalStateException("Command context missing"));

        System.out.printf(
            "request=%s tenant=%s locale=%s action=%s%n",
            context.requestId(),
            context.tenantId(),
            context.locale(),
            action);
    }

    static void execute(CommandContext context, Runnable command) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(command);

        ScopedValue.where(CURRENT, context).run(command);
    }

    public static void main(String[] args) {
        var context = new CommandContext(
            "req-25-001",
            "tenant-vn",
            Locale.forLanguageTag("vi-VN"),
            Map.of("source", "cli"));

        execute(context, () -> {
            audit("validate");
            audit("persist");
        });

        System.out.println("Bound after execute: " + CURRENT.isBound());
    }
}
~~~

Compile and run:

~~~bash
javac --release 25 -encoding UTF-8 ScopedCommandDemo.java
java ScopedCommandDemo
~~~

Output:

~~~text
request=req-25-001 tenant=tenant-vn locale=vi_VN action=validate
request=req-25-001 tenant=tenant-vn locale=vi_VN action=persist
Bound after execute: false
~~~

Design highlights:

- Context is constructed at the boundary, not inside individual services.
- Metadata uses a `Map` snapshot, preventing downstream structural mutation.
- `audit()` reads the context but has no API to alter the binding.
- After `execute()`, the binding is no longer active.
- Business commands remain passed explicitly; `ScopedValue` carries only cross-cutting metadata.

## 13. Writing Tests for Migration Behavior

The following tests use JUnit Jupiter. Each test verifies a specific contract without relying on test execution order or thread IDs.

### 13.1. No Binding Outside the Boundary

~~~java
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RequestScopeTests {

    private static final ScopedValue<String> REQUEST =
        ScopedValue.newInstance();

    @Test
    void getFailsWhenNoContextIsBound() {
        assertFalse(REQUEST.isBound());
        assertThrows(
            NoSuchElementException.class,
            REQUEST::get);
    }
}
~~~

### 13.2. Binding Ends on Success and Exception

~~~java
@Test
void bindingIsRestoredAfterNormalCompletion() {
    assertFalse(REQUEST.isBound());

    ScopedValue.where(REQUEST, "req-1").run(() ->
        assertEquals("req-1", REQUEST.get()));

    assertFalse(REQUEST.isBound());
}

@Test
void bindingIsRestoredAfterException() {
    assertThrows(IllegalStateException.class, () ->
        ScopedValue.where(REQUEST, "req-error").run(() -> {
            assertEquals("req-error", REQUEST.get());
            throw new IllegalStateException("expected");
        }));

    assertFalse(REQUEST.isBound());
}
~~~

These two test methods belong to the same class declaring `REQUEST` in Section 13.1. Exceptions do not leave bindings active outside the scope.

### 13.3. Nested Scope Restores Outer Context

~~~java
@Test
void nestedBindingRestoresOuterValue() {
    ScopedValue.where(REQUEST, "outer").run(() -> {
        assertEquals("outer", REQUEST.get());

        ScopedValue.where(REQUEST, "inner").run(() ->
            assertEquals("inner", REQUEST.get()));

        assertEquals("outer", REQUEST.get());
    });

    assertFalse(REQUEST.isBound());
}
~~~

This test is crucial when the legacy `ThreadLocal` used a helper that saved the previous value. Verify that the new nested behavior matches business intent.

### 13.4. Two Threads Have Independent Bindings

~~~java
@Test
void bindingsArePerThread() throws Exception {
    var executor = java.util.concurrent.Executors
        .newFixedThreadPool(2);

    try {
        var first = executor.submit(() ->
            ScopedValue.where(REQUEST, "A").call(REQUEST::get));

        var second = executor.submit(() ->
            ScopedValue.where(REQUEST, "B").call(REQUEST::get));

        assertEquals("A", first.get());
        assertEquals("B", second.get());
    } finally {
        executor.shutdown();
    }
}
~~~

Each worker binds a value on its own thread. This test **does not** test inheritance from a parent thread; it tests independent bindings when tasks explicitly establish scopes.

### 13.5. Executor Does Not Automatically Receive Caller's Binding

~~~java
@Test
void executorTaskDoesNotImplicitlyInheritBinding() throws Exception {
    var executor = java.util.concurrent.Executors
        .newSingleThreadExecutor();

    try {
        ScopedValue.where(REQUEST, "caller").run(() -> {
            var result = executor.submit(REQUEST::isBound);

            try {
                assertFalse(result.get());
            } catch (Exception e) {
                throw new RuntimeException(e);
            }
        });
    } finally {
        executor.shutdown();
    }
}
~~~

This test guards the migration against assuming every async task sees the caller's context. If the design requires context in the worker, pass a snapshot, rebind explicitly, and write a corresponding test.

### 13.6. Verifying Snapshot Is Unaffected by Caller Mutations After Binding

~~~java
record TestContext(String requestId, java.util.List<String> roles) {
    TestContext {
        roles = java.util.List.copyOf(roles);
    }
}

private static final ScopedValue<TestContext> CONTEXT =
    ScopedValue.newInstance();

@Test
void snapshotDoesNotTrackMutationsToInputList() {
    var input = new java.util.ArrayList<String>();
    input.add("reader");

    var context = new TestContext("req-1", input);
    input.add("admin");

    ScopedValue.where(CONTEXT, context).run(() ->
        assertEquals(
            java.util.List.of("reader"),
            CONTEXT.get().roles()));
}
~~~

This test verifies **defensive copying in the context**, not an automatic copy feature of `ScopedValue`.

## 14. Checks Before Removing ThreadLocal

| Question | Required Evidence |
| --- | --- |
| Are any callers still invoking `ThreadLocal.set()`? | Search entire source and tests; review call sites |
| Were there exit paths previously missing `remove()`? | Exception and cancellation tests |
| Is nested context behavior accurate? | Outer → inner → outer tests |
| Does context hold mutable collections/entities? | Review type graph and defensive copies |
| Do async workers need context? | Explicit snapshot + bind tests |
| Does the framework still depend on the old `ThreadLocal`? | Integration tests against real framework/version |
| Is missing context handled safely? | Tests for `get()`/`orElseThrow` and fail-closed security |
| Is any sensitive data logged or exported? | Structured log/trace review and redaction |
| Does code outside the owning module use the key directly? | Encapsulation/access review |
| Does `ThreadLocal` still serve a valid mutable per-thread case? | Retain with documented justification, lifecycle, and cleanup |

Never delete the `ThreadLocal` before all consumers have migrated or been confirmed inactive. If an external library requires a `ThreadLocal`, keep a narrow adapter at the integration boundary rather than maintaining two independent context sources across the whole application.

## 15. Cases Where ThreadLocal Should Be Kept

**Keep `ThreadLocal`** when a use case genuinely requires a mutable value or per-thread cache, such as:

- An existing library requires `ThreadLocal` for thread-scoped state and offers no alternative API.
- An intentional per-thread cache with bounded size and explicit lifecycle.
- A mutable formatter or adapter owned solely by a single thread and never shared externally.
- Framework-managed internal `ThreadLocal`s with dedicated propagation/cleanup contracts.

However, with thread pools or virtual threads, revisit the cost and lifecycle of per-thread state. Avoid allocating large `ThreadLocal` caches on every virtual thread without measuring actual memory and behavior.

**Migrate to `ScopedValue`** when the use case is strictly a caller binding an immutable context, downstream layers reading it, and a well-defined execution scope. This is a semantic match, not a blanket mandate to replace every `ThreadLocal` in the codebase.

## 16. Common Migration Mistakes

### 16.1. Swapping ThreadLocal for ScopedValue While Looking for set/remove

`ScopedValue` has no setter or `remove`. Move setup to `where(...).run(...)` or `call(...)`, and let control flow terminate the scope.

### 16.2. Calling get() Outside Scope

Legacy `ThreadLocal` might return `null` or an `initialValue` default; `ScopedValue.get()` throws `NoSuchElementException` when unbound. Use `orElse`/`orElseThrow` per domain policy.

### 16.3. Using Many Separate ScopedValues for One Large Context

The API is designed for a relatively small number of scoped keys. When multiple fields travel together, group them into an immutable record and bind a single key.

### 16.4. Assuming Executors Auto-Propagate Context

Executor threads do not automatically receive caller bindings. Capture an immutable snapshot and rebind on the worker, or use a supported structured-inheritance mechanism.

### 16.5. Putting a Mutable Object in Context and Calling It Read-Only

A binding only prevents reassigning key → value reference within the scope. It does not freeze the object. Use immutable records/collections or explicit synchronization/ownership.

### 16.6. Replacing Framework ThreadLocals

MDC, transaction managers, Spring Security, and tracing each own their lifecycles. Do not replace their internals; integrate at boundaries using the framework's official APIs.

### 16.7. Allowing High-Privilege Fallbacks When Context Is Missing

Never fall back to an anonymous or default principal with elevated privileges. Missing security context must be handled fail-closed.

### 16.8. Sending Context Across the Network via ScopedValue

`ScopedValue` neither serializes nor creates HTTP headers. Use W3C Trace Context, framework propagation, or integration protocols.

### 16.9. Evaluating Migration Solely by Microbenchmarks

Performance depends on workload, key count, cache behavior, thread model, and object graphs. Prove semantics and correctness first; benchmark realistic workloads afterward.

## 17. Recommended Code Review Conventions

A development team can adopt these rules:

1. `ScopedValue` carries only **read-mostly metadata/context**; mutable business data flows through parameters, return values, events, or persistence.
2. Keys live in `private static final` fields or an encapsulated context API.
3. Contexts are immutable records/value objects; collections must be snapshotted.
4. Bind once at clear boundaries rather than scattering binds across services.
5. Downstream code uses `get()`/`orElseThrow()` to read; there is no API to mutate context arbitrarily.
6. Nested overrides require clear justification and tests verifying outer-context restoration.
7. Every async boundary has an explicit propagation policy: supported structured scope or explicit snapshot + rebind.
8. Do not replace framework-managed `ThreadLocal`s without an integration guide.
9. Never log or export secrets, tokens, or personal data merely because the context is easy to reach.
10. Do not add `--enable-preview` for `ScopedValue` in JDK 25.

## 18. Hands-On Exercises

### Exercise A — Migrating a Request ID

Start with a `ThreadLocal` request ID using `set()/try/finally/remove()`. Create a `ScopedValue` wrapper, bind it around the request handler, and switch downstream helpers to read via the facade.

**Passing criteria:** the request ID is available throughout the synchronous call tree and unbound after the handler exits, including on exceptions.

### Exercise B — Nested Context

Create an outer operation using tenant A and a sub-operation using a different locale. Use nested binding for the child context, then verify the outer context is restored.

**Passing criteria:** no manual saving/restoring of references as in legacy `ThreadLocal` code, with an outer → inner → outer test.

### Exercise C — Context Record

Group request ID, tenant, actor, locale, and attributes into a single record. Add defensive copies for collections; attempt to mutate the input collection after constructing the record.

**Passing criteria:** the context does not reflect changes to the original collection and downstream code cannot alter snapshot structure.

### Exercise D — Async Boundary

Use a fixed executor. Prove the worker lacks the caller's binding; then capture a snapshot and rebind inside the task.

**Passing criteria:** the task receives the right context per policy and holds no unsafe mutable references.

### Exercise E — Framework Inventory

Locate MDC, security context, transactions, and tracing in your application. Document which belong to the application and which belong to the framework; propose an integration approach without replacing framework-internal `ThreadLocal`s.

**Passing criteria:** produce a list of retained `ThreadLocal`s with rationales, rather than aiming to eliminate every `ThreadLocal`.

### Exercise F — Rollout

Open a small migration PR for a single context. Run unit tests, integration tests, security tests, and checks for missing-binding errors; observe a canary deployment before deleting the old implementation.

**Passing criteria:** documented proof of correctness, a rollback plan, and zero remaining consumers of the legacy `ThreadLocal` key.

### Acceptance Checklist

- [ ] Inventoried all `ThreadLocal` declarations, `set`, `get`, and `remove` calls.
- [ ] Migrated only read-only contexts with clear dynamic scopes.
- [ ] One encapsulated `ScopedValue` key and a clear boundary binder exist.
- [ ] Context objects are immutable or have proper ownership/synchronization.
- [ ] Migrated handling of missing bindings and default values.
- [ ] Nested bindings restore the outer context.
- [ ] Async/executor propagation is tested rather than assumed.
- [ ] Framework `ThreadLocal`s are handled through official integration APIs.
- [ ] Tests cover exceptions, concurrent requests, context leakage, and fail-closed security.
- [ ] Legacy `ThreadLocal` removed only after zero consumers remain.

## 19. Official References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): rationale for choosing `ScopedValue` for one-way data transmission and finalized status in JDK 25.
- [Java SE 25 API — ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `run`, `call`, `get`, `isBound`, `orElse`, nested binding, and structured inheritance.
- [Java SE 25 API — ThreadLocal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html): contract for `get`, `set`, `remove`, and `withInitial`.
- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview status of Structured Concurrency in Java 25 and its relationship to scoped-value inheritance.
- [Java SE 25 API — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): how bindings are captured and inherited by subtasks within a task scope.

**Expected outcome:** learners can select the right `ThreadLocal`s to migrate, replace `set/remove` lifecycles with scoped bindings, propagate an immutable context down a call tree, and handle async boundaries intentionally. Java 25 applications gain clearly scoped contexts, reduced cross-request data-leakage risks, and retain `ThreadLocal` where per-thread state or framework integration genuinely requires it.
