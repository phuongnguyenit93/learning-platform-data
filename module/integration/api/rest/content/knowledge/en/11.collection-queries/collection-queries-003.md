# Multi-Field Sorting and Deterministic Ordering

## 1. The problem: same data, changing response order

REST APIs frequently expose collections such as **GET /v1/orders**, **GET /v1/products**, or **GET /v1/users**. Users may want to view the newest orders, cheapest products, or employees ordered by last name then first name. When a collection has thousands of records, APIs combine **filtering, sorting, and pagination** to return a subset per call.

An API that merely states "sort by creation date descending" does not yet guarantee a fully deterministic order. Multiple orders can be created within the same millisecond; the database is free to return rows with identical timestamps in any order unless the query specifies a subsequent criterion. This causes clients to observe items **swapping positions between calls**, **duplicate or missing items when paging**, and flaky tests.

Within the **Collection Queries** chapter of the **INTEGRATION_API_REST** module, this lesson covers designing **multi-field sorting** and **deterministic ordering** as part of the REST contract: from query parameters, HTTP statuses, and response payloads to Java/Spring, pagination, caching, security, OpenAPI, and testing.

After this lesson, learners will be able to:

1. Define precedence semantics across multiple sort keys and ASC/DESC directions.
2. Establish a **total order** using a unique *tie-breaker* key.
3. Design bounded, allowlisted sort parameters that return helpful errors without exposing sensitive fields.
4. Distinguish **deterministic order over a fixed dataset** from **consistency when data mutates across pages**.
5. Design offset pagination and keyset/cursor pagination sharing the same sort criteria.
6. Handle NULLs, collations, time zones, indexes, and safe implementation in Java/Spring Boot or equivalent stacks.

## 2. Running example: querying an orders list

Suppose a sales system exposes:

~~~http
GET /v1/orders?status=PAID&sort=-createdAt,totalAmount&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

The API applies three rules: return only orders belonging to the **authenticated tenant**, keep only **status = PAID**, and sort by **createdAt descending**, then **totalAmount ascending**. If two orders match on both creation date and total amount, the system appends **id ascending** as a tie-breaker.

The records below are **hypothetical data**; IDs use short notation for readability:

| ID | createdAt (UTC) | totalAmount (VND) | status |
|---|---|---:|---|
| o-103 | 2026-11-18T10:00:00Z | 200,000 | PAID |
| o-102 | 2026-11-18T10:00:00Z | 100,000 | PAID |
| o-101 | 2026-11-18T10:00:00Z | 100,000 | PAID |
| o-106 | 2026-11-18T09:59:00Z | 50,000 | PAID |
| o-104 | 2026-11-18T09:59:00Z | 50,000 | PAID |
| o-105 | 2026-11-18T09:58:00Z | 500,000 | PAID |

Applying **createdAt DESC, totalAmount ASC, id ASC** yields:

| Position | ID | Why is it in this position? |
|---:|---|---|
| 1 | **o-101** | Newest timestamp, lowest amount in that timestamp group, smaller ID than o-102 |
| 2 | **o-102** | Same timestamp and amount as o-101, larger ID |
| 3 | **o-103** | Same newest timestamp, higher amount |
| 4 | **o-104** | Older timestamp; same amount as o-106, smaller ID |
| 5 | **o-106** | Same timestamp and amount as o-104, larger ID |
| 6 | **o-105** | Oldest timestamp |

This is **left-to-right comparison**: the next key is inspected only when preceding keys are equal. It is **not** three independent sort passes where each pass overwrites the previous order.

## 3. REST contract for multi-field sort keys

### 3.1. Choosing one clear syntax

This lesson's example selects **a single query parameter `sort`** with comma-separated keys:

~~~text
GET /v1/orders?sort=-createdAt,totalAmount
GET /v1/orders?sort=status,-createdAt
GET /v1/orders?sort=totalAmount
GET /v1/orders                         # default: -createdAt
~~~

Conventions:

- A **leading minus sign** on a field name means **DESC**.
- **No leading minus sign** means **ASC**.
- **Field order in the string** defines precedence; the first key is primary, and the second applies only on ties in the first.
- **The server always appends `id ASC`** as the tie-breaker if the client is not allowed to control it.
- **Duplicate keys**, unsupported names, empty tokens, or too many fields are rejected with **400 Bad Request**.

Thus, **sort=-createdAt,totalAmount** normalizes to **createdAt DESC, totalAmount ASC, id ASC**; in this example clients **cannot send `id` in `sort`**, because it is a server-added technical tie-breaker.

Another API might choose **sort=createdAt:desc,totalAmount:asc** or repeated `sort` parameters, yet should never mix inconsistent syntaxes. In particular, never swap the meaning between **sort=a,b** and **sort=b,a** since key order is part of the contract.

### 3.2. Allowlisted fields

| Public field | Data type | Supported directions | Rules |
|---|---|---|---|
| **createdAt** | Instant, non-NULL | ASC/DESC | Compare UTC instants at DB-stored precision |
| **totalAmount** | Decimal, non-NULL | ASC/DESC | Numeric comparison, never formatted strings with thousand separators |
| **status** | Enum, non-NULL | ASC/DESC | Sort by stable code or published business order |
| **id** | UUID or unique ID, non-NULL | Server-enforced ASC | Final key ensuring no full-row ties |

**createdAt** in REST is a public field name. It can map to column **created_at** in SQL or property **createdAt** in JPA, yet **clients must never pass arbitrary column names**, association paths, or SQL expressions.

A field permitted for **filtering** is not automatically permitted for **sorting**. You might allow filtering by `customerId` while forbidding sorting by `customerEmail`, tokens, card numbers, or internal fields, as those expose sensitive information or inflate query costs.

### 3.3. Response describing the applied order

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "items": [
    {
      "id": "o-101",
      "createdAt": "2026-11-18T10:00:00Z",
      "totalAmount": "100000",
      "status": "PAID"
    },
    {
      "id": "o-102",
      "createdAt": "2026-11-18T10:00:00Z",
      "totalAmount": "100000",
      "status": "PAID"
    }
  ],
  "appliedSort": [
    {"field": "createdAt", "direction": "DESC"},
    {"field": "totalAmount", "direction": "ASC"},
    {"field": "id", "direction": "ASC", "implicit": true}
  ],
  "nextCursor": "opaque-signed-cursor"
}
~~~

**appliedSort** is not a mandatory REST standard field, but a convenient way to expose the effective ordering for frontend and integrator verification. **nextCursor** is an opaque server-issued token; the example illustrates structure only, not a valid token. API docs must specify default sorting, empty sets, null fields, pagination, and cursor lifetimes.

### 3.4. Should invalid parameters be auto-corrected?

Do not silently ignore **sort=-craetedAt** (a typo) and fall back to the default order. Clients could assume data arrived in their requested order, leading to subtle bugs.

~~~http
GET /v1/orders?sort=-craetedAt HTTP/1.1

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-sort",
  "title": "Bad Request",
  "status": 400,
  "detail": "Sort field is not supported.",
  "code": "INVALID_SORT",
  "allowedFields": ["createdAt", "totalAmount", "status"]
}
~~~

The **allowedFields** array in the body must contain only public fields permitted for disclosure. Never expose internal column names, SQL strings, or stack traces to clients.

## 4. Why ORDER BY on a single field is not enough

Relational tables are sets of rows; **SQL makes no ordering guarantee without ORDER BY**. Even with ORDER BY, rows sharing identical values across all sort expressions remain **unordered relative to one another**.

Example:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC;
~~~

Two orders with the same **created_at** can appear in different orders across executions due to index access paths, parallel queries, execution plans, or data changes. Observing "it came back the same several times" does not create a contract guarantee.

### 4.1. Total ordering via a unique key

When sorting across multiple fields, append a **unique final key**:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenantId
ORDER BY
    created_at DESC,
    total_amount ASC,
    id ASC;
~~~

Assuming **id is unique and non-NULL**, every pair of distinct rows differs on at least one key. Thus, within **the same data snapshot**, the result has a deterministic order.

**The final key does not have to be a globally unique ID**: if a query scopes to one tenant, `(tenant_id, local_order_number)` can be unique enough once `tenant_id` is fixed. However, the tie-breaker must be **genuinely unique across the result set**; do not pick `status`, `updatedAt`, or customer name because they can collide.

### 4.2. Tie-breaker keys must be stable

The final key should be:

- **Immutable** throughout the resource's lifecycle (an immutable ID is the usual choice).
- **Unique** within the query scope.
- Of a **deterministic comparison type** in the database (numeric, UUID, normalized identifier).
- Capable of participating in indexes and cursor queries when needed.
- Free of unnecessary sensitive information; clients might not see the underlying key if internal, yet the server uses it for pagination.

If a primary sort field changes frequently, like **updatedAt**, the order remains deterministic at **a single point in time**, yet records can jump positions upon updates. A tie-breaker does not freeze data into a fixed snapshot across HTTP requests.

### 4.3. Two easily confused meanings of "stable sort"

In algorithms, a **stable sorting algorithm** preserves the original relative order of elements with equal keys. In SQL, however, **there is no guaranteed original row order** without an explicit ORDER BY.

In REST design, "stable ordering" in this lesson means **deterministic total ordering**: given identical data, filters, comparison rules, and tie-breaker, rows have uniquely determined relative positions. It **does not imply** data stays unchanged across requests, nor does it make offset pagination immune to duplicates under concurrent writes.

## 5. Multi-field order is left-to-right comparison

Suppose SQL specifies:

~~~sql
ORDER BY status ASC, created_at DESC, total_amount ASC, id ASC
~~~

Interpretation:

1. Compare **status** first. If two orders differ in status, status decides the order; later keys are ignored.
2. If statuses match, compare **created_at** newest to oldest.
3. If still equal, compare **total_amount** lowest to highest.
4. If all prior keys match, compare **id** smallest to largest.

This is **lexicographic ordering**. A row with an earlier status always precedes a row with a later status, regardless of how large or small its creation date or total amount is.

### 5.1. Multi-field sort is not separate sort passes

The following pseudocode **is not equivalent to SQL**:

~~~text
sortBy(status)
sortBy(createdAt DESC)
sortBy(totalAmount)
~~~

If individual passes are **unstable** or applied in the wrong sequence, results diverge from intent. In a database, express all keys together in one **ORDER BY** in priority order. Re-sorting a collection in Java **after pagination** corrupts the global ordering of the full result set.

### 5.2. Rules for ties

A query omitting the final **id ASC** could yield:

~~~text
Page 1: o-101, o-102
Page 2: o-102, o-103
~~~

if the DB returns tied rows in different orders across two requests and the page boundary cuts through a tied group. Appending a unique final key eliminates **tie-induced ambiguity** on unchanging data, though if new rows insert at the top of the list between requests, offset can still produce duplicates as analyzed next.

## 6. NULLs, case sensitivity, Vietnamese diacritics, and data types

A sort contract is incomplete if it only states ASC/DESC. First establish **whether values can be NULL, what string comparison rules apply, and whether each field has a consistent data type**.

### 6.1. Choose NULL placement explicitly

Suppose an employee collection has a nullable **lastLoginAt** because some accounts have never logged in. Clients want to see the most recent logins without having never-logged-in users appear first.

~~~text
GET /v1/users?sort=-lastLoginAt

Published policy:
lastLoginAt DESC, NULLS LAST, id ASC
~~~

NULL placement in ORDER BY varies across database engines and sort directions. If the contract requires **NULLs always last** for both ASC and DESC, implement it explicitly. One fairly portable SQL expression:

~~~sql
SELECT id, last_login_at
FROM users
WHERE tenant_id = :tenantId
ORDER BY
  CASE WHEN last_login_at IS NULL THEN 1 ELSE 0 END ASC,
  last_login_at DESC,
  id ASC;
~~~

Some databases support **NULLS FIRST/NULLS LAST** directly; others do not or differ in index usage. Using `CASE` makes semantics unambiguous, though it can prevent the optimizer from using an existing plain index. For high throughput, consider expression indexes or generated columns supported by your database.

**Crucial for cursors:** NULL values cannot be compared with standard greater-than/less-than operators because comparisons with NULL do not evaluate to TRUE. Compute a **null rank** or explicit predicate branches when finding the next page. Never copy a NOT NULL cursor predicate verbatim onto a nullable field.

### 6.2. Collation determines string order

These names can sort differently depending on locale and collation:

~~~text
An, anh, Ánh, Bảo, Bình, Dũng, Đỗ
~~~

Collations may distinguish or ignore case, diacritics, and Unicode normalization rules, and can vary by DB/OS configuration or library version. Therefore:

- If an endpoint supports **sort=displayName**, publish a clear policy: case/diacritic sensitivity and locale (e.g., Vietnamese) if required.
- Do not assume **ORDER BY display_name** automatically matches string comparison in Java or the frontend.
- Even when collation treats two strings as equal, **id** is still needed to break ties.
- Changing collation affects **cursor versions, indexes, and client-observed order**; old cursors may become invalid.
- Avoid sorting by formatted display strings (amounts with dots/commas, localized dates) when the underlying data is numeric or temporal.

### 6.3. Timestamps and decimals

**createdAt** should be stored as a well-defined instant (e.g., Instant/UTC) and compared chronologically, not as formatted display date strings. If clients want **dates in a local time zone**, that is a separate query requirement: convert date ranges and publish the zone rather than silently changing sort semantics.

**totalAmount** needs an exact decimal type or minor-unit integer, never a VARCHAR for sorting. Storing strings **"100"** and **"20"** causes lexicographic comparison to sort "100" before "20" even though 100 > 20. Multi-currency orders need an explicit policy: sorting raw amounts differs from sorting converted amounts, and comparing 100 USD with 100 VND is invalid unless conversion rules are defined.

### 6.4. Enum ordering should not rely on accident

For **status**, there are at least two ways to sort:

| Approach | Example | Consequence |
|---|---|---|
| Alphabetical by code | CANCELLED, PAID, PENDING | Easy to explain, though renaming codes shifts order |
| By business priority | PENDING, PAID, CANCELLED | Requires a defined, versioned, explicitly mapped **statusRank** |

When using business priority, the backend can sort via a `CASE` expression or rank column while the API still publishes the sort name as **status**. Never let Java enum ordinal positions become an accidental public contract, because adding or reordering enum constants changes the sort order.

## 7. Offset pagination: a tie-breaker is necessary but not sufficient

Offset pagination is popular for its simplicity:

~~~text
GET /v1/orders?sort=-createdAt,totalAmount&limit=2&offset=0
GET /v1/orders?sort=-createdAt,totalAmount&limit=2&offset=2
~~~

Corresponding SQL:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, total_amount ASC, id ASC
LIMIT :limit OFFSET :offset;
~~~

**Every page must use the exact same filters and full ORDER BY**, or page boundaries lose meaning. When the dataset is static, adding a trailing `id` lets clients traverse pages 1, 2, 3 in one unique order.

### 7.1. Duplicates can still occur when data changes

Suppose a collection is sorted newest first, page size = 2:

~~~text
Time T1: [o-10, o-09, o-08, o-07]
Page 1, offset 0: [o-10, o-09]

Then new order o-11 arrives:
Time T2: [o-11, o-10, o-09, o-08, o-07]
Page 2, offset 2: [o-09, o-08]
~~~

**o-09 appears twice**, even though every SQL query has a unique tie-breaker. The reason is that OFFSET counts positions from the start of the dataset **at each point in time**. If a row before the current page is deleted, the client can similarly **skip** another record.

Therefore distinguish:

1. **Deterministic order:** same record set and comparison rules → same relative positions.
2. **Stable pagination across requests:** multiple pages read a consistent snapshot or use an appropriate cursor strategy under mutations.

The `id` key solves problem (1); it **does not fully solve problem (2)**.

### 7.2. Cost of large offsets

At OFFSET = 500,000, the database often has to walk or process a huge number of rows before returning the next 20. Exact cost depends on indexes, filters, and the query planner, yet deep offsets tend to consume increasing CPU/I/O.

Offset fits well for:

- Admin tables with small datasets, rare changes, and random page-number jumps.
- Static reports or snapshot-backed datasets.
- Bounded result sets with good indexes and capped maximum offsets.

Enforce **max limit, max offset/page**, indexes, and latency metrics; do not use unbounded deep offsets on continuously updated collections and expect zero duplicates or skips.

## 8. Keyset/cursor pagination: continuing after a sort-key tuple

Instead of saying "skip N rows", **keyset pagination** saves the sort-key values of the last row on the previous page, then asks the database: **which rows follow that tuple under the same order?**

Example fixed order:

~~~sql
ORDER BY created_at DESC, total_amount ASC, id ASC
~~~

First page:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = 'PAID'
ORDER BY created_at DESC, total_amount ASC, id ASC
LIMIT :limitPlusOne;
~~~

With a cursor carrying **(createdAt = :lastCreatedAt, totalAmount = :lastTotalAmount, id = :lastId)**, the next page is:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND status = 'PAID'
  AND (
      created_at < :lastCreatedAt
      OR (
          created_at = :lastCreatedAt
          AND total_amount > :lastTotalAmount
      )
      OR (
          created_at = :lastCreatedAt
          AND total_amount = :lastTotalAmount
          AND id > :lastId
      )
  )
ORDER BY created_at DESC, total_amount ASC, id ASC
LIMIT :limitPlusOne;
~~~

Why different comparison signs?

- **createdAt DESC:** following rows have **smaller** createdAt, so use **<**.
- When createdAt ties, **totalAmount ASC:** following rows have **larger** amount, so use **>**.
- When both prior keys tie, **id ASC:** following rows have **larger** id, so use **>**.

Flipping any field's direction in ORDER BY **must flip the comparison operator in the corresponding cursor branch**. A single fixed WHERE expression cannot serve arbitrary sort configurations. All fields in this cursor example are **NOT NULL**; for nullable fields, apply the null-rank rules from Section 6.

### 8.1. Fetching limit + 1 to detect more pages

If the client requests **limit=20**, query **21 rows**. Return at most 20, and generate **nextCursor** only when a 21st row exists. The key values inside `nextCursor` come from **the 20th row actually returned**, never from the extra 21st row.

Flow:

~~~text
Read and verify cursor (if present)
  -> authenticate/authorize tenant
  -> apply same filters, sort, and "after cursor" condition
  -> query up to limit + 1 rows
  -> extra row found? return 20 and cursor of row 20
  -> no extra row? return all and nextCursor = null
~~~

This is common, though not the only way. If clients need **previous page**, design a dedicated backward cursor, invert comparison predicates, and reverse the result order before returning. Never build `previousCursor` merely by subtracting an offset from a cursor.

### 8.2. Cursor as an opaque contract

A cursor might encode:

~~~json
{
  "version": 1,
  "sort": [
    ["createdAt", "DESC"],
    ["totalAmount", "ASC"],
    ["id", "ASC"]
  ],
  "last": {
    "createdAt": "2026-11-18T10:00:00Z",
    "totalAmount": "100000",
    "id": "o-102"
  },
  "filterDigest": "sha256-of-canonical-filters",
  "scopeDigest": "digest-of-tenant-and-permission-scope",
  "expiresAt": "2026-11-18T10:15:00Z"
}
~~~

This example is the **logical payload prior to encoding**, not a recommendation to return raw JSON to clients. Public cursors should be opaque, HMAC-signed or server-side reference tokens, checked for version, expiration, sort, filters, and access scope before use. Never mistake Base64 for encryption or signing. Do not embed secret tokens or PII in unencrypted cursors.

When a client alters filters while continuing with an old cursor, the API **rejects** it instead of splicing results from another query. Return a contract error such as `400 INVALID_CURSOR` so the client restarts the query.

**Note on mutating data:** Keyset avoids deep-offset issues, yet does not guarantee an absolute snapshot when rows are inserted, deleted, or updated during traversal. If exporting an exact point-in-time set is required, use snapshots/transactions or dedicated export jobs.

### 8.3. Where is keyset better than offset?

Suppose page 1 returns **[o-10, o-09]** in descending order and the cursor saves **o-09**'s keys. A new order **o-11** is inserted ahead of o-10; page 2 seeks **less than o-09's key**, so it normally continues with **[o-08, o-07]** instead of repeating o-09.

However, keyset does not inherently provide a **consistent snapshot across requests**:

- If an unread row's **sort key** is modified, it can cross the cursor boundary and be skipped or appear out of order.
- If an already-read row's sort key is updated to sit **after the cursor**, it can appear again.
- If a backfill inserts a row with an old sort key lying after the cursor, the client can see it on a later page even though it did not exist at T1.
- If a row is deleted between two requests, it naturally disappears from subsequent results.

Keyset primarily supports **continuing after a key**, reducing deep-offset cost and avoiding shifts from **head insertions**. When the requirement is outputting an **exact non-missing, non-duplicated snapshot** (financial reconciliation, formal exports), design **snapshots/materialized results, data versioning, sustained transaction snapshots, or immutable watermarks**; do not add a cursor and call it "exactly once".

### 8.4. When is a snapshot needed?

| Need | Typically suitable option | Things to remember |
|---|---|---|
| Live order list in UI, continuously updated | Keyset/cursor with stable keys | Results are a live stream; allows new items at the top |
| Small admin table with "Page 4" button | Offset/limit with tie-breaker | Easy page jumping; positions can shift on mutations |
| Full data export for reconciliation | Snapshot job or fixed export output | Needs a data cutoff and audit trail, not a sequence of UI requests |
| Infinite scrolling product catalog | Cursor with fixed filter/sort | If sorting by frequently changing scores, consider versioning/snapshots |
| Immutable creation-time listing | Cursor on createdAt + id | Head inserts cause fewer duplicates than offset |

## 9. Interaction between filtering, authorization, and sorting

**Logical application order:** determine the set of authorized resources, apply valid filters, sort that entire set, then paginate. Filtering by tenant **after fetching a page** is wrong for both data correctness and security.

~~~sql
SELECT id, created_at, total_amount, status
FROM orders
WHERE tenant_id = :authenticatedTenantId
  AND status = :requestedStatus
ORDER BY created_at DESC, total_amount ASC, id ASC
LIMIT :limit;
~~~

**authenticatedTenantId** must come from verified identity, never trusting client-sent query params or arbitrary headers. If owner/organization or shared-data rules also apply, the query expression must enforce the corresponding visibility boundaries.

### 9.1. Filters belong to cursor identity

If page 1 uses **status=PAID** and page 2 switches to **status=PENDING** while keeping the PAID cursor, the last key no longer has meaning over the same dataset. The server should enforce that the cursor's **filter + sort + permission scope** matches the new request, or embed the full filter/sort inside an authenticated token accepted per contract.

### 9.2. Sorting must not be an inference side channel

Even when responses omit sensitive fields, letting clients sort by **salary**, **riskScore**, **internalPriority**, or **lastViewedByAdmin** leaks relative orderings and enables inference attacks. Permission to read a resource **does not implicitly** grant permission to sort by every entity attribute.

Maintain **separate allowlists per collection and role**; if a sort requests a field unavailable to the principal, reject per contract. Never let error messages name forbidden database columns or leak differences that let attackers probe internal schemas.

### 9.3. Pagination must have consistent scope

Besides the main query, counts or **hasMore** must be computed over the **same permission and filter set**. Returning the system-wide order count inside a tenant-scoped response is a data leak. With cursors, omit `totalCount` if counting is expensive or lacks a matching snapshot.

## 10. SQL, indexes, and performance of multi-field sorting

Multi-field ORDER BY can force a database to **sort huge row counts** without an appropriate index. WHERE predicates, per-field sort directions, selectivity, NULLs, collations, and data types all affect execution plans.

### 10.1. Indexing for the dominant filter and sort

For a common query:

~~~sql
SELECT id, created_at, total_amount, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, total_amount ASC, id ASC
LIMIT 21;
~~~

A candidate index on DBMSs supporting per-column direction syntax:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_amount_id
ON orders (
  tenant_id,
  status,
  created_at DESC,
  total_amount ASC,
  id ASC
);
~~~

**Why this column order?** `tenant_id` and `status` use equality predicates, followed by the three ORDER BY keys. When index and planner cooperate, the DB can scan rows in desired order, avoiding a separate sort step. A multi-column index does not automatically optimize **every sort permutation**; switching primary sort from `createdAt DESC` to `totalAmount ASC` may need another index.

Metrics to measure during implementation:

- **EXPLAIN/EXPLAIN ANALYZE** or equivalent: does the query perform an ordered index scan or a large sort step?
- **p50/p95/p99** latency on first and deep pages; impact on large tenants?
- Rows/bytes read, sort memory usage, disk spills, buffer cache hits, and I/O.
- **Write and index storage overhead**: extra indexes speed reads while slowing writes and increasing storage/maintenance.
- Data statistics, status distribution, and tenant cardinality; an index that works for small tenants may behave differently for giant ones.

**Do not design indexes by multiplying every field/direction combination.** APIs exposing dozens of sort combinations would explode index counts. Analyze genuinely common sorts, restrict supported directions/combinations where needed, and balance UX against cost.

### 10.2. Mixed directions and index scans

The order **created_at DESC, total_amount ASC, id ASC** has mixed directions. Some databases can scan an index backward when **all directions are inverted**, yet you cannot assume every ASC/DESC mix reuses an existing index. Test against your specific DB and version.

Expression sorts like **LOWER(display_name)**, computed ranking scores, or `CASE` for NULLs/ranks may require expression indexes or precomputed columns. Never build queries via **ORDER BY <client string>**; use only allowlisted fixed expressions and bind parameters for **data values**.

### 10.3. Avoid sorting outside the database after LIMIT

Logically wrong:

~~~text
rows = SELECT ... FROM orders LIMIT 20
sort rows by totalAmount and createdAt in Java
return rows
~~~

Those twenty rows were picked **before sorting the full set**, potentially missing many rows that belonged in the top 20. Instead use **WHERE → full ORDER BY → LIMIT/cursor → DTO mapping**. Sorting in Java is valid only when the application **already holds the entire small dataset** in memory and deliberately specifies that behavior—not for paginated large collections.

### 10.4. Pagination with joins and duplicated rows

For instance, `GET /orders` might join `order_items`, producing multiple rows per order. Applying LIMIT on the joined rows allows one 5-item order to consume 5 slots and break pagination.

Common solutions:

1. Paginate on the **root resource ID** in deterministic order with appropriate predicates.
2. Fetch representations/order items for those selected IDs in a second query.
3. Restore the exact selected ID order when assembling DTOs, without assuming the second query returns the same order.

Alternatively, use a JOIN/fetch/CTE strategy suited to your DB and ORM. What matters is that each **resource in the collection maps to one item**, and sort keys have consistent resource-level meaning without multiplying items due to relations.

## 11. Java/Spring Boot: explicitly parsing and allowlisting sort

Examples use **Java 17+, Spring Boot 3, Spring Data JPA**. The goal is demonstrating one concrete contract, not mandating Java or this specific repository style everywhere.

### 11.1. Parser accepting only the published grammar

The snippet below builds a `Sort` from **-createdAt,totalAmount**, limits clients to three keys, and **always appends `id ASC`**:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springframework.data.domain.Sort;

public final class OrderSortParser {
    private static final Map<String, String> ALLOWED = Map.of(
        "createdAt", "createdAt",
        "totalAmount", "totalAmount",
        "status", "status"
    );

    private OrderSortParser() {}

    public static Sort parse(String raw) {
        String value = raw == null ? "-createdAt" : raw;

        if (value.isBlank() || value.length() > 120) {
            throw new InvalidSortException();
        }

        // -1 keeps trailing empty elements: "createdAt," must be rejected.
        String[] tokens = value.split(",", -1);
        if (tokens.length > 3) {
            throw new InvalidSortException();
        }

        List<Sort.Order> orders = new ArrayList<>();
        Set<String> seen = new HashSet<>();

        for (String token : tokens) {
            boolean desc = token.startsWith("-");
            String publicName = desc ? token.substring(1) : token;
            String entityProperty = ALLOWED.get(publicName);

            if (entityProperty == null || !seen.add(publicName)) {
                throw new InvalidSortException();
            }

            orders.add(new Sort.Order(
                desc ? Sort.Direction.DESC : Sort.Direction.ASC,
                entityProperty
            ));
        }

        // id is not in client allowlist: cannot be duplicated.
        orders.add(Sort.Order.asc("id"));
        return Sort.by(orders);
    }
}
~~~

**InvalidSortException** is an application exception to declare and map to **400 Bad Request**. The parser intentionally rejects names with whitespace, unknown names, duplicate keys, trailing commas, and unpublished syntax variants. This simple parser assumes **all allowed columns are NOT NULL** and match the JPA property names.

Do not let clients pass **id** and then append `id` again, which could produce conflicting ORDER BY clauses. This lesson keeps **id as a server-controlled hidden tie-breaker**; if a project lets clients control `id`, update the parser to append a tie-breaker **only when no unique key is already present** and publish its direction explicitly.

### 11.2. Applying sort in tenant-scoped queries

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    Slice<OrderEntity> findByTenantIdAndStatus(
        UUID tenantId,
        OrderStatus status,
        Pageable pageable
    );
}
~~~

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderQueryController {
    private final OrderRepository orders;
    private final OrderMapper mapper;

    OrderQueryController(OrderRepository orders, OrderMapper mapper) {
        this.orders = orders;
        this.mapper = mapper;
    }

    @GetMapping
    ResponseEntity<OrderPage> list(
            @RequestParam(defaultValue = "PAID") OrderStatus status,
            @RequestParam(required = false) String sort,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int limit,
            @AuthenticationPrincipal Jwt jwt) {

        if (page < 0 || page > 200 || limit < 1 || limit > 100) {
            throw new InvalidPaginationException();
        }
        UUID tenantId = requireValidatedTenantId(jwt);
        Sort order = OrderSortParser.parse(sort);
        Pageable pageable = PageRequest.of(page, limit, order);

        Slice<OrderEntity> result = orders.findByTenantIdAndStatus(
            tenantId, status, pageable
        );

        OrderPage response = new OrderPage(
            result.getContent().stream().map(mapper::toDto).toList(),
            result.hasNext(),
            page,
            limit
        );

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(response);
    }
}
~~~

**OrderEntity**, **OrderMapper**, **OrderPage**, **InvalidPaginationException**, **requireValidatedTenantId**, and security configuration are assumed components to be supplied. This demo API uses **offset-based page index** via `Pageable`, unlike the cursor API in the opening example. In an implementation, choose **one clear public pagination interface** or offer two mutually exclusive modes; never let clients send conflicting `page` and `cursor` parameters.

**Slice** works well when only **hasNext** is needed without a full count, avoiding count queries in many Spring Data configurations. If the response requires `totalElements`/`totalPages`, use `Page` or a separate count query under the same permissions/filters and account for its cost.

### 11.3. Security layer and error handling

`requireValidatedTenantId` is merely a placeholder for identity extraction: tokens must be verified for signature, issuer, audience, expiration, and tenant claims per policy. If claims are missing or invalid, reject at the **authentication layer** or return a controlled error rather than falling back to a default tenant.

~~~java
@RestControllerAdvice
class QueryProblemHandler {
    @ExceptionHandler({
        InvalidSortException.class,
        InvalidPaginationException.class
    })
    ResponseEntity<ProblemDetail> badQuery(RuntimeException error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "Invalid query parameters."
        );
        body.setType(URI.create(
            "https://api.example.com/problems/invalid-query"
        ));
        return ResponseEntity.badRequest()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

Here the exception reveals no SQL syntax, private entity names, or stack traces. You can add **code=INVALID_SORT** and the list of public sort fields if clients need automated error recovery. Missing or invalid tokens map to **401** via Spring Security; lacking collection permission maps to **403** or 404 depending on parent concealment policies.

### 11.4. Why not accept client-controlled Sort directly?

Spring Data conveniently binds `sort` parameters directly into **Pageable**, yet allowing clients to submit arbitrary property/path names lets them sort on private fields, unexpected associations, or costly joins. ORMs may perform partial checks, yet **cannot replace an API-contract allowlist**.

An allowlisting parser ensures:

- **Public field names** stay fixed and map one-way to entity attributes.
- Maximum sort-key counts and allowed directions are enforced.
- **id** is always present as a tie-breaker.
- Accidental schema disclosure and unapproved relation traversal are prevented.
- Contract versioning stays possible if sort fields are later added or retired.

If sorting on a computed field like **totalAmountConverted**, use an approved service/query mapping; never build SQL by interpolating raw client strings.

## 12. Implementing keyset pagination for fixed sort combinations

Not every dynamic sort supported by Spring Data `Pageable` translates trivially to a cursor. With keyset pagination, you must generate **predicates matching the exact fields and directions**, handle NULLs/collations, and maintain suitable indexes.

A safe strategy is **supporting only a few published sort combinations for cursor mode**. API example:

~~~text
GET /v1/orders?status=PAID&sort=-createdAt,totalAmount&limit=20
GET /v1/orders?status=PAID&sort=-createdAt,totalAmount&limit=20&cursor=<opaque>
~~~

Cursor mode selects fixed SQL templates per contract using **bind parameters** for values:

~~~java
@Repository
class OrderCursorRepository {
    private final NamedParameterJdbcTemplate jdbc;
    private final RowMapper<OrderRow> mapper;

    private static final String FIRST_PAGE = """
        SELECT id, created_at, total_amount, status
        FROM orders
        WHERE tenant_id = :tenantId AND status = :status
        ORDER BY created_at DESC, total_amount ASC, id ASC
        LIMIT :maxRows
        """;

    private static final String NEXT_PAGE = """
        SELECT id, created_at, total_amount, status
        FROM orders
        WHERE tenant_id = :tenantId
          AND status = :status
          AND (
               created_at < :lastCreatedAt
            OR (created_at = :lastCreatedAt
                AND total_amount > :lastAmount)
            OR (created_at = :lastCreatedAt
                AND total_amount = :lastAmount
                AND id > :lastId)
          )
        ORDER BY created_at DESC, total_amount ASC, id ASC
        LIMIT :maxRows
        """;

    OrderCursorRepository(
            NamedParameterJdbcTemplate jdbc,
            RowMapper<OrderRow> mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    List<OrderRow> query(
            UUID tenantId,
            String status,
            int limit,
            CursorPosition position) {

        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("tenantId", tenantId)
            .addValue("status", status)
            .addValue("maxRows", limit + 1);

        if (position != null) {
            params.addValue(
                "lastCreatedAt",
                Timestamp.from(position.createdAt())
            );
            params.addValue("lastAmount", position.totalAmount());
            params.addValue("lastId", position.id());
        }

        return jdbc.query(
            position == null ? FIRST_PAGE : NEXT_PAGE,
            params,
            mapper
        );
    }
}
~~~

This example assumes **PostgreSQL or a DB supporting LIMIT syntax and the above comparisons**, with `created_at`, `total_amount`, and `id` all **NOT NULL**; `CursorPosition` holds **Instant createdAt, BigDecimal totalAmount, UUID id**; `OrderRow` and `mapper` must be defined. In real implementations, verify how the JDBC driver handles UTC, timestamp precision, and UUID ordering.

**No cursor content is ever interpolated into the SQL template.** The API layer decodes/verifies the signed cursor token, checks tenant/status/sort/expiry, and passes **parsed values** to the repository. The SQL template uses a **fixed** ordering, eliminating any dynamically constructed ORDER BY from user input.

If an application genuinely must support all dynamic sort combinations, build a **typed, allowlisted sort representation** paired with a predicate generator handling ASC/DESC/NULL, or use a DSL like Criteria/QueryDSL. Thoroughly test equivalence between ORDER BY and the "after cursor" condition for every combination; never assemble them ad hoc.

### 12.1. Nullable fields in cursors

Suppose sorting by **lastLoginAt DESC NULLS LAST, id ASC**. When the cursor sits on a row with **non-NULL lastLoginAt**, subsequent rows satisfy:

~~~sql
(
   last_login_at < :lastLoginAt
   OR last_login_at IS NULL
   OR (last_login_at = :lastLoginAt AND id > :lastId)
)
~~~

Once the cursor reaches a row with **lastLoginAt NULL**, subsequent rows must satisfy:

~~~sql
last_login_at IS NULL AND id > :lastId
~~~

These two branches hold specifically for **DESC + NULLS LAST + id ASC**; changing direction or null policy requires rewriting the predicate. This is why cursor APIs should **intentionally define supported sort sets** rather than assuming every sort works automatically.

## 13. OpenAPI contract and HTTP status codes

REST does not mandate using the parameter name **sort**, minus-sign syntax, or a particular response envelope. Once chosen, publish it as a **public contract** so clients and servers agree.

### 13.1. Status codes to handle

| Situation | Suggested HTTP status | Meaning |
|---|---|---|
| Valid sort/filter with results | **200 OK** | Return list and pagination metadata |
| Valid sort/filter with zero rows | **200 OK** | Return **items: []**, usually not 404 |
| Sort field not in allowlist | **400 Bad Request** | Invalid query parameter syntax/semantics |
| Duplicate sort field or exceeding max keys | **400 Bad Request** | Reject instead of silently dropping extra keys |
| Corrupt/expired cursor or sort/filter/scope mismatch | **400 Bad Request** per this contract | Include code like INVALID_CURSOR; never read across tenants |
| Limit/page exceeds bounds | **400 Bad Request** | Prevent overly costly queries |
| Endpoint requires token, missing/invalid token | **401 Unauthorized** | Include appropriate WWW-Authenticate challenge |
| Authenticated but unauthorized for collection | **403 Forbidden** or **404** per policy | Avoid leaking parent resource if concealed |
| Caller rate limited | **429 Too Many Requests** | Optionally include Retry-After |
| Search/database backend temporarily unavailable | **503 Service Unavailable** | Server-side failure; never disguise as 400 |

**200 with empty items** is the normal outcome when a known collection has no rows matching a filter. **404** is more appropriate if a parent URI such as `/teams/{teamId}/members` does not exist or is concealed; distinguish an existing collection with **zero members** from an **inaccessible team**.

### 13.2. OpenAPI 3.1 for a cursor-paginated collection

The example below documents the **cursor** variant using the supported sort combination **-createdAt,totalAmount**. The earlier Java `Pageable` page-index and multi-key parser examples illustrate **other options in the same problem domain**. If a product supports both cursor and offset, clearly agree on mode selection, mutually exclusive parameters, and supported sort combinations before release.

~~~yaml
openapi: 3.1.0
info:
  title: Order Query API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      operationId: listOrders
      summary: List orders within authorized scope
      description: >
        Cursor variant: sorted by createdAt DESC,
        totalAmount ASC, id ASC (id appended implicitly).
        Cursor is bound to filter, sort, and auth scope.
      security:
        - bearerAuth: []
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [PAID, PENDING, CANCELLED]
            default: PAID
        - name: sort
          in: query
          required: false
          description: >
            This cursor mode supports only -createdAt,totalAmount.
            An offset variant may support additional combinations.
          schema:
            type: string
            enum: ["-createdAt,totalAmount"]
            default: "-createdAt,totalAmount"
        - name: limit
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
          description: Opaque cursor received from previous page's nextCursor
          schema:
            type: string
            maxLength: 2048
      responses:
        "200":
          description: Sorted page of orders
          headers:
            Cache-Control:
              schema:
                type: string
                example: no-store
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
        "400":
          description: Invalid query, sort, limit, or cursor
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Missing or invalid authentication
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: Principal not permitted to list orders
        "429":
          description: Query rate limit exceeded
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      required: [id, createdAt, totalAmount, status]
      properties:
        id:
          type: string
        createdAt:
          type: string
          format: date-time
        totalAmount:
          type: string
          description: Decimal amount in the defined currency unit
        status:
          type: string
    SortTerm:
      type: object
      required: [field, direction]
      properties:
        field:
          type: string
        direction:
          type: string
          enum: [ASC, DESC]
        implicit:
          type: boolean
    OrderPage:
      type: object
      required: [items, appliedSort, nextCursor]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Order"
        appliedSort:
          type: array
          items:
            $ref: "#/components/schemas/SortTerm"
        nextCursor:
          type:
            - string
            - "null"
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
~~~

**Do not copy the cursor variant schema for all sort combinations** unless the backend implements the exact seek predicate for every combination. A production API might support cursors on a restricted sort set, offset on others, or a thoroughly tested general builder.

### 13.3. Caching and conditional GET

GET remains **safe** semantically even with sort parameters; it must never mutate data just to sort. However, GET collection responses typically depend on **tenant, principal, filter, sort, and cursor**, so:

- For private orders, use e.g. **Cache-Control: no-store** to prevent storing sensitive responses in shared caches.
- For public collections, cache by the **full set of meaningful query parameters** (sort, filter, limit, cursor, locale) with an appropriate TTL; never share cache keys across different sorts.
- If caching identity-dependent responses, enforce principal/tenant isolation and header compliance; it is usually simpler not to use shared caches for such data.
- If providing an **ETag for a collection**, the validator must reflect the **specific page representation**: filters, sort, current data, and scope, not merely a coarse table timestamp.
- **304 Not Modified** is valid only after verifying the authorized representation and cache validator; never let conditional responses bypass tenant isolation.

Note: **Cache-Control: no-store** is a conservative policy for private data, not a blanket mandate for every REST API. If an app has a reason for per-user private caching, explicitly design access control, lifetime, and invalidation on permission changes.

## 14. Testing sort, pagination, and authorization contracts

### 14.1. Test matrix

| Test | Input / scenario | Expected |
|---|---|---|
| S01 | No sort supplied | Uses default **createdAt DESC, id ASC** |
| S02 | sort=-createdAt,totalAmount | Correct precedence DESC, ASC, and **id ASC** |
| S03 | Multiple rows share createdAt and totalAmount | Unique id order; repeated queries yield identical order on static set |
| S04 | sort=status,-createdAt | Status is primary key; createdAt breaks ties within status |
| S05 | sort=totalAmount | Total amount sorts **numerically**, not lexicographically |
| S06 | sort=unknownField | **400**, code INVALID_SORT |
| S07 | sort=-createdAt,createdAt | **400** due to duplicate key despite differing direction |
| S08 | sort=createdAt, or sort= | **400** due to empty token |
| S09 | sort with SQL expression or disallowed nested path | **400**, never executes client expression |
| S10 | Nullable sort field with defined NULLS LAST | NULLs appear last in both ASC and DESC; id breaks ties among NULLs |
| S11 | Sort on accented/mixed-case names | Matches published collation; tested on real DB |
| P01 | Two offset pages on static dataset | No duplicates/skips; combined pages match total order |
| P02 | Head insertion before fetching next offset page | Test demonstrates **duplicates can occur**; do not claim offset prevents this |
| P03 | Keyset with tied rows | Combining pages returns all rows in static set without duplicates |
| P04 | Cursor with different sort/filter than first page | Rejected INVALID_CURSOR |
| P05 | Tenant A's cursor sent by Tenant B | Never returns Tenant A's data |
| P06 | Tampered signature/version or expired cursor | 400 per contract, no fallback to first page |
| P07 | limit = 0 or above maximum | 400; never runs unbounded query |
| P08 | Dataset with sort key edited between two pages | Demonstrates snapshot limitation; defines product behavior |
| A01 | Unauthenticated caller | 401 with appropriate challenge |
| A02 | Two tenants with identical filter/sort/cursor | Each tenant sees only its own rows |
| A03 | Sort by forbidden sensitive field | Rejected without exposing schema |
| C01 | Public cache for two different sorts | No cache-entry mix-up; responses match requested order |

Do not merely assert a response contains **20 items**. Tests must verify **exact ID ordering**, tied fields, page boundaries, HTTP statuses, cache headers, and permissions using normalized query parameters.

### 14.2. Parser unit tests

JUnit 5 example for the parser in Section 11:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Sort;

class OrderSortParserTest {

    @Test
    void appendsUniqueTieBreaker() {
        Sort sort = OrderSortParser.parse("-createdAt,totalAmount");
        List<Sort.Order> orders = sort.stream().toList();

        assertEquals(3, orders.size());
        assertEquals("createdAt", orders.get(0).getProperty());
        assertEquals(Sort.Direction.DESC, orders.get(0).getDirection());
        assertEquals("totalAmount", orders.get(1).getProperty());
        assertEquals(Sort.Direction.ASC, orders.get(1).getDirection());
        assertEquals("id", orders.get(2).getProperty());
        assertEquals(Sort.Direction.ASC, orders.get(2).getDirection());
    }

    @Test
    void defaultsToNewestThenId() {
        List<Sort.Order> orders = OrderSortParser.parse(null)
            .stream().toList();
        assertEquals(List.of("createdAt", "id"),
            orders.stream().map(Sort.Order::getProperty).toList());
    }

    @Test
    void rejectsUnknownRepeatedOrEmptyField() {
        assertThrows(InvalidSortException.class,
            () -> OrderSortParser.parse("internalRiskScore"));
        assertThrows(InvalidSortException.class,
            () -> OrderSortParser.parse("createdAt,-createdAt"));
        assertThrows(InvalidSortException.class,
            () -> OrderSortParser.parse("createdAt,"));
    }
}
~~~

These tests verify **grammar and `Sort` construction** only; they do not prove the database returns rows in the right order. If JPA mappings, collations, or indexes are misaligned, parser tests can pass while the API fails in reality.

### 14.3. Contract tests with Spring MockMvc

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderQueryApiTest {
    @Autowired MockMvc mvc;

    @Test
    void rejectsUnsupportedSort() throws Exception {
        mvc.perform(
                get("/v1/orders")
                    .with(jwt().jwt(j -> j.claim("tenant_id", "tenant-a")))
                    .param("sort", "totalAmount;DROP TABLE orders")
            )
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.status").value(400));
    }

    @Test
    void rejectsTooManySortKeys() throws Exception {
        mvc.perform(
                get("/v1/orders")
                    .with(jwt().jwt(j -> j.claim("tenant_id", "tenant-a")))
                    .param(
                        "sort",
                        "createdAt,totalAmount,status,unknown"
                    )
            )
            .andExpect(status().isBadRequest());
    }
}
~~~

These are **illustrative tests**; the class requires JUnit, Spring Test, Spring Security Test imports, and fixtures. Using `jwt()` mocks the principal, so it **does not verify real token signatures, issuers, audiences, or expirations**. Separate security integration tests are required to ensure `tenant_id` comes from a valid identity that clients cannot forge.

### 14.4. Integration tests on a real database

To test **SQL/JPA ORDER BY** and cursors, seed multiple records with **identical `createdAt` and `totalAmount`**, then:

1. Query across every supported sort and verify the **complete sequence of IDs**.
2. Re-run on the same data and verify the result order is unchanged.
3. Repeat with page sizes 1, 2, 3, and 20, placing tied key groups right across page boundaries.
4. Concatenate all **cursor** pages on an unchanging dataset and compare against a full query using the same ORDER BY: every ID appears **exactly once** with none missing.
5. For datasets with NULLs, Vietnamese text, and high-precision timestamps, test on the **same DBMS and collation** planned for production; an in-memory test DB can behave differently.
6. Run EXPLAIN to inspect index usage, scale up row counts, and observe latency/memory/I/O instead of testing correctness on 10 rows only.
7. Verify tenant authorization on **page 2** and when submitting another user's cursor.

A **property-based test** is also effective: randomly generate rows with frequent key ties, compare SQL output against a deterministic reference comparator, and concatenate cursor pages to prove the "after cursor" predicate matches ORDER BY **when the dataset remains static**.

## 15. Design exercises and suggested solutions

### Exercise A — Multi-key sorting

Given products in the **same category** and **same tenant**, where IDs sort consistently alphabetically/numerically:

| ID | rating | price |
|---|---:|---:|
| p-04 | 4.8 | 300 |
| p-02 | 4.9 | 250 |
| p-03 | 4.8 | 200 |
| p-01 | 4.9 | 250 |
| p-05 | 4.8 | 200 |

The API receives:

~~~text
GET /v1/products?sort=-rating,price&limit=3
~~~

**Task:** determine the complete order after the server appends `id ASC`, the first page's three IDs, and the last row's key tuple for cursor creation.

**Solution:**

| Position | ID | rating | price |
|---:|---|---:|---:|
| 1 | p-01 | 4.9 | 250 |
| 2 | p-02 | 4.9 | 250 |
| 3 | p-03 | 4.8 | 200 |
| 4 | p-05 | 4.8 | 200 |
| 5 | p-04 | 4.8 | 300 |

The order is **rating DESC, price ASC, id ASC**. The first page returns **p-01, p-02, p-03**, and the cursor after page 1 stores **(rating=4.8, price=200, id=p-03)** along with filter/sort/scope and token protection. Use the **third returned row** as the boundary, not p-05 (the extra row fetched via `limit + 1`).

### Exercise B — Writing a keyset predicate for mixed directions

An API uses:

~~~sql
ORDER BY rating DESC, price ASC, id ASC
~~~

All three fields are **NOT NULL**. The previous page's final cursor carries **lastRating, lastPrice, lastId**. Write the SQL predicate to fetch subsequent rows.

**Solution:**

~~~sql
WHERE tenant_id = :tenantId
  AND category_id = :categoryId
  AND (
       rating < :lastRating
    OR (
         rating = :lastRating
         AND price > :lastPrice
       )
    OR (
         rating = :lastRating
         AND price = :lastPrice
         AND id > :lastId
       )
  )
ORDER BY rating DESC, price ASC, id ASC
LIMIT :limitPlusOne;
~~~

**Explanation:** rating is descending so smaller values come later; price is ascending so larger values come later; id is ascending so larger IDs come later when prior keys tie. Category/tenant filters **must remain identical** across pages. If `price` were nullable, the predicate would require null-rank rules and could not remain as shown.

### Exercise C — Duplicate pages despite `id ASC`

A collection currently has order:

~~~text
[o-09, o-08, o-07, o-06]
~~~

The client fetches page 1 with `limit=2, offset=0` and receives **o-09, o-08**. Afterward, a new order **o-10** is inserted at the top of the list. The client calls `offset=2`.

**Question:** what does page 2 return? Does having `id ASC` as a secondary key prevent the issue? How does switching to a cursor differ?

**Solution:** the new set is **[o-10, o-09, o-08, o-07, o-06]**, so `offset=2` returns **o-08, o-07**; o-08 is duplicated. The `id` tie-breaker only makes ordering deterministic within **each query-time snapshot**, not across separate HTTP requests. With a cursor storing **o-08**'s keys and immutable sort keys, the next page seeks "after o-08" and typically returns **o-07, o-06**, unaffected by the new `o-10` at the front.

### Exercise D — NULLS LAST and cursors

An API sorts **lastLoginAt DESC NULLS LAST, id ASC**, and page 1 ends at **user-15** whose `lastLoginAt` is NULL. Another user **user-16** also has NULL `lastLoginAt`.

**Question:** can the next page use **lastLoginAt < NULL**? What is the right predicate?

**Solution:** standard comparisons with NULL do not return TRUE, so **lastLoginAt < NULL** will not match rows properly. Once the cursor is inside the NULL group, select only **lastLoginAt IS NULL AND id > :lastId**; thus user-16 follows user-15 under `id ASC`. When the cursor is not yet in the NULL group, it must include **older dates, NULL rows, and ID tie-breaking**.

### Exercise E — Multi-tenant API and allowlists

An admin app lets users call:

~~~text
GET /v1/employees?sort=-performanceScore,salary
~~~

The Employee API returns `id`, `displayName`, `department`, and `status`, omitting `salary`/`performanceScore` for regular employees. A developer proposes just excluding those two fields from JSON while still allowing sorting on them.

**Question:** is that secure? What policy should be designed?

**Solution:** relative ordering by `salary`/`performanceScore` still leaks even when the fields are absent from the body. Allowlist sorting by role: regular employees may sort only by `displayName`/`department`/`createdAt`; authorized managers may view and sort by sensitive fields within their permitted scope. Always filter employees by tenant and ACL **before sorting/paginating**, cap limit/offset, and prevent cursors from being reused across different principals.

### Exercise F — Choosing pagination for business requirements

An API renders a real-time transactions table, while an end-of-day job exports **every transaction exactly once** for reconciliation.

**Question:** should one GET endpoint with offset serve both?

**Solution:** the UI table can use a **cursor on immutable keys** or offset if shifting positions are acceptable; multi-request reads do not require a single frozen snapshot. The reconciliation job should run a **snapshot/export job** pinned to a clear data cutoff, with a job ID, status tracking, completeness counts, and checksums where needed. **Keyset pagination does not guarantee a strict snapshot**, especially if sort keys change or late-arriving records appear.

## 16. Anti-patterns and fixes

| Anti-pattern | Impact | Fix |
|---|---|---|
| GET collection without ORDER BY while UI assumes "newest" | Order depends on query plan | Publish default sort and enforce ORDER BY |
| ORDER BY created_at DESC despite tied timestamps | Order among tied rows is unguaranteed | Append a unique key such as `id ASC` |
| Server ignores bad sort field and returns 200 | Clients miss the error | Return 400 with `INVALID_SORT` |
| Accepting raw field names or SQL expressions from query | Uncontrolled queries, schema exposure, or SQL injection | Allowlist and map public fields |
| Allowing sort on every entity attribute | Leaks sensitive orderings, costly queries | Per-collection and per-role allowlists |
| Sorting monetary amounts as strings | "100" can sort before "20" | Use proper decimal/numeric types |
| Ignoring collation and NULLs | Ordering diverges across environments | Publish rules; test on production-like DB |
| Sorting in Java **after LIMIT** | Fails to pick true global top N | Run ORDER BY in DB before LIMIT |
| Unbounded deep OFFSET | Slow queries, rising DB load | Cap depth or switch to keyset |
| Assuming trailing `id` makes offset immune to inserts/deletes | Duplicates/skips across pages when dataset mutates | Use cursor or snapshot depending on requirements |
| Using same cursor predicate for ASC and DESC | Skipped/duplicated rows | Generate "after cursor" predicate matching each direction |
| Using `<` / `>` against NULL in cursors | Misses NULL group | Use null rank or separate NULL branch |
| Cursor is bare Base64 without scope/signature checks | Users tamper with keys or cross tenants | Sign/encrypt appropriately; verify filter/sort/scope/expiry |
| Reusing cursor when filters change | Pages span mismatched datasets | Bind cursor to filter and policy |
| Filtering permissions after LIMIT | Under-filled pages, leaks out-of-scope counts | Apply tenant/ACL WHERE before ORDER BY/LIMIT |
| One-to-many JOIN then LIMIT on joined rows | Single resource repeats, skewing page size | Paginate root resource IDs first |
| Creating indexes for every sort permutation | High storage/write overhead, hard to maintain | Pick common sorts, measure with EXPLAIN |
| Promising zero duplicates/skips from keyset under mutations | Overpromises beyond reality | State keyset limits; use snapshots when required |
| CDN sharing one cache key across all sorts/tenants | Wrong ordering or data leakage | Full cache keys; `no-store` for private data |

## 17. Pre-release checklist

- [ ] Defined **default sort** when clients omit the parameter.
- [ ] Documented multi-field syntax and ASC/DESC semantics.
- [ ] Added a **unique, immutable tie-breaker** at the end of every paginated ORDER BY.
- [ ] Enforced field allowlists, max key count, allowed directions, and **400** on invalid sort.
- [ ] Prevented clients from passing arbitrary SQL expressions, property paths, or sensitive fields.
- [ ] Published sorting behavior for **NULLs, strings, collations, enums, money, and timestamps** whenever sortable.
- [ ] Applied filter/tenant/ACL predicates before ORDER BY and LIMIT, including on count queries if present.
- [ ] Used offset pagination with awareness of **duplicates/skips under dataset changes**.
- [ ] Ensured keyset continuation predicates match **every key and direction** in ORDER BY.
- [ ] Versioned cursors with expiration, integrity protection, and binding to **sort/filter/principal or scope**.
- [ ] Handled potentially sensitive sort values in cursors per security policy; never treated signing as encryption.
- [ ] Implemented **snapshots/exports/watermarks** instead of bare cursors if business rules demand a fixed snapshot.
- [ ] Enforced max limit/page/offset; measured indexes with representative queries and load.
- [ ] Prevented JOINs/aggregations from duplicating a single resource across paginated items.
- [ ] Returned **200 with empty items** for valid collections matching zero rows.
- [ ] Published OpenAPI specs for filter/sort/pagination, error schemas, and `nextCursor` usage.
- [ ] Tested tie-breakers, NULLs/collations, multi-page traversal, tampered or cross-scope cursors, authorization, and caching.
- [ ] Monitored p95/p99, index usage, expensive queries, rate limits, and invalid sort/cursor rates.

### Reference standards

- **RFC 9110 — HTTP Semantics:** GET semantics and HTTP status codes. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- **RFC 3986 — Uniform Resource Identifier:** URI/query component syntax; the sort syntax here is an **API convention**. [RFC 3986](https://www.rfc-editor.org/rfc/rfc9110)
- **RFC 9457 — Problem Details for HTTP APIs:** consistent error bodies via **application/problem+json**. [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)
- **OpenAPI Specification 3.1:** describing query parameters, schemas, security, and responses. [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0)
- **SQL and Spring Data documentation for your target stack:** verify **NULL, collation, index, pageable, slice, and cursor** semantics for your specific database, driver, and version.

**Key takeaway:** deterministic ordering of a REST collection requires a **complete ORDER BY and a unique tie-breaker**, not merely putting one sort field in a URL. When data changes between requests, **deterministic sorting** and **pagination consistency** are two distinct problems: offset, cursor, and snapshot serve different needs. A strong contract makes both explicit, then guards them with allowlists, authorization, indexes, caching policies, and tests.
