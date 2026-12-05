# Reusing Connection Resources and Avoiding Per-Request Client Creation

## Learning Objectives

After this lesson, you can:

- Distinguish the lifecycles of `ChatClient`, `ChatModel`, and the HTTP connection pool.
- Register and reuse `ChatClient` in the Spring container instead of creating a new one on every request.
- Understand how an HTTP client keeps connections open, reuses connections, and manages its pool.
- Configure connection limits, pending queues, timeouts, and connection lifetimes.
- Manage concurrent load, especially with long-running streaming requests.
- Monitor the pool and run performance tests to identify bottlenecks.

## 1. Why Reuse Clients and Connections?

A Spring AI application typically calls models many times during its runtime. If every request recreates client objects or HTTP transports, the application repeats initialization, memory allocation, configuration setup, and opening new network connections.

Establishing a connection can involve DNS lookup, TCP handshake, TLS handshake, and protocol negotiation. Over HTTPS, these steps add latency before the request even reaches the provider. If connections are kept in a pool and reused, subsequent requests can reuse established connections, lowering overhead and reducing the number of sockets to manage.

In Spring AI, distinguish three layers:

| Component | Role | Appropriate Lifecycle |
| --- | --- | --- |
| `ChatClient` | Fluent API for building prompts, choosing options/advisors, and calling models. | Typically created once at startup and reused. |
| `ChatModel` / provider API | Executes requests to the model via the provider integration. | Typically managed by Spring and reused as a bean. |
| HTTP client and connection pool | Manages network connections, keep-alive, timeouts, and sockets. | Reused throughout the application lifecycle; closed on shutdown. |

Creating a new `ChatClient` does not necessarily open a new TCP connection. Connections are managed by the underlying HTTP transport. However, repeatedly creating clients and transports increases initialization overhead, scatters configuration, and forfeits pool sharing. The goal is to keep shared infrastructure objects stable while creating prompts and request data per call.

## 2. Create ChatClient Once as a Spring Bean

When using a Spring AI Boot starter, the application can usually inject a `ChatClient.Builder` preconfigured with the default `ChatModel`. Build `ChatClient` inside a `@Bean` and inject that bean into services:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("You are a customer support assistant.")
                .build();
    }
}
```

The service reuses the created client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(ChatClient assistantChatClient) {
        this.chatClient = assistantChatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

By default, beans declared with `@Bean` are singletons in the Spring `ApplicationContext`. Multiple requests can share this `ChatClient`; each `prompt()` call creates its own request specification.

The Spring AI Boot starter provides a builder configured with the `ChatModel` and auto-configuration components of the active version. The builder may have its own scope to support creating clients with different defaults; even so, the application should call `build()` only during configuration and hold the built client as a bean. Do not hold the builder and rebuild a client inside every service call.

Avoid writing code like this in controllers or services:

```java
// Avoid: recreating and reconfiguring the client on every request.
public String answer(String question, ChatClient.Builder builder) {
    ChatClient client = builder.build();
    return client.prompt().user(question).call().content();
}
```

If different clients need different default system messages, advisors, or options, define separate named beans at startup. Do not create a new client per user merely to attach a conversation ID or request data; pass that information at the prompt/advisor request level.

## 3. Separate Shared Configuration from Per-Request Data

Stable settings such as default model, shared system instructions, shared advisors, or HTTP transport should be configured at the bean level. Per-request data such as the question, conversation ID, tenant context, and custom options should be passed when constructing the prompt.

Example:

```java
public String answer(String question, String conversationId) {
    return chatClient.prompt()
            .user(question)
            .advisors(advisor -> advisor.param("conversationId", conversationId))
            .call()
            .content();
}
```

The exact advisor API depends on the advisor in use and the Spring AI version. The key principle is that request-specific data must flow through local call parameters; never store `conversationId`, user ID, or the current prompt in mutable fields on a singleton service or singleton client.

Do not mutate a shared builder or shared configuration while multiple requests are in flight. If you need clients with different defaults, configure them before publishing the beans and reuse the built clients thereafter.

## 4. ChatClient Is Not a Connection Pool

`ChatClient` is an application-layer abstraction. It relies on `ChatModel` or provider APIs to send requests. The HTTP connection pool lives deeper down, typically inside the HTTP client used by the provider integration.

General flow:

```mermaid
flowchart TD
    A[Controller / Service] --> B[Singleton ChatClient]
    B --> C[ChatModel / Provider API]
    C --> D[Shared HTTP client]
    D --> E[Connection pool]
    E --> F[Provider endpoint]
    E --> G[Reused connection]
```

Therefore, making `ChatClient` a singleton alone does not prove connections are being reused. You must verify which HTTP transport the integration uses, how its pool is configured, and how transport lifecycle is managed.

Spring AI provider integrations may use `RestClient`, `WebClient`, a dedicated SDK, or another transport depending on the provider and version. Do not apply Reactor Netty settings to an integration using Apache HttpClient or a proprietary SDK if the adapter does not expose that configuration point.

## 5. Connection Pooling and Keep-Alive

A connection pool maintains a set of established connections that multiple requests can reuse. Once a request finishes, the connection can return to an idle state and serve the next request, depending on the protocol and transport.

Key concepts:

- **Maximum connections:** the maximum number of connections the pool may open.
- **Per-route limit:** connection cap to a specific host/route.
- **Pending acquire:** number of requests waiting to obtain a connection from the pool.
- **Acquire timeout:** maximum time to wait for an idle connection.
- **Max idle time:** duration a connection may sit idle before eviction.
- **Max lifetime:** maximum age of a connection, even if still active.
- **Keep-alive:** allows a connection to remain usable after a response completes.

Pooling reduces handshakes and socket churn. However, an undersized pool queues requests and increases latency; an oversized pool puts pressure on the provider, file descriptors, memory, and OS connection limits.

HTTP/2 can multiplex multiple requests over a single connection, so the number of connections does not necessarily equal concurrent requests. Base parameter choices on protocol, server stream limits, and transport characteristics.

## 6. Configuring a Pool for WebClient with Reactor Netty

Some integrations or custom adapters allow configuring `WebClient`. In that case, you can create a shared `ConnectionProvider` and attach it to `HttpClient`:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class AiWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider aiConnectionProvider() {
        return ConnectionProvider.builder("ai-provider-pool")
                .maxConnections(80)
                .pendingAcquireMaxCount(160)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .build();
    }

    @Bean
    WebClient aiWebClient(ConnectionProvider aiConnectionProvider) {
        HttpClient httpClient = HttpClient.create(aiConnectionProvider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .responseTimeout(Duration.ofSeconds(45));

        return WebClient.builder()
                .clientConnector(new ReactorClientHttpConnector(httpClient))
                .build();
    }
}
```

This is a transport configuration example for Reactor Netty, not a universal property across all Spring AI providers. Use it only when the integration lets you inject or customize `WebClient`/`WebClient.Builder`. If the provider starter creates its own transport, use the customization point published by that starter instead of creating an unused `WebClient`.

The values `80`, `160`, `2 seconds`, `30 seconds`, `5 minutes`, and `45 seconds` are illustrative only. Tune them to actual load, provider quotas, HTTP server limits, and application resources. Transport `responseTimeout` is not necessarily the overall business deadline for the entire AI task; apply appropriate application-level timeouts as well.

The `ConnectionProvider` bean is disposed when the Spring context shuts down via `destroyMethod`. If creating a pool outside Spring, manage closing it explicitly to avoid thread and socket leaks.

## 7. Configuring a Synchronous HTTP Client

Some integrations use `RestClient` and a synchronous request factory. When using Apache HttpClient 5 as the transport, you can configure a shared connection manager:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class AiRestClientConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient aiApacheHttpClient() {
        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(100)
                        .setMaxConnPerRoute(30)
                        .setDefaultConnectionConfig(ConnectionConfig.custom()
                                .setConnectTimeout(Timeout.ofSeconds(3))
                                .setSocketTimeout(Timeout.ofSeconds(45))
                                .build())
                        .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }

    @Bean
    RestClient aiRestClient(CloseableHttpClient aiApacheHttpClient) {
        var requestFactory = new HttpComponentsClientHttpRequestFactory(
                aiApacheHttpClient);
        return RestClient.builder()
                .requestFactory(requestFactory)
                .build();
    }
}
```

This snippet demonstrates creating a pool for `RestClient` in Spring Framework 6 with Apache HttpClient 5. Declare the required dependencies and verify APIs against your Spring Framework/HttpClient versions. Some Spring AI provider integrations do not accept a custom `RestClient` directly; in that case, configure the builder or request factory at the provider's extension point if supported.

Never create a new `CloseableHttpClient`, connection manager, or request factory inside each service method. These objects must be shared and closed when the application shuts down.

## 8. Sizing the Pool Based on Actual Load

There is no single `maxConnections` value suitable for every application. Start by measuring:

- Concurrent AI requests during peak hours.
- Average and p95/p99 duration per call.
- Ratio of streaming requests and stream durations.
- Provider connection, request, and token limits.
- Number of application instances sharing the quota.
- CPU, memory, file descriptor, and socket limits per instance.

If many requests wait on connections, check active/pending pool counts and acquire timeouts. If the pool is frequently idle while requests remain slow, the bottleneck likely lies in the provider, model generation, DNS, TLS, gateway, or application processing.

An initial estimate can use Little's Law: average concurrent requests roughly equal throughput multiplied by time spent in the system. This is only a load estimate—not a substitute for benchmarking—and does not directly dictate open connection count, especially with HTTP/2 multiplexing or streaming.

Increasing pool size does not make the model generate tokens faster. It only reduces connection acquisition wait when the pool is the bottleneck. If the provider is already at quota or concurrency limits, enlarging the pool can increase error rates.

## 9. Managing Streaming and Synchronous Requests

A `ChatClient.stream()` request can hold a connection for as long as the model is generating content. If all requests share a small pool, long streams can occupy connections and make short requests wait.

Control measures:

- Cap concurrent streams per user, tenant, and provider.
- Use bulkheads or semaphores to bound long-running tasks.
- Consider separate pools for streaming vs. synchronous requests if the transport/provider supports separate configuration.
- Set idle timeouts, overall deadlines, and cancellation policies when clients disconnect.
- Do not buffer an entire stream in memory if the UI needs chunks directly.
- Measure time to first chunk and stream duration, not just total latency.

Splitting pools is not always necessary. If a provider has a low connection limit or uses HTTP/2 effectively, a single pool with proper quotas and concurrency policies may suffice. Decide based on measured data.

## 10. Reusing Clients While Keeping Requests Independent

Shared clients should keep stable configurations and hold no per-user state. For example, never store conversation history in a singleton service field and mutate it per request.

Pass request data via parameters:

```java
public String answer(String question, String locale) {
    return chatClient.prompt()
            .system("Respond in language: " + locale)
            .user(question)
            .call()
            .content();
}
```

In this example, `locale` is attached to the system message for this specific request. If conversation memory is needed, pass `conversationId` through the parameter API of the memory advisor in use; exact syntax depends on the advisor. If an advisor holds state, verify that it is concurrency-safe or create per-request state. Reusing `ChatClient` does not automatically make every collaborator thread-safe.

For multi-tenancy, never store tenant context in a shared mutable field. Extract context from the request's security principal and propagate it using the appropriate mechanism for MVC or Reactor.

## 11. Lifecycle and Resource Cleanup

Spring manages singleton bean lifecycles. When the application shuts down, beans with destroy callbacks can close HTTP clients, connection providers, and associated schedulers.

Principles:

- Prefer letting Spring Boot/provider starters manage auto-configured transports.
- If creating a custom connection pool, register it as a bean and declare an appropriate destroy method.
- Never dispose a pool after each request.
- Never create a new thread pool or scheduler on every model call.
- When reloading configuration, swap pools in a controlled manner and close the old pool after in-flight requests complete.
- Never leave response bodies or streams open after the caller completes or cancels.

If using a dedicated client SDK, read the SDK's lifecycle guide: some clients require `close()`, some use shared transports, and some manage resources via Spring beans. Never call `close()` on a shared client after every request.

## 12. Observing Connection Pools and Performance

Monitor metrics per provider/route:

| Metric | Signal to Watch |
| --- | --- |
| Active connections | A pool frequently hitting max can cause queueing. |
| Idle connections | Too few idle connections at peak can force frequent new connections. |
| Pending acquire | Sustained growth indicates requests waiting for connections. |
| Acquire timeout count | Requests failing to obtain a connection within the deadline. |
| Connection creation/close rate | High rates may indicate lack of reuse or upstream connection closes. |
| Connect/TLS latency | Unusually high values point to network or handshake issues. |
| Response latency | Separates provider wait time from connection acquisition time. |
| First-token latency | Critical for streaming UX. |
| Stream duration | Long streams can hold resources for extended periods. |

Attach correlation IDs and route/model info to traces or structured logs. Avoid using prompts, user IDs, or conversation IDs as high-cardinality metric labels. Never log API keys, authorization headers, or sensitive content.

Reactor Netty and Apache HttpClient expose metrics differently; enable instrumentation according to the transport in use. Do not assume every Spring AI integration automatically exports the same metric set.

## 13. Testing Resource Reuse and Concurrent Load

You can verify the design at multiple levels:

| Test | Scope |
| --- | --- |
| Bean lifecycle test | Verifies services receive the same Spring-managed `ChatClient` bean rather than creating clients inside request methods. |
| HTTP transport integration test | Verifies multiple requests reuse connections under test server keep-alive. |
| Concurrency test | Sends concurrent requests and confirms request contexts never leak or mix. |
| Pool saturation test | Generates load exceeding pool limits to observe pending acquisitions and timeouts. |
| Streaming test | Simulates long streams and client cancellations to confirm resources are released. |
| Load test | Measures throughput, p95/p99, first-token latency, connection counts, and provider errors. |

When testing connection reuse, use a mock HTTP server supporting keep-alive and observe how many connections are opened. Do not just count `ChatClient` objects, because client objects do not represent sockets.

When testing concurrency, give each request distinct data such as conversation ID and tenant ID; verify responses and traces never cross-contaminate contexts. If testing against real models, cap request counts, control costs, and use non-sensitive data.

## 14. Common Design Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| `ChatClient.builder()` or `builder.build()` per request | Repeated object creation and setup; hard to manage defaults. | Build the client as a bean and reuse it. |
| Creating an HTTP client/pool inside a service method | Connections are not shared effectively; increases sockets and handshakes. | Create the transport once and manage it with Spring. |
| Sharing a mutable builder across requests | Request configurations can interfere with one another. | Configure builders at startup; pass request data per call. |
| Pool too small | Pending acquires and timeouts spike. | Measure concurrency and hold times, then size the pool. |
| Pool too large | Consumes extra resources and may exceed provider limits. | Size according to quotas and real load. |
| Unbounded streaming | Long streams exhaust connections and resources. | Apply bulkheads, timeouts, and concurrency limits. |
| Disposing client after each request | Other requests lose transport or must re-establish connections. | Close resources on application context shutdown. |
| Measuring only total latency | Cannot tell whether pool or model is slow. | Measure acquire, connect, first token, response, and stream duration. |

## 15. Implementation Checklist

- Declare `ChatClient` as a Spring bean and inject it into services.
- Reuse `ChatModel` and provider APIs managed by the starter.
- Verify the actual HTTP transport used by each provider integration.
- Use a shared connection pool and configure its lifecycle explicitly.
- Configure max connections, pending queue, acquire timeout, and idle/lifetime based on load.
- Set connect timeouts, response/read timeouts, and business deadlines.
- Cap streaming concurrency and handle cancellations.
- Never store request-specific state in singleton clients/services.
- Monitor active/idle/pending connections and per-stage latency.
- Test connection reuse, concurrency, pool saturation, and shutdown.

## Key Takeaways

`ChatClient` is the application-layer API for calling models; the HTTP connection pool lives in the underlying transport. Create `ChatClient` and `ChatModel` in the Spring container, reuse them across requests, and pass variable data at the prompt level. Connection reuse depends on the HTTP client and provider integration, so verify the actual transport and configure pooling at the proper extension point.

Pools need clear connection limits, queues, timeouts, and lifecycles. Streaming holds resources longer than synchronous requests, requiring explicit concurrency and cancellation controls. Measure pool metrics alongside per-stage latency to tune against real load; adding more connections will not make a model generate faster if the bottleneck is at the provider.

## Self-Check Questions

1. How do `ChatClient`, `ChatModel`, and the HTTP connection pool differ in responsibility?
2. Why should `ChatClient` not be built on every request?
3. Why is making `ChatClient` a singleton insufficient to prove connections are reused?
4. How do `maxConnections`, pending acquire, and acquire timeout affect requests?
5. Why can streaming force synchronous requests to wait when sharing a small pool?
6. Which metrics help distinguish pool saturation from model/provider latency?
