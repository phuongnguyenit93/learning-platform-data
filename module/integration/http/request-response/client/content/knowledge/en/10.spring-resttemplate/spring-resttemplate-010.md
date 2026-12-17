# Evaluating Migration to RestClient by Version and Needs

> **Chapter:** Spring RestTemplate  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Designing reliable HTTP clients for service integration, from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing.  
> **Context:** An existing Java/Spring application uses `RestTemplate` and must decide whether to keep it, improve its configuration, or migrate to `RestClient` without unintentionally altering HTTP integration contracts.

## 1. The Core Question: Swap the Java API or Improve Integration Reliability?

An order service has dozens of `RestTemplate` calls to payment, inventory, and shipping APIs. During a tech standardization push, someone proposes: "Replace everything with `RestClient` because it is the newer API."

That proposal may make sense, yet **simply renaming classes does not guarantee better timeouts, retries, auth, pooling, or error handling**. If you keep an unpooled transport, lose `Authorization`, shift URL encoding, or mishandle `204`, the system can actually become less reliable after migrating.

Evaluation splits into two separate questions:

1. **Is migration feasible by version?** Do your running Spring Framework and Spring Boot versions support `RestClient`? What JDK, Jakarta, dependency, server, and test upgrades would a Spring upgrade entail?
2. **Is migration worthwhile by need?** Does the fluent API noticeably clarify code? What about compatibility with existing methods, streaming, auth, proxies, timeouts, retries, telemetry, and multiple downstreams?

Both `RestTemplate` and `RestClient` are **synchronous HTTP clients** in the Spring ecosystem. `RestClient` introduces a modern fluent API, yet it **is not `WebClient`**, does not make blocking calls non-blocking, and does not automatically supply complete resilience policies.

### Learning Outcomes

- Identify the version threshold supporting `RestClient` and the upgrade cost if a project is on older Spring.
- Build a decision matrix for **keeping RestTemplate, hardening in place, migrating incrementally, or evaluating WebClient**.
- Map `RestTemplate.exchange(...)` to `RestClient.retrieve()/exchange(...)`, including headers, generic DTOs, and response bodies.
- Spot behavioral shifts in 4xx/5xx handling, URI encoding, interceptors, converters, timeouts, transports, and resource lifecycles.
- Design a migration roadmap with adapters, metrics, feature flags, and real HTTP regression tests.

## 2. How Are RestTemplate, RestClient, and WebClient Related?

| Option | Execution Model | Typical API | Best Fit When | What It Does Not Provide Automatically |
| --- | --- | --- | --- | --- |
| **RestTemplate** | Synchronous, blocking | `getForObject`, `exchange`, `execute` | Existing app works well, long-term stability needed, platform upgrade not ready | Auto-retries, token refresh, pooling, end-to-end deadlines |
| **RestClient** | Synchronous, blocking | `get().uri(...).retrieve().body(...)` | Supported by Spring Framework, seeking readable fluent API and client setup | Reactive non-blocking I/O, built-in retry/circuit breaker, isolated thread pools |
| **WebClient** | Reactive API; transport per connector | `get().retrieve().bodyToMono(...)` | WebFlux/reactive apps, I/O-heavy async workflows needing streaming/backpressure | Guaranteed speedup across all workloads or automatic request idempotency |
| **JDK HttpClient** | JDK sync/async API | `send`, `sendAsync` | Minimal Spring coupling, direct JDK API preferred | Spring DTO mapping and application policies |
| **Apache HttpClient 5 / OkHttp** | Dedicated HTTP transport/client | Native library API | Specialized pooling/proxy/TLS/interceptor capabilities needed | Business error contracts or safe retry policies by default |

`RestTemplate` and `RestClient` can share many Spring components such as **`ClientHttpRequestFactory`**, `HttpMessageConverter`, request interceptors, and data-mapping rules. Therefore, migrating to `RestClient` typically changes **the HTTP invocation layer**, without necessarily replacing TLS implementations, connection managers, or DTOs.

### 2.1. Before and After Architecture

```mermaid
flowchart LR
    A["Business logic"] --> B["CatalogGateway interface"]
    B --> C["RestTemplate adapter<br/>(before migration)"]
    B --> D["RestClient adapter<br/>(after migration)"]
    C --> E["ClientHttpRequestFactory"]
    D --> E
    E --> F["Configured JDK/Apache/transport"]
    F --> G["Gateway / target API"]
```

This diagram shows **architectural organization**: adapters can be swapped behind a business domain interface while keeping the transport layer intact *provided sharing or reconfiguration is controlled*. It does not recommend firing two live calls per request simultaneously. Before any shadow traffic, assess side effects and authorization before duplicating requests.

### 2.2. Does RestTemplate Stop Working Immediately?

Never conclude that an older API immediately stops working or forces an urgent rewrite of all code. In Spring generations supporting `RestClient`, new synchronous features focus on `RestClient`, while `RestTemplate` continues running across many existing projects. **Support status, recommendations, and deprecation notices must be checked against your project's exact locked Spring Framework version**; never lump 5.x, 6.x, and 7.x into one blanket rule.

Migrating makes sense **when you are already upgrading Spring for other reasons**, or during planned adapter refactoring. If a stable service runs on an older Spring line, upgrading the entire platform solely to change GET syntax rarely pays off.

## 3. First, Inventory Your Versions

`RestClient` was introduced in **Spring Framework 6.1**. A project running Spring Framework 5.x or 6.0 **cannot simply import `org.springframework.web.client.RestClient`** without upgrading to a supporting generation.

### 3.1. Generation Guidance Matrix

| Project Platform | Typical Spring Framework Version | RestClient | Assessment |
| --- | --- | --- | --- |
| Spring Boot 2.x | Spring Framework 5.x | **Not available** | Keep/harden RestTemplate first; if RestClient is needed, plan a separate platform upgrade |
| Spring Boot 3.0–3.1 | Mostly Spring Framework 6.0 | **Not in 6.0** | Must upgrade to Framework 6.1+ via a compatible Boot BOM |
| Spring Boot 3.2–3.3 | Typically pairs with Spring Framework 6.1 | **Available** | Can migrate adapters gradually; verify libraries/transports |
| Spring Boot 3.4–3.5 | Typically pairs with Spring Framework 6.2 | **Available** | Evaluate migration by need; preserve real transport settings |
| Platforms using Spring Framework 7.x | Per compatible Spring Boot generation | **Available** | Verify Java, Jakarta, API lifecycle, and exact version status |
| Non-Boot Spring applications | Per declared dependencies | **Available if Framework version suffices** | Inspect BOM, `spring-web`, and related libraries |

**This table is directional, not a compatibility guarantee for every patch release.** Spring Boot manages a cohesive Bill of Materials (BOM); never bump `spring-web` alone to 6.1 inside an app still on Spring 6.0 or Boot 3.0 without checking compatibility. When using dependency management, inspect the **resolved dependency tree and runtime versions**, not just one property line in a build file.

### 3.2. Upgrading Boot 2 to Boot 3 Involves Far More Than RestClient

Suppose a Spring Boot 2.x / Spring Framework 5.x project wants `RestClient`. Upgrading to a compatible Boot 3.x generation typically entails:

1. **JDK:** Spring Framework 6 requires Java 17+. Audit build toolchains, container images, and production JVMs.
2. **Jakarta:** namespace migration from Java EE `javax.*` to `jakarta.*`—commonly impacting servlet, validation, persistence, and related libraries.
3. **Libraries:** Spring Security, Spring Data, test libraries, HTTP clients, instrumentation, and starters all require compatible versions.
4. **Configuration & runtime:** message converters, JSON mapping, SSL, proxies, metrics/tracing, and defaults can shift across platform upgrades.
5. **Rollout:** smoke tests, load tests, network fault tests, and JDK/container verification.

That is a **platform migration**, not a one-PR swap from `RestTemplate` to `RestClient`. Separate platform upgrade costs from fluent-API benefits to make realistic decisions.

### 3.3. Minimum Inventory Questions

Before planning, document:

| Category | Questions to Answer |
| --- | --- |
| Versions | Actual JDK runtime, Spring Framework/Boot, patch levels, and BOM? |
| Call sites | How many `RestTemplate` instantiations, injected gateways, and `exchange` calls? |
| HTTP infra | Which `ClientHttpRequestFactory`? Default JDK, Apache HttpClient 5, or other? |
| Timeouts | Where configured; are connect/read/pool-lease and workflow deadlines separated? |
| Connections | Pooled? Who owns and closes the manager/client? Are pending/leased metrics tracked? |
| Authentication | Per-request Bearer tokens, Basic, proxy auth, mTLS, interceptors? |
| Errors | Custom `ResponseErrorHandler`? How are 404/409/429/503 mapped? |
| Converters | JSON, XML, forms, multipart; any custom `HttpMessageConverter`? |
| URIs | Base URLs, encoding, template variables, repeated queries, `+` signs, and Unicode tested? |
| Observability | Where are trace context, correlation IDs, metric names, and redaction applied? |
| Retries | Retrying in services, Spring Retry/Resilience4j, gateway, mesh, or transport? |
| Tests | HTTP contract tests, `MockRestServiceServer`, WireMock/MockWebServer, fault injection? |

## 4. Decision Matrix: Keep, Harden in Place, or Migrate?

| Condition | Typically Sound Choice | Rationale |
| --- | --- | --- |
| Stable Boot 2.x app, few call sites, platform upgrade not approved | **Keep RestTemplate and harden reliability** | Platform upgrade solely for syntax doesn't justify cost/risk |
| Already on Framework 6.1+, building new adapters | **Prefer RestClient for new code** | Fluent API, clear request specs, easy team standardization |
| Framework 6.1+ app with many healthy `RestTemplate` calls | **Migrate incrementally by value/risk** | Avoid big-bang rewrites lacking measurable benefit |
| Complex custom `ResponseErrorHandler` and converters | **Spike/prototype first** | Error mapping and compatibility nuances can't be guessed from method signatures |
| Primary pain is missing pooling, TLS/proxy, or timeouts | **Fix transport/config first** | `RestClient` does not fix the connection layer by itself |
| Need heavy large-response streaming or reactive model | **Evaluate transport and WebClient separately** | `RestClient` is still synchronous; switching APIs adds no backpressure/reactive I/O |
| Need auth, token refresh, idempotency, reliable retries | **Design client adapter/policy first** | Policies don't materialize merely from a fluent API |
| Services already behind clean gateway interfaces + contract tests | **Swap implementations gateway-by-gateway** | Shrinks blast radius with clear rollback criteria |

### 4.1. Don't Migrate Based on Unverified Claims

Statements requiring verification:

- *"`RestClient` is faster than `RestTemplate`":* true only if **real benchmarks** with matching transport, pool, payload, concurrency, and environment show a difference. Both commonly use the same request factory.
- *"`RestClient` has built-in retries":* **false**. Retries must come from explicit policies or libraries/transports, bounded and idempotent.
- *"Switching to `RestClient` eliminates blocking":* **false**. `RestClient` is a synchronous API.
- *"Just replace `exchange` with `retrieve`":* breaks on 4xx/5xx differences, streaming, status handlers, and body decoding.
- *"Old `RestTemplate` must be deleted immediately":* decisions must weigh version support, security risks, value of change, and test budget.

### 4.2. Short Decision Flowchart

```mermaid
flowchart TD
    A["Request to change HTTP client API?"] --> B{"Framework supports<br/>RestClient (6.1+)?"}
    B -- "No" --> C{"Platform upgrade planned<br/>for maintenance/security?"}
    C -- "No" --> D["Keep RestTemplate;<br/>harden transport/tests"]
    C -- "Yes" --> E["Upgrade platform with verification,<br/>then evaluate adapters"]
    B -- "Yes" --> F{"Need reactive/non-blocking<br/>streaming?"}
    E --> F
    F -- "Yes" --> G["Evaluate WebClient /<br/>separate async transport"]
    F -- "No" --> H{"Migration value outweighs<br/>regression risk?"}
    H -- "Not yet" --> D
    H -- "Yes" --> I["Migrate incrementally:<br/>adapters + contract tests"]
```

## 5. Comparing APIs by Real Operation

### 5.1. Reading a Resource via GET

**RestTemplate:**

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

RestTemplate template = new RestTemplate();
HttpHeaders headers = new HttpHeaders();
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(accessToken);

ResponseEntity<ProductDto> response = template.exchange(
        "https://catalog.example.test/v1/products/{id}",
        HttpMethod.GET,
        new HttpEntity<Void>(headers),
        ProductDto.class,
        42L);
ProductDto product = response.getBody();
```

**RestClient (Spring Framework 6.1+):**

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .build();

ResponseEntity<ProductDto> response = client.get()
        .uri("/v1/products/{id}", 42L)
        .accept(MediaType.APPLICATION_JSON)
        .headers(h -> h.setBearerAuth(accessToken))
        .retrieve()
        .toEntity(ProductDto.class);
ProductDto product = response.getBody();
```

Both snippets show the **same GET with a Bearer token**, yet they are not automatically identical in transport, timeouts, or error handlers: here both clients use environment defaults. In real projects, inject configured beans rather than creating temporary clients per call site.

`ProductDto` is an application-defined DTO. How JSON reacts to added, missing, or mistyped fields depends on the JSON converter and mapper setup.

### 5.2. POST JSON and Distinguishing 200/201/202/204

`RestTemplate.postForEntity(...)` and `RestClient.post().retrieve().toEntity(...)` both return `ResponseEntity`, preserving **status, headers, and body**. Never switch to `body(ProductDto.class)` alone and lose `Location` on `201 Created` or mistake `202 Accepted` for completion.

```java
// RestClient already configured beforehand.
ResponseEntity<CreateOrderResponse> created = client.post()
        .uri("/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .headers(h -> {
            h.setBearerAuth(accessToken);
            h.set("Idempotency-Key", operationKey);
        })
        .body(new CreateOrderRequest("P-42", 2))
        .retrieve()
        .toEntity(CreateOrderResponse.class);

switch (created.getStatusCode().value()) {
    case 201 -> {
        java.net.URI location = created.getHeaders().getLocation();
        // Verify URI and API contract before using further.
    }
    case 202 -> {
        // Accepted, but job may still be running.
        // Persist operationId and poll per endpoint contract.
    }
    case 200 -> {
        // Success per API semantics; validate body.
    }
    case 204 -> {
        // No HTTP response body; do not deserialize JSON.
    }
    default -> {
        // Handle status not explicitly listed in contract.
    }
}
```

**`CreateOrderRequest` and `CreateOrderResponse` are illustrative DTOs**, not Spring classes. `Idempotency-Key` works only when **the server supports and enforces** deduplication; adding the header on the client alone does not make POST retry-safe.

### 5.3. Generic Collection Bodies

RestTemplate uses `ParameterizedTypeReference<T>`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<java.util.List<ProductDto>> listType =
        new ParameterizedTypeReference<>() {};

ResponseEntity<java.util.List<ProductDto>> legacy = template.exchange(
        "https://catalog.example.test/v1/products",
        HttpMethod.GET, HttpEntity.EMPTY, listType);
```

RestClient supports the exact same type token:

```java
ResponseEntity<java.util.List<ProductDto>> modern = client.get()
        .uri("/v1/products")
        .retrieve()
        .toEntity(new ParameterizedTypeReference<
                java.util.List<ProductDto>>() {});
```

**Preserve the generic type** instead of replacing it with `List.class` and casting, as type erasure can yield `Map` elements instead of DTOs.

## 6. RestTemplate to RestClient API Mapping Table

| Current RestTemplate | Common RestClient Equivalent | What to Verify During Migration |
| --- | --- | --- |
| `getForObject(url, T.class)` | `get().uri(...).retrieve().body(T.class)` | `body(...)` may return `null` when body is absent |
| `getForEntity(...)` | `get().uri(...).retrieve().toEntity(T.class)` | Don't drop status/headers |
| `postForObject(...)` | `post().uri(...).body(dto).retrieve().body(T.class)` | `201`/`202`/`204`, `Content-Type`, idempotency |
| `postForEntity(...)` | `post().uri(...).body(dto).retrieve().toEntity(T.class)` | `Location`, `ETag`, absent body |
| `exchange(..., HttpMethod.PUT, ...)` | `put().uri(...).body(dto).retrieve()...` | Conditional `If-Match` and status |
| `exchange(..., HttpMethod.DELETE, ...)` | `delete().uri(...).retrieve()...` | Bodyless `204`; API may return `404` |
| `exchange(..., ParameterizedTypeReference)` | `retrieve().toEntity(ParameterizedTypeReference)` | Preserve generic types and converters |
| `execute(..., ResponseExtractor)` | `exchange((request,response) -> ...)` or fitting API | Stream handling and response ownership differ; must test |
| `setErrorHandler(...)` | `defaultStatusHandler(...)` / `onStatus(...)` / exception mapping | Don't copy blindly; `exchange(...)` behaves differently from `retrieve()` |
| `setInterceptors(...)` | `RestClient.Builder.requestInterceptor(...)` | Order, context, headers, and redaction |
| `setMessageConverters(...)` | `RestClient.Builder.messageConverters(...)` | Jackson/XML/form and custom converters |
| `setRequestFactory(...)` | `RestClient.Builder.requestFactory(...)` | Pool, TLS, proxy, timeouts, close lifecycle |
| `setUriTemplateHandler(...)` | `uriBuilderFactory(...)` / `baseUrl(...)` | Encoding, queries, URI templates, and request signing |

This is a **conceptual map**, not a search-and-replace script. Notably, `RestTemplate.execute` with `ResponseExtractor` may stream huge payloads; rewriting it to `RestClient.retrieve().body(byte[].class)` can suddenly load entire files onto the heap.

## 7. Most Sensitive Area: HTTP Error Handling Changes

### 7.1. RestTemplate Defaults

With `RestTemplate`, default behavior uses `DefaultResponseErrorHandler`. Many HTTP 4xx and 5xx codes throw `HttpClientErrorException` or `HttpServerErrorException`, rather than returning a normal `ResponseEntity`.

The existing app may also have installed a custom `ResponseErrorHandler`:

```java
import org.springframework.web.client.DefaultResponseErrorHandler;

// RestTemplate might be configured:
// template.setErrorHandler(customErrorHandler);
//
// If customErrorHandler treats 404 as a normal response,
// existing business logic may expect a 404 ResponseEntity,
// rather than an exception.
```

### 7.2. RestClient.retrieve() Defaults

`RestClient.retrieve()` normally signals errors on 4xx/5xx as well, yet registering custom handlers uses a **fluent API**:

```java
import org.springframework.web.client.RestClient;

RestClient api = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new ProductNotFoundException();
                })
        .build();
```

`ProductNotFoundException` above is application-defined. When using `defaultStatusHandler` or `onStatus`, verify handler ordering and interaction with default rules on your Spring version. Never assume a custom handler runs for every response if another wrapper overrides it.

**Critical difference:** `RestClient.exchange(...)` grants direct control over the response, and `retrieve()`'s status handlers do not apply identically to the `exchange(...)` branch. Switching a call to `exchange(...)` to read headers while forgetting to check `response.getStatusCode()` can silently treat a `503` as valid data.

### 7.3. Standardizing Errors Safely

An adapter should distinguish:

```text
RemoteSuccess(status, headers, body)
RemoteHttpFailure(actualStatus, problemType, vendorCode, retryAfter)
RemoteTransportFailure(cause)
RemoteOutcomeUnknown(operationKey / reference)
```

- **Actual HTTP status** comes from the response or matching exception; never overwrite it with a conflicting `status` field inside a Problem Details body.
- Problem Details (`application/problem+json`) and vendor JSON schemas must decode per **Content-Type and API contract**.
- `Retry-After` helps for `429`/`503`; never auto-retry side-effecting POSTs without idempotency.
- **Transport exceptions** (DNS, TLS, connect/read timeout, connection reset) do not mean the server returned 500. For POSTs, they may require marking the **outcome unknown**.
- Every exception/log must scrub access tokens, cookies, personal data, and sensitive bodies.

### 7.4. Error-Mapping Pattern with RestClient

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class PaymentLookup {
    private final RestClient api;

    public PaymentLookup(RestClient api) {
        this.api = api;
    }

    public String readStatus(String paymentId) {
        try {
            return api.get()
                    .uri("/v1/payments/{id}", paymentId)
                    .retrieve()
                    .body(String.class);
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            HttpHeaders headers = ex.getResponseHeaders();
            // Read bounded/masked response body per contract.
            // HTTP status and headers are the primary classification source.
            throw new UpstreamHttpException("payments", status, ex);
        } catch (ResourceAccessException ex) {
            // Typically I/O/transport errors. Never fabricate HTTP 500.
            throw new UpstreamTransportException("payments", ex);
        }
    }
}
```

`UpstreamHttpException` and `UpstreamTransportException` are **application-defined error types**; the code shows classification only, without retry policy. `ResourceAccessException` wraps certain I/O errors whose underlying cause must be inspected properly. Keeping an existing exception hierarchy compatible with the business layer during migration cuts risk.

## 8. URIs and Encoding: The Hardest-to-Spot Regressions

One of the easiest regressions when switching APIs involves **how URIs are built and paths/queries encoded**, especially when apps concatenate URL strings.

Consider inputs:

```text
search = "c++ & java"
tenant = "team/a"
path ID = "order/42"
```

Manual concatenation:

```java
String url = "https://catalog.example.test/search?q=" + search;
```

Characters like `+`, `&`, or `/` carry reserved meanings in URLs, creating malformed parameters or wrong paths. Use URI builders/templates properly:

```java
import org.springframework.web.util.UriComponentsBuilder;
import java.net.URI;

URI uri = UriComponentsBuilder
        .fromUriString("https://catalog.example.test/search")
        .queryParam("q", "{query}")
        .encode()
        .buildAndExpand("c++ & java")
        .toUri();

ResponseEntity<String> result = client.get()
        .uri(uri)
        .retrieve()
        .toEntity(String.class);
```

This uses a **URI template** to encode data values; it doesn't guarantee every API decodes `+`/`%20` in queries identically. If the app computes HMAC signatures over canonical URIs, **even a one-byte encoding difference breaks signatures**. Test raw wire URIs rather than only comparing `URI` objects in unit tests.

### Mandatory Before/After Comparison Cases

| Input | Risk to Verify |
| --- | --- |
| Spaces in queries | `%20` vs. `+` per contract and encoding mode |
| Literal `+` signs | Must not be misread as spaces by form-style query decoders |
| `&` and `=` | Must not split data into extra query parameters |
| Vietnamese/Unicode text | Consistent UTF-8 percent-encoding |
| Path segments containing `/` | Must not accidentally turn into multiple path segments |
| Repeated query parameters | Preserve count and ordering if API depends on them |
| Pre-percent-encoded URLs | Avoid **double encoding** `%` into `%25` |
| Base URL containing a path | Avoid mangled slashes, queries, or fragments |
| Request-signing headers | Canonical path/query keeps exact contracted bytes |

**Never assume a migration preserves URI encoding automatically.** Running tests against a server capturing raw path/query strings is far more reliable than reviewing code diffs alone.

## 9. Headers and Authentication: Never Forward Credentials Carelessly

When migrating to `RestClient`, preserve policies for:

- `Authorization: Bearer ...` matching audience/scope, acquired per request or principal.
- `User-Agent` for client identification, **not** authentication.
- `X-Correlation-ID` and W3C `traceparent` if infrastructure propagates traces.
- Custom headers like `X-Tenant-ID` only per contract; servers must never trust them as automatic authorization proof.
- `Content-Type` describing the **request body**, `Accept` describing desired response formats.
- `Idempotency-Key` when supported by partners and callers retry side-effecting calls.

Example:

```java
RestClient partner = RestClient.builder()
        .baseUrl("https://partner.example.test")
        .defaultHeader("User-Agent", "inventory-sync/2.1")
        .build();

ResponseEntity<String> response = partner.get()
        .uri("/v1/orders/{id}", orderId)
        .headers(h -> {
            h.setBearerAuth(tokenForCurrentPrincipal);
            h.set("X-Correlation-ID", correlationId);
            h.set("X-Tenant-ID", tenantId);
        })
        .retrieve()
        .toEntity(String.class);
```

**Never put `tokenForCurrentPrincipal` in `defaultHeader` on a shared multi-user builder.** Default values can bleed across scopes when the client is reused. Tokens and correlation IDs usually belong per request.

### 9.1. Interceptors and Execution Order

`RestTemplate` typically configures `ClientHttpRequestInterceptor` on the template. `RestClient.Builder` also supports request interceptors. During migration:

1. Inventory all existing interceptors and determine their order.
2. Check whether token injection runs **before** or after tracing/logging; never log credentials.
3. For retry interceptors, ensure request bodies are replayable and old responses are properly released.
4. Avoid dual-layer retries (interceptor + gateway/mesh) multiplying request counts.
5. Verify context propagation if requests execute across thread pools or async boundaries.
6. Test cross-host redirects: never forward `Authorization` or custom secrets outside the allowlist.

Registering an interceptor with the same name does not guarantee **identical** behavior: interactions among handlers, factories, tracing, and message converters can shift across versions.

## 10. Transport and Timeouts: Often Matter More Than the Fluent API

Both `RestTemplate` and `RestClient` rely on **`ClientHttpRequestFactory`** for HTTP execution. Switching from a pooled Apache HttpClient 5 to a different default request factory alters throughput, latency, TLS/proxy behavior, and cookie handling—even if the calling code looks cleaner.

### 10.1. Choosing and Retaining the Transport Explicitly

Spring Framework 6.1+ example with Apache HttpClient 5 Classic:

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

PoolingHttpClientConnectionManager pool =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(80)
                .setMaxConnPerRoute(20)
                .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apache);

RestClient restClient = RestClient.builder()
        .baseUrl("https://catalog.example.test")
        .requestFactory(factory)
        .build();

// Important: bean/factory manages lifecycle of apache and pool
// per designed ownership; never close per request.
```

This is basic pooling configuration, **not yet production-ready**: add timeouts, proxies, TLS, idle eviction, redirect policies, and graceful shutdown. Some timeout APIs shift across Spring Framework / Apache HC5 minor versions; lock versions and verify APIs before applying.

### 10.2. Three Distinct Timeouts

| Limit | Purpose | What It Does Not Replace |
| --- | --- | --- |
| **Pool connection-request timeout** | Time waiting to lease a connection from the pool | Does not bound total connection + response processing time |
| **Connect timeout** | Time establishing a new connection | Does not ensure fast server body delivery |
| **Response/read timeout** | Time waiting for response data per transport | Not a total deadline across retries/backoff |
| **Workflow deadline** | Total budget for a business operation spanning HTTP calls | Not automatically enforced by connect/read timeouts alone |

If legacy `RestTemplate` configured these timeouts, migration must **preserve semantics**, not just numeric values. `setReadTimeout(5000)` on one request factory does not necessarily behave identically to another transport's timeout; test with fault injection for slow headers, slow bodies, and pool exhaustion.

### 10.3. Connection Manager and Resource Lifecycle

With Apache HttpClient 5, close `CloseableHttpClient` and its connection manager via their owning **bean**. Never close per request (which defeats pooling) and never forget to close the manager on application shutdown.

If multiple clients share one manager, clarify ownership and close **last** after every client stops using it. A `RestClient` facade does not manage that for you. When streaming responses, ensure bodies are read/released within valid scopes so connections aren't pinned indefinitely.

### 10.4. Boot-Managed RestClient.Builder

In Spring Boot generations supporting `RestClient`, inject the **Boot-configured builder** instead of calling `RestClient.create()` in services. This applies Boot's shared customizers and conventions.

```java
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class InventoryGateway {
    private final RestClient rest;

    public InventoryGateway(RestClient.Builder builder) {
        this.rest = builder
                .baseUrl("https://inventory.example.test")
                .build();
    }
}
```

**Must verify:** what customizations does the injected builder carry in **your Boot version**—request factory, message converters, metrics/observations, SSL, proxies, and timeouts? Never assume auto-configuration matches every policy of legacy `RestTemplate`. When configuring multiple distinct gateways, use builder cloning/copying or version-appropriate bean patterns to avoid cross-contaminating downstream configurations.

## 11. Retries, Backoff, and Idempotency: Not Free Gifts from RestClient

A dangerous migration mistake is adding `retryWhen` or broad retry annotations "to make the new client more reliable".

| Incident | Retry? | Prerequisites Before Retrying |
| --- | --- | --- |
| GET receives `503` | Possibly | Backoff/jitter, `Retry-After` if present, deadline, and attempt cap |
| GET receives `429` | Possibly after throttling | Rate-limit policy and upstream wait window |
| Order-creation POST times out | **Not automatically** | Server-supported idempotency key or lookup/reconciliation |
| POST receives `202 Accepted` | Do not retry POST just because job isn't done | Poll operation status per contract |
| `401` expired token | May resend once after valid refresh (**bounded**) | Credential scope, audience, request replay safety |
| `403` insufficient permissions | Usually no | Fix permissions or config; repeating the exact call won't help |
| `409`/`412` conflict | Usually no blind retry | Resolve conflict/precondition per business logic |
| SSL certificate/hostname error | No | Fix trust/TLS; never disable verification |

**Retries are an application policy concern.** `RestClient` works with Spring Retry, Resilience4j, or other libraries, yet each brings configuration, monitoring, and gateway-retry interactions. Measure **total attempts across all layers**, not just attempts inside one Java method.

In particular, a timeout after POST can occur **after the server created the order** but before the response reached the client. That leaves an *outcome unknown*, not proof the server didn't act.

## 12. Streaming and Large Responses: Don't Replace with body(byte[])

An existing integration may use `RestTemplate.execute(...)` with `ResponseExtractor` to stream files or enforce bounded reads. Rewriting it as:

```java
byte[] entireFile = client.get()
        .uri("/downloads/large-file")
        .retrieve()
        .body(byte[].class);
```

…loads the entire file into the heap, completely changing memory footprint and failure modes on large bodies. For multi-GB files, use **controlled streaming** and prompt connection release.

Example handling response streams directly inside `RestClient.exchange(...)` (Spring Framework 6.1+ syntax):

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

public final class DocumentDownloader {
    private final RestClient client;

    public DocumentDownloader(RestClient client) {
        this.client = client;
    }

    public Path download(Path destination) {
        return client.get()
                .uri("/v1/documents/export")
                .exchange((request, response) -> {
                    HttpStatusCode status = response.getStatusCode();
                    if (!status.is2xxSuccessful()) {
                        // exchange(...) must handle status explicitly.
                        throw new IOException(
                                "Export returned HTTP " + status.value());
                    }
                    Path temp = Files.createTempFile(
                            destination.getParent(), "export-", ".part");
                    try {
                        try (InputStream in = response.getBody()) {
                            Files.copy(in, temp,
                                    StandardCopyOption.REPLACE_EXISTING);
                        }
                        return Files.move(temp, destination,
                                StandardCopyOption.REPLACE_EXISTING);
                    } finally {
                        Files.deleteIfExists(temp);
                    }
                });
    }
}
```

This illustrates stream processing **inside the callback**; production code must add download size caps, disk quotas, deadlines, safe paths, `Content-Type` checks, checksums, and overwrite policies. Never return `InputStream` from the callback assuming it survives after the response is released.

**Warning:** Using `exchange(...)` means you classify errors inside the callback; `retrieve()`'s default status handlers are not applied identically. When parsing error bodies into Problem Details, keep reads bounded and never log raw bodies verbatim.

## 13. Low-Risk Migration Strategy: Adapters and Feature Flags

A stable service should never flip all call sites at once only to discover `404` changed from an exception to null. A safer route is **one adapter per downstream/use case**, backed by shared contract tests.

### 13.1. Define a Business-Layer Interface

```java
import java.util.Optional;

public interface CatalogGateway {
    Optional<ProductDto> findById(String id);
}
```

This interface expresses pure business outcomes. It **never exposes** `RestTemplate`, `RestClient`, `ResponseEntity`, or Spring exceptions to upper services.

### 13.2. Existing Adapter Using RestTemplate

```java
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.RestTemplate;

public final class LegacyCatalogGateway implements CatalogGateway {
    private final RestTemplate rest;
    private final String baseUrl;

    public LegacyCatalogGateway(RestTemplate rest, String baseUrl) {
        this.rest = rest;
        this.baseUrl = baseUrl;
    }

    @Override
    public Optional<ProductDto> findById(String id) {
        try {
            ProductDto dto = rest.getForObject(
                    baseUrl + "/v1/products/{id}", ProductDto.class, id);
            return Optional.ofNullable(dto);
        } catch (HttpClientErrorException.NotFound ex) {
            return Optional.empty();
        }
    }
}
```

**Note:** this assumes the API contract defines `404 = product not found`. If `404` could mean a broken route or a token lacking visibility, enforce appropriate contracts and observability rather than turning every `404` into `Optional.empty()` out of habit.

### 13.3. New Adapter Using RestClient

```java
import java.util.Optional;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.HttpClientErrorException;

public final class ModernCatalogGateway implements CatalogGateway {
    private final RestClient client;

    public ModernCatalogGateway(RestClient client) {
        this.client = client;
    }

    @Override
    public Optional<ProductDto> findById(String id) {
        try {
            ProductDto dto = client.get()
                    .uri("/v1/products/{id}", id)
                    .retrieve()
                    .body(ProductDto.class);
            return Optional.ofNullable(dto);
        } catch (HttpClientErrorException.NotFound ex) {
            return Optional.empty();
        }
    }
}
```

Both adapters must preserve the exact same **error/status contract, timeouts, proxies, and auth**. In Spring, `RestClientResponseException` is a useful superclass for handling varied response errors; during migration, verify actual exception classes for your Spring version so no variants go uncaught.

### 13.4. Feature Flag for Gradual Rollout

```text
CatalogGateway (business contract)
   |
   +-- Feature flag OFF -> LegacyCatalogGateway
   |
   +-- Feature flag ON  -> ModernCatalogGateway
```

Practical rollout path:

1. Add the new adapter and run shared **contract tests** without shifting traffic.
2. Enable in a staging environment matching production gateways/SSL/proxies.
3. Enable for a **controlled** share of traffic via flag or per-instance config; monitor latency/errors.
4. Compare raw URIs, headers, statuses, error categories, attempts, pool metrics, and request sizes.
5. Roll back rapidly to the old adapter on any significant discrepancy.
6. Remove legacy `RestTemplate` only once zero callers remain and at least one operational cycle passes cleanly.

**Never "shadow" side-effecting POST/PUT/DELETE operations** by sending real requests through both adapters. Doing so duplicates transactions, sends double emails, or mutates data. Compare against **mock servers**, sandboxes, safe GETs, or non-dispatching comparisons instead.

## 14. Before/After Behavioral Testing: More Important Than Syntax Checks

### 14.1. Contract Parity Table

| Aspect | Test Input | Before & After Expectation |
| --- | --- | --- |
| GET 200 JSON | Valid JSON | Equivalent DTO, same converters and charset |
| GET 404 | HTTP 404 + Problem Details | Identical domain result/exception; not silently turned into null |
| POST 201 | `Location` + body | Preserves status, URI, and resource ID |
| POST 202 | Operation ID/status URL | Does not mark business job completed early |
| DELETE 204 | Empty body | Succeeds without trying to parse JSON |
| 401 Bearer | Challenge and expired token | Bounded token refresh, no infinite loop |
| 403 | Insufficient scope | No futile retries |
| 409/412 | Conflict/precondition | Preserves domain code; does not drop `If-Match` |
| 429/503 | `Retry-After` + error JSON | Classifies accurately and retries only when safe |
| HTML error body | Proxy returns HTML | Falls back cleanly without crashing on JSON parse |
| Unicode, `+`, `%20`, `/` | URI variables/queries | Identical raw URI semantics, no double encoding |
| Custom headers | Correlation, tenant, User-Agent | Preserved without leaking tokens |
| Connect/response timeouts | Server delays | Expected error class/deadline matches |
| Pool exhaustion | Concurrent burst | Bounded connections, no indefinite hangs |
| Cross-origin redirect | 302/307 | No credential leaks; method/body follow policy |
| Streaming responses | Large/slow/chunked body | No OOM; connection released cleanly |
| Reset after POST | Server commits then closes connection | Outcome unknown; no blind duplicate transaction |
| Tracing/logging | `traceparent`/correlation | Consistent traces/logs and redaction |

**You cannot prove parity solely by mocking `RestClient` or `RestTemplate` in unit tests.** At minimum, test against a local HTTP server capturing actual wire paths/queries/headers/bodies, plus tests through proxies or gateways if your architecture uses them.

### 14.2. MockRestServiceServer with RestClient.Builder

Spring Test supports `MockRestServiceServer` to verify HTTP calls generated by Spring clients. For `RestClient`, bind the mock server to `RestClient.Builder`:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientContractTest {
    @Test
    void preservesUriAndParsesJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://catalog.example.test");
        MockRestServiceServer mock =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        mock.expect(requestTo(
                    "https://catalog.example.test/v1/products/42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                    "{\"id\":\"42\",\"name\":\"Desk\"}",
                    MediaType.APPLICATION_JSON));

        ProductDto product = client.get()
                .uri("/v1/products/{id}", "42")
                .retrieve()
                .body(ProductDto.class);

        assertNotNull(product);
        assertEquals("42", product.id());
        mock.verify();
    }
}
```

Here `ProductDto` is a **record/DTO supplied by the exercise**, e.g., `record ProductDto(String id, String name) {}` on Java 17+. This test requires `spring-test` and a compatible JUnit Jupiter version. Mock unit/contract tests verify URI/method/converters, yet **do not measure TLS, proxies, connection pools, or real timeouts**.

### 14.3. Running the Same Test Suite Against Both Adapters

Suppose `LegacyCatalogGateway` and `ModernCatalogGateway` both implement `CatalogGateway`. Write a shared test suite at the **interface/adapter contract** level:

```text
Given HTTP 200 + Product JSON
  When findById("42")
  Then Optional<ProductDto> contains matching data

Given HTTP 404
  When findById("missing")
  Then Optional.empty() per contract

Given HTTP 503 + Retry-After
  When findById("42")
  Then maps to UpstreamUnavailable without firing 3 unbounded retries

Given transport reset before response
  When calling GET
  Then classifies as TransportFailure with deadline enforced
```

To verify requests **on the wire**, run a local HTTP server such as WireMock, MockWebServer, or JDK `HttpServer` and execute both adapters against identical scenarios. Verify URI encoding parity by having the server **record raw paths/queries**; `MockRestServiceServer` alone may mask transport differences.

### 14.4. Testing Migration with Side Effects

For an order-creation POST API:

```text
POST /orders + Idempotency-Key=op-42
  -> server creates order-8431
  -> 201 response lost due to reset
```

The client must report **outcome unknown** or reconcile per contract—never default to retrying a second order creation. Migration must never turn behavior into "on any exception, rerun the lambda" without verifying idempotency.

## 15. Operations: Proving Migration Improved Things with Metrics

Before and after migration, measure:

| Category | Metrics / Observations |
| --- | --- |
| HTTP | Requests/sec, 2xx/3xx/4xx/5xx status distribution, p50/p95/p99 latency |
| Network | DNS/TLS/connect/read timeouts, resets, proxy 407, redirect counts |
| Pool | Leased/available/pending connections if supported by transport |
| Retries | Attempts per logical call, retry amplification, backoff duration |
| Error contract | Schema-invalid responses, Problem Details vs. vendor format, unexpected 204 |
| Business | Final order success rate, duplicate transactions, accepted vs. completed |
| Security | Header/token redaction, wrong scope/tenant, cross-origin redirects |
| Observability | Trace continuity, correlation IDs, route templates, and log context |
| Resources | Heap, CPU, thread counts, open sockets/file descriptors, GC |

Keep tokens, user IDs, per-request correlation IDs, and raw URLs with sensitive queries out of metric labels. If a goal is **reducing boilerplate**, also track adapter lines of code, missing-header bug rates, test coverage, and time to add a new integration.

### 15.1. Anomalies You Might Encounter When Enabling RestClient

- HTTP latency rises without CPU rising: likely pool lease waits, connect timeouts, or a different proxy.
- HTTP 404 spikes: path/query encoding changed; inspect raw wire requests before touching error logic.
- 401 spikes: Bearer token interceptor or context propagation wasn't wired properly.
- 429 spikes: multi-layer retries triggered, not the fluent API itself.
- 200 with body yet DTO fails: message converter or Jackson settings diverged.
- 204 causes null pointers: caller assumed every 2xx carries a body.
- 202 treated as finished: adapter discarded operation state.
- Heap spikes: streaming code was replaced with `body(byte[].class)`.

**Keeping the same transport while changing the API** isolates variables: if behavior shifts, you can focus on invocation/status/URI/converters. Conversely, when swapping transports, treat it as a separate measured change.

## 16. Case Studies and Guided Solutions

### Case A — Spring Boot 2.7 and Request to "Migrate Now"

A Spring Boot 2.7 service runs on Java 11 with 40 stable `RestTemplate` call sites. The team wants `RestClient` without upgrading Java or the framework.

**Question:** Why can't you just add the import? What is a sound plan?

**Hint:** `RestClient` requires Spring Framework 6.1+. Boot 2.x uses Spring Framework 5.x; moving requires a platform upgrade plan (Java 17+, Jakarta, and compatible dependencies). Meanwhile, **wrap RestTemplate behind adapters** and harden timeouts/pools/tests; never hack individual Spring modules to force newer APIs.

### Case B — After Migration, GET Not-Found No Longer Returns Optional.empty

The old `RestTemplate` adapter had a custom `ResponseErrorHandler` treating HTTP 404 as a normal response. The new `RestClient` adapter uses `retrieve().body(...)` and now throws an exception.

**Question:** Fix the code or change the contract?

**Hint:** Preserve the **domain contract** unless there is a reason to change it. Configure a status handler or catch the 404 exception inside the new adapter, and re-test 404/401/409/503. Never leak HTTP library differences into business services.

### Case C — RestClient "Is Slower" Due to Missing Pool

`RestTemplate` used Apache HttpClient 5 with a 100-connection pool. In the migration PR, `RestClient` was created via `RestClient.create()` without the old request factory. Under load, p99 latency jumps.

**Question:** Is this enough evidence to conclude `RestClient` has poor performance?

**Hint:** No. Compare actual request factories, connection reuse, per-route pool limits, proxy/TLS, timeouts, and new connection counts. Benchmark with the exact same transport before comparing the two APIs.

### Case D — HMAC-Signed URL Fails After Switching Builders

Legacy `RestTemplate` sent `q=c%2B%2B%20%26%20java`; new `RestClient` encodes the query differently, causing the partner to reject signatures.

**Question:** What should you inspect?

**Hint:** Raw wire URI path/query, parameter ordering, UTF-8 percent-encoding, `+` vs. `%20`, double encoding, and HMAC canonicalization rules. Never compare two URLs by decoding them first when signatures hash raw request URI bytes.

### Case E — Report-Creation POST Returns 202

The old service saved `operationId` from `202` and polled; the new `RestClient` code returns only the DTO body and marks the job "completed" immediately after `retrieve()`.

**Question:** What needs fixing?

**Hint:** Retain status and headers via `toEntity(...)` or a wrapper; map `202` to `Accepted(operationId)` and follow the polling workflow. Never retry POST simply because the report isn't ready yet.

### Case F — Should Migration Switch to WebClient?

A blocking Spring MVC service makes 20 synchronous calls/sec, mostly waiting on a partner API. The team proposes migrating immediately to `WebClient` because "non-blocking is definitely faster."

**Hint:** `WebClient` fits systems needing a reactive/async model, yet it changes the programming model, cancellation/context propagation, error mapping, and tests. If the service already meets load targets without reactive goals, `RestClient` is a far less disruptive fluent sync option; still enforce timeouts, pools, rate limits, and measurements.

## 17. Migration Decision and Implementation Checklist

### Before Deciding

- [ ] Document **actual** JDK, Spring Framework/Boot, BOM, and runtime versions.
- [ ] Confirm Framework supports `RestClient` (6.1+) and map compatibility if an upgrade is required.
- [ ] Inventory call sites, custom `ResponseErrorHandler`s, interceptors, converters, URI builders, transports, and proxy/TLS settings.
- [ ] Define measurable goals: reduce boilerplate, unify APIs, fix observability, lower risk, or improve operations.
- [ ] Evaluate **keeping RestTemplate and tuning config**; never assume migration is automatically better.

### During Execution

- [ ] Introduce adapter interfaces so callers stay decoupled from `RestTemplate`/`RestClient`.
- [ ] Preserve status/header/body semantics, including `201`/`202`/`204` and `4xx/5xx` errors.
- [ ] Preserve message converters, JSON settings, URI encoding, `Content-Type`/`Accept`, and generic types.
- [ ] Preserve per-request Bearer tokens, correlation/trace IDs, `User-Agent`, tenant boundaries, and redaction.
- [ ] Configure request factory, connection pool, and timeouts explicitly; never swap transport accidentally.
- [ ] Never auto-retry POST/PUT/DELETE without idempotency and contract backing.
- [ ] With `exchange(...)`, **check status explicitly** and close/consume bodies within scope.
- [ ] Maintain real HTTP tests for raw URIs, headers, statuses, network faults, retries, proxies, streaming, and large responses.
- [ ] Migrate adapter-by-adapter with rollback capability and without shadowing side-effecting writes.

### After Rollout

- [ ] Monitor HTTP p95/p99, status/error mapping, pool pending/leased, timeouts, retry attempts, and resource usage.
- [ ] Track **final business success rate**, not just 2xx HTTP response rate.
- [ ] Verify no tokens, cookies, or PII leak in logs/traces and no credentials follow invalid redirects.
- [ ] Delete old adapters **only when** zero callers remain and operational observation passes cleanly.
- [ ] Lock down ownership of client/connection-manager beans to guarantee proper shutdown.

**Conclusion:** Moving from `RestTemplate` to `RestClient` is a **platform-version and adapter-design decision**, not merely a Java syntax swap. On Spring Framework 6.1+ and for new synchronous integrations, `RestClient` usually offers a cleaner fluent API; for stable legacy systems, keeping `RestTemplate` and fixing the underlying HTTP infrastructure often delivers greater value. The right decision is the one that **preserves or improves real HTTP contracts**—URIs, auth, errors, timeouts, pools, retries, observability, and business outcomes—backed by tests and post-rollout telemetry.
