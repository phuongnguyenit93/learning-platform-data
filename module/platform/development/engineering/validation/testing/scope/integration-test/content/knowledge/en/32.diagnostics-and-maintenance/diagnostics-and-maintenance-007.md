# Verified Upgrades of Infrastructure Dependencies, Images, and Frameworks

> **Chapter:** Diagnostics and Maintenance  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn integration test design to verify real interactions across API, service, database, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so suites run reliably in CI.

## 1. Learning Objectives

After this lesson, learners can:

1. Build an **evidence-backed inventory** across dependency layers: JDK, Gradle, Spring Boot, Spring Framework, Spring Data/JPA/Hibernate, JDBC driver, JUnit, Testcontainers, Docker runtime, and images for PostgreSQL, Kafka, Redis, or HTTP stubs.
2. Design a **compatibility matrix** by version and inter-service contract instead of declaring an upgrade safe merely because the build compiles.
3. Scope the blast radius and risks of upgrading client libraries, frameworks, database images, broker images, migrations, or multiple components at once.
4. Select **discriminating integration tests** that catch regressions in transactions, mapping, serialization, message acks, retries, timeouts, connection pools, schema migrations, and committed data.
5. Execute staged verification gates: baseline → minimal change → compile/unit → container smoke → contract/integration → resilience/CI → rollout.
6. Record complete evidence: before/after state, image digests, dependency graphs, SQLState, broker metadata, redacted logs, benchmarks/flaky rates, and reproduction commands.
7. Design realistic rollback/roll-forward plans, especially for database schemas, data, or Kafka protocol upgrades where reverting to an old image is impossible.
8. Distinguish **upgrade-induced defects** from flakiness caused by environment, Docker, fixtures, resource contention, or dependency resolution drift.

**Expected takeaway:** a successful upgrade does not mean "all packages updated and the pipeline went green once." Success means **critical contracts remain valid on the new runtime combination, backed by evidence, repeatability, and an actionable recovery plan if deployment runs into trouble**.

## 2. Opening Scenario: Green Build, Consumer Writes Corrupted Data

A team upgrades Spring Boot, the JDBC driver, and the Kafka image in a single pull request. The build compiles and unit tests PASS. Yet staging discovers that some `OrderCreated` events deserialize currency incorrectly, some Kafka integration tests time out during rebalance, and PostgreSQL raises unique-constraint errors later than expected at transaction commit.

Possible causes include:

- Changes in Jackson serializer/deserializer behavior or type mapping.
- Spring Kafka listener/error-handler defaults, acknowledgement modes, or retry configs.
- Changes in client/broker protocol behavior or startup/advertised listeners.
- JDBC driver, Hibernate mapping, JDBC timestamp precision, or flush timing changes.
- Flyway/Liquibase migrations and real schemas diverging from local environments.
- Spring TestContext cache creating/closing Testcontainers with incompatible lifecycles.
- CI runners lacking Docker resources, pulling images slowly, or containers failing readiness checks.

Upgrading multiple layers in one PR makes pinpointing the culprit hard. Merely rerunning until green risks shipping a regression to production.

~~~mermaid
flowchart TD
    A[Upgrade version/image] --> B[Build + unit PASS]
    B --> C[Real containers: DB / Kafka / Redis]
    C --> D[Contract + integration scenarios]
    D --> E{All invariants met?}
    E -->|No| F[Isolate layer + compare baseline]
    F --> G[Shrink change set or fix compatibility]
    G --> C
    E -->|Yes| H[CI matrix + migration + resilience]
    H --> I{Evidence and rollout ready?}
    I -->|No| F
    I -->|Yes| J[Canary/rollout with monitoring and rollback plan]
~~~

**Technical reality:** identical API names, schema objects, or Docker image tags do not guarantee behavioral compatibility. Integration tests must verify the **real communication boundaries**.

## 3. Distinguishing Upgrade Types Before Changing Versions

| Change Type | Examples | Contracts Potentially Affected | Minimum Evidence |
|---|---|---|---|
| JDK/Gradle wrapper | New JDK LTS, new Gradle plugin | Bytecode, toolchain, test discovery, JVM defaults | Compile, unit, integration test tasks, toolchain report |
| Spring Boot/Framework | Spring Boot release line | Auto-configuration, TestContext, bean lifecycle, MVC/WebFlux | App startup, HTTP contract, context cache, profile overrides |
| Spring Data/JPA/Hibernate | ORM or transaction manager | SQL generation, identifier strategy, flush/commit, dirty checking | Repository + DB constraint + transaction tests |
| JDBC/DB client | PostgreSQL JDBC driver, connection pool | TLS, type mapping, prepared statements, connection behavior | Connect, CRUD, timestamp/JSON/UUID, pool/timeout |
| Spring Kafka/client | Kafka listener/serializer | Headers, groups, ack, retry, DLT, poll/rebalance | Produce/consume, idempotency, DLT, offset oracle |
| Testcontainers/JUnit | Java test library + Docker integration | Container lifecycle, wait strategy, JUnit extensions | Test discovery, readiness, cross-class lifecycle |
| Database image | PostgreSQL major/minor | Engine semantics, extensions, collation, migrations | Migration from existing data, SQL integrity, rollback plan |
| Broker/cache image | Kafka, Redis | Protocol/version, persistence, ACL, TTL, retries | Round trip/consumer group/TTL/failure recovery |
| HTTP stub/service | MockWebServer, WireMock, or API provider | Response matching, timeout, TLS, body/header contracts | Client integration + negative cases |
| Docker/CI runtime | Docker Engine, runner base image | Networking, CPU/memory, architecture, pull/auth | Fresh-run CI, readiness/health, resource telemetry |

### 3.1. Three Distinct Version Layers

**Build-time version:** dependencies and Gradle toolchains resolved at compile time.

**Test-runtime version:** JARs on the test classpath, actual Docker images pulled/executed, PostgreSQL `server_version`, Kafka broker version, and container networking.

**Production/runtime version:** versions deployed in live environments, which can differ from tests in configuration, extensions, cluster topology, and rolling upgrades.

Reporting only `spring-boot=...` from a build file is insufficient; you must know what resolved at runtime and which dependency versions the integration tests actually talked to. Never guess version numbers from artifact names or tags when proving exact digests.

### 3.2. Upgrading Dependencies Differs from Upgrading Schemas/Data

Client library upgrades can usually be reverted in source/dependencies and rebuilt. Yet once migrations transform data or a PostgreSQL major upgrade alters the data directory format, **reverting to the old image may not be able to read the new data**. Rollback plans must address code, images, database schemas, database storage, event schemas, and side effects separately.

## 4. Starting from a Reproducible Baseline

Before altering any version, snapshot the baseline on a healthy branch.

| Group | Facts to Record | Comparison Purpose |
|---|---|---|
| Source/build | Commit SHA, Gradle wrapper, plugin versions, Java toolchain, dependency locks | Pin exact code and library set |
| Test tasks | `test`/`integrationTest` invoked, discovered count, skip flags | Avoid mistaking unrun tests for green builds |
| Containers | Image reference, immutable digest if available, host arch, version query | Confirm exact DB/broker/cache engines |
| Database | Migration history, schema checksums, encoding, collation, extension versions | Catch schema drift |
| Messaging | Topics, partitions, serializers, consumer groups, retry/DLT configs | Compare semantics |
| Runtime config | Active profiles, non-secret feature flags, timeouts, pool sizes | Separate config errors from code bugs |
| Results | Test pass/fail, duration, flaky reruns, redacted logs | Measure regressions |
| Infra | Docker availability, CPU/RAM, network, parallel forks/shards | Account for CI contention |

### 4.1. What Never to Do When Capturing a Baseline

- Never edit code/config before saving evidence of the prior state.
- Never put credentials/secrets, raw PII, JDBC URLs with passwords, or full `env` dumps into artifacts.
- Never treat skipped tests as PASS.
- Never swap versions for "latest" without recording commit/manifest/digest.
- Never label a baseline solely by date while omitting SHA and image digests.

### 4.2. Integration-Specific Baseline Metrics

Beyond total test counts, record how many **real boundaries are exercised**:

- HTTP → service → DB transaction/commit.
- JPA mapping → PostgreSQL types/constraints.
- Outbox → Kafka producer acknowledgement.
- Kafka → consumer → DB projection.
- Redis cache/TTL/locks.
- HTTP client → external stub: 2xx, 4xx, 5xx, timeouts.
- Migrations from old schemas to new schemas.

A suite with 500 unit tests and 0 broker tests does not make a Kafka client upgrade safe.

## 5. Dependency Graphs, BOMs, Version Catalogs, and Lockfiles

A version may be declared directly or pulled in transitively. Upgrading Spring Boot simultaneously shifts many transitive modules (Jackson, Hibernate, Micrometer, Netty, Spring Data, etc.).

### 5.1. Prefer Centralized Version Management

Illustrative Gradle Groovy DSL when a project uses the Spring Boot plugin and compatible dependency management:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'X.Y.Z'
    id 'io.spring.dependency-management' version 'A.B.C'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

**This is a configuration template**, not a ready-to-run script: `X.Y.Z` and `A.B.C` are placeholders—never pick versions without reading compatibility and release notes for your target. In projects using native Gradle BOMs or version catalogs, maintain a single consistent version-management mechanism rather than stacking conflicting BOMs or arbitrary `force` rules.

### 5.2. Do Not Override Transitive Versions by Guesswork

Forcing a newer Jackson/Netty/Hibernate version outside the BOM can break ABI or behavioral assumptions untested by that Spring Boot release line. For urgent CVE patches:

1. Identify the exact artifact on runtime/test classpaths and its transitive path.
2. Check framework release notes and compatibility statements.
3. Apply the minimal policy-compliant override, recording rationale and linked issue.
4. Run tests covering the affected boundaries.
5. Remove the override once the upstream BOM incorporates the fix.

### 5.3. Dependency Locks + Image Digests

- Dependency lockfiles make Gradle resolution reproducible within locked configurations.
- Container image digests pin exact image bytes (e.g., `image@sha256:<actual-digest>`).
- Builds still depend on JDK/toolchain, architecture, plugin repositories, networking, migration data, and runtime configuration.
- Never invent a fake sha256 string and call it "pinned"; retrieve real digests from the registry/runtime.

### 5.4. Inspecting Changes at the Dependency Graph Level

Read-only Gradle diagnostic commands useful in real workflows include:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency org.postgresql
~~~

Configuration names depend on your Gradle project and task setup. These commands are presented as **learner guidance**, not commands run inside this article or guaranteed available in every repository.

## 6. Compatibility Matrices Instead of SemVer Assumptions

SemVer gives hints, yet cannot guarantee multi-layer runtime compatibility. Review release notes, upgrade guides, compatibility matrices, and integration contracts for each target.

| Components | Compatibility Checks | Failure Indicators |
|---|---|---|
| JDK ↔ Spring Boot/Gradle | Java baseline, toolchain support, bytecode, plugins | Class version errors, reflective access errors |
| Spring Boot ↔ Spring Framework | Auto-config, bean setup, TestContext, servlet/reactive | Context load fails, missing beans, wrong test slices |
| Boot ↔ Hibernate/Jakarta | Entity mappings, API namespaces, transactions | Mapping failures, changed flush semantics |
| Testcontainers ↔ Docker runtime | Supported engine/API, wait strategies, architecture | Container fails to start, readiness timeouts |
| JDBC ↔ PostgreSQL | TLS/auth, encoding, data types, server version | Connection errors, type conversion drift |
| Spring Kafka ↔ Kafka broker | Protocol, topic creation, SASL/TLS, transactions, listeners | Consumer stops polling, rebalances, DLT failures |
| Redis client ↔ Redis server | RESP/protocol, ACL/auth, serialization, TTL/cluster | Cache misses, timeouts, key prefix issues |
| Migration tool ↔ DB engine | Parser/dialect, extensions/collation, migration order | Startup migration fails, schema drift |
| CI runner ↔ container images | CPU architecture, Docker availability, network/ports | Local PASS, CI FAIL |

Fill out the matrix for the **exact system being upgraded**—never assume a version pair is supported without checking release notes at upgrade time. Store changelog links, target versions, and compatibility decisions inside the PR or change ticket outside source code.

### 6.1. Pick Small "Units of Change"

Clean change decomposition:

- PR A: upgrade dependency BOM/framework while holding image versions fixed.
- PR B: upgrade PostgreSQL image and run migration tests against the verified framework.
- PR C: upgrade Kafka/Redis images and test protocols/consumers.
- PR D: clean up deprecated APIs and remove temporary overrides.

Not every upgrade strictly requires four PRs; tightly coupled dependencies must move together. Yet when upgrading together, maintain a **before/after matrix** and verify each layer individually so regressions stay attributable.

## 7. Planning an Upgrade: Scope, Gates, Owners, and Rollback

Record the plan clearly:

~~~yaml
changeId: it-upgrade-example
reason: security-and-support-policy
sourceCommit: <actual-commit-sha>
target:
  springBoot: <approved-version>
  postgresqlImage: <approved-immutable-reference>
  kafkaImage: <approved-image-reference>
scope:
  - http-api-and-db
  - kafka-consumer
  - jdbc-and-jpa
requiredGates:
  - unit-and-compile
  - database-migration
  - api-db-integrity
  - kafka-roundtrip-and-dlt
  - ci-clean-run
rollback:
  application: redeploy-previous-artifact
  database: forward-compatible-migration-or-restore-plan
  broker: protocol-and-storage-compatible-recovery-plan
~~~

This is an **illustrative ticket structure**—do not copy placeholders into real config files. Application, database, and SRE/CI owners must agree who monitors and who holds rollback authority.

### 7.1. Measurable Acceptance Criteria

Examples:

- Full integration task discovers the baseline number of tests (with explanations for any additions/removals).
- HTTP/DB tests verify positive/negative paths and transaction behavior.
- Kafka publish → consume → commit produces exactly one side effect per event ID.
- Retry/DLT and consumer offset semantics remain within contract.
- PostgreSQL migrations succeed over legacy-version data; invalid rows remain rejected by constraints.
- Timeouts stay bounded; flake rates and p95 durations stay within team budgets.
- Image/JDK/dependency versions verified on a clean CI runner, not only a developer laptop.
- Viable rollback/recovery plan exists for upgraded data state.

## 8. Verifying Upgrades of Spring Boot, Spring Framework, and Spring TestContext

Framework upgrades can shift auto-configuration, bean creation, API error mapping, Jackson serialization, Spring Data/JPA flushing, TestContext caching, bean overrides, listener lifecycles, and default settings.

### 8.1. Context Startup Is Only the First Gate

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
class ApplicationContextSmokeIT {
    @Autowired JdbcTemplate jdbc;

    @Test
    void loadsContextAndConnectsToDatasource() {
        Integer answer = jdbc.queryForObject(
            "select 1", Integer.class);
        assertThat(answer).isEqualTo(1);
    }
}
~~~

`select 1` proves only basic context/database connectivity; it does **not** prove schema migrations, transaction rollbacks, JSON payloads, or consumer behavior. Next, verify the app uses the intended database/container and exact configuration.

### 8.2. Do Not Assume the Same Annotation Yields the Same Bean Graph

- `@SpringBootTest` can load different contexts across profiles, test properties, or bean overrides.
- `@DataJpaTest` may swap the DataSource for an embedded database depending on environment unless configured to preserve the real datasource.
- `@DynamicPropertySource` supplies properties only; container lifecycles must align with context caching.
- Mock/bean-override annotations change APIs and semantics across release lines; check release notes and verify the target component is actually overridden.
- Migrations from `javax.*` to `jakarta.*` across major framework jumps must cover entities, validators, and servlet/test dependencies.

For service connection tests where supported, verify `spring-boot-testcontainers` and connection-details wiring. Never swap an annotation name and assume context caching or mocks behave identically.

### 8.3. Contract Tests for a New Framework

1. Controllers accept valid requests and return expected HTTP status/body/headers.
2. Validation emits stable error codes without leaking internal exceptions.
3. Service transactions commit or roll back as before.
4. Entity mappings, timezones/precision, and UUID/JSON/enum columns work on real PostgreSQL.
5. HTTP client timeouts/retries and error classification honor contracts.
6. Kafka listeners/error handlers, DLT, and outbox semantics hold.
7. Parallel Spring TestContext runs never leak mutable singletons or fixtures.

**Never** let a single passing smoke test stand in for this contract suite.

## 9. Upgrading PostgreSQL Images, JDBC Drivers, and Migrations

PostgreSQL image upgrades can alter engine semantics, extensions, collation/encoding, client auth/TLS, JDBC type mappings, and query plans. Databases hold **durable state**, making rollbacks far harder than reverting a library.

### 9.1. Four Distinct Database Scenarios

| Scenario | Setup | Oracle |
|---|---|---|
| Fresh install | Fresh target container, migrations from scratch | Full schema, all constraints present |
| Upgrade | Old schema/version + synthetic legacy rows | Migration succeeds, backfill accurate |
| Application compatibility | Old/new apps sharing schema per rollout plan | Rolling deploy preserves contracts |
| Major engine upgrade | Backup/restore, dump/reload, or supported upgrade path | Data intact, extensions/collation verified |

**Never point an old major PostgreSQL image at a data directory upgraded by a newer major version to "roll back."** Rehearse backup/restore recovery or design forward-compatible migrations.

### 9.2. PostgreSQL Testcontainers Smoke Check

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PostgresUpgradeITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresUpgradeITConfig.class)
class PostgresImageSmokeIT {
    @Autowired JdbcTemplate jdbc;

    @Test
    void connectsToTargetPostgres() {
        String version = jdbc.queryForObject(
            "select current_setting('server_version')",
            String.class);
        assertThat(version).isNotBlank();
    }
}
~~~

This is an **illustrative skeleton** for Spring Boot releases supporting `@ServiceConnection` and required dependencies; supply real imports, dependencies, and application migrations. `postgres:16-alpine` is an example tag, not a universal recommendation without evaluating your stack.

### 9.3. Invariants to Verify After Image/Driver Upgrades

- NOT NULL, UNIQUE, FK, CHECK, and partial/functional indexes still enforce properly.
- Hibernate/JPA: save, flush, commit, optimistic locking, native queries.
- JDBC types: UUID, JSON, timestamp/timestamptz, numeric precision, bytea, and nulls where used.
- Transaction isolation, retries for `40001`/`40P01`, constraint SQLStates `23505`/`23503`.
- Migrations from legacy schemas and representative data, not only empty databases.
- Indexes, execution plans, and latencies for critical queries.
- PostgreSQL extensions, collation/encoding, timezone, and security where relevant.

Illustrative metadata queries:

~~~sql
select current_setting('server_version');
select current_setting('server_encoding');
select current_setting('TimeZone');
select current_setting('transaction_isolation');
~~~

Exercise invalid INSERT/UPDATE/DELETE statements to verify **real DB constraints**, rather than stopping at Bean Validation or H2 behavior.

### 9.4. Schema Evolution: Expand Then Contract

When renaming/dropping columns or changing constraints:

1. **Expand:** add new nullable/compatible columns; new code reads both formats.
2. **Migrate/backfill:** transform data with validation, checkpoints, and batched transactions.
3. **Dual-read/dual-write or bridge:** define temporary behavior clearly when multiple app versions coexist.
4. **Switch:** cut over verified consumers/readers.
5. **Contract:** drop legacy columns/constraints only after no old version needs them.

Not every migration is reversible; prepare a restoration plan before rollout, especially for non-reconstructible data.

## 10. Upgrading Kafka Brokers/Images, Clients, and Spring Kafka

Kafka upgrades must verify **protocol and eventual side effects**, not just connectivity.

| Test | Invariant | Oracle |
|---|---|---|
| Producer | Event key/headers/schema/serialization | Broker record + metadata |
| Consumer | Correct payload/version deserialization | Typed event + consumer observation |
| Business effect | Consumer commits projection/ledger | DB query by eventId |
| Duplicate delivery | One logical event yields one effect | Dedup marker and scoped row count |
| Retry/DLT | Bounded retries, poison events to DLT | DLT record by eventId/reason |
| Offset/ack | Group offsets follow policy | Consumer offset query |
| Rebalance | No lost or duplicated side effects | Terminal state + idempotency |
| Security | SASL/TLS/ACL continue working | Broker/client integration |

### 10.1. Broker Ack Is Not Consumer Completion

~~~java
UUID eventId = UUID.randomUUID();
OrderCreatedV1 event = fixtureEvent(eventId);

kafkaTemplate.send(topic, event.orderId().toString(), event)
    .get(5, TimeUnit.SECONDS);  // Broker acknowledgement.

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row = projectionProbe.findByEventId(eventId)
            .orElseThrow();
        assertThat(row.status()).isEqualTo("APPLIED");
    });
~~~

`fixtureEvent` and `projectionProbe` are domain helpers to implement; producer syntax depends on your project's Spring Kafka version. Tests must isolate topics/groups/fixtures to avoid cross-test noise. If consumers retry, await the terminal outcome rather than declaring failure simply because no row appeared right after producer send.

### 10.2. Broker Image Compatibility

Depending on Testcontainers module/version, Kafka container classes support specific image families and advertised-listener strategies. Before switching image vendors, verify constructors, bootstrap servers, and wait strategies. Never hardcode `localhost:9092` in CI with mapped ports.

Assess **version skew** if production performs rolling broker upgrades; a single-broker Testcontainer rarely simulates multi-broker rolling upgrades, ACLs, or network partitions. Use multi-broker/staging environments when those belong to acceptance gates.

## 11. Upgrading Redis Images/Clients and Checking Cache Contracts

Redis image or client upgrades can impact RESP protocol handling, auth/ACL, serialization, key prefixes, TTL expiration, distributed locks, and Redis Streams consumer groups.

Tests should distinguish:

- Cache miss → DB query → cache hit returning accurate data.
- Backward readability of old cached serialization during client codec transitions where needed.
- TTL configured and expiring by **Redis server time** within reasonable bounds.
- Two workers never holding an exclusive distributed lock simultaneously.
- Redis Streams ack/pending/retry semantics unchanged unexpectedly.
- Cache invalidation after updates/rollbacks leaking no stale data.

Freezing Java's `Clock` does not freeze Redis TTL. Use bounded polling, never `Thread.sleep(TTL + margin)` as a correctness oracle. Never run `FLUSHALL` on a shared CI Redis instance; use strict key namespaces or dedicated containers.

## 12. Upgrading Testcontainers, Docker Runtime, and Image Dependencies

Testcontainers upgrades can alter Java APIs, module artifacts, wait strategies, container lifecycles, Docker detection, networking, or how frameworks bind connection details.

### 12.1. Lifecycle Comparison

| Lifecycle | Reuse | Risk When Framework Changes |
|---|---|---|
| Per-method `@Container` | Single method | Slow startup |
| Per-class `static @Container` | Single test class | Container stops after class while cached context stays alive |
| Spring context-managed bean | Spring context cache | Requires supported version and clear owner |
| Suite/JVM shared container | Many classes in one JVM | Mutable state and static cleanup |
| Reusable cross-session container | Developer sessions | Data residue; generally avoid for CI correctness |

For instance, a static `@Container` with the JUnit extension and `@DynamicPropertySource` may work within one class, yet if a cached `ApplicationContext` retains a `DataSource` pointing to a container stopped in `@AfterAll`, subsequent classes hit connection refused. When upgrading, check both **Spring context cache hits/misses** and container lifecycles—not just retry counts.

### 12.2. Docker CI Differs from Local Docker

- Container image architecture (`amd64`/`arm64`), daemon API, rootless/remote/DinD.
- CPU/memory/I/O, image pull/auth, network/DNS/port mapping.
- Container readiness vs application listener readiness.
- Testcontainers cleanup permissions and runtime policies.
- Gradle test forks and parallelism amplifying container startup bursts.

Image tags can shift underlying bytes; when reproducibility matters, record real digests (never fabricated) and CPU platforms. Pinning digests alone does not eliminate drift in DB volumes, schemas, or external services.

## 13. Upgrading JUnit, Assertion Libraries, and Mocking Libraries

JUnit/Mockito/AssertJ upgrades can alter test discovery, extension ordering, mock lifecycles, test output, parallel execution, or exception assertion semantics.

### 13.1. Test Discovery Gate

A pipeline exiting 0 without running `integrationTest` gives false confidence. Record discovered, executed, skipped, failed, and aborted counts; confirm integration tasks are never silently disabled when Docker is absent. When test filters, `@Tag`s, or source sets change, compare against baseline test counts.

### 13.2. New Mock APIs Do Not Guarantee Preserved Contracts

When changing mock-bean annotations or Mockito versions, confirm Spring bean overrides apply to the right context, reset lifecycles do not leak, and real controllers/consumers still execute across required boundaries. A mock accidentally placed at a boundary under test turns false green.

JUnit `@ResourceLock`/`@Isolated` coordinate within a single engine, **not across Gradle worker JVMs or CI shards**. If parallel tests fail after an upgrade, inspect fixtures, namespaces, schemas, topic groups, and container lifecycles before blaming the new library version.

## 14. Designing Risk-Based Verification Gates

You do not need to run every test on every version tweak, yet **before merging or releasing** you must have sufficient evidence across every affected boundary.

~~~mermaid
flowchart TD
    A[Baseline: commit + lock + images] --> B[Change fewest components possible]
    B --> C[Resolve + compile + test discovery]
    C --> D[Unit + framework startup smoke]
    D --> E[PostgreSQL migrations and integrity]
    E --> F[HTTP / service / transaction integration]
    F --> G[Broker / Redis / HTTP stub contracts]
    G --> H[Concurrency / retry / failure paths]
    H --> I[CI clean-run + compatibility matrix]
    I --> J{Evidence sufficient?}
    J -->|No| K[Isolate cause / fix / revert]
    K --> B
    J -->|Yes| L[Observed canary / rollout]
~~~

### 14.1. Gate 0 — Know Exactly What Changed

Before running tests, save before/after dependency graphs, Gradle wrapper/plugin/JDK versions, real Docker image references/digests, migration versions/checksums, active profiles, and changelog links. Until you know which artifact changed, do not blame the JDBC driver or Kafka.

### 14.2. Gate 1 — Build, Unit, Context Startup

Verify compile/ABI, imports, test discovery, auto-configuration, missing classes, and bean graphs. Passing here is **not** full upgrade verification.

### 14.3. Gate 2 — Database Migrations and Integrity

Run both fresh installs and upgrades from legacy datasets on target PostgreSQL; test invalid writes, transaction rollbacks, SQLStates, and data compatibility. Migrating only an empty DB does not prove production migration safety.

### 14.4. Gate 3 — Integration Boundaries

Run positive/negative HTTP contracts, JPA → PostgreSQL, service transactions, outbox publish, Kafka listener → DB projection, Redis cache/TTL, and external HTTP timeout/5xx classification. Every test must await its **exact terminal side effect**.

### 14.5. Gate 4 — Resilience, Performance, and Clean CI

Run concurrency/duplicate delivery, retry/DLT, connection recovery, and migration rehearsals where appropriate; verify on a clean CI runner with real Docker, images, schemas, and Testcontainers lifecycles. Proceed to rollout only once acceptance gates pass.

## 15. Keeping Integration Tests Actually Executed in Gradle

Example for projects sharing `src/test` and tagging integration tests with `@Tag("integration")`:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    description = 'Run tagged integration tests'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'integration'
    }
    shouldRunAfter tasks.test
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
~~~

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderDatabaseIT {
    @Test
    void validatesRealPostgresBoundary() {
        // Real test body using Spring Boot + Testcontainers.
    }
}
~~~

This is a **skeleton for test discovery and task wiring**, not a standalone runnable integration test. If your project uses a `src/integrationTest` source set, configure classpaths and tasks accordingly instead of copying verbatim.

Illustrative commands:

~~~bash
./gradlew --no-daemon clean test integrationTest
./gradlew integrationTest --tests 'com.example.order.OrderDatabaseIT'
~~~

For exit 0 to mean anything, verify counts of executed, skipped, aborted, and failed test classes/methods, and ensure Docker-dependent tests are never silently skipped. On Windows, invoke `gradlew.bat` as appropriate for your shell. These commands **were not executed in this lesson**.

### 15.1. Do Not Replace Tests with Mocks Just Because Running Them Is Hard

Replacing a Kafka/Testcontainers integration test with a mock producer because CI lacks Docker strips away verification of serializers, listeners/acks, retries/DLT, and broker protocols. You can keep fast mock unit suites separately, while messaging release gates still require a real broker in a provisioned environment.

### 15.2. Tiered Execution

- PR: compile/unit, context startup, critical DB/Kafka integration.
- Merge/release: full integration, upgrade migrations, negative scenarios.
- Nightly: concurrency stress, broad compatibility matrix, chaos/failover where needed.
- Staging/canary: mixed-version rollouts and telemetry beyond single-container scope.

## 16. Before/After Version Matrix and Boundary Coverage

| Configuration | Framework/App | PostgreSQL | Kafka | Expected Conclusion |
|---|---|---|---|---|
| Baseline | Current | Current | Current | Comparison reference |
| Framework candidate | Target | Current | Current | Isolates app/runtime |
| DB candidate | Verified target | Target | Current | Data/DDL/transactions |
| Broker candidate | Verified target | Target | Target | Messaging semantics |
| Mixed-version (if rollout needs) | Old + new app | Expanded schema | Supported cluster | Rolling compatibility |
| Approved final | Approved | Approved | Approved | Release evidence |

Do not construct a huge Cartesian product without purpose; select combinations matching your release plan, security/support obligations, and real upgrade path. When rolling broker cluster upgrades are required, a single Kafka Testcontainer cannot simulate all cluster-level behaviors.

### 16.1. Contract Matrix to Preserve

| Boundary | Happy Path | Failure Path | Data/Oracle |
|---|---|---|---|
| HTTP API | Correct 2xx JSON body | Validation/409/5xx mapping | Committed order/outbox |
| JPA → DB | Save/query | Unique/FK/check | SQLSTATE, no partial rows |
| Transaction | Commit | Rollback/optimistic conflict | Query state after transaction |
| Outbox → Kafka | Publish ack | Retry publish fail | Stable event ID |
| Kafka consumer → DB | APPLIED | Retry/DLT/duplicate | Projection count by event ID |
| Redis | Cache hit/miss | TTL/connection error | Key/value/expiry |
| External HTTP | Provider 2xx | Timeout/503/contract reject | Request count, no invalid DB rows |
| Migration | Fresh install | Legacy schema upgrade | Constraints and data integrity |

### 16.2. State Expected Behavior Before Running

For example, duplicate consumer handling: when the same `eventId` is delivered twice, the dedup marker has one row and the business projection records one final effect. A test waiting only on the producer future **does not** verify this invariant. Document acceptance criteria before running tests to avoid adjusting assertions to match broken outputs of a new version.

## 17. Diagnostics: Real Incompatibility vs Infrastructure Flake

| Symptom | Hypothesis | Evidence |
|---|---|---|
| `NoSuchMethodError` | Dependency/ABI conflict | Resolved classpath and stack classes |
| Context init fails | Auto-config/bean override changed | Root exception + active profiles |
| Connection refused | Container stopped, wrong port/datasource | Testcontainers lifecycle, mapped port |
| Migration fails | DDL/data/engine incompatibility | Migration name, SQLSTATE, legacy fixture |
| Unexpected SQLSTATE | Constraint/ORM/JDBC behavior changed | SQL, transaction/flush boundary |
| Wrong JSON field/type | Serializer/format changed | Before/after wire payload |
| Consumer does not poll | Group/assignment/serializer | Broker ack, consumer readiness, group state |
| Duplicate effect | Offset/redelivery/idempotency | Event ID + DB dedup marker |
| Empty DLT | Retry/error handler config changed | Attempts, exception/DLT topic |
| Redis TTL flaky | Server time or CI load | TTL probe and observed elapsed time |
| CI-only timeout | CPU/I/O/Docker pull/network | Runner metrics and container logs |
| Full suite fails, solo PASSES | Shared fixture/cache/context leak | Owner IDs, cleanup, and shards |
| TLS/Auth fails | Protocol/ACL/cert compatibility | Handshake type and redacted config |

### 17.1. Investigating "First Divergence"

1. Compare baseline outcome vs candidate outcome for the exact same scenario.
2. Capture the **first-failure artifact** (never just a green rerun).
3. Locate the first diverging milestone: app startup, HTTP wire payload, SQL, broker ack, consumer commit, or Redis key.
4. Record exact version/image/config at that boundary.
5. When suspecting a single upgraded layer, run A/B checks toggling that layer between old and new in equivalent environments where safe.
6. Add a targeted regression test rather than merely raising timeouts.
7. Maintain clear rollback/roll-forward plans once production holds new data.

Never confuse an arbitrary exception with an expected DB constraint: SQLSTATE `23505` differs from `23503`. HTTP 503 can be a controller-mapped timeout rather than a remote provider 503. A `@DataJpaTest` that rolls back after the method does not prove the app service committed.

## 18. Failure Evidence Bundles and Reproducibility

A verified upgrade must leave enough trail for others to verify without relying on "it passed on my machine."

### 18.1. Minimum Artifact Manifest

~~~json
{
  "schemaVersion": "integration-upgrade-evidence/v1",
  "changeId": "upgrade-example",
  "commit": "<actual-git-sha>",
  "testId": "OrderConsumerIT.appliesOrderCreated",
  "runId": "<ci-run-id>",
  "attempt": 1,
  "observedAtUtc": "<runtime-utc-instant>",
  "expected": "APPLIED + one projection row",
  "actual": "RETRYING + zero rows",
  "versions": {
    "jdk": "<runtime-version>",
    "springBoot": "<resolved-version>",
    "testcontainers": "<resolved-version>",
    "postgres": "<postgres-server-version>",
    "kafkaImage": "<actual-image-or-digest>"
  },
  "correlation": {
    "requestKey": "<synthetic-request-key>",
    "eventId": "<synthetic-event-id>"
  },
  "observations": {
    "producerAck": "yes",
    "consumerTerminal": "no",
    "dbTransaction": "unknown",
    "lastExceptionType": "<exception-type>",
    "migrationVersion": "<actual-migration-version>"
  }
}
~~~

Values in `<...>` are illustrative placeholders; runtime capture must populate real facts or `unknown/unavailable`. Never log `COMMITTED` unless transaction commit was actually observed.

### 18.2. What Should an Evidence Bundle Contain?

- Manifest: before/after dependency graph, Git SHA, JDK/framework versions.
- Image metadata: registry, tag, real immutable digest, architecture, server version.
- JUnit XML / executed, skipped, failed counts; first failing exception/root type.
- Correlation: synthetic request key, event ID, Kafka topic/partition/offset, SQLSTATE.
- Migration history/checksums and results on legacy datasets.
- Redacted container readiness logs on startup failures.
- Replay command, seed/fixed Clock if randomness/time boundaries apply.
- Gate approvals, residual risks, and recovery/rollback decisions.

### 18.3. Distinguishing Timestamp Types

`observedAtUtc` is when the harness recorded the failure; `businessClockInstant` is the injected business Clock instant; `event.occurredAt` belongs to the event payload; `processedAt` is the consumer processing/commit marker; `elapsed` is measured by a monotonic timer. They are not interchangeable. For transaction/lag errors, record the full timeline alongside offsets and transaction outcomes.

### 18.4. Protecting Sensitive Data

Never dump full `env`, `System.getProperties()`, raw `application.yml`, Authorization headers, JDBC passwords, customer PII, or payment data. Use allowlists, synthetic fixtures, and retention/access policies. When data is missing, state "not observed" honestly rather than fabricating logs.

## 19. Performance, Flaky Rates, and Resource Contention

Upgrades can preserve correctness while introducing regressions in connection pools, wait strategies, serialization, migrations, or Docker image sizes.

| Metric | Compare Against Baseline | Pitfall to Avoid |
|---|---|---|
| Spring context startup | Same profile/runner class | Cache misses skewing measurements |
| Container startup | Same architecture/network | Comparing warm local vs cold CI |
| Migration duration | Same legacy dataset | Measuring only fresh empty DBs |
| API latency | Same request/fixture/timeout | Comparing two hosts with different CPUs |
| Kafka processing | Producer ack → terminal DB effect | Measuring only send future |
| JDBC pool wait | Pending/active connections | Raising pool size without checking DB capacity |
| CI suite duration | Same tasks/forks/shards | Deleting tests to "speed up" |
| Flake rate | First-attempt failures across runs | Green reruns masking prior failures |

### 19.1. Optimizing Without Losing Verification Value

- Reuse Spring contexts with matching configuration; namespace mutable singleton state.
- Share containers when fixtures, keys, consumer groups, topics, and data are isolated.
- Use Awaitility on terminal conditions rather than fixed `Thread.sleep`.
- Tune JUnit parallelism/Gradle forks to fit DB pools, CPU, memory, and broker capacity.
- Preserve discriminating negative, rollback, and serialization tests.
- Split PR/full/nightly suites without silently skipping critical release boundaries.

### 19.2. Passing Rerun Does Not Erase the First Failure

If a test fails in the full suite and PASSES standalone, check shared fixtures, context lifecycles, Kafka groups, Redis keyspaces, and CI contention. Identical seeds do not control thread scheduling, lock ordering, or rebalances. Save first-attempt artifacts and use controlled interleaving or fault injection when needed.

## 20. Security, SBOM, and Provenance

Upgrades often aim to patch advisories/CVEs or meet support policies. However, **a newer version does not automatically prove security**.

### 20.1. Security Questions to Answer

1. Is the affected artifact actually resolved and loaded on runtime/test classpaths?
2. Which modules, versions, configs, and code paths does the advisory affect?
3. Does the target version contain the fix per upstream/vendor announcements?
4. Did the version bump pull in risky transitive dependencies or drop legacy protocols?
5. Do Docker images come from approved registries with verified digests/provenance?
6. Do SBOM/dependency locks match actually deployed artifacts?
7. Do TLS, auth, ACL, serialization, or timeout tests need expanding?

### 20.2. Scans Do Not Replace Integration Tests

SBOMs and vulnerability scanners inventory dependencies and flag known CVEs. They **do not prove** API, DB, Kafka, or Redis contracts still hold. Conversely, passing integration tests does not prove an image is CVE-free. Both security evidence and behavioral evidence are required.

### 20.3. Temporary Overrides Must Have an Exit Plan

When emergency-patching a transitive dependency via an override, document the module/affected version, why the BOM has not resolved it yet, compatibility decisions, targeted integration tests, and conditions to drop the override once the upstream BOM updates. Never let an undocumented `force` become permanent.

## 21. Rollout, Rollback, and Roll-Forward by Resource

**A single change can span application binaries, database schemas/data, broker/event contracts, and runtime images.** No single rollback command safely reverts everything.

### 21.1. Application Rollback

Redeploying the previous artifact works when schemas, event formats, and external services remain compatible. If the new app dropped a column or emitted V2 events unreadable by old consumers, a simple binary rollback fails.

### 21.2. Database Rollback

- Adding nullable columns / expanding schema: can preserve backward compatibility when designed properly.
- Dropping/renaming columns: can break old app versions.
- Data-transforming backfills: require snapshots/backups/restores or forward fixes.
- PostgreSQL major upgrades: newer data directory/storage formats cannot generally be read by older major engines.
- Index/collation/constraint changes: can alter business semantics.

Rehearse recovery or follow **expand → backfill → switch → contract** before production rollout. Not every migration needs a down-script; every migration needs a **viable recovery plan**.

### 21.3. Broker/Event Schema Rollback

Published V2 events do not disappear when an app rolls back. Old and new producers/consumers need clear overlap compatibility policies. Verify serialization/schema versions, idempotency, and topic/group semantics; for rolling broker upgrades, validate protocol/version skew on a representative topology.

### 21.4. Image Rollback

Digest pinning restores old image bytes, **not** schema/data, volumes, offsets, cache state, or external side effects. Rollback plans must address persistent state, not just image tags.

### 21.5. Canaries and Stop Conditions

Monitor HTTP error rates/latencies, DB constraint failures and pool waits, Kafka consumer lag/DLT, Redis cache errors, and transaction rollback rates. Base thresholds on real baselines/SLOs with owners authorized to halt or roll back; never invent unapproved threshold numbers.

## 22. Case Study: PostgreSQL Image Upgrade in Order API + Kafka Outbox

### 22.1. Initial System

Order API writes `orders` and `event_outbox` inside one PostgreSQL transaction. A Kafka publisher reads the outbox; a consumer writes `payment_projection`. Invariants:

- `UNIQUE(customer_id, external_ref)` prevents duplicate orders.
- `CHECK(total_minor_units >= 0)` prevents negative amounts.
- FKs prevent orphan orders.
- Order and outbox commit atomically.
- Consumer `eventId` is idempotent across duplicate deliveries.

### 22.2. Change and Scope

The team upgrades the PostgreSQL image and JDBC driver together while holding Spring Boot and the Kafka client at baseline to isolate variables. If a compatibility dependency forces upgrading another layer simultaneously, document it in the change plan and run the supporting matrix.

### 22.3. Evidence-Backed Execution Steps

1. Capture baseline Git SHA, JDK, resolved JDBC version, PG image/digest, migration history, and test counts.
2. Start the target PostgreSQL Testcontainer and run fresh migrations.
3. Build an old-version schema with synthetic legacy data and run upgrade migrations.
4. Positive test: create order via API, query committed order/outbox by `requestKey`.
5. Negative test: duplicate ref → API conflict; DB holds one order/outbox.
6. JDBC check for invalid total/FK → exact SQLSTATE, zero partial rows after rollback.
7. Two separate transactions insert the same key → one commits, one conflicts, one final row.
8. Publish event through real Kafka; wait for consumer projection by `eventId`.
9. Compare performance/pool metrics and run on a clean CI runner.
10. Store evidence, rollback/forward-fix plans, and canary criteria.

### 22.4. When Can You Not Yet Say PASS?

If only `select 1` or context startup PASSED, the DB might still lack unique indexes, alter timestamp mapping, fail migrations on legacy data, or let consumers create duplicate effects. Never mark an upgrade "verified" without core business oracles.

## 23. Practice Exercises and Solutions

### Exercise A — Building an Inventory

An app uses Spring Boot, PostgreSQL, Kafka, Redis, and JUnit. Classify build-time, test-runtime, and production-runtime versions, and state where to obtain resolved versions and real server versions.

**Solution:** Dependency graphs/JDK/Gradle, images/digests + live server metadata, deployment manifests, and migration versions. Never copy solely from build files.

### Exercise B — Choosing Gates for a JDBC Upgrade

A PR upgrades only the PostgreSQL JDBC driver. Choose at least six checks beyond context startup.

**Hint:** TLS/auth, UUID/JSON/timestamp/decimal mapping, commit/rollback, constraints/SQLSTATE, isolation/locking, prepared statements, pool timeouts.

### Exercise C — Local PASS, CI Docker Failure

After an image upgrade, local passes while CI times out on container readiness. List five root-cause categories and their evidence.

**Hint:** image architecture, Docker engine API, networking/mapped ports, image pull/auth, CPU/memory/wait strategies. Inspect container logs, health checks, and CI architecture rather than adding long sleeps.

### Exercise D — Producer Ack Yet No Projection

Producer future succeeds while the consumer commits no rows. The existing test asserts only `send().get()`.

**Solution:** Producer ack does not prove consumer completion; run a real consumer, use Awaitility for terminal DB state by `eventId`, and inspect retry/DLT/offsets where relevant.

### Exercise E — Migration Tested Only on Empty DB

Staging fails when adding `NOT NULL` to a legacy column containing nulls.

**Solution:** Test upgrade migrations from the old schema with legacy fixtures; add backfill/expand-contract steps and verify post-migration constraints and app compatibility.

### Exercise F — Bean Overrides After Framework Upgrade

Unit tests PASS, yet a service was mocked inside an HTTP test meant to verify the real service.

**Solution:** Inspect Spring bean graphs/overrides and context caches; separate unit mock tests from real integration paths; never infer real behavior from mocks.

### Exercise G — Docker Tag Drift

Two jobs use the same image tag yet run different image bytes.

**Solution:** Record real digests, platforms, and server versions from runtime; pin digests when reproducibility matters and maintain a digest-refresh process. Matching digests still do not guarantee identical data or migration state.

### Exercise H — Rollback After V2 Events

The new app emits V2 events; rolling back deploys an old app that parses only V1.

**Solution:** Versioned event contracts, backward/forward compatibility, and staged producer/consumer rollouts; already-published events do not un-publish themselves.

### Exercise I — Transitive Dependency Advisory

A scanner flags a vulnerable HTTP client module; bumping the BOM patches it, yet Testcontainers fails in CI.

**Solution:** Compare dependency graphs, release notes, Docker/Testcontainers compatibility, and targeted HTTP tests; avoid blind `force` overrides without identifying the root cause.

### Exercise J — Are Zero Tests Green?

Before upgrading, the Gradle task ran 180 integration tests; afterwards it exits 0 with executed = 0.

**Solution:** The gate must FAIL/mark incomplete. Inspect JUnit engine, `useJUnitPlatform`, tags, source sets, and discovery filters. Never count zero executed tests as verification.

### Exercise K — Unique Error Deferred to Commit

After upgrading Hibernate, `repository.save` does not throw, yet transaction commit raises `23505`.

**Solution:** `save` does not guarantee flush; test immediate constraints via `saveAndFlush`/JDBC, and deferred/commit errors via real transactions; read SQLState from the cause chain.

### Exercise L — Canaries and Stop Conditions

Pick four metrics reflecting compatibility and describe how to set stop conditions.

**Hint:** HTTP error/latency, DB constraint failures, Kafka lag/DLT, Redis errors, transaction rollbacks. Derive thresholds from real baselines/SLOs rather than guessing.

## 24. Checklist Before Accepting an Upgrade

### 24.1. Inventory, Risk, and Version Compatibility

- [ ] Source Git SHA, change scope, and before/after dependency graphs recorded.
- [ ] JDK, Gradle, Spring Boot, JPA, JDBC, Testcontainers, and JUnit versions documented.
- [ ] Docker images, registries, digests/platforms (when needed), and real server versions verified.
- [ ] Release notes, upgrade guides, and support matrices reviewed; unknowns marked explicitly.
- [ ] BOM/lockfile/version catalog consistent; any overrides include justification and expiry plans.
- [ ] Security advisory/SBOM/provenance evidence complete when patching CVEs.

### 24.2. Behavioral Test Gates

- [ ] Compile, unit tests, and Spring context startup pass.
- [ ] Discovered, executed, and skipped test counts verified; Docker tests not silently skipped.
- [ ] PostgreSQL Testcontainers runs target engine with real migrations.
- [ ] Fresh install and legacy upgrade paths verified where applicable.
- [ ] NOT NULL/UNIQUE/FK/CHECK, transaction commit/rollback, and optimistic conflicts pass.
- [ ] JPA save/flush/commit tests check real boundaries without reading uncommitted data falsely.
- [ ] Positive/negative HTTP contracts preserve stable statuses, payloads, headers, and error codes.
- [ ] Kafka producer/consumer/idempotency/retry/DLT and offset policies verified where affected.
- [ ] Redis cache/TTL/lock/serialization verified where affected.
- [ ] HTTP client timeouts, TLS/auth, and provider error classification verified where affected.
- [ ] Clean CI runner with matching Docker images/platforms passes, not just local machines.
- [ ] Parallel execution, fixtures, and container lifecycles introduce no false positives.
- [ ] Performance and flake rates compared against appropriate baselines.

### 24.3. Evidence and Release Safety

- [ ] Evidence bundle includes Git SHA, versions/digests, CI run/attempt ID, and test outcomes.
- [ ] Correlation/eventId, SQLState, exception types, and observed states saved on failure.
- [ ] Commits or consumer completions never fabricated without observation.
- [ ] First failures preserved even when reruns PASS.
- [ ] Logs redacted; zero leaked tokens, passwords, or PII.
- [ ] Rollout/canary plans and SLO-aligned stop conditions reviewed.
- [ ] Binary rollback verified against new schemas and event formats.
- [ ] Viable database storage/migration recovery plan prepared.
- [ ] Rolling broker/client schema compatibility tested or staged when needed.
- [ ] Never label an upgrade "verified" while any critical gate remains unrun.

## 25. Summary

**Verified upgrades of infrastructure dependencies, images, and frameworks are about managing contracts, data, and evidence**—not merely bumping version numbers and watching a build turn green. BOMs, dependency graphs, and release notes map the blast radius; Spring TestContext, JUnit, and Testcontainers exercise real interactions; JDBC/JPA, Kafka, Redis, HTTP clients, and migration tests verify business invariants.

A reliable process follows: **reproducible baseline → targeted layer upgrades → compile/unit/test discovery → schema/data migrations → API/DB/messaging/cache oracles → clean CI and concurrency checks → preserved evidence → canary/rollout with rollback or forward-fix plans**. Never equate producer acknowledgement with consumer completion, `save` with DB commit, ORM annotations with database constraints, or container readiness with correct application behavior.

A change is verified only up to **the contracts actually tested**, with coverage gaps stated openly. Knowing exactly what changed, what was tested, what held true, what remains unknown, and how to recover when production diverges from tests is the foundation of maintaining stable integration tests in CI.
