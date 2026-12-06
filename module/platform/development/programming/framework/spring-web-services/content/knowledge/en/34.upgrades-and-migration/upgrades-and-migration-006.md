# Migrating HTTP Libraries, Configuring Timeouts, and Connection Pooling

In **SPRING_WEB_SERVICES**, a SOAP client is typically built with `WebServiceTemplate`, a JAXB marshaller, and a `WebServiceMessageSender`. When upgrading Spring Web Services or the HTTP library, the key changes go beyond class names: connection management, timeouts, TLS, authentication, and resource lifecycles can all change. This lesson focuses on **migrating the SOAP client's HTTP layer** during **upgrades and migration**; the XSD/WSDL contract, JAXB payloads, endpoints, and SOAP Fault handling still require compatibility testing afterward.

## 1. Why Migrate the HTTP Library?

Suppose an order system sends SOAP requests to a partner's payment service. At low load, every request succeeds. Under hundreds of concurrent orders, the system starts showing symptoms:

- Each request opens a new TCP/TLS connection, wasting handshake time and resources.
- Threads wait too long to borrow a connection from the pool even though the partner service responds quickly.
- Calls hang because timeouts were never set or individual timeout scopes were misunderstood.
- After upgrading, imports from Apache HttpClient 4 no longer match the HttpClient 5 API; old proxy, TLS, or interceptor configs do not carry over automatically.
- Requests fail after the partner has already processed them; automatic retries can create duplicate transactions.

**Goal:** keep business behavior and the SOAP contract unchanged while giving the HTTP transport layer clear resource limits, time bounds, and observability.

```mermaid
flowchart LR
    A["Business application"] --> B["WebServiceTemplate + JAXB"]
    B --> C["WebServiceMessageSender"]
    C --> D["Apache HttpClient 5"]
    D --> E["Connection pool"]
    E --> F["Partner SOAP endpoint"]
    B -. "SOAP Fault / response" .-> A
```

`WebServiceTemplate` sends and receives SOAP messages; `WebServiceMessageSender` handles transport. Therefore, swapping the sender does not inherently require modifying WSDL/XSD, but you must re-verify HTTP headers, proxies, certificates, `SOAPAction`, WS-Security, and related interceptors.

## 2. Selecting a Sender and Defining Compatibility Scope

| Option | Appropriate Scenario | Upgrade Notes |
|---|---|---|
| `HttpUrlConnectionMessageSender` | Basic HTTP needs with minimal advanced pooling requirements | Uses JDK `HttpURLConnection`; lacks Apache HttpClient's pooling API |
| `HttpComponentsMessageSender` | Legacy systems currently using Apache HttpClient 4 | Uses `org.apache.http.*` types; cannot pass old client directly to an HttpClient 5 sender |
| `HttpComponents5MessageSender` | Using Apache HttpClient 5 and wanting built-in sender property configuration | Exposes `Duration`-based setters for connect/read timeout; API details depend on Spring-WS version |
| `SimpleHttpComponents5MessageSender` | Building your own HttpClient 5 with custom pool, request config, TLS, proxy, or metrics | Available since Spring-WS 4.1; accepts `org.apache.hc.client5.http.classic.HttpClient` via constructor |
| `JdkHttpClientMessageSender` | Using Java's `HttpClient` without Apache dependencies | Verify API and required features in the target Spring-WS version |

Common migration mapping:

| Before (HttpClient 4) | After (HttpClient 5, classic/blocking) |
|---|---|
| `org.apache.http.impl.client.CloseableHttpClient` | `org.apache.hc.client5.http.impl.classic.CloseableHttpClient` |
| `org.apache.http.impl.client.HttpClients` | `org.apache.hc.client5.http.impl.classic.HttpClients` |
| `org.apache.http.impl.conn.PoolingHttpClientConnectionManager` | `org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager` |
| `org.apache.http.client.config.RequestConfig` | `org.apache.hc.client5.http.config.RequestConfig` |
| Millisecond `int` timeout config in some legacy APIs | `Timeout`, `TimeValue`, `Duration` depending on class and version |

**Version boundary:** the complete example below applies to **Spring-WS 4.1+** (including the 5.x line containing `SimpleHttpComponents5MessageSender`) alongside **Apache HttpClient 5.2+**. For Spring-WS 4.0.x, check the Javadoc of your exact release: `HttpComponents5MessageSender(HttpClient)` existed previously, was deprecated in 4.1, and was removed from the 5.0 API. Do not just swap imports and assume the entire API is equivalent.

If the project uses Spring Boot, let the BOM manage compatible versions of `spring-ws-core` and `httpclient5`. Inspect the dependency tree to avoid accidentally bringing both client generations into the same integration point; both libraries can coexist on the classpath, yet their types and methods are not interchangeable.

## 3. Understanding the Three HTTP Client Timeouts

A SOAP call over a pooled HTTP client typically passes through three stages. Timeouts protect **each stage**, and do not automatically create a single deadline for the entire transaction.

| Parameter | Where Does It Wait? | What Happens on Timeout? |
|---|---|---|
| `connectionRequestTimeout` | Waiting to **lease a connection** from the pool when all available connections are busy | The call fails before acquiring a connection to send the request |
| `connectTimeout` | Establishing a new connection to the target (exact scope depends on transport/version; DNS, proxy, and TLS need separate checks) | The connection cannot be established within the chosen limit |
| `responseTimeout` / socket read timeout | Waiting for a response or data during a single I/O operation | The call fails if an I/O wait exceeds the limit; does not necessarily cap total time to download the entire response |

Example for a payment system:

- Lease connection: max **750 ms**.
- Open new connection: max **2 seconds**.
- Wait for response: **8 seconds**.
- Pool: max **80 connections** system-wide, max **20 connections/route**.

If 50 concurrent calls hit the same route, at most 20 connections for that route can be active simultaneously; the remaining calls wait on the pool and may time out after 750 ms. Raising `maxConnTotal` without raising the per-route limit will not relieve this route bottleneck.

**Warning:** `responseTimeout` does not mean "the entire SOAP call finishes in 8 seconds." DNS lookup, pool wait, connect, TLS, serialization, and retries can make total elapsed time longer. For end-to-end SLA requirements, enforce deadlines at the business layer, control retries, and measure actual total duration. Avoid configuring `0` unless you intentionally want infinite waits.

## 4. Reference Configuration: Spring-WS + Apache HttpClient 5

The example uses plain Java and Spring configuration. It assumes JAXB classes generated from XSD/WSDL already reside in package `com.example.partner.soap.generated`. Timeout numbers and pool limits are merely starting points for load testing, not optimal settings for every system.

In Gradle, declare the corresponding dependencies as follows (versions managed by the project BOM):

```groovy
dependencies {
    implementation("org.springframework.ws:spring-ws-core")
    implementation("org.apache.httpcomponents.client5:httpclient5")
    implementation("org.springframework:spring-oxm")
}
```

Transport configuration:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.SimpleHttpComponents5MessageSender;

@Configuration
public class PartnerSoapClientConfig {

    @Bean(destroyMethod = "close")
    public CloseableHttpClient partnerSoapHttpClient() {
        ConnectionConfig connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .setSocketTimeout(Timeout.ofSeconds(8))
                .setTimeToLive(TimeValue.ofMinutes(5))
                .build();

        PoolingHttpClientConnectionManager pool =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setDefaultConnectionConfig(connectionConfig)
                        .setMaxConnTotal(80)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofMilliseconds(750))
                .setResponseTimeout(Timeout.ofSeconds(8))
                .setRedirectsEnabled(false)
                .build();

        return HttpClients.custom()
                .setConnectionManager(pool)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .evictExpiredConnections()
                .evictIdleConnections(TimeValue.ofSeconds(30))
                .build();
    }

    @Bean
    public Jaxb2Marshaller partnerMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.partner.soap.generated");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate partnerWebServiceTemplate(
            CloseableHttpClient partnerSoapHttpClient,
            Jaxb2Marshaller partnerMarshaller) {

        WebServiceTemplate template = new WebServiceTemplate();
        template.setMessageSender(
                new SimpleHttpComponents5MessageSender(partnerSoapHttpClient));
        template.setMarshaller(partnerMarshaller);
        template.setUnmarshaller(partnerMarshaller);
        template.setDefaultUri("https://partner.example.org/soap/orders");
        return template;
    }
}
```

In this example:

1. `PoolingHttpClientConnectionManager` reuses HTTP connections and enforces global/per-route limits.
2. `ConnectionConfig` sets connect timeout, socket timeout, and connection TTL. Setting connect timeout on `ConnectionConfig` fits HttpClient 5.2+; `RequestConfig#setConnectTimeout` was deprecated in newer 5.x releases.
3. `RequestConfig` configures pool wait time and response timeout. Disabling automatic redirects helps surface SOAP endpoint address changes instead of silently re-POSTing to another URI.
4. `disableAutomaticRetries()` disables automatic HTTP client retries: for state-changing transactions, a lost response does not prove the server never processed the request.
5. `SimpleHttpComponents5MessageSender` wraps the configured client; `WebServiceTemplate` continues using the JAXB marshaller as before.
6. Spring closes `CloseableHttpClient` when the context shuts down. Never create a new client/pool per call; the client object is shared across calls. When the client manages its own pool as above, closing the client releases the pool.
7. `evictExpiredConnections()` and `evictIdleConnections(...)` purge expired or idle connections; the eviction mechanism uses background resources and must be stopped by closing the client.

The application invokes the template using contract-aligned JAXB types, for example:

```java
// CreateOrderRequest and CreateOrderResponse are JAXB classes generated from XSD.
CreateOrderRequest request = new CreateOrderRequest();
// Populate request fields per schema...

CreateOrderResponse response = (CreateOrderResponse)
        partnerWebServiceTemplate.marshalSendAndReceive(request);
```

If the WSDL requires `SOAPAction` or a WS-Addressing action, keep setting it per contract (for example via `SoapActionCallback`). If WS-Security is used, re-attach the appropriate interceptors when configuring `WebServiceTemplate`. Swapping the HTTP sender does not automatically carry those settings over.

## 5. Designing the Connection Pool for Load and Endpoints

The pool must reflect concurrent SOAP calls, the number of endpoints (routes), and the partner's capacity. A `route` typically comprises scheme, host, and port and can be affected by proxies; multiple paths on the same host do not automatically create separate routes.

Parameters to decide:

| Parameter | Meaning | Signs Tuning Is Needed |
|---|---|---|
| `maxConnTotal` | Global pool connection ceiling | Multiple endpoints share a pool, total leased/pending keeps climbing |
| `maxConnPerRoute` | Connection ceiling per route | One endpoint routinely exhausts slots while the overall pool has spare capacity |
| `connectionRequestTimeout` | Max wait for a slot | Errors spike under load; evaluate capacity and backpressure before raising the limit |
| TTL | Max lifetime of a reused connection | Load balancer/NAT rotates backends and old connections linger too long |
| Idle eviction | Reclaim idle connections | Pool retains many unused connections for extended periods |

Never equate "larger pool" with "faster system." Suppose a partner safely handles 15 concurrent requests, yet the client sets `maxConnPerRoute=200`; the client can overwhelm the partner and get more HTTP 503s or timeouts. Conversely, a pool that is too small leaves application threads waiting for leases.

Initial sizing method:

1. Measure **peak requests per second (RPS)** and how long a call actually holds a connection.
2. Estimate concurrency as `RPS × connection hold time (seconds)`, then add headroom for traffic spikes and tail latency.
3. Cap according to partner-published concurrency/quotas; distribute fairly across routes if sharing a pool.
4. Load test while watching p95/p99, leased, pending, and available connections, timeouts, and resource usage on both sides.
5. When load exceeds capacity, apply bounded queues, bulkheads, or business-layer concurrency limits rather than simply raising connection counts.

Example: at 40 RPS peak with each SOAP call holding a connection for 0.3 seconds on average, average demand is around 12 connections. That figure excludes variance and p99 latency; measure realistically before locking in settings. Separate pools/clients for partners with distinct SLAs, TLS credentials, or concurrency caps if sharing allows one partner to starve the rest.

## 6. Controlled Migration from HttpClient 4 to 5

A safe migration can follow these steps:

1. **Freeze baseline:** record actual dependencies, endpoint URLs, proxies, truststores/keystores, TLS versions, authentication, interceptors, timeouts, pool sizes, and current error/p95/p99 rates.
2. **Swap dependencies and types:** adopt `httpclient5`, update `org.apache.http.*` imports to `org.apache.hc.*`, and choose a sender compatible with your Spring-WS version. Do not pass `org.apache.http.client.HttpClient` to `SimpleHttpComponents5MessageSender`.
3. **Translate timeouts by semantics:** do not blindly copy one old `readTimeout` value into every parameter. Explicitly set `connectionRequestTimeout`, because waiting for a lease when the pool is full is a distinct bottleneck.
4. **Migrate pool and lifecycle:** establish who creates/closes `CloseableHttpClient`, apply per-route limits, TTL, and idle eviction; ensure the bean is shared.
5. **Restore security and transport settings:** verify HTTPS, truststores, mTLS, proxy credentials, Basic authentication, HTTP headers, cookies/compression, `SOAPAction`, and WS-Security. Never disable certificate validation just to make the new build "work."
6. **Verify wire behavior:** compare SOAP requests/responses, HTTP status, `Content-Type`, charset, `SOAPAction`, MTOM/attachments if used, and SOAP Faults on business errors.
7. **Canary and rollback:** roll out to a subset of traffic, compare before/after metrics, and keep the previous dependency/config version ready to revert if errors rise.

In particular, never manually set `Content-Length` or `Transfer-Encoding` when sending SOAP; let the HTTP transport manage framing. HttpClient 4 HTTP request interceptors have different types and signatures than HttpClient 5, so rewrite them against the new API and retest on the wire.

## 7. Timeouts, SOAP Faults, and Retry Policy

Distinguish three scenarios:

| Scenario | Example | How to Handle |
|---|---|---|
| Connection unavailable / network error | Pool pending too long, connect timeout, response read timeout | Record transport error category; inspect pool, network, SLA; retry only with safety mechanisms |
| Valid SOAP Fault | Server received the request and returned a SOAP Envelope with a Fault (possibly with HTTP 500) | Parse fault code/detail and classify as business or server error per contract |
| HTTP error without a valid SOAP Fault | Proxy returns HTML 502/503, gateway blocks request | Inspect HTTP status and response metadata; do not assume a business SOAP Fault |

**For SOAP operations that create orders or debit funds, never auto-retry merely because of a timeout.** A timeout can happen after the server committed the transaction while the response was lost. You need a partner-supported business idempotency key, a transaction reference for reconciliation, or a status-verification flow before resending. Disabling automatic retries on HttpClient in the example does not prevent the application or higher layers from retrying; audit every retry layer.

A controlled retry policy needs an attempt cap, backoff with jitter, an overall deadline, and a distinction between read-only operations and state-mutating operations. If partners specify duplicate-prevention requirements, follow their official contract.

## 8. Observability and Post-Migration Testing

Combine HTTP-layer metrics with business metrics without logging sensitive SOAP payloads:

- **Latency:** total SOAP call duration, p50/p95/p99, and timeout breakdown by stage where data is available.
- **Pool:** total leased, pending, available, per-route and global limits; track connection wait rates.
- **Outcomes:** success, SOAP Fault, non-SOAP HTTP error, transport exception, retry count, and final transaction state.
- **Resources:** waiting threads, sockets, CPU, TLS handshakes, gateway-closed connections, and proxy/certificate errors.

With Apache HttpClient 5, `PoolingHttpClientConnectionManager#getTotalStats()` reports pool counts such as leased, pending, and available. If exporting these to Micrometer, hold a reference to the connection manager in a component with a clear lifecycle; avoid creating a second pool just to read metrics.

### Minimum Test Suite

| Scenario | How to Trigger | Expected Result |
|---|---|---|
| Normal SOAP | Stub server returns a schema-valid envelope | Clean JAXB unmarshaling, proper `SOAPAction` and content type |
| SOAP Fault | Stub returns a Fault matching the SOAP version | Client identifies the fault per contract without mistaking it for a timeout |
| Slow connect | Connect to a test harness inducing connect delay | Connect failure within configured bound; metric classified accurately |
| Slow response | Stub holds request and streams data slowly | Response/read timeout triggers |
| Pool exhaustion | Low per-route limit with high concurrent request burst | Excess requests wait and fail on `connectionRequestTimeout`; connections stay within limit |
| Connection reuse | Multiple sequential requests to the same host | Pool reuses connections when server honors keep-alive |
| Stale connection | Gateway closes idle socket, then client sends again | Client recovers gracefully without prolonged error streaks |
| TLS/mTLS/proxy | Test with production-like CA, client certificate, and proxy | Handshake, authentication, and routing succeed |
| Lost response after commit | Stub records request then drops connection | Does not automatically issue a second state-mutating request |

You can use a SOAP mock endpoint, a latency-injecting network proxy, and concurrent load tests to verify. Prioritize **pool saturation**, **network timeouts**, and **SOAP Faults** because they are often lumped into a generic "SOAP call error" bucket in logs.

## 9. Common Migration Pitfalls

**"Increased max total, yet still timing out under heavy traffic."** Check `maxConnPerRoute`, `pending`, and connection hold duration; a busy route may be saturated while total pool capacity looks idle.

**"Switched to HttpClient 5 and it won't compile."** Verify the exact `org.apache.hc.client5.*` and `org.apache.hc.core5.*` packages, Spring-WS version, and sender constructors. Specifically, `SimpleHttpComponents5MessageSender` is only available starting in Spring-WS 4.1.

**"SOAP responses take longer than read timeout."** Response timeout bounds I/O wait, not an end-to-end deadline. Inspect pool wait, connect, TLS, data read time, and retries.

**"Certificate errors after upgrading."** Inspect truststore, hostname verification, TLS algorithms, and mTLS config in the new HttpClient; never accept all certificates to bypass errors.

**"Duplicate transactions appear after timeouts."** Audit retries in the HTTP client, application layer, message brokers, and jobs; implement idempotency/reconciliation per partner contract.

**"Works fine at startup, fails after sitting idle."** Check keep-alive, load balancer idle timeouts, TTL, stale connection handling, and eviction policy; test after a quiet period with no requests.

## 10. Pre-Production Acceptance Checklist

- [ ] Selected a sender compatible with Spring-WS and HttpClient versions; build has no legacy type errors.
- [ ] SOAP requests/responses, JAXB mappings, `SOAPAction`, headers, SOAP Faults, and required attachments remain WSDL/XSD compatible.
- [ ] Defined and verified `connectionRequestTimeout`, `connectTimeout`, response/read timeout, and overall business-layer deadlines where needed.
- [ ] Measured and tuned `maxConnTotal` and `maxConnPerRoute` against real load and partner limits.
- [ ] HTTP client/pool is shared and closed cleanly on shutdown; no per-request client creation.
- [ ] Proxy, TLS, truststore, mTLS, authentication, and WS-Security verified in a production-equivalent environment.
- [ ] No unsafe automatic retries on operations with side effects; ambiguous transaction outcomes have a resolution flow.
- [ ] Executed Fault, timeout, pool exhaustion, connection reuse, and load tests; metrics/alerts ready to monitor rollout.

### References

- [Spring Web Services: `WebServiceTemplate` and HTTP transport](https://docs.spring.io/spring-ws/docs/current/reference/html/)
- [Spring-WS: `SimpleHttpComponents5MessageSender` API (4.1+)](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/transport/http/SimpleHttpComponents5MessageSender.html)
- [Spring-WS: `HttpComponents5MessageSender` API](https://docs.spring.io/spring-ws/docs/current/api/org/springframework/ws/transport/http/HttpComponents5MessageSender.html)
- [Apache HttpClient 5: Connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html)
- [Apache HttpClient 5: Migration to classic APIs](https://hc.apache.org/httpcomponents-client-5.6.x/migration-guide/migration-to-classic.html)
- [Apache HttpClient 5: `RequestConfig.Builder` API](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html)
