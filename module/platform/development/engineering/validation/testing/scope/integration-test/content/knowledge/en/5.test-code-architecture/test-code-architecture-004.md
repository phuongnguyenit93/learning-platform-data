# Avoiding Shortcuts Across Multiple Layers That Skip the Boundary Under Test

## 1. The Problem: The Test Passes While the Real Flow Is Broken

In a Spring Boot system, the same business behavior can be triggered in several ways: calling a service method directly, calling a REST controller via `MockMvc`, sending HTTP over an open port, writing directly to the database, or publishing a message through Kafka. Those paths **do not traverse the same set of components**. Consequently, they provide different evidence.

Suppose a test calls `enrollmentService.enroll(...)` and asserts a record was created. It may prove the service works with the repository; however, the test did not pass through **HTTP routing, security filters, JSON binding, Bean Validation, exception handlers, or response serialization**. If the controller mistakenly maps `409` to `500`, the test calling the service directly still passes.

Conversely, a test calling `controller.create(...)` as a plain Java method can bypass all Spring MVC behavior. Such a test might not even catch a request with a wrong `Content-Type` or a mistyped JSON field. “Taking a shortcut” across a layer is valid when that layer is **outside the test objective**; it becomes a test code architecture defect when we claim to verify a boundary that the test call never actually traverses.

This lesson belongs to the **Test Code Architecture** chapter in the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module on designing integration tests across APIs, services, databases, messaging, and external dependencies. The focus is on using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so tests prove the real interactions occurring in production.

### Learning Objectives

After this lesson, you will be able to:

1. Trace and verify the **execution path** of an integration test against the production flow.
2. Recognize tests that take shortcuts, place mocks in the wrong spot, or assert too narrowly and thereby skip the boundary under test.
3. Choose the appropriate entry point: HTTP/`MockMvc`, service, repository adapter, Kafka, or outbound HTTP client.
4. Design tests using Spring TestContext, PostgreSQL Testcontainers, and multi-output assertions to verify the API-to-database flow.
5. Separate data setup/teardown from the **primary action** of a test; control transactions, asynchronous messaging, and parallel execution in CI.

## 2. What Does “Boundary Under Test” Mean?

An **integration boundary** is where two components coordinate via a contract that can be broken: DTO ↔ controller, controller ↔ service, service ↔ persistence adapter, adapter ↔ PostgreSQL, publisher ↔ Kafka, consumer ↔ partner HTTP API.

Consider a **learner enrollment** use case in a learning platform:

- A client sends `POST /api/enrollments` with `learnerId` and `courseId`.
- Security and Spring MVC process the request; `EnrollmentController` constructs a command for `EnrollmentService`.
- The service validates learner/course eligibility, prevents duplicate enrollments, and opens a transaction as designed.
- The repository writes an enrollment in `ACTIVE` status to PostgreSQL; the outbox writer writes `EnrollmentCreated` in the same transaction.
- After commit, a publisher sends the event to Kafka; a consumer receives it, handles idempotency, and calls the external HTTP API to grant learning access.

```mermaid
flowchart LR
    C["Client"] --> F["Security / filter"]
    F --> W["REST routing + JSON binding"]
    W --> S["Enrollment service"]
    S --> R["Repository adapter"]
    R --> DB[("PostgreSQL")]
    S --> O["Outbox writer"]
    O --> DB
    DB --> P["Outbox publisher"]
    P --> K[("Kafka")]
    K --> H["Consumer"]
    H --> X["External HTTP adapter"]
    X --> E["Partner"]
```

Each arrow can be an independent point of failure: validation not running, mismatched data type conversion, transaction failing to cover the outbox, malformed event schemas, or missing HTTP client timeouts.

### Test Scope Is the Set of Nodes and Edges Actually Activated

If a test only runs `S → R → PostgreSQL`, it **does not** test the `Client → Security → REST` edge. If the producer is mocked, the test also does not verify whether messages reach the broker. Therefore, tests must be named and described according to **what actually runs**, not the feature the author wishes were tested.

| Claim to Prove | Required Entry Point | Parts That Must Run Real | Shortcut That Destroys Evidence |
| --- | --- | --- | --- |
| API accepts JSON and maps errors properly | `MockMvc` or HTTP client | MVC routing, binding, validation, advice; security if in scope | Calling controller or service methods directly |
| Use case orchestrates and persists data properly | Service or API | Service, repository adapter, real DB | Mocking repository and claiming “committed” |
| API commits enrollment | `MockMvc` or HTTP socket | MVC, service, transaction, persistence, real DB | Inserting rows directly into DB and treating it as API behavior |
| Schema/migrations and unique constraints work | Repository/SQL driver in test | Real PostgreSQL with migrations | Replacing PostgreSQL with a mocked repository |
| Publisher actually sends events | Trigger publisher/outbox | Serializer, broker, and real publish path | `verify(mockPublisher).send(...)` |
| Consumer actually receives/decodes messages | Publish message to broker | Broker, deserializer, listener, handler | Calling `consumer.handle(event)` directly and calling it a Kafka test |
| HTTP adapter interprets partner errors | Call HTTP client adapter | Real HTTP client and socket-backed stub server | Mocking the HTTP client itself and asserting fake values |

Note: calling a service directly is **not wrong** when the test's name and goal are `service-to-database integration`; the flaw is using that result to conclude an unexercised API or messaging path works.

## 3. Four Common Types of “Shortcuts”

### 3.1. Skipping the HTTP Adapter

For example, a test named `createEnrollmentApiReturns201` only does:

```java
// Wrong scope if the goal is testing the API:
EnrollmentResult result = enrollmentService.enroll(learnerId, courseId);
assertThat(result.status()).isEqualTo(ACTIVE);
```

This call bypasses route mapping, content negotiation, HTTP authentication/authorization, deserialization, Bean Validation, `@ControllerAdvice`, and the returned JSON body. An API can return `500` due to broken exception mapping even while the service returns the right result.

If the goal is the REST contract, trigger the web boundary:

```java
// Illustrative primary action; assumes valid MockMvc and request fixture.
mvc.perform(post("/api/enrollments")
        .contentType(MediaType.APPLICATION_JSON)
        .content(requestJson))
    .andExpect(status().isCreated())
    .andExpect(jsonPath("$.status").value("ACTIVE"));
```

`MockMvc` runs Spring MVC components **in-process**, without opening a real HTTP socket. To verify network ports, embedded server settings, servlet container configuration, or real HTTP clients, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an appropriate HTTP client. Which option to pick depends on the exact boundary to prove.

### 3.2. Skipping the Application Service by Calling the Repository

```java
// Wrong scope if the goal is testing enrollment business rules via API:
enrollmentRepository.save(new Enrollment(learnerId, courseId, ACTIVE));
assertThat(enrollmentRepository.count()).isEqualTo(1);
```

The snippet above may check mapping/persistence, but fails to verify service rules: whether the course is still open, whether an enrollment already exists, whether the transaction writes the outbox concurrently, or how duplicates translate into `409`.

**Distinguish three roles of database access in tests:**

- `Arrange`: using JDBC/SQL to prepare learners, courses, and fixtures is valid; this is not the business action under test.
- `Assert`: using a separate query to read final state is also valid; it serves as an independent oracle to detect defects.
- `Act`: if the claim is “enrollment API”, the request must go through the API; never use `INSERT`/`save()` in place of the enrollment action and declare the API works.

### 3.3. Mocking Away the Infrastructure Boundary

```java
// This test only proves the service requests a save; it does not prove persistence.
when(repository.save(any())).thenReturn(savedEnrollment);
EnrollmentResult result = service.enroll(learnerId, courseId);
verify(repository).save(any());
```

Mockito is helpful for testing algorithms and orchestration without pulling in infrastructure. However, when the target is JPA mappings, SQL, unique constraints, foreign keys, or commit/rollback behavior, repositories need a **real DB engine**. For applications running PostgreSQL, Testcontainers PostgreSQL is generally preferable to silently substituting H2.

### 3.4. Bypassing the Message Broker or HTTP Transport

```java
// Does not prove the producer serialized and published successfully:
verify(eventPublisher).publish(any(EnrollmentCreated.class));

// Does not prove the Kafka listener can deserialize messages from the topic:
accessConsumer.handle(knownGoodEvent);

// Does not prove HTTP request/outbound headers are accurate:
when(partnerClient.grantAccess(any())).thenReturn(success);
```

To prove Kafka, you need real producers/consumers alongside a test broker, triggered from the boundary to measure: publish messages to the topic to test ingress, or write outbox rows and run the publisher to test egress. To prove an HTTP client, run the real adapter against WireMock/MockWebServer to inspect URLs, headers, payloads, timeouts, and response interpretation.

## 4. Workflow for Determining Entry Points Before Writing Tests

Before coding, describe the test in one sentence:

> “When **[stimulus at boundary X]** occurs, the system must execute **[chain of real components]** and produce **[observation Y]**.”

Then answer four questions:

1. **Who actually triggers this behavior in production?** A browser, an HTTP API client, a Kafka broker, a scheduled job, or another service?
2. **Which bugs must the test catch?** DTO binding, business rules, database constraints, transactions, serializers, or network timeouts?
3. **Which edges must be traversed to catch those bugs?** Sketch the path; never place mocks along edges that need proving.
4. **Where does the oracle sit?** HTTP response, committed database rows, Kafka records, consumer side effects, or requests arriving at a partner server?

Example for the enrollment feature:

| Test Name Reflecting Scope | Entry Point | Real Integrations | Primary Assertion |
| --- | --- | --- | --- |
| `EnrollmentControllerWebTest` | `MockMvc` | MVC + validation + controller; mocked service | Invalid requests return `400`, rejected requests do not call service |
| `EnrollmentRepositoryIT` | Repository adapter | JPA/JDBC + PostgreSQL | Mappings work, unique constraint is enforced |
| `EnrollmentServicePersistenceIT` | Service | Service + transaction + repository + PostgreSQL | Business invariants and rollbacks hold |
| `EnrollmentApiDatabaseIT` | `MockMvc` | MVC + service + PostgreSQL + outbox | `201`, enrollment and event written; duplicates do not double-write |
| `OutboxPublisherKafkaIT` | Outbox record/trigger | Publisher + serializer + Kafka | Event has right topic/key/payload and retry policy |
| `AccessConsumerKafkaIT` | Message sent to topic | Kafka + deserializer + listener + service | Valid messages are processed, duplicate messages yield no double side effect |
| `PartnerHttpClientIT` | Outbound HTTP adapter | Real client + local HTTP stub | Headers, body, timeouts, and error mapping are accurate |

The `IT` label is only a file/class naming convention; **it does not automatically turn a call into an integration test**. What matters is the component graph actually exercised by the test.

## 5. Test Code Architecture: Orchestration Layer, Fixtures, and Oracle

To avoid shortcuts while keeping code readable, structure tests into three parts:

```mermaid
flowchart TD
    Setup["Fixture / Arrange<br/>Create learner, course, auth context"] --> Action["Actor / Act<br/>Send request or event across boundary under test"]
    Action --> Observe["Oracle / Assert<br/>Response + durable state + side effects"]
    DB[("Testcontainers PostgreSQL")] --> Setup
    Action --> SUT["Components requiring real integration"]
    SUT --> DB
    SUT --> Broker[("Broker / HTTP stub if in scope")]
    Observe --> DB
    Observe --> Broker
```

Fixtures can use helpers, builders, or explicit SQL statements, but must not hide the business operation under test. Example:

```java
// Arrange: directly creating supporting data is allowed.
UUID learnerId = fixture.createLearner();
UUID courseId = fixture.createOpenCourse();

// Act: must use the entry point the test claims to verify.
MvcResult response = enrollmentApi.create(learnerId, courseId);

// Assert: use independent observation after the operation.
assertThat(response.getResponse().getStatus()).isEqualTo(201);
assertThat(enrollmentQueries.find(learnerId, courseId)).isPresent();
```

In this example, `enrollmentApi.create(...)` must be a helper that **sends requests through MockMvc/HTTP client**, never implemented by calling the service directly. Helpers with tidy names that quietly switch entry points are a common reason code reviews miss skipped boundaries.

### Separating Responsibilities Clearly for Test Helpers

| Helper | What It Should Do | What It Should Not Do |
| --- | --- | --- |
| `EnrollmentFixture` | Create learners/courses, precondition data, unique UUIDs | Directly create a successful enrollment in place of the request under test |
| `EnrollmentApiClient` | Send JSON through `MockMvc` or a real HTTP client | Call `EnrollmentService.enroll` internally |
| `EnrollmentQueries` | Query enrollment/outbox tables, return observable data | “Fix” DB outcomes before assertions |
| `EventProbe` | Collect events from broker, filter by correlation ID | Invoke consumer handlers itself and claim Kafka received them |
| `PartnerStub` | Simulate partner server, inspect real requests | Return fake results by mocking the outbound adapter under test |

Do not construct multiple helper layers when a test is small. Helpers are worthwhile only if they preserve entry point semantics, keep fixtures independent, and clarify assertion sources.

## 6. Complete Example: Traversing the API and Verifying PostgreSQL and Outbox

Suppose a Spring Boot application has these components:

- `POST /api/enrollments` with JSON body `learnerId`, `courseId`; on success returns `201` and JSON containing `status: ACTIVE`.
- The service creates an enrollment and an `EnrollmentCreated` outbox event in the same transaction.
- PostgreSQL has tables `learners(id, email)`, `courses(id, code, status)`, `enrollments(id, learner_id, course_id, status)`, and `outbox_events(aggregate_id, event_type, ...)`. Migrations create the tables and a unique constraint on `(learner_id, course_id)`.
- In this test, the outbox publisher does not delete records before assertions; Kafka publishing is verified in a separate test.

This is an **illustrative contract**: application classes, schemas, and auth configurations must exist or be adapted to the project. The following test provides a meaningful skeleton for the execution path.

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
class EnrollmentApiDatabaseIT {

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

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void givenOpenCourseAndLearner() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        // Arrange: create background conditions via SQL on the test database.
        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses (id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN");
    }

    @Test
    void postEnrollmentCommitsStateAndOutbox() throws Exception {
        // Act: traverse the Spring MVC HTTP adapter.
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        // Assert: inspect persisted data with JDBC, without querying mocks.
        UUID enrollmentId = jdbc.queryForObject(
            """
            SELECT id FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            UUID.class, learnerId, courseId);

        String storedStatus = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId);

        Integer outboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId);

        assertThat(storedStatus).isEqualTo("ACTIVE");
        assertThat(outboxCount).isEqualTo(1);
    }

    @Test
    void duplicateRequestDoesNotCreateNewEnrollmentOrEvent()
            throws Exception {
        // Act: both calls pass through the same endpoint.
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
            Integer.class, learnerId, courseId);

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE event_type = 'EnrollmentCreated'
              AND aggregate_id IN (
                  SELECT id FROM enrollments
                  WHERE learner_id = ? AND course_id = ?
              )
            """,
            Integer.class, learnerId, courseId);

        assertThat(enrollmentCount).isEqualTo(1);
        assertThat(eventCount).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

To use this example, the project needs JUnit Jupiter, Spring Boot Test, Spring MVC Test, JDBC, PostgreSQL driver, and Testcontainers (including `junit-jupiter` and `postgresql`). If the application uses Spring Security, requests must carry **principals/authorization matching** real rules; add Spring Security Test setup rather than disabling security and claiming the security path was verified.

### Why Does This Test Traverse the Right Boundaries?

1. **Stimulus at the API:** `mvc.perform(post(...))` runs routing, binding, controller, applicable filters, and the service call.
2. **Real service and repository:** neither is replaced by Mockito; transactions and mappings execute according to Spring configuration.
3. **Real PostgreSQL:** Testcontainers provides the matching engine to verify data types, SQL, and constraints (when real migrations run).
4. **Independent oracle:** `JdbcTemplate` reads data after the request. HTTP `201` is only half the evidence; persisted enrollment and outbox records are the other half.
5. **Failure scenario:** duplicate requests go through the same API path; assertions confirm no new enrollment or event was created.

However, the example **does not yet** prove real HTTP sockets, that Kafka received the event, or that the consumer granted access. Those belong to separate boundaries requiring dedicated tests or a small number of end-to-end tests.

### An Important Limitation of the Outbox Assertion

Counting events by the enrollment's `aggregate_id` catches duplicate events tied to that record, but fails to detect orphan events written with a wrong `aggregate_id`. If the contract requires “no event at all for a rejected request”, include a request `correlationId` or `commandId` in the outbox and query events directly by that ID. The oracle must be independent enough to catch the specific bug class of interest.

## 7. Web Layer Testing: When Is Mocking the Service Appropriate?

If the goal is solely checking JSON binding, Bean Validation, and exception mapping, `@WebMvcTest` with a substituted service is a sound choice:

```java
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerWebTest {
    @Autowired MockMvc mvc;

    // Spring Framework 6.2+; older versions may use @MockBean.
    @MockitoBean EnrollmentUseCase useCase;

    @Test
    void malformedCourseIdIsRejectedBeforeCallingService() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId":"11111111-1111-4111-8111-111111111111",
                      "courseId":"not-a-uuid"
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }
}
```

The example assumes the controller expects a UUID and default JSON configuration rejects invalid strings. JUnit/Spring/Mockito imports are omitted for readability, and requests must pass authentication if security is enabled. This test **intentionally does not** prove database or transaction behavior; mocking the service is an explicit decision aligned with its goal.

Conversely, to be confident a valid request persists real data, you must also run `@SpringBootTest` with real repositories/databases as in Section 6.

### What Can an API Test Skip and Still Be Accurately Named?

`MockMvc` can prove integration across Spring MVC and service/database, but does not open an HTTP port. A test client over `RANDOM_PORT` tests the embedded server and a truer HTTP path at higher cost. Test names should indicate exact coverage:

- `EnrollmentApiDatabaseIT`: in-process API adapter + real database.
- `EnrollmentHttpServerIT`: HTTP client → real embedded server → service/database.
- `EnrollmentEndToEndIT`: multiple services/brokers/dependent systems in a defined test environment.

You do not need the heaviest test for every assertion; just be honest about which boundaries were tested.

## 8. Messaging: Send Through the Broker, Do Not Call the Handler Directly

Suppose `AccessGrantConsumer` listens on topic `enrollments.created` and grants learning access upon receiving an event. If a test only runs:

```java
accessGrantConsumer.handle(enrollmentCreated);
assertThat(accessRepository.count()).isEqualTo(1);
```

then the following bugs can slip through: wrong topic name, group configuration, serializer/deserializer, unregistered consumer listener, missing headers, wrong key, or broken ack/retry/DLQ handling. Direct calls remain useful for handler logic unit tests, but are not yet **Kafka integration tests**.

### A Test Using the Proper Kafka Entry Point

An ingress message test follows this structure:

```text
Given
  - Kafka Testcontainer running a real broker.
  - Consumer listener and serialization configuration active.
  - Learner/course data in test PostgreSQL.
  - Each test uses unique eventId/correlationId and consumer group.

When
  - Test producer sends schema-valid JSON/Avro message to topic
    enrollments.created with key equal to enrollmentId.

Then
  - Listener receives and deserializes event.
  - Consumer executes business logic and persists outcome to test database.
  - Test waits for success condition with a bounded timeout.
  - Resending the same eventId creates no second business effect.
```

You can use Kafka Testcontainers with a real producer/consumer and Awaitility:

```java
// Intentional pseudocode: topic, serializer, and DB fixture depend on the app.
producer.send(new ProducerRecord<>(
    "enrollments.created", enrollmentId.toString(), eventJson));

await().atMost(Duration.ofSeconds(10)).untilAsserted(() ->
    assertThat(accessQueries.countGranted(enrollmentId)).isEqualTo(1)
);
```

This snippet illustrates the **stimulus** and **oracle**; running it requires the corresponding producer serializer, application listener, topic setup, and fixtures. Never use `Thread.sleep` as proof a message was processed. When verifying **no** side effect for malformed messages, wait for a reliable completion signal (such as DLQ routing or processed status) before asserting row counts.

### Producer, Broker, and Consumer Are Three Distinct Boundaries

Publisher tests can start from a committed outbox record, trigger the publisher, and use a test consumer to read records from the broker. Consumer tests can publish messages directly to the broker to isolate ingress. End-to-end tests from API → outbox → publisher → broker → consumer prove the full chain at the cost of a heavier environment. Name each appropriately to avoid over-claiming.

## 9. Outbound HTTP: Keep the Real Client, Stub Only the Partner System

To verify `PartnerAccessClient` sends proper URLs, headers, JSON, and interprets HTTP errors, do not mock `PartnerAccessClient` itself. Instead, point the real HTTP client at a stub server (WireMock or MockWebServer):

```text
Application service → Real PartnerAccessClient
                    → HTTP socket
                    → WireMock server (acting as partner)
                    → returns 200 / 429 / 503 / malformed JSON / timeout
```

The test should assert both the requests received by the stub server and the state/output returned by the adapter. Important scenarios:

| Stub Server Input | Bugs Caught When Real Client Runs | Assertion |
| --- | --- | --- |
| `200` + valid JSON | Wrong URL, headers, serialization, or response mapping | Request and result match contract |
| `200` + JSON missing required fields | Adapter treats invalid response as success | Does not falsely mark access granted |
| `429` / `503` | Missing retry cap or backoff | Retry attempts and outcome match policy |
| Connection reset/timeout | Missing connect/read timeouts | Completes within bound and classifies error |
| `401` / `403` from partner | Maps all errors to a wrong generic code | Errors classified per outbound contract |

A stub server proves the **client adapter** handles real HTTP interactions against defined responses; it does not prove the live partner honors the contract in production. Thus, contract tests or controlled smoke tests remain necessary when integrating external services.

## 10. Transactions: Test Helpers Can Silently Alter the Behavior Under Test

A common source of “false greens” is placing `@Transactional` on an entire test class to auto-rollback fixtures. When `MockMvc` runs synchronously on the same thread, the test transaction can wrap application repository calls; the test sees uncommitted data inside the transaction that production would not yet have committed.

```java
// Caution: test-level transaction can mask real commits.
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class EnrollmentApiIT {
    // ...
}
```

In tests using a real HTTP server, requests usually execute on another thread, so the test transaction **does not** auto-rollback what the server committed. Both cases carry different semantics. To prove application service commits and rollbacks:

1. Do not apply test-level transactions when doing so hides the boundary under verification.
2. Create fixtures via separate JDBC/repository calls before the request; know clearly when data commits.
3. Call the real entry point (API/service per goal).
4. Read post-request state on an appropriate connection, verifying both enrollment and outbox.
5. For failure branches, inject a controlled failure **inside the business transaction** and verify no partial data remains after rollback.

### Caution with Exceptions at the Outbox Write Step

If the service creates an enrollment and then fails writing the outbox, it must not commit the enrollment alone if business rules demand atomicity. A test calling only the repository and asserting it saved data does not prove the service transaction spans both writes. You must trigger the **service or API**, induce a failure after the enrollment write and before commit, then inspect the database after the transaction finishes.

When simulating failures in repositories/outboxes to test rollback, state clearly which point was faked or fault-injected. The test can prove service transaction rollback works, without automatically proving every SQL/outbox adapter works if those adapters were mocked.

## 11. Fixtures and Independent Data: Do Not Take Shortcuts Just to “Turn Green”

Fixtures should set up preconditions prior to a test, **not alter final outcomes to satisfy assertions**. The following practices prevent tests from verifying real paths:

- `INSERT`ing an enrollment before the request, seeing the row, and concluding the endpoint created it.
- Mocking the service to return `ACTIVE` without running a transaction, then claiming database integration passed.
- Reusing the same `learnerId/courseId` across all tests and relying on outcomes from prior tests.
- Picking an arbitrary row with `findFirst()` without filtering by the request's ID, risking reading stale data.
- Waiting for Kafka with `Thread.sleep(1000)` and asserting on a shared table, making tests sensitive to CI load.
- Wiping the entire shared database between parallel tests, causing other tests to fail.

**Isolation principles:**

| Aspect | Reliable Design |
| --- | --- |
| IDs and fixtures | Unique UUIDs or namespaces per test; create full FKs and preconditions |
| PostgreSQL | Testcontainers with matching engine/version; run real migrations; clean up by ID or use isolated schemas/databases |
| Transactions | Never use test rollback as a substitute for verifying service commits |
| Kafka | Unique correlation/event IDs and consumer groups; use isolated topics or namespaces when running in parallel |
| HTTP stubs | Reset mappings and recorded requests between tests; prevent one test's responses from affecting another |
| Async | Awaitility/condition-based waits with timeouts; observe processed events or state |
| Spring context | Keep Testcontainers lifecycle aligned with context caching; avoid living contexts tied to stopped containers |
| CI | Runners with Docker, bounded resources, and timeouts; collect container/DB/broker logs on failure |

Unique fixtures improve repeatability; however, if an assertion reads an arbitrary row not tied to the request, isolation alone will not save oracle reliability.

## 12. Reviewing Test Code: Inspect the Execution Path Instead of Just Assertions

When reviewing an integration test, follow this order:

1. **Read the name and scope claim.** For example, `createEnrollmentApiCommitsOutbox` promises to prove both API and database.
2. **Locate the actual Act call.** Does it call `mvc.perform(...)`, `service.enroll(...)`, or `jdbc.update(...)`? Does the execution path match the name?
3. **Locate mocks/stubs.** Is a component that needs real integration mocked out? Do mocks only replace out-of-scope dependencies?
4. **Locate independent oracles.** Do assertions inspect the response, committed state, and related side effects? Or only `verify(mock)`?
5. **Evaluate transactions and observation timing.** Is data read post-commit or inside a test transaction? Do async checks wait for completion conditions?
6. **Inspect data and reproducibility.** Are fixtures isolated; is cleanup safe; can the test run standalone in CI?
7. **State clearly what remains unproven.** `MockMvc` does not test network sockets; outbox rows do not prove Kafka publishing; consumer handler tests do not test the broker.

### Quick Detection Table

| Seen in Test | Immediate Question | How to Improve If Misaligned with Goal |
| --- | --- | --- |
| `service.enroll(...)` in a test named “API” | Did the HTTP adapter execute? | Use `MockMvc` or an HTTP client |
| `controller.create(dto)` called directly | Did JSON binding, filters, and advice run? | Use Spring MVC test support |
| `repository.save(...)` in the Act section | Were business rules bypassed? | Call service/API if claiming business behavior |
| `verify(repository).save(...)` | Is there a real DB and commit? | Testcontainers + query persisted state |
| `verify(publisher).send(...)` | Did the broker receive the message? | Publisher + Kafka container + consumer probe |
| `consumer.handle(event)` | Do listener/deserializer work? | Send event through Kafka |
| `when(httpClient.call(...))` | Was the HTTP adapter tested? | Real HTTP client + WireMock |
| `@Transactional` on an API integration test | Are real commits masked? | Separate fixtures, verify post-request |
| `Thread.sleep(...)` | Can it prove async completion? | Condition wait with timeout |

## 13. Practice Exercise: Spot the Skipped Boundary

Consider three tests below:

```java
// Test A
@Test
void createsEnrollment() {
    EnrollmentResult result = service.enroll(learnerId, courseId);
    assertThat(result.status()).isEqualTo(ACTIVE);
}

// Test B
@Test
void publishesEvent() {
    service.enroll(learnerId, courseId);
    verify(publisher).publish(any());
}

// Test C
@Test
void handlesMessage() {
    consumer.handle(event);
    assertThat(grantRepository.count()).isEqualTo(1);
}
```

**Task:** For each test, identify what it proves, what it does not prove, and how to fix it if the goals are respectively API-to-database, outbox-to-Kafka, and Kafka-to-consumer.

**Suggested answer:**

| Test | May Prove (depending on real vs. mocked deps) | Does Not Prove | Appropriate Additional Verification |
| --- | --- | --- | --- |
| A | Service call returns fixture-based result | HTTP adapter, auth, JSON, response/status | Send `POST` via `MockMvc`; read enrollment/outbox from PostgreSQL |
| B | Service calls mocked publisher | Serialization, topic, broker, delivery/ack | Persist outbox; run real publisher with Kafka Testcontainers; read event via consumer probe |
| C | Handler logic on decoded event object | Topic, listener, deserializer, offset/retry | Produce record to Kafka; await consumer processing, verify state and idempotency |

### Self-Assessment

1. If a test uses `@SpringBootTest` but every repository is mocked, has it verified real persistence? Why?
2. When is calling a repository directly appropriate? When does it skip the boundary under test?
3. Does a `MockMvc` test prove the server is listening on a TCP port?
4. Why may a test create fixtures via SQL, yet should not use SQL to replace the business action under test?
5. How do you verify an event was published to Kafka instead of only verifying a `publish` method was invoked?
6. When an API test has `@Transactional`, what is the risk of distorting assertions on post-commit data?
7. In a consumer test, which boundary must be triggered to catch schema/serializer and listener configuration errors?

## 14. Conclusion

An integration test is only trustworthy when **its action traverses the exact boundary the test claims to verify**. Calling a service, repository, handler, or HTTP client directly is not inherently wrong; the defect lies in skipping a segment of interaction while asserting that segment works. Identify the entry point, the adapters and infrastructure that must run real, and deliberate mock/stub placements, then choose independent oracles across responses, PostgreSQL, outbox, Kafka, or stub HTTP servers. With JUnit, Spring TestContext, Testcontainers, independent fixtures, and controlled transactions, your suite will catch real integration bugs and remain stable in CI.
