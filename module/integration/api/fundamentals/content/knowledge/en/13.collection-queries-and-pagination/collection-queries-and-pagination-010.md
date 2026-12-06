# Selecting Fields and Expanding Relationships to Control Payload Size

## 1. One Resource URI, Multiple Data-Reading Needs

A mobile app displaying an order list only needs **order ID, status, and total amount**. Meanwhile, an order detail screen also needs **recipient details, line items, and product names**. If every API call returns the entire data graph, the mobile app downloads unused fields while the backend may have to read and join thousands of related records.

Example of a fixed yet oversized response:

```http
GET /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

```json
{
  "items": [
    {
      "id": "ORD-1042",
      "status": "paid",
      "totalMinor": 125000,
      "currency": "VND",
      "createdAt": "2026-11-27T08:10:00Z",
      "customer": {
        "id": "CUS-19",
        "name": "Nguyễn An",
        "email": "an@example.org",
        "addresses": [
          {"id": "ADDR-1", "city": "Hà Nội"}
        ]
      },
      "items": [
        {
          "sku": "SKU-01",
          "quantity": 2,
          "product": {
            "id": "PROD-01",
            "name": "Sách thiết kế API",
            "description": "Long content..."
          }
        }
      ]
    }
  ],
  "page": {"limit": 20, "nextCursor": null}
}
```

An API can offer **field selection** (*field projection*, *sparse fieldsets*) and **relationship expansion** (*include*) so consumers request the right representation:

```http
GET /v1/orders?fields=id,status,totalMinor,currency&limit=20 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
```

```json
{
  "items": [
    {
      "id": "ORD-1042",
      "status": "paid",
      "totalMinor": 125000,
      "currency": "VND"
    }
  ],
  "page": {"limit": 20, "nextCursor": null}
}
```

When related data is needed, a client can call a variant:

```text
GET /v1/orders/ORD-1042?fields=id,status,totalMinor&expand=customer,items.product
```

**Core point:** these are **deliberate API contract mechanisms**, not built-in HTTP features. `fields`, `expand`, `include`, and relationship path syntax are **conventions published by each API**. They require explicit rules on syntax, scope, permissions, depth, cost, and pagination impact.

In the chapter **Designing Queries, Collections, and Pagination** of `INTEGRATION_API_FUNDAMENTALS`, the goal is helping integrating systems exchange just the data they need over a stable contract while balancing **security, reliability, performance, and compatibility**.

## 2. Distinguishing Field Selection, Relationship Expansion, and Filtering

These operations answer distinct questions:

| Operation | What It Decides | Example | Do Not Confuse With |
| --- | --- | --- | --- |
| **Filtering** | **Which records** belong to the result set? | `status=paid` | Choosing columns/fields to return. |
| **Sorting** | In what order do records appear? | `sort=-createdAt,id` | Key ordering inside a JSON object. |
| **Pagination** | **How many records** on this page, and how to get the next? | `limit=20&cursor=...` | Bounding relationship expansion depth. |
| **Field selection (projection)** | **Which attributes** of each resource appear in the representation? | `fields=id,status,totalMinor` | Adding or removing collection records. |
| **Relationship expansion (include)** | **Which related resources** are embedded alongside? | `expand=customer` | Granting access to unauthorized data. |
| **Aggregation** | How data is grouped or summarized? | `groupBy=status` | Filtering or picking existing scalar fields. |

Example combined request:

```http
GET /v1/orders?status=paid&sort=-createdAt,id&limit=20&fields=id,status,totalMinor&expand=customer HTTP/1.1
Host: api.shop.example
```

Meaning under the **illustrative contract**:

1. Keep only orders with status `paid`.
2. Sort by `createdAt` descending and `id` ascending for deterministic order.
3. Limit to **20 orders on the primary page**.
4. For each order, return `id`, `status`, and `totalMinor`.
5. If authorized, embed the `customer` relationship representation per expansion rules.

Sorting by `createdAt` does not force `createdAt` to appear in the response if the contract permits sorting on unselected fields. Conversely, a selectable field is not automatically allowed in filters or sorts because cost and security rules can differ.

## 3. Resource, Representation, and Relationship

An `order` resource may relate to `customer` and `orderItems`. A "thin" representation might return only core fields plus links for fetching more:

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "totalMinor": 125000,
  "links": {
    "self": "/v1/orders/ORD-1042",
    "customer": "/v1/orders/ORD-1042/customer",
    "items": "/v1/orders/ORD-1042/items"
  }
}
```

When the client asks to expand `customer`, the API returns:

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "totalMinor": 125000,
  "customer": {
    "id": "CUS-19",
    "displayName": "Nguyễn An"
  },
  "links": {
    "self": "/v1/orders/ORD-1042"
  }
}
```

These are two **representations of the same resource** tailored to different requests. Adding `expand` to a GET never implies permission to mutate resources.

### 3.1. Cardinality Determines Expansion Risk

| Relationship | Typical Cardinality | Expansion Impact |
| --- | --- | --- |
| `order → customer` | Many orders to one customer | Adds one small object per order, or repeats the same customer. |
| `order → items` | One order has many items | Payload grows with each order's item count. |
| `item → product` | Many items reference one product | Risks N+1 queries and repeated product objects. |
| `customer → orders` | One customer can have huge order history | Unbounded expansion can explode payloads. |
| `category → parent → children` | Can form cycles or deep trees | Requires cycle/recursion guards and depth caps. |

**One-to-many relationships can be too large to expand inline in a list.** Primary-collection pagination does not automatically bound child counts across expanded collections.

### 3.2. Linking Differs from Embedding

Returning `links.customer` exposes a contractual navigation path; embedding `customer` includes its representation inline. Both can be supported, provided you publish:

- Whether links are stable, relative URIs, and require caller authentication on follow-up.
- Whether missing relationships serialize as `null`, omit the field, or keep the link.
- How relationships hidden by permissions are represented.
- Whether expanded objects use full or summary schemas, and whether they support their own fieldsets.

## 4. Designing the Field Selection (*Sparse Fieldsets*) Contract

A readable convention:

```text
GET /v1/orders/ORD-1042?fields=id,status,totalMinor,currency
```

The contract can define `fields` as a comma-separated list of field names. Valid names come from an **allowlist** rather than letting consumers pass arbitrary database column names.

### 4.1. Decisions That Must Be Documented

| Question | Illustrative Rule |
| --- | --- |
| Omitting `fields`? | Returns a stable **default projection**, not implicitly "all fields." |
| Empty `fields`? | Returns `400` per contract since desired projection is ambiguous. |
| Unknown field? | Returns `400`/`422` with problem code `UNKNOWN_FIELD`; never silently ignored. |
| Case sensitivity? | Yes—e.g., `totalMinor` differs from `totalminor`. |
| Duplicate names in list? | May deduplicate if documented; ensures identical semantics. |
| Field order in query? | Acts as a set; clients must not rely on JSON property ordering. |
| Always-included fields? | E.g., `id` always present so clients can identify resources; state explicitly. |
| Admin-only fields? | **Separately authorized**; never granted just by naming in `fields`. |
| Max field count? | E.g., max 12 fields, sized to real capacity and needs. |
| Selecting nested fields? | Use dedicated syntax like `fields[customer]` or another published parameter. |

Always returning `id` even when omitted by the client is a **contractual choice** that must be documented. Another API might strictly return "only requested fields," even omitting `id`; never mix the two arbitrarily. Throughout this lesson, we choose **always returning `id`** to preserve resource identification.

### 4.2. Never Treat `fields` as Arbitrary Expressions

Disallow values such as:

```text
fields=*,customer.*,internalCost,expression(...)
```

unless the API builds a strictly controlled query language. Wildcards and arbitrary expressions risk exposing future sensitive fields, spiking compute costs, or turning input into unsafe SQL/ORM queries.

**Allowlisting public field names** decouples API representations from database tables. For instance, `totalMinor` might be computed across multiple tables unbeknownst to clients.

### 4.3. Field Selection Does Not Guarantee Reading Only Those Columns

Requesting fewer fields **can** shrink payloads and backend work, yet does not guarantee the database reads only those columns. The server may still read extra columns to:

- Check authorization/tenant scope.
- Compute requested derived fields.
- Sort and construct cursors.
- Compute `version`/`ETag` or check consistency.
- Join related data.

Separate **reducing bytes on the wire** from **optimizing internal query execution**. Measure and optimize both.

## 5. Relationship Expansion (*expand/include*) with Clear Limits

One convention:

```text
GET /v1/orders/ORD-1042?expand=customer
GET /v1/orders/ORD-1042?expand=customer,items
GET /v1/orders/ORD-1042?expand=items.product
```

In this lesson:

- `expand=customer` returns the linked customer representation.
- `expand=items` returns the order's line items.
- `expand=items.product` expands `items` and attaches `product` to each line item.

**Not standard HTTP syntax.** `expand` is an illustrative convention; the JSON:API specification uses `include` for compound documents and `fields[TYPE]` for sparse fieldsets with a different document structure. If an API claims JSON:API compliance, follow that specification rather than borrowing parameter names alone.

### 5.1. Declaring an Expansion Allowlist

| Expansion | Example Contract | Cost / Bounds |
| --- | --- | --- |
| `customer` | One customer summary object. | Generally one-to-one per order; still requires authorization. |
| `items` | List of line items. | Potentially large; cap per policy and error if exceeded. |
| `items.product` | Product summary per item. | Depth 2; needs batching/dedup to avoid N+1. |
| `customer.orders` | **Unsupported** in example. | Can produce massive sets and reference cycles. |
| `customer.paymentMethods` | **Unsupported**. | Sensitive relationships must never expand merely because a FK exists. |

Publish **maximum depth**, **max relationship paths**, **allowed cardinality**, **total query cost**, **timeouts/deadlines**, and overflow handling. Thresholds like "depth ≤ 2" are **illustrative service rules**, not REST standards.

### 5.2. Preventing Cycles and Unbounded Transitive Expansion

A schema `order → customer → orders → customer...` forms cycles. Allowing unbounded nested expansion lets payloads grow exponentially or causes infinite recursion.

Reject arbitrary `expand=*` or `expand=customer.orders.items.product.supplier...` unless the engine enforces strict bounds. For standard integration APIs, a **finite allowlist of expansion paths** is far easier to harden than an arbitrary traversal language.

### 5.3. Never Auto-Expand Huge Child Collections

Consider `GET /v1/customers/C-19?expand=orders` for a customer with hundreds of thousands of orders. Two safer choices:

1. Return a summary/link to `GET /v1/customers/C-19/orders?limit=...` so clients paginate the child collection independently.
2. If bounded expansion is still offered, document the cap, item count returned, a clear **truncation indicator**, and how to fetch the rest.

**Never silently truncate to 10 items and present them as the complete relationship.** In financial data, omitted items distort totals and break business decisions.

## 6. Combining `fields` and `expand` Without Ambiguity

A common conflict arises when a client selects a sparse order fieldset while expanding a relationship.

Example:

```text
GET /v1/orders/ORD-1042?fields=id,status&expand=customer
```

If `customer` is not listed in `fields`, should the server still return `customer`?

Two valid conventions exist:

| Convention | Explanation | Pros / Cons |
| --- | --- | --- |
| **Expansion adds fields** | `expand=customer` includes the relationship even if omitted from `fields`. | Easy to call; must document that expansion appends fields. |
| **Expansion only populates selected relationships** | Client must both include `customer` in `fields` and pass `expand=customer`. | Stricter; verbose parameters, error-prone if misunderstood. |

Throughout this lesson, we choose the **first convention**: `fields` governs only **scalar fields** of the order; `expand` requests embedded relationships, each having its own projection.

```http
GET /v1/orders/ORD-1042?fields=id,status&expand=customer HTTP/1.1
Host: api.shop.example
```

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "customer": {
    "id": "CUS-19",
    "displayName": "Nguyễn An"
  }
}
```

**This is an intentional lesson convention**, not a universal rule. JSON:API or GraphQL follow different selection semantics.

### 6.1. Selecting Fields on Related Resources

When the client needs only `customer.id` instead of full name and address:

```text
GET /v1/orders/ORD-1042?fields=id,status&expand=customer&fields[customer]=id
```

Under the illustrative contract:

- `fields`: selects scalar fields on **order**.
- `expand`: selects embedded relationships.
- `fields[customer]`: selects scalar fields on **expanded customer**.

```json
{
  "id": "ORD-1042",
  "status": "paid",
  "customer": {"id": "CUS-19"}
}
```

In real URIs, square brackets are typically percent-encoded (`fields%5Bcustomer%5D=id`) by URL libraries. Always use URL builders rather than string concatenation. While the syntax resembles JSON:API, **response schemas and semantics here remain custom conventions**, not JSON:API compound documents.

### 6.2. Projections Vary by Resource Type

Order fields are invalid when selected on customer. `fields[customer]=totalMinor` must be rejected as an unknown field on resource type `customer` rather than blindly hunting for a similarly named DB column.

When multiple expanded types exist such as `customer`, `items`, and `product`, clarify whether fieldset keys name **resource types** or **relationship paths** to avoid confusion when one type appears along multiple paths.

## 7. Controlling Payloads via Query Budgets, Not Just Page Size

Suppose a page holds 20 orders; each averages 8 items; each item expands a product summary. Total objects returned far exceed order count.

An **illustrative estimate** (not an exact byte formula):

```text
Approximate object count
  = orders
  + embedded customers
  + embedded items
  + embedded products

Example:
  20 orders + 20 customers + (20 x 8 items) + (20 x 8 products)
  = 360 objects if embedded inline without deduplication.
```

Payloads also grow with per-object size, long text, nested arrays, Unicode, and metadata. `limit=20` **does not** mean "at most 20 JSON objects" or "under 20 KB."

### 7.1. Illustrative Cost Budget

An API may use an internal weighted cost model:

| Component | Illustrative Weight | Rationale |
| --- | ---: | --- |
| Each returned order | 1 | Baseline cost. |
| Each customer summary | +1 | Related lookup/fetch. |
| Each order item | +2 | One-to-many relationship. |
| Each expanded product | +2 | Product data fetch and serialization. |
| Complex computed total field | +5 | Requires dedicated query/computation. |

If estimated cost exceeds a product-defined ceiling, the server can **reject** the query or prompt the client to trim projection/expansion rather than running an oversized query only to fail serialization.

Weights in the table are purely explanatory, **not an HTTP or GraphQL standard**. In practice, benchmark CPU, I/O, latency, and bytes on real workloads, including worst-case cardinalities.

### 7.2. Recommended Bounds

- Maximum items on the **primary collection**.
- Allowed field allowlist and maximum field count.
- Maximum depth and number of expansion paths.
- Bounded embedded child sizes; require separate pagination for large children.
- Maximum response size or estimated cost budget.
- Deadlines, timeouts, DB statement timeouts, rate limits, and concurrency caps.
- Clear error rules on breach; never return silently truncated data pretending it is complete.

## 8. N+1 Queries: One HTTP Request Can Trigger Hundreds of DB Queries

Handling `GET /orders?limit=20&expand=customer,items.product` naively produces:

```text
1 query:   fetch 20 orders
20 queries: fetch customer per order
20 queries: fetch items per order
160 queries: fetch product per item
--------------------------------------
201 queries for one HTTP request (illustrative)
```

This is the **N+1 query problem**: query count scales linearly with returned rows. Responses may look small due to projection, yet the backend crawls if expansions are unoptimized.

### 8.1. Common Mitigation Techniques

| Technique | How It Works | Caveats |
| --- | --- | --- |
| **Batch loading** | Collect customer/product IDs and query in batches. | Bound batch size and enforce tenant/permissions. |
| **Selective JOINs** | Fetch certain relations in one joined query. | Joining multiple 1:N relations causes **row multiplication**. |
| **DataLoader / request-scoped cache** | Coalesce lookups within one request and deduplicate IDs. | Must scope strictly to caller identity/tenant; never leak across callers. |
| **Read model / denormalized projection** | Pre-store read-optimized summary views. | Requires consistency contract and sync pipeline. |
| **Endpoint separation** | Client fetches primary list and loads relations only when opened. | More round trips; weigh batching and latency. |
| **Restrict `expand`** | Disallow expanding massive relationship paths. | Provide links and paginated child collections instead. |

Never treat "just JOIN everything" as universally optimal. Joining two 1:N tables multiplies rows by the Cartesian product of cardinalities, forcing app-level deduplication and breaking pagination counts.

### 8.2. Paginate Primary IDs Before Joining One-to-Many Relations

A solid implementation pattern:

1. Apply filters/sort to `orders` and select **20 order IDs** via cursor.
2. Fetch scalar fields and relationships specifically for those 20 IDs.
3. Batch-load customer/product IDs rather than querying row-by-row.
4. Assemble objects by ID, check permissions and expansion limits, and serialize.

Avoid paginating directly over **JOINed `order × items` rows** when the contract specifies 20 **orders**: a single order with 10 items occupies 10 rows, yielding fewer than 20 orders or duplicates. That is a *pagination semantics bug*, not merely a performance issue.

## 9. Combining Projection/Expansion with Pagination and Cursors

Suppose:

```http
GET /v1/orders?status=paid&sort=-createdAt,id&limit=20&fields=id,status,totalMinor&expand=customer HTTP/1.1
Host: api.shop.example
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "ORD-1042",
      "status": "paid",
      "totalMinor": 125000,
      "customer": {"id": "CUS-19", "displayName": "Nguyễn An"}
    }
  ],
  "page": {
    "limit": 20,
    "nextCursor": "opaque-cursor-abc"
  },
  "links": {
    "next": "/v1/orders?status=paid&sort=-createdAt%2Cid&limit=20&fields=id%2Cstatus%2CtotalMinor&expand=customer&cursor=opaque-cursor-abc"
  }
}
```

`nextCursor` is an **illustrative token**, not a real cursor algorithm. `links.next` may percent-encode commas as `%2C`. Clients should follow published links when provided instead of dissecting cursors or rebuilding URLs by guesswork.

### 9.1. Next-Page Requests Must Preserve Context

Pagination links or cursors should preserve or bind everything defining the result set:

- Filters, sort, and page limits per contract.
- Projection and expansion, so subsequent pages don't unexpectedly shift schema.
- Namespace/tenant and verified permissions.
- Consistency mode and cursor TTL.

If a client changes `status` or `sort` while reusing a cursor, reject the stale cursor or treat it as a new query per contract. Never assume cursors apply across arbitrary queries.

### 9.2. Stable Sorting with Tie-Breakers

`sort=-createdAt` alone fails to guarantee deterministic order when orders collide on `createdAt`. Adding `id` as tie-breaker supports stable pagination:

```text
sort=-createdAt,id
```

Even then, if rows are inserted/deleted/updated mid-traversal, results can shift depending on consistency mode. Cursor/keyset pagination mitigates offset-shift duplicates/skips on mutating sets, yet **does not automatically provide a consistent snapshot**. Snapshots require explicit versioning or snapshot tokens.

### 9.3. Cursors Are Untrusted Client Input

Cursors may encode positions, filters, or metadata. Avoid exposing sensitive info in readable tokens; never trust tenant/permission claims solely because a cursor contains them. Signed cursors still require integrity verification, expiry checks, and scope validation. Even with opaque tokens, authorize every request.

### 9.4. Expansion Does Not Replace Child Collection Pagination

A page of 20 orders where each has 5,000 items can violate SLOs despite `limit=20` being valid. For large relations, return `itemsCount` and `links.items` requiring separate pagination. If offering an embedded preview, include `hasMore` and a continuation link—**never pass off a preview as the full item set**.

## 10. Security: `fields` and `expand` Are Requests, Not Grants

Clients may ask:

```text
GET /v1/orders/ORD-1042?fields=id,totalMinor,internalMargin
GET /v1/orders/ORD-1042?expand=customer.paymentMethods
```

Client-supplied field or relationship names **never grant extra access rights**. The server must check:

1. **Object-level authorization:** may the caller read `ORD-1042`?
2. **Field/property-level authorization:** may the caller read `internalMargin`?
3. **Relationship authorization:** may the caller view customer/addresses/related records?
4. **Nested object authorization:** does every expanded resource fall within allowed scope?
5. **Tenant boundaries:** filters/queries and batch-loaders must always bind to trusted tenant scope.

This is central to preventing **Broken Object Property Level Authorization**. Hiding a field from the default response **does not** make it safe to expose when requested explicitly in `fields`.

### 10.1. Reject or Redact Disallowed Fields?

Two common policies exist:

- **Reject** requests selecting forbidden fields using a safe error such as `403` or a documented query error, without revealing field values.
- **Redact/omit** forbidden fields while returning permitted data, if the API explicitly promises that behavior.

Pick consistently per your threat model. Returning different errors for "exists yet forbidden" vs. "does not exist" can leak sensitive schema details. For strict APIs, publishing an **allowlist of selectable fields** and rejecting anything outside it is often clearest.

### 10.2. Protecting Data Against Indirect Leakage

Even when `customer.email` is omitted from bodies, data can leak via:

- Filtering or sorting on sensitive fields and observing row order or counts.
- `totalCount` or aggregate metadata computed over unauthorized records.
- `links` or IDs pointing to out-of-scope related resources.
- Shared caches keyed without user/tenant isolation.
- Overly verbose error messages, `expand` path enumeration, or timing side-channels.

Security must therefore cover **the entire query semantics**, not just fields serialized in JSON bodies.

### 10.3. Never Use Input Field Names to Build Raw SQL

Anti-pattern:

```javascript
// NEVER build SQL directly from client-supplied fields:
const sql = "SELECT " + userFields.join(",") + " FROM orders";
```

Parameterized queries bind **values**, whereas dynamic SQL column names and expressions require **structured allowlist mapping**. Never concatenate raw field names or sort strings into SQL. Similarly, map expansion paths to code-defined relationships—never forward them straight into arbitrary ORM paths unchecked.

## 11. Caching and `ETag` Across Representation Variants

Two requests:

```text
GET /v1/orders/ORD-1042?fields=id,status
GET /v1/orders/ORD-1042?fields=id,status,totalMinor&expand=customer
```

produce **two distinct representations** of the same order. Caches must keep them separate; origins must emit validators/`ETag`s per published HTTP semantics.

### 11.1. Query Strings Belong to URI and Cache Key

In HTTP caching, target URIs include query strings, so differing queries yield distinct cache entries. **`Vary` is for request header fields** affecting representation selection, such as `Accept-Language`—never use `Vary: fields` as a substitute for preserving `fields` in the URI cache key.

If a gateway "normalizes" away or strips query parameters when keying caches, clients can receive **wrong projections or expansions**. With per-user/tenant permissions, cross-tenant leakage becomes an acute risk.

### 11.2. Auth and Shared Caching

User/tenant-scoped responses need explicit cache policies:

```http
Cache-Control: private, no-store
```

This is a conservative choice for sensitive order data: `no-store` forbids caching. Another API may permit local `private` caching where suitable. Shared caches obey strict rules for `Authorization` headers and response directives; never mark responses `public` merely because a projection picks only a few fields.

### 11.3. `ETag`s Are Representation-Specific

If two projections differ in content, the origin must avoid issuing the **same strong `ETag`** for byte-distinct representations that clients compare as one entity. Validator generation must reflect projection variants, content codings, and versions per HTTP rules.

Conditional GET can return `304 Not Modified` for matching `If-None-Match`. `304` carries no body; clients/caches reuse **the matching cached variant**. Never treat an `ETag` from `fields=id,status` as proof that `fields=id,status,totalMinor` is unchanged unless validators and contract allow it.

### 11.4. Query Canonicalization for Caching Is Double-Edged

If `fields=id,status` and `fields=status,id` are defined as equivalent, canonicalizing them boosts cache hit rates. Preserve semantics carefully: for `sort`, field order matters; for repeated parameters or signed queries, arbitrary reordering or re-encoding can break semantics or signatures.

## 12. Data Consistency: Expanded Relations Are Not Always a Snapshot

Suppose the server reads an order first, then reads customer 50 ms later. Meanwhile the customer updates their display name; the response combines data from two instants. For UI screens, that may be fine; for **financial reports or automated decisions**, it can cause bugs.

Commitment levels to consider:

- **Best-effort current view:** returns values from separate reads without claiming atomic snapshots.
- **Transactionally consistent read:** when supported by storage/architecture, reads related parts within one snapshot.
- **Precomputed/read-model snapshot:** prebuilt view for workflows requiring a fixed point in time.
- **Versioned representation:** returns authoritative version/timestamps so consumers know what state was read.

Adding `expand` to HTTP GET does not turn multiple microservices into a distributed transaction. State consistency limits clearly, and specify whether an expanded relation reflects **current live state** or **an order-creation snapshot** (e.g., frozen shipping address).

### 12.1. Historical Relations Differ from Live Relations

On an order, `customer.currentAddress` can differ from `order.shippingAddressSnapshot`. Expanding `customer` must never silently replace historical shipping addresses with current profiles, as they carry distinct domain meanings. Choose domain-accurate relationships before optimizing payload size.

## 13. Error Contract for `fields`/`expand`

Every new query parameter requires an error contract.

| Scenario | Suitable Status | Illustrative Problem Code | Handling |
| --- | --- | --- | --- |
| `fields` contains unsupported name | `400` or `422` per contract | `UNKNOWN_FIELD` | Fix fieldset. |
| `expand` contains unsupported relation | `400`/`422` | `UNKNOWN_EXPANSION` | Use allowed relationship paths only. |
| Expansion depth exceeded | `400`/`422` | `EXPANSION_DEPTH_EXCEEDED` | Reduce depth or query child endpoints separately. |
| Exceeds published cost budget | `400`/`422`, or rate-limit policy if applicable | `QUERY_COST_EXCEEDED` | Reduce projection, expansion, or page size. |
| Forbidden field/relation | `403` or safe policy error | `FIELD_NOT_ALLOWED` | Do not probe unauthorized fields. |
| Invalid/expired cursor | `400`/`422` per contract | `INVALID_CURSOR` | Restart query per guidance. |
| Invalid `limit` | `400`/`422` | `INVALID_PAGE_LIMIT` | Stay within supported range. |
| Backend dependency error | `500`/`502`/`503`/`504` per source | `UPSTREAM_UNAVAILABLE` if app-emitted | Bounded retry per method and deadline. |

**Do not default to `413 Content Too Large` for "response too large"**: `413` describes request content exceeding what the server will process. When query cost exceeds policy, use an appropriate query/policy error status consistently and document it.

RFC 9457 Problem Details:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/unsupported-expansion",
  "title": "Requested relationship expansion is not supported",
  "status": 400,
  "code": "UNKNOWN_EXPANSION",
  "invalidParams": [
    {"name": "expand", "reason": "Invalid relationship path."}
  ]
}
```

`code` and `invalidParams` are **API extensions**, not required Problem Details members. Never leak internal schemas or private info in error details, especially for forbidden fields.

## 14. Versioning and Compatibility

Field selection and expansion shrink payloads yet multiply response variants. That makes **contract evolution harder**, not easier.

| API Change | Risk to Existing Clients |
| --- | --- |
| Add new field to default projection | Larger payloads; strict parsers disallowing unknown fields may break. |
| Remove old field from default projection | Clients omitting `fields` lose data they depend on. |
| Rename a selectable field | Legacy `fields=...` requests fail or return missing data. |
| Flip default `expand` from off to on | Increases cost and returned data; alters caching/authorization. |
| Change `customer` from object to array | Breaks client schema parsing; cardinality changed. |
| Expose sensitive field via wildcard | Leaks data if `fields=*` is enabled. |
| Lower max depth unannounced | Previously valid requests begin failing. |
| Change cursor format/TTL | Clients holding next links/cursors may fail. |
| Change unknown fields from error to silent ignore | Clients no longer notice typos and receive incomplete data. |

Prefer **stable default projections**, **explicit allowlists**, and versioning/*deprecation* metadata when changing behavior; contract tests must verify both defaults and key fields/expansions used by major consumers.

### 14.1. When to Create a New Endpoint or Representation?

When use cases diverge sharply in semantics, creating a **dedicated resource or read model** often beats cramming dozens of switches into one endpoint:

- `GET /v1/orders`: summary list.
- `GET /v1/orders/{id}`: order details.
- `GET /v1/orders/{id}/items`: paginated child collection.
- `GET /v1/order-reports`: aggregated reporting data.

Never use field selection as an excuse to cram reporting, search, and commands onto one URL with an unbounded query language.

## 15. Comparison with JSON:API and GraphQL

### 15.1. JSON:API

JSON:API standardizes resource objects, relationships, compound documents, and parameters like:

```text
GET /articles?include=author,comments.author&fields[articles]=title,body&fields[people]=name
```

`include` and `fields[TYPE]` in JSON:API carry spec-defined semantics tied to its representation format. Never label an arbitrary JSON API "JSON:API" merely because it uses `include` or `fields`.

### 15.2. GraphQL

GraphQL lets clients declare fields and nested selections in a query document:

```graphql
query OrderSummary($id: ID!) {
  order(id: $id) {
    id
    status
    totalMinor
    customer {
      id
      displayName
    }
  }
}
```

GraphQL provides a type system and built-in field selection, helping avoid unused fields. However, it **does not automatically solve** N+1 queries, data-level authorization, query depth/cost, caching, or resolver overfetching. You still need schemas, resolvers, batching, authorization, and resource bounds.

### 15.3. Are REST-Style `fields`/`expand` Enough?

| Criterion | REST-Style HTTP with `fields`/`expand` | GraphQL |
| --- | --- | --- |
| Field selection flexibility | Governed by API allowlists/param conventions. | Governed by schema selection sets. |
| Nested relationships | Governed by allowed expansion paths. | Governed by allowed schema graph and query limits. |
| HTTP caching | Leverages GET URIs/queries and cache directives naturally. | Often needs custom operation/query/transport caching. |
| Contract simplicity | Easy to govern when projections/expansions are finite. | Strong for diverse shapes, yet needs complexity management. |
| Security & N+1 | Must be enforced in backend. | **Must also** be enforced in resolvers/backend. |

Pick an API style based on integration goals, client needs, and operational maturity. **Never pick one believing a framework or protocol automatically protects performance and permissions.**

## 16. Client: Building Requests and Handling Responses Safely

JavaScript example:

```javascript
async function listPaidOrders(apiBase, token, cursor = null) {
  const url = new URL("/v1/orders", apiBase);
  url.searchParams.set("status", "paid");
  url.searchParams.set("sort", "-createdAt,id");
  url.searchParams.set("limit", "20");
  url.searchParams.set("fields", "id,status,totalMinor");
  url.searchParams.set("expand", "customer");
  if (cursor !== null) {
    url.searchParams.set("cursor", cursor);
  }

  const response = await fetch(url, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json, application/problem+json"
    }
  });

  if (!response.ok) {
    // Production: inspect Content-Type and parse Problem Details safely.
    throw new Error("HTTP " + response.status);
  }

  const data = await response.json();
  if (!Array.isArray(data.items) || !data.page) {
    throw new Error("Response does not match collection contract");
  }
  return data;
}
```

**Key notes:**

- `URL` and `URLSearchParams` handle query encoding cleanly without manual concatenation or double-encoding.
- Never require clients to construct next cursors from token internals; prefer `links.next` if provided.
- Unselected fields will be **absent** from the representation: clients must model schemas accordingly rather than defaulting absent fields to `null` or `0`.
- Even when `customer` expansion is requested, handle contracts for missing relationships or permission denials.
- Bound retries, timeouts, memory, and pages scanned; never page indefinitely when the UI needs only a handful of rows.

### 16.1. Do Not Confuse a Partial Representation with a Partial Update

`GET ...?fields=id,status` describes only a read projection. If a client takes that sparse object and sends it straight back in `PUT /orders/{id}`, the server may interpret PUT as a full replacement and wipe omitted fields. **Field selection is strictly a read optimization, not a safe-patch mechanism.** For partial updates, use PATCH with a proper media type/contract or PUT with a full defined representation, paired with `If-Match` preconditions where appropriate.

## 17. Server: Allowlist Implementation Model and Authorization

Illustrative TypeScript pseudocode, not a production library:

```typescript
const ORDER_FIELDS = new Set([
  "id", "status", "totalMinor", "currency", "createdAt", "customerId"
]);
const EXPANSIONS = new Set([
  "customer", "items", "items.product"
]);

function parseCommaList(raw: string | undefined): string[] | null {
  if (raw === undefined) return null;
  if (raw.trim() === "") throw badRequest("EMPTY_QUERY_PARAMETER");
  const values = raw.split(",").map((s) => s.trim());
  if (values.some((s) => !s)) throw badRequest("INVALID_QUERY_LIST");
  return [...new Set(values)];
}

async function listOrders(query: Query, auth: AuthContext) {
  const requestedFields = parseCommaList(query.fields)
    ?? ["id", "status", "totalMinor", "currency"];
  const expansions = parseCommaList(query.expand) ?? [];

  for (const field of requestedFields) {
    if (!ORDER_FIELDS.has(field)) throw badRequest("UNKNOWN_FIELD");
    if (!canReadOrderField(auth, field)) throw forbidden("FIELD_NOT_ALLOWED");
  }
  for (const expansion of expansions) {
    if (!EXPANSIONS.has(expansion)) throw badRequest("UNKNOWN_EXPANSION");
    if (!canExpandRelation(auth, expansion)) {
      throw forbidden("RELATION_NOT_ALLOWED");
    }
  }

  enforceQueryLimits({
    requestedFields, expansions, limit: query.limit
  });

  // Always bind tenant from auth; never trust client-supplied tenantId in query.
  const page = await orderRepository.findPage({
    tenantId: auth.tenantId,
    filter: validateFilter(query),
    sort: validateSort(query),
    limit: validateLimit(query.limit),
    cursor: validateCursor(query.cursor, auth)
  });

  // Production: batch-load related data, enforcing object-level permissions.
  const related = await loadPermittedRelationsBatched(
    page.items, expansions, auth
  );

  return {
    items: page.items.map((order) => projectOrder({
      order,
      fields: requestedFields,
      expansions,
      related,
      alwaysIncludeId: true
    })),
    page: {
      limit: page.limit,
      nextCursor: page.nextCursor
    }
  };
}
```

This snippet highlights **control boundaries**, omitting full helpers, SQL queries, transactions, cursor signing, schema checks, and nested fieldsets. In production:

- Validate query parameters before use; define repeated-parameter handling.
- Enforce authorization on resources **and on properties/relationships**.
- Never inject raw field names into SQL; map via approved expressions.
- Paginate the **primary resource** before joining one-to-many relations.
- Batch and deduplicate shared related IDs.
- Handle relations disappearing/mutating while assembling responses.
- Cap output size and timeouts—not just request body size.

### 17.1. Avoid Auto-Filling "Extra" Data on the Server

If a client selects `fields=id,status`, the server must not casually include `internalNotes` or the full `customer` object just because "the ORM already loaded it." **Projection must strictly govern what gets serialized**; storage optimization and read permissions are separate responsibilities.

## 18. Describing `fields`/`expand` in OpenAPI 3.1

The illustration below uses comma-separated query arrays modeled with `style: form` and `explode: false` in OpenAPI. Because the response **projection varies**, optional scalar fields cannot all be declared `required`.

```yaml
openapi: 3.1.0
info:
  title: Orders Query API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    get:
      summary: Query order list
      description: >
        fields selects order scalar fields; expand requests embedding
        supported relationships. Server always returns order id.
        limit bounds order count, not expanded items.
        Callers must be authorized for each requested field and relationship.
      parameters:
        - name: fields
          in: query
          required: false
          style: form
          explode: false
          description: >
            Comma-separated sparse fieldset. If omitted,
            server uses default projection. Invalid fields return 400.
          schema:
            type: array
            uniqueItems: true
            maxItems: 12
            items:
              type: string
              enum: [id, status, totalMinor, currency, createdAt, customerId]
        - name: expand
          in: query
          required: false
          style: form
          explode: false
          description: >
            Comma-separated relationship paths; max depth
            per contract. items.product implies items.
          schema:
            type: array
            uniqueItems: true
            items:
              type: string
              enum: [customer, items, items.product]
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          schema:
            type: string
          description: Opaque cursor from page.nextCursor/links.next.
      responses:
        "200":
          description: Result page, possibly containing zero orders
          content:
            application/json:
              schema:
                type: object
                required: [items, page]
                properties:
                  items:
                    type: array
                    items:
                      $ref: "#/components/schemas/OrderProjection"
                  page:
                    type: object
                    required: [limit, nextCursor]
                    properties:
                      limit:
                        type: integer
                      nextCursor:
                        type: [string, "null"]
        "400":
          description: Invalid field, expansion, or cursor
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "403":
          description: Unauthorized to query requested field or relationship
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    OrderProjection:
      type: object
      required: [id]
      properties:
        id:
          type: string
        status:
          type: string
        totalMinor:
          type: integer
        currency:
          type: string
        createdAt:
          type: string
          format: date-time
        customerId:
          type: string
        customer:
          type: object
          properties:
            id:
              type: string
            displayName:
              type: string
        items:
          type: array
          items:
            type: object
            properties:
              sku:
                type: string
              quantity:
                type: integer
    Problem:
      type: object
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
```

**Modeling limitations:** OpenAPI/JSON Schema describes which fields **may appear**, yet cannot enforce "if `fields` contains X then the response contains X," nor enforce per-role allowlists, expansion depth, SQL limits, or freedom from N+1. Those require `description`, examples, business rules, and **contract/integration tests**.

If using `fields[customer]` or nested fieldsets, declare them explicitly (e.g., using literal parameter name `fields[customer]`) rather than assuming tooling infers them from `fields`. For `items.product`, production schemas must specify full product summaries, nullability, child caps, and consistency—the excerpt above focuses on core principles.

## 19. End-to-End Contract Testing from Client to Database

| Scenario | Request / Condition | Expectation |
| --- | --- | --- |
| Default projection | No `fields`/`expand` | Returns only published default fields, no leaked relationships. |
| Sparse fieldset | `fields=id,status` | Contains `id`, `status`; other scalars do not leak in. |
| Unknown field | `fields=id,unknown` | Stable query error code, never silently ignored. |
| Sensitive field | `fields=internalMargin` | Unauthorized access blocked despite matching internal column name. |
| Expand one relation | `expand=customer` | Proper customer summary schema and permissions. |
| Nested expansion | `expand=items.product` | No N+1 explosion beyond design bounds; accurate data. |
| Excessive depth | `expand=customer.orders.items.product` | Rejected by allowlist/depth; no arbitrary recursion. |
| Large one-to-many | Order with thousands of items | Never truncated silently; errors or links to child pagination per contract. |
| Primary pagination | `limit=20&expand=items` | **20 orders** per limit, never multiplied/shortened by JOINs. |
| Empty page | Valid query with zero orders | `200` + `{"items":[]}` per schema. |
| Query altered mid-paging | Cursor created under filter A, used with filter B | Bound/rejected per policy; never mixes sets. |
| Stable ordering | Multiple orders sharing `createdAt` | Tie-breaker ensures deterministic paging under concurrency tests. |
| Cache variants | Two distinct fieldsets | Cache/`ETag` never serves wrong representation. |
| Tenant separation | Batch-expanding many related IDs | Never leaks customers or items from another tenant. |
| Proxy decoding | `fields[customer]` and repeated params | Gateway and API parse identically or reject ambiguity. |
| Backward compatibility | Adding fields / changing defaults | Key consumers continue passing contracts. |

### 19.1. Benchmarking Across Load Tiers

Do not test only one order. Measure pages of 1/20/100 orders, average and worst-case item counts, and common expansions. Track:

- Compressed and uncompressed response payload bytes.
- SQL query counts, rows examined, CPU, memory, and serialization time.
- p50/p95/p99 latency grouped by `fields`/`expand` shapes.
- Cache hit rate and hit ratio by canonical query variants.
- Rates of `UNKNOWN_EXPANSION`, `QUERY_COST_EXCEEDED`, and deadline exceeded.
- Round trips/pages required by clients to complete UI tasks.
- Overfetching and underfetching signals via privacy-preserving telemetry.

Shaving bytes while multiplying round trips or backend CPU 10× can make overall UX **slower**, even if individual responses look smaller.

## 20. Case Study: Fast Order List, Yet Bottlenecked Detail View

### 20.1. Problem

An admin app adds a screen showing 100 orders along with product names for all line items. The team changes:

```text
GET /v1/orders?limit=100
```

to:

```text
GET /v1/orders?limit=100&expand=customer,items.product
```

The backend implements expansion via ORM lazy loading: fetch 100 orders, then query customer, items, and each item's product sequentially. At 10 items per order, one request triggers thousands of DB operations and massive payloads. At peak traffic, latency spikes, the gateway returns `504`, and client retries amplify load.

### 20.2. Why Trimming `fields` Alone Wasn't Enough

The client tries `fields=id,status` while keeping `expand=items.product`. Root order fields shrink, yet child collections remain huge and N+1 persists. Moreover, `limit=100` bounds orders, not items.

### 20.3. Redesign

1. Clarify whether the screen needs a **summary** or every line item. If only "top 3 products," build a domain-meaningful summary/read model instead of masquerading as all items.
2. Publish `fields`/`expand` allowlists, a lean default projection, and max depth.
3. Cap page size and **cost budget** aligned with SLOs; reject unsupported queries.
4. Select primary order IDs first, then batch-load customers/items/products.
5. Expose paginated `GET /orders/{id}/items` for orders with many line items.
6. Preserve filter/sort/fields/expand in `links.next` and bind cursors to query and tenant.
7. Verify field/relationship authorization, caching policies, and per-projection `ETag`s.
8. Measure p95/p99, payload bytes, SQL query count, and client multi-request rates.

**Expected outcome:** list pages fetch only needed data; detail views load more on demand; N+1 disappears and relations are never silently truncated. This combines **contract design** with **query cost governance**.

## 21. Practice Exercises

**Exercise 1 — Filtering vs. projection.** What two things does `GET /orders?status=paid&fields=id,totalMinor` decide? Does it request only `status=paid` orders and only those two fields?

**Exercise 2 — One-to-many relationships.** A page returns 20 orders, each having 500 items. A client passes `expand=items`. Why isn't `limit=20` enough to keep payloads small? What contract would you propose?

**Exercise 3 — Forbidden field.** A regular client appends `fields=internalMargin`. If that column exists in the database, may the API return it? Which permissions must be checked?

**Exercise 4 — Nested expansion.** Compare `expand=customer` vs. `expand=items.product`. Which risks heavier N+1 or larger payloads, and what bounds apply?

**Exercise 5 — Fieldsets and expansion.** Under this lesson's contract, can `GET /orders/O-1?fields=id,status&expand=customer` return `customer` even though it is absent from `fields`? What if another API follows a stricter rule?

**Exercise 6 — Paging with JOINs.** SQL JOINs `orders` and `order_items` and applies `LIMIT 20` on the JOINed rows. Why can the page return fewer than 20 orders? Propose a better query sequence.

**Exercise 7 — Cursors.** A client received a cursor with `sort=-createdAt,id` and `status=paid`, then resends it with `status=cancelled`. What should the server do?

**Exercise 8 — Caching.** Response A has `fields=id,status`; response B has `fields=id,status,totalMinor&expand=customer`. A gateway strips query parameters when keying caches. What is the risk? Does `Vary` fix it automatically?

**Exercise 9 — Strong `ETag`s.** Two projections differ in bytes yet the server emits the same strong `ETag`. What goes wrong if a client reuses the validator on the wrong variant?

**Exercise 10 — Indirect leaks.** A sensitive field is omitted from response bodies, yet clients can still sort and filter by it. Can data leak?

**Exercise 11 — Overly costly query.** A client asks for expansion depth 5 when the contract caps depth at 2. Should the server silently drop depth 3+ and return `200`? Propose an error.

**Exercise 12 — GraphQL.** Does migrating the endpoint to GraphQL automatically eliminate N+1 and nested customer authorization issues? Why or why not?

<details>
<summary>Suggested Answers</summary>

1. `status=paid` filters **records**; `fields=id,totalMinor` selects **fields**. Under this contract, the server always appends `id` and returns matching orders, each holding only the selected scalar fields.
2. One page could embed 10,000 items. Cap or paginate child collections separately via links to `/orders/{id}/items` or a bounded preview flagged with `hasMore`; never silently truncate claiming completeness.
3. No. Check read permission on the order, property permission on `internalMargin`, tenant scope, and related objects. Non-public fields are rejected regardless of DB column existence.
4. `items.product` fans out across many items and products, risking worse N+1 and larger payloads than a single customer link—depending on data and implementation. Bound paths, depth, cardinality, cost, and use batching.
5. Yes, because the **illustrative contract lets expansion append fields**. Stricter APIs may require the relationship in `fields`; either choice must be documented explicitly rather than inferred from HTTP.
6. One order spans multiple JOIN rows, so `LIMIT 20` bounds **JOIN rows**, not 20 orders. Select 20 order IDs first via filter/sort/cursor, then batch-load relationships for those exact IDs.
7. Reject the cursor or treat as a new query per policy rather than continuing a pagination stream with altered filters. Cursors must bind to query context and permissions.
8. The gateway can serve wrong projections/relations or leak data. Queries belong to target URIs and cache keys; `Vary` governs request headers, not query parameters.
9. Strong validators assert byte-identical representations per HTTP semantics; byte-distinct projections must never share one strong entity tag. Generate validators per variant and test `304`.
10. Yes. Comparing order, result counts, or timing lets clients infer sensitive values. Authorization must cover filters, sorts, aggregates, and query outputs.
11. Never drop fields silently without warning. Return a structured error such as `400`/`422` with `EXPANSION_DEPTH_EXCEEDED` per contract, indicating how to narrow the request.
12. No. GraphQL only provides selection syntax and schemas; resolvers, batching, depth/cost bounds, and object/field-level authorization still must be built properly.

</details>

## 22. Provider and Consumer Checklist

1. **Define goals:** Which fields and relationships does each screen or integration workflow truly need?
2. **Separate concepts:** Filtering, sorting, pagination, field projection, and expansion each have distinct rules.
3. **Default projection:** What is returned when `fields` is omitted; which fields always appear; what schema do empty responses use?
4. **Field allowlist:** Are names, types, casing, unknown/duplicate handling, nested fieldsets, and max field counts published?
5. **Expansion allowlist:** Which paths are permitted, what are max depth/cardinality/cost, and are cycles blocked?
6. **Large relations:** Do 1:N relationships paginate separately or return explicitly flagged previews without silent truncation?
7. **Authorization:** Are object/field/relationship/nested checks enforced against trusted tenant/identity rather than query params?
8. **True cost:** Are N+1 queries, JOIN row multiplication, overload, and read-model choices addressed?
9. **Pagination:** Does `limit` count primary resources, and do cursors/next links preserve filter, sort, projection, expansion, and scope?
10. **Consistency:** Are expanded relations part of a shared snapshot or best-effort current reads, and how does that affect business logic?
11. **Caching:** Do cache keys preserve queries, and do `ETag`, `Vary`, and `Cache-Control` honor variants and permissions?
12. **Errors:** Do unknown fields, forbidden expansions, invalid cursors, and depth/cost limits return clear codes and remediation?
13. **Compatibility:** Will changing default projections, field names, or expansion shapes/limits break existing clients?
14. **Testing:** Are schemas, security, performance, pagination under concurrency, and gateway/DB behavior verified end-to-end?

## 23. References and Conclusion

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET, representations, status codes, validators, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache keys, freshness, `Vary`, and representation reuse.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI/query syntax, encoding, and request-target parsing.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured query errors with `application/problem+json`.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): query parameters, `style: form`, `explode: false`, and response schemas.
- [JSON:API — Fetching Includes](https://jsonapi.org/format/#fetching-includes) and [Sparse Fieldsets](https://jsonapi.org/format/#fetching-sparse-fieldsets): concrete standard semantics for `include` and `fields[TYPE]`.
- [GraphQL Specification](https://spec.graphql.org/October2021/): selection sets and fields in an alternative API paradigm.
- [OWASP API Security Top 10 (2023) — Broken Object Property Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/): risks of unauthorized property reads/writes.

**Key takeaway:** **Field selection** decides *which attributes* are returned; **relationship expansion** decides *which related resources* are embedded. Both trim round trips and excess data, yet invite N+1 queries, payload explosions, permission leaks, and pagination bugs if left unbounded. A reliable integration API publishes **allowlists, semantics, query budgets, pagination, permissions, errors, and compatibility rules**—never merely bolting `fields` or `expand` onto a URL.
