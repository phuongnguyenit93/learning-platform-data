# Reusing Clients and Managing Connection Pools

In Spring AI tool calling, a single user question can generate multiple model rounds. The model might request lookups for orders, payments, and shipping; the application executes the `ToolCallback` instances, calls several HTTP services, and sends the results back to the model. If a new client and pool are created for every request, or if concurrent requests contend over an improperly bounded pool, the application can slow down, exhaust sockets, and suffer timeouts even while model generation itself works fine.

In the **SPRING_AI_TOOL_CALLING** module, Spring AI handles `ChatClient`, `@Tool`, `ToolCallback`, input schemas, and `ToolContext`. However, the **application** is responsible for executing tools, enforcing permissions on external services, controlling retries, and optimizing resources. Reusing clients does more than reduce object allocation overhead; it also unifies tracing, timeouts, TLS, proxies, and connection pooling configuration.

This lesson uses Spring AI **2.1.0** and Spring/SDK HTTP clients as context. We distinguish `ChatClient` from `ChatModel` and HTTP transports; apply proper bean lifecycles; configure pools for outbound tool calls; define timeouts and concurrency budgets; and measure and test under load.

After this lesson, you will know:

- Why `ChatClient` and the HTTP connection pool are **two different layers**.
- How to reuse `ChatClient`, `RestClient`, `WebClient`, and tool beans.
- How to avoid mixing user data when multiple requests share clients.
- How to set `maxConnections`, pending limits, idle/lifetime, and timeouts in Reactor Netty.
- How to verify the model provider's transport before tuning pools.
- How to handle streaming, cancellation, backpressure, and retries without holding connections too long.
- How to measure performance and test reuse, pool saturation, shutdown, and connection errors.

## 1. One AI Request Can Trigger Multiple Outbound Requests

Suppose a user asks: "Has order ORD-104 been paid for and where is it in shipping?". The assistant has three tools:

1. `orders_get_status` calls the order service.
2. `payments_get_status` calls the payment service.
3. `delivery_get_tracking` calls the logistics service.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as ChatClient
    participant M as Model provider HTTP transport
    participant T as ToolCallingManager
    participant O as Orders HTTP client/pool
    participant P as Payments HTTP client/pool
    participant D as Delivery HTTP client/pool
    U->>C: Question
    C->>M: Model round 1
    M-->>C: Three tool calls
    C->>T: Execute callbacks
    T->>O: GET order
    O-->>T: Result
    T->>P: GET payment
    P-->>T: Result
    T->>D: GET tracking
    D-->>T: Result
    T-->>C: Tool responses
    C->>M: Model round 2
    M-->>C: Synthesized answer
    C-->>U: Final response
```

Therefore, **one** `ChatClient.call()` can involve multiple HTTP requests to the model provider, and **each tool callback** can issue additional HTTP requests to other backends. In Spring AI 2.x, `DefaultToolCallingManager` iterates through tool calls from a single assistant response sequentially; having the model emit multiple tool calls does not automatically turn callback execution into concurrent execution. If the application explicitly fans out in parallel, the required connection count will differ.

## 2. Three Client Layers to Distinguish

| Layer | Example | What is reused? | Who manages connections? |
|---|---|---|---|
| Assistant-level API | `ChatClient` | Prompt defaults, advisors, model reference, tool integration | Not a connection pool |
| Model adapter/SDK | `ChatModel` and provider transport | API/SDK object, HTTP transport, model settings | Provider SDK or HTTP client |
| Backend called by tools | `RestClient`, `WebClient`, MCP client | HTTP facade, codecs, base URL, filters, connector | Request factory/connector or corresponding SDK |

**Do not** assume the model provider's pool is the same pool `WebClient` uses to call the order service. In Spring AI 2.1.0, the OpenAI integration currently exposes timeout/retry properties and **OkHttp** pool metrics on the HTTP transport underlying the OpenAI SDK. Other providers differ in implementation.

Reusing `ChatClient` avoids repeated configuration and unnecessary object creation, but to tune TCP connection counts you must locate the exact transport and connection manager performing the HTTP requests.

## 3. Recommended Bean Lifecycle

```text
Spring ApplicationContext
  ChatModel provider adapter
  ChatClient for order assistant
  ChatClient for support assistant
  Tool POJO / ToolCallback beans
  Order RestClient/WebClient
  Payment RestClient/WebClient
  ConnectionProvider / SDK-managed HTTP pools
  ObservationRegistry / Tracer

Request A -> new prompt + caller context A
Request B -> new prompt + caller context B
```

Spring AI auto-configures `ChatClient.Builder` with **prototype** scope, allowing you to inject the builder into a service and call `build()` once. Common pattern:

```java
@Service
public final class OrderAssistantService {

    private final ChatClient client;
    private final OrderTools tools;

    public OrderAssistantService(
            ChatClient.Builder builder,
            OrderTools tools) {
        this.client = builder
            .defaultSystem("You help look up order statuses.")
            .build();
        this.tools = tools;
    }

    public String answer(String question, CallerContext caller) {
        return client.prompt()
            .user(question)
            .tools(tools)
            .toolContext(Map.of("caller", caller))
            .call()
            .content();
    }
}
```

The `ChatClient` instance is reused inside the service bean, while **each call** creates its own prompt and passes a per-request `CallerContext`. Never store the latest `question` or `caller` in a mutable field on a singleton.

## 4. Never Mutate a Shared `ChatClient.Builder` Per Request

A builder is meant for constructing configuration, not as shared state across HTTP requests. Dangerous example:

```java
// Avoid this pattern: multiple threads mutate the same builder.
@Service
public class UnsafeAssistant {

    private final ChatClient.Builder mutableBuilder;

    public UnsafeAssistant(ChatClient.Builder mutableBuilder) {
        this.mutableBuilder = mutableBuilder;
    }

    public String answer(String question, String systemText) {
        ChatClient client = mutableBuilder
            .defaultSystem(systemText)
            .build();
        return client.prompt().user(question).call().content();
    }
}
```

When two threads change `defaultSystem` or `defaultTools` on the same builder, configurations from two requests can bleed together. The right approach is:

- Build the client once for a workflow with fixed defaults.
- Use `prompt().user(...)`, `prompt().system(...)`, and `toolContext(...)` for per-call data.
- If multiple workflows are needed, create separate `ChatClient` beans rather than mutating a shared bean at runtime.
- Spring Boot's `RestClient.Builder` and `WebClient.Builder` are also **stateful/prototype**; build HTTP clients once during bean initialization, or call `clone()` for needed variants.

## 5. Multiple `ChatClient` Beans Sharing One Model

Spring AI allows creating multiple `ChatClient` beans for a single model, for example:

```java
@Configuration(proxyBeanMethods = false)
public class AssistantClientsConfig {

    @Bean("lookupChatClient")
    ChatClient lookupChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Assist only with authorized information lookups.")
            .build();
    }

    @Bean("supportChatClient")
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Assist with analyzing and drafting ticket replies.")
            .build();
    }
}
```

Two beans have different prompt/advisor defaults, yet **may still share the same** `ChatModel` and provider transport. Separating bean names does not mean separating HTTP pools.

When using multiple `ChatModel` types, select or define the matching builder. Calling `ChatClient.builder(chatModel)` directly can bypass Spring Boot autoconfiguration and customizations such as observation or `ChatClientBuilderCustomizer`. Compare actual configuration when building clients manually.

## 6. Share Configuration, Never User Identity

Client reuse must be paired with state isolation:

| Reused | Must stay per-request |
|---|---|
| Base URL config, TLS/proxy, codecs | Authenticated user/tenant |
| Model reference, static advisors | Per-request messages/prompts/conversation |
| Stateless `@Tool` beans | Current request's `ToolContext` |
| HTTP pool and thread-safe transport | Per-request access token/caller headers |
| `MeterRegistry` and tracing config | Correlation ID for a workflow |

Never put a user's access token or `tenantId` in **mutable default headers** on a shared `RestClient`/`WebClient`. Never store `lastUser`/`currentOrder` in a singleton callback. Caller identity must come from backend authentication on every request, and the service must verify permissions on each resource before returning data.

Similarly, adding `.tools(...)` on a `ChatClient` request appends to `.defaultTools(...)`. Never declare high-privilege tools as defaults and assume read-only requests cannot see them.

## 7. Reusing `RestClient` for Business Tools

Spring Boot auto-configures a prototype `RestClient.Builder` with the right request factory and converters. Build the client in a bean:

```java
@Configuration(proxyBeanMethods = false)
public class BackendClientsConfig {

    @Bean("ordersRestClient")
    RestClient ordersRestClient(RestClient.Builder builder) {
        return builder
            .baseUrl("https://orders.internal.example")
            .build();
    }
}
```

Call it from a service:

```java
@Service
public final class OrderGateway {

    private final RestClient client;

    public OrderGateway(
            @Qualifier("ordersRestClient") RestClient client) {
        this.client = client;
    }

    public OrderStatusDto status(String orderId) {
        return client.get()
            .uri("/orders/{id}/status", orderId)
            .retrieve()
            .body(OrderStatusDto.class);
    }
}
```

Spring Boot recommends injecting the auto-configured builder to retain converters, SSL, and customizers. Calling `RestClient.create()` directly can skip those configurations.

**Note:** `RestClient` is a facade; its pooling depends on the underlying `ClientHttpRequestFactory` and HTTP implementation (JDK HttpClient, Apache HttpComponents, Jetty, etc.). Never assume every `RestClient` uses Reactor Netty or follows identical pooling rules.

## 8. `WebClient` and Reactor Netty Global Resources

For tools using WebFlux/reactive APIs, `WebClient` and Reactor Netty are an option. Spring Boot provides a prototype `WebClient.Builder`; build a client once and reuse it.

Per Spring Framework, Reactor Netty's `HttpClient.create()` uses global resources including event loops and a connection pool. This is usually a good choice when the server shares the same lifecycle as the application process. You do not necessarily need a custom pool just because you "need to reuse clients".

If you need **backend isolation** or observe abnormal pending queues/latency, configure a dedicated `ConnectionProvider`. The next example configures only the **outbound `WebClient` to the order service**, not the model SDK's HTTP transport.

## 9. A Bounded Custom `ConnectionProvider`

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class OrdersWebClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider orderConnectionPool() {
        return ConnectionProvider.builder("orders-backend")
            .maxConnections(40)
            .pendingAcquireMaxCount(80)
            .pendingAcquireTimeout(Duration.ofSeconds(3))
            .maxIdleTime(Duration.ofSeconds(20))
            .maxLifeTime(Duration.ofMinutes(2))
            .metrics(true)
            .build();
    }

    @Bean("ordersWebClient")
    WebClient ordersWebClient(
            WebClient.Builder builder,
            ConnectionProvider orderConnectionPool) {

        HttpClient transport = HttpClient.create(orderConnectionPool)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
            .responseTimeout(Duration.ofSeconds(8));

        return builder
            .baseUrl("https://orders.internal.example")
            .clientConnector(new ReactorClientHttpConnector(transport))
            .build();
    }
}
```

`40` connections, `80` pending, `3s` acquire, and `8s` response are **example figures**, not optimal settings for every application. Test in a production-like environment and respect upstream limits.

An application-owned `ConnectionProvider` bean should close at shutdown. Never call `dispose()` inside a callback because other requests are still using that pool.

## 10. Understanding Each Pool Parameter

| Setting | Effect | Common mistake |
|---|---|---|
| `maxConnections` | Caps pool connection count | Setting it huge when upstream slows down |
| `pendingAcquireMaxCount` | Requests allowed to queue waiting for a connection | Leaving it unbounded and exhausting memory |
| `pendingAcquireTimeout` | Deadline to acquire an idle connection | Confusing it with TCP connect timeout |
| `maxIdleTime` | Duration a connection may sit idle | Setting longer than proxy/upstream timeouts |
| `maxLifeTime` | Maximum lifetime of a connection | Ignoring rotation/server limits |
| `evictInBackground` | Scans/cleans expired connections | Running too frequently and adding overhead |
| `metrics(true)` | Enables Micrometer metrics for the pool | Assuming every model SDK exports these metrics |

Connection pools are typically partitioned per remote host/port inside the provider. With HTTP/2, one TCP connection can carry multiple HTTP streams, so **concurrent requests do not necessarily equal TCP connections**.

Default pool sizing varies across libraries and versions; do not copy a default figure from an old article and treat it as a fixed standard.

## 11. Distinguishing Timeouts

An HTTP request passes through multiple phases:

```text
queue/pool acquire
    -> DNS
    -> TCP connect
    -> TLS handshake
    -> send request
    -> wait response
    -> read response/stream
    -> release/close connection
```

| Timeout | Protects which phase |
|---|---|
| Acquire timeout | Time spent waiting for a connection from the pool |
| Connect timeout | Time spent establishing the TCP connection |
| TLS handshake timeout | Time spent in the TLS handshake if configured |
| Response timeout | Time spent waiting for a response at the transport layer |
| Overall deadline | Entire request or workflow spanning multiple model/tool calls |
| Streaming idle timeout | Excessively long gaps between streaming chunks, protocol-dependent |

`responseTimeout(8s)` in the example does not mean a `ChatClient.call()` has an 8-second deadline. A tool loop can span multiple model rounds and multiple callbacks, plus queue wait time.

A good strategy is to set an **overall deadline** for the workflow and pass a **remaining budget** to each hop. Avoid letting every layer configure max retries and long timeouts that push total latency beyond what users tolerate.

## 12. Estimating Pool Capacity From Real Load

Little's Law gives a starting estimate:

```text
average in-flight requests ≈ requests/second × average latency (seconds)
```

For example, the order service receives 40 requests/second and each request holds a connection for an average of 0.25 seconds. On average there are about `40 × 0.25 = 10` in-flight requests.

`10` is **not the pool size to configure directly**. Account for peaks/bursts, p95/p99 latency, number of service hosts, HTTP/2 multiplexing, connection reuse, and slow-backend periods. Add controlled headroom, but never use an oversized pool to mask upstream overload.

Concurrent online users also do not equal required connections. A user reading the UI holds no outbound connection; another workflow may hit multiple services.

## 13. Pools Do Not Replace Concurrency Limits

A pool of `40` connections does not limit total workflow volume. If thousands of requests arrive at once, queues can still grow too long.

Limit layers should work together:

1. API rate limits per caller/tenant.
2. Concurrent `ChatClient`/model request limits.
3. Per-backend pool acquire queues.
4. Quotas/rate limits of the model provider or external APIs.
5. Retry budgets and exponential backoff.
6. Overall deadlines paired with backpressure policies.

```mermaid
flowchart LR
    U[Incoming AI requests] --> RL[Rate limit]
    RL --> C[Bounded concurrent workflows]
    C --> M[Provider SDK HTTP pool]
    C --> T[Tool callbacks]
    T --> O[Orders HTTP pool]
    T --> P[Payments HTTP pool]
    O --> OS[Order backend]
    P --> PS[Payment backend]
```

If upstream latency rises, raising `maxConnections` aggressively can slow the backend down even further. Failing fast or returning controlled `429`/`503` responses is usually better than an unbounded queue.

## 14. Example: Limiting Blocking Workflows Per Instance

```java
@Service
public class BoundedAssistant {

    private final ChatClient client;
    private final Semaphore permits = new Semaphore(24);

    public BoundedAssistant(ChatClient.Builder builder) {
        this.client = builder.build();
    }

    public String ask(String question) {
        boolean acquired = false;

        try {
            acquired = permits.tryAcquire(2, TimeUnit.SECONDS);
            if (!acquired) {
                throw new TooManyAiRequestsException();
            }

            return client.prompt()
                .user(question)
                .call()
                .content();
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted", ex);
        }
        finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
```

This is a blocking **single-JVM** example, not a cluster-wide limit. Multiple pods need a distributed rate limiter or system-wide policy. With reactive `Flux`, never acquire/release a permit in a `try/finally` wrapping the **creation** of a lazy publisher: execution actually runs upon subscription. Manage permits at subscribe/termination/cancellation and never block the event loop.

## 15. Streaming Holds Connections Longer

With `ChatClient.stream()`, the provider may send data over a single connection lasting tens of seconds or longer. Monitor:

- Open stream count and duration.
- Time to first token (TTFT) and abnormal idle gaps.
- Cancellation when a user closes the SSE connection.
- Backpressure and buffer bounds.
- Concurrent streams, if the backend supports HTTP/2.
- Whether stream completion/error actually releases/closes the connection.

Do not count each chunk as an HTTP request. Do not create a pool per chunk. Do not treat client SSE cancellation as rolling back a side-effecting tool: write callbacks need idempotency and their own state tracking.

## 16. The Model Provider's Pool Is Not Necessarily the Tool's Pool

Spring AI 2.1.0 supports many model adapters; their transports depend on the provider/SDK. For instance, the current **OpenAI Chat** documentation includes properties such as:

```properties
# Example configuration specific to the Spring AI OpenAI integration:
spring.ai.openai.timeout=60s
spring.ai.openai.max-retries=3
spring.ai.openai.connection-pool-metrics-enabled=true
```

According to the docs, the last property enables connection-pool metrics for the **OkHttp client underlying the OpenAI SDK**. It does not tune the Reactor Netty pool that `WebClient` uses to call your order service.

Notes:

- `spring.ai.openai.*` is specific to the OpenAI adapter in that documentation version, not a universal setting across all providers.
- Different providers expose their own metrics, retry settings, and pool properties.
- Before tuning, verify the provider/SDK/version in use, its concrete transport, and who owns its lifecycle.
- Do not create a new `WebClient` to "tune model HTTP" if the model SDK does not actually use that client.
- Do not assume all outbound HTTP connections share a single pool.

## 17. Retries Can Exhaust Connection Pools Faster

A timeout can be retried across multiple layers:

```text
HTTP client attempts
  × Tool adapter attempts
  × Model re-requests
  × Worker or gateway redeliveries
= Actual downstream calls can multiply sharply
```

If one model request emits three tool calls, each backend retries a few times internally, and then the model re-requests a tool after not seeing a result, total requests to the service can far exceed the user question count.

Recommended policy:

1. Assign one primary layer to own retries per error class.
2. Cap total attempts, deadlines, backoff, and jitter.
3. Honor `Retry-After` when upstream returns `429` if the API contract supports it.
4. Never retry validation, authorization, or business rejection errors.
5. Never treat an HTTP timeout as proof a mutating tool did not run.
6. Attach an idempotency key to every side-effecting action.

When pending pool connections climb, immediate retries make the problem worse. Check queue and retry metrics before increasing `maxConnections`.

## 18. Client Reuse Does Not Replace Idempotency

Suppose the tool `payments_execute_refund` calls a payment gateway. A shared HTTP client reduces handshakes and stabilizes resource usage, but does not prevent refunding twice.

The business flow requires:

- Server-generated proposal/operation ID.
- Caller identity from `ToolContext` and authorization on the current payment.
- State/version checks before execution.
- A stable downstream idempotency key across retries.
- If the response is lost after a timeout, look up the operation ID or reconcile instead of blindly sending a new command.
- Persist receipts and business outcomes in a durable ledger.

Never put request A's user token or tenant into default headers of a singleton HTTP client. If the backend requires a per-user token, set the header **per request** after authentication. For shared service-account tokens, enforce authorization at the target service and never turn a service credential into unlimited model privilege.

## 19. Reactor Netty Pool Metrics

When `metrics(true)` is enabled on Reactor Netty's `ConnectionProvider`, Micrometer can expose metrics such as:

```text
reactor.netty.connection.provider.total.connections
reactor.netty.connection.provider.active.connections
reactor.netty.connection.provider.idle.connections
reactor.netty.connection.provider.pending.connections
reactor.netty.connection.provider.max.connections
reactor.netty.connection.provider.pending.connections.time
reactor.netty.http.client.connect.time
reactor.netty.http.client.response.time
```

These are **Reactor Netty** metrics; they do not automatically represent `RestClient` backed by Apache HttpClient or the OpenAI SDK backed by OkHttp. For model providers with their own SDK transport, use that adapter/provider's metrics when available.

Spring AI also provides logical observations:

| Observation | Scope |
|---|---|
| `spring.ai.chat.client` | One `ChatClient` call/stream |
| `gen_ai.client.operation` | Each model call in the loop |
| `spring.ai.tool` | Each callback execution |

When investigating slow requests, correlate model/tool spans with pool metrics. If `spring.ai.tool` is slow while backend response time is low and `pending.connections.time` is high, the bottleneck is likely **waiting for a connection** rather than service logic.

## 20. Reading Pool Saturation Symptoms

| Signal | Possible meaning | Check next |
|---|---|---|
| `active.connections` near `max.connections` | Pool near capacity | Pending count, latency, stream count |
| `pending.connections` rising | Requests queuing to acquire | Arrival rate, upstream response latency |
| Pending acquire p95 rising | Pool contention | Backend duration, timeouts, queue limits |
| `idle.connections` near 0 | Few idle connections | May be normal under heavy load |
| `connect.time` rising | New connections are slow | DNS, TCP, TLS, proxy, network |
| `response.time` rising, pending low | Upstream responding slowly | CPU/DB/provider latency |
| `total.connections` never drops | Pool keeping idle connections or suspected leak | Max idle/lifetime, release semantics |
| Many TCP connections in `TIME_WAIT` | Connection churn | Clients recreated repeatedly, keep-alive, upstream closes |

Do not diagnose a connection leak from `total.connections` alone. Pools keep idle connections for reuse, and long streams legitimately hold active connections. Inspect timelines, connection states, traffic, queues, and shutdown behavior.

## 21. Response Lifecycle and Connection Leaks

Normally, an HTTP connection returns to the pool once its body is consumed or resources are released per the API contract. Common bugs:

- Using a low-level HTTP client and forgetting to close the response body or stream.
- Creating a streaming response without subscribing or handling cancellation.
- Creating a new transport/connection provider inside every tool callback.
- Holding `ClientResponse` or byte buffers in caches longer than needed.
- Performing blocking I/O on a Reactor event loop, stalling response reads/closes.
- Creating a new pool per tenant/request and never closing it.

With `RestClient` and `WebClient` `.retrieve()`, the framework generally manages lifecycle when the body is consumed per contract. With raw responses, `exchange()`, or custom streams, verify release semantics in your exact library version.

Never "fix a leak" simply by setting `maxConnections=10000`: that merely delays socket and file-descriptor exhaustion without removing the root cause.

## 22. Managing Connection Pool Shutdown

Custom pools should be owned by Spring and disposed when the context stops:

```java
@Bean(destroyMethod = "dispose")
ConnectionProvider paymentConnectionPool() {
    return ConnectionProvider.builder("payment-backend")
        .maxConnections(20)
        .maxIdleTime(Duration.ofSeconds(30))
        .build();
}
```

Never call `dispose()` inside individual requests while other callbacks share the pool.

Reactor Netty also maintains **global resources** in `HttpResources`. Do not trigger global disposal from a tool bean if other HTTP clients in the JVM still use those event loops/connections. In applications where Spring contexts start and stop multiple times within one JVM, consider Spring-managed `ReactorResourceFactory`.

If a provider SDK or the application creates its own `ExecutorService`, dispatcher, or custom transport, track which component owns `shutdown`. An auto-managed configuration does not behave identically to a hand-built custom transport.

## 23. One Shared Pool or Multiple Dedicated Pools?

| Design | Pros | Cons |
|---|---|---|
| Framework-shared resources | Fewer threads/objects, good reuse, simple | No strict isolation when one downstream stalls |
| Dedicated pool for orders/payments | Independent quotas, easy per-backend saturation tracking | Extra lifecycle management and config |
| Pool per request | Virtually no benefit | TCP/TLS churn, socket waste, hard shutdown |
| Pool per tenant | Serves special isolation requirements | Explosion of pools/metrics/cardinality |
| One client with user-mutable default auth header | Looks convenient | Risks leaking tokens/callers across requests |

Start with the framework's auto-configured clients/transports. Create dedicated pools when metrics justify it or explicit isolation is required. **Connection isolation** never replaces **per-request data isolation and authorization**.

## 24. Testing Client Reuse and Request Isolation

Tests should first verify object lifecycle stability:

| Scenario | Assertion |
|---|---|
| 100 requests call the same assistant service | Client is built at configuration time, not per request |
| Two users from different tenants call the tool | `ToolContext` and results never mix |
| Two requests have distinct system prompts | Shared builder is never mutated |
| Default tools vs. request tools | Sensitive tools are not exposed outside allowed workflows |
| HTTP gateway called repeatedly | No new `RestClient`/`WebClient` created inside callbacks |
| One request fails | Client/pool continues serving other requests |

An application test with a fake model and tool spy:

```java
@Test
void eachRequestKeepsItsOwnCallerContext() {
    CallerContext alice = caller("tenant-a", "alice");
    CallerContext bob = caller("tenant-b", "bob");

    assistant.answer("Where is my order?", alice);
    assistant.answer("Where is my order?", bob);

    assertThat(toolSpy.seenCallers()).containsExactly(alice, bob);
}
```

`caller` and `toolSpy` are test fixtures, not Spring AI APIs. Beyond sequential tests, run concurrent tests to catch singleton callbacks storing a mutable "current caller" field. Tests must verify real service authorization, not merely that prompts mention a tenant label.

## 25. Testing Connection Reuse With an HTTP Test Server

Use a mock HTTP server such as WireMock, MockWebServer, or a Reactor Netty test server:

1. Start the backend on a fixed port.
2. Create `WebClient` and `ConnectionProvider` **once** in the test context.
3. Send 20–50 sequential requests, consuming every response body completely.
4. Record established connections, active/idle/total connections, and HTTP successes.
5. Increase concurrency to push the pool near capacity.
6. Shut down the context and verify lifecycle cleanup.

Do not assert "50 requests must use exactly 1 TCP connection" across all transports: servers/proxies may close keep-alive connections, HTTP/2 multiplexes, and connection policy depends on the adapter. Verify reduced connection churn under proper settings, and confirm **active connections never exceed pool bounds** in defined scenarios.

## 26. Testing Saturation, Pending Queues, and Acquire Timeouts

Create a small pool and a backend that intentionally holds responses:

```java
ConnectionProvider provider = ConnectionProvider.builder("test-pool")
    .maxConnections(2)
    .pendingAcquireMaxCount(2)
    .pendingAcquireTimeout(Duration.ofMillis(200))
    .build();
```

Send more concurrent HTTP requests than capacity. Outcomes to observe:

- Some calls hold active connections.
- Some calls wait to acquire.
- When the pending queue fills or times out, requests fail in a controlled way.
- Once the backend completes, connections are reused.
- No tasks/connections remain hung indefinitely after cancellation.

Exact exception classes can vary across Reactor Netty versions. Test error categories and handling policies rather than brittle exact error messages. Use latches/barriers or controlled backend delays instead of arbitrary `Thread.sleep` calls that make tests flaky.

## 27. Testing Streaming and Cancellation

Have a fake model or backend stream multiple chunks. Cancel from the client after a few chunks:

- Subscriber receives the cancel signal.
- Client transport releases or closes the connection properly.
- Active/pending metrics return to baseline after cleanup.
- Chunks are never counted as individual model calls.
- Stream does not accumulate unbounded buffers.
- Any side-effecting tool that already ran remains recorded in the workflow ledger rather than assuming rollback.

With `ChatClient.stream()`, separate testing **model aggregation/tool loops** from testing **HTTP transport**. A fake `ChatModel` verifies round counts, while a mock HTTP backend measures real pooling without spending provider tokens.

## 28. Fair Before-and-After Benchmarking

| Metric | Comparison goal |
|---|---|
| p50/p95/p99 latency | Lower overhead/queuing without hurting success rate |
| Connection creation rate | Fewer TCP/TLS handshakes via reuse |
| Active/pending connections | No unbounded backlog |
| CPU, heap, direct memory | No unexpected growth |
| HTTP timeout/retry rate | No retry storms |
| Model rounds/total tokens | Workflow logic unchanged unexpectedly |
| Tool success/error rate | Business correctness preserved |
| Throughput at peak load | System handles reasonable bursts |

Warm up the JVM and pools before measuring; keep request mix, payload sizes, and tool-call/streaming ratios equivalent. When calling a live model provider, latency and generated text vary; use a fake model when isolating pooling effects specifically.

Client reuse **does not directly reduce model token usage**. It reduces connection and configuration overhead. To lower token costs, optimize context size, model rounds, tool result size, and retries.

## 29. When Does Caching Help More Than Increasing `maxConnections`?

Connection pooling cuts connection-setup cost, yet every cache miss still hits the backend. For repeatedly called read tools:

- Public course catalog: can be cached with a TTL.
- User orders: cache keys need tenant/owner/scope plus invalidation policies.
- Pricing/inventory: must re-check freshness before write actions.
- Side effects: never substitute input-based caching for an idempotency ledger.

A backend query that is slow because of expensive SQL will not speed up simply by enlarging the pool. Sometimes the real fix is query tuning, bounding returned data, batching, or properly scoped caching.

## 30. Common Design Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| Every request creates a new HTTP client | Creating client inside callback | Build a bean once and inject it |
| High latency waiting for sockets | Pool too small or slow upstream | Measure pending acquire/response then tune |
| File descriptors/sockets grow endlessly | Unreleased responses or undisposed custom pools | Follow proper response lifecycle and shutdown |
| Model requests slow while order pool is idle | Observing the wrong transport | Measure model SDK pool and tool HTTP pool separately |
| Shared client mixes user tokens | Mutable default header on singleton | Set auth headers per request |
| Raising `maxConnections` overloads upstream | Missing concurrency/rate limits | Bounded concurrency and backpressure |
| HTTP timeout causes duplicate payment | Retrying side effect without idempotency | Use operation IDs/reconciliation |
| Stream cancels yet stays active long after | Cancel unhandled or backend still reading | Verify transport lifecycle and deadlines |
| Metrics count every chunk as a model request | Wrong instrumentation point | Count model exchanges/stream completions |
| Shutting down one pool breaks other clients | Global dispose while pool is still shared | Manage ownership and lifecycle cleanly |

## 31. Implementation Checklist

- Identify all three layers: `ChatClient`, model SDK HTTP transport, and tool outbound HTTP clients.
- Use Spring AI's auto-configured `ChatClient.Builder`; build per workflow, not per request.
- Keep caller/session/`ToolContext` per prompt, never in mutable singleton fields.
- Inject Boot's `RestClient.Builder`/`WebClient.Builder` and build clients in beans.
- Never assume every transport uses Reactor Netty; verify the actual implementation and version.
- Use default pools when sufficient; customize only with metrics evidence or isolation needs.
- Bound active connections, pending queues, and acquire timeouts.
- Set explicit connect/response timeouts and an overall workflow deadline.
- Coordinate rate limits, concurrency limits, and retry budgets.
- Never block the Reactor event loop; manage reactive cancellation cleanly.
- Never place user tokens/identities into default headers of shared clients.
- For write tools, enforce authorization and idempotency; timeouts never prove failure.
- Enable pool metrics on the right transport; watch active/idle/pending counts and p95/p99 latency.
- Close application-owned pools/executors; never dispose shared global resources prematurely.
- Test reuse, saturation, timeouts, streaming, startup/shutdown, and tenant isolation.

## 32. Key Takeaways

- **Reusing `ChatClient` does not mean HTTP connection pools are optimized.** Tune pools on the actual underlying transport.
- Spring AI provides a prototype `ChatClient.Builder`; build clients once per workflow and create a fresh prompt per request.
- Spring Boot's `RestClient.Builder`/`WebClient.Builder` are also stateful/prototype; never mutate shared builders concurrently.
- Effective pools need **bounded connections, bounded pending queues, timeouts, and clear lifecycles**.
- HTTP/2 and streaming mean connection count does not always equal in-flight HTTP requests.
- Multi-layer retries can cause traffic storms; write tools must be idempotent.
- Reactor Netty metrics reflect Reactor Netty only; provider SDKs have their own observability hooks.
- Client reuse cuts connection overhead, whereas token cost depends on model rounds, context, tool results, and retries.
- Client reuse must preserve per-user isolation of `ToolContext`, permissions, and data.

When optimizing Spring AI tool calling, map out **which client sends requests where** before changing parameters. Keep clients aligned with the application lifecycle, size pools from real measurements, bound queues and retries, and test under load. Good performance only matters when callbacks still uphold permissions, idempotency, and accurate business results.

## References

- [Spring AI 2.1 — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1 — OpenAI Chat: Connection Properties and Pool Metrics](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html)
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html)
- [Spring Framework — WebClient Configuration and Reactor Netty Resources](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html)
- [Reactor Netty — HTTP Client Connection Pool and Metrics](https://projectreactor.io/docs/netty/release/reference/http-client.html)
