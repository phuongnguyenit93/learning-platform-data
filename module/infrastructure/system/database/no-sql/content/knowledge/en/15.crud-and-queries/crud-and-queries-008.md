# Stable Pagination While Data Is Being Added or Modified

## 1. Pagination is more than splitting a list into pages

In NoSQL-backed applications, list APIs rarely return all results at once. An event table may hold millions of records, a feed may continuously receive new posts, and an admin screen may have multiple users updating statuses while someone else is scrolling through the list.

Pagination bounds the item count and payload size per read. However, when data changes between requests, users can run into subtle issues:

- **Duplicate records:** the same item appears on two different pages.
- **Skipped records:** an eligible item appears on no page at all.
- **Reordered items:** a recently edited item jumps from a later page to an earlier one.
- **Unexpected empty pages:** the backend still returns a continuation token yet the post-filter result is empty.
- **Mismatched counts:** the initially displayed total differs from the items actually read.
- **Lost context:** changing filters or sort order while reusing an old cursor yields inexplicable results.

**Stable pagination** is not a single built-in mode across all NoSQL databases. It is a **data-observation contract** chosen by the application: stable ordering, no duplicates, no skipping eligible items, or should the entire result reflect a single point in time?

For example, these three use cases carry different expectations:

| Scenario | Typical desired contract |
|---|---|
| New posts feed | Scrolling forward never repeats old posts; refresh shows newer posts |
| Order admin screen | Filtered pagination with clear ordering and no skips from offset shifting |
| Audit data export | A deterministic result set with a cutoff timestamp and verifiable completeness |

This lesson belongs to the **CRUD and Queries** chapter of NoSQL Databases. The goal is to design APIs and read paths that behave explainably under **inserts, updates, deletes, filter changes, sort changes, and distributed data**.

### Learning objectives

After this lesson, you will be able to:

1. Pinpoint why offset-based pagination fails when lists mutate.
2. Build **total, deterministic ordering** using a sort key paired with a unique disambiguating key.
3. Use **keyset/seek pagination** with a cursor to resume after the last record of the previous page.
4. Distinguish **positional cursors**, **high-water marks**, **snapshots/PIT**, and **backend paging state**.
5. Explain why keyset alone does not guarantee a snapshot when sort/filter fields mutate.
6. Design secure cursor tokens bound to tenant, permissions, filters, sort order, and expiration.
7. Apply this mindset to MongoDB, DynamoDB, Cassandra, Redis, and search engines.
8. Test pagination under interleaved insert/update/delete schedules.

## 2. Example: a list changing between page one and page two

Suppose a system stores an event feed sorted **newest first** by creation time. Each page holds two events.

Initial state:

```text
Descending order by createdAt:

E5 (10:05)
E4 (10:04)
E3 (10:03)
E2 (10:02)
E1 (10:01)
```

Page 1 fetches two items:

```text
Page 1 = [E5, E4]
```

After the client receives page 1, someone else creates event E6 at 10:06:

```text
E6 (10:06)   <- newly added
E5 (10:05)
E4 (10:04)
E3 (10:03)
E2 (10:02)
E1 (10:01)
```

Now the user requests page 2.

### 2.1. If using offset

Traditional page 2 query:

```text
LIMIT 2 OFFSET 2
```

On the updated list, skipping E6 and E5, the backend returns:

```text
Page 2 = [E4, E3]
```

E4 already appeared on page 1. The user sees **a duplicate item**.

### 2.2. If an earlier item is deleted

Back to the initial list with Page 1 = [E5, E4]. Before fetching page 2, E5 is deleted:

```text
E4 (10:04)
E3 (10:03)
E2 (10:02)
E1 (10:01)
```

`OFFSET 2 LIMIT 2` now skips E4 and E3, returning [E2, E1]. **E3 is skipped**, even though it was in the initial list and never seen on page 1.

Thus, offset expresses **a positional count in the current result set**, not "up to which record was already read."

### 2.3. If an item moves due to an update

If sorted by `updatedAt` and E2 is edited after page 1, E2 can jump to the top of the list before page 2 is read.

This shift causes issues even when **no new record is created**. Therefore distinguish:

- **New insert:** adds an item to the result set.
- **Delete:** removes an item from the result set.
- **Payload update:** edits fields not involved in sorting/filtering.
- **Sort-key update:** changes an item's position.
- **Filter-field update:** moves an item into or out of the result set.

The last two cases can undermine apparent stability across many cursor designs unless the contract is defined upfront.

## 3. Offset pagination: easy to use, weak stability under mutation

Offset is commonly expressed as:

```text
GET /events?limit=20&offset=40
```

Meaning: skip 40 results in **the current query state**, then take up to 20 items.

### 3.1. Advantages

- Simple API, intuitive for users wanting to jump to "page 5."
- Fits small lists or nearly static data.
- Useful for some admin screens where data is locked/frozen at query time.
- Acceptable when the application makes no no-duplicate/no-skip promise.

### 3.2. Limitations

- Inserts/deletes ahead of a page boundary shift offsets.
- When sort keys mutate, a record can jump between pages.
- Large offsets can force the backend to read and discard many results before returning a page.
- In distributed systems, the backend may have to query and merge data across multiple shards.
- A `COUNT(*)` or total count computed at another moment may mismatch the actual pages.

Intuitively, a query to "skip \(k\) rows" may have to process work growing with \(k\), depending on indexes and the query planner. You should not claim every NoSQL backend has the exact same complexity, yet **deep offsets are usually a sign to revisit the design**.

### 3.3. Offset is not always wrong

If queried against **a held-fixed snapshot** or an immutable dataset, offset yields deterministic pages. The trouble comes from executing each pagination request over **a dataset that may have changed** while offset remembers nothing about the last record boundary read.

An application may accept that instability if stated in the contract. However, never label it "stable pagination" merely because the query has `ORDER BY` and `OFFSET`.

## 4. First condition: ordering must be deterministic and unique

Suppose three posts share the same `createdAt`:

```text
P17  createdAt = 10:00:00
P18  createdAt = 10:00:00
P19  createdAt = 10:00:00
```

If sorted only by:

```text
ORDER BY createdAt DESC
```

the relative order among P17, P18, and P19 may be indeterminate. One query might return P18 before P17, and the next might reverse them due to indexes, shards, caches, or execution plans.

If the cursor stores only `createdAt = 10:00:00` and the next page filters `createdAt < 10:00:00`, unread items sharing that timestamp will be skipped.

### 4.1. Adding a unique tie-breaker key

Design descending order as:

```text
ORDER BY createdAt DESC, id DESC
```

The `(createdAt, id)` pair must uniquely identify every item in the result set. If `id` is unique, two records sharing a timestamp still have distinct positions.

Example:

```text
(10:05, E5)
(10:04, E4)
(10:04, E3)
(10:04, E2)
(10:01, E1)
```

Suppose page 1 returns E5, E4. The cursor must save both `createdAt = 10:04` and `id = E4`. The next page fetches items coming **after that pair** in the same order.

### 4.2. "Unique ID" is insufficient if comparison order is inconsistent

Specify clearly:

- Is ID compared numerically, as byte strings, by collation, or as ObjectId?
- Does timestamp precision go to seconds, milliseconds, or microseconds?
- How are `null`, missing values, and time zones handled?
- When sorting strings, is the same collation preserved across pages?
- When mixing ASC and DESC sorts, does the "after cursor" predicate respect each direction?
- Across multiple shards, is the tie-breaker **globally** unique within the result set?

For example, strings `"9"` and `"10"` sort differently lexicographically than numerically. Never change data types or collations between requests carrying the same cursor.

### 4.3. Sort keys should be immutable when possible

For activity feeds, system-assigned `createdAt` or `eventSequence` at creation time is usually preferable to `updatedAt` when the goal is a stable timeline.

If an API must sort by mutable ranking scores, priorities, or `updatedAt`, treat it as a **live list**, or use snapshots/materialization for stronger guarantees.

## 5. Keyset/seek pagination: reading after a key, not after a position

Keyset pagination does not ask to "skip 40 records"; it asks:

> "Fetch records whose sort position comes after the last record I saw."

With descending order on `(createdAt, id)`, the logical condition is:

\[
(createdAt,\ id) < (lastCreatedAt,\ lastId)
\]

Here `<` denotes tuple ordering: compare `createdAt` first; if equal, compare `id`. Direct tuple syntax varies by database.

### 5.1. Expanding into an explicit predicate

```text
WHERE
    createdAt < lastCreatedAt
    OR (
        createdAt = lastCreatedAt
        AND id < lastId
    )
ORDER BY createdAt DESC, id DESC
LIMIT pageSize
```

For ascending order, flip the post-cursor comparisons to "greater than." For multi-field mixed-direction sorts, write the exact lexicographic predicate rather than flipping all operators arbitrarily.

### 5.2. Revisiting the E6 insert example

Initially:

```text
E5 (10:05)
E4 (10:04)  <- cursor after page 1
E3 (10:03)
E2 (10:02)
E1 (10:01)
```

After inserting E6 (10:06):

```text
E6 (10:06)
E5 (10:05)
E4 (10:04)
E3 (10:03)
E2 (10:02)
E1 (10:01)
```

Page 2 uses `(createdAt, id) < (10:04, E4)` and gets **E3, E2**. E6 sits above the read boundary and does not cause E4 to reappear. The user can click **Refresh** to see E6.

### 5.3. Deleting E5 does not shift the boundary either

After page 1 returns E5 and E4, if E5 is deleted, the cursor remains **E4**'s key pair, independent of whether E5 still exists. Page 2 resumes from keys smaller than E4 and still returns E3, E2.

That is keyset's major advantage: **independence from item counts ahead of the boundary**.

### 5.4. Conditions required for this property to hold

The benefit holds when:

1. The query keeps the exact same filter set and sort rules.
2. The cursor key is serialized and decoded accurately.
3. Ordering has a deterministic tie-breaker.
4. Sort keys of relevant records do not mutate in ways that shift positions, or the app accepts that effect.
5. The database has an appropriate index/query path to seek after the cursor.
6. Consistency limits and observation timing are clearly documented.

**Keyset prevents positional shifts caused by inserts/deletes ahead of the boundary; it does not automatically create an immutable snapshot of the entire result set.**

## 6. High-water mark: bounding the head of the result set

Some applications do not want newly arriving items mixed into the active scroll session. You can capture a **high-water mark (anchor)** on the first page and carry it in the cursor.

Suppose page 1 opens at 10:05. Choose:

```text
anchorCreatedAt = 10:05
```

On every subsequent page, include:

```text
createdAt <= anchorCreatedAt
```

alongside the seek condition after the previous page's last record.

A cursor can hold:

```json
{
  "v": 1,
  "sort": "createdAt_desc_id_desc",
  "anchor": "2026-11-14T10:05:00.000Z",
  "last": {
    "createdAt": "2026-11-14T10:03:00.000Z",
    "id": "E3"
  }
}
```

When E6 is created at 10:06, it falls outside the scroll session because it lies past the anchor.

### 6.1. A timestamp anchor may not block every subsequent insert

Suppose the application allows **backfilling** historical data. After locking anchor 10:05, a record inserted at 10:06 carrying `createdAt = 09:30` still satisfies `createdAt <= anchor`. It can appear on a later page even though it did not exist when the user started.

To block every record created after the cutoff, you need:

- An `ingestedAt`/`committedAt` or sequence assigned under an appropriate contract that **never changes** on record edits.
- Or a guaranteed database snapshot/PIT/read timestamp.
- Or a materialized manifest of IDs at cutoff time.

Even `ingestedAt <= cutoff` requires defining when timestamps are assigned, resolution, clock skew, transaction commit timing, and consistency. An app-generated timestamp is not automatically a cluster-wide snapshot.

### 6.2. Key-pair anchors can be useful

Instead of storing only a timestamp, store the maximum key pair `(maxCreatedAt, maxId)` observed when opening page 1. This blocks new items whose keys exceed that upper bound.

However, a later insert whose key falls **between** two older keys can still enter the result set. Thus a high-water key does not freeze membership against late inserts with smaller keys.

### 6.3. What does high-water help with and what doesn't it?

| Goal | High-water + keyset |
|---|---|
| Keep new items with sort keys above anchor out of old feed | Usually achieved if anchor/key is accurate and immutable |
| Avoid duplicates from head inserts/deletes | Usually achieved with keyset and deterministic ordering |
| Exclude records backfilled after anchor with lower sort keys | **Not guaranteed** |
| Stay unaffected when status/filter fields change | **Not guaranteed** |
| Preserve payload values as of page 1 | **Not guaranteed** |
| Prove an export matches a full-dataset snapshot | **Insufficient** |

A high-water mark is a tool for defining a **time/key boundary**, not a general snapshot mechanism.

## 7. Updating sort fields: causing duplicates and skips even with cursors

This is the most frequently underestimated pitfall when paginating mutable data.

Suppose sorting by `updatedAt DESC, id DESC`:

```text
E5 updatedAt=10:05
E4 updatedAt=10:04   <- Page 1 read up to here
E3 updatedAt=10:03
E2 updatedAt=10:02
E1 updatedAt=10:01
```

Cursor sits at `(10:04, E4)`. E3 has not been read yet.

### 7.1. An unread item is edited and jumps ahead of the cursor

E3 is updated at 10:06:

```text
E3 updatedAt=10:06   <- jumped to top
E5 updatedAt=10:05
E4 updatedAt=10:04   <- cursor
E2 updatedAt=10:02
E1 updatedAt=10:01
```

The next page queries `updatedAt < 10:04`, so **E3 never appears** on subsequent pages. It crossed the boundary before the client reached it.

### 7.2. An already-read item is edited and jumps behind the cursor

If E5 already appeared on page 1 and is edited to have a sort key smaller than `10:04` (e.g., a job adjusting ranking time or lowering priority), it can reappear on later pages, causing **a duplicate**.

With monotonic `updatedAt`, already-read items moving behind the cursor are rarer, yet unread items bumping `updatedAt` can still be skipped. With scores/priorities that move both ways, both risks apply.

### 7.3. Solutions by use case

- **Chronological feeds:** use an immutable sort key, such as fixed creation time, instead of `updatedAt`.
- **Operational lists:** accept real-time updates without promising UI exactly-once traversal; offer a refresh button.
- **Screens needing frozen results:** use snapshots/PIT or materialize an ID list at a point in time.
- **Exports/audits:** use mechanisms guaranteeing consistent snapshots, checkpoints, and change detection per contract.
- **Filters on rapidly changing statuses:** consider locking an ID set or combining change-sync mechanisms instead of trusting pure keyset.

**You cannot patch this simply by adding `id` to the cursor if the primary sort field itself is mutable.** Tie-breakers resolve ties; they do not make the primary sort key immutable.

## 8. Updating filter fields: changing list membership

Suppose a query fetches orders:

```text
status = "PENDING"
ORDER BY createdAt DESC, id DESC
```

Page 1 returns O5, O4. Before fetching page 2:

- O3 transitions from `PENDING` to `PAID`.
- O2 transitions from `PAID` to `PENDING`.
- O1 stays unchanged.

The next page may omit O3 and include O2, depending on O2's key relative to the cursor. Keyset still follows sort order, yet **the eligible membership has changed**.

Choices include:

1. **Live list:** define each page as reading current state, so items may enter or leave as status changes.
2. **Membership snapshot:** freeze the IDs of `PENDING` orders when opening the list.
3. **Versioned state/time-travel:** query state as of a timestamp if the database supports it.
4. **Event log:** if the goal is listing every state transition, query immutable `OrderStatusChanged` events rather than current order rows.

Keyset's "no duplicates from positional shifts" does not equate to "preserving static membership and values for every record."

## 9. Four commitment levels for a paginated API

To avoid vague claims of "stable," pick one of these contracts or define an equivalent policy.

| Level | Goal | Common tools | Limitations |
|---|---|---|---|
| **A — Best-effort live** | Each page reflects current data near query time | Simple offset or cursor | May duplicate/skip when data changes |
| **B — Stable ordering** | Immune to positional shifts from head items | Keyset + unique tie-breaker + immutable sort | Filters/payloads/backfills can still vary |
| **C — Bounded session** | Excludes new data past high-water mark | Keyset + high-water mark | Not a snapshot against late inserts/updates |
| **D — Snapshot-consistent** | Pages represent one data state at a single point in time | Snapshot/PIT, read timestamp, contracted materialized ID set | Resource-heavy; TTL/limits apply; auth still checked |

Not every database supports Level D for multi-minute queries. When unsupported, state a weaker guarantee or move to a batch job producing an immutable result artifact.

### 9.1. Snapshots still require defining scope

Snapshot consistency on **one collection/table/index** does not mean cross-service snapshot consistency. If a page renders orders alongside payment status from another service, reading orders from a snapshot does not freeze payment status automatically.

A "snapshot" may also freeze only the ID set without storing payloads. If payloads are fetched live later, fields may have changed or records may be gone. Specify whether the snapshot freezes **membership, ordering, content, or all three**.

### 9.2. Data snapshots do not replace authorization checks

If a user's permissions are revoked after starting a pagination session, the API must not continue serving sensitive records just because the old snapshot contains them and the cursor is valid. **Authorization must be evaluated against current policy**, or the system must enforce safe revocation rules for active sessions.

## 10. Designing cursor tokens for APIs

APIs should keep continuation tokens **opaque** to clients: clients echo the token verbatim without needing to parse timestamps, IDs, or database paging state.

### 10.1. API interface example

First page:

```http
GET /v1/events?tenantId=t17&limit=3&sort=createdAt_desc
```

Response:

```json
{
  "items": [
    { "id": "E9", "createdAt": "2026-11-14T10:09:00Z" },
    { "id": "E8", "createdAt": "2026-11-14T10:08:00Z" },
    { "id": "E7", "createdAt": "2026-11-14T10:07:00Z" }
  ],
  "nextCursor": "<opaque-token>",
  "hasMore": true
}
```

Next page:

```http
GET /v1/events?tenantId=t17&limit=3&sort=createdAt_desc&cursor=<opaque-token>
```

The client never increments an `offset` or picks `createdAt` itself. The token carries server-verified state.

### 10.2. Server-side cursor payload

Can include:

```json
{
  "cursorVersion": 1,
  "resource": "events",
  "tenantId": "t17",
  "sort": "createdAt_desc_id_desc",
  "filterHash": "hash-of-canonical-filters",
  "pageSize": 3,
  "anchor": {
    "createdAt": "2026-11-14T10:09:00Z",
    "id": "E9"
  },
  "last": {
    "createdAt": "2026-11-14T10:07:00Z",
    "id": "E7"
  },
  "issuedAt": "2026-11-14T10:10:00Z",
  "expiresAt": "2026-11-14T10:25:00Z"
}
```

This is a **logical content template**, not the raw token sent to clients. In real systems, the server encodes/encrypts and **signs or integrity-protects** the token, or stores state server-side behind an unguessable ID.

### 10.3. Why Base64 is not token security

Base64 only **encodes representation**; it provides neither integrity nor confidentiality. If a server trusts client-editable Base64 JSON, a client can:

- Alter `tenantId` to query someone else's data.
- Alter `limit` to send oversized queries.
- Alter `last` to force deep scans.
- Alter filters/sort outside server controls.
- Reuse expired tokens or another user's tokens.

A common pattern:

```text
canonical_payload = serialize_canonical(cursorState)
mac = HMAC_SHA256(secret, canonical_payload)
token = BASE64URL(canonical_payload) + "." + BASE64URL(mac)
```

The server verifies the MAC with constant-time comparison, validates `expiresAt`, resource, tenant, sort, filters, permissions, input size, and token version before building the query. If the cursor holds sensitive data requiring **confidentiality**, not just tamper detection, encrypt it or keep state server-side instead of exposing client-decodable payloads.

**Never use a tenant value from a cursor to override the session's authenticated tenant.** Always cross-check against the active principal/authorization context.

### 10.4. Binding cursors to query and user

A page 2 cursor for `status=PENDING` must not be accepted for `status=PAID`. Options:

- Embed canonicalized filters/sort inside the token.
- Or store a hash and verify it matches the current query.
- Or forbid re-sending filters/sort when a cursor is supplied, using the committed state.

Include implicit filters such as tenant, access permissions, soft-delete guards, and sort settings. For permission-scoped queries, define invalidation rules when roles/permissions change.

### 10.5. Token lifetime

A cursor can become invalid because:

- Its snapshot/PIT closed or expired.
- Schema/index or sort formats changed.
- The token version was retired.
- Retention purged records around the cursor.
- The principal lost access permissions.
- The user left the list open too long.

APIs should return meaningful errors like `INVALID_CURSOR`, `CURSOR_EXPIRED`, or `QUERY_CHANGED` instructing clients to **restart from page 1**, rather than silently falling back to offset or guessing a new position.

## 11. Designing page 1 and next pages with keyset

For a newest-first list, the logic flow:

```mermaid
flowchart TD
    A["Client calls GET /events"] --> B{"Cursor present?"}
    B -->|No| C["Fix filter/sort and optional anchor"]
    B -->|Yes| D["Verify signature, tenant, query, expiration"]
    C --> E["Query via index ORDER BY createdAt DESC, id DESC"]
    D --> F["Add seek predicate after lastKey"]
    F --> E
    E --> G["Fetch pageSize + 1 results"]
    G --> H["Return at most pageSize items"]
    H --> I{"More than pageSize items?"}
    I -->|Yes| J["Build cursor from LAST RETURNED item"]
    I -->|No| K["Omit nextCursor"]
```

### 11.1. Why fetch `pageSize + 1`?

If a request asks for 20 items, the server fetches up to 21 items to determine **whether a next candidate exists**.

- If 21 arrive: return 20, `hasMore=true`.
- If 20 or fewer arrive: no further items exist in **that request's query results**, so no next cursor is needed.
- Build the new cursor from **the 20th returned item**, not the 21st peek-ahead item.

If you build the cursor from the unreturned 21st item, the client will **skip that item** on the next page.

### 11.2. When the backend filters after reading and returns empty pages

Some APIs bound items evaluated before applying filters. They can return:

```json
{
  "items": [],
  "backendContinuationToken": "still-present"
}
```

This does not mean end of data. Keep following the token until enough items are collected per policy or the backend reports completion. However, **cap total requests/bytes/time** per API call to prevent unbounded scans and return continuation state if capped.

Never blindly apply the `pageSize+1` rule to backends with pre-filter pagination semantics without accounting for actual API behavior.

### 11.3. The last page can change over time

`hasMore=false` only means **no more results under the boundary and read state at that moment**. In a live feed, new items can arrive after the user reaches the end. To surface new changes, provide a refresh/new-items endpoint or a subscription/event stream.

## 12. MongoDB example: seek pagination by `createdAt` and `_id`

Suppose collection `events` stores:

```json
{
  "_id": "<ObjectId>",
  "tenantId": "t17",
  "createdAt": "2026-11-14T10:05:00Z",
  "type": "ORDER_CREATED",
  "payload": {
    "orderId": "O-101"
  }
}
```

Assumptions:

- `createdAt` is a BSON Date set by a controlled writer at creation and **never modified**.
- `_id` is unique and deterministically comparable in queries.
- Client requests data by `tenantId`, newest first.
- `type` and `payload` may be updated per app needs, **without affecting sort/filter** in this example.

### 12.1. Index supporting ordering

```javascript
db.events.createIndex({
  tenantId: 1,
  createdAt: -1,
  _id: -1
});
```

This index fits the defined query shape. Measure `explain()`, collection size, tenant skew, and read workload on real data; an index does not make every arbitrary query fast.

### 12.2. First page

```javascript
const pageSize = 3;
const cutoff = new Date();

const firstPage = await db.collection("events")
  .find({
    tenantId: "t17",
    createdAt: { $lte: cutoff }
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(pageSize + 1)
  .toArray();
```

`cutoff` here is an **application-level time high-water mark**, not a MongoDB transaction snapshot. It does not prevent backfills with `createdAt` older than `cutoff` or edits to other fields. Real apps need unified time sources and validation.

### 12.3. Next page

Suppose the last **returned** item has:

```text
lastCreatedAt = 2026-11-14T10:03:00Z
lastId = ObjectId("...")
```

Condition:

```javascript
const nextPage = await db.collection("events")
  .find({
    tenantId: "t17",
    $and: [
      { createdAt: { $lte: cutoff } },
      {
        $or: [
          { createdAt: { $lt: lastCreatedAt } },
          {
            createdAt: lastCreatedAt,
            _id: { $lt: lastId }
          }
        ]
      }
    ]
  })
  .sort({ createdAt: -1, _id: -1 })
  .limit(pageSize + 1)
  .toArray();
```

Another record sharing the same timestamp with a smaller `_id` is still fetched. Never write only `createdAt < lastCreatedAt`, which skips tied records.

### 12.4. Illustrative Node.js function

The snippet below focuses on **the query and pre-signing cursor payload**:

```javascript
import { ObjectId } from "mongodb";

export async function fetchEventPage(
  collection,
  tenantId,
  requestedLimit,
  cursorState = null
) {
  const pageSize = Math.min(
    100,
    Math.max(1, Number(requestedLimit) || 20)
  );

  // cursorState must be passed in only after the server has
  // verified HMAC/signature, permissions, query, and expiration.
  const cutoff = cursorState
    ? new Date(cursorState.cutoff)
    : new Date();

  const filters = [
    { tenantId },
    { createdAt: { $lte: cutoff } }
  ];

  if (cursorState) {
    const lastCreatedAt = new Date(cursorState.last.createdAt);
    const lastId = new ObjectId(cursorState.last.id);

    filters.push({
      $or: [
        { createdAt: { $lt: lastCreatedAt } },
        {
          createdAt: lastCreatedAt,
          _id: { $lt: lastId }
        }
      ]
    });
  }

  const fetched = await collection
    .find({ $and: filters })
    .sort({ createdAt: -1, _id: -1 })
    .limit(pageSize + 1)
    .toArray();

  const hasMore = fetched.length > pageSize;
  const items = fetched.slice(0, pageSize);
  const last = items[items.length - 1];

  const nextCursorState = hasMore && last
    ? {
        cursorVersion: 1,
        tenantId,
        cutoff: cutoff.toISOString(),
        sort: "createdAt_desc_id_desc",
        pageSize,
        last: {
          createdAt: last.createdAt.toISOString(),
          id: last._id.toHexString()
        }
      }
    : null;

  return {
    items,
    hasMore,
    nextCursorState
  };
}
```

**Additions needed before production:**

- Decode and integrity-verify the cursor token, bound to tenant/principal and filter/sort.
- Validate `requestedLimit` is a finite integer within bounds and matches the token; do not rely solely on `Number(...)` coercion.
- Validate dates and ObjectId formats parsed from the token.
- Handle timeouts, rate limits, indexes, and read concerns as required.
- Never return raw documents with sensitive fields; map to an authorized response DTO.
- If a strict snapshot is required, this model is **insufficient**; use a dedicated snapshot/materialization mechanism.
- If data can be backfilled or `createdAt` edited, "stability" is weakened.

### 12.5. Do not confuse ObjectId with a global clock

A MongoDB `ObjectId` embeds a creation timestamp component, yet `_id` should not be treated as a commit timestamp or strict global order across processes/shards. In this example, `_id` serves solely as a **unique tie-breaker** with deterministic comparison.

If the application needs a strict global event order, build a dedicated sequence/ordering source with explicit guarantees rather than inferring order from seemingly increasing ObjectIds.

## 13. DynamoDB: `LastEvaluatedKey` and key-based continuation

Amazon DynamoDB uses items with partition keys and sort keys. A `Query` inside one partition walks along the sort key; the API returns `LastEvaluatedKey` to resume via `ExclusiveStartKey`.

### 13.1. Key design for a tenant's feed

Example:

```text
PK = TENANT#t17
SK = 2026-11-14T10:05:00.000Z#E5

PK = TENANT#t17
SK = 2026-11-14T10:04:00.000Z#E4

PK = TENANT#t17
SK = 2026-11-14T10:03:00.000Z#E3
```

If the timestamp prefix of the sort key is normalized to UTC with fixed width/precision, fixed-format string comparison aligns with chronological order for the designed case. The event ID suffix disambiguates simultaneous events.

Treat SK values as **immutable** when used for pagination navigation. Changing an SK in this key model requires creating a new item and deleting the old item.

### 13.2. Querying and reading the next page

API-style JSON request example:

```json
{
  "TableName": "TenantEvents",
  "KeyConditionExpression": "PK = :pk",
  "ExpressionAttributeValues": {
    ":pk": {
      "S": "TENANT#t17"
    }
  },
  "ScanIndexForward": false,
  "Limit": 50
}
```

If the response includes `LastEvaluatedKey`, the next request passes **that exact key** as `ExclusiveStartKey` while keeping the same query semantics:

```json
{
  "TableName": "TenantEvents",
  "KeyConditionExpression": "PK = :pk",
  "ExpressionAttributeValues": {
    ":pk": {
      "S": "TENANT#t17"
    }
  },
  "ScanIndexForward": false,
  "Limit": 50,
  "ExclusiveStartKey": {
    "PK": { "S": "TENANT#t17" },
    "SK": { "S": "2026-11-14T10:03:00.000Z#E3" }
  }
}
```

This is a **hypothetical key example**, not an actual DynamoDB response. Clients must preserve the exact key structure returned by the API, especially when querying an index.

### 13.3. What `LastEvaluatedKey` does NOT guarantee

- **Not a snapshot:** items can be added/edited/deleted between `Query` calls.
- `LastEvaluatedKey` indicates there is a resumption point; it **does not promise** the next page has items matching filters.
- DynamoDB bounds data evaluated per `Query` page (e.g., 1 MB per API specification), so returned counts may be below `Limit`.
- `FilterExpression` runs after reading/evaluating items per key condition. Thus a response can return **`Items=[]` while `LastEvaluatedKey` is present**.
- A GSI query has different read consistency semantics from a base-table query; never assume strong reads on a GSI.
- `ConsistentRead`, where supported on a read path, **does not create a multi-request snapshot**.

Therefore, loop termination must depend on **the continuation key**, never on "this page had fewer items than `pageSize`."

### 13.4. When filters fall outside the key

Suppose items in a partition are sorted by SK, yet the API filters `status = PENDING`. If status mutates during pagination, membership shifts as in Section 8. If the filter drops most items, the query may read many internal pages before accumulating N results.

Consider:

- Designing important access patterns into keys or suitable indexes.
- Bounding request count/capacity units when scanning under filters.
- Explicitly stating whether membership changes are tolerated.
- Freezing a snapshot/manifest if business rules need a fixed export.

## 14. Cassandra: paging state does not mean snapshot

Cassandra and CQL drivers support pagination via **paging state**. Depending on the API, the driver automatically fetches pages or exposes a token for clients to resume.

Example table designed for intra-partition order:

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id  text,
    bucket_day date,
    created_at timestamp,
    event_id   uuid,
    event_type text,
    payload    text,
    PRIMARY KEY (
        (tenant_id, bucket_day),
        created_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    event_id DESC
);
```

Illustrative query:

```sql
SELECT created_at, event_id, event_type
FROM events_by_tenant_day
WHERE tenant_id = 't17'
  AND bucket_day = '2026-11-14';
```

The driver can read the first page per configured fetch size and use paging state to continue. However:

- Paging state is an **opaque token**; never mutate or guess its contents.
- Tokens bind to the query, parameters, and paging context; protect them if stored/returned by clients.
- Paginating across multiple requests can observe mutated data; **paging state does not mean Cassandra froze an initial snapshot**.
- Per-query consistency levels do not replace multi-page snapshot transactions.
- Partition keys and clustering control order and read scope. Reading across multiple days/buckets also requires tracking position across **multiple partitions**.
- Under TTLs, tombstones, and compaction, observable mutations during traversal must be evaluated under Cassandra's data model.

Never assume a paging state works indefinitely or across different queries/filters. Read your Cassandra version and driver documentation for token serialization and limits.

### 14.1. Querying across multiple time buckets

If a table is partitioned by day and a user wants "the 50 newest events across 30 days":

1. Start with the newest day bucket.
2. Read each partition in clustering order.
3. If a bucket yields fewer than 50, continue to the previous bucket.
4. The application cursor must remember the active bucket, intra-bucket position, and time-range bounds.
5. If reading multiple shards/partitions in parallel, merge them in **deterministic global order**.

A single-partition cursor cannot solve multi-partition merging by itself.

## 15. Redis SCAN and sorted sets: two different needs

### 15.1. `SCAN` iterates keyspace, not a feed snapshot

Redis `SCAN` returns a cursor to walk the keyspace incrementally. Its purpose is **incremental iteration** with specific semantics—not an "each record once in unique order" API.

Key characteristics:

- A full scan can return the same key **multiple times**; clients must deduplicate if needed.
- A single call can return **0 keys** while the cursor is not yet `0`.
- Returned element counts do not always match `COUNT`.
- When keys are added/deleted during a scan, visibility guarantees follow Redis docs, **not a snapshot**.
- In Redis Cluster, scanning the full keyspace requires understanding node/slot scope and client handling.

Therefore, never use `SCAN` for stable UI pagination of posts or orders. It fits background traversal/maintenance tasks that tolerate scan semantics and handle retries/duplicates.

### 15.2. Sorted sets for ordered lists

A Redis sorted set can order members by score. Example:

```text
ZADD feed:t17 1731578700 E5
ZADD feed:t17 1731578640 E4
ZADD feed:t17 1731578580 E3
```

Reading by score range instead of rank offset avoids positional drift when new items are inserted with scores above the cursor.

Design details to address:

- Scores can **collide**; use API-supported member ordering/tie-breaking rules.
- Numeric scores have floating-point precision limits; do not assume arbitrary large timestamps or sequences fit exactly in IEEE 754 doubles.
- If a member's score updates, its position changes.
- If a member is deleted, snapshot membership shifts.
- If payloads live in separate keys, reading the sorted set does not freeze those payloads.
- Redis Cluster and multi-key reads carry hash-slot and transaction constraints.

An **ordered** sorted set does not automatically provide multi-request snapshots. Design key/score/member layouts and read rules deliberately.

## 16. Search engines: `search_after` and Point in Time

Search engines like Elasticsearch/OpenSearch support sort-key cursors such as `search_after`. When an index keeps receiving documents or undergoes refreshes/merges, running the same query across requests can observe shifting index states.

A **Point in Time (PIT)** mechanism, where supported by engine/version, pins pagination requests to **an index view retained for a bounded lifetime**.

Idea:

```text
Open PIT for query scope
Query page 1 with sort fields + unique tie-breaker
Use last hit's sort values as search_after
Query page 2 with same PIT and search_after
...
Close PIT / let it expire
```

Key points:

- `search_after` uses **the last hit's sort values**, not an offset.
- Sorting must be deterministic with an exact tie-breaker.
- PITs have keep-alive lifetimes and incur resource costs to retain segments.
- Cursors and PIT IDs/tokens must be protected and bound to query and permissions.
- Never keep PITs alive indefinitely just because a user leaves a tab open for hours.
- PIT freezes only **the index view within supported scope**; it does not freeze the source DB or authorization service.

For large exports, search/index engines may provide dedicated APIs for efficient scanning. Pick the right API for the job and consult version docs; never use deep offsets merely because they are quick to prototype.

## 17. When truly snapshot-consistent pagination is required

For goals like "export all orders in status `PENDING` at exactly 10:00," high-water + keyset is insufficient if statuses can change or events are backfilled.

Design options:

### 17.1. Database snapshot / read timestamp

If the database supports a consistent snapshot view over the needed scope and duration, pages can read that view. Check:

- Does the snapshot cover a query, transaction, collection, or cluster?
- Can the view span multiple HTTP requests?
- What is the retention window and cost of keeping versions/snapshots?
- What happens on expiration or node restart?
- What isolation and consistency does each read receive?
- Does it protect both filter membership and payloads as required?

Never assume multi-statement transactions support snapshots spanning long-lived HTTP user scroll sessions. Holding transactions open while users browse is expensive or unsupported.

### 17.2. Materializing an ID set at a point in time

A service builds a fixed ID list:

```json
{
  "resultSetId": "RSET-991",
  "createdAt": "2026-11-14T10:00:00Z",
  "filter": {
    "tenantId": "t17",
    "status": "PENDING"
  },
  "orderedIds": ["O5", "O4", "O3", "O2", "O1"]
}
```

Requests page by stepping through the committed ID list.

Benefits:

- ID membership and order can be frozen if the builder reads from an appropriately consistent source.
- No need to hold long read transactions across a UI session.
- Supports resuming, chunking exports, and expiring temporary results via TTL.

Trade-offs:

- Must store a potentially huge list.
- Upfront generation latency before serving page 1.
- If only IDs are frozen and payloads are fetched "live," contents can still change or vanish between pages.
- Must secure `resultSetId`, tenant, auth, retention, and cleanup.
- If **creating the ID set** itself lacked a consistent read, the list is merely static after creation, not a true point-in-time snapshot.

### 17.3. Immutable export artifacts

For reports/audits, generate an annotated export artifact:

```text
exportJobId = EXP-20261114-01
filterSnapshot = {...}
sourceRecoveryPoint = ...
schemaVersion = ...
recordCount = ...
checksum = ...
objectUri = ...
expiration = ...
```

Clients download or page through the completed artifact instead of live-paginating the DB. Define how consistent reads are achieved and how post-export data deletions/revocations affect stored artifacts.

### 17.4. When data is distributed across shards

A single `(lastCreatedAt, lastId)` cursor can serve global queries if the backend supports unified sorting and seeking. If the application queries shards directly, the cursor may need to store:

- Each shard's read position.
- A consistent snapshot/watermark timestamp if required.
- Global sort keys and merge rules.
- Shard routing/topology version when needed.
- Deduplication and failure/retry state.

You cannot simply concatenate page 1 from each shard and bump a shared offset without verifying ordering and state. For exact/complete coverage, consider checkpointed CDC streams or snapshot exports instead of UI paging.

## 18. UI pagination differs from background data traversal

A user-facing feed API and a billing/sync scan job usually need different contracts.

### 18.1. UI feed

Goals:

- Fast, bounded requests.
- Explainable ordering.
- No duplicates from new inserts at the head.
- Refreshable to see new content.
- Short-lived cursors.

Keyset + immutable sort key is usually ideal if snapshot membership is not required.

### 18.2. Batch export

Goals:

- Capture the **complete** matching record set.
- Resumable after failures.
- Verifiable checksums/counts and audit trail.
- No missed records due to filter/sort updates.
- Compliant with access and retention policies.

Typically requires snapshots/materialization or explicit checkpointed scans/change capture. A live keyset cursor does not prove completeness.

### 18.3. CDC/event consumption

If the goal is "process every change since last run," do not merely scan the live table by `updatedAt` because:

- Records can be deleted before the worker arrives.
- Timestamps can collide or differ from global commit order.
- A record edited multiple times between scans retains only its final state.
- Network errors can occur after side effects run.

CDC/change streams/event logs with resume tokens/checkpoints and idempotent consumers fit better when supported with sufficient retention. **A CDC resume token is not a UI pagination cursor**; it references a change stream, not a position in a live sorted list.

## 19. Total counts, page counts, and `hasMore`

### 19.1. Totals may not match

When page 1 returns:

```json
{
  "total": 501,
  "items": ["..."]
}
```

by page 5, 20 new records may have arrived and 13 deleted. `total=501` was an earlier point-in-time figure, not an ironclad guarantee that 501 items remain.

If the product must show a total:

- Label it `totalAtQueryTime` with a measurement timestamp.
- Show an **estimate** clearly labeled as approximate.
- Drop exact totals and expose only `hasMore`.
- Use snapshots/materialized results if totals must align exactly with pages.

### 19.2. `hasMore` does not guarantee every future page has data

On live data, even when extra candidates exist right now, they may be deleted or filtered out before the client requests the next page. Empty pages after a cursor can occur; APIs should handle them cleanly without trapping UIs in infinite loops.

### 19.3. Page size and rate limits

Cursors can be abused to request huge page sizes. Enforce:

- Minimum/maximum `pageSize` bounds.
- Response byte limits and query timeouts.
- Maximum backend scan iterations when gathering filtered results.
- Per-tenant/user rate limits.
- Index/query tuning if pages grow heavy.
- Token expiration and snapshot/PIT cleanup.

## 20. Reverse queries and the "Previous Page" button

Keyset steps forward naturally, while "go back to previous page" has two implementations:

1. **Client-side cache/history:** retain visited pages and prior cursors so going back needs no new query.
2. **Bidirectional seek:** the server issues a reverse cursor using the current page's first key; the query flips predicates and sort direction appropriately, then reverses the returned slice.

For instance, on a descending list, fetching items **before** a key requires greater-than conditions, querying ASC to grab the nearest items, then reversing back to DESC before returning.

Never blindly flip `<` to `>` while leaving all other parameters untouched without checking boundary logic. On mutating data, a live "previous page" query may not match the exact old page the user saw. UI history caching usually delivers a more predictable UX.

## 21. Testing pagination while data mutates

Sequential tests on an immutable dataset only verify basic slicing. To prove the contract, actively interleave inserts, updates, and deletes.

### 21.1. Scenario matrix

| Scenario | With offset | With keyset + immutable sort | With properly scoped snapshot |
|---|---|---|---|
| New insert at head after page 1 | Can duplicate items | Usually avoids duplicates via key boundary | Absent from snapshot |
| Delete item at head after page 1 | Can skip items | Usually does not shift boundary | Still in snapshot if view preserves content |
| Multiple items sharing timestamp | May reorder without tie-breaker | Stable with ID tie-breaker | Still needs deterministic order |
| Payload update not touching filter/sort | Can observe new values | Can observe new values | Reads snapshot values |
| Sort-key update | Can duplicate/skip | Can still duplicate/skip | Snapshot sort unchanged |
| Filter membership update | Can enter/leave set | Can still enter/leave set | Snapshot membership frozen |
| Late backfill with old timestamp | Can land mid-list | Can appear on later page | Absent if inserted after snapshot |
| Delete / permission revocation | Risk of showing stale data | Must check auth | Must check current auth |
| Tampered cursor token | N/A | Must reject | Must reject |
| Expired cursor | N/A | Must follow policy | Must close/expire view |

"Usually" in the table is not a guarantee unless the other design conditions are also met.

### 21.2. A concrete test case

Create dataset:

```text
A(10:05, id=5)
B(10:04, id=4)
C(10:03, id=3)
D(10:02, id=2)
E(10:01, id=1)
```

Execute:

1. Fetch page 1 with `pageSize = 2`, receive A and B.
2. Insert X(10:06, id=6).
3. Fetch page 2.
4. Delete A.
5. Fetch page 3.
6. Compare returned ID sequence and cursor boundaries.

With keyset on immutable `createdAt DESC, id DESC`, page 2 yields C, D and page 3 yields E assuming remaining items do not change filter or sort keys. X does not intrude into the ongoing scroll because the query asks for keys smaller than B. This scenario demonstrates stability under inserts/deletes **ahead** of the boundary.

### 21.3. Testing sort and filter updates separately

Also test:

- After page 1, update C's `updatedAt` to exceed A's.
- After page 1, lower A's sort score below B's.
- After page 1, change D's status from ineligible to eligible.
- Submit a cursor created for `status=PENDING` on a `status=PAID` request.
- Create 100 records sharing identical timestamps with distinct tie-breakers.

The goal is not forcing keyset to behave like a snapshot, but verifying **behavior matches the published contract**.

### 21.4. Security and error tests

- Flipping one byte in a cursor must be rejected.
- Tenant T17's cursor must fail for tenant T21.
- Expired cursors must return a clear error.
- Cursors used after sort/index/schema changes must follow the version policy.
- Clients must not be able to raise `limit` above quota by editing tokens.
- If a user's permissions are revoked, old cursors must not grant access to restricted data.
- Requests timing out over the network can resume safely without guessing offsets.
- Opaque backend paging state tokens must be query-bound and protected from exposure/tampering.
- Empty pages with backend continuation must not prematurely report "end of data."

### 21.5. Measuring performance on large datasets

Useful metrics:

- p50/p95/p99 latency for first page, middle pages, and deep cursors.
- Items evaluated by backend to return N items.
- Read I/O, consumed capacity, shards touched.
- Internal round-trips when filters are sparse.
- Cursor/snapshot size and lifetime.
- Cursors rejected as expired or query-mismatched.
- Duplicate/skip rates verifiable via snapshot/manifest tests.
- User refresh frequency driven by live data churn.
- CPU/IO and memory consumed by PIT/snapshots or result materialization.

Never claim "cursor is faster than offset" for every query without checking indexes, key distribution, and real query depth.

## 22. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sorting by timestamp without unique tie-breaker | Skips tied items, non-deterministic order | Sort by `(timestamp, uniqueId)` |
| Using offset for continuously inserted feeds | Duplicates or skips on positional shifts | Keyset for forward scrolling |
| Cursor containing only timestamp | Drops records sharing timestamp | Include all sort keys in cursor |
| Assuming keyset equals snapshot | Misses/duplicates on sort/filter edits or backfills | Pick right contract or use snapshot/PIT |
| Using `updatedAt` for feeds needing stability | Items jump across boundaries | Immutable key or snapshot |
| Adding `createdAt <= now` and calling it a snapshot | Late inserts with old timestamps still enter | Use commit watermark/snapshot if needed |
| Reusing cursor after changing filters | Meaningless pages | Bind token to canonical query |
| Unsigned Base64 JSON cursors | Client alters tenant/limit/position | HMAC/signature or server-side state |
| Building cursor from `pageSize+1` item | Skips an unreturned item | Build cursor from **last returned** item |
| Treating empty page as end despite continuation | Misses filtered matches later | Honor backend continuation token |
| Treating `LastEvaluatedKey` as a snapshot | Sees mutations over time | Understand semantics and snapshot when needed |
| Using Redis `SCAN` for stable UI pagination | Duplicate/missing keys, unordered | Use indexed/sorted structures |
| Keeping transactions open across UI scroll sessions | High resource cost, timeouts/locks | Materialize or short-lived snapshot TTL |
| Counting total separately and promising exact pages | Total and content diverge | Attach timestamp or omit exact total |
| Skipping auth checks on resume | Leaks data after permission revocation | Re-check current permissions |
| Using ObjectId as a global commit clock | Wrong business ordering | Use explicit timestamp/sequence contracts |
| Reusing old cursors after index/schema changes | Wrong order or invalid tokens | Cursor versioning and invalidation policy |
| Expecting exactly-once from batch jobs scanning live data | Misses deleted/updated records | Snapshots/CDC and idempotent processing |

## 23. Practice exercises

### Exercise 1 — Offset bug under inserts

Initial list:

```text
E5, E4, E3, E2, E1
```

Page size = 2, page 1 = [E5, E4]. Then E6 is inserted at the head.

**Task:** determine page 2 for `OFFSET 2 LIMIT 2` and explain the bug. Then write the keyset condition for `createdAt DESC, id DESC`.

**Hint:** offset returns [E4, E3], duplicating E4. Keyset uses E4's key pair and fetches pairs smaller than it.

### Exercise 2 — Tied timestamps

A collection has:

```text
P3: createdAt=10:00, id=3
P2: createdAt=10:00, id=2
P1: createdAt=10:00, id=1
```

Page 1 returns P3, page size = 1.

**Question:** if the cursor holds only `createdAt=10:00`, what breaks on page 2? Write the predicate to return P2.

**Hint:** must store (`10:00`, `3`); page 2 filters lower timestamps **or equal timestamp with ID smaller than 3**.

### Exercise 3 — Mutating sort key

A feed sorts by `updatedAt DESC`; page 1 returns A and B. Unread C is updated and gets an `updatedAt` newer than A.

**Task:** describe what happens to C when page 2 uses a cursor after B. Propose two solutions with different guarantee levels.

**Hint:** C can be skipped because it jumped ahead of the cursor. If UX only needs a creation timeline, switch to immutable `createdAt`; if a frozen set is required, use snapshots/materialized results.

### Exercise 4 — High-water and backfill

A client opens the feed at 10:05 with `createdAt <= 10:05`. At 10:06, a worker imports a new record carrying `createdAt = 09:30`.

**Question:** can the new record appear on a later page? Why does a cutoff alone not create a snapshot?

**Hint:** yes, because it satisfies the cutoff and may sit after the cursor. For frozen membership, use contracted read snapshots/commit watermarks or an ID list materialized from a consistent source.

### Exercise 5 — DynamoDB empty page

A DynamoDB `Query` has `Limit = 50` and filter `status = PENDING`. Backend returns `Items = []` with non-empty `LastEvaluatedKey`.

**Task:** explain why this is not the end. Design how the API collects up to 20 valid items while bounding cost.

**Hint:** `Limit`/data bounds apply before filtering; resume with `ExclusiveStartKey`, stopping once enough items arrive, no token remains, or request/byte/time budgets hit. If stopped early by budget, return continuation for the client to resume.

### Exercise 6 — Cursor security

A cursor contains `tenantId`, `status`, `lastId`, and `pageSize`, Base64-encoded without a signature.

**Question:** what can an attacker do? How must token and request be secured?

**Hint:** never trust client-controlled payloads. Use HMAC/signatures or server-side state, bind to principal/tenant/filter/sort, and check expiry, size, and current permissions. Encrypt payload if confidentiality is needed; Base64 is not encryption.

### Exercise 7 — Designing a consistent export

A system must export all `status=PAID` orders as of 12:00. During export, users can create, edit, and cancel orders.

**Task:** why is `createdAt` keyset insufficient? Propose a snapshot/PIT or materialization mechanism and verification steps.

**Hint:** status/payloads can change; keyset only anchors ordering boundaries. Use a properly scoped snapshot source, freeze membership/content per contract, verify counts/checksums, and manage artifact permissions/retention.

### Exercise 8 — UI vs background jobs

One collection must support:

- An infinite-scroll user feed.
- A job recomputing stats for **every record that ever changed**.
- Exporting 10 million records with a frozen result set.

**Task:** choose between live keyset, change stream/CDC, and snapshot/materialized export for each purpose. Explain trade-offs in latency, completeness, retries, and cost.

**Hint:** feed prioritizes UX and small requests; change tracking needs checkpointed/idempotent event logs; export needs frozen result sets or verifiable snapshot mechanisms.

## 24. Reusable pagination design checklist

When creating a NoSQL paginated endpoint, decide in order:

1. **Define the contract:** "live feed," "no duplicates from head inserts," or "snapshot at time X"?
2. **List mutation paths:** new inserts, deletes, sort-key updates, filter updates, backfills, TTLs.
3. **Choose the sort key:** prefer immutable keys unless dynamic ranking is required.
4. **Add a unique tie-breaker:** enforce total order across all items, including tied timestamps.
5. **Select pagination mode:** keyset/seek for ordered scrolling; offset only when trade-offs are acceptable.
6. **Define freeze boundaries:** do you need high-water, snapshot/PIT, read timestamps, or result materialization?
7. **Design access paths:** partitions/shards/indexes/compound keys supporting filters, sorts, and seeks.
8. **Design tokens:** signed or server-stored state, versioning, expiry, query binding, tenant, and authorization.
9. **Write post-cursor predicates:** match sort directions and handle ties; never skip unreturned items.
10. **Understand backend continuation:** data boundaries, filters, empty pages, opaque tokens, 1 MB/page or product caps.
11. **Set page sizes and read budgets:** limits, timeouts, rate limits, scan fan-out.
12. **Test concurrency:** inserts, updates, deletes, and permission changes between pages.
13. **Design refresh UX:** handle new items, expired cursors, and changed lists.
14. **Measure and observe:** latency, items evaluated, cursor errors, empty-page rates, snapshot resources.
15. **Update contracts on schema/index changes:** never silently apply old cursors to new sort rules.

## 25. Product-specific references

When implementing, verify against the exact **database version, driver, and read mode** in use:

- [MongoDB Manual](https://www.mongodb.com/docs/manual/) — sort, compound indexes, `find`, `skip`, `limit`, read concern, and query semantics.
- [MongoDB Node.js Driver](https://www.mongodb.com/docs/drivers/node/current/) — cursors, `ObjectId`, queries, and serialization.
- [Amazon DynamoDB Developer Guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html) — `LastEvaluatedKey`, `ExclusiveStartKey`, `Limit`, `FilterExpression`, and Query pagination.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL clustering, partition keys, pagination, and consistency.
- [DataStax Java Driver Manual](https://docs.datastax.com/en/developer/java-driver/latest/) — CQL paging state, fetch size, and version-specific driver semantics.
- [Redis Documentation](https://redis.io/docs/latest/) — `SCAN`, sorted sets, keyspace iteration, and clustering.
- [Elasticsearch Reference](https://www.elastic.co/guide/en/elasticsearch/reference/current/paginate-search-results.html) — `search_after`, Point in Time, and search result pagination.
- [OpenSearch Documentation](https://docs.opensearch.org/latest/search-plugins/searching-data/paginate/) — pagination, `search_after`, PIT, and corresponding limits.

These resources explain each system's capabilities and boundaries. Never assume a "cursor" in DynamoDB, Cassandra, Redis, and search engines carries identical promises about snapshots, ordering, or resumption after data mutations.

## 26. Conclusion

**Stable pagination begins by defining what "stable" means to users and the business.** Offset remembers only numeric positions in a live list, easily causing duplicates or skips when items arrive or disappear. Keyset/seek pagination remembers **the sort keys of the last returned record**, working especially well when ordering uses a unique tie-breaker and an immutable sort key.

Still, keyset does not lock a snapshot on its own. When sort/filter fields change, records are backfilled, or data spans shards, a plain cursor can still observe shifting result sets. High-water marks bound key ranges; snapshots/PIT or materialized ID sets are needed for stronger guarantees when built from a properly scoped consistent source.

For every API, ask: **"After page 1 is returned, if someone else inserts, edits, or deletes data, which items must still appear exactly once, which may change, and what mechanism actually enforces that?"** Answering clearly produces pagination that is explainable, efficient, and dependable in continuously active NoSQL systems.
