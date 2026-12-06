# Keyset Pagination for Handling Large Datasets

When a table holds millions or hundreds of millions of records, traditional pagination using `OFFSET` and `LIMIT` often becomes expensive at deep pages. If a user requests page 50,000, the database may have to traverse huge numbers of matching rows before returning the final 20. Meanwhile, when records are continuously inserted, deleted, or modified, positional pagination can cause **duplicate or skipped** records between consecutive "Next Page" clicks.

**Keyset pagination** (also called *seek pagination*, or *cursor-based pagination* when the API exposes a cursor) solves most of these issues by:

1. Sorting in a **deterministic and stable order**.
2. Recording the sort-key values of the last returned record.
3. On the next page, using a `WHERE` condition to fetch records **after that key**.
4. Limiting only the number of records to fetch via `LIMIT` or `setMaxResults()`.

Instead of asking "skip 1,000,000 rows", we ask "fetch the next 20 rows after key `(createdAt, id)`". With an appropriate index, the database can seek directly to the key position and read an amount of data close to the page size.

In Hibernate/JPA, keyset pagination can be implemented using **HQL/JPQL**, the **Criteria API**, or **native SQL**. Certain Hibernate/Spring Data versions also provide dedicated scrolling/keyset APIs; this lesson focuses first on the algorithm and data contracts because they determine correctness regardless of which API is chosen.

## 1. Problem: Deep OFFSET Gets Increasingly Expensive

Suppose a sales system has a `purchase_orders` table:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    total_amount DECIMAL(19,2) NOT NULL
);
~~~

To view completed orders, newest first:

~~~sql
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND status = 'COMPLETED'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;
~~~

The first page uses `OFFSET 0`. Page 2 uses `OFFSET 20`. At size 20, an offset of 1,000,000 looks like:

~~~sql
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND status = 'COMPLETED'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 1000000;
~~~

Even with a helpful index, the database may still have to walk through a large number of matching rows to reach position 1,000,001. Exact work depends on the execution plan, yet **read/skip cost generally grows with the offset**.

### 1.1. OFFSET Represents Position, Not Record Identity

`OFFSET 20` means "skip the first 20 rows of the result **as of this query execution**". It says nothing about which rows appeared on the previous page.

If a new row is inserted at the top of the list between two requests, older rows shift downward. Consequently, the next page can include a row the user has already seen.

### 1.2. Example of Duplication from a New Insert

Suppose sorting descending by ID:

~~~text
Before insert:
Page 1 (limit 3) = [105, 104, 103]
Page 2 (offset 3) = [102, 101, 100]

After page 1 is read, record 106 is inserted:
Current list = [106, 105, 104, 103, 102, 101, 100]

Page 2 (offset 3) is now = [103, 102, 101]
~~~

Record **103 appears twice** across two pages. With deletions or sort-position mutations, records can also be skipped.

### 1.3. When Is OFFSET Still Appropriate?

`OFFSET` is not a flawed technique. It works well when:

- The dataset is small or maximum page depth is low.
- Users need to jump directly to page 7, 50, or 200.
- Numbered page UIs with total page counts are needed.
- Scan/skip costs have been measured and are acceptable.
- Queries serve relatively static snapshot reports.

Keyset is worth considering for **infinite scroll**, timelines, feeds, activity lists, "load more" APIs, or sequential batches scanning huge record counts.

## 2. The Keyset Pagination Idea

With order:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

place the cursor at the last row of the previous page:

~~~text
created_at = 2026-11-15T09:30:00Z
id         = 8901
~~~

The next page fetches rows **following the cursor** in descending order:

~~~sql
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND status = 'COMPLETED'
  AND (
       created_at < :cursorCreatedAt
       OR (
           created_at = :cursorCreatedAt
           AND id < :cursorId
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

With a suitable index, the database can use `created_at` and `id` values to seek directly to the next range rather than discarding a large offset.

### 2.1. Visualizing the Order

~~~text
Descending order by (createdAt, id)

(10:05, 205)   ┐
(10:04, 204)   │ Page 1 — 3 records
(10:04, 201)   ┘ ← cursor = (10:04, 201)
----------------
(10:03, 199)   ┐
(10:03, 198)   │ Page 2
(10:02, 197)   ┘
~~~

The page 2 query must fetch rows whose timestamp is earlier than 10:04, **or** whose timestamp equals 10:04 with an ID smaller than 201.

### 2.2. A Cursor Is a Boundary, Not a Page Number

A cursor typically holds the sort-key values of a specific row. It does not represent "page number 42" and cannot jump randomly to an arbitrary position without an anchor cursor.

Keyset's strength is **sequential progression**. Its weakness is lacking random access to page N without a prior anchor.

### 2.3. Keyset and Cursor Are Not Strictly Synonymous

- **Keyset pagination** is the algorithm of fetching rows after/before a tuple of sort keys.
- **Cursor** is how the page anchor is represented in an API, typically as an opaque token.
- A cursor-based API could use a different underlying execution strategy, though in relational applications keyset is the standard way to implement cursor pagination.

## 3. Mandatory Prerequisite: Total Order

For keyset to work properly, `ORDER BY` must establish a deterministic order. With only:

~~~sql
ORDER BY created_at DESC
~~~

orders sharing the same `created_at` have no stable relative order.

Example:

| id | created_at |
| ---: | --- |
| 205 | 10:04:00 |
| 204 | 10:04:00 |
| 203 | 10:04:00 |
| 202 | 10:04:00 |

If the first page stops at ID 204 while the cursor only stores timestamp 10:04:00, the condition:

~~~sql
WHERE created_at < :cursorCreatedAt
~~~

will **skip** records 203 and 202 even though they were never returned.

### 3.1. Adding a Unique Key as Tie-Breaker

Common pattern:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

`id` is unique, giving every row a deterministic position even when timestamps tie.

Given a record with key `(created_at, id)`, the condition for subsequent rows is:

~~~sql
created_at < :cursorCreatedAt
OR (
    created_at = :cursorCreatedAt
    AND id < :cursorId
)
~~~

**The `WHERE` predicate must match the entire `ORDER BY`**, including the ascending/descending direction of each component.

### 3.2. Must You Use the Primary Key?

No. You can use any combination of columns forming a **unique and stable sort key** over the target dataset. ID is usually the simplest choice because it is already unique and easy to reference.

If the system uses composite primary keys or IDs unique only per tenant, the cursor must carry enough fields to disambiguate rows within the corresponding scope.

### 3.3. Do Not Arbitrarily Use Nullable Keys

SQL `<` and `>` comparisons against `NULL` do not evaluate to `TRUE`. Moreover, different databases use different default `NULL` orderings.

For simplicity and reliability, keyset sort columns should be **`NOT NULL`**. If business rules require sorting on nullable fields, define `NULLS FIRST/LAST`, null-handling expressions, cursor encoding, and matching predicates explicitly; you cannot simply swap `<` for `>`.

## 4. Formulas for Ascending and Descending Orders

Given a two-field key `(a, b)`, where `b` is a unique tie-breaker:

### 4.1. Both Descending

~~~sql
ORDER BY a DESC, b DESC
~~~

Rows **after cursor**:

~~~sql
WHERE a < :a
   OR (a = :a AND b < :b)
~~~

### 4.2. Both Ascending

~~~sql
ORDER BY a ASC, b ASC
~~~

Rows **after cursor**:

~~~sql
WHERE a > :a
   OR (a = :a AND b > :b)
~~~

### 4.3. Mixed Directions

~~~sql
ORDER BY a DESC, b ASC
~~~

Rows **after cursor**:

~~~sql
WHERE a < :a
   OR (a = :a AND b > :b)
~~~

You cannot use the same comparison operator for all columns when sort directions differ.

### 4.4. Multiple Sort Keys

Example:

~~~sql
ORDER BY total_amount DESC,
         created_at ASC,
         id ASC
~~~

Condition for rows after the cursor:

~~~sql
WHERE total_amount < :amount
   OR (
       total_amount = :amount
       AND created_at > :createdAt
   )
   OR (
       total_amount = :amount
       AND created_at = :createdAt
       AND id > :id
   )
~~~

This is **left-to-right comparison**, also called lexicographic comparison. Later fields are compared only when all preceding fields are equal.

### 4.5. Row-Value Comparisons Can Be Shorter

On databases supporting tuple/row-value comparisons:

~~~sql
WHERE (created_at, id) < (:createdAt, :id)
ORDER BY created_at DESC, id DESC
~~~

expresses the comparison concisely for **two columns sorted in the same descending direction**, assuming compatible `NULL` semantics and types.

However, SQL tuple comparison support and how Hibernate/dialects translate it in HQL vary. Explicit `OR` chains are easier to understand and typically more portable. With mixed directions, you cannot mechanically apply a single `<` to the whole tuple.

## 5. OFFSET vs. Keyset by Rows Scanned

A comparison to clarify trade-offs:

| Scenario | OFFSET pagination | Keyset pagination |
| --- | --- | --- |
| First page of 20 rows | Reads a small limit | Reads a small limit |
| Continuing from row 1,000,000 | Must typically traverse many prior rows | Can seek by key and scan ahead with a suitable index |
| Insert ahead of read position | Shifts positions, causing duplicates | Cursor anchors to old key boundary |
| Delete ahead of read position | Shifts positions, causing skips | Cursor is less sensitive to prior mutations |
| Jump straight to page 500 | Natural | No direct random access without an anchor cursor |
| Total page count | Easy to pair with `COUNT` | Typically uses `hasNext`, no `COUNT` required |
| Non-unique sort | Also unstable | Especially dangerous—can drop rows |
| Frequently changing sort key | Can duplicate/skip | Can still duplicate/skip if sort key itself mutates |
| Appropriate index | Helpful, though offset still incurs cost | Critical requirement for efficient seeking |

Keyset **does not guarantee `O(page size)` time in every case**. Poorly selective filters, unsuitable indexes, complex sort expressions, `JOIN`s/aggregates, or poor execution plans can still cause the database to scan many rows.

## 6. Entity and Schema Used in Hibernate Examples

Suppose the entity:

~~~java
package com.example.orders;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 30)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Version
    private Long version;

    protected PurchaseOrder() {}

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public OrderStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public BigDecimal getTotalAmount() { return totalAmount; }
}
~~~

~~~java
public enum OrderStatus {
    DRAFT, PAID, COMPLETED, CANCELLED
}
~~~

Sample data:

| id | created_at (UTC) | status | total_amount |
| ---: | --- | --- | ---: |
| 105 | 2026-11-15 10:10 | COMPLETED | 120 |
| 104 | 2026-11-15 10:08 | COMPLETED | 200 |
| 103 | 2026-11-15 10:08 | COMPLETED | 50 |
| 102 | 2026-11-15 10:05 | COMPLETED | 95 |
| 101 | 2026-11-15 10:00 | COMPLETED | 75 |

The table omits the `tenant` column for brevity; in all real queries below, the `tenantId` filter remains mandatory.

### 6.1. Index for the Sample Query

PostgreSQL:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
~~~

This index is typically helpful for queries filtering by equality on `tenant_id` and `status` while scanning in `created_at DESC, id DESC` order.

If an API supports many different filters and sorts, one index cannot cover every combination. Measure against realistic data and inspect execution plans.

### 6.2. Why Should createdAt Typically Be Immutable?

If an order's creation timestamp is assigned once and never edited, records rarely cross cursor boundaries while users paginate. If users can edit `createdAt`, a record may jump from behind the cursor to ahead of it or vice versa.

Keyset using a **stable sort key** yields predictable browsing behavior. For "recently updated" feeds that must sort by a frequently changing `updatedAt`, accept near-real-time semantics or apply a snapshot/consistency strategy.

## 7. HQL: First Page

For completed orders:

~~~java
String hql = """
    select new com.example.orders.OrderRow(
        o.id,
        o.createdAt,
        o.totalAmount
    )
    from PurchaseOrder o
    where o.tenantId = :tenantId
      and o.status = :status
    order by o.createdAt desc, o.id desc
    """;

List<OrderRow> rows = em.createQuery(hql, OrderRow.class)
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.COMPLETED)
    .setMaxResults(pageSize + 1)
    .getResultList();
~~~

DTO:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderRow(
    Long id,
    Instant createdAt,
    BigDecimal totalAmount
) {}
~~~

Key points:

- No `OFFSET` needed for the first page.
- Entities are scoped to the right tenant.
- Sort includes tie-breaker `id`.
- Only displayed columns are selected.
- Fetch `pageSize + 1` instead of `pageSize` to detect whether another page follows.

### 7.1. Why Fetch One Extra Row?

If `pageSize = 3`, the query returns at most 4 rows. Receiving 4 rows proves at least one record exists after the current page's three rows.

Example:

~~~text
Query returns: [105, 104, 103, 102]
API displays: [105, 104, 103]
hasNext = true
nextCursor built from row 103
~~~

**The cursor must come from the last row returned to the client**, not from the fourth sentinel row. Using row 102 as the cursor would cause the client to never see row 102.

If the query returns at most 3 rows, `hasNext = false`. No `COUNT` query is needed just to know whether more data exists.

### 7.2. Validating pageSize

Never pass an unchecked `pageSize` into the query. For instance, allow 1–100:

~~~java
if (pageSize < 1 || pageSize > 100) {
    throw new IllegalArgumentException(
        "pageSize must be within [1,100]");
}
~~~

Use `Math.addExact(pageSize, 1)` to be explicit about overflow; with a cap of 100, adding 1 is safe.

## 8. HQL: Subsequent Pages with Seek Predicate

When the previous page returned cursor:

~~~text
createdAt = 2026-11-15T10:08:00Z
id        = 103
~~~

the next page:

~~~java
String hql = """
    select new com.example.orders.OrderRow(
        o.id,
        o.createdAt,
        o.totalAmount
    )
    from PurchaseOrder o
    where o.tenantId = :tenantId
      and o.status = :status
      and (
          o.createdAt < :afterCreatedAt
          or (
              o.createdAt = :afterCreatedAt
              and o.id < :afterId
          )
      )
    order by o.createdAt desc, o.id desc
    """;

List<OrderRow> rows = em.createQuery(hql, OrderRow.class)
    .setParameter("tenantId", tenantId)
    .setParameter("status", OrderStatus.COMPLETED)
    .setParameter("afterCreatedAt", cursorCreatedAt)
    .setParameter("afterId", cursorId)
    .setMaxResults(pageSize + 1)
    .getResultList();
~~~

This is standard JPQL/HQL—no `OFFSET` or proprietary extensions required to perform a seek.

### 8.1. Strict Predicates, Never `<=`

Do not write:

~~~sql
created_at <= :cursorCreatedAt
~~~

because it can re-fetch the boundary row or skip tied timestamps without comparing IDs. Always use strict comparisons across the **entire key tuple** as shown above.

### 8.2. Do Not Blindly Assume ID Increases Chronologically

If the primary sort is `createdAt DESC`, the cursor **must contain `createdAt`**. You cannot use just `id < :lastId` unless the business order itself is `ORDER BY id DESC`.

Auto-generated IDs do not guarantee chronological creation order under distributed writers, imports, sequence caching, or out-of-order transaction commits.

## 9. Complete Service: First Page and Next Page

Define an internal cursor key:

~~~java
package com.example.orders;

import java.time.Instant;

public record OrderCursorKey(
    Instant createdAt,
    Long id
) {}
~~~

Response:

~~~java
package com.example.orders;

import java.util.List;

public record KeysetPage<T>(
    List<T> items,
    String nextCursor,
    boolean hasNext
) {}
~~~

Cursor encode/decode interface:

~~~java
package com.example.orders;

public interface OrderCursorCodec {

    String encode(
        long tenantId,
        OrderStatus status,
        OrderCursorKey key
    );

    OrderCursorKey decodeAndValidate(
        String token,
        long tenantId,
        OrderStatus status
    );
}
~~~

Illustrative service:

~~~java
package com.example.orders;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.TypedQuery;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class OrderFeedService {

    @PersistenceContext
    private EntityManager em;

    private final OrderCursorCodec codec;

    public OrderFeedService(OrderCursorCodec codec) {
        this.codec = codec;
    }

    @Transactional(readOnly = true)
    public KeysetPage<OrderRow> list(
            long tenantId,
            OrderStatus status,
            int pageSize,
            String cursorToken) {

        if (tenantId <= 0 || status == null) {
            throw new IllegalArgumentException("Missing valid scope");
        }
        if (pageSize < 1 || pageSize > 100) {
            throw new IllegalArgumentException("Invalid pageSize");
        }

        boolean firstPage =
            cursorToken == null || cursorToken.isBlank();

        OrderCursorKey after = firstPage
            ? null
            : codec.decodeAndValidate(cursorToken, tenantId, status);

        String hql = """
            select new com.example.orders.OrderRow(
                o.id, o.createdAt, o.totalAmount
            )
            from PurchaseOrder o
            where o.tenantId = :tenantId
              and o.status = :status
            """
            + (firstPage ? "" : """
                and (
                    o.createdAt < :afterCreatedAt
                    or (
                        o.createdAt = :afterCreatedAt
                        and o.id < :afterId
                    )
                )
                """)
            + """
                order by o.createdAt desc, o.id desc
                """;

        TypedQuery<OrderRow> query =
            em.createQuery(hql, OrderRow.class)
              .setParameter("tenantId", tenantId)
              .setParameter("status", status)
              .setMaxResults(pageSize + 1);

        if (after != null) {
            query.setParameter("afterCreatedAt", after.createdAt());
            query.setParameter("afterId", after.id());
        }

        List<OrderRow> fetched = query.getResultList();
        boolean hasNext = fetched.size() > pageSize;

        List<OrderRow> visible = hasNext
            ? List.copyOf(fetched.subList(0, pageSize))
            : List.copyOf(fetched);

        String nextCursor = null;

        if (hasNext && !visible.isEmpty()) {
            OrderRow last = visible.get(visible.size() - 1);
            nextCursor = codec.encode(
                tenantId,
                status,
                new OrderCursorKey(last.createdAt(), last.id())
            );
        }

        return new KeysetPage<>(visible, nextCursor, hasNext);
    }
}
~~~

This is a Spring + Jakarta Persistence example; if not using Spring, replace `@Transactional` with appropriate transaction management.

### 9.1. Walkthrough of the Code

1. Validate tenant, status, and `pageSize`.
2. If a cursor is present, decode and verify it belongs to the exact scope.
3. Build the fixed query with or without the seek predicate.
4. Always bind values via `setParameter()`.
5. Fetch at most `pageSize + 1` rows.
6. Return only `pageSize` rows to the client.
7. Build `nextCursor` from the **last returned row**.
8. When no more rows remain, return `nextCursor = null` and `hasNext = false`.

### 9.2. Never Trust tenantId from the Request

Exposing `tenantId` as a method parameter makes the SQL scope explicit. In real applications, the tenant must come from **server-side authentication/authorization context** rather than trusting client-supplied parameters directly.

Even a cursor carrying a tenant ID does not replace authorization checks. A user must never be able to access another tenant by tampering with a token.

### 9.3. Why Isolate the Codec Behind an Interface?

Cursors cross HTTP boundaries and require security signing, versioning, expiration, and validation. Separating the codec from query execution lets you test seek logic and token security independently without mixing HMAC/JSON with persistence.

## 10. Designing Cursor Tokens for APIs

An API might accept:

~~~http
GET /orders?status=COMPLETED&pageSize=3
~~~

Sample response:

~~~json
{
  "items": [
    { "id": 105, "createdAt": "2026-11-15T10:10:00Z", "totalAmount": 120 },
    { "id": 104, "createdAt": "2026-11-15T10:08:00Z", "totalAmount": 200 },
    { "id": 103, "createdAt": "2026-11-15T10:08:00Z", "totalAmount": 50 }
  ],
  "hasNext": true,
  "nextCursor": "<opaque-signed-token>"
}
~~~

Client continues:

~~~http
GET /orders?status=COMPLETED&pageSize=3&after=<opaque-signed-token>
~~~

`nextCursor` should be treated by clients as an opaque string, never manually edited for timestamps or IDs.

### 10.1. What Information Should a Cursor Carry?

An internal payload might look like:

~~~json
{
  "v": 1,
  "sort": "createdAt:desc,id:desc",
  "tenantId": 42,
  "status": "COMPLETED",
  "createdAt": "2026-11-15T10:08:00Z",
  "id": 103,
  "expiresAt": "2026-11-15T11:08:00Z"
}
~~~

`v` is the cursor schema version. Fields like `sort`, `tenantId`, and `status` let the server detect tokens mismatched with the current query. For endpoints with many optional filters, include or sign a **canonicalized filter fingerprint** (covering sort and scope).

### 10.2. Base64 Is Not Security Encryption

Base64URL encoding only turns bytes into URL-safe text; it **does not keep contents secret**. Anyone can decode and read timestamps or IDs from a Base64 JSON token.

If the payload carries sensitive fields, use authenticated encryption or design tokens without sensitive data. Even when contents are non-secret, protect cursor integrity to prevent tampering with scope or sort fields.

### 10.3. HMAC Signing to Prevent Token Tampering

A practical design:

~~~text
JSON payload
   ↓ UTF-8
Base64URL(payload) = body
   ↓
HMAC-SHA256(secret, body)
   ↓ Base64URL
token = body + "." + signature
~~~

When decoding:

1. Enforce a maximum token length.
2. Split `body` and `signature`.
3. Verify the HMAC signature using constant-time comparison.
4. Parse JSON with bounded limits.
5. Verify `v` is supported.
6. Check `expiresAt` expiration.
7. Verify tenant/filter/sort match the current request and principal.
8. Validate ID/timestamp ranges.
9. Only then pass the key to the query.

Never hardcode secrets in source repositories; fetch from managed secrets configuration and support key rotation when needed.

### 10.4. Example HMAC Signing Implementation

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

public final class CursorSigner {

    private final SecretKeySpec key;

    public CursorSigner(byte[] secret) {
        if (secret == null || secret.length < 32) {
            throw new IllegalArgumentException("Secret is too short");
        }
        this.key = new SecretKeySpec(secret.clone(), "HmacSHA256");
    }

    private byte[] sign(String body) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(key);
            return mac.doFinal(
                body.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (java.security.GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot sign cursor", ex);
        }
    }

    public String encodeSignedJson(byte[] jsonUtf8) {
        String body = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(jsonUtf8);

        String signature = Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(sign(body));

        return body + "." + signature;
    }

    public byte[] verifyAndDecode(String token) {
        if (token == null || token.length() > 4096) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        String[] parts = token.split("\\.", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Invalid cursor");
        }

        try {
            byte[] actual = Base64.getUrlDecoder()
                .decode(parts[1]);
            byte[] expected = sign(parts[0]);

            if (!MessageDigest.isEqual(actual, expected)) {
                throw new IllegalArgumentException(
                    "Invalid cursor signature");
            }

            return Base64.getUrlDecoder().decode(parts[0]);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                "Invalid cursor", ex);
        }
    }
}
~~~

This snippet covers **integrity/signing** only, not the full `OrderCursorCodec`: the application must still serialize/deserialize JSON under strict schemas and validate expiration, version, scope, filter fingerprint, and type constraints. `SecretKeySpec` receives a secret loaded from secure config or a secret manager.

### 10.5. Should the Token Contain pageSize?

Depends on the API contract. If clients may vary `pageSize` across requests while resuming from the same key, omit `pageSize` from the token. If UX/semantics demand consistency, bind `pageSize` and reject changes.

**What must never change silently are the sort logic and filter set** when reusing a cursor. If a client switches `status` while sending a cursor from an earlier status, the results no longer represent a continuation of the same query.

## 11. Criteria API: Building Keyset Predicates

Criteria makes it clean to add a seek condition to a query builder with many dynamic filters.

Suppose you have:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderRow> cq =
    cb.createQuery(OrderRow.class);
Root<PurchaseOrder> root =
    cq.from(PurchaseOrder.class);
~~~

Build predicates:

~~~java
List<Predicate> conditions = new ArrayList<>();

conditions.add(
    cb.equal(root.get("tenantId"), tenantId)
);
conditions.add(
    cb.equal(root.get("status"), OrderStatus.COMPLETED)
);

if (after != null) {
    Path<Instant> createdAt = root.get("createdAt");
    Path<Long> id = root.get("id");

    Predicate olderTime =
        cb.lessThan(createdAt, after.createdAt());

    Predicate sameTimeAndLowerId =
        cb.and(
            cb.equal(createdAt, after.createdAt()),
            cb.lessThan(id, after.id())
        );

    conditions.add(
        cb.or(olderTime, sameTimeAndLowerId)
    );
}
~~~

Complete the query:

~~~java
cq.select(cb.construct(
    OrderRow.class,
    root.get("id"),
    root.get("createdAt"),
    root.get("totalAmount")
));

cq.where(conditions.toArray(new Predicate[0]));

cq.orderBy(
    cb.desc(root.get("createdAt")),
    cb.desc(root.get("id"))
);

List<OrderRow> fetched = em.createQuery(cq)
    .setMaxResults(pageSize + 1)
    .getResultList();
~~~

This assumes `after` is a validated `OrderCursorKey` with two `NOT NULL` fields. `Root`, `Path`, and `Predicate` belong to the **same `CriteriaQuery`**. Never reuse a `Predicate` tied to a different query's `Root`.

### 11.1. When Criteria Helps More Than HQL

When a search screen has many optional filters:

- Mandatory tenant/security scope.
- Status.
- Customer.
- Date range.
- Amount range.
- Category.
- Multiple `OR` groups.
- "Only view authorized orders" policies.

Criteria/Specification composes domain predicates cleanly and appends the seek predicate structurally, avoiding copy-pasting HQL string variants.

### 11.2. Criteria Does Not Fix Wrong Keyset Logic

You still have to match comparison signs to `ORDER BY` directions, handle ties, `NULL`s, backward navigation, and filter fingerprints. If the predicate logic is wrong, Criteria will faithfully generate wrong SQL.

### 11.3. Static Metamodel

Using the JPA static metamodel:

~~~java
Path<Instant> createdAt =
    root.get(PurchaseOrder_.createdAt);
Path<Long> id =
    root.get(PurchaseOrder_.id);
~~~

lets the compiler catch property/type refactoring errors better than `root.get("createdAt")`, provided the annotation processor generates the metamodel cleanly.

## 12. Native SQL: Keyset with Tuple Comparison

A native PostgreSQL query can be written as:

~~~sql
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (created_at, id) < (:createdAt, :id)
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

This is a tuple/row-value comparison for columns both sorted descending. It is shorter than the `OR` formula, though you should verify support and execution plans on your target database.

### 12.1. LIMIT Syntax Is Not Portable Across Every Database

`LIMIT` is standard in PostgreSQL/MySQL, while SQL Server and Oracle use different pagination syntax. When using Hibernate `setMaxResults()` on HQL/Criteria or native queries, the provider/dialect handles pagination per its capabilities; inspect the generated SQL.

### 12.2. Bind Sort Keys with Exact Types

- Timestamps must match column semantics, timezone, and precision.
- IDs must have compatible types.
- Enum statuses must bind matching the column's storage format.
- Never interpolate cursor values directly into SQL strings.

Bad example:

~~~java
sql += " AND id < " + cursorFromClient;
~~~

Always use bound parameters and validated cursors.

## 13. Backward Pagination: The "Previous" Button

Moving forward is straightforward; moving backward requires flipping both the predicate **and** the query sort order.

Suppose the standard display order is:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

To fetch records **preceding** the current first row (`before` cursor), the condition is:

~~~sql
WHERE created_at > :beforeCreatedAt
   OR (
       created_at = :beforeCreatedAt
       AND id > :beforeId
   )
~~~

Yet if you keep `ORDER BY ... DESC` with a small `LIMIT`, the database will return **rows farthest from the cursor** rather than those immediately preceding it.

The right approach is:

1. Find rows preceding the cursor.
2. Query them in **reverse order** to pick those closest to the cursor.
3. Apply `LIMIT pageSize + 1`.
4. Reverse the visible rows in memory to return them in standard `DESC` display order.

~~~sql
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (
       created_at > :beforeCreatedAt
       OR (
           created_at = :beforeCreatedAt
           AND id > :beforeId
       )
  )
ORDER BY created_at ASC, id ASC
LIMIT :pageSizePlusOne;
~~~

Fetching the rows closest to the cursor in `ASC` order and reversing the visible list restores the normal `DESC` display order.

### 13.1. Where Do Previous and Next Cursors Come From?

- **`nextCursor`:** key of the **last** row on the visible page, paired with the "after" predicate.
- **`previousCursor`:** key of the **first** row on the visible page, paired with the "before" predicate.

Tokens should encode direction explicitly, or the API should separate `after` and `before` parameters to prevent mixing them up.

### 13.2. Should You Emit Both nextCursor and previousCursor?

Yes, if UX requires Back/Forward buttons. Define `hasPrevious` semantics carefully and extract sentinel checks in the matching direction.

Simpler APIs may support only "Load more", since clients can retain prior cursors locally for returning to previously viewed pages without backward queries.

### 13.3. Previous Cannot Be Derived by Blindly Flipping Operators

Besides flipping comparison signs, you must invert the SQL `ORDER BY` and reverse the resulting list before returning it. With multiple sort fields, all directions—including `NULL` ordering—must be inverted properly.

## 14. Data Mutations Between Requests

Keyset pagination **shifts far less than `OFFSET`**, yet it still does not provide a frozen snapshot across requests.

### 14.1. New Inserts Ahead of the Cursor

A new order is created with `createdAt` greater than the current page's cursor. An `after` query will not pull that new order into later pages.

This matches what infinite scroll normally wants: new items appear at the top of the feed, and the user can refresh the top to see them.

### 14.2. New Inserts Behind the Cursor

A record backfilled with an older `createdAt` behind the cursor can appear on a subsequent page even though it did not exist when page 1 was read.

Keyset does not promise "all rows belonging to the snapshot at the first GET". It only promises scanning per the predicate from the current key.

### 14.3. Updates to Sort Keys

If `createdAt` or another sort field is mutable, a row already seen may move behind the cursor and **reappear**, while an unseen row may move ahead of it and **be skipped**.

This is not an SQL bug; it is a natural consequence of the dataset and sort positions changing between requests.

### 14.4. Deletes

If an already-read row is deleted, the cursor still holds its saved key values. Keyset does not need the anchor row to remain in the DB to continue comparisons. This is an advantage over cursor schemes that store only an ID and must re-read the anchor row.

If an API stores only an ID and must query `createdAt` from that row, deleting the anchor causes continuation to fail. Therefore tokens should carry **all required sort keys**.

### 14.5. What If an Exact Snapshot Is Required?

Several options exist depending on the system:

- Cap data by a fixed boundary, e.g., `createdAt <= :capturedAt`, stored inside the cursor.
- Use a read model or materialized snapshot with fixed IDs.
- Use a database snapshot/transaction during a continuous session if infrastructure allows and cost is acceptable.
- For export/batch jobs, capture an ID list or staging snapshot table and iterate over it.

**A timestamp cutoff is not a full snapshot**: if older records are updated, deleted, or backfilled prior to the cutoff, the result set can still shift. Truly guaranteeing "the exact rows as of time T" requires an explicitly designed snapshot or versioned data mechanism.

### 14.6. Does @Version Stabilize Pagination?

`@Version` protects optimistic concurrency when updating a single entity. It does not freeze the entire result set across a series of `SELECT` queries over multiple HTTP requests. Do not treat a version field as a substitute for snapshot pagination.

## 15. Filters Changing Between Pages

Suppose page 1 filters by:

~~~text
status=COMPLETED
createdAt DESC, id DESC
tenant=42
~~~

The client then switches `status` to `PAID` while still sending the `COMPLETED` cursor. If the server applies the old timestamp/ID, it enforces that boundary against a completely different set of rows. The SQL succeeds, yet logically it breaks "continuation of the previous page".

Hence cursors should be bound to:

- Tenant or authorization scope.
- Canonicalized filter set.
- Sort order and directions.
- Optional snapshot/high-water mark.
- Cursor format version.

### 15.1. Filter Fingerprint

One design:

~~~text
normalizedFilter =
    tenantId=42;status=COMPLETED;from=...;to=...;sort=createdAt:desc,id:desc

fingerprint = SHA-256(UTF-8(normalizedFilter))
~~~

The HMAC-signed token embeds this fingerprint. On the next request, the server recomputes the fingerprint from the validated filters and rejects mismatches.

**Canonicalization must be consistent**: field ordering, ISO instants, timezones, string normalization, default values, and sort format must align. Representing the same absent filter as `null` in one place and `""` in another causes unexpected rejections.

### 15.2. Authorization Scope Can Change Independently

Even with a valid signed cursor, a user's permissions may be revoked after the previous page load. Every new query must still verify current permissions. Never treat a cursor as a "permission bypass ticket" based on an earlier check.

## 16. Indexes: Prerequisite for Keyset Performance Gains

For the query:

~~~sql
WHERE tenant_id = ?
  AND status = ?
  AND (
       created_at < ?
       OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
LIMIT 21;
~~~

an initial index:

~~~sql
CREATE INDEX idx_orders_feed
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
);
~~~

is a strong candidate because:

- `tenant_id` and `status` are equality predicates.
- `created_at` and `id` are the sort/seek keys.
- Index column ordering matches the common query pattern.

### 16.1. Equality First, Sort/Range After

A common indexing guideline is placing selective equality columns first followed by sort keys. Do not treat it as an absolute rule: cardinality, data skew, query planners, and multiple sort/filter combinations can favor different layouts.

If `status` is an optional filter, an index on `(tenant_id, status, created_at, id)` may not serve queries filtering only by `tenant_id` sorted by `createdAt`. Additional indexes or query adjustments may be needed.

### 16.2. Covering Indexes and INCLUDE Columns

On databases supporting `INCLUDE` such as PostgreSQL, you can sometimes include projection columns to enable index-only scans:

~~~sql
CREATE INDEX idx_orders_feed_cover
ON purchase_orders (
    tenant_id,
    status,
    created_at DESC,
    id DESC
)
INCLUDE (total_amount);
~~~

Never assume an index-only scan always occurs; on PostgreSQL it also depends on the visibility map and query predicates. Larger indexes increase write overhead and storage. Add them only when benchmarks confirm a benefit.

### 16.3. One Index Cannot Support Every ORDER BY

If an API allows sorting by `totalAmount DESC`, evaluate an index for that pattern. An index on `(createdAt DESC, id DESC)` cannot give efficient keyset seeks when sorting by amount.

In practice, restrict supported sort modes and design indexes for major workloads rather than letting clients sort by any entity property.

### 16.4. Verifying with EXPLAIN

PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM purchase_orders
WHERE tenant_id = 42
  AND status = 'COMPLETED'
  AND (
       created_at < TIMESTAMPTZ '2026-11-15 10:08:00+00'
       OR (
           created_at = TIMESTAMPTZ '2026-11-15 10:08:00+00'
           AND id < 103
       )
  )
ORDER BY created_at DESC, id DESC
LIMIT 21;
~~~

Inspect actual rows, index scans, rows removed by filter, buffers, sorts, and execution time. `EXPLAIN ANALYZE` executes the `SELECT`, so run safely; with DML, it has side effects.

### 16.5. OR Predicates Can Affect the Optimizer

`created_at < x OR (created_at = x AND id < y)` is semantically exact, yet SQL engines can optimize it differently from tuple comparisons. On DBs supporting tuple comparisons and matching indexes, benchmark both forms.

**Syntax optimizations must never change comparison order**, especially with mixed directions or `NULL` semantics.

## 17. Paginating Across JOINs: Avoid Losing Root Uniqueness

Suppose `Order` has many `OrderLine` items:

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;
~~~

If the query is:

~~~hql
select o
from PurchaseOrder o
join o.lines l
where l.quantity >= :minQuantity
order by o.createdAt desc, o.id desc
~~~

an `Order` with multiple matching lines can appear multiple times in the SQL result set. Applying `setMaxResults(pageSize + 1)` before deduplicating roots can leave fewer distinct orders than intended or break pagination.

### 17.1. Use EXISTS for "Has at Least One Child" Filters

~~~hql
select new com.example.orders.OrderRow(
    o.id, o.createdAt, o.totalAmount
)
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.status = :status
  and exists (
      select 1
      from OrderLine l
      where l.order = o
        and l.quantity >= :minQuantity
  )
  and (
      o.createdAt < :cursorCreatedAt
      or (
          o.createdAt = :cursorCreatedAt
          and o.id < :cursorId
      )
  )
order by o.createdAt desc, o.id desc
~~~

`EXISTS` expresses child-existence filters without multiplying root rows by child count. Still inspect execution plans on real data.

### 17.2. Never Mix Collection Fetch Joins Directly with Keyset Limits

A `join fetch o.lines` query with pagination may force Hibernate to apply limits in memory to avoid truncating collections. This is the exact same problem as offset pagination with collection fetch joins; keyset predicates do not solve it on their own.

Usually you should:

1. Run a keyset query returning **root IDs** for the page.
2. Run a second query fetching roots and one needed collection using `WHERE id IN :ids`.
3. Reorder final results to match the selected IDs.
4. If multiple to-many collections are needed, split fetch queries or use batch/subselect fetching to avoid Cartesian products.

### 17.3. Two-Phase Fetching Can Observe Data Mutations Between Steps

Using multiple queries in one transaction still allows records to change between the ID query and the detail-fetch query depending on isolation. When strong consistency is required, pick an appropriate transaction/snapshot strategy. This is a general read-model consistency issue, not unique to keyset.

## 18. Two-Phase Example: Page IDs Then Fetch Entities

Phase 1 — keyset query for IDs:

~~~java
List<Long> ids = em.createQuery("""
    select o.id
    from PurchaseOrder o
    where o.tenantId = :tenantId
      and o.status = :status
      and (
          o.createdAt < :afterCreatedAt
          or (
              o.createdAt = :afterCreatedAt
              and o.id < :afterId
          )
      )
    order by o.createdAt desc, o.id desc
    """, Long.class)
    .setParameter("tenantId", tenantId)
    .setParameter("status", status)
    .setParameter("afterCreatedAt", after.createdAt())
    .setParameter("afterId", after.id())
    .setMaxResults(pageSize + 1)
    .getResultList();
~~~

This assumes `after != null` (past page 1). Omit the seek predicate on page 1.

Phase 2 — fetch only for `visibleIds`:

~~~java
List<Long> visibleIds = ids.size() > pageSize
    ? ids.subList(0, pageSize)
    : ids;

if (visibleIds.isEmpty()) {
    return List.of();
}

List<PurchaseOrder> orders = em.createQuery("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.tenantId = :tenantId
      and o.id in :ids
    """, PurchaseOrder.class)
    .setParameter("tenantId", tenantId)
    .setParameter("ids", visibleIds)
    .getResultList();
~~~

`WHERE id IN :ids` does not guarantee SQL returns rows in the order of `visibleIds`. The service must restore page order, e.g., using an `id → position` map.

### 18.1. Cursors Must Be Derived from Phase 1 Data

If the second entity fetch returns rows in a different order, never extract the cursor from the last element of the unsorted list. Keyset cursors always correspond to the **ordering of the root page query**.

Phase 1 above selects only IDs; to build a `(createdAt, id)` cursor cleanly, select `createdAt` in Phase 1 as well or derive all sort keys from one consistent source.

A small DTO holding ID and sort key is usually cleaner:

~~~java
public record OrderKey(Long id, Instant createdAt) {}
~~~

### 18.2. Why Not Fetch Every Collection at Once?

If an `Order` has 30 lines and 10 tags, join-fetching both in one query generates around 300 SQL row combinations per order. Hibernate may also throw `MultipleBagFetchException` if both collections have bag semantics.

Loading roots via keyset and fetching needed associations separately keeps result sizes bounded and preserves the benefits of pagination.

## 19. Count, totalPages, and "Load More" UIs

Keyset does not require a total record count to fetch the next page.

Responses can simply be:

~~~json
{
  "items": [],
  "hasNext": false,
  "nextCursor": null
}
~~~

For infinite scroll, that contract is usually sufficient.

### 19.1. What If the UI Needs a Total Count?

You can execute a separate `COUNT` query:

~~~hql
select count(o)
from PurchaseOrder o
where o.tenantId = :tenantId
  and o.status = :status
~~~

However, `COUNT` on large datasets or complex filters can be costly. It also reflects data as of the count query's execution, not necessarily every subsequent page fetch.

### 19.2. totalPages Does Not Naturally Fit Cursor Pagination

Even if `totalCount` is known, cursor pagination still cannot jump directly to page 500 by number alone. Do not expose `totalPages` implying random page navigation if the API does not support it.

### 19.3. What If "Page 1, 2, 3 ..." Is Mandatory?

Options:

- Use `OFFSET` for shallow pages or small datasets.
- Use keyset for deep "Load more" traversal.
- Cache checkpoint cursors to jump to known landmarks.
- Design domain-based partitioning such as browsing by month or date.

Each choice trades off consistency, storage, complexity, and UX.

## 20. Batch Processing: Keyset for Scanning Large Datasets

Keyset is not only for APIs; it excels in batch jobs:

~~~text
cursor = null

loop:
    rows = fetch 1000 rows after cursor ordered by ID ASC
    if rows empty: stop

    process rows per business rules
    cursor = ID of last row
    save checkpoint safely
~~~

For a table with `id BIGINT` scanned in ascending order:

~~~sql
SELECT id
FROM purchase_orders
WHERE tenant_id = :tenantId
  AND id > :lastId
ORDER BY id ASC
LIMIT 1000;
~~~

Here a **single ID key** suffices because `ORDER BY` uses only `id` and `id` is unique within scope.

### 20.1. Do Not Equate Cursor with Successfully Committed Checkpoint

For batch jobs with side effects, save the checkpoint only after the batch's records have been durably processed per contract. Saving the cursor beforehand risks dropping remaining rows if the job crashes mid-batch.

Pair with idempotency, transaction/outbox patterns, or business-level retry mechanisms.

### 20.2. "Exactly Once" Does Not Come Automatically from Keyset

Keyset iterates over a dataset; it does not guarantee exactly-once processing. A batch can retry, a consumer can see duplicate messages, or a crash can strike between DB commit and an external side effect.

Design idempotent operations and safe checkpoint/commit ordering.

### 20.3. Rows Mutating Out of the Filter Condition

If a batch filters `status = PENDING` and updates processed rows to `PROCESSED`, the matching set mutates during the scan. Scanning in stable `id ASC` order is usually easier to reason about than `OFFSET`. Still, if other workers flip statuses or insert IDs below the checkpoint, rows can be missed; define sweep semantics and re-scan policies clearly.

### 20.4. Parallel Workers

Multiple workers running the same keyset predicate without partitioning or claiming rows will process duplicates. Partition by ID ranges, tenant, queue semantics, or use explicit locking/claiming mechanisms. `SKIP LOCKED` is a separate work-claiming strategy, not a built-in feature of keyset pagination.

## 21. HQL, Criteria, Native, and Framework Scrolling APIs

Comparison of implementation options:

| Approach | When appropriate | Notes |
|---|---|---|
| JPQL/HQL seek predicate | Fixed sort, clear queries | Easy to inspect; no extra extensions |
| JPA Criteria | Many dynamic whitelisted filters/sorts | Reuses predicate builders; still requires explicit keyset logic |
| Native SQL | Tuple comparisons, DB-specific indexes/functions | Schema and dialect dependent; test on real DB |
| Hibernate-specific keyset/scroll API | Leveraging provider utilities in your version | APIs, limits, and semantics depend on version |
| Spring Data scrolling/`Window` | Spring Data versions supporting keyset scrolling | Requires stable sort and returning/mapping all keyset properties |

### 21.1. Hibernate and Spring Data Offer Helper APIs in Some Versions

Modern Hibernate and Spring Data versions include APIs for keyed results or scrolling. However, **never copy method names from a different version** into your codebase without checking actual dependencies and matching documentation.

Even when a framework generates the predicate, you must still specify:

- Unique sort keys.
- Nullable key handling.
- Filters and authorization scope.
- Token/cursor semantics.
- Backward navigation behavior.
- Fetch plans and collection pagination.
- Policy under mutating data.

Helper APIs cut boilerplate; they do not replace data design.

### 21.2. When to Choose Manual Implementation?

If the system has one or a few fixed sort modes, manual HQL/Criteria is transparent and easy to test. When many repositories need cursor pagination, framework scrolling reduces repetition and predicate bugs, provided you understand version constraints and query restrictions.

## 22. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `ORDER BY createdAt` without tie-breaker | Tied timestamps are skipped or duplicated | Append unique ID |
| Cursor holds only ID while sorting by `createdAt` | Boundary does not match sort order | Include all sort keys |
| Using `<=` instead of strict comparison | Repeats last row of previous page | Use strict lexicographic comparisons |
| Both columns `DESC` yet using `>` for next page | Moves in the wrong direction | Use `<` for `DESC` |
| Mixed `ASC`/`DESC` using tuple `<` mechanically | Wrong pages | Write per-column `OR` chain matching directions |
| Extracting cursor from sentinel row `pageSize + 1` | Drops the sentinel row | Extract from last visible row |
| Accepting old cursor after filters change | Continues against wrong dataset | Bind filter/sort/scope fingerprint |
| Unsigned Base64 token | Client tampers with sort keys or scope | Sign with HMAC or use server-side opaque tokens |
| Trusting `tenantId` inside cursor instead of auth | Cross-tenant data leak | Enforce scope from server auth |
| Nullable sort field without `NULL` handling | Skipped rows or wrong order | Use `NOT NULL` sort keys or explicit `NULL` semantics |
| Mutating sort key during traversal | Rows shift, causing duplicates/skips | Use immutable sort keys or snapshots |
| Missing index for `WHERE`/`ORDER BY` | Keyset still scans heavily | Design indexes and check plans |
| Joining to-many before `LIMIT` on roots | Duplicates/partial pages | Use `EXISTS` or paginate root IDs first |
| Collection fetch join with pagination | In-memory pagination | Separate root pagination from fetch |
| Running mandatory `COUNT` on every request | Extra cost on huge sets | Use `pageSize + 1` when only `hasNext` is needed |
| Expecting jump-to-page-N with cursors alone | No random access | Pick matching UI, offset, or checkpoint strategy |
| Saving batch checkpoint before durable processing | Lost work on crash | Persist checkpoint after durable processing |
| Skipping concurrency tests | Bugs appear only in production | Test inserts/deletes/updates between requests |

## 23. Keyset Pagination Design Checklist

### Data Correctness

- [ ] Business-meaningful sort order chosen.
- [ ] Tie-breaker added for total order.
- [ ] Sort keys are `NOT NULL` or `NULL` semantics are completely handled.
- [ ] Cursor carries every sort key needed for the predicate.
- [ ] Comparison operators match `ASC`/`DESC` directions.
- [ ] Predicate is strict so anchor rows do not repeat.
- [ ] Cursor comes from the last visible row, not the sentinel.
- [ ] Changing sort/filters resets pagination or rejects old cursors.

### Security and API

- [ ] Tenant/authorization scope enforced on every query.
- [ ] Cursor tokens are integrity-checked or stored server-side.
- [ ] Versioning and expiration policies exist.
- [ ] Cursor length and `pageSize` are bounded.
- [ ] Client input is never interpolated into SQL/HQL.
- [ ] Clear error responses for invalid/expired cursors.
- [ ] If previous-page navigation is supported, direction semantics are explicit.

### Performance

- [ ] Indexes cover equality filters + sort keys where appropriate.
- [ ] Hibernate-generated SQL inspected.
- [ ] `EXPLAIN` verified on the target DB.
- [ ] No unintended row-multiplying `JOIN`s before `LIMIT`.
- [ ] No uncontrolled collection fetch joins with pagination.
- [ ] DTO projections select only displayed columns.
- [ ] Latency, rows, and statements measured on representative data.

### Operations

- [ ] Contract defined for inserts/updates/deletes between pages.
- [ ] If snapshots are required, a true snapshot mechanism is designed.
- [ ] Batch jobs implement proper checkpointing and idempotency.
- [ ] Tested first, middle, last, and empty pages.
- [ ] Tested tied timestamps, filter mismatches, and tenant mismatches.
- [ ] Tested min/max `pageSize` and invalid cursors.

## 24. Practice Exercises

### Exercise 1 — Why Is OFFSET Slow?

A table has 50 million `Orders`. Page size is 25; the UI requests `OFFSET 5_000_000`. Explain why the database may have to process huge row counts before returning 25 rows, and why keyset with a suitable index helps.

### Exercise 2 — Tied Timestamps

Three orders share a timestamp, with IDs 105, 104, and 103. Page 1 returns 105 and 104. If the cursor stores only the timestamp and the next query uses `createdAt < :cursorTime`, which row is lost? Write the right cursor and predicate.

### Exercise 3 — Ascending Order

Query sorts:

~~~sql
ORDER BY created_at ASC, id ASC
~~~

Cursor is at `(10:08, 104)`. Write the `WHERE` predicate for rows after the cursor.

### Exercise 4 — Mixed Directions

Query:

~~~sql
ORDER BY total_amount DESC, created_at ASC, id ASC
~~~

Write the lexicographic predicate for rows after the cursor. Why can't `(total_amount, created_at, id) < (...)` be used blindly?

### Exercise 5 — pageSize + 1

Page size is 3, and SQL returns `[105, 104, 103, 102]`. How many items should the client receive? Which ID goes into `nextCursor`? What goes wrong if 102 is used?

### Exercise 6 — HQL and Criteria

Write both an HQL and a Criteria query to fetch orders after cursor `(createdAt, id)` in `DESC` order. Note what is identical in final SQL and what differs in predicate construction.

### Exercise 7 — Previous Page

Standard order is `DESC`. Starting from the first row of the current page, write the predicate for preceding rows and the SQL sort order to fetch those closest to the cursor. Must you reverse results before returning to the client?

### Exercise 8 — Cursor Security

An API sets cursors via `Base64URL(JSON)`. A client edits `tenantId` in the JSON and resends it. What risks arise? Describe using HMAC, server-side scoping, and expiration.

### Exercise 9 — Changing Filters

A client fetches page 1 with `status=COMPLETED` and then sends that cursor with `status=PAID`. What should the server do? What role does a filter fingerprint play?

### Exercise 10 — Mutating Data

A client reads page 1, then a new order with a timestamp newer than the cursor is created. When reading page 2, will keyset return the new order? What can happen if an older order changes `createdAt`?

### Exercise 11 — Indexing

For a query with tenant/status equality, `createdAt DESC`, and `id DESC`, propose a composite index. Explain why `EXPLAIN` must still be checked when filters/sorts change.

### Exercise 12 — To-Many JOIN

An `Order` has 10 lines. If a query `JOIN`s `lines` and calls `setMaxResults(5)`, what issue can happen to the distinct `Order` count? Propose `EXISTS` or two-phase queries.

### Exercise 13 — COUNT

A feed only needs a "Load More" button. Why is `LIMIT pageSize + 1` usually enough instead of running `COUNT`? If the product demands `totalPages`, how must the API/UX change?

### Exercise 14 — Exporting Millions of Rows

A job exports `Orders` in `id ASC` order, 1,000 per batch. Write the seek predicate and explain checkpointing, retries, and idempotency. If the job updates each row's status as it runs, how do `OFFSET` and keyset behave differently?

### Exercise 15 — Integration Tests

Design tests covering two orders with tied timestamps, an insert ahead of the cursor, a sort-key update, a bad signature token, and a cross-tenant token. Specify expected outputs or errors for each.

### Answer Hints

- **Exercise 1:** Deep `OFFSET` must walk through many rows; keyset seeks via indexed keys and usually reads a smaller slice.
- **Exercise 2:** ID 103 is skipped; cursor must be `(timestamp, 104)` with `createdAt < t OR (createdAt = t AND id < 104)`.
- **Exercise 3:** `createdAt > t OR (createdAt = t AND id > 104)`.
- **Exercise 4:** Smaller amount, or equal amount and larger `createdAt`, or both equal and larger ID.
- **Exercise 5:** Display 105/104/103, cursor ID 103; 102 is the sentinel and must appear on the next page.
- **Exercise 6:** Both express the same lexicographic predicate; Criteria builds a `Predicate` tree while HQL uses a query string.
- **Exercise 7:** `>` predicate for `DESC`, query `ASC` to get rows closest to cursor, then reverse visible rows.
- **Exercise 8:** Base64 does not prevent tampering; sign with HMAC, enforce tenant from principal, and validate filter/scope/time.
- **Exercise 9:** Reject or reset cursor; never apply a boundary from a different filtered set.
- **Exercise 10:** New records ahead of the cursor usually do not appear on later pages; mutating sort keys can cause duplicates or skips.
- **Exercise 11:** Index `(tenant_id, status, created_at DESC, id DESC)`, benchmark on real workload.
- **Exercise 12:** `JOIN` multiplies rows so SQL limit slices root count; use `EXISTS` or paginate root IDs then fetch.
- **Exercise 13:** Sentinel tells if another page exists; `totalPages` requires count/random-access strategies and a matching contract.
- **Exercise 14:** `id > :lastId ORDER BY id ASC LIMIT 1000`; checkpoint after durable processing; retries must be idempotent.
- **Exercise 15:** Verify ordering correctness, no skipped ties, mutation semantics, and rejection of forged/cross-tenant tokens.

---

## Summary

**Keyset pagination pages by sort-key values rather than `OFFSET` position**, making it especially valuable when traversing deep into large datasets or loading feeds via infinite scroll. The algorithm relies on three conditions:

1. **A total order**, usually combining sort fields with a unique ID.
2. **A seek predicate matching `ASC`/`DESC` directions** and carrying all cursor keys.
3. **Matching indexes** alongside page limits such as `pageSize + 1` to detect whether more rows exist.

Implementations can use HQL, Criteria, or native SQL; language choice does not alter the correctness requirements. Cursors must be integrity-protected, bound to tenant/filters/sorts, and never bypass authorization. Keyset eliminates many offset-shifting problems under inserts and deletes, yet **does not automatically provide an immutable snapshot**, does not erase the cost of large `JOIN`s, and does not support random page jumps like `OFFSET`.

When keys, cursors, fetch plans, indexes, and concurrency handling are designed properly, keyset pagination is one of the most reliable techniques for reading large relational datasets efficiently and verifiably with Hibernate.
