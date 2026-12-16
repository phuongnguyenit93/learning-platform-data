# Loading Initialization Scripts, Test Data, and Configuration into Containers

## 1. Why Must Containers Be Proactively Prepared for Integration Tests?

Testcontainers lets tests start real dependencies, such as PostgreSQL or Kafka, in ephemeral containers. However, **a running container does not mean the test environment is business-ready**. An empty database has no tables yet; existing tables lack learners or courses; a running Kafka broker does not yet have topics created; and a running HTTP stub does not yet know what responses to return.

A trustworthy integration test needs three distinct categories of inputs prepared:

1. **Structure and initial state**: schemas, extensions, migrations, topics, and baseline service configuration.
2. **Test data** (*fixtures*): learner records, courses, outbox events, messages, or stubbed responses.
3. **Connection configuration**: JDBC URLs, test credentials, bootstrap servers, mapped ports, timeouts, feature flags, and related settings.

Wrong initialization ordering can make tests fail before business logic runs, or falsely pass against a schema that differs from deployment. In this **Testcontainers** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we will load scripts, data, and configuration at the right points in the container lifecycle, wire Spring TestContext and JUnit, and control fixtures, transactions, and parallel data in CI.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish scripts executed by the **image entrypoint**, scripts executed by **Testcontainers**, **application migrations**, and fixtures loaded by **Spring TestContext**.
- Use `withInitScript`, `withCopyFileToContainer`, `withEnv`, and `@DynamicPropertySource` in the right situations.
- Combine PostgreSQL Testcontainers, Flyway/Liquibase, `@Sql`, `JdbcTemplate`, and JUnit to set up an integration test with real data.
- Prepare Kafka topics/test messages and HTTP stub response mappings.
- Avoid ordering bugs, duplicate script execution, cross-test data leakage, transactions hiding commits, and misconfigured container endpoints.

## 2. Read the Lifecycle Correctly: When Can Each Kind of Data Be Loaded?

Not all data-loading mechanisms execute at the same time.

```mermaid
flowchart TD
    A["1. Create container definition<br/>image, env, ports, files"] --> B["2. Start container"]
    B --> C["3. Image entrypoint<br/>first-boot init scripts, if any"]
    C --> D["4. Service readiness<br/>JDBC / broker / HTTP readiness"]
    D --> E["5. Testcontainers init script<br/>if configured"]
    E --> F["6. Spring ApplicationContext<br/>datasource, Flyway/Liquibase, beans"]
    F --> G["7. Per-test fixture<br/>@Sql / JDBC / producer / stub mapping"]
    G --> H["8. Act: call API, service, or publish"]
    H --> I["9. Assert: response + DB + message + side effects"]
    I --> J["10. Cleanup / container stop"]
```

The diagram depicts **a typical sequence**. Spring startup, Kafka listeners, schedulers, and other initializers can influence actual ordering; verify your project's lifecycle. In particular, a JDBC container's `withInitScript` usually runs during Testcontainers startup, before Spring has a chance to apply application migrations.

| Mechanism | Timing | Best suited for | Error when misused |
| --- | --- | --- | --- |
| Scripts in `/docker-entrypoint-initdb.d/` of PostgreSQL image | When PostgreSQL initializes a fresh data directory | Very early bootstrap, roles/extensions/special schemas | Skipped if data directory is already initialized; can collide with migrations |
| `PostgreSQLContainer.withInitScript(...)` | After DB in container accepts JDBC script, before tests use container | Self-contained schema/seed for standalone tests | Runs before Spring's Flyway; Flyway-managed tables do not exist yet |
| Flyway/Liquibase in Spring | When datasource and application context initialize | Schemas/migrations matching deployment path | Duplicate DDL if container script also creates tables |
| Spring TestContext `@Sql` | Before/after test method or class per config | Fixtures/cleanup depending on migrated schema | Wrong transaction, duplicate fixtures, cleanup breaking other tests |
| `JdbcTemplate` or repositories in setup | Once test has Spring context and DB | Dynamic UUID fixtures, scenario-specific data | Used directly instead of exercising the business action under test |
| Kafka Producer/AdminClient | After broker is ready | Topics, test messages, testing consumers | Consumer starts before topic exists or message sent too early |
| `withCopyFileToContainer` | Container preparation before startup | Config files, HTTP stub mappings, entrypoint scripts | Copying a file does not mean the service automatically reads or runs it |

**Core rule:** if migrations manage the schema in the application, let migrations create the schema; load fixture data **after** the schema exists. Only put schemas into standalone init scripts when testing an isolated component and accepting that production migrations are outside that test's scope.

## 3. Choosing the Right Tool for Scripts, Files, and Config Values

### 3.1. Scripts, Files, and Environment Variables Are Not Interchangeable

- `withInitScript("db/init.sql")`: Testcontainers reads a SQL script from the **classpath** and executes it over JDBC. It executes SQL statements, rather than copying an arbitrary file into the container.
- `withCopyFileToContainer(MountableFile.forClasspathResource(...), destination)`: copies resource bytes into the container's filesystem. **The service must know how to read that file**, or a separate execution step is needed.
- `withEnv("KEY", "value")`: supplies environment variables to the container process. Variables only take effect if the image/application reads them.
- `withExposedPorts(...)` and `getMappedPort(...)`: expose and retrieve the host port mapped by Testcontainers. Never assume the host port equals the container port.
- `@DynamicPropertySource`: supplies dynamic connection info to the **Spring application context**; it does not directly mutate environment variables inside the container.
- `@ServiceConnection`: a Spring Boot integration feature that automatically provides connection details for supported container types.
- `@Sql`: Spring TestContext runs SQL against the application's datasource per test lifecycle. It does not copy scripts into the Docker filesystem.

### 3.2. Quick Selection Table

| What you need | Preferred tool | Post-load verification |
| --- | --- | --- |
| A repository test with a small SQL schema independent of Spring migrations | `withInitScript` | Tables/constraints/seeds actually exist |
| Application schema matching deployment | Flyway or Liquibase via Testcontainers datasource | Migrations succeed; schema and constraints match |
| Shared reference data independent of test order | `@Sql`, intentionally idempotent script | Expected fixtures exist without duplicates |
| Dedicated learner/course per test | Fixture builder + `JdbcTemplate` in setup | Unique IDs, statuses, and FKs valid |
| Copy JSON mappings into an HTTP stub container | `withCopyFileToContainer` | Stub loaded mappings and returns expected responses |
| Set timezone or image-supported options | `withEnv` or image config mechanism | Query/read back effective value from the service |
| Connect Spring datasource to a random port | `@DynamicPropertySource` or `@ServiceConnection` | Spring points to the right container |
| Create Kafka topics/messages | Spring KafkaAdmin/`NewTopic` or AdminClient + producer | Topic exists, records received per contract |

## 4. Approach 1 — `withInitScript`: Self-Contained Database for an Isolated Test

This is convenient when testing a repository/JDBC adapter without running application migrations.

Suppose the **project source** includes `src/test/resources/db/standalone/init-enrollment.sql`:

```sql
-- Illustrative contents of db/standalone/init-enrollment.sql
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

INSERT INTO learners (id, email) VALUES (
  '11111111-1111-4111-8111-111111111111',
  'seed@example.test'
);

INSERT INTO courses (id, code, status) VALUES (
  '22222222-2222-4222-8222-222222222222',
  'JAVA-IT-101',
  'OPEN'
);
```

Declare the PostgreSQL container and read back data via JDBC:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class StandalonePostgresIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("enrollment_it")
            .withInitScript("db/standalone/init-enrollment.sql");

    @Test
    void initialScriptHasSeededCourse() {
        JdbcTemplate jdbc = new JdbcTemplate(
            new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
            )
        );

        Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM courses WHERE code = ? AND status = ?",
            Integer.class, "JAVA-IT-101", "OPEN"
        );
        assertThat(count).isEqualTo(1);
    }
}
```

Here, static `@Container` has a **test class** lifecycle; Testcontainers starts the container before the test method. With `withInitScript`, the path is a classpath resource, typically under `src/test/resources`. If the path is wrong or the SQL errors, container setup/test fails; that is a signal to fix, never ignore.

**Limitation of Approach 1:** creating tables via separate SQL can diverge from actual deployed migrations. Thus, this pattern fits small adapter tests or learning mechanics; **do not** use its pass to conclude the application's Flyway/Liquibase migrations work properly.

### Ordering Pitfall to Avoid

Suppose `withInitScript("db/seed.sql")` runs `INSERT INTO enrollments ...`, while the `enrollments` table is only created by Flyway when Spring boots. The script will fail because **the table does not exist yet**. Move seeding into `@Sql` or post-migration setup; do not duplicate Flyway DDL inside the init script just to make the test pass.

## 5. Approach 2 — Loading Files into the Image Entrypoint

Some images provide their own bootstrap hooks. For instance, the official PostgreSQL image executes scripts inside `/docker-entrypoint-initdb.d/` when **initializing an empty data directory**.

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.MountableFile;

PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withCopyFileToContainer(
            MountableFile.forClasspathResource("db/bootstrap/010-extensions.sql"),
            "/docker-entrypoint-initdb.d/010-extensions.sql"
        );
```

Example resource `src/test/resources/db/bootstrap/010-extensions.sql`:

```sql
-- Use only when the application genuinely requires the extension in test environments.
CREATE EXTENSION IF NOT EXISTS pgcrypto;
```

Key things to understand:

1. `withCopyFileToContainer` only copies the file; **the PostgreSQL image entrypoint** is what executes scripts in that special directory.
2. This runs when the DB cluster initializes for the first time. With persistent volumes/reused containers that already hold data, the script may **not re-run**.
3. Bootstrap directory scripts execute **before** the Spring application context and Flyway; only create objects needed prior to migrations, never duplicate the entire application schema.
4. Extension privileges, script ordering, and behavior depend on how the image works; tests should verify extensions/schemas are actually present after startup.
5. If you only want per-test-method data seeding, do not use this bootstrap directory.

Pick **one owner for the schema**: either init SQL for a completely standalone test, or application migrations for production-like testing. Mixing both DDL sources without planning creates conflicts and makes CI schemas diverge from deployment.

### Copying Files Other Than Init Scripts

If you copy `/opt/test/response.json` via `withCopyFileToContainer`, the file is not automatically processed. For custom app images, know which process reads the file, whether it reads **at startup or per request**, and which path is configured. Do not arbitrarily override the image's default command with `withCommand`: replacing the command can strip important entrypoints or flags.

## 6. Approach 3 — Running Real Migrations and Using `@Sql` for Fixtures After Spring Starts

This is usually the better fit for an **API-to-PostgreSQL integration test**. PostgreSQL Testcontainers provides the real engine, Flyway/Liquibase runs application migrations, and Spring TestContext loads test data before the test method.

### 6.1. Configuring the Application to Use the Same Migration Source

Example relevant configuration, assuming the application uses Flyway:

```yaml
# Example: application-test.yml in source project
spring:
  flyway:
    enabled: true
    locations: classpath:db/migration
  jpa:
    hibernate:
      ddl-auto: validate
```

This prevents tests from relying on Hibernate auto-generating a different schema. If the application uses Spring Data JDBC without JPA, Hibernate settings are unnecessary; the core point remains that migrations must own the schema.

Resource `src/test/resources/db/testdata/open-course.sql` inserts **only data**, without creating tables:

```sql
-- learners/courses schemas were already created by migrations.
INSERT INTO learners (id, email) VALUES (
  '11111111-1111-4111-8111-111111111111',
  'fixture-open-course@example.test'
);

INSERT INTO courses (id, code, status) VALUES (
  '22222222-2222-4222-8222-222222222222',
  'IT-OPEN-COURSE',
  'OPEN'
);
```

### 6.2. JUnit + Spring TestContext + Testcontainers

This example assumes the application provides `POST /api/enrollments`, a DTO accepting two UUIDs, `201` on success, and the table schemas shown above. If security is enabled, supply a valid principal; if a background publisher cleans outbox rows automatically, control it within the test scope.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.context.jdbc.SqlConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class EnrollmentWithSqlFixtureIT {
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

    @Test
    @Sql(
        scripts = "/db/testdata/open-course.sql",
        executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
        config = @SqlConfig(
            transactionMode = SqlConfig.TransactionMode.ISOLATED
        )
    )
    void createdEnrollmentUsesDatabaseFromContainer() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "learnerId":"11111111-1111-4111-8111-111111111111",
                      "courseId":"22222222-2222-4222-8222-222222222222"
                    }
                    """))
            .andExpect(status().isCreated());

        Integer rows = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id =
                '11111111-1111-4111-8111-111111111111'
              AND course_id =
                '22222222-2222-4222-8222-222222222222'
            """,
            Integer.class
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

**Explaining the interaction chain:** container runs PostgreSQL → `@DynamicPropertySource` supplies datasource to Spring → Spring builds context and runs migrations → `@Sql` loads learner/course before the test method → `MockMvc` invokes the real in-process API → `JdbcTemplate` checks state after the request.

`@SqlConfig(transactionMode = ISOLATED)` runs the fixture script in its own transaction that commits upon completion, provided a suitable transaction manager exists. That lets the API call observe the precondition data. It is **not** mandatory for every test; decide based on actual lifecycle and transaction semantics.

This is an **example of a single test method with fixed fixtures**. When adding more tests sharing the same database and records, add controlled cleanup or switch to fixtures with unique IDs. Never run the same fixed-ID INSERT script across parallel tests and rely on execution order or database state.

### 6.3. `@Sql` per Method and Class

Spring TestContext supports running scripts before/after methods and, in supported versions, before/after classes. For a test method:

```java
@Sql(
    scripts = "/db/testdata/seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Sql(
    scripts = "/db/testdata/cleanup.sql",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD
)
@Test
void scenario() {
    // ... Act and Assert ...
}
```

Cleanup scripts are safe only when the database is **dedicated to the test** and do not wipe data used by other tests. Statements like `TRUNCATE ... CASCADE` on a database shared among parallel tests can destroy another test's fixtures. If a test uses method-level transactions, pay attention to whether the script joins or opens its own transaction; a cleanup script in the wrong transaction may miss or fail to delete data committed by a request on another thread.

## 7. Dynamic Fixtures via JDBC: When Static Scripts Are Not Enough

Static scripts suit reference codes or lookup tables. For tests needing multiple relational records, unique UUIDs, and zero collisions in CI, generate fixtures directly in Java after the container and migrations are ready.

```java
record EnrollmentFixture(UUID learnerId, UUID courseId) {}

static EnrollmentFixture newOpenCourseFixture(JdbcTemplate jdbc) {
    UUID learnerId = UUID.randomUUID();
    UUID courseId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO learners(id, email) VALUES (?, ?)",
        learnerId, "learner-" + learnerId + "@example.test"
    );
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "course-" + courseId, "OPEN"
    );

    return new EnrollmentFixture(learnerId, courseId);
}
```

In `@BeforeEach`, create data using the helper and then send the primary request through the target API/service:

```java
@BeforeEach
void prepare() {
    fixture = newOpenCourseFixture(jdbc);
}

@Test
void enrollmentCreatesOneRow() throws Exception {
    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"learnerId":"%s","courseId":"%s"}
                """.formatted(fixture.learnerId(), fixture.courseId())))
        .andExpect(status().isCreated());

    // Assert SELECT by the fixture's exact UUIDs.
}
```

These are two illustrative excerpts placed inside a test class declaring `JdbcTemplate`, `MockMvc`, and `fixture`; imports and remaining boilerplate depend on the project. Learner and course records are **Arrange**, while the enrollment request is **Act**. Replacing `mvc.perform(...)` with `INSERT INTO enrollments` while still claiming to test the API bypasses the boundary under verification.

### How Should Static and Dynamic Data Be Combined?

| Data type | Suitable preparation | Reason |
| --- | --- | --- |
| Slowly changing catalogs, e.g., course categories | `@Sql` or reference-data migrations | Simple and readable |
| Dedicated learner/course per scenario | Fixture builder + JDBC/repository | Avoids unique key collisions |
| Large datasets with many FKs | Versioned dedicated fixture scripts | Reproduces complex scenarios |
| Concurrency test data | Generate unique IDs, barrier coordinating requests | Independent of execution order |
| Data for async messages | Unique event IDs, correlation IDs + producer | Easy result filtering, avoids misreading other events |

Avoid automatically loading a huge dataset for **every** test when most only need a few rows; setup becomes slow, failures harder to trace, and excess data can mask invariants.

## 8. Loading Connection Config: Container and Spring Are Two Sides

### 8.1. Configuring the Container Before Startup

```java
static final PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine")
        .withDatabaseName("enrollment_integration")
        .withUsername("integration_user")
        .withPassword("local-test-credential")
        .withEnv("TZ", "UTC");
```

These values configure the **PostgreSQL container**. The sample password is for ephemeral containers only, never a production credential. The `TZ` variable can affect the process timezone, yet **does not guarantee** the timezone of every database session; when timestamps matter, verify effective settings via `SHOW TIME ZONE` and configure JDBC/app accordingly.

For `GenericContainer`:

```java
GenericContainer<?> service =
    new GenericContainer<>("example/service:1.0")
        .withEnv("FEATURE_MODE", "integration")
        .withExposedPorts(8080);

// After the container has started:
String baseUrl = "http://" + service.getHost()
    + ":" + service.getMappedPort(8080);
```

`example/service:1.0` here is only an **illustrative image name**, not an image guaranteed to exist. Real code must use a valid image and its readiness strategy. Host ports are usually randomized; never hardcode `localhost:8080` unless you explicitly configured a fixed port and understand collision risks.

### 8.2. Passing Dynamic Info into Spring

With Spring TestContext:

```java
@DynamicPropertySource
static void registerContainerProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

This mechanism **reads details from the container and supplies them to the application context**, not a schema-initialization mechanism. The prerequisite is that the container starts before Spring needs to connect; `@Testcontainers` + static `@Container` as in Section 6 is a common pattern.

In projects using Spring Boot 3.1+ and the `spring-boot-testcontainers` dependency, you can use `@ServiceConnection` for supported container types:

```java
@Testcontainers
@SpringBootTest
class ApplicationDatabaseIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
```

Spring Boot can derive connection details automatically from the container, reducing JDBC URL registration boilerplate. `@ServiceConnection` and `@DynamicPropertySource` are **two alternative ways to configure connections**, not two complementary init scripts. Pick based on Spring Boot version and customization needs; avoid setting conflicting sources for the same datasource.

### 8.3. Waiting for Services to Be Ready

With `GenericContainer`, Testcontainers provides wait mechanisms (*wait strategies*). For example, an HTTP stub:

```java
GenericContainer<?> stub = new GenericContainer<>("wiremock/wiremock:3.9.1")
    .withExposedPorts(8080)
    .waitingFor(
        Wait.forHttp("/__admin/mappings")
            .forPort(8080)
            .forStatusCode(200)
    );
```

An “open port” does not always mean the service **has finished loading schemas, mappings, or topics**. Choose a health endpoint/readiness condition matching functionality. For `PostgreSQLContainer`, Testcontainers includes JDBC-specific startup/connection checks; normally you do not need manual `Thread.sleep` calls.

## 9. Loading Configuration and Data into an HTTP Stub Container

Consider a test verifying an outbound HTTP adapter calling an access-granting service. You can load JSON mappings into a WireMock container instead of mocking the HTTP client inside the application.

Hypothetical resource `src/test/resources/wiremock/mappings/grant-access.json`:

```json
{
  "request": {
    "method": "POST",
    "urlPath": "/access/grants"
  },
  "response": {
    "status": 200,
    "headers": {
      "Content-Type": "application/json"
    },
    "jsonBody": {
      "accessId": "grant-fixture-001",
      "status": "ACTIVE"
    }
  }
}
```

Load the mapping file where the WireMock image reads it at startup:

```java
static final GenericContainer<?> wiremock =
    new GenericContainer<>("wiremock/wiremock:3.9.1")
        .withExposedPorts(8080)
        .withCopyFileToContainer(
            MountableFile.forClasspathResource(
                "wiremock/mappings/grant-access.json"
            ),
            "/home/wiremock/mappings/grant-access.json"
        )
        .waitingFor(
            Wait.forHttp("/__admin/mappings")
                .forPort(8080)
                .forStatusCode(200)
        );
```

After starting the container in the appropriate test lifecycle, point the **real client adapter's** URL to the dynamic port:

```java
@DynamicPropertySource
static void externalApiProperties(DynamicPropertyRegistry registry) {
    registry.add("integration.access-service.base-url", () ->
        "http://" + wiremock.getHost()
            + ":" + wiremock.getMappedPort(8080)
    );
}
```

`integration.access-service.base-url` is a custom property; the application must actually bind it. Tests should verify the request WireMock received (method, path, headers, body), the adapter's returned response, and business state after the call.

**Important:** because the sample mapping always returns `200` for that path, it tests only the happy path. To test `429`, `503`, timeouts, or malformed JSON, prepare separate mappings/scenarios or reset stub configuration between tests. Never let mappings and request logs from an earlier test affect the next test on a shared container.

## 10. Kafka Has No “SQL Script”: Prepare Topics, Producers, and Messages at the Right Boundary

With Kafka, what must be prepared is typically **topics, producer/consumer settings, and test records**, rather than SQL scripts. The container supplies only the broker; the application needs the bootstrap servers and existing topics.

### 10.1. Registering the Broker Address

Illustrative example with a Kafka container matching your Testcontainers version:

```java
@Container
static final KafkaContainer kafka =
    new KafkaContainer(DockerImageName.parse("apache/kafka:3.9.1"));

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
    );
}
```

Verify the `KafkaContainer` class/package and supported images against **your project's dependency version** (different Testcontainers versions have different Kafka APIs). The container starts per test lifecycle; `getBootstrapServers()` returns the broker address tests/Spring can connect to, typically containing a dynamically mapped port.

### 10.2. Creating Topics Through a Controlled Mechanism

With Spring Kafka, you can declare `NewTopic` beans so `KafkaAdmin` creates topics at context startup:

```java
@TestConfiguration(proxyBeanMethods = false)
class KafkaTestTopicConfiguration {
    @Bean
    NewTopic enrollmentCreatedTopic() {
        return TopicBuilder
            .name("enrollments.created.it")
            .partitions(1)
            .replicas(1)
            .build();
    }
}
```

Import this configuration into the test context using `@Import(KafkaTestTopicConfiguration.class)` or equivalent; Spring Kafka/KafkaAdmin must be configured properly. If using Kafka `AdminClient` instead, **wait for topic creation to finish** before publishing or before listeners require the topic. Do not assume the broker auto-creates topics if production disables auto-creation.

### 10.3. Kafka Test Data Should Be Loaded via a Test Producer

To test consumer ingress:

```text
Given:
  - Kafka container and test topic are ready
  - Related data in PostgreSQL is committed
  - Unique eventId, aggregateId, correlationId for this test

When:
  - Test producer sends a record to the topic with key and schema-valid payload

Then:
  - Real listener/consumer deserializes the record
  - Business state changes per contract
  - Resending the same eventId produces no duplicate effect
```

Perform asynchronous assertions using Awaitility or bounded conditional polling. Calling `consumer.handle(event)` directly skips testing the Kafka topic, deserializer, listener, offsets, and retry policies. When testing the publisher, start from a committed outbox row, run the real publisher, and use a probe consumer to read the record from the broker.

## 11. Do Not Confuse Data Loading Mechanisms with the Business Boundary Under Test

In integration tests, you can use various loading mechanisms to set up **Given**, yet **When** must pass through the boundary you want to prove.

```mermaid
flowchart LR
    Fixture["Fixture / @Sql / JdbcTemplate"] --> DB[("PostgreSQL")]
    Test["JUnit test"] -->|Act: HTTP / MockMvc| API["REST controller"]
    API --> Service["Enrollment service"]
    Service --> DB
    Service --> Outbox["Outbox in DB"]
    DB --> Query["Assert via JDBC after request"]
```

| What the test aims to prove | Permitted direct fixture setup | Mandatory primary action |
| --- | --- | --- |
| Web adapter receives/validates request | May mock service | Send request via `MockMvc`/HTTP |
| Service ↔ PostgreSQL | Insert learner/course via JDBC | Call real service |
| API → service → DB | Load schema/learner/course via script | Call HTTP/`MockMvc`, read DB after request |
| Kafka consumer ingress | Seed DB, create topic first | Produce record through broker |
| Kafka publisher egress | Insert outbox fixture | Run real publisher, observe broker |
| Outbound HTTP adapter | Load mapping into WireMock | Call real HTTP client adapter |

A test that merely inserts an enrollment row via script and asserts that row exists is testing **the script and the DB**, not proving the enrollment API works. Similarly, `withCopyFileToContainer` loading a mapping properly does not mean the application's HTTP client sends the right requests.

## 12. Idempotency, Transactions, and Script Cleanup

### 12.1. Are Scripts Run Repeatedly?

A script running once at container initialization differs from an `@Sql` script running before **each test**. Using fixed UUIDs and repeated `INSERT`s triggers unique constraint errors even though the behavior under test has not changed. Three ways to handle this, depending on goal:

- Use a **dedicated container/schema** per test group and seed static data once.
- Use an **intentionally idempotent** script for reference data, such as `INSERT ... ON CONFLICT ...`; still detect when existing rows hold unexpected values.
- Generate fixtures with unique UUIDs per method and clean up by exact ID to avoid order dependence.

PostgreSQL reference-seed example:

```sql
INSERT INTO course_categories (code, label)
VALUES ('BACKEND', 'Backend Engineering')
ON CONFLICT (code) DO UPDATE
SET label = EXCLUDED.label;
```

This assumes migration-created tables/categories. `ON CONFLICT` lets the seed rerun yet **can mask unintended data modifications**. Apply it only to reference catalogs that must stay synced; for duplicate-handling scenarios, never use `ON CONFLICT DO NOTHING` to swallow errors you want to catch.

### 12.2. Setup Transactions vs. Application Transactions

Three things are commonly confused:

1. The transaction loading fixtures via `@Sql` or JDBC.
2. The business transaction opened when API/service writes enrollment and outbox.
3. The test's own transaction, if `@Transactional` is placed on the test class.

If a test runs `MockMvc` on the same thread as the test transaction, it can see uncommitted data. That defeats verifying real commit/rollback behavior. With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, requests normally run on another thread, so test-level rollback does not undo data committed by the server.

To prove **atomic outbox and enrollment**:

1. Load learner/course into the test DB and ensure fixtures are committed.
2. Call the real API/service without wrapping the entire flow in a test transaction.
3. Verify both enrollment and outbox after the request completes.
4. Induce a controlled error between the two writes, then verify **neither** committed.

### 12.3. Cleanup Must Not Break Other Tests' Data

Do not run unconditional `DELETE FROM ...` or `TRUNCATE ... CASCADE` on a database shared across parallel tests. Prefer:

- Separate containers/schemas/databases when strong isolation is needed.
- Unique IDs/namespaces and cleanup by correlation ID.
- Test transactions for **repository slice tests** when rollback does not mask what is being verified.
- Controlled Kafka topics/consumer groups and reset HTTP stub mappings between tests.

Using ephemeral containers isolates the external environment, yet **does not guarantee** test methods sharing one container cannot interfere with one another.

## 13. Practical Failures When Loading Scripts and Configuration

| Symptom | Common cause | Inspection and fix |
| --- | --- | --- |
| `relation does not exist` during `withInitScript` | Script ran before Flyway; tables missing | Move fixtures to `@Sql` after migrations |
| `duplicate key` in setup on second test | Fixed-ID fixtures, script re-ran | Unique IDs/cleanup/intentionally idempotent seed |
| File copied yet application ignores it | Wrong destination or image does not auto-read it | Check target path and image startup behavior |
| `connection refused` despite container “started” | Service unready or wrong host port used | Use wait strategy and `getMappedPort`/JDBC URL |
| Spring still connects to local database | Another property source overrode config | Inspect active datasource, `@DynamicPropertySource`/`@ServiceConnection` |
| Old container has data; initdb skipped | Reused volume/PGDATA already initialized | Use clean containers in CI; do not treat initdb as per-test script |
| Migration fails because table already exists | Bootstrap script and Flyway both ran DDL | Designate a single schema owner |
| API test cannot see fixtures | Fixture stuck in uncommitted transaction | Check `@SqlConfig` and request/setup transactions |
| Kafka topic does not exist | Topic created after listener/producer started | Create topic upfront, wait for AdminClient completion |
| `@DynamicPropertySource` points to old port | Context cache reused after container stopped | Align container lifecycle and Spring context cache |
| Passes locally, fails on CI | Docker lacks resources, different image/port/env | Pin images, inspect Docker, container logs, and timeouts |
| Test intermittently reads wrong record | Query not filtered by fixture ID | Use unique UUIDs/correlation IDs and assert by ID |
| Kafka test flakes green/red | Used sleep, shared group/topic, or lacked readiness | Awaitility with conditions, dedicated group ID, clear readiness |
| Timezone set yet hours still wrong | `TZ` did not change DB/app session timezone | Check `SHOW TIME ZONE`, standardize storage and conversion |

### A Short Diagnostic Procedure

When initialization fails, first identify **which phase failed**: container did not start, service not ready, init script failed, migration failed, fixture failed, or business action failed. Read the root exception, container logs, and migration/schema output; never “fix” it by increasing `Thread.sleep` or swallowing exceptions. These failures have distinct root causes and must be fixed at their source.

## 14. Organizing Stable Tests in CI

An integration pipeline can group tests by what needs to be loaded:

| Test group | What needs initialization? | Primary cost | Goal |
| --- | --- | --- | --- |
| JDBC/repository IT | PostgreSQL + migrations/SQL + minimal fixtures | DB startup, migrations | Mappings, queries, constraints |
| API-to-DB IT | PostgreSQL + Spring context + fixtures | Context + DB + transactions | API, service, and committed data |
| Kafka publisher/consumer IT | Kafka + topics + event fixtures | Broker + async waits | Serializer, topics, retries, idempotency |
| Outbound HTTP IT | HTTP stub + response mappings | Stub/local networking | URL, headers, timeouts, error mapping |
| Combined flow | PostgreSQL + Kafka + HTTP stub | Multiple containers and linked state | End-to-end integration behavior across boundaries |

Recommended practices:

1. **Pin image versions** matching deployment environments; upgrade intentionally rather than using unspecified `latest`.
2. **Run real migrations** in tests meant to verify deployment schema compatibility.
3. **Isolate data per test**; do not rely on execution order or vague database snapshots.
4. **Define clear wait conditions** and bounded timeouts; log container/application output on errors.
5. **Configure Spring with dynamic connection details**, never hardcoding `localhost:5432` or `localhost:9092`.
6. **Keep production secrets out of tests**; use ephemeral test accounts/containers and tokens only.
7. **Check context caching and container lifecycles** when multiple classes share a Spring context.
8. **Do not enable container reuse blindly in CI** because data and bootstrap scripts may not stay clean between runs.
9. **Never run destructive cleanups concurrently** against shared DBs/topics.
10. **Keep independent oracles**: assert HTTP responses, database rows, outbox, and messages per contract, not merely that scripts ran.

## 15. Practical Exercise: Choosing the Right Time to Load Scripts

A development team needs to test an enrollment flow:

- Production uses **PostgreSQL + Flyway**; migrations create `learners`, `courses`, `enrollments`, and `outbox_events`.
- The test calls `POST /api/enrollments` and asserts both enrollment and outbox event exist.
- The Kafka consumer needs topic `enrollments.created.it`.
- After the consumer receives the event, the application calls an external access-granting API; CI needs stable mocked responses.

The team tried loading `INSERT INTO courses` using `withInitScript`, hitting `relation "courses" does not exist`. They also hardcoded Kafka bootstrap servers as `localhost:9092` and shared a fixed `learnerId` across several tests.

### Requirements

Select the tool and ordering for each input, specifying what gets verified.

| Component | Suitable approach | Reason |
| --- | --- | --- |
| PostgreSQL schema | Flyway running on Spring context startup | Matches deployment migration path |
| Course/learner fixtures | `@Sql` after migrations or fixture builder in setup | Tables already exist; easy unique IDs |
| JDBC URL/credentials | `@DynamicPropertySource` or `@ServiceConnection` | Containers use dynamic hosts/ports |
| Kafka topic | `NewTopic`/KafkaAdmin or AdminClient finished before publish | Avoids implicit auto-creation |
| Consumer test message | Test producer sending record to real Kafka | Verifies real listener/deserializer |
| Partner HTTP response | Mapping file copied into WireMock container | Keeps real outbound HTTP client |
| Enrollment outcome | `MockMvc`/HTTP calling API, JDBC query after commit | Verifies API → service → PostgreSQL/outbox |
| Event outcome | Consumer probe/DB post-processing state, bounded wait | Does not confuse outbox row with Kafka receipt |

### Suggested Sequential Implementation

1. Start PostgreSQL/Kafka and HTTP stub via Testcontainers; load mappings/configs into images before startup.
2. Point Spring datasource to the PostgreSQL container; let Flyway apply migrations.
3. Create Kafka topics before producers/consumers depend on them.
4. Load learner/course fixtures after migrations finish, using unique UUIDs.
5. Send API request; verify enrollment and outbox committed.
6. In a separate messaging test, trigger the real publisher; wait for the record on Kafka and verify consumer processing.
7. In a separate outbound test, verify the adapter calls the HTTP stub per contract, including error paths.
8. Clean up by ID/namespace and capture logs on failure; verify tests re-run independently.

### Self-Assessment Questions

1. Why can `withInitScript` fail when `INSERT`ing into a table created only by Flyway?
2. Does `withCopyFileToContainer` automatically execute SQL files in every image?
3. What is the difference between `@DynamicPropertySource` and `withEnv`?
4. When should you use `@Sql` vs. creating dynamic fixtures via JDBC?
5. Why can pinning `localhost:5432` break with Testcontainers?
6. Which mechanism guarantees a Kafka topic exists before messages are sent?
7. If a test wraps a request in `@Transactional`, how can the “committed” assertion become misleading?
8. How do you prove a message traversed Kafka rather than calling the consumer handler directly?
9. Why might bootstrap scripts in `/docker-entrypoint-initdb.d/` not execute when a container reuses existing data?
10. What conditions must be controlled so tests repeat reliably in CI?

## 16. Summary

Loading scripts, data, and configuration into Testcontainers is about **the right timing and the right owner**. Entrypoint scripts prepare very early infrastructure; `withInitScript` sets up a self-contained database before tests touch it; Flyway/Liquibase manage application schemas; `@Sql` and fixture builders prepare scenario data; `@DynamicPropertySource` or `@ServiceConnection` wire Spring to containers using dynamic addresses. For Kafka, prepare topics/messages; for HTTP stubs, load mappings while letting the real client adapter execute. Keeping boundaries, transactions, lifecycles, and data independent allows integration tests to catch real interaction bugs across APIs, services, databases, messaging, and external dependencies while running reliably in CI.
