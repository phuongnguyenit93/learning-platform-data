# Designing Bounded Filter Syntax and Field Allowlisting

> **Scope:** This lesson belongs to **INTEGRATION_API_REST**, chapter **Collection Queries**. Learners design filtering contracts for REST APIs based on resources and URIs, explicitly control allowed fields and operators, enforce bounds for predictable query costs, protect data authorization, and integrate pagination, sorting, caching, HTTP errors, OpenAPI, and testing. Examples use Java/Spring and a relational database; the same principles apply across technologies.

## 1. The problem: list endpoints easily turn into an uncontrolled query language

Suppose an order management application needs to display a list. Initially, the endpoint is simply:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

After a few versions, clients want to filter by status, date range, total amount, and order code. A quick but dangerous approach is accepting parameters like:

~~~text
GET /v1/orders?where=status='PAID' OR 1=1
GET /v1/orders?field=customer.email&operator=contains&value=@
GET /v1/orders?sql=SELECT * FROM orders
GET /v1/orders?sortBy=internal_cost&direction=desc
GET /v1/orders?filter=((((a OR b) OR c) OR d) ...)
~~~

The URIs above illustrate **anti-patterns, not APIs you should implement**. Even if the code uses prepared statements and prevents SQL injection, clients may still construct overly expensive queries, filter on confidential fields, reference tables the API never intended to expose, or turn the database schema into a public contract. Adding pagination alone does not fix the problem: a query that must scan millions of records before returning 20 items can still consume massive resources.

**Architectural question:** how do we provide enough filtering power for real client journeys without handing clients arbitrary control over query plans, data scope, and server cost?

The answer is a **bounded filter language**: a finite set of fields, operators compatible with each field, unambiguous semantics, complexity limits, and an execution layer that maps strictly to server-approved queries.

### 1.1. Learning outcomes

After this lesson, learners will be able to:

- Distinguish public filters from internal predicates, SQL columns, and resource access permissions.
- Design query parameter syntax that is readable, encodable, parseable, and consistently documented.
- Define a **field–operator allowlist**, data types, condition combination logic, and request rejection rules.
- Enforce limits on condition count, list size, string length, date range, and result count.
- Compile filters into queries with **parameterized values** without interpolating client-supplied fields or operators into SQL.
- Combine filtering with sorting, keyset pagination, caching, authorization, and rate limiting to protect stability.
- Write Java/Spring examples, OpenAPI definitions, and negative tests before publishing an endpoint.

## 2. Don't start with syntax: start with business questions

An order management feature might have these needs:

1. Customers want to view **their own** recent orders, filtered by `PAID` or `SHIPPED`.
2. Support staff want to search orders by **order code** and creation time, but only within assigned orders.
3. Finance staff want to view orders by **amount range** in a specific **currency**.
4. Operations teams want to analyze fraud, but data such as `fraudScore` must not be exposed via customer endpoints.

From those use cases, design filters for the `orders` resource rather than granting arbitrary access to `OrderEntity`. A field like `createdAt` can be a public attribute even if internal storage uses the column `created_on_utc` or spans multiple tables. Users do not need to know column names, joins, or indexes.

### 2.1. Three layers of responsibility

~~~mermaid
flowchart LR
    Client["Client\nGET /v1/orders?filter..."] --> Contract["Filter contract\nfield + operator + type + limits"]
    Contract --> Parser["Parser and validation\ntyped QuerySpec"]
    Parser --> Auth["Authorization constraints\nprincipal + tenant + scope"]
    Auth --> Builder["Query builder\nfixed field mapping"]
    Builder --> DB[("DB / search index")]
    DB --> Builder
    Builder --> Page["Projection + sort + cursor"]
    Page --> Client
    Internal["Column names, joins, indexes\ninternal details"] -.-> Builder
~~~

The **contract layer** defines what clients may ask. The **authorization layer** restricts which records a client is permitted to see. The **execution layer** determines how to run queries safely and efficiently on the current storage model. Never allow clients to bypass the authorization layer by adding a new filter.

### 2.2. Questions to answer before writing a parser

| Question | Why does it matter? |
|---|---|
| Which fields do users genuinely need to filter on? | Avoids exposing too many columns and expanding attack surface |
| For each field, do you need `eq`, `in`, `gte`, `lt`, or `prefix`? | Operators determine semantics, indexes, and cost |
| Are OR/NOT, nested groups, or cross-resource joins required? | Greater expressiveness makes parsing and cost limits harder |
| What are the data types and time zones? | Prevents time shifts, currency mismatches, and string-comparison bugs |
| Are there defaults when no conditions are sent? | Prevents accidental full-data scans |
| How should time/length/condition-count limits be enforced? | Blocks overly broad queries right at the API boundary |
| Is there per-tenant and per-resource authorization? | Filters are not a security mechanism |
| What happens if the list mutates while the client paginates? | Requires stable sorting and an appropriate cursor |
| Can the query path be cached? | Caches must respect authorization and key on the full filter |

## 3. Sample contract: a finite filter language for orders

In this lesson, we choose this query parameter convention:

~~~text
GET /v1/orders
    ?filter[createdAt][gte]=2026-11-01T00:00:00Z
    &filter[createdAt][lt]=2026-12-01T00:00:00Z
    &filter[status][in]=PAID,SHIPPED
    &filter[currency][eq]=VND
    &sort=-createdAt
    &limit=20
~~~

Line breaks above are for readability; an actual HTTP URI must be a single line, with special characters percent-encoded per URI rules. Square brackets in parameter names should be encoded on the wire, e.g., `filter%5Bstatus%5D%5Bin%5D`; HTTP libraries normally encode parameters properly.

### 3.1. Public grammar

Convention:

~~~text
filter-param = "filter[" field "][" operator "]=" value
field        = a field name in the public allowlist
operator     = an operator permitted specifically for that field
value        = a value matching the field/operator data type

GET /v1/orders?filter[field][operator]=value&...
~~~

This is an **application grammar** defined for the endpoint; HTTP does not mandate any universal standard requiring query parameters to look like `filter[...][...]`. Some systems use `status=PAID`, `status.in=PAID,SHIPPED`, OData, or RSQL; any choice requires the same principles around bounds, allowlisting, access control, and testing. Avoid accepting multiple equivalent syntaxes unnecessarily, as doing so multiplies representations and complicates canonicalization and caching.

The rules are intentionally **simple**:

- Every filter pair is combined with **AND**.
- Specifically, `in` means **OR among values of the same field**.
- Nested `OR` groups, `NOT`, functions, expressions, or dot-notation relationship traversal are not supported.
- Each field/operator pair may appear **only once** in a request.
- Operators and fields are statically defined; never infer an operator from the value's format.

For example, `status in (PAID, SHIPPED)` together with `createdAt >= from` and `createdAt < to` is logically equivalent to:

\[
(status = PAID \lor status = SHIPPED)
\land createdAt \ge from
\land createdAt < to
\]

Do not interpret different fields as OR. If clients need a complex OR language, evaluate the use case and cost separately rather than silently opening a general-purpose mini-SQL over the query string.

### 3.2. Version 1 field–operator allowlist

| Public field | Type | Allowed operators | Limits and semantics |
|---|---|---|---|
| `createdAt` | Date-time with offset | `gte`, `lt` | **Both required**; half-open interval `[from, to)`, max 90 days |
| `status` | Enum | `in` | Max 5 distinct values from `PENDING_PAYMENT`, `PAID`, `SHIPPED`, `CANCELLED` |
| `currency` | Enum | `eq` | Only `VND` or `USD` in this example; required if any monetary filter is present |
| `totalAmount` | Decimal | `gte`, `lt` | Non-negative; max 2 decimal places, value less than 1 billion in currency units |
| `orderCode` | Constrained string | `prefix` | 2 to 12 chars `A-Z`, `0-9`, hyphen; no wildcards accepted |

The following fields **are not in the allowlist**: client-supplied `customerId`, `tenantId`, `paymentToken`, `fraudScore`, `internalCost`, `sqlExpression`, `deletedAt`, any `customer.email` relation, or any unlisted field. This does not assert they do not exist internally; the API simply decides **not to allow filtering on them at this endpoint**.

In a real API, you can define role-specific allowlists or separate admin endpoints. For example, support staff may filter by order code and timestamp, while the payments team has a separate protected transaction-query endpoint. Do not expose every field to every principal just to reuse one repository.

### 3.3. Guardrail thresholds for the example

| Threshold type | Sample value | Reason |
|---|---:|---|
| Number of `filter[...][...]` conditions | Max 8 | Limits predicate count and parser/query cost |
| Total query parameters | Max 12 | Prevents turning the URI into an unbounded query bundle |
| Values in `status in` | 1–5 | Prevents huge IN lists |
| `createdAt` span | `0 < duration <= 90 days` | Bounds the volume of scannable data |
| `orderCode prefix` | 2–12 characters | Protects index selectivity |
| `limit` | 1–100, default 20 | Prevents returning too many records |
| `sort` | `-createdAt` default, or `createdAt` | Supports only a field with a clear query plan |
| `cursor` | Opaque string, bounded length/age | Avoids deep offsets and prevents scope tampering |
| URI size and query timeout | Per measured gateway/app/DB budgets | Prevents oversized payloads and long-running queries |

**These numbers are illustrative parameters**, not industry-wide REST standards. Choose thresholds using real metrics: orders-per-tenant distribution, index selectivity, SLAs, DB capacity, peak traffic, and query budgets. Document limits in OpenAPI and error messages so clients can adjust accordingly.

In this example, **sending both time bounds is mandatory**; there is no "query all orders across all years" via the list endpoint. To inspect history beyond 90 days, clients split requests into valid windows or use a dedicated asynchronous export endpoint. This illustrates a scope constraint, not a rule every product must enforce.

## 4. Data types, units, and exact bounds

### 4.1. Half-open time intervals

Use:

~~~text
filter[createdAt][gte]=2026-11-01T00:00:00Z
filter[createdAt][lt]=2026-12-01T00:00:00Z
~~~

The predicate is `createdAt >= 2026-11-01T00:00:00Z` **and** `createdAt < 2026-12-01T00:00:00Z`. The `[from, to)` interval avoids having to construct a "23:59:59.999" timestamp tied to database precision. Two consecutive intervals `[A, B)` and `[B, C)` never overlap at boundary B.

Require date-times to include an offset, e.g., `2026-11-01T07:00:00+07:00` or `2026-11-01T00:00:00Z`; the server converts to `Instant` before querying. Never guess a time zone from IP address or server time zone. If a UI accepts local dates, the client converts them into two boundary instants according to the agreed business time zone, paying special attention to DST regions.

Constraints:

- Neither bound may be missing.
- `from < to`.
- The span does not exceed the published 90-day cap.
- Timestamps must parse as ISO 8601 with offset and fall within the supported time range.
- Do not accept arbitrary epoch numbers on the same field if the API only specifies ISO strings.

### 4.2. Enums, multi-part values, and commas

Value:

~~~text
filter[status][in]=PAID,SHIPPED
~~~

Defined as a **comma-separated enum list** with at most five distinct tokens. Because enum tokens are specified to contain no commas, the parser does not need complex escaping. If an API filters string values that may contain commas, do not blindly reuse this rule; choose a representation with clear escaping or repeated parameters.

Rejected cases: `PAID,`, `,PAID`, `PAID,,SHIPPED`, `PAID,PAID`, `PAID,UNKNOWN`, and more than five items. Enum matching is **case-sensitive** in this version; do not silently trim whitespace or auto-correct spelling unless the contract specifies normalization rules.

### 4.3. Money must carry a currency unit

`totalAmount` is only meaningful within a single currency. Therefore, if `filter[totalAmount][gte]` or `filter[totalAmount][lt]` is present, the API requires `filter[currency][eq]`.

~~~text
filter[currency][eq]=VND
filter[totalAmount][gte]=100000
filter[totalAmount][lt]=500000
~~~

Do not compare 100,000 VND against 100,000 USD merely because they share a decimal column. The parser accepts finite, non-negative decimals with at most two fractional digits; never use `double` for money. When a product uses integer minor units, the contract and parsing logic will differ. If both amount bounds are supplied, validate `gte < lt`.

### 4.4. Prefix on order code, not arbitrary search

`filter[orderCode][prefix]=ORD-2026` means "starts with the given string", distinct from `contains` or full-text search. Allowing `%`, `_`, or regex patterns from clients can alter behavior and trigger expensive queries.

Character restrictions, minimum length, and mapping to an index enable prefix scans. If the system needs free-text content search, build a bounded search capability with an appropriate index instead of opening `LIKE '%anything%'` on a large table.

## 5. URI and encoding: contract syntax is not arbitrary string concatenation

Readable sample URI:

~~~text
/v1/orders?filter[createdAt][gte]=2026-11-01T00:00:00Z&filter[createdAt][lt]=2026-12-01T00:00:00Z&filter[status][in]=PAID,SHIPPED&sort=-createdAt&limit=20
~~~

Over HTTP, clients encode query names and values with a proper encoder. The example may look like:

~~~http
GET /v1/orders?filter%5BcreatedAt%5D%5Bgte%5D=2026-11-01T00%3A00%3A00Z&filter%5BcreatedAt%5D%5Blt%5D=2026-12-01T00%3A00%3A00Z&filter%5Bstatus%5D%5Bin%5D=PAID%2CSHIPPED&sort=-createdAt&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

A `curl` example for cleaner encoding control:

~~~bash
curl --get "https://api.example.test/v1/orders" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  --data-urlencode "filter[createdAt][gte]=2026-11-01T00:00:00Z" \
  --data-urlencode "filter[createdAt][lt]=2026-12-01T00:00:00Z" \
  --data-urlencode "filter[status][in]=PAID,SHIPPED" \
  --data-urlencode "sort=-createdAt" \
  --data-urlencode "limit=20"
~~~

HTTP servers/frameworks typically decode query parameters once before controllers receive them. The parser should inspect **names after standard single-pass decoding**; never repeatedly decode in a loop, as `%255B` could become `%5B` and then `[`, bypassing validation.

### 5.1. Policy for repeated or unknown parameters

These requests need deterministic handling:

~~~text
?filter[status][in]=PAID&filter[status][in]=CANCELLED
?filter[createdAt][gt]=2026-11-01T00:00:00Z
?filter[customer.email][contains]=@example.test
?filter[status][in]=PAID&unusedParam=anything
?sort=-createdAt&sort=createdAt
~~~

In our example contract, **all of these are rejected with 400** due to duplicates, unsupported operators, non-allowlisted fields, or unpublished query parameters. Do not call `getFirst()` and silently drop duplicate values, because proxies, frameworks, and caches may resolve duplicates differently, causing unpredictable bugs.

Some APIs choose to ignore unknown parameters for backward compatibility; that is an acceptable choice if risks are assessed, but **never** accidentally ignore a filter the client believes was applied. For endpoints with security limits and sensitive data, failing fast is usually clearer.

### 5.2. Canonicalization and stability

Two URIs with different parameter orders can have the same logical semantics, yet standard HTTP caches treat them as distinct URL keys without canonicalization. You can normalize queries **on the server** by ordering fields/operators, enum values, and timestamp formats, then use that canonical form for fingerprints, analytics, and cursors. Never distort client-sent semantics, and never auto-normalize forms rejected by the contract.

Do not treat normalization as an injection defense. Even when input matches the grammar, allowlisting and parameterization are still required during query compilation.

## 6. Allowlists must govern field–operator pairs, not just field names

Allowing `createdAt` does not mean allowing every operator on it. Prefix matching on a timestamp or `contains` on currency makes no sense. Design a fixed registry:

~~~text
createdAt  -> gte, lt
status     -> in
currency   -> eq
totalAmount-> gte, lt
orderCode  -> prefix
~~~

Any pair outside the registry is rejected before querying. There is no need to build a generic expression engine supporting client-chosen operators.

### 6.1. Limiting complexity across multiple dimensions

A request with valid fields and operators can still be dangerous if it:

- Combines too many conditions, causing complex query plans or too many bind parameters.
- Passes tens of thousands of items in an `IN` list.
- Spans multiple years in a date range, forcing large data scans.
- Uses a single-character prefix filter or starts with a wildcard.
- Sorts on an unindexed column and requests `offset=10000000`.
- Joins across multiple collections, multiplying rows and destabilizing pagination.
- Sends thousands of distinct filter combinations per minute, defeating caches.

Therefore, **syntax limits, value limits, and execution resource limits** must work together. `limit=20` does not bound the cost of the `WHERE`/`ORDER BY` evaluation.

### 6.2. When advanced queries are truly needed

If business teams need nested OR groups, aggregations, regex, arbitrary field selection, full-text search, or cross-resource joins, consider:

- Defining **named query patterns** such as `/orders/search-by-code` or dedicated reporting endpoints with bounded request schemas.
- Using asynchronous search/report job resources: `POST /report-jobs`, `202 Accepted`, `Location` pointing to a status monitor, with quota limits.
- Using a dedicated search engine when true full-text search is required, while enforcing document-level permissions and consistency rules.
- Exposing advanced filtering to admin teams via a separate API and quota, using an **AST parser**, depth/node caps, forbidden functions, and a query cost budget.

Do not bloat the grammar of a general-purpose list endpoint for one specialized admin use case. Access rights and load profiles of the two groups differ significantly.

## 7. Data authorization must never come from client filters

A critical bug:

~~~text
GET /v1/orders?filter[customerId][eq]=user_123
~~~

If the server treats `customerId` from the query as the sole filter selecting orders, a caller can change it to `user_456` and read unauthorized data. This is **Broken Object Level Authorization (BOLA)** or cross-tenant data exposure. Users **must not** pick the tenant or owner that the server trusts for access control.

### 7.1. Attaching authorization predicates from a trusted identity

Suppose a request authenticates principal `user_123` belonging to tenant `t_7`. The server enforces mandatory predicates **outside the query filter**:

~~~sql
SELECT o.public_id, o.status, o.currency, o.total_amount, o.created_at
FROM orders o
WHERE o.tenant_id = :tenant_from_auth
  AND o.owner_id = :user_from_auth
  AND o.created_at >= :from
  AND o.created_at < :to
  AND o.status IN (:allowed_statuses)
ORDER BY o.created_at DESC, o.public_id DESC
LIMIT :page_size_plus_one;
~~~

This SQL is **illustrative**, not a complete query for all cases. The status predicate is only added when the client actually sends a status filter; `IN (:allowed_statuses)` requires binding a collection via your ORM/driver. For other roles, policy scopes may be richer, but they always derive from **verified permissions**, never from a client-declared `tenantId` parameter.

### 7.2. Field-level and row-level authorization are separate concerns

- **Field allowlist** controls which fields can be queried. For example, filtering on `fraudScore` is forbidden even if the response omits it.
- **Row-level scope** controls which records are visible. For example, users see only their own orders.
- **Projection allowlist** controls which fields appear in JSON.

A client can filter on a field they **cannot read** and still infer its value via "result present / empty". Hiding a field from the response JSON **is not enough**; filterability must also be treated as information access. For example, prohibit filtering by `internalRiskScore` even when JSON omits the risk score.

If the filter registry varies by role, enforce permissions before disclosing the allowed field list. For field/operator pairs unavailable to a principal, return a generic `400 INVALID_FILTER` rather than confirming an internal field exists. If the caller lacks collection access, return `403` or the configured policy response before running any query.

### 7.3. Never let filters or sorts override default policies

Mandatory predicates such as `tenant_id`, `owner_id`, `soft_deleted = false`, allowed data regions, or data classification rules must be attached by the server to **every query**, including cursor queries and count queries.

Never allow query strings to pass:

~~~text
?includeDeleted=true
?allTenants=true
?bypassPermission=true
?filter[ownerId][eq]=another_user
~~~

unless specifically designed, strictly authorized, and documented in the contract. Dynamic predicate concatenation with OR branches easily drops tenant constraints by accident; use explicit logical grouping when building queries.

## 8. Sorting and pagination also require allowlists

Bounded filters paired with `sort=internalCost` or `sort=customer.passwordHash` are still an architectural flaw. In our example, publish only:

~~~text
sort=-createdAt  # newest first, default
sort=createdAt   # oldest first
~~~

The server appends a **stable tie-breaker key** (e.g., `publicId`) to establish a total order:

~~~sql
ORDER BY created_at DESC, public_id DESC
~~~

When two orders share the same `created_at`, `public_id` breaks the tie. If clients sort only by a non-unique timestamp, results may duplicate or skip items during pagination.

### 8.1. Offset and cursor

| Mechanism | Example | Pros | Limitations |
|---|---|---|---|
| Offset/limit | `?offset=1000&limit=20` | Simple for small datasets | Deep pages can be expensive; inserts/deletes can skip or duplicate items |
| Keyset/cursor | `?cursor=opaque...&limit=20` | Better for large sets under stable sort | Cursor must carry filter/sort context and expire |

With descending sort by `createdAt` and `publicId`, the next page can be queried via:

~~~sql
AND (
  o.created_at < :last_created_at
  OR (o.created_at = :last_created_at AND o.public_id < :last_public_id)
)
ORDER BY o.created_at DESC, o.public_id DESC
LIMIT :limit_plus_one;
~~~

This pattern assumes `createdAt` and `publicId` are immutable after creation and the database ID comparison has a deterministic order. For ascending sort, flip the comparison operators. If sorting on a mutable field, cursor stability requires deeper analysis.

### 8.2. Cursors must be bound to filters

A cursor is part of the search contract, not an arbitrary string for clients to edit. A logical payload might contain:

~~~json
{
  "version": 1,
  "lastCreatedAt": "2026-11-15T12:30:00Z",
  "lastPublicId": "ord_916",
  "sort": "-createdAt",
  "normalizedFilterHash": "sha256-of-canonical-filter",
  "scopeHash": "hash-of-authorized-tenant-and-principal",
  "expiresAt": "2026-11-18T10:00:00Z"
}
~~~

This is a **logical model prior to cursor encoding**, not advice to return raw JSON to clients. Public cursors should be opaque, signed/MACed or tamper-protected by design, and validated for version, expiration, sort, filter, and access scope before use. Never mistake Base64 for encryption or signing. Do not place secret tokens or personal data inside unencrypted cursors.

When a client changes filters while reusing an old cursor, the API **rejects** it instead of mixing results from a different query. Return a contract error such as `400 INVALID_CURSOR` so the client restarts the query.

**Note on mutating data:** Keyset pagination mitigates deep-offset problems, but does not guarantee a strict snapshot when rows are inserted, deleted, or updated during traversal. If exporting an entire set at a single point in time is required, use a snapshot/transaction or a dedicated export job.

### 8.3. Collection response with nextCursor

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {
      "id": "ord_916",
      "status": "PAID",
      "currency": "VND",
      "totalAmount": "250000",
      "createdAt": "2026-11-15T12:30:00Z"
    }
  ],
  "page": {
    "limit": 20,
    "nextCursor": "eyJ2Ijo...opaque...",
    "hasMore": true
  }
}
~~~

`hasMore` can be determined by querying up to `limit + 1` records. Never load all records and slice in memory for pagination. Do not compute `totalCount` by default if counting on large sets is expensive or risks leaking record counts outside the caller's scope; provide counts only when needed and affordable.

## 9. Preventing SQL injection isn't enough: prevent query capability abuse

Distinguish two problems:

1. **SQL injection:** input values are interpolated into SQL strings and alter query syntax.
2. **Query capability abuse:** clients use valid syntax but are granted overly broad filtering, sorting, joining, or scanning power, causing data exposure or DB overload.

Using prepared statements, bind parameters, and ORMs is essential to protect **values**. However, field names, operators, sort columns, and sort directions normally **cannot be bound as SQL values**; they must go through fixed server-chosen mappings.

### 9.1. Dangerous SQL example

~~~java
// ANTI-PATTERN: do not use in production.
String sql = "SELECT * FROM orders WHERE " +
             request.getParameter("where") +
             " ORDER BY " + request.getParameter("sort");
~~~

Even if you parameterize `value` while concatenating `field` and `operator` directly, clients can still touch unapproved columns. Do not treat `replace("'", "")` or blacklisting a few SQL keywords as adequate protection.

### 9.2. Compiling from a fixed registry

A safer model:

~~~text
HTTP decoded parameter
    -> strict parser
    -> allowlisted field/operator
    -> typed value + bounded QuerySpec
    -> authorized scope from principal
    -> static mapping to expression/predicate
    -> parameterized values
    -> bounded result page
~~~

Mapping example:

~~~text
Public field       Internal query mapping
------------------------------------------
createdAt           orders.created_at_utc
status              orders.lifecycle_status
currency            orders.currency_code
totalAmount         orders.gross_amount
orderCode           orders.public_order_code
~~~

This mapping belongs to the backend and can change when the database is refactored. It should never be formed by a blind rule that "query field == entity property name" for every field.

### 9.3. Prefix search and special characters

If using SQL `LIKE` for prefix matching, parameters containing `%` or `_` act as SQL wildcards. In our sample contract, `orderCode` accepts only `A-Z`, `0-9`, and `-`, so those two characters never pass validation. If other characters are allowed later, escape wildcards and the escape character properly for your DB dialect:

~~~sql
WHERE o.order_code LIKE :escaped_prefix_pattern ESCAPE '\'
~~~

In SQL patterns, escaping behavior must be verified against the specific dialect. Parameterization prevents altering **SQL syntax**, whereas escaping here controls **LIKE semantics**. Prefix scans only benefit if indexes and collations match; do not assume every DB uses an index for `LIKE 'ABC%'`.

## 10. Designing the parsing/validation layer in Java/Spring

Spring MVC can receive decoded query strings as `MultiValueMap<String, String>`. Avoid using only `@RequestParam Map<String,String>` if you want to detect duplicates, since a single-value map drops information when a client sends a parameter twice.

### 10.1. Internal typed model after parsing

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Set;

enum OrderStatus {
    PENDING_PAYMENT, PAID, SHIPPED, CANCELLED
}

enum SupportedCurrency {
    VND, USD
}

record OrderFilters(
    Instant createdFrom,
    Instant createdBefore,
    Set<OrderStatus> statuses,
    SupportedCurrency currency,
    BigDecimal minAmount,
    BigDecimal beforeAmount,
    String orderCodePrefix
) {}

record OrderQuerySpec(
    OrderFilters filters,
    boolean newestFirst,
    int limit,
    String cursor
) {}
~~~

`OrderQuerySpec` is the contract between the API layer and the query service; it is **strongly typed** and holds no client-supplied SQL strings. Use `BigDecimal` for money, `Instant` for timestamps, and enums for statuses and currencies. Note that `Set` drops ordering and deduplicates; **detect duplicate values before constructing the Set**.

### 10.2. Registry and query parameter names

~~~java
import java.util.Set;
import java.util.regex.Pattern;

final class OrderFilterContract {
    static final Set<String> FILTER_KEYS = Set.of(
        "filter[createdAt][gte]",
        "filter[createdAt][lt]",
        "filter[status][in]",
        "filter[currency][eq]",
        "filter[totalAmount][gte]",
        "filter[totalAmount][lt]",
        "filter[orderCode][prefix]"
    );
    static final Set<String> CONTROL_KEYS =
        Set.of("sort", "limit", "cursor");

    static final Pattern PREFIX =
        Pattern.compile("[A-Z0-9-]{2,12}");

    private OrderFilterContract() {}

    static boolean isKnown(String key) {
        return FILTER_KEYS.contains(key) || CONTROL_KEYS.contains(key);
    }
}
~~~

In systems with multiple collections, registries should be explicitly scoped per endpoint/role; never create a single global `FilterRegistry` allowing all resources to share all fields just because names collide. Internal mappings can be safely reused, but public allowlists must be owned by each resource.

### 10.3. Strict parsing and clear errors

Core parser example using `MultiValueMap` to reject unknown/duplicate parameters and enforce bounds. Helpers are separated for clarity; errors map to `400 Bad Request` at the HTTP layer.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.util.MultiValueMap;

final class OrderQueryParser {
    OrderQuerySpec parse(MultiValueMap<String, String> params) {
        if (params.size() > 12) {
            throw bad("TOO_MANY_PARAMETERS");
        }
        long filterCount = params.keySet().stream()
            .filter(k -> k.startsWith("filter["))
            .count();
        if (filterCount > 8) {
            throw bad("TOO_MANY_FILTERS");
        }

        for (var entry : params.entrySet()) {
            String key = entry.getKey();
            List<String> values = entry.getValue();
            if (!OrderFilterContract.isKnown(key)) {
                throw bad("UNKNOWN_QUERY_PARAMETER");
            }
            if (values == null || values.size() != 1
                    || values.get(0) == null
                    || values.get(0).isBlank()) {
                throw bad("DUPLICATE_OR_EMPTY_PARAMETER");
            }
        }

        Instant from = instant(required(params, "filter[createdAt][gte]"));
        Instant before = instant(required(params, "filter[createdAt][lt]"));
        Duration range = Duration.between(from, before);
        if (range.isZero() || range.isNegative()
                || range.compareTo(Duration.ofDays(90)) > 0) {
            throw bad("DATE_RANGE_OUT_OF_BOUNDS");
        }

        Set<OrderStatus> statuses = parseStatuses(
            optional(params, "filter[status][in]"));
        SupportedCurrency currency = parseCurrency(
            optional(params, "filter[currency][eq]"));
        BigDecimal minAmount = decimal(
            optional(params, "filter[totalAmount][gte]"));
        BigDecimal beforeAmount = decimal(
            optional(params, "filter[totalAmount][lt]"));
        if ((minAmount != null || beforeAmount != null)
                && currency == null) {
            throw bad("CURRENCY_REQUIRED_FOR_AMOUNT");
        }
        if (minAmount != null && beforeAmount != null
                && minAmount.compareTo(beforeAmount) >= 0) {
            throw bad("INVALID_AMOUNT_RANGE");
        }

        String prefix = optional(params, "filter[orderCode][prefix]");
        if (prefix != null
                && !OrderFilterContract.PREFIX.matcher(prefix).matches()) {
            throw bad("INVALID_ORDER_CODE_PREFIX");
        }

        String sort = optional(params, "sort");
        if (sort == null) sort = "-createdAt";
        if (!sort.equals("-createdAt") && !sort.equals("createdAt")) {
            throw bad("UNSUPPORTED_SORT");
        }

        String pageSize = optional(params, "limit");
        int limit = parseLimit(pageSize == null ? "20" : pageSize);
        String cursor = optional(params, "cursor");
        if (cursor != null && cursor.length() > 2048) {
            throw bad("CURSOR_TOO_LONG");
        }
        // Query service must verify cursor signature, expiry, filter hash,
        // sort, and authorization scope before querying.
        return new OrderQuerySpec(
            new OrderFilters(from, before, statuses, currency,
                             minAmount, beforeAmount, prefix),
            sort.equals("-createdAt"), limit, cursor);
    }

    private static String required(
            MultiValueMap<String, String> p, String key) {
        String v = p.getFirst(key);
        if (v == null) throw bad("MISSING_REQUIRED_FILTER");
        return v;
    }

    private static String optional(
            MultiValueMap<String, String> p, String key) {
        return p.getFirst(key);
    }

    private static Instant instant(String v) {
        try {
            return OffsetDateTime.parse(v).toInstant();
        } catch (DateTimeParseException ex) {
            throw bad("INVALID_DATETIME");
        }
    }

    private static Set<OrderStatus> parseStatuses(String v) {
        if (v == null) return Set.of();
        String[] parts = v.split(",", -1);
        if (parts.length == 0 || parts.length > 5) {
            throw bad("INVALID_STATUS_LIST");
        }
        Set<OrderStatus> result = new HashSet<>();
        try {
            for (String part : parts) {
                if (!part.equals(part.strip()) || part.isEmpty()
                        || !result.add(OrderStatus.valueOf(part))) {
                    throw bad("INVALID_OR_DUPLICATE_STATUS");
                }
            }
        } catch (IllegalArgumentException ex) {
            throw bad("INVALID_OR_DUPLICATE_STATUS");
        }
        return Set.copyOf(result);
    }

    private static SupportedCurrency parseCurrency(String v) {
        if (v == null) return null;
        try {
            return SupportedCurrency.valueOf(v);
        } catch (IllegalArgumentException ex) {
            throw bad("UNSUPPORTED_CURRENCY");
        }
    }

    private static BigDecimal decimal(String v) {
        if (v == null) return null;
        // Accept only published decimal syntax: no exponent,
        // negative sign, whitespace, or leading zeros on integer part.
        if (!v.matches("(0|[1-9][0-9]{0,8})(\\.[0-9]{1,2})?")) {
            throw bad("INVALID_DECIMAL");
        }
        try {
            BigDecimal n = new BigDecimal(v);
            if (n.signum() < 0 || n.scale() > 2
                    || n.compareTo(new BigDecimal("1000000000")) >= 0) {
                throw bad("AMOUNT_OUT_OF_BOUNDS");
            }
            return n;
        } catch (NumberFormatException ex) {
            throw bad("INVALID_DECIMAL");
        }
    }

    private static int parseLimit(String v) {
        try {
            // Accept only decimal digits, no +, -, or whitespace.
            if (!v.matches("[0-9]{1,3}")) throw bad("INVALID_LIMIT");
            int n = Integer.parseInt(v);
            if (n < 1 || n > 100) throw bad("LIMIT_OUT_OF_BOUNDS");
            return n;
        } catch (NumberFormatException ex) {
            throw bad("INVALID_LIMIT");
        }
    }

    private static IllegalArgumentException bad(String code) {
        return new IllegalArgumentException(code);
    }
}
~~~

This snippet is a **core parser illustration**, not a complete production library. You must add URL size limits at the gateway/container, safe logging, error mapping, query timeout/cost caps, and thorough tests. The parsed enum list is placed into a `Set` to remove order dependence when building queries; the parser already rejects duplicate elements before adding to the set.

**Important detail:** In this sample, `params.size()` counts **distinct parameter names**. Since each key is permitted only a single value, that number also bounds the total parameter count. If your framework or proxy merges query parameters differently, test repeated parameters and enforce raw URL limits before reaching the controller.

### 10.4. Controller using query spec, keeping SQL out of requests

~~~java
import java.security.Principal;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/v1/orders")
class OrderListController {
    private final OrderQueryParser parser = new OrderQueryParser();
    private final OrderQueryService service;

    OrderListController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    ResponseEntity<OrderPageResponse> list(
            @RequestParam MultiValueMap<String, String> params,
            Principal principal) {
        // Principal is trustworthy only when authentication is configured.
        OrderQuerySpec spec = parser.parse(params);
        OrderPageResponse page = service.findVisibleOrders(
            principal.getName(), spec);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(page);
    }
}

interface OrderQueryService {
    OrderPageResponse findVisibleOrders(
        String authenticatedPrincipal, OrderQuerySpec query);
}

record OrderSummary(
    String id, String status, String currency,
    String totalAmount, java.time.Instant createdAt
) {}

record PageInfo(int limit, String nextCursor, boolean hasMore) {}
record OrderPageResponse(
    java.util.List<OrderSummary> data, PageInfo page
) {}
~~~

The controller does not accept `ownerId` or `tenantId` from the query string. `OrderQueryService` must resolve scope from the authenticated identity, potentially combining role-based and record-level policies. Do not assume `principal.getName()` carries full tenant semantics in complex permission models: the service should read verified tenant/claims directly from the security context. The parser can be extracted as a Spring bean for easier testing.

### 10.5. Compiling queries via fixed mappings

Principle illustrated with JPA Criteria API. The fields inside `root.get(...)` are **backend-controlled literals**, never taken from raw query parameters:

~~~java
// Example building core predicates, not a complete repository.
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<OrderEntity> cq =
    cb.createQuery(OrderEntity.class);
Root<OrderEntity> root = cq.from(OrderEntity.class);

OrderFilters f = spec.filters();
List<Predicate> predicates = new ArrayList<>();

// Mandatory scope from security layer, never from client filters.
predicates.add(cb.equal(root.get("tenantId"), scope.tenantId()));
predicates.add(cb.equal(root.get("ownerId"), scope.ownerId()));
predicates.add(cb.isFalse(root.get("deleted")));

predicates.add(cb.greaterThanOrEqualTo(
    root.<Instant>get("createdAtUtc"), f.createdFrom()));
predicates.add(cb.lessThan(
    root.<Instant>get("createdAtUtc"), f.createdBefore()));

if (!f.statuses().isEmpty()) {
    predicates.add(root.get("lifecycleStatus").in(f.statuses()));
}
if (f.currency() != null) {
    predicates.add(cb.equal(root.get("currencyCode"), f.currency()));
}
if (f.minAmount() != null) {
    predicates.add(cb.greaterThanOrEqualTo(
        root.<BigDecimal>get("grossAmount"), f.minAmount()));
}
if (f.beforeAmount() != null) {
    predicates.add(cb.lessThan(
        root.<BigDecimal>get("grossAmount"), f.beforeAmount()));
}
if (f.orderCodePrefix() != null) {
    predicates.add(cb.like(
        root.get("publicOrderCode"),
        f.orderCodePrefix() + "%"));
}

// Decode/verify cursor then append keyset predicate.
// Use fixed mappings and matching direction, never raw SQL.
cq.where(cb.and(predicates.toArray(Predicate[]::new)));
cq.orderBy(spec.newestFirst()
    ? List.of(cb.desc(root.get("createdAtUtc")),
              cb.desc(root.get("publicId")))
    : List.of(cb.asc(root.get("createdAtUtc")),
              cb.asc(root.get("publicId"))));
~~~

Here, `root.get("...")` uses **Java persistence attribute names chosen by the developer**, not client-sent field names. A production implementation must handle cursors, select projections instead of fetching wide entities, cap rows at `limit+1`, enforce accurate tenant scoping, and guard data types. `OrderStatus`/`SupportedCurrency` enums should be mapped to persistence types if they differ. For multi-tenant admin APIs, the scope predicate may be richer than two equality checks, yet must never be omitted.

If switching to JdbcTemplate, jOOQ, Querydsl, or native SQL, the principle stays identical: **field names, operators, and ORDER BY come from a static registry; values come from bind parameters**. Manual SQL escaping never replaces separating these two sources.

## 11. Controlling execution cost: a valid parse does not mean a cheap query

A validated filter can still be slow due to skewed data distributions, missing or mismatched indexes, stale DB statistics, accounts with huge order counts, or resource contention with other workloads. **Syntax bounds** are the first line of defense; **operational limits** are the next.

### 11.1. Which costs need measurement?

| Cost source | Example | Possible control |
|---|---|---|
| Data scanning | 90-day range for a tenant with millions of orders | Indexes on tenant/scope/time; narrower date windows, cold storage |
| Sorting | Sorting on an unindexed column across many rows | Allowlist sort; index-aligned order, appropriate limits |
| Joins | Filtering across many-to-many relations | Disallow arbitrary relationship traversal; use dedicated queries |
| Bandwidth/serialization | Response embeds all line-item details | Minimal projections, pagination, separate detail endpoints |
| Counting | `COUNT(*)` on large sets with multiple predicates | Omit count by default; support only when proven cheap |
| DB connections/CPU | Diverse filter storms from bots or scripts | Quotas, isolated pools, concurrency limits, timeouts |
| Cache fragmentation | Thousands of distinct filter URIs | Canonicalization, appropriate TTLs, never shared-cache sensitive data |
| Deep pagination | Very large offsets | Cursor/keyset pagination, expiring tokens |

### 11.2. Indexes must match real queries

In our example, a common query is:

~~~sql
WHERE tenant_id = :tenant
  AND owner_id = :user
  AND created_at >= :from
  AND created_at < :to
ORDER BY created_at DESC, public_id DESC
LIMIT :limit_plus_one
~~~

A candidate index depending on the DBMS:

~~~sql
CREATE INDEX idx_orders_owner_time_id
ON orders (tenant_id, owner_id, created_at DESC, public_id DESC);
~~~

Do not conclude this index is optimal for every query. Adding `status`/`currency` filters or a `totalAmount` range can alter the actual execution plan depending on selectivity, cardinality, scope predicates, and index usability. Use your DB's query-plan analysis tools on representative data; measure scanned rows, p95/p99 latency, memory, I/O, and side effects on other queries. Avoid creating dozens of indexes for every filter combination since indexes carry storage and write costs.

### 11.3. Query timeouts and abuse-prevention layers

Useful defensive layers:

1. **Gateway:** limit URI length, connections, and request rates; block oversized requests before they reach the app.
2. **Parser:** reject out-of-contract fields, operators, condition counts, data types, or date ranges.
3. **Authorization:** enforce tenant/owner scopes and restrict sensitive fields.
4. **Query execution:** cap row counts, execution time, and resource budgets via DB/driver mechanisms; ensure queries cancel cleanly when thresholds are exceeded.
5. **Observability:** group queries by **template/canonical shape**; never log raw personal data from filter strings.
6. **Product decision:** route heavy queries to background export/report jobs with quotas instead of silently raising collection endpoint limits.

Time limits must align across HTTP request timeouts, DB statement timeouts, connection timeouts, and retry policies. If an HTTP client times out while the query continues running on the DB, load can pile up. Verify query cancellation and circuit breaking under backend overload.

### 11.4. Balancing flexibility and control

An API accepting arbitrary SQL expressions feels "flexible" to its first consumer, yet carries severe security and operational costs. Conversely, too few filters force clients to download hundreds of pages and filter on the frontend—raising bandwidth, latency, and risk by exposing unneeded records. The goal is **a small filter set sufficient for real user journeys**, backed by usage telemetry and a controlled evolution path.

## 12. OpenAPI: publishing every permitted parameter explicitly

OpenAPI lets clients and SDKs know what an endpoint supports instead of guessing DB column names or probing syntaxes. With bracket syntax, the clearest approach is declaring **each parameter with its full name**, rather than an arbitrary free-form object of unknown fields.

Condensed OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Collection API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: List visible orders with bounded filters
      description: |
        Filters are combined using AND.
        status[in] applies OR across enum values.
        createdAt[gte] and createdAt[lt] are both required,
        forming a half-open interval of at most 90 days.
        Unknown or duplicated query parameters are rejected.
      security:
        - bearerAuth: []
      parameters:
        - name: filter[createdAt][gte]
          in: query
          required: true
          description: Inclusive start timestamp with timezone offset
          schema:
            type: string
            format: date-time
        - name: filter[createdAt][lt]
          in: query
          required: true
          description: Exclusive end timestamp, max 90 days span
          schema:
            type: string
            format: date-time
        - name: filter[status][in]
          in: query
          required: false
          description: |
            Single comma-separated enum string, up to 5 unique values;
            e.g., PAID,SHIPPED.
            Do not repeat the same query key as an array.
          schema:
            type: string
        - name: filter[currency][eq]
          in: query
          required: false
          schema:
            type: string
            enum: [VND, USD]
        - name: filter[totalAmount][gte]
          in: query
          required: false
          description: Non-negative decimal, max two decimal places
          schema:
            type: string
        - name: filter[totalAmount][lt]
          in: query
          required: false
          schema:
            type: string
        - name: filter[orderCode][prefix]
          in: query
          required: false
          schema:
            type: string
            pattern: '^[A-Z0-9-]{2,12}$'
        - name: sort
          in: query
          schema:
            type: string
            enum: ['-createdAt', 'createdAt']
            default: '-createdAt'
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          description: Opaque cursor from previous response, same filter/sort
          schema:
            type: string
            maxLength: 2048
      responses:
        '200':
          description: Filtered list of orders within authorized scope
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Invalid filter, sort, limit, or cursor
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401':
          description: Missing or invalid authentication
        '403':
          description: Not authorized to access collection
        '414':
          description: URI exceeds accepted length limit
        '429':
          description: Query rate limit exceeded
        '503':
          description: Service temporarily unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderPage:
      type: object
      required: [data, page]
      properties:
        data:
          type: array
          items:
            $ref: '#/components/schemas/OrderSummary'
        page:
          type: object
          required: [limit, hasMore]
          properties:
            limit: {type: integer}
            hasMore: {type: boolean}
            nextCursor:
              type: [string, 'null']
    OrderSummary:
      type: object
      required: [id, status, currency, totalAmount, createdAt]
      properties:
        id: {type: string}
        status: {type: string}
        currency: {type: string}
        totalAmount: {type: string}
        createdAt: {type: string, format: date-time}
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
~~~

The URIs, bounds, and enums here belong to the example contract. **OpenAPI by itself does not enforce** rejection of unknown query parameters, duplicates, or cross-parameter constraints like "amount requires currency". Runtime parsers and contract tests must verify they are actually enforced. OpenAPI 3.1 supports JSON Schema for individual schemas, while cross-parameter query constraints require explicit prose descriptions and dedicated tests.

For `filter[status][in]`, the schema intentionally defines **a single string**, rather than declaring an array that code generators might serialize as repeated parameters or another style. If you prefer standard array parameters, pick a consistent serialization rule (`style`, `explode`) and align the parser, examples, and tests accordingly.

## 13. HTTP status codes and errors when rejecting queries

To keep the API easy to integrate, **do not simply return 200 with an empty list** for invalid filters. An empty list means zero records matched a **valid query**. Invalid filters must return explicit error codes so clients know how to fix requests.

| Situation | Suggested status | Reason |
|---|---|---|
| Field/operator outside allowlist | `400 Bad Request` | Violates query contract |
| Missing one of the required date bounds | `400 Bad Request` | Missing mandatory condition |
| Malformed date, from ≥ to, span > 90 days | `400 Bad Request` | Value violates bounds |
| Duplicate parameter or duplicate enum value | `400 Bad Request` | Ambiguous syntax |
| Missing currency when amount is specified | `400 Bad Request` | Semantic constraint per sample contract |
| Unsupported sort/cursor or filter mismatch on cursor | `400 Bad Request` | Cannot execute requested query safely |
| Unauthenticated caller | `401 Unauthorized` | Valid identity required |
| Caller lacks permission to view collection | `403 Forbidden` | Authorization failure, not syntax error |
| URI too long per server/gateway | `414 URI Too Long` | Request-target limit exceeded |
| Quota/rate limit exceeded | `429 Too Many Requests` | Slow down requests; optionally include `Retry-After` |
| Backend query error or temporary overload | `503 Service Unavailable` when appropriate | Temporary service outage |

Other APIs may use `422 Unprocessable Content` for certain semantic constraints, whereas here we deliberately choose **400 for all query-string filter/validation errors**. What matters is applying the rule consistently and documenting it, rather than changing status codes arbitrarily per branch.

### 13.1. Problem Details for invalid filters

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-filter",
  "title": "Invalid collection filter",
  "status": 400,
  "code": "UNSUPPORTED_FILTER",
  "detail": "The query contains an unsupported filter.",
  "invalidParams": [
    {
      "name": "filter[customer.email][contains]",
      "reason": "Unsupported filter"
    }
  ]
}
~~~

`invalidParams` and `code` are **API-defined extension members** alongside standard Problem Details fields. The `type` URI is illustrative; in production, define and maintain stable error type URIs. For sensitive fields, use less descriptive messages to avoid confirming internal attributes exist.

Do not echo the entire raw query string into logs or error responses when it could contain emails, sensitive IDs, tokens, or oversized strings. For excessive inputs, log the error code, endpoint, and safe telemetry; store input values only as permitted by security and retention policies.

### 13.2. Mapping parser errors in Spring

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiProblemHandler {
    @ExceptionHandler(IllegalArgumentException.class)
    ProblemDetail invalidQuery(IllegalArgumentException ex) {
        ProblemDetail p = ProblemDetail.forStatus(
            HttpStatus.BAD_REQUEST);
        p.setTitle("Invalid collection filter");
        p.setType(URI.create(
            "https://api.example.test/problems/invalid-filter"));
        // In production, catch a dedicated exception rather than
        // every IllegalArgumentException across the whole application.
        p.setProperty("code", ex.getMessage());
        return p;
    }
}
~~~

This example is intentionally **simplified** to illustrate mapping to Problem Details. In production, define an `InvalidOrderQueryException` or typed error-code exception and handle only that type; catching every `IllegalArgumentException` globally can accidentally turn internal service bugs into 400 responses. Never put stack traces or unsafe raw values in `detail`.

## 14. Caching, data consistency, and canonical queries

HTTP GET can be cached under appropriate conditions, yet collection results typically depend on:

- Caller permissions and tenant.
- Filters, sort, limit, and cursor.
- Data state changing over time.
- Contract version, representation, and locale options if any.

If a cache keys solely on `/v1/orders` and **ignores the query string**, clients can receive wrong pages or results for different filters. If a cache is shared across users without permission partitioning, the risk of data leakage is severe.

### 14.1. Cache policy for private collections

For orders containing user data, a conservative choice is:

~~~http
Cache-Control: no-store
~~~

Or, if the application requires controlled local caching:

~~~http
Cache-Control: private, max-age=15
~~~

The choice depends on privacy requirements, freshness needs, and where clients store responses. `private` forbids shared caches from storing the response under HTTP semantics, though it does not replace API authorization; `no-store` forbids caches from storing the response at all. Never blindly enable shared caching just because GET is a safe method.

An `ETag` for a collection (if provided) must reflect the specific representation of **filters, sort, authorization scope, and data version**; an ETag from user A's order list must never validate user B's cache. `304 Not Modified` saves payload bandwidth, not necessarily request count or compute cost if the server still runs a query to check freshness.

### 14.2. Different URIs/cursors can express the same condition

If the server canonicalizes requests for caching or fingerprinting, standardize:

1. Allowlisted field/operator names.
2. Query parameter order independence under AND semantics.
3. Sorting `in` enum lists when hashing **after** confirming no duplicates, if the contract treats order as insignificant.
4. Normalizing timestamps to UTC `Instant` at the published precision.
5. Including date span, currency, sort, and tenant scope in the fingerprint.

Never treat a client-sent raw query string as a **SQL fragment** or an authorization source. Two URLs with different parameter orders do not represent two different permission sets.

## 15. Contract testing: focus especially on rejected cases

A test suite covering only happy paths like `status=PAID` is insufficient. Risks concentrate around unknown fields, invalid operators, multi-value inputs, oversized requests, tampered tenants, and queries run across data mutations.

### 15.1. Parser test matrix

| Scenario | Sample input | Expected |
|---|---|---|
| Basic conditions | Two valid createdAt bounds | Parsed to `Instant` and half-open interval |
| Multi-value enum | `status[in]=PAID,SHIPPED` | Two values, OR logic within condition |
| Combined fields | Date + status + currency | AND logic across fields, no accidental OR |
| Missing createdAt lt | Only `createdAt[gte]` | 400, no query executed |
| Zero/negative span | `from >= to` | 400 |
| Span over 90 days | 91 days | 400, no DB scan |
| Ambiguous time zone | `2026-11-01T00:00:00` | 400, no time-zone guessing |
| Malformed timestamp | `next-friday` | 400 |
| Invalid enum | `PAID,UNKNOWN` | 400 |
| Duplicate enum | `PAID,PAID` | 400 |
| Trailing/empty list item | `PAID,` | 400 |
| Amount range without currency | `totalAmount[gte]=100` | 400 |
| Negative or oversized amount | `-1` or above cap | 400 |
| Malformed decimal | `NaN`, exponent if unsupported, >2 decimals | 400 |
| Short/wildcard prefix | `A`, `ORD%`, `ORD_` | 400 |
| Non-allowlisted field | `fraudScore[gte]` | 400 |
| Relation path | `customer.email[contains]` | 400 |
| Unsupported operator | `createdAt[regex]` | 400 |
| Duplicate query key | Two `filter[status][in]` | 400, no silent `getFirst()` |
| Unknown query parameter | `includeDeleted=true` | 400 |
| Unsupported sort | `sort=-internalCost` | 400 |
| Limit above max | `limit=10000` | 400 |
| Invalid cursor | Tampered, expired, different filter | 400 or dedicated contract error code |
| URI too long | Exceeds gateway limit | Blocked before query, typically 414 |

### 15.2. Security and access-control tests

| Scenario | Expected |
|---|---|
| User A queries their orders | Only orders belonging to A and A's tenant |
| User A sends `tenantId=t_other` | Rejected, scope unchanged |
| User A probes internal IDs or fields | Cannot read unauthorized data or infer sensitive values |
| User B presents cursor from User A | Rejected, does not query A's scope |
| Cursor issued before permission revocation | Re-checked against current permissions, old permissions disallowed |
| Support staff from different tenants using same filter | Only results within current authorized scope |
| Shared API cache across principals | Never serves one user's response/ETag to another |
| Malicious filter value `' OR 1=1 --` | Rejected by type/allowlist, does not alter SQL |

With filters restricted to enums, timestamps, decimals, and strict prefixes, many injection payloads fail right in the parser. Nonetheless, always use parameterized queries in the persistence layer: validation does not replace DB-level safety.

### 15.3. Performance and pagination tests

- Seed representative data with large and small tenants; measure p95/p99 and DB scanned rows for key query shapes.
- Fetch page 1 and page 2 by cursor: no duplicates or skips on an unchanging dataset.
- Create two orders with identical `createdAt` to verify the `publicId` tie-breaker.
- Insert/delete orders between pages; document actual consistency guarantees without falsely claiming snapshot behavior.
- Test ascending and descending sorts, limits 1 and 100, empty results, and last-page cursors.
- Ramp concurrent requests up to quota; confirm `429` prevents database overload.
- Test queries hitting timeouts; ensure cancellation/connection release and no retry storms.
- Confirm count is not called by default when the contract does not return total row counts.

### 15.4. Illustrative MockMvc tests

~~~java
// Requires @WebMvcTest or suitable context, mocked service,
// authenticated principal, and configured error handler.

mockMvc.perform(get("/v1/orders")
        .param("filter[createdAt][gte]", "2026-11-01T00:00:00Z")
        .param("filter[createdAt][lt]", "2026-12-01T00:00:00Z")
        .param("filter[status][in]", "PAID,SHIPPED")
        .param("limit", "20"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.data").isArray());

mockMvc.perform(get("/v1/orders")
        .param("filter[createdAt][gte]", "2026-11-01T00:00:00Z")
        .param("filter[createdAt][lt]", "2026-12-01T00:00:00Z")
        .param("filter[fraudScore][gte]", "10"))
    .andExpect(status().isBadRequest());

mockMvc.perform(get("/v1/orders")
        .param("filter[createdAt][gte]", "2026-11-01T00:00:00Z")
        .param("filter[createdAt][lt]", "2026-12-01T00:00:00Z")
        .param("filter[status][in]", "PAID", "SHIPPED"))
    .andExpect(status().isBadRequest());
~~~

These fragments are **illustrative assertions**, not standalone runnable test classes. Configure mock service responses, security filters, principals, and exception handlers to verify exact behavior. Spring MVC collects multiple `.param(...)` values into `MultiValueMap`; that is why the sample parser rejects any list size other than 1 before calling `getFirst()`.

### 15.5. Property-based and fuzz testing

For complex parsers, generate random short query strings and assert invariants:

- The parser **never** builds SQL from unvalidated values.
- No input path ever strips the tenant/owner condition from the query.
- Every valid query spec complies with date, token count, page size, and allowlist bounds.
- Identical normalized logical queries and scopes produce identical fingerprints.
- Forged, wrong-version, expired, or cross-principal cursors are never accepted.
- The parser does not exhibit superlinear resource consumption on long or deeply repeated strings.

Fuzz testing uncovers parser bugs, but does not replace integration tests across the DB, security layer, and gateway because layers may decode and canonicalize differently.

## 16. Simulated case study: from arbitrary filtering to a bounded contract

### 16.1. Legacy design

An e-commerce system initially published:

~~~text
GET /orders?field=<field>&op=<op>&value=<value>
           &sortBy=<column>&page=<offset>
~~~

The server used the field name to build ORM predicates, permitted `contains` on any string, and allowed arbitrary relation traversal like `customer.email`. Another endpoint accepted `includeAllTenants` for debugging. Observed incidents and issues:

- Old clients became coupled to the internal column name `order_state_cd`.
- Searching on `customer.email` allowed inferring whether a customer had placed orders even though responses omitted email.
- Requests using `contains` on long strings combined with `offset=500000` slowed down the DB.
- The `includeAllTenants` filter was copied across components without consistent policy checks.
- No duplicate-parameter convention existed; a proxy picked the first value while the service picked the last.

### 16.2. New design

Product and engineering prioritized three use cases: customers viewing their order history, support looking up by order code, and finance reviewing transactions by amount range. They published a new contract with a field–operator allowlist; one version is described in Section 3.

Changes made:

1. Separated customer endpoints from privileged query needs. Tenant/owner scope is enforced by the security layer rather than a public filter.
2. Kept public names `status`, `createdAt`, `totalAmount` even when persistence mappings evolved.
3. Removed free-text SQL/ORM field traversal; added a character- and length-bounded prefix filter on order codes.
4. Enforced a maximum 90-day window, indexed sorting, page size 1–100, and filter/scope-bound cursors.
5. Added consistent Problem Details when clients send invalid fields/operators.
6. Added per-tenant quotas and measured p95 latency by query shape, scanned rows, DB time, and `400/429` rates.
7. Published a migration guide for legacy clients with a deprecation deadline for the old syntax; avoided silently breaking the existing version while clients still depended on it.

### 16.3. Demonstrating improvement

| Criterion | Before | Evidence needed after change |
|---|---|---|
| Allowed fields | Every available ORM property | Schema/OpenAPI and tests rejecting unknown fields |
| Data authorization | Client-supplied tenant filter branch | Mandatory principal-derived scope, cross-tenant tests |
| Cost | Arbitrary sort/contains/offset | Query plans, p95/p99 at representative load, max limits, and 429 |
| Syntax | Ambiguous duplicates/escaping | Parser tests, URI encoding, and error contract |
| Compatibility | Clients coupled to internal column names | Public field mappings, migration tests across schema changes |
| Operations | Unbounded raw query logs | Query-shape metrics, error codes, and safe tracing |

**Never claim “X% faster” or “100% secure” without real measurements.** Bounded filtering shrinks the risk surface and improves controllability and testability, but must still be evaluated against real data and business flows.

## 17. Practice exercise: designing a product catalog filter API

**Prompt:** You are building a product-listing REST API for a commerce platform. Requirements include filtering by visibility status, category, price range, update date, and product name prefix. Internal tables are `products`, `supplier_contracts`, `stock_reservations`, and `internal_margins`. Shoppers **must not** filter on or infer internal profit margins, supplier contract details, or hidden items from other merchants.

### 17.1. Functional requirements

- Shoppers view only `PUBLISHED` products within an authorized channel/tenant.
- Merchant staff can also view `DRAFT` items of their own merchant, never other merchants.
- Users filter by public category IDs and price range with currency.
- Name prefix search when supported by product data/locale; no regex or arbitrary contains.
- Clients paginate via cursor and sort by `-updatedAt` by default.
- The API enforces bounds on ranges, IN lists, page size, URI length, and request rate.

### 17.2. Learner tasks

1. List resources/roles/scopes and identify **mandatory server-derived fields** that clients cannot override (such as another merchant's `merchantId`).
2. Design `filter[field][op]` syntax; specify supported operators for `category`, `price`, `currency`, `updatedAt`, and `namePrefix`.
3. Write the allowlist table and choose **five concrete bounds** (with rationale and how to re-measure later).
4. Explain AND vs. OR combination. For "category A or B, price from 100 to 500", write the logical expression and percent-encoded URL.
5. Write an `OrderQueryParser`-style parser for products: check duplicates, unknown fields, enums, prefixes, date ranges, and amount/currency rules.
6. Propose public-to-query-builder mappings, showing safe parameter binding and index considerations.
7. Design authorization: shoppers see `PUBLISHED`, merchants see their own products. Explain why `filter[merchantId][eq]=...` cannot be trusted.
8. Choose sorting, tie-breaker, and keyset cursor; handle clients changing filters while reusing an old cursor.
9. Write a concise OpenAPI spec covering at least four filters, `sort`, `limit`, and `cursor`, with `200`, `400`, `401`, `403`, and `429` responses.
10. Design at least **twelve tests**, including valid inputs, unknown fields, wrong operators, limit breaches, cross-tenant authorization, and injection payloads.

### 17.3. Suggested solution outline

An initial design:

| Public field | Operator | Constraints |
|---|---|---|
| `category` | `in` | Max 10 public category IDs |
| `price` | `gte`, `lt` | Non-negative, valid per currency |
| `currency` | `eq` | Required whenever a price filter is present |
| `updatedAt` | `gte`, `lt` | Max span of 30 or 90 days depending on data volume |
| `namePrefix` | `prefix` | Bounded 2–30 characters with locale normalization |

To filter by category A or B and price from 100 to 500, the semantics are:

\[
(category=A \lor category=B)
\land price \ge 100
\land price < 500
\land currency=VND
\]

Business filters are joined with **AND**, while the category list inside `in` uses OR. The currency amount here merely illustrates units; business rules for VND might disallow such small values, which does not affect the logical structure of the exercise.

An encoded URL:

~~~http
GET /v1/products?filter%5Bcategory%5D%5Bin%5D=A%2CB&filter%5Bprice%5D%5Bgte%5D=100&filter%5Bprice%5D%5Blt%5D=500&filter%5Bcurrency%5D%5Beq%5D=VND&sort=-updatedAt&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

If category/names may contain special characters, choose an explicit serialization strategy and add encoding tests; never use comma splitting for arbitrary strings that might contain commas. Visibility of `PUBLISHED` vs. `DRAFT` must come from server-side policy, not client-selected filters. For name search, Unicode normalization, case sensitivity, language, and collation affect indexes and matching; do not promise identical prefix behavior across all languages and DBs.

### 17.4. Advanced exercise: protecting against valid yet expensive filters

Suppose after launch, an authorized user sends thousands of requests with distinct category filters, each returning only 20 items, yet DB p95 rises sharply. Propose:

- Metrics keyed by query template and principal/tenant without logging sensitive data.
- Per-principal/tenant rate limits and budgets for heavy queries.
- Auditing indexes, selectivity, execution plans, and count/sort costs.
- How to return `429` with client backoff guidance; when `503` is needed for temporary infrastructure overload.
- When to further restrict use cases or offload to asynchronous export/search jobs.

## 18. Self-check questions

**1. Are prepared statements alone enough to make an unrestricted filter API safe?** No. They protect values from altering SQL syntax, but do not restrict fields, operators, relationships, complexity, data authorization, or DB resources a client can consume.

**2. Is allowing `filter[fraudScore][gte]` dangerous if `fraudScore` is omitted from JSON?** Yes. Clients can infer sensitive values from counts or the presence/absence of matching records; filtering permission on a field is itself a form of observability.

**3. Why check for duplicate parameters?** Proxies, frameworks, and caches may take the first value, take the last value, or merge them into lists differently. Failing fast under one consistent rule prevents discrepancies and filter bypasses.

**4. Why doesn't `limit=20` guarantee a cheap query?** The database may still have to scan and sort millions of rows before picking 20. You need predicate limits, range caps, indexes, timeouts, and quotas.

**5. Should a query matching zero records return 400 or 200?** When the filter is valid and matches no records, return `200 OK` with `data: []` and appropriate page metadata. When a filter has an invalid type/field/operator or exceeds bounds, return `400` per the contract.

**6. Should you allow `offset=10000000` so users can jump to the last page?** Usually not on large collections: deep queries consume excessive resources and destabilize under mutations. Use cursor/keyset pagination or an export flow suited to the need.

**7. Can a cursor simply be Base64 of an offset or primary key?** Base64 does not prevent tampering; cursors should verify integrity, version, expiry, filter, sort, and scope. Avoid exposing sensitive data inside tokens.

**8. If a DB column is renamed, must the public field change too?** Not necessarily. The contract field can stay stable while the mapper/query builder targets the new column. Change the API only when client-facing semantics intentionally change.

**9. Should every field support every operator?** No. Operators must match the data type, use case, permissions, and verified query plans. Forbid arbitrary relation traversal or regex unless explicitly justified.

**10. Can you rely on `tenantId=t_7` in a filter for authorization?** No. Scope must come from a trusted identity and policy, enforced mandatorily in the query. Clients cannot grant themselves access via query strings.

## 19. Pre-release checklist for a collection filter API

### Contract and syntax

- [ ] Identified real use cases, user journeys, and genuinely needed fields/operators.
- [ ] Published consistent query syntax with encoding examples and special-value handling.
- [ ] Defined AND/OR combination, half-open intervals, and data types unambiguously.
- [ ] Scoped field and operator allowlists per resource and role where needed.
- [ ] Established rejection rules for unknown/duplicate parameters, unknown fields, and invalid operators.
- [ ] Validated all values: enums, dates, decimals, currencies, prefixes, character sets, and lengths.

### Cost protection and pagination

- [ ] Enforced limits on condition count, IN lists, ranges, URI length, page size, and query timeout.
- [ ] Restricted sorting to allowlisted fields with a deterministic tie-breaker.
- [ ] Bound and protected filters, sort, authorization scope, version, and expiry inside cursors.
- [ ] Executed pagination at the DB level without loading full sets and slicing in app memory.
- [ ] Measured query plans, indexes, p95/p99, and scanned rows on representative data/load.
- [ ] Put quotas/rate limits and offloading options (background reports or dedicated search) in place for heavy queries.

### Security and data protection

- [ ] Derived authentication and row-level scope outside client filters.
- [ ] Controlled filtering on sensitive fields even when omitted from response JSON.
- [ ] Mapped fields/operators/sorts to fixed backend expressions; bound all values safely.
- [ ] Tested cross-tenant isolation, tampered cursors, query injection, and leak prevention in caches/logs.
- [ ] Aligned caching policies with privacy and canonical queries; no cross-tenant shared caching.

### Integration contract and operations

- [ ] OpenAPI documents every parameter, examples, error codes, and `200` schema.
- [ ] Problem Details provides stable codes without leaking SQL, internal schemas, or sensitive raw inputs.
- [ ] Clients know how to paginate, reset cursors on filter changes, and handle `400/429/503`.
- [ ] Instrumented query-shape metrics, overload alerts, and limit review cadences.
- [ ] Executed parser tests, integration tests, security tests, and load tests.
- [ ] Planned contract evolution for adding fields/operators rather than blindly exposing new DB columns.

## 20. Takeaways

**A good REST collection query is not a miniature SQL gateway.** It is a contract allowing clients to ask server-approved business questions. Every public field, operator, value format, and access rule is an architectural decision that requires justification.

Start from a **field–operator allowlist** and clear AND/IN semantics, apply value and cost bounds to prevent unbounded queries, separate tenant/owner authorization from the query string, and compile through parameterized mappers/query builders. Combined with stable sorting, scope-bound cursors, OpenAPI, consistent HTTP errors, and negative testing, the API stays flexible enough for users while preserving **security, performance, and evolvability** as internal data models change.
