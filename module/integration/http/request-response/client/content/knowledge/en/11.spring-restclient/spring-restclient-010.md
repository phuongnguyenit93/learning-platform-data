# Creating Clients from RestTemplate and Preserving Required Behavior

## 1. Context: changing the HTTP client API without inadvertently changing the contract

Many Java/Spring applications have used `RestTemplate` for a long time. A stable, production `RestTemplate` is rarely just a call site for `getForObject()` or `exchange()`: it also carries request factory configuration, connection pooling, timeouts, message converters, authentication interceptors, URI encoding, error handlers, and custom integration rules.

When migrating to `RestClient`, if you simply replace:

```java
RestTemplate oldClient = new RestTemplate();
RestClient newClient = RestClient.create();
```

you have created **two clients with independent default configurations**, rather than carrying over the old client's behavior. Subtle differences in HTTP transport, serialization, URL encoding, or error mapping can alter system behavior even when business code looks nearly identical.

Spring provides two dedicated APIs for this transition:

```java
RestClient client = RestClient.create(existingRestTemplate);
```

and:

```java
RestClient client = RestClient.builder(existingRestTemplate)
    .build();
```

This lesson belongs to the **Spring RestClient** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, serving the goal of designing reliable HTTP clients in service-integration applications: URIs, headers, HTTP methods, body/responses, authentication, timeouts, retries, connection management, error handling, observability, and abnormal network testing.

Examples primarily target **Spring Framework 6.1/6.2, Java 17, and Spring Boot 3.x**. `RestClient` has been available since Spring Framework 6.1. Spring Framework 7.0 documentation directs replacing `RestTemplate` with `RestClient` and marks `RestTemplate` deprecated; verify exact API status against your project's dependency version. `RestClient` remains a **synchronous** HTTP client and does not automatically make legacy logic non-blocking.

### Learning objectives

After this lesson, you will be able to:

1. Choose properly between `RestClient.create(RestTemplate)` and `RestClient.builder(RestTemplate)`.
2. Name accurately the six configuration groups Spring supports copying from `RestTemplate`.
3. Distinguish **configuration copied as a starting point** from **behavior that must be re-tested**.
4. Migrate `RestTemplate` calls to the fluent API without losing status, headers, error handling, or generic DTOs.
5. Re-verify timeouts, pooling, authentication, URI encoding, observability, retries, and resource lifecycles.
6. Design parity tests comparing old and new clients before shifting traffic.

## 2. Two-phase migration model

A safe migration typically splits into two phases:

**Phase A — replace the HTTP call API:** keep the configured `RestTemplate` as the source, construct `RestClient` from it, and gradually migrate call sites.

**Phase B — standardize infrastructure:** once running steadily, replace legacy initialization with pure `RestClient.Builder`, explicitly configuring request factories, converters, interceptors, URI factories, error policies, and observability.

```mermaid
flowchart LR
    A["Stable existing RestTemplate"] --> B["RestClient.create(template) or builder(template)"]
    B --> C["Migrate HTTP call sites gradually"]
    C --> D["Compare requests, responses, timeouts, errors, telemetry"]
    D --> E{"Contract compatible?"}
    E -->|Not yet| F["Fix mapping/config and re-test"]
    F --> D
    E -->|Yes| G["Shift traffic / release gradually"]
    G --> H["Once stable: explicit RestClient.Builder configuration"]
```

The benefit of this approach is avoiding changing the fluent API, network transport, connection pool, and error mapping **all at once**. When an issue occurs, the team can quickly isolate which change caused the regression.

## 3. Six configuration groups copied from RestTemplate

According to Spring Framework's Javadoc for `RestClient.create(RestTemplate)` and `RestClient.builder(RestTemplate)`, the builder/client is initialized from these properties:

| Group copied from `RestTemplate` | Meaning when moving to `RestClient` | What to verify |
|---|---|---|
| `ClientHttpRequestFactory` | Selected HTTP transport layer and related request/connection settings | Timeouts, proxy, SSL, pooling, HTTP version, redirects |
| `HttpMessageConverter` | Converter list for serializing requests and deserializing responses | Media types, JSON mapper, date/time, generic DTOs, converter order |
| `ClientHttpRequestInterceptor` | Interceptor chain running on outbound HTTP requests | Authorization, tenant headers, correlation IDs, signatures, and order |
| `ClientHttpRequestInitializer` | Spring-layer request initialization steps | Initializer-set headers/attributes and compatibility |
| `UriBuilderFactory` | URI building rules, template variables, and encoding | Base/root URI, path/query encoding, default URI variables |
| `ResponseErrorHandler` | `RestTemplate` error detection and handling logic | 4xx/5xx statuses, custom error mapping, error bodies, behavior when using `exchange()` |

**This is the scope guaranteed by the API documentation**, not a guarantee that every property, bean lifecycle, or application-built wrapper behavior around `RestTemplate` is copied.

Important caveats:

- Do not assume `ObservationRegistry` and `ClientRequestObservationConvention` are copied automatically: they are **not among the six properties** listed in Javadoc. Configure/verify `RestClient` observability separately.
- A `RestTemplate` subclass may override methods or place logic in a wrapper/service class; creating `RestClient` **does not translate custom subclass code** into equivalent behavior.
- Interceptors or converters may hold references to stateful objects; sharing objects does not mean everything is deep-copied or completely isolated.
- Policies living outside `RestTemplate`—such as Spring Retry, Resilience4j, circuit breakers, bulkheads, service-layer token refresh, or custom tracing aspects—must still be verified at call boundaries.
- A new `RestClient` captures configuration available at creation time; do not rely on mutating `RestTemplate` later to automatically update all properties on an already-built `RestClient`. For shared dependencies, internal state mutations can still affect both; therefore **freezing configuration after startup** is the safe practice.

### 3.1. Copying configuration differs from duplicating physical resources

If `RestTemplate` and `RestClient` use the same underlying request factory or HTTP client, they can share pools, sockets, and transport components. If the application creates a new request factory per client, pool counts can grow and concurrency management becomes fragmented.

Do not claim `create(restTemplate)` always produces "an independent clone" or always "shares every component". Javadoc only specifies the properties used for initialization; verify resource behavior on the exact Spring version and HTTP transport in use.

## 4. Two ways to create the client: `create` or `builder`?

### 4.1. `RestClient.create(restTemplate)` for near-identical configuration

```java
RestTemplate legacyTemplate = existingRestTemplate;

RestClient catalogClient = RestClient.create(legacyTemplate);

BookDto book = catalogClient.get()
    .uri("https://catalog.example/api/books/{id}", bookId)
    .retrieve()
    .body(BookDto.class);
```

This is the most concise initialization when the goal is starting call-site migration and reusing existing configuration. There is no need to create new `ObjectMapper`, request factory, or interceptor instances merely for switching APIs.

**Use when:** legacy configuration is already verified and no extra policies are needed on the new client initially.

### 4.2. `RestClient.builder(restTemplate)` when additional configuration is needed

```java
RestClient catalogClient = RestClient.builder(existingRestTemplate)
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();
```

The builder takes the template's configuration as a starting point, then allows adding/adjusting `RestClient` settings—for example, setting default headers, adding interceptors, status handlers, or setting an observation registry.

**Use when:** migrating incrementally while explicitly adding settings for the new adapter.

### 4.3. Comparison

| Initialization style | Best suited for | Notes |
|---|---|---|
| `RestClient.create(restTemplate)` | Retaining maximum existing config while migrating call sites | No builder-customization step in the expression |
| `RestClient.builder(restTemplate).build()` | Also keeps template config, ready for customization | Understand how new customizations may override/alter old behavior |
| `RestClient.builder().requestFactory(...).build()` | Explicit configuration after migration stabilizes | Must manually migrate all required policies |
| `RestClient.create()` | Brand-new client not based on a template | Should not be used as a drop-in replacement if the old template had custom settings |

Do not mix "migrating call sites" and "replacing the entire transport" in one large pull request if the system is under load or carries critical integrations.

## 5. Example migrating existing infrastructure configuration

Suppose a `RestTemplate` uses JDK HttpClient transport, a URI factory, and an auth interceptor.

### 5.1. Existing RestTemplate

```java
HttpClient jdkClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(500))
    .build();

JdkClientHttpRequestFactory requestFactory =
    new JdkClientHttpRequestFactory(jdkClient);
requestFactory.setReadTimeout(Duration.ofSeconds(2));

DefaultUriBuilderFactory uriFactory =
    new DefaultUriBuilderFactory("https://catalog.example");
uriFactory.setEncodingMode(
    DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES
);

ClientHttpRequestInterceptor authInterceptor =
    (request, body, execution) -> {
        request.getHeaders().setBearerAuth(tokenProvider.getAccessToken());
        return execution.execute(request, body);
    };

RestTemplate legacy = new RestTemplate(requestFactory);
legacy.setUriTemplateHandler(uriFactory);
legacy.setInterceptors(List.of(authInterceptor));
legacy.setErrorHandler(new DefaultResponseErrorHandler());
```

`tokenProvider` is an application component, not a built-in Spring API in the example. Imports and token management are omitted to focus on configuration. Credentials must be obtained from secure sources, never hardcoded or logged.

### 5.2. Creating RestClient from this configuration

```java
RestClient catalogClient = RestClient.create(legacy);

BookDto book = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(BookDto.class);
```

Expectations to verify:

- The URI builder still uses the original client's base URI and encoding policy.
- Requests pass through the interceptor, carrying `Authorization: Bearer ...`.
- The transport still enforces timeouts per the chosen request factory.
- The matching JSON converter decodes `BookDto`.
- The error handler behaves appropriately on the `retrieve()` path.

**Do not look only at a 200 response to declare success.** Verify the exact URI sent, headers, HTTP status mapping, response body, timeouts, and 4xx/5xx behavior.

### 5.3. When observability is needed on the new RestClient

```java
RestClient observedClient = RestClient.builder(legacy)
    .observationRegistry(observationRegistry)
    .build();
```

`observationRegistry` is an application-managed `io.micrometer.observation.ObservationRegistry` bean. Do not skip this step merely because `RestTemplate` already had metrics: the registry is not among the six properties documented as copied over.

If the template already has an interceptor emitting metrics or traces, check to avoid emitting **two** observations for the same call once new instrumentation is enabled. Use bounded-cardinality operation/route templates; never record access tokens or sensitive full URLs as metric labels.

## 6. Translating RestTemplate calls to RestClient

A key goal is keeping **business adapter inputs and outputs intact** while swapping only the HTTP invocation layer.

| `RestTemplate` | Intent-equivalent `RestClient` | What to check |
|---|---|---|
| `getForObject(url, BookDto.class, id)` | `get().uri(url, id).retrieve().body(BookDto.class)` | Empty body may return null |
| `getForEntity(url, BookDto.class, id)` | `get().uri(url, id).retrieve().toEntity(BookDto.class)` | Preserves status, headers, body |
| `postForObject(url, command, BookDto.class)` | `post().uri(url).body(command).retrieve().body(BookDto.class)` | Content-Type, converters, response code |
| `postForEntity(url, command, BookDto.class)` | `post().uri(url).body(command).retrieve().toEntity(BookDto.class)` | 201/202, Location |
| `exchange(url, method, entity, type)` | Fluent method, headers, body, `retrieve().toEntity(type)` | `RequestEntity` and header mapping |
| `delete(url, id)` | `delete().uri(url, id).retrieve().toBodilessEntity()` | Status, handling 404, 204 |
| `headForHeaders(url, id)` | `head().uri(url, id).retrieve().toBodilessEntity().getHeaders()` | Server/proxy handling HEAD |
| `execute(...)` with custom callbacks | `exchange(...)` or appropriate streaming method | Must handle status and body lifecycle manually |

These are **intent-equivalent pairs**, not automatic 1:1 drop-in replacements for every `RestTemplate` overload. For instance, an old method might return different values depending on configured status handlers, URI template handlers, or converters. Such bugs only surface when running real contract tests.

### 6.1. Before and after: reading a DTO

Before:

```java
BookDto loadBook(String bookId) {
    return legacy.getForObject(
        "/api/books/{id}", BookDto.class, bookId
    );
}
```

After:

```java
BookDto loadBook(String bookId) {
    return catalogClient.get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .body(BookDto.class);
}
```

This pattern requires the template to have a URI factory accepting relative paths. If the legacy `RestTemplate` used absolute URLs at call sites, keep absolute URLs until a base URI is standardized.

### 6.2. Before and after: reading status, ETag, and body

Before:

```java
ResponseEntity<BookDto> result = legacy.getForEntity(
    "/api/books/{id}", BookDto.class, bookId
);

String etag = result.getHeaders().getETag();
```

After:

```java
ResponseEntity<BookDto> result = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .toEntity(BookDto.class);

String etag = result.getHeaders().getETag();
```

Use `toEntity` so ETags, `Location`, or other business-required headers are not lost. `body(BookDto.class)` returns only the body, providing no access to response metadata through its return value.

### 6.3. Before and after: sending JSON with request headers

Before:

```java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Tenant", tenantId);

HttpEntity<CreateBookRequest> requestEntity =
    new HttpEntity<>(command, headers);

ResponseEntity<BookDto> result = legacy.exchange(
    "/api/books",
    HttpMethod.POST,
    requestEntity,
    BookDto.class
);
```

After:

```java
ResponseEntity<BookDto> result = catalogClient.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .header("X-Tenant", tenantId)
    .body(command)
    .retrieve()
    .toEntity(BookDto.class);
```

If a legacy interceptor already attaches `X-Tenant` or Authorization, do not unconditionally re-add the header at the new call site. Duplicate headers can break signatures, authorization, or gateway behavior.

## 7. Converters: preserving JSON, generic types, and special media types

`HttpMessageConverter` is one of the groups copied by `RestClient.create(restTemplate)` from the template. Still, verify **how terminal operations are invoked** and **target Java types**.

### 7.1. JSON DTOs

```java
record BookDto(String id, String title, BigDecimal price) {}

BookDto book = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(BookDto.class);
```

If the legacy template had a custom `MappingJackson2HttpMessageConverter` with a customized `ObjectMapper` (naming strategy, `JavaTimeModule`, enums, unknown properties, etc.), the new client starts from that converter. Never replace a verified converter with a plain `new ObjectMapper()`, as doing so can drop Java time handling and compatibility.

### 7.2. Generic DTOs must preserve full type information

Before:

```java
ResponseEntity<List<BookDto>> oldResult = legacy.exchange(
    "/api/books", HttpMethod.GET, HttpEntity.EMPTY,
    new ParameterizedTypeReference<List<BookDto>>() {}
);
```

After:

```java
List<BookDto> books = catalogClient.get()
    .uri("/api/books")
    .retrieve()
    .body(new ParameterizedTypeReference<List<BookDto>>() {});
```

Do not swap a generic type for `List.class` and cast elements to `BookDto`. Losing type information can turn elements into `LinkedHashMap`.

### 7.3. Text, forms, multipart, binary

Verify individually:

- `StringHttpMessageConverter` for plain text, including charset.
- `ByteArrayHttpMessageConverter` for small `byte[]`; large data should use streaming.
- `FormHttpMessageConverter` for `application/x-www-form-urlencoded`.
- Multipart with `MultiValueMap` and file resources, avoiding manual boundaries.
- Vendor JSON media types, e.g., `application/vnd.catalog.v2+json`.
- `application/problem+json` for error bodies; error mapping is a separate step from decoding success DTOs.

**By default, do not clear the converter list when adding a new converter**. A config containing only Jackson can break forms, file uploads, or text that the client previously supported.

### 7.4. Error responses and success responses take separate branches

With `retrieve()`, 4xx/5xx statuses are normally handled by status handlers before the caller receives a success DTO. Keeping the JSON converter does not mean every 422 response will decode via `body(BookDto.class)`.

Adapter design should use the HTTP status and Problem Details (if in the API contract) to map domain errors; error parsing must include a fallback when bodies are empty or have the wrong `Content-Type`.

## 8. URIs, base URLs, encoding, and template variables

Migrations are error-prone when the old client used custom URI policies. For example:

- Base URI was set on `DefaultUriBuilderFactory`.
- `EncodingMode` was tuned so path variables and query parameters were not double-encoded.
- Default URI variables existed such as tenant or version.
- URLs were constructed via `UriTemplateHandler` or a custom wrapper.

Per Javadoc, `UriBuilderFactory` is among the groups copied to `RestClient`. Still, that **does not replace tests** for URLs with special paths/queries.

### 8.1. Checking exact URI bytes

Test cases to include:

| Input | What to check |
|---|---|
| ID containing spaces | Spaces are properly encoded |
| ID containing slashes | Whether path variable gets split into multiple segments |
| Query containing `+`, `&`, or `=` | Does not corrupt query values |
| Unicode characters | Neither lost nor double-encoded |
| Base path `/api/v1` | Path prefix neither dropped nor duplicated |
| Pre-encoded URL | Not re-encoded unexpectedly |

Do not compare only decoded `getPath()`; for sensitive contracts, verify the **raw path and raw query** received at the stub server.

### 8.2. Be careful calling `baseUrl` after copying `UriBuilderFactory`

`RestClient.Builder.baseUrl(...)` and `uriBuilderFactory(...)` interact depending on builder configuration; a custom URI builder factory can cause `baseUrl` not to behave as expected. If the template already has a custom URI factory, **do not hastily call `baseUrl(...)`** assuming the new URI is used.

Verify the final URI in tests before converting call sites from absolute URLs to relative paths. Avoid manual string concatenation from user input; use URI templates and constrain hostnames to mitigate SSRF.

## 9. Interceptors and initializers: preserve both order and semantics

Interceptors frequently handle critical responsibilities:

- Bearer tokens, API keys, or request signing.
- Tenant IDs and correlation IDs.
- Cache-control headers or API version info.
- Retries/tracing/logging and measuring request duration.
- Header normalization or audit metadata.

Both `ClientHttpRequestInterceptor` and `ClientHttpRequestInitializer` are listed among settings copied from the template. However, having the same interceptors does not guarantee identical **side effects** in every situation. For example:

- An interceptor signing request bodies needs to compute signatures over the exact serialized JSON bytes.
- An interceptor reading tokens from `ThreadLocal` depends on the calling thread's execution context.
- Two interceptors both setting `Authorization` can overwrite or duplicate values.
- An interceptor reading the response body for logging can leave the body unreadable without an appropriate buffering strategy.

### 9.1. Verify order

Suppose:

1. Interceptor A sets `X-Tenant`.
2. Interceptor B signs method, URI, body, and `X-Tenant`.

If B runs before A, the signature will be wrong. Therefore, tests must assert the final headers received by the mock server, not just that both interceptors are in the list.

### 9.2. Avoid duplicating interceptors

`RestClient.builder(restTemplate)` already inherits the interceptor list. Do not write:

```java
RestClient client = RestClient.builder(legacy)
    .requestInterceptor(authInterceptor) // May duplicate old interceptor.
    .build();
```

if `authInterceptor` is already inside `legacy`. Only add one when introducing a new step with clear ordering and purpose.

### 9.3. Verify context propagation

If interceptors read MDC, `SecurityContext`, or request-scoped metadata, verify that data exists on the thread calling `RestClient`. `RestClient` remains synchronous, yet task executors, scheduled jobs, or virtual threads may have different propagation rules. Never copy `Authorization` headers from untrusted contexts or across tenant boundaries.

## 10. Error handlers: expected equivalence and pitfalls to avoid

### 10.1. Legacy error configuration is copied

`RestTemplate` uses `ResponseErrorHandler`. When creating `RestClient` from `RestTemplate`, Spring uses that handler in the new client's status-handling pipeline. `RestClient.Builder` also provides `defaultStatusHandler(ResponseErrorHandler)` to ease migrating from legacy APIs.

Old handler example:

```java
legacy.setErrorHandler(new DefaultResponseErrorHandler());

RestClient migrated = RestClient.create(legacy);
```

With `retrieve().body(...)` or `retrieve().toEntity(...)`, HTTP 4xx/5xx can throw exceptions per the error handler; never assume `toEntity` always returns a normal response object even on status 404.

### 10.2. Legacy handlers with custom business logic

Suppose the old client treated 404 as a normal outcome for one endpoint or turned 409 into `InventoryConflictException`. If migrating to a new `RestClient` with a different default status handler, business behavior may change.

Clients should adopt one of two strategies:

- **Retain the old handler via `create(restTemplate)`** to minimize changes while migrating call sites; then test.
- **Gradually migrate to `defaultStatusHandler(...)` or `onStatus(...)`** with explicit conditions and exceptions; compare outcomes before removing the legacy handler.

Intentional per-endpoint mapping example:

```java
BookDto book = migrated.get()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new BookNotFoundException(bookId);
        }
    )
    .body(BookDto.class);
```

`BookNotFoundException` is an application-defined exception. Per-response-spec handlers can be evaluated before default status handlers; when rules overlap, test precedence and final exception types.

### 10.3. Critical: `exchange()` does not use `retrieve()`'s status handlers

`RestClient.exchange(...)` allows lower-level handling of requests and raw responses. By API design, **status handlers registered for `retrieve()` are not automatically applied in `exchange()`**. When migrating a `RestTemplate.execute(...)` call to `RestClient.exchange(...)`, the application must explicitly check HTTP statuses, handle error bodies, and perform cleanup.

```java
ResponseEntity<String> result = migrated.get()
    .uri("/api/books/{id}", bookId)
    .exchange((request, response) -> {
        int status = response.getStatusCode().value();

        if (status >= 400) {
            throw new RemoteCatalogException(status);
        }

        String text = new String(
            response.getBody().readAllBytes(),
            StandardCharsets.UTF_8
        );

        return ResponseEntity
            .status(response.getStatusCode())
            .headers(response.getHeaders())
            .body(text);
    });
```

This snippet only illustrates raw response access; production code must handle `Content-Type`/charset, body size bounds, empty bodies, and error bodies safely. `RemoteCatalogException` is an application-defined type. Do not use `exchange()` instead of `retrieve()` just for simple GET calls.

### 10.4. Error bodies and status codes

Minimum test matrix:

| Status | What to preserve |
|---|---|
| 400 / 422 | Validation/problem codes, field violations; do not retry identical payloads |
| 401 | Auth challenge; bounded token refresh |
| 403 | Forbidden policy; do not refresh indefinitely |
| 404 | Not-found mapping or permitted 404 per contract |
| 409 | Conflict code and conflict-resolution workflow |
| 412 | ETag/If-Match and optimistic concurrency |
| 429 / 503 | Retry policy, `Retry-After` if required by contract, deadline |

Distinguish status-bearing HTTP errors from timeouts, DNS, TLS, and socket resets **that received no HTTP status**. Retain diagnostics without logging secrets or sensitive raw bodies.

## 11. Request factory, timeouts, and connection pooling

### 11.1. Do not inadvertently change the transport

HTTP clients built on different transports can have different defaults for redirects, proxies, cookies, compression, HTTP versions, TLS, or timeouts.

Spring documentation notes a specific case: without additional HTTP libraries on the classpath, a new `RestClient` may select `JdkClientHttpRequestFactory` using JDK HttpClient, whereas `RestTemplate` defaulted to `SimpleClientHttpRequestFactory` backed by `HttpURLConnection`. That is a prime reason not to replace a working `RestTemplate` with a zero-argument `RestClient.create()` expecting identical behavior.

Use `RestClient.create(legacy)` to start from the template's request factory; then test on the real transport.

### 11.2. Different timeouts

| Limit | Meaning | Where to verify |
|---|---|---|
| Pool acquisition | Waiting for a connection from pool | Pool-supporting transport/request factory |
| Connect | Establishing a new TCP connection | HTTP transport, not `RestClient.retrieve()` |
| TLS handshake | Establishing TLS | TLS/transport config |
| Read/response | Waiting for response per transport semantics | Request factory/HTTP client |
| Total call / business deadline | Completing work within budget | Adapter, service layer, resilience/deadlines |
| Retry attempt budget | Number of sends and backoff intervals | Retry policy, not converters |

`RestClient.create(legacy)` reuses the request factory configuration, yet **does not guarantee the application already has adequate timeouts**. A connect timeout does not limit how long the server takes to process and send the body; retries exceeding the overall budget can make callers wait too long.

When using Apache HttpComponents, verify the connection manager/pool and timeouts matching the library version. When using JDK HttpClient, verify JDK connect/request timeouts and how Spring's request factory maps read timeouts. Semantics can differ across transports and Spring versions.

### 11.3. Shared pools and resources

Preserving the request factory or underlying HTTP client can maintain connection reuse. Still, lifecycle decisions remain:

- Register shared clients/factories as beans at startup.
- Never build a new client per request.
- Ensure response bodies are properly consumed/closed.
- If the transport spawns its own connection pools/executors, manage shutdown when the application stops.
- Verify concurrent call limits, pending-acquire bounds, and idle connections.
- Never create two independent pools while expecting a single shared concurrency quota.

`RestClient` is synchronous. If a project genuinely needs non-blocking/reactive streaming, evaluate `WebClient` as a separate architectural decision; do not view this migration as moving to reactive.

## 12. Observability and tracing must be configured explicitly

Spring supports `ObservationRegistry` and `ClientRequestObservationConvention` for HTTP client observability. Among the six properties inherited via `RestClient.create(restTemplate)`, **observation registry/conventions are absent**. Therefore, to ensure metrics/tracing work on the new client, configure the corresponding registry or use a properly auto-configured Spring Boot builder.

```java
RestClient migrated = RestClient.builder(legacy)
    .observationRegistry(observationRegistry)
    .build();
```

With a custom convention when needed:

```java
RestClient migrated = RestClient.builder(legacy)
    .observationRegistry(observationRegistry)
    .observationConvention(clientRequestObservationConvention)
    .build();
```

`observationRegistry` and `clientRequestObservationConvention` are application beans; do not instantiate them per request.

### 12.1. Observability tests must check real telemetry

- Are HTTP client spans or observations emitted as expected?
- Are service name, method, route template, status, and error outcome accurate?
- Are duplicate spans/metrics emitted by both an old interceptor and the new observation?
- Is trace context propagated according to standards across services?
- Are Authorization, cookies, sensitive query parameters, and bodies excluded from span attributes?
- Do metric labels have bounded cardinality, avoiding full IDs/URLs?

Do not treat a passing HTTP 200 test as proof that observability still works.

## 13. Where do retries, circuit breakers, and idempotency live?

Spring `RestClient` does not automatically preserve retry/circuit-breaker policies that the application placed *outside* `RestTemplate`. For instance, earlier code may have called `RestTemplate` through a `@Retryable`-annotated service or a Resilience4j decorator. When switching to a new `RestClient` adapter, failing to preserve wrapper structures can silently drop resilience policies.

Things to preserve:

1. Which errors are retried: connect timeouts, 503, 429, or contract-permitted errors?
2. Do retries live in an interceptor, service layer, or gateway?
3. Are two layers retrying simultaneously after migration?
4. Max attempts, backoff, jitter, and overall deadline?
5. Is the request body replayable, and is the HTTP method idempotent?
6. Do write transactions carry an idempotency key or deduplication mechanism?
7. Are bulkheads/circuit breakers in place to protect upstreams from overload?

**A timeout does not mean the server failed to process a POST.** If a response is lost after the server writes data, retrying without idempotency can cause duplicate effects. That is a business requirement, not a feature verified simply by copying a request factory.

## 14. Testing contract parity, not just code syntax

A successful migration means **observable contracts** from both upstream and callers remain intact. Outbound requests, inbound responses, exceptions, timeouts, and telemetry must all be tested.

### 14.1. Mandatory parity matrix

| Group | Cases to check | Pass criteria |
|---|---|---|
| HTTP method / URI | GET/POST/PUT/PATCH/DELETE, Unicode path/query, encoded IDs | Equivalent method and raw URI per contract |
| Headers | Authorization, tenant ID, Accept, Content-Type, correlation | Final headers accurate and non-duplicated |
| Request body | JSON, form, multipart, binary | Bytes/media types and field mappings accurate |
| Response body | DTOs, generic lists, enums/dates/times, empty bodies | Equivalent Java objects |
| Response metadata | 201 Location, 202, 204, ETag, cache | Status/headers not dropped |
| Error handling | 400/401/403/404/409/412/422/429/503 | Expected domain outcome/exception |
| Transport | Proxy, redirects, TLS, connection reuse | No unexpected shifts |
| Timeouts | Pool wait, connect, slow headers, slow body | Appropriate errors and durations |
| Retries | Transient failures and non-idempotent commands | Proper attempt count, backoff, deadline |
| Observability | Traces, metrics, logs | No missing or duplicated records |
| Concurrent load | Peak load, slow upstream | Pools/concurrency not overwhelmed |
| Security | SSRF, token/log redaction, cross-tenant | No data leaks or policy bypasses |

### 14.2. Testing RestClient with MockRestServiceServer

Spring provides `MockRestServiceServer` that binds to `RestClient.Builder`. Example testing URI, method, headers, and DTO when building from a template:

```java
RestTemplate legacy = new RestTemplate();

ClientHttpRequestInterceptor tenantInterceptor =
    (request, body, execution) -> {
        request.getHeaders().set("X-Tenant", "tenant-a");
        return execution.execute(request, body);
    };

legacy.setInterceptors(List.of(tenantInterceptor));

RestClient.Builder builder = RestClient.builder(legacy)
    .baseUrl("https://catalog.example");

MockRestServiceServer server =
    MockRestServiceServer.bindTo(builder).build();

RestClient client = builder.build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andExpect(header("X-Tenant", "tenant-a"))
    .andRespond(withSuccess(
        """
        {"id":"b-42","title":"Reliable HTTP","price":125000}
        """,
        MediaType.APPLICATION_JSON
    ));

BookDto book = client.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

assertEquals("b-42", book.id());
server.verify();
```

This test snippet omits imports/JUnit setup and assumes `BookDto` from earlier examples. `.baseUrl(...)` should only be used when the test template does not already have a custom URI builder factory; when testing a copied URI factory, **do not overwrite it**, or you fail to verify what you set out to test.

`MockRestServiceServer.bindTo(builder)` installs a mock request factory to intercept requests, so this test **does not prove** production timeouts, TLS, connection reuse, or pooling remain identical. Real HTTP stub servers or network fault injection are required for that layer.

### 14.3. Testing status handlers and domain errors

Check 404 responses with the legacy error policy, e.g., the default error handler:

```java
RestTemplate legacy = new RestTemplate();
RestClient.Builder builder = RestClient.builder(legacy);

MockRestServiceServer server =
    MockRestServiceServer.bindTo(builder).build();
server.expect(requestTo("https://catalog.example/api/books/missing"))
    .andRespond(withStatus(HttpStatus.NOT_FOUND));

RestClient client = builder.build();

assertThrows(RestClientResponseException.class, () ->
    client.get()
        .uri("https://catalog.example/api/books/{id}", "missing")
        .retrieve()
        .body(BookDto.class)
);

server.verify();
```

This test verifies only default behavior. If legacy uses a custom `ResponseErrorHandler`, the test must assert that handler's exact exception/outcome; do not force every client to throw the default exception.

### 14.4. Integration tests through a real HTTP server

Use WireMock, MockWebServer, or a controlled test server for:

- Servers sending slow headers, slow bodies, or resetting mid-body.
- DNS/connection failures, TLS certificates/proxies, redirects.
- Idle connections reused across multiple calls.
- Multipart bodies, large uploads, or streams.
- Retries when upstream returns 503/429.
- Timeout/cancellation metrics and actual attempt counts.

Avoid overly tight fixed sleeps in assertions; CI schedulers and networks jitter. Use latches/barriers, reasonable time bounds, and test deadlines so tests never hang.

## 15. Step-by-step migration workflow

### Step 1 — Inventory active behaviors

Within the integration adapter/module, document the exact request factory, custom URI builder factory, interceptors, initializers, converters, error handler, observation, retries, credentials, timeouts, and pool settings. Capture these from **real application configuration**, rather than guessing from method names.

### Step 2 — Keep RestTemplate stable, create RestClient from it

Use:

```java
RestClient migrated = RestClient.builder(existingRestTemplate)
    .observationRegistry(observationRegistry)
    .build();
```

When immediate builder observability additions are unnecessary and a minimal transition is desired, use `RestClient.create(existingRestTemplate)`.

### Step 3 — Migrate call sites one by one with parity tests

Start with simple GET/HEAD endpoints, followed by endpoints with headers, generic DTOs, validation, and write operations. Capture real requests/responses from stubs and compare old vs new outcomes.

### Step 4 — Verify tricky edge cases

Check specifically:

- Is 404 treated as not found or an exception?
- Are 409 and 412 mapped to conflicts or retried?
- Do 201/202/204 require bodies?
- Does URI encoding preserve paths/queries accurately?
- Are token/tenant headers preserved per thread?
- Do empty/malformed body responses have fallbacks?
- Are retries/circuit breakers lost or duplicated?
- Does observation emit accurate telemetry?

### Step 5 — Progressive rollout and monitoring

Compare request rates, error rates, p95/p99 latency, timeouts, retries, pool connections, downstream load, and traces before vs after. Keep a rollback path to the legacy adapter if contracts break.

### Step 6 — Standardize on pure RestClient configuration

Only once most call sites have stabilized, replace legacy initialization with explicit `RestClient.Builder`:

```java
RestClient catalog = RestClient.builder()
    .requestFactory(requestFactory)
    .uriBuilderFactory(uriFactory)
    .requestInterceptor(authInterceptor)
    .observationRegistry(observationRegistry)
    .build();
```

This is only an **illustrative skeleton**: re-declare message converters, additional interceptors/initializers, and error policies if present in the old template. Never use this minimal example to replace complex customized legacy configs. When building from scratch, pick the request factory intentionally and verify the active Spring/Boot version.

## 16. Common mistakes

1. **Using `RestClient.create()` instead of `RestClient.create(restTemplate)`.** Transport configuration and behavior can diverge.
2. **Assuming copying a template is a deep clone.** Components/resources may be shared and have independent lifecycles.
3. **Creating a new client per request.** Fragments pools, timeouts/observability, and resources.
4. **Confusing `RestClient` with reactive `WebClient`.** This migration remains blocking.
5. **Omitting the observation registry because the old template had metrics.** Configure/verify the registry explicitly.
6. **Duplicating auth/tenant interceptors.** Can send duplicate headers or corrupt signatures.
7. **Swapping the URI factory or adding `baseUrl` without testing.** Can change encoding and resource paths.
8. **Assuming `exchange()` invokes `retrieve()`'s error handlers.** No; the callback is responsible for statuses.
9. **Changing `getForEntity()` to `body()` when ETag is needed.** Drops HTTP metadata from the adapter output.
10. **Using `List.class` for JSON array DTOs.** Loses generic element types.
11. **Retrying every error after migration.** Can duplicate write operations and overload upstreams.
12. **Testing only status 200.** Misses regressions on 401/403/404/409/412/422, timeouts, and error bodies.
13. **Seeing mock tests pass and concluding pooling/TLS stayed intact.** Mock request factories bypass real networking.
14. **Assuming every 2xx has a response body.** 204 and some contracts allow absent bodies.
15. **Copying raw error bodies into logs.** Risks exposing tokens, private data, and internal details.

## 17. Checklist for preserving required behavior

- [ ] Use `RestClient.create(restTemplate)` or `builder(restTemplate)` during the transition from existing templates.
- [ ] Verify all six Javadoc-supported configuration groups were carried over.
- [ ] Never assume observation registries, custom wrappers, or external retry policies are automatically copied.
- [ ] Test URI encoding, path/query, base URI, and default variables.
- [ ] Test Authorization, tenant, correlation, interceptor order, and initializers.
- [ ] Preserve JSON mapper, converter order, generic DTOs, and required media types.
- [ ] Test 4xx/5xx error handlers and Problem Details with fallbacks.
- [ ] If using `exchange()`, actively handle statuses and response lifecycles.
- [ ] Preserve 201 Location, 202 Accepted, 204 No Content, and ETag/If-Match.
- [ ] Test real transport for timeouts, proxies, TLS, redirects, and connection pooling.
- [ ] Avoid duplicating retries/metrics/circuit breakers when two wrapper layers exist.
- [ ] Protect idempotency of write operations and overall deadlines.
- [ ] Reuse shared clients/pools across the application lifecycle.
- [ ] Compare duration, error rates, and retry attempts before vs after migration.
- [ ] Never log tokens, URLs with PII, or sensitive raw bodies.
- [ ] Maintain a rollback path if parity tests or production metrics uncover regressions.

## 18. Self-check questions

1. How does `RestClient.create(restTemplate)` differ from `RestClient.create()`? Why does that difference matter for a client with custom proxies and timeouts?
2. Name the six configuration groups `RestClient.builder(restTemplate)` copies from the template.
3. Why should you not assume `RestTemplate`'s observation registry is copied automatically?
4. If the old `RestTemplate` used an interceptor adding a Bearer token, what can happen if the new builder adds a similar interceptor again?
5. A GET has a URL path variable containing `/` and Unicode characters. What must be tested to preserve URI encoding?
6. When migrating `getForEntity()` to `RestClient`, should you use `body` or `toEntity` if business logic needs ETag? Why?
7. Why can two HTTP clients share identical message converters yet one fails parsing JSON when passed `List.class`?
8. An API returns 404 under a custom legacy error handler. What behavior must you test after building `RestClient` from the template?
9. Why shouldn't `RestClient.exchange()` be used like `retrieve()` without manual status handling?
10. A POST times out after the server already processed payment. Does copying the request factory make retries safe? What mechanism is required?
11. `MockRestServiceServer` tests pass. What still needs to be tested with a real HTTP stub server?
12. Propose a migration sequence for a system with dozens of call sites, token refresh, retries, and custom tracing.

## 19. References

- **Spring Framework — REST Clients, Migrating to RestClient:** step-by-step migration path, using `RestClient.create(restTemplate)`, and transport differences. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework 6.2 — RestClient Javadoc:** `create(RestTemplate)` and `builder(RestTemplate)`, the six inherited configuration groups. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.html
- **Spring Framework 6.2 — RestClient.Builder Javadoc:** `defaultStatusHandler(ResponseErrorHandler)`, interceptors, request factory, and observation registry. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html
- **Spring Framework — RestTemplate Javadoc:** request factory, URI handling, message converters, and error handlers. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestTemplate.html
- **Spring Framework — Observability Support:** configuring `ObservationRegistry` for `RestTemplate` and `RestClient`. https://docs.spring.io/spring-framework/reference/6.2/integration/observability.html
- **Spring Framework — Testing REST Client Applications:** `MockRestServiceServer` and HTTP client testing. https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html
- **Spring Framework — HTTP Message Conversion:** converter and media type selection. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **RFC 9110 — HTTP Semantics:** URIs/headers, response statuses, content negotiation, and conditional requests. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** standard error response body structure. https://www.rfc-editor.org/rfc/rfc9457

**Key takeaway:** `RestClient.create(restTemplate)` and `RestClient.builder(restTemplate)` help **start from verified legacy configuration**, yet do not guarantee every application behavior is copied automatically. Safe migration requires verifying **URIs, headers, bodies, statuses, exceptions, timeouts, pools, retries, telemetry, and security** with real tests before shifting all traffic.
