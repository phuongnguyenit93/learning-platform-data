# Relationship Between Business Behavior, Adapters, and Infrastructure

## 1. Why Distinguish These Three Layers in Integration Testing?

In a real-world system, users do not invoke a business function directly and receive an immediate result. A request typically passes through HTTP, authentication, data conversion, services, transactions, databases, and sometimes a message broker or partner APIs. A handler function that works correctly in isolation can still produce wrong outcomes if these components do not collaborate properly.

**Integration testing** verifies real interaction boundaries between chosen components. To design meaningful tests, you must first separate:

| Layer | Question to Answer | Example in a Learning Platform |
| --- | --- | --- |
| **Business behavior** | What must the system do, by what rules, and what outcome is observable? | A learner may enroll only once in the same course. |
| **Adapter** | Through which protocol, format, or API do requests enter/leave the system? | REST controller accepts JSON; repository adapter writes data; message publisher emits events. |
| **Infrastructure** | Which technical platform executes and persists the interaction? | PostgreSQL, Kafka, HTTP client, network connection, transaction manager. |

These three concepts are tightly related yet not identical. The rule "no duplicate enrollment" is a business behavior; returning HTTP `409 Conflict` is how the HTTP adapter expresses that failure; a unique constraint in PostgreSQL is a consistency safeguard at the storage layer. **A good test must verify behavior across the appropriate boundary**, while explicitly stating which parts have been verified.

### Learning Objectives

After this lesson, you will be able to:

1. Trace a use case's path from entry point through business outcome, adapters, and infrastructure.
2. Distinguish testing pure business rules from testing interactions at boundaries.
3. Determine which components must run for real and which dependencies can be replaced in each type of integration test.
4. Write a Spring Boot test using JUnit, Spring TestContext, and Testcontainers that verifies both API responses and persisted data state.
5. Recognize bugs arising from transactions, messaging, fixtures, and data isolation in CI.

## 2. Using a Business Behavior to Read the Architecture

Consider the **enroll learner in course** feature with an example contract:

- Input: `POST /api/enrollments` containing `learnerId` and `courseId`.
- Preconditions: the learner and course exist, and the course is open for enrollment.
- Rule: a `(learnerId, courseId)` pair cannot be enrolled twice.
- Success outcome: create an enrollment in `ACTIVE` status, return `201 Created`, and write an `EnrollmentCreated` event to the outbox for later publication.
- Duplicate enrollment failure outcome: create no new record/event, return `409 Conflict`.

The HTTP codes and table names here are an **illustrative contract** for the lesson, not mandatory rules for every system. When applying to a real project, use your actual API contract, schema, and event names.

Key point: "returning 201" by itself does not prove enrollment succeeded. A controller could return `201` while the transaction rolled back, the record had invalid foreign keys, or the event was never saved. Conversely, a test that only inspects database rows may miss the HTTP adapter returning the wrong status or failing to validate requests.

## 3. Relationship Between Use Cases, Ports, Adapters, and Infrastructure

Under the *ports and adapters* organization (hexagonal architecture), the core owns business policies; adapters translate data and calls across technical boundaries. This logical layering is helpful even if a project does not strictly follow hexagonal architecture.

```mermaid
flowchart LR
    Client["Client / learner app"]
    Controller["Inbound adapter: REST controller"]
    UseCase["Application service: EnrollLearner"]
    Domain["Domain: enrollment rules"]
    RepoPort["Port: EnrollmentRepository"]
    EventPort["Port: EventOutbox"]
    RepoAdapter["Outbound adapter: JDBC / JPA"]
    OutboxAdapter["Outbound adapter: outbox writer"]
    DB[("PostgreSQL")]
    Publisher["Outbox publisher"]
    Broker[("Kafka / message broker")]

    Client -->|HTTP + JSON| Controller
    Controller -->|Command| UseCase
    UseCase --> Domain
    UseCase --> RepoPort
    UseCase --> EventPort
    RepoPort --> RepoAdapter
    EventPort --> OutboxAdapter
    RepoAdapter --> DB
    OutboxAdapter --> DB
    DB -->|committed outbox| Publisher
    Publisher --> Broker
```

**Business behavior** is the pass/fail standard across the diagram. **Adapters** govern how the system receives commands, maps errors, converts data types, reads/writes storage, and emits messages. **Infrastructure** supplies concrete guarantees such as data constraints, commit/rollback, write ordering, broker availability, and network communication.

Do not assign full responsibility for a behavior to a single adapter. For example:

- The controller validates JSON shape and translates business errors into HTTP statuses; it is not the sole place defining what constitutes a valid enrollment.
- The application service orchestrates precondition checks and transactions; the domain expresses business invariants.
- The repository adapter translates persistence operations into SQL/JPA; the database enforces constraints under concurrent races where service-level checks alone fall short.
- The outbox adapter writes the intent to emit an event within the **same transaction** as the enrollment; the publisher sends the event to the broker after commit.

A *port* is the communication contract the business core depends on; an *adapter* is the technical implementation of that contract. If PostgreSQL is swapped for another storage technology, the meaning of "enroll once" stays intact even as the adapter changes.

### One Behavior Can Have Multiple Inbound Adapters

Besides the REST API, an admin job or message consumer might invoke the same enrollment use case. Those paths should enforce business invariants uniformly. Therefore, domain/application tests verify the **shared rules**, while adapter tests verify **how each inbound/outbound path enforces them**.

For instance, a missing `courseId` may be blocked by REST adapter validation returning `400`; structurally valid data referencing a nonexistent course must be handled by the use case per business rules. These two error classes need testing at different boundaries.

## 4. Tracing a Business Flow Across Boundaries

### Success Flow

```mermaid
sequenceDiagram
    participant U as API client
    participant H as HTTP adapter
    participant S as Enrollment service
    participant P as PostgreSQL
    participant W as Outbox publisher
    participant K as Message broker

    U->>H: POST /api/enrollments
    H->>S: enroll(learnerId, courseId)
    S->>P: BEGIN + check data
    S->>P: INSERT enrollment
    S->>P: INSERT outbox event
    S->>P: COMMIT
    S-->>H: Enrollment(ACTIVE)
    H-->>U: 201 Created
    Note over P,W: Publisher processes after commit
    W->>P: Poll unpublished events
    W->>K: Publish EnrollmentCreated
    K-->>W: Acknowledge
```

The flow above has **two distinct observation points**:

1. When HTTP returns `201`, a synchronous test can require that both the enrollment and outbox row have committed in PostgreSQL.
2. Afterward, a messaging integration test can wait for the broker to receive the right event and verify replay handling if needed.

Do not write an assertion like "Kafka received it immediately when HTTP returned" if the system uses an asynchronous publisher. Such a test becomes dependent on execution speed and prone to *flakiness*.

### Duplicate Enrollment Flow

Two requests for the same learner/course pair may arrive nearly simultaneously. Checking `existsByLearnerIdAndCourseId` in the application service helps produce clear feedback, yet alone cannot eliminate race conditions: both requests may observe "not yet present." A database unique constraint is a necessary safeguard, for example:

```sql
ALTER TABLE enrollments
  ADD CONSTRAINT uq_enrollment_learner_course
  UNIQUE (learner_id, course_id);
```

Adapters/services must map unique constraint violations to the appropriate business outcome. One integration test can verify sequential duplicate enrollment; a separate concurrency test can check that two simultaneous commands create only **one** record. Concurrency tests must use controlled synchronization and verify final state, never relying on `Thread.sleep`.

## 5. Choosing the Right Scope for Each Integration Test

"Integration test" does not mean always booting the entire system. Test scope is determined by the **interaction boundary that needs proving**.

| Test Level | Components Running for Real | Example Questions to Answer |
| --- | --- | --- |
| Business unit test | Pure domain/service, collaborators replaced cleanly | By what rule is a duplicate enrollment rejected? |
| Web adapter test | Controller, validation, JSON mapping; use case usually mocked | Does bad request return `400` or `500`? Are DTOs converted right? |
| Persistence integration test | Repository adapter, migrations, real PostgreSQL in container | Are entity mappings, SQL, unique constraints, and transactions right? |
| API-to-database integration test | Spring context, HTTP adapter (MockMvc), service, repository, PostgreSQL | Does calling the API actually commit the expected data and outbox? |
| Messaging integration test | Publisher/consumer, serializer, test broker, related adapters | Are events serialized right, published/consumed, and safe on duplicates? |
| External HTTP adapter test | Real HTTP client with controllable HTTP stub/server | Are timeouts, error codes, and partner JSON interpreted right? |
| End-to-end test | Multiple services deployed in a shared environment | Does a user scenario work across services? |

`@WebMvcTest` is particularly well suited for testing the MVC boundary, though mocking the service leaves database operations unproven. `@DataJpaTest` fits persistence, yet does not prove the HTTP contract. `@SpringBootTest` with a Testcontainers database checks more junctions at the cost of heavier execution and needing clear fixtures.

An effective design habit is to write the assertion statement first: "When the API receives two duplicate enrollment commands, the system must return `409` on the second and still have only one enrollment and one outbox event." Only then choose the test scope sufficient to prove that statement.

## 6. Hands-On: JUnit + Spring TestContext + Testcontainers

The following example uses **JUnit 5**, `@SpringBootTest`, `@AutoConfigureMockMvc`, and **PostgreSQL Testcontainers**. Assume the project has `POST /api/enrollments`, a schema with `learners`, `courses`, `enrollments`, `outbox_events`, and migrations applied by Spring Boot on context creation. If your project uses different table/field names, adapt the SQL queries and assertions to the real contract.

Typical test dependencies needed: `spring-boot-starter-test`, `spring-boot-testcontainers` (if using Spring Boot's integration), `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql`, and the PostgreSQL JDBC driver. The example below uses `@DynamicPropertySource`, so `@ServiceConnection` is not required.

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
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class EnrollmentFlowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void createFixture() {
        // Each test owns its own data, independent of execution order.
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test"
        );
        jdbc.update(
            "INSERT INTO courses (id, code) VALUES (?, ?)",
            courseId, "course-" + courseId
        );
    }

    @Test
    void apiCreatesEnrollmentAndOutboxEvent() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        UUID enrollmentId = jdbc.queryForObject(
            """
            SELECT id FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            UUID.class, learnerId, courseId
        );
        assertThat(enrollmentId).isNotNull();

        String persistedStatus = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId
        );
        assertThat(persistedStatus).isEqualTo("ACTIVE");

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId
        );
        assertThat(eventCount).isEqualTo(1);
    }

    @Test
    void duplicateEnrollmentReturnsConflictWithoutNewData() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isConflict());

        Integer enrollmentCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(enrollmentCount).isEqualTo(1);

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
            )
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, learnerId, courseId
        );
        assertThat(eventCount).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

### What Is Actually Tested?

- `MockMvc` routes the request through Spring MVC's processing chain (routing, binding, validation, controller) without opening an HTTP socket. This is an **in-process** HTTP adapter test, not a real network test.
- `@SpringBootTest` builds the application context, injects real beans, and applies Spring TestContext configuration.
- `PostgreSQLContainer` supplies a real PostgreSQL engine; `@DynamicPropertySource` points the application's datasource to the container.
- `JdbcTemplate` inspects persisted state via a read connection independent of the HTTP call; assertions force the test to observe infrastructure outcomes rather than trusting the response alone.
- Fixtures use distinct UUIDs per test, avoiding unique key collisions and minimizing execution-order sensitivity.

**Limitations of the example:** this is a template to adapt to your application; it assumes the endpoint, response, and schema described above exist. It does not yet prove that the outbox event reached Kafka, nor does it check every payload attribute. Writing one outbox row only proves the intent to emit an event was persisted.

### Which Assertions Should Be Added?

For a production system, also check `status = 'ACTIVE'`, foreign keys, timestamps per contract requirements, event payload contents (event ID, enrollment ID, version), and **no** extra event after a rejected operation. If zero lost events is a core requirement, add a test simulating an exception after writing the enrollment but before commit to verify both enrollment and outbox roll back.

Avoid putting `@Transactional` on the entire API integration test class solely to auto-roll back fixtures. When the test and request execute synchronously on the same thread, the test's transaction can interfere with the application's transaction and produce "false greens." When requests run on another thread or through a real server, the test's transaction does not necessarily roll back application data either. Use a dedicated test database/container, uniquely identified fixtures, controlled cleanup, or schema isolation.

## 7. Database, Messaging, and External Dependencies: One Piece of Evidence per Boundary

### 7.1. Database: Verifying Real Engine Guarantees

Bugs that only surface against a real database include incompatible data types, PostgreSQL-specific SQL, missing migration indexes/constraints, deadlocks, flush ordering, and commit timing. Replacing PostgreSQL with H2 can erase evidence of those differences. For persistence tests, running the same database engine as production is the more reliable choice.

Three high-priority scenarios:

1. **Successful commit:** enrollment has accurate data and one outbox record exists.
2. **Unique constraint violation:** operation is rejected per contract, with no duplicate row created.
3. **Rollback:** when writing the outbox fails in the same transaction, the enrollment does not commit on its own.

To verify consistency under concurrency, run two independent requests with a coordinated starting point and check the final row count. Do not predetermine which request wins; what matters is that the data invariant holds.

### 7.2. Messaging: Verifying Transport and Processing Semantics

In the outbox model, testing the message publisher is a separate test from API-to-database testing. A publisher test can start PostgreSQL together with a Kafka broker via Testcontainers, run the real publisher, and receive messages using a test consumer.

```mermaid
flowchart LR
    O[("Committed outbox")] --> P["Publisher adapter"]
    P --> K[("Kafka Testcontainer")]
    K --> C["Test consumer"]
    C --> A["Assertions: key, schema, payload, handle count"]
```

A typical scenario:

- **Given:** outbox contains `EnrollmentCreated` with a fixed `eventId`.
- **When:** publisher polls outbox and sends through the broker.
- **Then:** consumer receives the right topic/key/payload; outbox status transitions per policy after acknowledgement.

Because the publisher runs asynchronously, use a bounded waiting mechanism such as Awaitility (waiting until a condition becomes true) with an explicit timeout and helpful failure message. Never use `Thread.sleep(2000)` as a success criterion.

**Note on consistency:** the database transaction and Kafka publish usually do not belong to a single atomic transaction. Outbox prevents losing the intent to emit an event, yet retries can cause **duplicate delivery**. Consumers should implement idempotency by event ID; tests should prove exactly-once business effect when the same event arrives twice, rather than assuming the broker always delivers exactly once.

### 7.3. External HTTP Dependencies: Keep the Real Adapter, Simulate the Partner

For example, after enrollment, the system calls an external API to grant access to course materials. You can run the real HTTP client adapter while replacing the partner server with WireMock or an HTTP mock server to control responses:

| Partner Response | What the Adapter Test Should Observe |
| --- | --- |
| `200` with valid JSON | Response deserializes accurately into internal objects. |
| `404` or `409` | Error is classified per contract; not all errors turned into `500`. |
| `429` or `503` | Retry/backoff follows policy, with bounded attempts. |
| Timeout or dropped connection | Does not hang indefinitely; applies timeout and appropriate error path. |
| Malformed schema JSON | Reports decoding failure and logs useful diagnostic signals. |

HTTP stubs verify request URLs, headers, authentication, body, and error handling over loopback without depending on external service availability. They **do not prove** the real partner system honors the contract; use contract tests or a few smoke tests in an integration environment to validate that assumption.

## 8. Designing Tests from Observable Outcomes

Before writing code, build a table linking behavior to boundaries and oracles (criteria for determining pass/fail):

| Scenario | Behavior to Guarantee | Primary Boundaries | Key Assertions |
| --- | --- | --- | --- |
| Valid enrollment | Creates exactly one enrollment | REST → service → PostgreSQL | `201`, `ACTIVE` row, one outbox event |
| Duplicate enrollment | Creates no duplicate | Domain/service → DB constraint → REST | `409`, still one row, no new event |
| Nonexistent course | Rejects invalid enrollment | Service ↔ DB ↔ HTTP adapter | Error code per contract, no new row |
| Outbox write fails | Does not commit half a business op | Transaction manager ↔ PostgreSQL | Both enrollment and outbox roll back |
| Broker temporarily unavailable | Event is not lost | Publisher ↔ broker ↔ outbox | Event remains retriable once broker recovers |
| Consumer receives duplicate event | Effect is not applied twice | Consumer ↔ database | Only one business effect exists |
| Partner API times out | System reacts per policy | HTTP client ↔ stub server | Timeout, retry/fallback, and final state accurate |

An assertion checking only HTTP status shows **how the adapter responds**, yet does not prove the data and business effect are right. Conversely, checking only the database does not prove the client receives the right HTTP code, payload, or schema. Base assertions on outcomes the system actually commits to, not merely how many times a mock was called.

## 9. Fixtures, Transactions, and Data Isolation for Stable CI Runs

In integration testing, stability comes from controlled boundaries and data:

1. **Minimal, purposeful fixtures.** Create only the learner, course, and state required for the scenario. Prefer factories/builders or explicit SQL; avoid relying on implicit pre-existing database rows.
2. **Per-test isolated data.** Use random IDs or unique namespaces; every verification query should filter by the newly created IDs. If cleaning up, delete in foreign-key order and only on a dedicated test database.
3. **Production-aligned transactions.** Read post-commit on a separate connection when proving durable data; do not let the test suite's transaction mask real commit/rollback behavior.
4. **Bounded external dependencies.** Containers use pinned image versions matching production; timeouts and retries must be predictable. Stub services outside the boundary under test.
5. **Condition-based asynchrony.** Use Awaitility, latches, or event observers with timeouts; avoid fixed delays or lucky timing sequences.
6. **Intentional parallelism.** Avoid sharing one dataset or consumer group when tests run in parallel; separate topics, group IDs, schemas, or containers depending on the goal.
7. **Easy failure diagnosis.** Log request IDs, entity IDs, root exceptions, container logs, and related records (without leaking secrets). Assert with messages showing expected vs. actual state.

With Spring TestContext, the application context can be cached and reused across test classes. Ensure container lifecycles and datasource configurations match that reuse; avoid caching a context pointing to a stopped container. In CI, Docker must be available with sufficient resources; Testcontainers-based tests cannot be considered verified if the pipeline cannot launch containers.

### Signs a Test Is Checking the Wrong Layer

- Mocking `EnrollmentRepository` in a test named "API-to-DB integration": the test never touches a real database.
- Asserting `verify(eventPublisher).publish(...)` and concluding Kafka received it: mock calls do not verify serialization, the broker, or consumers.
- Seeing `201` and concluding commit occurred: a response alone does not prove storage state.
- Using `Thread.sleep` to await events: CI latency makes the test flaky.
- Having multiple tests mutate one default fixture set: execution order or parallelism alters outcomes.
- Using `@Transactional` to roll back all API tests without accounting for differences between test and application transactions.

## 10. Process for Applying to Another Feature

When moving from enrollment to payments, order creation, or learning progress updates, apply the same analysis:

1. **Write the business outcome first:** preconditions, invariants, final state, and user-meaningful errors.
2. **Map the junctions:** inbound adapters, application/domain, outbound adapters, database, broker, and external systems.
3. **Pick boundaries needing evidence:** which components must run for real to catch target bugs?
4. **Prepare fixtures and oracles:** create independent inputs; verify both responses and committed effects where appropriate.
5. **Exercise failure and concurrency paths:** rollbacks, duplicates, timeouts, retries, idempotency, rather than running only the happy path.
6. **Run under CI conditions:** container versions, isolation, timeouts, and reproducible diagnostic info.

The essence of integration test design is keeping **business behavior as the success criterion**, treating **adapters as execution and mapping paths**, and verifying **real infrastructure guarantees** at the right boundaries. Only when these three pieces are linked by observable assertions can a test catch integration bugs that unit tests or collaborator-mocked tests miss.
