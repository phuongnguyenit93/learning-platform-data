# Multi-Page Consistency and the Risks of Skipped or Duplicate Records

## 1. A List Can Mutate While the Client Is Reading It

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. For list APIs, the contract specifies not just `GET`, filters, sorting, and page size; it must also describe **what happens if data mutates while a consumer traverses from page 1 to the last page**.

Suppose an accounting service pages through orders for reconciliation:

~~~http
GET /v1/orders?status=paid&limit=2&offset=0 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The system returns the first two records, then the client requests the next page. Between those two requests, users may create new orders, cancel orders, edit timestamps, or change payment statuses. Result: **page 2 is no longer the continuation of the exact list page 1 observed**.

Common consequences:

- **Duplicate records:** the same ID appears on two pages; consumers import or process it twice.
- **Skipped records:** an ID belonging to the target set appears on no page at all.
- **Inconsistent reads:** fields or filter memberships reflect different points in time.
- **Unbounded traversal:** continuously arriving records keep extending or shifting the scan.
- **Inconsistent counts:** `totalCount` read on page 1 no longer matches the rows observed by the final page.

**Core message:** Pagination solves **chunking results into small pieces**. It **does not automatically guarantee** traversing a consistent dataset cleanly. Achieving guarantees requires selecting the right sorting, cursors, consistency level, and recovery mechanisms.

### Questions the Contract Must Answer

1. **As of what instant** is the target dataset defined: start time, live current state, or a pinned version?
2. Is **ordering** deterministic and able to distinguish two records sharing identical sort keys?
3. Does the **cursor** mark a sorted position or merely disguise an offset?
4. Can **inserts, deletes, or updates** between requests appear, vanish, or repeat?
5. How do **clients detect and handle** omissions or duplicates, especially when items trigger side effects?
6. Does the API need **snapshot consistency**, or are best-effort live results acceptable for lower latency and cost?

## 2. Three Types of Consistency to Distinguish

In practice, the word "consistency" often blurs three distinct concepts:

| Type | Core Question | Example |
| --- | --- | --- |
| **Deterministic order** | Given static data, do records have an unambiguous order? | `ORDER BY created_at DESC, id DESC` |
| **Traversal stability** | Do mutations ahead of the read position shift subsequent pages into duplicates/skips? | Keyset cursor anchored on last read keys |
| **Snapshot consistency** | Do all pages reflect the exact same version/record set as of one logical instant? | Reading from a maintained snapshot/point-in-time view |

**Deterministic order alone does not yield snapshot consistency.** Keyset resists offset drift in some scenarios, yet does not freeze data. True snapshots require storage/read mechanisms capable of re-querying a fixed data version.

### 2.1. Common Commitment Levels

| API Policy | Valid Commitment | Trade-Offs |
| --- | --- | --- |
| **Live pagination / best effort** | Each page reflects the query at the time that page is served | Simple, fresh data; prone to duplicates/skips under mutations |
| **Keyset over immutable keys** | Traverses a stable identity order; mutations ahead of cursor rarely shift positions | Efficient, though filter sets and non-key fields can mutate |
| **Snapshot pagination** | Pages access the exact same dataset/version as of a committed logical instant | Requires snapshot tokens, versioning, TTLs, or extra resources |
| **Fixed export/job** | Materializes a durable output file downloaded in chunks | Storage/processing cost and upfront preparation time |
| **Incremental sync / change feed** | Tracks changes since a checkpoint, including deletes when needed | Needs event/version/tombstone tracking and deduplication |

**Choice must follow consumer needs:** a UI list can tolerate live results, whereas transaction reconciliation or audit exports demand stricter set definitions.

## 3. Offset Pagination and Page Drift

**Offset pagination** uses `limit` and `offset` (or `page`):

~~~http
GET /v1/orders?sort=-createdAt&limit=2&offset=0 HTTP/1.1
~~~

~~~http
GET /v1/orders?sort=-createdAt&limit=2&offset=2 HTTP/1.1
~~~

In a relational query, the logic is:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 2;
~~~

Offset merely says **skip the first N rows of the current query result**. It **does not mean "continue after record B that I read on the previous page."**

### 3.1. Duplicate Records When Inserting at the Top

Initial order:

~~~text
Time T1:
Position:   0   1   2   3   4   5
Record:     A   B   C   D   E   F

Page 1: limit=2, offset=0
Client receives: [A, B]
~~~

Before page 2, a new order X arrives at the top:

~~~text
Time T2:
Position:   0   1   2   3   4   5   6
Record:     X   A   B   C   D   E   F

Page 2: limit=2, offset=2
Client receives: [B, C]
~~~

**B is duplicated:** page 1 contained B, and page 2 contains B again. Both queries executed `OFFSET` and `ORDER BY` accurately; the bug is the **consumer's assumption that offset points to the same place after mutations**.

### 3.2. Skipped Records When Deleting at the Top

From the same initial list:

~~~text
Time T1:
A   B   C   D   E   F
Page 1 -> [A, B]

Between pages, A is deleted.

Time T2:
B   C   D   E   F
Page 2: offset=2 -> [D, E]
~~~

**C is skipped:** originally C followed B, yet when A vanished, C shifted up to offset 1. Page 2 skips the first two rows of the new list, skipping right over C.

### 3.3. Changing Filter Membership Alone Shifts Pages

No physical insert or delete is even needed. Filtering `status=paid`, an order shifting `pending → paid` **enters the list**; one shifting `paid → refunded` **leaves the list**. With offset, page positions shift just like inserts and deletes.

### 3.4. Why `totalCount` Cannot Fix This

Even if page 1 returns:

~~~json
{"totalCount":6,"items":[{"id":"A"},{"id":"B"}]}
~~~

the next page may execute when the total has become 5 or 7. A total number **does not lock set membership**. A client reading 6 items with one duplicated ID and one skipped ID passes naive length checks while holding corrupt data.

### 3.5. Where Offset Still Fits

Offset works well for:

- Small or infrequently changing UI tables.
- Users wanting to jump directly to an arbitrary page number.
- Fixed datasets or queries backed by guaranteed snapshots.
- Internal reports not requiring strict per-ID completeness guarantees.

On large tables, deep `OFFSET` consumes resources skipping preceding rows depending on DB, indexes, and plans; benchmark in practice.

**Never use offset by default for full-sync pipelines requiring minimal skips/duplicates over continuously mutating data.**

## 4. Deterministic Ordering: Foundation of Every Strategy

Before discussing cursors, define a **total order**: every pair of distinct records in the set must have a well-defined relative position.

### 4.1. Timestamp Sorting Alone Is Insufficient

Example:

~~~sql
ORDER BY created_at DESC
~~~

Two orders can share `created_at` when created in the same millisecond or at coarse timestamp resolution. Databases need not return tied rows in identical order across calls. Pages can duplicate or skip **even on completely static data** when page boundaries split a tied group.

Add a **unique, stable secondary key**:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

When `id` is unique, `(created_at, id)` uniquely orders every row in the set.

### 4.2. Define Sort Direction, Null Handling, and Tie-Breakers

Contracts must specify:

| Element | Example | Why It Matters |
| --- | --- | --- |
| Primary key | `createdAt` | Defines business sort purpose |
| Direction | `DESC` | Cursors compare in matching direction |
| Tie-breaker | `id DESC` | Distinguishes rows sharing `createdAt` |
| Null handling | Disallow null `createdAt` or define explicit rule | Null placement differs across backends |
| Collation | String comparison rules if sorting by name | Locale/case alters order |
| Stability | `createdAt` and `id` stay immutable on update | Moving keys shift traversed positions |

**Stable sorting must execute on the server**, never relying on "the client can sort each page." Clients lack visibility across the entire set and cannot repair misordered page slices.

### 4.3. Sorting by Mutable Fields Carries Special Risk

`updatedAt DESC` helps show recently edited items. Yet mid-traversal, an edited item **jumps to the top**, shifting sort positions. Even keyset cursors cannot guarantee zero omissions when using **mutable sort keys**.

For synchronization, use a **change feed** or snapshot; for UIs, approximate live views with manual refresh usually suffice.

## 5. Keyset/Cursor Pagination: Continuing Past Keys, Not Offsets

**Keyset pagination** (seek pagination) uses the sort keys of the last read item as the boundary for the next page.

Descending order example:

~~~text
A(10:05, ID=9)
B(10:04, ID=8)
C(10:03, ID=7)
D(10:02, ID=6)
E(10:01, ID=5)
~~~

Page 1 returns A, B. Cursor anchors on **B's keys**. Page 2 fetches records with keys **smaller than B's** in that order, returning C, D.

### 5.1. Illustrative SQL

Page 1:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'paid'
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

Next page using previous page's last keys:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'paid'
  AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

This comparison matches **descending sort on both timestamp and ID**. For ascending sorts, null ordering, mixed directions, or complex collations, adapt the predicate—never copy blindly.

`page_size_plus_one` asks for **limit + 1** rows to check whether items follow this page, returning at most `limit` items. With page size 2, query 3 rows; if 3 return, emit 2 and report **at least one trailing row existed at query time**.

### 5.2. API Response with Opaque Cursor

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-cursor-token",
    "hasMore": true
  }
}
~~~

Client continues:

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2&cursor=opaque-cursor-token HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

`nextCursor` is an **opaque string whose internal format is unpublished**. Clients send the exact server-issued token back with proper URL encoding, never inferring timestamps or editing IDs inside.

**Cursors do not have to be Base64 of the last key.** Servers can sign, encrypt, or store server-side state. What must be published are **usage, lifetime, scope, and errors**.

## 6. What Keyset Prevents—and What It Does Not

### 6.1. Insert Ahead of Traversed Position

Initially:

~~~text
DESC order: [A, B, C, D, E]
Page 1: [A, B]
Cursor: after B
~~~

If X is inserted **before B**:

~~~text
New list: [X, A, B, C, D, E]
Next query after B: [C, D]
~~~

**B does not duplicate** from offset shifting—a clear advantage over offset.

Yet new X **does not appear** in this downward traversal past B. That is:

- **Expected** if the goal is reading records preceding start time.
- **Unsuitable** if the client expects to see every new order created during traversal.

Capturing all new changes requires **incremental sync / change feeds** or checkpointed sweeps, not keyset alone.

### 6.2. Delete Ahead of Traversed Position

If A is deleted after page 1 returns `[A, B]`, keyset still seeks **after B**. C remains after B and is not skipped **just because A vanished**. Cursors are unaffected by position shifts in the updated list.

Of course, if C itself is deleted before page 2 runs, live page 2 cannot return C. Keyset **cannot resurrect deleted rows**.

### 6.3. Mutating Sort Keys Causes Duplicates or Skips

Suppose sorting by `updatedAt DESC`:

~~~text
Page 1: [A(updated=10:00), B(updated=09:00)]
Cursor = 09:00 / B
Expected next page: C(08:00), D(07:00)
~~~

Before page 2, C updates to `11:00` and jumps **ahead of the cursor**:

~~~text
New order: C(11:00), A(10:00), B(09:00), D(07:00)
Query after B -> [D, ...]
~~~

**C is skipped** during traversal without any deletion. Conversely, a previously read record updated to move past the cursor can appear **a second time**.

**Keyset does not create a snapshot.** It enforces an ordering boundary; if sort keys move, records cross that boundary.

### 6.4. Mutating Filter Criteria

Filtering `status=paid`, a `pending` order transitioning to `paid` **after the client already passed its key position** may never appear. An order leaving `paid` disappears from later pages.

Even with immutable `createdAt`, **membership mutates** as filter attributes change. Keyset resists offset drift, not membership drift.

### 6.5. Indexes and Unique Tie-Breakers

Keyset performs well with indexes aligned to **tenant/filter + sort keys**, though always verify execution plans. If `created_at` is non-unique and cursors store only timestamps, tied rows can be skipped. Cursors must capture **sufficient unique keys**, such as `(created_at, id)`.

## 7. Snapshot Pagination: Every Page Reads One Logical Version

When business rules require traversing an exact set at time T, a **snapshot consistency contract** fits better.

Example:

> Every page in a traversal session shares a snapshot established when reading page 1. Records inserted, updated, or deleted after the snapshot do not alter the result set or representations for that session across committed fields.

### 7.1. Interaction Sequence

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant A as Orders API
    participant S as Snapshot Store
    C->>A: GET /orders?limit=2&consistency=snapshot
    A->>S: Create/open snapshot at T0
    S-->>A: snapshotId = S-91
    A-->>C: items[A,B], nextCursor K1, snapshotId S-91
    Note over C: Live data may continue changing
    C->>A: GET /orders?cursor=K1
    A->>S: Read snapshot S-91 after key B
    S-->>A: items[C,D]
    A-->>C: items[C,D], nextCursor K2
    C->>A: GET /orders?cursor=K2
    A->>S: Read snapshot S-91 after key D
    S-->>A: items[E,F]
    A-->>C: items[E,F], nextCursor=null
~~~

Snapshots can be backed by:

- **MVCC / time-travel / `AS OF`** features when supported by the store.
- A **point-in-time search context** managed by the search engine within a TTL.
- **Materialized results** persisting the ID list and/or rows for subsequent pages.
- An **export job** producing a fixed file or dataset downloaded in chunks.

**Never keep a database transaction open across multiple user HTTP requests by default.** That holds locks/row versions, exhausts connections, and ties up resources. Snapshots need explicit TTLs, retention, and cleanup policies.

### 7.2. Timestamp Cutoff Alone Is Rarely Enough

A naive filter:

~~~sql
WHERE created_at <= :snapshot_time
~~~

excludes records **created after T0**, yet **cannot restore** pre-mutation or pre-deletion state from T0. If an order changes `status` or is hard-deleted afterward, live queries still diverge.

**True snapshots** require **version history**, point-in-time reads, or physically materialized snapshots. A query param named `snapshotTime` **is no proof** of snapshot consistency.

### 7.3. Snapshots Need Lifetimes

Holding snapshots long-term consumes storage, row versions, search contexts, RAM, and GC effort. Publish:

| Rule | Illustrative Example |
| --- | --- |
| Lifetime | Snapshot valid 15 minutes from creation |
| Renewal | No renewal, or bounded renewal per policy |
| Final page | `nextCursor: null`; snapshot may release immediately |
| Expiration | `SNAPSHOT_EXPIRED` error with restart guidance |
| Filter/sort change | Reject old snapshot cursors on modified queries |
| Access control | Check tenant/scope on every page, never rely solely on tokens |
| Resource caps | Max active snapshots per user/tenant and quotas |

Figures like "15 minutes" are **hypothetical**; tune to SLAs, retention, and real traversal durations.

### 7.4. Do Snapshots Bypass Authorization?

No. Freezing data does not mean freezing read permissions forever. If caller access is revoked mid-traversal, enforce a safe policy: **re-check current permissions on every request** and never leak unauthorized records. When permission changes prevent keeping the snapshot intact per contract, **reject/abort the session** rather than leaking data.

### 7.5. Cross-Service Snapshots Are Harder Than Single-DB Snapshots

If the Order API composes data from Order DB, Payment Service, and Shipment Service, each observes mutations at different times. A snapshot in Order DB **does not guarantee** composite representations reflect one global instant across all three.

When end-to-end consistency is mandatory:

- Use an architecture supporting **global consistent reads** if available.
- Materialize a snapshot/export capturing all required reporting fields.
- Or explicitly publish that **order IDs and ordering are snapshotted**, whereas `paymentStatus`/`shipmentStatus` are live fields.

**Commitment scope must be explicit:** fixed ID set, fixed order, full representation, or multi-source join?

## 8. Designing Opaque Cursors Carrying Enough Contract State

A cursor typically carries or references traversal context:

~~~text
Cursor context (internal illustration):
  version: 2
  tenantId: tenant-81
  subject/scope binding: caller policy
  queryFingerprint: hash(filter + sort + projection)
  sortKeys: [lastCreatedAt, lastId]
  snapshotId: S-91 (if snapshot used)
  issuedAt: ...
  expiresAt: ...
  integrityProof: signature/MAC
~~~

This is an **internal data model**, not a mandatory token structure. APIs can use an opaque ID pointing to server-side state instead of embedding fields.

### 8.1. Why Bind Cursors to Filters and Sort?

Page 1:

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=50 HTTP/1.1
~~~

Page 2 edited by client:

~~~http
GET /v1/orders?status=cancelled&sort=-createdAt&limit=50&cursor=K1 HTTP/1.1
~~~

Applying `K1` generated from `paid` onto `cancelled` corrupts boundaries and expectations. The server should **reject incompatible cursors** or bind full query context into tokens so clients cannot mutate queries mid-flight.

Likewise, flipping `sort=-createdAt` to `sort=createdAt` reverses "after cursor." Changing `limit` may be allowed within bounds if documented; never leave it ambiguous.

### 8.2. Cursors Must Resist Tampering and Data Leakage

If tokens carry tenant IDs, timestamps, or record IDs, **Base64 is not security encryption**. Sign/protect integrity, and encrypt or use random stateful tokens when contents are sensitive.

Never:

- Treat a valid cursor as proof the caller may read every item inside.
- Let clients edit `tenantId` or sort keys to read another tenant's data.
- Put API keys, access tokens, or PII into URLs/cursors that hit logs.
- Log raw cursors in public telemetry if they grant capabilities or carry sensitive metadata.

### 8.3. Cursor Versioning and Expiration

Define:

- Do older cursors remain valid across backend deployments?
- Which status/error code returns when a token expires?
- Can clients **restart** or **resume from a separate checkpoint**?
- Can a GET page cursor be reused twice on retry?
- Are snapshot lifetimes/rates bounded to avoid indefinite resource retention?

Never declare tokens "never expire" unless the backend can preserve legacy schemas and indexes forever.

## 9. HTTP Responses and Pagination Errors

### 9.1. Consistent Response Example

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page": {
    "nextCursor":"opaque-cursor-token",
    "hasMore":true,
    "consistency":"live"
  }
}
~~~

`consistency` here is an **API-defined domain field**, not mandatory HTTP metadata. Snapshot modes can add `snapshotId`/`asOf` or bind them inside the cursor.

### 9.2. Common Errors

| Case | Suitable Response | What Clients Need to Know |
| --- | --- | --- |
| Invalid or over-max `limit` | **400** or **422** per contract | Valid bounds and how to fix |
| Malformed / bad-signature cursor | **400 Bad Request** | Stop reusing that token |
| Cursor mismatches filter/sort | **400/422** per contract | Match original context or restart |
| Snapshot expired | **410 Gone** for ended session, or another clear code | Cannot continue same snapshot |
| Missing permissions | **401/403**, or **404** per non-disclosure policy | Never cross tenant boundaries |
| Quota exceeded | **429 Too Many Requests** | Bounded retry; honor `Retry-After` if present |
| Temporary service/store outage | **503 Service Unavailable** or equivalent | Safe GET retry within deadline |
| Backend upgrade broke legacy cursor | Clear version/cursor error code | Migration policy or start fresh traversal |

Choices among `400`/`410`/`422` are **design options**; HTTP mandates no single status for all broken or expired cursors.

### 9.3. Illustrative Problem Details

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/pagination-snapshot-expired",
  "title":"Pagination snapshot expired",
  "status":410,
  "code":"SNAPSHOT_EXPIRED",
  "detail":"Start a new traversal or use a supported resume mechanism."
}
~~~

`code` is a **custom API extension**, not a mandatory Problem Details field. Clients should branch on status and stable machine codes rather than parsing English `detail` text.

### 9.4. What Signals the Final Page?

Pick one consistent rule:

~~~json
{
  "items": [],
  "page": {
    "nextCursor": null,
    "hasMore": false
  }
}
~~~

When `hasMore=false`, do not simultaneously emit a valid `nextCursor` **unless the API defines special semantics**. An API may omit `hasMore` and rely purely on `nextCursor`, provided signals never contradict.

**Do not always assume "`items` empty means done."** Systems paging over secondary indexes or applying post-fetch permission filters may return an empty slice while advancing the cursor. If allowed, document it clearly and guarantee cursor progress without infinite loops.

## 10. Snapshots vs. Live Differ on Returned Fields Too

To specify the contract cleanly, define **at what granularity consistency holds**:

| Scope | Description | What Is Not Guaranteed |
| --- | --- | --- |
| **ID set** | Session ID set stays fixed | Attributes of those IDs may mutate |
| **Ordering** | Order of IDs stays fixed | Item contents may be live |
| **Full representation** | Item contents read as of snapshot T | Data outside snapshot scope may mutate |
| **Cross-service joined view** | Snapshot spans merged sources | Harder/costlier; needs coordination |
| **Best-effort live** | Each request sees current state when served | No single logical instant across the session |

For instance, a system may state:

> Order IDs and ordering are snapshotted at T0. Estimated delivery price and `paymentStatus` are live as of each page request.

That remains perfectly useful as long as consumers **do not mistake** live fields for T0 values.

### 10.1. Per-Page `ETag`s Are Not Session-Wide Snapshots

Responses may include:

~~~http
ETag: "orders-page-1-v7"
~~~

`ETag` enables **cache validation / conditional GET** for one request's representation. Having per-page ETags never implies all pages form a single consistent snapshot.

For snapshot traversal, publish a real **snapshot ID/token and backing mechanism**—never ascribe snapshot guarantees to `ETag`.

## 11. Safe Client Traversal: Reference Pseudocode

Consumers must handle:

- Server-returned URLs and cursors.
- Error codes and snapshot expiration.
- Duplicates in live mode.
- Checkpoints for crash recovery.
- Bounded GET retries.
- **Idempotency** for any downstream side effects.

Example pseudocode:

~~~text
query = {
    status: "paid",
    sort: "-createdAt",
    limit: 100
}

cursor = null
seenIds = set()   # illustrative; large sets need persistent storage/eviction policy

while true:
    response = GET /v1/orders(query, cursor)

    if response.error == "SNAPSHOT_EXPIRED":
        stopAndRestartOrReconcileAccordingToContract()

    if response.isTransientError:
        retryGETWithBackoffWithinDeadline()

    require(response.status == 200)
    requireValidPageSchema(response.body)

    for item in response.body.items:
        if item.id not in seenIds:
            seenIds.add(item.id)
            consumeItemIdempotently(item)

    nextCursor = response.body.page.nextCursor

    persistCheckpoint(nextCursor, query, processedState)

    if nextCursor is null:
        break

    require(nextCursor != cursor)
    cursor = nextCursor
~~~

This is **illustrative pseudocode**, not an algorithm guaranteeing "exactly once" across all systems.

### 11.1. Why `seenIds` Alone Is Insufficient

Holding all IDs in RAM exhausts memory over millions of records. Furthermore:

- If one ID updates multiple times and consumers need every version, deduplicating by **unique ID** drops valid updates.
- If a consumer writes downstream and crashes before persisting `seenIds`/checkpoint, it will replay.
- If cursor and processed state are not committed atomically, **premature checkpointing** skips items.

Pick dedup keys per goal:

| Goal | Suggested Dedup Key |
| --- | --- |
| Import ID list once per snapshot | `(traversalId, resourceId)` |
| Process specific resource versions | `(resourceId, version)` |
| Consume change events | `eventId` or `(resourceId, sequence)` per contract |
| Trigger side-effecting business commands | Intent-scoped `operationId` / idempotency key |

Never use client-side deduplication to mask contract bugs permanently; it is a **defense-in-depth layer** needing metrics to surface duplicate rates.

### 11.2. Persist Checkpoints Only After Completing the Page

Suppose a consumer fetches `[A, B, C]`, processes A and B, persists the cursor **after C**, and crashes. Restarting from the next page **skips C**.

Strategies:

- Commit the cursor only after every item on the page finishes processing.
- Or store per-item/cursor progress inside one consistent transaction/checkpoint.
- On recovery, allow **re-reading the prior page** with idempotent item handling.

**GET traversal is side-effect free**, yet client-side **`consumeItem`** writes databases, sends emails, or triggers payments; idempotency belongs there rather than expecting pagination to prevent every duplicate.

## 12. Inserts, Deletes, and Updates: Comparison Matrix

| Mutation Between Pages | Offset | Keyset on Immutable Keys | True Snapshot |
| --- | --- | --- | --- |
| Insert row ahead of read position | May **duplicate** prior item | Avoids offset-shift dupes; new row ahead of cursor **not visited** | Absent from old snapshot |
| Delete row ahead of read position | May **skip** next item | Does not shift key boundary | Still readable at T0 version if snapshot retains it |
| Delete unread row | Absent from live view | Absent from live view | Remains in old snapshot if guaranteed & retained |
| Mutate row's sort key | May duplicate/skip | **Still risks duplicates/skips** crossing cursor | Order unchanged in true snapshot |
| Mutate filter attribute (`status`) | Set shifts; risks dupes/skips | Set shifts; no guarantee of visiting all old members | T0 membership stays stable |
| Mutate non-sort, non-filter field | Later pages see newer data | Later pages see newer data | Sees T0 version if full-representation snapshot |
| Page request retried | May receive different page if data mutated | May differ under live set | Same logical version within TTL if promised |
| Multi-hour traversal | Deep offsets degrade | Faster, yet lacks snapshot | Needs suitable TTL/retention or export job |

**This matrix describes tendencies, not absolute guarantees for every backend.** For instance, a keyset query using supposedly "immutable" keys that actually get backfilled/edited faces the same risks as mutable keys.

## 13. Multi-Version Resources and Snapshot–Feed Handoffs

Integration APIs often need **an initial full list** without **missing updates occurring during the read**. Those are two distinct goals:

1. A snapshot list captures **the dataset at T0**.
2. An incremental sync captures **changes after T0**.

To achieve both, combine **snapshot + change feed from a watermark**:

~~~mermaid
flowchart LR
    A["Start sync"] --> B["Capture checkpoint/watermark"]
    B --> C["Read snapshot list as of T0"]
    C --> D["Process and checkpoint snapshot"]
    D --> E["Read change feed after watermark"]
    E --> F["Apply upsert/delete by version"]
    F --> E
~~~

### 13.1. Watermarks Must Have Clear Semantics

It is insufficient to use:

~~~text
lastSyncTime = clientCurrentTime()
~~~

Client/server clocks skew, commits lag, and late writes become visible after the client recorded its clock. Reliable watermarks are issued by the **authoritative data source** as versions, sequences, log positions, or change-feed tokens.

### 13.2. Updates and Deletes Must Both Be Represented

If an order is deleted after the snapshot, a feed exposing only surviving records **never tells the consumer to delete its local copy**. A proper feed represents **deletes/tombstones**:

~~~json
{
  "changeId":"CH-9281",
  "resourceId":"ORD-42",
  "version":18,
  "operation":"deleted",
  "occurredAt":"2026-11-27T11:00:00Z"
}
~~~

This schema is illustrative. Change feeds must specify:

- Ordering and uniqueness of version/sequence numbers.
- Whether events can duplicate, lag, or arrive out of order.
- Deduplication and version comparison rules.
- Retention windows and what happens when a consumer's checkpoint is too old.
- Access permissions before/after mutations.

### 13.3. The Gap Between Snapshot and Feed

Creating a snapshot at T0 yet starting event consumption at T1 after finishing the snapshot drops mutations between **T0 and T1**. Proper design requires **a watermark tied to the snapshot or replayable change logs starting from T0**, matching the system's consistency guarantees.

**No universal recipe works for all data stores.** Verify version retention, log retention, and event ordering in your backend before promising zero lost changes.

## 14. Paginating Across Shards, Replicas, and Search Indexes

In multi-node architectures, consecutive requests can hit different replicas or shards.

### 14.1. Replication Lag

Page 1 hits up-to-date replica A; page 2 hits lagging replica B. Without any direct inserts between calls, **freshness differences across replicas** produce inconsistencies.

Design options:

- Route paging sessions to a source matching required consistency.
- Use **read timestamps/snapshots** replicas can satisfy.
- Pass **consistency tokens** when read-after-write or monotonic reads exist.
- Publish real data freshness and guarantees rather than vague "consistent" claims.

### 14.2. Cross-Shard Sorting

Suppose two shards both hold records with `createdAt=10:00:00`. Sorting only by timestamp lets cross-shard merge order vary across calls.

Cross-shard keyset cursors require:

- A **globally deterministic order** with a unique tie-breaker.
- Cross-shard merge rules.
- Per-shard cursor positions/state if required by the backend.
- Policies for shard rebalancing and cursor versioning.

Never assume "nearly unique" timestamps work as global keys in distributed stores.

### 14.3. Search Indexes and Point-in-Time

Search backends reorder matches when refreshing indexes or updating documents. On engines offering **point-in-time (PIT) search contexts**, bind the PIT context and sort cursor together throughout the PIT lifetime.

Once PIT expires, never reuse old sort keys against the live index while claiming old snapshot guarantees still hold.

## 15. Matching API Design to Consumer Needs: UI, Reports, Sync, Per-ID Processing

| Consumer | Primary Goal | Typical Suitable Strategy |
| --- | --- | --- |
| **UI list** | View current page, refreshable, no strict once-only requirement | Live offset or cursor, stable sort, notify user on changes |
| **Infinite scroll** | Smooth scrolling resilient to head inserts | Keyset/cursor on stable keys + UI dedup |
| **End-of-day report** | Dataset as of accounting close | Snapshot/as-of or export job |
| **Multi-million-record import/reconciliation** | Zero omissions / zero duplicate side effects | Snapshot/export + checkpoints and idempotency |
| **Continuous state sync** | Reflect all creates/updates/deletes since last run | Initial snapshot + incremental change feed |
| **Customer notification job** | Avoid duplicate sends across retries/resumes | Fixed ID set + per-recipient idempotency |

**Never solve every use case with one `GET /items?page=...` endpoint promising "complete exact data."** Correctness must be proven against real workloads and mutations.

## 16. Security of Queries, Cursors, and Cross-Page Results

### 16.1. Permissions Must Run on Every Page

Suppose a client is authorized for tenant A and receives a page-1 cursor. Access is then revoked. The server **must never** treat cursor possession as active authorization.

On every request:

- Authenticate the caller.
- Check tenant and object-level permissions.
- Verify the cursor matches the query and caller scope.
- Never leak another tenant's details in responses or errors.

### 16.2. Cursors Are Not Authentication Tokens

Even an HMAC-signed cursor only proves **context integrity**. It never replaces authorization. If leaked via logs or shared links, unauthorized callers must not read protected data with it.

### 16.3. Query Parameters and Sensitive Data

URLs hit access logs, monitoring, and browser histories. Never put **access tokens, passwords, or sensitive PII** in cursors/queries without explicit security design. For sensitive filters, consider alternative request models or operational redaction/encryption.

### 16.4. Resource Limits

Open cursors/snapshots hold server resources. Cap active sessions, TTLs, read rates, max page sizes, and concurrency. Prevent any client from spawning unbounded PIT snapshots without cleanup.

## 17. Performance and Backpressure Across Multi-Page Reads

### 17.1. Bigger Pages Are Not Always Better

Large pages:

- Cut HTTP round trips.
- Yet bloat body size, RAM, and serialization/parsing time.
- Risk hitting request deadlines or straining gateways.
- Space out checkpoints, increasing rework after crashes.

Small pages:

- Keep RAM low, respond quickly, checkpoint often.
- Yet multiply HTTP requests and query overhead.

Pick `limit` based on **payload size, p95 latency, consumer throughput, system bounds, and retry cost**. Publish **default and max limits**, tightening caps on expensive queries.

### 17.2. Deep Offsets Are Typically Costly

`OFFSET 1_000_000` can force databases through huge row counts before emitting a small page. Indexed keyset scales better for **deep sequential traversal**, though cannot jump straight to "page 500,000" by number.

### 17.3. Avoid Unbounded Auto-Prefetching

Fetching next pages while processing the current one helps throughput, yet prefetching too aggressively:

- Floods requests and buffers unconsumed payloads.
- Complicates checkpoints when pages finish out of order.
- Amplifies load during slowdowns or outages.

Cap in-flight pages and retry budgets, advancing checkpoints strictly to **confirmed-processed boundaries**.

### 17.4. Total Counts Can Be Costly

On huge tables or distributed stores, computing exact `totalCount` per page drains resources. Options:

- Return only `hasMore` and `nextCursor`.
- Return an explicitly labeled estimate.
- Compute total counts on **snapshots** when supported.

Never let clients mistake `estimatedTotal` for an exact commitment.

## 18. Correctness When Clients Perform Per-Item Side Effects

A critical case: reading an order list and calling another API to issue refunds or send notifications. Duplicates cause double side effects; omissions drop business obligations.

### 18.1. Never Rely on Pagination for Exactly-Once Side Effects

Even a strict snapshot cannot prevent:

1. Client processes item A and sends an email.
2. Client crashes before saving checkpoint.
3. Client replays the page and sees A again.
4. Without downstream dedup/idempotency on email sending, A receives two emails.

The fix belongs to the **downstream operation contract**, e.g.:

~~~http
POST /v1/notifications HTTP/1.1
Content-Type: application/json
Idempotency-Key: notify-ORD-42-20261127

{"orderId":"ORD-42","template":"payment_receipt"}
~~~

This header works only when the server explicitly **supports and enforces idempotency**. Never reuse an idempotency key with a different payload.

### 18.2. Separate Completing a Page from Completing the Job

**GETting a page** does not mean every item was processed successfully. Track:

- `fetchedPageCount`.
- `processedItemCount`.
- `failedItemCount`.
- `lastCommittedCursor`.
- `deduplicatedItemCount`.

Each metric means something different. Using `fetchedPageCount` alone to claim full sync causes silent data loss.

## 19. Complete Illustrative API Contract

### 19.1. Context

An Order API lets consumers read paid orders in descending creation order. New orders arrive frequently, while each order's `createdAt` and `id` **stay immutable after creation**. `status` can still mutate.

Design goals:

- Live traversal for UIs.
- Snapshot traversal for business exports.
- Max 100 items/page.
- Opaque cursor bound to `tenant`, filter, sort, and snapshot when used.
- Reject forged or expired cursors.

### 19.2. Live GET

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page":{
    "limit":2,
    "nextCursor":"K1",
    "hasMore":true,
    "consistency":"live"
  }
}
~~~

**Live commitment:** Cursor continues along `(createdAt DESC, id DESC)` as of each page's read. Orders transitioning `paid` mid-traversal can appear or drop relative to the start set; **no snapshot is promised** in this mode.

### 19.3. Snapshot GET

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2&consistency=snapshot HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {"id":"ORD-19","createdAt":"2026-11-27T10:05:00Z","status":"paid"},
    {"id":"ORD-18","createdAt":"2026-11-27T10:04:00Z","status":"paid"}
  ],
  "page":{
    "limit":2,
    "nextCursor":"S1-K1",
    "hasMore":true,
    "consistency":"snapshot",
    "asOf":"2026-11-27T10:06:00Z",
    "expiresAt":"2026-11-27T10:21:00Z"
  }
}
~~~

**Illustrative snapshot commitment:** Every page returns the exact same set, ordering, and representations as of `asOf`, provided valid tokens are sent before `expiresAt`. The backend must back this with a real snapshot store.

### 19.4. Next Page Query

~~~http
GET /v1/orders?status=paid&sort=-createdAt&limit=2&cursor=S1-K1 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

In real implementations, `S1-K1` merely contrasts live vs. snapshot visually; actual cursors must be opaque and integrity-protected.

### 19.5. Changing Filters Mid-Traversal

~~~http
GET /v1/orders?status=cancelled&sort=-createdAt&limit=2&cursor=S1-K1 HTTP/1.1
Host: api.example.com

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/cursor-query-mismatch",
  "title":"Cursor does not match query",
  "status":400,
  "code":"CURSOR_QUERY_MISMATCH"
}
~~~

This prevents applying a `paid` position to a `cancelled` query. Status and error code are **illustrative conventions** to document in real OpenAPI specs.

### 19.6. Final Page

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {"id":"ORD-11","createdAt":"2026-11-27T09:58:00Z","status":"paid"}
  ],
  "page":{
    "limit":2,
    "nextCursor":null,
    "hasMore":false,
    "consistency":"snapshot"
  }
}
~~~

Upon receiving a null cursor, traversal completes **for the committed snapshot**. That does not imply no new orders arrived globally after `asOf`.

## 20. Testing Inserts, Deletes, and Updates Between Pages

Load tests checking only HTTP `200` and `items.length <= limit` are insufficient. Actively mutate data **between requests**.

| Scenario | What to Prove |
| --- | --- |
| No mutations, colliding `createdAt` | Zero duplicates/omissions thanks to tie-breaker |
| Offset: insert X before page 2 | Exposes/verifies offset duplication behavior |
| Offset: delete A before page 2 | Exposes/verifies offset omission behavior |
| Keyset: insert X ahead of cursor | Does not shift positions into dupes; new X not necessarily visited |
| Keyset: delete row ahead of cursor | Does not skip next row due to shifted offsets |
| Keyset: update `updatedAt` across cursor | Can skip/duplicate; never advertises snapshot |
| Filter `status` changes between pages 1 and 2 | Live matches contract; snapshot preserves initial set |
| Snapshot: insert/update/delete after T0 | All pages within TTL return T0 set and representations |
| Snapshot TTL expires | Exact error status/code; never silently falls back to live |
| Tampered cursor | Rejected; leaks zero other-tenant data |
| Cursor with mismatched filter/sort | Rejected or handled per published rule, never silently reused |
| Two records sharing timestamp across shards | Globally deterministic order; cursor never skips tied rows |
| Page 2 hits lagging replica | Meets committed consistency or reports unavailability |
| Page GET times out, retried with same cursor | Never skips a page or corrupts checkpoints |
| Crash mid-page processing | Resume skips zero items; repeats handled idempotently |
| Empty page with `hasMore=true` | If permitted by contract, cursor advances without infinite loop |
| Permissions revoked after page 1 | Stops disclosing newly unauthorized records |
| Deep scans and deep offsets | Query latency, memory, and snapshot resources stay within limits |

### 20.1. Snapshot Verification Test

Suppose at T0 the set has IDs `A,B,C,D`, 2 items per page:

1. Fetch page 1, receiving `A,B` and snapshot cursor.
2. Insert `X` (new), hard-delete `C` in live storage, mutate `D`'s status.
3. Fetch page 2 under the same snapshot.
4. **Expectation per full snapshot contract:** returns T0 representations of `C,D`, never `X`.
5. If `C` cannot be retrieved because the backend hard-deleted without version history, the test must **FAIL** against the snapshot promise.

### 20.2. Consumer Business-Processing Test

For a worker paging to issue invoices:

1. Read page `[A,B]`.
2. Process A successfully, then crash.
3. Restart from last committed checkpoint.
4. Worker may re-read A, yet **must not issue a duplicate invoice**.
5. Finally B and subsequent pages complete fully.

This requires **consumer checkpoints + idempotency**, beyond pagination mechanics alone.

## 21. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `ORDER BY createdAt` without unique secondary key | Duplicates/skips inside tied timestamps | Add stable, unique tie-breaker |
| Offset sync over continuously mutating lists | Inserts/deletes shift pages | Keyset/snapshot/change feed per goal |
| Assuming keyset equals snapshot | Sort/filter updates still drop/repeat rows | Publish live semantics or build real snapshots |
| Filtering `createdAt <= T0` and calling it a snapshot | Fails to preserve edits/deletes after T0 | Versioned reads / materialized export / PIT |
| Unbound cursors lacking filter/sort check | Mid-traversal query edits yield wrong slices | Bind query fingerprint inside token |
| Cursor storing only non-unique timestamp | Skips colliding rows | Store composite sort key |
| Unsigned Base64 cursor holding tenant ID | Tamperable to cross tenants | Integrity protection + authorization |
| Using per-page `ETag` to claim snapshot | Cache validator never locks across requests | Real snapshot tokens and backend consistency |
| Always detecting last page via `items.length < limit` | Fails under post-fetch filtering or special cases | Follow published `nextCursor`/`hasMore` |
| Committing checkpoint before finishing page | Crash skips unprocessed items | Commit only after full page or per-item |
| Deduping by ID alone when all versions are needed | Drops valid updates | Dedup by `(ID, version)` or event ID |
| Retrying writes blindly on repeated IDs | Duplicate business side effects | Operation-level idempotency |
| Silently falling back to live when snapshot expires | Breaks consistency, risks drops/dupes | Return expiry error; restart or reconcile |
| Holding DB transactions open for minutes across paging | Exhausts connections/versions, hurts other queries | TTL-bounded PIT / versioned reads / export jobs |
| Using client clocks as watermarks | Skew and commit lag drop changes | Source-issued tokens/sequences |
| Omitting deletes from change feeds | Consumers retain stale deleted records | Tombstones/delete events and retention |

## 22. Practice Scenarios

### Exercise 1 — Offset duplication

Initial list `[A,B,C,D,E]`; page 1 uses `limit=2, offset=0` returning `[A,B]`. `X` is prepended. What does page 2 (`offset=2`) return, and which item repeats?

**Hint:** New list is `[X,A,B,C,D,E]`; page 2 returns `[B,C]` and **B duplicates**.

### Exercise 2 — Deletion omission

Same list `[A,B,C,D,E]`; page 1 returns `[A,B]`, then A is deleted. What does page 2 `offset=2` return?

**Hint:** Remaining list is `[B,C,D,E]`; offset 2 returns `[D,E]`; **C is skipped**.

### Exercise 3 — Adding a secondary key

DB sorts `ORDER BY created_at DESC`, yet many orders share timestamps. What creates a total order?

**Hint:** Add a stable unique key like `id DESC`; cursors must store both `createdAt` and `id`.

### Exercise 4 — Does keyset visit every new record?

Page 1 returns A, B with cursor after B. A new order X arrives with sort key **ahead of B**. Must keyset page 2 return X?

**Hint:** No; page 2 continues after B. It is not a snapshot, and new X ahead of the cursor is skipped in this pass.

### Exercise 5 — Sorting by `updatedAt`

Page 1 passed timestamp 09:00. An unread order with `updatedAt=08:00` is edited to 11:00. What happens in keyset?

**Hint:** It jumps ahead of the cursor and can be **skipped**. Keyset cannot freeze mutable sort keys.

### Exercise 6 — Fake snapshot

An API adds `createdAt <= T0`, after which a `paid` record changes to `refunded`. The filter stays `status=paid`. Does the API still see T0 state?

**Hint:** No, if reading live current rows. You need time-travel/versioning or materialized snapshots, not just creation-time filtering.

### Exercise 7 — Wrong-context cursor

A client gets a cursor for `status=paid&sort=-createdAt` and reuses it with `status=cancelled`. How should the server respond?

**Hint:** Reject mismatched cursors or enforce query context per contract—never silently return misleading data.

### Exercise 8 — Crash and checkpoint

A client fetches `[A,B,C]`, finishes A and B, saves the cursor past C, and crashes. On restart, what goes wrong?

**Hint:** C was never processed yet gets skipped. Checkpoint only after completing the page or track per-item with idempotency.

### Exercise 9 — Initial load plus continuous sync

A client must fetch T0 state and then every subsequent create/update/delete up to now. Does a snapshot list alone suffice?

**Hint:** No; pair the snapshot with a consistent watermarked change feed carrying delete tombstones, handling duplicates and out-of-order delivery.

### Exercise 10 — Multi-source data

Order DB supports T0 snapshots, while Payment Service returns live statuses. Can the combined response be advertised as a full T0 snapshot?

**Hint:** Not without cross-source consistency. Scope snapshot claims strictly to guaranteed fields/sets or build a materialized report.

## 23. Pre-Release Checklist for Paginated APIs

- [ ] **Consumer goal** is identified: UI, infinite scroll, reporting, reconciliation, or continuous sync.
- [ ] **Deterministic ordering** exists with sort keys and tie-breaker distinguishing every item.
- [ ] Documented which sort keys are **immutable** and which filter attributes can mutate.
- [ ] Deliberate choice made among **offset, keyset/cursor, snapshot, or export/change feed**.
- [ ] Never claims keyset equals snapshot; documents live insert/update/delete behaviors.
- [ ] If snapshots are offered, backend genuinely uses **time-travel/PIT/versioned reads/materialized results**.
- [ ] **Snapshot scope** is published: ID set, ordering, full representation, or multi-source data.
- [ ] Cursors carry **query fingerprint, sort context, tenant binding, and expiry/version** or equivalent server state.
- [ ] Cursors are **integrity-protected**, hide secrets, and never replace authorization checks.
- [ ] Explicit rules govern filter/sort/page-size edits when passing a prior cursor.
- [ ] Responses define **`items`, `nextCursor`, `hasMore`** consistently, including final and empty pages.
- [ ] Clear status/error codes exist for bad, expired, unauthorized, rate-limited, and backend-failed cursor requests.
- [ ] Snapshots specify **TTL, resource caps, cleanup, and restart flows**.
- [ ] Multi-replica/shard/search deployments verify **ordering and consistency** across calls.
- [ ] Exact vs. estimated counts are labeled honestly; clients never use counts to prove zero duplicates.
- [ ] Clients persist **checkpoints only after confirmed processing**, with bounded GET retries and backoff.
- [ ] Consumers implement **downstream dedup/idempotency** for side effects rather than relying on pagination for exactly-once.
- [ ] Incremental sync provides reliable watermarks, update/delete events, duplicate handling, and retention bounds.
- [ ] Page size, concurrency, query cost, and metrics protect performance.
- [ ] Tests cover **inserts, deletes, sort/filter updates, tied keys, replica lag, snapshot expiry, crashes, resumes, and mid-traversal permission changes**.

---

**Key takeaway:** **Offset pagination** can duplicate or omit items when inserts/deletes shift page positions. **Keyset/cursor pagination** resumes along **stable sort keys**, eliminating offset-shift bugs yet **not automatically freezing a snapshot**, especially when sort keys or filter attributes mutate. Traversing an exact set as of a logical instant requires a **real snapshot with published lifetime and consistency boundaries**; tracking subsequent mutations requires a **change feed/checkpoint**. Reliable API contracts combine **deterministic ordering, protected cursors, authorization, retries, deduplication, and cross-page mutation testing** so consumers know exactly what they read—and what might still be missed.
