# WebTestClient for Testing Reactive APIs

## 1. Why Does WebFlux Need Testing for Both HTTP Contracts *and* Data Streams?

Reactor unit tests alone do not guarantee a REST API is right: clients also observe **URIs, methods, statuses, headers, JSON, permissions, and events over time**. Binding, serialization, or security filter bugs can sit outside service tests.

`WebTestClient` belongs to Spring Test and is used to **send requests and assert HTTP responses**, from finite JSON payloads to long-lived SSE streams; it offers mock modes without opening sockets as well as real-server HTTP modes.

~~~text
  WebTestClient
       |
       +-- bindToController(...)        --> mock server, small controller
       +-- bindToApplicationContext(...) --> mock server, WebFlux context
       +-- bindToServer().baseUrl(...)  --> real HTTP server

  HTTP status/header/body/stream   +   Reactor StepVerifier
             |                                |
       client-side contract           signals / completion / cancellation
~~~

This lesson belongs to the **Spring WebFlux** chapter of **INTEGRATION_API_REST**, applying REST resource/URI/method/status design and data contracts, pagination, caching, idempotency, and security. The focus is on **API testing**, not re-teaching Reactor.

You will use `@WebFluxTest`/`@SpringBootTest` to verify JSON/Problem Details, security, SSE, timeouts, and subscription cancellation while avoiding overly weak assertions or misplaced `block()` calls.

## 2. How Far Does `WebTestClient` Actually Run?

| Client Creation | Scope | When to Use | Limitations |
|---|---|---|---|
| `WebTestClient.bindToController(controller)` | Controller + minimal WebFlux infrastructure | Binding, serializer, status of one handler | Does not include full app filters, security, or config |
| `WebTestClient.bindToRouterFunction(router)` | Functional routing with target handlers | Checking `RouterFunction`, predicates, handlers | Only includes filters/codecs registered for the test |
| `WebTestClient.bindToApplicationContext(context)` | WebFlux `ApplicationContext`, mock request/response | Mappings, advice, converters, and context filters | No socket opened; does not test network/server settings |
| `@WebFluxTest` + injected `WebTestClient` | MVC-like WebFlux slice (controller-focused) | Fast tests for controllers + JSON + advice + configured security | Services/repositories usually mocked; does not replace integration tests |
| `bindToServer()` or `@SpringBootTest(RANDOM_PORT)` | Real HTTP server | Filters, realistic proxy-like behavior, serialization, full security | Slower; data/ports/dependencies need isolation |

**Distinction:** `WebTestClient` is not limited to WebFlux controllers—it can test any HTTP server via `bindToServer`. Conversely, `@WebMvcTest` and `MockMvc` are **Spring MVC** tools and should not be swapped with `@WebFluxTest` just to "keep old tests unchanged" after switching stacks.

### 2.1. Maven/Gradle for Examples

Examples use **Java 17+, Spring Boot 3.x, WebFlux**, with dependency versions managed by the Boot BOM:

~~~xml
<!-- Dependency snippet in pom.xml with Spring Boot parent/BOM -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

~~~groovy
// build.gradle (versions managed by Spring Boot dependency management)
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

For JWT, add `spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server`. Mock-token tests **do not replace** runtime JWT verification.

### 2.2. Anatomy of an HTTP Test

~~~java
client.get()
    .uri("/v1/orders/o-42")
    .accept(MediaType.APPLICATION_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectHeader().contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
    .expectBody()
    .jsonPath("$.id").isEqualTo("o-42");
~~~

`exchange()` executes the request. Never stop at `isOk()`: broken schemas, headers, or wrong-tenant data can still return 200.

## 3. Sample Application: Querying Orders and SSE Event Streams

Suppose an API exposes three endpoints:

~~~http
GET /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json

GET /v1/orders?status=SUBMITTED&limit=20 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json

GET /v1/orders/events HTTP/1.1
Authorization: Bearer <access-token>
Accept: text/event-stream
~~~

When reading details, if the order exists and the caller is authorized, the API returns `200` with JSON. When reading collections, `Flux<OrderView>` is encoded as a JSON array for `application/json`. When subscribing to events, the API emits `text/event-stream`, which may **never terminate on its own**.

### 3.1. DTOs and Reactive Service

~~~java
record OrderView(String id, String status, int itemCount) {}
record OrderEvent(String orderId, String newStatus) {}

interface OrderQueryService {
    Mono<OrderView> findVisible(String actorId, String orderId);
    Flux<OrderView> findVisible(String actorId, String status, int limit);
    Flux<OrderEvent> eventsVisibleTo(String actorId);
}
~~~

`actorId` must come from the authenticated principal, never `?actorId=...`. The service/repository must filter by tenant/owner; `Mono.empty()` from a scoped lookup can map to a neutral 404.

### 3.2. Annotated WebFlux Controller

~~~java
@RestController
@RequestMapping("/v1/orders")
class ReactiveOrderController {
    private final OrderQueryService service;

    ReactiveOrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    Mono<ResponseEntity<OrderView>> get(
            @PathVariable String orderId,
            @AuthenticationPrincipal Jwt jwt) {
        return service.findVisible(jwt.getSubject(), orderId)
            .map(ResponseEntity::ok)
            .switchIfEmpty(Mono.just(ResponseEntity.notFound().build()));
    }

    @GetMapping
    Flux<OrderView> list(
            @RequestParam(name = "status", required = false) String status,
            @RequestParam(name = "limit", defaultValue = "20") int limit,
            @AuthenticationPrincipal Jwt jwt) {
        if (limit < 1 || limit > 100) {
            throw new InvalidLimitException();
        }
        return service.findVisible(jwt.getSubject(), status, limit);
    }

    @GetMapping(path = "/events",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<OrderEvent>> events(
            @AuthenticationPrincipal Jwt jwt) {
        return service.eventsVisibleTo(jwt.getSubject())
            .map(event -> ServerSentEvent.<OrderEvent>builder(event)
                .event("order-updated")
                .build());
    }
}
~~~

This code is an **illustrative skeleton**: it needs imports, service/exception implementations, and security; `Jwt` must be verified by the resource server. Never pass a fake `Authorization` header in a test without security filters and conclude authentication works.

Invalid `limit` -> 400; resource absent -> 404; `Flux.empty()` for collections -> **200 with `[]`**; SSE must handle connection cancellation. Access control is covered separately in Section 9.

## 4. Level 1: `bindToController` and `bindToRouterFunction`

These two modes isolate a single controller or functional route from booting the entire application. Tests run over mock WebFlux infrastructure **without opening a real HTTP port**.

### 4.1. Simple Controller Without Security Dependencies

~~~java
@RestController
class GreetingController {
    @GetMapping("/v1/greetings/{name}")
    Mono<Map<String, String>> greet(@PathVariable String name) {
        return Mono.just(Map.of("message", "Hello " + name));
    }
}

class GreetingControllerTest {
    WebTestClient client = WebTestClient
        .bindToController(new GreetingController())
        .configureClient()
        .responseTimeout(Duration.ofSeconds(3))
        .build();

    @Test
    void bindsPathAndSerializesMono() {
        client.get().uri("/v1/greetings/Lan")
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
            .expectBody()
                .jsonPath("$.message").isEqualTo("Hello Lan");
    }
}
~~~

`bindToController` **does not automatically include application security, advice, or custom codecs**. To verify those layers, register them explicitly in the test or bind to an application context.

### 4.2. Functional Routing

WebFlux supports `RouterFunction` alongside annotated controllers. Testing a small route:

~~~java
RouterFunction<ServerResponse> route = RouterFunctions.route(
    RequestPredicates.GET("/v1/health"),
    request -> ServerResponse.ok().bodyValue(Map.of("status", "UP"))
);

WebTestClient client = WebTestClient
    .bindToRouterFunction(route)
    .build();

client.get().uri("/v1/health")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.status").isEqualTo("UP");
~~~

Routes relying on filters or authorization must register them in the test; omitting filters leads to **false passes**.

## 5. Level 2: `@WebFluxTest` for Controllers and HTTP Contracts

`@WebFluxTest` is a **test slice**: it starts the WebFlux components tied to controllers, message converters, validation, and selected web infrastructure, while normally **skipping full repositories/services**. Mock dependencies for deterministic tests. Examples use Spring Boot **3.5.x** with `@MockitoBean` (modern Spring Test); older Boot versions use `@MockBean` accordingly.

### 5.1. Testing GET with a Mocked Principal

~~~java
@WebFluxTest(ReactiveOrderController.class)
@Import(ReactiveApiSecurityConfig.class)
class ReactiveOrderControllerTest {
    @Autowired WebTestClient client;
    @MockitoBean OrderQueryService service;

    @Test
    void getOrderReturnsJsonForAuthenticatedActor() {
        when(service.findVisible("u-17", "o-42"))
            .thenReturn(Mono.just(
                new OrderView("o-42", "SUBMITTED", 2)));

        client.mutateWith(mockJwt().jwt(jwt -> jwt.subject("u-17")))
            .get().uri("/v1/orders/o-42")
            .accept(MediaType.APPLICATION_JSON)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.id").isEqualTo("o-42")
            .jsonPath("$.status").isEqualTo("SUBMITTED")
            .jsonPath("$.itemCount").isEqualTo(2);

        verify(service).findVisible("u-17", "o-42");
    }
}
~~~

`mockJwt()` from `spring-security-test` mocks the reactive request authentication; `ReactiveApiSecurityConfig` is the test config from Section 9. When building a client manually from an application context, apply `.apply(springSecurity())`; **`mockJwt` proves nothing about security** if filters are absent.

### 5.2. 404 Differs from JSON `null`

When the service finds no order within authorized scope:

~~~java
@Test
void invisibleOrderDoesNotLeakItsExistence() {
    when(service.findVisible("u-17", "o-foreign"))
        .thenReturn(Mono.empty());

    client.mutateWith(mockJwt().jwt(jwt -> jwt.subject("u-17")))
        .get().uri("/v1/orders/o-foreign")
        .exchange()
        .expectStatus().isNotFound()
        .expectBody().isEmpty();
}
~~~

Mocking `Mono.empty()` proves only the 404 mapping. Write service/repository integration tests with two tenants to verify there is no BOLA/IDOR leak.

### 5.3. Collections, Query Binding, and Error Statuses

~~~java
@Test
void listBindsQueryAndSerializesFluxAsArray() {
    when(service.findVisible("u-17", "SUBMITTED", 2))
        .thenReturn(Flux.just(
            new OrderView("o-1", "SUBMITTED", 1),
            new OrderView("o-2", "SUBMITTED", 3)));

    client.mutateWith(mockJwt().jwt(jwt -> jwt.subject("u-17")))
        .get()
        .uri(uri -> uri.path("/v1/orders")
            .queryParam("status", "SUBMITTED")
            .queryParam("limit", 2)
            .build())
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$[0].id").isEqualTo("o-1")
        .jsonPath("$[1].id").isEqualTo("o-2")
        .jsonPath("$.length()").isEqualTo(2);

    verify(service).findVisible("u-17", "SUBMITTED", 2);
}
~~~

If JSONPath `$.length()` is unsupported, use `expectBodyList(OrderView.class).hasSize(2)`. Assert item order only if the contract guarantees sorting; pagination needs deterministic sorting and cursor tests.

~~~text
GET /v1/orders?limit=abc
→ Spring WebFlux fails to convert "abc" to int
→ 400 Bad Request; service is not called
~~~

Conversion failure test:

~~~java
@Test
void invalidLimitIsRejectedBeforeService() {
    client.mutateWith(mockJwt())
        .get().uri("/v1/orders?limit=abc")
        .exchange()
        .expectStatus().isBadRequest();

    verifyNoInteractions(service);
}
~~~

If `@ControllerAdvice` maps `InvalidLimitException` to 400 with Problem Details, `@Import` the advice into the test slice; test binding errors (`limit=abc`) separately from domain validation (`limit=1000`). Never silently accept framework default error bodies if your contract publishes a custom error schema.

## 6. Level 3: `bindToApplicationContext` and Real Servers

### 6.1. `bindToApplicationContext`

When you want WebFlux context codecs, filters, exception handlers, and bean wiring without opening a port:

~~~java
@Autowired ApplicationContext context;

WebTestClient client = WebTestClient
    .bindToApplicationContext(context)
    .apply(springSecurity()) // Spring Security Test configurer
    .configureClient()
    .responseTimeout(Duration.ofSeconds(4))
    .build();
~~~

`.apply(springSecurity())` requires WebFlux security config in the context. Slice tests are fast but may omit other filters/beans; for full configuration, use `@SpringBootTest`.

### 6.2. `SpringBootTest` with `RANDOM_PORT`

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ReactiveOrderHttpIT {
    @Autowired WebTestClient client;

    @Test
    void unauthenticatedRequestIsRejected() {
        client.get().uri("/v1/orders/o-42")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

On compatible WebFlux setups, `@AutoConfigureWebTestClient` injects a client bound to the test server; check host/port and autoconfiguration for your **exact Spring Boot version** if customizing network tests. In **RANDOM_PORT** mode, requests hit a real HTTP server, so `mockJwt()` (meant for mock servers) does not represent a signed HTTP request. To test 200/403 on a real server, supply valid bearer tokens for your test resource server or use a controlled test auth issuer; never place production tokens in tests.

Real-server tests should use isolated dependencies: test databases, fake brokers, lifecycle-managed containers, or contract stubs as appropriate. If repositories/infrastructure are not ready, use `@WebFluxTest` for controllers and separate persistence integration tests rather than forcing full HTTP tests with unbootable external dependencies.

## 7. Testing Error Responses and Problem Details

Spring WebFlux has different input-handling paths from Spring MVC Servlet. For example:

- `@RequestParam int limit` with `limit=abc` may throw `ServerWebInputException` on conversion failure.
- `@Valid @RequestBody Mono<CreateOrderRequest>` with invalid data may throw `WebExchangeBindException`.
- Malformed JSON can trigger decoder/message-reading errors in the `ServerWebInputException` hierarchy.
- Application-defined domain errors such as `InvalidLimitException` or `OrderConflictException` must be mapped by appropriate handlers.

**Never copy Spring MVC's exception list verbatim into WebFlux** assuming every test hits the same handler. The status may still be HTTP 400, yet the cause and handling path differ; assert **status, content type, and application error code**, never framework-internal messages.

### 7.1. Advice Returning Structured HTTP Errors

~~~java
@RestControllerAdvice
class ReactiveApiErrors {
    @ExceptionHandler(InvalidLimitException.class)
    ResponseEntity<ProblemDetail> invalidLimit() {
        ProblemDetail detail = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "limit must be between 1 and 100.");
        detail.setType(URI.create(
            "https://api.example.com/problems/invalid-limit"));
        detail.setProperty("code", "INVALID_LIMIT");

        return ResponseEntity.badRequest()
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(detail);
    }
}
~~~

This is a minimal handler that **does not yet** cover all binding, decoder, or security errors. In `@WebFluxTest`, register the advice (if the slice does not pick it up automatically) so responses match production; in `bindToController`, pass `.controllerAdvice(new ReactiveApiErrors())` on the builder. Applications requiring consistent Problem Details also need handlers and configuration for Spring Security.

### 7.2. Asserting Status, Content Type, and Error Code

~~~java
@Test
void outOfRangeLimitReturnsProblemDetail() {
    client.mutateWith(mockJwt())
        .get().uri("/v1/orders?limit=1000")
        .exchange()
        .expectStatus().isBadRequest()
        .expectHeader()
            .contentTypeCompatibleWith(
                MediaType.parseMediaType("application/problem+json"))
        .expectBody()
        .jsonPath("$.status").isEqualTo(400)
        .jsonPath("$.code").isEqualTo("INVALID_LIMIT");

    verifyNoInteractions(service);
}
~~~

For business errors with valid payloads—such as `POST /v1/orders` on an already-checked-out cart—assert `409 Conflict` with code `ORDER_ALREADY_SUBMITTED`; if the client sends a stale `If-Match`, assert `412 Precondition Failed` per HTTP preconditions rather than substituting 409 arbitrarily. Correct enforcement must verify **no side effects occurred**, not just that the JSON body looks like an error.

## 8. SSE Streams: Use `StepVerifier` Instead of Waiting for Body Completion

With SSE, responses carry `Content-Type: text/event-stream` and may emit infinitely. Calling `expectBodyList(...).hasSize(n)` to wait for stream completion will **hang** if the publisher never completes. Obtain `FluxExchangeResult<T>` and assert key signals using `StepVerifier` with an explicit **timeout** and **cancellation**.

### 8.1. Sample Event Stream

Suppose the service emits one event and keeps the connection open waiting for future events:

~~~java
when(service.eventsVisibleTo("u-17"))
    .thenReturn(Flux.just(new OrderEvent("o-42", "PAID"))
        .concatWith(Flux.never()));
~~~

### 8.2. Testing Events, Payloads, and Explicit Subscription Cancellation

~~~java
@Test
void sseSendsExpectedEventAndCanBeCancelled() {
    when(service.eventsVisibleTo("u-17"))
        .thenReturn(Flux.just(new OrderEvent("o-42", "PAID"))
            .concatWith(Flux.never()));

    FluxExchangeResult<ServerSentEvent<OrderEvent>> result =
        client.mutateWith(mockJwt().jwt(jwt -> jwt.subject("u-17")))
            .get().uri("/v1/orders/events")
            .accept(MediaType.TEXT_EVENT_STREAM)
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .contentTypeCompatibleWith(MediaType.TEXT_EVENT_STREAM)
            .returnResult(
                new ParameterizedTypeReference<ServerSentEvent<OrderEvent>>() {}
            );

    StepVerifier.create(result.getResponseBody())
        .assertNext(event -> {
            assertEquals("order-updated", event.event());
            assertEquals("o-42", event.data().orderId());
            assertEquals("PAID", event.data().newStatus());
        })
        .thenCancel()
        .verify(Duration.ofSeconds(5));
}
~~~

Here `ServerSentEvent<OrderEvent>` captures `event` metadata and `data`. Match codec/JSON configs between test and production; if the app emits plain `data:...` strings, test with the matching type rather than forcing an object type. `returnResult(...)` **does not require the stream to complete**; `StepVerifier` reads the first item and explicitly cancels.

### 8.3. Testing Cancellation Reaching Upstream

~~~java
AtomicBoolean cancelled = new AtomicBoolean();
Flux<OrderEvent> source = Flux
    .just(new OrderEvent("o-42", "PAID"))
    .concatWith(Flux.never())
    .doOnCancel(() -> cancelled.set(true));

when(service.eventsVisibleTo("u-17")).thenReturn(source);
// Execute the SSE request and StepVerifier.thenCancel() as above.
// After verify, assertTrue(cancelled.get()) once the test observes
// cancellation reaching upstream in a controlled setup.
~~~

Cancellation tests prove the server does not hold subscriptions forever after clients depart; in real network environments, also verify subscription cleanup under TCP disconnects, proxy timeouts, and shutdowns. If the endpoint emits heartbeats, tests should allow valid heartbeats while still asserting business event ordering.

### 8.4. Timeouts and Backpressure

`WebTestClient`'s `responseTimeout` avoids hanging while waiting for the response; `StepVerifier.verify(Duration)` avoids hanging while waiting for subsequent signals. **These two timeouts mean different things**. Reactive Streams uses demand/backpressure at the publisher layer, whereas SSE runs over HTTP with buffering and flushing; a `request(1)` unit test does not prove proxies or mobile clients cannot suffer buffer bloat.

To test delayed sequences, `StepVerifier.withVirtualTime(...)` is helpful **at the pure-Reactor publisher/service level**:

~~~java
StepVerifier.withVirtualTime(
        () -> Flux.interval(Duration.ofHours(1)).take(2))
    .expectSubscription()
    .thenAwait(Duration.ofHours(2))
    .expectNext(0L, 1L)
    .verifyComplete();
~~~

Create the publisher **inside the supplier** so the virtual scheduler takes effect. Never assume virtual time can fast-forward **real HTTP sockets, databases, or external servers**; HTTP streaming with `WebTestClient` requires bounded real-time timeouts and controllable clocks inside schedule-owning components if needed.

## 9. Security: Testing Filters, Permissions, and Tenant Isolation

An HTTP test returning `200` does not prove permissions were enforced. In reactive apps, Spring Security uses `SecurityWebFilterChain`; test configs must include the actual filters under test. A **minimal configuration for slice tests**:

~~~java
@Configuration
@EnableWebFluxSecurity
class ReactiveApiSecurityConfig {
    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/v1/orders/**").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

This configuration only requires authentication on order paths and **does not yet define a JWT decoder or granular authorities**, so it is only an example allowing `mockJwt()` to exercise filters. Production needs resource-server JWT verification, audience/issuer validation, read/write permissions, and tenant isolation; never replace real security with minimal test configs.

### 9.1. Essential Test Cases

- **401:** unauthenticated request to a protected endpoint. When resource-server support is active in integration tests, also test empty, expired, and tampered-signature tokens.
- **403:** valid principal lacking the policy authority; test `hasAuthority("SCOPE_orders.write")` on write endpoints or method security. Never mock the service to return 403 while skipping filter/authorization checks.
- **Neutral 404:** resources belonging to another tenant must never be disclosed; verify JSON/body leaks no IDs, tenants, or out-of-scope states.
- **200:** authorized actor reads the right resource; ensure the server returns only that actor/tenant's data.

`mockJwt()` injects a principal into Spring Security Test's **mock request** without verifying tokens with public keys. To verify **runtime JWT handling**, run real HTTP tests or filter integration tests with a controlled `ReactiveJwtDecoder`; never use production tokens. Cookie/session auth tests must also verify CSRF on `POST`/`PATCH`/`DELETE`—never disable CSRF merely because WebFlux is reactive.

## 10. Being Truly Reactive: Subscriptions, Blocking, and Late Errors

### 10.1. Controllers Should Not Call `block()`

Wrong:

~~~java
@GetMapping("/v1/orders/{id}")
OrderView get(@PathVariable String id) {
    return service.findById(id).block(); // May block the event loop.
}
~~~

Right: return `Mono<OrderView>` or `Mono<ResponseEntity<OrderView>>` so WebFlux subscribes and writes the response reactively. `WebTestClient` status/body tests verify output, yet **do not automatically prove** repository calls are non-blocking. To catch blocking on reactive threads, add `BlockHound` in compatible test environments, measure event-loop latency, and run integration tests under realistic load; never infer performance from a 200 unit test.

### 10.2. Do Not Hide Errors Occurring After HTTP Response Commit

With streaming responses, the server may have sent `200 OK` before the publisher errors. Once headers are committed, status cannot reliably be changed to 500. Stream tests must assert **onError**, event ordering, cleanup, and explicit retry/notification policies; for SSE, emit a contracted error event rather than assuming the final HTTP status reflects the whole outcome.

`StepVerifier` at the service layer tests `onNext`, `onError`, `onComplete`, and cancellation. `WebTestClient` at the HTTP layer tests encoding, headers, security, and what clients actually receive. **Combine both layers**; neither completely replaces the other.

## 11. Minimum Test Matrix

| Case | Request / Scenario | Key Assertion |
|---|---|---|
| W01 | GET valid order | `200` + accurate JSON schema/ID/status |
| W02 | GET missing or hidden order | `404`, no metadata leaked |
| W03 | GET collection with `status`/`limit` | Proper query binding, JSON array, bounds/format |
| W04 | Query `limit=abc` | `400` conversion failure, service not invoked |
| W05 | `limit=1000` | `400` Problem Details and error code |
| W06 | Protected resource without credentials | `401` via security chain |
| W07 | Principal missing authority | `403` (test both filter and policy) |
| W08 | Tenant B principal requests Tenant A order | Cannot read A's data; no ID leaked |
| W09 | GET SSE receives valid event | `text/event-stream` + decoded event/data |
| W10 | Non-terminating SSE | Test takes needed events then `thenCancel` with timeout |
| W11 | SSE publisher errors after an event | Assert error signal; do not expect committed status to change |
| W12 | Client timeout/disconnect | Upstream cancelled or cleaned up per contract |
| W13 | Service `Mono.empty()` vs. `Flux.empty()` | Detail 404; collection 200 + empty array |
| W14 | Idempotent POST/retry if supported | Single side effect; status/body per contract |

**Security and concurrency tests require real data at the appropriate layer.** Mocking controllers proves only HTTP mapping against mock outcomes; repository/service tests must verify tenant-scoped queries, optimistic locks, transactions, and business invariants. Test concurrency against a production-like database rather than extrapolating from `Flux.just(...)`.

## 12. Practice Exercise and Checklist

**Problem:** Build the API:

~~~text
GET /v1/jobs/{id}          -> Mono<JobView>
GET /v1/jobs/{id}/events   -> Flux<ServerSentEvent<JobEvent>>
~~~

Jobs belong to the creator's tenant. The status endpoint returns 404 when absent; SSE emits heartbeats and may run indefinitely. Select the test levels and list the required assertions.

**Suggested Solution:** Use `@WebFluxTest` + `@MockitoBean` to verify `200` GET, job JSON, and `404` on `Mono.empty()`; include `mockJwt()` in the mock security chain to verify principal handling, while testing tenant isolation with a real service/repository. For SSE, use `WebTestClient` accepting `text/event-stream`, `returnResult(ParameterizedTypeReference<ServerSentEvent<JobEvent>>)`, and `StepVerifier` to assert events, heartbeats, and `thenCancel().verify(Duration...)`. Add tests for 401/403, disconnects, and stream errors. Use `@SpringBootTest(RANDOM_PORT)` to verify security/codecs over real HTTP; never use virtual time to simulate sockets.

**Pre-merge Checklist:**

- [ ] Selected the right mode (`bindToController`, `@WebFluxTest`, `bindToApplicationContext`, or `RANDOM_PORT`) for the boundary under test.
- [ ] Asserted **status, headers, and JSON fields/schema**, not just `isOk()`.
- [ ] Verified `Mono.empty()`/`Flux.empty()` mappings and explicit binding/domain errors.
- [ ] SSE tests enforce **timeouts and cancellation**, never waiting for an infinite stream to end.
- [ ] Security filters attached in tests; includes 401/403/cross-tenant cases beyond `mockJwt()`.
- [ ] Tested blocking, late errors, and cancellation at the appropriate reactive layer.
- [ ] Deterministic results, isolated per-test data/mocks, no arbitrary sleeps.
- [ ] OpenAPI matches runtime paths, statuses, authorization, and media types.

**References:** [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html), [Spring WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html), [Spring Boot — Testing](https://docs.spring.io/spring-boot/reference/testing/index.html), [Spring Security — Reactive testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html), [Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html).

**Conclusion:** `WebTestClient` tests **reactive APIs from the HTTP perspective**, whereas `StepVerifier` tests **Publisher signals**. Picking the right test scope, verifying status/body/security, and actively managing infinite streams catches both REST contract regressions and streaming bugs that simple service tests easily miss.
