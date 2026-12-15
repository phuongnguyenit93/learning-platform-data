# Propagating ScopedValue Bindings to Child Tasks in a Structured Scope

> **Chapter:** Structured Concurrency  
> **Module:** `JAVA_VERSION_JAVA25` — exploring Java 25 capabilities still applicable in modern Java, in which `ScopedValue` is final while `StructuredTaskScope` in Java 25 remains preview.  
> **Goal:** Understand how a `ScopedValue` is inherited from a parent task to child tasks created by `StructuredTaskScope`; know when the scope captures bindings, the binding lifecycle, conditions for safe forking, and how to handle subtask failures or cancellations.

## 1. Problem: Multiple Child Tasks Need the Same Request Context

A request loading a profile page may need to call multiple services concurrently:

- Reading the user profile.
- Fetching the order list.
- Loading permissions or display settings.
- Writing logs and traces with the same `requestId`, `tenantId`, `userId`.

Deeply nested methods need to know the context to query the right tenant, write logs, or check policies. Passing each field through every method can make signatures verbose and force many intermediate layers to accept parameters solely to forward them.

`ScopedValue` solves one-way data passing within a dynamic scope. `StructuredTaskScope` organizes a group of subtasks into a single unit of work: the parent task forks subtasks, waits for results, and does not leave the scope before child threads have finished.

When combining both APIs, a `ScopedValue` binding established in the parent task can be inherited by threads executing subtasks forked in `StructuredTaskScope`. As a result, each subtask reads the same request context without passing it through every method call.

Typical example:

```text
HTTP request
  └─ bind RequestContext(requestId, tenantId, userId)
       └─ open StructuredTaskScope
            ├─ fork loadProfile()       ─┐
            ├─ fork loadOrders()        ─┼─ all read RequestContext
            └─ fork loadPermissions()   ─┘
       └─ join, retrieve results
  └─ close scope, end binding
```

The core point is that **bindings are inherited according to the task structure**, rather than every thread in the JVM automatically receiving the request context.

## 2. Structured Concurrency Organizes Subtask Lifecycles

With structured concurrency, a group of subtasks has clear start and end boundaries. A scope typically follows this sequence:

1. Open `StructuredTaskScope` in the parent task.
2. Call `fork(...)` to create subtasks running concurrently.
3. Call `join()` to wait for results according to the scope's policy.
4. Read results from subtasks that completed successfully.
5. Close the scope using `try`-with-resources.

In Java 25, `StructuredTaskScope.open()` creates a virtual thread for each subtask by default. The scope is owned by the thread that opened it; only the owner thread may call `fork`, `join`, and `close`. No further forking is allowed after joining.

`close()` ensures that threads created by the scope have finished before control leaves the `try` block. If a subtask fails under the default policy, the scope cancels remaining subtasks via interrupt; `join()` propagates the failure to the parent task. Subtasks must cooperate with interruption to finish quickly.

### 2.1. Why Does This Structure Matter for Context?

A bounded-scope binding is only safe if child threads using the binding finish before the parent binding expires. Structured concurrency provides that boundary: `close()` waits for child threads to finish before the parent task proceeds outside the scope.

If you manually spawn a thread and let it run after the parent method exits, the parent's binding may have already been restored or invalidated while the child thread still needs to read the context. `StructuredTaskScope` is designed to prevent a child's lifetime from exceeding the parent's lifetime.

### 2.2. Structured Concurrency Differs from Standard Executors

| Approach | Does the task group share a lifetime boundary? | Cancellation on subtask failure | Waits for child threads when leaving scope |
|---|---|---|---|
| `StructuredTaskScope` | Yes | Per `Joiner` policy | Yes |
| `ExecutorService` + `Future` | Not automatically | Caller must manage | Depends on shutdown/join implementation |
| `CompletableFuture` | Not automatically | Must design cancellation/exception chain | Not automatically |
| Creating `Thread` directly | No | Managed manually | Must join manually |

`ExecutorService`, `Future`, and `CompletableFuture` remain current APIs suitable for many systems. Structured concurrency is appropriate when tasks are parts of the same request or operation, can be grouped together, and need to finish together.

## 3. ScopedValue Is an Execution-Scoped Binding

`ScopedValue<T>` is a final API as of Java 25 via JEP 506. It provides a key allowing a caller to bind a value for the duration of executing an operation. Methods called directly or indirectly within that duration that have access to the key can read the value via `get()`.

Example:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void handleRequest() {
    ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
        serviceCall();
    });
}

static void serviceCall() {
    System.out.println(REQUEST_ID.get());
}
```

The binding exists only while the `run()` operation is executing. When the operation ends normally or with an exception, the binding is restored to its previous state. `ScopedValue` has no `set()` or `remove()`; the caller establishes a binding via `where(...)`, and the callee reads it via `get()`.

### 3.1. Bindings Are Per-Thread; Inheritance Is a Structured Case

By itself, a `ScopedValue` binding is tied to the current thread. When making synchronous method calls, methods in the call chain on the same thread can read the binding.

When using `StructuredTaskScope`, the API adds an inheritance rule:

- When opening the scope, the JVM captures active `ScopedValue` bindings on the owner thread.
- Threads created by `scope.fork(...)` inherit those captured bindings.
- Subtasks can call `REQUEST_CONTEXT.get()` to read the same value.
- When the scope closes, all subtasks must finish before the parent task leaves the binding scope.

This mechanism is directly supported by the JDK; there is no need to manually copy `ScopedValue` into each subtask.

### 3.2. Why Should an Immutable Context Be Used?

Values shared across multiple threads should be immutable objects, or all accesses to them must be properly synchronized. A record with immutable components is often a suitable choice:

```java
record RequestContext(
        String requestId,
        String tenantId,
        String userId) {
}
```

Records fix the field references, but only guarantee shallow immutability. If a record holds a `Map`, `List`, or mutable object, its internal contents can still be mutated. Use immutable collections, defensive copies, or proper synchronization.

Do not put an entire servlet request, session object, or mutable security context into a `ScopedValue` merely for convenience. Pass only small, necessary data whose lifetime does not exceed the operation.

## 4. Crucial Rule: Bind Before Opening the Scope

`StructuredTaskScope` captures active bindings **at the moment the scope is opened**. When `fork` is called, bindings on the owner thread must match the captured bindings.

Therefore, the correct order is:

```text
ScopedValue.where(context, value)
  └─ run/call
       └─ StructuredTaskScope.open()  ← captures binding here
            └─ fork()                 ← subtask inherits captured binding
            └─ join()
       └─ close()                     ← waits for all subtasks to finish
  └─ run/call ends                    ← binding is restored
```

If a scope is opened while a key is unbound, and the key is bound afterward before forking, the current binding will not match the scope's snapshot. The JDK detects the structural violation (`StructureViolationException` in the corresponding preview APIs) rather than silently propagating a context with an unclear lifecycle.

### 4.1. Correct Pattern

```java
ScopedValue.where(REQUEST_CONTEXT, context).run(() -> {
    try (var scope = StructuredTaskScope.open()) {
        var a = scope.fork(() -> serviceA());
        var b = scope.fork(() -> serviceB());

        scope.join();
        consume(a.get(), b.get());
    }
});
```

The binding is created before `open()`. The scope is closed inside `run()`, so subtasks complete before the binding ends.

### 4.2. Incorrect Pattern: Opening Scope First, Binding Later

```java
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(REQUEST_CONTEXT, context).run(() -> {
        scope.fork(() -> serviceA());
    });

    scope.join();
}
```

The scope already captured the key's state before binding. At `fork`, the current binding differs from the snapshot. This is a lifecycle ordering error, not a failure of the service inside the subtask.

### 4.3. Do Not Let the Scope Escape Outside `run()` or `call()`

Do not create a scope inside a binding and store the scope in a field to be closed elsewhere. Place `try`-with-resources inside the `ScopedValue` operation. If the operation finishes while the scope is still open, the runtime detects the invalid structure and may automatically close the scope and throw `StructureViolationException`.

## 5. JDK 25 Example: Request Context Inherited into Two Subtasks

The following example uses the JDK 25 `StructuredTaskScope` API. `ProfileService`, `OrderService`, and `Dashboard` are application domain types.

```java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

record RequestContext(
        String requestId,
        String tenantId,
        String userId) {}

record Profile(String userId, String displayName) {}
record Dashboard(Profile profile, java.util.List<Order> orders) {}

final class DashboardService {
    private static final ScopedValue<RequestContext> REQUEST_CONTEXT =
            ScopedValue.newInstance();

    private final ProfileService profileService;
    private final OrderService orderService;

    DashboardService(
            ProfileService profileService,
            OrderService orderService) {
        this.profileService = profileService;
        this.orderService = orderService;
    }

    Dashboard load(
            String requestId,
            String tenantId,
            String userId) throws Exception {

        var context = new RequestContext(requestId, tenantId, userId);

        return ScopedValue.where(REQUEST_CONTEXT, context).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var profileTask = scope.fork(() ->
                        profileService.load(
                                REQUEST_CONTEXT.get().userId()));

                var ordersTask = scope.fork(() ->
                        orderService.findByTenant(
                                REQUEST_CONTEXT.get().tenantId()));

                scope.join();

                return new Dashboard(
                        profileTask.get(),
                        ordersTask.get());
            }
        });
    }
}
```

Execution sequence:

1. `load(...)` creates a new `RequestContext` for the request.
2. `ScopedValue.where(...).call(...)` binds the context on the request-handling thread.
3. `StructuredTaskScope.open()` captures active bindings.
4. Two `fork(...)` calls create subtasks; child threads inherit the `REQUEST_CONTEXT` binding.
5. `profileService` and `orderService` read the same context via `REQUEST_CONTEXT.get()`.
6. `join()` waits for results per the default policy.
7. `get()` retrieves results after join succeeds.
8. `close()` waits for child threads to finish; afterward `call()` ends and the binding is restored.

Subtasks do not receive `RequestContext` via lambda parameters, yet they can still read it because the scope inherited the binding. Business parameters like `userId` can still be passed explicitly if they are dependencies that belong clearly in the API; `ScopedValue` should be reserved for cross-cutting context across many layers.

### 5.1. Running the Example on JDK 25

`StructuredTaskScope` is a preview API in JDK 25 via JEP 505. Therefore, the JDK 25 example requires enabling preview at both compile time and runtime:

```bash
javac --release 25 --enable-preview -d out src/DashboardService.java
java --enable-preview -cp out example.Main
```

Use JDK 25 to compile and run JDK 25 preview code. Do not assume you can compile JDK 25 preview code with a newer JDK just by adding `--release 25`; preview features are tied to the exact JDK version running the compiler.

`ScopedValue` itself is already final in Java 25 and needs no preview flag. The preview flag in the example is due to `StructuredTaskScope`, not `ScopedValue`.

## 6. Scope Captures Bindings and Checks Consistency on fork

When `StructuredTaskScope` is opened, the runtime captures a snapshot of active `ScopedValue` bindings on the owner thread. On every `fork(...)`, the runtime checks whether current bindings still match that snapshot.

This rule prevents a situation where a scope is opened in context A, yet a subtask inherits context B because the owner thread rebound in between.

```java
ScopedValue.where(CONTEXT, contextA).run(() -> {
    try (var scope = StructuredTaskScope.open()) {
        // Scope captured CONTEXT = contextA.

        // Fork here inherits contextA.
        scope.fork(() -> service.load(CONTEXT.get()));

        scope.join();
    }
});
```

If code binds `contextB` after the scope has opened and then calls `scope.fork(...)`, the binding at fork time no longer matches the snapshot. Java 25 preview may throw `StructureViolationException`. Open the scope inside the binding that subtasks need to inherit.

### 6.1. Do Not Open a Scope First and Bind Context Afterward

```java
try (var scope = StructuredTaskScope.open()) {
    ScopedValue.where(CONTEXT, contextA).run(() -> {
        // Do not use a scope opened before this binding.
        scope.fork(() -> service.load(CONTEXT.get()));
    });
}
```

The scope did not capture `contextA`, because the binding was established after the scope was opened. The fix is to place the entire `try`-with-resources inside the binding's `run()` or `call()`.

### 6.2. The Binding Must Remain Valid Until the Scope Closes

A subtask may read the binding throughout its runtime. Consequently, the `ScopedValue` operation must encompass all of `open`, `fork`, `join`, and `close`.

Do not return an open scope out of a lambda for another method to close later. If the scope escapes the dynamic scope that created the binding, the context's lifetime and child threads' lifetimes no longer align. The runtime has mechanisms to detect some structural violations and close open scopes, but applications should not rely on this recovery mechanism.

## 7. Nested Subtasks and Rebinding

A subtask can open another `StructuredTaskScope` of its own. Bindings that the subtask inherited from its parent will be captured when the child scope opens and continue propagating down to lower-level subtasks.

```mermaid
flowchart TD
    A["Request thread: bind RequestContext"] --> B["Level 1 scope: open"]
    B --> C["Subtask profile"]
    B --> D["Subtask orders"]
    C --> E["Level 2 scope: fork profile details"]
    D --> F["Level 2 scope: fork order lines"]
    E --> G["Child subtask inherits RequestContext"]
    F --> H["Child subtask inherits RequestContext"]
```

Therefore, inheritance does not apply only to a single level. Bindings can propagate down a tree of tasks, provided each scope is opened within the bindings to be shared and closed before the parent binding expires.

### 7.1. A Subtask Can Rebind Within Its Own Scope

A subtask can establish a new binding for a nested operation. The new binding is valid only within the nested dynamic scope, and when the operation completes, the originally inherited value is restored.

```java
scope.fork(() -> {
    var childContext = new RequestContext(
            CONTEXT.get().requestId(),
            CONTEXT.get().tenantId(),
            "service-account");

    ScopedValue.where(CONTEXT, childContext).run(() -> {
        auditService.record(CONTEXT.get());
    });

    // Here CONTEXT reverts to the binding inherited from the parent task.
});
```

Rebinding does not affect the context of sibling tasks or the owner thread. This is a way to scope a specialized context to a child operation, such as running an audit under a dedicated service principal.

Do not use rebinding to mutate a shared mutable context object. Creating a new immutable value for the child scope is clearer and safer.

## 8. Designing Context: Immutable, Small, and with Clear Access Control

When multiple threads read the same value, prefer immutable objects. If a value has mutable state, all access must be properly synchronized.

### 8.1. Using a Record Containing Immutable Values

```java
record RequestContext(
        String requestId,
        String tenantId,
        String userId) {}
```

`String` fields fit the example because they are immutable. If you need to include a collection in the context, create an immutable snapshot:

```java
record RequestContext(
        String requestId,
        java.util.Map<String, String> attributes) {
    RequestContext {
        attributes = java.util.Map.copyOf(attributes);
    }
}
```

`Map.copyOf` prevents modifying the map through the reference stored in the record; if values inside the map are mutable objects, handle them separately. A record's immutability is only shallow immutability.

### 8.2. Keep the Key Narrowly Scoped

Declare keys typically as `private static final` inside a context manager class. Expose only necessary read methods such as `currentRequestId()` or `currentTenant()` instead of making the key public to the entire module.

A `ScopedValue` key acts like a capability: only code with access to the key can read the value. Restricting access to the key reduces where the context can be used.

### 8.3. Do Not Use Context as a Substitute for Authorization

If `tenantId` affects which data is permitted to be read, repositories or services must still enforce authorization. Context should be built from an authenticated principal; do not trust a `tenantId` sent directly by the client.

Avoid putting passwords, access tokens, refresh tokens, or private keys into a shared context. For correlation, pass only permitted IDs. `ScopedValue` does not encrypt values and is not a security boundary replacing access-control mechanisms.

## 9. Errors, Timeouts, and Cancellation

Structured concurrency allows the parent task to treat a group of subtasks as a single operation. Under JDK 25's default policy:

- If all subtasks succeed, `join()` completes and the owner can retrieve results.
- If a subtask fails, the scope cancels remaining subtasks via interrupt and `join()` throws `StructuredTaskScope.FailedException` with the failing exception as the cause.
- If the scope has a timeout, expiration cancels running subtasks; JDK 25 preview uses `StructuredTaskScope.TimeoutException`.
- `close()` waits for child threads to finish before exiting the `try` block, even when the scope has been cancelled.

### 9.1. Subtasks Must Cooperate with Interruption

```java
static Result fetchWithRetry() throws InterruptedException {
    while (true) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancelled");
        }

        Result result = tryFetch();
        if (result != null) {
            return result;
        }

        Thread.sleep(100);
    }
}
```

The example above illustrates a loop with a cancellation checkpoint. For JDBC, HTTP clients, or I/O libraries, use timeout/cancellation-capable APIs and verify how the library reacts to interrupts.

Do not swallow `InterruptedException` and keep running indefinitely. If the exception cannot be propagated upward, restore the interrupt status with `Thread.currentThread().interrupt()` before exiting.

### 9.2. `close()` May Have to Wait a Long Time

Cancelling a scope does not mean every thread stops immediately. `close()` waits for subtasks to finish. If a subtask calls an uninterruptible API or ignores interrupts, closing the scope can take significantly longer.

Therefore:

- Configure I/O timeouts at the client level.
- Set operation deadlines where appropriate.
- Avoid CPU loops lacking cancellation checkpoints.
- Do not perform irreversible side effects if a task can be cancelled mid-flight.
- Design idempotency for message-sending or data-writing operations that may be retried.

### 9.3. Do Not Read Results Before join

`Subtask.get()` may only be used after the owner has called `join()` and the subtask has completed successfully. Prior to that point, the result is not ready or the subtask may have been cancelled.

## 10. Boundaries That Do Not Automatically Receive ScopedValue

Inheritance is guaranteed only for threads created by `StructuredTaskScope` via `fork(...)`. Do not generalize it into a JVM-wide context propagation mechanism.

| How the Task Is Created | Automatically Inherits Scope Bindings? | How to Handle |
|---|---|---|
| `scope.fork(callable)` | Yes | Read `ScopedValue.get()` inside the subtask |
| Nested scope opened inside a subtask | Yes, per bindings at the time the child scope opens | Maintain proper bind/open/fork order |
| `new Thread(...)` | Does not rely on StructuredTaskScope inheritance | Pass data explicitly or use an appropriate mechanism |
| `Thread.startVirtualThread(...)` | Does not automatically become a structured subtask | Capture context and rebind if needed |
| `ExecutorService.submit(...)` | No | Capture value and bind inside the task |
| `CompletableFuture.supplyAsync(...)` | No | Pass context or integrate framework context propagation |
| HTTP/RPC to another service | No | Propagate trace/context via protocol, headers, or message metadata |

Example with a regular executor:

```java
RequestContext captured = CONTEXT.get();

executor.submit(() ->
        ScopedValue.where(CONTEXT, captured).run(() -> {
            backgroundService.process();
        }));
```

This snippet captures data on the owner thread and rebinds it inside the worker. This is an explicit operation; an executor does not automatically inherit `StructuredTaskScope` bindings.

### 10.1. ScopedValue Does Not Replace Distributed Tracing

`ScopedValue` propagates data within the same JVM along dynamic scopes and supported concurrency constructs. It does not automatically inject trace headers into HTTP requests, propagate metadata across message brokers, or correlate traces across multiple processes.

If distributed tracing is needed, integrate with OpenTelemetry or your framework's tracing mechanism. Use `ScopedValue` so methods and subtasks within the same operation can read the context created at the entry point.

### 10.2. Happens-Before Relationships and Data Visibility

The JDK defines memory visibility relationships for scopes: actions of the owner thread before forking a subtask happen-before actions in that subtask. Actions of a subtask happen-before the owner retrieves a successful result via `Subtask.get()`; results contributing to the outcome of `join()` are also published to the owner when `join()` returns.

This ensures data prepared before `fork()` is visible to the subtask. However, happens-before does not make a mutable object thread-safe. If the owner and multiple subtasks modify the same object concurrently, immutable design, locks, or proper synchronization are still needed.

## 11. API Versions: JDK 25 Preview, JDK 27 Preview, and JDK 28 Final

Distinguish the **principle of ScopedValue inheritance** from the **StructuredTaskScope API version**. The rule of inheriting bindings per scope still applies, but the preview API has changed across multiple releases.

| JDK | JEP | StructuredTaskScope Status | Key Notes |
|---|---|---|---|
| JDK 25 | JEP 505 | Fifth Preview | API has two type parameters; errors from `join()` use `FailedException`; timeout uses `TimeoutException` |
| JDK 26 | JEP 525 | Sixth Preview | API continues to be refined; must use JDK 26 documentation and compiler |
| JDK 27 | JEP 533 | Seventh Preview; latest GA release at the time of writing | API has a third type parameter `R_X`; default error of `join()` uses `ExecutionException`; timeout is represented via `CancelledByTimeoutException` as cause |
| JDK 28 | JEP 543 | Final API integrated in the JDK 28 Early Access branch | Retains the API shape of the seventh preview; `--enable-preview` not needed for StructuredTaskScope |

At the time of writing, JDK 27 is the latest GA release and `StructuredTaskScope` remains preview. JDK 28 has Early Access builds with the final API, though the JDK 28 GA release has not yet arrived. Thus, you can experiment with the final API on JDK 28 EA; wait for the GA release and re-verify release notes before choosing it as a production platform.

### 11.1. Changes Not to Mix Together

| Detail | JDK 25 Preview | JDK 27 Preview / JDK 28 Final |
|---|---|---|
| Type parameters | `StructuredTaskScope<T, R>` | `StructuredTaskScope<T, R, R_X extends Throwable>` |
| Error under default policy | `StructuredTaskScope.FailedException` | `ExecutionException` |
| Timeout | `StructuredTaskScope.TimeoutException` | `ExecutionException` with `CancelledByTimeoutException` as cause |
| `Joiner` | Two type parameters | Three type parameters, declaring exception type |
| Preview flag | Must be enabled | JDK 27 still requires it; JDK 28 final does not |

These changes affect type declarations, exception handling, and custom `Joiner` implementations. Do not copy code catching `FailedException` from JDK 25 and use it unchanged on JDK 27/28.

### 11.2. Final API Example on JDK 28

The binding propagation principle does not change. The following code uses the final API available in JDK 28 Early Access:

```java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

record RequestContext(
        String requestId,
        String tenantId,
        String userId) {}

record Dashboard(Profile profile, java.util.List<Order> orders) {}

final class DashboardService {
    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private final ProfileService profiles;
    private final OrderService orders;

    DashboardService(ProfileService profiles, OrderService orders) {
        this.profiles = profiles;
        this.orders = orders;
    }

    Dashboard load(
            String requestId,
            String tenantId,
            String userId) throws Exception {

        var context = new RequestContext(requestId, tenantId, userId);

        return ScopedValue.where(CONTEXT, context).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var profile = scope.fork(() ->
                        profiles.load(CONTEXT.get().userId()));

                var orderList = scope.fork(() ->
                        orders.findByTenant(CONTEXT.get().tenantId()));

                scope.join();

                return new Dashboard(profile.get(), orderList.get());
            }
        });
    }
}
```

Compiling on JDK 28 EA does not require `--enable-preview` for `StructuredTaskScope`:

```bash
javac -d out src/DashboardService.java
java -cp out example.Main
```

This is an example targeting the final API in JDK 28. Do not use the commands above to compile JDK 25 preview code; keep matching compilers and runtimes for each version.

### 11.3. When Upgrading JDK 25 Code

If an application uses JDK 25 preview:

1. Re-read the API for the exact target JDK; do not merely change `--release`.
2. Update `StructuredTaskScope` and `Joiner` declarations for the new version.
3. Migrate `FailedException` handling to the new API's exception type.
4. Check timeout handling and exception causes.
5. Recompile, run cancellation tests, and verify scope structure.
6. Remove `--enable-preview` only when using a JDK with the final API.

If your organization does not permit preview APIs in production, use the already-finalized concurrency APIs of the deployed JDK. Do not treat the JDK 25 preview API as a stable dependency simply because its `ScopedValue` inheritance behavior is officially documented.

## 12. Observing and Diagnosing Task Groups

Structured concurrency makes the task tree explicit, so investigating thread dumps can be easier than with a scattered set of threads.

When diagnosing issues:

- Name the scope if the API version in use supports naming.
- Name threads using a `ThreadFactory` when operationally useful.
- Use thread dumps to inspect the owner and virtual threads executing subtasks.
- Record operation/request IDs using appropriate logging or tracing.
- Check which subtask is waiting on I/O, holding locks, or failing to respond to interrupts.
- Correlate `join()` start/end timestamps with individual dependency timeouts.

Do not include sensitive data in scope names or thread names. Use short IDs without access tokens, emails, or user payloads.

## 13. Performance and Operational Limits

`ScopedValue` is designed to propagate a relatively small number of context keys. Inheritance via `StructuredTaskScope` is optimized to avoid copying an entire `ThreadLocal` map for every child thread. Even so, do not assume every workload will be faster; benchmark your actual application.

### 13.1. Use a Single Record Instead of Too Many Keys

If `requestId`, `tenantId`, `userId`, and locale always travel together, group them into a record and bind a single key. This reduces the number of keys and keeps data sharing the same lifecycle in one context.

### 13.2. Virtual Threads Do Not Mean Infinite Capacity

By default, each `fork` creates a virtual thread. Virtual threads reduce thread-creation overhead compared to platform threads, but they do not give databases, HTTP services, or message brokers infinite request-processing capacity.

Bound concurrency according to dependency capacity using proper connection pools, timeouts, rate limits, and backpressure. Do not fork hundreds of thousands of tasks merely because virtual threads are cheap.

### 13.3. Do Not Bind Large Objects or Hold Long-Lived Resources

Bindings should hold necessary metadata, not entire large request bodies, file streams, JDBC connections, or closeable resources. Open and close resources inside the subtask that owns them; the context should only carry IDs or immutable data needed for the operation.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Binding after opening the scope | Snapshot mismatch on fork | Bind before `open()` |
| Closing scope after `run()`/`call()` finishes | Structural violation; binding may expire before subtask | Place scope in `try`-with-resources inside the operation |
| Using `ScopedValue` holding a shared mutable `Map` | Race conditions or unintended context mutations | Use immutable snapshots or synchronization |
| Assuming executors inherit bindings automatically | Worker reads missing or wrong context | Capture and rebind inside the task |
| Subtask ignores interrupts | `close()` waits a long time | Use timeout-aware I/O and handle interruption properly |
| Reading `Subtask.get()` before `join()` | Result is not ready | Join first, read results afterward |
| Using context instead of authorization | Risk of accessing wrong tenant | Enforce permissions in services/repositories |
| Treating preview API as stable API | JDK upgrades may require editing source and exception handling | Follow JEPs, adopt final API when available |
| Unbounded forking | Overloads downstream services | Apply concurrency limits, batching, and backpressure |

## 15. Hands-on Exercises and Completion Criteria

### Exercise 1 — Propagating Context to Two Subtasks

A request needs to load a profile and orders concurrently. Design a `RequestContext` containing `requestId`, `tenantId`, and `userId`; bind the context before opening the scope; have both subtasks read the context via `ScopedValue.get()`.

Explain why there is no need to pass the context into every intermediate method, and why essential business parameters should still remain in method signatures.

### Exercise 2 — Binding Snapshot

A scope is opened while `TENANT` is unbound. Then the owner thread binds `TENANT = "tenant-a"` and calls `fork()`. Predict the outcome and explain the snapshot rule at `open()`.

### Exercise 3 — Nested Scopes

Subtask A receives the parent request's context and then opens a child scope to call two services. Describe which bindings are propagated to the two lower-level subtasks and the conditions for the child scope to be valid.

### Exercise 4 — Rebinding Inside a Subtask

A subtask needs to run an audit using a service identity. Create a new context inside a nested dynamic scope; explain why sibling tasks retain the original context.

### Exercise 5 — Cancellation

The profile-loading subtask fails after 100 ms while the order-loading subtask is waiting on I/O. Describe the default policy, the effect of interruption, and why `close()` must still wait for the child thread to finish.

### Exercise 6 — Executors Do Not Inherit Context

A subtask calls `executor.submit(...)` to process background work. Explain why the task in the executor does not automatically receive `StructuredTaskScope` bindings. Write a wrapper that captures the context and rebinds it inside the task if business logic requires it.

### Exercise 7 — Upgrading JDK

Compare JDK 25 preview, JDK 27 preview, and JDK 28 final regarding type parameters, `join()` exceptions, and preview flags. Point out what changes must be addressed when migrating code from JDK 25 to the final API.

### Passing Criteria

You have completed this lesson when you can:

1. Explain the role of `StructuredTaskScope` in grouping subtasks into an operation with a clear lifetime.
2. Explain final `ScopedValue` in Java 25 and how bindings are inherited into threads created by `scope.fork()`.
3. Correctly state that the scope captures bindings at `open()` and validates bindings on fork.
4. Place `open`, `fork`, `join`, and `close` inside the `ScopedValue` dynamic scope.
5. Design immutable or properly synchronized contexts.
6. Understand nested scopes, rebinding, and inheritance along the task tree.
7. Handle failures, timeouts, cancellation, and cooperative interruption.
8. Distinguish `StructuredTaskScope` inheritance from executors, raw threads, and distributed tracing.
9. Distinguish the JDK 25/27 preview APIs from the final API integrated in JDK 28.
10. Choose concurrency limits aligned with downstream service capacity rather than unbounded forking.

### References

1. [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview version introduced in JDK 25.
2. [Java SE 25 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `fork`, `join`, `close`, owner thread, and scoped value inheritance.
3. [Java SE 25 API — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): dynamic scope, per-thread bindings, and inheritance in `StructuredTaskScope`.
4. [Java SE 25 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `run`, `call`, binding restoration, and structure violation checks.
5. [JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): preview round in JDK 26.
6. [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): preview API in JDK 27.
7. [Oracle JDK 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): three type parameters API and exception model of the seventh preview.
8. [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): finalizing the API in JDK 28.
9. [JDK 28 Early Access API — `StructuredTaskScope`](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): final API in the JDK 28 branch; EA documentation remains subject to change before GA.

> **Version note:** `ScopedValue` is final as of Java 25. `StructuredTaskScope` in JDK 25 is in its fifth preview; JDK 27 GA remains in its seventh preview. JEP 543 finalized the API in JDK 28 Early Access while preserving the JDK 27 API shape; verify again once JDK 28 GA ships. Do not use `ShutdownOnFailure`/`ShutdownOnSuccess` classes from older incubator/preview builds as examples for the current API.
