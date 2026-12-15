# Passing Request Context via Explicit Parameters or Wrappers

A request context is the set of metadata that accompanies a request throughout its processing, such as a request ID, tenant, authenticated user, deadline, locale, or trace metadata. When a request moves across services, executors, virtual threads, or `CompletableFuture`, the required information must continue reaching the right tasks.

A clear way to accomplish this is to pass the context through method parameters or wrap it inside a `Runnable`/`Callable` wrapper. This approach makes data flow visible right in the API signatures and independent of which thread runs the task. In Java 21, this is a fitting choice when you want to keep request context consistent across multiple execution boundaries.

## 1. What Is a Request Context?

A request context is data describing the environment of a request, not the primary business payload of the request. Depending on the application, the context may include:

- **Request ID or correlation ID:** links logs and operations originating from the same request.
- **Tenant ID:** scopes customer data in a multi-tenant system.
- **Principal or subject ID:** identifies the authenticated user.
- **Deadline:** the time by which the request must finish or stop processing.
- **Locale or timezone:** used for regional formatting and processing.
- **Trace metadata:** information needed to link spans or processing steps.

Java 21 does not define a universal `RequestContext` type for all applications. This is typically an application-designed type based on the data that genuinely needs to flow across processing layers.

The context should be small, semantically stable, and contain only necessary data. Avoid putting entire HTTP request/response objects, connections, large mutable entities, or access tokens into the context merely for global convenience.

## 2. Designing an Immutable RequestContext

A `record` is a suitable way to represent a data-oriented context. Record components are declared `final`, accessors are generated automatically, and values can be passed across layers without setters.

```java
import java.time.Instant;
import java.util.Map;
import java.util.Objects;

public record RequestContext(
        String requestId,
        String tenantId,
        String subjectId,
        Instant deadline,
        Map<String, String> attributes) {

    public RequestContext {
        Objects.requireNonNull(requestId, "requestId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(subjectId, "subjectId");
        Objects.requireNonNull(deadline, "deadline");
        attributes = Map.copyOf(attributes);
    }
}
```

The compact constructor validates required components and creates an unmodifiable copy of `attributes`. `Instant` and `String` are immutable types; copying the map prevents callers from mutating the map structure after the context is created.

Records are only shallowly immutable. If a context holds a mutable object, a reference to that object could still be used to mutate its internal state. Prefer immutable types, copied collections, or simple values so the context can be safely shared across tasks.

Create the context at the request ingress boundary after verifying trusted information:

```java
RequestContext context = new RequestContext(
        validatedRequestId,
        authenticatedTenant.id(),
        authenticatedPrincipal.subjectId(),
        requestDeadline,
        Map.of("source", "web"));
```

Do not take `tenantId` or `subjectId` from self-asserted client headers and treat them as authenticated identities. Build the context from the system's authentication and authorization results. Context helps carry information, but it does not replace authorization checks on protected operations.

## 3. Passing Context Directly via Method Parameters

The simplest and most transparent approach is to include the context in the signature of methods that need it:

```java
public OrderReceipt createOrder(
        RequestContext context,
        CreateOrderCommand command) {

    logger.info("Creating order requestId={} tenantId={}",
            context.requestId(), context.tenantId());

    return orderRepository.insert(
            context.tenantId(),
            context.subjectId(),
            command);
}
```

Callers immediately see what information the method requires. When reading the code, you can trace the context from request entry through services, repositories, or external clients.

You do not necessarily need to pass the entire `RequestContext` to every class. If a class only needs `tenantId`, consider passing `tenantId` alone; if multiple operations need request ID, deadline, and tenant together, passing the context keeps signatures concise and uniform. Choose the abstraction level according to each class's responsibility.

### Passing Context Across Multiple Layers

```java
public final class OrderService {
    private final InventoryService inventoryService;
    private final OrderRepository orderRepository;

    public OrderReceipt create(
            RequestContext context,
            CreateOrderCommand command) {

        inventoryService.checkAvailability(
                context.tenantId(), command.items());

        return orderRepository.save(context, command);
    }
}
```

Each call shows clearly which slice of context the next layer needs. If `InventoryService` only needs the tenant ID, it does not need to receive the whole context; the repository can take the context if it also needs the request ID or audit information.

The advantages of parameter passing are ease of testing, readability, thread independence, and no hidden state to clean up. The trade-off is that methods needing context must declare it in their signatures; when there are too many scattered parameters, a context record groups related metadata into a clear unit.

## 4. Passing Context Through an Executor Using Lambdas

When submitting a lambda, the lambda can capture the context variable from the enclosing scope. If the context is immutable, the task can use that same value even if the executor runs the task on a different thread:

```java
Future<Report> future = executor.submit(
        () -> reportService.generate(context, reportId));
```

This is explicit context passing: the lambda encapsulates a reference to `context`, and the service receives the context as a normal parameter. There is no need to assume the worker thread inherited data from the submitting thread.

When using `CompletableFuture`, capture the context in each stage that needs it:

```java
CompletableFuture<Invoice> invoice = CompletableFuture
        .supplyAsync(() -> invoiceService.load(context, invoiceId), executor)
        .thenApplyAsync(
                loaded -> invoiceService.enrich(context, loaded), executor);

CompletableFuture<InvoiceView> view = invoice.thenApply(
        loaded -> invoiceMapper.toView(context, loaded));
```

Callbacks can run on different threads depending on the stage type and executor. The context still propagates because each lambda holds a reference to the captured context variable. For stages without the `Async` suffix, the callback may execute on the thread that completed the previous stage or on the calling thread; do not rely on a specific thread to locate request context.

## 5. Using Callable and Runnable Wrappers

When applying the same context-passing convention across many tasks, you can create explicit wrappers. A wrapper accepts a context and an action parameterized by that context; when the executor runs the wrapper, it invokes the action with the encapsulated context.

```java
import java.util.Objects;
import java.util.concurrent.Callable;

@FunctionalInterface
interface ContextCallable<V> {
    V call(RequestContext context) throws Exception;
}

final class ContextTasks {
    private ContextTasks() {
    }

    static <V> Callable<V> callable(
            RequestContext context,
            ContextCallable<V> action) {

        Objects.requireNonNull(context, "context");
        Objects.requireNonNull(action, "action");
        return () -> action.call(context);
    }
}
```

Using the wrapper with `ExecutorService.submit()`:

```java
Future<Report> future = executor.submit(
        ContextTasks.callable(
                context,
                ctx -> reportService.generate(ctx, reportId)));
```

`ContextTasks.callable` returns a standard `Callable<Report>`. The executor does not need to know about `RequestContext`; the context is passed into the action directly inside the wrapper.

For tasks without a return value, you can create an analogous `Runnable` wrapper:

```java
import java.util.Objects;

@FunctionalInterface
interface ContextRunnable {
    void run(RequestContext context);
}

static Runnable contextualRunnable(
        RequestContext context,
        ContextRunnable action) {

    Objects.requireNonNull(context, "context");
    Objects.requireNonNull(action, "action");
    return () -> action.run(context);
}
```

Usage:

```java
executor.execute(contextualRunnable(context, ctx -> {
    auditService.record(ctx.requestId(), "ORDER_CREATED");
}));
```

The wrapper does not mutate threads, write to `ThreadLocal`, or require a special executor. It simply bundles the context with the action so data propagation is visible in the code.

## 6. Creating ContextualExecutor for Internal APIs

If many places in the application submit tasks with context, you can build an adapter whose API accepts the context directly:

```java
import java.util.Objects;
import java.util.concurrent.Executor;
import java.util.function.Consumer;

public final class ContextualExecutor {
    private final Executor delegate;

    public ContextualExecutor(Executor delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    public void execute(
            RequestContext context,
            Consumer<RequestContext> action) {

        Objects.requireNonNull(context);
        Objects.requireNonNull(action);
        delegate.execute(() -> action.accept(context));
    }
}
```

Caller usage:

```java
contextualExecutor.execute(context, ctx -> {
    notificationService.sendOrderCreated(ctx, orderId);
});
```

The adapter still relies on the injected executor to decide where execution happens. The difference is that the `execute(context, action)` signature requires callers to supply the context right at the submission site.

This is an internal application API, not a replacement for `java.util.concurrent.Executor`. When a return value or checked exceptions are needed, use a `Callable` wrapper and `ExecutorService.submit()` rather than forcing all work into `Consumer`/`Runnable`.

## 7. Passing Context Across Multiple Asynchronous Boundaries

Context must be forwarded every time a new task is created. If a task receives a context and submits a child task, the child task must also receive the context explicitly:

```java
Future<?> parent = executor.submit(
        ContextTasks.callable(context, ctx -> {
            auditService.recordStarted(ctx.requestId());

            executor.execute(contextualRunnable(ctx, childContext -> {
                reportService.writeAuditFile(childContext, reportId);
            }));

            return null;
        }));
```

The child task does not automatically obtain context from the worker running the parent task. The wrapper bundles the same context received by the parent task and forwards it to the child task.

In `CompletableFuture` pipelines, capture the context in each callback that needs it. If you extract a stage into a separate method, pass the context as a parameter to that method rather than assuming the new stage runs on the same thread.

## 8. Virtual Threads Do Not Change Context-Passing Principles

A virtual thread is a `Thread`, yet a task can be mounted onto different carriers over its lifetime. Context bound to the task's variables or wrapper stays with the task, independent of the carrier.

Example:

```java
Thread task = Thread.ofVirtual().start(() -> {
    orderService.create(context, command);
});

task.join();
```

The lambda captures the context just as with platform threads. If the virtual thread performs a blocking operation and unmounts, the reference to the context remains inside the virtual thread's execution state. When the task resumes on another carrier, it still uses the same context.

With `Executors.newVirtualThreadPerTaskExecutor()`, each task can run on its own virtual thread, but the executor does not define an application request context on its own. Pass the context into the task upon submission:

```java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Result> future = executor.submit(
            ContextTasks.callable(context,
                    ctx -> service.process(ctx, input)));
    Result result = future.get();
}
```

## 9. Comparing Parameter Passing, Wrappers, and ThreadLocal

| Approach | Where Is Context Stored? | Advantages | Points to Note |
|---|---|---|---|
| Method parameter | On the call and call stack | Explicit, easy to test, low coupling | Method signatures must expose the context |
| Lambda capture | In the task's closure | Concise, natural with executors and futures | Must capture the right context for each task |
| `Runnable`/`Callable` wrapper | In the task object | Standardizes passing across executors | Must wrap at every async boundary |
| `ThreadLocal` | Bound to the current thread | Useful when integrating APIs requiring ambient context | Executors reuse threads; requires managing set/remove and preventing cross-task leaks |

`ThreadLocal` does not automatically turn into a task-scoped request context. When using a thread pool, the same worker can run many sequential requests; without proper deletion, a later request can see an earlier request's data. Conversely, if a task moves to a different worker, the original worker's `ThreadLocal` data does not follow the task.

`InheritableThreadLocal` is also not a general solution for executors: values are inherited when a child thread is created, not on every task submission. Thread pool workers are usually created once and reused across many tasks. With virtual threads, creation-time inheritance may occur, yet it still does not replace an explicit context-passing contract between components and nested tasks.

If a logging or tracing library requires ambient context, an adapter may be needed at the integration boundary. Keep the business model based on explicit parameters or wrappers; the adapter is responsible for setting up and cleaning up the context for the task's exact scope, rather than letting every class read hidden state.

## 10. Deadlines and Cancellation Must Be Propagated Separately

Having a request ID in the context does not mean the task is automatically cancelled when the original request ends. Similarly, storing a deadline does not automatically apply timeouts to outbound API calls. Each layer must use that information to enforce appropriate timeouts.

Example computing remaining time before calling an HTTP service:

```java
import java.time.Duration;
import java.time.Instant;

static Duration remaining(RequestContext context) {
    Duration duration = Duration.between(Instant.now(), context.deadline());
    if (duration.isNegative() || duration.isZero()) {
        throw new IllegalStateException("Request deadline has expired");
    }
    return duration;
}
```

The calling layer can use the remaining time as the request timeout. Consider clocks and deadlines when propagating across machines; in distributed systems, pass absolute deadlines or time budgets under a clear convention while accounting for clock skew.

If task cancellation is needed, use an appropriate cancellation mechanism such as `Future.cancel(true)`, interruption, or the library's cancellation API. Context carries metadata and deadlines only; it does not automatically interrupt threads or abort I/O.

## 11. Security and Context Lifecycle

Request context often traverses many layers, so limit both its contents and lifetime:

- Include only genuinely required identifiers and metadata in the context.
- Derive tenant/principal from authenticated data; do not trust client-supplied values.
- Do not store passwords, access tokens, session secrets, or unnecessary sensitive data.
- Do not use context as a substitute for permission checks on data reads/writes.
- Use immutable collections or defensive copies to prevent mutation after task submission.
- Do not retain context longer than the task or workflow needs it; a hung task can pin the entire object graph referenced by the context.
- When logging, prefer request IDs and approved identifiers; avoid writing sensitive payloads to logs.

Context can be shared across tasks if it is immutable. If metadata needs to be added, create a new context rather than mutating a shared object. This prevents race conditions and clarifies which task received which version of the context.

## 12. Testing Context Propagation

Tests should verify that context reaches the right task, even when the task runs on another executor or completes asynchronously. You can use a context with a fixed request ID and verify that the output was produced using that exact context.

```java
RequestContext context = new RequestContext(
        "req-123", "tenant-a", "user-7",
        Instant.now().plusSeconds(5), Map.of());

Future<String> future = executor.submit(
        ContextTasks.callable(context,
                ctx -> ctx.requestId() + ":" + ctx.tenantId()));

assertEquals("req-123:tenant-a", future.get());
```

Cases worth testing:

1. Two concurrent requests with distinct request IDs and tenants do not mix contexts.
2. Child tasks receive the exact context of the submitting parent task.
3. `CompletableFuture` callbacks use the right context even when callbacks run on different threads.
4. Context is not mutated after the task has been submitted.
5. Expired deadlines are handled explicitly at the I/O or business layer.

## 13. Design Principles

1. Create context at the request boundary after authenticating identity and tenant.
2. Use records or immutable types to represent shared metadata.
3. Pass context as a parameter to methods that genuinely need it.
4. Use lambda capture or `Runnable`/`Callable` wrappers to pass context across executors.
5. Re-pass context explicitly to child tasks and each asynchronous callback.
6. Do not assume executors, platform threads, or virtual threads automatically inherit request context per task.
7. Keep context small, avoid secrets, and never use it in place of authorization.
8. Propagate deadlines and cancellation with enforceable mechanisms; merely storing metadata is not enough.

## 14. Summary

Passing request context via explicit parameters or wrappers keeps request data tied to the task rather than depending on whichever thread runs it. An immutable `RequestContext` can be passed through method signatures, captured in lambdas, wrapped in `Callable`/`Runnable`, or carried across `CompletableFuture` stages.

This approach works consistently with platform threads, executors, and virtual threads because context is attached to the task by explicit reference. Build context from trusted data, keep it small and immutable, re-pass it at every asynchronous boundary, and manage deadlines, cancellation, and security separately. `ThreadLocal` can still be useful at integration boundaries requiring ambient context, but it should not be the sole implicit mechanism for propagating request context across executors.

## References

- [Java SE 21 API — Executor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executor.html) — task execution contract and submission boundary.
- [Java SE 21 API — ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html) — submission, task lifecycle, and executor management.
- [Java SE 21 API — Callable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Callable.html) and [Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html) — representing value-returning tasks and observing completion.
- [Java SE 21 API — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — passing execution across completion stages and executors.
- [Java SE 21 API — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html) — thread-bound state and considerations when threads are reused.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — the virtual thread execution model and the distinction between tasks and carrier threads.
