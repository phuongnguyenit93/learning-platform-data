# Retries, Backoff, and Actual Call Counts

## 1. The Problem: How Many HTTP Requests Does "Retry Three Times" Mean?

An Order Service calls Inventory over HTTP to reserve stock. On the first call, Inventory returns `503 Service Unavailable`; the next also returns 503; the following call returns `201 Created`. A unit test confirms `InventoryClient.reserve()` was called once, yet Inventory logs record **three HTTP requests**. Another developer configures `maxAttempts=3` and describes it as "retrying three times," when in reality there is **one initial call + two retries**. In CI, this confusion causes flaky tests, stretches latency, and can create two reservations if each attempt generates a new idempotency key.

In module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, we learn integration testing across APIs, services, databases, messaging, and external dependencies using **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation**. This lesson in the **HTTP Clients and External Services** chapter focuses on **retries, backoff, and actual call counts**: checking not only the final outcome, but also verifying **how many HTTP attempts crossed the network, when they happened, with what headers/body/key, and what side effects they left behind**.

After this lesson, you will be able to:

- Distinguish **logical calls**, **attempts**, **retries**, **subscriptions**, **redirects**, and **physical HTTP requests**.
- Configure and test `maxAttempts`, `maxRetries`, fixed/exponential backoff, jitter, and `Retry-After`.
- Classify HTTP 4xx/5xx and DNS/TCP/TLS/timeout errors according to the client's real retry policy.
- Use WireMock/MockWebServer on a real port to count requests actually received by the server, rather than just `verify(mockClient).call()`.
- Write tests for `WebClient` with Reactor `Retry`, `RestClient` with Spring Retry, and retry layers managed by other frameworks.
- Prove **idempotency** across multiple attempts and reconcile side effects in PostgreSQL/Kafka/Inventory.
- Diagnose retry storms, nested retries, context caching, timeouts, and leftover CI state.

**Testing rule:** a trustworthy retry test must establish upfront **which connection path is real**, **at which boundary calls are counted**, and **the final business outcome**. One Java method call does not necessarily equal one HTTP request.

## 2. Running Example: Order → Kafka → Inventory

Suppose the API receives `POST /orders`, creating a `PENDING` order and an outbox row in one PostgreSQL transaction. A publisher sends `order.created` to Kafka. The reservation consumer calls Inventory's `POST /reservations` via WebClient/RestClient:

```mermaid
flowchart LR
    API["Order HTTP API"] --> SVC["OrderService"]
    SVC --> DB[("PostgreSQL: orders + outbox")]
    DB --> PUB["Outbox publisher"]
    PUB --> K[("Kafka broker")]
    K --> CON["ReservationConsumer"]
    CON --> R["HTTP retry policy"]
    R --> HC["WebClient / RestClient"]
    HC --> INV["Inventory service or HTTP stub"]
    CON --> DB
```

Illustrative contract (not a standard applicable to every Inventory service):

| Situation | Request | Response | Order behavior |
| --- | --- | --- | --- |
| Stock available | `POST /reservations` with operation key | `201` + `reservationId` | Transition order to `CONFIRMED` |
| Inventory temporarily overloaded | Same request | `503` | May retry per policy |
| Inventory rate-limited | Same request | `429` with `Retry-After` | Bounded retry if supported by policy |
| Missing SKU or invalid quantity in body | Invalid request | `400` | **Do not** retry validation errors |
| Duplicate operation key | Re-send same key | Previous result or `409` per contract | Do not create two reservations |
| Socket timeout after request reaches provider | Possibly processed | **No complete HTTP response** | Business effect uncertain; needs idempotency/reconciliation |

Example request:

```http
POST /reservations HTTP/1.1
Host: inventory.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-order-42
X-Correlation-ID: it-order-42

{"orderId":"order-42","sku":"BOOK-001","quantity":2}
```

Success response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"reservationId":"res-73","status":"RESERVED"}
```

In tests, Inventory can be replaced by a **WireMock HTTP server on a real listening port** to control the `503→503→201` sequence. That tests HTTP client serialization, request transport, and retries; it **does not prove the production provider implements the real behavior**. For full-flow integration, combine Kafka/PostgreSQL Testcontainers and verify the committed order state after consumer processing.

## 3. Terminology: Attempt, Retry, and Actual Request

To avoid ambiguity in code reviews, use precise terms:

| Term | Definition | What can be counted |
| --- | --- | --- |
| Logical operation | Business intent "reserve stock for order X" | One operation key across attempts |
| Method invocation | Call to `reserve(order)` from service | One invocation may trigger multiple HTTP attempts |
| HTTP attempt | One execution attempt of an HTTP exchange per policy | Can fail before sending all bytes |
| Retry | Additional attempt after a failed attempt | Excludes the initial attempt by standard convention |
| Physical HTTP request | Request that reached the server/proxy and was recorded | Evidenced by request journal/access log |
| Redirect | Client receives 3xx and calls the next URL | Can produce extra requests even when retry policy is inactive |
| Subscription | Activating a reactive `Mono/Flux` | Resubscription may re-execute an HTTP call |
| Broker redelivery | Kafka redelivers an event | Can start a **new logical operation at the consumer** if un-deduplicated |

### 3.1. Max Attempts Differs from Max Retries

Under a typical policy:

\[
\text{Max total attempts} = 1 + \text{Max retries}
\]

| Configuration and semantics | Max total attempts | Max retries |
| --- | ---: | ---: |
| `maxAttempts = 1` | 1 | 0 |
| `maxAttempts = 3` | 3 | 2 |
| Reactor `Retry.max(2)` | 3 subscriptions/attempts *if each subscription makes one HTTP request* | 2 |
| Reactor `Retry.backoff(3,...)` | 4 subscriptions/attempts under the same condition | 3 |

**Important:** Spring Retry's `maxAttempts` normally includes the initial attempt; Reactor's `maxRetries` or `Retry.max(n)` is the number of resubscriptions **after** the initial attempt. These are semantics at the **retry engine** layer. If a subscription fails to reach the server due to a connect failure, the request journal may record **fewer than attempts**. If redirects, auth challenges, proxies, or client libraries perform internal retries, server request counts may **exceed business-layer retries**.

### 3.2. Table of a Three-Response Run

```text
Operation key: reserve-order-42

Attempt 1: POST /reservations -> HTTP 503
    backoff 100 ms
Attempt 2: POST /reservations -> HTTP 503
    backoff 200 ms
Attempt 3: POST /reservations -> HTTP 201

One invocation of ReserveService.reserve(order-42)
Two retries, three HTTP requests received by the Inventory mock server.
```

A test asserting `verify(inventoryClient).reserve(...)` **once** may be completely accurate at the service layer while providing zero evidence of HTTP request count. When policy requires three physical requests, count at the server/proxy or instrument the network adapter by request ID, not merely service method calls.

## 4. When Does Retrying Make Sense?

Retries help survive **transient** failures, yet can worsen outages when errors cannot recover, requests produce non-idempotent side effects, or all clients retry simultaneously.

| Situation | Auto-retry? | Prerequisites |
| --- | --- | --- |
| Transient HTTP 503 | Usually yes, if contract allows | Backoff, attempt limit, idempotency |
| HTTP 502/504 via gateway | Policy-dependent | Awareness that earlier request may have reached provider |
| HTTP 429 rate limit | Possibly | `Retry-After`, clear quota/budget |
| HTTP 500 | Only if classified as transient | Never blindly retry every 500 |
| HTTP 400 malformed body | Usually no | Fix request rather than repeating bad data |
| HTTP 401 expired token | Never retry blindly with same token | Controlled, bounded token refresh |
| HTTP 403 insufficient permissions | No | Fix authorization/configuration |
| HTTP 404 | Usually no | Exception: resource eventually available if contract specifies |
| HTTP 409 | Not by default | May retry separately for optimistic concurrency with re-read/recompute |
| DNS lookup failure | Depends on transient classification | Deadline, endpoint policy; do not mask misconfiguration |
| TCP connection refused | Possibly transient | Backoff; verify host/port are right |
| Read timeout | Server may have processed request | Idempotency/reconciliation mandatory for writes |
| TLS trust/hostname failure | Never retry blindly | Fix certificate, truststore, SAN configuration |
| Invalid JSON response | Not automatically | Contract mismatch can be persistent |

**Retry decisions must rest on contracts and safe repeatability**, not solely HTTP method. `GET` is normally idempotent in HTTP semantics, yet tests still need retry caps and quota awareness. Side-effecting `POST`s can retry safely when the provider properly supports `Idempotency-Key`; merely sending the header does not guarantee the provider actually deduplicates.

### 4.1. "Retry Every Exception" Is a Design Bug

```java
// Anti-pattern: also retries validation/auth/serialization errors.
return callInventory()
    .retryWhen(Retry.max(5));
```

Every exception gets retried without a filter. A deterministic 400 triggers six calls, amplifying load and delaying non-recoverable failures. Classify response/transport errors and filter explicitly; permanent business errors must exit early.

### 4.2. A Late Success Can Be More Dangerous Than a Fast Failure

Suppose Inventory committed a reservation while the response was lost on the network. The client sees a timeout and retries the operation. If the key differs from the first call or the provider does not deduplicate, the second request reserves stock again. Thus **no response** does not mean **the provider never received the request**.

## 5. Retry Policy: Counts, Timing, and Total Limits

A useful retry policy must define at least:

1. **Retryable condition:** which errors/statuses are retried and which are not.
2. **Maximum attempts:** operation-wide limit, including the initial attempt.
3. **Backoff:** how long to wait before each subsequent attempt.
4. **Jitter:** spreading requests when many clients fail simultaneously.
5. **Per-attempt timeout:** how long a single HTTP exchange may wait.
6. **Overall deadline/budget:** how long the entire operation may run.
7. **Idempotency:** keys/side effects when retrying writes.
8. **On-exhaustion behavior:** return a domain error, schedule retry via Kafka, mark `PENDING_RETRY`, or dead-letter per contract.

With fixed delay `d` and total attempts `N`, maximum backoff duration (excluding jitter/timeouts/request processing):

\[
T_{\text{backoff}} = (N-1)\,d
\]

With exponential backoff using initial delay `d_0`, multiplier `m`, and cap `d_{\max}`:

\[
d_i = \min(d_{\max},\,d_0 m^{i-1}),\quad i=1,\ldots,N-1
\]

Approximate total latency:

\[
T_{\text{total}} \approx \sum_{j=1}^{N} T_{\text{attempt},j}
 + \sum_{i=1}^{N-1} d_i
\]

This formula is an **approximation**: connection pools, scheduling, jitter, network queues, server `Retry-After`, and request cancellation can alter actual elapsed time.

### 5.1. Example with maxAttempts=4

Suppose each attempt has a 1-second timeout, exponential delays of 100 ms, 200 ms, 400 ms, and zero jitter:

| Attempt | Hypothetical outcome | Delay before this attempt |
| --- | --- | --- |
| 1 | 503 or timeout | 0 ms |
| 2 | 503 or timeout | 100 ms |
| 3 | 503 or timeout | 200 ms |
| 4 | 503 or timeout | 400 ms |

If all four attempts consume 1 second, the operation can take roughly **4.7 seconds** (excluding overhead), even though the client set a "1-second timeout." `per-attempt timeout` is **not** equivalent to `overall deadline`. Enforce an overall deadline or retry budget so inbound API requests do not stall past their SLA.

### 5.2. When Not to Retry Inline on the HTTP Request Thread?

If the Order flow received `POST /orders` and persisted a durable outbox, it may prefer returning `202 Accepted` and letting a worker retry with stored state/deadline/attempt counts instead of holding the inbound HTTP request for seconds. When using Kafka retries, avoid **HTTP client retry + consumer retry + broker redelivery** multiplying attempts unintentionally.

## 6. Backoff, Jitter, and Retry-After

**Fixed backoff** keeps delays constant. **Exponential backoff** grows delays across retries, usually with a cap. **Jitter** adds randomness to reduce the chance thousands of clients retry at the exact same instant.

```mermaid
flowchart LR
    A["HTTP 503"] --> B{"Retryable and budget remains?"}
    B -->|No| X["Propagate error / durable retry state"]
    B -->|Yes| C["Compute delay: backoff + jitter + Retry-After policy"]
    C --> D["Wait without blocking event loop"]
    D --> E["Send next HTTP attempt"]
    E --> F{"Success?"}
    F -->|Yes| G["Process response + commit business state"]
    F -->|No| B
```

### 6.1. Jitter and Test Stability

In production, jitter helps prevent retry synchronization. In tests, when you want to **assert exact intervals**, use a deterministic policy (jitter=0 or an injectable scheduler/clock). Then write a separate test verifying jitter falls within the **permitted range**, rather than asserting a fixed millisecond number.

Never call `Thread.sleep(...)` on a Reactor Netty event loop for backoff; that blocks I/O threads. With WebClient/Reactor, use `retryWhen(Retry.backoff(...))` or an appropriate scheduler so I/O threads stay non-blocking. With synchronous RestClient, sleeping/backoff on worker threads may fit bounded policies, though it affects thread pools and latency.

### 6.2. `Retry-After` Has Two Common Formats

A server may send:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
```

or:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 21 Oct 2030 07:28:00 GMT
```

`Retry-After` can be integer seconds or an HTTP-date. For HTTP-dates, use accurate clocks and timezones and handle past, invalid, overly large, or deadline-exceeding values. Never assume `Retry.backoff()` or Spring Retry **automatically reads** the `Retry-After` header; typically you must write an adapter/policy that parses the header and decides the delay per contract.

When combining local backoff with server advice, choose a rule like `max(backoff, retryAfter)` or another total-bounded policy. Testing `Retry-After: 3` should not sleep 3 real seconds in every case: separate pure parser/decision unit tests from an HTTP stub test verifying the header is read, then use a controllable scheduler/clock if timing needs testing.

### 6.3. Retry Storms and Client Amplification

Suppose the API gateway retries 2 times, the Order adapter retries 3 times, and the Kafka consumer retries 4 times. When layers nest retries independently, one business operation can generate far more HTTP attempts than expected. With layer attempt totals of 3, 4, and 5, the theoretical upper bound can reach `3 × 4 × 5 = 60` downstream attempts on failing paths before considering extra redirects or redeliveries. This figure is an **idealized upper bound**, not a guaranteed count; actual counts depend on where failures occur and which mechanisms trigger.

Mitigate amplification by owning the retry policy at one clear layer with an **overall budget**, circuit breakers, and idempotency; log metrics by operation key to see total attempts across layers.

## 7. Counting at the Right Boundary: Mock Method Calls Differ from HTTP Request Journals

Suppose `OrderService` calls:

```java
reservationClient.reserve(orderId, sku, quantity);
```

With Mockito:

```java
verify(reservationClient, times(1))
    .reserve(orderId, sku, quantity);
```

This assertion only states that **the service called the adapter interface once**. It does not test whether the adapter retries, because retries live **inside the adapter**. When the adapter is mocked, the test also skips WebClient, serializers, connection pools, and the network.

By contrast, WireMock/MockWebServer receives HTTP requests over a socket and records a request journal. Assertions:

```java
wireMock.verify(
    3,
    postRequestedFor(urlEqualTo("/reservations"))
);
```

prove **the mock HTTP server recorded three POSTs** matching those criteria, regardless of how many times an outer Java method ran. For real-transport client tests, this is direct evidence at the **HTTP server boundary**.

### 7.1. Three Counters Often Differ

| Counter | Where placed? | When incremented? |
| --- | --- | --- |
| `businessOperationCount` | Order service/domain | Each time an operation begins; often once |
| `retryAttemptCount` | Retry engine/adapter | Each subscription/execution attempt, even if failing pre-socket |
| `inventoryHttpReceivedCount` | Inventory/WireMock request journal | When the server receives and logs the request |

A connect timeout can produce `attemptCount=3` while `HTTP server receivedCount=0`. A redirect from `/reservations` to `/v2/reservations` can create two server requests for a single attempt at an outer policy. When reporting **actual call counts**, specify which count you are measuring.

### 7.2. Verify Both Request Payloads and Operation Keys

Do not stop at `wireMock.verify(3, postRequestedFor(...))`. If the application sends three requests with three different `Idempotency-Key` values, the count passes while business behavior is broken. Verify **every request carries the same key, same order identity, right content type, and payload**; if endpoints use bearer tokens, never print tokens to CI logs.

### 7.3. Measurement Must Sit at the Right Place

If the Order client calls an HTTP proxy that retries internally before calling Inventory, the Order client's count can be 1 while Inventory server's count is 3. To prove **actual load hitting Inventory**, count at the Inventory boundary or proxy outbound logs. WireMock sees only requests **reaching WireMock**, missing requests that failed earlier at DNS/connect.

## 8. JUnit 5 Setup with a WireMock Server on a Real Port

An HTTP adapter test does not always need to boot the full Spring Boot application. JUnit 5 with an in-process WireMock server opening a **real TCP port** suffices for HTTP client retry verification.

```java
class InventoryWebClientRetryIT {

    WireMockServer inventory;
    WebClient http;

    @BeforeEach
    void startServer() {
        inventory = new WireMockServer(
            WireMockConfiguration.options().dynamicPort()
        );
        inventory.start();

        http = WebClient.builder()
            .baseUrl(inventory.baseUrl())
            .build();
    }

    @AfterEach
    void stopServer() {
        if (inventory != null) {
            inventory.stop();
        }
    }
}
```

Here `WireMockServer` is strictly a **test provider stub**. It uses real HTTP sockets and lets you configure response sequences. The test requires a `wiremock` dependency compatible with JUnit/Spring Boot/Jetty and Reactor WebClient; across WireMock versions, package names/imports and APIs may differ.

### 8.1. Each Test Owns Its Server/Port

Starting on `dynamicPort()` prevents port 8080 conflicts. Creating a fresh server in `@BeforeEach` isolates scenario state and request journals between tests. You can share one per-class server for speed, provided you call `resetAll()` before each case and **do not run cases concurrently against the same stateful scenario** on the same endpoint.

### 8.2. WireMock Can Run in Testcontainers

For Docker-based suites, you can launch a WireMock image, map port 8080 with `GenericContainer`, and register its base URL via `@DynamicPropertySource`. You then configure stubs through the admin API reachable from JUnit. Both approaches send **real HTTP requests to a stub**, and **neither** runs the real provider implementation. Use Testcontainers only when verifying Docker/network topology adds value; narrow HTTP client adapter tests usually run well with embedded WireMock.

## 9. Complete Example: WebClient 503 → 503 → 201, Exactly Three HTTP Calls

In Reactor, `Retry.backoff(maxRetries, initialDelay)` resubscribes upstream at most `maxRetries` times after the initial failure. With `maxRetries=2`, a 503, 503, 201 sequence produces **three** HTTP calls if each subscription initiates one exchange.

### 9.1. Illustrative DTOs and Domain Exception

```java
record ReservationRequest(
    String orderId, String sku, int quantity
) {}

record ReservationResponse(
    String reservationId, String status
) {}

class InventoryTemporarilyUnavailable extends RuntimeException {
    InventoryTemporarilyUnavailable(String message) {
        super(message);
    }
}
```

### 9.2. Configuring the WireMock Scenario

```java
void stub503503201(WireMockServer server) {
    server.stubFor(
        post(urlEqualTo("/reservations"))
            .inScenario("inventory-retry")
            .whenScenarioStateIs(Scenario.STARTED)
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("second")
    );

    server.stubFor(
        post(urlEqualTo("/reservations"))
            .inScenario("inventory-retry")
            .whenScenarioStateIs("second")
            .willReturn(aResponse().withStatus(503))
            .willSetStateTo("third")
    );

    server.stubFor(
        post(urlEqualTo("/reservations"))
            .inScenario("inventory-retry")
            .whenScenarioStateIs("third")
            .willReturn(
                aResponse()
                    .withStatus(201)
                    .withHeader(
                        "Content-Type", "application/json"
                    )
                    .withBody("""
                        {"reservationId":"res-73","status":"RESERVED"}
                        """)
            )
    );
}
```

Two 503 responses precede 201. The code assumes WireMock DSL static imports and `Scenario.STARTED`; JSON/DTO shapes belong to the illustrative domain. Avoid overly broad stubs if the suite handles multiple distinct HTTP requests: match on `Idempotency-Key`/body when disambiguating operations.

### 9.3. Client Code with Exact Retry Filter

```java
Mono<ReservationResponse> reserveWithRetry(
        ReservationRequest request, String operationKey) {
    return http.post()
        .uri("/reservations")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaType.APPLICATION_JSON)
        .header("Idempotency-Key", operationKey)
        .bodyValue(request)
        .retrieve()
        .onStatus(
            status -> status.value() == 503,
            response -> Mono.just(
                new InventoryTemporarilyUnavailable(
                    "Inventory returned 503"
                )
            )
        )
        .bodyToMono(ReservationResponse.class)
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(100))
                .maxBackoff(Duration.ofMillis(500))
                .jitter(0.0d)
                .filter(
                    InventoryTemporarilyUnavailable.class::isInstance
                )
        );
}
```

`onStatus` here maps **HTTP 503 specifically** into a domain error. Default `retrieve()` emits `WebClientResponseException` for other 4xx/5xx statuses; `retryWhen` retries only exceptions matched by the filter. Placing the retry operator **after** `bodyToMono` ensures resubscription re-runs the HTTP exchange on WebClient's cold `Mono`.

### 9.4. JUnit Test: Asserting Result and Request Count

```java
@Test
void givenTwo503s_whenReserving_thenThirdHttpCallSucceeds() {
    stub503503201(inventory);

    String operationKey = "reserve-" + UUID.randomUUID();
    ReservationRequest request =
        new ReservationRequest("order-42", "BOOK-001", 2);

    StepVerifier.create(
            reserveWithRetry(request, operationKey)
        )
        .assertNext(reservation -> {
            assertThat(reservation.reservationId())
                .isEqualTo("res-73");
            assertThat(reservation.status())
                .isEqualTo("RESERVED");
        })
        .expectComplete()
        .verify(Duration.ofSeconds(5));

    inventory.verify(
        3,
        postRequestedFor(urlEqualTo("/reservations"))
            .withHeader(
                "Idempotency-Key",
                equalTo(operationKey)
            )
            .withRequestBody(
                matchingJsonPath("$.orderId", equalTo("order-42"))
            )
    );
}
```

This test proves: WebClient sent three HTTP requests over a socket to WireMock; the retry policy survived two 503s and parsed the third 201 response; all three requests carried the expected operation key and order ID. **It does not prove** production Inventory created a reservation, PostgreSQL committed, or a Kafka consumer processed an event.

### 9.5. Why Not Use Mockito `verify(times(3))` Instead?

Mocking `WebClient` at the fluent API layer can record three method invocations without proving URL, headers, or JSON wire format were sent. Mocking `InventoryClient.reserve` at the service layer counts 1 invocation even when real retries send 3 HTTP exchanges. To prove **actual call counts**, count from the HTTP server journal.

## 10. When the Retry Budget Runs Out: Final Error and Request Count

If WireMock always returns 503, `Retry.backoff(2,...)` tries three attempts and then errors with retries exhausted. Reactor typically wraps the cause in an exhausted exception (wrapping behavior depends on version/config), so never write tests assuming every version emits raw `InventoryTemporarilyUnavailable`.

```java
@Test
void givenAlways503_whenRetriesExhaust_thenOnlyThreeHttpCalls() {
    inventory.stubFor(
        post(urlEqualTo("/reservations"))
            .willReturn(aResponse().withStatus(503))
    );

    String key = "reserve-" + UUID.randomUUID();

    StepVerifier.create(
            reserveWithRetry(
                new ReservationRequest("order-42", "BOOK-001", 2),
                key
            )
        )
        .expectErrorSatisfies(error -> {
            assertThat(Exceptions.isRetryExhausted(error)).isTrue();
            assertThat(error.getCause())
                .isInstanceOf(
                    InventoryTemporarilyUnavailable.class
                );
        })
        .verify(Duration.ofSeconds(5));

    inventory.verify(
        3,
        postRequestedFor(urlEqualTo("/reservations"))
            .withHeader("Idempotency-Key", equalTo(key))
    );
}
```

`Exceptions.isRetryExhausted` belongs to supported Reactor Core versions; if the app configures custom `onRetryExhaustedThrow`, assert the configured domain error instead of the default wrapper.

**Also verify** what the service does upon exhaustion: mark the operation `RETRY_SCHEDULED`, emit a Kafka retry event, send to a DLQ, or fail the HTTP caller? Do not stop at `StepVerifier` when the goal is verifying final business state.

## 11. Non-Retryable Errors: 400 Must Issue Only One Request

A client filtering only 503 must not retry 400:

```java
@Test
void givenValidation400_whenReserving_thenDoesNotRetry() {
    inventory.stubFor(
        post(urlEqualTo("/reservations"))
            .willReturn(
                aResponse().withStatus(400)
                    .withHeader(
                        "Content-Type", "application/json"
                    )
                    .withBody("""
                        {"code":"INVALID_QUANTITY"}
                        """)
            )
    );

    StepVerifier.create(
            reserveWithRetry(
                new ReservationRequest(
                    "order-42", "BOOK-001", -2
                ),
                "reserve-" + UUID.randomUUID()
            )
        )
        .expectError(WebClientResponseException.BadRequest.class)
        .verify(Duration.ofSeconds(5));

    inventory.verify(
        1,
        postRequestedFor(urlEqualTo("/reservations"))
    );
}
```

This is a **crucial negative assertion**: it proves both that the client surfaces the error and that the retry engine does not amplify traffic for invalid requests. If the app maps 400 to a custom validation exception before `retryWhen`, adjust the expected type per boundary.

### 11.1. Retrying HTTP 401 After Token Refresh Is a Different Policy

Some clients refresh a token **once** upon receiving 401 and resend the request. That is a dedicated recovery flow needing bounded verification, not "retry all 401s on an exponential schedule." Assertions should prove two attempts (when permitted), that the new token appears on the second attempt, and no infinite loop occurs if refresh also fails.

## 12. Transport Failures: Attempts Can Exceed Server-Observed Requests

When a failure occurs **before the HTTP request reaches the server**, WireMock's request journal can record 0:

| Fault | Does retry engine attempt? | Does stub server see a request? | Notes |
| --- | --- | --- | --- |
| WireMock returns 503 | Yes | **Yes** | Valid HTTP response |
| WireMock returns 429 | Yes | **Yes** | Read `Retry-After` if supported |
| DNS fails to resolve | Yes | Not at target | No HTTP status |
| TCP connection refused | Yes | Not at target | Server not listening / wrong port |
| TLS handshake fails | Yes | Usually no parsed HTTP request | Do not retry non-recoverable trust/hostname errors |
| Connect timeout | Yes | Unlikely | Socket may never have connected |
| Read timeout | Yes | **Possibly** | Server may have received and processed |
| TCP reset after server processed | Yes | Possibly | Client cannot tell whether provider committed |

### 12.1. Catching the Right Client Exception Family

With `WebClient.retrieve()`:

- HTTP 503 may surface as `WebClientResponseException.ServiceUnavailable` or a domain exception from `onStatus`.
- Connection/DNS/TLS/timeouts typically surface as `WebClientRequestException` or connector/timeout operator exceptions.
- `Mono.timeout(Duration)` emits a Reactor/operator `TimeoutException` when expired and cancels upstream.

Exact exception types/cause chains vary across client connectors and library versions. Adapter tests should verify **meaningful classification** (transient vs. non-transient) rather than brittle full messages or stack traces.

### 12.2. Counting Attempts with Client-Side Instrumentation

To prove retries still fire when the server receives nothing, place a counter where **each subscription/HTTP attempt is created**:

```java
AtomicInteger attempted = new AtomicInteger();

Mono<ReservationResponse> attemptedRequest =
    Mono.defer(() -> {
        attempted.incrementAndGet();
        return rawInventoryCall(request, operationKey);
    })
    .retryWhen(
        Retry.fixedDelay(2, Duration.ofMillis(100))
            .filter(this::isRetryableTransportError)
    );
```

`rawInventoryCall` and `isRetryableTransportError` are assumed helpers. On a connection-refused fault, `attempted.get()` can be 3 while WireMock sees 0. Place `Mono.defer` **inside the retried source** so the counter increments on each resubscription; placing it outside the retry operator would increment only once.

### 12.3. Avoid Claiming Processing When the Server Journal Is Empty

With an intermediate proxy or gateway, requests can reach the proxy without reaching Inventory. A zero WireMock journal proves **WireMock received nothing**, not that every upstream component saw nothing. For real network investigations, correlate request IDs across gateway/service access logs rather than trusting a single counter.

## 13. RestClient and Spring Retry: `maxAttempts` Includes the First Call

Spring MVC apps or imperative Kafka consumers often pair `RestClient` with Spring Retry's `RetryTemplate`. Distinguish the HTTP client from the retry engine:

- `RestClient` executes a single HTTP exchange.
- `RetryTemplate` decides whether to **re-execute the callback** after an error.
- Each callback execution emits another HTTP request if it invokes `RestClient`.
- `maxAttempts(3)` normally means **at most three executions**, not three retries after the first call.

### 13.1. Example RestClient with Selective 503 Retries

```java
final class InventoryRestClient {
    private final RestClient rest;
    private final RetryTemplate retryTemplate;

    InventoryRestClient(String baseUrl) {
        rest = RestClient.builder()
            .baseUrl(baseUrl)
            .build();

        retryTemplate = RetryTemplate.builder()
            .maxAttempts(3)
            .fixedBackoff(100)
            .retryOn(
                HttpServerErrorException.ServiceUnavailable.class
            )
            .build();
    }

    ReservationResponse reserve(
            ReservationRequest request,
            String operationKey) {
        return retryTemplate.execute(context ->
            rest.post()
                .uri("/reservations")
                .header("Idempotency-Key", operationKey)
                .contentType(MediaType.APPLICATION_JSON)
                .body(request)
                .retrieve()
                .body(ReservationResponse.class)
        );
    }
}
```

This uses Spring Retry 2.x builder APIs and Spring Framework 6.1+/RestClient; match imports/dependencies to your project version. `RestClient.retrieve()` throws `HttpServerErrorException.ServiceUnavailable` by default on 503, though custom `onStatus` or `defaultStatusHandler` can change the exception type. `retryOn(...)` matches only selected types; for HTTP 429/502/504, write and test a dedicated classifier policy.

**Notably:** `RetryTemplate` wraps the callback, so subsequent runs re-execute the entire `rest.post()` block. If a request body comes from a single-read `InputStream`, retries may fail to replay the identical body. Here, the DTO object can be re-serialized; tests should still verify every attempt's payload in WireMock's journal.

### 13.2. Integration Test for RestClient

```java
@Test
void givenTwo503s_whenSpringRetryRuns_thenThreeRequestsArrive() {
    stub503503201(inventory);

    InventoryRestClient client =
        new InventoryRestClient(inventory.baseUrl());
    String operationKey = "reserve-" + UUID.randomUUID();

    ReservationResponse result = client.reserve(
        new ReservationRequest("order-42", "BOOK-001", 2),
        operationKey
    );

    assertThat(result.status()).isEqualTo("RESERVED");

    inventory.verify(
        3,
        postRequestedFor(urlEqualTo("/reservations"))
            .withHeader(
                "Idempotency-Key", equalTo(operationKey)
            )
    );
}
```

This tests against a real WireMock server and real `RestClient`, with no mocked client. When sharing a `503→503→201` scenario, reset scenarios before each test. If `RestClient` uses custom interceptors that retry or redirect, actual server counts may differ—making server-side assertions essential.

### 13.3. `@Retryable` and Spring Proxies

Another option is annotation-driven Spring Retry `@Retryable` on a Spring-managed bean method:

```java
@Service
class InventoryReservationGateway {
    @Retryable(
        retryFor = InventoryTemporarilyUnavailable.class,
        maxAttempts = 3,
        backoff = @Backoff(delay = 100, multiplier = 2.0)
    )
    public ReservationResponse reserve(
            ReservationRequest request,
            String operationKey) {
        return callHttpOnce(request, operationKey);
    }
}
```

With Spring Retry annotation-based AOP, retry support must be enabled (`@EnableRetry` or appropriate auto-configuration) and calls **must pass through the Spring proxy**. `this.reserve(...)` self-invocation inside the same bean bypasses AOP advice; instantiating `new InventoryReservationGateway(...)` likewise bypasses AOP retry. Tests must inject the Spring bean and check the HTTP request journal. `@Recover`, stateful retry, exception classification, and expression-based attempts have version-specific semantics; never treat an annotation name as proof.

### 13.4. Retrying at a Broad Method Boundary Can Repeat Side Effects

Consider:

```java
@Retryable(retryFor = InventoryTemporarilyUnavailable.class)
public void processOrder(Order order) {
    orderRepository.save(order);
    inventoryHttp.reserve(order);
}
```

If retry wraps the whole method and DB writes precede the HTTP failure, retries can repeat **database operations too**. Integration tests must not just count Inventory calls, but assert only one order commits, clear transaction commit/rollback behavior, and idempotency. Place retry boundaries **as close as possible to the HTTP call** to avoid re-running non-idempotent work.

## 14. Testing `Retry-After` and Rate Limiting per Contract

If Inventory returns `429 Too Many Requests` with `Retry-After`, a policy may honor server advice; not every application should retry 429s.

### 14.1. Parse the Header First, Decide Delay Second

A `RetryAfterPolicy` component should:

- Accept status, `Retry-After` header, current clock, and overall deadline.
- Parse valid **delta-seconds** or **HTTP-date**.
- Apply defined `min/max delay` and jitter/cap policies.
- Reject negative/malformed values per policy (fallback or no retry).
- Return a `retry/delay` decision rather than sleeping inside the parser.

Framework-independent logic example:

```java
record RetryDecision(boolean retry, Duration delay) {}

RetryDecision chooseRetry(
        int status,
        Optional<Duration> parsedRetryAfter,
        Duration exponentialDelay,
        Duration remainingBudget) {
    if (status != 429 && status != 503) {
        return new RetryDecision(false, Duration.ZERO);
    }

    Duration advised = parsedRetryAfter.orElse(Duration.ZERO);
    Duration proposed = advised.compareTo(exponentialDelay) > 0
        ? advised
        : exponentialDelay;

    return new RetryDecision(
        proposed.compareTo(remainingBudget) <= 0,
        proposed
    );
}
```

This illustrative helper accepts an already-validated/capped `parsedRetryAfter`. Note it does not parse HTTP-dates directly, subtract the next attempt's duration from `remainingBudget`, or add jitter; design those if production needs them. Testing delay calculation in isolation avoids waiting 3–60 seconds just to test header parsing.

### 14.2. Distinguishing `429` from `503`

Rate limits may be budgeted per tenant/token rather than solely per endpoint. Retrying with the same token does not immediately replenish quota; if a 429's `Retry-After` exceeds the user deadline, fail fast or defer rather than repeatedly hitting 429. On 503, the server may be overloaded; backoff + jitter dampens peaks. Both paths should emit policy-decision metrics and logs.

### 14.3. HTTP Stub Verification Is Still Required

After unit-testing parser/decision logic, configure WireMock:

```java
inventory.stubFor(
    post(urlEqualTo("/reservations"))
        .willReturn(
            aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "3")
        )
);
```

Verify the real client reads the header and picks the policy-aligned behavior. If the contract forbids retrying 429, assert request count = 1. If retries are allowed, use a scheduler/clock test seam or appropriate bounds rather than hacking the server response down from 3 seconds without testing real parsing semantics.

## 15. Measuring Real Backoff: Never Assert Exact Milliseconds

To prove delays exist between HTTP requests, measure timestamps at the **right boundary**. One approach inspects the server's request journal/ServeEvents timestamps ordered by sequence. Another registers a stub request listener recording `System.nanoTime()` on each arrival.

The gap between two HTTP arrivals reflects:

\[
\Delta_i =
T_{\text{serverReceived},i+1}
 - T_{\text{serverReceived},i}
\]

This includes **prior response processing + backoff + scheduling/network overhead**. Thus with a 100 ms configured backoff, never assert `delta == 100ms`. Instead:

1. For deterministic fixed/exponential policies, assert attempt count and intervals within a reasonable **acceptable band**.
2. Avoid tight upper bounds when CI runners suffer scheduling pauses; enforce overall deadlines at the product policy layer rather than checking nanosecond precision.
3. For jitter, assert distribution/ranges in unit tests; integration tests confirm retries occur without storms rather than expecting exact random sequences.
4. Test scheduling logic with controllable clocks/schedulers, keeping real HTTP tests focused on **transport and call counts**.

### 15.1. Reactor Virtual Time Has Limits

`StepVerifier.withVirtualTime` works for `Retry.backoff` on **pure Reactor** publishers/schedulers when the publisher is built inside the supplier so schedulers get swapped. It **does not** run Docker startup, WireMock HTTP sockets, DNS, or Netty network I/O on a virtual clock. Never write a real HTTP integration test with virtual time and assume connector read timeouts or server delays obey the virtual clock.

### 15.2. Structuring Stable Tests

- **Unit policy tests:** delay math, jitter bounds, `Retry-After`, `maxAttempts`.
- **HTTP adapter IT:** real-port WireMock, response sequences, request journal counts/headers/bodies.
- **Resilience IT:** fault proxy/slow server, connect/read timeouts, overall budgets, and recovery.
- **Full-flow IT:** PostgreSQL/Kafka/Inventory, observing business outcomes after retries.

Separating layers avoids waiting through long exponential backoffs or booting Kafka for every test.

## 16. Idempotency: One Logical Operation, Multiple HTTP Attempts

`POST /reservations` can create side effects. When retrying, verify not just request counts, but **actual reservations created**. A typical idempotency contract:

1. Order creates **one operation key** for the stock reservation intent.
2. Every attempt of that operation sends the **same `Idempotency-Key`**.
3. Provider defines duplicate-key behavior: returns the original resource or a semantic conflict, never creating two reservations.
4. Same key with a different body is rejected explicitly per provider policy.
5. Keys persist long enough to cover retries, redeliveries, and reconciliation windows, not shorter than the deadline.

### 16.1. Generate Keys Outside the Retry Region

Anti-pattern:

```java
Mono<ReservationResponse> wrong =
    Mono.defer(() -> {
        String newKey = UUID.randomUUID().toString();
        return callInventory(request, newKey);
    }).retryWhen(Retry.max(2));
```

Each resubscription generates a new key; Inventory may treat them as three distinct operations. Right pattern:

```java
String operationKey = "reserve:" + orderId;

Mono<ReservationResponse> correct =
    Mono.defer(() ->
        callInventory(request, operationKey)
    ).retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(InventoryTemporarilyUnavailable.class::isInstance)
    );
```

`operationKey` must bind to a specific business operation; `"reserve:" + orderId` is an **illustrative convention** that may need version, tenant, or reservation sequence if an order can legally undergo multiple reservations. Never pass raw PII/tokens inside the key header.

### 16.2. Counting Requests Differs from Counting Business Effects

| Outcome | HTTP request count | Provider reservation count | Assessment |
| --- | ---: | ---: | --- |
| Single request succeeds | 1 | 1 | Valid |
| Two retries with provider dedupe | 3 | 1 | Valid if permitted by contract |
| Two retries without dedupe | 3 | 3 | Broken, duplicate side effects |
| Read timeout after provider commit, retry same key | 2+ | 1 | Valid if provider guarantees idempotency |
| Connect failure before server receives | 3 attempts, 0 server requests | 0 | Not a provider conflict |

A WireMock stub returning three sequential responses **does not guarantee the real provider has idempotency semantics**. To prove a **single business effect**, run tests against the real provider implementation with a test DB, or a stateful fake enforcing tested invariants to prove the consumer **preserves the key**, backed by independent provider verification/integration tests proving deduplication.

### 16.3. Never Share the Same Idempotency Key Across Tests

Each test needs a distinct business operation ID. When sharing a stub/provider test DB, colliding keys cause test B's first attempt to receive test A's cached success, skewing request counts and state assertions. Isolate per `testRunId`/`orderId`, while **keeping the key identical across attempts within one test**.

## 17. Reactor WebClient Retries: Resubscription Is Not Harmless Replay

Reactor `retryWhen` works by **resubscribing upstream** upon matching errors. For a cold HTTP request publisher, that triggers a fresh exchange. However, if upstream contains earlier side effects, those repeat too:

```java
Mono<ReservationResponse> flow = persistAttempt()
    .then(callInventory(order, operationKey))
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100)));
```

Here retries may resubscribe **both `persistAttempt()` and the HTTP call**. If `persistAttempt` inserts a row on each subscription, it risks duplicates or inflated attempt counts. Narrow the retry scope:

```java
Mono<ReservationResponse> better = persistAttempt()
    .then(
        callInventory(order, operationKey)
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100))
                    .filter(this::isRetryableInventoryFailure)
            )
    );
```

`persistAttempt`, `callInventory`, and the classifier are illustrative helpers. Operator placement controls **which segment of the pipeline resubscribes**, not merely delay timing.

### 17.1. Mono vs. Flux Emitting Partial Items Before Erroring

With a `Flux` stream emitting several `onNext` items prior to `onError`, retry **resubscribes** and may re-emit earlier items; if downstream consumers already committed per-item side effects, deduplication/idempotency is required. If `Retry.maxInARow` is used, consecutive error counters reset after each `onNext`; never confuse it with total retries across a Flux.

### 17.2. Cancellation Cancels Scheduled Backoff Retries

If an HTTP caller/user cancels the reactive subscription during backoff, the scheduler typically aborts remaining retries. Tests should confirm **zero new requests arrive after cancellation** over a defined lifecycle window, rather than calling `StepVerifier.thenCancel()` without checking the HTTP journal. Note that requests **already sent before cancellation** may still be processed by the provider; remote side effects do not roll back automatically.

### 17.3. Mapping Retry Exhaustion

`Retry.backoff` throws a wrapper exception once retries are exhausted. An adapter can use `onRetryExhaustedThrow` to surface a stable domain exception:

```java
Retry policy = Retry.backoff(2, Duration.ofMillis(100))
    .filter(InventoryTemporarilyUnavailable.class::isInstance)
    .onRetryExhaustedThrow(
        (spec, signal) ->
            new InventoryRetriesExhausted(
                "Inventory retry budget exhausted",
                signal.failure()
            )
    );
```

`InventoryRetriesExhausted` is an illustrative custom runtime exception. HTTP adapter tests should assert both the final error/domain mapping **and** the request count. Asserting only Reactor's default wrapper class breaks easily if business code intentionally customizes the exhaustion policy.

## 18. Kafka Consumer Retries and HTTP Client Retries Can Multiply

In the Order flow, an `order.created` event can be delivered **multiple times** by Kafka if consumer processing fails or offsets do not commit. Each event delivery runs its own HTTP client retries. Without tracking counts and state, one operation can trigger a surge of HTTP requests:

\[
\text{Max HTTP requests}
\leq \text{event deliveries}
\times \text{HTTP attempts per delivery}
\]

Example:

| Kafka deliveries | HTTP maxAttempts per delivery | Max HTTP requests if all attempts reach server |
| ---: | ---: | ---: |
| 1 | 3 | 3 |
| 2 | 3 | 6 |
| 4 | 3 | 12 |

This is a **simple model bound**, not a fixed runtime outcome: consumers may deduplicate events before HTTP, events may route to a DLQ, or attempts may fail pre-socket. If Kafka listeners/frameworks/gateways add their own retries, account for those layers too.

### 18.1. Sequence Illustration: 503s and Broker Redelivery

```mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as ReservationConsumer
    participant H as Inventory HTTP adapter
    participant I as Inventory provider
    participant DB as PostgreSQL
    K->>C: order.created event E
    C->>H: reserve(order, key=E)
    H->>I: POST attempt 1
    I-->>H: 503
    Note over H: backoff
    H->>I: POST attempt 2
    I-->>H: 503
    Note over H: backoff
    H->>I: POST attempt 3
    I-->>H: timeout after side effect
    H-->>C: retries exhausted
    C--xDB: business commit incomplete
    K->>C: Redeliver event E
    C->>H: reserve(order, same key=E)
    H->>I: POST attempt 1 of next delivery
    I-->>H: Idempotent result
    C->>DB: COMMIT CONFIRMED + inbox/dedupe marker
```

**Critical point:** the third attempt timing out does not prove Inventory failed to reserve stock. Redelivery must reuse the **same operation key**, otherwise Inventory may create a second reservation.

### 18.2. Tests Must Count Across Both Kafka and HTTP

A full-flow test can track three counters:

1. `eventDeliveryCount`: how many times the consumer processed event E (via test probe/logs by eventId).
2. `inventoryHttpReceivedCount`: how many POSTs WireMock received for operation key E.
3. `committedReservationEffectCount`: how many reservations / `CONFIRMED` orders business persisted.

Only assert HTTP requests = 3 when the Kafka listener is configured for **no redelivery** or a single delivery. When listener retries are enabled, control/bound broker retries and specify the expected total attempts. Never blame "WebClient retry bug" for counts above 3 caused by legitimate Kafka redelivery.

### 18.3. Reducing Amplification

- Split roles: HTTP adapter handles brief transient glitches; Kafka consumer handles longer delayed retries.
- Enforce an operation-wide retry budget instead of resetting infinitely per delivery.
- Record `eventId`/operation key in durable inbox/idempotency state.
- Ensure retries never duplicate side effects in Inventory or PostgreSQL.
- On budget exhaustion, record `RETRY_EXHAUSTED` or route to a DLQ under observable policy; never leave workflows stuck `PENDING` forever.

## 19. PostgreSQL Transactions and Side Effects of HTTP Retries

In a consumer transaction, what happens if Inventory is called before PostgreSQL commits?

```java
@Transactional
public void handle(OrderCreated event) {
    ReservationResponse reservation =
        inventoryGateway.reserve(
            event.reservationRequest(),
            event.operationKey()
        );
    orderRepository.markConfirmed(
        event.orderId(), reservation.reservationId()
    );
}
```

This may run synchronously on the consumer thread. If Inventory creates a reservation and PostgreSQL commit fails, the external side effect remains even though the DB transaction rolled back. `@Transactional` covers only resources managed by the transaction manager—it never rolls back remote HTTP side effects. Thus retry and idempotency policies cannot be judged purely by HTTP request counts.

### 19.1. Verifying Atomicity When Outbox and Orders Share a Database

A separate DB integration test should verify:

- `POST /orders` commits `orders` and `outbox_events` in one transaction.
- If outbox insert fails, order insert rolls back too.
- The publisher reads only **committed** outbox rows.

This protects event-publishing intent, yet does not pull the HTTP Inventory call into that transaction. Neither a Kafka producer ack nor an HTTP response constitutes a PostgreSQL commit.

### 19.2. Post-Retry Assertions Should Inspect Committed Business State

In a full-flow test:

```java
@Test
void givenInventory503ThenSuccess_whenProcessing_thenOrderConfirmed() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventory503ThenCreated(externalId);

    UUID orderId = submitOrderOverRealHttp(externalId);

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(250))
        .untilAsserted(() -> {
            assertThat(readCommittedOrderStatus(orderId))
                .isEqualTo("CONFIRMED");
        });

    verifyInventoryRequestsHaveSameOperationKey(externalId);
    assertThat(countCommittedOrderRows(orderId)).isEqualTo(1);
}
```

Helpers are illustrative APIs; implement with Spring Boot `RANDOM_PORT`, PostgreSQL/Kafka Testcontainers, and Inventory WireMock. `countCommittedOrderRows` alone does not prove provider idempotency; proving a **single reservation effect** requires provider test state or a stateful stub enforcing tested invariants.

### 19.3. `@Transactional` on JUnit Tests Does Not Roll Back HTTP/Kafka Effects

`@SpringBootTest(RANDOM_PORT)` dispatches HTTP over a socket to server threads; Kafka listeners also run on separate threads/processes. Any JUnit test-managed transaction does not wrap those commits. Isolate fixtures using distinct IDs/schemas, clean up by ownership or disposable databases, and never rely on test-method rollback as proof that all side effects were undone.

## 20. Timeout Failures: Did the Request Reach the Server?

To test timeouts meaningfully, distinguish:

- **Connection timeout:** failed to establish a socket to the endpoint in time.
- **Response/read timeout:** socket opened, yet response/data did not arrive in time.
- **Reactor `Mono.timeout`:** operator failing when the publisher emits no signal before deadline (may cancel upstream).
- **Overall operation deadline:** total retries + backoff + processing bounded.
- **Business workflow deadline:** Order stayed unconfirmed past policy threshold and transitioned accordingly.

### 20.1. A Read Timeout Can Still Record a Request in WireMock's Journal

WireMock can delay responses beyond the client's timeout:

```java
inventory.stubFor(
    post(urlEqualTo("/reservations"))
        .willReturn(
            aResponse()
                .withStatus(201)
                .withFixedDelay(2000)
                .withHeader(
                    "Content-Type", "application/json"
                )
                .withBody("""
                    {"reservationId":"res-late","status":"RESERVED"}
                    """)
        )
);
```

If the client times out after 500 ms, the client errors while WireMock already received the POST. A request **arriving at the stub** does not automatically prove a **real provider side effect occurred**, unless the stub/test provider explicitly persists state at a defined point.

### 20.2. Timeout Tests Need Proper Deadline Alignment

A `WebClient` can have a Reactor Netty response timeout on the connector and `Mono.timeout` on an operator. Two competing timeouts can race and throw different exceptions. Assert an exact exception type only when intentionally configuring **one dominant timeout layer**. When testing business retry policy, map transport errors to stable domain classifications and assert attempt counts/timeout budgets.

### 20.3. Never Use Sleep to Synchronize Races

Do not write:

```java
Thread.sleep(500);
assertThat(server.getAllServeEvents()).hasSize(2);
```

For async retries, 500 ms may be too short in CI. Use Awaitility to wait until the journal reaches the expected count before a deadline, and after operation completion confirm **budget was not exceeded**. For retry flows with a terminal signal, `StepVerifier.verify(Duration)` or `Future.get(timeout)` synchronizes completion before inspecting the request journal.

## 21. Verifying Backoff Policies and Protecting Against Retry Storms

Retries require more than "right counts"—they must not generate uncontrolled load:

| Component | Purpose | Appropriate test |
| --- | --- | --- |
| Exponential backoff | Reduce frequency within one operation | Unit policy/scheduler tests, bounded HTTP intervals |
| Jitter | Desynchronize retries across clients | Range/distribution logic, concurrency resilience tests |
| Max attempts | Prevent infinite loops | Server request journal and exhaustion outcome |
| Overall deadline | Protect end-to-end SLA | Faulty slow server, assert completion/failure within budget |
| Circuit breaker | Stop sending HTTP during sustained outages | When OPEN, assert zero new requests |
| Bulkhead / connection pool | Cap concurrency to downstream | Concurrent requests under bounded resources |
| Retry budget | Cap retries across system/operation | Instrument attempts across gateway/client/consumer |

### 21.1. An OPEN Circuit Breaker Is Not an HTTP 503

With Resilience4j `CircuitBreaker` in the OPEN state, calls are rejected **before sending HTTP**; server journal counts stay flat. Tests must assert **zero outbound HTTP requests** while the circuit is open, alongside local rejection/error mapping. Never label local circuit rejections as Inventory HTTP 503.

### 21.2. Ordering of Retry and Circuit Breaker Changes Semantics

```text
CircuitBreaker( Retry( HTTP ) )
   -> CircuitBreaker observes one operation with retries inside.

Retry( CircuitBreaker( HTTP ) )
   -> Each retry attempt passes through the CircuitBreaker.
```

Both compositions show identical HTTP counts when healthy, yet behave differently when OPEN, in failure-rate metrics, and in retry budgets. Write tests against the **effective production composition**, not just checking annotations exist. When using framework annotations (Resilience4j/Spring Retry), verify AOP advice ordering rather than guessing from source annotation order.

### 21.3. Retries Cannot Fix Bad Data

When Inventory returns 200 with JSON missing `reservationId` or invalid `status`, automatic retries can mask a contract bug. Separate:

- HTTP transient (503, rate limit, brief network drop).
- Parse/schema failure (provider contract mismatch).
- Business rejection (out of stock, invalid SKU).
- Local misconfiguration (wrong path/credentials/TLS).

Only policy-approved errors get retried. Everything else needs error mapping, alerts, or config/contract fixes—not higher `maxAttempts`.

## 22. Fault-Injection Models for HTTP Adapters

| Fault to simulate | Appropriate tool | Expected request count | Valid conclusion |
| --- | --- | --- | --- |
| 503→503→201 | WireMock scenario | 3 if `maxAttempts=3` | Retries and parses success |
| Always 503 | WireMock static 503 | Equals retry budget | Exhaustion handled properly |
| HTTP 400 | WireMock static 400 | 1 if non-retryable | Validation not repeated |
| HTTP 429 + Retry-After | WireMock header | Per policy | Rate-limit handling |
| Malformed JSON 200 | WireMock raw body | Usually 1 if decode not retried | Contract/parse failure |
| Connection refused | Unbound port | 0 at target | Transport error and local attempts |
| DNS failure | Unresolvable client hostname | 0 at target | DNS/endpoint config handling |
| TLS handshake failure | HTTPS stub with untrusted test CA/config | Usually 0 parsed HTTP requests | TLS checks not bypassed |
| Response delay | WireMock `withFixedDelay` | Server may have received request | Read/operator timeout |
| TCP reset/packet loss | Fault proxy/Toxiproxy or socket-controlled test server | Varies with reset timing | Network-level resilience |
| Configured circuit OPEN | Real Resilience4j or wrapper | 0 outbound HTTP | Local rejection policy |
| Concurrent 503 storm | Multi-client test + controlled stub | Multiple ops, budgeted requests | Proper backoff/bulkhead |

**Note:** WireMock returning HTTP 503 **does not simulate network loss**. Toxiproxy can drop TCP, yet when a proxy sits between client and WireMock, distinguish requests sent to the proxy from requests reaching WireMock. A response timeout from `Mono.timeout` does not prove TCP timeouts or TLS behavior.

## 23. Testcontainers and Spring TestContext: Avoiding Endpoint Misconfiguration

With `@SpringBootTest`, you can run a WireMock Testcontainer and bind its base URL:

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("integration")
class InventoryAdapterWithContainersIT {

    @Container
    static final GenericContainer<?> INVENTORY =
        new GenericContainer<>(
            DockerImageName.parse("wiremock/wiremock:3.10.0")
        )
            .withExposedPorts(8080)
            .waitingFor(
                Wait.forHttp("/__admin/mappings")
                    .forPort(8080)
                    .forStatusCode(200)
            );

    @DynamicPropertySource
    static void externalServices(
            DynamicPropertyRegistry registry) {
        registry.add(
            "inventory.base-url",
            () -> "http://" + INVENTORY.getHost()
                + ":" + INVENTORY.getMappedPort(8080)
        );
    }
}
```

This is a **wiring skeleton** without WireMock stubs or test methods yet. Configure mappings via WireMock's admin API at the host-mapped address and verify the Spring app actually reads `inventory.base-url`. Never check only that the property exists while ignoring the effective WebClient/RestClient base URL.

### 23.1. Host JVM vs. Docker Container

For apps running in the JUnit host JVM, `getHost()/getMappedPort()` reaches Testcontainers. For apps running inside another container on a Docker network, they typically need network aliases and internal container ports rather than `localhost` or host-mapped URLs. If the HTTP client points to the wrong endpoint, tests can log 0 WireMock requests while the retry engine reports three attempts.

### 23.2. Spring Context Cache and Container Lifecycles

Spring TestContext caches `ApplicationContext` across test classes. If a cached context holds an Inventory WebClient base URL pointing to class A's stopped container, class B hits connection refused. Keep containers alive at least as long as shared contexts, or isolate contexts when dynamic endpoints differ. Intentional `@DirtiesContext` helps, though overusing it slows suites.

### 23.3. Never Infer Kubernetes/Staging/Prod from WireMock

A WireMock Testcontainer proves the HTTP adapter and network path **to the test stub**; it does not prove production Inventory DNS/TLS/token/gateway config. When real provider compatibility is required, run contract verification and integration smoke tests in authorized environments tied to real versions.

## 24. Fixtures, Isolation, and Cleanup: The Request Journal Is Also State

In retry tests, mutable state exists outside PostgreSQL and Kafka. WireMock scenarios and HTTP request journals are also **mutable shared state**:

| Resource | Leftover state | Consequence |
| --- | --- | --- |
| WireMock scenario | `STARTED` advanced to `second`/`third` | Next test starts with 201 instead of 503 |
| WireMock request journal | Requests from earlier method | `verify(3)` fails or passes falsely |
| WebClient connection pool | In-flight connections/HTTP/2 streams | Requests arrive post-teardown or reuse stale sockets |
| Retry scheduler | Pending backoff timers | Extra requests fire after test ends |
| Spring context singleton | Stale client base URL, circuit breaker state | Test B hits A's port/stub |
| Kafka consumer group | Offsets, redeliveries, retries | One event gets extra deliveries |
| PostgreSQL | Order/outbox/inbox/dedupe records | Duplicate keys or "already processed" from prior runs |
| Provider idempotency store | Operation keys from other tests | Cached responses returned instead of expected effects |

### 24.1. Scoped WireMock Resets

With **one WireMock server per test**, `@AfterEach` server stop cleans up that instance's journal and scenarios, yet background HTTP retries may still target the closed port. Wait for operations to finish and cancel in-flight subscriptions cleanly before stopping the server.

With **one shared server per class** to cut startup overhead, call `resetAll()` in `@BeforeEach` to wipe mappings/scenarios/journals. However, if test methods run in parallel against the same server, test B's reset wipes test A's stubs/requests. Use **per-test servers**, or isolate endpoints/scenarios/ports and avoid global resets across concurrent cases.

### 24.2. Distinct Operation Keys per Test

```java
String testId = UUID.randomUUID().toString();
String orderId = "it-order-" + testId;
String operationKey = "reserve:" + orderId;
String correlationId = "it-" + testId;
```

Reuse **one `operationKey` across retries of the same logical operation**, while keeping **keys distinct between tests**. Never hardcode `reserve-order-42` across all integration tests sharing a provider idempotency store; colliding keys can serve cached responses from earlier runs.

### 24.3. Cleaning Up Committed State

In full-flow HTTP tests, Order/PostgreSQL can commit even if Inventory retries fail. JUnit transaction rollbacks never delete rows committed by HTTP server threads or Kafka listeners. Clean up by `orderId`/event IDs or use disposable databases/schemas after workers go quiescent. Never `TRUNCATE` shared tables during teardown in parallel CI.

### 24.4. Timeouts and Parallel Test Execution

Two tests hitting a slow WireMock server concurrently can contend on connection limits/scheduling and skew backoff timings. Verify delays in isolated tests with tolerance or controllable schedulers; never assert "second request arrives at exactly 100 ms" on runners subject to scheduling jitter.

## 25. Real Observability: Metrics, Logs, and Inferring Request Counts

A clean observability model tracks counters at each layer:

```text
operationId      = reserve:order-42
eventId          = evt-17
deliveryAttempt  = 2
clientAttempt    = 3
httpStatus       = 503
retryReason      = inventory_transient_503
nextBackoffMs    = 400
retryBudgetLeft  = 0
outcome          = RETRIES_EXHAUSTED
```

These values are illustrative. In production, avoid using `operationId`, user IDs, PII-bearing URLs, or dynamic order IDs as **metric labels**, which explode cardinality and leak data; keep high-cardinality IDs in controlled traces/logs. Never log Authorization tokens or raw bodies with sensitive fields.

### 25.1. What to Log When Tests Fail

- HTTP method/path, client type (`WebClient`, `RestClient`), sanitized actual base URL.
- Operation key and test correlation ID (never secrets).
- Counts of **logical operations**, **retry attempts**, and **WireMock requests received**.
- Status/error sequence: `503, 503, 201`, or connection refused with no response.
- Retry policy settings: max retries/attempts, backoff, jitter, `Retry-After`, overall deadline.
- Kafka `eventId`/topic/group/redelivery attempts when messaging is in scope.
- Committed PostgreSQL business state: `PENDING`/`CONFIRMED`/`RETRY_EXHAUSTED` and outbox/inbox markers.
- WireMock scenario state/request journal (with sensitive headers/bodies redacted).

### 25.2. Careful When Reading WebClient Retry Hooks

`Retry.doBeforeRetry` and `RetrySignal.totalRetries()` record retry decisions. Some APIs are **0-based** on the first retry signal: `totalRetries()` reports retries executed **before the current signal** per Reactor semantics. Never add it to HTTP request counts without checking what is measured. `doBeforeRetry` signals exclude the initial HTTP attempt, and non-retried errors emit no `doBeforeRetry` for a next attempt.

To count real HTTP traffic, prefer server journals or HTTP-transport instrumentation. Inside adapters, place `Mono.defer`/retry listener counters at the right operator position to measure **client attempts**.

## 26. Suggested Test Matrix: Responses, Retries, Counts, and Side Effects

| Code | Given | When | Then / primary evidence |
| --- | --- | --- | --- |
| `HTTP01` | Inventory 201 | Single POST | 1 request, ID parsed cleanly |
| `HTTP02` | 503→201 | Retry max=2 | 2 requests, identical operation key |
| `HTTP03` | 503→503→201 | Retry max=2 | 3 requests, success |
| `HTTP04` | Always 503 | Retry max=2 | 3 requests, exact exhaustion error |
| `HTTP05` | HTTP 400 | Invalid reserve request | 1 request, no retry |
| `HTTP06` | HTTP 401 | Invalid token | No blind retry; refresh flow if contracted |
| `HTTP07` | HTTP 403 | Forbidden | 1 request, no retry |
| `HTTP08` | HTTP 404 | Missing resource | Policy does not retry unless special contract |
| `HTTP09` | HTTP 409 | Idempotency/optimistic conflict | Mapped/re-read per policy; no duplicate |
| `HTTP10` | HTTP 429 + Retry-After | Quota throttled | Delayed/skipped per budget, exact request count |
| `HTTP11` | HTTP 503 + Retry-After | Server-advised delay | Clear delay policy, within deadline |
| `HTTP12` | Persistent HTTP 500 | Reserve | Bounded retries; accurate policy classifier |
| `HTTP13` | Malformed JSON 200 | Reserve | Decode failure, no false confirm |
| `NET01` | DNS failure | Client request | Client attempts may be > 0, server sees 0 |
| `NET02` | Connection refused | Client retry | Bounded attempts, no HTTP status |
| `NET03` | Read timeout after request | Client retry | Server may have received request, same operation key |
| `NET04` | TLS trust failure | Client request | Fails securely without disabling hostname verification |
| `POL01` | Fixed backoff | Multiple retries | Attempt count and reasonable delay lower bounds |
| `POL02` | Exponential + cap | Multiple retries | Computed delays respect policy cap |
| `POL03` | Jitter enabled | Multiple operations | Valid delay range, no exact timestamp required |
| `POL04` | Overall budget < sum of delays | Retrying operation | Stops sending requests past budget |
| `POL05` | Circuit OPEN | New request | Local rejection, 0 outbound HTTP |
| `POL06` | Subscription cancelled mid-backoff | WebClient retry | No further requests sent post-cancel per scope |
| `IDEM01` | 503→201 same operation | Retry | All requests share `Idempotency-Key` |
| `IDEM02` | Provider commits, response lost | Retry | Single business reservation if provider idempotent |
| `IDEM03` | Two distinct operations | Two distinct keys | Neither reuses the other's cached outcome |
| `FLOW01` | Kafka delivers event once | HTTP client 3 attempts | 3 HTTP requests, 1 committed Order effect |
| `FLOW02` | Kafka redelivers same event | HTTP attempts per delivery | Total count per layer; business effect deduplicated |
| `FLOW03` | Outbox committed, Inventory 503 | Consumer retries/fails | Correct retryable outbox/inbox/Order state |
| `FLOW04` | Inventory 201 after retries | Consumer commits DB | Order eventually `CONFIRMED` |
| `CI01` | Parallel test run | Per-test WireMock/IDs | Never counts another test's requests |
| `CI02` | Spring context reused | Container changes port | Client never targets a stopped endpoint |

A balanced test suite does not turn every row into a full-flow `@SpringBootTest`. Use **unit tests** for policy math, **HTTP adapter integration** for request counts/wire format, and **full-flow integration** for Kafka/PostgreSQL/outcomes. Test names should state the boundary clearly.

## 27. Reviewable Retry Test Design Process

### Step 1 — State the Exact Contract

Write down:

```text
Operation            = Reserve stock for order
HTTP method/path     = POST /reservations
Retryable HTTP       = 503, 429 (with bounded Retry-After)
Nonretryable HTTP    = 400, 401, 403
Transport retry      = selected transient connect/read errors
Maximum attempts     = 3 INCLUDING first
Backoff              = 100 ms, then 200 ms, capped
Jitter               = production enabled; test deterministic
Overall deadline     = bounded by operation SLA
Idempotency key      = stable per order reservation operation
On retries exhausted = mark retryable state / propagate domain error
Proof of HTTP count  = WireMock requests received
Proof of business    = committed state / provider idempotency ledger
```

This is an **illustrative policy**—never assume 429/503 always retry on every API. Adapt to SLAs, rate-limit agreements, and operation safety.

### Step 2 — Verify One Successful Request First

Before testing retries, test a single `201`: right path/headers/JSON, right DTO decoding. Skipping this step makes serialization bugs masquerade as retry policy bugs.

### Step 3 — Verify Response Sequences Through a Real HTTP Server

Use WireMock scenario `503→503→201`, run the adapter with real retry config, and assert:

- Success response.
- Server received **exactly three** POSTs.
- All requests shared the operation key and exact body.
- No extra attempts after success.

### Step 4 — Verify Non-Retry and Exhaustion Cases

Test HTTP 400 → 1 request, always 503 → 3 requests then error, 429 → delay policy; use dedicated network faults for connect/read timeouts.

### Step 5 — Verify Deadlines and Backoff

Unit-test policy math for delays/jitter/budgets; run HTTP tests with timing tolerances or scheduler injection as needed. Never rely on `sleep` to wait for exact request counts.

### Step 6 — Integrate Kafka/PostgreSQL When Business Scope Requires

Start PostgreSQL/Kafka Testcontainers and Inventory WireMock with isolated order/event IDs. Enable the real publisher/consumer, await readiness, inject 503→success, and assert **Order committed CONFIRMED** plus counts at **both Kafka and HTTP layers**. On broker redelivery, preserve the operation key and ensure zero duplicate side effects.

### Step 7 — Verify Re-Runs and Parallel CI Execution

Re-run tests in different orders and across multiple iterations. Reset per-class WireMock state cleanly, stop per-test servers only after retry flows finish, and never clean PostgreSQL before workers go quiescent. When sharing a broker/DB, namespace keys/topics/groups and track data ownership strictly.

### Step 8 — Report Scoped Evidence and Conclusions

Report "three requests received by WireMock, parsed final 201, stable idempotency key" rather than "production Inventory always retries safely without duplicate reservations." Without running the real provider with persistence, **provider deduplication remains unproven**.

## 28. Troubleshooting When Actual Call Counts Differ from Expectations

```mermaid
flowchart TD
    A["HTTP request count test differs from expected"] --> B{"How many requests did WireMock receive?"}
    B -->|"0 requests"| C["Check base URL, DNS/TCP/TLS, app context, circuit OPEN"]
    B -->|"1 request"| D{"Retryable error? Did retry policy/proxy trigger?"}
    B -->|"More than expected"| E["Check nested retries, Kafka redelivery, redirects, multiple subscriptions"]
    B -->|"Right count"| F{"Are headers/body and business effects right?"}
    C --> G["Compare client attempt counter with server journal"]
    D --> H["Inspect exception classifier, operator order, @Retryable proxy"]
    E --> I["Count by operationId, eventId, deliveryAttempt"]
    F -->|No| J["Check idempotency, JSON, DB commit, provider state"]
    F -->|Yes| K["PASS within proven boundary"]
```

### Failure A: `maxAttempts=3` Yet WireMock Receives One Request

Check whether 503 was mapped into a normal response. With `RestClient`, if `onStatus` does not throw, `RetryTemplate` sees no failure to retry. With `WebClient`, `onErrorResume` placed **before** `retryWhen` absorbs the error into a fallback so retries never fire. Other causes: the adapter method was mocked, or `@Retryable` self-invocation bypassed the proxy.

### Failure B: WebClient `Retry.backoff(2)` Produces Four HTTP Requests

Check whether the last request triggered an HTTP redirect or internal client/proxy retry, or if the test subscribed to the publisher **twice** (once to log, once to assert). Check operator placement: are both WebClient `retryWhen` and wrapper Spring Retry active? If Kafka redelivered the event, a single test class can also see higher HTTP counts even when the adapter obeys policy.

### Failure C: WireMock Receives 0 Requests While Retry Counter Is 3

The client may be failing at DNS, TCP connect, TLS, or circuit breaker before reaching the stub. Print sanitized effective base URL, verify `getHost()/getMappedPort()`, Docker network namespaces, and container readiness. Never change `verify(3)` to `verify(0)` just to ignore missing connectivity.

### Failure D: `503→201` Passes Alone, Fails in Full Suite

WireMock scenario state or request journals may remain from earlier tests; concurrent methods may reset a shared server; WebClient may hold a stale port; or background retries arrive post-teardown. Give tests isolated servers, reset state along proper lifecycles, wait for retry flows to go quiescent, and use unique operation IDs.

### Failure E: Three Requests Happened, Yet Order Stays PENDING

An HTTP success does not mean the Kafka consumer committed PostgreSQL. Check consumer transactions, outbox, event delivery, response decoding, state machine, and eventual completion. Use `Awaitility` on committed DB/HTTP GET; if the provider returned success missing `reservationId`, never transition to `CONFIRMED`.

### Failure F: Three Requests, Same Status, Yet Three Real Reservations

HTTP counts matched while **idempotency broke**. Check whether the key changed across retries, whether the provider actually deduplicates with sufficient TTL, whether the body mutated, and whether the server caches outcomes per key. Count reservations in the provider test DB or a verified stateful API—not just WireMock response sequences.

### Failure G: 100 ms Backoff Measures 150–300 ms

That can be normal scheduling and network overhead. Server-arrival intervals include previous response handling and next request transmission. Assert lower bounds and overall deadlines rather than exact milliseconds. Conversely, if delays are **consistently smaller than configured** or zero, check if the retry engine fell back to immediate retries or ignored `Retry-After`.

### Failure H: After Test Cancels, WireMock Still Receives POSTs

Check for a second subscription, retry scheduler in another service, Kafka redelivery, or a request already in flight before cancel that reached the server late. Use correlation IDs/timestamps and observe cancellation on both client and server. Never assume a single `thenCancel()` automatically revokes all HTTP side effects.

### Failure I: Repeated HTTP 429s Despite `Retry-After`

The framework does not auto-read the header, or a parser mistook seconds for milliseconds or failed on HTTP-dates. Check rate-limit policy, overall deadline, and retry scheduler. When quota wait exceeds the deadline, stop/defer rather than hammering the provider.

### Failure J: Retry Exhaustion Returns HTTP 500 Yet Order Committed

This can happen with **committed-before-external-failure**: the Order persisted and a worker called Inventory post-commit. Retries of `POST /orders` by callers must use idempotency to avoid creating duplicate orders. Check committed Order/outbox and retryable states before assuming 500 means rolled back.

## 29. Hands-On Exercises and Self-Check Questions

### Exercise A — Counting Requests via Real WebClient

Start dynamic-port WireMock with `503→503→201`, using `WebClient` and `Retry.backoff(2, 100ms)`:

1. Send `POST /reservations` over the real network and parse the JSON response.
2. Assert final HTTP success and non-empty `reservationId`.
3. Assert the journal received **three** POSTs with identical operation key and body.
4. Change `Retry.backoff(2,...)` to `Retry.backoff(3,...)` and explain how max total attempts change.
5. Add a `Mono.defer` counter to compare subscriptions against stub-received HTTP requests.

### Exercise B — Non-Retryable Errors and Exhaustion

Stub fixed responses: 400, 401, 503, 429:

- For 400/401: when token refresh is absent, assert **exactly one request**.
- For always 503: `maxRetries=2`, assert **three requests** and exhaustion/domain error.
- For 429 + `Retry-After`: unit-test parser/delay policy separately, then send real HTTP and verify behavior.
- Try malformed JSON with status 200; confirm parse errors are not retried unless contractually justified.

### Exercise C — RestClient and Spring Retry

Write `InventoryRestClient` using `RetryTemplate.maxAttempts(3)`. Run the same WireMock scenario and count three requests. Then switch to `@Retryable` on a Spring bean; call the method directly via `new` versus through the Spring proxy and observe why AOP retry skips the first invocation.

### Exercise D — Read Timeouts and Actual Call Counts

Have WireMock accept the request and delay response 2 seconds while the client has a 500 ms response timeout:

1. Assert the client emits a timeout/transport error per adapter policy.
2. Check whether WireMock still received the request despite the client missing the response.
3. If retrying, preserve the idempotency key.
4. Explain why you cannot conclude the provider did not create the reservation.
5. Propose provider-state verification for a single reservation across multiple attempts.

### Exercise E — Nested Kafka and HTTP Retries

Use PostgreSQL/Kafka Testcontainers + Inventory WireMock:

1. Create committed order and outbox with a unique `eventId`.
2. Kafka consumer picks up event, WebClient retries three times and fails; consumer receives one controlled redelivery.
3. Count consumer deliveries and HTTP requests by `eventId`.
4. Let the next retry succeed and assert Order eventually becomes `CONFIRMED`.
5. Verify idempotency key never changed across deliveries/attempts.
6. Verify only one committed business effect and ensure cleanup leaves other test data untouched.

### Exercise F — Backoff, Jitter, and Overall Deadlines

Write a pure policy returning delays for retry attempts 1–3 with exponential multiplier 2 and a max cap. Verify:

- Delays never exceed the cap.
- Jitter stays within policy bounds (never hardcode random values).
- `Retry-After: 3` parses as three seconds, not 3 ms.
- When projected delay exceeds remaining deadline, no further HTTP attempt fires.
- When the circuit breaker is OPEN, zero outbound HTTP requests occur.

### Self-Check Questions

1. How do Spring Retry's `maxAttempts=3` and Reactor's `Retry.max(3)` differ?
2. Why does `verify(inventoryGateway.reserve())` once fail to prove only one HTTP request occurred?
3. Why can a connection refusal produce three retry attempts while WireMock sees 0 requests?
4. How does retrying 503 differ from retrying 400?
5. Do all HTTP client libraries automatically honor `Retry-After`?
6. With jitter enabled, why should you avoid asserting two requests are exactly 100 ms apart?
7. Why does generating `Idempotency-Key` inside a resubscribed `Mono.defer` risk duplicate reservations?
8. Does `WebClient.retryWhen` also retry operations placed earlier in the publisher chain?
9. How does Spring self-invocation affect `@Retryable`?
10. If Kafka delivers the same event twice and each delivery executes three HTTP attempts, what is the simple upper bound?
11. Does HTTP server 201 prove the Order consumer committed `CONFIRMED` to PostgreSQL?
12. During an HTTP write timeout, could the provider have committed the effect?
13. Why should `CircuitBreakerOpenException` not be mistaken for Inventory HTTP 503?
14. What do real-socket tests against WireMock prove that contract verification/provider tests still need to check?
15. If parallel tests concurrently reset a shared WireMock scenario, what false passes/failures can occur?

## 30. Pre-Merge Checklist for HTTP Retry Integration Tests

- [ ] Policy explicitly distinguishes **max attempts including first** vs. **max retries after first**.
- [ ] Retryable statuses/exception types are explicitly classified; 400/401/403 are never retried blindly.
- [ ] **Per-attempt timeouts**, total backoff, and **overall operation deadline** are accounted for.
- [ ] Backoff/jitter are capped; `Retry-After` follows contract rather than assumed magic.
- [ ] Policy math/scheduler tests are separated from real-HTTP transport tests subject to timing jitter.
- [ ] Real HTTP client calls dynamic-port WireMock/MockWebServer instead of only Mockito method verification.
- [ ] Request journal verifies count, HTTP method, path, headers, body, and operation key.
- [ ] Tests distinguish **client attempts** from **requests actually received by the server**.
- [ ] `503→503→201` success scenario verifies three requests per sample policy.
- [ ] Always-503 exhaustion scenario verifies exact request budget.
- [ ] 400/validation non-retry scenario verifies exactly one request.
- [ ] 429/`Retry-After` tests exist if required by provider contract.
- [ ] DNS/TCP/TLS/read timeout tests exercise the exact fault layer when in scope.
- [ ] `WebClient` `retryWhen` sits at the right operator position to avoid replaying persistence side effects.
- [ ] Spring Retry `@Retryable` is invoked through a proxy when using AOP; tests do not just call `new`.
- [ ] All attempts of an operation send the same idempotency key; separate tests use distinct keys.
- [ ] HTTP request counts are **not confused** with created business reservations.
- [ ] On write timeouts, tests never assume the provider did not process the request.
- [ ] Kafka retries/redeliveries and HTTP retry budgets are evaluated together to avoid amplification.
- [ ] Full-flow tests read **committed PostgreSQL state** post-workflow rather than stopping at HTTP 202/Kafka ack.
- [ ] WireMock scenarios/journals reset cleanly within scope without disrupting parallel cases.
- [ ] Context caches and Testcontainers lifecycles never retain stopped container base URLs/ports.
- [ ] CI never accidentally calls production/staging endpoints or uses real credentials.
- [ ] Cleanup waits for retry tasks to go quiescent and deletes only test-owned orders/events/resources.
- [ ] Failure logs record status/error sequences, request counts, and sanitized correlation IDs without leaking tokens/PII.
- [ ] Test names and reports clarify whether they prove pure policy, stub HTTP counts, or full-flow business effects.

## 31. Summary

**Retries, backoff, and actual call counts** cannot be verified by asserting only "eventually succeeded." Separate business calls, callback executions, retries, subscriptions, physical HTTP requests, and business side effects. In Spring Retry, `maxAttempts=3` normally includes the initial call; in Reactor, `Retry.max(2)` can produce three subscriptions/HTTP exchanges. Backoff, jitter, `Retry-After`, and overall timeouts determine **latency cost and downstream load**, not just test-passing parameters.

Use **JUnit 5 and HTTP stubs on real sockets** to count server-received requests, check status sequences, headers/bodies, and idempotency keys. Separate HTTP 503 tests from DNS/TCP/TLS failures because three client attempts do not always equal three provider requests. In Order systems with Kafka and PostgreSQL, also account for **redeliveries, committed transactions, nested retries, and provider side effects**; an HTTP request can create a reservation even when the response times out. Combining **Spring TestContext, Testcontainers, isolated fixtures, bounded polling, and scoped cleanup** keeps the suite trustworthy in CI. The most accurate conclusion from a retry test is: **at the specified boundary, exactly the permitted attempts/requests occurred, within the retry budget, carrying the same operation identity, and producing the contracted final business state**.
