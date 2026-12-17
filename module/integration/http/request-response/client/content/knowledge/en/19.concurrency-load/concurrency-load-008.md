# Propagating Context Across Threads, Reactor Context, and Callbacks

## 1. The problem: HTTP call succeeds, yet logs, traces, or permissions are wrong

An Order service handles hundreds of concurrent requests. Each request carries a correlation ID (`correlationId`), tenant, authentication info, and a processing deadline (`deadline`). The service calls Inventory over HTTP to check stock. In a simple synchronous request, logs match cleanly:

```text
[http-nio-8080-exec-3] cid=req-71 tenant=shop-a GET /orders
[http-nio-8080-exec-3] cid=req-71 tenant=shop-a GET inventory
```

Once a step moves to `CompletableFuture.supplyAsync`, a JDK `HttpClient` callback, or `WebClient.flatMap`, context can vanish—or worse—**carry another request's values**:

```text
[http-nio-8080-exec-3] cid=req-71 tenant=shop-a start
[ForkJoinPool.commonPool-worker-2] cid=null   tenant=null  inventory callback
[reactor-http-nio-4]        cid=req-62 tenant=shop-b decode response (!)
```

This is not an HTTP transport bug. The request URI, headers, and response body are fine; the failure is **context propagation**: data tied to one *logical operation* was stored in a thread while subsequent execution hopped to another thread, callback, or subscription.

This lesson belongs to the **Concurrency and Load** chapter of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module. The module targets reliable HTTP clients—from URIs, headers, methods, responses, and authentication to timeouts, retries, connection management, error handling, observability, and abnormal network testing using JDK `HttpClient`, Spring `RestClient`/`WebClient`, and compatible stacks.

After this lesson, you will be able to:

1. Distinguish **thread-bound context**, **Reactor Context**, and **context captured/restored in callbacks**.
2. Preserve MDC and correlation IDs across thread pools, `CompletableFuture`, JDK `HttpClient.sendAsync`, and OkHttp callbacks.
3. Use `contextWrite`, `deferContextual`, `ContextView`, and `transformDeferred` in WebClient/Reactor.
4. Understand limitations of automatic context propagation and Micrometer Context Propagation.
5. Separate **trace context**, **security principal**, **tenant**, **deadline**, and sensitive data, without blindly trusting inbound headers.
6. Design safe cleanup, cancellation, retries, and logging under high load.
7. Write tests proving **context stays accurate per request, never leaks across requests, and survives thread hops**.

> **Version note:** Examples use Java 17+, SLF4J/MDC, Spring Framework 6.x / Spring Boot 3.x, Reactor 3.5+, and JDK `HttpClient`. Micrometer Context Propagation, Reactor Hooks, and Spring Security APIs vary by version. Snippets illustrate individual application parts; when assembling a project, lock compatible BOM versions and confirm instrumentation is enabled. Never assume frameworks propagate every `ThreadLocal` automatically.

## 2. What belongs in "Context", and should all of it be propagated?

Context is not a grab-bag safe to copy everywhere. Each item has distinct **provenance, lifecycle, sensitivity, and consumers**:

| Item | Purpose | Where to store/propagate | Risk |
| --- | --- | --- | --- |
| `correlationId` | Correlate logs for one logical request | Structured logs, MDC at thread boundaries, header per contract | Missing/colliding across requests, high cardinality |
| Trace / span context | Observe distributed call graph | Tracing `Context`/instrumentation; W3C Trace Context | Disconnected spans, wrong parent |
| Tenant ID | Scope data, quotas, and routing | Verified auth context or **explicit parameters** | Cross-tenant data mixing |
| User principal / permissions | Authorization decisions | Security framework + validation at each trust boundary | Spoofing if external headers trusted |
| Remaining deadline | Halt expired work, cap retries | Explicit `Deadline` / request options | Resetting timeouts in callbacks |
| Locale | Output formatting / language | Explicit request context or framework locale context | Wrong formatting for user |
| Baggage | Whitelisted metadata along trace | Controlled tracing baggage | Leaking PII/secrets in headers |
| Transaction / DB session | Bound to active transaction | Transaction manager, controlled async boundaries | Invalid across thread hops, leaked transactions |
| Auth token / API key | Downstream authentication | Scoped credential provider / request interceptor | Leaking to wrong tenant or host |

**Principle:** separate **observability context** from **authoritative inputs driving security or business decisions**. An `X-Tenant-Id` header sent by an Internet client must never be trusted as an authenticated tenant. Never stuff `SecurityContext` or access tokens into MDC or W3C baggage out of convenience.

## 3. Three propagation models: thread, subscription, and callback

```mermaid
flowchart TD
    A["HTTP request arrives"] --> B{"Execution model"}
    B -->|Servlet / synchronous| C["ThreadLocal / SLF4J MDC"]
    B -->|Reactor / WebFlux| D["Reactor Context per Subscriber"]
    B -->|Future / SDK callback| E["Capture immutable snapshot"]
    C --> F["Crosses threads via Executor?"]
    F -->|Yes| G["Wrap task: install & restore"]
    F -->|No| H["Scoped try/finally cleanup"]
    D --> I["contextWrite / deferContextual"]
    E --> J["Executor / callback wrapper"]
    G --> K["Outbound HTTP call + telemetry"]
    H --> K
    I --> K
    J --> K
```

| Mechanism | Context bound to | Crosses threads automatically? | Right approach |
| --- | --- | --- | --- |
| `ThreadLocal<T>` | One JVM thread | **No** by default | Explicit capture/restore or framework support |
| SLF4J MDC | Current thread (implementation-dependent) | No by default | Copy MDC map, install scoped, restore previous |
| `InheritableThreadLocal<T>` | Initialized when **spawning a child thread** | Sometimes, yet breaks under thread pool reuse | Avoid as general async propagation |
| Reactor `Context` | One subscription/subscriber chain | Follows reactive signals across schedulers | `contextWrite`, `deferContextual`, proper operators |
| `CompletableFuture` | Completion stage / callback path | Does not copy caller `ThreadLocal` | Context snapshot + executor/callback wrappers |
| JDK HTTP / OkHttp callbacks | Call and callback thread owned by client | No by default | Capture at dispatch, restore inside callback |
| Distributed trace | Logical trace/span managed by tracing SDK | Requires propagation instrumentation | Proper OTel / Micrometer tracing integration |

**Common pitfall:** hopping threads via `publishOn` in a Reactor pipeline preserves `Reactor Context` when operators are used correctly, yet **MDC remains thread-local**. Conversely, `ThreadLocal` stays on its thread while reactive processing freely reuses that thread for the next request.

## 4. ThreadLocal and MDC: lifetime is the thread, not the request

`ThreadLocal` stores values bound to **the current thread**. MDC typically uses a thread-local map in the logging backend to attach `cid`/`traceId` to log lines.

```java
import org.slf4j.MDC;

public void handleOrder(String correlationId) {
    try {
        MDC.put("cid", correlationId);
        log.info("Starting order processing");
        callInventorySynchronously();
        log.info("Received Inventory response");
    } finally {
        MDC.remove("cid");
    }
}
```

`log` and `callInventorySynchronously()` are illustrative service members. When one request runs completely on **a single unchanged thread**, this suffices for correlation logging.

However, thread pools **reuse threads**. If request A sets `tenant=shop-a` without clearing, that thread returns to the pool and can serve request B for `shop-b`. B's logs displaying `shop-a` breaks data isolation; treating MDC as an authorization source creates a critical vulnerability.

### 4.1. Scoping and restoring the previous context safely

`MDC.clear()` is not always ideal: library code may run **inside a parent context** whose fields must be restored afterward. The general pattern is **save previous → install → execute → restore previous**.

```java
import java.util.Map;
import org.slf4j.MDC;

public static void withMdc(
        Map<String, String> newContext,
        Runnable action) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        if (newContext == null || newContext.isEmpty()) {
            MDC.clear();
        } else {
            MDC.setContextMap(newContext);
        }
        action.run();
    } finally {
        if (previous == null || previous.isEmpty()) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
```

**`MDC.getCopyOfContextMap()` returns a snapshot**, not a shared map to mutate freely. Restoring the prior context avoids clobbering a caller's context in nested callbacks. Note that if application code stores other `ThreadLocal`s outside MDC, this helper **does not propagate those**.

## 5. ThreadLocal leaks easily when tasks exit abnormally

```text
Pool worker-3
  Task A: sets tenant=shop-a
  Task A: throws IOException before clear()
  worker-3 returns to pool
  Task B: shop-b request scheduled on worker-3
  Task B: mistakenly reads tenant=shop-a
```

**`finally` is mandatory**, covering exceptions, timeouts, caller cancellations, and early returns. If a task sets multiple `ThreadLocal`s, restore **every** modified context—not just one MDC key.

Symptoms include:

- Logs carrying the previous request's `cid`.
- One tenant appearing in another request's trace.
- Security checks behaving inconsistently between sync and async paths.
- Thread pool memory growing because `ThreadLocal` retains large objects.
- Sequential unit tests passing while concurrent tests fail intermittently.

### 5.1. Never store request bodies, access tokens, or large objects in ThreadLocal

Thread pools often live for the entire application lifetime. `ThreadLocal` entries can retain references to request data, sessions, or tokens far longer than intended. Store only minimal, verified metadata with clear lifecycles, avoiding mutable request-scoped objects shared across callbacks.

## 6. How do thread pools break context?

Broken example:

```java
import java.util.concurrent.CompletableFuture;
import org.slf4j.MDC;

MDC.put("cid", "req-71");

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> {
            // May be null or stale data if worker is polluted.
            String cid = MDC.get("cid");
            return "cid=" + cid;
        });
```

`supplyAsync` does not copy the caller's `MDC`. Without an explicit executor, it typically uses **ForkJoinPool.commonPool()** depending on runtime configuration—not a freshly spawned child thread inheriting `ThreadLocal`s.

Even with a dedicated `ExecutorService`, tasks running on reused pool workers do not automatically receive the submitting thread's context.

**Never "fix" this by switching `ThreadLocal` to `InheritableThreadLocal`**: inheritance happens once when a thread is constructed, not each time a worker picks up a task from a pool. In thread pools, `InheritableThreadLocal` freezes **stale context** from thread creation time.

## 7. Snapshotting MDC at the right moment and restoring during execution

A simple executor wrapper can capture MDC **at submission time**, then install and restore it on the worker:

```java
import java.util.Map;
import java.util.concurrent.Executor;
import org.slf4j.MDC;

public final class MdcExecutor implements Executor {
    private final Executor delegate;

    public MdcExecutor(Executor delegate) {
        this.delegate = delegate;
    }

    @Override
    public void execute(Runnable command) {
        // Capture on the submitting thread, NOT inside the worker.
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        delegate.execute(() -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                command.run();
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        });
    }
}
```

Pair with a **bounded** thread pool—never an unbounded pool just to make propagation convenient:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.CompletableFuture;

ThreadPoolExecutor pool = new ThreadPoolExecutor(
        8, 8, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());

MdcExecutor contextExecutor = new MdcExecutor(pool);

CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> {
            return "cid=" + MDC.get("cid");
        }, contextExecutor);
```

The bounded queue protects resources under heavy load; handle `RejectedExecutionException` per policy instead of spilling into unbounded queues. **Context snapshots propagate metadata—they do not add timeouts, cancellation, or idempotency to I/O.**

### 7.1. Snapshots must belong to the right logical request

Capturing at bean initialization or server startup gives every task the same wrong snapshot. Capture at the **dispatch boundary** of the request before hopping threads. If captured after MDC was already cleared, the snapshot will be empty; capture where valid context exists.

### 7.2. Immutable contexts are safer than mutable contexts

Never share a mutable `HashMap` and swap `tenant` mid-flight. For business fields, use validated immutable `record`s; for MDC, copy the map on dispatch and restore in `finally`. Parallel tasks within the same request can then run safely without mutating shared context state.

## 8. Typed context objects beat "reading everything from MDC"

MDC is for logging, not business decisions. Example:

```java
import java.time.Duration;
import java.util.Objects;

public record RequestContext(
        String correlationId,
        String tenantId,
        String actorId,
        Deadline deadline) {

    public RequestContext {
        Objects.requireNonNull(correlationId);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(deadline);
        if (correlationId.isBlank() || tenantId.isBlank()) {
            throw new IllegalArgumentException(
                    "Context identity cannot be blank");
        }
    }
}

public interface InventoryGateway {
    Stock getStock(String sku, RequestContext context);
}
```

`Deadline` and `Stock` are defined in subsequent sections. `actorId` here is an identifier authenticated by the application's security layer—**never an unverified user ID copied from an untrusted HTTP header**.

Minimal DTO used across examples:

```java
record Stock(String sku, int available) {}
```

`Stock` is illustrative; real implementations validate SKU, data types, value ranges, and separate `OutOfStock` from `Unavailable`. `Deadline` is defined in Section 24.

Benefits of **explicit parameter passing**:

- The compiler forces callers to supply context.
- Code is independent of whichever thread runs it.
- Easy to unit test with fake clients.
- Deadlines and tenant authorization are checked where business work executes.
- No need to broadcast full tokens or raw request objects to every background task.

Keep standard propagation mechanisms for cross-framework logging/tracing metadata; for fields **affecting security, quotas, or business results**, prefer explicit typed context objects with validation.

## 9. CompletableFuture: which thread executes callbacks?

`CompletableFuture` supports multiple completion stage variants:

| API | Where can the callback run? | Key takeaway |
| --- | --- | --- |
| `thenApply`, `thenAccept` | Thread completing prior stage, or thread attaching callback depending on timing | Never assume the original caller thread |
| `whenComplete` | Completing thread or attaching thread | Does not automatically carry request MDC |
| `thenApplyAsync` (no executor) | Default async executor (usually common pool) | Does not copy `ThreadLocal` |
| `thenApplyAsync(fn, executor)` | Chosen executor | Supports capture/restore wrappers |
| `handleAsync(..., executor)` | Chosen executor | Must preserve cause, context, and cleanup |
| `exceptionally` | Completion path may differ from origin thread | Guard loggers against stale MDC |

**Common trap:** you register a callback on a request thread, yet by execution time the stage may already have completed (running inline) or later complete on a network I/O thread. Never infer execution thread from lexical placement.

### 9.1. Passing MDC through an executor-backed callback

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Stock> pending =
        asyncInventoryFetch("SKU-42"); // Illustrative app API.

CompletableFuture<Stock> validated =
        pending.thenApplyAsync(stock -> {
            log.info("Received stock: {}", stock.sku());
            if (stock.available() < 0) {
                throw new IllegalStateException(
                        "Inventory returned negative quantity");
            }
            return stock;
        }, contextExecutor);
```

`contextExecutor` from Section 7 captures MDC when a task is submitted to it. However, **when `thenApplyAsync` schedules onto the worker after the network stage completes**, the thread calling `Executor.execute(...)` is **the thread completing the future**, not the request thread. When scheduled from a thread lacking MDC, an `execute`-time wrapper captures **empty or wrong context**.

Thus wrapping `Executor` at `execute` time alone is **insufficient** for arbitrary future chains. To work regardless of which thread completes the stage, capture the **context snapshot when registering the callback** and restore it during execution.

## 10. Callback wrappers: capture at registration time, not future completion time

A helper independent of the completing thread:

```java
import java.util.Map;
import java.util.function.Function;
import org.slf4j.MDC;

public final class ContextCallbacks {
    private ContextCallbacks() {}

    public static <T, R> Function<T, R> withCurrentMdc(
            Function<T, R> action) {
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        return value -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                return action.apply(value);
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Usage:

```java
// Register while the request thread still holds valid MDC.
CompletableFuture<Stock> validated = pending.thenApplyAsync(
        ContextCallbacks.withCurrentMdc(stock -> {
            log.info("Inventory completed for {}", stock.sku());
            return stock;
        }),
        pool);
```

Whenever the callback runs on any thread, it installs the MDC snapshot from **registration time** and restores the prior thread context afterward. This follows **capture once, restore per invocation**. It carries only MDC—not security contexts, transactions, or trace spans unless bridged separately.

### 10.1. Do not capture after the request has already ended

If a worker registers a callback after the main request timed out and cleared its context, the snapshot will be empty. To track the *logical operation* reliably, capture context at operation start and **pass the snapshot as data** rather than trying to read it back from MDC inside a network callback.

### 10.2. Errors and cancellations also need accurate logging context

Do not wrap only the happy path. `whenComplete`, `handle`, `exceptionally`, and timeout handlers can all run on foreign threads. A TLS failure or HTTP timeout arriving after the caller left still needs the right correlation ID in logs while **refusing to commit post-deadline business updates**.

## 11. JDK HttpClient sendAsync: completion threads sit outside request scope

JDK `java.net.http.HttpClient.sendAsync` returns `CompletableFuture<HttpResponse<T>>`, which does not automatically preserve request MDC:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://inventory.example.com/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();

CompletableFuture<HttpResponse<String>> exchange =
        httpClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());
```

To parse and log with proper context:

```java
// Capture while still on the application thread with valid MDC.
var callback = ContextCallbacks.<HttpResponse<String>, Stock>
        withCurrentMdc(response -> {
            log.info("HTTP status {}", response.statusCode());
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                        "Inventory HTTP " + response.statusCode());
            }
            return parseStock(response.body());
        });

CompletableFuture<Stock> stockFuture =
        exchange.thenApplyAsync(callback, pool);
```

`parseStock` is an application parse/validation helper omitted here; `pool` is the bounded executor from Section 7. Every callback still needs timeout/deadline policies; **MDC never cancels network requests**. With `InputStream` body handlers, close the stream properly even if the result is no longer wanted.

### 11.1. Trace headers do not automatically follow MDC

`MDC.put("traceId", ...)` only enriches local logs. It **does not inject `traceparent` headers**, spans, or real trace contexts onto JDK HTTP calls. For distributed tracing, use OpenTelemetry or Micrometer tracing instrumentation or standard trace carriers—never generate a random string and call it W3C trace context.

## 12. OkHttp Callback: one HTTP call, multiple threads, one response owner

`OkHttp.enqueue(...)` invokes callbacks on OkHttp's dispatcher threads rather than the incoming request thread. Thus `MDC.get("cid")` inside `onResponse` or `onFailure` **does not automatically** read the caller's correlation ID.

Capture at dispatch and restore inside each callback:

```java
import java.io.IOException;
import java.util.Map;
import okhttp3.Call;
import okhttp3.Callback;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import org.slf4j.MDC;

public final class InventoryOkHttpAdapter {
    private final OkHttpClient client;

    public InventoryOkHttpAdapter(OkHttpClient client) {
        this.client = client;
    }

    public void load(Request request) {
        // Runs while the request thread holds valid MDC.
        Map<String, String> captured = MDC.getCopyOfContextMap();

        client.newCall(request).enqueue(new Callback() {
            @Override
            public void onFailure(Call call, IOException error) {
                withMdc(captured, () ->
                        logFailure(error)); // Illustrative helper.
            }

            @Override
            public void onResponse(
                    Call call, Response response) throws IOException {
                // Callback owns Response; always close it.
                try (response) {
                    withMdc(captured, () -> {
                        logStatus(response.code());
                        // Small bounded body; never retain stream
                        // past callback after deadline expiry.
                    });
                }
            }
        });
    }
}
```

`withMdc` comes from Section 4; `logFailure` and `logStatus` are illustrative adapter methods. Place or import helpers into the same scope when assembling a complete class.

Production code must also:

- **Bind the callback to an outcome:** complete a `CompletableFuture`/handler once, not just log.
- **Check deadlines/cancellations** before decoding bodies or updating state.
- **Close `Response`** even when arriving after the caller timed out.
- Never log raw request/response bodies containing tokens, cookies, or PII.
- Use `OkHttp Call.cancel()` / `callTimeout` to stop unneeded I/O.

### 12.1. Callbacks can fire after the inbound request ends

Returning HTTP 504 for request A does not stop OkHttp from invoking the callback later. The callback must still close the response/body and log under the **captured** context, while refusing to publish a late "success" after the deadline.

## 13. Spring RestClient and RestTemplate: interceptors see the executing thread

In synchronous `RestClient` or `RestTemplate`, a `ClientHttpRequestInterceptor` attaches correlation IDs to **every outbound request**:

```java
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;
import org.slf4j.MDC;

ClientHttpRequestInterceptor correlationInterceptor =
        (request, body, execution) -> {
            String cid = MDC.get("cid");
            if (cid != null && !cid.isBlank()) {
                request.getHeaders().set(
                        "X-Correlation-Id", cid);
            }
            return execution.execute(request, body);
        };

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.com")
        .requestInterceptor(correlationInterceptor)
        // Configure dedicated requestFactory with connect/read/pool timeouts.
        .build();
```

Here the interceptor reads MDC **on the thread executing the HTTP call**. If `RestClient` runs inside `CompletableFuture.supplyAsync` without restoring MDC, the header can be **missing or stale**.

For business-critical fields, **pass values explicitly as parameters** into the request:

```java
public Stock getStock(
        String sku, RequestContext context) {
    if (context.deadline().expired()) {
        throw new IllegalStateException(
                "No time remains for Inventory");
    }
    return client.get()
            .uri("/v1/stocks/{sku}", sku)
            .header("X-Correlation-Id",
                    context.correlationId())
            .retrieve()
            .body(Stock.class);
}
```

`Stock` and `Deadline` belong to the lesson's domain model, not Spring. **Never send `tenantId` or `actorId` as trusted downstream headers without authentication contracts and hop controls.** Forwarding an observability correlation ID is not authority delegation.

### 13.1. A shared HTTP client must never keep request context in fields

Configure `RestClient` as a reusable bean with its request factory and connection pool. **Never** store `currentTenant` or `currentCid` in a mutable field on a singleton `RestClient` interceptor and swap it per request; concurrent requests will overwrite one another.

Request headers belong to **each request**, whereas sockets/pools belong to **shared transport**. Request A's context must never stick to a reused TCP connection.

## 14. Spring @Async and TaskDecorator: adding context to task lifecycles

In Spring apps using `@Async` with `ThreadPoolTaskExecutor`, a `TaskDecorator` captures and restores MDC when tasks enter the executor:

```java
import java.util.Map;
import org.slf4j.MDC;
import org.springframework.core.task.TaskDecorator;

public final class MdcTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Configure a bounded executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class AsyncExecutorConfig {

    @Bean("integrationExecutor")
    public ThreadPoolTaskExecutor integrationExecutor() {
        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(64);
        executor.setTaskDecorator(new MdcTaskDecorator());
        executor.setThreadNamePrefix("integration-");
        executor.initialize();
        return executor;
    }
}
```

`@Async("integrationExecutor")` also requires enabling Spring async support (e.g., `@EnableAsync`) and invoking through a Spring proxy. **Self-invocation** like `this.loadAsync()` inside the same bean bypasses `@Async`. The decorator wraps only **tasks submitted to this executor**; it does not inject MDC into OkHttp or JDK HTTP callbacks running on external library threads.

### 14.1. TaskDecorator does not propagate every context type

For Spring Security contexts, Observation/trace contexts, or tenant data, use dedicated integrations and guard permissions carefully:

- **MDC:** capture small map and restore.
- **Trace context:** favor Micrometer/OpenTelemetry context propagation.
- **Security:** use Spring Security executor wrappers or explicit security boundaries matching your app model.
- **Tenant:** use typed request contexts validated server-side; never trust raw external headers.
- **Transactions:** never move transaction resources across threads by copying `ThreadLocal`s.

## 15. InheritableThreadLocal and virtual threads do not erase context boundaries

`InheritableThreadLocal` initializes **newly created threads** from their parent thread. With pooled workers already created before requests arrive, inherited values reflect creation time rather than the active request.

With virtual threads (Java 21+), each virtual thread supports thread-local semantics, yet that **still does not** carry context into `CompletableFuture`s, SDK callbacks, or Reactor subscriptions. You must still define **which task owns the context**, who validates it, and when it is cleared.

Never use `InheritableThreadLocal` to broadcast full security principals or access tokens implicitly. Giving tasks secrets they do not need widens exposure and object lifetimes.

**Java 17 is the compilation baseline for examples in this lesson; virtual-thread notes apply to projects running Java 21+.** Do not assume Java 21 snippets compile unmodified on Java 17.

## 16. Reactor Context: bound to the subscriber, not the thread

`Reactor Context` is an **immutable, per-subscription** key/value store accessed via `ContextView`:

```mermaid
sequenceDiagram
    participant A as HTTP/WebFlux subscriber
    participant O as Operators
    participant S as Scheduler/thread
    participant U as Upstream HTTP publisher
    A->>O: Subscribe with Context(correlationId=req-71)
    O->>U: Context flows upstream on subscription
    U-->>S: onNext(response)
    S-->>O: onNext on different thread
    Note over O: deferContextual reads cid=req-71
    O-->>A: Result
```

Contrast with `ThreadLocal`:

- One Reactor thread can run stages for **multiple subscribers**.
- One subscriber can execute across **multiple threads** via `publishOn` or `subscribeOn`.
- Reactor Context follows the **subscriber chain**, independent of the current thread.
- `Context` is immutable: `put` yields a new context without mutating shared maps.
- Context **does not automatically flow** into `CompletableFuture`s or detached callbacks without an explicit bridge.

### 16.1. Use namespaced keys

Avoid generic keys like `"id"` or `"user"` that collide across libraries. Use `Class<?>` or namespaced strings:

```java
public final class ReactorKeys {
    public static final String CORRELATION_ID =
            "integration.http.correlationId";
    public static final String REQUEST_CONTEXT =
            "integration.http.requestContext";

    private ReactorKeys() {}
}
```

Because many operators can read Reactor Context, **never stash access tokens or full request bodies** there just for convenience. Context is not an encrypted secret store.

## 17. contextWrite and deferContextual: proper per-subscription propagation

Reading context inside a publisher:

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<String> message = Mono.deferContextual(view -> {
    String cid = view.get(ReactorKeys.CORRELATION_ID);
    return Mono.just("process " + cid);
});

Mono<String> scoped = message
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

Subscribing to `scoped` yields `process req-71` even across schedulers, provided everything stays in the same subscription chain and operators honor Reactor contracts.

**Never read `Reactor Context` via `ThreadLocal.get()`.** It does not automatically populate MDC or globals; read it with `deferContextual` or `Signal.getContextView()`.

### 17.1. contextWrite propagates upstream

```java
Mono<String> value = Mono.deferContextual(ctx ->
        Mono.just(ctx.get("cid")))
        .contextWrite(ctx -> ctx.put("cid", "near-source"))
        .contextWrite(ctx -> ctx.put("cid", "downstream"));
```

For `deferContextual` at the source, the visible value is **`near-source`**: as subscription travels downstream-to-upstream, the `contextWrite` closer to the source applies after the downstream one. Never think of `contextWrite` as mutating one global map read everywhere.

### 17.2. Multiple subscribers keep separate contexts

```java
Mono<String> source = Mono.deferContextual(ctx ->
        Mono.just(ctx.get("cid")));

Mono<String> requestA = source
        .contextWrite(ctx -> ctx.put("cid", "req-A"));
Mono<String> requestB = source
        .contextWrite(ctx -> ctx.put("cid", "req-B"));
```

Even when reusing the same `source` instance, **each subscription** receives its own context. Never cache request A's `ContextView` inside a singleton and reuse it for request B.

## 18. publishOn and subscribeOn: hopping threads does not lose Reactor Context

`publishOn` moves downstream signals onto a `Scheduler`; `subscribeOn` controls where subscription/source work executes. Both change which thread appears in logs, **yet Reactor Context is not ThreadLocal**.

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> pipeline = Mono.deferContextual(view ->
        Mono.just(view.get(ReactorKeys.CORRELATION_ID)))
        .subscribeOn(Schedulers.boundedElastic())
        .publishOn(Schedulers.parallel())
        .map(cid -> {
            // Reactor Context already supplied cid by value.
            return cid + " on "
                    + Thread.currentThread().getName();
        })
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

Notes:

- `boundedElastic` helps offload **controlled blocking tasks** off event loops; it neither turns blocking I/O into non-blocking I/O nor guarantees instant TCP cancellation on timeout.
- `parallel` fits small CPU work; **never block event-loop or parallel threads** with `Thread.sleep` or `RestTemplate`.
- `MDC.get("cid")` inside `map` **can still be null**, even when `deferContextual` read the CID accurately.
- `Context` must exist at subscription time; context attached outside the subscriber chain will not reach it.

## 19. WebClient: setting correlation headers from Reactor Context

In Spring WebFlux, a `WebClient` filter reads Reactor Context **at subscription time** and injects headers per outbound request:

```java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .filter((request, next) ->
                Mono.deferContextual(view -> {
                    String cid = view.getOrDefault(
                            ReactorKeys.CORRELATION_ID, "");
                    ClientRequest outbound =
                            ClientRequest.from(request)
                                    .headers(headers -> {
                                        if (!cid.isBlank()) {
                                            headers.set(
                                                "X-Correlation-Id", cid);
                                        }
                                    })
                                    .build();
                    return next.exchange(outbound);
                }))
        .build();
```

Calling from a reactive handler:

```java
Mono<Stock> stock = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

The filter reads context via `Mono.deferContextual(...)` rather than calling `MDC.get(...)` on a Reactor Netty event loop. `X-Correlation-Id` is an **illustrative inter-service convention**, not a standard tracing header. Never blindly forward inbound `Authorization`, `X-Tenant-Id`, or `X-User-Id` across hostnames without verifying trust boundaries.

### 19.1. Why should a filter never capture cid at bean creation?

`WebClient` is typically a singleton. Reading `MDC.get("cid")` while building the bean freezes a stale or null ID **for every request**. Read CID at subscription/execution time, or pass request-specific values at the API boundary.

### 19.2. Place timeouts and retries outside the filter

WebClient filters own headers/context; deadlines, connect/read timeouts, and retries belong to their own layers. `.retryWhen(...)` resubscribes, re-running the filter per attempt. Keep the **logical operation** correlation ID constant across retries while tracking attempt numbers separately.

## 20. MDC in Reactor: tightly scoping log events

Simply calling `MDC.put("cid", ...)` inside `doOnNext` and forgetting cleanup is unsafe—the event loop can run signals for a different subscriber **immediately afterward**.

A manual pattern extracts `ContextView` from `Signal` and installs MDC strictly for the **log statement scope**:

```java
import org.slf4j.MDC;
import reactor.core.publisher.Mono;

Mono<Stock> observed = client.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(Stock.class)
        .doOnEach(signal -> {
            if (!signal.isOnNext()) {
                return;
            }
            String cid = signal.getContextView()
                    .getOrDefault(
                            ReactorKeys.CORRELATION_ID, "unknown");

            String previous = MDC.get("cid");
            try {
                MDC.put("cid", cid);
                log.info("Inventory returned {}", signal.get().sku());
            } finally {
                if (previous == null) {
                    MDC.remove("cid");
                } else {
                    MDC.put("cid", previous);
                }
            }
        })
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.CORRELATION_ID, "req-71"));
```

`log` is the class's SLF4J logger. **Never call `MDC.put(...)` in one operator expecting it to persist into operators on other threads.** This pattern installs MDC strictly while logging, then restores the previous value.

### 20.1. Limitations of manual MDC bridges

- Does not propagate trace/span contexts automatically.
- Does not help third-party loggers executing outside the scoped block.
- Adds copy/put/remove overhead if repeated heavily under load.
- Easy to miss `onError`, `onComplete`, and `onCancel` when instrumenting only `onNext`.
- Across multi-library systems, prefer standard **Observation / Micrometer tracing and context propagation** instead of writing hundreds of `doOnEach` blocks.

## 21. Micrometer Context Propagation and Reactor automatic mode

In modern Reactor releases, **Micrometer Context Propagation** bridges registered `ThreadLocal`s with Reactor `Context`. Reactor offers both scoped and automatic propagation modes; exact availability and restoration behavior depend on versions and enabled hooks.

Registering an accessor for a single MDC key:

```java
import io.micrometer.context.ContextRegistry;
import org.slf4j.MDC;

ContextRegistry.getInstance().registerThreadLocalAccessor(
        ReactorKeys.CORRELATION_ID,
        () -> MDC.get("cid"),
        value -> {
            if (value == null) {
                MDC.remove("cid");
            } else {
                MDC.put("cid", value);
            }
        },
        () -> MDC.remove("cid"));
```

At application startup (before subscriptions begin):

```java
import reactor.core.publisher.Hooks;

Hooks.enableAutomaticContextPropagation();
```

Capturing context at subscription when using the corresponding API:

```java
Mono<String> greeting = Mono.deferContextual(view ->
        Mono.just(view.getOrDefault(
                ReactorKeys.CORRELATION_ID, "none")))
        .contextCapture();
```

These snippets **illustrate Reactor/Micrometer APIs**, not the sole configuration across every Spring Boot release. Automatic mode and `contextCapture` follow specific semantics tied to **subscription timing**, registered `ThreadLocalAccessor`s, and operator placement. Registering an accessor for `cid` does not propagate the **entire MDC map**, security principals, tokens, or arbitrary `ThreadLocal`s.

### 21.1. Preconditions and risks of automatic propagation

- Requires compatible `io.micrometer:context-propagation` and Reactor versions.
- Hooks take effect **JVM/application-wide**; never toggle them per request.
- Register accessors **selectively**; never capture all `ThreadLocal`s holding secrets or large objects.
- Reset/restore hooks must ensure workers never retain stale subscription context.
- Benchmark logging/tracing overhead under load; propagation does not replace observability instrumentation.
- In WebFlux apps, framework integrations may already manage propagation—avoid stacking duplicate bridges.

### 21.2. Manual Context vs. automatic propagation

`contextWrite(...)` writes values **directly** into Reactor Context. `contextCapture()` snapshots registered `ThreadLocal` accessors **at the appropriate point** and stores them in Context. Automatic mode restores registered `ThreadLocal`s around supported Reactor operators. Never flip on `Hooks.enableAutomaticContextPropagation()` without testing context behavior—especially where futures or callbacks run **outside** reactive chains.

## 22. Trace context, correlation ID, and baggage are three distinct things

Teams often call every log identifier a "trace ID", yet each serves a different role:

| Type | Origin | Purpose | Recommended mechanism |
| --- | --- | --- | --- |
| Correlation / request ID | Gateway or app, per contract | Link logs for one logical request | Request context + validated header |
| Trace ID and span ID | Distributed tracing SDK | Parent/child relationships across ops | OpenTelemetry / Micrometer tracing |
| Baggage | Propagated tracing metadata | Small whitelisted attributes | Controlled baggage propagation |
| Tenant / security principal | Authn/authz pipeline | Data access and secure routing | Security framework + explicit contract |

**Correlation IDs do not necessarily equal trace IDs.** Both can coexist; one logical request can produce multiple spans with distinct span IDs. Never assume an MDC `traceId` string is a valid W3C `traceparent`.

### 22.1. W3C Trace Context

Standard distributed tracing HTTP headers:

```http
GET /v1/stocks/SKU-42 HTTP/1.1
Host: inventory.example.com
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
X-Correlation-Id: req-71
```

`traceparent` encodes version, trace ID, parent span ID, and flags per specification; `tracestate` carries vendor metadata. **Never construct these values by string concatenation** assuming validity. Tracing SDKs must create spans, manage parents, sample, and inject/extract headers per standard.

Multi-tier request flow:

```mermaid
sequenceDiagram
    participant U as User
    participant O as Order API
    participant G as Inventory Gateway
    participant I as Inventory API
    U->>O: HTTP request
    Note over O: Extract/validate trace context
    O->>G: HTTP call with active trace context
    G->>I: Inject traceparent/tracestate via instrumentation
    I-->>G: HTTP response
    G-->>O: Span outcome, status, latency
    O-->>U: Response
```

If Spring Boot enables Micrometer Tracing / OpenTelemetry instrumentation for WebClient or RestClient, **verify which client builder and instrumentation are actually wired**. Manually calling `WebClient.builder()` outside auto-configuration can omit observation filters present on Boot's injected `WebClient.Builder`. Never claim "Spring Boot traces every HTTP client automatically" when clients are built manually or inside third-party SDKs.

### 22.2. Trace context is not proof of identity

An external caller can send any arbitrary `traceparent` header to join a trace. That header **is not a credential**, proves zero permissions, and must never act as tenant ID, user ID, or authorization token. Validate input sizes/formats, enforce sampling policies, and distrust baggage across trust boundaries.

## 23. Security Context: never copy permissions carelessly

In Spring Security:

- In Servlet / imperative apps, `SecurityContextHolder` normally uses a thread-bound strategy.
- In WebFlux, `ReactiveSecurityContextHolder` binds to Reactor Context via reactive security filters.

Reading reactive security context:

```java
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

Mono<String> currentActor =
        ReactiveSecurityContextHolder.getContext()
                .map(security -> security.getAuthentication())
                .filter(authentication ->
                        authentication != null
                        && authentication.isAuthenticated())
                .map(authentication -> authentication.getName());
```

This reads authentication **already established by the security pipeline**, not raw token validation. `isAuthenticated()` alone does not guarantee required scopes for a specific action; enforce authorization in security/domain policies.

### 23.1. Dangerous mistake: passing user/tenant via MDC

```java
// NEVER use MDC as an authorization source.
String tenant = MDC.get("tenant");
stockRepository.findByTenant(tenant);
```

If a worker thread retained MDC from the previous request, this accesses **another tenant's data**. MDC can also be altered by logging adapters. Replace this with a verified `RequestContext`/`Authentication`, check permissions at domain boundaries, and pass tenant as a typed argument.

### 23.2. Never blindly copy-all Authorization headers outbound

An inbound `Authorization: Bearer ...` intended for Order API **is not automatically valid** for Inventory, especially when audiences differ. When Inventory uses client credentials, fetch tokens from an Inventory-scoped credential provider; when using delegated user tokens, pass through an approved token-exchange/delegation policy. **Never forward all inbound headers** verbatim onto outbound HTTP calls.

### 23.3. Spring Security wrappers are not MDC wrappers

Spring Security provides executor/task wrappers that propagate `SecurityContext` per policy; they are distinct from `MdcTaskDecorator`. Copying MDC alone does not propagate `SecurityContext`; using security wrappers alone does not propagate MDC fields. Applications often need both layers—prefer **official framework integrations** over ad-hoc credential copying.

## 24. Deadlines are business data, not just an MDC key

Deadlines keep HTTP clients from holding threads/connections or issuing retries after results lose value. **Never read deadlines from `MDC.get("deadline")`**: MDC is string logging metadata that can be missing, malformed, or leaked from prior requests.

Monotonic clock example:

```java
import java.time.Duration;

public final class Deadline {
    private final long startNanos;
    private final long budgetNanos;

    private Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }
        this.startNanos = System.nanoTime();
        this.budgetNanos = budget.toNanos();
    }

    public static Deadline after(Duration budget) {
        return new Deadline(budget);
    }

    public Duration remaining() {
        long elapsed = Math.max(
                0, System.nanoTime() - startNanos);
        return Duration.ofNanos(Math.max(
                0, budgetNanos - elapsed));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
```

This suits **short, bounded** budgets; `Duration.toNanos()` can overflow on extreme durations. `System.nanoTime()` measures elapsed time **within one process**—never send its raw value to another JVM for comparison.

### 24.1. Passing deadlines across callbacks and futures

```java
public CompletableFuture<Stock> getStockAsync(
        String sku, RequestContext context) {
    Duration left = context.deadline().remaining();
    if (left.isZero()) {
        return CompletableFuture.failedFuture(
                new java.util.concurrent.TimeoutException(
                        "Deadline expired before HTTP dispatch"));
    }
    return inventoryHttpCall(sku, left)
            .thenApply(stock -> validateSku(sku, stock));
}
```

`inventoryHttpCall` and `validateSku` are illustrative adapter methods. Even when futures complete on foreign threads, `context` flows cleanly as an **immutable parameter/closure**. Before retrying after backoff, re-read `context.deadline().remaining()`; never grant a fresh 3-second timeout per attempt.

**Note:** a `Deadline` object only tracks time; it does not cancel underlying I/O automatically. Pair it with request/transport timeouts, cancellation, and response cleanup.

### 24.2. Deadlines in Reactor Context

To avoid threading `RequestContext` through every operator signature, store it in Reactor Context:

```java
Mono<Stock> stockMono = Mono.deferContextual(view -> {
    RequestContext requestContext =
            view.get(ReactorKeys.REQUEST_CONTEXT);

    Duration remaining =
            requestContext.deadline().remaining();
    if (remaining.isZero()) {
        return Mono.error(
                new java.util.concurrent.TimeoutException(
                        "No remaining budget"));
    }
    return inventoryWebClientCall(
            "SKU-42", remaining);
}).contextWrite(ctx -> ctx.put(
        ReactorKeys.REQUEST_CONTEXT, requestContext));
```

`requestContext` passed into `contextWrite` was validated at the request boundary; `inventoryWebClientCall` is defined in the adapter. **`Mono.deferContextual` evaluates at subscription time**, so remaining budget is never frozen prematurely at pipeline assembly.

Never store a single shared `Deadline` in a singleton Reactor Context across **all requests**; each logical operation requires its own context.

## 25. Timeouts, retries, and resubscription: preserving logical context

In WebClient/Reactor, `retryWhen` **resubscribes** upstream. When context is written outside the retry chain, retries for the same logical operation keep seeing the same correlation ID and deadline.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Stock> operation = Mono.deferContextual(view -> {
    RequestContext requestContext =
            view.get(ReactorKeys.REQUEST_CONTEXT);
    Duration left = requestContext.deadline().remaining();
    if (left.isZero()) {
        return Mono.error(
                new java.util.concurrent.TimeoutException(
                        "Deadline expired before attempt"));
    }
    return inventoryWebClientCall("SKU-42", left);
})
        .retryWhen(Retry.backoff(
                2, Duration.ofMillis(100))
                .filter(this::isRetryable))
        .contextWrite(ctx -> ctx.put(
                ReactorKeys.REQUEST_CONTEXT, requestContext));
```

`isRetryable(Throwable)` is an illustrative policy method admitting only transient errors on safe/idempotent operations. This snippet allows up to 2 retries, **re-checks the deadline on each attempt**, and should also be bounded externally if overall SLA demands it.

### 25.1. One correlation ID per operation, attempt ID per try

A logical request can span several HTTP attempts. Keep `correlationId` constant across the logical operation to link logs, while tracking `attemptNo` per attempt. **Never invent a brand-new trace ID on every retry**, which fragments trace graphs; let tracing SDKs create child spans per outbound attempt.

### 25.2. Avoid triggering side effects in doOnError across retries

`doOnError` executes on every failed attempt, not just the final failure. Recording "Order failed" or triggering compensation inside `doOnError` can fire multiple times. Distinguish **attempt failure** from **logical operation final failure**, just as you separate operation context from attempt context.

## 26. Cancellation and context cleanup must not be forgotten

When callers time out or cancel:

1. Stop scheduling further unneeded work.
2. Send cancellation signals to HTTP transports where supported (JDK `sendAsync` future, OkHttp `Call.cancel()`, Reactor subscription).
3. Consume or close response/body streams cleanly.
4. Ensure late callbacks **do not write post-deadline state updates**.
5. **Restore** installed MDC/`ThreadLocal` even on error or thrown exceptions.
6. Log and meter with accurate operation correlation and timeout reasons.

```mermaid
sequenceDiagram
    participant R as Incoming request
    participant C as Context snapshot
    participant H as HTTP client
    participant B as Callback
    R->>C: Capture cid + deadline
    C->>H: sendAsync / subscribe
    Note over R: Deadline expired
    R->>H: cancel/abort best effort
    H-->>B: Late success or error
    B->>B: Install captured context
    B->>B: Check deadline, skip stale commit
    B->>H: Close response/body
    B->>B: Restore previous context
```

**Context cleanup and network cleanup are separate responsibilities.** `finally { MDC.clear(); }` never closes sockets; `Call.cancel()` never restores dispatcher-thread MDC after a callback mutated it.

### 26.1. Reactor doFinally is a lifecycle signal, not socket receipt

```java
Mono<Stock> observed = inventoryWebClientCall(
        "SKU-42", Duration.ofSeconds(2))
        .doFinally(signal -> {
            // Signal can be ON_COMPLETE, ON_ERROR, or CANCEL.
            recordTermination(signal); // Illustrative metric hook.
        });
```

`doFinally(CANCEL)` means the subscription was cancelled—**not that the backend skipped processing a POST** or that the socket returned to the pool at that exact nanosecond. Verify zero leaks using HTTP connector and pool tests/metrics.

## 27. How do context propagation bugs manifest under high load?

| Symptom | Common root cause | Diagnosis |
| --- | --- | --- |
| Logs show `cid=null` in callbacks | Callback ran on uncaptured foreign thread | Log thread/stage, audit wrappers |
| Request B logs show A's CID | Worker failed to restore MDC, or stateful interceptor | Test with pool size 1, run A then B |
| Trace A contains spans from B | Broken trace propagation or shared mutable holder | Compare `traceparent`/spans and subscriber boundaries |
| Wrong tenant in HTTP header | Read stale `ThreadLocal` or copied untrusted inbound header | Audit tenant source and outbound headers |
| `subscribeOn` loses MDC | Relied on `ThreadLocal` across schedulers | Use Reactor Context / registered accessors |
| `contextWrite` appears ignored | Placed outside chain/subscription read upstream | Check operator order and context keys |
| Success logs right, error logs wrong | Wrapped only success handler | Wrap `whenComplete`/`handle`/timeout paths |
| Retries get different CIDs | Generated fresh context per attempt | Preserve operation ID; add attempt metadata |
| Cancelled request still logs order updates | Late callback skipped state/deadline check | Guard completion and clean up resources |
| Metrics explode | Put CID/SKU into metric labels | Use route templates, statuses, error categories |
| Requests "randomly" lack permissions | ThreadLocal security dropped on callback | Use framework security propagation / explicit authz |

**Concurrency context bugs rarely surface in single-request manual testing.** They appear when thread pools, event loops, and HTTP connections are reused across overlapping logical operations.

## 28. Connection pooling and reuse are not places to store request context

A pooled TCP/TLS connection can serve request A and then request B. That is the goal of pooling, not a bug. Bugs occur when code binds **request A's context onto a singleton connection or client** and forgets to clear or isolate it.

```mermaid
sequenceDiagram
    participant A as Request A / shop-a
    participant P as Shared HTTP connection pool
    participant I as Inventory
    participant B as Request B / shop-b
    A->>P: GET + cid A (per-request headers)
    P->>I: HTTP request A on connection #1
    I-->>P: Response A
    P-->>A: Response A; release connection
    B->>P: GET + cid B (per-request headers)
    P->>I: HTTP request B on reused connection #1
    I-->>P: Response B
    P-->>B: Response B
```

**Right:** requests A and B carry their own headers and correlation IDs while sharing connection #1. **Wrong:** a pool/client interceptor holds `currentCid=A` in a field, causing B to send CID A. With HTTP/2, streams A and B can run **concurrently on the same TCP/TLS connection**, making connection-wide mutable tenant/auth/cid state even more dangerous.

### 28.1. Connection pool context differs from logging context

HTTP connection managers track DNS/TCP/TLS, routes, socket lifecycles, and pool limits. Reactor Context and MDC track logical operation metadata. **Sharing the word "context" never makes them interchangeable.**

Likewise, connection acquire timeouts, connect timeouts, and TLS handshake timeouts **do not create or restore MDC automatically**. Instrument network phases with tracing/Observation while maintaining execution-layer propagation.

## 29. Unit testing ThreadLocal/MDC isolation across reused threads

A vital test uses **a single worker** to guarantee requests A and B run sequentially on **the exact same thread**, proving B never sees A's MDC.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class MdcExecutorIsolationTest {
    @Test
    void restoresContextAcrossReusedWorker() {
        ExecutorService worker =
                Executors.newSingleThreadExecutor();
        try {
            MdcExecutor propagated = new MdcExecutor(worker);

            MDC.put("cid", "request-A");
            String a = CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), propagated).join();
            assertEquals("request-A", a);

            MDC.put("cid", "request-B");
            String b = CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), propagated).join();
            assertEquals("request-B", b);

            MDC.remove("cid");
            String empty = CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), propagated).join();
            assertNull(empty);

            // Inspect the underlying worker thread directly after scoped tasks.
            assertNull(CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), worker).join());
        } finally {
            MDC.clear();
            worker.shutdownNow();
        }
    }
}
```

`MdcExecutor` comes from Section 7. `shutdownNow()` here cleans up the **test-owned** executor—never shut down a shared production executor on a single HTTP timeout.

This test verifies:

1. A sees CID A.
2. B sees CID B, not CID A.
3. A task with empty MDC does not inherit the prior CID.
4. The underlying worker retains no leftover CID afterward.

### 29.1. Injecting an exception to verify cleanup

Add a scenario where a task throws `RuntimeException`:

```java
MDC.put("cid", "request-error");

CompletableFuture<String> failed =
        CompletableFuture.supplyAsync(() -> {
            throw new IllegalStateException("simulated failure");
        }, propagated);

assertThrows(
        java.util.concurrent.CompletionException.class,
        failed::join);

MDC.remove("cid");
assertNull(CompletableFuture.supplyAsync(
        () -> MDC.get("cid"), worker).join());
```

This snippet **extends the test above where `worker`/`propagated` are already declared**. Without `finally` inside the decorator, failing tasks leave MDC dirty on the worker and fail the final assertion.

## 30. Unit testing CompletableFuture: callbacks on foreign threads

To prove `ContextCallbacks.withCurrentMdc` truly captures at **registration time** regardless of which thread completes the future:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class CallbackContextTest {

    @Test
    void callbackKeepsRegisteringRequestContext() {
        ExecutorService worker =
                Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<String> source =
                    new CompletableFuture<>();

            MDC.put("cid", "logical-A");
            CompletableFuture<String> observed =
                    source.thenApplyAsync(
                        ContextCallbacks.withCurrentMdc(
                                value -> MDC.get("cid") + ":" + value),
                        worker);

            // Future completes on a thread lacking request MDC.
            MDC.remove("cid");
            worker.execute(() -> source.complete("done"));

            assertEquals("logical-A:done", observed.join());
            assertNull(CompletableFuture.supplyAsync(
                    () -> MDC.get("cid"), worker).join());
        } finally {
            MDC.clear();
            worker.shutdownNow();
        }
    }
}
```

Also test three variants:

- Future already completed **before** registering the callback.
- Future completing exceptionally or timing out, using `handle` or `whenComplete`.
- Caller cancels right before response arrives; callback must not update expired state.

With `thenApplyAsync`, the callback executes on the specified executor while **capture happens when creating the wrapper**—solving the bug where a contextless network thread triggers `Executor.execute(...)`.

### 30.1. Testing races without Thread.sleep

Use `CountDownLatch` or barriers to align timeout and callback completion closely. Assert:

1. Exactly one branch resolves the logical result.
2. Late callbacks log under the right context.
3. Bodies/connections close even when late results are discarded.
4. Workers retain zero MDC from finished requests.

`CompletableFuture.complete(...)` returns `false` if already completed, cleanly distinguishing winner vs. loser in races. **Never skip state checks assuming "callbacks usually beat timeouts".**

## 31. StepVerifier: Reactor Context stays isolated across subscribers

With `reactor-test` and JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class ReactorContextIsolationTest {

    @Test
    void contextFollowsSubscriptionAcrossScheduler() {
        Mono<String> source = Mono.deferContextual(view ->
                Mono.just(view.get(
                        ReactorKeys.CORRELATION_ID)));

        Mono<String> requestA = source
                .subscribeOn(Schedulers.boundedElastic())
                .publishOn(Schedulers.parallel())
                .contextWrite(ctx -> ctx.put(
                        ReactorKeys.CORRELATION_ID, "req-A"));

        Mono<String> requestB = source
                .subscribeOn(Schedulers.boundedElastic())
                .publishOn(Schedulers.parallel())
                .contextWrite(ctx -> ctx.put(
                        ReactorKeys.CORRELATION_ID, "req-B"));

        StepVerifier.create(requestA)
                .expectNext("req-A")
                .verifyComplete();
        StepVerifier.create(requestB)
                .expectNext("req-B")
                .verifyComplete();
    }
}
```

This proves **Reactor Context values** travel with each subscription; it does not by itself prove MDC or OpenTelemetry spans are populated when loggers run.

### 31.1. Testing missing context

If an operator calls `ContextView.get(key)` for a missing mandatory key, it throws. Use `getOrDefault` or `hasKey` for optional metadata; for mandatory tenant/security context, **fail closed** instead of silently falling back to a default tenant.

```java
Mono<String> optionalCid =
        Mono.deferContextual(view ->
                Mono.just(view.getOrDefault(
                        ReactorKeys.CORRELATION_ID, "missing")));

StepVerifier.create(optionalCid)
        .expectNext("missing")
        .verifyComplete();
```

**Never use `"missing"` as a tenant or account ID.** Fallbacks like this are strictly for log correlation to spot missing context.

## 32. HTTP integration test: verifying per-request correlation headers

`StepVerifier` checks Reactor Context, yet does not verify that a WebClient filter actually injects headers onto wire HTTP requests. Use **MockWebServer** (OkHttp 4.x `mockwebserver`) or WireMock over a real socket:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

class CorrelationHeaderIntegrationTest {

    @Test
    void sendsHeaderFromReactorContext() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.start();
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody(
                        "{\"sku\":\"SKU-42\",\"available\":3}")
                    .addHeader("Content-Type", "application/json"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .filter((request, next) ->
                        reactor.core.publisher.Mono.deferContextual(view -> {
                            String cid = view.get(
                                    ReactorKeys.CORRELATION_ID);
                            var outbound =
                                    org.springframework.web.reactive
                                            .function.client.ClientRequest
                                            .from(request)
                                            .header("X-Correlation-Id", cid)
                                            .build();
                            return next.exchange(outbound);
                        }))
                    .build();

            Stock result = client.get()
                    .uri("/v1/stocks/{sku}", "SKU-42")
                    .retrieve()
                    .bodyToMono(Stock.class)
                    .contextWrite(ctx -> ctx.put(
                            ReactorKeys.CORRELATION_ID, "req-A"))
                    .block(Duration.ofSeconds(3));

            assertNotNull(result);
            var received = server.takeRequest(
                    2, TimeUnit.SECONDS);
            assertNotNull(received);
            assertEquals("req-A",
                    received.getHeader("X-Correlation-Id"));
        }
    }
}
```

`block(Duration)` runs on the **JUnit test thread**, not a WebFlux event loop, solely to extract the test result. In production WebFlux handlers, return `Mono`/`Flux` without blocking.

**API version note:** MockWebServer 4.x provides `okhttp3.mockwebserver.MockWebServer`/`MockResponse`; newer OkHttp releases may differ in artifacts/packages. What matters is testing over a real socket and inspecting recorded requests/headers, not a specific library.

### 32.1. Testing two truly concurrent requests

Send requests with CID A and B simultaneously while holding server responses with a latch or controlled delay. Assert **each wire request received its exact header** despite reused connections and threads. Follow with request C lacking a CID and assert it **does not inherit** A's or B's CID from interceptors or event loops.

### 32.2. What can MockRestServiceServer test?

For `RestClient`, `MockRestServiceServer` checks URIs, headers, methods, and error mapping **at a mocked request factory layer**. It is great for interceptor contracts, yet **cannot verify TCP/TLS, connection pool reuse, or real async callback races**. To prove concurrency/network behavior, pair it with real HTTP server tests, instrumentation, and controlled delays.

## 33. Isolating environments when testing automatic context propagation

`Hooks.enableAutomaticContextPropagation()` and `ContextRegistry` operate JVM-wide; one test enabling hooks can affect subsequent tests without proper isolation:

1. Test manual propagation helpers **independently of global hooks**.
2. Run framework propagation integration tests in isolated Spring application contexts or test suites with clear hook lifecycle ownership.
3. Register accessors once with consistent keys rather than overwriting randomly across parallel tests.
4. Never call `Hooks.disableAutomaticContextPropagation()` casually in tests if the framework or sibling tests rely on it.
5. Verify `onNext`, `onError`, cancellation, and scheduler hops.
6. Benchmark overhead under high throughput and verbose logging.

**Hooks bridge only registered `ThreadLocal`s; they do not automatically guard non-Reactor callbacks.** JDK `sendAsync`, OkHttp dispatchers, and custom executors still require explicit propagation testing.

### 33.1. Testing that a keyless subscriber never receives a prior subscriber's key

On the same event loop, run subscription A with a CID, followed by subscription B without a CID. B must see a logging default like `missing` or fail per missing-key policy—**never A's CID**. Failures point to un-restored MDC, missing accessor resets, or a singleton caching `ContextView`.

## 34. Testing multi-tenant authorization and preventing data leaks

For tenant and security contexts, test **beyond correlation headers**. Run authenticated requests for `shop-a` and `shop-b` interleaved across the same executor and WebClient connection pool:

| Case | Required outcome | Forbidden outcome |
| --- | --- | --- |
| A reads A's SKU | Uses tenant A from trusted auth | Never uses tenant B |
| B reads B's SKU | Uses tenant B from trusted auth | Never uses tenant A |
| A times out/cancels while B continues | B retains B's context and deadline | Callback A mutates B's state |
| Reused HTTP connection | B's wire request carries CID B | Connection carries stale header A |
| Backend returns 403 | Caller receives authz failure | Fallback serves another tenant's data |
| Missing authenticated tenant | Fails closed | Silently defaults to a tenant |
| Callback errors after request ends | Logs A with captured snapshot, cleans worker | A's MDC bleeds into request C |

This is **security boundary testing, not just concurrency benchmarking**. If the app accepts tenant IDs in headers, tests must prove middleware **authenticates and authorizes** them before adapters consume them—or derive tenant solely from verified tokens/identities.

### 34.1. Never store SecurityContext in a singleton shared map

A global `ConcurrentHashMap<String, RequestContext>` does not manage lifecycles safely: it can retain tokens/identities too long or return wrong entries on key collision. Scope context per operation using standard security abstractions; persist state externally only with explicit TTLs, ownership, memory caps, and security policies.

## 35. Observing context propagation under load

Dashboards tracking only HTTP latency and 5xx codes miss fragmented traces and misattributed tenants. Monitor:

| Metric / trace / log signal | Question |
| --- | --- |
| Rate of logs missing `correlationId` | Which callback/stage dropped context? |
| Orphan trace spans | Is parent trace context breaking? |
| Outbound `traceparent` headers | Is tracing instrumentation truly active? |
| Inbound CID vs. outbound CID mismatch | Is context mixing across requests/reused connections? |
| Async queue wait + active threads | Are delays/cancellations keeping contexts alive too long? |
| HTTP client in-flight / cancel counts | Which callbacks arrive past deadline? |
| MDC cleanup failures (in tests) | Do workers retain values outside scope? |
| Tenant mismatch (security audits) | Did work execute under the wrong identity? |
| Retry attempt counts | Do attempts retain logical operation context? |
| Tracing baggage size / cardinality | Are sensitive or oversized metadata leaking? |
| Observability overhead | Does MDC copy/restore cause abnormal CPU/allocations? |

**Never use CIDs or user IDs as metric labels.** Their cardinality matches request volume and explodes time-series databases. Keep CIDs in structured logs and traces; label metrics by low-cardinality route templates, client names, methods, outcomes, and error categories.

### 35.1. Propagation latency is also a cost

Snapshotting/copying MDC maps, restoring `ThreadLocal`s per callback, and creating spans all carry overhead. At 10,000 callbacks/second, avoid copying a 200-key map on every stage. Keep contexts minimal, register only needed accessors, and measure CPU/allocation/GC impact before enabling global instrumentation.

### 35.2. Never let context logging block the event loop

Heavy synchronous logging on `reactor-http-nio` threads or expensive tracing callbacks raises p99 latency. Use bounded async logging, apply sampling policies, and never log full HTTP bodies. Observability must serve operations without becoming a new bottleneck.

## 36. Error callbacks: capture/restore must cover failure paths too

HTTP clients fail before receiving any response: DNS resolution failures, refused TCP connects, TLS handshake errors, pool acquire timeouts, and read timeouts. Wrapping only the `thenApply` success path leaves error logs missing context.

Wrapper covering both success and failure:

```java
import java.util.Map;
import java.util.function.BiConsumer;
import org.slf4j.MDC;

public final class CompletionContexts {
    private CompletionContexts() {}

    public static <T> BiConsumer<T, Throwable> withCurrentMdc(
            BiConsumer<T, Throwable> action) {
        Map<String, String> captured =
                MDC.getCopyOfContextMap();

        return (value, error) -> {
            Map<String, String> previous =
                    MDC.getCopyOfContextMap();
            try {
                if (captured == null || captured.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                action.accept(value, error);
            } finally {
                if (previous == null || previous.isEmpty()) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    }
}
```

Register before request context clears:

```java
CompletableFuture<HttpResponse<String>> pending =
        httpClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofString());

pending.whenComplete(
        CompletionContexts.withCurrentMdc((response, error) -> {
            if (error != null) {
                log.warn("Inventory call failed: {}",
                        error.getClass().getSimpleName());
                return;
            }
            log.info("Inventory HTTP status {}",
                    response.statusCode());
        }));
```

**Never log raw `Throwable.getMessage()` or raw response bodies** if they can expose sensitive URIs, tokens, PII, or upstream payloads. This wrapper propagates MDC for logging—**it does not decide retries or cancellation**. For value-returning stages, preserve and propagate exceptions rather than swallowing errors.

### 36.1. Completion callbacks can run inline

If the future already finished when `whenComplete` is registered, the callback runs on the registering thread. Restoring `previous` protects this case too, returning the caller's MDC to its prior state when the callback exits.

### 36.2. Error callbacks must still clean up network resources

If a callback receives `HttpResponse<InputStream>` after the caller's deadline expired, **close the stream** even without parsing. When OkHttp `onResponse` arrives late, **close `Response` inside `try-with-resources`**. When WebClient cancels a subscription, verify the connector releases bodies and buffers. Context propagation never replaces resource ownership.

## 37. HTTP, load, and context propagation failure matrix

| Scenario | Execution / callback path | Expected context and cleanup |
| --- | --- | --- |
| Sync `RestClient` returns 200 | Same caller thread | Right CID, right interceptor header, complete response |
| `RestClient` runs in executor | Thread pool worker | Snapshot at dispatch, restored in `finally` |
| Executor queue full | Task rejected pre-HTTP | No request sent, logs caller CID, no worker leak |
| `CompletableFuture` finished before registration | Callback may run inline | Preserves caller's original MDC |
| `CompletableFuture` completes on I/O thread | Callback outside request thread | Captured at registration, ignores I/O thread MDC |
| JDK `sendAsync` DNS failure | Exceptional completion, no HTTP status | Right CID in error handler; never invent HTTP 500 |
| TCP connect timeout | Transport exception | Right trace/correlation; no infinite retries |
| Invalid TLS certificate | TLS validation failure | Never bypass TLS verification; log safely |
| HTTP 429 with `Retry-After` | Error via decoder/callback | Same logical CID across attempts; quota/deadline enforced |
| HTTP 503 after retries | Multiple attempts | Same operation CID; distinct attempt metadata |
| Gateway returns `504` | Real HTTP response | Record gateway status; do not confuse with local timeout |
| HTTP 200 with malformed JSON | Decoder throws after headers | Failure logged with right CID; never report fake success |
| Trickling body stream | Subscription holds connection long | Deadline, cancellation, and buffer release |
| Caller cancels before callback | Late completion | Skip stale state update, restore MDC, close body |
| Reactor `publishOn` switches threads | Different schedulers | `ContextView` intact; MDC intact only via bridge |
| `contextWrite` on wrong chain | Subscriber lacks key | Explicit failure or logging default; never old tenant |
| Two subscribers on same scheduler | Event-loop reuse | A and B never mix CIDs or principals |
| OkHttp dispatcher reuse | Callbacks on shared pool | Each callback installs and restores its own MDC |
| HTTP/2 multiplexing | Multiple streams on one connection | Per-stream/request headers & context, no connection-wide state |
| Tenants A and B hit gateway concurrently | Security boundary | Never use MDC for tenant authz; zero cross-tenant leaks |
| Tracing instrumentation disabled | No outbound `traceparent` | Detect missing instrumentation; MDC alone is insufficient |
| Auto-propagation hook missing key | MDC not bridged | Test and register accessors; never assume magic |
| Request expired in queue | Task executes late | Skip HTTP attempt, log operation accurately |
| Servlet request calls WebFlux | Execution model shift | Bridge context explicitly; never copy arbitrary `ThreadLocal`s |

**For every failure mode, test both directions:** data **reaches where needed** and **never stays where it should not**. Simply asserting `MDC.get("cid") != null` is insufficient—it might belong to another request.

## 38. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "`ThreadLocal` means request-local." | `ThreadLocal` is bound to a thread, and thread pools reuse threads across requests. |
| "MDC propagates automatically across `CompletableFuture`." | Not by default; requires explicit snapshot/restore or context integration. |
| "`InheritableThreadLocal` solves all thread pools." | It runs only at thread creation, not on pooled worker reuse. |
| "An Executor wrapper suffices for every callback." | Futures can complete/schedule callbacks on contextless I/O threads; capture at callback registration. |
| "Wrapping only the success callback is enough." | Timeouts, 4xx/5xx, TLS failures, and cancellations also need context and cleanup. |
| "`MDC.clear()` in callbacks is always right." | Nested callbacks may need the caller's prior context restored instead of wiped. |
| "Reactor Context is just `ThreadLocal`." | Context follows the subscriber chain, not a pinned thread. |
| "`publishOn` loses Reactor Context." | Subscription-bound Context stays intact; MDC does not follow automatically. |
| "`contextWrite` mutates a global app-wide map." | It produces an immutable per-subscription context flowing upstream by placement. |
| "Reusing one `Mono` instance shares one CID." | Each subscription carries its own context when wired properly. |
| "`deferContextual` reads MDC." | It reads `ContextView`, not `ThreadLocal`. |
| "`Hooks.enableAutomaticContextPropagation` forwards all secrets." | Only supported accessors/contexts propagate; passing secrets everywhere is unsafe. |
| "`contextCapture` always grabs context from the thread building `Mono`." | Capture timing follows subscription and operator placement semantics. |
| "MDC `traceId` generates W3C `traceparent`." | Tracing SDKs/instrumentation handle trace/span propagation. |
| "`traceparent` is an authentication credential." | Trace headers are strictly observability metadata, not authorization proof. |
| "Baggage is fine for carrying access tokens." | Baggage can be logged/forwarded across hops; whitelist strictly and exclude secrets. |
| "Having a CID proves tenant/auth validity." | Correlation IDs prove neither identity nor permissions. |
| "Copying all inbound headers outbound is handy and safe." | Can leak tokens, cookies, and tenant identities to untrusted hosts. |
| "A singleton `RestClient` should store `currentCid` in a field." | Singletons are shared; mutable per-request fields cause data races. |
| "Connection pools preserve caller context." | Pools manage sockets/routes, not per-request identities. |
| "Future timeout means callbacks and HTTP stopped." | Tasks/connections can keep running; enforce explicit cancel and cleanup. |
| "Retries may create a brand-new request context." | Keep logical CID/deadline intact; track attempt metadata separately. |
| "Putting Deadline in MDC is enough." | Deadlines are typed logic driving timeouts, retries, and cancellation—not log strings. |
| "Multi-request tests aren't needed if single requests work." | Context leaks surface only under thread, callback, and connection reuse under concurrency. |
| "CID makes a great metric label for debugging." | High-cardinality CIDs belong in logs/traces, not time-series metric labels. |
| "`TaskDecorator` forwards `SecurityContext` and transactions too." | The example decorator moves only MDC; security/transactions have separate semantics. |
| "Virtual threads handle context in every callback automatically." | A single virtual thread keeps its `ThreadLocal`, yet hopping tasks/callbacks still needs propagation. |

## 39. Production implementation checklist

1. **Boundaries:** Identify whether inbound requests run on Servlet threads, reactive subscribers, or callbacks/futures.
2. **Context types:** Separate correlation, tracing, tenant, security, and deadline explicitly.
3. **Source of truth:** Verify tenants/principals via auth; never rely on MDC or untrusted headers for authorization.
4. **Thread pools:** Audit which executor runs every task; verify bounded queues, cancellation, and MDC restoration.
5. **Capture timing:** Capture snapshots while logical request context is valid, never on contextless completion threads.
6. **Future callbacks:** Verify success, error, timeout, cancel, and late callbacks preserve correlation and cleanup.
7. **Reactor:** Place `contextWrite`/`deferContextual` properly; never read `ThreadLocal` as truth inside `flatMap`.
8. **Schedulers:** Verify `publishOn`/`subscribeOn`, `boundedElastic`, and that zero blocking work runs on event loops.
9. **WebClient filters:** Attach headers **per request/subscription**, never from mutable singleton fields.
10. **RestClient/Feign/JDK/OkHttp:** Wire proper interceptors/instrumentation per transport; never assume universal auto-propagation.
11. **Tracing:** Create/inject/extract `traceparent`/`tracestate` and spans via official tracing SDKs.
12. **Baggage:** Whitelist keys, cap sizes, and exclude tokens, PII, and secrets.
13. **Security:** Never forward bearer tokens to unrelated origins lacking matching audience/trust.
14. **Deadlines:** Pass timing data via typed contexts/arguments and check remaining budget before queues, retries, and dispatches.
15. **Cancellation:** Cancel expired operations best-effort, close responses/bodies/buffers, and block late side effects.
16. **Retries:** Preserve logical CID/deadline across attempts, avoid duplicate POSTs, and enforce attempt budgets.
17. **Pools/reuse:** Ensure singleton HTTP clients/connections hold no current tenant/correlation in shared mutable state.
18. **Leak prevention:** Install and restore MDC, `ThreadLocal`, `ContextRegistry` accessors, and hooks cleanly across lifecycles.
19. **Tests:** Cover single-thread executor reuse, completion races, Reactor subscriber isolation, and wire HTTP header tests.
20. **Load observability:** Track missing-CID log rates, orphan spans, propagation CPU overhead, and metric cardinality.
21. **Runbook:** Maintain reproducible latch/single-thread/tracing tests for diagnosing cross-request CID leaks.
22. **Versions:** Verify Reactor/Micrometer/Spring Security tracing APIs against deployed dependency versions.

## 40. Hands-on exercise

**Scenario:** An Order API serves 500 requests/second across two tenants, `shop-a` and `shop-b`. Each request calls Inventory via `WebClient`, then calls Pricing via an async callback-only SDK. Requirements: every log line carries the logical request's `correlationId`; tenants must be authenticated; overall deadline is 1.5 seconds. Three bugs are occurring:

- Pricing callback logs occasionally print another request's CID.
- Some WebClient requests lack `X-Correlation-Id` after adding `publishOn`.
- A second Inventory retry runs after the caller already timed out, consuming extra connections.

**Questions:**

1. Why is calling `MDC.put` in the controller insufficient across `WebClient.publishOn` and the callback SDK?
2. Which context fields belong in typed `RequestContext`, and which belong in the tracing SDK?
3. Write a `WebClient` filter reading `Reactor Context` at subscription time and attaching CID per request.
4. For the callback SDK, should you capture CID at dispatch time or inside the callback? Why?
5. With `CompletableFuture.thenApplyAsync`, is an Executor wrapper capturing at `execute` always enough?
6. How do you prove `shop-b` can never mistakenly read `shop-a`'s tenant when pool size is 1?
7. How do you preserve the same deadline across attempt 1 and retry attempt 2?
8. If a callback arrives after the deadline expired, should you still close the response body and log?
9. Which metrics/traces reveal error callbacks missing context?
10. Why should `correlationId` never be a metric label?

**Guided answers:**

- Keep verified `RequestContext(correlationId, tenantId, actorId, deadline)` in application types; never use MDC for authorization.
- In Reactor, attach `contextWrite` on the subscribed chain and read via `Mono.deferContextual` in the filter; `publishOn` preserves Reactor Context.
- For the callback SDK, capture an immutable snapshot **before dispatch**, install MDC in a `try/finally` scope, and restore previous on both success and error.
- For futures, capture **at callback registration**, independent of which thread completes the future later.
- Test with a single-thread executor running A and B interleaved, asserting accurate CIDs/headers and empty worker MDC afterward.
- Pass the same `Deadline` across attempts; inspect remaining time before retrying and cancel underlying I/O when expired.
- Late callbacks only clean up and log under the captured context without committing expired business updates.
- Use tracing instrumentation for spans and W3C headers; never treat correlation IDs or baggage as security credentials.
- Label metrics by client name, route template, outcome, and error category; keep CIDs in logs and traces.

## 41. Summary

**Proper context propagation is about ownership and lifecycle, not merely copying a String.**

- **`ThreadLocal`/MDC** binds to threads. Under thread-pool reuse, **capture at dispatch, install during execution, and restore in `finally`** so data never leaks across requests.
- **`CompletableFuture`, JDK `HttpClient.sendAsync`, and OkHttp Callbacks** can complete on foreign threads; **capture at callback registration** instead of reading MDC from network/completion threads.
- **`Reactor Context`** is an immutable per-subscription context read via `deferContextual`/`ContextView` and added with `contextWrite`. It travels across `publishOn`/`subscribeOn`, yet **does not automatically turn MDC into subscriber context**.
- **Micrometer Context Propagation** bridges registered `ThreadLocal`s with Reactor Context, yet requires compatible versions, hooks, accessors, cleanup, and testing—not blind secret propagation.
- **Tracing**, **correlation IDs**, **tenants/security**, and **deadlines** serve distinct roles. Trace context is not permission; MDC is not business truth; deadlines must actively drive timeouts, retries, and cancellation.

In the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, a reliable HTTP client guarantees both **per-request data correctness** and **strict isolation across concurrent requests**. An implementation is complete only when tests prove context survives callbacks, never bleeds across thread or connection reuse, cleans up after timeouts, and introduces no security leaks or excessive observability load.
