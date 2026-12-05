# Limiting Query Shape Count and Avoiding Excessive Preparation Costs

## 1. The problem is not execution count, it is query shape count

In **Spring Data Cassandra**, repositories, `CassandraTemplate`, `CqlTemplate`, and `CqlSession` can all dispatch CQL queries to Apache Cassandra. **Prepared statements** separate **CQL structure** from **parameter values**, allowing the same query to serve many requests.

Yet many applications prepare thousands of nearly identical CQL templates by embedding tenant IDs, dates, UUIDs, `LIMIT`s, filter predicates, or per-request comments directly into the query string. The prepared statement cache then becomes a resource drain instead of a savings.

A **query shape** is the structural form of a query: table/column names, clauses, operators, and bind marker positions. Two requests with **different bound values** using the exact same structure can reuse one `PreparedStatement`.

Example of statements carrying per-request values that should not be prepared separately:

```sql
SELECT event_id, occurred_at
FROM telemetry.events_by_device_day
WHERE device_id = 11111111-1111-4111-8111-111111111111
  AND day_bucket = '2026-11-24'
LIMIT 20;

SELECT event_id, occurred_at
FROM telemetry.events_by_device_day
WHERE device_id = 22222222-2222-4222-8222-222222222222
  AND day_bucket = '2026-11-25'
LIMIT 50;
```

Replace them with **one template**:

```sql
SELECT event_id, occurred_at
FROM telemetry.events_by_device_day
WHERE device_id = ?
  AND day_bucket = ?
LIMIT ?;
```

For example, an API serving 100 devices, 365 days, and two `LIMIT` values could produce up to **100 × 365 × 2 = 73,000 distinct CQL strings** if literals are concatenated for every combination. When values are bound, only **one CQL shape** is needed. The figure 73,000 illustrates the potential combination space, not a guarantee that all cache entries reside simultaneously.

> **Goal:** keep the number of business-valid query templates **bounded, explicit, and reusable**; never force every use case into a single CQL expression at the cost of wide scans or queries lacking proper partition keys.

## 2. The PREPARE → BIND → EXECUTE lifecycle

Java Driver 4.x has three primary objects:

| Object | Responsibility | Usage |
| --- | --- | --- |
| `CqlSession` | Manages connections, topology, prepare, and execute | Reused across the application; never created per HTTP request |
| `PreparedStatement` | Prepared CQL template and bind marker metadata | Retained for reuse by requests of the same shape |
| `BoundStatement` | Template bound with concrete values and request options | Created fresh for each execution |

```mermaid
sequenceDiagram
    participant App as Application startup
    participant Driver as Java Driver
    participant Node as Cassandra node
    participant Api as API request
    App->>Driver: prepare(CQL with ?)
    Driver->>Node: PREPARE
    Node-->>Driver: Prepared ID / metadata
    Driver-->>App: PreparedStatement
    Api->>Driver: prepared.bind(values)
    Driver->>Node: EXECUTE + bound values
    Node-->>Driver: Rows
    Driver-->>Api: ResultSet
    Api->>Driver: prepared.bind(other values)
    Driver->>Node: EXECUTE + other values
```

This diagram is a logical model: in a multi-node cluster, the driver may need to prepare or **re-prepare on different nodes**. Do not think of `PREPARE` as an operation executed strictly once for all nodes and lasting forever.

### Costs to keep in mind

1. **Latency and network:** preparing can require a round-trip to Cassandra.
2. **CPU:** parsing syntax, checking tables/columns, generating parameter type metadata, and processing CQL.
3. **Memory/cache:** both the driver and Cassandra nodes must track statement metadata.
4. **Re-preparation:** node restarts, cache evictions, schema changes, or topology shifts can require statements to be re-prepared.
5. **Observability:** many CQL strings carrying bespoke literals make metrics and logs hard to group by use case.

The driver can cache prepared statements and avoid repeating some preparation work for the **same CQL text**. Hence you should not claim every `prepare(sameCql)` call creates a new cache entry. Even so, calling `prepare` per request obscures code lifecycle, and **caching cannot unify distinct CQL strings** produced by embedding literals.

## 3. Sample table and two query shapes to prepare

Suppose a service collects device telemetry events. The API needs the newest events on a day or within a time window:

```sql
-- Use replication factor 1 only for local single-node Cassandra.
CREATE KEYSPACE IF NOT EXISTS telemetry
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS telemetry.events_by_device_day (
    device_id uuid,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

The **partition key** is `(device_id, day_bucket)`; the **clustering columns** are `(occurred_at, event_id)`. `event_type` is not part of the primary key and does not allow whole-table filtering with `WHERE event_type = ?`.

We define two fixed templates:

```sql
-- Q1: Latest within one partition.
SELECT event_id, occurred_at, event_type
FROM telemetry.events_by_device_day
WHERE device_id = ? AND day_bucket = ?
LIMIT ?;

-- Q2: Time window within one partition.
SELECT event_id, occurred_at, event_type
FROM telemetry.events_by_device_day
WHERE device_id = ? AND day_bucket = ?
  AND occurred_at >= ? AND occurred_at < ?
LIMIT ?;
```

Both Q1 and Q2 supply the **full partition key**; Q2 adds a range filter on a clustering column. Changing `deviceId`, date, time range, or limit across requests **does not require a new prepared template**. When reading multiple days, the service computes the needed `day_bucket` values and re-invokes the matching query, **never generating a CQL string containing literal dates**.

Note the distinction: fewer CQL templates does not automatically mean fewer partitions. Reading seven days may require seven partitions and merging results; prepared statements do not replace bucketing, fan-out control, or API-level cursors.

## 4. Anti-pattern: a new CQL string per request

Example you should not use:

```java
// Incorrect example: do not interpolate request values into CQL.
public void badRead(UUID deviceId, LocalDate day, int limit) {
    String cql = "SELECT event_id FROM telemetry.events_by_device_day "
        + "WHERE device_id = " + deviceId
        + " AND day_bucket = '" + day + "'"
        + " LIMIT " + limit;

    PreparedStatement prepared = session.prepare(cql);
    session.execute(prepared.bind());
}
```

Risks:

- Different dates, UUIDs, and `LIMIT` values produce **different CQL text**.
- Each variant can incur prepare/cache overhead on the client and server nodes.
- Concatenating input risks syntax errors, escaping bugs, and injection.
- Monitoring sees countless near-identical CQL strings instead of one query family.

Moving `prepare(cql)` to startup **remains ineffective** if startup prepares a separate template per day or tenant. You must replace **values** with bind markers.

Do not react by switching everything to `SimpleStatement` merely to avoid caching; that simply shifts cost onto parsing/executing unprepared CQL without improving partition keys or business queries. Choose simple vs. prepared based on repetition frequency and driver requirements, not as a workaround for query-shape design flaws.

## 5. Good pattern: a bounded query catalog in the persistence adapter

Java 17+ example with Java Driver 4.x. `CqlSession` should be the shared session managed by Spring Boot:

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
import org.springframework.stereotype.Repository;

@Repository
public class DeviceEventReader {

    private static final String LATEST_CQL = """
        SELECT event_id, occurred_at, event_type
        FROM telemetry.events_by_device_day
        WHERE device_id = ? AND day_bucket = ?
        LIMIT ?
        """;

    private static final String RANGE_CQL = """
        SELECT event_id, occurred_at, event_type
        FROM telemetry.events_by_device_day
        WHERE device_id = ? AND day_bucket = ?
          AND occurred_at >= ? AND occurred_at < ?
        LIMIT ?
        """;

    private final CqlSession session;
    private final PreparedStatement latest;
    private final PreparedStatement range;

    public DeviceEventReader(CqlSession session) {
        this.session = session;
        this.latest = session.prepare(LATEST_CQL);
        this.range = session.prepare(RANGE_CQL);
    }

    public List<EventSummary> latest(UUID deviceId, LocalDate day, int limit) {
        checkLimit(limit);

        BoundStatement bound = latest.bind(deviceId, day, limit)
            .setPageSize(Math.min(100, limit));

        return collect(session.execute(bound));
    }

    public List<EventSummary> inRange(
            UUID deviceId, LocalDate day,
            Instant fromInclusive, Instant toExclusive,
            int limit) {
        checkLimit(limit);
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid time range");
        }

        BoundStatement bound = range.bind(
            deviceId, day, fromInclusive, toExclusive, limit
        ).setPageSize(Math.min(100, limit));

        return collect(session.execute(bound));
    }

    private static void checkLimit(int limit) {
        if (limit < 1 || limit > 200) {
            throw new IllegalArgumentException("limit must be between 1 and 200");
        }
    }

    private static List<EventSummary> collect(ResultSet rs) {
        List<EventSummary> result = new ArrayList<>();
        for (Row row : rs) {
            result.add(new EventSummary(
                row.getUuid("event_id"),
                row.getInstant("occurred_at"),
                row.getString("event_type")
            ));
        }
        return result;
    }
}

record EventSummary(UUID eventId, Instant occurredAt, String eventType) {
}
```

The example has exactly **two templates** and two `PreparedStatement` fields. Each HTTP request creates a new `BoundStatement` holding its own values. The `PreparedStatement` fields are reused without holding shared request parameters.

`collect` is only appropriate here because `LIMIT` is present and `limit` is capped at 200; it may fetch additional pages if results exceed page size. If an API must return one page at a time, manage paging state/cursors instead of iterating the whole `ResultSet` as in this illustration. Preparing in the constructor also assumes Cassandra connectivity at startup; design readiness probes, bounded retries, or initialization hooks to match your architecture.

### Key design decisions

1. Maintain one shared container-managed `CqlSession`; never create one per request.
2. Each **query template** has a stable CQL string that is easy to review and test.
3. Prepared templates can be reused across threads and requests; create a **separate bound statement** per execution.
4. Always validate `limit`, time ranges, and authorization **before** querying.
5. Measure real query cost: page size, consistency, partitions read, and p95/p99—not just the count of prepared statements.

## 6. Sources of query shape explosion

| Query generation pattern | Typical example | Remedy |
| --- | --- | --- |
| Literal tenant/user/device | `WHERE device_id = <uuid>` | Bind `UUID` |
| Literal date, time, bucket | `day_bucket = '2026-11-25'` | Bind `LocalDate`, `Instant` |
| Per-request `LIMIT` | `LIMIT 10`, `LIMIT 20`, `LIMIT 200` | Use `LIMIT ?` and validate input bounds |
| Varying TTL values | `USING TTL 300`, `USING TTL 600` | Use bind markers in supported CQL syntax |
| `IN` lists with varying placeholder counts | `IN (?)`, `IN (?, ?)` | Bound list length; verify version-supported collection binding |
| Arbitrary conditional filters | Appending `WHERE`/`AND` clauses dynamically | Design a finite catalog of valid CQL variants |
| Per-tenant table names | `events_tenant_42` | Consider shared table with tenant in key if isolation allows |
| Dynamic comments or whitespace | Prepending request ID to CQL text | Use logging/tracing context instead of altering query text |
| Arbitrary projections | Varying `SELECT` column lists per API param | Use a small set of intentional projections / read models |
| `ORDER BY` concatenated from HTTP | Dynamic column name / sort direction | Whitelist orders supported by clustering keys |

**Values** can be bound; **syntactic structure, identifiers, and operators** cannot arbitrarily be replaced with bind markers. When two genuinely different read paths exist, **two valid prepared templates** are far better than a relational-SQL-style catch-all filter query.

### Seeing shape count via dimension multiplication

Suppose an application has 4 use cases × 3 filter variants × 2 projections × 50 tenant-specific table names. Potential shapes reach **1,200** if every combination is used. With a shared-table model where tenant is bound in the partition key, the shapes across those dimensions shrink to **24**.

This only illustrates the **template space**, not a guarantee all 1,200 entries stay cached simultaneously. Also, do not choose a shared table solely to cut prepare counts: tenant isolation, replication, retention, partition size limits, and access control still matter.

## 7. Dynamic filters: add templates when needed without sacrificing CQL validity

Suppose an API needs to find:

- Latest events by device and day.
- Events **by type** for a day.

Do not force a relational-SQL "optional filter" query:

```sql
-- Conceptual anti-pattern, not recommended CQL:
-- WHERE device_id = ?
--   AND day_bucket = ?
--   AND (? IS NULL OR event_type = ?)
```

On `events_by_device_day`, `event_type` is not part of the primary access path. There is no guarantee a flexible boolean expression like that is supported or executed efficiently by Cassandra.

Design **a dedicated read model** if filtering by event type is a frequent requirement:

```sql
CREATE TABLE IF NOT EXISTS telemetry.events_by_device_type_day (
    device_id uuid,
    event_type text,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    PRIMARY KEY ((device_id, event_type, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Second template:

```sql
SELECT event_id, occurred_at
FROM telemetry.events_by_device_type_day
WHERE device_id = ?
  AND event_type = ?
  AND day_bucket = ?
LIMIT ?;
```

Two templates for two valid read paths is a **controlled design**. The trade-off is that the application must write to both tables, managing write amplification, idempotency, and cross-read-model consistency. Prepared statements do not synchronize denormalized tables automatically.

**Rule of thumb:** add a CQL shape when a use case and schema support it—not a variant for every free-form API parameter. Nor is `ALLOW FILTERING` a substitute for partition keys in large reports.

## 8. `IN`, ID lists, and complexity beyond preparation

When an API accepts N items, some code generates:

```text
IN (?)
IN (?, ?)
IN (?, ?, ?)
...
```

Varying N alters the CQL text, potentially producing many prepared templates. In certain CQL statements and Cassandra versions, **binding a collection to `IN`** can curb variants; however, you must **test exact syntax** against your table, key types, and Java Driver version. Never assume every `IN`, collection, or query supports the same binding form.

Even with **a single prepared statement**, an `IN` clause spanning hundreds of partition keys still triggers heavy fan-out, coordinator load, and high latency. Always:

1. Validate ID count, deduplicate items, and verify tenant authorization.
2. Confirm `IN` is valid on the actual partition/clustering key.
3. Cap how many partitions a single request may touch.
4. Consider issuing single-partition queries with bounded concurrency.
5. Measure p95/p99, bytes read, page size, timeouts, and replica load.

**Fewer query shapes does not mean less data read.** Avoid optimizing cache entries while the CQL query still fans out across too many partitions.

## 9. Driver cache, server cache, and re-preparation

### 9.1. Caching exists on multiple sides

The **Java Driver** stores metadata/cached prepared statements and tracks node states. **Cassandra nodes** also need the corresponding prepared template to execute incoming prepared IDs. Each node maintains its own cache and state lifecycle.

```mermaid
flowchart TD
    A["Application: N query shapes"] --> B["Java Driver / CqlSession"]
    B --> C["Node A: prepared state"]
    B --> D["Node B: prepared state"]
    B --> E["Node C: prepared state"]
    F["Node restart / eviction / schema change"] --> C
    F --> D
    F --> E
    C --> G["Re-prepare when needed"]
    D --> G
    E --> G
```

A large catalog imposes costs across **multiple nodes**, especially with many application instances or cluster changes. Never estimate cost as a single prepare on a single client.

### 9.2. What does `UNPREPARED` mean?

When a node receives a prepared statement ID absent from its state, Cassandra can respond with **`UNPREPARED`**. The Java Driver can automatically re-prepare and retry when appropriate. Occasional re-preparation after a node restart can be normal; **continuous re-preparation** is a signal to investigate.

Check whether:

- Nodes are restarting, disconnecting, or being replaced frequently.
- The catalog generates unbounded query shapes causing cache churn/evictions.
- Schema migrations are occurring during peak traffic.
- Many app instances boot simultaneously, causing a burst of prepares.
- Driver versions, cache configs, or topology changed during a rollout.

Never write your own infinite retry loop around `UNPREPARED` errors. Rely on built-in driver handling, bound retries, and monitor the cluster.

### 9.3. Warm-up: helpful for small catalogs, risky for huge ones

Pre-preparing **hot-path queries** once the application connects can reduce first-request latency. However, if each instance prepares hundreds of variants, a simultaneous rollout can trigger a **thundering herd**:

```text
50 application instances
  x 500 query shapes / instance
  = 25,000 potential prepare calls
```

This number illustrates application-side volume, not necessarily exact network `PREPARE` count, since the driver performs caching, deduplication, and other optimizations.

The remedy is shrinking the catalog, preparing only genuinely needed templates, staggering deployments, bounding concurrent prepares, and tracking startup/readiness alongside p95/p99. Never let first requests spawn separate sessions and prepare simultaneously.

## 10. Request options can vary without creating new query shapes

`PreparedStatement` is the template; `BoundStatement` carries **values and configuration for a single execution**. Example:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

BoundStatement bound = latest.bind(deviceId, day, limit)
    .setPageSize(50)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

session.execute(bound);
```

`deviceId`, `day`, and `limit` are bound values; page size and consistency are request options. Changing page size or consistency on a bound statement **does not require changing the CQL text**.

| Input | Handling approach | What to guard |
| --- | --- | --- |
| UUID / tenant ID | Bind parameters | Right CQL type; tenant authorization |
| Date / bucket / timestamp | Bind parameters | UTC conventions and exact bucketing |
| `LIMIT` | Bind marker if supported by CQL | Upper bound enforced in API |
| TTL | Bind marker in supported CQL forms | Retention and tombstones |
| Page size | Bound statement option | Does not replace cursors or `LIMIT` |
| Consistency | Request option or profile config | Replication and SLOs |
| Timeout | Request option / config | API deadline and retry budget |
| Table / column names | Catalog / whitelist | Never use markers for identifiers |
| Sort direction | Whitelisted valid CQL templates | Clustering column constraints |

**Prepared statements do not automatically guarantee idempotency.** A counter increment or command generating a new ID per attempt can still duplicate writes after a timeout. Retries must obey business semantics, not just prepare mechanics.

## 11. Impact on repositories, `CassandraTemplate`, and `CqlTemplate`

Not every operation needs a hand-written prepared statement manager. Each API has a distinct role:

| Tool | Role | Query shape considerations |
| --- | --- | --- |
| `CassandraRepository` | CRUD, derived queries, `@Query` on entities | Avoid filter methods misaligned with schema; prefer stable query families |
| `CassandraTemplate` | Entity-mapped queries and updates | Avoid generating excessive predicate combinations or missing partition keys |
| `CqlTemplate` | Explicit CQL, Spring-style result mapping | Bind parameters; never interpolate per-request literals |
| `CqlSession` | Direct `PreparedStatement`, `BoundStatement`, request options | Reuse prepared templates across the session lifecycle |

Spring Data manages its own binding and execution pipeline. Exactly where and how it prepares/caches queries varies across library generations, so **do not assume every repository call re-prepares from scratch** or wrap it in an extra manual prepare layer without measuring.

For specialized queries needing fine-grained request options, an adapter injecting `CqlSession` with explicit prepared fields is appropriate. For routine CRUD/entity mapping, repositories/`CassandraTemplate` are easier to maintain.

Switching from repositories to the raw driver **does not turn a query missing its partition key into a good query**. Query cost, data modeling, and fan-out must still be solved at the right layer.

## 12. Measurement: distinguishing execution count from prepared shape count

A system running **100,000 executions from 5 templates** is completely different from one trying to prepare **100,000 near-unique templates**. Monitor both preparation and execution.

| Metric | Question to answer |
| --- | --- |
| Query families / catalog entries | How many intentional read/write paths exist? |
| Prepare call count per query family | Is preparation occurring on the request path? |
| Cache hit/miss and size (if exposed) | Is the cache experiencing churn or evictions? |
| Re-prepare / `UNPREPARED` | Node restarts, schema changes, or too many query shapes? |
| Prepare vs. execute p50/p95/p99 latency | Is overhead in preparation or actual CQL execution? |
| App and Cassandra CPU/memory/GC | Resource impact |
| Partitions/buckets and bytes/rows read | Is the query scanning too broadly? |
| Rolling deploy / restart load | Is startup causing a prepare spike across instances? |

**Exact metric names vary by driver version, Spring Boot version, and observability stack.** Do not assume every metric above exists under a fixed name. You can add adapter counters tracking declared CQL templates or prepare calls by fixed IDs like `events.latest` and `events.range`. Avoid logging CQL with interpolated sensitive data; never embed request IDs in CQL text just for tracing.

### Why is there no fixed formula for preparation cost?

Application count (`A`), template count (`Q`), and Cassandra node count (`N`) all influence preparation/re-preparation volume, yet **there is no exact `A × Q × N` formula for actual `PREPARE` messages sent** because of driver caching, deduplication, routing, on-demand re-preparation, and varying node states.

Use multiplication to reason about **growth dimensions**, then verify with real metrics and logs. More importantly, if `Q` is already small while latency remains high, inspect partition design, read volume, tombstones, and replica load instead of endlessly tweaking the prepared cache.

## 13. Process for controlling query shape count in a project

A pragmatic workflow:

1. **Inventory use cases:** which endpoints query by ID, date, status, or time range?
2. **Design tables around queries:** verify partition keys and clustering columns before writing CQL.
3. **Create a fixed named catalog:** `events.latest`, `events.range`, `events.byType`; cap template count.
4. **Bind varying values:** UUIDs, dates, `LIMIT`, timestamps, TTLs per supported syntax.
5. **Whitelist varying structure:** projections, table/column names, valid sort orders; never concatenate raw input.
6. **Reuse prepared fields:** prepare over the adapter lifecycle; never create `CqlSession` or re-prepare per HTTP request.
7. **Bound data volume:** page size, bucket count, fan-out, concurrency, and timeouts.
8. **Observe:** query shapes, prepare counts, re-prepares, p95/p99, and resource usage.
9. **Test on a representative cluster:** concurrency, multi-node setups, rolling restarts, and migrations.
10. **Review periodically:** remove unused templates and resist adding unverified "rare edge-case" variants.

### Checklist for a new query

- Which specific use case does this query serve?
- Does the `WHERE` clause supply the full partition key?
- Are all dynamic values bound rather than embedded in CQL text?
- Is a new template genuinely needed, or can an existing template serve?
- Are `LIMIT`, page size, cursors, and partition counts bounded?
- Are additional read models, consistency policies, or retry/idempotency logic needed?
- Have integration tests executed the real CQL against Cassandra?

## 14. Testing with the Java Driver and real Cassandra

### 14.1. Unit tests: preventing unbounded template creation

Test structural invariants:

- Two different `deviceId` values still select the exact same `LATEST_CQL`.
- Different dates or limits only change **bound values**.
- Invalid limit inputs are rejected.
- No query text is constructed by concatenating UUIDs, dates, or tenants.
- Non-whitelisted filters and sort orders are rejected.
- `BoundStatement` is never shared as mutable parameter state across requests.

Unit tests do not need Cassandra to verify a fixed catalog, though **they cannot prove the CQL itself is valid on the server**.

### 14.2. Integration tests: verifying CQL and bind types

With `telemetry.events_by_device_day` on a Cassandra test instance:

1. Prepare official templates and confirm table, columns, and marker types validate.
2. Bind `UUID`, `LocalDate`, `Instant`, and `int` across multiple value sets.
3. Insert two events with identical timestamps but distinct `event_id`; verify uniqueness and clustering order.
4. Run a `LIMIT 120` query with a smaller page size and observe multi-page fetching.
5. Test empty partitions, mismatched dates, and `[from, to)` windows across day boundaries.
6. Test the `byType` query on its dedicated read-model table rather than filtering `event_type` on the wrong table.
7. Perform a rolling restart of one node in a multi-node test cluster to observe re-preparation.
8. Run concurrent requests; compare query shape counts and p95/p99 before/after improvements.

Do not treat a single-node Cassandra integration test as sufficient proof of distributed re-preparation, consistency, and failover.

### 14.3. Investigation scenario

**Symptom:** after every deploy, the first minute shows high latency; the app uses `PreparedStatement`, yet logs show prepare counts climbing rapidly.

**Hypothesized cause:** before preparing, code prepends a **comment carrying the request ID** or tenant ID to the CQL text. Every request produces a new string even though the business query never changes.

**Fix:** keep the CQL template static and move request IDs into tracing/logging context; bind tenant and parameters; add template-count metrics; re-test startup and p95/p99. If the issue persists, investigate node re-preparation, cache churn, schema migrations, and load.

## 15. Hands-on exercises

**Exercise 1 — Fix the anti-pattern:** A developer calls `session.prepare("... day_bucket = '" + day + "' LIMIT " + limit)` on every request. Rewrite it using one fixed prepared CQL template and bound values. Explain the safety and resource benefits.

**Exercise 2 — Count templates:** An application has 6 reports, 4 filter variants, 3 projections, and 200 tenant IDs concatenated as literals. Estimate the potential CQL string count and compare it with binding tenant ID. Why is this only a theoretical combination count?

**Exercise 3 — Query catalog:** An API has three modes: "latest by day," "within a time range," and "by event type." Design at most three valid templates and the CQL tables serving each form; mark which parts use bind markers.

**Exercise 4 — `IN` and fan-out:** An API receives 1,000 device IDs. Why is reducing `IN` template count not enough for a healthy query? Propose an ID cap and a way to run multiple single-partition queries with bounded concurrency.

**Exercise 5 — Node restart:** After restarting a Cassandra node, some requests re-prepare. Contrast normal recovery with sustained cache churn, and pick metrics/logs to tell them apart.

**Exercise 6 — Concurrent requests:** Two requests share a `PreparedStatement` field with different device IDs. Why is sharing the prepared template safe, and why must each create its own `BoundStatement`?

**Exercise 7 — Paging:** A CQL query has `LIMIT 200` and the bound statement sets page size 50. How do you return 50 rows per page with a cursor, and why is looping through the entire `ResultSet` unsuitable for an API needing only one page?

### Self-check

1. How does a "query shape" differ from "bound values"?
2. Why does embedding IDs or dates into CQL inflate potential prepared statements?
3. Who owns `PreparedStatement` and who creates `BoundStatement`?
4. Does `PreparedStatement` change Cassandra's partition key requirements?
5. Can bind markers replace table/column names and arbitrary operators?
6. What events can trigger re-preparation?
7. When does warming up prepared statements help, and when does it create a load spike?
8. Does having fewer query shapes mean reading fewer partitions?
9. Do request options like page size or consistency require changing CQL text?
10. What checks confirm that prepared statement optimization actually helps?

## Conclusion

**Prepared statements deliver value when query templates are bounded and varying values are bound separately per execution.** `PreparedStatement` represents the query template, whereas `BoundStatement` holds values and request options for each call. Concatenating literal tenants, dates, UUIDs, `LIMIT`s, or dynamic comments multiplies query shapes, risking prepare overhead, memory/cache churn, and cluster re-preparation. Build a bounded query catalog, use bind markers, govern syntactic variants, and measure both the Java Driver and Cassandra nodes. In Spring Data Cassandra, **partition keys, clustering columns, actual bytes read, paging, consistency, and retries** still govern correctness and real-world performance: optimizing the prepared cache never replaces query-driven table design.