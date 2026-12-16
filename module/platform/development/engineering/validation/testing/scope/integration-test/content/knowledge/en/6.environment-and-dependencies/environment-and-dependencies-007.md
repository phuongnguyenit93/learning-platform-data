# Maintaining Configuration Parity Between Test and Deployment Environments

## 1. Why Do Deployed Systems Fail When Integration Tests Pass?

An integration suite can pass reliably on a developer's machine yet fail after deployment, even with identical source code and input data. Often the cause is **configuration drift**: the test environment runs H2 instead of PostgreSQL, auto-generates tables via Hibernate while deployment uses Flyway, disables Spring Security, replaces Kafka with a mock, or uses different transaction settings.

For example, course enrollment passes tests when the repository writes to H2. Once deployed to PostgreSQL, SQL queries use an incompatible data type or lack a unique constraint, allowing two concurrent requests to create duplicate enrollments. From CI's view, the test was "green"; in reality, the test never crossed an infrastructure boundary faithful enough to deployment to catch that defect.

**Maintaining configuration parity** means ensuring properties that can influence business outcomes, API contracts, and inter-component interactions are accurately represented in the test environment. This does **not** mean copying every production value verbatim: server addresses, passwords, accounts, topics, and user data must remain separate and safe.

This lesson sits in the **Environment and Dependencies** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` on integration testing across APIs, services, databases, messaging, and external dependencies. We use JUnit, Spring TestContext, Testcontainers, fixtures, and transaction control to design high-value CI tests.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **identical configuration**, **same technology family**, and **behavioral equivalence** at integration boundaries.
2. Build configuration contracts for databases, migrations, services, messaging, and outbound HTTP.
3. Use Spring profiles and configuration sources in ways that minimize drift between test and deployment environments.
4. Use PostgreSQL Testcontainers with Spring TestContext to verify real schemas, transactions, and constraints.
5. Organize Kafka, HTTP dependency, fixture, and CI testing according to the deployment parity each assertion requires.
6. Spot anti-patterns such as mocking at the wrong boundary, disabling security, and bypassing migrations in test environments.

## 2. "Compatible" Differs from "Identical"

Test and deployment environments serve different goals:

- **Testing** requires isolated data, reproducible errors, fast startup, controllable inputs, and zero impact on real users.
- **Deployment** requires security, availability, performance, monitoring, backups, and real dependency interactions.

Therefore, the practical goal is **equivalence in attributes that affect the behavior under test**, not matching every configuration string identically. A unique-constraint test only needs PostgreSQL with matching schema/constraints; it does not need production endpoints or passwords. A TLS or load-balancer test needs another environment possessing topology matching the behavior to prove.

| Configuration Type | Parity Level to Protect | Can Test and Deploy Differ? |
| --- | --- | --- |
| DBMS, SQL dialect, data types | Same engine and SQL behavior under test | Database name, hostname, and credentials can differ |
| Migrations and schema | Same migration sequence, constraints, indexes | Initial seed data can be separate |
| Transactions, isolation, commit/rollback | Same semantics for the business operation under test | Connection pool size can differ if pool contention isn't being measured |
| REST mapping, validation, security policy | Same API contract and access rules | Principals/test tokens, hostnames, and ports can differ |
| Message schema, serializer, keys, topic policy | Protocol, format, retry, ack compatibility | Dedicated topic names/prefixes, consumer groups, broker URLs |
| HTTP client, timeouts, retries, TLS | Same handling branches and critical thresholds | URLs point to HTTP stubs or sandboxes; separate secrets |
| Business-affecting feature flags | Values chosen deliberately and verified | Can vary across test scenarios; must be stated explicitly |
| Observability, secrets, logs | Remains observable without leaking secrets | Destinations and values differ; never copy production secrets |

### An Example of Appropriate Fidelity

To test the unique constraint on `enrollments(learner_id, course_id)`, use **PostgreSQL Testcontainers** with the application's migrations. To test HTTP `503` handling from an access-grant API, use the **real HTTP client** with WireMock acting as partner. To test a production gateway's certificate chain, plain HTTP WireMock is insufficient: TLS/CA/proxy behavior must be verified in a suitably configured environment.

Thus, every test must document **which dependencies run real, which are simulated, and which assumptions remain untested**.

## 3. Mapping Boundaries and Configuration Sources

Suppose an application exposes `POST /api/enrollments`. The service checks enrollment eligibility, saves both enrollment and outbox in one transaction; a publisher sends `EnrollmentCreated` to Kafka, and a consumer calls an HTTP API granting access to learning materials.

```mermaid
flowchart LR
    A["REST client"] --> B["Security + MVC<br/>Profiles, port, auth, validation"]
    B --> C["Enrollment service<br/>Feature flags, transaction"]
    C --> D["Repository adapter<br/>JPA/JDBC configuration"]
    D --> E[("PostgreSQL<br/>Driver, schema, migrations, constraints")]
    C --> F["Outbox writer"]
    F --> E
    E --> G["Outbox publisher<br/>serializer, retry"]
    G --> H[("Kafka<br/>topic, partitions, acks")]
    H --> I["Consumer<br/>group, deserializer, retry"]
    I --> J["HTTP client adapter<br/>URL, auth, timeout"]
    J --> K["Partner / sandbox / stub"]
```

Every link depends on a **configuration contract**. If a contract only holds in the test environment, tests can hide deployment defects. Relying only on mock return values cannot prove real serialization, real schemas, or real commits.

Start with a control table:

| Boundary | Configuration That Can Alter Behavior | What Bugs Should Tests Catch? |
| --- | --- | --- |
| HTTP → MVC | `spring.profiles.active`, filters, validation, message converters | Bad JSON passes, wrong HTTP status, bypassed auth |
| Service → database | datasource, dialect, transaction manager, isolation | Missing rollback, bad SQL, duplicate records under concurrency |
| Migration → database | Flyway/Liquibase enabled, migration path, schema | Missing tables/constraints or schema drift |
| Publisher → Kafka | bootstrap servers, serializer, acks, topic, key | Failed publish, malformed payload, schema incompatibility |
| Kafka → consumer | group ID, deserializer, offset, retry, DLQ | Missed messages, duplicate processing, poison message stalls |
| Client → partner HTTP | base URL, timeout, retry, token, TLS | Wrong outgoing request, infinite hang, misread errors |

## 4. Managing Spring Boot Configuration to Reduce Drift

### 4.1. Separating Shared Invariants from Environment-Specific Values

Spring Boot supports multiple property sources: `application.yml`, profile-specific documents, environment variables, system properties, and external config sources. **Precedence order across sources** determines effective values; never read one YAML file and assume it matches what the application context sees.

A reference layout:

```text
application.yml           # Shared contract / intentional defaults
application-test.yml      # Values dedicated to test runs
application-staging.yml   # Staging connection settings
application-prod.yml      # Production connection settings

Environment variables / secret store
                          # Runtime endpoints and credentials
```

Example shared configuration section:

```yaml
# application.yml — application config example, not a file generated by this lesson
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true
    locations: classpath:db/migration

integration:
  access-service:
    base-url: ${ACCESS_API_BASE_URL}
    connect-timeout: 2s
    read-timeout: 5s
```

Both `ddl-auto: validate` and `flyway.enabled: true` stay shared so tests and deployments validate schemas from migrations instead of generating schemas through a test-only mechanism. Properties under `integration.access-service.*` are **application-defined configuration**, taking effect only if the app binds them via `@ConfigurationProperties` or reads them directly.

Test-only settings belong in the test profile or are supplied by the test harness:

```yaml
# application-test.yml — example
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true

# Datasource URL, username, password will be supplied by Testcontainers
# via @DynamicPropertySource; do not hardcode container ports.
```

Staging and production use environment variables or secret managers for connection details, such as standard Spring Boot properties:

```text
SPRING_DATASOURCE_URL
SPRING_DATASOURCE_USERNAME
SPRING_DATASOURCE_PASSWORD
ACCESS_API_BASE_URL
```

Environment variables are merely one delivery mechanism. Enterprise policies may use Kubernetes Secrets, Vault, or other solutions. **Never place production credentials in source code, repositories, fixtures, or CI logs.**

### 4.2. Verifying Effective Values, Not Just Reading Files

The example below verifies the test profile loads the expected Hibernate/Flyway settings:

```java
@SpringBootTest
@ActiveProfiles("test")
class PersistenceConfigurationIT {
    @Autowired Environment environment;

    @Test
    void usesMigrationManagedSchema() {
        assertThat(environment.getProperty(
            "spring.jpa.hibernate.ddl-auto")).isEqualTo("validate");
        assertThat(environment.getProperty(
            "spring.flyway.enabled", Boolean.class)).isTrue();
    }
}
```

This is a **configuration assertion**, not proof that migrations ran or constraints exist. Therefore, pair it with tests against a real database. Also, avoid forcing all settings to identical values without considering their meaning: the aim is protecting properties capable of altering business outcomes.

### 4.3. Feature Flags Must Be Tested Intentionally

A flag like `enrollment.allow-waitlist` can shift behavior from "reject full course" to "add to waitlist." If tests always run with the flag `false` while deployment sets it `true`, an entire set of business branches goes untested.

Include tests for permitted configurations relevant to production:

| Flag State | Behavior to Prove |
| --- | --- |
| `allow-waitlist=false` | Full course returns error per contract and creates no enrollment |
| `allow-waitlist=true` | Full course records waitlisted enrollment per contract |

You do not need every combination when flag counts are huge. Prioritize flags that alter paths across API, service, database, and messaging, especially combinations actually deployed.

## 5. Database: Same Engine and Same Migration Path

### 5.1. Why Can H2 Produce "False Green" Tests?

H2 helps for certain fast checks, yet it is not PostgreSQL. Differences that can impact integration tests include:

- SQL dialects, types like `UUID`, `JSONB`, enums, arrays, and `INSERT ... ON CONFLICT`.
- Constraints, indexes, collation, string comparison, `NULL` handling, and unique key edge cases.
- How the engine enforces isolation, locks, race conditions, and deadlocks.
- Migration SQL/DDL using PostgreSQL features.
- Timestamps/timezones and driver type mapping.

For example, protecting the invariant against duplicate enrollments:

```sql
ALTER TABLE enrollments
  ADD CONSTRAINT uq_enrollment_learner_course
  UNIQUE (learner_id, course_id);
```

A test running H2 and auto-creating schemas via `hibernate.hbm2ddl.auto=create-drop` may skip PostgreSQL migrations while repository assertions pass. Once deployed, a missing constraint allows duplicates under concurrent requests.

**Solution:** run persistence integration tests on PostgreSQL Testcontainers using the exact migration source deployment uses. Verify clean migrations from an empty database; for upgrading systems, also test the upgrade path from prior schema versions.

### 5.2. Database Configuration Properties to Consider

| Property | Risk When Test Differs from Deployment | Verification Suggestion |
| --- | --- | --- |
| DB engine/version | Different syntax or execution plans | Pin PostgreSQL container compatible with deployment version |
| Migration location/version | Missing constraints or new columns | Run real Flyway/Liquibase, verify schema |
| Hibernate DDL mode | Test auto-creates schema, deploy does not | Use `validate` and migrations in parity tests |
| Transaction manager | Commit/rollback differs from production path | Trigger real service, check state after request |
| Isolation/locking | Test misses race conditions | Concurrency tests against real DB, assert final invariant |
| Timezone/collation | Different data sorting/comparison | Test timezone-sensitive data or Vietnamese accents when relevant |
| Driver/pool | Connection errors, timeouts, pool exhaustion | Use same JDBC driver; test pool/timeouts when in scope |
| DB user privileges | Migrations or queries pass in test yet lack deploy privileges | Staging checks app roles/privileges; avoid over-privileged app users |

Not every test needs a production-sized connection pool. Yet if the goal is catching deadlocks, connection exhaustion, or timeouts, pool sizing and concurrency become **in-scope configuration**.

## 6. Hands-On: JUnit + Spring TestContext + PostgreSQL Testcontainers

Suppose the app uses Spring Boot, Flyway, and PostgreSQL with tables `learners`, `courses`, and `enrollments`. Migrations define foreign keys and a unique constraint on `(learner_id, course_id)`. The test below verifies **the real DB engine, migration policy, and storage invariant**.

Typical dependencies: `spring-boot-starter-test`, `spring-boot-starter-jdbc` or JPA starter, PostgreSQL JDBC driver, Flyway plus its version-matching PostgreSQL module, `org.testcontainers:junit-jupiter`, and `org.testcontainers:postgresql`. The example uses `@DynamicPropertySource`, so `@ServiceConnection` is not required.

```java
import java.sql.Connection;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
class EnrollmentDatabaseParityIT {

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
    void actuallyUsesPostgreSQL() {
        String databaseProduct = jdbc.execute(
            (ConnectionCallback<String>) connection ->
                connection.getMetaData().getDatabaseProductName()
        );
        assertThat(databaseProduct).isEqualTo("PostgreSQL");
    }

    @Test
    void migrationEnforcesUniqueEnrollmentConstraint() {
        UUID learnerId = UUID.randomUUID();
        UUID courseId = UUID.randomUUID();

        // Fixture matching test schema, independent of stale records.
        jdbc.update(
            "INSERT INTO learners (id, email) VALUES (?, ?)",
            learnerId, "learner-" + learnerId + "@example.test");
        jdbc.update(
            "INSERT INTO courses (id, code, status) VALUES (?, ?, ?)",
            courseId, "course-" + courseId, "OPEN");

        jdbc.update(
            """
            INSERT INTO enrollments (id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """,
            UUID.randomUUID(), learnerId, courseId);

        assertThatThrownBy(() -> jdbc.update(
            """
            INSERT INTO enrollments (id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """,
            UUID.randomUUID(), learnerId, courseId))
            .isInstanceOf(DuplicateKeyException.class);

        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE learner_id = ? AND course_id = ?
            """,
            Integer.class, learnerId, courseId);
        assertThat(count).isEqualTo(1);
    }
}
```

**Scope and assumptions:** this is template code applicable when the project has the matching schema, migrations, and dependencies. If tables have extra required columns, fixtures must populate them; if Spring Security or consumers start in the application context, provide matching test configuration. The test does not certify every schema constraint: it specifically proves the database engine and chosen unique constraint. To confirm Flyway applied a specific version, inspect migration history and concrete schema per contract.

### Why Are These Test Results Meaningful?

- `@SpringBootTest` builds real beans via Spring TestContext; the `test` profile selects the verified configuration.
- `PostgreSQLContainer` starts real PostgreSQL; `@DynamicPropertySource` injects dynamic container URL, user, and password into the datasource.
- The test queries `DatabaseMetaData` to confirm the datasource truly connects to PostgreSQL rather than being silently overridden by another config.
- The test inserts rows via real JDBC; the second insert violates the migration-created constraint.
- The final assertion reads actual persisted count, avoiding confusing "an exception was thrown" with "data remains consistent."

**Caution with transactions:** the example does not place `@Transactional` on the test class, because the goal is observing real persisted results. In `@DataJpaTest` tests, a test transaction can wrap part of behavior; with JPA, know when flushes occur so constraint violations surface. When testing application service rollback, invoke the **service or API** and inspect the DB after the business transaction ends instead of substituting test rollback.

**Caution with context caching:** Spring TestContext can cache application contexts across test classes. If a `@Container` stops after one class while another class reuses the cached context, the datasource can point to a stopped DB. Align container and context lifecycles: use per-class contexts/containers, or singleton containers with sufficient lifetime and an aligned cache strategy. Avoid adding `@DirtiesContext` everywhere unless necessary, as it slows CI.

## 7. HTTP and Security Configuration: Test Through the Path to Prove

`MockMvc` is great for testing routing, binding, validation, and controllers in-process. However, it opens no TCP socket, so it does not prove networking, load balancers, reverse proxies, or TLS termination. When a test must verify real HTTP connections from client to embedded server, use:

```java
@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.RANDOM_PORT)
class EnrollmentHttpTransportIT {
    @Autowired TestRestTemplate client;

    // @Test: send real HTTP to app running on random port;
    // supply test auth/token if endpoint requires authentication.
}
```

Never disable Spring Security in tests and claim authentication/authorization paths were verified. For pure DB tests, mocking a principal or scoping out security is fine if documented. For API security contract tests, run real security filters, generate valid test identities, and verify `401`, `403`, and permitted cases.

Common HTTP drift points:

| Configuration | Error When Differing from Deployment | How to Verify |
| --- | --- | --- |
| Context path, routes, HTTP methods | Production clients hit `404`/`405` | Test against exact contract URLs |
| JSON serialization/date formats | Request/response fields or timestamps shift | Assert JSON body, content type, and schema |
| Bean Validation | Requests missing fields slip through | Test `400` and field errors per contract |
| Security filters/role mapping | Test wide open; deploy rejects or leaks data | Test real permissions at MVC/HTTP boundary |
| CORS, forwarded headers, proxies | Browser or gateway misbehaves | Smoke test through staging gateway when a risk |
| Compression/TLS/HTTP version | Client incompatible with edge infrastructure | Integration/smoke tests at appropriate network layer |

You do not need a gateway or TLS in every pull request. Yet a `MockMvc` test cannot serve as evidence for operational behaviors outside Spring MVC.

## 8. Messaging: Broker, Serializer, and Processing Policy Compatibility

A test running only `verify(publisher).send(...)` proves a method call, not that the message serialized properly, reached the right broker topic, or deserializes in consumers. Testing messaging boundaries requires a test Kafka broker, real producer/consumer, and matching schema contracts.

| Parameter / Contract | Drift Risk | Appropriate Assertion |
| --- | --- | --- |
| Topic name/prefix | Publisher sends to wrong topic | Consumer probe receives message on expected topic |
| Key and partitioning | Messages for same aggregate reorder | Assert key and ordering logic within a partition |
| Serializer/deserializer | Incompatible JSON/Avro/Protobuf | Schema round-trip and version compatibility |
| `acks`, retries, timeouts | Lost events or duplicate sends | Test error handling and replay behavior |
| Consumer group, offset policy | Consumer skips or re-reads messages | Controlled ingress and consumption progress tests |
| DLQ and backoff | Poison message blocks stream forever | Failed message routed per policy; subsequent flow continues |
| Idempotency by `eventId` | Retry grants access multiple times | Receiving same event twice produces one business effect |

### Example: Testing Publisher/Consumer with a Real Broker

```mermaid
flowchart LR
    F["Fixture: committed outbox event"] --> P["Real publisher"]
    P --> K[("Kafka Testcontainer")]
    K --> Probe["Test consumer probe"]
    Probe --> Assert["Assert topic, key, eventId, payload"]
```

Design such a test as follows:

1. Create an outbox record with a distinct `eventId` and `aggregateId`.
2. Run the real publisher pointing at Kafka Testcontainers' bootstrap server.
3. Wait with a bounded timeout for the consumer probe to receive the event on the right topic/key/schema.
4. Induce a transient broker outage (in a separate test) to verify retry and outbox state.
5. For the business consumer, resend the same `eventId` and verify idempotency.

Due to async execution, use Awaitility or bounded conditional polling; **never** use fixed `Thread.sleep` as a success criterion. When asserting "no side effect occurred," observe a signal that the message was processed—such as offset/ack, DLQ record, or status table—before concluding.

**Production parity:** broker and client library versions should be pinned/matched against deployment, including schema registry if used. Bootstrap servers, topic namespaces, and credentials stay test-specific; meaningful protocol settings, serialization, and retry branches must be exercised.

## 9. External APIs: Simulate Responses While Keeping the Real Adapter

Never call production partner services in CI to generate fixtures or induce errors. For outbound HTTP, it is usually better to run the real HTTP client adapter against a stub server like WireMock/MockWebServer:

```mermaid
flowchart LR
    S["Service"] --> C["Real HTTP client adapter<br/>timeout/retry/auth/headers"]
    C --> W["HTTP stub server<br/>200 / 429 / 503 / malformed JSON"]
    W --> A["Assert request + response + state"]
```

Configurations to keep compatible include:

- **Base URL and path:** test points URL to the stub, while path, method, headers, and body are verified per contract.
- **Authentication:** use test tokens or have the stub verify header format; never store production secrets.
- **Timeouts:** configure realistic connect/read timeout behavior and test hanging/dropped connections.
- **Retry/backoff:** verify bounded retry counts, which error codes retry, and which do not.
- **Serialization:** test dates, decimals, enums, null fields, and mandatory request/response fields.
- **TLS/CA/proxy:** when this poses a deployment risk, run separate staging/smoke tests along that connection path.

For example, if a partner returns `200` yet omits mandatory `accessId`, the adapter must not mark access as granted. If the partner returns `429`, the client must execute its bounded retry policy. HTTP stub tests prove client handling of these cases, yet **cannot prove the real partner obeys the contract**: add contract tests or smoke tests in an integration environment.

## 10. Fixtures, Transactions, and Data Isolation Are Also Part of Parity

Two environments running identical PostgreSQL can still diverge in tests if data and transactions are configured differently from production.

### Fixtures Must Match Business Preconditions

Example for testing duplicate enrollment:

```text
Given:
  learner exists
  course exists and is OPEN
  enrollment (learnerId, courseId) already exists in test PostgreSQL

When:
  POST /api/enrollments with the same ID pair through real web adapter

Then:
  returns error/idempotent response per contract
  total enrollments for the ID pair remains 1
  no second outbox event is created
```

Never rely on mysterious pre-existing records. Each test should generate unique UUIDs/namespaces, establish preconditions itself, and query state by those IDs. If cleanup is needed, clean within a dedicated test database respecting foreign-key order and avoiding deleting parallel tests' data.

### Test Transactions Can Mask Real Behavior

Placing `@Transactional` on an API test using `MockMvc` in the same thread can wrap the test transaction around the application transaction. The test reads uncommitted data and falsely concludes the request committed. With a real HTTP server on another thread, test rollback typically fails to roll back server-committed writes.

Therefore, to prove **business transactions**:

1. Call the real service or API entry point per scope.
2. Do not wrap the entire flow in a test transaction if it alters commit semantics.
3. Observe data after the request finishes via an appropriate connection.
4. For outbox write failures, trigger failure at the exact point and verify both enrollment and outbox roll back together.
5. For two concurrent requests, assert the final invariant in PostgreSQL instead of merely calling `exists()` twice.

### Time, Locale, and Access Privileges

If business rules depend on enrollment deadlines, inject a controllable `Clock` to test time boundaries. Check JVM, application, and database timezones and timestamp storage (e.g., UTC). If the app handles Vietnamese course titles, test collation/sorting on PostgreSQL matching real expectations. Testing permissions with an overly privileged DB account can hide deployment failures when the app user lacks grants; verify roles on staging per operational policy.

## 11. Layered Parity Strategy for CI Pipelines

Not every test needs the full production stack. CI can organize evidence layers by risk:

| Verification Tier | Dependencies | Goal | Suggested Cadence |
| --- | --- | --- | --- |
| Unit + static config | No real broker/DB needed | Verify logic and invariant config values | Every PR |
| Web adapter | Spring MVC, scoped security, substituted service | Validation, JSON, HTTP error mapping | Every PR |
| Persistence IT | PostgreSQL Testcontainers + real migrations | SQL, constraints, transactions, schema | Every relevant PR; prioritized in main CI |
| API-to-DB IT | MVC + service + PostgreSQL/outbox | Commits/rollbacks and real API behavior | Integration CI |
| Messaging IT | Kafka Testcontainers + producer/consumer | Schema, topic, ack, retry, idempotency | Integration CI |
| Outbound HTTP IT | Real client + HTTP stub | Timeouts, retries, serialization | Integration CI |
| Smoke/staging | Deployed components, gateway/TLS, sandbox deps | Catch CI drift, secrets/permissions/network | Pre/post-deploy or scheduled |

### Reproducible Operational Practices

1. **Pin versions** of PostgreSQL/Kafka containers via a compatibility matrix and manage upgrades deliberately; use digests for strict reproducibility.
2. **Run the same migration artifact** as deployment; never build test schemas silently with different SQL.
3. **Load config from deterministic sources:** clear profiles, explicit test overrides, no hardcoded random ports/hostnames.
4. **Isolate data and dependencies** across CI workers: unique UUIDs, distinct topics/groups/correlation IDs, controlled HTTP stub resets.
5. **Set bounded timeouts** on connections, container startup, and event waits; collect logs on failure.
6. **Record provenance:** Git commit, pinned images/versions, active profiles, and relevant property names. Never log passwords/tokens/secrets.
7. **Keep a small staging smoke suite** covering intentional CI-vs-deployment differences (TLS, proxies, DB privileges, secrets managers).

CI running Testcontainers requires Docker or a compatible runtime with adequate resources. When containers fail to start, report it clearly as a test environment error, **not** evidence that business code is broken.

### Testing Version Matrices and Config Changes

When preparing to upgrade PostgreSQL, Kafka client, Spring Boot, or drivers, run core tests against both **current and target versions**, rather than assuming compatibility. Only expand the matrix across layers with genuine compatibility risk: SQL/migrations, schema serialization, transactions, MVC/security. Document intentional runtime differences as explicit decisions backed by verification.

## 12. Anti-Patterns to Eliminate

| Practice Causing "False Greens" | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Test on H2, deploy to PostgreSQL without PostgreSQL IT | Misses SQL dialects and constraints | Add PostgreSQL Testcontainers with real migrations |
| Test uses `ddl-auto=create-drop`, deploy uses Flyway | Test schema can diverge from deployment | Run identical migrations with Hibernate `validate` |
| Completely disable security in "API integration tests" | Fails to verify auth/filters/role mapping | Use test principals and verify security paths |
| Mock repository in tests claiming to verify the database | No real SQL, transactions, or commits | Keep real repository + database |
| Mock publisher and claim events reach Kafka | Skips serialization, topics, and broker | Real producer/consumer with Kafka Testcontainers |
| Mock HTTP client instead of stubbing HTTP server | Skips adapter URL/headers/body/timeouts | Keep real client, use HTTP stub |
| Test profile flips business flag without testing deployed branch | Production branch lacks coverage | Test all deployable flag values |
| Copy production credentials into tests | Security risk and unintended environment impact | Use test credentials, sandboxes, or dedicated containers |
| Wrap every API test in `@Transactional` | Fails to prove app commit/rollback | Separate fixtures from business transactions |
| Use `Thread.sleep` waiting for messages | Tests become runner-speed dependent | Wait on observable conditions with timeouts |
| Assert only "config property = X" | Does not prove runtime effect | Also verify behavior at real boundaries |
| Update config yet forget deployment manifest | CI green while production runs old config | Verify artifacts/manifests and staging smoke tests |

## 13. Practice Exercise: Catching Configuration Drift Before Deployment

A development team reports:

> "Enrollment API and repository tests are all green in CI; after deploy, duplicate enrollment requests sometimes create two rows, and consumers fail to grant course access."

Additional facts:

- CI uses H2 and `ddl-auto=create-drop`; staging uses PostgreSQL and Flyway.
- CI mocks the Kafka publisher; staging runs real Kafka.
- Tests always set `enrollment.publish-events=false`; staging enables it.
- Staging consumer expects schema version `2`; publisher still emits version `1`.

### Hypothesis Analysis

| Symptom | Hypothesis to Test | Additional Test to Add |
| --- | --- | --- |
| Duplicate enrollments under concurrency | Schema lacks unique constraint or service only checks `exists` before writing | PostgreSQL Testcontainers + migrations + two concurrent requests |
| Publisher emits no events | Flag differs; outbox path never ran in CI | API-to-DB IT with flag enabled asserting outbox; publisher IT |
| Consumer fails to process | Producer/consumer schema version mismatch | Kafka IT with real serializer and consumer asserting payload/version |
| Deploy missing migrations | Pipeline runs wrong migration version or lacks permissions | Check schema history and upgrade migrations on staging |

### A Plan to Fix the Test Strategy

1. Move persistence ITs to PostgreSQL Testcontainers; run Flyway on an empty DB and test the unique constraint.
2. Add API-to-DB ITs verifying enrollment and outbox commit atomically with flags matching deployment.
3. Add Kafka publisher/consumer ITs verifying schema version, topic, keys, and real idempotency.
4. Add flag configuration, database version, migration version, and schema version to the pre-deploy checklist.
5. Run a small staging smoke test verifying broker permissions, URLs, secrets, and infrastructure topology.

### Self-Assessment Questions

1. Why does "same configuration property name" not guarantee identical behavior between test and production?
2. Which property must match when testing a unique constraint: hostname, password, or DB engine/schema?
3. Does a `@WebMvcTest` prove HTTPS through a load balancer? Why or why not?
4. When H2 tests pass yet production PostgreSQL fails, at which boundary should you add tests?
5. How can you test bad partner API responses without calling production?
6. Why can a flag enabled on staging yet disabled in CI strip messaging tests of value?
7. When tests use `@Transactional`, what can cause "committed" checks to yield false conclusions?
8. Which config details belong in CI logs and which values must be redacted?

## 14. Review Checklist Before Accepting an Integration Test

- [ ] Test name accurately describes the entry point and boundaries actually exercised.
- [ ] Database engine and schema/migrations match the defects the test aims to catch.
- [ ] Test does not auto-generate a schema different from deployment migrations.
- [ ] Business-impacting Spring profiles/feature flags are loaded and verified intentionally.
- [ ] Security, validation, and transactions are not disabled or mocked at the boundary under test.
- [ ] When testing Kafka, real producers/consumers and serializers pass through a test broker.
- [ ] When testing HTTP dependencies, the real client adapter talks to a controllable HTTP stub.
- [ ] Fixtures, topics/consumer groups, and correlation IDs do not collide across tests.
- [ ] Async assertions use completion conditions and bounded timeouts.
- [ ] Oracles inspect both API output and committed data/events when required by contract.
- [ ] Intentional differences from deployment are documented with compensating tests.
- [ ] No production secrets or real user data are used in integration tests.

## 15. Conclusion

Maintaining configuration parity is not copying all of production into tests. It means **ensuring conditions that affect business behavior and integration contracts are verified in a sufficiently equivalent environment**, while proactively isolating endpoints, credentials, and test data. Use consistent Spring configs, PostgreSQL and Kafka Testcontainers at boundaries needing real infrastructure, HTTP stubs for external dependencies, and explicit fixtures and transactions. Pairing that evidence with staging smoke tests for networking, permissions, and secrets catches configuration drift early, keeps CI reliable, and reduces post-deploy incidents.
