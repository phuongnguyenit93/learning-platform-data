# Keyset and Cursor Pagination

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **OFFSET/LIMIT pagination**, **keyset/seek pagination**, and **cursor pagination**.
2. Define a **deterministic sort order with a tie-breaker** so records are never skipped.
3. Write PostgreSQL queries for forward and backward keyset pagination using suitable indexes and seek predicates.
4. Use Java 17/JDBC to fetch `pageSize + 1` rows to compute `hasNext` and build a cursor from the last actually returned row.
5. Design HMAC-signed opaque cursors bound to tenant, filters, sort order, version, and expiration; never confuse cursors with authorization tokens.
6. Analyze INSERT/DELETE/UPDATE, read replicas, and transaction isolation across API calls.
7. Test NULLs, tied timestamps, mixed sorting, invalid cursors, performance, and multi-tenancy concerns.

This lesson belongs to the **Querying and Pagination** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Module scope spans data modeling, schemas, queries/indexes, transactions, isolation, concurrency, Java persistence boundaries, connection errors, schema evolution, security, backups, and performance. Pagination ties these concepts together: it does not just slice results, it guarantees **ordering, data visibility, access boundaries, and query cost**.

## 1. OFFSET/LIMIT: Easy to Grasp, With Limits

For a tenant's order list, a typical query is:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 0;
~~~

Second page:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20;
~~~

`OFFSET n` tells the engine to skip the first `n` rows of **the result set at query time**. This suits small tables or UIs needing to jump straight to page N, yet has two major weaknesses:

- **Deep-page cost:** even with an index, the DB often has to scan past many entries to skip rows before a large offset.
- **Data mutating between requests:** INSERTs/DELETEs ahead of the offset shift row positions, causing duplicates or missing rows as users browse sequentially.

### 1.1. Duplicate Rows After an INSERT

~~~text
When reading page 1:
  [10, 9, 8, 7, 6, 5]

Page 1: LIMIT 3 OFFSET 0
  [10, 9, 8]

Another transaction INSERTs ID 11:
  [11, 10, 9, 8, 7, 6, 5]

Page 2: LIMIT 3 OFFSET 3
  [8, 7, 6]

ID 8 appears twice.
~~~

### 1.2. Skipped Rows After a DELETE

~~~text
Initially:
  [10, 9, 8, 7, 6, 5]

Page 1: [10, 9, 8]

Delete ID 10:
  [9, 8, 7, 6, 5]

Page 2: OFFSET 3 LIMIT 3
  [6, 5]

ID 7 was skipped.
~~~

There is no bug in SQL; it is the inevitable outcome of using absolute positions over a changing dataset. An index can make the query faster, yet it cannot fix shifting offset semantics.

## 2. Keyset Pagination: "Continue from the Last Key"

Instead of counting how many rows to skip, keyset uses **the sort key of the previous page's last row**.

With simple ordering:

~~~sql
SELECT order_id
FROM orders
WHERE tenant_id = 42
ORDER BY order_id DESC
LIMIT 3;
~~~

If the first page is `[110,109,108]`, the next page is:

~~~sql
SELECT order_id
FROM orders
WHERE tenant_id = 42
  AND order_id < 108
ORDER BY order_id DESC
LIMIT 3;
~~~

Result: `[107,106,105]`. Inserting ID 111 at the head of the list does not shift row 108's offset, so the next page does not repeat 108.

### 2.1. How Does Keyset Differ from Cursor?

- **Keyset/seek pagination** is a *query technique*: predicates rely on boundary row keys.
- **Cursor pagination** is an *API interface*: the client passes a token representing continuation state.
- A stateless cursor typically encodes **keyset + query/tenant/sort/expiry metadata**.
- Server-side cursors can hold state on the DB/server with separate lifecycles and resource costs; they are not the same as opaque keyset tokens.

Clients should treat cursors as **opaque**: store and pass the token back as-is, never editing internal IDs or timestamps to jump positions.

## 3. Mandatory Requirement: Total and Stable Ordering

This query leaves order underspecified:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC
LIMIT 2;
~~~

If multiple orders share `created_at`, the DB may return them in any secondary order. Add a unique key:

~~~sql
ORDER BY created_at DESC, order_id DESC
~~~

Within a single tenant, if `(tenant_id,order_id)` is the primary key, then `(created_at,order_id)` suffices to break all ties.

### 3.1. Why Does Timestamp Alone Skip Rows?

| order_id | created_at |
| ---: | --- |
| 105 | 09:30:00 |
| 104 | 09:30:00 |
| 103 | 09:30:00 |
| 102 | 09:29:00 |
| 101 | 09:28:00 |

First page of size 2: `[105,104]`. A cursor holding only timestamp `09:30:00` with `WHERE created_at < '09:30:00'` on the next page will **skip 103**. Using `<=` can re-read `105/104`.

You must use both `(09:30:00,104)`:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-11-22 09:30:00+07', 104)
ORDER BY created_at DESC, order_id DESC
LIMIT 2;
~~~

When both sort keys are DESC, smaller tuples represent rows **after the boundary**.

### 3.2. Which Sort Keys Should You Choose?

Prefer sort keys that are:

1. Non-NULL or governed by explicit NULL rules.
2. Rarely changed—ideally immutable over the record's lifecycle.
3. Paired with a unique tie-breaker.
4. Backed by an index covering filter + order.
5. Consistent in data type, precision, and collation across requests.
6. Free of sensitive information inside tokens.

Immutable `created_at` is a common candidate; `updated_at` or constantly changing popularity scores easily move rows across boundaries and cause duplicates or gaps.

## 4. PostgreSQL Schema and Indexes

Multi-tenant SaaS example:

~~~sql
CREATE TABLE tenants (
    tenant_id BIGINT PRIMARY KEY,
    tenant_name TEXT NOT NULL
);

CREATE TABLE orders (
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    order_id BIGINT GENERATED BY DEFAULT AS IDENTITY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    status TEXT NOT NULL
        CHECK (status IN ('NEW','PAID','CANCELLED')),
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    PRIMARY KEY (tenant_id, order_id)
);
~~~

In this example, `created_at` is assigned by the DB and **never updated**. To enforce that across all writers, back it up with permissions, triggers, or DB constraints; Java conventions alone are insufficient. `clock_timestamp()` does not equal commit timestamp, so chronological order by it may not strictly match commit order under concurrent transactions.

Index for an all-status feed:

~~~sql
CREATE INDEX idx_orders_tenant_recent
ON orders (tenant_id, created_at DESC, order_id DESC);
~~~

Index for queries filtering frequently by status:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent
ON orders (tenant_id, status, created_at DESC, order_id DESC);
~~~

The two indexes serve different purposes: when `status` precedes `created_at` in the index, queries that do not filter by `status` may not leverage the overall `created_at` order optimally. Do not create indexes for every combination without measuring workload and write costs.

### 4.1. Keyset Query with a Composite Key

First page:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
~~~

Next page:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE tenant_id = ?
  AND (created_at, order_id) < (?, ?)
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
~~~

JDBC binds parameters in exact order. Never interpolate client values into SQL literals.

## 5. Comparison Formulas by Sort Direction

For `ORDER BY created_at DESC, order_id DESC`:

~~~sql
WHERE (created_at, order_id) < (:lastTime, :lastId)
~~~

Semantically equivalent to:

~~~sql
WHERE created_at < :lastTime
   OR (created_at = :lastTime AND order_id < :lastId)
~~~

For `ORDER BY created_at ASC, order_id ASC`, the next-page comparison flips to `>`.

| ORDER BY | "Next page" |
| --- | --- |
| `a DESC, id DESC` | `(a,id) < (lastA,lastId)` |
| `a ASC, id ASC` | `(a,id) > (lastA,lastId)` |

**When mixing ASC and DESC**, never apply tuple `<` or `>` mechanically.

For example:

~~~sql
ORDER BY priority DESC, created_at ASC, order_id ASC
~~~

The seek predicate is:

~~~sql
WHERE priority < :priority
   OR (
       priority = :priority
       AND created_at > :created_at
   )
   OR (
       priority = :priority
       AND created_at = :created_at
       AND order_id > :order_id
   )
~~~

`:name` placeholders are illustrative. Plain JDBC `PreparedStatement` uses `?` unless a framework provides named parameters. For multiple sort options, use an **allowlist** of SQL shapes, seek predicates/indexes, and matching cursor formats.

## 6. Fetching `pageSize + 1` to Detect More Pages

Suppose page size = 3. Query `LIMIT 4`.

~~~text
DB returns [A,B,C,D]
API items=[A,B,C]
hasNext=true
next cursor = key of C

DB returns [A,B]
API items=[A,B]
hasNext=false
next cursor=null
~~~

**Common mistake:** using D's key (the extra probe row) as the next cursor. Then the next request starts after D, causing D **to never be displayed at all**.

If the DB returns exactly 3 rows when queried with `LIMIT 4`, `hasNext=false` since no fourth row exists. Querying only `LIMIT 3` gives insufficient information to tell "more pages exist" apart from "exactly the last 3 rows."

### 6.1. Capping Page Size

- Reject page sizes below 1.
- Enforce a workload-appropriate maximum, such as 100.
- Ensure `limit+1` cannot overflow.
- Never allow clients to pass huge limits to dump millions of rows over an interactive API.
- Provide dedicated endpoints/export pipelines for bulk data downloads.

## 7. API Contract with an Opaque Cursor

First request:

~~~text
GET /api/orders?status=PAID&limit=3
Authorization: Bearer <token>
~~~

Illustrative response:

~~~json
{
  "items": [
    {"orderId": 105, "createdAt": "2026-11-22T02:30:00Z", "status": "PAID"},
    {"orderId": 104, "createdAt": "2026-11-22T02:30:00Z", "status": "PAID"},
    {"orderId": 103, "createdAt": "2026-11-22T02:29:00Z", "status": "PAID"}
  ],
  "hasNext": true,
  "nextCursor": "<opaque-signed-cursor>"
}
~~~

Subsequent request:

~~~text
GET /api/orders?status=PAID&limit=3&cursor=<opaque-signed-cursor>
~~~

**The tenant must be determined from the authenticated/authorized principal**, never from an arbitrary client parameter. A cursor may embed the tenant, yet it is not a permission grant. A user whose tenant access was revoked must be blocked even while holding a valid old cursor token.

### 7.1. State That Belongs in the Cursor

| Field | Reason |
| --- | --- |
| Token version | Supports schema/decoding evolution |
| Tenant scope | Prevents reusing cursors across tenants |
| Sort ID/direction | Prevents applying a position from a different sort |
| Filter or fingerprint | Disallows switching filters mid-pagination |
| Last sort key and tie-breaker | Locates exact boundary |
| Expiration | Bounds token lifetime |
| Optional anchor/snapshot ID | Supports specialized consistency contracts |
| Optional key ID | Supports rotating HMAC secrets |

Base64url is purely **encoding**, providing no confidentiality. Never store passwords, access tokens, PII, or customer data in cursors.

## 8. Java 17/JDBC: Tenant-Scoped Keyset Queries

Example repository using real JDBC; receives a tenant ID already authorized by the service layer. Filters are allowlisted and limits are capped before SQL runs.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrdersKeysetRepository {
    public record Key(Instant createdAt, long orderId) {
        public Key {
            if (createdAt == null || orderId <= 0) {
                throw new IllegalArgumentException("Invalid seek key");
            }
        }
    }

    public record OrderRow(
            long orderId,
            Instant createdAt,
            String status,
            BigDecimal amount) {}

    public record Page(
            List<OrderRow> items, boolean hasNext, Key nextKey) {}

    private final DataSource source;

    public OrdersKeysetRepository(DataSource source) {
        this.source = source;
    }

    public Page list(long authorizedTenantId,
                     String statusFilter,
                     Key after,
                     int requestedLimit) throws SQLException {

        if (authorizedTenantId <= 0) {
            throw new IllegalArgumentException(
                    "Authorized tenant is required");
        }
        if (!"ALL".equals(statusFilter)
                && !"NEW".equals(statusFilter)
                && !"PAID".equals(statusFilter)
                && !"CANCELLED".equals(statusFilter)) {
            throw new IllegalArgumentException("Invalid status");
        }
        if (requestedLimit < 1 || requestedLimit > 100) {
            throw new IllegalArgumentException(
                    "Page limit out of range");
        }

        StringBuilder sql = new StringBuilder("""
            SELECT order_id, created_at, status, total_amount
            FROM orders
            WHERE tenant_id = ?
            """);

        boolean filtered = !"ALL".equals(statusFilter);
        if (filtered) {
            sql.append(" AND status = ?");
        }
        if (after != null) {
            sql.append(" AND (created_at, order_id) < (?, ?)");
        }
        sql.append("""
            ORDER BY created_at DESC, order_id DESC
            LIMIT ?
            """);

        List<OrderRow> fetched = new ArrayList<>();

        try (Connection c = source.getConnection();
             PreparedStatement p =
                     c.prepareStatement(sql.toString())) {

            int i = 1;
            p.setLong(i++, authorizedTenantId);
            if (filtered) {
                p.setString(i++, statusFilter);
            }
            if (after != null) {
                p.setObject(i++, OffsetDateTime.ofInstant(
                        after.createdAt(), ZoneOffset.UTC));
                p.setLong(i++, after.orderId());
            }
            p.setInt(i, requestedLimit + 1);

            try (ResultSet r = p.executeQuery()) {
                while (r.next()) {
                    OffsetDateTime at = r.getObject(
                            "created_at", OffsetDateTime.class);
                    fetched.add(new OrderRow(
                            r.getLong("order_id"),
                            at.toInstant(),
                            r.getString("status"),
                            r.getBigDecimal("total_amount")));
                }
            }
        }

        boolean hasNext = fetched.size() > requestedLimit;
        List<OrderRow> visible = hasNext
                ? new ArrayList<>(
                        fetched.subList(0, requestedLimit))
                : fetched;

        Key next = null;
        if (hasNext && !visible.isEmpty()) {
            OrderRow last = visible.get(visible.size() - 1);
            next = new Key(last.createdAt(), last.orderId());
        }
        return new Page(List.copyOf(visible), hasNext, next);
    }
}
~~~

### 8.1. Limitations of the Java Example

- `authorizedTenantId` must come from authentication/authorization logic; the repository does not authenticate callers itself.
- Reads PostgreSQL `TIMESTAMPTZ` as `OffsetDateTime` and converts to `Instant`; never truncate microseconds in cursors.
- `StringBuilder` concatenates only **fixed SQL fragments**, never user strings as column names.
- If the app uses RLS driven by a transaction-local tenant setting, set the scope before querying within the **same transaction/connection** per the designed policy.
- `Page.nextKey` is an internal Java object; the API layer must encode/sign it before issuing it to clients.
- The query fetches one page's rows and closes `ResultSet`/`PreparedStatement`/`Connection`; never hold connections across HTTP requests.
- Suitable indexes must be verified with real `EXPLAIN`, rather than assuming PostgreSQL automatically picks the expected index.

## 9. API Cursors Must Be Signed and Permission-Checked

A cursor should not be a raw ID string the client can freely alter. For stateless tokens, encode the payload and sign it with **HMAC-SHA256**.

Sample fields:

~~~text
version          = v1
tenant_id        = 42
filter           = PAID
sort             = created_at_desc_order_id_desc
last_created_at  = 2026-11-22T02:29:00Z
last_order_id    = 103
expires_at       = 2026-11-22T03:00:00Z
~~~

Proper processing flow:

1. API authenticates user and resolves authorized tenant.
2. Validate `status`, `limit`, and `sort` against allowlists.
3. Decode cursor and verify HMAC using a key from a secret manager.
4. Check tenant, filter/sort, expiration, and version match the request.
5. Bind the verified last key in JDBC.
6. Sign the next cursor from the last key **actually returned**.
7. Return consistent metadata.

**HMAC does not replace authentication or authorization.** It merely detects payload tampering by attackers who lack the key.

### 9.1. Risks Without Signatures or Context Binding

- Client edits `last_order_id` to probe data outside UI boundaries.
- Tenant A's cursor is submitted on a request for tenant B.
- Page 1 used `status=PAID`, page 2 switches to `status=NEW` while keeping the PAID cursor.
- A cursor from a different sort order is reused and yields corrupted pages.
- Overly long cursors spike CPU/memory during decoding.
- Old tokens are submitted after schema or sort-semantics changes.

Even when position confidentiality is unnecessary (e.g., fully public APIs), permission controls, input validation, and consistency checks still apply. **A validly signed cursor does not prove the caller still has permission to view rows.**

## 10. Java 17: Minimal HMAC Cursor Codec

This example uses a status allowlist, a fixed sort order, version, and expiry. Payload is Base64URL-encoded and signed with HMAC-SHA256; contains no secrets or PII.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class CursorCodec {
    private static final String SORT =
            "created_at_desc_order_id_desc";
    private static final Base64.Encoder ENC =
            Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DEC =
            Base64.getUrlDecoder();

    public record Key(Instant createdAt, long orderId) {}

    private final byte[] hmacKey;

    public CursorCodec(byte[] hmacKey) {
        if (hmacKey == null || hmacKey.length < 32) {
            throw new IllegalArgumentException(
                    "At least 32 random secret bytes required");
        }
        this.hmacKey = hmacKey.clone();
    }

    public String encode(long tenantId,
                         String status,
                         Key last,
                         Instant expiresAt) {
        validateStatus(status);
        if (tenantId <= 0 || last == null
                || last.createdAt() == null
                || last.orderId() <= 0
                || expiresAt == null) {
            throw new IllegalArgumentException("Invalid cursor data");
        }

        String payload = String.join("|",
                "v1",
                Long.toString(tenantId),
                status,
                SORT,
                last.createdAt().toString(),
                Long.toString(last.orderId()),
                Long.toString(expiresAt.getEpochSecond()));

        byte[] data = payload.getBytes(StandardCharsets.UTF_8);
        return ENC.encodeToString(data) + "."
                + ENC.encodeToString(sign(data));
    }

    public Key decode(String token,
                      long authorizedTenant,
                      String requestedStatus,
                      Instant now) {
        validateStatus(requestedStatus);
        if (token == null || token.isBlank()
                || token.length() > 2048 || now == null) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        String[] parts = token.split("\\.", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        final byte[] data;
        final byte[] signature;
        try {
            data = DEC.decode(parts[0]);
            signature = DEC.decode(parts[1]);
        } catch (IllegalArgumentException badEncoding) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        if (!MessageDigest.isEqual(sign(data), signature)) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        String payload = new String(
                data, StandardCharsets.UTF_8);
        String[] fields = payload.split("\\|", -1);
        if (fields.length != 7
                || !"v1".equals(fields[0])
                || !SORT.equals(fields[3])) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        try {
            long tenant = Long.parseLong(fields[1]);
            long orderId = Long.parseLong(fields[5]);
            Instant createdAt = Instant.parse(fields[4]);
            long expiry = Long.parseLong(fields[6]);

            if (tenant != authorizedTenant
                    || !requestedStatus.equals(fields[2])
                    || orderId <= 0
                    || now.getEpochSecond() >= expiry) {
                throw new IllegalArgumentException("Invalid cursor");
            }
            return new Key(createdAt, orderId);
        } catch (NumberFormatException
                 | java.time.format.DateTimeParseException badData) {
            throw new IllegalArgumentException("Invalid cursor");
        }
    }

    private static void validateStatus(String value) {
        if (!"ALL".equals(value)
                && !"NEW".equals(value)
                && !"PAID".equals(value)
                && !"CANCELLED".equals(value)) {
            throw new IllegalArgumentException("Invalid filter");
        }
    }

    private byte[] sign(byte[] payload) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(hmacKey, "HmacSHA256"));
            return mac.doFinal(payload);
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException(
                    "HMAC not available", error);
        }
    }
}
~~~

### 10.1. Limitations of the Sample Code

- This is an **educational example**; production needs key rotation/`keyId` and multi-release token compatibility policies.
- **Base64 does not encrypt data**; anyone can decode the token to inspect `lastId` and timestamp.
- Never hardcode or log HMAC keys; load from a secret manager and follow rotation/permission procedures.
- `MessageDigest.isEqual` avoids directly leaking byte mismatch positions the way naive `Arrays.equals` does; still avoid leaking error details via unrelated branches.
- Expiration bounds token lifetime yet does not prevent **replays** before expiry. For read cursors, replay is normally allowed by contract.
- With multiple filters, canonicalize and sign **every filter affecting the query**; the sample binds only `status`.
- Bound token length before decoding to mitigate oversized-input risks.
- Every request must still authenticate the principal and check tenant authorization independently.
- The token omits `pageSize`; changing page size between requests is valid in this example if the API allows that policy. To lock `pageSize`, include it in the signed payload.
- Timestamps must round-trip from the DB without precision loss; never use client-supplied timestamps as seek keys.

## 11. Combining Repository and Cursor in the API Layer

Pseudocode for an authenticated request:

~~~text
function listOrders(principal, request):
    tenant = authorizeTenant(principal, request.workspace)
    status = normalizeAndAllowlist(request.status)
    pageSize = validateLimit(request.limit, 1, 100)

    if request.cursor exists:
        seekKey = codec.decode(
            request.cursor, tenant.id, status, now())
    else:
        seekKey = null

    page = repository.list(
        tenant.id, status, seekKey, pageSize)

    if page.hasNext:
        nextCursor = codec.encode(
            tenant.id, status, page.nextKey,
            now() + permittedCursorTTL)
    else:
        nextCursor = null

    return {
      items: page.items,
      hasNext: page.hasNext,
      nextCursor: nextCursor
    }
~~~

Keep these steps in strict order:

1. **Authenticate/authorize** tenant before using the cursor.
2. **Normalize filters** against a fixed contract.
3. **Verify cursor signature** before extracting keys for SQL.
4. **Bind** tenant, status, and keyset via `PreparedStatement`.
5. Build the cursor from **the last row actually sent to the client**, not the extra probe row.

### 11.1. Changing Filters Between Pages

If page 1 used `status=PAID` and page 2 sends `status=NEW`, a cursor holding keys from the PAID set is no longer a valid position in the NEW set. The API should reject mismatched tokens rather than reusing that key with the new filter and returning strange results.

With multiple filters like `createdFrom`, `createdTo`, `searchText`, `region`, or `minAmount`, you must:

- Normalize default values.
- Normalize time zones / instants.
- Define semantics for empty strings, NULLs, and whitespace.
- Use a canonical payload or fingerprint when signing.
- Apply identical normalization during querying and token verification.

If filters are omitted from the signature, changing them mid-pagination creates **inconsistent traversal** even with a valid cursor signature.

## 12. Reverse Pagination: Going Back to the Previous Page

Given standard ordering `ORDER BY created_at DESC, order_id DESC`, if the current page starts at `firstKey`, finding rows **immediately preceding** it requires `>` and querying in **ASC order to pick the closest rows**:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = ?
  AND (created_at, order_id) > (?, ?)
ORDER BY created_at ASC, order_id ASC
LIMIT ?;
~~~

After fetching up to `pageSize + 1` rows, drop the probe row if present, then **reverse the list in Java** to restore standard DESC display order.

### 12.1. Why Not Use ORDER BY DESC?

~~~text
Original order:
  [12, 11, 10, 9, 8, 7, 6, 5]

Current page: [9, 8, 7]
First key = 9

Rows immediately before 9: [12, 11, 10]

Wrong query on large data:
  WHERE id > 9 ORDER BY id DESC LIMIT 3
  would pick the largest IDs far away from 9.

Right query:
  WHERE id > 9 ORDER BY id ASC LIMIT 3
  -> [10, 11, 12]
  reverse in Java -> [12, 11, 10]
~~~

For backward queries, `>` selects items ahead of the boundary while `ORDER BY ASC` grabs the rows **closest to the boundary**, not the top of the entire dataset.

### 12.2. Metadata When Supporting Previous

An API can return:

~~~json
{
  "items": ["..."],
  "nextCursor": "<cursor-based-on-last-row>",
  "previousCursor": "<cursor-based-on-first-row>"
}
~~~

Tokens must embed a signed `direction=AFTER` or `BEFORE` flag if both share the endpoint. `hasPrevious` must be computed accurately from the backward probe, never inferred from whether `nextCursor` exists.

Keyset fits "previous/next" navigation, yet cannot easily jump directly to "page 100." If the UI strictly requires page numbers, evaluate other designs instead of pretending cursors are offsets.

## 13. NULLs and Special Ordering Rules

In PostgreSQL, a tuple comparison involving NULL can evaluate to UNKNOWN. Therefore:

~~~sql
WHERE (optional_score, order_id) < (?, ?)
~~~

does not automatically handle rows with `optional_score IS NULL` properly.

### 13.1. Example: score DESC NULLS LAST

Order:

~~~sql
ORDER BY score DESC NULLS LAST, order_id DESC
~~~

When the previous page's last key has a **non-NULL score**, the remaining rows include smaller scores, equal scores with smaller IDs, and then the NULL bucket:

~~~sql
WHERE
    score < :lastScore
    OR (score = :lastScore AND order_id < :lastId)
    OR score IS NULL
ORDER BY score DESC NULLS LAST, order_id DESC;
~~~

When the last key's **score is NULL**, only the NULL bucket with smaller IDs remains:

~~~sql
WHERE score IS NULL
  AND order_id < :lastId
ORDER BY score DESC NULLS LAST, order_id DESC;
~~~

These snippets illustrate seek conditions; a multi-tenant application must still add `tenant_id = ?` and bind properly. In production, thoroughly test **the transition from the non-NULL bucket into the NULL bucket**.

### 13.2. COALESCE Can Be Hazardous

Do not blindly use:

~~~sql
ORDER BY COALESCE(score, 0) DESC
~~~

when `score=0` is a real value that must remain distinct from NULL. `COALESCE` can erase semantics or introduce false ties. If using a sentinel, prove the sentinel can never occur as a real value and ensure a matching expression index exists.

### 13.3. Text, Collation, Unicode

When sorting by names:

- Collation governs accented characters, case folding, and Unicode ordering.
- Distinct strings can compare equal under certain collations.
- A unique tie-breaker remains essential.
- Verify the query and index use the same collation.
- Upgrading collation versions or sort rules can invalidate older cursors; token versions/TTLs help manage transitions.

Never use sort keys that are non-deterministic or dependent on client locales without pinning exact SQL semantics.

## 14. Effects of INSERT, DELETE, and UPDATE Between Requests

**Keyset does not automatically create an immutable snapshot.** In PostgreSQL `READ COMMITTED`, page 1 and page 2 typically run in separate statements/transactions and can observe different commits.

### 14.1. New INSERT Ahead of the Boundary

With immutable sort keys:

~~~text
Page 1: [10, 9, 8] -> cursor 8

New INSERT ID 11 at head:
  [11, 10, 9, 8, 7, 6]

Page 2: WHERE id < 8
  [7, 6, ...]
~~~

Unlike OFFSET, the cursor is not shifted by an INSERT ahead of the boundary. This is a major advantage for newest-to-oldest feeds.

### 14.2. INSERT with an Older Sort Key

A backfill job may insert a row after page 1 while assigning a `created_at` older than the cursor. That row can appear on page 2 even though **it did not exist at the time of page 1**.

Therefore, keyset **does not guarantee all rows belong to one point-in-time snapshot** under backdated INSERTs.

### 14.3. DELETE of an Unread Row

A deleted row cannot appear on a later page. With keyset, deleting a row before the cursor does not shift the starting position, yet there is no guarantee that **every row that existed at the start** will be returned in a live feed.

### 14.4. UPDATE on Sort Key Causes Skips or Duplicates

Sorting by `updated_at DESC`:

~~~text
Initially:
  [A(10), B(9), C(8), D(7)]

Page 1:
  [A(10), B(9)] -> cursor=9

UPDATE C: 8 -> 11
New order:
  [C(11), A(10), B(9), D(7)]

Page 2 WHERE score < 9:
  [D(7)]
C is skipped.
~~~

Conversely, if A was already returned and then updated to a key smaller than the cursor, A can appear a second time. If the product needs stable traversal, pick an immutable sort key or design an explicit snapshot/watermark.

### 14.5. `created_at` and COMMIT Order Are Not Necessarily Identical

Two transactions can assign `created_at` in order A then B, yet commit in order B then A. A late-committing row can bear a timestamp "older" than rows already displayed.

Thus, even when `created_at` is immutable, it is not a **commit-order snapshot marker**. Never advertise "guaranteed never to miss any recently committed transaction" if creation order differs from commit order.

## 15. Anchors vs. Snapshots: Distinguishing Guarantees

An API can store an **anchor key** marking the head of the first page to block newer rows from appearing ahead:

~~~text
anchor  = (first created_at, first order_id)
lastKey = (previous page last created_at, previous page last order_id)
~~~

On subsequent calls:

~~~sql
WHERE tenant_id = ?
  AND (created_at, order_id) <= (?, ?)  -- anchor
  AND (created_at, order_id) <  (?, ?)  -- lastKey
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
~~~

An anchor caps the "top window" by sort key, yet **is not equivalent to an MVCC snapshot**: backdated inserts, updates, or deletes still change membership.

### 15.1. When Exporting an Exact Fixed Dataset Is Required

Stronger options exist:

1. **Materialized snapshot IDs:** build an export list of IDs/session at start time, then paginate over this snapshot.
2. **Temporal/versioned data:** support "as of" queries by meaningful version/transaction sequence with explicit guarantees.
3. **Batch jobs with watermarks, checkpoints, and deduplication:** accept re-processing while ensuring correct final business state.
4. **Transaction snapshot held across a short, controlled job:** fits certain batch workloads, provided connections and MVCC impact are managed.

Do not hold a PostgreSQL `REPEATABLE READ` transaction open across dozens of HTTP scroll clicks over hours without assessing vacuum/connection pinning, transaction age, and cleanup.

PostgreSQL's `pg_export_snapshot` has strict lifetime constraints tied to the exporting transaction; **a snapshot identifier is not a long-lived HTTP cursor**.

## 16. Isolation, Replicas, and Read-Your-Writes

- **READ COMMITTED:** each statement sees a separate snapshot; pages 1 and 2 can differ.
- **REPEATABLE READ in one transaction:** offers a more stable snapshot, yet holding transactions across multiple HTTP requests is rarely suitable.
- **SERIALIZABLE:** can throw `40001`; not a default "fix" for stateless cursors.
- **Read replicas:** can lag behind primary; page 1 from primary and page 2 from a lagging standby may miss recently committed rows.
- **Async failover:** if the standby lacked ACKed commits, a cursor cannot reconstruct missing history; factor in RPO.

If the API promises **read-your-writes** for newly created orders, route reads to the primary or a mechanism ensuring the replica has caught up to the required state. An HMAC cursor protects position integrity, not data freshness.

### 16.1. Transactions Do Not Replace Authorization

Even inside a consistent snapshot transaction, if a query omits `WHERE tenant_id=?` or uses an overly broad role, cross-tenant exposure still occurs. Isolation and authorization are orthogonal properties.

## 17. Performance: Why Keyset Usually Shines at Deep Pages

With a matching index `(tenant_id, created_at DESC, order_id DESC)`, the DB can seek directly to the boundary and read a small slice of subsequent rows. `OFFSET` may have to traverse many rows just to skip them.

Still, **never claim keyset is always O(1)**:

- Unselective or unindexed filters may scan many rows.
- JOINs, aggregates, or ORDER BY expressions can force expensive sorts or steps.
- Index-only scans depend on the visibility map and selected columns.
- Cache warmth vs. disk reads strongly affects latency.
- Scanned rows can exceed `pageSize` if post-index filters discard rows.
- The DB planner picks plans from statistics and costs, not code wishes.

### 17.1. Benchmarking with EXPLAIN

Deep OFFSET example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
~~~

Seek example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-01-01 00:00:00+00', 50000)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

Values are illustrative. A fair benchmark must pick a keyset boundary **corresponding to the same offset position on the same dataset/snapshot**. Never compare two mismatched positions and conclude from latency alone.

Check actual rows, loops, index scans, buffers hit/read, heap fetches, sorts, and execution time. `EXPLAIN ANALYZE` runs the query; follow safe procedures for write SQL and avoid running carelessly against production data.

### 17.2. `COUNT(*)` and Page Counts

Keyset does not give total page counts for free. An exact `COUNT(*)` over complex filters can be expensive.

Options:

- Omit `totalCount` for infinite scroll.
- Return an approximate count labeled "estimated."
- Cache counts with an explicit staleness policy.
- Compute counts on a separate analytics path.
- Use OFFSET for small tables needing random page jumps.

Do not slow down a fast feed by running a full-table `COUNT(*)` on every page when the UI does not need it.

## 18. Multi-Tenant Security and Resource Limits

A keyset query with valid sorting but no tenant filter still leaks data:

~~~sql
-- Wrong in a multi-tenant system:
SELECT order_id, created_at
FROM orders
WHERE (created_at, order_id) < (?, ?)
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
~~~

Proper **query scoping**:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = ?
  AND (created_at, order_id) < (?, ?)
ORDER BY created_at DESC, order_id DESC
LIMIT ?;
~~~

Additionally ensure:

1. Authenticate the user and authorize access to the requested tenant.
2. Verify token HMAC, filter/sort/version/expiry.
3. If using PostgreSQL RLS, set tenant context properly inside the transaction and use a runtime role without `BYPASSRLS`.
4. Reject oversized limits, overly long cursors, or over-budget filters/queries.
5. Include tenant/filter/cursor in cache keys, or prove an equivalent cache policy safe.
6. Apply rate-limiting/abuse protection on APIs capable of scanning large datasets.
7. Never log raw cursors, tokens, or SQL containing PII.
8. Respect revoked permissions even when the user holds an unexpired cursor.

**HMAC grants no permissions.** An untampered token can still be unauthorized once a user's membership changes.

## 19. When Should a Cursor Be Rejected?

A cursor may be invalid when:

- HMAC verification fails, the token is truncated, or encoding is malformed.
- TTL expired or token exceeds length limits.
- Tenant, status/filter, or sort disagrees with the request.
- Schema/token version is no longer supported.
- The HMAC key rotated and the verifying key is retired.
- The principal lost access to the tenant.
- Data moved across shards/databases, changing authority or semantics.
- Server-side snapshot/batch resources expired, if used by the architecture.

The API should return a clear **invalid/expired cursor** error instructing the caller to restart pagination. Never silently fall back to page 1 and return it looking like page 2; clients could ingest duplicates without realizing it.

### 19.1. HMAC Key Rotation

During rotation:

- Include a `keyId` in tokens or support two active keys during a transition window.
- Accept only approved keys; never derive keys from arbitrary client data.
- Never log or export keys.
- Ensure cursor TTL does not exceed old-key retention unless an explicit expiration behavior is documented.
- Test multi-instance rollouts running two revisions simultaneously.

Cursor versions during rollouts also need compatibility or controlled fallbacks; never flip sort order from DESC to ASC while accepting old tokens' keys.

## 20. PostgreSQL Integration Testing

Testing against PostgreSQL of the same family/version as production verifies tuple comparison semantics, NULL/collation behavior, and indexes; mock repositories do not prove real SQL works.

### 20.1. Fixture Intentionally Containing Many Tied Keys

~~~text
Tenant A, created_at 09:30: id 105, 104, 103
Tenant A, created_at 09:29: id 102
Tenant A, created_at 09:28: id 101

Tenant B, created_at 09:30: id 105, 104
~~~

Tenant A, page size 2:

~~~text
Page 1: [105,104] ; cursor = (09:30,104)
Page 2: [103,102] ; cursor = (09:29,102)
Page 3: [101]     ; hasNext=false
~~~

If fixtures lack duplicate `created_at` values, tests may miss a missing tie-breaker.

### 20.2. Mandatory Test Matrix

| Case | Expectation |
| --- | --- |
| No cursor, data exists | First page in exact order |
| Timestamp-tie tie-breaker | No ID sharing timestamp skipped |
| Exact fit to `pageSize` | `hasNext=false` thanks to `N+1` probe |
| Partial last page | `nextCursor=null` |
| Empty dataset | Empty items, null cursor |
| Page size 0/negative/over max | Rejected before DB |
| One byte tampered in HMAC token | Verification fails |
| Expired token | Rejected per contract |
| Tenant A cursor used for B | Rejected |
| PAID cursor used with NEW | Rejected |
| INSERT ahead of cursor | No boundary repeat like OFFSET |
| Backdated INSERT | May appear per live semantics |
| DELETE row on previous page | Does not shift cursor |
| UPDATE sort key | Test shows potential duplicate/skip |
| Reverse pagination | Returns rows closest to boundary in reversed order |
| Mixed ASC/DESC | Proper OR seek predicate |
| NULL sort key | Transitions cleanly across NULLS FIRST/LAST buckets |
| Unicode/collation | Unambiguous tie-breaker present |
| Microsecond timestamps | Encode/decode loses no precision |
| Replica lag | Never assumes reading newest data |
| Auth revoked | Old token cannot read tenant |
| Token/schema version change | Clear error/compatibility rules |

### 20.3. Assertions on Static Datasets

For static datasets, a useful invariant is:

~~~text
concat(page1.items, page2.items, ..., pageN.items)
  == SELECT all rows with same filter and ORDER BY
~~~

Also verify:

- Each row appears exactly once across the page sequence.
- Tuple `(created_at,id)` decreases monotonically.
- No page exceeds `pageSize`.
- Cursors point to the last **returned** row, not the probe row.
- Every row belongs to the authorized tenant.
- Filters remain invariant across the traversal.

On mutating data, never assert "never duplicates or skips" without stating immutable-key or snapshot assumptions. Explicitly test mutations the product allows.

## 21. Observing Pagination in Production

Useful signals:

| Metric | Purpose |
| --- | --- |
| `page_size` requested/served | Control load and client misuse |
| `cursor_invalid/expired` rate | Token version, filter, or rotation errors |
| API latency p50/p95/p99 by sort/filter | Spot slow deep-page queries |
| DB actual rows/buffers/sort spill | Evaluate index effectiveness |
| connection acquisition wait | Monitor pool pressure |
| transaction age | Verify no transactions stay open across pages |
| returned row count vs scanned rows | Detect filter/index mismatches |
| tenant authorization deny/RLS failures | Data safety |
| duplicate/gap incident reports | Sort-key mutations or token mismatches |
| config/query/token version | Catch post-rollout bugs |

Never put raw cursors, emails, user IDs, or PII query values into metric labels. For investigation, record correlation IDs/fingerprints under proper access control and retention.

### 21.1. Do Not Pin Connections Across HTTP Pages

Opaque keyset cursors allow **closing the `ResultSet` and JDBC connection after each page**. Users can browse pages for minutes without holding transactions open.

If choosing server-side SQL cursors instead, manage connection pinning, timeouts, cleanup, and MVCC/vacuum effects. That is a different architectural trade-off—never adopt it merely to implement a "Next" button.

## 22. When Does OFFSET Still Make Sense?

OFFSET can be appropriate when:

- The dataset is small with few pages.
- The UI needs to jump directly to page N.
- Data is relatively static or cross-page drift is acceptable.
- Query cost measured via EXPLAIN remains within SLOs.
- Exact total page counts are needed and budgeted for `COUNT`.

Keyset usually fits when:

- Datasets are huge, scrolling sequentially newest to oldest.
- You want to avoid deep-page row-skipping costs.
- Suitable sort keys and indexes exist.
- You want to minimize duplicates/omissions from top INSERTs/DELETEs.
- The API can use next/previous cursors rather than arbitrary jumps to page 100.

Never declare "OFFSET is always bad" or "keyset is always fast." Choose based on **UX, consistency contract, workload, and indexes**.

## 23. Common Mistakes

**"Just `ORDER BY created_at DESC` is enough."** Equal timestamps need a unique tie-breaker.

**"Cursors only need the timestamp."** Multiple rows sharing a second will be skipped or repeated.

**"Using keyset gives a fixed snapshot."** INSERT/DELETE/UPDATE still modify the result set.

**"Keyset never duplicates or skips."** Updating sort keys can move rows across boundaries.

**"`created_at` definitely matches commit order."** Creation timestamps do not necessarily equal commit order.

**"An anchor equals a PostgreSQL snapshot."** Anchors do not block backdated inserts or mutations.

**"Tuple `<` works for mixed ASC/DESC."** You must write explicit column-by-column predicates.

**"Having an index makes queries O(1)."** JOINs, filters, sorts, and heap fetches still have cost.

**"Returning N rows means there is a next page."** Fetch N+1 or use another verified check.

**"Build the cursor from the (N+1)th probe row."** Use the last row actually returned.

**"Base64 encrypts safely."** Base64 is plain encoding; contents are readable.

**"HMAC-signed tokens mean no authorization check needed."** HMAC does not guarantee the user still has tenant access.

**"A PAID cursor works for a NEW filter."** Changing filters breaks position semantics.

**"Holding one JDBC transaction across multiple scroll requests is always fine."** Risks pool pinning, MVCC bloat, and vacuum lag.

**"A replica always reads newly written orders."** Replication can lag.

**"`COUNT(*)` is always cheap."** Exact counts over large sets can be expensive.

## 24. Practice Exercises

**Exercise 1 — OFFSET shift.** With `[10,9,8,7,6,5]` and page size 3, illustrate inserting 11 before page 2 and deleting 10 in another test. Identify duplicated/skipped rows.

**Exercise 2 — Tied timestamps.** Create three rows sharing `created_at`, page size 2. Compare a timestamp-only cursor against a `(created_at,order_id)` tuple cursor.

**Exercise 3 — ASC/DESC.** Write next-page conditions for `ORDER BY created_at ASC, order_id ASC` and DESC; prove with sample data.

**Exercise 4 — Mixed sort.** For `priority DESC, created_at ASC, id ASC`, write the seek predicate and candidate index; construct test cases where priority and timestamp tie.

**Exercise 5 — limit+1.** With `pageSize` 3, DB returns 4 rows. Determine exact `items`, `hasNext`, and `nextCursor`.

**Exercise 6 — Java/JDBC.** Extend `OrdersKeysetRepository` for status PAID; test first/last page and timestamp precision.

**Exercise 7 — HMAC.** Create a tenant A cursor, flip one signature byte, change filter and tenant; explain why each check blocks it.

**Exercise 8 — Key rotation.** Cursor TTL is 30 minutes while HMAC keys rotate every 10 minutes. Design `keyId` and an old-key acceptance window.

**Exercise 9 — NULL.** With `score DESC NULLS LAST, order_id DESC`, write the two seek queries for non-NULL vs. NULL score boundaries.

**Exercise 10 — Previous.** DESC list `[12,11,10,9,8,7,6,5]`, current page `[9,8,7]`. Write the query to fetch the preceding three rows and reverse them.

**Exercise 11 — Concurrent updates.** Sort by `updated_at DESC`; construct two cases where rows jump before/after the cursor causing skips/duplicates.

**Exercise 12 — Snapshot export.** The ID set must remain fixed as of job start. Compare materialized IDs, snapshot transactions, and stateless cursors.

**Exercise 13 — Benchmark.** Over one million orders, compare deep OFFSET against equivalent keyset using `EXPLAIN (ANALYZE, BUFFERS)`; record actual rows, buffers, and time.

**Exercise 14 — Multi-tenant.** Tenant A's token is sent on a tenant B request. Identify the authorization step, token verification, and DB filter/RLS enforcement.

**Exercise 15 — Filter changes.** Client switches from PAID to NEW mid-pagination. Define the error response and restart flow.

**Exercise 16 — Runbook.** After a deployment, cursor expirations spike and deep-page p99 slows down. List token versions, schema/configs, query plans, key rotation, and metrics to inspect.

## 25. Acceptance Checklist

- [ ] Deterministic sort order with a unique tie-breaker.
- [ ] Cursor carries all sort keys.
- [ ] Seek predicate matches exact ASC/DESC directions.
- [ ] Candidate index fits tenant/filter/order and is measured with EXPLAIN.
- [ ] `limit + 1` is used properly; cursor comes from the last returned row.
- [ ] SQL appends only allowlisted structural clauses; values bind via `PreparedStatement`.
- [ ] Page size and token length are capped.
- [ ] Cursor version, tenant, filter, sort, and expiry are signed and verified.
- [ ] Authorization runs independently of cursor HMAC.
- [ ] Fixtures include tied timestamps and identical IDs across two tenants.
- [ ] Tests cover first/last/empty pages and backdated INSERTs.
- [ ] Semantics for UPDATE/DELETE between requests are defined.
- [ ] Clear rules exist for NULLs, collation, and timestamp precision.
- [ ] Previous page uses proper seek predicate and reversal if supported.
- [ ] No JDBC connections or transactions are held open across HTTP requests.
- [ ] If reading replicas, read-your-writes and failover behavior are defined.
- [ ] Telemetry excludes raw tokens and sensitive data from metric labels.
- [ ] Evaluated when OFFSET remains a better fit.

## Key Takeaways

**Keyset pagination** uses the boundary of **the last returned row** in a deterministic order to fetch subsequent rows. Compared to OFFSET, it typically excels on deep pages and avoids duplicates/omissions from offset shifts caused by leading INSERTs/DELETEs. Correctness demands **complete sort keys, a unique tie-breaker, direction-matched seek predicates, and suitable indexes**.

**Cursors** are how APIs package continuation state. With Java and PostgreSQL, use JDBC `PreparedStatement`, `limit+1`, versioned/expiring HMAC tokens bound to tenant/filter/sort, and **re-check authorization on every request**. Keyset does not automatically create fixed snapshots: sort-key updates, backdated inserts, replica lag, and failovers still demand clear consistency contracts. Good pagination **reads the right data, has measurable performance, and never crosses security boundaries**.
