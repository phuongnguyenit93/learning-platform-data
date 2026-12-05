# Streaming and Concurrency

## Limiting Work, Threads, and Connections to External Services

An application using Spring AI can receive many chat requests at the same time. Each request can trigger one or more tools, and each tool may call a database, REST API, or MCP server. Without resource limits at each layer, queued work can grow faster than downstream services can handle.

In the `SPRING_AI_TOOL_CALLING` module, the model requests tool invocations while the application executes `ToolCallback` and controls the resources used. `ToolCallingManager` coordinates callback invocations; `ToolCallingAdvisor` manages the loop; and the application's executors, bulkheads, and connection pools cap the amount of work actually running concurrently.

It is important to distinguish the number of tool calls within a conversation turn from the number of tools running concurrently. These two limits solve two different problems.

### 1. Four Resource Layers to Limit

A tool calling request passes through multiple resource layers:

```mermaid
flowchart TD
    A[HTTP request / conversation] --> B[ToolCallingAdvisor]
    B --> C[ToolCallingManager]
    C --> D[ToolCallback]
    D --> E[Executor / worker threads]
    E --> F[Bulkhead / semaphore]
    F --> G[HTTP connection pool]
    G --> H[External service]
    D --> I[Database connection pool]
    I --> J[Database]
```

| Resource | Limit to control | When exhausted |
| --- | --- | --- |
| Requests and conversations | Active workflows, turns per user/tenant | Reject or queue new requests |
| Work and threads | Active tasks, thread count, queue length | Wait in a bounded queue or reject |
| External services | Concurrent requests and request rate | Bulkhead/rate limiter rejects or delays |
| Connections | Sockets/connections, pending acquire count | Wait for connection until timeout or reject |
| Database | Active transactions and connections | Wait for connection, timeout, or pool exhausted |

Do not simply increase thread counts to handle more requests. If an external service can only tolerate 20 concurrent requests, opening 100 threads only leaves 80 tasks waiting or overloads the downstream service.

### 2. `parallelToolCalls` Is Not an Application Concurrency Limit

A model provider may let the model request multiple tool calls within the same response. An option such as `parallelToolCalls` (if supported by the provider) controls the model's tool-call generation behavior. It does not create a thread pool, cap HTTP connections, or guarantee parallel callback execution.

In Spring AI 2.x, `DefaultToolCallingManager` executes tool calls in a loop and invokes `ToolCallback.call(...)` synchronously. Thus, multiple tool calls in a single response are processed sequentially by the default implementation. Independent ChatClient requests can still run concurrently on different request-handling threads.

| Scenario | Runs concurrently? | Where to apply limits |
| --- | --- | --- |
| One response containing three tool calls with `DefaultToolCallingManager` | Sequential by default | Per-turn tool-call limit and per-callback timeout |
| Three independent ChatClient requests calling the same tool | May run concurrently | Tool or service bulkhead/executor |
| One tool calling three downstream APIs concurrently | Only when tool code fans out | Dedicated executor/bulkhead for downstream APIs |
| Multiple pods calling the same API | Concurrent across the cluster | Service quota, gateway, or distributed limiter |

Spring AI also provides limits on per-tool calls and total tool calls within a turn (defaulting to 40 calls per tool and 150 calls per turn in current versions). These limit call counts in a conversation turn's history, not the number of concurrently running callbacks. Do not substitute these two values for thread or connection pool limits.

`DefaultToolCallingManager`'s builder configures call-count limits and limit-exceeded policies; it does not provide a `maxConcurrentToolCalls` property or an executor to cap threads. If true concurrency across multiple tool calls in the same response is needed, the application must implement a bounded fan-out or a custom `ToolCallingManager`.

### 3. Sizing Concurrency Budgets by the Slowest Service

Each downstream service has its own capacity. For instance, the shipping service allows at most 12 concurrent requests, the database pool reserves 8 connections for AI workflows, and the executor has 16 workers. The number of requests actually sent to the shipping service should not exceed 12.

A simple sizing rule:

\[
C_{service} \leq \min(C_{executor}, C_{bulkhead}, C_{connection}, C_{downstream})
\]

Where:

- \(C_{executor}\): maximum number of tasks the executor can run concurrently.
- \(C_{bulkhead}\): number of permits allowed into the service call section.
- \(C_{connection}\): capacity of the connection pool or HTTP/2 stream limit.
- \(C_{downstream}\): concurrency quota published by the target service or measured via load testing.

With multiple pods, total concurrency is roughly per-pod concurrency multiplied by the number of pods. For example, 4 pods each allowing 12 requests can generate 48 concurrent requests to the same API. If 12 is a system-wide quota, split the budget across pods or use a distributed rate limiter/gateway.

For JDBC, the database connection pool is also a separate budget. Example Hikari configuration:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
```

Do not dedicate all 20 connections to tool callbacks if web requests, background jobs, and other business flows share the same datasource. Determine the capacity slice allocated to tool workflows and monitor pending connections and timeouts.

Measure response times, error rates, queue waits, connection acquisition, and real service limits before picking numbers. No single thread or connection count fits every application.

### 4. Bounding Work with `ThreadPoolTaskExecutor`

For callbacks performing blocking I/O, use a bounded executor to isolate the work. Configure core size, max size, and queue capacity together. An unbounded queue can accumulate too many waiting requests, raising latency and consuming memory.

Example dedicated executor for the shipping service:

```java
@Configuration
public class ToolExecutionConfiguration {

    @Bean("shippingExecutor")
    ThreadPoolTaskExecutor shippingExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setThreadNamePrefix("shipping-tool-");
        executor.setRejectedExecutionHandler(new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

With this configuration, at most 8 tasks run concurrently and at most 32 tasks wait in the queue. When both workers and queue are full, the executor rejects new tasks. The application can map rejections to a retryable overload status.

`ThreadPoolExecutor`'s rule is: use threads up to core size first; once core threads are busy, enqueue tasks; only when the queue is full grow threads beyond core size up to max size; if both max size and queue are full, reject. If the queue is unbounded, max size never helps grow threads beyond core size and the queue can exhaust memory.

Do not pick `DiscardPolicy` or `DiscardOldestPolicy` for tool calls that require a protocol result. Silently dropping tasks can leave callers waiting for results that never arrive. `AbortPolicy` surfaces overload clearly; `CallerRunsPolicy` applies backpressure, but should not be used if the submitting thread is a Reactor event loop or a thread requiring low latency.

### 5. Bounded Waiting and Handling an Overloaded Executor

Method-based `@Tool` callbacks are synchronous calls. If a callback offloads work to an executor and waits for the result, set a wait timeout and translate rejection/timeout errors into clear business errors.

```java
@Component
public class ShippingTools {

    private final ThreadPoolTaskExecutor shippingExecutor;
    private final ShippingClient shippingClient;

    public ShippingTools(
            @Qualifier("shippingExecutor") ThreadPoolTaskExecutor shippingExecutor,
            ShippingClient shippingClient) {
        this.shippingExecutor = shippingExecutor;
        this.shippingClient = shippingClient;
    }

    @Tool(description = "Look up the delivery status of an order.")
    public DeliveryStatus getDeliveryStatus(String orderId) {
        Future<DeliveryStatus> future;
        try {
            future = shippingExecutor.submit(() -> shippingClient.getStatus(orderId));
        }
        catch (TaskRejectedException ex) {
            throw new ToolOverloadedException("Delivery service is overloaded.", ex);
        }

        try {
            return future.get(4, TimeUnit.SECONDS);
        }
        catch (TimeoutException ex) {
            future.cancel(true);
            throw new ToolTimeoutException("Delivery lookup timed out.", ex);
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for delivery service.", ex);
        }
        catch (ExecutionException ex) {
            throw new UpstreamServiceException("Unable to query delivery service.", ex.getCause());
        }
    }
}
```

`ToolOverloadedException`, `ToolTimeoutException`, and `UpstreamServiceException` are application-defined exception types. With method-based tools, Spring AI passes execution errors through `ToolExecutionExceptionProcessor`; map them to safe messages for the model or rethrow them to the caller according to your application's policy.

`future.cancel(true)` only requests task interruption. It does not guarantee that an HTTP request already sent to the server is canceled or that the server will not perform side effects. Always configure connect/read/response timeouts on the HTTP client. For write operations, use idempotency keys to avoid duplicate execution when callers retry after a timeout.

### 6. Using a Semaphore Bulkhead to Protect a Service

An executor bounds tasks in a pool. A semaphore bulkhead bounds the number of calls allowed into a service, even when they arrive from different executors or code paths.

```java
@Component
public class InventoryGateway {

    private final Semaphore permits = new Semaphore(12);
    private final RestClient restClient;

    public InventoryGateway(RestClient restClient) {
        this.restClient = restClient;
    }

    public InventoryResult check(String sku) {
        boolean acquired = false;
        try {
            acquired = permits.tryAcquire(100, TimeUnit.MILLISECONDS);
            if (!acquired) {
                throw new ToolOverloadedException("Inventory service is at maximum concurrent request capacity.");
            }

            return restClient.get()
                .uri("/inventory/{sku}", sku)
                .retrieve()
                .body(InventoryResult.class);
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while waiting for inventory service.", ex);
        }
        finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

The semaphore caps concurrent calls at 12. `tryAcquire` uses a bounded wait time so requests do not hold threads forever just waiting for a permit. `finally` ensures permits are always released on success or failure.

A bulkhead does not limit calls per second. If an API has a quota of 100 requests/second, add a rate limiter. Bulkheads control concurrency; rate limiters control throughput. Both mechanisms are often used together.

The semaphore and executor do not need identical sizes. If an executor has 20 workers and the bulkhead has 12 permits, at most 12 workers enter the service; the remaining 8 workers may wait for permits. Consider where you place the bulkhead so workers are not held waiting too long.

### 7. Limiting HTTP Connections with Reactor Netty

When using `WebClient` with Reactor Netty, `ConnectionProvider` lets you limit connections per pool, pending acquire count, and connection acquire wait time.

```java
@Configuration
public class ShippingHttpConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider shippingConnectionProvider() {
        return ConnectionProvider.builder("shipping-api")
            .maxConnections(12)
            .pendingAcquireMaxCount(24)
            .pendingAcquireTimeout(Duration.ofSeconds(2))
            .maxIdleTime(Duration.ofSeconds(20))
            .maxLifeTime(Duration.ofMinutes(2))
            .build();
    }

    @Bean
    WebClient shippingWebClient(ConnectionProvider shippingConnectionProvider) {
        HttpClient httpClient = HttpClient.create(shippingConnectionProvider)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
            .responseTimeout(Duration.ofSeconds(3));

        return WebClient.builder()
            .clientConnector(new ReactorClientHttpConnector(httpClient))
            .baseUrl("https://shipping.example.internal")
            .build();
    }
}
```

Numbers in this example are illustrative values showing how to configure budgets; replace them with your service's actual quotas and latencies.

| Property | Meaning |
| --- | --- |
| `maxConnections` | Maximum connections per pool before requests must wait |
| `pendingAcquireMaxCount` | Maximum requests allowed in the pending connection queue |
| `pendingAcquireTimeout` | Maximum time to wait for a connection |
| `maxIdleTime` | How long an idle connection remains before eviction |
| `maxLifeTime` | Maximum lifetime of a connection |
| `CONNECT_TIMEOUT_MILLIS` | Maximum time to establish a TCP connection |
| `responseTimeout` | Time to wait for a response from the service |

When the pool is full, new requests wait in the pending queue. If the queue is full or waiting exceeds the timeout, the client emits an acquire timeout error. Map this error to an overload status or bounded retry; never allow an unbounded queue.

With HTTP/1.1, connections closely correspond to in-flight requests per host. With HTTP/2, one connection can multiplex many streams; consider both connection count and the server's concurrent stream limit. `maxConnections` does not equal maximum concurrent requests across every protocol.

### 8. MCP Clients Also Need Time and Thread Budgets

Tool callbacks produced by an MCP client may call an MCP server over STDIO, SSE, or Streamable HTTP. The MCP Client Boot Starter currently supports synchronous and asynchronous clients; clients within the same configuration must share the same type.

Key timing settings to distinguish:

```yaml
spring:
  ai:
    mcp:
      client:
        request-timeout: 20s
        modern:
          call-timeout: 45s
          unreachable-cool-down: 30s
```

- `request-timeout` bounds a single exchange with the MCP server.
- `modern.call-timeout` bounds an entire modern call, including multiple exchanges and input wait time.
- `unreachable-cool-down` temporarily pauses probing a server determined to be unreachable.
- Connect timeout belongs to the transport; for the JDK MCP transport, the SDK default is 10 seconds and can be customized via `McpClientCustomizer`.

MCP docs note that tool calls run on the threads Spring AI uses for tool execution, and those threads may block. When the application executes tools itself, it must use threads permitted to block. With WebFlux, never invoke blocking code directly on the event loop. The MCP WebFlux starter is the right choice when a WebFlux-based transport is needed; however, choosing that starter does not automatically impose business concurrency limits on every tool.

`request-timeout` is not a connection count limit. It only bounds the duration of one exchange. To limit concurrent requests, configure the transport pool or an application-level bulkhead.

### 9. Avoiding Blocking the Reactor Event Loop

`ChatClient.stream()` returns a `Flux`, which does not mean every callback inside is non-blocking. A typical `@Tool` method runs synchronously and may invoke JDBC, `RestClient`, or a synchronous MCP client.

Principles:

- Do not call `.block()` or wait on `Future.get()` on the Reactor event loop.
- Do not run JDBC, filesystem, or blocking HTTP directly on the event loop.
- Use a bounded worker pool for blocking operations.
- Use WebClient/R2DBC and compose `Mono`/`Flux` when non-blocking I/O is needed.
- If a `@Tool` method must return a result synchronously, ensure the callback executes on a thread permitted to block and has a timeout.
- Do not rely on `Schedulers.boundedElastic()` as your sole business limit; the global scheduler has a large queue and knows nothing about individual service quotas.

Virtual threads can reduce thread-creation overhead for blocking I/O on compatible Java/Spring versions, but they do not increase database or external service quotas. Whether using platform threads or virtual threads, still cap in-flight calls with bulkheads and connection pools.

Example moving the start of an MCP-backed ChatClient stream onto a blocking-capable scheduler:

```java
Flux<String> answer = Flux.defer(() ->
        chatClient.prompt(question)
            .stream()
            .content())
    .subscribeOn(Schedulers.boundedElastic());
```

This example protects the calling thread when tool resolution requires blocking. It does not replace dedicated bulkheads, executors, or connection pools for downstream services.

### 10. When Should You Fan Out in Parallel?

Because `DefaultToolCallingManager` executes tool calls sequentially, the application should only introduce concurrency when operations are independent and deliver a clear latency benefit.

One option is creating a composite tool. The model calls only one tool, while that method calls two independent services in parallel using a bounded executor:

In the example, `toolIoExecutor` is an executor bean with a bounded queue, configured specifically for workflow I/O tasks. The two downstream clients should still have separate bulkheads and connection pools if their quotas differ.

```java
@Component
public class OrderOverviewTools {

    private final Executor toolIoExecutor;
    private final InventoryClient inventoryClient;
    private final ShippingClient shippingClient;

    public OrderOverviewTools(
            @Qualifier("toolIoExecutor") Executor toolIoExecutor,
            InventoryClient inventoryClient,
            ShippingClient shippingClient) {
        this.toolIoExecutor = toolIoExecutor;
        this.inventoryClient = inventoryClient;
        this.shippingClient = shippingClient;
    }

    @Tool(description = "Get inventory and shipping overview for an order.")
    public OrderOverview getOverview(String orderId) {
        CompletableFuture<InventorySummary> inventory =
            CompletableFuture.supplyAsync(
                () -> inventoryClient.getForOrder(orderId), toolIoExecutor);

        CompletableFuture<DeliveryStatus> delivery =
            CompletableFuture.supplyAsync(
                () -> shippingClient.getForOrder(orderId), toolIoExecutor);

        CompletableFuture.allOf(inventory, delivery)
            .orTimeout(4, TimeUnit.SECONDS)
            .join();

        return new OrderOverview(inventory.join(), delivery.join());
    }
}
```

The executor limits active child tasks and queue depth. In production code, apply timeouts per call and for the whole composite operation, handle per-service failures independently, and keep side effects idempotent. This example fits two independent read operations; do not apply the same pattern to two dependent writes.

`orTimeout` completes the combined future with a timeout exception, but does not automatically cancel child futures or already-sent HTTP requests. Set per-HTTP-client timeouts and an explicit cancellation policy for child tasks.

If you want to run multiple tool calls concurrently directly from a single assistant message, you need a custom `ToolCallingManager` or dedicated orchestration layer. That design must:

- Use a bounded executor and bounded queue.
- Preserve tool call IDs, tool names, and response ordering matching the original request.
- Handle per-tool errors under the chosen collect-all or fail-fast policy.
- Preserve `ToolContext` per request and tenant.
- Compute `returnDirect` using the rule: direct only when every tool in the batch requests direct return.
- Never exceed the target service's bulkhead or quota.

Do not call `parallelStream()` directly on a tool call list without a controlled executor. The common ForkJoinPool is not a dedicated resource budget for tool workflows.

### 11. Bulkheads, Rate Limiters, and Circuit Breakers Solve Different Problems

| Mechanism | What it bounds | Question it answers |
| --- | --- | --- |
| Thread pool | Running tasks and queue | How much blocking work is occupying workers? |
| Semaphore bulkhead | Calls currently inside a resource section | How many requests are hitting this service simultaneously? |
| Connection pool | Connections and pending acquires | How many connections can be used? |
| Rate limiter | Starts within a time window | How many requests per second/minute? |
| Circuit breaker | Open/closed call state based on errors and slow-call ratio | Should we temporarily stop calling a failing service? |
| Timeout/deadline | Maximum wait duration | How long can a single call occupy resources? |

For example, a service may allow 10 concurrent requests yet only 50 requests/second. A bulkhead of 10 does not enforce a 50/sec quota if requests are very fast; a rate limiter controls start rate. Conversely, a 50/sec rate limiter does not stop 50 slow requests from piling up concurrently; a bulkhead caps in-flight concurrency.

### 12. Layering Timeouts

A workflow can wait in multiple places. Distinguish:

1. Executor queue wait time.
2. Bulkhead permit wait time.
3. Connection acquire time.
4. Connect timeout.
5. Response/read timeout.
6. Overall tool call timeout.
7. Overall conversation turn deadline.

Timeouts must fit within the overall deadline budget. For instance, if a request has 5 seconds remaining, do not allow a 4-second queue wait, a 3-second connection acquire, and then a 4-second response timeout. An outer timeout must cap the entire process, while component timeouts pinpoint exact bottlenecks.

When retrying, do not hold a semaphore permit during backoff when no request is running. Release the permit after each attempt and re-acquire it when starting the next attempt. For write operations, use idempotency keys to guard against timeouts occurring after the server has already committed.

### 13. Backpressure and Overload Rejection

A stable system must behave predictably when capacity runs out:

- Bounded queue: keep queued work within chosen limits.
- Acquire timeout: reject after a short wait.
- Executor rejection: return an overload error instead of queuing tasks indefinitely.
- Bulkhead rejection: report that the service has reached its concurrency limit.
- Rate-limit rejection: delay or ask for a later retry per quota.
- Open circuit breaker: temporarily stop calling the dependency.

Do not queue requests for too long solely to lower immediate error rates. Large queues inflate latency and hold request contexts, memory, threads, or connections longer. In interactive chat, fast rejection with a retry message is usually better than a request stalling for tens of seconds before timing out.

When using Reactor, keep backpressure inside the pipeline and avoid calling nested `subscribe()` inside tool callbacks to spawn unmanaged detached work. Every child task must have a clear lifecycle, timeout, error path, and cancellation policy.

### 14. Limiting per Tenant and Cluster-Wide

A JVM semaphore only bounds a single instance. If running 5 pods and each pod has a 10-permit semaphore, the system can send 50 concurrent requests to a dependency.

Split the budget into two layers:

- Per-pod bulkhead: protects each instance's CPU, workers, connection pools, and memory.
- Global quota: protects dependency limits across the cluster via an API gateway, distributed rate limiter, Redis-backed limiter, or target-service-enforced quotas.

If tenants have separate quotas, key by the server-authenticated tenant. Never read tenant IDs from model-generated tool arguments. One tenant should not exhaust semaphore capacity for other tenants; consider per-tenant semaphores combined with global limits and concurrent conversation caps.

### 15. Instrumenting to See Which Limit Is Being Hit

Spring AI emits Micrometer observations for tool calls under `spring.ai.tool`, including tool name, metadata, and execution duration. Add metrics for the application's resource layers:

| Metric | What to observe |
| --- | --- |
| Executor active threads | How many workers are busy |
| Executor queue size | Waiting work and growth trends |
| Executor rejected count | Tasks rejected due to overload |
| Bulkhead available permits | Remaining slots for a dependency |
| Bulkhead rejection/wait time | Requests denied entry and wait durations |
| HTTP active/idle connections | Whether the pool is exhausting connections |
| Pending connection acquire | Requests waiting for a connection |
| Connection acquire timeout | Pool failures to grant connections in time |
| Downstream latency/error rate | Whether target services are slowing down or failing more |
| Tool duration by name | Which tools consume the most time |

Do not put full arguments, `ToolContext`, tokens, or sensitive responses into metric labels. Use low-cardinality dimensions such as tool name, error category, and dependency name; use trace IDs to inspect individual requests.

### 16. Testing Concurrency Limits

Tests must verify limits are actually enforced under concurrent load, not just check bean configuration.

**Executor:**

- Active tasks never exceed max pool size.
- Queue never exceeds capacity.
- New tasks are rejected when both pool and queue are full.
- Task wait timeouts map to appropriate errors.

**Bulkhead:**

- Concurrent requests to a dependency never exceed permit count.
- Permits are released after success, exception, and timeout.
- Excess requests are rejected after the configured wait time.
- One tenant cannot exhaust another tenant's quota when tiered quotas exist.

**Connection pool:**

- Connections never exceed `maxConnections`.
- Pending acquire queue is bounded.
- Acquire timeout and response timeout are tested separately.
- HTTP/2 tests distinguish connection count from concurrent stream count.

**Tool workflow:**

- Multiple independent ChatClient requests do not exceed the bulkhead.
- Multiple tool calls in one response with `DefaultToolCallingManager` are confirmed to run sequentially.
- With a custom parallel manager, tool responses still match call IDs and preserve order.
- `ToolContext` across concurrent requests never mixes.
- Cancellation and timeouts do not trigger unintended re-execution of side effects.

Example bulkhead verification using a concurrency counter:

```java
@Test
void neverExceedsConfiguredConcurrency() throws Exception {
    int limit = 3;
    Semaphore permits = new Semaphore(limit);
    AtomicInteger active = new AtomicInteger();
    AtomicInteger maximum = new AtomicInteger();

    ExecutorService workers = Executors.newFixedThreadPool(12);
    List<Future<?>> tasks = new ArrayList<>();

    for (int i = 0; i < 24; i++) {
        tasks.add(workers.submit(() -> {
            try {
                if (!permits.tryAcquire(1, TimeUnit.SECONDS)) {
                    return;
                }
                int current = active.incrementAndGet();
                maximum.accumulateAndGet(current, Math::max);
                try {
                    Thread.sleep(50);
                }
                finally {
                    active.decrementAndGet();
                    permits.release();
                }
            }
            catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }));
    }

    for (Future<?> task : tasks) {
        task.get();
    }
    workers.shutdown();

    assertThat(maximum.get()).isLessThanOrEqualTo(limit);
}
```

This test verifies the semaphore invariant. Integration tests should call a mock HTTP server to measure actual concurrent requests and test pending acquire/timeouts.

### 17. Pre-Production Checklist for Tools

1. Identify which dependencies are bounded by concurrency, rate, connections, or database capacity.
2. Budget per pod and recalculate totals across replica counts.
3. Bound active workflows and queued tasks.
4. Use executors with bounded thread counts and queue capacities for blocking work.
5. Add dedicated bulkheads for critical dependencies.
6. Configure HTTP connection pools, pending acquire limits, and timeouts.
7. Never block the Reactor event loop.
8. Separate rate limiters from bulkheads; each protects a different quota type.
9. Explicitly define handling for rejection, timeout, retry, and cancellation.
10. Measure active tasks, queue depth, rejections, connection wait times, and downstream latency.
11. Load-test concurrency, including multi-request and multi-tenant traffic.
12. Keep tool callbacks stateless or thread-safe; pass `ToolContext` per request.

`ToolCallingManager` controls tool execution within a conversation turn, but it does not manage all threads and connections in your application. For a stable system, place limits where resources are actually consumed: executors for work, bulkheads for dependencies, connection pools for HTTP, and quotas/rate limiters system-wide. Combining bounded limits with timeouts, backpressure, and metrics keeps tool calling reliable even when many conversations run concurrently or an external service slows down.

### References

- [Spring AI 2.1.0 Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring AI 2.1.0 Reference — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html)
- [Spring AI 2.1.0 Reference — MCP Client Boot Starter](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-client-boot-starter-docs.html)
- [Spring AI 2.1.x API — DefaultToolCallingManager](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/model/tool/DefaultToolCallingManager.html)
- [Spring Framework 7.1 Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Reactor Netty 1.4 Reference — HTTP Connection Pool](https://projectreactor.io/docs/netty/release/reference/http-client.html)
- [Reactor Core API — Schedulers](https://projectreactor.io/docs/core/release/api/reactor/core/scheduler/Schedulers.html)

Thread, queue, permit, connection, and timeout values in the examples are illustrative configurations only. Measure actual service capacity, account for replica counts, and load-test before choosing production budgets.
