# Testing Nested Scopes, Exceptions, and Independence Across Concurrent Requests

## 1. Objectives and Java 25 Scope

In **JAVA_VERSION_JAVA25**, `ScopedValue` is a scoped data-propagation mechanism suited for contextual values that must be read across a call chain without adding parameters to every method. This lesson focuses on three properties that determine safety in production applications:

1. **Nested scopes:** a new binding applies only inside the child scope, and the parent scope's binding is restored when the child scope exits.
2. **Restoration on exceptions:** bindings are cleared or restored both when an operation returns normally and when it throws an exception.
3. **Independence across concurrent requests:** each thread observes its own binding; one request must never read another request's context, even when worker threads are reused.

`ScopedValue` was finalized in **Java 25 under JEP 506**, so examples use the permanent API without `--enable-preview`. This lesson uses only stable APIs for the core test suite. `StructuredTaskScope` is mentioned in the async-boundary section because it remains **preview in JDK 25**; do not rely on that preview feature as a mandatory foundation for this exercise.

After this lesson, you will be able to write tests proving that:

- Bindings remain active for the exact intended duration.
- Nested scopes never permanently overwrite the parent scope's value.
- Exceptions never leave leaked bindings behind after a method finishes.
- Two concurrently executing requests cannot see each other's context.
- A thread pool reusing workers never carries stale context into the next task.
- Context propagation to an executor or another thread is performed via an explicit mechanism.

## 2. Model Under Test: One Key, Multiple Request Contexts

Suppose an application has these layers:

- `RequestHandler`: authenticates the request, builds a validated context, and opens the scope.
- `OrderService`: handles order business logic.
- `InvoiceService`: generates invoices.
- `AuditService`: records the request ID for reconciliation.

A request may carry `requestId`, `tenantId`, and `userId`. If these values share the same lifecycle and are read across the call chain, group them into an immutable record and bind **one key** rather than creating unnecessary separate keys.

```java
record RequestContext(
        String requestId,
        String tenantId,
        String userId) {

    RequestContext {
        java.util.Objects.requireNonNull(requestId);
        java.util.Objects.requireNonNull(tenantId);
        java.util.Objects.requireNonNull(userId);

        if (requestId.isBlank() || tenantId.isBlank() || userId.isBlank()) {
            throw new IllegalArgumentException("Request context is incomplete");
        }
    }
}
```

The key is declared once and shared:

```java
final class RequestContextHolder {

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    private RequestContextHolder() {}

    static RequestContext current() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException("Request context is not bound"));
    }

    static void runWith(RequestContext context, Runnable operation) {
        ScopedValue.where(CURRENT, context).run(operation);
    }

    static <R, X extends Throwable> R callWith(
            RequestContext context,
            ScopedValue.CallableOp<? extends R, X> operation) throws X {

        return ScopedValue.where(CURRENT, context).call(operation);
    }
}
```

This example keeps the key `private static final` and exposes only required operations. `RequestContext` is a record with immutable components (`String`), making it safe to share under structured inheritance if the application uses that mechanism.

**Security note:** `tenantId` or `userId` in the context is simply data already verified at the boundary; binding a value does not by itself perform authentication or authorization. Never bind a client-supplied tenant directly and treat it as valid access permission.

## 3. Defining the Lifecycle of a Binding

`ScopedValue` has **per-thread bindings**. Callers create a mapping via `ScopedValue.where(KEY, value)` and then invoke `run` or `call` to execute the operation inside that dynamic scope.

```mermaid
flowchart TD
    A["Thread starts: KEY unbound"] --> B["where(KEY, context).call(...)"]
    B --> C["Operation begins: KEY = context A"]
    C --> D["Callee reads KEY.get()"]
    D --> E{"How does operation exit?"}
    E -->|"Normal return"| F["Restore previous binding"]
    E -->|"Throws exception"| F
    F --> G["Scope closed: KEY unbound if previously unbound"]
```

| Point in Time | State When Previously Unbound |
|---|---|
| Before `run`/`call` | `KEY.isBound() == false` |
| Inside operation | `KEY.isBound() == true` and `KEY.get()` returns the context |
| Child methods called directly/indirectly | Can read the binding if they have access to the key |
| After operation returns | Binding is cleared |
| After operation throws | Binding is also cleared; exception continues propagating outward |
| When a parent binding was active | After the child scope exits, the parent value is restored |

Never call `remove()` as with `ThreadLocal`. Bindings are temporary and managed by the API according to the call structure.

## 4. Testing Nested Scopes and Rebinding

A child scope can **rebind the same key** to a different value. The new value is visible only inside the child scope; when the child scope ends, the parent scope's value reappears.

Standalone example:

```java
public class NestedScopeDemo {

    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    static void printRequest(String step) {
        System.out.println(step + " = " + REQUEST.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST, "req-parent").run(() -> {
            printRequest("outer-before");

            ScopedValue.where(REQUEST, "req-child").run(() -> {
                printRequest("inner");
            });

            printRequest("outer-after");
        });

        System.out.println("bound-after = " + REQUEST.isBound());
    }
}
```

Expected output:

```text
outer-before = req-parent
inner = req-child
outer-after = req-parent
bound-after = false
```

**What to prove:**

- `req-child` does not permanently overwrite `req-parent`.
- No manual restoration is needed after the child scope.
- When the outer scope finishes, the key returns to the unbound state.

### Testing with JUnit

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ScopedValueNestedTest {

    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    @Test
    void nestedBindingRestoresOuterValue() {
        assertFalse(REQUEST.isBound());

        ScopedValue.where(REQUEST, "req-parent").run(() -> {
            assertEquals("req-parent", REQUEST.get());

            ScopedValue.where(REQUEST, "req-child").run(() -> {
                assertEquals("req-child", REQUEST.get());
            });

            // Once the child scope ends, the parent binding is restored.
            assertEquals("req-parent", REQUEST.get());
        });

        assertFalse(REQUEST.isBound());
    }

    @Test
    void nestedBindingCanBeReboundMoreThanOnce() {
        ScopedValue.where(REQUEST, "A").run(() -> {
            assertEquals("A", REQUEST.get());

            ScopedValue.where(REQUEST, "B").run(() -> {
                assertEquals("B", REQUEST.get());

                ScopedValue.where(REQUEST, "C").run(() -> {
                    assertEquals("C", REQUEST.get());
                });

                assertEquals("B", REQUEST.get());
            });

            assertEquals("A", REQUEST.get());
        });

        assertFalse(REQUEST.isBound());
    }
}
```

Scopes close in LIFO order. With three nested scopes, once scope C closes, B is restored; once B closes, A is restored.

## 5. Testing Exceptions in a Child Scope

Normal returns are not the only path that must restore bindings. If a child scope throws an exception, the parent scope preserves its previous binding when that exception is caught **inside the parent scope**.

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ScopedValueExceptionTest {

    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    @Test
    void exceptionInInnerScopeRestoresOuterBinding() {
        ScopedValue.where(REQUEST, "outer").run(() -> {
            assertEquals("outer", REQUEST.get());

            assertThrows(IllegalStateException.class, () ->
                    ScopedValue.where(REQUEST, "inner").run(() -> {
                        assertEquals("inner", REQUEST.get());
                        throw new IllegalStateException("expected failure");
                    }));

            // Exception was caught; the outer scope remains active.
            assertEquals("outer", REQUEST.get());
        });

        assertFalse(REQUEST.isBound());
    }

    @Test
    void exceptionEscapingOuterScopeLeavesKeyUnbound() {
        assertThrows(IllegalArgumentException.class, () ->
                ScopedValue.where(REQUEST, "req-failed").run(() -> {
                    assertEquals("req-failed", REQUEST.get());
                    throw new IllegalArgumentException("business error");
                }));

        assertFalse(REQUEST.isBound());
    }
}
```

There are two distinct cases:

1. **Exception exits only the child scope:** the caller in the parent scope catches the exception; the parent binding stays active.
2. **Exception escapes the outer scope too:** the outer operation terminates abnormally; the outer binding is cleared as well.

No `try/finally` block is needed to unbind `ScopedValue`. However, other resources such as files, connections, locks, and transactions still require their own lifecycle/cleanup; binding restoration does not close external resources.

## 6. Testing Independence Between Two Concurrent Requests

A core property of `ScopedValue` is that **the same key can be bound to different values on different threads**. The key is a shared object; the binding is per-thread state.

Suppose two concurrent requests:

- Request A: `requestId=req-A`, `tenantId=tenant-a`.
- Request B: `requestId=req-B`, `tenantId=tenant-b`.

Each request is expected to read only its own context even though both invoke the same service and share a single `CURRENT` key.

```mermaid
flowchart TD
    A["Request A"] --> TA["Worker thread A"]
    B["Request B"] --> TB["Worker thread B"]
    TA --> BA["CURRENT = context A"]
    TB --> BB["CURRENT = context B"]
    BA --> SA["Shared service reads request A"]
    BB --> SB["Shared service reads request B"]
    SA -. "never reads context B" .- SB
```

### Concurrency Test Example with ExecutorService

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class ScopedValueConcurrentTest {

    record Context(String requestId, String tenantId) {}

    private static final ScopedValue<Context> CURRENT =
            ScopedValue.newInstance();

    @Test
    void concurrentRequestsReadTheirOwnBindings() throws Exception {
        try (var executor = Executors.newFixedThreadPool(2)) {
            var bothEntered = new CountDownLatch(2);
            var release = new CountDownLatch(1);

            Future<String> requestA = executor.submit(() ->
                    ScopedValue.where(
                            CURRENT, new Context("req-A", "tenant-a"))
                            .call(() -> {
                                bothEntered.countDown();
                                if (!release.await(5, TimeUnit.SECONDS)) {
                                    throw new IllegalStateException("test timed out");
                                }
                                return CURRENT.get().requestId()
                                        + ":" + CURRENT.get().tenantId();
                            }));

            Future<String> requestB = executor.submit(() ->
                    ScopedValue.where(
                            CURRENT, new Context("req-B", "tenant-b"))
                            .call(() -> {
                                bothEntered.countDown();
                                if (!release.await(5, TimeUnit.SECONDS)) {
                                    throw new IllegalStateException("test timed out");
                                }
                                return CURRENT.get().requestId()
                                        + ":" + CURRENT.get().tenantId();
                            }));

            try {
                // Ensure both operations have entered their scopes before reading.
                assertTrue(bothEntered.await(5, TimeUnit.SECONDS));
            } finally {
                release.countDown();
            }

            assertEquals("req-A:tenant-a", requestA.get(5, TimeUnit.SECONDS));
            assertEquals("req-B:tenant-b", requestB.get(5, TimeUnit.SECONDS));
        }
    }
}
```

`CountDownLatch` holds both tasks inside their scopes until released together. This confirms they genuinely execute concurrently rather than running sequentially so quickly that sharing a single mutable variable would go unnoticed.

Expected results:

| Task | Active Binding | Output |
|---|---|---|
| Request A | `req-A / tenant-a` | `req-A:tenant-a` |
| Request B | `req-B / tenant-b` | `req-B:tenant-b` |

This test **does not** prove a request is authorized to access a tenant; it proves each thread reads the binding established for that thread. Business-layer authorization and tenant isolation still require dedicated tests.

## 7. Testing Worker Thread Reuse to Prevent Context Leakage

A practical hazard is a thread pool retaining workers after tasks complete. With `ThreadLocal`, forgetting `remove()` causes subsequent requests to read leftover values. `ScopedValue` is designed so bindings restore automatically when `run`/`call` finishes.

Use a single thread so both tasks are guaranteed to run on the **same worker**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;

class ScopedValueWorkerReuseTest {

    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    @Test
    void nextTaskDoesNotSeePreviousBinding() throws Exception {
        try (var executor = Executors.newSingleThreadExecutor()) {
            var first = executor.submit(() ->
                    ScopedValue.where(REQUEST, "req-first")
                            .call(REQUEST::get));

            var second = executor.submit(REQUEST::isBound);

            assertEquals("req-first", first.get());
            assertFalse(second.get());
        }
    }
}
```

When the first task finishes normally, the second task must see the key **unbound**. You can add a variant where the first task throws an exception:

```java
var failed = executor.submit(() ->
        ScopedValue.where(REQUEST, "req-failed").run(() -> {
            throw new IllegalStateException("expected");
        }));

var next = executor.submit(REQUEST::isBound);
```

In a real test, retrieve the first `Future`'s result and verify the exception via `ExecutionException`, then assert the next task returns `false`. Never ignore the first task's exception, as doing so fails to verify the abnormal exit path.

**Critical condition:** you must genuinely reuse the same executor/worker; creating a new executor per task fails to test context leakage caused by thread reuse.

## 8. Thread Boundaries: No Implicit Inheritance by Default

`ScopedValue` bindings are **per-thread**. Direct and indirect synchronous calls on the same thread read the active binding; an ordinary `ExecutorService`, `CompletableFuture.supplyAsync(...)`, or `@Async` callback does not automatically inherit the caller's binding.

For example, the caller binds `req-parent` and submits a task:

```java
class NoImplicitInheritanceDemo {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newSingleThreadExecutor()) {
            String observed = ScopedValue.where(REQUEST, "req-parent").call(() -> {
                var task = executor.submit(
                        () -> REQUEST.orElse("<unbound>"));
                return task.get();
            });

            System.out.println(observed); // <unbound>
        }
    }
}
```

To pass context to an executor task, **capture the data explicitly** and bind it on the executing thread:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    String requestId = "req-async-201";

    var task = executor.submit(() ->
            ScopedValue.where(REQUEST, requestId)
                    .call(REQUEST::get));

    System.out.println(task.get()); // req-async-201
}
```

This example captures the request ID string into the lambda and binds it on the worker. This is an explicit choice rather than implicit inheritance; the caller decides exactly what data crosses the boundary.

### StructuredTaskScope in Java 25

JDK 25 supports `ScopedValue` inheritance when using `StructuredTaskScope`: active bindings are captured when opening the scope and inherited by subtasks created via `fork`. The parent scope must properly await/close the structured scope so bindings do not end before subtasks complete.

However, `StructuredTaskScope` remains **preview in JDK 25 (JEP 505)**. Using it requires enabling preview and accepting API changes; therefore this stable practice lesson does not depend on it. When targeting a newer JDK, check the JEP/API status for that specific release before adopting preview flags or putting structured concurrency into production. When a project decides to experiment with it, maintain a separate test suite pinned to the target JDK, preview version, and scope-closing rules.

Whether using structured inheritance or manual binding, if a value is shared across threads it must be **immutable**, or every access must be properly synchronized. `ScopedValue` protects the binding's lifetime; it does not magically make a mutable object thread-safe.

## 9. Testing Multiple Keys and Immutable Contexts

When a request requires multiple metadata fields, two approaches are common:

- Multiple keys inside one `Carrier`.
- Grouping into a context record and binding a single key.

For applications testing isolation of tenant, request, and locale together, a single record is usually easier to review:

```java
import java.util.Locale;

class RequestContextRenderTest {
    record RequestContext(
            String requestId,
            String tenantId,
            Locale locale) {}

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    static String render() {
        var context = CURRENT.get();
        return context.tenantId() + ":" + context.locale().toLanguageTag()
                + ":" + context.requestId();
    }

    static String renderWith(RequestContext context) {
        return ScopedValue.where(CURRENT, context)
                .call(RequestContextRenderTest::render);
    }

    static boolean isBound() {
        return CURRENT.isBound();
    }
}
```

Testing with two contexts:

```java
var a = new RequestContextRenderTest.RequestContext(
        "req-A", "tenant-a", Locale.forLanguageTag("vi-VN"));
var b = new RequestContextRenderTest.RequestContext(
        "req-B", "tenant-b", Locale.US);

String resultA = RequestContextRenderTest.renderWith(a);
String resultB = RequestContextRenderTest.renderWith(b);

assertEquals("tenant-a:vi-VN:req-A", resultA);
assertEquals("tenant-b:en-US:req-B", resultB);
assertFalse(RequestContextRenderTest.isBound());
```

If testing `Carrier` directly, remember that `ScopedValue.where(KEY, value)` only creates a mapping; the binding actually starts when `run` or `call` is invoked. `Carrier.get(KEY)` reads the mapping inside the `Carrier`, whereas `KEY.get()` reads the active binding on the thread.

Never share a context object holding a mutable `Map` or `List` across threads while assuming `ScopedValue` protects the data. Use immutable collections, defensive copies, or synchronization if the value holds mutable state.

## 10. Recommended Project Test Matrix

A thorough suite should cover at least the following cases:

| ID | Scenario | Setup | Required Result |
|---|---|---|---|
| SV-01 | Initially unbound | `where` not called | `isBound() == false` |
| SV-02 | Bind via `run` | Call `where(KEY, A).run` | Inside operation reads A |
| SV-03 | Bind via `call` | Call `where(KEY, A).call` | Returns expected value, binding ends |
| SV-04 | Nested rebind | Scope A opens scope B | Inside B reads B; after B returns to A |
| SV-05 | Three nested levels | A → B → C | After C is B; after B is A |
| SV-06 | Exception in child scope | B throws, A catches | A still reads binding A |
| SV-07 | Exception escaping outer scope | A throws out to caller | Key unbound after caller catches |
| SV-08 | Two concurrent requests | Two threads bind A and B | No cross-over results |
| SV-09 | Worker reuse | Two sequential tasks on one worker | Second task sees no old binding |
| SV-10 | Worker reuse after exception | First task throws exception | Next task still sees unbound |
| SV-11 | Async no implicit propagation | Parent binds then submits to ordinary executor | Worker must not be assumed to see parent binding |
| SV-12 | Explicit async binding | Capture context and bind in worker | Worker reads exact passed context |
| SV-13 | Mutable context | Test mutable value across threads | Test verifies immutability/synchronization or exposes race |
| SV-14 | Missing context | Call accessor when unbound | Fails fast per contract; never defaults to wrong tenant |

For concurrency tests, avoid `Thread.sleep` to "hope" two tasks overlap. Use `CountDownLatch`, `CyclicBarrier`, or `Phaser` to coordinate synchronization. Always give tests timeouts to prevent CI hangs if a task fails to reach a barrier.

## 11. Testing Mistakes That Produce False Positives

**Running two requests sequentially:** this does not prove isolation under concurrency. Use barriers/latches so both operations are inside their scopes simultaneously before reading.

**Creating two separate executors:** each executor has its own workers, so thread reuse is never tested. Use a single `newSingleThreadExecutor` and submit tasks sequentially.

**Catching exceptions too early:** if an exception is caught inside the operation and execution continues, the test does not prove scope restoration upon abnormal exit. Let the exception escape `run`/`call` and catch it in the caller or parent scope.

**Asserting `isBound` on a different thread:** bindings are per-thread; the test thread's state does not represent the worker's state. Read and assert directly inside the worker.

**Sharing a mutable context:** two threads may have distinct bindings yet point to the same mutable object. Independent bindings do not equal independent objects.

**Assuming ordinary executors inherit context:** this yields misleading tests if the test environment uses custom wrappers or propagating executors. Test the exact propagation mechanism in use and avoid extrapolating to other executors.

**Testing only `ScopedValue`, not business state:** bindings may be right while tenant authorization, transactions, or persisted data remain broken. Verify business outputs and access control independently.

## 12. Integrating Tests into CI

A pipeline can be organized into layers:

```mermaid
flowchart TD
    A["Compile with JDK 25"] --> B["Unit tests: nested + exception"]
    B --> C["Concurrency tests: isolation + worker reuse"]
    C --> D["Integration tests: request / service / repository"]
    D --> E["Security tests: tenant and principal"]
    E --> F["CI report"]
```

Recommendations:

1. **Unit tests:** check dynamic scopes, rebinding, unbound access, and exception restoration quickly without needing a Spring context.
2. **Concurrency tests:** use fixed-size executors and barriers/latches to reproduce concurrency deterministically.
3. **Integration tests:** confirm request context remains accurate across service layers and transactions.
4. **Security tests:** prove tenant/user context is verified and cannot be spoofed via untrusted input.
5. **Async tests:** verify the exact executor/framework wrapper in use; when passing context explicitly, verify only permitted metadata is captured.
6. **Timeouts and cleanup:** every test must have a timeout; always release latches in `finally` so workers do not deadlock when an assertion fails.
7. **No accidental preview flags:** stable build/test jobs should not enable `--enable-preview` just for `ScopedValue`. If experimenting with preview `StructuredTaskScope`, isolate it in a separate profile/job specifying the exact JDK.

Minimal Gradle test configuration example (JUnit dependency managed by project):

```groovy
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter")
}

tasks.test {
    useJUnitPlatform()
}
```

With Maven, declare `junit-jupiter` in `test` scope and use a compatible Surefire plugin. No external library is required solely to use `ScopedValue`, as the API is part of `java.base`.

## 13. Comprehensive Practice Exercise

Build a request-handling service with `RequestContext(requestId, tenantId, userId)`:

1. Create a `private static final ScopedValue<RequestContext>` key.
2. Create `runWith` and `callWith` wrappers to establish the context boundary.
3. Write tests for normal binding and unbound key access.
4. Write nested scopes A → B → C and verify values restore in reverse order.
5. Have scope B throw an exception; catch it in scope A and verify A retains its binding.
6. Have scope A throw an exception out to the test; verify the key is unbound after catching it.
7. Use `newFixedThreadPool(2)` and `CountDownLatch` to run two requests concurrently; verify each returns its own tenant/request ID.
8. Use `newSingleThreadExecutor` to run a bound task followed by an unbound task; confirm the second task sees no stale context.
9. Submit an async task from inside a parent scope; prove an ordinary executor does not auto-inherit the binding; then capture context and bind explicitly inside the task.
10. Add a boundary tenant-verification test; reject client-supplied tenants that have not been verified.
11. Run concurrency tests repeatedly in CI with finite timeouts and reproducible failure reporting.

### Acceptance Criteria

- Child-scope bindings do not alter parent scopes.
- Bindings are restored after both normal returns and thrown exceptions.
- Two concurrent requests never read each other's context.
- Reused thread-pool workers never leak bindings across tasks.
- Async boundaries use explicit propagation rather than assumed inheritance.
- Shared values are immutable or protected by synchronization.
- Authentication/authorization and business-data checks never rely solely on the presence of a `ScopedValue` binding.

## 14. Pre-Merge Review Checklist

- [ ] Key has appropriate visibility, typically `private static final`; does not expose unnecessary capabilities.
- [ ] Context is authenticated and validated before binding at the request boundary.
- [ ] Tests cover nested rebinding and parent binding restoration.
- [ ] Tests cover exceptions inside child scopes and exceptions escaping outer scopes.
- [ ] Concurrent request tests use synchronization primitives rather than sleep.
- [ ] Worker reuse is tested on the same thread-pool worker.
- [ ] Post-exception task reuse is tested to catch leaked bindings.
- [ ] Tests assert bindings directly on the thread under verification.
- [ ] Never assume ordinary executors, `CompletableFuture`, or framework callbacks auto-inherit context.
- [ ] Context is captured and explicitly bound across async boundaries.
- [ ] If using `StructuredTaskScope` in JDK 25, preview flags, test profiles, and API risk are isolated and documented.
- [ ] Values shared across threads are immutable or synchronized.
- [ ] `ScopedValue` is never used in place of authentication, authorization, transactions, or resource cleanup.
- [ ] All concurrency tests specify timeouts and release latches/barriers even on assertion failure.

### Official References

1. [JEP 506 — Scoped Values (Final in JDK 25)](https://openjdk.org/jeps/506)
2. [Java SE 25 API — java.lang.ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html)
3. [Java SE 25 API — ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html)
4. [Java SE 25 — Scoped Values Developer Guide](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html)
5. [Java SE 25 API — StructuredTaskScope (Preview)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
6. [JEP 505 — Structured Concurrency (Fifth Preview in JDK 25)](https://openjdk.org/jeps/505)
