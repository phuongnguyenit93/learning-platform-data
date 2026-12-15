# Distinguishing Structured Binding Inheritance from Arbitrary Executor Execution

> **Chapter:** ScopedValue Applications  
> **Scope:** `JAVA_VERSION_JAVA25` — using Java 25 capabilities still relevant in modern Java development, particularly `ScopedValue` for passing context within an execution scope, combined with virtual threads, concurrent tasks, observability, and multi-layered application design.  
> **Objective:** Distinguish **binding inheritance via `StructuredTaskScope.fork`** from submitting tasks to an arbitrary `Executor`/`ExecutorService`; understand when context is automatically inherited, when it must be captured and explicitly rebound, and how to prevent context leakage in thread pools.
>
> **Current status note:** `ScopedValue` is finalized in JDK 25 (JEP 506). `StructuredTaskScope` remains preview in JDK 25 (Fifth Preview) and remains preview in JDK 27 (Seventh Preview). This lesson uses JDK 25 syntax to accurately illustrate Java 25; when running on JDK 27, verify against JDK 27's own preview API.

A request may traverse multiple layers: HTTP controller, service, repository, adapter. `ScopedValue` lets deeper methods read `requestId` or `tenantId` without passing parameters through every method. For synchronous calls on the same thread, the binding remains in effect within the opened dynamic scope.

Complexity arises when a method offloads work to another thread. A `StructuredTaskScope` is designed to manage a group of subtasks whose lifetimes lie within the parent task's scope; active bindings are **captured when opening the scope** and **inherited by threads created via `fork`**. An ordinary `ExecutorService` may execute tasks on pre-existing pooled threads outside that task tree; it **does not automatically inherit `ScopedValue` bindings** simply because `submit` was called inside a scope.

## 1. Grasp Three Rules Before Writing Code

| Rule | Result | Why |
|---|---|---|
| `ScopedValue` bindings are **per-thread** | `KEY.get()` reads the binding of the currently executing thread | Bindings are not global variables shared across all threads |
| `StructuredTaskScope.open()` then `scope.fork(...)` | Subtasks created by the scope **inherit bindings captured when the scope opened** | The scope creates and manages parent/child relationships and awaits subtask completion |
| Arbitrary `Executor.execute/submit(...)` | No guarantee that bindings are passed to workers | The executor does not commit to the task being a child thread of the current scope |

Distinguish the two scenarios:

```mermaid
flowchart TD
    A[Parent thread has REQUEST_ID bound] --> B{How task is created}
    B --> C[StructuredTaskScope.open]
    C --> D[scope.fork]
    D --> E[Child thread inside scope]
    E --> F[Inherits captured binding]
    B --> G[executor.submit / execute]
    G --> H[Executor worker thread]
    H --> I[Does not auto-inherit binding]
    I --> J[To have context: capture + rebind explicitly]
```

**Important condition:** with structured inheritance, the scope must be opened **while the binding to propagate is active**. If the scope is opened while unbound and the key is bound afterward before `fork`, the runtime may detect a structure violation; never rely on accidental ordering to expect children to receive a new value.

## 2. How Are Bindings Inherited in StructuredTaskScope?

`StructuredTaskScope` models a parent task split into related subtasks. Threads spawned by `scope.fork` reside within the scope's bounds; `join` awaits results according to the scope's policy, and `close` ensures threads in the scope have finished before the parent thread proceeds past the closing boundary.

When `StructuredTaskScope` is opened, it captures active `ScopedValue` bindings. These bindings are inherited by threads executing subtasks. This solves a lifetime problem: an outer `ScopedValue.where(...).run/call` cannot exit normally while a child task is still using an inherited binding, because the scope must wait for child tasks to complete on close.

```mermaid
sequenceDiagram
    participant P as Parent thread
    participant Scope as StructuredTaskScope
    participant C1 as Child thread 1
    participant C2 as Child thread 2
    P->>P: ScopedValue.where(REQUEST, ctx)
    P->>Scope: open() captures current bindings
    P->>Scope: fork(task 1)
    Scope->>C1: create child + inherit binding
    P->>Scope: fork(task 2)
    Scope->>C2: create child + inherit binding
    C1->>C1: REQUEST.get() = ctx
    C2->>C2: REQUEST.get() = ctx
    P->>Scope: join()
    C1-->>Scope: complete
    C2-->>Scope: complete
    Scope-->>P: joined; close waits for children
    P->>P: leave outer scope; binding restored
```

The example below illustrates the `StructuredTaskScope` API in **JDK 25**. `ScopedValue` is finalized, but `StructuredTaskScope` is preview, so **any file using `StructuredTaskScope` must enable preview** at both compile time and runtime.

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;

public class StructuredInheritanceDemo {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static String loadProfile() {
        return "profile for " + REQUEST_ID.get();
    }

    private static String loadOrders() {
        return "orders for " + REQUEST_ID.get();
    }

    static List<String> loadDashboard(String requestId)
            throws Exception {

        return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
            // Scope opens while REQUEST_ID is already bound.
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(
                        StructuredInheritanceDemo::loadProfile);
                var orders = scope.fork(
                        StructuredInheritanceDemo::loadOrders);

                // Wait for subtasks under the default policy.
                scope.join();

                return List.of(profile.get(), orders.get());
            }
        });
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadDashboard("req-2501"));
    }
}
```

Compile and run with JDK 25:

```bash
javac --release 25 --enable-preview StructuredInheritanceDemo.java
java --enable-preview StructuredInheritanceDemo
```

Illustrative output:

```text
[profile for req-2501, orders for req-2501]
```

Both methods running in child threads read the same `REQUEST_ID` without receiving the request ID as a parameter. Subtasks are managed by the scope; the outer `call` returns only after try-with-resources closes the scope and child tasks finish.

### Why Open the Scope Inside the Binding?

Correct ordering:

```java
ScopedValue.where(REQUEST_ID, "req-2501").run(() -> {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> loadProfile());
        scope.join();
    }
});
```

Do not invert the order:

```java
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(REQUEST_ID, "req-2501").run(() -> {
        scope.fork(() -> loadProfile());
    });
    scope.join();
}
```

In the second snippet, the scope captures bindings **before** `REQUEST_ID` is bound. When `fork` observes a different binding set than when the scope was opened, structural checks can throw `StructureViolationException` (preview API). This is a lifetime safeguard, not a random error to work around with retries.

### Not Every Thread Created Inside the Block Inherits

Even when inside a `StructuredTaskScope`, only threads created via **`scope.fork(...)`** belonging to that task scope relationship receive bindings via structured inheritance. A `new Thread(...)` or `executor.submit(...)` placed alongside `scope.fork(...)` does not automatically become a child of the scope.

## 3. StructuredTaskScope Is Still Preview in Java 25

Keep the status of the two features separate:

| Component | JDK 25 | JDK 27 as of 27/11/2026 |
|---|---|---|
| `ScopedValue` / JEP 506 | **Final** | Remains an official API |
| `StructuredTaskScope` | **Fifth Preview** (JEP 505) | **Seventh Preview** (JEP 533) |
| `scope.fork` inheritance | Present in preview `StructuredTaskScope` | Still documented in preview API |
| Compiling/running with `StructuredTaskScope` | Requires `--enable-preview` with release 25 | Requires `--enable-preview` with release 27; API may have changed |
| Choice for libraries/apps needing multi-year API stability | `ScopedValue` can be used standalone | Do not assume `StructuredTaskScope` is final just because a newer JDK exists |

**JDK 25 commands** in this lesson serve as version-pinned examples:

```bash
javac --release 25 --enable-preview StructuredInheritanceDemo.java
java --enable-preview StructuredInheritanceDemo
```

If a project upgrades to JDK 27, use the JDK 27 compiler/runtime, enable preview for release 27, and update sources per the current Javadoc/JEP:

```bash
javac --release 27 --enable-preview StructuredInheritanceDemo.java
java --enable-preview StructuredInheritanceDemo
```

This only shows **how to pass the preview flag**; it does not guarantee JDK 25 preview source compiles unmodified on JDK 27. In JDK 27, `StructuredTaskScope` continued evolving its generic/result/exception and joiner APIs. Always read the target JDK 27 Javadoc before migrating code.

**No preview flag is needed for standalone `ScopedValue`.** If a class uses only `ScopedValue.where(...).run/call`, `get`, `isBound`, and `orElse` without referencing preview APIs, it compiles and runs as standard Java 25 code.

## 4. Why Does ExecutorService Not Automatically Inherit?

An `Executor` simply accepts a `Runnable`/`Callable` and decides **where and when** to run it. It makes no promise that the task runs on a child thread newly created by the submitting thread. `ExecutorService` commonly reuses worker threads; those workers may have been created beforehand and later serve thousands of tasks from different requests.

Consider this scenario:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static boolean workerHasRequestContext(ExecutorService pool)
        throws Exception {

    return ScopedValue.where(REQUEST_ID, "req-2502").call(() -> {
        Future<Boolean> result =
                pool.submit(REQUEST_ID::isBound);

        return result.get();
    });
}
```

When `pool.submit` executes, the current thread has `REQUEST_ID` bound. However, `pool` may dispatch the task onto another worker thread. That worker is outside a structured task scope, so the typical output is:

```text
false
```

Replacing the method reference with `REQUEST_ID.get()` causes the unbound worker to throw `NoSuchElementException`. That is the intended behavior of per-thread bindings.

**A very common bug:**

```java
ScopedValue.where(REQUEST_ID, "req-2502").run(() -> {
    executor.submit(() -> handle(REQUEST_ID.get()));
});
```

`run` only wraps the `submit` call itself. Once `submit` returns, the outer binding may exit while the task is still queued. It is not a context-capture mechanism for the worker.

### An Executor That Creates Virtual Threads Does Not Automatically Become a Structured Scope

`Executors.newVirtualThreadPerTaskExecutor()` creates a virtual thread per task, yet it is still an executor API. Tasks are not forked via `StructuredTaskScope`, so there is no guarantee of inheriting the submitting thread's `ScopedValue` bindings. **Virtual threads** are a thread type; **structured concurrency** is a model managing parent/child relationships and lifetimes. The two concepts are related but not synonymous.

### Be Careful with CompletableFuture as Well

`CompletableFuture.supplyAsync(...)` defaults to the common pool or a supplied executor. The API does not promise to capture `ScopedValue` context from the submitting thread. Non-async continuations may run on whichever thread completed the previous stage; thus they may occasionally observe a binding if still on the same thread, which must never be treated as a propagation contract. For `thenApplyAsync`/`supplyAsync`, explicitly use an executor wrapped to capture and rebind context when needed.

## 5. How to Propagate Context Explicitly Across an Executor

When dispatching tasks through an arbitrary executor, the clear pattern is:

1. **Capture** the immutable context on the bound thread at submission time.
2. Submit the wrapped task to the executor.
3. On the worker thread, establish a fresh binding with `ScopedValue.where(KEY, snapshot).run/call`.
4. When the task completes, the worker's scope automatically restores its prior binding, even if the task throws an exception.

You neither need nor want to force a worker thread to act as a child of the parent scope. This is an **independent dynamic scope on the worker**, carrying explicitly passed data.

### 5.1. Creating a Context Record and Wrapper API

File `RequestContext.java`:

```java
import java.util.Objects;
import java.util.concurrent.Executor;

public final class RequestContext {

    private static final ScopedValue<Context> CURRENT =
            ScopedValue.newInstance();

    private RequestContext() {
    }

    public record Context(String requestId, String tenantId) {
        public Context {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");

            if (requestId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException(
                        "requestId and tenantId must not be blank");
            }
        }
    }

    // Call only at a trusted entry point after verifying context.
    public static void runWith(Context context, Runnable operation) {
        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(operation, "operation");
        ScopedValue.where(CURRENT, context).run(operation);
    }

    public static String requestId() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException("Request context missing")
        ).requestId();
    }

    public static String tenantId() {
        return CURRENT.orElseThrow(
                () -> new IllegalStateException("Request context missing")
        ).tenantId();
    }

    public static boolean isBound() {
        return CURRENT.isBound();
    }

    // Call this method while the current thread already has a bound context.
    public static Executor propagating(Executor delegate) {
        Objects.requireNonNull(delegate, "delegate");

        return command -> {
            Context snapshot = CURRENT.orElseThrow(
                    () -> new IllegalStateException(
                            "Cannot submit without request context")
            );

            delegate.execute(() ->
                    ScopedValue.where(CURRENT, snapshot).run(command)
            );
        };
    }
}
```

`CURRENT` is private; callers can bind only via `runWith` and read via accessors. In a real application, `runWith` must be called only after request/tenant identity is verified. Never take an untrusted header, bind it directly, and treat `ScopedValue` as an authorization mechanism.

Record `Context` holds two immutable `String`s, making it safe to share across threads. If a context contains a `Map`/`List` or mutable objects, make defensive copies / immutable snapshots or ensure proper synchronization before sharing.

### 5.2. Using the Wrapper with CompletableFuture

File `ExecutorPropagationDemo.java`:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;

public class ExecutorPropagationDemo {

    public static void main(String[] args) {
        var context = new RequestContext.Context(
                "req-2503", "tenant-a");

        try (var pool = Executors.newFixedThreadPool(2)) {
            RequestContext.runWith(context, () -> {
                Executor requestExecutor =
                        RequestContext.propagating(pool);

                var tenant = CompletableFuture.supplyAsync(
                        RequestContext::tenantId,
                        requestExecutor
                );

                var requestId = CompletableFuture.supplyAsync(
                        RequestContext::requestId,
                        requestExecutor
                );

                System.out.println(tenant.join());
                System.out.println(requestId.join());
            });
        }
    }
}
```

Output:

```text
tenant-a
req-2503
```

`RequestContext.propagating(pool)` creates an `Executor` wrapper. Each time `execute` is invoked, the wrapper captures the active context on the submitting thread and rebinds it inside the task running on the pool. When the task finishes, `run` automatically restores the worker's binding; subsequent tasks never pick up the prior request's context.

`ExecutorService` is closed via try-with-resources (available since Java 19). In production applications, choose shutdown/timeout policies aligned with application lifecycle rather than creating a new thread pool per request.

### 5.3. When Using Callable/Future

The same principle applies to a `Callable` returning a result:

```java
static <T> Future<T> submitWithContext(
        ExecutorService delegate,
        Callable<T> task) {

    Context snapshot = RequestContext.currentSnapshot();

    return delegate.submit(() ->
            ScopedValue.where(CURRENT, snapshot).call(task::call)
    );
}
```

This is an **illustrative API snippet**; in a real design, provide `currentSnapshot()` and the binder inside the key-owning class, or a wrapper with key access. Never make the key public just so external code can bind it directly.

## 6. Comparing Execution Models

| Way of Running Task | Auto-Inherits ScopedValue? | How to Have Context |
|---|---|---|
| Synchronous method call on same thread | **Yes**, because the same thread is inside the dynamic scope | No wrapper needed |
| `StructuredTaskScope.fork` | **Yes**, bindings captured when opening scope are inherited by subtasks | Open scope inside the binding |
| `new Thread(...)` | No | Capture value and bind inside the new thread |
| `Thread.startVirtualThread(...)` | Not automatic | Capture value and bind inside the virtual thread |
| `ExecutorService.submit` | Not automatic | Capture/rebind wrapper per task |
| `newVirtualThreadPerTaskExecutor` | Not automatic merely because it uses virtual threads | Wrapper or dedicated propagation mechanism |
| `CompletableFuture.supplyAsync` | Not guaranteed | Pass the wrapped executor to the async overload |
| `ForkJoinPool.commonPool()` | Not automatic | Avoid the common pool for tasks needing context without a wrapper |
| Message broker / HTTP / RPC to another process | No JVM inheritance | Inject/extract protocol metadata, then rebind at consumer after verification |

**Note:** an executor might run a task directly on the calling thread (e.g., a direct executor), in which case the task sees the binding because it is still on the same thread. However, the general `Executor` contract does not guarantee this; design code for the case where the task runs on a different worker.

## 7. Capturing Context at the Right Time and Scope

Capture **on submission**, not once when constructing the thread pool:

```java
Executor requestExecutor = RequestContext.propagating(pool);
```

The wrapper in Section 5 takes a snapshot each time `execute` is called, allowing the same pool to serve multiple requests with distinct contexts:

```java
RequestContext.runWith(contextA, () -> {
    requestExecutor.execute(() -> log(RequestContext.tenantId()));
});

RequestContext.runWith(contextB, () -> {
    requestExecutor.execute(() -> log(RequestContext.tenantId()));
});
```

The first task observes `tenant-A`; the second observes `tenant-B`. Even if the underlying physical worker is identical, each task gets an independent binding and its scope is restored on completion.

**Do not do the following:**

- Capture one context at startup and reuse it for every task.
- Read context from a mutable global field or static variable that can be overwritten across requests.
- Set a binding manually on a worker and forget to restore it.
- Stuff the full security principal/token into the context simply because tasks can read it.
- Use a snapshot after the request has expired if business rules forbid continuing with stale permissions.

### The Wrapper Scope Must Enclose the Entire Task

Correct:

```java
delegate.execute(() ->
    ScopedValue.where(CURRENT, snapshot).run(command)
);
```

Incorrect:

```java
ScopedValue.where(CURRENT, snapshot).run(() ->
    delegate.execute(command)
);
```

The wrong approach only binds on the submitting thread during the `execute` call; the worker still lacks any binding. Placing `run` inside the `Runnable` executed by the executor creates the scope on the right thread.

## 8. Lifetime Boundaries, Errors, and Pool Reuse

A major advantage of `ScopedValue` is that bindings end automatically when `run`/`call` exits—normally or via an exception. When wrapped for a thread pool, this protects workers from leaking one request's context into the next task.

```java
delegate.execute(() -> {
    ScopedValue.where(CURRENT, snapshot).run(() -> {
        processRequest();
        // If processRequest throws an exception,
        // the binding is still restored when run exits.
    });
});
```

Do not confuse restoring **bindings** with rolling back side effects. If a task already wrote to a database, sent an email, or mutated a shared object before throwing an exception, `ScopedValue` does not undo those actions. Transactions, retries, and compensation require their own mechanisms.

### Handling Cancelled Tasks

If a task is cancelled/interrupted, task code should respect interruption and exit promptly. Once the task finishes, the scope binding restores automatically. If a task ignores interrupts and keeps running, its context stays bound until the task actually exits; therefore design bounded timeouts and cancellation.

With `StructuredTaskScope`, `close` waits for child threads in the scope to complete. An unresponsive subtask ignoring interruption can prolong closing the scope. That is a lifetime guarantee, not a `ScopedValue` bug.

### Values Must Be Immutable or Synchronized

`ScopedValue` shares **references**; it does not copy objects. If `Context` holds a mutable list and two child tasks modify it concurrently, you still have a race condition. Use records with immutable fields, immutable/defensively copied collections, or proper synchronization. This applies equally to structured inheritance and explicit executor propagation.

## 9. Extending to Message Brokers and Other Services

`ScopedValue` inheritance exists only within supported JVM/thread boundaries. When publishing a message to Kafka/RabbitMQ, making an HTTP/gRPC call to another service, or writing a task to a persistent queue, there is no live parent thread to inherit bindings from.

A consumer should follow this lifecycle:

```mermaid
flowchart TD
    A[Producer with active request context] --> B[Select metadata to propagate]
    B --> C[Attach correlation / trace context to message headers]
    C --> D[Broker / network boundary]
    D --> E[Consumer receives message]
    E --> F[Validate source and right to use metadata]
    F --> G[Bind fresh ScopedValue in consumer task]
    G --> H[Process business logic]
    H --> I[Exit scope, binding restored]
```

Serialize only genuinely required data: correlation ID, verified tenant identifier, or standard trace propagation headers. Never serialize raw bearer tokens, session objects, or full security contexts. The consumer must verify tenant/authorization using the receiving service's own mechanisms; message headers are not self-authenticating evidence.

For tracing, use OpenTelemetry/Micrometer propagation for trace headers. Never assume `ScopedValue` replaces `traceparent` or MDC. These mechanisms can coexist, each with distinct ownership and semantics.

## 10. Troubleshooting Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| Parent sees value, pool worker reports unbound | Executor does not auto-inherit | Capture and rebind inside the worker |
| Task runs after outer `run` has already exited | Only `submit` was wrapped in the binding | Move binding inside the task execution wrapper |
| Scope subtask does not see binding | `StructuredTaskScope` opened outside the binding | Open scope after the binding is active |
| `StructureViolationException` on `fork` | Current bindings differ from those captured when scope opened | Keep bindings stable from open to fork; nest scopes in proper order |
| First task works, next task reads stale tenant | Manual thread-local/mutable worker state or wrapper fails to bind per task | Capture on each submit and use `run` for auto-restoration |
| `CompletableFuture` sometimes has context, sometimes loses it | Continuations execute on varying threads | Supply the wrapped executor to async stages needing context |
| Virtual thread lacks value | Confusing virtual threads with `StructuredTaskScope` children | Pass context explicitly or fork via a structured scope |
| Task has context, yet data mutates unexpectedly | Bound object is mutable and shared | Use immutable snapshots or synchronization |
| Stale tenant data remains in use after request ends | Background task outlives context authorization | Define post-request task policies and re-validate permissions |
| `StructuredTaskScope` fails to compile | Preview API disabled or target API changed | Enable preview for exact release; update to target Javadoc |
| Final `ScopedValue` still demands preview flag | Source still references `StructuredTaskScope` or other preview APIs | Separate finalized code from preview code; enable preview only where needed |

## 11. Choosing an Architecture by Goal

| Goal | Preferred Choice | Rationale |
|---|---|---|
| Multiple synchronous methods need the same request metadata | Final `ScopedValue` with `run`/`call` | Avoids parameter plumbing across layers; explicit lifetime |
| Split a request into related subtasks that must join/cancel together | `StructuredTaskScope` if preview is acceptable | Provides inheritance, lifetime management, and structured cancellation |
| Submit tasks to a shared pool with independent lifecycles | Capture/rebind executor wrapper | Context is propagated explicitly for each specific task |
| Execute async stages of `CompletableFuture` | Context-aware `Executor` | Avoids relying on common pool or continuation threads |
| Job outlives request or is persisted for later execution | Create a fresh job context with only required metadata | Avoids keeping old request scopes/privileges alive longer than intended |
| Cross-broker / cross-service communication | Protocol propagation + consumer-side bind | In-JVM scoped bindings do not cross the network |
| Application requires 100% finalized APIs | `ScopedValue` + explicit executor propagation | Zero dependency on preview `StructuredTaskScope` |

**Practical decision:** `ScopedValue` can be adopted as a finalized API for one-way bindings; inheritance through `StructuredTaskScope` is valuable yet remains a preview API in JDK 27. If preview features are not permitted, use an executor wrapper with explicit capture/rebind or pass context via parameters at task boundaries.

## 12. Hands-On Exercises

**Scenario:** a multi-tenant application has `RequestContext(requestId, tenantId)`. An HTTP request synchronously calls `OrderService` and then launches two concurrent reads: `ProfileService` and `InvoiceService`.

### Exercise A — Structured Inheritance (JDK 25 Preview)

1. Bind `RequestContext` at the HTTP entry point after authentication.
2. Open `StructuredTaskScope` inside the binding.
3. Fork two subtasks that read `RequestContext.tenantId` without passing the tenant as a parameter.
4. Join and aggregate results.
5. Make one subtask fail, verify how the scope handles failure/cancellation, and confirm the outer binding is restored.

### Exercise B — Arbitrary Executor

1. Use `Executors.newFixedThreadPool(2)`.
2. Inside a request scope, submit `RequestContext.isBound` directly and record the result.
3. Observe that workers do not automatically receive bindings.
4. Wrap the executor using `RequestContext.propagating`.
5. Submit two consecutive requests with different tenants; confirm each task reads the tenant from its respective submission.
6. Have one task throw an exception, then submit another task to verify the worker retains no stale context.

### Exercise C — CompletableFuture

1. Call `CompletableFuture.supplyAsync` on the common pool and verify there is no context guarantee.
2. Pass the context-aware executor to the async overload.
3. Use `thenApplyAsync` with the same executor if the subsequent stage also needs context.
4. Explain why non-async `thenApply` may run on the thread that completed the stage and is not a reliable propagation mechanism.

### Exercise D — JDK Upgrade

1. Run the `StructuredTaskScope` sample with JDK 25 and `--enable-preview`.
2. Check JDK 27 release notes/Javadoc: `StructuredTaskScope` remains preview (Seventh Preview).
3. Update the source to match the JDK 27 API and build with `--release 27 --enable-preview`.
4. Maintain a test covering the finalized `ScopedValue` logic without preview flags to ensure context logic does not accidentally depend on preview APIs.

**Passing criteria:** clearly explain which bindings are captured when, which threads receive them, why pools do not auto-inherit, how to rebind safely, and why the scope must finish before the outer binding is restored.

## 13. Code Review Checklist

- [ ] `ScopedValue` key is stably owned; value is minimal and immutable.
- [ ] Structured scope is opened inside the binding that subtasks must inherit.
- [ ] Only `scope.fork` is treated as a child task with structured inheritance.
- [ ] Never assume `new Thread`, virtual-thread executors, or arbitrary pools auto-inherit.
- [ ] Executor wrapper captures context **on every submission**.
- [ ] Worker binding is opened inside the task, not merely around the `submit` call.
- [ ] Exceptions/cancellation still result in binding restoration.
- [ ] No mutable context is shared without synchronization.
- [ ] Tenant/security context is not kept longer than its valid authorization.
- [ ] Message/network boundaries have dedicated protocol propagation and validation.
- [ ] `StructuredTaskScope` is recognized as preview per target JDK, with matching flags and source.
- [ ] Test two consecutive requests on the same pool to catch context leakage.

## 14. Official Documentation

1. [Java SE 25 — ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): per-thread binding, limited inheritance, capture on `StructuredTaskScope` creation, immutability/synchronization.
2. [Java SE 25 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `fork`, `join`, `close`, binding inheritance, and JDK 25 preview status.
3. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): finalized `ScopedValue` API in JDK 25 and one-way data transmission.
4. [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): status and design of `StructuredTaskScope` in JDK 25.
5. [Java SE 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): preview status and inheritance semantics in JDK 27.
6. [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): API evolution in JDK 27.
7. [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirming Structured Concurrency remains preview in JDK 27.
8. [Java SE 25 — ExecutorService API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): task execution contracts and executor lifecycles.

**Key takeaway:** Structured inheritance occurs only when a binding is active upon opening `StructuredTaskScope` and tasks are spawned via `fork` within that scope. An arbitrary executor has no binding-inheritance contract; capture an immutable context at submission time and rebind inside the task. Finalized `ScopedValue` requires no preview flags, whereas `StructuredTaskScope` remains preview in JDK 27, so weigh version and API churn carefully before choosing it as a production foundation.
