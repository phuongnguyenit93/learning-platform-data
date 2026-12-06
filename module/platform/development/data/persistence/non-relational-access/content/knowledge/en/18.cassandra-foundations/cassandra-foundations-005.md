# Partition-Bounded Queries and the Risks of Using ALLOW FILTERING

In relational databases, developers are used to writing `SELECT ... WHERE state = 'COMPLETED'` and expecting the query optimizer to pick an index or scan the table if needed. With **Apache Cassandra**, that same mindset can cause a CQL query to be **rejected** or, if `ALLOW FILTERING` is tacked on, force the cluster to read and filter huge amounts of data across many nodes just to return a few rows. Cassandra typically achieves high efficiency when it **knows the exact partition containing the target data** and scans only a bounded slice within that partition.

This lesson belongs to the **Cassandra Foundations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module, supporting Java applications accessing MongoDB (document), Redis (key–value), Cassandra (wide-column), and Neo4j (graph) with attention to indexes, consistency, transactions, scaling, and error handling. The focus is **partition keys, clustering keys, CQL WHERE, partition-bounded queries**, recognizing **dangerous `ALLOW FILTERING` usage**, access-pattern table modeling, and implementing queries via **Apache Cassandra Java Driver 4.x**. Specific statements and index options can depend on the deployed Cassandra version/distribution; always test against the target topology.

> **Foundational rule:** In Cassandra, design the **queries you need to run first**, then design the tables and keys. `ALLOW FILTERING` does not "enable the optimizer to find a faster plan"; it permits queries that must filter data outside the optimal access path, where scan volume can be huge and impossible to predict from the returned row count.

## 1. Why Does Cassandra Care More About Partitions Than a Typical SQL Table?

Cassandra is a distributed wide-column database. Data is distributed across nodes based on the **partition key** and the partitioner/token ring. A CQL table can hold billions of rows, yet when a request supplies the full partition key, the coordinator can route directly to the replica group responsible for that partition, per topology and consistency level.

```mermaid
flowchart LR
    J["Java service"] --> C["Coordinator"]
    C --> K["Hash full partition key → token"]
    K --> P1["Replicas for partition A"]
    K --> P2["Replicas for partition B"]
    K --> P3["Replicas for partition C"]
    P2 --> S["Read rows by clustering key"]
    S --> J
```

This diagram shows **logical routing**, not an implication that every query reads from only one replica. Cassandra may contact multiple replicas depending on consistency level, speculative execution/retries, and failures. However, identifying the partition **bounds the data scope** before reading rows.

Without the partition key, Cassandra cannot narrow down a small replica set from an arbitrary column. A query like `WHERE state='COMPLETED'` may end up searching across many partitions and nodes rather than reading the target rows directly.

### 1.1. Small Output Does Not Mean Small Work

An API returning only `LIMIT 10` rows can still burn significant CPU, network, and disk I/O if it has to inspect millions of candidate rows before finding 10 matches. In Cassandra, **the range of data read and number of partitions touched** matter just as much as the number of rows sent back to Java.

### 1.2. Three Components of the Read Path

| Component | Function | Question to answer |
| --- | --- | --- |
| **Partition key** | Locates the replica group holding the partition | Does the query supply the **full** partition key? |
| **Clustering columns** | Organizes row order **inside** a partition | Does it filter/read along a valid prefix and range? |
| **Regular/static columns** | Carry business payload | Are we trying to filter on them as if they were primary access keys? |

In Cassandra, a physical table is usually built to serve one or a few specific query patterns. A "one normalized table then query anything" model easily drives developers toward `ALLOW FILTERING` on non-key columns.

## 2. Reading a CQL Primary Key: Partition Keys Differ from Clustering Keys

Suppose a learning platform stores the **current state of each lesson** by learner and course:

```sql
CREATE TABLE lesson_progress_by_user_course (
    tenant_id text,
    user_id text,
    course_id text,
    lesson_id text,
    state text,
    updated_at timestamp,
    attempt_count int,
    version bigint,
    PRIMARY KEY ((tenant_id, user_id, course_id), lesson_id)
) WITH CLUSTERING ORDER BY (lesson_id ASC);
```

The primary key has two parts:

- `(tenant_id, user_id, course_id)` inside **double parentheses** is the **composite partition key**. All three values together identify the partition; `tenant_id` alone is **not** a complete partition key.
- `lesson_id` is the **clustering column**. Rows `lesson_id=l01`, `l02`, `l03` for the same `(tenant, user, course)` sit in the same partition, ordered by `lesson_id`.
- `state`, `updated_at`, `attempt_count`, and `version` are data columns. They are **not automatically efficient filter predicates** simply because they exist in the table.

Example logical rows:

| Partition key | Clustering key | state | updated_at |
| --- | --- | --- | --- |
| `(t1,u42,c17)` | `l01` | COMPLETED | 2026-11-27 09:00Z |
| `(t1,u42,c17)` | `l02` | IN_PROGRESS | 2026-11-28 11:00Z |
| `(t1,u42,c17)` | `l03` | COMPLETED | 2026-11-29 08:00Z |
| `(t1,u55,c17)` | `l01` | COMPLETED | 2026-11-29 10:00Z |

The three rows for `u42,c17` share one partition; `u55,c17` sits in a different partition. They may live on different replicas/nodes depending on token hashes.

### 2.1. Why Not Just Use `PRIMARY KEY (user_id)`?

If a user takes dozens of courses or tens of thousands of lessons, dumping everything into a single partition makes that partition oversized and potentially hot. By contrast, `PRIMARY KEY ((tenant_id,user_id,course_id), lesson_id)` creates one partition per **user's course**, which is reasonable when lesson counts per course are bounded.

No single key fits every workload. If an API frequently reads "20 newest activities **across all courses**," partitioning by `course_id` will not directly serve that query; another read table is needed.

### 2.2. Do Not Confuse Partitions with Physical Disk Pages

The partition key defines the distribution and routing unit. It **does not guarantee** all data sits in one contiguous disk page or on a single replica. SSTables, memtables, compaction, tombstones, and consistency level still affect read work. "Partition-bounded" means a **clearly bounded logical access scope**, not guaranteed O(1) reads regardless of partition size.

## 3. Three Properly Partition-Bounded CQL Queries

### 3.1. Fetching One Lesson by Full Key

```sql
SELECT lesson_id, state, version, updated_at
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id = 'l03';
```

The query specifies the **full partition key** and one clustering key. This is a proper point-lookup pattern, easily routed and free of `ALLOW FILTERING`.

### 3.2. Fetching All Progress in One User's Course

```sql
SELECT lesson_id, state, version
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';
```

This reads within **one known partition** in default clustering order. It can still be expensive if the partition contains a large number of rows, so partitioning by course works best when lesson counts and row sizes are manageable.

### 3.3. Fetching a Clustering Slice Inside a Partition

```sql
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND lesson_id >= 'l010'
  AND lesson_id < 'l020';
```

Because `lesson_id` is text, comparisons use **lexicographical string order**, not numeric order (`l10` vs. `l2`). If course sequence order is needed, use `lesson_order int` as a clustering column or add a table ordered by lesson order. Do not apply string ranges if IDs were not designed for sorting.

**General takeaway:** the two most important conditions are knowing **which partition to visit** and using **designed clustering keys** to bound rows within that partition.

## 4. Out-of-Scope Queries and the `ALLOW FILTERING` Prompt

Consider a product request: "Show the 20 most recent learners with `state=COMPLETED`." Against the Section 2 table, the naive query is:

```sql
SELECT user_id, course_id, lesson_id, state
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 20;
```

`state` is a regular column with no index and no partition key in `WHERE`. Cassandra rejects it with a message similar to:

```text
Cannot execute this query as it might involve data filtering
and thus may have unpredictable performance.
If you want to execute this query despite the performance
unpredictability, use ALLOW FILTERING.
```

The "make it run" workaround:

```sql
SELECT user_id, course_id, lesson_id, state
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 20 ALLOW FILTERING;
```

The statement may be accepted under some versions/configurations, but **there is no guarantee** the server only reads 20 rows. It may examine many partitions and non-matching rows before finding enough matches.

### 4.1. Why Does Cassandra Force Developers to Write `ALLOW FILTERING`?

Cassandra wants to block queries with **unpredictable external cost**. A predicate on a regular column, or supplying only **part** of a composite partition key, is insufficient to locate data quickly. With `ALLOW FILTERING`, the developer declares: "I accept this filtering mode despite its potential cost."

This flag **does not**:

- Automatically create an index on `state`.
- Guarantee the query hits only one partition.
- Cap total scanned rows at `LIMIT`.
- Make results more consistent or fresher.
- Change the partitioning model.
- Permit arbitrary invalid CQL `WHERE`/`ORDER BY` combinations.
- Bypass authorization or consistency levels.

In a multi-tenant service, a partition-less query filtering only on `state` can touch records from multiple tenants. `ALLOW FILTERING` is **never an acceptable substitute** for application-level authorization checks.

### 4.2. Missing Any Partition Key Component Is Also a Problem

```sql
-- Composite partition key = (tenant_id, user_id, course_id).
-- Only tenant_id and user_id provided: insufficient to locate a partition.
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42';
```

A SQL developer might assume `tenant_id, user_id` is a composite-index prefix so Cassandra can read a contiguous range. However, Cassandra hashes the **entire partition key tuple**, so different courses for `u42` are neither adjacent nor guaranteed on the same node. Even if `ALLOW FILTERING` lets it run, the risk of scanning many partitions remains.

If an API regularly needs "all progress for a user across all courses," design a **separate table** partitioned by user with a size-bounding strategy rather than relying on a composite partition key prefix.

## 5. `ALLOW FILTERING` Within a Single Partition: When Is It Worth Considering?

Not every occurrence of `ALLOW FILTERING` carries the same cost. When the **full partition key** is supplied, the query only scans rows inside that single partition and filters a regular column:

```sql
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17'
  AND state = 'COMPLETED'
ALLOW FILTERING;
```

If a course has at most 50 lessons, row counts are small, and the schema is well-bounded, a query like this **may be acceptable** once measured on real data. Still, it has to inspect rows in the partition to evaluate `state` because clustering keys do not sort by `state`.

Conversely, if a partition contains 5 million rows (for example, omitting `course_id` from the partition key with no bucketing), the exact same condition becomes a bottleneck.

### 5.1. Criteria for Accepting Bounded Filtering

Consider it only when **every** question below has a clear answer:

1. Does the query supply the full partition key, or a strictly bounded/known set of partitions?
2. What is the **maximum possible** rows/bytes in that scope—not just the average?
3. Do measurements prove p95/p99 latency and rows/tombstones scanned meet SLOs?
4. If data grows 10x or one tenant gets hot, does the cost stay acceptable?
5. Does the query run on a critical online request path or a rare background job?
6. Why not build a dedicated access-pattern table queried directly by key?
7. Are timeouts, paging, load shedding, and alerting in place?

**Avoid the trap of "it ran fast on test data, ship it to production."** In a 500-row lab cluster, a scan looks harmless; at hundreds of millions of rows, cost and timeout risk look completely different.

## 6. `LIMIT`, Paging, and `COUNT(*)` Do Not Turn Scans into Lookups

Three mechanisms are frequently misunderstood when investigating `ALLOW FILTERING`.

### 6.1. `LIMIT` Caps Output Rows, Not Read Work

```sql
SELECT user_id, lesson_id
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 10 ALLOW FILTERING;
```

Suppose only 1 in 10,000 rows has `state=COMPLETED`. To gather 10 matches, the server **may have to inspect vast numbers of rows** and contact many nodes. `LIMIT 10` never promises reading at most 10 rows from disk.

### 6.2. Driver Page Size Differs from Business Limits

In Cassandra Java Driver 4.x, `setPageSize(100)` fetches rows **in pages** to limit per-hop memory and network size. It does not cap the entire query at 100 rows; as your code iterates `ResultSet`, the driver automatically fetches subsequent pages. `LIMIT 100` caps total rows returned by the query, yet neither fixes an access pattern missing its partition key.

Do not set enormous page sizes expecting higher throughput in every situation: huge responses spike heap memory, latency, and timeouts.

### 6.3. `COUNT(*)` Can Also Read Huge Amounts of Data

```sql
SELECT COUNT(*)
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';
```

For a small partition, this can be fine. However, Cassandra does not maintain an exact, O(1) `COUNT(*)` counter for arbitrary predicates. Counting over large scopes is usually expensive; dashboards or frequent stats queries typically need **counters, materialized aggregates, or read models** with explicit update and reconciliation rules.

**Adding `LIMIT` to a count does not make counting the full dataset free.** Decide whether completion counts per course should be computed dynamically, stored in a projection, or derived from an event log based on freshness and accuracy needs.

## 7. Clustering Keys Govern Filtering and Ordering Within a Partition

Cassandra sorts rows inside a partition by the **clustering columns** declared in `PRIMARY KEY`; `WITH CLUSTERING ORDER BY` sets the default order.

Suppose you need a user's newest activity history within a month:

```sql
CREATE TABLE progress_events_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id timeuuid,
    course_id text,
    lesson_id text,
    event_type text,
    PRIMARY KEY (
        (tenant_id, user_id, event_month),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC,
    event_id DESC
);
```

Query:

```sql
SELECT occurred_at, event_id, course_id, lesson_id, event_type
FROM progress_events_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
LIMIT 20;
```

Clustered by `occurred_at DESC`, this returns the first 20 events in order from the **specified monthly partition**. Fetching the 20 newest events across multiple months requires the application to query additional monthly partitions and **perform a bounded merge**, or design another read model. There is no default cluster-wide `ORDER BY occurred_at DESC`.

### 7.1. Ranges on Clustering Keys

```sql
SELECT occurred_at, event_type
FROM progress_events_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
  AND occurred_at >= '2026-11-01T00:00:00Z'
  AND occurred_at < '2026-11-30T00:00:00Z';
```

The query still targets a single partition with a range on the **clustering key**; this is far cleaner than filtering dates on a regular column. These bounds use UTC; for months aligned to a business timezone, compute exact boundaries in that zone and convert to UTC in Java.

### 7.2. Prefix Rules for Multiple Clustering Columns

With `PRIMARY KEY ((tenant_id,user_id), course_id, lesson_id)`, filtering or ranging by `lesson_id` normally obeys prefix rules requiring preceding clustering columns—like `course_id`—to be constrained. You cannot arbitrarily skip `course_id` and expect a predicate on `lesson_id` to leverage an automatic secondary index.

`IN`, ranges, and `ORDER BY` follow version-specific CQL rules. Test concrete query shapes against real schemas instead of treating clustering keys like a B-tree supporting every predicate combination.

## 8. Designing Around Access Patterns Instead of `ALLOW FILTERING`

A productive shift is moving from "what fields do I have?" to "which keys does this endpoint read by?". For a learning platform:

| Endpoint | Access pattern | Suggested table / partition |
| --- | --- | --- |
| `GET /users/{u}/courses/{c}/progress` | All lessons for one user in one course | `lesson_progress_by_user_course`, partition `(tenant,user,course)` |
| `GET /users/{u}/recent-events?month=...` | Recent events by user and month | `progress_events_by_user_month`, partition `(tenant,user,month)` |
| `GET /courses/{c}/lessons/{l}/completions?day=...` | Completions by lesson and day | `completions_by_lesson_day`, partition `(tenant,course,lesson,day)` |
| `GET /courses/{c}/stats` | Completion totals by course | Summary table / projection with update & reconciliation |
| `GET /admin/recent-failures` | Failures by type/time | Dedicated event/bucket table or observability store |

When endpoints need multiple access patterns, **duplicating data across tables is normal in Cassandra**. The trade-off is managing projection updates and recovering from skew/drift. Never lean on `ALLOW FILTERING` to simulate relational ad-hoc joins and filters.

### 8.1. Example Table by Lesson and Day

```sql
CREATE TABLE completions_by_lesson_day (
    tenant_id text,
    course_id text,
    lesson_id text,
    event_day date,
    completed_at timestamp,
    event_id timeuuid,
    user_id text,
    PRIMARY KEY (
        (tenant_id, course_id, lesson_id, event_day),
        completed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    completed_at DESC,
    event_id DESC
);
```

```sql
SELECT user_id, completed_at, event_id
FROM completions_by_lesson_day
WHERE tenant_id = 't1'
  AND course_id = 'c17'
  AND lesson_id = 'l03'
  AND event_day = '2026-11-29'
LIMIT 50;
```

The API knows partition `(tenant,course,lesson,day)` and reads the 50 newest events that day. Note that it **does not automatically return 50 unique users** if one user emits multiple `COMPLETED` events or retries; decide deduplication semantics by event ID or user ID.

### 8.2. Time Buckets Do Not Automatically Guarantee Even Load

**Day** or **month** buckets bound data over time, yet a viral course can still receive millions of events in a single day. You may then need an extra hash/user-group bucket:

```text
partition key = (tenant_id, course_id, lesson_id, event_day, bucket_no)
bucket_no = stableHash(userId or eventId) % K
```

In return, the API must read **K partitions** and merge/sort the results. Do not pick `K` arbitrarily: estimate writes/sec, row size, event distribution, TTL, and partitions read per request.

### 8.3. One Table Need Not Answer Every Question

For rich dashboards like "all COMPLETED users across the platform grouped by country," Cassandra is not a natural ad-hoc aggregation engine over the same progress table. Export to an analytics platform, maintain a suitably keyed projection, or use MongoDB aggregation where architecture permits. Tool choice depends on throughput, freshness, consistency, and sync cost.

## 9. Single-Partition Filtering vs. Multi-Partition Scans

Two queries both using `ALLOW FILTERING` carry very different risks:

| Query | Full partition key? | Data scope touched | Assessment |
| --- | --- | --- | --- |
| `tenant=t1,user=u42,course=c17,state=COMPLETED` | Yes | Rows within one user's course | Potentially acceptable if partition is small and measured |
| `tenant=t1,user=u42` on composite key `(tenant,user,course)` | No | Multiple course partitions scattered by tokens | Avoid on hot APIs |
| `state=COMPLETED LIMIT 10` | No | Many partitions, potentially cluster-wide | Especially high risk |
| `tenant=t1,course=c17,lesson=l03,day=...` on properly keyed table | Yes | One time/lesson partition | Natural query, no filtering needed |
| `SELECT *` on a partition with millions of rows | Yes | Very many rows even without filtering | Still dangerous if partition/paging are unbounded |

**Conclusion:** what matters is not the mere presence or absence of the keyword `ALLOW FILTERING`, but whether **the access path touches a quantified, bounded scope**. Even without `ALLOW FILTERING`, an oversized partition causes high latency and hot-partition load.

## 10. `IN`, Token Ranges, and "Intentional Scans"

CQL can query a known set of partitions with `IN` under supported rules, yet **the wider the partition set, the larger the fan-out**. An `IN` query across thousands of partition keys is not a free join.

Example when the full partition key is a single column:

```sql
CREATE TABLE course_metadata_by_id (
    course_id text PRIMARY KEY,
    title text,
    status text
);

SELECT course_id, title
FROM course_metadata_by_id
WHERE course_id IN ('c17', 'c18', 'c19');
```

This targets a **small set of known keys**, unlike `WHERE status='ACTIVE' ALLOW FILTERING` which knows no keys. Even so, never grow `IN` to thousands of values expecting a fast small request; batching in Java with bounded concurrency may be needed.

### 10.1. `token(...)` Serves Special Cases, Not Business Indexes

Cassandra permits certain token-range queries to walk partition space for specialized tasks. For example, with composite partition key `(tenant_id,user_id,course_id)`:

```sql
-- Illustrative form for maintenance; requires coordinating full token ranges.
SELECT tenant_id, user_id, course_id, lesson_id
FROM lesson_progress_by_user_course
WHERE token(tenant_id, user_id, course_id)
      > token('t1', 'u00', 'c00');
```

A token predicate **does not mean** the query is scoped to one user or one course. It walks the token ring, touching potentially vast numbers of partitions; when used for export/maintenance jobs, manage token sub-ranges, page sizes, rate limits, and checkpoints. Avoid using it as a business lookup on HTTP endpoints.

### 10.2. `ALLOW FILTERING` Does Not Grant Arbitrary SQL Features

Even with `ALLOW FILTERING`, Cassandra retains CQL restrictions on joins, `GROUP BY`, `ORDER BY`, and valid predicates. For instance, you cannot arbitrarily `ORDER BY state DESC` if `state` is a regular column unsupported by schema/engine rules. If sorting by state and latest update is needed, **model the read path** accordingly or use another search/analytics engine.

## 11. Secondary Indexes and SAI: Helpful, Not a Replacement for Partition Design

Filtering a regular column is not always a binary choice between "scan the whole cluster" and "add a table." Cassandra also offers **secondary indexes** and, on supported versions/distributions, **Storage-Attached Index (SAI)**. Still, indexes have their own scope, write overhead, query limits, and cluster behavior.

### 11.1. Indexes Are Not SQL Tables with Full Optimizer Options

An index on `state` may allow `WHERE state='COMPLETED'` or speed it up under certain conditions, yet:

- `state` has low cardinality, so each value can match **very many partitions**.
- A high ratio of `COMPLETED` rows yields high candidate counts, hitting many nodes and returning many rows.
- Indexes incur update, tombstone, and storage costs; monitor compaction, repair, and index health per index type.
- Cassandra does not turn an `ORDER BY updated_at DESC` on a regular column into a global sorted query.
- Multi-tenant security queries still require explicit tenant predicates; **never** omit authorization, or an index could leak keys from other tenants.

### 11.2. SAI on Apache Cassandra 5.x and Compatible Versions

On Apache Cassandra 5.0+ supporting SAI, illustrative syntax for one column:

```sql
-- Use only if your version/distribution is verified to support SAI.
CREATE CUSTOM INDEX idx_lesson_progress_state_sai
ON lesson_progress_by_user_course (state)
USING 'StorageAttachedIndex';
```

Syntax, supported data types, predicate combinations, and query cost must be verified on **your exact Cassandra version**. Some managed services offer different indexing engines, and older Cassandra clusters lack SAI.

**SAI does not guarantee a system-wide query on state will be cheap or have stable latency.** With billions of records and frequent `state='COMPLETED'`, matching rows can still be massive. Indexes should be measured solutions for specific queries, not a cure-all for flawed data models.

### 11.3. When to Choose a Query Table Over an Index?

Consider a dedicated table when:

1. Hot endpoints can identify partitions via a clear business key.
2. You need **sorts/ranges** by time or in-partition ordering.
3. You need **top-N newest** within known day/month bounds.
4. Maintaining a projection is cheaper than searching via a broad index.
5. You must strictly bound participating tenants, courses, or users.

Indexes can serve selective auxiliary queries or cases where updating a second table is awkward. Base the choice on **p95/p99 latency, partitions touched, write amplification, freshness, and tombstones**—not merely whether CQL executes.

## 12. Java Driver 4.x: Prepared Statements for Partition-Bounded Queries

The Java layer should enforce required key components in its API signatures rather than letting controllers pass an arbitrary `Map<String,Object> filters` and tacking on `ALLOW FILTERING`.

Example using **Apache Cassandra Java Driver 4.x** (`com.datastax.oss.driver.api`), assuming `CqlSession` is configured for keyspace `learning`, local datacenter, credentials/TLS, and cluster:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

record LessonProgress(String lessonId,
                      String state,
                      Instant updatedAt) {}

List<LessonProgress> loadCourseProgress(
        CqlSession session,
        String tenantId,
        String userId,
        String courseId) {

    PreparedStatement query = session.prepare("""
        SELECT lesson_id, state, updated_at
        FROM lesson_progress_by_user_course
        WHERE tenant_id = ?
          AND user_id = ?
          AND course_id = ?
        """);

    BoundStatement statement = query.bind(
            tenantId, userId, courseId)
        .setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM)
        .setPageSize(50)
        .setTimeout(Duration.ofSeconds(2))
        .setIdempotent(true); // Pure read-only SELECT.

    ResultSet result = session.execute(statement);
    List<LessonProgress> rows = new ArrayList<>();

    // Driver may fetch subsequent pages as the iterator advances.
    for (Row row : result) {
        rows.add(new LessonProgress(
            row.getString("lesson_id"),
            row.getString("state"),
            row.getInstant("updated_at")
        ));
    }
    return rows;
}
```

**Explanation:**

- `PreparedStatement` separates **query structure** from **input values**, avoiding string concatenation and giving the driver marker metadata. `CqlSession` should be long-lived, and prepared statements reused/cached.
- The query always requires `tenantId, userId, courseId`: no call path omits the full partition key.
- `setConsistencyLevel(LOCAL_QUORUM)` is an **illustrative** choice that must match RF/datacenter and service freshness/availability contracts. Never change CL just to make a failing query "faster."
- `setPageSize(50)` is a target row count per page, **not** a hard limit and no guarantee the query scans only 50 rows. The `for` loop can keep pulling pages and accumulating all rows into the `List`.
- `setTimeout(2s)` caps a single driver request; the overall HTTP deadline must still account for queues, mapping, retries, and extra pages.
- `setIdempotent(true)` is safe for this pure read-only SELECT; never set the same flag on counter increments, LWT writes, or operations with side effects without understanding retry semantics.
- This snippet is illustrative: production needs timeout classification, row/memory caps, safe tracing/logging, and exception policies. If courses have bounded lesson counts, reading all may be fine; if partitions can grow large, add paginated APIs and quotas.

### 12.1. Do Not Create a New Session for Each `SELECT`

`CqlSession` manages connections, cluster metadata, routing, and I/O resources. Opening a new session per HTTP request adds handshake, heap, and connection overhead. Let DI/the container manage its lifecycle, share prepared statements in repositories, and close the session at shutdown.

### 12.2. Put Keys Explicitly in Method Signatures

```java
interface LessonProgressReader {
    List<LessonProgress> findByUserAndCourse(
        String tenantId, String userId, String courseId);

    // Read a single lesson on a specific partition.
    LessonProgress findOne(
        String tenantId, String userId,
        String courseId, String lessonId);
}
```

An API like `findByArbitraryFilters(Map<String,Object>)` encourages queries missing partition keys and automatic `ALLOW FILTERING`. Repositories should expose **one method per reviewed access pattern**, never letting requests construct arbitrary CQL.

## 13. Java Paging: Each Page Is Bounded, Total Work Must Have a Budget

With Driver 4.x async APIs, `AsyncResultSet` returns the current page and a way to fetch the next:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

List<String> readOnePageAndMaybeNext(
        com.datastax.oss.driver.api.core.CqlSession session,
        BoundStatement statement) throws Exception {

    AsyncResultSet page = session.executeAsync(
            statement.setPageSize(25))
        .toCompletableFuture()
        .get(2, TimeUnit.SECONDS);

    List<String> lessonIds = new ArrayList<>();
    for (Row row : page.currentPage()) {
        lessonIds.add(row.getString("lesson_id"));
    }

    // Example: fetch the next page only if client still wants it and deadline remains.
    if (page.hasMorePages()) {
        AsyncResultSet secondPage = page.fetchNextPage()
            .toCompletableFuture()
            .get(2, TimeUnit.SECONDS);
        for (Row row : secondPage.currentPage()) {
            lessonIds.add(row.getString("lesson_id"));
        }
    }
    return lessonIds;
}
```

This demonstrates **page boundaries**, not a production pagination implementation. Specifically:

1. Two `get(2s)` calls do not enforce a 2-second total deadline; compute **remaining deadline** from request start.
2. Stop fetching further pages if the client disconnects or no longer needs them; manage backpressure on streamed results.
3. Cassandra paging state is opaque state **bound to its statement/query** with compatibility limits across schema/query changes; never tamper with it or let clients use another tenant's token.
4. Paging across separate calls **does not guarantee an immutable snapshot** under concurrent inserts/deletes. If a UI needs a "frozen snapshot," revisit the data model, event versioning, or reporting strategy.
5. Page size bounds network/heap size per fetch; it does not eliminate the cost of a multi-partition `ALLOW FILTERING` scan.

### 13.1. Do Not Use SQL-Style Offset Pagination on Distributed Sets

Cassandra CQL lacks an efficient general-purpose `OFFSET n` equivalent to a SQL table. Driver paging state and clustering keys resume cleanly within a partition-bounded query. Never read 10,000 rows and discard the first 9,980 just to emulate "page 500" of an API; that still incurs full I/O/network cost and breaks under concurrent writes.

## 14. Consistency Levels Cannot Fix an Out-of-Scope Query

Cassandra lets you pick consistency levels like `ONE`, `LOCAL_ONE`, `QUORUM`, and `LOCAL_QUORUM` where supported. They govern replica participation/acknowledgment per operation—they **do not build indexes on regular columns**.

| Aspect | Partition key / schema | Consistency level |
| --- | --- | --- |
| Locating data | Determines partition/token and access path | Determines replica response requirement per config |
| Does query need `ALLOW FILTERING`? | Depends on keys/indexes/CQL predicates | Cannot be cured by raising CL |
| Latency | Few/many partitions; scans/tombstones | Number of replicas waited on and network/replica health |
| Reading fresh data | Update model / partition read path | CL only meaningful alongside replication/repair/write CL |
| Failures | Hot partitions, wide scans, missing indexes | Unavailable, read/write timeouts from insufficient replicas |

A `state='COMPLETED' ALLOW FILTERING` query at `LOCAL_QUORUM` **does not magically get faster**. On the contrary, if replicas are slow, higher CL can increase latency or fail outright. Never downgrade `LOCAL_QUORUM` to `LOCAL_ONE` just to bypass errors when the business requires fresh reads.

### 14.1. Read-Your-Writes Requires Examining Both Write and Read Paths

A `COMPLETED` status written at one CL and then read from another replica at a weaker CL may return stale state depending on replication lag. Design **partitions, consistency levels, topology, and operation ordering** together. Even a full-partition-key query can read stale data if read consistency does not match the write contract.

### 14.2. LWT Differs from Partition-Bounded Querying

`UPDATE ... IF version=?` uses a **lightweight transaction (LWT)** for CAS within supported scopes, yet it does not turn `SELECT WHERE state=?` into an indexed query. Even properly keyed conditional requests must weigh consensus overhead and timeout/unknown outcomes; the two concerns are orthogonal.

## 15. TTL, Tombstones, and In-Partition Scans

Cassandra uses SSTables/LSM-trees; deleted or TTL-expired data may be represented by **tombstones** until safely reclaimed via compaction and replica synchronization.

A partition with 100,000 events where only 100 have not expired via TTL can force a query to scan past thousands of tombstones just to return 20 live rows. Even supplying the **full partition key** does not eliminate tombstone scan cost if the partition is huge or the clustering range is wide.

### 15.1. Example Event History with TTL

```sql
INSERT INTO progress_events_by_user_month (
    tenant_id, user_id, event_month,
    occurred_at, event_id, course_id, lesson_id, event_type
)
VALUES (
    't1', 'u42', '2026-11',
    '2026-11-29T08:00:00Z', now(),
    'c17', 'l03', 'LESSON_VIEWED'
)
USING TTL 604800;
```

Here, TTL is 7 days. Still, `USING TTL` does not mean SSTables shrink right after 7 days. Once expired, deletion markers/tombstones must clear compaction and `gc_grace_seconds`/repair conditions.

For TTL time-series workloads, suitable bucketing and compaction strategies keep expired rows from interleaving with live rows. Never slash `gc_grace_seconds` arbitrarily just to "purge tombstones faster," as that risks resurrecting old data from unrepaired replicas.

### 15.2. Filtering Makes Tombstone Amplification Worse

A `state='COMPLETED' ALLOW FILTERING` scan across many partitions may process live rows, expired TTL entries, and tombstones alike. Slow queries are not necessarily caused by "Java running out of RAM"—they frequently stem from **Cassandra read amplification**.

Monitor tombstones scanned, partition sizes, compaction backlogs, and read latencies, especially for range queries and long-lived partitions.

## 16. Hot Partitions, Data Skew, and Capacity Limits

A good partition key does more than satisfy CQL syntax—it **distributes load** across nodes. If all learners write into one `(tenant_id='t1')` partition, the entire tenant concentrates on one replica group, causing a hot partition.

Metrics and questions to measure:

- How many rows and bytes can a partition hold at the **highest percentile**, not just average?
- How many reads/writes per second hit one partition at peak?
- Does a single "whale" user/course skew load relative to all others?
- Do TTLs/tombstones, wide rows, compaction, or backups inflate costs?
- If bucketing is added, how much complexity does multi-bucket reading add to the API?
- If changing the partition key later, can existing data be safely migrated/rebuilt?

There is no universal "optimal" partition-size cap across all Cassandra versions and hardware. Keep partitions **bounded and verifiable**, avoiding massive clusters of rows that make latency, repair, and compaction unpredictable.

### 16.1. Even Token Distribution Does Not Protect a Hot Key

Even if token hashing distributes millions of partitions evenly, a single partition receiving 80% of traffic remains a hotspot. Adding nodes does not split **one partition** across independent replica groups. If a single user or course gets too hot, consider bucketing, controlled caching, write sharding, or changing the query model.

## 17. Observing Cassandra Query Cost

Unlike MongoDB's `explain("executionStats")`, Cassandra has no universal SQL `EXPLAIN` equivalent resembling a relational query planner for every CQL statement. To see what actually happens, combine:

1. **CQL tracing** in labs: `TRACING ON` in `cqlsh` or driver tracing on a tiny sample of requests where supported, inspecting coordinator/replica steps and timings.
2. **Driver metrics:** p50/p95/p99 request latencies, timeouts, retries, speculative executions, in-flight requests, queue wait times.
3. **Server metrics:** read latency, tombstone warnings, SSTables per read, pending compactions, dropped messages, coordinator/replica load.
4. **Operational tools:** `nodetool tablestats`, `nodetool tablehistograms`, or version/distribution equivalents.
5. **Production-like datasets:** realistic tenant/course/user sizes, key skew, and real TTLs.

### 17.1. Enable Tracing Only Under Strict Control

```sql
-- In cqlsh, run only in an authorized test environment.
TRACING ON;

SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';

TRACING OFF;
```

Tracing adds overhead and generates internal trace data. Never turn it on across all production traffic or log sensitive user IDs/keys; sample sparingly and follow observability policies.

### 17.2. Reading Metrics Against the Right Questions

| Signal | Interpretation to check |
| --- | --- |
| `p95/p99` spikes only on state-filtered queries | Are many partitions/candidates being scanned? |
| Tombstone warnings climb | Are TTLs/deletions slowing read scans? |
| One hot partition, skewed coordinator load | Does partition key distribution mismatch traffic? |
| Read timeouts at high CL | Which replicas are slow/missing; do not silently lower CL |
| Many pages in `ResultSet` | Large result set or overly small page size? |
| `LIMIT 10` yet high latency | High scan work relative to returned rows |
| New SAI index does not cut latency | Low selectivity, too many candidates; check plan/index health |
| Fetching next page inflates total time | Overall API deadline differs from per-request timeout |

Diagnosing "Cassandra is slow" solely from requests/second is insufficient. Measure by **table, query shape, partition-size bucket, and client type**.

## 18. Error Handling: Timeouts Do Not Mean Add `ALLOW FILTERING` or Retry Forever

Even a properly keyed query can time out during node failover, unresponsive replicas failing CL, hot partitions, or saturated driver queues. Adding `ALLOW FILTERING` **does not** fix these issues and can make queries much heavier.

| Situation | Meaning | Handling |
| --- | --- | --- |
| CQL rejects query for filtering | Access pattern lacks direct schema/index support | Redesign query/table; do not insert `ALLOW FILTERING` |
| Partition-bounded query returns 0 rows | No matching record in the read scope | Return appropriate business empty result |
| Read timeout | No result within deadline | Check topology/CL/latency; bounded retry if safe |
| Unavailable for CL | Insufficient eligible replicas | Return transient error or degraded response per contract; never silently lower CL |
| Driver queue/connection overload | Too many in-flight requests, backpressure needed | Bulkheads, deadlines, page/batch caps |
| High tombstone scans | Many expired/deleted entries skipped | Adjust model/TTL/compaction via ops process |
| LWT `[applied]=false` | CAS condition unmet | Business conflict, not a broken cluster |
| Write timeout | Mutation may have reached some or all replicas | Never blindly retry incrementing counters; reconcile by operation ID |

### 18.1. Idempotency Across Denormalized Tables

If a `LESSON_COMPLETED` event updates both `lesson_progress_by_user_course` and `completions_by_lesson_day`, Java can crash after the first write. Cassandra does not provide a general ACID transaction across arbitrary partitions for that workflow.

For the authoritative source, use stable event/operation IDs and an outbox; projection consumers can retry, deduplicate, and heal drift. Cassandra `BATCH` provides limited mutation atomicity in its own scope, **not** general multi-partition isolation or durable workflows across MongoDB, Redis, and Neo4j.

## 19. Design Exercise: Learner Dashboard and Completion Lists

A multi-tenant Java platform hosts hundreds of courses per tenant, up to 200 lessons per course, learners enrolled in dozens of courses, and concurrent completion events from multiple clients.

**Endpoints to serve:**

1. `GET /tenants/t1/users/u42/courses/c17/progress` — list lesson statuses for user `u42` in `c17`.
2. `GET /tenants/t1/users/u42/recent-events?month=2026-11` — return the 20 newest events in one month.
3. `GET /tenants/t1/courses/c17/lessons/l03/completions?day=2026-11-29` — return the 50 newest completion events on that day.
4. `GET /tenants/t1/courses/c17/stats` — count completed users per lesson.
5. `GET /admin/completions?state=COMPLETED` — admin search across tenants/courses with strict authorization and execution limits.

**Practice questions:**

1. Using `PRIMARY KEY ((tenant_id,user_id,course_id),lesson_id)`, does endpoint (1) need `ALLOW FILTERING`? Why?
2. Knowing only `tenant_id,u42` without `course_id`, can Cassandra locate a single partition? Should you add `ALLOW FILTERING`?
3. Design the `(tenant,user,month)` event table clustered by time; why does `LIMIT 20` apply only within that month?
4. For endpoint (3), choosing `(tenant,course,lesson,day)` as partition key and `completed_at` as clustering key, what extra bucket is needed if one lesson goes viral?
5. Should endpoint (4) run `SELECT COUNT(*)` over all events per request, or maintain a projection/counter? When do counters miscount on retries?
6. Evaluate `WHERE state='COMPLETED' LIMIT 10 ALLOW FILTERING` over hundreds of millions of events. Why is a small limit insufficient?
7. If Cassandra 5.x provides SAI on `state`, what must still be measured before exposing a cluster-wide query in an API?
8. Write a Java Driver 4.x prepared statement enforcing the full partition key, with appropriate page size, CL, and deadline.
9. If a UI asks for page 100 of history, why should you not emulate offset by reading and discarding 9,900 rows?
10. Build a test with whale users, hot courses, TTLs, tombstones, and a slow replica; which metrics should you inspect?
11. If `version=7` arrives after `version=8` in a projection, what rule prevents regressing state?
12. Compare when Cassandra fits key-based endpoints, MongoDB aggregation fits stats, Redis fits caching, and Neo4j fits traversals.

**Solution hints:** Endpoints (1) and (2) supply full partition keys; endpoint (3) queries within a daily bucket while keeping partition size bounded. Endpoint (4) typically needs an aggregated read model keyed by event ID with retry/reconciliation handling. Admin endpoint (5) is an **ad-hoc broad query** requiring benchmarked search/analytics/SAI or time-bounded jobs—never unconditionally enable `ALLOW FILTERING` on the main table. Denormalized tables must be updated from stably identified events, and every production query must enforce tenant/authorization boundaries.

### 19.1. Reference Query Comparison

```sql
-- Preferred: a single known partition.
SELECT lesson_id, state
FROM lesson_progress_by_user_course
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND course_id = 'c17';

-- Dangerous: missing partition key, potential massive scan.
SELECT tenant_id, user_id, lesson_id
FROM lesson_progress_by_user_course
WHERE state = 'COMPLETED'
LIMIT 20 ALLOW FILTERING;

-- Preferred: table designed for daily/lesson events.
SELECT user_id, completed_at
FROM completions_by_lesson_day
WHERE tenant_id = 't1'
  AND course_id = 'c17'
  AND lesson_id = 'l03'
  AND event_day = '2026-11-29'
LIMIT 20;
```

## 20. Checklist for Implementing Cassandra Queries from Java

1. **Access pattern:** Does the endpoint want a **keyed record**, an in-partition list, or cross-partition stats/search?
2. **Partition key:** Does `WHERE` provide every component of the composite partition key? Are tenant and authorization enforced?
3. **Clustering:** Do range/sort predicates match clustering prefixes and order? Do you handle lexicographical vs. numeric ID order?
4. **Scope:** What is the largest partition's row/byte count, and peak QPS on a hot key?
5. **`ALLOW FILTERING`:** If used, is the scan scope quantified and measured in the worst case? Can you eliminate it?
6. **`LIMIT` and paging:** Did you separate returned result counts from rows scanned? Does the driver enforce an overall deadline rather than resetting per page?
7. **Indexes:** Are secondary/SAI indexes truly needed, with version, selectivity, write overhead, and tombstones verified?
8. **Table design:** Do you need tables by user/course/month/day or hash buckets to avoid scans?
9. **Consistency:** Do CL and replica reads satisfy freshness/read-your-writes when required by business rules?
10. **Java Driver:** Long-lived `CqlSession`, prepared statements, bound values, idempotency flags, and query timeouts configured properly?
11. **Errors:** Are Timeout/Unavailable clearly distinguished from empty results and `[applied]=false`?
12. **Operations:** Are p95/p99, request rate, tombstones scanned, compaction, hot partitions, and retry metrics monitored?
13. **Security:** Never let users send arbitrary CQL/`ALLOW FILTERING`; pull tenant from auth context; prevent index/trace data leaks?
14. **Load testing:** Tested with skewed distributions, millions of rows, multi-page reads, and real failover?
15. **Recovery:** Across denormalized tables, do you have event IDs, replay, checkpoints, and reconciliation for partial writes?

## 21. Conclusion

**Cassandra queries perform best when you know exactly which partition holds the data and how to slice rows inside that partition.** The partition key routes; clustering keys bound ranges and sort order; regular columns have no automatic lookup path. `ALLOW FILTERING` can let a query execute, but **never optimizes it**: it can allow Cassandra to scan many partitions/rows before filtering, at a cost you cannot infer from `LIMIT`.

In Java, design each repository method around **one verified access pattern**, using prepared statements with full partition keys, sensible page sizes, deadlines/bulkheads, and contract-aligned consistency levels. When an API requires another query direction, consider **query-specific denormalized tables, time buckets, measured indexes/SAI, or a dedicated analytics tool** rather than slapping `ALLOW FILTERING` onto rejected CQL. Correctness and performance must be validated with realistic data, worst-case latency measurements, and failure recovery tests.

### Guiding References

- Apache Cassandra Documentation — Data Modeling and Partition Keys: https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/
- Apache Cassandra Documentation — CQL Reference: https://cassandra.apache.org/doc/latest/cassandra/developing/cql/
- Apache Cassandra Documentation — Secondary Indexes / SAI, check per installed version: https://cassandra.apache.org/doc/latest/
- Apache Cassandra Java Driver 4.x Documentation: https://docs.datastax.com/en/developer/java-driver/4.17/
- Apache Cassandra Documentation — Operations and Observability: https://cassandra.apache.org/doc/latest/cassandra/managing/
