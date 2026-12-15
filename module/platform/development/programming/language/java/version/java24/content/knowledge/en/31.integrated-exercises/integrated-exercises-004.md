# Organizing I/O Tasks with Virtual Threads, StructuredTaskScope, and ScopedValue

> **Java 24 Integrated Practice — updated 29/11/2026.** The three components combined in this lesson have **different release statuses**: **virtual threads** have been standard since **JDK 21 (JEP 444)**; **JDK 24 (JEP 491)** eliminated most carrier *pinning* when using `synchronized`; **Scoped Values** remained in **fourth preview in JDK 24 (JEP 487)** but became **standard in JDK 25 (JEP 506)**; **Structured Concurrency/`StructuredTaskScope`** was **fourth preview in JDK 24 (JEP 499)**, continued in preview in JDK 25/26, and is **seventh preview in JDK 27 (JEP 533)**. This lesson uses **JDK 25 LTS or JDK 27**, compiling/running with the proper preview flags for `StructuredTaskScope`, and does not recommend copying JDK 24's `ShutdownOnFailure`/`ShutdownOnSuccess` classes to newer JDKs.

## 1. Practical Problem Statement and Completion Criteria

You are building an **order summary page** API. Upon receiving a user request, the service must fetch data in parallel from three I/O sources:

1. **Profile service:** fetch the account's display name.
2. **Orders service:** fetch the total order count.
3. **Recommendations service:** fetch a relevant product recommendation.

Each source may **wait on I/O** (HTTP, database query, or RPC). **Request ID and tenant ID** metadata must follow all tasks for accurate logging and tracing. If **any required source fails**, the service must **cancel sibling tasks that are no longer needed** and never leave unmanaged threads running after the request finishes.

**Exercise requirements:**

- Use **virtual threads** for I/O-bound tasks with substantial wait time, **without creating a fixed pool capping the number of virtual threads as an overload-protection mechanism**.
- Use **`StructuredTaskScope`** to tie the lifecycle of all three subtasks to a single request and coordinate **fork → join → get → close**.
- Use **`ScopedValue`** to propagate an **immutable request context**, avoiding mutable static variables or manual `ThreadLocal.set/remove`.
- Include a **success path**, a **failure/cancellation path**, a **two-request isolation test**, and guidance on **deadlines/backpressure**.
- Provide compile/run commands for **JDK 25 and JDK 27**, knowing where preview APIs differ across versions.
- Include a checklist for correctness, security, resource limits, and production observability; **do not rely on synthetic benchmarks or fixed-timing assertions**.

### Expected Flow

```text
Request R-101, tenant-a
           |
           v
  ScopedValue.where(REQUEST, immutable context)
           |
           v
  StructuredTaskScope.open()   [owner: request thread]
           |
           +--> virtual thread A --> Profile I/O -----------+
           |                                                |
           +--> virtual thread B --> Orders I/O ------------+--> join()
           |                                                |        |
           +--> virtual thread C --> Recommendations I/O ---+        v
           |                                                    get() succeeds
           |                                                        |
           +----- if one task fails: cancel/interrupt siblings -----+
                                                                    |
                                                              close scope
                                                                    |
                                                    build response / report failure
```

**Completion milestone:** Every subtask **finishes before the request exits the scope**, context is read accurately inside each subtask, no **other tenant's** data leaks into the response, and failure of a required component leaves no orphaned background work. In the basic demo, wait time is simulated with `Thread.sleep` to demonstrate **blocking/waiting**, while Section 12 illustrates **real HTTP I/O**.

## 2. Version Map: Which APIs to Use as of Late 2026?

| Capability | JDK 24 | JDK 25 LTS | JDK 26 | JDK 27 | Guidance for new projects |
|---|---|---|---|---|---|
| Virtual threads (`Thread.ofVirtual`, `Thread.startVirtualThread`, virtual-thread-per-task executor) | **Standard** | Standard | Standard | Standard | Safe for stable use; no preview needed. |
| Virtual threads with `synchronized` | **JEP 491 resolved monitor pinning** | Applies | Applies | Applies | Do not mechanically follow "never use synchronized on virtual threads" advice from JDK 21–23 articles. |
| `ScopedValue` | **Fourth preview, JEP 487** | **Standard, JEP 506** | Standard | Standard | Target JDK 25+ if you want the stable API. |
| `StructuredTaskScope` | **Fourth preview, JEP 499** — `ShutdownOnFailure`/`ShutdownOnSuccess` | **Fifth preview, JEP 505** — `open()` and `Joiner` | **Sixth preview, JEP 525** | **Seventh preview, JEP 533** | Enable `--enable-preview` and **recompile per JDK**; never carry old preview binaries onto newer JVMs. |
| `ScopedValue` inheritance into subtasks | Supported with same-release structured scope | Yes | Yes | Yes | Open the scope **inside the binding** so the scope captures context for forked threads. |
| Exception when default `StructuredTaskScope.open().join()` fails | Per JDK 24 preview | `StructuredTaskScope.FailedException` (unchecked) | Evolving/refined | **`ExecutionException` (checked)** | Do not write one `catch` assuming an old preview exception type is portable. |

### Three Things to Remember

**First:** virtual threads do not equal Structured Concurrency. You can spawn virtual threads with `Thread.startVirtualThread` or `Executors.newVirtualThreadPerTaskExecutor()` without `StructuredTaskScope`. However, when grouping multiple I/O operations **belonging to one request**, a structured scope enforces clear **lifecycles and error policies**.

**Second:** `ScopedValue` is not "a `ThreadLocal` that automatically propagates across every thread." A binding is **thread-specific**, inherited by **structured child threads** when the scope is opened in the right place; standalone virtual threads or arbitrary thread pools do not automatically inherit a request's bindings.

**Third:** preview APIs can change **source and binary compatibility**. `javac --enable-preview --release 25` produces **JDK 25** preview classes; Java 27 rejects JDK 25 preview classes as non-portable binaries. Always **recompile from source with `--release 27` on JDK 27**, checking JEP 533 API/Javadoc changes.

## 3. Roles of the Three Tools in a Single Request

| Tool | What problem does it solve? | What does it **not** solve? |
|---|---|---|
| **Virtual thread** | Low cost for **many concurrent I/O-waiting tasks**; keeps readable blocking code style. | Does not increase database bandwidth, speed up CPU-bound work, or throttle connections/requests to backends. |
| **StructuredTaskScope** | Ties subtasks to request lifecycle; coordinates `join`, result aggregation, sibling cancellation, and `close`; aids structured observability. | Cannot hard-kill a subtask that ignores interruption; does not replace circuit breakers, rate limiting, or network client timeouts. |
| **ScopedValue** | Provides **read-only dynamic-scope context**, inherited by structured subtasks; automatically unbinds when the scope exits. | Does not authenticate tenants/users, enforce cross-tenant isolation, turn mutable objects immutable, or propagate across arbitrary executors. |

### Why Not Use a Fixed Pool of 10 Virtual Threads?

Some legacy systems use patterns like:

```java
// Not recommended: fixed pools are the wrong way to throttle virtual-thread I/O.
var workers = Executors.newFixedThreadPool(10);
```

`newFixedThreadPool(10)` **does not create virtual threads**; its default thread factory creates platform threads. Even if you supply a virtual-thread factory, pooling virtual threads is generally **the wrong level of abstraction**. Create a virtual thread **per task**; if a downstream only handles 10 concurrent requests, limit **downstream calls** with a `Semaphore`, rate limiter, connection pool, or bounded queue.

**Sustainable practice:** concurrency limits protect **scarce resources**, not a reason to pool and reuse virtual threads like platform threads.

## 4. Data Design and Demo Contract

Use a `record` for the request context:

```java
record RequestContext(String requestId, String tenantId) {
    RequestContext {
        if (requestId == null || requestId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Missing request identity");
        }
    }
}
```

Both fields are immutable `String`s, making them safe for **concurrent read-only access by subtasks**. In real applications, `tenantId`/`userId` must come from **verified authentication**, never blindly trusting a client-supplied HTTP header or JSON field.

Each task returns a pure immutable result (a record), **avoiding shared mutable `HashMap`s written concurrently**:

```text
Profile  -> Profile(name)
Orders   -> Orders(count)
Suggest  -> Recommendation(title)
             |
             v
         Dashboard(profile, orders, recommendation, requestId)
```

**Benefit:** the owner reads `Subtask.get()` **only after `join()` succeeds**. If a task fails, never stitch together partial responses from the remaining tasks without an explicit business rule for partial results.

### "Success" Must Be Defined by Business Rules

- **All-required** case in this exercise: all three sources are mandatory; **one failure → request failure**.
- **Optional** recommendations case: only that task catches expected backend exceptions and returns a valid fallback, while profile/orders must still succeed. Place fallbacks **inside the optional subtask itself**; never catch all scope failures and assume they mean recommendations were unavailable.
- **Cross-tenant checks** must live at the data/repository/API boundary. Every task reading `ScopedValue.get()` proves **context propagation**, not authorization.

## 5. Complete Program: Three I/O Tasks, Context, and Two Requests

Create **`IntegratedIoDemo.java`** in a dedicated practice directory. It uses **only Java SE APIs**, simulates I/O waits via `Thread.sleep`, and needs no network, servers, or external libraries. It intentionally uses the **common subset of JDK 25 and JDK 27 APIs** so the exact same source compiles under either release's preview flag.

```java
import java.util.concurrent.Executors;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.Future;

public final class IntegratedIoDemo {
    private static final ScopedValue<RequestContext> REQUEST =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String tenantId) {
        RequestContext {
            if (requestId == null || requestId.isBlank()
                    || tenantId == null || tenantId.isBlank()) {
                throw new IllegalArgumentException("Invalid request");
            }
        }
    }

    record Profile(String displayName) { }
    record Orders(int count) { }
    record Recommendation(String title) { }

    record Dashboard(
            String requestId,
            Profile profile,
            Orders orders,
            Recommendation recommendation) { }

    private static void audit(String task) {
        RequestContext ctx = REQUEST.get();
        System.out.printf(
                "request=%s tenant=%s task=%s virtual=%s%n",
                ctx.requestId(), ctx.tenantId(), task,
                Thread.currentThread().isVirtual());
    }

    private static Profile fetchProfile() throws InterruptedException {
        audit("profile");
        Thread.sleep(180); // Simulates waiting on HTTP/DB (ms), not CPU work.
        return new Profile("Display-" + REQUEST.get().tenantId());
    }

    private static Orders fetchOrders() throws InterruptedException {
        audit("orders");
        Thread.sleep(280);
        return new Orders(REQUEST.get().tenantId().equals("tenant-a")
                ? 12 : 7);
    }

    private static Recommendation fetchRecommendation()
            throws InterruptedException {
        audit("recommendation");
        Thread.sleep(220);
        return new Recommendation(
                "Offer-for-" + REQUEST.get().tenantId());
    }

    // Single request: isolated binding, inherited only by subtasks within the scope.
    private static Dashboard handle(RequestContext context)
            throws Exception {
        return ScopedValue.where(REQUEST, context).call(() -> {
            // JDK 25+ preview: default policy requires all subtasks to succeed.
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(IntegratedIoDemo::fetchProfile);
                var orders = scope.fork(IntegratedIoDemo::fetchOrders);
                var recommendation =
                        scope.fork(IntegratedIoDemo::fetchRecommendation);

                // Owner thread joins once; task failure cancels the scope.
                scope.join();

                // Read results only after join() returns normally.
                return new Dashboard(
                        REQUEST.get().requestId(),
                        profile.get(),
                        orders.get(),
                        recommendation.get());
            }
        });
    }

    public static void main(String[] args) throws Exception {
        long startedAt = System.nanoTime();

        // Two independent requests also run on virtual threads.
        // Bindings must be created INSIDE each request task;
        // never assume an executor automatically inherits ScopedValue.
        try (var frontend = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<Dashboard> a = frontend.submit(
                    () -> handle(new RequestContext("req-a", "tenant-a")));
            Future<Dashboard> b = frontend.submit(
                    () -> handle(new RequestContext("req-b", "tenant-b")));

            Dashboard left = a.get();
            Dashboard right = b.get();

            System.out.println("A: " + left);
            System.out.println("B: " + right);

            if (!left.profile().displayName().equals("Display-tenant-a")
                    || !right.profile().displayName()
                            .equals("Display-tenant-b")
                    || !left.recommendation().title()
                            .equals("Offer-for-tenant-a")
                    || !right.recommendation().title()
                            .equals("Offer-for-tenant-b")) {
                throw new AssertionError("Request context leaked");
            }
        }

        // Binding is removed immediately after call() returns.
        if (REQUEST.isBound()) {
            throw new AssertionError("ScopedValue leaked beyond request");
        }
        long elapsedMs =
                (System.nanoTime() - startedAt) / 1_000_000;
        System.out.println("All requests passed, elapsedMs=" + elapsedMs);
    }
}
```

### 5.1. Compile/Run on **JDK 25 LTS**

**Bash (Linux/macOS):**

```bash
java -version
javac --enable-preview --release 25 IntegratedIoDemo.java
java --enable-preview IntegratedIoDemo
```

**PowerShell (Windows):**

```powershell
java -version
javac --enable-preview --release 25 IntegratedIoDemo.java
java --enable-preview IntegratedIoDemo
```

`ScopedValue` needs no preview on JDK 25, yet **`StructuredTaskScope` still requires `--enable-preview`** at compile and runtime. Use `--release 25` only when `javac` actually belongs to **JDK 25**. If on JDK 27, use the commands below.

### 5.2. Compile/Run on **JDK 27**

```bash
java -version
javac --enable-preview --release 27 IntegratedIoDemo.java
java --enable-preview IntegratedIoDemo
```

The `open()` → `fork()` → `join()` → `Subtask.get()` and `ScopedValue.where(...).call(...)` subset works on both JDKs. However, the **exception type when `join()` fails changed**: JDK 25 throws `StructuredTaskScope.FailedException`; JDK 27 throws **`ExecutionException`**. Because `handle`/`main` declare `throws Exception` and only **handle the success path** in this demo, the same source avoids version-specific `catch` clauses. Production services must map failures per the target JDK version.

**Never** run a `.class` file compiled with JDK 25 preview directly on JDK 27. Use the same **source** and **recompile with the target JDK's preview flags**; preview class files bind to their release.

### 5.3. Expected Output

Audit lines appear in **non-deterministic order** (since six subtasks across two requests are scheduled concurrently), for example:

```text
request=req-b tenant=tenant-b task=profile virtual=true
request=req-a tenant=tenant-a task=orders virtual=true
request=req-a tenant=tenant-a task=profile virtual=true
request=req-b tenant=tenant-b task=recommendation virtual=true
request=req-b tenant=tenant-b task=orders virtual=true
request=req-a tenant=tenant-a task=recommendation virtual=true
A: Dashboard[requestId=req-a, profile=Profile[displayName=Display-tenant-a], orders=Orders[count=12], recommendation=Recommendation[title=Offer-for-tenant-a]]
B: Dashboard[requestId=req-b, profile=Profile[displayName=Display-tenant-b], orders=Orders[count=7], recommendation=Recommendation[title=Offer-for-tenant-b]]
All requests passed, elapsedMs=...
```

**Do not hard-code "guaranteed 280 ms"**: total time includes JVM/JIT/GC, scheduler, executor startup, thread creation, logging, and machine load. Three subtasks **within one request** wait roughly for the slowest (~280 ms) rather than sequentially adding 180+280+220 ms, yet observed timings are **not SLA commitments**. Over real networks, connection pools, DNS, timeouts, and backend capacity affect latency.

## 6. Step-by-Step Analysis: Fork, Join, Get, and Close

### Step 1 — Bind Context Before Opening the Scope

```java
ScopedValue.where(REQUEST, context).call(() -> {
    try (var scope = StructuredTaskScope.open()) {
        // fork / join / get
    }
    return result;
});
```

This is a **code sketch**; `result` is undeclared so it cannot compile standalone. The runnable version is in Section 5. **Scope placement matters:** `StructuredTaskScope.open()` **captures the owner thread's bindings** at open time; virtual threads created by the scope inherit those bindings. Opening the scope **outside** `ScopedValue.where` and binding inside during `fork` can violate API inheritance constraints.

### Step 2 — Fork as Early as Possible

```java
var profile = scope.fork(IntegratedIoDemo::fetchProfile);
var orders = scope.fork(IntegratedIoDemo::fetchOrders);
var recommendations =
        scope.fork(IntegratedIoDemo::fetchRecommendation);
```

Each `fork` schedules a subtask and returns a **`Subtask<T>` handle**. By default, `StructuredTaskScope.open()` uses a **virtual-thread factory**. Holding a handle does not mean the task has completed. **Never** call `get()` before `join()`: in the JDK 25/27 preview API, `Subtask.get()` is for **succeeded subtasks**, not a blocking wait like `Future.get()`.

### Step 3 — Join Once Under the Chosen Policy

```java
scope.join();
```

The default policy requires **all subtasks to succeed**. If any task fails, the policy **cancels the scope** and typically **interrupts** active sibling tasks; `join` throws an exception rather than returning normally. The owner reads results only after `join` completes normally.

**`join()` does not guarantee every thread has vanished instantly at timeout/failure time.** The strong lifecycle guarantee comes from the scope's **`close()`**: it waits for all subtasks to terminate. If a subtask ignores interrupts or blocks in an uninterruptible call, `close` can also block for a long time.

### Step 4 — Read Results After Join

```java
return new Dashboard(
        REQUEST.get().requestId(),
        profile.get(),
        orders.get(),
        recommendation.get());
```

`Subtask.get()` is valid here because default `join` **already returned normally**. No shared `ConcurrentHashMap` is needed for subtasks to write results while the owner races to read them.

### Step 5 — Structured Close

`try (var scope = StructuredTaskScope.open())` guarantees `close()` runs when leaving the block, even on error. The scope **enforces structured lifetimes**: the owner cannot return a response while leaving scope subtasks running unattended in the background.

**Never use `Thread.stop()` to kill tasks**; that API is not a viable modern solution. Design I/O with timeouts and interrupt responsiveness, and close sockets/streams/resources cleanly so structured shutdown completes.

## 7. Mandatory Failure Test: One Backend Fails, Sibling Is Cancelled

**A happy path does not prove cancellation works.** The next test launches one task **waiting on slow I/O** and another task that **deliberately fails**. `CountDownLatch` ensures the slow task has started before the failure occurs, making the test more deterministic than relying on scheduler timing.

Create **`CancellationDemo.java`**:

```java
import java.io.IOException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationDemo {
    private static final CountDownLatch SLOW_STARTED =
            new CountDownLatch(1);
    private static final AtomicBoolean SAW_INTERRUPT =
            new AtomicBoolean();

    private static String slowBackend() throws InterruptedException {
        SLOW_STARTED.countDown();
        try {
            Thread.sleep(5_000); // Simulates waiting on an I/O call.
            return "slow-result";
        } catch (InterruptedException interrupted) {
            SAW_INTERRUPT.set(true);
            // Never swallow interruption and pretend to succeed.
            throw interrupted;
        }
    }

    private static String failingBackend() throws Exception {
        SLOW_STARTED.await(); // Ensure slowBackend has started.
        throw new IOException("Orders backend unavailable");
    }

    public static void main(String[] args) throws Exception {
        long start = System.nanoTime();
        boolean observedFailure = false;

        try (var scope = StructuredTaskScope.open()) {
            scope.fork(CancellationDemo::slowBackend);
            scope.fork(CancellationDemo::failingBackend);

            // JDK 25: FailedException; JDK 27: ExecutionException.
            scope.join();
        } catch (Exception failed) {
            Throwable cause = failed.getCause();
            if (!(cause instanceof IOException)) {
                throw failed; // Never mask unexpected errors.
            }
            observedFailure = true;
            System.out.println("Failure cause: "
                    + cause.getClass().getSimpleName());
        }

        // try-with-resources close() waited for slowBackend to finish.
        if (!observedFailure || !SAW_INTERRUPT.get()) {
            throw new AssertionError(
                    "Fail-fast cancellation was not observed");
        }

        long elapsedMs =
                (System.nanoTime() - start) / 1_000_000;
        System.out.println("Sibling interrupted: true");
        System.out.println("Scope closed, elapsedMs=" + elapsedMs);
    }
}
```

Run according to your **actual JDK version**:

```bash
# JDK 25:
javac --enable-preview --release 25 CancellationDemo.java
java --enable-preview CancellationDemo

# Or on a JDK 27 machine: recompile from source with release 27.
# javac --enable-preview --release 27 CancellationDemo.java
# java --enable-preview CancellationDemo
```

Output:

```text
Failure cause: IOException
Sibling interrupted: true
Scope closed, elapsedMs=...
```

### What This Test Actually Proves

1. When a subtask throws `IOException`, the default all-must-succeed policy **cancels the scope** and sends an **interruption** to the still-waiting sibling subtask.
2. `Thread.sleep` responds to interruption with `InterruptedException`. The subtask records `SAW_INTERRUPT` and terminates.
3. `close()` completes after subtasks finish; the parent **never leaves the slow task orphaned in the background**.
4. Catching `Exception` in the demo is a way to **observe behavior portably across JDK 25 and JDK 27**, **not** advice to catch `Exception` everywhere in production. Production code should handle JDK 25's `FailedException` or JDK 27's `ExecutionException` specifically, inspect the root cause, and map business errors.

**Do not assert "always finishes within a few milliseconds."** Cancellation only signals and waits for cooperation. Under heavy host load or uninterruptible backend calls, elapsed time can still be significant.

### What This Test Does Not Prove

`CountDownLatch`/`Thread.sleep` do not model every HTTP client, JDBC driver, or socket behavior. Some I/O stacks have custom cancellation hooks and may or may not abort promptly upon thread interruption; an external service may **have already received the request** and committed side effects before you cancel the thread. **Interruption does not roll back transactions in external systems.** Write operations require timeouts, idempotency keys, transaction boundaries, and clear retry policies.

## 8. `ScopedValue`: Lifecycle, Inheritance, and Tenant Isolation

### 8.1. Bindings Are Implicit Parameters, Not Mutable Global Variables

```java
private static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();
```

`REQUEST` itself is a **key** used to look up the currently bound value. `ScopedValue.where(REQUEST, context).call(...)` establishes a binding for a **dynamic scope**; when the callback returns or throws, the previous binding **is restored**.

```text
Outside scope:
    REQUEST.isBound() == false

ScopedValue.where(REQUEST, ctxA).call(...):
    REQUEST.get() == ctxA
    nested methods also see ctxA
    StructuredTaskScope.open() captures ctxA
    forked subtasks inherit ctxA

Exiting scope:
    REQUEST.isBound() == false  (or prior binding restored)
```

**Never** write:

```java
// WRONG: ScopedValue has no ThreadLocal-style mutable set/remove API.
// REQUEST.set(context);
// REQUEST.remove();
```

### 8.2. Rebinding Is Controlled Lexical/Dynamic Scoping

If you need to **temporarily** override a binding for an inner operation, Java 25+ supports:

```java
ScopedValue.where(REQUEST, original).run(() -> {
    System.out.println(REQUEST.get().requestId());
    ScopedValue.where(REQUEST, delegated).run(() -> {
        System.out.println(REQUEST.get().requestId());
    });
    System.out.println(REQUEST.get().requestId()); // original
});
```

This is an **excerpt**; `original` and `delegated` are two validly constructed `RequestContext` instances. After the inner scope exits, the value reverts to **original**. Do not use rebinding to impersonate higher-privileged identities; if business logic requires **impersonation/delegation**, enforce real security-protocol authorization and auditing.

### 8.3. Open the Scope in the Right Place for Inheritance to Work

**Correct:**

```java
ScopedValue.where(REQUEST, ctx).call(() -> {
    try (var scope = StructuredTaskScope.open()) {
        var subtask = scope.fork(() -> REQUEST.get().requestId());
        scope.join();
        return subtask.get();
    }
});
```

**Architecturally wrong:**

```java
// Never open StructuredTaskScope outside a dynamic binding and rebind
// only around fork: ownership/inheritance rules can be violated,
// or children may fail to see the expected context.
// try (var scope = StructuredTaskScope.open()) {
//     ScopedValue.where(REQUEST, ctx).run(() ->
//         scope.fork(() -> REQUEST.get()));
//     scope.join();
// }
```

Per Javadoc, the scope **captures bindings when opened** and validates structure upon `fork`; improper nesting can throw **`StructureViolationException`** instead of propagating context.

### 8.4. Virtual-Thread Executors Do Not Inherit Bindings Arbitrarily

**Wrong expectation:**

```java
ScopedValue.where(REQUEST, ctx).run(() -> {
    Thread.startVirtualThread(() -> {
        // Never assume REQUEST.get() retains ctx's binding
        // when starting an unstructured thread instead of a structured child task.
    });
});
```

**Correct when using an independent executor:** create the binding **inside the task itself** and pass the context explicitly across the boundary:

```java
var future = executor.submit(
        () -> ScopedValue.where(REQUEST, ctx)
                .call(() -> executeBusinessOperation()));
```

`executor`, `ctx`, and `executeBusinessOperation` are **illustrative identifiers**, not a complete file. The cleanest way to get automatic context inheritance across subtasks of one operation is to **open `StructuredTaskScope` inside the binding**, as in Section 5.

### 8.5. Request Context Does Not Equal Trusted Security Context

A binding may hold `tenantId` and `requestId`, yet the JVM never authenticates them. These values must be **produced by a trusted ingress/authentication layer**, verifying user-to-tenant membership and scopes/permissions before querying data. Never emit raw auth tokens or private keys into logs; use **generated or validated trace/request IDs** rather than unvalidated client inputs.

**Never store an `ArrayList` or mutable `HashMap` in a `ScopedValue` for subtasks to mutate concurrently.** The binding itself is scoped, but **the bound object does not magically become thread-safe**. Prefer immutable `record`s, `Map.copyOf`, and per-task return values.

## 9. When an Optional Source Fails: Intentional Fallback

All three sources in the main demo are required, but in a real product, recommendations might be **optional**. Business rules might state:

- Profile/Orders: **required**; error → request fails.
- Recommendations: if the backend returns a **transient service error**, return an **explicit fallback value**; if the task is interrupted due to request timeout/cancellation, **never** swallow the interrupt and pretend to succeed.

Snippet replacing the recommendations task:

```java
private static Recommendation optionalRecommendation()
        throws InterruptedException {
    try {
        return fetchRecommendationFromBackend();
    } catch (IOException unavailable) {
        // Fallback only for policy-approved backend errors.
        // Log/emit metric with request ID, never secrets.
        return new Recommendation("No recommendation");
    }
}
```

This is a **snippet**; `fetchRecommendationFromBackend` must be implemented, and `Recommendation` is the record from Section 5. Using:

```java
var recommendation =
        scope.fork(MyService::optionalRecommendation);
```

expresses the "optional" business policy **inside the optional service's subtask**. If the optional backend fails with an unhandled error (such as data corruption or security misconfiguration), the task still fails and the default scope cancels the request. This is **fail-safe**, unlike:

```java
// NOT recommended: catching Throwable and returning a fallback
// swallows InterruptedException, Error, and programming bugs.
// try { ... } catch (Throwable ignored) { return defaultValue; }
```

If a non-critical task may run in the background beyond the response, it **no longer belongs to the all-required request response**. Move it to **managed independent work** (queue/outbox, worker, retry policy, idempotency, and observability) rather than spawning unmanaged threads inside the request scope.

## 10. Deadlines and Backpressure: Two Separate Layers of Protection

### 10.1. Whole-Request Deadline

An aggregated request **must not hang indefinitely** because one backend stalls or drops packets. A structured scope can be configured with a **timeout**, though preview APIs and exceptions changed across JDK releases.

**JDK 25 — fifth preview (snippet):**

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<Object>awaitAllSuccessfulOrThrow(),
        cf -> cf.withTimeout(Duration.ofSeconds(2)))) {
    var profile = scope.fork(() -> loadProfile());
    var orders = scope.fork(() -> loadOrders());
    scope.join();
    return combine(profile.get(), orders.get());
} catch (StructuredTaskScope.TimeoutException timeout) {
    throw new RequestDeadlineExceededException(timeout);
}
```

This is a **method pattern** requiring application symbols `loadProfile`, `loadOrders`, `combine`, and `RequestDeadlineExceededException`—**not a standalone compilable file**. On **JDK 25**, a scope timeout throws **`StructuredTaskScope.TimeoutException`**. Do not copy this `catch` directly onto JDK 27.

**JDK 27 — seventh preview (snippet):**

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

try (var scope = StructuredTaskScope.open(
        cf -> cf.withTimeout(Duration.ofSeconds(2)))) {
    var profile = scope.fork(() -> loadProfile());
    var orders = scope.fork(() -> loadOrders());
    scope.join();
    return combine(profile.get(), orders.get());
} catch (ExecutionException failed) {
    if (failed.getCause()
            instanceof StructuredTaskScope.CancelledByTimeoutException) {
        throw new RequestDeadlineExceededException(failed);
    }
    throw failed; // Never turn a backend failure into a timeout.
}
```

On **JDK 27**, `StructuredTaskScope.open(cf -> ...)` configures the default policy; a timeout throws **`ExecutionException`** with **`CancelledByTimeoutException` as its cause**, per JDK 27 Javadoc. Both snippets must be compiled on **their respective JDKs** with `--enable-preview`. Do not design public library APIs exposing preview exception types unless callers accept the upgrade cost.

**A scope deadline does not replace downstream timeouts.** Still configure `HttpClient.connectTimeout`, `HttpRequest.timeout`, JDBC query timeouts, RPC deadlines, and connection pool limits. If a backend client ignores interrupts, `close()` **still waits for subtasks**, so a scope timeout is **not an absolute hard kill**.

### 10.2. When Does the Clock Start?

In recent releases, scope timeouts **start when the scope is opened**, not when the first subtask calls `Thread.sleep`. This bounds both:

- Time spent forking/preparing before `join`.
- Time spent waiting for remaining results.

If the request already carries an API gateway deadline, compute the **remaining budget** on fan-out: `remaining = deadline - now`. Never start a fresh 5-second timeout at **every layer** and blow past the original SLA. Combine **time budgets** with tested cancellation paths.

### 10.3. Limiting Concurrent Calls to Scarce Data Sources

Virtual threads are cheaper than platform threads for waiting, yet **database connections**, **in-flight HTTP requests**, **API quotas**, **sockets/FDs**, and **memory** remain finite. A service with 50,000 concurrent virtual threads can overwhelm downstream dependencies without **backpressure**.

Example capping concurrent calls to a backend at **20**:

```java
import java.io.IOException;
import java.util.concurrent.Semaphore;

final class BackendGate {
    private static final Semaphore PERMITS =
            new Semaphore(20, true);

    static String load() throws IOException, InterruptedException {
        // acquire() responds to interruption if the task is cancelled.
        PERMITS.acquire();
        try {
            return performBlockingBackendCall();
        } finally {
            PERMITS.release(); // Always release after a successful acquire.
        }
    }

    private static String performBlockingBackendCall()
            throws IOException, InterruptedException {
        Thread.sleep(120);
        return "ok";
    }
}
```

This is valid Java simulating I/O; replace `performBlockingBackendCall` with a timeout-bounded HTTP/JDBC call. **Never** release a permit if `acquire` is interrupted **before obtaining the permit**. Real systems also need:

- **Bounded ingress/queues**: avoid millions of requests queued on a semaphore in memory.
- **Rate limiting** for requests/second, distinct from in-flight concurrency limits.
- **Properly sized connection pools** and HTTP/JDBC clients with explicit timeout policies.
- **Per-backend circuit breakers**/bulkheads to fail fast when a dependency is overloaded.
- **Metrics**: queue wait, active permits, in-flight I/O, timeouts, retries, and p95/p99 errors.

**Do not turn `Semaphore(20)` into 20 reused virtual threads.** It guards a **critical resource**, while tasks and structured scopes are still created per request.

### 10.4. Retries Must Respect Cancellation and Side Effects

Never retry unconditionally when `join()` fails. For idempotent reads, bounded retries with backoff/jitter may fit within the remaining budget. For **payments, emails, or order creation**, an interrupted thread **does not prove the remote transaction was cancelled**; retrying without an **idempotency key** can duplicate side effects. Every retry must fit **within the request deadline**, follow an explicit policy, and stop immediately if the request is cancelled.

## 11. Moving from `Thread.sleep` to Real HTTP I/O

In practice, fetch methods typically use Java's standard HTTP Client introduced in JDK 11:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

// Assume CLIENT is created once and reused across the service:
private static final HttpClient CLIENT = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .build();

static String fetchOrders(URI ordersEndpoint)
        throws IOException, InterruptedException {
    String requestId = REQUEST.get().requestId();
    var request = HttpRequest.newBuilder(ordersEndpoint)
            .timeout(Duration.ofSeconds(2))
            .header("X-Request-ID", requestId)
            .GET()
            .build();
    var response = CLIENT.send(
            request, HttpResponse.BodyHandlers.ofString());
    if (response.statusCode() != 200) {
        throw new IOException("Orders service status "
                + response.statusCode());
    }
    return response.body();
}
```

This is a **snippet**, assuming `REQUEST` and `RequestContext` as in `IntegratedIoDemo` and a trusted configured endpoint. In production code, **reuse `HttpClient`**, enforce connect/read/request deadlines, bound response body size, validate content type/schema, and enforce **TLS/certificate validation**. Never pass raw user-supplied URIs into the HTTP client (SSRF risk); never forward trust-bearing tenant/token headers without proper downstream authentication.

`HttpClient.send` is a synchronous I/O call suitable for **virtual threads**. While waiting on the network, a virtual thread can typically **unmount from its carrier**, freeing the carrier for other work. However, remote servers do not automatically know a request was cancelled inside your JVM; upon cancellation, side effects and state depend on the protocol, client, and backend. Do not rewrite `send` to `sendAsync` solely to look "more reactive": synchronous style on virtual threads fits structured fan-out cleanly.

### 11.1. HTTP Client and Request Context Serve Different Purposes

`REQUEST.get()` supplies the **request ID** to logs and outbound headers **within the same JVM and structured subtasks**. It **does not magically propagate `ScopedValue` across the network** or establish tracing context on the remote server. Downstream must **parse and validate** protocol headers (e.g., W3C Trace Context) and establish its own ingress context.

`HttpClient` is a connection/network resource, whereas `StructuredTaskScope` manages *a single request's calls*. Reusing `HttpClient` across requests is usually right; avoid creating and tearing down a new client inside every subtask before connections can be reused.

## 12. Exercise Extension: Real Loopback HTTP Without External Services

`Thread.sleep` in the opening example only **simulates wait time**. To exercise real network I/O without hitting external websites, start a **local HTTP server on `127.0.0.1`** using the standard JDK `jdk.httpserver` module and have virtual threads in a structured scope call it via `java.net.http.HttpClient`.

Create **`LoopbackHttpFanOut.java`**:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.StructuredTaskScope;

public final class LoopbackHttpFanOut {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    // Simulated HTTP backend in the same JVM, bound strictly to loopback.
    private static void serve(HttpExchange exchange) throws IOException {
        try {
            String trace = exchange.getRequestHeaders()
                    .getFirst("X-Request-ID");
            if (!"req-loopback".equals(trace)) {
                exchange.sendResponseHeaders(400, -1);
                return;
            }

            String body = switch (exchange.getRequestURI().getPath()) {
                case "/profile" -> "profile-ok";
                case "/orders" -> "orders-12";
                case "/recommendation" -> "recommendation-java";
                default -> null;
            };
            if (body == null) {
                exchange.sendResponseHeaders(404, -1);
                return;
            }

            // Simulated service processing before sending real response.
            try {
                Thread.sleep(120);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                exchange.sendResponseHeaders(503, -1);
                return;
            }

            byte[] data = body.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Content-Type", "text/plain; charset=UTF-8");
            exchange.sendResponseHeaders(200, data.length);
            try (var output = exchange.getResponseBody()) {
                output.write(data);
            }
        } finally {
            exchange.close();
        }
    }

    private static String fetch(
            HttpClient client, URI base, String path)
            throws IOException, InterruptedException {
        String traceId = TRACE.get();
        HttpRequest request = HttpRequest
                .newBuilder(base.resolve(path))
                .timeout(Duration.ofSeconds(2))
                .header("X-Request-ID", traceId)
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (response.statusCode() != 200) {
            throw new IOException("Backend " + path
                    + " status " + response.statusCode());
        }
        return response.body();
    }

    public static void main(String[] args) throws Exception {
        // Local test server only; port 0 selects an available ephemeral port.
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        ExecutorService backendWorkers =
                Executors.newVirtualThreadPerTaskExecutor();
        server.createContext("/", LoopbackHttpFanOut::serve);
        server.setExecutor(backendWorkers);
        server.start();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .build()) {
            URI base = URI.create("http://127.0.0.1:"
                    + server.getAddress().getPort() + "/");

            String result = ScopedValue
                    .where(TRACE, "req-loopback")
                    .call(() -> {
                        try (var scope = StructuredTaskScope.open()) {
                            var profile = scope.fork(
                                    () -> fetch(client, base, "profile"));
                            var orders = scope.fork(
                                    () -> fetch(client, base, "orders"));
                            var suggestion = scope.fork(
                                    () -> fetch(client, base,
                                            "recommendation"));

                            scope.join();
                            return profile.get() + " | "
                                    + orders.get() + " | "
                                    + suggestion.get();
                        }
                    });

            System.out.println(result);
            if (!result.equals(
                    "profile-ok | orders-12 | recommendation-java")) {
                throw new AssertionError("Unexpected HTTP response");
            }
            if (TRACE.isBound()) {
                throw new AssertionError("Scoped value leaked");
            }
        } finally {
            server.stop(0);
            backendWorkers.close();
        }
    }
}
```

**Compile/run on JDK 25:**

```bash
javac --enable-preview --release 25 --add-modules jdk.httpserver LoopbackHttpFanOut.java
java --enable-preview --add-modules jdk.httpserver LoopbackHttpFanOut
```

**On JDK 27:** recompile using `javac --enable-preview --release 27 --add-modules jdk.httpserver LoopbackHttpFanOut.java` and run with `java --enable-preview --add-modules jdk.httpserver LoopbackHttpFanOut`.

Output:

```text
profile-ok | orders-12 | recommendation-java
```

**Explanation:**

- `HttpServer` binds to **`127.0.0.1`** and **port 0** (OS picks a free port), requiring no Internet access or API tokens. If local firewall/OS policies block loopback binds, configure the test environment accordingly; never bind an unauthenticated mock to `0.0.0.0`.
- The server uses `Executors.newVirtualThreadPerTaskExecutor()` for I/O handlers. Those handlers **do not inherit `TRACE`** from the client side in the same JVM: context arrives via the **HTTP header**, not protocol-crossing `ScopedValue` inheritance.
- The client uses **one `StructuredTaskScope`** wrapping three concurrent outbound HTTP calls; `TRACE.get()` works in each child via scope inheritance. The echo mock performs no real user authentication.
- `HttpRequest.timeout` is set per request (2 seconds); it is **separate** from structured scope timeouts. If any backend returns non-200, that subtask throws `IOException` and the default scope cancels sibling calls.
- Server, HTTP client, and executor are all closed in `finally`/`try-with-resources`. Never leave mock servers running after a test.

### Loopback Extension Exercises

1. Have `"/orders"` return **503** and verify the entire request fails; do not assemble the remaining two results as a success.
2. Make one handler sleep **3 seconds** to trigger `HttpRequest.timeout(Duration.ofSeconds(2))`; observe the exception type and scope impact.
3. Run two concurrent requests with **different request IDs**, update the mock to record headers, and confirm the two trace IDs never mix.
4. Add a `Semaphore` in `fetch` to cap in-flight calls to the mock backend; fire many frontend requests and measure active calls.
5. Log a correlation ID, while ensuring you **never** log tokens or sensitive bodies in traces.

**Note:** `jdk.httpserver` is a **JDK-specific module** convenient for loopback experiments; it does not turn your app into a production web server. Real systems need a production HTTP server/framework, HTTPS, authentication, rate limiting, request size caps, mTLS/network policies, and monitoring.

## 13. Runtime Observability: Logs, Thread Dumps, JFR, and Metrics

Because a JVM can hold huge numbers of virtual threads, **never** assume "thread count = platform thread count" or rely on `Thread.getAllStackTraces()` as your primary tool to inspect all virtual threads. Oracle provides **`jcmd` thread dumps** and **Java Flight Recorder (JFR)** for observability.

### 13.1. Thread Dumps Including Virtual Threads and Structured Scopes

While the application is running, locate its Java PID with `jcmd -l` under the same machine/user permissions. Capture a dump:

```bash
jcmd -l
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

**`<PID>` is a placeholder**—substitute the actual PID without angle brackets. You can export `-format=plain` for plain text, though `json` is easier for tooling; write to a permitted path.

Per [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html), a JSON thread dump reflects the **scope/thread hierarchy** when scopes and thread names are configured appropriately. A dump is a **point-in-time snapshot**, not a full historical trace; tasks sleeping only 180–280 ms may finish before you run the command. When testing dumps, add a sufficiently long simulated I/O wait **in a test environment**.

**Never capture continuous full thread dumps in production**: large dumps consume I/O/memory and may expose stack paths, request/thread names, or sensitive metadata. Enforce proper access controls and retention.

### 13.2. JFR Events Related to Virtual Threads

JFR helps uncover scheduler/resource bottlenecks and pinning. Oracle JDK 25/27 documents these events:

| JFR event | Meaning | Default / notes |
|---|---|---|
| `jdk.VirtualThreadStart` | Virtual thread started. | **Disabled by default** because frequency can be very high. |
| `jdk.VirtualThreadEnd` | Virtual thread ended. | **Disabled by default**; enable only when investigating. |
| `jdk.VirtualThreadPinned` | Virtual thread pinned its carrier longer than threshold. | **Enabled** by default with ~**20 ms** threshold in Oracle's default profile. |
| `jdk.VirtualThreadSubmitFailed` | Failure submitting/unparking a virtual thread, possibly under resource pressure. | **Enabled** by default in the corresponding JFR profile. |

Capture a recording under an approved observability workflow, e.g., a single run:

```bash
java --enable-preview -XX:StartFlightRecording=filename=io-demo.jfr,dumponexit=true,settings=profile IntegratedIoDemo

jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed io-demo.jfr
```

**This syntax targets JDK 25/27 after compiling with that matching JDK.** Not seeing `VirtualThreadStart/End` events is not an error: those two are **disabled by default**, requiring a custom JFR config or JDK Mission Control to enable. Likewise, seeing zero `VirtualThreadPinned` events does not prove every JNI/FFM/native path is risk-free; test real workloads and thresholds.

### 13.3. Java 24-Specific Impact: `synchronized` and Pinning

On **JDK 21–23**, common advice recommended replacing `synchronized` on certain I/O paths to prevent virtual threads from *pinning* carriers. **JDK 24's JEP 491** reworked monitor synchronization so virtual threads **can unmount while waiting inside `synchronized` blocks/methods**. Current guidance:

- **Do not** refactor `synchronized` to `ReentrantLock` solely because an old article claims "virtual threads always pin on monitors." Choose locks based on correctness, contention, and workload.
- Pinning sources **still exist** in certain **native/foreign calls or JVM runtime conditions**; inspect with JFR and profilers.
- Even without pinning, **holding a lock across long remote I/O** still causes logical contention and stalls. JEP 491 does **not** make long-held locks good design.

### 13.4. Metrics Needed in a Real Service

| Group | Metric / trace | Why |
|---|---|---|
| **Request** | Total latency, p50/p95/p99, deadline exceeded, status per route. | Measure real SLAs rather than `Thread.sleep` numbers. |
| **Fan-out** | Subtasks forked, success/failure/cancel counts, per-backend durations. | Spot which backend failed the request and confirm cancellation took effect. |
| **Downstream I/O** | Connect timeouts, request timeouts, in-flight/queue waits, HTTP statuses, DB pool utilization. | Millions of virtual threads do not make backends infinite. |
| **Backpressure** | Available semaphore permits, wait time, rejected requests, queue depth. | Shed or shape load before memory/FDs run out. |
| **Runtime** | Carrier utilization, native pinning, JFR submit failures, CPU, heap/RSS, GC. | Distinguish JVM resource starvation from backend overload. |
| **Context** | Correlation ID, request ID, verified tenant identifier; trace spans. | Follow fan-out without logging excessive secrets/PII. |

**Prevent cardinality explosion:** request IDs are typically unique and **must not be used as high-cardinality metric labels**. Put them in traces/logs with appropriate retention, while keeping metric labels bounded (backend name, status class, error category). Tenant IDs can also be high-cardinality or sensitive depending on your system.

## 14. Common Mistakes When Combining the Three APIs

| Anti-pattern | Why is it wrong? | Better approach |
|---|---|---|
| Using `newFixedThreadPool(10)` and calling it a virtual-thread pool. | It creates a **platform-thread pool** by default; no virtual threads. | Use virtual-thread-per-task where appropriate; cap downstream via `Semaphore`/connection pools. |
| Spawning virtual threads and forgetting `join`/`close`. | Tasks outlive the request, errors get lost, memory/connections leak. | `StructuredTaskScope` with `try-with-resources`, `fork`, then `join`. |
| Calling `Subtask.get()` before `join()`. | Not `Future.get()`; task may not have finished or succeeded. | Succeed `join` → `Subtask.get()`. |
| Calling `fork` after `join` or from a non-owner thread. | Violates `StructuredTaskScope` ownership rules. | Owner coordinates fork/join; open nested scopes when needed. |
| Enabling preview at compile time but forgetting at runtime. | JVM rejects preview class/API usage. | `javac --enable-preview --release N`, `java --enable-preview` on JDK N. |
| Running JDK 25 preview classes directly on JDK 27. | Preview bytecode/APIs bind to a single release. | Recompile for **JDK 27** and update changed APIs. |
| Copying `StructuredTaskScope.ShutdownOnFailure` from JDK 24 to JDK 27. | The preview API was redesigned in JDK 25 around `open()`/`Joiner`. | Use current JDK APIs rather than outdated tutorials. |
| Catching `StructuredTaskScope.FailedException` on JDK 27. | JDK 27 default `join` throws **checked `ExecutionException`**. | Map errors per version; preserve cause chains. |
| Opening a scope **before** binding `ScopedValue`, then forking inside the binding. | Bindings are captured at `open`; risks structure violations. | Wrap the scope **inside** `ScopedValue.where(...)`. |
| Assuming any virtual thread automatically inherits `ScopedValue`. | No general inheritance for unstructured standalone threads. | Use scope fork inheritance, or bind explicitly inside executor tasks. |
| Binding a mutable `HashMap` and letting three tasks mutate it. | `ScopedValue` scopes the binding, not object thread safety. | Immutable request records; return per-task results and combine in owner. |
| Swallowing `InterruptedException` and retrying forever. | Breaks cancellation; `close` may hang indefinitely. | Exit promptly and propagate interrupt; clean up in `finally`. |
| Retrying a side-effecting POST after cancellation. | Remote server may have committed before interruption arrived. | Use idempotency keys, state reconciliation, and vetted retry policies. |
| Launching a million virtual threads with zero backpressure. | DB pools, memory, FDs, CPU, and external APIs remain finite. | Bound queues/ingress, semaphores/rate limits/circuit breakers, timeouts. |
| Treating request ID/tenant from `ScopedValue` as authenticated. | Context propagation does not verify user identity or permissions. | Populate context at verified ingress; enforce tenant/resource authorization. |
| Running one `Thread.sleep` test and claiming "virtual threads are N× faster." | Sleep models waiting only, omitting network/CPU/GC/pool contention. | Benchmark real load, multiple samples, p95/p99, and resource usage. |

### Two Checks When Performance Does Not Improve

**CPU-bound case:** Three CPU-heavy tasks using virtual threads **do not create extra CPU cores**. Structured Concurrency still helps lifecycle and error handling, yet throughput depends on CPU and algorithms.

**Backend-limited case:** 10,000 virtual threads waiting on a 20-connection DB pool **do not make the database execute 10,000 queries concurrently**. The bottleneck is quota allocation, queueing, indexes, batching, caching, and backend capacity—not virtual thread count.

## 15. Test Matrix, Checklists, and Extension Exercises

### 15.1. Acceptance Matrix Against Requirements

| Scenario | How to verify | Pass condition |
|---|---|---|
| **Success fan-out** | Run `IntegratedIoDemo`. | Dashboard has profile/orders/recommendation matching each tenant. |
| **Real virtual threads** | Inspect `virtual=true` in all three tasks per request. | Subtasks of `StructuredTaskScope.open()` default to virtual threads. |
| **No context leaks** | Run requests A/B concurrently. | No `tenant-b` in `req-a` output and vice versa. |
| **Binding revoked** | Check `REQUEST.isBound()` after `handle`/main. | `false` when no outer binding exists. |
| **Required source failure** | Run `CancellationDemo`. | Root cause `IOException`, sibling interrupted, scope closes after tasks finish. |
| **Non-cooperative task** | Test a task ignoring interruption in an isolated lab. | **Do not assume timeout hard-kills**; observe `close` waits, fix underlying I/O stack. |
| **Valid partial fallback** | Only recommendation backend returns 503. | Approved fallback returned; profile/orders remain mandatory. |
| **Real HTTP I/O** | Run `LoopbackHttpFanOut`. | Three HTTP calls return expected bodies offline; client/server closed cleanly. |
| **HTTP status failure** | Return 503 from one endpoint. | Scope fails; never publish a success response missing required data. |
| **Request timeout** | Server delays longer than `HttpRequest.timeout`. | Explicit timeout/cancellation; no hang in test case. |
| **Backpressure** | Cap at `Semaphore(20)` under high load. | At most 20 calls hold permits simultaneously; measure queue wait/reject policy. |
| **Untrusted context** | Client spoofs tenant/user in request. | Ingress auth and data-layer boundary reject unauthorized access. |
| **Correct preview release** | Compile independently on JDK 25 and 27. | Both builds run with `--enable-preview`; never mix preview class files across releases. |
| **Performance evaluation** | Benchmark 1/10/100/1000 requests in target environment. | Collect p95/p99, active requests, backend saturation, memory/GC, and error budgets. |

### 15.2. Checklist Before Moving from Demo to Service

- [ ] **Pick a supported JDK**: use JDK 25 LTS or a tested current JDK, noting `StructuredTaskScope` remains **preview** and assessing API-change tolerance.
- [ ] **Build config** and test pipelines pass `--enable-preview` at **both compile and runtime**; preview classes are rebuilt per release.
- [ ] Each request has its **own scope**, and all `fork`/`join`/`close` calls stay on the owner thread.
- [ ] Subtasks return **separate immutable results**, never mutating shared maps/contexts without synchronization.
- [ ] **`ScopedValue` binding wraps `StructuredTaskScope`**; no mutable static tenant/session context.
- [ ] Context carries identity from **verified authentication**; repositories/queries still enforce tenant isolation.
- [ ] Every downstream I/O call has timeouts; the scope enforces a **request deadline** using the target JDK's API.
- [ ] Waiting tasks **cooperate with interruption**; never swallow interrupts and block `close` forever.
- [ ] Side-effecting operations use **idempotency/transaction reconciliation**, never blindly retrying after cancel.
- [ ] Apply **backpressure/bulkheads/connection limits**; never treat virtual threads as throttling.
- [ ] Collect per-backend latency/error metrics and request-ID logs/traces without leaking secrets or creating unbounded label cardinality.
- [ ] Test **success, failure, timeout, cancellation, context isolation, and cross-tenant authorization**.
- [ ] Maintain a rollback/feature-flag plan for the preview Structured Concurrency API if multi-JDK compatibility is required.

### 15.3. Architecture Modification Exercises

**Exercise A — Add a required `inventory` source.** Create `record Inventory(int available)`, add a `scope.fork` call, and add the field to `Dashboard`. Ensure `scope.join()` runs after **all subtasks are forked** and read `get()` only on success.

**Exercise B — Make recommendations optional.** Allow `recommendation` to throw `IOException`. Place fallback handling inside that subtask without swallowing `InterruptedException`. Verify a profile failure still fails the whole request.

**Exercise C — 800 ms deadline.** Add a scope timeout matching your **JDK 25** or **JDK 27** version. Distinguish timeout errors from backend 503 errors; HTTP responses should map **gateway timeout** vs. **bad gateway/service unavailable** per API design.

**Exercise D — Backpressure.** Cap concurrent Orders service calls at 15. Send 100 concurrent requests and measure **permit wait time**, active in-flight I/O, p95, and rejected requests under overload—not merely total virtual thread count.

**Exercise E — Trace propagation.** Use loopback HTTP with distinct `X-Request-ID`s across 20 concurrent requests. Verify request IDs never mix across structured subtasks, and validate the header on the server before setting server-side context.

**Exercise F — Subtask ignoring interrupts.** In an isolated test only, simulate an uncooperative wait. Explain why `join` can fail promptly while `close` still waits; propose I/O timeouts, driver upgrades, or process isolation instead of `Thread.stop`.

**Exercise G — Upgrading JDK 25 → 27.** Recompile both versions from source, migrate `StructuredTaskScope.FailedException` handling to **`ExecutionException`**, and update `Joiner`/configuration overloads as needed. Never run JDK 25 preview classes on JDK 27.

### 15.4. Self-Assessment Questions

1. In which JDK did virtual threads become **final**? What did JDK 24 change regarding pinning with `synchronized`?
2. Which preview round was `ScopedValue` in JDK 24? In which JDK did it standardize?
3. Why does `StructuredTaskScope` still require `--enable-preview` on JDK 27? Can you copy JDK 24's `ShutdownOnFailure` code directly?
4. After `scope.fork`, why must you not call `Subtask.get()` like `Future.get()` to wait for completion?
5. What does a normal return from `scope.join()` mean under the default all-required policy?
6. Why can `scope.close()` block for a long time even after `join()` reports a failure or timeout?
7. Why must `StructuredTaskScope` be opened **inside** `ScopedValue.where(...).call(...)`?
8. Does a virtual thread spawned via `Thread.startVirtualThread` automatically inherit the caller's `ScopedValue`?
9. If a `ScopedValue` holds a mutable `HashMap`, is it thread-safe for three subtasks to mutate it concurrently?
10. Why does context propagation **not** replace authentication, authorization, and tenant isolation?
11. If an optional recommendation call fails, should you put the fallback inside the subtask or catch all scope errors?
12. Does an `IOException` from an HTTP call guarantee the server produced no side effects?
13. What does `Semaphore(20)` provide that virtual threads/`StructuredTaskScope` do not provide automatically?
14. Do JDK 25 and JDK 27 throw the same **exception type** when default `StructuredTaskScope.join()` fails?
15. If a `jcmd` dump shows no virtual threads, does that prove the app does not use virtual threads?
16. After JEP 491, is it fine to hold a monitor lock across slow network calls indefinitely without checking contention?
17. When `HttpClient.send` is interrupted, does that guarantee the remote backend rolled back?
18. In `LoopbackHttpFanOut`, do HTTP handlers automatically inherit the client's `TRACE` inside the same JVM?
19. If p99 is slow while JVM CPU is idle, which backend metrics should you check?
20. Which steps prevent JDK 25 preview binaries from being accidentally deployed onto JDK 27?

### 15.5. Guided Answers

| Question group | Key points |
|---|---|
| **1–3** | JDK 21 finalized virtual threads; JDK 24 JEP 491 improved pinning; `ScopedValue` final in JDK 25; Structured Concurrency still preview in JDK 27. |
| **4–6** | `fork` returns a handle; `join` coordinates results/errors; `get` only after success; `close` waits for subtasks even on cancellation. |
| **7–10** | Bind before open to capture/inherit; standalone threads lack guaranteed inheritance; bound objects should be immutable; authorization is separate. |
| **11–13** | Optional fallback in the subtask without swallowing interrupts; cancellation does not roll back I/O; semaphore throttles backend resource usage. |
| **14–16** | JDK 25 `FailedException` vs. JDK 27 `ExecutionException`; thread dump is a point-in-time snapshot; reducing pinning does not eliminate lock contention. |
| **17–20** | Network cancellation may arrive late; HTTP headers are protocol data, not `ScopedValue` inheritance; inspect downstream/queues; recompile preview code per release. |

## 16. Official References and Summary

### Java Virtual Threads

- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads **finalized in JDK 21**, thread-per-request model, do not pool virtual threads to throttle load.
- [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): JDK 24 resolves pinning caused by `synchronized`; still evaluate blocking native/foreign operations.
- [Oracle — Virtual Threads, JDK 25](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): thread factories, virtual-thread-per-task executor, JFR events, and `jcmd`.
- [Oracle — Virtual Threads, JDK 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): current runtime/diagnostics guidance, thread dumps, and scheduler/poller diagnostics.

### Structured Concurrency — Distinguishing Preview Generations

- [OpenJDK — JEP 499: Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): **JDK 24** status, using `ShutdownOnFailure`/`ShutdownOnSuccess` from that era.
- [OpenJDK — JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): **JDK 25**, moved to `StructuredTaskScope.open` factories and `Joiner`.
- [OpenJDK — JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): further refinements in **JDK 26**.
- [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): **JDK 27**, updated policy/exception contracts; still preview.
- [Oracle — `StructuredTaskScope`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`/`fork`/`join`/`get`/`close`, `FailedException`, timeouts, and inheritance.
- [Oracle — `StructuredTaskScope.Joiner`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `awaitAllSuccessfulOrThrow`, `anySuccessfulResultOrThrow`, and result policies.
- [Oracle — Structured Concurrency Developer Guide, JDK 25](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): sample patterns, subtask structure, and JFR/thread dumps.
- [Oracle — `StructuredTaskScope`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): **`ExecutionException` on default join failure**, `CancelledByTimeoutException`, and configuration overloads.
- [Oracle — `StructuredTaskScope.Joiner`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): result/exception type parameters and JDK 27 joiner factories.
- [Oracle — Structured Concurrency Developer Guide, JDK 27](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): inheritance, scope hierarchy, and observability in the current release.

### Scoped Values — Stable API Since JDK 25

- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): **JDK 24** status for module historical context.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506): `ScopedValue` API **standardized in JDK 25**.
- [Oracle — `java.lang.ScopedValue`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): `where`, `call`, `run`, `get`, `isBound`, rebinding, and structured subtask inheritance.
- [Oracle — `java.lang.ScopedValue`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): confirming the finalized API continues unchanged on current JDKs.

### HTTP I/O, Observability, and Deployment

- [Oracle — `java.net.http.HttpClient`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): synchronous `send`, connect timeout, client reuse, and lifecycle.
- [Oracle — `java.net.http.HttpRequest`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpRequest.html): per-request timeout and headers.
- [Oracle — `com.sun.net.httpserver.HttpServer`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): lightweight loopback HTTP server for exercises.
- [Oracle — `Semaphore`, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): throttling concurrency per resource/backend.
- [Oracle — `jcmd` Command, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `Thread.dump_to_file` and thread/scheduler diagnostics.
- [Oracle — JDK Flight Recorder, JDK 25](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-api-programmers-guide.html): JFR configuration and event recording.
- [Oracle — Java 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): confirms Structured Concurrency **seventh preview** in Java 27.

### Summary to Remember

**Virtual threads** excel at many **blocking I/O** operations, without replacing backend resource limits. **`StructuredTaskScope`** binds subtasks **belonging to one request** to `fork → join → get → close`, coordinates failure/cancellation, and ensures the owner never leaves the scope before subtasks terminate. **`ScopedValue`** passes immutable request context along a **dynamic scope** and is inherited by structured children, yet does not provide authorization or cross-HTTP context propagation on its own.

On **JDK 25 LTS / 27**, virtual threads and `ScopedValue` are **standard features**; **`StructuredTaskScope` remains preview** and changed **exception/Joiner APIs across releases**, so you must recompile with `--enable-preview --release N` and handle errors according to the **actual target JDK N**. Before moving to production, combine **request/backend timeouts, interrupt cooperation, connection limits, backpressure, resource cleanup, tracing, tenant authorization, and failure/cancel tests**. A working happy-path fan-out demo alone never proves a system is scalable, secure, or SLA-stable.
