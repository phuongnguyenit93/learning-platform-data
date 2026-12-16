# Testing Outbox or Saga Under Mid-Flight Failures

> **Chapter:** Comprehensive Practice  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. This lesson combines JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create valuable CI suites.

## Learning Objectives

After this practice, you will be able to:

1. Distinguish a **transactional outbox** from a **Saga**: which problem each pattern solves and why one cannot completely replace the other.
2. Draw timelines from HTTP requests to PostgreSQL commits, outbox writes, Kafka broker acknowledgements, consumer effects, or reserve–charge–compensate sequences.
3. Enumerate **failure windows** before commit, after commit, during message send, after broker ACK before marking sent, and after remote side effects before receiving responses.
4. Design **independent oracles** from business requirements, picking the right assertion boundaries: HTTP, business DB, outbox, Kafka records, inbox/consumer DB, provider ledger, and Saga state.
5. Use Spring Boot/JUnit, PostgreSQL Testcontainers, Spring transactions, and controlled failpoints to trigger errors at exact points rather than random sleeps.
6. Prove **business write + outbox insert commit or roll back together**, never inferring durability from `repository.save` or status codes alone.
7. Test publish failures, relay retries, and brokers receiving the same logical event multiple times; use stable `eventId` values to prevent **double business effects** in consumers.
8. Implement a Saga with **durable state**, idempotency keys, compensating steps, deadlines, and `UNKNOWN` remote outcome handling; avoid assuming compensation equals global database rollback.
9. Use WireMock or stateful fakes to simulate providers failing before effects, timing out after effects, dropping responses, and failing compensations.
10. Distinguish at-least-once delivery, exactly-once **logical effects**, event duplicates, ordering, and result-confirmation points.
11. Isolate data, Kafka topics/groups, provider fakes, and worker schedulers so the suite runs stably in CI.
12. Produce reports with expected/actual outcomes, error stages, correlation IDs, retries, final state, and scope limits without leaking tokens, secrets, or personal data.

## 1. Practice Context: Paid Course Enrollment

The system provides a course enrollment feature:

- Client sends `POST /enrollments` with an `Idempotency-Key`.
- Application writes `enrollments` and an `EnrollmentCreated` row into the outbox table **in the same PostgreSQL transaction**.
- A relay reads the outbox and sends the event to Kafka.
- Consumer `LearningProgress` receives the event and creates a progress record. Kafka may redeliver the record.
- If the course is paid, another workflow must **reserve a seat** in Inventory Service, **charge payment** in Payment Service, and **confirm** enrollment. Steps with remote effects require a Saga/compensation.

Two flows:

```mermaid
flowchart LR
    C["Client POST enrollment"] --> A["Enrollment API"]
    A --> T[("PostgreSQL: enrollments + outbox")]
    T --> R["Outbox Relay"]
    R --> K["Kafka EnrollmentCreated"]
    K --> P["Progress Consumer"]
    P --> D[("Progress + Inbox DB")]
```

```mermaid
flowchart LR
    C["Client starts paid enrollment"] --> S["Saga orchestrator"]
    S --> I["Inventory: reserve seat"]
    I --> M["Payment: charge"]
    M --> F["Enrollment: confirm"]
    M -. "Failure / uncertain outcome" .-> Q["Query / reconcile"]
    Q -. "Compensate when required" .-> B["Release seat / refund payment"]
    B --> S
```

**Distinction:** Outbox solves **atomically persisting business state and message-publish intent** within a single database. Saga manages a **distributed business transaction** composed of multiple local transactions that may require compensation on failure. A Saga can itself use a transactional outbox to emit commands/events durably; they are **complementary patterns**, not two names for the same mechanism.

## 2. Problem Statement, Scope, and Assumptions

### 2.1. Basic Contract

Assume an enrollment command payload:

```json
{
  "courseId": "bc5d1335-dd10-47fd-a393-14678344c90c",
  "learnerSub": "synthetic-learner-01"
}
```

With an unused `Idempotency-Key=K`, the API creates enrollment `E` and responds:

```http
HTTP/1.1 201 Created
Location: /enrollments/8caa16ac-e64e-4b0c-bf98-e124c17fc18f
Content-Type: application/json

{
  "enrollmentId": "8caa16ac-e64e-4b0c-bf98-e124c17fc18f",
  "status": "PENDING_ACTIVATION"
}
```

This illustrative contract indicates the command created a **local enrollment** and outbox intent; it does **not** guarantee downstream consumers have finished processing at 201 return time. If your product defines a different outcome, test against the real contract rather than forcing this example.

### 2.2. Mandatory Invariants

| Invariant | Code | When Observed |
| --- | --- | --- |
| Zero `EnrollmentCreated` outbox rows if enrollment transaction rolls back | O1 | After transaction |
| Exactly one business row and one **logical outbox intent** when command commits | O2 | Primary PostgreSQL after response |
| Event keeps identical `eventId`/`enrollmentId` across relay retries | O3 | Outbox → Kafka |
| Kafka duplicate delivery creates no second progress business effect | O4 | Consumer DB/inbox after redelivery |
| Saga never confirms enrollment without verified inventory hold + payment outcome | S1 | Saga state and remote ledgers |
| After a definite pre-effect payment decline, seat hold must be released/compensated | S2 | Inventory ledger + Saga state |
| When a remote request may have caused an effect yet the response dropped, never assume "not charged" | S3 | Provider lookup/reconciliation |
| Saga compensation can also fail; state must remain **retryable/recoverable** | S4 | Durable Saga state + attempts |
| Each test modifies/deletes only data it owns | I1 | Test setup/teardown |

**Oracles** derive from fixtures/business rules and state machines, not merely comparing two values produced by the same implementation. If both the response and the DB store the wrong status, `response == DB` still passes.

### 2.3. What Is Not Tested?

This illustrative exercise does **not** prove:

- Exactly-once physical Kafka delivery.
- Atomic transactions spanning PostgreSQL and Kafka.
- Distributed ACID rollback across Inventory, Payment, and Enrollment.
- Production SLAs/p95 latencies.
- Multi-tenant authentication/authorization unless dedicated security tests are added.
- That a real external provider committed side effects if using WireMock without a stateful ledger.
- Survival across real process crashes if schedulers/workers run in-memory without a recovery worker.

Record untested boundaries explicitly as `NOT_IN_SCOPE` in the CI report.

## 3. Slicing the Timeline into Failure Windows

### 3.1. Outbox Timeline

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Enrollment API
    participant D as PostgreSQL
    participant R as Relay
    participant K as Kafka broker
    participant P as Progress Consumer
    C->>A: POST, Idempotency-Key=K
    A->>D: BEGIN; INSERT enrollment E
    A->>D: INSERT outbox event V
    A->>D: COMMIT
    D-->>A: COMMIT OK
    A-->>C: HTTP 201 / E
    R->>D: Read pending outbox V
    R->>K: Send V
    K-->>R: ACK
    R->>D: Mark V published
    K->>P: Deliver V (possibly redeliver)
    P->>P: Upsert progress + inbox(V) transaction
```

Key fault windows:

- **W0 — before business INSERT:** validation/auth rejection. Zero rows/outbox written.
- **W1 — after business INSERT, before outbox INSERT:** exception must roll back the business row.
- **W2 — after outbox INSERT, before COMMIT:** exception must roll back **both**.
- **W3 — after COMMIT, HTTP response lost:** database may have committed even though client timed out; use stable idempotency keys/queries.
- **W4 — relay fails before Kafka ACK:** outbox stays pending/retryable; broker record may or may not exist depending on timeout; never assert zero messages blindly.
- **W5 — Kafka ACKed, relay dies before marking published:** broker holds record while outbox stays pending; retry may emit a **duplicate logical event V**.
- **W6 — consumer commits business effect, offset ACK fails:** Kafka may redeliver V; inbox must block duplicates.
- **W7 — consumer receives bad schema/payload:** never commit bad progress; handle via retry/DLT per contract.

### 3.2. Saga Timeline

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Saga DB/Orchestrator
    participant I as Inventory
    participant P as Payment
    C->>S: Start enrollment saga K
    S->>S: Persist STARTED
    S->>I: Reserve seat, key=K:reserve
    I-->>S: Hold H
    S->>S: Persist SEAT_HELD + H
    S->>P: Charge, key=K:charge
    P-->>S: Charge accepted / receipt R
    S->>S: Persist CHARGED + R
    S->>S: Confirm enrollment
    S->>S: Persist COMPLETED
    Note over S,I: On known charge failure: release H
    Note over S,P: On timeout: outcome UNKNOWN, reconcile by key
```

Hard failure windows:

- Reserve succeeds, response lost: inventory hold may exist even though Saga never persisted `holdId`.
- Charge succeeds, response lost: **never retry with a new key**, and never auto-refund without checking charge status.
- Charge succeeds yet enrollment confirmation fails: needs compensation (refund + release) or reconciliation, and compensation itself may require retries.
- Compensation times out: release/refund may already have executed; query status using stable keys.
- Orchestrator restarts mid-flight: must read durable state and resume from the right stage instead of restarting with fresh random keys.
- Remote timeouts never imply remote operations rolled back.

## 4. Choosing Test Levels and Observation Points

| Objective | Suitable Real/Fake Infrastructure | Strong Assertion | Do Not Infer |
| --- | --- | --- | --- |
| O1/O2 atomic outbox | Spring transaction + PostgreSQL Testcontainers | Committed business/outbox rows by `requestId` | Kafka received it |
| W3 response lost | HTTP + PostgreSQL | Query by idempotency key, no duplicates | Timeout = rollback |
| W4 publish failure | Relay + Kafka/fault adapter + DB | Outbox retryable, scoped attempts/effects | Broker definitely received nothing |
| W5 ACK-before-mark | Kafka Testcontainers + relay faultpoint | Same `eventId` can appear as two physical records | Consumer double effect |
| W6 consumer redelivery | Kafka + consumer DB | One inbox key, one progress effect | Only one Kafka record |
| S2 known payment failure | Stateful provider fake + Saga DB | Hold released, terminal compensated | System-wide ACID rollback |
| S3 payment response lost | Stateful fake ledger + Saga | `UNKNOWN` → lookup by key → right outcome | Timeout = uncharged |
| S4 compensation failure | Saga DB + fault injection | Durable retry state, eventually compensated | Compensation succeeds immediately |
| CI isolation | Synthetic IDs/topics/groups/provider data | Independent tests, scoped cleanup | Separate container per method is required |

Split exercises into focused test classes: `EnrollmentOutboxIT`, `EnrollmentRelayKafkaIT`, `ProgressConsumerIT`, and `PaidEnrollmentSagaIT`. Avoid cramming every dependency into one giant `@SpringBootTest` just to call it "end-to-end".

## 5. Project Setup and Dependencies

### 5.1. Reference Stack

- Java 17+, Spring Boot 3.2+; JDBC + Spring Transaction.
- JUnit Jupiter, AssertJ, Awaitility, Spring TestContext.
- PostgreSQL 16 Testcontainers; Flyway or Liquibase running real migrations.
- Kafka broker/Testcontainers and Spring Kafka **only for relay/consumer suites**.
- WireMock on dynamic ports or stateful provider fake ledgers **for Saga**.
- Docker daemon/CI runner supporting Testcontainers.
- Synthetic test data; zero production tokens or PII.

Example Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.kafka:spring-kafka")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:kafka")
    testImplementation("org.awaitility:awaitility")
    testImplementation("org.wiremock:wiremock:3.9.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

This is a reference configuration: versions/BOMs, Kafka container artifact names, and WireMock coordinates can differ by project; apply consistent dependency management and verify versions before building. Newer Flyway versions may require declaring a separate PostgreSQL module. This lesson does not execute a build; place snippets into your sample project's source files/migrations before compiling.

### 5.2. Fixture and CI Rules

- Each test gets synthetic `testRunId`, `requestId`, and `enrollmentId`/`eventId`.
- Never count all rows across shared databases/topics; always filter by the test's IDs.
- Never run `TRUNCATE CASCADE` on shared DBs.
- Never reset a shared WireMock server across parallel tests.
- Kafka test consumers use dedicated groups with explicit offset/readiness setup.
- Any test pausing a worker at a failpoint must release it in `finally`.
- Never put `@Transactional` on a JUnit test method expecting it to roll back server threads or Kafka consumers.
- Never leak secrets/auth tokens or real student data in logs or CI reports.
- Chaos/restart tests use isolated containers/brokers or dedicated CI jobs.

## 6. Part A — Outbox Schema and Business Transaction

### 6.1. PostgreSQL Migration

This simplified model places `enrollments`, `outbox_events`, and `learning_progress` in one schema. In production, consumers typically own separate databases; co-locating progress in the same container schema here is **strictly to teach test orchestration** and must be documented as a scope boundary.

```sql
CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    course_id UUID NOT NULL,
    learner_sub VARCHAR(160) NOT NULL,
    status VARCHAR(24) NOT NULL
           CHECK (status IN (
               'PENDING_ACTIVATION','ACTIVE','CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL
                 REFERENCES enrollments(enrollment_id),
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
           CHECK (status IN ('PENDING','SENT')),
    attempts INTEGER NOT NULL DEFAULT 0,
    published_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_outbox_events_pending
    ON outbox_events(created_at)
    WHERE status='PENDING';

CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name,event_id)
);

CREATE TABLE learning_progress (
    enrollment_id UUID PRIMARY KEY,
    state VARCHAR(20) NOT NULL,
    initialized_at TIMESTAMPTZ NOT NULL
                   DEFAULT CURRENT_TIMESTAMP
);
```

A two-state `PENDING/SENT` outbox suffices for a **single-relay-worker** exercise. Production needs **claim leases**, concurrent relays, retry backoff, poison-record handling, retention, broker ambiguity handling, and DLT; section 10 analyzes the limits of this simplified model.

### 6.2. Business Request, Response, and Event

```java
import java.util.UUID;

record CreateEnrollmentRequest(
    UUID courseId, String learnerSub) {}

record EnrollmentResponse(
    UUID enrollmentId, String status) {}

record EnrollmentCreatedEvent(
    UUID eventId,
    UUID enrollmentId,
    UUID courseId,
    String eventType) {}
```

`requestId` comes from the HTTP `Idempotency-Key` header and is persisted in the database. This example checks uniqueness without implementing full response replay for identical keys yet. When clients time out post-commit, production implementations need a status lookup API or idempotency result table.

### 6.3. Keyed Fault-Injection Test Seam

Avoid a global `static boolean failNext` in parallel suites where another test could hit the fault accidentally. Key faults by request ID:

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

interface EnrollmentFaultProbe {
    void afterBusinessInsert(UUID requestId);
    void afterOutboxInsert(UUID requestId);
}

final class ControlledEnrollmentFaults
        implements EnrollmentFaultProbe {

    private final Set<UUID> afterBusiness =
        ConcurrentHashMap.newKeySet();

    private final Set<UUID> afterOutbox =
        ConcurrentHashMap.newKeySet();

    void failAfterBusiness(UUID key) {
        afterBusiness.add(key);
    }

    void failAfterOutbox(UUID key) {
        afterOutbox.add(key);
    }

    @Override
    public void afterBusinessInsert(UUID key) {
        if (afterBusiness.remove(key)) {
            throw new IllegalStateException(
                "synthetic failure after business insert");
        }
    }

    @Override
    public void afterOutboxInsert(UUID key) {
        if (afterOutbox.remove(key)) {
            throw new IllegalStateException(
                "synthetic failure after outbox insert");
        }
    }

    void reset() {
        afterBusiness.clear();
        afterOutbox.clear();
    }
}
```

Production provides a no-op bean implementing the interface; tests override it using `@TestConfiguration` and `@Primary`. The faultpoint runs **inside the transaction** and throws an unchecked exception; confirm rollback via independent DB queries, not merely by catching the exception.

## 7. Implementing Local Transactions and Outbox Intents

### 7.1. No-Op Probe for Production

```java
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class NoopEnrollmentFaultProbe
        implements EnrollmentFaultProbe {

    @Override
    public void afterBusinessInsert(UUID requestId) { }

    @Override
    public void afterOutboxInsert(UUID requestId) { }
}
```

In production, hooks change zero business behavior; in tests, `ControlledEnrollmentFaults` is selected via `@Primary`. Never allow test-only fault injection to be triggered by external HTTP headers from users.

### 7.2. Service: Two INSERTs in the Same Transaction

```java
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class EnrollmentCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final EnrollmentFaultProbe faults;

    EnrollmentCommandService(
            JdbcTemplate jdbc,
            ObjectMapper mapper,
            EnrollmentFaultProbe faults) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.faults = faults;
    }

    @Transactional(rollbackFor = Exception.class)
    public EnrollmentResponse create(
            UUID requestId,
            CreateEnrollmentRequest input)
            throws JsonProcessingException {

        UUID enrollmentId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO enrollments(
                enrollment_id, request_id,
                course_id, learner_sub, status)
            VALUES (?, ?, ?, ?, 'PENDING_ACTIVATION')
            """,
            enrollmentId,
            requestId,
            input.courseId(),
            input.learnerSub());

        faults.afterBusinessInsert(requestId);

        EnrollmentCreatedEvent event =
            new EnrollmentCreatedEvent(
                eventId,
                enrollmentId,
                input.courseId(),
                "EnrollmentCreated");

        String json = mapper.writeValueAsString(event);

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, aggregate_id,
                event_type, payload)
            VALUES (?, ?, 'EnrollmentCreated', ?::jsonb)
            """,
            eventId, enrollmentId, json);

        faults.afterOutboxInsert(requestId);

        return new EnrollmentResponse(
            enrollmentId, "PENDING_ACTIVATION");
    }
}
```

Both INSERTs share a Spring-managed transaction. `rollbackFor=Exception.class` ensures even a checked JSON serialization exception rolls back; `RuntimeException` rolls back by default under standard Spring policy. Primary proof is not the annotation itself, but tests **reading committed PostgreSQL rows after the call finishes**.

**Critical detail:** never put `@Transactional` on a JUnit method invoking HTTP `RANDOM_PORT` expecting it to roll back server-thread transactions. Tests must commit fixtures, send real requests, and clean up by ownership.

### 7.3. HTTP Endpoint and Location

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/enrollments")
class EnrollmentController {

    private final EnrollmentCommandService commands;

    EnrollmentController(EnrollmentCommandService commands) {
        this.commands = commands;
    }

    @PostMapping
    ResponseEntity<EnrollmentResponse> create(
            @RequestHeader("Idempotency-Key")
                UUID requestId,
            @RequestBody CreateEnrollmentRequest request)
            throws Exception {

        EnrollmentResponse created =
            commands.create(requestId, request);

        URI location = URI.create(
            "/enrollments/" + created.enrollmentId());

        return ResponseEntity.created(location).body(created);
    }
}
```

The example takes learner identity from input for test clarity; real products must extract authenticated principals/tenants and enforce access rights. A `201` response is built only after `commands.create` completes its transaction through the Spring proxy. If returning `202 Accepted` for an async worker, adapt the contract and assertions accordingly.

### 7.4. Why Not Call Kafka Directly Inside `@Transactional`?

A common pitfall:

```java
@Transactional
void unsafeCreate(...) {
    jdbc.update("INSERT INTO enrollments ...");
    kafkaTemplate.send("enrollment.events.v1", payload);
}
```

If Kafka send succeeds and the PostgreSQL transaction rolls back, consumers process events for nonexistent enrollments. If DB commits and publish fails, the event is lost. Putting both inside one Spring service method does not create a native distributed ACID transaction between JDBC/PostgreSQL and Kafka.

Outbox persists event intent **in the same local transaction**. An independent relay delivers messages post-commit—trading synchronous simplicity for eventual delivery, retries, potential duplicates, and operational monitoring that require dedicated tests.

## 8. Integration Test for Atomic Outbox and Rollback

### 8.1. PostgreSQL Testcontainers Configuration

In this example, the Testcontainers Jupiter static `@Container` follows the test class lifecycle; `@DirtiesContext(AFTER_CLASS)` prevents cached Spring contexts from retaining the `DataSource` after the container stops. Do not configure parallel test cases sharing an extension/container in unsupported ways. Tests in this class run sequentially by default.

Test configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class OutboxFaultTestConfiguration {

    @Bean
    @Primary
    ControlledEnrollmentFaults controlledFaults() {
        return new ControlledEnrollmentFaults();
    }
}
```

`@Primary` swaps in the test probe over the production no-op; no Mockito mocks on services/repositories are needed since the goal is testing **real transactions and PostgreSQL**.

### 8.2. JUnit Test Class

```java
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.context.annotation.Import;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Import(OutboxFaultTestConfiguration.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentOutboxIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;
    @Autowired ControlledEnrollmentFaults faults;

    private final List<UUID> ownedRequestIds =
        new ArrayList<>();

    private ResponseEntity<String> post(
            UUID requestId, UUID courseId) {
        ownedRequestIds.add(requestId);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", requestId.toString());

        return http.exchange(
            "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                new CreateEnrollmentRequest(
                    courseId, "learner-it-" + requestId),
                headers),
            String.class);
    }

    private int businessRows(UUID requestId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM enrollments
            WHERE request_id=?
            """, Integer.class, requestId);
    }

    private int outboxRows(UUID requestId) {
        return jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM outbox_events
            WHERE aggregate_id IN (
                SELECT enrollment_id
                FROM enrollments
                WHERE request_id=?
            )
            """, Integer.class, requestId);
    }

    @Test
    void committedCommandHasBusinessRowAndOutboxIntent()
            throws Exception {

        UUID requestId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        ResponseEntity<String> response =
            post(requestId, courseId);

        assertThat(response.getStatusCode())
            .as("requestId=%s HTTP create", requestId)
            .isEqualTo(HttpStatus.CREATED);

        JsonNode body = mapper.readTree(response.getBody());
        UUID enrollmentId = UUID.fromString(
            body.path("enrollmentId").asText());

        URI location = response.getHeaders().getLocation();
        assertThat(location).isNotNull();
        assertThat(location.getPath())
            .isEqualTo("/enrollments/" + enrollmentId);

        assertThat(body.path("status").asText())
            .isEqualTo("PENDING_ACTIVATION");

        assertThat(businessRows(requestId))
            .as("requestId=%s committed business rows",
                requestId)
            .isEqualTo(1);

        assertThat(outboxRows(requestId))
            .as("requestId=%s committed outbox rows",
                requestId)
            .isEqualTo(1);

        Map<String,Object> row = jdbc.queryForMap("""
            SELECT event_id, payload, status
            FROM outbox_events
            WHERE aggregate_id=?
            """, enrollmentId);

        assertThat(row.get("status")).isEqualTo("PENDING");
        UUID eventId = (UUID) row.get("event_id");

        JsonNode payload = mapper.readTree(
            row.get("payload").toString());

        assertThat(payload.path("eventId").asText())
            .isEqualTo(eventId.toString());
        assertThat(payload.path("enrollmentId").asText())
            .isEqualTo(enrollmentId.toString());
        assertThat(payload.path("courseId").asText())
            .isEqualTo(courseId.toString());
        assertThat(payload.path("eventType").asText())
            .isEqualTo("EnrollmentCreated");
    }

    @Test
    void failureAfterBusinessInsertRollsBackEverything() {
        UUID requestId = UUID.randomUUID();
        faults.failAfterBusiness(requestId);

        ResponseEntity<String> result =
            post(requestId, UUID.randomUUID());

        assertThat(result.getStatusCode())
            .as("requestId=%s injected W1 error", requestId)
            .isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);

        assertThat(businessRows(requestId)).isZero();
        assertThat(outboxRows(requestId)).isZero();
    }

    @Test
    void failureAfterOutboxInsertAlsoRollsBackBothRows() {
        UUID requestId = UUID.randomUUID();
        faults.failAfterOutbox(requestId);

        ResponseEntity<String> result =
            post(requestId, UUID.randomUUID());

        assertThat(result.getStatusCode())
            .as("requestId=%s injected W2 error", requestId)
            .isEqualTo(HttpStatus.INTERNAL_SERVER_ERROR);

        assertThat(businessRows(requestId)).isZero();
        assertThat(outboxRows(requestId)).isZero();
    }

    @AfterEach
    void cleanupOnlyOwnedRows() {
        // Relay worker is not enabled in this class.
        for (UUID requestId : ownedRequestIds) {
            jdbc.update("""
                DELETE FROM outbox_events
                WHERE aggregate_id IN (
                    SELECT enrollment_id
                    FROM enrollments
                    WHERE request_id=?
                )
                """, requestId);

            jdbc.update("""
                DELETE FROM enrollments WHERE request_id=?
                """, requestId);
        }

        faults.reset();
        ownedRequestIds.clear();
    }
}
```

This illustrates a class **using real HTTP + real PostgreSQL** and reading post-transaction state. To execute, the project needs the beans/migrations from sections 6–7, matching test dependencies, and no background relay scheduler consuming `PENDING` rows during the assertions.

### 8.3. Note on Returning HTTP 500 on Fault

When `IllegalStateException` from a faultpoint is unmapped by a handler, Spring Boot/MVC defaults to 500. If your project defines a custom `@ControllerAdvice`, actual status codes may differ. **The oracle is not merely 500**: the decisive evidence for W1/W2 is zero **committed business or outbox rows** for that request ID.

### 8.4. Failure Between INSERTs Differs from Failure After COMMIT

In W1/W2, the transaction rolls back because the error fires before commit. In W3 (client timeout after server commit), a request may already have written the enrollment and outbox. Tests need lookup via `Idempotency-Key` or resource query APIs and must verify zero duplicates on retry. Never `catch TimeoutException` and assert DB count = 0: that assumption fails in window W3.

### 8.5. Why Query DB by Request ID?

`SELECT COUNT(*) FROM outbox_events` on a shared database picks up events from other tests. Tests must assert/delete only data they own. If the outer business row rolled back, the subquery returns zero; it would not catch an unrelated orphan outbox row lacking an enrollment. With the current foreign key, an outbox row requires an aggregate row so orphans are invalid; under a different schema, store `requestId` directly in payload/outbox to trace rollbacks/cleanup.

### 8.6. W3 Extension Exercise

Add an idempotency table:

```sql
CREATE TABLE command_results (
    request_id UUID PRIMARY KEY,
    enrollment_id UUID NOT NULL
                  REFERENCES enrollments(enrollment_id),
    response_status INTEGER NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP
);
```

When a POST with K committed and its response dropped:

1. Client retries the **same K**, never creating a new K.
2. Service detects K before/under concurrent execution and replays the prior logical result per contract; a unique constraint alone **is insufficient** to replay responses.
3. Query `enrollments` and `command_results`: one logical enrollment.
4. Query outbox: one logical `EnrollmentCreated` intent.
5. If replay status per contract differs from 201 (e.g., 200), assert the published contract rather than guessing.

## 9. Part B — Relay, Kafka ACK, and Duplicate Records

### 9.1. Single-Worker Relay to Reproduce Failure Windows

To isolate **W4/W5**, this example assumes a **single relay worker**, with no scheduler/concurrent publishers scanning the same outbox row. This is a test harness simplification, not a horizontally scalable production relay design.

Each `publish(eventId)` call:

1. Reads the `PENDING` outbox row.
2. Increments `attempts`, keeping `eventId`, key, and payload intact.
3. Sends the Kafka record and **awaits broker ACK** within a deadline.
4. Invokes the fault hook after ACK but before marking `SENT`.
5. If the hook succeeds, marks the row `SENT` and sets `published_at`.
6. If it fails before or after ACK, the row stays `PENDING`; the next attempt resends the **same** logical event.
7. If send times out, never conclude Kafka definitely did not receive the record.

### 9.2. Event-ID-Keyed Fault Probe

```java
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

interface RelayFaultProbe {
    void afterAckBeforeMark(UUID eventId);
}

final class ControlledRelayFaults implements RelayFaultProbe {

    private final Set<UUID> failOnce =
        ConcurrentHashMap.newKeySet();

    void failAfterAckOnce(UUID eventId) {
        failOnce.add(eventId);
    }

    @Override
    public void afterAckBeforeMark(UUID eventId) {
        if (failOnce.remove(eventId)) {
            throw new IllegalStateException(
                "synthetic failure after broker ACK");
        }
    }

    void reset() {
        failOnce.clear();
    }
}
```

Production wires a no-op bean; tests override with `@Primary`. Never use a global boolean `failNext` lest sibling tests intercept the fault.

### 9.3. Relay with Real `KafkaTemplate`

```java
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
class SingleWorkerOutboxRelay {

    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, String> kafka;
    private final RelayFaultProbe faults;
    private final String topic;

    SingleWorkerOutboxRelay(
            JdbcTemplate jdbc,
            KafkaTemplate<String, String> kafka,
            RelayFaultProbe faults,
            @Value("${demo.enrollment-topic:enrollment.events.v1}")
                String topic) {
        this.jdbc = jdbc;
        this.kafka = kafka;
        this.faults = faults;
        this.topic = topic;
    }

    void publish(UUID eventId) {
        Map<String, Object> row = jdbc.queryForMap("""
            SELECT aggregate_id, payload, status
            FROM outbox_events
            WHERE event_id=?
            """, eventId);

        if (!"PENDING".equals(row.get("status"))) {
            return;
        }

        jdbc.update("""
            UPDATE outbox_events
            SET attempts=attempts+1
            WHERE event_id=? AND status='PENDING'
            """, eventId);

        try {
            // CompletableFuture: wait for broker send result.
            kafka.send(
                topic,
                row.get("aggregate_id").toString(),
                row.get("payload").toString())
                .get(5, TimeUnit.SECONDS);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "relay interrupted", interrupted);
        } catch (Exception failure) {
            throw new IllegalStateException(
                "relay broker ACK not confirmed", failure);
        }

        // Fault after broker ACK, before DB status update.
        faults.afterAckBeforeMark(eventId);

        jdbc.update("""
            UPDATE outbox_events
            SET status='SENT',
                published_at=CURRENT_TIMESTAMP
            WHERE event_id=? AND status='PENDING'
            """, eventId);
    }
}
```

**Critical limitation:** `SELECT` then send lacks **atomic claim/leasing**, making it unsafe for multiple relay workers. Production requires `FOR UPDATE SKIP LOCKED`, leases/heartbeats/fencing, backoff, retry budgets, monitoring, and poison-record policies. Never hold a PostgreSQL transaction open across the network call pretending it forms distributed ACID; **at-least-once delivery** plus consumer dedup is the practical contract.

`kafka.send(...).get` awaits the send result per producer config (acks/retries/idempotence); it does not prove the consumer finished business effects. The post-ACK fault hook simulates a logical crash point without replacing real process-kill recovery tests.

### 9.4. Expected Outcomes Matrix

| Fault | DB Outbox Post-Fault | Kafka Broker | Retry | What Must Be Protected |
| --- | --- | --- | --- | --- |
| Definite send failure before broker receipt | PENDING | Absent per deterministic faultpoint | Yes | Durable intent never lost |
| Send timeout, ACK ambiguous | PENDING | Possibly 0 or ≥1 | Yes, same `eventId` | Never claim beyond evidence |
| ACKed then fault before mark | PENDING | At least one record | May duplicate | Logical effect once |
| Send + mark succeed | SENT | Record present | Do not re-poll row | Valid event contract |
| DB mark fails post-ACK | PENDING | Record present | May duplicate | Consumer dedup |

Outbox ensures **publish intent is never lost** after business commit; it does not guarantee a single physical Kafka record.

## 10. Kafka Testcontainers: Testing Post-ACK Faults

### 10.1. Class Setup

Use class-scoped PostgreSQL + Kafka containers, Spring Kafka, and `@DynamicPropertySource` for Kafka bootstrap/topic. The example uses the Testcontainers `KafkaContainer` API with a Confluent image; depending on version you may switch to `ConfluentKafkaContainer`. Never mix incompatible container classes and images.

```java
import java.util.UUID;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    properties = {
        "spring.kafka.producer.key-serializer=" +
          "org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.producer.value-serializer=" +
          "org.apache.kafka.common.serialization.StringSerializer"
    })
@Import(RelayFaultTestConfiguration.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentRelayKafkaIT {

    static final String TOPIC =
        "enrollment-it-" + UUID.randomUUID();

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse(
                "confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(
            DynamicPropertyRegistry props) {
        props.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
        props.add(
            "demo.enrollment-topic", () -> TOPIC);
    }

    // Add fields and methods below.
}
```

Test config for relay hook:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class RelayFaultTestConfiguration {

    @Bean
    @Primary
    ControlledRelayFaults controlledRelayFaults() {
        return new ControlledRelayFaults();
    }
}
```

Production no-op:

```java
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class NoopRelayFaultProbe implements RelayFaultProbe {
    @Override
    public void afterAckBeforeMark(UUID eventId) { }
}
```

### 10.2. Dedicated Topic Creation and Test Observer

```java
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.NewTopic;
import org.apache.kafka.clients.consumer.*;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.junit.jupiter.api.BeforeAll;

@BeforeAll
static void createTestTopic() throws Exception {
    try (AdminClient admin = AdminClient.create(
            Map.of(
                AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
                kafka.getBootstrapServers()))) {

        admin.createTopics(List.of(
            new NewTopic(TOPIC, 1, (short) 1)))
            .all()
            .get(15, TimeUnit.SECONDS);
    }
}

private KafkaConsumer<String, String> observer() {
    Properties props = new Properties();
    props.put(
        ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        kafka.getBootstrapServers());
    props.put(
        ConsumerConfig.GROUP_ID_CONFIG,
        "observe-" + UUID.randomUUID());
    props.put(
        ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
        "earliest");
    props.put(
        ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
        "false");
    props.put(
        ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class);
    props.put(
        ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class);

    KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(props);
    consumer.subscribe(List.of(TOPIC));
    return consumer;
}
```

`@BeforeAll` runs after the extension starts the containers. If you need a consumer reading only records **after** a specific instant, await assignment and `seek` to the target offset; here `earliest` on an isolated topic captures both published records. No other test can delete the topic/container.

### 10.3. Event-ID Consumer Reader with Deadline

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import org.apache.kafka.clients.consumer.*;

private List<ConsumerRecord<String, String>> findEvents(
        KafkaConsumer<String, String> observer,
        UUID eventId,
        int wanted,
        Duration deadline) throws Exception {

    List<ConsumerRecord<String, String>> found =
        new ArrayList<>();
    long stop =
        System.nanoTime() + deadline.toNanos();

    while (System.nanoTime() < stop
            && found.size() < wanted) {
        ConsumerRecords<String, String> records =
            observer.poll(Duration.ofMillis(200));

        for (ConsumerRecord<String, String> record : records) {
            JsonNode event = mapper.readTree(record.value());
            if (eventId.toString().equals(
                    event.path("eventId").asText())) {
                found.add(record);
            }
        }
    }

    return found;
}
```

This method belongs inside the class with `@Autowired ObjectMapper mapper` and the Kafka observer above. If a record carries malformed JSON/schema, never skip it silently: surface the parser/event contract error clearly.

### 10.4. Test: ACKed Yet Not Yet Marked `SENT`

```java
@Autowired JdbcTemplate jdbc;
@Autowired ObjectMapper mapper;
@Autowired SingleWorkerOutboxRelay relay;
@Autowired ControlledRelayFaults relayFaults;

@Test
void ackThenFaultMakesRetrySendSameEventTwice()
        throws Exception {

    UUID requestId = UUID.randomUUID();
    UUID enrollmentId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    jdbc.update("""
        INSERT INTO enrollments(
            enrollment_id, request_id, course_id,
            learner_sub, status)
        VALUES (?, ?, ?, ?, 'PENDING_ACTIVATION')
        """, enrollmentId, requestId, courseId,
        "synthetic-learner");

    String eventJson = mapper.writeValueAsString(
        new EnrollmentCreatedEvent(
            eventId, enrollmentId, courseId,
            "EnrollmentCreated"));

    jdbc.update("""
        INSERT INTO outbox_events(
            event_id, aggregate_id, event_type, payload)
        VALUES (?, ?, 'EnrollmentCreated', ?::jsonb)
        """, eventId, enrollmentId, eventJson);

    try (KafkaConsumer<String, String> reader =
            observer()) {
        relayFaults.failAfterAckOnce(eventId);

        assertThatThrownBy(() -> relay.publish(eventId))
            .isInstanceOf(IllegalStateException.class)
            .hasMessageContaining("after broker ACK");

        assertThat(jdbc.queryForObject("""
            SELECT status FROM outbox_events
            WHERE event_id=?
            """, String.class, eventId))
            .isEqualTo("PENDING");

        relay.publish(eventId);

        assertThat(jdbc.queryForObject("""
            SELECT status FROM outbox_events
            WHERE event_id=?
            """, String.class, eventId))
            .isEqualTo("SENT");

        var matching =
            findEvents(
                reader, eventId, 2,
                Duration.ofSeconds(15));

        assertThat(matching)
            .as("eventId=%s broker receives two " +
                "physical records on ACK-before-mark retry",
                eventId)
            .hasSize(2);

        assertThat(matching)
            .allSatisfy(record -> {
                assertThat(record.key())
                    .isEqualTo(enrollmentId.toString());
                assertThat(record.value())
                    .contains(eventId.toString());
            });
    } finally {
        relayFaults.reset();
        jdbc.update("""
            DELETE FROM outbox_events WHERE event_id=?
            """, eventId);
        jdbc.update("""
            DELETE FROM enrollments
            WHERE enrollment_id=?
            """, enrollmentId);
    }
}
```

All members in 10.2–10.4 combine into one test class; do not paste each block verbatim as an independent Java file. With a single broker container and stable producer config, two acknowledged Kafka sends in this fault injection cleanly appear as two records. In unstable network/broker environments, avoid using physical record count as a universal invariant: the invariant to preserve is **same `eventId`**, paired with downstream deduplication by event ID.

### 10.5. What This Test Proves and Does Not Prove

**Proven:**

- Outbox stays `PENDING` after failing **post-broker-ACK**.
- Retry sends the identical payload, key, and `eventId`.
- Real broker holds records matching the schema.
- Relay eventually marks `SENT`.

**Not Yet Proven:**

- Consumer committed the progress effect.
- Relay claim leases are safe across multiple instances.
- Production Kafka broker cluster failover/replication.
- That physical Kafka duplicates can never exceed two.
- That eventual delivery meets load SLOs.

Part C next uses an inbox and business effect to verify **consumer idempotency**.

## 11. Part C — Consumer Inbox and One Logical Business Effect

### 11.1. What Must the Consumer Guarantee?

Kafka can redeliver a record after network glitches, offset commit failures, or consumer rebalances. If the handler receives `EnrollmentCreated(eventId=V)` again, `initializeProgress(E)` must not duplicate per contract.

Basic design:

```text
Kafka record (eventId=V, enrollmentId=E)
    -> BEGIN consumer local transaction
        INSERT processed_events(consumer_name, V)
            ON CONFLICT DO NOTHING
        if newly inserted:
            INSERT learning_progress(enrollmentId=E)
    -> COMMIT
    -> acknowledge/commit Kafka offset
```

`processed_events` and `learning_progress` must commit in the same database transaction. If the marker commits while the business effect rolls back, redelivery is skipped and data is lost. If the business effect commits while the marker rolls back, redelivery duplicates the effect.

### 11.2. Handler with Inbox Deduplication

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;

@Service
class ProgressEventHandler {

    private final JdbcTemplate jdbc;
    private final TransactionTemplate transaction;

    ProgressEventHandler(
            JdbcTemplate jdbc,
            TransactionTemplate transaction) {
        this.jdbc = jdbc;
        this.transaction = transaction;
    }

    void handle(EnrollmentCreatedEvent event) {
        transaction.executeWithoutResult(status -> {

            int claimed = jdbc.update("""
                INSERT INTO processed_events(
                    consumer_name, event_id)
                VALUES ('learning-progress', ?)
                ON CONFLICT DO NOTHING
                """, event.eventId());

            if (claimed == 0) {
                // Event already completed by this consumer.
                return;
            }

            jdbc.update("""
                INSERT INTO learning_progress(
                    enrollment_id, state)
                VALUES (?, 'INITIALIZED')
                """, event.enrollmentId());
        });
    }
}
```

**Important:** never rely solely on `ON CONFLICT DO NOTHING` on the progress row for all side effects; if the consumer also sends HTTP calls, emails, or payment charges, design idempotency at those boundaries too. Including the consumer name in the inbox namespace allows multiple distinct consumers to process the same event independently.

### 11.3. Handler Integration Test at the PostgreSQL Boundary

```java
@Test
void redeliveredEventCreatesOneLogicalProgressEffect() {

    UUID eventId = UUID.randomUUID();
    UUID enrollmentId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();

    EnrollmentCreatedEvent event =
        new EnrollmentCreatedEvent(
            eventId, enrollmentId, courseId,
            "EnrollmentCreated");

    try {
        handler.handle(event);
        handler.handle(event);  // intentional redelivery

        Integer inbox = jdbc.queryForObject("""
            SELECT COUNT(*) FROM processed_events
            WHERE consumer_name='learning-progress'
              AND event_id=?
            """, Integer.class, eventId);

        Integer progress = jdbc.queryForObject("""
            SELECT COUNT(*) FROM learning_progress
            WHERE enrollment_id=?
            """, Integer.class, enrollmentId);

        assertThat(inbox)
            .as("eventId=%s processed marker count",
                eventId)
            .isEqualTo(1);

        assertThat(progress)
            .as("eventId=%s logical progress effect count",
                eventId)
            .isEqualTo(1);
    } finally {
        jdbc.update("""
            DELETE FROM learning_progress
            WHERE enrollment_id=?
            """, enrollmentId);
        jdbc.update("""
            DELETE FROM processed_events
            WHERE consumer_name='learning-progress'
              AND event_id=?
            """, eventId);
    }
}
```

This method body sits in a test with `@Autowired ProgressEventHandler handler`, `JdbcTemplate jdbc`, and PostgreSQL Testcontainers. **It does not test Kafka listener deserialization/offset handling**; to verify broker → listener, publish two real records and await handler projection, or wire a listener container with isolated test topics/groups.

### 11.4. Injecting a Failure Between Inbox INSERT and Business Effect

Add an `afterInboxInsert(eventId)` test hook **inside** `TransactionTemplate` that throws `RuntimeException` once:

```text
First attempt:
  INSERT processed_events(V)     -- uncommitted
  injected failure
  ROLLBACK
Expected:
  inbox count(V)=0
  progress count(E)=0

Second attempt / redelivery:
  INSERT processed_events(V)
  INSERT learning_progress(E)
  COMMIT
Expected:
  inbox count(V)=1
  progress count(E)=1
```

If `inbox count=1` after the failure while `progress count=0`, the transaction boundary is broken. Asserting only that the handler threw an exception is a weak oracle. Key the hook by `eventId`, never a global mutable flag.

### 11.5. Consumer Offset Acknowledgement

Normally, offsets are ACKed/committed **only after** the side-effect transaction completes, per error handler/container config. Crashing after DB commit yet before offset commit causes broker redelivery; the inbox prevents duplicate effects. Committing the offset before DB commit when DB fails loses the record permanently—test listener policy explicitly when required by scope.

Kafka transactions/exactly-once processing have specific semantics and bounds, and **never** automatically unite a business database and external providers into one distributed ACID transaction.

### 11.6. When Should the Inbox Store a Payload Hash?

An `eventId` resent with a **different payload** severely violates the event-identity/contract guarantee. An inbox keyed only by `(consumer, eventId)` silently ignores the differing payload without warning. If the domain must detect mismatches, store `payload_hash`/`schemaVersion` and compare on duplicate `eventId`; never let tests pass silently just because a unique marker existed.

## 12. Part D — Saga: Multiple Local Transactions and Compensation

### 12.1. When Outbox Alone Is Insufficient

Outbox cannot roll back an already-committed charge in Payment Service when Enrollment Service fails. For paid enrollments, business rules require:

- Inventory reserves a seat.
- Payment charges successfully.
- Enrollment is confirmed.
- If the charge is **definitely declined before any effect**, release the seat.
- If confirmation fails **after charging**, refund then release per policy.
- If charge outcome is unknown, query the provider by stable idempotency key before taking further action.
- If compensation fails, persist durable state to retry/reconcile.
- Every step can resume after a restart without producing duplicate effects.

A **Saga** is a stateful sequence of local business transactions with compensating actions; it achieves **business-level eventual consistency**, not atomic rollback across databases/services.

### 12.2. Minimum State Machine

```mermaid
stateDiagram-v2
    [*] --> STARTED
    STARTED --> RESERVE_UNKNOWN: reserve timeout
    STARTED --> SEAT_HELD: reserve confirmed
    RESERVE_UNKNOWN --> SEAT_HELD: lookup confirms hold
    RESERVE_UNKNOWN --> MANUAL_REVIEW: unresolved beyond policy
    SEAT_HELD --> CHARGE_UNKNOWN: charge timeout
    SEAT_HELD --> CHARGED: charge confirmed
    SEAT_HELD --> COMPENSATING: charge declined
    CHARGE_UNKNOWN --> CHARGED: lookup confirms charge
    CHARGE_UNKNOWN --> COMPENSATING: lookup proves no charge
    CHARGE_UNKNOWN --> MANUAL_REVIEW: unresolved
    CHARGED --> COMPLETED: enrollment confirmed
    CHARGED --> COMPENSATING: confirmation failed
    COMPENSATING --> COMPENSATION_PENDING: refund/release fails
    COMPENSATION_PENDING --> COMPENSATED: retry succeeds
    COMPENSATING --> COMPENSATED: refund/release succeed
    COMPENSATION_PENDING --> MANUAL_REVIEW: retry budget exceeded
    COMPLETED --> [*]
    COMPENSATED --> [*]
    MANUAL_REVIEW --> [*]
```

**Note:** `MANUAL_REVIEW` does not mean side effects were rolled back. It means automation could not resolve the Saga and controlled intervention is needed. Never lump unresolved Sagas into a generic `FAILED` state and delete state, losing track of charges/refunds.

### 12.3. Stable Keys per Remote Effect

Given `sagaId=S` (synthetic UUID):

| Operation | Idempotency Key | Why Needed |
| --- | --- | --- |
| Inventory reserve | `S:reserve` | Retries do not hold multiple seats |
| Payment charge | `S:charge` | Retries do not charge twice |
| Payment refund | `S:refund` | Compensation retries do not refund repeatedly |
| Inventory release | `S:release` | Compensation retries do not release repeatedly |
| Enrollment confirm | `S:confirm` | Resumes do not create duplicate enrollments |

Idempotency keys must be **persisted durably or derived deterministically from `sagaId`**. Never generate a fresh UUID when retrying the same intent. If a provider lacks idempotency/status lookup, a Saga cannot promise exactly-once effects; document reconciliation/manual intervention policies clearly.

### 12.4. Persist State Before and After Every Remote Operation

A durable sequence looks like:

```text
BEGIN DB transaction:
  persist sagaId, stage STARTED, reserveKey
COMMIT

Remote inventory.reserve(reserveKey)
  -> possible success / failure / timeout

BEGIN DB transaction:
  persist SEAT_HELD + holdId
COMMIT

Remote payment.charge(chargeKey)
  -> possible success / decline / timeout

BEGIN DB transaction:
  persist CHARGED + paymentId
COMMIT

Confirm enrollment in local DB transaction,
then persist COMPLETED
```

**Never** keep a PostgreSQL transaction open holding locks across remote HTTP calls to mimic a distributed transaction. Network timeouts can happen **after remote commit**; local rollback cannot revoke remote holds/payments. Use remote idempotency keys + status lookup + durable state.

### 12.5. Saga State Migration

```sql
CREATE TABLE paid_enrollment_sagas (
    saga_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    course_id UUID NOT NULL,
    stage VARCHAR(40) NOT NULL,
    reserve_key VARCHAR(100) NOT NULL UNIQUE,
    charge_key VARCHAR(100) NOT NULL UNIQUE,
    refund_key VARCHAR(100) NOT NULL UNIQUE,
    release_key VARCHAR(100) NOT NULL UNIQUE,
    hold_id VARCHAR(120),
    payment_id VARCHAR(120),
    error_code VARCHAR(100),
    attempts INTEGER NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL
               DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_paid_enrollment_sagas_active
    ON paid_enrollment_sagas(stage, updated_at)
    WHERE stage NOT IN (
        'COMPLETED','COMPENSATED','MANUAL_REVIEW');
```

Production schemas need check constraints, stage transition guards, lease/recovery metadata, compensation history, normalized provider responses, and audit policies. `version` supports optimistic locking when multiple Saga workers can resume the same saga; updates should enforce `WHERE version=?` and `version=version+1`.

### 12.6. Saga Transition Matrix

| Current Stage | Operation Outcome | Next Stage | Durable Effect/Oracle |
| --- | --- | --- | --- |
| STARTED | Reserve succeeds | SEAT_HELD | Inventory hold lookup sees one hold |
| STARTED | Reserve times out | RESERVE_UNKNOWN | No new reserve key created |
| RESERVE_UNKNOWN | Lookup finds hold | SEAT_HELD | Existing `holdId` persisted |
| SEAT_HELD | Charge succeeds | CHARGED | Payment ledger has one charge |
| SEAT_HELD | Definitely declined | COMPENSATING | No charge; must release hold |
| SEAT_HELD | Charge times out | CHARGE_UNKNOWN | Outcome unresolved; never assume 0 charges |
| CHARGE_UNKNOWN | Lookup confirms charged | CHARGED | Never charge again with a new key |
| CHARGE_UNKNOWN | Lookup proves not charged | COMPENSATING | Never refund a nonexistent charge |
| CHARGED | Confirm succeeds | COMPLETED | Active enrollment + remote effects |
| CHARGED | Confirm fails | COMPENSATING | Initiate refund and release |
| COMPENSATING | Compensation succeeds | COMPENSATED | Zero active hold/charge remaining |
| COMPENSATING | Compensation times out/fails | COMPENSATION_PENDING | Keep intent and keys for retry |
| COMPENSATION_PENDING | Retry succeeds | COMPENSATED | Remote ledgers match expectations |
| UNKNOWN past deadline | Cannot reconcile | MANUAL_REVIEW | Never claim rollback |

**Testing implication:** in Sagas, observations span **durable stage + remote ledgers/business effects**. Observing `saga.stage == COMPENSATED` is insufficient if the fake/real provider still holds a seat or keeps a charge unrefunded.

## 13. Part E — Designing Fault Injection for Sagas

### 13.1. Two Different Ways to Fake Dependencies

**WireMock:** simulates HTTP requests/responses at the network boundary. You verify HTTP methods, paths, headers, bodies, retry counts, and real HTTP client timeouts. However, a stub returning 201 or sleeping into a timeout **does not prove a remote business effect committed**.

**Stateful fake ledger:** stores Inventory/Payment state in a test map/database, allowing you to deliberately:

- Commit a hold/charge then drop the response.
- Return `DECLINED` before charging.
- Time out on refund even if the refund occurred.
- Fail release temporarily, then succeed on retry.
- Look up outcomes by idempotency key.

Stateful fakes verify **business effects** and compensation; if the fake is only an in-memory Java bean, the test skips HTTP serialization. You can wrap the stateful fake behind a real HTTP server (WireMock extension/stateful fake service) to test network and business ledgers together, provided you define clearly when the fake commits.

### 13.2. Provider Contract Test Harness

```java
import java.util.Optional;
import java.util.UUID;

record Hold(String holdId, String reserveKey) {}
record Charge(String paymentId, String chargeKey) {}

interface InventoryGateway {
    Hold reserve(String reserveKey, UUID courseId);
    Optional<Hold> findHold(String reserveKey);
    void release(String releaseKey, String holdId);
    boolean isHeld(String holdId);
}

interface PaymentGateway {
    Charge charge(String chargeKey, long amountMinor);
    Optional<Charge> findCharge(String chargeKey);
    void refund(String refundKey, String paymentId);
    boolean isRefunded(String paymentId);
}

class RemoteOutcomeUnknown extends RuntimeException {
    RemoteOutcomeUnknown(String message) {
        super(message);
    }
}

class PaymentDeclined extends RuntimeException {
    PaymentDeclined() {
        super("payment declined before charge");
    }
}

class CompensationTemporarilyUnavailable
        extends RuntimeException {
    CompensationTemporarilyUnavailable() {
        super("compensation dependency unavailable");
    }
}
```

`amountMinor` represents minor currency units (e.g., `1500` = `15.00` for two decimal places). Business amounts/currencies must come from independent fixtures/specs rather than being hardcoded from provider responses if protecting the business oracle.

### 13.3. Stateful Payment Fake: Commit Then Drop ACK

```java
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

final class PaymentLedgerFake implements PaymentGateway {

    private final Map<String, Charge> chargesByKey =
        new ConcurrentHashMap<>();

    private final Set<String> loseChargeAckOnce =
        ConcurrentHashMap.newKeySet();

    private final Set<String> declineOnce =
        ConcurrentHashMap.newKeySet();

    private final Set<String> failRefundOnce =
        ConcurrentHashMap.newKeySet();

    private final Set<String> refundKeys =
        ConcurrentHashMap.newKeySet();

    private final Set<String> refundedPayments =
        ConcurrentHashMap.newKeySet();

    void loseAckAfterCharge(String chargeKey) {
        loseChargeAckOnce.add(chargeKey);
    }

    void declineBeforeCharge(String chargeKey) {
        declineOnce.add(chargeKey);
    }

    void failNextRefund(String refundKey) {
        failRefundOnce.add(refundKey);
    }

    @Override
    public Charge charge(String chargeKey, long amountMinor) {
        if (declineOnce.remove(chargeKey)) {
            throw new PaymentDeclined();
        }

        // Provider ledger has a stable idempotent effect.
        Charge charge = chargesByKey.computeIfAbsent(
            chargeKey,
            key -> new Charge(
                "PAY-" + UUID.randomUUID(), key));

        if (loseChargeAckOnce.remove(chargeKey)) {
            // Effect exists, but caller does not see response.
            throw new RemoteOutcomeUnknown(
                "charge committed, response lost");
        }

        return charge;
    }

    @Override
    public Optional<Charge> findCharge(String chargeKey) {
        return Optional.ofNullable(chargesByKey.get(chargeKey));
    }

    @Override
    public void refund(
            String refundKey, String paymentId) {
        if (failRefundOnce.remove(refundKey)) {
            throw new CompensationTemporarilyUnavailable();
        }

        refundKeys.add(refundKey);
        refundedPayments.add(paymentId);
    }

    @Override
    public boolean isRefunded(String paymentId) {
        return refundedPayments.contains(paymentId);
    }

    int countChargesByKey(String key) {
        return chargesByKey.containsKey(key) ? 1 : 0;
    }

    void clearOnly(String chargeKey, String refundKey) {
        Charge previous = chargesByKey.remove(chargeKey);
        if (previous != null) {
            refundedPayments.remove(previous.paymentId());
        }
        loseChargeAckOnce.remove(chargeKey);
        declineOnce.remove(chargeKey);
        failRefundOnce.remove(refundKey);
        refundKeys.remove(refundKey);
    }
}
```

Fake limitations:

- `computeIfAbsent` models a logical charge by key; it does not simulate real provider DB transactions, multi-node races, or external double-charge bugs.
- `findCharge` returns strongly consistent results immediately in-JVM. Real providers may have eventual/UNKNOWN lookup lag; when lookup returns `Optional.empty`, a Saga cannot always equate that with "definitely never charged" unless the provider's lookup contract guarantees it.
- `refund` is idempotent in this fake via `refundedPayments`; production must honor provider refund keys/policies and handle pending refund states.
- The code above does not store amount/currency in the ledger, so it **does not** catch reusing a key with a different amount. Production contract tests must record amount/currency and reject mismatched reuse.
- The fake throws `PaymentDeclined` before side effects and `RemoteOutcomeUnknown` **after** side effects. That distinction is the crux of failure-window testing.

### 13.4. Stateful Inventory Fake

```java
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

final class InventoryLedgerFake implements InventoryGateway {

    private final Map<String, Hold> holdsByKey =
        new ConcurrentHashMap<>();

    private final Map<String, Boolean> heldById =
        new ConcurrentHashMap<>();

    @Override
    public Hold reserve(String key, UUID courseId) {
        Hold hold = holdsByKey.computeIfAbsent(
            key,
            k -> new Hold("HOLD-" + UUID.randomUUID(), k));

        heldById.putIfAbsent(hold.holdId(), true);
        return hold;
    }

    @Override
    public Optional<Hold> findHold(String key) {
        return Optional.ofNullable(holdsByKey.get(key));
    }

    @Override
    public void release(String releaseKey, String holdId) {
        // Repeated release is a no-op for the same hold.
        heldById.put(holdId, false);
    }

    @Override
    public boolean isHeld(String holdId) {
        return Boolean.TRUE.equals(heldById.get(holdId));
    }

    void clearOnly(String reserveKey) {
        Hold hold = holdsByKey.remove(reserveKey);
        if (hold != null) {
            heldById.remove(hold.holdId());
        }
    }
}
```

The fake keeps its API simple to highlight **hold state**. Production must verify capacity/TTL/ownership, release operation identity, and races among concurrent holds. An in-JVM fake ledger never replaces DB/broker tests for Inventory Service itself.

### 13.5. Test-Only Dependency Injection

In `@SpringBootTest`, you can wire:

```java
@TestConfiguration(proxyBeanMethods = false)
class SagaProviderTestConfiguration {

    @Bean
    @Primary
    InventoryLedgerFake fakeInventory() {
        return new InventoryLedgerFake();
    }

    @Bean
    @Primary
    PaymentLedgerFake fakePayment() {
        return new PaymentLedgerFake();
    }
}
```

Both classes implement the Gateway interfaces, so Spring injects them into the Saga orchestrator in place of production HTTP clients. When testing **RestClient serialization** specifically, do not override the Gateway with an in-memory fake; point the endpoint to a real WireMock server. Never conflate those scopes and report a test verified HTTP networking when it only called Java interfaces.

## 14. Saga Orchestrator: Persisting State Before Remote Calls

### 14.1. Component Responsibilities

An architecture might separate:

```text
PaidEnrollmentController
    -> PaidEnrollmentSagaService
       -> SagaRepository (PostgreSQL)
       -> InventoryGateway (HTTP or test fake ledger)
       -> PaymentGateway (HTTP or test fake ledger)
       -> EnrollmentConfirmation (local DB transaction)
       -> Scheduler/Reconciler (durable resume)
```

Correctness rests on **durable transitions** and **stable keys**, not on an entire `resume()` method running end-to-end without crashing.

### 14.2. Stage-by-Stage Orchestrator Skeleton

```java
// Skeleton: interfaces SagaRepository and ConfirmationService
// are owned by the application and must be implemented
// against PostgreSQL with transaction/optimistic locking.

@Service
class PaidEnrollmentSagaService {

    private final SagaRepository sagas;
    private final InventoryGateway inventory;
    private final PaymentGateway payment;
    private final ConfirmationService confirmation;

    // Constructor injection omitted for lesson focus.

    UUID start(UUID requestId, UUID courseId) {
        // Persist STARTED, stable keys, resource ownership.
        return sagas.createStarted(requestId, courseId);
    }

    void advanceOnce(UUID sagaId) {
        SagaState saga = sagas.load(sagaId);

        switch (saga.stage()) {
            case STARTED -> {
                try {
                    Hold hold = inventory.reserve(
                        saga.reserveKey(), saga.courseId());

                    sagas.markSeatHeld(
                        sagaId, saga.version(), hold.holdId());
                } catch (RemoteOutcomeUnknown uncertain) {
                    sagas.markReserveUnknown(sagaId);
                }
            }
            case SEAT_HELD -> {
                try {
                    Charge charge = payment.charge(
                        saga.chargeKey(), saga.amountMinor());

                    sagas.markCharged(
                        sagaId, saga.version(),
                        charge.paymentId());
                } catch (PaymentDeclined declined) {
                    sagas.markCompensating(
                        sagaId, "PAYMENT_DECLINED");
                } catch (RemoteOutcomeUnknown uncertain) {
                    sagas.markChargeUnknown(
                        sagaId, "PAYMENT_OUTCOME_UNKNOWN");
                }
            }
            case CHARGED -> {
                try {
                    // Confirm enrollment + mark COMPLETED
                    // in one local DB transaction.
                    confirmation.confirmAndComplete(saga);
                } catch (KnownPreCommitFailure failure) {
                    sagas.markCompensating(
                        sagaId, "CONFIRMATION_FAILED");
                }
            }
            case COMPENSATING, COMPENSATION_PENDING ->
                attemptCompensation(sagaId);
            case CHARGE_UNKNOWN ->
                reconcileChargeByStableKey(sagaId);
            case RESERVE_UNKNOWN ->
                reconcileReserveByStableKey(sagaId);
            case COMPLETED, COMPENSATED, MANUAL_REVIEW -> {
                // Terminal according to domain policy.
            }
        }
    }

    // Implement these with durable saga state and
    // provider lookup/compensation contracts.
    void attemptCompensation(UUID sagaId) { /* ... */ }
    void reconcileChargeByStableKey(UUID sagaId) { /* ... */ }
    void reconcileReserveByStableKey(UUID sagaId) { /* ... */ }
}
```

**This is a design skeleton, not ready-to-build code.** You must supply `SagaState`, `SagaRepository`, `KnownPreCommitFailure`, constructor injection, optimistic-lock CAS, transaction boundaries, and retry/job lease policies. This practice focuses on **which behaviors must be tested**, rather than pretending a short switch statement handles all distributed failures.

### 14.3. State Must Be Persisted **Before or After** Each Remote Call

An orchestrator must never keep `holdId` and `paymentId` solely in local Java variables. If the process restarts after a remote effect before persisting the ID, only the stable key remains to look it up. The Saga store must persist keys **before remote calls** and record outcomes in local transactions **after verified responses**.

When multiple workers can resume the same Saga, use `version` CAS or leases/fencing so two workers cannot send remote commands under differing keys. Retrying with the same key guards against duplicate remote effects, yet does not replace concurrency control on DB state transitions.

### 14.4. Compensation Must Have Durable State

Suggested rules:

```text
If payment confirmed and enrollment confirm failed:
  persist COMPENSATING
  refund using stable refundKey
  if refund confirmed:
      release using stable releaseKey
  if both confirmed:
      persist COMPENSATED
  if either result failed/unknown:
      persist COMPENSATION_PENDING
      schedule retry/reconcile with same keys
```

**Never** mark `COMPENSATED` before both refund and release reach confirmed outcomes per contract. If refund times out after executing, lookup/refund idempotency lets you resume cleanly rather than issuing a refund with a fresh key. When the provider cannot supply a definite status, route to manual review rather than deleting the Saga.

### 14.5. Case "Charged Yet Not Confirmed"

When enrollment confirmation fails **before local commit**, you can retry confirmation with the same key if policy allows, or compensate if abandoning. When failure hits **during COMMIT** and commit outcome is unknown, never refund immediately: query authoritative enrollment state by Saga/confirmation key first. This mirrors payment timeout-after-effect.

### 14.6. Tests Must Inspect Both Saga DB and Remote Ledgers

Asserting `saga.stage == COMPENSATED` is insufficient if the fake provider still holds the seat or retains an unrefunded charge. Strong oracle:

```text
saga.stage == COMPENSATED
AND inventory.isHeld(holdId) == false
AND payment.isRefunded(paymentId) == true
AND no confirmed enrollment for sagaId
```

For a known pre-charge decline:

```text
saga.stage == COMPENSATED
AND inventory.isHeld(holdId) == false
AND payment.findCharge(chargeKey) == empty
```

If charge outcome is UNKNOWN:

```text
saga.stage == CHARGE_UNKNOWN
AND same chargeKey kept
AND no automatic claim that "charge absent"
```

In production, "`findCharge` empty" can reflect eventual lookup lag rather than strict proof of **zero charges**. Test fakes must model the lookup contract accurately.

## 15. JUnit Saga: Mid-Flight Failure Tests

### 15.1. Test Class Using Real Saga DB and Fake Ledgers

This section presents a **sample integration test template** for `PaidEnrollmentSagaService` once learners have implemented `SagaRepository`, the state machine, `ConfirmationService`, and the skeleton methods in section 14. Do not expect unimplemented methods to compile as-is.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.*;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE)
@Import(SagaProviderTestConfiguration.class)
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class PaidEnrollmentSagaIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired PaidEnrollmentSagaService sagas;
    @Autowired JdbcTemplate jdbc;
    @Autowired InventoryLedgerFake inventory;
    @Autowired PaymentLedgerFake payment;

    private final List<UUID> ownedSagaIds =
        new ArrayList<>();

    private UUID begin() {
        UUID sagaId = sagas.start(
            UUID.randomUUID(), UUID.randomUUID());
        ownedSagaIds.add(sagaId);
        return sagaId;
    }

    private String stage(UUID sagaId) {
        return jdbc.queryForObject("""
            SELECT stage FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);
    }

    private String holdId(UUID sagaId) {
        return jdbc.queryForObject("""
            SELECT hold_id FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);
    }

    private String paymentId(UUID sagaId) {
        return jdbc.queryForObject("""
            SELECT payment_id FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);
    }

    @AfterEach
    void cleanupOwnedSagas() {
        for (UUID id : ownedSagaIds) {
            // Ensure async workers are stopped or terminal
            // before deleting durable state in a real suite.
            payment.clearOnly(
                id + ":charge", id + ":refund");
            inventory.clearOnly(id + ":reserve");

            jdbc.update("""
                DELETE FROM paid_enrollment_sagas
                WHERE saga_id=?
                """, id);
        }
        ownedSagaIds.clear();
    }
}
```

**Constraint:** `SagaRepository.createStarted` must return the exact `sagaId` and derive deterministic keys from it (e.g., `S:reserve`/`S:charge`); the tests below assume that implementation. Provider fakes here are in-memory Java ledgers with isolated IDs, **not HTTP integration**.

### 15.2. Case S2: Payment Declined Before Effect

```java
@Test
void declinedChargeReleasesExistingInventoryHold() {

    UUID sagaId = begin();

    // STARTED -> SEAT_HELD
    sagas.advanceOnce(sagaId);
    assertThat(stage(sagaId)).isEqualTo("SEAT_HELD");

    String hold = holdId(sagaId);
    assertThat(inventory.isHeld(hold)).isTrue();

    payment.declineBeforeCharge(sagaId + ":charge");

    // SEAT_HELD -> COMPENSATING
    sagas.advanceOnce(sagaId);
    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATING");

    // COMPENSATING -> COMPENSATED
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .as("sagaId=%s expected compensated", sagaId)
        .isEqualTo("COMPENSATED");

    assertThat(inventory.isHeld(hold))
        .as("sagaId=%s hold must be released", sagaId)
        .isFalse();

    assertThat(payment.findCharge(
        sagaId + ":charge")).isEmpty();
}
```

Asserting only Saga stage misses an implementation that marks `COMPENSATED` while forgetting to call Inventory release. The test verifies the **remote ledger**, because Saga compensation is a business operation rather than a SQL rollback.

### 15.3. Case S3: Charge Committed, Response Lost

```java
@Test
void lostChargeResponseIsReconciledByStableKey() {

    UUID sagaId = begin();
    sagas.advanceOnce(sagaId); // seat held

    String chargeKey = sagaId + ":charge";
    payment.loseAckAfterCharge(chargeKey);

    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .as("sagaId=%s ambiguous remote payment", sagaId)
        .isEqualTo("CHARGE_UNKNOWN");

    assertThat(payment.countChargesByKey(chargeKey))
        .as("charge was committed at fake provider")
        .isEqualTo(1);

    // A later reconciliation uses the SAME chargeKey.
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId)).isEqualTo("CHARGED");
    assertThat(payment.countChargesByKey(chargeKey))
        .isEqualTo(1);

    // CHARGED -> COMPLETED after local confirmation.
    sagas.advanceOnce(sagaId);
    assertThat(stage(sagaId))
        .isEqualTo("COMPLETED");
}
```

This catches the broken pattern "timeout ⇒ not charged ⇒ create new payment key". After lookup, never re-charge with a new key and never refund a valid charge needed for an otherwise succeeding enrollment.

**Fake limit:** `findCharge` here answers strongly immediately. With eventual real provider lookups, "not found" might not yet prove absence; the Saga must stay in `CHARGE_UNKNOWN` until confirmation or policy threshold.

### 15.4. Case S4: Compensation Fails Once

Assume `ConfirmationService` has a sagaId-keyed failpoint throwing **before local commit** and the Saga persists `COMPENSATING`:

```java
@Test
void compensationFailureRemainsRetryable()
        throws Exception {

    UUID sagaId = begin();

    sagas.advanceOnce(sagaId); // STARTED -> SEAT_HELD
    sagas.advanceOnce(sagaId); // SEAT_HELD -> CHARGED

    String hold = holdId(sagaId);
    String chargedPaymentId = paymentId(sagaId);

    confirmationFaults.failBeforeCommit(sagaId);
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATING");

    payment.failNextRefund(sagaId + ":refund");

    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATION_PENDING");

    assertThat(payment.isRefunded(chargedPaymentId))
        .isFalse();

    // Retry uses same refund/release keys.
    sagas.advanceOnce(sagaId);

    assertThat(stage(sagaId))
        .isEqualTo("COMPENSATED");
    assertThat(payment.isRefunded(chargedPaymentId))
        .isTrue();
    assertThat(inventory.isHeld(hold))
        .isFalse();
}
```

This test requires adding the test-managed bean `confirmationFaults` in the project; it is an exercise skeleton and **cannot run verbatim** until failpoints and `ConfirmationService` are wired. If a Saga compensates in the reverse order (release before refund), intermediate ledger expectations shift accordingly; the final invariant remains **refund/release per business policy and durable retry state**.

### 15.5. Enrollment Confirmation Failing During COMMIT

Pre-commit failures have a clear outcome: local confirmation rolled back. When DB connectivity drops right at `COMMIT`, the outcome is `UNKNOWN`; the Saga must not jump straight to compensation before querying authoritative enrollment state using the Saga/confirmation key.

Tests need two **distinct** faultpoints:

1. `beforeCommitFailure`: guarantees no commit; tests rollback + compensation.
2. `commitOutcomeAmbiguous`: never claims rollback occurred; tests reconciliation/read-your-writes by stable key.

Never use one arbitrary `RuntimeException` to simulate both semantics.

### 15.6. Restart/Resume Case

To test recovery:

1. Persist `SEAT_HELD` or `CHARGE_UNKNOWN` in PostgreSQL.
2. Stop/cancel the prior worker without wiping the database.
3. Restart the Saga worker or boot a fresh context pointing to the **same test-owned database**.
4. Reload Saga state and keys from DB, never from old Java singleton fields.
5. Trigger resume and assert zero extra holds/charges with new keys.
6. Verify final stage and remote ledgers.

Calling `advanceOnce` twice in the same JVM verifies state-driven resume logic, yet **does not** prove real process-crash recovery. True crash recovery requires controlled process/container lifecycles backed by persistent DB across restarts.

## 16. Testing HTTP Provider Adapters with WireMock

### 16.1. Different Boundary from Fake Ledgers

When production `PaymentGateway` uses `RestClient` over HTTP:

```text
Saga orchestrator
  -> PaymentGateway adapter / RestClient
     -> HTTP POST /v1/charges
        -> WireMock dynamic port
```

Testing against real WireMock protects URLs, HTTP methods, serialization, headers, timeouts, and retries. Verify via the WireMock request journal; never treat Mockito `verify` as network evidence.

### 16.2. HTTP Request with the Right Key

```java
provider.stubFor(post(urlEqualTo("/v1/charges"))
    .withHeader(
        "Idempotency-Key",
        equalTo(chargeKey))
    .willReturn(
        aResponse()
            .withStatus(201)
            .withHeader(
                "Content-Type", "application/json")
            .withBody("""
                {"paymentId":"PAY-IT","state":"CHARGED"}
                """)));

// Invoke Spring RestClient-based payment adapter.
Charge receipt = paymentAdapter.charge(chargeKey, 1500);

assertThat(receipt.paymentId()).isEqualTo("PAY-IT");

provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/charges"))
    .withHeader(
        "Idempotency-Key",
        equalTo(chargeKey))
    .withRequestBody(
        matchingJsonPath("$.amountMinor",
            equalTo("1500"))));
```

Assumes `WireMockServer provider` started on a dynamic port, the adapter points to `provider.baseUrl()` via dynamic properties before Spring context init, and WireMock/AssertJ imports are present. In parallel tests, never call shared `resetAll` to wipe another test's stubs/journal; use isolated servers or match by synthetic `chargeKey`.

### 16.3. Known Failures vs. `UNKNOWN` Outcomes Are Not Equivalent

A stub returning HTTP 402/declined under a **definite no-charge contract** can be classified as `PaymentDeclined` to start releasing the hold.

A stub configured with a delay exceeding the HTTP client's read timeout only proves the **client did not receive a timely response**. By itself, it does not persist a durable charge ledger. To test W3/S3 ("payment committed then response dropped"), use a stateful HTTP fake server writing to a ledger **before** delaying/dropping the response, or a provider sandbox offering a query API. Oracles must read the ledger rather than inferring from delays.

### 16.4. Checking Retry Semantics in WireMock

```java
var calls = provider.findAll(
    postRequestedFor(urlEqualTo("/v1/charges")));

assertThat(calls)
    .as("sagaId=%s HTTP charge attempts", sagaId)
    .hasSize(expectedAttempts);

assertThat(calls)
    .allSatisfy(call ->
        assertThat(call.getHeader("Idempotency-Key"))
            .isEqualTo(sagaId + ":charge"));
```

HTTP attempt count is only a transport observation. A Saga can legitimately retry twice while producing **one logical payment effect** if the provider honors idempotency. Read the provider ledger to assert effect count.

### 16.5. Building an HTTP Stateful Fake Extension

You can build a fake HTTP provider using a dedicated test controller:

```text
POST /v1/charges
  -> fake ledger UPSERT by Idempotency-Key
  -> if test scenario=LOSE_ACK:
       sleep/drop HTTP response AFTER ledger commit

GET /v1/charges/by-key/{key}
  -> read fake ledger with defined consistency

POST /v1/refunds
  -> UPSERT refund by Idempotency-Key
  -> optionally fail/drop reply AFTER effect
```

When using WireMock extensions with custom stateful transformers, test the transformer/ledger itself to ensure the fault window fires in the exact right order. Never send test requests to production providers. Never let a fake provider execute logic driven by secret test HTTP headers that production apps might accept from external clients.

## 17. Comprehensive Practice Matrix: Where Does It Fail, Where Do You Assert?

This **test plan** ensures each case answers one explicit question. Not every case needs Kafka, PostgreSQL, HTTP, and external fakes running simultaneously.

| ID | Failure Point / Scenario | Observation Point | Expected Invariant |
| --- | --- | --- | --- |
| O01 | Valid POST, no fault | HTTP + PostgreSQL | 201, valid Location, 1 enrollment, 1 outbox |
| O02 | Fault after business INSERT | PostgreSQL | 0 committed enrollments, 0 outbox |
| O03 | Fault after outbox INSERT before COMMIT | PostgreSQL | Both business and outbox roll back |
| O04 | SQL JSON serialization/constraint failure | PostgreSQL | Same transaction rolls back cleanly |
| O05 | Client loses HTTP response after DB commit | PostgreSQL + idempotency lookup | Request K has 1 logical enrollment/event |
| O06 | Relay definite failure before send | Outbox row | PENDING/retryable; intent preserved |
| O07 | Kafka send ACK ambiguous | Outbox + Kafka evidence if available | Never assert zero broker records blindly |
| O08 | ACKed then relay fault before mark | Kafka + PostgreSQL | Same `eventId` republishable; eventually SENT |
| O09 | Two relay workers claim same row | DB claim/lease + Kafka | Retries/leases lose no events; monitor duplicates |
| O10 | Consumer processes record once | Inbox + progress | 1 processed marker, 1 progress effect |
| O11 | Consumer redelivery with same `eventId` | Inbox + progress | Still 1 logical effect |
| O12 | Fault after inbox insert before business effect | PostgreSQL transaction | Roll back both inbox and progress; retry succeeds |
| O13 | Consumer commits effect yet offset not ACKed | Kafka listener + DB | Redelivery causes no double apply |
| O14 | Same `eventId` with differing payload | Event contract + inbox hash | Detect mismatch, never silently overwrite |
| S01 | Inventory reserve succeeds | Inventory fake ledger + Saga DB | 1 hold, `SEAT_HELD` |
| S02 | Reserve times out before/after effect | Saga + Inventory lookup | `RESERVE_UNKNOWN`, stable reserve key |
| S03 | Payment definitely DECLINED pre-effect | Saga + ledgers | Release hold, `COMPENSATED`, no charge |
| S04 | Payment charge commits then ACK lost | Saga + Payment ledger | `CHARGE_UNKNOWN`, 1 charge, reconcile |
| S05 | Payment status lookup returns UNKNOWN | Saga DB | Never auto-refund or charge with new key |
| S06 | Confirm enrollment fails before local commit | Saga + DB + ledgers | Transition to compensation/retry per policy |
| S07 | Confirm DB COMMIT outcome ambiguous | Primary DB + Saga | Reconcile rather than assuming rollback |
| S08 | Refund fails once | Saga + ledger | `COMPENSATION_PENDING`, retry same refund key |
| S09 | Refund ACK lost after refund commit | Saga + Payment status | No two logical refunds |
| S10 | Release hold fails once | Saga + Inventory ledger | Retry release same key; do not mark `COMPENSATED` early |
| S11 | Saga worker restarts after `CHARGE_UNKNOWN` | Durable Saga DB + ledgers | Resume without creating a new charge key |
| S12 | Two workers resume same saga | Optimistic lock/lease + ledgers | No double transitions/effects |
| I01 | Two parallel tests with distinct UUIDs | Database/topics/fakes | Neither deletes nor reads sibling fixtures |
| I02 | CI preflight missing Docker | Pipeline lifecycle | `NOT_EXECUTED`, never mislabeled a product bug |
| I03 | Test times out yet provider applied effect | Ledger + error state | Never infer timeout = rollback |

### 17.1. Prioritizing Cases

For a 90–120 minute workshop, proceed in tiers:

1. **Mandatory:** O01/O02/O03 — PostgreSQL atomicity and fault injection.
2. **Mandatory:** O08/O11 — Kafka duplicates and idempotent consumer effects.
3. **Mandatory:** S03/S04/S08 — known failure, unknown outcome, and compensation retries.
4. **Advanced:** O09/O13/S07/S11/S12 — concurrency, Kafka offsets, commit ambiguity, and crash recovery.
5. **CI audit:** I01/I02/I03 — isolation and pipeline classification.

Advanced cases require heavier infrastructure/harnesses and **cannot be inferred as passing** from basic cases.

## 18. CI: Running the Right Scope and Retaining Evidence

### 18.1. Splitting Test Suites by Dependencies

```text
compile / unitTest
    |
    +-- outbox-db-it
    |     PostgreSQL Testcontainers
    |     business + outbox transaction/rollback
    |
    +-- outbox-kafka-it
    |     PostgreSQL + Kafka Testcontainers
    |     relay send/ACK/duplicate
    |
    +-- consumer-it
    |     PostgreSQL (+ Kafka if testing listener)
    |     inbox transaction + redelivery
    |
    +-- saga-it
          PostgreSQL + controlled fake ledgers
          optionally WireMock for real HTTP adapter
```

Groups can run in parallel if resource IDs, topics, context/container lifecycles, and CI budgets are controlled; **never** let destructive broker-restart tests share a Kafka container with other tests.

### 18.2. Configuring JUnit Tags

```java
@Tag("integration")
@Tag("outbox")
class EnrollmentOutboxIT { /* ... */ }

@Tag("integration")
@Tag("messaging")
class EnrollmentRelayKafkaIT { /* ... */ }

@Tag("integration")
@Tag("saga")
class PaidEnrollmentSagaIT { /* ... */ }
```

When Gradle/Maven filters by tags, verify the build tool actually executes those classes; undiscovered tests can turn pipelines falsely green. Never disable Saga tests because they are tricky to stabilize without an explicit quarantine/coverage policy.

### 18.3. Provider-Neutral Pipeline

```yaml
stages:
  - name: compile
    run: gradle compileTestJava

  - name: environment_preflight
    check:
      - docker daemon reachable
      - image registry accessible
      - enough disk and memory

  - name: outbox_db_it
    run: integration tests tagged outbox

  - name: messaging_it
    run: integration tests tagged messaging

  - name: saga_it
    run: integration tests tagged saga

  - name: collect
    always: true
    artifacts:
      - JUnit XML
      - build logs
      - test container logs (redacted)

  - name: aggregate
    require:
      - all mandatory suites passed
      - required tests discovered
      - environment preflight passed
```

This is a **pseudoconfiguration diagram**, not verbatim runnable syntax for GitHub Actions/GitLab/Jenkins. Real pipelines must use `always` semantics to collect artifacts on test failure and preserve exit codes. Never set `ignoreFailures=true` and let the build PASS without a separate test-aggregation gate.

### 18.4. Identifiers and Isolation for CI

- Unique `runId` per CI job/fork.
- Unique UUIDs for `requestId`, `eventId`, `enrollmentId`, `sagaId`.
- Kafka topics/groups per test class/run or ID-filtered records; never use `auto.offset.reset=latest` if events may publish before assignment.
- PostgreSQL Testcontainers scoped to class/context matching Spring context caching; never leave DataSources pointing at stopped containers.
- WireMock scenario fakes keyed by request key or per-test servers; never `resetAll` shared instances during parallel runs.
- Fake ledgers avoid unowned global static state; clean up by the test's keys.
- If using `@Execution(CONCURRENT)`, audit all mutable state; samples using static `@Container` with the Jupiter extension require caution with parallel execution depending on version.
- Key failpoints by resource ID rather than a global "fail next payment" toggle.
- Never delete another test's topic/bucket/DB schema.
- For async Saga workers, wait for terminal states or stop workers/futures before teardown.

### 18.5. Bounded Waits, Not Fixed Sleeps

```java
await()
    .alias("sagaId=" + sagaId +
           " must be COMPENSATED")
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        String actual = jdbc.queryForObject("""
            SELECT stage FROM paid_enrollment_sagas
            WHERE saga_id=?
            """, String.class, sagaId);

        assertThat(actual)
            .as("sagaId=%s expected=COMPENSATED " +
                "actual=%s; source=PostgreSQL",
                sagaId, actual)
            .isEqualTo("COMPENSATED");
    });
```

Poll the **durable Saga stage**. Once terminal, verify provider ledgers too; a right DB stage while a hold/charge remains uncompensated is still a bug. Test deadlines are not p95/p99 guarantees; measuring latency SLOs needs dedicated workloads and metrics.

### 18.6. Reporting Expected/Actual and Failure Windows

```text
test=PaidEnrollmentSagaIT.lostChargeResponseIsReconciled
sagaId=<synthetic UUID>
failureWindow=PAYMENT_COMMITTED_RESPONSE_LOST
expectedStageAfterFault=CHARGE_UNKNOWN
actualStageAfterFault=CHARGE_UNKNOWN
expectedPaymentEffects=1
actualFakePaymentEffects=1
reconciliationKey=<sagaId>:charge
expectedFinalStage=COMPLETED
actualFinalStage=COMPLETED
postgresEvidence=PASS
providerFakeLedgerEvidence=PASS
realHttpProviderEvidence=NOT_IN_SCOPE
result=PASS
```

A Kafka report:

```text
test=EnrollmentRelayKafkaIT.ackThenFault
eventId=<synthetic UUID>
expectedOutboxAfterFault=PENDING
actualOutboxAfterFault=PENDING
source=PostgreSQL
expectedBrokerDelivery=at least one before retry
actualMatchingKafkaRecords=2 (controlled experiment)
finalOutboxStatus=SENT
consumerBusinessEffect=NOT_EVALUATED
result=PASS
```

**Never** report consumer effect PASS without a consumer test. Distinguish `NOT_IN_SCOPE`, `NOT_EVALUATED`, and `UNKNOWN`. In timeout tests where broker ACK status is unclear, never write "Kafka no event" when you only know the call got no response.

## 19. Anti-Patterns to Avoid

### 19.1. Assuming `@Transactional` Covers Remote Calls

```java
@Transactional
void payAndReserve() {
    inventory.reserve(...);  // remote side effect
    payment.charge(...);     // remote side effect
    jdbc.update("INSERT ...");
}
```

If JDBC rolls back, remote holds/charges **do not undo automatically**. Use Saga/compensation, stable keys, and status lookups.

### 19.2. Publishing to Kafka Before Local Commit

If send ACKs then DB rolls back, consumers process events for nonexistent aggregates. Use transactional outbox or a clearly designed consistency pattern; never assume a transaction annotation commits Kafka and DB together.

### 19.3. Asserting Only Response Status

HTTP 201 does not prove the outbox row committed; HTTP timeout does not prove DB rolled back. Query authoritative sources post-request by business key and record scope.

### 19.4. Using Mockito `verify` Instead of Broker Evidence

`verify(kafkaTemplate).send(...)` proves a mock call, not broker ACK. For messaging integration, read real records from Kafka Testcontainers. For consumer effects, inspect inbox/projection DBs too.

### 19.5. Demanding Exactly One Physical Kafka Record Under At-Least-Once

In ACK-before-mark windows, duplicate physical records are expected possibilities. The invariant is normally **one logical effect**, not one physical delivery; enforce via event ID and inbox.

### 19.6. Marking Outbox `SENT` Before Kafka ACK

If marked `SENT` and send then fails, the event is lost. Failure-window tests must catch `SENT` rows lacking broker records. The relay in section 9 intentionally marks post-ACK.

### 19.7. Creating a Fresh `eventId` on Retry

If the same outbox intent retries with a new event ID, the consumer inbox cannot deduplicate by ID. Preserve the logical event's `eventId`; physical Kafka offsets can differ.

### 19.8. Retrying Remote Payment with a New Key After Timeout

The remote charge may have committed. A new key risks double charging. Use stable keys and lookup/reconcile before deciding.

### 19.9. Marking Saga `COMPENSATED` Before Provider Compensation Verification

Compensations also suffer timeouts/unknowns; persist `COMPENSATION_PENDING`, retry with stable keys, and verify remote ledgers. Never delete Saga rows while unresolved.

### 19.10. Using WireMock Delay as Proof a Charge Committed

An HTTP stub delay only proves the response arrived late. Observing business effects requires a **stateful fake ledger** or provider status API. Never conflate network observations with business observations.

### 19.11. Cleaning the DB While Workers Still Run

`@AfterEach` deleting enrollment/outbox/Saga rows right after `POST 202` returns can break in-flight workers and pollute subsequent tests. Await terminal states/futures or manage worker lifecycles before cleanup.

### 19.12. Testing Every Dependency in One Case

An integration test checking local outbox rollback needs no Kafka. Separate tests by boundary so failures pinpoint transactions, relays, consumers, or Sagas. Add only targeted end-to-end cross-chain tests where warranted.

### 19.13. Catching Broad `Exception` and Reporting "Timeout"

A `NullPointerException` in a helper or HTTP 401 must never be hidden by broad `ignoreExceptions()`. Retry only defined transient errors, preserve causes on timeout wraps, and log last actual state alongside expected conditions.

### 19.14. Claiming "Exactly Once" Without Defining the Level

Distinguish:

- One outbox **logical intent** per command.
- Physical Kafka **records** may exceed one.
- One consumer **processed marker** per event ID.
- One **business effect** per event ID.
- Provider **idempotent charge/refund** per operation key.

Tests must claim only the layers they actually observed.

## 20. End-of-Chapter Exercise: Build Your Own Suite and Grade Outcomes

### 20.1. Problem Statement

Using the paid enrollment system from section 1, structure an independent lab into **four parts**:

**Part A — Transactional Outbox (PostgreSQL)**

- Create migrations for `enrollments` and `outbox_events`.
- Implement a service creating enrollment and outbox in one transaction.
- Add failpoints keyed by `requestId` after business INSERT and after outbox INSERT.
- Write at least three integration tests: `O01/O02/O03`.
- Verify HTTP info + committed DB state, not just thrown exceptions.

**Part B — Broker Relay and Consumer**

- Implement a relay sending the same `eventId`, awaiting Kafka ACK, then marking `SENT`.
- Add a faultpoint post-broker-ACK/pre-DB-mark.
- Use Kafka Testcontainers; write a test reading real event payload/keys from the broker.
- Implement consumer inbox + progress effect in one local DB transaction.
- Redeliver the same `eventId` and assert one processed marker and one progress effect.
- Document clearly where at-least-once physical delivery vs. logical effect applies.

**Part C — Saga Under Mid-Flight Failures**

- Create a Saga table with durable stages/keys and optimistic version.
- Implement `InventoryGateway` and `PaymentGateway` (test fake ledgers).
- Test pre-effect charge declined → release hold.
- Test charge committed then response lost → `CHARGE_UNKNOWN` and lookup with same key.
- Test refund failing once → `COMPENSATION_PENDING` then retry succeeds.
- Verify final Saga stage **and** remote ledger states.
- Time permitting, replace Java fakes with HTTP stateful fakes + WireMock adapter tests.

**Part D — CI and Diagnostics**

- Separate test tags/suites for PostgreSQL, Kafka, and Saga.
- Avoid global cleanup across parallel test methods.
- Collect JUnit XML and container logs on failure.
- Report synthetic `requestId`/`eventId`/`sagaId`, expected/actual/source/deadline per test.
- Classify infrastructure failures separately from business assertion failures.

### 20.2. Step-by-Step Procedure

1. **Write business invariants.** Define O1–O4 and S1–S4 before coding.
2. **Map failure windows.** Place faultpoints at W1/W2/W5 and Saga charge/refund windows.
3. **Choose authoritative observations.** HTTP responses, committed DB rows, Kafka consumer records, remote ledgers, and state machines.
4. **Provision real scoped infrastructure.** PostgreSQL Testcontainers/migrations for Outbox; Kafka Testcontainers only for relay/consumer.
5. **Generate unique fixtures.** Unique UUIDs for requests/enrollments/events/sagas/transaction keys; zero real user data.
6. **Write happy paths first.** O01 and clean Saga completion.
7. **Write rollback tests.** O02/O03 in-transaction failpoints.
8. **Write relay ambiguity test.** ACK before mark, retry preserving `eventId`.
9. **Write consumer idempotency tests.** Redelivery and failure inside the inbox transaction.
10. **Write Saga unknown/compensation tests.** Separate known decline, timeout-after-effect, and refund retry.
11. **Audit cleanup.** Workers terminal before DB deletes; consumers closed; fake ledgers cleared by key.
12. **Run individually, per class, and full suite.** Audit all shared state before enabling parallelism.
13. **Inspect reports.** Go beyond `PASS/FAIL` to capture expected/actual and boundaries.
14. **Rerun failures carefully.** Preserve first failure; never blindly rerun until green.
15. **State limitations.** Never claim real crash recovery was tested if using only in-process fault hooks.

### 20.3. 100-Point Grading Scale

| Criterion | Max Points | Passing Condition |
| --- | ---: | --- |
| Business invariants/oracle | 15 | Independent expectations, clear scope |
| Outbox transaction rollback | 20 | O01/O02/O03 include post-commit DB readback |
| Kafka relay ACK/duplicate | 15 | W5 faultpoint, `eventId` preserved, broker evidence |
| Consumer inbox idempotency | 15 | Marker + effect in one transaction, redelivery tested |
| Saga known vs. unknown failure | 15 | Known decline separated from timeout-after-effect |
| Compensation retry | 10 | Durable pending state and accurate remote ledgers |
| Isolation/CI/evidence | 10 | Scoped fixtures, bounded waits, JUnit XML, report |
| **Total** | **100** | All parts backed by matching evidence |

This is an instructional rubric, not a mandatory CI gate policy. A test with dozens of assertions that fails to distinguish failure windows can still fail this rubric.

### 20.4. Sample Submission Report

```yaml
lesson: "Testing Outbox or Saga Under Mid-Flight Failures"
testRunId: "<synthetic UUID>"

outbox:
  businessCommitAndEventIntent: PASS
  rollbackAfterBusinessInsert: PASS
  rollbackAfterOutboxInsert: PASS
  brokerAckBeforeMark:
    source: "Kafka + PostgreSQL"
    expected: "same eventId re-deliverable"
    actual: "2 physical records with one eventId"
    result: PASS
  consumerLogicalEffect:
    source: "consumer PostgreSQL"
    expected: 1
    actual: 1
    result: PASS

saga:
  knownChargeDecline:
    expected: "COMPENSATED, hold released, no charge"
    actual: "COMPENSATED, released=true, chargeCount=0"
    result: PASS
  lostChargeResponse:
    expected: "CHARGE_UNKNOWN then reconcile"
    actual: "CHARGE_UNKNOWN then CHARGED"
    result: PASS
  refundRetry:
    expected: "COMPENSATION_PENDING then COMPENSATED"
    actual: "COMPENSATION_PENDING then COMPENSATED"
    result: PASS

notInScope:
  - "real production payment provider"
  - "multi-node broker failover"
  - "full process crash/restart"
status: COMPLETED
```

Use **actuals from a real run** when writing reports; values above merely illustrate report format. The `status: COMPLETED` field in this **illustrative report** is unrelated to lesson YAML metadata status fields.

## 21. Troubleshooting Guide When Tests Fail

| Symptom | Possibility | Next Check |
| --- | --- | --- |
| O01 returns 201 yet outbox=0 | Business+outbox not on same code path/transaction | SQL, transaction proxy, after-commit behavior |
| O02 keeps business row after exception | Inactive transaction, auto-commit, or self-invocation | Spring proxy, `@Transactional`, post-commit DB read |
| O03 business=0 yet outbox=1 | Outbox in different transaction or schema | Transaction manager, DataSource, FK/scope |
| HTTP timeout yet enrollment exists | Response lost after commit | Query by `requestId`/idempotency result |
| Kafka send called yet no record | Send un-ACKed, broker/serialization/topic error | Future outcome, bootstrap, topic metadata |
| Outbox SENT yet Kafka lacks event | Marked before ACK or wrong topic/group/offset | Mark timing, producer logs, observer assignment |
| Relay post-ACK fault yet outbox SENT | Faultpoint placed after mark or mark committed early | Code ordering, SQL state |
| Two broker records with same `eventId` | At-least-once retry/ACK ambiguity | Consumer logical effect—not automatically a bug |
| Consumer `progressCount=2` | Broken inbox transaction/idempotency | Unique keys, processed markers, side effects |
| `Inbox count=1, progressCount=0` | Marker committed before business effect | Transaction boundary, failpoint after inbox |
| Kafka event has wrong `courseId` | Mapping/schema bug | Fixture-driven oracle, redacted raw payload |
| Kafka poll times out | Consumer assignment/offset, relay off, wrong topic | Topic/group/offset/outbox status |
| Saga `CHARGE_UNKNOWN` yet fake Payment has charge | **Expected** after ACK loss | Reconcile by stable charge key |
| Saga auto-releases hold when payment `UNKNOWN` | Too eager before outcome determined | Provider lookup, state guards |
| Saga `COMPENSATED` yet hold still active | Missing/failed release | Inventory ledger + compensation state |
| Saga `COMPENSATED` yet payment unrefunded | Compensation marked too early | Payment ledger/receipt/retry |
| Refund called twice producing double refund | Unstable key or non-idempotent provider | Stable refund key + ledger |
| Passes alone, fails in suite | Shared fixtures/fault hooks | IDs, static state, WireMock reset, Kafka topic |
| Container running yet JDBC fails | Readiness/port/connection mismatch | Docker logs, mapped host/port, Spring context |
| Kafka consumer test slow in CI | Resource budget/assignment/huge topic | Dedicated topic, group readiness, Docker CPU |
| Saga test PASSES using Java fakes only | HTTP boundary untested | Add WireMock adapter test, mark `NOT_IN_SCOPE` |
| DB cleanup FK fails | Async worker still running or bad delete order | Wait terminal; child-before-parent |
| JUnit XML missing after test JVM exit 137 | OOM/resource termination | Runner/container memory, forks |
| Provider stub returns 503, test says payment declined | Wrong error classification | Provider contract, safe error code, retry policy |
| Test waits forever in `PENDING` | Scheduler disabled/stuck lease | Worker status, queue, timeout budget |

### 21.1. Conclusions Not to Jump To

- `Connection refused` alone does not mean Docker is down: could be stale host/port or Spring bean config.
- HTTP `500` alone does not prove a product bug: could be colliding fixture keys or missing migrations.
- Kafka timeout alone does not mean the broker missed the record: consumer assignment/offset/filter may be wrong.
- Payment timeout alone does not mean uncharged: fake ledgers or provider lookups confirm state.
- `COMPENSATION_PENDING` is not necessarily a permanent failure: may be the expected state before retry.
- A green rerun does not automatically mean the prior failure was infra: could be an app/test race.

## 22. Self-Assessment Questions

1. Why are outbox and Saga not synonymous?
2. Between which writes does an outbox preserve atomicity?
3. Does an outbox place PostgreSQL and Kafka inside the same transaction?
4. If Kafka send ACKed yet outbox was not marked, what can the retry do?
5. Why must `eventId` stay constant across retries?
6. When should you assert a Kafka record vs. a logical business effect?
7. How should the consumer inbox marker and business effect commit?
8. Why does committing the consumer offset before the business transaction risk losing effects?
9. If a test only runs `verify(kafkaTemplate.send)`, which boundaries are missing?
10. When a server POST commits and the client times out, can you infer rollback?
11. Is passing `Idempotency-Key` enough without DB uniqueness or replay logic?
12. Does `@Transactional` on a JUnit test roll back an HTTP server thread?
13. What oracles do faults after business INSERT and after outbox INSERT require?
14. Why query the DB by specific `requestId` rather than table-wide `COUNT(*)`?
15. When are dedicated Kafka topics/groups needed vs. filtering by `eventId`?
16. Is a Saga a distributed ACID transaction or business compensation?
17. Why does `PaymentDeclined` differ from `RemoteOutcomeUnknown`?
18. Does a provider fake timing out prove payment committed?
19. How do you properly simulate "committed then response lost"?
20. When a charge committed and the response dropped, should you reuse the old key or generate a new one?
21. Why is `findCharge=empty` on an eventual provider not strict proof of absence?
22. Can a Saga mark `COMPENSATED` before refund/release confirmation?
23. If refund times out after executing, how must it be handled?
24. When should a Saga enter `MANUAL_REVIEW` instead of continuing automatic retries?
25. Which durable state/keys must a restarting Saga worker load from the database?
26. What distinguishes a pre-commit failpoint from COMMIT outcome ambiguity?
27. Why is a static global failpoint unsuitable for parallel JUnit?
28. Does `@DirtiesContext` automatically wipe Kafka records or PostgreSQL rows?
29. Which boundaries must a CI report capture evidence for?
30. How do you distinguish a test harness failure from a product defect on an HTTP 500?
31. When tests pass with Java fake ledgers, can you claim the HTTP provider integration was tested?
32. Why is an Awaitility deadline not a performance SLO?
33. Why do test quarantines/green reruns not replace root-cause fixes?
34. How does `NOT_EVALUATED` differ from `NOT_IN_SCOPE` in a report?
35. Which three lowest-cost tests would you choose first to catch outbox/Saga defects?

## 23. Checklist Before Completing the Practice

### 23.1. Contracts and Failure Windows

- [ ] Identified which client/consumer/provider observes each outcome.
- [ ] Wrote independent oracles from invariants rather than merely comparing response == DB.
- [ ] Distinguished local outbox transactions from multi-service Saga transactions.
- [ ] Mapped faultpoints W1/W2/W3/W4/W5/W6 and Saga charge/compensation windows.
- [ ] Distinguished known failures, timeout/ACK ambiguity, and confirmed remote effects.
- [ ] Explicitly documented which boundaries are in vs. out of scope per test.

### 23.2. Outbox and PostgreSQL

- [ ] Business row and outbox intent live in **one** Spring-managed local transaction.
- [ ] Failures between the two INSERTs roll back both business row and outbox.
- [ ] Tests read committed state post-method/HTTP transaction, not just ORM managed entities.
- [ ] Tests use synthetic `requestId`/`eventId` and query by owner.
- [ ] Never use `@Transactional` on JUnit tests to fake server-thread rollback.
- [ ] Event payload key/type/schema/aggregate ID match fixtures.
- [ ] Outbox intent is never conflated with Kafka broker delivery.
- [ ] Post-commit timeouts never assume the database definitely rolled back.

### 23.3. Relay and Consumer

- [ ] Relay marks `SENT` **after** broker ACK is confirmed.
- [ ] Failures post-ACK/pre-mark allow retrying the same logical `eventId`.
- [ ] Multi-worker relays implement proper claim/lease/fencing rather than naive `SELECT`-then-send.
- [ ] Kafka tests use a real broker and read records matching `eventId`/topic/key.
- [ ] Kafka consumer group/offset/assignment readiness is controlled.
- [ ] Consumer inbox marker and business effect share one DB transaction.
- [ ] Redelivery with the same `eventId` causes no double logical effect.
- [ ] Consumer failures after inbox insert roll back cleanly and recover on retry.
- [ ] Tests do not demand physically single Kafka delivery when the contract promises at-least-once.

### 23.4. Saga and Compensation

- [ ] Saga state, keys, and attempts are stored durably.
- [ ] Reserve/charge/refund/release use stable idempotency keys.
- [ ] Known payment declines are classified separately from payment response timeouts.
- [ ] On `UNKNOWN` charge outcomes, provider lookup/reconciliation runs before compensating.
- [ ] Refund/release can fail; `COMPENSATION_PENDING` state is preserved rather than deleted.
- [ ] Saga reaches `COMPENSATED` only after provider effects are compensated per contract.
- [ ] Pre-commit confirmation errors are distinguished from ambiguous COMMIT outcomes.
- [ ] Multi-worker Saga resumption uses optimistic locking/leases.
- [ ] Recovery tests restart/resume from durable state rather than old Java objects.
- [ ] Tests check both remote ledgers and Saga DB, not just stage fields.

### 23.5. CI, Isolation, and Reporting

- [ ] Testcontainers use proper lifecycles so Spring contexts never point to stopped containers.
- [ ] Fixtures/messaging resources/failpoints are isolated per test/run.
- [ ] No `TRUNCATE`/dropping shared resources.
- [ ] No shared WireMock `resetAll` across parallel tests.
- [ ] Background workers/futures stop or reach terminal state before cleanup.
- [ ] Awaitility, Kafka polling, and barriers all enforce deadlines.
- [ ] Failure messages record expected/actual/source/`requestId`/`eventId`/`sagaId`.
- [ ] JUnit XML, logs, and container diagnostics are collected on failure.
- [ ] Docker/registry/readiness failures are never conflated with business assertion failures.
- [ ] No blind retries masking root causes.
- [ ] Logs/artifacts contain zero auth tokens, payment secrets, cookies, or real PII.
- [ ] Never extrapolate SLOs from a single test deadline or green run.
- [ ] Reports use `UNKNOWN`/`NOT_EVALUATED`/`NOT_IN_SCOPE` accurately.
- [ ] I can explain which tests prove local atomicity, broker delivery, and Saga compensation.

## 24. Key Takeaways

**Transactional outbox** keeps **business rows and event intents** consistent inside **one database transaction**. It does not span PostgreSQL and Kafka in one transaction. When a relay fails after broker ACK yet before marking, **two physical Kafka records can appear**; consumer inboxes and local business transactions must prevent **double logical effects**.

**Sagas** coordinate steps that already produced remote effects such as seat holds and payments. A timeout never implies the remote operation did not run; a Saga must maintain durable state, stable idempotency keys, outcome lookups/reconciliation, and **retryable compensation**. Compensation must never be mistaken for system-wide ACID rollback.

For both patterns, integration tests deliver real value when faults target **exact failure windows**, oracles inspect **the right boundaries** (HTTP, PostgreSQL, Kafka, inbox, provider ledgers), test data is isolated, and CI reports explicitly document expected/actual outcomes and observation sources. Doing so lets your test suite catch dropped events, duplicate business effects, broken rollbacks, missing compensations, and mishandled `UNKNOWN` states—bugs invisible when checking only HTTP status codes or mock method invocations.
