# Callable, DeferredResult, and Asynchronous Processing in Spring MVC

## 1. Why Does Spring MVC Need Asynchronous Request Processing?

Suppose a REST API exposes `GET /api/reports/{id}/summary`: computing the report summary takes 2–4 seconds of reading and aggregation. If the Spring MVC controller runs synchronously, a **servlet request thread** must wait until the service finishes. With hundreds of concurrent slow requests, the servlet container's thread pool can be exhausted even when CPU is not saturated.

Spring MVC supports **Servlet asynchronous processing**: once the controller returns an async handle, the initial request thread is released back to the container; the result is processed later, typically via an **ASYNC dispatch** so Spring MVC can finish writing the response.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Servlet container
    participant M as Spring MVC
    participant W as Worker / external event
    C->>S: GET /api/reports/r-42/summary
    S->>M: REQUEST dispatch on servlet thread
    M-->>S: Callable or DeferredResult
    Note over S,M: startAsync, release request thread
    S-->>C: Connection stays open, no final HTTP result yet
    W-->>M: Result or exception ready
    M->>S: ASYNC dispatch
    S->>M: Process result, render response
    S-->>C: HTTP 200/4xx/5xx + body
```

**Common pitfall:** releasing the request thread **does not mean** abandoning an in-flight request or turning all I/O non-blocking. `Callable` typically runs blocking work on **another thread**; `DeferredResult` can be completed from a callback/event without holding a dedicated waiting worker thread. The HTTP connection still consumes resources; timeouts, concurrency limits, and backpressure remain essential.

This lesson belongs to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module: designing REST APIs around resources, URIs, methods, and statuses; implementing data contracts, pagination, caching, idempotency, security, error handling, and Java/Spring testing.

**After this lesson, you can:** describe the `REQUEST → startAsync → result → ASYNC dispatch` lifecycle; choose between `Callable` and `DeferredResult`; configure bounded executors and timeouts; avoid races, memory leaks, and security bugs in callbacks; and write `MockMvc` tests for async results.

## 2. Three Models to Distinguish

### 2.1. Synchronous Controller

```java
@GetMapping("/sync")
public ReportSummary getSync() {
    return reportService.computeSummary(); // Request thread waits for result.
}
```

The request thread executes `computeSummary()` and serializes the response. Simple and optimal when queries are fast, yet slow I/O ties up the servlet pool's capacity to accept incoming requests.

### 2.2. `Callable<T>`: MVC Schedules Work on an Executor

```java
@GetMapping("/callable")
public Callable<ReportSummary> getCallable() {
    return () -> reportService.computeSummary();
}
```

Spring MVC receives the `Callable`, starts async processing, and runs it on the configured `AsyncTaskExecutor`. When `Callable` returns a value or throws an exception, Spring triggers a dispatch to render the response or handle errors via MVC.

If `computeSummary()` uses blocking JDBC/HTTP clients, **the worker thread still blocks**. The main benefit is freeing the **servlet request thread**, not eliminating thread or connection needs.

### 2.3. `DeferredResult<T>`: Work Completed Externally

```java
@GetMapping("/deferred")
public DeferredResult<String> getDeferred() {
    DeferredResult<String> result = new DeferredResult<>(10_000L);
    eventRegistry.register(result); // Callback will call setResult later.
    return result;
}
```

The application returns a result placeholder; an **event, message callback, async client completion, or external task** later calls `result.setResult(value)` or `result.setErrorResult(error)`. Spring MVC does not have to dedicate a `Callable` thread for the entire wait.

`DeferredResult` **does not spawn threads, register message listeners, or perform timeout cleanup on its own**. Those belong to the application.

### 2.4. Decision Table

| Aspect | `Callable<T>` | `DeferredResult<T>` |
| --- | --- | --- |
| Who produces the result? | Function run by MVC in an executor | External code calling `setResult` / `setErrorResult` |
| Best suited for | Bounded task with clear start and end | Waiting on events, long-polling, callbacks, or off-request completion |
| Thread while waiting | Often **holds a worker thread** if I/O blocks | Needs no dedicated thread just to wait |
| Executor control | Via `configureAsyncSupport` / `WebAsyncTask` | Via app-managed executor/event loop/job |
| Common bugs | Worker pool exhaustion, unbounded queues, downstream blocking | Leaked waiters, post-timeout callbacks, races, missed events |
| HTTP outcome | Still decided by controller/service | Still decided by code calling `setResult` |

**Do not reach for async merely because an endpoint gets high traffic.** For fast operations, async/dispatch bookkeeping adds unnecessary overhead. For tasks lasting minutes, holding an HTTP connection open is usually less reliable than **`202 Accepted` + a pollable operation resource**.

## 3. Servlet Async Lifecycle and Final HTTP Status

Spring MVC builds on Servlet async support, not a second request from the client:

1. The Servlet container accepts the request under dispatcher type **`REQUEST`**.
2. `DispatcherServlet` calls the controller; MVC receives a `Callable` or `DeferredResult`.
3. The request enters async mode (`startAsync`); the initial thread returns to the pool while **the response stays open**.
4. When a result/error/timeout occurs, Spring initiates an **`ASYNC` dispatch** in the container.
5. MVC resumes with message converters, exception handlers, and response completion.

Servlet async support must be enabled across involved servlets/filters. Spring Boot usually auto-configures it with starters, yet **custom filters**, security, tracing, or WAR deployments must verify `asyncSupported` and dispatcher types.

### 3.1. Do Not Confuse Servlet Async with HTTP `202 Accepted`

A `Callable<ResponseEntity<ReportSummary>>` completing after 3 seconds with `200` is still **one HTTP request waiting for its final answer**, not an immediate `202`. Conversely:

```http
POST /api/report-operations HTTP/1.1
Content-Type: application/json
Idempotency-Key: demo-create-42

{"reportId":"r-42"}
```

```http
HTTP/1.1 202 Accepted
Location: /api/report-operations/op-42
Content-Type: application/json
Retry-After: 3

{"id":"op-42","status":"PENDING"}
```

In that pattern, the server **durably accepted an operation**, the client ends the request, and then polls GET on the status URI. Never emit `202` merely because a controller returns `Callable` or `DeferredResult`; `202` must express the business semantics "accepted, not yet finished."

### 3.2. Heterogeneous Timeouts Across Layers

Spring MVC, the servlet container, gateways, clients, and databases each enforce **independent timeouts**. A gateway may return `504` or the client may disconnect while the worker keeps running. **A 20-second MVC timeout does not automatically cancel a 60-second JDBC query**: configure downstream deadlines/timeouts and cancellation where supported; finishing the HTTP response does not prove side effects stopped.

## 4. Callable: Use Cases and Tradeoffs

`Callable` fits when freeing the request thread while a blocking call runs on another worker, such as report aggregation finishing within the HTTP SLA. It is **ill-suited** for holding thousands of requests indefinitely waiting for external messages.

### 4.1. Controller Returning Explicit HTTP Result Types

Example fetching a summary from an internal data store:

```java
package example.reports.api;

import java.security.Principal;
import java.util.concurrent.Callable;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record ReportSummary(String reportId, long rows, long totalMinor) {}

interface ReportQueryService {
    ReportSummary summaryVisibleTo(String actor, String id);
}

@RestController
@RequestMapping("/api/reports")
public class ReportController {
    private final ReportQueryService query;

    public ReportController(ReportQueryService query) {
        this.query = query;
    }

    @GetMapping("/{id}/summary")
    public Callable<ResponseEntity<ReportSummary>> summary(
            @PathVariable("id") String id, Principal principal) {
        String actor = principal.getName();
        return () -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(query.summaryVisibleTo(actor, id));
    }
}
```

Request:

```http
GET /api/reports/r-42/summary HTTP/1.1
Authorization: Bearer <test-token>
Accept: application/json
```

Success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"reportId":"r-42","rows":850,"totalMinor":4100000}
```

`Principal` is captured during the initial request and `actor` is passed explicitly to the service. The service **must** verify permissions on the report rather than assuming a valid token grants access to every ID. If `Callable` throws an exception (e.g., report missing or unauthorized), MVC routes it through error handling; never catch `Exception` and return `200` with an `"error"` string that breaks the contract.

Blocking JDBC/JPA still ties up the worker thread and DB connection; never size the executor past DB capacity. With transactions/JPA, open the service transaction on the **worker thread**, never reusing a session from the initial servlet thread. Verify `SecurityContext`/MDC propagation across threads (Section 8).

## 5. Configuring Bounded Async Executors and Timeouts

Never let bulk blocking tasks run on a default executor without understanding its queue/thread behavior. In Spring MVC, configure the `Callable` executor and global timeout via `WebMvcConfigurer`:

```java
package example.reports.config;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.web.servlet.config.annotation.AsyncSupportConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class MvcAsyncConfiguration implements WebMvcConfigurer {

    private final AsyncTaskExecutor executor;

    public MvcAsyncConfiguration(
            @Qualifier("mvcAsyncExecutor") AsyncTaskExecutor executor) {
        this.executor = executor;
    }

    @Bean("mvcAsyncExecutor")
    public static ThreadPoolTaskExecutor mvcAsyncExecutor() {
        ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
        pool.setCorePoolSize(8);
        pool.setMaxPoolSize(24);
        pool.setQueueCapacity(80);
        pool.setThreadNamePrefix("mvc-report-");
        pool.initialize();
        return pool;
    }

    @Override
    public void configureAsyncSupport(AsyncSupportConfigurer configurer) {
        configurer.setTaskExecutor(executor);
        configurer.setDefaultTimeout(15_000L); // milliseconds
    }
}
```

Numbers above are for study; size pools based on latency, DB connections, peak traffic, and SLOs. A bounded queue surfaces overload promptly; rejected tasks need controlled error responses and metrics.

Do not share the `Callable` pool with long-running background jobs; isolate workloads or move long jobs to a **durably persisted** queue.

### 5.1. Timeouts Only Govern Waiting Connections

`configureAsyncSupport(...setDefaultTimeout)` sets the default async timeout. You can use **`WebAsyncTask`** to specify per-`Callable` timeouts and executors, or pass `DeferredResult<>(timeoutMillis)` per request. MVC timeouts do not replace:

- Deadlines on HTTP/JDBC calls inside the worker.
- Downstream read/connect timeouts and transaction timeouts.
- Gateway/browser idle/read timeouts.
- Canceling external work when a client disconnects.

For clients waiting on quick results, pick a timeout **below known gateway limits** with a safety margin, while also bounding backend execution and handling uncertain post-error outcomes. If work takes minutes, prefer `202 + Location` over holding open HTTP requests.

## 6. DeferredResult and Long Polling: Waiting for State Changes

An API tracks operations through `PENDING → PROCESSING → SUCCEEDED`. A client wants to wait up to 10 seconds and get notified when `revision` advances:

```http
GET /api/operations/op-42/wait?afterRevision=3 HTTP/1.1
Authorization: Bearer <test-token>
Accept: application/json
```

When a newer revision arrives:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"op-42","revision":4,"status":"SUCCEEDED"}
```

If **nothing changes** within 10 seconds, a contract can return:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
Retry-After: 1
```

Here `204` means **no new representation observed during the wait window**, not that the operation finished. Clients can wait per `Retry-After` and issue a fresh GET with `afterRevision=3`. Permission failures or missing resources must fail immediately with `401/403/404` per policy rather than holding the connection until timeout.

### 6.1. Exactly-Once Completion for an HTTP Request

A `DeferredResult<T>` follows these steps:

1. Create `DeferredResult` with a finite timeout.
2. Register the waiter with the event source; **register cleanup callbacks**.
3. Re-read state after registration so updates right around subscription are not missed.
4. On event arrival, re-verify permissions and new state, then call `setResult`.
5. On failure, call `setErrorResult`; on timeout, supply a timeout response if policy requires.
6. Upon completion **for any reason**, unregister the waiter to avoid retaining memory.

`setResult`/`setErrorResult` lets **only one result win**; late callbacks cannot emit a second HTTP response. However, emitting one HTTP response does not guarantee business **side effects** ran only once.

### 6.2. Long-Poll Controller Example with Register–Recheck

This example uses `ConcurrentHashMap` to simplify coordination on **a single instance**. Across multiple replicas, use an event bus or sticky/pubsub routing while still reading state from an authoritative store.

```java
package example.operations.api;

import java.security.Principal;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.context.request.async.DeferredResult;

record OperationView(String id, long revision, String status) {}

interface OperationStatusService {
    // Every read verifies actor's permission on the operation.
    OperationView findVisibleTo(String actor, String operationId);
}

@RestController
@RequestMapping("/api/operations")
public class OperationLongPollController {

    private final OperationStatusService statusService;
    private final ConcurrentMap<String, Set<Waiter>> waiters =
            new ConcurrentHashMap<>();

    private record Waiter(
            String actor, long afterRevision,
            DeferredResult<ResponseEntity<OperationView>> response) {}

    public OperationLongPollController(OperationStatusService statusService) {
        this.statusService = statusService;
    }

    @GetMapping("/{id}/wait")
    public DeferredResult<ResponseEntity<OperationView>> waitForChange(
            @PathVariable("id") String id,
            @RequestParam("afterRevision") long afterRevision,
            Principal principal) {

        if (afterRevision < 0) {
            throw new IllegalArgumentException("Invalid revision");
        }
        String actor = principal.getName();
        // Do not register waiter before object-level authorization passes.
        OperationView initial = statusService.findVisibleTo(actor, id);

        DeferredResult<ResponseEntity<OperationView>> deferred =
                new DeferredResult<>(10_000L);
        Waiter waiter = new Waiter(actor, afterRevision, deferred);

        deferred.onTimeout(() -> deferred.setResult(
                ResponseEntity.status(204)
                    .header(HttpHeaders.CACHE_CONTROL, "no-store")
                    .header(HttpHeaders.RETRY_AFTER, "1")
                    .build()));
        deferred.onCompletion(() -> unregister(id, waiter));

        if (initial.revision() > afterRevision) {
            deferred.setResult(ok(initial));
            return deferred;
        }

        register(id, waiter);
        // Recheck after register: never miss updates during subscription window.
        try {
            OperationView latest = statusService.findVisibleTo(actor, id);
            if (latest.revision() > afterRevision) {
                deferred.setResult(ok(latest));
            }
        } catch (RuntimeException error) {
            deferred.setErrorResult(error);
        }
        return deferred;
    }

    // Invoked after the update event has durably committed.
    public void onOperationUpdated(String id) {
        Set<Waiter> targets = waiters.get(id);
        if (targets == null) return;
        for (Waiter waiter : targets) {
            try {
                OperationView latest = statusService.findVisibleTo(
                        waiter.actor(), id);
                if (latest.revision() > waiter.afterRevision()) {
                    waiter.response().setResult(ok(latest));
                }
            } catch (RuntimeException error) {
                waiter.response().setErrorResult(error);
            }
        }
    }

    private void register(String id, Waiter waiter) {
        waiters.compute(id, (key, current) -> {
            Set<Waiter> set = current == null
                ? ConcurrentHashMap.<Waiter>newKeySet() : current;
            set.add(waiter);
            return set;
        });
    }

    private void unregister(String id, Waiter waiter) {
        waiters.computeIfPresent(id, (key, set) -> {
            set.remove(waiter);
            return set.isEmpty() ? null : set;
        });
    }

    private static ResponseEntity<OperationView> ok(OperationView value) {
        return ResponseEntity.ok()
                .header(HttpHeaders.CACHE_CONTROL, "no-store")
                .body(value);
    }
}
```

**Why does rechecking matter?** If state changed after the initial read yet before the waiter registered, the event may have already fired. A second read right after registration guarantees the client still observes the new revision from authoritative storage. Both event publishers and readers must respect commit ordering; if DB replicas lag, define an explicit consistency policy.

**Limitations of the example:** the waiter map lives in single-instance RAM with no quotas, no persistence across restarts, and no multi-node broadcast. `onOperationUpdated` is an example callback, **not an HTTP endpoint**; invoke it from a reliable listener after operation commit. Before production, bound total/per-user/per-operation waiters, clean up on disconnect, avoid blocking DB queries directly on broker event threads, and provide a polling fallback for missed events.

## 7. Timeouts, Exceptions, and Connection Lifecycles

### 7.1. One Response Has Only One Final Outcome

`DeferredResult.setResult(value)` and `setErrorResult(error)` indicate whether the result was accepted; late callbacks cannot emit a second response. MVC handles results/errors via **`ASYNC` dispatch**, while the application owns waiter cleanup, exception mapping, metrics, and resource cleanup when clients disconnect.

For `Callable`, if a single endpoint needs its own timeout, use **`WebAsyncTask<T>`**:

```java
@GetMapping("/{id}/summary-with-deadline")
public WebAsyncTask<ResponseEntity<ReportSummary>> timedSummary(
        @PathVariable("id") String id, Principal principal) {
    String actor = principal.getName();
    WebAsyncTask<ResponseEntity<ReportSummary>> task = new WebAsyncTask<>(
        8_000L,
        () -> ResponseEntity.ok(query.summaryVisibleTo(actor, id)));
    task.onTimeout(() -> ResponseEntity.status(503)
        .header("Retry-After", "2").build());
    return task;
}
```

This is an **illustrative method inside `ReportController` from Section 4**, importing `org.springframework.web.context.request.async.WebAsyncTask`; not a standalone controller. `503 Service Unavailable` is **this example's policy**, not a mandatory status for all async timeouts. On upstream errors, never assume clients may safely retry **side-effecting** operations.

### 7.2. Exceptions and Problem Details

If `Callable` throws `ReportNotFoundException`, use `@RestControllerAdvice` with `@ExceptionHandler` returning `404` and `ProblemDetail` rather than `200` with an error string. Authentication/authorization failures must map per Spring Security/service policy (`401/403` or deliberate `404`); never leak resource details or stack traces in async errors.

A `DeferredResult` can complete when a timeout fires **simultaneously** with an arriving event; policies must let one winner settle while the other stops altering the response. A `204` timeout in the long-poll example only means *"no change observed during the wait window,"* **not** that the operation failed.

### 7.3. Client Canceling Wait Is Not Business Cancellation

On GET/long-poll, a client closing the socket usually only means it stopped listening for the response. A committed backend job keeps running. For state-changing endpoints, provide an **explicit cancellation contract** (`POST /operations/{id}/cancellation-requests` or matching resource) enforcing idempotency, permissions, and business rules; never equate `socket closed` with rollback.

## 8. Security and Cross-Thread Context

### 8.1. Authorize Before Waiting and Before Returning Data

Never let a client guess an `operationId` and attach watchers to arbitrary jobs across the system. `OperationStatusService.findVisibleTo(actor, id)` in Section 6 must verify identity, tenant, read permissions, and resource visibility **before registering**. When an event arrives, re-read through the same service so revoked permissions prevent data delivery.

Example:

```http
GET /api/operations/op-42/wait?afterRevision=3 HTTP/1.1
Authorization: Bearer <token-from-another-tenant>
```

The response must return `403 Forbidden` or `404 Not Found` per hiding policy; **never** report `SUCCEEDED` and rely on UI hiding. Never treat `afterRevision` as access proof: it is merely client-supplied input.

### 8.2. SecurityContext, MDC, and RequestContextHolder

- `Callable` integrates with Spring Security via `WebAsyncManager` to propagate `SecurityContext` when run through MVC in matching configs. **Do not generalize** this to arbitrary custom tasks/callbacks or `CompletableFuture`.
- Callbacks completing `DeferredResult` from a message listener **do not automatically inherit** the old servlet thread's `SecurityContext`, tenant, or MDC. Pass **verified principal ID, tenant ID, and trace ID** as immutable values or use controlled context propagation.
- Thread pools reuse threads; setting `ThreadLocal`/MDC without `finally` cleanup leaks one user's context into another user's request.
- **Never retain `HttpServletRequest` or JPA sessions** to read lazily inside callbacks after the request thread has returned. Extract only needed values and start a fresh service transaction if DB access is required.

If the app uses custom auth/tracing filters, verify behavior across both `REQUEST` and `ASYNC` dispatches per servlet/filter config. Never assume a filter always re-runs or runs only once; tune `OncePerRequestFilter` and dispatcher registrations as needed.

### 8.3. Preventing Long Polling from Becoming Resource Exhaustion

A client can open hundreds of `GET /wait` connections using minimal CPU while holding file descriptors, sockets, waiter entries, and proxy slots. Mitigations:

- Cap waiters **globally, per user, per tenant, and per operation**, with clear status/rate-limit policies.
- Finite timeouts, cleanup on `onCompletion`, disconnect, error, and graceful shutdown.
- Limit reconnect frequency; clients apply backoff + jitter on `204`, `429`, or `503`.
- Never store tokens, sensitive bodies, or `HttpServletRequest` in waiter registries.
- Bound callback executors so an event burst does not trigger thousands of simultaneous DB queries.

`DeferredResult` does not provide **backpressure**. If serving tens of thousands of concurrent subscribers or continuous streams, consider **SSE** (`SseEmitter`), WebSockets, or WebFlux/reactive stacks depending on requirements, infrastructure, and ops maturity; those also require auth, connection caps, and reconnect handling.

## 9. Testing `MockMvc` Across the Async Lifecycle

For controllers returning `Callable` or `DeferredResult`, tests must assert **async processing started**, then call `asyncDispatch` to assert the final response. Checking `status().isOk()` on the initial dispatch may miss the real result.

### 9.1. Testing Callable

```java
package example.reports.api;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class ReportCallableTest {
    @Test
    void respondsAfterAsyncDispatch() throws Exception {
        ReportQueryService service = (actor, id) ->
            new ReportSummary(id, 850, 4100000);
        var mvc = MockMvcBuilders
            .standaloneSetup(new ReportController(service)).build();

        MvcResult pending = mvc.perform(
                get("/api/reports/r-42/summary")
                    .principal(() -> "alice"))
            .andExpect(request().asyncStarted())
            .andReturn();

        mvc.perform(asyncDispatch(pending))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reportId").value("r-42"))
            .andExpect(jsonPath("$.rows").value(850));
    }
}
```

### 9.2. Testing DeferredResult When an Event Arrives

```java
package example.operations.api;

import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class OperationLongPollTest {
    @Test
    void eventCompletesPendingRequest() throws Exception {
        AtomicReference<OperationView> state =
            new AtomicReference<>(new OperationView("op-42", 3, "PENDING"));
        OperationStatusService service = (actor, id) -> state.get();
        var controller = new OperationLongPollController(service);
        var mvc = MockMvcBuilders.standaloneSetup(controller).build();

        MvcResult pending = mvc.perform(
                get("/api/operations/op-42/wait")
                    .param("afterRevision", "3")
                    .principal(() -> "alice"))
            .andExpect(request().asyncStarted())
            .andReturn();

        state.set(new OperationView("op-42", 4, "SUCCEEDED"));
        controller.onOperationUpdated("op-42");
        mvc.perform(asyncDispatch(pending))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.revision").value(4))
            .andExpect(jsonPath("$.status").value("SUCCEEDED"));
    }
}
```

Both tests verify only **HTTP wiring and callbacks**. `standaloneSetup` does not prove Spring Security filter chains, cluster pub/sub, DB consistency, container timeouts, or high load.

| Additional Test | What to Verify |
| --- | --- |
| `Callable` throws exception | MVC advice emits expected status/Problem Details after `asyncDispatch` |
| `DeferredResult` times out | Bodyless `204` response, waiter cleaned up |
| Event arrives during registration | Register–recheck never misses new revisions |
| Duplicate / post-timeout events | Single response emitted, no leaked waiters |
| Cross-tenant caller | Rejected with 403/404, zero data returned |
| 100–1,000 waiters or full executor | Quotas, metrics, backpressure, and overload responses hold |
| Multi-replica, event on another node | Broadcast/fallback works without hanging forever |

## 10. Scenario Exercise

An order management system has two requirements:

1. `GET /api/orders/{id}/cost-breakdown`: DB computation, usually 500 ms, occasionally 5 seconds.
2. `GET /api/operations/{id}/wait?afterRevision=7`: up to 10 seconds waiting for shipping status changes; multiple clients may wait on the same operation concurrently.

**Choose** among `Callable`, `DeferredResult`, or `202 + status resource`; specify timeouts, responses for success/unchanged/unauthorized, and three tests.

**Hint:** use `Callable` for bounded computation with a clear end, sizing the worker pool to DB capacity. Use `DeferredResult` for long-polling, registering the waiter then re-reading `revision`, returning `200` on change and `204` after 10 seconds; verify permissions per order/operation on every read. If computation grows into multi-minute jobs, switch to a `POST` creating a durable operation returning `202 + Location`, followed by status GETs. Test timeout/cleanup, concurrent register-event races, and tenant authorization; use integration tests to verify queues/backpressure.

## 11. Conclusion

**`Callable`** offloads a task onto an MVC-managed executor; **`DeferredResult`** lets an external event/callback complete an HTTP request. Both free servlet request threads, yet **neither makes JDBC non-blocking, guarantees exactly-once execution, nor replaces authorization or downstream timeouts**. Sound design demands bounded executors, explicit lifecycle/cleanup, context/tenant protection, and thorough `asyncDispatch` testing.
