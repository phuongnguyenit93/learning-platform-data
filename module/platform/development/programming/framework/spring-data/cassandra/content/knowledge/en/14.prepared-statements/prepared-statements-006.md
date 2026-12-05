# Table Names, Column Names, and Query Parameter Limits

In **Spring Data Cassandra**, prepared statements let an application execute the same CQL query many times with different values without concatenating user data directly into the query string. However, a common misconception is thinking `?` can stand in for **any part** of CQL—from values to table names, column names, or `ORDER BY`. That is not true.

When using Apache Cassandra through `CqlSession`, `CqlTemplate`, `CassandraTemplate`, or repositories, you must distinguish **bindable values** from **query structure that must be fixed beforehand**. This lesson in the **Prepared statement** chapter focuses on those limits, how to handle dynamic table/column selection safely, and the impact of excessive CQL variants on correctness, performance, and operations.

## 1. What does a prepared statement actually prepare?

A CQL statement has two parts:

- **Structure:** `SELECT`, keyspace/table names, column lists, operators, `ORDER BY`, key predicates, and overall statement shape.
- **Values:** tenant IDs, target dates, order IDs, row limits, or updated column values—in **positions where CQL grammar permits bind markers**.

With a prepared statement, the application sends a CQL query containing bind markers to Cassandra to be prepared. The server parses the statement against the **current schema**, determining variable metadata and result metadata. On each execution, the application builds a `BoundStatement` with **type-compatible values** and executes the prepared query structure.

```mermaid
flowchart TD
    A["Fixed CQL: FROM table, WHERE column = ?"] --> B["CqlSession.prepare()"]
    B --> C["PreparedStatement + metadata"]
    C --> D["bind(tenant, day, limit)"]
    C --> E["bind(other tenant, other day, other limit)"]
    D --> F["BoundStatement"]
    E --> G["BoundStatement"]
    F --> H[("Apache Cassandra")]
    G --> H
    I["Need to switch table/column?"] --> J["Pick another CQL from allowlist"]
    J --> B
```

**Core point:** bind markers are placeholders for **data values**, not a mechanism to substitute CQL language tokens after parsing. The server must know which table it is reading and which columns it is comparing before it can enforce value types.

## 2. Illustrative table: query with a known partition key

Suppose the system stores events by tenant and UTC day:

```sql
CREATE TABLE audit_events_by_tenant_day (
    tenant_id   text,
    event_day   date,
    event_id    timeuuid,
    actor_id    text,
    event_type  text,
    payload     text,
    PRIMARY KEY ((tenant_id, event_day), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

In this table:

1. `(tenant_id, event_day)` is the **composite partition key**, locating the partition.
2. `event_id timeuuid` is the **clustering column**, enabling chronological order within a partition when IDs are generated with proper `timeuuid` semantics.
3. `actor_id` and `event_type` are **regular columns**. Adding `WHERE actor_id = ?` does not turn that column into a key or create an index.

A CQL query matching the access pattern "20 newest events for a tenant on a given day":

```sql
SELECT event_id, actor_id, event_type, payload
FROM audit_events_by_tenant_day
WHERE tenant_id = ?
  AND event_day = ?
LIMIT ?;
```

Here **table and column names are fixed**, while tenant, day, and row limit are passed as values. `LIMIT` accepts a bind marker in the common CQL versions illustrated; when targeting a specific Cassandra version, verify your cluster's syntax and cap `limit` in the service.

## 3. What can and cannot be bound

| Position | Example | Can use bind marker? | Explanation |
| --- | --- | --- | --- |
| Value in `WHERE` | `tenant_id = ?` | **Yes** | The server already knows `tenant_id` has type `text` |
| `INSERT` values | `VALUES (?, ?, ?)` | **Yes** | Target columns are already declared |
| Value in `UPDATE` | `SET event_type = ?` | **Yes** | Binds the value to write |
| Result limit | `LIMIT ?` | **Yes, when CQL syntax supports it** | Marker represents an integer, not a keyword |
| Elements of `IN` | `id IN (?, ?, ?)` | **Yes, at valid value positions** | The shape and marker count remain part of the CQL |
| Collection filter value | `tags CONTAINS ?` | **Yes, if WHERE/index is valid** | Binding a value does not make an unindexed query valid |
| Table name | `FROM ?` | **No** | Table name is an identifier needed at prepare time |
| Keyspace name | `FROM ?.audit_events` | **No** | Keyspace is also an identifier |
| Column names after `SELECT` | `SELECT ? FROM ...` | **Not for choosing column names** | Markers cannot replace the projection column list |
| Column name in `WHERE` | `WHERE ? = 'tenant-a'` | **Not for choosing columns** | Column position belongs to CQL structure |
| Operator | `WHERE id ? ?` | **No** | `=`, `<`, `>`, `IN` are syntax, not values |
| Column name and sort direction | `ORDER BY ? ?` | **No** | Must explicitly state clustering column and `ASC`/`DESC` |
| Entire `WHERE` clause | `WHERE ?` | **No** | Cannot bind a CQL fragment like a string value |

Do not infer from this table that every `?` syntax is valid in every position. CQL imposes additional restrictions based on statement kind, server version, column type, primary keys, and indexes. **Bind markers solve value passing; they do not remove Cassandra's query rules.**

## 4. Java Driver 4 example: prepare once, bind many times

With Java Driver 4, a service can use `CqlSession`, `PreparedStatement`, and `BoundStatement`:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

public final class AuditEventReader {
    private final CqlSession session;
    private final PreparedStatement findInDay;

    public record AuditBrief(UUID eventId, String actorId, String eventType) {}

    public AuditEventReader(CqlSession session) {
        this.session = session;
        this.findInDay = session.prepare(
            "SELECT event_id, actor_id, event_type " +
            "FROM audit_events_by_tenant_day " +
            "WHERE tenant_id = ? AND event_day = ? LIMIT ?");
    }

    public List<AuditBrief> findRecent(
            String tenantId, LocalDate day, int limit) {
        if (tenantId == null || tenantId.isBlank() || day == null) {
            throw new IllegalArgumentException("Missing partition key");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be between 1 and 100");
        }

        BoundStatement bound = findInDay.bind(tenantId, day, limit);
        ResultSet result = session.execute(bound);

        List<AuditBrief> events = new ArrayList<>();
        for (Row row : result) {
            events.add(new AuditBrief(
                row.getUuid("event_id"),
                row.getString("actor_id"),
                row.getString("event_type")));
        }
        return events;
    }
}
```

Notable characteristics:

- The CQL statement is prepared **once over the reader object's lifecycle**, rather than re-prepared on every HTTP request.
- `String`, `LocalDate`, and `int` values are bound in `?` order; the driver knows the corresponding CQL types from statement metadata.
- `PreparedStatement` can be safely reused across requests; each bind produces a statement with its own values. Never share a mutable builder and overwrite data across threads.
- Manage `CqlSession` as a shared resource in the Spring application; do not open and close a session for every read.
- A `timeuuid` in `Row` can be read as a `UUID`, whereas a type-v4 `UUID.randomUUID()` **is not** a valid timeuuid value to write into a `timeuuid` column. This example only reads stored IDs.

The example assumes the keyspace/schema is already deployed and the session has an appropriate default keyspace. In multi-keyspace systems, explicitly qualify approved paths such as `FROM audit.audit_events_by_tenant_day` if the example keyspace is named `audit`; note that this is **a different CQL statement** from the unqualified one.

### Preparing does not mean the query is efficient

Even when a statement is prepared and bound properly, a query lacking the full partition key, using `ALLOW FILTERING` on a large dataset, or reading across many partitions can still be slow. Prepared statements do not replace query-driven table design, paging/consistency control, or measuring Cassandra p95/p99 latency.

## 5. Invalid examples: table names and column names

Look at these ideas:

```sql
-- INVALID for replacing a table name:
SELECT event_id FROM ? WHERE tenant_id = ?;

-- INVALID for replacing a column name in WHERE:
SELECT event_id FROM audit_events_by_tenant_day
WHERE ? = ?;

-- DO NOT use a marker to replace a column name in SELECT:
SELECT ? FROM audit_events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?;

-- INVALID for binding keywords and sort direction:
SELECT event_id FROM audit_events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY event_id ?;
```

These examples illustrate **structural elements that cannot be parameterized**, not statements to run in production. For instance, `SELECT ?` is not a way to tell Cassandra to fetch a column whose name equals the bound value; even if some expression syntax were accepted in another context by a given version, it still **does not turn a marker into an identifier**.

Technical reason: during `prepare()`, Cassandra must look up table metadata, resolve columns, validate types, and determine the access path. If the table and column names were only known at `bind()` time, the preparation phase would lack that information.

## 6. When you need dynamic table selection: use an allowlist, not raw input concatenation

A requirement may allow users to choose between active and archived data. Suppose there are two **pre-designed tables with compatible schemas**:

```text
audit_events_by_tenant_day
audit_events_archive_by_tenant_day
```

Assume the archive table has already been created by controlled migrations. Even when selecting the table per request, **never** concatenate an arbitrary `tableName` string from the API into `FROM `. Instead, choose only from a set of names **known at compile time**:

```java
public enum EventSource {
    LIVE("audit_events_by_tenant_day"),
    ARCHIVE("audit_events_archive_by_tenant_day");

    private final String table;

    EventSource(String table) {
        this.table = table;
    }

    public String table() {
        return table;
    }
}
```

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.EnumMap;
import java.util.Map;

public final class MultiSourceReader {
    private final Map<EventSource, PreparedStatement> prepared;

    public MultiSourceReader(CqlSession session) {
        this.prepared = new EnumMap<>(EventSource.class);
        for (EventSource source : EventSource.values()) {
            // source.table() comes strictly from allowlist constants,
            // NEVER from an arbitrary user-supplied string.
            String cql = "SELECT event_id, actor_id, event_type " +
                    "FROM " + source.table() + " " +
                    "WHERE tenant_id = ? AND event_day = ? LIMIT ?";
            prepared.put(source, session.prepare(cql));
        }
    }

    public PreparedStatement statementFor(EventSource source) {
        PreparedStatement statement = prepared.get(source);
        if (statement == null) {
            throw new IllegalArgumentException("Unsupported data source");
        }
        return statement;
    }
}
```

The application still uses bind markers for `tenantId`, `eventDay`, and `limit` when executing the chosen statement. The key point is that the user selects **an approved business option**, and the server maps that option to **a known CQL structure**.

Rules to stay safe:

1. Never use raw input values as table names, column names, or keyspace names.
2. An **allowlist** is an application-owned list of valid identifiers or CQL queries, not just a regex permitting alphanumeric characters.
3. Enforce user authorization on both **tenant** and **data source**. Safely bound CQL does not enforce business authorization by itself.
4. Avoid creating **a separate table per tenant** just for dynamic querying. That bloats schema metadata; putting `tenant_id` in the partition key is usually easier to manage when it fits the access pattern.
5. If two tables do not share compatible schemas, do not force them into the same query just because column names look similar; separate the CQL statements and mappings accordingly.

### Quoting identifiers does not make untrusted input trustworthy

CQL distinguishes unquoted identifiers from double-quoted identifiers (e.g., `"MixedCaseTable"`). Quoting exists to represent **known names** with uppercase letters or special characters per CQL rules, **not** as a workaround to allow arbitrary table names from requests. For system-managed tables, prefer simple, consistent names that require no special quoting.

## 7. Dynamic column selection, filtering, and sort direction

A reporting API may let users choose a subset of fields. Instead of trying to bind column names with `?`, pick from a set of **fixed projections**:

```java
public enum EventProjection {
    BRIEF("event_id, event_type"),
    DETAILS("event_id, actor_id, event_type, payload");

    private final String columns;

    EventProjection(String columns) {
        this.columns = columns;
    }

    public String columns() {
        return columns;
    }
}
```

```java
String statementText =
        "SELECT " + projection.columns() +
        " FROM audit_events_by_tenant_day " +
        "WHERE tenant_id = ? AND event_day = ? LIMIT ?";
```

`projection` must be mapped from input to a predefined `EventProjection`; never pass a client-supplied string like `"event_id, payload"` directly. Match the selected columns to the corresponding `RowMapper`—`BRIEF` lacks `payload`, so reading `payload` on that projection is a mapping error.

Similarly, if the UI supports "newest" or "oldest," do not bind `ASC`/`DESC` direction:

```java
String newest = "SELECT event_id, event_type " +
        "FROM audit_events_by_tenant_day " +
        "WHERE tenant_id = ? AND event_day = ? " +
        "ORDER BY event_id DESC LIMIT ?";

String oldest = "SELECT event_id, event_type " +
        "FROM audit_events_by_tenant_day " +
        "WHERE tenant_id = ? AND event_day = ? " +
        "ORDER BY event_id ASC LIMIT ?";
```

With the given schema, `event_id` is a clustering column and the query constrains the full partition key, so both directions are valid CQL sort paths. However, **you cannot arbitrarily add `ORDER BY actor_id`**: `actor_id` is a regular column with no clustering order for Cassandra to use. If business logic requires sorting by actor, you need another access pattern/read table or purposeful in-memory sorting on a bounded result set.

For operators (`=`, `<`, `>`, `IN`), select **a verified CQL template** for each valid filter. Never bind a fragment `"actor_id = ?"` as the value of `WHERE ?`. Predicates on non-key columns must still fit the schema or indexes; choosing from an allowlist does not guarantee Cassandra will accept an invalid query.

## 8. `IN` with a variable number of parameters

An API receiving a list of IDs may need to query:

```sql
SELECT event_id, event_type
FROM audit_events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND event_id IN (?, ?, ?);
```

The three markers after `IN` represent **three bound values**, not column names or an entire expression. When the number of IDs changes, the number of markers in this query form also changes:

```text
IN (?)               → one CQL structure
IN (?, ?)            → a different CQL structure
IN (?, ?, ?)         → yet another CQL structure
```

Consequently, preparing a separate CQL statement for **every possible list length** easily creates many entries in client and server prepared statement caches. Some CQL/driver versions also support binding a collection to `IN`; verify the exact syntax, metadata, and cluster limits rather than extrapolating from SQL.

If you build marker placeholders dynamically, build them strictly from a **controlled element count**, while every ID remains a bound parameter:

```java
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public PreparedStatement prepareForIds(
        CqlSession session, List<UUID> eventIds) {

    if (eventIds == null || eventIds.isEmpty()
            || eventIds.size() > 20
            || eventIds.stream().anyMatch(id -> id == null)) {
        throw new IllegalArgumentException("Only 1..20 valid UUIDs allowed");
    }

    String placeholders = String.join(
            ", ", Collections.nCopies(eventIds.size(), "?"));
    String cql = "SELECT event_id, event_type " +
            "FROM audit_events_by_tenant_day " +
            "WHERE tenant_id = ? AND event_day = ? " +
            "AND event_id IN (" + placeholders + ")";

    // Example only prepares the shape; callers must bind
    // tenantId, eventDay, and each UUID in marker order.
    return session.prepare(cql);
}
```

This example focuses on **the boundary between structure and values**, not an optimal pattern for calling `prepareForIds()` on every request. In production, **reuse actually needed CQL shapes**, cap the ID count, and consider small batches or appropriate driver options. If the list is very large, revise the query contract instead of constructing a massive `IN` clause.

Also, `IN` on a clustering key **does not permit skipping partition key rules**: here the CQL still fixes `tenant_id` and `event_day`. `IN` does not provide a free cluster-wide search path. With `IN` over multiple partition keys, read paths and tail latency grow with fan-out.

## 9. Named bind markers are still not column names

Besides positional `?` markers, CQL/Java Driver also supports **named bind markers** in valid positions. Example:

```sql
SELECT event_id, event_type
FROM audit_events_by_tenant_day
WHERE tenant_id = :tenant
  AND event_day = :day
LIMIT :max_rows;
```

Using names `tenant`, `day`, and `max_rows`, the application still binds **values** to variables defined in statement metadata. For example:

```java
import java.time.LocalDate;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

BoundStatement bound = prepared.boundStatementBuilder()
        .setString("tenant", "tenant-a")
        .setLocalDate("day", LocalDate.of(2026, 11, 25))
        .setInt("max_rows", 30)
        .build();
```

`prepared` in this snippet is a `PreparedStatement` created from the **CQL with named markers shown above**. `tenant` and `day` are bind marker names, **not** dynamic column names; the CQL columns remain `tenant_id` and `event_day`.

Named markers improve readability, especially when a statement has many parameters of the same type. Keep marker names consistent, avoid accidental name collisions, and verify your driver version's binding behavior if a marker name appears more than once.

## 10. Relationship among `CqlTemplate`, `CassandraTemplate`, and repositories

Spring Data Cassandra layers serve different abstraction levels:

| API Layer | Related operations | Who determines table/column names? |
| --- | --- | --- |
| Java Driver `CqlSession` | `prepare`, `bind`, `execute` | CQL string supplied by code |
| `CqlTemplate` | Execute CQL, map `Row` via `RowMapper` | CQL string/statement supplied by code |
| `CassandraTemplate` | `select`, `insert`, `update` on entities/queries | Mostly from `@Table`, `@Column`, and `Query` mappings |
| `CassandraRepository` | CRUD and defined queries | From entity metadata, configured methods/queries |

In `CqlTemplate`, you typically write `FROM table_name` and the column list yourself. In `CassandraTemplate`, the framework can generate CQL from entity metadata. Yet **no API layer lets a bind marker turn into a table name or column name**.

Example `CqlTemplate` call using a pre-built statement with bound values:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public record AuditItem(UUID eventId, String eventType) {}

public List<AuditItem> queryOneDay(
        CqlTemplate cql, String tenantId, LocalDate day) {

    SimpleStatement stmt = SimpleStatement.builder(
            "SELECT event_id, event_type " +
            "FROM audit_events_by_tenant_day " +
            "WHERE tenant_id = ? AND event_day = ? LIMIT 30")
            .addPositionalValues(tenantId, day)
            .build();

    return cql.query(stmt, (row, index) ->
            new AuditItem(row.getUuid("event_id"),
                          row.getString("event_type")));
}
```

**Distinction:** `SimpleStatement` carrying bound values like this separates values from the CQL string; it is **not automatically equivalent** to a `PreparedStatement` prepared via `CqlSession.prepare()` and reused on the server. If the goal is optimizing repeated read paths, verify the actual statement preparation and reuse behavior of your driver and stack.

Likewise, `@Query` in repositories uses Spring Data's own placeholder conventions (such as `?0`, `?1` for method parameters in certain query styles). That is how the framework binds **values**, not a way to parameterize dynamic table names. When designing queries, distinguish Spring Data placeholders from CQL/driver `?` or `:name` markers.

## 11. Prepared statement cache, schema changes, and operations

Preparing statements avoids repeating part of CQL parsing, but too many differently shaped queries also carry costs:

- **Cache cardinality:** CQL statements differing in table/column names, projections, `ORDER BY`, or `IN` marker counts become distinct prepared statements. Generating unbounded variants from user input puts pressure on memory and caches.
- **Server and client:** the driver tracks prepared statement info on the client, while participating Cassandra nodes also need the prepared metadata; a statement prepared once does not stay cached on every node forever.
- **Node restart/failover:** a node may lose its cached prepared state. The driver typically handles re-preparation automatically when needed; the system must still monitor errors and apply retry policies.
- **Schema migration:** adding/dropping/altering columns or tables can make a prepared statement's metadata incompatible. Run migrations sequentially, wait for schema agreement, test read/write paths, and update statements/caches when structure changes.
- **Parameter types:** use matching CQL and Java types. For example, a `date` column is typically bound with `LocalDate`; a `timeuuid` column requires the right UUID variant, not an arbitrary string.
- **Do not prepare per request:** when the query shape is fixed, prepare once and reuse. Calling `session.prepare` repeatedly does not offer the clarity or benefits of holding a prepared reference.

Re-preparing after a schema change does not replace **compatibility testing between application versions and schema**. If older code references a dropped column, re-preparing will still fail because the CQL is no longer valid.

### Setting limits at the API boundary

In a multi-tenant system, an endpoint allowing arbitrary tables, `IN` list sizes, `ORDER BY` columns, and `LIMIT` values creates both security vulnerabilities and operational load. A sound API contract offers finite choices:

- A pre-approved set of **views** and **projections**.
- Caps on `LIMIT` and `IN` element counts.
- Server-side tenant authorization, never trusting a client-supplied `tenant_id` blindly.
- Timeouts, page sizes, consistency, and concurrency matching SLAs.
- Logging query shapes and performance metrics without recording sensitive data in bound values.

This turns a predictable query set into genuinely effective prepared statements, rather than treating dynamic CQL as an unconstrained general-purpose query engine.

## 12. Common errors and how to tell them apart

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `SELECT ... FROM ?` gives syntax error | Table name is not a bindable value | Use fixed table names / allowlist |
| `WHERE ? = ?` cannot select a column | Bind markers do not replace identifiers | Write explicit column names in CQL templates |
| `ORDER BY event_id ?` is rejected | Cannot bind `ASC`/`DESC` | Use two fixed CQL queries if sorting is valid |
| `PreparedStatement.bind` type error | Java value does not match CQL metadata | Check column, `LocalDate`/`UUID`, and marker order |
| Prepared query is slow | Bad partition key/index/filter or excessive fan-out | Inspect access pattern and cluster resources |
| Too many prepared cache entries | Too many tables, projections, or marker counts | Restrict query shapes and reuse statements |
| Statement fails after migration | Columns/tables or metadata changed | Check schema agreement and query compatibility |
| Safe binding still leaks another tenant's data | Missing authorization checks | Derive tenant from authenticated context and enforce access |
| `IN` returns rows out of input order | No global ordering guarantee | Sort per contract in app layer or redesign table |
| Large `LIMIT` causes heavy load | Bound with right type, but value wasn't validated | Cap row counts in service and design paging |

When diagnosing failures, separate **syntax or schema errors during prepare**, **type/value errors during bind**, and **data access errors during execute**. Never convert every exception into "record not found"; a timeout or schema error is a distinct incident requiring observability.

## 13. Checklist and exercises

Before accepting a new prepared statement:

1. **Clear query contract:** what does the query read, what filters does it need, and how many rows may it return?
2. **Schema matches CQL:** keyspace/table, columns, partition key, and clustering order align with the access pattern.
3. **Bind data only:** never put table names, column names, operators, or sort directions into markers.
4. **Allowlist dynamic structure:** views, projections, and sort directions are controlled in code, never raw strings.
5. **Right types and order:** pass `LocalDate`, `UUID`, `String`, and numbers matching prepared metadata.
6. **Reuse shapes:** do not prepare on every request; avoid unbounded CQL variants.
7. **Operational bounds:** cap `LIMIT`, `IN` length, paging, and concurrency.
8. **Test on a real cluster:** measure p95/p99, verify node restarts, schema migrations, and consistency/index errors.

**Scenario A — Table selection:** An API receives `table=orders_by_tenant` and a developer tries writing `SELECT * FROM ? WHERE tenant_id = ?`. Can this be fixed by wrapping the marker in quotes?

**Suggested answer:** No. A table name is an identifier, not a bind value. Build an allowlist of approved tables or predefined CQL queries; continue binding `tenant_id` as a value.

**Scenario B — Dynamic column filter:** A user picks `filterField=actor_id` or `filterField=event_type`. A developer writes `WHERE ? = ?`. What should be done?

**Suggested answer:** Select a concrete CQL query from an approved field list, then verify schema/indexes or design dedicated query tables per field. Only the right-hand value is bound; not every field can be filtered efficiently on the same table.

**Scenario C — Sorting:** An API supports `sort=ASC|DESC` on `event_id`. Should you write `ORDER BY event_id ?`?

**Suggested answer:** No. Use two verified CQL templates `ORDER BY event_id ASC` and `ORDER BY event_id DESC`, chosen via a server-side enum, then bind tenant, day, and limit. Both are valid only when clustering order and partition filters permit them.

**Scenario D — Caching:** An endpoint receives 1 to 5,000 UUIDs and generates a different prepared CQL statement for every `IN` size. What problems can arise?

**Suggested answer:** Query shape count spikes, causing cache pressure, high fan-out, and tail latency. Cap ID counts, batch within concurrency budgets, reuse a few fixed shapes, or evaluate collection binding if supported by your Cassandra version.

## Conclusion

In Cassandra prepared statements, **query values** and **CQL structure** are two distinct categories of input. `?` and named markers bind data safely with type checking, but **cannot replace table names, column names, keyspaces, operators, or `ORDER BY` directions**. When an application needs dynamic query structure, use an **allowlist of verified CQL templates or identifiers** while continuing to bind values separately.

In Spring Data Cassandra, picking among `CqlSession`, `CqlTemplate`, `CassandraTemplate`, or repositories does not change that principle. **Design queries around partition keys → define valid CQL structures → prepare and reuse → bind the right types → control paging, consistency, and performance** is the workflow that keeps applications safe with predictable access costs.
