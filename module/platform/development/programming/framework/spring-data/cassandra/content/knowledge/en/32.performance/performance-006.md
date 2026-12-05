# Reusing Prepared Statements and Inspecting Routing Information

In **SPRING_DATA_CASSANDRA**, we access Apache Cassandra through entity mapping, repositories, `CassandraTemplate`, and CQL queries. For an application to achieve strong performance on distributed data, optimizing statements alone is not enough: you must also **reuse prepared statements** and **bind complete partition key values** so the driver can **route queries to appropriate replicas**, while observing actual latency and load distribution.

This lesson belongs to the **Performance** chapter and addresses two frequently overlooked questions:

1. Why should you avoid generating thousands of CQL variants and re-preparing them on every request?
2. How can you verify that a statement actually carries sufficient **routing information** (keyspace, routing key/token), instead of assuming so just because the query returns correct results?

The material uses **Spring Data Cassandra with Java Driver 4.x** as its foundation, combining query-driven table design, partition keys, consistency levels, and paging. Specific behavior can vary across Spring Data, Java Driver, and Apache Cassandra versions, so cross-check against your active dependencies.

## 1. Realistic Scenario: A Correct Query with Unstable Latency

Suppose a monitoring system ingests many sensor readings per second. A device detail page frequently displays the 100 newest measurements for a device on a given day.

A common anti-pattern:

```java
public List<Row> load(String tenantId, String sensorId, String day) {
    String cql = "SELECT * FROM measurements_by_sensor_day "
            + "WHERE tenant_id = " + tenantId
            + " AND sensor_id = " + sensorId
            + " AND event_day = '" + day + "'";

    return session.execute(cql).all();
}
```

This is an **anti-pattern**: it concatenates input directly into CQL, introduces injection/quoting risks, produces distinct query strings, and reads an unbounded number of rows. If data per partition grows quickly, `all()` can also silently pull many pages into memory.

A better approach is to:

- Design tables around the target query and bound partition sizes.
- Write CQL with **bind markers** (`?`) and prepare it in a long-lived component.
- Create a fresh `BoundStatement` per request, binding only values and setting timeouts, consistency levels, and page sizes as needed.
- Verify the statement has a routing key/token and the right keyspace; inspect coordinator distribution, latency, and prepare counts on the cluster.

Prepared statements and token-aware routing are **two distinct optimization layers that complement each other**: prepared statements reduce repeated statement parsing work, while partition key metadata helps the driver pick a better coordinator.

## 2. Three Concepts to Distinguish

| Concept | Role | Recommended Lifecycle |
| --- | --- | --- |
| `CqlSession` | Manages connections, topology metadata, load balancing, and CQL execution. | Usually an application singleton bean reused across requests. |
| `PreparedStatement` | Pre-processed representation of a **fixed CQL template**, holding bind-variable and result metadata. | Prepare once per stable query template and reuse across requests. |
| `BoundStatement` | A single execution instance of a prepared template with **specific bound values** and execution options. | Create fresh per logical operation; share the prepared template, never share bound request values across requests. |

Example of two queries sharing one template:

```sql
SELECT measured_at, event_id, value
FROM measurements_by_sensor_day
WHERE tenant_id = ?
  AND sensor_id = ?
  AND event_day = ?
  AND measured_at < ?
LIMIT ?;
```

Request A binds `tenant_id=A`, `sensor_id=S1`; Request B binds `tenant_id=A`, `sensor_id=S2`. **The exact same `PreparedStatement`** creates two separate `BoundStatement` instances.

```mermaid
flowchart TD
    A[App startup / DAO initialization] --> B[Session.prepare: CQL with bind markers]
    B --> C[(Shared PreparedStatement)]
    C --> D[Request 1: bind tenant A + sensor 1]
    C --> E[Request 2: bind tenant A + sensor 2]
    D --> F[BoundStatement 1]
    E --> G[BoundStatement 2]
    F --> H[Driver computes routing key/token]
    G --> H
    H --> I[Token-aware load balancing]
    I --> J[(Cassandra replica / coordinator)]
```

**Do not misunderstand:** A `PreparedStatement` is an execution handle and metadata object for CQL—not a cached query result. Queries A and B still read data from Cassandra. Successfully preparing a statement also **does not** prove your partition key choice or query design is efficient.

## 3. Why Reuse Prepared Statements?

### 3.1. Statement Preparation Overhead

When preparing a CQL statement, driver and server process the query template, bind-variable types, table/column metadata, and identify metadata usable for routing. Cassandra manages prepared statements server-side under its own cache mechanisms and limits.

If an application keeps generating different CQL templates or repeatedly tries to prepare the same template on the request path, you may encounter:

- Driver-side lookup/preparation overhead.
- Network traffic and CPU spikes from server-side `PREPARE` bursts, especially on cold caches, new nodes, or statement evictions.
- Explosion of distinct prepared statements solely because literals were embedded instead of bind markers.
- Metadata/cache pressure and slower warmup after cluster restarts or node recoveries.
- Latency spikes on the request path when preparation has not finished.

Java Driver 4 caches prepared statements and supports automatic re-preparation if a server reports an unknown statement, with details depending on configuration and version. Even so, **bounding the number of CQL templates** and **avoiding redundant `prepare` calls in business code** remains good discipline. Never claim every `session.prepare(...)` call sends an extra network round-trip: a cache hit may occur.

### 3.2. Usage Pattern Comparison

| Usage Pattern | Problem | Recommendation |
| --- | --- | --- |
| Building `WHERE id = 'value'` as fresh CQL per request | Variable query strings, injection risk, cannot reuse prepared statements effectively. | Use `?` markers and typed bindings. |
| Calling `session.prepare(cql)` inside every request handler | May hit cache yet adds path overhead and obscures template growth. | Keep `PreparedStatement` fields inside long-lived DAOs/repository adapters. |
| Creating a `CqlSession` per request | Wastes connections, metadata, and threads; breaks reuse. | Use the Spring-managed `CqlSession`. |
| Keeping one `BoundStatement` and mutating values across requests | Risks mixing request data and execution options; violates sharing model. | Share `PreparedStatement`; create a `BoundStatement` per use. |
| Varying CQL by column order, whitespace, `IN` list length, or marker count | Increases template/metadata count and lowers cache hit rate. | Standardize active templates so only bound values vary. |

Prepared statements do not cure **hot partitions**, tables misaligned with query patterns, full scans, heavy tombstones, or cross-partition scatter queries. Those must be fixed in schema, queries, TTL/compaction, and key distribution.

## 4. Table Design as the Prerequisite for Routing

Token-aware routing begins with the **partition key**, not with a repository name or annotation type.

Suppose a system stores measurements by tenant, sensor, and day. Partitioning by these three attributes routes queries for the same sensor/day to one partition while preventing a sensor from accumulating infinite history inside a single partition:

```sql
CREATE TABLE measurements_by_sensor_day (
    tenant_id   uuid,
    sensor_id   uuid,
    event_day   date,
    measured_at timestamp,
    event_id    timeuuid,
    value       double,
    PRIMARY KEY ((tenant_id, sensor_id, event_day), measured_at, event_id)
) WITH CLUSTERING ORDER BY (measured_at DESC, event_id DESC);
```

Reading the key structure:

- The **partition key** is the triple `(tenant_id, sensor_id, event_day)`. Any matching triple lands in the same logical partition.
- The **clustering key** is `(measured_at, event_id)`, defining row ordering and uniqueness within that partition.
- Queries listing daily measurements must supply **all three partition key components**.
- `event_day` is a bucket bounding partition size, though if daily write rate grows too high you must evaluate finer bucketing by hour or sharding. Never shard arbitrarily in ways that break required query access.

A matching query:

```sql
SELECT measured_at, event_id, value
FROM measurements_by_sensor_day
WHERE tenant_id = ?
  AND sensor_id = ?
  AND event_day = ?
  AND measured_at < ?
LIMIT ?;
```

The `?` markers in the first three predicates are the **partition key values** the driver can use to compute the routing key. `measured_at` and `LIMIT` filter or cap rows inside the partition—**they do not affect the token**. Changing the timestamp bound or limit does not move the query to a different partition.

Conversely, querying by `sensor_id` alone against a three-part partition key no longer matches the key structure. Cassandra will either reject the CQL or require indexing/filtering incompatible with the goal. **Do not add `ALLOW FILTERING` just to force the statement to run:** a single-table routing key will not magically appear when part of the partition key is missing.

### 4.1. Partition Key vs. Routing Key

- **Partition key:** the logical data-model values, e.g., three fields (UUID, UUID, date).
- **Routing key:** the byte buffer encoded according to the protocol/codec rules of the partition key. For composite keys, the driver encodes each component in exact schema order and format.
- **Token:** the hash value derived from the routing key by Cassandra's partitioner; the driver combines the token with ring metadata to find the partition's replicas.

Never concatenate strings like `tenantId + sensorId + date` and treat that as a routing key. String concatenation does not match how Cassandra's codec encodes composite keys.

## 5. Java Pattern: Prepare Once, Bind Per Request

The example below uses **Java 17, Java Driver 4.x**, and a `CqlSession` managed by Spring Boot/Spring Data Cassandra. To focus on inspecting routing metadata, the DAO calls the driver directly. This class can coexist alongside `CassandraRepository` and `CassandraTemplate` in the same application.

```java
package example.telemetry;

import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import org.springframework.stereotype.Repository;

@Repository
public class MeasurementReadDao {

    private static final int MAX_RESULTS = 100;

    private final CqlSession session;
    private final PreparedStatement selectMeasurements;

    public MeasurementReadDao(CqlSession session) {
        this.session = session;
        this.selectMeasurements = session.prepare("""
            SELECT measured_at, event_id, value
            FROM measurements_by_sensor_day
            WHERE tenant_id = ?
              AND sensor_id = ?
              AND event_day = ?
              AND measured_at < ?
            LIMIT ?
            """);
    }

    public List<Measurement> findBefore(
            UUID tenantId,
            UUID sensorId,
            LocalDate eventDay,
            Instant before,
            int requestedLimit) {

        if (tenantId == null || sensorId == null
                || eventDay == null || before == null) {
            throw new IllegalArgumentException(
                    "Partition key and filter timestamp must not be null");
        }
        if (requestedLimit < 1 || requestedLimit > MAX_RESULTS) {
            throw new IllegalArgumentException("Limit must be between 1 and 100");
        }

        // Each request creates its own BoundStatement from the prepared template.
        BoundStatement statement = selectMeasurements.bind(
                        tenantId, sensorId, eventDay, before, requestedLimit)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setPageSize(MAX_RESULTS)
                .setIdempotent(true);

        // Inspect metadata usable for token-aware routing.
        if (statement.getRoutingKey() == null) {
            // In a real system, record controlled metrics/alerts;
            // do not log full key values containing sensitive data.
            throw new IllegalStateException(
                    "Could not derive routing key for partition-scoped query");
        }

        ResultSet resultSet = session.execute(statement);
        List<Measurement> result = new ArrayList<>();

        for (Row row : resultSet) {
            result.add(new Measurement(
                    row.getInstant("measured_at"),
                    row.getUuid("event_id"),
                    row.getDouble("value")));
        }
        return result;
    }

    public record Measurement(
            Instant measuredAt, UUID eventId, double value) {
    }
}
```

**What this example demonstrates:**

1. `selectMeasurements` is prepared only when the DAO is constructed, never repeatedly inside `findBefore`.
2. `PreparedStatement` is the shared template; `bind(...)` creates a statement carrying request-specific values.
3. Bind parameter order matches `?` order in CQL: `tenant_id`, `sensor_id`, `event_day`, `measured_at`, `LIMIT`.
4. The query constrains the full partition key, so `getRoutingKey()` normally yields valid routing information.
5. `LOCAL_QUORUM` is a consistency example for a local datacenter configured with suitable RF/topology. It is not a mandatory choice for every product.
6. `setIdempotent(true)` fits only because this example is a side-effect-free `SELECT` query. **Never mark a mutation as idempotent if retries could cause duplicate side effects** unless retry safety has been proven.
7. `LIMIT` of at most 100 bounds results. Here iterating `ResultSet` is safe because row count is capped; for large queries, paginate explicitly instead of pulling all pages into memory.

**Deployment prerequisite:** Keyspace and table must exist before the constructor calls `session.prepare`. If schema is created only after application context startup, adjust migration/bean initialization order; never work around it by silently creating tables on every request. When using multiple keyspaces or fully qualified table names, also ensure keyspace metadata matches the query being prepared.

### 5.1. Why Not Use a Singleton `BoundStatement`?

In Java Driver 4, statement APIs return configured statement instances; the safe and predictable pattern is creating a `BoundStatement` per operation, applying values and options, and passing it to `session.execute`. Never store a `BoundStatement` holding Request A's values in a field for Request B to reuse.

```java
// Recommended: one PreparedStatement, independent bind calls.
BoundStatement a = prepared.bind(tenantA, sensorA, day, beforeA, 50);
BoundStatement b = prepared.bind(tenantB, sensorB, day, beforeB, 50);

// Not recommended: storing a BoundStatement in a field and reusing it
// with different logical values across multiple requests.
```

Preparing in the constructor illustrates lifecycle scoping. In apps with lengthy migrations or complex container lifecycles, prepare in a controlled initialization phase after schema readiness; still avoid per-request preparation.

## 6. Inspecting Routing Information: What to Look For

**Token-aware load balancing** is a Java Driver capability: when the routing key/token is known, the driver can prioritize appropriate replicas as the query coordinator, working alongside the load-balancing policy and node health. The driver **does not bypass coordinators to read a row directly from disk**; Cassandra still processes requests via a coordinator.

| Information | Why Check It? | How to Verify? |
| --- | --- | --- |
| Statement keyspace | Selects the right replication metadata and token map. | Confirm configured keyspace and verify queries do not execute against the wrong keyspace. |
| Routing key | Identifies the logical partition from bound values. | Assert `BoundStatement.getRoutingKey()` is non-null for queries expected to hit a single partition. |
| Routing token | Locates the key on the token ring. | Use version-appropriate driver token/metadata APIs; avoid hashing key strings yourself. |
| Local datacenter | Picks nodes according to locality policy. | Check `basic.load-balancing-policy.local-datacenter` / equivalent Spring Boot properties. |
| Query plan / coordinator | Shows which node actually coordinates requests. | Combine driver metrics, request tracing, or active observability. |
| Complete partition key | Enables the driver to derive routing keys on prepared statements. | Cross-check schema, markers, and bound values. |
| Consistency and paging | Governs replica acknowledgment and rows fetched per page. | Check execution options and workload traits rather than inferring from routing keys. |

### 6.1. How the Driver Knows the Partition Key of a Prepared Query

For prepared CQL, the server returns metadata describing bind markers. When the statement includes markers for every partition key column, the driver can compute the routing key directly from the bound values.

In our example query:

```text
WHERE tenant_id = ?     -- partition key component 1
  AND sensor_id = ?     -- partition key component 2
  AND event_day = ?     -- partition key component 3
  AND measured_at < ?   -- clustering range; does not contribute to token
LIMIT ?                 -- row limit; does not contribute to token
```

If predicates omit part of the partition key, or CQL/metadata prevents resolving a single partition, the driver may **fail to derive a routing key**. Load-balancing policy then falls back to general node selection instead of token-based replica preference.

**Do not equate "no routing key" with "invalid CQL."** Metadata reads or multi-partition queries naturally have no single routing key. What warrants investigation is **losing the routing key on a query designed to hit a single partition**.

### 6.2. A Query Can Have a Routing Key and Still Be Slow

A routing key improves coordinator selection, yet it cannot eliminate these bottlenecks:

- An oversized partition or **hot partition**.
- Heavy tombstones from TTLs/deletes inflating read scans.
- Queries filtering out many rows within a partition before returning results.
- High consistency levels waiting on slow replicas; nodes suffering GC, disk I/O, or network congestion.
- Code pulling many pages or draining everything via `all()`.
- Contention from lightweight transactions (LWT) or concurrency exceeding cluster capacity.
- Table schemas mismatched with real query patterns.

Never treat "`getRoutingKey() != null`" as a complete performance KPI. It is a **useful routing diagnostic**, whereas real performance must be measured under realistic load and topology.

### 6.3. Token Awareness Does Not Guarantee the Coordinator Is Always a Replica

Load-balancing policies also weigh datacenter locality, node health, connection availability, in-flight queues, failovers/retries, and driver version. When preferred replicas are unhealthy or unavailable, the driver picks another coordinator. A real request may land on a non-replica coordinator; checking a single request does not prove all traffic uses local-token routing.

Best practice is measuring **per-node coordinator distribution and latency** alongside token/routing metadata in a near-production topology. If token awareness is active yet most requests still funnel into one node, suspect a hot partition in real data or a policy/cluster topology issue.

## 7. Common Causes of Missing or Incorrect Routing Info

### 7.1. Failing to Bind All Partition Key Components

For the table:

```sql
PRIMARY KEY ((tenant_id, sensor_id, event_day), measured_at, event_id)
```

Supplying only `tenant_id` and `sensor_id` does not identify a partition. The driver cannot derive a unique routing key from two fields, and Cassandra rejects most CQL missing key components. Design a separate query table if you need to query across all days for a sensor.

### 7.2. Constantly Changing Query Shapes

Some teams build CQL dynamically by concatenating arbitrary clauses:

```java
// Anti-pattern: every filter/sort combination can create a distinct template.
String cql = "SELECT * FROM measurements_by_sensor_day WHERE "
        + dynamicWhere + " ORDER BY " + dynamicOrder;
PreparedStatement ps = session.prepare(cql);
```

Bind markers replace **values**, not table names, column names, or `ORDER BY` structure. If an application genuinely needs several query shapes, define a bounded set of templates matching valid access patterns instead of assembling uncontrolled CQL strings. In Cassandra, a new query pattern often calls for a **query-specific table**, not a longer dynamic `WHERE` clause.

### 7.3. Multiple Partitions in One Request

Queries using `IN` on a partition key or spanning multiple partitions cannot be treated as single-partition queries. Routing-token derivation and token-aware routing effectiveness vary by query shape and driver version. Never bind only the first element's token and assume it optimizes the entire result.

When reading multiple partitions is required, consider bounded-concurrency individual queries, business batching, or a dedicated summary table tailored to the query pattern. Measure partitions touched and total bytes transferred—not just CPU spent building statements.

### 7.4. Keyspace Mismatch

A query like `SELECT ... FROM measurements_by_sensor_day` relies on the session's default keyspace or execution context. If prepared against a different keyspace than expected, metadata and routing may not align with the real table. When working across multiple keyspaces, use fully qualified identifiers or consistent session/keyspace configuration; never rely on `USE` mutating shared session state across concurrent requests.

### 7.5. Wrong Bind Type or Parameter Position

`tenant_id` is a UUID and `event_day` is a `date`. Binding a text string into a UUID slot or swapping `tenant_id` and `sensor_id` causes errors or wrong results. Swapping two UUID columns is particularly dangerous because the code still executes cleanly.

Named bind markers (`:tenantId` in supported CQL syntax) and bind-by-name can reduce positional mix-ups in some templates; regardless of binding style, write tests verifying inputs map to the intended columns. Never infer bind order of a custom CQL query from Java entity field order.

## 8. Integrating with Spring Data Cassandra: Repositories and Templates

Applications rarely write direct driver DAOs for every query. Spring Data Cassandra offers three layers:

| API | When to Use | What to Verify |
| --- | --- | --- |
| `CassandraRepository` | CRUD, derived query methods, and `@Query` on entities. | Whether generated CQL uses full keys, paginates sensibly, and prepares/caches along that path. |
| `CassandraTemplate` | Entity operations, Criteria/Query, and dynamic operations within Spring Data. | Generated CQL, keyspace, conversion cost, query options, and request count. |
| `CqlSession` + `PreparedStatement` | Fine-grained control over a specific CQL template, execution options, and driver routing metadata. | Prepared lifecycle, bind variables, routing key/token, retries, CL, and page size. |

Do not assume every repository/template operation uses an identical `PreparedStatement` flow across all Spring Data versions. Execution paths and statement preparation depend on API, configuration, and version; verify against your actual dependencies. Nor do you need to rewrite every repository using `CqlSession` out of premature performance fear: start with measured hot queries.

### 8.1. Partition-Aligned Repository Entity

Example entity with a composite key matching the partition:

```java
@Table("measurements_by_sensor_day")
public class MeasurementEntity {

    @PrimaryKey
    private MeasurementKey key;

    private double value;

    // constructors, getters, setters...
}

@PrimaryKeyClass
public class MeasurementKey {

    @PrimaryKeyColumn(
        name = "tenant_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "sensor_id",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID sensorId;

    @PrimaryKeyColumn(
        name = "event_day",
        ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "measured_at",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED)
    private Instant measuredAt;

    @PrimaryKeyColumn(
        name = "event_id",
        ordinal = 4,
        type = PrimaryKeyType.CLUSTERED)
    private UUID eventId;

    // constructors, getters, setters...
}

public interface MeasurementRepository
        extends CassandraRepository<MeasurementEntity, MeasurementKey> {
}
```

This is abbreviated to highlight mapping annotations; add imports from `org.springframework.data.cassandra.core.mapping`, standard Java types, and `CassandraRepository`. In real projects, define constructors, `equals/hashCode`, and version-appropriate mapping. In particular, if physical clustering order is defined in CQL, keep entity key metadata aligned with the schema.

A repository makes everything look like Java objects, yet CQL and partition keys still govern execution underneath. At scale, a query missing its partition key still hits Cassandra's real cluster limits.

### 8.2. Measuring at the Driver Layer Even Through Spring Data

When using repositories/templates, enable suitable observability and track:

- `PREPARE` operations over time.
- Session initialization duration and when queries begin running.
- Connection utilization and concurrent in-flight requests.
- `p50/p95/p99` request latency per query shape.
- Coordinator distribution, host errors, retries, timeouts, and speculative executions.
- Request rate by partition key or key group after anonymizing or aggregating sensitive identifiers.

Logging every bound value in production risks exposing tenant/user identifiers and floods log volume. Prefer **query shapes**, aggregated metrics, and bounded sampling.

## 9. Prepared Statements, Retries, Schema, and Cluster Lifecycle

### 9.1. New Nodes, Restarts, and `UNPREPARED` Errors

Prepared metadata lives in caches on both client and server. When a node restarts, that server no longer has the prepared statement or metadata may have changed. The Java Driver generally handles automatic re-preparation depending on configuration and version.

Two consequences follow:

1. An application-side `PreparedStatement` instance remains reusable throughout the session lifecycle, while a freshly started node may need to re-prepare it server-side.
2. After failovers, deployments, or schema changes, latency and prepare counts can spike temporarily. Monitor them instead of assuming "it was cached at startup so it will never prepare again."

Avoid flooding startup with thousands of unnecessary `prepare` calls. For hot queries, controlled warm-up can help, balanced against startup time, cache memory, and real usage frequency.

### 9.2. Schema Changes Can Invalidate Older Metadata

Renaming columns, changing data types, altering partition keys, or modifying tables can make previously prepared statements fail or go stale against new metadata. Deployment pipelines must manage migrations, compatible versions, and when prepared statements are initialized.

Do not rely on "automatic re-prepare" to mask breaking schema-to-code migrations. Test CQL and mappings against the exact schema of the release being deployed.

### 9.3. Do Not Create Too Many Query Templates

One prepared query parameterized for all `tenant_id` and `sensor_id` values is far better than thousands of queries with embedded literals. Yet you should not pre-register tens of thousands of prepared statements "just in case."

Maintain a **bounded set of CQL templates** per use case. Re-examine your design if template counts grow rapidly from dynamic filters, buckets, monthly tables, or varying `IN` lists. Prepared statement caches and memory are finite.

## 10. Prepared Statements Do Not Replace Consistency Level and Paging

### 10.1. Consistency Level

A prepared statement governs how driver and server handle a **CQL template**, whereas consistency level governs replica response requirements.

Example read query setting consistency:

```java
BoundStatement statement = prepared.bind(tenantId, sensorId, day, before, 100)
        .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
```

`LOCAL_QUORUM` may suit a given local-DC replication factor and read guarantee, though it requires more replica responses than `LOCAL_ONE`. When a hot query slows down, never downgrade consistency arbitrarily just to "speed it up" without verifying product consistency requirements. Conversely, raising consistency does not turn an operation into a transaction or fix a hot partition.

### 10.2. Page Size Is Not Total Result Count

`setPageSize(100)` only sets the **target row count per driver/protocol page**; it is not the total rows returned. By contrast, `LIMIT 100` in our query caps total rows across the entire CQL result.

If a query needs 10,000 results:

- Use driver or Spring Data paging APIs to consume page by page.
- Pass paging state using supported mechanisms rather than mimicking relational `OFFSET`.
- Keep query shape, bind values, and consistency aligned across pages; paging state is bound to that query.
- Accept that paging in Cassandra does not create an ACID snapshot across concurrent writes.

**Warning:** Calling `resultSet.all()` or iterating every row can force the client to fetch multiple pages automatically. Prepared statements do not make unbounded results cheap.

### 10.3. Keyset Pagination and Time-Ordered Paging

`measured_at < ?` retrieves records older than a timestamp, yet if multiple rows share the same `measured_at`, storing only a timestamp cursor can skip boundary rows. With composite clustering keys, include all tie-breaking ordering columns in your cursor, or use the driver's paging state API properly.

This design sits outside `prepare`: the exact same prepared CQL template can run fast yet drop rows if application pagination logic is flawed.

## 11. Verification in Testing and Operations

### 11.1. Verify CQL and Bind Values Against Real Cassandra

For representative queries, write data-backed tests that:

1. Create the schema with the designed composite partition key.
2. Insert records spanning at least two tenants, two sensors, and two days.
3. Prepare the CQL template and bind each key component properly.
4. Assert results belong strictly to the target partition and follow expected timestamp ordering.
5. Assert `getRoutingKey() != null` for single-partition queries (where supported by API/version).
6. Bind swapped positions or missing key components in negative tests to ensure no accidental reliance on another partition.

**Insufficient:** unit tests mocking `CqlSession` only confirm `prepare` was called once, without proving Cassandra parses the CQL, resolves partition key metadata, or routes properly. Run these tests against real Cassandra via Testcontainers or a test cluster.

### 11.2. Inspecting Metadata and Driver Integration

At the Java Driver 4 layer, you can check directly:

```java
PreparedStatement ps = session.prepare("""
    SELECT measured_at, event_id, value
    FROM measurements_by_sensor_day
    WHERE tenant_id = ? AND sensor_id = ? AND event_day = ?
      AND measured_at < ? LIMIT ?
    """);

BoundStatement bound = ps.bind(
        tenantId, sensorId, eventDay, before, 50);

assert bound.getRoutingKey() != null;
```

This checks **routing-key derivation**, not whether the chosen coordinator ends up being a replica or whether latency is optimal. In JUnit tests, use explicit assertions with clear messages instead of Java `assert`, since standard JVM runs typically disable assertions.

For token rings and replicas, inspect driver metadata (such as token map and node map APIs) according to your driver version. Token calculation depends on partitioner, keyspace, and cluster metadata; never hand-roll a hash function and assume it matches Cassandra without full verification.

### 11.3. What to Monitor in Production?

| Signal | Interpretation | Where to Investigate |
| --- | --- | --- |
| `p95/p99` latency of a query shape rises | Data size, replicas, network, CL, tombstones, or prepare/re-prepare spikes. | Compare metrics by query shape, host, and time window. |
| Sudden spike in `PREPARE` requests | New query shapes, node restarts, or cache churn. | Inspect deployments, schema migrations, caches, and template count. |
| Traffic concentrated on one coordinator | Hot partition or unbalanced load balancing/topology. | Analyze routing key groups, node health, and token ownership. |
| Read queries missing routing keys | Incomplete partition keys, multi-partition queries, or missing metadata. | Check CQL and bind markers against schema. |
| High throughput with growing queues/in-flight | System saturation, likely too many concurrent queries. | Apply throttling/concurrency caps; tune partitioning and query cost. |
| Rising rows/pages per query | Queries draining full results; broken pagination. | Cap queries, paginate cleanly, eliminate unchecked `all()`. |
| Timeouts after failover | Restarted node lacks prepared metadata; replicas/connections stabilizing. | Inspect re-prepares, retries, request traces, and node recovery. |

Exact driver metric names and Micrometer/Actuator export wiring vary by version. Start with an operationally meaningful metric set tagged by **query shape** rather than full CQL containing literals or personal data.

## 12. Experiment to Measure the Impact of Reuse

A small benchmark prevents guessing. Prepare two application variants on identical schema and data:

- **A — standard pattern:** One stable `PreparedStatement` for the hot query, creating only a `BoundStatement` per request.
- **B — high-variance pattern:** Multiple query shapes/literals or repeated preparation via an uncached path.

Never turn variant B into injection-prone code in production. Use an isolated benchmark solely to observe query-cardinality and cache-churn costs, controlling sample sizes and load generation.

Hold constant across both runs:

- Java Driver, Spring Data Cassandra, and Cassandra versions.
- Keyspace, RF, schema, dataset size, and hot/cold partition distribution.
- Consistency level, page size, request concurrency, timeouts, and replica count.
- Warm-up duration and steady vs. failover node state.
- Load ceiling and returned row counts.

Measure **`p50/p95/p99` latency**, throughput, errors/timeouts, prepare counts, coordinator distribution, CPU/GC, in-flight requests, and network traffic. If B gets full cache hits on identical CQL templates, differences may be tiny—confirming the driver cache works. When latency does not improve, inspect hot partitions, missing keys, or pagination before further tweaking prepared statements.

### Sample Experiment Result Table

| Metric | A: reuse | B: multi-template variance | Finding to Verify |
| --- | --- | --- | --- |
| Distinct CQL templates | Actual count | Actual count | Does B increase template cardinality? |
| `PREPARE` / minute | Actual rate | Actual rate | Is there cache churn or node warm-up? |
| `p95/p99` latency | Actual ms | Actual ms | Does difference exceed environment noise? |
| Successful requests/s | Actual throughput | Actual throughput | Does reuse improve throughput under equal load? |
| Coordinator/host distribution | Actual spread | Actual spread | Are queries funneling onto one node? |
| Error/timeout rate | Actual % | Actual % | Did the change affect stability? |

This table is a **template for real numbers**—do not assume A always beats every other CQL invocation pattern. Actual gains depend on workload and driver caching behavior.

## 13. Project Application Checklist

When diagnosing a slow Cassandra query, proceed in order:

1. **Identify the query template.** Rewrite CQL with bind markers; count distinct templates coming from the use case.
2. **Check the schema primary key.** Which columns form the partition key, which are clustering keys, and are all partition key values bound?
3. **Verify object lifecycles.** `CqlSession` is a long-lived bean; `PreparedStatement` is managed per template; `BoundStatement` is per request.
4. **Verify routing metadata.** Check keyspace, routing key/token, and local datacenter; compare against observed coordinator distribution.
5. **Review execution options.** Consistency, retries, idempotence, timeouts, page size, and total row limits.
6. **Inspect data characteristics.** Partition sizes, tombstone counts, hot key ratios, and cross-partition read rates.
7. **Benchmark under representative load.** Run warmed-up tests comparing `p95/p99`, throughput, errors, and prepare cost.
8. **Fix the real bottleneck.** If prepared statement caching is already healthy, prioritize query patterns or partitioning before adding complex micro-optimizations.

### Self-Check Questions

1. How does `PreparedStatement` differ from `BoundStatement`? Which one should be shared across requests?
2. Why can two queries with different literals but identical logic waste resources without bind markers?
3. Given primary key `((tenant_id, sensor_id, event_day), measured_at, event_id)`, which bind variables contribute to the routing key?
4. Why does `getRoutingKey() != null` not guarantee the request actually lands on a preferred replica?
5. What happens when a freshly restarted Cassandra node receives a prepared statement cached by the client?
6. Why do `LIMIT 100` and `setPageSize(100)` mean different things?
7. If a repository query runs slowly even though the driver has a routing key, what root causes should you check next?
8. Why is mocking `CqlSession` in unit tests insufficient to prove token-aware routing and cluster performance?

**Key takeaway:** In Spring Data Cassandra, performance comes from **keeping CQL templates stable, preparing and reusing them cleanly, binding full partition keys, verifying routing metadata, and measuring real cluster behavior**. Prepared statements cut repeated parsing work; token-aware routing helps choose better coordinators; both still depend on query-driven table design, target-aligned consistency levels, and bounded pagination.
