# Spring Boot starters for synchronous and reactive Cassandra access

When developing a **Spring Data Cassandra** application, the first choice is how to connect to and access **Apache Cassandra**: calling it in a **synchronous/blocking** style or a **reactive/nonblocking** style. Spring Boot provides starters to manage libraries, create connection beans, configure Spring Data, and integrate repositories/templates. Choosing the right starter lets you focus on entity mapping, query-driven table design, CQL, partition keys, consistency, paging, and distributed system performance rather than manually wiring the entire connection infrastructure.

This article belongs to the **Connection Configuration** chapter. The content uses configuration conventions and starter names common to **Spring Boot 3.x / compatible Spring Data Cassandra**. Other Spring Boot versions may change property namespaces, dependencies, or APIs; check the documentation for your actual version before applying verbatim.

## 1. What a starter can and cannot do

A **Spring Boot starter** is a curated set of dependencies designed to work together, plus Spring Boot's auto-configuration mechanism. After adding a starter and providing Cassandra configuration, the application can typically receive data access layer beans via dependency injection.

| Role | Responsibility |
| --- | --- |
| Spring Boot starter | Pulls compatible libraries onto the classpath and enables conditional auto-configuration |
| Java Driver for Apache Cassandra | Connects to the cluster, authenticates, sends CQL, routes to replicas, and manages connection pools, timeouts, and retries |
| Spring Data Cassandra | Maps Java objects to tables, repositories, and templates |
| Application | Defines schemas, partition keys, CQL queries, paging limits, and appropriate consistency policies |

A starter **does not create a Cassandra cluster**, does not guarantee that the keyspace already exists, and does not turn a query missing a partition key into an efficient query. Nor does it turn Cassandra into a relational database: table design generally starts from **the queries the application needs to execute**, not from a JOIN model.

## 2. Two starters: synchronous and reactive

In Spring Boot 3.x releases, the two commonly used starters are:

| Need | Maven artifact | Primary APIs | Result types |
| --- | --- | --- | --- |
| **Synchronous** access | `spring-boot-starter-data-cassandra` | `CassandraRepository`, `CassandraTemplate`, `CassandraOperations` | Objects, `List<T>`, `Optional<T>`, … |
| **Reactive** access | `spring-boot-starter-data-cassandra-reactive` | `ReactiveCassandraRepository`, `ReactiveCassandraTemplate`, `ReactiveCassandraOperations` | `Mono<T>`, `Flux<T>` |

**Synchronous (blocking):** when calling a repository or `CassandraTemplate`, the calling thread typically waits for the I/O operation to complete before continuing. This model fits Spring MVC applications, batch jobs, or straightforward sequential business logic.

**Reactive:** the API returns `Mono` or `Flux`, building an asynchronous processing pipeline based on the nonblocking capabilities of the driver and Reactor. It fits systems that already use WebFlux or need to coordinate many nonblocking I/O operations at high concurrency.

**There is no rule that "reactive is always faster."** For a single query, latency still depends primarily on partition design, network connectivity, replicas, consistency level, and result size. Reactive can improve thread utilization under high concurrent load, but it increases the requirements for managing backpressure and asynchronous processing chains.

Both starters work with the **same Cassandra data**, not two different storage protocols. If a project genuinely needs both APIs, they can be configured to coexist depending on version capabilities; however, you should pick one primary model and avoid accidentally calling a blocking repository on a reactive processing thread.

## 3. Adding dependencies with Maven or Gradle

Maven example for a **synchronous** application with Spring Boot managing dependency versions:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
~~~

If the application uses **reactive**, choose the corresponding starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra-reactive</artifactId>
</dependency>
~~~

Gradle Groovy DSL example:

~~~groovy
// Choose one of the two based on your primary data access model.
implementation 'org.springframework.boot:spring-boot-starter-data-cassandra'
// Or:
// implementation 'org.springframework.boot:spring-boot-starter-data-cassandra-reactive'
~~~

If building a REST API, `spring-boot-starter-web` usually pairs with the synchronous MVC model; `spring-boot-starter-webflux` usually pairs with the reactive model. WebFlux is not mandatory just to use a `ReactiveCassandraRepository` in the service layer; conversely, adding WebFlux alone **does not make** `CassandraRepository` nonblocking.

In a project whose dependencies are managed by Spring Boot, avoid manually pinning incompatible versions for Spring Data, the Cassandra driver, or Reactor without a clear reason. If you encounter `ClassNotFoundException` or `NoSuchMethodError` after adding a starter, inspect version conflicts in the dependency tree before modifying query logic.

## 4. Preparing Cassandra and the keyspace

Before running the application, you need a running Cassandra cluster, an accessible CQL port, the correct **datacenter name**, and a keyspace that the application is permitted to use.

Example using a single-datacenter Cassandra setup for a **learning environment**: assume the actual datacenter is named `datacenter1`. Create the keyspace and table using `cqlsh` or an equivalent administration tool:

~~~sql
CREATE KEYSPACE IF NOT EXISTS training_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 1
};

CREATE TABLE IF NOT EXISTS training_ks.events_by_tenant_day (
    tenant_id   uuid,
    event_day   date,
    occurred_at timestamp,
    event_id    uuid,
    description text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
~~~

The example chooses **RF = 1 only for a learning cluster**; production systems must choose replication appropriate for the number of nodes, datacenters, fault tolerance, and operational requirements. Do not assume the datacenter name is `datacenter1`: check the cluster's actual configuration and update it in both CQL and Spring Boot.

In the table above, `(tenant_id, event_day)` is the **composite partition key**; `occurred_at` and `event_id` are clustering columns. One tenant on one day is a single partition; another day goes into a different partition. This is a shared example we can use to compare synchronous and reactive access.

If the keyspace does not exist yet, the application does not necessarily have to create it on startup. In production, manage schemas through a controlled deployment/migration process, with application privileges scoped to its functional needs.

## 5. Configuring the Spring Boot connection

Example `application.yml` for **Spring Boot 3.x** and a local CQL cluster:

~~~yaml
spring:
  cassandra:
    contact-points: 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: training_ks
    schema-action: none
~~~

Explanation of each property:

| Property | Meaning and verification |
| --- | --- |
| `spring.cassandra.contact-points` | Addresses of the seed/contact point nodes the driver can connect to at startup |
| `spring.cassandra.port` | CQL port of the contact points, typically `9042` if the cluster uses default settings |
| `spring.cassandra.local-datacenter` | The application's datacenter; must match the **actual datacenter name** seen by the driver |
| `spring.cassandra.keyspace-name` | Default keyspace for mapping and CQL statements without an explicit keyspace |
| `spring.cassandra.schema-action` | Controls how Spring Data manages the schema; `none` prevents the application from modifying the schema at startup |

**Version compatibility note:** the example above uses the `spring.cassandra.*` namespace from Spring Boot 3.x. Some older projects use `spring.data.cassandra.*`; do not mix configuration properties across versions. Check your running Spring Boot version and its corresponding configuration metadata.

In networked/containerized environments, `127.0.0.1` refers to the address inside the **application's process/container**. If Cassandra runs in another container or host, use a hostname/IP resolvable from **where the application actually runs**; `localhost` inside the application container does not automatically point to the Cassandra container.

### Authentication with secrets and encrypted connections

If the cluster requires a username/password, provide them via environment variables or a secret manager instead of hardcoding sensitive values in source code:

~~~yaml
spring:
  cassandra:
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
~~~

In the example, `CASSANDRA_USERNAME` and `CASSANDRA_PASSWORD` are environment variable names that must be supplied when running the application. Never commit real credentials to Git, logs, or documentation.

For cloud Cassandra or clusters requiring TLS/mTLS, certificate trust, a secure connect bundle, proxies, or custom authentication mechanisms, follow the **provider's guide and the running driver version's documentation**. Configuring only `contact-points` and `port` is not sufficient for every managed Cassandra service. Do not disable certificate verification to work around connection errors in production.

## 6. What does auto-configuration create?

When Spring Boot detects the starter, valid configuration, and matching classpath conditions, auto-configuration can provide:

~~~text
application.yml / environment / secrets
                 |
                 v
         Spring Boot auto-config
                 |
                 v
            CqlSession (driver)
                 |
          +------+------+
          |             |
          v             v
   CassandraTemplate   ReactiveCassandraTemplate
   CassandraRepository ReactiveCassandraRepository
          |             |
          +------+------+
                 v
       Cassandra cluster / replicas
~~~

This is a **conceptual** diagram—it does not mean both templates and both repositories are always created together in every application. The actual beans created depend on the starter, repository scan configuration, Spring Data version, and any custom beans provided by the project.

**Driver session:** the Java Driver's `CqlSession` manages communication with the cluster and can execute both synchronous and asynchronous queries. Reuse the Spring-managed session; never create a new session per HTTP request.

**Template:** `CassandraTemplate` and `ReactiveCassandraTemplate` provide a Spring Data operation layer that supports custom queries. They are used when repository methods cannot conveniently express the CQL logic.

**Repository:** Spring Data generates implementations from properly declared interfaces, enabling clean CRUD and structured queries. Even when using repositories, query conditions must still obey Cassandra's **partition/clustering key rules**.

In most projects with a standard package layout under `@SpringBootApplication`, Boot can automatically discover components and repositories. If entities/repositories live in packages outside the default scan scope, configure scanning explicitly according to your version; avoid mechanically adding annotations to enable repositories when auto-configuration already handles it properly.

## 7. Shared entity mapping for both access styles

To illustrate both starters, we use a single entity matching the `training_ks.events_by_tenant_day` table created earlier.

~~~java
@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_day",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "occurred_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructor, getters/setters, equals/hashCode matching the mapping.
}

@Table("events_by_tenant_day")
public class EventRow {

    @PrimaryKey
    private EventKey key;

    @Column("description")
    private String description;

    // Constructor and accessors matching the mapping.
}
~~~

Imports are omitted to focus on structure: `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@PrimaryKey`, `@Table`, and `@Column` belong to Spring Data Cassandra; `PrimaryKeyType` and `Ordering` belong to CQL support. A real entity needs constructors/accessors and key values compatible with the mapping mechanism of the version in use.

Key takeaway: **both `tenant_id` and `event_day` together form the partition key**. If a query filters only by `event_day` or only by `description`, even if the repository method looks valid in Java, Cassandra may reject the query or require very expensive filtering.

## 8. Synchronous access with CassandraRepository and CassandraTemplate

When choosing `spring-boot-starter-data-cassandra`, the repository returns synchronous Java result types.

~~~java
public interface SyncEventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 LIMIT 50")
    List<EventRow> recentForDay(UUID tenantId, LocalDate day);
}
~~~

Service example:

~~~java
@Service
public class SyncEventService {
    private final SyncEventRepository repository;

    public SyncEventService(SyncEventRepository repository) {
        this.repository = repository;
    }

    public List<EventRow> recent(UUID tenantId, LocalDate day) {
        return repository.recentForDay(tenantId, day);
    }
}
~~~

When `recent(...)` is called, the current thread waits for the query result to complete. This is straightforward in MVC applications, but under heavy load you must bound concurrent requests, connection pool size, and timeouts.

For full-key operations, you can use `CassandraTemplate`:

~~~java
@Service
public class SyncEventLookup {
    private final CassandraTemplate template;

    public SyncEventLookup(CassandraTemplate template) {
        this.template = template;
    }

    public EventRow find(EventKey key) {
        return template.selectOneById(key, EventRow.class);
    }
}
~~~

The template example demonstrates reading by the full primary key. If you need more complex CQL query logic, build queries with a **complete partition key condition** and use the appropriate query/template API; do not assume Spring will automatically route arbitrary filter queries to the right partition.

## 9. Reactive access with ReactiveCassandraRepository and ReactiveCassandraTemplate

When choosing `spring-boot-starter-data-cassandra-reactive`, the repository returns `Mono` or `Flux` so the processing pipeline continues in the Reactor model:

~~~java
public interface ReactiveEventRepository
        extends ReactiveCassandraRepository<EventRow, EventKey> {

    @Query("SELECT * FROM events_by_tenant_day " +
           "WHERE tenant_id = ?0 AND event_day = ?1 LIMIT 50")
    Flux<EventRow> recentForDay(UUID tenantId, LocalDate day);
}
~~~

The service can transform data without blocking a thread waiting on the query:

~~~java
@Service
public class ReactiveEventService {
    private final ReactiveEventRepository repository;

    public ReactiveEventService(ReactiveEventRepository repository) {
        this.repository = repository;
    }

    public Flux<EventRow> recent(UUID tenantId, LocalDate day) {
        return repository.recentForDay(tenantId, day)
                .filter(row -> row.getDescription() != null);
    }
}
~~~

The example assumes the entity has a `getDescription()` getter. `Flux` represents a stream of results, while `Mono` represents at most one element. When subscribed to properly (for example via a WebFlux pipeline), the query and downstream processing proceed with reactive semantics.

Equivalent example with the template:

~~~java
@Service
public class ReactiveEventLookup {
    private final ReactiveCassandraTemplate template;

    public ReactiveEventLookup(ReactiveCassandraTemplate template) {
        this.template = template;
    }

    public Mono<EventRow> find(EventKey key) {
        return template.selectOneById(key, EventRow.class);
    }
}
~~~

In a WebFlux handler, **return the Publisher to the framework** rather than calling `subscribe()` manually and losing track of lifecycle, errors, and results. Avoid calling `block()`/`blockFirst()` on an event-loop thread; likewise, wrapping a synchronous repository call with `Mono.just(repository.find...)` **does not make the I/O nonblocking**. Offloading a blocking call onto a scheduler can serve as a compatibility measure in some cases, but it is not equivalent to a true reactive driver.

Reactive streams propagate backpressure signals, but backpressure **does not eliminate** the cost of reading large partitions, tombstones, CQL queries missing keys, or excessive result pages. Total work, concurrency, and response size still need to be bounded by design.

## 10. Comparing the processing flow of an HTTP request

~~~text
Synchronous:
HTTP request -> MVC thread -> CassandraRepository
             -> driver sends CQL -> waits for result
             -> returns List/EventRow -> HTTP response

Reactive:
HTTP request -> WebFlux handler -> ReactiveCassandraRepository
             -> Mono/Flux -> driver sends nonblocking CQL
             -> data flows through pipeline -> HTTP response
~~~

| Criterion | Synchronous | Reactive |
| --- | --- | --- |
| How services are written | Methods return values directly | Methods return `Mono`/`Flux` |
| Thread while waiting for I/O | Typically occupied waiting | Can serve other work while I/O is pending |
| Debugging difficulty | Easy to trace sequential call stacks | Requires understanding Publisher chains and error signals |
| Paging | Navigates pages/results via driver or Spring Data APIs | Navigates result streams and paging via reactive APIs |
| Data constraints | Still requires partition keys and result limits | Still requires partition keys and result limits |
| Best suited for | Spring MVC, batch, or sequential business logic | WebFlux, many async I/O operations, high concurrency |

Choose a model based on the **entire call chain**. If controllers and services are executing many blocking JPA/JDBC calls, switching only the Cassandra repository to reactive does not automatically make the system nonblocking. Conversely, if the API already uses WebFlux, avoid letting synchronous Cassandra operations block the event loop.

## 11. Connection pool, timeout, retry, and consistency

Configuring `contact-points` is enough for a demo, but not enough for operational readiness. The Cassandra driver manages node connections, discovery/topology, request timeouts, retries, and other options. Advanced options are typically provided via driver configuration and/or Spring Boot customizers, depending on the version.

Decisions to determine based on your workload:

| Configuration area | Problem addressed | Notes |
| --- | --- | --- |
| Contact points and local datacenter | Connection initialization, routing | A wrong `local-datacenter` can prevent the session from initializing |
| Authentication and TLS | Secure cluster access | Accounts/secrets/certificates must match the environment |
| Request timeout | Wait time for CQL operations | Too short causes false failures; too long holds requests open |
| Pool/concurrency | Controlling connections and concurrent requests | Do not raise indefinitely; measure p95/p99 and node capacity |
| Retry policy | Handling certain transient errors | Only retry when you understand idempotency, load, and duplicate impact |
| Consistency level | Number of replicas required to acknowledge reads/writes | Depends on RF, datacenters, and SLA |

**Replication factor (RF)** is the target number of replicas for a partition in a datacenter; **consistency level (CL)** is the acknowledgment requirement of an operation. For example, in production with RF = 3 in one datacenter, `LOCAL_QUORUM` requires responses from a majority of local replicas (2 out of 3); `ONE` requires fewer responses. Do not set `ALL` just for "safety" while ignoring availability trade-offs. Specific CL choices must be based on read/write requirements, fault tolerance, and Cassandra's consistency model.

For write operations that may be retried, design a **stable primary key** to avoid unintentionally creating new logical rows. However, Cassandra uses timestamps and last-write-wins in typical cases; retries cannot be equated with linearizable ACID transactions.

The examples in this article do not pin specific timeout/pool custom properties because **Java Driver property names and Spring Boot integration hooks change across versions**. When implementing, consult the documentation for your exact Java Driver version and verify that settings actually take effect; avoid putting unrecognized YAML keys into production.

## 12. How do paging and query design affect connections?

Neither synchronous nor reactive repositories can fix a CQL query that lacks a partition key. For the example table, an efficient query typically looks like:

~~~sql
SELECT occurred_at, event_id, description
FROM training_ks.events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT 50;
~~~

It clearly targets a single partition for one tenant/day. Conversely, finding all events with the same `description` without knowing the tenant/day does not fit this table. Using `ALLOW FILTERING` "just to make it run" can force the system to read and filter excessive data, producing slow requests regardless of whether reactive is enabled.

**Cassandra paging** relies primarily on the driver's paging state, not cheap random-access offsets as in some relational databases. Three points to keep in mind:

1. `LIMIT 50` caps the total number of rows returned by the illustrative query, while fetch/page size controls how the driver retrieves data in batches.
2. The paging state is tied to the query and parameters used; you cannot change the keyspace, conditions, or sort order and arbitrarily reuse it.
3. Results undergoing concurrent writes/deletes are not necessarily an immutable snapshot across multiple page fetches; reactive `Flux` does not guarantee that either.

For multi-day history, each `event_day` is a separate partition. The application must determine which buckets to read, bound the number of partitions, merge ordering, and manage continuation state; do not assume an offset-based `PageRequest` will handle this safely and quickly.

## 13. Common configuration errors and how to diagnose them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Application fails to connect to contact point | Cassandra is not running, wrong DNS/port, or network unreachable | Test the CQL endpoint from the **machine/container running the application** |
| `local-datacenter` mismatch or no nodes recognized | Configured datacenter differs from cluster name | Check the datacenter name reported by the driver/cluster |
| `Unauthorized` / authentication error | Wrong credentials, missing keyspace/table permissions | Check secrets, policies, and CQL permissions |
| TLS/handshake error | Truststore/certificate/hostname mismatch | Inspect certificates and encrypted connection configuration |
| `Keyspace ... does not exist` | Keyspace not created or wrong name | Verify keyspace existence and `keyspace-name` setting |
| Column name / data type mapping error | Entity does not match CQL schema | Verify table name, column names, primary key, and Java/CQL types |
| Repository bean not created | Package outside scan scope, missing starter/auto-config conditions | Inspect dependencies, component scan, and auto-configuration |
| `NoSuchMethodError` in driver/Spring Data | Incompatible dependency versions | Inspect dependency tree/BOM and starters |
| Query runs but is slow | Large partition, tombstones, many buckets, CL, or high node load | Inspect CQL, partition size, metrics, and p95/p99 latency |
| Reactive endpoint does not improve concurrency | `block()` or blocking library in the chain | Inspect end-to-end execution flow, threads, and Reactor operators |

To distinguish **connection errors** from **query design issues**, check in order: cluster reachable from where the app runs → authentication/TLS → local DC and keyspace → startup/mapping → CQL by partition key → latency, timeouts, and metrics. Do not keep raising timeouts to mask data-scanning queries.

## 14. Starter selection scenarios

**Scenario A — Spring MVC managing order history.** The application serves moderate traffic, services are mostly sequential, and other libraries are also blocking. Choosing `spring-boot-starter-data-cassandra`, `CassandraRepository`, and `CassandraTemplate` is usually simpler to develop and operate.

**Scenario B — WebFlux streaming events to many clients.** The API already uses Reactor/WebFlux, queries by tenant and day, and aims not to hold threads while waiting on Cassandra I/O. Choose `spring-boot-starter-data-cassandra-reactive`, `ReactiveCassandraRepository`, and `ReactiveCassandraTemplate`; bound concurrency, row counts, paging, and processing pipelines.

**Scenario C — The team only wants to swap starters to stop timeout errors.** If the same CQL is reading a huge partition or scanning across many partitions, switching to reactive will not fix the root cause. First re-evaluate the partition key, query scope, data/tombstones, paging, CL, and replica health.

### Self-check

**Question 1.** An application uses Spring MVC and wants to call a repository and receive `List<EventRow>` directly. Which starter is appropriate?

**Answer:** `spring-boot-starter-data-cassandra` with a synchronous `CassandraRepository`.

**Question 2.** A WebFlux service needs to return a stream of events without blocking I/O while waiting for Cassandra. Which API is appropriate?

**Answer:** `ReactiveCassandraRepository`/`ReactiveCassandraTemplate` returning `Flux` or `Mono` within a reactive pipeline.

**Question 3.** Why can declaring `spring.cassandra.local-datacenter: datacenter1` fail even when port 9042 is open?

**Answer:** The actual cluster may use a different datacenter name; the driver needs a datacenter configuration that matches the topology.

**Question 4.** If you already use a reactive repository, can you query all events by `description` on `events_by_tenant_day` while omitting `tenant_id` and `event_day`?

**Answer:** Not by default. Partition key routing and CQL execution cost do not change just because the Java API becomes reactive.

**Question 5.** What does setting `schema-action: none` mean?

**Answer:** It tells Spring Data not to automatically create or modify the schema at startup; operators must prepare the keyspace and tables at the correct schema version.

---

**Remember:** use the synchronous starter when you want sequential code and direct return values; use the reactive starter when your application flow and concurrency needs align with `Mono`/`Flux`. Both share the same foundational requirements: a ready Cassandra cluster, accurate `local-datacenter`/keyspace settings, environment-appropriate credentials and TLS, entity mapping matching CQL, partition-key-based queries, bounded paging, and consistency/timeouts measured under real workloads.
