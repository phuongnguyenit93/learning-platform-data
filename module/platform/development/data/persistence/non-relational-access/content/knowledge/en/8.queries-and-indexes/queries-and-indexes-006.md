# Stable Ordering and Data Mutation Between Pages

## 1. Problem: The Same List, Yet the Next Page Can Differ

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications interact with multiple NoSQL models: MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). When lists contain thousands to millions of items, APIs typically return pages. Yet between two API calls, the system may keep inserting new records, deleting old ones, modifying timestamps, or changing priority scores. Paginated results are therefore not naturally static.

Suppose an API displays the newest events ordered by `createdAt` descending. When reading Page 1, the data is:

| Order | ID | createdAt (illustrative value) |
|---:|---|---:|
| 1 | A | 100 |
| 2 | B | 99 |
| 3 | C | 98 |
| 4 | D | 97 |
| 5 | E | 96 |
| 6 | F | 95 |

With page size 3, Page 1 contains **A, B, C**. Before the user requests Page 2, the system inserts **X** with `createdAt = 101`. The new list becomes **X, A, B, C, D, E, F**.

| Approach to Fetch Page 2 | Result | Issue or Benefit |
|---|---|---|
| Skip first 3 records of current list (offset 3) | C, D, E | C is duplicated because new record X shifted item positions |
| Resume after previous page's last key (keyset: `createdAt < 98`) | D, E, F | Avoids duplicating C upon **head-of-list insertions** |

The example above has no tied timestamps yet. In practice, multiple events can share `createdAt`, making a timestamp-only condition insufficient. Moreover, if a record **changes its sort timestamp**, keyset pagination can still skip or duplicate it. These are two distinct problems to solve separately:

1. **Deterministic total order:** when data is unchanged, every record has a fixed position relative to others.
2. **Consistency across reads:** when data mutates, do users expect a live list or a fixed snapshot?

A `sort` or `ORDER BY` clause alone solves only the first part when sort keys distinguish every record. It does not freeze the dataset across an entire pagination session.

## 2. What Is Stable Ordering?

Suppose an order list sorts by `createdAt DESC`. Two orders share a timestamp:

```text
o-100  createdAt = 2026-11-29T09:00:00Z
o-101  createdAt = 2026-11-29T09:00:00Z
```

Sorting solely by `createdAt` leaves relative order undefined. The database can return tied records in differing order depending on execution plans, shards/replicas, updates, or runtime state. Fetching pages across separate requests can swap positions, causing duplicates or omissions **even without significant inserts/deletes**.

The solution is adding a unique, consistently comparable **tie-breaker key**:

```text
ORDER BY createdAt DESC, id DESC
```

For every distinct pair of records, at least one component of the sort key must differ. If `id` is unique within the queried set and compares consistently, `(createdAt, id)` defines a total order.

### 2.1. Properties of a Good Sort Key

| Requirement | Why It Matters |
|---|---|
| Defined comparison order | All records compare under identical criteria |
| Unique tie-breaker | Prevents ambiguity when multiple records share the primary key |
| Consistent types and normalization | Differing strings, numbers, timestamps, timezones, or collations shift order |
| Prefer immutability during paging | If a sort key mutates, records can cross page boundaries |
| Supports continuation predicates | Cursors must clearly identify records following the last seen position |
| Matches index/storage layout | Accurate ordering that triggers full scans or large sorts fails under load |

**Never assume `createdAt` is unique.** Timestamps may be rounded to milliseconds or generated concurrently across nodes. **Never assume IDs are time-ordered**: a random UUID can serve as a tie-breaker without encoding creation order.

For datasets with `null`, missing fields, mixed numeric types, accented strings, or varying timezones, explicitly define normalization and ordering. For example: normalize timestamps to UTC and a uniform BSON/CQL type; in multi-tenant systems, apply tenant filters prior to pagination. Even with case-insensitive collations for names, still include ID to break ties among equivalent strings.

### 2.2. Sort Keys and Required Indexes

Stable ordering **does not automatically mean fast queries**. MongoDB example filtering `tenantId` and ordering descending by time and ID:

```javascript
db.events.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});

db.events.find({ tenantId: "tenant-7" })
  .sort({ createdAt: -1, _id: -1 })
  .limit(20);
```

A compound index is a candidate to evaluate for this query pattern. Use `explain("executionStats")` to confirm the plan, examined records, and cost. Adding extra filter conditions or sorting by another field may prevent the existing index from serving effectively.

## 3. Offset Pagination vs. Keyset Pagination

### 3.1. Offset: Taking the “Nth Position” of the Current Set

Offset pagination uses page number and page size:

```text
page = 2, size = 20
offset = (page - 1) * size = 20
```

MongoDB example:

```javascript
db.events.find({ tenantId: "tenant-7" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(20)
  .limit(20);
```

Offset suits UIs that jump directly to numbered pages. However, it depends on **the relative position of records at each request's timestamp**. Inserts/deletes ahead of the cursor shift which item sits at offset 20. At deep offsets, the database also skips past many results, making cost grow with page position.

A tie-broken sort stabilizes order **within a single static snapshot**, yet does not protect against position shifts from inserts/deletes between requests.

### 3.2. Keyset/Cursor: Resuming After the “Last Seen Key”

Keyset (seek pagination) uses the last sort key values from the previous page as the starting point. For `createdAt DESC, _id DESC`, the condition for records **following** `(lastCreatedAt, lastId)` is:

```text
createdAt < lastCreatedAt
OR
(createdAt = lastCreatedAt AND id < lastId)
```

For ascending order, flip comparisons to `>`. With mixed ascending/descending fields, construct lexicographical comparisons per field's direction rather than flipping signs blindly.

Keyset properties:

- Independent of how many elements sit **ahead** of the cursor, making it far steadier than offset under head-of-feed insertions.
- Can leverage indexes matching the boundary and ordering, avoiding huge offset skips.
- Does not support jumping straight to “page 500” by number alone without precomputed cursors/anchors.
- Does not create a snapshot; records whose sort keys mutate or that get deleted between requests still affect results.

### 3.3. Reading One Extra Item to Detect Next Pages

If an API returns 20 records, you can often query **21 records** to determine if another page exists:

1. Query with `limit = pageSize + 1`.
2. Return **at most the first 20 records**.
3. If the 21st record arrived, set `hasNext = true`.
4. Generate the cursor from the **last record returned to the user**, not the 21st probe record.

Building the cursor from the extra probe record accidentally skips that record on the next request. This check only reflects whether another record existed at query time; it does not guarantee that record still exists when the client requests the next page.

## 4. How Mutating Data Between Pages Affects Results

In continuously written systems, analyze each mutation type separately:

| Mutation After Reading Page 1 | Offset | Keyset on Immutable Keys |
|---|---|---|
| Insert new record **ahead** of read position | Likely duplicates last items of prior page | Usually avoids duplicating already-read items; new head items stay outside later pages |
| Delete record **ahead** of read position | Can skip unseen items as offset shifts backward | Usually does not shift continuation boundary |
| Insert new record **after** cursor | Can appear on subsequent pages | Can appear if past cursor; not a snapshot |
| Delete unread record further down | Result set shrinks | Result set shrinks |
| Modify field used for sorting | Can duplicate or skip | **Can still duplicate or skip** when record crosses cursor boundary |
| Change non-filter, non-sort field | Returned content reflects newer state | Returned content reflects newer state; ordering unaffected |
| Modify attribute in filter predicate | Record may enter or leave result set | Record may also enter or leave result set |

**Counterexample for keyset:** Page 1 returns A(100), B(99), C(98). Next, E's `createdAt` increases from 96 to 102, moving ahead of cursor C(98). Page 2 querying `createdAt < 98` sees D and F, **skipping E** even though E belonged to the initial result set.

Conversely, if A's timestamp later drops from 100 to 94, A can reappear on a later page. **Unique tie-breakers only resolve ties at identical values**; they do not stop mutating records from crossing cursor boundaries.

### 4.1. Defining “Correct” by Product Intent

| List Type | Appropriate Contract | Starting Strategy |
|---|---|---|
| News feed, recent activity | Favor continuous freshness; accept refresh for newer items | Keyset on immutable creation time + ID; “load newer” prompt |
| Admin lists | Tolerate live updates; avoid duplicates in-session if possible | Keyset, clear filter/sort, consider client-side dedup |
| Point-in-time report exports | Require consistent set, zero skips/dupes from updates | Appropriate snapshot/transaction, or materialize ID list |
| Immutable event history | Append-only writes, sort keys never edited | Keyset or partition paging state; policy for late-arriving events |
| Dynamic score-ranked lists | Scores mutate continuously | Pin a “ranking version” / session snapshot when zero duplicates are required |

No single pagination mechanism fits every use case. When needing “the exact complete set at time T”, **keyset and indexes alone are insufficient**. Add visibility guarantees: snapshots, immutable data, result versions, or pinned ID lists.

### 4.2. Strategies to Increase Stability

**Immutable keys:** use `eventSequence`, write-once `createdAt`, or controlled ordered IDs. Avoid sorting by `updatedAt` when paginating immutable history.

**High-water mark:** on Page 1, record the upper bound allowed on subsequent pages, e.g., `sequence <= maxSequenceAtStart`. This keeps newer sequences out, yet **does not** freeze updates/deletes or late-arriving older records. If IDs/sequences are pre-allocated before delayed writes, this mark still does not yield a true snapshot.

**Frozen ID lists:** materialize matching IDs/ranks at start, store with TTL, and paginate over that frozen list. Requires memory budgeting, result limits, handling deleted items, and tenant/user access checks.

**Database-supported snapshots:** where transactions or snapshot reads fit, read pages within one snapshot. Assess snapshot retention cost, isolation, and holding transactions across multiple HTTP requests—rarely practical for slow interactive user browsing.

**ID deduplication:** client/server can drop already-displayed IDs, though this only prevents duplicates **without restoring skipped items**. Never present dedup as a snapshot solution.

## 5. MongoDB: Total Ordering and Seek Pagination

MongoDB provides `find`, `sort`, `skip`, `limit`, indexes, and read concerns. For tenant event history, you can design `createdAt DESC, _id DESC` order.

### 5.1. Page 1 and Next Page in MongoDB Queries

Assume `createdAt` is BSON Date, `_id` is a unique String, and every displayed document has both fields. Planned index:

```javascript
db.events.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});

// First page, returning 20 items: fetch 21 to determine hasNext.
db.events.find(
  { tenantId: "tenant-7" },
  { _id: 1, createdAt: 1, eventType: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(21);
```

Suppose the last **returned** record has `createdAt = 2026-11-29T09:00:00Z` and `_id = "evt-42"`:

```javascript
const cursorTime = ISODate("2026-11-29T09:00:00Z");
const cursorId = "evt-42";

db.events.find(
  {
    tenantId: "tenant-7",
    $or: [
      { createdAt: { $lt: cursorTime } },
      { createdAt: cursorTime, _id: { $lt: cursorId } }
    ]
  },
  { _id: 1, createdAt: 1, eventType: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(21);
```

The `$or` predicate captures lexicographical ordering on `(createdAt, _id)`. It preserves records with matching timestamps and smaller IDs under the same comparison rules. **Do not filter only `createdAt < cursorTime`**, as that drops unseen records sharing that exact timestamp.

If `_id` is a BSON `ObjectId`, cursors must restore an actual `ObjectId`, never arbitrarily converting to Strings for comparison. With collations or mixed types in a field, ensure token representations and predicates match the initial query.

### 5.2. Java with MongoDB Sync Driver

Example explicitly building the next-page predicate:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

record EventCursor(Date createdAt, String id) {}

final class MongoEventPages {
  static List<Document> readPage(
        MongoCollection<Document> events,
        String tenantId,
        EventCursor after,
        int pageSize) {
    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid pageSize");
    }

    Bson filter = Filters.eq("tenantId", tenantId);
    if (after != null) {
        Bson afterCursor = Filters.or(
            Filters.lt("createdAt", after.createdAt()),
            Filters.and(
                Filters.eq("createdAt", after.createdAt()),
                Filters.lt("_id", after.id())));
        filter = Filters.and(filter, afterCursor);
    }

    return events.find(filter)
        .projection(Projections.include("_id", "createdAt", "eventType"))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")))
        .limit(pageSize + 1)
        .into(new ArrayList<>());
  }
}
```

In the service layer, drop the extra element, set `hasNext`, and build the token from `(createdAt, _id)` of the **last returned** record. Cursors should be encrypted/signed or integrity-checked per API policy. The snippet assumes the database principal only reads authorized data and the server injects the tenant filter from authenticated identity rather than trusting client-supplied `tenantId`.

### 5.3. Consistency Across MongoDB Reads

A single query with an appropriate read concern provides guarantees for *that read*. However, **two separate HTTP requests issuing two separate queries do not automatically share one snapshot**, even with fixed `sort` or `majority` read concern.

When a true point-in-time capture is required, evaluate transactions/snapshot reads suited to your MongoDB topology and version, or materialize ID lists/result versions. Never hold a long-running transaction open across minutes of user scrolling without evaluating timeouts, resources, replication, and operational limits.

For live feed APIs, keyset usually gives a good experience if sort keys are immutable. Even so, inserts older than the cursor, deletes, or updates can change the set. Decide explicitly whether that is acceptable.

## 6. Redis: Sorted Set Ordering and Score Boundaries

In Redis, a ranking or feed can use a **sorted set (ZSET)**. Each member has a score, ordered by score; when scores match, Redis orders lexicographically by member per sorted-set rules. This differs fundamentally from document `ORDER BY` queries.

Example feed data:

```text
ZADD feed:tenant-7 100 event-100
ZADD feed:tenant-7 101 event-101
ZADD feed:tenant-7 102 event-102
ZADD feed:tenant-7 103 event-103
```

Read the 3 newest items in descending score order using `ZRANGE ... BYSCORE REV` where supported:

```text
ZRANGE feed:tenant-7 +inf -inf BYSCORE REV LIMIT 0 3 WITHSCORES
```

If Page 1 returned scores 103, 102, 101 and scores **are guaranteed unique**, the next page can use an exclusive upper bound of 101:

```text
ZRANGE feed:tenant-7 (101 -inf BYSCORE REV LIMIT 0 3 WITHSCORES
```

The `(101` syntax means **score strictly less than 101**, excluding 101 itself. If event 104 is added at the top, Page 2 still resumes below 101. This works as score-based keyset when **scores are unique and unedited**.

### 6.1. Pitfall When Multiple Members Share a Score

Suppose events use Unix timestamp in seconds as score:

```text
ZADD feed:tenant-7 1700000100 event-A
ZADD feed:tenant-7 1700000100 event-B
ZADD feed:tenant-7 1700000100 event-C
ZADD feed:tenant-7 1700000099 event-D
```

If Page 1 includes only A and B at score 1700000100, using `(1700000100` for Page 2 **skips C**. Redis defines an order among tied-score members, yet **a score-only cursor loses track of position within that tied group**.

Pick an explicit approach:

- **Create unique, immutable scores:** e.g., a feed-specific monotonic sequence, then use exclusive score bounds. Because Redis stores ZSET scores as double-precision floats, integers remain exact only up to `2^53`; do not exceed this limit while expecting exact precision.
- **Store both score and member in cursor:** build an access path honoring composite key comparisons, or use a structure/mechanism to continue within tied groups. Do not just attach member to the token while firing the same `BYSCORE` command expecting Redis to apply your tie-breaker.
- **Freeze a result list:** snapshot IDs for a session, suited when stable ordering is required despite mutating scores or frequent ties.

When generating sequences via `INCR`, make **sequence allocation and member insertion** safe against contention and retries. Two independent commands create a window where a sequence is allocated before its member lands; delayed writes can insert a lower-sequence member behind a cursor the client already passed. Use scripts/transactions where keys reside in a compatible Redis Cluster hash slot, along with idempotency for duplicate writes.

### 6.2. Rank Positions Also Shift

Redis can read ZSET positions via rank-based `ZRANGE`/`ZREVRANGE`. Like offset pagination, adding members or modifying scores ahead of the read position shifts subsequent ranks. **Sorted sets maintain order at command execution time**, without freezing a multi-read snapshot.

If the ZSET holds only IDs while details live in separate Hash/JSON keys, reading ranks/scores and fetching details takes multiple operations. In between, an ID might be deleted or a Hash updated, causing missing items or version mismatches. Define behavior on cache misses, TTL expirations, and rank updates.

In Java applications, Spring Data Redis `ZSetOperations` or equivalent driver APIs work, provided you confirm the API supports **exclusive score bounds** and desired tie-breaking. Never substitute an inclusive upper bound hoping no duplicates occur.

## 7. Cassandra: Partition Clustering Order and Paging State

Cassandra (wide-column) optimizes reads by **partition key**; rows within a partition follow **clustering columns**. This ordering is part of table design, not arbitrary sorting on any attribute.

Example device event history by day:

```sql
CREATE TABLE events_by_device (
    device_id text,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Here:

- `(device_id, day_bucket)` is the **composite partition key**.
- `occurred_at` and `event_id` are **clustering columns**.
- Within each partition, both clustering columns order descending. `event_id` distinguishes rows sharing a timestamp within the partition (assuming unique event IDs).

Fitting query:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device
WHERE device_id = 'device-17'
  AND day_bucket = '2026-11-29';
```

When predicates pinpoint one partition, data reads in clustering order. Yet “sort all events cluster-wide chronologically” **has no automatic solution** from per-partition ordering. A global feed requires a separate read model, merging across sources with total-order rules, or another store with a fitting access path.

### 7.1. Driver Pagination Is Not Offset

The Cassandra Java Driver paginates results using **page size** and a continuation state called **paging state**. It lets the driver fetch subsequent chunks of an ongoing query without offering random jumps to page 500 via offsets like traditional SQL tables.

Java Driver 4.x asynchronous API example:

```java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT occurred_at, event_id, event_type " +
        "FROM events_by_device " +
        "WHERE device_id = ? AND day_bucket = ?")
    .addPositionalValues(
        deviceId, java.time.LocalDate.of(2026, 11, 29))
    .setPageSize(20)
    .build();

AsyncResultSet first = session.executeAsync(statement)
    .toCompletableFuture()
    .join();

for (Row row : first.currentPage()) {
    // Map row -> EventSummary; iterate current page only.
}

if (first.hasMorePages()) {
    AsyncResultSet second = first.fetchNextPage()
        .toCompletableFuture()
        .join();
    // Process second.currentPage().
}
```

The code uses an externally created `CqlSession` `session`; `java.time.LocalDate` maps to CQL `date` in supporting drivers. If your driver/environment uses a different date type, bind the matching codec. In web apps do not call `join()` on event loops; the example simply illustrates driver page APIs.

**Paging state is driver/backend-generated state**, not a stable row index, and should never be altered by clients. If passed over HTTP, bind it to query parameters and user identity, enforce expiration, and validate format and driver compatibility. Across changes to CQL, parameters, page size, driver/versions, or data, never assume paging state remains safe or yields identical results.

### 7.2. Order Within a Partition Still Sees Data Mutations

Inserting newer events at the head of a partition while a client paginates, or updating/deleting a row, can cause pages to reflect differing states. **Paging state does not create a consistent snapshot across fetches.** Replica read consistency and Cassandra writes carry separate guarantees; pick consistency levels for business needs without mistaking them for list snapshots.

IoT event scenarios must account for **late-arriving events**: an event occurring 10 minutes ago arrives after the user already scrolled past that mark. Clustered by `occurred_at`, the event lands “behind” that point and can appear or be missed depending on cursor timing. If business logic wants **ingestion** order instead of occurrence time, cluster by sequence/ingestedAt with explicit comparison rules.

Large consistent exports may need data snapshots, frozen result tables, watermarks on append-only data, or other sync strategies. Never rely on paging state to prove “every record existing at start time was read cleanly”.

### 7.3. Partitioning, Pagination, and Performance

Monitor large partitions, daily/hourly buckets, tombstones, TTLs, fetch counts, and consistency levels. Even with small `LIMIT` or page sizes, hot partitions and dense tombstones elevate latency. Daily partitioning bounds partition size while forcing multi-day queries to **merge results manually**; global ordering does not emerge merely by concatenating pages across partitions.

## 8. Neo4j: Explicit ORDER BY Before LIMIT and Pagination

In graphs, the database can traverse nodes or relationships via various execution plans. **Without `ORDER BY`, Cypher result order is not a stable contract**, even if early test runs happen to return identical order.

Suppose the system paginates a tenant's users by creation time, using `userId` as an immutable unique ID within the tenant:

```cypher
CREATE INDEX user_tenant_created IF NOT EXISTS
FOR (u:User)
ON (u.tenantId, u.createdAt, u.userId);

MATCH (u:User)
WHERE u.tenantId = $tenantId
  AND u.createdAt IS NOT NULL
  AND u.userId IS NOT NULL
RETURN u.userId AS id,
       u.createdAt AS createdAt,
       u.displayName AS displayName
ORDER BY createdAt DESC, id DESC
LIMIT $pageSize;
```

A composite index is **a candidate to measure with `PROFILE`**, not a guarantee the planner skips sorting. Defining unique constraints/properties on business IDs and consistent timestamp types are data design responsibilities.

### 8.1. Constructing Matching Seek Predicates

Suppose the cursor holds timestamp and ID of the last returned record:

```cypher
MATCH (u:User)
WHERE u.tenantId = $tenantId
  AND (
    u.createdAt < $cursorAt
    OR (
      u.createdAt = $cursorAt
      AND u.userId < $cursorId
    )
  )
RETURN u.userId AS id,
       u.createdAt AS createdAt,
       u.displayName AS displayName
ORDER BY createdAt DESC, id DESC
LIMIT $pageSize;
```

`$cursorAt` must bind the exact temporal type stored in `createdAt`; `$cursorId` must be a String matching `userId` comparison rules. This works when sort keys are stable and IDs are unique within results. For Page 1, omit the cursor condition.

Neo4j Java Driver example:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.Driver;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;

record UserItem(String id, OffsetDateTime createdAt, String name) {}

final class Neo4jUserPages {
  static List<UserItem> readNext(
      Driver driver, String tenantId,
      OffsetDateTime cursorAt, String cursorId, int pageSize) {
    try (Session session = driver.session()) {
      return session.executeRead(tx -> tx.run(
          "MATCH (u:User) " +
          "WHERE u.tenantId = $tenantId " +
          "  AND (u.createdAt < $cursorAt " +
          "       OR (u.createdAt = $cursorAt AND u.userId < $cursorId)) " +
          "RETURN u.userId AS id, u.createdAt AS createdAt, " +
          "       u.displayName AS name " +
          "ORDER BY createdAt DESC, id DESC LIMIT $limit",
          Map.of(
              "tenantId", tenantId,
              "cursorAt", cursorAt,
              "cursorId", cursorId,
              "limit", pageSize + 1)
      ).list(row -> new UserItem(
          row.get("id").asString(),
          row.get("createdAt").asOffsetDateTime(),
          row.get("name").asString())));
    }
  }
}
```

This example covers **subsequent pages** and assumes a configured `driver`, `OffsetDateTime` `cursorAt`, String `cursorId`, and valid returned fields. Actual property names and projections depend on your model. The service trims the `(pageSize + 1)`th item and generates the next cursor from the last returned item. Use `PROFILE` to check scanned nodes, row counts, and sort steps to ensure the query avoids scanning the whole graph.

### 8.2. Paginating High-Branching Relationships

A query such as:

```cypher
MATCH (u:User {userId: $userId})-[:FOLLOWS]->(friend:User)
RETURN friend.userId AS id, friend.displayName AS name
ORDER BY id
LIMIT 20;
```

is ordered by ID, yet can still traverse millions of edges if a user follows millions of people. If multiple `FOLLOWS` edges can target the same `friend`, returning `friend.userId` **does not distinguish every result row** unless contracts forbid parallel edges or the query actively deduplicates. When paginating **relationships**, you may need the edge's unique ID as a tie-breaker instead of the target node's ID.

For multi-hop paths, paths to the same node can multiply vastly. `ORDER BY` and `LIMIT` bound returned order and count; they do not make the preceding traversal cheap. Design patterns, bound depth, anchor starting nodes with indexes/constraints, and inspect cardinality with `PROFILE`.

As in other stores, if a node edits `createdAt`, gets deleted, or changes filter properties between Page 1 and Page 2, keyset can skip or duplicate. A single-query transaction does not extend into a snapshot across multiple HTTP requests.

## 9. Designing Cursor Tokens for Java APIs

In HTTP APIs, clients rarely need to know whether the backend uses MongoDB, Redis, Cassandra, or Neo4j. They only need items, next-page status, and a continuation token. Yet **token semantics depend on the adapter**.

Example response:

```json
{
  "items": [
    {
      "id": "evt-42",
      "createdAt": "2026-11-29T09:00:00Z",
      "eventType": "ORDER_CREATED"
    }
  ],
  "hasNext": true,
  "nextCursor": "opaque-signed-cursor"
}
```

Instead of `page=42`, endpoints can expose:

```text
GET /v1/events?size=20
GET /v1/events?size=20&cursor=<opaque-token>
```

`nextCursor` should be an opaque token clients merely hold and send back, **never decoding to alter filters, tenant, or sort**. It can be a server-encrypted/signed token holding sort keys, or a reference ID pointing to server-side pagination state.

### 9.1. Logical Contents of a Token

Conceptual payload for a MongoDB adapter (before encryption/signing):

```json
{
  "version": 1,
  "kind": "mongodb-keyset",
  "tenantId": "tenant-7",
  "filterFingerprint": "hash-of-normalized-filters",
  "sort": "createdAt:desc,id:desc",
  "lastCreatedAt": "2026-11-29T09:00:00Z",
  "lastId": "evt-42",
  "pageSize": 20,
  "expiresAt": "2026-11-29T09:15:00Z"
}
```

Purpose of each field:

| Field | Why It Is Needed |
|---|---|
| `version`/`kind` | Distinguishes token formats and adapters across algorithm updates |
| `tenantId` or authorization context | Prevents cross-user token reuse to shift query scope |
| `filterFingerprint` | Detects filter/search changes since Page 1 |
| `sort` | Blocks applying an old cursor to a different sort order |
| `lastCreatedAt` and `lastId` | Carries full tie-breaking keys to build continuation predicates |
| `pageSize` | Validates limit changes and query budget |
| `expiresAt` | Prevents indefinite token reuse, especially with server-side snapshots/paging states |

**Base64 is only encoding**, providing neither integrity nor confidentiality. Use HMAC signatures or appropriate token verification to prevent tampering. If a token contains data that must not be exposed, **encrypt** it or use server-side reference IDs; HMAC **does not hide** the payload.

For Cassandra, tokens may wrap driver paging state. Paging state is opaque, must bind to CQL/parameters and adapter versions/policies, pass integrity checks, and never move arbitrarily across queries. For Redis, tokens carry exact score/member semantics or snapshot references. For Neo4j, tokens carry temporal/ID pairs or result-table versions.

### 9.2. Java Contract and Adapter Design

```java
import java.time.Instant;
import java.util.List;

record EventItem(
    String id,
    Instant createdAt,
    String eventType
) {}

record CursorPage<T>(
    List<T> items,
    boolean hasNext,
    String nextCursor
) {}

interface EventFeed {
    CursorPage<EventItem> readAfter(
        String tenantId,
        int pageSize,
        String opaqueCursor
    );
}
```

The controller determines tenant from authentication, checks page size, and passes the token to the adapter. The adapter is responsible for:

1. Verifying signature, expiration, token kind, and structural version.
2. Checking token alignment with current tenant, filters, sort, and permissions.
3. Restoring exact comparison key types without arbitrary timestamp/ID conversions.
4. Executing the datastore query, bounding results, and deriving the cursor from the last **actually returned** item.
5. Classifying expired/malformed/mismatched tokens into clear client errors rather than silently falling back to Page 1.

Across multiple services or rolling deployments, maintain backward-compatible token reading for a grace window or enforce explicit expiration policies. Verify signatures using keys managed via a secret manager, with rotation policies for cursor signing keys.

**Never trust** `tenantId`, `pageSize`, or filters inside a token solely because decoding succeeded. The server must enforce authorization on the current request. A signed token proves only system issuance and integrity, not that user permissions remain unchanged.

### 9.3. Tokens and Total Record Counts

Returning `totalElements` or `totalPages` can force expensive count queries. Moreover, in live lists, totals **can change immediately after computation**. Prefer returning only `items`, `hasNext`, and `nextCursor` for large feeds. If UI needs exact report totals, use a frozen result set or dedicated compute job with explicit point-in-time semantics.

## 10. Consistency, Correctness, and Snapshot Scope

**“Stable ordering”** is easily mistaken for **“every page is a snapshot from one point in time”**. These two guarantees are independent:

| Property | What Is Guaranteed | What Is Not Guaranteed |
|---|---|---|
| Unique-key sort | Within a fixed dataset, every record has a deterministic position | Dataset remaining static across requests |
| Keyset | Continues along a comparison key regardless of offset | Absence of inserts/updates/deletes crossing the cursor |
| Consistency level / read concern reads | Guarantee specific to **a single read operation** | Later requests automatically sharing the same snapshot |
| DB-scoped transaction/snapshot | Consistent view within DB isolation contracts | Snapshots automatically spanning services or distinct stores |
| Materialized result set | Pins selected IDs and order for a session | Underlying attributes staying unchanged if re-read live |

### 10.1. Materialized IDs Do Not Automatically Freeze Contents

If Page 1 builds an ID list `[A, B, C, D, E]` in Redis, subsequent pages return those exact IDs in fixed order. Yet if fetching details for D happens after an update, D's `price`/`status` can differ from list creation time.

Distinguish:

- **Snapshot membership/order:** freezes the ID set and order.
- **Snapshot values:** freezes attribute values at a specific point in time.

For exact financial period-close reports, materializing IDs alone is insufficient; store finalized records, data versions, or use supported snapshot mechanisms. For article feeds, fixed IDs with live content can be an acceptable contract.

### 10.2. Read-Your-Writes and Replicas

When a user creates a record and immediately loads Page 1, must it appear right away? That depends on business rules and read/write settings:

- **MongoDB:** write concern, read concern, read preference, and sessions/transactions affect replica visibility.
- **Redis:** primary/replica replication lag can vary results; ZSET ordering alone does not govern freshness.
- **Cassandra:** replication factor, consistency level, and concurrent writes govern visible versions; paging state is not a snapshot.
- **Neo4j:** cluster routing, transactions, and bookmarks coordinate causal consistency per driver contracts, yet do not freeze lists across HTTP requests.

A deterministically ordered read can still return **stale data** if querying a lagging source. Document freshness targets and test in real topologies rather than only a local single-instance DB.

## 11. Merging Results Across Multiple Stores or Partitions

An application may pull events from multiple Cassandra partitions, multiple Redis ZSETs, or combine MongoDB and Neo4j. Each source may have internal order, yet **simply concatenating Source A's page with Source B's page does not yield global order**.

Suppose two sources return:

```text
Source A: A(105), B(102), C(97)
Source B: D(104), E(101), F(98)

Global order must be:
A(105), D(104), B(102), E(101), F(98), C(97)
```

One approach is a **k-way merge** using a global total-order key:

```text
(eventTime DESC, sourceId ASC, eventId ASC)
```

Each source must supply enough items in compatible order for the merger. A composite cursor may need to track **per-source read positions, prefetched-but-unreturned items, and watermarks/snapshot versions**. Keeping only the last ID of the merged list can drop items when one source lags or orders differently.

This matters especially in Cassandra: clustering order holds **within a partition**. Displaying events across 20 devices on one timeline requires explicit query/merge design, bounded partition fan-out, and cost accounting. Never treat per-partition `ORDER BY occurred_at DESC` as global ordering.

Even when sources share UTC timestamps, add a globally unique tie-breaker like `(sourceId, eventId)`. System clocks can drift, and business vs. ingest timestamps can differ. Pick ordering around product goals before choosing storage.

## 12. Measuring Performance and Inspecting Queries

A logically sound pagination design can still be very slow. When switching from offset to keyset or adding sort keys, inspect:

| Metric | Question |
|---|---|
| p50/p95/p99 latency | Do first and deep pages stay inside latency budgets? |
| Records/keys/edges read | How much data must the DB traverse to return 20 items? |
| In-memory sorts | Does an index or clustering order support the required sort? |
| Payload size | Does projection return only needed fields? |
| Round trips | Are multiple extra requests made to hydrate details from IDs? |
| Data skew | Do big tenants, hot partitions, or high-degree nodes spike p99? |
| State cost | Where do tokens/snapshots/server cursors live and for how long? |
| Mutation correctness | Do inserts/deletes/updates cause duplicates, skips, or inconsistency? |

Per store:

- **MongoDB:** inspect plans via `explain("executionStats")`, filter/sort index coverage, keys/docs examined, and large `skip` effects.
- **Redis:** measure `ZRANGE` by score/rank, returned bytes, detail-Hash fetch latency, hot keys, and ZSET sizes.
- **Cassandra:** monitor partition counts, tracing/metrics, paging states, tombstones, TTLs, compaction, and consistency levels.
- **Neo4j:** use `PROFILE`/`EXPLAIN` per Cypher version, checking node scans, index seeks, row cardinality, sorts, and relationship traversals.

Fair tests keep filters, sort order, and page size fixed while comparing early vs. deep pages across dataset sizes. Never claim “cursors are always faster than offsets” if a cursor query lacks an access path or computes expensive joins across sources.

## 13. Correctness Test Matrix Under Mutating Data

An integration test suite should seed controlled states, read Page 1, mutate data, and then request Page 2:

| Case | Expected Assertion |
|---|---|
| Two records sharing `createdAt` at page boundary | No skips from tied timestamps; cursor carries tie-breaker |
| Insert new record ahead of cursor | Keyset avoids duplicating last item; live lists show new items only on refresh |
| Delete record ahead of cursor | Keyset is unaffected by shifted offset positions |
| Insert new record after cursor | Clarify whether it appears on subsequent pages |
| Edit sort key of already-returned record | Verify duplicate possibility; do not claim keyset auto-dedups |
| Edit sort key of unseen record past cursor | Verify skip possibility |
| Edit filtered attribute | Confirm result set mutates per live/snapshot contract |
| Differing string collations or timestamp types | Query ordering and cursor predicates align |
| 21 items returned for page size 20 | `hasNext = true`, cursor derived from 20th item |
| Exactly 20 final items | No false `hasNext` when no items remain |
| Tenant A cursor sent with Tenant B request | Rejected; zero cross-tenant data leak |
| Expired/tampered/mismatched-filter cursor | Rejected with classified error; query not silently altered |
| Cassandra query changed while reusing old paging state | Incompatible state reuse rejected |
| Redis 3 members with identical score, page size 2 | Third member not lost due to exclusive score bound |
| Neo4j parallel relationships to same target | Uniqueness or dedup enforced per result contract |
| Slow secondary source during merge | No lost items from single-source cursor tracking |

### 13.1. Simple Keyset Verification Example

Suppose a dataset sorts by `(createdAt DESC, id DESC)` with unique IDs:

```text
Page 1 (size=3):
  A(100), B(99), C(98)

Insert X(101) before requesting Page 2:
  D(97), E(96), F(95) form Page 2 after cursor C(98)

Update E from 96 to 102 before requesting Page 2:
  D(97), F(95) remain after cursor
  E(102) crossed ahead of cursor and no longer appears on Page 2
```

Test these two cases separately: for a cursor, **stability under head insertions** does not mean **zero skips/duplicates when sort keys mutate**. If business rules demand the latter, add result pinning or immutable keys.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sorting only by timestamp, omitting unique ID | Same-timestamp records have undefined order | Add tie-breaker and matching seek predicate |
| Assuming `ORDER BY` creates a snapshot | Two requests still see differing datasets | Specify live vs. snapshot and implement fitting mechanism |
| Deep offsets on continuously written lists | Duplicates/skips on inserts/deletes, growing offset cost | Consider indexed keyset/cursors |
| Cursors carrying only timestamp | Skips same-timestamp records | Include all sort key fields |
| Editing sort keys of paginated records without policy | Records cross cursor boundaries | Prefer immutable keys or snapshots/ranking versions |
| Building cursor from `(pageSize+1)`th item | Skips an unreturned record | Build cursor from last returned item |
| Using Redis second-precision scores with ties and exclusive bounds | Drops remaining tied-score members | Unique scores or proper composite score/member paging |
| Treating Cassandra paging state as snapshot or page number | Breaks consistency expectations, cannot jump pages | Scope state strictly to query, define consistency |
| Neo4j `LIMIT` without `ORDER BY` | Undefined page ordering | Pick total order, verify with `PROFILE` |
| Confusing per-partition sort with global sort | Misordered concatenation across partitions | Merge with shared comparator and per-source cursors |
| Base64 cursors without signature/tenant checks | Allows token tampering or cross-scope access | HMAC/AEAD or opaque server-side tokens with auth checks |
| Seeing `hasNext = true` and assuming immutable set | Next records can vanish before next read | Document API point-in-time semantics |

## 15. Hands-On Exercises

### Exercise 1 — MongoDB and Java

An `orders` collection stores `tenantId`, `createdAt` (BSON Date), `_id` (String), `status`, and `totalAmount`. The API must return a tenant's 25 newest orders.

1. Propose an index serving the filter and `createdAt DESC, _id DESC` sort.
2. Write the Page 1 query with `limit = 26` and projection containing only displayed and cursor fields.
3. Write the next-page condition when the last returned record is `(createdAt = T, _id = "o-123")`.
4. Explain why the cursor must come from the 25th record rather than the 26th.
5. Describe the outcome if an order changes `createdAt` from before the cursor to after it.

### Exercise 2 — Redis and Cassandra

A Redis ZSET stores events scored by Unix epoch seconds, with thousands of events possible per second.

1. Explain why `ZRANGE ... BYSCORE REV` using an exclusive upper bound on the last score can lose data.
2. Propose a unique-score strategy or composite-key ordered structure; describe cost and behavior on insert retries.
3. If scores are updated after a user turns a page, does the cursor still guarantee zero duplicates?

Cassandra has table `events_by_device` partitioned by `(device_id, day_bucket)` and clustered by `(occurred_at DESC, event_id DESC)`. Describe how the Java Driver reads two pages, why paging state is not an offset, and why it is not a snapshot across new writes.

### Exercise 3 — Neo4j and Multi-Source APIs

An API lists users by `createdAt` descending. Write Cypher with an ID tie-breaker, seek predicates, and `LIMIT`. Use `PROFILE` to check whether the query scans excessive nodes.

Next, suppose data arrives from two independently sorted sources:

```text
A: 108, 104, 100
B: 107, 105, 99
```

Determine the merged order, propose a tie-breaker for identical timestamps, and list what state the cursor must retain if the two sources respond at different speeds.

### Self-Check Questions

1. Why might `createdAt DESC` fail to form a total order?
2. Why does adding `id DESC` resolve ties without stopping data mutations between pages?
3. What is the critical difference between offset and keyset when new items are inserted at the head of a list?
4. In a seek condition with both fields DESC, why is the `createdAt = lastCreatedAt AND id < lastId` branch needed?
5. When is a high-water mark useful, and what does it not guarantee?
6. Why do two MongoDB queries with identical read concerns not automatically share the same snapshot?
7. When Redis scores collide, why can a score-only cursor drop members?
8. Can Cassandra paging state jump arbitrarily to page 500?
9. Does `LIMIT 20` in a graph query automatically cap edge traversals at 20?
10. Why must cursors bind tenant, filters, and sort order alongside integrity verification?

**Remember:** Correct pagination requires a **total order**, a **suitable access path**, and a **clear contract under mutating data**. MongoDB uses compound sorts with keyset; Redis must manage scores and tied members; Cassandra uses clustering order and query-scoped paging state; Neo4j requires explicit `ORDER BY` and bounded traversal. In Java, tokens must retain full keys, be integrity-protected, and enforce access control. **Cursors do not replace snapshots**: when multi-page point-in-time exactness is mandatory, freeze the result set or use consistency mechanisms suited to each store and business case.
