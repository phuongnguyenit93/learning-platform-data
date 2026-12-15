# Designing Request Context with ScopedValue and Testing Concurrent Execution

## 1. Problem: Propagating Context Across Processing Layers

An HTTP request typically flows through many layers: controller, application service, repository, HTTP client, logging, and auditing. Certain pieces of data are needed across multiple layers even though they are not business inputs of individual methods, such as:

- Request ID to correlate logs and events.
- Trace ID to connect observability spans.
- Tenant ID to enforce data boundaries.
- Authenticated user or principal ID.
- Request start timestamp to measure processing duration.

If you pass all these values through every parameter list, many methods must accept parameters solely to forward them to deeper methods. If you use `ThreadLocal`, the code must manually manage `set`/`remove`, and values can linger on a worker thread after a request finishes if cleanup is missed.

**ScopedValue** provides a way to pass context scoped to execution. A caller binds a value for an operation; methods invoked directly or indirectly within that operation can read the value using the same key. When the operation ends normally or throws an exception, the binding automatically reverts to its prior state.

In Java 25, Scoped Values is a permanent feature under **JEP 506**. This lab uses `ScopedValue` to design an immutable request context, test nested scopes, verify cleanup on exceptions, and verify that concurrent requests do not read each other's context by mistake.

### Learning Outcomes

After this lesson, you can:

1. Identify which data belongs in a request context.
2. Create a `ScopedValue<RequestContext>` and bind data for the scope of a request.
3. Read context at the service/repository layer without passing parameters through every method.
4. Understand `get()`, `isBound()`, `orElse()`, `run()`, and `call()`.
5. Use nested bindings and understand how the parent binding is restored.
6. Test that bindings are cleaned up when code throws an exception.
7. Understand the limits of propagating context to new threads and task executors.
8. Explicitly bind context inside each asynchronous task.
9. Test isolation of many concurrent requests running on virtual threads.
10. Know when to use `ScopedValue`, explicit parameters, or a framework's context propagation mechanism.

> **Java 25 scope:** `ScopedValue` is permanent and does not require `--enable-preview`. `StructuredTaskScope` in Java 25 is still preview; the main lab does not depend on that API. `ExecutorService` and the virtual-thread-per-task executor are stable APIs, but tasks submitted to an executor must bind context explicitly.

## 2. Choosing the Right Data for Request Context

### 2.1. Appropriate Data

A request context should contain information that spans multiple processing layers, shares the request's lifecycle, and does not need to change during processing.

Examples:

| Field | Purpose | Notes |
|---|---|---|
| `requestId` | Correlate logs, audits, and errors | Should be unique within system scope |
| `traceId` | Correlate distributed traces | May come from a tracing framework |
| `tenantId` | Identify the request's tenant | Must be verified at a trusted boundary |
| `principalId` | Identify the authenticated principal | Store only identifier, never credentials |
| `startedAt` | Measure processing duration | Use an immutable `Instant` |

Do not put bearer tokens, passwords, private keys, mutable request objects, `HttpServletRequest`, connections, or transaction handles into context. Those objects have their own lifecycles and access rules; implicit sharing can cause data leaks or concurrency bugs.

### 2.2. Using One Record Instead of Multiple Scoped Values

The JDK designs Scoped Values for a relatively small number of keys. When you need to pass multiple related fields, group them into an immutable record and bind a single key.

```java
record RequestContext(
    String requestId,
    String traceId,
    String tenantId,
    String principalId,
    Instant startedAt
) {}
```

A record has `final` fields, but immutability is only shallow. If a record contains a `List`, `Map`, or mutable object, those components can still be mutated. Prefer `String`, `Instant`, enums, primitives, and immutable collections.

### 2.3. ScopedValue Is a Key/Capability

A `ScopedValue` acts as both the key to access a binding and a capability for code permitted to hold that key. Declare the key as `private static final` inside the context-management class:

```java
private static final ScopedValue<RequestContext> CURRENT =
    ScopedValue.newInstance();
```

Do not expose the key broadly if unnecessary. Provide purposeful methods like `current()` or `withContext(...)` to control where binding and reading occur.

### 2.4. When Should You Not Use ScopedValue?

Do not use `ScopedValue` just to avoid writing parameters. Keep explicit parameters when:

- The data is a primary business input to the method.
- The method should work standalone and be easy to call from many sources.
- The data must live longer than a single operation.
- The value needs continuous updates during processing.
- A component needs to receive multiple different contexts simultaneously and their relationship is unclear.

`ScopedValue` fits cross-cutting context for an execution flow, not a general-purpose state store.

## 3. How ScopedValue Works

### 3.1. Creating a Key and Binding a Value

A key is created with `ScopedValue.newInstance()`:

```java
private static final ScopedValue<String> REQUEST_ID =
    ScopedValue.newInstance();
```

Bind the key for the scope of an operation using `where(...).run(...)`:

```java
ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    System.out.println(REQUEST_ID.get());
});
```

Inside the lambda and methods called from the lambda, `REQUEST_ID.get()` returns `"req-42"`. When `run` completes, the binding is restored to its previous state.

### 3.2. Running an Operation and Receiving a Result

Use `run()` when the operation returns no result:

```java
ScopedValue.where(REQUEST_ID, "req-42")
    .run(() -> auditService.record("request-started"));
```

Use `call()` when the operation returns a result:

```java
String result = ScopedValue.where(REQUEST_ID, "req-42")
    .call(() -> orderService.handle("order-17"));
```

`call()` takes a `ScopedValue.CallableOp`, which can throw exceptions. Any exception propagates to the caller; the binding is still restored before the exception exits the operation.

### 3.3. Binding Reading APIs

| API | Meaning |
|---|---|
| `get()` | Gets the value bound on the current thread; throws `NoSuchElementException` if unbound |
| `isBound()` | Checks whether the key has a binding on the current thread |
| `orElse(other)` | Gets the value if bound, otherwise returns the fallback value |
| `orElseThrow(supplier)` | Gets the value or throws the exception created by the supplier |

Example:

```java
if (REQUEST_ID.isBound()) {
    log.info("requestId={}", REQUEST_ID.get());
}

String requestId = REQUEST_ID.orElse("no-request");
```

In code that strictly requires context, prefer `get()` so missing-binding bugs surface early. Use `orElse()` for code that can genuinely run outside a request, such as a background task not tied to a request.

### 3.4. Bindings Are Immutable Within Scope

Once bound, there is no `set()` operation to mutate the value in place. To use a different value, create a nested scope:

```java
ScopedValue.where(REQUEST_ID, "parent").run(() -> {
    System.out.println(REQUEST_ID.get()); // parent

    ScopedValue.where(REQUEST_ID, "child").run(() -> {
        System.out.println(REQUEST_ID.get()); // child
    });

    System.out.println(REQUEST_ID.get()); // parent
});
```

Nested scopes allow code to temporarily change context for a child operation. When the child operation completes, the prior binding is automatically restored.

### 3.5. Bindings Are Thread-Scoped

A `ScopedValue` binding is tied to the thread executing `run()` or `call()`. Methods invoked synchronously on that same thread see that binding.

This does not mean every thread created while a binding is active automatically inherits the context. Automatic inheritance is supported only in concurrency structures with managed parent/child relationships, specifically `StructuredTaskScope` in Java 25 (a preview API). With a standard `ExecutorService`, you must pass the context and rebind it inside the task.

## 4. Designing the RequestContextScope Class

We will build a single management class for the key and binding operations. This class keeps the key in private scope so business layers cannot arbitrarily alter bindings.

### 4.1. Immutable Record

```java
import java.time.Instant;
import java.util.Objects;

record RequestContext(
    String requestId,
    String traceId,
    String tenantId,
    String principalId,
    Instant startedAt
) {
    RequestContext {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(traceId, "traceId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(principalId, "principalId");
        Objects.requireNonNull(startedAt, "startedAt");
    }
}
```

The compact constructor checks required fields. Rejecting `null` here is an application model rule; it also prevents situations where a binding exists yet the context lacks useful values.

### 4.2. Binding Management Class

```java
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.Callable;
import java.lang.ScopedValue;

final class RequestContextScope {

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    private RequestContextScope() {}

    static void runWith(RequestContext context, Runnable action) {
        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");

        ScopedValue.where(CURRENT, context).run(action);
    }

    static <T> T callWith(
            RequestContext context,
            Callable<T> action
    ) throws Exception {
        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");

        return ScopedValue.where(CURRENT, context).call(action::call);
    }

    static RequestContext current() {
        return CURRENT.get();
    }

    static Optional<RequestContext> currentOptional() {
        return CURRENT.isBound()
            ? Optional.of(CURRENT.get())
            : Optional.empty();
    }

    static boolean isBound() {
        return CURRENT.isBound();
    }
}
```

`runWith` is for operations that do not return a value. `callWith` is for operations that return a result and preserves the checked exception of `Callable`. Both create bindings via `ScopedValue.where`.

`current()` is the choice for code valid only while processing a request. `currentOptional()` is for components that may run both inside and outside a request. Do not use `currentOptional()` to silently ignore a required context.

### 4.3. Why Must the Key Be Private?

If multiple packages hold the key and bind it themselves, code can accidentally overwrite each other's context or create hard-to-control nested scopes. When the key is private:

- Only the management class can create bindings.
- Business code only reads through the `current()` API.
- Validation rules and access permissions are centralized.
- Record structure can evolve with minimal impact on callers.

If a framework needs integration, provide a clearly scoped adapter rather than exposing the key across the entire application.


## 5. Introducing Context at the Request Boundary

### 5.1. Creating Context at a Trusted Point

Context should be created after the application has authenticated the request and identified the tenant/principal. Do not take `tenantId` or `principalId` from arbitrary headers and treat them as verified identities.

Example at the application boundary:

```java
RequestContext context = new RequestContext(
    request.requestId(),
    traceContext.traceId(),
    authenticatedTenant.id(),
    authenticatedPrincipal.id(),
    Instant.now()
);

String response = RequestContextScope.callWith(
    context,
    () -> orderService.handle(request.orderId())
);
```

Here, `callWith` opens a scope for the entire synchronous execution of the request. If the service calls a repository, audit service, or HTTP client along the same call stack, those layers can read the context without taking extra parameters.

### 5.2. Reading Context in Deeper Layers

Example where the service does not need to accept request ID and tenant ID just to forward them:

```java
final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    String handle(String orderId) {
        return repository.load(orderId);
    }
}

final class OrderRepository {
    String load(String orderId) {
        RequestContext context = RequestContextScope.current();

        return "order=" + orderId
            + ", tenant=" + context.tenantId()
            + ", request=" + context.requestId()
            + ", trace=" + context.traceId();
    }
}
```

Context does not replace the business parameter `orderId`. It only carries cross-cutting request metadata. This is an important boundary: data that determines a method's business outcome should still be passed explicitly.

### 5.3. Operations Without a Return Value

If a request handler writes an audit log or performs an operation returning no value, use `runWith`:

```java
RequestContextScope.runWith(context, () -> {
    auditService.recordRequestStarted();
    notificationService.scheduleConfirmation();
});
```

Every method invoked synchronously inside the lambda can read the context. After the lambda finishes, the binding is restored automatically.

### 5.4. Do Not Bind Context Too Early or Too Broadly

Do not bind context globally at application startup, and do not bind a single shared context for multiple requests. Each request must have its own context, and the scope must wrap the exact operation.

If a request schedules a callback that runs after the response finishes, that callback has its own lifecycle. Decide explicitly whether the callback needs a context snapshot, and bind that snapshot when the callback starts.

## 6. Nested Scopes and Binding Restoration

### 6.1. Temporarily Swapping Context for a Child Operation

A child operation sometimes needs a derived context, for instance creating a sub-request ID to distinguish a processing branch. Do not mutate the current record; create a new record and bind it in a nested scope.

```java
RequestContext parent = new RequestContext(
    "req-100",
    "trace-abc",
    "tenant-a",
    "user-7",
    Instant.now()
);

RequestContext child = new RequestContext(
    parent.requestId() + "/inventory",
    parent.traceId(),
    parent.tenantId(),
    parent.principalId(),
    parent.startedAt()
);

RequestContextScope.runWith(parent, () -> {
    check(RequestContextScope.current().equals(parent), "parent binding");

    RequestContextScope.runWith(child, () -> {
        check(RequestContextScope.current().equals(child), "child binding");
        inventoryService.reserve();
    });

    check(RequestContextScope.current().equals(parent), "parent restored");
});
```

After the nested scope exits, the parent context is restored. This keeps logs for the child branch distinguishable without altering the context for the rest of the request.

### 6.2. Binding Is Restored on Exception

You do not need to write a `finally` block to call `remove()`. `ScopedValue` restores the binding when the operation exits, even when an exception escapes the lambda.

```java
RequestContext context = createContext();

try {
    RequestContextScope.runWith(context, () -> {
        service.doWork();
        throw new IllegalStateException("simulated failure");
    });
} catch (IllegalStateException expected) {
    // Handle request error.
}

check(!RequestContextScope.isBound(), "binding must be cleared");
```

If there was a parent binding, after an exception in the child scope, the parent binding is restored. If there was no parent binding, the key returns to the unbound state.

### 6.3. Do Not Catch an Exception and Continue with the Wrong Context

If a nested operation fails, handle the error at the proper boundary. Do not keep an external mutable context variable and mutate it to "restore" state. Let the scope handle binding restoration; business errors are still handled per the service contract.

### 6.4. Reading When No Binding Exists

`get()` throws `NoSuchElementException` if the key is not bound on the current thread. This is useful behavior for catching code called across the wrong boundary.

If a component is valid both inside and outside a request, check `isBound()` or use `currentOptional()`. Do not catch `NoSuchElementException` broadly and ignore it, because that exception can also originate from other logic.

## 7. Propagating Context to Asynchronous Tasks

### 7.1. Why Executors Do Not Inherit Bindings Automatically

`ScopedValue` bindings are per-thread. When code inside a request calls `executor.submit(...)`, the executor runs the task on another thread. With an ordinary `ExecutorService`, the submitting thread's binding is not automatically copied to the thread executing the task.

The following is invalid for context propagation:

```java
RequestContextScope.runWith(context, () -> {
    executor.submit(() -> {
        // Do not assume the submitting thread's context exists here.
        return RequestContextScope.current();
    });
});
```

The task may execute on a thread without a bound context; `current()` will then throw `NoSuchElementException`.

### 7.2. Capturing Context and Binding Inside the Task

The clear approach is to capture a snapshot at submission time and bind it inside the task:

```java
RequestContext captured = RequestContextScope.current();

Future<String> future = executor.submit((Callable<String>) () ->
    RequestContextScope.callWith(captured, () -> {
        RequestContext taskContext = RequestContextScope.current();
        return inventoryClient.check(taskContext.tenantId());
    })
);
```

Each task receives a specific context. The binding exists only while the callable runs and restores automatically when the task finishes.

If a task is submitted from outside a request, pass an explicit input context or run the task in a dedicated background scope. Do not fabricate a fake context by reading an unbound key.

### 7.3. Using the Virtual-Thread-Per-Task Executor

Virtual threads have been a permanent feature since Java 21. For I/O-heavy workloads, you can use:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    RequestContext captured = RequestContextScope.current();

    Future<String> inventory = executor.submit((Callable<String>) () ->
        RequestContextScope.callWith(captured, () -> inventoryClient.check())
    );

    Future<String> pricing = executor.submit((Callable<String>) () ->
        RequestContextScope.callWith(captured, () -> pricingClient.quote())
    );

    return combine(inventory.get(), pricing.get());
}
```

`newVirtualThreadPerTaskExecutor()` creates a virtual thread for each submitted task. `ExecutorService` in modern Java is `AutoCloseable`; on exiting try-with-resources, `close()` waits for submitted tasks to finish.

Virtual threads increase scalability for many blocking I/O operations; they do not make a single CPU-bound computation run faster. For CPU-intensive work, limit parallelism according to CPU resources.

### 7.4. Automatic Inheritance in StructuredTaskScope

Java 25 can inherit scoped bindings into child tasks forked within a `StructuredTaskScope`. However, `StructuredTaskScope` is still a preview API in Java 25. If your system does not accept preview features, do not build production code on top of that mechanism.

This lab uses stable executors and binds explicitly inside each task. This makes it explicit which data crosses asynchronous boundaries and does not depend on preview flags.

### 7.5. Context Must Be Immutable When Shared

When the same context is read by multiple tasks, the record and its components must be immutable or properly synchronized. `ScopedValue` does not turn an `ArrayList` into an immutable list; it only fixes the binding between the key and the object within the scope.

Do not use context to hold mutable accumulators, per-task results, or state requiring updates. Return results via `Future`, result records, or an appropriate synchronized abstraction.

## 8. Designing Concurrency Tests

A single-threaded test only proves the code reads the right context when one binding exists. It does not prove multiple concurrent requests are isolated. This lab tests the following scenarios:

| Test | What to prove |
|---|---|
| Unbound | `isBound()` is false and `get()` throws an error |
| Synchronous call stack | Deep layers read the right request context |
| Nested scope | Child context applies inside child scope; parent context is restored |
| Exception | Binding is restored even if the operation fails |
| Executor boundary | Executor task does not automatically inherit submitting thread's binding |
| Explicit propagation | Task reads the rebound context accurately |
| Concurrent isolation | Many concurrent tasks never read the wrong request ID or tenant ID |
| Worker thread reuse | Once a scope ends, the next task sees no stale binding |

### 8.1. Using a Barrier to Increase Race Reproducibility

If you submit one task and wait for it to finish before submitting the next, the test does not create truly concurrent active requests. Use a `CountDownLatch` so tasks become ready first, then release them simultaneously.

Each task has its own request ID and tenant ID. When running, the task reads the context and compares it with its expected context. If context leaks across tasks, the test fails.

### 8.2. Testing Thread Reuse

Use a single-thread executor so multiple tasks run sequentially on the same worker thread. The first task binds a context and finishes; the next task verifies `isBound()` is false. This verifies the binding is restored before the worker accepts a new task.

### 8.3. Do Not Check Only Result Counts

Having the expected number of results does not prove each result came from the right request. Tests must verify the correspondence between request ID, tenant ID, and returned result. Use a map or per-task expected records for exact comparison.


## 9. Lab: Implementing and Testing Request Context

### 9.1. Program Structure

Create `ScopedRequestContextDemo.java`. To keep the lab self-contained without external testing libraries, the program uses small assertion helpers and throws `AssertionError` if a condition fails.

The code includes:

- `RequestContext`: immutable record holding request metadata.
- `RequestContextScope`: holds the private key, binds and reads context.
- `OrderService` and `OrderRepository`: simulate a multi-layer call stack.
- Tests for unbound state, nested scopes, exceptions, executor boundaries, thread reuse, and concurrent isolation.

### 9.2. Complete Code

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ScopedRequestContextDemo {

    private record RequestContext(
            String requestId,
            String traceId,
            String tenantId,
            String principalId,
            Instant startedAt
    ) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(traceId, "traceId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(principalId, "principalId");
            Objects.requireNonNull(startedAt, "startedAt");
        }
    }

    private static final class RequestContextScope {
        private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

        private RequestContextScope() {}

        static void runWith(RequestContext context, Runnable action) {
            Objects.requireNonNull(context, "context");
            Objects.requireNonNull(action, "action");
            ScopedValue.where(CURRENT, context).run(action);
        }

        static <T> T callWith(
                RequestContext context,
                Callable<T> action
        ) throws Exception {
            Objects.requireNonNull(context, "context");
            Objects.requireNonNull(action, "action");
            return ScopedValue.where(CURRENT, context).call(action::call);
        }

        static RequestContext current() {
            return CURRENT.get();
        }

        static boolean isBound() {
            return CURRENT.isBound();
        }
    }

    private static final class OrderService {
        private final OrderRepository repository = new OrderRepository();

        String handle(String orderId) {
            return repository.load(orderId);
        }
    }

    private static final class OrderRepository {
        String load(String orderId) {
            RequestContext context = RequestContextScope.current();

            return "order=" + orderId
                + ";request=" + context.requestId()
                + ";tenant=" + context.tenantId()
                + ";trace=" + context.traceId();
        }
    }

    public static void main(String[] args) throws Exception {
        testUnboundBehavior();
        testCallStack();
        testNestedScopeAndException();
        testExecutorBoundaryAndThreadReuse();
        testConcurrentIsolation();

        check(!RequestContextScope.isBound(),
            "main thread must finish without a request binding");

        System.out.println("All ScopedValue tests passed.");
    }

    private static void testUnboundBehavior() {
        check(!RequestContextScope.isBound(), "initial state must be unbound");

        try {
            RequestContextScope.current();
            throw new AssertionError("get() should fail when unbound");
        } catch (NoSuchElementException expected) {
            // Expected: no context exists on this thread.
        }
    }

    private static void testCallStack() throws Exception {
        RequestContext context = context("req-sync", "tenant-blue");
        OrderService service = new OrderService();

        String result = RequestContextScope.callWith(
            context,
            () -> service.handle("order-17")
        );

        check(result.contains("request=req-sync"), "request ID missing");
        check(result.contains("tenant=tenant-blue"), "tenant ID missing");
        check(result.contains("trace=trace-req-sync"), "trace ID missing");
        check(!RequestContextScope.isBound(), "scope must end after call()");
    }

    private static void testNestedScopeAndException() throws Exception {
        RequestContext parent = context("req-parent", "tenant-a");
        RequestContext child = context("req-child", "tenant-a");

        RequestContextScope.callWith(parent, () -> {
            check(RequestContextScope.current().equals(parent),
                "parent context must be active");

            RequestContextScope.runWith(child, () ->
                check(RequestContextScope.current().equals(child),
                    "child context must be active")
            );

            check(RequestContextScope.current().equals(parent),
                "parent context must be restored after nested scope");

            try {
                RequestContextScope.runWith(child, () -> {
                    throw new IllegalStateException("expected test failure");
                });
                throw new AssertionError("exception was expected");
            } catch (IllegalStateException expected) {
                // Expected: nested scope exits exceptionally.
            }

            check(RequestContextScope.current().equals(parent),
                "parent context must be restored after exception");

            return null;
        });

        check(!RequestContextScope.isBound(),
            "parent binding must be cleared after outer call()");
    }

    private static void testExecutorBoundaryAndThreadReuse()
            throws Exception {
        RequestContext context = context("req-executor", "tenant-green");

        try (var executor = Executors.newSingleThreadExecutor()) {
            boolean inherited = RequestContextScope.callWith(context,
                () -> executor.submit((Callable<Boolean>) RequestContextScope::isBound)
                    .get(5, TimeUnit.SECONDS)
            );

            check(!inherited,
                "ordinary executor task must not inherit the caller binding");

            String requestId = executor.submit((Callable<String>) () ->
                RequestContextScope.callWith(context,
                    () -> RequestContextScope.current().requestId())
            ).get(5, TimeUnit.SECONDS);

            check(requestId.equals("req-executor"),
                "explicitly propagated context must be visible in task");

            boolean leaked = executor.submit((Callable<Boolean>) RequestContextScope::isBound)
                .get(5, TimeUnit.SECONDS);

            check(!leaked,
                "worker thread must not retain the previous task binding");
        }
    }

    private static void testConcurrentIsolation() throws Exception {
        final int taskCount = 200;
        CountDownLatch ready = new CountDownLatch(taskCount);
        CountDownLatch start = new CountDownLatch(1);

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<String>> futures = new ArrayList<>();

            for (int i = 0; i < taskCount; i++) {
                final int taskId = i;
                RequestContext expected = context(
                    "req-" + taskId,
                    "tenant-" + (taskId % 7)
                );

                futures.add(executor.submit(() -> {
                    ready.countDown();

                    if (!start.await(10, TimeUnit.SECONDS)) {
                        throw new TimeoutException("start barrier timed out");
                    }

                    return RequestContextScope.callWith(expected, () -> {
                        Thread.sleep(taskId % 5L);

                        RequestContext actual = RequestContextScope.current();
                        if (!actual.equals(expected)) {
                            throw new AssertionError(
                                "context crossed between concurrent tasks");
                        }

                        return actual.requestId() + "|" + actual.tenantId();
                    });
                }));
            }

            boolean allReady;
            try {
                allReady = ready.await(10, TimeUnit.SECONDS);
            } finally {
                // Always release tasks, including when the wait is interrupted.
                start.countDown();
            }

            check(allReady, "not all tasks reached the start barrier");

            Set<String> observed = new HashSet<>();
            for (Future<String> future : futures) {
                String result = future.get(10, TimeUnit.SECONDS);
                check(observed.add(result), "duplicate task context: " + result);
            }

            check(observed.size() == taskCount,
                "every task must return its own request and tenant");
        }
    }

    private static RequestContext context(
            String requestId,
            String tenantId
    ) {
        return new RequestContext(
            requestId,
            "trace-" + requestId,
            tenantId,
            "principal-" + requestId,
            Instant.now()
        );
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

### 9.3. Why Does the Executor Test Submit Twice?

The test uses a single-thread executor to reuse the same worker thread:

1. The first task is submitted while the calling thread holds a context binding. The executor task checks `isBound()` and must receive `false`, because bindings do not propagate automatically to an executor.
2. The next task binds the snapshot using `callWith`, reads the expected request ID, and finishes.
3. The third task runs on that same worker thread and verifies `isBound()` is `false` again.

These three steps prove that context does not automatically propagate to an executor and that bindings are not retained after a task finishes.

### 9.4. Why Use 200 Concurrent Tasks?

The concurrent test creates 200 virtual threads, each with its own request ID and tenant. A `CountDownLatch` holds the tasks at a barrier until nearly all are ready; then they are released simultaneously.

Each task binds its own context, reads the context back after a short sleep, and compares it against the expected value. The test also verifies that no two tasks return the same request/tenant pair.

The count of 200 is only a small test load to catch context propagation bugs. It is not a maximum-capacity benchmark for virtual threads.

## 10. Compiling and Running on JDK 25

`ScopedValue` is permanent in Java 25, so no preview flag is needed.

```bash
javac --release 25 ScopedRequestContextDemo.java
java ScopedRequestContextDemo
```

Expected output:

```text
All ScopedValue tests passed.
```

If you are on JDK 25 yet `javac` reports it cannot find `ScopedValue`, check `java --version` and `javac --version`. Ensure both point to JDK 25 or later and that your IDE/build tool uses the right toolchain.

Do not add `--enable-preview` just to use `ScopedValue`. Preview flags are needed only if the project actively uses other preview features.

### 10.1. Running Repeatedly to Catch Flaky Failures

Run the program multiple times in CI or locally:

```bash
for i in 1 2 3 4 5 6 7 8 9 10; do
  java ScopedRequestContextDemo || exit 1
done
```

Each run creates a fresh executor and request contexts. If a test fails intermittently, save the exception, stack trace, and JDK build to reproduce it. Do not keep increasing the task count without understanding the test machine's resource limits.

## 11. Interpreting Results and Extending Tests

### 11.1. Interpreting a Passing Run

When the program prints `All ScopedValue tests passed.`, the following behaviors have been verified within lab scope:

- An unbound key cannot be read with `get()`.
- Context follows the synchronous call stack.
- Nested bindings replace context in the child scope and restore the parent context.
- Exceptions do not leave bindings active after the scope exits.
- Executor tasks do not inherit the submitting thread's binding automatically.
- Explicitly bound tasks read the right context.
- Reused worker threads do not retain stale bindings.
- 200 concurrent tasks do not cross-read request/tenant contexts.

This tests the logic of the context scope. It does not yet test a real tracing framework, web framework, transaction manager, or tenant authorization layer.

### 11.2. Extending with a Fixed Thread Pool

You can run the concurrent isolation test on a fixed thread pool instead of a virtual-thread executor. Keep the explicit context binding inside each task. The goal is to verify that multiple tasks sharing a pool of worker threads still do not read the wrong context.

Do not drop the explicit binding step when switching executors. Context propagation behavior does not change just because an executor uses platform threads versus virtual threads.

### 11.3. Adding Tenant Isolation Tests

Create requests belonging to two different tenants and simulate a repository reading the tenant from `RequestContextScope.current()`. Verify that query results always use the tenant matching the request.

Do not check logs alone. In real applications, tenant context often participates in determining accessible data; test at the repository/query or authorization boundary to prevent cross-tenant data leaks.

### 11.4. Testing Cancellation and Timeouts

If an asynchronous task can be cancelled or time out, check that:

- A task ending via interruption still exits its binding.
- Late results are not mistakenly attached to a new request.
- Callbacks finishing after the request have their own context snapshot if needed.
- Error handlers do not read another operation's context.

`ScopedValue` automatically restores bindings when an operation exits; task cancellation, timeouts, and result handling remain the responsibility of the executor/application logic.


## 12. ScopedValue vs. ThreadLocal: Choosing the Right Tool

### 12.1. Differences in Data Model

`ThreadLocal` attaches a mutable value to a thread. Code can call `set()` repeatedly and must call `remove()` when done. `ScopedValue` binds a value for the duration of an operation; code reads the binding but cannot mutate it in place.

| Criterion | ThreadLocal | ScopedValue |
|---|---|---|
| Best suited for | Per-thread mutable private state | One-way propagation of context down a call stack |
| Changing the value | Can call `set()` | Create a new nested binding |
| Lifecycle end | Manual cleanup, typically via `remove()` | Binding automatically restored when `run()`/`call()` ends |
| Nested operations | Must manually save/restore | Supports rebinding and auto-restores prior binding |
| Passing to child threads | Depends on thread type and inheritance | Automatic in `StructuredTaskScope`; standard executors need explicit binding |
| Data sharing | Each thread has its own value | Each thread has its own binding; objects should be immutable when shared |

### 12.2. Not a Replacement for Every ThreadLocal

`ScopedValue` fits when the goal is propagating immutable context such as request ID, tenant ID, trace ID, or principal ID over an operation's lifetime.

`ThreadLocal` can still fit genuinely thread-bound mutable state with a clear lifecycle. Do not replace a `ThreadLocal` just to chase a new API if the code truly needs mutable per-thread state; first determine the data's semantics.

### 12.3. Migrating from set/remove to Scopes

Old pattern:

```java
CURRENT_CONTEXT.set(context);
try {
    processRequest();
} finally {
    CURRENT_CONTEXT.remove();
}
```

ScopedValue pattern:

```java
RequestContextScope.runWith(context, () -> processRequest());
```

The new style removes manual cleanup responsibility. However, if legacy code relies on mutating context mid-operation, redesign it with nested scopes or explicit parameter passing rather than trying to emulate `set()`.

## 13. Common Errors and How to Fix Them

| Symptom | Cause | Fix |
|---|---|---|
| `NoSuchElementException` from `get()` | Code runs outside a scope or executor task did not bind context | Check boundaries; bind a snapshot inside the task |
| Parent context changed after child operation | Mutable object used or context saved in a shared variable | Use immutable records/collections and nested bindings |
| Executor task does not see context | `ScopedValue` does not auto-propagate across ordinary executors | Capture context at submission and call `callWith`/`runWith` in the task |
| Later task reads previous task's context | `ThreadLocal` or custom mechanism without cleanup | Use per-task scopes and test worker reuse |
| `currentOptional()` is always empty | Boundary did not bind or context created at the wrong layer | Bind once the request is authenticated |
| Wrong tenant used | Tenant read from unverified input or shared context | Verify tenant at boundary and test tenant isolation |
| Context contains data changing across tasks | Record holds mutable collections/objects | Use immutable data or full synchronization |
| Code compilation needs preview flag | Extra preview API used, e.g. Java 25 `StructuredTaskScope` | Separate preview APIs from code using permanent `ScopedValue` |
| Context persists after request | Scope does not wrap the operation properly or callbacks run outside scope | Bind separate context snapshots for callbacks and test lifecycle |

### 13.1. Do Not Use `orElse` to Mask Boundary Bugs

If every repository code path must have a request context, use `current()` so missing-binding errors are caught immediately. Use `currentOptional()` or fallback values only when code is genuinely allowed to run outside a request.

If every request is expected to have a tenant yet code uses `orElse("default")`, a propagation bug can turn into querying the wrong tenant. Default values must never hide security bugs.

### 13.2. Do Not Share Mutable Objects

A `ScopedValue` binding does not make an object immutable. For instance, a record with a `List<String>` field can still hold a mutable list. If multiple tasks read or modify that list concurrently, a data race still occurs.

Use `List.copyOf`, `Map.copyOf`, immutable value objects, or explicit synchronization before sharing context across threads.

### 13.3. Do Not Let a Scope Outlive Task Lifecycles

For tasks forked in structured concurrency, the parent scope must remain alive until child tasks finish. For ordinary executors, bind individually inside the callable so the binding's lifetime matches the task's lifetime.

Do not return a callback closing over a request context and enqueue it to run indefinitely without defining its context snapshot and associated data policy.

## 14. Applying in Real Services

### 14.1. Request Boundary

Create the context where the request is authenticated, then bind it around the application operation. Do not let controllers, repositories, or clients independently construct contexts for the same request.

If the framework already has tracing or request context facilities, write an adapter at the boundary to map needed fields into the record. Avoid maintaining two sources of truth for trace ID or tenant ID.

### 14.2. Logging and Tracing

Logging can read request ID/trace ID via a helper querying the current context. If your logging framework uses MDC, synchronize MDC at the boundary or use the framework's official integration. `ScopedValue` does not automatically write data into MDC.

For distributed tracing, prefer the tracing framework's context propagation API when the framework already manages spans and baggage. `ScopedValue` can be part of an internal adapter, but does not replace W3C Trace Context or HTTP/message trace propagation protocols.

### 14.3. Message Consumers and Scheduled Jobs

Message consumers or scheduled jobs may run without an HTTP request. You can create a dedicated background context with job ID/message ID and bind it for the processing scope:

```java
RequestContext jobContext = new RequestContext(
    "job-" + job.id(),
    traceContext.traceId(),
    job.tenantId(),
    "system-worker",
    Instant.now()
);

RequestContextScope.runWith(jobContext, () -> jobProcessor.process(job));
```

Create tenant context only after verifying the message's permissions and origin. A message containing a tenant ID does not by itself prove the producer is authorized to access that tenant.

### 14.4. Performance Considerations

`ScopedValue` is designed for a relatively small number of keys. Grouping metadata into one record keeps the binding count low and makes context easy to manage.

Do not claim `ScopedValue` is always faster than `ThreadLocal` for every workload. Measure on your actual JDK, workload, and concurrency profile. Virtual threads aim to increase throughput for many blocking I/O tasks, not speed up CPU-bound calculations.

### 14.5. Context Security

- Do not store passwords, bearer tokens, or private keys in request context.
- Bind tenant/principal only after authentication and authorization boundaries.
- Keep keys in private scope; restrict where context can be read.
- Do not log the entire context if it contains sensitive fields.
- Do not use context as the sole proof of data access rights.
- Do not share mutable collections across requests.
- Verify callbacks, async tasks, and message consumers have context snapshots with proper lifecycles.

## 15. Acceptance Checklist and Official References

### 15.1. Design Checklist

- [ ] Put only cross-cutting operation metadata into request context.
- [ ] Use an immutable record and validate required fields.
- [ ] Keep the `ScopedValue` key in a `private static final` field.
- [ ] Create context after authentication/tenant validation.
- [ ] Use `get` in code requiring context; use fallbacks only when allowed by contract.
- [ ] Do not put credentials or mutable request objects into context.
- [ ] Use nested bindings instead of mutating a shared context object.

### 15.2. Concurrency Checklist

- [ ] Tested unbound state and `get` behavior when unbound.
- [ ] Tested nested scopes restoring parent bindings.
- [ ] Tested exceptions not leaking bindings.
- [ ] Verified executor tasks do not automatically inherit caller bindings.
- [ ] Explicitly bound snapshots in each async task.
- [ ] Tested worker thread reuse.
- [ ] Tested multiple simultaneous requests with distinct request IDs and tenant IDs.
- [ ] Checked timeouts, cancellation, and post-request callbacks.
- [ ] Context shared across tasks is immutable or properly synchronized.

### 15.3. Deployment Checklist

- [ ] Using JDK 25 or later; `ScopedValue` needs no preview flag.
- [ ] Did not accidentally ship preview `StructuredTaskScope` in production without a preview decision.
- [ ] Using virtual threads for suitable workloads, especially blocking I/O tasks.
- [ ] Kept distributed tracing propagation aligned with framework standards.
- [ ] Have tenant isolation tests at the data/authorization layer.
- [ ] Do not log tokens, secrets, or sensitive context fields.
- [ ] Measured throughput, latency, and memory on real workloads before drawing performance conclusions.

### 15.4. References

- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506): Scoped Values finalized in Java 25.
- [Java SE 25 — ScopedValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): per-thread binding, nested rebinding, get, isBound, orElse, and inheritance limits.
- [Java SE 25 — ScopedValue.Carrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): where, run, call, and binding restoration rules.
- [Oracle Java 25 — Scoped Values](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): guide to using Scoped Values in core libraries.
- [Java SE 25 — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): executor services, fixed thread pools, and virtual-thread-per-task executors.
- [Java SE 25 — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): lifecycle, shutdown, and close.
- [Oracle Java 25 — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): virtual thread model and using executors.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads finalized in JDK 21.
- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): preview status of Structured Concurrency in Java 25.

*Reference snapshot: 27/11/2026.* Scoped Values is a permanent feature as of Java 25. This lab uses stable `ExecutorService` and virtual threads; context is bound explicitly inside each task. Automatic binding inheritance via `StructuredTaskScope` is noted as a capability of a Java 25 preview API, not a requirement for using `ScopedValue` in synchronous flows or standard executors.
