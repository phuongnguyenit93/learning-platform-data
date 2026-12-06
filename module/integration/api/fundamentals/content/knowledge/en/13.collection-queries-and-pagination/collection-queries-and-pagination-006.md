# Cursor Pagination and the Requirement for a Stable Sort Key

> **Chapter:** Designing Queries, Collections, and Pagination  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

Suppose an API returns a list of shipments ordered by newest creation time. A partner system has read page 1 and wants to continue. Meanwhile, a new shipment arrives, an older shipment is cancelled, or two shipments share the exact same `createdAt`. If the API simply promises "the next 20 records" without defining a **stable order and starting anchor**, the consumer can hit duplicate records, skipped records, or inconsistent results across calls.

**Cursor pagination** is a pagination strategy where the client sends a server-issued **continuation marker** (cursor) to retrieve the next slice of the result set. However, a cursor is no silver bullet: for a marker to be meaningful, the provider must enforce a **deterministic sort order**, a tie-breaker distinguishing rows with identical sort values, consistent filter predicates, permission scoping, and an explicit policy for mutating data.

In the `INTEGRATION_API_FUNDAMENTALS` module, an API is a **communication contract between systems**. This lesson connects collection query semantics with request–response structure, JSON, HTTP statuses, security, reliability, performance, and compatibility. The focus is not merely the `cursor` parameter syntax in a URL, but **the guarantees consumers need to traverse datasets accurately and safely**.

After this lesson, you will be able to:

1. Distinguish **offset pagination**, **cursor pagination**, and **keyset/seek pagination**, including each approach's strengths and limits.
2. Explain why sort keys must define a **deterministic order**, typically requiring a tie-breaker when primary keys collide.
3. Design consistent `ORDER BY` clauses and seek predicates for ascending and descending directions.
4. Define HTTP/JSON contracts for `limit`, `nextCursor`, filters, sorting, end-of-list, and page info.
5. Design opaque cursors with scope binding, expiration, versioning, and tamper resistance.
6. Distinguish **consecutive pages over mutating data** from **consistent snapshots**; evaluate duplicates/omissions under inserts, deletes, and updates.
7. Write tests, monitor performance, and plan compatibility when schemas, indexes, or sort rules evolve.

## 1. Pagination Is Part of the Data Contract

A resource-listing API may expose:

```http
GET /v1/shipments?limit=3 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

The catch: "return 3 shipments" does not say **which 3 shipments**. If the database changes physical layout or execution plans, results can change even when data has not changed. The API must define:

- **Candidate set:** which tenant's shipments, which statuses, and which records the caller is authorized to see?
- **Order:** ascending or descending by `createdAt`, ID, or another criterion?
- **Tie-breaker:** when two records share the same timestamp, which comes first?
- **Page size:** default, maximum, and behavior for `limit=0` or invalid types.
- **Continuation marker:** where the client gets the cursor, which queries it applies to, and when it expires?
- **Consistency level:** how inserts, deletes, and updates during traversal affect results?

All of these are contract terms integrating systems rely on. A paginated endpoint returning `200 OK` that silently changes ordering can break business logic **without ever returning an HTTP 4xx/5xx**.

### 1.1. A List Does Not Imply a Data Snapshot

If a user opens the shipment list at 10:00, page 1 may be read at 10:00:01 and page 2 at 10:00:05. Data can mutate between those timestamps. Choose one clear expectation:

1. **Live pagination:** each page reads current state under a deterministic order; results can reflect live changes.
2. **Snapshot pagination:** pages share a consistent dataset version/snapshot within a published scope and TTL.

Merely naming a parameter `cursor` **does not turn a live query into a snapshot**.

## 2. Why Can Offset/Limit Cause Duplicates or Omissions?

Offset pagination typically looks like:

```http
GET /v1/shipments?limit=3&offset=0
GET /v1/shipments?limit=3&offset=3
```

At time T1, shipments ordered newest → oldest:

| Position | ID | `createdAt` |
| ---: | --- | --- |
| 0 | `shp_F` | `2026-11-27T10:06:00Z` |
| 1 | `shp_E` | `2026-11-27T10:05:00Z` |
| 2 | `shp_D` | `2026-11-27T10:04:00Z` |
| 3 | `shp_C` | `2026-11-27T10:03:00Z` |
| 4 | `shp_B` | `2026-11-27T10:02:00Z` |
| 5 | `shp_A` | `2026-11-27T10:01:00Z` |

The client reads page 1: `F, E, D`. Then a new shipment `G` is inserted at the top. At T2, positions become `G, F, E, D, C, B, A`. The client requests `offset=3` and receives `D, C, B`: **D is duplicated**.

If a record earlier than the current read position is deleted, later records shift upward; incrementing a fixed offset can **skip** a record.

### 2.1. Offset Can Also Be Costly at Deep Pages

In many databases, `LIMIT 20 OFFSET 100000` must traverse or process many rows before picking the 20 to return. Exact cost depends on the query plan, indexes, and DB engine, yet **large offsets usually scale worse** than properly indexed seek queries.

Offset can still make sense for:
- Small, rarely changing datasets;
- UIs needing direct jumps to "page 17";
- Reports backed by stable snapshots or infrequently updated data;
- Cases prioritizing simplicity where performance/stability trade-offs are acceptable.

Do not label offset "always wrong"; choose based on workload, access pattern, and consistency needs.

### 2.2. What Does a Cursor Solve—and Not Solve?

Rather than saying "skip the first 3 rows," keyset pagination says "fetch rows **after the sort key of the last read row**." Consequently, new rows inserted **ahead of the anchor** generally do not shift subsequent read positions.

However, if an existing row's **sort key changes**, it can jump across the cursor boundary. If filters mutate or records are deleted, the result set changes as well. **Keyset eliminates one class of offset-shift instability; it does not guarantee a snapshot or exactly-once delivery in all scenarios.**

## 3. How Cursor Pagination and Keyset Pagination Relate

The two terms often appear together yet are not synonymous:

- **Cursor pagination:** an API contract returning a continuation token/marker, such as `nextCursor`, to fetch the next page.
- **Keyset/seek pagination:** a DB query technique filtering by the **key tuple of the previous page's last row**, e.g., `created_at < t OR (created_at = t AND shipment_id < id)`.
- **Server-stateful cursor:** a token referencing a snapshot or query session stored server-side rather than embedding keyset values directly.
- **Opaque cursor:** consumers treat the token as an uninterpretable string and never parse or modify it.

An API can expose an opaque cursor externally while running keyset queries internally. Or it can back tokens with server-side snapshots or search-engine continuation tokens. What matters is **which behavioral guarantees the consumer receives**, not exposing internal implementation mechanics.

### 3.1. Three Responsibilities of a Cursor

1. **Mark the continuation point** in a sorted set.
2. **Bind query context** where required: sort, filters, tenant/permission scope, and policy version.
3. **Enforce validity constraints:** format, TTL, integrity protection, and handling of data mutations.

A cursor **does not** grant authorization and **does not** substitute for individual resource IDs. A cursor is valid only within its specific list query.

## 4. Prerequisite: Deterministic Ordering and a Unique Tie-Breaker

Suppose you sort solely by:

```sql
ORDER BY created_at DESC
```

When two shipments share `created_at`, their relative order is **undetermined**. The database can return them in different orders across runs. If a page boundary splits a tied group, using only timestamp as the cursor causes omissions or duplicates.

Example:

| ID | `createdAt` |
| --- | --- |
| `shp_C` | `2026-11-27T10:00:00Z` |
| `shp_B` | `2026-11-27T10:00:00Z` |
| `shp_A` | `2026-11-27T10:00:00Z` |
| `shp_9` | `2026-11-27T09:59:00Z` |

If page 1 returns `C, B` and the next query filters `createdAt < 10:00:00`, **A is skipped**, even though A was never returned.

### 4.1. Adding a Unique Field as Tie-Breaker

Lock the order:

```sql
ORDER BY created_at DESC, shipment_id DESC
```

When `created_at` ties, `shipment_id` distinguishes every row within the query scope. The cursor from the end of page 1 captures the pair:

```text
lastCreatedAt = 2026-11-27T10:00:00Z
lastShipmentId = shp_B
```

Page 2 continues with rows whose key pair is **smaller** than that pair in DESC order. Thus `shp_A` is never skipped due to timestamp collision.

**Essential criterion:** the combination of fields in `ORDER BY` must form a **deterministic total order** over the result set. The tie-breaker need not be a public ID if an internal stable unique key exists, though which key is used and its comparison rules must hold consistently across reads.

### 4.2. Sort Keys Should Stay Stable During Traversal

Fields like `createdAt` and `shipmentId` rarely change. Fields like `status`, `priority`, or `updatedAt` can change after any operation. Under `updatedAt DESC`, a record updated after page 1 can move ahead of the cursor, causing the consumer to miss it; conversely, a previously read record could move past the cursor (under another direction) and reappear.

Therefore:
- Prefer **immutable** or rarely changing sort keys when single-pass historical traversal is required.
- If business rules require sorting by mutable fields (priority, last updated, price), document that results **may shift between pages** or provide snapshots.
- Never claim "zero duplicates/zero omissions" while sort keys or membership can mutate.

### 4.3. Per-Tenant Uniqueness and Collation

A `shipmentId` may be globally unique or unique only within a tenant. If queries always scope strictly to one tenant, `createdAt + shipmentId` uniquely distinguishes rows within that tenant. For cross-tenant queries, include a globally unique key tuple and enforce corresponding permissions.

For string IDs, comparison order depends on DB **collation**. Case rules, diacritics, Unicode handling, or collation changes after migrations can alter ordering. Never assume randomly generated opaque IDs encode time; treat them strictly as tie-breakers unless the contract explicitly guarantees otherwise.

## 5. Keyset Mechanics for Descending Next-Page Queries

Suppose a query fetches one tenant's shipments sorted by:

```sql
ORDER BY created_at DESC, shipment_id DESC
```

Given a cursor holding `last_created_at = T` and `last_shipment_id = I`, the condition for the **next page** is:

```sql
WHERE (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND shipment_id < :last_shipment_id
    )
)
```

Rationale: in descending order, records **after** the anchor have timestamps **less than T**, or equal timestamp with ID **less than I**.

### 5.1. Illustrative Query with Full Scope and Filters

```sql
-- Conceptual SQL; adjust syntax, types, and collation for your DB.
SELECT shipment_id, created_at, status, order_id
FROM shipments
WHERE tenant_id = :authenticated_tenant
  AND status IN ('CREATED', 'IN_TRANSIT')
  AND (
       created_at < :last_created_at
       OR (
           created_at = :last_created_at
           AND shipment_id < :last_shipment_id
       )
  )
ORDER BY created_at DESC, shipment_id DESC
LIMIT :limit_plus_one;
```

Key considerations:

- `tenant_id` comes from the **authoritative authenticated context**, never blindly from the cursor or client query params.
- `status IN (...)` must stay identical to the initial request; if filters change, the old cursor should generally be rejected.
- `ORDER BY` and seek predicates must use **identical values, types, and collations**.
- `LIMIT :limit_plus_one` fetches one extra probe row to detect whether another page likely exists.
- Bind all SQL parameters with proper types to prevent SQL injection; never concatenate token contents into SQL.
- The first page query **omits the last-key predicate**, since no anchor exists yet.

Some DBs allow tuple comparisons like `(created_at, shipment_id) < (:t, :id)` when both directions are DESC and values are non-null, though support and equivalence must be verified for your DB, types, and collations. The expanded `OR` form clearly illustrates the logic and adapts cleanly to mixed directions.

### 5.2. Walkthrough Across Tied Timestamps

Suppose all records below belong to the same tenant and match the filters:

| Position under `createdAt DESC, shipmentId DESC` | `shipmentId` | `createdAt` |
| ---: | --- | --- |
| 1 | `shp_D` | `2026-11-27T10:05:00Z` |
| 2 | `shp_C` | `2026-11-27T10:00:00Z` |
| 3 | `shp_B` | `2026-11-27T10:00:00Z` |
| 4 | `shp_A` | `2026-11-27T10:00:00Z` |
| 5 | `shp_9` | `2026-11-27T09:59:00Z` |

With `limit=2`:
- Page 1: `shp_D, shp_C`; cursor anchored on `shp_C`'s keys.
- Page 2: `shp_B, shp_A`; cursor anchored on `shp_A`'s keys.
- Page 3: `shp_9`; no next cursor since data ends.

Without the ID tie-breaker, page 2 could miss B or A.

### 5.3. The Anchor Is the **Last Returned Row**, Not the Probe Row

When fetching `limit + 1` rows, the `(limit + 1)`-th row only checks whether more data exists. **Never** build the cursor from the unreturned probe row; doing so skips that record on the next page.

Procedure:
1. Read up to `limit + 1` rows.
2. If rows read exceed `limit`, set `hasNextPage = true`.
3. Return only the first `limit` rows.
4. Build the next cursor from the **`limit`-th returned row**.
5. If no extra row exists, return `nextCursor = null` or omit it per contract.

`hasNextPage` reflects query-time observation; on live data, **it is not a guarantee** about what will exist in the future.

## 6. Ascending and Mixed Directions Need Different Seek Predicates

### 6.1. Both Keys Ascending

With:

```sql
ORDER BY created_at ASC, shipment_id ASC
```

the next page uses:

```sql
WHERE (
      created_at > :last_created_at
      OR (
          created_at = :last_created_at
          AND shipment_id > :last_shipment_id
      )
)
```

Never reuse DESC predicates for ASC sorts. Wrong inequality signs reverse direction or skip records.

### 6.2. Mixed-Direction Sorts

Suppose sorting by `priority DESC, shipment_id ASC`. After anchor `P, I`, subsequent rows satisfy:
- `priority < P`, or
- `priority = P` and `shipment_id > I`.

```sql
WHERE priority < :last_priority
   OR (
      priority = :last_priority
      AND shipment_id > :last_shipment_id
   )
ORDER BY priority DESC, shipment_id ASC
```

This is **left-to-right comparison matching the exact published order**. You cannot use a single `<` tuple comparison when mixing ASC and DESC or handling complex NULL rules.

### 6.3. NULLs Require Explicit Ordering Rules

When sort columns are nullable, specify `NULLS FIRST` or `NULLS LAST`, or normalize with an expression having published order. Databases differ in default NULL ordering. SQL `=`, `<`, and `>` behave differently on `NULL` than on normal values, so seek predicates must handle those branches explicitly.

One way to reduce complexity is **choosing non-null, stable, indexed sort keys** for cursor-paginated endpoints. If sorting on optional attributes is unavoidable, test null/non-null boundaries thoroughly and verify DB queries enforce the exact order.

## 7. Designing the HTTP Contract with `nextCursor`

An illustrative endpoint:

```http
GET /v1/shipments?limit=2&sort=createdAt:desc&status=CREATED HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Request-Id: req_512

{
  "items": [
    {
      "shipmentId": "shp_D",
      "createdAt": "2026-11-27T10:05:00Z",
      "status": "CREATED"
    },
    {
      "shipmentId": "shp_C",
      "createdAt": "2026-11-27T10:00:00Z",
      "status": "CREATED"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "sort": "createdAt:desc,shipmentId:desc",
    "nextCursor": "eyJ2IjoxLCJhbmNob3IiOiIuLi4ifQ.sig",
    "hasNextPage": true
  }
}
```

Values and tokens in the example are **hypothetical**; `eyJ...sig` merely illustrates an opaque string, not a valid token you can decode or verify.

To continue, the client passes the cursor back with the bound query:

```http
GET /v1/shipments?limit=2&sort=createdAt:desc&status=CREATED&cursor=eyJ2IjoxLCJhbmNob3IiOiIuLi4ifQ.sig HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

**Important rule:** clients **must never craft cursors** from `createdAt` or `shipmentId`, increment page numbers manually, or decode tokens to compute the next offset; simply send back the server-issued value per contract. Real cursor values must be properly URL-encoded in queries.

### 7.1. Which Fields Belong in `pageInfo`?

| Field | Meaning Under Illustrative Contract | Notes |
| --- | --- | --- |
| `limit` | Max items per page requested or effectively applied. | Need not equal actual item count on the final page. |
| `nextCursor` | Token for fetching the next page; `null` when exhausted at read time. | Do not substitute empty string for null unless documented. |
| `hasNextPage` | Whether another item was detected in current results. | Can be inferred from `nextCursor`; returning both is optional. |
| `sort` | Effective order applied, including tie-breaker. | Avoid hidden defaults that surprise clients. |
| `snapshotId` or `asOf` | Data version/boundary if the API supports snapshots. | Never implies snapshot if backend runs live queries. |
| `totalCount` | Total items within scope at a defined point, if supported. | Can be costly and vary over time. |

No universal HTTP schema forces every API to name these `pageInfo` or `nextCursor`. This is an **application design** to document clearly so SDKs and consumers align.

### 7.2. Last Page and Empty Lists

Last page example:

```json
{
  "items": [
    {
      "shipmentId": "shp_9",
      "createdAt": "2026-11-27T09:59:00Z"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "nextCursor": null,
    "hasNextPage": false
  }
}
```

If a query matches zero records even on page 1, return `items: []` and `nextCursor: null`. Returning HTTP `200 OK` is standard for a **successful list query**; do not return `404` merely because the list has zero items. Nor should you use `206 Partial Content` simply because a page is part of a collection; `206` has specific HTTP range semantics.

### 7.3. Should You Use a `Link` Header?

An API may provide the next-page URI via the `Link` header with `rel="next"`, alongside or instead of `pageInfo.nextCursor`, if defined in the contract. That helps clients following **complete links** without assembling query params manually, though links must retain valid filters/sort and avoid leaking sensitive tokens in logs or shared URLs. Naming, encoding, and caching behavior must be consistent.

## 8. Cursors Should Be Opaque: Clients Must Not Depend on Token Internals

A cursor may contain or reference:

```json
{
  "version": 1,
  "sort": [
    ["createdAt", "desc"],
    ["shipmentId", "desc"]
  ],
  "lastCreatedAt": "2026-11-27T10:00:00Z",
  "lastShipmentId": "shp_C",
  "filterFingerprint": "hash-of-normalized-filters",
  "scope": "tenant-bound",
  "issuedAt": "2026-11-27T10:05:10Z",
  "expiresAt": "2026-11-27T10:35:10Z"
}
```

This is solely a **conceptual view of internal payload**, not a public format consumers may construct. The API may use authenticated encryption, integrity signatures, or server-side cursor storage. Consumers see only an opaque string, e.g., `cur_...`.

### 8.1. Why Protect Tokens Against Tampering?

If a token carries sort key tuples or scope, callers might try editing it to:
- Jump outside filter/tenant boundaries;
- Bypass pagination limits;
- Seek arbitrary offsets disallowed by the API;
- Trigger parser bugs or heavy DB load.

For self-contained tokens, use a **signature or MAC** (e.g., HMAC with a server secret) to detect tampering. For stateful tokens, store mappings in a trusted store keyed by unpredictable random tokens. Cap token length, validate format, and verify signatures before running costly queries.

**Base64URL is encoding, not security encryption.** If a cursor contains sensitive info (PII, hidden internal DB PKs, private filters), never rely solely on base64; use authenticated encryption, opaque server-side tokens, or minimal payloads.

### 8.2. Cursors Are Not Authorization Bearer Tokens

Possessing a cursor does not grant read access. On **every GET**, the server must still authenticate the user/app, resolve tenant identity, and enforce collection authorization. A token may bind the caller's scope to detect misuse, yet **actual access control is always governed by current authorization policy**.

### 8.3. Versioning and Expiration

A cursor may include:
- **Format version** so the server can decode legacy tokens after schema changes;
- **Expiry** to bound snapshot lifetime or lookup state;
- **Filter/sort fingerprint** to reject mismatched queries;
- **Policy/index version** if the backend needs consistent sort/filter evaluation;
- **Key ID** or safe key rotation if using MACs/signatures.

Each system must publish its TTL/validity rules per business needs. Not every cursor must expire in 30 minutes; that is a **design choice**, not an HTTP rule.

## 9. Cursors Must Bind Filters, Sort, and Permission Scope

Suppose a user reads page 1:

```text
GET /v1/shipments?status=CREATED&sort=createdAt:desc&limit=20
```

Then reuses the cursor while changing the filter:

```text
GET /v1/shipments?status=CANCELLED&sort=createdAt:desc&limit=20&cursor=cur_...
```

The previous cursor marks a position in the `CREATED` set, not `CANCELLED`. Applying it blindly to the new set yields nonsense or corrupted traversal.

**Recommended policy:** reject cursors when filter/sort/scope differs from the session the token represents. For `limit`, two choices exist:
- Pin or bind `limit` inside the cursor, rejecting changes;
- Allow varying `limit` within valid bounds if the cursor only anchors position and the contract permits it.

Either can work; document clearly so consumers do not rely on accidental behavior.

### 9.1. Canonicalize Filters Before Fingerprinting

Two queries can be semantically identical:

```text
status=CREATED&region=VN
region=VN&status=CREATED
```

Binding a cursor to the **raw query string** falsely rejects equivalent filters. Instead, normalize filter structure into a canonical representation before fingerprinting, comparing by **semantic value**. Account for:
- Order-insensitive query parameters;
- Whether multi-value arrays are order-sensitive;
- Resolved default values;
- Timezones, casing, Unicode normalization, and URL decoding;
- Backend-injected tenant/permission constraints.

If canonicalization is not defined, instruct clients to **keep filter/sort/page size identical to the initiating query URL**.

### 9.2. Never Trust Tenant Claims from a Cursor as Authoritative

Even if a cursor carries `tenantId`, the server must authenticate the caller and verify against current granted scope. If a user's permissions are revoked between pages, the old token **must no longer grant access**. If a token is passed to another account, reject it or restrict strictly to safely designed bounds.

## 10. Mutating Data During Traversal: Understand the Exact Risks

Cursors with stable sort keys preserve meaningful anchors, yet underlying data does not automatically freeze.

### 10.1. New Insert Before the Cursor

At T1, the client reads page 1 in DESC order:

```text
shp_F (10:06)
shp_E (10:05)
shp_D (10:04) ← cursor
shp_C (10:03)
shp_B (10:02)
shp_A (10:01)
```

At T2, `shp_G (10:07)` is inserted **before** the cursor. Page 2 queries `createdAt < 10:04` and returns `C, B, A` without duplicating D. However, the new record G **will not appear in this ongoing traversal**, because it sits ahead of the already-passed boundary. That is often the desired behavior for historical paging.

To observe new items, consumers **start a fresh traversal** from page 1 or use a dedicated event/change-feed API. Never treat a list's last cursor as a "change-tracking checkpoint" unless the contract explicitly guarantees it.

### 10.2. Backdated Inserts Landing After the Cursor

If a system backfills historical data and sets `createdAt` in the past, a newly inserted record whose tuple falls **after the anchor** can appear on a subsequent page despite being created after traversal began. Thus capping `createdAt <= startTime` mitigates some inserts yet **does not guarantee a snapshot** when backdating occurs.

### 10.3. Deleting Unread Records

If `shp_B` is deleted before the client reaches B's page, live traversal **will not see B**. That is not a seek bug: at query time, B no longer belongs to the collection. If the goal is inventorying every record that existed at T1, use snapshots, audit logs, or change logs.

### 10.4. Updating Sort Keys Causes Records to "Jump Positions"

Consider `updatedAt DESC`:
- Client reads A on page 1.
- A is updated so `updatedAt` increases, keeping it ahead of the cursor; usually not seen again.
- Unread B is updated and jumps **ahead of the cursor**; client may **skip B** while continuing forward.
- A previously read record could update to a key **behind the cursor** (under other rules/sorts) and reappear.

If "visit every resource exactly once" is mandatory, you need stronger consistency than live keyset pagination.

### 10.5. Updating Filter Fields Changes Membership

Suppose filtering `status=CREATED`. When a shipment transitions to `IN_TRANSIT` between pages, it disappears from unread pages. Conversely, a shipment entering `CREATED` can appear if its key falls behind the cursor. Deterministic ordering **does not freeze filter membership**.

## 11. Distinguishing Three Consistency Commitment Levels

| Level | Valid Commitment | What Not to Promise |
| --- | --- | --- |
| **A. Live keyset** | Pages continue past the last key under locked order and filters at each read. | Zero duplicates/omissions across all inserts, deletes, and updates. |
| **B. High-watermark / cutoff** | Considers only records within a creation/sequence boundary fixed at start, if keys and rules hold. | True snapshot under backfills, mutable sort/filters, deletes, or permission changes. |
| **C. Consistent snapshot** | Pages read a deterministic snapshot/result set within a published TTL. | Indefinite retention, zero cost, or bypassing current permission checks. |

### 11.1. When Does High-Watermark Apply?

A **watermark** captured on the first call—such as max creation timestamp or an immutable sequence number—can bound subsequent pages. However:
- If timestamps can be backdated, new rows can still slip inside the boundary.
- If older rows are deleted or mutate out of filters, results still change.
- If status updates span multiple tables, one column's watermark does not make the whole representation a snapshot.
- Across distributed shards with unsynchronized clocks, timestamps may not reflect global logical order.

Only promise **key-bounded scope**; avoid calling it a "snapshot" unless the system genuinely maintains a consistent read snapshot.

### 11.2. What Snapshot Options Exist?

- **Database snapshot/MVCC** within transaction or DB-supported snapshot lifetimes, carrying resource cost and time bounds.
- **Materialized result set:** persist an ordered list of IDs at start; pages read from that fixed list while still handling deletions and revoked permissions.
- **Search engine point-in-time (PIT)/`search_after`** when infrastructure supports it and the contract defines TTL, sorting, and tie-breakers.
- **Async export/job** for large reports prioritizing completeness over interactive speed.

**Important:** keeping a data snapshot **must not bypass current authorization**. A saved ID list might include resources the user is no longer allowed to read; enforce current permission boundaries appropriately.

### 11.3. Never Conflate Cursor Pagination with CDC / Change Feeds

When consumers need **every change since a checkpoint**, a change-feed/event API with ordered offsets or sequences and dedicated log retention is usually appropriate. A `createdAt`-ordered resource-list cursor only browses a collection; **it is not a CDC change offset**.

## 12. Backward Pagination and Navigating Back

Clients sometimes want a "Previous page" button. A one-way `nextCursor` is not necessarily enough to walk backward.

Design options:
- **Forward-only:** simple, fits infinite scroll and one-way sync.
- **Client tracks cursor history:** revisit prior pages by re-sending earlier cursors, noting live data may have changed.
- **`beforeCursor`/`previousCursor`:** server supports reading records preceding an anchor in the published order.
- **Snapshot cursors** provide steadier bidirectional navigation during snapshot lifetime.

### 12.1. Reverse Queries Must Invert Comparators and Re-Order

Given public order `createdAt DESC, shipmentId DESC`, records **preceding** an anchor satisfy `createdAt > T OR (createdAt = T AND shipmentId > I)`. To fetch the **closest items immediately before** the anchor, query internally with `createdAt ASC, shipmentId ASC` plus `LIMIT`, then **reverse the result array** before returning to the client.

Merely flipping `<` to `>` while keeping `ORDER BY DESC LIMIT 20` causes the DB to return the **20 farthest rows at the very top of the list**, not the 20 adjacent to the anchor. Test bidirectional traversal with large datasets and tied timestamps.

### 12.2. Never Promise Absolute Page Numbers with Live Cursors

A continuation token does not inherently tell you "page 5 of 100." If random page jumping or total page counts are needed, use another strategy such as snapshot + indexing, offset for small sets, or conditional search. Never derive page positions as `totalCount / limit` while data and permissions mutate.

## 13. Schema Design, Indexes, and Sort Key Generation

For cursors to be fast and deterministic, underlying data needs strong invariants:

- **Unique IDs** within the query scope; never reuse IDs for different resources if long-lived public references exist.
- **Well-defined primary sort key generation**, e.g., server-assigned `createdAt` at ingestion rather than arbitrary client clocks.
- **Consistent timestamp precision** across DB, service, JSON, and cursor.
- **Immutable sort keys** if the endpoint promises stable cross-page ordering.
- **Stable collation/NULL ordering** verified across migrations.
- **Indexes matching** tenant, filter, sort, and seek predicates.

### 13.1. Index Example

Given an illustrative table:

```sql
CREATE TABLE shipments (
    shipment_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(32) NOT NULL,
    order_id VARCHAR(64) NOT NULL
);
```

An index to consider:

```sql
CREATE INDEX idx_shipments_tenant_created_id
ON shipments (tenant_id, created_at DESC, shipment_id DESC);
```

If queries frequently filter `status` with suitable selectivity, consider `(tenant_id, status, created_at DESC, shipment_id DESC)`. However, **optimal indexes depend on the DB engine, data statistics, status cardinality, query shapes, and write cost**; never blindly create every index permutation. For `status IN (...)`, verify global ordering across statuses and inspect query plans with `EXPLAIN`.

### 13.2. Timestamps Can Collide

Even millisecond/microsecond timestamps collide, especially during bulk inserts, data imports, or concurrent multi-replica writes. Never treat timestamp alone as unique. When timestamps pass between systems at different resolutions, store the **full canonical value** in the cursor—never truncate to seconds if the DB sorts at microsecond precision.

### 13.3. Data Migrations and Sharding Rules

In multi-shard setups, global queries must merge shard streams using **the exact same global comparator and tie-breaker**, rather than taking `LIMIT 20` per shard and combining arbitrarily. If IDs are unique only within a shard, the sort tuple must include shard/tenant or a globally unique key.

During DB migrations, changing collation or timestamp precision can invalidate previously issued cursors. Establish token versioning, support legacy formats during transition, or return explicit cursor errors prompting clients to restart.

## 14. Page Limits, Totals, and Performance

An API must nail down `limit`:

| Scenario | Illustrative Rule |
| --- | --- |
| Omitting `limit` | Default 20. |
| `limit=1` | Valid, returns at most 1 record. |
| `limit=100` | Valid if max = 100. |
| `limit=0` | Validation error; never fall back silently to default. |
| `limit=5000` | Out-of-bounds error, or capped if **the contract explicitly specifies capping**. |
| `limit=abc` | Integer format/type error. |
| `limit=20&limit=100` | Reject or handle per published duplicate-parameter rule. |

Never let consumers pass arbitrarily huge `limit` values that force the service to query and serialize millions of rows in one request. Conversely, too small a maximum forces excessive round trips, raising latency and network overhead. Size limits based on item payload size, indexing, and integration needs.

### 14.1. `TotalCount` Can Be Costly and Ambiguous

`SELECT COUNT(*)` over large sets with complex filters and per-record permissions can be expensive. On live data, `totalCount` on page 1 may already be stale by page 5.

The API can:
- Omit total count, returning only `nextCursor`.
- Expose `estimatedTotalCount` clearly labeled as an **estimate**.
- Provide exact counts bound to a snapshot/cutoff when genuinely supported.
- Provide async reporting endpoints for heavy aggregations.

Never mistake `hasNextPage` for a total count.

### 14.2. Monitoring Deep-Page Latency

A key strength of indexed keyset pagination is seeking directly from an anchor instead of scanning/skipping large offsets. Still, performance depends on:
- Filter selectivity;
- Whether indexes match the combined sort order;
- Joins, in-memory sorts, or complex authorization rules;
- Multi-shard fan-out/merge overhead;
- Server-side snapshot/cache lookups for tokens;
- Page size and per-item payload size.

**Never claim keyset is always O(1) or faster than every offset in every DB.** Measure real queries, index scans, CPU, network, and p95/p99 latency across page depths.

## 15. Security: Cursors Must Never Expand Access

Specific risks:

| Risk | Symptom | Control |
| --- | --- | --- |
| **Cross-tenant token reuse** | Tenant A's token used by tenant B. | Authenticate every request, bind token to tenant/scope, check current permissions. |
| **Cursor tampering** | Client alters anchor or filter to access other data. | Opaque token with integrity/MAC or server-side state, strict validation. |
| **Sensitive info in token** | Base64 exposes email, DB PK, or internal IDs. | Minimal payload; encryption or opaque reference tokens when needed. |
| **Garbage-cursor DoS** | Huge tokens, heavy decoding, unbounded queries. | Cap length, validate format, rate-limit, verify before querying. |
| **Dynamic sort/filter abuse** | SQL injection or costly queries. | Allowlist fields/directions, parameterized queries, quotas. |
| **Mid-pagination permission revocation** | Revoked user keeps reading via old token. | Authorize every page; snapshots must never override current permissions. |
| **Cache data leakage** | Tenant A's response served to tenant B. | Cache policy and keys scoped by permission/tenant/cursor, or `no-store` when needed. |
| **Long-lived token replay** | Stale token keeps scanning beyond intended window. | TTL and revocation/session policy. |

**Never use a cursor as an authorization credential.** A valid HMAC only proves the token was not forged against the signing key; it **does not** prove the current caller has permission to read the data.

### 15.1. Error Responses Avoid Exposing Token Internals

When a cursor is invalid, return an error code sufficient for the client to recover plus a request ID for support. Never return raw decoded token structures, signing keys, SQL, hostnames, other tenants' user IDs, or authorization internals in the body.

### 15.2. Some Cursors Are Operational Secrets

Even without credentials, a token can carry filters or anchors tied to sensitive data. Avoid logging full long cursors in public logs, analytics URLs, or support tickets unnecessarily. Log a token hash/fingerprint or request ID with appropriate log access controls.

## 16. Validation and HTTP Statuses When Cursors Are Invalid

Common scenarios:

| Scenario | Possible Choice of Behavior | Notes |
| --- | --- | --- |
| No cursor on first request | Start from beginning per filter/sort. | Not synonymous with empty cursor. |
| `cursor=` | `400 Bad Request` if empty string is disallowed. | Never silently treat as page 1 unless documented. |
| Malformed/tampered cursor | `400 Bad Request` or validation error per contract. | Never run queries with untrusted anchors. |
| Expired cursor | `400`, `410 Gone`, or application error code per design. | `410` fits when explicitly modeling expired cursors/snapshots, not mandatory. |
| Cursor from different filter/sort | `400` or `422` per API taxonomy. | Instruct client to restart with the new query. |
| Cursor from another tenant | Reject per access policy, e.g., `403`/`404` to avoid probing. | Never leak other-tenant info. |
| `limit` over max or wrong type | Input error naming field and valid range. | Never clamp silently unless contract promises it. |
| Unsupported sort field | `400`/`422` per schema. | Allow only defined sort keys. |
| Service overloaded | `503 Service Unavailable` when semantically appropriate. | Bounded retry without losing permissions. |
| Gateway timeout | Possibly `504 Gateway Timeout`. | Client must not assume cursor was "consumed." |

Example response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_901

{
  "type": "https://api.example.test/problems/invalid-cursor",
  "title": "Invalid pagination cursor",
  "status": 400,
  "code": "CURSOR_QUERY_MISMATCH",
  "detail": "Cursor is invalid for the current filter or sort.",
  "requestId": "req_901"
}
```

`code` and `requestId` are application contract extensions in this Problem Details example; they are not mandatory headers or fields across all APIs. Clients can **restart from page 1** when tokens expire per policy, while accounting for whether re-reading repeats previously processed records.

## 17. Caching, Retries, and Idempotency Across Multi-Page Reads

`GET` is safe and idempotent in HTTP semantics, yet live data can change between two calls to the exact same URL. Thus:

- Re-sending the **same cursor** can return different items if the API is live and data mutates.
- A single-use stateful cursor (if an API chooses that design) changes semantics; publish it clearly, though it breaks the common expectation that GETs are read-only and safely retryable.
- For stateless keyset APIs, cursors should act as **anchored markers**, not state-mutating pointers consumed on read; this lets GET retries run safely without advancing server state.
- Clients must handle `429`, `503`, timeouts, and bounded backoff, and avoid issuing parallel requests with the same cursor unless explicitly coordinating results.

### 17.1. Reloading the Same Page Can Return Different Items

Suppose a record just transitioned outside the filter and dropped out. Retrying `GET ?cursor=curA` can yield a different item slice. When consumers apply side effects (e.g., syncing to an ERP), implement **idempotency/deduplication by resource ID or event version** downstream where needed. Still, client deduplication **cannot recover records skipped** by live mutations.

### 17.2. Per-Page Caching and Authorization

Paginated responses may be HTTP-cacheable if policy and sensitivity permit, considering:
- Filters, sort, limit, cursor, and tenant/permissions all vary the output.
- Cursor tokens may belong to short-lived query sessions.
- A page's `ETag` applies strictly to **that page's representation**, never guaranteeing the full collection is immutable.
- Never share caches across two tenants or permission scopes.
- For sensitive data, `Cache-Control: private` or `no-store` may fit depending on needs; never blindly copy one header config to every API.

A valid ETag on page 1 does not mean subsequent pages come from a snapshot.

## 18. Distributed Systems, Search Indexes, and Eventual Consistency

Data may flow across layers:
- Written to primary DB;
- Synced to a search index;
- List queried via search cluster;
- Details read from the business service.

When indexing lags, newly created items may be missing from page 1. If the search engine sorts by relevance score or mutable fields, pages can shuffle between refreshes.

### 18.1. Search Relevance Needs Deterministic Tie-Breakers

In full-text search, `score DESC` does not guarantee unique scores, and scores shift as indexes refresh. Ensure:
- A canonical unique secondary ID per index;
- Engine-appropriate `search_after`/cursor mechanisms;
- Engine-supported point-in-time/snapshot features when consistent traversal is needed;
- Expired-snapshot policies and handling of deletes or permission changes.

Never mix a cursor from index session A into session B without compatibility checks if scores/sorts can shift.

### 18.2. Merging Across Multiple Shards

Each shard maintains local order, yet returning global top-N requires merging via **the exact same comparator** and a globally sufficient tie-breaker. A cursor may track per-shard positions or a global continuation state depending on backend architecture. Keep those internals hidden behind an opaque token with clear contract rules for results, expiry, and errors.

### 18.3. Eventual Consistency Is Not an API Bug

If a client creates a shipment and immediately lists without seeing it, an eventually consistent search index may simply be catching up. Distinguish:
- `GET /v1/shipments/{id}` reads details from the primary source;
- `GET /v1/shipments` reads from an eventually consistent index;
- Visibility lag is documented under SLA/consistency semantics.

Never promise cursors make new resources appear instantaneously in collections. When workflows must confirm creation, use **the resource ID and direct ID lookup**, not collection scanning.

## 19. Versioning: Changing Sort or Cursors Can Break Compatibility

Changes easily underestimated:

| Change | Potential Impact | Governance |
| --- | --- | --- |
| Default sort from `createdAt DESC` to `updatedAt DESC` | Records shift on update; incompatible results. | Versioning/opt-in, notice, and tests. |
| Adding a new tie-breaker | Relative order of tied keys shifts. | Verify compatibility of existing tokens and sort values. |
| Changing ID collation | Keyset comparisons diverge from prior behavior. | Keep comparators stable or plan migration. |
| Changing `createdAt` precision | Old cursors lose sub-second info, causing skips/duplicates. | Version tokens; store full precision in anchors. |
| Changing token format | SDKs or in-flight tokens fail. | Opaque client handling, token versioning, transition window. |
| Changing max page size | Request counts/latency shift. | Clear contract, consumer assessment. |
| Adding a mandatory filter | Old cursors no longer match the new set. | Clear migration/expiry, actionable restart errors. |
| Migrating DB/search backend | Indexing and ordering can change. | Contract tests on ties and cursor migration. |
| Changing authorization logic | Old tokens can no longer access items. | Current permissions take precedence; fail safely. |

**Opaque tokens hide implementation details and curb client coupling**, yet do not automatically solve ordering compatibility. If the server changes comparators, in-flight tokens must either be decoded under legacy policy or rejected with clear guidance.

### 19.1. Consumers Must Never Infer Order from ID Format

Public IDs may be UUIDs, ULIDs, or prefixed strings. Even if a format happens to be time-sortable, **that does not mean the API promises creation-time ordering by ID**. If the contract specifies `createdAt DESC, shipmentId DESC`, that comparator is authoritative. Never parse timestamps out of IDs or increment IDs to forge cursors.

## 20. How Clients Should Traverse All Pages Properly

A client should:
1. Call page 1 with fixed filters, sort, and limit.
2. Process returned `items`.
3. Check `nextCursor`; stop when null/absent per contract.
4. Resend the cursor with the required query context.
5. On transient errors, run bounded retries of **the exact same request**.
6. On invalid/expired cursors, decide whether to restart from page 1 or use a snapshot/export per business requirements.
7. Enforce client-side stopping conditions beyond the cursor: total deadline, max pages, loop detection.
8. Never assume "every ID appears once" unless the contract promises it.

### 20.1. JavaScript Example

```js
async function listAllShipments(accessToken) {
  const limit = 50;
  const status = "CREATED";
  const sort = "createdAt:desc";
  const shipments = [];
  let cursor = null;
  const seenCursors = new Set();

  for (let page = 0; page < 1000; page += 1) {
    const query = new URLSearchParams({
      limit: String(limit),
      status,
      sort
    });
    if (cursor !== null) query.set("cursor", cursor);

    const response = await fetch("/v1/shipments?" + query.toString(), {
      headers: { Authorization: "Bearer " + accessToken }
    });

    if (!response.ok) {
      throw new Error("Pagination HTTP status: " + response.status);
    }

    const body = await response.json();
    if (!Array.isArray(body.items)) throw new Error("Invalid items");
    shipments.push(...body.items);

    const next = body.pageInfo?.nextCursor ?? null;
    if (next === null) return shipments;

    if (typeof next !== "string" || next.length === 0) {
      throw new Error("Invalid nextCursor");
    }
    if (seenCursors.has(next)) {
      throw new Error("Cursor loop detected");
    }
    seenCursors.add(next);
    cursor = next;
  }
  throw new Error("Max page count reached");
}
```

This illustrates **navigation flow**, not a complete production SDK. Real clients need controlled retry/backoff, response schema validation, permission/expired-cursor error handling, correlation ID logging, memory bounds, and **streaming/batch processing** instead of accumulating huge datasets into one array. Never put access tokens in URLs or logs.

### 20.2. For Large Exports, Do Not Buffer Everything in RAM

A sync or export job scanning millions of records should process in batches, persist durable checkpoints, and verify idempotency/destination state. If **exact point-in-time completeness** is required, choose a snapshot/export job instead of assuming live keyset reads act like a snapshot.

## 21. Given–When–Then Acceptance Criteria

These tests verify **API behavior across the boundary** without coupling to any specific DB product.

### AC-01 — Tie-breaker prevents dropping tied-timestamp rows

```gherkin
Given three shipments share createdAt with three distinct shipmentIds
And the API sorts by createdAt DESC then shipmentId DESC
When the client pages through with limit 2
Then all three shipments with the same createdAt are returned across pages
And no record is skipped merely because of identical createdAt
```

### AC-02 — Deterministic ordering on static data

```gherkin
Given the shipment set and read permissions do not change
And comparator, filters, and sort fields stay identical
When the client executes two traversals with identical parameters
Then each traversal returns the exact same shipmentId sequence
And the API does not depend on physical DB row order
```

### AC-03 — Insert ahead of cursor does not shift next page

```gherkin
Given the client read page 1 under createdAt DESC and holds nextCursor C
And a new shipment is inserted with keys ahead of anchor C
When the client requests the next page using C
Then the API continues past anchor C per the published comparator
And does not repeat the last item of page 1 due to the new insert
```

### AC-04 — Changing filters with an old cursor is rejected

```gherkin
Given cursor C was issued for filter status CREATED
When the client sends C while changing filter to status CANCELLED
Then the API returns a cursor/query mismatch error per contract
And does not silently reuse C over a different dataset
```

### AC-05 — Cursors never bypass tenant permissions

```gherkin
Given cursor C was issued within tenant A
And client tenant B lacks permission for tenant A shipments
When client tenant B sends a request with C
Then the API rejects or conceals resources per authorization policy
And never returns tenant A data
```

### AC-06 — Tampered cursors are rejected

```gherkin
Given the API uses opaque cursors with integrity protection or server-side state
When the client modifies part of a valid cursor string
Then the API rejects it per the published error schema
And never queries data using the tampered anchor or scope
```

### AC-07 — Last page and empty lists

```gherkin
Given a matching set of 5 shipments and limit 2
When the client traverses all valid pages to completion
Then the three pages contain at most 2, 2, and 1 shipment respectively
And the final page returns nextCursor null per contract
And the client stops without needing to guess totalCount
```

### AC-08 — Comparator directions stay accurate when reversed

```gherkin
Given shipments with tied createdAt and distinct IDs
And the endpoint supports createdAt ASC then shipmentId ASC
When the client uses cursors to fetch subsequent pages
Then ascending order holds across all returned items
And the seek query uses ASC predicates rather than mistakenly using DESC
```

### AC-09 — Mutable sort fields must not promise snapshots

```gherkin
Given an endpoint uses live pagination sorted by updatedAt DESC
And an unread shipment is updated so it jumps ahead of the cursor
When the client continues traversal with the old cursor
Then the API follows its published live semantics
And documentation does not promise zero omissions for mutable sort keys
```

### AC-10 — Snapshots enforce actual TTL and scope

```gherkin
Given the API issues a snapshot cursor S with a defined lifetime
And source data mutates after S is created
When the client reads pages while S remains valid
Then results obey published snapshot semantics
And the system still enforces current permissions per policy
And once S expires the API returns a clear error guiding restart
```

### AC-11 — `limit` cannot bypass resource bounds

```gherkin
Given the API has default limit 20 and max limit 100
When the client sends limit 0, 10000, or a non-numeric string
Then the API returns a validation error per contract
And does not execute an unbounded query
```

### AC-12 — Retrying GET with the same cursor

```gherkin
Given the client missed an HTTP page response due to a network error
And cursor C remains valid
When the client retries the identical GET and query context with C
Then the API does not consume or invalidate the cursor from the prior call
And the client handles results per published consistency guarantees
```

## 22. Practice Exercise: Certificate Listing API for a Learning Platform

**Context:** An online learning platform exposes:

```text
GET /v1/certificates?status=ISSUED&sort=issuedAt:desc&limit=20
```

Enterprise customers use the API to sync issued certificates. The system is multi-tenant; batch-issued certificates share **the same `issuedAt`**, certificates can be revoked, and month-end inventory exports are required.

### 22.1. Exercise Tasks

1. Define a **deterministic comparator**, specifying the tie-breaker when `issuedAt` collides.
2. Write the keyset query for the next page under `issuedAt DESC, certificateId DESC`, including tenant scope and status filter.
3. Propose the first request/response, final page response, `nextCursor` rules, and `limit` bounds.
4. List what belongs inside the cursor or server-side state; decide on TTL and integrity protection.
5. Explain what a consumer may observe during live traversal if a certificate transitions from `ISSUED` to `REVOKED`.
6. Design how to export **certificates as of month-end** without conflating it with a live cursor.
7. Specify errors when a cursor belongs to another tenant, is tampered with, or mismatches filters.
8. Propose indexes, validation rules, tied-timestamp tests, and cross-page tests.
9. Explain why a `CertificateIssued` event in a change feed does not equate to the certificate currently appearing in `status=ISSUED` today.
10. Write at least three Given–When–Then criteria covering tie-breakers, authorization, and snapshots.

### 22.2. Suggested Solution

A comparator:

```sql
ORDER BY issued_at DESC, certificate_id DESC
```

Next-page predicate:

```sql
SELECT certificate_id, issued_at, status
FROM certificates
WHERE tenant_id = :authenticated_tenant
  AND status = 'ISSUED'
  AND (
       issued_at < :last_issued_at
       OR (
           issued_at = :last_issued_at
           AND certificate_id < :last_certificate_id
       )
  )
ORDER BY issued_at DESC, certificate_id DESC
LIMIT :limit_plus_one;
```

Illustrative response:

```json
{
  "items": [
    {
      "certificateId": "cert_103",
      "issuedAt": "2026-11-27T10:00:00Z",
      "status": "ISSUED"
    },
    {
      "certificateId": "cert_102",
      "issuedAt": "2026-11-27T10:00:00Z",
      "status": "ISSUED"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "sort": "issuedAt:desc,certificateId:desc",
    "nextCursor": "opaque-next-cursor",
    "hasNextPage": true
  }
}
```

`cert_103` and `cert_102` share the same timestamp yet have distinct IDs, so the tie-breaker fixes order. For month-end exports, use a snapshot/export job or point-in-time historical store. Filtering `issuedAt <= month-end` alone **is insufficient** if certificates can later be revoked/deleted and `status` changes afterward.

### 22.3. Questions to Align with Product/Business

Should a revoked certificate remain in an export of historically issued certificates? If a learner switches organizations, which tenant views history? Can `issuedAt` change on re-issuance? Choose live status, event history, or snapshot according to purpose—**never use cursors as a substitute for those domain decisions**.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `ORDER BY createdAt DESC` alone. | Tied timestamps have non-deterministic order. | Add unique tie-breaker and seek full key tuple. |
| Storing only timestamp in cursor. | Skips same-timestamp rows after page boundary. | Store full comparator tuple in cursor. |
| `ORDER BY` differs from `WHERE` seek logic. | Pages reverse, duplicate, or skip items. | Design and test unified comparators. |
| Anchoring cursor on unreturned `limit+1` probe row. | Probe row gets skipped. | Anchor on the last **returned** row. |
| Reusing cursor across changed filters/sorts. | Traverses wrong set or leaks data. | Bind token to query context and reject mismatches. |
| Trusting `tenantId` inside token for authorization. | Token sharing/privilege escalation. | Authenticate and authorize every request. |
| Assuming Base64 is secure encryption. | Exposes internal structure/PII upon decode. | Minimal payload, integrity check, encryption/state as needed. |
| Assuming keyset equals a snapshot. | Updates/deletes/backfills still mutate membership. | Document live semantics or build real snapshots. |
| Sorting by `updatedAt` while promising zero skips/dupes. | Records jump across cursor. | Immutable sort or snapshot; state limits. |
| Treating timestamps as globally unique. | Collisions on bulk inserts/multi-replica writes. | Stable tie-breaker unique within scope. |
| Parsing opaque IDs to infer timestamps. | Couples to unpromised ID structure. | Sort by published fields. |
| Returning exact `totalCount` per live page. | Drifting counts and high query cost. | Clarify semantics, estimate, or omit count. |
| Allowing unbounded `limit`. | Huge queries and responses. | Enforce default, max, quotas, and indexes. |
| Treating `nextCursor` as a CDC checkpoint. | Misses updates and new events. | Use change feeds/event logs for change sync. |
| Skipping cursor versioning across DB/collation changes. | Old tokens seek incorrectly. | Token versioning, compatibility policy, migration tests. |
| Returning `206 Partial Content` just for paging. | Confuses with HTTP range semantics. | Use `200` with `pageInfo`/`Link` per contract. |
| Ignoring NULLs or collation rules. | Comparator diverges across environments. | Lock NULL ordering, types, and collation rules. |
| Sharing caches across tenants. | Cross-tenant data leak via cache. | Scope cache keys/policies by permissions or `no-store`. |
| Retrying same cursor and writing duplicate targets. | Consumer double-processes changing live pages. | Deduplicate downstream and checkpoint properly. |

## 24. Cursor Pagination Pre-Release Checklist

- [ ] Collection, filters, sorting, tenant scope, and per-request permissions are defined.
- [ ] Ordering is published and **strictly deterministic** with a unique tie-breaker.
- [ ] Sort keys have stable types, precision, NULL handling, and collation.
- [ ] Seek predicates match ASC/DESC or mixed sort directions accurately.
- [ ] Cursor carries or references all anchor values needed to avoid dropping tied keys.
- [ ] Anchor points to the last **returned** row, never the `limit+1` probe row.
- [ ] Clients only echo opaque cursors without parsing, editing, or crafting tokens.
- [ ] Default `limit`, max `limit`, invalid values, and duplicate params are specified.
- [ ] JSON schema or `Link` headers are defined for next and final pages.
- [ ] `nextCursor = null` / token omission is defined consistently.
- [ ] Filter, sort, scope, and page-size changes are bound/validated against the cursor.
- [ ] Cursors are validated and integrity-protected; sensitive info is never leaked via encoding.
- [ ] Authorization runs on **every page**, even while tokens remain valid.
- [ ] TTL/versioning and error codes for invalid/expired/mismatched cursors are published.
- [ ] API clarifies **live keyset**, cutoff, or **snapshot** without overpromising.
- [ ] Tests cover inserts before/after anchor, deletes, sort-key updates, and filter updates.
- [ ] "Read every item once at a point in time" needs use suitable snapshots/exports/change feeds.
- [ ] Indexes are present and query plans, p95/p99, call counts, page sizes, and deep latency are measured.
- [ ] `totalCount` (if included) defines point-in-time accuracy and cost.
- [ ] Caching, retries, deadlines, and non-credential token handling are defined.
- [ ] Tests cover multiple tenants, tied timestamps, sharding, and collation differences.
- [ ] Changes to default sort, cursor format, or DB are governed for compatibility.
- [ ] Consumers have clear guidance on stopping, restarting, error handling, and max-page loop guards.
- [ ] Acceptance tests verify correctness on **static data** and document limits under **mutating data**.

**Key takeaway:** **a cursor is reliable only when backed by a deterministic sort order defining its position**. When records can tie on timestamps, add a unique tie-breaker, write matching seek predicates, and return an opaque cursor anchored on the last returned row. Nevertheless, **cursor pagination does not automatically guarantee snapshots or exactly-once reads** when data, status, and permissions mutate. A solid API contract publishes scope, sort, filters, TTL, authorization, errors, and consistency semantics so integrating systems traverse data efficiently while protecting reliability, security, and compatibility.
