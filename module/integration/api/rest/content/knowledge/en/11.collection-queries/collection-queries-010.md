# Empty Collections vs. Non-Existent Collection Resources

## 1. The problem: zero items or no target resource?

A retail app calls **GET /orders?status=SHIPPED**. The API finds no matching orders. Another app calls **GET /workspaces/w-404/tasks**, yet workspace **w-404** does not exist. Neither query returns any task/order records, yet **their business meanings are completely different**:

- In the first case, the **orders collection exists**, the caller has permission to view it, and the filter simply matched **0 items**.
- In the second case, the parent resource **workspace** does not exist; under this example's contract, there is no valid **tasks** subcollection beneath that workspace.

For REST APIs, a vital design choice is separating **"successful query returning empty results"** from **"missing target resource to query"**. Returning **404 Not Found** for every empty collection causes clients to mistake normal empty data for missing endpoints. Always returning **200 OK** for any URL regardless of parent existence hides bad IDs and broken paths, complicating testing, monitoring, and business logic.

Within the **INTEGRATION_API_REST** module, this choice ties directly into **resource and URI design, HTTP methods and status codes**, explicit data contracts, pagination, caching, authentication/authorization, Problem Details, OpenAPI, and Java/Spring implementation.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish **collection resources**, **collection query results**, **member resources**, and **parent resources**.
2. Choose **200**, **204**, or **404** from URI semantics and API contracts rather than guessing from row counts.
3. Design empty-collection responses consistent with **filters, sorts, pagination, cursors, and authorization**.
4. Understand when to use **403**, **404 for existence concealment**, **410**, and unrelated status codes.
5. Account for **caching, ETag/304, concurrent mutations**, and empty-state rendering on clients.
6. Write clear endpoints and OpenAPI contracts, handle errors with Problem Details, and test edge cases in Java/Spring.

## 2. Identifying the target being accessed

### 2.1. Four frequently conflated concepts

| Concept | Example URI | Characteristics |
|---|---|---|
| **Collection resource** | **/orders** | Represents the list/query surface of orders within the caller's scope |
| **Collection query result** | **/orders?status=SHIPPED** | Representation of the collection after filtering; item count may be 0 |
| **Member resource** | **/orders/o-123** | Represents one specific order, which may exist or not |
| **Nested subcollection with parent** | **/workspaces/w-1/tasks** | Task list tied to a specific workspace; validity depends on the parent resource's contract |

A **collection resource** does not vanish merely because it currently holds zero items. Think of a real folder with no files inside: an empty folder differs from a path pointing to a non-existent folder.

### 2.2. Two questions to keep separate

Before picking an HTTP status, ask:

1. **Does the URI's target resource exist and is the caller permitted to access it?**
2. **If so, how many items does that resource's representation/query contain?**

Examples:

| Request | Target resource state | Outcome | Candidate response |
|---|---|---|---|
| GET /orders | Valid orders collection | 0 orders | **200 OK** with empty collection |
| GET /orders?status=PAID | Valid orders collection; valid filter | No matching orders | **200 OK** with empty collection |
| GET /orders/o-999 | Order o-999 does not exist or existence is concealed | No representation for member | **404 Not Found** |
| GET /workspaces/w-1/tasks | Workspace w-1 exists and caller may read it | Workspace has no tasks yet | **200 OK** with empty collection |
| GET /workspaces/w-999/tasks | Workspace w-999 does not exist and contract defines no subcollection here | No valid target resource | **404 Not Found** |
| GET /workspaces/w-2/tasks | Workspace may exist, yet caller lacks permission | Access denied | **403**, or **404** if concealing existence |

These examples represent **REST design conventions** for the modeled resources, not a universal HTTP law forcing every `/{parent}/{id}/{children}` URI to behave identically. The API contract must define URI semantics upfront.

### 2.3. Is a collection always backed by a dedicated table or object?

No. **/orders** may be a virtual query view backed by a database table, search index, or aggregation; there is rarely a literal "orders collection" row in the DB. Whether a **resource** exists comes from the **API model**, not from how many rows currently sit in a table.

Conversely, when a product lets users create **named collections**—such as **/saved-lists/list-42/items**—the **saved list `list-42`** has its own creation/deletion lifecycle. When the list exists with zero items, querying succeeds with an empty collection. Once **`list-42` is deleted** and its subcollection URI is no longer valid, returning 404 is appropriate.

## 3. Reading the HTTP semantics of 200, 204, and 404 accurately

### 3.1. 200 OK

**200 OK** indicates the request succeeded. For **GET**, responses normally carry a representation of the requested resource. For a valid collection query yielding 0 items, **200** with an empty collection representation is clean and practical:

~~~http
GET /orders?status=PAID HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

[]
~~~

If the API defines **/orders** as always returning a JSON array, **[]** is a type-consistent representation. Clients decode an empty collection using the exact same code path as 1 or 100 items.

If the API defines responses as an object with **items and pagination metadata**, return an empty envelope:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "number": 0,
    "size": 20,
    "totalItems": 0,
    "totalPages": 0,
    "hasNext": false
  }
}
~~~

**Important:** if the contract uses an array, keep an array; if it uses an envelope, keep the envelope. Never return an object when data exists and switch to a bare array or empty body when empty. Type consistency prevents client crashes and keeps OpenAPI accurate.

### 3.2. 204 No Content

**204 No Content** means the request succeeded and the server **has no additional content to send in the response body**. Per HTTP rules, a 204 response **must not contain message content**; you cannot return JSON **[]** with 204.

Valid 204 format:

~~~http
GET /orders?status=PAID HTTP/1.1

HTTP/1.1 204 No Content
X-Request-ID: req-a8b3
~~~

GET returning 204 is not strictly forbidden. However, for list endpoints, 204 is usually **less useful than 200** because:

- It cannot carry **items: []**, **totalItems: 0**, cursors, or navigation links in the body.
- Clients must branch specially for **no JSON body** instead of decoding one uniform schema.
- SDKs can easily attempt to parse an empty body as an array or object and fail.
- An empty page caused by filters or live data changes may still need metadata for UI rendering.

**204 is not the default status for "list with 0 items".** If an API deliberately defines GET as returning no representation in a specific scenario, 204 can work, provided it is clearly documented and tested on clients. In practice for collection APIs, **200 with a consistent empty-collection shape** is usually the better default.

### 3.3. 404 Not Found

**404 Not Found** means the server **did not find a current representation for the target resource or is not willing to disclose that one exists**. 404 **does not mean** "a query matched 0 rows".

Looking up a missing member:

~~~http
GET /orders/o-999 HTTP/1.1

HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "The requested resource was not found.",
  "code": "RESOURCE_NOT_FOUND"
}
~~~

A **collection** itself can be non-existent under the API model, for example:

- **/teams/t-999/members** when team **t-999** does not exist and the subcollection URI is invalid without a parent team.
- **/saved-lists/l-999/items** when the saved list has been deleted.
- Undefined routes such as **/archived-unknown-collections**.

In those cases, returning 404 makes sense when the API cannot provide a representation for the **target resource**. Conversely, when the team exists with **members = []**, 404 misrepresents the resource's state.

### 3.4. Quick comparison

| Question | 200 with [] / empty envelope | 204 | 404 |
|---|---|---|---|
| Request succeeded? | Yes | Yes | Target resource missing or undisclosed |
| Carries collection representation in body? | **Yes** | **No** | May carry error body, not a collection representation |
| Can return JSON pagination metadata? | Yes | No | No successful pagination output |
| Use when valid filter matches zero rows? | **Recommended** | Possible if explicitly contracted | **Avoid** |
| Use when contracted parent is missing? | Usually no | Usually no | **Usually appropriate** |
| Can SDKs always decode one uniform schema? | Yes | No | Enters error handling path |

## 4. Decision tree when handling GET collection

~~~mermaid
flowchart TD
    R[GET collection URI] --> V{Are syntax and parameters valid?}
    V -->|No| E400[400 or appropriate client error]
    V -->|Yes| A{Is caller authenticated / authorized?}
    A -->|No| EAUTH[401 / 403 / 404 to conceal existence]
    A -->|Yes| T{Does target resource exist per contract?}
    T -->|No| E404[404 Not Found]
    T -->|Yes| Q[Execute query within authorized scope]
    Q --> C{How many items returned?}
    C -->|0| EMPTY[200 OK + [] or envelope items: []]
    C -->|Greater than 0| DATA[200 OK + collection representation]
~~~

This diagram shows **logical conditions**, not a rigid execution sequence for every API's security pipeline. To prevent information leakage, systems can return 404 instead of 403 when a resource lies outside the caller's scope, avoiding leaking existence during checks.

Requests carrying **If-None-Match/If-Modified-Since** or using **HEAD** involve separate HTTP mechanics and do not map directly onto the "item count" branch above.

## 5. Empty collections after filtering and sorting

### 5.1. A valid filter may match nothing

Example:

~~~http
GET /products?category=stationery&minPrice=100000000 HTTP/1.1
Accept: application/json
~~~

Assume **category** and **minPrice** obey the contract, the caller is authorized, the **/products** collection exists, and zero products reach that price. Sensible response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "totalItems": 0
}
~~~

**"Filter matched zero rows" differs from "invalid filter".**

| Request | Meaning | Recommended handling |
|---|---|---|
| GET /products?category=stationery | Valid filter, 0 rows | **200** with empty collection |
| GET /products?minPrice=-100 | If API forbids negative prices | **400** or contract validation error |
| GET /products?sort=unknownField | Sort field outside allowlist | **400** or matching client error |
| GET /products?status=SHIPPED | Valid status value matching no rows | **200** with empty collection |
| GET /products?status=NOT_AN_ENUM | Status requires defined enum value | **400** |
| GET /products?cursor=broken | Malformed or unrecognized cursor | Error per cursor contract; **never default to 404** |

**422 Unprocessable Content** fits certain semantic errors in request content when contracted, yet for **query parameters of wrong type or value**, **400 Bad Request** is clear and standard. Never emit 422 or 404 randomly merely because the DB returned 0 rows.

### 5.2. Optional query parameters must be clearly defined

Distinguish:

- **No filter supplied**: return authorized list with pagination.
- **Valid filter with no matches**: empty collection.
- **Filter with empty value**: API must pick whether to treat as unset, match empty string, or reject.
- **Null/unsupported filter**: never infer silently; document semantics.
- **Combined filters**: **AND/OR** rules and list encodings must stay consistent.

For instance, **GET /orders?customerId=** must not silently change meaning across versions. If an empty `customerId` is invalid, return a contract error rather than accidentally returning all orders.

## 6. Subcollections and missing parent resources

### 6.1. Workspace with zero tasks vs. non-existent workspace

Illustrative API:

~~~text
GET /workspaces/{workspaceId}/tasks
~~~

Business rule: a workspace can have **0 or more tasks**. Look up and authorize the workspace before querying its tasks.

**Scenario A: real workspace, 0 tasks**

~~~http
GET /workspaces/w-123/tasks HTTP/1.1
Authorization: Bearer <token>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {"number": 0, "size": 20, "totalItems": 0, "hasNext": false}
}
~~~

**Scenario B: workspace w-999 does not exist**

~~~http
GET /workspaces/w-999/tasks HTTP/1.1
Authorization: Bearer <token>

HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/workspace-not-found",
  "title": "Workspace not found",
  "status": 404,
  "code": "WORKSPACE_NOT_FOUND"
}
~~~

Never run just **SELECT * FROM tasks WHERE workspace_id = ?** and return 200 on every empty result. That query returns 0 rows for **both an empty workspace and a missing workspace**; an explicit parent existence and authorization step is required.

### 6.2. When collections have their own lifecycle identity

A product may allow **creating and deleting user collections**:

| URI | State | Response |
|---|---|---|
| GET /collections/c-1 | c-1 exists, valid metadata | **200** with collection representation |
| GET /collections/c-1/items | c-1 exists, 0 items | **200** with `items: []` |
| GET /collections/c-2/items | c-2 was never created | **404** per contract |
| GET /collections/c-3/items | c-3 deleted and server knows it is permanent | **404**, or **410** if explicitly signaling permanent removal |

**410 Gone** expresses that the server knows the resource no longer exists and the condition is likely permanent. Deleted resources do not have to return 410; **404** remains common and valid. Security policies may also prohibit disclosing that a resource ever existed.

### 6.3. When nested paths act as "virtual" views

Sometimes APIs model **/users/{userId}/orders** as a **search view** rather than a strict sub-resource. Even then, clarify **whether `userId` must exist as a parent entity** and who may query it. Never deduce rules purely from URL shape.

For instance, **/orders?customerId=c-999** may be defined as searching orders referencing that ID: if the ID does not exist yet the filter is valid, it **can** return 200 with 0 results. Another API using **/customers/c-999/orders** may require the customer to exist and return 404. The difference lies in **the contract and target resource**; avoid returning 404 vs. 200 inconsistently across endpoints in the same API without explanation.

## 7. Access permissions and existence-disclosure risks

User/tenant-scoped collection queries must never leak others' data. Suppose:

~~~text
GET /tenants/t-1/invoices
GET /tenants/t-2/invoices
~~~

The caller belongs to **t-1** and lacks permission for **t-2**. Never return **200 with []** for `t-2` just to mask permission failures. Doing so leads clients to believe "tenant exists with zero invoices", hindering diagnostics and hiding unauthorized access attempts.

Design responses cleanly:

- **401 Unauthorized** when valid credentials are missing (per HTTP naming; semantically requires authentication).
- **403 Forbidden** when authenticated yet unauthorized, and the API allows disclosing this fact.
- **404 Not Found** when policy forbids disclosing whether the target resource exists.

Apply existence-concealment policies consistently. **Never rely on row counts** to infer permissions: a tenant-filtered SQL query returning 0 rows does not prove the caller has access to that tenant.

### 7.1. Security filters and business filters are distinct layers

In the repository, apply:

~~~sql
SELECT o.id, o.status, o.created_at
FROM orders o
WHERE o.tenant_id = :authorized_tenant_id
  AND (:status_filter IS NULL OR o.status = :status_filter)
ORDER BY o.created_at DESC, o.id DESC
LIMIT :limit OFFSET :offset;
~~~

**authorized_tenant_id** must come from the verified, authorized principal, **never directly from a client-supplied query/header**. When no orders match the filter, return 200 with **items: []**. When the caller lacks permission on the tenant, deny access in or before the access-control check; never turn an authorization failure into an accidental empty list.

Application checks can be reinforced with **row-level security**, DB privileges, or storage partitioning for defense in depth. None of those replace API-level authorization testing.

### 7.2. Avoiding leaks via counts and metadata

Even when **items: []** is returned, fields like **totalItems**, **nextCursor**, **facets**, **aggregations**, or response timings can leak the existence of another tenant's data. Compute all metadata **within the exact same authorization scope** as returned items.

Never set **totalItems = system-wide row count** on a user-filtered collection. `totalItems` must carry a clear definition (total within current filters and permissions, or another explicitly documented metric).

## 8. Pagination: an empty page can still be a successful response

### 8.1. Offset pagination

Suppose an API has 23 tasks, 10 per page, **0-based page indexing**:

| Request | Result window | Item count | Suggested status |
|---|---|---:|---|
| GET /tasks?page=0&size=10 | Items 1–10 | 10 | **200** |
| GET /tasks?page=1&size=10 | Items 11–20 | 10 | **200** |
| GET /tasks?page=2&size=10 | Items 21–23 | 3 | **200** |
| GET /tasks?page=3&size=10 | No remaining items | 0 | **200** with metadata showing no next page |
| GET /tasks?page=-1&size=10 | Invalid page | N/A | **400** per contract |
| GET /tasks?page=0&size=0 | Invalid size if min size is 1 | N/A | **400** per contract |

A sensible contract returns **200 with items: []** when **page exceeds existing pages while syntax and values remain valid**, rather than 404. **/tasks** is still a valid collection; only that page window is empty. Another API may **reject out-of-range page numbers with a client error** if explicitly contracted, yet should never loosely label it "collection resource not found" in HTTP terms.

Example:

~~~http
GET /tasks?page=3&size=10 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "number": 3,
    "size": 10,
    "totalItems": 23,
    "totalPages": 3,
    "hasNext": false
  }
}
~~~

**Watch out for `totalPages`:** here populated pages are 0, 1, and 2; **totalPages = 3 is the page count**, not the last page's index. When **totalItems = 0**, APIs typically specify **totalPages = 0**. State calculation rules explicitly so clients do not invent phantom pages.

### 8.2. Cursor pagination

For large, mutating sets, cursor pagination is often steadier than offset:

~~~http
GET /tasks?limit=20&cursor=eyJrZXkiOi...
~~~

When the cursor is valid yet no items follow it, return:

~~~json
{
  "items": [],
  "nextCursor": null,
  "hasNext": false
}
~~~

Contrast this with:

- **Malformed cursor**: invalid request, typically **400**.
- **Expired or query-incompatible cursor**: structured contract error, optionally guiding clients to restart.
- **Missing parent resource**: **404/410** per semantics and policy.
- **Unauthorized client**: **401/403/404 concealment**.

Never use **416 Range Not Satisfiable** for normal pagination. 416 applies to **HTTP Range** byte/unit requests on a representation, not an arbitrary out-of-bounds page/cursor error. Likewise, **206 Partial Content** applies to HTTP range responses; returning 20 JSON items out of 1,000 **does not call for 206**.

### 8.3. Deterministic sorting to prevent duplicates or skips

If an API uses:

~~~text
ORDER BY created_at DESC
~~~

and items share timestamps, ordering is non-deterministic. Add a stable secondary key:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

With cursors, encode all needed sort keys and tamper-protect the token per policy. With offset, mid-traversal inserts/deletes can duplicate or skip items: **an empty page right now does not prove the collection is permanently empty**. When cross-page consistency is required, consider snapshots, version tokens, or dedicated report exports.

### 8.4. Total counts carry cost and point-in-time semantics

On huge datasets, **COUNT(*)** can be expensive. An API can:

- Return **exact `totalItems`** if within SLOs and budgets.
- Return an **estimate** with explicit field naming and semantics.
- Omit totals, using **hasNext/nextCursor** for navigation.

Never assume **items: []** always means the entire collection holds 0 rows. **items: []** can simply be **a trailing page**, an unmatched filter, or an empty authorized subset.

## 9. Caching: empty collections are still mutable data

### 9.1. Caching an empty query result

A **200 with []** is a valid cacheable representation under appropriate HTTP rules. However, an empty result can become non-empty the moment a matching item arrives.

Example:

1. At 10:00, **GET /orders?status=PAID** returns **items: []**.
2. At 10:01, an order is paid and enters this set.
3. If a cache holds the empty response too long without revalidation, the client keeps seeing **0 orders**.

Set **Cache-Control**, TTLs, invalidation, or conditional requests based on freshness requirements. Never treat "empty result" as immutable.

### 9.2. ETag and 304 Not Modified

If the server emits an ETag for the collection representation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "orders-paid-v3"
Cache-Control: private, max-age=0, must-revalidate

{"items": [], "totalItems": 0}
~~~

Client sends later:

~~~http
GET /orders?status=PAID HTTP/1.1
If-None-Match: "orders-paid-v3"
~~~

If the representation is **unchanged** and HTTP preconditions hold, the server may return:

~~~http
HTTP/1.1 304 Not Modified
ETag: "orders-paid-v3"
Cache-Control: private, max-age=0, must-revalidate
~~~

**304 has no response body.** It does not say the collection is empty; it tells the client to reuse its cached representation per cache rules. Once a new item changes the representation, the server returns **200** with the new data and validator (or follows published cache policies).

A collection ETag must represent **the exact selected variant**, capturing factors that determine output such as **filter, sort, page, tenant/permissions, and relevant data changes**. Picking an arbitrary single-item version across queries breaks validator accuracy.

### 9.3. Private collections and shared caches

Collections of orders, invoices, or user profiles depend on **identity and permissions**. Never let shared caches serve Tenant A's response to Tenant B merely because URLs match:

- Apply **Cache-Control: private** or **no-store** per data-protection policy.
- If using authorized gateway/CDN caching, partition keys by tenant/principal, permissions, query parameters, and invalidation events.
- Use **Vary** accurately for representation-negotiating headers; **Vary alone** never replaces access-control design.
- Invalidate stale caches when memberships or permissions change so revoked callers never read old data.

For public APIs, caching empty results saves compute; for sensitive data, prioritize authorization correctness and freshness over cache hit rates.

### 9.4. HEAD and collection state

**HEAD /orders** shares GET's header semantics while **sending no body**. Never infer from HEAD's lack of a body that a collection is empty or should return 204. A 200 HEAD response can carry `ETag`, `Content-Type`, and related headers; clients use GET to retrieve the collection representation.

## 10. Error contracts when a collection truly does not exist

When the target resource is missing, return a clear structured error such as **RFC 9457 Problem Details**:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
X-Correlation-ID: cf5e7602-3e6e-4735-ac9e-43ee1df5db1d
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "The requested workspace or task list was not found.",
  "code": "WORKSPACE_NOT_FOUND",
  "correlationId": "cf5e7602-3e6e-4735-ac9e-43ee1df5db1d"
}
~~~

**code** and **correlationId** are API-defined extension members, not required by RFC 9457. Never leak sensitive IDs, other tenants' info, SQL queries, or stack traces in `detail`. When using 404 to conceal existence, keep messages generic so they do not inadvertently confirm that a user or tenant exists.

### 10.1. Nearby status codes to separate cleanly

| Situation | Typical status | Notes |
|---|---|---|
| Missing or invalid credentials | **401 Unauthorized** | Include suitable auth challenge if applicable |
| Lacking permission on resource | **403 Forbidden** or concealing **404** | Choose per security policy |
| Target resource missing | **404 Not Found** | Distinct from existing collection with 0 items |
| Permanently deleted and API discloses it | **410 Gone** | Not mandatory to replace all 404s with 410 |
| Wrong query param type, negative page | **400 Bad Request** | Provide actionable validation codes |
| Conflict creating/updating collection | **409 Conflict** | State conflict, not reading an empty collection |
| GET matching validator under cache rules | **304 Not Modified** | Empty body from revalidation, not 0 items |
| Returning HTTP byte range | **206 Partial Content** | Not the default status for API pagination |
| Creating a new collection resource via POST | **201 Created** on success | Independent of current member count |
| Accepting background search/export job | **202 Accepted** when appropriate | Query output may appear later |

### 10.2. Never emit 404 just because a list repository returned empty

In Java, **Optional.empty()** from a single-item lookup can signify a missing resource. By contrast, **List.empty()** or **Page.empty()** from a collection query normally means a **successful empty result**. Never apply a blanket "if empty throw NotFoundException" rule across both query types.

Conversely, never return **Collections.emptyList()** when catching database errors, timeouts, or auth failures: that **disguises real outages as empty results**. Failed queries are real errors requiring 5xx or appropriate error codes, logging, and monitoring.

## 11. Java/Spring implementation: existing parent + empty collection returns 200

### 11.1. Example REST contract

Design:

~~~text
GET /workspaces/{workspaceId}/tasks?status=OPEN&page=0&size=20
~~~

Assumptions:

- Workspace must exist and the caller must have read permission.
- **status** is a valid enum value; matching tasks are not guaranteed to exist.
- **page** is 0-based; **size** is in 1–100.
- Fixed sort by **createdAt DESC, id DESC** for deterministic ordering.
- Valid queries matching 0 items always return **200** with schema **TaskCollectionResponse**.
- Missing workspace returns **404**; lacking permission returns **403 or 404** per chosen policy.

### 11.2. Illustrative Controller and DTOs

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

record TaskView(UUID id, String title, String status) {}

record PageInfo(
    int number, int size, long totalItems, int totalPages,
    boolean hasNext
) {}

record TaskCollectionResponse(List<TaskView> items, PageInfo page) {}

enum TaskStatus { OPEN, IN_PROGRESS, DONE }

@RestController
@RequestMapping("/workspaces/{workspaceId}/tasks")
class TaskCollectionController {
    private final TaskService taskService;

    TaskCollectionController(TaskService taskService) {
        this.taskService = taskService;
    }

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<TaskCollectionResponse> list(
            @PathVariable UUID workspaceId,
            @RequestParam(required = false) TaskStatus status,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            Authentication principal) {

        if (page < 0 || size < 1 || size > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid pagination parameters");
        }

        Pageable pageable = PageRequest.of(
            page,
            size,
            Sort.by(Sort.Order.desc("createdAt"),
                    Sort.Order.desc("id"))
        );

        // Service must verify workspace existence + permissions.
        // If workspace is valid and has zero tasks, return empty Page.
        Page<TaskView> result = taskService.findVisibleTasks(
            principal, workspaceId, status, pageable);

        return ResponseEntity.ok(new TaskCollectionResponse(
            result.getContent(),
            new PageInfo(
                result.getNumber(),
                result.getSize(),
                result.getTotalElements(),
                result.getTotalPages(),
                result.hasNext()
            )
        ));
    }
}
~~~

This example assumes **TaskService** handles authentication, authorization, and repository querying; imports, Spring Security config, exception mapping, and actual entities/repositories must be wired into the project. **TaskStatus** is an enum, so Spring MVC typically returns **400** on conversion failure; test the actual error body under your configuration.

**Key code takeaway:** the controller **does not inspect `result.isEmpty()` to turn 200 into 404 or 204**. It always returns 200 with **items** and metadata once the service confirms the resource is valid and the query completes.

### 11.3. Service must separate existence, permissions, and search results

Logic flow:

~~~text
findVisibleTasks(principal, workspaceId, status, pageable):
    workspace = workspaceRepository.findById(workspaceId)
    if workspace does not exist:
        throw WorkspaceNotFoundException

    authorization.checkCanReadWorkspace(principal, workspace)
    // Or return 404 instead of 403 if contract conceals existence.

    page = taskRepository.findByWorkspaceAndStatusWithinAccessScope(
        workspace, status, pageable
    )

    return page.map(toTaskView)
~~~

This is pseudocode. In production, coordinate existence and permission checks so they **do not leak resources across tenants**. You can query workspaces within the caller's authorized scope and return a single generic 404 when no visible workspace matches; above all, never treat an empty task query as proof the caller had access to the workspace.

### 11.4. Handling non-existent resources with Problem Details

~~~java
import java.net.URI;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class CollectionErrorHandler {

    @ExceptionHandler(WorkspaceNotFoundException.class)
    ResponseEntity<ProblemDetail> workspaceMissing(
            WorkspaceNotFoundException ignored) {

        ProblemDetail body =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        body.setType(URI.create(
            "https://api.example.test/problems/resource-not-found"));
        body.setTitle("Resource not found");
        body.setDetail("The requested resource was not found.");
        body.setProperty("code", "RESOURCE_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(body);
    }
}
~~~

Example uses Spring Framework 6+ **ProblemDetail**. In production, this handler can attach a correlation ID from request context while avoiding internal details outside the caller's scope.

**Never catch generic `Exception` and return 404 or `items: []`**: DB outages, downstream timeouts, query errors, and programming bugs do not turn into "empty collections" just because the controller failed to fetch data.

## 12. OpenAPI: describing consistent schemas for empty and non-empty responses

An API can return the right status code yet still break SDKs if the response schema mutates based on item count. Therefore, **OpenAPI** must define a single collection schema for **200**, used even when **items.length = 0**.

Condensed OpenAPI 3.0.3 example:

~~~yaml
openapi: 3.0.3
info:
  title: Workspace Tasks API
  version: 1.0.0
paths:
  /workspaces/{workspaceId}/tasks:
    get:
      summary: List tasks in a workspace
      description: >
        If the workspace exists and the caller is authorized,
        a query matching zero tasks still returns 200 with items as an empty array.
        A missing or undisclosed workspace may return 404.
      parameters:
        - in: path
          name: workspaceId
          required: true
          schema:
            type: string
            format: uuid
        - in: query
          name: status
          required: false
          schema:
            type: string
            enum: [OPEN, IN_PROGRESS, DONE]
        - in: query
          name: page
          required: false
          schema:
            type: integer
            minimum: 0
            default: 0
        - in: query
          name: size
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
      responses:
        "200":
          description: >
            Query succeeded; items may be [].
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/TaskCollection"
              examples:
                empty:
                  summary: Valid workspace with zero tasks
                  value:
                    items: []
                    page:
                      number: 0
                      size: 20
                      totalItems: 0
                      totalPages: 0
                      hasNext: false
        "400":
          description: Invalid query parameters
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "401":
          description: Unauthenticated
        "403":
          description: Access denied
        "404":
          description: Workspace or target resource not found
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
components:
  schemas:
    Task:
      type: object
      properties:
        id:
          type: string
          format: uuid
        title:
          type: string
        status:
          type: string
          enum: [OPEN, IN_PROGRESS, DONE]
      required: [id, title, status]
    PageInfo:
      type: object
      properties:
        number:
          type: integer
          minimum: 0
        size:
          type: integer
          minimum: 1
        totalItems:
          type: integer
          format: int64
          minimum: 0
        totalPages:
          type: integer
          minimum: 0
        hasNext:
          type: boolean
      required: [number, size, totalItems, totalPages, hasNext]
    TaskCollection:
      type: object
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Task"
        page:
          $ref: "#/components/schemas/PageInfo"
      required: [items, page]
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
      required: [type, title, status]
~~~

This sample focuses on **200/400/404** semantics and the collection schema. Production specs should add **security schemes**, 403 vs. 404 policy, non-empty examples, response headers, cache controls, correlation IDs, and 5xx/429 errors if defined.

### 12.1. Should you declare a 204 response for GET collections?

If an API **always** returns 200 with a collection representation on successful GETs, avoid listing 204 "just in case it's empty". Declaring 204 can make generated SDKs produce nullable or optional return types unnecessarily.

If an API explicitly decides to emit **both 200 and 204**, document clearly:

- **Which condition** triggers 204 and why **no representation** is returned.
- That clients **must not parse a JSON body** on 204.
- How clients obtain metadata, pagination info, and empty status without a body.
- Tests verifying **Content-Length** is never set for a non-existent body.

For new APIs, prefer a simple, uniform, SDK-friendly contract; most collection queries benefit from **200 with []**.

## 13. Testing: verifying resource existence before counting results

### 13.1. Test matrix for collection APIs

| Case | Precondition | Outcome to verify |
|---|---|---|
| Empty base collection | `/orders` valid; zero orders | **200**, `items: []`, consistent metadata |
| Non-empty collection | 3 authorized orders exist | **200**, exact 3 items and identical schema as empty case |
| Valid filter with no matches | Orders exist, none with `status=SHIPPED` | **200**, `items: []`, scoped `totalItems` is 0 |
| Invalid enum filter | `status=INVALID` | **400**, error body with code; never turns into 404 |
| Page past end | Valid query; page exceeds last page per contract | **200**, `items: []`, `hasNext=false`, never emits 416 |
| Negative page | `page=-1` | **400**, executes no invalid query |
| Oversized size | `size=9999` when max=100 | **400** or explicit clamping policy, no overload |
| Existing workspace, zero tasks | Workspace w-1 exists and caller has access | **200**, `items: []` |
| Missing workspace | w-999 has no resource | **404** if contract requires parent |
| Unauthorized caller | Caller lacks permission on w-2 | **403** or concealing **404** per policy |
| Unauthenticated | No valid token/credentials | **401** per auth config |
| DB or search timeout | Dependency fails | **Appropriate 5xx**, never returns `items: []` |
| Delete final item | Collection remains, task count drops to 0 | **200**, `items: []` on subsequent GET |
| Data updated after cache | Earlier GET was empty, then item created | Cache/revalidation never serves stale data outside policy |
| Other tenant's data | DB holds Tenant B records, caller is Tenant A | Leaks zero items, totalCount/facets/cursors of B |
| GET with `If-None-Match` | Representation unchanged | **304** when preconditions pass, no body |
| HEAD collection | Valid URI, empty or populated | HEAD returns accurate headers/status, no response body |

### 13.2. MockMvc: valid empty workspace

This example assumes `TaskCollectionController`, an existing fixture `w-1`, and an authenticated caller:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.hamcrest.Matchers.hasSize;

// Valid workspace, zero tasks:
mockMvc.perform(get("/workspaces/{id}/tasks", workspaceId)
        .param("status", "OPEN")
        .param("page", "0")
        .param("size", "20"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.items", hasSize(0)))
    .andExpect(jsonPath("$.page.totalItems").value(0))
    .andExpect(jsonPath("$.page.hasNext").value(false));
~~~

The snippet neither creates the workspace nor wires security; test fixtures handle that. This check proves **404/204 is not used for empty lists**. Pair it with non-empty response tests to verify the schema stays identical and `items` never becomes `null`.

### 13.3. MockMvc: missing parent

~~~java
// Workspace absent from data store or hidden per policy:
mockMvc.perform(get("/workspaces/{id}/tasks", missingWorkspaceId))
    .andExpect(status().isNotFound())
    .andExpect(jsonPath("$.status").value(404))
    .andExpect(jsonPath("$.code").value("RESOURCE_NOT_FOUND"));
~~~

On secured endpoints, supply valid principals/roles in tests; otherwise **401** fires before 404. In production suites, add tests confirming **workspace existence never leaks across tenants** when 404 concealment is used.

### 13.4. Testing repositories separately from APIs

At the repository layer, verify:

1. Queries filter properly and stay strictly within authorized scope.
2. Metadata counts use **identical filters and authorization**.
3. Sorting includes a clear tie-breaker.
4. Queries matching 0 rows return valid empty `Page`/`List` objects without throwing exceptions.

At the service/API layer, verify **parent existence and permissions** in the query context, HTTP status codes, JSON schemas, and error mappings. Testing only that a repository returns empty does not prove the endpoint distinguishes **non-existent workspace** from **existing workspace with zero tasks**.

## 14. Case study: multi-tenant task management REST API

### 14.1. Context

Suppose **TaskHub** serves two enterprises, **North** and **South**. Each tenant owns workspaces, and each workspace holds tasks. Supported endpoints:

~~~text
GET /workspaces/{workspaceId}
GET /workspaces/{workspaceId}/tasks?status=OPEN&page=0&size=20
GET /tasks/{taskId}
~~~

API conventions:

- Workspace IDs are server-issued UUIDs.
- Callers must authenticate and hold workspace permission.
- Tasks have statuses **OPEN, IN_PROGRESS, DONE**.
- Collection endpoints always return an object with **items and page** on success.
- Missing or tenant-concealed workspaces return 404.
- Valid pages past the end return 200 with an empty array.

### 14.2. Four queries, four meanings

| Query | Actual state | Contract response |
|---|---|---|
| North GET tasks of w-N-1 | North workspace exists with zero tasks | **200**, `items: []`, `totalItems: 0` |
| North GET tasks of w-N-2?status=DONE | Workspace has tasks, none DONE | **200**, `items: []`, `totalItems: 0` |
| North GET tasks of w-unknown | Workspace does not exist | **404** with Problem Details |
| North GET tasks of w-S-1 | Workspace belongs to South; North unauthorized | Concealing **404** or **403**, per policy |

If all four returned **404**, 404 error dashboards would flood with normal filter queries. If all four returned **200 with []**, broken routes and permission failures would go undetected.

### 14.3. Bug from initial design

The team originally wrote:

~~~java
List<Task> tasks = taskRepository.findAllByWorkspaceId(workspaceId);
if (tasks.isEmpty()) {
    throw new ResourceNotFoundException();
}
~~~

This code **failed to distinguish**:

- Workspace with zero tasks.
- Non-existent workspace.
- Workspace containing tasks the caller cannot view.
- Valid filter matching zero tasks.

As a result, the frontend showed "Workspace not found" to users who had just created a fresh workspace, tests flaked, and 404 metrics were distorted.

### 14.4. Fixing the design

The TaskHub team separated three responsibilities:

1. **Workspace lookup/authorization:** resolve the accessible workspace within tenant scope, throwing the contracted error if absent.
2. **Collection query:** apply filters, sort, and pagination inside authorized scope, returning a potentially empty `Page`/`List`.
3. **HTTP response mapping:** once step 1 succeeds and step 2 completes, return **200** with the uniform schema. Map only resource/validation/security exceptions to 4xx; never disguise dependency outages as empty lists.

They added regression tests for **existing workspace with zero tasks** and **non-existent workspace**. Post-deploy, they tracked empty-200 rates, genuine 404 rates, permission denials, and query/count latencies to verify contract behavior.

## 15. Practice exercise: designing semantically accurate collection APIs

### 15.1. Prompt

A learning platform exposes:

~~~text
GET /courses
GET /courses/{courseId}
GET /courses/{courseId}/lessons?published=true&page=0&size=10
GET /users/{userId}/enrollments
~~~

Assumed requirements:

- **/courses** is a collection resource always queryable by public users.
- Newly created courses may **have zero lessons yet**.
- Draft lessons are hidden from regular users.
- **/courses/{courseId}/lessons** requires the course to exist.
- Enrollments are viewable only by that user or an admin; policies may conceal user existence.
- `page` and `size` have published limits; valid pages past the end return an empty array.

Answer:

1. What status and body should `GET /courses` return when no courses exist?
2. What about `GET /courses/c-1/lessons` when `c-1` exists with zero lessons?
3. What about `GET /courses/c-1/lessons?published=true` when all lessons are drafts?
4. What about `GET /courses/c-999/lessons` when course `c-999` does not exist?
5. What about `GET /users/u-2/enrollments` when caller is `u-1` without permission?
6. What about `GET /courses/c-1/lessons?page=1000` when `c-1` has two pages?
7. What about `GET /courses/c-1/lessons?page=-1`?
8. Write a unified JSON schema covering collections with 0 and 2 items.
9. If an empty collection is cached, what must happen when the first lesson is published?
10. Write two tests distinguishing **missing parent resource** from **existing parent resource with empty collection**.

### 15.2. Suggested answers

| Question | Reasonable solution |
|---|---|
| 1 | **200** with **[]** or envelope **items: []** per contract |
| 2 | **200** with empty collection because the course is valid |
| 3 | **200** with empty collection because the filter is valid yet matches zero visible lessons |
| 4 | **404** because the parent course does not exist per contract |
| 5 | **403** or concealing **404** per policy; never return empty 200 to skip authorization |
| 6 | **200** with `items: []` and `hasNext=false` per stated convention |
| 7 | **400** because negative `page` is invalid |
| 8 | Identical `items` array type and metadata in both cases; never use `null` or alter schemas |
| 9 | Cache must expire/revalidate/invalidate; ETag must reflect updated representation |
| 10 | Test valid empty course returns 200 `[]`; non-existent course returns 404 Problem Details |

### 15.3. Advanced challenge

Suppose lessons are inserted concurrently while clients paginate. Propose a **deterministic sort and cursor pagination** strategy to limit duplicates/skips, and explain why **items: [] on a final page** does not prove the whole collection count is 0. If the API must support exporting all lessons in a consistent snapshot, design an **export job** flow separate from ordinary paginated GETs.

## 16. Client perspective: "empty", "error", and "loading" are three distinct states

A list UI needs at least these states:

- **Loading:** request in flight.
- **Success with data:** request succeeded and `items` is non-empty.
- **Success empty:** request succeeded, `items.length = 0`; show "No data yet" or "No results match current filters".
- **Error:** 4xx/5xx response, network timeout, or contract schema mismatch.

TypeScript client example with envelope response:

~~~typescript
type Task = {
  id: string;
  title: string;
  status: "OPEN" | "IN_PROGRESS" | "DONE";
};

type TaskCollection = {
  items: Task[];
  page: {
    number: number;
    size: number;
    totalItems: number;
    totalPages: number;
    hasNext: boolean;
  };
};

async function loadTasks(
  workspaceId: string,
  page = 0,
): Promise<TaskCollection> {
  const response = await fetch(
    "/workspaces/" + encodeURIComponent(workspaceId) +
    "/tasks?page=" + page + "&size=20",
    { headers: { Accept: "application/json" } }
  );

  if (!response.ok) {
    // Inspect Problem Details by Content-Type if present;
    // distinguish 404, 403, 400, and server/network errors.
    throw new Error("Failed to load task list");
  }

  // Contract specifies every successful GET returns 200 + JSON.
  return (await response.json()) as TaskCollection;
}

const result = await loadTasks("w-123");
if (result.items.length === 0) {
  // Valid empty state, not an exception.
}
~~~

This snippet is illustrative, omitting authentication, timeouts, detailed Problem Details parsing, and runtime schema validation. For APIs returning **204**, clients must check for an empty body before calling **response.json()**—showing why 200 with a consistent schema simplifies SDKs.

### 16.1. UI messaging should reflect context

- **Zero items:** "This workspace has no tasks yet. Create your first task."
- **Filter with no matches:** "No matching tasks found. Try adjusting your filters."
- **Page past end:** "No more results on this page." Offer navigating back or resetting cursor.
- **404 workspace:** "Workspace is unavailable or does not exist."
- **403 or concealing 404:** display policy-compliant messages without leaking restricted existence.
- **System error:** "Unable to load data. Please try again." Never display as an empty collection.

**Never use an empty array as a catch-all fallback for load errors.** Catching network errors and returning **[]** as if the call succeeded tricks users into thinking data was deleted and blinds engineering to real outages.

## 17. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Throwing `NotFoundException` whenever zero rows return | Normal filters turn into 404s | Separate resource lookups from collection queries |
| Returning 204 by default for empty GET lists | Clients miss `[]` and metadata | Prefer 200 with a uniform representation |
| Returning 200 `[]` for non-existent workspaces | Masks bad URIs and parent semantics | Validate parent existence per contract |
| Returning 200 `[]` on permission failure | Conflates access denial with empty data, hurts auditing | Return 403/concealing 404 per security policy |
| Leaving query parameters unvalidated | Bad filters silently become empty results | Validate and return structured errors |
| Returning 404 when page passes end | Treats page numbers as standalone resources against contract | Standardize pagination rules and use 200 `[]` where suited |
| Returning 206 for normal JSON pages | Conflates HTTP Range with pagination | Use 200 for ordinary pages |
| Returning `null` for `items` when empty | Forces clients to handle multiple types | Always return an array, possibly `[]` |
| Returning `items: []` with tenant-wide `totalItems` | Leaks data and yields inconsistent metadata | Compute metadata under identical filters and scope |
| Caching empty responses indefinitely | Newly created items stay invisible | Use proper TTL/revalidation/ETags or invalidation |
| Swallowing DB exceptions and returning `[]` | 5xx outages look like "no data" | Preserve error classification, observability, and retries |
| Paginating without stable sort | Duplicate or skipped items across pages | Add tie-breakers and consider cursors/snapshots |

### 17.1. A simple rule you should not apply blindly

"**Empty GET collection → 200 []**" is a strong best practice **only after verifying the target collection exists and the request is valid**. It never bypasses authentication, authorization, parent lifecycles, HTTP preconditions, or backend errors.

## 18. Design and testing checklist

- [ ] Collection URIs and member URIs are clearly distinguished in docs.
- [ ] Recognized that collections can be empty and still exist; never infer missing URIs from DB row counts alone.
- [ ] Defined parent and named-collection semantics; missing parents return contracted status codes.
- [ ] Valid empty GET collections return **200 with [] / `items: []`** and uniform metadata.
- [ ] If 204 is used on GET, a documented contract justifies it and guarantees zero JSON body.
- [ ] 404 is used only when the target resource does not exist or its existence is concealed.
- [ ] 401, 403, and concealing 404 follow security policy with zero cross-tenant leaks.
- [ ] Filters, sorts, pages, sizes, and cursors are validated; valid unmatched filters never become 404.
- [ ] Empty pages and empty collections are distinguishable via metadata/cursors where needed.
- [ ] Pagination specifies deterministic sort, indexing convention, and size bounds.
- [ ] `totalItems`, facets, and `nextCursor` reflect authorized data only.
- [ ] Cache/ETag/304 rules account for URI, filter, page, permissions, and freshness.
- [ ] OpenAPI defines one consistent 200 collection schema for both empty and populated states.
- [ ] 404/400 return safe Problem Details with clear codes and correlation IDs if supported.
- [ ] Clients render empty, error, and loading states separately; never swallow network errors into `[]`.
- [ ] Tested existing vs. missing parents, unmatched filters, past-end pages, invalid queries, authorization, caching, and dependency outages.

## 19. Takeaways and references

**Empty collections** describe **the content of a valid query result**; **non-existent collection resources** describe **target URIs and resource lifecycles**. For a valid GET collection where the caller is authorized, filters/pages are valid, and zero items match, **200 OK with [] or an `items: []` envelope** is consistent and client-friendly. **204 No Content** signals no response content and forfeits collection metadata; **404 Not Found** is reserved for missing or undisclosed target resources. Separating **"Is the target resource valid?"** from **"How many items matched?"** makes REST APIs clearer, safer, and easier to test.

References:

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET, HEAD semantics and codes **200, 204, 304, 403, 404, 410, 416**.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): storage, revalidation, and cache control for HTTP representations.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): **application/problem+json** error response format.
- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): declaring responses, collection schemas, query parameters, and error responses.
- [Spring Data — Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html): repository querying, pagination, and sorting fundamentals.
