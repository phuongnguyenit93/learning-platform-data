# Versioning Databases, Brokers, Caches, and Auxiliary Services

## 1. Why Is Environment Versioning Part of Integration Testing?

In the **Environment and Dependencies** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we learn how to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Tools like **JUnit, Spring TestContext, Testcontainers**, fixtures, transactions, and data isolation mechanisms help build reproducible environments in CI. However, a green test suite is only trustworthy when you know **which dependency versions it ran against**.

Consider a Spring Boot ordering application:

- PostgreSQL stores orders and an outbox table.
- Kafka carries `OrderCreated` events.
- Redis stores cached data with TTLs.
- An HTTP client calls a payment service.

On a developer's machine, tests might run with PostgreSQL 16, Redis 7, an older Kafka image, and a payment stub. In CI, if an image tag or package is upgraded automatically, the same commit can execute against a different set of behaviors. A red test then makes it hard to distinguish an **application code regression** from a **dependency change**; a green test can likewise mask divergence from production.

The goal of version management is not to make every environment completely identical. The goal is to:

1. **Clearly know and reproduce** the exact set of versions used to produce test results.
2. **Maintain critical compatibility** between the test environment and the deployment target.
3. **Detect intentional changes** via upgrade testing, rather than letting images or dependencies drift uncontrolled.
4. **Isolate the root cause** when CI fails: was it an application, schema, protocol, configuration, or runtime change?

> **Principle:** An integration test result must be tied to the application code version, real service versions, schemas/contracts, configuration, and data used. Version locking creates reproducibility; compatibility testing creates confidence.

## 2. Distinguishing the Coexisting Version Types

Saying "use PostgreSQL 16" only answers part of the question. At minimum, distinguish:

| Version Type | Example | What Failures Can Mismatches Cause? |
| --- | --- | --- |
| **Runtime/service image** | PostgreSQL 16.x, Kafka broker, Redis 7.x | Syntax, transaction handling, protocol, server features, and default settings change. |
| **Client/driver/library** | PostgreSQL JDBC driver, Kafka client, Redis client/Lettuce | Driver lacks server feature support, serialization/protocol, connection, or TLS differences. |
| **Framework/test tooling** | Spring Boot, Spring Data JPA, Testcontainers, JUnit | Auto-configuration, annotation APIs, container startup, and connection injection mechanisms change. |
| **Schema/migration** | Flyway/Liquibase migration `V12`, DB extensions | Missing tables/columns/constraints, failing queries, or incompatible data. |
| **Wire contract** | OpenAPI `v2`, JSON event schema `v3` | Producer and consumer do not understand new/old fields; requests are rejected. |
| **Configuration/topology** | Single-broker vs. cluster Kafka, standalone vs. cluster Redis, DB isolation level | Differences in retry, failover, partitioning, eviction, or transaction semantics. |
| **Data and fixtures** | Dataset schema version, test seeds, clock/timezone | False passes or non-reproducible errors when data/locale differs. |

Distinguish **compatibility** (whether components work together) from **reproducibility** (whether tests can be rerun under identical conditions). Pinning PostgreSQL to the same patch version does not automatically guarantee JDBC driver, migrations, and SQL are compatible. Conversely, a newer version may still be protocol-compatible yet make tests hard to reproduce if it changes silently between runs.

### 2.1. Three Questions Before Selecting Versions

1. **What does production run today and what will it upgrade to?** The baseline should track the versions and features genuinely requiring compatibility, alongside a plan to test target versions.
2. **Where does the risk lie?** If SQL uses JSONB or PostgreSQL-specific indexes, do not swap PostgreSQL for H2 just for speed. If the producer uses a new Kafka feature, pick a broker supporting that feature.
3. **Who controls the version?** We can lock DB/broker containers in tests; for a payment SaaS, we may only control the API version and stub data, not when the provider deploys server updates.

## 3. Maintaining a Verifiable Version Catalog

A team can place the table below directly in architecture/test plan documentation or a repository-managed configuration manifest. The table is **illustrative**, not an assertion that these are the latest versions or fit every project:

| Dependency | Test Baseline (Example) | Additional Items to Record | Focus Test Types |
| --- | --- | --- | --- |
| PostgreSQL | `postgres:16.4` | JDBC driver, migration level, extensions, timezone, isolation | Queries, mapping, constraints, transactions, migrations. |
| Kafka | `confluentinc/cp-kafka:7.6.1` | Kafka client, protocol, serialization/schema, partition count | Publish/consume, keys/headers, retry, redelivery. |
| Redis | `redis:7.2.5` | Redis client, ACL, TTL/eviction, standalone/cluster | Cache round-trip, expiration, invalidation. |
| Auxiliary HTTP service | WireMock pinned via project dependencies | API contract version, fixture/stub revision, auth/TLS mode | Request/response mapping, `429`/`500` errors, timeouts. |
| Database schema | Current commit's migrations | Applied migration state and checksums | Empty DB initialization, migrate, and CRUD. |

Tags are **sample releases to illustrate pinning**; before using them in a real project, verify the tag exists, the image matches your CPU architecture, support scope, and compatibility with managed dependencies. Do not copy a patch version merely because it appears in study material.

Store the version catalog in a **single source of truth** managed by the repository: for instance, clearly named image configuration variables, Java dependency management/BOM, and a mapping document between test baselines and production. Avoid defining the same version in multiple places and missing one during upgrades.

### 3.1. Tags, Digests, and Silent Changes

Example:

```text
postgres:latest                     # Drifts over time; avoid for CI baselines.
postgres:16                         # Locks major; minor/patch can shift.
postgres:16.4                       # Clearer release, but tags can still be repushed.
postgres:16.4@sha256:<real-digest>  # Locks exact image content once digest is verified.
```

`<real-digest>` is an **illustrative placeholder**, not a runnable value. The SHA-256 digest must be obtained from the registry/manifest of the chosen image. Even a "pinned" tag can be rebuilt by a publisher; a digest provides stronger immutability. If pinning digests for CI, maintain an active update schedule to receive security patches and test their impact.

Distinguish pinning an image from pinning **data**: the same image with a leftover database volume from a previous run can contain different schemas and records. For reproducible integration tests, initial state must be controlled via migrations/fixtures/resets, not image tags alone.

### 3.2. Do Not Confuse Image Version with Protocol Version

`confluentinc/cp-kafka:7.6.1` is a **Confluent Platform container distribution** version in the example, which does not mean the Apache Kafka broker itself carries version `7.6.1`. Broker, client protocol, schema registry, and related services must be tracked under their respective versions. Similarly, a Redis image name does not by itself describe the Lettuce/Jedis version loaded in the JVM.

## 4. Database: Aligning Engine, Driver, and Migrations

### 4.1. Differences That Often Make Tests Pass While Production Fails

- **Wrong database engine:** H2 may accept SQL syntax or transaction semantics differently from PostgreSQL. Read/write tests on H2 do not prove PostgreSQL queries work.
- **Major/minor drift:** SQL statements, extensions, collation, query planner behavior, or configuration defaults can differ across versions.
- **Schema mismatch:** tests let Hibernate auto-generate tables (`ddl-auto=create`), while production runs real migrations; missing indexes, constraints, or columns go undetected.
- **Driver/JPA differences:** Hibernate dialects, timestamp/timezone mapping, enums, arrays, and JSON types may behave differently.
- **Config differences:** timezone, encoding, isolation level, connection pool, and DB user permissions affect correctness and failures.
- **Leftover state:** migrations already applied in an old volume fail when applied to a fresh CI database.

For persistence integration tests, use the **same DB engine family** and schemas built by migrations just like the deployment environment. When migrations are part of requirements, test both from an empty database and the upgrade path from existing schemas rather than testing only pre-created data.

### 4.2. Verifying Migrations Along Two Paths

| Check | Given | When | Then |
| --- | --- | --- | --- |
| **Fresh installation** | Empty fresh database | Run full Flyway/Liquibase migrations | Schema creates cleanly, constraints/indexes exist, repository queries run. |
| **Upgrade migration** | Snapshot/schema from a supported app version | Apply new migrations | Existing data is preserved, new queries work, migrations do not break contracts. |
| **Backward-compatibility window** | Old/new app versions run concurrently during rolling deployment (if applicable) | Evolve schema via expand/contract strategy | Both versions read/write during the transition window as designed. |

Testing fresh schema creation alone does not replace upgrade tests with real data. For example, adding a `NOT NULL` column without a default can pass on an empty table but fail when a production table contains existing rows.

### 4.3. Transactions: Testing the Right Boundary

Spring `@Transactional` on a test method typically rolls back test data afterward, yet does not by itself prove the service committed during a real HTTP request. With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the HTTP request runs in a separate server thread; the test's transaction does not wrap server-side writes. If the goal is to verify commit/rollback, issue the request and read the DB **after** the business transaction finishes, or manage transactions explicitly in the test.

Unique fixture identifiers prevent queries from matching leftover data and reduce contention during parallel runs.

## 5. Broker: Server Version Is Not Enough—Consider Client and Event Contracts

With Kafka or RabbitMQ, compatibility means more than "the client can connect":

| Layer | Questions to Verify |
| --- | --- |
| **Broker runtime** | Which features are enabled/disabled in the broker image and config, how many nodes in the topology, what quorum/replication mechanism? |
| **Client compatibility** | Do producer/consumer client versions support the broker and required protocols? |
| **Topic/queue metadata** | Are partitions, replication, retention, dead-letter policies, and routing keys accurate? |
| **Message contract** | Are keys, headers, JSON/Avro/Protobuf schema versions, and optional/default fields compatible? |
| **Delivery semantics** | Do offset ack/commit, redelivery, retry, idempotency, and dead-letter behavior work in tested cases? |
| **Security/network** | Are SASL/SSL, ACLs, bootstrap servers, and advertised listeners compatible with the environment? |

A successful `KafkaTemplate.send(...).get()` only proves the message was sent under the producer's ack settings; it does not prove the consumer processed it properly or committed business side effects. To verify the consumer, observe the outcome the consumer produces after the message is sent.

### 5.1. Why Single-Node Broker Tests Are Useful Yet Limited

Testcontainers usually provides a simple broker to test protocols, serializers, listeners, and message processing. However, a single-node broker does not reproduce failover, quorum loss, leader election, or behavior under multiple partitions and concurrent consumers. Those risks require separate tests with appropriate topologies or testing in staging.

With **RabbitMQ**, also record plugin versions, exchanges, bindings, queue arguments, and dead-letter/quorum policies; with **Kafka**, record event schemas, topic configuration, broker/client versions, and offset commit strategies. Do not treat the two systems as equivalent merely because both are called "message brokers."

### 5.2. Compatibility Testing During Broker Upgrades

A minimal plan:

1. Run the producer/consumer suite against the **baseline broker**.
2. Rerun against the **target broker version**, keeping the application commit and event fixtures unchanged.
3. Verify old messages can still be read by new consumers; if rolling deployments are supported, test mixed producer/consumer versions.
4. For major changes in protocol, schema, auth, or topology, add retry/redelivery and network failure scenarios.

If the upgrade breaks a test, the signal is meaningful because **only one version axis changed**. Do not simultaneously change broker, Redis, PostgreSQL, and Spring Boot in a single compatibility experiment and expect to pinpoint the cause.

## 6. Cache: Redis Version, TTL, and Topology Can Change Outcomes

Caches are often treated as "minor" dependencies and replaced by in-memory maps across all tests. Doing so misses Redis-specific defects:

- Wrong serializer causing read data to differ in type/encoding from written data.
- Key prefixes or namespaces causing two tests/services to collide on the same key.
- TTLs calculated in wrong units, expiring earlier or later than required.
- Eviction policies, memory limits, transactions, or Lua scripts behaving differently.
- ACL/auth, TLS, Sentinel/Cluster, or connection pooling breaking only at runtime.
- Version skew between Redis server and client (Lettuce/Jedis) causing unsupported commands.

**Choose boundaries by requirement:** if a test only verifies business logic on cache hit/miss, a fake cache may suffice. If the requirement is "the object is serialized, stored with a TTL, and retrieved using real Redis," use a Redis container and assert both value and TTL. Testing against standalone Redis does not prove failover behavior under Redis Cluster or Sentinel.

### 6.1. Do Not Test TTLs with Arbitrary Hard Sleeps

```text
Goal: key is created with a 60-second TTL.
Strong test: write key → read TTL from Redis → assert TTL is within a reasonable range
             (non-negative, not exceeding configured cap, with tolerance).
Flaky test:  Thread.sleep(60000) → assert key no longer exists.
```

Clocks and schedulers depend on the environment. If you need to verify **post-expiration behavior**, isolate a separate test with a very short TTL and poll conditionally with a bounded timeout and reasonable tolerance. Do not assert exact millisecond precision in CI.

## 7. Auxiliary HTTP Services: Lock Down Contracts and Simulation, Not Just URLs

For payment, email, search, or identity provider services, there are typically three levels:

| Level | What Versions Can Be Controlled? | Evidence Obtained |
| --- | --- | --- |
| **HTTP stub** (e.g., WireMock) | WireMock version, mappings, response fixtures, simulated contract version | Application builds requests and handles constructed responses as asserted. |
| **Provider sandbox/test account** | API version, client library, credentials, sandbox settings permitted by provider | Actual compatibility with the provider's test environment at execution time. |
| **Production dependency** | Usually only published configuration/client/API version, not server deployments | Requires real observability, contract monitoring, canaries, and operations during integration changes. |

For example, to test a payment client:

```text
Given: provider stub receives POST /v2/payments and returns HTTP 429 + Retry-After.
When:  payment client calls the API.
Then:  request has Authorization/Idempotency-Key matching contract;
       retry/backoff or exception mapping matches requirements.
```

This test proves how the **application reacts to the simulation**, not that the real provider currently accepts the request. Therefore, document the OpenAPI/schema version, fixtures, and auth/header rules used in the stub; periodically validate against the sandbox when contracts or clients change.

### 7.1. How to Handle Unpinnable Real Providers

- **Pin what you own:** API version headers, client SDK version, schemas, and test fixtures.
- **Track provider changes:** deprecations, version negotiation, retry/rate-limit policies, and breaking-change notices.
- **Separate external-network tests from critical CI baselines:** sandboxes can time out or rate-limit, destabilizing the suite even when code is fine. Run them on a schedule or separate pipeline with clear failure criteria and access controls.
- **Keep error scenarios in stubs:** simulate timeouts, `401`/`403`, `429`, `500`, malformed JSON, and empty bodies; this enables deterministic tests without depending on the provider at that moment.

## 8. Using Testcontainers to Supply Exact Dependency Versions to Spring TestContext

Testcontainers launches real containers, yet **does not pick suitable versions for your project automatically**. The team must specify images, control configuration, and verify Spring points to the newly created containers.

Connection flow diagram:

```mermaid
flowchart TD
    T["JUnit 5 + @Testcontainers"] --> P["Chosen PostgreSQL image"]
    T --> R["Chosen Redis image"]
    T --> K["Chosen Kafka image when needed"]
    P --> DP["@DynamicPropertySource"]
    R --> DP
    K --> DP
    DP --> SC["Spring TestContext / Application"]
    SC --> Q["Integration test assertions"]
```

### 8.1. Example: Configuring PostgreSQL and Redis via Containers

The example below uses Spring Boot test, JUnit Jupiter, and Testcontainers. Tags are **intentionally illustrative values** that must be verified and centrally managed by the project before use. The app assumes Spring JDBC and Redis auto-configuration; the two tests only verify dependency connectivity/round-trip, not a business use case:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Testcontainers
class DependencySmokeIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>(
                    DockerImageName.parse("postgres:16.4")
            );

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.2.5")
            ).withExposedPorts(6379);

    @DynamicPropertySource
    static void configureDependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redisTemplate;

    @Test
    void postgresConnectionExecutesRealSql() {
        Integer result = jdbc.queryForObject(
                "select 1", Integer.class
        );
        assertThat(result).isEqualTo(1);
    }

    @Test
    void redisConnectionWritesAndReadsKey() {
        String key = "it:dependency:" + UUID.randomUUID();
        try {
            redisTemplate.opsForValue().set(
                    key, "ok", Duration.ofSeconds(30)
            );
            assertThat(redisTemplate.opsForValue().get(key))
                    .isEqualTo("ok");
        } finally {
            redisTemplate.delete(key);
        }
    }
}
```

Containers annotated with `@Container` have lifecycles managed by the JUnit extension; `@DynamicPropertySource` injects dynamic addresses/ports into Spring TestContext. Using `getMappedPort(6379)` avoids depending on a fixed port on the host or CI machine. When running containers on a remote Docker host or special network environments, use the exact host/port supplied by Testcontainers.

The snippet requires appropriate test dependencies: `spring-boot-starter-test`, `spring-boot-starter-data-jpa` or JDBC starter if using `JdbcTemplate`, `spring-boot-starter-data-redis`, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL, and an available Docker runtime. If the application has beans requiring Kafka or an HTTP client on context startup, supply those dependencies or narrow the test slice appropriately.

**Key takeaway:** the test above proves `select 1` executes against the configured datasource and Redis can write/read a key. It does **not** prove migrations are valid, transactions commit, Redis evicts under load, or the HTTP → service → database flow works. Each of those requirements needs tests with corresponding assertions.

### 8.2. Kafka and Other Containers

For Kafka, use a Kafka container type supported by the **Testcontainers version in use** (such as a container for Apache Kafka or Confluent Kafka) and the corresponding image. The connection is wired into `spring.kafka.bootstrap-servers`, for example:

```java
// Assume kafka is a container created with a compatible Kafka module
// and exposes getBootstrapServers().
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
    );
}
```

This is a **configuration pattern**, not a standalone compilable class; `kafka` must be declared with a class and image supported by your Testcontainers/Kafka module. Container package/API names can differ across Testcontainers versions, so follow the BOM and official docs of the selected version.

Do not hardcode `localhost:9092` when you do not know which port Kafka is mapped to. With Kafka, advertised listeners and bootstrap addresses are especially critical: a client can succeed on initial bootstrap yet fail when fetching metadata and trying to reach unroutable broker addresses.

### 8.3. Do Not Use Container Reuse to Mask Shared State

Reusing containers cuts startup time, yet **does not automatically isolate data**. If tests share databases/schemas/topics or Redis keys, the suite can become order-dependent and fail randomly in CI. Choices must match the isolation level:

- Per-test-class or per-group containers with explicit data resets.
- Dedicated schemas/databases or dedicated IDs/namespaces/topics when running in parallel.
- Migrations run consistently before fixtures are inserted.
- Never rely on leftover volumes or old containers for tests to pass.
- Tie logs/diagnostics to tests to identify which container served each run.

## 9. Aligning Java Dependency Versions with Runtime Services

Managing Docker images while ignoring Java dependencies still causes environment skew. For instance, upgrading Spring Boot can change the JDBC driver, Hibernate, Spring Kafka, Lettuce, or Testcontainers managed by the dependency BOM. Those changes can alter test behavior even when service images stay constant.

A stable approach:

1. **Choose a single Java dependency management source:** e.g., the Spring Boot dependency management/BOM, or a dedicated BOM with clear override rules.
2. **Lock permitted releases:** avoid dynamic dependencies like `1.+`, `latest.release`, or uncontrolled version ranges in CI baselines.
3. **Record resolved dependencies** via dependency reports/lockfiles when supported by the toolchain; verify artifact checksums and trusted repositories.
4. **Verify the client–framework–server triad** in vendor compatibility matrices, especially during major upgrades.
5. **Change one axis intentionally** and run relevant tests before changing multiple at once.

For example, switching from Spring Boot A to B while keeping the Redis image unchanged can still affect serializers because the Redis client/Spring Data changed. Logging both **image versions and resolved dependency versions** in build logs/artifacts aids failure traceability.

## 10. Designing a CI Compatibility Matrix Without Overloading the Pipeline

Do not test every combination of DB × broker × cache × framework on every commit. Combinations grow exponentially, producing slow, hard-to-diagnose suites. Split checks into targeted tiers:

| Pipeline | Versions Run | Goal | When to Run |
| --- | --- | --- | --- |
| **Baseline integration** | Fixed, team-supported version set | Catch application regressions quickly and reproducibly | Every PR/significant commit. |
| **Upgrade candidate** | Swap only one dependency from baseline to target version | Detect upgrade incompatibilities | When proposing an upgrade or on schedule. |
| **Version boundary** | Old/new combinations required during rollout | Verify data/schema/protocol compatibility in transition | Before major upgrades or rolling rollouts. |
| **Topology/resilience** | Clusters, network faults, failover close to operations | Probe risks absent in single-node containers | On dedicated schedule, not necessarily every PR. |
| **External sandbox** | Real provider API version/sandbox | Verify contracts outside self-managed systems | On contract change, pre-release, or periodically. |

For example, to upgrade PostgreSQL from baseline A to B:

```text
Build A: application commit X + JDBC driver Y + PostgreSQL A
Build B: application commit X + JDBC driver Y + PostgreSQL B

Compare:
  - fresh/upgrade migrations
  - repository queries, mapping, constraints
  - transactions/rollback
  - baseline latency if required

Only after understanding results, update driver/framework (if needed).
```

This model identifies which version change caused a failure. When an upgrade **must** change multiple components together (e.g., a new protocol requiring a newer client), document the **compatible pair** and add migration/cross-version tests; do not assume all axes can always be upgraded independently.

### 10.1. What Does a Reproducible CI Integration Test Require?

Environment checklist:

- **Clear images:** fixed tags; digests when strong immutability is needed, with an upgrade process.
- **Clear libraries:** resolved versions/BOM, lockfiles/checksums when available.
- **Clear schema:** migrations applied from a clean database and schema version verified.
- **Clear configuration:** timezone, locale, dynamic port mapping, feature flags, isolation, profiles.
- **Clear fixtures:** self-created seeds, unique IDs, controllable clock when needed, no reliance on leftover data.
- **Clear startup:** wait for real dependency readiness; never use `Thread.sleep(10000)` as a blanket guarantee.
- **Clear data cleanup:** rollback/cleanup/schema isolation, compatible with parallel execution.
- **Clear logs:** every failure captures container logs, correlation IDs, application commit, and version catalog.

This information should appear in CI artifacts/reports of failed jobs. Never dump secrets into logs; log only non-sensitive metadata such as image names, digests, client versions, migration levels, profiles, and execution timestamps.

## 11. Analyzing Environment Failures by Symptom

| Symptom | Check First | Common Root Cause Category |
| --- | --- | --- |
| PostgreSQL reports "relation/column does not exist" | Migration level, current schema, actual datasource | Migrations not run, test pointing to wrong DB, schema drift. |
| SQL passes on H2 but fails on PostgreSQL | DB engine/config, SQL dialect, data types | Test double does not represent production DB. |
| Kafka producer connects but consumer sees no events | Bootstrap/advertised listener, topic, group, serializer | Wrong broker address, schema mismatch, ACL, or unsubscribed consumer. |
| Redis writes succeed but reads return wrong object | Client serializer and object schema | Serializer version change, key prefix, or data type mismatch. |
| TTL test fails intermittently | TTL config, clock, CI load, timeout | Overly tight time assertion, fixed sleep, key touched by another test. |
| HTTP client gets `404`/`400` after upgrade | API version, URL path, headers, stub fixtures | Contract changed or client mapping incorrect. |
| Fails only in CI while passing locally | Docker image digest, architecture, mapped port, startup logs | Tag drift, different platform, readiness/resources/hardcoded port. |
| Tests fail after upgrading Spring Boot | Resolved JDBC/Kafka/Redis/Testcontainers dependencies | Auto-config/client behavior changed despite unchanged service images. |

Analyze using **the actual versions that ran**, not merely tags in config files. A stale container, local image cache, or different profile can produce an unexpected runtime. Extract version details from the DB/broker/client or container metadata when diagnosing.

## 12. Controlled Upgrade Workflow

Suppose the team wants to change Redis server or PostgreSQL minor version. A practical workflow:

1. **Define the upgrade target.** Record old version, new version, client/framework constraints, and upgrade rationale; check vendor release compatibility docs.
2. **Record baseline.** Run the suite on current versions, saving commit, images, migration levels, and results.
3. **Change versions deliberately.** Prefer one dependency/one boundary; use verified tags/digests.
4. **Run risk-adjacent tests.** DB: schema/queries/transactions; broker: producer/consumer/schema/redelivery; cache: serialization/TTL; HTTP provider: request/error contracts.
5. **Test data upgrade paths.** For DBs and stateful systems, test against live schemas/data in use, not just fresh installs.
6. **Run relevant component flow suites.** Confirm the application still collaborates properly with the new dependency.
7. **Evaluate release readiness.** Record changes, outcomes, limitations, and compatible rollback plans. Only update the main baseline after acceptance criteria are met.

If rolling deployments are used, test the window where multiple application or schema versions coexist. A migration that is "valid once fully upgraded" can still cause downtime if it breaks compatibility with older instances still serving traffic.

### 12.1. Common Mistakes to Avoid

**Using `latest` in CI to stay up to date.** Causes the same commit to run against different images over time, hurting reproducibility. To catch new releases early, set up an intentional upgrade job.

**Pinning Docker images while ignoring migrations.** Two DBs on the same version with different schemas still behave differently. Migrations/fixtures must be managed as part of environment state.

**Assuming Testcontainers always mirrors production.** Real containers test protocols/queries better than fakes, yet single-node topology, small datasets, resources, and security differ from production. Document limitations clearly.

**Changing multiple dependencies at once before testing.** When failures occur, isolating causes becomes very difficult. Batch upgrades by risk group or document mandatory co-upgrade constraints.

**Relying on leftover state from other tests.** Identical versions can still flake due to shared fixtures/caches/topics. Use independent data and controlled resets.

**Checking only that the service started.** A "healthy" container does not prove serializers, migrations, consumers, or business logic work. Assert real effects at each boundary.

## 13. Practice Exercises: Diagnosing Version Upgrade Failures

### Scenario A — Database

The application uses PostgreSQL, while local tests run H2. After adding an `ON CONFLICT` query, unit tests and H2 integration tests stay green, but CI with PostgreSQL errors out.

**Question:** What needs to change in the test environment?

**Hint:** Select a PostgreSQL container matching the baseline product version; run real migrations; write repository/adapter tests exercising the `ON CONFLICT` query and assert records/constraints. Verify real JDBC driver and query behavior, avoiding inferences from H2.

### Scenario B — Kafka

Producer tests pass after upgrading the Kafka client, yet consumers against the test environment broker fail to deserialize new messages.

**Question:** Is locking the broker image sufficient?

**Hint:** Not sufficient. Record versions of producer/consumer clients and event schemas; test an old message with a new consumer and a new message with a supported consumer, along with serializer settings, headers, and schema registry if used.

### Scenario C — Redis

A CI job occasionally fails because cache key `order:123` holds data from another test; changing the Redis image does not fix it.

**Question:** Is the issue version or isolation?

**Hint:** The primary issue is state isolation. Use test-specific prefixes/IDs and bounded cleanup; if the suite shares a container, design isolated namespaces or databases according to Redis deployment and environment capabilities.

### Scenario D — Payment Service

WireMock still returns `200` for the old endpoint, while the provider sandbox now requires a new version header and returns `400`.

**Question:** How do we avoid falsely green CI?

**Hint:** Update and manage stub contract versions/fixtures, check mandatory headers in adapter-focused tests, add periodic sandbox contract tests, and state explicitly what a stub-based test proves.

### Capstone Exercise

Design a "compatibility record" for an integration test run containing: application commit, Spring Boot/Testcontainers version, PostgreSQL image and migration level, Kafka broker/client and event schema, Redis image/client, and HTTP API contract and fixture revision. Write two separate tests: one verifying PostgreSQL migrations on a fresh database, and one verifying `OrderCreated` messages are processed by a consumer with the scoped broker. Identify which parts are pinned, which are simulated, and which must still be verified outside CI.

## Conclusion

Dependency version management in integration testing is managing **a reproducible execution condition set**: runtime images, clients/frameworks, schemas, protocols, configuration, and data. PostgreSQL requires aligning engine–driver–migrations; Kafka requires considering broker–client–event contracts; Redis requires checking server–client–serializer–TTL/topology; external HTTP services require managing API contracts and stub/sandbox boundaries. When baselines are clearly locked, upgrades are tested deliberately, and test cases observe the right integration boundaries, CI delivers more trustworthy evidence and version-induced failures can be traced quickly.
