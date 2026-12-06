# Designing Opaque Cursors and Cursor Validity Scope

## 1. A Pagination Cursor Is More Than a Position in a List

A sales system provides an API to read orders from newest to oldest:

~~~http
GET /v1/orders?status=PAID&pageSize=3&sort=createdAt:desc HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <token>
~~~

Suppose the list initially contains six paid orders ordered by creation time:

| Current Order | Order | createdAt |
| --- | --- | --- |
| 1 | ord_106 | 2026-11-27T10:06:00Z |
| 2 | ord_105 | 2026-11-27T10:05:00Z |
| 3 | ord_104 | 2026-11-27T10:04:00Z |
| 4 | ord_103 | 2026-11-27T10:03:00Z |
| 5 | ord_102 | 2026-11-27T10:02:00Z |
| 6 | ord_101 | 2026-11-27T10:01:00Z |

Page 1 returns **ord_106, ord_105, ord_104**. Immediately afterward, a new order **ord_107** is created at the top of the list.

If the client requests page 2 with **offset=3**, page 2 against the updated state may start with **ord_104**. That order already appeared on page 1: the client gets **duplicate results** because positional indexes shifted. Conversely, deleting or filtering out an element near the top of the list can cause offset to skip an order.

A **cursor** expresses the traversed boundary: "the next page starts after **ord_104** in the current query's ordering," rather than "skip the first three rows of the new list." When sort keys are stable and the backend implements it properly, this approach is generally less vulnerable to inserts/deletes at the head of the list than offset.

However, new questions arise:

> Can a client take a cursor from **status=PAID** and reuse it for **status=CANCELLED**? Can a cursor be transferred between two tenants? Can the cursor value be edited to read other data? Does a cursor live forever?

Those questions define the scope of **"Designing Opaque Cursors and Cursor Validity Scope"**, in the chapter **Designing Queries, Collections, and Pagination** of the **INTEGRATION_API_FUNDAMENTALS** module. Because an API is a communication contract between systems, cursors must be designed consistently with exchanged data, request–response semantics, HTTP errors, security, reliability, performance, and compatibility.

**After this lesson, learners will be able to:**

1. Explain why a cursor should be an **opaque token** to the client, rather than an offset or a self-editable key.
2. Design a **total and deterministic** pagination order, including a tie-breaker when multiple rows share timestamps.
3. Bind cursors to **query scope**: filters, sorting, tenant/access permissions, contract version, and data/snapshot when required.
4. Choose appropriate cursor protection: server-stateful tokens, integrity-authenticated tokens, or encrypted tokens.
5. Define lifetimes, revocation, cursor errors, and safe client restart flows.
6. Test correctness across inserts/deletes/updates, retries, permission changes, multi-region reads, and cursor expiration.

## 2. What Is an Opaque Cursor?

An **opaque cursor** is a value that **the client must treat contractually as an uninterpretable string**. The client receives it from the server, stores it for the duration of the pagination session as needed, and sends it back **verbatim** when requesting the next page.

Example response contract:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_106","createdAt":"2026-11-27T10:06:00Z","status":"PAID"},
    {"id":"ord_105","createdAt":"2026-11-27T10:05:00Z","status":"PAID"},
    {"id":"ord_104","createdAt":"2026-11-27T10:04:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "hasMore": true,
    "nextCursor": "cur_v1_R4d7qM2xopaque"
  }
}
~~~

The value **cur_v1_R4d7qM2xopaque** is solely an illustrative string, not a valid token or a recommended cryptographic algorithm. Clients must use the exact value returned by the server, without relying on the **cur_v1** prefix, extracting digits, or guessing time boundaries from the token.

Next request:

~~~http
GET /v1/orders?status=PAID&pageSize=3&sort=createdAt:desc&cursor=cur_v1_R4d7qM2xopaque HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <token>
~~~

In this example, the endpoint requires the remaining query parameters to stay identical. Another design may require only **cursor** because all query parameters are encoded inside the token; either choice must be explicitly documented.

### 2.1. "Opaque" Describes the Client–Server Contract

Opaque **does not mean** the server is blind to the token's contents. The server can:

- Look up a random token in a state store.
- Decrypt an encrypted payload securely.
- Verify a signature/MAC on a payload containing sort keys and scope.
- Use a stateful backend cursor mechanism if it meets operational requirements.

What they share is that **the client must not know or depend on internal structure**. The server can change how cursors are generated while preserving the public contract, provided previously issued tokens continue working properly within their validity window.

### 2.2. Opaque Does Not Automatically Mean Confidential

An unreadable Base64 string **does not protect data**. If a payload is merely Base64URL-encoded, anyone holding the token can decode and read its contents.

Conversely, a tamper-proof signed token **can still expose its contents** if the payload is encoded rather than **confidentially encrypted**. And an unguessable token **never replaces authorization** when the server fetches data.

**Separate three properties:**

| Property | Question | Common Mechanism |
| --- | --- | --- |
| **Contractual opacity** | Must the client understand the structure? | Do not publish structure; treat token as an intact string |
| **Integrity / tamper resistance** | Can a client alter filter/tenant/lastKey in the token and still be accepted? | Secure MAC/signature or unguessable stateful token |
| **Payload confidentiality** | Can a token holder read IDs/filters/timestamps inside? | Authenticated encryption (AEAD) or server-side state only |

## 3. Cursors Differ from Offset, Page Number, and Database Cursors

### 3.1. Offset Relies on Counting Skipped Rows

~~~http
GET /v1/orders?limit=50&offset=100 HTTP/1.1
~~~

Common meaning: skip the first 100 rows in the current order, then fetch 50 rows. Simple, yet carries risks:

- Inserts/deletes near the head while paging cause duplicates or skips.
- Deep `OFFSET` can force the database to read/sort/skip many rows.
- Page numbers cannot stay stable when the dataset mutates continuously.
- Sorts lacking a total order can yield shifting results even on static data.

Offset is not "always wrong": it fits small, near-static datasets, snapshot reports, or UIs needing direct jumps to page N. Just weigh semantics and load.

### 3.2. Keyset/Seek Pagination Uses the Keys of the Last Returned Row

With sort **createdAt DESC, id DESC**, the server can record the key pair of the last row on the previous page: **(2026-11-27T10:04:00Z, ord_104)**. The next page fetches only rows **coming after this key pair** in the same ordering.

This is typically called **keyset pagination** or **seek pagination**. An opaque cursor may embed or map to that key pair. Yet **an opaque cursor does not force the backend to use keyset**: the server can use snapshots or stateful cursors. These are related concepts, not identical ones.

### 3.3. A Database Cursor Is Not Necessarily an API Cursor

A database may support cursors scoped to a single transaction/connection. Never interpret an HTTP cursor as a DB object holding an open connection across multiple HTTP requests.

Keeping transactions and connections open for minutes while users click through pages ties up resources, pins old snapshots, and harms scalability. APIs should generally **externalize continuation state into a secure token or TTL-bounded server state** rather than letting clients pin long-lived DB transactions.

## 4. Before Having a Cursor, Define the Result Order

A cursor is meaningful only when the server knows unambiguously **"which row comes after which row."**

Suppose three orders share the exact same creation timestamp:

| createdAt | id |
| --- | --- |
| 2026-11-27T10:04:00Z | ord_104 |
| 2026-11-27T10:04:00Z | ord_103 |
| 2026-11-27T10:04:00Z | ord_102 |

If the API only uses:

~~~sql
ORDER BY created_at DESC
~~~

then the order among the three rows sharing `created_at` **is not fully determined**. The database may return them in varying orders across runs, especially when execution plans, indexes, or node counts change.

The standard solution is a **compound sort key**:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

where **id** must be unique within the queried dataset. When comparable with no duplicate **(createdAt, id)** pairs, the order becomes **total** across rows in that scope.

### 4.1. Tie-Breakers Matter More Than "Timestamps Are Precise Enough"

Even at microsecond resolution, two records can share identical timestamps due to batch imports, clocks, or application-assigned values. Never rely on low collision probability to skip a tie-breaker.

**Good:** **ORDER BY created_at DESC, id DESC**, with comparable, unique IDs.

**Insufficient:** **ORDER BY created_at DESC**, whenever `created_at` can collide.

**Unstable:** **ORDER BY RANDOM()** or any function whose output changes across requests when multi-call pagination is desired.

### 4.2. Mutable Sort Columns Are a Distinct Risk

Using **updatedAt DESC** lets a newly edited order jump to the top while the client is paging. Keyset reduces shifting caused by head inserts/deletes, yet **cannot prevent duplicates or omissions when a row's sort key mutates**.

Hence choosing immutable keys like **createdAt** plus ID is easier to reason about for historical lists. If business needs require sorting by mutable columns like **amount** or **updatedAt**, document consistency limits and consider snapshots or alternative mechanisms.

### 4.3. NULLs, Data Types, and Collation Also Determine Order

If sort fields can be **null**, publish whether nulls sort first or last and ensure cursor encoding handles nulls. For string sorts, collation, Unicode normalization, and case sensitivity can change order across DBs and versions.

**Never use a comparison differing from `ORDER BY`**: the keyset predicate must share identical ordering semantics, including NULLS FIRST/LAST, collation, and tie-breaker.

## 5. From Page 1 to Next Pages via Keyset

Suppose the endpoint filters **status=PAID**, **sort=createdAt:desc**, with **id** as tie-breaker.

### 5.1. Page 1 Query

~~~sql
-- PostgreSQL-style SQL example, with bound parameters.
SELECT id, created_at, status, customer_id
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

If the client requests **pageSize=3**, the server reads up to **4 rows** (**pageSize + 1**) to detect whether another item exists in the query result.

Suppose the server receives 4 rows:

~~~text
ord_106, ord_105, ord_104, ord_103
~~~

The server returns the **first 3 rows**. The anchor for the next cursor must be **the last row actually returned to the client**, namely **ord_104**, not the extra probe row **ord_103**.

### 5.2. Next-Page Query

With descending sort on **(createdAt, id)**:

~~~sql
SELECT id, created_at, status, customer_id
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
    created_at < :after_created_at
    OR (
      created_at = :after_created_at
      AND id < :after_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

**after_created_at** and **after_id** come from the server-validated cursor, never directly from arbitrary client-edited values.

If the database supports tuple comparison with matching semantics, the predicate can be written concisely:

~~~sql
AND (created_at, id) < (:after_created_at, :after_id)
~~~

This shorthand applies only when data types, collation, null handling, and sort directions permit consistent comparison. With mixed sort directions across columns, or NULLS FIRST/LAST, build the exact matching predicate; never mechanically copy **<**.

### 5.3. Returning Results with Tied `createdAt`

Suppose page 1 ends with:

~~~json
{
  "id": "ord_103",
  "createdAt": "2026-11-27T10:04:00Z"
}
~~~

Another row **ord_102** exists with the same timestamp. The predicate:

~~~sql
created_at < :after_created_at
OR (created_at = :after_created_at AND id < :after_id)
~~~

still includes **ord_102** because **ord_102 < ord_103** under the example's ID ordering. Using only **created_at < :after_created_at** would **skip** `ord_102`.

### 5.4. Do Not Flip Sort Direction Between Pages

If page 1 uses **createdAt DESC** and page 2 switches to **createdAt ASC**, "after" changes meaning. Cursors must bind to the original query order or be rejected when clients change sort.

## 6. `hasMore`, `nextCursor`, and Page Boundaries

Example response:

~~~json
{
  "items": [
    {"id":"ord_106","createdAt":"2026-11-27T10:06:00Z"},
    {"id":"ord_105","createdAt":"2026-11-27T10:05:00Z"},
    {"id":"ord_104","createdAt":"2026-11-27T10:04:00Z"}
  ],
  "pageInfo": {
    "pageSize": 3,
    "hasMore": true,
    "nextCursor": "cur_v1_R4d7qM2xopaque"
  }
}
~~~

### 6.1. Rules to Align On

- **items** contains rows permitted by filters and access permissions.
- **pageSize** reflects the requested max items or the server-applied page size per contract; name it clearly.
- **hasMore** indicates at least one subsequent row existed at **query time** under the active snapshot/consistency model.
- **nextCursor** is the opaque value generated by the server from the **last row actually returned**.
- When no more pages remain, return **hasMore=false** and **nextCursor=null** or omit `nextCursor` per published schema.

### 6.2. Using `LIMIT pageSize + 1` Properly

If the backend fetches **pageSize + 1 rows**, the server knows another row exists in that query result. It emits only the **first pageSize rows** and creates the cursor from the **last emitted row**.

**Wrong:** anchoring the cursor on the `(pageSize+1)`-th row. The client never received that row, so continuing past it skips that item.

**Wrong:** returning **hasMore=true** merely because `pageSize` rows were fetched. That could be the exact end of the list; read one extra row or use an equivalent check to be certain.

**Note:** filtering permissions **after** applying `LIMIT` in the DB can yield fewer than `pageSize` items or inaccurate `hasMore`. Apply filters and authorization inside the authoritative query, or use bounded backfill-and-stop logic.

### 6.3. Dataset Mutating After `hasMore` Is Computed

`hasMore` is not a promise that the next request will definitely find items; rows could be deleted or lose permissions before the next call. Conversely, `hasMore=false` can precede new creations. Clients should handle empty trailing pages or early termination per contract.

## 7. What Does Cursor "Validity Scope" Include?

A cursor is meaningful only when the server knows **which query, which caller, which dataset, and which point in time produced it**.

Suppose a cursor was generated by:

~~~http
GET /v1/orders?status=PAID&customerId=cus_8&pageSize=50&sort=createdAt:desc HTTP/1.1
Authorization: Bearer <tenant-a-user-token>
~~~

Ask:

- If the client changes **status=PAID** to **CANCELLED**, is the cursor still valid?
- If **customerId=cus_8** changes to **cus_9**, could results be skipped or leaked?
- If sort switches from `createdAt DESC` to `amount ASC`, what does `afterKey` mean?
- If the caller switches from tenant A to tenant B, is the token rejected?
- If the user loses access to `cus_8` after page 1, are permissions re-checked?
- If the client waits 24 hours after data retention purged rows, is the token still supported?
- If the backend migrates data between regions/shards, is enough info present to continue?

**A scope policy table** might look like:

| Component | Recommended Binding / Check | Reason |
| --- | --- | --- |
| API / collection | **orders** or query identifier | Prevent using an orders cursor on invoices |
| API version / cursor format version | **v1** and compatibility rules | Backend knows how to decode token |
| Filters | Normalized `status`, `customerId`, `createdFrom`/`createdTo`... | Prevent reusing anchor on a different query |
| Sort | Column set, directions, and tie-breaker | `afterKey` has meaning only under one order |
| Tenant / data partition | Trusted tenant/dataset scope identity | Prevent multi-tenant mixing |
| Principal or auth scope | Per product security requirements | Prevent passing tokens as access credentials |
| Page size | Bind or allow changes under explicit rules | Avoid accidental semantics shift across pages |
| Projection / include | Per contract choice | Prevent schema mismatch or query alteration |
| Snapshot / watermark | When corresponding consistency is guaranteed | Identifies the traversable result set |
| `issuedAt` / `expiresAt` | TTL / expiration | Bounds validity window and state storage cost |
| Backend / index generation | When index rebuilds can invalidate anchors | Know when to reject and prompt restart |

Not **every** cursor must lock **every** row in this table. For example, a key-only cursor may allow changing `pageSize` if designed for it. What matters is a **reasoned, safe, consistent, published policy** rather than whatever happened to sit inside a token payload.

## 8. Binding Cursors to Filters: Avoiding Resuming in a Different List

Page 1:

~~~http
GET /v1/orders?status=PAID&customerId=cus_8&pageSize=20&sort=createdAt:desc HTTP/1.1
~~~

Next page mutated by client:

~~~http
GET /v1/orders?status=CANCELLED&customerId=cus_8&pageSize=20&sort=createdAt:desc&cursor=cur_v1_R4d7qM2xopaque HTTP/1.1
~~~

If the server takes an anchor from **PAID** and queries **CANCELLED**, the anchor does not mark what was already read in the new list. `CANCELLED` orders "newer" than that anchor could be silently skipped despite never having been seen.

### 8.1. Two Common Contract Patterns

**Option A — Client resends original parameters.**

~~~http
GET /v1/orders?status=PAID&customerId=cus_8&sort=createdAt:desc&pageSize=20&cursor=<opaque> HTTP/1.1
~~~

The server verifies those parameters **match the scope recorded in the cursor**. On mismatch, return an invalid cursor/query error.

**Option B — Cursor carries all necessary query info.**

~~~http
GET /v1/orders?cursor=<opaque> HTTP/1.1
~~~

The server restores filters/sort/page size from the token or stored state. Some APIs forbid passing extra filters alongside `cursor` to avoid ambiguity.

Both patterns work. Pick one and specify **which parameters are required, ignored, allowed to vary, or cause rejection**.

### 8.2. Hash of the Canonicalized Query

One stateless-token option embeds **queryFingerprint**—a digest of the canonicalized query—in the token:

~~~json
{
  "v": 1,
  "collection": "orders",
  "sort": "createdAt:desc,id:desc",
  "queryFingerprint": "digest-of-canonical-query",
  "after": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  }
}
~~~

This is an **illustrative logical payload**, **not a safe public cursor if merely Base64-encoded and sent out**. Production systems must protect integrity and consider payload confidentiality.

**The fingerprint must cover all conditions affecting the result set**, such as tenant scope, `status`, `customerId`, `createdFrom`/`createdTo`, and `include`/visibility when they affect queries. Never use an unauthenticated custom hash as a substitute for authorization or a MAC.

## 9. Canonicalizing Queries Before Binding Cursors

Two URIs that look different can share identical logical meaning:

~~~text
/v1/orders?status=PAID&customerId=cus_8&pageSize=20
/v1/orders?customerId=cus_8&pageSize=20&status=PAID
~~~

If **query parameter order** is insignificant for the endpoint, they should produce the same canonical form for cursor binding. Be careful, however: **query parameters can repeat**, and many APIs treat array order or list joining as significant; never sort or rewrite everything without checking semantics.

### 9.1. Canonicalization Rules Must Be Defined

Contractual canonicalization might:

1. Parse query per published URI syntax and encoding rules.
2. Validate supported parameter names; reject unknowns if policy requires.
3. Apply defaults deterministically, such as **status=ALL** when omitted.
4. Normalize timestamps to one representation, e.g., UTC in a published format.
5. Normalize enum values per policy **without dangerously lowercasing blindly**.
6. For order-independent set filters, sort normalized elements; for ordered list filters, preserve order.
7. Handle duplicate parameters explicitly (**reject / first / last / list**), never leaving it to parser quirks.
8. Build a structured canonical representation, then hash/sign or store alongside the cursor.

### 9.2. Three Common Canonicalization Mistakes

- **pageSize=020** and **pageSize=20** mean the same if parsed as integers; do not hash raw strings and treat them as different unless exact spelling is required.
- **customerId=cus_8** and **customerId=CUS_8** must not be equated if IDs are case-sensitive.
- **createdFrom=2026-11-27T09:00:00Z** and **2026-11-27T16:00:00+07:00** represent the same instant; if the domain uses instants, canonicalize accordingly. Local offset-free date/times are a different case.

**Conclusion:** "Matching query" means **matching normalized query semantics**, not necessarily byte-identical URL strings.

## 10. Tenant, Identity, and Permissions Form a Separate Security Scope

In multi-tenant APIs, cursors must never cross data boundaries:

~~~text
Tenant A -> GET /orders -> cursor A
Tenant B -> GET /orders?cursor=<cursor A> -> must be rejected or handled safely
~~~

### 10.1. Tenant Scope Must Come from a Trusted Context

Do not rely on:

~~~json
{
  "tenantId": "tenant-a"
}
~~~

inside a client-modifiable token to "prove" the caller belongs to tenant A. Derive the authorized tenant from **credentials/authorization context** and bind the cursor to that scope.

Even when a cursor carries a valid MAC proving server issuance, **that does not prove the current sender is authorized to read the data**.

### 10.2. Bind to Principal or to Role/Scope?

Options exist:

| Binding Choice | Advantages | Costs / Limitations |
| --- | --- | --- |
| **tenantId** | Lets users within the same tenant share cursors per policy | Must still re-verify fine-grained permissions of current user |
| **principalId** | Restricts cursor sharing across users | Unsuitable if workflows hand off between service accounts; requires identity rotation handling |
| **authorization scope / permission version** | Detects significant permission changes | Complex role/version design and frequent invalidations |
| **Re-check auth on every call only** | Simplifies tokens and always re-evaluates | Must still block reusing cursor on other queries or leaking cross-tenant info |

No single option fits every organization. APIs handling sensitive data may bind tightly to principal and policy version. Lower-sensitivity internal APIs may bind tenant/query and check permissions per request.

**Regardless of choice, permissions must be re-checked on the current request.** A cursor is never an "authentication bypass ticket."

### 10.3. Permission Revocation Mid-Pagination

Suppose a user reads page 1 of **customerId=cus_8**, and then their permission is revoked. Page 2 **must not keep returning data merely because the cursor TTL has not expired**.

The server may:

- Return **403** or **404** per existence-disclosure policy.
- Return a cursor-scope-invalid error, ensuring no unauthorized object/permission details leak.
- Require the client to re-query once proper permissions are restored.

Never include raw role claims or internal permission lists in error messages to "explain" why a cursor was revoked.

## 11. Page Size Is Part of the Validity Contract

Suppose page 1 uses **pageSize=20**, and page 2 changes to **pageSize=100**.

**Two valid designs exist:**

1. **Bind `pageSize`** into the cursor. Clients must keep the same size until traversal ends; changing it triggers an error.
2. **Allow changing `pageSize`** within bounds while preserving `afterKey`/filter/sort; the server fetches the new row count without shifting the logical anchor.

The second works well for keyset pagination because "after row X" is independent of how many rows follow. For stateful snapshot paging or tokens holding internal offsets, changing `pageSize` can alter semantics—so never enable it accidentally.

### 11.1. Can the Server Clamp or Must It Reject?

You might specify:

~~~text
default pageSize: 50
min pageSize: 1
max pageSize: 200
~~~

If a client sends **pageSize=10000**, the API may return **400/422** per policy or clamp to 200 if published. When clamping, responses should return **effectivePageSize** or explicitly show the applied size; never let callers assume all 10,000 items were delivered.

### 11.2. Never Treat `pageSize` as a Guaranteed Returned Count

Even with `pageSize=50`, the final page may contain 7 items. In systems with post-fetch permission filtering or sharding, fewer than 50 items may appear before termination per policy; keep clients from assuming **"fewer than 50 means end-of-list"** when the contract relies on `nextCursor`/`hasMore`.

## 12. Cursor Lifetime, Expiration, and Revocation

Cursors should not remain valid indefinitely by default.

### 12.1. Reasons Cursors Expire

- Server-side stateful token TTL elapsed and state was purged.
- Dataset snapshot or point-in-time view exceeded retention.
- Backend upgrade retired support for legacy cursor formats.
- Index/collection rebuild invalidated prior continuation anchors.
- Access permissions or tenant scope changed.
- Data retention purged records needed for continuation.
- Signing keys were rotated/revoked per security policy.
- Client exceeded the maximum allowed window to traverse a result set.

### 12.2. Expose `issuedAt`/`expiresAt` or Just TTL?

Example logical state:

~~~json
{
  "issuedAt": "2026-11-27T09:00:00Z",
  "expiresAt": "2026-11-27T09:15:00Z",
  "cursorVersion": 1
}
~~~

This is **illustrative internal/token metadata**, not a mandatory HTTP standard. With stateful tokens, TTL can live in DB/cache; clients need not inspect `expiresAt`.

If clients need to anticipate deadlines, the API can expose **cursorExpiresAt** in `pageInfo` or document a maximum TTL. No need to expose internal token format just to publish validity windows.

### 12.3. Sliding vs. Fixed Expiration

Two policies exist:

- **Fixed TTL:** the pagination chain stays valid only until a fixed deadline from initiation. Easy to bound resources and snapshots.
- **Sliding TTL:** each valid page read extends the deadline; convenient for slow readers, though requiring an absolute cap to avoid unbounded state retention.

If renewal is supported, clarify whether old tokens stay valid, how new tokens are issued, and what absolute cap applies.

### 12.4. Expiration Requires Machine-Readable Errors

Response may be:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/cursor-expired",
  "title": "Cursor has expired",
  "status": 410,
  "code": "CURSOR_EXPIRED",
  "action": "RESTART_QUERY"
}
~~~

**410 Gone** is merely one design choice for expired cursors, not a universal HTTP mandate for all cursor APIs. Some APIs use **400 Bad Request** or **422** with **CURSOR_EXPIRED**. What matters is consistently distinguishing tampered cursors, scope mismatches, and TTL expirations when safe to disclose.

Upon expiration, clients typically **restart from page 1** with the current query rather than trying to edit timestamps or IDs inside the token.

## 13. HMAC-Authenticated Cursors and Data Confidentiality

A stateless token may carry a logical payload:

~~~json
{
  "v": 1,
  "queryId": "orders",
  "tenantScope": "tenant-a",
  "queryFingerprint": "sha256-of-canonical-query",
  "sort": "createdAt:desc,id:desc",
  "after": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  },
  "issuedAt": 1795770000,
  "expiresAt": 1795770900
}
~~~

**This payload only illustrates what information the server may need.** Never put raw JSON onto a query string and treat it as a protected cursor.

### 13.1. Payload + MAC

A typical design:

~~~text
canonicalPayload = serializeDeterministically(payload)
payloadPart = base64url(canonicalPayload)
mac = HMAC-SHA256(secretKey, domainSeparator || payloadPart)

token = "cur1." + keyId + "." + payloadPart + "." + base64url(mac)
~~~

**This is architectural pseudocode, not a complete cryptographic specification.** Implement using vetted cryptographic libraries, unambiguous serialization, token size bounds, key rotation, and domain separation against cross-token confusion.

The server verifies the MAC in constant time, then checks **v, expiresAt, tenant, permissions, query scope, and sort keys** before using any `afterKey` in queries.

**HMAC protects integrity and issuer authenticity**, not confidentiality. Anyone holding the token can Base64URL-decode and inspect tenant, timestamps, IDs, or filters if stored in plaintext.

### 13.2. Consider AEAD When Payloads Hold Sensitive Data

If exposing **customerId**, tenant, index structure, sensitive filters, or internal keys is unacceptable, use:

- **Stateful random tokens** storing the payload server-side; or
- **Authenticated encryption** (AEAD) via a vetted library, with proper nonce, key, associated data, and version management.

Never invent custom XOR, Caesar shifts, homemade "encrypt then Base64," or compression-only obfuscation. **Encryption without integrity authentication** leaves tokens dangerously malleable.

### 13.3. Never Use Cursors as Bearer Authorization Tokens

Even when signed and unguessable, the server must still authenticate the current caller, verify tenant/resource permissions, and apply filters. If user A sends a token to user B, **B does not gain permission to view A's orders**.

### 13.4. Bound Resources Before Decoding/Parsing

A client could send a multi-megabyte cursor or a decompression bomb. Before verifying/decrypting/deserializing:

- Cap cursor length.
- Restrict character set and segment count.
- Cap decoded payload size.
- Never echo raw tokens in error responses.
- Catch decode/verify errors cleanly without leaking unhandled exceptions.
- Use safe parsing libraries immune to parser DoS.

## 14. Stateful Cursors: Random Tokens and Server-Side State

Alternatively, the server issues an unguessable random token:

~~~text
cur1.5Pq9kS2tR7nH8mX4
~~~

And stores state keyed by the token or its hash:

~~~json
{
  "cursorId": "server-state-42",
  "collection": "orders",
  "tenantScope": "tenant-a",
  "queryFingerprint": "digest-of-canonical-query",
  "after": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  },
  "expiresAt": "2026-11-27T09:15:00Z"
}
~~~

### 14.1. Advantages

- Reveals zero internal payload to clients.
- Allows instant cursor revocation by deleting state.
- Stores large snapshot/iterator metadata without bloating URL tokens.
- Easy to swap backend implementation without changing public tokens.

### 14.2. Costs

- Requires durable/available state storage for the TTL.
- Multi-region scaling needs shared access or sticky routing to state.
- Active cursor volume can grow large; requires quotas and garbage collection.
- Cache evictions can invalidate unexpired cursors.
- If every page request hits both DB and state cache, measure latency and cost.

**Neither strategy is universally optimal.** Stateless avoids state storage yet produces longer tokens harder to revoke individually. Stateful eases snapshots/revocation yet demands state infrastructure and quotas.

## 15. Is a Cursor a Snapshot or Just a Traversal Position?

This is the single most common misunderstanding about **data validity scope**.

### 15.1. Live Keyset Queries Are Not Snapshots

Suppose page 1 returns the newest orders. Before page 2:

- A new order is inserted ahead of the anchor.
- An older order is deleted.
- An order transitions from PAID to CANCELLED.
- An order's `createdAt` changes during migration/import.
- Caller permissions change.

Keyset only defines **which rows follow the anchor** at execution time. It does not automatically freeze the entire list as of page 1.

**Never promise "zero omissions, zero duplicates despite updates" merely because you use cursors.** That guarantee requires explicit data/snapshot mechanics and mutation constraints.

### 15.2. How Do Immutable Sort Keys Help?

When **createdAt** and **id** are immutable, the list is append-only, and filter attributes don't mutate, keyset behaves cleanly:

- Newly arriving rows newer than the passed anchor do not intrude into later pages.
- Previously returned rows do not shift behind the anchor via key edits.
- Traversal continues toward older rows without offset-shift drift.

Yet **deletions**, **filter-status changes**, or **permission changes** still mutate the result set. State guarantees with explicit conditions.

### 15.3. When Exact Snapshots Are Needed

Workflows like **exporting all transactions in a period for reconciliation** require a fixed set to prevent omissions/duplicates. Options:

1. **Snapshot materialization:** build an ID/result list at initiation and store it for a TTL.
2. **Point-in-time search snapshot:** use backend PIT/scroll contexts with TTL and resource caps.
3. **Read version / snapshot ID:** query an immutable data version or managed MVCC snapshot.
4. **High-watermark:** lock an upper boundary at start, if the model guarantees related fields are immutable and backfills cannot violate it.

**High-watermark does not automatically equal a snapshot.** Locking **createdAt <= firstPageTime** still lets backfilled historical timestamps slip in later; status updates or deletes still alter results. Strict snapshot guarantees require genuinely locking the dataset or read version.

### 15.4. Snapshot Costs and Constraints

- Storing large ID lists consumes storage.
- Long-lived MVCC snapshots/transactions can hinder vacuum/retention.
- Search PITs carry TTLs and resource limits.
- Deleted records or revoked permissions still need policy: may the snapshot keep serving them?
- Multi-region/sharded stores may not support global snapshots easily.

**Prefer precise contract guarantees**: live-consistent, read-committed keyset, bounded snapshot, or async export job. Avoid vague "consistent" claims without defining scope.

## 16. Inserts, Deletes, and Updates: Comparing Three Scenarios

### 16.1. Insert New Row at Top of List

Page 1: **106, 105, 104**. Then newer **107** is inserted. Keyset page 2 resumes **after 104**, returning **103, 102, 101**—avoiding the duplicate `104` seen with `offset=3`.

However, the client **misses 107** in this traversal, matching traversal past the head of a live list. If the client needs everything from start-time to end-of-dataset accurately, define snapshots/watermarks.

### 16.2. Delete an Unread Row

If **ord_103** is deleted before page 2, page 2 returns **ord_102, ord_101**. The cursor remains valid, though **hasMore** and item count change. Never treat "fewer items than `pageSize`" as a server error.

### 16.3. Update a Row Changing Sort/Filter

If an order changes **status=PAID → CANCELLED**, it drops out of the PAID query. If another changes **CANCELLED → PAID** with an older `createdAt` than the anchor, it can appear on a later page despite not being in the initial set.

Under **updatedAt DESC**, a row seen on page 1 that is updated jumps to the top and won't reappear on later pages; an unseen row jumping ahead of the anchor can be skipped in the sequence. Under other models, sort mutations can cause rows to be seen twice.

**Signing tokens cannot prevent this.** Signatures protect cursors from tampering, not datasets from mutating.

## 17. Forward and Backward Cursors: Do Not Guess `prevCursor`

An API may support **forward-only** navigation via `nextCursor`, which suffices for streaming and historical traversal.

If **prevCursor** is supported, define the reverse ordering logic:

~~~text
nextCursor: fetch rows "after" the anchor in official order.
prevCursor: fetch rows "before" the anchor in official order,
            typically querying reversed sort and reversing the result array.
~~~

### 17.1. Cursor Direction Is Part of Scope

Tokens may need:

~~~json
{
  "direction": "next",
  "sort": "createdAt:desc,id:desc",
  "anchor": {
    "createdAt": "2026-11-27T10:04:00Z",
    "id": "ord_104"
  }
}
~~~

Never send `nextCursor` to a backward endpoint if the backend interprets boundaries differently. **Direction** and anchor conventions belong to the token version/contract.

### 17.2. Client-Side Cursor History Stack

For "Back" buttons in UIs, clients can keep a stack of prior page tokens and re-fetch previous pages per policy. However, on **live datasets**, re-calling an earlier cursor does not necessarily yield the same items; exact back-navigation requires snapshots.

### 17.3. Never Promise "Jump to Page N" with Sequential Cursors

Opaque cursors do not let clients synthesize page 100 tokens. If **random page access** is needed, consider another endpoint/filter or snapshot + index rather than encouraging clients to decode cursors and increment offsets.

## 18. HTTP Statuses and Error Contract for Cursors

Client-supplied cursors are **untrusted input** requiring validation and machine-readable errors. An error contract might distinguish:

| Scenario | Example Status | Public Error Code | Client Action |
| --- | --- | --- | --- |
| Malformed / unverifiable cursor | **400 Bad Request** | **INVALID_CURSOR** | Discard token, restart if appropriate |
| Cursor created for different filter/sort | **400** or **409** per contract | **CURSOR_SCOPE_MISMATCH** | Use original query or restart |
| Cursor TTL expired | **400** or **410 Gone** | **CURSOR_EXPIRED** | Restart |
| Legacy cursor format retired | **400/410** per contract | **CURSOR_UNSUPPORTED_VERSION** | Restart / upgrade client if needed |
| Another tenant's cursor | **400/403/404** per security policy | Safe generic code | Never leak other tenant's data |
| Caller lost collection access | **403** or **404** | **ACCESS_DENIED** or existence-hiding code | Stop accessing |
| `pageSize` out of bounds | **400/422** per contract | **INVALID_PAGE_SIZE** | Use allowed bounds |
| Backend temporarily down | **503** or gateway error | **SERVICE_UNAVAILABLE** | Bounded retry per policy |
| Page request rate-limited | **429** | **RATE_LIMIT_EXCEEDED** | Back off, honor `Retry-After` |

**No single HTTP status is universally mandated for "cursor expired."** These are design choices; what matters is consistency across status, code, action, disclosure policy, and docs.

### 18.1. Safe Problem Details

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_cursor_42

{
  "type": "https://api.example.test/problems/invalid-cursor",
  "title": "Unable to continue pagination",
  "status": 400,
  "code": "INVALID_CURSOR",
  "requestId": "req_cursor_42",
  "action": "RESTART_QUERY"
}
~~~

**code/requestId/action** are example API extensions built on **RFC 9457 Problem Details**. Never echo the received token or decoded payload into error responses.

### 18.2. When to Avoid Overly Specific Error Distinctions

If another tenant's token has a valid MAC yet the caller lacks permission, a public error saying **"tenant scope mismatch: tenant-b"** leaks information. Return a generic **INVALID_CURSOR** or `404`/`403` per policy publicly, while logging granular reasons internally for investigation.

### 18.3. Do Not Return `500` for Bad Cursors

A tampered or expired token is invalid contractual input, not a reason to throw an unhandled exception returning **500 with a stack trace**. Catch decode/verify/scope/expiry failures and map them cleanly to safe public errors.

## 19. Example of an API with a Clear Cursor Contract

### 19.1. Page 1

~~~http
GET /v1/orders?status=PAID&sort=createdAt:desc&pageSize=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_106","createdAt":"2026-11-27T10:06:00Z","status":"PAID"},
    {"id":"ord_105","createdAt":"2026-11-27T10:05:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "pageSize": 2,
    "hasMore": true,
    "nextCursor": "cur_v1_demoA"
  }
}
~~~

### 19.2. Next Page

~~~http
GET /v1/orders?status=PAID&sort=createdAt:desc&pageSize=2&cursor=cur_v1_demoA HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ord_104","createdAt":"2026-11-27T10:04:00Z","status":"PAID"},
    {"id":"ord_103","createdAt":"2026-11-27T10:03:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "pageSize": 2,
    "hasMore": true,
    "nextCursor": "cur_v1_demoB"
  }
}
~~~

### 19.3. Final Page

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ord_102","createdAt":"2026-11-27T10:02:00Z","status":"PAID"},
    {"id":"ord_101","createdAt":"2026-11-27T10:01:00Z","status":"PAID"}
  ],
  "pageInfo": {
    "pageSize": 2,
    "hasMore": false,
    "nextCursor": null
  }
}
~~~

Note: **cur_v1_demoA** and **cur_v1_demoB** are not real tokens. They illustrate the **request–response relationship**, not an internal format. Clients must never craft next tokens from order names or page counts.

### 19.4. Commitments Still Needed in Docs

- Is a cursor restricted to the **same tenant and query** or shareable?
- Does **sort=createdAt:desc** implicitly append **id DESC**?
- When `pageSize` changes, does the token remain valid?
- How long does a cursor live; does the client learn `expiresAt`?
- Is consistency live keyset or snapshot?
- When expired or scope-mismatched, what status and code apply?
- Is `prevCursor` supported or only `nextCursor`?
- Is exact `totalCount` guaranteed across pages?
- What happens when data mutates or permissions are revoked?

Never write just one sentence saying "cursor is a token for the next page" and leave all those questions undefined.

## 20. Describing Cursors as Opaque Data in OpenAPI 3.1

Abbreviated specification example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Collection API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: List orders via cursor
      description: >
        Cursor is an opaque token. Clients must not parse,
        modify, or reuse it with different filters/sorts. Cursors
        expire and authorization is checked on every request.
        Default sort is createdAt DESC, id DESC.
        This is live keyset pagination with no snapshot guarantee.
      parameters:
        - in: query
          name: status
          schema:
            type: string
            enum: [PAID, CANCELLED, PENDING]
          description: Value must remain unchanged across pages.
        - in: query
          name: sort
          schema:
            type: string
            enum: ['createdAt:desc']
            default: 'createdAt:desc'
          description: Server uses id DESC as tie-breaker.
        - in: query
          name: pageSize
          schema:
            type: integer
            minimum: 1
            maximum: 200
            default: 50
          description: >
            Page size may vary across calls within 1-200
            under the example API policy.
        - in: query
          name: cursor
          schema:
            type: string
            minLength: 1
            maxLength: 2048
          description: >
            Opaque server-issued token. Do not decode or edit;
            use only to continue the same query and permission scope.
      responses:
        '200':
          description: A page of data.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Invalid cursor or query parameters.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Insufficient permissions to read dataset.
        '410':
          description: Cursor expired per example policy.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Rate limit exceeded.
        '503':
          description: Service temporarily unavailable.
components:
  schemas:
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderSummary'
        pageInfo:
          $ref: '#/components/schemas/PageInfo'
    OrderSummary:
      type: object
      required: [id, createdAt, status]
      properties:
        id:
          type: string
        createdAt:
          type: string
          format: date-time
        status:
          type: string
    PageInfo:
      type: object
      required: [pageSize, hasMore, nextCursor]
      properties:
        pageSize:
          type: integer
          minimum: 1
          maximum: 200
        hasMore:
          type: boolean
        nextCursor:
          type: [string, 'null']
          description: >
            Opaque token for the next page; null when no more
            rows match the executed query.
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        action:
          type: string
~~~

### 20.1. What Can OpenAPI Express?

- Query parameters **cursor**, `pageSize`, `status`, `sort`, and bounds.
- Schemas for **items/pageInfo/nextCursor**.
- Status/error schemas for invalid/expired cursors.
- "Opaque" description and filter/sort/tenant scope.
- Token length bounds protecting parsers and infrastructure.

### 20.2. What Does OpenAPI Not Prove Automatically?

- That keyset predicates match `ORDER BY`.
- That tokens use secure MAC/AEAD and proper key management.
- That permissions/tenant are re-checked on every request.
- That snapshots are genuinely preserved if promised.
- That tokens/PII do not leak in logs, caches, or URLs.
- That the backend does not skip rows on tied sort keys.
- That older clients handle newer cursor versions.

Those require implementation, tests, load testing, and security verification.

## 21. Practicing with `curl` and Verifying Continuation Requests

**api.example.test** is an example address; replace with your authorized staging or lab endpoint. Never call production with real tokens just to inspect logs.

### 21.1. First Page

~~~bash
curl -i --get 'https://api.example.test/v1/orders' \
  --data-urlencode 'status=PAID' \
  --data-urlencode 'sort=createdAt:desc' \
  --data-urlencode 'pageSize=50' \
  -H 'Accept: application/json'
~~~

When an endpoint requires `Authorization`, supply tokens safely via your environment's secure mechanism; never print or commit tokens into docs or debug logs.

### 21.2. Next Page with Server-Returned Cursor

~~~bash
curl -i --get 'https://api.example.test/v1/orders' \
  --data-urlencode 'status=PAID' \
  --data-urlencode 'sort=createdAt:desc' \
  --data-urlencode 'pageSize=50' \
  --data-urlencode 'cursor=cur_v1_R4d7qM2xopaque' \
  -H 'Accept: application/json'
~~~

**--data-urlencode** safely encodes cursors containing special characters inside query parameters instead of manual string concatenation.

### 21.3. When Debugging, Do Not Try to "Decode the Token"

Use **curl -i** to inspect status, `Content-Type`, and body. Use **curl -v** when checking request target/headers, remembering URLs with cursors and `Authorization` appear in traces. **Redact cursors and secrets** before sharing logs.

If the response reports **INVALID_CURSOR**, check:

1. Did the client send the token verbatim, or was it double-URL-decoded or truncated?
2. Did `status`/`customerId`/`sort`/`pageSize` change against policy?
3. Did the token TTL expire?
4. Did the client switch tenant or user?
5. Did an older backend version/region fail to understand a newer token?
6. Was a token copied accidentally from a different endpoint?
7. Did a gateway/proxy cap URL length or rewrite queries?

Diagnose using **HTTP status, error code, `requestId`, and protected logs**, never dumping raw decoded payloads into public tickets.

## 22. Security: Cursors in URLs, Logs, Browsers, and Caches

Cursors usually travel via **query strings**, appearing in many places:

~~~text
Client -> Browser history -> Reverse proxy access logs
       -> API gateway -> Application logs -> Tracing
       -> Monitoring / APM -> Screenshot / support ticket
~~~

If a cursor embeds IDs, sensitive filters, or a snapshot key, that info may need protection. Even random opaque tokens remain **operationally sensitive identifiers** that should not be broadcast casually.

### 22.1. Never Treat Query Strings as Credential Storage

Do not turn cursors into bearer credentials granting access. If a URL leaks, possessing the token must never let someone read data outside the caller's permissions. Use HTTPS and check auth/authorization on every request.

### 22.2. Data-Minimized Logging

**Never log full URLs/queries** for every request if they contain cursors and potentially sensitive filters. Log route templates, status, effective page size, query shape, hashes, or safe diagnostic IDs instead of raw tokens.

Illustrative safe log event:

~~~json
{
  "event": "orders_page_read",
  "route": "GET /v1/orders",
  "status": 200,
  "pageSize": 50,
  "hasMore": true,
  "cursorPresent": true,
  "cursorValidation": "VALID",
  "durationMs": 24,
  "requestId": "req_page_42"
}
~~~

Never put **raw tokens**, **externalOrderId**, or **customerId** into high-cardinality metric labels. To correlate requests across a paging sequence, consider an access-controlled internal correlation identifier rather than abusing full cursors.

### 22.3. Caching and Authorization

User/tenant-specific responses need proper cache directives:

~~~http
Cache-Control: private, no-store
~~~

This is a **conservative choice** for sensitive data in the example, not a blanket mandate for every collection. If an API uses shared caches, cache keys must include filters, permissions, cursors, and relevant dimensions to avoid serving user A's page to user B.

**Never cache a private page solely by cursor URL** while bypassing `Authorization`.

### 22.4. Preventing Cursor Probing and Forgery

- Stateful tokens need strong entropy and secure storage/lookup.
- Stateless tokens need MAC/signature verification; use AEAD when confidentiality is required.
- Rate-limit invalid token attempts; monitor anomalies.
- Never reveal "this token belongs to tenant X" to unauthorized callers.
- Never let unbounded token parsing cause CPU/RAM DoS.
- Never confuse cursors with CSRF tokens, session tokens, API keys, or idempotency keys.

### 22.5. Cursors Are Not `Idempotency-Key`s

**GET** under HTTP semantics is safe and idempotent: clients can repeat the exact read without intentionally triggering business side effects. However, **re-sending the same cursor on a live collection at two different times does not guarantee identical items** if data, filter membership, or permissions changed. Method idempotency and reading an identical snapshot are two distinct properties.

**Idempotency-Key** is a header supported by write APIs to correlate retries of one creation/mutation intent. Cursors do not identify write intent, do not protect POST from duplicate creation, and do not replace business keys. Conversely, `Idempotency-Key` neither marks page boundaries nor orders GET results. Never swap the two tokens merely because both are opaque strings.

## 23. Performance: Indexes, Seek, Token Size, and Call Counts

Keyset pagination outperforms deep offsets, yet is not automatically fast without matching indexes.

### 23.1. Indexes Matching Filters and Sorts

For the query:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
    created_at < :after_created_at
    OR (created_at = :after_created_at AND id < :after_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

A candidate index supporting this order:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (
  tenant_id,
  status,
  created_at DESC,
  id DESC
);
~~~

This index is not universally optimal: selectivity, tenant/status distribution, projections, extra predicates, query planners, and storage engines all matter. Measure with **EXPLAIN/ANALYZE on representative data and load** rather than assuming "an index is enough."

### 23.2. Load and `pageSize`

Reading 1 million orders with `pageSize=50` takes up to roughly **20,000 requests** assuming no mutations or failures. With `pageSize=200`, around **5,000 requests**, though each response is larger and consumes more memory/bandwidth.

Balance:

- Round-trip count.
- p95/p99 query latency.
- JSON/body size.
- Per-page auth and permission check cost.
- Token metadata size and state cache footprint.
- Per-tenant rate and concurrency limits.
- Total sequence deadline and expired-cursor recovery.

For exporting millions of records, an **async export job** returning **202 Accepted** followed by downloading an artifact often beats tens of thousands of paged GETs. In other systems, streaming or smaller batches fit better. Choose per integration needs.

### 23.3. Stateless Tokens Have URL Length Costs

A token carrying full filters, sort anchors, snapshots, and scope can grow long. Proxies/browsers enforce varying practical URL limits; never rely on one fixed threshold across all environments. Options:

- Store only a hash of the canonical query instead of the full query when validation suffices.
- Use server-side state to keep tokens short.
- Cap token length and filter count.
- Provide a POST endpoint creating a "search session" for overly complex queries, then GET result pages per contract if genuinely needed.

Using POST search merely because "URLs got too long" also affects caching, idempotency, and query safety; never use POST casually without clear documentation.

## 24. Multi-Region, Replicas, and Index Changes

A cursor may have a valid signature yet no longer align with backend reality.

### 24.1. Reading Replicas with Replication Lag

Page 1 hits replica A which already applied recent writes; page 2 hits lagging replica B. If B lacks the data or filter state differs, pagination can become unstable.

System-dependent mitigations:

- Pin sessions to a region/replica per policy when required.
- Use consistency tokens or backend-supported read watermarks.
- Use a snapshot/point-in-time view when strict guarantees are needed.
- Document that lists are live eventually consistent with no snapshot promise.

Merely embedding **regionId** in the cursor does not magically solve replication lag.

### 24.2. Paginating Across Multiple Shards

On sharded data, a page may **merge pre-sorted streams**. Cursors may need:

- A global anchor with cross-shard total order;
- Or per-shard positions/state so nothing is skipped;
- A globally unique tie-breaker across the whole set;
- Data routing/version metadata to handle shard rebalancing;
- Policy when a shard fails or returns incomplete results.

If not all shards can be read consistently, the API must decide to **fail the request, return an explicit partial status, or follow a documented eventual-consistency model**. Never silently return `hasMore=false` when a shard timed out.

### 24.3. Reindexing and Schema Migrations

Changing collation, data types, sort orders, or ID generation can invalidate legacy cursor anchors. Contracts should include **cursor versioning** and either support old tokens for their TTL or return clear **CURSOR_UNSUPPORTED_VERSION/CURSOR_EXPIRED** errors prompting restart.

## 25. Versioning Cursors Without Exposing Versions to Clients

A token may include an internal version so the server knows how to verify/decode it:

~~~text
cur1.<opaque>
cur2.<opaque>
~~~

This is only a representational example. Clients must still treat the entire token as opaque and never inspect **cur1/cur2** to alter queries.

### 25.1. Which Changes Break Old Cursors?

- Changing **sort/tie-breaker**.
- Changing filter semantics, e.g., `status=PAID`.
- Switching incompatibly between live keyset and snapshot.
- Changing timestamp type/precision of `afterKey`.
- Changing tenant/routing/shard scope.
- Immediately dropping support for old signing keys.
- Changing TTL or authorization policy unannounced.
- Changing encoding in ways breaking older decoders.

### 25.2. Safe Upgrades

1. Deploy decoder support for the new version first.
2. When compatible, retain the old decoder for the maximum TTL of in-flight tokens.
3. Verify ordering semantics hold; never "decode successfully" yet read in the wrong order.
4. Test with tokens issued prior to deployment.
5. Manage key rotation with an overlap window and safe revocation policy.
6. Publish expiration rules; clients always need a query-restart branch.
7. Track `CURSOR_EXPIRED`/`INVALID_CURSOR` errors by route/version without logging raw tokens.

**Internal cursor format versions** are independent of **API versions**. You can upgrade token formats without bumping API v1 as long as contractual behavior holds.

## 26. Reverse Paging, `totalCount`, and `Link` Headers: Avoid Accidental Over-Commitments

### 26.1. `totalCount` Can Be Costly or Unstable

A response might include:

~~~json
{
  "items": [],
  "totalCount": 125000,
  "pageInfo": {
    "hasMore": false,
    "nextCursor": null
  }
}
~~~

Clarify **whether `totalCount` is exact or estimated, as of what point, and under the same filters/permissions**. On live lists, `totalCount` can shift between pages and mislead clients into thinking they "read everything."

Unless actually needed, `totalCount` is optional. Cursor-based APIs often need only `nextCursor`/`hasMore`.

### 26.2. `Link` Headers Are Optional Additions

HTTP supports linking via **Link** (RFC 8288). An API may provide:

~~~http
Link: </v1/orders?status=PAID&pageSize=50&cursor=cur_v1_demoA>; rel="next"
~~~

When using `Link` headers:

- Percent-encode queries properly and preserve scope.
- Avoid leaking sensitive tokens into unsuitable logs/caches via links.
- Clients may follow links as navigation URIs, yet must still authenticate per policy.
- Not every cursor API needs `Link`; JSON `pageInfo` suffices when documented.

### 26.3. Page `ETag`s Are Not Continuation Cursors

An `ETag` for a **page** is not a cursor for the **next position**. `ETag` supports conditional-GET cache validation for one point-in-time page representation, **not `afterKey`, query scope, or cross-page snapshots**. Never use `ETag` as a cursor without a dedicated contract and protections.

## 27. Test Matrix for Cursors and Validity Scope

A solid test suite verifies **ordering, integrity, access control, lifecycle, and performance**, not merely "response contains `nextCursor`."

| # | Scenario | Expectation |
| --- | --- | --- |
| 1 | GET page 1 with valid query | 200, items match filter/sort, `pageInfo` matches schema |
| 2 | Echo exact `nextCursor` with identical query | Returns next page at exact boundary |
| 3 | Last page with no remaining rows | `hasMore=false`; `nextCursor=null` or omitted per contract |
| 4 | Exact `pageSize` rows in dataset | Never returns `hasMore=true` merely because page is full |
| 5 | Backend reads `pageSize+1` | Cursor anchored on **last returned** row, not extra probe row |
| 6 | Multiple rows sharing `createdAt` | None skipped thanks to `id` tie-breaker |
| 7 | Two pages reversing sort direction | Reject scope mismatch or follow published behavior |
| 8 | Change `status=PAID` to `CANCELLED` | Reject; never apply anchor to another set |
| 9 | Change `customerId` | Reject or never leak unauthorized data |
| 10 | Reorder equivalent query params | Canonicalization handles consistently |
| 11 | Duplicate query param with differing values | Clear reject/parse rule, no ambiguity |
| 12 | Change `pageSize` within limits | Matches bind/allow policy with zero skips |
| 13 | Negative, zero, or over-max `pageSize` | Input error per contract |
| 14 | Flip one character in token | Fails verification; forged `afterKey` never runs |
| 15 | Garbage Base64 or huge malformed token | Safe error, no 500 or DoS |
| 16 | Edit `tenantScope` in unsigned payload | Blocked by MAC/lookup + authorization |
| 17 | Replay tenant A token under tenant B | Returns zero tenant A data |
| 18 | User permissions revoked after page 1 | Page 2 enforces current permissions |
| 19 | Expired cursor TTL | `CURSOR_EXPIRED` or equivalent with restart guidance |
| 20 | Stateful token evicted from store | Contractual error, never raw stack trace |
| 21 | Key rotation during TTL | Old tokens follow overlap policy or published revocation |
| 22 | Submit cursor from another endpoint | Rejects scope mismatch |
| 23 | Legacy cursor version after deploy | Supported within TTL or explicit version error |
| 24 | Insert row newer than anchor | Keyset does not repeat earlier page items |
| 25 | Delete unread row | No loop; matches live consistency contract |
| 26 | Row changes `status` filter between pages | Does not promise snapshot; follows policy |
| 27 | Row updates `updatedAt` shifting sort | Test documents non-snapshot risk |
| 28 | Read same token twice | Repeatability matches consistency policy, no implicit snapshot |
| 29 | Cursor with Unicode/percent-encoded filters | Canonicalization preserves meaning without double decode |
| 30 | IDs with uppercase/leading zeros | No accidental case folding or numeric coercion |
| 31 | Sorts involving NULLs | Seek predicate and `ORDER BY` agree on null placement |
| 32 | Sorts across differing collations | Scope/version prevents misordered reads |
| 33 | Lagging replica or region failover | Maintains published guarantee or returns clear error |
| 34 | Shard timeout during merge | Never silently reports end-of-list |
| 35 | HTTP 429 mid-traversal | Client backs off and reuses token per policy |
| 36 | Proxy returns HTML 502 | Client checks status/content-type rather than treating as empty page |
| 37 | Token in query/access logs | Log redaction/allowlist works |
| 38 | Overlong token in URL | Handled safely without crashing |
| 39 | Shared cache across users/tenants | Never serves cross-tenant data |
| 40 | 1,000 concurrent clients on large set | Measure latency, indexes, RAM, state store, quotas |
| 41 | Weak-entropy random stateful cursors | Test against guessing/enumeration |
| 42 | API supporting `prevCursor` | Reverses direction/anchor cleanly without corrupting sort |
| 43 | Snapshot expires mid-traversal | Clear error; never silently falls back to live query |
| 44 | High-watermark with backdated inserts | Test proves watermark alone is not a strict snapshot |
| 45 | Error body on cross-tenant token | Never leaks tenant, filter, `lastKey`, or secrets |
| 46 | Client sends cursor + altered filter when server ignores filter | Behavior matches Option A/B strictly, never silently wrong |
| 47 | Zero items on page 1 | `items=[]`, `hasMore=false`, `nextCursor=null` per contract |
| 48 | Special characters inside cursor | URL-encoding/parsing preserves exact token |

### 27.1. Key Invariant to Assert on Immutable Data

Over a static dataset, fixed filter, and total order, assert:

~~~text
orderedExpected = queryAllMatchingRowsSorted()
seen = []

cursor = null
repeat:
    page = getPage(query, cursor)
    assert page.items are sorted
    assert page.items.length <= pageSize
    append seen with page.items
    if page.pageInfo.hasMore == false:
        break
    assert page.pageInfo.nextCursor is not null
    cursor = page.pageInfo.nextCursor

assert seen == orderedExpected
assert all IDs in seen are unique
~~~

This is **test pseudocode** for **static datasets and unchanging permissions**. Never assert `seen == initialSnapshot` on live mutating datasets unless the API promises snapshots.

### 27.2. Property-Based and Fault Injection Testing

Generate datasets with colliding timestamps, diverse ID ordering, overlapping filters, boundary `pageSize`, corrupted tokens, and permission transitions. Inject faults:

- Evicting stateful cursor caches.
- Routing reads across lagging replicas.
- Timing out mid-query.
- Rotating signing keys mid-traversal.
- Rebuilding indexes.
- Retrying identical cursors after 429/503.

Verify **data correctness**, **status codes**, **zero data leakage**, and **recoverability**.

## 28. Case Study Exercise: Orders "Disappearing" Between Two Pages

**Context:** A partner app pages through **status=PAID** orders sorted by **createdAt DESC**, `pageSize=3`. The server issues unauthenticated Base64 cursors of **createdAt** and **lastId** without checking scope. Clients notice an order missing from traversed pages.

Events:

1. Page 1 returns **ord_106, ord_105, ord_104**.
2. Before page 2, **ord_103** changes from **CANCELLED** to **PAID**; its `createdAt` precedes `ord_104`'s anchor.
3. Another request inserts **ord_107** at the top of the list.
4. The client decodes the cursor and edits `lastId` to `ord_102` to "skip ahead."
5. A tenant B user accidentally uses tenant A's cursor in a request.
6. After deployment, the backend switches sort to **updatedAt DESC** yet still accepts old tokens.

### 28.1. Classify Causes by Layer

| Event | Risk | Remediation |
| --- | --- | --- |
| `ord_103` transitions into filter | Live dataset mutates; may appear despite not being in initial set | Document consistency; use snapshot if required |
| `ord_107` inserted at top | Offset duplicates; keyset skips newer rows behind passed head | Avoid promising non-existent snapshots |
| Client edits `lastId` | Arbitrary skipping, forged tokens | Opaque tokens + integrity protection |
| Tenant A token used in tenant B | Cross-tenant leak if scope/auth is flawed | Bind scope and re-check authorization |
| Sort changed post-deploy | `afterKey` semantics no longer match | Versioning / safe token invalidation |

**Not every discrepancy stems from a single bug.** Distinguish **valid live dataset mutations**, **contract-violating token tampering**, **security vulnerabilities**, and **breaking sort semantics changes**.

### 28.2. A Proper Revised Contract

The team decides:

- JSON responses use **items/pageInfo.hasMore/nextCursor**.
- Effective order is **createdAt DESC, id DESC**.
- Filter/status/sort bind via a canonical query fingerprint.
- Tenant and authorization are verified on every page; tokens are integrity-protected.
- Cursors carry a 15-minute TTL (example figure).
- On scope mismatch or expiry, return Problem Details with code and restart guidance.
- Traversal is **live keyset** with no snapshot promise; exports requiring snapshots use a dedicated export job.
- Deployments support legacy cursor formats during TTL if compatible; otherwise reject cleanly.
- Clients echo tokens verbatim without incrementing page numbers or decoding.

### 28.3. Self-Assessment Questions

1. Why does **Base64-encoding** fail to protect a cursor from tampering?
2. Why does adding **id** as a tie-breaker prevent omissions when multiple orders share `createdAt`?
3. Why shouldn't a cursor created for `status=PAID` automatically work for `status=CANCELLED`?
4. Does HMAC hide payload contents from someone holding the token?
5. If a cursor is signed, can authorization checks be skipped?
6. Why doesn't live keyset always return the exact same set when statuses mutate?
7. When is a high-watermark insufficient to guarantee a snapshot?
8. When `pageSize+1` reads an extra row, which row anchors the cursor?
9. What should a client do upon receiving `CURSOR_EXPIRED`?
10. Why must backend sort changes during deployment consider cursor versions and token TTLs?

**Hints:** (1) Encoding is neither MAC nor encryption. (2) Compound key forms a total order. (3) Anchor belongs to a different query. (4) No. (5) No. (6) Filter membership can mutate. (7) Backfills/updates/deletes or mutable data exist. (8) The last **returned** row, never the lookahead row. (9) Restart query per guidance. (10) Old `afterKey` breaks semantics and causes skips/duplicates.

## 29. Cursor Design and Review Checklist

1. **Opaque contract:** Are clients instructed to treat cursors as intact strings without decoding or editing?
2. **Total order:** Does sorting include a unique tie-breaker, explicit null order, and stable collation?
3. **Predicate:** Does `afterKey` comparison match every column and direction of `ORDER BY`?
4. **Last returned row:** Is `nextCursor` anchored on the last emitted row, not the extra probe row?
5. **Page semantics:** Are `hasMore`/`pageSize`/`nextCursor` defined consistently?
6. **Filter scope:** Does the cursor bind `status`, `customerId`, time ranges, and other filters properly?
7. **Query canonicalization:** Are duplicate params, defaults, timezones, ID casing, and list elements handled clearly?
8. **Sort scope:** Does changing sort reject the cursor or follow explicit contract rules?
9. **Page size:** Is `pageSize` bound or allowed to vary within published bounds?
10. **Tenant/auth:** Are permissions resolved from trusted context on every page, never treating cursors as credentials?
11. **Privacy:** Could sensitive IDs/filters inside payloads leak if merely Base64-encoded or signed?
12. **Integrity:** Do tokens use strong MAC/AEAD or unguessable stateful IDs, with versioning and key rotation?
13. **TTL:** Are expiration, revocation, state eviction, snapshot retention, and restart policies documented?
14. **Consistency:** Is it live keyset, high-watermark, or true snapshot; which guarantees are actually proven?
15. **Mutability:** How can mutating sort keys, filter membership, or permissions shift items?
16. **Multi-region/shard:** Are replication lag, per-shard positions, reindexing, and failover handled?
17. **Error contract:** Do invalid, scope-mismatched, expired, auth, and backend errors return safe codes and clear actions?
18. **Logging:** Do raw tokens leak in query logs, browser histories, proxy logs, or traces?
19. **Caching:** Could shared caches serve private responses to unauthorized callers?
20. **Performance:** Are indexes, `LIMIT + 1`, page size, p95/p99, state store, and request budgets measured?
21. **Compatibility:** Do SDKs handle null `nextCursor`, new cursor versions, expiry errors, and new error codes?
22. **Testing:** Do tests cover tied sorts, inserts/updates/deletes, concurrency, key rotation, tenant swaps, and snapshot expiry?
23. **Export requirements:** When full exact enumeration is required, are snapshot/export jobs chosen over live paging?
24. **Documentation:** Do request/response examples and multi-page semantics prevent integrators from guessing?

## 30. Key Takeaways

- An **opaque cursor** is a **continuation token clients must never interpret**, not a page number or offset clients calculate themselves.
- **Opacity alone ensures neither confidentiality nor tamper resistance.** Base64 is only encoding; HMAC protects integrity without hiding payloads; AEAD or stateful tokens protect confidentiality when needed.
- **A cursor has meaning only within the scope that created it**: collection, filters, sort, tenant/permissions, page-size policy, version, snapshot/watermark, and lifetime.
- **Sorting must define a total order.** With `createdAt DESC`, add a unique ID tie-breaker and match the keyset predicate to `ORDER BY`.
- **Use `pageSize + 1`** to detect `hasMore` when appropriate, yet anchor `nextCursor` on the **last returned row**.
- **Live keyset is not a snapshot.** Inserts/deletes/updates and permission changes alter result sets; guaranteeing an exact initial set requires a snapshot or immutable data mechanism.
- **Authorization runs on every request**; a valid token never grants access to another tenant.
- **Cursors need expiration and recovery policies.** `INVALID_CURSOR`, `CURSOR_EXPIRED`, and scope-mismatch errors need stable HTTP responses guiding restart without leaking internal payloads.
- **Performance and compatibility depend on the backend**: indexes, call counts, state TTLs, replicas/shards, key rotation, and migrations all shape system quality.
- Cursors are **part of the API contract**, not an implementation trick hidden from request–response design, security, and testing.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [RFC 4648 — Base Encodings](https://www.rfc-editor.org/rfc/rfc4648), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0). There is no single mandatory opaque cursor format across APIs: encoding, security, and validity scope must be designed around system requirements.

Good cursor design ensures a list-reading sequence **resumes at the exact right position, query, and permissions**, while gracefully handling data mutations, expired tokens, and infrastructure upgrades.
