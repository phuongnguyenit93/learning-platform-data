# Opaque Cursors, Validity Scope, and Tamper Protection

> **Module:** INTEGRATION_API_REST — learn to design REST APIs around resources, URIs, HTTP methods, and status codes with clear data contracts; practice pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and API testing using Java/Spring or equivalent stacks.  
> **Chapter:** Collection Queries.  
> **Focus:** Designing **opaque cursors** for collection pagination: deterministic ordering, validity scope across filters and permissions, expiration, token tamper protection, and trade-offs in consistency, security, and performance.

## 1. The problem: where should the next page resume?

An API returns a store's order list:

```http
GET /api/orders?status=PAID&size=3 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Initially, orders are sorted newest to oldest:

| Order | Order ID | createdAt |
|---:|---:|---|
| 1 | 105 | 2026-11-18T09:05:00Z |
| 2 | 104 | 2026-11-18T09:04:00Z |
| 3 | 103 | 2026-11-18T09:03:00Z |
| 4 | 102 | 2026-11-18T09:02:00Z |
| 5 | 101 | 2026-11-18T09:01:00Z |

The client reads page 1 containing `105, 104, 103`. Before page 2 is fetched, a new order `106` arrives at the top of the list. If the client uses `offset=3`, the database can return `103, 102, 101`, causing `103` to appear twice. If an earlier row is deleted, offset can **skip** an order.

**Cursor pagination** gives the client a bookmark: "Resume after order `103` under the exact same ordering and query conditions." The server does not need the client to understand that bookmark's internals. It can issue an **opaque cursor** that the client simply echoes back.

Lesson objectives:

1. Explain how cursors differ from `page/offset` and the role of **keyset/seek pagination**.
2. Design deterministic ordering with a unique tie-breaker and generate `nextCursor` at the exact right position.
3. Specify cursor **validity scope** across tenant, principal/permissions, filters, sort, page size, API version, and expiration.
4. Distinguish **client opacity**, **tamper protection (integrity)**, and **secrecy (confidentiality)**.
5. Design HMAC signing or server-side state stores to detect forged cursors; know when encryption is required.
6. Implement, document, and test REST APIs with Java/Spring, SQL, and OpenAPI.

## 2. How do offset pagination and cursor pagination differ?

**Offset pagination** relies on a page number or list position:

```http
GET /api/orders?status=PAID&limit=20&offset=40
```

The server returns rows starting from position 41 in the current ordering. Simple to implement and convenient when users want to "jump to page 10", yet it has two common drawbacks: the cost of skipping many rows at large offsets, and shifting row positions when inserts/deletes occur between calls.

**Cursor pagination** uses a server-issued continuation token:

```http
GET /api/orders?status=PAID&size=20&cursor=eyJ...
```

The server interprets the cursor to return items **following a sort key**, rather than counting from the start of the list. The typical mechanism is **keyset pagination** or **seek pagination**.

| Criterion | Offset/page number | Cursor/keyset |
|---|---|---|
| Locating next page | Counts position from start of list | Uses sort-key boundary from previous page |
| Querying very deep pages | Can incur high scan/skip cost | Often efficient with matching indexes and seek predicates |
| Inserts/deletes ahead | Prone to duplicates/skips from shifting positions | Usually steadier when sort keys stay immutable |
| Random jump to page N | Convenient | Difficult; primarily sequential traversal |
| Returning `totalPages` | More natural, though COUNT can be costly | Does not necessarily return total pages |
| Preserving an immutable snapshot | Not guaranteed automatically | Also **not guaranteed automatically**; needs a separate snapshot if required |
| Ordering dependency | Needs `ORDER BY` | Needs **unique, consistent** ordering and accurate seek predicates |
| API complexity | Low | Adds cursor contract, protection, and validity management |

Not every API needs cursors. For small, rarely changing lists needing random page jumps, offset may fit better. Cursors shine for feeds, event histories, transaction logs, large catalogs, and frequently updated lists.

## 3. Deterministic ordering is the foundation of cursors

### 3.1. Never sort solely by a non-unique field

Suppose multiple orders share the same `created_at`. Using only:

```sql
ORDER BY created_at DESC
```

lets the database return tied-timestamp rows in an indeterminate order. A cursor storing only `created_at` risks skipping rows sharing that timestamp.

Always add a **unique tie-breaker**:

```sql
ORDER BY created_at DESC, id DESC
```

In this example, the key pair `(created_at, id)` produces a deterministic order across the dataset and query scope. `id` can be a UUID or another comparable key, provided its comparison semantics align across indexes and SQL.

### 3.2. Predicate to fetch rows after the boundary

If the previous page ended at:

```text
lastCreatedAt = 2026-11-18T09:03:00Z
lastId = 103
```

then with **both fields descending**, the seek query for the next page uses:

```sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (
       created_at < :lastCreatedAt
       OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limitPlusOne;
```

This predicate applies strictly to the stated filters and ordering. If switching to `ASC`, or mixing `ASC/DESC`, adjust the comparison operators per field. You cannot reuse a single seek predicate for arbitrary sorts without accounting for data types, `NULLS FIRST/LAST`, and database ordering rules.

### 3.3. Sort fields should be immutable

`created_at` and ID are generally better suited than `updated_at`, `status`, or `price` when steady historical traversal is the goal. Whenever a sort attribute mutates between requests, rows can cross the cursor boundary, causing duplicates or skips even with keyset.

For example, a cursor based on `updated_at DESC`: updating an old order moves it to the top before the next page is fetched, or updating a read row moves it past the cursor. If the requirement is **seeing every record once in a point-in-time snapshot**, ordinary cursors fall short and require a dedicated snapshot or consistent-read mechanism.

## 4. REST API contract for opaque cursors

An API might publish:

```http
GET /api/orders?status=PAID&size=3 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

Illustrative response (token shortened for readability):

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {"id": 105, "createdAt": "2026-11-18T09:05:00Z", "status": "PAID"},
    {"id": 104, "createdAt": "2026-11-18T09:04:00Z", "status": "PAID"},
    {"id": 103, "createdAt": "2026-11-18T09:03:00Z", "status": "PAID"}
  ],
  "page": {
    "size": 3,
    "hasMore": true,
    "nextCursor": "v1.eyJ...tQ.K8...oA"
  },
  "links": {
    "next": "/api/orders?status=PAID&size=3&cursor=v1.eyJ...tQ.K8...oA"
  }
}
```

The client fetches the next page:

```http
GET /api/orders?status=PAID&size=3&cursor=v1.eyJ...tQ.K8...oA HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

The server decodes, verifies, and applies the cursor. The next response returns `102` and `101`, with `hasMore=false` and `nextCursor=null` when no more data exists:

```json
{
  "data": [
    {"id": 102, "createdAt": "2026-11-18T09:02:00Z", "status": "PAID"},
    {"id": 101, "createdAt": "2026-11-18T09:01:00Z", "status": "PAID"}
  ],
  "page": {
    "size": 3,
    "hasMore": false,
    "nextCursor": null
  }
}
```

**The contract should state clearly:**

- `cursor` is an **opaque** string: clients must not parse, edit, predict, or mint tokens.
- On the next page, clients must keep all parameters affecting the result set unchanged, or follow the server-provided `next` link.
- `size` has a default and max bound, e.g., default 20, range 1–100. Numbers are illustrative policies.
- `nextCursor=null` means **at that query execution time**, no further page existed within the cursor's scope; it does not promise new data will never arrive.
- Do not guarantee exact `size` rows when fewer records remain, visibility changes, or post-filtering occurs.
- `totalCount`/`totalPages` are separate choices that add query cost and diverge on mutating lists. Avoid promising them by default.
- `links.next`, if present, must be properly URL-encoded without leaking tokens to unintended places.

## 5. What does an "opaque" cursor mean?

An **opaque cursor** is a token whose **internal structure clients must not depend on**. The server can change its format, field order, algorithm, or storage mode while preserving the external contract.

"Opaque to the client" **is not synonymous with** "encrypted and confidential". For instance, a server might Base64URL-encode JSON and sign it with HMAC:

```text
v1.<base64url(JSON-payload)>.<base64url(HMAC-signature)>
```

Clients are instructed to pass the token verbatim, yet anyone inspecting it can **Base64URL-decode and read the payload**. Base64URL only encodes text safely for URLs—**it is not security encryption**.

Illustrative internal payload, never part of the public client contract:

```json
{
  "v": 1,
  "tenant": "tenant-17",
  "scopeHash": "b1a4...",
  "sort": "createdAt:desc,id:desc",
  "size": 3,
  "after": {
    "createdAt": "2026-11-18T09:03:00Z",
    "id": 103
  },
  "asOf": "2026-11-18T09:06:00Z",
  "exp": "2026-11-18T09:21:00Z"
}
```

The payload represents the **continuation point** and the conditions under which that point remains valid. Some fields can be stored as hashes to reduce exposure and simplify comparison; note that hashing alone does not provide confidentiality if inputs are low-entropy or guessable. If a payload contains genuinely sensitive data, use authenticated encryption or server-side cursor storage.

## 6. Validity scope: which query is a cursor bound to?

A cursor generated from **`status=PAID` for tenant A** must never work for **`status=CANCELLED`**, tenant B, or a different sort order. Without binding, clients can receive wrong pages, skip items, or even leak data if query code misapplies scope.

### 6.1. Scope matrix

| Dimension | Why bind it? | How to enforce |
|---|---|---|
| **Tenant or account** | Prevents Tenant A's token from acting as Tenant B's cursor | Derive tenant from verified identity, match against token's tenant, always apply `WHERE tenant_id = ...` |
| **Filters** | Page boundary for `PAID` is meaningless for `CANCELLED` | Canonicalize filters and compare signed hash/fingerprint |
| **Sort order** | `<`/`>` signs and tie-breakers depend on sort | Bind sort into token; allowlist supported sorts |
| **Page size** | Prevents semantics or resource-limit changes mid-traversal | Bind size into token or explicitly specify size-change rules |
| **Time window / snapshot** | A boundary may belong to a specific data window | Bind `asOf`/snapshot ID when applicable |
| **API/schema version** | Field semantics or encoding changes break old tokens | Version the cursor; support migration windows or expiry |
| **Access permissions** | Permissions may be revoked after page 1 | **Re-verify permissions on every request**; optionally bind identity/scope per contract |
| **Expiration** | Stale tokens lose meaning as data or keys evolve | `exp`/TTL and explicit error contract |

You do not have to store usernames, roles, or raw filter lists in plaintext inside the token. A fingerprint of the canonicalized query configuration works well. **Security still relies on per-request authentication and authorization**; a cursor is never an access-granting ticket.

### 6.2. Canonicalization before computing a fingerprint

Two semantically equivalent queries can differ textually:

```text
?status=PAID&sort=createdAt:desc&size=20
?size=20&sort=createdAt:desc&status=PAID
```

Hashing the raw query string gives two different fingerprints for the same meaning. The server should **canonicalize** first:

1. Parse query params against the schema, validating fields and values.
2. Fill explicit defaults, e.g., `size=20` when omitted.
3. Normalize date-times, Unicode, enums, numeric ranges, and booleans consistently.
4. Sort filters by fixed key order; specify when value lists are order-independent.
5. Include explicit sort, tie-breaker, and version in the canonical representation.
6. Compute a stable fingerprint, such as SHA-256 over the canonical form.

Example **server-defined internal canonical form**:

```text
v=1|resource=orders|status=PAID|sort=createdAt:desc,id:desc|size=20
```

Use this string to verify scope across pages. When canonicalized filters/queries change, reject the old token or require restarting from page 1 per published behavior.

**Note:** when an API supports date ranges, text search, per-resource permissions, or multiple sorts, canonicalization rules must be exact. Never concatenate unescaped delimiters that could appear inside inputs; production systems can use canonical JSON or typed encoding instead of manual string joining.

### 6.3. Changing `size` between pages

Two valid policies exist:

- **Lock page size:** token binds `size=20`; a subsequent call with `size=100` is rejected. Predictable and protects load.
- **Controlled size changes:** server reuses the old seek boundary with the new bounded size, omitting size from scope or handling it explicitly. Must be documented and tested.

In this lesson we choose **locked page size**. Clients should follow `links.next` to keep parameters consistent.

## 7. Tamper protection: signing, encrypting, or server-side state?

### 7.1. Why is Base64 alone insufficient?

If a token is merely:

```text
base64url({"tenant":"tenant-A","afterId":103,"size":20})
```

any recipient can decode it, alter `afterId`, `tenant`, or `size`, re-encode, and replay it. Even when the API enforces authorization properly, trusting unprotected token fields risks wrong scopes, limit bypasses, or resource-exhaustion attacks.

Treat **every client-returned cursor as untrusted input**.

### 7.2. HMAC: guaranteeing integrity and issuer authenticity

For cursors without secret data, a common approach is **HMAC-SHA-256** using a server-only secret key:

```text
payloadBytes = UTF8(JSON specifying position + scope + exp)
payloadB64   = base64url(payloadBytes)
message      = UTF8("v1." + payloadB64)
signature    = HMAC_SHA256(secretKey, message)
cursor       = "v1." + payloadB64 + "." + base64url(signature)
```

On receipt:

1. Validate cursor length and syntax; reject malformed inputs.
2. Identify supported version/key.
3. Recompute the signature over the **exact signed token bytes**.
4. Compare signatures using a constant-time comparison function such as `MessageDigest.isEqual`.
5. **Only after signature verification passes**, parse payload into a schema-validated type.
6. Validate `exp`, tenant, fingerprint, sort, page size, and current permissions.
7. Run the seek query with bound parameters, never interpolating SQL from token fields.

**HMAC does not encrypt the payload.** Anyone holding the cursor can decode the Base64URL JSON. HMAC detects tampering by anyone lacking the secret key.

### 7.3. When is encryption needed?

If a cursor contains confidential fields—such as sensitive query parameters or internal keys that must remain hidden—consider:

- **Authenticated encryption (AEAD)** such as AES-GCM, with proper nonce/IV rules and key rotation; protects both confidentiality and integrity.
- **Server-side stored cursors:** the token is a high-entropy random ID; position, scope, and expiry live in Redis/DB under a TTL. This keeps payloads off clients and enables per-token revocation, at the cost of storage, operational complexity, and lookup latency.
- **Redesigning the payload:** strip sensitive data, retaining only non-sensitive keys and fingerprints. Many cases avoid encryption entirely once sensitive data is kept out of tokens.

Never invent custom cryptography; use vetted libraries and platform key management. If only tamper detection is needed, HMAC is simpler than AEAD.

### 7.4. Comparing three implementations

| Approach | Integrity | Confidentiality | Revocation/expiry | Trade-offs |
|---|---|---|---|---|
| Unsigned Base64URL JSON | **No** | **No** | Client can edit `exp` | Never trust for scope or limits |
| JSON + HMAC | Yes when key is protected | No | TTL in token; single-token revocation is hard if stateless | No session store needed, scales easily |
| JSON + AEAD | Yes | Yes | Stateless TTL unless paired with revocation list | Higher complexity for nonces, keys, versions |
| Random token + server-side store | Relies on token unpredictability and store checks | Payload stays on server | Delete record and TTL directly | Adds storage, lookup latency, cache/cluster consistency |

**A signed cursor is not an access token.** Regardless of a valid signature, the server must authenticate the caller and apply current read permissions. If a user loses access between requests, an old cursor must not preserve access.

### 7.5. Never treat a signature as authorization

Consider a valid cursor issued to Tenant A. If Tenant B obtains that token, the server must:

- Authenticate B via the API's auth mechanism.
- Derive tenant/principal from trusted identity, **not from the cursor payload**.
- Verify the cursor matches the current scope; if not, reject the cursor.
- Always run `WHERE tenant_id = :authenticatedTenantId` and all applicable authorization policies.

Even if token validation logic has a bug, **query-level authorization predicates** remain a vital defense layer. Never rely on `tenantId` inside a cursor as the sole authority source.

## 8. Expiration, lifecycle, and cursor versioning

### 8.1. TTL and `exp`

Cursors can become invalid as data mutates, API structures evolve, or signing keys rotate. Example policy:

```text
issuedAt = 2026-11-18T09:06:00Z
expiresAt = 2026-11-18T09:21:00Z
TTL = 15 minutes
```

These numbers are illustrative, not a REST standard. TTL should balance:

- **User experience:** a browsing session may span more than a few minutes.
- **Data churn:** rapidly changing sets make stale cursors less meaningful.
- **Server evolution:** deployments, schema migrations, and key rotations must account for live tokens.
- **Exposure/replay risk:** shorter TTLs limit how long a leaked token remains usable.
- **Client recovery:** on expiration, clients need a clean path to **restart from page 1** while keeping UI state sensible.

### 8.2. Cursors do not have to be single-use

Signed stateless tokens with TTLs can normally be **replayed multiple times** before expiration. HMAC does not stop replay. For **GET** pagination, replay is typically acceptable and helpful during network retries.

If business logic demands one-time tokens, **server-side state** must mark tokens as consumed. This is rarely needed for collection reads and adds operational overhead.

### 8.3. Key rotation and multi-instance deployments

A service running across multiple pods/instances must share identical codec logic and valid keys. If each instance generates random keys at startup, a cursor issued by Node A fails verification on Node B.

A sound rotation plan:

1. Tokens carry a **version** and optionally a published **key ID (kid)**, never the key itself.
2. Servers resolve `kid` strictly from configured keys, never fetching keys from client-supplied URIs.
3. Sign new tokens with the new key while verifying old tokens with the previous key for at least TTL plus buffer.
4. Monitor old-version token error rates, then retire expired keys.
5. If a key is compromised, revoke it immediately per incident procedures and require clients to restart pagination.

**Cursor version** tracks format/semantics; **kid** identifies the verification key. The two can evolve independently.

### 8.4. Classifying invalidation errors

| Situation | Typical HTTP handling | Client action |
|---|---|---|
| Bad syntax / corrupt Base64 | `400 Bad Request` | Discard token, start over |
| Tampered token / invalid signature | `400 Bad Request` with generic message | Do not repeatedly retry the same token |
| Expired token | `400`, or `410 Gone` if API explicitly models cursor lifecycle this way | Restart from page 1 |
| Scope/filter/sort/tenant mismatch | `400` for invalid cursor; separate authz failure may return 403 | Use matching token or restart |
| Unsupported cursor version | `400` per contract | Restart, update SDK if needed |
| Unauthenticated or expired auth token | `401 Unauthorized` | Re-authenticate; cursor does not replace auth |
| Caller lacks resource permission | `403 Forbidden` or `404` per policy | Never use cursor to bypass permissions |
| Genuine server/DB failure | `5xx` per root cause | Bounded retry per policy |

**There is no single mandatory HTTP status for "cursor expired".** Choose and publish a stable contract. You can use RFC 9457 `application/problem+json` with types such as `.../invalid-cursor` or `.../expired-cursor`, taking care not to leak tenant data or internal keys in the body.

## 9. Mutating data between pages: how far do cursor guarantees go?

Keyset cursors avoid **offset-position shifting bugs**, yet do not freeze data.

### 9.1. New head inserts

Suppose page 1 ends at `103`. A new order `106` with a newer `created_at` arrives. Page 2 uses `created_at < 103's timestamp`, so it skips `106` and never duplicates `103`.

This is usually desired: the client **continues browsing the list as of when it started**, and new orders show up upon refreshing from the top. If users need continuous live updates, use polling/SSE/WebSockets or a dedicated changes-since-watermark endpoint rather than overloading a pagination cursor as a real-time sync stream.

### 9.2. Deletions

If order `102` is deleted before page 2 is fetched, page 2 returns `101` and finishes. A cursor does not resurrect deleted items. If business rules require listing all historical transactions, consider **soft deletes**, immutable audit logs, or snapshots.

### 9.3. Filter or sort updates

If `status` transitions from `PENDING` to `PAID` between two pages, the record can enter or leave the result set. If `updated_at` is the sort key, the record can jump across the seek boundary. **Never claim a cursor guarantees "zero duplicates, zero skips" across arbitrary concurrent mutations.**

Choose sort keys that are immutable within the relevant lifecycle and document the consistency level clients can expect.

### 9.4. `asOf` watermarks differ from true snapshots

A simple refinement stores an `asOf` cutoff in the cursor and adds:

```sql
AND created_at <= :asOf
```

excluding records with `created_at` newer than the initial cutoff. This works well when `created_at` is reliable and generated by a single clock (ideally the DB). However, it **does not stop** older records from updating status, being deleted, or changing sort keys, nor does it block late-arriving records stamped with older timestamps.

For a **consistent snapshot**, use database-appropriate mechanisms such as:

- A database snapshot/transaction with an explicit lifetime and isolation level; holding transactions open across multiple HTTP calls usually carries high cost and risk.
- A queryable snapshot ID or data version, if storage supports retention.
- A materialized result set or ID list stored temporarily server-side and linked to the cursor, accepting storage cost.
- An immutable event log with sequence numbers/watermarks, if the goal is ordered event consumption.

Document **snapshot consistency semantics, lifetime**, operational cost, and behavior once the snapshot expires.

## 10. Database seek queries

### 10.1. First page and subsequent pages

For orders filtered by `tenant_id` and `status`, sorted `created_at DESC, id DESC`, page 1 (with `asOf` watermark if used):

```sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND created_at <= :asOf
ORDER BY created_at DESC, id DESC
LIMIT :limitPlusOne;
```

Next page:

```sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND created_at <= :asOf
  AND (
      created_at < :afterCreatedAt
      OR (created_at = :afterCreatedAt AND id < :afterId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limitPlusOne;
```

**`limitPlusOne = size + 1`** detects whether more rows exist without running `COUNT(*)`. Asking for 20 rows fetches up to 21. Return the first 20; if row 21 exists, `hasMore=true`.

**Crucial:** construct `nextCursor` from **the last row actually returned to the client**, never from the extra 21st row used to check `hasMore`. Using row 21 as the boundary skips row 21 on the next page.

### 10.2. Supporting indexes

Example in PostgreSQL or B-tree-capable databases:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

Indexes should match predicates, sort order, data density, and workload. `EXPLAIN ANALYZE` reveals whether the database uses the index, how many rows are scanned/discarded, whether large sorts occur, and actual latency. Indexes increase write and storage costs; do not add every filter/sort permutation merely because the frontend supports them.

Adding a `minTotal` filter or sorting by `totalAmount ASC` can require query and index adjustments. Never let clients submit arbitrary sort fields to append to `ORDER BY`; **allowlist** supported options.

### 10.3. Money, NULLs, and collations

- When sorting by price/money, use exact numeric types like decimal or minor units, never floating point.
- For nullable fields, define NULL placement, cursor comparisons, and database ordering clearly.
- For text sorts, collations/locales and index upgrades can shift order; cursor versions may need incrementing.
- For high-precision timestamps, serialize/parse at full DB precision so tie-breakers do not hit gaps.
- For UUIDs, confirm the DB's comparison ordering and avoid relying on random UUIDs to reflect business creation time.

## 11. Java/Spring implementation example

This section illustrates a contract and an **HMAC cursor codec** with scope validation. It is instructional code; integrate it with real Spring Security, repositories, Jackson configuration, key management, and error handlers.

### 11.1. Cursor and page result models

```java
import java.time.Instant;
import java.util.List;

public record CursorState(
        int version,
        String tenantId,
        String scopeHash,
        int size,
        Instant asOf,
        Instant lastCreatedAt,
        long lastId,
        Instant expiresAt
) {}

public record PageInfo(
        int size,
        boolean hasMore,
        String nextCursor
) {}

public record OrderPage(
        List<OrderDto> data,
        PageInfo page
) {}
```

This is **internal server state**, not a public JSON schema for `cursor`. Clients receive an opaque string token and never depend on these fields in the contract.

### 11.2. HMAC codec verifying signatures before parsing JSON

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedCursorCodec {
    private static final String FORMAT = "v1";
    private static final int MAX_LENGTH = 4096;

    private final ObjectMapper mapper;
    private final byte[] secretKey;

    public SignedCursorCodec(ObjectMapper mapper, byte[] secretKey) {
        if (secretKey == null || secretKey.length < 32) {
            throw new IllegalArgumentException("HMAC key must be >= 32 bytes");
        }
        this.mapper = Objects.requireNonNull(mapper);
        this.secretKey = secretKey.clone();
    }

    public String encode(CursorState state) {
        try {
            byte[] json = mapper.writeValueAsBytes(state);
            String payload = Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(json);
            String signed = FORMAT + "." + payload;
            String tag = Base64.getUrlEncoder().withoutPadding()
                    .encodeToString(hmac(signed.getBytes(StandardCharsets.UTF_8)));
            return signed + "." + tag;
        } catch (IOException ex) {
            throw new IllegalStateException("Cannot serialize cursor", ex);
        }
    }

    public CursorState decode(
            String token,
            String authenticatedTenant,
            String expectedScopeHash,
            int requestedSize,
            Instant now) {

        if (token == null || token.isBlank() || token.length() > MAX_LENGTH) {
            throw new InvalidCursorException();
        }

        String[] parts = token.split("\\.", -1);
        if (parts.length != 3 || !FORMAT.equals(parts[0])
                || parts[1].isEmpty() || parts[2].isEmpty()) {
            throw new InvalidCursorException();
        }

        try {
            byte[] providedTag = Base64.getUrlDecoder().decode(parts[2]);
            String signed = parts[0] + "." + parts[1];
            byte[] expectedTag =
                    hmac(signed.getBytes(StandardCharsets.UTF_8));

            // Verify integrity before deserializing payload.
            if (!MessageDigest.isEqual(providedTag, expectedTag)) {
                throw new InvalidCursorException();
            }

            byte[] json = Base64.getUrlDecoder().decode(parts[1]);
            CursorState state = mapper.readValue(json, CursorState.class);

            if (state.version() != 1
                    || !Objects.equals(state.tenantId(), authenticatedTenant)
                    || !Objects.equals(state.scopeHash(), expectedScopeHash)
                    || state.size() != requestedSize
                    || state.size() < 1 || state.size() > 100
                    || state.lastId() <= 0
                    || state.lastCreatedAt() == null
                    || state.asOf() == null
                    || state.expiresAt() == null
                    || !now.isBefore(state.expiresAt())
                    || state.lastCreatedAt().isAfter(state.asOf())) {
                throw new InvalidCursorException();
            }
            return state;
        } catch (IllegalArgumentException | IOException ex) {
            throw new InvalidCursorException();
        }
    }

    private byte[] hmac(byte[] message) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secretKey, "HmacSHA256"));
            return mac.doFinal(message);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }
}

class InvalidCursorException extends RuntimeException {}
```

This code illustrates a **single active key**. Systems with key rotation need `kid`, a verification key ring, and key retirement procedures. Secrets must come from a secret manager or secure configuration—never hard-coded in repositories.

**Before production:**

- Ensure `ObjectMapper` supports `Instant` via Java time modules, such as Spring Boot's Jackson configuration.
- Ensure all instances share the same keys and compatible codec schemas/logic.
- Bound the **decoded payload** size and JSON/nesting depth when expanding schemas.
- Compute HMAC over the exact header/version and payload bytes in the token; never parse payloads or query DBs before verifying.
- Validate `expiresAt` against a maximum TTL relative to issuance; bound versions, `asOf`, and nonsensical values.
- Derive `tenantId` from the authenticated principal, never trusting client-supplied parameters. DB queries must also enforce tenant scope.
- Map `InvalidCursorException` to 400 Problem Details with a stable error type; never log raw cursors.
- In Java, use vetted libraries for key versioning, anti-replay protections, or encryption rather than inventing custom cryptographic protocols without review.

### 11.3. Wiring the controller to the pagination service

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderQueryController {
    private final OrderQueryService service;

    public OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/api/orders")
    public OrderPage list(
            @RequestParam(defaultValue = "PAID") String status,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String cursor) {

        // In a real app, derive tenant from security context
        // after authentication has succeeded.
        String tenant = CurrentTenant.required();
        return service.list(tenant, status, size, cursor);
    }
}
```

`OrderQueryService` should structure its pipeline as:

```text
1. Authorize caller's right to read orders for current tenant.
2. Validate status, size, sort, and filter normalization rules.
3. Compute scopeHash from canonical query + resource/version.
4. If cursor == null:
     asOf = timestamp from an appropriate DB clock source
     after = null
   Else:
     state = codec.decode(cursor, tenant, scopeHash, size, now)
     asOf = state.asOf
     after = (state.lastCreatedAt, state.lastId)
5. Query DB with tenant + status + asOf + after
   ORDER BY created_at DESC, id DESC
   LIMIT size + 1
6. hasMore = rows fetched > size
   visible = at most the first size rows
7. If hasMore && visible not empty:
     nextCursor = sign new state with after = last visible row
   Else:
     nextCursor = null
8. Return data + page; never return CursorState or keys to client.
```

Use prepared statements or safe query builders; **never** concatenate `status`, `sort`, `tenantId`, or `after` directly into SQL strings. Preserve the initial `asOf` and `expiresAt` of the traversal (or enforce a bounded refresh rule) so paging forward cannot infinitely extend an old token's validity.

If clients need different sort options, declare supported sorts (e.g., `createdAtDesc`), include them in the fingerprint, and build matching predicates. Never accept arbitrary fields and emit ORDER BY from non-allowlisted input.

## 12. Error contract with HTTP Problem Details

Suppose a client switches `status=PAID` to `CANCELLED` while keeping the old cursor:

```http
GET /api/orders?status=CANCELLED&size=3&cursor=v1.eyJ... HTTP/1.1
Authorization: Bearer <access-token>
```

The server returns a contract error, **never silently reusing the old bookmark on a different set**:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-cursor",
  "title": "Invalid cursor",
  "status": 400,
  "detail": "Cursor does not match the current query. Please reload from page 1.",
  "instance": "/problems/occurrences/req-734a"
}
```

For expired cursors, the API can define a separate Problem Type `expired-cursor` so SDKs prompt "Refresh list". Splitting types helps UX, provided messages do not leak internal state or unauthorized data. `400` is simple and consistent; use `410 Gone` only if the contract intentionally adopts those semantics.

**Never return HTTP 200 with an empty list for a cursor with a bad signature.** That hides client bugs, loses pages, and tricks monitoring into thinking data ran out. Separate "valid cursor with no remaining items" (200, `data=[]`) from "invalid cursor" (appropriate 4xx).

### 12.1. Security check ordering

In practice:

1. Enforce authentication and rate limits like any other endpoint.
2. Parse and validate query parameters against the allowed schema.
3. When a cursor is present, verify format/size/signature/scope without leaking info about other tenants.
4. Apply authorization from the current principal for the resource and filters.
5. Query the DB with tenant and row-level policies.

Exact ordering can vary by framework and security filters, yet no branch may ever skip authorization checks merely because a cursor has a valid signature.

## 13. OpenAPI for cursor pagination

OpenAPI 3.0.3 example for an endpoint supporting newest-first ordering only:

```yaml
openapi: 3.0.3
info:
  title: Order API
  version: 1.0.0
paths:
  /api/orders:
    get:
      summary: List orders with cursor pagination
      description: >
        Cursor is an opaque token, sent verbatim for subsequent pages.
        Restart from page 1 when changing filters or size.
        Cursors expire and do not grant access permissions.
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [PAID, PENDING, CANCELLED]
            default: PAID
        - name: size
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          description: >
            Opaque token from page.nextCursor or links.next.
            Do not parse or edit; valid only within the same query scope.
          schema:
            type: string
      responses:
        '200':
          description: Page of data, with nextCursor when more pages remain
          content:
            application/json:
              schema:
                type: object
                required: [data, page]
                properties:
                  data:
                    type: array
                    items:
                      type: object
                      properties:
                        id: {type: integer, format: int64}
                        status: {type: string}
                        createdAt: {type: string, format: date-time}
                  page:
                    type: object
                    required: [size, hasMore]
                    properties:
                      size: {type: integer}
                      hasMore: {type: boolean}
                      nextCursor:
                        type: string
                        nullable: true
        '400':
          description: Invalid or expired query or cursor
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type: {type: string}
                  title: {type: string}
                  status: {type: integer}
                  detail: {type: string}
                  instance: {type: string}
        '401':
          description: Unauthenticated
        '403':
          description: Insufficient permissions
```

Production specs should add `securitySchemes`, `429`/`5xx` errors, required fields on `OrderDto`, and complete caching/link definitions. When SDKs build URLs manually, they must URL-encode the token (especially if formats evolve). Never ask clients to decode a cursor to display "Page 5", as the contract deliberately keeps tokens opaque.

## 14. Testing: correct data, scope, and tamper resistance

### 14.1. Test matrix

| Test ID | Case | Expected |
|---|---|---|
| CUR-01 | Fetch page 1 with `size=3` | 200, 3 items, accurate `hasMore`, cursor built from last returned item |
| CUR-02 | 4 items total, `size=3` | Page 1 has 3; page 2 has the 4th item, none skipped |
| CUR-03 | Multiple items sharing `createdAt` | ID tie-breaker preserves deterministic order |
| CUR-04 | Head insert between pages | Does not duplicate last item of previous page |
| CUR-05 | Delete item between calls | Returns remaining set per contract; no snapshot promised |
| CUR-06 | Sort/filter field updated mid-traversal | Matches published consistency limits |
| CUR-07 | Change `status` while keeping cursor | 400 + Problem Type invalid cursor |
| CUR-08 | Change `size` when contract locks size | 400, prompts client to restart |
| CUR-09 | Switch tenant or principal | Cannot access other tenant's data |
| CUR-10 | Flip one character in payload/tag | Invalid signature, 400 |
| CUR-11 | Oversized token, corrupt Base64, missing parts | 400, never 500, never logs raw token |
| CUR-12 | Expired token | 4xx per contract; client guided to restart |
| CUR-13 | Unsupported token format version | Clear error; does not interpret as old version |
| CUR-14 | Replay valid cursor within TTL | GET behaves per contract; cursor not treated as one-time |
| CUR-15 | Multiple instances sharing key ring | Cursor signed by A verifies on B while valid |
| CUR-16 | Key rotation within TTL | Old tokens still verify via key ring during grace window |
| CUR-17 | Final page with no further items | `hasMore=false`, `nextCursor=null` |
| CUR-18 | Account permission revoked | Current AuthZ takes effect even with validly signed cursor |
| CUR-19 | Query with invalid filter | 400 validation, never builds unsafe SQL |
| CUR-20 | `totalCount` added to response | Verify performance and count semantics on mutating sets |

### 14.2. Contract-level MockMvc tests

These tests are **templates**; they assume Spring Boot has `OrderQueryController`, `OrderQueryService`, tenant authentication, and order fixtures wired. They cannot be treated as executed test results.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCursorContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void firstPageReturnsCursorForNextPage() throws Exception {
        mvc.perform(get("/api/orders")
                .param("status", "PAID")
                .param("size", "3"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.data").isArray())
            .andExpect(jsonPath("$.page.hasMore").isBoolean());
    }

    @Test
    void malformedCursorIsRejected() throws Exception {
        mvc.perform(get("/api/orders")
                .param("status", "PAID")
                .param("size", "3")
                .param("cursor", "v1.tampered.not-valid"))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.type").value(
                "https://api.example.com/problems/invalid-cursor"));
    }
}
```

In real tests, configure mock authentication with the right tenant and isolated fixtures per case; use a controllable clock for expiry tests. To prove pagination correctness, integration tests must traverse all pages and verify the combined ID set has no duplicates or omissions **under stated assumptions**. Tenant isolation tests must check both responses and underlying queries/policies, not just a 400 status code.

### 14.3. Unit tests for the cursor codec

Tests to run in isolation:

```text
encode(state) -> token
decode(token, matching tenant/scope/size/time) -> matching state

decode(token altered by one byte) -> InvalidCursorException
decode(token with wrong tenant) -> InvalidCursorException
decode(token with wrong filter fingerprint) -> InvalidCursorException
decode(expired token) -> InvalidCursorException
decode(malformed Base64URL token) -> InvalidCursorException
decode(token signed by unknown key) -> InvalidCursorException
decode(token with invalid schema/version) -> InvalidCursorException
```

For signed cursors, editing a payload and re-computing a *valid* HMAC with the test key does not test "tampering without the secret"; include tests that mutate the token **without re-signing** to prove signature verification works.

## 15. Common implementation mistakes

### 15.1. Treating Base64URL as a signature

Merely Base64-encoding JSON provides zero tamper protection. Users can decode it and raise `size`, switch `tenant`, or change the last ID. Sign with HMAC or use server-side state whenever fields influence query logic.

### 15.2. Embedding access permissions inside the cursor

The backend reads `tenantId`/`role` from the cursor and queries without re-authenticating. A signed cursor proves only that the server issued the token previously—**not that the current caller is still authorized**.

### 15.3. Forgetting to bind filter/sort

A token issued for `status=PAID` is sent back with `status=PENDING`. If the server reads only the last ID, it returns the wrong page. Bind scope inside the token and validate it on every request.

### 15.4. Sorting only by a non-unique timestamp

Rows sharing `createdAt` can be skipped. Use a unique tie-breaker and matching seek predicate.

### 15.5. Generating nextCursor from the extra row

The server fetches 21 rows for `size=20` and builds the cursor from row 21. Row 21 was never returned on page 1 and gets skipped on page 2. Always build the cursor from **row 20**.

### 15.6. Using HMAC and claiming payload confidentiality

HMAC ensures integrity/authenticity under a secret key, without encrypting the JSON. Keep PII and secrets out of payloads; if required, use AEAD or stateful tokens.

### 15.7. Missing key rotation support

Every service restart generates a fresh random key, or deployments swap signing keys without retaining old verification keys. Live cursors within TTL suddenly fail randomly, breaking client pagination. Distribute shared keys consistently and plan rotation windows.

### 15.8. Treating cursors as absolute snapshots

Head inserts cause fewer duplicates than offset, yet filter updates, deletes, late-arriving data, and mutable sort fields still change results. When a product needs an immutable list, design snapshots with appropriate retention and cost controls.

### 15.9. Returning HTTP 200 with an empty list for bad cursors

Clients assume they reached the end of the collection, hiding pagination bugs. Return 4xx per contract and instruct clients to restart from page 1.

### 15.10. Logging raw cursors and token-bearing URLs

Cursors in query strings leak into access logs, browser history, referrers, and telemetry tools readable by many operators. Use HTTPS, query-string redaction in logs, appropriate `Referrer-Policy` headers, and keep private data out of tokens. For strict confidentiality, consider a POST search endpoint with a contracted body or server-side token lookups, while still managing body logging and caching semantics.

### 15.11. Leaving token size and complexity unbounded

Huge inputs or deeply nested JSON waste CPU and memory before hitting the DB. Bound token length, syntax, decoded payload size, schema, and request rates; verify signatures before parsing payloads.

### 15.12. Running keyset queries without indexes

Cursors do not magically make every query fast. If the database still sorts the entire table or scans inefficiently against filters, pages remain slow. Inspect query plans on representative data, balancing indexes against write cost.

## 16. Observability, operations, and performance bounds

Track:

| Metric / signal | Question answered |
|---|---|
| `GET /orders` p50/p95/p99 by filter shape | Are deep pages slower than page 1? |
| Rows scanned vs. rows returned | Are keyset predicates and indexes working effectively? |
| Invalid/expired/scope-mismatch cursor rate | Are clients mis-integrating, are TTLs too short, or are probes occurring? |
| 401/403 rate on cursor requests | Is authorization being re-checked properly? |
| `hasMore` and items per page | Are `size+1`, filters, and cursor logic dropping items? |
| Query, index, DB CPU/IO cost | What are the bandwidth/CPU/storage trade-offs? |
| Usage of old token versions/keys | Can old keys be rotated and retired safely? |
| Total traversal duration | Does TTL cover realistic user journeys? |

Never log raw cursors, signing keys, access tokens, or personal data purely for debugging. Log **version**, validation outcome, error category, correlation ID, and optionally a one-way hash of the token when justified under data-protection policies.

When using CDNs or HTTP caches, remember paginated results usually vary by tenant/permissions and contain tokens in URLs. Never cache solely by path while ignoring queries or auth scope. For private orders, `Cache-Control: private, no-store` is the conservative choice in our examples; any other caching requires security and freshness review.

## 17. Guided practice exercises

### Exercise A — Finding the skipped-record bug

The database stores orders ordered by `created_at DESC, id DESC`:

```text
(09:05, 105), (09:04, 104), (09:03, 103),
(09:02, 102), (09:01, 101)
```

The client fetches the first 3 items, after which a new row `(09:06, 106)` is inserted.

1. What does offset pagination `offset=3` return, and why can it duplicate?
2. What does keyset pagination with boundary `(09:03,103)` return?
3. If `(09:02,102)` is deleted before page 2, how do the results change?
4. When is a true snapshot needed instead of a keyset cursor?

### Exercise B — Validity scope

A token is signed for `tenant=A, status=PAID, size=20, sort=createdAtDesc`. The client sends it back in these situations:

- Still tenant A, same filter and size.
- Tenant B holding tenant A's token.
- Tenant A, changing status to CANCELLED.
- Tenant A, increasing size to 100.
- Tenant A, expired token.
- Tenant A, order-read permission revoked.

Determine which cases are allowed and the appropriate HTTP response per the chosen contract. Explain **why a valid HMAC token never replaces authorization**.

### Exercise C — Signatures and confidentiality

A system uses `base64url(JSON)` as a cursor. Do the following:

1. Describe how a user can alter `lastId` or `size` undetected by the server.
2. Design a payload with version, scope, position, and expiry.
3. Describe the HMAC signing/verification and timestamp-check flow.
4. Explain why HMAC does not hide `tenantId` inside the payload.
5. Compare switching to AEAD vs. server-side state in terms of cost, revocation, and privacy.

### Exercise D — Designing a tested Spring API

Design `GET /api/orders?status=PAID&size=20&cursor=...`:

- Orders belong to tenants; derive tenant from authenticated principal.
- Fixed sort: `created_at DESC, id DESC`.
- Allowed `size` from 1 to 100.
- HMAC cursor with 15-minute expiry, binding tenant, normalized filter, size, and sort.
- Cursor errors return 400 Problem Details; authentication/authorization errors return matching statuses.
- Generate `nextCursor` from the last returned record, `hasMore` via `size+1` query.
- At least 6 tests covering tied timestamps, tampering, expiry, filter changes, cross-tenant tokens, and new inserts.

Write parameterized SQL, response DTOs, OpenAPI, and explain multi-instance key management. State assumptions regarding snapshots/watermarks and limitations when statuses update mid-traversal.

### Exercise E — Risk-based design review

An API paginates by `updated_at DESC`, embeds raw user emails in the cursor, and hard-codes the signing key in the repository. On deployment, all existing cursors break, and several responses leak Tenant B rows to Tenant A.

Categorize the issues into **pagination correctness, confidentiality, key management, and authorization**. Propose remediation steps, priority order, and test evidence. Why can neither lengthening cursor TTL nor encrypting tokens fix the data leak if the query lacks a tenant predicate?

## 18. Pre-production review checklist

- [ ] Endpoint publishes cursor as an opaque token; clients never rely on payload internals.
- [ ] Sort order is deterministic, with a unique tie-breaker and direction-matched seek predicates.
- [ ] Sort keys match consistency needs and avoid frequent mutations between pages.
- [ ] Cursor binds tenant/principal scope, canonicalized filters, sort, size, and expiration.
- [ ] Every request authenticates and authorizes; tenant is enforced in DB queries.
- [ ] Cursor uses HMAC signing or equivalent protection; verified before parsing data.
- [ ] If payloads carry sensitive fields, authenticated encryption or server-side stateful tokens are used.
- [ ] Keys are never hard-coded; all instances share a consistent key ring with rotation.
- [ ] Reusing a token after changing filter/sort/size is handled by an explicit contract.
- [ ] Bad signatures, oversized tokens, expirations, and unsupported versions return appropriate 4xx errors.
- [ ] Final page returns `hasMore=false` and `nextCursor=null`.
- [ ] Queries fetch `size+1`, yet `nextCursor` is built from **the last returned row**, not the extra row.
- [ ] Indexes support filters and ORDER BY; performance measured on representative data.
- [ ] Snapshot/watermark behavior and consistency limits are explicit, never promising zero duplicates/skips unconditionally.
- [ ] Raw cursors, secrets, and PII are kept out of logs and unauthorized shared caches.
- [ ] OpenAPI documents request/response shapes, lifetime, restart guidance, and Problem Details.
- [ ] Tested live mutations, concurrent writes, scope mismatches, tenant isolation, HMAC tampering, and key rotation.

## 19. Takeaways

An **opaque cursor** is a server-issued pagination bookmark that clients simply return intact. Correctness starts with **deterministic ordering and keyset/seek predicates**, not with Base64. **Validity scope** binds the cursor to its exact query and access context, while expiration and versioning keep the system maintainable.

**HMAC** detects token tampering, yet provides neither payload secrecy nor access rights; **authorization must be re-checked on every request and enforced in data queries**. Cursors prevent offset-shifting bugs, yet do not automatically provide an immutable snapshot. A strong REST API publishes those limits clearly, enforces consistent error contracts, manages keys safely, and proves ordering, scope, integrity, and authorization through tests.
