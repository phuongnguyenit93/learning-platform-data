# Big Bang, Top-Down, Bottom-Up, and Hybrid Approaches

## 1. What Does an Integration Strategy Decide?

Once components have passed unit tests, they can still fail when working together: an API may map an error code incorrectly, a service may pass wrong data to a repository, a database migration may be missing a constraint, a message may carry the wrong schema, or an HTTP client may handle timeouts improperly. An **integration testing strategy** is how you choose **the order in which components are assembled**, **the boundaries verified at each step**, and **how to substitute components that are not yet ready**.

In the **Integration Strategy** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we examine four common approaches:

1. **Big bang:** assemble multiple components at once and test the overall flow.
2. **Top-down:** start from high-level orchestration/entry points and progressively connect lower-level components.
3. **Bottom-up:** verify foundational components first, then assemble upward toward orchestration/entry layers.
4. **Combined (hybrid/sandwich):** combine top-down and bottom-up, or integrate by functional slice based on risk level.

These strategies are about **sequencing and fault isolation**, not four different frameworks or four different levels of accuracy. Regardless of the chosen approach, integration testing must verify real interactions across API, service, database, messaging, and external dependencies at meaningful boundaries. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation mechanisms are tools to implement the strategy; the tools themselves do not dictate the strategy.

### Learning Objectives

After this lesson, you will be able to:

- Explain the implementation, benefits, costs, and risks of each strategy.
- Distinguish a **stub** (playing the role of a called component) from a **driver** (playing the role of a calling component).
- Choose an assembly order suited to the dependency graph, readiness level, and technical risk.
- Design staged test points with Spring TestContext, JUnit, and Testcontainers.
- Build a combined approach that runs stably and is easy to diagnose in CI.

## 2. A Running Example System

Suppose the learning platform has a **learner enrollment in a course** use case. Illustrative contract:

- `POST /api/enrollments` accepts `learnerId`, `courseId`.
- `EnrollmentService` checks enrollment eligibility and prevents duplicate enrollments.
- `EnrollmentRepository` stores the enrollment in `ACTIVE` status in PostgreSQL.
- In the same transaction, the application writes an `EnrollmentCreated` event to the outbox table.
- `OutboxPublisher` publishes the event to Kafka after commit.
- `AccessGrantConsumer` receives the event and calls an external HTTP API to grant learning access; the consumer must handle receiving the same event again safely.

```mermaid
flowchart LR
    Client["Client"]
    API["A. REST Controller"]
    Service["B. Enrollment Service"]
    Repo["C. Repository Adapter"]
    Pg[("D. PostgreSQL + Outbox")]
    Publisher["E. Outbox Publisher"]
    Kafka[("F. Kafka")]
    Consumer["G. Access Grant Consumer"]
    External["H. External HTTP API"]

    Client --> API --> Service --> Repo --> Pg
    Service -->|"write outbox in same transaction"| Pg
    Pg --> Publisher --> Kafka --> Consumer --> External
```

In this lesson, the letters **A–H** are component labels used to compare strategies. This is an illustrative architecture; it does not imply that a production system always has these exact components or endpoint names.

### Business Contracts to Preserve Across Every Strategy

| Scenario | Observable Outcome |
| --- | --- |
| Valid enrollment | Returns `201 Created`, with one `ACTIVE` enrollment and one committed outbox event. |
| Duplicate enrollment | Returns `409 Conflict`, with no duplicate enrollment or event added. |
| Outbox write failure in transaction | Both enrollment and outbox changes are rolled back. |
| Broker temporarily unavailable | Committed business data is not lost; outbox retains the information for replay. |
| Consumer receives the same `eventId` twice | Only one valid access-grant effect is produced. |
| External API timeout | Client applies the defined timeout/retry/error policy; does not wait indefinitely. |

Because these contracts exist at different boundaries, **no single assertion** — such as checking only HTTP `201` — is sufficient to prove the entire flow.

## 3. Two Key Substitution Techniques: Stubs and Drivers

When assembling a system incrementally, a component may not yet be developed or may not yet be stable enough to run with tests. We need to clearly understand two roles:

| Technique | Who Does It Replace? | Typical Usage | Example |
| --- | --- | --- | --- |
| **Stub/fake** | Dependencies that the component under test **calls down/out to** | Top-down and boundary-specific tests | `FakeEnrollmentRepository` returning controlled data; WireMock acting as a partner server. |
| **Driver/test harness** | The component that **calls into** the component under test | Bottom-up | JUnit calling `EnrollmentRepository` directly before the REST controller exists. |

A mock can act as a stub and allow call verification, but asserting `verify(repository).save(...)` does **not** prove the database committed. Similarly, a driver can be a JUnit test method, a test CLI, or an experimental HTTP client; it acts as the caller to trigger the component under verification.

**Principle:** only substitute components outside the boundary that the test is trying to prove. If the goal is correctness of JPA mapping and unique constraints, PostgreSQL must run for real. If the goal is HTTP status mapping in the controller, the service can be replaced with a stub.

## 4. Big Bang: Assemble Everything First, Then Test

### 4.1. Implementation

Wait until components A–H are ready, spin up an integration environment with the API, database, Kafka, and external HTTP service or an equivalent environment. Then run end-to-end scenarios.

```mermaid
flowchart TB
    A["A. Controller"] --> Merge["Assemble in one batch"]
    B["B. Service"] --> Merge
    C["C–D. Persistence"] --> Merge
    E["E–F. Messaging"] --> Merge
    G["G–H. Consumer + HTTP"] --> Merge
    Merge --> Test["Run overall flow test suite"]
```

For example: a test sends `POST /api/enrollments`, observes the PostgreSQL record, waits for the event through Kafka, and verifies that the learning access system receives the request. With valid input data, the flow can show that the components work together according to the end-to-end contract.

### 4.2. Advantages

- Simulates multiple concurrent interactions in an already assembled system.
- Requires little intermediate driver or stub development if all dependencies and environments are already available.
- Useful for **final integration confirmation** or running a small number of smoke tests before release.

### 4.3. Disadvantages and Risks

- **Late defect detection:** a contract change at C may only surface after all of A–H are integrated.
- **Difficult root-cause localization:** an HTTP `500` could originate from the controller, transaction, SQL, event schema, broker, or external system.
- **Heavy environment dependencies:** waiting for the broker, database, and multiple services slows CI feedback.
- **Hard to keep data independent:** multiple tests may concurrently modify enrollments, topics, or partner accounts, causing flaky failures.
- **Accumulated fix cost:** when many changes land together, it is hard to identify which commit broke a contract.

Big bang is not inherently bad; it has a role when a system is small with few connection points or for a final overall verification pass. However, if a flow has many high-risk integration points, relying solely on big bang typically makes defect detection and fixing too late.

### 4.4. What Should Be Verified in a Big Bang Run?

Do not check only that the “request succeeded.” You need cross-service trace/request IDs, centralized logs, assertions on post-commit data state, event IDs, and final processing outcomes. If the flow is asynchronous, wait for an **observable condition** with a timeout instead of a fixed `Thread.sleep`.

## 5. Top-Down: Assemble from Orchestration Down to Infrastructure

### 5.1. Typical Sequence

Start from the API/controller and use case to verify control flow, request/response data, and business branches. Lower-level dependencies that are not yet ready are replaced with stubs. Then progressively replace them with real adapters and real infrastructure.

```mermaid
flowchart TD
    T1["T1: Real A + B; C–H substituted per scope"] --> T2["T2: Real A + B + C + D PostgreSQL"]
    T2 --> T3["T3: Real E + F Kafka; H may still be a stub"]
    T3 --> T4["T4: G + H integrated in a controlled environment"]
```

In T1, if both controller and service actually run, orchestration business logic can be verified. If only `@WebMvcTest` is run with a mocked service, T1’s scope **only proves the web adapter**; a separate test is needed to prove service logic. Top-down does not allow inferring that a dependency has been tested simply because its stub returned the right answer.

### 5.2. Example of a Top-Down Step

When the HTTP adapter already exists but the repository and database are not yet ready, request binding and contract-compliant error mapping can be verified using a Spring MVC slice test:

```java
// Illustrative example: assumes controller calls EnrollmentUseCase
// and DuplicateEnrollmentException is mapped to HTTP 409.
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    EnrollmentUseCase useCase;

    @Test
    void duplicateEnrollmentMapsToConflict() throws Exception {
        UUID learnerId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();
        given(useCase.enroll(learnerId, courseId))
            .willThrow(new DuplicateEnrollmentException());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"learnerId":"%s","courseId":"%s"}
                    """.formatted(learnerId, courseId)))
            .andExpect(status().isConflict());
    }
}
```

The snippet assumes the application’s interfaces and exceptions already exist; JUnit, Spring MVC test, and Mockito imports are needed according to the project. `@MockitoBean` is available in Spring Framework 6.2+ (commonly paired with Spring Boot 3.4+); older projects can use `@MockBean`. This is a **web adapter test** within a top-down progression, not yet evidence for a real database or real Kafka.

### 5.3. Where Is It Strong, Where Is It Weak?

**Well-suited** when API contracts, orchestration flows, business rules, and client responses are risks that need early verification, and database/messaging teams or external systems are not finished yet. It gives early feedback on user-facing behavior and avoids waiting on the entire system.

**Limitations:** many stubs can create a false sense of successful integration. A stub returning a valid enrollment does not prove SQL, transactions, or event serialization are correct. You need a schedule to replace stubs with real connections, contract tests to cross-check stub assumptions, and cross-boundary tests once dependencies are ready.

## 6. Bottom-Up: Verify Foundations First, Assemble Upward

### 6.1. Typical Sequence

Test persistence adapters, migrations, and message serializers using JUnit drivers. Then assemble services with repositories and transactions, and finally expose the API and user flows.

```mermaid
flowchart TD
    B1["B1: Real C + D PostgreSQL; JUnit as driver"] --> B2["B2: Real E + F publisher/broker; JUnit as driver"]
    B2 --> B3["B3: B + real persistence/outbox"]
    B3 --> B4["B4: A + B + already verified adapters"]
```

The sequence in the diagram is an example. The persistence and messaging branches can often be tested in parallel if independent; the key idea is **building evidence from foundational components before assembling up to orchestration flows**.

### 6.2. Example of Testing at the Foundational Layer

Before a controller exists, real PostgreSQL can still be verified using Testcontainers and `JdbcTemplate`. Example illustrating a unique constraint invariant:

```java
@Testcontainers
@DataJdbcTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class EnrollmentConstraintIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void oneLearnerCannotEnrollTwiceInSameCourse() {
        UUID learnerId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        // Assumes schema/migration has foreign keys; columns per example.
        jdbc.update("INSERT INTO learners(id) VALUES (?)", learnerId);
        jdbc.update("INSERT INTO courses(id) VALUES (?)", courseId);
        jdbc.update("""
            INSERT INTO enrollments(id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """, UUID.randomUUID(), learnerId, courseId);

        assertThatThrownBy(() -> jdbc.update("""
            INSERT INTO enrollments(id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """, UUID.randomUUID(), learnerId, courseId))
            .isInstanceOf(DuplicateKeyException.class);
    }
}
```

This example is based on the Spring Data JDBC test slice `@DataJdbcTest` (requiring the corresponding dependency), Testcontainers, JDBC driver, and real migrations. If the application uses JPA, it can be switched to `@DataJpaTest` or an appropriate `@SpringBootTest`, paying attention to flush timing. For many projects, the unique constraint must be enforced by SQL migrations. This test proves the database engine and schema enforce the invariant, but **does not yet prove** that the service maps the error to `409`.

### 6.3. Where Is It Strong, Where Is It Weak?

**Well-suited** when major risks lie in migrations, constraints, SQL queries, serialization, message brokers, or complex adapters. Defects are found early and are usually easy to isolate: a failing repository test is unlikely to be caused by the controller.

**Limitations:** lower-layer components may work properly in isolation while user flows still break. Passing database tests do not prove JSON handling, validation, service-opened transactions, or appropriate HTTP status codes. Hand-crafted driver requests may also miss conditions enforced by the real controller. You must integrate up to the application and entry layers to confirm overall correctness.

## 7. Combined Approach (Hybrid/Sandwich)

### 7.1. Both Directions Meet at Defined Boundaries

**Sandwich integration** is the traditional variant: one branch progresses downward from controller/service, the other progresses upward from database/messaging, and both connect in the middle layer. On systems with multiple adapters, a combined approach typically adds **vertical slices**: pick a high-risk feature, wire the parts that must be proven for real, and substitute parts outside scope.

```mermaid
flowchart TB
    Top["Upper branch: API → use case<br/>Request/response and orchestration"]
    Bottom["Lower branch: PostgreSQL, outbox, broker<br/>Schema, transaction, serializer"]
    Seam["Integration seam: service ↔ repository/outbox<br/>Data + error + transaction contract"]
    Slice["Real slice: API → service → PostgreSQL"]
    Event["Separate verification: outbox → Kafka → consumer"]
    Top --> Seam
    Bottom --> Seam
    Seam --> Slice
    Seam --> Event
```

In the learning platform example:

1. The API team verifies validation, responses, and error handling of A–B using a stub for the repository.
2. The persistence team verifies C–D using PostgreSQL Testcontainers and independent fixtures.
3. The messaging team verifies E–F using Kafka Testcontainers; the consumer side has separate tests with an HTTP stub for H.
4. Once contracts align, run **real A–B–C–D** to prove the API creates both the enrollment and outbox record in a transaction.
5. Run the **outbox–Kafka–consumer** flow with condition-based waiting; add a small set of A–H smoke tests on an integration environment.

This approach is usually more economical than booting every dependency on every PR while still producing real evidence at high-risk points.

### 7.2. The Seam Is Where Contracts Must Be Explicit

For `EnrollmentService ↔ EnrollmentRepository`, clarify:

- Input/output: which IDs are passed, what data is returned, and how null/optional values are handled.
- Errors: which business exception and HTTP status a unique constraint violation translates into.
- Transaction: whether enrollment and outbox actually commit/roll back together.
- Timing: whether data is readable right after the API responds or awaits flush/commit.

For `OutboxPublisher ↔ Kafka ↔ Consumer`, clarify:

- Topic, event name, key, schema version, and serialization format.
- `eventId` used for deduplication; how the consumer handles retries.
- Conditions for marking an event published and handling mid-flight broker failures.

Only when tests on both sides agree on the same contract is the seam trustworthy. Stubs or fakes must represent meaningful error cases, not just the happy path.

### 7.3. Hybrid Is Risk-Driven Integration Planning

You do not need an equal split of tests or time between top-down and bottom-up. For instance, if historical bugs keep appearing in migrations and concurrent enrollments, prioritize real PostgreSQL from the start. If the system exposes a public API to many clients, verify JSON, status codes, and backward compatibility early. If Kafka is the newest piece, invest in schema/consumer and replay tests before running end-to-end.

**The success condition for hybrid** is having a list of integration seams, owners for each contract, criteria for “stub replaced with real connection,” and re-verification tests across that boundary.

## 8. Comparison Table and How to Choose

| Criterion | Big Bang | Top-Down | Bottom-Up | Hybrid |
| --- | --- | --- | --- | --- |
| Order | Assemble most components together | Orchestration/entry → lower dependencies | Infrastructure/adapters → orchestration/entry | Bidirectional or by slice |
| Common substitution | Little substitution if everything is ready | **Stubs** for unready dependencies | **Drivers** for unready callers | Both at clear boundaries |
| Early defect detection in | Mostly once the overall flow is built | Entry contracts, orchestration flow | SQL, constraints, serializers, adapters | Risk-prioritized boundaries |
| Fault localization | Hard on large systems | Good per step, weak in stubbed parts | Good in foundational layers | Good with independent tests and seams |
| Upfront environment cost | High if all dependencies are needed | Low–medium | Low–medium per adapter | Medium, investment across multiple test levels |
| Specific risk | Defects and dependencies pile up at the end | Stubs hide infrastructure bugs | Missing verification of user behavior | Requires contract and boundary management |
| Best suited for | Final smoke tests, very small systems | Critical API flows, unavailable dependencies | Complex infra/adapters, risky migrations | Multi-service/dependency systems needing early CI feedback |

### A Simple Decision Rule

Do not start by asking “which strategy is best?” Look at three facts:

1. **Dependency graph:** which component depends on which, and where are the hard-to-substitute connection points?
2. **Dominant risk:** do entry interface defects, transaction/database bugs, event/message issues, or external integrations cause the most damage?
3. **Readiness and CI cost:** what can run for real today; what only has stubs/contracts, and what are deployment/test times?

Decision examples:

- **A small utility of 2–3 modules with few dependencies:** big bang alongside unit tests can work, provided fault diagnosis remains straightforward.
- **Mobile API fixed, repository still in development:** top-down to lock down the HTTP contract first; swap stubs for real PostgreSQL once the adapter is ready.
- **PostgreSQL schema upgrade or Kafka serializer change:** bottom-up to catch engine and schema bugs before activating the full flow.
- **Multi-service platform with flaky external dependencies:** hybrid, combining real boundary tests with a few full-flow smoke tests.

## 9. Putting Strategy into JUnit, Spring TestContext, and Testcontainers

The tooling does not force a single strategy. In Spring Boot, different test classes prove different layers of interaction:

| Test Goal | Suggested Tools | Components Actually Proven |
| --- | --- | --- |
| Top-down: HTTP mapping | `@WebMvcTest`, `MockMvc`, `@MockitoBean` | MVC routing, JSON, validation, error mapping |
| Bottom-up: repository | `@DataJpaTest` / `@DataJdbcTest`, PostgreSQL Testcontainers | SQL/JPA mapping, schema, constraints |
| Bottom-up: messaging | Kafka Testcontainers + real producer/consumer | Topic, serializer, broker, delivery/consumption |
| Hybrid: API-to-DB | `@SpringBootTest`, `@AutoConfigureMockMvc`, PostgreSQL Testcontainers | Controller → service → transaction → database/outbox |
| Hybrid: outbound HTTP | Real HTTP client adapter + WireMock | HTTP request, response, timeout, retry per contract |
| Big bang smoke | Integration environment + HTTP client + state observation | Selected cross-system flows after deployment |

**Example seam test in hybrid:** uses Spring context, API adapter, service, and real PostgreSQL without requiring the broker to run when the API responds. Instead of verifying a mocked `publish()`, the test verifies the outbox was committed:

```java
// Integration test pseudocode — fixtures and APIs depend on the project.
@Test
void enrollmentRequestCommitsStateAndOutbox() throws Exception {
    // given: test fixture creates fresh learnerId and courseId in PostgreSQL
    mvc.perform(post("/api/enrollments")
            .contentType(APPLICATION_JSON)
            .content(enrollmentJson(learnerId, courseId)))
        .andExpect(status().isCreated());

    // then: read DB via JDBC to verify post-request outcome
    Integer enrollmentCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM enrollments
        WHERE learner_id = ? AND course_id = ? AND status = 'ACTIVE'
        """,
        Integer.class, learnerId, courseId);

    Integer outboxCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_events
        WHERE aggregate_id IN (
          SELECT id FROM enrollments
          WHERE learner_id = ? AND course_id = ?
        ) AND event_type = 'EnrollmentCreated'
        """,
        Integer.class, learnerId, courseId);

    assertThat(enrollmentCount).isEqualTo(1);
    assertThat(outboxCount).isEqualTo(1);
}
```

This test requires project-matching fixtures and schema, `@SpringBootTest`, `@AutoConfigureMockMvc`, `MockMvc`, `JdbcTemplate`, and datasource configuration pointing to PostgreSQL Testcontainers. The snippet illustrates the assertion approach, not a standalone compilable test without an application.

Another test can pre-seed an outbox record, run the publisher + Kafka container, and wait for a test consumer to receive the expected `eventId`, key, and payload. This split reflects **two contracts with different observation points**: database commit and asynchronous message publication.

### Transactions and Observation Boundaries

If you want to verify actual commit results, be careful with `@Transactional` on the test class. With `MockMvc` in the same thread, the test’s transaction may wrap application operations and pass even when a real commit never occurred. With a real server running on another thread, test rollback will not necessarily clean up data created by the request. Use test-specific data and query through an independent connection when post-commit evidence is required.

Add failure-path tests: when writing to the outbox fails, both enrollment and outbox must roll back; on duplicate enrollment, the unique constraint must hold and the adapter must return the business error per contract. Asserting only `201` is insufficient.

## 10. Step-by-Step Rollout into CI

For a learning platform growing in component count, hybrid can be adopted as the default strategy in layers as follows. This is a **recommended order**, not a mandatory rule.

| Stage | Tests | When to Run | Pass Criteria |
| --- | --- | --- | --- |
| 1. Early feedback | Unit tests + web adapter/contract tests | Every commit/PR | Logic and API contracts stable |
| 2. Foundational components | PostgreSQL/Testcontainers, repository, migrations | Every relevant PR; prioritize in main CI | Queries, constraints, rollbacks correct |
| 3. Integration seams | API-to-DB, outbox, Kafka publisher/consumer | PR/integration CI | Real interactions at boundaries verified |
| 4. External dependencies | HTTP client with server stub, contract tests | PR/integration CI | Request/response/error/timeout match contract |
| 5. Final confirmation | Small A–H smoke suite | Post-deployment or scheduled | Critical business journeys work |

When a test fails, a diagnostic order reduces fix time:

1. **Web test red:** check routing, DTOs, validation, exception mapping.
2. **Database test red:** check migrations, driver, SQL, indexes, unique constraints, transactions.
3. **API-to-DB seam red while both above are green:** check mapping between service and adapter, transaction scope, and how errors are caught/transformed.
4. **Messaging test red:** check schema, topic/key, ack, retry, consumer group, idempotency.
5. **Only smoke test red:** check environment config, URLs, secrets, cross-service contract versions, and dependency availability.

These deductions are initial investigation directions, not a guarantee that the root cause lies in only one layer.

### Fixtures and Data Isolation

To keep tests repeatable locally and in CI:

- **Each test owns its data:** use random IDs/separate namespaces and avoid order dependence.
- **No shared mutable state** across parallel tests; for Kafka, isolate `consumer group`, topic, or correlation ID per test.
- **Use a production-like database engine** where SQL/constraints matter; do not automatically swap PostgreSQL for H2 if engine differences are a risk.
- **Manage container lifecycle** compatibly with Spring TestContext caching; avoid cached contexts pointing to stopped containers.
- **Wait by condition**, such as Awaitility with a bounded timeout when waiting for a consumer or publisher; avoid hardcoded `Thread.sleep`.
- **Emit readable diagnostics:** request ID, event ID, failed query/assertion, service/container logs. Never log secrets.

CI must have Docker or a compatible runtime for Testcontainers. If an external dependency is unavailable, do not turn every PR into a live test against the real partner: use an HTTP stub with a clear contract and a separate contract/smoke verification pass.

## 11. Common Mistakes When Choosing a Strategy

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Running everything at once is enough” | Hard to tell what broke when many components change together | Add small boundary tests before full-flow smoke tests |
| “Top-down green means the database is right” | Stubs hide SQL, transaction, and constraint bugs | Wire real adapters and add API-to-DB tests |
| “Bottom-up green means the API is right” | Missing checks for request/response, validation, exception mapping | Add web adapter tests and API flows |
| Stubs always return happy path | Fails to test timeouts, duplicates, broker errors, and retries | Model error branches according to the contract |
| Using a driver to call repository directly and concluding the use case works | Skips application service orchestration rules | Wire service and repository to test behavior |
| Kafka test expects event immediately after HTTP `201` | Flaky tests due to async processing | Separate outbox commit assertion from publish; wait by condition with timeout |
| No stage exit criteria | Stubs stay forever, seams never tested for real | State the contract and tests that must pass before removing stubs |
| Shared test data | Collisions across runs, CI workers, or parallel tests | Independent fixtures, unique IDs, and controlled cleanup |

## 12. Strategy Design Exercise

Suppose in a sprint:

- The enrollment API already has the `201` / `409` contract, but database migrations are new.
- The Kafka publisher and consumer are being developed by two teams.
- The external access-grant API in the test environment occasionally times out.
- The CI pipeline only has time budget to run a small number of containers concurrently.

**Requirement:** choose a testing sequence that catches defects early while still proving the business flow.

**A reasonable hybrid plan:**

1. Write web adapter tests for valid requests, missing JSON fields, and duplicates; substitute the service in a controlled way to verify HTTP status codes.
2. Run PostgreSQL Testcontainers to verify migrations, unique constraints, and repositories; create a dedicated rollback test for enrollment/outbox.
3. Wire REST → service → PostgreSQL/outbox using Spring TestContext and `MockMvc`; verify `201`, `409`, record counts, and post-commit state.
4. Independently run Kafka Testcontainers to verify topics, schemas, publisher/consumer, and duplicate-handling effects; use an HTTP stub to test partner timeouts.
5. Connect the outbox publisher to the consumer in a dedicated test; finally use a small smoke suite on the deployed environment to verify the A–H flow.

The key checkpoint is **never confusing what was stubbed with what ran for real**. A passing `@WebMvcTest` only verifies the adapter; a working unique constraint in PostgreSQL only verifies persistence; the API-to-DB test bridges the two pieces of evidence to verify behavior across service and transaction boundaries.

### Self-Assessment Questions

1. Why does big bang tend to increase root-cause investigation time when multiple services are involved?
2. If the controller exists but PostgreSQL is not yet ready, which strategy lets you verify the HTTP contract first? Which dependencies need stubbing?
3. If you suspect a migration created the wrong unique constraint, why should you test bottom-up with real PostgreSQL?
4. In a publisher test, which components can play the role of driver and stub?
5. When hybrid connects two branches, which contracts must be re-verified at the seam?
6. Why does an API test returning `201` not prove an event reached Kafka?

**Conclusion:** big bang gives a whole-flow view but surfaces bugs late; top-down protects entry behavior and contracts early; bottom-up checks foundations and adapters first; hybrid combines evidence around the riskiest boundaries. Choose a strategy based on the dependency graph, readiness, and actual risks, then use JUnit, Spring TestContext, Testcontainers, and isolated fixtures to turn the integration order into reliable CI tests.
