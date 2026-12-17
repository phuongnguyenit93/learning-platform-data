# Migrating RestTemplate to RestClient in Synchronous Applications

A Spring MVC application uses **RestTemplate** to call inventory, payment, and partner services. The development team wants to migrate to **RestClient** for its readable fluent API, consistent configuration, and clearer response control. The top priority is not swapping one Java call for another: **the HTTP contract and business behavior must remain intact**. GETs must still send the exact URL, credentials, and Accept header; POSTs must retain the same Content-Type/body; 404/429/503 must still be classified accurately; timeouts, retries, connection pooling, and observability must not shift silently.

**RestClient is still a synchronous/blocking HTTP client.** Migrating from `RestTemplate` to `RestClient` **does not** automatically make the application reactive, does not replace Spring MVC with WebFlux, does not create backpressure, and does not eliminate network latency. The benefit is a clearer request/response model and consistent configuration; efficiency and correctness still depend on the underlying HTTP transport, connection management, JSON codecs, and how the application handles errors.

This lesson belongs to the **Client Migration** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module focuses on designing reliable HTTP clients for service integration: URI, headers, HTTP methods, responses, authentication, timeouts, retries, connection pooling, observability, and testing abnormal network conditions. Here we build a **verifiable migration roadmap** using Java 21+, Spring Framework 6.1+ (`RestClient` was introduced in 6.1), JUnit 5, and an HTTP test server.

After this lesson, you will be able to:

1. Distinguish the goal of **changing the HTTP calling API** from **changing the execution architecture**.
2. Inventory `RestTemplate` usages, request factory configurations, interceptors, error handlers, converters, and URI builders before migration.
3. Migrate **GET, POST, PUT, PATCH, DELETE, HEAD**, `ResponseEntity`, and generic collection responses to the `RestClient` API.
4. Preserve **method, URL/encoding, headers, authentication, payload, allowed statuses, and error taxonomy**.
5. Understand the differences among **`retrieve()`**, **`toEntity()`**, **`toBodilessEntity()`**, **`onStatus()`**, **`defaultStatusHandler()`**, and **`exchange()`**.
6. Migrate **connection pooling, connect/read timeouts, interceptors, message converters, and observability** in a controlled way.
7. Use **`RestClient.create(restTemplate)`** as a transitional step when appropriate, without assuming configuration and semantics are copied identically.
8. Design an **adapter boundary** so implementation swaps do not leak into business/domain code.
9. Write **parity/contract tests** with JUnit 5, `MockWebServer`, or `MockRestServiceServer` before enabling the new client.
10. Execute **canary, feature flag, and rollback**, compare metrics and failure classifications, and handle migration drift.

> **Version Scope:** Examples use Spring Framework 6.1+ APIs and Java 21. Certain signatures, default HTTP request factories, interceptor/observation integrations, and timeout setters change across Spring/Boot/Apache HttpClient versions. Before deploying to production, verify APIs against your project's dependency BOM, compile, and run parity tests. Code fragments in this lesson are for learning purposes, not an executed build. There is no additional `SPECIAL_NOTE`.

## 1. RestTemplate and RestClient: Nature and Migration Scope

### 1.1. Two APIs for the Same Synchronous HTTP Model

**RestTemplate** provides familiar convenience methods:

~~~java
ProductDto product = restTemplate.getForObject(
        "/v1/products/{id}", ProductDto.class, productId);
~~~

**RestClient** expresses a request in steps:

~~~java
ProductDto product = restClient.get()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .body(ProductDto.class);
~~~

In both cases, when invoked inside a blocking Spring MVC handler, the calling thread waits for the HTTP result according to the underlying implementation. Both APIs can share the same **`ClientHttpRequestFactory`**, **`HttpMessageConverter`**, and **`ClientHttpRequestInterceptor`**. However, default configurations, status handling, and response consumption follow different paths that require testing.

### 1.2. What Migration Can Improve

- Fluent DSL expresses method, URI, headers, body, and response handling in a readable order.
- Builders make it easy to configure one client per upstream instead of one global `RestTemplate` with scattered mutations.
- Declarative **`onStatus`** per request and **`defaultStatusHandler`** on the builder.
- **`exchange`** API for explicit control over response headers/status/body when needed.
- Same ecosystem of Spring HTTP message converters, observations, and request factories, facilitating incremental refactoring.

These are **API/design/maintainability** benefits, not automatic proof of higher throughput or lower p99. To optimize performance, benchmark the HTTP connector, pool, retries, and real workload.

### 1.3. What Does Not Change Automatically

| Component | After Migrating RestTemplate to RestClient |
| --- | --- |
| **Execution model** | Still synchronous/blocking at the calling API. |
| **Network** | Still uses TCP/TLS/HTTP, governed by DNS and provider latency. |
| **Connection pool** | Matches old behavior only if request factory/pool are configured and reused equivalently. |
| **Timeouts** | Not automatically safer; requires proper transport configuration and overall deadlines. |
| **Retry** | Does not automatically add an appropriate business retry policy. |
| **Idempotency** | POST/PATCH still risk duplicate side effects on retry. |
| **Authentication** | Credential source/refresh/forwarding must be preserved or explicitly redesigned. |
| **JSON contract** | DTO/schema/content type need parity tests; converter config may shift. |
| **Error mapping** | Default 4xx/5xx may look similar, yet custom handlers require migration. |
| **Observability** | Traces/metrics depend on instrumentation and client setup. |

### 1.4. When Is Immediate Migration Unnecessary?

If the application is stable, `RestTemplate` is cleanly wrapped behind an adapter, SLOs are met, and custom transport behaviors are costly to reproduce, migration should be a **scoped, value-driven effort** backed by tests and rollback. There is no need to replace every client in one giant commit just because a new API exists. `RestTemplate` still exists and can continue running in existing systems depending on Spring version/support policy.

### 1.5. Do Not Confuse RestClient With WebClient

~~~mermaid
flowchart TD
    A["Need to migrate HTTP client?"] --> B{"Keep application synchronous?"}
    B -->|Yes| C["RestTemplate -> RestClient"]
    B -->|No; reactive end-to-end| D["Evaluate WebClient + Reactor"]
    C --> E["Preserve blocking transaction/thread model"]
    D --> F["Publishers, scheduling, cancellation/backpressure"]
~~~

If the sole goal is cleaner synchronous code, pick `RestClient`. Switching to `WebClient` only to call **`block()`** on every request adds complexity without bringing reactive benefits. If the goal is migrating the server, database, and downstreams to reactive, that is a different migration program.

## 2. Pre-Migration Inventory: Configuration Is Part of the Contract

### 2.1. Do Not Search Only for `getForObject`

Inventory these usages:

| Group | APIs / Characteristics to Find | Risk If Missed |
| --- | --- | --- |
| **GET** | `getForObject`, `getForEntity`, `exchange` GET | Wrong URI, body, or null/404 semantics. |
| **POST** | `postForObject`, `postForEntity`, `postForLocation`, `exchange` | Wrong body/content type/location/idempotency. |
| **PUT/PATCH/DELETE** | `put`, `patchForObject`, `delete`, `exchange` | Wrong methods, 204 semantics, version preconditions. |
| **Headers** | `HttpEntity`, `RequestEntity`, `defaultHeader`, interceptors | Lost `Authorization`, `Accept`, correlation IDs. |
| **Generic response** | `exchange` + `ParameterizedTypeReference` | Lost generic type `List`/`Page`. |
| **URI building** | `UriTemplateHandler`, `defaultUriVariables`, `encodingMode` | Double-encoding, altered path/query. |
| **Transport** | `ClientHttpRequestFactory`, Apache/JDK, proxy, TLS | Altered pool, keep-alive, timeouts, and SSL. |
| **Error** | `ResponseErrorHandler`, catching `HttpStatusCodeException` | 404/503 turns into decoder failure or different exception. |
| **Converters** | `HttpMessageConverter` list, `ObjectMapper`, charset | Altered JSON fields, enum/date/null behavior. |
| **Cross-cutting** | Interceptors, initializers, observation/tracing, load balancing | Lost headers, metrics, retries, or context. |
| **Resilience** | `RetryTemplate`, Spring Retry, Resilience4j, circuit breaker | Altered retry policy/attempts. |
| **Testing** | `MockRestServiceServer`, WireMock, `MockWebServer` | Test mocks hide wire behavior or fail to bind. |

Each dependency/upstream should have a **design-level inventory sheet** listing operation name, HTTP method/path, auth, headers, request/response DTOs, allowed statuses, error codes, timeouts, retries, caller count, and criticality. That is an organizational checklist, not an instruction to create extra files in this lesson.

### 2.2. Record Current Runtime Behavior

A `RestTemplate` may be configured with:

~~~java
RestTemplate template = new RestTemplate(requestFactory);
template.setInterceptors(interceptors);
template.setErrorHandler(customErrorHandler);
template.setMessageConverters(converters);
template.setUriTemplateHandler(uriTemplateHandler);
~~~

Do not assume each setting copies line-for-line 1:1 into `RestClient` without verification. The **request factory** governs deadlines/connection pooling; the **error handler** governs exception mapping; **message converters** govern JSON; the **URI template handler** governs the request target. If legacy code uses Spring Boot's **`RestTemplateBuilder`** with additional customizers, locate where those customizers are configured.

### 2.3. Lock Down a Baseline Before Changing Code

A useful per-operation baseline:

~~~text
operation = inventory.getBySku
method = GET
path = /v1/inventory/{sku}
query = includeReserved=false
Accept = application/json
authentication = bearer token from scoped provider
success = 200 with InventoryDto JSON
404 = NOT_FOUND (typed)
429 = RATE_LIMITED (preserve Retry-After)
5xx = UPSTREAM_UNAVAILABLE
connect timeout = 1 s
read/response timeout = 3 s
overall logical deadline = 5 s
retry = GET only, bounded, budget-aware
HTTP version = from production transport
~~~

Values are illustrative. Parity tests do not blindly compare exact Java objects; they compare the **observable HTTP contract** and mappings at the application boundary.

### 2.4. Distinguish Existing Behavior from Desired Behavior

A legacy `RestTemplate` might have bugs: swallowing all 404/503s as null, forwarding `Authorization` over unsafe redirects, or blindly retrying POSTs. Migrating to `RestClient` should not freeze bugs purely for parity. Yet fixing security/semantics at the exact same time as migration makes blaming regressions harder.

Separate decisions:

1. **Behavior-preserving migration:** Keep approved contracts unchanged; parity tests protect them.
2. **Intentional behavior change:** Has its own spec, tests, rollout, and consumer coordination.
3. **Security-critical fix:** May roll out before or alongside migration, with impact, risk, and rollback explicitly documented.

Do not claim "100% parity" if you intentionally changed exception taxonomy or HTTP behavior without consumer alignment.

## 3. API Mapping Table from RestTemplate to RestClient

| Pre-Migration RestTemplate | Equivalent RestClient | Parity Notes |
| --- | --- | --- |
| **`getForObject(url, Foo.class, vars)`** | **`get().uri(url, vars).retrieve().body(Foo.class)`** | Empty body may return null; validate contract. |
| **`getForEntity(url, Foo.class, vars)`** | **`get().uri(...).retrieve().toEntity(Foo.class)`** | Preserves status and headers. |
| **`postForObject(url, dto, Foo.class)`** | **`post().uri(...).body(dto).retrieve().body(Foo.class)`** | Content-Type, encoding, and error status. |
| **`postForEntity(url, dto, Foo.class)`** | **`post().uri(...).body(dto).retrieve().toEntity(Foo.class)`** | 201 `Location`/`ETag` and null body. |
| **`postForLocation(...)`** | **`post().uri(...).body(dto).retrieve().toBodilessEntity().getHeaders().getLocation()`** | Verify 201/`Location` contract, not just null. |
| **`put(url, body, vars)`** | **`put().uri(...).body(body).retrieve().toBodilessEntity()`** | Allowed 200/204 statuses vary by contract. |
| **`patchForObject(...)`** | **`patch().uri(...).body(...).retrieve().body(Foo.class)`** | Underlying request factory must support PATCH. |
| **`delete(url, vars)`** | **`delete().uri(...).retrieve().toBodilessEntity()`** | 204 may mean success; explicit 404 policy. |
| **`headForHeaders(url, vars)`** | **`head().uri(...).retrieve().toBodilessEntity().getHeaders()`** | HEAD has no message content. |
| **`exchange(url, method, entity, Foo.class)`** | **`method(...).uri(...).headers(...).body(...).retrieve().toEntity(Foo.class)`** | Status handlers and response metadata must match. |
| **`exchange(..., ParameterizedTypeReference<T>)`** | **`retrieve().body(ParameterizedTypeReference<T>) / toEntity(...)`** | Preserve generic type. |
| **`execute(RequestCallback, ResponseExtractor)`** | **`exchange((request,response) -> ...)`** | Manual body/status/close/resource behavior. |
| **`setErrorHandler(...)`** | **`defaultStatusHandler(...)` or `onStatus(...)`** | Error mapping order, accepted statuses, body ownership. |
| **`setInterceptors(...)`** | **`RestClient.Builder.requestInterceptor(...)`** | Order, redaction, header forwarding. |
| **`setMessageConverters(...)`** | **`RestClient.Builder.messageConverters(...)`** | `ObjectMapper` and converters. |
| **`setUriTemplateHandler(...)`** | **`RestClient.Builder.uriBuilderFactory(...)`** | `baseUrl`/encoding/default vars precedence. |

This is an **operational reference table**, not an automated replacement script. `RestTemplate` callback APIs may wrap heavy custom logic; `RestClient`'s fluent chain differs between **`retrieve`** and **`exchange`** regarding status handling. Swapping signatures while ignoring the semantic contract will introduce regressions even if Java code compiles.

## 4. Complete Example: Inventory GET in a Synchronous Application

### 4.1. Contract Before Writing Code

Suppose the upstream exposes:

~~~http
GET /v1/inventory/SKU-7 HTTP/1.1
Host: inventory.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-7","availableUnits":42}
~~~

Rules:

- **200** must carry a JSON object with valid `sku` and `availableUnits`.
- **404** maps to `InventoryNotFound`, never turned into null arbitrarily.
- **401/403** are authentication/authorization failures.
- **429** preserves `Retry-After` and any retry policy.
- **5xx** is an upstream HTTP error; do not try to parse error bodies as `InventoryDto`.
- **200 empty body/JSON null/invalid schema** is a response contract failure.

### 4.2. DTO With Semantic Validation

~~~java
public record InventoryDto(String sku, Long availableUnits) {
    public void validate() {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "Inventory sku is required");
        }
        if (availableUnits == null || availableUnits < 0) {
            throw new IllegalArgumentException(
                    "Inventory availableUnits must be nonnegative");
        }
    }
}
~~~

Using `Long` instead of `long` prevents missing fields from silently turning into primitive zero under some JSON decoder configs. Never consider a parsed DTO valid until validation runs.

### 4.3. Pre-Migration RestTemplate Version

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.RequestEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

public final class LegacyInventoryGateway {
    private final RestTemplate template;
    private final String rootUrl;

    public LegacyInventoryGateway(
            RestTemplate template, String rootUrl) {
        this.template = template;
        this.rootUrl = rootUrl;
    }

    public InventoryDto get(String sku) {
        RequestEntity<Void> request = RequestEntity.get(
                    java.net.URI.create(rootUrl + "/v1/inventory/"
                            + sku))
                .accept(MediaType.APPLICATION_JSON)
                .build();

        ResponseEntity<InventoryDto> response =
                template.exchange(request, InventoryDto.class);
        InventoryDto inventory = response.getBody();
        if (inventory == null) {
            throw new IllegalStateException(
                    "Missing inventory response body");
        }
        inventory.validate();
        return inventory;
    }
}
~~~

**Important note:** This legacy code is **simplified for illustration**, yet concatenating `sku` directly into the URL is unsafe if `sku` contains special characters like slashes, question marks, ampersands, or percent signs. **Do not carry this anti-pattern into `RestClient`.** Before migration, the baseline must test the actual URI encoding of running code; when fixing URI building safely, document the intentional behavioral change. Never let the API gateway accept arbitrary URLs/hosts via `sku`.

### 4.4. Post-Migration RestClient Version

~~~java
import java.util.Objects;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class InventoryGateway {
    private final RestClient restClient;

    public InventoryGateway(RestClient restClient) {
        this.restClient = Objects.requireNonNull(restClient);
    }

    public InventoryDto get(String sku) {
        ResponseEntity<InventoryDto> response = restClient.get()
                .uri("/v1/inventory/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .toEntity(InventoryDto.class);

        if (response.getStatusCode().value() != 200) {
            throw new IllegalStateException(
                    "Unexpected inventory status "
                            + response.getStatusCode().value());
        }

        InventoryDto dto = response.getBody();
        if (dto == null) {
            throw new IllegalStateException(
                    "Missing inventory response body");
        }
        dto.validate();
        return dto;
    }
}
~~~

Here **`retrieve()`** uses default 4xx/5xx status handling; on 4xx/5xx it throws before returning `ResponseEntity`. The status check branch after `retrieve` catches **unexpected 2xx/3xx outside the contract**. To retain typed 404/429/503 mappings from legacy, configure status handlers as shown in Section 8.

### 4.5. Building One RestClient per Upstream

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .build();

InventoryGateway inventoryGateway =
        new InventoryGateway(inventoryClient);
~~~

A **singleton `RestClient`** fully configured before serving traffic is generally preferable to creating a new client on every request. Verify the underlying request factory provides expected connection reuse/pooling, especially under high concurrency and multiple upstreams.

### 4.6. When You Only Need the Body

~~~java
InventoryDto dto = inventoryClient.get()
        .uri("/v1/inventory/{sku}", "SKU-7")
        .retrieve()
        .body(InventoryDto.class);

if (dto == null) {
    throw new IllegalStateException(
            "200 without required JSON body");
}
dto.validate();
~~~

**`body(Foo.class)`** is concise yet hides success status/headers if the use case needs `ETag`, `Last-Modified`, `Location`, or rate-limit hints. Use **`toEntity`** when response metadata or status checks are needed. For endpoints where **204 no body** is valid success, never enforce a global rule that "null body is always an error."

## 5. URIs, Path Variables, and Query Parameters: Avoiding Wire Discrepancies

### 5.1. Migrating Path Variables Using URI Templates

Before:

~~~java
template.getForObject(
        "https://inventory.example.test/v1/inventory/{sku}",
        InventoryDto.class, sku);
~~~

After:

~~~java
restClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .body(InventoryDto.class);
~~~

When `RestClient` has a corresponding `baseUrl`, URI template expansion avoids string concatenation. **However, URI encoding cannot be judged by eye**: how path variables containing slashes/percent signs or pre-encoded values get encoded depends on `UriBuilderFactory`/encoding mode. Write tests with **spaces, slashes, percent signs, Unicode, question marks, and ampersands** per contract. Never double-encode already-encoded values.

### 5.2. Query Parameters With Special Characters

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

String searchTerm = "gỗ & kim loại";

List<ItemDto> items = inventoryClient.get()
        .uri(builder -> builder
                .path("/v1/items")
                .queryParam("search", searchTerm)
                .queryParam("page", 1)
                .build())
        .retrieve()
        .body(new ParameterizedTypeReference<List<ItemDto>>() {});
~~~

This example assumes `ItemDto` has a suitable converter and the endpoint returns an array. With a value containing spaces, an ampersand, and Unicode, the request target must encode into a **single query parameter**, not split into extra parameters. Assert the **raw path/query** received by the HTTP server; do not inspect a decoded URL string and make false assertions.

### 5.3. Watch `UriBuilderFactory` and `baseUrl` Precedence

A `RestTemplate` with a custom `UriTemplateHandler`/`DefaultUriBuilderFactory` may specify **`EncodingMode`**, default variables, and a different base URL. `RestClient` exposes **`baseUrl`**, **`defaultUriVariables`**, and **`uriBuilderFactory`** on its builder; if using a custom `UriBuilderFactory`, verify precedence in your exact Spring version.

Explicit configuration example:

~~~java
import org.springframework.web.util.DefaultUriBuilderFactory;
import org.springframework.web.client.RestClient;

DefaultUriBuilderFactory uriFactory =
        new DefaultUriBuilderFactory(
                "https://inventory.example.test");
uriFactory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

RestClient client = RestClient.builder()
        .uriBuilderFactory(uriFactory)
        .build();
~~~

**The goal is not picking one `EncodingMode` for all apps.** If the legacy client used a different encoding mode, changing it can affect path variables with slashes or raw percents. Baseline tests must determine which behavior matches the contract, and migration must align with the provider before changing it.

### 5.4. Never Let Callers Pass Arbitrary Absolute URIs

~~~java
// Never do this if input is an untrusted URL:
restClient.get()
        .uri(userSuppliedUrl)
        .retrieve()
        .body(String.class);
~~~

Caller-controlled absolute URIs can bypass the upstream allowlist, causing SSRF, hitting loopback/metadata endpoints, or leaking `Authorization`. When migrating:

- Pin scheme/host/port to known upstream configuration.
- Validate path/query inputs as data, never full URLs.
- If following redirects, inspect **each hop** and the credential forwarding policy.
- Never send bearer tokens or cookies to origins outside the allowlist.
- Test DNS rebinding, IPv4/IPv6/internal IPs, and redirects in an appropriate security suite.

### 5.5. Base URL and Slash Normalization

When `baseUrl` ends with a slash and the path starts with a slash, test the final request URI instead of trusting string concatenation. Ensure prefixes like **`/api/v1`** are neither dropped nor duplicated. For apps deployed behind a reverse proxy prefix, test the **outbound client** URI independently of ingress mapping.

### 5.6. Do Not Mix Query Encoding and JSON Encoding

URI encoding converts special characters into safe request-target representations. The JSON message converter controls escaping and charset of the request body. A URI bug can hit a **different resource** while JSON still parses cleanly. Parity tests must assert **URI and body separately**.

## 6. Headers, Content-Type, Accept, and Authentication

### 6.1. Distinguishing HTTP Headers

- **`Content-Type`:** media type of the outbound body; a bodyless GET normally needs no `Content-Type`.
- **`Accept`:** media type expected in response; commonly `application/json`.
- **`Authorization`:** credential for the outbound dependency; do not automatically forward the inbound caller's token.
- **`Idempotency-Key`:** when required by the provider for side-effecting POSTs; stable across retries.
- **`If-Match` / `If-None-Match`:** optimistic concurrency/cache validators.
- **`Traceparent` / correlation headers:** propagate bounded context, avoiding PII/high cardinality.

### 6.2. GET Headers Before and After

`RestTemplate`:

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(accessToken);

HttpEntity<Void> entity = new HttpEntity<>(headers);
ResponseEntity<InventoryDto> response =
        template.exchange(
                inventoryUri,
                HttpMethod.GET,
                entity,
                InventoryDto.class);
~~~

`RestClient`:

~~~java
InventoryDto dto = client.get()
        .uri(inventoryUri)
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers ->
                headers.setBearerAuth(accessToken))
        .retrieve()
        .body(InventoryDto.class);
~~~

In these snippets, `template`, `client`, `inventoryUri`, and `accessToken` are provided by fixtures/application code. Never hardcode real `accessToken` values or log `Authorization`. If tokens rotate/refresh over time, never freeze a token into the singleton builder at startup; use a **request-scoped token provider/interceptor** pinned to the proper origin.

### 6.3. Default Headers and Per-Request Overrides

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .build();
~~~

Test requests that specify an `Accept` differing from the default: the builder handles default and per-request headers, yet do not rely on assumptions about multi-value header ordering when custom interceptors are present. Inspect **`RecordedRequest`** on the socket and verify the provider contract.

### 6.4. Never Mix Authorization Across Global HTTP Client Config

Suppose an application calls both Inventory and Payment. Sharing a single `RestClient` with Inventory's default `Authorization` and accidentally calling Payment could leak credentials. Create **separate clients per upstream** or scoped interceptors checking scheme/host/port:

~~~java
RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestInterceptor((request, body, execution) -> {
            // Token provider and origin policy managed by the app.
            String token = inventoryTokenProvider.currentToken();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        })
        .build();
~~~

This is a fragment using an app-defined **`inventoryTokenProvider`**. Production must confirm the request URI belongs to the upstream allowlist before attaching the token and enforce a proper redirect policy; an interceptor alone is not a complete SSRF defense. Never refresh tokens and retry 401s infinitely.

### 6.5. Migrating Basic Auth and API Keys

If legacy code used `BasicAuthenticationInterceptor` or `headers.setBasicAuth`, `RestClient` can use a request interceptor or equivalent `headers` method. Preserve TLS, credential rotation, and redaction policies. If the provider expects an API key in a header, verify **the header name and value** and never move the key into a query parameter just to shorten code.

### 6.6. Never Log Secrets When Debugging Migration

To verify parity, log only:

~~~text
method = GET
pathTemplate = /v1/inventory/{sku}
status = 200
contentType = application/json
authorizationPresent = true
authScheme = Bearer
requestBodyBytes = 0
responseBodyBytes = 46
~~~

Never log bearer tokens, signed URLs, cookies, full customer payloads, or passwords. Use synthetic credentials in tests and assert secrets never appear in exceptions/logs.

## 7. POST, PUT, PATCH, DELETE, and Generic Response Types

### 7.1. JSON POST With ResponseEntity

`RestTemplate`:

~~~java
CreateOrderRequest payload =
        new CreateOrderRequest("SKU-7", 2);

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("Idempotency-Key", operationId);

HttpEntity<CreateOrderRequest> entity =
        new HttpEntity<>(payload, headers);

ResponseEntity<CreateOrderResponse> response =
        template.postForEntity(
                "https://orders.example.test/v1/orders",
                entity,
                CreateOrderResponse.class);
~~~

`RestClient`:

~~~java
ResponseEntity<CreateOrderResponse> response =
        ordersClient.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", operationId)
                .body(payload)
                .retrieve()
                .toEntity(CreateOrderResponse.class);
~~~

`CreateOrderRequest`, `CreateOrderResponse`, and `operationId` are example domain fixtures. Migration preserves JSON fields, HTTP method, `Content-Type`, `Accept`, stable idempotency key, success status 201, `Location`, and response DTO. Never generate a new idempotency key inside a retry interceptor when retrying a single logical order.

### 7.2. Handling 201 Created and Location

~~~java
ResponseEntity<CreateOrderResponse> response =
        ordersClient.post()
                .uri("/v1/orders")
                .body(payload)
                .retrieve()
                .toEntity(CreateOrderResponse.class);

if (response.getStatusCode().value() != 201) {
    throw new IllegalStateException(
            "Expected HTTP 201 from createOrder");
}
java.net.URI location =
        response.getHeaders().getLocation();
if (location == null) {
    throw new IllegalStateException(
            "Created order response has no Location");
}
~~~

If the provider contract does not require `Location`, do not add an arbitrary assertion. If using `Location` for a follow-up request, verify **scheme/host/port/tenant path**; an upstream-supplied `Location` header is not automatically trusted to receive credentials.

### 7.3. POST When Only Status/Headers Matter

~~~java
ResponseEntity<Void> accepted = ordersClient.post()
        .uri("/v1/jobs")
        .body(command)
        .retrieve()
        .toBodilessEntity();

if (accepted.getStatusCode().value() != 202) {
    throw new IllegalStateException(
            "Expected async job acceptance");
}
~~~

**202 Accepted** usually means the job was accepted, not finished; do not treat it as **final business success** if the API requires job status polling. For `RestTemplate.postForLocation`, ensure parity on allowed statuses and the `Location` header rather than switching to `toBodilessEntity` and skipping checks.

### 7.4. PUT With Full Replacement Contract

~~~java
ResponseEntity<Void> response = ordersClient.put()
        .uri("/v1/orders/{id}", orderId)
        .contentType(MediaType.APPLICATION_JSON)
        .header(HttpHeaders.IF_MATCH, expectedEtag)
        .body(replacement)
        .retrieve()
        .toBodilessEntity();

if (response.getStatusCode().value() != 204) {
    throw new IllegalStateException(
            "Unexpected PUT result status");
}
~~~

The PUT contract in this example expects 204 only; other providers may return 200 JSON or 201 on creation. Never blanket-accept all 2xx when the business needs a specific status guarantee. **`If-Match`** enforces optimistic concurrency; HTTP 412 is not a transient error, so retrying the same body/ETag endlessly is wrong.

### 7.5. PATCH and Request Factories

~~~java
OrderPatch patch = new OrderPatch("READY");

OrderDto updated = ordersClient.patch()
        .uri("/v1/orders/{id}", orderId)
        .contentType(MediaType.APPLICATION_JSON)
        .body(patch)
        .retrieve()
        .body(OrderDto.class);
~~~

`OrderPatch` and `OrderDto` are hypothetical DTOs. PATCH support is not uniform across all underlying `ClientHttpRequestFactory` implementations: some factories built on older JDK APIs have restrictions on PATCH. If legacy code used Apache HttpComponents for PATCH, **do not switch the request factory to `SimpleClientHttpRequestFactory`** assuming identical behavior. Test the actual recorded HTTP method and media type contract (`application/json`, `application/merge-patch+json`, or `application/json-patch+json` per provider).

### 7.6. DELETE 204 Needs No JSON Decoder

~~~java
ResponseEntity<Void> response = ordersClient.delete()
        .uri("/v1/orders/{id}", orderId)
        .retrieve()
        .toBodilessEntity();

if (response.getStatusCode().value() != 204) {
    throw new IllegalStateException(
            "Unexpected delete status");
}
~~~

DELETE **204 No Content** is valid success when allowed by the provider contract. Do not force a JSON converter onto a no-content response. For **404** when deleting a non-existent resource, choose a clear business policy—return `NOT_FOUND` or treat as idempotent delete success—rather than inferring from an empty response body.

### 7.7. GET Generic `List` via `ParameterizedTypeReference`

Legacy `RestTemplate`:

~~~java
ResponseEntity<List<OrderDto>> result =
        template.exchange(
                "https://orders.example.test/v1/orders",
                HttpMethod.GET,
                HttpEntity.EMPTY,
                new ParameterizedTypeReference<List<OrderDto>>() {});
~~~

Migrated `RestClient`:

~~~java
ResponseEntity<List<OrderDto>> result =
        ordersClient.get()
                .uri("/v1/orders")
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .toEntity(
                        new ParameterizedTypeReference<List<OrderDto>>() {});
~~~

If only taking the body:

~~~java
List<OrderDto> orders = ordersClient.get()
        .uri("/v1/orders")
        .retrieve()
        .body(new ParameterizedTypeReference<List<OrderDto>>() {});
~~~

Do not replace with `List.class` and cast to `List<OrderDto>`, as losing the generic type causes JSON converters to deserialize elements as `Map` instead of `OrderDto`. Test at least one payload with multiple elements and nested types.

### 7.8. Paginated APIs: Do Not Confuse `[]` With 200 Empty

An endpoint returning:

~~~json
{
  "items": [],
  "nextCursor": null,
  "total": 0
}
~~~

is a **valid empty list** per the page contract. However, HTTP 200 with zero bytes or literal JSON `null` is normally not valid success for this endpoint. `RestClient.body(PageDto.class)` may return `null` when there is no body; the application adapter must run **required-field and semantic validation** after decoding rather than treating `null` as an empty page.

### 7.9. HEAD/OPTIONS and Response Metadata

~~~java
ResponseEntity<Void> headResult =
        ordersClient.head()
                .uri("/v1/orders/{id}", orderId)
                .retrieve()
                .toBodilessEntity();

String etag = headResult.getHeaders().getETag();
~~~

HEAD semantics forbid message content even though `Content-Length` may indicate the representation size of the corresponding GET. Never attempt to parse JSON. For OPTIONS, use `method(HttpMethod.OPTIONS)` or an API supported by your `RestClient` version, checking `Allow`/headers when the contract requires it.

### 7.10. Do Not Migrate `execute` Callbacks by Dropping Response Metadata

`RestTemplate.execute` accepts `RequestCallback` and `ResponseExtractor`, commonly used to stream files, perform custom decoding, compute checksums, or read headers. Replacing it with `RestClient.body(byte[].class)` for a multi-GB file risks OOM. Use **`exchange`** with proper streaming/body ownership or a download-specific HTTP client; test max bytes, content encoding, checksums, cancellation, and resource release.

## 8. 4xx/5xx Errors, Status Handlers, and Error Bodies: The Most Sensitive Area

### 8.1. Default Behavior of `retrieve`

With standard `RestTemplate`, the default `ResponseErrorHandler` throws exceptions on 4xx/5xx when `exchange` processes responses. With `RestClient` **`retrieve()`**, default status handling likewise normally throws **`RestClientResponseException`** or subtypes for 4xx/5xx. However:

- A **custom `ResponseErrorHandler`** on `RestTemplate` may define semantics different from the default.
- **`RestClient.onStatus(...)`** per request and **`defaultStatusHandler(...)`** on the builder have precedence/configuration rules to verify.
- **`RestClient.exchange(...)`** does not run through `retrieve`'s status handling in the same way.
- Malformed 200 JSON is a decoder/contract failure, not HTTP 500.
- 404 with a problem body or empty body is still 404; the success DTO decoder must not run before the status check.

### 8.2. Document Taxonomy Before Writing Handlers

| Actual Response/Outcome | Application Failure | Retry Disposition |
| --- | --- | --- |
| 200 valid JSON | `SUCCESS` | No. |
| 200 zero bytes, contract requires JSON | `RESPONSE_INVALID` | No by default. |
| 200 JSON null/invalid schema | `RESPONSE_INVALID` | No by default. |
| 404 | `INVENTORY_NOT_FOUND` | No, unless special business policy. |
| 401 | `AUTHENTICATION_ERROR` | Bounded token refresh per contract. |
| 403 | `AUTHORIZATION_ERROR` | Do not blindly retry with same credentials. |
| 409/412 | `CONFLICT`/`PRECONDITION_FAILED` | Re-read/reconcile, no blind retry. |
| 422 | `PROVIDER_VALIDATION_REJECTED` | Do not retry identical input unchanged. |
| 429 + Retry-After | `RATE_LIMITED` | Replay-safe, budget-aware only. |
| 500/502/503/504 | `UPSTREAM_HTTP_FAILURE` | Bounded retry per idempotency/deadline. |
| No HTTP status, connect fail | `TRANSPORT_FAILURE` | May retry if replay-safe. |
| No HTTP status, timeout after POST send | `OPERATION_OUTCOME_UNKNOWN` | Reconcile/idempotency. |

**HTTP 504** is a status from a proxy/gateway; it differs from a local `SocketTimeoutException` when no HTTP response arrived. Preserving the actual HTTP status is part of parity. If a provider returns HTTP 503 with malformed error JSON, the primary failure remains `HTTP_ERROR(503)` while decode failure is only a secondary diagnostic.

### 8.3. Request-Level `onStatus`

~~~java
public final class InventoryNotFound extends RuntimeException {
    public InventoryNotFound(String message) {
        super(message);
    }
}

InventoryDto dto = client.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new InventoryNotFound(
                            "Inventory record not found");
                })
        .body(InventoryDto.class);
~~~

If `onStatus` handles 404 **without throwing**, execution proceeds down the body-processing path for that response, which may not suit Inventory GET. Throw an explicit typed exception/outcome when the contract requires it. A per-request handler is useful when 404 semantics differ across endpoints: Inventory GET 404 is `NOT_FOUND`, whereas an optional lookup GET may represent absence per business rules.

### 8.4. Default Status Handler on `RestClient.Builder`

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new InventoryNotFound(
                            "Inventory item missing");
                })
        .defaultStatusHandler(
                HttpStatusCode::isError,
                (request, response) -> {
                    int status =
                            response.getStatusCode().value();
                    throw new UpstreamHttpFailure(status);
                })
        .build();
~~~

In this example, `UpstreamHttpFailure` is an application exception to define (see Section 8.5). Default status handlers require clear ordering and scope; never install a global `404 -> success` handler if other endpoints treat 404 differently. **Request-specific `onStatus`** can override a request's handling; test resolution order on your project's Spring version.

### 8.5. Defining Exceptions With Safe Status and Metadata

~~~java
public final class UpstreamHttpFailure
        extends RuntimeException {
    private final int status;

    public UpstreamHttpFailure(int status) {
        super("Upstream HTTP failure: status=" + status);
        this.status = status;
    }

    public int status() {
        return status;
    }
}
~~~

The exception message must never contain raw bodies, bearer tokens, query secrets, or customer data. When you need `Retry-After`, trace/correlation headers, or provider error codes, capture them in a sanitized structured diagnostic type; **never drop the status** if the error body fails to parse.

### 8.6. `RestClient.exchange` for Manual Response Inspection

~~~java
import java.io.InputStream;
import org.springframework.http.MediaType;

InventoryDto dto = client.get()
        .uri("/v1/inventory/{sku}", sku)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            if (status != 200) {
                throw new UpstreamHttpFailure(status);
            }
            MediaType type =
                    response.getHeaders().getContentType();
            if (type == null
                    || !MediaType.APPLICATION_JSON
                            .isCompatibleWith(type)) {
                throw new IllegalStateException(
                        "Unexpected inventory media type");
            }
            try (InputStream body = response.getBody()) {
                byte[] bytes = body.readNBytes(32 * 1024 + 1);
                if (bytes.length == 0 || bytes.length > 32 * 1024) {
                    throw new IllegalStateException(
                            "Invalid inventory body size");
                }
                InventoryDto result =
                        objectMapper.readValue(bytes, InventoryDto.class);
                if (result == null) {
                    throw new IllegalStateException("JSON null");
                }
                result.validate();
                return result;
            }
        });
~~~

`objectMapper` is a Jackson instance configured consistently with Spring converters in the app. This snippet lives in a method declaring/handling `IOException` or appropriate error handling; `RestClient`'s exchange callback permits IO exceptions per the API. **`readNBytes`** does not guarantee an overall body-read deadline for slow streams despite bounding bytes. Production needs deadlines/cancellation and bounded error bodies; this illustrative code highlights checking status before decoding.

**Crucial distinction:** When using **`exchange()`**, status handlers configured for `retrieve`/default handlers **do not apply through the same pipeline**, because the callback owns the response. Simply replacing legacy `RestTemplate.exchange` with `RestClient.exchange` while forgetting **`if (status != 200)`** can cause 404/503 bodies to be parsed into the wrong DTO or throw a Jackson error that hides the HTTP status.

### 8.7. Should You Choose `retrieve` or `exchange`?

| Goal | Choice |
| --- | --- |
| Fetch typed body with default/custom error mapping | **`retrieve().body(Foo.class)`** |
| Fetch status/headers/body as `ResponseEntity` | **`retrieve().toEntity(Foo.class)`** |
| Success endpoint with no body | **`retrieve().toBodilessEntity()`** |
| Request-specific HTTP error mapping | **`retrieve().onStatus(...)`** |
| Manual status/stream/decode per response contract | **`exchange((request,response) -> ...)`** |
| Stream large file with bounded decode/checksum | **`exchange`** with clear resource ownership or specialized client |

### 8.8. Legacy Custom `ResponseErrorHandler`

If the old `RestTemplate` has a custom `ResponseErrorHandler`, check whether your Spring version supports passing it to `RestClient.Builder` via `defaultStatusHandler(ResponseErrorHandler)` or requires rewriting with a `Predicate` and callback. Passing it can serve as a **transitional step**, yet **does not guarantee identical exception classes/causes/status/body behavior**. In particular, legacy handlers may read the error body once; if a wrapper/interceptor also reads the `InputStream`, a buffering factory/strategy or bounded consumption is required.

### 8.9. Do Not Map Every 404 to `Optional.empty`

An Order GET 404 may represent business absence; a POST 404 may indicate a wrong route/provider contract; a proxy 404 may mean a misconfigured URL. Contracts must be defined **per operation**, never with a one-size-fits-all status handler. If a consumer API expects `Optional`:

~~~java
try {
    return Optional.of(gateway.get(sku));
} catch (InventoryNotFound ex) {
    return Optional.empty();
}
~~~

This mapping belongs at the application boundary, not by telling `RestClient` to return null on HTTP 404. Never catch 401/429/503 broadly and return `Optional.empty`.

## 9. `ClientHttpRequestFactory`, Connection Pool, and Timeouts

### 9.1. The HTTP Client Abstraction Does Not Determine the Whole Transport

`RestTemplate` and `RestClient` typically execute via a Spring **`ClientHttpRequestFactory`**. That factory may wrap JDK `HttpURLConnection`, JDK `HttpClient`, Apache HttpComponents 5, or another implementation. Consequently, after migration, a request with identical HTTP method/JSON can still differ in:

- DNS resolution and proxy selection.
- TLS handshakes, trust stores, hostname verification, and mTLS.
- Keep-alive, connection pooling, and idle eviction.
- HTTP/1.1 vs. HTTP/2 negotiation.
- Connection lease/acquire timeouts.
- Connect timeout, response/read idle timeout, and request body upload semantics.
- Redirects, cookies, compression, and transparent retries.
- Resource cleanup when bodies go unconsumed or cancellation occurs.

Do not compare a `RestTemplate` backed by Apache pooling against a `RestClient` using default `SimpleClientHttpRequestFactory` and blame `RestClient` for higher p99. That is an **HTTP transport** change, not the fluent API.

### 9.2. Switching Transport Intentionally

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000); // milliseconds
factory.setReadTimeout(2500);    // milliseconds

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(factory)
        .build();
~~~

**This is an API example only**, not a recommendation to use `SimpleClientHttpRequestFactory` in high-concurrency production. With pooled Apache HttpClient 5, use a configured, lifecycle-managed `HttpComponentsClientHttpRequestFactory`; never create a new pool per request.

### 9.3. Three Commonly Confused Limits

| Limit | What It Guards | What It Misses |
| --- | --- | --- |
| **Pool acquire timeout** | Waiting for a pooled connection/stream slot. | Does not bound provider response time. |
| **Connect timeout** | Establishing a new TCP connection. | Does not bound body reads or queue waits. |
| **Read/response timeout** | Waiting on response/network read per factory. | Does not necessarily bound total operation from ingress. |

An overall deadline from request intake must cover **executor queue, pool acquire, connect, headers, body, decode, and retries**. Factory-level read timeouts usually do not guarantee an absolute total request deadline. If a response dribbles 1 byte every 400ms, a 500ms read idle timeout never triggers while total duration breaches SLA many times over.

### 9.4. Apache HttpClient 5: Preserve Both Pool and Policies

In an application with a pooled Apache client:

~~~text
Apache PoolingHttpClientConnectionManager
  -> max total connections
  -> max per route
  -> connection lease / response timeout
  -> TLS / proxy / keep-alive / eviction
  -> CloseableHttpClient
  -> HttpComponentsClientHttpRequestFactory
  -> RestClient.Builder.requestFactory(...)
~~~

During migration, prefer **reusing the managed configuration** over creating a new Apache client with defaults. If clients share a pool, know who owns lifecycle and never close the pool mid-request. If changing routes/base URLs, verify max-per-route remains valid; if changing HTTP versions, test the negotiated protocol and active stream counts.

### 9.5. Know the Actual Default Request Factory

`RestClient` can auto-select a factory based on classpath/framework version when none is explicitly set. Spring Boot also applies customizers/configuration to injected builders; calling **`RestClient.create()`** directly in a service can bypass application customizations.

To keep production migrations reproducible, **explicitly document the factory class, client library version, pool config, proxy/TLS options, and redirect behavior**. When semantics must be preserved, wire `requestFactory` explicitly and write integration tests over real HTTP sockets.

### 9.6. PATCH Must Be Tested on the Wire

A given request factory may not support `PATCH`. If legacy `RestTemplate` used HttpComponents for `PATCH` while the new `RestClient` picks `SimpleClientHttpRequestFactory`, calls can fail **before even leaving the client**. Parity tests must send `PATCH` to a test server and assert **`RecordedRequest.method == PATCH`**, not merely mock service methods in Java.

### 9.7. Distinguish Status 504 from Client Timeout

~~~text
Server/proxy returns HTTP 504:
  status = 504, response was received.

Client hits read timeout before headers:
  status = null, transport exception.

Client receives HTTP 200 headers, body read timeout:
  actual status = 200, bodyCompleted = false.
~~~

If a custom wrapper collapses all of these into a generic `Timeout` exception, migration loses operational insight. Preserve a structured outcome: stage, `actualHttpStatus`, cause, elapsed time, retry disposition, and business certainty.

### 9.8. Body Consumption and Connection Reuse

With `RestClient.retrieve().body(Foo.class)`, Spring manages response body lifecycle per the client API. However, when using **`exchange`** to read an `InputStream` manually, understand callback/resource ownership. If code throws after headers without reading/closing the body properly, connections may be held or become non-reusable. Run a test burst of 50 errors followed by 10 successful requests to detect pool starvation/leaks.

### 9.9. Never Relax TLS or Proxies Just to Migrate Faster

Do not use `TrustAllCertificates` or disable hostname verification in the new `RestClient` to "fix" handshake errors. If legacy had a custom `SSLContext`/truststore, replicate **the exact trust boundary** and test certificate rotation/expiry/mTLS. For proxies, verify `CONNECT` tunneling, `Proxy-Authorization`, and that headers/cookies are neither logged nor forwarded wrongly.

### 9.10. Performance Parity Is a Separate Measurement

Only after functional parity, evaluate:

- Successful requests per second.
- End-to-end p50/p95/p99.
- Active/pending connections and pool acquire latency.
- CPU, heap, GC, and thread pool occupancy.
- TLS connection churn and DNS failures.
- Rate-limited/5xx/timeout ratios.

If one variant lacks identical authentication, body limits, JSON validation, or retries, throughput numbers cannot be attributed to `RestClient`.

## 10. `HttpMessageConverter`s and Jackson: JSON Parity

### 10.1. Identical DTOs Do Not Prove Identical Wire JSON

An application may have a custom Jackson `ObjectMapper` configured with:

- Java time modules for `Instant`, `OffsetDateTime`.
- Date/time formats and timezones.
- Enum casing/unknown enum handling.
- `snake_case`/`camelCase` naming strategies.
- Null serialization/deserialization rules.
- Unknown fields, missing constructor parameters.
- Number coercion, `BigDecimal`, and `long`/`BigInteger` handling.
- Custom serializers/deserializers.
- Generic wrappers, polymorphic types, and max JSON nesting.

If `RestTemplate` uses the Boot-configured `ObjectMapper` while the new `RestClient` accidentally picks a different default converter, wire JSON can change even though the DTO class did not.

### 10.2. Reusable Mapper Configuration

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.web.client.RestClient;

ObjectMapper mapper = configuredApplicationObjectMapper;
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .messageConverters(converters -> {
            converters.removeIf(c ->
                    c instanceof MappingJackson2HttpMessageConverter);
            converters.add(
                    new MappingJackson2HttpMessageConverter(mapper));
        })
        .build();
~~~

`configuredApplicationObjectMapper` is injected and fully configured before the client uses it; avoid mutating a shared mapper during concurrent requests. This example illustrates one converter: a project may need to preserve **converter order**, vendor JSON media types, XML/form/`byte[]`/`String` converters, and Jackson config per Spring version. When using Spring Boot, prefer Boot-provided builders/configurations and confirm via tests rather than discarding auto-configuration by calling `RestClient.builder()` manually.

### 10.3. Copying Converters Does Not Mean Identical Lifecycle

Some converters hold state or shared resources; grabbing the `List` from legacy `RestTemplate` and attaching it to `RestClient` can share converter instances. Do this only if converters are configured upfront and **treated as immutable** at runtime. Never mutate a shared list/`ObjectMapper` while both `RestTemplate` and `RestClient` serve traffic, and never reset global converters inside a feature-flag path.

### 10.4. Testing JSON Dates/Times and Enums

Sample payload contract:

~~~json
{
  "id": "ord-11",
  "createdAt": "2026-10-15T09:30:00Z",
  "status": "READY",
  "totalCents": 129900
}
~~~

Test:

- Serialize request DTOs from both adapters and compare **JSON semantic content**, not `toString()`.
- Deserialize responses with offsets/timezones, unknown fields, and null/missing fields.
- For APIs requiring field order/signature-specific canonicalization, test **raw serialized bytes**, not just JSON structural equivalence.
- Verify unknown enum policies and `BigDecimal` precision when providers add fields.
- Verify **`Content-Type: application/json`** or vendor media types match the contract.

### 10.5. Empty Bodies Do Not Automatically Mean Resource Absence

~~~text
GET Order -> 200 + zero bytes: likely invalid response.
GET Orders -> 200 + []: valid empty collection.
DELETE Order -> 204 + zero bytes: valid if contract says so.
GET Order -> 404 + problem body: HTTP error, not decode success DTO.
~~~

`RestClient.body(Foo.class)` can return null when a body has no content; never default that to `Optional.empty` across all endpoints. Enforce validation at the adapter boundary.

### 10.6. Error JSON Must Be Decoded Separately from Success JSON

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"invalid-order","status":422,"detail":"Quantity invalid"}
~~~

Never parse an error body into `OrderDto`. A custom error handler may read a bounded body and parse Problem Details if permitted by contract, yet actual HTTP status takes precedence. If the error body is malformed, keep **`HTTP_ERROR(422)`** with diagnostic **`errorBodyDecodeFailed=true`** instead of replacing the status with a Jackson exception.

### 10.7. Memory Limits and Untrusted Data

Never migrate a large download from `RestTemplate.execute` streaming to an unbounded `RestClient.body(byte[].class)`. Enforce max response bytes, decompression bounds, JSON nesting, and charsets; large bodies should stream through a bounded reader. Migration must keep security/capacity guardrails rather than trading them for "fewer lines of code."

### 10.8. `Content-Length` Header Is Insufficient to Predict Body Size

Responses may be chunked, compressed, or have mismatched body lengths; enforce checks on actual bytes after decoding/decompression per policy. Never preallocate unbounded `byte[]` from an untrusted upstream `Content-Length`.

### 10.9. `HttpMessageConverter`s Differ from Fluent APIs

`RestClient` uses Spring `HttpMessageConverter`s to convert request/response bodies across APIs; that does not mean it uses reactive `HttpMessageReader`s like `WebClient`. Synchronous migration should inspect **`List<HttpMessageConverter<?>>`**, rather than trying to reuse WebFlux `ExchangeStrategies` while neglecting the existing request factory.

## 11. Interceptors, Client Initializers, and Observability

### 11.1. Inventory Interceptors Before Migration

A `RestTemplate` might configure:

~~~java
template.setInterceptors(List.of(
        correlationIdInterceptor,
        scopedAuthInterceptor,
        metricsInterceptor));
~~~

Migrated to `RestClient`:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestInterceptors(list -> {
            list.add(correlationIdInterceptor);
            list.add(scopedAuthInterceptor);
            list.add(metricsInterceptor);
        })
        .build();
~~~

This example uses application-supplied **`ClientHttpRequestInterceptor`** instances. Interceptor ordering affects headers, tracing, body logging, retries, and duration measurement. Never shift ordering accidentally; use socket tests to assert `Authorization`, `traceparent`, and HTTP attempt counts. Certain Spring versions also provide `builder.requestInterceptor(...)` to add interceptors one by one.

### 11.2. Writing a Safe Interceptor

~~~java
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;
import java.io.IOException;

ClientHttpRequestInterceptor outboundTrace = (
        request, body, execution) -> {
    String correlationId =
            correlationIds.currentOrCreate();
    request.getHeaders().set(
            "X-Correlation-Id", correlationId);

    long started = System.nanoTime();
    try {
        ClientHttpResponse response =
                execution.execute(request, body);
        long durationNanos = System.nanoTime() - started;
        metrics.recordHttpStatus(
                response.getStatusCode().value(),
                durationNanos);
        return response;
    } catch (IOException ex) {
        metrics.recordTransportFailure(
                System.nanoTime() - started);
        throw ex;
    }
};
~~~

`correlationIds` and `metrics` are hypothetical application services. Never place **raw URIs, bearer tokens, access keys, or full request bodies** into metric labels or logs. If `execution.execute` throws an unchecked exception, this code does not record a metric; in production, use `finally` or the Observation API to cover all successes and errors under proper taxonomy.

### 11.3. Interceptors and Retry Attempt Counts

If the legacy HTTP client wrapped `execution.execute` inside a retry interceptor while the new `RestClient` places `RetryTemplate` outside the adapter, **metrics/attempt span ordering changes**:

~~~text
Original:
  metric interceptor -> retry interceptor -> HTTP attempts

Migrated:
  RetryTemplate -> metric interceptor -> HTTP attempts
~~~

In the first setup, the metric measures **one logical call spanning retries**; in the second, it measures **each HTTP attempt**. Keep two separate metrics: logical operation duration and network attempt duration/attempt count. Never claim "throughput increased" when only retry attempts rose.

### 11.4. Preserving Trace/Correlation Context Propagation

In synchronous apps, `MDC`/`ThreadLocal`/Observation context usually stays bound to the processing thread. When calling `RestClient` on the same thread, context often carries over as before. However, if you simultaneously switch executors, adopt virtual threads, or wrap in `CompletableFuture`, **context propagation can break**. That is a separate architectural change requiring dedicated tests.

When using W3C Trace Context, ensure `traceparent`/`tracestate` are generated or propagated by configured instrumentation. Never blindly copy all inbound headers to outbound partners; forward only allowlisted headers.

### 11.5. Micrometer Observation and Spring Boot Customizers

Spring integrates with **`ObservationRegistry`** and HTTP client observations via `RestTemplateBuilder`, `RestClient.Builder`, or Boot auto-configuration. Avoid creating `RestClient` manually with `RestClient.create()` if doing so drops active observation configuration. During migration:

1. Locate where `RestTemplate` metrics/traces were previously produced.
2. Verify the `RestClient` builder receives the same `ObservationRegistry` and interceptors.
3. Check operation names/URL templates to avoid high-cardinality labels.
4. Test differentiation of HTTP 503, local timeouts, and JSON decoder failures.
5. Verify trace IDs correlate across gateways and providers.

### 11.6. Do Not Log Full Responses to "Verify Parity"

To compare JSON responses in a sandbox, use synthetic payloads. In production tests, compare **hashes of non-sensitive data** or field-level redacted outcomes; never dual-log full auth tokens or customer payloads. Avoid reading the response `InputStream` inside an interceptor without proper buffering/ownership: an interceptor draining the response body leaves zero bytes for downstream decoders.

### 11.7. `ClientHttpRequestInitializer` Differs from Interceptors

`RestTemplate` supports request initializers; `RestClient.Builder` also provides request initialization per version. Initializers normally configure request state before execution, while interceptors wrap execution and can inspect responses. Preserve each extension point's responsibility during migration; do not move response-inspecting logic into an initializer just because the API looks different.

### 11.8. Observing Exception Root Causes After Migration

`RestTemplate` and `RestClient` may wrap `IOException`/TLS/connect failures in different Spring exception classes depending on code path. The application adapter should map by **root cause and stage**, not exact exception message strings. A received HTTP 504 is **`HTTP_ERROR(504)`**; a read timeout before headers has **`status=null`**. Boundary parity matters more than matching internal library subclasses.

## 12. Retries, Timeouts, Cancellation, and Idempotency While Still Synchronous

### 12.1. A Fluent API Does Not Change HTTP Delivery Guarantees

If a POST is sent to a provider and the client loses the response, the provider may have committed. Neither `RestTemplate` nor `RestClient` can deduce "the POST definitely failed" from a `SocketTimeoutException`. Read-only GETs can be replayed more safely, though GETs still consume rate quotas and worsen load during retry storms.

Therefore migration must preserve:

- **Retry eligibility** per method/operation.
- **Idempotency keys** for side-effecting POSTs where supported by the provider.
- **Backoff/jitter** honoring `Retry-After` and quotas.
- **Max attempts** and an overall deadline.
- **Cancellation propagation** when callers abort requests.
- **Reconciliation** for `UNKNOWN` business outcomes after send.

### 12.2. An Illustrative Policy

| Scenario | Baseline Handling |
| --- | --- |
| GET connect failed before headers | May retry bounded with backoff. |
| GET 503 with remaining budget | May retry per contract. |
| GET 429 + `Retry-After` 10s, 2s deadline left | Do not wait within current synchronous SLA. |
| POST timeout after sending body | `UNKNOWN`, query status; never blindly issue a new POST. |
| POST with provider-supported idempotency key | Replay same key per provider policy, bounded retries. |
| 401 due to expired access token | Bounded refresh, no infinite loops; protect credentials. |
| 403 insufficient scope | Do not retry with identical credentials. |
| 409/412 state/precondition conflict | Reconcile/update version, do not auto-replay identical payload. |
| 422 invalid domain input | Do not retry identical payload. |
| 200 malformed JSON | Contract failure, do not retry by default. |
| Caller canceled | Stop scheduling new attempts. |

### 12.3. Do Not Assume `RestClient` Includes Business Retry Policy

`RestClient` does not add application resilience policies like `RetryTemplate`/Resilience4j merely via its fluent API. However, the **underlying HTTP transport** may have certain retry/reconnect behaviors depending on implementation/version. Check that configuration when tests enforce exact HTTP attempt counts.

### 12.4. Deadline of a Logical Operation

~~~text
incoming request arrives
  -> wait for bulkhead
  -> attempt 1 (connect/headers/body)
  -> possibly safe retry/backoff
  -> attempt 2
  -> decode/validate
  -> return result
~~~

An overall deadline must be measured from **incoming logical operation start**, never granting a fresh full timeout on each `RestClient` call. Setting a 1s connect timeout and 3s read timeout does not limit the total operation to 4s due to queues, pooling, retries, and body semantics.

### 12.5. Synchronous Cancellation Is Not Guaranteed

If a Spring MVC handler is blocked inside `RestClient`, returning a timeout to the gateway caller **does not guarantee the thread is interrupted**. Wrapping blocking `RestClient` in a `CompletableFuture` also does not prove `Future.cancel` closed the socket. Side-effecting requests need idempotency/reconciliation; GETs need bounded operation deadlines, pool cleanup, and no detached tasks.

### 12.6. `RestClient` on Virtual Threads Remains a Synchronous Client

An application can run `RestClient` on Java virtual threads to free carrier platform threads during compatible I/O waits. However, that is a **separate execution model choice**, not an inherent property of `RestClient`. Even on virtual threads, bound concurrent HTTP requests, connection pool limits, CPU/heap, and provider quotas. Never bundle a platform→virtual-thread switch into an API migration PR, or p99 regressions become hard to diagnose.

### 12.7. Retries and Status Handlers Must Cooperate

If a custom status handler maps HTTP 429 into a generic `IllegalStateException` without status or `Retry-After`, `RetryTemplate` loses rate-limiter signals. If a handler maps 503 into an exception while ignoring idempotency, POSTs can be retried unsafely. Ideally the adapter emits a **structured failure** (status, source, `retryDisposition`, sanitized headers) so the resilience layer can decide.

### 12.8. Testing Cancellation and Response Body Cleanup

Against an HTTP test server:

1. Delay response headers or body past the operation deadline.
2. Cancel the caller task if supported by runtime and assert no business success is emitted.
3. Observe whether the original HTTP call cancels/closes at the transport level.
4. Verify a subsequent request completes normally with no pool exhaustion.
5. For committed POSTs, assert business outcome may be `UNKNOWN` and require reconciliation.

Never claim a server transaction rolled back just because the client stopped waiting for the response.

## 13. `RestClient.create(RestTemplate)`: A Transitional Starting Point

### 13.1. Preserving Existing Configuration

Spring Framework 6.1 introduced creating a `RestClient` from an existing `RestTemplate`. Example:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestTemplate;

RestTemplate existingTemplate =
        legacyInventoryRestTemplate;

RestClient migratedClient =
        RestClient.create(existingTemplate);
~~~

`legacyInventoryRestTemplate` is an application-configured instance. This API eases migration by reusing configuration. However, **never treat this constructor as proof of 100% identical behavior**: `RestClient` and `RestTemplate` have different status handling and response APIs, and the app may hold wrapper/retry/interceptor logic **outside** the `RestTemplate` instance. Verify with parity tests.

### 13.2. What Must Be Verified After `create(restTemplate)`

| Component | What to Verify After `create(restTemplate)` |
| --- | --- |
| **Request factory** | Same transport/pool/timeout/proxy/TLS and ownership. |
| **Message converters** | Same mapper, converter ordering, media types. |
| **Interceptors** | Same list/order, request IDs, `Authorization`, and retries. |
| **Request initializers** | Same headers/request properties. |
| **URI template handler/factory** | Same `baseUrl`, default variables, encoding mode. |
| **Error handler** | Properly converted/applied on `retrieve`, plus exception parity. |
| **Observation/tracing** | Registry/customizers continue to apply. |
| **External decorators** | `RetryTemplate`/Resilience4j/transaction wrappers living outside `RestTemplate`. |

Do not inspect Java fields via reflection and declare parity; what matters are the **HTTP bytes/headers/statuses and application outcomes** observed against the contract. If a specific Spring version differs in what gets copied, configure `RestClient.Builder` explicitly and test.

### 13.3. Avoid Mutating `RestTemplate` After Creating `RestClient`

If `RestClient` is initialized from `RestTemplate` at startup while legacy code later calls `setInterceptors`/`setMessageConverters` on the same `RestTemplate`, do not assume both clients see changes identically. Some settings may be copied while some objects are shared. Practical rule:

- Finalize `RestTemplate` configuration before creating `RestClient`.
- Never mutate shared converter/mapper/interceptor lists while serving traffic.
- Manage shared underlying Apache client/pool lifecycles explicitly.
- When changing config, build **a new client instance**, test it, and swap safely.

### 13.4. Boot-Managed `RestClient.Builder` Is Another Option

Spring Boot applications can inject a `RestClient.Builder` pre-configured with customizers, observations, codecs, and HTTP transport per Boot version. If using a heavily customized `RestTemplateBuilder`, evaluate:

1. Using **`RestClient.create(existingTemplate)`** as a tested transitional step.
2. Or building a **`RestClient` bean** from the container-supplied `RestClient.Builder`, explicitly copying key knobs.
3. Retaining the application-managed Spring HTTP request factory/Apache pool.
4. Comparing metrics, tracing, wire contracts, and errors across both paths.

Never mix `RestClient.create(...)` with Boot's `RestClient.Builder` without a plan and assume both receive identical auto-customizations—especially for **proxy, TLS, load balancing, interceptors, and observations**.

### 13.5. Migrate by Dependency Rather Than Scattered Method Calls

A controllable path:

~~~mermaid
flowchart LR
    A["Legacy RestTemplate bean"] --> B["Existing Inventory adapter"]
    A --> C["RestClient created from template"]
    C --> D["New Inventory adapter"]
    B --> E["InventoryPort interface"]
    D --> E
    E --> F["Service layer"]
~~~

The service layer knows only **`InventoryPort`**, unaware of `RestTemplate`/`RestClient`. A feature flag selects the old or new adapter at dependency injection or routing. This shrinks blast radius and makes rollback faster than changing all service calls at once.

### 13.6. When Can the Original `RestTemplate` Be Retired?

Once parity tests and production canary meet criteria, remove the `RestTemplate` adapter for that dependency. Never delete a `RestTemplate` bean still used by other clients. Audit references and lifecycle before removing shared interceptors/pool configuration; one bean may serve multiple adapters.

### 13.7. Never Use Dual Traffic for Side-Effecting Operations

In shadow testing, calling the same **read-only GET** through two HTTP clients may be acceptable in test environments or under allowed quotas. Calling **POST charge** twice—once via `RestTemplate`, once via `RestClient`—can create **duplicate transactions** even if you only wanted to "compare responses." For side-effecting operations, compare in synthetic sandboxes/mocks or **route each operation through exactly one implementation**; never issue parallel real traffic unless the provider enforces clear protocol idempotency.

## 14. Adapter Design: Swap Implementations While Keeping the Domain Contract

### 14.1. Place an Interface at the Application Boundary

~~~java
public interface InventoryPort {
    InventoryDto getBySku(String sku);
}
~~~

Services should not import `RestTemplate`, `RestClient`, `HttpClientErrorException`, or `RequestEntity`. HTTP-specific details belong in the adapter. During migration, both implementations honor the same DTO/semantic contract:

~~~java
public final class TemplateInventoryAdapter
        implements InventoryPort {
    private final RestTemplate template;
    private final String endpoint;

    public TemplateInventoryAdapter(
            RestTemplate template, String endpoint) {
        this.template = template;
        this.endpoint = endpoint;
    }

    @Override
    public InventoryDto getBySku(String sku) {
        InventoryDto dto = template.getForObject(
                endpoint + "/v1/inventory/{sku}",
                InventoryDto.class, sku);
        if (dto == null) {
            throw new IllegalStateException(
                    "Empty inventory body");
        }
        dto.validate();
        return dto;
    }
}
~~~

With a fixed endpoint and URI template variables, this legacy adapter is clear. If the template has a custom 404 handler, unify the app-level taxonomy. Never put a **blanket `catch (Exception)`** in the adapter, as it collapses 401/503/timeouts into a business `NotFound`.

### 14.2. `RestClient` Adapter Behind the Same Interface

~~~java
public final class ClientInventoryAdapter
        implements InventoryPort {
    private final RestClient client;

    public ClientInventoryAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public InventoryDto getBySku(String sku) {
        InventoryDto dto = client.get()
                .uri("/v1/inventory/{sku}", sku)
                .retrieve()
                .body(InventoryDto.class);
        if (dto == null) {
            throw new IllegalStateException(
                    "Empty inventory body");
        }
        dto.validate();
        return dto;
    }
}
~~~

**Interface parity does not automatically yield HTTP error parity**: both adapters need a shared/consistent mapper for 404/429/503, retry policies, and dependency-specific exceptions. In particular, the old adapter used an absolute URL while the new adapter uses `baseUrl`; test exact target host/path/encoded variables.

### 14.3. Centralize Typed Integration Failures

~~~java
public enum DependencyFailureKind {
    NOT_FOUND,
    UNAUTHORIZED,
    FORBIDDEN,
    CONFLICT,
    RATE_LIMITED,
    UPSTREAM_HTTP_ERROR,
    TRANSPORT_ERROR,
    RESPONSE_INVALID,
    DEADLINE_EXCEEDED,
    CANCELLED
}

public record DependencyFailure(
        String upstream,
        String operation,
        DependencyFailureKind kind,
        Integer actualHttpStatus,
        boolean retryAllowed,
        String safeMessage) {
}
~~~

This is an illustrative application model, not a Spring API. In production, `retryAllowed` must also depend on remaining deadline, method/idempotency, and attempt count—never just status alone. You can use a sealed result or typed exception instead of this record; the key is keeping the domain independent of `RestClientResponseException`.

### 14.4. Unify Error Mapping Without Hiding Facts

An upstream 503 should not map to `RuntimeException` in the `RestTemplate` adapter and `Optional.empty` in the `RestClient` adapter. Both must return the **same public dependency failure kind** and **`actualHttpStatus=503`**. Still preserve the underlying diagnostic cause in internal logs/traces to investigate request factory discrepancies. Exact stack traces need not match.

### 14.5. Never Let Services Mutate `RestClient` Arbitrarily

`RestClient` is built and configured via its builder before use. Never expose a mutable builder to business code at runtime; create one bean per upstream and inject it into the adapter. Settings like `Authorization`, proxy, timeouts, `baseUrl`, and interceptors belong to platform/integration configuration.

### 14.6. Migrate One Dependency First

Choose an **idempotent GET with high test coverage and a small failure blast radius** first. Then migrate side-effecting PUT/POSTs once idempotency and reconciliation tests are in place. Scope rollouts per provider/operation so regression sources are obvious. Never flip a single global flag for all clients at once.

### 14.7. Upgrade the API Without Disrupting Transactions

`RestClient` remains a synchronous outbound call; if a service holds an open database transaction across network calls, migration **does not** make holding DB locks across network waits any safer. Evaluate transaction boundaries, outbox/saga, retries, and idempotency separately. Never mix transaction management refactors into a `RestTemplate → RestClient` migration without tests.

## 15. JUnit 5 + `MockWebServer`: Testing Parity Over Real HTTP

**`MockWebServer`** starts a real loopback server and records request method, path, headers, and body. It verifies **observable behavior on the wire**, not just Java method invocations. Use JUnit Jupiter 5, `MockWebServer` 4.x, Spring Web, and Jackson on the test classpath.

### 15.1. Setting Up Both Clients Against One Test Server

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.RequestEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;

class InventoryMigrationParityTest {
    private MockWebServer server;
    private RestTemplate legacy;
    private RestClient modern;

    @BeforeEach
    void startServer() throws Exception {
        server = new MockWebServer();
        server.start();
        legacy = new RestTemplate();
        modern = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
    }

    @AfterEach
    void stopServer() throws Exception {
        server.shutdown();
    }

    private URI uri(String path) {
        return server.url(path).uri();
    }

    @Test
    void get200PreservesMethodPathAcceptAndDecodedDto()
            throws Exception {
        String body =
                "{\"sku\":\"SKU-7\",\"availableUnits\":42}";
        for (int i = 0; i < 2; i++) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader(
                            "Content-Type", "application/json")
                    .setBody(body));
        }

        ResponseEntity<InventoryDto> oldResponse =
                legacy.exchange(
                        RequestEntity.get(uri("/v1/inventory/SKU-7"))
                                .accept(MediaType.APPLICATION_JSON)
                                .build(),
                        InventoryDto.class);

        ResponseEntity<InventoryDto> newResponse =
                modern.get()
                        .uri("/v1/inventory/{sku}", "SKU-7")
                        .accept(MediaType.APPLICATION_JSON)
                        .retrieve()
                        .toEntity(InventoryDto.class);

        assertEquals(200, oldResponse.getStatusCode().value());
        assertEquals(200, newResponse.getStatusCode().value());
        assertEquals(oldResponse.getBody(), newResponse.getBody());
        assertNotNull(newResponse.getBody());
        newResponse.getBody().validate();

        RecordedRequest first =
                server.takeRequest(2, TimeUnit.SECONDS);
        RecordedRequest second =
                server.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(first);
        assertNotNull(second);
        assertEquals("GET", first.getMethod());
        assertEquals("GET", second.getMethod());
        assertEquals(first.getPath(), second.getPath());
        assertEquals("/v1/inventory/SKU-7", second.getPath());
        assertEquals("application/json",
                first.getHeader("Accept"));
        assertEquals(first.getHeader("Accept"),
                second.getHeader("Accept"));
        assertEquals(2, server.getRequestCount());
    }

    @Test
    void status503IsHttpErrorInBothClients()
            throws Exception {
        for (int i = 0; i < 2; i++) {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .setHeader(
                            "Content-Type",
                            "application/problem+json")
                    .setBody("{\"status\":503}"));
        }

        RestClientResponseException oldError = assertThrows(
                RestClientResponseException.class,
                () -> legacy.getForEntity(
                        uri("/v1/inventory/SKU-7"),
                        InventoryDto.class));

        RestClientResponseException newError = assertThrows(
                RestClientResponseException.class,
                () -> modern.get()
                        .uri("/v1/inventory/{sku}", "SKU-7")
                        .retrieve()
                        .toEntity(InventoryDto.class));

        assertEquals(503, oldError.getStatusCode().value());
        assertEquals(503, newError.getStatusCode().value());
        assertEquals(2, server.getRequestCount());
    }

    @Test
    void delete204IsValidNoContentInBothClients()
            throws Exception {
        server.enqueue(new MockResponse()
                .setResponseCode(204));
        server.enqueue(new MockResponse()
                .setResponseCode(204));

        ResponseEntity<Void> oldResponse = legacy.exchange(
                uri("/v1/orders/ord-7"),
                HttpMethod.DELETE,
                null,
                Void.class);
        ResponseEntity<Void> newResponse =
                modern.delete()
                        .uri("/v1/orders/{id}", "ord-7")
                        .retrieve()
                        .toBodilessEntity();

        assertEquals(204, oldResponse.getStatusCode().value());
        assertEquals(204, newResponse.getStatusCode().value());
        assertNull(oldResponse.getBody());
        assertNull(newResponse.getBody());
        assertEquals(2, server.getRequestCount());
    }
}
~~~

This test covers **three operations**, enqueuing two HTTP responses per operation and invoking both clients sequentially. It uses an ephemeral loopback port instead of hardcoding `localhost:8080`. It verifies **status, JSON DTO, HTTP method/path/`Accept` header**, and 204 no-content behavior. Do not use it as a p99 benchmark; this mock fixture and code path do not represent TLS, proxying, Apache pooling, or real network latency.

### 15.2. Why Assert Both the DTO and `RecordedRequest`?

An identical HTTP response can mask a bad request. If a mock server returns the same JSON for any URL, tests checking only the DTO pass even if `RestClient` sends the wrong path/query/header. **`RecordedRequest`** proves the real request; assert method/path, `Content-Type`, `Accept`, bearer presence/scoped origin, and semantic body content. Conversely, an accurate method/path with a misconfigured Jackson mapper decodes wrong DTOs; assert results and validation too.

### 15.3. Testing Malformed Success Bodies on Both Clients

Fixture:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"sku\":\"SKU-7\",\"availableUnits\":"));
~~~

Expected: the adapter **must not return a valid `InventoryDto`**, preserves actual status 200 in application diagnostics, and classifies **`RESPONSE_INVALID`**. Spring converter exception subclasses can vary across versions/paths; assert the post-mapper application taxonomy, not just an exception message.

### 15.4. Testing 200 Zero Bytes vs. JSON `null` Separately

~~~text
200 application/json + zero bytes  => missing body.
200 application/json + literal null => valid JSON value, wrong schema.
200 application/json + {}          => DTO missing required fields.
200 application/json + []          => wrong top-level type for Inventory.
~~~

Both `RestTemplate` and `RestClient` can return `null` on empty bodies; DTO validation must fail in both. Never coerce a failure into `availableUnits=0` via primitive defaults. For a list GET, `[]` may be valid success; test each endpoint's exact contract.

### 15.5. Testing POST Headers/Body With JSON Semantic Equality

~~~java
RecordedRequest request =
        server.takeRequest(2, TimeUnit.SECONDS);
assertNotNull(request);
assertEquals("POST", request.getMethod());
assertEquals("/v1/orders", request.getPath());
assertEquals("application/json",
        request.getHeader("Content-Type"));
assertEquals(operationId,
        request.getHeader("Idempotency-Key"));

String jsonBody = request.getBody().readUtf8();
assertEquals(
        objectMapper.readTree(expectedJson),
        objectMapper.readTree(jsonBody));
~~~

This snippet belongs to a **fixture with initialized `server`, `operationId`, `objectMapper`, and `expectedJson`**. Comparing JSON trees avoids brittle failures over insignificant field order/whitespace; however, if the provider requires a signed canonical payload, compare raw bytes and verify the signature. Never log raw payloads or credentials outside synthetic tests.

### 15.6. Testing RequestFactory `PATCH` Support

With `MockWebServer`:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(204));

modern.patch()
        .uri("/v1/orders/{id}", "ord-7")
        .contentType(MediaType.APPLICATION_JSON)
        .body(new OrderPatch("READY"))
        .retrieve()
        .toBodilessEntity();

RecordedRequest patchRequest =
        server.takeRequest(2, TimeUnit.SECONDS);
assertNotNull(patchRequest);
assertEquals("PATCH", patchRequest.getMethod());
~~~

If the underlying request factory does not support `PATCH`, the call fails **before the server receives anything**. This test must run against the production request factory, not just the JUnit default factory.

### 15.7. Connector Mismatches Are Not Caught by `MockRestServiceServer`

`MockRestServiceServer` stubs at the Spring `ClientHttpRequestFactory` layer for fast assertions, yet does not exercise **TCP, TLS, connection pooling, read timeouts, redirects, or HTTP/2** like a real provider. Combine layers:

- **`MockRestServiceServer`:** fluent API, URI templating, status handlers, converters, interceptor expectations.
- **`MockWebServer`/WireMock:** real HTTP sockets, recorded request bytes, slow headers/bodies, resets, connection reuse, and cancellation.
- **Provider sandbox/contract tests:** real auth, schema evolution, idempotency, rate limits, and proxy/TLS.

## 16. `MockRestServiceServer` and the Pre-Migration Regression Matrix

### 16.1. Binding a Test Server to `RestClient.Builder`

Spring Test supports binding `MockRestServiceServer` to `RestClient.Builder` to test request/response logic at the Spring HTTP client API layer.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class InventoryRestClientMockTest {
    @Test
    void getBuildsExpectedRequestAndDecodesJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo(
                    "https://inventory.example.test/v1/inventory/SKU-7"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-7\",\"availableUnits\":42}",
                        MediaType.APPLICATION_JSON));

        InventoryDto dto = client.get()
                .uri("/v1/inventory/{sku}", "SKU-7")
                .retrieve()
                .body(InventoryDto.class);

        assertNotNull(dto);
        dto.validate();
        assertEquals("SKU-7", dto.sku());
        assertEquals(Long.valueOf(42L), dto.availableUnits());
        server.verify();
    }
}
~~~

Binding APIs and helper overloads can vary across Spring Test versions; compile against your project's BOM. **Do not assume `MockRestServiceServer` tests transport-level pooling/TLS/timeouts.** It tests fluent requests, decoders, and status handling; use `MockWebServer` for socket behavior.

### 16.2. Avoid Letting Test Runners Mask Contract Failures

A test doing only:

~~~java
assertNotNull(client.get()
        .uri("/v1/inventory/SKU-7")
        .retrieve()
        .body(InventoryDto.class));
~~~

fails to verify method, path/query, `Accept`/`Authorization`, JSON schema, statuses, and retry attempts. Assert **both** request shape and response meaning. Avoid Java-layer mocks returning canned `InventoryDto` instances for every case; those mocks miss converter/URI/header regressions.

### 16.3. Per-Operation and Response Parity Matrix

Each row below is an **independent test case** or group sharing an oracle. "Equivalent" means **equivalent application-facing outcome and HTTP contract**, not necessarily identical internal exception classes.

| # | Scenario | Expected Post-Migration |
| --- | --- | --- |
| 1 | GET 200 valid Inventory JSON | DTO and field validation pass. |
| 2 | GET simple path variable | Same method/path. |
| 3 | Path variable with space/Unicode | Contract encoding preserved or intentionally updated. |
| 4 | Path variable with slash/percent | No double-encoding or silent resource shift. |
| 5 | Query param with ampersand and question mark | Not split into separate query params. |
| 6 | Default `baseUrl` with path prefix | Accurate host/scheme/port/path prefix. |
| 7 | Relative URI with varying slashes | Prefix neither lost nor duplicated. |
| 8 | Caller-supplied absolute URI | Blocked if outside allowlist/SSRF. |
| 9 | Same-origin redirect | Follows approved policy. |
| 10 | Cross-origin redirect | Does not forward bearer/cookies against policy. |
| 11 | GET `Accept: application/json` | Same `Accept` header. |
| 12 | Bodyless GET | No off-contract `Content-Type` emitted. |
| 13 | POST JSON | Same `Content-Type`/DTO semantic body. |
| 14 | POST 201 + `Location` | Same status/headers/result. |
| 15 | Asynchronous POST 202 | Job acceptance not mistaken for terminal success. |
| 16 | POST with idempotency key | Same key across safe retries. |
| 17 | PUT 204 no body | Valid per contract. |
| 18 | PUT/DELETE 412 precondition | Preserves conflict/precondition semantics. |
| 19 | PATCH merge patch | Correct `PATCH` method/content type/body. |
| 20 | DELETE 204 | Valid no-content success. |
| 21 | DELETE 404 | Per-operation policy, no global null. |
| 22 | HEAD 200 with `Content-Length > 0` | Does not attempt to decode body. |
| 23 | Conditional GET 304 | Follows cache/revalidation contract. |
| 24 | GET List JSON `[]` | Valid empty collection. |
| 25 | GET List zero-byte body | Rejected if contract requires JSON. |
| 26 | Generic `List<OrderDto>` | Runtime elements are `OrderDto`, not `Map`. |
| 27 | Nested generic `Page<T>` | Accurate generic mapping. |
| 28 | 200 JSON `null` | Rejected if contract requires object. |
| 29 | 200 JSON `{}` missing fields | DTO validation fails. |
| 30 | 200 malformed JSON | `RESPONSE_INVALID`, actual `status=200`. |
| 31 | 200 HTML login page | Media-type/decoder failure, not success. |
| 32 | Unexpected 200 `application/problem+json` | Success media contract enforced. |
| 33 | 404 valid problem body | `NOT_FOUND`/status 404. |
| 34 | 404 empty body | Still 404, not primary JSON decode error. |
| 35 | 401 `WWW-Authenticate` | Same auth refresh/failure bounds. |
| 36 | 403 insufficient scope | No infinite retries. |
| 37 | 409 conflict | Typed conflict outcome, no blind retry. |
| 38 | 422 malformed error JSON | Status 422 preserved, diagnostic body-parse failure. |
| 39 | 429 + `Retry-After` delta seconds | Parses hint and respects overall retry budget. |
| 40 | 429 + `Retry-After` HTTP date | Accurate parser/time budget. |
| 41 | 503 zero-byte body | `HTTP_ERROR(503)`, not `EmptyBody` success. |
| 42 | 503 HTML error body | Status preserved, body not leaked to logs. |
| 43 | 504 gateway response | Actual HTTP 504, distinct from local timeout. |
| 44 | Connect timeout | Status null, accurate transport classifier. |
| 45 | Pool acquire timeout | Accurate stage, never turned into provider read timeout. |
| 46 | Slow response headers | Appropriate deadline/transport behavior. |
| 47 | Slow trickle body | Overall deadline applies, not idle-only. |
| 48 | Connection reset mid-response body | Partial body never parsed as success DTO. |
| 49 | 200 body exceeding max bytes | Bounded failure, no OOM. |
| 50 | Large error body | Bounded logging/decoder, resources released. |
| 51 | Retry GET 503 then 200 | Same max attempts/backoff/quota. |
| 52 | POST timeout after send | `UNKNOWN` outcome/reconciliation, no blind replay. |
| 53 | Caller cancel | No detached attempts, cleanup runs. |
| 54 | Expired OAuth access token | Same token provider/refresh policy. |
| 55 | API key in header | Not moved to query string. |
| 56 | mTLS client identity | Same SSL context/certificate trust. |
| 57 | Authenticated HTTP proxy | Same proxy/credential scope. |
| 58 | `BigDecimal`/`Instant`/enum DTO | Same Jackson serialization/deserialization. |
| 59 | Unknown additive JSON field | Follows provider compatibility contract. |
| 60 | Tracing/MDC/Observation | Spans/status/failure labels present, no PII. |
| 61 | Changed header interceptor order | Neither `Authorization` nor `traceparent` lost. |
| 62 | Burst of 503s then 200 | Connection pool does not leak, healthy recovery. |
| 63 | HTTP/2 request stream/cancel | Negotiated protocol/cleanup tested if used. |
| 64 | 100 concurrent GETs | Error rate and pool bounds accurate, no shared mutable state. |

This matrix covers **wire request parity, response semantics, security, transport, and operations**. You do not need 64 tests in a single class; split suites by dependency/method/failure category. For timing-sensitive timeouts, use deterministic server delays/latches and bounded test guards rather than exact millisecond `Thread.sleep` calls.

### 16.4. Test Suite Organization Strategy

~~~text
InventoryAdapterContractTest
  -> GET 200, 404, malformed, 429, 503
UriAndHeaderParityTest
  -> path/query/Accept/auth/redirects
OrdersCommandContractTest
  -> POST/PUT/PATCH/DELETE, Location/ETag, idempotency
HttpTransportFaultTest
  -> connect/read/response timeouts, pool cleanup, TLS
JsonConverterCompatibilityTest
  -> date, enum, generic, null/missing/unknown fields
ObservabilityAndSecurityTest
  -> trace headers, redaction, metrics and retries
~~~

Each test should have one clear expected outcome, independent fixtures, and logs identifying whether old or new failed. Use **`MockRestServiceServer`** quickly for request DSL, **`MockWebServer`** for sockets, and **provider sandboxes** for real contracts.

### 16.5. When Exception Classes Differ Yet Business Semantics Match

`RestTemplate` may throw one `RestClientResponseException` subtype, while `RestClient` throws the same family or another wrapper per handler. If both adapters emit **`DependencyFailure(kind=RATE_LIMITED, actualHttpStatus=429)`**, that achieves desired boundary parity. Do not obscure raw HTTP statuses, `Retry-After`, body decode causes, or retries—those are critical diagnostics.

### 16.6. Avoid Brittle Raw Response Equality When Unnecessary

Servers may send differing `Date`, `Server`, `Transfer-Encoding`, or request IDs across calls. Parity tests need not demand byte-for-byte identical response headers if the contract cares only about `ETag`, `Content-Type`, `Location`, and status. Conversely, for content signing/HMAC, **raw bytes** and header canonicalization are part of the contract to verify.

## 17. Observability and Performance During Migration

### 17.1. Do Not Judge Migration Solely by a Green Build

A new `RestClient` can compile and pass happy-path tests yet still hit production issues:

- 401s rise due to a missing authorization interceptor.
- 429s rise due to losing the old rate limiter/backoff.
- 503s rise due to retry amplification.
- p99 rises due to altered connection pooling or read timeouts.
- DNS/TLS failures rise due to different proxy/truststore settings.
- Metrics/traces disappear because `RestTemplateBuilder`/`RestClient.Builder` customizers were bypassed.
- JSON decode failures rise due to missing `ObjectMapper` modules.
- Connection pool leaks after errors when using custom `exchange`/body handling.

Therefore, successful migration requires **HTTP contract parity and production telemetry acceptance**, not just method signature parity.

### 17.2. A Side-by-Side Comparison Dashboard

| Metric | Split By | Detects |
| --- | --- | --- |
| **Logical operations attempted/succeeded/failed** | `upstream`, `operation`, `clientVersion` | Functional success regressions. |
| **HTTP attempts/s** | `upstream`, `statusFamily`, `clientVersion` | Hidden retry increases. |
| **End-to-end p50/p95/p99** | `operation`, `clientVersion` | Latency regressions. |
| **Connect/pool acquire latency** | `upstream`, `requestFactory` | Connection pooling changes. |
| **HTTP 401/403 rate** | `upstream`, `authFlow` | Lost token/interceptor/refresh. |
| **HTTP 429/503 rate** | `upstream` | Quota pressure and retries. |
| **Response invalid / JSON parse error** | `operation`, `contentTypeCategory` | Converter/contract regressions. |
| **Body bytes/too-large failures** | `operation` | Changed buffering limits. |
| **Retry count per logical operation** | `upstream`, `method` | Duplicate attempts. |
| **Cancellations/timeouts** | `failureStage`, `clientVersion` | Changed operation budgets. |
| **Active/pending HTTP connections** | `factory`, `poolIdentifier` | Pool saturation/leaks. |
| **CPU/heap/GC allocation** | `deployment`/`clientVersion` | Performance overhead. |

Metric names are **design suggestions**, not guarantees Spring exports those exact names. Use Micrometer Observations, OpenTelemetry spans, and custom counters/timers appropriately. On a new adapter, `clientVersion` can be **`legacy`/`restclient`** (low cardinality); never use SKUs, raw URLs, request IDs, tenant IDs, or bearer tokens as metric labels.

### 17.3. Safe Structured Logging

~~~json
{
  "event": "outbound_http_completed",
  "upstream": "inventory",
  "operation": "getBySku",
  "clientVersion": "restclient",
  "httpMethod": "GET",
  "routeTemplate": "/v1/inventory/{sku}",
  "httpStatus": 200,
  "elapsedMs": 124,
  "attempt": 1,
  "resultKind": "SUCCESS",
  "traceId": "synthetic-trace-22"
}
~~~

Never output raw request/response bodies, API keys, `Cookie`/`Set-Cookie`, `Authorization`, or path variables containing PII. If an earlier logging interceptor wrote full URLs, migration is an opportunity to enforce log redaction; document this as an intentional security change rather than hiding it from parity review.

### 17.4. Tracing a Logical Operation Across Retries

~~~mermaid
flowchart TD
    A["inventory.getBySku logical operation"] --> B["bulkhead / rate limit"]
    B --> C["RestClient attempt 1"]
    C --> D["HTTP request factory / pool"]
    D --> E["Provider response"]
    E --> F{"Retry eligible?"}
    F -->|Yes| G["Backoff + attempt 2"]
    F -->|No| H["Map application outcome"]
    G --> H
~~~

If legacy `RestTemplate` instrumentation emitted one span per attempt while new `RestClient` instrumentation emits one span per logical operation, trace shape changes even with identical network traffic. Never infer fewer spans mean fewer requests; check request counts on `MockWebServer`/providers and **separate operation ID from attempt ID**.

### 17.5. Controlled Performance Comparison

A minimal valid benchmark must hold constant:

1. HTTP method, path, headers, and payload.
2. Request factory/HTTP version and connection pool when comparing API overhead.
3. Jackson converters and response validation.
4. Auth, TLS, redirects, retry policies, and rate limits.
5. Offered load, concurrency, CPU quotas, heap, and runtime.
6. Warmup, steady-state duration, sample count, and multiple independent runs.
7. Reporting successful throughput, p95/p99, errors, and resource utilization.

Do not expect `RestClient` to be **automatically faster** than `RestTemplate`: both can share the same `ClientHttpRequestFactory` and `HttpMessageConverter`s. Real deltas typically come from connection reuse, interceptors, buffering, error-body handling, or mismatched test workloads.

### 17.6. Useful Canary Alerts

- `RESTCLIENT_RESPONSE_INVALID` rate rising above baseline.
- `401/403/429/503` rising on the same route/upstream.
- `HTTP attempt count / logical operation` rising.
- Pool pending acquires or active leases rising without increased successful throughput.
- p99 exceeding thresholds over a sustained window.
- Timeouts rising in `READ`/`BODY`/`POOL` stages.
- `traceparent` or custom correlation headers missing at the provider.
- Provider reporting duplicate POSTs with the same logical business operation.

Thresholds must reflect SLOs/error budgets and actual statistics; never pick a flat global percentage across all APIs ignoring volume/sampling.

### 17.7. Separating Ingress vs. Outbound Execution

In a Spring MVC app, `RestClient` remains blocking. If you also switch server workers to virtual threads simultaneously, p99 and thread counts change due to the execution model. To isolate the migration's impact, **keep the current execution model during the initial measurement round**. Tune virtual threads/connection pools after `RestClient` parity is confirmed, or design a proper factorial benchmark matrix.

## 18. Phased Migration Roadmap, Canary, and Rollback

### 18.1. Phase 0 — Verify Readiness Criteria

- Project uses Spring Framework **6.1+** compatible with `RestClient` and your Spring/Boot support timeline.
- Dependency BOM/JDK build, client libraries, and test versions are clear.
- All `RestTemplate` beans and pool/client owners are mapped.
- An interface/adapter boundary exists for the first dependency.
- Parity contract tests and production baseline metrics exist.
- An owner is assigned to approve error mappings/intentional contract changes.

**Go/no-go:** If you do not yet know where legacy request factory/auth/timeouts come from, do not ship the new `RestClient` to production until inventoried.

### 18.2. Phase 1 — Build the Modern Adapter in Parallel in Code

~~~text
InventoryPort
  |-- TemplateInventoryAdapter  (currently active)
  |-- ClientInventoryAdapter    (behind feature flag)
~~~

Create `RestClient` via an explicitly configured builder or `RestClient.create(template)` to begin transitioning. The service layer still calls `InventoryPort`. Never emit two real HTTP requests for one business operation just to compare, especially for POST/PUT/PATCH.

### 18.3. Phase 2 — Achieve Parity in Test Environments

Run:

1. GET 200 and statuses/headers.
2. 404/429/503 and malformed error bodies.
3. JSON null/empty/unknown fields/dates/times/enums.
4. Path/query encoding, auth token scope, and redirect policies.
5. POST/PUT/PATCH/DELETE/HEAD per provider contract.
6. Timeouts, pool acquires, slow bodies, TCP resets.
7. Retry/idempotency/cancellation tests.
8. Resource cleanup, tracing/metrics/log redaction tests.

**Go/no-go:** Zero unexplained wire contract regressions; intentional changes must be reviewed/approved.

### 18.4. Phase 3 — Enable the Modern Client via Feature Flag

A routing decision at **dependency injection/configuration**:

~~~java
public InventoryPort chooseInventoryAdapter(
        boolean useRestClient,
        InventoryPort legacyAdapter,
        InventoryPort modernAdapter) {
    return useRestClient
            ? modernAdapter
            : legacyAdapter;
}
~~~

This illustrates routing logic, not a complete `@Bean` config; production needs thread-safe selection consistent within a logical operation and fast rollback. Never swap implementations **mid-retry-chain**, which breaks idempotency/metrics tracking.

### 18.5. Phase 4 — Conditional Canary

Example schedule:

~~~text
1% eligible read-only traffic
  -> observe errors/latency/connection pools
  -> 5% if acceptance criteria met
  -> 25%
  -> 50%
  -> 100% selected operations
~~~

This is **illustrative**, not mandatory thresholds. Canary selection should respect operation/upstream/tenant quotas rather than percentages alone. Error rates at 1% of low-volume traffic may lack enough samples for p99; decisions need sufficient duration, volume, and statistical confidence.

### 18.6. Is Shadowing Safe?

| Operation | Should You Shadow Real HTTP Requests? | Explanation |
| --- | --- | --- |
| Read-only GET without tight quota | Possibly, on bounded test traffic | Still incurs cost/quota and touches sensitive data. |
| GET with side effects or strict audits | Caution | HTTP method GET does not guarantee provider compliance. |
| POST create order | Normally no | Easily creates duplicate orders. |
| POST payment/transfer | Never dual-send | Duplicate charge risk. |
| PATCH/PUT/DELETE | Never dual-send in prod just to compare | Mutates state. |
| Synthetic provider sandbox | Possibly | Only when sandbox is isolated and idempotency is explicit. |

Where shadowing is unsafe, use **offline replay of synthetic payloads** or single-adapter routing, comparing cohort metrics instead of sending duplicate traffic.

### 18.7. Phase 5 — Rollback Without Breaking Connection Lifecycle

If canary shows rising 401s, pool leaks, or JSON errors, route back to `TemplateInventoryAdapter`. Rollback is more than flipping a flag:

- Confirm outstanding `RestClient` calls finish/cancel within deadlines.
- Never close a shared connection pool if legacy `RestTemplate` still uses it.
- For `UNKNOWN` POSTs, retain durable reconciliation records.
- Never retry pending transactions under a new key.
- Capture traces/metrics for the failed cohort before retention expires.

Rolling back mid-flight cannot retroactively undo committed side effects.

### 18.8. Phase 6 — Retire Legacy per Dependency

After sufficient stability:

1. Turn off the feature flag or default to the modern adapter.
2. Delete `RestTemplate` code **only** for the migrated dependency.
3. Verify whether beans/pools still have other consumers.
4. Remove duplicate config while keeping centralized transport policies.
5. Update runbooks, documentation, test fixtures, and error taxonomy.
6. Continue monitoring over a release cycle against SLOs.

Do not swap `RestTemplate` across every module at once without per-dependency parity gates.

### 18.9. Release Decision Table

| Gate | Illustrative Criteria | Decision |
| --- | --- | --- |
| **Functional parity** | Contract suites pass, no unexplained changes. | Mandatory before canary. |
| **Security parity** | TLS, auth, redirects, SSRF, redaction pass. | Mandatory before canary. |
| **Error parity** | Status/failure taxonomy/`Retry-After` accurate. | Mandatory before canary. |
| **Resilience** | Deadlines, max attempts, idempotency tests pass. | Mandatory before side-effecting traffic. |
| **Latency** | p95/p99 within regression budget. | Canary expansion decision. |
| **Resource** | Pool, CPU, heap free of leaks/saturation. | Canary expansion decision. |
| **Observability** | Traces/metrics/logs parity. | Mandatory for operations. |
| **Rollback** | Flag + lifecycle plan rehearsed. | Mandatory before broad rollout. |

Concrete thresholds must come from team SLOs and risk policies, not an example table. Releases should be gated on **successful business operations**, not raw HTTP RPS alone.

## 19. Anti-Patterns and Diagnosing Migration Regressions

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| **Migrating `RestTemplate` to `RestClient` and assuming it is now reactive.** | Wrong concurrency/cancellation model. | Document that it stays synchronous/blocking. |
| **Migrating to `WebClient` then calling `block()` everywhere just to drop `RestTemplate`.** | Pointless complexity and event-loop risks. | Use `RestClient` to keep synchronous semantics. |
| **Replacing every `getForObject` with `retrieve().body` without testing.** | URI/headers/status/body parity can break. | Per-operation contract tests. |
| **Dropping `ResponseEntity` and taking only the DTO.** | Loses `Location`, `ETag`, rate-limit headers, and status. | Use `toEntity` when metadata matters. |
| **Treating 200 empty body as 404.** | Silent data loss. | Validate expected status/body. |
| **Treating 204 DELETE as a JSON decode error.** | False failures. | Use `toBodilessEntity` per contract. |
| **Parsing a 503 error body as the success DTO.** | HTTP status hidden by Jackson error. | Check status before decoding. |
| **Using `exchange` yet forgetting to check status.** | Bypasses default `retrieve` handlers. | Manual status check inside `exchange` callback. |
| **Using one global 404 handler across all APIs.** | Distinct business semantics get mixed. | Per-operation mapping/typed outcomes. |
| **Swallowing all exceptions and returning null.** | 401/429/503/timeouts become `NotFound`. | Structured dependency failure taxonomy. |
| **Migrating `ResponseErrorHandler` by deleting it.** | Error mapping/retries change. | Test handler resolution and statuses. |
| **Assuming `defaultStatusHandler` is 100% identical to `RestTemplate` error handler.** | Handler ordering/cause/body semantics differ. | Mock HTTP error parity tests. |
| **Dropping the old URI encoding mode.** | Path/query changes, double-encoding. | `UriBuilderFactory` + `RecordedRequest` tests. |
| **Concatenating raw path variables into URLs.** | Invalid targets/SSRF/path traversal. | URI templates, input validation. |
| **Accepting arbitrary absolute URLs from callers.** | SSRF/credential leaks. | Fixed upstream origin allowlist. |
| **Following redirects without checking each origin.** | Tokens/cookies sent to other hosts. | Redirect policy and security tests. |
| **Attaching a default bearer token to all upstreams.** | Credential leakage. | Scoped clients/interceptors/token providers. |
| **Hardcoding an access token when building a singleton bean.** | Token expires, 401s spike. | Bounded request-scoped refresh/caching. |
| **Adding `Content-Type` to GETs just like POSTs.** | Unnecessary/wrong header parity. | Test `Accept` vs. `Content-Type` per method. |
| **Blindly migrating `RequestEntity` via `body(HttpEntity)`.** | Sends wrong payload/headers. | Split headers, `contentType`, and body per `RestClient` API. |
| **Unintentionally changing default converters/`ObjectMapper`.** | Date/enum/null/numeric incompatibilities. | Reuse or explicitly configure converters + JSON tests. |
| **Using `List.class` instead of `ParameterizedTypeReference`.** | DTO elements turn into `Map`s. | Preserve generic response type. |
| **Skipping Jackson DTO validation.** | 200 `{}` creates domain objects missing fields. | Validate required/schema constraints. |
| **Using `body(byte[].class)` for unbounded files.** | OOM/GC storms. | Streaming + bounded reads/size limits. |
| **Interceptor logging raw requests/responses.** | Leaks tokens/PII, consumes heap. | Redact, bounded telemetry, synthetic test data. |
| **Interceptor reading the response body and passing an exhausted stream.** | Decoder gets empty body. | Proper buffering/ownership or avoid consuming body in interceptor. |
| **`RestClient.create()` skipping Boot customizations.** | Loses proxies/observations/auth. | Prefer controlled builder, test bean wiring. |
| **Treating `RestClient.create(restTemplate)` as a complete semantic copy.** | External retry/error wrappers are not replicated. | Inventory + black-box parity. |
| **Mutating shared `RestTemplate`/converters after creating `RestClient`.** | Races/config drift. | Immutable startup config / new versioned clients. |
| **Creating a new `RestClient` and HTTP pool on every call.** | Connection churn, leaks, TLS overhead. | Singleton per upstream with managed lifecycle. |
| **Legacy used Apache pooling while modern uses default `Simple`.** | p99/concurrency shifts due to transport. | Fix factory/pool before comparing. |
| **Not testing `PATCH` on the real request factory.** | Unsupported method fails in production. | `MockWebServer` method assertion. |
| **Treating read timeout as total deadline.** | Slow trickle still stretches out. | Overall operation deadline. |
| **Dropping pool acquire timeout when porting Apache config.** | Thread backlog/lease waits climb. | Preserve pool settings and metrics. |
| **Disabling hostname verification to pass canary.** | Severe security regression. | Fix trust chain/hostname, never bypass TLS. |
| **One variant retries while the other does not.** | Request amplification/metric mismatch. | Identical bounded retry policy. |
| **Retrying POST with a new idempotency key.** | Duplicate orders/payments. | Stable key/reconciliation. |
| **Dual-calling POST to shadow response parity.** | Duplicate side effects. | Route single attempt or use sandbox. |
| **Not testing 429 `Retry-After`.** | Rate-limit retry storms. | Parse bounded hint and remaining deadline. |
| **Treating a local timeout as HTTP 504.** | Wrong logs/SLOs/root cause. | Keep `actualHttpStatus` nullable and record failure stage. |
| **Using exception subclass equality as sole parity check.** | Library wrappers differ, causing false negatives. | Compare application failure kind/status/cause metadata. |
| **Only unit-testing a service mock returning a DTO.** | Misses URI/header/converter/status regressions. | `MockRestServiceServer`/`MockWebServer` and provider sandbox. |
| **Testing only `status=200` without validating the DTO.** | Bad JSON/schemas slip through. | Validate full domain contract. |
| **Canary watching only CPU and ignoring p99/errors.** | Functional regressions go unseen. | Track successful operations, p99, retries, status/errors. |
| **Changing client and virtual threads simultaneously.** | Hard to isolate regression causes. | Split migration axes or run factorial benchmarks. |
| **Feature flag switching implementation mid-retry-chain.** | Hard to track attempts, keys, state. | Pin adapter per logical operation. |
| **Rolling back by immediately closing a shared pool.** | Legacy requests fail too. | Explicit ownership and graceful drain. |
| **Deleting a `RestTemplate` bean still used by other consumers.** | Runtime bean failures. | Verify dependencies and removal scope. |

### 19.1. If New GET Returns 404 While Old Client Returns 200

Check in order:

1. Compare the **actual request target** (scheme/host/port/path/query), not just the Java URI input.
2. Compare `baseUrl`, path prefix, query encoding, default URI variables, and redirects.
3. Compare `Authorization`/`Cookie`/tenant headers and token scope.
4. Check reverse proxy route matching and API version.
5. Confirm both calls hit the same upstream environment/data snapshot.
6. Compare provider correlation IDs to trace the request on the server.

A differing 404 usually comes from a **wrong route or credential scope**, not `RestClient` changing 200 semantics.

### 19.2. If New GET Returns 200 With a Null DTO

1. Verify whether the body is **zero bytes or literal JSON `null`**.
2. Check `Content-Type`; was it an HTML login page after a redirect?
3. Check that message converters carry the same Jackson mapper as before.
4. Check exact response class/generic type.
5. Check whether an interceptor consumed the body stream before the decoder.
6. Check gzip/chunked/body framing and max response size.
7. If JSON is `{}`, run DTO validation instead of returning an incomplete object.

Never patch around this by returning `new InventoryDto(sku, 0L)` unless the contract defines that fallback and consumers approve.

### 19.3. If p99 Rises While Average Stays Flat

Likely causes:

- New connection pool is smaller or not reusing connections.
- Pool lease queue grew even though provider response time stayed flat.
- Longer read timeout holds requests open when upstream slows down.
- TLS handshakes or DNS run frequently again.
- Interceptors/Observations altered allocation overhead.
- More JSON body buffering increased GC pauses.
- Transport-level automatic retries were enabled.

Measure queue wait, active connections, TLS handshakes, provider server time, decode time, CPU/GC, and HTTP attempts. Never blindly tune the `RestClient` builder when the root cause is the connector.

### 19.4. If 401/403 Increases

Verify:

- Was `Authorization` actually sent in `RecordedRequest`?
- Is the token provider invoked per request when tokens rotate?
- Does the new client target the right scope/audience and origin?
- Did a 3xx redirect change `Authorization` forwarding?
- Was a custom interceptor dropped or reordered?
- Was user/tenant context lost due to a concurrent executor change?

Never print raw tokens in logs or test reports. Test with synthetic tokens and assert only scheme/presence or masked samples.

### 19.5. If POST Retries Create Duplicate Records

Pause unsafe retries, cross-reference operation IDs/idempotency keys/provider transaction references, reconcile state, and inspect:

- Was a retry layer moved outside the adapter?
- Did the same logical operation generate **two keys**?
- Did the new exception mapping misclassify 503/timeouts as replay-safe?
- Do provider idempotency retention/rules match assumptions?
- Did the feature flag switch adapters between attempts?

Never treat HTTP 504 or `SocketTimeoutException` as proof that a transaction did not commit.

### 19.6. If Metrics Disappear After Migration

Check whether the builder came from Boot-managed injection or manual `RestClient.create()`; check `ObservationRegistry` wiring, interceptor order changes, route-name tag changes or high-cardinality raw URLs, and whether exception mapping fell outside the observation lifecycle. Cross-check traffic via provider/network counts rather than assuming zero requests happened just because spans vanished.

### 19.7. If TLS/Proxy Fails in Only One Environment

Compare truststore paths/certificate chains, proxy scheme/port/auth, client mTLS keystores, DNS resolution, JVM SSL properties, sidecar config, and the actual request factory. Never disable certificate validation to claim migration succeeded; use a sandbox CA properly in tests.

### 19.8. If a Custom `RestTemplate` Interceptor Does Not Run

Identify **which exact `RestTemplate` bean** the interceptor is attached to and whether `RestClient` was created from that bean or a different builder. A Spring context can hold multiple `RestTemplate` beans with qualifiers and customizations. Never deduce setup from bean names alone; test actual request headers/correlation and interceptor counters.

## 20. Migration Checklists, Exercises, and References

### 20.1. Preparation Checklist

1. **Verify Spring Framework 6.1+ and dependency versions** for `RestClient`.
2. **Pick one dependency first**, prioritizing a well-tested read-only GET.
3. **Confirm the goal is a sync API migration**, not accidentally changing to reactive/virtual-thread architecture.
4. **Inventory all `RestTemplate` beans** and remaining consumers.
5. **Inventory methods used:** `getForObject`/`getForEntity`/`postForObject`/`postForEntity`/`postForLocation`/`exchange`/`execute`/`put`/`patch`/`delete`/`head`.
6. **Document the exact HTTP contract** per operation: method, path, query, headers, auth, request/response bodies, statuses.
7. **Document the legacy client's URI builder/encoding mode**.
8. **Document the actual `ClientHttpRequestFactory`**: Apache/JDK/Simple, proxy/TLS/pool settings.
9. **Document timeout budgets:** admission, pool acquire, connect, headers, body, overall.
10. **Inventory interceptors/initializers** and execution order.
11. **Inventory `ResponseErrorHandler`** and typed error mappings.
12. **Inventory `HttpMessageConverter`s/`ObjectMapper`** and JSON compatibility policies.
13. **Inventory retries/bulkheads/rate limiters/circuit breakers** that may live outside `RestTemplate`.
14. **Capture baseline metrics**, especially successful operations, 4xx/5xx, p95/p99, pool waits.
15. **Have a feature flag/rollback plan** before shifting real traffic.

### 20.2. Checklist When Writing the `RestClient` Adapter

16. **Use one `RestClient` bean per upstream**, never creating a new client/pool per request.
17. **Encapsulate `RestClient` inside the adapter**, never leaking HTTP-specific APIs to domain services.
18. **Pin upstream scheme/host/port**; never accept raw arbitrary URIs from callers.
19. **Use URI templates and `UriBuilderFactory`**, testing Unicode/slash/percent/query ampersands.
20. **Keep `Accept`/`Content-Type` per method**, avoiding blanket header configs.
21. **Keep `Authorization` scoped to the origin**, with bounded token rotation/refresh policies.
22. **Keep correlation/tracing headers**, never forwarding all inbound headers.
23. **Keep idempotency keys stable across retries** of the same logical POST.
24. **Use `retrieve().body` for DTOs** when status/headers outside the contract do not need exposure.
25. **Use `retrieve().toEntity`** when `ETag`, `Location`, or HTTP status is needed.
26. **Use `toBodilessEntity`** for no-content successes such as DELETE 204.
27. **Use `ParameterizedTypeReference`** for generic `List`/`Page`/nested DTOs.
28. **Use `onStatus`/`defaultStatusHandler` to map 4xx/5xx**, preserving actual HTTP status.
29. **Use `exchange` only when manual response handling is required**, checking status manually.
30. **Preserve status 404/429/503 even when error bodies are malformed or empty**.
31. **Validate JSON bodies and DTO semantics**, never treating 200 empty/null as default success.
32. **Preserve configured Jackson converters**, vendor media types, Java time/enums/precision.
33. **Bound body bytes/JSON sizes** and release resources on errors/cancellation.
34. **Preserve request factory/proxy/TLS/connection pool** or record intentional changes.
35. **Preserve security boundaries:** TLS validation, redirect restrictions, SSRF defense, redaction.

### 20.3. Testing and Rollout Checklist

36. **Have JUnit `MockRestServiceServer` tests** for API request builders, status handlers, and converters.
37. **Have HTTP socket tests** with `MockWebServer`/WireMock for method/path/headers/body.
38. **Have tests for 200/201/202/204/304** per operation.
39. **Have tests for 400/401/403/404/409/412/422/429/500/503/504** per taxonomy.
40. **Have tests for zero bytes, JSON `null`, `{}`, `[]`, malformed JSON, and HTML responses**.
41. **Have tests for `DateTime`, `Enum`, `BigDecimal`, unknown fields, and generic types**.
42. **Have tests for POST/PATCH/DELETE**, with PATCH running on the actual request factory.
43. **Have tests for `Retry-After`, max attempts, timeouts, cancellation, and idempotency**.
44. **Have tests for pool cleanup** after error bursts and invalid response bodies.
45. **Have tests for proxy/TLS/auth/redirects** in a production-representative environment.
46. **Compare actual HTTP requests before/after**, not merely Java DTO equality.
47. **Never shadow real side-effecting traffic** without a provider-safe protocol.
48. **Enable canary per operation/dependency** with metrics and adequate sample volume.
49. **Monitor p95/p99, successful RPS, error ratios, 429/503, pool/CPU/heap**.
50. **Ensure rollback does not close shared pools** and retains `UNKNOWN` side-effect records.
51. **Retire old `RestTemplate` per dependency**, checking no consumers remain before removal.
52. **Ensure audits/debugging never log credentials/PII/raw payloads**.

### 20.4. Exercise A — Migrating a GET With Status/Headers

Given legacy `RestTemplate`:

~~~java
ResponseEntity<InventoryDto> response = template.getForEntity(
        "https://inventory.example.test/v1/inventory/{sku}",
        InventoryDto.class, sku);
~~~

Do the following:

1. Write the equivalent `RestClient` GET with `baseUrl` and a URI template.
2. Preserve `Accept: application/json` and DTO validation.
3. Check `ETag` if part of the contract.
4. Set up `MockWebServer` returning 200 JSON and 404 problem body.
5. Assert actual HTTP method/path and outcome taxonomy.

**Solution Guidance:** `RestClient.get().uri(...).retrieve().toEntity(InventoryDto.class)`, test 404 with a custom/`onStatus` handler or exception mapping, never returning null on upstream 404 when the contract requires typed `NOT_FOUND`.

### 20.5. Exercise B — Pitfall When Using `exchange`

Given a `RestClient`:

~~~java
return client.get()
        .uri("/v1/inventory/{sku}", sku)
        .exchange((request, response) ->
                mapper.readValue(
                        response.getBody(), InventoryDto.class));
~~~

If the server returns 503 + HTML, this throws a Jackson decode error and loses the status. Fix it by:

1. Reading `response.statusCode` first.
2. If outside allowed success statuses, throwing a typed HTTP error.
3. If 200, checking JSON `Content-Type` and bounding bytes.
4. Deserializing and validating the DTO.
5. Closing the stream per resource ownership.

**Lesson:** `RestClient.exchange` callbacks do not automatically invoke `retrieve` status handlers through this code path.

### 20.6. Exercise C — Keeping an Apache Pooled Client

Legacy uses Apache HttpClient 5 with:

~~~text
max total connections = 200
max per route = 50
pool acquire timeout = 300 ms
connect timeout = 1 s
response/read timeout = 3 s
proxy/mTLS = configured
~~~

Build `RestClient` with the **same `ClientHttpRequestFactory`/managed Apache client**, never creating a new pool per request. Use `MockWebServer`/WireMock or an integration environment to compare p95/p99, pool acquire waits, and concurrent 503 recovery. Never assume `RestClient` defaults to `maxTotal=200`.

### 20.7. Exercise D — POST With Idempotency

Mock server receives:

~~~http
POST /v1/orders
Content-Type: application/json
Idempotency-Key: operation-123

{"sku":"SKU-7","quantity":2}
~~~

Attempt 1 commits, yet the response is lost. Attempt 2 must use the **same idempotency key** if the provider supports replay semantics. Compare `RestTemplate` and `RestClient` adapters:

- Network HTTP attempts may be 2.
- Business side effects at most 1 when deduplication works.
- Never generate a new key inside a retry interceptor.
- If provider state is undetermined, return `UNKNOWN` and reconcile.

Do not run this exercise against a real payment/order provider without an isolated sandbox.

### 20.8. Exercise E — Jackson Converter Compatibility

Create an `OrderDto` with `Instant`, `BigDecimal`, and an enum. Use a configured `ObjectMapper` with `JavaTimeModule`/contract naming strategy; serialize via both `RestTemplate` and `RestClient` and compare **JSON trees**. Send responses with unknown enums or extra fields and verify matching compatibility behavior. Do not blindly enable `FAIL_ON_UNKNOWN_PROPERTIES` for all providers if contracts allow additive fields.

### 20.9. Exercise F — Canary and Rollback

Simulate 500 logical GET/s on a stable legacy client. Shift 5% to `RestClient` and watch:

~~~text
successful RPS per client version
HTTP 401/429/503 and local timeouts
p95/p99 end-to-end
pool acquire wait
request attempts/logical operation
JSON decode failures
CPU/heap/GC
trace propagation and redaction
~~~

If p99 rises due to a smaller new pool, restore factory settings; if 401s rise due to a missing interceptor, disable canary and fix scoped authorization. For side-effecting POSTs without idempotency, **never shadow** both clients to compare performance.

### 20.10. Self-Check Questions

1. Why does `RestClient` not equate to a reactive client?
2. Does `RestClient` automatically create virtual threads or backpressure?
3. Which fields of an HTTP request must remain identical during migration?
4. When should you keep `RestTemplate` and defer migration?
5. Why does changing `getForObject` to `retrieve().body` not guarantee parity?
6. How do `RestClient.get().retrieve().body` and `retrieve().toEntity` differ?
7. When do you use `toBodilessEntity` instead of a JSON decoder?
8. What metadata do `RestTemplate.getForEntity` and `RestClient.toEntity` preserve?
9. Why should generic `List<OrderDto>` use `ParameterizedTypeReference`?
10. How do URI templates and raw string concatenation differ regarding security/encoding?
11. How can `DefaultUriBuilderFactory.EncodingMode` change request URIs during migration?
12. Why can an absolute URI from user input cause SSRF even when the client has a `baseUrl`?
13. How do `Accept` and `Content-Type` differ between GET and POST?
14. Should token rotation happen at builder startup or in a request-scoped provider?
15. Why must an authorization interceptor be scoped by origin?
16. How does `RestClient.retrieve` handle 4xx/5xx by default?
17. How does `RestClient.exchange` differ from `retrieve` regarding status handlers?
18. How do `defaultStatusHandler` and `onStatus` differ in scope?
19. How should HTTP 503 with malformed error JSON be classified primarily?
20. When is returning `Optional.empty` from a 404 valid per contract?
21. Why must you not blindly swap pooled Apache transport for default `Simple`?
22. Which stages do pool acquire timeout, connect timeout, and read timeout bound?
23. Why is a read idle timeout not equivalent to an overall operation deadline?
24. In what ways can a custom `ObjectMapper` alter a JSON contract?
25. Can Jackson parse `{}` into a DTO while required fields are still missing?
26. How does `RestClient.create(restTemplate)` help migration, and why are parity tests still needed?
27. When is `MockRestServiceServer` more appropriate than `MockWebServer`?
28. Which test catches `PATCH` being unsupported by a request factory?
29. Why should you not shadow a real payment POST across two clients?
30. Does `Retry-After` by itself permit retrying a POST?
31. What distinguishes an HTTP 504 response from a local timeout without a status?
32. Why must HTTP attempts and logical business operations be measured separately?
33. Why might a 1% canary lack enough samples to compare p99?
34. During rollback, how must a shared Apache connection pool be handled?
35. When is it safe to delete the old `RestTemplate` bean?

**Conclusion:** Migrating from **`RestTemplate` to `RestClient` in synchronous applications** is a **controlled API migration**, not a reactive shift or automatic network capacity upgrade. Success lies in preserving **HTTP methods, URI encoding, headers, authentication, status/response metadata, JSON converters, timeouts, retries, connection factories, and error mappings**. Using `RestClient.create(restTemplate)` or Spring Boot-managed `RestClient.Builder` is a sound starting point, yet always verify with **HTTP socket parity tests** and typed application outcomes. Place `RestClient` behind an adapter interface, migrate one dependency at a time, canary by operation, and keep rollback/idempotency/reconciliation for side effects. A new client is truly "equivalent" only when **HTTP behavior, business outcomes, and behavior under network faults** are all proven.

### References

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — `RestTemplate`, `RestClient`, `retrieve`, `exchange`, and status handlers.
- [Spring Framework API — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — builder, request DSL, `create`, and response types.
- [Spring Framework API — RestTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html) — legacy synchronous convenience methods.
- [Spring Framework API — ClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ClientHttpRequestFactory.html) — synchronous HTTP transport abstraction.
- [Spring Framework API — HttpComponentsClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html) — Apache HttpClient integration, timeout/pool configuration.
- [Spring Framework API — DefaultUriBuilderFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/DefaultUriBuilderFactory.html) — URI encoding modes and template variables.
- [Spring Framework API — HttpMessageConverter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/HttpMessageConverter.html) — request/response body conversion.
- [Spring Framework API — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — REST client tests with expected requests/responses.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html) — Boot-managed `RestClient` configuration and customizers.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html) — outbound OAuth2 client configuration/token management.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI syntax and percent-encoding.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods, request/response headers, statuses, and `Retry-After`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — validators, caching, and 304 semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — `application/problem+json` errors.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — `ObjectMapper`, JSON compatibility, and typed mapping.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — real HTTP socket test fixtures, recorded requests, and network faults.
- [Micrometer — Reference](https://docs.micrometer.io/micrometer/reference/) — metrics, observations, and low-cardinality dimensions.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — spans, parent-child context, and correlation.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — outbound origin allowlist/redirect security.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — redaction, log security, and data minimization.
- [AWS Builders Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — retry budgets and overload prevention.
