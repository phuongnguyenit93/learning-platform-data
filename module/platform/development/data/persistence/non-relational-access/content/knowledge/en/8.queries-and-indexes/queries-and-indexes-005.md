# Offset vs. Cursor Pagination Based on Store Capabilities

## 1. Why Pagination Is Both a Query and a Data Modeling Decision

A Java API returning a list might start with a simple idea: fetch all results and slice them into chunks of 20 records. When the dataset grows to millions of objects, this approach wastes memory, causes unnecessary network transfer, increases latency, and bypasses database indexing mechanisms. Even after pushing `LIMIT` down to the store, choosing how to advance to the next page has a major impact.

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, we examine NoSQL access from Java to **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph). These stores differ in ordering, partitioning, indexing, and pagination APIs. Therefore, the right question is:

> In what order and consistency, at what scale, does the application need to iterate data, and which paging mechanism does the current store support efficiently?

This lesson in the **Queries and Indexes** chapter focuses on two families of techniques:

- **Offset pagination**: select a page by the number of records to skip.
- **Cursor pagination**: select the next page from an identified position; this can use sort keys (*keyset*) or a pagination state supplied by the driver/store.

The terms **cursor** and **keyset** are related but not synonymous. Keyset uses the key values of the last record as a boundary; an **opaque paging state** returned by the Cassandra driver is a different kind of cursor. Implementation must match the store's model and the application's guarantees.

After this lesson, you will be able to design Java pagination contracts, write store-appropriate queries, handle records inserted/deleted/updated between pages, secure cursor tokens, and test both correctness and performance.

## 2. Lock Down the Business Contract Before Choosing a Pagination Style

Suppose a customer wants to view order history. An incomplete contract is “return paginated orders”. A more exact contract can be written as:

> For an authenticated `customerId`, return up to 20 newest orders ordered by `createdAt` descending; break ties with unique `orderId`. Each item contains order code, timestamp, and status. The API provides a way to move to the next page. Orders belonging to other customers must never be exposed.

Before designing, clarify further:

| Question | Example Decision |
| --- | --- |
| What does the user want to do? | Scroll further in history; or jump straight to page 25 |
| Is a total page count needed? | No for infinite scroll; possibly yes for fixed reports |
| Are sort keys immutable/stable? | `createdAt` never changes after creation; `orderId` is unique |
| Which filters apply? | `customerId`, status, date range; must remain identical across pages |
| Can data mutate while browsing? | New orders may arrive; define clear policy for mutations |
| Data scope | One customer, one tenant, one partition, or multiple partitions |
| Freshness / consistency | Live updated list or consistent point-in-time snapshot |
| Maximum page size | E.g., 100 items; illustrative bound, must measure real load |
| Authorization | Cursors must never allow reading another tenant's/user's data |

**A correct paginated result must satisfy filtering, ordering, access control, and limits**, not just return the expected number of elements.

## 3. Offset Pagination: Ease of Use and Cost

Concept:

```text
pageSize = 20
pageNumber = 1  -> offset = 0
pageNumber = 2  -> offset = 20
pageNumber = 3  -> offset = 40

offset = (pageNumber - 1) * pageSize
```

On stores supporting corresponding syntax, you can write `OFFSET 40 LIMIT 20`, `SKIP 40 LIMIT 20`, or `skip(40).limit(20)`.

### 3.1. When Is Offset Appropriate?

Offset is often convenient when:

- Users need to jump to specific page numbers.
- Results are relatively small, nearly static, or already materialized for browsing.
- Page count is capped; maximum acceptable depth has been measured.
- The store genuinely supports offset with an efficient query plan.

Offset queries are easy to describe: page 4 of 20 items starts at position 60 in the sorted list. However, **an offset is not a physical record address**. To locate item 60,000, the store typically must walk past or identify a huge number of preceding items, even when an index supports sorting.

### 3.2. Deep-Page Latency Can Grow

Consider a chronological list:

```text
ORDER BY createdAt DESC, orderId DESC
LIMIT 20 OFFSET 100000
```

In many execution plans, the store must traverse a large portion of matching data before emitting the 20 needed items. Indexes avoid unnecessary sorting/full scans, yet **do not make huge offsets free**. Real cost depends on the query planner, filters, record count, storage engine, cache, and system load.

Do not assume `OFFSET` has fixed complexity across every product. What must be measured is **entries/keys traversed, latency, and resource usage as depth grows**.

### 3.3. Mutating Data Shifts Positions

Suppose data is sorted descending by time:

```text
Page 1 (offset 0, limit 3): A, B, C
Expected Page 2:            D, E, F
```

Right after Page 1 is returned, a new record `X` is inserted ahead of `A`:

```text
New list: X, A, B, C, D, E, F
Page 2 (offset 3, limit 3): C, D, E
```

`C` is duplicated and `F` is pushed to the following page. If a preceding record is deleted, an unread record can be skipped.

Offset does not create a consistent snapshot across HTTP requests. If pages must reflect a true snapshot, design a snapshot/read-session mechanism and evaluate its resource trade-offs; do not infer snapshot behavior from `OFFSET`.

## 4. Keyset Pagination: Resuming from the Last Item's Key

Keyset uses a position in a **deterministic ordering**, rather than counting items to skip. With ordering:

```text
ORDER BY createdAt DESC, orderId DESC
```

Page 1 fetches 3 items:

| createdAt | orderId |
| --- | --- |
| 10:03 | O-103 |
| 10:02 | O-102 |
| 10:01 | O-101 |

The next-page cursor carries boundary `(10:01, O-101)`. With **both keys descending**, the condition for subsequent items is:

```text
createdAt < lastCreatedAt
OR (
    createdAt = lastCreatedAt
    AND orderId < lastOrderId
)
```

Combine this condition with **the same filters and same ordering**, plus `LIMIT` to fetch the next page. That model is called **keyset/seek pagination**.

### 4.1. Why Is a Unique Tie-Breaker Key Needed?

With only `ORDER BY createdAt DESC`, two orders sharing a timestamp have no deterministic ordering relative to each other. One query run may return A before B, another B before A; a cursor carrying only `createdAt` can skip items sharing that timestamp.

Adding unique `orderId` as a tie-breaker:

```text
ORDER BY createdAt DESC, orderId DESC
```

establishes a total order, provided values compare consistently. **The cursor must carry every sort key component.** When mixing sort directions across fields (e.g., time descending, ID ascending), adjust comparison operators accordingly.

Choose a timestamp field whose precision matches store persistence, e.g., BSON Date typically has millisecond resolution while Java `Instant` can have nanoseconds. Tokens must preserve the exact stored/read value to avoid mismatches from differing rounding.

### 4.2. What Keyset Solves, and What It Does Not

Keyset is usually efficient when an index or storage order supports the boundary predicate. Inserting new items **ahead of the boundary** barely disturbs continuing downward: the next page query still resumes after the last seen key.

However:

- **Deleted** records vanish from results; keyset does not restore deleted items.
- Records whose **sort key is modified** can cross the boundary, causing duplicates or skips.
- New records inserted **after the boundary** can appear on subsequent pages if they satisfy predicates.
- Keyset does not inherently provide a snapshot of the whole result set.
- Jumping **arbitrarily to page 57** is harder than offset without a chain of cursors or extra navigation structures.

Therefore, prefer **immutable** sort keys such as creation time paired with a unique ID whenever business rules permit. If sorting by continuously mutating fields like `updatedAt` or dynamic scores is mandatory, state the consistency guarantees clearly to users or design snapshots/materialized results.

### 4.3. Keyset and Opaque Paging State Are Different Things

A keyset application cursor can be represented as:

```json
{
  "v": 1,
  "lastCreatedAt": "2026-11-29T09:15:00.000Z",
  "lastOrderId": "O-101"
}
```

This is the logical structure **before signing and encoding the token**; do not expose it raw if it leaks sensitive details or invites tampering.

A different cursor is a **binary paging state returned by a driver**, holding an internal read position for a query. The application can pass that state back within driver constraints. You cannot treat one product's paging state like `lastOrderId` and reuse it on another product.

## 5. Designing a Pagination Contract for a Java API

A cursor-based endpoint can accept:

```text
GET /customers/{customerId}/orders?limit=20
GET /customers/{customerId}/orders?limit=20&cursor=<opaque-token>
```

Response:

```json
{
  "items": [
    {"orderId": "O-103", "createdAt": "2026-11-29T09:17:00Z"},
    {"orderId": "O-102", "createdAt": "2026-11-29T09:16:00Z"}
  ],
  "nextCursor": "opaque-signed-token",
  "hasNext": true
}
```

A Java contract can look like:

```java
import java.time.Instant;
import java.util.List;

record OrderSummary(String orderId, Instant createdAt, String status) {}

record PageRequest(int size, String nextCursor) {
    PageRequest {
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("size must be 1..100");
        }
    }
}

record Page<T>(List<T> items, String nextCursor, boolean hasNext) {
    Page {
        items = List.copyOf(items);
        if (hasNext != (nextCursor != null)) {
            throw new IllegalArgumentException("inconsistent next cursor");
        }
    }
}

interface CustomerOrderHistory {
    Page<OrderSummary> listLatest(
        String authenticatedCustomerId,
        PageRequest request
    );
}
```

The contract above illustrates an API pairing `hasNext` and `nextCursor`. Some systems cannot determine `hasNext` accurately without running another query; in those cases pick another response model instead of guessing.

`authenticatedCustomerId` must come from a trusted authorization context or be verified against the logged-in user. **Never trust tenant/customerId from a cursor as the source of authorization.**

### 5.1. Application Cursor Contents and Protection

A practical keyset token should bind:

| Component | Purpose |
| --- | --- |
| Token version | Allows upgrading format/algorithms |
| Boundary keys | `lastCreatedAt`, `lastOrderId` |
| Access scope | Authenticated tenant/customer, preventing cross-user token reuse |
| Filter and sort order | Prevents reusing a `status=paid` cursor for `status=cancelled` |
| Page size or resize rules | Defines how tokens behave with new limits |
| Issued/expiration timestamps | Retires old tokens when schema/indexes or policies change |
| Snapshot session ID (if any) | Only used when the system actually maintains a corresponding snapshot |

Use an opaque format **signed with HMAC or an equivalent integrity check**, keeping keys server-side. Base64 is merely representation encoding; it does not prevent user tampering. If a token contains sensitive data whose disclosure is a risk, encrypt it or replace it with an ID referencing server-side state.

Upon receiving a token, verify signature, version, expiration, filters, access scope, and size limits **before** applying the boundary in a query. Invalid cursors should produce clear input errors (typically 400), while expired tokens can return an error code matching the published API contract. Never pass raw client-supplied query strings or CQL/Cypher into drivers.

### 5.2. Strategy to Detect a Next Page

On stores and queries where fetching `limit + 1` results is cost-appropriate:

1. Query up to `limit + 1` items.
2. If more than `limit` items arrive, set `hasNext=true`.
3. Return only the first `limit` items; build the new token from the **last returned item**, not the extra probe item.
4. If returned count is less than or equal to `limit`, do not emit a next-page token.

Specifically for **Cassandra driver paging**, page row counts returned by the driver and the existence of paging state follow their own rules; do not blindly apply `limit + 1` to infer `hasNext` the same way as MongoDB. Rely on the driver's `hasMorePages` and paging state mechanism.

## 6. MongoDB: `skip/limit` vs. Seek Conditions

MongoDB provides `skip()` and `limit()` for offsets, and supports range predicates on indexed keys for keyset pagination.

Assume each order document has `customerId`, `createdAt` (BSON Date), and `orderId` (unique string within appropriate scope). Common query pattern:

```javascript
db.orders.createIndex({
  customerId: 1,
  createdAt: -1,
  orderId: -1
});
```

### 6.1. Offset for Early vs. Deep Pages

```javascript
db.orders.find(
  { customerId: "C-100" },
  { _id: 0, orderId: 1, createdAt: 1, status: 1 }
).sort({ createdAt: -1, orderId: -1 })
 .skip(10000)
 .limit(20);
```

To serve this, MongoDB may walk past many index entries/matching results before returning the final 20 documents. For large offsets, measure with `explain("executionStats")` on representative data. Do not infer low cost from a small `limit`.

### 6.2. Keyset with Discriminating Sort Keys

First page:

```javascript
db.orders.find(
  { customerId: "C-100" },
  { _id: 0, orderId: 1, createdAt: 1, status: 1 }
).sort({ createdAt: -1, orderId: -1 })
 .limit(21); // pageSize 20 + 1 to detect if a next page exists
```

Suppose the last item **returned to the user** has:

```text
lastCreatedAt = 2026-11-29T09:15:00.000Z
lastOrderId   = O-0101
```

The next-page query keeps the same filters and adds the paired comparison:

```javascript
const lastTime = ISODate("2026-11-29T09:15:00.000Z");
const lastId = "O-0101";

db.orders.find({
  customerId: "C-100",
  $or: [
    { createdAt: { $lt: lastTime } },
    { createdAt: lastTime, orderId: { $lt: lastId } }
  ]
}).sort({ createdAt: -1, orderId: -1 })
  .limit(21);
```

**Note:** this example relies on descending order for both fields. Check the actual execution plan to confirm whether `$or` uses the index effectively, especially across varying volumes and selectivities. Sort keys must have uniform types; missing/null/mixed types in `createdAt` can break expected ordering.

When sorting by `_id` of type `ObjectId`, tokens and code must preserve that exact type when building filters—do not assume string representations compare identically to `ObjectId`. Also, `ObjectId` should not be treated as an exact clock or strict proof of global creation order in every scenario.

### 6.3. Enforcing Scope and Freshness

Page-two queries **must** repeat every page-one filter, especially tenant/customer and access permissions. A cursor is not proof of ownership.

Each request may observe data at a different point in time. Keyset prevents duplicates from new records ahead of the cursor, but **does not provide an absolute snapshot**. If a report must reflect one exact point in time, evaluate snapshots/read sessions or frozen export results based on requirements, retention, and cost.

## 7. Redis: Positional Pagination in Data Structures

Redis is a key-value store with no universal `SELECT ... OFFSET` across all keys like a relational database. Pagination depends on the chosen data structure and business rules.

| Structure | How It Can Be Traversed | Limitations |
| --- | --- | --- |
| List | `LRANGE key start stop` | Positional; deep offsets can be costly, list mutations shift indices |
| Sorted set | `ZRANGE` by index or `BYSCORE`/`BYLEX` | Ordered, but must handle tied scores, cursors, and inserts/deletes |
| Stream | `XRANGE` / `XREVRANGE` by stream ID | Suits ID-ordered history; must handle retention and page boundaries |
| Keyspace | `SCAN` with cursor | Iterates keyspace chunks; **no stable snapshot or fixed page guarantees** |

### 7.1. Do Not Use SCAN as a Page 1, 2, 3 API

`SCAN` uses an internal cursor to iterate the keyspace, typically for admin tasks or incremental sweeps. It can return 0 items in a step, can emit duplicates, and carries specific guarantees/limits when keys mutate during iteration.

`COUNT` is a work hint, **not a promise of exactly N records**. Therefore, do not build a “20 newest products per page” screen using `SCAN` expecting chronological order and no duplicates. When business rules require order, pick a **data structure/index** that actually stores or maintains that order.

### 7.2. Sorted Set: By Rank or By Sort Key?

Suppose a `ZSET` stores recent events by timestamp. Positional access:

```redis
ZRANGE feed:customer-100 0 19 REV
ZRANGE feed:customer-100 20 39 REV
```

Inserting a new member with a larger score shifts the ranks of existing members just like offset pagination. On deep pages, performance depends on the command and how Redis traverses the structure; measure rather than assuming offsets are free.

You can use `BYSCORE` for events before a cutoff:

```redis
ZRANGE feed:customer-100 +inf -inf BYSCORE REV LIMIT 0 20
```

However, if multiple members share the **same score**, a score-only cursor using `score < lastScore` will **skip unread members sharing that score**. Choose a deterministic tie-breaker: unique scores per data model, composite members with tie-breaking and full same-score group reads, or another storage model.

Another option is encoding members as lexicographic keys combining a fixed-width timestamp and unique ID, giving **all members the same score**, and using `BYLEX` ranges. For example, member `1732871700000:event-42`; `ZRANGE` with `BYLEX REV` can resume using an exclusive upper bound on the last member. This requires strict encoding conventions, byte-level comparison alignment, and measuring index update cost.

### 7.3. Redis Streams: Pagination by ID

When history is stored in a stream, fetch newest first:

```redis
XREVRANGE shipment:events:100 + - COUNT 20
```

Stream IDs provide continuation points for ID-based reads; subsequent reads must use exclusive boundaries or handle excluding the last ID per your Redis version's syntax. Streams can be trimmed via `XTRIM` or have entries deleted, so old cursors do not guarantee records still exist. Define retention windows, empty-window handling, and API behavior when history has been trimmed.

**Do not confuse stream IDs with business event occurrence time.** Late-arriving events get newer stream IDs despite older `occurredAt` timestamps. If business order requires actual occurrence time, build an appropriate index or rule.

### 7.4. Caches Do Not Replace Authoritative Pagination Sources

A list served from a Redis cache can expire or be evicted between page loads. When issuing cursors from cached data, define what happens if the key vanishes: requery the source of truth, restart from the beginning, or return an expired-cursor error. Never jump to an arbitrary position and claim zero skips/duplicates.

## 8. Cassandra: Pagination via Query-Bound Paging State

Cassandra has no general SQL-equivalent `OFFSET N` mechanism. The standard way to read many rows is **pagination supported by the CQL protocol and Java driver**. The driver receives a page of data along with a state enabling query continuation.

Crucially: paging state only continues an already-valid query. It does not make a partition-less read efficient and does not create global order across partitions.

### 8.1. Table Design Driven by Read Pattern

Suppose a screen displays a device's event history **for one day**, newest first:

```sql
CREATE TABLE device_events_by_day (
    device_id text,
    day_bucket date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

`(device_id, day_bucket)` is the partition key; `occurred_at` and `event_id` are clustering columns. `event_id` must be unique within scope as a tie-breaker. Query:

```sql
SELECT occurred_at, event_id, event_type
FROM device_events_by_day
WHERE device_id = ?
  AND day_bucket = ?;
```

Descending clustering order is built into the table. To browse across multiple days, the application must design bucket traversal and merge ordering. You cannot simply hand one partition's paging state to another day's query for a “global next page”.

### 8.2. Pagination Flow via Java Driver

```mermaid
sequenceDiagram
    participant API as Java API
    participant Driver as Cassandra driver
    participant Cluster as Cassandra cluster
    API->>Driver: Prepared query + page size
    Driver->>Cluster: Execute
    Cluster-->>Driver: Rows + paging state if any
    Driver-->>API: Current page
    API->>Driver: Same query + next paging state
    Driver->>Cluster: Continue
    Cluster-->>Driver: Next page
    Driver-->>API: Next rows
```

In the Java driver, APIs like `AsyncResultSet.currentPage()`, `hasMorePages()`, `fetchNextPage()`, and `ExecutionInfo.getPagingState()` are used depending on driver version and query structure. Check exact signatures against your driver version.

An adapter workflow:

```text
1. Authenticate caller and enforce pageSize bounds.
2. Bind the exact same query, deviceId, dayBucket, and filter predicates.
3. If a cursor is present, verify integrity, scope, and query fingerprint.
4. Attach the verified paging state to the statement.
5. Fetch one page, map records, and handle errors.
6. If the driver reports more pages, sign/wrap the new paging state.
7. Return items and nextCursor or null.
```

**Paging state is not a page number.** You cannot jump straight to page 50 from the integer 50 without a lookup structure or intermediate continuation states. Never simulate offsets by discarding 49 pages on the application server.

Driver page size does not guarantee the API always gets exactly N items under all conditions; application logic must obey response contracts, memory bounds, and driver paging mechanics.

### 8.3. Limitations of Paging State

- Never reuse a token with a changed query, partition key, or filters.
- Tokens reflect driver/protocol pagination internals; their format is unsuitable for manual parsing or tampering by the application.
- Never expose raw paging state as a trusted token without access-scope binding, expiration, query fingerprinting, and integrity checks.
- Schema/configuration/version upgrades can invalidate old tokens. APIs should clearly signal when restarts are required.
- Paging does not automatically create a snapshot. New writes, TTLs, or deletes between reads can still affect results.

Cassandra shines when queries align with partition keys and clustering order. If business requirements demand “page 200 of all ERROR events system-wide”, evaluate another read model or search/analytics engine rather than hiding full-scan costs behind paging.

## 9. Neo4j: SKIP/LIMIT, Keyset, and Graph Traversal Limits

For lists of nodes with ordered properties, Neo4j supports `SKIP` and `LIMIT`:

```cypher
MATCH (p:Post)
WHERE p.tenantId = $tenantId
RETURN p.postId AS postId, p.createdAt AS createdAt, p.title AS title
ORDER BY createdAt DESC, postId DESC
SKIP $offset
LIMIT $limit
```

`ORDER BY` must express deterministic order. Deep `SKIP` values can inflate intermediate result sets; inspect plans on large datasets.

### 9.1. Keyset for Node Lists

```cypher
MATCH (p:Post)
WHERE p.tenantId = $tenantId
  AND (
    p.createdAt < $lastCreatedAt
    OR (
      p.createdAt = $lastCreatedAt
      AND p.postId < $lastPostId
    )
  )
RETURN p.postId AS postId, p.createdAt AS createdAt, p.title AS title
ORDER BY createdAt DESC, postId DESC
LIMIT $limit
```

Assume `postId` is a unique, immutable business key and `createdAt` has a consistent temporal type. When frequently queried, evaluate a composite range index:

```cypher
CREATE RANGE INDEX post_tenant_time_id IF NOT EXISTS
FOR (p:Post) ON (p.tenantId, p.createdAt, p.postId);
```

Do not assume an index is always used simply because it exists. Use `EXPLAIN` and `PROFILE` to inspect plans, db hits, intermediate rows, sorting, and actual cost.

### 9.2. Path Pagination Is Different from Node Pagination

Example:

```cypher
MATCH path =
  (start:Account {id: $accountId})-[:SHARED_DEVICE*1..3]-(other:Account)
RETURN path
LIMIT $limit
```

Without `ORDER BY`, result order carries no stability guarantee. More importantly, one target node can be reached via multiple paths, so path counts can explode with depth and branching factor.

To paginate paths, determine:

- Is the **unit of result** the target node or the path?
- Are multiple distinct paths to the same node allowed?
- Does ordering depend on hop count, cost, time, or edge ID sets?
- Are depth, traversed edges, time, and total results bounded?
- If the graph changes between requests, is a snapshot/materialized result needed?

Keyset on `other.id` alone fails when multiple paths lead to the same node. When results demand deterministic ordering alongside expensive traversal, one option is precomputing a bounded result set and issuing a token referencing it for a limited duration. This increases state storage cost and requires expiration policies.

## 10. Choosing a Mechanism by Store and Query Pattern

| Access Pattern | Offset / Positional | Suitable Cursor | Caveats |
| --- | --- | --- | --- |
| MongoDB chronological documents | `skip().limit()` | Keyset on sort keys | Compound index, tie-breaker, deep-page cost |
| Redis List/Sorted Set | `LRANGE` / `ZRANGE` by rank | Sorted Set by score/lex; Stream by ID | Score ties, rank shifts, TTL |
| Redis keyspace scan | No ordered numbered pages | `SCAN` is a scan cursor only | No snapshot, duplicates, varying step sizes |
| Cassandra single-partition read | No general offset | Driver paging state | Query, partition key, version, and token compatibility |
| Neo4j node list | `SKIP` / `LIMIT` | Keyset on properties | Deterministic sort, indexes, query plan |
| Neo4j path traversal | `SKIP` can be costly and unstable | Custom continuation or materialized result | Path uniqueness, depth, branching factor |

Every choice must be proven against **real query paths**, not command names. A store supporting `LIMIT` does not mean it provides low-latency arbitrary pagination.

## 11. Java: Keeping Pagination Details Inside Adapters

Rather than letting controllers construct BSON/CQL/Cypher, the application layer can express “fetch next customer order history”:

```java
import java.time.Instant;

record OrderSeek(Instant createdAt, String orderId) {}

interface OrderCursorCodec {
    // Verify signature, expiration, scope, and filters.
    OrderSeek decodeAndVerify(
        String opaqueToken,
        String authenticatedCustomerId,
        String filterFingerprint
    );

    String signAndEncode(
        OrderSeek lastReturned,
        String authenticatedCustomerId,
        String filterFingerprint
    );
}
```

`OrderCursorCodec` is just the contract; the implementation must use HMAC or a reliable integrity mechanism, server-managed secrets, and policies for invalid/expired tokens. Never treat `Base64` encoding as security verification.

### 11.1. Keyset Core Example Using MongoDB Java Driver

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Sorts.*;

final class MongoOrderPageReader {
    private final MongoCollection<Document> orders;

    MongoOrderPageReader(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    List<Document> fetchWithOneExtra(
        String customerId, OrderSeek seek, int pageSize
    ) {
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("page size");
        }

        Bson filter = eq("customerId", customerId);

        if (seek != null) {
            Date time = Date.from(seek.createdAt());
            filter = and(filter,
                or(
                    lt("createdAt", time),
                    and(
                        eq("createdAt", time),
                        lt("orderId", seek.orderId())
                    )
                )
            );
        }

        return orders.find(filter)
            .sort(orderBy(
                descending("createdAt"),
                descending("orderId")
            ))
            .limit(pageSize + 1)
            .into(new ArrayList<>());
    }
}
```

This code illustrates the **query**, not a complete repository. The outer layer must authenticate the customer; decode and verify the cursor; enforce filter bindings; map Documents; trim the `(pageSize + 1)`th probe element; derive the next cursor from the **last item actually returned to the user**; and handle timeouts/metrics.

Ensure the timestamp type Java passes to BSON matches stored resolution. If using `ObjectId` `_id` as tie-breaker, keep the `ObjectId` type in comparisons instead of treating string hex representations as universally equivalent sort keys.

### 11.2. Do Not Force Every Store into `findAll(offset, limit)`

A generic `findAll(offset, limit)` abstraction sounds convenient yet can force:

- Cassandra to read and discard batches of prior pages.
- Redis to abuse `SCAN` as an ordered list despite having no order.
- Neo4j to expand huge paths only to discard results.
- MongoDB to skip past huge numbers of index entries for deep pages.

Ports should reflect **business capabilities**. A system needing page jumping on small data can use offset; infinite scrolling on large sets can use cursors; a Cassandra query should use driver paging. Unify response shapes where helpful without hiding differing guarantees and costs.

## 12. Mutating Data Between Pages: Which Guarantees Actually Exist?

Page requests occur at different points in time, sometimes hitting different replicas.

### 12.1. Inserts or Deletes

With offset, inserts ahead of the boundary shift positions and cause duplicate results. Keyset on immutable keys largely avoids this when new records land **ahead** of the boundary.

If the anchor record gets deleted, a keyset cursor carrying the full key values can still resume from the old boundary. If a token stored only an ID and had to query the anchor record for its timestamp, it breaks once the ID disappears.

### 12.2. Modifying Sort Keys

A record returned on page 1 with `score=100` later drops to `60`. If subsequent pages sort by `score`, it can appear again. An unseen record on later pages whose score rises past the boundary can be skipped. Keyset alone cannot prevent this because the item moved across positions.

Options depending on business rules:

- Use immutable sort keys such as `createdAt` and ID.
- Accept live lists, notify users of new updates, and offer refresh.
- Persist a TTL-bounded snapshot or materialized result set when strict repeatability is needed.
- Use export/reconciliation workflows with explicit snapshots or checkpoints when full, duplicate-free, skip-free traversal is mandatory.

### 12.3. Replication Lag and Consistency Levels

Reading from replicas/caches can observe older data than the prior read:

- MongoDB: review `readPreference`, `readConcern`, and sessions.
- Cassandra: consistency level and partition-scoped queries; paging state does not provide snapshots.
- Redis: caches/replicas can lag behind the authoritative source.
- Neo4j: routing, transactions, and bookmarks must align with read-after-write needs.

Never claim “cursors guarantee zero duplicates and zero skips” without stating the prerequisites: static dataset or fitting snapshot, immutable sort keys, unique tie-breakers, unchanged filters, and no errors/data moves affecting results.

## 13. Total Record Counts, Page Jumping, and Backward Navigation

An infinite-scroll UI typically needs only `items`, `hasNext`, and `nextCursor`. `totalElements` and `totalPages` are not mandatory.

- **MongoDB:** filtered `countDocuments()` is a separate query that can carry notable cost.
- **Redis:** `ZCARD` counts members of one sorted set, not arbitrary multi-key filters.
- **Cassandra:** counting across many partitions can be very expensive; never run cluster-wide `COUNT(*)` per page.
- **Neo4j:** `count(*)` depends on the query/graph and may process many intermediate rows.

If UI requires “page 5/40”, consider approximate counts, periodically updated counts, or materialized result sets; explicitly clarify when counts are not point-in-time exact.

Keyset can still support backward navigation. For descending order, getting items **before the page's first key** usually reverses comparison operators and sort direction, then reverses the returned list for display. Define separate `nextCursor`/`previousCursor` contracts and test under mutating data; never reuse the same comparison sign for both directions without testing.

## 14. Contract Testing Pagination

A test verifying only “returns 20 items” is insufficient. Verify correctness, access control, mutating data, and performance:

| Scenario | What to Assert |
| --- | --- |
| Static data across multiple pages | No duplicates, no skips, exact order |
| Multiple records sharing timestamps | Tie-breaker preserves all results |
| Final page | Emits no next cursor once data ends |
| Changed filter | Old cursor rejected for a different filter |
| Changed tenant/user | Cursor grants no cross-scope read access |
| Tampered/expired token | Clear error and no out-of-scope query executed |
| Insert/delete ahead of boundary | Behavior matches live-list policy |
| Edited sort key | Confirm documented limitation or snapshot behavior |
| Timeout during page fetch | Errors are not masked as empty pages |
| Offsets 0, 1,000, 100,000 | Measure latency and records/entries traversed |
| Cassandra token | State bound strictly to matching partition and query |
| Redis TTL/SCAN | No assumptions of order, snapshot, or fixed result count |
| Neo4j paths | Bounded depth, edge counts, and traversal duration |

### 14.1. Small Dataset Example Proving Tie-Breakers

```text
Data (createdAt DESC, orderId DESC):
(10:03, O-005)
(10:02, O-004)
(10:02, O-003)
(10:01, O-002)
(10:00, O-001)

limit = 2:
Page 1: O-005, O-004
Page 2: O-003, O-002
Page 3: O-001
```

If page 2's token stored only `lastCreatedAt=10:02` and queried `createdAt < 10:02`, `O-003` would be skipped. The cursor must store `(10:02, O-004)` and apply the matching paired comparison.

### 14.2. Measuring Under Representative Load

Measure end-to-end `p50/p95/p99`, error/timeout/retry rates, records or entries read, I/O, CPU/RAM, round trips, returned payload size, and impact under concurrent writes. Test both first and deep pages, skewed datasets, hot keys, tied timestamps, and stale tokens.

In MongoDB inspect `explain`; in Neo4j use `PROFILE`; in Cassandra track partitions, paging, and consistency; in Redis verify exact `SCAN`, Sorted Set, or Stream semantics. Record driver versions, schemas/indexes, dataset sizes, and configurations so results are reproducible.

## 15. Hands-On Exercise and Selection Criteria

A logistics application needs:

1. **MongoDB:** display a customer's 20 newest orders, filtered by status.
2. **Redis:** display the 30 recent events in a TTL-expiring feed where multiple events can share a millisecond.
3. **Cassandra:** list scan events by `deviceId` and day, with millions of events/day.
4. **Neo4j:** list active warehouses by name and explore up to 50 routes connecting two warehouses within at most 4 hops.

Specify for each screen: result unit, filter keys, sort keys, tie-breaker, access-control scope, offset vs. suitable cursor, how next-page existence is detected, mutating-data behavior, and error responses.

**Verification hints:** write page-1/next-page MongoDB queries, choose Redis Sorted Set or Stream over SCAN, design Cassandra partitions/paging state, and separate Neo4j node pagination from graph-path pagination. Write tests for static data, tied timestamps, unauthorized tokens, expired tokens, timeouts, and deep pages.

A minimal implementation checklist:

1. Sort order is deterministic with a unique tie-breaker.
2. Filters, permissions, and tenant scope are re-verified on every call.
3. Page size, offset depth, traversal depth, and deadlines are bounded.
4. Cursors are signed/verified, versioned, expired, and query-bound.
5. Pagination matches store capabilities without emulating offsets via full scans.
6. Insert/delete/update semantics and consistency levels are explicitly documented.
7. Behavior on invalid/expired cursors or store timeouts is defined.
8. Integration tests and benchmarks run on representative data, including deep pages.

**Core principle:** offset is convenient when datasets are small or page numbers are required with controlled cost; keyset fits indexed traversal along stable ordering; Cassandra paging state is a query-bound continuation mechanism. Choose pagination based on business requirements and store access paths, not syntactic familiarity.
