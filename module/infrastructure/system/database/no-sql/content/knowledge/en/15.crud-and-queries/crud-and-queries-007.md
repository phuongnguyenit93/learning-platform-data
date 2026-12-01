# Pagination with Offset, Token, or Continuation Key

## 1. Why is pagination part of NoSQL query design?

An application may store millions of orders, posts, events, or documents. Users rarely need the entire dataset in a single response. Instead, the application returns a small subset:

- the 20 newest orders for a customer;
- the 50 most recent device events;
- the 10 most relevant search products;
- 100 documents for a worker to process in a batch;
- the next 30 posts as the user scrolls.

**Pagination** is the practice of splitting a large result set into bounded chunks to retrieve sequentially. It ties directly to **NoSQL CRUD and queries** because how you write filters, choose indexes, pick partition keys, and define sort order determines whether moving to the next page is fast and accurate.

There are three common approaches:

1. **Offset pagination:** skip a given number of leading records and take one page.
2. **Continuation token / paging token:** have the database or application return a token representing the resumption position; the client sends this token on the next query.
3. **Keyset / seek pagination:** use the sort-key values of the last displayed row to fetch rows coming after it.

The three approaches are **not mutually exclusive**. For instance, an API may return an opaque token that internally encodes keyset continuation keys. Another database returns an engine-specific execution state token that cannot be reduced to a simple ID.

### 1.1. Running example

Suppose a system stores events per tenant, each event having:

```json
{
  "eventId": "E105",
  "tenantId": "T1",
  "occurredAt": "2026-11-14T08:05:00Z",
  "type": "LOGIN",
  "severity": "INFO",
  "message": "Login succeeded"
}
```

The screen displays newest events first:

| Position | eventId | occurredAt (UTC) |
|---:|---|---|
| 1 | E105 | 08:05 |
| 2 | E104 | 08:04 |
| 3 | E103 | 08:03 |
| 4 | E102 | 08:02 |
| 5 | E101 | 08:01 |
| 6 | E100 | 08:00 |

With `pageSize = 2`:

```text
Page 1: E105, E104
Page 2: E103, E102
Page 3: E101, E100
```

This is merely a static snapshot at the start. In a real system, new events can be written at any moment. That is precisely what causes pagination approaches to behave differently.

## 2. Before choosing a pagination style: define the result contract

A paginated API must explicitly answer:

- **Scope:** which tenant, user, or partition's data?
- **Filter:** which status, event type, or time range?
- **Order:** sorted by which fields, ascending or descending?
- **Page size:** maximum records returned per call?
- **Continuation:** does the client supply page number, offset, token, or key?
- **Changing data:** must it observe a fixed snapshot or accept a live list?
- **Termination:** how is end-of-data detected?
- **Total count:** is an exact total result count required?
- **Security:** can a client alter a token to read another tenant's data?

A critical decision is that **ordering must be deterministic**.

### 2.1. ORDER BY time alone is usually insufficient

Suppose two events share `occurredAt = 08:04:00Z`:

```text
E104A 08:04:00
E104B 08:04:00
```

If sorted solely by `occurredAt DESC`, the relative order between E104A and E104B may be unstable. Across pages, an event can appear on two pages or be skipped, depending on engine and data.

A deterministic order should include a **unique tie-breaker key**:

```text
ORDER BY occurredAt DESC, eventId DESC
```

If `eventId` is genuinely unique within the queried set, every `(occurredAt, eventId)` pair has a deterministic position. The ID does not need to encode time; it only needs stable comparison to distinguish rows with equal timestamps.

### 2.2. Filters and ordering are part of the "list"

Two distinct queries:

```text
tenant=T1, severity=ERROR, sort=occurredAt DESC
tenant=T1, severity=INFO,  sort=occurredAt DESC
```

do not share the same continuation position. A token issued for the `ERROR` filter must not automatically resume the `INFO` filter.

Likewise, flipping `DESC` to `ASC` or changing a search query invalidates the old position.

### 2.3. Page limits protect the system

If clients can request `pageSize=1000000`, simply adding pagination fails to prevent oversized responses. Set limits such as:

```text
defaultPageSize = 20
maximumPageSize = 100
```

These numbers are illustrative. The server must enforce limits at the API layer and respect database-specific limits such as max page response bytes, timeouts, or RUs.

## 3. Offset pagination: skipping the first N records

### 3.1. Concept

Offset pagination uses two parameters:

- `offset`: number of records before the page to read;
- `limit`: maximum records to fetch.

With 1-based page numbering:

\[
offset = (pageNumber - 1) \times pageSize
\]

Suppose `pageSize = 2`:

| Page | offset | limit | Result when data is static |
|---:|---:|---:|---|
| 1 | 0 | 2 | E105, E104 |
| 2 | 2 | 2 | E103, E102 |
| 3 | 4 | 2 | E101, E100 |

SQL illustration:

```sql
SELECT event_id, occurred_at, message
FROM events
WHERE tenant_id = 'T1'
ORDER BY occurred_at DESC, event_id DESC
LIMIT 2 OFFSET 2;
```

This query fetches the second page according to the defined order.

### 3.2. MongoDB example with skip and limit

MongoDB supports `skip()`, `limit()`, and `sort()`:

```javascript
const pageNumber = 3;
const pageSize = 20;
const offset = (pageNumber - 1) * pageSize;

const events = db.events.find({
  tenantId: "T1",
  severity: "ERROR"
})
.sort({ occurredAt: -1, _id: -1 })
.skip(offset)
.limit(pageSize)
.toArray();
```

Here `_id` serves as the unique tie-breaker key. For reliable chronological sorting, documents must store `occurredAt` with a consistent type such as BSON Date.

### 3.3. Why are large offsets usually expensive?

Suppose a user requests page 10,000 with 20 records per page:

\[
offset = (10000 - 1) \times 20 = 199980
\]

The DBMS may have to walk and discard a very long prefix before returning the needed 20 records. Even with a sort-supporting index, **advancing past nearly 200,000 entries** still incurs work.

A mental model:

\[
work \propto offset + limit
\]

This is not an exact complexity law for every engine, yet it illustrates why **deep pagination** with offset tends to degrade. Actual cost also depends on indexes, selectivity, execution plan, partitioning, memory, and how the database implements `skip`.

### 3.4. Advantages of offset

- Intuitive for users: page 1, 2, 3.
- Easy to build numbered-page UIs when result sets are small or fairly stable.
- Can jump directly to page 10 if supported by the database.
- Simple to test on static datasets.
- Useful for admin screens with bounded result sets and matching indexes.

Do not dismiss offset as "wrong" in every scenario. It is reasonable when skip cost is controlled and the UI genuinely needs random page-number navigation.

### 3.5. Many NoSQL engines lack a general OFFSET

Cassandra Query Language (CQL) does not provide a general SQL-equivalent `OFFSET` for normal queries. DynamoDB `Query` likewise has no offset parameter to skip N matched items. These engines rely on **paging state / continuation keys**.

If an application loops through pages from the database and discards items until reaching a target position, it still pays to read and transfer all preceding pages—often worse than native offset.

## 4. How changing data causes offset duplicates or gaps

Offset counts **current positional index**, without remembering any specific record.

### 4.1. Inserting a new record at the top of the list

Initially:

```text
[E105, E104, E103, E102, E101, E100]
```

Client reads page 1 with `offset=0, limit=2`:

```text
Page 1 -> [E105, E104]
```

Immediately afterward a new E106 arrives, making the list:

```text
[E106, E105, E104, E103, E102, E101, E100]
```

Client requests page 2 with `offset=2, limit=2`:

```text
Page 2 -> [E104, E103]
```

**E104 is duplicated** because it shifted from position 2 to position 3. The client did not miscalculate offset; the underlying result set shifted.

### 4.2. Deleting a preceding record

Initially client reads:

```text
Page 1 -> [E105, E104]
```

Then E105 is deleted:

```text
[E104, E103, E102, E101, E100]
```

Page 2 with `offset=2`:

```text
Page 2 -> [E102, E101]
```

**E103 is skipped** because deleting at the head shifted subsequent positions upward.

### 4.3. Consistency takeaway

Offset pagination **does not freeze the result set at start time**. If a stable snapshot is required, use a snapshot/PIT mechanism or another database-appropriate consistency strategy.

Switching to keyset avoids positional-shift bugs, **yet does not automatically guarantee a perfect snapshot** if sort keys can mutate or records are deleted.

## 5. Keyset/seek pagination: using the last row's key

### 5.1. Concept

Instead of saying "skip 20 rows," the client says:

> "I have seen up to E104, timestamp 08:04. Fetch rows coming after key `(08:04, E104)` in the exact sort order."

When sorting descending by `occurredAt` and `eventId`, subsequent rows must satisfy:

\[
occurredAt < lastOccurredAt
\]

or on timestamp ties:

\[
occurredAt = lastOccurredAt \land eventId < lastEventId
\]

Combined:

\[
(occurredAt < t)\ \lor\
(occurredAt=t \land eventId < id)
\]

This is a **lexicographic comparison** matching the descending sort order.

### 5.2. Second-page example

Page 1:

```text
E105 08:05
E104 08:04
```

Continuation key:

```json
{
  "lastOccurredAt": "2026-11-14T08:04:00Z",
  "lastEventId": "E104"
}
```

The next query picks records whose keys follow E104:

```text
E103 08:03
E102 08:02
```

If E106 is inserted at the head of the list, it **does not shift E104 inside the comparison expression**. The query still resumes right after `(08:04, E104)`.

### 5.3. Why must there be a unique tie-breaker?

If you only use:

```text
WHERE occurredAt < lastOccurredAt
```

and multiple events share the page-end timestamp, remaining events at that timestamp are skipped.

Example:

```text
E105 08:05
E104 08:04
E103 08:04
E102 08:03
```

Page 1 returns E105 and E104. If page 2 filters only `occurredAt < 08:04`, E103 vanishes. With `eventId` in the predicate, page 2 starts cleanly at E103.

A continuation key must reflect **every field defining the deterministic sort order**.

## 6. Keyset with MongoDB: query and index

Suppose the `events` collection has:

- `tenantId`;
- `severity`;
- `occurredAt` as BSON Date;
- unique `_id`.

The UI query needs the 20 newest ERROR events for tenant T1.

### 6.1. Matching index

```javascript
db.events.createIndex({
  tenantId: 1,
  severity: 1,
  occurredAt: -1,
  _id: -1
});
```

Equality fields (`tenantId`, `severity`) lead before the two sort fields. This is a **candidate index design** for this query pattern; verify actual effectiveness using `explain()` and real data distributions.

### 6.2. First-page query

```javascript
const pageSize = 20;

const firstPage = db.events.find({
  tenantId: "T1",
  severity: "ERROR"
})
.sort({ occurredAt: -1, _id: -1 })
.limit(pageSize + 1)
.toArray();
```

Fetching `pageSize + 1` is a common technique to detect whether more data likely follows without running a `COUNT` query. If 21 records return, show 20 and use the 21st solely to set `hasMore = true`.

**Take the token from the 20th record (the last displayed row), not the 21st record.** Using the peek-ahead record's key would skip that record on the next fetch.

### 6.3. Next-page query

Suppose the previous page ended at:

```javascript
const lastOccurredAt = ISODate("2026-11-14T08:04:00Z");
const lastId = ObjectId("691829000000000000000004");
```

If the collection uses `ObjectId` for `_id`, comparison values must also be decoded into `ObjectId` properly; never compare arbitrarily as strings.

```javascript
const nextPage = db.events.find({
  tenantId: "T1",
  severity: "ERROR",
  $or: [
    { occurredAt: { $lt: lastOccurredAt } },
    {
      occurredAt: lastOccurredAt,
      _id: { $lt: lastId }
    }
  ]
})
.sort({ occurredAt: -1, _id: -1 })
.limit(pageSize + 1)
.toArray();
```

These predicates match `occurredAt DESC, _id DESC`. For ascending sorts, flip comparisons; if one field is ASC and another is DESC, reconstruct the predicate per mixed direction.

### 6.4. Do not rely on default database order

`find()` without `sort()` is not a stable ordering contract for pagination. Storage/natural order can shift and carries no business semantics.

Even when `_id` appears time-ordered, do not assume every `ObjectId` reflects global commit order across multiple hosts. To sort by business time, store and index that timestamp alongside a tie-breaker key.

### 6.5. Nulls and missing fields

If some documents lack `occurredAt`, Date comparisons may not cover them as expected. Before using keyset:

- Ensure sort fields are present or define null/missing sort rules;
- Standardize data types;
- Define string collation;
- Ensure a unique secondary key within the query scope.

A continuation key is valid only when **sort and comparison semantics stay invariant across pages**.

## 7. How do offset and keyset differ in cost?

Assume 10 million matching records and `pageSize = 20`.

| Criterion | Offset | Keyset |
|---|---|---|
| First page | Simple | Simple |
| Deep pages | May skip huge numbers of records | Can seek from anchor key via index |
| Jump straight to page N | Convenient if API supports | Unnatural without precomputed anchor keys |
| Inserts at head of list | Can duplicate records | Does not shift seen anchor position |
| Deletes at head of list | Can skip records | Independent of record count before anchor |
| Sort key mutated on a record | Can cause duplicates/skips | Can still cause duplicates/skips |
| Requires deterministic order | Yes | Especially critical |
| NoSQL support | Non-uniform | Depends on comparison/index and key support |
| UI presentation | Pages 1, 2, 3 | "Load more" / infinite scroll |
| Total page count | Often requires count | Does not require count |

Keyset fits **timelines/feeds, event histories, and newest-first lists** particularly well when an index aligns with the sort key. That does not mean keyset is always fast: if a query spans thousands of partitions or lacks an index, cost can still be high.

## 8. Continuation tokens: resumption state issued by DBMS or app

### 8.1. A token is not necessarily an offset or an ID

A continuation token is typically an opaque string:

```json
{
  "items": [
    {"eventId": "E105"},
    {"eventId": "E104"}
  ],
  "nextToken": "eyJ2IjoxLCJjdXJzb3IiOiIuLi4ifQ..."
}
```

Clients **do not need to understand token internals**. They simply store the token and send it back:

```text
GET /events?tenantId=T1&pageSize=20
       |
       v
200 OK + nextToken="abc..."

GET /events?tenantId=T1&pageSize=20&pageToken=abc...
       |
       v
200 OK + nextToken="def..."
~~~

A token might contain:

- Last read key;
- Position within an index or partition;
- Query executor paging state;
- Internal offset or continuation metadata;
- Snapshot/PIT ID;
- Information on traversed partitions;
- A pointer to server-stored state elsewhere.

**Never assume every database token shares the same format or can be forged as Base64(ID).**

### 8.2. Database tokens vs API tokens

There can be two layers:

```text
Client
  |
  | application pageToken
  v
Backend API
  |
  | paging state / LastEvaluatedKey / search_after
  v
Database
~~~

The backend can wrap the database token with API version, filter info, and security metadata into a **public token** for clients.

Never expose raw internal database tokens if they reveal sensitive metadata or are unsafe for clients to alter. On some engines, paging state is treated as untrusted input requiring tamper protection.

### 8.3. What does an absent nextToken mean?

Normally when an API returns `nextToken = null` or omits it, clients treat that as the end. Yet engine details vary:

- A present token may only signal **continuation might be needed**, not a guarantee that the next page has records.
- A page can be **empty yet still include a token** when filtering runs after the read stage.
- Managed services enforce size/cost limits, so a page may return fewer than `pageSize` items.

Thus, in APIs forwarding a database token, never assume `items.length < pageSize` guarantees end of data.

## 9. DynamoDB: LastEvaluatedKey and ExclusiveStartKey

DynamoDB `Query` and `Scan` paginate using **`LastEvaluatedKey`** and **`ExclusiveStartKey`**.

### 9.1. User history table example

Suppose table `OrdersByCustomer`:

```text
Partition key : customerId
Sort key      : createdAtOrderId
Attributes    : status, totalCents, ...
~~~

`createdAtOrderId` is a sort key designed for stable ordering and uniqueness, e.g., a fixed-format UTC timestamp plus a disambiguating ID.

Access path:

```text
Query:
  customerId = "U42"
  ScanIndexForward = false
  Limit = 20
~~~

If the response includes `LastEvaluatedKey`, the client resumes the `Query` by passing that exact value as `ExclusiveStartKey`.

### 9.2. Illustrative JSON requests

First page:

```json
{
  "TableName": "OrdersByCustomer",
  "KeyConditionExpression": "customerId = :customer",
  "ExpressionAttributeValues": {
    ":customer": {"S": "U42"}
  },
  "ScanIndexForward": false,
  "Limit": 20
}
```

If the response contains:

```json
{
  "Items": [
    {"customerId": {"S": "U42"}, "createdAtOrderId": {"S": "2026-11-14T08:05:00Z#O105"}}
  ],
  "LastEvaluatedKey": {
    "customerId": {"S": "U42"},
    "createdAtOrderId": {"S": "2026-11-14T07:40:00Z#O085"}
  }
}
```

then the next call sends:

```json
{
  "TableName": "OrdersByCustomer",
  "KeyConditionExpression": "customerId = :customer",
  "ExpressionAttributeValues": {
    ":customer": {"S": "U42"}
  },
  "ScanIndexForward": false,
  "Limit": 20,
  "ExclusiveStartKey": {
    "customerId": {"S": "U42"},
    "createdAtOrderId": {"S": "2026-11-14T07:40:00Z#O085"}
  }
}
```

Items in the response are abbreviated for illustration. In real APIs, `LastEvaluatedKey` must be preserved verbatim from the prior query response with exact DynamoDB `AttributeValue` types, never reconstructed from a display field.

### 9.3. Response size limits

DynamoDB `Query` reads up to a service payload cap, typically **1 MB per Query call**, before requiring continuation. Consequently, returned items may be fewer than `Limit` due to byte limits.

Moreover, `Query`'s `Limit` caps items evaluated during that call, not necessarily items remaining after `FilterExpression`.

### 9.4. Empty page that is not the end

Suppose all 20 evaluated items are eliminated by `FilterExpression`:

```text
DynamoDB reads/evaluates 20 items
    |
    v
FilterExpression drops all of them
    |
    v
Items = []
LastEvaluatedKey = {...}
~~~

If the application stops whenever `Items.length == 0`, it can miss matching items further on.

Application rule: **keep following `LastEvaluatedKey` until no token remains**, or until a bounded work cap is reached; for external APIs, bound empty-page loops so one backend request cannot scan unbounded data.

### 9.5. Consistency and GSIs

DynamoDB `Query` on base tables vs indexes has different consistency options. In particular, a **Global Secondary Index (GSI)** updates asynchronously and does not support strongly consistent reads like base tables in corresponding contexts.

Even with strongly consistent single `Query` calls where supported, multiple paginated calls **do not form a single transactional snapshot** of the entire list.

### 9.6. Read cost is not just returned Item count

`FilterExpression` runs after the read phase in `Query`/`Scan`, so a page returning 5 items can still consume capacity reading many more items. Designing the right **partition key, sort key, and `KeyConditionExpression`** matters far more than adding a filter and hoping pagination optimizes itself.

## 10. Cassandra: driver paging state, no general OFFSET

In Cassandra, tables are normally designed query-first:

```sql
CREATE TABLE events_by_user_day (
    user_id uuid,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((user_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

A favorable query knows the partition key:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_user_day
WHERE user_id = ?
  AND event_day = ?;
```

### 10.1. Driver page size vs CQL LIMIT

**CQL `LIMIT`** caps the total rows returned by the query in its scope.

**Driver page size / fetch size** controls how many rows the driver fetches per network page.

These are distinct concepts. If a query has total limit 100 and page size 20, the driver fetches multiple pages up to at most 100 rows, depending on data and predicates.

### 10.2. Paging state

Cassandra drivers return a **paging state** after a partial result. The client resumes with that paging state on a compatible request.

Pseudocode:

```text
statement = queryByUserDay(userId, day)
statement.pageSize = 20

if pageToken exists:
    statement.pagingState = restoreOpaquePagingState(pageToken)

resultPage = execute(statement)

items = resultPage.currentPage
nextToken = encodePagingState(resultPage.nextPagingState)
~~~

This pseudocode is independent of any specific Java driver version. Real APIs differ across drivers and sync/async modes.

### 10.3. Do not hand-craft paging state

Paging state is internal driver/database technical state. Never:

- Guess which row ID it contains;
- Mutate its bytes;
- Reuse it for a different query;
- Reuse an old token after changing partition key/filter/sort;
- Assume it represents a fixed snapshot.

When exposing paging state via a public API, protect it using mechanisms supported by the driver/application. Paging state sent back by clients must never be treated as trusted data.

### 10.4. Crossing into another day

If the partition key is `(user_id, event_day)`, day D's paging state does not automatically roll over into day D−1's partition like an infinite timeline.

To display "the 100 newest events across multiple days," the backend can:

1. Query the most recent day.
2. Resume via paging state within that partition.
3. Once exhausted, step back to the previous day.
4. Return an API token encoding the active day and its corresponding paging state.

If querying multiple days in parallel to merge, the token must track per-partition state and merge order, not just a single page number.

### 10.5. Data mutating between pages

Cassandra paging state does not guarantee snapshot isolation across calls. Inserts/updates/deletes, TTLs, and compaction can change data between pages. If business logic needs a fixed consistent view, evaluate snapshot/export architectures rather than relying solely on paging state.

## 11. Azure Cosmos DB for NoSQL: query continuation tokens

Azure Cosmos DB for NoSQL supports query pagination via a **continuation token** provided by the SDK/query engine.

Conceptual query:

```sql
SELECT c.id, c.createdAt, c.status
FROM c
WHERE c.tenantId = @tenantId
ORDER BY c.createdAt DESC
```

The backend reads a page via the SDK, extracts the continuation token, and passes it back to continue **the exact same query with compatible options**.

### 11.1. Do not use "item count" as the termination check

Returned items per page can be affected by execution caps, resource limits, response size, partitions, and `MaxItemCount`. Receiving fewer items than expected does not prove end of results; rely on the token/SDK state.

### 11.2. Tokens are bound to query context

If the client changes `tenantId` or `ORDER BY`, an old token must not be reused for the new query. The backend must verify/bind the token against the issued query definition.

### 11.3. RU cost and cross-partition queries

A query targeting a specific partition key behaves differently from a cross-partition query. Continuation tokens let progress resume **but do not eliminate cross-partition scan/sort RU costs**.

For cross-partition queries with global sorting, the engine may embed complex continuation state beyond a single key. Never parse tokens assuming they equal `lastId`.

### 11.4. Tokens do not provide snapshots by default

Cosmos DB data can change between requests. Continuation tokens resume engine execution without locking a long-lived snapshot of the entire result set. When stricter consistency is needed, evaluate data models and service-specific guarantees.

## 12. Cloud Firestore: startAfter and document cursors

Firestore supports query pagination using cursors such as `startAfter()` or `startAt()`.

Suppose an `events` collection queried by tenant:

```javascript
const baseQuery = db.collection("events")
  .where("tenantId", "==", "T1")
  .orderBy("occurredAt", "desc")
  .limit(20);

const snapshot = await baseQuery.get();
const docs = snapshot.docs;
```

This uses the Firestore Node.js SDK with `db` configured. Required indexes depend on filter/order clauses, and the database may prompt for composite indexes.

### 12.1. Fetching the next page with DocumentSnapshot

```javascript
const lastDoc = docs[docs.length - 1];

const nextSnapshot = await db.collection("events")
  .where("tenantId", "==", "T1")
  .orderBy("occurredAt", "desc")
  .startAfter(lastDoc)
  .limit(20)
  .get();
```

`startAfter(lastDoc)` uses a document snapshot as the cursor, avoiding ambiguity compared to passing only a timestamp when multiple documents share the same timestamp. Keep filters and ordering identical.

### 12.2. Value-based cursors

Firestore also provides `startAfter(value1, value2, ...)` matching declared `orderBy` clauses.

Passing only `lastOccurredAt` when multiple documents tie on timestamp leaves the position ambiguous. Add document ID ordering or use a document snapshot per SDK capabilities.

### 12.3. Limitations to remember

- `orderBy("occurredAt")` has specific semantics regarding documents missing that field; documents without the sort field may be excluded unexpectedly.
- Queries may require matching composite indexes.
- Mutations between `get()` calls do not automatically form a session-wide snapshot.
- Duplicates/skips can occur if sort fields mutate while the client scrolls.
- If persisting snapshot cursors to resume hours later, account for deleted documents; public APIs often prefer value-based tokens and clear contracts when needed.

## 13. Elasticsearch/OpenSearch: from/size and search_after

Search engines present two distinct scenarios:

1. Shallow result pages using `from`/`size`.
2. Deep pagination / traversing many results via `search_after` or dedicated mechanisms.

### 13.1. from/size

Elasticsearch example:

```json
{
  "from": 20,
  "size": 10,
  "query": {
    "term": { "tenantId": "T1" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "eventId.keyword": "desc" }
  ]
}
```

Conceptually identical to offset: skip the top 20 hits, return 10.

Elasticsearch bounds `from + size` via `index.max_result_window`, **typically defaulting to 10,000**. Raising this limit indiscriminately can make queries resource-intensive, especially as multiple shards buffer large intermediate hit lists.

### 13.2. search_after

`search_after` uses the sort values from the **last hit of the previous page**.

First page:

```json
{
  "size": 2,
  "query": {
    "term": { "tenantId": "T1" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "eventId.keyword": "desc" }
  ]
}
```

Suppose the last hit returns:

```json
{
  "_source": { "eventId": "E104" },
  "sort": [
    "2026-11-14T08:04:00.000Z",
    "E104"
  ]
}
```

Next page:

```json
{
  "size": 2,
  "query": {
    "term": { "tenantId": "T1" }
  },
  "sort": [
    { "createdAt": "desc" },
    { "eventId.keyword": "desc" }
  ],
  "search_after": [
    "2026-11-14T08:04:00.000Z",
    "E104"
  ]
}
```

**Values in `search_after` must match the exact `sort` array returned by the engine**, including order, types, and all tie-breakers. Never reconstruct them with ad-hoc formatting from source documents.

### 13.3. Point in Time (PIT)

When a search index updates while a client pages through results, hit order and membership can shift. Elasticsearch supports **Point in Time (PIT)** to pin the search context for a bounded duration.

Workflow:

```text
Open PIT
   |
   v
Search first page (PIT + sort)
   |
   v
Take last hit.sort values
   |
   v
Search next page (same query + PIT + search_after)
   |
   v
Close PIT when finished
```

When using PIT, follow engine version guidance on `pit.id`, `keep_alive`, tie-breakers (such as `_shard_doc` supported in PIT contexts), and the fact that PIT IDs can refresh across responses.

Do not treat PIT as a permanent snapshot: it has a lifetime and resource cost. An API token may reference a PIT for a bounded window and must return a clear error if the PIT expires.

### 13.4. Shifting search relevance

When sorting by `_score`, rankings can shift as the index updates or queries vary. `search_after` does not freeze scores by itself. For stable multi-page traversal, manage queries, tie-breakers, and PIT carefully.

### 13.5. Scroll vs UI pagination

Search-engine scroll APIs are usually intended for batch export/bulk traversal per product docs rather than interactive user UIs. For modern deep pagination, `search_after` + PIT is often preferred in Elasticsearch depending on version and workload.

## 14. Graph databases and wide-column tables: pagination follows access patterns

### 14.1. Neo4j/Cypher

A query can use `SKIP` and `LIMIT`:

```cypher
MATCH (a:Account {accountId: $accountId})-[:MADE_ORDER]->(o:Order)
RETURN o.orderId AS orderId, o.createdAt AS createdAt
ORDER BY createdAt DESC, orderId DESC
SKIP $offset
LIMIT $pageSize;
```

On large graphs, deep `SKIP` can be costly, especially after expanding many edges and sorting before discarding rows.

Keyset can filter on `o`'s sort keys:

```cypher
MATCH (a:Account {accountId: $accountId})-[:MADE_ORDER]->(o:Order)
WHERE o.createdAt < $lastCreatedAt
   OR (
     o.createdAt = $lastCreatedAt
     AND o.orderId < $lastOrderId
   )
RETURN o.orderId AS orderId, o.createdAt AS createdAt
ORDER BY createdAt DESC, orderId DESC
LIMIT $pageSize;
```

This is a conceptual pattern. Query planner, indexes, Account degree, and expansion paths determine actual cost. If an account has millions of relationships, adding a cursor may not prevent scanning large edge lists; a dedicated chronological read model for listings may be needed.

### 14.2. Wide-column and intra-partition ordering

In Cassandra, clustering keys define order inside one partition. To display a chronological event stream, key:

```sql
PRIMARY KEY ((user_id, event_day), occurred_at, event_id)
```

allows reading a partition already sorted in clustering order. Yet building a timeline **across days/months** forces the backend to step across partitions or merge multiple result sets.

A single UI token may need to encode:

- Current day/bucket;
- Paging state of the active partition;
- Last displayed position;
- State of other partitions if merging concurrently.

That is why simple timestamp keyset predicates alone do not solve every distributed NoSQL pagination problem.

## 15. Paginating across multiple partitions or shards

Suppose events are spread across three partitions:

```text
Partition A:  E105(08:05), E102(08:02), E098(07:58)
Partition B:  E104(08:04), E101(08:01), E097(07:57)
Partition C:  E103(08:03), E100(08:00), E096(07:56)
```

To return the 4 newest events system-wide:

```text
[E105, E104, E103, E102]
```

The backend can fetch leading items from each partition, perform an **ordered merge** (e.g., priority queue), and take the top 4.

### 15.1. Resuming next time takes more than one key

If extra records were prefetched from partitions before picking the top 4, the backend must track records already fetched **but not yet returned**. Saving only the driver's current cursor would drop those prefetched records.

Solutions:

- Store per-partition continuations and unreturned buffers;
- Design a merge algorithm that resumes from the last global sort key using key-aligned queries;
- Maintain a unified timeline/read model for global queries;
- Use a search engine or distributed query engine that merges shards natively.

Cross-partition tokens therefore may hold complex state or reference server-side state rather than a simple `offset=40`.

### 15.2. Cross-partition queries carry their own cost

A token enables resumption yet does not automatically shrink:

- Number of partitions read;
- Network and merge overhead;
- Hot partitions;
- Fan-out;
- Buffer memory;
- Request volume hitting the backend.

Optimize the access pattern first rather than treating switching from offset to token as a complete fix.

## 16. Mutating data: what does keyset solve and what doesn't it?

### 16.1. New insert ahead of anchor

If new event E106 has a timestamp newer than anchor E104, a keyset query "after E104" does not emit E106 on the next page. This usually **matches infinite-scroll UX**: new items appear when refreshing the top of the list.

### 16.2. New insert behind anchor

If an event with an older timestamp than the anchor is backfilled late, it can appear on a later page even though it did not exist when page 1 was read. Keyset is not a snapshot.

To freeze the dataset at start time, use snapshot/PIT or a bounded high-water mechanism with suitable guarantees. Simply adding `createdAt <= firstPageTime` is insufficient for backfilled data carrying older business timestamps.

### 16.3. Updating a sort key

Suppose E103's `occurredAt` changes from 08:03 to 08:06 after the client reads page 1. It moves **ahead of the anchor**, so subsequent pages never see E103.

Conversely, if an already-read item's sort key changes from newer to older, it can reappear on a later page.

**Keyset mitigates positional shifts from head inserts/deletes, yet does not guarantee exactly-once traversal if sort keys mutate.**

One risk reduction is choosing an **immutable** sort key—such as creation-time `createdAt`—paired with a unique ID.

### 16.4. Deletes

If an unread item is deleted, subsequent pages naturally omit it from the live list. If you must process every record present at a point in time, use a snapshot or a fixed ID list so nothing is missed.

### 16.5. Pagination vs background processing jobs

Never rely on UI pagination as the primary mechanism to ensure a background worker processes every changing record **exactly once**.

Background workers typically need:

- A checkpointed work queue or stream;
- Processed-state tracking;
- Idempotency;
- Safe leases/claims;
- Retries and DLQs;
- Snapshots or high-water marks when needed.

Pagination solves **chunked data retrieval**, not end-to-end completion of a distributed workflow.

## 17. Snapshot consistency and "stable single-pass traversal"

### 17.1. Three contract choices

**Live list:** each page reflects current data. Makes no promise that pages 1–N share one snapshot. Fits standard feeds.

**Watermark-bounded:** the client reads data below a fixed timestamp/sequence ceiling. Prevents newly arriving items from entering the set, though without extra rules it cannot prevent sort-key updates or historical backfills.

**True snapshot:** pages read from a frozen view at a point in time per product guarantees, e.g., search-engine PIT or snapshot-read isolation. Costs resources and usually expires after a window.

### 17.2. Snapshot scope varies by database

- A database snapshot transaction can work for a short job, though rarely for an hours-long user scroll session.
- PIT has finite TTL and resource cost.
- DynamoDB/Cassandra paging states do not create cross-call snapshots by default.
- CDC/snapshot exports fit batch workloads better than UIs.

Before promising "zero duplicates, zero skips under all conditions," verify whether your database and pagination design provide **strong enough guarantees for that claim**.

## 18. Designing paginated REST APIs

### 18.1. Offset API

Request:

```http
GET /api/events?tenantId=T1&page=3&pageSize=20
```

Response:

```json
{
  "items": [
    {
      "eventId": "E065",
      "occurredAt": "2026-11-14T07:05:00Z"
    }
  ],
  "page": 3,
  "pageSize": 20,
  "hasMore": true
}
```

If totals are needed:

```json
{
  "totalItems": 5380,
  "totalPages": 269
}
```

These numbers are illustrative and can drift while the client pages. If totals must match a snapshot, the count query must cover the exact same scope/state rather than running an independent count and assuming consistency.

### 18.2. Token API

First request:

```http
GET /api/events?tenantId=T1&severity=ERROR&pageSize=20
```

Response:

```json
{
  "items": [
    {
      "eventId": "E105",
      "occurredAt": "2026-11-14T08:05:00Z"
    },
    {
      "eventId": "E104",
      "occurredAt": "2026-11-14T08:04:00Z"
    }
  ],
  "nextToken": "opaque-page-token",
  "hasMore": true
}
```

Next request:

```http
GET /api/events?tenantId=T1&severity=ERROR&pageSize=20&pageToken=opaque-page-token
```

Final response might be:

```json
{
  "items": [
    {
      "eventId": "E001",
      "occurredAt": "2026-11-10T11:10:00Z"
    }
  ],
  "nextToken": null,
  "hasMore": false
}
```

Items are abbreviated to highlight the contract. Some backends cannot know `hasMore` for certain without looking ahead and emit only `nextToken`. Choose one consistent representation.

### 18.3. Changing filters must restart

If the client switches `severity=ERROR` to `INFO`, or changes tenant, sort order, or page size under designs requiring fixed tokens:

1. Discard the old token;
2. Send a fresh query without a token;
3. Render the new list from the beginning.

The backend must not silently let a token from another query continue, as results may be wrong or violate access controls.

### 18.4. When a token expires

An expired TTL/snapshot token needs a clear response, such as HTTP 400/410 per API contract with an error code:

```json
{
  "code": "PAGE_TOKEN_EXPIRED",
  "message": "Pagination position has expired. Please reload from the start."
}
```

Never silently return page 1 while claiming it is "the next page"; clients may display duplicate records without knowing what happened.

## 19. Secure token design: opaque, signed, and context-bound

### 19.1. What can a custom keyset token contain?

Example payload **before protection**:

```json
{
  "v": 1,
  "tenantId": "T1",
  "queryFingerprint": "sha256-of-canonical-query",
  "sort": "occurredAt:desc,eventId:desc",
  "lastOccurredAt": "2026-11-14T08:04:00Z",
  "lastEventId": "E104",
  "pageSize": 20,
  "issuedAt": 1794643200,
  "expiresAt": 1794646800
}
```

Numeric timestamps merely illustrate structure. In production, compute them from real clocks and specify units explicitly.

The application encodes the payload into a token and verifies it whenever the client returns it. `queryFingerprint` can be computed from a canonical representation of filter, sort, tenant scope, and schema version.

### 19.2. Base64 is not security

A token:

```text
Base64(JSON)
```

is merely a byte encoding. Clients can decode, read, and modify it. If the server trusts `tenantId` or `lastEventId` inside an unverified token, users can probe out-of-scope positions or data.

Options:

- **HMAC/signature:** guarantees tampering is detected; does not hide content.
- **Authenticated encryption:** provides both integrity and confidentiality if the payload contains sensitive fields.
- **Server-side state:** token is an opaque random ID pointing to server-stored state with TTL and ACLs.

Never embed secrets or personal data in a token simply because it is Base64-encoded.

### 19.3. Token validation workflow

A backend should:

1. Validate token syntax and maximum length.
2. Verify signature/MAC or authenticated decryption.
3. Check `version` and `expiresAt`.
4. Confirm the token matches the **endpoint, tenant, user/permission scope, and query** requested.
5. Verify sort, filter, pageSize, and schema compatibility.
6. Re-evaluate access permissions **on the current call**, not solely at token creation time.
7. Apply resource limits and read quotas.
8. If invalid or expired, return a clear error instead of guessing a cursor.

### 19.4. Do not trust raw database tokens

Some database tokens embed internal paging state exposing execution details. If product docs warn that tampered paging state poses risks, protect the token in the backend before passing it to clients.

Even when an SDK emits an opaque token, that does not make the token **proof of user authorization**. Authorization must remain independent.

### 19.5. Versioning and key rotation

When changing sort algorithms or token payloads:

- Include a `v` field for format version.
- Define a support window for legacy tokens.
- Short token TTLs lower compatibility burden.
- When rotating HMAC/encryption keys, use key identifiers and a safe rotation procedure.
- When tokens reference a PIT/snapshot, token expiry must not outlive that resource without valid renewal.

## 20. Index optimization for keyset pagination

### 20.1. Filter + sort + cursor as one unified query

Suppose:

```text
WHERE tenantId = T1
  AND severity = ERROR
ORDER BY occurredAt DESC, eventId DESC
LIMIT 20
~~~

Candidate index:

```text
(tenantId, severity, occurredAt DESC, eventId DESC)
~~~

The design places equality predicates as the prefix, followed by sort fields and the tie-breaker key.

Still, effectiveness depends on:

- Database compound-index rules.
- How range conditions interact.
- Required partition/shard keys.
- Whether mixed ASC/DESC sorts are supported by the index.
- Whether post-read filtering is required.
- Consistent data types and collations.

Simply creating an index with matching field names does not guarantee efficient seeking. Verify with `explain`, query plans, and benchmarks on representative workloads.

### 20.2. Avoid non-total sort orders

A query:

```text
ORDER BY status
~~~

may have millions of records sharing `status=ACTIVE`. For keyset pagination, add tie-breaking fields:

```text
ORDER BY status ASC, createdAt DESC, eventId DESC
~~~

Continuation conditions must match the **mixed ordering**. Never use `eventId < lastId` everywhere while ignoring `status`/`createdAt`.

### 20.3. Frequently updated fields

When sorting by `updatedAt DESC`, every update makes a record jump position. For a "recently updated" UI feed that may be intentional, yet keyset can repeat or skip records while scrolling.

If the business needs stable traversal, consider:

- Sorting by immutable `createdAt`;
- Snapshot/PIT;
- Fixing a high-water mark;
- Iterating by immutable ID/sequence;
- Capturing a list of IDs at job start.

### 20.4. Very deep pagination without a matching index

Keyset avoids skipping a long prefix **only when the database has an efficient seek path**. If a query has unindexed filters or fans out across many partitions, it can still scan broadly to collect the next 20 matching records.

Measure **cost per page**, not just returned row count.

## 21. Backward pagination (previous page) with keyset

Keyset naturally serves "Next". If the UI needs "Previous", you can:

- Keep a cursor history stack on the client to revisit seen pages;
- Or run a reverse query from **the first key of the current page**, then reverse the returned slice for display;
- Or hold server-side snapshot/state for complex navigation.

### 21.1. Reverse query example

Primary display sort:

```text
occurredAt DESC, eventId DESC
~~~

Current page starts at `(tFirst, idFirst)`. To fetch records **preceding** the page start:

\[
(occurredAt > tFirst)
\lor
(occurredAt=tFirst \land eventId > idFirst)
\]

To fetch the closest records just before the current page, temporarily sort **ascending** with `LIMIT pageSize`, then reverse the list before returning.

Do not simply run `LIMIT pageSize` with descending sort across all preceding records, because that would return the **first page of the whole list** rather than the page immediately before.

### 21.2. Do not promise an exact previous page on live data

If records change sort keys or get deleted while browsing, going "back" may differ from what was seen earlier. If the UI must replay exact previous pages, cache visited pages or use a true snapshot.

## 22. "Is there another page?" and using limit + 1

A standard keyset technique:

1. Query up to `pageSize + 1` records.
2. If more than `pageSize` return, set `hasMore = true`.
3. Return at most `pageSize` items.
4. Build the token from **the last returned record**.
5. Never use the peek-ahead record as the next anchor.

Example `pageSize=3`, database returns:

```text
[E105, E104, E103, E102]
~~~

API emits:

```text
items       = [E105, E104, E103]
hasMore     = true
nextCursor  = key(E103)
~~~

The next fetch starts **after E103** and will return E102.

However, on engines like DynamoDB with `1 MB` page caps and post-read filtering, `items.length` is not a reliable end-of-data signal. When using engine paging tokens, follow the **official continuation state** instead of mechanically applying `limit + 1`.

## 23. Total record count and total pages

Numbered-page UIs often want:

```text
Total 5,380 records
269 pages, 20 records/page
~~~

Formula:

\[
totalPages = \left\lceil \frac{totalItems}{pageSize} \right\rceil
\]

Yet `COUNT` over huge datasets or across partitions can be expensive, and counts can drift during traversal.

Options:

- Return **no total** for infinite scroll;
- Return an approximate count when appropriate, labeled as an estimate;
- Use precomputed counters/totals while understanding lag;
- Compute counts on demand under resource caps;
- Show only `hasMore` and loaded item count.

In Cassandra or DynamoDB, never assume a cheap, exact `COUNT(*)` exists for arbitrary filters. If a report requires exact totals at a point in time, use an appropriate counting/analytics architecture.

## 24. Java: building keyset pages with MongoDB Sync Driver

The following example translates cursor values into a query, fetches one extra record to detect a next page, and constructs the page result. Assume collection fields:

- `tenantId` as string;
- `severity` as string;
- `occurredAt` as BSON Date;
- `_id` as ObjectId.

The Java code focuses on **query construction**. The API layer still needs token encoding/verification per Section 19.

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.bson.types.ObjectId;

import java.util.ArrayList;
import java.util.Date;
import java.util.List;

public final class EventPager {

    public record Cursor(Date lastOccurredAt, ObjectId lastId) {}

    public record Page(List<Document> items, Cursor nextCursor) {}

    private final MongoCollection<Document> events;

    public EventPager(MongoCollection<Document> events) {
        this.events = events;
    }

    public Page getPage(
            String tenantId,
            String severity,
            Cursor cursor,
            int pageSize) {

        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException(
                    "pageSize must be between 1 and 100");
        }

        Bson scope = Filters.and(
                Filters.eq("tenantId", tenantId),
                Filters.eq("severity", severity)
        );

        Bson filter = scope;

        if (cursor != null) {
            Bson after = Filters.or(
                    Filters.lt("occurredAt", cursor.lastOccurredAt()),
                    Filters.and(
                            Filters.eq("occurredAt", cursor.lastOccurredAt()),
                            Filters.lt("_id", cursor.lastId())
                    )
            );
            filter = Filters.and(scope, after);
        }

        List<Document> fetched = events.find(filter)
                .sort(Sorts.orderBy(
                        Sorts.descending("occurredAt"),
                        Sorts.descending("_id")
                ))
                .limit(pageSize + 1)
                .into(new ArrayList<>());

        boolean hasMore = fetched.size() > pageSize;
        List<Document> visible = new ArrayList<>(
                fetched.subList(0, Math.min(pageSize, fetched.size()))
        );

        Cursor next = null;

        if (hasMore && !visible.isEmpty()) {
            Document last = visible.get(visible.size() - 1);
            next = new Cursor(
                    last.getDate("occurredAt"),
                    last.getObjectId("_id")
            );
        }

        return new Page(visible, next);
    }
}
```

### 24.1. Notes on the Java snippet

- Query filter always includes `tenantId` and `severity` from an authenticated context.
- Cursor uses **both timestamp and `_id`**.
- `pageSize` is bounded.
- Next cursor comes from **the last returned record**, not item `pageSize + 1`.
- If no further records exist, `nextCursor=null`.
- `Cursor` here is an **internal** object; public APIs must sign/encrypt/bind it to query and tenant before sending to clients.
- Never allow clients to pass arbitrary `tenantId` bypassing authorization.
- If `_id` is not ObjectId or `occurredAt` is not BSON Date, adapt types and codecs accordingly.
- Mutating sort keys between pages are still not snapshot-isolated.
- Matching indexes and `explain()` still need verification during real optimization.

This snippet illustrates a keyset path for **one specific collection/query**, not a universal abstraction across all NoSQL engines.

## 25. Token API architecture across offset, keyset, and paging state

A large backend may expose one unified contract:

```text
GET /resources?pageSize=20&pageToken=...
~~~

while dispatching to different storage backends internally:

```text
            Pagination API
                   |
         Validate auth/filter
                   |
          Decode page token
                   |
       +-----------+------------+
       |           |            |
       v           v            v
     MongoDB    DynamoDB     Cassandra
     keyset     LEK          paging state
       |           |            |
       +-----------+------------+
                   |
          Encode safe token
                   |
                   v
         items + nextToken
~~~

A token may carry a `strategy` field indicating:

- `KEYSET_V1`;
- `DYNAMODB_LEK_V1`;
- `CASSANDRA_STATE_V1`;
- `SEARCH_AFTER_PIT_V1`.

However, do not try to normalize by **parsing the internals of database-generated paging state**. The backend should encode/decode it as an opaque blob per SDK contract alongside context validation.

### 25.1. Stateless vs stateful tokens

**Stateless:** the token carries the full continuation state, protected by signature/encryption. The server stores no per-user pagination state. Trade-off: tokens can be larger, more complex, and harder to revoke early.

**Stateful:** the token is a random ID referencing server-stored state:

```text
token: "p_91c8..."
server state:
    user/tenant
    query fingerprint
    database continuation
    issuedAt/expiresAt
~~~

Pros: easy revocation and tiny token size; cons: requires storage, TTL, cleanup, and state scaling.

Choose based on security needs, concurrent users, continuation size, and browsing lifetime.

## 26. Testing pagination: cases you should not skip

### 26.1. Static data

Create dataset:

```text
E105 08:05
E104 08:04
E103 08:03
E102 08:02
E101 08:01
E100 08:00
~~~

With `pageSize=2`, verify:

- Page 1 contains E105, E104.
- Page 2 contains E103, E102.
- Page 3 contains E101, E100.
- No next token after page 3.
- Union of all pages contains exact expected events with zero duplicates.

### 26.2. Tied sort keys

Create:

```text
E105 08:05
E104 08:04
E103 08:04
E102 08:04
E101 08:03
~~~

With keyset sort `occurredAt DESC, eventId DESC` and `pageSize=2`, every event must appear exactly once on static data. This critical test catches timestamp-only cursor bugs.

### 26.3. Inserting at the head

- Read page 1.
- Insert a new event with a larger timestamp.
- Read the next page.
- Observe offset can duplicate; keyset normally does not shift due to pre-anchor inserts.

The goal is verifying **the chosen contract**, not assuming keyset must immediately show the new event on page 2.

### 26.4. Deleting before the anchor

- Read page 1.
- Delete the first item in the list.
- Read the next page.
- Verify behavior matches the designed offset/keyset semantics.

### 26.5. Updating the sort key

- Read page 1.
- Move an unread record's timestamp ahead of the anchor.
- Continue reading.
- Confirm the system handles or documents live-list limits; if snapshots are required, test the true snapshot mechanism.

### 26.6. Invalid or tampered tokens

Test:

- Flipping one byte in a token;
- Token from another tenant;
- Token from a different query/filter;
- Token from another endpoint;
- Expired token;
- Legacy-format token after upgrade;
- Oversized token;
- Token replayed after access permissions changed.

The backend must reject or handle per contract without bypassing authorization or falling back to unbounded scans.

### 26.7. Empty page with continuation

Especially for DynamoDB with `FilterExpression`, test a page with `Items=[]` while `LastEvaluatedKey` is still present. The application must have a continuation strategy rather than treating it as end of data.

### 26.8. System limits

- Negative, 0, or oversized page size;
- Missing sort-supporting index;
- Surging partition counts;
- Expired PIT/snapshot;
- Deep-page timeouts;
- Cursor from an old day/partition;
- User clicking "Load more" multiple times concurrently;
- Earlier request arriving after a later request.

The UI should manage loading state, response ordering, and display deduplication when lists mutate.

## 27. Evaluating performance with metrics rather than just reading code

An illustrative benchmark matrix:

| Scenario | Offset | Keyset/token | What to measure |
|---|---|---|---|
| First page, 20 items | offset 0 | first page | p95/p99, docs/keys read |
| Page 100 | offset 1980 | 99th cursor | Cost growth with depth |
| Page 10,000 | offset 199980 | seek from anchor | CPU, network, memory |
| Continuous inserts | May duplicate/skip | Anchor-relative behavior | UX stability |
| Cross-partition | May scan widely | Multi-partition token | Partition count and fan-out |
| Low-selectivity filter | Broad scan | Token may return few items | Read capacity/RU/DB hits |
| Mutating sort keys | Positional errors possible | Positional errors still possible | Duplicate/skip rate |
| Snapshot/PIT | Needs matching context | Needs matching context | Snapshot retention cost and expiry |

Metrics to track:

- `p50/p95/p99` latency per page;
- Items/bytes read at backend vs items returned;
- Read capacity units / request units / DB hits;
- Partitions/shards touched;
- Token size and token error rate;
- Cache hit/miss ratio;
- Timeout/retry rate;
- Client abandonment rate before reaching end of list;
- CPU/I/O/heap during deep pagination;
- Duplicate/missing rate on live data per UI contract.

If a keyset query still scans a million documents to return 20 results, the problem lies in **access path and indexes**, not cursor syntax.

## 28. Strategy selection patterns by problem

### 28.1. Admin screen with a few hundred records needing page numbers

Offset can fit if the list is fairly stable, sorting is deterministic, and read cost is low. Can display `totalPages` or bounded page numbers.

### 28.2. Chronological news feed / infinite scroll

Keyset by `createdAt DESC, id DESC` usually fits well. Return an opaque next token; no exact total needed. New events appear when refreshing the top of the list.

### 28.3. Customer order history in DynamoDB

Query the customer partition with a chronological sort key and resume via `LastEvaluatedKey`. Never simulate offset by reading and discarding thousands of items.

### 28.4. Single-day events in Cassandra

Read partition `(userId, day)` using driver paging state. When crossing into another day, the backend manages partition transitions and the API token tracks current day state.

### 28.5. Full-text search across tens of thousands of results

For early pages, `from/size` may suffice. For deep, stable traversal, evaluate `search_after + PIT` per engine version; do not raise `max_result_window` indefinitely.

### 28.6. Reports needing every record exported exactly once

Do not rely solely on UI page tokens over mutating datasets. Use snapshots/exports/checkpointed streams with idempotent processing depending on business needs and database capabilities.

### 28.7. Many partitions, one global timeline

Favor query-aligned access paths: aggregated read models, search indexes, or merge mechanisms with per-partition tokens. Do not expect swapping an offset integer for `lastId` to solve fan-out by itself.

## 29. Common mistakes

**"Using LIMIT means I implemented pagination."** LIMIT only bounds a single read. You need continuation state and deterministic order to step across pages.

**"A query without ORDER BY still has stable order."** Never rely on default order; it can change with query plans, storage compaction, and data edits.

**"Timestamp alone makes a valid cursor."** Not when multiple records share the same timestamp. You need a unique tie-breaker.

**"Offset only costs pageSize."** False on deep pages; the engine may walk past huge numbers of preceding records.

**"Keyset can jump straight to page 100 without knowing earlier pages."** Not naturally, unless precomputed anchors or auxiliary structures exist.

**"Keyset always guarantees zero duplicates and zero skips."** Not when sort keys mutate or a fixed snapshot is required.

**"A database continuation token is just the last ID."** Not necessarily; it may embed paging state, partition progress, or execution context.

**"A page returning fewer than Limit items means end of data."** False for many byte-limited or post-filtered services, especially DynamoDB.

**"An empty page means end of data."** False if a valid continuation key/token is still returned.

**"Base64(JSON) is a secure token."** False. You need signing/authenticated encryption plus context and access verification.

**"A token from tenant T1 can be used for T2 since the query is identical."** False. Tokens must be scope-bound and authorized on every call.

**"Paging tokens preserve a snapshot."** Not by default. You need explicit snapshot/PIT guarantees if desired.

**"Global COUNT is always cheap and exact."** False across many NoSQL engines, especially distributed queries.

**"`search_after` needs no sort tie-breaker."** False when hits tie on sort values; deterministic ordering or engine-supported tie-breakers are needed.

**"Cassandra LIMIT is driver page size."** False. Those are two separate limit layers.

**"DynamoDB FilterExpression makes Query read only matching items."** False; filters apply after reading, shrinking returned items without eliminating evaluation cost.

## 30. Practice exercises

### Exercise 1: calculating offset

There are 250 orders, 25 orders per page, 1-based pages.

**Question:** What is the offset for page 7? How many total pages are there?

**Hint:**

\[
offset=(7-1)\times25=150
\]

\[
totalPages=\lceil250/25\rceil=10
\]

### Exercise 2: spotting insert-caused duplicates

Initial list:

```text
[A, B, C, D, E, F]
```

Client reads page 1 (A, B). Item X is inserted at the head, then client reads `offset=2, limit=2`.

**Question:** What might page 2 contain? Which item is duplicated?

**Hint:** List becomes `[X,A,B,C,D,E,F]`; page 2 is `[B,C]`. B is duplicated.

### Exercise 3: cursor with tied timestamps

Descending list:

```text
E5 (10:05)
E4 (10:04)
E3 (10:04)
E2 (10:03)
```

First page of size 2 ends at E4.

**Question:** Why is `createdAt < 10:04` wrong? Write the correct predicate for `createdAt DESC, eventId DESC`.

**Hint:**

```text
createdAt < 10:04
OR (createdAt = 10:04 AND eventId < E4)
```

This keeps E3 on the next page.

### Exercise 4: peek-ahead

Database returns 4 records for `pageSize=3`:

```text
[E9, E8, E7, E6]
```

**Question:** How many records does the API return, and which record supplies the cursor?

**Hint:** Return E9, E8, E7; `hasMore=true`; cursor is E7's key, not E6's.

### Exercise 5: DynamoDB empty page

`Query` has `Limit=20` and `FilterExpression` keeping only `status=PAID`. Response:

```json
{
  "Items": [],
  "LastEvaluatedKey": {
    "PK": {"S": "USER#U1"},
    "SK": {"S": "ORDER#2026-11-14#O20"}
  }
}
```

**Question:** Can you conclude there is no more data?

**Hint:** No. Resume with `ExclusiveStartKey` or return an appropriate `nextToken`; later items may match the filter.

### Exercise 6: Cassandra by day

Table has partition key `(userId, eventDay)`. API wants "50 newest events for user across 7 days."

**Question:** Why is paging state within one day insufficient?

**Hint:** Each day is a separate partition. The backend must step across days or merge partitions, tracking progress per day/partition.

### Exercise 7: tampered token

An API encodes a token as unsigned Base64 JSON with `tenantId=T1`, `lastId=E10`. Client edits `tenantId` to `T2`.

**Question:** What is the risk and how do you fix it?

**Hint:** Tokens can be forged to switch query scope. Use signature/MAC or authenticated encryption, bind to query/tenant/user, and enforce authorization on every request.

### Exercise 8: mutating sort keys

Client reads newest items ordered by `updatedAt DESC`. Unseen item E3 is updated and jumps to the top of the list.

**Question:** Does keyset guarantee E3 will be read on the next page?

**Hint:** No. E3 can jump ahead of the anchor and fall outside subsequent pages. For exact snapshots, use another mechanism or an immutable sort key.

### Exercise 9: previous page

UI displays `occurredAt DESC, eventId DESC` and wants to step back to the immediately preceding page.

**Question:** What condition selects records ahead of the current page's first key?

**Hint:**

```text
occurredAt > firstOccurredAt
OR (
  occurredAt = firstOccurredAt
  AND eventId > firstEventId
)
```

Then sort in reverse to grab the closest group before the current page, and reverse the result for display.

### Exercise 10: deep search pagination

A user wants to browse 100,000 search results in Elasticsearch.

**Question:** Why should you not simply raise `from` to 100,000?

**Hint:** High cost of buffering/discarding intermediate hits and `max_result_window` limits. Evaluate `search_after`, PIT, and business goals; for bulk exports, prefer a non-UI export mechanism.

### Exercise 11: exact count

DynamoDB stores 20 million orders, the API uses per-customer infinite scroll, and the UI does not show page numbers.

**Question:** Must you compute exact `totalItems` on every page load?

**Hint:** Not required. Return `items + nextToken` and avoid unnecessary count costs. If product requires totals, design dedicated counting.

### Exercise 12: testing mutating data

Write a test suite for a keyset API ordered by `createdAt DESC, id DESC`.

**Requirement:** Propose at least 5 test cases.

**Hint:** Tied timestamps, inserting new record at head, deleting record before anchor, mutating sort key, token with wrong filter/tenant, expired token, final page, invalid `pageSize`, and empty page with database continuation.

### Exercise 13: multiple partitions

Four partitions hold interleaved chronological events. An API fetches the global top 20 and prefetches 20 records from each partition.

**Question:** Why can a token storing only "read 20 records per partition" lose data?

**Hint:** Many prefetched records were not yet returned to the client. Tokens must preserve fetched-but-unreturned items or accurately rebuild progress from global keys.

### Exercise 14: choosing a strategy

Evaluate three requirements:

1. An admin page with under 100 records needing page numbers.
2. A user feed with millions of posts and constant inserts.
3. An analytics export requiring a consistent set at a cutoff time.

**Hint:** (1) Offset can fit; (2) keyset/opaque token with immutable sort; (3) dedicated snapshot/export/checkpoint, not just a UI cursor.

## 31. Conclusion

**Pagination is a choice about access paths and consistency, not merely slicing a response into 20 records.** Offset uses numeric positions, staying simple for small sets and page numbers; yet deep pages can get expensive, and inserts/deletes ahead of the read position cause duplicates or skips.

**Keyset/seek** relies on the sort values of the last displayed record. With a suitable index and **deterministic ordering with a unique tie-breaker**, it generally fits feeds, event histories, and sequential multi-page reads better. Still, keyset does not lock a snapshot if sort keys mutate or data changes between calls.

**Continuation tokens** offer a broader abstraction: a token can wrap keyset keys, Cassandra paging state, DynamoDB `LastEvaluatedKey`, Cosmos DB continuation, or search-engine `search_after`/PIT. Treat tokens as opaque data bound to query and access permissions, with versioning and expiry controls.

When designing a paginated NoSQL API, start with **partition/filter/sort, tie-breaker keys, page-size bounds, snapshot needs, and database index capabilities**. Only then choose offset, keyset, or tokens. Finally, test against mutating data and measure **actual read cost per page**, because an API returning few records is not automatically a cheap query or a consistent list.
