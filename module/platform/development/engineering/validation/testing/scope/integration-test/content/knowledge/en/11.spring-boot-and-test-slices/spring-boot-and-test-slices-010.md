# Identifying Tests That Pass in a Slice Yet Fail When Assembling the Full Application

## 1. Problem: every piece is green, yet the business flow still breaks

In Spring Boot, a `@WebMvcTest` can prove the controller accepts valid JSON and returns `201 Created` when a mock service returns success. Another `@DataJpaTest` can prove the entity maps cleanly and the repository saves a record. Yet when a client actually sends `POST /api/enrollments`, the application can still return `500`: a service configuration lacks a bean, the transaction fails to write the outbox alongside the enrollment, security blocks the request, or real PostgreSQL rejects the SQL.

**Two passing slice tests do not imply the assembled system will pass.** They prove only the contracts present inside each loaded part. Defects hiding along the **seams between slices** or inside auto-configurations excluded from slices may appear only when booting and executing the entire application.

Student enrollment example:

- `EnrollmentController` accepts a valid request and maps it into a command.
- `EnrollmentService` checks the course, transaction, and duplicate enrollment.
- `EnrollmentRepository` writes to PostgreSQL; `OutboxWriter` writes `EnrollmentCreated` in the same transaction.
- A publisher sends the outbox event to Kafka; a consumer calls an HTTP service to grant learning access.

This lesson belongs to the **Spring Boot and Test Slices** chapter in module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`: learning to verify real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to keep a test suite stable in CI.

### Learning Objectives

After studying this lesson, you will be able to:

1. Explain what a test slice loads and what it **intentionally excludes**.
2. Analyze passing results of `@WebMvcTest`, `@DataJpaTest`, `@JsonTest`, and full `@SpringBootTest` without over-extrapolating.
3. Spot “assembly gaps”: security, bean wiring, transactions, mappers, migrations, configuration, and messaging.
4. Design an **API → service → PostgreSQL/outbox** test that meaningfully complements slice tests.
5. Use a hypothesis-checking workflow to tell whether failures come from **test setup**, **context configuration**, or **application logic**.
6. Balance slice speed with full-context integration reliability in CI.

## 2. What is a slice test really?

Spring Boot provides test slice annotations to configure a **subset** of the application, typically along with auto-configurations and beans tied to the layer under test. The aim is fast, focused feedback on one contract rather than constructing the entire graph every time.

| Test type | Focused components | Possible evidence | Usually out of scope |
| --- | --- | --- | --- |
| `@WebMvcTest` | MVC controllers, JSON binding, conversion, validation, related MVC/security | Routes, status, JSON body, handlers/advice in slice | Real business services, repositories, transactions, and DB if mocked/unloaded |
| `@DataJpaTest` | JPA entities/repositories, persistence config | Mappings, queries, constraints on the datasource **actually used** | REST mapping, controllers, most application services, message publishers |
| `@JdbcTest` | JDBC-related auto-configuration | SQL/JDBC adapters, `DataSource`/transactions in scope | Controllers, full business graph |
| `@JsonTest` | JSON serializers/deserializers and related JSON config | JSON shape, fields, enums, date formats | MVC filters, HTTP security, services, DB |
| `@RestClientTest` | Partial REST client config + supporting mock HTTP server | Requests/responses of selected client | All inbound APIs, DB, broker |
| `@SpringBootTest` | `ApplicationContext` from Spring Boot config per active profiles and overrides | Broader bean wiring/auto-configuration; can span multiple layers | Does **not automatically** test networking, DB, Kafka unless the test actually exercises them |

The exact components inside each slice depend on **Spring Boot version, dependencies, component scanning, imports, custom configuration, and bean overrides**. Never treat the table as an immutable list of beans.

### Diagram showing the gap between two slices

```mermaid
flowchart TD
    Client["Request /api/enrollments"] --> MVC["MVC controller + validation"]
    MVC --> Service["EnrollmentService<br/>rules + transaction"]
    Service --> Repo["JPA repository"]
    Service --> Outbox["Outbox writer"]
    Repo --> PG[("PostgreSQL")]
    Outbox --> PG
    PG --> Publisher["Outbox publisher"]
    Publisher --> Kafka[("Kafka")]

    W["Web slice<br/>controller + mock use case"] -.-> MVC
    P["JPA slice<br/>repository + DB"] -.-> Repo
    Full["Full-context integration<br/>MVC → service → DB/outbox"] -.-> Service
```

If the web slice **mocks the use case**, the `Controller → Service` link is severed. If the JPA slice calls the repository directly, the `Service → Repository` link remains unverified. Both can be right within their own scopes, yet a test covering the **assembled path** is still missing.

## 3. Three conclusion levels that must stay separated

| Observed result | Valid conclusion | **Invalid** conclusion |
| --- | --- | --- |
| Web slice returns `201` when mock use case returns success | MVC maps request/response per slice config | Real service creates enrollment and commits DB |
| Data JPA slice saves and reads back entity | Repository/JPA interacts with the slice's datasource | Full API, service transaction, and outbox are wired properly |
| `@SpringBootTest` boots successfully | Context can instantiate selected beans under test profile | All endpoints work and Kafka received events |
| `MockMvc` in full context returns `201` | In-process MVC request path succeeded | Real HTTP socket/TLS/gateway were verified |
| Query finds an outbox row | Event was stored in DB per oracle | Kafka broker received it and consumer processed it |
| Kafka probe reads right event | Record reached broker/topic and was read | HTTP partner granted access, if that part wasn't observed |

**No test is “strong” merely because of an annotation.** Coverage is determined by *entry points*, *real beans/adapters executed*, *infrastructure dependencies*, and *independent oracles*.

## 4. Causes why slices pass while the full application fails

### 4.1. Mocks sever the business processing path

For instance, a web slice configures `@MockitoBean EnrollmentUseCase` and returns a canned result. The controller serializes JSON properly, yet the real `EnrollmentUseCase` implementation never ran. A bug in DTO → command mapping, business validation, or transactions surfaces only with the real service.

**Sign:** the test has only `when(useCase.enroll(...)).thenReturn(...)` or `verify(useCase).enroll(...)`, yet is named `createsEnrollmentInDatabase`.

**Fix:** keep the web slice to verify MVC contracts, and add a `@SpringBootTest` without mocking the use case, using real PostgreSQL and asserting DB/outbox state post-request.

### 4.2. Bean wiring and conditional configuration differ

In a web slice, many beans are never loaded; mocks satisfy controller dependencies. The full application may have multiple implementations of one interface or miss a bean gated by `@ConditionalOnProperty` or active profiles.

Example service with two adapters:

```java
@Service
class EnrollmentService {
    EnrollmentService(EnrollmentRepository repository,
                      OutboxWriter outboxWriter,
                      AccessPolicy accessPolicy) {
        // ...
    }
}
```

A web slice injecting a mock `EnrollmentUseCase` never notices that `OutboxWriter` is unregistered in the full context. When the full app boots, `NoSuchBeanDefinitionException` or `NoUniqueBeanDefinitionException` fails context startup **before any test method runs**.

**Fix:** read the root `Caused by`, check component scanning, `@Configuration`, `@Qualifier`/`@Primary`, profiles, and bean conditions. Do not add a mock in the full test to turn the context green if that real bean is what needs testing.

### 4.3. AOP, transactions, and self-invocation

A repository slice can open a test transaction and roll itself back without proving the application service has proper transactions. When the production service writes the enrollment and then the outbox, a bug putting the two writes into **two separate transactions** can leave inconsistent data behind.

Another bug:

```java
@Service
class EnrollmentService {
    public void process(EnrollCommand command) {
        saveAndPublish(command);  // Self-invocation
    }

    @Transactional
    public void saveAndPublish(EnrollCommand command) {
        // INSERT enrollment and outbox, illustrative example.
    }
}
```

In standard proxy-based Spring AOP setups, calling one method from another on the **same instance** bypasses the proxy; `@Transactional` on the internally invoked method may not start a transaction as expected. Both a web slice mocking the service and a JPA slice calling only the repository **miss** this risk.

**Fix:** test the service **injected from the Spring context** through its real entry point; induce a controlled outbox failure to verify both enrollment and outbox roll back together. Do not rely on a test annotation to prove production transactions.

### 4.4. Non-equivalent datasources and migrations

`@DataJpaTest` may use an embedded datasource when present and replacement config allows it; the full context uses PostgreSQL and Flyway/Liquibase. SQL dialects, `UUID`/`JSONB` types, unique constraints, enums, transactions, and migrations can differ.

**Sign:** the JPA slice runs H2 with `ddl-auto=create-drop`; the deployed app uses PostgreSQL with real migrations. A passing slice is no proof that PostgreSQL constraints exist.

**Fix:** use PostgreSQL Testcontainers, explicitly supplied datasources, and deployment-equivalent migrations; inspect DB metadata and real constraints. With `@DataJpaTest`, consider `@AutoConfigureTestDatabase(replace = NONE)` to prevent unintended datasource replacement.

### 4.5. Security filters and real principals differ from mocks/tests

A web slice might run with `@WithMockUser`, or slice security may be configured differently from full context. The full app has a JWT resource server, CSRF, method security, or authorization policies untouched by the web slice.

**Sign:** the web slice returns `400` for bad JSON; the full context returns `401` or `403` before validation even runs.

**Fix:** clarify the goal. Validation tests need an authorized principal to reach the controller; auth tests must enable the real security chain and assert access rules. `@WithMockUser` simulates Spring Security Test authentication; it does not prove JWT decoders, signatures, or gateways work.

### 4.6. Serializers, object mappers, or converters in the full app

`@JsonTest` may serialize a DTO cleanly in its own setup, yet the full context contains extra modules/customizers that alter date/time formatting, enums, or polymorphic serialization.

**Sign:** `@JsonTest` passes serializing `EnrollmentCreated`, yet the real API omits fields, changes `Content-Type`, or the Kafka serializer emits a different schema.

**Fix:** test contracts at real boundaries: `MockMvc` checks HTTP bodies; Kafka publisher/consumer integration tests check topic/key/payload and serializers; use matching mapper configurations when contract tests require it.

### 4.7. Background jobs and events run only in the full context

The full application has schedulers, Kafka listeners, or publishers absent from slices. They may process events prematurely, hit missing topics, or call partner HTTP endpoints right as the context starts.

**Sign:** slices pass yet the full test fails at context startup; or tests intermittently observe outbox rows disappearing because a background publisher drained them.

**Fix:** disable only **out-of-scope** beans/workers through intentional test config. If broker integration is the target, keep the real producer/listener, run Kafka Testcontainers, and use asynchronous oracles. Do not disable the publisher itself and conclude Kafka works.

### 4.8. Singleton caches and shared state

A slice has a small context and fresh cache, whereas a full test has a `CacheManager` or stateful singleton service sharing context across tests, holding data from an earlier test. One test passes standalone yet fails in the suite due to stale state.

**Fix:** prefer stateless services, unique fixture IDs, proper business eviction, resetting test stubs in setup, and managing context/container lifecycles. Never abuse `@DirtiesContext` to mask cache invalidation bugs.

## 5. What does a well-scoped web slice test look like?

Suppose a controller accepts `CreateEnrollmentRequest(UUID learnerId, UUID courseId)`, Bean Validation rejects nulls, and it delegates to `EnrollmentUseCase`. We want to prove an invalid UUID string is rejected at MVC before reaching the service.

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
class EnrollmentControllerWebTest {

    @Autowired MockMvc mvc;

    @MockitoBean EnrollmentUseCase useCase;

    @Test
    void invalidCourseIdIsRejectedBeforeUseCase() throws Exception {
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

This example applies to Spring Framework 6.2+ (commonly Spring Boot 3.4+) with `@MockitoBean`; older projects can use `@MockBean` with its package/configuration. Depending on Spring Security/CSRF, supply valid Spring Security Test principals/CSRF or matching security config so requests reach MVC. `EnrollmentController` and `EnrollmentUseCase` are hypothetical application types.

**Real evidence:** MVC routing, JSON binding, and error response per web slice config; service was not called.

**Unproven:** whether the real service bean exists, whether the repository uses PostgreSQL, whether transaction and outbox are atomic, or whether Kafka receives events.

### A web slice can pass while the full app responds differently

If the controller calls `useCase.enroll`, the web slice can stub it to return `ACTIVE` and assert a `201` body. When the full app calls the real use case, domain rules may reject a closed course, an exception handler may map the error to `500`, or security may reject before the controller. Therefore, test names should reflect the **MVC contract**, never claiming “full enrollment committed.”

## 6. Persistence slice: passing only within the database actually used

A `@DataJpaTest` normally enables transactions and rolls back each method. That is convenient for testing entity mappings or repositories. Yet recognize two differences:

1. **Engine/schema:** the datasource may be an embedded database if configuration permits; only a test using real PostgreSQL provides evidence on PostgreSQL constraints/dialects.
2. **Transaction boundary:** a Spring TestContext-managed transaction may allow `save()` to succeed before flushing/committing. A unique constraint surfaces only on `flush()` or commit, depending on how the ORM defers SQL.

Persistence slice skeleton with PostgreSQL Testcontainers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
@Testcontainers
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class EnrollmentRepositoryPostgresTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void reallyUsesPostgreSql() {
        String engine = jdbc.execute(
            (ConnectionCallback<String>) connection ->
                connection.getMetaData().getDatabaseProductName()
        );
        assertThat(engine).isEqualTo("PostgreSQL");
    }

    // Other tests can assert entity mappings, unique constraints,
    // SQL dialect, and migration schemas.
}
```

The snippet requires application entities/repositories, PostgreSQL driver, Spring Boot Test, Testcontainers, and JPA. `@DataJpaTest` may auto-configure JPA, DataSource, and migrations depending on app/version; verify migrations actually executed by inspecting schema or metadata rather than assuming. Without JPA, choose `@JdbcTest` or `@SpringBootTest` per scope.

**Limit:** even when a repository slice uses real PostgreSQL and unique constraints, it still does not check whether the controller invokes the right service, the service enforces business rules before writing, or the outbox joins the same transaction.

## 7. Assembled integration test: API → service → PostgreSQL → outbox

This is a **reference template** for the complementary test that slices cannot replace.

### Assumed business contract

The Spring Boot application has:

- `POST /api/enrollments` accepting two UUIDs (`learnerId` and `courseId`), returning `201` with `status=ACTIVE` on success.
- `EnrollmentService` calling the repository and outbox writer in the same transaction.
- PostgreSQL with `learners(id,email)`, `courses(id,code,status)`, `enrollments(id,learner_id,course_id,status)`, and `outbox_events(aggregate_id,event_type,...)`.
- Real migrations creating tables, foreign keys, and unique constraint `(learner_id, course_id)`.
- Duplicate requests rejected with `409 Conflict`; no extra enrollment or outbox event created.

A real project must supply these components; the code below is an academic skeleton illustrating the **test path**, not an immediately standalone runnable app. If the API uses security, supply matching test principals and CSRF/JWT per contract. The outbox publisher must be coordinated so it does not delete events before this test's assertions run.

### 7.1. Context and infrastructure

```mermaid
flowchart LR
    Test["JUnit / MockMvc"] --> Filter["Security + MVC (test scope)"]
    Filter --> Controller["Real EnrollmentController"]
    Controller --> Service["Real EnrollmentService"]
    Service --> Repo["Real Repository"]
    Service --> Outbox["Real OutboxWriter"]
    Repo --> PG[("PostgreSQL Testcontainer")]
    Outbox --> PG
    Verify["JdbcTemplate oracle"] --> PG
```

Here, beans **along the business path to prove** are unmocked. To test Kafka, add publisher/broker/consumer in a separate test scope or expand intentionally.

### 7.2. JUnit + Spring TestContext + Testcontainers example

```java
import java.util.UUID;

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
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class EnrollmentApiToDatabaseIT {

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

    private UUID learnerId;
    private UUID courseId;

    @BeforeEach
    void createFixture() {
        learnerId = UUID.randomUUID();
        courseId = UUID.randomUUID();

        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses (id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN");
    }

    @Test
    void successfulPostPersistsEnrollmentAndOutbox() throws Exception {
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
            UUID.class, learnerId, courseId);

        String savedState = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId);

        Integer eventCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId);

        assertThat(savedState).isEqualTo("ACTIVE");
        assertThat(eventCount).isEqualTo(1);
    }

    @Test
    void duplicatePostKeepsExactlyOneEnrollmentAndEvent()
            throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody()))
            .andExpect(status().isConflict());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId);

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE event_type = 'EnrollmentCreated'
              AND aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
              )
            """,
            Integer.class, learnerId, courseId);

        assertThat(rows).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }

    private String requestBody() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

**Adjustments needed in a real test:** if security uses CSRF, auth, or bearer JWT, add matching request builders; if the schema has extra required columns, populate them in the fixture; if an outbox consumer/publisher runs in the background, stabilize observable state to prevent races. Required dependencies: JUnit Jupiter, Spring Boot Test, JDBC or JPA, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL, and compatible Docker/runtime.

### 7.3. Why does the assembled test catch bugs slices miss?

1. `@SpringBootTest` builds a context containing controller, service, repository, transaction manager, and outbox writer per test configuration.
2. `@DynamicPropertySource` supplies the PostgreSQL container's JDBC URL to the datasource, avoiding an unintended H2 fallback.
3. `MockMvc` routes requests through MVC, activating the real service and business transaction.
4. `JdbcTemplate` inspects database state post-request; a `201` response alone does not prove commit.
5. The duplicate scenario traverses the same API path and asserts invariants hold.

**Limit:** `MockMvc` runs in-process, so it does not prove TCP ports, TLS, or gateways. An outbox row proves event storage, **not** that Kafka published it. To verify message delivery, run the real producer against Kafka Testcontainers and use a consumer probe/DB side effect as the oracle.

### 7.4. Do not let the oracle miss side-effect bugs

Querying the outbox joined on an existing record's `aggregate_id` can miss an **orphaned event** if a bug wrote an event under a different aggregate ID. If the contract requires “failed requests emit no events,” include a `requestId` or `commandId` in the outbox and query directly by that ID. The oracle must be independent of the very join that might be buggy.

## 8. Common transaction mistakes in full tests

`@DataJpaTest` normally runs each method in a test transaction and rolls back. Thus a repository slice always leaves a “clean” state afterward. Full-context tests using `MockMvc` behave differently depending on how transactions are configured on the test.

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional  // Use caution when trying to prove real commits.
class EnrollmentApiIT {
    // ...
}
```

With synchronous same-thread `MockMvc`, the test transaction can wrap the service/repository calls. JDBC assertions in that same transaction observe **uncommitted** data, and everything rolls back when the method finishes. That pass does not prove the production service commits on its own when real requests arrive.

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, HTTP requests typically run on another thread; the test's transaction **does not automatically propagate** to the server thread. Test rollback will not undo server-committed data, so fixtures require explicit cleanup.

### Testing rollback at the right boundary

Suppose the service saves the enrollment and then the outbox writer throws an error:

```text
Given: Learner and OPEN course committed in test PostgreSQL
When:
  - Send POST /api/enrollments to real controller/service
  - After writing enrollment, outbox writer fails before commit
Then:
  - API returns contract-defined error
  - No enrollment committed
  - No outbox event committed
```

The objective is verifying the **business transaction**, not a test transaction. Fault induction must be clear: a real DB constraint, intentional fault injection at the adapter, or a specific error condition. Mocking the whole repository proves only exception handling, not PostgreSQL rollback.

## 9. Spring TestContext cache and Testcontainers lifecycle make failures seem random

Spring TestContext caches `ApplicationContext` by configuration. Test classes with equivalent cache keys can share singletons, datasources, and beans. Meanwhile, Testcontainers `static @Container` is normally managed per **test class**, not guaranteed to outlive an ApplicationContext reused across other classes.

A real failure sequence:

1. Class A starts PostgreSQL container A; context is created with datasource A.
2. After A, container A stops while the context remains in Spring's cache.
3. Class B has an equivalent configuration/cache key yet declares container B.
4. B accidentally receives the cached context holding datasource A, hitting `connection refused` or querying the wrong instance.

This is a **test infrastructure lifecycle bug**, not evidence of a controller or service business bug.

### Sound design

- For test groups sharing a context, use a container with a matching lifecycle or separate contexts matching each container.
- Fixtures use unique UUIDs; never rely on class ordering or leftover data.
- Use `@DirtiesContext` only when the context genuinely cannot be reused safely; this annotation **does not delete databases or Kafka topics**.
- Never wrap every test in global cache resets or SQL `TRUNCATE` during parallel execution.
- Never use `Thread.sleep` to mask readiness or non-deterministic consumer timing; wait on observable conditions with a timeout.

## 10. Security mismatch: web slice passes, full context returns 401/403

A frequent scenario:

```text
Web slice:
  Given @WithMockUser(roles = "STUDENT")
  When POST /api/enrollments with invalid JSON
  Then 400 (Bean Validation)

Full application:
  Given request without a valid bearer token
  When POST /api/enrollments
  Then 401 (authentication) or 403 (authorization/CSRF)
```

These two outcomes do not contradict each other: **security preconditions differ**.

To compare fairly:

1. Use the same identity and permissions across both tests.
2. Ensure requests carry a CSRF token if filter policy requires it; distinguish browser-form flows from stateless bearer APIs.
3. Keep the full security filter chain when testing auth and HTTP contracts.
4. If using `@WithMockUser` to focus on validation, state clearly that JWT decoding/token verification is out of scope.
5. Add separate integration tests through the embedded server or security adapter for bearer tokens when end-to-end security must be proven.

**Do not fix this by disabling all security in the full test and claiming auth works.** That merely alters test conditions to dodge the error.

## 11. External dependencies and messaging are proven only with real boundaries

The full application can fail because of the Kafka broker or external HTTP client even while web/JPA slices pass. You do not have to cram every dependency into one test, yet critical boundaries must have evidence.

| Boundary | What slices usually skip | What the integration test must do | Oracle |
| --- | --- | --- | --- |
| Service → outbox | Web slice mocks service; JPA slice skips service | Call real API/service, write PostgreSQL transaction | Enrollment and outbox post-commit |
| Outbox publisher → Kafka | Repository slice checks only outbox row | Run real publisher to Kafka Testcontainers | Consumer probe reads right topic/key/payload |
| Kafka → listener/consumer | Direct handler call skips broker | Produce message to real topic, listener handles it | DB side effects, retry/DLQ, and idempotency |
| Service → partner HTTP | Web slice mocks use case; client slice may differ in config | Real HTTP adapter calls WireMock/HTTP stub | URL, headers, JSON, timeouts, error mapping |
| Cross-service contract | Tests use handcrafted payloads differing from real schema | Use matching schema versions/contracts | Consumer and producer both decode cleanly |

### Kafka: pay attention to async behavior

A Kafka test should use Testcontainers or a broker matching deployment. A test producer can send a record with unique `eventId`/`correlationId` and await consumer processing with Awaitility:

```java
// Assertion pattern: data/producer/consumer constructed within the test.
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(accessQueries.countGranted(eventId)).isEqualTo(1)
    );
```

Never use fixed `Thread.sleep` as proof a message was processed. For negative assertions (**no side effect**), wait for a completion signal (such as status, ack/DLQ) before concluding absence.

### HTTP stubs: do not mock the very client under test

Mocking `PartnerAccessClient` inside a web slice is valid for the controller contract. To test the client adapter itself, keep the real HTTP client, point its base URL to WireMock or MockWebServer, and assert both the outgoing request and parsed result. Stub tests do not prove the production partner is online; that belongs to contract/smoke tests in another controlled environment.

## 12. Triage workflow: when slices pass yet the full test fails

### Step 1 — Determine whether failure occurs before or inside the test method

- **Context fails to boot:** read `Failed to load ApplicationContext` and the `Caused by` chain first: missing bean, circular dependency, condition/profile, datasource, migrations, Kafka listener, client config.
- **Test method runs and assertions fail:** compare requests/fixtures, real beans vs. mocks, transactions, and observed data.
- **Fails only in CI:** inspect Docker/runtime, image versions, resources, timeouts, context cache, and parallel state.

### Step 2 — Write down the slice path and full path

```text
Web slice passes:
  MockMvc → Controller → [mock EnrollmentUseCase] → 201 response

Repository slice passes:
  Repository → [slice-chosen DataSource] → entity saved

Full test fails:
  MockMvc → Security → Controller → Service → Repository
                                          → OutboxWriter
                                          → PostgreSQL
```

Parts unique to the full path or configured differently are the **primary suspect zone**.

### Step 3 — Compare effective configuration, not just YAML files

Check:

- `@ActiveProfiles`, `application-test.yml`, and runtime property values.
- Actual datasource (PostgreSQL vs. H2 metadata), migration history/schema, transaction manager.
- Whether the injected main bean is a real instance or a Mockito/test double.
- Security filters, authentication principals, and CSRF.
- Feature flags/conditional beans, schedulers/publishers/listeners.
- Kafka bootstrap/topic/schema, HTTP client base URL, timeouts, and stub mappings.
- Cache/singleton state, context reuse, and Testcontainers lifecycles.

### Step 4 — Use minimal checks to isolate the cause

| Full-test symptom | First check | Common fix |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | Bean graph, component scan, conditional properties | Fix production config/beans; do not mock blindly |
| `401` or `403` instead of `400`/`201` | Security principal, token, CSRF, and filter chain | Align request/test auth preconditions |
| `500` because DB table/column missing | Flyway/Liquibase and real datasource | Run migrations on same schema, fix SQL |
| `409` in full test while web slice expected `201` | Fixture data, business duplicate, DB unique constraint | Fix preconditions or logic; do not bypass rules |
| `201` yet no outbox row | Service/outbox writer/transaction bean | Assert both writes, verify rollback |
| DataJpa slice passes, full test has transaction bug | Proxy/AOP/self-invocation, test transaction | Test service via Spring bean and fault injection |
| Kafka listener breaks startup | Broker/topic/serializer/conditional bean | Supply real broker or disable intentionally when out of scope |
| Fails only when running full suite | Cache, singletons, shared fixtures, stopped container | Isolate state/context/container lifecycles |
| Fails only in CI | Images/Docker/timeouts/resources | Pin versions, await readiness, preserve logs |

### Step 5 — Classify root cause before fixing

Distinguish three categories:

1. **Application bug:** missing real bean, broken transaction, wrong JSON schema, broken business rule.
2. **Test bug:** over-scoped mock, bad fixture, test transaction masking commit, wrong query assertion, test order dependence.
3. **Environment bug:** missing Docker, container not ready, migrations skipped, differing profile/secret/URL.

Never “fix” everything by raising timeouts, adding mocks to full tests, or disabling filters. Fix the exact category of root cause.

## 13. Using a testing matrix to fill gaps between slices

Every fault should be caught at the **lowest boundary capable of detecting it accurately**, while keeping targeted assembled paths in full context.

| Scenario | Web slice | JPA slice | Full app/assembled | Specialized Kafka/HTTP |
| --- | --- | --- | --- | --- |
| DTO invalid UUID → `400` | **Primary** | No | Optional smoke for full mapping | No |
| Controller maps exception → `409` | **Primary**, with mock service | No | **Needed** if real exception/transaction differs | No |
| Real unique constraint | No | **Primary**, real PostgreSQL | Can add API race/duplicate | No |
| Atomic enrollment and outbox | No | Insufficient | **Primary** | No |
| Security chain and role mapping | Partial | No | **Needed** per real config | Token/network tests optional |
| Kafka serializer/topic/ack | No | No | Insufficient if asserting only outbox | **Primary** |
| HTTP client timeouts/retries | No | No | Insufficient if client mocked | **Primary** |
| Full bean wiring | Insufficient | Insufficient | **Primary** (context load + execution) | Dependency-dependent |
| Context cache and parallel state | Partial | Partial | **Needed** suite/lifecycle tests | Yes if resources shared |

**Sound strategy:** many fast slice tests to pinpoint faults well; fewer yet deliberate full-context tests verifying **cross-layer contracts**; targeted broker/HTTP adapter tests by risk, without cramming everything into one giant end-to-end test.

## 14. “False green” signals in code review

| In test code | Question reviewers should ask |
| --- | --- |
| `@WebMvcTest` + `@MockitoBean` use case | Is this only a controller contract or claiming the DB committed? |
| `@DataJpaTest` without specifying datasource | Is the test hitting PostgreSQL or an embedded DB? Which migrations ran? |
| `@SpringBootTest` + `assertThat(context).isNotNull()` | Does any business test exercise the real service/repository? |
| `@Transactional` on an API integration test | Are assertions reading uncommitted data held by the test transaction? |
| `verify(mockPublisher).publish(...)` | Did any real broker receive an event? |
| `consumer.handle(event)` | Were listener registration, deserializer, and topic verified? |
| `when(httpClient.call(...))` | Did the real HTTP adapter send URL/headers/body? |
| `@DirtiesContext` everywhere | Is leaking singleton/fixture state being hidden by resetting contexts? |
| `Thread.sleep(...)` for Kafka | Is there an observable completion condition with timeout instead? |
| `SELECT COUNT(*) FROM enrollments` with no ID | Could this count rows from another test? |
| `integration` tag on a mock-only test | Do names/tags reflect real exercised boundaries? |

## 15. CI: keeping execution fast while retaining integration evidence

Spring Boot Test and Testcontainers incur startup cost, yet you must not strip out assembled tests solely to optimize runtime.

### Suggested tiering

1. **Unit + slice tests** running fast on every pull request: pure business rules, controller validation, serializers, small JPA queries.
2. **API-to-PostgreSQL full-context** running in integration CI: fewer scenarios yet representative of writes, duplicates, rollbacks, and outbox.
3. **Kafka/HTTP adapter integration** running when producers/consumers/clients change or in the required integration suite: topics/schemas/retries, timeouts/error mapping.
4. **Smoke/staging** checking what local slice/full tests do not simulate: ports, gateways, TLS, DB roles, and sandbox dependencies.

### Managing infrastructure and data

- Use PostgreSQL Testcontainers with pinned image/version, real migrations, and unique UUID fixtures.
- When using Spring TestContext caching, ensure container lifecycles are never shorter than reused datasources/contexts.
- Separate `@ActiveProfiles("test")` and properties intentionally; never run tests with production secrets.
- For Kafka, use unique event/correlation IDs and clear topics/groups; await async processing via conditions.
- For HTTP stubs, reset mappings/request journals between tests when sharing an instance.
- Under parallel runs, avoid table-wide `TRUNCATE` or global cache clears that disrupt other tests.
- Archive reports of tests **actually executed**, failures, skipped counts, and startup/migration/container logs; never rely on “BUILD SUCCESSFUL” if the integration suite never ran.

### Selecting tests with JUnit Platform

```java
@Tag("integration")
@Tag("database")
@SpringBootTest
class EnrollmentApiToDatabaseIT {
    // ...
}
```

In Gradle you can use `useJUnitPlatform { includeTags("integration") }` in the integration task and `excludeTags("integration")` in the fast task; Maven typically uses Surefire/Failsafe or tag/pattern filters. **Tags control discovery only**; they do not automatically wire a test to real infrastructure. The build must be configured so the integration task **actually runs and fails on errors**.

## 16. Practical Exercise: tracing the gap between slices

A team submits this report:

> “Web slice returns `201`; JPA slice saves enrollments fine. Yet after assembling the app, `POST /api/enrollments` returns `500`, the `enrollment` table gets a row, and the `outbox` table has no event.”

Additional information:

- The web slice mocks `EnrollmentUseCase`.
- The JPA slice uses PostgreSQL and rolls back at the end of each test.
- The production service has a public `createEnrollment()` method internally calling `saveWithOutbox()` annotated with `@Transactional`.
- The outbox writer can throw an exception when a payload field is missing.
- Previously, the full integration test asserted only HTTP `201` without checking the DB.

### Requirements

1. Explain why both slices still pass.
2. Identify the missing boundary with a path diagram.
3. Propose one **success** test and one **rollback failure** test.
4. Distinguish a self-invocation bug, an outbox payload bug, and a bean configuration bug.
5. Specify which assertions must execute against real PostgreSQL.

### Reference Solution Guide

| Step | Action | Evidence |
| --- | --- | --- |
| 1 | Keep web slice verifying JSON, validation, and status mapping with mock service | Controller contract unchanged |
| 2 | Keep JPA slice verifying entities/constraints on real PostgreSQL | Persistence contract unchanged |
| 3 | Write `@SpringBootTest` + `@AutoConfigureMockMvc` + Testcontainers without mocking service/repository/outbox | Real bean wiring and invocation path exercised |
| 4 | Send valid request, assert `201`, `ACTIVE` enrollment, and one outbox event | Proves API → DB chain per contract |
| 5 | Induce outbox failure before commit, send request through real service/controller | Tests the use case's transaction rollback |
| 6 | Assert **no** enrollment/event remains for the request ID after failure | Catches partial commits |
| 7 | Inspect self-invocation and transaction proxy; fix service transaction boundary design when needed | Fixes root cause instead of dodging with mocks |

**Academic note:** whether self-invocation drops a transaction still depends on how Spring AOP/transactions are configured. Tests must reproduce the real call path and observe post-failure state rather than guessing from annotations alone.

### Self-Evaluation Questions

1. Why doesn't `@WebMvcTest` returning `201` prove PostgreSQL was written to?
2. When might a `@DataJpaTest` not use real PostgreSQL?
3. What three defect classes can arise on controller → service → repository seams that two slices miss?
4. Why can `@Transactional` on a test class create a “false green” for commits?
5. Is `@SpringBootTest` booting its context enough to prove Kafka receives messages?
6. When the full test returns `401` yet the web slice returns `400`, which preconditions should be compared?
7. Why can an outbox query joined on enrollment ID miss orphaned events?
8. How do you distinguish a bean wiring bug from Docker/PostgreSQL not being ready?
9. Can a test using a Mockito bean inside a full context still be an integration test? Which limits must be documented?
10. How do you organize required CI suites to keep fast feedback without skipping assembled tests?

## 17. Checklist when reviewing a “slice passes, full fails” test

- [ ] Identified the exact **entry point** and which beans/infrastructure each test actually executes.
- [ ] Have a path map comparing slice vs. full, showing which adapters/beans were mocked or excluded.
- [ ] Inspected the root exception when the full context fails to boot.
- [ ] Datasource, PostgreSQL engine, migrations, and transaction manager use the intended configuration.
- [ ] Principals, security filters, CSRF, and JSON converters share matching preconditions for comparison.
- [ ] Service, repository, and outbox writer are real beans if transactions/DB are in scope.
- [ ] Test does not use test transaction rollback as proof the application committed.
- [ ] Assertions use an independent oracle: response and durable data/events keyed by the request ID.
- [ ] If testing Kafka, test really produces/consumes through a broker; if testing HTTP, real adapter calls a stub.
- [ ] Fixtures have unique UUIDs; cleanup never deletes other tests' data.
- [ ] Context caching, mutable singletons, and Testcontainers lifecycles do not make the suite order-dependent.
- [ ] Async tests use completion conditions and bounded timeouts rather than inferring from `Thread.sleep`.
- [ ] CI genuinely discovers and runs required integration tests, reporting test counts and preserving logs.

## 18. Summary

**A green slice test is valuable evidence for the exact parts that slice actually loaded and executed—not a certificate that the entire application integrates properly.** Faults commonly hide where mocks cut off service paths, bean wiring differs, AOP/transactions bypass proxies, databases/migrations are non-equivalent, security/serializers differ in config, or background messaging runs only in the full context. Keep slice tests small to isolate faults quickly, add full-context integration tests traversing **critical business boundaries**, use PostgreSQL/Kafka Testcontainers, independent fixtures, and post-commit oracles, and compare effective configuration whenever discrepancies appear. Once you know exactly which evidence each green check represents, your Spring Boot test suite becomes both fast and genuinely dependable in CI.
