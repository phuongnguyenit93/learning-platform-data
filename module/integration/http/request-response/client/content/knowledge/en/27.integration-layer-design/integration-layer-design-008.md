# Managing Beans, Stateful Builders, and Resource Lifecycles

A Java HTTP client can take only a few lines to instantiate, yet how you initialize and manage it directly affects the reliability of the entire application. Creating a new HTTP client per request prevents connection pool and TLS session reuse; sharing a single **mutated** builder across partners mixes up base URLs, headers, credentials, or filters; failing to close pools and event loops leaves threads, sockets, or file descriptors open after the Spring context stops.

In Spring Boot, distinguish three concepts: **bean scope**, **builder mutability**, and **resource ownership**. A stateful builder is meant only for the configuration phase; a built client is typically reused across requests; connectors, connection pools, executors, and event loops have their own lifecycles and must be closed by their rightful owner.

This lesson belongs to the **Integration Layer Design** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Scenarios use Spring RestClient, WebClient, JDK HttpClient, Apache HttpClient 5, and Reactor Netty to clarify bean configuration, builders, timeouts, retries, TLS/proxies, connection management, observability, and network fault testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish Spring singleton/prototype beans from actual builders, clients, and transports.
2. Explain why `RestClient.Builder` and `WebClient.Builder` are stateful while built clients carry stable configuration.
3. Build dedicated clients per dependency using prototype builders or `clone()`, preventing configuration leaks.
4. Identify which bean owns pools, event loops, executors, SSL/TLS material, and response resources.
5. Manage Reactor Netty global resources, custom `ConnectionProvider`s, and shutdown lifecycles.
6. Apply ownership principles to Apache HttpClient 5 and JDK HttpClient.
7. Pass tokens, correlation IDs, tenants, and request metadata without mutating shared builders.
8. Design cleanup, timeouts, and cancellation so failed requests never leak connections.
9. Test client isolation, resource reuse, and resource closing in integration tests.

## 2. Four Lifecycle Tiers Often Confused

| Tier | Examples | When Created? | When Ended? |
| --- | --- | --- | --- |
| **Builder** | `RestClient.Builder`, `WebClient.Builder`, `HttpClient.Builder` | While configuring a client | After `build()`; do not reuse across requests |
| **Client facade** | `RestClient`, `WebClient`, `java.net.http.HttpClient` | Typically at Spring context startup | When component/context closes per ownership |
| **Transport resources** | Pools, event loops, connection managers, executors | When transport initializes/starts | By the transport/context owner |
| **Per-request resources** | Response body streams, `DataBuffer`, request subscriptions | Per request | When fully read, closed, released, or cancelled |

A `WebClient` object itself is lightweight, merely referencing a connector, codecs, and filters. Creating a `WebClient` wrapper does not automatically create a new pool; conversely, creating a new `ConnectionProvider` on every request definitely wastes resources.

~~~text
Spring ApplicationContext
        |
        +--> Catalog WebClient -------------+
        |                                   |
        +--> Pricing WebClient -----------+ |
        |                                 | |
        +--> HTTP Connector(s)            | |
                    |                     | |
                    v                     v v
             ConnectionProvider / Event loops
                    |
               TCP/TLS sockets
                    |
              Per-request bodies

Builder: configure before build
Client: reusable facade
Pool/loops: owned resources
Body: must consume/release/cancel
~~~

**Do not apply the same `close()` pattern to every tier.** Calling close on `WebClient` or `RestClient` as if they always expose a direct close method misunderstands the API; underlying resources live in the connector, request factory, or HTTP engine underneath.

## 3. What Does Spring Bean Scope Control?

By default, `@Bean` in Spring uses **singleton scope**: one instance per bean definition in an `ApplicationContext`. Prototype scope creates a fresh instance whenever the container resolves a request for that bean.

| Scope | Behavior | Use in HTTP Integration Layer |
| --- | --- | --- |
| **singleton** | One bean instance in the context | Built HTTP clients, connection managers, pools, adapters |
| **prototype** | New bean instance per container resolution | Stateful builders used to configure individual clients |
| **request** | Tied to inbound HTTP request lifecycle | Rarely needed for outbound clients; never create pools per request |
| **session** | Tied to inbound session | Unsuitable as a default for outbound transport |

Common pitfall: **injecting a prototype into a singleton resolves the prototype once when the singleton is constructed**—it does not turn that field into "create a fresh object on every method call."

~~~java
@Service
public class DangerousFactory {
    private final WebClient.Builder builder;

    public DangerousFactory(WebClient.Builder builder) {
        this.builder = builder; // Injected once.
    }

    public WebClient create(String baseUrl) {
        // Every call mutates the SAME builder.
        return builder.baseUrl(baseUrl).build();
    }
}
~~~

This factory risks cross-contaminating configurations when multiple threads call `create` concurrently or as `defaultHeader`, `filter`, and other options accumulate. Prototype scope on the bean definition **does not** refresh a builder field inside a singleton.

## 4. Spring Boot Provides Prototype Builders, Yet Builders Remain Stateful

Spring Boot auto-configures prototype `RestClient.Builder` and `WebClient.Builder` beans when classpath/auto-configuration conditions match. These builders come preconfigured with the application's message converters/codecs, request factory/connector, and customizers.

Receiving a builder as a parameter of each `@Bean` method lets Spring resolve a fresh builder instance:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class PartnerRestClients {

    @Bean
    RestClient catalogRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://catalog.partner.example")
                .build();
    }

    @Bean
    RestClient pricingRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://pricing.partner.example")
                .build();
    }
}
~~~

Here, Spring resolves a separate prototype builder for each `@Bean` factory method. `catalogRestClient` and `pricingRestClient` are two singleton clients with distinct base URLs. Whether they have **separate pools** or **share a pool** depends on the request factory/transport Spring Boot selects, not merely the number of beans.

### Why Calling `RestClient.create()` or `WebClient.create()` Differs

Static factory methods construct clients straight from the framework, bypassing Spring Boot's customizers. As a result, your application may miss:

- Auto-configured HTTP message converters/codecs.
- SSL bundles or application transport settings.
- Observation/Micrometer metrics and customizers.
- Custom serialization or request factory configurations.

Static factories are not always wrong, yet inside Spring Boot, **prefer injecting Boot-provided builders** and building clients within the application lifecycle.

## 5. A Built Client and a Mutating Builder Are Two Different Objects

Understanding how they behave is critical:

~~~text
Builder A --baseUrl(catalog)--> build() --> RestClient catalog
    |
    +----baseUrl(pricing)---> build() --> RestClient pricing

Builder A accumulates state.
Built RestClient catalog does not become the pricing client.
However, new mutations on Builder A affect
subsequently built clients.
~~~

`RestClient` and `WebClient` are designed to be **reused across requests** with stable configuration; for `WebClient`, Spring Framework explicitly notes the built client is immutable and variants can be derived via `mutate()`.

However, an immutable facade configuration **does not automatically make every collaborator passed into the facade immutable or thread-safe**. A custom `ExchangeFilterFunction` holding a mutable field, an interceptor holding a shared `Map`, or a non-thread-safe token provider still causes race conditions.

### Anti-Pattern: Mutating a Builder's Default Authorization Header Per Request

~~~java
public WebClient forRequest(String accessToken) {
    return sharedBuilder
            .defaultHeader("Authorization", "Bearer " + accessToken)
            .build();
}
~~~

Consequences include User A's token becoming the default on Client B, unbounded memory growth from accumulated filters/headers, and race conditions under concurrent requests.

**Proper fix:** configure the client once; attach tokens **per request** or use an authentication filter/provider scoped to context and tenant.

## 6. Using `clone()` to Branch Configuration

When one component genuinely needs to derive multiple clients from a common setup, clone the builder before each branch:

~~~java
import org.springframework.web.reactive.function.client.WebClient;

public final class PartnerClientFactory {
    private final WebClient.Builder template;

    public PartnerClientFactory(WebClient.Builder bootBuilder) {
        this.template = bootBuilder;
    }

    public WebClient createCatalogClient() {
        return template.clone()
                .baseUrl("https://catalog.partner.example")
                .build();
    }

    public WebClient createPricingClient() {
        return template.clone()
                .baseUrl("https://pricing.partner.example")
                .build();
    }
}
~~~

Conditions:

- `template` serves strictly as an immutable baseline and is **never mutated** after entering the factory.
- Branches call `clone()` and customize independently; never mutate the same builder from multiple threads.
- Cloning a builder **does not guarantee** deep-copying every collaborator referenced by the builder. Connectors, filter instances, or registries may remain shared.
- Factories should create clients **per dependency at startup or during controlled config changes**—never unboundedly per user or request.

For `RestClient.Builder`, the same principle applies:

~~~java
RestClient catalog = template.clone()
        .baseUrl("https://catalog.partner.example")
        .build();

RestClient pricing = template.clone()
        .baseUrl("https://pricing.partner.example")
        .build();
~~~

If you want a genuine fresh prototype builder from the container each time a factory constructs a client, consider `ObjectProvider<RestClient.Builder>` and `getObject()`. That differs from `clone()` because Spring can apply lifecycle customizers per builder instantiation; choose based on need and cost.

## 7. Using ObjectProvider When a Fresh Prototype Builder Is Needed Per Creation

~~~java
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class RestClientFactory {
    private final ObjectProvider<RestClient.Builder> builders;

    public RestClientFactory(
            ObjectProvider<RestClient.Builder> builders) {
        this.builders = builders;
    }

    public RestClient createFor(String baseUrl) {
        // Resolves a new prototype each time getObject() is called.
        return builders.getObject()
                .baseUrl(baseUrl)
                .build();
    }
}
~~~

This is a **configuration-time** tool, not an invitation to create clients per request. If `baseUrl` comes from untrusted input, the factory must also enforce host allowlists, schemes, TLS policies, and SSRF protection.

### Comparing Three Common Approaches

| Approach | Behavior | When to Use |
| --- | --- | --- |
| Inject builder directly into each `@Bean` method | Separate prototype per bean creation | Creating named clients at startup |
| Inject one builder and `clone()` | Branches from current template | Reusing an unmutated template |
| Inject `ObjectProvider<Builder>` | Container resolves fresh prototype on demand | Factory creating a bounded set of clients or controlled runtime configs |

Never mark a client facade `@Scope("prototype")` just to "fix thread safety." Creating new clients per request disrupts pool lifecycles and still fails to fix shared mutable filters or token providers.

## 8. Singleton Clients Per Dependency

A common layout:

~~~text
InventoryGateway (application port)
           |
           v
InventoryHttpAdapter (singleton)
           |
           v
inventoryRestClient (singleton)
           |
           v
Configured request factory / connection pool

PriceGateway (application port)
           |
           v
PricingHttpAdapter (singleton)
           |
           v
pricingRestClient (singleton)
           |
           v
Configured request factory / connection pool
~~~

Clear bean names like `inventoryRestClient` and `pricingWebClient` eliminate ambiguity in dependency injection:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class InventoryHttpAdapter {
    private final RestClient client;

    public InventoryHttpAdapter(
            @Qualifier("inventoryRestClient") RestClient client) {
        this.client = client;
    }

    public String fetchRaw(String sku) {
        return client.get()
                .uri("/v1/inventory/{sku}", sku)
                .retrieve()
                .body(String.class);
    }
}
~~~

This illustrates bean selection; real apps should never pass raw JSON straight into the domain. Adapters deserialize into integration DTOs, validate/map, and classify statuses and errors as covered in integration-layer design.

### Do Not Share Every Configuration Just Because Clients Share a Runtime

Different partners may require separate:

- Base URLs, tokens, and TLS client certificates.
- Retry policies and deadlines.
- Proxy/no-proxy routes.
- Per-upstream connection pool limits.
- Headers and correlation propagation rules.

You can share codecs/`ObservationRegistry`/event loops across an app, but never accidentally share credentials or trust material across dependencies in different trust domains.

## 9. Use Request Specs Per Request Instead of Mutating Global Builders

Once a client is built, anything varying per request belongs on the request itself:

~~~java
public String callInventory(
        RestClient inventoryClient,
        String sku,
        String bearerToken,
        String correlationId) {

    return inventoryClient.get()
            .uri("/v1/inventory/{sku}", sku)
            .headers(headers -> {
                headers.setBearerAuth(bearerToken);
                headers.set("X-Correlation-ID", correlationId);
            })
            .retrieve()
            .body(String.class);
}
~~~

Similarly for `WebClient`:

~~~java
public Mono<String> callInventoryAsync(
        WebClient inventoryClient,
        String sku,
        String bearerToken) {

    return inventoryClient.get()
            .uri("/v1/inventory/{sku}", sku)
            .headers(headers -> headers.setBearerAuth(bearerToken))
            .retrieve()
            .bodyToMono(String.class);
}
~~~

These snippets show method bodies and require appropriate Spring and Reactor imports. Never log `bearerToken`, never accept tokens from unverified inputs, and never forward `Authorization` across redirects to another host unless permitted by policy.

### Reactive Request Context Is Not Equivalent to ThreadLocal

In Reactor, execution hops across threads. For subscriber-scoped correlation IDs or credentials, use Reactor Context or a tested propagation mechanism instead of relying on raw `ThreadLocal` to keep tenants isolated. Filters should read context at subscription time and avoid storing request-specific state in shared mutable fields.

## 10. Bean Scope Does Not Determine Connection Pooling

Two `WebClient` beans can share an HTTP connector/event loops while transport manages pooling underneath. Conversely, a single `WebClient` bean can use its own connector backed by a custom provider.

| Object | What Does It Control? |
| --- | --- |
| `@Bean` singleton | How many facade instances live in the context |
| `WebClient.Builder` | Filters, codecs, default headers, connector config |
| `ReactorClientHttpConnector` | Bridges `WebClient` to Reactor Netty |
| `ConnectionProvider` | Per-endpoint/remote-address pooling per policy |
| `LoopResources` | Event-loop thread group |
| Reactor Netty `HttpClient` | Transport config, proxy, TLS, timeouts |
| RestClient `ClientHttpRequestFactory` | I/O and pooling mechanics per implementation |

**A singleton client does not automatically mean the pool is bounded.** Verify the implementation, connection limits, pending acquire limits, max idle times, proxies, TLS, and metrics.

## 11. Reactor Netty: Shared Global Resources by Default

Per Spring Framework documentation, Reactor Netty `HttpClient` by default typically participates in **global Reactor Netty resources** comprising event loops and connection pools. This fits many applications because threads and pools are reused efficiently.

~~~text
WebClient catalog -----+
                       |
WebClient pricing -----+----> Reactor Netty global HttpResources
                       |          |
WebClient profile -----+          +--> Event loops
                                  +--> Connection pool(s)
                                  +--> TCP/TLS connections
~~~

When an application lives for the lifetime of the JVM and shuts down with the process, global resources usually terminate with the process. However, environments that start/stop `ApplicationContext`s within one JVM (WAR deployments, integration test suites, embedded plugins/containers) must pay attention to releasing context-owned resources.

### Spring-Managed `ReactorResourceFactory`

Spring Framework provides `ReactorResourceFactory` to tie Reactor Netty resources to the `ApplicationContext` lifecycle:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.ReactorResourceFactory;

@Configuration(proxyBeanMethods = false)
public class ReactorResourcesConfiguration {

    @Bean
    ReactorResourceFactory reactorResourceFactory() {
        ReactorResourceFactory factory = new ReactorResourceFactory();
        factory.setUseGlobalResources(true);
        return factory;
    }
}
~~~

In Spring Boot, **check existing auto-configuration before declaring this bean manually** to avoid duplicate managers or interfering with Boot-managed lifecycles. This example illustrates Spring's global resource management rather than being a copy-paste recommendation for every Boot app.

**Warning:** shutting down global resources affects **every client using them across the JVM**, not just one `WebClient` bean. Never call `HttpResources.disposeLoopsAndConnections()` from a single adapter while other clients in the application are still active.

## 12. Reactor Netty: Custom ConnectionProvider with Explicit Ownership

When a dependency needs its own pool, declare a provider bean and let Spring dispose of it:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class PartnerReactiveClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-outbound")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();
    }

    @Bean
    WebClient partnerWebClient(
            WebClient.Builder builder,
            ConnectionProvider partnerConnectionProvider) {

        HttpClient transport = HttpClient.create(partnerConnectionProvider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

        return builder
                .baseUrl("https://partner.example")
                .clientConnector(new ReactorClientHttpConnector(transport))
                .build();
    }
}
~~~

This creates **a dedicated pool used by `partnerWebClient`**. `@Bean(destroyMethod="dispose")` instructs Spring to call `dispose()` on context close. Per Reactor Netty, `dispose()` triggers asynchronously without blocking; if you need to await completion or drain gracefully, use `disposeLater()` and an appropriate lifecycle callback **off the event-loop thread**.

### Pool Parameters to Evaluate

| Parameter | Role | If Misconfigured |
| --- | --- | --- |
| `maxConnections` | Maximum pool connections | Too high: socket/upstream strain; too low: queuing |
| `pendingAcquireMaxCount` | Max requests queued for a connection | Unbounded: huge queue, high memory/latency |
| `pendingAcquireTimeout` | Max wait for a connection | Too long: breaches caller deadlines |
| `maxIdleTime` | Allowed idle duration | Exceeds server idle timeout: stale-connection errors |
| `maxLifeTime` | Max connection age | Unbounded: old TLS/sessions linger |
| `evictInBackground` | Scheduled idle eviction | Overhead; measure necessity |
| `metrics` | Pool state metrics | Disabled: blind to pool exhaustion |

Values 40/80/2s/30s are discussion examples, not universal defaults. Tune with load tests, upstream limits, and latency budgets. Under HTTP/2, multiplexed stream semantics mean concurrency cannot be inferred solely from connection counts.

### Using a Custom Provider Without Custom Loops

`HttpClient.create(provider)` binds a dedicated pool while potentially still using Reactor Netty's current event-loop resources. Disposing the provider does not stop global event loops; never shut them down unless you own them.

## 13. Ownership: Whoever Creates It Is Responsible for Closing It

A shared resource needs **one clear owner** while consumers borrow it:

~~~text
                 Spring ApplicationContext
                           |
                           v
                 ConnectionProvider bean
                           |
                     owns / disposes
                           |
          +----------------+----------------+
          |                                 |
          v                                 v
  WebClient A (borrows)            WebClient B (borrows)

Shutdown:
1. Stop accepting new requests
2. Drain/cancel in-flight requests within deadline
3. Stop client workers/observers
4. Owner disposes ConnectionProvider
5. Spring context finishes closing
~~~

| Resource | Typical Owner | What Other Consumers Do |
| --- | --- | --- |
| Boot-managed global Reactor Netty resources | Boot/Spring context or process lifecycle | Individual clients never dispose |
| Custom `ConnectionProvider` bean | Context/config creating the bean | Clients borrow; owner disposes once |
| Apache shared connection manager bean | Context creating the manager | Apache clients borrow; never close manager themselves |
| Custom `ExecutorService` | Bean configuring the executor | Clients use; owner shuts down |
| JDK `HttpClient` | Bean/module creating the client | Requests share; owner shuts down on supporting JDK |
| Response `InputStream`/`DataBuffer` | Request invocation | Consumer reads/closes/releases/cancels |

**Distinguish two kinds of sharing:** sharing a properly configured, effectively immutable client facade is normal; sharing a **mutable builder** across concurrent execution paths is hazardous; sharing transport resources requires explicit policies and ownership.

## 14. Apache HttpClient 5 and RestClient: Shared Connection Managers

With `RestClient` backed by Apache HttpClient 5, you can manage the connection manager and `CloseableHttpClient` explicitly as Spring beans.

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class ApachePartnerClientConfiguration {

    @Bean(destroyMethod = "close")
    PoolingHttpClientConnectionManager partnerConnectionManager() {
        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create().build();
        manager.setMaxTotal(80);
        manager.setDefaultMaxPerRoute(30);
        return manager;
    }

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient(
            PoolingHttpClientConnectionManager partnerConnectionManager) {

        return HttpClients.custom()
                .setConnectionManager(partnerConnectionManager)
                .setConnectionManagerShared(true)
                .build();
    }

    @Bean
    RestClient partnerRestClient(
            RestClient.Builder builder,
            CloseableHttpClient partnerApacheClient) {

        return builder
                .baseUrl("https://partner.example")
                .requestFactory(new HttpComponentsClientHttpRequestFactory(
                        partnerApacheClient))
                .build();
    }
}
~~~

`setConnectionManagerShared(true)` tells the client that the connection manager is managed **externally**; closing the client will not close the manager. Since Spring creates the manager and client as separate beans, container dependency ordering handles closing the client before the manager; verify destruction order if customizing lifecycles.

### Avoid Unnecessary Double-Closing

If you omit `setConnectionManagerShared(true)`, `CloseableHttpClient` owns and closes the connection manager when closed. In that case, do not simultaneously configure the manager bean to close itself independently unless verified. Pick **one ownership model** and document it in code review.

### Add Timeouts at the Right Layer

In production, explicitly set request-level connect, connection-request, and response timeouts matching the Apache HttpClient 5 API and Spring request factory in use. Timeouts must fit within the end-to-end budget; never assume a bounded pool automatically creates request timeouts.

## 15. JDK HttpClient: Reuse and JDK-Version-Aware Shutdown

`java.net.http.HttpClient` should be reused to benefit from connection and TLS reuse. Example:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class JdkOutboundClientConfiguration {

    @Bean
    HttpClient catalogJdkHttpClient() {
        return HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .version(HttpClient.Version.HTTP_2)
                .build();
    }
}
~~~

**Important JDK compatibility note:** starting in Java 21+, `HttpClient` exposes `close()`, `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, and `isTerminated()`. **Java 11/17 lack this lifecycle API**. Never copy `@Bean(destroyMethod="close")` into a Java 17 project expecting it to compile or close resources like Java 21.

On Java 21+, you can implement a deadline-bounded shutdown policy:

~~~java
public static void stopClient(java.net.http.HttpClient client) {
    client.shutdown(); // Stop accepting new requests.
    try {
        boolean finished =
                client.awaitTermination(java.time.Duration.ofSeconds(5));
        if (!finished) {
            client.shutdownNow(); // Best effort.
        }
    } catch (InterruptedException interrupted) {
        client.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

This snippet **applies to JDK 21+ only**; attach `stopClient` to the lifecycle owner via a controlled wrapper/bean callback. Never invoke `stopClient` from individual requests. `shutdownNow()` is best-effort and does not guarantee instant cancellation of every operation.

### JDK Response Streams Are Per-Request Resources

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Read or discard body per contract.
}
~~~

When using `BodyHandlers.ofInputStream()`, if the body is neither read to EOF nor closed, JDK `HttpClient` may fail to release connections/resources, and shutdown awaiting completion may hang. `BodyHandlers.ofString()` and `ofByteArray()` consume the body to produce values, yet still require proper size bounds.

## 16. Custom Executors and Thread Resources

Beyond HTTP pools, an application may create a dedicated `ExecutorService` for JDK `HttpClient` or blocking tasks:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.net.http.HttpClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ExecutorBasedHttpClientConfiguration {

    @Bean(destroyMethod = "shutdown")
    ExecutorService httpClientExecutor() {
        return Executors.newFixedThreadPool(8);
    }

    @Bean
    HttpClient asyncJdkHttpClient(ExecutorService httpClientExecutor) {
        return HttpClient.newBuilder()
                .executor(httpClientExecutor)
                .build();
    }
}
~~~

This illustrative example requires proper shutdown sequencing: **the client must stop accepting operations and finish active tasks before the executor shuts down**. Stopping the executor early breaks in-flight operations. On JDK 21+, the owner can use a lifecycle component/wrapper to orchestrate shutting down the client first and then the executor. Avoid `Executors.newCachedThreadPool()` or creating schedulers per request.

In reactive apps, never perform blocking I/O on Reactor Netty event loops. For file I/O/JDBC/blocking work, use a bounded scheduler or dedicated executor with capped concurrency and cancellation rather than spawning unbounded threads.

## 17. Response Lifecycle: Connections Are Reused Only When Bodies Are Handled Properly

Even a healthy connection pool will exhaust if the application reads responses without consuming or releasing bodies.

~~~text
Request 1 -> acquire connection -> response headers
                                   |
                                   v
                           Body not consumed
                                   |
                                   v
                         Connection not released

Request 2 -> acquire connection -> ...
Request 3 -> acquire connection -> ...
...
Pool active == maxConnections
Pending acquire queue grows
Latency spikes, cascading timeouts
~~~

| Client API | Normal Body-Handling Pattern | Risk |
| --- | --- | --- |
| RestClient `retrieve().body(Class)` | Framework decodes and closes response | Unsuitable for huge streams if decoding into `byte[]`/`String` |
| RestClient `exchange(...)` | Caller handles raw response inside callback | Never pass stream out after callback closes response |
| WebClient `retrieve().bodyToMono(T)` | Pipeline consumes body on subscribe | Failing to subscribe/cancel or mismanaging streams |
| WebClient `exchangeToMono/Flux` | Handle response and body inside handler | Never retain `ClientResponse` past lifecycle |
| JDK `BodyHandlers.ofInputStream()` | Read to EOF or close `InputStream` | Leaving open leaks connections and stalls shutdown |
| Apache `executeOpen(...)` | Manual response ownership | Must close response; prefer response handlers when suitable |

### WebClient: Choose Explicit Body-Management APIs

~~~java
public Mono<String> fetchName(WebClient client) {
    return client.get()
            .uri("/v1/name")
            .retrieve()
            .bodyToMono(String.class);
}
~~~

When you need to inspect status before deciding how to decode:

~~~java
public Mono<String> fetchWithStatus(WebClient client) {
    return client.get()
            .uri("/v1/name")
            .exchangeToMono(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(String.class);
                }
                return response.releaseBody()
                        .then(Mono.error(new IllegalStateException(
                                "Partner HTTP " + response.statusCode())));
            });
}
~~~

These snippets illustrate method bodies and require `WebClient`/`Mono` imports inside a reactive pipeline. With `retrieve()`, HTTP error statuses default to `WebClientResponseException` unless customized. With `exchangeToMono`, the application chooses how to read the body while taking responsibility to consume or release it properly.

### Cancellation Is Also a Release Path

When downstream cancels:

- Cancel the subscription and avoid issuing unneeded requests.
- Never swallow `CancellationException` and issue fallback HTTP calls.
- Return/close the connection per transport semantics; HTTP/2 streams may reset.
- Release any manually handled `DataBuffer`s per API version and lifecycle.
- Close streams/files/channels and clean up temporary resources.

**Crucial distinction:** client facades are long-lived and reusable, whereas response body streams **must never** be shared across requests or retained indefinitely in caches/singletons.

## 18. Stateful Filters and Interceptors: Thread-Safe or Not?

A built client is shared; any filters or interceptors attached to it are shared too, so any internal state requires strict care.

Broken example:

~~~java
public final class UnsafeTokenFilter {
    private String lastToken;

    public ExchangeFilterFunction filter() {
        return (request, next) -> {
            // Shared mutable state: another user's token can overwrite this.
            lastToken = request.headers().getFirst("Authorization");
            return next.exchange(request);
        };
    }
}
~~~

This filter writes a request's credential into a shared field. Even if intended only for logging/debugging, it introduces leaks, data races, and lingering credentials in memory. Instead of shared fields, use local variables and a thread-safe token provider.

### Example WebClient Filter Without Request State in Fields

~~~java
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;

public static ExchangeFilterFunction correlationIdFilter() {
    return (request, next) -> {
        String existing =
                request.headers().getFirst("X-Correlation-ID");
        if (existing != null) {
            return next.exchange(request);
        }
        ClientRequest updated = ClientRequest.from(request)
                .header("X-Correlation-ID", "integration-default")
                .build();
        return next.exchange(updated);
    };
}
~~~

This simple filter illustrates immutable request copying; **never use a single fixed correlation ID for all requests in production**. Real systems read the current ID from context/request or mint a unique ID, avoiding collisions and sensitive-data leaks.

### Filter Ordering Matters

When registering multiple filters:

~~~text
Caller -> TraceFilter -> AuthFilter -> RetryFilter -> Transport
~~~

Tracing sees one logical request spanning multiple attempts, while the retry filter sees individual attempts. Swapping order alters tracing/metrics meaning or causes retries to replay requests before tokens refresh. Document ordering, test end-to-end, and never accumulate duplicate filters by reusing mutated builders.

## 19. RestClient Interceptors, Observations, and Builder Customization

Spring Boot supports `RestClientCustomizer` and `WebClientCustomizer` for application-wide customization of container-provided builders.

Example `RestClientCustomizer` **for Spring Boot 3.2–3.5**:

~~~java
import org.springframework.boot.web.client.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class GlobalRestClientConfiguration {

    @Bean
    RestClientCustomizer partnerUserAgentCustomizer() {
        return builder -> builder.defaultHeader(
                "User-Agent", "integration-service/1");
    }
}
~~~

**Version note:** Spring Boot 4 uses package `org.springframework.boot.restclient.RestClientCustomizer`, differing from `org.springframework.boot.web.client.RestClientCustomizer` in Boot 3.2–3.5. Match imports and dependencies to your release rather than mixing major versions. The same rule applies to other HTTP client customizer APIs.

### Use Global Customizers Only for Truly Global Attributes

Suitable:

- Shared `User-Agent`.
- `ObservationRegistry` or shared trace propagation.
- Approved codec/JSON settings.
- Organization-wide default connect/timeout baselines.

Unsuitable:

- A single partner's `Authorization`.
- One partner's client certificate/key.
- A specific base URL.
- Current caller's request ID or tenant ID.
- Write-endpoint-specific rate limits or retries.

A `RestClientCustomizer` applies across every builder and can leak credentials or sensitive filters into unrelated clients. Prefer the **narrowest possible scope**.

## 20. Mutating After Build: New Client Without Altering the Old Client

Spring Framework supports `WebClient.mutate()`:

~~~java
WebClient original = WebClient.builder()
        .baseUrl("https://catalog.example")
        .build();

WebClient specialized = original.mutate()
        .defaultHeader("X-Client-Variant", "reporting")
        .build();
~~~

`specialized` is a separate client; `original` remains unchanged. However, both clients may still share the same referenced connector, filters, resource factory, or pool. Deriving a client variant does not create an isolated transport.

`RestClient` also provides `mutate()` in supporting Spring Framework releases; verify your version's exact API first. To avoid relying on `mutate()`, build named clients from auto-configured prototype builders.

### Anti-Pattern: Mutating/Building a New Client Per Request

~~~java
public Mono<String> call(WebClient client, String token) {
    WebClient temporary = client.mutate()
            .defaultHeader("Authorization", "Bearer " + token)
            .build();
    return temporary.get()
            .uri("/v1/resource")
            .retrieve()
            .bodyToMono(String.class);
}
~~~

When only a per-request token is needed, set `headers(...)` on the request or use a filter reading Reactor Context. Never create wrapper clients per call or store user tokens as default headers on retained clients.

## 21. Shutdown: Stop Accepting New Work Before Closing Pools

A reliable application shutdown sequence:

~~~text
SIGTERM / Spring context closing
              |
              v
    Inbound traffic stop / readiness false
              |
              v
    Stop scheduling NEW outbound calls
              |
              v
    Drain/cancel in-flight work with deadline
              |
              v
    Close response bodies and client workers
              |
              v
    Dispose owned connection pools/executors
              |
              v
    Stop owned event loops / close context
~~~

In Kubernetes deployments, graceful termination must coordinate load balancer/ingress draining, Spring shutdown timeouts, and application-level deadlines. Never set the shutdown timeout shorter than needed to close and release connections, yet never let shutdown hang forever.

### SmartLifecycle, DisposableBean, @PreDestroy

Spring provides several lifecycle hooks:

| Mechanism | Appropriate When | Notes |
| --- | --- | --- |
| `@Bean(destroyMethod="close")` | Resource has a clear `close()` | Owner bean must be unique |
| `@Bean(destroyMethod="dispose")` | Reactor Netty provider uses `dispose()` | `dispose` does not necessarily block until complete |
| `@PreDestroy` | Simple custom cleanup | Never block event loop; keep wait bounded |
| `DisposableBean` | Custom destroy logic with internal ordering | Avoid duplicating cleanup with `destroyMethod` |
| `SmartLifecycle` | Need phased start/stop control | Stop by phase, test in-flight draining |
| `ReactorResourceFactory` | Ties Reactor Netty resources to context | Check global/custom config and Boot auto-config |

**Shutdown must be idempotent.** Resources may receive cleanup on context close or test failure; calling close/dispose a second time must not throw errors that mask root causes. Never assume all third-party APIs share identical idempotence—check version docs.

### Never Block Reactor Event Loops Waiting for Dispose

Calls like `disposeLater().block()` on a dedicated shutdown thread can make sense when bounded waiting is required. However, calling `block()` from a non-blocking Reactor Netty thread causes errors or deadlocks. Perform any shutdown waits inside Spring-managed lifecycle callbacks on an appropriate thread.

## 22. Resource Ownership with Multiple ApplicationContexts

In integration tests or embedded runtimes, multiple contexts can coexist in one JVM:

~~~text
JVM process
   |
   +--> Spring Context A -- WebClient A --+
   |                                      |
   +--> Spring Context B -- WebClient B --+--> Reactor global resources
   |                                      |
   +--> Spring Context C -- WebClient C --+
~~~

If Context A calls `HttpResources.disposeLoopsAndConnections()` upon closing, it strips B and C of resources while they are still running. Hence the need to distinguish **process-owned global resources** from **context-owned custom resources**.

Mitigations:

- Let the framework/Boot manage global resources when appropriate.
- If multiple contexts need independence, create a `ReactorResourceFactory` with `useGlobalResources=false` and give each context its own resources per Spring docs.
- Verify connectors actually use the resource factory owned by that context.
- Test that closing one context does not break another context's clients.
- Avoid arbitrary static singletons holding pools outside Spring context lifecycles without clear process-level ownership.

### Custom Resource Factory Isolated from Global Resources

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.ReactorResourceFactory;

@Bean
ReactorResourceFactory isolatedReactorResources() {
    ReactorResourceFactory factory = new ReactorResourceFactory();
    factory.setUseGlobalResources(false);
    return factory;
}
~~~

This shows only how to **create the resource factory**; true isolation requires wiring `ReactorClientHttpConnector(resourceFactory, mapper)` onto the isolated client without conflicting with Boot's global factory. Make sure any `HttpClient` mapper does not accidentally fall back to a global provider.

## 23. Configuration Refresh, TLS Certificate Rotation, and Pools

When base URLs, CA/truststores, client certificates, or proxies change, merely updating properties in the Spring `Environment` **does not guarantee** existing connections immediately pick up the new configuration.

### Layers That Can Retain Stale Settings

- Already-built singleton clients.
- `RestClient` request factories or `WebClient` connectors.
- Apache/Netty connection pools.
- `SSLContext`, key managers, and cached TLS sessions.
- Proxy routes and DNS caches.
- Token providers holding cached secrets.

For example, rotating a client certificate while reusing an existing TCP/TLS session can send requests without re-handshaking. For rotation to take effect, plan creating a new TLS context, swapping client/transport instances, and draining old connections per policy.

### Recommended Rotation Procedure

1. Stage trust overlap/new certificates in coordination with upstream.
2. Create or update TLS material via framework-supported mechanisms.
3. If the connector does not support in-place reload, build new client/transport resources.
4. Shift new requests to the new client safely within bounds.
5. Let old requests finish or cancel at deadline.
6. Dispose **only** the component-owned old pool.
7. Monitor handshake failures, error rates, and pool metrics during cutover.

You never need to create a client **per request** just to "pick up" new certificates. Use an explicit resource-lifecycle rotation workflow.

## 24. Never Let Resources Outlive or Die Before Their Consumers

Two symmetric bugs:

**Resource dies too early:** closing a `ConnectionProvider` inside one adapter while another `WebClient` still uses it. Subsequent requests fail acquiring connections even though the client bean exists.

**Resource lives too long:** creating a provider/executor in a constructor without registering a destroy callback. After test contexts close, sockets/threads linger until the test suite runs out of file descriptors or the JVM refuses to exit.

~~~text
Too early:
WebClient A ------+
                  +--> Shared pool -- closed by A while B is alive
WebClient B ------+                           X

Too late:
Spring context CLOSED
       |
       +--> Unmanaged pool still alive
       +--> Unmanaged executor still alive
       +--> Idle sockets still open
~~~

**Ownership check:** for every resource, answer: Who creates it? Who uses it? Who calls close/dispose? When? If closing fails, who logs it? Can it be recreated? If any answer is unclear, lifecycle ownership is incomplete.

## 25. Do Not Confuse Lazy Initialization, Lazy HTTP Execution, and Subscription

There are multiple kinds of "lazy":

- **Spring lazy beans:** client bean is not instantiated until resolved.
- **JDK `HttpClient.sendAsync`:** starts an async HTTP operation when invoked.
- **WebClient `Mono`/`Flux`:** describes a task, typically executing HTTP only when subscribed.
- **Lazy connection pools:** connectors/pools may not open sockets until the first request.

~~~text
Spring @Bean created
        |
        v
WebClient built
        |
        v
Mono<?> request description
        |
      subscribe()
        |
        v
Transport acquires connection
        |
        v
HTTP request sent
~~~

**Constructing a `WebClient` bean does not prove the endpoint is healthy.** If readiness checks or eager warming are needed, run dedicated bounded-timeout health checks rather than blocking constructors or bean creation indefinitely. Never issue HTTP calls inside singleton constructors, which can stall entire Spring context startups if an upstream hangs.

### Never Subscribe Inside an Adapter Just to Trigger a Request

~~~java
// Anti-pattern: spawns background work detached from caller cancellation.
public void start(WebClient client) {
    client.get().uri("/v1/status")
            .retrieve().bodyToMono(String.class)
            .subscribe();
}
~~~

If a task genuinely belongs in the background (like cache refresh), it needs its own owner, scheduler, metrics, retry/deadline, cancellation, and shutdown lifecycle. For normal request-response flows, return `Mono` to the caller so the caller controls subscription and lifecycle.

## 26. Backpressure, Streaming, and Body Buffer Limits

When receiving large files or long streams:

- Avoid `bodyToMono(byte[].class)` if payload size is unbounded.
- Use `DataBuffer` streaming when needed, releasing exactly once.
- Set appropriate codec buffer limits rather than raising `maxInMemorySize` sky-high to mask missing streaming.
- Never call `collectList()` on an unbounded `Flux`.
- For long SSE/streams, handle cancellation on client disconnects.
- Distinguish idle timeouts, response timeouts, and overall stream deadlines.

A single singleton `WebClient` bean can serve many concurrent streams; memory pressure depends on active stream counts and buffering strategy. Even a large pool will OOM if slow consumers lack backpressure or concurrency bounds.

### HTTP/2 Multiplexing Changes How "Connections" Are Counted

HTTP/2 allows multiple streams over a single connection. When sizing pools and reading metrics, connection count no longer directly equals concurrent requests. Libraries have specific HTTP/2 allocation strategies; monitor active streams, pending acquisitions, and server-advertised limits rather than `maxConnections` alone.

## 27. Metrics and Signs of Resource Leaks

Signals worth watching:

| Metric / Symptom | Likely Cause |
| --- | --- |
| Active connections climb steadily | Response bodies unreleased, overly slow requests, hung upstreams |
| Pending acquires climb | Pool too small, bodies pinning connections, slow upstreams |
| Pool acquire timeouts | Pool exhaustion or concurrency exceeding budget |
| Idle connections never shrink | Misconfigured `maxIdle`/eviction |
| Thread count grows per request | New executor/event loop created per request |
| Open file descriptors grow | Unclosed sockets/streams/files or undisposed pools |
| Context tests slow down progressively | Pools/executors from prior contexts still alive |
| 5xx/timeouts spike after TLS rotation | Old TLS sockets/clients/pools not refreshed |
| High CPU during low traffic | Orphaned schedulers/eviction tasks/event loops alive |
| Partner rate limits hit simultaneously | Multiple clients/pools lacking a shared bulkhead |

Reactor Netty exposes `reactor.netty.connection.provider.*` metrics when Micrometer integration is enabled—track active, idle, total, pending, and pending acquire time. Apache HttpClient exposes stats via its connection manager. JDK `HttpClient`'s public API does not expose an identical pool metric suite; rely on JFR/OS metrics and app-level telemetry as supported by the runtime.

### Metric Tags Must Keep Low Cardinality

Use `dependency`, `endpointTemplate`, `clientName`, `statusClass`, and `errorCategory`; avoid attaching `userId`, SKU, full URLs with queries, tokens, or unapproved tenant IDs. Resource-leak debugging must never leak secrets.

## 28. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating new `WebClient`/`RestClient` + pool per request | Excess threads/sockets, lost connection reuse | One client bean per dependency with owned pool |
| Injecting prototype builder into singleton and mutating repeatedly | Cross-contaminated config, race conditions | `clone()` or `ObjectProvider`, build once |
| Sharing mutable default token across clients A and B | Cross-tenant/dependency credential leak | Per-request headers / scoped token providers |
| Assuming every client bean has its own pool | Misjudged load capacity | Check actual connector/provider/manager |
| Disposing global `HttpResources` from one adapter | Breaks other live clients | Let context/process owner manage lifecycle |
| Custom provider lacking destroy callback | Leaks pools and sockets after shutdown | `@Bean destroyMethod` or lifecycle owner |
| Closing Apache manager while clients still use it | Breaks subsequent requests | Explicit owner for shared manager, ordered close |
| Using JDK 21 `close` API on Java 17 | Compilation failure | Match lifecycle APIs to JDK version |
| Failing to close `InputStream`/JDK bodies | Stuck connections and hung shutdown | try-with-resources / consume bodies |
| Failing to release manually handled `DataBuffer`s | Direct/pooled memory leaks | Use `DataBufferUtils` and test cancellation |
| Creating executors in constructors unregistered with Spring | JVM hangs on threads after context close | Executor bean with proper shutdown |
| Setting only connect timeout | Response bodies can hang forever | Response + total deadline + cancellation |
| Enabling retries at multiple layers without total budget | Request amplification | Single end-to-end retry budget |
| Disabling TLS validation to "fix" errors | MITM exposure | Proper CA/SAN/mTLS configuration |
| Refreshing properties without swapping clients/pools | Old TLS/proxy/URL stays active | Rotation workflow with draining |
| Using `@RequestScope` for outbound pools | Allocates resources per inbound request | Singleton resource owners |
| Skipping close checks in tests | Hidden leaks across test contexts | Lifecycle tests and metrics |

## 29. Testing Builder Isolation and Lifecycles

Good tests prove **Client A's configuration never affects Client B** while verifying resource ownership and cleanup.

### Unit Testing `WebClient.Builder.clone()` Base URL Isolation

This test uses a fake `ExchangeFunction` and performs no network I/O:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.URI;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

class WebClientBuilderIsolationTest {
    @Test
    void clientsBuiltFromClonesKeepDifferentBaseUrls() {
        List<URI> visited = new CopyOnWriteArrayList<>();
        ExchangeFunction fake = request -> {
            visited.add(request.url());
            return Mono.just(ClientResponse.create(HttpStatus.OK)
                    .body("ok")
                    .build());
        };

        WebClient.Builder template =
                WebClient.builder().exchangeFunction(fake);

        WebClient catalog = template.clone()
                .baseUrl("https://catalog.example")
                .build();

        WebClient pricing = template.clone()
                .baseUrl("https://pricing.example")
                .build();

        assertEquals("ok", catalog.get().uri("/v1/items")
                .retrieve().bodyToMono(String.class).block());
        assertEquals("ok", pricing.get().uri("/v1/prices")
                .retrieve().bodyToMono(String.class).block());

        assertEquals(
                URI.create("https://catalog.example/v1/items"),
                visited.get(0));
        assertEquals(
                URI.create("https://pricing.example/v1/prices"),
                visited.get(1));
    }
}
~~~

Here `block()` runs strictly in a **unit test** on a normal test thread—never a recommendation to block on reactive production event loops. This test verifies base URL isolation, not TLS/pool lifecycles or real-world concurrency.

### Suggested Integration Test Matrix

| Scenario | Simulation | Expectation |
| --- | --- | --- |
| RestClient prototype builder | Create two named client beans | Isolated base URLs/headers |
| Shared mutable builder | Intentionally build A/B from mutated builder | Test catches B corrupting expected behavior |
| WebClient filter isolation | Fake `ExchangeFunction` captures headers | No other tenant's `Authorization` |
| Concurrent requests | Interleaved A/B calls | No config races or context leaks |
| Connection reuse | Mock server keeps keep-alive | No unnecessary new TCP sockets |
| Pool saturation | Small `maxConnections`, slow responses | Pending acquire limits/timeouts enforced |
| Body leak | Deliberately skip consuming body in fault test | Active/pending metrics reflect leak; verifies cleanup behavior |
| Cancellation | Cancel `Mono` mid-stream | `DataBuffer`/connections released |
| Context close | Close `ApplicationContext` | Custom pools/executors cease running |
| Two contexts | Close Context A while Context B runs | Context B keeps working with independent resources |
| TLS rotation | Swap CA/client certificates | New connections use new TLS context |
| Apache shared manager | Two clients sharing manager, close one | Manager survives until owner closes |
| JDK 21 shutdown | In-flight request + body stream | Terminates within policy deadline |
| Retry/fallback | 503 then retry/fallback | Circuit breaker does not count fake successes |

### Do Not Rely Only on Mocks for Lifecycle Tests

Fake `ExchangeFunction` verifies URLs/filters/mapping well, yet opens no sockets, builds no pools, and cannot detect real connection leaks. Use a mock HTTP server or local TLS server and measure real resources in integration tests. With Reactor Netty, read `ConnectionProvider` metrics; with JDK/Apache, verify request completion, stream closure, and manager release via their APIs.

## 30. Pre-Production Checklist

- [ ] Named clients defined per upstream dependency.
- [ ] Client facades are reusable beans; never created per request.
- [ ] Stateful builders used only during configuration; prototype, `clone()`, or `ObjectProvider` applied properly.
- [ ] Never mutate a shared builder across threads; never put tokens/tenants into shared `defaultHeader`.
- [ ] Distinguished singleton facade beans from potentially shared pools/event loops.
- [ ] Every pool/connection manager/executor has a single clear owner and cleanup callback.
- [ ] Global Reactor Netty resources are never disposed by individual adapters.
- [ ] Custom providers cap `maxConnections`, `pendingAcquireMaxCount`, and acquire timeouts.
- [ ] Shared Apache managers set `setConnectionManagerShared` and close per ownership.
- [ ] JDK clients match shutdown APIs to the actual JDK version.
- [ ] Response `InputStream`/`DataBuffer` consumed/closed/released on success, error, and cancel.
- [ ] Connect, response, pool acquire, and overall deadlines align consistently.
- [ ] Retries/circuit breakers/fallbacks have budgets and cannot amplify attempts unchecked.
- [ ] TLS/SSL bundles, proxies, credentials, and base URLs match each dependency's trust domain.
- [ ] `ApplicationContext` shutdown drains with bounded waits and stops resources in order.
- [ ] Certificate/proxy/URL rotations include transport replacement/disposal plans.
- [ ] Observing active/idle/pending connections, open sockets, thread counts, and latency.
- [ ] Tests cover concurrency, tenant isolation, body cleanup, context close, and resource leaks.

## 31. Hands-On Exercise

**Scenario:** A Spring Boot app calls three services:

- **Catalog API:** 200 req/s, small responses, public read-only, requires connection reuse.
- **Payment API:** 20 req/s, dedicated mTLS client certificate, strict timeouts, cautious retries.
- **Recommendation API:** 100 req/s, reactive `WebClient`, supports fallbacks when upstream is unavailable.

Currently the team injects a singleton `WebClient.Builder` into a `@Service`, and every request calls `baseUrl(...)`, `defaultHeader("Authorization", ...)`, `filter(...)`, then `build()`, while creating a fresh `ConnectionProvider.builder("pool").build()` on every call. After a few hours, threads and open sockets skyrocket, and some Payment requests carry Catalog's token.

**Tasks:**

1. Diagnose at least three technical root causes of the incident.
2. Design bean/transport/pool ownership for each dependency.
3. Identify what belongs in a global customizer vs. per-partner configuration.
4. Design auth propagation and TLS isolation to prevent credential mixing.
5. Propose initial pool/pending queue bounds and metrics used to tune after load tests.
6. Write a context shutdown and client-certificate rotation policy.
7. Propose at least five automated tests to prevent regressions.

**Guided Solution:**

- Root causes: mutating a shared builder across requests, accumulating/overwriting default tokens, creating unowned per-request pools with no lifecycle cleanup.
- Build three named client beans from prototype builders at startup. Reuse `WebClient`/`RestClient` facades; give Payment a dedicated TLS bundle and scoped token provider; ensure Catalog never receives Payment credentials.
- Catalog and Recommendation can share Spring-managed event loops; give Payment a dedicated bounded pool tuned under realistic load tests.
- Pass correlation IDs and user/tenant tokens per request or via Reactor Context, never in mutable builder/filter fields.
- Pool limits have no universal constant; pick initial bounds from request concurrency, upstream capacity, and latency, then refine via active/idle/pending/acquire-timeout metrics.
- On shutdown, stop new work, drain/cancel, close response bodies, and dispose owned pools without shutting down global resources inside an adapter.
- Tests: base URL isolation, concurrent token isolation, pool saturation, body cancellation, context close, and TLS rotation.

## 32. Self-Check Questions

1. Are singleton beans and connection pools the same thing?
2. Why can injecting a prototype `WebClient.Builder` into a singleton field still cause races?
3. What is the difference between cloning a builder and calling `ObjectProvider.getObject()`?
4. Why are built `RestClient`/`WebClient` instances normally reused?
5. Why shouldn't a caller's bearer token be placed in a shared builder's `defaultHeader`?
6. When does `WebClient.create()` miss Spring Boot configuration?
7. Does disposing a custom `ConnectionProvider` also shut down global event loops?
8. Who should call `dispose` when multiple `WebClient`s borrow one pool?
9. How does Apache `setConnectionManagerShared(true)` change ownership?
10. Does Java 17 have the same `HttpClient.close()`/`shutdown()` APIs as Java 21?
11. Why does `BodyHandlers.ofInputStream()` require closing/consuming the body?
12. Can a 200 response still cause pool exhaustion?
13. Why is a filter holding a mutable token field unsafe?
14. When Spring Context A closes, what happens if it disposes global Reactor resources shared with B?
15. Why doesn't updating an SSL bundle automatically swap certificates on already-open connections?
16. When is `SmartLifecycle` needed instead of a simple `destroyMethod`?
17. Why can't a unit test with a fake `ExchangeFunction` detect socket leaks?
18. Which metrics help diagnose pool exhaustion?
19. Why shouldn't a request-response adapter call `subscribe()` internally just to trigger an HTTP call?
20. Why does HTTP/2 prevent connection counts from directly reflecting concurrency?

**Suggested Answers:** (1) No; bean scope governs facade instances, pooling belongs to transport. (2) Prototypes resolve once when injected into a singleton; the field holds one shared mutated builder. (3) `clone()` branches from the current template; `ObjectProvider` asks the container for a new prototype builder. (4) To keep config stable and reuse connectors/pools/TLS sessions. (5) Risks cross-tenant token leaks and races. (6) Bypasses Boot's auto-configured builder and customizers. (7) No; pools and event loops have separate owners. (8) The resource owner (typically the Spring context), not individual consumers. (9) The client does not own/close the shared manager; the caller/owner manages it. (10) No; those lifecycle APIs were introduced in JDK 21. (11) Releases connections and prevents hung shutdowns. (12) Yes, if the body is never consumed/released. (13) Interleaved requests overwrite each other's data. (14) Can break Context B while B is still running. (15) Existing TLS sessions/sockets stay alive and require planned refresh/draining. (16) When phased stopping or ordered drain/cancellation is required. (17) It uses no real sockets or pools. (18) Active, idle, total, pending, pending acquisition time, threads/open file descriptors. (19) Loses caller ownership, cancellation, and error handling. (20) HTTP/2 multiplexes many streams onto one connection.

## References

- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): prototype builders, stateful customizations, `RestClient`/`WebClient`, and SSL.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html): immutable `WebClient`, `mutate`, connectors, and Reactor resources.
- [Spring Framework — WebClient Filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): `ExchangeFilterFunction`, filter ordering, and resource lifecycles.
- [Spring Framework — WebClient Exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `retrieve()`, `exchangeToMono()`, and response bodies.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): `ConnectionProvider`, pooling metrics, `dispose`, and timeouts.
- [Reactor Netty — ConnectionProvider API](https://projectreactor.io/docs/netty/release/api/reactor/netty/resources/ConnectionProvider.html): `dispose()`, `disposeLater()`, and pool ownership.
- [Apache HttpClient 5 — HttpClientBuilder](https://hc.apache.org/components/httpcomponents-client-5.5.x/5.5.2/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html): shared connection manager ownership.
- [Oracle JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connection reuse, `close()`, `shutdown()`, and body stream warnings.
- [Spring Framework — Bean Scopes](https://docs.spring.io/spring-framework/reference/core/beans/factory-scopes.html): singleton/prototype lifecycles and injection semantics.

**Key Takeaway:** Builders are **stateful configuration-time objects**, built clients are **reusable facades**, and pools, executors, event loops, and response bodies are **resources requiring explicit ownership and lifecycles**. Sharing at the right level cuts TCP/TLS handshakes and resource pressure; sharing mutable builders/credentials or mis-closing pools propagates failures across dependencies. Every path—success, error, cancellation, context shutdown, and certificate rotation—must be designed and tested.
