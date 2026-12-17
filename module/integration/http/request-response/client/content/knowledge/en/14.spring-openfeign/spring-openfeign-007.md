# Connect Timeout, Read Timeout, and Underlying Transport

In **Spring Cloud OpenFeign**, a call like `inventoryClient.getStock("SKU-42")` looks like an ordinary Java method, yet underneath it passes through request encoding, routing, a specific **HTTP transport**, TCP/TLS connections, and response reading. Setting `connectTimeout` and `readTimeout` without understanding the active transport can still leave requests stalled in a connection pool, trigger retry storms, or exhaust threads when a downstream slows down.

This lesson belongs to the **Spring Cloud OpenFeign** chapter of module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Within the scope of designing reliable HTTP clients—URIs, headers, methods, responses, authentication, timeouts, retries, connection management, observability, and abnormal network testing—the objective is to **distinguish connect timeout, read timeout, and underlying transport settings**, then turn them into measurable, verifiable operational policies.

> **Three key points:** `connectTimeout` bounds part of connection establishment; `readTimeout` bounds waiting for data/responses per HTTP engine semantics; **neither guarantees the total duration of the whole operation, retries, or time spent waiting for a connection from the pool**.

Examples use modern Spring Cloud OpenFeign (4.x/5.x branches; compatible Java and Spring Boot per release train). APIs and properties can vary across versions; lock the right release train and consult the documentation for your deployed version.

## 1. Scenario: Calling an Inventory API During Upstream Slowdowns

An order service calls the Inventory API:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
X-Correlation-ID: trace-order-682
~~~

The server might:

- Return HTTP 200 with JSON in 80 ms.
- Refuse the connection immediately when no listener exists on the host/port.
- Complete the TCP handshake and stay silent without sending a response.
- Send response headers and then **stall** before sending the body.
- Return HTTP 503/429, or close the socket mid-body.
- Commit a stock-reservation POST while the response is lost in transit.

These failures happen in **different phases**; relying on one timeout for every phase leads to wrong diagnoses and broken mitigations.

### A Declarative Client Does Not Make Networking "Automatic"

~~~java
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "https://inventory.example")
public interface InventoryClient {

    @GetMapping("/api/stocks")
    StockDto getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
~~~

`StockDto` is an application DTO, for example:

~~~java
public record StockDto(String sku, int available) {}
~~~

In real applications, never hardcode example endpoints: source URLs from trusted configuration, or use service discovery/load balancing when required by contract. The domain `inventory.example` is illustrative. Callers may pass `"Bearer " + token`, sourcing tokens scoped per request rather than keeping a mutable `"current token"` in a singleton.

Spring Cloud generates an implementation of the interface, using `SpringMvcContract` for Spring MVC annotations, encoders/decoders for payloads, and `feign.Client` for HTTP execution. The interface above is **blocking**: the thread calling `getStock(...)` waits until a DTO or exception returns; it does not become non-blocking merely by using a modern HTTP engine.

## 2. Which Layers Does a Feign Call Traverse?

~~~mermaid
flowchart TD
    A["Business caller: InventoryClient.getStock()"] --> B["Feign proxy / method handler"]
    B --> C["RequestTemplate + RequestInterceptor + Encoder"]
    C --> D["Feign Request.Options: connect/read timeout"]
    D --> E{"Using Spring Cloud LoadBalancer?"}
    E -->|Yes| F["FeignBlockingLoadBalancerClient"]
    E -->|No| G["Feign Client / underlying transport"]
    F --> G
    G --> H["Route + connection pool / DNS / TCP / TLS"]
    H --> I["Send HTTP request, await response"]
    I --> J["Status / headers / body"]
    J --> K["ErrorDecoder or Decoder"]
    K --> L["DTO or FeignException/RetryableException"]
~~~

This diagram is conceptual: the exact ordering of wrappers, decoders, and retries can differ by version configuration. What matters is the presence of **distinct orchestration layers**:

| Layer | Responsibility | Example Failure |
| --- | --- | --- |
| Feign proxy and contract | Converts method/annotations to HTTP request | Wrong URI, method, parameter, or header |
| `Request.Options` | Passes connect/read timeouts down to `feign.Client` | Per-client timeout not applied |
| Load balancer (if present) | Chooses service instance/route | No instances available, retry/switch instance |
| HTTP transport | DNS, proxy, TCP/TLS, pool, I/O read/write | Cannot lease socket, timeout, TLS failure |
| Decoder / ErrorDecoder | Maps response to DTO or exception | Malformed `2xx` JSON, misclassified `4xx`/`5xx` |
| Gateway/resilience | Total deadline, idempotency, retries, admission control | Retrying POST duplicates charge or exceeds SLA |

**Remember:** `@FeignClient` is not the "HTTP transport." It is a declarative interface; the underlying transport may be Feign's default JDK networking, Apache HttpClient 5, the JDK HTTP/2 client, or whichever transport matches your Spring Cloud version.

## 3. What Is connectTimeout?

`connectTimeout` primarily bounds the time to **establish a new connection** to the peer according to the transport's semantics. Over plain TCP, that is opening the socket / completing the TCP handshake; with proxies or TLS, the full connection sequence can include additional phases managed separately by the transport.

~~~mermaid
sequenceDiagram
    participant F as Feign caller
    participant T as HTTP transport
    participant S as Inventory API
    F->>T: execute(Request, Options)
    Note over T: May resolve DNS, select route, wait on pool before connect
    T->>S: TCP SYN / establish new connection
    alt Connected within limit
        S-->>T: TCP established
        T->>S: TLS handshake and HTTP request if HTTPS
    else TCP fails to establish before timeout
        T-->>F: Connect timeout error (may be wrapped)
    end
~~~

**Never interpret `connectTimeout` as "maximum time for the server to process HTTP."** Once TCP/TLS succeeds, the server may still take 5 seconds querying a database or trickling the body. That falls under `readTimeout`/response timeout and the business deadline.

### 3.1. Exceptions and Caveats to Understand

- **Connection refused:** the target address/port actively rejects the connection; this can fail very fast, **before** `connectTimeout` expires.
- **Slow DNS lookup:** depending on the engine, DNS resolution may not sit cleanly inside the `connectTimeout` budget. With multiple IP addresses, connection attempts across addresses also affect elapsed time.
- **Reusing a pooled connection:** if a healthy pooled connection exists, no new TCP connection is opened; `connectTimeout` may not apply to that request at all.
- **Waiting on an exhausted connection pool:** requests can stall waiting for a **connection lease** before connecting begins. In HC5, that is governed by a separate timeout.
- **TLS handshake:** occurs after or alongside TCP establishment; handshake duration must be controlled per transport version and configuration. Do not assume TCP connect timeout covers every detail of TLS negotiation.
- **Proxies:** the TCP connection may open to the proxy first, followed by tunnel/negotiation; each phase may have distinct timeouts.

When the target service is running yet **never sends an HTTP response**, raising `connectTimeout` will not help: TCP has already succeeded, and the bottleneck is post-connect.

## 4. What Is readTimeout?

`readTimeout` governs **waiting to receive HTTP data** per the contract of `feign.Client` and the chosen engine. Typically it bounds waiting on a read operation or I/O phase for response data, **not** the total wall-clock time of the entire response, and exact enforcement varies by transport.

Example:

~~~text
0 ms       TCP/TLS connected
100 ms     Client finishes sending GET
2100 ms    Server still has not sent the first byte
            -> If readTimeout ~1500 ms: may trigger timeout.
~~~

With chunked streaming bodies:

~~~text
0s         HTTP response headers
0.5s       Body chunk 1
1.0s       Body chunk 2
1.5s       Body chunk 3
2.0s       Body chunk 4
...
~~~

If each gap between incoming chunks is shorter than the socket read timeout, total download duration can run **far longer** than `readTimeout`. Never enforce an SLA like "total request at most 2 seconds" using only `readTimeout=2000`; use a total deadline and body/stream size/time limits.

### 4.1. What Is Not Guaranteed?

| False Assumption | Why It Is Wrong |
| --- | --- |
| "`readTimeout` covers total time from GET to DTO" | May exclude pool wait, connect, decoding, retries, and other pauses |
| "`readTimeout` of 2s caps large responses at 2s" | If enforced per I/O read gap, steady trickle bodies can run longer |
| "Timeout after POST proves server did not commit" | Server may have committed before the response was lost/delayed |
| "Feign always throws the same exception across engines" | Engines, wrappers, and Feign versions wrap `IOException` differently |
| "`readTimeout` covers all TLS/proxy timeouts" | Handshake, proxy, and pool timeouts may be independent |

## 5. Do Not Confuse Feign Timeouts with Transport Timeouts

A call can pass through these phases:

~~~text
Receive order request
    |
    +-- Wait for InventoryGateway quota
    +-- Feign picks instance via LoadBalancer (if enabled)
    +-- Wait for HC5 connection pool to lease connection
    +-- DNS, TCP connect
    +-- TLS / proxy tunnel
    +-- Write headers and request body
    +-- Await response status/headers
    +-- Read response body (potentially multiple reads)
    +-- Decoder maps JSON to StockDto
    +-- Retry / backoff if policy permits
    |
Return result or error
~~~

| Timeout/Limit | Where Configured? | Which Phase Does It Protect? |
| --- | --- | --- |
| `connectTimeout` | Feign named-client `Request.Options` | Establishing a new connection, transport-dependent |
| `readTimeout` | Feign named-client `Request.Options` | Waiting for data/response per engine semantics |
| `connection-request-timeout` | Apache HC5 pool config | Waiting for an available connection from the pool |
| `socket-timeout` | Apache HC5 transport config | Socket I/O wait where applicable |
| TLS handshake timeout | Corresponding TLS/connection manager config | TLS negotiation phase |
| Total deadline | Gateway/resilience layer | From quota wait through all attempts/parsing/retries |
| Max body size / concurrency | Gateway, decoder, proxy | Memory and concurrent load, not elapsed time |

Important distinction: **Feign `readTimeout` and Apache HC5 `socket-timeout` are neither always independent nor always additive**. Feign passes `Request.Options` to `Client`; the transport adapter maps them into request/connection settings, while HC5 properties configure additional socket/pool controls. Verify exact precedence and semantics on your Feign/HC5 version via integration tests.

### 5.1. Budget Calculation Example

Suppose the Order API SLA is 2.5 seconds:

| Phase | Elapsed Time |
| --- | ---: |
| Bulkhead wait | 150 ms |
| Pool wait | 350 ms |
| Connect + TLS | 250 ms |
| Server processing + response | 1,400 ms |
| Decode/validate | 100 ms |
| **Total** | **2,250 ms** |

If the API fails after 2.25 seconds, another retry with a 1-second connect timeout and 2-second read timeout will easily blow past the 2.5-second SLA. The **total deadline** must check remaining budget; per-transport limits are only secondary guardrails.

## 6. Configuring Timeouts per Named Feign Client

Spring Cloud OpenFeign supports setting `connectTimeout` and `readTimeout` via Spring configuration for the **`default`** client or **named clients**. In the YAML below, both values are in **milliseconds**:

~~~yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          default:
            connectTimeout: 1500
            readTimeout: 4000
          inventoryClient:
            connectTimeout: 800
            readTimeout: 2000
            loggerLevel: basic
          paymentClient:
            connectTimeout: 1000
            readTimeout: 3000
~~~

Explanation:

- `default` applies to named clients lacking dedicated overrides.
- `inventoryClient` uses 800/2000 ms because the inventory service has a tighter SLA.
- `paymentClient` uses 1000/3000 ms, though it still requires idempotency, retry policy, and deadlines fitting its financial nature.
- Key names must match the actual `@FeignClient` **`name`/`contextId`**. Never guess keys from Java class names without checking.
- `loggerLevel: basic` controls Feign logger detail; actual output also depends on application logger levels. Never enable `full` on traffic carrying tokens or sensitive bodies.

Example interface:

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "${integrations.inventory.base-url}")
public interface InventoryClient {

    @GetMapping("/api/stocks")
    StockDto getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
~~~

Here `${integrations.inventory.base-url}` is resolved by Spring from environment configuration; store it in real environment config files and allow only approved destination hosts. When only `name = "inventory"` is declared without `contextId`, client config keys off `inventory`; when `contextId = "inventoryClient"` is specified as above, we intentionally bind dedicated policies under that key and verify it in tests.

Boot class example:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = InventoryClient.class)
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~
Wait: the VI file uses `~~~java` and `~~~` at lines 263 and 275! Let's make sure we keep exact `~~~` fences with zero stray ` ``` `.

Let's check lines 263-275 in VI:
`~~~java` ... `~~~`. Good! Let's continue translating cleanly.

`spring-cloud-starter-openfeign` is the standard starter; its exact version must follow the **Spring Cloud release train compatible with Spring Boot**. Never mix Spring Cloud OpenFeign 4.x with an incompatible Spring Boot version or override individual library versions arbitrarily when a BOM is active.

### 6.1. Why Might Two Clients to the Same Upstream Need Different Timeouts?

A system might have a fast-path GET stock check and a reservation POST with a different SLA, even against the same hostname:

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryReadClient",
        url = "${integrations.inventory.base-url}")
interface InventoryReadClient {
    @GetMapping("/api/stocks")
    StockDto get(@RequestParam("sku") String sku);
}

@FeignClient(
        name = "inventory",
        contextId = "inventoryWriteClient",
        url = "${integrations.inventory.base-url}")
interface InventoryWriteClient {
    @PostMapping("/api/reservations")
    ReservationResponse reserve(@RequestBody ReservationRequest body);
}
~~~

In this example, `ReservationResponse` and `ReservationRequest` are application-defined DTOs; add Spring MVC imports and declare properties accordingly. Distinct `contextId` values avoid bean configuration collisions under the same `name`. Transport-level pool/TLS settings may still be shared, while **business timeout/retry budgets** stay separate.

## 7. Configuring with Request.Options in Java

Feign core provides `feign.Request.Options` with connect timeout, read timeout, and redirect handling. When programmatic policy configuration is needed, Spring Cloud OpenFeign can consume a `Request.Options` bean from the `@FeignClient`'s dedicated configuration:

~~~java
import java.util.concurrent.TimeUnit;
import feign.Request;
import org.springframework.context.annotation.Bean;

// Place in a package excluded from automatic ComponentScan,
// referenced solely via @FeignClient(configuration = ...).
public class InventoryFeignOptions {

    @Bean
    Request.Options inventoryRequestOptions() {
        return new Request.Options(
                800, TimeUnit.MILLISECONDS,
                2_000, TimeUnit.MILLISECONDS,
                false); // Do not follow redirects automatically.
    }
}
~~~

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "${integrations.inventory.base-url}",
        configuration = InventoryFeignOptions.class)
public interface InventoryClient {
    @GetMapping("/api/stocks")
    StockDto getStock(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
~~~

**Never configure both properties and a bean assuming the bean will win.** Under Spring Cloud OpenFeign, `spring.cloud.openfeign.client.default-to-properties` defaults to `true`: properties take precedence over Java client configuration beans for corresponding settings. Setting `spring.cloud.openfeign.client.default-to-properties: false` can invert precedence, though changing it globally requires careful review.

A client configuration class annotated with `@Configuration` that falls inside the parent application context's component scan can accidentally **become shared defaults for other Feign clients**. Isolate packages or exclude from component scanning to keep `Request.Options`/retryer/decoder scoped to the intended client.

In Spring Boot, the most auditable setup is typically:

1. Configure timeouts in `application.yml` with explicit keys per named client.
2. Put shared transport settings under `spring.cloud.openfeign.httpclient.*`.
3. Write Java configuration only when properties cannot express a requirement.
4. Run integration tests confirming the expected transport and timeouts actually execute.

### 7.1. Redirects Are Part of Connection Policy

The final argument of `Request.Options` toggles following redirects depending on the transport. Some HTTP clients follow redirects by default, but with Bearer tokens and internal APIs you should enforce an explicit policy:

- Permit only `https` and approved hosts/ports.
- Never forward `Authorization`, cookies, or sensitive headers to untrusted hosts.
- Test redirects on methods with bodies, as method rewriting and body replay vary.
- Redirect hops consume timeout and attempt budget; the total deadline must include them.

Never assume `readTimeout` or `connectTimeout` prevents infinite or unsafe redirect chains. Configure redirect policy on the transport and test redirect chains explicitly.

## 8. Underlying Transport Determines Actual Network Behavior

In Spring Cloud OpenFeign, `feign.Client` is the abstraction executing HTTP exchanges. Common implementations and wrappers include:

| Transport / Wrapper | When Used | What to Watch For |
| --- | --- | --- |
| `feign.Client.Default` | Fallback when no other HTTP engine is configured, typically over `HttpURLConnection` | Minimal active pooling; governed by `Request.Options` and JVM defaults |
| Apache HttpClient 5 / Feign HC5 | When the matching module is on classpath and HC5 auto-config is enabled | Pools, per-route limits, lease timeout, socket/TLS/proxy policies |
| JDK HTTP/2 client / Feign Java 11 | When compatible dependency and HTTP/2 client properties are enabled | JDK `java.net.http.HttpClient`, HTTP/2 negotiation, multiplexing when supported |
| OkHttp-backed Feign | Supported older Spring Cloud/Feign lines with matching dependency and property | `ConnectionPool`, connect/read/write/call timeouts, and HTTP/2 per engine |
| `FeignBlockingLoadBalancerClient` | When Spring Cloud LoadBalancer is used for named services and dependency is present | Selects instance then delegates to real transport; does not replace TCP engine |
| Custom `feign.Client` | When application provides a custom bean or configuration | Must guarantee thread safety, resource ownership, and timeout mapping |

**The actual transport depends on the Spring Cloud release train, classpath, and properties.** Starting with Spring Cloud OpenFeign 4.x, Apache HttpClient **4** is no longer supported; Apache HttpClient **5** is the documented choice for pooling. Older versions supported options such as OkHttp; some newer versions no longer list OkHttp properties in current docs. Never copy older configurations onto Spring Cloud 5.x without checking release notes and dependencies.

### 8.1. Apache HC5: Classpath and Property Requirements

In modern Spring Cloud OpenFeign versions, when Apache HttpClient 5 is on the classpath, HC5 is auto-configured as long as `spring.cloud.openfeign.httpclient.hc5.enabled` is not disabled (default `true` in current documented lines). When paired with Spring Cloud LoadBalancer, the outer bean may be `FeignBlockingLoadBalancerClient`; inspect the **delegate transport** inside rather than stopping at the wrapper class name.

~~~yaml
spring:
  cloud:
    openfeign:
      httpclient:
        hc5:
          enabled: true
~~~

Setting this property alone **does not install the HC5 library** if the dependency is missing. Ensure the OpenFeign HC5 artifact and Apache HttpComponents are managed consistently by the Spring Cloud release train via BOM and starters. Other starters or transitive dependencies may bring the engine onto the classpath.

For advanced customization, an Apache client bean can be supplied:

~~~java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.springframework.context.annotation.Bean;

@Bean(destroyMethod = "close")
CloseableHttpClient feignHttpClient() {
    return HttpClients.custom()
            .disableRedirectHandling()
            .build();
}
~~~

This illustrative bean creates a shared HTTP client; in production, configure pool/TLS/proxy/timeouts intentionally and define lifecycle ownership. **Never create a new `CloseableHttpClient` per method call.** When specialized tuning beyond properties is needed, Spring Cloud OpenFeign provides HttpClient 5 customizers/builders in matching versions; check packages and APIs for your version.

### 8.2. JDK HTTP/2 Client

Recent Spring Cloud OpenFeign documentation describes properties:

~~~yaml
spring:
  cloud:
    openfeign:
      http2client:
        enabled: true
      httpclient:
        hc5:
          enabled: false
~~~

This illustrates selecting the JDK/Feign HTTP/2 client if supported by dependencies and release train. When HC5 is also present, disabling HC5 may be necessary to prevent auto-configuration from preferring HC5. Enabling the HTTP/2 client does not guarantee every request uses HTTP/2: that depends on TLS/ALPN, server support, proxies, negotiation, and downgrade rules. HTTP/2 also introduces **concurrent streams**, so "number of connections" no longer equals "number of concurrent requests."

### 8.3. OkHttp Depending on Version

Some Spring Cloud OpenFeign 4.x lines allow OkHttp via dependency and property:

~~~yaml
spring:
  cloud:
    openfeign:
      okhttp:
        enabled: true
~~~

**Do not assume this property exists across all versions.** In current Spring Cloud OpenFeign 5.1 documentation, `okhttp.enabled` no longer appears in the official configuration properties list; verify release train support before planning to use OkHttp. Even where supported, OkHttp's separate timeouts (`connectTimeout`/`readTimeout`/`writeTimeout`/`callTimeout`) and how the Feign adapter maps `Request.Options` must be tested rather than guessed.

### 8.4. Verifying the Active Transport at Runtime

Upgrading Spring Cloud or adding dependencies can quietly change the active transport without modifying `@FeignClient` code. How to verify:

1. Print the dependency tree of the **exact deployable build** to spot `feign-hc5`, `feign-java11`, or other engines.
2. Inspect startup diagnostics, the auto-configuration report, and logs to see which `Client` bean is registered.
3. If LoadBalancer is present, inspect the delegate inside `FeignBlockingLoadBalancerClient`.
4. Verify custom `feign.Client` or Apache HTTP client beans are injected with the expected scope.
5. Send requests to a mock HTTP server controlling connect/read/pool delays and measure real behavior—do not trust config files alone.

Never enable raw `Authorization` or body logging just to identify the transport. Those fields are unnecessary for confirming the HTTP engine.

## 9. Apache HC5: Dedicated Connection Pool and Socket Timeouts

With Apache HttpClient 5, the transport typically maintains a **connection pool** to reuse TCP/TLS sockets rather than opening a fresh socket per request. This improves throughput while introducing a new queue.

~~~mermaid
flowchart TD
    A["Feign execute / caller thread"] --> B["HC5 connection manager"]
    B --> C{"Healthy connection available?"}
    C -->|Idle available| D["Lease existing connection"]
    C -->|None idle, below cap| E["Open new TCP/TLS connection"]
    C -->|Pool exhausted| F["Wait for connection release"]
    F -->|Lease timeout exceeded| G["ConnectionRequestTimeoutException or matching IOException"]
    F -->|Slot freed| D
    D --> H["Send HTTP request"]
    E --> H
    H --> I["Await status/body and decode"]
    I --> J["Release/reuse connection if eligible"]
~~~

### 9.1. Key HC5 Properties

Spring Cloud OpenFeign documents these HC5 pooling properties:

| Property | Role |
| --- | --- |
| `spring.cloud.openfeign.httpclient.max-connections` | Total pooled connections for the transport |
| `spring.cloud.openfeign.httpclient.max-connections-per-route` | Max connections per route, accounting for target/proxy |
| `spring.cloud.openfeign.httpclient.time-to-live` | Connection lifetime limit in the pool |
| `spring.cloud.openfeign.httpclient.time-to-live-unit` | Time unit for TTL |
| `spring.cloud.openfeign.httpclient.hc5.connection-request-timeout` | Wait time to lease a connection from the pool |
| `spring.cloud.openfeign.httpclient.hc5.connection-request-timeout-unit` | Time unit for lease wait |
| `spring.cloud.openfeign.httpclient.hc5.socket-timeout` | Socket I/O timeout for HC5 connections |
| `spring.cloud.openfeign.httpclient.hc5.socket-timeout-unit` | Time unit for socket timeout |
| `spring.cloud.openfeign.httpclient.hc5.pool-concurrency-policy` | Pool concurrency policy; does not replace business bulkhead |
| `spring.cloud.openfeign.httpclient.hc5.pool-reuse-policy` | Connection reuse order, e.g. FIFO/LIFO depending on version |

Illustrative pool limits:

~~~yaml
spring:
  cloud:
    openfeign:
      httpclient:
        max-connections: 80
        max-connections-per-route: 20
        time-to-live: 60
        time-to-live-unit: seconds
        hc5:
          enabled: true
          connection-request-timeout: 300
          connection-request-timeout-unit: milliseconds
          socket-timeout: 3
          socket-timeout-unit: seconds
~~~

When a route's pool allows 20 connections and 20 exchanges are active, a 21st request can wait up to roughly **300 ms** to lease a connection. This is **distinct** from the named client's 800 ms TCP connect timeout and 2000 ms read timeout.

Values 80/20/300/3 illustrate meaning only, **not recommended defaults**. Current Spring Cloud docs on several branches publish a default `connection-request-timeout: 3` with unit `minutes`: never rely on such a multi-minute default for endpoints with few-second SLAs. Set explicit timeouts and load-test them.

**Scope note:** many `spring.cloud.openfeign.httpclient.*` properties apply at the shared transport level and do not create separate pools per `@FeignClient`. If critical dependencies need isolated pools, configure distinct transport instances and connection managers per version/framework, or enforce admission/bulkheads at the gateway. Do not assume different `connectTimeout` values partition pools.

### 9.2. When Does Increasing Pool Size Hurt?

If the inventory service is returning 503 due to overload, raising `max-connections-per-route` from 20 to 200 floods it with more concurrent requests and **worsens the outage**. If caller threads are stalling in pool queues, expanding capacity reduces queueing only if upstream can sustain the added load.

Monitor concurrently:

- Connection pool leased/available/pending per route.
- Wait times for lease, TCP connect, response, and decode.
- In-flight business requests, gateway queues, and thread pools.
- HTTP 429/503 rates, timeouts, retries, and upstream p95/p99.
- Target server resource health, if metrics are accessible.

Pool limits and **business bulkheads** are different concepts. A pool cap of 20 does not stop the application from having hundreds of caller threads blocked waiting in the pool queue.

## 10. LoadBalancer, Fixed URLs, and Timeout Boundaries

`@FeignClient(name = "inventory")` can use **service discovery/load balancing** when no fixed URL is assigned and Spring Cloud LoadBalancer is configured:

~~~mermaid
flowchart LR
    A["Feign client: inventory"] --> B["Spring Cloud LoadBalancer"]
    B --> C{"Select instance"}
    C --> D["inventory-1:8443"]
    C --> E["inventory-2:8443"]
    D --> F["HC5 / JDK transport"]
    E --> F
    F --> G["TCP/TLS + HTTP"]
~~~

Notable points:

- If `@FeignClient` specifies `url` or an explicit URL property, Spring Cloud normally **calls the fixed URL and skips service-name load balancing**.
- Without a URL, `name` acts as `serviceId` for Spring Cloud LoadBalancer. The LoadBalancer dependency is **optional** in starters; lacking the dependency or instances does not magically convert into an HTTP 503 from the target service.
- `FeignBlockingLoadBalancerClient` is an **instance-selection wrapper**; TCP/TLS and pooling remain with the delegate HTTP transport.
- Feign `connectTimeout` does not necessarily cover time spent in discovery, load-balancer selection, health checks, or retries across instances.
- With load balancing, traffic fans out across multiple real routes/hosts. `per-route` pool limits apply per resolved route, not necessarily per logical service name.

### 10.1. Comparing the Two Declarations

No URL; selects endpoints via discovery/load balancer when configured:

~~~java
@FeignClient(name = "inventory", contextId = "inventoryClient")
public interface InventoryDiscoveredClient {
    @GetMapping("/api/stocks")
    StockDto getStock(@RequestParam("sku") String sku);
}
~~~

Explicit URL; bypasses service-name load balancing in normal configurations:

~~~java
@FeignClient(
        name = "inventory",
        contextId = "inventoryClient",
        url = "${integrations.inventory.base-url}")
public interface InventoryFixedUrlClient {
    @GetMapping("/api/stocks")
    StockDto getStock(@RequestParam("sku") String sku);
}
~~~

These are **mutually exclusive alternatives**; do not register both with the same `contextId` in one application context. In production, trust only schemes/hosts/ports defined by organizational config; never accept arbitrary URLs from HTTP callers, preventing SSRF and bearer token leakage.

### 10.2. When Upstream Changes IPs or Instances

DNS caching, TCP keep-alive, TTL, stale connections, server draining, and LoadBalancer refresh are separate mechanisms. Lowering `readTimeout` does not speed up DNS refresh; lowering `connectTimeout` does not evict stale pooled connections. During rolling updates, test:

1. Stopping an instance abruptly: what error do in-flight requests see?
2. New instance changing IP/port: how soon does the client route to it?
3. Does the pool serve dead sockets again?
4. Is retrying/switching instances safe for the method and body being sent?
5. Do TLS/SNI/hostname verification match the logical identity and actual servers?

## 11. Distinguishing Errors: Timeouts, HTTP Statuses, and Decode Failures

Spring Cloud OpenFeign processes outcomes via `Decoder` and `ErrorDecoder`. Valid-status HTTP errors, network failures before a response arrives, and malformed JSON bodies are **three distinct categories**:

| Situation | Typical Symptom | Right Action |
| --- | --- | --- |
| HTTP 200 + valid JSON | Feign method returns `StockDto` | Validate DTO and return result |
| HTTP 204 | Empty response | Handle `null`/empty per contract |
| HTTP 400/422 | `FeignException.BadRequest` or 4xx `FeignException` | Fix input; do not retry identical request |
| HTTP 401/403 | 4xx `FeignException` | Check auth/permissions; never log tokens |
| HTTP 404 | 404 exception by default, subject to `dismiss404`/decoder | Map "not found" per API contract |
| HTTP 429/503 | `FeignException` with HTTP status | May retry if deadline, idempotency, and policy permit |
| DNS/TCP connect refused/TLS | `RetryableException` or I/O-caused exception per adapter | Classify as transport; do not turn into HTTP 500 |
| Connect timeout | Timeout during socket creation | Check route, network, proxy/firewall, and connect policy |
| Read timeout | Timeout awaiting status/body | Check upstream latency, body streaming, sockets |
| HC5 pool wait timeout | Connection-manager lease exception | Inspect leased/pending pool, quotas, overload |
| HTTP 200 with bad JSON | Decoder/deserialization exception | Contract error; do not disguise as HTTP timeout |
| Client call cancelled/aborted | Layer-dependent cancellation/error | Clean up resources; do not assume server did not commit |

**Never catch every `FeignException` and log "network timeout."** `FeignException` also represents HTTP 4xx/5xx responses. When a response status is present, read `status()`, whereas transport exceptions may lack a valid status. Classify by **error kind**, HTTP status if present, root cause, and execution phase rather than matching fixed message strings.

### 11.1. Basic Classifying Gateway Code

~~~java
import feign.FeignException;
import feign.RetryableException;

public final class InventoryGateway {
    private final InventoryClient client;

    public InventoryGateway(InventoryClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku, String bearerToken) {
        try {
            StockDto stock = client.getStock(
                    sku, "Bearer " + bearerToken);
            if (stock == null || stock.sku() == null
                    || stock.available() < 0) {
                throw new IllegalStateException(
                        "Invalid inventory response");
            }
            return stock;
        } catch (RetryableException transportOrRetryable) {
            // May be a transport failure or an error intentionally mapped
            // to RetryableException by ErrorDecoder; do not blindly retry.
            throw new InventoryUnavailableException(
                    "Inventory operation did not complete", transportOrRetryable);
        } catch (FeignException responseOrTransport) {
            // Avoid logging raw response body or tokens.
            int status = responseOrTransport.status();
            if (status == 404) {
                throw new StockNotFoundException(sku);
            }
            throw new InventoryUnavailableException(
                    "Inventory call failed, status=" + status,
                    responseOrTransport);
        }
    }
}
~~~

`InventoryUnavailableException` and `StockNotFoundException` are application exceptions to define with their own error contracts. This snippet illustrates classification only: across Feign clients and versions, verify the exact status/exception hierarchy in tests. Specifically, **receiving `RetryableException` does not prove an operation is safe to retry**; `ErrorDecoder` can emit it for HTTP 429/503 as well.

**Note:** if a Feign method uses `url` from configuration, `@FeignClient` `name`/`contextId` does not automatically supply tokens. Bearer tokens must come from the caller, a properly scoped interceptor/provider, or Spring Cloud OAuth2 integration when configured. Never store a prior user's token in a singleton field.

### 11.2. Errors Without an HTTP Status

A connect or read timeout occurring before reading a status does **not** mean the server returned `HTTP 504`. `504 Gateway Timeout` is an **HTTP response status** sent by a gateway or proxy; a client timeout is a **transport exception**. If your application's own API returns 504 to callers, that is a server-side mapping decision of your app, not a status received from the Inventory API.

## 12. Retries and Deadlines: Two Timeouts Are Not Enough

An HTTP call may be retried by a gateway/resilience library, Spring Cloud LoadBalancer retry, or Feign's retryer. **Multiple active retry layers** can multiply attempts far beyond expectations. Designate a single owner or clear boundaries to coordinate retries.

### 12.1. Spring Cloud OpenFeign Does Not Retry by Default Like Feign Core

Spring Cloud OpenFeign documentation describes the default bean as `Retryer.NEVER_RETRY`, **disabling Feign retries**. This differs from some Feign core defaults that retry `IOException` or `RetryableException`. Whenever an application adds a custom `Retryer`, resilience library, or LoadBalancer retry, inspect how they compose.

Example explicitly stating intent in a Feign client configuration:

~~~java
import feign.Retryer;
import org.springframework.context.annotation.Bean;

public class InventoryFeignRetryConfig {

    @Bean
    Retryer retryer() {
        return Retryer.NEVER_RETRY; // Retries governed by the gateway.
    }
}
~~~

Place this only in the target client's context, avoiding global component scanning. When retries are enabled, document an explicit policy covering eligible errors, max attempts, backoff/jitter, and deadline; never replace `Retryer.NEVER_RETRY` with a fixed retry count while ignoring idempotency.

### 12.2. Calculating Total Elapsed Time

Suppose we configure:

~~~text
Feign connectTimeout = 800 ms
Feign readTimeout    = 2000 ms
HC5 lease timeout    = 300 ms
Retry                = up to 2 retries (3 attempts)
Backoff              = 200–800 ms
Business SLA         = 3 seconds
~~~

If each attempt consumes close to 300 ms waiting on the pool + 800 ms connect + 2000 ms read, **a single attempt can already exceed 3 seconds** without a coordinating total deadline. Three attempts plus backoff take far longer, even before counting response decoding and executor waits.

~~~mermaid
sequenceDiagram
    participant B as InventoryGateway
    participant F as Feign transport
    participant I as Inventory API
    B->>F: attempt 1
    F->>I: GET
    I-->>F: 503
    F-->>B: HTTP 503
    Note over B: Budget left and safe to retry?
    B->>B: Jittered backoff
    B->>F: attempt 2 within remaining budget
    F->>I: GET
    I-->>F: 200 JSON
    F-->>B: DTO
~~~

The **overall deadline** is normally enforced at the gateway using timeout/cancellation abstractions suited for blocking calls. With Spring Cloud CircuitBreaker + Resilience4j `TimeLimiter`, check the thread model and interruption behavior: timing out on the caller side **does not guarantee an in-flight blocking socket closes immediately**, nor does it roll back server state.

### 12.3. GET and POST Do Not Share the Same Retry Safety

| Request | On Timeout / Lost Response | Policy |
| --- | --- | --- |
| Stock lookup GET | Typically read-only; finite retry allowed | While deadline, quota, backoff, and server permit |
| Contract-idempotent PUT | Can resend identical target state | Verify contract and concurrency control |
| Reservation POST | Unknown whether server created record | Use server-supported `Idempotency-Key` or reconcile before retrying |
| Payment POST | High-impact side effects | Never retry blindly; follow provider contract, idempotency, and reconciliation |
| One-shot streaming upload | Body may not be replayable | Never resend consumed stream; design repeatable source |

Example of a server-committed POST with lost response:

~~~text
Client sends POST /reservations
   |
Server creates reservation and commits database
   |
TCP reset before client receives response
   |
Feign reports IOException / timeout
   |
Blind retry -> may create a second reservation
~~~

**Never conclude that connect timeout is always safe and read timeout is always dangerous, or vice versa.** If failure happens before any HTTP request bytes leave the client, server side effects are unlikely; however, wrappers, proxies, and transports can obscure the exact failure point. The gateway must rely on contract semantics and idempotency rather than exception class names alone.

## 13. OpenFeign Is a Blocking Client: Threads Remain Held

Even when the HTTP engine uses keep-alive, connection pooling, or HTTP/2, **standard Feign methods are blocking**: the calling thread waits for a DTO or exception. If 200 concurrent requests wait 2 seconds on the Inventory API, 200 caller threads in a thread-per-request model are held, or executor/virtual-thread concurrency limits feel different pressures.

Little's Law in steady state:

\[
L \approx \lambda W
\]

| Target Throughput | Average Call Latency | Average In-Flight Requests |
| --- | ---: | ---: |
| 100/s | 100 ms | 10 |
| 100/s | 500 ms | 50 |
| 100/s | 2 seconds | 200 |

When upstream slows down, waiting requests pile up, causing:

- Servlet thread pool exhaustion and growing application request queues.
- Threads piling up on HC5 connection leases even when TCP connect timeouts do not fire.
- Retries amplifying attempts and increasing upstream 429/503 responses.
- Out-of-memory conditions from pending futures/tasks, large body decoding, or saturated queues.

The solution is not always increasing threads or pool size. **Cap in-flight calls per dependency** (bulkhead/admission control), use short queue timeouts, fail fast when upstream capacity is exhausted, and measure caller-facing SLAs.

### 13.1. When True Non-Blocking Execution Is Needed

In a **Spring WebFlux** application, calling a blocking OpenFeign method directly on a Reactor event loop stalls other HTTP connections. If Feign must be invoked from a reactive pipeline, offload it onto a bounded worker scheduler:

~~~java
Mono<StockDto> stockMono = Mono.fromCallable(
                () -> inventoryClient.getStock(
                        sku, "Bearer " + accessToken))
        .subscribeOn(Schedulers.boundedElastic());
~~~

Imports `reactor.core.publisher.Mono` and `reactor.core.scheduler.Schedulers` are required, with `inventoryClient`, `sku`, and `accessToken` properly scoped. This **does not make Feign a non-blocking HTTP client**: a worker thread is still held, and `boundedElastic` is finite. For true end-to-end reactive pipelines, consider `WebClient` or **Spring HTTP Service Clients** with a reactive transport.

Current Spring Cloud documentation considers OpenFeign **feature-complete** and recommends Spring HTTP Service Clients for new development where appropriate. This does not require rewriting every existing Feign application immediately, but should inform long-term technology choices.

## 14. Observability to Separate Pool, Connect, and Read Bottlenecks

A single "HTTP call duration" metric cannot explain why a request took 3 seconds. Good observability separates the **logical operation** from **each HTTP attempt** and attributes time by phase:

~~~text
inventory.getStock                   total: 2.7 s
    admission_wait                   0.1 s
    attempt 1:
        connection_lease             0.3 s
        connect/tls                  0.1 s
        response                     1.3 s -> 503
    retry_backoff                    0.2 s
    attempt 2:
        connection_lease             0.1 s
        reused_connection/http       0.5 s -> 200
    decode/validation                0.1 s
~~~

These timings are illustrative. Feign/Micrometer does not automatically emit every span shown above in all setups. Detailed pool/connect/TLS waits may require HTTP engine metrics, event listeners, connection-manager stats, or transport-specific instrumentation.

| Metric/Log | Purpose | Scope |
| --- | --- | --- |
| Logical calls, p50/p95/p99 | User-perceived SLA | Gateway including retries/backoff |
| HTTP attempts, status groups | Actual calls hitting upstream | Feign/Micrometer transport |
| Connect timeouts | Spot route/TCP/connect problems | Transport |
| Read timeouts | Spot slow servers or dropped streams | Transport/Feign |
| HC5 leased/available/pending | Spot pool saturation | Connection manager |
| Connection request timeouts | Detect pre-HTTP pool queuing | HC5 |
| Load-balancer instance selected | Isolate per-instance failures | LoadBalancer |
| Retry count/backoff duration | Detect retry storms | Gateway/resilience |
| Decode and validation failures | Separate HTTP 200 from business success | Gateway |
| Active caller threads/executor queue | Detect blocking Feign saturating workers | Application |

### 14.1. Micrometer in Spring Cloud OpenFeign

Spring Cloud OpenFeign supports **Feign Micrometer** integration when `feign-micrometer` is on the classpath alongside an `ObservationRegistry`/`MeterRegistry`. Supported properties vary by version:

~~~yaml
spring:
  cloud:
    openfeign:
      micrometer:
        enabled: true
      client:
        config:
          inventoryClient:
            micrometer:
              enabled: true
~~~

These properties do not add `feign-micrometer` if the dependency is absent. If Spring Boot/Tracing instrumentation is also active, clarify which metrics track **per-attempt** calls versus **logical operations** to avoid double counting. Never add unnecessary trace spans just to inspect an HTTP status.

### 14.2. Why Feign FULL Logging Is Dangerous

Feign supports logging levels `NONE`, `BASIC`, `HEADERS`, and `FULL`. `FULL` logs both request and response headers and bodies, risking exposure of:

- Bearer tokens, cookies, API keys, OAuth2 credentials.
- Personal info, emails, phone numbers, payment details.
- Query parameters carrying access keys or private identifiers.
- Large JSON payloads causing log explosions and CPU/I/O overhead.

Even `BASIC` can log URLs containing query parameters; do not assume it is safe across all APIs. Enforce explicit logging policies, header/body redaction, sampling, route templates, and size caps. Never put tokens, raw SKUs, or full URLs into high-cardinality metric tags.

### 14.3. Transport-Layer Security

Timeouts do not replace security:

- Always verify TLS certificates and hostnames; never disable SSL validation merely to "clear errors."
- With mTLS, use partner-specific client certificates/keystores with managed rotation.
- With proxies, authenticate proxies separately without mixing service credentials with proxy secrets.
- Guard redirects against HTTPS-to-HTTP downgrades or untrusted hosts; control `Authorization` forwarding.
- Never allow callers to supply arbitrary base URLs/hosts/ports, preventing SSRF.
- If multiple Feign clients share an Apache HTTP pool, evaluate TLS/proxy/credential isolation and customizer thread safety.

## 15. Real Network Testing: Separating connectTimeout and readTimeout

Directly mocking `InventoryClient` proves application logic, **not** that `Request.Options` reached the HTTP engine. Testing timeouts requires a real server/transport or a controllable test network proxy.

### 15.1. Distinguishing Unit and Integration Tests

| Test | Tool / Technique | What It Proves |
| --- | --- | --- |
| Gateway unit test | Mock Feign interface | Result mapping, retry/idempotency/exception policies |
| HTTP integration test | MockWebServer / WireMock | URI, headers, status, body, server response delays |
| TCP fault test | Toxiproxy, network namespace/`netem`, or isolated network | Connect timeout, resets, packet loss, half-open sockets |
| Pool contention test | Small HC5 pool + concurrent requests | Lease wait, max per-route, timeouts, backpressure |
| Load-balancer test | Multiple mock instances + Spring Cloud LoadBalancer | Instance selection, failover, routing, retries |
| TLS test | Mock HTTPS server/test certs | Truststore, hostname verification, mTLS |
| Load test | Latency-controlled server + metrics | Thread saturation, p95/p99, retry amplification |

**Never test connect timeout using "some unreachable public IP."** Routing, firewalls, VPNs, and CI runners vary and may return fast RST/ICMP errors or time out at DNS/proxy layers first. For reproducible results, use a network fault tool that **drops SYN packets intentionally** in a test network and inspect the transport exception.

### 15.2. Integration Test Verifying Real Feign HTTP Execution

Example using JUnit 5, Spring Boot test, and OkHttp **MockWebServer 4.x** (`okhttp3.mockwebserver`). For MockWebServer 5.x, adjust dependencies and packages accordingly. This assumes the test app enables `@EnableFeignClients(clients = InventoryClient.class)` with `url = "${integrations.inventory.base-url}"` as in Section 6.

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest(properties = {
        "spring.cloud.openfeign.client.config.inventoryClient.connectTimeout=400",
        "spring.cloud.openfeign.client.config.inventoryClient.readTimeout=800"
})
class InventoryFeignIntegrationTest {
    private static final MockWebServer SERVER = new MockWebServer();

    static {
        try {
            SERVER.start();
        } catch (IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("integrations.inventory.base-url",
                () -> SERVER.url("/").toString());
    }

    @Autowired
    InventoryClient inventoryClient;

    @Test
    void usesHttpTransportAndDecodesJson() throws Exception {
        SERVER.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"sku\":\"SKU-42\",\"available\":7}"));

        StockDto response = inventoryClient.getStock(
                "SKU-42", "Bearer test-token");

        assertEquals("SKU-42", response.sku());
        assertEquals(7, response.available());

        RecordedRequest sent = SERVER.takeRequest(1, TimeUnit.SECONDS);
        assertNotNull(sent);
        assertEquals("GET /api/stocks?sku=SKU-42 HTTP/1.1",
                sent.getRequestLine());
        assertEquals("Bearer test-token",
                sent.getHeader("Authorization"));
    }

    @AfterAll
    static void shutdown() throws IOException {
        SERVER.shutdown();
    }
}
~~~

This test verifies requests traverse real HTTP and JSON decoding succeeds, yet **does not verify timeouts** merely because properties are set. `getRequestLine()` illustrates HTTP/1.1; if the test transport uses HTTP/2, inspect path and method via appropriate accessors instead of hardcoding the request line. Align MockWebServer artifacts and HTTP protocols across tests.

In production test suites, never put real tokens into tests. `test-token` has no system access and only verifies header transmission.

### 15.3. Testing Read Timeout with Delayed Server Responses

A server can **accept connections immediately** while delaying response delivery:

~~~java
SERVER.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"sku\":\"SKU-42\",\"available\":7}")
        .setHeadersDelay(2, TimeUnit.SECONDS));

// With inventoryClient.readTimeout configured lower than the delay,
// expect a bounded timeout/transport error.
// The test must verify the actual cause reported by Feign/HTTP engine.
~~~

This illustrates the test design: TCP completes, and the server waits 2 seconds before emitting headers. A `readTimeout` shorter than the delay must prevent unbounded waiting per transport semantics. In real tests, assert:

1. **No HTTP 200 DTO** is returned when the server withholds response past the limit.
2. The error classifies as a transport/timeout failure, not an upstream `FeignException` with HTTP 503.
3. Wall-clock duration falls within a realistic **tolerance window**; avoid exact millisecond assertions.
4. After failure, connections and resources clean up cleanly; subsequent calls still succeed.
5. Attempt count respects policy; Spring Cloud defaults to `Retryer.NEVER_RETRY` unless overridden.

To test slow **body** reads after headers arrive, use `setBodyDelay` or throttled chunks per MockWebServer version. Distinguish "delayed headers" from "partial body then stall": read/socket timeout semantics trigger when no bytes arrive within the interval.

### 15.4. Testing HC5 Connection Pool Saturation

Test environment configuration:

~~~yaml
spring:
  cloud:
    openfeign:
      httpclient:
        max-connections: 2
        max-connections-per-route: 2
        hc5:
          enabled: true
          connection-request-timeout: 150
          connection-request-timeout-unit: milliseconds
~~~

Configure the mock server to delay the first two responses for several seconds while sending a third concurrent request. With both connections leased, the third request should fail to **acquire a connection within 150 ms**, even if `connectTimeout` is 1000 ms or higher. Inspect exception types and metrics:

- Did the first two requests connect?
- Did the third request enter pending lease state?
- Upon lease expiration, did it receive the expected exception?
- Once old responses complete/close, does the pool reuse connections?
- How many caller threads queue for the pool, and are admission limits respected?

Never use this small test to size production pools: measure upstream capacity, latency distributions, and SLAs instead.

### 15.5. Failure Matrix to Cover

| Scenario | How to Simulate | Expected Behavior / Signal |
| --- | --- | --- |
| TCP refused | No listener on test port | Fast connect failure, often before timeout |
| Connect timeout | Proxy/test network drops SYN | Connect timeout error, independent of server response |
| Read timeout | Server accepts then stays silent | Failure awaiting headers/body |
| Slow streaming body | Chunks spaced shorter than read timeout | Total time can exceed read timeout; requires deadline |
| Pool pending timeout | HC5 max 2, send 3+ requests | Queued request hits lease timeout |
| DNS error | Invalid test domain, controlled resolver | Resolution error, not HTTP status |
| TLS handshake error | Untrusted cert or wrong hostname | Connection rejected safely; validation kept enabled |
| Unreachable proxy | Broken test proxy | Classified as proxy/transport failure |
| HTTP 401/403 | Server returns status | 4xx `FeignException`, token redacted |
| HTTP 404 | Missing resource | Mapped per contract, not treated as timeout |
| HTTP 429/503 | Server returns error status | Bounded retries honoring quota/backoff |
| HTTP 200 bad JSON | Server sends malformed schema | Decoder/validation error, no "network retry" |
| Committed POST then reset | Server persists then closes before response | No duplicate side effects on retry |
| LoadBalancer failover | Stop instance 1, run instance 2 | Routing, failover, and switch timing verified |
| Startup/shutdown | Client using pool during app stop | Controlled cleanup, shared pool not closed prematurely |

## 16. Anti-Patterns When Configuring Timeouts and Transports

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| Setting only `connectTimeout=1000` and calling it a "1s SLA" | Pool wait, response, decode, and retries run longer | Total deadline + per-phase timeouts |
| Raising `connectTimeout` when server accepts then stalls | Does not fix response wait phase | Adjust read/response timeout and upstream latency |
| Setting huge `readTimeout` to "stop errors" | Caller threads stall, p99 and backlogs grow | Fix root cause; bound timeouts by SLA |
| Lowering `readTimeout` while forgetting pool lease timeout | Still stalls seconds/minutes waiting for connections | Configure `connection-request-timeout` explicitly |
| Relying on Feign default `Client` blindly | Pool/transport changes unexpectedly with classpath edits | Select and verify the HTTP engine |
| Adding Apache HC5 dependency without verifying delegate | LoadBalancer wrapper hides actual transport | Check auto-config/beans/HTTP metrics |
| Copying OkHttp properties from old guides onto newer Spring Cloud | Properties may no longer be supported | Check properties for exact release train |
| Putting `Request.Options` bean in parent context accidentally | Multiple Feign clients inherit wrong timeouts | Scope client-specific configurations |
| Mixing conflicting properties and beans without precedence checks | Effective timeout differs from expectation | Verify `default-to-properties` and test |
| Setting 200-connection pool for a weak upstream | Amplifies 429/503 and cascading errors | Measure upstream, add bulkhead, queue timeout |
| Retrying every `RetryableException` including POST | Risks duplicate side effects | Idempotency/reconciliation + filter + deadline |
| Enabling retries across multiple layers | Attempts multiply, breaching quotas | Assign retry budget at one boundary |
| Mutable shared `currentToken` in interceptor | Leaks tokens across requests/users | Source scoped token per call |
| Enabling Feign `FULL` logging in production | Leaks tokens/bodies, hurts I/O and memory | Redaction, sampling, metadata logs |
| Disabling TLS verification for internal proxies | Risk of MITM and credential leakage | Proper truststore/hostname/mTLS policies |
| Treating connect/read timeout as proof of rollback | Server may already have committed | Idempotency, reconciliation, unknown state handling |
| Failing to close custom HTTP engines on shutdown | Leaks sockets/threads/pools | Manage lifecycle via Spring ownership |
| Calling blocking Feign on Reactor event loops | Stalls WebFlux I/O | Use non-blocking client or bounded offload |

### Checklist for Investigating a Real Timeout Incident

Upon receiving an "Inventory call timeout" alert, gather these facts before tuning configs:

1. Endpoint, HTTP method, client context ID, and upstream name (without logging raw tokens/bodies).
2. Active Spring Cloud OpenFeign/Feign/HC5/JDK engine versions; is a LoadBalancer wrapper present?
3. Which timeout actually fired: connect, read, pool lease, TLS, or application deadline?
4. Was it a new connection or a reused socket?
5. Which address/route was selected? Are errors isolated to one instance?
6. How many pool connections are leased/available/pending? Where are caller threads waiting?
7. Did retries occur? Total attempts, backoff, remaining deadline, and HTTP method?
8. Did upstream return any status, commit a POST, or remain in an unknown state?
9. Can a test with delayed/reset server responses reproduce the behavior?
10. After tuning, did p95/p99, 429/503 rates, and upstream resource usage actually improve?

Never alter settings based solely on a `Read timed out` string: determine the **network phase, total elapsed time, and business state**.

## 17. Lab Exercise: Reliable InventoryFeignGateway

**Scenario:** The Orders service uses Spring Cloud OpenFeign to call two Inventory APIs:

1. `GET /api/stocks?sku=...`: read-only, fast-response target, bounded retries on transient errors.
2. `POST /api/reservations`: creates reservations with side effects; requires server-enforced idempotency keys or reconciliation before resending.

Simultaneously, the system calls a Payment API with mTLS and a distinct SLA. Separate policies at the proper layers:

### Phase A — Feign Interfaces and Named Client Configuration

- Create two `@FeignClient` interfaces with distinct `contextId` values for GET and POST if timeout policies differ.
- Configure per-client `connectTimeout` and `readTimeout` (ms) in `application.yml`, avoiding a single hardcoded pair for all dependencies.
- Pass `Authorization`, correlation ID, and `Idempotency-Key` via request-scoped headers; never store mutable tokens in singletons.
- Test HTTP methods, query/path encoding, and headers against a mock server.

### Phase B — Transport

- Select Apache HttpClient 5 for pooling, configuring total/per-route limits, lease timeout, socket timeout, and TTL.
- Explain why `FeignBlockingLoadBalancerClient` is not an HTTP engine.
- Verify the active HTTP transport via dependencies/auto-config/bean delegates and socket-level tests.
- Define a separate policy for Payment mTLS/proxies; share pools only where security/transport boundaries allow.
- Manage `CloseableHttpClient`/connection-manager lifecycle at the application level.

### Phase C — Deadlines and Fault Tolerance

- Enforce per-dependency admission/bulkheads so caller threads do not queue unboundedly.
- Enforce a 2.5-second total deadline for GET (illustrative) and prove via tests that attempts and backoff stay within budget.
- Retry only explicitly allowed 429/503 or transient network failures; never retry 400/401/validation errors.
- For POST, pass stable idempotency keys if upstream supports them; after lost responses, check state before creating anew if safe replay is not guaranteed.
- Distinguish HTTP error statuses, transport failures, and decoder errors; never return `"available = 0"` on upstream timeout.

### Phase D — Testing and Measurement

- Have MockWebServer accept connections and delay headers/body to verify read timeouts.
- Run a controlled SYN-drop test to verify connect timeouts; avoid random external IPs.
- Set pool max to 2 and issue 3–5 concurrent calls to verify lease timeouts.
- Return HTTP 503 followed by 200 to verify policy-capped retries.
- Simulate a server committing a POST then resetting TCP to confirm no duplicate reservations.
- Record p50/p95/p99, attempt counts, waiting caller threads, pool pending counts, HTTP statuses, and error categories.

### Experiment Results Template

| Scenario | Connect Timeout | Read Timeout | Lease Timeout | Attempts | End-to-End p95 | Business Outcome |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Fast GET | *(config)* | *(config)* | *(config)* | *(measured)* | *(measured)* | *(fill in)* |
| TCP refused | *(config)* | *(config)* | *(config)* | *(measured)* | *(measured)* | *(fill in)* |
| Drop TCP SYN | *(config)* | *(config)* | *(config)* | *(measured)* | *(measured)* | *(fill in)* |
| Delayed headers | *(config)* | *(config)* | *(config)* | *(measured)* | *(measured)* | *(fill in)* |
| HC5 pool saturated | *(config)* | *(config)* | *(config)* | *(measured)* | *(measured)* | *(fill in)* |
| HTTP 503 then 200 | *(config)* | *(config)* | *(config)* | *(measured)* | *(measured)* | *(fill in)* |
| Committed POST, lost response | *(config)* | *(config)* | *(config)* | *(measured)* | *(measured)* | *(fill in)* |

**Completion criteria:** learners do not merely get DTOs back, but **prove through tests and measurements** the differences among connect, read, and pool lease timeouts, verify the real transport, enforce retry and deadline budgets, protect POST side effects, and manage pools and TLS safely.

## 18. Self-Check Questions

1. Does connect timeout limit total server HTTP processing time after TCP is established?
2. On a reused keep-alive connection, does connect timeout still apply to every request?
3. Why can `Connection refused` surface well before connect timeout expires?
4. Do DNS, TCP connect, proxy tunneling, and TLS handshake necessarily share one single timeout?
5. A server streams chunks every 500 ms for 10 seconds: will a 2-second read timeout reliably abort after 2 seconds total?
6. Why can't pool lease timeout be replaced by Feign's `connectTimeout`?
7. What time unit does `spring.cloud.openfeign.client.config.inventoryClient.readTimeout` use in Spring Cloud configuration?
8. Given `@FeignClient(name="inventory", contextId="inventoryClient")`, which property key should you check to configure client-specific policies?
9. When both a `Request.Options` bean and properties specify timeouts, which source wins by default in Spring Cloud?
10. Why can a client-specific Feign configuration class picked up by global Spring component scanning affect other clients?
11. Does `FeignBlockingLoadBalancerClient` open TCP sockets itself, or delegate to an HTTP engine?
12. When `url` is explicitly set, how does service-name LoadBalancer behavior typically change?
13. How do you verify in practice that Apache HttpClient 5 is active instead of Feign's default transport?
14. Why can increasing max connections per route worsen 429/503 responses?
15. How does `Retryer.NEVER_RETRY` in Spring Cloud OpenFeign differ from Feign core's default retry?
16. Does a `RetryableException` imply the server did not process a POST?
17. When an HTTP client times out after the server commits a reservation, how should idempotency or reconciliation work?
18. Why aren't `connectTimeout = 800 ms` and `readTimeout = 2000 ms` sufficient to guarantee a 2.5-second business deadline?
19. Does enabling Feign's HTTP/2 transport guarantee every request runs over HTTP/2?
20. In a WebFlux application, why is calling Feign directly on the event loop harmful even when Feign uses a connection pool?
21. Does mocking a Feign interface in unit tests verify real socket or pool timeouts?
22. Why must "server accepts then withholds headers" be tested separately from "TCP fails to connect"?
23. When an endpoint returns HTTP 200 with malformed JSON, should this be classified as a read timeout or a decoder error?
24. Which metrics prove that enlarging a pool improved SLAs rather than simply shifting the failure mode?

## 19. Official References

- [Spring Cloud OpenFeign — Features](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): named clients, `@FeignClient`, `Request.Options`, load balancer, Apache HC5, `Retryer`, Micrometer, and URL policies.
- [Spring Cloud OpenFeign — Configuration Properties](https://docs.spring.io/spring-cloud-openfeign/reference/configprops.html): `spring.cloud.openfeign.client.config.*` and `spring.cloud.openfeign.httpclient.*` keys, units, and defaults per release.
- [Spring Cloud OpenFeign 4.3 — Configuration Properties](https://docs.spring.io/spring-cloud-openfeign/reference/4.3/configprops.html): reference when maintaining 4.x projects, including properties that may differ in 5.x.
- [OpenFeign — Project and Source](https://github.com/OpenFeign/feign): `feign.Client`, `Request.Options`, `FeignException`, `Retryer`, and version-specific adapters.
- [Apache HttpComponents Client 5](https://hc.apache.org/httpcomponents-client-5.6.x/): connection managers, request/connection/socket timeouts, pooling, and lifecycle.
- [Spring Cloud LoadBalancer — Reference](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html): instance selection and load-balancing wrappers/strategies.
- [Spring HTTP Service Clients — Reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface): alternative direction for declarative HTTP clients across synchronous/reactive stacks.

**Summary:** in Spring Cloud OpenFeign, **`connectTimeout` and `readTimeout` are Feign options for distinct phases**, while the underlying transport governs how they apply alongside connection pooling, DNS/TCP/TLS, proxies, sockets, and HTTP/2 capabilities. With Apache HC5, **waiting for a pooled connection** is a separate budget easily overlooked. A reliable HTTP client combines per-named-client configuration, verified transports, overall deadlines, in-flight concurrency caps, safe retries/idempotency, and abnormal network testing. Never treat any single timeout as a guarantee of SLA compliance or business correctness.
