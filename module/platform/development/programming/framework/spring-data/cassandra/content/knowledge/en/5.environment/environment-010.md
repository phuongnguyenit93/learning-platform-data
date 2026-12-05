# Organizing Development, Testing, and Deployment Configurations

When developing applications accessing **Apache Cassandra with Spring Data Cassandra**, the same codebase typically has to run on developer machines, automated test environments, staging, and production. These environments differ in cluster addresses, keyspaces, replication, datacenters, connection accounts, data safety, and operational requirements.

The goal is not merely swapping `host` and `password`. An operable system needs structured **Spring Boot profiles**, **Apache Cassandra Java Driver** settings, **CQL schema** lifecycle management, isolation for integration tests, and compatible deployment workflows. `@Table` entities, repositories, and `CassandraTemplate` should carry identical business semantics across all environments; only reasonable connection parameters and execution policies should vary per environment.

This lesson focuses on modern Spring Boot versions using the `spring.cassandra.*` property group. Property names and APIs can vary across release lines; when applying them in a real project, cross-check documentation for your exact Spring Boot, Spring Data Cassandra, Java Driver, and Testcontainers versions.

After this lesson, you should be able to:

- Design clean `application.yml` structures and local/test/prod profiles without hardcoding secrets.
- Spin up reproducible local and test Cassandra instances with proper CQL keyspaces and tables.
- Write integration tests covering entity mapping, repositories, and CQL queries against real Cassandra.
- Manage schemas via migrations instead of relying on automatic table creation on startup.
- Prepare production connectivity with matching datacenter, authentication, TLS, access privileges, and consistency settings.
- Monitor paging, performance, timeouts, retries, and roll out changes without corrupting existing data.

## 1. Configuration Layers Must Stay Separate

In a Spring Boot application, four distinct layers collaborate to execute a query:

| Layer | Responsibility | Examples |
| --- | --- | --- |
| **Spring Boot** | Loading profiles, env vars, bean creation, lifecycle management | `application-prod.yml`, dependency injection |
| **Spring Data Cassandra** | Entity mapping, repositories, templates, and query generation | `@Table`, `@PrimaryKey`, `CassandraRepository`, `CassandraTemplate` |
| **Apache Cassandra Java Driver** | Cluster connectivity, CQL execution, paging, timeouts, per-statement consistency | `CqlSession`, prepared statements, execution profiles |
| **Apache Cassandra cluster** | Partitioning, replicas, keyspaces, schemas, and storage | partition keys, clustering columns, replication factor |

```mermaid
flowchart TD
    A["HTTP API / Service"] --> B["Repository / CassandraTemplate"]
    B --> C["Spring Data mapping + CQL"]
    C --> D["Java Driver: CqlSession"]
    D --> E["Cassandra Cluster"]
    P["Spring Boot: profiles and configuration"] -.-> B
    P -. "host, DC, keyspace, auth, timeout" .-> D
    M["CQL schema / migration"] -. "keyspace, tables, keys" .-> E
```

Spring Boot configures infrastructure rather than acting as a network hop that every query passes through. Spring Data Cassandra uses the Java Driver to talk to the cluster. No API can fix a table missing the partition key needed by the query at hand.

For example, if a table uses `PRIMARY KEY ((tenant_id, student_id), course_id)`, querying progress by `tenant_id` and `student_id` follows the intended access path; switching from a repository to a template or changing profiles will **not** magically make querying by `course_id` across the entire table efficient.

## 2. Establish an Environment Contract Before Writing YAML

The table below helps the team align on what stays fixed and what must change:

| Factor | Development (local) | Integration test / CI | Staging / Production |
| --- | --- | --- | --- |
| Cluster | Dedicated single-node Cassandra, typically via Docker | Ephemeral container or isolated test cluster | Real cluster, managed topology |
| Keyspace | `learning_dev` | `learning_test` or per-run isolated name | `learning_stage` / `learning_prod` |
| Replication | RF=1 for a single local node | RF suited to test scope | `NetworkTopologyStrategy` per DC and SLA |
| Authentication / TLS | Can be simplified on local network | Test cases requiring coverage | Per security policy; separated secrets |
| Schema | Reproducible CQL scripts | Fixtures/migrations applied to a clean state | Controlled migrations, rollout-compatible |
| Data | Synthetic, non-sensitive | Independent and disposable | Real data requiring access control and backups |
| Consistency, timeouts | Reasonable for local | Test both failure paths and critical behaviors | Chosen per RF, SLA, network latency, and product |
| Logging / metrics | Detailed enough for debugging | Supports investigating test failures | Monitored, alerted, no leaked credentials |

Keyspace names and replication values in the table are **design examples**, not defaults provided by Spring Boot.

Two critical rules:

1. **Tests must never touch production data.** A test calling `deleteAll()` or `DROP KEYSPACE` against a shared cluster can destroy data. Use an isolated test instance or keyspace with restricted accounts and privileges.
2. **Production must never silently fall back to local.** Missing contact points, datacenter, or keyspace must be caught before serving traffic.

## 3. Organizing Spring Boot Configuration

An easy-to-maintain layout:

```text
src/
  main/
    resources/
      application.yml
      application-local.yml
      application-prod.yml
  test/
    resources/
      application-test.yml
      cql/
        test-schema.cql
  main/
    java/
      .../repository/
      .../service/
db/
  cassandra/
    V001__create_courses_by_id.cql
    V002__create_progress_by_student.cql
```

The paths above illustrate a Java project layout. Schema migrations do not execute automatically just because filenames start with `V001`; a pipeline or dedicated migration tool must execute and track their history.

### 3.1. Shared Base File: `application.yml`

Place only cross-environment defaults in the root file:

```yaml
spring:
  application:
    name: learning-api
  cassandra:
    schema-action: none
```

`schema-action: none` tells Spring Data Cassandra not to automatically create or modify schemas on startup. This is appropriate when schemas are managed independently via CQL migrations. It clarifies deployment responsibilities and avoids startup accidentally creating tables with diverging definitions across environments.

Do not hardcode `spring.profiles.active: prod` in the shared file. Select profiles via startup commands or deployment configuration.

### 3.2. Local: `application-local.yml`

```yaml
spring:
  config:
    activate:
      on-profile: local
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS:127.0.0.1}
    port: ${CASSANDRA_PORT:9042}
    local-datacenter: ${CASSANDRA_LOCAL_DC:datacenter1}
    keyspace-name: ${CASSANDRA_KEYSPACE:learning_dev}
    schema-action: none
```

`${NAME:default}` is Spring's property placeholder; the app uses the environment value if present, or falls back to the value after `:`. Only use convenient defaults for local development. In this config:

- `contact-points` are initial endpoints for the driver to discover the cluster, not a query-routing substitute for partition keys.
- `port` is the CQL port, typically `9042`. Docker may map it to another host port.
- `local-datacenter` must match the actual datacenter advertised by Cassandra, even with a single node.
- `keyspace-name` specifies the session's default keyspace. The keyspace must exist before Spring Data interacts with its tables.

When running Java **on the host machine**, `127.0.0.1` reaches the Docker-published port. When Java runs **inside another container**, `127.0.0.1` is the Java container itself. Use the Cassandra service hostname on the Docker network, e.g., `cassandra`, along with the appropriate internal port.

### 3.3. Production: `application-prod.yml`

```yaml
spring:
  config:
    activate:
      on-profile: prod
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    port: ${CASSANDRA_PORT:9042}
    local-datacenter: ${CASSANDRA_LOCAL_DATACENTER}
    keyspace-name: ${CASSANDRA_KEYSPACE}
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
    schema-action: none
```

The example above assumes the cluster uses **username/password authentication**. If your organization uses another authentication mechanism, configure the driver accordingly. Critical values carry no local fallback; validate them in CI/CD pipelines or at startup.

`CASSANDRA_USERNAME` and `CASSANDRA_PASSWORD` must be supplied by the environment's secret manager. **Never commit** secrets into Git, Docker images, or public manifests; also avoid dumping the full environment into logs.

### 3.4. Selecting Profiles and Understanding Precedence

```bash
# Example local run:
java -jar learning-api.jar --spring.profiles.active=local

# Example production run after supplying config and secrets:
java -jar learning-api.jar --spring.profiles.active=prod
```

You can set `SPRING_PROFILES_ACTIVE` in the runtime environment. Spring Boot merges multiple configuration sources—files, environment variables, and command-line arguments—according to framework precedence rules. When debugging, inspect the **final effective configuration values**, not just the contents of a single YAML file.

For multi-datacenter setups or complex TLS requirements, part of the configuration may require native Java Driver configuration or a Spring Boot customizer. Rely on documentation for your exact versions rather than guessing property names.

## 4. Running Reproducible Local Cassandra

Example `compose.yml` for a **single development node**:

```yaml
services:
  cassandra:
    image: cassandra:4.1
    ports:
      - "127.0.0.1:9042:9042"
    environment:
      CASSANDRA_CLUSTER_NAME: learning-local
      CASSANDRA_DC: datacenter1
    volumes:
      - cassandra_dev_data:/var/lib/cassandra

volumes:
  cassandra_dev_data:
```

This configuration binds the CQL port to the host loopback interface; never use this verbatim as a production cluster. Ensure your machine has sufficient resources to run Cassandra.

Start and verify the service:

```bash
docker compose up -d
docker compose ps
docker compose exec cassandra cqlsh -e "DESCRIBE KEYSPACES"
```

**A running container does not guarantee Cassandra is ready for CQL yet.** In automated scripts, wait for readiness using an appropriate CQL/health check with a timeout rather than relying on a fixed `sleep`.

### 4.1. Bootstrapping Local Keyspace and Tables

Example CQL run after the cluster is ready:

```sql
CREATE KEYSPACE IF NOT EXISTS learning_dev
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS learning_dev.courses_by_id (
    course_id uuid PRIMARY KEY,
    title text,
    published boolean
);

CREATE TABLE IF NOT EXISTS learning_dev.progress_by_student (
    tenant_id uuid,
    student_id uuid,
    course_id uuid,
    completed_lessons int,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, student_id), course_id)
);
```

`SimpleStrategy` with RF=1 here serves a **single-node** environment. Multi-node/multi-DC production requires an appropriate replication policy; never copy local config directly.

Why does `progress_by_student` use `PRIMARY KEY ((tenant_id, student_id), course_id)`? Because the learning API needs to "fetch progress across all courses for a student within a tenant." The corresponding query is:

```sql
SELECT course_id, completed_lessons, updated_at
FROM learning_dev.progress_by_student
WHERE tenant_id = ? AND student_id = ?;
```

The `?` markers are prepared-statement bind parameters in the application. They are not variables you declare directly inside `cqlsh`.

Partition key design is both a business and performance decision. Whether using repositories, `CassandraTemplate`, or the Java Driver, queries must still respect Cassandra's access paths.

### 4.2. Local Data and Volumes

The `cassandra_dev_data` volume preserves data across normal stops and restarts. `docker compose down -v` deletes Compose volumes, so **only run it when intentionally wiping local data to rebuild from scratch**. Never put that command in production deployment scripts.

A good development environment is reproducible via schema/fixture scripts without wiping a developer's data whenever the application restarts.

## 5. Entity Mapping and CQL Schema Must Match

Spring Data Cassandra lets you write Java entities:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("courses_by_id")
public class Course {

    @PrimaryKey("course_id")
    private UUID courseId;

    @Column("title")
    private String title;

    @Column("published")
    private boolean published;

    protected Course() { }

    public Course(UUID courseId, String title, boolean published) {
        this.courseId = courseId;
        this.title = title;
        this.published = published;
    }

    public UUID getCourseId() { return courseId; }
    public String getTitle() { return title; }
    public boolean isPublished() { return published; }

    // Setter/equals/hashCode if needed by the application model.
}
```

Repository:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CourseRepository
        extends CassandraRepository<Course, UUID> {
}
```

`findById(courseId)` reads data by primary key using the Java Driver to execute underlying CQL. However, `@Table("courses_by_id")` **cannot make the table appear on its own** when `schema-action: none`. If the schema has not been deployed yet, the application hits CQL/schema errors even though Java code compiles cleanly.

For `@PrimaryKeyClass` and composite partition/clustering keys, column names, ordering, and Java types must also match CQL. Test real mappings rather than only checking that repository methods compile.

## 6. Managing Schemas via Migrations

A schema change often touches old code, new code, existing data, and a multi-node cluster simultaneously.

For example, adding a column can be rolled out in stages:

```sql
ALTER TABLE learning_dev.courses_by_id
ADD category text;
```

Older rows will read `category = null`. New code must tolerate missing column values; older code that does not read the column keeps running.

Conversely, changing a partition key to serve "courses by category" queries usually requires a **new table** such as `courses_by_category`, dual-writing/backfilling, and switching reads. You cannot treat it as merely editing a Java annotation.

Recommended workflow:

1. **Expand schema:** create new tables or columns before code begins depending on them.
2. **Deploy write path:** have new code write according to the new model; handle partial-write failures and idempotency.
3. **Backfill:** migrate historical data via a rate-limited job; track progress and reconcile.
4. **Switch read path:** switch read APIs to the new table only once data is complete and meets criteria.
5. **Contract:** in a later phase, stop writing to / drop the old model once sure no running app version needs it.

If using a migration tool, pick one that genuinely supports **Cassandra CQL** and verify how it handles version tracking, execution locks, retries, and schema agreement. Do not assume JDBC migration tool behavior translates directly to Cassandra.

In production, separate **schema migration privileges** from the application principal's data-access privileges. Normal services do not need permission to create or drop keyspaces or tables at startup.

## 7. Integration Testing with Real Cassandra

Unit tests can use mock repositories to test business logic, yet miss bugs in CQL, mapping, partition keys, consistency, or paging.

For Cassandra access, an **integration test** should run against a dedicated Cassandra instance with reproducible schema initialization and isolated fixtures. **Testcontainers** makes spinning up an ephemeral Cassandra container for tests straightforward.

### 7.1. Test Schema

Example `src/test/resources/cql/test-schema.cql`:

```sql
CREATE KEYSPACE IF NOT EXISTS learning_test
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS learning_test.courses_by_id (
    course_id uuid PRIMARY KEY,
    title text,
    published boolean
);
```

Whenever possible, build the test schema from the same migration source as the application to minimize drift from production. Synthetic fixtures should use minimal data with no sensitive real information.

### 7.2. JUnit 5 and Testcontainers

Illustrative example for **Testcontainers 1.x**, Spring Boot, and JUnit 5; the Cassandra module package may differ in newer Testcontainers lines. Choose Maven/Gradle dependencies aligned with your project's BOM and versions.

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.CassandraContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Testcontainers
class CourseRepositoryIntegrationTest {

    @Container
    static final CassandraContainer<?> cassandra =
        new CassandraContainer<>(DockerImageName.parse("cassandra:4.1"))
            .withInitScript("cql/test-schema.cql");

    @DynamicPropertySource
    static void configureCassandra(DynamicPropertyRegistry registry) {
        registry.add("spring.cassandra.contact-points", cassandra::getHost);
        registry.add("spring.cassandra.port",
            () -> cassandra.getMappedPort(9042));
        registry.add("spring.cassandra.local-datacenter",
            () -> "datacenter1");
        registry.add("spring.cassandra.keyspace-name",
            () -> "learning_test");
        registry.add("spring.cassandra.schema-action", () -> "none");
    }

    @Autowired
    CourseRepository repository;

    @Test
    void saveAndFindByPrimaryKey() {
        UUID id = UUID.randomUUID();
        try {
            repository.save(new Course(id, "Spring Data Cassandra", true));

            Course result = repository.findById(id).orElseThrow();
            assertThat(result.getTitle()).isEqualTo("Spring Data Cassandra");
            assertThat(result.isPublished()).isTrue();
        } finally {
            repository.deleteById(id);
        }
    }
}
```

The code binds the host and **dynamic port** supplied by Testcontainers at runtime rather than hardcoding `127.0.0.1:9042`. `datacenter1` in the example assumes the Cassandra 4.1 image uses that DC name; verify against the actual container.

`withInitScript("cql/test-schema.cql")` runs initialization CQL for the test container; schema setup must finish before Spring initializes repositories. In Spring Boot versions supporting `@ServiceConnection`, you can replace part of `@DynamicPropertySource` with service connections if the module supports it.

Do not share hardcoded fixture keys across parallel tests without isolation. Generate unique UUIDs and clean up only rows created by that test; avoid calling `deleteAll()` on a shared cluster because it can scan/delete large datasets.

### 7.3. Tests Should Cover Cassandra Behaviors

| Test Category | What to Verify |
| --- | --- |
| Entity mapping | `@Table`, composite keys, UUID/timeuuid, timestamps, converters, nulls |
| Repository/CQL | `WHERE` with partition key, clustering constraints, no casual reliance on `ALLOW FILTERING` |
| Paging | Reading subsequent pages with identical CQL/parameters and compatible paging state |
| Writes | Upserts, retries, conditional updates/LWT if used |
| Schema migration | New code handles old rows; old code tolerates expand changes |
| Load | Large partitions, p95/p99 latency, rows per page, backfills |
| Distributed | Unavailable replicas, consistency, timeouts, and failover on matching topology |

A **single-node, RF=1** container is enough to verify many queries and mappings, yet cannot fully simulate replica failures or consistency guarantees of an RF=3 cluster. Those scenarios need a multi-node test environment or dedicated fault drills.

## 8. Production: Connectivity, Security, and Topology

### 8.1. Contact Points and Datacenter

The driver uses contact points to discover topology; discovered nodes must also have network addresses reachable by the application runtime. Before deploying, check DNS, firewalls, routing, and the CQL port from the **exact environment where the application runs**, not just an operator laptop.

`spring.cassandra.local-datacenter` must match the actual DC name. If the production cluster uses `dc-prod-east`, copying `datacenter1` from local into production can break connections or routing.

### 8.2. Keyspace Replication

Production example with **one datacenter named `dc1` and enough nodes**:

```sql
CREATE KEYSPACE IF NOT EXISTS learning_prod
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};
```

This is an example only. **DC names and RF must reflect real topology**, node counts, fault-tolerance targets, cluster capacity, and operational policy. Changing RF on a keyspace that already holds data requires a dedicated operational workflow; never perform it from application startup.

### 8.3. Authentication, TLS, and Authorization

In production, put in place:

- **Credentials** delivered via a secret manager or secure deployment mechanism; never committed to repositories, images, or logs.
- **TLS** with appropriate trust chain/hostname verification; configure the native driver or customizers per your actual version.
- **Application accounts** restricted to needed `SELECT`/`MODIFY` privileges; a separate migration principal holds schema-change privileges.
- **Network policies** restricting which workloads can reach the CQL port.
- **Secret/certificate rotation** planned and tested to minimize connection disruptions.

Do not assume an unverified `ssl.enabled` property in your exact version is sufficient to protect the connection. Some cases require custom truststores, Java Driver config files, or certificate-management platform integration.

## 9. Consistency, Timeouts, Retries, and Paging

Execution policies depend on business objectives and topology. Avoid leaving an unexplained default across all APIs.

### 9.1. Consistency Level

With RF=3 in one datacenter, `LOCAL_QUORUM` normally requires responses from at least two eligible replicas; `LOCAL_ONE` requires fewer while trading off latency/availability/consistency differently.

This does not turn multiple Cassandra tables into a **relational transaction**. Writing an enrollment across two denormalized tables can result in one write succeeding and the other failing. You need explicit retry/reconciliation flows and a clear source of truth, even when both operations use `LOCAL_QUORUM`.

Spring Data and the Java Driver let you configure consistency at appropriate levels such as default, execution profile, or statement. When customizing, clearly decide where configuration lives and align it with environment replication rather than scattering values across layers.

### 9.2. Timeouts and Retries

Request latency depends on partition size, coordinator load, networking, page size, consistency, and many other factors. Tune timeouts against real SLAs.

Remember: when the Java Driver reports a timeout, **the write may already have been applied by Cassandra**. Arbitrary retries can cause unintended side effects, especially with counters, conditional updates, or multi-mutation workflows. Identify which operations are idempotent, keep keys deterministic, and handle duplicate events.

### 9.3. Paging

Cassandra supports **paging state** for the same query rather than jumping arbitrarily to page 1,000 with SQL-style `OFFSET`.

A list API should:

1. Design `WHERE` clauses with the right partition key and clustering order.
2. Pick an appropriate page size; avoid loading hundreds of thousands of rows into a `List` and slicing afterward.
3. Preserve the exact same CQL, bind parameters, and paging context for subsequent reads.
4. Validate/control continuation tokens before exposing them outside the API.
5. Recognize that data can change between two reads; paging does not create an immutable snapshot.

Local tests with only a handful of rows rarely catch these issues; add multi-page tests with representative data.

## 10. Deployment Pipeline and Rollback Readiness

A reference sequence:

```mermaid
flowchart TD
    A["Build and unit tests"] --> B["Integration tests with isolated Cassandra"]
    B --> C["Package artifact and verify dependencies"]
    C --> D["Verify secrets, DC, network, keyspace"]
    D --> E["Apply backward-compatible CQL migrations"]
    E --> F["Verify schema agreement and readiness"]
    F --> G["Phased application rollout"]
    G --> H["Smoke test by primary key"]
    H --> I["Observe errors, latency, timeouts, metrics"]
    I --> J{"Meets rollout criteria?"}
    J -->|Yes| K["Increase traffic"]
    J -->|No| L["Halt rollout and troubleshoot"]
```

For major read-model changes, pipelines may span multiple deployment phases: **expand → dual-write → backfill → switch reads → contract**. Never execute heavy data migrations during a Java instance's startup: multiple instances booting concurrently can duplicate work or overload the cluster unpredictably.

**Rolling back code does not roll back data or schemas.** A migration that wrote millions of rows or changed storage layout may not have a safe inverse. Prefer backward-compatible changes and forward-fix plans when issues occur.

### 10.1. Pre-Deploy Checks

Before shifting traffic, verify:

- Effective profile/configuration values, ensuring no accidental pointer to the wrong cluster.
- DNS, ports, TLS, secrets, and access privileges.
- Datacenter, keyspace, replication, and node health.
- Schemas for tables/columns used by new code exist and cluster metadata has converged.
- Migration/backfill jobs will not overload the cluster.
- Observability and rollback/forward-fix procedures are ready.

### 10.2. Bounded Smoke Test

Example primary-key read against a managed canary record:

```sql
SELECT course_id, title
FROM learning_prod.courses_by_id
WHERE course_id = ?;
```

Never scan an entire production table for a smoke test. If a write check is necessary, use a canary record with a valid cleanup process; never create or delete random real business records.

Useful metrics: connection errors, request p95/p99 latency, timeouts, unavailable errors, coordinator/node load, page size, partition size, tombstones/compaction, and cross-table sync lag. Spring Boot Actuator can expose application health/metrics when configured; it does not replace Cassandra cluster metrics.

## 11. Layer-by-Layer Fault Diagnosis

| Symptom | First Place to Check |
| --- | --- |
| Cannot connect, `AllNodesFailedException` | Contact points, DNS/port, network policies, post-discovery node addresses |
| Driver rejects local DC | Does `local-datacenter` match cluster metadata? |
| `Keyspace does not exist` | Was the keyspace created in the right environment, or is `keyspace-name` wrong? |
| `Unconfigured table` | Has migration run, are table/keyspace names right, was schema agreement reached? |
| Entity mapping error | `@Table`, `@Column`, primary key, Cassandra/Java types, and converters |
| Query requires `ALLOW FILTERING` | CQL missing partition key or invalid clustering conditions; review table design |
| Fast locally, times out in production | Large/hot partition, node load, network, consistency, pool, page size |
| Next page returns wrong results | Is paging state used with the exact same CQL, bind parameters, and context? |
| Flaky tests | Shared cluster, colliding fixtures, fixed ports, schema not ready yet |
| Two APIs observe different data | Partial writes across two tables/projections, slow consumer, or incomplete retries |
| Containerized app cannot reach local Cassandra | `localhost` points to the app container; use service DNS instead |

Debugging should follow: **effective profile → network and auth → DC/keyspace/schema → CQL/partition key → driver/cluster metrics**. Avoid reflexively raising timeouts or enabling `ALLOW FILTERING` before identifying the root cause.

## 12. Practice Scenario and Self-Check

Suppose a team runs into three issues:

- Developer A has the `learning_dev` keyspace so the app runs; Developer B pulls the code and the app fails to start because the keyspace does not exist.
- Integration tests intermittently fail because parallel runs delete the same fixed-UUID test row on a shared cluster.
- Production uses `LOCAL_QUORUM`, yet the "enrollments by student" API and the "students by course" API occasionally show differing states.

Answer:

1. What should `application.yml` and `application-local.yml` solve? Why are CQL scripts still required?
2. How can tests use an isolated Cassandra instance with dynamic host/port and no execution-order dependency?
3. What tests catch queries missing a partition key or wrong composite-key mappings?
4. Why doesn't `LOCAL_QUORUM` automatically synchronize two denormalized tables?
5. If adding `progress_by_course`, in what order should schema, write code, backfill, and read code be rolled out?
6. Why shouldn't `datacenter1` from local Docker be copied to a production cluster with a different datacenter name?
7. When a request times out after a write, can you conclude the data was not written? What conditions make a retry safe?

**Solution guide:** profiles and environment variables wire the right instance; CQL scripts create keyspaces/tables independently of app startup; Testcontainers and unique UUIDs isolate tests. Queries must be verified against real CQL and primary-key schemas. Consistency levels govern replicas per operation, whereas two read tables need explicit update/retry/reconciliation design. Evolve tables by expanding first and cutting over gradually; retry only when write semantics are clear.

## Key Takeaways

**Organizing development, testing, and deployment configurations** in Spring Data Cassandra comes down to four decisions that always move together:

1. **Right environment connectivity:** profiles, contact points, local datacenter, keyspace, TLS, and secrets.
2. **Right data model:** CQL schema, partition keys, clustering, entity mapping, and aligned queries.
3. **Right distributed behavior:** consistency, paging, timeouts, retries, and cross-table synchronization when duplicating data.
4. **Controlled deployment lifecycle:** migrations, isolated integration tests, compatible rollouts, observability, and recovery plans.

When the responsibilities of Spring Boot, Spring Data Cassandra, the Java Driver, and the Cassandra cluster are clearly separated, the exact same application can move from local to production through deliberate configuration changes while minimizing risks from distributed data modeling.

### Official Documentation for Version Cross-Checking

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Working with NoSQL Technologies](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/)
- [Apache Cassandra — CQL](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/)
- [Testcontainers — Cassandra Module](https://java.testcontainers.org/modules/databases/cassandra/)
