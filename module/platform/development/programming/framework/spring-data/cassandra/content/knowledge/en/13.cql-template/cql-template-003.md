# Valid Partition Key and Clustering Range Conditions in CQL and CqlTemplate

## 1. Why Understanding Cassandra's WHERE Conditions Matters

In **Apache Cassandra**, efficient queries typically start from the **partition key** and continue with the **clustering columns**. Unlike familiar assumptions from relational databases, simply having a table and adding an expression to `WHERE` does not mean Cassandra can quickly find matching rows.

With **Spring Data Cassandra**, an application can call repositories, `CassandraTemplate`, or `CqlTemplate` to execute CQL. Regardless of which API is used, **Cassandra's query rules do not change**. If a condition omits part of the partition key, filters out of clustering order, or requests sorting beyond what the schema supports, the result can be a CQL error or a query that must filter huge amounts of data.

This lesson belongs to the **CQL and CqlTemplate** chapter, focusing on:

1. **Equality** conditions on the full partition key, including composite partition keys.
2. **Clustering prefix** conditions: leading columns compared with equality, followed optionally by a range on the next column.
3. Expressing **half-open time intervals**, `LIMIT`, `ORDER BY`, and bound parameters.
4. Invalid/unsuitable cases such as omitting part of the partition key, filtering on regular columns, or using `ALLOW FILTERING` to mask bad design.
5. Implementing the same rules with `CqlTemplate`, handling empty results, paging, and application-level errors.

The goal is not just writing valid CQL, but also **explaining why the query only needs to read a pre-located subset of data** rather than turning into a cluster-wide scan.

## 2. Example Table: Events by Tenant and Day

Suppose an API has two access patterns:

- Read the **50 newest events** for a tenant on a given day.
- Read events **within a time range** for that same tenant/day, with optional pagination.

A query-driven table design:

~~~sql
CREATE TABLE events_by_tenant_day (
    tenant_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    category text,
    payload text,
    PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

| Column | Role | Query Implications |
| --- | --- | --- |
| `tenant_id` | Partition key component 1 | When looking up a partition, the tenant must be known |
| `event_day` | Partition key component 2 | When looking up a partition, the exact day must be known |
| `occurred_at` | First clustering column | Can be bounded by time **after the partition is identified** |
| `event_id` | Second clustering column | Disambiguates events at the same timestamp; can be constrained when the preceding clustering column is suitably constrained |
| `category`, `payload` | Regular columns | Do not automatically create an access path for arbitrary `WHERE` filtering |

The clause `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)` has two pairs of parentheses: the inner pair defines the **composite partition key**. Cassandra computes the token from the **entire `(tenant_id, event_day)` pair**, and then rows within the same partition are organized by the clustering key.

~~~mermaid
flowchart TD
    A[WHERE tenant_id = T AND event_day = D] --> B[Locate one partition using the full partition key]
    B --> C[Rows sharing tenant and day]
    C --> D[Clustering: occurred_at DESC]
    D --> E[Tie-break: event_id ASC]
    E --> F[Apply time range and LIMIT]
~~~

For a very large tenant, partitioning by day can still produce large or hot partitions; the application must measure actual partition sizes and write loads. The table above is an **illustrative example for learning the rules**, not a guarantee of fitness for every system.

## 3. First Rule: Specify the Full Partition Key

### 3.1. Querying Exactly One Partition

In the example table, the standard condition is:

~~~sql
SELECT event_id, occurred_at, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 50;
~~~

The two `?` symbols are **bind markers**. When valid parameter values are bound, Cassandra identifies the partition to read and fetches up to 50 rows in the table's default clustering order. No `ALLOW FILTERING` is needed.

Semantically equivalent, with concrete values for a given day:

~~~sql
SELECT event_id, occurred_at, category
FROM events_by_tenant_day
WHERE tenant_id = 11111111-1111-4111-8111-111111111111
  AND event_day = '2026-11-25'
LIMIT 50;
~~~

The literal example is for illustration only. In an application, always **bind parameters**, never concatenate date/UUID strings from HTTP requests directly into CQL.

### 3.2. What Is the Problem with Missing Part of the Partition Key?

The following ideas are **not valid partition-locating queries along this table's normal read path**:

~~~sql
-- Missing event_day: only part of the composite partition key is known.
SELECT * FROM events_by_tenant_day
WHERE tenant_id = ?;

-- Missing tenant_id: cannot locate a partition from the day alone.
SELECT * FROM events_by_tenant_day
WHERE event_day = ?;

-- A clustering column cannot substitute for the partition key.
SELECT * FROM events_by_tenant_day
WHERE occurred_at >= ?;
~~~

Without an index or special access path, Cassandra typically **rejects** these queries because it cannot locate the partition from the primary key; some forms might be accepted if `ALLOW FILTERING` is forced, but they must scan and filter, which does not make the query efficient.

**A composite partition key is not a composite index whose prefix can be used arbitrarily.** `tenant_id` by itself does not identify a single partition because the same tenant can have many `event_day` values.

### 3.3. Can IN Be Used with the Partition Key?

CQL supports some forms of `IN` conditions on key components depending on the Cassandra version and primary key structure. However, using `IN` typically equates to requesting **multiple partitions/key values**, which can generate multiple replica reads. Do not treat `IN` as a default solution for “find all events of a tenant across the entire year.”

If a UI screen needs a **multi-day** range, there are three approaches to evaluate:

1. Execute a bounded set of **per-day partition queries** for known days and merge results in the application, bounding day count and concurrency.
2. Design an additional table serving the exact multi-day query, with a partition key/bucket sized for query frequency and data volume.
3. Use a dedicated search/analytics engine if flexible scanning across large datasets is required.

Returning `List<Event>` from a Java API does not automatically create an efficient cross-partition access path.

## 4. Second Rule: Clustering Columns Form an Ordered Prefix

With the clustering key ordered as:

~~~text
occurred_at  ->  event_id
     C1             C2
~~~

Once the **partition key is specified**, queries can use a leading prefix of the clustering key.

### 4.1. Equality Condition on the First Clustering Column

~~~sql
SELECT event_id, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at = ?;
~~~

This query can return **multiple events at the same timestamp** if `event_id` differs. If you want strictly one row, include `event_id`:

~~~sql
SELECT category, payload
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at = ? AND event_id = ?;
~~~

This is a lookup by the **full primary key**: at most one row. Do not skip `event_id` just because timestamps usually differ; multiple events can still share the exact same millisecond timestamp.

### 4.2. Range Condition on the First Clustering Column

Suppose you need all events **from 09:00 up to before 10:00** UTC:

~~~sql
SELECT event_id, occurred_at, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 50;
~~~

This condition only scans **a range within a known partition**. Both comparisons apply to the **same first clustering column** `occurred_at`, so no other days or tenants need to be scanned.

Prefer **half-open intervals**:

\[
[fromInclusive,\;toExclusive)
\]

For example: `2026-11-25T09:00:00Z` ≤ `occurred_at` and `occurred_at` < `2026-11-25T10:00:00Z`. When splitting consecutive windows, an event at exactly 10:00 belongs to the next window rather than being counted twice.

### 4.3. Range Condition on the Second Clustering Column

If the first clustering column is constrained with **equality** to a single timestamp:

~~~sql
SELECT event_id, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at = ?
  AND event_id > ?;
~~~

Here `occurred_at` pins the group sharing that timestamp, and the range on `event_id` applies to the next clustering column. This illustrates an **equality prefix followed by a range**.

Conversely, when `occurred_at` already has a **multi-value range**, do not additionally constrain `event_id = ?` as if Cassandra can use every clustering column independently:

~~~sql
-- Not a standard sequential clustering-key query pattern:
SELECT * FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at >= ?
  AND event_id = ?;
~~~

In query-first design, this case typically requires extra filtering or a different access pattern. Do not use `ALLOW FILTERING` just to make the query accepted: constraining a later clustering column **while an earlier column is a range** no longer defines a simple contiguous slice in key order.

### 4.4. Table of Common Condition Patterns

| Condition After Full Partition Key | Assessment | Reason |
| --- | --- | --- |
| No clustering constraint | **Valid** | Scans from the start of the partition in clustering order |
| `occurred_at = ?` | **Valid** | Equality on the first clustering column |
| `occurred_at >= ? AND occurred_at < ?` | **Valid** | Single range on the first clustering column |
| `occurred_at = ? AND event_id = ?` | **Valid** | Full primary key lookup |
| `occurred_at = ? AND event_id > ?` | **Valid** | Equality prefix before a range on the next column |
| Only `event_id = ?` | **Not suitable for this key access path** | Skips the preceding clustering column |
| `occurred_at > ? AND event_id = ?` | **Not a standard key query pattern** | Constrains a later column after a range on an earlier column |
| `category = ?` | **Cannot locate via primary key** | `category` is a regular column |

Some Cassandra versions or indexing mechanisms support additional query forms; the table above covers **direct primary-key queries without extra filtering or indexes**. When implementing, verify against the exact CQL server version and chosen schema.

## 5. Three Practical Principles for Clustering Ranges

### 5.1. Provide the Full Partition Key Before Adding a Range

If `event_day` is absent from the condition, adding `occurred_at >= ?` does not compensate for the missing partition key component. The query:

~~~sql
-- Missing event_day; adding a range does not fix the access path.
SELECT * FROM events_by_tenant_day
WHERE tenant_id = ? AND occurred_at >= ?;
~~~

is not equivalent to querying a single partition with a range. The fix is to know and supply `event_day` or redesign the table around the access pattern.

### 5.2. Bounding the Range and Bounding Row Count Are Two Separate Things

A short time range can contain **very many events** under heavy load. Conversely, a long range with few events may return little data. Therefore, do both:

- Bound the requested time window, such as one day or a few hours depending on traffic.
- Use `LIMIT` or paging to control the number of rows processed per request.
- Select a projection containing only needed columns rather than habitually writing `SELECT *`.
- Measure partition size, query latency, actual row count, and tombstones.

`LIMIT 50` only caps the number of rows returned by **that query**; it does not mean the partition is small or that the query will always be fast, especially when many tombstones exist or the partition is hot.

### 5.3. Time and Precision

The CQL `timestamp` type represents an instant with **millisecond** precision. On the Java side, use `Instant` for absolute timestamps and normalize units when needed:

~~~java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant fromInclusive = requestFrom.truncatedTo(ChronoUnit.MILLIS);
Instant toExclusive = requestTo.truncatedTo(ChronoUnit.MILLIS);

if (!fromInclusive.isBefore(toExclusive)) {
    throw new IllegalArgumentException("Invalid time range");
}
~~~

This snippet assumes `requestFrom` and `requestTo` are non-null validated `Instant` values. If inputs contain nanoseconds, **truncation can shift expected boundaries**; a high-precision API needs consistent floor/ceiling rounding rules, especially at the `toExclusive` boundary.

**`event_day` must match the day-determination convention.** For instance, a UTC day runs from 00:00 up to before 00:00 the next day; if partitioning by local date, the application must use the **same business timezone** when computing the partition key and query windows. Do not derive the date from the host machine's timezone if write timestamps are normalized by a different rule.

## 6. ORDER BY: Sorting by Clustering Key, Not Arbitrary Columns

The sample table defines:

~~~sql
WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
~~~

This defines the logical storage/traversal order **within a single partition**: newest timestamp first; on equal timestamps, `event_id` ascending.

A matching list query:

~~~sql
SELECT event_id, occurred_at, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY occurred_at DESC, event_id ASC
LIMIT 50;
~~~

In this case, `ORDER BY` makes explicit the order matching the defined clustering order. It is unnecessary if you simply want the default order. Important notes:

1. Cassandra only allows `ORDER BY` under valid key conditions, along **clustering columns**; you cannot arbitrarily write `ORDER BY category` on a regular column.
2. `ORDER BY` applies to ordering **within a partition**. Querying and merging multiple partitions does not automatically produce a **global order**.
3. Reversing clustering order may be supported per the CQL rules of your version, but you cannot invert an arbitrary column and assume every `ASC/DESC` combination is valid.
4. Returning the newest rows by `occurred_at` does not guarantee “most recently written to Cassandra.” Business timestamps and physical write timestamps are distinct concepts.
5. Concurrent data updates can change subsequent pages. Valid ordering is not a cluster-wide snapshot.

## 7. ALLOW FILTERING Cannot Fix a Poorly Designed Key

A common requirement: “Fetch all events with `category = 'PAYMENT'`” **without knowing the tenant or day**. The naive query:

~~~sql
-- No access path via primary key.
SELECT * FROM events_by_tenant_day
WHERE category = 'PAYMENT';
~~~

will typically be rejected by Cassandra. A learner might try adding:

~~~sql
-- Syntax may allow scanning/filtering in some cases,
-- but DOES NOT make it an efficient partition-key query.
SELECT * FROM events_by_tenant_day
WHERE category = 'PAYMENT'
ALLOW FILTERING;
~~~

**Risk:** the server must read a broad dataset and then filter rows; scan volume and latency can grow dramatically with scale, and results may become unstable under load. `ALLOW FILTERING` is a warning sign to **re-evaluate the data model**, not an optimization trick.

If filtering by category is an important access pattern, consider:

- A dedicated table, such as `events_by_tenant_day_category` with a suitable partition key `(tenant_id, event_day, category)` and clustering `(occurred_at, event_id)`.
- Accounting for fan-out/merging when a single event is written to multiple read paths.
- Index/search capabilities supported by your Cassandra version (if chosen), based on benchmarks and concrete operational limits.

Example of a second table:

~~~sql
CREATE TABLE events_by_tenant_day_category (
    tenant_id uuid,
    event_day date,
    category text,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((tenant_id, event_day, category), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
~~~

Now, given **tenant, day, and category**, a single-partition query can apply a range on `occurred_at`. Still, if the requirement is “all categories across the entire tenant,” the access pattern must be explicitly designed; no single primary key is optimal for every filter shape.

## 8. Bounded and Range Queries with CqlTemplate

`CqlTemplate` is Spring Data Cassandra's **CQL-level** API, commonly used via `CqlOperations` when you want direct control over CQL statements while still leveraging Spring infrastructure. It differs from `CassandraTemplate`, which provides higher-level entity/mapping operations.

| Component | When to Use | What You Must Still Ensure |
| --- | --- | --- |
| `CassandraRepository` | Key-based CRUD, clear repository queries | Queries align with primary key and expected row counts |
| `CassandraTemplate` | Entity/criteria operations, Java object mapping | Valid CQL conditions, limits/paging, and mapping config |
| `CqlTemplate` / `CqlOperations` | Explicit CQL, mapping `Row` to DTOs | CQL statement, bound parameters, null/empty handling, errors, and result bounds |
| `CqlSession` (driver) | Need control over prepared statements, paging state, detailed execution options | Session lifecycle, bind/codec handling, consistency, and all low-level errors |

### 8.1. CqlTemplate Example with Bind Markers

Assume `CqlTemplate` is already configured by Spring and injected into the service. We read up to 50 events for a given day and time range:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;
import java.util.UUID;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public class EventReadService {
    private final CqlTemplate cqlTemplate;

    public EventReadService(CqlTemplate cqlTemplate) {
        this.cqlTemplate = cqlTemplate;
    }

    public List<EventView> findEvents(
            UUID tenantId,
            LocalDate eventDay,
            Instant fromInclusive,
            Instant toExclusive) {
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(eventDay, "eventDay");
        Objects.requireNonNull(fromInclusive, "fromInclusive");
        Objects.requireNonNull(toExclusive, "toExclusive");
        if (!fromInclusive.isBefore(toExclusive)) {
            throw new IllegalArgumentException("Invalid time range");
        }

        String cql =
            "SELECT event_id, occurred_at, category " +
            "FROM events_by_tenant_day " +
            "WHERE tenant_id = ? AND event_day = ? " +
            "AND occurred_at >= ? AND occurred_at < ? " +
            "LIMIT 50";

        return cqlTemplate.query(
            cql,
            (row, rowNum) -> new EventView(
                row.getUuid("event_id"),
                row.getInstant("occurred_at"),
                row.getString("category")),
            tenantId, eventDay, fromInclusive, toExclusive
        );
    }
}
~~~

`EventView` is an application-defined DTO, for example containing `UUID eventId`, `Instant occurredAt`, and `String category`. The example illustrates an overload like `query(cql, RowMapper, args...)` typically found in corresponding Spring Data Cassandra releases; **verify the exact API signature against the library version you are using** before moving prototypes into production code.

**Strengths of the example:**

- The full partition key has `=` constraints.
- The `>=` and `<` range applies only to the first clustering column.
- `LIMIT 50` caps the number of rows requested back.
- Client inputs pass through **bind markers**, not string interpolation into CQL.
- RowMapper only reads selected columns, avoiding unnecessary conversions.

When a query yields no rows, list-returning `query(...)` typically returns an **empty** collection and should not fabricate a dummy event. Timeouts, connection errors, or invalid CQL are **exceptions** and must not be swallowed into an empty list.

### 8.2. Preparing CqlTemplate in Spring Boot

In Spring Boot / Spring Data Cassandra configurations providing the corresponding bean support, the connection infrastructure typically starts from a `CqlSession`:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

@Configuration(proxyBeanMethods = false)
public class EventCqlConfig {

    @Bean
    CqlTemplate eventCqlTemplate(CqlSession session) {
        return new CqlTemplate(session);
    }
}
~~~

**Do not declare duplicate beans** if your application version's auto-configuration already creates the corresponding `CqlTemplate`/`CqlOperations`. If multiple sessions exist, use `@Qualifier` to select the right session/keyspace. The example table `events_by_tenant_day` must exist in the **session's default keyspace** or be referenced with its qualified `keyspace.table` name in CQL.

### 8.3. Using the Java Driver Directly

When statement-level paging/timeout/consistency control is needed, you can work with `CqlSession`:

~~~java
PreparedStatement ps = session.prepare(
    "SELECT event_id, occurred_at, category " +
    "FROM events_by_tenant_day " +
    "WHERE tenant_id = ? AND event_day = ? " +
    "AND occurred_at >= ? AND occurred_at < ? LIMIT 50"
);

BoundStatement statement = ps.bind(
    tenantId, eventDay, fromInclusive, toExclusive
);

ResultSet result = session.execute(statement);
for (Row row : result) {
    // Convert each Row to a DTO according to business needs.
}
~~~

This example uses **Java driver 4.x** types (`PreparedStatement`, `BoundStatement`, `ResultSet`, `Row`); add the corresponding imports and reuse a shared session. The CQL statement remains subject to the exact same partition/clustering rules explained above.

## 9. Common CQL Exceptions and Errors

| Requirement | Actual Problem | Fix Direction |
| --- | --- | --- |
| Passing only `tenant_id` | Missing `event_day` from composite partition key | Supply the day or build another access pattern |
| Filtering only by `event_id` | Missing partition and clustering prefix | Query with the full key, or create an ID lookup table if needed |
| Partition present, filtering by `category` | Regular column is not part of primary key/existing index | Create a category-keyed table or appropriate index mechanism |
| `event_id` condition while omitting `occurred_at` | Skipped preceding clustering column | Add equality prefix or redesign table |
| Range on `occurred_at` then filtering on `event_id` | Not a simple sequential clustering slice | Change query/paging approach, reconsider key structure |
| `ORDER BY category` | Not the clustering order | Add an appropriate read/sort path in schema or bound data before application processing |
| Using `LIMIT 50` thinking it covers all events | Deliberately fetches only a subset | Clarify contract as “top 50” or implement real paging |
| Using `ALLOW FILTERING` due to missing partition | Can scan broadly and waste resources | Design tables per query, do not use as default |
| Reversed time range, or mismatched partition day | Violates query contract | Validate inputs and timezone/day conventions |
| `CqlTemplate` query returns zero rows | Valid successful empty result | Return an empty list, do not unconditionally throw 404 |
| `ReadTimeout` / `Unavailable` | Insufficient replica responses or failed query | Handle exception per policy, do not report “no data” |

Specific Cassandra error messages can vary by version and may or may not mention `ALLOW FILTERING`. Do not write application logic inspecting **error strings** to automatically append `ALLOW FILTERING`; instead, control CQL queries by supported query shapes.

## 10. Paging, LIMIT, and Keyset: Three Distinct Concepts

Cassandra supports reading results by **page** via driver/paging state. When a query can return many rows, distinguish:

- **`LIMIT n`:** limits the **total number of rows for the query**.
- **Page size:** controls how many rows the driver requests/transfers per fetch round-trip of a query.
- **Paging state:** continuation state from the previous page; must stay paired with the **same CQL and parameters**, and be handled safely if exposed in an API.

For instance, `LIMIT 50` does not mean “50 rows per page with a page 2 for all data”; if you need more than 50 rows, reorganize the **query contract** and paging mechanism.

### 10.1. Can Time Ranges Replace Paging State?

Not completely. An API can continue using the **last key of the previous page** (keyset pagination) in some tables, but must handle the clustering pair `(occurred_at, event_id)` properly:

1. Two events can share the same `occurred_at`.
2. The table has mixed clustering order: `DESC` for time and `ASC` for event ID.
3. A single condition `occurred_at < lastTimestamp` **drops** unreturned events at the same timestamp.
4. Tuple conditions or combined ranges must obey CQL capabilities and actual clustering order; do not assume mathematically that every combination is server-supported.

Therefore, when simply continuing results of the same query, **prefer the driver's paging state**. If the product needs durable tokens, random navigation, or deduplication across sessions as data mutates, design a dedicated cursor/API with proper constraints instead of merely passing a timestamp.

### 10.2. When Is an Empty List a Normal Result?

Given a valid partition, if there are no events in the time window, `CqlTemplate` can return an empty `List<EventView>`. This is not a sign that Cassandra failed. Conversely, if the query is rejected, times out, or `Row` mapping fails, the application must classify the exception properly rather than returning `[]` as though the query succeeded.

## 11. Consistency and Cluster Effects on Range Results

A valid CQL query does not guarantee that every request always succeeds or that every node always holds identical data:

- **Replication factor** determines partition replicas based on keyspace/topology.
- **Consistency level** determines replica response requirements for each read/write operation.
- Failed nodes, slow networks, tombstones, and compaction can affect latency even when `WHERE` is valid.
- A read returning no row only reflects the state and consistency at read time; it does not prove a row never existed.
- A `WriteTimeout` from a prior write can leave the actual state uncertain; business retries need idempotency and reconciliation mechanisms.

For example, with replication factor 3 in a single datacenter, `LOCAL_QUORUM` typically requires 2 replicas to respond under local quorum rules. This is a consistency choice and **cannot fix** a query missing a partition key or having invalid clustering conditions.

When measuring performance, inspect percentile latencies, rows/tombstones read, partition sizes, per-node load, and coordinator selection—not just whether CQL returned 50 rows.

## 12. Practice: Classifying Valid and Unsuitable Queries

Prepare on a test cluster:

1. Create a keyspace with replication suited to the node count and define `events_by_tenant_day` as in Section 2.
2. Generate data for two tenants across two days; in one partition, insert multiple events with the same `occurred_at` but different `event_id` values.
3. Write down the **partition key**, the two **clustering columns**, and the defined sort order.
4. Predict the validity of each query below before executing it.

### Query A — Single Partition, Bounded

~~~sql
SELECT event_id, occurred_at
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
LIMIT 10;
~~~

**Expected:** valid along the key read path; at most 10 rows from one partition.

### Query B — Range Within One Partition

~~~sql
SELECT event_id, occurred_at
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 50;
~~~

**Expected:** valid along the key read path; evaluates a single range on the first clustering column.

### Query C — Missing event_day

~~~sql
SELECT event_id
FROM events_by_tenant_day
WHERE tenant_id = ? AND occurred_at >= ?;
~~~

**Expected:** does not locate a partition by composite key; unsuitable for this table. Explain why you should not simply add `ALLOW FILTERING`.

### Query D — Filtering Only on a Regular Column

~~~sql
SELECT event_id
FROM events_by_tenant_day
WHERE category = ?;
~~~

**Expected:** no primary-key read path; requires another schema/index if this is an important requirement.

### Query E — Filtering Clustering Without Prefix

~~~sql
SELECT event_id
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND event_id = ?;
~~~

**Expected:** not an efficient query based on the table's clustering key because `occurred_at` before it is missing.

### Query F — Equality Prefix Then Range

~~~sql
SELECT event_id
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
  AND occurred_at = ?
  AND event_id > ?;
~~~

**Expected:** valid by key; fixes the first clustering column and applies a range to the second.

### Query G — ORDER BY Not Following Clustering

~~~sql
SELECT event_id, category
FROM events_by_tenant_day
WHERE tenant_id = ? AND event_day = ?
ORDER BY category ASC;
~~~

**Expected:** arbitrary sorting by a regular column is not allowed. Requires redesigning the table/read path.

**After testing**, record for each query: whether it locates a partition; whether the clustering prefix is valid; the maximum rows that could be returned; whether the server returns results or an error; and whether a better table design exists.

## 13. CqlTemplate and Integration Testing Practice

**Requirement:** write a service returning at most 50 events within a selected time range for a tenant/day, using `CqlTemplate`.

Steps:

1. Define the `EventView` DTO and `EventReadService` class as in Section 8.
2. Configure `CqlSession` pointing to the test Cassandra cluster and select the proper keyspace/local datacenter.
3. Pass `UUID`, `LocalDate`, and `Instant` parameters through bind markers. Do not concatenate values into CQL strings.
4. Write 3 events inside the range, 2 events outside the range in the same partition, and 1 event on a different day.
5. Verify the service returns the exact 3 events in range; test an empty range and confirm an empty list is returned.
6. Test boundary values: an event at `fromInclusive` is included, an event at `toExclusive` is excluded.
7. Create two events at the exact same timestamp and observe tie-breaking by `event_id` in table order.
8. Pass an inverted start/end range and confirm validation rejects it before issuing a query.
9. Try CQL omitting `event_day`; record the server error and explain why the error is not in `RowMapper`.
10. Observe latency with a larger partition; examine bounding row counts, data size, and paging instead of adding `ALLOW FILTERING`.

**When running integration tests**, verify against your exact Cassandra/Spring Data versions: `CqlTemplate` APIs, codecs for `LocalDate`/`Instant`, `Row` mapping, and schema preparation. Do not run heavy load tests against a production cluster serving live users.

## 14. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| “`tenant_id` alone suffices for the composite partition key.” | Both `tenant_id` and `event_day` are required to locate a partition in the sample table |
| “Clustering columns can be filtered independently like any SQL column.” | Standard key queries use a prefix in declared clustering order |
| “Time ranges do not need a partition key.” | Clustering ranges are only useful after locating the partition |
| “Adding ALLOW FILTERING optimizes the query.” | It can scan/filter broadly with cost growing alongside data volume |
| “LIMIT 50 means paginating 50 rows until the end.” | LIMIT caps total results; paging state and page size are separate concepts |
| “Having ORDER BY sorts across the entire cluster.” | ORDER BY relies on clustering, not arbitrary global sorting across partitions |
| “CqlTemplate automatically fixes invalid CQL.” | The template forwards CQL to Cassandra and maps results; key rules remain unchanged |
| “An empty RowMapper result means a timeout.” | Zero rows is a valid result; timeout is an error |
| “A timestamp key works as a cursor in every table.” | Multiple rows can share a timestamp; the entire clustering key must be considered |
| “Strong consistency turns a scan query into a fast lookup.” | Consistency and query structure are separate concerns |

## 15. Self-Check Questions

1. Why is `WHERE tenant_id = ?` insufficient to locate a partition in `events_by_tenant_day`?
2. What is the difference between the partition key and clustering key in locating/constraining data?
3. Given `PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)`, what are the valid uses of `occurred_at` and `event_id` in `WHERE`?
4. Why is `occurred_at >= ? AND occurred_at < ?` usually easier for splitting windows than closed endpoints?
5. Why is `event_id = ?` alone not a suitable access pattern for the events table?
6. What condition must hold before applying a range on the second clustering column?
7. Why is `ORDER BY category` not equivalent to sorting by clustering?
8. When does a multi-day query require another table/read path rather than simply adding `IN`?
9. Does `ALLOW FILTERING` address syntax or guarantee performance? Why?
10. How does `CqlTemplate`'s role differ from `CassandraTemplate` and `CqlSession`?
11. Why must bind parameters be used for UUIDs, dates, and timestamps?
12. How do `LIMIT`, page size, and paging state differ?
13. Why can using `occurred_at < lastTimestamp` to fetch the next page miss events?
14. What does a valid query returning 0 rows mean, and how does it differ from a `ReadTimeout` error?
15. When testing queries, why must you verify the exact partition key, DDL, clustering order, consistency level, and data size?

**Remember:** When querying directly by Cassandra's primary key, **specify all partition key components with valid conditions**, then apply a **clustering prefix in order**, using equality before ranges and bounding results. `CqlTemplate` helps write clean CQL and bind parameters, but does not alter how Cassandra distributes data. Designing queries with proper keys, verifying against real schemas, and choosing suitable paging/consistency are the foundation for scalable Spring Data Cassandra applications.
