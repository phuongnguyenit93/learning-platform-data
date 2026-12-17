# Interceptors, Filters, and Responsibilities of Each Extension Layer

## 1. The Problem: An HTTP Client with Ten Cross-Cutting Concerns

A Java service integrates with payment, shipping, and product catalog systems. Every outbound HTTP request may need to pass through ten concerns: OAuth2 authentication, correlation ID injection, concurrency limiting, rate limiting, backoff retries, circuit breaking, timeouts, metrics recording, error classification, and log redaction. In the initial project, all ten were placed inside a single `ClientHttpRequestInterceptor` or `ExchangeFilterFunction`.

A small change caused cascading incidents:

- The interceptor automatically retried an order-creation POST, and the server received **two orders**, because there was no idempotency contract.
- A filter read the response body to log it, leaving the downstream decoder with an **empty body** or leaked Netty pooled buffers.
- A singleton HTTP client fetched tokens from a mutable `currentUserToken` field, so user A's request sent user B's credentials.
- An interceptor assumed `try/finally` around `next.exchange(...)` measured the full HTTP exchange, whereas `WebClient` had only built a `Mono` without subscribing yet.
- A filter added the `Authorization` header for every URI, potentially leaking credentials across origins after redirects.
- Retries in the HTTP client, filter, and business service multiplied attempt counts; metrics counted *logical calls* while hiding *network attempts*.
- Attaching a new `requestFactory`/`clientConnector` after configuring interceptors wiped out active pooling, TLS, proxy, or instrumentation settings.

The problem is not a lack of interceptors, but **misplaced responsibilities**. A well-designed extension layer has a single clear purpose, knows what runs before/after it, understands request/response lifecycles, cleans up any resources it consumes, and never alters business semantics outside its contract.

This lesson belongs to the **Integration Layer Design** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module aims to design reliable HTTP clients for service integrations: URIs, headers, methods, responses, authentication, timeouts/retries, connection management, observability, and abnormal-network testing. This lesson focuses on **interceptors, filters, and the responsibilities of each extension layer**, avoiding cramming every policy into one "magic interceptor."

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish business gateways/adapters, HTTP client facades, interceptors/filters, decorators, codecs, connectors, connection pools, and network policies.
2. Identify which layer owns *URIs*, *authentication*, *idempotency*, *retries*, *deadlines*, *error mapping*, *tracing*, *redaction*, and *resource cleanup*.
3. Trace before/after call execution and the impact of reordering interceptors/filters.
4. Write `ClientHttpRequestInterceptor` for Spring RestClient/RestTemplate and `ExchangeFilterFunction` for Spring WebClient respecting their lifecycles.
5. Distinguish request initializers/default headers, `retrieve().onStatus(...)`, `exchangeToMono(...)`, and transport hooks.
6. Understand how Apache HttpClient 5 protocol/exec-chain interceptors, OkHttp application/network interceptors, and Spring Cloud OpenFeign `RequestInterceptor` differ.
7. Avoid logging/retries that consume one-shot bodies, leak `DataBuffer`, or create duplicate POSTs.
8. Design responsibilities for observability, metric cardinality, credential isolation, redirects/SSRF, and cancellation.
9. Test chain ordering, error paths, redaction, single-request/multiple-attempt flows, and concurrency using an HTTP server stub.

**Version context:** Java 17; Spring Framework 6.2.x/Boot 3.x; Spring Security 6.x where OAuth2 client is used; Project Reactor 3.x; Apache HttpClient 5.x; OkHttp 4.x/5.x. Some APIs/overloads vary by version. Hostnames like `example.invalid` and domain DTOs in examples are placeholders only, not for real calls.

## 2. Terms That Are Not Synonymous

| Concept | Primary Responsibility | What Can It See? | What Should It Avoid? |
|---|---|---|---|
| **Integration gateway/adapter** | Defines operations, contracts, DTOs, validation, and business errors | Business inputs/outputs, upstream contract | Hiding all retries/idempotency inside transport |
| **Client facade** (`RestClient`/`WebClient`/`HttpClient`) | Builds HTTP requests, chooses URI/method/body, receives status/headers | Request/response at HTTP abstraction | Deciding business authorization itself |
| **Interceptor** (blocking) | Wraps one synchronous execution; modifies metadata/observes result | Request headers, body representation, response | Holding another user's state in a singleton |
| **Exchange filter** (reactive) | Transforms/short-circuits `Mono<ClientResponse>` | `ClientRequest`/`ClientResponse` and reactive lifecycle | Blocking, reading body without releasing |
| **Decorator** | Wraps gateway/operation with policies | Operation inputs, attempts, business result | Accidentally altering side-effect semantics |
| **Request initializer** | Sets request defaults before execution | Request object/headers | Catching HTTP responses or retrying |
| **Status/error handler** | Converts HTTP responses into typed errors | Status, headers, error payload | Masking 429/503 as 200 |
| **Codec/message converter** | Encodes/decodes JSON/CBOR/text/byte streams | Body bytes ↔ DTO | Injecting tokens, retrying |
| **Connector/request factory** | Manages HTTP transport and resources | Connections, TLS/proxy, pools, wire I/O | Deciding "409 means duplicate order" |
| **Connection pool** | Reuses/bounds connections | Sockets/HTTP/2 streams/leases | Acting as cookie/session cache |
| **HTTP server filter** | Processes inbound requests on the server | Incoming servlet/WebFlux exchange | Assuming it applies to outbound HTTP clients |
| **Service mesh/egress proxy** | Per-hop network policy, mTLS, routing, telemetry | Network flows/proxy headers | Replacing application auth/authorization |

**One key principle:** the word "filter" in Spring can mean `WebFilter` (inbound server-side) or `ExchangeFilterFunction` (outbound WebClient). `OncePerRequestFilter`/Servlet `Filter` does not automatically intercept outbound `RestClient` calls. Choose the right API for the traffic direction.

## 3. Responsibility Diagram: Business to TCP/TLS

```mermaid
flowchart TD
    B["Business service: createOrder"] --> G["PartnerOrderGateway: DTO/contract/idempotency"]
    G --> P["Operation policies: deadline, retry, circuit breaker"]
    P --> H["RestClient or WebClient: request, response"]
    H --> F["Request interceptors / exchange filters"]
    F --> C["Codecs and status mapping"]
    C --> T["HTTP request factory / connector"]
    T --> N["Transport: DNS, TCP, TLS, proxy, pool, HTTP/2"]
    N --> S["Partner API"]
    O["Micrometer Observation / tracing"] -. "Cross-cutting observations" .-> H
    Q["Security: destination allowlist and identity"] -. "Enforced at correct boundaries" .-> G
    Q -. "Enforced at connect/redirect" .-> T
```

This diagram is a **responsibility model**, not a promise of exact internal invocation order across every framework. For example, JSON encoding may happen while preparing the request body, inside an interceptor chain, or upon subscribing to the connector depending on client/backend. When exact byte-level timing matters, check the implementation and test on real transport.

### 3.1. A Single Concern May Require Two Layers to Cooperate

For example, OAuth2:
- **Gateway** determines tenant/user, scopes, and allowed partners.
- **Auth component** obtains tokens from `OAuth2AuthorizedClientManager` and refreshes/renews per policy.
- **Interceptor/filter** attaches the bearer token for requests to **valid destinations**.
- **Connector/TLS layer** guarantees TLS, hostname verification, and no token leakage via redirects.
- **Business service** avoids logging secrets and checks input authorization before calling the gateway.

Putting everything into one `filter` does not automatically guarantee other checks were enforced.

### 3.2. Choosing an Extension Point by Available Data

Ask four questions:
1. Does the task need **business meaning** (e.g., "can order creation be retried?")? If yes, place it in the gateway/operation decorator.
2. Does the task need only **HTTP headers/status/URI**? An interceptor/filter is a candidate.
3. Does the task need **byte-level I/O, connections, TLS, pooled buffers**? Configure transport/connector.
4. Does the task need **network/destination enforcement** beyond the application? Egress proxy/firewall/hostname verification.

## 4. Ownership Table by Concern

| Concern | Primary Owner | What Interceptor/Filter Should Do | What Extensions Must Not Do |
|---|---|---|---|
| URI, method, API version | Partner gateway | Add technical headers if needed | Secretly redirect host off-allowlist |
| Request/response DTOs | Gateway + converter | Leave business payloads untouched | Deserialize and mutate arbitrary JSON |
| OAuth2 Bearer | Credential provider + auth filter | Attach token for right user/client-registration | Use one global token for all users |
| Trace/correlation | Observation/tracing | Propagate standardized headers | Use raw session ID as trace ID |
| Idempotency key | Business operation | Copy **once-created** key into header | Mint a new UUID on every network attempt |
| Retry | Operation resilience policy | Trigger conditional/contract-safe retries only | Retry all POST/401/429 infinitely |
| Rate limiter | Partner/attempt policy | Throttle or delay before outbound attempt | Hold permit indefinitely on cancel |
| Bulkhead | Partner capacity policy | Cap concurrent calls/attempts | Treat pool size as business quota |
| Circuit breaker | Partner dependency boundary | Protect upstream, classify failures | Treat 422 validation errors as outages |
| Timeout/deadline | Operation + transport | Propagate remaining budget | Replace DNS/connect/TLS timeouts with one `Mono.timeout` |
| HTTP error mapping | Gateway/error decoder | Convert statuses into typed technical errors | Collapse 404/409/429 into "unknown 500" |
| Metrics/logging | Observation + redaction | Record method, route template, status, latency | Log bearer/cookie/body/file/PII |
| Request compression/encoding | Codec/transport config | Set `Accept-Encoding`/negotiation if needed | Double-compress bodies |
| HTTP cache | Cache-aware transport / app policy | Observe hit/miss per scope | Serve user A's cached result to user B |
| Cookie jar | Identity-scoped store | Never copy `Set-Cookie` blindly | Share user sessions in a singleton |
| TLS/mTLS/proxy/pool | Connector/request factory | Never touch trust-all/protocol internals | Bypass hostname verification |
| Redirect | Transport + destination policy | Deny or guide redirects | Forward `Authorization` to another origin |
| Cancellation/body cleanup | Layer **owning** the resource | Propagate cancellation and release if consumed | Drop response bodies without draining/releasing |

**Good design:** the lower the layer, the less it knows about business; the higher the layer, the less it touches bytes/connection internals. Exceptions exist for byte-level request signing/hashing; those must be dedicated extensions with explicit replayability and resource contracts.

## 5. The Interceptor/Filter Chain Is a Call Stack

Suppose there are three extensions:

```text
A = correlation / observation
B = authentication
C = wire metadata / custom policy
T = transport
```

Conceptual ordering (with A outermost):

```text
request phase:  A -> B -> C -> T
response phase: T -> C -> B -> A
exception:      T throws -> C handles/propagates -> B -> A
```

```mermaid
sequenceDiagram
    participant S as Service
    participant A as Filter A
    participant B as Filter B
    participant C as Filter C
    participant T as Transport
    S->>A: request
    A->>B: next
    B->>C: next
    C->>T: execute
    T-->>C: response
    C-->>B: response
    B-->>A: response
    A-->>S: response
```

### 5.1. Why Does Order Affect Functionality?

- **Authentication before signing:** request signing must see headers included in the canonical signature, while bearer tokens may **not** be signed or logged. Decide per partner contract.
- **Rate limiter inside retry:** each HTTP attempt must consume quota if the upstream counts requests; if the limiter sits outside the retry loop, one logical call with 3 attempts consumes only one permit.
- **Observation outer vs. inner retry:** outer measures one logical call; inner measures each HTTP attempt. Use distinct metric names so they are not summed mistakenly.
- **Logging outside/inside auth:** a logger outside auth might not see the token, yet never rely on placement for security; **always redact**.
- **Caching outside token exchange:** a cache at the wrong layer can serve cached responses after a user loses permissions.
- **Timeouts at outer operation:** cover backoff and multiple attempts; per-attempt transport timeouts bound only individual attempts.

### 5.2. Whose Request Header Wins?

If multiple extensions call `headers.set("X-Request-ID", ...)`, the winner depends on order. Define **one single owner** for critical headers. Never rely on "the last interceptor will overwrite it right" when auto-configured libraries may be added later.

### 5.3. Never Assume Retries Re-Invoke the Entire Chain

Retries placed at a given **position** in the chain re-invoke only layers **inside** it; outer layers may run only once. With WebClient/Reactor, `retryWhen` resubscribes to the upstream publisher, so semantics also depend on hot/cold publishers and when requests/tokens/bodies are built.

Tests must count actual invocations at each extension and at the HTTP stub rather than merely reading config order.

## 6. Rules for Designing Small Extensions

An interceptor/filter should satisfy:

1. **One task explainable** in a single sentence.
2. **Explicit ordering** in the chain without relying on hidden implicit registration.
3. **No mutable per-request state** in singleton objects.
4. **Preserve semantics** of method, URI, content-type, idempotency key, and body unless explicitly authorized to modify them.
5. **Never log secrets**, even while handling exceptions.
6. **Never swallow errors** into fake success.
7. **Never auto-retry POST/PUT** without business-layer authorization.
8. **Never consume the response body** unless constructing a proper replacement response and releasing resources.
9. **Never block the event loop** in reactive filters.
10. **Never alter transport ownership/lifecycle** or close pooled connections you do not own.
11. **Cancellation/timeouts** propagate and clean up properly.
12. **Independent tests** for success, 4xx, 5xx, I/O failures, cancellation, and concurrency.
13. **Predictable composition** with other extensions.
14. **Low-cardinality metric tags only** and bounded log fields.
15. **Never bypass allowlists/TLS/authorization** under the excuse "it's just an interceptor."

## 7. Spring RestClient: What Is ClientHttpRequestInterceptor?

Spring Framework 6.2 uses this interface:

```java
@FunctionalInterface
public interface ClientHttpRequestInterceptor {
    ClientHttpResponse intercept(
        HttpRequest request,
        byte[] body,
        ClientHttpRequestExecution execution)
        throws IOException;
}
```

`RestClient.Builder.requestInterceptor(...)` appends an interceptor to the end of the chain; `requestInterceptors(Consumer<List<...>>)` lets you inspect/reorder the list. `RestTemplate` uses the same interface.

For each request, an interceptor can:
- Read URI/method/headers.
- Add headers via `request.getHeaders().set(...)` when mutable through the wrapper.
- Call `execution.execute(request, body)` **exactly once** unless a different policy applies.
- Receive `ClientHttpResponse` and inspect status/headers.
- Throw `IOException` or a technical exception.
- Return the response so the framework consumes/closes it per lifecycle.

**Important to remember:** the body parameter is `byte[]` by interceptor contract. Never use this style of interceptor to claim a 5 GiB file upload is zero-copy/unbuffered. Actual buffering/streaming depends on the Spring version and request factory; custom body logging/hashing can cause severe memory pressure.

## 8. RestClient Interceptor: Request ID and Exchange Timing

The following example does not read the body, logs no secrets, and calls `execution.execute` once:

```java
public final class PartnerRequestMetadataInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {

        // Each HTTP attempt gets its own technical request ID.
        // Business operation ID/idempotency key is owned by the gateway.
        request.getHeaders().set(
            "X-Client-Attempt-ID", UUID.randomUUID().toString());

        long started = System.nanoTime();
        try {
            ClientHttpResponse response =
                execution.execute(request, body);

            long durationNanos =
                System.nanoTime() - started;

            // Record metrics by method + sanitized route template,
            // avoiding raw URIs/queries containing PII/tokens.
            recordStatusAndDuration(
                request.getMethod(),
                response.getStatusCode().value(),
                durationNanos);
            return response;

        } catch (IOException | RuntimeException ex) {
            recordFailureAndDuration(
                request.getMethod(),
                ex.getClass().getSimpleName(),
                System.nanoTime() - started);
            throw ex;
        }
    }

    private void recordStatusAndDuration(
            HttpMethod method, int status, long nanos) {
        // App-owned metrics adapter, only bounded tags.
    }

    private void recordFailureAndDuration(
            HttpMethod method, String error, long nanos) {
        // No token/body logging.
    }
}
```

**Measurement limitation:** elapsed time from `execution.execute` to returning `response` may **exclude reading and deserializing the full response body by outer layers**, because `ClientHttpResponse` is consumed after the interceptor returns. If your SLO requires end-to-end body consumption timing, instrument at the client observation or operation decorator layer. Do not label the metric above as measuring "download complete."

### 8.1. Should Every Interceptor Generate a New UUID?

An `X-Client-Attempt-ID` can be a **per-HTTP-attempt** ID for debugging. It differs from `Idempotency-Key`, which must stay fixed **across retries of the same logical operation**. Never generate `Idempotency-Key` inside a request interceptor on every `execute` call if the API uses the key for deduplication.

### 8.2. Never Close the Response Before the Caller Reads It

`ClientHttpResponse` belongs to `RestClient`'s consumption lifecycle. If an interceptor writes:

```java
try (ClientHttpResponse response =
         execution.execute(request, body)) {
    return response; // WRONG: response is already closed on return!
}
```

the downstream decoder sees a closed body stream. Return the response intact; if an interceptor **short-circuits** or throws an exception after receiving a response without returning it, it must close/clean up the response per API contract.

## 9. Configuring RestClient Per Partner

```java
@Configuration(proxyBeanMethods = false)
public class PartnerRestClientConfig {

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            ClientHttpRequestFactory inventoryRequestFactory,
            ObservationRegistry observationRegistry) {

        return builder.clone()
            .baseUrl(
                "https://inventory.partner.example.invalid")
            .requestFactory(inventoryRequestFactory)
            .requestInterceptor(
                new PartnerRequestMetadataInterceptor())
            .observationRegistry(observationRegistry)
            .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

**Explanation:**
- Spring Boot may supply `RestClient.Builder` preconfigured with Micrometer, converters, customizers, and SSL bundle settings; clone it when creating adapter-specific configs.
- The request factory is where you configure **pools, connect/response timeouts, TLS/mTLS, proxies, and redirect policies**. It is not the place for DTO mapping.
- `ObservationRegistry` creates Spring/Micrometer HTTP client observations; avoid adding unbounded-cardinality business tags.
- `defaultHeader` suits partner headers that rarely change; bearer tokens/user cookies must never be defaults on a multi-user singleton.
- To enforce a **partner host allowlist**, validate in the gateway and at the connector/redirect boundary; `baseUrl` alone is insufficient if callers can pass arbitrary absolute URIs.

`RestClient.Builder.clone()` is supported in Spring 6.x; if using another dependency environment, check its Javadoc first. Never share one mutable Builder across configurations modified concurrently.

### 9.1. Protect Bean Factory Configuration Too

Do not configure a `RestClient` with a JDK-backed `requestFactory` and then have an SSL bundle customization **replace the request factory**, wiping out verified pooling/proxy/redirect settings. Whenever Boot/customizers alter transport, integration-test connections, certificate hostnames, timeouts, and metrics against the real backend.

## 10. Request Initializers, defaultRequest, and Interceptors Differ

`RestClient.Builder.requestInitializer(ClientHttpRequestInitializer)` initializes request metadata before execution. `defaultRequest(Consumer<RestClient.RequestHeadersSpec<?>>)` supplies defaults on the fluent request spec (API/generic signature varies by Spring version). `requestInterceptor` participates in the actual execution chain and can inspect `ClientHttpResponse`.

| Extension Point | When It Runs | Has Response Access? | Appropriate Use |
|---|---|---|---|
| `defaultHeader` | Builder/request setup | No | Fixed `Accept`/`User-Agent` |
| `defaultRequest` | Before sending request | No | Request spec defaults |
| `requestInitializer` | When `ClientHttpRequest` is created | No | Technical headers/initial settings |
| `requestInterceptor` | During HTTP execution | **Yes**, via `execution.execute` | Correlation, tracing, body-agnostic policies |
| `defaultStatusHandler` | Upon receiving `retrieve` response | Response status/body per handler | Mapping 4xx/5xx |
| `retrieve().onStatus(...)` | Per operation | Status/headers/body | Partner-specific error mapping |
| `exchange(...)` | Direct low-level callback | Full client response per API | Custom read/error logic, explicit ownership |
| `ClientHttpRequestFactory` | Transport creation/execution | Socket-level/implementation | Pool, TLS, proxy, timeouts |

**Do not replace `defaultStatusHandler` with an interceptor just to map 404 to `ProductNotFound`.** The gateway understands the business contract better than a generic interceptor. Likewise, never place mandatory destination security checks solely inside an optional per-request `onStatus`.

## 11. RestClient Error Mapping: Separate Status Handling from Cross-Cutting Interceptors

Suppose the inventory API defines 404 as product not found, 409 as version conflict, and 429 as rate limited:

```java
public ProductDto getProduct(String id) {
    return inventoryRestClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
            status -> status.value() == 404,
            (request, response) -> {
                throw new ProductMissingException(id);
            })
        .onStatus(
            status -> status.value() == 429,
            (request, response) -> {
                throw new PartnerRateLimitedException(
                    response.getHeaders()
                        .getFirst(HttpHeaders.RETRY_AFTER));
            })
        .body(ProductDto.class);
}
```

`ProductMissingException` and `PartnerRateLimitedException` are application exceptions you define; this snippet demonstrates responsibility boundaries, not a complete adapter. For 429, parse `Retry-After` properly (delay-seconds or HTTP-date), cap against the deadline, and do not auto-retry directly inside the status handler.

### 11.1. defaultStatusHandler Differs from exchange Callbacks

In Spring `RestClient`, `retrieve()` applies status handlers; `exchange(...)` grants the callback direct control over the response, and `retrieve()` status handlers do not automatically apply to `exchange` per the API. If you switch a gateway from `retrieve` to `exchange` to inspect headers and forget error mapping, 404 may silently be treated as success. Test both paths.

### 11.2. Never Swallow Error Response Bodies Unboundedly

If a handler reads an error body to extract a partner error code, enforce a size limit and handle charsets/JSON parsing safely. Never read a 2 GiB error body into memory. With `ClientHttpResponse`, cleanup must be handled properly by the handler/framework; never consume the stream and then hand the exhausted stream to another decoder.

## 12. RestClient Interceptors: Why Body Logging Is Dangerous

An interceptor receiving `byte[] body` tempts authors to write:

```java
// Anti-pattern: exposes credentials/PII, increases heap/copy cost.
logger.debug("Request body: {}", new String(
    body, StandardCharsets.UTF_8));
```

Risks:

- `body` may contain JSON passwords/tokens, PII, file uploads, or confidential documents.
- Decoding binary bytes as String corrupts encoding and creates extra copies.
- The HTTP client/request factory may have to materialize the entire request body so the interceptor can see it; a large file causes OOM.
- `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, and signed queries may also leak if URLs/headers are logged.
- Logging inside retries multiplies sensitive data across log entries.
- Response bodies are often one-shot `InputStream`s; reading them for logging leaves the caller with no bytes to decode unless properly buffered/wrapped.

**Recommendation:** log method, sanitized endpoint *template*, HTTP status, request/attempt ID, elapsed time, and bounded error class. Enable payload diagnostics only in controlled environments with **non-sensitive** fixtures, size limits, access controls, and retention policies. Never enable full-body wiretapping in production.

### 12.1. Header Redaction Needs a Default Allowlist/Denylist

Prefer allowlisting metadata **permitted in logs** instead of logging all headers and removing only `Authorization`:

```text
Allowed:
  method=GET
  route=/v1/products/{id}
  upstream=inventory
  status=200
  duration_ms=...
  retry_attempt=2

Never log raw:
  Authorization, Cookie, Set-Cookie,
  Proxy-Authorization, X-API-Key,
  signed URL query, request/response body,
  Idempotency-Key if business-sensitive
```

Even caller-supplied `X-Request-ID` values can carry arbitrary strings; validate length/charset before logging or propagating.

## 13. Spring WebClient: ExchangeFilterFunction Is Not a Synchronous Interceptor

Spring `WebClient` registers filters via `WebClient.Builder.filter(ExchangeFilterFunction)` or modifies the chain via `filters(list -> ...)`. Contract:

```java
@FunctionalInterface
public interface ExchangeFilterFunction {
    Mono<ClientResponse> filter(
        ClientRequest request, ExchangeFunction next);
}
```

- `ClientRequest` holds method, URL, headers, cookies, attributes, and body inserter.
- `ExchangeFunction` represents the next step in the HTTP exchange chain.
- `next.exchange(request)` returns `Mono<ClientResponse>`, not an already-completed `ClientResponse`.
- `ClientResponse` holds status, headers, cookies, and body as a publisher.
- Merely **creating the Mono** does not necessarily start network I/O; the request executes when the pipeline is subscribed.
- A filter can **short-circuit** without calling `next`, but requires an explicit policy reason and must never fabricate 2xx responses when upstream was not called.

### 13.1. Example: Adding Metadata to Requests

```java
ExchangeFilterFunction clientMetadata =
    (request, next) -> {

        ClientRequest enriched =
            ClientRequest.from(request)
                .header("X-Integration-Client", "catalog-v1")
                .build();

        return next.exchange(enriched);
    };

WebClient catalog = WebClient.builder()
    .baseUrl(
        "https://catalog.partner.example.invalid")
    .filter(clientMetadata)
    .build();
```

This is a Spring Framework 6.x example. In real applications, `X-Integration-Client` must be partner-approved metadata, contain no user IDs/tokens, and not break request signatures. Never use `ClientRequest.from(request).url(untrustedUri)` to silently change a request's origin.

### 13.2. Filter Order Can Be Adjusted in mutate()

```java
WebClient filtered = catalog.mutate()
    .filters(filters -> {
        // Insert at the front of the new client's filter list.
        filters.add(0, observationFilter);
    })
    .build();
```

`observationFilter` is an application-created filter not defined in this snippet. `mutate()` creates a newly configured client without mutating the old `WebClient`; in Spring Boot, verify customizers and ordering when composing clients. Avoid mutating repeatedly per user request if doing so constructs new connectors/pools or complicates lifecycles.

### 13.3. Filters Differ from defaultStatusHandler

`WebClient.Builder.defaultStatusHandler(...)` registers default status mappings for `retrieve()`. Per Spring Javadoc, default handlers **do not apply to `exchangeToMono()/exchangeToFlux()`**, because the callback handles the response directly. Exchange-level filters see statuses for every exchange, yet business error mapping usually belongs in the gateway/`onStatus` to avoid wrong generic behavior across endpoints.

## 14. WebClient Filters: Adding Correlation IDs via Reactor Context

In a reactive service, an HTTP call can hop across threads. `ThreadLocal`/`MDC` do not automatically track identity across schedulers. Use `Reactor Context` or framework-configured observation/tracing context propagation.

```java
ExchangeFilterFunction correlationFilter =
    (request, next) ->
        Mono.deferContextual(context -> {

            String correlation = context.getOrDefault(
                "correlationId", "missing");

            // Correlation ID created/validated at trusted boundary.
            ClientRequest enriched =
                ClientRequest.from(request)
                    .headers(h -> h.set(
                        "X-Correlation-ID", correlation))
                    .build();

            return next.exchange(enriched);
        });

WebClient orders = WebClient.builder()
    .baseUrl(
        "https://orders.partner.example.invalid")
    .filter(correlationFilter)
    .build();

// Example scoped per subscription:
Mono<OrderDto> order = orders.get()
    .uri("/v1/orders/{id}", orderId)
    .retrieve()
    .bodyToMono(OrderDto.class)
    .contextWrite(ctx -> ctx.put(
        "correlationId", safeCorrelationId));
```

`safeCorrelationId` is an ID generated/validated at the boundary. `orderId` and `OrderDto` are application data. Never allow users to inject megabyte-sized headers, newlines, or secrets into correlation IDs.

### 14.1. Why Does deferContextual Live Inside the Filter?

If you read `Context` when constructing the bean, no subscriber context exists yet. Reading from a global field risks mixing requests from other users. `Mono.deferContextual` reads the context **at subscription time** strictly within the active chain, passing per-request metadata without mutable singletons.

### 14.2. Context Does Not Automatically Cross Every Async Library

`Reactor Context` attaches to reactive subscriptions, not as a global available inside JDBC threads, `CompletableFuture` callbacks, or manual `subscribe()` calls. When crossing into imperative code, use tested context-propagation configuration/hooks or pass metadata explicitly via method arguments. Never use context as a substitute for **authenticated principal validation** at the gateway boundary.

### 14.3. Prefer Tracing Libraries Over Hand-Rolled Trace Headers

Tracing libraries understand `traceparent` (W3C Trace Context), span lifecycles, and proper propagation. Manually generating a `traceparent` in a filter can break distributed traces or overwrite parent contexts. When using Micrometer Tracing/OpenTelemetry, rely on automatic instrumentation and add custom business correlation headers only when required by partner contracts.

## 15. WebClient Response Lifecycle: Forward or Release the Body

An `ExchangeFilterFunction` can inspect response statuses before the gateway calls `retrieve().bodyToMono(...)`. However, **the body is an owned stream**, not a string that can be read repeatedly.

### 15.1. Filter Observing Status and Returning the Response Intact

```java
ExchangeFilterFunction responseStatusMetric =
    (request, next) ->
        next.exchange(request)
            .doOnNext(response -> {
                recordHttpStatus(
                    request.method(),
                    response.statusCode().value());
            });
```

`recordHttpStatus` is an app-defined helper recording **bounded labels**, without raw user URLs. `doOnNext` **does not consume the body**; thus downstream `retrieve()`/`exchangeToMono` retains full rights to read the response. This is status observation only, not an end-to-end body latency metric.

### 15.2. Filter Converting 429 to an Error While Managing the Body

```java
ExchangeFilterFunction rateLimitFilter =
    (request, next) ->
        next.exchange(request)
            .flatMap(response -> {
                if (response.statusCode().value() == 429) {
                    return response.createException()
                        .flatMap(Mono::error);
                }
                return Mono.just(response);
            });
```

`createException()` builds an error carrying status/headers and reads/bounds the body per Spring codec configuration. The filter converts HTTP errors into exceptions for the gateway/resilience layer to classify. **Never** unconditionally return `Mono.error(new Exception(...))` and abandon the response without consuming/releasing the body. For huge error bodies, set `maxInMemorySize`/size limits and never log raw exception messages if they carry sensitive payloads.

### 15.3. If a Filter Discards a Response to Retry, It Must Release the Body

Illustrative auth-refresh concept for a replayable GET:

```java
ExchangeFilterFunction refreshOnce =
    (request, next) ->
        next.exchange(request)
            .flatMap(response -> {

                if (response.statusCode().value() != 401) {
                    return Mono.just(response);
                }

                // Do not blindly resend bodies/credentials.
                return response.releaseBody()
                    .then(refreshTokenForThisIdentity())
                    .flatMap(token -> {
                        ClientRequest retried =
                            ClientRequest.from(request)
                                .headers(h -> h.setBearerAuth(token))
                                .build();

                        return next.exchange(retried);
                    });
            });
```

`refreshTokenForThisIdentity()` is a **hypothetical** helper respecting authenticated identity/tenant, single-flight locking, and policy; the code illustrates the `releaseBody()` lifecycle only. **Do not apply directly** to all requests because:
- It could retry non-idempotent POST/PATCH calls.
- The old token may be revoked, or 403 may indicate insufficient scope.
- It can refresh infinitely when nested with outer retries.
- The body publisher may be one-shot.
- Redirects/destinations must be rechecked before attaching tokens.
- Refreshes must be capped at **one refresh** per logical operation.
- Standard OAuth2 clients already provide supported token managers and failure handlers, so avoid reinventing auth logic in generic filters.

**Principle:** a filter that handles/discards a response must **consume/release** the body, whereas a filter forwarding the response must never close it before the caller consumes it.

### 15.4. Reading and "Re-Attaching" the Body Is Not Free

If a filter calls `response.bodyToMono(String.class)` and constructs a new `ClientResponse` with the String body, it has:
- Buffered the entire body in memory.
- Broken streaming/backpressure semantics.
- Potentially dropped headers/trailers/cookies if rebuilt carelessly.
- Altered charset/compression/byte representation.
- Risked leaks/double-releases if pooled buffer ownership breaks.
- Skewed timeouts on multi-GiB bodies.

Only wrap responses when explicitly required, with body size caps, tests, and clear ownership; usually DTO validation/logging belongs in the **gateway** after decoding.

## 16. WebClient: Where Do Retries Belong in a Reactive Pipeline?

Given a source:

```java
Mono<ProductDto> read =
    catalog.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class);
```

Attaching `retryWhen(...)`:

```java
Mono<ProductDto> retried =
    read.retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(PartnerTransientException.class::isInstance));
```

`PartnerTransientException` must be produced by the gateway only from **genuinely transient errors** (429 within budget/`Retry-After`, 502/503/504, network I/O per contract). In Reactor, `Retry.backoff(2, ...)` means **up to 2 additional retries** after the initial attempt, not 2 total attempts.

Upon resubscription, the request is re-sent; that is safe only for replayable operations and bodies. Never use blanket `retryWhen` across all exceptions: JSON mapping errors, wrong-account 401s, 403, 404, 409, 422, or cancellation must generally not be retried blindly.

### 16.1. Retries Placed Inside a Filter Have a Different Scope

```java
ExchangeFilterFunction innerRetry =
    (request, next) ->
        next.exchange(request)
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100)));
```

**This snippet is not recommended** for production: it retries only the downstream **exchange Mono**, can miss errors occurring later while the gateway decodes the response body, and has no understanding of idempotency or 429 logic. HTTP 503 returns as a successful `ClientResponse` at the exchange level **unless a filter turns statuses into errors**. It also ignores `Retry-After` and could retry POSTs.

**Place resilience policies in the gateway/operation decorator**, which knows the HTTP method, business effects, body replayability, and overall deadline. Keep any transport-level retries tightly constrained and verify attempt counts via instrumentation.

### 16.2. When Are Request Tokens and Correlation Generated?

When a retry resubscribes, inner filters may execute again, yet data baked into `ClientRequest`/`Mono` may stay frozen or regenerate depending on `defer`/builders. `Idempotency-Key` must remain **one fixed value** across attempts; bearer tokens may need valid refreshes; attempt IDs may be regenerated per network exchange. Test rather than assuming all fields automatically update or persist.

### 16.3. Order of Retry / Bulkhead / RateLimiter

For an operation permitted to retry:

```text
TotalDeadline(
  CircuitBreaker(
    Retry(bounded, idempotent-only)(
      RateLimiter(each HTTP attempt)(
        Bulkhead(each HTTP attempt)(
          HTTP exchange
        )
      )
    )
  )
)
```

This is an **illustrative** architecture, not a mandatory order for every Resilience4j configuration. Decisions to make explicitly:
- Does the CircuitBreaker measure one logical call or each attempt?
- Does the RateLimiter apply per network attempt or per logical operation?
- Does the Bulkhead hold a permit during backoff or only during active network I/O?
- Does the timeout cover queuing, pool acquisition, DNS/TLS, body transfer, and backoff?
- Does the HTTP transport perform hidden auto-retries underneath?

A wrong ordering can trigger retry storms or hold permits while sleeping.

## 17. OAuth2: Use Spring Security Interceptors/Filters Within Proper Scope

With Spring Security OAuth2 Client, do not hand-roll `tokenProvider.get()` + `Authorization` headers in every service when the framework provides standard integration. Choose the OAuth2 client matching your **execution model**:

| Environment | Supported Integration | Scope to Check |
|---|---|---|
| Spring RestClient + Servlet/imperative | `OAuth2ClientHttpRequestInterceptor` | `OAuth2AuthorizedClientManager`, principal, client registration |
| Spring WebClient + reactive | `ServerOAuth2AuthorizedClientExchangeFilterFunction` | Reactive manager, authorized client context |
| Spring WebClient in Servlet app | `ServletOAuth2AuthorizedClientExchangeFilterFunction` | Servlet manager/repository/principal |
| Direct JDK HttpClient | Application-managed OAuth2 token component | Manual headers, retries, identity isolation |
| Apache/OkHttp | Token provider + client-specific interceptor | Credential scope and redirects |

### 17.1. RestClient with OAuth2ClientHttpRequestInterceptor

```java
@Bean
RestClient partnerRestClient(
        OAuth2AuthorizedClientManager authorizedClientManager) {

    OAuth2ClientHttpRequestInterceptor oauth =
        new OAuth2ClientHttpRequestInterceptor(
            authorizedClientManager);

    return RestClient.builder()
        .baseUrl(
            "https://inventory.partner.example.invalid")
        .requestInterceptor(oauth)
        .build();
}
```

This is a **minimal configuration** using Spring Security OAuth2 Client. Production must configure `clientRegistrationId` and principal resolution for the proper service-account/user identity, set up OAuth2 authorized client storage, failure handlers/token eviction, and outbound URL allowlists. When calling multiple partners, never set one registration/token as default for all requests.

### 17.2. Reactive WebClient OAuth2

```java
@Bean
WebClient partnerWebClient(
        ReactiveOAuth2AuthorizedClientManager manager) {

    ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return WebClient.builder()
        .baseUrl(
            "https://inventory.partner.example.invalid")
        .filter(oauth)
        .build();
}
```

This sample uses Spring Security's reactive OAuth2 client; when using `ReactiveOAuth2AuthorizedClientManager`, you may need a `ReactiveOAuth2AuthorizationFailureHandler` to evict invalidated authorized clients. Do not assume every 401 automatically refreshes properly and retries requests. Be especially careful with `setDefaultOAuth2AuthorizedClient(true)` because every outbound request through that client could receive the current token, leaking credentials if URIs/redirects are unlocked.

### 17.3. Identity-Scoped Token Cache

`AuthorizedClient` is not a global token string. Tokens have scope, audience, principal, registration, and expiry. When a singleton `WebClient` serves users A and B:
- Never store `lastAccessToken` on the filter instance.
- Never use mutable static fields for auth.
- Never read user A's token from `ThreadLocal` inside reactive subscriber B.
- Never "fall back" to stronger machine credentials when a user token is missing unless explicitly allowed by business contract.
- Never send user tokens to caller-supplied third-party URLs.

The auth filter merely attaches the right credential; **the gateway must still authorize** the caller and endpoint before issuing the request.

## 18. Header Propagation and Redaction in Multi-Tenant Integrations

Common headers encountered:

| Header | Safe to Propagate? | Rule |
|---|---|---|
| `traceparent`/`tracestate` | Yes, via tracing library | Never overwrite parent spans manually |
| `X-Correlation-ID` | Yes if contract allows | Validate length/charset, no PII |
| `Authorization` | **Never copy inbound by default** | Mint/select outbound token for exact audience/scope |
| `Cookie` | Never copy blindly | Enforce domain/path/secure/tenant isolation |
| `X-API-Key` | Partner-specific credential only | Secret manager, redact |
| `Idempotency-Key` | Yes per logical operation contract | Stable across retries, never per attempt |
| `X-Forwarded-For`/`Forwarded` | Never propagate arbitrary inbound values | Trust proxy boundary |
| `Host` | Connector/HTTP layer | Never override to enable SSRF/virtual host bypass |
| `Content-Length` | Body encoder/transport | Never set manually for streaming/unknown length |
| `Accept` | Gateway/codec | Content negotiation |
| `User-Agent` | Non-sensitive client identity | Versioned, no user info |
| `Retry-After` | Response header | Parse numeric seconds or HTTP-date |
| `ETag`/`If-None-Match` | Cache/conditional layer | Representation-specific, does not replace business version |

### 18.1. Origin Trust for Headers Is Part of the Contract

A client configured to call `https://billing.partner.example.invalid` that also allows arbitrary URIs via `.uri(URI)` makes default auth headers dangerous. Enforce **one client per trust boundary**, route allowlists, and egress checks. A builder `baseUrl` does not stop callers from passing an overriding absolute URI; the application contract must forbid it unless permitted.

### 18.2. Never Blindly Forward Incoming JWTs Outbound

User JWTs usually carry an `aud` intended for the current service, not the partner. Forwarding them to a partner can violate audience/scope/privacy constraints. When delegated access is needed, use token-exchange/on-behalf-of flows per identity provider and API contract. Authentication does not grant authorization to every upstream.

## 19. WebClient Filters and Reactor Netty Transport: Place Hooks at the Right Layer

Example `WebClient` using a Reactor Netty connector with pooling and response timeout:

```java
ConnectionProvider provider =
    ConnectionProvider.builder("inventory-pool")
        .maxConnections(50)
        .pendingAcquireMaxCount(100)
        .build();

HttpClient netty = HttpClient.create(provider)
    .responseTimeout(Duration.ofSeconds(5));

ReactorClientHttpConnector connector =
    new ReactorClientHttpConnector(netty);

WebClient client = WebClient.builder()
    .baseUrl(
        "https://inventory.partner.example.invalid")
    .clientConnector(connector)
    .filter(correlationFilter)
    .build();
```

`ConnectionProvider`/`HttpClient` belong to Reactor Netty; `ReactorClientHttpConnector` belongs to Spring WebFlux. In production, **manage pool lifecycles** (`provider.dispose()` on app shutdown) or use Reactor Netty global resources once with a clear strategy. Never create a new `ConnectionProvider` on every outbound request.

### 19.1. ResponseTimeout Is Not the Total Job Timeout

Netty's `responseTimeout` is a transport-level response timeout following backend semantics. It does not automatically cover queue waits, DNS/TLS, entire file uploads/downloads, backoff, or all retries. Enforce operation deadlines at the gateway scope alongside per-phase network timeouts.

### 19.2. TLS/mTLS/Proxy Live at the Connector

Never install `trustAll` or disable certificate hostname validation in a filter—filters are not the TLS trust layer. Configure SSL contexts, key/trust material, DNS, proxies, connection pooling, and redirect policies on the transport, then integration-test against an HTTPS test server with proper certificates/SANs.

### 19.3. Connection Acquire Timeout and Bulkheads Are Different

A pool with `maxConnections=50` bounds connections, not 50 logical HTTP requests (HTTP/2 supports multiple streams per connection). Gateway bulkheads bound in-flight business operations per partner/tenant, while pool limits protect sockets. Monitor both levels.

## 20. Filter Short-Circuiting: When Is Skipping `next` Allowed?

An `ExchangeFilterFunction` can return `Mono.error(...)` or a synthetic `ClientResponse` without calling `next`. This can be appropriate under specific conditions:

- Destination URI rejected by security allowlist.
- Bulkhead capacity exhausted and policy requires fail-fast.
- CircuitBreaker is OPEN (depending on placement).
- Request lacks mandatory per-identity auth context.
- Test stub/filter explicitly designed to avoid network calls.

**However**, returning `ClientResponse.create(HttpStatus.OK).body("{}").build()` just to "avoid errors" when upstream is down hides failures and turns fabricated data into success. Fallbacks belong at the business layer with explicit typed/stale policies and distinct metrics/statuses.

### 20.1. Never Drop the Body If a Filter Consumes a Response

If a filter receives a `ClientResponse` and decides to short-circuit afterward, it must call `response.releaseBody()` or consume properly per contract before propagating an error/fallback. Never just return `Mono.empty()` and abandon a pooled body.

### 20.2. Filters Are Not Authorization Oracles

A filter can check destination/scheme and token presence, but cannot decide whether the caller is authorized to **view order 42** without business context. Authorization must be enforced at the gateway/business boundary, and the partner server enforces permissions on its side as well.

## 21. HTTP Status Mapping Belongs Where the Partner Contract Is Understood

The same HTTP status can mean different things:
- `404` on Catalog GET: product does not exist (business not-found).
- `404` on Payments POST: endpoint changed or payment ID missing (requires reconciliation).
- `409` on PUT: optimistic concurrency conflict.
- `409` on POST with `Idempotency-Key`: key reused with a different payload.
- `412`: precondition failed / ETag version conflict.
- `422`: validation errors, fix the request.
- `429`: server rate-limited, apply `Retry-After` and client budget.
- `503`: may be transient, yet a response may still carry contract content.

If a global filter turns all 404s into `RuntimeException("Partner unreachable")`, the CircuitBreaker can miscount business not-founds as network outages. Use a **typed partner error decoder** or endpoint-specific `retrieve().onStatus`/`exchangeToMono`.

### 21.1. WebClient.exchangeToMono Error Handling

```java
Mono<OrderDto> result = orderWebClient.get()
    .uri("/v1/orders/{id}", orderId)
    .exchangeToMono(response -> {

        int status = response.statusCode().value();

        if (status == 200) {
            return response.bodyToMono(OrderDto.class);
        }

        if (status == 404) {
            return response.releaseBody()
                .then(Mono.error(
                    new OrderMissingException(orderId)));
        }

        return response.createException()
            .flatMap(Mono::error);
    });
```

`OrderMissingException` is an application-defined business exception. `exchangeToMono` handles the body exactly once inside the callback; **never** store `ClientResponse` to read outside the callback without understanding release semantics. When using `retrieve()`, `onStatus` works well; avoid configuring two conflicting error-handling layers.

### 21.2. Why Do 4xx Bodies Need Size Caps?

A partner may return a 10 MiB HTML gateway error page or JSON containing stack traces/PII. Reading the whole response body into exception messages/logs leaks data and causes OOM. Cap codec buffers, extract only safe `errorCode`/`requestId` fields, and **redact** raw bodies. Drain/release bodies properly so the pool can reuse connections when permitted.

## 22. Logging and Tracing: Measure the Right Scope

A request has at least three timing scopes:

```text
Business operation:
    authorization + cache + 0..N attempts + backoff + DTO mapping

HTTP attempt:
    pool acquire + DNS/connect/TLS + headers + body + response

Transport phases:
    DNS / connect / TLS handshake / write / response wait / read
```

### 22.1. Micrometer Observation for Spring Clients

Spring Framework supports HTTP client observations named `http.client.requests` when `ObservationRegistry` is configured on `RestClient`/`WebClient`. Per the Spring observability reference, observations cover the exchange and attach status, outcome, error, and URI template tags.

If Spring Boot already auto-configures Observations, **do not** register a manual interceptor emitting duplicate metrics under the same name without a clear reason. Place tracing logic in compatible Observation/Tracing layers and check actual metric cardinality and sampling.

### 22.2. Safe Cardinality

Wrong:

```text
http_client_requests{uri="https://partner/orders/987654?token=secret"}
```

Better:

```text
http.client.requests{
  client.name="orders-partner",
  method="GET",
  uri="/v1/orders/{id}",
  status="200",
  outcome="SUCCESS"
}
```

Recording raw `orderId` in labels creates unbounded cardinality and can expose PII. Keep `Bearer`/Cookie/signed URLs out of span events, logs, and baggage.

### 22.3. Logical Operation Metrics vs. Per-Attempt Metrics

If an order lookup has 1 logical call and 3 network attempts, track:
- `partner.operation.requests.total=1`.
- `partner.http.attempts.total=3`.
- `partner.retry.attempts.total=2`.
- `partner.operation.duration` including backoff/decoding.
- `partner.http.attempt.duration` per request/exchange.

Never treat 3 × logical call latency as the business SLO, or equate a transient 503 attempt with an overall operation failure if a retry subsequently succeeded.

## 23. Body Streaming, Backpressure, and Pooled DataBuffers

`WebClient` can read responses as `Flux<DataBuffer>`, SSE/NDJSON, or file downloads; requests may be `FileSystemResource`, `Flux<DataBuffer>`, or multipart. A generic filter that reads the whole body into a `String` breaks streaming:

- Increases heap/direct memory with body size.
- Breaks backpressure, cancellation, and incremental processing.
- Can close or leak pooled Netty buffers.
- Turns a one-shot publisher into a non-replayable body.
- Delays status/first-byte latency while awaiting the full body.
- Can overflow codec `maxInMemorySize` (`DataBufferLimitException`).

### 23.1. DataBuffer Ownership

When a filter merely **forwards the response**, never release `DataBuffer`s handed downstream. When **discarding** a response/buffer, release per Spring's ownership contract. `DataBufferUtils.release` and `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` help in some pipelines, though not all operators guarantee invoking discard hooks; test every cancellation path.

### 23.2. Never Force collectList() Just to Log

```java
// Anti-pattern:
Flux<DataBuffer> chunks = responseBody;
Mono<List<DataBuffer>> all = chunks.collectList();
```

On a 2 GiB response, `collectList()` retains every buffer reference; pooled buffers may leak if subsequent code mishandles ownership. For downloads, stream straight to file/object storage; log **byte counts and checksums** if formally allowed, never raw bytes.

### 23.3. Transport Interceptors Are Not the Best Place for DTO Validation

A filter does not know that `OrderDto.amount` must be positive or that `OrderDto.tenantId` must match the caller's tenant. Post-decode validation belongs in the **gateway**, which holds business scope. Doing it in a low-level filter forces parsing JSON twice and complicates response body lifecycles.

## 24. Cancellation and Resource Lifecycles in the Chain

A network request can be cancelled by:
- Caller disconnect.
- Reactive subscriber cancellation.
- Logical operation deadline.
- Circuit breaker/time limiter.
- Pod shutdown.
- Retry operator moving to a new attempt.
- Gateway/proxy stream reset.
- Server returning an error mid-upload/download.

### 24.1. Who Releases What?

| Resource | Typical Owner | What to Check |
|---|---|---|
| Blocking `ClientHttpResponse` | `RestClient`/handler or `exchange` code | Close if consumed directly |
| Reactive `ClientResponse` | `WebClient`/callback/consuming filter | Body consumed/released if discarded |
| Pooled `DataBuffer` | Publisher/consumer per ref-counting | No leaks or double-releases |
| File request `InputStream` | Request body publisher/adapter | Closed on complete/error/cancel |
| Connection lease | HTTP transport/pool | Never held past response close |
| Bulkhead permit | Holding decorator/operator | Released on complete/error/cancel |
| Circuit breaker observation | Resilience decorator | Records properly classified outcome |
| Trace span | Observation lifecycle | Ended exactly once per scope |
| Executor/scheduler | App runtime | Not created per call, shut down cleanly |
| Token refresh lock | Identity-scoped auth manager | Not held across unbounded network waits |
| Temp file | Staging owner | TTL/cleanup/reconciliation |

`doFinally(signal -> ...)` observes completion/cancellation in Reactor, but does not guarantee remote side effects rolled back or JDBC transactions aborted. Maintain explicit resource owners and test cancellation at the exact phase.

### 24.2. Retry Body Replayability

A consumed `InputStream` request body, a live `Flux<DataBuffer>`, or a one-shot multipart upload **does not become replayable** just because a filter calls `next.exchange` again. For side-effecting operations, retries require:
- An immutable staged file/replayable byte source.
- A stable operation idempotency key.
- A server deduplication/reconciliation contract.
- Bounded total deadline/backoff.
- Per-attempt metrics and cleanup.
- Clear transaction/cancellation semantics.

For PATCH/payment/multipart uploads lacking these guarantees, **never auto-retry in generic filters**.

## 25. JDK HttpClient 17: No High-Level Interceptor Chain Like Spring's

`java.net.http.HttpClient` provides `send`, `sendAsync`, `HttpRequest.Builder`, `BodyPublisher`, `BodyHandler`, and client options such as `cookieHandler`, `authenticator`, `proxy`, `followRedirects`, and `sslContext`. However, **it has no standard `requestInterceptor(...)`/`filter(...)` API** equivalent to `RestClient`/`WebClient`.

### 25.1. Choose Composition/Decorators at the Application Boundary

A JDK-client gateway can explicitly control:
- Approved URIs.
- HTTP method/body/headers.
- Per-request deadlines.
- Partner-specific credentials.
- Operation-scoped retry policies.
- Typed response/error mapping.
- Observation/redaction.

```java
public final class JdkCatalogGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI baseUri;

    public JdkCatalogGateway(
            HttpClient http,
            ObjectMapper mapper,
            URI baseUri) {
        this.http = http;
        this.mapper = mapper;
        this.baseUri = baseUri;
    }

    public ProductDto getProduct(String productId)
            throws IOException, InterruptedException {

        // productId must be validated/encoded per API contract.
        URI uri = baseUri.resolve(
            "/v1/products/" + encodePathSegment(productId));

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("X-Integration-Client", "catalog-v1")
            .GET()
            .build();

        long started = System.nanoTime();

        try {
            HttpResponse<String> result =
                http.send(request,
                    HttpResponse.BodyHandlers.ofString());

            recordAttempt(
                "GET", result.statusCode(),
                System.nanoTime() - started);

            if (result.statusCode() == 404) {
                throw new ProductMissingException(productId);
            }
            if (result.statusCode() != 200) {
                throw new PartnerHttpException(
                    result.statusCode());
            }

            return mapper.readValue(
                result.body(), ProductDto.class);
        } catch (IOException | InterruptedException ex) {
            recordIoFailure(
                "GET", ex.getClass().getSimpleName());
            throw ex;
        }
    }
}
```

Helpers `encodePathSegment`, `recordAttempt`, `recordIoFailure`, and exceptions must be provided by your application; this snippet shows **where responsibilities live**, not a standalone runnable class. `ProductDto` is a domain DTO. Never construct arbitrary URLs from unencoded `productId` values; prevent `/`, `..`, fragment/query injection per contract.

**Why avoid subclassing/wrapping `HttpClient` to build a universal interceptor?** `HttpClient` is an abstraction with many methods/lifecycles; a custom wrapper would need to preserve `sendAsync`, `BodyHandler`, WebSocket, redirects, executors, SSL/auth/cookie configs, and cancellations. For a small set of adapters, composition around `send` is clearer and far less risky than a simulated "global hook."

### 25.2. sendAsync Completion Does Not Mean Business Operation Completion

`HttpClient.sendAsync(request, BodyHandlers.ofString())` returns a `CompletableFuture<HttpResponse<String>>` that completes when the body handler finishes. When chained with `thenApply(mapper::read...)` or a DB sink, HTTP future completion **does not mean** the full business workflow completed.

If using `whenComplete` for metrics, distinguish whether the span measures HTTP body collection, DTO decoding, or DB persistence. Never auto-retry a side-effectful `CompletableFuture` by rebuilding the request without idempotency.

### 25.3. JDK BodySubscriber/BodyPublisher Belong to Another Layer

Custom `BodyPublisher` or `BodySubscriber` implementations manage bytes/streams, cancellation, and flow control. Do not misuse them as a shortcut to log request headers or decide what 404 means. Write custom subscribers/publishers only when you genuinely need streaming/multipart/byte-level signing/metrics and understand `Flow.Subscription` ownership.

## 26. Apache HttpClient 5: Protocol Interceptors Differ from Execution-Chain Interceptors

Apache HttpClient 5 offers at least two extension levels:

1. **Protocol processor interceptors:** `HttpRequestInterceptor` and `HttpResponseInterceptor`, typically inspecting or modifying HTTP headers/protocol metadata.
2. **Execution-chain handlers:** `ExecChainHandler` via `HttpClientBuilder.addExecInterceptorFirst/Last/Before/After`, wrapping request execution; relative placement vs. routing, redirects, retries, and caching layers is critical.

These two mechanisms are not interchangeable. A protocol interceptor registered on the HTTP processor does **not necessarily** execute once per logical application call if the execution chain runs redirects or automatic retries.

### 26.1. Protocol Interceptors Example

```java
CloseableHttpClient apache = HttpClients.custom()
    .addRequestInterceptorLast(
        (request, entityDetails, context) -> {
            // Add non-sensitive headers only.
            request.addHeader(
                "X-Integration-Client", "catalog-v1");
        })
    .addResponseInterceptorLast(
        (response, entityDetails, context) -> {
            int status = response.getCode();
            recordStatusClass(status / 100);
        })
    .disableRedirectHandling()
    .build();
```

`recordStatusClass` is app-defined and records only 2xx/4xx/5xx groups. `HttpRequestInterceptor.process` in HttpCore5 takes three arguments (`HttpRequest, EntityDetails, HttpContext`), different from Spring's `ClientHttpRequestInterceptor.intercept(HttpRequest, byte[], execution)`. `request.addHeader` can create duplicates across interceptors; use `setHeader` per contract when a single header value is required.

### 26.2. Execution Chain and Auto-Retries

```java
CloseableHttpClient apache = HttpClients.custom()
    .disableAutomaticRetries()
    .disableRedirectHandling()
    .build();
```

Disable automatic retries/redirects only when that matches the adapter's chosen policy; alternatively configure `setRetryStrategy(HttpRequestRetryStrategy)` and an explicit redirect strategy per partner contract. An application using Resilience4j retries at the gateway while **unaware** that Apache transport also auto-retries will send more attempts than intended.

A poorly written `ExecChainHandler` can skip cleanup or re-invoke the inner chain with a non-repeatable entity. If you only need application-level auth/correlation/error mapping, prefer RestClient interceptors/gateway decorators. Reserve Apache exec interceptors for genuinely transport-specific needs, tested against your exact Apache version.

### 26.3. Apache HttpClientContext and Cookie/Session Isolation

`HttpClientContext` can carry `CookieStore`/request-specific state. A pool can sometimes be shared across users, but **cookie stores/authenticated contexts** must be isolated per identity. Never set a user-bound `CookieStore` via `HttpClients.custom().setDefaultCookieStore(...)` if the same client serves multiple tenants.

### 26.4. What Protocol Interceptors Measure

A response interceptor sees HTTP response headers, yet the application may fail later on I/O/JSON while reading the body. Therefore, if a response interceptor marks "call succeeded" on status=200, that metric may not reflect the **complete business operation**. Track attempt/network phases separately from operation outcomes.

## 27. OkHttp: Application Interceptors vs. Network Interceptors

OkHttp provides two hook points:
- `OkHttpClient.Builder.addInterceptor(...)`: **application interceptor**. Sees one high-level application call; can short-circuit per API and observes the final result after internal redirects/retries. Typically not re-invoked per internal network exchange.
- `OkHttpClient.Builder.addNetworkInterceptor(...)`: **network interceptor**. Runs for each actual network request/response when a network exchange happens; observes redirects/revalidations/compression metadata differing from the application layer. Does not run when served purely from cache without network I/O.

OkHttp `Interceptor.Chain.proceed(request)` forwards the request; **network interceptors must invoke `proceed` exactly once** and respect version-specific request/host/connection constraints. Application interceptors can orchestrate high-level retries, but must close prior responses and ensure replayable/idempotent bodies; never do so casually just to "patch over 5xx."

### 27.1. Application Interceptor Recording Metadata

```java
Interceptor appMetadata = chain -> {
    Request request = chain.request().newBuilder()
        .header("X-Integration-Client", "catalog-v1")
        .build();

    long started = System.nanoTime();

    Response response = chain.proceed(request);

    recordHttpResponse(
        request.method(),
        response.code(),
        System.nanoTime() - started);

    // DO NOT call response.close() here:
    // the caller still needs to read response.body().
    return response;
};

OkHttpClient client = new OkHttpClient.Builder()
    .addInterceptor(appMetadata)
    .followRedirects(false)
    .build();
```

`recordHttpResponse` is app-defined. If `chain.proceed` throws `IOException`, this sample does not record the failure metric; production adds `try/catch/finally` with bounded error classification. Do not claim `proceed` return timing measures end-to-end body consumption.

### 27.2. Network Interceptors Can Observe Multiple Exchanges

For an application GET that redirects A→B, an application interceptor may run **once**, while a network interceptor runs for both A and B. On a fresh cache hit, the network interceptor may **not run at all**. On conditional revalidation, a cached response pairs with a 304 network response; origin request counts differ from logical calls. This is why one interceptor metric cannot serve every layer.

### 27.3. EventListener for Observing Transport Phases

OkHttp also offers `EventListener` for DNS, connect, TLS, request headers/body, response headers/body phases, and call completion/failure. To measure per-phase durations, `EventListener` fits far better than estimating inside an application interceptor. `EventListener` is not a place to alter business payloads or select tenant authorization.

### 27.4. Caching and Interceptor Order

When configured, OkHttp `Cache` can serve responses from disk without network calls. Application interceptors observe the logical response; network interceptors may not observe cache hits. If user-scoped responses are cached on a shared client, enforce cacheability/identity isolation per HTTP semantics; `Cache-Control`/`Vary` alone do not replace business authorization.

## 28. Spring Cloud OpenFeign/Feign: RequestInterceptor Runs at Template Rendering

Feign provides `RequestInterceptor`, applied to `RequestTemplate` while building requests. It fits default headers like correlation metadata; it is **not** an exact equivalent of WebClient's `ExchangeFilterFunction` processing reactive `Mono<ClientResponse>`.

```java
public final class PartnerFeignHeaders
        implements feign.RequestInterceptor {

    @Override
    public void apply(feign.RequestTemplate template) {
        template.header(
            "X-Integration-Client", "inventory-v1");
    }
}
```

OpenFeign/Spring Cloud versions offer `Decoder`, `ErrorDecoder`, `Retryer`, `Capability`, and builder/response hooks. These hooks have specific ordering and lifecycles; verify your exact version and auto-configuration. `ErrorDecoder` should map statuses per API contract; `RequestInterceptor` must never hold a global `currentUserToken`.

### 28.1. Declarative Clients Do Not Automatically Guarantee Retries or Circuit Breaking

`@FeignClient` makes calls look like Java methods, yet underlying HTTP calls still have network/failure semantics. Spring Cloud OpenFeign's default retry policy may differ from core Feign; do not guess from annotations. Inspect the injected `Retryer` and actual Resilience4j/CircuitBreaker wrapping. A side-effectful POST must not auto-retry just because the interface method returns `OrderReceipt`.

### 28.2. Feign vs. Spring HTTP Interfaces

Feign templates/encoders/decoders/errors belong to Feign; Spring `@HttpExchange` proxies can run on `RestClient`/`WebClient` via adapters. Before adding a "global interceptor," check **which client actually runs at runtime** and whether that hook is invoked.

## 29. Spring HTTP Interfaces: Proxies Do Not Replace Extension Layers

Spring lets interfaces declare HTTP operations:

```java
@HttpExchange("/v1/products")
public interface ProductHttpApi {

    @GetExchange("/{id}")
    ProductDto getProduct(
        @PathVariable("id") String productId);
}
```

Creating a `RestClient`-backed proxy:

```java
RestClient catalog = RestClient.builder()
    .baseUrl(
        "https://catalog.partner.example.invalid")
    .requestInterceptor(
        new PartnerRequestMetadataInterceptor())
    .build();

HttpServiceProxyFactory proxyFactory =
    HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(catalog))
        .build();

ProductHttpApi api =
    proxyFactory.createClient(ProductHttpApi.class);
```

These classes live in `org.springframework.web.service.invoker` and `org.springframework.web.client.support.RestClientAdapter` (Spring 6.2). `@HttpExchange`/`@GetExchange` declarations do not replace `RestClient` request factories, interceptors, TLS, timeouts, or status mappings. A declarative HTTP proxy **expresses a contract**, not a network/credential security boundary.

### 29.1. Contract vs. Adapter Responsibilities

The interface defines:
- HTTP method, path, query/header parameters, and DTO signatures.
- Scope of a single API operation.

Adapter configuration defines:
- Base URL, client registration, transport, TLS, pool, proxy.
- Filters/interceptors, observation, timeouts.
- Error mapping and resilience wrappers.

Gateway/business services define:
- Caller authorization, tenant scope.
- Idempotency, business outcomes, orchestration.
- Data validation and mapping to domain models.

Never let an annotated interface accept arbitrary absolute URLs from callers when the partner has only one approved origin.

## 30. Designing Integration Adapters: Clear Boundaries Beat "Stacking Filters"

A codebase can separate concerns like this:

```text
integration/
  partner/
    inventory/
      InventoryGateway.java       // business-facing port
      InventoryAdapter.java       // partner contract + DTO mapping
      InventoryApi.java           // declarative HTTP interface (optional)
      InventoryErrorMapper.java   // status -> typed errors
      InventoryClientConfig.java  // RestClient/WebClient bean + TLS/pool
      InventoryResilience.java    // retry/deadline/bulkhead policy
      InventoryObservability.java // low-cardinality metrics + redaction
      InventoryDtos.java          // upstream wire format only
    billing/
      BillingGateway.java
      BillingAdapter.java
      BillingClientConfig.java
      BillingIdempotency.java
    shared/
      RequestMetadataFilter.java
      ResponseStatusMetrics.java
      DestinationPolicy.java
```

This is an **illustrative package layout**, not a directive to create these files in the current task. The goal is one clear owner per policy, easy testing, and no accidental coupling of concerns.

### 30.1. Define Ports by Business Intent, Not HTTP Verbs

```java
public interface OrderGateway {
    OrderReceipt submit(
        AuthenticatedPartnerContext context,
        CreateOrder command,
        OperationId operationId);
}
```

`AuthenticatedPartnerContext` is not a raw user-supplied tenant string; it must be constructed after authentication/authorization. `OperationId` is created **once** per logical order submission and persisted durably if retry/reconciliation is needed.

Inside the adapter:
- Map `CreateOrder` to the partner DTO.
- Build the request to the fixed partner origin.
- Attach `Idempotency-Key` from `operationId`.
- Coordinate timeouts/retries only if supported by the partner.
- Map 201/202/409/422/429/503 per contract.
- Return `OrderReceipt` or a typed failure without exposing raw HTTP responses to the business domain.

### 30.2. Semantic Retry Decorator

```java
public final class ResilientOrderGateway
        implements OrderGateway {

    private final OrderGateway delegate;
    private final RetryPolicy retry;
    private final TimeBudget deadline;

    @Override
    public OrderReceipt submit(
            AuthenticatedPartnerContext ctx,
            CreateOrder cmd,
            OperationId operationId) {

        // Pseudocode: retry only when idempotency is guaranteed
        // upstream for operationId and the body is replayable.
        return retry.executeWithin(deadline,
            () -> delegate.submit(ctx, cmd, operationId));
    }
}
```

`RetryPolicy`/`TimeBudget` are application abstractions/pseudocode; this snippet will not compile without definitions. The **gateway decorator** sees `operationId` and business semantics; a generic interceptor sees only `POST` and `byte[]`, lacking enough context to avoid duplicates.

### 30.3. Ordered Auth and Business Validation

Before issuing HTTP, the adapter/gateway must ensure:
- Caller is authorized to submit orders in the tenant.
- Partner/client registration matches tenant/audience.
- Input DTO is valid, size-bounded, and path/query segments are encoded.
- Idempotency key is stable.
- Operation deadline and capacity budget exist.
- Destination allowlist is enforced.

After HTTP, the adapter must:
- Read status/headers/body per contract.
- Distinguish accepted/committed/unknown.
- Never treat timeout as proof the server did not process.
- Validate returned entity IDs and partner scope.
- Update outbox/ledger/reconciliation when side effects exist.

## 31. Interceptors, Caches, Cookies, and Redirects Easily Create Unintended Vulnerabilities

An HTTP client may combine several **stateful** features:

| Component | Risk Scenario | Proper Boundary |
|---|---|---|
| Default bearer token | Sending service A's token to host B | Separate clients/trust boundaries, URL policy |
| `CookieStore` | User A's session used for user B | Per-identity jar or cookies disabled |
| HTTP cache | User A's cached response served to B | `no-store`/`private` + identity isolation |
| Automatic redirect | `Authorization` header follows redirect unchecked | Disable/validate cross-origin redirects |
| Retry strategy | POST replayed after unknown outcome | Idempotency/reconciliation |
| Connection pool | Pool exhaustion slows entire service | Per-partner bulkhead, pool acquire timeout |
| DNS/proxy | Connects to disallowed internal IP | DNS/IP/egress controls at connect boundary |
| Logging filter | Exposes signed URLs/tokens/error bodies | Redaction, no-body logging |
| Compression/filter | Gzipped body mismatches request signature | Canonical byte-level signing contract |

### 31.1. A Spring Filter Is Not the Sole SSRF Defense

A filter can check `request.url().getHost()`, yet DNS can resolve an allowed host to an internal IP, a proxy can reroute, or redirects can point elsewhere. For user-controlled destinations, enforce:
- `https` scheme allowlist.
- Exact host/port allowlist.
- IP/CIDR policy at the connection/resolver/egress layer.
- Per-hop redirect revalidation or redirects disabled.
- TLS hostname verification.
- Credential scoping per approved origin.

Never add a single `.filter(allowlist)` and conclude SSRF is fully mitigated without checking transport configuration.

### 31.2. Do Not Rely on HttpOnly/SameSite as Policy for Java Background Clients

`HttpOnly`/`SameSite` are primarily browser semantics. A `WebClient.cookie("SID", value)` or manual `Cookie` header in an interceptor can bypass `Domain`/`Path`/`Secure`/expiry jar policies. When cookie sessions are needed, use an identity-scoped store and verify match rules before sending requests.

## 32. Request Signing / HMAC: An Extension Requiring a Byte-Level Contract

A partner API requires:

```text
X-Signature = HMAC(secret, method + path + canonicalHeaders + bodyDigest)
```

This is tricky because the signature depends on the **final canonical representation**:
- Which headers are included in the signature?
- When are URI paths/queries encoded/normalized?
- Could the JSON serializer change whitespace/field order after signing?
- Does the HTTP library add `Content-Length`/`Host`/`Content-Encoding` automatically?
- Is the body replayable?
- How are key rotation and timestamp/nonce clock skew handled?
- On retry, can the same signature be reused or must a new signature be computed over the **exact same payload bytes**?
- If signing in an app interceptor inspects `byte[]`, what are the memory overhead and streaming upload implications?

### 32.1. Never Sign a DTO and Let a Codec Re-Serialize It

Wrong:
1. Serialize object to JSON string A, sign A.
2. RestClient message converter re-serializes object to JSON B.
3. Converter settings alter field order/timestamp precision → body B differs from A.
4. Server computes signature over B → mismatch.

Better: deterministically encode bytes **once**, compute the digest/signature over those bytes, and send those exact signed bytes; or use a signing library integrated with the transport/codec and test canonicalization. For streaming files, use a signing scheme with official streaming/chunked signature support instead of `readAllBytes` on 2 GiB.

### 32.2. Ownership and Security of Signing Keys

Retrieve secret/HMAC/private keys from a secret manager/KMS; never hardcode or log signature inputs containing PII. Key rotation and expiry are security policies, not a "header helper." When a request carries a stable `Idempotency-Key`, per-attempt signatures may update timestamps, while the **business operation ID must stay fixed** per contract.

### 32.3. Request Content-Length and Compression

A filter manually setting `Content-Length` or gzipping payloads can conflict with body encoders and cause truncated or stalled requests. Let the transport/codec manage framing and compression whenever possible. If byte-level intervention is unavoidable, test both HTTP/1.1 and HTTP/2 (HTTP/2 does not use HTTP/1.1 chunked transfer coding).

## 33. Distinguishing Timeouts, Retries, Circuit Breakers, and Fallbacks by Scope

### 33.1. Per-Attempt vs. Overall Deadline

Suppose:
- Pool acquire max 500ms.
- Connect 2s.
- Response 5s.
- 2 retries with backoff.
- Total user SLO 8s.

A retry policy running 3 attempts × 5s + backoff can **exceed 8s** if only network timeouts are set. Enforce an operation-level deadline at the outer scope and pass remaining budget into each attempt. Never raise every filter's timeout "for safety" without analyzing total elapsed time.

### 33.2. Circuit Breaker Failure Classification

Circuit breakers should count outages/transport/5xx failures as allowed by business policy; 404 product missing or 422 invalid DTO are not necessarily dependency failures. A generic filter lacks domain semantics and must not count every 4xx as a broken partner.

### 33.3. RateLimiter and Bulkhead

Rate limiters follow partner quotas, sometimes partitioned per tenant; bulkheads cap concurrent requests/capacity. They can wrap the logical operation or each attempt, but must be **explicitly defined and measured**. Do not hold a bulkhead permit across retry backoff if policy expects release, and never leak permits when a Reactor subscription is cancelled.

### 33.4. Fallbacks Must Be Explicitly Marked as Fallbacks

A stale public catalog value may serve as a conditional fallback tagged with "stale" metadata. A cached payment outcome or user permission must never be returned as a fake 200 to hide 503 when business requires correctness. Never use a filter returning empty JSON with status 200 as generic failure recovery.

## 34. Test Each Extension Layer Before Testing the Whole Pipeline

| Layer | Independent Test | Required Evidence |
|---|---|---|
| Gateway | Maps 404/409/422/202 and DTOs | Typed result/error |
| Auth filter | Token matches principal/client registration | No cross-tenant/cross-origin leak |
| Correlation filter | Valid header, preserves stable logical ID | No PII, no mutation |
| Retry decorator | 429/503/network vs. 400/409/422 | Exact attempts, budget, backoff |
| Idempotency owner | POST 2 attempts | Same operation key, same payload |
| RateLimiter | 100 attempts against quota | Quota respected, no busy loop |
| Bulkhead | Slow HTTP requests and queued callers | In-flight cap, cancellation releases |
| CircuitBreaker | 5xx sequence and 404 business case | Accurate failure classification |
| Error mapping | 201/202/204/404/409/429/503 | Proper body/status handling |
| WebClient `releaseBody` | 401/429 short-circuit | No `DataBuffer`/connection leaks |
| RestClient interceptors | Chain order and response closure | Execute once, no premature close |
| Apache protocol hooks | HTTP/1.1/HTTP/2, auto retry/redirect | Exact hook frequency |
| OkHttp app/network | Cache hit, redirect, retry | Logical vs. wire counts |
| Logging | Sensitive headers/body/query | Redaction/no payload leaks |
| TLS/proxy | Hostname mismatch/redirect/IP | Proper rejection |
| Streaming | Large body, cancel/slow server | Bounded memory, handle cleanup |
| Observability | Request/error/cancel | No double-counting, bounded cardinality |

**Do not only mock the RestClient/WebClient bean and assert a method was called.** You need at least integration tests with a real/stub HTTP server to verify headers on the wire, attempt counts, and body lifecycles.

## 35. Unit Testing WebClient Filters with a Fake ExchangeFunction

A test can verify **filter transformations** without networking:

```java
@Test
void correlationFilterAddsValidatedHeader() {
    AtomicReference<ClientRequest> seen =
        new AtomicReference<>();

    ExchangeFunction fakeExchange = request -> {
        seen.set(request);
        return Mono.just(
            ClientResponse.create(HttpStatus.OK)
                .header(
                    HttpHeaders.CONTENT_TYPE,
                    MediaType.APPLICATION_JSON_VALUE)
                .body("{\"id\":\"p-42\"}")
                .build());
    };

    WebClient client = WebClient.builder()
        .exchangeFunction(fakeExchange)
        .filter(correlationFilter)
        .build();

    ProductDto product = client.get()
        .uri("https://catalog.partner.example.invalid"
            + "/v1/products/p-42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .contextWrite(ctx -> ctx.put(
            "correlationId", "corr-test-123"))
        .block(Duration.ofSeconds(2));

    assertNotNull(product);
    assertNotNull(seen.get());
    assertEquals(
        "corr-test-123",
        seen.get().headers()
            .getFirst("X-Correlation-ID"));
}
```

`correlationFilter`/`ProductDto` are components defined in earlier examples; tests can supply local filter/DTO fixtures. Here `block` is used **only on the JUnit test thread**, never on a Reactor Netty event loop. `ClientResponse.create` is a fake response for filter unit testing and **does not prove** TLS, redirects, HTTP encoding, or connection pooling. Dedicated HTTP integration tests are still required.

## 36. Testing RestClient Interceptor Order with an HTTP Stub

Use MockWebServer/WireMock to verify how many requests actually go out and which headers cross the wire. JUnit 5 test illustrating ordering of two `ClientHttpRequestInterceptor`s:

```java
@Test
void interceptorsRunInExpectedOrder() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(200).setBody("ok"));
        server.start();

        List<String> timeline =
            new CopyOnWriteArrayList<>();

        ClientHttpRequestInterceptor a =
            (req, body, next) -> {
                timeline.add("A-before");
                ClientHttpResponse response =
                    next.execute(req, body);
                timeline.add("A-after");
                return response;
            };

        ClientHttpRequestInterceptor b =
            (req, body, next) -> {
                timeline.add("B-before");
                ClientHttpResponse response =
                    next.execute(req, body);
                timeline.add("B-after");
                return response;
            };

        RestClient client = RestClient.builder()
            .baseUrl(server.url("/").toString())
            .requestInterceptor(a)
            .requestInterceptor(b)
            .build();

        assertEquals("ok",
            client.get().uri("status")
                .retrieve().body(String.class));

        assertEquals(List.of(
            "A-before", "B-before",
            "B-after", "A-after"), timeline);

        assertEquals(1, server.getRequestCount());

        RecordedRequest recorded =
            server.takeRequest(5, TimeUnit.SECONDS);
        assertNotNull(recorded);
        assertEquals("/status", recorded.getPath());
    }
}
```

Imports for `MockWebServer`/`RecordedRequest`/`MockResponse` depend on OkHttp MockWebServer 4.x/5.x; this is an integration test sample, not a full project. This test **does not prove** interceptors span total body read time; it verifies ordering, response path, and network call count.

### 36.1. Non-Happy-Path Cases That Must Be Tested

- A and B both setting `X-Correlation-ID`: define which owner wins instead of accidental "last wins."
- Requests with `Authorization`, `Cookie`, and query `signature=...`: test appender confirms logs **contain no** fixture secrets.
- Server resets mid-body: error propagates, stream/connection cleans up, subsequent requests do not hang.
- Large response body: interceptor does not materialize/copy for debugging.
- Redirect to another origin: auth/cookies are not sent outside the trust boundary.
- 503 followed by success: count **HTTP attempts** and interceptor executions.
- 204/no-body: interceptor does not attempt to parse JSON for logging.
- Framework-managed `Host`/`Content-Length` headers: not manually overridden.

## 37. Testing WebClient Filters: 401, Body Release, and Cancellation

### 37.1. A Filter Converting 401 to a Safe Exception

```java
@Test
void filterReleases401ResponseBeforeFailure() {
    ExchangeFunction stub = req -> Mono.just(
        ClientResponse.create(HttpStatus.UNAUTHORIZED)
            .header(
                HttpHeaders.CONTENT_TYPE,
                MediaType.TEXT_PLAIN_VALUE)
            .body("invalid token")
            .build());

    ExchangeFilterFunction authError =
        (request, next) ->
            next.exchange(request).flatMap(response -> {
                if (response.statusCode().value() == 401) {
                    return response.releaseBody()
                        .then(Mono.error(
                            new PartnerUnauthorizedException()));
                }
                return Mono.just(response);
            });

    WebClient client = WebClient.builder()
        .exchangeFunction(stub)
        .filter(authError)
        .build();

    StepVerifier.create(client.get()
            .uri("https://api.partner.example.invalid/protected")
            .retrieve()
            .bodyToMono(String.class))
        .expectError(PartnerUnauthorizedException.class)
        .verify();
}
```

`PartnerUnauthorizedException` is application-defined. This `StepVerifier` test checks only the filter path; it is **not sufficient** to prove pooled Netty `DataBuffer`s do not leak. Integration tests must use a server streaming large/slow bodies and monitor direct memory/connection pools/cancellation.

### 37.2. Testing Cancellation and Backpressure

Configure an HTTP test server to send headers and then stream the body very slowly. Subscribe via `WebClient.exchangeToFlux`, consume a few chunks, cancel, and verify:
1. The request stream is cancelled on the transport.
2. Pool active/pending metrics return to baseline within deadline.
3. Buffers and file handles do not grow unbounded across cycles.
4. Filters do not trigger retries after cancellation.
5. No body/PII is logged while debugging cancellation.
6. The server may have processed part of the request; tests do not assume remote rollback.

Use latches, controllable schedulers, `StepVerifier`, and bounded test deadlines; avoid arbitrary `Thread.sleep`.

### 37.3. End-to-End Retries Need an HTTP Stub

Stub attempt 1 returning `503 + Retry-After: 1` and attempt 2 returning `200`. For an operation marked idempotent:
- Assert **2 HTTP requests**, **1 logical operation**.
- Attempt IDs may differ; **`Idempotency-Key` must remain identical** if the operation has side effects and server support.
- Per-attempt quota is charged twice.
- Overall deadline covers backoff.
- 422 and 401 are not blindly retried.
- Non-replayable multipart POSTs are not automatically resent.
- Network errors after sending body leave an `UNKNOWN` outcome; reconcile if side-effectful.

## 38. Layer-by-Layer Troubleshooting Guide

| Symptom | Common Cause | Fix |
|---|---|---|
| RestClient decoder sees closed body stream | Interceptor used try-with-resources before returning | Pass live response to caller |
| WebClient body is empty | Filter read body then returned original response | Don't consume, or rebuild properly and release |
| Netty direct memory climbing | `DataBuffer` discarded without release | Ownership/discard/cancel integration tests |
| `block()` fails inside event loop | Reactive filter running blocking token/JDBC/RestClient | Non-blocking manager or bounded scheduler |
| 503 retried into 100 requests | Nested retries across layers with no budget cap | Single retry owner, measure actual attempts |
| POST creates duplicates | Generic retry unaware of idempotency | Stable operation key/reconciliation |
| 404 opens CircuitBreaker | Mapping all 4xx to dependency outage | Typed error classification |
| User B uses User A's token | Singleton mutable credential field | Identity-scoped manager/context |
| Token leaks to unknown host | Redirect/absolute URI bypasses allowlist | Fixed origins + connector/egress protections |
| Status metric shows 10ms, body takes 5s | Hook measures only response headers | Observation scoped to body completion |
| Spans/metrics double-counted | Manual hook + Spring built-in Observation | One owner per metric scope |
| Logs contain customer credentials | Raw HTTP body/header logging | Disable body logging, allowlist sanitized metadata |
| File upload OOM | Interceptor buffers `byte[]`/logs | File-backed streaming, size caps |
| Pool exhausted | Response bodies not consumed/closed | Release, drain, pool metrics |
| Spring Boot SSL bundle wipes pool | New request factory overwrites old config | Centralize/verify transport |
| WebClient loses tenant context | `ThreadLocal` instead of Reactor Context | Explicit context/identity propagation |
| OkHttp network interceptor runs repeatedly | Retries/redirects/revalidations | Separate logical vs. network metrics |
| Feign interceptor stops firing | Migrated to Spring HTTP Interface | Audit actual client and hooks |
| HMAC signature mismatch | Signed serialized bytes differ from sent body | Deterministic encode once, sign final bytes |
| Fallback returns fake 200 | Generic filter swallows upstream errors | Typed business fallback with explicit status |
| Slow TLS handshake never times out | Set only `Mono.timeout`/response timeout | Phase timeouts + operation deadline |
| Retry key changes | New UUID generated in filter per attempt | Key scoped to business operation |

### 38.1. Layer-by-Layer Debugging Workflow

1. Check gateway context: authenticated principal, tenant, partner, operation ID.
2. Check request spec: URI/method/query/body, idempotency key.
3. Check interceptor/filter registry and ordering.
4. Check codecs: charset, `Content-Type`, compression, JSON schema, body replayability.
5. Check connector: TLS/mTLS/proxy/redirect/DNS/pool/timeouts.
6. Check HTTP stub/wire in test environments with fake secrets.
7. Check error mapping and response release.
8. Check retry/bulkhead/rate limiter/circuit breaker/deadline.
9. Check partner business outcome and reconciliation.
10. Check metrics/traces: logical calls separated from network attempts, low cardinality.

Never "fix" a contract/transport issue by adding another catch-all filter.

## 39. Misconceptions to Avoid

1. "Interceptors and filters share the same lifecycle." False: blocking vs. reactive.
2. "Servlet `Filter`/`WebFilter` automatically intercepts outbound HTTP clients." False.
3. "`next.exchange` immediately returns a `ClientResponse`." False: it returns `Mono`.
4. "RestClient interceptors always use zero-copy bodies." No, the contract takes `byte[]`.
5. "You can close `ClientHttpResponse` before returning it." False.
6. "Read the reactive body to log it, then forward the original response." False for one-shot streams.
7. "Discarding a `ClientResponse` requires no release." False.
8. "Status observation measures full body consumption." Not necessarily.
9. "Every 4xx is an upstream outage." False.
10. "A global `AtomicReference` token is multi-user safe." False.
11. "Base URL blocks arbitrary absolute URIs." Insufficient.
12. "Checking URL hostname in a filter prevents SSRF." False.
13. "`HttpOnly`/`SameSite` automatically secure Java cookie headers." False.
14. "Generating `traceparent` in every filter invocation beats a tracing library." False.
15. "Logging raw error bodies never leaks secrets." False.
16. "Both attempt ID and idempotency key should change on every retry." Only attempt ID may change.
17. "`retryWhen` in an exchange filter automatically handles HTTP 503." 503 is usually a response signal.
18. "A generic filter knows which POSTs are safe to retry." False.
19. "`InputStream`/live `Flux` can be replayed automatically." False.
20. "A RateLimiter outside Retry always counts each HTTP attempt." False.
21. "An HTTP/2 pool of 10 connections = 10 concurrent requests." False.
22. "Response timeout = total logical deadline." False.
23. "One default bearer token works for all partners/users." Dangerous.
24. "OAuth2 authentication replaces gateway authorization." False.
25. "A 401 retry always gets a fresh valid token." False.
26. "Apache protocol and exec interceptors are equivalent." False.
27. "OkHttp network interceptors run once per logical call." False.
28. "OkHttp application interceptors always see every network exchange." False.
29. "JDK HttpClient 17 has `Builder.interceptor`." False.
30. "Feign `RequestInterceptor` reads reactive responses." False.
31. "`@HttpExchange` configures TLS/pools/retries automatically." False.
32. "`@Transactional` around a filter creates a distributed transaction." False.
33. "Cache hits traverse every network hook." False.
34. "A filter returning fake 200 when upstream is down is always safe." False.
35. "Cancellation always rolls back remote side effects." False.
36. "All inbound headers should be forwarded outbound." False.
37. "Signing a DTO with HMAC before encoding guarantees matching final bytes." False.
38. "Adding interceptors has zero latency/memory impact." False.
39. "A 200 response always means business commit." False, e.g., 202/partial outcomes.
40. "You can skip cancel/error tests because the happy path passes." False.

## 40. Production Checklist for Interceptor/Filter Chains

### 40.1. Architecture and Ownership

- [ ] Identified the actual HTTP stack: JDK, RestClient, WebClient, Apache, OkHttp, Feign, or HTTP interface proxy.
- [ ] Dedicated integration gateway/adapter per partner or trust boundary.
- [ ] Business DTOs/URIs and typed error mapping do not live in a global generic logging filter.
- [ ] Inventoried all extensions registered by code and auto-configuration.
- [ ] Each interceptor/filter/decorator has one purpose and one owner.
- [ ] Chain order is explicit and tested before/after and on exceptions.
- [ ] No "catch-all interceptor" masking every status with 200.
- [ ] Documentation distinguishes logical operation, HTTP attempt, and network phase scopes.
- [ ] Code uses per-request state or context, never mutable static fields.
- [ ] If using declarative clients, verified the actual underlying client and invoked hooks.

### 40.2. Security, Identity, and Outbound Network

- [ ] Caller principal/tenant is authenticated and authorized **before** fetching partner credentials.
- [ ] OAuth2 tokens match audience, scopes, client registration, and principal.
- [ ] No shared default bearer token/cookie across multiple users.
- [ ] `Authorization`/Cookies are never copied from inbound requests to unrelated outbound origins.
- [ ] URL scheme/host/port/path/query validated against partner allowlists.
- [ ] Redirects disabled or revalidated per hop; no cross-origin secret leakage.
- [ ] DNS resolution/IP ranges/proxy/egress enforced at the connect boundary, not only in filters.
- [ ] TLS/mTLS trust chains and hostname verification enabled; never trust-all.
- [ ] `Authorization`, `Cookie`, `Set-Cookie`, API keys, and signed URLs never appear in logs/traces.
- [ ] Correlation IDs validated for length, charset, and absence of PII.
- [ ] Request signing computed over the **exact final bytes** of body/headers per contract.
- [ ] Secret manager/KMS, key rotation, and token invalidation have clear owners and error policies.

### 40.3. Requests, Bodies, Errors, and Retries

- [ ] `Content-Type`, `Accept`, charsets, and JSON codecs match the contract.
- [ ] URI paths/queries encoded properly; no raw string concatenation with untrusted data.
- [ ] Idempotency key generated **once** per logical operation and preserved across retries.
- [ ] Retries apply only to idempotent operations or endpoints with server idempotency/reconciliation.
- [ ] Request bodies verified replayable before retrying (`InputStream`/multipart/`Flux` caveats checked).
- [ ] Per-attempt Retry/RateLimiter/Bulkhead/CircuitBreaker order documented and tested.
- [ ] Automatic HTTP transport retries or redirects cannot exceed attempt budgets.
- [ ] HTTP 401/403/404/409/412/422/429/503 classified per partner.
- [ ] `Retry-After` delay-seconds/HTTP-date parsed properly; no spin loops.
- [ ] Per-phase timeouts, response timeouts, and overall logical operation deadlines configured.
- [ ] 201/202/204/partial/bodyless responses parsed properly.
- [ ] Error payloads size-bounded, storing only bounded fields if needed.
- [ ] Full request/response bodies never logged/cloned arbitrarily, especially files/PII.
- [ ] `Content-Length` never set improperly for streaming/multipart/chunked bodies.
- [ ] Handling exists for network resets after side effects may have committed.
- [ ] Cancellation/shutdown never falsely asserts "remote rollback guaranteed."

### 40.4. Spring RestClient and WebClient Lifecycle

- [ ] `RestClient` interceptors never close `ClientHttpResponse` when returning it.
- [ ] If an interceptor throws after receiving a response, the response is cleaned up properly.
- [ ] `RestClient` `retrieve` vs. `exchange` error handling accounts for defaults not applying to `exchange`.
- [ ] Request initializers/default headers/interceptors are ordered and avoid duplicate headers.
- [ ] Spring Boot client builders/customizers and request factories do not accidentally overwrite TLS/pool/metrics.
- [ ] `WebClient` filters compose `Mono`s without calling `block()` on the event loop.
- [ ] Reactor Context/authorized client context propagates properly per subscription.
- [ ] `WebClient` filters short-circuiting after receiving a response call `releaseBody()`/consume.
- [ ] Raw `ClientResponse` or pooled `DataBuffer` instances are never cached/replayed across users/subscribers.
- [ ] `doOnDiscard`/release handled whenever filters drop pooled buffers.
- [ ] Codec memory caps and streamed bodies tested with large files.
- [ ] `responseTimeout` is not mistaken for the overall deadline.
- [ ] `ConnectionProvider`/`HttpClient`/Executors have lifecycle owners and shutdown policies.

### 40.5. Observability and Testing

- [ ] `ObservationRegistry`/Micrometer Tracing registered once.
- [ ] Metrics separate logical calls, HTTP attempts, connection pools, and body latency.
- [ ] Low-cardinality URI templates/partner names used; never raw IDs/queries as labels.
- [ ] Tests verify wire request headers, status, URI, body bytes, and request count.
- [ ] Tests verify interceptor/filter order on success and `IOException`/4xx/5xx.
- [ ] Tests verify secure redaction and zero payload secrets in logs/traces.
- [ ] Tests verify 401 OAuth refresh/failure handlers and multi-user isolation.
- [ ] Tests verify retry budgets, `Retry-After`, stable idempotency keys, and no blind POST replay.
- [ ] Tests verify cross-origin redirects, SSRF, TLS cert mismatch, and proxy behavior.
- [ ] Tests verify cache hits vs. network interceptor invocations and response ownership.
- [ ] Tests verify cancellation/streaming/slow servers/partial responses.
- [ ] Tests verify connection pool active/pending counts do not leak after errors/cancellations.
- [ ] Test fixtures never use production tokens or accidentally log PII.
- [ ] Runbooks document how to disable a faulty extension without disabling mandatory security controls.
- [ ] Regression tests verify chain ordering on every Spring/Apache/OkHttp/Feign upgrade.

## 41. Self-Check Questions and Exercises

1. How do interceptors, filters, decorators, and connectors differ in placement and responsibility?
2. Why doesn't a Spring Servlet `Filter` automatically intercept outbound `RestClient` calls?
3. Explain the A-before, B-before, B-after, A-after ordering of a chain.
4. How do `ClientRequest` and `ClientResponse` differ from `HttpRequest`/`ClientHttpResponse` in the blocking API?
5. What parameters does `ClientHttpRequestInterceptor` receive in Spring 6.2?
6. Why does receiving `byte[] body` make logging/large uploads risky?
7. What happens if an interceptor closes `ClientHttpResponse` before returning?
8. Should a request initializer be used to map HTTP 409? Why or why not?
9. How does `RestClient.retrieve().onStatus` differ from `exchange` regarding default status handlers?
10. Why does `ExchangeFilterFunction` return `Mono<ClientResponse>` instead of a synchronous response?
11. At what exact moment does `WebClient` send the network request?
12. When should `ClientRequest.from(request)` be used, and when must URLs not be modified?
13. How does Reactor `Context` differ from `ThreadLocal` in isolating users?
14. What must an `ExchangeFilterFunction` do with the body before returning an error instead of a 401?
15. Why can returning `Mono.just(response)` after reading the body cause the decoder to fail?
16. How does `ClientResponse.createException` help when handling error statuses?
17. Why might `doOnNext(response -> metric)` not measure the entire download?
18. Does `WebClient`'s `defaultStatusHandler` apply to `exchangeToMono`?
19. Why might `retryWhen` in a filter fail to retry HTTP 503 even though the gateway does?
20. How should Retry/RateLimiter/Bulkhead be ordered to count each attempt accurately?
21. Should an idempotency key stay stable per HTTP attempt or per logical operation?
22. When a request body wraps a one-shot `InputStream`, what conditions are required for retries?
23. Which interceptor class does Spring Security provide for RestClient OAuth2?
24. Which `ExchangeFilterFunction` does Spring Security provide for reactive WebClient OAuth2?
25. If a singleton `WebClient` serves multiple tenants, where should tokens come from?
26. Why shouldn't a single default authorized client be applied to all URLs when multiple partners exist?
27. To observe TLS handshake duration, should you use a filter or a transport event hook?
28. An HTTP/2 pool can carry more streams than connections: how does that affect bulkheads?
29. Does JDK HttpClient 17 have a builder method to register generic interceptors?
30. How do Apache `HttpRequestInterceptor` and `ExecChainHandler` differ in lifecycle/intervention capability?
31. How do OkHttp application interceptors differ from network interceptors on redirects?
32. Why might a network interceptor not run on a response cache hit?
33. Which network phases is OkHttp `EventListener` suited to measure?
34. What type does Feign `RequestInterceptor` operate on? Does it replace `ErrorDecoder`?
35. Does `@HttpExchange` automatically handle credential routing, pooling, or retries?
36. When a gateway receives 404 product missing, should it count as a CircuitBreaker failure?
37. Is a per-partner client enough against SSRF if a method still accepts arbitrary absolute URIs?
38. Why can copying inbound `Authorization` to outbound requests violate JWT audience?
39. When must HMAC sign the final encoded bytes instead of a POJO?
40. Design a test for 429 → Retry-After → 200 across two attempts, listing the metrics to verify.
41. Design a test for a non-idempotent POST resetting after sending the body: what is the expected behavior?
42. Describe the `DataBuffer` release policy when a filter aborts a response.
43. Why must a 10 MiB error body not be copied verbatim into exceptions/logs?
44. Which tags must be excluded from Micrometer metrics to avoid high cardinality/PII?
45. Write a `RestClient` interceptor that attaches a request ID without logging secrets or closing the response.
46. Write a `WebClient` filter that reads a correlation ID from `Mono.deferContextual`.
47. Build a test matrix comparing call counts of OkHttp application vs. network interceptors under 302 redirects and cache hits.
48. Sketch the flow for `createOrder` with idempotency, bounded retries, circuit breaker, auth, and TLS.
49. When migrating a Feign client to a Spring HTTP Interface, which hooks and policies must be re-verified?
50. Propose how to split a "super interceptor" doing auth, DTO mapping, retries, status mapping, and metrics into dedicated layers.

## 42. Official References

- **Spring Framework 6.2 — REST Clients:** `RestClient`/`RestTemplate`, request factories, interceptors, message converters, status handlers, and HTTP service interfaces. https://docs.spring.io/spring-framework/reference/6.2/integration/rest-clients.html
- **Spring Framework 6.2 — RestClient.Builder Javadoc:** `requestInterceptor`, `requestInitializers`, `defaultStatusHandler`, `observationRegistry`. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html
- **Spring Framework 6.2 — ClientHttpRequestInterceptor Javadoc:** `intercept(HttpRequest,byte[],ClientHttpRequestExecution)` and lifecycle. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/http/client/ClientHttpRequestInterceptor.html
- **Spring Framework 6.2 — WebClient filters:** `ExchangeFilterFunction`/`ClientRequest.from` and `ClientResponse.releaseBody`. https://docs.spring.io/spring-framework/reference/6.2/web/webflux-webclient/client-filter.html
- **Spring Framework 6.2 — ExchangeFilterFunction Javadoc:** filter composition, `Mono<ClientResponse>`, and ownership. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/reactive/function/client/ExchangeFilterFunction.html
- **Spring Framework 6.2 — WebClient.Builder Javadoc:** `filter`/`filters`, `clientConnector`, `defaultStatusHandler`. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/reactive/function/client/WebClient.Builder.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`/`exchangeToFlux` and consume/release semantics. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — HTTP Observability:** `ObservationRegistry`, `http.client.requests`, URI templates, and status tags. https://docs.spring.io/spring-framework/reference/6.2/integration/observability.html
- **Spring Security — RestClient OAuth2:** `OAuth2ClientHttpRequestInterceptor`, principal/client registration, and authorized client failure handlers. https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html
- **Spring Security — Reactive WebClient OAuth2:** `ServerOAuth2AuthorizedClientExchangeFilterFunction` and reactive authorized client manager. https://docs.spring.io/spring-security/reference/reactive/oauth2/client/authorized-clients.html
- **Spring Security — ServerOAuth2AuthorizedClientExchangeFilterFunction Javadoc:** OAuth2 error handling, token eviction, and manager configuration. https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/web/reactive/function/client/ServerOAuth2AuthorizedClientExchangeFilterFunction.html
- **Reactor Netty — HTTP client:** connection pools, timeouts, SSL, redirects, and transport hooks. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Project Reactor — Mono API:** `deferContextual`, `retryWhen`, cancellation, and `doFinally`. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Spring Framework — DataBuffer and Codecs:** pooled buffers, resource ownership, streaming. https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html
- **Java SE 17 — HttpClient API:** `send`/`sendAsync`, request building, proxy/SSL/redirect. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — HttpRequest.Builder API:** per-request URI, timeouts, and headers/body publishers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Apache HttpClient 5.6 — HttpClientBuilder:** protocol/exec interceptors, auto retries, redirects, cookie state. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **OkHttp — Interceptors:** application/network interceptors, proceed semantics, and redirects. https://square.github.io/okhttp/features/interceptors/
- **OkHttp — Events:** `EventListener` for DNS/connect/TLS/request/response phases. https://square.github.io/okhttp/features/events/
- **OpenFeign — Core:** `RequestInterceptor`, `RequestTemplate`, `Retryer`, and `ErrorDecoder`. https://github.com/OpenFeign/feign
- **Spring Cloud OpenFeign — Reference:** Feign client auto-configuration and customizations. https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html
- **Spring Framework — HTTP Interface Clients:** `@HttpExchange`, `RestClientAdapter`, `HttpServiceProxyFactory`. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface
- **RFC 9110 — HTTP Semantics:** methods, idempotency, 429/401/403, `Retry-After`. https://www.rfc-editor.org/rfc/rfc9110
- **W3C Trace Context:** `traceparent`/`tracestate`. https://www.w3.org/TR/trace-context/
- **OWASP — SSRF Prevention Cheat Sheet:** outbound URI/DNS/IP/redirect controls. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — Logging Cheat Sheet:** sensitive data masking, injection protection, and audit logging. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

**Key Takeaway:** Interceptors and filters are **technical extension points**, not a dumping ground for all business policies. `RestClient`/`RestTemplate`'s `ClientHttpRequestInterceptor` is blocking and receives a `byte[]` request body; `WebClient`'s `ExchangeFilterFunction` composes `Mono<ClientResponse>` and must respect reactive subscriptions, cancellation, and body ownership. JDK HttpClient 17 lacks an equivalent general interceptor chain; Apache distinguishes protocol vs. exec hooks; OkHttp distinguishes application vs. network interceptors; Feign `RequestInterceptor` primarily mutates request templates. Place **business/identity contracts in gateways, retries/idempotency/deadlines in operation decorators, HTTP headers/observability in interceptors/filters, encoding in codecs, and TLS/proxy/pooling in transport**. Test ordering, error paths, body replayability, response release, and credential isolation so a "convenient" extension never multiplies requests, leaks tokens, or exhausts resources.
