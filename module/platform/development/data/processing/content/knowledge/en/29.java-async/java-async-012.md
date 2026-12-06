# Avoiding Sharing Request Context Across Unmanaged Tasks

## 1. Context: Asynchrony Changes Request Boundaries

In the **Java Async** chapter of the **DATA_PROCESSING** module, many pipelines read data, normalize, filter, transform, group, join, and aggregate over Java Collections, the Stream API, or I/O services. Whenever a stage is handed off to `CompletableFuture`, `ExecutorService`, a newly spawned thread, or a deferred consumer, code can execute **on a different thread and at a time when the original request has already ended**.

An HTTP request or processed message typically carries *request context*, such as:

- **Observability identifiers:** `requestId`, `correlationId`, `traceId`, and span details for tracing a pipeline.
- **Business scope:** `tenantId`, `accountId`, verified permissions, and authorized partitions or data groups.
- **Processing options:** locale/language, time zone, input format, and business rule version.
- **Operational constraints:** deadlines, load limits, cancellation state, or retry policies.

Context here refers to the information needed to interpret one unit of processing. It does not mean the entire HTTP request object, login session, open transaction, `EntityManager`, or arbitrary `ThreadLocal` variables.

**Core rule:** Pass into asynchronous stages only the necessary, already-validated values with an appropriate lifecycle. Prefer an **immutable snapshot passed explicitly as parameters**. Never assume context attached to the request thread will automatically appear on subsequent worker threads.

## 2. What Is an "Unmanaged" Task?

Within this lesson, an *unmanaged task* is work created or maintained without **the application's lifecycle/context management tracking it and propagating context properly**. Common examples:

| How It Starts | What Easily Gets Missed | Risk to Data Pipelines |
| --- | --- | --- |
| `new Thread(...).start()` from a request handler | Bypasses executor policies, lacks clear tie to request outcome | Lost context, hard to bound threads or handle errors |
| `CompletableFuture.runAsync(...)` or `supplyAsync(...)` without an executor | Typically runs on `ForkJoinPool.commonPool()`; framework does not propagate app context automatically | Missing `tenantId`, MDC, principal; hard to throttle I/O |
| Submitting to a custom `ExecutorService` and discarding the `Future` | No awaiting/tracking success, errors, timeouts, or cancellation | Writes may keep running after the request failed |
| `parallelStream()` inside a request | Element processing can jump across threads | Wrong thread context while filtering or joining data |
| Callbacks or queued tasks running after the request finishes | Request scope, transactions, or source resources may already be closed | Accessing expired objects; hard-to-reproduce bugs |

Even a framework-managed executor **does not automatically** propagate every kind of context. Always verify the actual configuration and contract of your runtime environment. Conversely, using your own executor remains safe when context is passed explicitly and resources and lifecycles are fully managed.

```mermaid
flowchart TD
    A["Receive request / message"] --> B["Authenticate and resolve permissions, tenant"]
    B --> C["Create immutable context snapshot"]
    C --> D["Launch pipeline on bounded executor"]
    D --> E["Read data scoped to tenant"]
    E --> F["Normalize, filter, and join"]
    F --> G["Save / return result"]
    G --> H["Track completion, errors, and timeouts"]
    D -. "Do not keep request alive unnecessarily" .-> I["End request scope"]
```

## 3. Why `ThreadLocal` Is Not an Async Context-Passing Channel

`ThreadLocal<T>` stores a value **per individual thread**. Many frameworks rely on it to bind request info, security principals, transactions, or logging context to the thread serving a request. For example, logging MDC commonly displays `requestId`; Spring Security typically holds `SecurityContext` in `SecurityContextHolder` via a thread-bound strategy by default.

The snippet below illustrates a common bug:

```java
import java.util.concurrent.CompletableFuture;

class UnsafeExample {
    static final ThreadLocal<String> CURRENT_TENANT = new ThreadLocal<>();

    void handleRequest(String tenantId) {
        CURRENT_TENANT.set(tenantId);
        try {
            CompletableFuture.runAsync(() -> {
                // This thread is usually not the request-handling thread.
                String tenant = CURRENT_TENANT.get();

                // tenant may be null, or hold a stale value
                // leaked from another task on a reused pool thread.
                System.out.println("Background tenant = " + tenant);
            });
        } finally {
            CURRENT_TENANT.remove();
        }
    }
}
```

**There is no contract** forcing `runAsync` to copy `CURRENT_TENANT` from the request thread to the worker thread. Code appearing to "work" in a small local test never proves safety when swapping executors or scaling load.

Another bug arises when a stage sets a `ThreadLocal` value and forgets to `remove` or restore the prior value. Worker threads in a pool are reused; subsequent work on the **same thread** can see data from an earlier task. In multi-tenant systems, this becomes an authorization breach or data leak.

`InheritableThreadLocal` is **not a general fix either**. Values are inherited only when a new child thread is created; pooled threads are usually pre-created and reused. Likewise, never assume thread-bound context travels intact across every `CompletableFuture` callback.

## 4. What Must Never Be Carried Raw Across Tasks

A task must never retain references to short-lived or request-mutable objects merely for "convenience."

| Object / Data | Why It Breaks | Better Alternative |
| --- | --- | --- |
| `HttpServletRequest`, `HttpServletResponse` | Tied to HTTP container processing lifecycle | Extract needed fields into immutable values before scheduling |
| Mutable request-scoped, session, or user-session objects | May expire, mutate, or lack thread safety | Snapshot minimal identifiers and business options needed |
| `EntityManager`, persistence session, open connection, or open transaction | Unsafe across threads and lifetimes | Each task opens and closes its own resources via proper management |
| Implicit `SecurityContextHolder` / principal via `ThreadLocal` | Worker threads may lack matching permissions/context | Pass trusted identity; authorize and enforce checks at access boundaries |
| Implicit MDC / trace context | Can go missing, drift, or leak across requests | Pass `requestId` explicitly; use properly scoped propagation libraries |
| Shared mutable `HashMap` / `ArrayList` as context | Concurrent writes cause race conditions or inconsistent results | Use records, immutable copies, or synchronization when truly required |

In particular, **never forward auth tokens, cookies, passwords, or raw headers into queues or logs** without explicit justification and protection. A client-supplied `tenantId` also does not automatically grant access: validate it against the authenticated identity before constructing business context.

## 5. Preferred Approach: Snapshot Immutable Context and Pass by Parameter

The following runs standalone on **Java 17+**. The pipeline simulates reading, normalizing, and saving an event. `RequestContext` is a small immutable record; every stage receives that exact context directly by parameter or valid lambda capture. Zero `ThreadLocal` usage and zero request-scope dependencies.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class RequestContextPipeline {
    record RequestContext(String requestId, String tenantId, Locale locale) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(locale, "locale");
        }
    }

    record RawEvent(String eventId, String tenantId, String payload) {}
    record NormalizedEvent(String eventId, String tenantId, String payload) {}
    record Receipt(
        String eventId,
        String requestId,
        String tenantId,
        String languageTag
    ) {}

    static CompletableFuture<RawEvent> readAsync(
            String eventId,
            RequestContext context,
            Executor ioExecutor) {

        return CompletableFuture.supplyAsync(() -> {
            // Simulate query. In a real DB, always filter
            // data by the authenticated tenant.
            return new RawEvent(eventId, context.tenantId(), "  paid  ");
        }, ioExecutor);
    }

    static NormalizedEvent normalize(
            RawEvent raw, RequestContext context) {

        if (!raw.tenantId().equals(context.tenantId())) {
            throw new SecurityException("Cross-tenant event");
        }

        return new NormalizedEvent(
            raw.eventId(),
            raw.tenantId(),
            raw.payload().strip().toUpperCase(Locale.ROOT)
        );
    }

    static CompletableFuture<Receipt> saveAsync(
            NormalizedEvent event,
            RequestContext context,
            Executor ioExecutor) {

        return CompletableFuture.supplyAsync(() -> {
            if (!event.tenantId().equals(context.tenantId())) {
                throw new SecurityException("Cross-tenant write");
            }

            // Real apps include tenant conditions in DB writes.
            System.out.printf(
                "request=%s tenant=%s value=%s%n",
                context.requestId(),
                context.tenantId(),
                event.payload()
            );

            return new Receipt(
                event.eventId(),
                context.requestId(),
                context.tenantId(),
                context.locale().toLanguageTag()
            );
        }, ioExecutor);
    }

    static CompletableFuture<Receipt> processAsync(
            String eventId,
            RequestContext context,
            Executor ioExecutor) {

        return readAsync(eventId, context, ioExecutor)
            .thenApply(raw -> normalize(raw, context))
            .thenCompose(event -> saveAsync(event, context, ioExecutor));
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

        // In a web app, extract these values from the authenticated
        // request before handing off to workers.
        RequestContext context = new RequestContext(
            "req-001",
            "tenant-A",
            Locale.forLanguageTag("vi-VN")
        );

        try {
            Receipt receipt = processAsync(
                "EV-100",
                context,
                ioExecutor
            ).orTimeout(2, TimeUnit.SECONDS).join();

            System.out.println(receipt);
        } finally {
            ioExecutor.shutdown();
        }
    }
}
```

A successful run outputs:

```text
request=req-001 tenant=tenant-A value=PAID
Receipt[eventId=EV-100, requestId=req-001, tenantId=tenant-A, languageTag=vi-VN]
```

**Design analysis:**

1. `RequestContext` is constructed **before launching** the pipeline, after authentication and authorization resolve data scope.
2. Its fields are `String` and `Locale`, holding no transactional resources or request references—ideal for an immutable snapshot.
3. `readAsync` and `saveAsync` accept `context` explicitly, independent of which thread runs callbacks. These are **I/O stubs**; real apps use actual queries/clients with timeouts and connection bounds.
4. `thenApply` performs a pure transformation on read results; `thenCompose` chains the dependent async write stage.
5. Checking `tenantId` catches inconsistencies, yet **never replaces** authorization and tenant filtering in real DB reads/writes.
6. The sample `ExecutorService` closes via `shutdown()`. Real services manage shared application-scoped executors centrally instead of creating pools per request.
7. `join()` sits at `main`'s boundary. In async HTTP servers, returning `CompletionStage` to the framework coordinator is usually better than blocking the request thread.

This design is the easiest to test: identical event and context inputs produce predictable outputs regardless of thread reuse order.

## 6. When a Library Requires `ThreadLocal`: Capture and Restore Scope Properly

Certain logging, tracing, or security libraries depend on thread-bound contexts. When you genuinely need to bridge with them, **capture at the right moment, install context only for the task's execution, and restore prior state in `finally`**.

The small snippet below illustrates decorating an `Executor` for a single custom `ThreadLocal`:

```java
import java.util.concurrent.Executor;

final class ContextAwareExecutor implements Executor {
    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    private final Executor delegate;

    ContextAwareExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    static void setRequestId(String requestId) {
        REQUEST_ID.set(requestId);
    }

    static void clearRequestId() {
        REQUEST_ID.remove();
    }

    static String currentRequestId() {
        return REQUEST_ID.get();
    }

    @Override
    public void execute(Runnable task) {
        // Capture on the SUBMITTING thread, not inside the worker.
        String captured = REQUEST_ID.get();

        delegate.execute(() -> {
            // Preserve any prior value in case the delegate reuses threads.
            String previous = REQUEST_ID.get();
            try {
                if (captured == null) {
                    REQUEST_ID.remove();
                } else {
                    REQUEST_ID.set(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    REQUEST_ID.remove();
                } else {
                    REQUEST_ID.set(previous);
                }
            }
        });
    }
}
```

Understand the **limitations** of this example: the wrapper captures `REQUEST_ID` only from whichever thread **actually calls `execute`**. If `thenApplyAsync` is scheduled by a stage-completing thread that no longer holds the context, the wrapper captures `null`. Tracing and security libraries often need dedicated scopes, tokens, or propagation rules. Thus, never treat a simple decorator as a universal solution for entire `CompletableFuture` chains.

With frameworks, prefer built-in, uniformly configured mechanisms: framework task decorators, tracing propagation utilities, or security context wrappers. Verify propagation across every boundary (request → executor → continuation → callback → message consumer) and control which fields propagate.

**For data transactions:** never "propagate" an open transaction or `EntityManager` by copying a `ThreadLocal`. Each task needs its own transaction boundary when touching a DB; design reads, transforms, and writes explicitly for consistency, idempotency, and partial failures.

## 7. Controlling Lifecycles, Errors, and Load

Propagating context accurately is necessary but insufficient. Background work must also belong to an **observable, terminable lifecycle**.

### 7.1. Keep a Handle to the Outcome

Avoid fire-and-forget like this:

```java
void acceptEvent(String eventId, RequestContext context) {
    CompletableFuture.runAsync(
        () -> persistEvent(eventId, context)
    ); // Discards future: caller has no idea if it succeeded or failed.
}
```

This is an anti-pattern snippet; `persistEvent` is an assumed business method. It is especially hazardous if the caller responds "saved" while the write is still running.

Instead, return `CompletionStage` or hand work off to a durable queue with clear receipts:

```java
CompletableFuture<Receipt> acceptEvent(
        String eventId,
        RequestContext context,
        Executor ioExecutor) {

    return processAsync(eventId, context, ioExecutor);
}
```

`acceptEvent` uses `RequestContext`, `Receipt`, and `processAsync` from earlier. The caller decides how to return the HTTP response, ACK messages, or retry based on the final outcome.

### 7.2. Timeouts and Cancellation Do Not Stop I/O Automatically

```java
CompletableFuture<Receipt> operation =
    processAsync("EV-100", context, ioExecutor);

CompletableFuture<Receipt> bounded =
    operation.orTimeout(2, TimeUnit.SECONDS);
```

`orTimeout` (Java 9+) completes **the target future** exceptionally upon expiration, with no guarantee of interrupting underlying reads/writes. Similarly, cancelling a `CompletableFuture` does not abort already-running I/O. Combine HTTP/JDBC timeouts, source-supported cancellation, retry caps, and idempotency keys to avoid duplicate writes after timeouts.

In batch, streaming, or distributed pipelines, HTTP requests may not exist at all. Bind context to the corresponding **unit of work**, such as `jobId`, `eventId`, `tenantId`, partition, and checkpoint. Across retries or remote consumers, carry needed identifiers in message metadata/schemas—never expect `ThreadLocal` to "follow" a queue.

### 7.3. Prevent Load Explosions

Having `CompletableFuture` does not permit spawning unbounded tasks. Launching `supplyAsync` DB queries for 50,000 records simultaneously exhausts connections, inflates queues, and triggers request timeouts.

Bound active tasks, I/O resources, batch sizes, and queues. Define backpressure or overload rejection policies. When enforcing per-tenant quotas from context, keep context bound **per record/work unit**—never in a shared mutable global mutated as tenants switch.

## 8. Observing and Verifying Correctness Under Concurrent Requests

Context propagation bugs often appear only when pools reuse threads or multiple tenants interleave. Test **context isolation**, not just single-future return values.

| Test Scenario | Expected Outcome |
| --- | --- |
| Tenant A and Tenant B requests interleave on the same pool | Zero records or logs leak across tenants; `requestId` matches each task |
| Callback executes on a different thread from the intake thread | Pipeline has full data via explicit context parameters |
| One stage throws an exception | Final Future fails; never reports saved; logs carry matching `requestId` |
| Task uses `ThreadLocal` propagation | After completion, prior value is restored or cleared in `finally` |
| Request responds before write finishes | Response contract clearly states "accepted for processing" if work is still pending |
| Timeout occurs mid-write | Never assumes task stopped; tracking and duplicate-write guards exist |
| Batch spans multiple partitions/tenants | Context stays accurate per record/batch, never overwritten by sibling branches |

In logs, include `requestId`, `jobId`, `eventId`, and `tenantId` per data-governance policy. Never attach sensitive payloads or credentials to context merely for logging. When using OpenTelemetry, verify child spans actually attach to the proper parent span; logging `requestId` **does not prove** trace context propagated.

## 9. Checklist for `DATA_PROCESSING`

Before introducing asynchrony into normalization, filtering, grouping, joining, or write pipelines, confirm:

1. All required context fields are **extracted, validated, and packaged immutably** before leaving the request boundary.
2. Every stage receives explicit parameters or verified scoped propagation; never read request `ThreadLocal` values implicitly.
3. No references to HTTP requests, transactions, connections, request-scoped objects, or shared mutable collections escape safe lifetimes.
4. Executors follow application lifecycles with bounded concurrency and error policies; every future or queued item has a tracked outcome path.
5. Authorization and tenant isolation are enforced **at data access boundaries**, alongside passing `tenantId`.
6. Timeouts, retries, cancellation, idempotency, checkpoints, and backpressure match batch, streaming, and distributed requirements.
7. Interleaved multi-request tests on small thread pools check for missing context or leaked state across thread reuse.

**Key takeaway:** request boundaries and thread boundaries diverge under asynchronous execution. Safe design starts with **minimal, immutable context passed explicitly**, adding framework-supported propagation only when libraries strictly require it. That keeps results, authorization, logs, and load limits intact even as work spans multiple threads or outlives the original request.
