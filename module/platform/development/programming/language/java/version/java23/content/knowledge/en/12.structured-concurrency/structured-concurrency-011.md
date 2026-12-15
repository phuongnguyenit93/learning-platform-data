# Relationship with ScopedValue and Virtual Threads

`ScopedValue`, virtual threads, and structured concurrency solve three related parts of a concurrent task. `ScopedValue` passes context along a dynamic scope without adding parameters to every method; virtual threads provide lightweight threads for tasks that frequently wait on I/O; `StructuredTaskScope` groups subtasks into a unit with explicit lifecycle, outcome, and cancellation rules.

When used together, the parent thread binds context using `ScopedValue`, opens `StructuredTaskScope` within that exact binding extent, and then forks subtasks. Each subtask typically runs on a virtual thread and inherits the bindings captured by the scope. Consequently, code inside subtasks can read the same request context without passing context through every function call.

## 1. API Status in Modern Java

The three features have different histories and statuses:

| Feature | JEP | Stable Version / Current Status |
| --- | --- | --- |
| Virtual Threads | JEP 444 | Stable since JDK 21 |
| Scoped Values | JEP 506 | Stable since JDK 25 |
| Structured Concurrency | JEP 533, JEP 543 | JDK 27: seventh preview; JDK 28: finalized via JEP 543 and available in JDK 28 Early Access |

Structured Concurrency went through two incubator rounds in JDK 19–20 and seven preview rounds in JDK 21–27. JDK 27 is the most recent GA release at the time of writing and still requires enabling preview for `StructuredTaskScope`. JEP 543 has been integrated into JDK 28 to make the API official without preview; however, JDK 28 is still an Early Access build, not yet a GA release.

| Version | JEP | Structured Concurrency Status |
| --- | --- | --- |
| JDK 19 | JEP 428 | First Incubator |
| JDK 20 | JEP 437 | Second Incubator |
| JDK 21 | JEP 453 | First Preview |
| JDK 22 | JEP 462 | Second Preview |
| JDK 23 | JEP 480 | Third Preview |
| JDK 24 | JEP 499 | Fourth Preview |
| JDK 25 | JEP 505 | Fifth Preview |
| JDK 26 | JEP 525 | Sixth Preview |
| JDK 27 | JEP 533 | Seventh Preview |
| JDK 28 | JEP 543 | Finalizes API; currently in Early Access |

With JDK 27, `--enable-preview` must be enabled at both compile time and runtime when using `StructuredTaskScope`. With JDK 28 Early Access containing JEP 543, you can compile and run the finalized API without enabling preview. `ScopedValue` and virtual threads are already stable, so those two APIs themselves do not need preview flags.

## 2. Role of Each Component

| Component | Responsibility | Commonly Used APIs |
| --- | --- | --- |
| `ScopedValue<T>` | Passes request context, user identity, tenant, or correlation ID along a dynamic scope | `newInstance()`, `where()`, `get()` |
| Virtual thread | Runs an independent task with lower resource overhead than a platform thread | `Thread.ofVirtual()`, `Executors.newVirtualThreadPerTaskExecutor()` |
| `StructuredTaskScope` | Manages a group of subtasks, waits for results, propagates cancellation, and bounds lifetimes | `open()`, `fork()`, `join()`, `close()` |

`StructuredTaskScope` creates one virtual thread per `fork` call by default. A different `ThreadFactory` can be configured if threads need to be named or thread creation needs customization. A scope does not make code run faster in terms of CPU; it provides task management structure and uses virtual threads by default to scale to many tasks that frequently wait on I/O.

## 3. How ScopedValue Is Propagated to Subtasks

Binding inheritance happens in a specific order:

1. The parent thread binds one or more keys via `ScopedValue.where(key, value)`.
2. While the binding is active, the parent thread opens `StructuredTaskScope`.
3. When the scope is opened, it captures the `ScopedValue` bindings currently active on the parent thread.
4. On each `fork(...)`, the scope creates a thread for the subtask. By default, that thread is a virtual thread and inherits the captured bindings.
5. Code running inside the subtask can call `KEY.get()` to read the inherited value.
6. `join()` waits for results according to the scope's policy; `close()` ensures child threads have terminated before control leaves the scope.

```mermaid
flowchart TD
    A[Parent thread] --> B[ScopedValue.where REQUEST = context]
    B --> C[StructuredTaskScope.open]
    C --> D[Capture current bindings]
    D --> E[fork task A]
    D --> F[fork task B]
    E --> G[Virtual thread A inherits context]
    F --> H[Virtual thread B inherits context]
    G --> I[REQUEST.get]
    H --> J[REQUEST.get]
    I --> K[join and process results]
    J --> K
    K --> L[close: wait for tasks to finish]
```

The crucial point is that the scope captures bindings **when the scope is opened**. Active bindings at `fork` time must match the captured bindings. If the scope is opened first and bindings are changed before forking, `fork` may throw `StructureViolationException`. Therefore, open the scope inside the `run(...)` or `call(...)` that binds the context.

## 4. Example: Splitting a Request into Two Subtasks

A dashboard page needs to load a user profile and permissions. Both operations need the same `RequestContext`, yet we do not want to add a context parameter to every method in the call chain.

```java
import java.util.Set;
import java.util.concurrent.StructuredTaskScope;

public final class DashboardService {

    record RequestContext(String requestId, String tenantId) { }
    record UserProfile(String displayName) { }
    record Permissions(Set<String> roles) { }
    record Dashboard(UserProfile profile, Permissions permissions) { }

    private static final ScopedValue<RequestContext> REQUEST =
        ScopedValue.newInstance();

    static Dashboard loadDashboard(RequestContext context) throws Exception {
        return ScopedValue.where(REQUEST, context).call(() -> {
            // Scope is opened while REQUEST is already bound.
            try (var scope = StructuredTaskScope.open()) {
                var profileTask = scope.fork(DashboardService::loadProfile);
                var permissionsTask = scope.fork(DashboardService::loadPermissions);

                // Wait for both tasks to succeed or handle failure under the default policy.
                scope.join();

                return new Dashboard(profileTask.get(), permissionsTask.get());
            }
        });
    }

    private static UserProfile loadProfile() {
        RequestContext context = REQUEST.get();
        return new UserProfile("User from tenant " + context.tenantId());
    }

    private static Permissions loadPermissions() {
        RequestContext context = REQUEST.get();
        return new Permissions(Set.of("read:" + context.tenantId()));
    }
}
```

In this example:

- `REQUEST` is a stable key, declared `private static final`.
- `ScopedValue.where(REQUEST, context).call(...)` binds the context for the duration of the lambda execution.
- `StructuredTaskScope.open()` is called inside the binding, so the scope captures the exact request context.
- The two `fork(...)` calls create two virtual threads by default. Each thread inherits the `REQUEST` binding.
- `loadProfile()` and `loadPermissions()` call `REQUEST.get()` directly without taking context as a parameter.
- `join()` waits for results; then `get()` retrieves results from the successfully completed subtasks.
- When exiting the `try` block, `close()` waits for all subtasks to finish. After `call(...)` completes, the `REQUEST` binding is restored or returned to its unbound state.

The example uses the `StructuredTaskScope.open()` and `Joiner` API of modern JDK releases. Examples from old previews using public constructors or `ShutdownOnFailure`/`ShutdownOnSuccess` classes are not the API patterns to use for JDK 27/28.

## 5. Why Must the Scope Be Opened After Binding Context?

The scope captures bindings when created to guarantee that the parent thread does not exit the dynamic scope while child threads still need to read that value. The JDK checks the current bindings on fork to prevent a subtask from receiving a binding about to be restored.

Correct pattern:

```java
// Assume REQUEST and context are already declared in the enclosing class.
ScopedValue.where(REQUEST, context).run(() -> {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> use(REQUEST.get()));
        scope.join();
    }
});
```

Structurally incorrect pattern:

```java
// Assume REQUEST, context, and use(...) are already declared in the enclosing class.
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(REQUEST, context).run(() ->
        scope.fork(() -> use(REQUEST.get()))
    );
    scope.join();
}
```

In the second pattern, the scope is opened while `REQUEST` is unbound. By the time of `fork`, the current binding differs from the binding captured by the scope; forking may throw `StructureViolationException`. Moreover, the `run(...)` lambda finishes before `join()` runs, so the binding has already gone out of scope. Keep the entire lifecycle of the scope inside the dynamic scope of `ScopedValue`.

## 6. Inheritance Scope and Rebinding in Subtasks

Bindings are inherited down a structured task tree, not just one level. If a subtask opens another `StructuredTaskScope`, the nested scope captures the current bindings of that subtask, including bindings inherited from the parent thread.

A subtask can also rebind a key for a specific processing segment:

```java
// Inside DashboardService from the previous example; REQUEST is already declared.
private static void processTenant(RequestContext parentContext) {
    var childContext = new RequestContext(
        parentContext.requestId(), "tenant-preview"
    );

    ScopedValue.where(REQUEST, childContext).run(() -> {
        // REQUEST.get() returns childContext within this block.
        processTenantData(REQUEST.get());
    });

    // After run(...), the binding inherited from the parent thread is restored.
}
```

Rebinding only changes the value within the executing thread's dynamic scope. Child threads forked from another scope inherit the bindings captured when that scope opened. Do not rebind on the parent thread after opening a scope and expect already-forked subtasks to automatically pick up the new value.

## 7. Do Not Confuse ScopedValue Inheritance with Arbitrary Virtual Thread Creation

A virtual thread is a type of `Thread`; it does not automatically create a structured parent-child relationship between tasks. `Thread.ofVirtual().start(...)` and `Executors.newVirtualThreadPerTaskExecutor()` run tasks on virtual threads, but do not provide the `fork`/`join`/`close` guarantees of `StructuredTaskScope`.

In particular, do not assume an arbitrarily created virtual thread or a task submitted to an executor will automatically inherit the submitting thread's `ScopedValue` bindings. The `Thread` API has separate rules for `InheritableThreadLocal`; that is not the `ScopedValue` inheritance mechanism. `ScopedValue` inheritance is guaranteed when `StructuredTaskScope` captures bindings at scope open and propagates them to forked subtasks.

If using an executor or spawning an independent thread, pass the context as an explicit parameter, or rebind the value inside the child task itself:

```java
// In a class having key REQUEST and method processRequest().
RequestContext captured = REQUEST.get();

Thread.ofVirtual().start(() ->
    ScopedValue.where(REQUEST, captured).run(() -> processRequest())
);
```

This example explicitly captures the context on the parent thread and rebinds it inside the new virtual thread. However, it still does not automatically provide waiting, error aggregation, and group cancellation policies. If tasks have a parent-child relationship and must finish together, `StructuredTaskScope` expresses that relationship much more clearly.

## 8. Cancellation, Failures, and Virtual Thread Lifecycle

With the default `StructuredTaskScope.open()`:

- `join()` waits for subtasks to complete.
- If all subtasks succeed, `join()` returns normally.
- If one subtask fails, the scope cancels remaining subtasks and `join()` throws `ExecutionException` with one subtask's error as its cause.
- When the `try` block exits, `close()` waits until child threads have finished before the parent thread proceeds.
- If the parent thread is interrupted while in `join()`, `join()` throws `InterruptedException`.

Cancellation typically sends an interrupt to threads running subtasks. Therefore, subtask code must respond to interrupts and exit early. A task stuck in an uninterruptible call can cause `close()` to wait for a very long time, or even indefinitely.

You can use `Joiner` to select a different policy, such as taking the first successful result or collecting all successful results. A scope timeout can be configured via `withTimeout(...)`; timing out cancels incomplete subtasks and is surfaced via `CancelledByTimeoutException` in the failure outcome of `join()`.

## 9. ScopedValue Data Must Be Safe for Sharing

`ScopedValue` bounds the lifetime and scope of a reference binding. It does not copy objects, nor does it make objects immutable. When multiple virtual threads read the same inherited value, use an immutable object such as a `record`, or synchronize all access if the object must be mutable.

The `RequestContext` example in this article is a record with `String` components, making it suitable for read-only sharing. Avoid binding a mutable context object and letting multiple subtasks modify its fields concurrently without synchronization.

Keys are also capabilities to read values. Restrict key access using `private static final` and provide purposeful accessor methods if other packages need the context. Do not expose keys more broadly than necessary.

## 10. Which Workloads Fit Virtual Threads?

Virtual threads are most useful for applications with many concurrent tasks that spend most of their time waiting on I/O, such as calling HTTP services, querying databases, or reading/writing sockets. When a virtual thread blocks on a supported I/O operation, the runtime can park it and use the carrier thread for another virtual thread.

Virtual threads do not make a CPU-bound computation run faster. If each subtask performs mostly long computations, the number of concurrent tasks still needs to be bounded to CPU capacity. Do not spawn millions of CPU-bound tasks just because virtual threads are lightweight.

Structured concurrency organizes lifecycles and failure policies; virtual threads scale I/O-waiting tasks; ScopedValue propagates context across the task tree. The three features complement each other without replacing one another's roles.

## 11. Configuration by Target JDK

### JDK 27 — Structured Concurrency Is Still Preview

JDK 27 ships JEP 533, the seventh preview. Preview must be enabled in both steps:

```bash
javac --enable-preview --release 27 -d out DashboardService.java
java --enable-preview -cp out DashboardService
```

### JDK 28 Early Access — API Has Been Finalized

JEP 543 finalizes Structured Concurrency in JDK 28 without changing the API relative to JDK 27's seventh preview. On JDK 28 Early Access builds with JEP 543 integrated, omit `--enable-preview`:

```bash
javac --release 28 -d out DashboardService.java
java -cp out DashboardService
```

JDK 28 is still Early Access at the time of writing, so check build status and release schedule before selecting it as a production runtime. If deploying on JDK 27 GA, `StructuredTaskScope` remains subject to JDK 27's preview status.

## 12. Common Design Mistakes

- **Opening a scope before binding ScopedValue:** the scope captures bindings too early; `fork` may detect different bindings and throw `StructureViolationException`.
- **Assuming every virtual thread automatically receives context:** rely only on `StructuredTaskScope`'s inheritance mechanism; for standalone threads/executors, pass or bind context explicitly.
- **Exiting a binding before the scope closes:** subtasks may still be running when the parent binding ends. Place the scope completely inside `run(...)` or `call(...)`.
- **Binding a mutable object and mutating it concurrently:** ScopedValue only shares a reference; use immutable objects or synchronize access.
- **Ignoring interrupts:** subtasks unresponsive to interrupts can keep the scope open for a long time during cancellation or closing.
- **Using virtual threads for unbounded CPU-bound computation:** virtual threads increase concurrency for I/O-waiting tasks, not the number of CPU cores.
- **Using StructuredTaskScope APIs from very old previews:** use `StructuredTaskScope.open(...)`, `fork`, `join`, and `Joiner` of JDK 27/28; constructors and `ShutdownOnFailure`/`ShutdownOnSuccess` belong to the old API form.
- **Using `--enable-preview` on JDK 28 for StructuredTaskScope:** JEP 543 finalized the API in JDK 28; the preview flag is no longer needed for this API on JDK 28.

## 13. Process for Designing a Context-Aware Task Group

1. Identify the context to share and create a `private static final ScopedValue<Context>` key.
2. Use a record or immutable object to represent the context.
3. Bind the context at the request boundary with `ScopedValue.where(key, value)`.
4. Open `StructuredTaskScope` inside the binding so the scope captures the proper context.
5. Fork each independent operation; by default each subtask runs on a virtual thread and can read context via the key.
6. Choose a `Joiner` policy matching the requirement: all results, first successful result, or a custom policy.
7. Call `join()` and handle results/errors; ensure subtasks respond to interrupts.
8. Let `close()` finish before the binding terminates.
9. Select the target JDK and configure preview accurately: JDK 27 needs preview for StructuredTaskScope; JDK 28 with finalized JEP 543 does not need preview.

When coordinated properly, ScopedValue propagates context across calls and subtasks, virtual threads execute I/O-waiting tasks with high scalability, and StructuredTaskScope ensures the task group has its lifecycle, cancellation, and results managed together.

## References

- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — dynamic-scope binding and stable ScopedValue API since JDK 25.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — seventh preview, default virtual threads, ScopedValue inheritance, `fork`, `join`, `close`, and `Joiner`.
- [StructuredTaskScope — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — finalized API, ScopedValue inheritance, and current contract.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — finalizing Structured Concurrency in JDK 28.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — final preview in JDK 27.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — Scoped Values becoming a stable API in JDK 25.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — Virtual Threads stable in JDK 21.
- [Virtual Threads — Java SE 27 Guide](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — characteristics, creation, and use cases for virtual threads.
- [Thread — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/lang/Thread.html) — creating virtual threads and inheritance mechanisms on thread creation.
- [JDK 28 Release Schedule](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — JDK 28 release status.
