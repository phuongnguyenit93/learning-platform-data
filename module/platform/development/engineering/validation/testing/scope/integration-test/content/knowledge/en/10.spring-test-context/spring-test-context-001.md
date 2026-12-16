# The Role of ApplicationContext in Spring Integration Testing

## 1. The Core Problem: Individual Java Classes Are Correct, Yet the Application Still Fails

A unit test can instantiate `EnrollmentService` with `new`, pass a fake repository, and verify that `enroll()` succeeds. Yet in deployment, the same learner enrollment use case can fail because Spring cannot find a bean, injects the wrong implementation, points the datasource to the wrong PostgreSQL instance, fails to apply the transaction interceptor, or has mismatched Kafka serializer configuration. Those defects lie in **how components are assembled and operate together**, not merely in the algorithm of a single class.

In a Spring application, **`ApplicationContext` is the IoC (Inversion of Control) container that manages beans, dependency injection, configuration, and component lifecycles**. Integration testing uses Spring TestContext to create or reuse a context, connect test configuration to real infrastructure, and exercise the same execution paths used in production.

This lesson belongs to the **Spring TestContext** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module: designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable execution in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Explain how `ApplicationContext` manages beans, configuration, dependency injection, AOP proxies, and lifecycles.
2. Distinguish between **a test that creates a context**, **a test that invokes a service bean**, and **a test that truly crosses the API–database–messaging boundaries**.
3. Choose `@SpringBootTest`, `@WebMvcTest`, `@DataJpaTest`, or `@ContextConfiguration` based on the evidence you need to gather.
4. Use `@ActiveProfiles`, `@DynamicPropertySource`, and Testcontainers to wire a Spring context to a real PostgreSQL instance.
5. Design fixtures, assertions, and transactions for an API-to-database test that does not produce a "false green."
6. Understand the context cache mechanism and the impact of bean overrides, `@DirtiesContext`, and container lifecycles on CI stability.

## 2. What Jobs Does ApplicationContext Perform?

`ApplicationContext` extends the `BeanFactory` concept and provides an environment that manages Spring-configured objects. Instead of the test manually constructing every object with `new`, Spring creates and wires beans based on configuration, component scanning, auto-configuration, profiles, and property sources.

### Responsibilities That Matter for Integration Tests

| Responsibility | Example in the enrollment application | Failure a context-backed test can help uncover |
| --- | --- | --- |
| **Bean creation and management** | `EnrollmentController`, `EnrollmentService`, `EnrollmentRepository` | Missing bean, bean fails to initialize |
| **Dependency injection** | Controller receives service, service receives repository and outbox writer | Wrong implementation, bean fails to satisfy dependency |
| **Reading effective configuration** | Datasource URL, active profile, HTTP client timeout, Kafka bootstrap servers | Test is using H2 or a different endpoint than expected |
| **Scope/lifecycle management** | Singleton service, bean initialization, cleanup on context close | Bean uses wrong scope, startup fails to complete |
| **AOP and transaction proxies** | `@Transactional` wraps enrollment and outbox writes | Call takes a path where transaction is not applied |
| **Web/security integration** | MVC routing, validation, security filter, exception handler | API maps wrong status, request is unexpectedly blocked |
| **Infrastructure integration** | DataSource, `JdbcTemplate`, JPA, Kafka producer/consumer | Broken wiring to real dependencies |
| **Events and framework extensions** | Application events, bean post-processors, converters, listeners | Configuration or runtime coordination errors |

**Not every context contains all of the above.** A context created by `@WebMvcTest` mainly contains web-related components; `@DataJpaTest` focuses on persistence; `@SpringBootTest` attempts to load the full application configuration according to the specified conditions and options.

### Bean Graph and Verifiable Boundaries

Consider the enrollment flow in a learning platform:

```mermaid
flowchart LR
    Client["HTTP client"] --> Filter["Security / MVC filters"]
    Filter --> Controller["EnrollmentController bean"]
    Controller --> Service["EnrollmentService bean<br/>@Transactional proxy"]
    Service --> Repo["EnrollmentRepository bean"]
    Service --> Outbox["OutboxWriter bean"]
    Repo --> PG[("PostgreSQL")]
    Outbox --> PG
    PG --> Publisher["OutboxPublisher bean"]
    Publisher --> Kafka[("Kafka")]
    Kafka --> Consumer["AccessConsumer bean"]
    Consumer --> HTTP["PartnerHttpClient bean"]
    HTTP --> Partner["Partner API"]

    Context["Spring ApplicationContext<br/>bean registration + configuration + wiring"] -.-> Controller
    Context -.-> Service
    Context -.-> Repo
    Context -.-> Publisher
    Context -.-> Consumer
```

Beans, transaction interceptors, and adapters can be managed by Spring, whereas PostgreSQL, Kafka, and the partner API are **systems outside the context**. Spring only manages the beans that connect to them; a successful `ApplicationContext` startup does not prove that the database or broker performed the business operation correctly.

## 3. Spring TestContext Bridges JUnit and ApplicationContext

The Spring TestContext Framework provides mechanisms to prepare the environment for tests: loading or reusing an `ApplicationContext`, injecting dependencies into the test instance, handling lifecycle callbacks, and supporting test transactions, SQL scripts, profiles, and test configuration.

With JUnit Jupiter, `SpringExtension` is the standard integration layer. Spring Boot's `@SpringBootTest` annotation already integrates `SpringExtension`, so you generally do not need to declare `@ExtendWith(SpringExtension.class)` on the same class.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant E as SpringExtension / TestContextManager
    participant C as ApplicationContext
    participant DB as PostgreSQL Testcontainer
    participant T as Test method

    J->>E: Prepare test instance/lifecycle
    E->>C: Load or retrieve context from cache
    C->>C: Apply config, create beans, wiring, proxies
    C->>DB: Datasource + migration when config requires
    E->>J: Inject @Autowired into test instance
    J->>T: @BeforeEach → @Test
    T->>C: Call API/service bean
    C->>DB: Real SQL/transaction
    DB-->>T: Verifiable state
    J->>E: Complete callbacks/lifecycle
```

This is a **conceptual** sequence, not an exact depiction of every internal callback. The container is started before the datasource needs to connect, and Spring may **retrieve an already cached context** instead of building a new one for each test. Test listeners may perform work before or after a test method, such as `@Sql` or test transactions.

### Four Things That Should Not Be Conflated

- **JUnit test instance:** the test class object holding `@Autowired` fields and `@Test` methods; by default, JUnit Jupiter creates a new instance per test method.
- **`ApplicationContext`:** the Spring bean graph, which can be cached and reused across multiple test methods or classes with equivalent configuration.
- **Database/broker container:** an independent infrastructure process whose lifecycle is managed by Testcontainers or another mechanism.
- **Business data:** database records, messages, and mutable state; reusing a context does not automatically isolate this data.

Therefore, **a new test instance does not mean a new context**, and **a new context does not mean a clean database** if multiple tests point to the same DB or container.

## 4. Choosing the Right Context Type for Your Goal

An annotation that loads a larger context does not automatically make a test more valuable. Choose which parts must run for real based on the contract you need to prove:

| Goal | Typical configuration | Components loaded / verified | Limitations |
| --- | --- | --- | --- |
| Web mapping, JSON, validation, error handler | `@WebMvcTest` + `MockMvc` + controlled collaborator beans | MVC slice, controller, filters depending on config | Does not prove real service/database if mocked |
| Repository, JPA mapping, constraints | `@DataJpaTest` + real DB | Persistence slice, entity manager, repository | Does not go through MVC or service |
| Service + transaction + DB | `@SpringBootTest` + PostgreSQL container | Service bean, proxy, repository, and datasource | Does not prove HTTP mapping if calling service directly |
| API → service → PostgreSQL | `@SpringBootTest` + `@AutoConfigureMockMvc` + real DB | MVC → service → persistence → DB | `MockMvc` does not open a real TCP socket |
| Real HTTP to embedded server | `@SpringBootTest(webEnvironment = RANDOM_PORT)` | Real port/server and exercised application flow | Requires HTTP client/test auth, uses more resources |
| Plain Spring Framework, selective config | `@SpringJUnitConfig` or `@ContextConfiguration` + `SpringExtension` | Beans from selected configuration | Does not automatically enable all Spring Boot auto-configurations |
| Events through Kafka broker | Suitable context + Kafka Testcontainers | Selected producer/serializer/broker/listener | Must publish real record, not just invoke handler |
| Outbound HTTP adapter | Context with real client + HTTP stub server | HTTP client config, request/response, retry | Does not prove the production partner behaves correctly |

### 4.1. `@SpringBootTest`: Loading Application Configuration

```java
@SpringBootTest
class ApplicationWiringIT {
    @Autowired ApplicationContext context;
    @Autowired EnrollmentService service;

    @Test
    void applicationHasEnrollmentServiceBean() {
        assertThat(context.getBean(EnrollmentService.class)).isNotNull();
        assertThat(service).isNotNull();
    }
}
```

The example assumes `EnrollmentService` exists and the Spring Boot application is appropriately configured; imports are omitted. The test above only shows that the context can create the service bean. It **does not prove** that HTTP requests work, that transactions commit, or that SQL is correct.

By default, `@SpringBootTest` uses a `MOCK` web environment when an appropriate web application is present; to use `MockMvc`, `@AutoConfigureMockMvc` is usually added. If you need to test a real network server, choose `RANDOM_PORT` and an appropriate client.

### 4.2. `@WebMvcTest`: Intentionally Smaller Context

```java
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerWebTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    EnrollmentUseCase useCase;

    @Test
    void invalidUuidIsRejectedBeforeUseCase() throws Exception {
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
}
```

The example uses `@MockitoBean` (Spring Framework 6.2+, typically available from Spring Boot 3.4+); older versions typically use `@MockBean`. When security is enabled, you must set up a valid test principal or configure it so the request reaches MVC: if the filter rejects with `401/403` beforehand, the test has not proven UUID binding. **Mocking the use case here is appropriate** because the target is the web adapter; it would be wrong to conclude from this result that PostgreSQL is verified.

### 4.3. `@DataJpaTest`: Slice Context and Database

```java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class EnrollmentRepositoryIT {
    @Autowired EnrollmentRepository repository;

    @Test
    void mappingReadsEnrollment() {
        // Use PostgreSQL Testcontainers and fixtures matching the real schema.
    }
}
```

`@DataJpaTest` typically wraps tests in a transaction and rolls back after each method; an embedded datasource may be auto-configured or swapped in depending on dependencies and configuration. `replace = NONE` prevents swapping the test datasource for an embedded DB when you want to use a PostgreSQL container. Configuring the annotation alone is **not enough**: you still must supply a real datasource, run the corresponding migrations, and assert on the data.

### 4.4. Spring Without Boot

```java
@SpringJUnitConfig(classes = EnrollmentComponentConfig.class)
class EnrollmentComponentIT {
    @Autowired EnrollmentService service;

    @Test
    void contextWiresService() {
        assertThat(service).isNotNull();
    }
}
```

`@SpringJUnitConfig` combines `SpringExtension` and `@ContextConfiguration`; it is useful when you only need a single configuration class rather than the entire Spring Boot application. This is helpful for component contract tests, though omitting configuration can also **skip** bean wiring or auto-configuration used in real deployments.

## 5. Evidence from ApplicationContext: Three Distinct Levels of Verification

It is important to distinguish between checks that are often given similar names:

| Level | Act and assert | What can be concluded | What cannot be concluded |
| --- | --- | --- | --- |
| **Context-load smoke** | Context initializes, beans are injected | Basic graph configuration does not break in the test environment | Business API, DB commit, published events |
| **Component integration** | Call real service bean, then assert on repository/DB | Wiring, AOP/transactions, and adapters on the call path | HTTP mapping/security if not going through MVC |
| **Boundary integration** | Send `MockMvc`/HTTP, read PostgreSQL, wait for events when in scope | Real interaction chain across the chosen boundaries | Parts still mocked/stubbed or outside scope |

For example, `@SpringBootTest` might load the entire application while the test only performs `assertThat(service).isNotNull()`. That is still primarily a **context-load smoke** test, not an API-to-database test. Conversely, a slice test backed by real PostgreSQL can provide stronger evidence for SQL risks, even though the context is smaller.

**Naming rule:** describe the entry point, behavior, and oracle. `postEnrollmentCommitsStateAndOutbox` communicates far more clearly than `contextLoads` when the goal is verifying enrollment.

## 6. Loading Configuration into ApplicationContext: Environment, Profiles, and Property Sources

`ApplicationContext` uses an `Environment` to resolve properties from Spring Boot-supported sources, such as `application.yml`, profile-specific configuration, environment variables, system properties, and test overrides. **The effective value depends on precedence order**, not necessarily on the contents of any single YAML file.

### 6.1. `@ActiveProfiles` Selects a Configuration Branch

```java
@SpringBootTest
@ActiveProfiles("test")
class EnrollmentProfileIT {
    @Autowired Environment environment;

    @Test
    void testProfileIsActive() {
        assertThat(environment.acceptsProfiles(
            Profiles.of("test"))).isTrue();
    }
}
```

When the `test` profile is active, Spring Boot can load `application-test.yml` alongside other configuration sources. A test should **know why** a profile is selected: to use sandbox credentials, disable out-of-scope scheduled jobs, or select an HTTP stub base URL.

An anti-pattern is a test profile that disables all security, transactions, or publishers and then claims to have verified those very features. A profile that differs from production is only justified when the differences **deliberately narrow test scope**, and other tests cover the omitted parts.

### 6.2. `@DynamicPropertySource` Connects to Containers with Dynamic Ports

Testcontainers typically assigns host JDBC ports dynamically. Therefore, you cannot assume PostgreSQL is always at `localhost:5432`. `@DynamicPropertySource` registers suppliers so Spring uses the address provided by the container.

```java
@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class EnrollmentPostgresContextIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;

    @Test
    void datasourceReallyUsesPostgreSQL() {
        String productName = jdbc.execute(
            (ConnectionCallback<String>) connection ->
                connection.getMetaData().getDatabaseProductName()
        );

        assertThat(productName).isEqualTo("PostgreSQL");
    }
}
```

This example requires Spring Boot Test, Testcontainers JUnit Jupiter/PostgreSQL, the PostgreSQL JDBC driver, and `JdbcTemplate`; include the corresponding imports. `@DynamicPropertySource` puts connection info into the **Spring Environment**—it does not create tables or seed data. Once the datasource is configured, the application still needs migrations and fixtures.

If the project uses Spring Boot 3.1+ with `spring-boot-testcontainers`, you can use `@ServiceConnection` for supported containers to automatically supply connection details:

```java
@Container
@ServiceConnection
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
```

This is an **alternative or intentionally complementary way to supply connection details** depending on the framework; avoid registering conflicting sources simultaneously for the same datasource. `@ServiceConnection` requires compatible dependencies/versions and does not run migrations by itself.

### 6.3. Verifying Effective Configuration Through Behavior

```java
String url = environment.getProperty("spring.datasource.url");
assertThat(url).contains("jdbc:postgresql:");
```

Asserting on property reads is useful for diagnostics, but it does not prove that the service actually writes to the expected database. Combine it with a real JDBC query or an API-to-database test; avoid printing full URLs containing credentials or secrets to logs on failure.

## 7. End-to-End Example: Spring Context Wiring REST, Service, Transaction, and Real PostgreSQL

Suppose the system has the following illustrative contract:

- `POST /api/enrollments` accepts two UUIDs `learnerId` and `courseId`; a valid enrollment returns `201 Created` and JSON with `status: ACTIVE`.
- `EnrollmentService` verifies that the course is open and prevents duplicate enrollments.
- `EnrollmentRepository` persists the enrollment in PostgreSQL.
- `OutboxWriter` writes an `EnrollmentCreated` event in **the same transaction**.
- Duplicate enrollment is rejected with `409 Conflict`; no additional enrollment or event is created.
- The schema has tables `learners(id,email)`, `courses(id,code,status)`, `enrollments(id,learner_id,course_id,status)`, and `outbox_events(aggregate_id,event_type,...)`.

This example is **illustrative learning code based on an assumed contract**, not a runnable project without controllers, services, migrations, entities, and security configuration.

### 7.1. Map of Components That Must Run for Real

```mermaid
flowchart TD
    J["JUnit @Test<br/>MockMvc.perform(POST)"] --> MVC["Spring MVC / Controller"]
    MVC --> S["Service bean<br/>transaction proxy"]
    S --> R["Repository bean"]
    S --> O["OutboxWriter bean"]
    R --> DB[("PostgreSQL Testcontainer")]
    O --> DB
    Q["JdbcTemplate assertion"] --> DB
    C["Spring ApplicationContext"] -.-> MVC
    C -.-> S
    C -.-> R
    C -.-> O
```

In this test, we verify API-to-PostgreSQL and the outbox record. It is **not required** for the Kafka publisher or external HTTP service to run in this context: you can configure out-of-scope background processors so they do not immediately consume the outbox. However, you must not mock the repository or outbox writer and then claim the transaction has been verified.

### 7.2. Sample JUnit Integration Test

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
@ActiveProfiles("test")
@AutoConfigureMockMvc
class EnrollmentApplicationContextIT {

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

        // Arrange: create only precondition data on test PostgreSQL.
        jdbc.update(
            "INSERT INTO learners(id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test"
        );
        jdbc.update(
            "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN"
        );
    }

    @Test
    void postEnrollmentCommitsStateAndOutbox() throws Exception {
        // Act: go through real Spring MVC, controller, service, and repository.
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("ACTIVE"));

        // Assert: committed state, not querying a mock repository.
        UUID enrollmentId = jdbc.queryForObject(
            """
            SELECT id FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            UUID.class, learnerId, courseId
        );

        String state = jdbc.queryForObject(
            "SELECT status FROM enrollments WHERE id = ?",
            String.class, enrollmentId
        );

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE aggregate_id = ?
              AND event_type = 'EnrollmentCreated'
            """,
            Integer.class, enrollmentId
        );

        assertThat(state).isEqualTo("ACTIVE");
        assertThat(events).isEqualTo(1);
    }

    @Test
    void duplicateRequestDoesNotCreateAnotherRowOrEvent()
            throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isCreated());

        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson()))
            .andExpect(status().isConflict());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId
        );

        Integer events = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM outbox_events
            WHERE event_type = 'EnrollmentCreated'
              AND aggregate_id IN (
                SELECT id FROM enrollments
                WHERE learner_id = ? AND course_id = ?
              )
            """,
            Integer.class, learnerId, courseId
        );

        assertThat(rows).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }

    private String requestJson() {
        return """
            {"learnerId":"%s","courseId":"%s"}
            """.formatted(learnerId, courseId);
    }
}
```

### 7.3. Interpreting the Value of This Test Accurately

1. **`ApplicationContext` initializes the real graph:** controller, service, repository, transaction manager, datasource; if bean wiring is broken, the context may fail to start.
2. **Testcontainers provides a real database:** `@DynamicPropertySource` injects the dynamic JDBC URL into Spring. Migrations (Flyway/Liquibase if present) must apply the schema before fixtures are created.
3. **`MockMvc` exercises MVC:** requests go through JSON binding, controller, and service in-process. It does not open a real TCP socket.
4. **Spring AOP/transactions are invoked via bean proxies:** service operations may be wrapped in a transaction depending on application configuration.
5. **JDBC oracle reads the DB:** a `201` response is not enough; we verify that both the enrollment and the outbox event are present.
6. **The duplicate test uses the real API path:** asserts that no extra row or event is created when the request is resent.

**Note:** ensure security permits test requests with an appropriate principal. If a background job might publish/delete outbox records while the test reads the DB, control that lifecycle/policy within test scope or adjust the oracle. Never disable the **outbox writer** itself, as it is one of the components under test.

### 7.4. Independence of the Oracle

If an event is written with the wrong `aggregate_id`, counting by enrollment ID will fail to find the expected event and the test will fail (good). However, if a bug writes an orphan event with a different ID after a rejected request, a query joining only existing enrollments might **miss** that event. When business rules require "no event for a rejected command," store `requestId`/`commandId` in the outbox and assert independently by that ID. The oracle must be chosen to catch the target defect.

## 8. AOP and Transactions: Why Calling Beans Through the Context Matters

Spring typically enforces `@Transactional` via proxies or configured AOP mechanisms. When another component invokes a method on a **Spring-managed proxy**, the interceptor gets a chance to start or join a transaction before the method runs.

```java
@Service
class EnrollmentService {
    private final EnrollmentRepository repository;
    private final OutboxWriter outboxWriter;

    EnrollmentService(EnrollmentRepository repository,
                      OutboxWriter outboxWriter) {
        this.repository = repository;
        this.outboxWriter = outboxWriter;
    }

    @Transactional
    public UUID enroll(EnrollCommand command) {
        UUID enrollmentId = repository.insert(command);
        outboxWriter.insertEvent(enrollmentId, "EnrollmentCreated");
        return enrollmentId;
    }
}
```

This example assumes the business interfaces/classes exist. When the controller injects `EnrollmentService` from the context and calls `enroll`, Spring can apply the transaction interceptor. However, if a test manually does `new EnrollmentService(repository, outboxWriter)`, it bypasses Spring's proxy and transaction infrastructure.

### Calling a Method Within the Same Object (*Self-Invocation*)

```java
public void process(EnrollCommand command) {
    enroll(command); // call within the same instance
}

@Transactional
public UUID enroll(EnrollCommand command) {
    // ...
}
```

In standard proxy-based Spring AOP mode, calling `this.enroll(...)` **does not pass through the proxy**, so the annotation on the internally invoked method may not start a transaction as expected. A unit test that constructs the object manually also fails to verify this mechanism. An integration test invoking the real entry point exposes transaction bugs when you intentionally exercise a rollback branch.

Do not assume every method annotated with `@Transactional` is always proxied; details such as proxy mode, internal calls, visibility, and transaction manager all matter.

### Verifying Genuine Rollback

Suppose the service inserts an enrollment, but writing to the outbox fails within the same transaction. By contract, **both changes must roll back**.

```text
Given: valid learner and course in PostgreSQL
When:
  - API calls real service bean
  - repository inserts enrollment
  - outbox writer raises a controlled error before commit
Then:
  - response reflects the error per API contract
  - no enrollment is committed
  - no outbox event is committed
```

Inject the fault at the right point in the business flow; the level of evidence differs depending on whether you use a **real adapter hitting a constraint error** or **fault injection in the outbox adapter**. Mocking the entire persistence layer may test exception handling, but it does not prove PostgreSQL rollback.

## 9. Test Transactions Are Not Use-Case Transactions

Spring TestContext supports `@Transactional` on test methods and classes. In repository slice tests, it can open a transaction before the test and automatically roll back afterward; this is a convenient isolation mechanism when you only need to verify mappings, queries, flushes, or constraints.

However, in an API-to-database test, placing `@Transactional` on the test can create **false evidence about commits**:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional // Be careful when you want to prove a real commit.
class EnrollmentApiIT {
    // ...
}
```

- `MockMvc` typically handles requests synchronously on the same thread as the test. The test's transaction may wrap the application call; JDBC assertions can still read **uncommitted** changes, and everything is rolled back after the test.
- With an embedded HTTP server running on a separate thread (`RANDOM_PORT`), the test's transaction **does not propagate** to the server request, so rolling back on the test side will not clean up data committed by the server.
- If a service executes asynchronously or a Kafka listener runs on a different thread, the transaction context likewise does not propagate across threads.

**Reliable design:** create fixtures with explicit transaction/commit; do not wrap the entire API test in a test transaction if the goal is durable persistence; invoke the API or service via Spring beans; observe the data after the business transaction completes using an independent read.

### `@Sql` in Spring TestContext

`@Sql` can execute scripts before or after a test according to the Spring-managed lifecycle:

```java
@Test
@Sql(
    scripts = "/db/testdata/open-course.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
void createsEnrollmentWithPreparedFixture() {
    // API call and assertions...
}
```

An `ISOLATED` script runs in its own transaction, committed by the configured transaction manager, making the fixture visible to incoming requests. Only load data **after migrations have created the schema**; running SQL fixtures via `PostgreSQLContainer.withInitScript` before Flyway may fail because tables do not yet exist.

Avoid overusing `DELETE ALL` or `TRUNCATE CASCADE` in cleanup if parallel tests share a DB; prefer unique UUIDs and namespaces, or separate DBs/schemas per test group.

## 10. Context Caching: Performance Benefits and State Risks

Initializing a Spring `ApplicationContext` can be expensive due to component scanning, auto-configuration, connection pools, and migrations. Spring TestContext **caches contexts** during a test run so that tests with equivalent configurations do not have to rebuild every bean.

### Factors That Cause Distinct Contexts

| Factor | Consequence for cache or test behavior |
| --- | --- |
| Configuration classes/locations and context loader | May produce a different cache key |
| Active profiles `@ActiveProfiles` | Different profiles result in differently configured contexts |
| Test property sources, properties | Test values/configs may result in a distinct context |
| Context customizers, bean overrides | `@MockitoBean` and test configs can fragment the cache |
| `@DynamicPropertySource` method | Contributes to customizers/cache key; dynamic values require lifecycle care |
| Parent/child context hierarchy | Increases complexity for caching and dirtying contexts |
| `@DirtiesContext` | Marks the context to be closed/evicted from cache instead of reused |

**An easily overlooked point:** resetting business data does not require discarding the `ApplicationContext`. A context can be safely reused if beans have compatible configuration and fixtures are independent. Conversely, two classes that appear identically configured but use **different stopped containers** may reuse a stale datasource if container lifecycles do not align.

### Container Lifecycles and Context Caching Must Align

Example failure scenario:

1. Class A defines a `static @Container` PostgreSQL instance; after running, container A stops.
2. Spring TestContext still caches a context whose datasource points to A's port.
3. Class B matches the cache key and inadvertently reuses that context, even though it expects container B.
4. B's queries encounter connection refused or connect to the wrong instance.

Approaches to consider depending on suite scale:

- **Shared container with a sufficiently long lifecycle** across classes and stable configuration, while isolating fixtures between classes/tests.
- **Dedicated context per configuration/container** when dynamic values genuinely differ; use `@DirtiesContext` where appropriate.
- **Do not unconditionally rely on context caching** when tests alter bean definitions/properties per class or inherit `@DynamicPropertySource` whose supplier returns different values.

Do not use `@DirtiesContext` as a way to clean up business data in every test: it is slow, forces the context and connection pool to rebuild, and still does not clear the external database.

### Context Cache Is Not Global CI Memory

The cache operates per JVM/execution process and framework configuration; it is not shared across multiple Gradle forks or CI runners. Do not rely on the cache to synchronize external resources. Conversely, do not assume two separate tasks will always use the same bean instance merely because they share identical annotations.

## 11. Mocks and Test Beans: Controlling Scope Without Losing Evidence

One of Spring TestContext's strongest capabilities is replacing or adding beans in the test context. This serves both as a dependency isolation tool and as a common source of "false green" tests.

### Three Options

| Option | When appropriate | When inappropriate |
| --- | --- | --- |
| **Mock/spy bean** (`@MockitoBean`, `@MockitoSpyBean` where supported) | Testing controller mapping or how a service handles errors from an out-of-scope dependency | Testing SQL, transactions, brokers, or HTTP clients where the bean under verification is itself mocked |
| **`@TestConfiguration`** | Defining a fixed `Clock`, HTTP stub base URL/config, or helper test beans | Silently replacing real services/persistence when intending to verify production wiring |
| **Real production beans** | Integration tests across real boundaries; Spring injects production wiring | Unsafe or unavailable external dependencies that require deliberate stubbing |

For example, to test an HTTP client adapter, keep the real client bean and point its URL to WireMock. Replacing the HTTP client itself with a mock prevents testing request serialization, headers, timeouts, or response mapping.

### Impact on Caching

Test classes using different combinations of mock beans can produce distinct context configurations and reduce cache reuse. When the goal is solely testing an HTTP controller, `@WebMvcTest` is typically cheaper and clearer than loading the whole application and arbitrarily mocking multiple beans.

**Rule:** before adding `@MockitoBean`, ask "does this bean lie **inside the boundary** this test claims to prove?". If yes, mocking it likely invalidates the test's value.

## 12. ApplicationContext and Asynchronous Dependencies

A Spring context may manage `KafkaTemplate`, listener containers, schedulers, or application event listeners. The mere presence of those beans **does not prove** that messages traverse the broker successfully.

### Kafka: Context Startup ≠ Broker Processed the Event

A consumer integration test requires:

```text
Given:
  Real Kafka container running, topic created
  Spring context with listener + schema-matching deserializer
  PostgreSQL fixture and unique eventId/correlationId
When:
  Test producer sends event through the broker to the target topic
Then:
  Listener receives and processes it; DB outcome matches contract
  Duplicate event produces no second business side effect
```

Simply calling `consumer.handle(event)` on a Spring bean tests handler logic but **does not** verify listener registration, topic, group, serialization, or offset/ack behavior. When verifying a producer, send from the real publisher to Kafka Testcontainers and inspect the record using a consumer probe.

Wait for asynchronous work using an observable condition and a bounded timeout, for example:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(accessQueries.countGranted(eventId)).isEqualTo(1)
    );
```

This pattern uses Awaitility; `accessQueries`/`eventId` are assumed to belong to the project fixture. Avoid fixed `Thread.sleep` calls. To assert **absence of side effects**, wait for a signal that the message was processed/terminated (offset/ack, DLQ, or state) before concluding.

### Outbound HTTP: Client-Configured Context ≠ Production Partner

In tests, a Spring context can inject the real `PartnerHttpClient`, while its base URL property points to an HTTP stub server. The test sends requests through the adapter and verifies URL, headers, JSON, timeouts, and retries. It verifies **client integration against a simulated server**, not that the real partner API is healthy; that requires controlled contract or smoke tests.

## 13. ApplicationContext Loading Errors and How to Diagnose Them

The message `Failed to load ApplicationContext` is a **generic symptom**, not a single root cause. Read the underlying exception chain and classify by phase.

| Symptom | Likely cause | Investigation steps |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` | Bean not scanned, disabled by profile/conditional, missing config | Inspect packages, active profiles, and bean definitions |
| `NoUniqueBeanDefinitionException` | Multiple implementations of the same type, ambiguous injection | Check `@Qualifier`/`@Primary` and the bean graph |
| `BeanCreationException` | Constructor/init callback or dependency failed | Follow `Caused by` chain down to the root error |
| DB `Connection refused` on context startup | Datasource points to wrong port/host; container not ready | Inspect `@DynamicPropertySource` and container lifecycle |
| Flyway migration fails before test | Invalid schema/migration or unclean DB | Read SQL error/migration history, do not ignore startup errors |
| `@WebMvcTest` missing service bean | Slice does not load services like a full context | Mock/import an appropriate bean when out of web scope |
| `MockMvc` returns `401/403` instead of `400` | Security filter rejects before validation | Set up a test principal fitting the goal |
| Test uses H2 despite expecting PostgreSQL | Datasource replaced by embedded DB or overridden by property | Query `DatabaseProductName` metadata, verify datasource |
| SQL fails only in CI | Engine/version/schema/locale differs from dev environment | Pin image, run real migrations, collect container logs |
| Subsequent class fails after prior class passes | Cached context points to stopped container or shared state | Fix context/container lifecycle and fixture isolation |
| Every class recreates context despite similar config | Profiles/mock beans/dynamic overrides differ | Compare context customizers and configurations |
| Test passes even though business logic did not commit | Test-level `@Transactional` masks state | Invoke API/service outside test transaction and verify commit |

### Isolation Procedure

1. **Error before test method runs?** Check container startup, context initialization, bean wiring, migrations, and profiles.
2. **Context starts, but API does not reach service?** Check security, request mapping, validation, and controller advice.
3. **Service runs, but DB state is wrong?** Check transaction proxy, real datasource, schema, queries/constraints, and fixtures.
4. **DB is right, but Kafka/HTTP fails?** Verify broker, topic, serializer, listener, HTTP stub/URL, and retry policy.
5. **Fails only in CI?** Compare image versions, resources, clock/locale, cache lifecycle, parallelism, and logs—do not reflexively increase sleeps.

A green context-load test eliminates **one class of failures**, but it does not replace tests that traverse each business boundary.

## 14. Keeping ApplicationContext Tests Stable and Cost-Effective in CI

### Isolate Fixtures Instead of Constantly Recreating Contexts

- Generate a unique UUID per test, prepare learners/courses explicitly, and do not rely on data from a previous test.
- Query the DB using the exact IDs created; avoid `findFirst()` and unfiltered queries.
- Do not wipe entire shared tables when tests run in parallel; clean up selectively or use separate schemas/databases.
- Keep the test instance, Spring context, DB container, and business data as **four distinct lifecycle scopes**.

### Manage Startup Time and Scope Coverage

- Prefer `@WebMvcTest` for JSON/HTTP errors and `@DataJpaTest` for JPA mappings; use `@SpringBootTest` when you need to test **real wiring** across multiple beans.
- Use PostgreSQL Testcontainers for tests needing production-like SQL/constraints/transactions.
- Use Kafka Testcontainers or HTTP stubs only when the broker/client is genuinely in scope; do not drag every dependency into a simple test.
- Use test profiles deliberately; do not disable the very features under test.
- Wait for container readiness and async completion with finite timeouts and log on failure.
- Avoid mutating static state, system properties, or global feature flags that leak into other tests.

### Gradle/JUnit Platform and Test Grouping

Example of grouping integration tests with JUnit Jupiter:

```java
@Tag("integration")
@Tag("database")
@SpringBootTest
class EnrollmentApplicationContextIT {
    // ...
}
```

Gradle can configure `useJUnitPlatform { includeTags("integration") }` for an `integrationTest` task and `excludeTags("integration")` for a fast task. With Maven, Surefire/Failsafe can use `*Test`/`*IT` patterns or corresponding filters.

**Prerequisite:** the test must actually be discovered and executed by the build task. Class names like `*IT`, `@Tag`, or Spring annotations do not automatically make it a required CI check. Verify that reports show executed test counts and fail when integration tests fail; do not just read "BUILD SUCCESSFUL."

## 15. Practice Exercise: Choosing the Right Context and Spotting "False Greens"

The development team has the following tests:

```java
// A. Only proves the context has the bean
@SpringBootTest
class EnrollmentContextSmokeTest {
    @Autowired EnrollmentService service;
    @Test void contextLoads() {
        assertThat(service).isNotNull();
    }
}

// B. Runs only the controller via web slice
@WebMvcTest(EnrollmentController.class)
class EnrollmentWebTest {
    @MockitoBean EnrollmentUseCase useCase;
    // @Test: MockMvc checks HTTP 400/409
}

// C. Calls manually constructed service, outside any context
class EnrollmentServiceTest {
    @Test void enrolls() {
        EnrollmentService service =
            new EnrollmentService(fakeRepository, fakeOutbox);
        // assert business result
    }
}
```

**Question:** If production is failing because a PostgreSQL unique constraint is missing and `@Transactional` is not applied properly, which of A/B/C is sufficient to prove the system handles duplicate enrollments safely? Why?

**Hint:** None of the above is sufficient. You need a **service-to-PostgreSQL** or **API-to-PostgreSQL** test where the service and repository are injected from `ApplicationContext`, the database/migrations run on real PostgreSQL, fixtures are isolated, and state is checked after commit. To prove HTTP returns `409`, the entry point must go through MVC rather than calling the service directly. To catch race conditions, you need concurrent request tests against the unique constraint in the real database.

### Designing Additional Coverage

| Need to prove | Context and entry point | Assertion |
| --- | --- | --- |
| Controller receives request and maps errors | `@WebMvcTest` + `MockMvc` | HTTP status/JSON, service only called on valid input |
| Service has a real transaction proxy | `@SpringBootTest`, invoke bean via context | Inject outbox error, verify PostgreSQL rollback |
| Schema unique constraint is correct | `@DataJpaTest` or `@SpringBootTest` + PostgreSQL Testcontainers | Duplicate INSERT fails; final row count is accurate |
| API creates enrollment and outbox | `@SpringBootTest` + `@AutoConfigureMockMvc` + PostgreSQL | `201`, `ACTIVE` enrollment and one committed outbox event |
| Kafka receives event | Real publisher context + Kafka Testcontainers | Consumer probe receives expected topic/key/payload |
| HTTP client calls partner correctly | Context with real HTTP client + WireMock | URL/headers/body, timeouts, and error mapping |

### Self-Assessment Questions

1. Why is `ApplicationContext` central to testing bean wiring and AOP, yet insufficient on its own to prove all infrastructure interactions are correct?
2. What roles do `SpringExtension` and `Spring TestContext` play in the JUnit Jupiter lifecycle?
3. When is `@WebMvcTest` a better fit than `@SpringBootTest`?
4. Does a `@SpringBootTest` where every repository is mocked prove real PostgreSQL behavior?
5. What is the difference between `@ActiveProfiles` and `@DynamicPropertySource`?
6. Why can a class-level static container still conflict with the Spring context cache?
7. Why can calling `new EnrollmentService(...)` bypass the transaction interceptor?
8. With `MockMvc` and `@Transactional` on a test method, what can cause commit assertions to mislead?
9. Does `@DirtiesContext` automatically clean PostgreSQL rows and Kafka topics?
10. To claim "the Spring integration test verified Kafka," what actions and evidence must be present?

## 16. Review Checklist for a Spring Integration Test

- [ ] Clearly states **boundaries and behaviors to verify**; does not rely on `contextLoads` as a substitute for business tests.
- [ ] Chooses the right annotation: web slice, persistence slice, full context, or real server.
- [ ] Beans **inside scope** run for real; mocks/test beans replace only out-of-scope dependencies.
- [ ] Active profiles, configuration, and datasource are deliberately chosen.
- [ ] Containers receive dynamic connection details; host ports are never hardcoded.
- [ ] Schema from migrations/initialization matches the deployment path.
- [ ] Test invokes the right entry point: `MockMvc`/HTTP, service bean, repository, Kafka, or outbound client.
- [ ] Assertions observe response, committed DB state, outbox/messages, or HTTP calls per contract.
- [ ] Test does not use a test-managed transaction to mask service commits/rollbacks.
- [ ] Fixtures use unique IDs, are order-independent, and avoid global cleanup on shared resources.
- [ ] Context cache and Testcontainers lifecycles are consistent across classes.
- [ ] Async tests have completion conditions and finite timeouts; do not rely solely on sleep.
- [ ] CI actually executes the test class and retains reports and startup logs when context/container initialization fails.

## 17. Summary

**`ApplicationContext` is where Spring assembles application components according to effective configuration**, while **Spring TestContext** brings that environment into the JUnit lifecycle to verify bean wiring, proxies, transactions, and adapter interactions. The value of an integration test does not come from `@SpringBootTest` being present, but from **the real paths exercised and the evidence observed**. Choose a right-sized context, connect PostgreSQL/Kafka/HTTP stubs when those dependencies are in scope, prepare isolated fixtures, verify state after commit, and align context caching with Testcontainers lifecycles. Only then will Spring integration tests catch real integration bugs and run reliably in CI.
