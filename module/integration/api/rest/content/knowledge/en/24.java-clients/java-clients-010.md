# RestTemplate in Existing Systems and a Version-Appropriate Upgrade Path

## 1. Why shouldn't RestTemplate be replaced via find-and-replace?

Many Java systems still use **RestTemplate** to call product, payment, shipping, or partner APIs. Calls like **getForObject**, **exchange**, and **postForEntity** may have run reliably for years. Yet Spring introduced **RestClient** for modern synchronous HTTP, while **WebClient** addresses reactive/non-blocking and streaming needs.

Upgrading a client is more than renaming methods. A switch can alter the **HTTP transport**, URI encoding behavior, JSON converters, error handlers, cookies, redirects, timeouts, connection pools, proxies, and OAuth2 headers. For payments or multi-tenant systems, a minor discrepancy can trigger duplicate requests or leak credentials.

This lesson belongs to the **Java Clients** chapter of the **INTEGRATION_API_REST** module: learning REST communication by resource/URI, HTTP methods/statuses, caching, idempotency, OpenAPI, authentication/authorization, error handling, and Java/Spring testing. The focus is **maintaining RestTemplate safely and migrating incrementally**, rather than swapping the entire system without evidence.

Objectives:

1. Choose a strategy based on your deployed **Java, Spring Framework, and Spring Boot versions**.
2. Understand RestTemplate with **ClientHttpRequestFactory**, interceptors, converters, and error handlers.
3. Inventory the HTTP contract, timeouts, TLS, statuses, and retries before migrating.
4. Use **RestClient.create(restTemplate)** when supported by the platform to preserve initial configuration.
5. Compare **wire-level** requests/responses, test 4xx/5xx, auth, and retry consequences.
6. Plan rollout/rollback according to business risk.

## 2. Version and decision matrix

| Platform | Available synchronous client | Recommendation |
| --- | --- | --- |
| **Spring Framework 5.3 / Boot 2.7** | RestTemplate; **no RestClient yet** | Stabilize the legacy client; plan Spring/Java upgrade first |
| **Spring Framework 6.0 / Boot 3.0–3.1** | RestTemplate; **no RestClient yet** | Audit Java 17, Jakarta, transport config; do not copy 6.1 RestClient snippets into this branch |
| **Spring Framework 6.1 / Boot 3.2** | RestTemplate and **RestClient** | Can migrate downstream integrations incrementally with RestClient |
| **Spring Framework 6.2 / Boot 3.x compatible** | RestTemplate and RestClient | Prefer RestClient for new synchronous code, continue migrating legacy |
| **Spring Framework 7.0 / Boot 4.x compatible** | RestClient; RestTemplate still exists but is **deprecated** | Prepare to replace RestTemplate before removal in future releases |

- **RestClient arrived in Spring Framework 6.1** and does not exist as a class in the 5.3/6.0 lines. Do not force Spring 6.1 jars into Boot 2.7 to use the new API.
- **Spring 6.0 requires Java 17** and moves many APIs from **javax** to **jakarta**. Upgrading the platform is a separate task; do not bundle an HTTP client swap into that major change without tests.
- Spring 7.0 documentation marks **RestTemplate deprecated**, though deprecated **does not mean immediately non-functional**. Removal timelines must be checked against official release notes and documentation for your actual version, never guessed.
- Spring Boot 3 and 4 may change builder packages and auto-configuration. Only follow examples matching your **active BOM**.
- RestTemplate and RestClient share much of the same infrastructure, yet when creating default clients, **transports can differ**, altering TLS, redirects, PATCH, timeouts, or connection reuse.

**WebClient** has existed since Spring 5 and fits reactive pipelines, streaming, SSE, or high-concurrency non-blocking I/O. If an application is mostly blocking Spring MVC/JDBC, replacing RestTemplate with WebClient and calling **block()** everywhere yields no reactive benefit. **RestClient is also a blocking client**; its main advantages are a fluent API and forward support.

## 3. Anatomy of RestTemplate and familiar APIs

~~~mermaid
flowchart LR
    A[Service code] --> B[RestTemplate / URI template]
    B --> C[Request interceptor]
    C --> D[ClientHttpRequestFactory]
    D --> E[Transport TLS / proxy]
    E --> F[ResponseErrorHandler]
    F --> G[HttpMessageConverter]
    G --> H[DTO / ResponseEntity]
~~~

- **ClientHttpRequestFactory** selects the transport, affecting connection pooling, proxies, TLS, PATCH, and redirects.
- **ClientHttpRequestInterceptor** adds metadata, tracing, and Authorization; interceptor ordering can matter.
- **HttpMessageConverter** reads/writes JSON, XML, or binary per media type and configured libraries.
- **ResponseErrorHandler** decides how 4xx/5xx are treated as errors and converted into exceptions.

| RestTemplate API | Meaning |
| --- | --- |
| **getForObject** | GET, returns body; obscures status/headers |
| **getForEntity** | GET, returns ResponseEntity with status, headers, body |
| **postForObject** | POST, retrieves body |
| **postForEntity** | POST, allows reading Location and status |
| **postForLocation** | POST, returns URI from the Location header |
| **put / delete** | PUT/DELETE, normally do not return ResponseEntity |
| **exchange** | General request execution, supports RequestEntity and generic types |
| **execute** | Low-level callback API for customizing request/response; requires managing streams |

**DefaultResponseErrorHandler** normally converts 4xx/5xx statuses into exceptions in the **RestClientResponseException** hierarchy (e.g., HttpClientErrorException.NotFound). Calling `getForObject` and checking for null **does not handle 404**. If a project uses a custom ResponseErrorHandler, document exactly how it handles 404/409/429/5xx before migrating.

## 4. Concrete HTTP contract: keep identical before and after migration

Suppose the Catalog API defines:

~~~http
GET /api/v1/products/prod-42 HTTP/1.1
Host: catalog.example.internal
Accept: application/json
Authorization: Bearer <access-token>
X-Request-Id: req-781
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "prod-42-v7"
Cache-Control: private, max-age=30

{"id":"prod-42","name":"Sách về REST","priceVnd":180000}
~~~

Not found:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.internal/problems/product-not-found",
  "title": "Product not found",
  "status": 404,
  "code": "PRODUCT_NOT_FOUND"
}
~~~

A Java 17+ DTO:

~~~java
public record ProductDto(
        String id, String name, long priceVnd) {}
~~~

### Legacy client with exchange

~~~java
public final class LegacyCatalogClient {
    private final RestTemplate rest;
    private final String baseUrl;

    public LegacyCatalogClient(
            RestTemplate rest, String baseUrl) {
        this.rest = rest;
        this.baseUrl = baseUrl;
    }

    public ProductDto find(String id, String token) {
        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(token);

        ResponseEntity<ProductDto> reply = rest.exchange(
            baseUrl + "/api/v1/products/{id}",
            HttpMethod.GET,
            new HttpEntity<Void>(headers),
            ProductDto.class,
            id
        );

        ProductDto value = reply.getBody();
        if (value == null) {
            throw new IllegalStateException(
                "Catalog 2xx nhưng thiếu body sản phẩm");
        }
        return value;
    }
}
~~~

**baseUrl** comes from trusted configuration, e.g., `https://catalog.example.internal`. **id** must be a valid resource ID passed as a URI template variable; never let callers pass arbitrary URLs. **token** comes from a trusted auth mechanism with the right audience/scope for Catalog API. On Java 8/11 codebases, DTOs can be POJOs; records are just illustrative and do not require rewriting DTOs when updating RestTemplate.

**Not yet ready to migrate:** you must know whether 404 triggers an exception via the default handler, whether the API accepts bodyless **304**, whether interceptors attach tenant/correlation IDs, whether a **custom ObjectMapper** is used, and which request factory handles TLS/mTLS. Compare statuses, headers, bodies, and exception mappings.

## 5. Keeping RestTemplate safe before a platform upgrade

Lacking RestClient in Spring 5.3 or 6.0 **is no reason** to keep an arbitrarily configured RestTemplate. A first step can lock down timeouts, security, connection reuse, and tests without changing the client's public API.

### Explicit transport configuration

Framework example using **SimpleClientHttpRequestFactory**, independent of Boot-version RestTemplateBuilder APIs:

~~~java
@Configuration
public class LegacyHttpConfiguration {

    @Bean
    RestTemplate catalogRestTemplate() {
        SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(2_000);
        factory.setReadTimeout(5_000);

        RestTemplate rest = new RestTemplate(factory);
        // Register verified interceptors / error handlers;
        // do not drop existing configuration when replacing the bean.
        return rest;
    }
}
~~~

**SimpleClientHttpRequestFactory uses HttpURLConnection** and has limitations such as transport-dependent PATCH support. If the system needs mTLS, connection pooling, complex proxies, or PATCH, pick an appropriate request factory (such as Apache HttpComponents) at a **library version compatible with Spring**; legacy HttpComponents 4 configurations must not be blindly swapped to version 5 without testing.

In Spring Boot, **RestTemplateBuilder** helps standardize configuration, though its methods/packages vary across Boot 2/3/4. Never replace a customized bean with **new RestTemplate()**, losing auto-customizers, converters, or SSL settings.

**RestTemplate is thread-safe for sharing once configured; never mutate interceptors, message converters, or the request factory while multiple threads are calling.** Configure separate beans per downstream when auth, proxy, or timeouts differ.

### Timeouts and connection pooling

- **Connect timeout** protects establishing the connection.
- **Read/response timeout** protects when connected yet downstream responds slowly.
- **Pool-acquire timeout** prevents waiting too long for a socket when the connection pool is full.
- **Overall deadline** covers all attempts/retries and the workflow; connect timeout **does not replace** it.

Changing transports can alter **redirects, PATCH, DNS, TLS handshakes, cookies, and keep-alive**, even when the Java API call looks identical. Run timeout, redirect, mTLS, proxy, and concurrency tests on the exact transport used in production.

## 6. Two-step path with RestClient.create(restTemplate)

Once on **Spring Framework 6.1+**, Spring provides a bridge:

~~~java
RestClient migrated = RestClient.create(existingRestTemplate);
~~~

This initializes RestClient from an **existing RestTemplate's configuration**, helping **limit simultaneous changes**: request factory, interceptors, message converters, and URI setup can be reused per Spring's mechanics. You do not need to rewrite every interceptor before switching call sites.

Illustrative bean configuration:

~~~java
@Configuration
public class CatalogClientConfiguration {

    @Bean
    RestTemplate legacyCatalogRestTemplate() {
        // In a real system, this is the verified legacy bean.
        return new RestTemplate();
    }

    @Bean
    RestClient catalogRestClient(
            @Qualifier("legacyCatalogRestTemplate")
            RestTemplate legacy) {
        return RestClient.create(legacy);
    }
}
~~~

**The snippet above only shows the wrapping mechanics**: the RestTemplate creation must keep the project's actual request factory, token interceptors, SSL, timeouts, converters, and monitoring. Never replace an old mTLS-configured bean with a blank RestTemplate.

### Step A: switch call sites incrementally while keeping infrastructure

~~~java
public final class ModernCatalogClient {
    private final RestClient rest;
    private final String baseUrl;

    public ModernCatalogClient(
            RestClient rest, String baseUrl) {
        this.rest = rest;
        this.baseUrl = baseUrl;
    }

    public ProductDto find(String id, String token) {
        ProductDto product = rest.get()
            .uri(baseUrl + "/api/v1/products/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .headers(headers -> headers.setBearerAuth(token))
            .retrieve()
            .onStatus(s -> s.value() == 404,
                (req, res) -> {
                    throw new ProductNotFoundException(id);
                })
            .body(ProductDto.class);

        if (product == null) {
            throw new IllegalStateException(
                "Catalog 2xx nhưng thiếu body sản phẩm");
        }
        return product;
    }
}
~~~

**ProductNotFoundException** is an application-defined exception. **onStatus** in RestClient takes handlers with request and response; use predicates/exceptions matching your Framework version. In particular, **a custom ResponseErrorHandler in RestTemplate must not be assumed strictly equivalent to RestClient status handlers**: verify with tests for 404, 409, 429, 500, and error response bodies.

After migrating each endpoint, verify **request method, URI encoding, queries, headers, byte payloads, statuses, exceptions, and latency**. Never change the client API, mTLS, JSON format, and retry policy simultaneously on a critical flow that is hard to roll back.

### Step B: move configuration cleanly to RestClient.Builder

Once call sites use RestClient and contract tests are stable, build a **RestClient.Builder** independent of RestTemplate. Then migrate each interceptor, request factory, observation, and converter into the new configuration—keeping the legacy transport first before evaluating transport upgrades separately.

~~~java
@Bean
RestClient catalogClient(
        ClientHttpRequestFactory testedFactory) {
    return RestClient.builder()
        .baseUrl("https://catalog.example.internal")
        .requestFactory(testedFactory)
        .defaultHeader(
            HttpHeaders.ACCEPT,
            MediaType.APPLICATION_JSON_VALUE)
        .build();
}
~~~

This example **omits re-adding** authentication/tracing interceptors, so it is only a skeleton. Production must carry full security, timeouts, TLS/proxy, and observability—never deploy straight from a skeleton missing those policies. **Avoid setting a fixed user token in defaultHeader on a singleton client**; provide the right token per request.

### Why keep the transport?

Spring documentation notes that when using default clients without extra libraries, **RestTemplate** may pick **SimpleClientHttpRequestFactory / HttpURLConnection**, whereas **RestClient** picks **JdkClientHttpRequestFactory / java.net.http.HttpClient**. Changing HTTP libraries can alter redirects, PATCH, timeouts, or wire behavior. Migrating via `RestClient.create(existing)` separates **API usage changes** from **HTTP transport changes**, letting you decide separately whether the transport needs upgrading.

## 7. Controlled API method mapping table

| RestTemplate | RestClient 6.1+ | What must be verified |
| --- | --- | --- |
| **getForObject(url, Type.class)** | **get().uri(url).retrieve().body(Type.class)** | 200/empty body, 404 exception |
| **getForEntity** | **get().uri(...).retrieve().toEntity(Type.class)** | HTTP headers, ETag, Content-Type |
| **postForObject** | **post().uri(...).body(dto).retrieve().body(Type.class)** | Content-Type, 201/202, side effects |
| **postForEntity** | **post().uri(...).body(dto).retrieve().toEntity(Type.class)** | Location and status |
| **postForLocation** | **post().uri(...).body(dto).retrieve().toBodilessEntity().getHeaders().getLocation()** | Location header actually present |
| **put** | **put().uri(...).body(dto).retrieve().toBodilessEntity()** | Separate contract if 200 has body |
| **delete** | **delete().uri(...).retrieve().toBodilessEntity()** | 204, 404, and idempotency |
| **exchange(RequestEntity, ...)** | **method(...).uri(...).headers(...).body(...).retrieve().toEntity(...)** or **exchange(...)** | No loss of method/headers/generic type |
| **ParameterizedTypeReference** | **retrieve().body(new ParameterizedTypeReference<...>() {})** | Generic type not erased |

Every row in the table is a **conceptual mapping**, not a blind AST search-and-replace. Legacy **getForObject** calls may take URI template variables, interceptors injecting headers, custom request factories, and distinct error handlers; RestClient must preserve that contract.

When using low-level **RestClient.exchange((request, response) -> ...)**, remember **retrieve status handlers do not run automatically inside exchange**; the callback must explicitly check status, content type, response body, and close resources per contract. When only standard body/status/headers are needed, **retrieve** is simpler and safer.

When fetching a generic collection:

~~~java
List<ProductDto> products = rest.get()
    .uri("/api/v1/products")
    .retrieve()
    .body(new ParameterizedTypeReference<List<ProductDto>>() {});
~~~

Never pass **List.class** if the client needs exact `ProductDto` elements; Jackson can deserialize list elements into Maps instead of DTOs.

## 8. Handling statuses, error bodies, and bodyless responses

A client swap cannot be called equivalent if error classification diverges. Suppose the API returns an error as **application/problem+json**:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.internal/problems/duplicate-order",
  "title": "Order already exists",
  "status": 409,
  "code": "DUPLICATE_ORDER"
}
~~~

**RestTemplate.getForObject** with the default error handler normally throws an exception before mapping the body to a success DTO. **RestClient.retrieve** likewise turns 4xx/5xx into exceptions, yet custom policies, error bodies, and headers must still be verified rather than assumed from method names.

An adapter should translate downstream failures into **stable domain errors**:

~~~java
public ProductDto load(String id) {
    try {
        return rest.get()
            .uri("/api/v1/products/{id}", id)
            .retrieve()
            .body(ProductDto.class);
    } catch (HttpClientErrorException.NotFound ex) {
        throw new ProductNotFoundException(id);
    } catch (RestClientResponseException ex) {
        throw new CatalogUnavailableException(
            "Catalog HTTP " + ex.getStatusCode().value(), ex);
    } catch (ResourceAccessException ex) {
        throw new CatalogUnavailableException(
            "Catalog transport failure", ex);
    }
}
~~~

**Never return raw `ex` messages to external clients**; error bodies may contain PII, access tokens, or untrusted content. Production policies also need finer handling for **400/401/403/409/429/5xx** per contract rather than turning every non-404 into "unavailable".

A behavioral checklist to verify:

| Downstream HTTP | Client behavior to preserve |
| --- | --- |
| **200 OK** | Read exact DTO and Content-Type |
| **201 Created** | Check Location and representation if API promises one |
| **202 Accepted** | Only indicates work accepted; poll operation status |
| **204 No Content** | **Do not parse JSON**; return void or empty response |
| **304 Not Modified** | **No body**; use local cache matching validator/variant |
| **400/422** | Map validation/semantic errors, no blind retry |
| **401/403** | Separate missing auth from insufficient permissions; never escalate privileges |
| **404** | Not found or hidden resource, per upstream contract |
| **409/412** | Business conflict vs. HTTP precondition |
| **429/503** | May retry with bounds given valid Retry-After |
| **Timeout/reset** | No reliable status; POST outcome may be uncertain |

If the client sends **If-None-Match**, inspect **ETag/Cache-Control/Vary** on 304 rather than checking only for a null body. Consumer-side caching is an explicit decision; never pass downstream ETags as the composite API's ETag without verifying representation and permissions.

### Errors when using low-level exchange

With **RestClient.exchange(...)**, the callback is responsible for checking error codes and deserializing; **retrieve's default status handlers are not applied to exchange**. For special flows like large file downloads, streaming, or 304, exchange gives explicit control, provided the response is closed and bodies are bounded properly.

A reliable migration requires a **signed-off status mapping table** tested row by row, not merely a green compile.

## 9. Timeouts, connection pools, and retries are operational contracts

Replacing RestTemplate with RestClient does not automatically add **connect/read timeouts, bulkheads, circuit breakers**, or idempotency. Each has a distinct role:

- **Connect timeout:** bounds connection setup.
- **Read/response timeout:** bounds waiting for data after connecting.
- **Pool acquire timeout:** bounds waiting for an idle socket; especially vital for Apache/Jetty clients.
- **Overall deadline:** budget for the entire call and retries, not a single attempt.
- **Concurrency limit:** protects upstream and downstream from too many waiting calls.

RestTemplate and RestClient can share **the same ClientHttpRequestFactory** to minimize transport changes. When switching factories from Simple to JDK/Apache, measure connection reuse, TLS, proxies, and timeouts separately. **Creating a client/request factory per call** destroys connection reuse and exhausts sockets.

### Retries must obey HTTP semantics

| Operation | Should auto-retry? |
| --- | --- |
| **GET** | Usually retryable on transient errors within bounded attempts/deadline |
| **PUT/DELETE** | HTTP-idempotent, yet check side effects and contract |
| **POST creating orders/payments** | Only with an **Idempotency-Key**/business key and published deduplication |
| **401/403/400** | Do not retry unconditionally |
| **429/503** | May use backoff/jitter, respecting Retry-After within bounds |

Example:

~~~http
POST /api/v1/payment-intents HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ord-501-charge-v1

{"orderId":"ord-501","amountMinor":180000,"currency":"VND"}
~~~

If a network reset happens **after the payment server commits**, the consumer may miss the 201. Retry with the **same key and same payload** within the server's supported window, or GET status/reconcile by business reference; never generate a new key per attempt. Stacked retries across SDK, service, and gateway multiply load exponentially; configure retries at one clear layer with **backoff + jitter** and an **overall deadline**.

**Retry-After** may be delta-seconds or an HTTP-date; parse accurately. Retry only if remaining time suffices; canceling the root request should stop unneeded attempts. For operations with unclear outcomes, **never infer timeout = guaranteed rollback**.

## 10. Security while both clients coexist

### Authentication and tenant isolation

A shared client bean **must never hold a user access token in a mutable field**. Attach tokens to the **right request**; with OAuth2 client credentials, verify downstream **audience/scope**. Never forward raw user tokens to services with a different audience.

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(tokenForThisRequest);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
~~~

During migration, audit interceptors that send **Authorization, X-Tenant-Id, X-Request-Id** and their generation/validation rules. Never trust client-supplied `X-Tenant-Id` if downstream relies on it for authorization; derive the real tenant from a trusted principal/context.

### TLS, endpoints, and redirects

- Base URLs must come from **trusted configuration**, never letting user requests supply arbitrary full URLs.
- Require HTTPS unless an internal protocol has dedicated security controls; verify certificates, hostnames, and mTLS.
- When endpoints return redirects, never auto-forward Authorization to another origin. Test redirects from an internal host to an unlisted host.
- Guard against **SSRF** when endpoints are dynamically configured: control DNS, host/port, private/loopback/link-local/metadata IPs, redirects, IPv4/IPv6, and egress policies.
- Never place tokens, secrets, or PII in URIs, query strings, or logs.
- Cap request/response sizes and JSON nesting; never log raw error bodies when downstream fails.

### Interceptors and observability

**ClientHttpRequestInterceptors** for tracing and auth can be reused on RestClient, after verifying **ordering, concurrency safety, header logging, and request body replay**. A logging interceptor that prints raw Authorization or PII response bodies is a vulnerability even on 200 responses.

During migration, monitor **p95/p99 latency, 4xx/5xx error rates, timeouts, connection pool waits, retry attempts, and correlation IDs**. Never put raw URLs containing private IDs or exception details into unbounded-cardinality metric labels.

## 11. HTTP Interface or WebClient?

In Spring 6.1+, **@HttpExchange** can run via **HttpServiceProxyFactory + RestClientAdapter**; it cuts HTTP mapping boilerplate yet **does not set up TLS, tokens, timeouts, or error handling**.

~~~java
@HttpExchange("/api/v1/products")
interface CatalogApi {
    @GetExchange("/{id}")
    ProductDto find(@PathVariable String id);
}
~~~

**WebClient** fits when reactive/non-blocking or SSE/NDJSON is needed. Pure blocking Spring MVC need not switch stacks. Java 21 virtual threads lower the cost of threads waiting on I/O, yet **do not raise downstream capacity**.

## 12. Testing contracts before and after migration

Apply the **same test matrix** to RestTemplate and RestClient. **MockRestServiceServer** checks requests/responses at the Spring layer; WireMock or MockWebServer tests transport, timeouts, redirects, and real sockets.

Example verifying a RestClient wrapped from RestTemplate:

~~~java
@Test
void migratedClientPreservesGetContract() {
    RestTemplate legacy = new RestTemplate();
    MockRestServiceServer server =
        MockRestServiceServer.createServer(legacy);
    RestClient modern = RestClient.create(legacy);

    server.expect(requestTo(
            "https://catalog.example.internal/products/prod-42"))
        .andExpect(method(HttpMethod.GET))
        .andExpect(header(HttpHeaders.ACCEPT, "application/json"))
        .andRespond(withSuccess(
            "{\"id\":\"prod-42\",\"name\":\"Sách REST\","
                + "\"priceVnd\":180000}",
            MediaType.APPLICATION_JSON));

    ProductDto value = modern.get()
        .uri("https://catalog.example.internal/products/{id}",
            "prod-42")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve().body(ProductDto.class);

    assertEquals("prod-42", value.id());
    server.verify();
}
~~~

Use this snippet only on **Spring 6.1+**, with Spring Test/JUnit imports. Production tests must use the legacy bean with its actual **interceptors, request factory, Jackson, and SSL**; this test does not verify transport behavior because the mock server replaces HTTP I/O.

| Case | Invariant |
| --- | --- |
| 200/201/202/204/304 | Accurate body, Location, ETag, status |
| 400/404/409/429/503 | Error mapping and Problem Details unchanged unintentionally |
| URI encoding/headers | Accurate method, path/query, Accept, Content-Type |
| Timeouts, proxy, mTLS | Behavior measured on real HTTP transport |
| POST retry | Preserves Idempotency-Key and payload, no duplicates |
| Two concurrent tenants | Tokens never cross or leak in logs |
| Redirect to foreign host | Authorization never forwarded |
| High concurrency | Pool limits, queues, p95/p99 stay within thresholds |

**Never shadow payment POSTs to compare two clients**: those are two transactions capable of side effects. Shadow GETs only when the API is safe and authorized.

## 13. Phased rollout and rollback

1. **Baseline:** document versions, transport, headers/statuses, latency, timeouts, and error rates; add RestTemplate tests.
2. **Separate platform upgrade:** resolve Java 17/Jakarta/BOM if currently on Boot 2.x or Framework 6.0.
3. **Bridge:** create RestClient from the existing RestTemplate; migrate integrations one by one, preserving request factory and auth.
4. **Canary:** use a feature flag on low-risk traffic, comparing HTTP contracts and metrics before vs. after.
5. **Decouple config:** move to RestClient.Builder, then evaluate transport/pool changes separately if warranted.
6. **Retire legacy:** remove the RestTemplate path after passing tests, load, and security checks.

**Rollback** via feature flag/client adapter must account for already-committed POST requests and idempotency keys; rolling back code does not reverse business transactions. Set rollout stop thresholds on spikes in 5xx, timeouts, p99, and auth errors.

## 14. Exercise: upgrading Catalog and Payment

The project is on **Boot 2.7/RestTemplate**; the target is **Boot 3.2+ / RestClient**.

1. Write a compatibility table of Java/Spring/Boot versions, Jakarta changes, and transports.
2. Inventory interceptors, error handlers, JSON converters, proxies, mTLS, and timeouts.
3. Migrate **Catalog GET** to RestClient, proving 200/404, ETag, and URI encoding are preserved.
4. Migrate **Payment POST** with Idempotency-Key, handling 201/202/409/429/timeouts and reconciling unclear outcomes.
5. Write at least **8 tests**: two-tenant auth, redirects, 404, 409, 429, timeout, POST retry, and Location.
6. Propose a canary/feature flag plan and metrics for latency, pool, error rate, and safe rollback.

**Deliverables:** version table, both clients, HTTP transcripts, test matrix, and migration plan with acceptance criteria.

## 15. Checklist and conclusion

- Never use **RestClient** on Spring versions that do not include this API.
- Preserve **HTTP method, URI, headers, and body/status/error semantics**.
- Preserve or re-verify **TLS/mTLS, proxy, pool, timeouts, and interceptors**.
- Scope tokens by **audience/tenant per request**, avoiding SSRF/redirect secret leaks.
- Retry POSTs only with **idempotency and reconciliation capability**.
- Test old/new side-by-side against the same contract, plus real transport tests.
- Roll out with **canary, observability, and rollback** without introducing new side effects.

**Conclusion:** RestTemplate can still be maintained safely on older versions. On **Spring Framework 6.1+**, the long-term path for synchronous HTTP is **RestClient**, migrated incrementally via **RestClient.create(restTemplate)** and then dedicated configuration. **WebClient** is only needed when reactive/streaming requirements justify it. The measure of success is **HTTP correctness, security, latency, and data integrity**, not how many calls were renamed.

### Official documentation

- Spring 6.2 REST Clients: https://docs.spring.io/spring-framework/reference/6.2/integration/rest-clients.html
- Spring REST Clients and migration: https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- Spring Engineering, 30/09/2025: https://spring.io/blog/2025/09/30/the-state-of-http-clients-in-spring/
