# Inventorying Transport, Converter, Error, and Observability Behavior You Depend On

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, migrating from one HTTP client to another library can change many behaviors even when the API calling code looks almost identical. JDK HttpClient, Spring RestClient, RestTemplate, WebClient, Apache HttpClient, OkHttp, and OpenFeign differ in request execution, connection management, timeouts, redirects, TLS, proxy, serialization, response buffering, exception mapping, retries, and telemetry.

This lesson belongs to the **Client Migration** chapter and focuses on **inventorying transport, converter, error, and observability behavior you depend on**. The goal is to build an evidence-backed picture of the current client before replacing it: who creates requests, which engine requests go through, which converter produces/reads the body, which statuses become results or exceptions, where timeouts/retries actually live, how pool/TLS/proxy/auth are configured, and which metrics/logs/traces are in use.

Examples and terminology are based on Java 17+, Jackson, Spring Framework 6.1+ (RestClient), Spring Boot 3.x, JDK HttpClient, Apache HttpClient 5, OkHttp, and Reactor Netty. Specific APIs must match the versions in your project.

> **Principle:** Migration starts from **running behavior**, not from library names or equivalent APIs. Inventory source code, the dependency graph, configuration, runtime wiring, and test evidence. Anything unrecorded easily becomes a regression when the new adapter is deployed to production.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Build an inventory of outbound HTTP clients and call sites in a module.
2. Identify the actual HTTP engine/request factory/connector at runtime.
3. Distinguish a Spring client facade from the underlying transport implementation.
4. Inventory request construction: URI, method, query, headers, body, charset, and content encoding.
5. Identify which converter/codec serializes and deserializes each media type.
6. Document response buffering, streaming, limits, and resource lifecycle.
7. Classify status codes, exception types, error bodies, and business mappings.
8. Verify where connect/read/response/call timeouts and deadlines are actually enforced.
9. Detect retries/redirects/auth refreshes that can increase the number of wire requests.
10. Inventory connection pool, keep-alive, HTTP/2, proxy, TLS, and DNS behavior.
11. Trace observability: metrics, tracing, logging, correlation, and error tags.
12. Distinguish default configuration, auto-configuration, custom beans, and per-request overrides.
13. Write a behavioral contract matrix that can run against both the old and new implementations.
14. Capture a baseline for latency, allocations, request count, and error rate before migration.
15. Identify gaps, risks, and additional test conditions needed before rollout.

## 2. Why Must You Inventory Before Replacing an HTTP Client?

A code snippet:

~~~java
OrderView order = restClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .body(OrderView.class);
~~~

looks simple, yet it may depend on:

- A builder customized by Spring Boot.
- A `ClientHttpRequestFactory` backed by Apache HttpClient 5.
- A connection pool with per-route and total connection limits.
- An interceptor attaching a Bearer token, correlation ID, and tenant.
- A Jackson converter with registered modules/timezone/unknown-field policy.
- An error handler converting 404 into an empty result.
- A response transparently decompressed when `Content-Encoding: gzip` is present.
- An observation interceptor producing Micrometer metrics and tracing spans.
- A retry decorator retrying GET on 503.
- A proxy/TLS truststore injected from the deployment environment.

If a migration creates a new `RestClient` using the default JDK request factory, business code still compiles, yet these behaviors may disappear.

### 2.1. Common Regressions

| Missed Behavior | Possible Consequence |
| --- | --- |
| Request factory/connector | Loss of pooling, changed HTTP protocol or connection reuse |
| Timeout semantics | Requests hang longer or are cancelled prematurely |
| Converter order | Different JSON/XML/body mapping |
| Charset | Unicode characters decoded incorrectly |
| Status mapping | 404/409/429 turn into different errors |
| Retry | Missing sends or duplicated side effects |
| Redirect/auth | Credentials sent to the wrong host or not refreshed |
| TLS/proxy | Production connections fail |
| Compression | Body not decoded or decoded twice |
| Buffering/streaming | Increased heap usage or connections held longer |
| Metrics/traces | Dashboards lose data or miscount requests |
| Error body handling | PII/secret leakage or loss of diagnostic information |

### 2.2. An Inventory Is Not a Dependency List

Simply listing `spring-web` and `httpclient5` in the build file is not enough. You need to answer:

- Which class creates the client?
- Which bean is injected into the call site?
- Which request factory/connector is selected?
- Which configuration wins when multiple sources exist?
- Which client is used for which upstream?
- How many HTTP requests can one logical operation emit?
- Which converter transforms the response into an object?
- Which exception does the caller actually receive?
- Which metrics/traces are emitted at runtime?

## 3. Inventory Scope: From Call Site to the Wire

~~~mermaid
flowchart TD
    A["Application use case / adapter"] --> B["HTTP facade: RestClient / WebClient / Feign / JDK"]
    B --> C["Interceptors / filters: auth, correlation, retry, observation"]
    C --> D["Request factory / connector"]
    D --> E["HTTP engine: JDK / Apache HC5 / OkHttp / Reactor Netty"]
    E --> F["TLS / proxy / DNS / pool"]
    F --> G["Network + upstream"]
    G --> H["Response body"]
    H --> I["Decompression / buffering"]
    I --> J["Converter / codec / mapper"]
    J --> K["Application result or error"]
    C -.-> O["Metrics / traces / logs"]
    K -.-> O
~~~

The inventory should document each layer and the relationships between them. A Spring `RestClient` can be a facade; it does not reveal the HTTP engine unless you inspect the request factory. A `WebClient` may use Reactor Netty, Jetty, or another connector depending on configuration.

## 4. Step 1: Find All Outbound HTTP Call Sites

Start with call sites and client creation locations:

- `RestClient.builder()`, `RestClient.create()`.
- `RestTemplateBuilder`, `new RestTemplate()`.
- `WebClient.builder()`, `WebClient.create()`.
- `HttpClient.newHttpClient()`, `HttpClient.newBuilder()`.
- `HttpClients.custom()`, `PoolingHttpClientConnectionManager`.
- `OkHttpClient.Builder`.
- `Feign.builder()`, `@FeignClient`.
- Spring `HttpServiceProxyFactory`, `RestClientAdapter`, `WebClientAdapter`.
- Custom wrappers, gateway interfaces, generated SDKs, and vendor clients.

Then trace how instances are injected into services, controllers, scheduled jobs, and message consumers.

### 4.1. Inventory by Logical Downstream

Do not group solely by library. Group by **downstream system** and **operation**:

| Downstream | Operation | Client Bean | Call Site | Method/Path |
| --- | --- | --- | --- | --- |
| Orders Partner | Find order | ordersRestClient | OrdersAdapter | GET /v1/orders/{id} |
| Orders Partner | Create order | ordersRestClient | OrdersAdapter | POST /v1/orders |
| Identity Provider | Fetch token | identityClient | TokenProvider | POST /oauth/token |
| Catalog Partner | Stream catalog | catalogWebClient | CatalogAdapter | GET /v2/catalog/stream |

One downstream may have multiple clients due to different auth audiences, proxies, TLS trust, pools, or timeouts. Do not merge them into a single shared client if trust boundaries differ.

### 4.2. Client Instances Differ from Request Counts

A singleton bean can send millions of requests. A single service call can generate multiple HTTP requests due to:

- Token acquisition/refresh.
- Redirects.
- Pagination.
- Retries.
- Polling.
- Follow-up lookups.
- Multipart upload chunks.

The inventory should record logical operation count and wire request count separately when metrics are available. If not yet measured, mark as unknown; do not fill in assumed numbers.

## 5. Step 2: Identify the Actual Running HTTP Engine

### 5.1. Spring RestTemplate

`RestTemplate` uses a `ClientHttpRequestFactory`. Implementations may include:

- `SimpleClientHttpRequestFactory` (JDK URLConnection-based).
- `JdkClientHttpRequestFactory` (JDK HttpClient).
- `HttpComponentsClientHttpRequestFactory` (Apache HttpComponents).
- Another request factory provided by the project.

`RestTemplate` is an API facade; merely seeing `RestTemplate` in a service does not determine pooling, TLS, redirects, or HTTP protocol.

### 5.2. Spring RestClient

`RestClient` (Spring Framework 6.1+) is also based on the request factory abstraction. It can use JDK, Apache HttpClient 5, or another factory. Inventory:

- Which builder the bean is created from.
- Whether Boot customizers are applied to the builder.
- Whether `requestFactory(...)` is set in multiple places.
- Whether any interceptors/initializers/default headers are added.
- Whether the builder is built early or creates a separate instance inside a method.

### 5.3. Spring WebClient

`WebClient` uses a `ClientHttpConnector`, commonly Reactor Netty in Spring Boot WebFlux, though another connector can be configured.

Record:

- Actual connector class.
- Reactor Netty version and `ConnectionProvider`.
- Whether event loops/resources are shared or dedicated.
- `ExchangeFilterFunction` order.
- `ExchangeStrategies`/codecs.
- `maxInMemorySize`.
- Compression, redirect, and TLS configuration.
- Retry operators in the reactive chain.

Do not assume every `WebClient` runs on Reactor Netty.

### 5.4. JDK HttpClient

JDK `java.net.http.HttpClient` can be created directly or used underneath a Spring request factory. Record:

- `version(HTTP_1_1/HTTP_2)` preference.
- `connectTimeout`.
- `followRedirects`.
- `proxy`.
- `sslContext`/`sslParameters`.
- `executor`.
- Cookie handler/authenticator if present.
- `BodyHandlers`/`BodyPublishers`.
- Client reuse and lifecycle.

### 5.5. Apache HttpClient 5, OkHttp, Feign

For Apache HC5, inventory `CloseableHttpClient`, connection manager, pool limits, eviction, TTL, keep-alive, socket/response timeouts, and retry strategy.

For OkHttp, record `ConnectionPool`, dispatcher limits, call/read/write/connect timeouts, interceptors, event listener, redirects, and TLS configuration.

For Feign, record the actual `Client` implementation, encoder/decoder, contract, error decoder, retryer, request interceptors, options/timeouts, and load-balancer integration. `@FeignClient` is not enough to infer the engine.

### 5.6. Runtime Identification Table

| Facade/API | Component to Inspect | Evidence |
| --- | --- | --- |
| RestTemplate | `getRequestFactory()` | Runtime class/config |
| RestClient | Builder/request factory bean | Bean configuration + test |
| WebClient | `ClientHttpConnector` | Builder/connector wiring |
| JDK HttpClient | `HttpClient` builder | Construction/configuration |
| Feign | `Client`, `Encoder`, `Decoder` | Context bean/runtime wiring |
| OkHttp | `OkHttpClient` | Builder/pool/dispatcher |
| Apache HC5 | `CloseableHttpClient` + manager | Pool/config beans |

If possible, verify using startup diagnostics/test assertions in a non-production environment. Source code shows intended wiring; runtime evidence confirms which bean is actually selected.

## 6. Step 3: Inventory Transport Behavior

### 6.1. HTTP Version and Protocol

Record:

- Whether HTTP/1.1 or HTTP/2 is preferred/negotiated.
- Whether HTTP/2 has multiplexing and stream limits.
- Whether there is fallback to HTTP/1.1.
- Whether the upstream, proxy, and load balancer support that protocol.
- How header normalization/case and framing differ.

Do not assume an `HTTP_2` setting guarantees connections actually use HTTP/2; ALPN/TLS/upstream negotiation can result in fallback. Measure/record the actual protocol on a test server or appropriate telemetry.

### 6.2. Connection Pooling and Reuse

Inventory:

- Total max connections.
- Per-route/per-host limits.
- Max idle connections.
- Idle eviction/keep-alive duration.
- Connection TTL.
- Pending acquire queue/timeout.
- HTTP/2 max concurrent streams.
- DNS cache/connection lifetime.
- Pool sharing per downstream or application-wide.
- Shutdown/close lifecycle.

Creating a new client per request can break connection reuse and increase TCP/TLS handshakes. Sharing one pool across all upstreams can cause noisy-neighbor issues or send credentials across trust boundaries.

### 6.3. DNS, Proxy, and Routing

Record DNS resolver/cache TTL, proxy host/port, bypass rules, proxy auth, `CONNECT` tunneling for HTTPS, service discovery/load balancer, host allowlist, and egress policy.

Changing the HTTP engine can change how system proxy properties or DNS are read. Testing through a proxy/TLS requires an appropriate loopback/integration environment; it cannot be inferred from unit tests with request matching.

### 6.4. Redirects

Document clearly:

- Whether redirects are followed and max redirects.
- Whether 301/302/303 change POST to GET under client semantics.
- Whether 307/308 replay the body.
- Whether Authorization/cookies are forwarded to another host.
- Whether redirects count toward logical request metrics/retry count.

Redirects can cause a single operation to send additional requests and introduce credential leakage risks. Test different hosts and assert credential scope; do not just check the final URL.

## 7. Step 4: Inventory Request Construction

Create a request contract per operation:

| Attribute | What to Record |
| --- | --- |
| Scheme/host/port | Base URL, is HTTPS required? |
| Path | Template and encoding rules |
| Query | Required/optional, repeated keys, ordering if signed |
| Method | GET/POST/PUT/PATCH/DELETE |
| Accept | Media types and quality |
| Content-Type | JSON, form, multipart, binary |
| Charset | UTF-8 or another contract |
| Auth | Bearer/basic/mTLS/API key |
| Correlation | Trace/correlation/tenant headers |
| Idempotency | Header, key lifetime, scope |
| Body | DTO/schema/size/streaming |
| Content-Encoding | gzip/identity/other |
| Conditional headers | ETag, If-Match, If-None-Match |
| Custom headers | Partner contract, defaults and overrides |

### 7.1. URI Construction and Encoding

Check that path variables are encoded as path segments and query parameters are encoded as query values. Avoid arbitrary string concatenation when IDs contain `/`, `?`, `%`, spaces, or Unicode.

If the URI is digitally signed (canonical request), inventory query parameter order/normalization, percent-encoding, header canonicalization, body hash, charset, and newline behavior. Two clients can produce semantically equivalent URLs with different raw bytes, causing signature validation to fail.

### 7.2. Header Precedence

Record header sources and override order:

1. Client default headers.
2. Request-specific headers.
3. Interceptor/filter.
4. Auth mechanism.
5. HTTP engine-generated headers.

Especially for `Authorization`, `Host`, `Content-Length`, `Accept-Encoding`, and correlation headers, you must know which layer has the final say. Do not automatically forward all incoming headers from the browser/controller to a partner.

### 7.3. Request Body Replayability

Record the body source:

- Immutable DTO re-serialized on each attempt.
- `byte[]`/`String`.
- File/path.
- One-shot `InputStream`.
- `Publisher`/`Flux`.
- Multipart parts.
- Streaming upload.

Retries/redirects are only safe when the body can be replayed properly. For files, check file lifecycle and checksums. For a one-shot `InputStream`, one attempt can consume the body and cause the next attempt to send an empty body.

## 8. Step 5: Inventory Converters and Codecs

Converters determine the representation between application objects and HTTP bodies. A migration can change JSON field naming, date/time, number formatting, null handling, unknown properties, charset, or error behavior.

### 8.1. Spring Blocking Converters

`RestTemplate`/`RestClient` may use `HttpMessageConverter` implementations such as:

- `MappingJackson2HttpMessageConverter`.
- `StringHttpMessageConverter`.
- `ByteArrayHttpMessageConverter`.
- `ResourceHttpMessageConverter`.
- Form/multipart converters.
- XML converter if the dependency is installed.
- Custom converters registered by the application.

Record the actual converter list and **order**, media types, `ObjectMapper`, Jackson modules/mixins/naming strategy, unknown properties behavior, date/time timezone/format, null/empty handling, number precision, polymorphic type configuration, and custom serializers/deserializers.

Converter order matters when multiple converters can read the same media type. A misordered custom converter can accidentally intercept `application/json` or `text/plain`.

### 8.2. Jackson Behavior Must Be Documented as a Contract

| Topic | Questions |
| --- | --- |
| Property naming | camelCase, snake_case, or aliases? |
| Unknown fields | Ignore or fail? |
| Missing fields | Null/default/error? |
| Null values | Serialize or omit? |
| Enum | Name, code, case-insensitive? |
| Date/time | ISO-8601, epoch, timezone? |
| Numbers | Integer/decimal precision? |
| Polymorphism | Discriminator/type rules? |
| Unicode | UTF-8, escaping? |
| Empty body | null, Optional.empty, exception? |
| Error body | Separate DTO? |
| Streaming | Whole object or incremental parser? |

Do not just compare DTO fields in tests. Compare raw JSON when canonical/signature contracts require it; if field order/whitespace does not matter, compare JSON trees.

### 8.3. Spring WebClient Codecs

`WebClient` uses `HttpMessageReader`/`HttpMessageWriter` and codecs. Inventory:

- Jackson JSON decoder/encoder or version-appropriate codec.
- `maxInMemorySize`.
- `DataBuffer` aggregation.
- NDJSON/streaming media types.
- `defaultCodecs()` and custom codecs.
- `ExchangeStrategies`.
- Charset handling.
- Error decoding.

`maxInMemorySize` is a limit for certain codec buffering/aggregation behaviors, not a global heap cap. Document clearly which responses use `bodyToMono`, `bodyToFlux`, `toEntity`, or `collectList`.

### 8.4. JDK HttpClient Does Not Provide Jackson Mapping Out of the Box

JDK HttpClient primarily handles request/response transport and body handlers/publishers. JSON serialization is typically handled by the application/Jackson. When migrating from `RestClient` to JDK HttpClient, the application may need to take more explicit responsibility for JSON encode/decode, charset, error status mapping, `Content-Encoding`, body size limits, and streaming lifecycle.

Do not compare converters if one implementation has no equivalent converter layer; compare **the representation contract and executing code**.

## 9. Step 6: Inventory Response Handling

For each operation, record:

- Success status set (200/201/202/204?).
- Response headers used.
- Body required/optional/empty.
- Body buffering vs. streaming.
- Maximum encoded/decoded bytes.
- Charset/content coding.
- Deserialization target.
- Post-decode validation.
- Resource closure.
- Partial body behavior.
- Redirect/cache semantics.

### 9.1. Empty Body and No-Content

POST may return 201 + JSON; DELETE may return 204 with no body. The old client might treat 204 as null; the new client might throw a decoding exception if it tries to parse an object. Document 204, 200 empty body, 200 JSON null, whitespace body, 206 partial content, and 304 not modified separately. These cases are not equivalent.

### 9.2. Error Body

Record `Content-Type`, schema/error code, body size cap, single-read vs. multi-read body, raw body in exceptions, logging, PII redaction, and mapping to application error types.

If the new adapter only reads the status and closes the response, diagnostics may lose the partner error code. If it logs the entire body, it may expose sensitive data.

### 9.3. Streaming and Cancellation

Record the response body consumer: `byte[]`/`String`, Jackson DTO/list, `InputStream`, file, `Flux`/`Flow.Publisher`, or callback sink.

For streaming, check who closes the stream/body, what mid-stream cancellation does to the connection, backpressure, buffer aggregation/prefetch, errors after a partial body, and whether the connection returns to the pool when the consumer fails.

## 10. Step 7: Inventory Status Codes and Exception Mapping

Do not treat all non-2xx responses as the same error.

### 10.1. Status Matrix by Operation

| HTTP Response | Transport Meaning | Application Meaning | Retry? |
| --- | --- | --- | --- |
| 200/201 | Success | DTO/result | No |
| 202 | Accepted | Async job/reference | No |
| 204 | No Content | Void/empty result | No |
| 301/302/307/308 | Redirect | Follow/reject per policy | Not generic retry |
| 304 | Not Modified | Cache result | No |
| 400 | Bad request | Validation/input error | No |
| 401 | Unauthenticated | Auth/token flow | Only explicit refresh |
| 403 | Forbidden | Permission/config failure | No |
| 404 | Not found | Empty/not-found per port | No by default |
| 408 | Request timeout | Transient/ambiguous per operation | Conditional |
| 409 | Conflict | Business conflict/in-progress | Contract-specific |
| 412 | Precondition failed | Version/ETag conflict | No generic retry |
| 413 | Payload too large | Request limit | No |
| 415 | Unsupported media | Contract/config error | No |
| 422 | Semantic validation | Business rejection | No |
| 429 | Rate limited | Throttled + Retry-After | Conditional |
| 500 | Server error | Upstream failure | Conditional |
| 502/503/504 | Gateway/unavailable/timeout | Transient or unknown outcome | Conditional |

This table is only a starting point. Application meaning is determined by the partner contract and operation semantics, not by status class alone.

### 10.2. Exception Taxonomy by Client

| Client | Common Exceptions | Inventory Items to Verify |
| --- | --- | --- |
| RestClient | `RestClientResponseException`, `ResourceAccessException` | Status/error handler and wrapped cause |
| RestTemplate | `HttpStatusCodeException`, `ResourceAccessException` | `ErrorHandler` and response body |
| WebClient | `WebClientResponseException`, `WebClientRequestException` | `onStatus`, `onErrorMap`, cancellation |
| JDK HttpClient | `IOException`, `HttpTimeoutException`, `InterruptedException` | Status does not automatically throw on `send` |
| Apache HC5 | `IOException` subclasses | Retry strategy/connection exceptions |
| OkHttp | `IOException`, `ProtocolException` | Interceptor/Authenticator |
| Feign | `FeignException`, `RetryableException` | `ErrorDecoder`/`Retryer` |

The names above are common examples, not exhaustive. Versions and custom wrappers may change actual exceptions.

### 10.3. Inventory Exceptions with Tests

For each operation, simulate 2xx valid JSON, 2xx malformed JSON, 204/empty body, 400/401/403/404/409/422, 429 with `Retry-After`, 503/504, connect refused, DNS failure, TLS certificate/hostname failure, response timeout, interrupted/cancelled, and truncated body.

Record the **exception type at the adapter boundary** and the final application error. Do not only record the raw exception from the HTTP library.

### 10.4. Distinguish Timeout Outcomes from Error Statuses

A `504` response is an HTTP response that was received. An `HttpTimeoutException` may mean the client did not receive a complete response. For POST, both can lead to an unknown outcome if the server has already committed. Do not map everything to a single `PartnerUnavailableException` and lose those semantics.

## 11. Step 8: Inventory Timeouts, Retries, and Deadlines

### 11.1. Timeout Taxonomy

| Timeout | What It Measures | Inventory |
| --- | --- | --- |
| DNS timeout | Host resolution | Resolver/OS behavior |
| Connect timeout | Opening TCP connection | Engine config |
| TLS handshake timeout | Establishing secure channel | Engine/proxy/TLS |
| Pool acquire timeout | Waiting for connection/stream slot | Pool provider |
| Response/read timeout | Waiting for response/body data | Engine-specific semantics |
| Per-request timeout | Single request attempt | API request options |
| Total call deadline | Logical operation including attempts/backoff | Application orchestration |
| Idle timeout | Inactive connection/body | Pool/stream policy |

A client with `connectTimeout=2s` does not mean the entire request takes at most 2s. Body read, pool acquire, upstream processing, and retries can make total time much longer.

### 11.2. Non-Uniform Timeout Semantics

- JDK HttpClient `connectTimeout` is for connect, while `HttpRequest.timeout` is a request timeout.
- Apache HC5 has connection-request, connect, and response/socket timeout semantics depending on version/config.
- OkHttp distinguishes connect/read/write/call timeouts.
- Reactor Netty has connect/response/read/write/connection pool timeout controls depending on API/version.
- Spring `RestClient` depends on the underlying request factory/engine; the Spring facade does not define a unified timeout itself.

Record the **API name, version, scope, and actual measurement**. Do not copy the value `5s` from the old client to a similarly named field assuming identical semantics.

### 11.3. Where Do Retries Live?

Inventory the HTTP engine retry strategy, Spring Retry/Resilience4j decorators, WebClient `retryWhen`, Feign `Retryer`, application adapter loops, job scheduler/message redelivery, token refresh/authenticator, and redirect following.

A single logical operation can be retried at multiple layers, creating amplification. Record `maxAttempts`, initial call, backoff, jitter, retryable status/exception, idempotency, total deadline, and where metrics count attempts.

### 11.4. Deadline Propagation

If an application has a 5s deadline, each attempt needs to use the **remaining budget**, not repeatedly apply a fixed 5s timeout. Inventory where the deadline is created, whether it propagates across layers, whether backoff is subtracted from the deadline, whether connect/response timeouts are capped by remaining time, how cancellation is propagated, and whether unknown POST outcomes are reconciled.

## 12. Step 9: Connection Pool and Resource Lifecycle

A migration may switch from an Apache pooled engine to a JDK engine with different resource characteristics. Record:

- Max total/per-route connections.
- Max idle/keep-alive.
- Connection TTL.
- Pending acquire queue/capacity.
- Idle/expired eviction.
- Validation after inactivity.
- HTTP/2 concurrent stream limits.
- Client sharing/reuse.
- Shutdown/close lifecycle.
- Leak detection.
- Available metrics.

### 12.1. Signs of Pool Impact

- p95 increases while upstream latency does not.
- Pool pending/acquire wait increases.
- Connection creation/TLS handshakes increase.
- Timeouts occur when concurrency exceeds pool capacity.
- Idle eviction causes repeated cold connects.
- One downstream saturates a shared pool.

If the new client does not expose the same metrics, instrument or load-test to detect changes.

### 12.2. Connection Reuse and Server Behavior

Keep-alive/server idle timeouts can cause stale connections to be reset. Inventory retry-on-stale-connection, validate-after-inactivity, and connection TTL. Do not assume a request failing on a stale connection is always safe to replay for POST.

## 13. Step 10: Authentication, TLS, and Proxy

### 13.1. Authentication

Record Basic/Bearer/API key/mTLS, token provider/cache, audience/scope/tenant, refresh trigger/locking/concurrency, 401 refresh retry count, credential rotation, `Authorization` scope, redirect forwarding policy, secret source, and redaction.

If an interceptor adds a token to every request, verify it only runs on the right host/audience. A migration that changes redirect defaults can cause credentials to be sent to a different destination.

### 13.2. TLS

Record truststore/CA roots, hostname verification, client certificates/key store, TLS protocol/cipher policy, SNI/ALPN, certificate rotation/reload, custom `SSLContext`/`SSLParameters`, and proxy TLS termination.

Do not disable hostname verification or trust-all certificates just to make the migration pass. If the new engine uses the JVM default truststore instead of the old custom truststore, staging must verify the real certificate chain.

### 13.3. Proxy and Network Routing

Record system proxy, explicit proxy, `ProxySelector`, proxy authentication, bypass lists, and egress routes. Test `CONNECT` tunneling for HTTPS if the environment requires it. Do not send upstream credentials in proxy auth or vice versa.

## 14. Step 11: Observability You Depend On

Observability is part of production behavior. A migration that loses metrics/traces can make incidents hard to detect even when requests still succeed.

### 14.1. Metrics

Inventory logical operation count, HTTP attempt count, duration histogram, status/error counters, retry count/delay/exhausted, connection pool active/idle/pending, bytes sent/received if available, timeout/cancel counts, compression/decompression stats, and destination/operation tags.

Record current metric names and tags if known. Mark missing instrumentation instead of guessing.

### 14.2. Tracing

Record whether HTTP client spans are created, automatic vs. manual instrumentation, W3C `traceparent`/baggage propagation, parent logical operation and child attempt spans, retry attributes, error status/exception recording, sampling, propagation across executors/event loops, and context cancellation.

If the new adapter creates spans that duplicate auto-instrumentation, a single request may be double-counted or the trace tree becomes cluttered. If context propagation is lost, upstream logs can no longer be correlated with the inbound request.

### 14.3. Logging

Record request/response logging interceptors/filters, log level/sampling, body logging, redaction of `Authorization`/cookies/API keys/PII, correlation IDs, exception stack traces, truncated error bodies, log format, and structured fields.

Do not enable raw request/response logging to compare a migration if payloads contain secrets/PII. Use synthetic test fixtures and redaction tests.

### 14.4. Cardinality and Sensitive Data

Do not use raw order IDs, customer IDs, tokens, idempotency keys, or full URLs with query values as metric tags. Use operation templates (`/orders/{id}`), logical downstream, and status class. Logs/traces also require appropriate redaction and retention.

## 15. Step 12: Configuration Precedence and Runtime Wiring

An HTTP client can receive configuration from multiple sources:

1. Code defaults.
2. Framework defaults.
3. Spring Boot auto-configuration.
4. Custom `@Bean`/builder customizer.
5. Application properties/YAML/environment variables.
6. Profile/secret manager.
7. Per-client configuration.
8. Per-request override/interceptor.

Record the **final effective value** and winning source, not just a list of every property.

### 15.1. Configuration Inventory

| Setting | Current Value | Source | Scope | Runtime Evidence |
| --- | --- | --- | --- | --- |
| Base URL | Environment-specific | Config property | Orders client | Bound properties |
| Request factory | Apache HC5 | Custom bean | Orders client | Bean/runtime class |
| Connect timeout | 2s | Engine config | Pool/client | Timeout test |
| Response timeout | 5s | Engine config | Request | Delayed server test |
| Max connections | 100 | Pool bean | Orders upstream | Pool metrics |
| TLS truststore | Partner CA | Secret/config | Orders upstream | TLS test |
| Retry attempts | 3 | Decorator | GET only | Mock response sequence |
| Jackson modules | JavaTime + custom | ObjectMapper bean | Application | Converter test |
| Observation | Micrometer | Boot/customizer | Client | Meter/trace test |

Values are illustrative only. Replace them with evidence from the real system.

### 15.2. Profile Drift

Dev/test/staging/production may use different client configs. Check whether test slices mock the request factory, whether staging has production-like proxy/TLS, whether production has different pool/rate limits, whether environment variables override property files, secret/certificate rotation, and profile-specific retries/timeouts.

Do not assume tests passing under the `test` profile prove production uses the same request factory or converter.

## 16. Per-Operation Inventory Template

A record should be concrete enough to implement behavioral tests:

~~~yaml
downstream: orders-partner
operation: create-order
clientFacade: Spring RestClient
runtimeEngine: Apache HttpClient 5
request:
  method: POST
  uriTemplate: /v1/orders
  contentType: application/json
  accept: application/json
  charset: UTF-8
  headers:
    - Idempotency-Key
    - X-Correlation-Id
  bodyReplayable: true
  bodyMaxBytes: unknown
response:
  successStatuses: [201]
  mediaType: application/json
  bodyMode: buffered
  decoder: Jackson MappingJackson2HttpMessageConverter
  maxDecodedBytes: unknown
errors:
  400: validation
  401: token-refresh-once
  409: business-conflict
  429: throttled
  503: partner-unavailable
timeouts:
  connect: 2s
  response: 5s
  totalDeadline: unknown
retry:
  owner: application-decorator
  maxAttempts: 2
  methods: [GET]
  retryStatuses: [429, 503]
  honorsRetryAfter: true
  idempotency: partner-contract
transport:
  httpVersion: negotiated
  pool: orders-pool
  proxy: partner-egress
  tlsProfile: partner-ca
observability:
  metrics: [http.client.requests, http.client.duration]
  tracing: W3C
  logging: redacted
evidence:
  source: configuration + adapter contract tests
  verifiedAtRuntime: false
~~~

This is an **illustrative inventory template**, not a framework configuration YAML file. Do not copy directly into production config without checking schema. `unknown` values must remain `unknown` until measured/verified.

### 16.1. Evidence Grade

Attach an evidence grade to each field:

- **Verified runtime:** class/config/metric observed at runtime.
- **Verified test:** test proving specific behavior.
- **Source-derived:** read from code/config but not yet verified at runtime.
- **Assumed:** inferred from defaults/documentation.
- **Unknown:** no data yet.

Migration risk is high when important behaviors are only `Assumed` or `Unknown`.

## 17. Building a Behavioral Contract Matrix

| Group | Cases to Record |
| --- | --- |
| URI | Path variables, query encoding, repeated parameters |
| Request | Method, Accept, Content-Type, body schema |
| Headers | Auth, correlation, tenant, idempotency |
| Serialization | Field naming, dates, nulls, enums, Unicode |
| Success | 200/201/202/204, empty/body |
| Error | 400/401/403/404/409/422/429/5xx |
| Transport | Connect fail, reset, timeout, TLS |
| Retry | Attempts, backoff, Retry-After, no-retry |
| Redirect | 301/302/307/308, host change, credentials |
| Compression | identity/gzip, decoded body |
| Streaming | Buffer limits, cancellation, partial body |
| Pool | Acquire wait, concurrency, reuse |
| Observability | Metric names, tags, spans, logs |
| Security | Redaction, truststore, hostname verification |

A contract test suite does not necessarily need to cover every combination. Use risk analysis to select combinations, but it must cover semantics affecting side effects, security, and data correctness.

### 17.1. Test the Contract on the Old Implementation

Before migration, run tests and save the baseline:

- Request method/URI/headers/body.
- Response mapping.
- Exception type/application error.
- Request count/retries.
- Charset/compression.
- Empty body/streaming.
- Metrics/traces.
- Timeouts/pool behavior in integration tests.

If old tests do not exist, add characterization tests before changing code.

### 17.2. Run the Same Contract Suite on the New Adapter

A port/application contract can be tested using a shared test suite. Each adapter factory provides an implementation, while test cases remain identical. Intentional differences must be documented as decisions and controlled changes to the application contract.

Do not let "the new adapter passes the happy path" be the sole migration criterion.

## 18. Capturing Performance and Operational Baselines

Behavior inventory should be accompanied by a baseline:

- Requests/sec and concurrent in-flight.
- p50/p95/p99 logical operation latency.
- Per-attempt latency.
- Pool acquire wait/pending.
- Connect/TLS handshake frequency.
- Error/status distribution.
- Retry attempts and delays.
- CPU, heap, allocations, GC pauses.
- Raw/encoded/decoded bytes.
- Compression ratio.
- Streaming first-item and completion latency.
- Thread/event-loop utilization.

Keep workload, payload distribution, concurrency, upstream, network, and runtime as similar as possible when comparing old/new.

### 18.1. A Baseline Is Not a Single Microbenchmark

JMH can show Jackson encode/decode or gzip CPU cost. It does not show pool wait, network RTT, TLS, upstream latency, redirects/retries, backpressure, or p99 under load.

Combine JMH, JFR/GC profilers, and controlled HTTP load tests; do not substitute one tool for another.

### 18.2. Run Metadata

~~~text
Client old/new and versions:
JDK vendor/version:
Spring/Apache/OkHttp/Reactor versions:
HTTP protocol/TLS:
Request factory/connector:
Connection pool settings:
Timeout/retry config:
Converter/codec/ObjectMapper config:
Payload fixture/schema/size:
Concurrency and request rate:
Network/proxy environment:
p50/p95/p99 and throughput:
Status/error/retry distribution:
CPU/heap/GC/pool metrics:
Test commit and environment:
Known differences / unknowns:
~~~

## 19. Comparing Two Clients with Evidence

| Concern | Old Client | New Client | Different? | Evidence/Test |
| --- | --- | --- | --- | --- |
| Request factory/engine | Apache HC5 | JDK HttpClient | Yes | Runtime + loopback |
| Pool limits | 100 total | JDK managed | Verify | Load test |
| HTTP version | HTTP/2 preferred | HTTP/2 preferred | Verify negotiated | TLS loopback |
| Connect timeout | 2s | 2s | Semantics differ | Delayed connect |
| Response timeout | 5s | Request timeout 5s | Possibly | Slow body test |
| JSON converter | Custom Jackson | ObjectMapper direct | Risk | Golden payload |
| Unknown fields | Ignore | Fail | Yes | Compatibility test |
| 404 | Optional.empty | Exception | Yes | Contract test |
| 503 retry | 2 retries | None | Yes | Request count |
| Gzip | Auto-decode | Manual decode | Yes | Wire test |
| Tracing | Auto Micrometer | Manual spans | Risk | Trace assertions |

Values are illustrative only. The evidence column must point to real tests/metrics/runtime observations, not "config looked similar when read."

## 20. Behaviors to Watch by Migration Path

### 20.1. RestTemplate → RestClient

Compare request factory, message converters and order, interceptors, `ErrorHandler` vs. `retrieve`/`onStatus`/`exchange`, URI template handling, default headers, request factory buffering, and observation instrumentation.

Not every `RestTemplate` customization automatically translates into `RestClient` configuration.

### 20.2. RestClient → JDK HttpClient

Compare Spring converters vs. application codecs, status handling, request/response body handlers, compression/decompression, redirect/auth/proxy/TLS, connection reuse/lifecycle, and metrics/tracing.

JDK `send` returns `HttpResponse` even for 4xx/5xx statuses; it does not automatically turn all of them into exceptions. JDK HttpClient does not have a Jackson converter by default.

### 20.3. RestClient → WebClient

This changes the **execution model** as well:

- Blocking call becomes a reactive publisher.
- Cancellation/backpressure semantics.
- Event-loop vs. worker threads.
- `onError` error channel differs from direct exceptions.
- Retry operators/subscription count.
- Codec/`DataBuffer` memory behavior.
- Context propagation and tracing.
- Response body consumption lifecycle.

Do not unconsciously call `block()` on a Reactor event-loop just to preserve a blocking service.

### 20.4. Feign → RestClient/WebClient/JDK

Inventory Feign-specific behaviors: `@FeignClient` URL/name/load-balancing, Contract/annotations, `Encoder`/`Decoder`, `ErrorDecoder`, `Retryer`, request interceptors, `Request.Options`, circuit breaker/fallback, Micrometer capabilities, and OAuth/load balancer integration.

If removing Feign, explicitly decide what replaces each behavior; do not just swap the interface proxy for a `RestClient` bean.

### 20.5. Apache HC5 → JDK/OkHttp/Reactor Netty

Compare pool semantics/limits, idle/expired eviction, TTL/keep-alive, connection reuse, DNS/proxy, TLS/client certificates, HTTP/2, redirect/auth, compression, response timeout/cancellation, metrics, and shutdown lifecycle.

Do not infer `maxConnections=100` is equivalent across pool implementations if concurrency semantics differ.

## 21. Characterization Tests for Request/Response

Example of binding an existing `RestClient` to `MockRestServiceServer`:

~~~java
RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

RestClient client = builder.build();

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andExpect(header("Accept", "application/json"))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));

OrderView result = client.get()
        .uri("/v1/orders/{id}", "A-101")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);

assertEquals("PAID", result.status());
server.verify();
~~~

This is a **characterization test** of the request contract. It does not prove pool/TLS/network behavior because `MockRestServiceServer` intercepts at the request factory. Transport behaviors need separate loopback/integration tests.

### 21.1. Test Error Mapping

If the old client maps 404 to an empty result, write a test at the **application adapter boundary** to prove that semantics. Do not only assert `HttpClientErrorException.NotFound` if the application never receives that exception.

### 21.2. Test Converter Golden Payloads

Save anonymized payload fixtures and expected application models:

- Field naming and aliases.
- Date/time offsets.
- Unknown enum values.
- Null/missing fields.
- Large integers/decimals.
- Unicode.
- Unknown extra fields.
- Empty body.

Run the same fixtures through both old and new converters and compare semantic models or canonical JSON per the contract.

## 22. Runtime Diagnostics and Observation Limits

You can log `RestTemplate`'s request factory in test/dev:

~~~java
RestTemplate template = applicationContext
        .getBean(RestTemplate.class);

ClientHttpRequestFactory factory =
        template.getRequestFactory();

System.out.println(factory.getClass().getName());
~~~

This is a diagnostic for test/dev; avoid printing bean details to production logs regularly. If Spring Boot manages multiple `RestTemplate`s, select the right bean name/qualifier.

With `RestClient`, the Spring facade does not expose a general public getter for all request factory details after build; verify from the builder/configuration and runtime bean wiring. Avoid reflecting into private fields as a migration contract because internal implementation details can change across patch versions.

With `WebClient`, save the connector created by configuration; do not assume you can retrieve the connector from every built client via public API. You can instrument the builder/customizer at the composition root to record the engine/config once.

## 23. Inventory Security and Data Handling

Beyond transport/codec/errors/observability, document:

- Whether requests/responses contain PII/payment/secrets.
- Which headers need redaction.
- Whether error bodies can echo tokens or user data.
- Whether compression changes data handling limits.
- Whether temporary files/buffers are deleted/cleared properly.
- Whether redirects send auth/cookies to another host.
- Whether the TLS truststore includes private CA certificates.
- Logs/traces/metrics retention and access.
- Whether body buffering increases the exposure window.

If the new client automatically logs request bodies or retains bodies inside exceptions, that is a behavioral/security regression even if functional tests pass.

## 24. Assessing Completeness and Migration Readiness

| Area | Minimum Evidence Before Migration |
| --- | --- |
| Call sites | All usages/downstreams listed |
| Engine | Runtime request factory/connector confirmed |
| Request | Method/URI/headers/body contract |
| Converter | Golden payload tests or serializer config |
| Response | Status/empty/streaming semantics |
| Errors | Application mapping and retryability |
| Timeouts | Connect/response/total deadline distinguished |
| Retry | Owner, attempts, backoff, idempotency |
| Pool | Limits/reuse/pending/lifecycle |
| TLS/proxy | Trust, hostname, route verified |
| Observability | Metrics/traces/logging parity |
| Performance | Baseline under representative workload |
| Security | Redaction/credential scope/body limits |

Assign a status to each item:

- `VERIFIED`: backed by runtime/test evidence.
- `SOURCE_ONLY`: confirmed only from source/config.
- `UNKNOWN`: not yet verified.
- `NOT_APPLICABLE`: not used for that operation, with justification.

Do not mark `VERIFIED` merely because the code compiles or happy-path tests pass.

## 25. Inventory Anti-Patterns

**"Just search dependencies in the build file."** Misses custom wrappers, bean wiring, and call sites.

**"Seeing RestClient means knowing it's the JDK engine."** False; the request factory could be Apache HC5 or another implementation.

**"Same connect timeout config means same semantics."** False; timeout scope varies by engine.

**"Same ObjectMapper bean means same converter behavior."** Insufficient; converter order, modules, media types, streaming, and customizers also affect it.

**"All 4xx are client errors, no need to distinguish."** False; 401, 404, 409, and 429 carry distinct meanings.

**"All 5xx can be retried."** False; operation idempotency, unknown outcomes, and deadlines must be considered.

**"One service method corresponds to one HTTP request."** False if token refresh, pagination, redirects, retries, or follow-up calls occur.

**"Timeout 5s means total deadline 5s."** Not necessarily; it might only be a connect or response timeout.

**"MockRestServiceServer proves TLS/pool."** False; it does not open TCP sockets.

**"Metrics do not affect migration behavior."** False; losing spans/counters degrades operational visibility.

**"Body logging helps debugging so enable it by default."** Risks exposing secrets/PII and increases allocations/copies.

**"Just fill in Unknowns using the new library's defaults."** False; evidence or an explicit decision is required.

**"Benchmarking a single payload is enough."** False; size/entropy/charset/schema change results.

**"Change engine, retries, and timeouts in a single release."** Makes it hard to pinpoint regressions and roll back.

## 26. Pre-Migration Inventory Checklist

- [ ] Listed all outbound HTTP client instances and call sites.
- [ ] Grouped by downstream and logical operations.
- [ ] Identified facade and runtime transport engine/request factory/connector.
- [ ] Recorded client builder, bean qualifier, customizers, and configuration precedence.
- [ ] Recorded HTTP version, redirect, proxy, DNS, TLS, and host allowlist.
- [ ] Recorded connection pool, keep-alive, TTL, pending queue, and lifecycle.
- [ ] Recorded URI template, encoding, method, query, and headers.
- [ ] Recorded body media type, charset, replayability, and size.
- [ ] Recorded converter/codec order, ObjectMapper modules, and JSON semantics.
- [ ] Recorded response status, empty body, buffering/streaming, and limits.
- [ ] Recorded Content-Encoding/transparent decompression.
- [ ] Recorded exception types at the adapter boundary and application mapping.
- [ ] Recorded connect/response/pool/total deadline semantics.
- [ ] Recorded retry owner, attempts, statuses, backoff, Retry-After, and idempotency.
- [ ] Recorded auth/token refresh/redirect credential scope.
- [ ] Recorded metrics, tracing, context propagation, logging, and redaction.
- [ ] Added characterization/contract tests for old behavior.
- [ ] Added loopback/integration tests for TLS/pool/timeout where needed.
- [ ] Captured baseline latency, throughput, CPU, heap, GC, and request count.
- [ ] Marked all unknowns clearly with an owner and next evidence step.
- [ ] Prepared a behavioral contract suite runnable against the new client.
- [ ] Ensured no secrets/PII appear in inventory artifacts or logs.

## 27. Comprehensive Hands-On Exercise

An Orders application uses Spring `RestTemplate` with Apache HC5. The team wants to migrate to `RestClient`/JDK HttpClient while preserving partner behavior.

1. List all `RestTemplate` beans, builders, and call sites.
2. Verify the actual runtime `ClientHttpRequestFactory`.
3. Record Apache pool limits, keep-alive, TTL, eviction, and pending metrics.
4. Record connect, response, pool acquire, and total operation deadlines.
5. Verify HTTP version, proxy, DNS, TLS truststore, and redirect behavior.
6. Write the request contract for GET order, POST create, and DELETE cancel.
7. Record default headers, auth interceptor, tenant/correlation, and idempotency key.
8. Identify all `HttpMessageConverter`s and their order.
9. Capture anonymized golden JSON fixtures.
10. Test null/missing/unknown fields, enum/date/Unicode/empty body.
11. Build status/error mapping for 200/201/204/400/401/403/404/409/422/429/503.
12. Identify actual exception types at the adapter boundary.
13. Find all retries across engine, Spring Retry, adapter, and scheduler.
14. Identify which operations are idempotent and which bodies are replayable.
15. Document transparent gzip and decoded-size limits.
16. Inventory streaming, body lifecycle, and cancellation.
17. Record Micrometer metrics, trace propagation, and logging redaction.
18. Write `MockRestServiceServer` characterization tests for request/status/converter.
19. Write `MockWebServer` integration tests for timeout/TLS/redirect where needed.
20. Capture JMH/JFR/load baselines for small/medium/large payloads.
21. Tag each inventory field `VERIFIED`/`SOURCE_ONLY`/`UNKNOWN`.
22. Run the shared contract suite against the new `RestClient`/JDK implementation.
23. Compare behavior differences and create decision records.
24. Only begin rollout once critical behaviors have evidence and a clear rollback path.

### Self-Check Questions

**1.** Why is the name `RestClient` not enough to know the HTTP engine?  
**Answer:** `RestClient` is a facade; its request factory may use JDK, Apache HC5, or another engine.

**2.** Why must you verify the runtime bean instead of only reading source code?  
**Answer:** Spring Boot auto-configuration, customizers, profiles, and bean overrides can alter the final implementation.

**3.** What does converter order affect?  
**Answer:** Multiple converters can support similar media types; order/custom config determines which converter reads/writes the body.

**4.** Why does 404 need per-operation mapping?  
**Answer:** Some APIs treat it as absence/`Optional.empty`, others as an error; the application contract decides.

**5.** Is connect timeout a total deadline?  
**Answer:** No; pool acquire, TLS, response body, retries/backoff, and application processing can extend total duration.

**6.** Why can one logical operation generate multiple wire requests?  
**Answer:** Retries, redirects, token refreshes, pagination, and follow-up calls.

**7.** Why must body replayability be recorded?  
**Answer:** Retries/redirects may need to resend the body; one-shot `InputStream`/streams cannot automatically replay.

**8.** Does `MockRestServiceServer` verify the connection pool?  
**Answer:** No; it mocks the request factory and does not run real sockets/connection pools.

**9.** Why is observability part of the migration contract?  
**Answer:** Losing metrics/traces/log context degrades the ability to detect, diagnose, and operate failures.

**10.** When a field is not yet known, what should you do?  
**Answer:** Mark it `UNKNOWN`/`SOURCE_ONLY` and gather evidence; do not fill it in from the new client's defaults.

> **Key Takeaway:** Before replacing an HTTP client, you must know exactly how the **transport engine, request factory/connector, converters/codecs, status and exception mapping, timeouts/retries, pool/TLS/proxy/auth, and observability** currently behave. Record per downstream/operation, attach evidence to every conclusion, and turn critical behaviors into contract tests. Migration is only safe when the new implementation preserves required semantics or every difference is explicitly decided, tested, and observed.
