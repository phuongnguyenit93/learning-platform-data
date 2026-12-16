# Injecting Errors at the Exact Dependency and Point in Time Under Test

> **Chapter:** Errors and Resilience  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests to verify real interactions between APIs, services, databases, messaging, and external dependencies. This lesson practices JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to test resilience mechanisms at **the exact failure boundary and timing** in CI.

## Learning Objectives

After completing this lesson, you will be able to:

1. Identify the dependency, operation, attempt, fault injection timing, and postconditions before writing a fault injection test.
2. Distinguish between **request not sent**, **dependency received but not yet processed**, **side effect occurred but response lost**, **DB committed**, and **broker acknowledged**.
3. Understand why a timeout does not equal a failed operation, a service exception is not always a DB commit failure, and an HTTP 503 does not guarantee the provider did not mutate state.
4. Choose the right tool for the target: WireMock, stateful fake provider, Toxiproxy, PostgreSQL Testcontainers, Kafka Testcontainers, or a failpoint.
5. Use Spring Boot, RestClient, JUnit, and WireMock to test **503 on the first attempt, 201 on the next**, verifying that the payload and idempotency key remain unchanged across retries.
6. Inject a read timeout at **the test's real dependency**, distinguishing a client timeout from a scenario where the provider may have already committed.
7. Verify PostgreSQL rollback when a failpoint is injected after SQL statements but before transaction commit.
8. Analyze the window where Kafka ack has occurred but the relay has not yet marked the outbox row as published; use a stable `eventId` and an idempotent consumer.
9. Write oracles with independent evidence: HTTP request journal, DB state, outbox row, Kafka record, processed-events, and business invariants.
10. Organize fault injection with a narrow blast radius, bounded deadlines, and safe reset/cleanup so it does not affect other CI runners.

## 1. Failures Must Be Located, Not Merely Triggered

Suppose `Enrollment API` creates a course enrollment, calls the Seat Reservation provider to hold a seat, writes to PostgreSQL, and publishes `EnrollmentCreated` via Kafka:

```text
POST /enrollments
  -> EnrollmentController
  -> EnrollmentService
       -> PostgreSQL: enrollment, outbox
       -> HTTP SeatReservationProvider
  -> OutboxRelay
       -> Kafka: EnrollmentCreated
  -> ProgressConsumer
       -> read model
```

A test that only sets `when(provider.call()).thenThrow(new RuntimeException())` and asserts HTTP 500 **does not prove** that the HTTP client sent a request, the DB rolled back, the provider created a reservation, or Kafka received a record.

A meaningful fault injection must answer:

- **Which dependency?** PostgreSQL, HTTP provider, Kafka producer, consumer, or scheduler.
- **Which operation?** `POST /holds`, `INSERT enrollments`, `COMMIT`, `KafkaTemplate.send`, or offset acknowledgement.
- **Which attempt?** The first attempt, the second retry attempt, or when the circuit breaker is already OPEN.
- **At what point in time?** Before the request, after the provider side effect, before DB commit, after broker ack, or after consumer DB commit.
- **What is observable?** WireMock journal, PostgreSQL row, outbox status, Kafka record, provider lookup, metric.
- **What is the postcondition?** No data written, one logical effect, pending retry, UNKNOWN, or eventual state converging correctly.

A sufficiently precise specification:

> When the Seat Reservation provider returns 503 on **attempt 1 before creating a hold**, the client retries exactly once using the **same Idempotency-Key**; on attempt 2 the provider returns 201. The test inspects both requests and the response data.

Another specification:

> When Kafka has appended event E but the relay fails **after acknowledgement and before updating the outbox**, a retry may publish E again; the consumer must create only **one business effect** keyed by `eventId`.

Two scenarios must not be merged into a single "retry test" because their side-effect characteristics and oracles differ.

## 2. Mapping the Boundaries of a Call

### 2.1. HTTP Timeline with Side Effects

```mermaid
sequenceDiagram
    participant A as EnrollmentService
    participant P as SeatReservationProvider
    participant L as Provider ledger
    A->>P: POST /holds, key=K
    Note over A,P: T1: request sent
    P->>L: Reserve one seat
    L-->>P: COMMIT hold H
    Note over P: T2: remote side effect committed
    P--xA: Response lost / read timeout
    Note over A: T3: outcome UNKNOWN
    A->>P: Query hold by key=K (if supported)
    P-->>A: Existing hold H
```

At T1 we cannot be sure the provider has processed the request. After T2, the provider **may have already completed** even though the caller reports a timeout. A retry with a new key could reserve an extra seat. Retrying with the **same key** is also safe only if the provider has an appropriate idempotency contract.

### 2.2. DB and Kafka Timeline

```mermaid
sequenceDiagram
    participant S as Service
    participant DB as PostgreSQL
    participant R as Outbox relay
    participant K as Kafka broker
    participant C as Consumer
    S->>DB: BEGIN + INSERT enrollment + INSERT outbox E
    DB-->>S: COMMIT success
    Note over S,DB: T1: local durable state
    R->>DB: Read pending outbox E
    R->>K: Send E, key=enrollmentId
    K-->>R: Broker acknowledgement
    Note over K,R: T2: Kafka accepted E
    R--xDB: UPDATE outbox published_at failed
    R->>K: Retry E (same eventId)
    K-->>C: E may be delivered twice
    C->>C: Inbox dedup + DB transaction
```

Failures before DB commit, failures after DB commit, failures before broker ack, and failures after broker ack require **separate tests**. No single generic Java exception faithfully represents all four.

### 2.3. Fault Location Table

| ID | Dependency | Injection Point | Possibility Side Effect Occurred | Primary Oracle |
| --- | --- | --- | --- | --- |
| F01 | HTTP provider | Connect fail before socket opens | No evidence request arrived | Client timeout/error type and outbound journal |
| F02 | HTTP provider | Attempt 1: 503 before reserve | Fake confirms no reservation | Retry count, key, response |
| F03 | HTTP provider | After reserve commit, before response | **Yes** at fake/provider | Query hold by idempotency key |
| F04 | HTTP provider | 400 validation | No reservation created per contract | No retry |
| F05 | PostgreSQL | After two INSERTs, before COMMIT | Not committed | Both rows rolled back |
| F06 | PostgreSQL | After COMMIT, before status/response | Committed | Requery by business key |
| F07 | PostgreSQL | Connection lost during COMMIT | May be **unknown** | DB state/reconciliation |
| F08 | Kafka producer | Serializer fail before broker | No bytes sent | Outbox pending |
| F09 | Kafka relay | After ack, before `markPublished` fails | Broker has event | Same `eventId`, inbox dedup |
| F10 | Kafka consumer | After DB commit, before offset commit | Business effect exists | Redelivery, no duplicate |
| F11 | Scheduler | After worker commit, terminal audit fails | Job effect exists | RUNNING/UNKNOWN, reconciler |
| F12 | Payment provider | Charged, then response timeout | Payment may have succeeded | Provider lookup/idempotency |

**Do not treat a single HTTP status or thrown exception as sufficient evidence for every system.** Always define expected state at each resource.

## 3. Classify Errors Before Choosing Retry

| Error Category | Examples | Suggested Policy | What Must Be Checked |
| --- | --- | --- | --- |
| **Transient** | HTTP 503, some 429s, lock contention | Bounded retry, backoff/jitter | Retry only when operation is safe |
| **Permanent** | HTTP 400, schema mismatch, business constraint | Do not retry same payload indefinitely | Single attempt or error mapping |
| **Ambiguous** | Read timeout after POST, lost ack/response | Reconcile or retry **with same business key** | Do not report definite failure |
| **Capacity** | Pool exhausted, 429, queue full | Backpressure, shed load, circuit/bulkhead | Do not cause a retry storm |
| **Security** | 401/403, TLS/mTLS failure | Fix permissions/config, do not fail-open | Do not bypass authentication |
| **Consumer poison** | Invalid codec/schema payload | Quarantine/DLT per policy | Do not block partition indefinitely |

### 3.1. HTTP 503 Differs from Read Timeout

`503 Service Unavailable` means the caller received an **HTTP response**. It **does not by itself confirm** that the provider has not executed any side effect: some services might commit and then fail while building the response.

A read timeout means the caller **did not receive a response within the deadline**. The request might not have arrived, might still be running, might have committed, or the response might have been sent and lost.

To test "503 before side effect", **the fake must implement that behavior**. To test "provider commits then loses response", the fake must persist state **before delaying/resetting**, or a real sandbox must provide a state query endpoint. Using WireMock `withFixedDelay` alone does not prove a business commit.

### 3.2. Retry Must Have a Budget and Boundaries

A policy must explicitly state:

- Maximum **total attempts**, not confusing attempts with retries.
- Which failure types are retried (503, 429, connect reset, whether read timeout is retried).
- Timeout **per attempt** and **for the overall operation**.
- Exponential backoff + jitter, and honoring `Retry-After` when present.
- Whether the idempotency key, payload, and correlation ID are preserved.
- When the circuit breaker prevents calls and when the bulkhead rejects.
- Once attempts are exhausted, what state the caller records: FAILED, UNKNOWN, or PENDING_RECONCILIATION.
- Which other layers also retry (gateway, library, queue), avoiding multiplicative retries.

For example, 2 retries in the HTTP library × 3 retries in the service × 2 retries in the gateway can produce far more attempts than intended. The integration test must count **actual requests reaching the dependency**.

## 4. Choosing the Fault Injection Tool

| Tool | Best For Testing | Does Not Prove |
| --- | --- | --- |
| Mockito/test double | Exception mapping, fallback branch, decision policy | Socket, TLS, serialization, real timeout |
| WireMock | HTTP 400/429/503, response headers, delay, N-th request scenario | Remote business semantics of the real provider |
| Stateful fake provider | Commit remote effect then drop response; idempotency | Production provider if fake is unverified |
| Toxiproxy | TCP latency, reset, outage, bandwidth | Side effect commit without a state oracle |
| PostgreSQL Testcontainers | Migrations, constraints, locks, transaction rollback | Broker/remote provider |
| Test-only failpoint | After SQL before commit; after ack before local update | Physical infrastructure failure if only throwing in Java |
| Kafka Testcontainers | Real producer/consumer, ack/redelivery/offset | Consumer DB effect if handler is not executed |
| Publisher decorator | Broker ack succeeds then application fails to record it | Arbitrary packet loss |
| Fake Clock/test scheduler | Retry window, lease, TTL | Real network timeout |
| Controlled provider sandbox | Provider contract/idempotency | All production conditions |

**Choose the tool based on the boundary being measured.** If you want to prove Spring transaction rollback, you do not need to kill the Kafka broker. If you want to prove RestClient timeout, you should not mock the RestClient method with Mockito and call it an HTTP integration test.

## 5. Sample Contract: Seat Reservation HTTP Provider

A request with business identity:

```http
POST /v1/holds HTTP/1.1
Content-Type: application/json
Idempotency-Key: 75693757-2ef3-49ef-bafe-e698b5fc8bfa
X-Correlation-Id: it-enrollment-7569

{"sku":"BOOK-1","quantity":2}
```

Response:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"holdId":"HOLD-42","state":"HELD"}
```

In this example, the simulated provider guarantees:

1. Each `Idempotency-Key` represents one **logical hold**.
2. Retrying with the same key and same body does not create a second logical hold.
3. The same key with a different payload must be handled as a conflict per contract.
4. Correlation ID is for logs/tracing, not authentication.
5. Attempt 1 may return 503 **before** reserving; attempt 2 may succeed.
6. If a timeout occurs after the request, the caller must not assume the provider definitely did not reserve.

Do not apply the assumption that "every provider supports idempotency" to real external services without reading the contract or testing the sandbox.

## 6. Spring Boot RestClient: Real Dependency Call

### 6.1. DTOs and Client

Java 17+ / Spring Boot 3.2+ example:

```java
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

record HoldRequest(String sku, int quantity) {}
record HoldResponse(String holdId, String state) {}

@Component
class InventoryHttpClient {

    private final RestClient restClient;

    InventoryHttpClient(
            RestClient.Builder builder,
            @Value("${inventory.base-url}") String baseUrl) {

        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(2_000);
        factory.setReadTimeout(300);

        this.restClient = builder
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .build();
    }

    HoldResponse hold(
            UUID requestId,
            String correlationId,
            HoldRequest body) {

        return restClient.post()
            .uri("/v1/holds")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key", requestId.toString())
            .header("X-Correlation-Id", correlationId)
            .body(body)
            .retrieve()
            .body(HoldResponse.class);
    }
}
```

`RestClient.retrieve()` by default handles HTTP 4xx/5xx as response exceptions. Connect/read timeouts are typically represented as `ResourceAccessException` caused by I/O. The exact exception type depends on the client request factory/version, so tests should run with **the application's real configuration**.

### 6.2. Bounded Retry for 503

```java
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpServerErrorException;

@Service
class InventoryReservationService {

    private final InventoryHttpClient client;

    InventoryReservationService(InventoryHttpClient client) {
        this.client = client;
    }

    HoldResponse reserveWithRetry(
            UUID requestId,
            String correlationId,
            HoldRequest command) {

        for (int attempt = 1; attempt <= 2; attempt++) {
            try {
                return client.hold(
                    requestId, correlationId, command);
            } catch (
                HttpServerErrorException.ServiceUnavailable ex) {
                if (attempt == 2) {
                    throw ex;
                }
            }
        }
        throw new IllegalStateException(
            "Unreachable retry state");
    }
}
```

This is **2 total attempts**, not 2 retries after the initial attempt. The illustration intentionally omits backoff/jitter, rate limits, total operation timeout, and breaker. Production code should use Resilience4j/Spring Retry policies where appropriate and test that configuration. **Do not automatically retry every POST read timeout** without an idempotency/reconciliation contract.

### 6.3. Controller over Inbound HTTP

```java
import java.util.UUID;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/holds")
class InventoryReservationController {

    private final InventoryReservationService service;

    InventoryReservationController(
            InventoryReservationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<HoldResponse> hold(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestHeader("X-Correlation-Id") String correlationId,
            @RequestBody HoldRequest command) {

        var result = service.reserveWithRetry(
            requestId, correlationId, command);
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(result);
    }
}
```

This is an API **specifically for fault-injection demonstration**, without security, Bean Validation, persistence, error mapping, or provider reconciliation; in a real project, add those parts according to your contract.

## 7. WireMock Scenario: Fail Exactly on Attempt 1

### 7.1. Why Scenarios Matter

If WireMock always returns 503, you only test exhausting the retry budget—not that the client **recovers on attempt 2**. A scenario with state `STARTED` → `READY` creates a deterministic response sequence.

```text
POST /api/holds (TestRestTemplate)
   -> Real Controller
   -> Real InventoryReservationService
   -> RestClient POST /v1/holds (WireMock)
       attempt 1 -> HTTP 503, state STARTED -> READY
       attempt 2 -> HTTP 201 + JSON
   -> HTTP 201 from application
```

### 7.2. Live Spring Server + WireMock Integration Test

```java
import java.util.Map;
import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;

import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.*;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.*;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class Inventory503RecoveryHttpIT {

    static final WireMockServer provider =
        new WireMockServer(
            WireMockConfiguration.options().dynamicPort());

    static {
        provider.start();
    }

    @AfterAll
    static void stop() {
        provider.stop();
    }

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("inventory.base-url", provider::baseUrl);
    }

    @Autowired TestRestTemplate http;

    @BeforeEach
    void resetStub() {
        provider.resetAll();
    }

    @Test
    void first503Then201RetainsIdempotencyAndCorrelation()
            throws Exception {
        UUID key = UUID.randomUUID();
        String correlation = "it-" + UUID.randomUUID();

        provider.stubFor(post(urlEqualTo("/v1/holds"))
            .inScenario("one-503")
            .whenScenarioStateIs(STARTED)
            .willReturn(
                aResponse().withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"error\":\"TEMP_UNAVAILABLE\"}"))
            .willSetStateTo("READY"));

        provider.stubFor(post(urlEqualTo("/v1/holds"))
            .inScenario("one-503")
            .whenScenarioStateIs("READY")
            .willReturn(okJson("""
                {"holdId":"HOLD-IT-42","state":"HELD"}
                """).withStatus(201)));

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", key.toString());
        headers.set("X-Correlation-Id", correlation);

        ResponseEntity<HoldResponse> result = http.exchange(
            "/api/holds",
            HttpMethod.POST,
            new HttpEntity<>(
                Map.of("sku", "BOOK-1", "quantity", 2),
                headers),
            HoldResponse.class);

        assertThat(result.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(result.getBody()).isNotNull();
        assertThat(result.getBody().holdId())
            .isEqualTo("HOLD-IT-42");
        assertThat(result.getBody().state())
            .isEqualTo("HELD");

        provider.verify(2, postRequestedFor(
                urlEqualTo("/v1/holds"))
            .withHeader("Idempotency-Key",
                equalTo(key.toString()))
            .withHeader("X-Correlation-Id",
                equalTo(correlation))
            .withRequestBody(matchingJsonPath(
                "$.sku", equalTo("BOOK-1")))
            .withRequestBody(matchingJsonPath(
                "$.quantity", equalTo("2"))));
    }
}
```

### 7.3. Evidence Achieved

- Real HTTP request through the Spring server on a random port.
- Controller/service/RestClient executed directly, without Mockito faking HTTP.
- WireMock received **2 POSTs** matching the scenario sequence.
- Both attempts carried the same business key, correlation ID, and body.
- The client decoded the final 201 response into the DTO.

**Not yet proven:** that the production provider holds a real reservation, PostgreSQL rollback, Kafka consumer processing, or production TLS/network behavior. To prove remote effects, use a stateful fake or verified sandbox.

### 7.4. Resetting Test State

`resetAll()` resets stub mappings, request journal, and scenario state. If tests run in parallel within the same context, they can reset each other's state. For parallel tests, use a separate WireMock instance/port per context, or run sequentially per policy.

The Spring `RestClient` bean is built from dynamic properties when the context initializes; changing properties afterward does not automatically redirect an already-created bean's endpoint.

## 8. Permanent Error: 400 Must Not Be Retried

In the same Spring context, calling the real service directly:

```java
@Test
void invalidPayload400IsNotRetried() {
    UUID key = UUID.randomUUID();
    String correlation = "it-" + UUID.randomUUID();

    provider.stubFor(post(urlEqualTo("/v1/holds"))
        .willReturn(
            aResponse().withStatus(400)
            .withHeader("Content-Type", "application/json")
            .withBody("{\"error\":\"INVALID_SKU\"}")));

    assertThatThrownBy(() ->
        reservationService.reserveWithRetry(
            key, correlation,
            new HoldRequest("INVALID-SKU", 2)))
        .isInstanceOf(
            HttpClientErrorException.BadRequest.class);

    provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
        .withHeader("Idempotency-Key",
            equalTo(key.toString())));
}
```

This is an **additional test method**; it requires injecting `InventoryReservationService reservationService` and importing `HttpClientErrorException`. It verifies the policy: the service only catches 503; 400 propagates immediately without retry.

Depending on the provider, 409/422/429 have distinct semantics. Do not assume 409 is transient or 429 is always safe to retry. 401/403 errors must never be "recovered" by skipping authorization or arbitrarily swapping tokens.

## 9. Read Timeout: Request Reached Provider, Outcome Unknown

### 9.1. Delay Specifically at the Provider

Since the client in section 6 has a 300ms read timeout, a WireMock stub returning after 1200ms forces a client timeout:

```java
@Test
void responseTimeoutAfterRequestReachedProvider()
        throws Exception {
    UUID key = UUID.randomUUID();
    String correlation = "it-" + UUID.randomUUID();

    provider.stubFor(post(urlEqualTo("/v1/holds"))
        .willReturn(
            aResponse().withStatus(201)
            .withHeader("Content-Type", "application/json")
            .withBody(
                "{\"holdId\":\"HOLD-LATE\",\"state\":\"HELD\"}")
            .withFixedDelay(1200)));

    assertThatThrownBy(() -> inventoryClient.hold(
        key, correlation, new HoldRequest("BOOK-1", 2)))
        .isInstanceOf(ResourceAccessException.class);

    provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
        .withHeader("Idempotency-Key",
            equalTo(key.toString())));
}
```

This is also an **additional test method**; it requires injecting `InventoryHttpClient inventoryClient` and importing `ResourceAccessException`. If a request factory/runtime throws a different specific timeout exception, adjust to the verified exception contract.

WireMock's `withFixedDelay` makes the server respond slowly; it is **not** a `Thread.sleep` inside JUnit used to guess outcomes.

### 9.2. Valid and Invalid Conclusions

The test proves:

- WireMock observed the request with the right key.
- The client timed out while waiting for the HTTP response.
- No spurious retry occurred inside this `inventoryClient.hold` call.

The test **does not prove** that the production provider committed the reservation. A stateful HTTP fake can write to a ledger before delaying, and the test can query the ledger by key. Only then is the scenario "remote effect occurred before response lost" proven **in the fake**.

Keep these two tests separate:

- **503 before reserve:** safe to retry per provider contract.
- **Timeout after commit:** outcome UNKNOWN; retry with the same key or reconcile, do not generate a new key.

### 9.3. Connection Failures Differ from Read Timeouts

| Fault | Location | What Can Be Known |
| --- | --- | --- |
| Connection refused | Before TCP session | Client did not establish that connection |
| TLS handshake fail | During trust establishment | Application-level request was likely not sent |
| DNS resolution fail | Before connecting | No connection made to target hostname |
| Read timeout | While waiting for response | Request/side effect may already have occurred |
| Connection reset | Could be before or after request body | Need traffic trace/provider journal to locate |
| HTTP 503 | Provider/proxy returned response | Response received; side effect depends on contract |
| Gateway 504 | Gateway timed out waiting for upstream | Upstream may still be processing |

Do not use a fake `RestClientResponseException` to claim you tested TCP reset. If the goal is a network fault, use Toxiproxy or a connection-controlling HTTP fake.

## 10. Stateful Fake: Commit First, Then Lose Response

```mermaid
sequenceDiagram
    participant C as Client
    participant F as Fake provider
    participant L as In-memory/DB ledger
    C->>F: POST key=K, body=B
    F->>L: insert hold(K,B)
    L-->>F: HOLD-42 committed
    F--xC: response delayed/dropped
    Note over C: outcome UNKNOWN
    C->>F: GET /holds/by-idempotency-key/K
    F->>L: lookup K
    L-->>F: HOLD-42
    F-->>C: existing hold
```

A good fake has:

1. **Atomic** `insert-if-absent(key,body)` inside the fake.
2. Same key and body returns the same `holdId`.
3. Same key with a different body returns a conflict.
4. Test inspects the ledger **after the request**, independently of the response.
5. Timeout/dropped response is triggered **after the ledger write succeeds**.
6. Recovery query by key finds the existing hold.
7. Eventual state is correct even though the caller saw a timeout.

Remember: a fake reflects only **the simulated contract**. Contract verification or sandbox testing is required to assert that the real provider behaves the same way.

## 11. PostgreSQL: Failure After SQL Statements but Before COMMIT

### 11.1. Protecting Real Transactions

Suppose the command writes enrollment and outbox:

```sql
CREATE TABLE enrollment_commands (
    request_id    UUID PRIMARY KEY,
    learner_sub   VARCHAR(160) NOT NULL,
    course_id     VARCHAR(120) NOT NULL,
    status        VARCHAR(30) NOT NULL
                  CHECK (status IN ('PENDING','CONFIRMED'))
);

CREATE TABLE outbox_events (
    event_id      UUID PRIMARY KEY,
    request_id    UUID NOT NULL
                  REFERENCES enrollment_commands(request_id),
    event_type    VARCHAR(120) NOT NULL,
    payload       JSONB NOT NULL,
    published_at  TIMESTAMPTZ
);
```

Migrations are run by Flyway/Liquibase on PostgreSQL Testcontainers. Do not manually create tables in JUnit and assume production migrations are valid.

### 11.2. Test-Only Hook Placed After Both INSERTs

```java
interface EnrollmentFailureProbe {
    void afterWrites();
}

@Component
class NoopEnrollmentFailureProbe
        implements EnrollmentFailureProbe {
    public void afterWrites() {}
}

class InjectedBeforeCommit extends RuntimeException {
    InjectedBeforeCommit() {
        super("Injected after SQL, before COMMIT");
    }
}

class OnceEnrollmentFailureProbe
        implements EnrollmentFailureProbe {
    private final AtomicBoolean failNext =
        new AtomicBoolean(false);

    void failNext() {
        failNext.set(true);
    }

    void reset() {
        failNext.set(false);
    }

    @Override
    public void afterWrites() {
        if (failNext.compareAndSet(true, false)) {
            throw new InjectedBeforeCommit();
        }
    }
}

@TestConfiguration(proxyBeanMethods = false)
class EnrollmentFaultTestBeans {
    @Bean
    @Primary
    OnceEnrollmentFailureProbe testProbe() {
        return new OnceEnrollmentFailureProbe();
    }
}
```

`AtomicBoolean` suits sequential tests or isolated contexts. For parallel execution, key hooks by request ID or isolate contexts; do not share a flag that another test could consume.

### 11.3. Service Running Real `@Transactional`

```java
@Service
class EnrollmentCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final EnrollmentFailureProbe probe;

    EnrollmentCommandService(
            JdbcTemplate jdbc, ObjectMapper mapper,
            EnrollmentFailureProbe probe) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.probe = probe;
    }

    @Transactional(
        rollbackFor = JsonProcessingException.class)
    public UUID create(
            UUID requestId, String learner, String course)
            throws JsonProcessingException {
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO enrollment_commands(
                request_id, learner_sub, course_id, status)
            VALUES (?, ?, ?, 'PENDING')
            """, requestId, learner, course);

        String json = mapper.writeValueAsString(
            Map.of(
                "eventId", eventId.toString(),
                "requestId", requestId.toString(),
                "courseId", course));

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, request_id, event_type, payload)
            VALUES (?, ?, 'EnrollmentRequested', ?::jsonb)
            """, eventId, requestId, json);

        // After SQL, but before the method returns/commits.
        probe.afterWrites();
        return eventId;
    }
}
```

`InjectedBeforeCommit` is a `RuntimeException` passing through the Spring transaction interceptor, so the transaction rolls back under normal configuration. `rollbackFor` here explicitly covers checked serialization exceptions. This snippet tests rollback; **it does not simulate a network timeout during COMMIT**.

### 11.4. JUnit + PostgreSQL Testcontainers

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(EnrollmentFaultTestBeans.class)
@DirtiesContext(classMode =
    DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentTransactionFaultIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired EnrollmentCommandService service;
    @Autowired JdbcTemplate jdbc;
    @Autowired OnceEnrollmentFailureProbe probe;

    private int count(String table, UUID requestId) {
        // Only known constant table names are used, never user input.
        String sql = switch (table) {
            case "commands" -> """
                SELECT COUNT(*) FROM enrollment_commands
                WHERE request_id = ?
                """;
            case "outbox" -> """
                SELECT COUNT(*) FROM outbox_events
                WHERE request_id = ?
                """;
            default -> throw new IllegalArgumentException();
        };
        return jdbc.queryForObject(
            sql, Integer.class, requestId);
    }

    @AfterEach
    void reset() {
        probe.reset();
    }

    @Test
    void failureAfterWritesRollsBackBothTables() {
        UUID requestId = UUID.randomUUID();
        probe.failNext();

        assertThatThrownBy(() -> service.create(
            requestId, "learner-it", "course-it"))
            .isInstanceOf(InjectedBeforeCommit.class);

        assertThat(count("commands", requestId)).isZero();
        assertThat(count("outbox", requestId)).isZero();
    }

    @Test
    void successCommitsBothTables() throws Exception {
        UUID requestId = UUID.randomUUID();

        try {
            UUID eventId = service.create(
                requestId, "learner-it", "course-it");
            assertThat(eventId).isNotNull();
            assertThat(count("commands", requestId))
                .isEqualTo(1);
            assertThat(count("outbox", requestId))
                .isEqualTo(1);
        } finally {
            jdbc.update(
                "DELETE FROM outbox_events WHERE request_id = ?",
                requestId);
            jdbc.update(
                "DELETE FROM enrollment_commands WHERE request_id = ?",
                requestId);
        }
    }
}
```

The example assumes Spring Boot 3.1+ `@ServiceConnection`, real migrations, JDBC/DataSource, and the beans above are loaded. JUnit, Spring Boot, Testcontainers, AssertJ, and JDBC imports are omitted to keep focus on the logic.

### 11.5. What Is Proven

- Real PostgreSQL executes the SQL and transaction.
- The failpoint throws **after both INSERTs but before commit**.
- Spring rolls back both the business row and the outbox row.
- The happy path commits both together.
- The DB is read after the method finishes using a test-owned connection, rather than checking only the Java return object.

**Not yet proven:** database crash during COMMIT, HTTP server, or Kafka processing. Never name a test `commitTimeout` for an application exception thrown before commit.

### 11.6. `@Transactional` on the Test Method Can Distort Results

If a test method is annotated with `@Transactional`, the service may join the test transaction; uncommitted fixtures and end-of-test rollback can mask boundary bugs. With HTTP `RANDOM_PORT`, the server handles requests on another thread/transaction, so rolling back on the JUnit thread does not roll back the server.

In tests verifying application commit/rollback, commit fixtures beforehand and query state from an independent boundary.

## 12. Real DB Faults: Constraints, Locks, Connections, and Commit Ambiguity

### 12.1. Constraints Are Real DB Errors, Typically Permanent

`UNIQUE(request_id)` rejects a second INSERT. That is not "PostgreSQL flaking"—it may be a duplicate business command. Tests should verify that the same request ID and payload are deduplicated or reported as a conflict per contract; do not retry with a new key to bypass a unique constraint.

### 12.2. Lock Timeout/Deadlock Requires Concurrent Transactions

To test lock contention:

1. Transaction A holds a lock via `SELECT ... FOR UPDATE` or an uncommitted UPDATE.
2. Transaction B attempts to lock the same row, with an explicit `lock_timeout`/statement timeout.
3. Use a `CountDownLatch`/barrier to ensure A holds the lock before B runs.
4. Assert B's failure, timing/rollback.
5. Release/roll back A in `finally`.
6. If the app retries, retry the **entire transaction** safely while keeping the business key.

Do not use `Thread.sleep` to guess lock ordering in CI.

### 12.3. Connection Loss During COMMIT Can Be UNKNOWN

If the connection to PostgreSQL drops while COMMIT is in flight, the caller may not know whether the DB committed. Stopping the container at random does not guarantee failure at COMMIT; it usually causes a connect or statement failure earlier.

To test this case, use a fault proxy or a seam at the exact transaction boundary and **query state by request ID after DB recovery**. While the outcome is unknown, do not mark FAILED or retry with a new business key causing duplicates.

## 13. Kafka: Failure Before Broker Ack Differs from Failure After Ack

### 13.1. Direct Publish vs. Outbox

`KafkaTemplate.send(...)` returns a future. Failing right before serialization differs from failing after the broker has appended the record. An outbox ensures **business change + durable publish intent** commit in the same PostgreSQL transaction:

```text
BEGIN PostgreSQL
  INSERT enrollment
  INSERT outbox E
COMMIT
  -> Relay reads pending E
  -> Kafka send E
  -> Broker ACK
  -> UPDATE outbox published_at
```

If the relay crashes after ACK and before UPDATE, the outbox remains pending and E can be republished. This is at-least-once delivery, not a bug to hide by changing the event ID on each attempt.

### 13.2. Failpoint After Ack

```java
interface EventPublisher {
    void publish(OutboxEvent event) throws Exception;
}

class AckLostAfterSuccess extends RuntimeException {
    AckLostAfterSuccess() {
        super("Injected after broker accepted event");
    }
}

class FailOnceAfterAckPublisher implements EventPublisher {
    private final EventPublisher delegate;
    private final AtomicBoolean once =
        new AtomicBoolean(true);

    FailOnceAfterAckPublisher(EventPublisher delegate) {
        this.delegate = delegate;
    }

    @Override
    public void publish(OutboxEvent event) throws Exception {
        delegate.publish(event);  // MUST await Kafka ack.
        if (once.compareAndSet(true, false)) {
            throw new AckLostAfterSuccess();
        }
    }
}
```

The failpoint above is a **test decorator**, not real network packet loss. Critical requirement: `delegate.publish` must wait for the producer acknowledgement before returning. If the delegate merely calls async `send(...)` and returns, the failpoint **is not guaranteed** to sit after the ack.

### 13.3. What a Kafka Testcontainers Test Must Observe

1. DB commits enrollment + outbox event E.
2. Relay publishes E, broker ACKs.
3. Decorator throws before `markPublished(E)`.
4. Outbox E stays pending; retry uses the same `eventId`.
5. A Kafka consumer using an isolated group/topic reads the real records E.
6. The business consumer writes `processed_events` in the same DB transaction as the projection.
7. Two copies of E (if produced) yield only **one logical business effect**.

Do not merely mock the publisher to throw **before** calling Kafka and claim you tested "ack lost".

### 13.4. Idempotent Consumer Inbox

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL
                  DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

The consumer can run:

```java
@Transactional
public void applyOnce(OrderCreated event) {
    int inserted = jdbc.update("""
        INSERT INTO processed_events(consumer_name,event_id)
        VALUES ('billing',?)
        ON CONFLICT DO NOTHING
        """, event.eventId());

    if (inserted == 0) {
        return;
    }

    // Business effect and inbox share the same DB transaction.
    jdbc.update("""
        INSERT INTO invoice_projection(order_id,amount_minor)
        VALUES (?,?)
        ON CONFLICT (order_id) DO UPDATE
        SET amount_minor = EXCLUDED.amount_minor
        """, event.orderId(), event.amountMinor());
}
```

This snippet is a skeleton; it requires the `invoice_projection` schema and rules for handling **out-of-order** events if multiple events target the same aggregate. If the handler committed DB changes but the Kafka offset was not yet committed, redelivery hits the inbox again and skips the duplicate.

Calling `applyOnce` directly twice proves only business idempotency; **it does not prove** Kafka listener container/offset behavior. To test ack/redelivery, run Kafka Testcontainers with a real listener configuration.

## 14. Toxiproxy and Network Faults

WireMock returning HTTP 503 is an **HTTP-layer** error; Toxiproxy is suited when you want to inject TCP faults:

```text
Spring RestClient
   -> Toxiproxy dynamic endpoint
   -> WireMock / provider

Spring JDBC / Kafka client
   -> Toxiproxy
   -> PostgreSQL / Kafka broker
```

A controlled proxy test:

1. Start the dependency and proxy on dynamic ports.
2. Configure the application to use the proxy address **before** creating the client/connection pool.
3. Run the happy path through the proxy to prove routing.
4. Use a barrier or provider journal to verify the request reached the target injection point.
5. Enable a toxic (latency, cut/reset, bandwidth) only on the test's proxy.
6. Assert timeout/reconnect/error classification and downstream state.
7. Remove the toxic in `finally`, restoring connectivity.
8. Test recovery within a deadline.

**Do not** assume every TCP reset means "the provider has not committed". Connection reuse, keep-alive, and request buffering can cause the failure to occur before or after the side effect. You need provider-side state/journal to pinpoint where it occurred.

## 15. Circuit Breaker, Bulkhead, and Timeouts

### 15.1. Circuit Breakers Must Be Tested Alongside Dependency Requests

If policy opens the breaker after a failure threshold, the test should:

- Configure a test profile with explicit window and minimum calls.
- Trigger enough failing calls **through the actual protected method**.
- Assert the state transitions `CLOSED → OPEN`.
- While OPEN, verify the provider journal **shows zero additional outbound calls**.
- After the wait duration or fake clock advance, test `HALF_OPEN` and recovery calls.
- Reset the registry/state between tests.

Asserting only "breaker OPEN" without verifying the provider received no requests can hide misconfigured wiring or decorators.

### 15.2. Bulkhead Tests Concurrency, Not Just Exceptions

Hold N requests at the fake provider using a barrier; the (N+1)-th request must be rejected or queued per contract. Then release the barrier in `finally` and await all futures. Do not use arbitrary `Thread.sleep` to simulate concurrency.

### 15.3. Timeouts Span Multiple Layers

| Timeout | Boundary | Meaning |
| --- | --- | --- |
| Connect timeout | Socket establishment | Request may not have been sent yet |
| Read timeout | Waiting for HTTP response | Provider may have already committed |
| Per-attempt timeout | Single call | Not necessarily the total deadline |
| Total retry deadline | Entire sequence of attempts/backoff | Caps total request cost |
| DB lock/query timeout | SQL/transaction | Requires proper transaction rollback/retry |
| Kafka delivery timeout | Publish/ack | Broker outcome may be unknown |
| Gateway timeout | Client waiting on application | Backend may still continue processing |
| JUnit/Awaitility deadline | Test observer | Not a dependency timeout |

If JUnit times out before RestClient reaches its read timeout, the test does not verify the client's timeout policy.

## 16. Oracles: Check Data and Side Effects, Not Just Status

| Objective | Meaningful Assertion |
| --- | --- |
| HTTP 503 attempt 1 | WireMock journal shows 2 calls, same key/body, success response |
| 400 permanent | Only 1 call, no retry |
| Response lost after request | Caller times out; fake/provider state queried, UNKNOWN handling |
| DB rollback | After method ends, 0 business rows and 0 outbox rows |
| DB commit then audit fails | Business row exists; do not report a false rollback |
| Kafka ack ambiguity | Outbox pending then retry E with same `eventId` |
| Consumer replay | Unique inbox row, one projection/invoice effect |
| Circuit OPEN | Outbound call count does not increase |
| Bulkhead | Concurrent calls do not exceed quota; permits are released |
| Recovery | Dependency restored; final state converges within deadline |

### 16.1. Why Status-Only Tests Give False Greens

A controller might return 503 due to local validation or security before calling the provider. A test asserting HTTP 503 still passes even though WireMock received zero requests. Therefore verify the exact dependency via request journal, SQL trace, broker record, or controlled failpoint counter.

### 16.2. Independent Semantic Oracles

If both the event JSON and the DB row wrongly write `amountMinor=1500`, checking `event.amountMinor == database.amountMinor` still passes. Use an authoritative fixture such as `unitPriceMinor=1500` and `quantity=2`, so the expected value is `3000`.

### 16.3. Negative Assertions for Async Flows

After a DB rollback, you can query immediately once the transaction ends to prove the row does not exist. However, an async consumer/relay still running could emit an effect after your query. "No Kafka event seen after 100ms" does not prove "one will never arrive"; inspect worker lifecycle, durable outbox state, and contract deadlines.

## 17. Controlling Time and Avoiding Flaky Tests

- Business time/TTL: `Clock.fixed` or input `Instant`.
- Retry delay/backoff: appropriate test scheduler/fake clock.
- Network timeout: real request factory and real server delay.
- DB lock: two transactions + latch/barrier, never guess with sleep.
- Kafka/eventual state: polling with a deadline and correlation/event ID.
- Async worker: future/completion signal, not just a "started" log line.

Awaitility example:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        int rows = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM processed_events
            WHERE consumer_name = 'billing'
              AND event_id = ?
            """, Integer.class, eventId);

        assertThat(rows).isEqualTo(1);
    });
```

This is an illustrative method body requiring Awaitility, `JdbcTemplate`, schema, and a test `eventId`. An inbox row only proves the processed marker; assert the business projection as well to prove the effect is correct.

## 18. CI Isolation and Safety

### 18.1. Break Only Resources Owned by the Test

- Use WireMock or a test provider sandbox; never affect production providers.
- Run PostgreSQL/Kafka via Testcontainers; do not stop databases/brokers shared across runners.
- Use dynamic ports, `@DynamicPropertySource`, and `@ServiceConnection` instead of hardcoded localhost ports.
- Give each test its own `requestId`, `eventId`, `correlationId`, and consumer group.
- Reset WireMock scenarios, journals, failpoint flags, and proxy toxics.
- Never `TRUNCATE CASCADE` on a shared database or delete shared Kafka topics.
- Spring context caches may point to stopped containers; manage lifecycle properly or use `@DirtiesContext(AFTER_CLASS)`.
- When running tests in parallel, do not use a static `AtomicBoolean` to fail a single request if other tests could trigger it.
- Give all waits/retries bounded deadlines and run teardown in `finally`.

### 18.2. Logs and Metrics

A useful failure report:

```text
testCase=HTTP_503_FIRST_ATTEMPT
dependency=inventory-provider
operation=POST /v1/holds
faultAt=attempt_1_before_effect
expectedAttempts=2
observedAttempts=2
businessKey=<synthetic UUID>
correlationId=<synthetic ID>
expectedResult=201
observedResult=201
dbBoundary=not_tested
kafkaBoundary=not_tested
```

Use low-cardinality metric labels: `dependency`, `operation`, `failure_category`, `outcome`. Do not put `requestId`/UUID/learner ID into metric labels, and do not dump Bearer tokens, session cookies, provider secrets, or PII into logs or traces.

## 19. Test Failure Troubleshooting Table

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| 503 test passes but WireMock journal is 0 | Local handler errored before provider | Verify `base-url`, path, request journal |
| Retried 4 times instead of 2 | Multiple layers retrying together | Count outbound attempts at provider |
| Timeout test does not time out | Different request factory config, stub has no delay | Verify factory/read timeout and journal |
| Timeout yet fake provider received no POST | Fault at connect/TLS instead of response | Network/proxy path, request journal |
| Idempotency key changes | Retry loop generates a new UUID | Generate key before attempts, verify headers |
| 400 is retried | Exception classification too broad | Assert 1 call |
| Rollback test still has row | Transaction annotation bypassed, commit before failpoint | Check proxy and SQL/transaction order |
| DB commit fail case turns into connect fail | Fault injected at wrong moment | Barrier/commit instrumentation |
| Kafka ack fault produces no record | Thrown before broker append | Ensure delegate awaits ACK then throws |
| Duplicate Kafka records | Retry after ack ambiguity | Same `eventId` and consumer dedup |
| Duplicate consumer effect | Broken inbox/transaction | Unique constraint, commit/offset order |
| Circuit OPEN yet provider still sees calls | Wrong breaker instance or wiring | Verify protected method/registry |
| Flaky failures in CI | Shared stub, pool, topic, port, or sleep | Isolation, barriers, deadlines |
| Test misses async effect immediately | Consumer still processing | Await durable state by ID |
| Swallowed exception gives false success | Handler swallow/retry config | Negative tests for side effects |
| Alert does not reflect actual fault | Missing metric tags/category or instrumentation | Trace each boundary |
| Security error falls back to success | Fail-open policy | 401/403/mTLS negative tests |

## 20. Exercise: Enrollment API with Three Fault Windows

**Context:** Enrollment API writes enrollment + outbox to PostgreSQL; the Seat Reservation provider reserves seats over HTTP; Kafka publishes `EnrollmentRequested`; the consumer builds a read model. The API uses a stable `requestId`/idempotency key.

### 20.1. Case A — HTTP 503 Before Side Effect

1. Start a WireMock provider returning 503 on the first attempt and 201 on the next.
2. Send a real HTTP request to the Spring API.
3. Assert exactly 2 provider calls with the same key/body/correlation.
4. Assert the final response is correct and no duplicate logical enrollments exist per DB policy.
5. Document that WireMock does not prove production provider idempotency.

### 20.2. Case B — Provider Commits but Response Times Out

1. Build a stateful fake provider with a ledger keyed by `Idempotency-Key`.
2. Have the fake commit the reservation before delaying/cutting the response.
3. Caller hits read timeout and persists UNKNOWN/PENDING per workflow.
4. Reconcile using provider lookup with the original key.
5. Assert the existing hold is found and no second reservation is created.
6. Do not retry with a new idempotency key.

### 20.3. Case C — DB/Kafka After Commit

1. Write enrollment and outbox E in a real PostgreSQL transaction.
2. Test failure before COMMIT: both rows roll back.
3. Test publishing E through Kafka Testcontainers; broker ACKs.
4. Inject failure after ACK and before marking published.
5. Retry E with the same `eventId`; consumer inbox deduplicates.
6. Assert one final business effect and outbox completion once the retry succeeds.

### 20.4. Extended Exercise Matrix

| Case | Dependency | Fault Point | Expected |
| --- | --- | --- | --- |
| E01 | HTTP provider | Connect refused | Bounded failure, no false success |
| E02 | HTTP provider | 503 attempt 1 | Retry same key, attempt 2 succeeds |
| E03 | HTTP provider | 400 validation | No retry |
| E04 | HTTP provider | Commit then response timeout | UNKNOWN/reconciliation |
| E05 | HTTP provider | Same key, different body | Idempotency conflict |
| E06 | PostgreSQL | After INSERT before COMMIT | Business + outbox rollback |
| E07 | PostgreSQL | After COMMIT before response | Query by `requestId` |
| E08 | PostgreSQL | Row lock timeout | Controlled whole-transaction retry |
| E09 | Kafka producer | Broker unavailable | Outbox pending |
| E10 | Kafka relay | ACK before mark published | Republish same `eventId` |
| E11 | Kafka consumer | DB commit before offset | Redelivery; inbox dedup |
| E12 | Kafka consumer | Poison bytes | DLT/quarantine, no DB effect |
| E13 | Scheduler | Two pods running job | Lease/lock + business idempotency |
| E14 | Circuit breaker | Threshold reached | No further calls when OPEN |
| E15 | Bulkhead | N+1 concurrent calls | Reject/queue per quota |
| E16 | HTTP client | 401/403 | Do not fail-open |
| E17 | Redis cache | Unavailable | Fallback per security/business rule |
| E18 | CI | Shared fault flags | No interference with other tests |

### 20.5. Self-Assessment Questions

1. Why is it necessary to know whether the provider committed before the response timed out?
2. Why is a 503 not sufficient proof that no side effect occurred?
3. Does a read timeout after a POST definitely mean the request failed?
4. Why must retries preserve the idempotency key and payload?
5. Why does Mockito throwing an exception fail to test real socket/HTTP timeouts?
6. When is WireMock sufficient, and when do you need a stateful fake?
7. Why is an application exception after SQL not a commit network fault?
8. Why use PostgreSQL Testcontainers for transactions/locks?
9. When Kafka ACKs but the relay has not marked published yet, why can duplicates happen?
10. Why must the consumer inbox share the same transaction as the business effect?
11. Why does Kafka producer idempotence not eliminate all duplicate relay replays?
12. What must be asserted on the provider when the circuit breaker is OPEN?
13. Why does a JUnit test timeout not replace an HTTP client timeout?
14. Why does not seeing an async effect immediately not prove it cannot occur?
15. Why must 401/403 errors never be retried by bypassing authentication?
16. Why should metrics not attach per-request UUIDs to labels?
17. How do you verify that a fault actually hit the intended dependency?
18. When is reconciliation needed instead of marking FAILED?
19. What is the difference between a Kafka record and a logical event?
20. Why must test conclusions explicitly state which boundaries were **not** tested?

## 21. Checklist Before Signing Off a Fault Injection Test

- [ ] Clearly specified dependency, operation, attempt, and timing **before/after side effect/commit/ACK**.
- [ ] Fault is injected at the right boundary, not from an upper-layer mock when testing a real dependency.
- [ ] Fault type is accurate: HTTP status, read timeout, connect reset, SQL rollback, commit ambiguity, broker ack, or offset.
- [ ] Evidence collected from WireMock request journal, SQL rows, Kafka records, or failpoint counters.
- [ ] Retries are bounded by attempts, operation deadline, error classification, and backoff policy.
- [ ] Idempotency key and correlation ID remain stable when retrying the same intent.
- [ ] Permanent errors are not blindly retried; authentication errors never fail-open.
- [ ] HTTP timeouts are configured on the real request factory.
- [ ] Timeout-after-effect scenarios use a stateful fake/provider lookup rather than inferring from WireMock delay.
- [ ] PostgreSQL tests use real migrations and real Spring proxy transactions.
- [ ] Pre-commit failure tests assert both business and outbox rollback.
- [ ] Java failpoints before commit are not confused with connection loss during COMMIT.
- [ ] Ambiguous commit outcomes are treated as UNKNOWN until durable state evidence is obtained.
- [ ] Outbox rows are not marked published before Kafka ack per policy.
- [ ] Ack-lost-after-success tests preserve the logical `eventId` across retries.
- [ ] Consumer inbox/dedup has a unique constraint and shares the transaction with the business effect.
- [ ] Kafka redelivery tests use a real listener/offset if claiming to test offsets.
- [ ] Circuit breaker tests assert both state **and** outbound call count.
- [ ] Bulkhead tests use barriers, not sleep alone.
- [ ] Async effects are observed with bounded deadlines and correlation/event IDs.
- [ ] Semantic oracles are independent of the output of the component under test.
- [ ] Test fixture IDs, topics, groups, ports, and failpoint state are isolated.
- [ ] Proxy toxics/failpoints are reset in teardown/`finally`.
- [ ] No production or shared CI resources are disrupted.
- [ ] Logs/test reports do not expose Bearer tokens, secrets, or PII.
- [ ] Conclusions explicitly list the injected fault types and untested boundaries.

## Key Takeaway

**Triggering a failure is not enough; you must inject the right failure.** A useful fault injection always defines the **dependency**, **operation**, **attempt**, and **timing** before or after the request, side effect, database commit, or Kafka acknowledgement. An HTTP read timeout after a POST may be an **UNKNOWN outcome**, not a guaranteed rollback; throwing an exception after SQL but before commit differs from losing the connection during COMMIT; Kafka ACK does not mean the consumer has finished. Use **JUnit, Spring TestContext, WireMock, PostgreSQL/Kafka Testcontainers, failpoints, idempotency, outbox/inbox, and deadline-bounded polling** to verify both responses and durable business effects, and clearly document the scope of evidence in CI.
