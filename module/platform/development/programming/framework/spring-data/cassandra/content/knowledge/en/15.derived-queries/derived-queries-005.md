# IN, CONTAINS, and Supported Keyword Scope

In **Spring Data Cassandra**, you can declare methods like `findByKeyTenantIdAndKeyEventDay(...)` on a repository interface, and let Spring Data **parse the method name** to build the corresponding CQL query. This mechanism is called **derived queries**. Keywords such as **`In`**, **`Contains`**, and **`ContainsKey`** are convenient, yet there is an important boundary: **the fact that Spring Data recognizes a keyword does not mean Apache Cassandra can execute that CQL statement or execute it efficiently**.

This lesson belongs to the **Derived Queries** chapter of the **SPRING_DATA_CASSANDRA** module. You will distinguish method syntax from CQL operators, see examples of `IN` on a clustering column, `CONTAINS` on sets/lists/maps, and `CONTAINS KEY` on maps, learn partition key and index constraints, and decide when to switch to `@Query`, `CassandraTemplate`, or a different table design. Examples use Spring Data Cassandra and Java Driver compatible with Spring Boot 3.x; exact supported keywords and mapping behavior must be verified against your library version.

## 1. How Do Derived Queries Work?

Example:

~~~java
List<EventRow> findByKeyTenantIdAndKeyEventDay(
        UUID tenantId, LocalDate eventDay);
~~~

The method name is parsed into:

~~~text
findBy | TenantId | And | EventDay
  |        |                |
  |        +--- property ---+----> property filter condition
  |
  +--> lookup records request
~~~

With proper entity mapping, the intended CQL is:

~~~sql
SELECT *
FROM events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?;
~~~

Benefits: reduces repetitive CQL, keeps methods short and readable for simple queries. However, there are **two distinct verification layers**:

1. **Spring Data parsing/mapping:** does the method name use valid keywords and properties; do parameters align with conversion and binding in the current version?
2. **Cassandra query validation/execution:** is the generated CQL valid under partition keys, clustering keys, indexes, data layout, and cluster limits?

A method can compile and the repository can initialize, yet **fail only when the query runs**; or the query can succeed on tiny datasets while becoming very slow once the cluster holds many partitions. Derived queries are not an optimizer that replaces table design.

## 2. Schema Used Throughout the Lesson

Suppose an application manages events per tenant per day. Users frequently inspect events on a given day and may filter by type; some experimental screens also want to filter tags inside a collection.

~~~sql
CREATE KEYSPACE IF NOT EXISTS app_ks
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS app_ks.events_by_tenant_day_type (
    tenant_id   uuid,
    event_day   date,
    event_type  text,
    occurred_at timestamp,
    event_id    uuid,
    tags        set<text>,
    attributes  map<text, text>,
    description text,
    PRIMARY KEY (
        (tenant_id, event_day),
        event_type, occurred_at, event_id
    )
) WITH CLUSTERING ORDER BY (
    event_type ASC,
    occurred_at DESC,
    event_id DESC
);
~~~

| Component | Role in Table |
| --- | --- |
| `(tenant_id, event_day)` | **Composite partition key**, identifies one tenant/day partition |
| `event_type` | First clustering column, groups events by type inside the partition |
| `occurred_at` | Second clustering column, sorts newest first within each type |
| `event_id` | Third clustering column, distinguishes events sharing the same timestamp |
| `tags set<text>` | Non-frozen set of labels, usable with CQL `CONTAINS` under conditions allowed by Cassandra |
| `attributes map<text, text>` | Extensible attributes; can check keys or values via suitable collection operators |
| `description text` | Regular column, does not support substring matching via collection `CONTAINS` |

This example **intentionally** picks `event_type` as the first clustering column to illustrate `IN`. That also carries a consequence: a query for "latest events regardless of type" does not automatically have an overall chronological order inside the partition, because `event_type` is sorted ahead of `occurred_at`.

Datacenter name `dc1` and RF = 3 are purely illustrative assumptions; real clusters must use appropriate topology and replication. In production, schemas should be managed via controlled CQL migrations rather than auto-creating or altering tables on every startup.

## 3. Entity and Composite Key Class

For a table with multiple primary key columns, the example uses an `EventKey` class to explicitly align the repository ID with the CQL structure:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Table;

@PrimaryKeyClass
public class EventKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "event_day", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate eventDay;

    @PrimaryKeyColumn(
        name = "event_type", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.ASCENDING)
    private String eventType;

    @PrimaryKeyColumn(
        name = "occurred_at", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant occurredAt;

    @PrimaryKeyColumn(
        name = "event_id", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private UUID eventId;

    // Constructor, getters/setters, equals/hashCode for the key type.
}

@Table("events_by_tenant_day_type")
public class EventRow {

    @PrimaryKey
    private EventKey key;

    @Column("tags")
    private Set<String> tags;

    @Column("attributes")
    private Map<String, String> attributes;

    @Column("description")
    private String description;

    // Constructor, getters/setters, and required mapping elements.
}
~~~

Java code is abbreviated to focus on mapping; in practice, split classes into separate files and add constructors/accessors. Because the entity has a `key` property of type `EventKey`, derived methods must express **nested property paths** (e.g., `findByKeyTenantIdAndKeyEventDay(...)`) following Spring Data's property path parsing rules. If your version's parser hits ambiguity, you can use `_` to mark path boundaries per query derivation rules, or use `@Query` with explicit CQL.

In Java, `key.tenantId` maps to CQL column `tenant_id`; `key.eventDay` maps to `event_day`. **Method names follow Java properties**, while CQL uses mapped column names. So never name methods after raw CQL column names out of habit.

## 4. The In Keyword: Multiple Values for One Condition

Repository example:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    List<EventRow> findByKeyTenantIdAndKeyEventDayAndKeyEventTypeIn(
        UUID tenantId,
        LocalDate eventDay,
        Collection<String> eventTypes
    );
}
~~~

Here `EventKey` is the ID type declared with `@PrimaryKeyClass`, used consistently in `CassandraRepository<EventRow, EventKey>`. The method name contains segments `KeyTenantId`, `KeyEventDay`, and `KeyEventType` because they traverse the entity's `key` property.

The method name reads as:

~~~text
findBy
  TenantId = ?
  AND EventDay = ?
  AND EventType IN (...)
~~~

Intended CQL:

~~~sql
SELECT *
FROM app_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND event_type IN ?;
~~~

Modern driver/CQL versions support binding a collection to an `IN ?` placeholder where appropriate. You may also see CQL formatted as `IN (?, ?, ...)`, depending on the API and how the query is constructed. **What matters** is that the value list is bound, not manually concatenated into a CQL string.

Because `tenant_id` and `event_day` already identify **a single partition** and `event_type` is the first clustering column, `IN` cleanly accesses multiple event-type groups **within that partition**.

### Difference Between In and Equals

| Derived Method | Intended CQL | Data Scope |
| --- | --- | --- |
| `findByKeyTenantIdAndKeyEventDayAndKeyEventType(...)` | `event_type = ?` | One type within one partition |
| `findByKeyTenantIdAndKeyEventDayAndKeyEventTypeIn(...)` | `event_type IN ?` | Several types within one partition |
| `findByKeyEventTypeIn(...)` | `event_type IN ?`, missing partition key | Incompatible with table design; likely rejected |

**Do not assume `IN` is always "cheaper than multiple SELECTs."** If the list contains hundreds or thousands of values, the coordinator still must handle many branches and results; latency, heap usage, response payload size, and paging can grow. Bound input collection sizes, guard against empty collections, and decide when to split requests.

### IN on Partition Keys Involves Different Trade-Offs

For instance, if another table only had `customer_id uuid PRIMARY KEY`, then `customer_id IN (...)` can touch multiple partitions. That creates **fan-out**: Cassandra must contact the corresponding tokens/replicas rather than performing a single-node lookup for all values. For composite partition keys, `IN` rules are also constrained by key structure and CQL version.

Never treat any arbitrary list of IDs passed into `findByIdIn(...)` as automatically efficient. When fetching batches of rows across many partitions, enforce strict limits or fan out per-partition requests with controlled concurrency.

## 5. The Contains Keyword: Collection Membership, Not Substrings

In CQL, `CONTAINS` checks **collection membership**:

~~~sql
-- Does the tags set contain a value?
SELECT *
FROM app_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND tags CONTAINS 'important';
~~~

Conceptually, a derived method can be written as:

~~~java
List<EventRow> findByKeyTenantIdAndKeyEventDayAndTagsContains(
    UUID tenantId,
    LocalDate eventDay,
    String tag
);
~~~

This is completely different from "the `description` string contains a word". Cassandra does not interpret `Contains` on a `String` like SQL `LIKE '%term%'`. If you need substring or full-text search, choose a suitable index, search engine, or data model rather than writing `findByDescriptionContains(...)` and expecting JPA-like behavior.

### Will Cassandra Accept the CONTAINS Query?

**Keyword recognition differs from execution capability.** `tags` is a regular set column outside the primary key. In many Cassandra setups, querying `tags CONTAINS ?` requires a suitable index or allowed filtering; having the full partition key **does not automatically guarantee** a collection predicate is accepted or optimal.

Cassandra provides indexing mechanisms for collections, though syntax and capabilities depend on version (e.g., secondary indexes, SAI). Verify cluster support, dataset size, tag selectivity, and write-path overhead before adding an index.

**Never slap `ALLOW FILTERING` onto derived queries** just to bypass errors. Allowing filtering on large datasets can force Cassandra to read many rows only to discard non-matching ones, driving up latency, tombstones, and I/O. For hot tag-based reads, the next section shows how to create a query-driven table instead of forcing Cassandra to filter arbitrary columns.

### Which Collections Work with Contains?

| CQL Type | CQL Clause | Meaning |
| --- | --- | --- |
| `set<text>` | `tags CONTAINS 'vip'` | Set contains element `'vip'` |
| `list<text>` | `labels CONTAINS 'vip'` | List contains element `'vip'` |
| `map<text, text>` | `attributes CONTAINS 'mobile'` | Map has at least one **value** equal to `'mobile'` |
| `text` | Do not use collection `CONTAINS` for substring search | Not SQL `LIKE` or full-text search |

Collection membership queries still depend on Cassandra's index/filtering rules as noted; column type defines **operator semantics**, not guaranteed performance.

## 6. ContainsKey: Checking Keys Inside a Map

Maps distinguish **keys** from **values**. Example:

~~~text
attributes = {
  "channel": "mobile",
  "region": "apac"
}
~~~

Two CQL statements carry distinct meanings:

~~~sql
-- Check if there is a KEY named "channel".
SELECT *
FROM app_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND attributes CONTAINS KEY 'channel';

-- Check if there is a VALUE equal to "mobile".
SELECT *
FROM app_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND attributes CONTAINS 'mobile';
~~~

Corresponding illustrative method names:

~~~java
List<EventRow> findByKeyTenantIdAndKeyEventDayAndAttributesContainsKey(
    UUID tenantId,
    LocalDate eventDay,
    String attributeKey
);

List<EventRow> findByKeyTenantIdAndKeyEventDayAndAttributesContains(
    UUID tenantId,
    LocalDate eventDay,
    String attributeValue
);
~~~

**Version note:** parsing for `ContainsKey` and specialized collection operations must be checked against the **supported query keywords list for your project's Spring Data Cassandra version**. If the current version does not generate the desired CQL, use `@Query`/`CqlTemplate` with explicit CQL rather than guessing method names.

Beyond choosing the right operator, both queries still face **index or filtering** constraints when `attributes` is a regular column. Key indexes and value indexes on maps are not interchangeable and must be configured separately according to your Cassandra version.

## 7. Keyword Scope: Shared Concepts with Spring Data, Not JPA

Spring Data provides a consistent framework-level method parser, yet **each datastore supports only a subset of keywords and expressions**. Cassandra does not support all SQL or JPQL filters and sort options.

Keywords commonly useful when mapping to CQL, provided the query aligns with keys and version support:

| Intent Group | Example Method Name | Expected CQL | Critical Condition |
| --- | --- | --- | --- |
| Equality | `findByKeyTenantIdAndKeyEventDay` | `tenant_id = ? AND event_day = ?` | Supply full partition key |
| IN | `findByKeyTenantIdAndKeyEventDayAndKeyEventTypeIn` | `event_type IN ...` | `IN` must target an appropriate column with a bounded list |
| Greater than | `findByKeyTenantIdAndKeyEventDayAndKeyEventTypeAndKeyOccurredAtGreaterThan` | `occurred_at > ?` | Range after preceding key columns are properly constrained |
| Greater/equal | `...OccurredAtGreaterThanEqual` | `occurred_at >= ?` | Same key conditions apply |
| Less than | `...OccurredAtLessThan` | `occurred_at < ?` | Same key conditions apply |
| Less/equal | `...OccurredAtLessThanEqual` | `occurred_at <= ?` | Same key conditions apply |
| Membership | `...TagsContains` | `tags CONTAINS ?` | Collection column, proper index/filtering |
| Map key | `...AttributesContainsKey` | `attributes CONTAINS KEY ?` | Keyword/index support depends on version |

Abbreviated method names with `...` in the example column are purely for presentation, **not valid copy-paste Java syntax**. For keywords like `Between`, `After`, `Before`, `IsNull`, `NotIn`, `Like`, `StartingWith`, `EndingWith`, `IgnoreCase`, `OrderBy`, or `Or`, **never assume** Spring Data Cassandra behaves identically to another Spring Data module. Some may parse yet fail to map to valid CQL; some require version-specific indexes/features; some violate the table model altogether.

When in doubt, do two things: **consult the supported query keywords reference for your exact version** and **inspect the actual CQL and results on a test cluster**. Never rely solely on a method name reading like natural English.

## 8. Why And, Or, Not, and Like Cannot Be Inferred Like SQL

Suppose you want to find events matching:

~~~text
tenant = A
and (event_type = 'paid' or description contains 'refund')
~~~

In relational SQL, developers reach for `OR`, `LIKE`, and an index/optimizer. In Cassandra, that touches multiple access paths:

- `tenant_id` and `event_day` pick the partition.
- `event_type` is a clustering column, filterable by equality/IN within valid bounds.
- `description` is a regular column; substring search is not what collection `CONTAINS` does.
- `OR` across columns on different access paths does not execute like an arbitrary SQL expression by default.

Do not mechanically translate `findByEventTypeOrDescriptionContaining(...)` from a Spring Data JPA example into a Cassandra repository. When two genuinely distinct access patterns exist, you may need **two read tables**, **two bounded queries merged at the application layer**, or a dedicated search engine.

Likewise, `Not` on a regular column rarely becomes a cheap index lookup; negated predicates easily degrade into scanning huge volumes of data and discarding rows. Query-driven modeling beats hunting for SQL-like keywords.

## 9. How IN Affects ORDER BY and Pagination

With our example table:

~~~sql
PRIMARY KEY ((tenant_id, event_day), event_type, occurred_at, event_id)
~~~

When constraining a single type:

~~~sql
SELECT occurred_at, event_id, event_type
FROM app_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND event_type = 'paid'
LIMIT 50;
~~~

rows for `'paid'` are sorted within that clustering group by `occurred_at DESC, event_id DESC`.

When replacing equality with:

~~~sql
SELECT occurred_at, event_id, event_type
FROM app_ks.events_by_tenant_day_type
WHERE tenant_id = ?
  AND event_day = ?
  AND event_type IN ('paid', 'cancelled')
LIMIT 50;
~~~

**Do not assume the result contains the 50 newest events across both types ordered chronologically.** The clustering key starts with `event_type`; types are grouped in key order, and timestamps are sorted **inside each group**. If the API needs a **global timeline** for the tenant/day, use a separate table with `occurred_at` as the first clustering column, or merge/sort bounded results from separate queries.

A `LIMIT 50` also does not guarantee 50 rows **per** `IN` value. The limit applies to the overall query result, not multiplied by the collection size.

Pagination in Cassandra relies on **paging state**, with no cheap random-access offset. Query parameters, `IN` value lists, and ordering must remain identical when passing a continuation token; never reuse paging state across different filters. Concurrent updates do not create an immutable snapshot across pages.

## 10. When Should CONTAINS Be Replaced by a Read Table?

Suppose a screen frequently asks: **"Fetch events tagged `urgent` for tenant A on day D, sorted newest first."**

In our current table, `tags` is a collection column outside the primary key. If this query is hot, weigh index and filtering overhead. One query-driven design uses a dedicated table:

~~~sql
CREATE TABLE app_ks.events_by_tenant_day_tag (
    tenant_id   uuid,
    event_day   date,
    tag         text,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    description text,
    PRIMARY KEY ((tenant_id, event_day, tag), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
~~~

Now the CQL query is a pure partition-key lookup:

~~~sql
SELECT occurred_at, event_id, event_type, description
FROM app_ks.events_by_tenant_day_tag
WHERE tenant_id = ?
  AND event_day = ?
  AND tag = ?
LIMIT 50;
~~~

No `CONTAINS` is needed for this read path. In exchange, an event with multiple tags must be written to **multiple partitions** in the tag table. Writers must manage row creation rules, retries/idempotency, deletes/TTL, and updates when tag sets change.

**No option is "free":** indexes add maintenance cost and depend on Cassandra features; dedicated read tables raise write amplification and require synchronization; `ALLOW FILTERING` increases I/O. Choose based on access patterns, cardinality, tag distribution, and actual query volume.

## 11. Multi-Partition IN, Hot Partitions, and Data Volume

A method containing `In` does not reveal how much data the query actually reads. Three very different cases exist:

1. **IN on a clustering column within one partition:** can read several row groups inside a known partition, still depending on value count and key order.
2. **IN on a partition key:** can touch multiple partitions across different tokens/replicas; as the list grows, fan-out and latency climb.
3. **IN on a non-key column:** can be rejected without a suitable index or allowed filtering; naming a method this way does not turn it into a good access path.

If a partition holds millions of events, even `findByKeyTenantIdAndKeyEventDay(...)` can spike service memory when returning a giant `List`. Cap result size, paginate, and monitor partition sizes; if hourly buckets or sharding become necessary, keys and repository methods must evolve accordingly.

An overly long `IN` list can also heap work onto the coordinator and make timeouts hard to control. Validation should cap list length before calling the repository. For empty lists, handle them in the service by returning an empty result or rejecting invalid input; never fire ambiguous queries and rely on version-specific quirks.

## 12. Derived Queries vs. @Query, CassandraTemplate, and CqlTemplate

| Need | Typically Suitable Tool | Principle |
| --- | --- | --- |
| Clear partition-key reads, simple conditions | Derived query in `CassandraRepository` | Short method names, clear mappings |
| `IN` on a clustering column with valid key bounds | Derived query if version supports keyword | Bound element count, inspect CQL and paging |
| `CONTAINS`/`CONTAINS KEY` needing index/filter control | `@Query` or explicit query/template | Never assume keywords create indexes |
| Complex CQL or version-specific index usage | `@Query`, `CqlTemplate`, or Java Driver | Verify syntax, bindings, execution options |
| Multiple dynamically built conditions | `CassandraTemplate` with `Query`/`Criteria` | Every condition combination must still fit the schema |
| WebFlux APIs | `ReactiveCassandraRepository` / `ReactiveCassandraTemplate` | Uses `Mono`/`Flux`, same CQL constraints apply |
| Full-text search or broad analytics | Dedicated read table/index/engine | Avoid forcing one Cassandra table to serve every query |

Example converting an `In` method to explicit CQL when structural control is needed:

~~~java
public interface EventRepository
        extends CassandraRepository<EventRow, EventKey> {

    @Query("""
        SELECT * FROM events_by_tenant_day_type
        WHERE tenant_id = ?0
          AND event_day = ?1
          AND event_type IN ?2
        LIMIT 50
        """)
    List<EventRow> recentByTypes(
        UUID tenantId,
        LocalDate eventDay,
        Collection<String> types
    );
}
~~~

The snippet uses a **Java text block** (Java 15+) and assumes default keyspace `app_ks`. At runtime, binding a collection to `IN ?` must be verified on your Spring Data/driver version. If an API does not support that binding as needed, use a prepared statement/driver with proper binding; **never concatenate client-supplied lists directly** into a CQL string.

If `@Query` needs `ALLOW FILTERING` to run, treat that as a signal to **measure cost and revisit the data model**. `@Query` only lets you write clearer CQL—it does not give Cassandra extra indexes or JOINs.

## 13. From Method Name to CQL: How to Test?

Do not test only the method parser. A test plan should cover **schema, data, queries, and performance**:

1. Create the keyspace/tables on a test Cassandra instance matching the target version.
2. Insert events sharing tenant/day with varying `event_type`, tags, and attributes.
3. Call `findByKeyTenantIdAndKeyEventDayAndKeyEventTypeIn(...)` with 1, 2, and multiple types; verify accurate rows, input bounds, and empty-list handling.
4. Execute `tags CONTAINS` and `attributes CONTAINS KEY` queries **in an environment configured with appropriate indexes/settings**; otherwise explicitly document CQL errors or filtering risks rather than treating them as plain Java syntax errors.
5. Compare generated CQL and bound values against your partition key and clustering key design.
6. Test pagination, especially with multi-type `IN` and concurrent writes during reads.
7. Load-test large partitions, popular tags, and long `IN` lists to measure p95/p99 latency, CPU, tombstones, rows returned, and replica requests.
8. For reactive repositories, verify end-to-end non-blocking behavior; reactive I/O cannot fix CQL with wrong keys.

### Short Test Matrix

| Case | Expected Behavior |
| --- | --- |
| Equality with full tenant/day | Queries a single partition |
| IN event types within tenant/day | Queries matching type groups; does not guarantee global timeline |
| IN with type only, missing tenant/day | CQL rejected or incompatible with access pattern |
| CONTAINS on set with index/filtering support | Accurate element membership check |
| CONTAINS KEY on map | Checks **key**, not confused with value |
| Contains on text description | Not assumed to do substring search |
| Query with too many IN values | Service validates/caps list to prevent uncontrolled fan-out |
| Multi-day or multi-shard query | Plans multi-partition reads and proper merge/paging |

## 14. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| "If the method name compiles, the CQL is valid." | Query derivation and Cassandra execution are separate layers. | Test against a real cluster on the target version. |
| "`In` acts like a single-value comparison." | `IN` lists can multiply branches and partitions touched. | Cap list sizes and measure fan-out. |
| "`Contains` searches a substring in text." | CQL `CONTAINS` checks collection membership. | Use an appropriate text search/index solution. |
| "Map CONTAINS and CONTAINS KEY are the same." | One checks **values**, the other checks **keys**. | Pick the keyword/operator matching target data. |
| "With the partition key present, any regular column filter works." | Non-key predicates can still require indexes or allowed filtering. | Verify CQL/indexes and table design. |
| "`ALLOW FILTERING` cleanly fixes query errors." | It can cause expensive full-partition or cluster reads/filtering. | Favor verified access patterns and indexes. |
| "`event_type IN (...)` returns a combined newest-first timeline." | Clustering sorts by `event_type` before timestamp. | Design another table or merge bounded results. |
| "Every Spring Data JPA keyword exists in Cassandra." | The Cassandra module has its own supported keywords and CQL limits. | Check the reference docs for your exact version. |
| "`PageRequest` lets you jump straight to page 1,000." | Cassandra lacks cheap random offsets. | Use paging state/cursors. |
| "Reactive queries fix CONTAINS performance." | Reactive changes I/O waiting, not Cassandra's read path. | Inspect partitions, indexes, and data volume read. |

## 15. Self-Check

**Question 1.** What operator does `findByKeyTenantIdAndKeyEventDayAndKeyEventTypeIn(...)` aim to generate, and why does it require tenant/day?

**Answer:** The `IN` operator on `event_type`. `tenant_id` and `event_day` identify the partition, while `event_type` is the first clustering column.

**Question 2.** Is `findByDescriptionContains("refund")` automatically equivalent to SQL `LIKE '%refund%'`?

**Answer:** No. `CONTAINS` in CQL is primarily for collection membership, not substring matching on text columns.

**Question 3.** With `attributes = {'channel': 'mobile'}`, how do `CONTAINS KEY 'channel'` and `CONTAINS 'mobile'` differ?

**Answer:** The first checks the **key** `'channel'`; the second checks the **value** `'mobile'`.

**Question 4.** If Spring Data parses `TagsContains` cleanly yet Cassandra rejects the query, what is the likely cause?

**Answer:** Filtering on a regular collection column may require an index or allowed filtering depending on version and schema. Valid Java syntax does not mean the CQL is permitted or performant.

**Question 5.** If you need the 100 newest events across all types for one tenant/day, should you take the direct output of `event_type IN (...)` and assume it is sorted by time?

**Answer:** No. Because `event_type` precedes `occurred_at` in the clustering key, rows are grouped by type first; you need a separate timeline table or a bounded merge/sort strategy.

**Question 6.** When encountering a keyword in a Spring Data JPA example and feeling unsure whether Cassandra supports it, what should you do?

**Answer:** Check the supported keywords documentation for **your exact Spring Data Cassandra version**, inspect the actual CQL, and run integration tests on a matching cluster. If unsupported, use `@Query`/templates or redesign the read path.

---

**Key takeaway:** `In`, `Contains`, and `ContainsKey` help express derived queries in Spring Data Cassandra, yet **method names cannot override CQL limits**. Distinguish collection membership from text substrings, supply full partition keys, understand clustering order, cap `IN` list sizes, and verify `CONTAINS` index/filtering requirements. When queries grow complex or diverge from the data model, use explicit CQL or design a query-driven read table instead of stuffing more keywords into method names.
