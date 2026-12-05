# IN, CONTAINS, and Constraints by Data Type or Index

In **Spring Data Cassandra**, writing syntactically valid CQL is only the first step. A query must also align with the **partition key**, **clustering columns**, column data types, and index capabilities of Apache Cassandra. Two of the most confusing operators are **`IN`** and **`CONTAINS`**: they resemble familiar filters in SQL, yet they do not allow arbitrary querying across every column like a relational database.

This lesson belongs to the **CQL and CqlTemplate** chapter and focuses on three questions:

1. When can `IN` match multiple key values, and why does it risk turning a single read into **multiple partition reads**?
2. How are `CONTAINS`/`CONTAINS KEY` used with **list, set, and map**, and why can a CQL query still be rejected even when the data type matches?
3. When should you consider a **secondary index**, **Storage-Attached Index (SAI)**, or a **query-driven table** instead of relying on post-read filtering?

Examples use CQL, Spring Data Cassandra, and Java Driver 4. Index support, condition combinations, and specific limits can vary across Cassandra versions and index types; always test on your **actual cluster version** before production use.

## 1. `IN` and `CONTAINS` Do Not Solve the Same Problem

| Operator | CQL-Level Meaning | Common Use Cases | What to Verify |
| --- | --- | --- | --- |
| `column IN (v1, v2, ...)` | Column value equals **one of the listed values** | Multiple values of a key, such as IDs or a valid key component | Column position in primary key; number of partitions/values; version restrictions |
| `collection CONTAINS value` | Collection contains **an element**; for a map, checks **value** | `set<text>`, `list<text>`, `map<text,text>` | Collection type, index/read path, and executability |
| `map_column CONTAINS KEY key` | Map contains **a key** | `map<text,text>` | Is the map typed properly? Does the index support key lookup? |

**`IN` does not check element membership in a collection.** For example, `event_id IN (?, ?)` constrains the scalar column `event_id`; whereas `tags CONTAINS ?` checks whether a **row's** `tags` set contains the specified element.

**`CONTAINS` does not mean “string contains substring.”** You cannot use `title CONTAINS 'spring'` on a `title text` column as a full-text search tool. Substring or full-text queries require suitable storage or search technology; never infer capability from the operator name.

## 2. Example Table and Access Patterns

Suppose an application manages posts per tenant. On one screen, users view the tenant's latest posts for the day; on another, users filter by tag.

```sql
CREATE TABLE posts_by_tenant_day (
    tenant_id   text,
    post_day    date,
    post_id     timeuuid,
    title       text,
    tags        set<text>,
    attributes  map<text, text>,
    PRIMARY KEY ((tenant_id, post_day), post_id)
) WITH CLUSTERING ORDER BY (post_id DESC);
```

Explanation:

- `(tenant_id, post_day)` is the **composite partition key**. One tenant and one day correspond to one logical partition.
- `post_id` of type `timeuuid` is the **clustering column**; descending order matches showing newest posts first when UUIDs are time-ordered.
- `tags set<text>` is a set of unique elements. It is convenient for storing post metadata, **and does not automatically create a tag read path**.
- `attributes map<text,text>` stores extensible attributes. A map is a collection, not a global index table.

Query matching the table's design:

```sql
SELECT post_id, title, tags
FROM posts_by_tenant_day
WHERE tenant_id = ? AND post_day = ?
LIMIT 30;
```

This CQL statement has the **full partition key** and reads up to 30 rows already arranged in clustering order. This is the default read path to verify before defining repositories or using `CqlTemplate`.

### Query Goals Differ from Storage Goals

Storing `tags` in the same row lets the screen display tags after loading a post. However, asking “fetch all posts tagged `java` on a given day” is a **different access pattern**. Having a value inside a collection does not mean the system can quickly locate which partitions hold that value.

## 3. `IN` on the Partition Key: Valid Syntax, Must Account for Fan-Out

With a **single-column key** table, `IN` is easiest to picture:

```sql
CREATE TABLE posts_by_id (
    post_id    uuid PRIMARY KEY,
    tenant_id  text,
    title      text
);
```

When a group of IDs is known:

```sql
SELECT post_id, tenant_id, title
FROM posts_by_id
WHERE post_id IN (?, ?, ?);
```

This query targets multiple **single-column partition keys** and can be executed by Cassandra, but should not be treated as a single point lookup. Those IDs may live on different replicas; the coordinator and driver must process multiple read paths. Returning three rows also does not guarantee the results will arrive in the input ID list's order.

With a **composite partition key** `(tenant_id, post_day)`, CQL supports some forms of `IN` on key components subject to version constraints. One commonly allowed form fixes the preceding component and applies `IN` to the **last component of the partition key**:

```sql
-- Example that can read multiple partitions: each day is a different partition.
SELECT post_id, title
FROM posts_by_tenant_day
WHERE tenant_id = 'tenant-a'
  AND post_day IN ('2026-11-24', '2026-11-25');
```

Do not turn this into `tenant_id IN (...) AND post_day IN (...)` and assume Cassandra accepts every combination or optimizes it like SQL. For composite keys, component positions and limits for `IN` must be verified against your exact CQL version. In production APIs, **reading each day with a query supplying the full partition key** often makes partition counts, timeouts, and pagination much clearer.

### Cost of Multiple Partitions

If an `IN` clause includes `N` distinct partition key values, the number of logical partitions accessed can grow up to `N` (excluding duplicates). When a query spans multiple time buckets, partition count scales with the number of key combinations actually read.

| Values / Partitions | Expected Result | Risk |
| ---: | --- | --- |
| 1 | One partition or one row | Clear read path, easy to bound |
| 5 | Merges a small set of results | Extra internal requests / tail latency |
| 500 | Results from many data locations | High load, timeouts, hard to paginate |

These are **illustrative** numbers, not official Cassandra limits. Bound `IN` list sizes at the API boundary; for very large lists, consider concurrency-budgeted batch reads, background jobs, or a different access pattern design.

**Watch the ordering:** clustering order only applies within each individual partition. An `IN` query touching multiple partitions **does not guarantee global chronological ordering** for a “newest first” feed. You must merge results carefully or design a table serving the combined query properly.

## 4. `IN` on a Clustering Column: Must Preserve Key Constraint Order

In `posts_by_tenant_day`, `post_id` is the only clustering column. Once the full partition key is known, you can request a set of `post_id` values:

```sql
SELECT post_id, title
FROM posts_by_tenant_day
WHERE tenant_id = ?
  AND post_day = ?
  AND post_id IN (?, ?);
```

This queries **within a known partition**, unlike using `IN` on the partition key to read multiple partitions. If a table has multiple clustering columns, you must obey CQL's ordering restrictions: preceding columns generally must be appropriately constrained before filtering a later column, and `IN` cannot be applied arbitrarily at every position or freely combined with ranges.

For example, given a table with:

```sql
PRIMARY KEY ((tenant_id, event_day), occurred_at, event_id)
```

A query with only `WHERE tenant_id = ? AND event_day = ? AND event_id IN (?, ?)` skips the preceding clustering column `occurred_at`; do not assume Cassandra will support and execute it efficiently. If querying by `event_id` is frequent, you need a lookup table or a different key.

**Self-check:** `IN` expresses a group of values **on a column that already has a valid access path**; it does not eliminate the partition key → clustering columns hierarchy that governs how Cassandra stores rows.

## 5. `CONTAINS` on Set/List and `CONTAINS KEY` on Map

With CQL collections, the following conditions express three distinct requirements:

```sql
-- Example filter expressions; may be rejected
-- without an appropriate index/read path.

-- set/list: does the collection contain an element?
SELECT post_id, title
FROM posts_by_tenant_day
WHERE tags CONTAINS 'cassandra';

-- map: does it have the key 'language'?
SELECT post_id, title
FROM posts_by_tenant_day
WHERE attributes CONTAINS KEY 'language';

-- map: does it have the value 'vi'?
SELECT post_id, title
FROM posts_by_tenant_day
WHERE attributes CONTAINS 'vi';
```

**These statements illustrate operator semantics, not a query set guaranteed to run on a newly created table.** Without a compatible index or access path, Cassandra may reject them with requests for an index, `ALLOW FILTERING`, or other query restrictions. Adding `ALLOW FILTERING` just to force execution can scan massive amounts of data; this is not a default production solution.

### Comparing Collections and Filter Operations

| Column Type | Condition to Check | Semantically Correct Operator |
| --- | --- | --- |
| `set<text>` | Is tag `"java"` in the set? | `tags CONTAINS 'java'` |
| `list<text>` | Does the list contain `"java"`? | `labels CONTAINS 'java'` |
| `map<text,text>` | Does key `"region"` exist? | `attributes CONTAINS KEY 'region'` |
| `map<text,text>` | Is there a value `"apac"`? | `attributes CONTAINS 'apac'` |
| `text` | Does title contain substring `"java"`? | **Do not use `CONTAINS`** on scalar text |
| `int`, `timestamp`, `uuid` | Is scalar an element of a collection? | **Do not use `CONTAINS`** if the column is not a collection |

In Spring Data Cassandra, these columns typically map to `Set<String>`, `List<String>`, or `Map<String,String>`. Entity mapping supports reading/writing collections, but **does not automatically create indexes** for fast membership lookups.

### Collection Data Limitations

- Collections are not designed to hold **unbounded numbers of elements**. If a row accumulates tens of thousands of tags or endlessly growing attributes, cell/partition size and update/read costs become problematic.
- Sets do not preserve business-meaningful element ordering; lists preserve order. Maps store key–value pairs. Choose the right type because `CONTAINS` cannot fix using the wrong model.
- Do not use `null` elements as valid collection entries. When business logic needs to represent “missing information,” design an appropriate field/value.
- **Frozen collections** update as a single combined value; indexing/element lookup support depends on collection type and index implementation. Do not assume `frozen<map<...>>` supports every `CONTAINS` query variant.

## 6. Indexes: Necessary Conditions May Still Not Be Enough

In Cassandra, a secondary index provides **an additional access path** to certain non-primary-key columns. However, syntax, supported column types, and condition composability depend on the Cassandra version and **index type**.

Several options to distinguish:

| Approach | Idea | When to Consider |
| --- | --- | --- |
| **Traditional Secondary Index (2i)** | Indexes certain columns/collection values depending on cluster capabilities | Volume, selectivity, and data distribution fit; must benchmark performance |
| **Storage-Attached Index (SAI)** | Index attached to Cassandra's storage structure, supporting specific types/queries per version | When cluster supports it, workload is verified, and index matches data types |
| **Query-Driven Table** | Denormalizes needed attributes, placing search fields in the partition key | Hot read paths needing predictable SLAs or strict tenant/bucket isolation |
| **Dedicated Search Service** | External search index outside Cassandra | Full-text search, complex analytics, ranking, or multi-criteria search |

If the cluster supports a corresponding collection secondary index, illustrative syntax for the `tags` set column is:

```sql
-- Example index definition on a collection.
-- Verify syntax/index type on your running cluster version.
CREATE INDEX posts_tags_idx ON posts_by_tenant_day (tags);
```

This statement is **not an automatic recommendation to create indexes in production**. For maps, indexing **keys**, **values**, or **entries** are distinct needs; syntax such as `KEYS(...)`, `VALUES(...)`, `ENTRIES(...)`, and actual support levels must be verified for your exact engine/index. An index on map values does not automatically serve `CONTAINS KEY`.

Even when an index is successfully created, a `CONTAINS` query may still hit many partitions across the cluster. Results generally have no global “newest first” order just because `post_id` is a clustering column in another table.

### 6.1. Choose Indexes by Workload, Not Syntax Convenience

Before exposing `CONTAINS` in a production API, answer:

1. Is the searched value common or rare? For instance, if nearly every post carries `"news"`, selectivity is low.
2. Does the query always know `tenant_id` and the day bucket, or does it search cluster-wide?
3. How many rows are returned and what is the data retention period?
4. Is `ORDER BY` on time or top-K required?
5. Does the index actually support the operator and collection type on your running version?
6. What is the impact on writes, compaction, disk, and p95/p99 latency after adding the index?

**An index is a design choice that requires benchmarking**, not a switch that turns Cassandra into an arbitrary search engine over every column. Nor should you use `ALLOW FILTERING` to hide the fact that a table does not serve the read requirement.

## 7. When Tag Queries Are a Primary Read Path: Build a Dedicated Table

If a critical screen is “fetch the latest posts by tenant, tag, and day,” a read-model table usually makes costs far more predictable:

```sql
CREATE TABLE posts_by_tag_day (
    tenant_id   text,
    tag         text,
    post_day    date,
    post_id     timeuuid,
    title       text,
    PRIMARY KEY ((tenant_id, tag, post_day), post_id)
) WITH CLUSTERING ORDER BY (post_id DESC);
```

Query:

```sql
SELECT post_id, title
FROM posts_by_tag_day
WHERE tenant_id = ?
  AND tag = ?
  AND post_day = ?
LIMIT 30;
```

For each post with multiple tags, the writer can insert **one row per tag** into `posts_by_tag_day`, alongside writing the main record into `posts_by_tenant_day`. This increases write count (*write amplification*) and synchronization cost, yet enables tag queries with the **full partition key**, avoiding cluster-wide lookups through a collection index.

```mermaid
flowchart TD
    E["New post: tenant, day, tags"] --> P["Write posts_by_tenant_day"]
    E --> F["For each tag: create read-model row"]
    F --> T["Write posts_by_tag_day"]
    Q["Query by tenant + tag + day"] --> T
    T --> R["Read 1 partition, LIMIT 30"]
    P --> A["Query tenant + day feed"]
```

**Trade-off:** Cassandra does not provide a relational ACID transaction for arbitrary writes across multiple tables/partitions. When one write step fails, the application needs idempotency, bounded retries, and data reconciliation. Additionally, estimate partition size and hot partitions per tag: a very popular tag within a tenant/day can create a hot partition and require finer bucketing or another strategy.

If users require combining multiple tags simultaneously—for example matching both `java` and `spring`—you must define intersection/union semantics, how many partitions to read, and how to aggregate. Do not assume a single `CONTAINS` operator efficiently handles arbitrary tag combinations.

## 8. Using `CqlTemplate` with `IN` and Bound Parameters

`CqlTemplate` sits at Spring Data Cassandra's CQL access layer. It uses statements and `RowMapper` to read data without directly depending on `@Table`/`@PrimaryKey` annotations like `CassandraTemplate`. The following example queries the **`posts_by_id` table** created in Section 3.

### 8.1. Initializing a Template Sharing `CqlSession`

```java
import com.datastax.oss.driver.api.core.CqlSession;
import org.springframework.data.cassandra.core.cql.CqlTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CqlAccessConfiguration {
    @Bean
    CqlTemplate cqlTemplate(CqlSession session) {
        return new CqlTemplate(session);
    }
}
```

This example is only appropriate if the application **does not already have an equivalent `CqlTemplate` bean**. When auto-configuration or custom config exists, avoid creating duplicate ambiguous beans; reuse the application-managed `CqlSession` rather than opening a new session per request.

### 8.2. Querying Multiple IDs with Explicit Bounds

```java
import java.util.Collections;
import java.util.List;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import org.springframework.data.cassandra.core.cql.CqlTemplate;

public record PostBrief(UUID postId, String title) {}

public class PostLookup {
    private final CqlTemplate cql;

    public PostLookup(CqlTemplate cql) {
        this.cql = cql;
    }

    public List<PostBrief> findByIds(List<UUID> ids) {
        if (ids == null) {
            throw new IllegalArgumentException("ids must not be null");
        }
        if (ids.isEmpty()) {
            return List.of();
        }
        if (ids.size() > 20 || ids.stream().anyMatch(id -> id == null)) {
            throw new IllegalArgumentException("Only 1..20 valid IDs are allowed");
        }

        String placeholders = String.join(
                ", ", Collections.nCopies(ids.size(), "?"));
        String cqlText = "SELECT post_id, title FROM posts_by_id " +
                "WHERE post_id IN (" + placeholders + ")";

        SimpleStatement statement = SimpleStatement.builder(cqlText)
                .addPositionalValues(ids.toArray())
                .setPageSize(50)
                .build();

        return cql.query(statement, (row, rowNum) ->
                new PostBrief(
                        row.getUuid("post_id"),
                        row.getString("title")));
    }
}
```

Here, the CQL string is constructed solely with a **code-controlled count of `?` placeholders**; each UUID is passed as a bind value, never concatenated into the statement. For fixed queries called repeatedly, consider prepared statements/caching per query shape; this snippet focuses on illustrating how to bind a variable-length `IN` list.

**Two important notes:**

- `IN` with multiple IDs **does not guarantee results match the order of `ids`**. If the API must preserve caller order, map results by UUID and rebuild the output list in input order, handling missing IDs cleanly.
- `setPageSize(50)` is the **driver's** page fetch size, not a substitute for bounding the `IN` input or capping returned results; when data spans multiple pages, paging mechanisms must still be handled properly.

### 8.3. CqlTemplate Does Not Bypass Index Restrictions

The following Java snippet shows how to express a `CONTAINS` condition, **not that the statement will always be accepted by the cluster**:

```java
// Use only when schema/index and Cassandra version
// have been verified to support this membership query.
String query = "SELECT post_id, title FROM posts_by_tenant_day " +
        "WHERE tags CONTAINS ?";

// Bind the value 'cassandra' instead of concatenating CQL strings.
// Can be executed via CqlTemplate with SimpleStatement/RowMapper
// after verifying an appropriate read path/index.
```

If the cluster reports the query is unsupported or requires filtering, switching from a Repository to `CqlTemplate` **does not make the query any more valid**. Fix the access pattern, index, or schema first.

## 9. Error Messages: Distinguishing Syntax, Type, and Access-Path Errors

When testing CQL, classify root causes rather than assuming every error means “missing index.”

| Symptom | Possible Cause | Verification Step |
| --- | --- | --- |
| `CONTAINS` applied to a `text` column | Wrong operator/data type | Check CQL column type; use an appropriate string search model |
| `CONTAINS KEY` on a `set` | `CONTAINS KEY` only applies to maps | Use `CONTAINS` for set elements |
| `IN` on a regular column with no access path | Column is not in a supported key/index position | Review partition key, clustering order, and indexes |
| `IN` on an invalid component of a composite key | Violates key constraint rules | Supply all required components, redesign query |
| `CONTAINS` has right type but Cassandra rejects it | Missing index or unsupported query/index capability | Verify cluster version, index type, and filtering restrictions |
| `IN` query runs but times out under heavy load | Accessing too many partitions or large results | Cap inputs, batch with control, measure fan-out and p95/p99 |
| `IN` results are not in requested order | No global ordering guarantee | Sort in the application or change the read table |
| Scanning with `ALLOW FILTERING` causes high latency | Unbounded/unsuitable read path | Design query-driven tables or benchmarked indexes |

Error messages, operator support levels, and optimizations can differ by Cassandra/driver version. For confusing errors, first run a minimal query with **sample values and the full partition key**, verify schema/keyspace, and then add conditions one by one to pinpoint the unsupported constraint.

## 10. Paging, Consistency, and Performance for Membership Queries

CQL operators cannot be separated from distributed characteristics:

### Paging

Cassandra uses **paging state** to continue reading results. This is not an arbitrary `OFFSET`, and paging state from an `IN`/index query must not be reused after changing query parameters or shape. If an API needs the top 30 items across multiple partitions, define valid ordering and result-merging logic; a `LIMIT 30` in CQL does not automatically produce system-wide “newest first” pages.

### Consistency

Consistency levels such as `LOCAL_ONE` and `LOCAL_QUORUM` govern how many replicas must respond as well as availability/latency characteristics. However, a consistency level **cannot make an unindexed `CONTAINS` query valid**, nor provide an atomic snapshot when the application reads across multiple partitions.

### Performance

Measure **partitions accessed**, rows returned, requests/round-trips, p95/p99 latency, timeouts/retries, and index write overhead. A short-looking query using `IN` or `CONTAINS` can still trigger heavy fan-out. When using collection indexes, evaluate the selectivity of popular tags and index maintenance costs during collection updates.

**When should you avoid using `IN` or `CONTAINS` directly?** When inputs are unbounded, queries need globally sorted results across many partitions, or collection filtering becomes a hot API with strict SLAs. Those cases warrant designing a new read-model table rather than forcing an increasingly complex WHERE clause.

## 11. Checklist Before Shipping Queries to Production

1. **Identify the use case:** point lookup by ID, single-partition read, collection filter, or full-text search?
2. **Inspect the schema:** know the exact partition key, clustering columns, and column data types.
3. **Bound `IN`:** cap value counts; handle empty/null lists in application code; assess actual partition count.
4. **Pick the right operator:** `IN` for a set of scalar column values; `CONTAINS` for collection elements; `CONTAINS KEY` for map keys.
5. **Verify index capabilities:** based on collection type, index type, and cluster version; never assume from syntax alone.
6. **Do not abuse `ALLOW FILTERING`:** prove data bounds and acceptable load if ever considered.
7. **Consider read models:** if tag/attribute queries are a primary read path, evaluate tables keyed by tenant, tag, and bucket.
8. **Bind parameters:** use `SimpleStatement`/prepared statements; never concatenate user values into CQL.
9. **Design ordering and paging:** do not assume `IN` across partitions yields global order or supports offsets.
10. **Test against real Cassandra:** measure p95/p99, fan-out, index behavior, consistency, throughput, and skewed data with popular tags.

## 12. Scenario Exercises

**Scenario A.** Table `posts_by_id` has `post_id uuid PRIMARY KEY`. An endpoint receives 1,000 UUIDs to display in the exact input order. Should all 1,000 be passed into a single `IN` clause?

**Hint:** Not by default. Cap/chunk the input into batches, control concurrency and load; after reading, restore the order against the input UUID list because `IN` does not preserve input order.

**Scenario B.** Field `title` has type `text`. A developer writes `WHERE title CONTAINS 'spring'`. Does this correctly express a substring search?

**Hint:** No. `CONTAINS` is for collection membership, not substring matching on scalar text. Choose an appropriate search approach and check your system's indexing/full-text capabilities.

**Scenario C.** A table has `attributes map<text,text>`. You need rows where the map has key `"region"`; a developer uses `attributes CONTAINS 'region'`. What is wrong?

**Hint:** `CONTAINS` on a map checks **values**, whereas `CONTAINS KEY` checks **keys**. You also need a supported read path/index for the WHERE clause to run properly on the cluster.

**Scenario D.** A very popular API requests the 30 newest posts by tenant/tag/day. The system currently scans the `tags set<text>` column across the table. What design makes costs more predictable?

**Hint:** Consider a `posts_by_tag_day` table with partition key `(tenant_id, tag, post_day)` and clustering `post_id DESC`, updating the read model on post writes; evaluate write amplification and hot partitions.

## Conclusion

**`IN`** expresses multiple values for a column, but must obey key positioning and can multiply the number of partitions read. **`CONTAINS`** and **`CONTAINS KEY`** express membership conditions on collections/maps rather than substring search; executing them also depends on indexes or access paths supported by Cassandra.

In Spring Data Cassandra, `CqlTemplate` gives you direct control over writing CQL, binding parameters, and mapping `Row`s, yet **cannot bypass limits of schema, partition keys, clustering order, and indexes**. Define your query contract first, choose suitable data types and indexes/read models, and only then write the CQL and benchmark on representative data.
