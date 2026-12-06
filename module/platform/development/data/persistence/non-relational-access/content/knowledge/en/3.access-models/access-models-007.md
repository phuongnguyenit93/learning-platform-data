# Result Ordering, Filtering, and Pagination Must Be Explicitly Defined

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — learn how Java applications access NoSQL storage models (document, key-value, wide-column, graph), choose drivers, and design reads/writes across MongoDB, Redis, Cassandra, and Neo4j. Within the **Access Models** chapter, this lesson focuses on list-query contracts: **which conditions filter data, how results are ordered, and how the next page is fetched**.

An API may return the right 20 records on page one yet produce duplicates, skipped items, or shifting order on page two. The root cause rarely lies in `LIMIT` syntax: it is failing to define filters, a unique sort key, and pagination rules under mutating data. In NoSQL, those choices also directly affect storage layout, indexes, partition keys, latency, and query cost.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Write list API contracts specifying **filters, sort order, missing/`null` handling, page limits, and next-page semantics** clearly.
2. Explain why a **total, deterministic order** is needed: `ORDER BY createdAt DESC` is insufficient when multiple records share timestamps; a unique tie-breaker key is required.
3. Distinguish **offset/limit**, **keyset/seek cursors**, **driver paging state**, and **snapshot/as-of pagination**, including costs and limitations under concurrent updates.
4. Design appropriate queries for MongoDB, Redis, Cassandra, and Neo4j from Java while avoiding unintended full scans.
5. Verify edge cases with tied sort values, concurrent inserts/updates/deletes across pages, tampered or expired tokens, and multi-tenant isolation.

## 2. Start from the API Contract, Not the Query

Suppose a Java application exposes a tenant's order list:

```http
GET /v1/orders?status=PAID&createdFrom=2026-11-01T00:00:00Z&createdTo=2026-12-01T00:00:00Z&pageSize=20&pageToken=...
Authorization: Bearer <access-token>
```

A sufficiently clear specification might read:

| Property | Testable Contract |
| --- | --- |
| **Data scope** | Only view orders belonging to the tenant from auth credentials; never trust client-supplied `tenantId` for authorization |
| **Filters** | `status` within valid enum values; `createdFrom` **inclusive**, `createdTo` **exclusive**; predicates combined with AND |
| **Ordering** | `createdAt DESC, id DESC`; `createdAt` stored in a unified time standard; `id` unique and immutable |
| **Page size** | Default 20, max 100; zero, negative, or oversized values rejected |
| **Continuation** | Subsequent page fetches records **after the last returned item**, preserving original order and filters |
| **Token** | Token cannot alter tenant, filters, or sort; versioned and time-limited; client receives an opaque string |
| **Concurrent changes** | Standard pages reflect live data, **without promising a full-dataset snapshot**; specify behavior when status or sort keys change |
| **Response** | Returns `items`, `nextPageToken` if more exist, `hasMore`; include `totalCount` only when genuinely required and its calculation documented |

Example response:

```json
{
  "items": [
    {
      "id": "ord-104",
      "status": "PAID",
      "createdAt": "2026-11-20T10:15:30.000Z"
    }
  ],
  "nextPageToken": "opaque-signed-token",
  "hasMore": true
}
```

Saying "sort newest first" is not a clear enough contract. Specify **newest by which field**, tie-breaking rules, whether canceled/soft-deleted items appear, timezone, timestamp precision, and mutation behavior.

## 3. Result Ordering: Total Order Is Required

### 3.1. No ORDER BY Means No Guaranteed Order

Never rely on "natural order," physical storage order, insertion order, hash order, or coincidental ordering seen on tiny test datasets. Adding replicas, changing indexes, running parallel scans, or altering query plans can make the same query return different orders.

Consider the table sorted by `createdAt DESC`:

| `id` | `createdAt` |
| --- | --- |
| `o-09` | 10:05:00.000 |
| `o-08` | 10:05:00.000 |
| `o-07` | 10:05:00.000 |
| `o-06` | 10:04:59.000 |
| `o-05` | 10:04:58.000 |

If page 1 takes two items, three orders sharing `createdAt` can swap positions across two calls. Specifying **`ORDER BY createdAt DESC, id DESC`** removes ambiguity, provided `id` is unique and comparison rules are consistent.

For descending two-field sorting, records **after** cursor `(lastCreatedAt, lastId)` satisfy:

```text
createdAt < lastCreatedAt
OR (createdAt = lastCreatedAt AND id < lastId)
```

For ascending sort, flip the comparison operators. With mixed sort directions (`score DESC, id ASC`), construct predicates from **each field's** comparison rule; flipping one sign blindly is not enough.

### 3.2. Edge Cases to Decide Upfront

- **Missing or `null` values:** Should they appear? If so, first or last, and is missing treated differently from `null`? Avoid letting each database pick defaults inconsistently across services.
- **Strings and collation:** Are `An`, `an`, and accented characters compared byte-wise, normalized Unicode, or language collation? Configure indexes and queries consistently.
- **Time:** Use one canonical time standard (typically UTC) and defined precision; `2026-11-20T10:00:00Z` differs from unconverted local time.
- **Unique key:** `id`/`_id` must be unique within the result scope and have stable ordering. String UUID v4 can still act as a tie-breaker even without encoding chronological order.
- **Mutable sort fields:** `updatedAt`, `score`, and `popularity` can change between pages; sorting by them requires clearly stating stability expectations or using a ranking version/snapshot.

**Note:** A query with a proper `ORDER BY` can still paginate incorrectly if a tie-breaker is missing or records mutate in ways that shift them across page boundaries.

## 4. Filtering: Clear Predicates, Ranges, and Semantics

The result set must be determined **before sorting and paginating**:

```mermaid
flowchart LR
    A[Verify permissions and tenant] --> B[Normalize filters]
    B --> C[Apply predicates to data]
    C --> D[Total ordering]
    D --> E[Apply cursor predicate]
    E --> F[Fetch pageSize + 1]
    F --> G[Return page and token]
```

If filtering occurs in Java **after the database returns 20 items**, the API may yield only 4 items even though hundreds of matching records remain in the database. Worse, subsequent pages can skip items because the cursor advances over the unfiltered slice.

| Decision | Clear Example | Confusion to Avoid |
| --- | --- | --- |
| Predicate combination | `status IN (PAID, SHIPPED) AND amount >= 100` | Mixing up AND with OR |
| Time ranges | `createdAt >= from AND createdAt < to` | Using `<= 23:59:59`, missing the last sub-second |
| Null/missing | `deletedAt` absent or null treated as not deleted per contract | One store distinguishes missing/null while another does not |
| Strings | Filter `name` by exact match, prefix, or substring? Case/diacritic sensitive? | Using generic "search" without defining the operator |
| Enums | `status=PAID` valid; unknown status returns 400 | Returning an empty list for invalid input |
| Defaults | Omitting `status` means all statuses the user is allowed to view | Enforcing an undocumented default status filter |
| Access control | Tenant from verified auth token is always mandatory | Trusting `tenantId` passed in query params or cursor |
| Soft delete | Default `deletedAt IS NULL` per defined rule | Soft-deleted rows reappearing on a different query path |

When filters change, **previous page tokens become invalid**. Also determine which filters have index support; "filter on any attribute" APIs often trigger full scans, unbounded cost, or rejected queries.

## 5. Pagination Approaches and Trade-offs

### 5.1. Offset/Limit: Simple Yet Increasingly Costly and Prone to Drift

```text
GET /orders?offset=0&limit=20
GET /orders?offset=20&limit=20
```

Offset works well for small datasets, nearly static lists, or UIs needing to jump to page 12. However, many stores must scan and discard leading records before returning a page, so latency climbs with large offsets. If new records are inserted at the top between requests, the last item on page 1 repeats on page 2; if an early record is deleted, an item is skipped.

**Do not use unbounded offsets** as the default contract for feeds or large datasets. Where offset exists, cap maximum offset and document cost and drift behavior.

### 5.2. Keyset/Seek Cursor: Continuing from the Page's Last Key

Instead of asking "skip 1 million rows," the client asks "fetch 20 items after `(createdAt, id)`." With an appropriate index, the query can seek directly to the target key range.

Assuming `createdAt DESC, id DESC`, if page 1 ended at `(10:05:00, o-08)`, page 2 fetches pairs smaller than that tuple in descending order. When a new order is inserted ahead of the cursor, it **does not shift positions** of items behind the cursor as offset does.

Implementation spec:

1. Query with the **same filters and same sort**, adding the "after cursor" predicate.
2. Fetch up to `pageSize + 1` records.
3. Return at most `pageSize`; the extra item proves another page exists at query time.
4. If more exist, build the token from **the last item actually returned**, not the extra probe item.
5. When no extra item exists, `nextPageToken = null`.

Cursors work well only when sort keys are comparable, include a unique tie-breaker, and are backed by a query path/index. **Keyset does not create a snapshot**: records changing sort keys or matching filters between requests can still duplicate or disappear.

### 5.3. Driver Paging State: Database Internal Tokens

Some drivers (notably Cassandra) provide paging state to continue the same query without manually constructing key predicates. Paging state is **opaque** data tied to the exact query string, parameters, driver version/config, and internal assumptions; never treat it as a business sort key or persist it long-term.

- Do not reuse paging state across different queries, tenants, filters, or sorts.
- Never parse or tamper with the token; when exposing to clients, bind authorization, version, expiry, and integrity checks.
- Paging state **is not by default a consistent snapshot** across page 1 through the end.

### 5.4. Snapshot/As-Of Pagination: When a Consistent Result Set Is Needed

Reconciliation reports, audit exports, or batch jobs traversing every record may require "page 1 through the last page see the same data version." This requires an appropriately scoped snapshot/transaction mechanism, data versioning, a frozen ID list, or an immutable checkpointed event stream.

Putting `asOf=...` into a token **does not magically turn a query into a snapshot** unless historical versions are stored or the database supports versioned reads. Adding `createdAt <= asOf` blocks newer inserts, yet fails to handle updates, deletes, or backdated late writes.

| Criterion | Offset | Keyset Cursor | Driver Paging State | Snapshot / Data Versioning |
| --- | --- | --- | --- | --- |
| Jump to arbitrary page | Natural | Hard | Typically no | Depends on design |
| Deep pages | Often costly to skip | Efficient with index | Depends on store/partition | Depends on read mechanism |
| Resists drift from head inserts | Poor | Better | Not generally guaranteed | Good if true snapshot |
| Stable under edits/deletes | No | Not completely | Not by default | Per snapshot/version |
| Best fit | Small sets, admin views | Feeds, large lists | Cassandra single-partition reads | Exports, audits, reconciliation |

## 6. MongoDB: Combining Filters, Compound Indexes, and Keyset in Java

Document stores allow combining filters, ordering, and limits. For this query:

```javascript
db.orders.find({
  tenantId: "t-42",
  status: "PAID"
}).sort({ createdAt: -1, _id: -1 }).limit(21);
```

Design the matching index when the first two predicates are always equality checks:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

Unique `_id` acts as tie-breaker; `createdAt` should be immutable. This index is not necessarily optimal for other filter combinations. If the API allows omitting `status` or sorting by `amount`, evaluate dedicated indexes and query plans via `explain()` instead of assuming one index serves all.

Example using **MongoDB Java Sync Driver** (imports omitted; `collection` is `MongoCollection<Document>`):

```java
record Anchor(Date createdAt, ObjectId id) {}
record Page(List<Document> items, Anchor nextAnchor) {}

static Page loadPage(
    MongoCollection<Document> collection,
    String tenantId,
    String status,
    Anchor after,
    int pageSize
) {
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("pageSize must be in [1, 100]");
    }

    List<Bson> conditions = new ArrayList<>();
    conditions.add(Filters.eq("tenantId", tenantId));
    conditions.add(Filters.eq("status", status));

    if (after != null) {
        conditions.add(Filters.or(
            Filters.lt("createdAt", after.createdAt()),
            Filters.and(
                Filters.eq("createdAt", after.createdAt()),
                Filters.lt("_id", after.id())
            )
        ));
    }

    List<Document> fetched = collection
        .find(Filters.and(conditions))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")
        ))
        .limit(pageSize + 1)
        .into(new ArrayList<>());

    boolean hasMore = fetched.size() > pageSize;
    List<Document> items = List.copyOf(
        fetched.subList(0, Math.min(pageSize, fetched.size()))
    );

    Anchor next = null;
    if (hasMore) {
        Document last = items.get(items.size() - 1);
        next = new Anchor(last.getDate("createdAt"),
                          last.getObjectId("_id"));
    }

    return new Page(items, next);
}
```

This example uses `Date` and `ObjectId` matching stored types. At the HTTP layer, never send a raw `Anchor` to the client: encode it into a token enforcing integrity, tenant, filters, sort, and expiration as shown in section 10.

**Points to consider:** `skip(n)` remains reasonable when `n` is small, but avoid deep offsets. Replica `readPreference` and `readConcern` affect observed freshness; indexes do not guarantee pages read at different times share a snapshot. Holding a snapshot transaction open across multiple UI pages hits operational limits and should not be used just for scrolling.

## 7. Redis: Ordered Structures Must Be Explicitly Designed

Redis **Hashes** and plain key lookups do not offer built-in "filter and sort all records" like a general search engine. Typically you must maintain ordered access structures:

- **Sorted Set (ZSET):** members carry a `score`, suited for leaderboards, timestamps, or feeds; `ZRANGE`/`ZREVRANGE` query ordered ranges. When members share the same score, Redis breaks ties lexicographically by member.
- **Filtered Set/ZSET:** If filtering routinely by `tenant + status`, maintain an index `orders:{t-42}:PAID`; on status change, move membership properly and evaluate atomicity, especially under Redis Cluster.
- **Redis Streams:** `XREAD` advances by Stream ID, suited to stream-ordered event logs; does not replace arbitrary attribute filtering.

Example order-creation time index:

```redis
ZADD orders:{t-42}:PAID 1795169730000 "ord-104"
ZADD orders:{t-42}:PAID 1795169730000 "ord-103"
ZADD orders:{t-42}:PAID 1795169729000 "ord-102"
ZRANGE orders:{t-42}:PAID +inf -inf BYSCORE REV LIMIT 0 21 WITHSCORES
```

`score` stores epoch milliseconds and `member` holds the unique ID. For equal scores, member lexicographical order decides ties; specify rules if you must match `createdAt DESC, id DESC`. Reading page 1 with `LIMIT` or rank is simple, whereas **seeking accurately by `(score, member)`** cannot just check `score < lastScore` because tied members would be skipped. Options include handling tied groups deterministically, encoding composite seekable rank keys, or picking another store better suited to cursor pagination.

Using rank-based offsets (`ZREVRANGE key start stop`) causes rank positions to shift whenever members are added, deleted, or re-scored between pages. `SCAN`/`HSCAN`/`ZSCAN` are incremental iteration commands only; they **do not guarantee business sort order** and may emit duplicates while mutating.

**Transactions and sync:** Maintain source data alongside ZSET indexes via Lua/MULTI within supported key boundaries; when MongoDB/Cassandra holds the truth, ZSET updates are usually asynchronous and must declare acceptable lag. ZSETs are also subject to persistence config and potential loss of recent edits upon failover.

## 8. Cassandra: Partition Keys and Clustering Order Dictate Access Paths

Wide-column stores like Cassandra require query-driven tables. If an API lists orders by tenant, status, and month, create a table tailored to that query:

```sql
CREATE TABLE orders_by_tenant_status_month (
    tenant_id uuid,
    status text,
    yyyy_mm text,
    created_at timestamp,
    order_id uuid,
    amount decimal,
    PRIMARY KEY (
        (tenant_id, status, yyyy_mm),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
```

Querying a single known partition:

```sql
SELECT order_id, amount, created_at
FROM orders_by_tenant_status_month
WHERE tenant_id = ?
  AND status = ?
  AND yyyy_mm = ?;
```

Within each partition, clustering columns govern storage and retrieval order. `created_at` may collide; `order_id` breaks ties and yields a total order. This table does not automatically return a list across **multiple months and all statuses** in one global order. Supporting that requires additional access tables, a multi-partition merge layer with custom cursors, or adjusted API contracts.

With **DataStax/Apache Cassandra Java Driver 4**, configure fetch size and use driver paging state:

```java
PreparedStatement prepared = session.prepare(
    "SELECT order_id, amount, created_at " +
    "FROM orders_by_tenant_status_month " +
    "WHERE tenant_id = ? AND status = ? AND yyyy_mm = ?"
);

BoundStatement statement = prepared.bind(
    tenantId, status, yearMonth
).setPageSize(20);

// For subsequent pages, supply a valid paging state
// for the exact same query and parameter values.
ResultSet rows = session.execute(statement);
// Extract a single page and paging state per the driver version's API;
// avoid unintentionally consuming the entire ResultSet.
```

**Distinction:** `setPageSize(20)` controls **per-fetch page size** from Cassandra, not an HTTP cap of 20 records. The driver transparently fetches subsequent pages if code keeps iterating `ResultSet`. To surface paging state in an API, explicitly loop over one page, validate state, and protect the token. Paging state binds to the statement text, not an immutable database snapshot.

Avoid using `ALLOW FILTERING` as a general solution to filter `amount` or arbitrary `status` values on tables not built for it: it can scan vast data and cause unpredictable latency. For multiple access paths, design additional query tables (denormalization), workload-appropriate indexes, or a dedicated search engine.

## 9. Neo4j: Filter the Graph Before Ordering and Limiting

Graph databases allow filtering relationships and returning node properties. However, matching millions of paths before sorting can exhaust memory. Clearly separate **relationship filtering** from **ordering result records**.

Example listing an author's published posts:

```cypher
MATCH (author:User {id: $authorId})-[:PUBLISHED]->(p:Post)
WHERE p.visibility = 'PUBLIC'
  AND (
    $afterPublishedAt IS NULL
    OR p.publishedAt < datetime($afterPublishedAt)
    OR (
      p.publishedAt = datetime($afterPublishedAt)
      AND p.id < $afterId
    )
  )
RETURN p.id AS id,
       p.publishedAt AS publishedAt,
       p.title AS title
ORDER BY p.publishedAt DESC, p.id DESC
LIMIT $fetchLimit
```

Java invocation using Neo4j Java Driver:

```java
try (var session = neo4jDriver.session(
        SessionConfig.forDatabase("neo4j"))) {

    Map<String, Object> parameters = new HashMap<>();
    parameters.put("authorId", authorId);
    parameters.put("afterPublishedAt", afterIsoTime);
    parameters.put("afterId", afterId);
    parameters.put("fetchLimit", pageSize + 1);

    List<Map<String, Object>> page = session.executeRead(tx ->
        tx.run(cypher, parameters).list(record -> Map.of(
            "id", record.get("id").asString(),
            "title", record.get("title").asString(),
            "publishedAt", record.get("publishedAt").asZonedDateTime()
        ))
    );
}
```

**Code note:** Parameters use `HashMap` because on page 1, `afterPublishedAt` and `afterId` can be `null` (`Map.of` rejects `null`). `cypher` and `afterIsoTime` are validated/normalized inputs. Place uniqueness constraints on `User.id` and `Post.id` per design; inspect `EXPLAIN`/`PROFILE` to verify index usage and effective cardinality bounds.

If a `MATCH` pattern can yield the same post multiple times (multiple relationships/paths), decide whether `DISTINCT` is required before paginating. Without it, one post can consume multiple "slots" on a page. Reading from cluster members and passing bookmarks affects read-your-writes, yet bookmarks do not turn multi-page sequences into snapshots.

## 10. Designing Secure, Evolvable Page Tokens

A practical page token should be an opaque server-generated string. Its logical payload might look like (shown prior to encoding and signing):

```json
{
  "v": 1,
  "tenant": "t-42",
  "filterHash": "sha256-of-normalized-filters",
  "sort": ["createdAt:desc", "id:desc"],
  "lastCreatedAt": "2026-11-20T10:15:30.000Z",
  "lastId": "ord-104",
  "pageSize": 20,
  "expiresAt": "2026-11-20T10:30:00Z"
}
```

Recommended workflow:

1. **Normalize filters** into a canonical form (UTC times, enum sets, strings, date bounds), then hash them; include implicit filters like soft-delete and access rules that affect the dataset.
2. **Bind tenant and permissions:** derive tenant from the authenticated identity on the current request. Verify the token matches the requested tenant, filters, and sort.
3. **Protect integrity:** base64url-encode and sign with HMAC or use an equivalent authenticated token. Plain Base64 **does not stop tampering**. If tokens contain sensitive values, encrypt them or store only an opaque server-side state reference.
4. **Version and expire:** reject expired, malformed, or legacy-sort tokens. Return a clear error instructing clients to restart from page 1.
5. **Cap resources:** bound `pageSize`, token length, filter count, and query complexity. Never allow clients to pick arbitrary sort fields lacking index support.
6. **Do not promise "exactly once" from cursors alone:** add dedicated deduplication/reconciliation if scanning drives business side effects.

A simple API-layer Java response model:

```java
record PageResponse<T>(
    List<T> items,
    String nextPageToken,
    boolean hasMore
) {}
```

If returning `totalCount`, clarify whether it is **exact at query time**, **estimated**, or **omitted**. On distributed datasets, count queries can cost vastly more than fetching one page, and totals can change between requests.

## 11. Handling Concurrently Mutating Data

Consider page 1 returned sorted by `createdAt DESC, id DESC`:

```text
Page 1: [o-09, o-08]   cursor = (10:05:00, o-08)
Remaining: [o-07, o-06, o-05]
```

| Event Between Two Requests | Offset Failure Mode | Typical Keyset Behavior | Contract to State |
| --- | --- | --- | --- |
| Insert `o-10` at head | Repeats `o-08` on page 2 | `o-10` precedes cursor, stays out of page 2 | New items appear only on reload from start |
| Delete `o-09` | May skip `o-07` | Resumes from `o-08` and sees `o-07` if still present | Deleted items need not appear |
| Update `o-07`'s `createdAt` newer than cursor | May duplicate/skip | `o-07` jumps ahead of cursor, may be missed | Sort keys should be immutable or snapshots used |
| Change `o-07`'s `status` out of filter | Page may have fewer items | `o-07` no longer matches | Filters apply at each query's point in time |
| Scores change continuously | Pages jitter/duplicate | Keyset can still repeat or miss due to score changes | Pin ranking version/window or label list as live |

Promising "clients read **every record exactly once** across 100 pages while data mutates continuously" is a strong requirement. It demands real snapshots/cutoffs, versioned tables, immutable IDs, and progress tracking; adding `ORDER BY` or a cursor alone will not suffice.

## 12. Verifying Contracts with Tests and Metrics

| Test Case | Data / Action | Expected Outcome |
| --- | --- | --- |
| Tie-breaker | 50 records with identical `createdAt`, `pageSize=7` | Zero duplicates/skips on static data; consistent ID order |
| Filter before paginate | 100 records, only 13 match filter | Retrieves all 13 across pages; never filters post-`LIMIT` |
| Time boundaries | Records at exact `from`, exact `to`, and ±1 ms | Includes `from`, excludes `to` per `[from,to)` contract |
| String normalization | Mixed case, diacritics, Unicode | Matches documented collation rules |
| Head insert before cursor | Insert newest item after page 1 | No duplicates from offset shift; new item does not leak onto page 2 |
| Sort/filter mutation | Order changes `updatedAt` or `status` between calls | Matches documented bounds; test snapshot if snapshot promised |
| Token tampering | Alter `tenant`, filter hash, timestamp, or signature | Rejected; never leaks cross-tenant data |
| Expired/old-version token | Send legacy token | Clear error response prompting restart |
| Page bounds | `pageSize=0`, `101`, oversized token | Rejected per contract; no unbounded resource allocation |
| Deep page performance | Read early, middle, deep pages on large dataset | Measure p95/p99, rows read, index/scan usage, CPU |
| Node swap/replica reads | Failover or switch read replica between pages | Stability and freshness match guarantees, no assumed snapshot |
| Multi-partition Cassandra | Query different month and status filter | Never reuses state on wrong query; defined merge if supported |

Measure via MongoDB **`explain`/execution plans**, Neo4j **`EXPLAIN`/`PROFILE`**, Redis command/latency stats, and Cassandra traces and paging metrics. Key metrics include rows scanned per row returned, p95/p99 latency, invalid token rates, index traversal efficiency, and latency growth versus page depth.

## 13. Practice Exercise and Review Questions

**Scenario:** A Java application must provide three APIs:

- **A.** List 1 million orders by `tenantId`, `status`, and date range; newest first, supporting infinite scroll.
- **B.** Leaderboard of 1,000 users whose scores can change every second.
- **C.** Account event log read sequentially in time, bucketed by month.

**Task:** For each API, fill out this specification template before choosing a database:

```text
scope_and_authorization:
filters_and_null_semantics:
sort_fields_and_tie_breaker:
page_size_limits:
cursor_or_paging_state:
concurrent_change_contract:
required_index_or_partition_key:
consistency_and_replica_assumptions:
failure_and_expiration_behavior:
test_cases:
```

Analysis hints:

- **A:** MongoDB combines filters and compound indexes; keyset on `createdAt, _id` avoids deep offsets. If arbitrary filter/sort flexibility is requested, measure and restrict valid combinations.
- **B:** Redis ZSET works well for rankings, though volatile scores and tie-breakers must be specified. For jitter-free leaderboards, consider pinning periodic ranking snapshots.
- **C:** Cassandra fits when partitioned by account/bucket and clustering keys match chronological order; spanning multiple buckets requires defining a merge algorithm or capping queries to one bucket per request. Driver paging state must be treated as an internal query-bound token.

**Questions to answer:** If two items share the same sort key, which comes first? If filtering `status=PAID` and a record flips to `REFUNDED` between pages, what does the client see? If page 2 hits a lagging replica, do guarantees still hold? Is a signed token carrying another tenant valid? To export all records at one point in time, is plain keyset sufficient or is a snapshot needed?

## 14. Pre-Release Checklist for List APIs

- [ ] Access scope/tenant applied in the query, independent of client-supplied cursor contents.
- [ ] Filters precisely documented: operators, AND/OR, timezone, enums, missing values, soft-deletes.
- [ ] Total sort order with unique tie-breaker; consistent collation/null rules.
- [ ] Appropriate pagination strategy: bounded offset, indexed keyset, or protected driver paging state.
- [ ] Tokens bind query and permissions with signature/expiry/version; size and resources capped.
- [ ] Behavior under concurrent inserts/updates/deletes between pages documented and tested.
- [ ] Indexes/partitions/rank structures support the exact query; no accidental scans.
- [ ] Tested duplicate sort keys, concurrent mutations, deep pages, failovers, and invalid tokens.

**Core takeaway:** NoSQL access modeling starts from *dataset selection predicates*, *total ordering rules*, and *cross-page continuation guarantees*. Only once those three form a testable contract does a Java application have a sound basis for choosing MongoDB, Redis, Cassandra, or Neo4j alongside matching indexes, drivers, and read paths.
