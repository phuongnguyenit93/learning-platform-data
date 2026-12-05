# Sharing a Spring-Managed CqlSession

## Learning Objectives

In a **Spring Data Cassandra** application, `CqlSession` is the central object of the Apache Cassandra Java Driver for sending **CQL** statements to a cluster. It is not a single TCP connection, nor is it a Hibernate-style “transaction session.” A typical Spring Boot application should let **Spring manage the lifecycle of a single shared `CqlSession`**, and reuse it across `CqlTemplate`, `CassandraTemplate`, repositories, and services that interact directly with the driver.

This lesson belongs to the **CQL and CqlTemplate** chapter of the `SPRING_DATA_CASSANDRA` module. It is a foundational topic when studying entity mapping, repositories, CQL queries, partition keys, paging, consistency, and performance in a distributed data model.

After this lesson, you will be able to:

- Distinguish the driver's `CqlSession` from Spring Data's `SessionFactory`, `CqlTemplate`, `CassandraTemplate`, and repositories.
- Explain why **you should not create or close a session on every HTTP request**.
- Configure connections in Spring Boot, inject the session via constructor injection, and reuse prepared statements.
- Recognize session ownership boundaries, how Spring closes resources on application shutdown, and when manual configuration is warranted.
- Avoid pitfalls with keyspaces, multiple sessions, shared mutable state, transactions, timeouts, and retries.
- Design tests and observability checks to verify the application uses a consistent session configuration.

## 1. What Does CqlSession Represent?

In **Apache Cassandra Java Driver 4.x**, `com.datastax.oss.driver.api.core.CqlSession` represents a logical working session with a Cassandra cluster. The session enables an application to:

- Prepare statements via `prepare(...)`.
- Send queries, writes, or DDL via `execute(...)`.
- Execute asynchronously via APIs such as `executeAsync(...)`.
- Access cluster metadata and other capabilities provided by the driver.

The driver manages physical connections to appropriate nodes, topology, load balancing, connection pooling, retries, and most request coordination work. Therefore, **a `CqlSession` is not equivalent to a single network socket**.

Visualize it like this:

```text
HTTP request A ─> Service A ─┐
HTTP request B ─> Service B ─┼──> Shared CqlSession
Background job ─> Worker ───┘           |
                                        v
                             Java Driver: topology,
                             connection pools, request routing
                                        |
                                        v
                              Cassandra cluster
                             /       |        \
                           Node 1  Node 2   Node 3
```

**`CqlSession` is designed to be reused and accessed from multiple threads.** Sharing it properly prevents every service from rebuilding cluster topology state and connection resources.

### A Shared Session Does Not Mean “Every Request Uses One Connection”

The driver can maintain multiple connections and send requests to different nodes depending on routing policies, partition keys, topology, and configuration. The goal of sharing is to **share one coordinator object and long-lived driver resources**, not to force all traffic through a single wire.

### CqlSession Is Not a Transaction Scope

Do not infer that:

- Two `INSERT` statements to two partitions on the same `CqlSession` form an ACID transaction.
- Using the same session lets all requests see new data simultaneously across all replicas.
- Calling `close()` means “commit transaction.”

Cassandra provides its own consistency semantics, conditional updates/LWTs, and batches. Sharing a session **does not replace write-path design, partial-failure handling, and idempotency**.

## 2. Bean Graph: Spring Data Layers Sharing the Session Layer

In an application configured with Spring Data Cassandra, the data-access paths can be described conceptually:

```mermaid
flowchart TD
    A["Service / Controller / Job"] --> B["CassandraRepository"]
    A --> C["CassandraTemplate"]
    A --> D["CqlTemplate"]
    A --> E["Direct CqlSession access"]
    B --> C
    C --> F["Spring Data SessionFactory"]
    D --> F
    E --> G["Spring-managed CqlSession"]
    F --> G
    G --> H["Apache Cassandra Java Driver"]
    H --> I["Cassandra cluster"]
    C --> J["MappingCassandraConverter"]
    J --> K["CassandraMappingContext"]
```

This diagram illustrates **responsibilities and usage relationships**, without claiming every Spring Data version has the exact same intermediate beans or constructors. The core point is that **high-level APIs and services using the driver directly can both rely on the same connection configuration**.

| Component | Responsibility | When to Use |
| --- | --- | --- |
| **`CqlSession`** | Native driver API to prepare/execute CQL and access metadata. | When you need direct statement or driver control. |
| **`SessionFactory`** | Spring Data abstraction for session usage. | Infrastructure so templates and Spring Data components access the session uniformly. |
| **`CqlTemplate`** | Spring Data-layer CQL operations with low-level result mapping, such as row mappers. | When CQL should be explicit and full entity materialization is unneeded. |
| **`CassandraTemplate`** | Operations with entities, mapping metadata, and conversions. | CRUD/queries against mapped tables and entities. |
| **`CassandraRepository`** | Declarative repository API by domain/primary key. | Interface-organized CRUD and query paths. |

**`CqlTemplate` and `CassandraTemplate` sit at two different abstraction levels.** CqlTemplate fits relatively direct CQL operations; CassandraTemplate uses Spring Data's entity mapping metadata. They do not each need their own separate driver session.

## 3. Default Approach: Let Spring Boot Create and Manage CqlSession

With Spring Boot and a compatible Spring Data Cassandra starter, an application typically only needs connection properties. Auto-configuration assembles the corresponding components when configuration conditions are met.

Example `application.yml` for development:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: learning_app
```

Explanation:

| Property | Role | Notes |
| --- | --- | --- |
| `contact-points` | Initial addresses for the driver to connect and discover the cluster. | Does not necessarily need to list every node. |
| `port` | CQL native transport port. | Typically 9042, depending on cluster. |
| `local-datacenter` | Local datacenter used by routing policies. | Must match Cassandra's actual datacenter name. |
| `keyspace-name` | Default keyspace Spring/driver expects to use. | Keyspace must exist and account must have permissions. |

Property names under `spring.cassandra.*` are standard in modern Spring Boot generations; in older versions, property names may differ. **Always verify against your exact Spring Boot and Spring Data Cassandra versions**, rather than mixing properties from different generations.

Assumptions in the example:

- A Cassandra cluster is running at `127.0.0.1:9042`.
- The datacenter is named `datacenter1`.
- Keyspace `learning_app` already exists and the app user has permissions.
- Starter dependencies and driver libraries are compatible.

Production applications also typically require **TLS, authentication, driver settings, credential secrets**, and controlled network connectivity. Never put real usernames/passwords in examples or hardcode them in Java classes.

### Benefits of Auto-Configuration

When there are no special requirements, Spring can provide the `CqlSession` bean and the data-layer beans built on top of it. Services simply **inject the managed bean**. As a result:

1. Contact points, datacenter, keyspace, and driver policies are defined in one place.
2. Connection resources are reused.
3. Spring Data layers do not accidentally hit different clusters or keyspaces.
4. The container manages initialization, dependencies, and shutdown.
5. Adjusting TLS, credentials, or driver options requires no edits per repository.

Do not manually create another session “just in case” when auto-configuration is already working properly.

## 4. Constructor Injection: Using the Spring-Shared Session

The service below uses the `CqlSession` provided by Spring. In this example, event data is stored by device and day, matching the query “fetch the newest events for a device on a given day.”

### 4.1. CQL Schema

```sql
CREATE TABLE events_by_device_day (
    device_id uuid,
    event_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((device_id, event_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

In this table:

- `(device_id, event_day)` is the **partition key**.
- `event_time` and `event_id` are **clustering columns**.
- `event_type` is a regular column.

The query must know both `device_id` and `event_day` to locate a partition; ordering `event_time DESC` is already defined in the schema.

### 4.2. A Read Service Using a Shared Session

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Service;

record EventView(Instant eventTime, UUID eventId, String eventType) {}

@Service
public class DeviceEventReader {

    private final CqlSession session;
    private final PreparedStatement findByDeviceAndDay;

    public DeviceEventReader(CqlSession session) {
        this.session = session; // Spring-managed bean
        this.findByDeviceAndDay = session.prepare("""
            SELECT event_time, event_id, event_type
            FROM events_by_device_day
            WHERE device_id = ? AND event_day = ?
            LIMIT ?
            """);
    }

    public List<EventView> latest(
            UUID deviceId, LocalDate eventDay, int limit) {

        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        BoundStatement statement = findByDeviceAndDay.bind(
                deviceId, eventDay, limit);
        ResultSet rows = session.execute(statement);

        List<EventView> result = new ArrayList<>();
        for (Row row : rows) {
            result.add(new EventView(
                    row.getInstant("event_time"),
                    row.getUuid("event_id"),
                    row.getString("event_type")));
        }
        return result;
    }
}
```

This example targets Java 17+ and Java Driver 4.x, assuming the default keyspace is selected, the table exists, and Spring actually configures `CqlSession`. A project can place `EventView` in its own file; that does not affect the session concepts.

Key points:

1. The constructor only **accepts the session**—it does not call `CqlSession.builder()`.
2. `PreparedStatement` is created once for the bean's lifecycle and then reused.
3. Each request calls `bind(...)` to obtain its own **`BoundStatement`** with its own parameters.
4. Every query specifies the full partition key and an explicit `LIMIT`.
5. **There is no `session.close()` inside `latest(...)`.**

Note: preparing statements inside the constructor creates a **startup dependency on the Cassandra schema**. If the table does not yet exist, the bean may fail to initialize. In production, run migrations and verify schema readiness before deploying new services, or design statement preparation to match startup ordering.

### Never Create a New Session per Call

This is an **anti-pattern**:

```java
// Do NOT do this inside an HTTP handler:
public List<EventView> latestBad(UUID deviceId, LocalDate day) {
    try (CqlSession oneOff = CqlSession.builder()
            .withLocalDatacenter("datacenter1")
            .build()) {
        // Every request creates and closes a driver session.
        // Also easy to misconfigure contact points, keyspace, and authentication.
        return List.of();
    }
}
```

This snippet illustrates an **anti-pattern** and intentionally omits an actual query implementation. Every session creation incurs connection handshakes, topology discovery, metadata loading, pooling, and resource teardown; meanwhile, the service can silently use different settings from other repositories.

In standalone command-line tools or isolated experiments, creating a session with `try-with-resources` can be appropriate **if the program owns that session**. The governing rule is **whoever creates and owns the resource is responsible for closing it**; in a typical Spring Boot app, the owner is the application context.

## 5. How Does CqlTemplate Share the Session Configuration?

`CqlTemplate` provides Spring Data-layer CQL operations, letting the application work with row results and callbacks/mappers without duplicating boilerplate across services.

A class can inject `CqlTemplate` via its constructor:

```java
import java.util.List;

import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class CassandraVersionReader {

    private final CqlTemplate cqlTemplate;

    public CassandraVersionReader(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public List<String> versionsSeenByQuery() {
        return cqlTemplate.query(
                "SELECT release_version FROM system.local",
                (row, rowNum) -> row.getString("release_version"));
    }
}
```

This example only illustrates **`RowMapper` and template injection**, not a cluster-wide health check. The `system.local` table describes local information for the responding node; checking cluster health requires topology, node status, and dedicated observability.

**An important architectural point:** `CqlTemplate` and `CassandraTemplate` can be configured by Spring atop a shared `SessionFactory`/`CqlSession`. They do not need to open a new connection for each query. When auto-configuration already provides those beans, inject them instead of wiring a custom template bound to a separate session.

### CqlTemplate vs. Direct CqlSession

| Criterion | CqlTemplate | Direct CqlSession |
| --- | --- | --- |
| Abstraction level | Spring Data CQL operations. | Java Driver. |
| Receiving results | Can use mappers/callbacks or Spring Data-supported APIs. | Directly receives `ResultSet`, `Row`, `AsyncResultSet`. |
| Entity conversion | Not CqlTemplate's core job. | Unaware of Spring Data's `@Table` or `@PrimaryKey`. |
| Connection | Uses Spring-configured session infrastructure. | Injects the same `CqlSession` bean for reuse. |
| When appropriate | Explicit CQL, row-by-row result mapping. | Prepared CQL, driver options, async, or specialized needs. |

Specific API signatures and overloads depend on your Spring Data Cassandra version. Before using examples in production, consult the documentation for your version, especially for callbacks, parameter binding, and return types.

## 6. Do CassandraTemplate and Repositories Need a Different Session?

No. A typical setup allows these layers to share:

```text
Service A -> CqlTemplate ----------\
Service B -> CassandraTemplate -----+-> Spring Data infrastructure -> CqlSession
Service C -> CassandraRepository ---/
Service D -> CqlSession (directly injected)
```

`CassandraTemplate` relies on entity mapping metadata (such as `@Table`, `@PrimaryKey`, `@Column`) and Spring Data Cassandra converters. Repositories typically build on the template infrastructure to provide entity-based CRUD/query APIs. Meanwhile, services using `CqlSession` directly specify CQL and how to read `Row`s.

These components address **different levels of abstraction**, not **different Cassandra clusters**. If one service reads directly via the driver and another writes via a repository, both should operate against the same schema/keyspace and controlled connection policy.

### Sharing a Session Does Not Make Queries “Entity-Aware”

Example:

```java
// Raw driver does not read entity @Table or @Column annotations:
ResultSet rows = session.execute(
        "SELECT event_time, event_id FROM events_by_device_day " +
        "WHERE device_id = 11111111-1111-4111-8111-111111111111 " +
        "AND event_day = '2026-11-25'");
```

The read above returns a driver `ResultSet`. If you want a Java entity result, map it through Spring Data's layer or extract column values from `Row` yourself. **Sharing one session does not automatically apply `MappingCassandraConverter` to raw driver CQL statements.**

### Every Table Must Still Match Its Queries

A shared session also does not make the following query efficient:

```sql
-- Example table uses partition key (device_id, event_day).
-- Cannot naturally query all days using only device_id:
-- SELECT * FROM events_by_device_day WHERE device_id = ...;
```

The right approach is ensuring requests supply both `device_id` and `event_day`, or designing additional tables/query flows for scanning across multiple day buckets. That is a Cassandra data modeling decision, not a session configuration issue.

## 7. Thread Safety: Share the Session, Never Share Request State

A `CqlSession` is designed to be used concurrently from multiple threads. However, **objects holding per-request state must still be scoped properly**.

### 7.1. Safe Pattern with Prepared Statements

```text
Service Bean (singleton)
   |
   +--> Shared CqlSession           : kept for application lifetime
   |
   +--> PreparedStatement           : reusable
   |
   +--> Request A -> BoundStatement A (device A, day X)
   |
   +--> Request B -> BoundStatement B (device B, day Y)
```

`PreparedStatement` holds the prepared query definition; each `bind(...)` call creates a statement carrying its own parameter values. In Java Driver 4.x, statements/builders are designed for safe construction and execution as long as you avoid sharing uncontrolled mutable state.

### 7.2. Anti-Pattern: Storing Request Parameters in Shared Mutable Fields

```java
// Anti-pattern: never store per-request parameters as shared instance state.
@Service
public class BadEventReader {
    private UUID currentDeviceId;
    private LocalDate currentDay;

    public void setRequest(UUID deviceId, LocalDate day) {
        this.currentDeviceId = deviceId;
        this.currentDay = day;
    }
}
```

If a singleton bean serves concurrent requests, request B can overwrite `currentDeviceId` before request A executes. **The bug is mutable state on the service**, not `CqlSession`.

A safer design keeps `deviceId`, `day`, and `BoundStatement` scoped locally within the method:

```java
BoundStatement statement = findByDeviceAndDay.bind(
        deviceId, eventDay, limit);
ResultSet rows = session.execute(statement);
```

Do not share a single mutable builder across threads and swap parameters per request without proper synchronization. Likewise, never share a paging state cursor between two clients or two different queries.

## 8. Lifecycle of CqlSession: Who Creates It, Who Closes It?

A Spring bean typically follows this lifecycle:

```mermaid
flowchart LR
    A["ApplicationContext starts"] --> B["Create CqlSession bean"]
    B --> C["Inject into dependent beans"]
    C --> D["Serve many requests"]
    D --> E["ApplicationContext shutdown"]
    E --> F["Spring destroys bean / closes session"]
```

Key points:

- The `CqlSession` bean is typically long-lived for the entire application.
- Services/Repositories receiving the session **do not own** closing it.
- When the Spring context stops, the Spring-managed session bean's resources should be released according to your configuration's lifecycle.
- Never close the session after a single task, because other components may actively depend on it.

### Anti-Pattern: Closing an Injected Bean

```java
// Do NOT do this with a Spring-managed CqlSession:
public void deleteSomething(UUID id) {
    try {
        session.execute(preparedDelete.bind(id));
    } finally {
        session.close(); // Breaks all other requests sharing the session.
    }
}
```

After `close()`, subsequent queries sent through that session can fail; failures ripple across many components, not just the currently running request.

### When Is try-with-resources Appropriate?

If a standalone program **creates** a session for an independent job and **does not register it for Spring management**, `try (CqlSession session = ...)` makes sense because the owner knows the exact resource lifetime.

However, when a session is injected by Spring from the application context, **never wrap it in `try-with-resources` inside a service method**. Closing resources belongs to the container on application shutdown.

## 9. When Should You Manually Define a CqlSession Bean?

Some cases require settings that cannot be expressed through standard properties—for instance, custom authentication/TLS mechanisms or specialized driver options. In those cases, you can use extension points provided by Spring Boot or declare a bean manually **with clear intent**.

Example of a standalone configuration, not run alongside another auto-configured `CqlSession` bean:

```java
import java.net.InetSocketAddress;

import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomCassandraSessionConfig {

    @Bean(destroyMethod = "close")
    public CqlSession cqlSession() {
        return CqlSession.builder()
                .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .withKeyspace(CqlIdentifier.fromCql("learning_app"))
                .build();
    }
}
```

This example **illustrates ownership**: Spring creates one bean and invokes the close method when destroying the bean. It omits TLS/credentials, retries/timeouts, observability, secret management, and other production requirements.

**Do not copy this manual configuration verbatim into a project already using auto-configuration without checking back-off conditions and bean wiring.** Defining your own bean can suppress Boot's default session creation or cause competing connection configurations.

### Safe Customization Workflow

1. Identify why standard properties are insufficient.
2. Check extension points available in your Spring Boot/driver version; prefer customizing builders/options while retaining standard lifecycle if supported.
3. Establish **one primary bean** for the application's connection needs.
4. Ensure `SessionFactory`, `CqlTemplate`, `CassandraTemplate`, and repositories all wire to that same bean.
5. Configure shutdown cleanly so the session is never closed twice by independent owners.
6. Write integration tests proving CQL queries reach the right cluster/keyspace.

## 10. Multiple CqlSessions in One Application: Intentional Exceptions

Not every application has only one session. A system integrating **two independent Cassandra clusters** or two distinct security profiles may require multiple beans.

Such cases must be **explicitly routed**. Conceptual illustration:

```text
Primary cluster:
  @Qualifier("primaryCqlSession") CqlSession

Analytics cluster:
  @Qualifier("analyticsCqlSession") CqlSession

Each flow's repository/template must be wired to the matching infrastructure.
```

When multiple beans of the same type exist in the context, type-only injection becomes ambiguous. Use bean names/`@Qualifier` and separate repository/template configurations according to your Spring Data version's capabilities.

Do not create a dedicated `CqlSession` **per customer** merely because data is multi-tenant if everyone shares one cluster and connection policy. Session proliferation consumes resources and complicates operations; evaluate tenant keyspace design, security, quotas, and partition keys first.

### Be Careful Switching Keyspaces per Request

`CqlSession` has a default keyspace, and queries can use qualified table names when supported by the version/driver. Do not use:

```sql
-- Anti-pattern in a session shared across multiple requests:
USE tenant_a;
-- Then another request runs USE tenant_b;
```

as an arbitrary tenant-switching mechanism on a shared session. Mutating session-scoped keyspace state or relying on driver handling of `USE` can affect prepared statements, metadata, and concurrency safety; never treat it as per-HTTP-request context.

If multiple keyspaces are genuinely required, pick an explicit model: fully qualified table names in CQL where appropriate, intentionally separated session/template configurations, and tested security/tenant isolation rules. Likewise, entity mappings and repositories must match the tables/keyspaces they target.

## 11. Sharing a Session Does Not Mean Sharing Transactions or Cached Data

Two services sharing a session:

```text
OrderService
   |-- INSERT orders_by_id
   |
   |-- INSERT orders_by_customer_month
   |
   +-- both execute via the same CqlSession
```

Still require handling scenarios where:

- Writing to the first table succeeds while the second table times out.
- Replicas do not yet expose the data at the same consistency.
- Retrying an operation requires checking version/business logic.
- Denormalized data across tables needs reconciliation.

There is no property like “using the same session turns all writes into a rollbackable transaction.” CQL `BATCH` and LWTs have their own semantics and do not equate to arbitrary multi-table ACID transactions in RDBMSs.

Similarly, `CqlSession` is not an application-managed business data cache. The driver caches metadata and prepared statements, but it is not a place for the application to stash arbitrary user data expecting automatic consistency.

## 12. Consistency, Timeouts, Paging, and Prepared Statements

### 12.1. Consistency Levels Belong to Data Operations

Cassandra supports consistency levels such as `ONE`, `LOCAL_QUORUM`, and others. Your choice depends on replication, topology, latency, and business consistency requirements.

A session can carry default statement settings, and options can also be overridden per statement via driver capabilities.

Example on an individual statement:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

BoundStatement statement = findByDeviceAndDay
        .bind(deviceId, eventDay, 20)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

ResultSet rows = session.execute(statement);
```

This illustrates configuring **per-CQL-request**, without altering the shared session's configuration for all other services. When using `LOCAL_QUORUM`, cluster layout and datacenter replication must be designed compatibly.

**There is no “automatic strong consistency” simply because every query flows through one `CqlSession`.** Consistency is a property of individual operations combined with replica placement and concurrent writes.

### 12.2. Timeouts and Retries

The driver provides timeouts, retry policies, and statement idempotence flags. In production services:

1. Define timeouts aligned with SLAs.
2. Bound retry attempts.
3. Retry safely only when you understand operation semantics.
4. Monitor request timeouts and cases where the server may have applied an operation despite no response reaching the client.
5. Never create a new session on every timeout, as that spikes load and disrupts other requests.

In particular, counter operations or multi-step workflows may be **non-idempotent**; automatic retries must never be applied blindly.

### 12.3. Paging

The driver supports **paging** over query results. When reading large datasets:

- Configure appropriate result limits and page sizes.
- Handle paging state when UI cursors are needed.
- Never assume Cassandra has an efficient `OFFSET` to jump straight to a deep page.
- Never pass query A's paging state to query B or another tenant.

If a table is bucketed by day, a paging state for `(device_id, event_day)` **does not automatically carry over to another day**. Sharing a session does not change that rule.

### 12.4. Prepare Once, Bind Many Times

On hot paths:

```text
Startup or valid initialization step:
  CqlSession.prepare(CQL with ? markers)
                |
                v
        PreparedStatement (reused)
                |
     +----------+----------+
     |                     |
Request A               Request B
  bind(A)                 bind(B)
     |                     |
  execute(A)             execute(B)
```

This separates **query structure** from **per-request parameters**, cutting redundant work and letting the driver use prepared statements as intended.

**Precondition:** CQL schema must exist before preparing; after schema changes, understand the driver's metadata refresh and re-prepare mechanics. Never respond to prepare errors by repeatedly creating new sessions.

## 13. Readiness: Application Startup Does Not Guarantee Cassandra Is Ready

An application can construct its beans yet still fail business queries if:

- Contact points accept TCP connections, but the keyspace has not been created yet.
- Credentials lack permissions on the table.
- Schema migrations are incomplete or nodes have not reached schema agreement.
- The driver is still refreshing metadata after DDL.
- Only some nodes/replicas are up, failing the chosen consistency level.

Therefore, distinguish carefully:

| Signal | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `CqlSession` bean created | Application config completed that initialization step. | Every business query matches schema and permissions. |
| A `system.local` query succeeds | Queries can run over the current connection path. | Every replica of every partition is healthy. |
| Schema agreement reached within check scope | Checked nodes agree on the schema. | Backfills, index builds, and all services are compatible. |
| Representative query with valid partition key succeeds | That specific access path is working. | The entire workload meets latency or consistency targets. |

In Spring Boot apps with Actuator, Cassandra health checks can be used depending on auto-configuration and version. Even so, **health checks should stay lightweight**, avoiding large table scans or creating fresh prepared statements on every probe.

### Distinguishing Session Errors from Data Model Errors

- Failure to reach the cluster or datacenter/TLS errors typically point to **driver/session configuration**.
- Queries missing a partition key or filtering regular columns against CQL rules point to **schema/query design**.
- Valid queries that run slowly due to hot partitions, tombstones, or large payloads point to **workload/data modeling**.
- Mismatched column names in entities or wrong conversions point to **Spring Data mapping**, not the number of sessions.

Never treat reinitializing `CqlSession` as a default remedy for every kind of error.

## 14. Testing Session Sharing

### 14.1. Verifying Spring Creates the Expected Bean

If the project expects **only one** `CqlSession`, you can write a Spring context integration test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.datastax.oss.driver.api.core.CqlSession;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest
class CassandraSessionWiringTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void onlyOneManagedCqlSessionBean() {
        assertEquals(1,
                context.getBeansOfType(CqlSession.class).size());
    }
}
```

This test verifies the **number of `CqlSession` beans in the context**, which alone does not prove every template is wired to that bean or that every node is healthy. If your architecture intentionally defines multiple sessions, adjust the check by bean names/qualifiers rather than asserting a count of 1.

### 14.2. Integration Tests Using the Same Data

An integration test can:

1. Create a test schema in an isolated keyspace.
2. Write an event via prepared CQL using the injected `CqlSession`.
3. Read it back via `CqlTemplate` or `CassandraTemplate` configured on the same connection path.
4. Verify the partition key and returned data match.
5. Confirm `CqlTemplate` and repositories are not silently reading from a different keyspace.

Such cross-API checks are more informative than merely counting beans because they verify **end-to-end behavior across data-access layers**, including schema, permissions, and mapping.

### 14.3. Concurrency Tests

Send multiple concurrent requests to `DeviceEventReader.latest(...)` with distinct `deviceId` and `eventDay` inputs:

- Each request receives data strictly matching the key it passed.
- No mutable parameter fields on singleton beans are overwritten.
- No service accidentally calls `close()` on the shared session.
- Results and latency behave normally as load increases.

In load tests, also watch driver metrics, connection counts, request timeouts, p95/p99 latency, and load distribution across nodes. Never infer performance simply from code sharing one bean.

## 15. Common Pitfalls When Sharing CqlSession

| Symptom | Cause to Investigate | Resolution |
| --- | --- | --- |
| One service works, another fails saying session is closed | Application code called `close()` on an injected bean. | Find where session is closed; let Spring manage shutdown. |
| Connections/sessions spike as traffic rises | Calling `CqlSession.builder().build()` per request/job. | Reuse the long-lived bean; monitor driver resources. |
| CqlTemplate reads from a different keyspace than repository | Duplicate or inconsistent bean/template/session configs. | Inspect bean graph, qualifiers, keyspace, and table names. |
| Startup fails during CQL prepare | Table not yet created or schema not ready. | Run migrations/schema gates before starting service; check CQL. |
| App cannot connect to Cassandra | Wrong contact point, local datacenter, network, TLS, or credentials. | Verify driver config and cluster health. |
| Multiple CqlSession beans cause ambiguous injection | Multiple beans of same type without explicit routing. | Use `@Qualifier`/separated configs or consolidate to one bean. |
| Tenant A's data appears in tenant B's request | Mutable request/keyspace state or missing tenant key. | Never mutate session state per request; always bind tenant key. |
| Intermittent `unknown column` after deploy | DDL/schema agreement/driver metadata not yet ready. | Coordinate migrations and schema checks before rollout. |
| Queries slow despite using one session | Large/hot partitions, tombstones, or suboptimal paging/consistency. | Analyze CQL and workload; do not spawn more sessions to fix it. |
| Retries cause duplicate side effects | Unclassified idempotency of CQL operations. | Design operation-specific retries for writes/counters/workflows. |

### Suggested Diagnostic Sequence

1. **Check ownership:** which bean creates and closes `CqlSession`?
2. **Check session count:** are multiple instances or duplicate configs present accidentally?
3. **Check connection config:** contact points, local datacenter, keyspace, TLS, and credentials.
4. **Check access paths:** do `CqlTemplate`, `CassandraTemplate`, repositories, and direct driver calls target the same cluster/keyspace?
5. **Check CQL statements:** partition key, clustering key, data types, and permissions.
6. **Check concurrency:** which parameters live on singletons vs. per-request scope?
7. **Check operations:** timeouts, pools, throughput, consistency, and per-node latency.

If an issue affects only one specific query while others stay healthy, start from **CQL and schema** before suspecting `CqlSession`.

## 16. Practice Exercises

**Exercise 1 — Per-request session.** A controller creates a `CqlSession` on every call and closes it when returning the response. What is wrong with this?

**Hint:** Repeated topology discovery, connection-pool initialization, and resource teardown overhead, plus risk of diverging from shared session configuration. Inject the Spring-managed bean and reuse it.

**Exercise 2 — Multiple abstractions.** Service A uses `CqlTemplate`, service B uses `CassandraTemplate`, and service C uses `CqlSession`. Must they create three separate connections/sessions?

**Hint:** No. These APIs can all share the Spring-configured session infrastructure; they differ mainly in abstraction and mapping level.

**Exercise 3 — Closing the session.** A method receives an injected `CqlSession` and calls `session.close()` in `finally`. What is the consequence?

**Hint:** Other services sharing that same bean can fail because the session is closed. Never close Spring-owned resources inside handlers.

**Exercise 4 — Prepared statements.** Why keep a `PreparedStatement` for reuse while creating a new `BoundStatement` per request?

**Hint:** The prepared statement represents the shared CQL query; the bound statement carries one execution's parameter values, preventing data mix-ups across requests.

**Exercise 5 — Tenant switching.** An app uses a shared session and runs `USE tenant_keyspace` based on the HTTP request. Is this a clean tenant isolation mechanism?

**Hint:** No. You need deliberate keyspace/schema modeling, bean wiring, and access controls; never rely on session state being mutated arbitrarily across concurrent requests.

**Exercise 6 — Same session, two tables.** Creating an order performs two writes to `orders_by_id` and `orders_by_customer_month` through the same `CqlSession`. If the second write fails, does the first automatically roll back?

**Hint:** No. Sharing a session does not create a multi-table ACID transaction; denormalized tables require retry/idempotency and reconciliation.

**Exercise 7 — Querying the wrong partition.** A table has partition key `(device_id, event_day)`. Does using a shared session and `LOCAL_QUORUM` enable efficient reads with `device_id` alone?

**Hint:** No. You need the full partition key or another data view; consistency and session sharing do not alter CQL rules.

## Summary

In a Spring Data Cassandra application, **`CqlSession` is a driver resource whose lifecycle should be shared and managed by Spring**. `CqlTemplate`, `CassandraTemplate`, repositories, and services needing direct driver access can all share the same connection infrastructure instead of creating/closing sessions independently. A shared session enables connection, metadata, and prepared statement reuse, while **mutable per-request state must never be shared**.

Implementation rule: **centralize configuration → inject session/template → prepare sensibly → bind per request → never close the session in services → let the container shut down resources**. Sharing a session does not alter Cassandra's distributed nature: partition key design, consistency, paging, retries, and performance still depend on your CQL schema and business requirements.
