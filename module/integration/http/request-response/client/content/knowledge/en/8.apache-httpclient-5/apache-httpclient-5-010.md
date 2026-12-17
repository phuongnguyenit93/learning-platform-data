# Integrating HttpComponentsClientHttpRequestFactory with Spring

## 1. Context: Spring needs a reliable HTTP transport

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, an application must call external APIs with proper URIs, headers, HTTP methods, authentication, timeouts, controlled retries, connection pooling, observability, and resilience to network faults. This lesson belongs to the **Apache HttpClient 5** chapter and focuses on using **`HttpComponentsClientHttpRequestFactory`** to plug Apache HttpClient 5 into Spring's **synchronous** HTTP clients.

Example: an order-management Spring service calls `https://partner.example.com/orders/{id}`. The partner occasionally responds slowly, returns 429/503, or drops connections abruptly. The application wants to keep using Spring `RestClient` or `RestTemplate` APIs while controlling Apache's connection pool and transport.

After this lesson, you will be able to:

- Explain the role and boundaries of Spring's `ClientHttpRequestFactory` versus Apache's `CloseableHttpClient`.
- Configure Apache HttpClient 5 Classic and wire it into `RestClient` or `RestTemplate`.
- Distinguish **connection wait time**, **connection setup**, and **response wait**, while enforcing an end-to-end deadline.
- Manage client/pool lifecycles, separate HTTP errors from I/O errors, and design safe authentication and retries.
- Distinguish synchronous integration via `HttpComponentsClientHttpRequestFactory` from reactive `WebClient`.
- Test against a real localhost HTTP server, including high concurrency and network faults.

**Version scope:** Code examples use **Java 17+**, **Spring Framework 6.1+** (`RestClient` was introduced in Spring 6.1), and compatible **Apache HttpClient 5.x Classic**. Spring 6.0 provides `RestTemplate` without `RestClient`. Classes in `org.apache.http.*` belong to Apache HttpClient 4.x and do not work with Spring 6's HttpClient 5 integration. Check your dependency/BOM and pinned-version Javadoc before extending configurations.

## 2. Architecture: Spring API on top, Apache transport underneath

```mermaid
flowchart TD
    A[Application / OrderGateway] --> B[Spring RestClient or RestTemplate]
    B --> C[HttpComponentsClientHttpRequestFactory]
    C --> D[Apache CloseableHttpClient 5 Classic]
    D --> E[PoolingHttpClientConnectionManager]
    E --> F[DNS / TCP / TLS / HTTP 1.1]
    F --> G[Partner API]
    G --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
```

**Layer responsibilities:**

| Component | Primary responsibility |
|---|---|
| `RestClient` / `RestTemplate` | Application-level request building, JSON conversion, headers, HTTP error mapping, Spring interceptors/observation. |
| `ClientHttpRequestFactory` | Bridge translating Spring requests into HTTP operations on the underlying client. |
| `HttpComponentsClientHttpRequestFactory` | **Synchronous** adapter from Spring to Apache HttpClient 5 Classic. |
| `CloseableHttpClient` | Executes HTTP exchanges, holds Apache-level redirect, retry, auth/proxy config, and manages I/O. |
| `PoolingHttpClientConnectionManager` | Reuses connections, enforces total/per-route limits, handles connection lease waits. |
| Application | Overall deadline, business retries, circuit breaking, idempotency, concurrency limits, security, metrics. |

`HttpComponentsClientHttpRequestFactory` does not turn a `RestClient` call into non-blocking I/O. `RestClient`/`RestTemplate` use a **blocking** API, and the Apache `CloseableHttpClient` here is also Classic blocking.

**Spring `WebClient` is fundamentally different:** `WebClient` uses the reactive `ClientHttpConnector` interface and does not accept `ClientHttpRequestFactory`. To use Apache with WebClient, pick Apache's **async client** and the reactive connector (`HttpComponentsClientHttpConnector`), never the Classic factory. Details in section 10.

## 3. Dependencies and compatibility requirements

When Spring Boot manages dependencies, let the **Spring Boot BOM** select compatible Spring and Apache versions. In standalone Spring Framework projects, pin compatible versions or use an appropriate BOM.

Example Maven declaration when **a BOM already manages versions**:

```xml
<dependencies>
    <!-- Already included when using an appropriate spring-boot-starter-web -->
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-web</artifactId>
    </dependency>

    <!-- Classic 5.x client, pulling required HttpCore components -->
    <dependency>
        <groupId>org.apache.httpcomponents.client5</groupId>
        <artifactId>httpclient5</artifactId>
    </dependency>
</dependencies>
```

If the project already includes `spring-boot-starter-web`, omit the duplicate `spring-web` entry. When **not using a BOM**, declare explicit compatible versions; the XML above will not resolve without version management.

Key packages:

```text
org.springframework.http.client.HttpComponentsClientHttpRequestFactory
org.springframework.web.client.RestClient
org.springframework.web.client.RestTemplate

org.apache.hc.client5.http.impl.classic.CloseableHttpClient
org.apache.hc.client5.http.impl.classic.HttpClients
org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder
org.apache.hc.client5.http.config.ConnectionConfig
org.apache.hc.client5.http.config.RequestConfig
org.apache.hc.core5.util.Timeout
```

The name `HttpComponentsClientHttpRequestFactory` still says **HttpComponents**, yet in Spring Framework 6 this class targets **Apache HttpClient 5**. Do not pull in legacy HttpClient 4.x dependencies simply because of the class name.

## 4. Standard integration: create the Apache client once, reuse via Spring

### 4.1. Configuring via Spring `@Configuration`

This complete example creates **one connection pool**, **one Apache Classic client**, and **one Spring RestClient** wired together:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
public class PartnerHttpConfiguration {

    @Bean(destroyMethod = "close")
    public CloseableHttpClient partnerApacheHttpClient() {
        var connectionConfig = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(3))
                .build();

        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(connectionConfig)
                .build();

        var requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(2))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    public RestClient partnerRestClient(
            CloseableHttpClient partnerApacheHttpClient) {

        var factory = new HttpComponentsClientHttpRequestFactory(
                partnerApacheHttpClient
        );

        return RestClient.builder()
                .baseUrl("https://partner.example.com")
                .requestFactory(factory)
                .build();
    }
}
```

**Explanation of key design choices:**

1. **`@Bean(destroyMethod = "close")`:** Spring manages and closes the Apache client when the application context stops, releasing the attached connection manager/pool. The factory here is not registered as a second bean owning the client, avoiding duplicate shutdown hooks.
2. **`setMaxConnTotal(100)`:** total pool limit; **`setMaxConnPerRoute(20)`** per-route limit. These are illustrative values, not universal optima.
3. **`setConnectionRequestTimeout(2s)`:** caps time waiting to **borrow a connection from the pool**. Under high concurrency to one route, requests can time out even while the upstream is completely healthy.
4. **`setConnectTimeout(3s)`:** caps establishing a new TCP connection at the Apache layer. Does not guarantee coverage across all DNS/TLS stages or reused connections; verify specifically with proxies/mTLS.
5. **`setResponseTimeout(5s)`:** caps response/I/O wait at the Apache layer per version semantics; **does not mean a 5-second deadline for the whole pipeline, all body reads, and retries**.
6. **`disableAutomaticRetries()`:** demonstrates an explicit, controllable policy: let the **integration/business layer** define retries. If using Apache's internal retries, account for attempt counts and body replay to prevent layered retries.
7. **`disableRedirectHandling()`:** forces the app to handle 3xx responses per partner contract instead of blindly forwarding sensitive headers to unintended hosts.
8. **`requestFactory(factory)`:** ensures this Spring `RestClient` actually uses the configured Apache client. Simply adding the dependency to the classpath does not automatically configure every client with this pool.

**Spring Boot note:** a Boot-provided `RestClient.Builder` carries customizers, observation hooks, and shared settings. To preserve them, inject Boot's `RestClient.Builder` and call `builder.requestFactory(factory)` rather than `RestClient.builder()`. Ensure customizer ordering does not overwrite the request factory afterward.

### 4.2. Why declare clients as beans rather than per request?

**Wrong:**

```java
// Anti-pattern: builds a fresh pool / client on every call.
RestClient callClient = RestClient.builder()
        .requestFactory(new HttpComponentsClientHttpRequestFactory(
                HttpClients.createDefault()))
        .build();
```

This throws away keep-alive benefits, increases TCP/TLS handshakes, spawns many connection managers, and makes resource cleanup hard to control. Reuse `RestClient`/`RestTemplate` and `CloseableHttpClient` beans **shared per upstream/configuration profile**.

Separate **clients per partner** when timeouts, proxies, certificates, security policies, or pool budgets differ. Avoid both “one client per HTTP call” and “one giant pool where no upstream has isolated limits.”

## 5. Calling APIs with Spring RestClient

### 5.1. An adapter separating HTTP statuses from transport errors

This example sets `Authorization` **per request**, decodes JSON via Spring converters, and maps failures into two groups: **server returned an HTTP status** vs. **I/O exchange failed**.

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

public final class PartnerOrderGateway {

    private final RestClient client;

    public PartnerOrderGateway(RestClient client) {
        this.client = client;
    }

    public record OrderDto(String id, String state) {}

    public OrderDto getOrder(String orderId, String accessToken) {
        try {
            return client.get()
                    .uri("/orders/{id}", orderId)
                    .header(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
                    .headers(headers -> headers.setBearerAuth(accessToken))
                    .retrieve()
                    .body(OrderDto.class);

        } catch (RestClientResponseException e) {
            // retrieve() throws on 4xx/5xx by default.
            throw new PartnerHttpStatusException(
                    e.getStatusCode().value(), e);
        } catch (ResourceAccessException e) {
            // I/O failures like connect, timeout, reset, or TLS
            // are typically wrapped by Spring in ResourceAccessException.
            throw new PartnerTransportException(e);
        }
    }

    public static final class PartnerHttpStatusException
            extends RuntimeException {
        private final int status;

        public PartnerHttpStatusException(int status, Throwable cause) {
            super("Partner returned HTTP " + status, cause);
            this.status = status;
        }

        public int status() {
            return status;
        }
    }

    public static final class PartnerTransportException
            extends RuntimeException {
        public PartnerTransportException(Throwable cause) {
            super("Partner transport failed", cause);
        }
    }
}
```

**Key points to remember:**

- `retrieve()` in `RestClient` applies **default status handling**: 4xx/5xx responses normally raise `RestClientResponseException` subtypes. This **differs** from calling Apache/JDK transports directly, where 404/503 are normal responses carrying a status.
- Never log `e.getResponseBodyAsString()` verbatim: error bodies can contain PII or secrets. If diagnostics are needed, bound size and redact sensitive fields.
- `ResourceAccessException` typically wraps an `IOException` in its `cause` chain. Preserve the cause to distinguish connect timeouts, socket resets, DNS errors, and TLS failures. Never map every transport error to HTTP 503.
- `body(OrderDto.class)` can return `null` when the server omits a body (such as HTTP 204); handle absent bodies per business contract.
- Bearer tokens must come from a secure auth provider; validate allowed URIs/hosts so tokens are never sent to untrusted addresses.

### 5.2. Want full control over every status? Use `exchange()`

Sometimes an API legitimately returns 404 for “order does not exist yet,” and the app wants `Optional.empty()` rather than an exception. `RestClient.exchange(...)` lets you inspect status and handle responses inside a callback. **Default `retrieve()` status handlers do not run on the `exchange()` path**.

Illustrative snippet:

```java
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.web.client.RestClient;

Optional<String> result = client.get()
        .uri("/orders/{id}", orderId)
        .exchange((request, response) -> {
            if (response.getStatusCode() == HttpStatus.NOT_FOUND) {
                return Optional.empty();
            }
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IllegalStateException(
                        "Unexpected status " + response.getStatusCode());
            }
            return Optional.of("Found");
        });
```

Here, the callback intentionally illustrates **status branching** without parsing a body. When returning data, read/decode the body **inside the callback** using appropriate response types and converters. Never hold onto `response.getBody()` to read after the callback exits, because Spring manages response lifecycle.

`exchange()` fits cases requiring complete control over status and body. For typical endpoints, `retrieve()` with clean error mapping is shorter and less error-prone.

## 6. Integrating with RestTemplate in legacy systems

`RestTemplate` also uses `ClientHttpRequestFactory`, allowing you to upgrade transport to Apache HttpClient 5 without rewriting every REST call site:

```java
import java.util.List;

import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

public final class LegacyPartnerClient {

    private final RestTemplate restTemplate;

    public LegacyPartnerClient(CloseableHttpClient apacheClient) {
        var factory = new HttpComponentsClientHttpRequestFactory(
                apacheClient);
        this.restTemplate = new RestTemplate(factory);
    }

    public String getOrderJson(String id, String token) {
        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(token);

        var entity = new HttpEntity<Void>(headers);

        ResponseEntity<String> response = restTemplate.exchange(
                "https://partner.example.com/orders/{id}",
                HttpMethod.GET,
                entity,
                String.class,
                id
        );

        return response.getBody();
    }
}
```

The Apache client comes from a Spring-managed bean—**never recreate or close it inside each method**. `RestTemplate` uses `ResponseErrorHandler` for status checks; by default, 4xx/5xx throw `HttpClientErrorException` or `HttpServerErrorException`, while I/O failures throw `ResourceAccessException`.

Keep the names straight:

- **Apache `HttpClient`:** underlying HTTP transport.
- **Spring `RestClient`:** modern synchronous application-level facade replacing `RestTemplate`.
- **Spring `RestTemplate`:** traditional synchronous API still common in existing codebases.
- **Spring `WebClient`:** reactive API built on completely different connectors.

## 7. Timeouts and connection pool: what the factory lets you control

### 7.1. Three independent timeout checkpoints

```mermaid
sequenceDiagram
    participant S as Spring RestClient
    participant P as Apache Pool
    participant U as Upstream
    S->>P: Request connection for route
    Note over S,P: connectionRequestTimeout
    P->>U: If needed, TCP connect
    Note over P,U: connectTimeout
    S->>U: Send HTTP request
    U-->>S: Headers and body
    Note over S,U: responseTimeout / I-O
```

| Parameter | Where set in example | Primary bound | Not guaranteed |
|---|---|---|---|
| Wait for connection from pool | `RequestConfig.connectionRequestTimeout` | Lease wait when pool is busy | Total HTTP call duration |
| New connection | `ConnectionConfig.connectTimeout` | TCP connect to server/proxy | Total DNS/TLS/request/retry duration |
| Response / I/O wait | `RequestConfig.responseTimeout` | Apache response wait, per socket/client semantics | End-to-end deadline |
| Business deadline | Service/orchestration layer | Total time across all attempts and body reads | Not created automatically by setting the three timeouts above |

Suppose a call must complete within **2 seconds**, yet spends 1 second waiting for the pool, 1 second connecting, and 2 seconds waiting for the response. No individual timeout fired, yet **the SLO is breached**. Manage an **end-to-end deadline** at the application layer, allocate budgets per attempt, and stop retrying when budget runs out.

In some Spring versions, timeouts set on `HttpComponentsClientHttpRequestFactory` interact with or override Apache's `RequestConfig`. Pick one intentional configuration source and verify with tests. Our example uses **Apache RequestConfig and ConnectionConfig** so scopes stay explicit, avoiding overlapping timeouts on the factory.

**TLS handshake:** Never assume `connectTimeout` always bounds the entire SSL handshake. Apache HttpClient 5 exposes separate TLS/socket configuration depending on version; test slow handshakes explicitly when using mTLS or proxies.

### 7.2. What does pool saturation look like?

With `setMaxConnPerRoute(20)`, 100 concurrent requests to the same route in Classic HTTP/1.1 cause many requests to **wait for a connection**, even if the server processes quickly. With `connectionRequestTimeout` at 2 seconds, some requests fail due to **lack of free connections in the pool**.

Distinguish:

- **Pool too small:** lease wait rises; upstream may not be slow.
- **Slow upstream:** connections stay occupied longer, filling the pool.
- **Response leaks:** connections never return to the pool, stalling traffic over time.
- **Limits set too high:** excessive sockets, threads, and load flood the upstream, worsening outages.

**A pool is not a global work limiter.** Bound total active or queued calls per upstream at the application layer using bulkheads/concurrency limits where needed. Pool acquisition timeouts are a diagnostic signal—do not retry endlessly to “get past” the pool.

### 7.3. Response bodies and connection lifecycles

With standard `retrieve().body(...)` or `RestTemplate.exchange(...)`, Spring reads and closes the response within its pipeline. Still, custom streaming or `exchange` callbacks create risks if streams escape the callback lifecycle.

Rules:

1. Create client and pool **once**; never instantiate per HTTP call.
2. Responses must be **consumed or closed**; never forget bodies on error status branches.
3. Large downloads must stream with size limits rather than unbounded `byte[]` or `String` buffering.
4. Close the client on shutdown, not per call; avoid ambiguous multi-bean pool closing.
5. If a connection manager is **shared** across multiple Apache clients, clearly designate who closes the manager (`setConnectionManagerShared(...)` and corresponding lifecycle).

## 8. Error handling and retries across the Spring–Apache boundary

| Real-world case | Where detected / symptom | Handling approach |
|---|---|---|
| 200 + valid JSON | `RestClient.retrieve().body(...)` | Parse and validate data contract. |
| 204 No Content | Spring may return `null` body | Handle empty body per API contract. |
| 400/404/409 | `RestClientResponseException` by default | Classify caller/business error; typically do not retry. |
| 401/403 | HTTP status in Spring | Check token/scopes; refresh token per bounded policy, no infinite loop. |
| 429 or 503 | HTTP status, possibly with `Retry-After` | Bounded retry honoring `Retry-After` if safe and within deadline. |
| TCP reset/DNS failure/proxy reject | `ResourceAccessException` with I/O cause | Classify transport failure; conditional retry only when safe. |
| Pool lease wait expired | Cause from Apache pool/timeout | Monitor pool saturation; tune concurrency/pool. |
| Invalid TLS certificate | SSL/TLS error in cause chain | Fix truststore/mTLS; never disable certificate validation. |

**Never rely on one catch-all block.** HTTP 503 already delivered a response; read timeouts or connect errors occurred before/during communication. Catching `RestClientException` and turning everything into “upstream 500” destroys vital diagnostic signals.

### 8.1. Choosing one owner for retries

Along `Spring → factory → Apache`, retries can live at **multiple layers**: Apache execution/retry strategy, Spring Retry/Resilience4j, or a custom gateway. If each layer retries three times, actual attempts explode and deadlines blow out.

Assign one clear owner for retry policy. For instance, keep retries in the **service layer** (with Apache automatic retries disabled as in section 4):

- Retry transient errors via an allowlist—typically 429/502/503/504 or select connection errors—never every exception.
- Retry only **idempotent** methods/operations. An order-creating POST may have succeeded on the server before the response dropped; require a server-enforced idempotency key or reconciliation check.
- Cap **total attempts** (including initial send), apply exponential backoff + jitter, honor `Retry-After`, and respect the overall deadline.
- On cancellation or thread interruption, stop retrying per policy instead of swallowing broad exceptions and continuing.
- Log attempt count, retry reason, and final outcome without logging sensitive headers/tokens.

Decision example: a GET has a 3-second deadline and receives 503 with `Retry-After: 5` on attempt 1. **Do not wait and retry**, because the requested wait exceeds remaining budget.

### 8.2. Is the request body replayable?

For uploads via `RestClient`/`RestTemplate` and Apache, large or streamed bodies may **not be replayable verbatim**. Even if a POST has an idempotency key, the client still needs a mechanism to regenerate the body alongside server-side idempotency support. Never assume every request can retry merely because an interceptor wraps it.

## 9. Security and observability when pairing Spring with Apache

### 9.1. Authentication, URIs, TLS, and redirects

- Use **HTTPS** with standard certificate and hostname verification; for custom truststores or mTLS, configure TLS on the Apache client/connection manager for your version. **Never use trust-all certificates** in production.
- Attach bearer tokens **per request** or via scoped providers, such as `headers.setBearerAuth(token)`. Never place tokens in query strings or URLs.
- Enforce base URL/host allowlists and encode path/query parameters properly via URI builders. Never let user input dictate hostnames and leak `Authorization` headers to arbitrary servers (SSRF or token leakage).
- Allow redirects only when partner contracts require them, especially with `Authorization`, cookies, and bodies. Our configuration example disables automatic redirects.
- Through corporate proxies, test both CONNECT/TLS and proxy auth; do not assume direct-connection timeouts behave identically via a proxy.

### 9.2. Observability requires both Spring and Apache

Spring provides interceptors and observation/metrics/tracing; Apache offers transport- and pool-level visibility. The two layers complement each other.

```mermaid
flowchart LR
    A[OrderGateway] --> B[Spring Observation / tracing]
    B --> C[RestClient]
    C --> D[Apache connection pool]
    D --> E[Upstream]
    D -.-> F[Pool metrics]
    C -.-> G[HTTP status and I/O errors]
    B -.-> H[Latency / trace span]
```

Key signals to collect:

| Signal | Purpose |
|---|---|
| `upstream`, method, endpoint template, status | Partner error rates without high cardinality. |
| p50/p95/p99 HTTP call duration | Detects slow upstreams and long latency tails. |
| Pool leased/available/pending connections | Separates pool saturation from slow upstream responses. |
| Connect, response timeout, and lease timeout errors | Pinpoints failure phase before deciding retries. |
| Attempt count, retry reason, final outcome | Detects retry storms and ineffective policies. |
| Correlation ID / trace context | Correlates outbound calls with inbound requests and downstream logs. |

Spring Boot wires Observation/Micrometer when matching dependencies and config are present; **calling `RestClient.builder()` manually does not guarantee automatic tracing**. In Boot, prefer injecting the container-configured builder and verify emitted spans/metrics via tests or runtime checks.

**Never log** bearer tokens, `Cookie`, passwords, private keys, sensitive request/response bodies, or URL queries containing secrets. Never enable full wire logging in production without strict redaction and access controls.

## 10. Boundary with Spring WebClient and HTTP/2

`HttpComponentsClientHttpRequestFactory` integrates only with **Spring's synchronous HTTP clients**. Do not pass it to `WebClient`, which uses `ClientHttpConnector` and reactive streams.

| Spring API | Model | Compatible Apache transport |
|---|---|---|
| `RestTemplate` | Blocking | `HttpComponentsClientHttpRequestFactory` + Apache Classic |
| `RestClient` | Blocking | `HttpComponentsClientHttpRequestFactory` + Apache Classic |
| `WebClient` | Reactive | `HttpComponentsClientHttpConnector` + Apache **Async**, or common Reactor Netty default |

Conceptual reactive integration, **distinct** from the Apache Classic bean:

```java
import org.apache.hc.client5.http.impl.async.CloseableHttpAsyncClient;
import org.apache.hc.client5.http.impl.async.HttpAsyncClients;
import org.springframework.http.client.reactive.HttpComponentsClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

CloseableHttpAsyncClient asyncClient = HttpAsyncClients.createDefault();
asyncClient.start(); // Must manage closing on application shutdown.

WebClient webClient = WebClient.builder()
        .clientConnector(new HttpComponentsClientHttpConnector(asyncClient))
        .baseUrl("https://partner.example.com")
        .build();
```

This snippet illustrates the API when compatible Spring WebFlux/Apache async dependencies are present, not a complete production config: manage the async client as a lifecycle bean with pools, timeouts, TLS, metrics, cancellation, and backpressure.

**HTTP/2:** Apache **Classic** in our examples mainly speaks HTTP/1.1; Apache HttpClient 5's HTTP/2 capabilities belong to the async stack and matching protocol settings. Never assume plugging `HttpComponentsClientHttpRequestFactory` into `RestClient` automatically enables HTTP/2 multiplexing.

If the architecture uses blocking calls on virtual threads, `RestClient` remains viable with explicit concurrency and pool limits. For end-to-end reactive pipelines, evaluate `WebClient` and its connectors under the async model.

## 11. Integration testing to verify real transport behavior

Two distinct testing tiers apply:

1. **Unit/client API tests:** Spring's `MockRestServiceServer` verifies request construction, headers, and mocked status mapping. Because it intercepts at the mock factory, it **bypasses the Apache network stack** and **proves nothing about Apache pooling, timeouts, or TLS**.
2. **Real HTTP integration tests:** Run WireMock, MockWebServer, or `com.sun.net.httpserver.HttpServer` on localhost and send real traffic through `HttpComponentsClientHttpRequestFactory`. Only this tier exercises connects, reads, pooling, and socket closure.

Recommended test suite:

| Test scenario | What to verify |
|---|---|
| 200 JSON and empty 204 | Clean deserialization, no errors on missing body. |
| 400/404/429/503 with or without `Retry-After` | Proper Spring status handling; not treated as I/O error; policy-compliant retries. |
| Server delays headers or dribbles body chunks | Actual phase timeouts, overall deadline, and cleanup. |
| Server drops socket mid-body | Transport exception preserves cause; partial payload not returned as success. |
| 50–100 concurrent requests on one route | Leased/pending counts, pool wait timeouts, p95/p99 latency, concurrency limits. |
| Multiple hosts, one host slow | Per-route isolation limits impact; app bulkheads prevent starvation. |
| Proxy/TLS handshake failures | TLS validation stays enforced; certificate errors not retried indefinitely. |
| Shutdown mid-flight | Apache client/pool closes cleanly without leaking sockets or threads. |
| Redirect to unknown host with `Authorization` | Tokens are not leaked outside allowlisted hosts. |
| POST succeeds server-side, response lost | No duplicate side-effecting retries when idempotency is absent. |

### 11.1. Verifying the request factory is actually wired

When debugging a Spring project, verify:

- The exact `RestClient` injected into the gateway is the bean built with `requestFactory(factory)`.
- `HttpComponentsClientHttpRequestFactory` wraps the configured `CloseableHttpClient` rather than another bean using default transport.
- Critical timeouts and pool limits are observed empirically against slow and concurrent test servers, not merely assumed from method names.
- When using Spring Boot builder customizers, check the resulting request factory after all customizers run.

An integration test should observe measurable differences between a tiny pool and a larger pool, as well as pool lease timeouts. If behavior never changes, the test may not be hitting the Apache layer as intended.

## 12. Practical scenario: designing a gateway for two partners

**Requirements:** A Spring service calls:

- **Orders API:** JSON GET/POST, target p95 under 700 ms, up to 30 concurrent active calls, idempotency key supported on POST.
- **Reports API:** large file downloads, typically completing in tens of seconds; max 5 concurrent downloads.
- The application must keep slow downloads from exhausting connections meant for orders and prevent network glitches from causing retry storms.

**Exercise:**

1. Design **two HTTP client/pool groups** or explicit per-route limits and bulkheads; explain why raising `setMaxConnTotal` alone is insufficient.
2. Create `CloseableHttpClient` and `RestClient` beans for Orders via `HttpComponentsClientHttpRequestFactory` with appropriate lease, connect, and response timeouts.
3. Build a dedicated client or streaming/download mechanism for Reports; cap disk usage and clean up temp files on failed downloads.
4. Map 404/429/503 statuses and connection errors into distinct application exceptions; ensure `Authorization` is never logged.
5. Test 100 concurrent Orders GETs alongside 5 long-running downloads; measure pool pending, p95, timeout rate, and retries.
6. Explain how to enforce a business deadline for GETs and idempotency keys for POSTs, retrying only when safe and within budget.
7. Verify Spring lifecycle: shutdown closes clients/pools, with no manager owned twice.

**Success criteria:** uses the proper Apache 5 factory; reuses pools; separates HTTP statuses from transport errors; avoids layered retries; exports metrics; tests prove one slow upstream does not stall the entire HTTP client.

## 13. Common mistakes

- **Using Apache HttpClient 4.x with Spring 6:** wrong `org.apache.http.*` packages, incompatible with factories expecting client 5.x.
- **Assuming adding `httpclient5` is enough:** forgetting to configure `requestFactory` or verify the live bean actually uses the expected transport.
- **Creating a client/pool per request:** breaks connection reuse, leaks resources, and inflates handshakes and latency.
- **Treating `responseTimeout` as an end-to-end deadline:** ignores pool wait, DNS/TLS, body reads, and multiple retries.
- **Raising pool limits endlessly on timeouts:** shifts overload onto upstream; measure pending/leased and enforce concurrency caps instead.
- **Retrying in both Apache and Spring:** yields unpredictable attempt counts, longer latency, and side-effect risks.
- **Treating HTTP 503 as a transport exception:** loses status/`Retry-After` and leads to inaccurate retry policies.
- **Passing the Classic factory to WebClient:** wrong interface; `WebClient` requires `ClientHttpConnector`.
- **Logging full requests/responses for debugging:** leaks `Authorization`, cookies, and PII while bloating logs.
- **Testing only with `MockRestServiceServer`:** fails to verify sockets, pooling, connection wait timeouts, or TLS.

## 14. Summary and self-check questions

- `HttpComponentsClientHttpRequestFactory` is a **synchronous adapter** connecting Spring `RestClient`/`RestTemplate` to Apache HttpClient 5 **Classic**.
- Sharing configured Apache clients/pools controls **total/per-route max connections**, lease wait, connect, and response timeouts; none of these replace a business deadline.
- `RestClient.retrieve()` classifies 4xx/5xx into Spring exceptions by default; I/O errors surface on a separate exception path. Retry design must preserve that boundary.
- Apache client, body, TLS, `Authorization`, metrics, and real-network testing lifecycles determine integration reliability.
- Reactive `WebClient` requires a separate connector/async client and cannot take `HttpComponentsClientHttpRequestFactory` directly.

**Self-check:** Why can `connectionRequestTimeout` still happen when the upstream is healthy? Where do you verify that `RestClient` truly uses Apache HttpClient 5? Why is a `503` with `Retry-After` different from a socket reset? Why does a passing `MockRestServiceServer` test not prove connection pooling works? If you can explain all four clearly, you have mastered the core of Spring–Apache integration.
