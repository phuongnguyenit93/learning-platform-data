# Querying with Explicit CQL or Statement

## 1. Where Explicit CQL Fits in Spring Data Cassandra

**Spring Data Cassandra** allows accessing Apache Cassandra via repositories, `CassandraTemplate`, `CqlTemplate`, and the Java Driver. Regardless of which API is used, the eventual read/write commands must obey **Cassandra Query Language (CQL)**, especially rules around partition keys, clustering columns, and distributed querying. For straightforward access paths, repositories and entity mapping reduce boilerplate. When you need control over the CQL statement, return types, request options, or specialized operations, you can use **explicit CQL** or the Java Driver's **`Statement`** objects.

```mermaid
flowchart TD
    A["Application service"] --> B["Repository"]
    A --> C["CassandraTemplate"]
    A --> D["CqlTemplate / CqlOperations"]
    A --> E["CqlSession + Statement"]
    B --> F["Spring Data Cassandra mapping"]
    C --> F
    F --> G["Cassandra Java Driver"]
    D --> G
    E --> G
    G --> H["Apache Cassandra / native protocol"]
```

**Two concepts to keep distinct:**

- **Explicit CQL:** statements such as `SELECT ... WHERE ...`, `INSERT`, `UPDATE`, and `DELETE` specified directly by the developer. CQL can be passed to `CqlTemplate` or executed via the Java Driver.
- **Java Driver `Statement`:** a Java object representing a CQL request along with bound values and request options such as page size, consistency, timeout, or idempotence. Common forms include `SimpleStatement`, `PreparedStatement`, and `BoundStatement`.

`CqlTemplate` is **not synonymous** with `CassandraTemplate`: the two classes operate at different abstraction levels. A lower-level template also will not fix a query missing its partition key.

## 2. Preparing a Schema for Queries

Suppose a system ingests device events. Two key APIs:

1. List the 50 newest events for **one device on one day**.
2. Read events for **one device within a time range** to continue pagination.

Illustrative schema:

```sql
-- Only use this replication configuration for a single-node local environment.
CREATE KEYSPACE IF NOT EXISTS telemetry_demo
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS telemetry_demo.events_by_device_day (
    device_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Where:

| Component | Role | Implications for `WHERE` |
| --- | --- | --- |
| `(device_id, day_bucket)` | **Composite partition key** | A single-partition read path requires knowing both values |
| `occurred_at` | First clustering column | Allows selecting a time range inside the partition |
| `event_id` | Second clustering column | Disambiguates events sharing a timestamp |
| `event_type`, `payload` | Regular columns | Do not by default enable efficient filtering using only these columns |

A query aligned with the keys:

```sql
SELECT device_id, day_bucket, occurred_at, event_id, event_type, payload
FROM telemetry_demo.events_by_device_day
WHERE device_id = ?
  AND day_bucket = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT ?;
```

The application computes `day_bucket` from the event time in UTC; Cassandra does not compute or verify that the bucket matches `occurred_at`. When an API spans multiple days, the service must identify the buckets intersecting the range, bound the number of partitions read, and merge and paginate results.

**You cannot** merely switch syntax from a repository to `CqlSession` to turn `WHERE event_type = ?` into a narrow-scope query on this table. If filtering by event type is critical to the business, design an appropriate read model/index and benchmark on real data.

## 3. `CqlTemplate`: Passing CQL and Mapping Results at a Low Level

In Spring Data Cassandra, `org.springframework.data.cassandra.core.cql.CqlTemplate` is a template-style API for low-level CQL operations. It manages session access coordination, resource handling, and result retrieval; **entity mapping is not required for every query**.

### 3.1. A Simple Query with RowMapper

Example querying server metadata; this query is fixed and contains no user parameters:

```java
import java.util.List;

import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.stereotype.Service;

@Service
public class CassandraServerInfoService {

    private final CqlTemplate cqlTemplate;

    public CassandraServerInfoService(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public List<String> releaseVersions() {
        return cqlTemplate.query(
            "SELECT release_version FROM system.local",
            (row, rowNum) -> row.getString("release_version")
        );
    }
}
```

`RowMapper` receives a row read by the driver and converts it to a Java value. In this example, the service needs no `@Table` entity for `system.local` because it only reads one administrative column. In a Spring Boot application with suitable auto-configuration, `CqlTemplate` may be provided as a bean; if configured manually, build a template **backed by a shared `CqlSession`**.

In real integrations:

- Avoid exposing metadata queries on public unauthenticated endpoints.
- Do not treat values returned from `system.local` as an aggregate across all nodes; it reflects the specific node handling the query.
- When mapping multiple columns, check types and nullability of each column (`getUuid`, `getInstant`, `getString`, etc.).
- Pick an appropriate result extraction method: `query` collects rows into a list, whereas large APIs should enforce limits and pagination.

### 3.2. Why Not Concatenate Input Values into CQL?

**Do not do this:**

```java
// Do not use for querying with client input.
String cql = "SELECT * FROM events_by_device_day WHERE device_id = "
    + deviceId + " AND day_bucket = '" + day + "'";
```

String concatenation risks literal formatting mistakes, escaping bugs, injection vulnerabilities, or creating excessive query variants. Use **bind markers** via your chosen API's parameterization mechanism; for repeated queries, the Java Driver's `PreparedStatement`/`BoundStatement` is a clear choice.

Names of **tables, columns, keyspaces, and CQL syntax fragments** cannot be replaced by bind markers like values. If an API requires choosing sort fields or dynamic tables, map them from an application-defined **fixed allowlist** rather than interpolating user strings into CQL identifiers.

## 4. `CqlSession`: Foundation of the Java Driver

`CqlSession` belongs to Java Driver 4.x and manages topology discovery, connections, request configuration, statement preparation, and CQL execution. In Spring Boot, inject the **framework-managed session** instead of creating a new session per request.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.stereotype.Repository;

@Repository
public class DeviceEventCqlAdapter {

    private final CqlSession session;

    public DeviceEventCqlAdapter(CqlSession session) {
        this.session = session;
    }

    // Execution methods will be implemented in the sections below.
}
```

Common `Statement` types:

| Type | What Is It For? | When to Choose? |
| --- | --- | --- |
| `SimpleStatement` | Holds CQL and optional parameter values/request options; no server prepare step | Infrequent operations, administrative queries, experiments |
| `PreparedStatement` | Represents a CQL statement already prepared and managed by server/driver | A query template invoked repeatedly |
| `BoundStatement` | An instance bound with concrete values from a `PreparedStatement`; can carry page size, consistency, timeout | Most business requests using prepared CQL |
| `BatchStatement` | Groups write commands in a batch per Cassandra rules | Evaluated batch use cases; **not** a default speedup |

`PreparedStatement` is the **query template**, while `BoundStatement` is **one execution of that template with specific values**. Never share a mutated bound object across multiple requests; create a fresh bound statement per invocation. Driver 4.x statements follow an immutable or builder style; methods like `setPageSize` typically return a newly configured statement instance.

## 5. `SimpleStatement`: Expressing CQL Directly

`SimpleStatement` is useful when executing an infrequent CQL statement. Example looking up a partition with positional bind values:

```java
import java.time.LocalDate;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

public final class SimpleEventReader {

    private final CqlSession session;

    public SimpleEventReader(CqlSession session) {
        this.session = session;
    }

    public ResultSet queryOneDay(UUID deviceId, LocalDate day) {
        SimpleStatement statement = SimpleStatement.newInstance(
            """
            SELECT event_id, occurred_at, event_type
            FROM telemetry_demo.events_by_device_day
            WHERE device_id = ? AND day_bucket = ?
            LIMIT 50
            """,
            deviceId,
            day
        ).setPageSize(25);

        return session.execute(statement);
    }
}
```

Here:

1. `SimpleStatement.newInstance` supplies the CQL and values matching the `?` placeholders.
2. `.setPageSize(25)` sets the driver's target page fetch size; it does not replace `LIMIT 50`.
3. `session.execute(...)` performs a **synchronous call**. In high-concurrency HTTP flows, account for thread blocking and use async/reactive mechanisms if the architecture requires it.
4. The method returns `ResultSet` for illustration; production code should map results to DTOs in the **persistence layer**, not expose `Row`/`ResultSet` to controllers.

**Warning:** a simple statement with bind markers is not the same as a prepared statement. For frequently invoked query shapes, prepare the CQL once and create `BoundStatement` instances to reuse preparation and parameter type metadata.

## 6. `PreparedStatement` and `BoundStatement`: Choice for Repeated Queries

### 6.1. Preparing a Query Template with Full Partition Key

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import org.springframework.stereotype.Repository;

@Repository
public class PreparedEventReader {

    private final CqlSession session;
    private final PreparedStatement readByTimeRange;

    public PreparedEventReader(CqlSession session) {
        this.session = session;
        this.readByTimeRange = session.prepare(
            """
            SELECT event_id, occurred_at, event_type, payload
            FROM telemetry_demo.events_by_device_day
            WHERE device_id = ?
              AND day_bucket = ?
              AND occurred_at >= ?
              AND occurred_at < ?
            LIMIT ?
            """
        );
    }

    // Read method follows below.
}
```

Calls to `session.prepare(...)` should be reused: never place them inside per-row loops or re-prepare an unchanging CQL template thousands of times. However, preparing in a constructor means bean initialization can depend on Cassandra being reachable at startup; in environments with different connectivity policies, consider an appropriate lifecycle and initialization point.

### 6.2. Binding Data and Mapping Results

Example `record` DTO (Java 17+):

```java
import java.time.Instant;
import java.util.UUID;

public record DeviceEventDto(
    UUID eventId,
    Instant occurredAt,
    String eventType,
    String payload
) {
}
```

Add the following method to `PreparedEventReader`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public List<DeviceEventDto> readOneDay(
        UUID deviceId,
        LocalDate day,
        Instant fromInclusive,
        Instant toExclusive,
        int limit) {

    if (limit < 1 || limit > 200) {
        throw new IllegalArgumentException("limit must be between 1 and 200");
    }
    if (!fromInclusive.isBefore(toExclusive)) {
        throw new IllegalArgumentException("Invalid time range");
    }

    BoundStatement statement = readByTimeRange.bind(
        deviceId,
        day,
        fromInclusive,
        toExclusive,
        limit
    ).setPageSize(100)
     .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

    ResultSet resultSet = session.execute(statement);
    List<DeviceEventDto> result = new ArrayList<>();

    for (Row row : resultSet) {
        result.add(new DeviceEventDto(
            row.getUuid("event_id"),
            row.getInstant("occurred_at"),
            row.getString("event_type"),
            row.getString("payload")
        ));
    }
    return result;
}
```

The snippet above belongs inside the **body of `PreparedEventReader`**, using the `session` and `readByTimeRange` fields initialized in the previous example. Although the CQL includes `LIMIT`, iterating `for (Row row : resultSet)` on the **synchronous driver** can trigger fetching additional pages until all matching results are read; do not confuse page size with final row count. For APIs that must return **one page and stop**, use an explicit cursor/paging-state flow instead of draining the whole `ResultSet` into memory.

This example chooses `LOCAL_QUORUM` to illustrate setting **request-level consistency**; real applications must pick consistency based on replication factor and consistency/availability requirements. Do not treat this value as a universal default, especially across clusters with varying RFs and topologies.

### 6.3. Benefits and Limitations of Prepared Statements

**Benefits:** CQL avoids user string concatenation, bind type metadata is explicit, preparation is managed by driver/server, and statements are reusable across requests.

**Limitations:** prepared statements **do not replace** choosing a partition key, do not automatically create indexes, and do not make a multi-partition scan cheap. The query `SELECT ... WHERE device_id = ?` still fails to satisfy the full `(device_id, day_bucket)` partition key on the sample table.

Do not generate an unbounded number of prepared CQL templates simply because requests vary table names, column counts, or syntax. Keep a controlled set of prepared templates for known business queries and monitor prepare/cache resources in the driver and cluster.

## 7. Choosing How to Fetch Results: Single Row, Multiple Rows, and Large Sets

| Need | Common Technique | Watch Out For |
| --- | --- | --- |
| Fetch one record by full key | `ResultSet.one()` or repository `findById` | `one()` can return `null` if no row exists |
| Small list with sensible `LIMIT` | Iterate `ResultSet` and map to DTO | Avoid reading unused large columns/payloads |
| Large list | Driver paging or Spring Data `Slice` | Avoid `.all()` on very large datasets |
| Single-column result | `CqlTemplate` + mapper/scalar query | Check `null` values and CQL types |
| Full entity mapping needed | `CassandraTemplate` or repository | Avoid manually duplicating mapping metadata |
| Newer CQL or fine-grained request options | `CqlSession` + statement | Check server/driver compatibility, timeout, consistency |

Example single-row lookup with prepared CQL:

```java
PreparedStatement statement = session.prepare(
    """
    SELECT event_type
    FROM telemetry_demo.events_by_device_day
    WHERE device_id = ?
      AND day_bucket = ?
      AND occurred_at = ?
      AND event_id = ?
    """
);

Row row = session.execute(
    statement.bind(deviceId, day, occurredAt, eventId)
).one();

String type = row == null ? null : row.getString("event_type");
```

This is the **full-key** case identifying a single row. If an API only knows `eventId` without `deviceId`/`day`/`occurredAt`, consider a separate `events_by_id` lookup table. Never assume a clustering value can be located quickly without knowing the partition key.

### Do Not Treat `SELECT *` as the Default

With explicit CQL, select only the columns genuinely needed:

```sql
SELECT event_id, occurred_at, event_type
FROM telemetry_demo.events_by_device_day
WHERE device_id = ?
  AND day_bucket = ?
LIMIT 50;
```

If `payload` is large, avoid fetching it for a screen that only displays event IDs and types. Reducing network transfer and mapping work usually outweighs micro-optimizing a few lines of Java conversion.

## 8. Pagination: `LIMIT`, Page Size, and Paging State

These are three distinct concepts:

- **CQL `LIMIT n`:** caps the maximum total rows returned by the query.
- **Driver page size:** target number of rows fetched in one page from the server. When more results exist, the driver can fetch the next page.
- **Paging state:** continuation position for **one query and its corresponding parameters**; not an absolute offset or page index.

For instance, `LIMIT 200` with `.setPageSize(50)` may require multiple fetches to read up to 200 rows. A synchronous `ResultSet` can auto-fetch pages as the iterator advances; therefore, an API returning 50 rows at a time must actively manage result consumption and cursors rather than merely setting page size.

### 8.1. Designing an API Cursor

```http
GET /devices/{deviceId}/events?day=2026-11-25&limit=50&cursor=...
```

An API-level cursor should:

1. Bind to `deviceId`, `day`, filters, sort direction, and any parameters affecting the query.
2. Embed or reference the paging state / continuation key **opaquely**; sign or encrypt the token depending on security requirements.
3. Carry a format version and expiration policy to support deployments and schema evolution.
4. Be rejected if the caller changes tenant, device, query conditions, or loses read permissions.
5. Be tested on page boundaries, last pages, empty datasets, and concurrently written/deleted data.

Driver 4.x provides paging state support and **safe paging state** checks verifying statement compatibility; choose the exact API for your driver version and never manually decode or tamper with token internals. Paging state is **not an authorization mechanism** and does not guarantee an immutable snapshot under concurrent writes.

### 8.2. Fan-Out When Reading Multiple Partitions

If an endpoint spans 7 days while the sample table's partition key is `(device_id, day_bucket)`, the service may need to traverse up to 7 partitions. Cassandra does not **globally** sort results from multiple daily queries into one chronological stream. The service must:

- Determine buckets from API parameters and bound the time window.
- Decide whether to read sequentially from the newest day or in bounded parallel.
- Merge results by `(occurred_at DESC, event_id ASC)` and handle duplicates/gaps at page boundaries.
- Maintain cursor state across **multiple queries/partitions** when needed.
- Monitor partitions/request, rows read, and p95/p99 latency.

Do not expect `CqlTemplate`, `BoundStatement`, or `LIMIT` to solve query-driven data modeling problems automatically.

## 9. Executing Write Statements with Explicit CQL

### 9.1. Insert with Bound Parameters

```java
PreparedStatement insert = session.prepare(
    """
    INSERT INTO telemetry_demo.events_by_device_day
        (device_id, day_bucket, occurred_at,
         event_id, event_type, payload)
    VALUES (?, ?, ?, ?, ?, ?)
    """
);

session.execute(insert.bind(
    deviceId,
    day,
    Instant.parse("2026-11-25T08:15:00Z"),
    UUID.randomUUID(),
    "TEMPERATURE",
    "{\"celsius\": 26.5}"
));
```

This example writes an event with a full key. Cassandra uses **upsert** semantics by primary key: two writes with the same `(device_id, day_bucket, occurred_at, event_id)` can update the same row; if a fresh `event_id` is generated on retry, the application can accidentally create **two business events**.

To avoid duplicate records on retries, assign a **stable ID per event** and use an idempotency key or appropriate check. CQL `INSERT ... IF NOT EXISTS` uses a lightweight transaction (LWT) when “create only if absent” is required, though at higher cost than regular writes.

### 9.2. Update and Delete

```sql
UPDATE telemetry_demo.events_by_device_day
SET payload = ?
WHERE device_id = ?
  AND day_bucket = ?
  AND occurred_at = ?
  AND event_id = ?;

DELETE FROM telemetry_demo.events_by_device_day
WHERE device_id = ?
  AND day_bucket = ?
  AND occurred_at = ?
  AND event_id = ?;
```

Single-row updates/deletes require full key conditions. `UPDATE` **cannot directly modify the primary key**; moving a record to another bucket requires writing under the new key and handling the old key. Deletes/TTLs generate tombstones, so do not treat uncontrolled bulk deletes as a “cheap” operation.

### 9.3. Batch Is Neither a Relational Transaction Nor a Default Speedup

The Java Driver supports `BatchStatement` and Cassandra provides `BEGIN BATCH ... APPLY BATCH`. Batches carry specific semantics and costs; in particular, **large batches spanning many partitions** put heavy pressure on the coordinator and cluster. Never use batches merely to cut network round-trips or assume ACID guarantees across arbitrary tables.

If an event must be written to multiple denormalized read models, the application service must define the source of truth, retry rules, reconciliation, and read-after-write expectations. `CqlTemplate.execute(...)` on table A never guarantees table B was also updated.

## 10. Consistency, Timeouts, Idempotence, and Retries

Java Driver request options can be set in default configuration or per statement. For example:

```java
BoundStatement statement = readByTimeRange.bind(
    deviceId, day, fromInclusive, toExclusive, 50
).setPageSize(50)
 .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
```

When selecting options:

| Option | Meaning | Do Not Assume |
| --- | --- | --- |
| Consistency level | Number/type of replicas required per topology | Does not create cross-table transactions |
| Request timeout | Client-side wait budget for the request | Does not guarantee the server stopped all processing |
| Page size | Desired data volume per fetch round-trip | Does not replace `LIMIT` or cursor design |
| Idempotence flag | Signal to driver/retry policy whether re-sending is safe | Does not turn a counter increment into an idempotent operation |
| Retry policy | Handles specific failure scenarios | Cannot retry indefinitely or infer timeout means write failed |

An immutable `SELECT` can be retried under an appropriate policy. An `INSERT` with a **fixed primary key** may be row-shape idempotent in some scenarios, yet still demands care around TTLs, timestamps, side effects, and secondary read tables. Counter increments, non-idempotent list mutations, or writes generating new IDs each attempt are **unsafe for blind retries**.

`LOCAL_QUORUM` is useful for certain in-datacenter replication guarantees, but is not the right consistency level for every workload. In particular, in multi-DC clusters, the driver's `local-datacenter` and keyspace replication strategy must match actual deployment topology.

## 11. Layered Error Handling

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| Cannot initialize `CqlSession` | Contact points, DNS, port, datacenter, auth, TLS | Verify connectivity from the actual application runtime |
| `InvalidQueryException` / CQL error | Missing partition key, wrong table/column name, unsupported syntax | Check DDL and CQL against the real server version |
| Bind marker or codec error | Bind count/positions, Java ↔ CQL types | Use matching types like `UUID`, `LocalDate`, `Instant`, `BigDecimal` |
| Table/keyspace not found | Wrong default keyspace or schema not yet created | Manage DDL/migrations before startup |
| Query runs but returns empty | Wrong `day_bucket`, timezone, data, or consistency | Inspect keys and seeded data with CQL |
| Timeouts or high p99 | Hot partitions, tombstones, fan-out, payload, topology, queues | Measure query path and partition count; don't just raise timeout |
| Pagination duplicates/skips rows | Paging state mismatched with query or data mutated | Bind cursor to query, limits, key order, and test concurrency |
| Write retry creates two events | Fresh ID per attempt or non-idempotent operation | Generate stable IDs, design idempotency and retry policies |

**Never leak stack traces containing connection details, secrets, or raw CQL with sensitive data** into HTTP responses. The persistence layer may log sanitized technical diagnostics; services classify errors and controllers return appropriate status codes.

### When to Prefer Templates Over Direct Driver Usage?

Avoid mixing responsibilities:

- Choose a **repository** for simple key-based CRUD/lookups where entity mapping satisfies requirements.
- Choose **`CassandraTemplate`** when working closely with entities or building queries via Spring Data APIs.
- Choose **`CqlTemplate`** when executing explicit CQL and leveraging Spring-style row mapping and exception translation without full entities.
- Choose **`CqlSession` + statement** when needing fine-grained bind/prepare control, request options, async execution, paging state, or Java Driver features not exposed cleanly by templates.

This choice is about **desired level of control**, not a ranking where one tool is always faster than the others. The same CQL with the same request options typically has the same underlying Cassandra data-access behavior.

## 12. Testing Strategy

### 12.1. Unit Tests at Application Boundaries

For an adapter injecting `CqlSession`/`CqlTemplate`, unit tests can verify validation, query selection, and option configuration. For business services, mock an application **persistence interface** rather than mocking the entire Java Driver if doing so makes tests brittle.

A unit test asserting `session.execute(...)` was called **does not prove the CQL is valid** or that clustering order is right. Integration tests are essential.

### 12.2. Integration Tests with Real Cassandra

A minimal test suite:

1. Create keyspace/table on a test Cassandra instance matching the application's target version.
2. Insert several events for the same device/day, including two sharing a timestamp with distinct `event_id`s.
3. Verify the prepared CQL and bound values locate the right partition and return `occurred_at DESC, event_id ASC` order.
4. Test `LIMIT`, page size, and multi-page iteration; confirm no duplicates or gaps at page boundaries.
5. Test wrong `day_bucket`, empty partitions, and `[from, to)` ranges crossing 00:00 UTC.
6. Test null/missing values, invalid bind types, `one() == null`, and exception handling policies.
7. Test idempotent and non-idempotent writes after timeouts or re-submissions.
8. Test consistency/latency on a representative cluster when targeting real distributed production deployments.

### 12.3. Performance and Operational Benchmarking

Monitor:

| Metric | Purpose |
| --- | --- |
| p50/p95/p99 latency per query/API | Spot tail latency and anomalous queries |
| Partitions/buckets per request | Control fan-out |
| Rows/bytes returned per page | Detect oversized payloads |
| Request timeouts and retries | Identify network/coordinator saturation |
| Hot partitions, tombstone scans | Detect data model/retention issues |
| Replica load, connection count, queues | Distinguish driver bottlenecks from cluster bottlenecks |

Moving code from `CqlTemplate` to `PreparedStatement` can improve structure or trim minor overhead, but will not cure queries forced to read thousands of partitions. Query-driven table design, bounded time ranges, and concurrency control remain the priority.

## 13. Practice Exercises

**Exercise 1 — Explicit CQL:** Write a query fetching the 20 most recent events for a device on a given day. Explain why both `device_id` and `day_bucket` are required, and why `event_type` alone is insufficient for the sample table.

**Exercise 2 — Simple vs Prepared:** Create a `SimpleStatement` for a one-off query and a reusable `PreparedStatement` for a frequently run query. Distinguish statements, bind markers, prepare timing, and setting page size.

**Exercise 3 — Mapping:** Use `CqlTemplate` + `RowMapper` to read `system.local.release_version`; use `CqlSession` + `Row` to map events to DTOs. Why do neither require a `@Table` entity while repositories rely on mapping metadata?

**Exercise 4 — Paging:** A query has `LIMIT 120` and page size 30. Explain why multiple page fetches may occur, and design `nextCursor` for an endpoint returning 30 rows per call. If data spans 7 days, what extra state does the cursor need?

**Exercise 5 — Writes and Retries:** An endpoint writes events generating `UUID.randomUUID()` on every request. A client times out and retries. Analyze the risk of duplicate business events and propose a solution using stable IDs or an idempotency key.

**Exercise 6 — Consistency:** On a cluster with replication factor 3 in the local DC, compare the effects of `LOCAL_ONE` vs. `LOCAL_QUORUM` on data freshness, availability during replica failures, and latency. Why can't a single consistency setting keep two denormalized tables synchronized?

### Self-Check Questions

1. At what boundary does `CqlTemplate` differ from `CassandraTemplate`?
2. How do `SimpleStatement`, `PreparedStatement`, and `BoundStatement` differ?
3. When should you prepare a CQL statement, and why shouldn't you re-prepare per row?
4. Can bind markers substitute for table names or column names?
5. Why is `WHERE device_id = ?` insufficient on a table with partition key `(device_id, day_bucket)`?
6. How do `LIMIT` and page size differ?
7. Why can iterating a synchronous `ResultSet` to completion trigger multiple page fetches?
8. Is paging state an authorization mechanism or an immutable snapshot?
9. Why can `UPDATE`, counters, or an `INSERT` generating fresh UUIDs be unsafe under blind retries?
10. Which tool fits better when you need full entity mapping, and which fits better when you need fine-grained Java Driver request options?

## Conclusion

**Explicit CQL** gives you exact control over the statements sent to Cassandra; **Java Driver `Statement`s** encapsulate the statement, bound values, and request options. `CqlTemplate` is Spring's low-level option; `CassandraTemplate` and repositories fit better when leveraging entity mapping; `CqlSession` with `PreparedStatement`/`BoundStatement` excels for repeated queries and detailed paging/consistency control. Yet correctness and performance still start with **partition keys, clustering columns, query-driven table selection, bounded data, retry handling, and cursor design**. Switching data-access APIs never replaces those design decisions.
