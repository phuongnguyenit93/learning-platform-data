# CqlSession and connection resource lifecycle

When a Spring application accesses Apache Cassandra, **`CqlSession`** is the Java Driver's central object used to send CQL, receive results, and manage connection resources to the cluster. In **Spring Data Cassandra**, `CassandraRepository` and `CassandraTemplate` operate on top of this connection infrastructure. Understanding `CqlSession` helps you configure the cluster properly, share resources safely, troubleshoot connection issues, and shut down the application without leaking sockets or threads.

This lesson belongs to the **Connection Configuration** chapter of the **`SPRING_DATA_CASSANDRA`** module. The learning context is accessing Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL; query-driven table design, partition keys, consistency levels, and paging still determine most performance at the distributed data layer. Good session configuration must support those characteristics accurately.

**Objectives after this lesson:**

1. Distinguish `CqlSession` from a TCP connection, a CQL query, and a Spring repository.
2. Understand the lifecycle phases: **initialization → cluster discovery → shared usage → shutdown → close**.
3. Configure Spring Boot or declare a `CqlSession` bean manually, and identify who owns the responsibility for closing it.
4. Use prepared statements, token-aware routing, paging, and consistency levels without creating a session per request.
5. Recognize configuration errors involving datacenter, keyspace, timeouts, overload, and prematurely closed resources.

## 1. What is `CqlSession`?

`CqlSession` belongs to the Java Driver 4.x for Cassandra, typically accessed through classes in the `com.datastax.oss.driver.api.core` package. It is **a logical communication hub with the cluster**, not synonymous with a single socket.

Once built, a session coordinates responsibilities such as:

- Using **contact points** to bootstrap node discovery and read topology metadata.
- Tracking which nodes are available; using the **load-balancing policy** and token/replica metadata to choose where to send requests.
- Managing network connections to nodes according to driver configuration, executing CQL synchronously or asynchronously.
- Using keyspace, data type, codec, and metadata information to encode values and decode results.
- Applying timeouts, retry policies, consistency levels, and execution profiles according to each operation's configuration.
- Closing resources created by the session/driver itself at the end of its lifecycle.

Meanwhile, **Spring Data Cassandra** adds mapping between Java entities and CQL tables, translating repository/template operations into driver statements. It **does not change** how Cassandra hashes partition keys into tokens, chooses replicas, or reclaims tombstones.

| Component | Role | Appropriate lifecycle |
| --- | --- | --- |
| `CqlSession` | Logical connection hub to a cluster, managing the driver and resource pools | Typically **one shared bean** per cluster connection in the Spring context |
| Underlying TCP connections | Transmit requests/responses to nodes as decided by the driver | Created, reused, and replaced automatically by the driver as needed |
| `PreparedStatement` | Represents a prepared CQL statement and parameter metadata | Prepared once, reused across many matching requests |
| `BoundStatement` | Statement bound with concrete values and per-request options | Created per operation; does not replace `CqlSession` |
| `CassandraTemplate` | Data-access API providing mapping and CQL querying | Spring bean reusing the connection infrastructure |
| `CassandraRepository` | Repository abstraction based on entity and key | Spring bean reusing the connection infrastructure |

**Practical consequence:** creating a `CqlSession` incurs the cost of establishing connections, reading metadata, initializing I/O resources, and discovering nodes. Opening a session per API request wastes time while rapidly multiplying sockets, threads, and coordination overhead. `CqlSession` is designed to be **shared across multiple threads**.

## 2. Diagram of the path from Spring to replicas

```mermaid
flowchart TD
    A["HTTP / batch / message consumer"] --> B["Spring application service"]
    B --> C["CassandraRepository / CassandraTemplate"]
    B --> D["CqlSession for direct CQL"]
    C --> E["Spring Data mapping and Cassandra infrastructure"]
    E --> D
    D --> F["Java Driver: metadata, routing, retry, pooling"]
    F --> G["Selected coordinator"]
    G --> H["Partition replicas by token and RF"]
    H --> G
    G --> F
    F --> D
```

**A contact point is not a single node that must handle every request.** It is merely an address enabling the driver to establish initial contact with the cluster. After discovering the topology, the driver can pick an appropriate node per query. With token-aware routing, being able to derive the routing key—usually from the **full partition key**—lets the driver prefer a replica of that partition.

Example table:

```sql
CREATE TABLE bookings_by_customer_day (
    customer_id uuid,
    booking_day date,
    created_at timestamp,
    booking_id uuid,
    status text,
    PRIMARY KEY ((customer_id, booking_day), created_at, booking_id)
) WITH CLUSTERING ORDER BY (created_at DESC, booking_id ASC);
```

Query matching the key:

```sql
SELECT created_at, booking_id, status
FROM bookings_by_customer_day
WHERE customer_id = 4a8be92e-4ad0-49c5-8eef-df547d2c5c3d
  AND booking_day = '2026-11-25'
LIMIT 30;
```

Here `(customer_id, booking_day)` identifies the partition. Clustering columns order rows within the partition. **The session transports and coordinates the statement**; proper partition design still rests with the schema and query author. If an application tries to fetch all bookings across all customers with a query lacking a proper partition key, opening more sessions will not fix that data modeling mistake.

## 3. Resource lifecycle: from startup to shutdown

A typical lifecycle in a Spring Boot application follows these stages:

```mermaid
stateDiagram-v2
    [*] --> Config: Read application.yml / env
    Config --> Build: Spring creates CqlSession bean
    Build --> Discover: Connect to contact points + discover topology
    Discover --> Ready: Session ready for queries
    Ready --> Ready: Repository / Template / execute
    Ready --> Shutdown: Spring context starts stopping
    Shutdown --> Closed: Close CqlSession + driver resources
    Closed --> [*]
```

### 3.1. Initialization

When building a session, the driver must know how to locate nodes, the **local datacenter** for routing policies, and authentication/TLS details if the cluster requires them. Connection setup can fail if:

- DNS/address/port is wrong, nodes are not running, or a firewall blocks the CQL port (commonly `9042`).
- The configured local datacenter does not match the topology seen by the driver.
- Username/password, TLS certificates, or security configuration are incorrect.
- The default keyspace does not exist yet, or the keyspace name is misspelled.
- Seed nodes are reachable, but information or network reachability to remaining nodes is insufficient.

**Creating a session at startup can take noticeable time** and depends on cluster health. Do not swallow startup errors and let the application report "ready" when it cannot serve Cassandra-dependent APIs.

### 3.2. During application runtime

Once the session is ready, multiple services and repositories can use **the same session** concurrently. The driver manages connection pools, node selection, and I/O resources automatically. Concurrent requests may use different underlying connections within that session.

An operation typically follows: create statement → bind parameters → set consistency/profile → `execute` or `executeAsync` → read results/paging state. Creating a new statement is very different from creating a new session: **statements may be created per request; the session should be reused**.

### 3.3. During application shutdown

The application should stop accepting new work according to its shutdown flow, give in-flight tasks a chance to complete within the allowed window, and then let **the Spring context close the session-managing bean**. Calling `close()` or `closeAsync()` on the session releases driver resources; once closed, no further queries may be submitted on that session.

Only call `close()` in code if that code **owns** the session and is responsible for its lifecycle. Never call `session.close()` in a per-request `finally` block or inside an arbitrary service when the session is a shared bean, because other requests still need it.

## 4. Configuring via Spring Boot: letting the container own the session

In a Spring Boot application with a Spring Data Cassandra starter, the standard approach is declaring configuration and **injecting the auto-configured `CqlSession`** wherever needed.

Maven dependency example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
```

Example `application.yml` for a **development cluster**, using Spring Boot 3.x `spring.cassandra.*` properties:

```yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1
    port: 9042
    local-datacenter: datacenter1
    keyspace-name: rental_demo
```

**Meaning of fields:**

| Setting | Meaning | Verification |
| --- | --- | --- |
| `contact-points` | Bootstrap addresses telling the driver how to contact the cluster | Reachable from the application runtime environment, not just the developer's laptop |
| `port` | CQL port of contact points | Matches `native_transport_port`/exposed port |
| `local-datacenter` | Datacenter the driver treats as local to prioritize routing | Matches the DC name published by the cluster, exact spelling |
| `keyspace-name` | Default keyspace for CQL statements omitting a keyspace name | Keyspace must exist before the application uses it |

The example above omits username and password because an illustrative local cluster may not require authentication. For a cluster with authentication enabled, retrieve secrets from a secret manager or environment variables:

```yaml
spring:
  cassandra:
    username: ${CASSANDRA_USERNAME}
    password: ${CASSANDRA_PASSWORD}
```

This credentials snippet **supplements** the contact points/port/datacenter/keyspace block above; it is not a standalone complete YAML file. In production, verify TLS, certificate validation, keyspace permissions, secret rotation, and driver settings for your exact version.

**Version note:** depending on the Spring Boot generation, property prefixes and names may differ (many older Boot projects use `spring.data.cassandra.*`). When upgrading, consult configuration metadata for **your exact Spring Boot version**; never copy both prefixes hoping both take effect.

### The keyspace must be prepared beforehand

A `CqlSession` configured with `keyspace-name` requires that keyspace to exist. Production applications normally create/migrate keyspaces and tables during a controlled deployment pipeline. Illustrative CQL for a **single-DC learning environment only**:

```sql
CREATE KEYSPACE IF NOT EXISTS rental_demo
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 1
};
```

In a single-node development setup, RF = 1 may suffice for testing. **Do not take RF = 1 as a production default**: replication factor, datacenters, and consistency level are deployment decisions grounded in topology and fault-tolerance requirements. Create the `bookings_by_customer_day` table in `rental_demo` before querying.

## 5. Bean injection: one shared session across services

Example of querying CQL directly from a service while reusing a prepared statement:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import jakarta.annotation.PostConstruct;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

@Service
public class BookingQueries {
    private final CqlSession session;
    private PreparedStatement byCustomerDay;

    public BookingQueries(CqlSession session) {
        this.session = session;
    }

    @PostConstruct
    void prepareQueries() {
        byCustomerDay = session.prepare("""
            SELECT created_at, booking_id, status
            FROM bookings_by_customer_day
            WHERE customer_id = ? AND booking_day = ?
            LIMIT 30
            """);
    }

    public List<String> latestStatuses(UUID customerId, LocalDate day) {
        BoundStatement statement = byCustomerDay.bind(customerId, day)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setPageSize(30);

        ResultSet result = session.execute(statement);
        List<String> statuses = new ArrayList<>();

        for (Row row : result) {
            statuses.add(row.getString("status"));
        }
        return statuses;
    }
}
```

This example targets Java with text blocks and a Spring stack using `jakarta.annotation.PostConstruct` (such as Spring Boot 3.x). Imports and APIs must match the driver dependency managed by Spring Boot.

**Responsibility breakdown:**

- Spring instantiates `BookingQueries` and injects the **shared `CqlSession` bean**, without creating a session inside the constructor.
- `@PostConstruct` prepares the query once after the bean is created. `PreparedStatement` can be reused across requests.
- `bind(customerId, day)` binds the **full partition key**, aligning the query with the data model and enabling token-aware routing.
- `LOCAL_QUORUM` is an **illustrative** consistency level; choose based on replication strategy/RF, multi-DC topology, and consistency goals.
- `setPageSize(30)` controls how many rows the driver fetches per page; `LIMIT 30` caps the total rows returned by the query—these are **two distinct concepts**.
- There is no `try-with-resources` or `close()` on `session` in the method because Spring manages the bean's lifecycle.

**Production refinement:** if you need to return ordered multi-column data, define a DTO instead of `List<String>`; the snippet above is intentionally minimal to highlight the session. Under heavy workloads, avoid iterating over all rows of an unbounded `ResultSet`: the synchronous iterator automatically fetches subsequent pages and can prolong requests. Use paging state provided by the driver or Spring Data to bound rows and pages per API call.

### Do `CassandraTemplate` and repositories need separate sessions?

No. When Spring Boot auto-configures Spring Data Cassandra, repositories and templates use the Cassandra infrastructure configured from the session in the application context. You can inject `CassandraTemplate` or a repository into a service **without opening a session yourself**:

```java
@Service
public class BookingService {
    private final CassandraTemplate cassandraTemplate;

    public BookingService(CassandraTemplate cassandraTemplate) {
        this.cassandraTemplate = cassandraTemplate;
    }

    // Use cassandraTemplate.select(...), insert(...), update(...)
    // following entity mapping and the table's partition key.
}
```

For this snippet to work, you need entity mapping matching the table and an import for `org.springframework.data.cassandra.core.CassandraTemplate`. Repositories/templates add entity-mapping benefits; raw CQL via `CqlSession` is useful for specialized queries or operations needing full statement-level control.

**Avoid duplication:** if Boot already creates a `CqlSession` and you create additional sessions inside individual repositories/services, the application ends up managing multiple unnecessary cluster connections/pools, complicating monitoring and shutdown.

## 6. When you need to declare a `CqlSession` bean manually

In applications not using auto-configuration, or needing deep driver-level customization, you can let Spring own the session via a `@Bean`. The following example is an **alternative** to auto-configuration and should not be copied alongside a Boot configuration that already defines another session bean:

```java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.net.InetSocketAddress;

@Configuration
class CassandraSessionConfiguration {

    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
                .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .withKeyspace(CqlIdentifier.fromCql("rental_demo"))
                .build();
    }
}
```

`destroyMethod = "close"` explicitly declares that Spring is responsible for calling the close method when the bean is destroyed. Some Spring versions can infer a bean's close method automatically even if omitted, though you should only rely on that behavior once you understand your project's setup.

Decisions to make before declaring the bean manually:

1. **Ownership:** who creates, who closes, and when is the session closed? If Boot manages it, let Boot handle the entire lifecycle; if your `@Configuration` creates it, let the Spring context manage it.
2. **Configuration:** port, DC, keyspace, authentication, TLS, and policies/profiles/metrics must be consistent across environments.
3. **Customization:** defining a custom session bean may alter framework auto-configuration; template/repository beans must reference the right session.
4. **Multiple clusters:** you may need multiple named/qualified `CqlSession` beans corresponding to separate configurations and resources; bind each template/service to the right session. Avoid creating anonymous ad-hoc sessions without clear ownership.

### Standalone applications without Spring

Only for **CLI tools, short-lived scripts, or code managing its own lifecycle** should you use `try-with-resources`:

```java
try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("datacenter1")
        .withKeyspace(CqlIdentifier.fromCql("rental_demo"))
        .build()) {

    Row row = session.execute(
            "SELECT release_version FROM system.local"
    ).one();
    System.out.println(row == null ? "No row" : row.getString("release_version"));
}
```

`try-with-resources` in this example **closes the session at the end of the block**. Putting a similar block inside every HTTP request forces requests to constantly open/close connections, inflating latency and driver overhead.

## 7. Distinguishing session, statement, execution profile, and consistency

One **session** can execute many **statements** concurrently with different options. Do not multiply sessions for different consistency levels or query shapes when targeting the same cluster and connection identity.

| Factor | Scope | Effect |
| --- | --- | --- |
| Contact points and local DC | Session initialization/config | Bootstraps and defines the valid node scope |
| Default keyspace | Session / statements without a keyspace prefix | Resolves table names; not a tenant-isolation mechanism |
| Prepared/bound statement | Per query shape and execution | Binds parameters, routing key, avoids repeated parsing/preparing |
| Consistency level | Profile default or per-statement override | Defines acknowledgment quorum required from replicas |
| Request timeout | Execution profile/config | Caps wait time; does not fix underlying bottlenecks |
| Page size / paging state | Per statement and page chain | Bounds returned pages; not traditional integer offsets |
| Retry/speculative execution policy | Driver/profile config | May retry requests per policy; must avoid load amplification |

### Consistency level ties to the replica model

For example, with RF = 3 in one DC, `LOCAL_QUORUM` requires two local replicas to respond for reads/writes per consistency rules. In a multi-DC cluster, the required replica count is calculated from **the RF in the local DC**. Consistency level does not make Cassandra re-hash partition keys or split a hot partition.

Do not resolve timeouts by arbitrarily lowering consistency level: doing so can alter the read/write guarantees your business logic relies on. When optimizing, compare under the same topology, RF, consistency, dataset, and query shape.

### Prepared statements and safe sharing

`PreparedStatement` should be reused for repeated CQL queries; each `bind` call produces a `BoundStatement` carrying concrete values. Never concatenate user input directly into CQL strings when parameters can be bound.

Example:

```java
PreparedStatement byCustomer = session.prepare(
    "SELECT booking_id, status FROM bookings_by_customer_day " +
    "WHERE customer_id = ? AND booking_day = ? LIMIT 30");

BoundStatement query = byCustomer.bind(customerId, bookingDay)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

ResultSet result = session.execute(query);
```

Having the **complete partition key** also enables token-aware routing. If a CQL query needs to filter by entirely different columns, evaluate adding a dedicated table designed for that access path rather than relying on the session or `ALLOW FILTERING` to compensate for an ill-fitting data model.

## 8. Paging properly without extending session creation

Cassandra paging and connection lifecycle are two separate concerns:

- **Session** lives for the lifetime of the application.
- **Paging state** lives for the corresponding paginated query sequence and must use the exact same query and parameters.
- **ResultSet/AsyncResultSet** represents one execution's results and pages, never requiring a new session for the next page.

With the synchronous driver, iterating through the full `ResultSet` can automatically fetch subsequent pages. With the asynchronous driver, fetch the next page explicitly from `AsyncResultSet` via driver APIs. At the Spring Data layer, `Slice`/paging APIs return partial results; exact behavior depends on the version.

When building a "next page" API:

1. Keep the same query, partition key, sort order, parameters, and paging options.
2. Return the **opaque paging state** (the driver-issued pagination token) through a safe mechanism; do not treat it as an integer offset.
3. Bound page size, fan-out queries, and data loaded into memory.
4. Control paging token lifetime, concurrent mutations between page fetches, and errors when a token is no longer valid.
5. Never store the session object in an HTTP session and never create a new `CqlSession` just to fetch the next page.

If you must read multiple partitions (e.g., multi-day history), each query path can have its own paging state. The application must merge data in order and persist enough state to serve the next page; a single driver token does not turn a multi-partition query into global offset pagination.

## 9. Asynchronous, reactive, and concurrency limits

`CqlSession.executeAsync(...)` allows sending requests without blocking the calling thread while waiting on I/O, depending on driver usage. Spring Data Cassandra also offers reactive APIs in appropriate configurations. Regardless of model, **the session must still be shared** and each request only creates the statements/work it needs.

Driver-level async API example:

```java
CompletionStage<AsyncResultSet> stage = session.executeAsync(
    byCustomer.bind(customerId, bookingDay)
              .setPageSize(30)
);

stage.thenAccept(page -> {
    for (Row row : page.currentPage()) {
        // Process the rows in the current page.
    }
    // If the next page is needed, use the fetchNextPage() API in a controlled way.
});
```

The example assumes `byCustomer` is already declared as a `PreparedStatement` with relevant types imported. Never call `session.close()` immediately after `executeAsync` and still expect downstream callbacks to work.

**Asynchronous does not mean infinite resources.** If 100,000 requests arrive at once, the driver/cluster is still constrained by in-flight request limits, connections, CPU, memory, and replica capacity. You must enforce concurrency bounds, reasonable timeouts, backpressure, and graceful degradation when the cluster slows down. Mass retries can worsen overload.

## 10. Shutting down safely and avoiding premature session close

Consider a request reading page 1 when the application receives a shutdown signal:

1. The HTTP/consumer layer stops accepting new work according to the application's graceful shutdown policy.
2. In-flight requests are allowed to finish within a configured grace period; tasks exceeding the deadline need proper error/cancellation handling.
3. The Spring context destroys beans; for the managed session, it invokes the resource closing path.
4. Once closed, any new `execute` call on the old session is invalid.

If standalone non-Spring code calls `closeAsync()` itself:

```java
CompletionStage<Void> closing = session.closeAsync();
closing.toCompletableFuture().join();
```

Waiting for `closeAsync()` ensures the driver's shutdown sequence completes. It **does not replace** coordinating the stop of incoming requests or draining in-flight operations at the application layer. For Spring-managed beans, prefer letting the context lifecycle perform closing.

### Code patterns to avoid

**Wrong: creating a session per request**

```java
// Do not do this inside a Spring controller/service:
try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("datacenter1")
        .build()) {
    session.execute("SELECT release_version FROM system.local");
}
```

**Wrong: closing a shared bean inside a service**

```java
// The session is injected by Spring; other requests still need it:
public void lookup() {
    try {
        session.execute("SELECT release_version FROM system.local");
    } finally {
        session.close(); // Causes subsequent queries across the whole application to fail.
    }
}
```

**Right:** inject the session/template from Spring, create statements per request, process results, and let Spring close the session when the context stops.

### Tuning shutdown timeouts

In Spring Boot applications with graceful shutdown, the timeout for Spring lifecycle shutdown phases can be configured via `spring.lifecycle.timeout-per-shutdown-phase`. Stopping listeners, finishing requests, and closing resources must coordinate with timeouts and deployment protocols (container orchestrator, load balancer, message consumers) to avoid cutting off critical work mid-flight.

## 11. Shared sessions may still need multiple configurations

An application may access:

- The same cluster across multiple keyspaces.
- Multiple independent clusters.
- Different authentication identities or execution profiles.

**Same cluster, same connection settings:** prefer sharing one session and qualifying tables as `keyspace.table` when querying another authorized keyspace. Avoid running `USE other_keyspace` inside request flows on a shared session: mutating the default keyspace can break concurrent queries assuming a fixed keyspace.

**Multiple clusters or distinct connection privileges:** you may need multiple clearly named `CqlSession` beans with `@Qualifier` for each consumer. Each session then has its own resources, config, and close lifecycle; measure resource consumption and avoid unnecessary duplication.

**Multiple workloads with different timeouts/consistency on the same cluster:** before opening another session, consider driver execution profiles or per-statement overrides. One session can safely serve multiple query shapes when appropriate load limits are in place.

## 12. Handling configuration and operational errors

Not every request error means the session is "broken." Proper classification prevents repeatedly opening new sessions and worsening load.

| Symptom | Possibilities to check | Resolution direction |
| --- | --- | --- |
| Startup fails to connect to any node | Contact points, DNS, network, CQL port, TLS, authentication | Check connectivity from **the app runtime**, driver logs, and cluster config |
| Driver finds no matching nodes in local DC | Wrong `local-datacenter` name or topology/driver config mismatch | Compare cluster-published DC name against app config |
| Keyspace does not exist error | Wrong `keyspace-name` or migrations ran after session creation | Provision keyspace/schema before starting dependent services |
| Access denied error | Account lacks privileges on keyspace/table | Grant least-privilege permissions and verify active identity |
| Query timeouts during peak traffic | Hot partition, slow replica, I/O/CPU, in-flight saturation, wide scan | Measure p95/p99, retries, driver/cluster metrics; optimize queries/load |
| Exception because session is closed | Shared bean closed in service/test or context already shut down | Return close responsibility to owner; check job lifecycle |
| Threads/sockets grow with request count | Code creates a new `CqlSession` per request or leaks self-managed sessions | Use a context singleton bean and audit session ownership |
| Clients do not see expected recent data | Consistency, replicas, TTL/tombstones, timestamps, schema/query | Investigate data model and consistency instead of rebuilding the session |
| Excessive retries/load spike during node failure | Retry policy, timeouts, concurrent request volume, topology | Bound retries/backoff, apply backpressure and alerts; avoid infinite loops |

**An ordered diagnostic approach:**

1. Confirm the application uses **only the expected set of sessions**, never spawning sessions on incoming requests.
2. Check connection/bootstrap errors, local DC, keyspace, and authentication.
3. Gather latency, timeout, retry, and throughput metrics on the app/driver side.
4. Correlate with node/replica health, partition keys, compaction, partition sizes, and actual queries.
5. Change **one variable at a time** (timeout, concurrency, query shape, load) and re-measure on a representative dataset.

Do not fix every timeout/retry by setting huge values: doing so holds many requests in memory and masks the root cause of cluster slowness.

## 13. Observing connection and query health

An application that built its session successfully at startup can still lose node connections or suffer latency degradation during runtime. Therefore distinguish:

- **Liveness:** the process and internal components are still alive.
- **Readiness:** the service meets the conditions to receive Cassandra-dependent traffic.
- **Query path performance:** p95/p99 latency and error rates when querying real datasets.

Spring Boot Actuator can provide Cassandra health integration when the corresponding dependencies and configuration are present. Verify specific behavior for your Boot version rather than assuming every health probe tests all query shapes or replicas. Never run heavy queries every second just to report health.

Metric groups to monitor:

| Group | Example metrics to collect |
| --- | --- |
| Connection/driver | Nodes up/down, pool and in-flight requests, transport/auth/TLS errors |
| Request | Throughput, p50/p95/p99 latency, timeouts, errors, retries |
| Topology | Local DC, contact points, RF, consistency level, request routing |
| Data model | Hot partitions, partition size, number of tombstones read |
| Cluster | CPU, I/O, disk, compaction backlog, replica health |
| App lifecycle | Session build duration, post-startup readiness, shutdown duration, post-close errors |

Some metrics must be explicitly enabled in the driver, Spring/Micrometer, or monitoring layer; do not assume all metrics are exported automatically simply by adding the starter. For cluster health in administrative workflows, use `nodetool status` and Cassandra metrics; they do not replace application-level latency measurements.

### Minimal connection check

In a learning environment, after preparing the keyspace and starting the application, a lightweight query can confirm the session executes CQL:

```sql
SELECT release_version FROM system.local;
```

A successful query shows **at least one valid CQL path at the time of the check**. It does not prove every node is healthy, all replicas are in sync, the business schema is right, or p99 under load meets targets. Next, test a real query **with a full partition key** via a repository/template and inspect the returned result.

## 14. Operational scenario: an API slows down after user growth

An API `GET /customers/{id}/bookings?day=...` sees p99 rise from 80 ms to 900 ms during peak hours. The development team plans to create a new `CqlSession` per request so "each request gets its own connection."

That change usually worsens the incident:

1. Every request pays session and metadata initialization overhead, raising latency.
2. The driver opens additional connections and I/O resources; total load on both cluster and app hosts rises.
3. New sessions do not change the partition key or replica set of a hot partition.
4. If resources are not closed cleanly, socket/thread leaks accumulate over time.

A sound workflow is:

- Confirm Spring is using **one shared session bean** and never closing it inside requests.
- Measure QPS per customer/day, p99 per query shape, and concurrent requests.
- Inspect the size of partition `(customer_id, booking_day)`, clustering order, and updates/deletes/tombstones.
- Verify the driver has the full routing key, uses the right local DC/consistency, and is not retrying excessively.
- Compare metrics of hot nodes/replicas against other nodes; check whether hourly bucketing or controlled sharding is needed.
- Tune timeouts/pools/concurrency only based on measurements, with bounds and representative load tests.

Thus **a stable session lifecycle** minimizes connection overhead, while **data and query design** address the underlying cause of hot partitions.

## 15. Common misconceptions

| Claim | Accurate explanation |
| --- | --- |
| "Every query must open a new `CqlSession`." | Sessions are shared; statements are created per query. |
| "`CqlSession` is a single TCP socket." | A session is a logical object; the driver may manage multiple connections across multiple nodes. |
| "Contact points receive every request." | Contact points bootstrap discovery; routing relies on topology, policies, and partition derivation. |
| "`CassandraTemplate` and repositories each need their own session." | They share the same infrastructure when configured in one Spring context. |
| "Using `try-with-resources` in a service is always safe." | Only true when the service owns the session; closing an injected bean breaks other consumers. |
| "More sessions spread out a hot partition." | The same partition key still maps to the same replica set. |
| "Increasing page size means offset pagination." | Cassandra page size and paging state are not OFFSET. |
| "Lowering consistency level fixes all timeouts." | It can weaken consistency guarantees without fixing imbalance or excessive reads. |
| "A passing health query means the cluster is always healthy." | It only proves one query path worked at the moment of measurement. |
| "Spring automatically closes every session I create manually." | Only resources participating in the container lifecycle with proper lifecycle config are closed by Spring. |

## 16. Self-check

**Question 1.** A service creates a `CqlSession` inside every `findById` call and closes it in `finally`. As QPS grows, what are the likely consequences?

<details>
<summary>Answer hint</summary>

Every request pays the cost of opening/closing connections, fetching driver metadata, and allocating I/O resources. Socket/thread counts and bootstrap traffic scale with load, while partitions remain distributed identically. Using one shared Spring session bean is much more appropriate.
</details>

**Question 2.** Why should you not call `close()` on an injected session when a single query times out?

<details>
<summary>Answer hint</summary>

A single request timing out does not mean the shared session is invalid. Closing the session breaks all concurrent and future queries. Investigate the cause of the timeout, handle errors at the statement layer, and let Spring manage the session across the context lifecycle.
</details>

**Question 3.** A query via `CassandraTemplate` is slow even though the driver has token-aware routing enabled. What should you inspect before opening additional sessions?

<details>
<summary>Answer hint</summary>

Check whether the query provides the full partition key, partition size/hotness, fan-out, tombstones, QPS, consistency level, and replica health. Token-aware routing eliminates coordinator hops when a routing key is available, but cannot fix a flawed query model or hot partition.
</details>

**Question 4.** Are `setPageSize(50)` and `LIMIT 50` different?

<details>
<summary>Answer hint</summary>

Yes. `LIMIT 50` caps the total number of rows the CQL query can return; `setPageSize(50)` controls how many rows the driver fetches per page. A query without LIMIT and page size 50 can keep fetching additional pages, so paging must still be managed.
</details>

**Question 5.** When working with multiple keyspaces on the same cluster, should you run `USE keyspace` before each query on a shared session?

<details>
<summary>Answer hint</summary>

No, because the session may be used concurrently and the default keyspace is not safe state to mutate per request. Prefer keyspace-qualified table names or separate session/infrastructure configuration when distinct permissions or isolation are genuinely required.
</details>

## 17. Key takeaways when working with Spring Data Cassandra

- **`CqlSession` is an application/cluster-level resource**, designed for many requests and many threads; let Spring manage its creation and closing whenever possible.
- **Statements are query-level resources**; `PreparedStatement` can be reused, while `BoundStatement` holds parameters and options for a specific execution.
- Configure contact points, local datacenter, keyspace, authentication, and TLS accurately for the environment; prepare the keyspace/schema before serving requests.
- Repositories, `CassandraTemplate`, and direct CQL can share one session, but **partition keys, consistency, and paging** must be designed properly from the start.
- Separate connection/bootstrap errors from query, replica, or data issues; opening more sessions is rarely a fix for performance.
- At shutdown, **the owner that created the session is also the owner that closes it**. For Spring-managed beans, let the container lifecycle handle it.

### References

- [Apache Cassandra Java Driver – Core driver manual](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/)
- [Apache Cassandra Java Driver – Connection pooling](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/pooling/)
- [Apache Cassandra Java Driver – Prepared statements](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/statements/prepared/)
- [Apache Cassandra Java Driver – Paging](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/paging/)
- [Spring Data for Apache Cassandra – Reference](https://docs.spring.io/spring-data/cassandra/reference/)
- [Spring Data for Apache Cassandra – CassandraTemplate](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html)
- [Spring Boot – Cassandra](https://docs.spring.io/spring-boot/reference/data/nosql.html#data.nosql.cassandra)
