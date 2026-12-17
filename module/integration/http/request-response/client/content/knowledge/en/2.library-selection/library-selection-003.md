# Comparing RestTemplate, RestClient, WebClient, and Declarative Clients

## 1. The HTTP Client Selection Problem

In a service-integration application, an HTTP client does more than send a GET request and receive JSON. Library selection affects thread usage, error handling, timeouts, retries, connection management, testing, and codebase maintainability.

This lesson belongs to the **Library Selection** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Its scope sits within designing a reliable HTTP client: building URIs and headers, choosing methods, reading responses, authentication, timeouts, retries, connection management, observability, and handling abnormal network conditions. Examples use Java 17 or newer and Spring Framework 6.1 or newer APIs; specific dependency configurations must match your project's Spring Boot/Spring Framework versions.

After this lesson, you will be able to:

- Distinguish **synchronous/blocking**, **asynchronous/non-blocking**, and **declarative**, avoiding conflating them onto a single selection axis.
- State the strengths, limitations, and suitable use cases of `RestTemplate`, `RestClient`, `WebClient`, and declarative HTTP interfaces.
- Choose a client based on application style, concurrency level, streaming needs, team conventions, and operational policies.
- Design timeouts, retries, connections, security, observability, and tests around actual client behavior.

## 2. Classify Properly Before Comparing

There are **two independent axes** to distinguish:

1. **I/O execution model**: blocking (the calling thread waits for the result) or non-blocking (the thread is not held while waiting on a socket; results are typically represented with asynchronous types).
2. **API authoring style**: invoking each operation with an imperative/fluent API, or declaring endpoints in a Java interface.

Therefore, a "declarative client" is **not synonymous** with a "non-blocking client." An HTTP interface can use `RestClient` underneath for blocking calls, or `WebClient` to return reactive results. Similarly, `WebClient` can be used in a Spring MVC application, but calling `.block()` will make the calling thread wait for the result.

```mermaid
flowchart TD
    A["Need to make HTTP calls from a Java app"] --> B{"Requires reactive / streaming processing?"}
    B -->|Yes| C["WebClient"]
    B -->|No| D{"Want an interface-style API contract?"}
    D -->|Yes| E["HTTP interface + RestClient adapter"]
    D -->|No| F{"Maintaining existing RestTemplate code?"}
    F -->|Yes| G["Keep RestTemplate where appropriate; consider gradual migration"]
    F -->|No| H["RestClient"]
    C --> I{"Want a declarative API?"}
    I -->|Yes| J["HTTP interface + WebClient adapter"]
    I -->|No| K["Use WebClient directly"]
```

This diagram is an **initial orientation**. The final decision still requires evaluating libraries already in the system, timeout requirements, concurrent load, operations, and testability.

## 3. Overview Comparison Table

| Criterion | `RestTemplate` | `RestClient` | `WebClient` | Declarative Client |
|---|---|---|---|---|
| Style | Imperative API with `getForObject`, `exchange`... | Fluent API with `get()`, `post()`, `retrieve()`... | Fluent API and reactive types like `Mono`, `Flux` | Java interface with annotations describing endpoints |
| Typical execution style | Synchronous, blocking | Synchronous, blocking | Non-blocking when used with an appropriate connector and reactive chain | Depends on the underlying client/adapter |
| Role in Spring | Long-standing synchronous HTTP API | Modern synchronous HTTP API, introduced in Spring Framework 6.1 | Reactive API in Spring WebFlux, introduced in Spring Framework 5 | HTTP Service Interface since Spring Framework 6; Spring Cloud OpenFeign is another option |
| Reading results | Returns object directly or `ResponseEntity<T>` | Returns object, `ResponseEntity<T>`, or handles via `exchange` | Returns `Mono<T>`, `Flux<T>`, or processes event streams | Method signatures: `T`, `ResponseEntity<T>`, `Mono<T>`... depending on adapter |
| Best fit | Stable legacy systems | New Spring MVC/blocking applications | WebFlux apps, high-concurrency I/O, streaming | Many endpoints needing a clear contract and concise call sites |
| Main limitations | Verbose API; no longer the preferred choice for new synchronous designs | Blocking; does not make execution reactive on its own | Steeper learning curve if team is unfamiliar with Reactor; easy to misuse `block()` | Hides HTTP details behind an interface; transport, error, and timeout config still required |
| Connection management | Via `ClientHttpRequestFactory` | Via `ClientHttpRequestFactory` | Via `ClientHttpConnector`, typically Reactor Netty | Inherited from the underlying client |
| Common testing | `MockRestServiceServer`, HTTP stub server | `MockRestServiceServer`, HTTP stub server | Mock HTTP server/WireMock, reactive tests | Contract tests via adapter and HTTP stub server |

**Terminology note:** `RestTemplate`, `RestClient`, and `WebClient` are HTTP execution clients. An HTTP Service Interface (`@HttpExchange`, `@GetExchange`...) is an **API description layer**; Spring Cloud OpenFeign also follows a declarative approach but has its own ecosystem and integration mechanics. Do not add them up as four independent transport mechanisms.

### Where Do Blocking and Non-Blocking Differ?

Suppose 100 requests to an external service each take 300 ms to respond:

- With a blocking client, **each waiting call** holds a calling thread for that duration; thread count and pool limits become critical.
- With `WebClient` used properly in a non-blocking model, a small number of event-loop threads can manage many concurrent I/O waits. CPU-heavy work or blocking libraries must still be offloaded appropriately.
- **Non-blocking does not guarantee lower single-request latency.** The primary advantage appears when concurrent I/O volume is high and the architecture is end-to-end non-blocking. CPU cost, downstream limits, connection counts, and pool configuration still govern throughput.

## 4. RestTemplate: Suitable for Maintaining Existing Synchronous Code

`RestTemplate` provides convenience methods such as `getForObject`, `postForEntity`, `exchange`, and `execute`. The code is easy to follow for Java developers used to sequential style. Proper request factory and connection management must be configured for production use.

Example reading book details:

```java
record BookDto(String id, String title) {}

RestTemplate template = new RestTemplate();

BookDto book = template.getForObject(
    "https://catalog.example/api/books/{id}",
    BookDto.class,
    "b-42"
);
```

`getForObject` is convenient for brief cases, but when you need to inspect status codes, headers, or complex response types, you can use `exchange`:

```java
ResponseEntity<BookDto> result = template.exchange(
    "https://catalog.example/api/books/{id}",
    HttpMethod.GET,
    HttpEntity.EMPTY,
    BookDto.class,
    "b-42"
);

HttpStatusCode status = result.getStatusCode();
String requestId = result.getHeaders().getFirst("X-Request-Id");
```

With default error handling, 4xx/5xx responses typically throw exceptions (such as `HttpClientErrorException` or `HttpServerErrorException`) rather than returning a `ResponseEntity` for downstream code to inspect manually. Errors without an HTTP response, such as connection timeouts, belong to a different category (such as `ResourceAccessException`).

**When to keep RestTemplate:** the project already has stable adapters, interceptors, tests, and operational rules; migration costs do not yet yield commensurate benefits. **When writing new synchronous code:** `RestClient` is generally easier to read and extend thanks to its fluent API. There is no need to rewrite every `RestTemplate` merely because a new API exists.

## 5. RestClient: The Modern Synchronous Choice

`RestClient` brings a fluent style to Spring's synchronous HTTP client. It reuses the message converters, interceptors, and request factory infrastructure familiar from Spring MVC. It fits imperative controllers/services, small batch tasks, or service calls where each step depends on the previous result.

```java
RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();

BookDto book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);
```

In a Spring Boot application with matching auto-configuration, you can **inject `RestClient.Builder`** to inherit application-wide customizations and build one client bean per service. Avoid creating a new `RestClient` on every request.

### Choosing retrieve vs. exchange

- `retrieve()` fits the common flow: obtaining status/body and using status handlers. By default, 4xx/5xx responses are typically converted into `RestClientResponseException`.
- `exchange(...)` grants lower-level access to the request and response. **`retrieve()` status handlers are not applied automatically to `exchange()`**; callback code must decide how to handle errors itself.

Example mapping HTTP 404 to a domain error:

```java
BookDto book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new CatalogBookNotFoundException("b-42");
        }
    )
    .body(BookDto.class);
```

`CatalogBookNotFoundException` here is an application-defined domain exception. Do not return `null` for all errors, as that loses the ability to distinguish "record not found" from "dependency service is broken."

**Limitation:** `RestClient` is still blocking even though its API looks similar to `WebClient`. Switching syntax from `RestTemplate` to `RestClient` does not automatically make the system non-blocking.

## 6. WebClient: Reactive, Non-Blocking, and Streaming

`WebClient` belongs to Spring WebFlux and represents results using Reactor `Mono<T>` (0 or 1 element) and `Flux<T>` (many elements). When used in a reactive chain, it fits high-concurrency I/O, multi-service fan-out, and continuous data streams such as Server-Sent Events (SSE).

```java
WebClient catalogWebClient = WebClient.builder()
    .baseUrl("https://catalog.example")
    .build();

Mono<BookDto> bookMono = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class)
    .timeout(Duration.ofSeconds(3));
```

`bookMono` describes asynchronous work; the actual request executes when subscribed to. `timeout(Duration.ofSeconds(3))` is a **Reactor-layer time limit for this chain**; it does not fully replace the HTTP connector's connect timeout or pool acquisition timeout.

Example calling two independent services and combining results:

```java
Mono<BookDto> book = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class);

Mono<InventoryDto> inventory = inventoryWebClient.get()
    .uri("/api/inventory/{id}", "b-42")
    .retrieve()
    .bodyToMono(InventoryDto.class);

Mono<Tuple2<BookDto, InventoryDto>> combined = Mono.zip(book, inventory);
```

`InventoryDto` and `inventoryWebClient` are illustrative types/beans. Two independent HTTP requests can wait on I/O concurrently; when one branch errors, `Mono.zip` signals an error by default and the remaining branches may be cancelled. Partial error aggregation must be explicitly designed.

Example reading an SSE stream as the server emits events:

```java
Flux<ServerSentEvent<String>> events = catalogWebClient.get()
    .uri("/api/books/events")
    .accept(MediaType.TEXT_EVENT_STREAM)
    .retrieve()
    .bodyToFlux(new ParameterizedTypeReference<ServerSentEvent<String>>() {});
```

**Do not call `.block()` inside an event-loop handler or reactive pipeline.** It can stall the thread and in some Reactor contexts will throw an error. If most of the codebase is synchronous Spring MVC and you must call `.block()` everywhere, evaluate `RestClient` first; `WebClient` can still be useful when genuine asynchronous execution or streaming is needed.

Beyond network I/O, other **blocking operations** (JDBC, synchronous file reads, third-party blocking SDKs) can still defeat non-blocking benefits if executed directly on the event loop.

## 7. Declarative Clients: Clear Contract, Adapter Decides Execution

With **Spring HTTP Service Interface**, endpoints are described via annotations on an interface. A proxy executes requests through an HTTP client adapter. Declarative definitions reduce repetitive URI/method/header boilerplate and keep business code focused on the call's intent.

```java
@HttpExchange(url = "/api/books", accept = "application/json")
public interface CatalogApi {
    @GetExchange("/{id}")
    BookDto findById(@PathVariable("id") String id);

    @PostExchange
    BookDto create(@RequestBody CreateBookRequest request);
}
```

`BookDto` and `CreateBookRequest` are application DTOs. Example building a **blocking** proxy using `RestClient`:

```java
RestClient restClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .build();

RestClientAdapter adapter = RestClientAdapter.create(restClient);
HttpServiceProxyFactory factory =
    HttpServiceProxyFactory.builderFor(adapter).build();

CatalogApi catalogApi = factory.createClient(CatalogApi.class);
BookDto book = catalogApi.findById("b-42");
```

In a Spring application, configure the proxy once as a bean and inject `CatalogApi` into services. Example using `WebClient` as the transport:

```java
@HttpExchange("/api/books")
interface ReactiveCatalogApi {
    @GetExchange("/{id}")
    Mono<BookDto> findById(@PathVariable("id") String id);
}

WebClient webClient = WebClient.builder()
    .baseUrl("https://catalog.example")
    .build();

WebClientAdapter adapter = WebClientAdapter.create(webClient);
ReactiveCatalogApi api = HttpServiceProxyFactory
    .builderFor(adapter)
    .build()
    .createClient(ReactiveCatalogApi.class);
```

Return types must **match the adapter and processing model**. An interface returning `BookDto` via `RestClientAdapter` remains blocking; an interface returning `Mono<BookDto>` via `WebClientAdapter` expresses a reactive chain. Avoid sharing a single interface if doing so misleads readers about execution guarantees.

### HTTP Interface vs. Spring Cloud OpenFeign

These are **two declarative approaches** with differences:

- **Spring HTTP Service Interface:** A Spring Framework API using annotations like `@HttpExchange`, `@GetExchange`, `@PostExchange`, `@RequestHeader`..., integrating with whichever HTTP client adapter the application selects.
- **Spring Cloud OpenFeign:** Typically defines interfaces with `@FeignClient` and mapping annotations while leveraging Spring Cloud ecosystem configuration and integrations. Features depend on the chosen Spring Cloud/Feign version and starter.

You cannot assume HTTP interfaces or Feign "automatically include" safe retries, circuit breakers, token refresh, or proper timeout policies. Each capability must be defined, enabled, and verified at the corresponding **client/transport/integration layer**. Before choosing Feign, check the compatibility matrix against your active Spring Boot/Spring Cloud versions.

**When declarative clients fit:** systems calling many endpoints of a service that want a shared contract, easy stub substitution in unit tests, and centralized client configuration. **When unnecessary:** only a single simple call exists, or highly dynamic HTTP logic makes an annotated interface hard to read.

## 8. Operational Factors That Must Be Decided Alongside the Library

### 8.1 URI, Headers, and Authentication

Prefer URI templates or URI builders over concatenating URL strings with user-supplied data:

```java
BookDto book = catalogClient.get()
    .uri(uriBuilder -> uriBuilder
        .path("/api/books/{id}")
        .queryParam("lang", "vi")
        .build("b-42"))
    .header("X-Correlation-Id", correlationId)
    .retrieve()
    .body(BookDto.class);
```

URI templates and builders encode parameters in the right context, preventing characters like spaces, `?`, `&`, or `/#` from altering URI structure. For configured base URLs, restrict allowed hosts and schemes—especially if URLs can be influenced by external input—to prevent SSRF.

Authentication configuration typically lives in a shared component:

- `RestTemplate`: `ClientHttpRequestInterceptor`; `RestClient`: request interceptor/default headers; `WebClient`: `ExchangeFilterFunction` or appropriate Spring Security OAuth2 integration.
- Tokens must be issued, refreshed, and scoped according to application policy. Never hardcode secrets or access tokens in examples, logs, or source code.
- When logging requests/responses, mask `Authorization`, cookies, API keys, and personal data; ensure proper TLS and environment-specific truststore configuration.

**Note:** HTTP headers do not replace authentication/authorization policies, and sending `X-Correlation-Id` alone does not mean distributed tracing is fully established.

### 8.2 Timeouts: Specify Which Stage Is Waiting

| Limit Type | Purpose | Common Pitfall |
|---|---|---|
| Connect timeout | Limits time to establish a TCP connection | Assuming it bounds the entire request |
| Pool acquire timeout | Limits time waiting for an idle connection in the pool | Increasing the pool size indefinitely when queuing appears |
| Response/read timeout | Limits time waiting for data/response per connector semantics | Confusing it with an end-to-end deadline |
| Total deadline / reactive timeout | Limits the time budget of the entire call or processing chain | Configuring only one layer and assuming others stay synchronized |

Example policy: connect max 500 ms, pool wait max 200 ms, response read max 2 s, and business budget max 3 s. **These numbers are illustrative only**; measure actual downstream p95/p99 and SLOs before choosing values.

`RestClient` and `RestTemplate` receive timeouts from `ClientHttpRequestFactory` or appropriate builder/auto-configuration settings. `WebClient` receives network timeouts from its connector (such as Reactor Netty `HttpClient`), whereas Reactor's `timeout` operator applies to the publisher. Option names and exact expiration triggers differ across transports; test using a mock server with controlled delays.

### 8.3 Retries Are Safe Only Under Conditions

Retries should generally be considered only for **potentially transient errors**, such as connection failures, gateway 502/503/504, or 429 when the server explicitly allows retrying. Conversely, 400/401/403 or validation errors should almost never be retried automatically.

Retry design must clarify:

1. **Idempotency:** GET is normally semantically idempotent; resource-creating POSTs are not inherently safe to replay. For transaction-creating operations, use `Idempotency-Key` or server-side deduplication where supported by the contract.
2. **Attempt limit:** "2 retries" means at most **3 total sends**; do not confuse it with 2 total attempts.
3. **Backoff, jitter, and Retry-After:** back off gradually to avoid traffic spikes; for 429/503 carrying `Retry-After`, apply a compliant policy.
4. **Total budget:** per-attempt timeouts plus retry delays must not exceed the business deadline.
5. **Request body characteristics:** streamed or single-use publisher bodies may not be replayable; verify replayability.

The example **only illustrates Reactor-layer retries**; `isTransientFailure` must be carefully implemented to select appropriate failures rather than retrying every exception:

```java
Mono<BookDto> result = catalogWebClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(1))
            .jitter(0.5)
            .filter(this::isTransientFailure)
    );
```

This snippet can attempt up to 3 sends; `retryWhen` **does not classify HTTP statuses by business policy on its own**. If there is an overall deadline, place and test the `timeout` operator in the chain in accordance with the intended budget. Client, API gateway, and service-mesh retries operating simultaneously can multiply total sends unexpectedly.

### 8.4 Connection Pooling and Concurrency Limits

Every network call typically incurs DNS, TCP, TLS, and socket resource costs. Reusable clients should be **managed at the application lifecycle** instead of being instantiated per request. Pool and keep-alive settings depend on the HTTP transport:

- With `RestTemplate`/`RestClient`, `ClientHttpRequestFactory` selects the sending mechanism; if pooling is needed, use a suitable transport (such as Apache HttpComponents) and configure total/per-host limits.
- With `WebClient` on Reactor Netty, `ConnectionProvider` manages connection counts, wait queues, and acquisition time; the connector also holds other network timeouts.
- Too small a pool builds queues and burns deadlines; too large a pool can overload downstream services. Concurrency limits, rate limiting, and bulkheads must align with pool sizing.

Do not benchmark a single request and declare one client "faster." Measure throughput, p95/p99 latency, open sockets, pool-wait counts, timeout rates, and CPU under representative load.

### 8.5 Consistent Response Handling and Error Mapping

A well-designed HTTP adapter should return **domain-meaningful errors** rather than exposing every Spring exception class to business layers. Minimum grouping:

| Event | Typical Case | Suggested Action |
|---|---|---|
| 2xx | Valid JSON; 204 without body | Decode into expected type; handle empty bodies intentionally |
| 3xx | Redirect from upstream | Decide whether to follow redirects and restrict hosts |
| 400/422 | Invalid request | Fix input/contract; do not retry blindly |
| 401/403 | Missing auth / insufficient permissions | Inspect token/permissions; avoid infinite loops |
| 404 | Resource not found | Map to "not found" if business semantics define it that way |
| 409 | State conflict | Decide according to business rules |
| 429 | Upstream rate limiting | Back off, respect `Retry-After` and remaining budget |
| 502/503/504 | Gateway / transient errors | Bounded retry possible if safe |
| Timeout/DNS/TLS/reset | Incomplete or missing HTTP response | Distinguish network errors from HTTP errors; watch for uncertain server processing state |
| Decode/contract error | Malformed JSON schema, unexpected content type | Alert on contract drift; do not retry by default |

At the client layer, **a response timeout does not prove the server has not processed the request**. This is why write operations require idempotency or reconciliation before automatic retries.

## 9. Choosing by Real-World Scenario

| Scenario | Starting Choice | Why |
|---|---|---|
| Spring MVC app calling a few REST APIs in synchronous flows | `RestClient` | Clean, simple API matching existing execution style |
| Service already using `RestTemplate` with stable interceptors/tests | Keep `RestTemplate`; migrate as needed | Avoid unnecessary churn |
| WebFlux app with end-to-end `Mono`/`Flux` flows | `WebClient` | Avoids blocking threads on I/O; supports streaming and publisher composition |
| SSE APIs or multi-event progressive streams | `WebClient` | Consumes `Flux` incrementally |
| Many endpoints on one upstream needing a clear contract | HTTP interface + `RestClient` or `WebClient` | Interface isolates API descriptions from business logic |
| Project standardized on Spring Cloud OpenFeign | Evaluate OpenFeign against the existing platform | Leverages proven configuration and compatibility |
| Plain Java app without Spring | Consider JDK `java.net.http.HttpClient` | Avoid pulling in Spring just for HTTP calls; JDK API supports sync and `sendAsync` |

Do not treat this table as an absolute hierarchy. Business load, team maturity, incident traceability, and consistency with existing architecture matter more than syntax preference.

### Client Selection Examples for Three Services

**Service A — Order Management (Spring MVC).** When a user views an order, the backend fetches shipping and inventory records, each returning small JSON payloads; the team writes synchronous code. Use one `RestClient` bean per upstream, configure connect/read timeouts, map 404 and 503, and define a bounded GET retry policy. If the endpoint count grows, layer an HTTP interface over `RestClient`.

**Service B — Real-Time Activity Aggregator (Spring WebFlux).** An endpoint reads multiple sources and streams events to the UI. Use `WebClient`, return `Flux`/`Mono` end-to-end, bound concurrency, ensure no blocking DB/SDK calls run on the event loop, and verify backpressure.

**Service C — Mature System Already Using `RestTemplate`.** It has dozens of integration tests and standardized logging, auth, and retry interceptors. Without clear performance or maintenance issues, keep the proven calls intact; for new endpoints, consider `RestClient` while standardizing shared metrics and error handling.

## 10. Testing: Test Network Behavior, Not Just Method Mocks

Unit tests that only mock `CatalogApi.findById()` prove that business logic handles results—they **do not prove the HTTP client actually sends valid requests**. Adapter tests or component tests with an HTTP stub server are needed:

| Scenario | What to Verify |
|---|---|
| 200 + valid JSON | HTTP method, URI encoding, headers, and deserialization are correct |
| 204 no body | No false errors when a response legitimately has no content |
| 404/409/422 | Mapped to declared domain errors |
| 401/403 | Correct token/headers, no secret leaks, no infinite retries |
| 429 + `Retry-After` | Retries only when policy permits; stays within deadline |
| 502/503 then 200 | Correct attempt count, appropriate backoff, retries recorded in metrics |
| TCP connection refused / DNS failure | Handles errors without an HTTP status |
| Server stalls, hangs, or trickles partial data | Distinguishes connect/read/total timeouts |
| Connection dropped mid-send/receive | Exception behavior and retry idempotency |
| Malformed JSON schema / content type | Reports contract conversion failure rather than swallowing errors |
| High concurrent load | Pool acquisition, tail latency, downstream limits, and cancellation |

**Suggested tools:**

- `MockRestServiceServer` can verify requests made via `RestTemplate` or `RestClient.Builder` (depending on the Spring API used); well-suited for client-layer request/response verification.
- WireMock or MockWebServer simulates real HTTP, delays, and various network faults, making them particularly useful for `WebClient` and declarative interfaces.
- `WebTestClient` is primarily for testing **HTTP server endpoints** (especially WebFlux) and should not be assumed a replacement for an HTTP stub server when testing outbound `WebClient` calls.

Conceptual test example with `RestClient.Builder`:

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

RestClient client = builder.build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"HTTP Client\"}",
        MediaType.APPLICATION_JSON
    ));

BookDto actual = client.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

assertEquals("b-42", actual.id());
server.verify();
```

This snippet omits imports and test framework setup. To test socket timeouts or connection resets, use a network-level mock server; in-memory mocked responses cannot fully represent real network failures.

## 11. Common Design Mistakes

1. **Picking WebClient only because it seems "more modern."** If the pipeline remains blocking, non-blocking benefits never materialize while Reactor learning and debugging costs rise.
2. **Creating a new HTTP client or connection pool per request.** Loses reuse and makes resource control difficult.
3. **Omitting timeouts or confusing wait stages.** A single call can hold resources indefinitely or retry past the SLO.
4. **Retrying every exception, including POST and 4xx.** Can duplicate writes or amplify upstream overload.
5. **Hiding errors with `catch (Exception) { return null; }`.** Erases status context, root cause, and observability.
6. **Believing declarative interfaces solve resilience automatically.** Annotations describe the contract; retries, pools, TLS, tokens, and metrics still need explicit policies.
7. **Using raw URLs, user IDs, or request IDs as metric labels.** Causes cardinality explosions; prefer route templates and bounded label sets.
8. **Logging full bodies and headers in production.** Risks exposing sensitive data and inflates storage costs.

## 12. Decision Checklist

Before finalizing an HTTP client library, answer in order:

- Is the current application running blocking Spring MVC, reactive WebFlux, or plain Java?
- Is concurrent streaming/fan-out required, or standard JSON request/response?
- Are multiple endpoint interfaces needed for shared contracts and easy mocking?
- Are the Spring Framework, Spring Boot, Spring Cloud, and connector versions compatible?
- What is the business deadline; have connect, pool acquire, and response timeouts been set and tested?
- Which errors are retried, up to how many attempts, and are write requests idempotent?
- Which layer manages connection pooling, concurrency limits, TLS, auth, and secret redaction?
- Do logs, metrics, and traces distinguish HTTP 5xx, timeouts, and DNS/TLS failures?
- Have HTTP stub tests simulated 4xx/5xx, delays, dropped connections, and schema mismatches?

**Rule of thumb:** `RestTemplate` primarily serves existing synchronous code; `RestClient` is a solid starting point for **new synchronous** Spring code; `WebClient` fits **non-blocking/streaming**; declarative clients are a way to **define contracts** and must be paired with an appropriate transport. Reliability stems from designing timeouts, retries, connection pooling, authentication, observability, and testing—not from a library's name alone.

## 13. Self-Check Questions

1. A Spring MVC service calls 4 JSON APIs sequentially without Reactor. State two reasons to pick `RestClient` and one case to keep `RestTemplate`.
2. Why is an `@HttpExchange` interface returning `BookDto` via `RestClientAdapter` not a non-blocking client? What must change when switching to `WebClientAdapter`?
3. A server returns 503 after successfully creating an order. What conditions must be checked before retrying?
4. With 300 concurrent requests and a pool of only 20 connections, what can happen even when the connect timeout is set low?
5. Design a test distinguishing HTTP 504, a read timeout, and a dropped connection; explain why all three cannot be collapsed into a single "server error" message.

## 14. Terminology and Primary Reference Documentation

- **Spring Framework — REST Clients:** `RestClient`, `RestTemplate`, `WebClient`, and HTTP Service Interfaces. Docs: https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — HTTP Interface:** `@HttpExchange`, adapters, and `HttpServiceProxyFactory`. Docs: https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface
- **Spring Framework — WebClient:** using `retrieve`, `exchangeToMono`, filters, and connector configuration. Docs: https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Project Reactor:** `Mono`, `Flux`, `Retry`, `timeout`, scheduling, and backpressure. Docs: https://projectreactor.io/docs/core/release/reference/
- **Spring Cloud OpenFeign:** separate declarative API requiring compatibility with the Spring Cloud release train. Docs: https://docs.spring.io/spring-cloud-openfeign/reference/

These URLs serve as starting points for checking API details matching your project's versions. Code snippets in this lesson illustrate concepts and require adding imports, DTOs, exceptions, authentication, and transport configuration before production deployment.
