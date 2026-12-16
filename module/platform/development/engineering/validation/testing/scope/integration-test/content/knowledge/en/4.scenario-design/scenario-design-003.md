# Validating Invalid Inputs at the Right Boundary

## 1. Invalid Input: Where Does the Failure Occur?

A system receives data from many sources: HTTP requests, message brokers, databases, files, or partner APIs. A single value that looks “wrong” can violate **different contracts**. A string that cannot be parsed into a UUID is a data formatting error at the adapter; a valid UUID pointing to a course closed for enrollment is a business error; two concurrent requests creating the same enrollment can trigger a unique constraint violation in the database.

In module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the goal of **integration testing** is to verify that components truly collaborate properly across APIs, services, databases, messaging, and external dependencies. Therefore, validating invalid inputs does not stop at seeing HTTP return `400`: you must also determine **who is responsible for rejecting the data, how errors are mapped, and whether the system leaves behind any side effects**.

An important design principle:

> **Place the check at the earliest boundary that has enough information and authority to conclude the data is invalid; then test the consequences at subsequent boundaries if the contract requires it.**

This principle does not mean checking only once. A critical invariant like “no duplicate enrollment” may require a user-friendly check in the service **and** a unique constraint in PostgreSQL to prevent race conditions.

### Learning Objectives

After this lesson, you can:

1. Classify invalid data into syntax, structure, business semantics, storage constraint, and external system contract errors.
2. Identify the boundary and component responsible for rejecting each error type.
3. Design tests verifying **responses, errors, data state, and side effects**.
4. Use JUnit, `MockMvc`, Spring TestContext, and Testcontainers to test real boundaries.
5. Create independent fixtures and test rollbacks, asynchronous branches, and concurrency scenarios stably in CI.

## 2. Running Example: Course Enrollment API

Suppose a learning platform provides the endpoint:

```http
POST /api/enrollments
Content-Type: application/json

{
  "learnerId": "11111111-1111-4111-8111-111111111111",
  "courseId": "22222222-2222-4222-8222-222222222222"
}
```

**Illustrative** contract of the system:

- Both `learnerId` and `courseId` are required and must be UUIDs.
- The authenticated user must have permission to enroll the corresponding learner.
- Both learner and course must exist; the course must still be open for enrollment.
- Each `(learnerId, courseId)` pair can be enrolled once.
- On a successful request, the API returns `201 Created`, creates an `ACTIVE` enrollment, and stores an `EnrollmentCreated` event in the outbox in the same transaction; the publisher emits the event after commit.
- On a rejected request, no new enrollment or outbox event may be created.

This is an assumed contract for learning test design, not a fixed rule for every API. For example, an idempotent API might return `200` or `204` for a repeated request instead of `409`. When implementing in production, use the actual contract.

The processing flow can be illustrated as follows:

```mermaid
flowchart TD
    Client["HTTP Client"] --> Auth["Security filter<br/>Authentication, authorization"]
    Auth --> Parse["HTTP adapter<br/>JSON parser + request binding"]
    Parse --> Bean["Bean Validation<br/>DTO constraints"]
    Bean --> UseCase["Application/domain<br/>Business conditions & invariants"]
    UseCase --> Repo["Repository adapter + transaction"]
    Repo --> Pg[("PostgreSQL<br/>FK, UNIQUE, NOT NULL")]
    UseCase --> Outbox["Outbox in same transaction"]
    Outbox --> Pg
    Pg --> Publisher["Post-commit publisher"]
    Publisher --> Kafka[("Kafka")]
    Kafka --> Consumer["Message consumer<br/>Schema + business validation"]
    Consumer --> External["HTTP client → Entitlement API"]
```

The diagram represents logical order of responsibility. In practice, Spring Security, body binding, and controller advice may handle errors at different points in the request lifecycle; tests must observe the actual behavior of the application's configuration.

## 3. Mapping “Invalid Input → Right Boundary”

| Data or Situation | Appropriate Detection Boundary | Example Response / Handling | Why Check Here? |
| --- | --- | --- | --- |
| Malformed JSON syntax, unparseable UUID | JSON parser / HTTP message converter | HTTP `400` | Request DTO cannot be constructed, so the service has no valid data to process. |
| Missing `learnerId` or `courseId` | DTO + Bean Validation (`@NotNull`) | HTTP `400` with field error details | Verifiable from request shape alone without touching the database. |
| Valid JSON body with unsupported media type | HTTP content negotiation | HTTP `415` for unsupported Content-Type | This is a protocol violation, not a business error. |
| Unauthenticated session / insufficient permission | Security adapter or contextual permission check | `401` / `403` per contract | Prevents the service from executing an unauthorized command. |
| Course exists but enrollment is closed | Application / domain service | Business error, e.g., `409` or `422` | Requires current business state to make the decision. |
| Valid UUID but course does not exist | Use case via repository | `404` or code per contract | DTO cannot infer entity existence. |
| Two requests create the same enrollment | Service **and** DB unique constraint | Error/idempotent response per contract, no duplicate row | A service-level check alone cannot prevent race conditions. |
| Message missing `eventId` or wrong version | Consumer ingress + schema validation | Quarantine/DLQ or retry per error classification | Messages bypass the HTTP adapter and need their own ack policy. |
| Partner server returns JSON violating schema | Outbound HTTP adapter | Map to dependency error, log/metric, retry if appropriate | Partner data violated the contract, not the client's request. |

### Distinguishing Syntax, Structure, and Semantics

**Syntax** is whether data can be read/decoded: JSON missing a brace, malformed UUID string. **Structure** covers fields, types, and local DTO constraints: required fields, length, pattern, value range. **Semantics** concerns what the data means in business state: whether the course accepts enrollments, whether the learner is eligible, or whether the enrollment already exists.

Do not turn every rule into a DTO annotation. For instance, `@NotNull` knows `courseId` is missing, but cannot determine if that course has seats left without reading business state. Conversely, do not load the entire service/database just to detect malformed JSON syntax.

## 4. Designing Tests with a “Rejection Contract”

Each negative scenario should be written in **Given–When–Then** form, including side effects:

```text
Given  A request with missing learnerId and well-formed courseId
When   Client POST /api/enrollments
Then   HTTP adapter rejects per contract (e.g., 400)
And    Error body identifies the learnerId field
And    Use case is not invoked
And    No new enrollment or outbox exists
```

For errors detected at the web adapter, `verifyNoInteractions(useCase)` is a useful assertion: it proves the request stopped at the right boundary. However, when the service is mocked, that test **does not prove database state**. If you want to prove “no record created,” write a separate API-to-database integration test with a real repository.

Design a matrix before writing code:

| Group | Given (fixture) | When (invalid input) | Then (observed) | Must Not Occur |
| --- | --- | --- | --- | --- |
| Parsing | Endpoint accepts JSON | JSON missing closing `}` | `400` (if contract specifies) | Do not invoke use case |
| Binding | Valid `courseId` | `learnerId: "abc"` | `400`, parse error | Do not write DB |
| DTO validation | Valid JSON body | Omit `courseId` | `400`, field error | Do not invoke use case |
| Authentication | Unauthenticated | POST valid body | `401` per security config | Do not leak internal data |
| Authorization | Account not allowed to enroll others | POST valid body | `403` per policy | Do not create enrollment |
| Domain rule | Course is closed | Valid UUIDs | Business error code per contract | No enrollment/outbox |
| Uniqueness | Enrollment already exists | POST existing ID pair | Error/idempotent per contract | No duplicate row/event |
| Concurrency | Not yet enrolled | Two concurrent requests with same pair | At most one enrollment | Do not break invariant |
| Message schema | Consumer running | Event missing required field | Classify message invalid, handle per policy | Do not call entitlement API |
| External response | HTTP stub returns invalid payload | Client calls partner API | Dependency contract error | Do not falsely mark entitlement granted |

A good check verifies the exact **order of effects**: invalid data should be stopped before unnecessary boundaries, while data passing an earlier boundary must be stopped at the boundary that has sufficient context.

## 5. HTTP Boundary: Testing Parser, Binding, and Bean Validation

### 5.1. DTO with Appropriate Constraints

Example with Spring MVC and Jakarta Bean Validation:

```java
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

public record CreateEnrollmentRequest(
    @NotNull UUID learnerId,
    @NotNull UUID courseId
) {}

@RestController
@RequestMapping("/api/enrollments")
class EnrollmentController {
    private final EnrollmentUseCase useCase;

    EnrollmentController(EnrollmentUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    ResponseEntity<EnrollmentResponse> create(
            @Valid @RequestBody CreateEnrollmentRequest request) {
        EnrollmentResult result = useCase.enroll(
            request.learnerId(), request.courseId());

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new EnrollmentResponse(result.id(), "ACTIVE"));
    }
}
```

This snippet is illustrative: `EnrollmentUseCase`, `EnrollmentResult`, and `EnrollmentResponse` are application-defined types; matching Spring MVC imports and response types are needed. `@NotNull` checks presence after binding, while `UUID` causes Jackson to reject unconvertible strings under default settings. The `spring-boot-starter-validation` dependency is required to enable Bean Validation in Spring Boot.

Avoid a common pitfall: `@NotBlank` is for character strings (e.g., `String code`), **not suitable for `UUID`**. If a field is primitive `int`, missing JSON fields can become `0`, so when you need to distinguish “missing” from numeric `0`, use a wrapper like `Integer` with `@NotNull` and `@Min` as appropriate.

### 5.2. Web-Scoped Unit Tests with `@WebMvcTest` and `MockMvc`

This test focuses on the HTTP ingress boundary without starting repositories or brokers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(EnrollmentController.class)
class EnrollmentWebValidationTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    EnrollmentUseCase useCase;

    @Test
    void missingCourseIdIsRejectedBeforeUseCase() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"11111111-1111-4111-8111-111111111111"}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }

    @Test
    void malformedUuidIsRejectedDuringHttpBinding() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId":"not-a-uuid",
                      "courseId":"22222222-2222-4222-8222-222222222222"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }

    @Test
    void brokenJsonIsRejectedByHttpMessageConverter() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"learnerId\":"))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }
}
```

The examples use Spring Framework 6.2+'s `@MockitoBean` API (typically in Spring Boot 3.4+); older Spring Boot versions may use `@MockBean`. `@WebMvcTest` with Spring Security enabled needs a valid identity or test security configuration so requests reach the controller; receiving `401/403` at the filter means the test has not yet exercised DTO validation.

To verify the **response body** matches the contract (stable error code, field path, client-usable message), add `jsonPath` matching the application's actual error format. Do not rely verbatim on default framework messages if localization or framework upgrades could change wording. If using RFC 9457 Problem Details, prefer asserting `status`, `type`, `title`, and stable custom error codes; extensions holding field errors are application conventions.

### 5.3. Testing Error Priority and Content Type

A request lacking authentication **and** having malformed JSON may be blocked by Spring Security before the parser runs. Do not expect `400` if the security contract requires `401`. When testing validation, supply a valid principal. When testing security, send a structurally valid request to verify the error occurs at the right layer.

With `Content-Type: text/plain` sent to a JSON-only endpoint, the result is typically `415 Unsupported Media Type`; do not lump everything into `400`. Similarly, unsupported HTTP methods may return `405`. Decide responses based on protocol and public API contract, then write corresponding assertions.

## 6. Business Boundary: Valid DTO but Command Must Be Rejected

Once UUIDs parse and required fields are present, whether enrollment is valid still depends on the current state of learner, course, permissions, and existing enrollments.

Example classification:

- `courseId` is a valid UUID but course not found: a “not found” business outcome, mapped to e.g. `404` per contract.
- Course has status `CLOSED`: rule forbids enrollment; mapped to `409` or `422` depending on API design.
- Enrollment already exists: reject with `409`, or treat repeated request as idempotent per design.
- User cannot enroll on behalf of learner: enforce authorization decision and avoid leaking details about unauthorized resources.

### Placing Conditions at the Right Layer

```mermaid
sequenceDiagram
    participant C as Client
    participant W as Web adapter
    participant S as Enrollment service
    participant R as Repository adapter
    participant D as PostgreSQL

    C->>W: POST with well-formed UUIDs
    W->>S: enroll(learnerId, courseId)
    S->>R: findCourse(courseId)
    R->>D: SELECT course
    D-->>R: course.status=CLOSED
    R-->>S: Course(CLOSED)
    S-->>W: EnrollmentClosedException
    W-->>C: Business error code per contract
    Note over S,D: No INSERT enrollment / outbox
```

In application tests, check the **business outcome** and repository interaction at the appropriate scope. In API-to-database integration tests, use a real database and verify no enrollment/outbox was committed. If you only mock the repository, you only prove the service's branch logic against assumed data.

**Do not use Bean Validation to enforce rules that require database state.** A custom validator querying the database from a DTO increases coupling, complicates transaction control, and hides race conditions. Rules needing time-varying business data generally fit better in the application/domain service, backed by database guarantees.

## 7. Database Boundary: Invariants Must Not Rely Solely on Pre-Write Checks

### 7.1. Why Is Checking `exists` Not Enough?

Suppose two requests concurrently call `existsByLearnerIdAndCourseId`:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant D as PostgreSQL
    A->>D: SELECT does enrollment exist?
    D-->>A: No
    B->>D: SELECT does enrollment exist?
    D-->>B: No
    A->>D: INSERT learnerId, courseId
    D-->>A: Commit succeeds
    B->>D: INSERT same ID pair
    D-->>B: UNIQUE violation
```

If the database lacks a unique constraint, both requests can create duplicate data. Therefore, the schema needs a unique constraint or synchronization mechanism matching the invariant:

```sql
ALTER TABLE enrollments
ADD CONSTRAINT uq_enrollments_learner_course
UNIQUE (learner_id, course_id);
```

The application must map constraint violations to a business outcome per contract, accounting for transaction rollback. Never expose raw SQL details or table names to the client. Concurrency tests should verify the **final state** without mandating which request wins.

### 7.2. Integration Test Example with PostgreSQL Testcontainers

The following test assumes the project already has controller, service, migrations, outbox, and two fixture tables `learners(id, email)` and `courses(id, code, status)`. It serves as a guiding example for applications with matching schemas:

```java
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class EnrollmentInvalidInputIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    UUID learnerId;
    UUID courseId;

    @BeforeEach
    void fixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "CLOSED");
    }

    @Test
    void closedCourseIsRejectedWithoutPersistenceSideEffects()
            throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"%s","courseId":"%s"}
                    """.formatted(learnerId, courseId)))
            .andExpect(status().isConflict());

        Integer enrollments = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId);

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
            )
            """,
            Integer.class, learnerId, courseId);

        assertThat(enrollments).isZero();
        assertThat(events).isZero();
    }
}
```

**Scope explanation:** `MockMvc` invokes the Spring MVC chain in-process without opening a real HTTP socket. `@SpringBootTest` boots the application context, while `PostgreSQLContainer` uses a real database engine. If the project enables security, create a test principal with proper permissions so requests are not blocked before reaching the service. If the application requires Kafka to boot the context, provide a test broker or dedicated configuration to isolate the publisher, while keeping the **outbox writer and database real** in this test.

**Limitation of the outbox assertion above:** querying by `aggregate_id` only detects events linked to an existing enrollment. If a bug wrote an orphaned outbox event before failing, that query would miss it. In a real project, design the outbox with `commandId`/`correlationId` or sufficient traceable payload data, and directly assert no event exists for the rejected request even when no enrollment exists. This illustrates why **choosing an oracle independent of the bug you want to catch** matters.

### 7.3. Testing Rollbacks and Transaction Independence

If a service writes the enrollment successfully but fails when writing the outbox, a proper transaction must roll back both. An integration test can inject a controlled failure at the outbox write point (e.g., via a schema constraint or test dependency), and then verify no enrollment exists after the request.

Do not place `@Transactional` across an entire API integration test just to roll back data if the goal is to prove commits. With `MockMvc` on the same thread, the test's transaction can wrap the business transaction and create false passes. With a real HTTP server running on another thread, the test's rollback will not necessarily roll back the request. Use a dedicated test database, unique fixture IDs, and controlled cleanup across related tables.

## 8. Messaging Boundary: Invalid Messages Differ from Invalid HTTP Requests

A message consumer has its **own input contract**, typically comprising topic, headers, key, schema/version, `eventId`, `aggregateId`, timestamp, and payload. Consumers can receive duplicated data, wrong versions, missing fields, or references to entities that do not yet exist due to asynchronous ordering.

Do not assume every invalid message should be retried:

| Case | Classification | Applicable Handling Approach |
| --- | --- | --- |
| Undecodable JSON, missing required field | Unrecoverable error if payload does not change | Log/record metric without sensitive data; route to DLQ/quarantine per policy. |
| Unsupported schema version | Contract compatibility error | Reject or route to a compatible handler. |
| Temporary DB connection loss | Recoverable infrastructure error | Bounded retry with backoff and monitoring. |
| Previously processed event | Normal duplicate scenario | Idempotency via `eventId`, no duplicate effect. |
| Dependent entity not yet present | Possible race / eventual consistency | Handle per ordering/retry policy; do not guess root cause from a single read. |

### Consumer Testing Model

```mermaid
flowchart LR
    Fixture["JUnit sends test event"] --> Kafka[("Kafka Testcontainer")]
    Kafka --> Consumer["Consumer + schema validation"]
    Consumer -->|Valid| Effect["Write state or call adapter"]
    Consumer -->|Unprocessable| DLQ["DLQ / quarantine per policy"]
    Consumer -->|Transient error| Retry["Bounded retry"]
```

For messaging integration tests:

1. **Given:** Kafka container, test topic, dedicated consumer group, and unique `eventId` fixture.
2. **When:** publish an event missing `eventId` or violating the schema.
3. **Then:** message is classified properly without creating business side effects; check DLQ/quarantine or status per policy.
4. **And:** subsequent valid events can still be processed; a poison message does not block processing indefinitely.

Because consumers run asynchronously, use Awaitility or an observation mechanism with finite timeouts to wait for **concrete conditions**. Avoid fixed `Thread.sleep` calls and do not treat “not seeing the event immediately” as proof of successful rejection. When verifying *no side effects*, rely on a reliable completion signal such as the record moving to DLQ or the offset/processing status being committed before asserting final state.

## 9. Partner HTTP Boundary: Invalid Partner Data Is Not a Client Error

A system may accept a valid enrollment command and then call an external HTTP API to grant access to learning materials. If the partner returns `200` but JSON lacks `accessId`, the fault lies in the **partner's response contract**, and the outbound adapter must handle it.

Tests should use the real HTTP client adapter alongside WireMock or an HTTP stub server to simulate:

| Stub Response from Partner | Assertions to Verify |
| --- | --- |
| `200` with schema-compliant JSON | DTO/adapter converts properly, updates grant status per contract. |
| `200` but JSON missing required field | Does not record grant as successful; produces diagnosable decode/validation error. |
| `400` due to internal client sending bad request | Review outbound request mapping; do not unconditionally retry permanent errors. |
| `429` or `503` | Bounded retry/backoff and fallback per policy, no infinite loops. |
| Timeout or connection drop | Enforce connect/read timeouts; maintain recoverable state or report error per contract. |

When a partner API returns invalid data, do not automatically return `400 Bad Request` to the original client because the client's request may be completely valid. Depending on synchronous/asynchronous architecture, the system can return an appropriate gateway/dependency error, or hold pending state and retry per policy. What matters is **never falsely reporting success** and classifying the root cause accurately.

Stub-based tests verify that the outbound adapter sends the exact URL, headers, authentication, and body, as well as interprets responses properly. They do not prove the real-world partner server obeys the contract: add contract tests or controlled smoke tests during real integration.

## 10. Commonly Confused Scenario Pairs and How to Write Assertions

### Pair 1: “Malformed ID Field” vs. “Nonexistent ID”

- **Malformed:** `"courseId":"XYZ"` cannot convert to a UUID; the HTTP binding boundary must reject it and the service must not be invoked.
- **Well-formed but nonexistent:** Valid UUID passes into the service; repository returns not found, service converts it to a business error per contract.

Do not combine both into one negative test named “invalid ID.” The two cases are detected at different boundaries and need distinct assertions.

### Pair 2: “Duplicate Enrollment” vs. “Two Concurrent Requests”

- **Sequential duplicate:** create an enrollment first, resend the same ID pair, and check the agreed idempotent/`409` behavior; record and event counts must not increase.
- **Concurrent:** launch two commands via a barrier or controlled synchronization; verify **at most one** enrollment for the pair and appropriate response statuses. Do not mandate which specific request wins and do not use sleep to coordinate.

### Pair 3: “No Side Effects” vs. “Proper Rollback”

- **Rejected before write:** no changes because the command never entered the service or was stopped before persistence.
- **Proper rollback:** the command may have executed INSERTs, yet the transaction failed before commit; inspect the database after the transaction ends to ensure **no data remains**.

Both look identical in the database afterward, but verifying rollback requires fault injection at the right point and a real transaction.

### Pair 4: “Invalid Message” vs. “Temporarily Unavailable Dependency”

- Undecodable schema: retrying the same payload usually cannot fix the error; classify as non-retryable.
- Temporarily unavailable database/HTTP service: can be retried with limits, ensuring idempotency and no double effects.

In tests, observe attempt counts, DLQ routing policy, progress of subsequent messages, and final state.

## 11. Designing Fixtures and CI-Stable Tests

Invalid inputs often trigger multiple branches. To keep the test suite reliable:

1. **Every scenario has self-contained fixtures.** A `CLOSED` course must be explicitly created, never relying on a prior test having altered its status.
2. **Distinguish valid data at preceding layers.** To test domain rules, send syntactically valid JSON, valid types, and an authorized principal. To test DB constraints, pass API/service validations first.
3. **Generate unique IDs per test.** Use UUIDs or independent namespaces; for Kafka, use dedicated `eventId`, consumer groups, and correlation IDs.
4. **Verify final state at the real data source.** When the contract forbids DB writes, query enrollments, outbox, and related tables after the request via JDBC/repository rather than looking only at status codes.
5. **Avoid clock and execution-order dependencies.** For expiry-based business rules, use a controllable `Clock`; for async processing, use condition waiting with timeouts.
6. **Do not let test transactions mask production transactions.** Especially in API-to-DB integration tests, separate fixture setup, use-case commit, and cleanup.
7. **Manage context/container lifecycles.** Spring TestContext caches application contexts; ensure datasources never point to stopped containers. Run PostgreSQL/Kafka via Testcontainers on Docker-capable runners with sufficient resources.
8. **Keep error responses safe.** Assert stable error codes and `field path`; do not expose stack traces, SQL, secrets, or details about unauthorized resources to clients.

### Checklist When Reviewing a Negative Integration Test

| Question | Sign of a Passing-Quality Test |
| --- | --- |
| Which contract does the invalid data violate? | Test name and Given/When accurately reflect syntax, structure, business, or infrastructure layer. |
| Which boundary should detect it? | Test runs the target component for real; mocks/stubs sit outside that boundary. |
| Why was the request rejected? | Asserts contract-defined error/status code, not merely “not `2xx`.” |
| Did it mutate the system? | Checks enrollment, outbox, consumer effects, or outbound HTTP calls as needed. |
| Does it handle concurrency and retries? | Correct final state, idempotent events, bounded retries. |
| Is it reproducible in CI? | Independent fixtures, deterministic containers, bounded timeouts, clear failure logs. |

## 12. Practice Exercise in Scenario Design

Design a negative test suite for the hypothetical system in section 2. Requirement: for each case, specify **boundary, fixture, tooling, and oracle**:

| Case | Priority Boundary | Suggested Tooling | Minimum Assertion |
| --- | --- | --- | --- |
| Missing `courseId` | HTTP Bean Validation | `@WebMvcTest`, `MockMvc` | `400`, service not invoked |
| Malformed `courseId` | HTTP binding | `MockMvc` | `400`, does not enter use case |
| `CLOSED` course | Service ↔ PostgreSQL | `@SpringBootTest`, Testcontainers | Business error code, no enrollment/outbox |
| Duplicate enrollment | Service + DB unique constraint | PostgreSQL Testcontainers | No duplicate record/event created |
| Outbox write fails mid-transaction | Transaction boundary | Spring TestContext + fault injection | Both enrollment/outbox rolled back |
| Message missing `eventId` | Kafka consumer ingress | Kafka Testcontainers | DLQ/handling per policy, no side effects |
| Partner API returns JSON missing `accessId` | Outbound HTTP adapter | WireMock/HTTP stub | Grant not reported as successful |

**Extension challenge:** With a valid `courseId` that does not exist in the DB, why cannot `@NotNull` or `@Pattern` alone determine the outcome? Write one `@WebMvcTest` for malformed UUID format and one API-to-DB test for a valid but nonexistent UUID; compare the observable behavior at both boundaries.

## 13. Summary

Validating invalid inputs at the right boundary avoids invoking unnecessary components, narrows fault localization, and protects data consistency. HTTP parsers and Bean Validation guard the request intake contract; application/domain logic guards business rules; the database guards invariants under concurrent requests; consumers and outbound adapters guard contracts with messaging and external systems. **Reliable integration tests must prove the boundary actually works, errors are mapped accurately, and no contract-violating side effects occur.** Use JUnit, Spring TestContext, Testcontainers, isolated fixtures, and transaction control so this evidence repeats stably in CI.
