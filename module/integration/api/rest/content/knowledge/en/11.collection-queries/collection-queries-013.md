# Preventing Unbounded Queries and Filter-Based Data Leakage

## 1. Learning objectives

In the **INTEGRATION_API_REST** module, learners design APIs from resources, URIs, HTTP methods, and clear data contracts, then practice pagination, caching, authentication, authorization, OpenAPI, error handling, and testing using Java/Spring or equivalent technologies. This lesson belongs to the **Collection Queries** chapter and addresses two closely linked risks:

1. **Unbounded queries:** clients request too many records, scan huge data windows, or construct expensive filters—slowing the API, exhausting memory, overloading the DB, and degrading other users.
2. **Filter-based data leakage:** even on list endpoints, clients manipulate filters, sorting, total counts, facets, or pagination parameters to read or **infer** information outside their authorized scope.

These two risks reinforce each other: overly broad queries expose large data volumes, while an innocent-looking filter can reveal restricted records even when the response contains only a single number.

After this lesson, you will be able to:

- Design list endpoints with default limits, hard maximum limits, and suitable pagination strategies.
- Distinguish client-suggested filters from **mandatory server-enforced scope constraints**.
- Prevent AND/OR precedence bugs, SQL injection, arbitrary expression queries, and costly filters.
- Stop data leaks across list items, total counts, facets, sorting, error messages, cursors, caches, and exports.
- Write queries with tenant/owner/permission predicates enforced at the data layer, including Spring Boot examples.
- Publish contracts in OpenAPI and design test matrices verifying status codes, authorization, and performance.

**Running scenario:** A multi-organization document-management SaaS. Employees may view documents they own or that are shared within their organization; admins can view additional documents. The API exposes GET **/api/v1/documents** with filters for status, creation date, and owner. The design must ensure one tenant can never observe another tenant's data, even via counts or filters.

## 2. Why do GET list endpoints need their own threat model?

A single-document read API can check authorization on one ID:

~~~http
GET /api/v1/documents/3f42 HTTP/1.1
Authorization: Bearer <token>
~~~

A list endpoint is more complex:

~~~http
GET /api/v1/documents?status=APPROVED&ownerId=u-17&sort=createdAt:desc&page=0&size=25 HTTP/1.1
Authorization: Bearer <token>
~~~

The server must govern **an entire result set**, not just one ID:

- Which tenant does the caller belong to, and which document types may they see?
- Is the client-supplied `ownerId` within the caller's permitted scope?
- Are there soft-deleted or private documents that must stay hidden?
- How large can the returned set grow?
- Can filters trigger heavy joins, table scans, substring searches, regexes, or costly aggregations?
- Do response fields include admin-only attributes?
- Can **totals**, **facets**, **nextCursor**, or response timings leak restricted info?

A query path can be syntactically valid and return only HTTP 200 while still suffering from **collection-level authorization flaws**. Caller authentication and request-size caps are only the first layer; **authorization filtering must live inside the data query**.

## 3. Separating business filters from security constraints

Suppose each document has:

| Field | Meaning |
| --- | --- |
| id | Document ID |
| tenant_id | Organization owning the data |
| owner_id | Creator or owner |
| visibility | PRIVATE or TENANT |
| status | DRAFT, APPROVED, ARCHIVED |
| created_at | Creation timestamp |
| deleted_at | Soft-delete timestamp, nullable |
| classification | Sensitivity level |

Clients may propose filters on **status**, **createdFrom**, or **ownerId** per contract. However, the following constraints must be determined by the server from the verified session and policy:

- **tenant_id = actual authorized tenant**;
- **deleted_at IS NULL** for standard listings;
- documents readable by the principal, e.g., **owner_id = current user OR visibility = TENANT** plus role-based extensions.

An easy logical structure to verify:

~~~text
ALLOWED_SCOPE(principal, resource)
    AND RESOURCE_LIFECYCLE_RULES(resource)
    AND CLIENT_FILTERS(resource)
~~~

Here, clients can only **narrow** already-authorized results, never widen their permission boundary.

**Dangerous example:**

~~~sql
SELECT *
FROM documents
WHERE tenant_id = :tenant_id
  AND owner_id = :user_id
  OR status = :status;
~~~

Because **AND** binds tighter than **OR** in SQL, the trailing **OR status = :status** branch pulls records belonging to other tenants into the result set. Passing `status=APPROVED` lets callers read every APPROVED document reachable by the query, not just their own.

**Correctly structured example under the sample policy:**

~~~sql
SELECT id, title, status, created_at
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND deleted_at IS NULL
  AND (
      owner_id = :trusted_user_id
      OR visibility = 'TENANT'
  )
  AND status = :allowed_status
ORDER BY created_at DESC, id DESC
LIMIT :bounded_limit;
~~~

The difference is not just parentheses: **trusted_tenant_id** and **trusted_user_id** must be derived by the server from authentication/authorization context. Clients must never dictate scope via a **tenantId** query parameter.

## 4. Designing a bounded GET collection contract

Initial contract for listing documents:

~~~http
GET /api/v1/documents?status=APPROVED&createdFrom=2026-11-01T00:00:00Z&page=0&size=25 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
~~~

Illustrative rules:

| Parameter | Default | Valid range | Meaning |
| --- | --- | --- | --- |
| page | 0 | 0 to 500 | Offset page, 0-based |
| size | 25 | 1 to 100 | Max items per page |
| status | Unfiltered | DRAFT, APPROVED, ARCHIVED | Supported status filter |
| createdFrom | Unfiltered | Valid ISO 8601 timestamp | Documents created at or after this instant |
| sort | createdAt:desc | Published allowlist of keys | Predictable ordering |

**Maximum bounds are a server contract**, not polite hints for clients to follow. Servers must reject or normalize out-of-bounds values per published policy. In this example, the server **returns 400** if `size` exceeds 100 rather than quietly serving millions of records.

A simple response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "2fe1",
      "title": "Delivery Procedure",
      "status": "APPROVED",
      "createdAt": "2026-11-17T08:45:00Z"
    }
  ],
  "page": 0,
  "size": 25,
  "hasNext": true
}
~~~

The final page may hold fewer items than `size`. **hasNext** is computed over the **policy-scoped dataset**, never the whole table. Responses do not need a total count when the UI only needs "Load more".

### 4.1. Why never default `size` to "unlimited"?

With 2 million documents, returning everything can cause:

- Full table or huge index scans;
- Allocating millions of JVM objects and severe GC pressure;
- Megabytes or gigabytes of JSON over the network;
- Gateway timeouts, retry storms, and exhausted open connections;
- Connection pool / DB IOPS starvation and **noisy neighbor** impact across tenants;
- Out-of-scope data exposure if security filtering happens only after querying.

Pagination and bounds protect **availability**, while authorization and projection protect **confidentiality**. Both are essential.

### 4.2. Should oversized `size` automatically clamp down to 100?

Two policies exist:

1. **Reject:** `size=100000` → `400` with error code **INVALID_PAGE_SIZE**, alerting clients to contract violations.
2. **Clamp:** `size=100000` → effectively uses 100, reporting the effective size in metadata.

Both are valid when documented. For developer-facing APIs, **rejecting** surfaces integration bugs faster. Never execute an unbounded query first and slice results afterward: that still overloads the DB and JVM.

## 5. Preventing deep offset queries and choosing cursors when appropriate

### 5.1. Offset pagination

Example page 4 with size 25:

~~~sql
SELECT id, title, created_at
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND deleted_at IS NULL
ORDER BY created_at DESC, id DESC
LIMIT 25 OFFSET 100;
~~~

Offset is intuitive and lets users jump to page numbers. Yet with huge OFFSETs, the DB still walks and discards many rows. Additionally, mid-traversal data changes can **duplicate or skip** records across pages.

Capping `size` **is not enough** to protect performance if `page=1000000` is allowed. Enforce `maxPage`, `maxOffset`, or block deep offsets and switch to cursors.

### 5.2. Cursor/keyset pagination

When clients scroll sequentially over large datasets, cursor/keyset is usually better. With **created_at DESC, id DESC**, the next page uses:

~~~sql
SELECT id, title, created_at
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND deleted_at IS NULL
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

All filters and authorization conditions **for the current request** remain mandatory in the query. Cursor predicates **never replace** tenant scope.

To detect whether more pages exist, fetch **limit+1** rows, return at most **limit**, and mint `nextCursor` when the `(limit+1)`th row exists. Sort by deterministic keys with an **`id` tie-breaker** so tied `created_at` values never lose positions.

Cursors should not be arbitrary unscoped strings. A cursor can encode:

- format version;
- sort-key position (`lastCreatedAt`, `lastId`);
- ordering and canonicalized filter fingerprint;
- tenant or subject scope;
- expiration timestamp;
- signature/HMAC or reference to server-stored cursor state.

When clients change filters, sort, or tenant while reusing an old cursor, detect and reject it or follow an explicit reset rule. **Base64 is not security**: values can be edited without integrity checks. Even with signed cursors, every query must still enforce permissions from the active session.

### 5.3. Cursors do not automatically create snapshots

If rows are inserted, deleted, or updated between pages, cursors stabilize key ordering without freezing an immutable snapshot. For financial reports or exports needing exact point-in-time consistency, add snapshot/version/`asOf` watermarks or checkpointed export jobs.

## 6. Controlling which fields may be filtered and sorted

Letting clients submit arbitrary column names, table names, operators, or SQL expressions creates security and performance vulnerabilities. Follow an **allowlist**:

| Input | Support | Reject or tightly control |
| --- | --- | --- |
| status | Explicit enum | Any undefined string |
| createdFrom/createdTo | Valid timestamps, capped span if needed | Arbitrary SQL expressions or malformed dates |
| ownerId | Typed ID, still subject to permissions | Substituting `ownerId` for tenant context |
| sort | `createdAt`, `title`, or `id` with indexes & policy | Secret fields, dynamic joins, SQL expressions |
| search | Bounded full-text query on safe engine | Arbitrary regex across full table, broad wildcards |
| fields | Role-permitted projection set | `passwordHash`, `secretToken`, `internalNotes` |
| includeDeleted | Authorized roles/endpoints only | Ordinary clients toggling visibility of deleted items |
| expand | Supported relation list, depth cap | Unbounded expansion causing N+1 or relation leaks |

A dangerous pattern:

~~~java
String sql = "SELECT * FROM documents ORDER BY " + request.getParameter("sort");
~~~

Binding **values** does not protect column names or SQL clauses concatenated straight into SQL. Map sort parameters strictly through an allowlist:

~~~java
String sortField = switch (sortKey) {
    case "createdAt" -> "createdAt";
    case "title" -> "title";
    default -> throw new BadRequestException("UNSUPPORTED_SORT");
};
~~~

If records carry sensitive classification labels, allowing **sorting on secret fields** or **filtering on unreadable fields** still leaks relations, relative orderings, or existence via changing result sets. Filter and facet eligibility must be treated as **authorization**, not merely validation.

## 7. SQL injection, expression injection, and costly queries

### 7.1. Use parameterized queries

Pass filter values through **prepared statements/ORM parameters**, never concatenating user input into SQL:

~~~sql
SELECT id, title
FROM documents
WHERE tenant_id = :trusted_tenant_id
  AND deleted_at IS NULL
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :bounded_limit;
~~~

**:status** is bound as a parameter, never interpolated into the SQL string. With JPA Criteria/Specifications, use typed predicates to avoid string-built SQL.

### 7.2. Do not accept arbitrary query languages without sandboxing

Endpoints like **?filter=status eq APPROVED or true** or arbitrary JSON boolean trees let clients construct constraint-bypassing conditions, unbounded joins, or costly queries. If a product truly needs a filter language:

1. Define a strict grammar and field/operator allowlist.
2. Cap node count, tree depth, OR branches, string lengths, and IN list sizes.
3. Compile into parameterized expressions.
4. **Always AND the authorization scope at the outermost level**, forbidding client syntax from referencing or negating security predicates.
5. Enforce cost limits, timeouts, and per-tenant budgets.

Never rely on regex string stripping or SQL keyword blacklists for safety.

### 7.3. Costs of LIKE, regex, and text search

Queries like **LIKE '%text%'** cannot use standard B-tree indexes when leading wildcards are present. Complex regexes can spike CPU or risk ReDoS depending on engine and pattern. Consider:

- capping keyword length, term counts, and wildcard counts;
- routing text search to a proper full-text/search index;
- enforcing query timeouts and concurrency caps;
- applying tenant partitioning and policies before searching;
- inspecting query plans on representative filter workloads.

If filtering spans joined relations, joins can multiply rows and distort pagination/counts. Check deduplication, DISTINCT behavior, aggregation accuracy, and index impact.

## 8. Information leaks go beyond `items`

A response returning zero unauthorized items can still **leak data through metadata**.

### 8.1. Total count

Suppose User A can read 20 documents, yet the server returns:

~~~json
{
  "items": [{"id":"visible-document"}],
  "total": 7350
}
~~~

If **total=7350** comes from the full table, the user learns 7,350 documents exist and can even probe filters to deduce sensitive counts. Totals must be computed **over the exact policy-scoped, validly filtered dataset**, or omitted entirely.

### 8.2. Facets/aggregations

A search endpoint might return:

~~~json
{
  "items": [],
  "facets": {
    "classification": {
      "PUBLIC": 20,
      "CONFIDENTIAL": 3
    }
  }
}
~~~

If facets aggregate across all rows rather than the caller's authorized set, **CONFIDENTIAL=3** is a leak even when `items` is empty. Counts, facets, min/max bounds, histograms, autocompletes, suggestions, and distinct values must all obey the exact same policy.

### 8.3. Filtering on unreadable fields

Suppose a user cannot view **salary**, yet the API permits **?salaryMin=100000** and returns **total=1**. By binary-searching bounds, the caller infers exact salaries. Even with `salary` stripped from JSON, filterability acts as an **inference channel**.

The fix is not merely hiding fields from JSON: restrict **filtering and aggregation permissions** by classification/role and evaluate aggregation privacy for sensitive fields.

### 8.4. Errors, pagination, and response timing

Other side channels:

- **Distinguishable errors:** "Owner u-123 exists but you lack permission" leaks user existence; prefer consistent 404/403 per policy.
- **Pagination metadata:** `hasNext`, `nextCursor`, or page counts leak out-of-scope volume if computed before authorization.
- **Sorting:** item positions, empty pages, or distribution shifts reveal hidden attribute values.
- **Timing:** noticeably fast vs. slow responses depending on existing data create timing side channels; evaluate query bounds, uniform errors, rate limiting, and threat models for high-sensitivity data.
- **Caching:** shared caches unpartitioned by user/tenant can serve another caller's list or count.

Never rely solely on **field projection** and declare the API leak-free. Audit **everything the client can observe**.

## 9. Response projections and field-level permissions

Even after filtering rows accurately, never return raw database entities. An entity can carry internal fields:

~~~text
DocumentEntity:
  id
  tenantId
  title
  status
  createdAt
  ownerId
  internalNotes
  encryptionKeyReference
  reviewerEmail
  deletedAt
~~~

A list response needs only:

~~~json
{
  "id": "2fe1",
  "title": "Delivery Procedure",
  "status": "APPROVED",
  "createdAt": "2026-11-17T08:45:00Z"
}
~~~

**DTO projections** shrink payloads and prevent accidental column exposure. Yet DTOs do not replace **row-level authorization**: fetching Tenant B's documents and returning only `title` is still a breach.

When offering **`fields=...`**, allow only published fields the caller is authorized to read. Never let clients traverse arbitrary nested associations; cap depth/expansions to prevent N+1 queries and relation leaks.

## 10. Defense-in-depth architecture

~~~mermaid
flowchart TD
    C[Client GET /documents?filters] --> G[Gateway: auth, rate, request limits]
    G --> V[Controller: parse and validate filters/page]
    V --> P[Policy engine: trusted tenant/user scope]
    P --> Q[Query builder: scope AND client filters]
    Q --> DB[(DB: indexes, RLS if applicable)]
    DB --> X[Projection: permitted fields only]
    X --> M[Metadata: count/facets on authorized set]
    M --> R[Bounded JSON response]
    R --> C
~~~

Defensive layers:

1. **Gateway:** limit request sizes, rates, and concurrency; never mistake rate limits for authorization.
2. **Controller:** validate data types, enums, bounds, `page`, `size`, `sort`, and date ranges.
3. **Authorization:** compute tenant/user/role scope from the verified principal.
4. **Query/Data access:** embed mandatory scope into every SELECT, COUNT, export, and aggregation.
5. **Database:** indexes, timeouts, resource quotas; add Row Level Security as defense in depth where supported.
6. **Serializer:** output curated DTOs, never raw entities.
7. **Caching and telemetry:** prevent cross-scope caches; never log secret filter values or emit high-cardinality labels.

### 10.1. Row Level Security does not replace API authorization checks

In PostgreSQL, RLS can restrict rows per session context. To make it genuinely effective:

- the app DB role must not be a superuser or carry `BYPASSRLS`;
- tenant context must be set from verified auth info, never client strings;
- connection/transaction pooling must never leak session variables across requests;
- policies must cover **SELECT, COUNT, UPDATE, DELETE** as needed;
- privileged roles, backups, reporting, and migrations must be governed separately.

RLS is **defense in depth**. Applications still require business rules, field-level authorization, filter validation, and query cost caps.

## 11. Java/Spring Boot example: scoped and bounded listings

Example using **Java 17+** and **Spring Boot 3 / Spring Data JPA**. The API lists documents in the authenticated tenant where the user sees documents **they own** or that are **shared within the tenant**. Clients can filter by status and creation time, yet **cannot override tenant scope**.

### 11.1. DTOs and repository

~~~java
public enum DocumentStatus {
    DRAFT, APPROVED, ARCHIVED
}

public record DocumentSummary(
        UUID id, String title, DocumentStatus status, Instant createdAt) {}

public record DocumentPageResponse(
        List<DocumentSummary> items,
        int page,
        int size,
        boolean hasNext) {}

public interface DocumentRepository
        extends JpaRepository<Document, UUID>,
                JpaSpecificationExecutor<Document> {}
~~~

Entity **Document** in this example has attributes: **tenantId**, **ownerId**, **visibility**, **status**, **createdAt**, **deletedAt**, **id**, **title**. This illustrative code focuses on query design; add imports and actual entity mappings to run.

### 11.2. Trusted principal scope

~~~java
public record DocumentScope(UUID tenantId, UUID userId) {}

public interface DocumentScopeResolver {
    // Derived solely from verified authentication + membership.
    DocumentScope requireDocumentScope();
}
~~~

**Never** let the controller accept a **tenantId** parameter to override scope. If a user belongs to multiple organizations, the backend must **verify membership and permissions** for any client-selected tenant before constructing `DocumentScope`.

### 11.3. Controller and query bounds

~~~java
@RestController
@RequestMapping("/api/v1/documents")
public class DocumentQueryController {
    private final DocumentQueryService service;
    private final DocumentScopeResolver scopeResolver;

    public DocumentQueryController(
            DocumentQueryService service,
            DocumentScopeResolver scopeResolver) {
        this.service = service;
        this.scopeResolver = scopeResolver;
    }

    @GetMapping
    public DocumentPageResponse list(
            @RequestParam(required = false) DocumentStatus status,
            @RequestParam(required = false)
            @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME)
            Instant createdFrom,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "25") int size) {

        if (page < 0 || page > 500 || size < 1 || size > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid page or size");
        }

        DocumentScope scope = scopeResolver.requireDocumentScope();
        return service.findDocuments(scope, status, createdFrom, page, size);
    }
}
~~~

If adding a **sort** parameter, apply backend allowlisting and field mapping. Here, a fixed **createdAt DESC, id DESC** ordering avoids sensitive-field sorting and stabilizes pagination.

### 11.4. Service: policy always wraps client filters

~~~java
@Service
public class DocumentQueryService {
    private final DocumentRepository repository;

    public DocumentQueryService(DocumentRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public DocumentPageResponse findDocuments(
            DocumentScope scope,
            DocumentStatus requestedStatus,
            Instant createdFrom,
            int pageNumber,
            int pageSize) {

        Specification<Document> securityScope = (root, query, cb) ->
            cb.and(
                cb.equal(root.get("tenantId"), scope.tenantId()),
                cb.isNull(root.get("deletedAt")),
                cb.or(
                    cb.equal(root.get("ownerId"), scope.userId()),
                    cb.equal(root.get("visibility"), "TENANT")
                )
            );

        Specification<Document> filters = Specification.where(null);

        if (requestedStatus != null) {
            filters = filters.and((root, query, cb) ->
                cb.equal(root.get("status"), requestedStatus));
        }
        if (createdFrom != null) {
            filters = filters.and((root, query, cb) ->
                cb.greaterThanOrEqualTo(
                    root.get("createdAt"), createdFrom));
        }

        Specification<Document> finalSpec = securityScope.and(filters);

        Sort stableSort = Sort.by(Sort.Direction.DESC, "createdAt")
            .and(Sort.by(Sort.Direction.DESC, "id"));
        Pageable pageable = PageRequest.of(
            pageNumber, pageSize, stableSort);

        Page<Document> result = repository.findAll(finalSpec, pageable);
        List<DocumentSummary> items = result.getContent().stream()
            .map(d -> new DocumentSummary(
                d.getId(), d.getTitle(), d.getStatus(),
                d.getCreatedAt()))
            .toList();

        return new DocumentPageResponse(
            items, pageNumber, pageSize, result.hasNext());
    }
}
~~~

**Security property:** `finalSpec` is always **securityScope AND filters**. A client-supplied status can never override `tenantId` or bypass `visibility`. Authorization predicates run inside the SQL/ORM query **before** paging limits and loading rows into the JVM.

**Example limitations:**

- Supporting classes, imports, entity mappings, full permission rules, and exception handlers are omitted.
- `visibility` uses string **TENANT** for brevity; production code should use consistent enums/typed mappings.
- **JpaSpecificationExecutor.findAll(spec, pageable)** returns `Page`, which may run a COUNT query affecting performance. If the UI omits totals, use a custom repository returning **Slice** or querying **limit+1** to skip costly COUNTs. This example exposes only **hasNext** and omits total counts.
- **Page** uses offset pagination; max page 500 is an illustrative limit. For large datasets, adopt keyset/cursor.
- Ensure owner/visibility expresses real business rules; if confidential documents need classification or custom ACLs, add mandatory predicates.
- Ensure proper DB indexes and audit query costs. **@Transactional(readOnly = true)** does not set DB statement timeouts or make heavy queries cheap.
- Clients must never control Sort column names, tenant conditions, or SQL expressions.

### 11.5. Extra DB and infrastructure safeguards

Even with `size <= 100`:

- configure statement timeouts aligned with SLAs to kill runaway queries;
- cap concurrent expensive queries and enforce per-tenant quotas;
- run the DB user with least privilege;
- maintain indexes matching tenant/status predicates and sort orders;
- monitor query plans, rows scanned, p95/p99 latency, and timeout counts.

When users need **hundreds of thousands of rows exported**, provide an **asynchronous export job with quotas, audits, progress tracking, permission checks, and protected storage**, rather than permitting `size=1000000` on GET.

## 12. Indexes, query plans, and resource quotas

In PostgreSQL, for queries frequently scoped by tenant and creation date, consider an index like:

~~~sql
CREATE INDEX idx_documents_tenant_created_active
ON documents (tenant_id, created_at DESC, id DESC)
WHERE deleted_at IS NULL;
~~~

This index narrows by tenant on active rows and supports newest-first order. Real effectiveness depends on data skew, owner/visibility predicates, status, row counts, statistics, and planner decisions. No single index fits all filter combinations.

Verify using **EXPLAIN (ANALYZE, BUFFERS)** in a test environment on representative data, watching scanned rows and I/O. Never run heavy production-impacting analysis without operational controls.

Quotas to define:

| Quota | Purpose |
| --- | --- |
| Max size/page | Bounds individual response sizes |
| Max offset | Prevents queries skipping millions of rows |
| Max date range | Limits scan spans on statistical queries |
| Max filter complexity | Caps complex OR/IN/regex trees |
| Statement timeout | Caps query execution duration |
| Max concurrent queries | Protects connection pools and DB |
| Rate limit / weighted quota | Stops one client from flooding expensive queries |
| Export limits and job quotas | Separates bulk exports from list APIs |

**Flat per-request rate limits** may not suffice: one complex filter query can cost as much as dozens of ID lookups. When query costs vary widely, consider **weighted rate limits** or complexity tiers backed by measurements.

## 13. Caching, ETags, and list authorization

Document lists vary by tenant, user, permissions, and filters. If a cached response is shared improperly, User B receives User A's records.

Options:

- For sensitive data, use **Cache-Control: private, no-store** to block HTTP cache storage per contract.
- If client-side caching is permitted, use **private** with short TTLs and ensure shared caches never store responses.
- For application-level caches, include **tenant, permission/policy-version scope, filter, sort, page/cursor, and representation-affecting attributes** in the cache key.
- Invalidate caches whenever permissions, visibility, memberships, or records change.
- Collection **ETags** must reflect the caller's authorized representation, never reusing a global ETag across distinct permission scopes.
- Never allow clients to manipulate cache keys or send arbitrary tenant IDs to read cached entries.

While **Vary** and `Authorization` interact with HTTP caching, adding **Vary: Authorization** alone does not guarantee every proxy/CDN or app cache is leak-free; test your actual deployment path.

## 14. Consistent API errors for filters and pagination

Contracts can standardize on **application/problem+json** per RFC 9457.

Example for oversized `size`:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-page-size",
  "title": "Invalid page size",
  "status": 400,
  "detail": "size must be between 1 and 100.",
  "code": "INVALID_PAGE_SIZE"
}
~~~

`code` is an application-defined extension; HTTP status must fit the error category.

| Scenario | Suggested response |
| --- | --- |
| `size=0` or `size>100` | 400 INVALID_PAGE_SIZE |
| Negative `page` or above page cap | 400 INVALID_PAGE |
| Sort field not allowlisted | 400 UNSUPPORTED_SORT |
| Invalid `status` enum | 400 INVALID_FILTER |
| Unparseable `createdFrom` | 400 INVALID_DATE |
| Bad cursor signature/expired/filter mismatch | 400 INVALID_CURSOR or defined contract error |
| Missing/invalid token | 401 with appropriate challenge |
| Unauthorized for endpoint | 403, or concealment policy |
| Zero matching records in authorized scope | 200 with empty `items` |
| Rate limit exceeded | 429 with Retry-After when applicable |
| DB temporarily unable to serve | 503/500 per root cause, never disguised as 400 |

**Never use 416 Range Not Satisfiable** for normal out-of-range `page` parameters: 416 applies to HTTP **Range** headers, not `page` query params. A valid page past the last page normally returns 200 with an empty array per contract.

Never emit error messages like **"Another tenant's document exists, permission denied"** when filtering by ID/owner: errors and responses must reveal zero out-of-scope metadata.

## 15. OpenAPI 3.1 for safe collection queries

Below is a contract for bounded offset pagination with `status` and `createdFrom` filters. Here the backend intentionally omits `tenantId` from query parameters:

~~~yaml
openapi: 3.1.0
info:
  title: Document Collection API
  version: 1.0.0
paths:
  /api/v1/documents:
    get:
      operationId: listDocuments
      summary: List documents within authorized scope
      description: >
        Server always enforces tenant and caller authorization conditions.
        Client filters only narrow the authorized dataset.
      security:
        - bearerAuth: []
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [DRAFT, APPROVED, ARCHIVED]
        - name: createdFrom
          in: query
          required: false
          schema:
            type: string
            format: date-time
        - name: page
          in: query
          required: false
          schema:
            type: integer
            minimum: 0
            maximum: 500
            default: 0
        - name: size
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 25
      responses:
        '200':
          description: Authorized and paginated document list
          content:
            application/json:
              schema:
                type: object
                required: [items, page, size, hasNext]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [id, title, status, createdAt]
                      properties:
                        id:
                          type: string
                          format: uuid
                        title:
                          type: string
                        status:
                          type: string
                          enum: [DRAFT, APPROVED, ARCHIVED]
                        createdAt:
                          type: string
                          format: date-time
                  page:
                    type: integer
                  size:
                    type: integer
                  hasNext:
                    type: boolean
        '400':
          description: Invalid filter or pagination parameters
        '401':
          description: Missing or invalid authentication
        '403':
          description: Not authorized to query
        '429':
          description: Query rate limit exceeded
        '503':
          description: Query service temporarily unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

**Note:** this OpenAPI spec states authorization rules in prose, yet OpenAPI **does not enforce** policies itself. Production specs should add Problem Details schemas, error examples, cache headers, sort rules if supported, and remaining limits.

## 16. Testing security and query bounds

Seed **at least two tenants A and B**, with A containing an owner, a regular user, and an admin; include private, tenant-shared, soft-deleted, sensitive documents, plus tied timestamps to test tie-breaking.

### 16.1. Test matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| Q01 | GET without `size`/`page` | Applies defaults 25/0, never loads full table |
| Q02 | `size=100` | At most 100 items |
| Q03 | `size=101` or `size=0` | 400 per contract, runs no unbounded query |
| Q04 | `page` above cap | 400 or defined policy, avoids deep offset |
| Q05 | Valid `page` past last page | 200 with empty `items` |
| Q06 | Sort field outside allowlist | 400, never passes raw sort to SQL |
| Q07 | Invalid `status` enum | 400 with stable error code |
| Q08 | SQL injection payload in filter | Cannot alter scope or SQL statement |
| Q09 | User A filters by B's `ownerId` for private docs in same tenant | Returns no unauthorized records |
| Q10 | User A sends Tenant B's `tenantId` | Ignored/rejected per contract; exposes zero B data |
| Q11 | Filter uses OR risking policy bypass | Mandatory scope still wraps outermost AND |
| Q12 | Soft-deleted document | Excluded from standard list |
| Q13 | Tenant B docs with special status | A sees zero B items, counts, or facets |
| Q14 | User forbidden from reading `classification` tries filtering by it | Filter rejected or reveals no inference channel |
| Q15 | Two records sharing `createdAt` | No skips/duplicates from missing tie-breaker |
| Q16 | Filter changed while reusing cursor | Cursor rejected or handled per rules |
| Q17 | Cursor payload altered without valid signature | Cannot escape tenant scope or read other pages |
| Q18 | Membership revoked while cache still live | Never serves stale unauthorized response |
| Q19 | High request volume/load | Quotas, timeouts, and concurrency caps hold |
| Q20 | Regular user calls export or deep expand | Separate permissions/limits hold; list policy not bypassed |
| Q21 | Aggregation over sensitive fields | Leaks no unauthorized values or counts |
| Q22 | Log/trace inspection | Logs omit tokens, PII, and confidential queries |

### 16.2. Testing an easily missed bug

Create tenants A and B, both having **APPROVED** documents. User A owns one APPROVED document, while B owns 100 APPROVED documents. From A, send:

~~~http
GET /api/v1/documents?status=APPROVED&size=25 HTTP/1.1
Authorization: Bearer <token-tenant-A>
~~~

Assert that **items, hasNext, totals (if any), facets, cache keys, access logs, and cursors** reflect only A's readable data. Never assert merely that the first returned item belongs to A.

If the SQL accidentally ran **tenant_id = A AND owner_id = userA OR status = APPROVED**, this test catches the leak immediately.

### 16.3. Performance testing with representative data

Seed data large enough to exercise real query plans: multiple tenants, one oversized tenant, skewed status distributions, and tied timestamps. Test:

1. Small page 1 with selective filters.
2. Max `size=100` with common filters.
3. Deep traversal up to the page cap.
4. Non-selective search or wide date windows.
5. Concurrent tenants mixing filter patterns.

Measure **p50/p95/p99**, rows scanned, CPU, IOPS, COUNT duration, connection pool utilization, timeouts, and rate-limited requests. Base thresholds on SLOs and real capacity rather than picking numbers after one tiny test run looked fast.

## 17. Practice scenario: multi-tenant order search API

**Context:** An app exposes **GET /api/v1/orders** with filters `status`, `customerEmail`, `createdFrom`/`To`, `totalMin`, `sort`, `page`, and `size`. Data for 100 tenants shares one DB. Users see orders in their assigned branch, while tenant admins see all branches in their tenant. Product wants large report exports for admins.

The team uncovered three flaws:

1. The controller defaults `size` to a huge number when omitted.
2. The query concatenates conditions like **branch_id = :branch OR status = :status**.
3. The API returns `customerEmail` domain facets across the entire DB and a `totalCount` from the raw table.

### 17.1. Task A – Lock down the contract

Design URLs, request schemas, `size`/`page`/cursor bounds, allowlisted filter/sort fields, and unsupported filter handling. State a bulk export strategy without `size=unlimited`.

### 17.2. Task B – Enforce permissions and queries

Diagram the pipeline from gateway to DB, placing **tenant + branch + role** guards in trusted components. Write SQL or Criteria pseudocode for:

~~~text
authorized_scope AND client_filters
~~~

Explain how to wrap legitimate OR groups safely without escaping permission bounds.

### 17.3. Task C – Protect metadata

Explain why `totalCount`, domain facets, sorting, and error messages still leak data. Propose computing aggregations strictly over the authorized set or rejecting sensitive filters/aggregations.

### 17.4. Task D – Prove the design

Write at least eight tests covering cross-tenant, cross-branch, huge `size`, deep `page`, filter injection, count/facet leakage, cursor tampering, and scoped caching. Specify metrics proving queries cannot overload the DB.

### 17.5. Reference solution outline

A sound solution:

- **GET /orders** accepts status, dates, allowlisted sorts, and `page`/`size` with default 25, max 100, and max offset.
- Backend derives `tenantId` and `allowedBranchIds` from verified principal; queries always enforce **tenant_id = trustedTenant AND branch_id IN trustedBranches** ahead of optional filters.
- Disallows filtering by `customerEmail` for standard users if classified sensitive; authorized roles remain constrained to their scope.
- Computes totals/facets strictly on scoped queries, or omits them to prevent leaks and COUNT costs.
- Routes bulk exports to dedicated job resources with authorization, quotas, progress tracking, protected file storage, expiring downloads, and audits.
- Tests against Tenant B records specifically crafted to trigger OR and aggregation bugs, measuring both leaks and performance.

This balances **availability, confidentiality, query ergonomics, and operability**.

## 18. Common mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Returning all rows when `size` is omitted | OOM, timeouts, wide data leaks | Default size, max size, pagination |
| Capping `size` without capping `offset` | Deep queries still burn resources | Max offset, cursor/keyset |
| Reading full table then filtering in Java | Unauthorized data enters memory, high cost, wrong counts | Enforce authorization scope inside the query |
| Grouping OR poorly with tenant filter | Cross-tenant leakage | Wrap mandatory scope via outermost AND |
| Trusting `tenantId`/role from query/header | Callers escalate privileges | Derive scope from verified principal/membership |
| Allowing raw SQL/order expressions | Injection and costly queries | Parameterization + allowlisting |
| Computing totals/facets on raw table | Leaks data despite clean `items` | Compute strictly on authorized set |
| Allowing filtering on secret fields | Infers hidden data via result changes | Field-level filter authorization |
| Returning raw entities in responses | Leaks internal fields | Curated DTO projections |
| Bare Base64 cursors without scope verification | Cursor tampered to read other pages | Sign/verify cursors and re-apply permissions |
| Shared caching by URL without auth scope | Serves another user's list | `no-store` or scope-partitioned cache keys |
| Running full-table COUNT on every page | Slow and leaks counts | `Slice`/`limit+1`, count only when needed |
| Leaving complex filters uncapped | DB/CPU overload, ReDoS | Query complexity limits and timeouts |
| Letting exports bypass list policies | Bulk data exposure | Apply shared policies and quotas to exports |
| Testing only `items`, ignoring metadata | Misses count/facet leaks | Test items, counts, facets, cursors, and caches |

## 19. Pre-release checklist

- [ ] List endpoint enforces default size, max size, and deep-query bounds.
- [ ] Deterministic sort with tie-breaker; cursors used where data volume requires.
- [ ] All filters/sorts/expansions are allowlisted and strictly validated.
- [ ] Zero raw SQL, column names, or expressions accepted from clients.
- [ ] Tenant/user/role scope derives solely from verified authentication context.
- [ ] Permission scope wraps every query, COUNT, facet, and export via outermost AND.
- [ ] Authorization runs at the data layer before pagination and projection.
- [ ] Responses emit only published, permitted fields.
- [ ] Filtering/aggregating on restricted sensitive fields is disallowed.
- [ ] Totals, `hasNext`, facets, and cursors leak zero out-of-scope info.
- [ ] Cursors validate signatures, expiry, tenant, and filter fingerprints where applicable.
- [ ] Caches never cross permission boundaries and invalidate on membership changes.
- [ ] Query complexity, timeouts, rate/concurrency limits, and quotas are configured.
- [ ] Indexes, explain plans, and load tests verified with realistic tenant skew.
- [ ] OpenAPI documents bounds, filters, sorts, errors, and security.
- [ ] Tested cross-tenant isolation, OR precedence bugs, metadata leaks, injection, and performance.

**Key takeaway:** for REST collection queries, the question is not just **"how many records are returned?"**—it is **"what is the caller permitted to learn about the dataset?"**. Query bounds protect performance and availability; data-layer policy enforcement, filter allowlists, scoped metadata, and safe caching protect confidentiality. Both groups of controls must be designed and tested together.

### Further reading

- **RFC 9110 – HTTP Semantics:** GET method, status codes, headers, and HTTP preconditions.
- **RFC 9111 – HTTP Caching:** Cache-Control and storing/reusing authenticated responses.
- **RFC 9457 – Problem Details for HTTP APIs:** structured error response contract for invalid filter/pagination params.
- **OpenAPI Specification 3.1:** schemas for query parameters, bounds, responses, and security.
- **Spring Data JPA / Spring Security:** `Pageable`, `Specification`/`Criteria`, principal-based authorization, and query projections.
