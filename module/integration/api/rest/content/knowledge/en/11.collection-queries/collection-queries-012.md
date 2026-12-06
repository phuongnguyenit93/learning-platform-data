# Complex Queries, Search Resources, and Choosing GET vs. POST

An e-commerce API starts simple with `GET /products?category=keyboard`. A few versions later, users want to combine text search, multiple categories, price ranges, stock availability, brands, nested `AND/OR/NOT` logic, pagination, and relevance sorting. The team debates: keep cramming every condition into the URL, send JSON inside a `GET` body, or switch to `POST /products/search`? And if a query takes minutes, does its result still fit inside one synchronous HTTP response?

This is a **collection query contract design** decision, not merely picking whichever HTTP method feels convenient to code. The API must clarify which resource is being accessed, query semantics, operation safety, cache rules, pagination stability, cost bounds, and read permissions. This lesson belongs to the **Collection Queries** chapter of the **INTEGRATION_API_REST** module, connecting URIs/resources, HTTP methods and status codes, OpenAPI, authentication, authorization, idempotency, and Java/Spring testing.

## 1. A collection query produces a resource representation

In REST APIs, the collection `/api/v1/products` represents a group of resources. A `GET` request asks for **a representation of that collection after filtering, sorting, and pagination**, for example:

```http
GET /api/v1/products?category=keyboard&minPrice=500000&maxPrice=2000000&sort=price_asc&limit=20 HTTP/1.1
Host: api.example.com
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{
  "items": [
    { "id": "prod-101", "name": "Keyboard A", "price": 650000 },
    { "id": "prod-102", "name": "Keyboard B", "price": 880000 }
  ],
  "nextCursor": null,
  "limit": 20
}
```

The cache header here only illustrates **when private caching for 30 seconds is genuinely permitted**; for sensitive data or volatile lists needing strong consistency, use `private, no-store` or another fitting policy.

A valid query matching zero results is still a **successful request**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "nextCursor": null,
  "limit": 20
}
```

**Never return `404 Not Found` merely because the result set is empty.** `404` applies when the target resource has no representation or is concealed per contract, such as looking up a non-existent search job ID. The collection itself still exists when `items=[]`.

### 1.1. Distinguishing filtering, search, sorting, and pagination

| Capability | Example | Contract questions to answer |
|---|---|---|
| **Filtering** | `status=PAID`, `minPrice=100000` | Exact or approximate match? How are types and time zones normalized? |
| **Full-text search** | `q=ban%20phim` | Tokenization, accent folding, fuzzy matching, synonyms? |
| **Sorting** | `sort=createdAt_desc` | Which fields and directions are allowed? Is there a tie-breaker for stability? |
| **Pagination** | `limit=20&cursor=...` | How are cursors bound to queries/sorts/tenants? Are snapshots stable? |
| **Projection** | `fields=id,name,price` | Which fields may clients request? Does it interact with authorization? |
| **Aggregation** | Order counts by status | Should it use a separate reporting endpoint? Must counts be real-time exact? |

Consistent parameter naming matters far more than hunting for a mythical universal "REST standard". HTTP prescribes no generic `sort`, `filter`, or `pageSize` names; those are **product contracts**.

## 2. How GET and POST differ in HTTP semantics

| Property | `GET` | `POST` |
|---|---|---|
| Method purpose | Retrieve the current representation of the target resource. | Ask the target resource to process submitted data according to its own semantics. |
| **Safe** per HTTP | Yes: client requests no application state changes. | **Not classified as safe** in HTTP semantics, even when the server executes a read-only search. |
| **Idempotent** per HTTP | Yes. | Not by default. Requires explicit safeguards if POST creates jobs or records. |
| Caching | Broadly supported by HTTP caches depending on headers/auth. | Cacheable only under narrow HTTP rules; real-world proxy/cache support is limited. |
| Passing criteria | Typically via URI query parameters. | Supports structured JSON in the request body. |
| Sharing/bookmarking | Easy to copy and share a parameterized URL. | Body does not live in the URL; requires saved searches or dedicated URIs to share. |
| Info exposure risks | Query strings appear in browser history, access logs, telemetry, Referer headers per policy. | Bodies can also land in logs, traces, or analytics if misconfigured; not automatically secret. |
| Automatic retries | Clients/intermediaries treat GET as safe to retry per policy. | Must not blindly retry if POST might create resources/jobs or cause side effects. |

A `POST /products/search` that returns results without **writing business records** is still practical, yet HTTP intermediaries cannot automatically infer it is safe/idempotent like `GET`. The contract must explain safe retry behavior, especially if searches log jobs or consume significant compute.

### 2.1. Why avoid sending a request body with GET?

Although some HTTP libraries allow attaching a body to GET, HTTP Semantics defines **no general meaning** for GET content. Proxies, caches, gateways, and servers may strip or reject GET bodies, and they introduce interoperability and security hazards across intermediaries. Therefore:

```http
GET /api/v1/products HTTP/1.1
Content-Type: application/json

{"categories": ["keyboard"], "price": {"min": 500000}}
```

**Do not choose this design for a public contract.** Keep concise criteria in GET query strings; when nested JSON is required, use a well-contracted POST or persist queries as GETtable search resources.

### 2.2. URL length has no universal threshold

No single URL size cap holds across all browsers, reverse proxies, WAFs, CDNs, gateways, and web servers. A large query carrying hundreds of IDs, deeply nested OR expressions, or long text strings can fail before reaching your application, triggering `414 URI Too Long` at whichever hop rejects it.

Never assume 8 KB, 16 KB, or 64 KB URIs work everywhere. **Verify your actual network path**, publish explicit limits, and adopt POST JSON once expressions outgrow readable URLs.

## 3. GET vs. POST decision matrix

| Requirement | Typically suitable choice | Reason / condition |
|---|---|---|
| A few filters, keyword search, standard pagination | **`GET /products?...`** | Shareable, cacheable, easy to debug; GET is safe/idempotent. |
| Bounded filters needing repeated values | **GET with repeated query params** | E.g., `status=PAID&status=SHIPPED`; adopt one consistent parsing rule. |
| Multi-level `AND/OR/NOT` trees, hundreds of predicates, large JSON | **`POST /products/search`** or search-request resource | Request body schemas, validation, and caps beat unreadable URLs. |
| Criteria containing sensitive data | **Keep out of URLs**; POST if contract permits | HTTPS protects transport, yet **bodies still need redaction**, access controls, and retention rules. |
| Sharing or saving complex queries for reuse | **`POST /saved-searches` → `201` + `Location`; then GET by ID** | Turns the search into an identified resource with owner, tenant, lifecycle, and permissions. |
| Long-running queries or large file exports | **POST creating search job → `202` + status URI** | Decouples acceptance from execution/download; adds timeouts, TTLs, and job states. |
| Publicly cacheable results with compact URIs | **GET** | Native HTTP caching ecosystem support. |
| Triggering writes or bulk updates | **POST/PATCH/PUT/DELETE per resource** | No longer a read query; never disguise state mutations inside GET. |

**Practical rule:** start with GET for short, safe, representational queries; switch to POST only when **expression complexity, payload size, confidentiality, or search lifecycle** demands it. Neither "every search must be POST" nor "REST only searches with GET" is true.

```mermaid
flowchart TD
  Start[Start: need a collection query] --> Write{Does request intentionally mutate data?}
  Write -- Yes --> Other[Design resource command with proper method]
  Write -- No --> Long{Long / complex query / needs body schema?}
  Long -- No --> Get[GET collection with query params]
  Long -- Yes --> Need{Need to save, share, or run async?}
  Need -- No --> Post[POST search endpoint, returns 200 results]
  Need -- Save/Share --> Saved[POST saved-searches, returns 201 + Location]
  Need -- Long-running --> Job[POST search-jobs, returns 202 + status URI]
  Get --> Check[Specify pagination, permissions, cache, and bounds]
  Post --> Check
  Saved --> Check
  Job --> Check
```

## 4. Designing GET for collection queries

Example listing user orders:

```http
GET /api/v1/orders?status=PAID&status=SHIPPED&sort=createdAt_desc&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

The contract must clarify:

- Repeated `status` values combine via OR, e.g., `status IN (PAID, SHIPPED)`, never implicitly AND.
- Distinct filter criteria such as `minTotal` and `maxTotal` combine with status via AND when documented.
- `sort` accepts only an allowlist such as `createdAt_desc`, `createdAt_asc`, `total_desc`; never raw SQL column names.
- `limit` defaults to 20, max 100; 0, negative, or oversized values return documented input errors.
- With `cursor`, clients must preserve filters, permissions, and sort order per cursor policy.
- Zero matches return `200` with an empty array, not 404.

### 4.1. Query string encoding conventions

URLs have reserved characters; percent-encode query values properly. Spaces in keywords encode as `q=ban%20phim`; literal `&` inside values must be encoded so parsers do not split parameters prematurely.

HTTP libraries provide safe URI/query builders—use them instead of string concatenation. Never randomly mix `category=1,2`, `category[]=1&category[]=2`, and `category=1&category=2` across endpoints; pick **one explicit parsing convention**.

### 4.2. Projections and sensitive fields

If supporting `fields=id,total,status`, the server must still **authorize each field**. Sending `fields=internalNote,customerPhone` must never bypass field permissions. For distinct client shapes, dedicated representations/BFFs or fixed schemas can work better than arbitrary column selection.

## 5. Designing POST search when structured JSON is needed

Example order-filtering UI with nested condition groups:

```http
POST /api/v1/orders/search HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{
  "filter": {
    "all": [
      { "field": "createdAt", "operator": "gte", "value": "2026-11-01T00:00:00Z" },
      {
        "any": [
          { "field": "status", "operator": "in", "value": ["PAID", "SHIPPED"] },
          { "field": "totalAmount", "operator": "gte", "value": 2000000 }
        ]
      }
    ]
  },
  "sort": [
    { "field": "createdAt", "direction": "desc" },
    { "field": "id", "direction": "desc" }
  ],
  "page": { "limit": 20 }
}
```

Response for synchronous search without persisting a search resource:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "id": "ord-901", "status": "PAID", "totalAmount": 2500000 }
  ],
  "limit": 20,
  "nextCursor": null
}
```

Here `/orders/search` acts as a **query processor for the orders collection**, using POST for its structured JSON expression. It neither creates an order, expands permissions, nor performs business writes. Because HTTP treats POST as non-safe/non-idempotent by default, give clients clear retry guidance when requests time out.

### 5.1. Defining a bounded query language

Never pass raw SQL/JPQL, class names, script expressions, or unbounded DSLs from clients to the backend. Build a **finite query schema**:

| Component | Allowed examples | Constraints to enforce |
|---|---|---|
| Fields | `status`, `createdAt`, `totalAmount` | Endpoint/role allowlist; never let clients target internal `tenant_id` to switch context. |
| Operators | `eq`, `in`, `gte`, `lte`, `contains` | Permit only operators compatible with the field's data type and indexes. |
| Logical combinators | `all` (AND), `any` (OR) | Cap tree depth and total node count. |
| Values | Enums, amounts, ISO 8601 dates, bounded text | Validate types, lengths, ranges, encoding; use bind parameters. |
| Sorting | Allowlisted field + asc/desc pairs | Unique tie-breaker ensuring predictable pagination. |
| Pagination | `limit` + `cursor` | Cap page size; bind cursor to query and tenant. |

**Illustrative** technical policy: max 30 filter nodes, max depth 4, max 50 values per `in`, max 200 chars per text value, max `limit` 100. Measure real datasets, indexes, and product needs before locking down numbers.

### 5.2. Processing order for a search request

1. Authenticate caller and derive tenant/role from trusted context.
2. Validate JSON schema, payload size, node count, depth, and allowlisted fields/operators.
3. Enforce role-based data access and cost limits; reject restricted fields before querying.
4. Translate validated AST/expressions into a parameterized query builder.
5. Attach **tenant predicates and object-level authorization** at the data-access layer; never trust client-sent `tenantId`.
6. Execute with timeout/cost guardrails; emit metrics by normalized query template without logging sensitive raw text.
7. Return results, pagination, and error codes per contract.

**Warning:** a "read-only" `POST` search can still incur huge CPU/DB costs. Not writing data does not make a query operationally safe. Rate limits and query budgets are core parts of the service contract.

## 6. When the query itself is an identified resource

An API can turn search criteria into a **saved search resource** so users can name, share, re-run, manage, or delete it:

```http
POST /api/v1/saved-searches HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "name": "High-value monthly orders",
  "filters": {
    "statuses": ["PAID", "SHIPPED"],
    "minTotal": 2000000
  },
  "sort": "createdAt_desc"
}
```

```http
HTTP/1.1 201 Created
Location: /api/v1/saved-searches/srch-42
Content-Type: application/json

{
  "id": "srch-42",
  "name": "High-value monthly orders",
  "owner": "user-7",
  "status": "ACTIVE"
}
```

From here, `GET /api/v1/saved-searches/srch-42` reads the **query definition**, while `GET /api/v1/saved-searches/srch-42/results?limit=20` executes and fetches current results. Both require separate authorization:

- **Query definition:** name, criteria, owner, sharing settings, and retention TTL.
- **Query results:** computed under the **calling user's permissions at execution time**, never granting access simply because they hold the saved search link.

A user shared on Tenant A's saved search does not automatically gain permission to read A's orders. Results must respect the caller's membership, roles, and tenant. If a saved search embeds sensitive criteria, reading the definition itself requires authorization.

### 6.1. Why does creating a saved search use POST and 201?

Because the request **creates a resource with a lifecycle**, `POST /saved-searches` is natural. `201 Created` with `Location` informs the client of the new resource's URI. If a client retries POST after a timeout, it could create **duplicate saved searches**; support `Idempotency-Key` or unique client operation IDs when retries are expected.

By contrast, synchronous `POST /orders/search` creates no stored resource and normally returns `200`. Never return `201` when no resource was created per contract.

## 7. Long-running searches: designing asynchronous search jobs

When queries scan tens of millions of records, compute heavy reports, or export large files, holding HTTP connections open for minutes causes timeouts and resource exhaustion. Instead, create a **search job**:

```http
POST /api/v1/search-jobs HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
Idempotency-Key: 7460b2d2-69cf-433f-b3a7-0c3d29e38276
Content-Type: application/json

{
  "resource": "orders",
  "filter": {
    "statuses": ["PAID", "SHIPPED"],
    "createdFrom": "2026-11-01T00:00:00Z"
  },
  "output": "CSV"
}
```

```http
HTTP/1.1 202 Accepted
Location: /api/v1/search-jobs/job-870
Content-Type: application/json
Cache-Control: no-store
Retry-After: 3

{
  "jobId": "job-870",
  "status": "PENDING",
  "statusUrl": "/api/v1/search-jobs/job-870"
}
```

`202 Accepted` means **accepted for processing**, not yet finished or guaranteed to succeed. `Location` and `Retry-After` here are **deliberate API conventions**, not HTTP natively managing a queue. Emit `Retry-After: 3` only when the server has a real polling-interval recommendation; clients should use backoff/jitter and never poll indefinitely.

Polling status:

```http
GET /api/v1/search-jobs/job-870 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "jobId": "job-870",
  "status": "COMPLETED",
  "resultUrl": "/api/v1/search-jobs/job-870/result",
  "expiresAt": "2026-11-19T09:00:00Z"
}
```

```mermaid
sequenceDiagram
  participant C as Client
  participant API as Search API
  participant DB as Job Store
  participant W as Query Worker
  C->>API: POST /search-jobs + query + Idempotency-Key
  API->>API: Auth, tenant, schema, and cost checks
  API->>DB: Save PENDING job with deduplication key
  API-->>C: 202 Accepted + Location
  W->>DB: Claim job and transition to RUNNING
  W->>W: Execute tenant-scoped query with resource caps
  W->>DB: Save result metadata + COMPLETED/FAILED
  C->>API: GET /search-jobs/{id}
  API->>DB: Verify owner/tenant and status
  API-->>C: 200 + status / authorized resultUrl
```

Jobs require **owner, tenant, TTL, quotas, timeouts, FAILED/CANCELLED states, result-read permissions, and artifact cleanup**. Workers must handle retries/idempotency to prevent duplicate jobs on client disconnects. Output files may be even more sensitive than raw queries: download URLs must never grant permanent unauthenticated access or be guessable across tenants.

## 8. Paginating results: offset and cursor

Complex queries often match many records; never dump everything in one response.

| Pagination style | Example | Pros | Trade-offs |
|---|---|---|---|
| **Offset/limit** | `?offset=40&limit=20` | Simple, easy to jump to page N. | Large offsets are costly; mid-traversal inserts/deletes cause duplicates or skips. |
| **Cursor/keyset** | `?limit=20&cursor=ey...` | Fits large, rapidly changing sets with stable sorts. | Hard to jump to arbitrary page N; needs cursor schemas, tamper protection, and expiration. |
| **Snapshot/pit** | Cursor bound to snapshot or search-index point-in-time | Keeps view steady over a bounded window. | Increases snapshot storage, TTL, and operational cost. |

### 8.1. Illustrative keyset pagination SQL

Using PostgreSQL, paginated by `created_at DESC, id DESC`, restricted to the verified tenant:

```sql
-- Illustrative query with named parameters; real adapter binds typed values.
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND status = :verified_filter_status
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

On page 1, **omit** the cursor condition `(created_at, id) < (...)`; subsequent pages pass keys from the previous page's final row. Fetch `limit + 1` rows to detect whether more pages exist. This assumes `created_at` and `id` are non-NULL with matching comparison order. Other sorts require matching predicates; sorting by relevance scores or mutable values requires assessing stability or using snapshots.

For multiple statuses or OR groups, build queries via a parameterized query builder with strict logical parentheses; never take raw SQL from JSON.

### 8.2. Cursors must bind context

A safe cursor should carry or bind:

- Continuation position: sort-key tuple and fields needed to resume.
- **Canonicalized query fingerprint** and sort order so cursors cannot cross to different criteria.
- Tenant, actor, or scope per policy, preventing Tenant A's cursor from serving Tenant B.
- Schema/algorithm version and expiration timestamp.
- Signature/MAC or server-side opaque ID to prevent tampering; encrypt if payloads hold non-disclosable data.

**Base64 is not security encryption.** Never stuff raw queries containing PII/secrets into Base64 cursors assuming clients cannot inspect them. Return `400` (`INVALID_CURSOR`) on corrupt/invalid cursors, a distinct code for expired cursors if contracted, and deny missing permissions independently.

Across multiple calls of the same query, underlying data may change. **Keyset pagination alone does not guarantee a consistent snapshot**; document expectations for new, edited, or deleted rows during traversal.

## 9. Caching: GET's advantage and POST's limits

For GET, the HTTP ecosystem supports conditional caching:

```http
GET /api/v1/products?category=keyboard&sort=price_asc HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "products-keyboard-v37"

{"items": [{"id": "prod-101", "name": "Keyboard A"}]}
```

Once stale, the client revalidates with its ETag:

```http
GET /api/v1/products?category=keyboard&sort=price_asc HTTP/1.1
Host: api.example.com
If-None-Match: "products-keyboard-v37"
```

If the representation is unchanged:

```http
HTTP/1.1 304 Not Modified
ETag: "products-keyboard-v37"
Cache-Control: public, max-age=60
```

`304` carries no response body. The ETag must accurately represent **the selected representation**—including query, sort, permissions, and underlying data. This example applies strictly to **identical public catalogs**; never set `Cache-Control: public` on personal or tenant-scoped results.

### 9.1. Caching authenticated queries

For tenant-scoped `GET /orders`, use `Cache-Control: private` when client-side caching is permitted, or `Cache-Control: no-store` when forbidden. `Vary` and cache keys distinguish allowed variants yet **never replace authorization checks**. Shared caches must be configured never to replay private responses across accounts; default safely.

### 9.2. Can POST search be cached?

HTTP specifies conditions under which certain POST responses can be cached with explicit freshness metadata and `Content-Location`; however, browser, proxy, and CDN support for caching POST bodies **is far less common than for GET**. Never assume adding `Cache-Control: max-age=60` makes CDNs cache a JSON-body POST request.

When complex search results must be bookmarkable and URI-cacheable:

1. Save the search definition or create an identified search snapshot via POST.
2. Return `201 Created` and `Location` pointing to the new resource.
3. Let clients use GET to retrieve the search resource/results under explicit permissions and cache rules.

In some flows, servers respond to POST with `303 See Other` pointing to a GET URI, requiring proper target URL design and access checks; 303 is not a blanket solution for all POST searches.

## 10. Security and tenant boundaries

Exposing complex queries raises not only SQL injection risks, but also **dropping authorization inside filter branches**:

| Threat | Example | Mandatory control |
|---|---|---|
| Query injection | Client sends `sort="id;DROP TABLE..."` or script expressions | Allowlist fields/operators, bind parameters, never concatenate raw SQL/JPQL. |
| Cross-tenant access | User A sends `tenantId=B` in JSON body | Derive tenant from verified session/token and membership; enforce across all query branches. |
| Misplaced filter precedence | `(tenant=A AND status=PAID) OR status=SHIPPED` | Wrap all user conditions inside `tenant=A AND ( ... )` so OR branches never escape scope. |
| Data probing via counts/facets | `items` filtered properly yet `totalCount` counts B's orders | Apply identical authorization to items, counts, suggestions, facets, and aggregations. |
| Sorting by secret fields | Sorting by internal `riskScore` despite omitting it from JSON | Permit sorting/projection strictly on approved fields to prevent side channels. |
| Sensitive keywords in URLs | Query holds emails, phone numbers, private notes | Keep sensitive data out of URLs; enforce log redaction and retention even on POST. |
| Tampered or replayed cursors | Reusing A's cursor for B | Bind cursors to query, tenant, actor/scope, and signature/TTL. |
| Guessing search job IDs | User B calls `/search-jobs/job-A` | Check owner/tenant on status, result, and download endpoints—not just at creation. |
| Query-based DoS | Nested ORs, deep joins, expensive regex, leading wildcards | Cap depth/predicate counts, timeouts, rate limits, query budgets, and index properly. |

### 10.1. SQL tenant guards cannot rely on UI

A classic bug:

```sql
-- WRONG: Trailing OR branch can return records outside tenant A.
WHERE tenant_id = :tenant_a AND status = 'PAID'
   OR status = 'SHIPPED';

-- STRUCTURALLY CORRECT: tenant guards the entire group.
WHERE tenant_id = :verified_tenant_id
  AND (status = 'PAID' OR status = 'SHIPPED');
```

Beyond the tenant predicate, enforce object-level permissions (e.g., user sees only assigned stores). Database RLS serves as defense in depth; never strip service-layer permissions or let the application role run with `BYPASSRLS`.

### 10.2. Permissions on query-generated resources

Saved searches, search jobs, CSV reports, cached results, snapshots, and download URLs are **new resources with their own lifecycles**. Classify them by sensitivity and enforce owners/tenants, read/delete permissions, TTLs, auditing, and retention policies. Deleting a saved search does not delete underlying records; deleting temporary results may require purging files, object versions, and caches per policy.

## 11. Execution cost: valid expressions can still be very expensive

Schema-valid queries can still exhaust resources when:

- Wide `OR` branches defeat index scans.
- `contains` or leading wildcards force full table scans.
- `OFFSET 500000` forces the database to skip huge row counts.
- Sorting on unindexed columns or sorting huge intermediate sets.
- Multi-table `JOIN`s multiply rows and create duplicates.
- Exact `COUNT(*)` scans massive matching datasets.
- Fuzzy/vector search and facets incur far higher cost than exact-match filters.

### 11.1. Multi-layer guardrails

| Layer | Limits required | Check examples |
|---|---|---|
| API Gateway | Request size, rate, connection timeouts, auth | Oversized bodies return 413; quota breaches return 429. |
| Validation | Field count, tree depth, operators, IN list sizes, text length | Clear `400`/`422` classification. |
| Query Planner | Indexed path allowlists, cap costly joins/aggregations | Reject or offload to async search jobs based on cost estimates. |
| Database/Search | Statement timeout, pool caps, memory quotas, circuit breakers | Keep one heavy query from starving other tenants. |
| Pagination | Page size, cursor TTL, deep-offset caps | Prevent uncontracted full-table scraping. |
| Job Worker | Per-tenant concurrency, runtime limits, quotas, artifact TTL | Fair queuing, cancellation, and stuck-job detection. |

Metrics to track: P50/P95/P99 latency by query type, rows scanned vs. returned, timeout rates, cache hits, query fan-out, CPU/memory, queue wait, network egress, and cost per successful search. Never put raw PII queries into high-cardinality metric labels.

### 11.2. Choosing transactional source vs. search index

Orders needing strong consistency for status transitions should read from the transactional DB; large-scale full-text search and aggregations can use an asynchronously updated **search index**.

| Query source | Benefits | Trade-offs |
|---|---|---|
| Transactional DB | Close to source of truth; great for exact indexed filters | Complex text searches and aggregations compete with write workloads. |
| Search engine/index | Full-text, relevance, facets, complex filters, independent scaling | Eventual consistency, sync/rebuild overhead, tenant & index-level security. |
| Data warehouse/analytics | Massive-scale aggregations | Sync lag and job cost; unsuitable for real-time transactional responses. |

When using asynchronous indexes, publish expected sync lag and handle recently deleted records still lingering in the index. **Never let search results expose content whose permissions were revoked**, even if the index lags behind.

## 12. Choosing HTTP status codes and errors for search APIs

| Situation | Typical status | Notes |
|---|---|---|
| Valid search/GET, with or without hits | **`200 OK`** | `items` array may be empty. |
| Saved search created | **`201 Created`** | Includes `Location` pointing to new resource. |
| Background search job accepted | **`202 Accepted`** | Includes job URI/status; not yet finished. |
| Bad JSON syntax, invalid query param type, tampered cursor | **`400 Bad Request`** | Specific application error code, never exposing parser internals. |
| Valid JSON yet unsupported filter/combination | **`422 Unprocessable Content`** if contracted | Can consistently use 400; decide upfront. |
| Missing or invalid token | **`401 Unauthorized`** | Include appropriate `WWW-Authenticate`. |
| Valid token yet unauthorized for fields/resources | **`403 Forbidden`** | Do not disclose secret field names or other tenants. |
| Missing or concealed saved search / job ID | **`404 Not Found`** | Distinct from `items=[]`. |
| State conflict on saved search or job | **`409 Conflict`** | E.g., completed job cannot be canceled per policy. |
| Request body too large | **`413 Content Too Large`** | Enforced by request-receiving component. |
| URI too long | **`414 URI Too Long`** | May be rejected by gateway/proxy before app layer. |
| Quota exceeded | **`429 Too Many Requests`** | Optionally include `Retry-After`. |
| Search backend temporarily unavailable | **`503 Service Unavailable`** | Never fake empty results when the index is down. |

Use **Problem Details** (`application/problem+json`, RFC 9457) with stable machine-readable error codes:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/unsupported-search",
  "title": "Unsupported search query",
  "status": 422,
  "detail": "One or more search conditions are not supported.",
  "code": "SEARCH_FILTER_NOT_SUPPORTED",
  "errors": [
    {
      "pointer": "/filter/all/1/any/0/operator",
      "code": "OPERATOR_NOT_ALLOWED",
      "message": "This operator is unavailable for the selected field."
    }
  ]
}
```

`code` and `errors` are **API-defined extensions**, not mandatory RFC fields. On permission failures, never list internal column names or fields visible only to other tenants. On `429`, `503`, and search jobs, clients need proper backoff; never infinitely retry POSTs that might mint new jobs.

## 13. Java/Spring Boot examples for GET and POST search

Examples use **Spring Boot 3, Spring MVC, Jakarta Validation, and Spring Security**. Code focuses on the HTTP contract; `OrderSearchService`, `SearchPage`, and `OrderSummary` are application abstractions to implement. Do not treat them as complete compilable programs without supporting classes and security setup.

### 13.1. Validated POST DTO

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;

public record OrderSearchRequest(
    @NotNull @Valid OrderFilters filters,
    @Min(1) @Max(100) Integer limit,
    @Pattern(regexp = "createdAt_desc|createdAt_asc|total_desc|total_asc")
    String sort,
    String cursor
) {
    public record OrderFilters(
        @Size(max = 10)
        List<@Pattern(regexp = "PENDING|PAID|SHIPPED|CANCELLED") String> statuses,
        Instant createdFrom,
        Instant createdTo,
        Long minTotal,
        Long maxTotal
    ) {}
}
```

This DTO models **a fixed structured subset** of complex queries: status list, date range, and total range. It does not handle the arbitrary nested `all/any` tree from Section 5; recursive filters require an AST model with depth validators, field/operator allowlists, and dedicated tests. Never reflectively map JSON into SQL.

`@Min`/`@Max` do not validate cross-field relationships like `minTotal <= maxTotal` or `createdFrom <= createdTo`; enforce cross-field checks in services/validators. Null `limit`/`sort` can fall back to documented defaults like `20` and `createdAt_desc`.

### 13.2. Controller exposing both entrypoints

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Pattern;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@Validated
@RestController
@RequestMapping("/api/v1/orders")
public class OrderSearchController {
    private final OrderSearchService searchService;

    public OrderSearchController(OrderSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping
    public ResponseEntity<SearchPage<OrderSummary>> list(
            @RequestParam(required = false)
            @Pattern(regexp = "PENDING|PAID|SHIPPED|CANCELLED") String status,
            @RequestParam(defaultValue = "20")
            @Min(1) @Max(100) int limit,
            @RequestParam(required = false) String cursor,
            Authentication authentication) {

        var filters = new OrderSearchRequest.OrderFilters(
            status == null ? List.of() : List.of(status),
            null, null, null, null);
        var query = new OrderSearchRequest(
            filters, limit, "createdAt_desc", cursor);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(searchService.search(authentication, query));
    }

    @PostMapping(path = "/search",
                 consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<SearchPage<OrderSummary>> search(
            @Valid @RequestBody OrderSearchRequest query,
            Authentication authentication) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(searchService.search(authentication, query));
    }
}
```

The snippet deliberately sets `Cache-Control: no-store` for user order data. Both GET and POST route through a shared service/policy so semantics stay consistent. In real APIs:

- Security filters must verify tokens/sessions and required scopes, e.g., `SCOPE_orders:read`; security layers handle `401/403`.
- The search service **must derive tenant and permissions** from `Authentication`, never trusting body/query tenant parameters.
- Cursors must verify signatures, TTLs, and query fingerprints; lists, bounds, and date spans need service-layer validation even when DTOs carry annotations.
- Cap runtime, query cost, and output sizes; never let clients inject arbitrary `sort` strings into SQL.
- Map validation/exceptions to Problem Details and test actual status codes. `@Validated` method-parameter error behavior depends on Spring version/config; never guess 400 without testing.

### 13.3. Underlying SQL/query builder must be bounded

Illustrative parameterized SQL after the service verifies tenant, status, and cursor:

```sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND status = :validated_status
  AND (created_at, id) < (:cursor_time, :cursor_id)
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

Omit the cursor predicate on page 1. Multi-filter query builders append clauses and bind typed parameters; note this named-parameter SQL cannot be passed verbatim to raw JDBC `PreparedStatement` (which uses `?` placeholders). For complex queries, use JPA Criteria API, Specifications, jOOQ, QueryDSL, or similar builders suited to project scale—never concatenating client `field`/`operator` strings into SQL.

Design indexes around real queries: e.g., PostgreSQL searches here benefit from `(tenant_id, status, created_at DESC, id DESC)`. Inspect execution plans, selectivity, and write/storage cost before adding numerous indexes.

## 14. OpenAPI 3.1 for GET list and POST search

Condensed schema clearly distinguishing both contracts:

```yaml
openapi: 3.1.0
info:
  title: Orders Search API
  version: 1.0.0
paths:
  /api/v1/orders:
    get:
      summary: List visible orders with simple filters
      security:
        - bearerAuth: []
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [PENDING, PAID, SHIPPED, CANCELLED]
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
          schema:
            type: string
      responses:
        "200":
          description: Page of orders visible to the caller, possibly empty
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
        "400":
          description: Invalid query parameters or cursor
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "401":
          description: Missing or invalid authentication
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: Caller lacks permission
        "429":
          description: Search quota exceeded
  /api/v1/orders/search:
    post:
      summary: Search visible orders with structured filters
      description: Computes results synchronously without saving a search.
      security:
        - bearerAuth: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/OrderSearchRequest"
      responses:
        "200":
          description: Search completed, possibly with zero matches
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
        "400":
          description: Invalid request shape or syntax
        "401":
          description: Missing or invalid authentication
          headers:
            WWW-Authenticate:
              schema:
                type: string
        "403":
          description: Insufficient permission
        "422":
          description: Unsupported search filter
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "429":
          description: Search quota exceeded
        "503":
          description: Search temporarily unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    OrderSearchRequest:
      type: object
      required: [filters]
      properties:
        filters:
          type: object
          properties:
            statuses:
              type: array
              maxItems: 10
              items:
                type: string
                enum: [PENDING, PAID, SHIPPED, CANCELLED]
            createdFrom:
              type: string
              format: date-time
            createdTo:
              type: string
              format: date-time
            minTotal:
              type: integer
            maxTotal:
              type: integer
        limit:
          type: integer
          minimum: 1
          maximum: 100
          default: 20
        sort:
          type: string
          enum: [createdAt_desc, createdAt_asc, total_desc, total_asc]
          default: createdAt_desc
        cursor:
          type: string
    OrderPage:
      type: object
      required: [items, limit]
      properties:
        items:
          type: array
          items:
            type: object
            required: [id, status, totalAmount]
            properties:
              id:
                type: string
              status:
                type: string
              totalAmount:
                type: integer
        limit:
          type: integer
        nextCursor:
          type:
            - string
            - "null"
    ApiProblem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
```

The OpenAPI above specifies a single `status` on `GET` and an array `statuses` on `POST`. If adopting repeated GET parameters as in Section 4, update the parameter schema to an array with `style: form, explode: true` and align the controller and tests. **Documentation, server code, and SDKs must share the exact same contract** rather than assuming capabilities from earlier examples.

For saved searches and search jobs, add corresponding POST/GET paths, `201/202`, `Location`, job states, retention, and operation-resource security; this condensed OpenAPI focuses on comparing the two synchronous search paths.

## 15. Contract, security, and performance testing

### 15.1. Recommended test matrix

| Code | Scenario | Outcome to verify |
|---|---|---|
| GET-01 | No parameters | 200 with default sort/page, only authorized resources. |
| GET-02 | Valid filter with zero matches | 200 with `items=[]`; never 404. |
| GET-03 | `limit=0` or `limit=100000` | 400/422 per contract; never executes unbounded query. |
| GET-04 | URL exceeds gateway limit | 414 at appropriate component; never 500 or internal info. |
| GET-05 | Keywords with `&`, Vietnamese accents, encoded chars | Parsed cleanly; never splits parameters erroneously. |
| GET-06 | GET with JSON body | Body ignored for filtering; optionally rejected per policy. |
| POST-01 | Valid complex JSON filter | 200, exact AND/OR logic, deterministic sorting. |
| POST-02 | Filter uses disallowed field/operator | 400/422 with stable code, never leaks DB column names. |
| POST-03 | Depth or predicate count exceeds cap | Rejected by schema/quota before querying. |
| POST-04 | Oversized body | 413 without exhausting memory/CPU. |
| POST-05 | Synchronous search re-sent | Creates no orders or search jobs; results differ only if data mutated. |
| AUTH-01 | Missing token on protected API | 401 with `WWW-Authenticate`. |
| AUTH-02 | Actor lacks order-read permission | 403; leaks no items, facets, or counts. |
| TEN-01 | Tenant A sends `tenantId=B` or OR branch for B | Zero B data/counts/previews; tenant isolation holds. |
| TEN-02 | Sort/projection on secret field | Rejected or stripped per policy; no ordering side channel. |
| PAGE-01 | Two sequential pages sorted `createdAt DESC, id DESC` | Zero duplicates on static data, accurate cursor position. |
| PAGE-02 | Using A's cursor for B or changing filter/sort | Cursor rejected; zero data leakage. |
| PAGE-03 | Mid-traversal inserts/deletes | Matches published consistency guarantee, never claims unsupported snapshot. |
| SAVE-01 | Saved search created | 201 + `Location`, scoped owner/tenant and separate read check. |
| JOB-01 | Search job created then polled | 202 + URI, PENDING → COMPLETED/FAILED, scoped polling permissions. |
| JOB-02 | Retry POST job with same idempotency key | Creates no duplicate job; mismatched payload fails conflict per contract. |
| CACHE-01 | GET public resource with ETag | Returns 304 when unchanged; empty body on 304. |
| CACHE-02 | Private order query through shared cache | Zero leakage across users/tenants. |
| PERF-01 | Huge OR/IN, high offset, unindexed sort | Latency, query cost, and quotas stay bounded; metrics/traces emitted. |

Tests must inspect **real DB data, query plans, logs, status/headers, and operation states**, not just response field counts. Tenant tests require at least two tenants with distinguishable data and multi-tenant users holding differing roles.

### 15.2. MockMvc examples for GET and POST

With `spring-security-test`, test both routes using mocked JWTs and serializers:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderSearchContractTest {
    @Autowired MockMvc mvc;

    @Test
    void simpleGetQueryIsAccepted() throws Exception {
        mvc.perform(get("/api/v1/orders")
                .param("status", "PAID")
                .param("limit", "20")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items").isArray());
    }

    @Test
    void structuredPostSearchReturnsResults() throws Exception {
        String json = """
            {
              "filters": {"statuses": ["PAID", "SHIPPED"]},
              "sort": "createdAt_desc",
              "limit": 20
            }
            """;
        mvc.perform(post("/api/v1/orders/search")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json)
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders:read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items").isArray());
    }
}
```

These tests assume search services and fixtures exist; they illustrate the contract, **not a complete test suite**. Test `jwt()` mocks a security context and does not validate real production token signatures, issuers, or audiences. Add integration tests for invalid tokens, repository-level tenant isolation, tampered cursors, and expensive query loads.

## 16. Design exercise: SaaS order search engine

### Prompt

A multi-tenant SaaS platform manages 80 million orders. Users need to:

- Filter by status, time range, amount range, and keywords.
- Enter OR groups, e.g., `(PAID OR SHIPPED) AND total >= 2,000,000`.
- Paginate 50 rows per page, sorted `createdAt DESC`, and share saved filters.
- Run full historical reports taking minutes and export CSV.
- Guarantee Tenant A never sees Tenant B's orders, counts, or reports.
- Enforce per-tenant quotas, OAuth 2.0 tokens, and diagnostic logs free of sensitive data.

Design three flows:

1. **Quick lookup:** URI/method for simple filters, empty-page handling, and row caps.
2. **Advanced lookup:** URI/method with JSON schema supporting `AND/OR`, field/operator allowlists, and depth caps.
3. **Saved / long-running search:** creating saved searches or search jobs, `201/202`, `Location`, resource/result GETs, TTLs, and permissions.

Then:

- Build an HTTP status matrix for empty results, bad cursors, invalid tokens, missing permissions, oversized/costly queries, index outages, and incomplete jobs.
- Pick offset or keyset; design sort keys and cursors bound to query + tenant + expiry.
- Diagram tenant protection across API, query builder, DB/search index, and cache.
- Draft initial OpenAPI specs and at least 10 test cases covering retries, concurrent mutations, cross-tenant leaks, cache leaks, and throttling.
- Explain performance, cost, cacheability, and operational trade-offs across GET, synchronous POST search, and async jobs.

### Suggested solution

A solid architecture:

- **GET /orders** for simple filters with bounded sort/limit/cursor; 200 even on empty matches.
- **POST /orders/search** for complex JSON expressions; 200 if synchronous; rejects raw SQL and enforces data permissions.
- **POST /saved-searches** returning 201 + Location for saved filters, keeping definition-read permissions distinct from per-order result permissions.
- **POST /search-jobs** returning 202 + Location for CSV report jobs; GET status/result verify owner/tenant; idempotency keys avoid duplicate jobs.
- Sort `createdAt DESC, id DESC` with protected positional + fingerprint cursors; promise eventual consistency or snapshots based on business needs.

Validate with representative benchmarks, query-plan audits, simulated search-index outages, and leak tests across facets/counts, URLs, caches, CSV files, and cursors. Prevent one tenant's heavy queries from exhausting another tenant's connection pool.

## 17. Common anti-patterns

1. **Stuffing large JSON into GET query strings:** awkward URLs, proxy size-limit failures, and URL logging exposure; bound queries or use schema-validated POST.
2. **Sending bodies with GET to bypass URL caps:** lacks standard semantics and breaks intermediaries.
3. **Making every search a POST despite having only a few filters:** forfeits bookmarkability, caching, and GET semantics needlessly.
4. **Using GET to launch side-effecting reports/jobs:** violates safety; crawlers and prefetches can trigger work accidentally.
5. **Accepting arbitrary client SQL column names or expressions:** leads to injection, forbidden-field filtering, and costly queries.
6. **Applying tenant guard in the first branch while forgetting OR:** leaks other tenants' data despite seeming protected.
7. **Filtering items while ignoring counts/facets/aggregations:** leaks data via metadata.
8. **Encoding cursors as bare Base64 ID pairs:** trivial to edit and replay across tenants or queries; bind and protect them.
9. **Non-deterministic sorting:** tied `createdAt` rows duplicate/skip during pagination.
10. **Public caching on personal or tenant data:** leaks data across users; fix cache policies and keys.
11. **Returning 404 on zero results:** conflates missing collection resources with empty result sets.
12. **Returning 201 on non-persisting POST search:** violates method/outcome contracts.
13. **Returning 202 without job tracking:** leaves clients unable to monitor progress, completion, or failures.
14. **Leaving search-job download URLs unprotected:** leaks sensitive exports if paths are guessed.
15. **Treating POST as inherently confidential:** request bodies still leak via tracing/logging; enforce TLS and redaction.
16. **Omitting query budgets:** valid requests can crash the database or search cluster.

## 18. Pre-release checklist for query APIs

- [ ] GET handles simple, safe/idempotent reads with explicit bounds and query-parameter encoding rules.
- [ ] POST search uses a JSON schema only when warranted, separating 200 sync, 201 saved search, and 202 async job.
- [ ] Never relies on GET bodies; keeps sensitive values out of URLs.
- [ ] Enforces field/operator/sort/projection allowlists and caps node count, depth, IN values, text length, and body size.
- [ ] Enforces tenant and resource permissions across service/DB/search, covering OR branches, counts, facets, and caches.
- [ ] Parameterizes all queries; never executes raw SQL/JPQL/script inputs.
- [ ] Bounds pagination; uses unique sort tie-breakers; binds cursors to query, sort, tenant, permissions, and expiry.
- [ ] Documents mid-traversal mutations, eventual consistency, and snapshot guarantees if offered.
- [ ] Configures GET caching by public vs. private sensitivity and ETags/304 where valid; never assumes POST caches automatically.
- [ ] Protects saved searches and search jobs with owners, tenants, TTLs, statuses, quotas, audits, and result-access checks.
- [ ] Enforces rate limits, timeouts, query budgets, proper indexes, and safe operational metrics/traces.
- [ ] OpenAPI documents query/body schemas, 200/201/202/4xx/5xx, security, cursors, and Problem Details.
- [ ] Tested empty results, bad filters/cursors, auth, tenant isolation, URL/body caps, retries, and performance.

## 19. Reference standards and tools

- **RFC 9110 — HTTP Semantics:** GET, POST, safe/idempotent methods, 200/201/202, 413/414, and related statuses. https://www.rfc-editor.org/rfc/rfc9110.html
- **RFC 9111 — HTTP Caching:** freshness, validators, and cache permissions. https://www.rfc-editor.org/rfc/rfc9111.html
- **RFC 9457 — Problem Details for HTTP APIs:** structured error responses using `application/problem+json`. https://www.rfc-editor.org/rfc/rfc9457.html
- **RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax:** URI syntax and percent-encoding. https://www.rfc-editor.org/rfc/rfc3986.html
- **OpenAPI Specification 3.1:** documenting GET query params, POST request bodies, security, and responses. https://spec.openapis.org/oas/v3.1.0
- **Spring MVC, Jakarta Validation, and database query builders:** `@RequestParam`/`@RequestBody`, DTO validation, and parameter binding in your stack.

**Key takeaway:** `GET` is the natural fit for short, safe, shareable, cacheable collection queries; `POST` shines when search expressions grow complex or when creating search resources and lifecycle-managed jobs. Whichever method you pick, the contract must establish the target resource, query rules, tenant/permission boundaries, load limits, pagination, caching, status codes, and client consumption rules. A trustworthy search API **never returns unauthorized data and never lets a valid expression consume unbounded resources**.
