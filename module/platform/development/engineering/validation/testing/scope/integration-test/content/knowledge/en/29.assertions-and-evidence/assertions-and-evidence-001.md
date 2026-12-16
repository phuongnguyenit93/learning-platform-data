# Selecting Observable Outcomes from Public Boundaries

> **Chapter:** Assertions and Evidence  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **contract-observable outputs** from internal implementation-only state or method calls.
2. Identify the public boundary of an integration test: HTTP request/response, API state readback, events emitted via a broker, contracts with external services, or durable data at a chosen storage boundary.
3. Build an **independent test oracle** from business requirements; choose assertions strong enough to detect defects without coupling tightly to implementation details.
4. Explain the difference between `201 Created`, `202 Accepted`, method return, transaction commit, outbox persisted, broker acknowledgement, and consumer projection updated.
5. Design an evidence set for success, error, rollback, absence of side effects, retry/idempotency, and eventual consistency.
6. Write Spring Boot `RANDOM_PORT` + JUnit + PostgreSQL Testcontainers integration tests, using real HTTP and querying committed state to confirm the API and database agree.
7. Verify response status, headers, media type, JSON semantic fields, and resource location reliably, avoiding blind comparisons of raw JSON, timestamps, or random IDs.
8. Choose the right way to observe outbound HTTP with WireMock and Kafka with a test consumer/consumer DB boundary, without equating `Mockito.verify` to proof of real communication.
9. Use deadline-bounded polling, `runId`/`requestId`/`eventId`, and controlled failure points to test async effects without relying on `Thread.sleep`.
10. Organize reproducible, diagnostic CI evidence: fixtures, expected/observed values, source of truth, correlation, conclusion boundaries, and non-sensitive information.

## 1. "Having a Result" vs. "Having Evidence of a Result"

Suppose the learning platform has a course enrollment flow:

```text
Client
  -> POST /enrollments
      -> EnrollmentController
      -> EnrollmentService
          -> PostgreSQL enrollments
          -> PostgreSQL outbox_events
  <- HTTP 201 + Location

OutboxRelay -> Kafka EnrollmentCreated
Consumer -> LearningProgress projection
Client -> GET /enrollments/{id}
```

Some common checks that are **insufficient**:

- `verify(service).create(any())`: only proves a mock/spy saw a method call.
- `assertThat(result).isNotNull()`: a Java object exists, without knowing whether the database committed.
- `assertThat(status).isEqualTo(201)`: HTTP returned a success code, without knowing whether the row or outbox is correct.
- `log.contains("saved")`: the log could have been written before commit, buffered, or logged on the wrong branch.
- `future.isDone()`: the future completed, without knowing whether it succeeded or threw an exception; it may only have been enqueued.
- `kafkaTemplate.send(...)` was called: does not prove the broker received the record or that the consumer processed it.
- "No event seen after 100 ms": does not prove the event will not appear later.

To test **integration**, you need to select an outcome observable across a specific boundary and tie it to a contract: what the API says, what the authoritative data holds, what Kafka receives, and what the consumer eventually sees.

### 1.1. Three Questions Before Writing an Assert

1. **Who observes the outcome?** An HTTP API client, a Kafka consumer, an external provider, or a database adapter?
2. **Which boundary is in the test's scope?** Request/response, business transaction, outbox, broker, or downstream read model?
3. **What evidence rules out the defect to detect?** A response field, a post-commit DB row, an event payload, a status query, or a combined invariant?

If the defect to detect is "returning 201 even though the transaction rolled back", checking only HTTP 201 is a **weak oracle**. If the goal is contract-only testing of an HTTP adapter, querying a private database schema can be an **unnecessary assertion** that makes the test brittle during storage refactoring.

## 2. "Public" Means a **Contractual Boundary**, Not Just the `public` Keyword

A Java method with the `public` modifier is not automatically a public boundary for other systems. Conversely, a PostgreSQL table can be a **boundary that an integration test deliberately selects** to verify durability, even though the table is not a public API for end users.

Distinguish between:

| Observation | Who actually sees it | Expected stability | When to assert |
| --- | --- | --- | --- |
| HTTP status, headers, JSON body | External client | High if API is public/versioned | HTTP contract tests |
| `GET /resources/{id}` | API client/read model | High per contract | Verify state after command |
| Kafka topic/key/header/payload | Integrated consumer | High per event contract/version | Producer integration tests |
| Provider HTTP request | External service | High per provider API contract | Outbound client tests with WireMock/sandbox |
| Committed business DB row | Storage adapter/DB and test observer | Depends on owner schema | Persistence integration tests |
| Unpublished outbox row | Outbox relay and DB owner | Internal but a meaningful boundary | Transactional outbox integration |
| Consumer projection DB | Consumer/storage owner | Per test scope | Consumer integration/read-model tests |
| Java private field/call stack | Implementation | Low | Usually unit tests or diagnostics |
| Internal method invocation count | Mock/spy | Low | Orchestration tests, not a replacement for network evidence |
| Console log string | Logging subsystem | Not a business contract | Diagnostics; rarely the sole oracle |

**Principle:** Choose **the boundary closest to the test objective that remains sufficiently independent of the implementation**. For an HTTP controller, prefer HTTP observables; for persistence, add real database queries; for an event producer, read real records from Kafka if the scope requires it.

### 2.1. One Test Does Not Need to Assert Every System

If you are only testing that a controller returns `400` for a malformed UUID, there is no need to start Kafka to read a topic. If you are testing that "the business row and outbox commit together", real PostgreSQL transactions + row assertions may be enough; there is no need to wait for the Kafka consumer.

Expanding scope to the entire system does not automatically make a test more "reliable": adding unnecessary dependencies can make tests slow, flaky, hard to triage, and difficult to isolate fixtures.

### 2.2. Being Observable Does Not Automatically Prove Causality

Seeing a Kafka record E does not prove **which business path** produced E if the topic is shared with other tests. Seeing two DB rows does not prove which request is responsible if the fixture carries no requestId. Evidence needs **correlation identifiers and ownership scope**.

## 3. Four Evidence Layers for the Same Business Command

### 3.1. Observation Ladder Over Time

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as Application
    participant DB as PostgreSQL
    participant R as Outbox relay
    participant K as Kafka
    participant P as Consumer projection
    C->>A: POST /enrollments, key=K
    A->>DB: INSERT enrollment + outbox E
    DB-->>A: COMMIT
    A-->>C: 201 Created + Location
    Note over C,A: L1: command result visible
    C->>A: GET /enrollments/{id}
    A-->>C: 200 ACTIVE
    Note over DB: L2: durable data visible
    R->>K: publish event E
    K-->>R: broker ack
    Note over K: L3: event visible to broker reader
    K->>P: deliver E
    P->>P: commit projection + inbox
    Note over P: L4: downstream effect visible
```

The four levels have distinct meanings:

1. **L1 — HTTP command response:** The API returns status/header/body matching the contract.
2. **L2 — committed business state:** reading back the resource or authoritative DB after commit.
3. **L3 — integration event delivered:** the broker/test consumer sees a valid record with ID, key, and schema.
4. **L4 — downstream effect:** the consumer has committed the projection/inbox or the downstream API returns the specified result.

Do not infer L4 from L1. Especially with `202 Accepted`, L1 usually only means the request **was accepted for processing**, not L2, L3, or L4.

### 3.2. Goal → Observation Point Matrix

| Goal | Minimum boundary | Essential assertion | Not yet proven |
| --- | --- | --- | --- |
| API creates resource per contract | HTTP | `201`, `Location`, valid body | DB commit if app returns success wrongly |
| POST and GET are consistent | HTTP write/read | GET via Location returns expected state | Outbox/Kafka |
| Business + outbox atomic | PostgreSQL | Both rows commit together or roll back together | Kafka received it |
| Producer emits correct event | Kafka | Record E key/header/payload correct | Consumer applied it |
| Consumer idempotent | Consumer + DB | One inbox marker, one business effect | Upstream REST |
| External API receives right request | WireMock/sandbox | Method, path, body, headers, attempt count | Production provider committed |
| Transaction failure leaves no side effect | PostgreSQL | No business/outbox rows after rollback | Other async workers if not stopped |
| Retry does not double-enroll | API + authoritative state | Two attempts with same K, one logical effect | Other out-of-scope providers |
| Job completes | Run status + business state | Terminal state matches transaction | Downstream async finished |
| Eventual read model converges | Kafka/consumer/read API | Poll to target state within deadline | Overall tail-latency SLO |

## 4. Turning Requirements into an Independent **Test Oracle**

### 4.1. What Is a Test Oracle?

An **oracle** is a rule that determines which result is correct, based on the specification/business invariants and fixtures; it should not be computed from potentially buggy values produced by the system under test.

For example, a course has `unitPriceMinor=1500`, quantity=2:

```text
Given price = 1.500 minor units
And quantity = 2
Expected total = 3.000 minor units
```

Weak oracle:

```java
// Both response and DB could share the same multiplication bug.
assertThat(response.totalMinor())
    .isEqualTo(savedOrder.totalMinor());
```

Stronger oracle:

```java
assertThat(response.totalMinor()).isEqualTo(3000);
assertThat(savedOrder.totalMinor()).isEqualTo(3000);
```

The expected value comes from an independent fixture/business rule, rather than merely comparing two outputs that could contain the same defect.

### 4.2. Five Criteria of a Useful Assertion

| Criterion | Question | Example |
| --- | --- | --- |
| **Business-meaningful** | If this is wrong, does the contract break? | One enrollment per requestId |
| **Observed from the right boundary** | Do clients/consumers/storage owners see it? | GET resource, Kafka record |
| **Discriminating** | Can it pass when the code is wrong? | `notNull` alone is too weak |
| **Stable** | Will a valid refactor break the test? | Assert JSON fields, not private DTO toString |
| **Temporally sound** | Has the state committed/converged yet? | Post-commit query, bounded polling |

### 4.3. Overly Tight Assertions Cause Brittle Tests

By default, do not compare:

- The entire raw JSON string when key order/whitespace is not part of the contract.
- `createdAt` equal to the exact `Instant.now()` of the test thread in an environment with clock skew.
- A random UUID against a fixed UUID if the contract only requires uniqueness/validity.
- DB row order when SQL has no `ORDER BY`.
- Java exception messages character-by-character if clients only see a safe error code.
- The number of private methods called inside a service when the implementation may be refactored.
- Headers not guaranteed by the public contract, such as a server-generated debug header.

### 4.4. Overly Loose Assertions Cause False-Greens

For example:

```java
assertThat(response.getStatusCode().is2xxSuccessful())
    .isTrue();
assertThat(response.getBody()).isNotNull();
```

This does not distinguish `200/201/202`, and does not check `Location`, resource ID, business status, or authoritative row count. If the contract is "create resource synchronously", assert `201` + valid location + correct data and authoritative row.

## 5. Choosing HTTP Observables: Status, Headers, Media Type, Body

### 5.1. Illustrative Enrollment API Contract

Request:

```http
POST /enrollments HTTP/1.1
Content-Type: application/json
Idempotency-Key: 2a6c2a5a-3248-4cf9-8e6a-71d1d1957bbd
X-Correlation-Id: it-enroll-42

{
  "courseId": "b5d53ab4-86f9-4ac7-925a-6dc94252d61b",
  "learnerSub": "learner-it-42"
}
```

Response on synchronous creation:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /enrollments/c4074cf3-afad-4855-8aab-887f2e25dbdb

{
  "enrollmentId": "c4074cf3-afad-4855-8aab-887f2e25dbdb",
  "courseId": "b5d53ab4-86f9-4ac7-925a-6dc94252d61b",
  "status": "ACTIVE"
}
```

In this example, the contract specifies `201`, JSON media type, `Location` pointing to the new resource, and a body containing ID/course/status. This is an **illustrative contract**, not a mandate that every API must return the exact same body or Location.

### 5.2. What to Assert

- **Exact status when required by contract:** `201 Created`, not just 2xx.
- **Content-Type:** media type compatible with `application/json`, mindful of charset/parameters added by frameworks.
- **Location:** present, path points to the right resource, does not contain a different ID from the body.
- **Body:** parse JSON; compare semantic fields `courseId`, `status`; verify valid UUID, do not hardcode random IDs.
- **Correlation/idempotency:** if the contract specifies response headers, verify per spec; do not invent a requirement for the server to echo headers if the API has not promised it.
- **Read-after-write:** GET via Location returns valid state when synchronous consistency is published.
- **Negative cases:** invalid input → 400, unauthorized → 401/403, missing → 404, duplicate/conflict → 409 per policy.

### 5.3. 200, 201, 202, and 204 Differ

| HTTP response | Common meaning | What tests should check |
| --- | --- | --- |
| `200 OK` | Success, with representation or result | Body per contract |
| `201 Created` | New resource created | Resource ID, Location if published |
| `202 Accepted` | Request accepted, processing may not be finished | Status URL/job ID and eventual status |
| `204 No Content` | Success with no response body | Empty body; do not require JSON |
| `400 Bad Request` | Invalid input per contract | No side effect created |
| `401/403` | Unauthenticated / insufficient permissions | Auth cannot be bypassed to create resource |
| `404 Not Found` | Resource does not exist or cannot be disclosed per contract | No leakage of other users' data |
| `409 Conflict` | State conflict/idempotency mismatch | No duplicate effect created |
| `429 Too Many Requests` | Rate limiting | Retry-After if supported |
| `5xx` | Server/dependency error | Do not automatically assume DB rolled back |

A `202` status with `jobId` is not evidence that the job SUCCEEDED. Conversely, `201` is not enough to prove the Kafka consumer updated the downstream projection if the workflow is asynchronous.

## 6. Choosing Committed-State Evidence in PostgreSQL

### 6.1. When API Is the Contract, DB Is Supporting Evidence

If a test targets an API contract, a GET via `Location` is a natural client-perspective observation. But if the goal is **persistence integration** (transactions, migrations, outbox), the test is justified in querying PostgreSQL directly with `JdbcTemplate` — in that case, the test intentionally verifies the storage boundary.

Do not call internal DB column names a "public HTTP contract". State clearly:

> API assertions protect public behavior; DB assertions protect the system's transaction/durability integration that the test is authorized to observe.

### 6.2. Why Read **After Commit**?

An ORM persistence context may hold a new entity even though SQL has not flushed; JDBC in the same transaction can read uncommitted rows, and a Java method can return while the transaction proxy has not finished committing.

A test aiming to prove durability needs to:

- Call the service **through the Spring proxy**/real HTTP endpoint.
- Wait for the request or business transaction to finish.
- Query from an **independent transaction/connection** or from the GET API according to the consistency contract.
- Avoid using `@Transactional` on the JUnit method where it leaves fixtures uncommitted or masks rollbacks on the server thread.
- If using explicit `flush/clear`, use it when distinguishing ORM first-level cache from DB, noting that flush **does not equal commit**.

### 6.3. States to Distinguish

```text
Java object exists
  != JPA entity managed
  != SQL statement executed
  != transaction committed
  != downstream received event
  != consumer state committed
```

Similarly, a committed SQL row queried through a read replica with replication lag might not yet be visible. Choose the right **authoritative source** and consistency model; do not label eventual visibility a bug when it is part of the contract.

### 6.4. Query by Test-Owned ID, Do Not Count the Whole Table

Flaky-prone:

```sql
SELECT COUNT(*) FROM enrollments;
```

If other tests are running, the count changes. Better:

```sql
SELECT COUNT(*) FROM enrollments
WHERE request_id = ?;

SELECT id, course_id, learner_sub, status
FROM enrollments
WHERE request_id = ?;
```

`requestId` is synthetic and unique per test. If the application is multi-tenant, filter by `tenant_id` as well when that is a business boundary. Do not infer anything about your request from a **whole-table** row count.

## 7. Designing a Runnable Persistence Contract Example in an Integration Test

This section illustrates Java 17+, Spring Boot 3.1+, Spring MVC, Spring JDBC, PostgreSQL Testcontainers, and real migrations. It assumes the application has `@SpringBootApplication`, a Spring-managed transaction manager, and the required dependencies. Do not use migration SQL inside a JUnit method to replace production migrations.

### 7.1. Migration: Business State and Outbox

```sql
CREATE TABLE enrollments (
    id           UUID PRIMARY KEY,
    request_id   UUID NOT NULL UNIQUE,
    course_id    UUID NOT NULL,
    learner_sub  VARCHAR(160) NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('ACTIVE','CANCELLED')),
    created_at   TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX ix_enrollments_course
    ON enrollments(course_id);

CREATE TABLE outbox_events (
    event_id     UUID PRIMARY KEY,
    enrollment_id UUID NOT NULL REFERENCES enrollments(id),
    event_type   VARCHAR(120) NOT NULL,
    payload      JSONB NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);

CREATE INDEX ix_outbox_pending
    ON outbox_events(created_at)
    WHERE published_at IS NULL;
```

Contract of the example: when creating an enrollment, the business row and the `EnrollmentCreated` outbox row must commit **in the same transaction**. The Kafka relay may run afterward; an unpublished outbox row is not automatically a failure of the enrollment creation transaction.

### 7.2. DTO and Service with Real Transactions

```java
import java.net.URI;
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CreateEnrollmentRequest(UUID courseId, String learnerSub) {}

record EnrollmentResponse(
    UUID enrollmentId, UUID courseId, String status) {}

@Service
class EnrollmentCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    EnrollmentCommandService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional(
        rollbackFor = JsonProcessingException.class)
    public EnrollmentResponse create(
            UUID requestId, CreateEnrollmentRequest command)
            throws JsonProcessingException {

        UUID enrollmentId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update("""
            INSERT INTO enrollments(
                id, request_id, course_id, learner_sub, status)
            VALUES (?, ?, ?, ?, 'ACTIVE')
            """,
            enrollmentId,
            requestId,
            command.courseId(),
            command.learnerSub());

        String json = mapper.writeValueAsString(
            Map.of(
                "eventId", eventId.toString(),
                "enrollmentId", enrollmentId.toString(),
                "courseId", command.courseId().toString(),
                "eventType", "EnrollmentCreated"));

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, enrollment_id, event_type, payload)
            VALUES (?, ?, 'EnrollmentCreated', ?::jsonb)
            """, eventId, enrollmentId, json);

        return new EnrollmentResponse(
            enrollmentId, command.courseId(), "ACTIVE");
    }
}
```

`@Transactional(rollbackFor = JsonProcessingException.class)` ensures a checked exception during JSON serialization also rolls back; unchecked database exceptions roll back by default under standard transaction policy. If the annotation is omitted, the business row could commit before the outbox insert fails; tests at the DB boundary must catch this.

**Limitation:** The demo does not yet implement idempotent replay by `requestId`; the unique constraint prevents duplicate rows but **does not automatically return the previous result** for a retry with the same key. When testing retries, an idempotency command/result table and corresponding conflict policy must be added.

### 7.3. Query Service and GET API

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
class EnrollmentQueryService {
    private final JdbcTemplate jdbc;

    EnrollmentQueryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    EnrollmentResponse find(UUID id) {
        EnrollmentResponse result = jdbc.query("""
            SELECT id, course_id, status
            FROM enrollments
            WHERE id = ?
            """,
            rs -> rs.next()
                ? new EnrollmentResponse(
                    rs.getObject("id", UUID.class),
                    rs.getObject("course_id", UUID.class),
                    rs.getString("status"))
                : null,
            id);

        if (result == null) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Enrollment not found");
        }
        return result;
    }
}
```

A GET returns state via a different read path from the creation command; tests can use it as a **public API** observation. The simple example reads from the same primary PostgreSQL. If production GET uses a read replica/cache/eventual projection, the contract must state the consistency delay and tests use polling rather than demanding immediate readback.

### 7.4. Public REST Controller

```java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/enrollments")
class EnrollmentController {

    private final EnrollmentCommandService commands;
    private final EnrollmentQueryService queries;

    EnrollmentController(
            EnrollmentCommandService commands,
            EnrollmentQueryService queries) {
        this.commands = commands;
        this.queries = queries;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<EnrollmentResponse> create(
            @RequestHeader("Idempotency-Key")
                UUID requestId,
            @RequestBody CreateEnrollmentRequest input)
            throws Exception {

        EnrollmentResponse result =
            commands.create(requestId, input);

        URI location = URI.create(
            "/enrollments/" + result.enrollmentId());

        return ResponseEntity.created(location).body(result);
    }

    @GetMapping(
        path = "/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
    EnrollmentResponse read(@PathVariable UUID id) {
        return queries.find(id);
    }
}
```

The controller returns after `commands.create` called via the Spring proxy completes; by the illustrative design, the transaction commits before the response is constructed. If asynchronous processing is used, the contract must change to 202/job status instead of assuming a synchronous commit.

**Security:** The example omits Spring Security/Bean Validation to focus on assertions. In a real product, `learnerSub` should come from the authenticated principal/verified tenant ownership rather than trusting an arbitrary request body. Security tests must check that no data is created on 401/403.

## 8. JUnit: Verifying the HTTP Contract, GET, and Durable DB Outbox

### 8.1. Setting Up Testcontainers and Spring TestContext

Assuming Maven/Gradle already includes Spring Boot Web/JDBC, PostgreSQL driver, Flyway or Liquibase, Spring Boot Test, Testcontainers PostgreSQL, and JUnit Jupiter. Newer Flyway versions require a separate PostgreSQL adapter per the BOM.

```java
import java.net.URI;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CopyOnWriteArrayList;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.boot.test.web.client.TestRestTemplate;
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
@DirtiesContext(
    classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class EnrollmentPublicEvidenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    // Test owns these keys. Do not clean up the whole table.
    private final List<UUID> ownedRequestIds =
        new CopyOnWriteArrayList<>();

    @AfterEach
    void cleanupOwnedData() {
        for (UUID key : ownedRequestIds) {
            jdbc.update("""
                DELETE FROM outbox_events
                WHERE enrollment_id IN (
                    SELECT id FROM enrollments
                    WHERE request_id = ?
                )
                """, key);

            jdbc.update("""
                DELETE FROM enrollments
                WHERE request_id = ?
                """, key);
        }
    }

    @Test
    void postCreatesResourceAndPublicReadMatchesCommittedDb()
            throws Exception {

        UUID requestId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();
        ownedRequestIds.add(requestId);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("Idempotency-Key", requestId.toString());

        ResponseEntity<String> created = http.exchange(
            "/enrollments",
            HttpMethod.POST,
            new HttpEntity<>(
                Map.of(
                    "courseId", courseId.toString(),
                    "learnerSub", "learner-it"),
                headers),
            String.class);

        // HTTP boundary:
        assertThat(created.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);

        assertThat(created.getHeaders().getContentType())
            .isNotNull()
            .isCompatibleWith(MediaType.APPLICATION_JSON);

        URI location = created.getHeaders().getLocation();
        assertThat(location).isNotNull();

        JsonNode json = mapper.readTree(created.getBody());
        UUID enrollmentId = UUID.fromString(
            json.path("enrollmentId").asText());

        assertThat(json.path("courseId").asText())
            .isEqualTo(courseId.toString());
        assertThat(json.path("status").asText())
            .isEqualTo("ACTIVE");

        assertThat(location.getPath())
            .isEqualTo("/enrollments/" + enrollmentId);

        // HTTP readback boundary:
        ResponseEntity<String> read = http.getForEntity(
            location.toString(), String.class);

        assertThat(read.getStatusCode())
            .isEqualTo(HttpStatus.OK);

        JsonNode readJson = mapper.readTree(read.getBody());
        assertThat(readJson.path("enrollmentId").asText())
            .isEqualTo(enrollmentId.toString());
        assertThat(readJson.path("status").asText())
            .isEqualTo("ACTIVE");

        // Post-commit DB boundary:
        Map<String, Object> db = jdbc.queryForMap("""
            SELECT id, course_id, learner_sub, status
            FROM enrollments
            WHERE request_id = ?
            """, requestId);

        assertThat(db.get("id")).isEqualTo(enrollmentId);
        assertThat(db.get("course_id")).isEqualTo(courseId);
        assertThat(db.get("learner_sub"))
            .isEqualTo("learner-it");
        assertThat(db.get("status")).isEqualTo("ACTIVE");

        // Business row and durable outbox intent commit together.
        Integer outboxCount = jdbc.queryForObject("""
            SELECT COUNT(*) FROM outbox_events
            WHERE enrollment_id = ?
              AND event_type = 'EnrollmentCreated'
            """, Integer.class, enrollmentId);

        assertThat(outboxCount).isEqualTo(1);
    }

    @Test
    void missingIdempotencyHeaderIsRejectedBeforeWriting()
            throws Exception {

        UUID courseId = UUID.randomUUID();

        ResponseEntity<String> result = http.postForEntity(
            "/enrollments",
            Map.of(
                "courseId", courseId.toString(),
                "learnerSub", "learner-it"),
            String.class);

        // Spring MVC required @RequestHeader was not provided.
        assertThat(result.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);

        // Negative verification scope: no data created for
        // this synthetic user/course fixture.
        Integer count = jdbc.queryForObject("""
            SELECT COUNT(*) FROM enrollments
            WHERE course_id = ? AND learner_sub = ?
            """, Integer.class, courseId, "learner-it");

        assertThat(count).isZero();
    }
}
```

This is end-to-end illustrative code **within the scope of one application + PostgreSQL**. Make sure the migrations/beans from section 7 are included in the project. All fixtures use distinct UUID course/request IDs; the `missing header` test queries by random course ID so it does not collide with or delete other tests' data.

### 8.2. What the Test Proves

- A real HTTP server runs on a random port, and `TestRestTemplate` sends requests over the network stack.
- Status, Content-Type, Location, and semantic body fields conform to the contract.
- GET via Location observes the newly created resource.
- PostgreSQL is provided by Testcontainers, and real migrations/transactions create the row.
- DB state after POST completes matches the business oracle.
- One durable outbox record exists for the enrollment.
- A missing required header is rejected and creates no corresponding enrollment.

### 8.3. What the Test Does **Not** Prove Yet

- The Kafka broker received `EnrollmentCreated` (outbox is not yet Kafka delivery).
- The `LearningProgress` consumer updated its read model.
- The API enforces authentication/authorization (the demo has no security configured).
- Duplicate requestId replays the previous result (the demo only enforces uniqueness, without replay logic).
- Two concurrent requests competing for the last seat do not oversell.
- Production p95/p99 latency or throughput.
- An external provider received a request if there is a separate adapter.

Conclusions should accurately describe the boundaries observed rather than using a single `PASS` to extrapolate the entire workflow.

## 9. Strong Assertions Without Brittleness

### 9.1. Do Not Compare Raw JSON When Order/Format Is Not Part of the Contract

Brittle:

```java
assertThat(created.getBody()).isEqualTo(
    "{\"enrollmentId\":\"...\",\"courseId\":\"...\",\"status\":\"ACTIVE\"}");
```

Better:

```java
JsonNode body = mapper.readTree(created.getBody());

assertThat(body.path("status").asText())
    .isEqualTo("ACTIVE");
assertThat(body.path("courseId").asText())
    .isEqualTo(courseId.toString());
UUID enrollmentId =
    UUID.fromString(body.path("enrollmentId").asText());
```

If the contract fixes the order within an array, **still** verify ordering. If an array is an unordered set, compare the set of elements/IDs rather than relying on database row order without `ORDER BY`.

### 9.2. Generated IDs and Timestamps

- Random IDs: verify UUID syntax, uniqueness, and consistency across Location/body/GET/DB; do not assert an exact random value.
- Timestamps: verify RFC 3339/ISO-8601 parseability, timezone, and ordering `createdAt <= updatedAt` when domain-valid; allow clock skew across multiple nodes.
- Money: use `BigDecimal`/minor units and business rounding rules; do not compare decimals using `double` with arbitrary precision.
- Nullable fields: distinguish missing field, explicit null, and empty string when meaningful in the contract.
- Pagination: check `total/count/next` metadata and item IDs, plus ordering by the API's published sort key.
- Media type: `isCompatibleWith(application/json)` when charset parameters do not matter; `application/problem+json` for Problem Details if required by contract.

### 9.3. Errors Should Assert Stable Codes, Not Stack Trace Matches

For a validation/domain error:

```json
{
  "type": "https://example.test/problems/course-full",
  "title": "Conflict",
  "status": 409,
  "code": "COURSE_FULL",
  "detail": "Course has no seats"
}
```

When the application actually publishes that structure, tests should assert `status=409`, `code=COURSE_FULL`, and safe context. Do not assert stack traces, internal class names, or raw DB error messages. Do not invent an error code in a test when the API has no contract yet; this lesson uses an example that must be agreed upon with the owner.

## 10. Assertions for Errors: Negative Success Is Also Evidence

### 10.1. On HTTP 400, Should We Check That No Write Occurred?

It depends on scope:

- Pure HTTP validation tests may only need `400` and Problem Details.
- Integration tests targeting **"invalid requests create no side effects"** must query data by synthetic key and confirm no row/outbox exists after the request/transaction finishes.
- Security tests must verify 401/403 **and** that another user's resource is neither modified nor leaked.
- Failed transaction tests must confirm rollback, not just `assertThatThrownBy`.

Do not assume "400 response" automatically means no dependencies were called; a buggy implementation could write first and validate afterward.

### 10.2. Bounded Checks for Absence

A DB assertion after a synchronous transaction rollback:

```java
assertThat(countEnrollments(requestId)).isZero();
assertThat(countOutboxEvents(requestId)).isZero();
```

is reasonable evidence if workers have finished and all expected writes were inside that transaction.

However, "no Kafka record after 200ms" is not proof that a record **will never appear** while an async relay is still running. You must check the durable source (e.g., no outbox event), block/complete the worker lifecycle, or restrict the conclusion to a documented bounded observation window.

### 10.3. Retries and Idempotency

For a client timeout after POST, **do not assume the DB has not committed**. Tests should:

1. Use a stable `requestId` across attempts.
2. Inject the fault at the right boundary (e.g., response lost after DB commit).
3. Retry with the **same key** or query status per contract.
4. Assert only one logical row/event and consistent response/result.
5. If external providers outside the DB participate, inspect provider state/ledger rather than only the internal DB.
6. Distinguish guaranteed-rollback errors from `UNKNOWN` outcomes requiring reconciliation.

A unique constraint can prevent duplicate rows, but is not enough for the API to replay the result; tests that want to prove an idempotent client experience must assert both HTTP behavior and committed effects.

## 11. Assertion Selection Table by Failure Window

| Failure window | Right observation | Strong assertion | Misleading assertion |
| --- | --- | --- | --- |
| Bad JSON input, before service | HTTP boundary | 400 + problem schema, DB unchanged if required by scope | Only throwing exception in mocked controller |
| DB exception before COMMIT | DB transaction | Business+outbox rolled back via independent query | `service` throwing an exception is enough |
| DB COMMIT succeeded, response lost | DB + idempotency | Re-query by requestId; no duplicate | Timeout means not committed |
| DB business committed, Kafka not sent yet | Outbox | Durable pending event | Consumer not seeing it means job FAILED |
| Broker acked, relay hasn't marked yet | Kafka + outbox | Event may repeat with same eventId, consumer dedups | Producer method called once |
| Consumer committed DB, offset not acked yet | Consumer DB + Kafka | One inbox row, one effect after redelivery | Offset commit is the business transaction |
| External provider 503 before effect | WireMock/stateful fake | Attempts/key, provider state per contract | HTTP 503 guarantees no reservation |
| Provider applied effect, response timeout | Provider ledger | Lookup by same key, UNKNOWN/reconcile | Retry with a new key |
| Concurrency competing for last seat | HTTP + DB | {201,409}, remaining=0, one reservation | Both statuses 2xx so succeeded |
| Long-running async job | Status API/run table | RUNNING→terminal within deadline, durable effect | Log `started` means finished |

## 12. Choosing Kafka Events as Public Outcomes When Messaging Is in Scope

### 12.1. The Kafka Public Boundary Is the Consumer's Record/Contract

If a producer promises to emit an `EnrollmentCreated` event to topic `enrollment.events.v1`, consumers observe these elements:

- **Topic:** name/version per contract, not just an internal constant in the producer.
- **Key:** `enrollmentId`/`courseId` per partitioning and ordering policy.
- **Value:** schema, event type, `eventId`, business IDs, and semantic fields.
- **Headers:** content type, schema ID/version, correlation/trace context when specified by contract.
- **Delivery condition:** after business commit and outbox relay, within a bounded eventual window.
- **Duplication/ordering:** Kafka at-least-once and retries can deliver duplicates; do not assert "exactly one physical record" if the contract only promises logical idempotency.
- **Security:** do not emit access tokens, passwords, or PII outside the allowed data classification.

Do not treat calling `kafkaTemplate.send` on a mock as proof that the broker received bytes. For producer integration scope, **a test consumer reading real records from Kafka Testcontainers** is the oracle at the public messaging boundary.

### 12.2. Distinguishing Outbox Row, Kafka Ack, and Consumer Effect

```mermaid
flowchart LR
    T["HTTP POST"] --> DB["PostgreSQL TX:<br/>enrollment + outbox"]
    DB -->|commit| O["outbox pending E"]
    O --> R["relay publish E"]
    R --> K["Kafka record E"]
    K --> C["consumer handle E"]
    C --> P["projection DB committed"]
    O -.-> A["evidence: SQL row"]
    K -.-> B["evidence: test Kafka consumer"]
    P -.-> D["evidence: query/API"]
```

Reading an outbox row only proves durable **intent to send** the event. Reading a Kafka record proves the broker has the record. Reading the consumer projection/inbox after commit proves downstream **applied the business logic**. Choose the evidence level matching your stated objective.

### 12.3. Reading Real Kafka Records in an Integration Test

The following illustrative snippet sits inside a test with a managed Kafka container, a real producer/relay, and a dedicated test topic already created. Before running, provide `bootstrapServers`, `topic`, `requestId`, `triggerEnrollment`, and `ObjectMapper mapper`:

```java
Properties props = new Properties();
props.put(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    bootstrapServers);
props.put(
    ConsumerConfig.GROUP_ID_CONFIG,
    "enroll-evidence-it-" + UUID.randomUUID());
props.put(
    ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(
    ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class);
props.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class);

try (KafkaConsumer<String, String> consumer =
        new KafkaConsumer<>(props)) {

    consumer.subscribe(List.of(topic));

    // Trigger real application / outbox relay.
    UUID enrollmentId = triggerEnrollment(requestId);

    long deadline =
        System.nanoTime() + Duration.ofSeconds(15).toNanos();

    JsonNode matchingEvent = null;

    while (System.nanoTime() < deadline
            && matchingEvent == null) {
        var records = consumer.poll(Duration.ofMillis(200));

        for (ConsumerRecord<String, String> record : records) {
            JsonNode event = mapper.readTree(record.value());
            if (enrollmentId.toString().equals(
                    event.path("enrollmentId").asText())) {

                assertThat(record.key())
                    .isEqualTo(enrollmentId.toString());
                assertThat(event.path("eventType").asText())
                    .isEqualTo("EnrollmentCreated");
                assertThat(event.path("eventId").asText())
                    .isNotBlank();

                matchingEvent = event;
                break;
            }
        }
    }

    assertThat(matchingEvent)
        .as("Kafka event for enrollment %s", enrollmentId)
        .isNotNull();
}
```

This is a **test code fragment**, not a standalone class; it requires Kafka Consumer API imports, `Duration`, `JsonNode`, JUnit/AssertJ, and an appropriate trigger helper. If `mapper.readTree` throws a checked exception, the test method declares `throws Exception`. In a real environment, create namespaced topics/consumer groups; `auto.offset.reset=earliest` on a shared topic can read many old events, so filter by stable IDs and preferably isolate the topic. Use partition assignment readiness callbacks when testing missed-event edge cases.

### 12.4. Consumer Event Processing Evidence

If the consumer writes:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL
                 DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

then consumer integration tests should assert **both the processed marker and the business effect** in the DB/projection. A marker alone does not guarantee the business outcome is right if transaction boundaries or projection writes are wrong.

With redelivery, the contract is usually **one logical business effect**, not "only one physical Kafka record". If the relay publishes E twice after ack ambiguity, the consumer inbox unique key must keep the business outcome unchanged on replay.

### 12.5. Do Not Test Message Payloads by Copying the Producer DTO Verbatim

If the producer DTO has a field mapping bug (e.g., `courseId` mistakenly assigned `enrollmentId`) and the test uses the same DTO/mapper to build the expected value, the test can pass falsely. Build the oracle from the **original fixture/request**: expected `courseId`, `eventType`, `requestId`, and event schema contract, not just comparing two serializations of the same object.

## 13. Outbound HTTP: Evidence Observed by the Dependency

### 13.1. Why Use WireMock?

When an application calls an external provider, integration tests typically must not hit the production provider. WireMock can serve as a **controlled HTTP dependency boundary**:

```text
Real Spring service/RestClient
    -> real HTTP request
    -> WireMock dynamic port
       -> stub response
       -> request journal
```

Tests can assert:

- Correct method, path, query parameters, and semantic body fields.
- Correct `Content-Type`, idempotency key, **test** auth token, and correlation headers per contract.
- Actual number of HTTP attempts received by the fake provider.
- Retries preserve the logical business key.
- No request sent when validation/authorization blocks earlier.
- A 503/timeout response is classified and handled properly.

Unlike `Mockito.verify(client).call()`: WireMock observes **after HTTP client serialization**, over a socket to the fake server. It still **does not prove the real provider** committed the business operation, unless a fake/sandbox models that state and the contract is verified.

### 13.2. HTTP Provider Contract Assertion Pattern

Suppose a method sends a seat-hold request to `POST /v1/holds`:

```java
provider.stubFor(post(urlEqualTo("/v1/holds"))
    .willReturn(
        aResponse().withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {"holdId":"HOLD-IT-1","state":"HELD"}
            """)));

UUID key = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();

// Call real service/client pointed at provider.baseUrl().
HoldResponse result = inventoryService.hold(
    key, correlationId,
    new HoldRequest(courseId.toString(), 1));

assertThat(result.holdId()).isEqualTo("HOLD-IT-1");

provider.verify(1, postRequestedFor(
        urlEqualTo("/v1/holds"))
    .withHeader(
        "Idempotency-Key",
        equalTo(key.toString()))
    .withHeader(
        "X-Correlation-Id",
        equalTo(correlationId))
    .withRequestBody(
        matchingJsonPath("$.courseId",
            equalTo(courseId.toString())))
    .withRequestBody(
        matchingJsonPath("$.quantity",
            equalTo("1"))));
```

This is an illustrative method body, assuming `WireMockServer provider` has started on a dynamic port, the Spring client URL is injected via `@DynamicPropertySource`, appropriate DTO/client classes exist, and WireMock/AssertJ static imports are present. Call `provider.resetAll()` between tests so stubs/scenarios/request journals do not leak across cases.

### 13.3. When Is Invocation Count a Contract?

Counting request attempts in WireMock is useful when the goal is **retry/idempotency/bounded calls**. However, do not insist on "exactly one outbound call" for an API that only publishes eventual reservation if internal retries are an implementation detail and cause no extra effect. Separate:

- **Transport attempts:** WireMock journal counts POSTs.
- **Logical effect:** fake ledger/provider sandbox confirms one hold for the key.
- **Business outcome:** enrollment/seat state is correct.

If retrying an initial 503 and succeeding on the second attempt is the policy under test, assert **2 HTTP attempts**. If the goal is only one logical hold, assert the business effect and idempotency; attempts may change across valid refactors.

### 13.4. Provider Commits, Then Response Is Lost

A WireMock stub with `withFixedDelay` shows the request reached the fake server, but does not by itself prove the **remote business effect committed**. To test timeout-after-commit, use a fake provider with a ledger:

```text
POST K
  -> fake ledger: INSERT hold(K) and COMMIT
  -> fake delays/drops HTTP response
  -> application sees read timeout (UNKNOWN)
  -> GET hold by K returns existing reservation
```

The test oracle must check:

1. The ledger stores exactly one hold.
2. The application does not generate a new idempotency key when retrying the same intent.
3. Reconciliation finds the existing hold.
4. Internal status/API response does not falsely claim "failed, no side effect".
5. Do not lump the remote ledger assertion together with a local PostgreSQL rollback as if they were the same transaction.

## 14. When Events Are Asynchronous: Choose Final Observation, Not Fixed Sleep Waits

### 14.1. Eventual Consistency Does Not Mean Immediate Assertion

An API may return `202 Accepted` and `Location: /jobs/{runId}`, after which a worker processes PostgreSQL/Kafka and writes a terminal status.

```text
POST /reports -> 202 + jobId
   -> QUEUED
   -> RUNNING
   -> SUCCEEDED / FAILED / UNKNOWN
   -> GET /reports/{id} -> ready when contract says ready
```

Tests should check status **from the published status API** or durable run state when that is in scope. Do not assert after just `Thread.sleep(1000)` hoping the job is fast enough in CI.

### 14.2. Awaitility by Business Key

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject("""
            SELECT COUNT(*)
            FROM learning_progress
            WHERE enrollment_id = ?
              AND state = 'INITIALIZED'
            """, Integer.class, enrollmentId);

        assertThat(count).isEqualTo(1);
    });
```

This snippet assumes a `learning_progress` table/projection in test scope, the Awaitility dependency, and `JdbcTemplate`. It **waits for the business effect**, not just an empty queue. If the consumer owns a separate database and the test may only use APIs, replace the query with a public GET endpoint or an appropriate connector/probe.

### 14.3. A GET Status Endpoint Can Be Better Than Querying Internal Tables

If the API publishes `GET /jobs/{id}`, a client end-to-end flow test should poll the endpoint:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        ResponseEntity<JobStatusResponse> r =
            http.getForEntity(
                "/jobs/" + runId,
                JobStatusResponse.class);

        assertThat(r.getStatusCode())
            .isEqualTo(HttpStatus.OK);
        assertThat(r.getBody().status())
            .isEqualTo("SUCCEEDED");
    });
```

`JobStatusResponse` is a DTO per the API contract. If `FAILED` is terminal, polling only for `SUCCEEDED` can make the test time out and obscure the cause. You can write a predicate that accepts terminal states and then asserts the status to fail faster and more clearly—e.g., reading a safe `errorCode` and last observed state without logging raw stack traces.

### 14.4. Do Not Confuse Test Deadlines with SLOs

`await.atMost(20s)` means **the test will not wait forever**. One pass at second 19 does not prove p95/p99 is under 20 seconds. Measuring latency distributions requires dedicated performance/load tests with sufficient samples, workload, environment, and consumer lag metrics.

### 14.5. Negative Assertions in Async Systems

Suppose you want to prove "an invalid request emits no Kafka event".

If invalid commands are blocked before the transactional outbox, you can assert **no outbox row** for `requestId` right after the transaction finishes. That is strong evidence at the event emission source in a known design.

If you only poll Kafka for 200ms and see no event, you have only proven **none was observed within 200ms**, not that one will never exist. If the relay still runs asynchronously or the topic is shared, stronger proof requires:

- Defining the producer/relay policy.
- Controlling or awaiting the lifecycle of the event-producing work.
- Reading the durable source of truth/outbox by ID.
- Using a bounded observation window with stated conclusion limits.
- Not assuming "absence in the short window = impossible forever".

## 15. Causal Chains: Correlating One Request to One Outcome

### 15.1. ID Types Are Not Interchangeable

| ID | Purpose | Not a substitute for |
| --- | --- | --- |
| `requestId` | Track one logical command from client | Kafka offset |
| `Idempotency-Key` | Identify same business intent across retries | Authentication token |
| `enrollmentId` | Business resource ID | HTTP attempt ID |
| `eventId` | Logical integration event across outbox/Kafka | Partition/offset |
| `runId` | One job execution | Business aggregate ID |
| `correlationId` | Link logs/traces across services | Idempotency guarantee |
| `traceId` | Distributed trace | Transaction commit evidence |
| Kafka topic/partition/offset | Physical record position in log | Business event identity |

Example:

```text
requestId=K
  -> enrollmentId=E
  -> outbox eventId=V
  -> Kafka record key=E
  -> consumer processed_events(eventId=V)
  -> projection enrollmentId=E
```

Tests select IDs from the fixture or response and carry them across observations. Do not let two parallel tests share `K`/`V`. Do not infer from "there is an event of the same type" that your request created it.

### 15.2. Correlation Alone Cannot Replace a Business Oracle

A trace with complete POST/DB/Kafka spans whose payload has the wrong `courseId` is still a defect. Traces aid traceability, not semantic assertions. Conversely, correct DB state without correlation propagation can be an observability bug if propagation is a published requirement.

### 15.3. Proving Invariants Under Competing Requests

Suppose a course has one seat left, and two requests with different `Idempotency-Key`s run concurrently. Oracle:

```text
HTTP results unordered:
    {201 Created, 409 Conflict}

PostgreSQL after commit:
    remaining = 0
    count(enrollments for course) = 1

Outbox:
    count(EnrollmentCreated for winning ID) = 1
    count(EnrollmentCreated for loser ID) = 0

Downstream (if in scope):
    one logical progress initialization
```

Gates/latches help generate concurrency at a controlled boundary, but are not proof that two SQL instructions executed in the same nanosecond. For post-commit invariants, the assertion set above is the key evidence.

## 16. Testing Oracle Strength with Hypothetical Defects

Before writing a test, ask: **If the code has specific defect X, will the assertion fail?**

| Hypothetical defect | Weak assertion that may stay green | Strong assertion that must fail |
| --- | --- | --- |
| Controller returns 201 before DB commit, then rolls back | Status = 201 | GET/DB row exists after request |
| Service forgets to write outbox | Enrollment row exists | Outbox row count=1 for enrollmentId |
| JSON body assigns wrong courseId | Body not null | courseId == input fixture |
| Location header points to different resource | Status 201 | Location path ID == body/GET/DB ID |
| Retry POST uses a new key | Response succeeds | WireMock attempts keep same key + logical effect count=1 |
| Consumer applies event twice | At least one projection row exists | Business amount/count right, inbox unique |
| Test reads row from uncommitted entity cache | Entity status ACTIVE | Authoritative query after commit |
| Job returns 202 but never runs | HTTP accepted | Poll job status/business effect |
| Validation writes data then returns 400 | Status 400 | No row/outbox for requestId |
| Kafka record has wrong schema | A record received | Parse/schema/version/semantic assertions |
| Kafka has record from another test | topic nonempty | eventId/enrollmentId match fixture |
| API returns array in wrong order | Elements all present | Assert ordering if contract promises sort |
| HTTP timeout after provider reserved | Exception is timeout | Reconcile provider ledger, no double effect |
| Cross-tenant GET leaks data | GET returns 200 | 403/404 per ownership policy |
| System returns wrong currency | Total amount matches | Currency code and minor units match |
| Unique constraint dropped | Single request succeeds | Concurrent duplicate cases, row counts |

**Useful practice:** pick 2–3 hypothetical defects from the table, make a small implementation change on a scratch branch or via a fault seam, and observe whether the test fails with a clear message. This is *mutation testing* thinking at the test-design level; you do not need to modify production code to build a lesson suite.

### 16.1. Cover Enough Without Asserting Every Detail

If a test needs more than 30 assertions to compare every field/column, consider splitting by goal:

- `EnrollmentHttpContractIT`: stable HTTP observables.
- `EnrollmentPersistenceIT`: transactions and migrations.
- `OutboxAtomicityIT`: business/outbox same commit and rollback.
- `EnrollmentEventProducerIT`: Kafka payload/key/header.
- `ProgressConsumerIT`: inbox/projection.
- `EnrollmentEndToEndIT`: one cross-boundary flow if genuinely needed.

Splitting helps failures pinpoint **which boundary broke**. Each test does not have to contain only one assert; multiple asserts protecting **one invariant** are reasonable.

## 17. Evidence Anti-Patterns in Integration Tests

### 17.1. Checking Only Mock Interactions

```java
verify(repository, times(1)).save(any());
verify(eventPublisher).publish(any());
```

This only proves calls on mocks/spies; there is no guarantee of SQL commit, Kafka ack, or public result. Useful for unit-level orchestration, not as a conclusion for persistence/messaging integration.

### 17.2. Relying on Private Implementation Structure

```java
assertThat(ReflectionTestUtils.getField(
    service, "retryCount")).isEqualTo(2);
```

If the API contract is "retry transient 503 up to 2 attempts", observe the **actual HTTP attempts to the provider** using WireMock. Renaming or refactoring a private field does not change the contract.

### 17.3. Comparing the Response to the Same Value the Code Just Created

```java
assertThat(savedEntity.getStatus())
    .isEqualTo(response.status());
```

If both are wrong, the test passes. Replace with an independent expected business status and authoritative test fixture.

### 17.4. Failing to Check Post-Commit State

```java
service.create(command);
assertThat(entityManager.contains(entity)).isTrue();
```

`EntityManager.contains` shows the entity is managed, not that the transaction committed. With JPA, use flush/clear when testing SQL hydration, and **read from an independent transaction after commit** when verifying durability.

### 17.5. Using Sleep to Guess Asynchronous Results

```java
Thread.sleep(1000);
assertThat(projectionRepository.findById(id)).isPresent();
```

CI speeds vary; one second can be both too short and wasteful. Use Awaitility, a finite deadline, and queries by correlation/business ID. If a failure/terminal state appears, fail fast instead of polling forever.

### 17.6. Counting System-Wide Rows Instead of Test-Owned Data

```sql
SELECT COUNT(*) FROM outbox_events;
```

On shared Kafka/DB instances, counts are affected by other tests. Filter by eventId, aggregateId/requestId, tenant namespace, and dedicated test topics/groups.

### 17.7. Negative Assertions Beyond the Evidence

You cannot conclude "an event will never be emitted" from `consumer.poll(100ms)` seeing no record. You need durable source assertions, worker lifecycle control, or an explicitly stated time-window limit.

### 17.8. Depending on Log Details or Stack Traces

An `INFO Enrollment created` log line may be written before commit; logging pipelines may buffer, sample, or drop lines. Logs help diagnose issues but do not replace row/response/broker evidence. Public error responses should not include SQL constraint names, tokens, or raw stack traces.

### 17.9. Catching Any Exception and Treating It as Correct

```java
assertThatThrownBy(() -> callApi())
    .isInstanceOf(Exception.class);
```

This test can pass due to missing Docker, connection refused, a harness NullPointerException, or an unrelated dependency error — not the target failure window. Assert **exception category/status + state side effects + that the intended fault was actually reached**.

### 17.10. Assertion Count Is Not Assertion Strength

A test with many `notNull` checks is weaker than a test with fewer asserts that verify commit, semantic fields, and idempotency. Judge assertions by their ability to **distinguish right from wrong outcomes**, not by count.

## 18. Tests Must Observe at the Right Moment: Synchrony, Isolation, Retries

### 18.1. Observation Timing Table

| Operation | When to read | What can be claimed |
| --- | --- | --- |
| Sync POST with transaction commit before response | After receiving response | Read-after-write per contract, DB committed if query is authoritative |
| POST 202 enqueue | Immediately after response | Request accepted, does not prove job done |
| DB insert in uncommitted transaction | Same connection | Tentative write visible, not durability |
| DB query via another connection before commit | Before commit | Row may not be visible; not a bug |
| Outbox row after business commit | After transaction | Durable intent to emit event |
| Kafka record after broker ack | When test consumer reads | Broker delivery within scope |
| Consumer DB projection | After consumer commit | Downstream business effect |
| GET via replica/cache | Per consistency contract | May need to wait for convergence |
| Timeout after remote POST | Immediately on timeout | Remote outcome may be UNKNOWN |
| Kafka offset commit | After listener processes | Offset progress, not automatically business correctness |

### 18.2. Isolation Level Is Part of the Conclusion

In PostgreSQL `READ COMMITTED`, each SQL statement generally sees a snapshot of data committed when the statement begins, with specific rules for locking/updates. If a JUnit test holds a transaction open from the start and queries in a different isolation snapshot (e.g., repeatable read), it may not see new rows even after the server committed. Choose the right isolation/connection instead of blaming the application.

### 18.3. A Timeout Test Is Not a Failed-Transaction Test

An HTTP read timeout can occur **after provider commit**. Tests must verify the remote ledger/status with a stable key, and the application should classify `UNKNOWN`/reconcile when the outcome is ambiguous. Do not assert "timeout ⇒ zero remote effects" unless the fault is guaranteed to occur before the provider receives the request.

### 18.4. Liveness Is Not Completion

A `RUNNING` job with a fresh heartbeat does not prove the business transaction committed. A Kafka consumer assigned to a partition does not prove an event was applied. An open HTTP long-poll does not prove the workflow completed. When completion is required, observe the terminal state and durable effect at the right source.

## 19. Re-Explainable CI Evidence

### 19.1. A Good Report Records the Contract and Source of Truth

Example:

```text
test=EnrollmentPublicEvidenceIT.postCreatesResource
testRunId=it-<synthetic UUID>
scope=HTTP + PostgreSQL committed business/outbox
requestId=<synthetic UUID>
courseId=<synthetic UUID>
expectedHttp=201
observedHttp=201
locationPathMatchesBody=true
readAfterWriteStatus=ACTIVE
dbBusinessRows=1
dbOutboxRows=1
kafkaBrokerEvidence=NOT_IN_SCOPE
consumerProjectionEvidence=NOT_IN_SCOPE
result=PASS
```

If the test fails, attach information helpful for root-cause analysis:

- **Redacted** request metadata, method/path, without dumping access tokens.
- Expected vs. actual status, business fields, and error code.
- Synthetic `requestId`/`eventId`, correlation ID for trace lookup.
- DB SQLSTATE/error category, without logging credentials/PII.
- Container readiness/migration info on environment failures.
- WireMock request count and unmatched requests when testing HTTP clients.
- Kafka topic/group/offset/event ID when testing messaging.
- Last observed async state and elapsed time on Awaitility timeout.
- Cleanup/teardown errors if any.

### 19.2. Do Not Turn Evidence into Sensitive Data

- Do not store full raw JWTs, Authorization headers, cookies, or refresh tokens.
- Do not print real learner emails/phones/PII; use synthetic fixture IDs.
- Do not put UUID requestId/userId into **metric tags** causing high-cardinality; use low-cardinality `operation`, `outcome`, `errorCategory`.
- Logs/traces may contain correlation IDs per retention/access policy.
- Redact bodies/provider payloads if they contain financial/medical/private information.
- Retain only artifacts necessary for diagnostics; do not copy real database dumps.

### 19.3. When a Test Fails, Evidence Should Show Which Boundary Failed

Example:

```text
FAIL: HTTP status 201, Location valid
FAIL: GET /enrollments/{id} returns 404
DB: enrollment row exists
Diagnosis candidates:
    - GET reads stale replica/cache (consistency contract?)
    - GET route/query mapping wrong
    - missing tenant scoping
Do not conclude:
    - POST transaction rolled back
```

Or:

```text
FAIL: POST 201, DB enrollment row exists
FAIL: outbox count=0
Diagnosis:
    - transaction not writing event intent
    - outbox statement conditional/excluded
Do not conclude:
    - Kafka broker down caused row absence
```

Comparing multiple **in-scope** observables helps pinpoint the cause instead of a vague exception message.

## 20. Designing Non-Brittle Integration Test Suites in CI

### 20.1. Fixtures and Resource Ownership

- Each test uses synthetic `requestId`/`enrollmentId`/`courseId` and dedicated namespaces when needed.
- Where security is involved, create test principals/tenants under controlled setup.
- Never use real user data.
- Never `TRUNCATE CASCADE` a shared DB or delete another test's Kafka topics/groups.
- Clean up in FK dependency order: outbox before enrollment, projections/child tables in the right order.
- If async consumers exist, wait for/manage worker lifecycle before cleanup.
- Use real migrations rather than assuming a pre-existing schema.
- If using `@DirtiesContext`, understand startup cost, caching, and Testcontainers lifecycle.

### 20.2. Testcontainers, Dynamic Config, and Spring Context

- PostgreSQL Testcontainers uses `@ServiceConnection` or `@DynamicPropertySource` to supply the real JDBC URL.
- Kafka/Redis Testcontainers use dynamic bootstrap endpoints; do not hardcode `localhost:9092`/`6379`.
- Start the WireMock server before the Spring client creates instances via dynamic properties.
- Container readiness and migrations must finish before asserting; avoid fixed sleeps.
- Cached Spring TestContexts must not retain beans pointing to a container stopped by an earlier class.
- Enable schedulers/outbox relays only when they are in-scope dependencies for the test.
- With JUnit parallel execution, avoid static failpoints/latches/RequestGates shared across unisolated tests.

### 20.3. Polling and Deadlines

- Poll by authoritative ID, not by scanning an entire topic or table.
- Set balanced overall deadlines and intervals; avoid 0ms polling that hammers the DB.
- If a terminal FAILED state appears, fail fast with a safe error code.
- Do not treat deadlines as performance SLOs.
- When tests use barriers, always release them in `finally`.
- When using futures/executors, shut down and await completion before cleanup.
- When asserting the absence of async effects, state the observation window and check the durable source per scope.

### 20.4. Distinguishing Test Failures from Environment Failures

An assertion "no event received after 15s" may happen because:

- The Docker/Kafka container is not ready yet.
- The consumer subscribed before the topic was created or metadata lagged.
- The test group started from `latest`, skipping an already-sent event.
- The producer did not send because the relay scheduler was disabled.
- Kafka has the event, but the eventId filter is wrong.
- Application logic did not create the outbox row.
- The consumer handler failed and a DLT holds the event.
- Network/CI resource starvation.

The report needs information to distinguish these; do not automatically conclude "Kafka bug" from a single timeout.

## 21. Hands-On Exercise: One API, Multiple Evidence Boundaries

**Context:** Enrollment API writes an enrollment and `EnrollmentCreated` outbox row, the relay publishes to Kafka, and Progress Consumer creates a progress record. The API supports POST/GET, idempotency keys, and input validation.

### 21.1. Prompt

Design a **layered integration test suite**, rather than one giant test, for these requirements:

1. Valid POST creates an enrollment per HTTP contract.
2. GET via `Location` returns valid state after synchronous creation.
3. Business row and outbox event commit atomically.
4. Invalid input is rejected and creates no data.
5. Retrying with the same idempotency key does not create a second logical enrollment.
6. The event is received by the Kafka broker with the right key/payload/schema.
7. Consumer redelivery of the same eventId does not create the progress effect twice.
8. Failure after DB commit but before response does not cause a false rollback.
9. When downstream is slow, the API and read model converge within the contract deadline.
10. No test depends on another test's data.

### 21.2. Exercise Matrix

| Case | Scope | Observable | Oracle |
| --- | --- | --- | --- |
| A01 | HTTP | 201, Location, JSON body | Valid UUID, courseId/status match fixture |
| A02 | HTTP read | GET via Location | 200, same enrollment ID and status |
| A03 | PostgreSQL | Business row | One committed row by requestId |
| A04 | PostgreSQL outbox | Outbox row | One logical event with same enrollmentId |
| A05 | Validation | HTTP 400 and DB | No row/outbox created |
| A06 | Security | 401/403 and resource | Cannot read/modify another user's enrollment |
| A07 | Idempotent retry | Two HTTP attempts, DB result | One logical enrollment, proper replay |
| A08 | Outbound provider | WireMock request journal | Right method/path/key/body, bounded retry |
| A09 | Kafka producer | Kafka record | Right eventId/key/type/schema/correlation |
| A10 | Kafka consumer | Inbox + projection | One logical progress effect after redelivery |
| A11 | Async status | Status API / projection | Terminal success and business state converge |
| A12 | DB rollback | Failpoint before COMMIT | No enrollment/outbox |
| A13 | Timeout after remote effect | Provider fake ledger | UNKNOWN/reconciliation, no duplicate |
| A14 | Two concurrent enrollments | HTTP + DB | Capacity invariant, one winner |
| A15 | Message wrong schema | Consumer error/DLT | No false projection written |
| A16 | CI parallel | Scoped IDs/topics/fixtures | No cross-test reading/deletion |

### 21.3. Solution Guide

**Step 1 — Write the business oracle before code.** With a valid POST and unique requestId, expect `status=ACTIVE`, course ID matching input, one enrollment, and one outbox event. With invalid input, no writes are committed.

**Step 2 — Choose the minimum boundary.** HTTP contract tests should assert status/body/Location/GET; persistence tests add DB; Kafka producer tests read broker records; consumer tests read inbox/projection. Only create an end-to-end test if the goal genuinely requires the full chain.

**Step 3 — Use identity-scoped fixtures.** Generate distinct UUIDs, save each test's `requestId`, and query by ID rather than counting the whole table/topic.

**Step 4 — Define temporal oracles.** For synchronous transactions, query after commit. For async workflows, poll status/projection with a deadline. Timeout-after-commit requires reconciling by key, not assuming rollback.

**Step 5 — Choose sufficiently strict assertions.** Exact status when specified by contract, parsed JSON semantic fields, Kafka key/header/payload, business effect counts, version/status. Avoid private fields, raw JSON order, and fixed millisecond timestamps.

**Step 6 — Inject faults at the right boundary.** Throw inside the transaction before commit to test rollback; drop the HTTP response after provider commit to test ambiguous outcomes; place a failpoint after broker ack to test outbox replay; do not substitute generic Mockito exceptions.

**Step 7 — Structure the report.** Expected/actual, boundary, source of truth, synthetic request/event IDs, time window, and what was not tested.

### 21.4. Self-Assessment Questions

1. Why does `verify(repository.save)` not prove a database commit?
2. Does HTTP `201` by itself prove the Kafka consumer updated the projection?
3. What must `202 Accepted` observe to conclude a job finished?
4. When is a direct DB query a valid oracle even though the DB is not a client-facing public API?
5. Why does an API test not always need to start Kafka?
6. Why can comparing response directly to DB miss a shared wrong value?
7. Why parse JSON instead of comparing raw strings?
8. How do you verify Location and body point to the same resource?
9. Why should the test thread's timestamp not be compared for exact equality with the server's timestamp?
10. Is a `saved` log line enough evidence of a transaction commit?
11. When should `flush/clear` be used in JPA, and does it replace commit?
12. What differs among an outbox row, a Kafka record, and a consumer DB effect?
13. Must the physical Kafka record count always equal the logical event effect count?
14. Why must `eventId` stay stable across relay retries?
15. What makes a strong oracle for an order's `totalMinor`?
16. Does HTTP 400 automatically prove no side effect occurred?
17. Why is "no Kafka record seen in 100ms" a weak negative assertion?
18. Why do we need separate correlation ID and request ID?
19. If POST returns 201 but GET returns 404, what causes should be checked?
20. Why should metrics not attach every UUID requestId as a tag?
21. When is WireMock better than Mockito for outbound HTTP?
22. Does WireMock 201 prove the production provider actually reserved a seat?
23. Does an HTTP timeout after POST prove the remote transaction rolled back?
24. How do you prevent tests from being polluted by parallel tests' data?
25. Is `await.atMost(20s)` a claim that p99 is under 20 seconds?
26. When should you assert exact attempt counts vs. one logical effect?
27. Why do success tests still benefit from a few negative assertions?
28. What evidence is needed to conclude a consumer processed an event once in business terms?
29. Is a test with many `notNull` checks necessarily stronger than a test with 3 semantic assertions?
30. What boundaries would you mark `NOT_IN_SCOPE` if a test runs only HTTP + PostgreSQL?

## 22. Checklist for Selecting Observable Outcomes from Public Boundaries

### 22.1. Defining the Contract

- [ ] I know **which client/consumer** observes the feature under test.
- [ ] I have explicitly stated the in-scope HTTP/DB/Kafka/provider/status boundaries.
- [ ] I do not confuse a Java `public` method with a public integration contract.
- [ ] Every assertion traces back to a clear business rule or published contract.
- [ ] Expected values come from fixtures/specs, not just copying actual output.
- [ ] I distinguish accepted response, durable DB commit, Kafka delivery, and downstream processing.
- [ ] Untested boundaries are explicitly marked `NOT_IN_SCOPE`.

### 22.2. HTTP and Data

- [ ] Specific status code, media type, headers, and body are checked against the API contract.
- [ ] Location path and resource ID in the body point to the same resource.
- [ ] If required by contract, GET via Location proves read-after-write.
- [ ] JSON is parsed semantically; no reliance on object key order/whitespace.
- [ ] Dynamic IDs/timestamps are checked for the right properties, not blindly hardcoded.
- [ ] Array ordering is asserted only when the contract promises order.
- [ ] Error responses use safe code/type, without asserting raw SQL exceptions/stack traces.
- [ ] DB is queried after transaction commit via the appropriate authoritative connection/read path.
- [ ] ORM first-level cache/flush is not confused with durability.
- [ ] Fixtures are synthetic, and counts/queries always filter by test IDs/tenant.

### 22.3. Messaging, HTTP Providers, and Async

- [ ] An outbox row is not interpreted as proof the Kafka broker received the event.
- [ ] Kafka producer tests observe real records when verifying the broker boundary.
- [ ] Event type/key/header/payload/schema are verified against the oracle fixture.
- [ ] Consumer tests check **both** the processed marker and the business effect in the right transaction.
- [ ] Redelivery and idempotency are verified by logical eventId, not just offset.
- [ ] WireMock verifies HTTP request journal/attempts when the client contract requires it.
- [ ] Provider fake/sandbox is stateful when verifying remote effects after timeouts.
- [ ] Mock method calls are not used to claim a network request reached a real provider.
- [ ] Async states are awaited with deadline-bounded polling and business IDs.
- [ ] Negative tests avoid concluding "never exists" from an overly short wait.

### 22.4. CI and Diagnostics

- [ ] Testcontainers, Spring TestContext, and migrations have properly managed lifecycles.
- [ ] `@Transactional` on JUnit tests is not used to fake server transaction rollbacks.
- [ ] All waits/futures/barriers are bounded; teardown releases resources.
- [ ] Parallel tests do not share request IDs, mutable failpoints, or common topics/groups.
- [ ] Shared resources are never `TRUNCATE`d or dropped across CI runners.
- [ ] Errors are classified at the exact boundary; no catching everything and passing.
- [ ] Logs include synthetic correlation IDs without leaking tokens, secrets, or PII.
- [ ] UUIDs are not attached to high-cardinality metric labels.
- [ ] Reports state expected/observed, authoritative source, time window, and limitations.
- [ ] When a test passes, I only claim conclusions that the assertions actually support.

## 23. Key Takeaways

A **good integration test** does not aim to count how many methods were called, but proves **business outcomes observable from published boundaries**. HTTP `201` and `Location` prove the HTTP contract; GET/read paths or post-commit PostgreSQL rows prove the corresponding state; the outbox proves durable intent; Kafka records prove broker delivery; consumer projections/inboxes prove downstream effects when in scope. Build an **independent oracle from requirements and fixtures**, assert semantic fields/invariants instead of implementation details, verify negative absence within the proper scope, and use deadline-bounded polling for eventual consistency. With JUnit, Spring TestContext, Testcontainers, WireMock, and isolated synthetic IDs, your evidence suite will stay resilient across valid refactors while remaining sharp enough to catch real integration bugs in CI.
