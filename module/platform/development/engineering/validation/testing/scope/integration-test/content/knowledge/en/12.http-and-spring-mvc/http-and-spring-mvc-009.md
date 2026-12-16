# Reconciling Side Effects in Services or Repositories After an HTTP Call

## 1. Why is an HTTP success response not enough to conclude business success?

A test that sends `POST /api/enrollments` and receives `201 Created` looks like it tested enrollment. However, the response could have been constructed from a DTO without any committed record, or the service saved the enrollment while forgetting to write the outbox event; in another case, the API returns `409 Conflict` while the transaction still accidentally updates a row. If the test only asserts HTTP status and response JSON, those bugs slip right through CI.

In integration testing, the critical question is not just **"What did the API return?"**, but also **"After the HTTP call finishes, which system states changed, and were there any unintended changes?"**. We call those state changes *side effects*, including:

- Inserting, updating, or deleting rows in PostgreSQL.
- Writing an outbox event in the same transaction.
- Changing course status, quotas, inventory, or access permissions.
- Publishing events to Kafka and updating consumer state.
- Calling an external HTTP API and handling its response.
- Writing cache/idempotency records or scheduling asynchronous tasks.

This lesson belongs to the **HTTP and Spring MVC** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. Its scope is designing integration tests for real interactions across APIs, services, databases, messaging, and external dependencies, practicing **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to build a stable test suite in CI.

**Core thesis:** the HTTP call is the **stimulus** (*act*); the response is only part of the **observed outcome**; to conclude the integration contract holds, you must reconcile side effects across the service, repository, database, and adapters within the test scope.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish HTTP outcomes, bean collaboration, and committed business state.
2. Select the right **oracle** (source of truth) to verify side effects in services, repositories, and infrastructure.
3. Write `MockMvc` + `@SpringBootTest` + PostgreSQL Testcontainers tests with independent post-request assertions.
4. Verify zero side effects for `400`, `401/403`, `409`, or rollback failures.
5. Handle asynchronous side effects involving Kafka, outbox, and HTTP dependencies using bounded waits.
6. Avoid false greens caused by mocked repositories, poorly scoped queries, test transactions, or cached contexts.

## 2. Where do side effects occur along the HTTP call path?

Suppose a learning platform has an enrollment creation flow:

1. An HTTP client sends `POST /api/enrollments` with `learnerId` and `courseId`.
2. Spring Security/MVC authenticates, binds JSON, and validates.
3. `EnrollmentController` calls `EnrollmentService`.
4. The service verifies the course is open, the learner is eligible, and no enrollment exists yet.
5. Within a transaction, the repository saves the enrollment and the outbox writer saves `EnrollmentCreated`.
6. After commit, a publisher may forward the outbox event to Kafka.
7. A consumer may call a learning-materials access API.

```mermaid
flowchart TD
    J["JUnit / HTTP test client"] --> MVC["Spring Security + MVC"]
    MVC --> Controller["EnrollmentController"]
    Controller --> Service["EnrollmentService<br/>business rule + @Transactional"]
    Service --> Repo["EnrollmentRepository"]
    Service --> Outbox["OutboxWriter"]
    Repo --> PG[("PostgreSQL")]
    Outbox --> PG
    PG --> Publisher["Outbox publisher"]
    Publisher --> Kafka[("Kafka")]
    Kafka --> Consumer["AccessConsumer"]
    Consumer --> Adapter["External HTTP adapter"]
    Adapter --> Partner["Partner / HTTP stub"]
    MVC --> Response["HTTP status + JSON"]
    PG --> Oracle["Independent DB assertions"]
    Kafka --> Probe["Consumer probe / message oracle"]
    Partner --> StubOracle["HTTP request journal / side-effect oracle"]
```

**Not every test needs to traverse the entire diagram.** For an API-to-database test, only MVC → service → repository → PostgreSQL/outbox need to run for real; the publisher and consumer can be excluded from scope unless they affect the oracle. For a messaging integration test, go through a real Kafka broker rather than just asserting a Java method call.

### Three types of evidence often conflated

| Evidence | What does it prove? | What does it NOT prove? |
| --- | --- | --- |
| HTTP `201` and JSON `status=ACTIVE` | Controller/response path produced a result per test setup | Data committed; outbox/event exists |
| `verify(repository).save(...)` on a Mockito mock | A mock method was called with arguments | Real SQL, constraints, commit/rollback |
| Repository `findById(...)` returns entity | Repository sees the object in its active transaction/cache | May not prove durable persistence if sharing a persistence context |
| `JdbcTemplate` query after business transaction | PostgreSQL reflects the inspected state | Kafka event published or consumer processed |
| Consumer probe receives record from Kafka | Producer/broker/topic/serializer in scope worked | HTTP partner actually executed business action |
| HTTP stub records request | Client adapter sent request with method/path/body/headers | Real production partner processed it |

For a test to add value, place assertions **where the targeted bug would manifest**, and avoid using the exact logic under test as the sole oracle confirming itself.

## 3. Building a contract covering both HTTP and side effects

Before writing tests, describe each scenario with four elements: **preconditions**, **request**, **response**, and **post-request state**. For example, `POST /api/enrollments` might specify:

| Scenario | Expected HTTP | Enrollment in DB | Outbox in DB | What must NOT happen |
| --- | --- | --- | --- | --- |
| Valid enrollment | `201 Created` | Exactly one `ACTIVE` row for the ID pair | Exactly one `EnrollmentCreated` | No duplicates |
| JSON with invalid UUID type | `400 Bad Request` | No new enrollment | No event created | Service writes no data |
| Unauthenticated | `401 Unauthorized` | Unchanged | Unchanged | No side effect bypassing auth |
| Insufficient permissions | `403 Forbidden` | Unchanged | Unchanged | No hidden updates |
| Already enrolled | `409 Conflict` or idempotent result per contract | Still one enrollment | No second event if required by contract | No duplicate effect |
| Outbox fails before commit | Error per API contract, typically 5xx | Enrollment rolled back | Event rolled back | No partial commit |
| Accepted for async processing | `202 Accepted` per contract | May not be finished immediately | Depends on design | Do not infer completion from `202` alone |

Codes `201`, `409`, and the side effects are **hypothetical contracts for the example**, not universal rules for all APIs. An idempotent API might return `200` on replay; an asynchronous API might persist a command and process it later. Tests must follow the agreed contract rather than imposing arbitrary HTTP codes.

### Invariants to define at the business level

For enrollment, key invariants include:

1. A `(learnerId, courseId)` pair has at most one active enrollment per contract.
2. Each successful enrollment creation emits only the defined number of events.
3. No "enrollment succeeded" event exists if the enrollment creation transaction failed.
4. Rejected requests never modify data they lack permission to change.
5. Under retries, side effects are not duplicated against idempotency policy.

Write invariants as clear statements before picking annotations or tools. From there, determine **which oracle each invariant needs**.

## 4. Choosing an oracle: service, repository, or PostgreSQL?

"Reconciling side effects in the service or repository" does not require spying on every internal call. Multiple observation levels exist:

### 4.1. Service-level observable behavior

After the HTTP call, a test can use a real **query service** to inspect business state:

```java
// Illustrative: command triggered through MVC, not called directly.
mvc.perform(post("/api/enrollments")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated());

EnrollmentView view =
    enrollmentQueryService.findByLearnerAndCourse(learnerId, courseId);

assertThat(view.status()).isEqualTo(EnrollmentStatus.ACTIVE);
```

This is useful when the public contract is "the learner sees status ACTIVE." However, if `EnrollmentQueryService` reads the same cache or shares a buggy mapper with the command/response code, **both paths may agree on the wrong value**. Add an independent repository/DB oracle when proving persistence commits.

### 4.2. Repository-level readback

```java
Optional<Enrollment> persisted =
    enrollmentRepository.findByLearnerIdAndCourseId(
        learnerId, courseId);

assertThat(persisted).isPresent();
assertThat(persisted.orElseThrow().getStatus())
    .isEqualTo(EnrollmentStatus.ACTIVE);
```

Real repositories are helpful when testing adapters and mappings. Keep in mind JPA has a **persistence context cache (first-level cache)** and changes may not yet be flushed/committed. Especially when the test wraps `@Transactional`, re-reading entities in the same transaction can reflect non-durable state. When proving independent commits, do not wrap the request in a test transaction, and read through a fresh connection/observing transaction after the request finishes.

### 4.3. Database-level independent oracle

```java
Integer rows = jdbc.queryForObject(
    """
    SELECT COUNT(*) FROM enrollments
    WHERE learner_id = ? AND course_id = ? AND status = 'ACTIVE'
    """,
    Integer.class, learnerId, courseId
);

assertThat(rows).isEqualTo(1);
```

This query is **independent in query path** from the command repository. Executed after the request once transactions commit, it verifies data in PostgreSQL. Always filter by the fixture's own IDs/criteria—never run a table-wide `SELECT COUNT(*) FROM enrollments` against an absolute number that other tests could affect.

**Usually effective combination:** assert the HTTP response, run a SQL query in PostgreSQL by ID, and query the outbox/event table by correlation ID. Service queries can supplement to prove the business view, yet do not replace storage evidence when proving commits.

## 5. Distinguishing web slice tests from HTTP-to-database integration tests

Spring Boot offers different context-initialization scopes:

| Approach | Real execution path | Best suited for | Conclusions to avoid |
| --- | --- | --- | --- |
| `@WebMvcTest` + `@MockitoBean` use case | HTTP/MVC → controller → mock | Routes, validation, JSON, exception mapping | Database/outbox actually changed |
| `@DataJpaTest` + PostgreSQL | Repository → database | SQL, JPA mapping, constraints | Controller/security/service wired properly |
| `@SpringBootTest` + `@AutoConfigureMockMvc` + PostgreSQL | MVC → controller → service → DB | API-to-DB, transactions, responses, and side effects | TCP/TLS/reverse proxies were tested |
| `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Real HTTP socket → app → scoped dependencies | Transport, filters, interceptors, server | Production gateway/TLS outside test is identical |
| Dedicated Kafka + HTTP integration | Real producer/consumer or HTTP client → broker/stub | Async delivery, retries, serializers, outbound protocol | All end-to-end business steps are automatically tested |

In tests intended to prove **services and repositories are affected after HTTP**, do not mock those services or repositories. Mocking `EnrollmentService` in `@WebMvcTest` and running `verify(service).enroll(...)` only tells you the controller **attempted to call** the service, not that a transaction actually occurred.

Mocks/stubs remain appropriate **outside the boundary**: e.g., WireMock at the far end of an HTTP client, or a fixed `Clock`. Always state explicitly which dependencies are real, which are substituted, and where the test's conclusions stop.

## 6. Choosing the entry point: MockMvc or HTTP over a real port?

### `MockMvc`: testing Spring MVC in-process

`MockMvc` dispatches simulated requests through Spring MVC infrastructure and can exercise filters, controller advice, JSON binding, and validation when the context is configured properly. It opens no real TCP socket. It is often a fast choice for verifying side effects from request through controller/service to PostgreSQL.

```java
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentApiIntegrationTest {
    @Autowired MockMvc mvc;

    // Can inject JdbcTemplate to query PostgreSQL after the request.
}
```

### Embedded server: use when transport is part of the contract

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class EnrollmentHttpTransportIT {
    @Autowired TestRestTemplate client;

    // @Test: send request to real server on random port.
    // Supply test token/identity matching security config.
}
```

With `RANDOM_PORT`, requests normally execute on a server thread distinct from the test thread; transactions, cleanup, and propagation must account for that. When the goal is HTTP status + DB side effects, either approach can fit; **never use MockMvc results to claim TLS, proxies, or gateways work**.

### Security requires explicit preconditions

If an endpoint is guarded by roles, JWTs, or CSRF, supply test principals, permissions, and request tokens matching the contract. `@WithMockUser` or `SecurityMockMvcRequestPostProcessors.user(...)` constructs a test security principal, **without proving real JWT validation**. If the goal includes the JWT decoder, test the corresponding authentication path. If a test intending to check validation gets blocked by `401/403` upfront, it never reached the execution path under test.

## 7. Designing independent fixtures before sending HTTP

Assume the PostgreSQL database has tables:

```sql
-- Illustrative schema; in real apps, create via migrations.
CREATE TABLE learners (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    learner_id UUID NOT NULL REFERENCES learners(id),
    course_id UUID NOT NULL REFERENCES courses(id),
    status TEXT NOT NULL,
    CONSTRAINT uq_enrollment_learner_course
        UNIQUE (learner_id, course_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    request_id UUID NOT NULL,
    payload JSONB NOT NULL
);
```

This is a **sample schema contract** to explain the assertions. In real projects, use Flyway/Liquibase to create tables and unique constraints from the exact same migrations used in deployment; never maintain a separate silent test schema script. If the app does not store `request_id` in the outbox, use another existing correlation field or adjust the oracle while keeping the core idea of **tying side effects to the request**.

### Fixture rules

- Generate fresh UUIDs for `learnerId`, `courseId`, and `requestId` per scenario.
- Insert only **Given** data: learners and courses; never pre-insert the enrollment that the request itself is supposed to create.
- Precondition data must be committed before the server/service processes the request when running across threads/transactions.
- Assert by specific IDs and business fields; never rely on leftover rows or execution order.
- When multiple tests share a PostgreSQL container, avoid table-wide cleanups that collide; prefer dedicated DBs/schemas, clean transaction scopes, or ID-scoped cleanup.

```java
record EnrollmentFixture(UUID learnerId, UUID courseId) {}

static EnrollmentFixture createOpenCourseFixture(JdbcTemplate jdbc) {
    UUID learnerId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO learners(id, email) VALUES (?, ?)",
        learnerId,
        "learner-" + learnerId + "@example.test"
    );
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "COURSE-" + courseId, "OPEN"
    );
    return new EnrollmentFixture(learnerId, courseId);
}
```

The builder only prepares fixtures. It **must never replace the HTTP action** with `INSERT INTO enrollments` and claim the integration test verified the API.

## 8. Complete example: JUnit + Spring TestContext + PostgreSQL Testcontainers

### 8.1. Contract and conditions of the example

The example below assumes the application defines:

- `POST /api/enrollments` accepting JSON with `learnerId` and `courseId`.
- Valid request returns `201`, body with `id` and `status: "ACTIVE"`.
- Second request for the same ID pair returns `409` (not an idempotent replay).
- `EnrollmentService` writes the enrollment and one `EnrollmentCreated` outbox event in **the same transaction**.
- Outbox stores `aggregate_id`, `request_id`, `event_type`; background publishers **do not delete** events before the test inspects them.
- The Spring Boot test profile runs real migrations against a PostgreSQL container.
- The example security policy permits users with role `STUDENT` to call the endpoint with the fixture's `learnerId`; if the system binds the principal to the learner ID, adjust auth setup accordingly.

The controller/service/migration classes belong to **the assumed existing application**. The test code focuses on reconciling side effects; adapt schemas, security, event fields, and build dependencies when applying.

### 8.2. Test code

```java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentHttpSideEffectsIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void arrangeIndependentFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId,
            "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "COURSE-" + courseId, "OPEN");
    }

    @Test
    void successfulPostCreatesEnrollmentAndOneOutboxEvent()
            throws Exception {
        UUID requestId = UUID.randomUUID();

        // ACT: HTTP -> MVC -> real service -> real repository -> real DB.
        MvcResult response = mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", requestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").exists())
            .andExpect(jsonPath("$.status").value("ACTIVE"))
            .andReturn();

        // First oracle: ID in response identifies the enrollment.
        String responseBody = response.getResponse().getContentAsString();
        UUID enrollmentId = UUID.fromString(
            mapper.readTree(responseBody).path("id").asText()
        );

        // Second oracle: DB state, not Mockito verify.
        Map<String, Object> stored = jdbc.queryForMap(
            """
            SELECT learner_id, course_id, status
            FROM enrollments WHERE id = ?
            """,
            enrollmentId
        );
        assertThat(stored.get("learner_id")).isEqualTo(learnerId);
        assertThat(stored.get("course_id")).isEqualTo(courseId);
        assertThat(stored.get("status")).isEqualTo("ACTIVE");

        Integer enrollmentCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(enrollmentCount).isEqualTo(1);

        // Third oracle: event matching aggregate and request.
        Integer outboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND request_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId, requestId
        );
        assertThat(outboxCount).isEqualTo(1);
    }

    @Test
    void duplicatePostDoesNotWriteSecondEnrollmentOrEvent()
            throws Exception {
        UUID firstRequestId = UUID.randomUUID();
        UUID duplicateRequestId = UUID.randomUUID();

        mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", firstRequestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", duplicateRequestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isConflict());

        Integer enrollmentCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(enrollmentCount).isEqualTo(1);

        Integer newEvents = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE request_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, duplicateRequestId
        );
        assertThat(newEvents).isZero();

        Integer originalEvents = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE request_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, firstRequestId
        );
        assertThat(originalEvents).isEqualTo(1);
    }

    @Test
    void malformedRequestDoesNotCreateEnrollment() throws Exception {
        UUID requestId = UUID.randomUUID();

        mvc.perform(post("/api/enrollments")
                .with(user("fixture-student").roles("STUDENT"))
                .with(csrf())
                .header("X-Request-Id", requestId.toString())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"not-a-uuid","courseId":"also-invalid"}
                    """))
            .andExpect(status().isBadRequest());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(rows).isZero();

        Integer eventCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_id = ?",
            Integer.class, requestId
        );
        assertThat(eventCount).isZero();
    }

    private String requestJson() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

### 8.3. Dependencies and adjustments required in a real project

The example requires matching components:

- JUnit Jupiter and `spring-boot-starter-test`; security tests use `spring-security-test`.
- `spring-boot-starter-jdbc` or appropriate JPA/JDBC layer.
- PostgreSQL JDBC driver; Testcontainers PostgreSQL and JUnit Jupiter integration.
- Compatible Docker/runtime for CI; migrations and schema created by the Spring Boot context.
- API and DTOs, outbox event schema, and security principal matching the app's contract.

Depending on Spring Boot/Testcontainers version, datasource setup can use `@ServiceConnection` instead of `@DynamicPropertySource` where supported. Do not combine both in ways that create conflicting connection settings.

**Important:** the code above uses `X-Request-Id` to link events to requests; if the product does not yet store that header in the outbox, add it or use an existing correlation key. Never assert "outbox by request ID" when the application never propagates that ID. Likewise, use `.with(user(...))` only when security/test config accepts a matching `Authentication`; real APIs using JWTs or binding learners to principals need matching authentication setup.

### 8.4. Why three layers of assertions are more trustworthy than one `andExpect(201)`

1. `201` verifies the HTTP contract on the happy path.
2. Querying by `enrollmentId` and UUID pair verifies the entity was created for the exact learner and course.
3. `COUNT(*) = 1` catches duplicates.
4. Querying outbox by **aggregate + request** catches missing or misattributed events.
5. The `409` case verifies zero new side effects for **the rejected request**.
6. The `400` case verifies binding failures create neither enrollments nor outbox rows.

Never assert total row counts across the whole table if multiple tests share a container: a leftover row from an earlier test can break assertions or cause false passes. Queries must scope to the fixture/request under test.

## 9. Reconciling service side effects: inject, spy, or call a query API?

Sometimes a requirement asks to verify **service-level effects**, not just repository rows. For example, after an HTTP course update, the service marks enrollments `WAITLISTED` or deducts quota.

### Approach 1 — Read business state via a real query service

```java
// After mvc.perform(...) and once the use case completes:
EnrollmentView view = enrollmentQueryService.getEnrollment(enrollmentId);
assertThat(view.status()).isEqualTo(EnrollmentStatus.ACTIVE);
assertThat(view.courseId()).isEqualTo(courseId);
```

This verifies **application-observable behavior**. However, if the query service shares a buggy cache with the command service, add an independent DB assertion when verifying persistence.

### Approach 2 — Read via a real repository

```java
Enrollment saved = enrollmentRepository.findById(enrollmentId)
    .orElseThrow();
assertThat(saved.getStatus()).isEqualTo(EnrollmentStatus.ACTIVE);
```

Suitable when the repository is part of the real boundary. Watch out for transactions and the persistence context; re-reading an entity inside the same test transaction does not equate to confirming committed data.

### Approach 3 — Spy records interactions without replacing the state oracle

For certain technical requirements, you can spy on a service bean to confirm coordination:

```java
// Illustrative with versions supporting @MockitoSpyBean:
@MockitoSpyBean
EnrollmentNotificationCoordinator coordinator;

@Test
void requestSchedulesNotification() throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(validBody))
        .andExpect(status().isCreated());

    verify(coordinator).scheduleFor(any());
    // Still assert real side effects if required by the contract.
}
```

`@MockitoSpyBean` exists in Spring Framework 6.2+ and requires compatible Mockito dependencies; older Spring Boot versions typically use `@SpyBean`. The snippet is an **illustrative pattern**; requests must supply authentication/CSRF if needed. A spy shows a method was called, yet **does not prove the job was actually persisted or dispatched**. Moreover, spies can alter bean/proxy wrapping and split the Spring context cache across classes, so they should not be the default for every integration test.

### When to choose which approach?

| What to verify | Preferred oracle | Supplementary oracle |
| --- | --- | --- |
| User sees expected state after action | Query service or independent GET API | DB by ID |
| Entity/constraint committed | `JdbcTemplate` or repository in an appropriate observing transaction | HTTP response |
| Service coordinates right adapter | Spy/invocation at boundary if genuinely needed | Real side effect of adapter |
| Outbox event saved | Query outbox by request/aggregate | HTTP status |
| Kafka received event | Consumer probe on real Kafka | Outbox DB |
| External HTTP client sent request | WireMock request journal | Service result / DB state |

## 10. Zero side effects is also a contract to test

For rejected requests, asserting status code alone is insufficient. For example, an ordering bug might **persist the enrollment before checking authorization**, ultimately returning `403` after data was already mutated.

To test invariance on failure:

1. Prepare a record with known `BEFORE` state and ensure target records do not exist.
2. Send an HTTP request rejected for a clear reason: `400`, `403`, `409`, or business failure.
3. Assert the exact response contract and error body if required.
4. Query **AFTER** using the same business key/correlation ID.
5. Verify immutable fields did not change, zero new events exist, and related tables are untouched.

Update example:

```java
String statusBefore = jdbc.queryForObject(
    "SELECT status FROM courses WHERE id = ?",
    String.class, courseId
);

// Act: update request rejected due to insufficient permissions.
mvc.perform(patch("/api/courses/{id}", courseId)
        .with(user("unprivileged").roles("STUDENT"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"status\":\"CLOSED\"}"))
    .andExpect(status().isForbidden());

String statusAfter = jdbc.queryForObject(
    "SELECT status FROM courses WHERE id = ?",
    String.class, courseId
);

assertThat(statusAfter).isEqualTo(statusBefore);
```

This example assumes the endpoint requires a role other than `STUDENT` and returns `403`. If security policy, tokens, or CSRF differ, construct preconditions accurately so `403` from CSRF is not confused with `403` from authorization. Read DB state after the request for the exact fixture course.

### What should "no event" assertions inspect?

If the app uses an outbox, `COUNT(*) WHERE request_id=?` is very useful for confirming failed requests wrote no events. If events are published and immediately deleted from the outbox, a count of `0` **does not prove** the broker never received an event; use a Kafka oracle or an immutable event history. Choose the oracle based on the data's real lifecycle.

## 11. Transactions: misconceptions that create false-green tests

### 11.1. `@Transactional` on the test can mask commits

Suppose a test is annotated:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class EnrollmentHttpIT {
    // Calls MockMvc then reads repository inside the same test transaction.
}
```

With synchronous `MockMvc` on the same thread, the request can join the transaction opened by the test depending on the service's transaction config. Queries/repositories inside the test may then see **uncommitted** rows. At method end, Spring TestContext rolls back the test transaction and state is not durable. Passing "row exists" here **does not prove real production commits**.

To verify business commits/rollbacks:

- Do not place `@Transactional` on an API-to-database test class if it alters the semantics being measured.
- Commit fixtures explicitly before the request; with `@Sql`, consider `TransactionMode.ISOLATED` depending on configuration.
- Run the request through real MVC/service beans.
- After processing finishes, read the DB on an appropriate observing transaction/connection.
- Induce a failure inside the service transaction and assert zero partial commits.

### 11.2. Full HTTP servers run on another thread

`@SpringBootTest(webEnvironment = RANDOM_PORT)` starts a server and handles HTTP requests on server threads. Test transactions do not propagate to those threads, so test rollback normally **does not** undo data committed by the server. Manage cleanup explicitly or isolate databases/schemas per suite.

### 11.3. JPA flush and persistence context

A repository test may call `save()` without sending SQL to the DB until `flush()`. Unique constraints or SQL errors may only trigger at flush/commit depending on ORM design. When verifying mappings/constraints with `@DataJpaTest`, flush at the right time and observe exceptions. When verifying API-to-DB, prefer reading the DB after the business transaction rather than relying solely on entities held in the persistence context.

### 11.4. Atomic enrollment + outbox

A common invariant is **enrollment and outbox commit or roll back together**. Testing the happy path as in section 8 only proves both are present on success; proving atomicity requires failure tests:

```text
Given:
  - Learner and OPEN course exist
  - Request ID is R
  - Outbox writer will fail before commit

When:
  - POST /api/enrollments through real controller and service

Then:
  - HTTP returns contracted error
  - No new enrollment for learner/course
  - No outbox event for request R
```

Failures can be induced via a PostgreSQL constraint, controlled dependency fault injection, or an explicit internal error path. If you mock the entire repository, you only test Java exception paths—not PostgreSQL transaction rollbacks. Always clarify what runs for real in failure tests.

## 12. Asynchronous side effects: do not read too early or measure the wrong thing

Some APIs do not finish all side effects before returning a response:

- `202 Accepted`: the system only accepted a command to process later.
- `201 Created`: the enrollment committed, while Kafka publishers/consumers run afterward.
- The HTTP request triggers background jobs, events, or eventual-consistency read-model updates.

Therefore, separate **synchronous** from **asynchronous** side effects:

| Side effect | Observable right after HTTP? | Suitable oracle |
| --- | --- | --- |
| Enrollment committed in request transaction | Usually yes after success response, if API is synchronous per contract | PostgreSQL query after request |
| Outbox inserted in same transaction | Observable after commit | Query outbox by request/aggregate |
| Kafka publish by background worker | Not guaranteed immediately | Kafka consumer probe, bounded wait |
| Consumer updates access grants | Depends on processing time | Query DB/read model after processing signal |
| External HTTP API called asynchronously | Not guaranteed when response returns | Stub request journal + completion condition |
| Event-driven cache invalidation | May take time | Re-read after signal/eventual condition |

### Waiting on a condition instead of sleeping a fixed duration

With Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Integer grants = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM access_grants
            WHERE enrollment_id = ?
            """,
            Integer.class, enrollmentId
        );
        assertThat(grants).isEqualTo(1);
    });
```

This assumes the consumer writes an `access_grants` row and the test enables real producer/consumer beans; it requires the Awaitility dependency and `Duration` import. Wait conditions must observe business state—never use `Thread.sleep(2000)` hoping the worker finished.

**For "no side effect" assertions:** reading `COUNT(*)=0` right after emitting an event is insufficient. You need a signal proving the message **was processed or routed to a DLQ/acked per contract** before concluding no row appeared. Otherwise, the test can pass simply because the listener had not run yet.

## 13. Outbox vs. Kafka: two boundaries needing separate evidence

An outbox row only proves the service **recorded its intent to emit an event** in the DB. It does not prove a producer serialized and delivered it to Kafka. You can split verification into two integration tests:

```mermaid
flowchart LR
    A["Test A: MockMvc POST"] --> B["EnrollmentService"]
    B --> DB[("PostgreSQL")]
    DB --> Q["Assert enrollment + outbox"]
    DB --> P["Test B: real outbox publisher"]
    P --> K[("Kafka Testcontainer")]
    K --> Probe["Consumer probe"]
    Probe --> Z["Assert key/schema/eventId"]
```

**Test A** verifies transactions and database side effects. **Test B** verifies publisher → Kafka. A combined full-flow test can be added when overall integration risk is high, without duplicating every scenario at both levels.

If the system deletes outbox rows after publishing, querying the DB right away can observe unstable state. When Test A only checks outbox persistence, intentionally keep the publisher out of scope; when Test B checks real publishing, enable the publisher and use a Kafka probe as the oracle.

### For consumers

Send a record to the broker, wait for the listener to process it, and assert the consumer's real side effects in PostgreSQL or an HTTP stub. Calling `consumer.handle(event)` directly tests handler/service logic while bypassing deserializers, topics, consumer groups, and the listener container—insufficient for "Kafka consumer integration."

## 14. External HTTP adapters: verifying real requests to a stub

An enrollment workflow may need to call a partner API to grant access to learning materials. Never call production in CI to create fixtures or simulate failures.

Instead:

1. Keep the real HTTP client adapter inside the Spring context.
2. Point `base-url` via `@DynamicPropertySource` or test properties to WireMock/MockWebServer.
3. Stub the server to return `200`, `429`, `503`, timeouts, or malformed JSON per scenario.
4. After the inbound HTTP or consumer action, inspect the stub's **request journal**: method, URL, headers, body, and retry attempts.
5. Query the DB or service state to verify the business outcome of that success or failure.

```text
HTTP inbound → Controller → Service → Real PartnerHttpClient
                                            |
                                            v
                                   HTTP stub server
                                            |
                          Assert request method/path/body/headers
                          Assert DB effect / error mapping
```

If you mock `PartnerHttpClient` itself and `verify(client).grantAccess(...)`, you have not tested URLs, HTTP serialization, auth headers, or retries. That may be a valid unit/component test, not outbound HTTP protocol verification.

## 15. Oracle and fixture mistakes that produce false-green tests

| Anti-pattern | Why is it untrustworthy? | Fix |
| --- | --- | --- |
| Only `andExpect(status().isCreated())` | Response does not prove DB commit | Query entity and outbox after request |
| `verify(mockRepository).save(...)` | No real SQL or transactions | Use real repository/DB; assert durable state |
| Test inserts enrollment itself then queries it | Proves test's own fixture, not HTTP | Seed only learner/course; API must create enrollment |
| Table-wide `COUNT(*)` | Picks up leftover or parallel tests' data | Query by scenario learner/course/request/aggregate ID |
| Query service shares buggy cache with command | Both paths can agree wrongly | Add independent JDBC/DB oracle |
| `@Transactional` wraps API test | Can read uncommitted changes | Separate test transaction from request |
| JPA `save()` without flush/commit when testing constraints | Constraint errors may stay hidden | Flush when needed; test real DB/transactions |
| Asserting outbox count = 0 after publisher deletes event | Confuses "never created" with "published and deleted" | Use request ID + event history / Kafka probe |
| Reading Kafka consumer side effect right after produce | Listener may not have run yet | Awaitility or completion signal |
| Negative assertion immediately after `202` | Job hasn't run, so 0 proves nothing | Wait for job terminal state then assert |
| Sharing fixed learner/course IDs | Order-dependent tests, unique conflicts | Generate unique UUIDs and scoped cleanup |
| Mocking service in a test claiming API-to-DB | Skips Controller → Service → DB boundary | Use real Spring beans for components under test |
| Disabling security to test `403` | Does not test real permissions | Keep filters/policies, configure intentional principals |
| Calling HTTP server without tracking async workers | Background job may mutate DB after cleanup | Await task completion, fix lifecycles |

## 16. Keeping tests stable in Spring TestContext and CI

### 16.1. Context caching and Testcontainers lifecycles

Spring TestContext caches `ApplicationContext` across test classes with equivalent configurations. If class A uses PostgreSQL container A and stops it while the context stays cached, class B may receive a datasource pointing to the stopped container.

The fix is not wiping the database in every `@AfterEach`. **Align lifecycles** between containers and contexts: use distinct contexts for distinct containers, or keep shared containers alive as long as the shared context. Use `@DirtiesContext` only where truly needed, since it forces context reloads and does not clean external Kafka/DB state.

### 16.2. Fixtures and cleanup

- Each test generates unique UUIDs without relying on prior tests' rows.
- When cleaning the DB, delete by fixture ID in foreign-key order, or use isolated databases/schemas.
- Never run `TRUNCATE ... CASCADE` on shared tables when tests run in parallel.
- Avoid `@Sql` seeds with fixed IDs across multiple methods on the same database without managing duplicates/cleanup.
- Reset or close only the HTTP stub or Kafka consumer probe resources owned by the test.

### 16.3. Tags and pipelines

```java
@Tag("integration")
@Tag("database")
@SpringBootTest
class EnrollmentHttpSideEffectsIT {
    // Real HTTP -> DB tests.
}
```

Gradle can run `useJUnitPlatform { includeTags("integration") }` for an `integrationTest` task; Maven can use Failsafe and `*IT` naming conventions. **Tags and suffixes do not run tests by themselves:** configure build/CI to discover, execute, and fail pipelines on assertion errors.

Check reports for executed, skipped, and failed test counts. On failure, preserve Spring context stack traces, DB migration logs, Testcontainers logs, and fixture correlation IDs; never log passwords, tokens, or real user data.

### 16.4. Fast tests vs. broad tests

| Group | Path tested | Goal |
| --- | --- | --- |
| Unit / web slice | Controller with mock service; pure business rules | Fast feedback, localized failures |
| Persistence slice | Repository → PostgreSQL | Mappings, SQL, constraints |
| API-to-DB integration | HTTP/MVC → service → PostgreSQL/outbox | Side effects and commit/rollback |
| Messaging integration | Producer/consumer → Kafka | Topics, payloads, retries, idempotency |
| HTTP adapter integration | Real client → WireMock | Requests, responses, timeouts |
| Staging smoke | Deployed app → sandbox dependencies | Networking, TLS, credentials, topology |

You do not need a single "mega test" traversing every dependency for every scenario. Pick representative journeys for full integration while keeping specific failure checks at the lowest layer that reliably catches them.

## 17. Diagnosing when HTTP succeeds yet side effects are wrong

Isolate systematically:

```mermaid
flowchart TD
    A["HTTP status/body right<br/>but DB/event wrong"] --> B{"Did request hit real service?"}
    B -->|No| C["Check mocks / web slice / bean overrides"]
    B -->|Yes| D{"Real transaction and DB?"}
    D -->|Unsure| E["Check @Transactional on test,<br/>datasource, migrations, proxies"]
    D -->|Yes| F{"Sync or async side effect?"}
    F -->|Sync| G["Compare enrollment + outbox by ID"]
    F -->|Async| H["Await event/job terminal signal,<br/>query DB/Kafka/HTTP stub"]
    C --> I["Fix right boundary, rerun"]
    E --> I
    G --> I
    H --> I
```

| Symptom | Likely cause | First check |
| --- | --- | --- |
| `201` yet no enrollment | Mocked service, uncommitted repository, wrong datasource | Real beans and JDBC query against same DB |
| Enrollment present, outbox empty | Outbox writer skipped, different transaction, deleted by publisher | Bean graph, request ID, publisher lifecycle |
| `409` yet two enrollments exist | Race condition or missing unique constraint | PostgreSQL migrations/constraints, concurrency test |
| `400` yet row count increased | Service called before validation or wrong event handling | Binding/filters, ID-scoped oracle |
| `403` yet data mutated | Security check after mutation or broken transaction | Security filters/method policy and DB before/after |
| Passes in IDE, fails in CI | Shared fixtures, Docker/ports, timing | IDs, context cache, container logs |
| JPA sees entity, independent SQL does not | Uncommitted/unflushed, shared persistence context | Transaction boundaries and flush timing |
| `202` yet test reads stale state | Async work incomplete | Poll state with timeout and handle terminal state |
| Outbox has event, Kafka does not | Publisher, serializer, topic, or broker failure | Kafka Testcontainers, producer logs, consumer probe |
| HTTP stub sees no request | Mocked adapter or wrong base URL | Client config / HTTP stub request journal |

When failures occur, first distinguish **application bugs**, **test/oracle bugs**, and **infrastructure bugs**. A test failing due to a missing foreign-key fixture does not prove enrollment logic is broken; conversely, a green test with a mocked repository does not prove PostgreSQL is right.

## 18. Practice exercise: designing assertions for five scenarios

A team owns an API:

```text
POST /api/enrollments
Request: learnerId, courseId
Response: 201 + id/status, 400, 403, or 409
Side effects:
  - INSERT enrollments
  - INSERT outbox_events (EnrollmentCreated)
  - Async publisher sends to Kafka
```

Currently, the team only has:

```java
@Test
void enroll() throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(validRequest))
        .andExpect(status().isCreated());
}
```

### Requirements

Design assertions for five scenarios:

1. Successful enrollment.
2. Resending request with same learner/course and a new request ID, per `409` contract.
3. Invalid JSON.
4. Learner lacks permission to enroll.
5. Outbox insert fails before commit; service must roll back.

### Answer hints

| Scenario | Response assertions | Side-effect assertions |
| --- | --- | --- |
| Success | `201`, ID, and `ACTIVE` | One enrollment for the ID pair; exactly one outbox event matching request/aggregate |
| Duplicate | `409` | Still only the original enrollment; zero events for second request ID |
| Invalid JSON | `400` | Zero enrollments for fixture; zero events for request |
| Forbidden | `403` | Before/after rows unchanged; zero new events |
| Outbox failure | Error code per contract | Zero committed enrollments and zero events for request |

In the success scenario, if granting access via Kafka is required, add a **messaging test** with a real broker and consumer probe; do not infer message delivery from the outbox row alone. If the API uses idempotent responses instead of `409`, update expected HTTP and side-effect invariants accordingly.

### Spotting insufficient assertions

Consider:

```sql
SELECT COUNT(*) FROM enrollments
WHERE learner_id = :learnerId AND course_id = :courseId;
```

If this query returns `1` after a rejected request, that **does not prove the request caused zero side effects**, because the row might already have existed before the request. Compare `BEFORE` and `AFTER` values, check events by `requestId`, and verify other fields did not change. That is why **no-change** assertions typically require more carefully designed oracles than happy paths.

### Self-assessment questions

1. Why is `201 Created` insufficient to prove an enrollment committed?
2. Does `verify(mockRepository).save(...)` test PostgreSQL transactions?
3. When should you read side effects via a query service, a repository, and `JdbcTemplate`?
4. Why do table-wide `COUNT(*)` queries make tests fragile against external data?
5. How can `@Transactional` on a `MockMvc` integration test produce a "false green"?
6. What fixtures must be prepared to test duplicate business keys without pre-creating the happy-path enrollment?
7. Does an outbox row prove a Kafka consumer received the message?
8. Why can checking "no event" immediately after `202 Accepted` be meaningless?
9. Which tables/states must a rollback failure test inspect?
10. How do you know an HTTP stub received a real request without mocking the HTTP client itself?

## 19. Checklist for reviewing an HTTP integration test

- [ ] Test explicitly states the **HTTP entry point** and side effects to prove.
- [ ] Response status, headers, and body are checked against the API contract.
- [ ] Controller, service, repository, and transaction manager in scope are real beans.
- [ ] Real PostgreSQL Testcontainers is used; not accidentally pointing to H2/local DB.
- [ ] Schema/constraints come from migrations matching deployment.
- [ ] Fixtures generate unique IDs and never insert the exact row the request must create.
- [ ] Correlation/request IDs are used when reconciling events or async effects.
- [ ] DB checks query by the scenario's business key/aggregate ID, never table-wide counts.
- [ ] Positive assertions verify content, count, and state.
- [ ] Negative assertions verify rejected requests produce no new side effects or unintended changes.
- [ ] Test transactions are not used in place of real service commit/rollback evidence.
- [ ] If using JPA, flushing and persistence-context caching are accounted for when reading results.
- [ ] For async side effects, tests wait for completion conditions with timeouts instead of `sleep`.
- [ ] Outbox, Kafka, and external HTTP are verified at **distinct boundaries**.
- [ ] Context caching and container lifecycles do not create order-dependent tests.
- [ ] CI actually executes the integration suite and preserves reports and failure logs.

## 20. Summary

**Reconciling side effects after an HTTP call** turns a status-code check into meaningful integration evidence: the request traverses real Spring MVC and services, repositories write accurate state, transactions commit or roll back per contract, and outbox/events are neither dropped nor duplicated. Choose independent oracles across services, repositories, and PostgreSQL matching your goal, use unique UUIDs and request IDs in fixtures, distinguish synchronous from asynchronous side effects, never mock the exact boundary under proof, and never let a test transaction mask commits. Combining JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, and clearly scoped assertions yields a trustworthy, CI-stable API–service–database–messaging test suite.
