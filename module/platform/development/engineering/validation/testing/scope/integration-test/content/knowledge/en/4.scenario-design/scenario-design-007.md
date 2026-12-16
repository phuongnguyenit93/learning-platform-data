# Testing Slow, Unavailable, or Invalid-Response Dependencies

## 1. Why Is Testing Dependency Failures Core to Integration?

A service may run cleanly when the database, message broker, and external APIs respond fast, yet fail when a dependency hangs, returns `503`, drops connections, or returns JSON violating the contract. These failures typically occur at **integration boundaries**, where real behavior depends on HTTP clients, connection pools, timeouts, transactions, retries, message delivery, and error classification.

In module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, the goal is to learn integration test design to verify real interactions across APIs, services, databases, messaging, and external dependencies. We use **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixtures, transactions, and data isolation to build CI-repeatable test suites. In this lesson under **Scenario Design**, the focus is turning three failure categories—**slow**, **unavailable**, **invalid responses**—into scenarios with explicit inputs, expectations, and evidence.

After this lesson, you can:

- Distinguish slow responses, timeouts, connection errors, server errors, and contract-violating responses.
- Build test matrices structured by **fault point → expected reaction → data invariants → observation method**.
- Use HTTP stubs and fault proxies for controlled fault injection while keeping the Spring HTTP client, database, and transactions real.
- Verify retry/backoff, timeout budgets, idempotency, and handling of uncertain outcomes.
- Verify final state of asynchronous flows with Awaitility and keep tests stable in CI.

**Principle:** Dependency failure tests must specify **what correct system behavior looks like when a dependency fails**, not merely prove that an exception was thrown.

## 2. Example Flow and Assumed Contract

Suppose the Order service accepts order creation requests. Once the order-and-outbox transaction commits, a publisher sends `order.created` to Kafka. A consumer receives the event and calls Inventory over HTTP to reserve stock, then updates order status in PostgreSQL.

```mermaid
flowchart LR
    CL[Client] -->|POST /orders| API[Order API]
    API --> S[Order Service]
    S -->|transaction| DB[(PostgreSQL: orders + outbox)]
    DB --> P[Outbox Publisher]
    P --> K[(Kafka)]
    K --> C[Reservation Consumer]
    C -->|POST /reservations| I[Inventory API]
    C -->|update| DB
```

A valid reservation request, per example:

```http
POST /reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-8b2f

{"orderId":"order-8b2f","sku":"BOOK-01","quantity":2}
```

Expected successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"reservationId":"res-290","status":"RESERVED"}
```

Assume the following state machine for writing tests. This is an **illustrative design**; replace states and policies with your project's real contract.

| Status | Meaning |
| --- | --- |
| `PENDING_RESERVATION` | Order created, reservation outcome not yet determined |
| `RESERVED` | Inventory confirmed stock reservation and app persisted the result |
| `REJECTED` | Inventory confirmed a business error preventing reservation, e.g., out of stock |
| `RETRY_SCHEDULED` | Transient error; system scheduled a later retry |
| `REQUIRES_REVIEW` | Outcome cannot be safely determined or untrusted data received; needs observable handling/reconciliation |

Assume the application applies:

- Connect timeout: `500 ms`; read/response timeout: `800 ms` per HTTP call.
- Maximum **3 attempts** per processing cycle, including the initial attempt; bounded exponential backoff.
- 5xx errors, connection resets, and timeouts are **retry candidates**; 409 out-of-stock is a non-retryable business error.
- Transition to `RESERVED` only on HTTP success **and** response validation pass (e.g., non-empty `reservationId`, `status=RESERVED`).
- Every retry uses the **same idempotency key** for the same reservation operation.
- When it is unknown whether Inventory processed the request, never conclude “not reserved.”

These numbers are **illustrative test configurations**. Real systems must choose values based on SLAs, request deadlines, retry policies, Inventory limits, and measured real latency. For instance, if the client times out after 2 seconds while the consumer may retry for 30 seconds, the API should communicate asynchronously rather than holding an HTTP connection until completion.

## 3. Error Classification: Same Symptom, Different Meaning

| Category | Concrete Situation | What the Test Must Distinguish |
| --- | --- | --- |
| **Slow but succeeds** | Inventory returns 200 after 300 ms, below 800 ms timeout | App waits successfully; no unnecessary retry |
| **Slow beyond threshold** | Inventory returns 200 after 1,500 ms | HTTP client times out; Inventory may still have executed side effect |
| **Cannot connect** | Connection refused, DNS failure, proxy cuts socket | No HTTP response; do not confuse with 5xx codes |
| **Transient HTTP error** | 503 Service Unavailable, 502/504 gateway | Retry per policy; do not label as business rejection |
| **Rate limited** | 429 with `Retry-After` if contract supports it | Respect retry policy and budget; avoid amplifying load |
| **Business error** | 409 out of stock or 422 invalid business request | May be terminal; never retry infinitely |
| **Malformed JSON syntax** | 200 with body `{"status":` | Parser reports error; must not convert to success |
| **Schema-invalid JSON** | Missing `reservationId`, wrong types | Validate before writing success state |
| **Semantic error** | 200 with `status="FAILED"` even though mapper succeeds | Do not infer success solely from 2xx |
| **Contradictory response** | `orderId` in body mismatches request; invalid signature | Never apply result to wrong order |
| **Uncertain outcome** | Server succeeded then socket dropped before response | Retries must be idempotent or have reconciliation |

An `HTTP 200` does not guarantee business success. An `HTTP 503` does not prove the network connection dropped. A timeout does not prove the receiver **did nothing**. Distinguishing these three keeps assertions meaningful and prevents double reservations.

### Distinguishing Timeouts by Layer

**Connect timeout** bounds connection establishment time. **Read/response timeout** bounds waiting for data per client implementation; in some clients, it measures gaps between incoming byte chunks rather than total **entire** request time. **End-to-end deadline** bounds total time a workflow may spend on retries, queuing, and processing.

For example, if each attempt has an 800 ms read timeout, up to 3 attempts, and backoffs of 200 ms then 500 ms, total duration can exceed `3 × 800 + 200 + 500 = 3,100 ms` once connect timeouts, serialization, queuing, and overhead are included. Never set a business flow's time budget simply by adding isolated timeout numbers; measure the entire path and enforce an overall deadline.

## 4. Define Business Invariants Before Writing Tests

The most important requirement when dependencies fail is that **data must never enter an invalid state**. In the Order–Inventory example, invariants include:

1. An order must never transition to `RESERVED` unless the app received and validated a successful reservation response.
2. One `orderId` uses one stable idempotency key across all retry attempts of the same operation.
3. After transient failures, orders do not vanish; the system leaves traces for retry, DLQ, or reconciliation per contract.
4. Definitive business errors like out-of-stock must not retry infinitely.
5. HTTP request count may exceed one, yet the **number of business reservation effects** must obey the idempotency contract.
6. A response for order A must never update order B, even if JSON parses cleanly.
7. Avoid holding a database transaction open across slow external HTTP calls when architecture allows splitting transactions. If transactions span steps, verify commit/rollback and locking per design.

Express these invariants through **database state, outbox/retry state, request journals, and correlation IDs**, not solely `verify(mock).call()`.

## 5. Designing the Scenario Matrix

Each row below is a **separate scenario** with a clear fault point and observable outcome. Avoid merging them into one large test where root causes become indistinguishable.

| Code | Dependency Condition | Expected Outcome | Observable Evidence |
| --- | --- | --- | --- |
| `S01` | Valid 200, fast response | `RESERVED`, no retry | DB accurate, HTTP request has key |
| `S02` | Valid 200 before timeout with delay | `RESERVED` | No spurious timeout, no resend |
| `S03` | 200 arrives after read timeout | Retries / `RETRY_SCHEDULED` per budget, not prematurely `REJECTED` | Timeout recorded, key unchanged |
| `S04` | Two 503s, third returns 200 | Eventually `RESERVED` | Attempt count and backoff match |
| `S05` | Continuous 503 exceeding budget | No infinite loop; enters recoverable state/mode | Retry count capped, event traceable |
| `S06` | Connection refused | Connection error classified and handled | No fake HTTP status, pending retry state |
| `S07` | Server closes socket mid-response | Outcome uncertain; idempotent handling | Same key on retry; no double reservation |
| `S08` | 409 out of stock per contract | `REJECTED` | Not sent to retry queue for permanent error |
| `S09` | 200 with malformed JSON syntax | Not `RESERVED`; protocol error recorded | DB writes no fake reservation, parse error logged |
| `S10` | 200 missing required field | Not `RESERVED`; no NPE losing the event | Validation/error state recorded |
| `S11` | 200 with wrong field/enum type | Not `RESERVED` | Does not ignore error via arbitrary defaults |
| `S12` | 200 with another order's `orderId` | Wrong order not updated | Correlation check/validation protects DB |
| `S13` | 429 with `Retry-After` | Behaves per rate-limit policy | Does not retry rapidly in a tight loop |
| `S14` | Event redelivery after timeout | No double business reservation | Stub/provider idempotency + accurate final DB |
| `S15` | Concurrent orders, one times out | Fault isolated per order | Fast orders unaffected by slow order's state |

**Note:** This table reflects an **assumed contract**. For example, `503` may be retried in one application and not in another; parse errors might route to DLQ instead of `REQUIRES_REVIEW`. On real projects, write expected results from the agreed API docs and state machine.

### Using Given–When–Then per Case

**S09 – Malformed JSON Syntax**

- **Given:** an order is `PENDING_RESERVATION`; Inventory stub returns HTTP 200 with body `{"status":`.
- **When:** consumer calls Inventory using the application's HTTP client.
- **Then:** parser reports an error, order is **not** `RESERVED`; system persists/marks error per policy and preserves traceability via `orderId`, `eventId`, attempt count.

**S03 – Dependency Slower Than Timeout**

- **Given:** client response timeout 800 ms, stub delays 1,500 ms, every request carries an idempotency key.
- **When:** consumer processes the order event.
- **Then:** one or more attempts time out; application obeys retry budget and does not mark reservation succeeded just because the stub received the request. If a later retry succeeds, final outcome is `RESERVED` with no double reservation effect.

**S04 – Two 503s Followed by 200**

- **Given:** stub uses a stateful scenario returning `503` on the first two requests, then valid `200`.
- **When:** consumer is triggered.
- **Then:** system retries per policy, reaches `RESERVED`, uses the same idempotency key, and creates no extra order records.

## 6. Choosing Fault Simulation Tools at the Right Layer

| Tool | Suitable When | Limitations to Know |
| --- | --- | --- |
| **WireMock** / **MockWebServer** | Testing real HTTP requests, slow responses, 503, bad bodies, headers | Fake server: does not prove real API always obeys the contract |
| **Testcontainers PostgreSQL** | Testing persisted retry/status state, transactions, migrations, unique constraints | Does not test network failures of HTTP dependencies |
| **Testcontainers Kafka** | Testing broker, listeners, serialization, retries/redelivery/offsets | Must isolate topics/groups; results are asynchronous |
| **Toxiproxy** (can run via Testcontainers) | Simulating latency, packet loss, bandwidth limits, socket resets/drops | Proxy must sit on the network path; proxy errors can differ from app errors |
| **Spring TestContext** | Loading configuration, DI, test profiles, real HTTP clients | Watch context cache holding stale dynamic properties or test state |
| **JUnit 5 + Awaitility** | Structuring tests and awaiting final states | Observes only; does not solve races or idempotency itself |

**Environment design principle:** keep the **application's client side** real at whichever boundary is under test. If testing HTTP behavior, run a stub server over sockets rather than `@MockBean`/mocking a Java interface. If testing TCP-level timeouts, use a fault-injecting network proxy rather than merely returning `503` (since 503 is still a complete HTTP response).

```mermaid
flowchart TB
    T[JUnit + Spring TestContext] --> APP[Application and real HTTP client]
    T --> DB[(PostgreSQL Testcontainers)]
    T --> K[(Kafka Testcontainers)]
    APP --> DB
    APP --> K
    APP --> PX[Network fault proxy - per test]
    PX --> STUB[WireMock / MockWebServer]
    APP -. "Cases needing only HTTP status/body" .-> STUB
```

For tests covering only the HTTP adapter, you do not need to start Kafka and the database. Write an `InventoryClientIT` with a slim Spring context, while `ReservationConsumerIT` and `OrderFlowIT` use real broker/database. Splitting this way speeds up diagnosis and cuts CI runtime.

## 7. Setting Up the Environment with JUnit, Spring TestContext, and WireMock

Below is a **skeleton** configuration for a Spring Boot app. Property names, entities, helpers, and statuses belong to the illustrative system; replace them with your project's real APIs.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryDependencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @RegisterExtension
    static final WireMockExtension inventory =
        WireMockExtension.newInstance()
            .options(wireMockConfig().dynamicPort())
            .build();

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("inventory.base-url", inventory::baseUrl);
        registry.add("inventory.connect-timeout", () -> "500ms");
        registry.add("inventory.response-timeout", () -> "800ms");
    }

    // Project injects appropriate collaborators, fixtures, and assertion helpers.
}
```

This template uses WireMock 3.x `@RegisterExtension`; Spring Boot, Testcontainers, WireMock, JUnit Jupiter, and PostgreSQL driver must be declared compatibly in your build. `@DynamicPropertySource` injects stub/container addresses into the Spring context. Other versions may vary extension or container registration syntax. **Never point test base URLs to Inventory staging/production.**

The `inventory.*-timeout` keys are **illustrative property names**: your production HTTP client must genuinely bind and enforce those values. If a test sets properties that the client ignores, a “tested timeout” scenario proves nothing. Verify your RestClient/WebClient/HTTP client factory setup and include a test that genuinely exceeds the limit.

For asynchronous consumers, `@SpringBootTest` needs proper Kafka config and environment; never let listeners connect to a shared off-machine broker. If testing only the client/adapter, disable or exclude unrelated background beans via intentional test configuration.

### Creating Fixtures That Distinguish Each Run

```java
String orderKey = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + orderKey;
```

Minimal fixtures should store: `orderId`, `eventId`, `sku`, `quantity`, `operationKey`, and initial status. Reuse the exact `operationKey` across all retries for that order; never generate a new UUID on **each attempt**.

If testing time-based expiry logic, inject a `Clock` to freeze business time instead of relying on `Instant.now()`. Real HTTP socket timeouts, however, still require real elapsed time or network control tools; a fake clock does not trigger socket timeouts in HTTP clients.

## 8. Testing Slow Dependencies

### 8.1. Slow Within Limits

First create a mild-latency baseline. With an 800 ms timeout, stub responds after 200 ms:

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(okJson("""
        {"reservationId":"res-1","status":"RESERVED"}
        """).withFixedDelay(200)));
```

Seed an order and trigger the consumer along the test's real path. Expectations:

- Order transitions to `RESERVED`.
- HTTP stub sees the request with matching path, body, and `Idempotency-Key`.
- **No unnecessary retry.** Attempt count can be verified from the request journal in an isolated environment.

If this baseline fails, do not trust timeout tests yet. The baseline confirms setup, serialization, and readiness before injecting faults.

### 8.2. Slower Than Read/Response Timeout

Set a 1,500 ms delay against an 800 ms client timeout:

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(okJson("""
        {"reservationId":"res-late","status":"RESERVED"}
        """).withFixedDelay(1500)));
```

Assert the exception directly on the HTTP method only in **adapter tests**; in consumer/flow tests, inspect persisted state per retry policy via an independent database query:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.RETRY_SCHEDULED);
    });
```

`loadOrderStatus()` is a helper reading committed data from a fresh transaction. This assertion assumes the application transitions to `RETRY_SCHEDULED` **after exhausting the current cycle's attempts**; if the system runs a delayed retry worker, tests must isolate the worker or observe state before the worker picks it up again.

**Pitfall:** The Inventory stub already received the request and may have executed side effects even though the client timed out. Therefore, timeouts must not turn into `REJECTED` or a reason to mint a fresh `Idempotency-Key`. This is an “uncertain outcome”; retries, status queries, or reconciliation must follow the Inventory contract.

### 8.3. Testing Overall Deadlines

Merely bumping timeouts to 30 seconds to turn tests “green” hides bugs. Set two distinct assertions:

1. A single HTTP call must fail **within the configured bound** when the dependency hangs.
2. The overall workflow must not retry infinitely or hold threads/connection pools forever.

Never assert `duration == 800 ms` because CI suffers scheduling jitter. Use **reasonable tolerance bounds**, log measured elapsed times, and focus on proving the timeout actually triggered; if the system enforces a total deadline, verify budget exhaustion via workflow state/telemetry.

## 9. Testing Unavailable Dependencies

### 9.1. HTTP 503 Then Recovery

WireMock supports stateful **scenarios** that transition across requests; use them to verify the system retries rather than failing immediately:

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .inScenario("inventory-recovers")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("second-attempt"));

inventory.stubFor(post(urlEqualTo("/reservations"))
    .inScenario("inventory-recovers")
    .whenScenarioStateIs("second-attempt")
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("recovered"));

inventory.stubFor(post(urlEqualTo("/reservations"))
    .inScenario("inventory-recovers")
    .whenScenarioStateIs("recovered")
    .willReturn(okJson("""
        {"reservationId":"res-ok","status":"RESERVED"}
        """)));
```

With a policy allowing 3 attempts in one cycle, tests should verify `RESERVED` after the third call, the request journal shows exact attempt count, and **the exact same** idempotency key was used. If Kafka retry mechanisms redeliver after a cycle, distinguish **HTTP** retry counts from **message** processing counts.

### 9.2. Continuous HTTP 503

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(aResponse().withStatus(503)));
```

Tests must verify the **retry limit**, not merely the final state. If the policy specifies 3 attempts then schedule later:

- No infinite retry loop saturating thread pools.
- Order enters `RETRY_SCHEDULED` or a contract-compliant recoverable state.
- `eventId` and retry metadata remain traceable.
- Metrics/logs distinguish `HTTP_503` from `INVENTORY_REJECTED`.

If a circuit breaker exists, add tests at the appropriate layer proving the breaker opens after the error threshold, subsequent requests fail fast, and it probes again when half-open time elapses. Avoid pushing the full circuit-breaker state machine into a slow end-to-end test; verify breaker policy separately with controllable clocks/test schedulers.

### 9.3. Real Network Failures: Connection Refused and Reset

Returning `503` from WireMock **cannot simulate** TCP connection refused. To verify network faults:

- Point the HTTP client at a controlled endpoint ensuring no listener exists on that port to trigger `Connection refused`; verify the setup never accidentally hits another service's port.
- Use Toxiproxy as an intermediary to inject latency, socket resets/drops, or cut traffic, with exact behavior depending on toxics/proxy and version.
- To test DNS failures, use a controlled resolver/test environment; avoid real DNS or domain names that might resolve in the future.

Run these in a separate network/integration test group so shared WireMock instances for other tests are untouched. Assert the system's classified error type (e.g., `CONNECT_FAILURE`, `READ_TIMEOUT`) and recoverable business state. Do not match exact exception messages verbatim because JDK, OS, HTTP clients, and runtimes alter phrasing.

### 9.4. 429 and Retry-After

If Inventory's contract returns `429 Too Many Requests` with `Retry-After`, test whether your logic **genuinely respects** the retry delay guidance and deadline limits. Immediately retrying on 429 can overload an already struggling dependency. If no 429 contract exists, specify how the app classifies it; never assume all 4xx codes are permanent errors.

## 10. Testing Invalid Responses

A dependency can be **network-healthy** yet send bad data. This group combines HTTP protocol checks, JSON mapping, validation, and database impact.

### 10.1. Malformed JSON Syntax

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"status\":")));
```

When the HTTP client receives the body, the parser must fail cleanly. The order must not become `RESERVED`; the parse error must map to an explicit internal error type, such as `INVALID_DEPENDENCY_RESPONSE`. If policy routes to DLQ/quarantine, tests must observe that outcome. Never let an unhandled `NullPointerException` prevent the consumer from acking/retrying per contract.

### 10.2. Valid JSON Violating Schema

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(okJson("""
        {"reservationId":null,"status":"RESERVED"}
        """)));
```

A payload that parses successfully is not necessarily valid. Illustrative test template:

```java
@Test
void missingReservationIdMustNotConfirmOrder() {
    String externalId = "it-" + UUID.randomUUID();
    inventory.stubFor(post(urlEqualTo("/reservations"))
        .willReturn(okJson("""
            {"reservationId":null,"status":"RESERVED"}
            """)));

    UUID orderId = createOrderAndDispatchEvent(externalId);

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(loadOrderStatus(orderId))
                .isEqualTo(OrderStatus.REQUIRES_REVIEW)
        );

    assertThat(loadReservationId(orderId)).isNull();
}
```

The helpers `createOrderAndDispatchEvent`, `loadOrderStatus`, `loadReservationId`, and `OrderStatus` are hypothetical APIs. This test is valid when the app actually routes responses missing `reservationId` to `REQUIRES_REVIEW`; if your project's policy differs, update the expected status while keeping the invariant **never confirm success from missing data**.

Besides null fields, also test:

- Empty or whitespace-only `reservationId`.
- Missing `status`, wrong type (`42` instead of string), or unknown enum value.
- Mismatched `Content-Type` per contract.
- Empty body or truncated response mid-stream.
- `orderId`/correlation ID in response mismatching the request (if returned by the API).
- A required field renamed in a newer API version.

For JSON with **unknown extra fields**, acceptance or rejection depends on mapper settings and backward-compatibility strategy. Never assume extra fields are errors if the contract mandates ignoring unknown fields.

### 10.3. Semantic Errors and Contradictory Responses

Suppose the dependency returns:

```json
{
  "reservationId": "res-123",
  "status": "REJECTED",
  "reason": "OUT_OF_STOCK"
}
```

If this is a valid format representing a business outcome, the app must handle it as a **rejection** despite HTTP 200; do not treat it as a parse error. Conversely, if the API contract mandates `REJECTED` must accompany HTTP 409, this is a **contract violation** to classify accordingly. Write tests from authoritative specs, never inferring field semantics purely from names.

For responses with the wrong business key, never update another order's row just because the response contains a plausible-looking ID. Beyond parsing, tests must verify cross-field validation and update conditions tied to the original `orderId`.

## 11. Retries, Idempotency, and Uncertain Outcomes

A special hazard with slow dependencies is: **the request may have created a side effect even though the client received no response**.

```mermaid
sequenceDiagram
    participant C as Reservation Consumer
    participant I as Inventory API
    participant D as Database
    C->>I: POST /reservations (key=reserve:order-1)
    I->>I: Reservation succeeded
    I--xC: Response lost / timeout
    C->>D: Record RETRY_SCHEDULED
    Note over C,I: Unknown whether Inventory completed
    C->>I: Retry with same key
    I-->>C: Outcome of recorded operation
    C->>D: Record RESERVED
```

If Inventory offers an idempotency contract, the same key and payload must map to the same reservation operation; the server must not create a second reservation. If the provider does **not** support idempotency, the app needs a status lookup or reconciliation flow; simply retrying does not prove a single-execution effect.

Distinguish:

- **At-least-once message delivery:** Kafka listeners may reprocess events.
- **At-most-once processing inside a component:** avoiding duplicates at consumer level can lose retry capability if marked before side effects occur.
- **Exactly-once business effect:** requires idempotency or matching transaction/reconciliation at the side-effect boundary; never inferred merely from broker or producer exactly-once settings.

When testing duplicates:

1. Send the same event twice or trigger consumer reprocessing after timeout.
2. Verify all HTTP calls use the exact same idempotency key.
3. Have the test stub/provider maintain an **effect ledger** keyed by idempotency key to measure actual reservations created.
4. Assert only **one** effect exists for that key and final database state is consistent.

WireMock's request journal proves the number of **calls**, yet counting two HTTP requests alone cannot prove the server reserved stock once. Testing effects requires a stateful/idempotent stub or a reconcilable provider sandbox.

### Do Not Unwittingly Hold DB Transactions Open Across Slow HTTP Calls

If `@Transactional` wraps the Inventory call, a 10-second timeout can hold DB connections, locks, and transactions open for 10 seconds. Asynchronous flows typically split:

1. Transaction A: persist pre-processing state and commit.
2. Call external HTTP without holding a long DB transaction, with explicit timeouts.
3. Transaction B: persist outcomes/retry metadata idempotently.

If architecture mandates special transaction semantics, verify commit/rollback boundaries match the design; never assume `@Transactional` gives HTTP and DB combined atomicity.

## 12. Reliable Assertions in Asynchronous Flows

### Observe State Instead of Fixed Sleeps

```java
// Flaky-prone: latency varies with CI, broker, GC, and network.
Thread.sleep(3000);
assertThat(loadOrderStatus(orderId))
    .isEqualTo(OrderStatus.RESERVED);

// Better: bounded polling on a business condition.
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.RESERVED)
    );
```

However, a negative condition like “never attempts a 4th retry” cannot be proven by observing at one instant. Rely on **terminal retry state**, scheduling records, or a policy-matched observation window. Also avoid asserting `RETRY_SCHEDULED` if a worker can immediately transition it back to active processing; control the scheduler/clock or observe a more stable state.

### Combining Three Evidence Sources

| Source | Example Assertions | Question Answered |
| --- | --- | --- |
| **HTTP stub journal** | Path/body/headers/key, call count, stubbed response | What did the app send? |
| **Real database** | `orders.status`, `reservation_id`, `retry_count`, `next_retry_at` | What outcome did the app commit? |
| **Messaging & telemetry** | Event ID/offset, DLQ, error logs/metrics, correlation ID | Is the workflow traceable and recoverable? |

Do not stop at `verify(client).post()` when the goal is HTTP/serialization integration. Do not read a JPA object sitting in the persistence context and assume another request/consumer thread committed. Re-query from an independent transaction or connection after expected completion.

### Timing Assertions Must Have Context

When verifying backoff, prefer testing policy/scheduler logic with a controllable clock to check retry schedules. In real-HTTP integration tests, assert only wide bounds tolerant of jitter, and log actual latency on failure. If `Retry-After` must be tested, measure request timestamps via the journal within a reasonable window while confirming total retry budget is respected.

## 13. Isolating Tests for CI Stability

### Shared Data and State

Fault-injection tests easily interfere with one another because state lives in multiple places: database, Kafka offsets, HTTP stub scenarios, circuit breakers, retry schedulers, and connection pools.

| Shared State | Risk | Mitigation |
| --- | --- | --- |
| PostgreSQL | Leftover orders, table locks, retry worker picks up wrong row | Per-test keys; isolated DB/containers; scoped cleanup |
| Kafka | Stale events from earlier tests, unexpected group offset/lag | Dedicated topics/groups and event IDs; await readiness |
| WireMock scenarios | Prior case leaves scenario in `recovered` state | Reset stubs/scenarios/request journal per test or use dedicated servers |
| Circuit breakers | One test trips breaker, impacting subsequent tests | Isolated instances/contexts or reset via supported test API |
| Schedulers | Delayed retry from previous test fires in new test | Controllable clock/scheduler, isolated data, stop jobs before cleanup |
| Spring TestContext cache | Reused context holds stale base URL or bean state | Stable context config, explicit lifecycles; `@DirtiesContext` only when truly needed |
| Network ports | Collisions during parallel CI runs | Dynamic ports, URLs injected from live servers/containers |

**Transaction rule:** `@Transactional` on a test method rolls back only operations in **the test's transaction**. HTTP server threads and Kafka listeners typically commit in separate transactions. Do not rely on test rollback as the sole cleanup for async flows. If a retry task keeps running after a test finishes, premature cleanup causes errors or recreates unexpected rows.

### Readiness and Wait Times

- Wait for containers, broker, consumer subscription/assignment, and HTTP stubs to be ready **before** emitting events.
- Use dynamic ports; never hardcode fixed ports on CI runners.
- Configure fixed test response timeouts; never rely on external networks.
- In retry tests, identify who drives retry schedules (app, Kafka listener, scheduler). Avoid overlapping retry layers whose combined budget is unknown.
- Set Awaitility timeouts high enough to absorb startup/runtime jitter, never arbitrarily high to hide races.
- Retain app logs, container logs, request journals, and DB state on failure.

### Grouping Tests by Cost

| Group | Scope | When It Runs |
| --- | --- | --- |
| Adapter integration | Spring HTTP client + WireMock, bad bodies, 4xx/5xx, delays | Every PR touching HTTP integration |
| Persistence/messaging integration | PostgreSQL/Kafka Testcontainers, retry state, event replay | Pre-merge CI or per affected module |
| Network fault integration | Toxiproxy, disconnects, socket resets | Scheduled CI and PRs modifying fault policies |
| Full-flow integration | API → DB/outbox → Kafka → HTTP stub → DB | Selected core scenarios pre-release |

Independent jobs can run in parallel once infrastructure is isolated. Avoid turning every malformed-JSON case into a multi-minute full-flow test. Small tests proving parser/validation, consumer tests proving retry state, and full tests proving real paths are much easier to diagnose.

## 14. Example Implementation of a Complete Scenario Set

Suppose the team needs to verify: **“When Inventory is slow or transiently failing, orders are not falsely marked successful; the system recovers once Inventory returns to normal.”**

Split into four cases:

**Case A — Baseline:** returns valid 200 immediately. Verify `RESERVED` state, one HTTP request, zero retries. If this fails, fix the test harness first.

**Case B — Slow but succeeds:** 200 ms delay against 800 ms timeout. Verify success without retries. This control confirms timeout settings behave reasonably.

**Case C — Timeout then recovery:** first attempt delays 1,500 ms, next returns 200. Verify idempotency key reuse, final state `RESERVED`; requires an effect ledger to prove no double reservation.

**Case D — Invalid response:** 200 missing `reservationId`. Verify order is not `RESERVED`, error is classified, and recovery/reconciliation trace matches policy.

Acceptance matrix across the suite:

| Criterion | Case A | Case B | Case C | Case D |
| --- | --- | --- | --- | --- |
| Real HTTP client used | ✓ | ✓ | ✓ | ✓ |
| DB state verified post-commit | ✓ | ✓ | ✓ | ✓ |
| Retry/idempotency verified | No retry | No retry | Same key, no double effect | Per parse-error policy |
| No false success recorded | ✓ | ✓ | ✓ | ✓ |
| Runs without real external services | ✓ | ✓ | ✓ | ✓ |

Develop cases in order **A → B → C → D**: verify happy path, add latency, add network/timeout faults, then add contract errors. When a test fails, fault scope is far narrower than injecting timeout, malformed JSON, and broker restarts in one test.

## 15. Practice Exercises and Self-Check Questions

### Practice Exercise

Design an `InventoryDependencyIT` class and a `ReservationConsumerIT` class for the example system:

1. Create unique `orderId` and `eventId` fixtures, configuring PostgreSQL and Kafka Testcontainers where needed.
2. Use WireMock for three stubs: `200` after 200 ms, `503` twice then `200`, and `200` with JSON missing `reservationId`.
3. Configure timeouts on the **real HTTP client** and verify retry/backoff policy.
4. For each case, read order state from the database post-commit; cross-check the request journal and idempotency key.
5. Add a timeout case occurring after the stub records the side effect; explain how to prove no double reservation happened.
6. Run repeatedly in CI, explicitly resetting WireMock state and avoiding test order dependencies.

### Reasoning Questions

1. Why does WireMock returning `503` fail to prove code handles `Connection refused`?
2. If the client times out at second 1 while Inventory actually reserved stock, what happens if the consumer retries with a new key?
3. Should a `200` response with `status="RESERVED"` and `reservationId=null` transition an order to `RESERVED`? Why or why not?
4. Why might asserting “HTTP called strictly once” be wrong in an at-least-once design?
5. How do you verify the retry budget stopped without relying on a fixed `Thread.sleep()`?
6. Why does rolling back a JUnit test transaction fail to clean up data committed by a Kafka consumer?
7. When a test fails intermittently in CI, which logs/metrics/IDs do you check first to distinguish environment faults from business logic bugs?

## 16. Scenario Quality Review Checklist

- [ ] Every case explicitly identifies the **fault point** (network, status, body, schema, semantics).
- [ ] Inputs, initial state, stub responses, and expected business outcomes are specified.
- [ ] Real HTTP client/Spring configuration is exercised at the target boundary.
- [ ] Transient errors, permanent errors, and uncertain outcomes are distinguished.
- [ ] Timeouts and retry budgets exist; no infinite retries or immediate retries when policy forbids them.
- [ ] The same idempotency key is preserved across attempts.
- [ ] Orders never transition to success on invalid responses or missing confirmation.
- [ ] Final state and retry metadata are read from an independent transaction/database.
- [ ] No reliance on fixed sleeps; uses condition polling with bounded timeouts.
- [ ] Fixtures, stub scenarios, DB, Kafka, and schedulers are isolated or properly reset.
- [ ] CI retains correlation IDs, DB state, request journals, and logs for investigation.
- [ ] Tested behaviors match real dependency contracts, not assumptions from self-authored mocks.

## 17. Summary

Testing slow, unavailable, or invalid-response dependencies requires **designing scenarios around contracts and business consequences**. Inject faults at the right layer (latency, timeouts, TCP, HTTP statuses, JSON, semantics), keep target boundaries real using Spring TestContext, Testcontainers, and real HTTP clients, and prove committed state, budgeted retries, and safe idempotency. A good integration test suite shows teams **how the system reacts and whether it recovers** when dependencies behave non-ideally, while staying stable in CI.
