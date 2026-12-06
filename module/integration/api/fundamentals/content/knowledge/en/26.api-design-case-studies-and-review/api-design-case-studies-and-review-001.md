# Requirements Analysis and Contract Design for Resource Catalog Management

An enterprise operating multiple warehouses needs to share a **resource type catalog** with internal applications, an ERP system, and supply partners. The catalog contains entries such as "3-ton forklift", "plastic pallet", and "inspection service", along with stable codes, classification categories, technical attributes, and usable statuses. Administrators can create, edit, publish, or deprecate catalog items; partners may only look up published entries. Data must be isolated across organizations and must not cause integrating systems to confuse versions, read incorrect statuses, or overwrite data.

A common initial request sounds simple: "Build a CRUD API for the resource catalog." Jumping straight into five endpoints misses critical questions: *Who is allowed to publish? Can a resource code be changed? Can an item already used in an order be deleted? Should DRAFT entries ever be exposed to partners? If two admins update simultaneously, who wins? What guarantees apply when syncing the entire catalog across multiple pages?*

This lesson belongs to the **Comprehensive Case Studies and API Contract Review** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Following the module's goal, we treat an API as a **communication contract between systems**: designing request–response models, data, HTTP semantics, errors, compatibility, security, reliability, and performance driven by integration needs. The lesson walks through a complete practice case from **requirements analysis → domain modeling → contract drafting → decision review → testing assumptions and failure cases**.

**Scope note:** The scenario, endpoints, quota values, retention durations, and sample data in this lesson are simulated examples. This is a catalog of **resource type definitions**, not an inventory store of individual physical equipment; a real contract must be confirmed with business stakeholders and consumers before implementation.

## 1. Learning Outcomes

After this lesson, you can:

- Turn vague "catalog management" requests into testable **use cases, actors, invariants, constraints, and acceptance criteria**.
- Define boundaries between **Catalog, Category, CatalogItem** and inventory, pricing, or booking systems.
- Choose URIs, HTTP methods, request/response models, validation, and error contracts based on **business meaning**.
- Design the **DRAFT → ACTIVE → ARCHIVED lifecycle** with per-operation and per-resource authorization.
- Solve **stable codes, code collisions, concurrency, idempotency, and error messaging** for integrators.
- Publish **list/search/filter/sort/pagination/cache** rules without making false consistency promises.
- Analyze **multi-tenancy, performance limits, observability, audit, events, versioning, and migration** in a realistic case.
- Use a **review checklist and contract test matrix** to catch defects before releasing the API.

## 2. Identifying the Business Problem Before Thinking About Endpoints

The hypothetical organization has three primary user groups:

| Group | Tasks | Primary concerns |
| --- | --- | --- |
| **Catalog administrators** | Create drafts, edit attributes, reassign categories, publish/deprecate | Data accuracy, permissions, change history |
| **Operations / ERP applications** | Sync the catalog to select resource types in ordering or warehouse workflows | Stable codes, filtering, pagination, change detection |
| **External partners** | Read published entries for integration | No draft leakage, clear docs, actionable errors |

Another group is the **API operations team**: they need visibility into traffic, quotas, latency, integration errors, permissions, and version lifecycles.

### Chosen business data model

- `Catalog`: the management namespace for a catalog set belonging to **one tenant**.
- `Category`: a classification group within a catalog; may be hierarchical, provided cycles are prevented.
- `CatalogItem`: an identified and described **type** of resource; for example, the "3-ton electric forklift" type.
- `Tenant`: the organization owning the catalog and its permissions.
- `Actor`: an authenticated user or service principal.

**Out of scope as entities:** specific forklifts with serial numbers, stock counts, physical locations, rental schedules, current prices, or orders. Those have their own lifecycles and owners. A catalog item can be **referenced by ID/code** from other systems, without turning into inventory itself.

## 3. Gathering Requirements Through Questions with Design Consequences

Do not start interviews by asking "which GET/POST/PATCH endpoints do we need?" Ask about actual behavior:

1. **Who creates and who approves?** Can an administrator publish immediately, or is a `catalog:publish` role required?
2. **What is the unit of identity?** Server-assigned `id` or business-assigned `code`? Can `code` change after consumers have stored it?
3. **Are catalogs shared across tenants?** If so, who owns them and has write access? This case chooses **one tenant per catalog**, with no mixed data.
4. **Which statuses are needed?** Can an ACTIVE item be edited? Can ARCHIVED items still be read?
5. **Once an item is used in orders**, must deprecating it preserve historical references?
6. **Are extended attributes** fixed per industry or per category? Who controls their schema?
7. **How large is the list?** Hundreds or millions of items? Are search and incremental sync required?
8. **How often does data change?** How quickly do consumers need updates?
9. **When a network error** occurs during a POST item creation, can it be safely retried?
10. **When two admins edit the same item**, how must conflicts be handled?
11. **Do sensitive data** and role-specific fields need to be stripped from external responses?
12. **How are versioning and deprecation** communicated to slow-upgrading ERPs/partners?

Every answer produces **one or more contract rules**, not just implementation tickets.

## 4. Turning Requirements into User Stories and Acceptance Criteria

| Actor | Need | Testable criterion |
| --- | --- | --- |
| Partner | View published items of an authorized catalog | GET list never returns DRAFT/ARCHIVED unless permitted |
| ERP | Look up by code/id | Stable code; never returns another tenant's data |
| Editor | Create a draft item with a new code | POST returns 201/Location; code unique per catalog |
| Editor | Edit name/attributes with a valid revision | PATCH requires `If-Match`; stale ETag returns 412 |
| Publisher | Publish a valid item | Publish succeeds only with required fields and valid category |
| Publisher | Deprecate an item | ARCHIVED cannot be selected for new transactions, yet historical records remain referenceable |
| Partner | Browse catalogs of thousands of items | Clear cursor/sort/limit semantics; never loads all at once |
| Operator | Diagnose failed requests | Request ID, error code, metrics/traces available |
| Security reviewer | Enforce tenant/resource authorization | Every operation checks authorization after authentication |

### Example of a concrete acceptance criterion

> For a caller holding only `catalog:read` on catalog A, calling `GET /v1/catalogs/A/items` returns only ACTIVE items belonging to A. If the caller changes the path to an unauthorized catalog B, the server **must not disclose B's name, item count, or item IDs**, including via cursors, search, or error messages.

This is a **security criterion translatable into a contract test**, unlike a vague statement like "ensure data security."

## 5. Scope Boundaries: What Goes Into Version 1?

### In scope v1

- Manage categories and items within an authorized catalog.
- Create new items in DRAFT status; update allowed fields.
- Publish (ACTIVE) and deprecate (ARCHIVED).
- Read by ID, and list/filter/basic search with pagination.
- Stable identifiers, per-catalog uniqueness.
- Multi-tenant authorization, optimistic concurrency, idempotent creation.
- Error contract, audit, observability, and integration support.

### Out of scope v1

- Managing serialized individual units, inventory counts, or asset allocation.
- Pricing/promotions and payment transactions.
- Booking, rentals, or warehouse inbound/outbound operations.
- Advanced full-text search with custom relevance ranking.
- Cross-tenant shared catalogs and complex sharing permissions.
- Permanent deletion of published and referenced items.
- Large synchronous bulk imports in a single HTTP request.
- Infinite history sync solely via a collection cursor.

Items excluded from v1 are **not banned forever**; they are separated so the first contract remains verifiable and extensible.

## 6. Quality Attributes and Non-Functional Questions

| Dimension | Sample requirement | Design impact |
| --- | --- | --- |
| **Security** | No cross-tenant or cross-role reads/writes | Resource-scoped authorization, server-derived tenant |
| **Reliability** | POST retries create no duplicates | Idempotency key + unique constraints |
| **Concurrency** | Concurrent edits never silently overwrite | `ETag`/`If-Match` and revision |
| **Performance** | Lists are never unbounded | Cursor, hard page cap, query indexes |
| **Freshness** | GET detail reflects commits; search may lag if using a separate index | Publish the consistency model of each read path |
| **Compatibility** | Codes and field meanings stay stable | Versioning, migration, tolerant readers |
| **Observability** | Errors traceable per request/operation | Logs, metrics, traces, audit |
| **Accountability** | Who published/archived and when | Audit records / transactional outbox |
| **Resilience** | DB/queue timeouts cause no duplicate effects | Transactions, retry budgets, reconciliation |
| **Data quality** | ACTIVE items have valid category and attributes | Validation and state transition guards |

For instance, a target like "GET detail p95 250 ms" is only an **illustrative SLI/SLO** that must be measured against real load, environment, and thresholds — never written as an SLA before verification.

## 7. Domain Model: Clearly Defining Catalog, Category, and CatalogItem

```mermaid
classDiagram
  class Tenant {
    +tenantId: string
  }
  class Catalog {
    +id: string
    +tenantId: string
    +code: string
    +displayName: string
  }
  class Category {
    +id: string
    +catalogId: string
    +parentCategoryId: string?
    +code: string
    +status: ACTIVE|ARCHIVED
  }
  class CatalogItem {
    +id: string
    +catalogId: string
    +categoryId: string
    +code: string
    +name: localized map
    +attributes: object
    +status: DRAFT|ACTIVE|ARCHIVED
    +revision: integer
  }
  Tenant "1" --> "*" Catalog
  Catalog "1" --> "*" Category
  Catalog "1" --> "*" CatalogItem
  Category "1" --> "*" CatalogItem
```

### Key relationships

- One `Catalog` belongs to **one tenant**.
- `Category`/`CatalogItem` belongs strictly to its own **catalog**.
- `CatalogItem.categoryId` must reference a category **in the same catalog**.
- If a category tree exists, `parentCategoryId` cannot form a cycle.
- `CatalogItem.code` is unique **within a catalog**, with explicit normalization rules.
- The server assigns an opaque, stable `id`; never use names as keys.
- `revision` increments on business data changes to support concurrency.
- Never trust caller-supplied `categoryId` or `tenantId` in the body without validation.

**Domain entities differ from JSON representations.** `tenantId` may be omitted for some callers, yet the server must still enforce it for authorization and query filtering.

## 8. Example of a Catalog Item

```json
{
  "id": "itm_8f7d",
  "catalogId": "cat_warehouse",
  "code": "FORKLIFT_3T",
  "name": {
    "vi": "Xe nâng 3 tấn",
    "en": "3-ton forklift"
  },
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {
    "maxLoadKg": 3000,
    "powerType": "electric"
  },
  "status": "DRAFT",
  "revision": 3,
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:35:00Z"
}
```

### Field design questions

- `id`: server-generated, opaque, never reused.
- `code`: chosen by business, normalized and kept stable by server; **renaming disallowed in v1**.
- `name`: localized map; policy specifies required locales before ACTIVE.
- `description`: bounded string; are empty strings or nulls allowed? Must be published.
- `unit`: enum/controlled list, not free text.
- `attributes`: not infinitely open; validated by resource category and complexity caps.
- `status`: governed by a state machine; callers cannot edit directly via ordinary PATCH.
- `revision`: domain version; do not mechanically equate with a strong ETag across all representations.
- `createdAt/updatedAt`: RFC 3339 UTC, server-controlled.

### A catalog item is not a physical instance

A catalog item `"FORKLIFT_3T"` describes a **type of equipment**, not how many units are currently in the warehouse. Stock and reservations live in another domain, preventing the catalog API from accidentally promising inventory accuracy.

## 9. Codes, IDs, Names, and Stability

A common design mistake is using `name` as a reference key. When the Vietnamese display name changes, ERP can no longer locate the item.

| Field | Role | v1 policy |
| --- | --- | --- |
| `id` | Stable technical identifier | Immutable, opaque, system-wide unique |
| `code` | Business identifier within catalog | Unique per catalog; immutable after creation |
| `name.vi` | Display content | Updatable under validation |
| `categoryId` | Classification relation | Changeable if category is in the same catalog and valid |
| `revision` | Detects conflicting updates | Incremented by server on every commit |
| `status` | Lifecycle | Changed only via authorized business actions |

### Code normalization policy

Example choice:

```text
Allowed: uppercase A-Z, digits 0-9, underscore, hyphen
Length: 2..40 characters
Comparison: exact after server-defined normalization
Example: FORKLIFT_3T
Scope: (catalogId, normalizedCode)
```

Do not implicitly treat `"forklift_3t"` and `"FORKLIFT_3T"` as distinct codes if the business considers them identical. **Define normalization and conflict handling explicitly.**

**Do not reuse codes of ARCHIVED items** if historical systems still reference those codes. Reusing them requires a strict versioned-reference contract; this case prohibits reuse.

## 10. Lifecycle Design Instead of Arbitrary CRUD

```mermaid
stateDiagram-v2
  [*] --> DRAFT: Create item
  DRAFT --> ACTIVE: Publish
  ACTIVE --> ARCHIVED: Archive
  DRAFT --> ARCHIVED: Abandon draft
  ARCHIVED --> [*]: Retained for history
```

### Illustrative business rules

- **DRAFT:** editable by editors; invisible to partners. May be created missing fields required only for publication.
- **ACTIVE:** visible to authorized partners. Publishable only if `name.vi`, an ACTIVE category, and required attributes are valid.
- **ARCHIVED:** excluded from lists of "newly selectable items", while callers authorized for historical references can read detail per policy.
- **No direct ARCHIVED → ACTIVE transition in v1.** Restoring requires a dedicated workflow/v2 review flow.
- `status` cannot be updated directly via regular PATCH, preventing bypass of validation and `catalog:publish` permissions.

### Separating the "archive" action from HTTP DELETE

An item already used in orders should not be physically deleted and strip meaning from historical records. Instead of `DELETE`, the API provides a **business action archive** preserving IDs/codes, audits, and references. If DELETE is unsupported on the route, return 405 with an appropriate `Allow` header rather than secretly deleting items just to "complete CRUD."

## 11. Operation Decision Table

| Use case | Method/route | Semantics |
| --- | --- | --- |
| View catalog | `GET /v1/catalogs/{catalogId}` | Read metadata and permissions |
| List categories | `GET /v1/catalogs/{catalogId}/categories` | Read, filtered by permissions |
| Create category | `POST /v1/catalogs/{catalogId}/categories` | Server assigns ID, validates tree |
| Edit category | `PATCH /v1/catalogs/{catalogId}/categories/{categoryId}` | Conditional update |
| List items | `GET /v1/catalogs/{catalogId}/items` | Filtering, pagination |
| View item | `GET /v1/catalogs/{catalogId}/items/{itemId}` | Read + ETag |
| Create draft | `POST /v1/catalogs/{catalogId}/items` | 201 + Location, idempotency |
| Edit item | `PATCH /v1/catalogs/{catalogId}/items/{itemId}` | Merge Patch + If-Match |
| Publish | `POST /v1/catalogs/{catalogId}/items/{itemId}/publish` | Business transition DRAFT→ACTIVE |
| Archive | `POST /v1/catalogs/{catalogId}/items/{itemId}/archive` | Business transition ACTIVE→ARCHIVED |

**Not every action needs a verb-like route**, but publish/archive carry distinct business semantics and guards, making action endpoints clearer than patching `status`. Document these choices in the contract rather than inferring from "REST must use DELETE."

### Resource hierarchy

Having `catalogId` in the URI clarifies context. Still, the server must verify the item genuinely belongs to that catalog; never authorize catalog A and then fetch an item from catalog B by ID.

## 12. Sketching the End-to-End Integration Flow

```mermaid
sequenceDiagram
  participant E as Catalog editor
  participant API as Catalog API
  participant DB as Canonical database
  participant W as Outbox relay
  participant P as Partner app

  E->>API: POST /items (Idempotency-Key)
  API->>DB: Create DRAFT in tenant/catalog
  DB-->>API: Commit item
  API-->>E: 201 + Location + ETag
  E->>API: PATCH /items/{id} (If-Match)
  API->>DB: Conditional update
  API-->>E: 200 + new ETag
  E->>API: POST /items/{id}/publish
  API->>DB: Validate + DRAFT to ACTIVE + outbox
  API-->>E: 200 ACTIVE
  DB->>W: Committed outbox entry
  W-->>P: CatalogItemPublished event
  P->>API: GET /items?status=ACTIVE
  API-->>P: Authorized paginated list
```

The diagram shows that **POST creating a draft does not mean publishing**. A read-only partner must not see the item until the publish workflow finishes. Meanwhile, **event delivery** may occur after commit; clients must not assume every consumer is updated merely because the publisher received `200`.

## 13. Role- and Resource-Based Authorization Matrix

| Actor | List ACTIVE | Read DRAFT | Create/PATCH draft | Publish | Archive |
| --- | --- | --- | --- | --- | --- |
| Partner authorized on catalog | Yes | No | No | No | No |
| Tenant viewer | Yes | Per internal policy | No | No | No |
| Catalog editor | Yes | Yes within assigned catalog | Yes | No | No |
| Catalog publisher | Yes | Yes within assigned catalog | Per separate editor permission | Yes | Yes |
| Tenant admin | Yes | Yes within assigned catalog | Yes | Yes | Yes |

**Roles in the table are policy assumptions**, not a universal security enum for every organization. Scopes like `catalog:read`, `catalog:write`, `catalog:publish` are only one layer; final authorization must combine **actor + action + resource + tenant + status/context**.

### Principle: never use client-supplied tenant as source of truth

Wrong:

```typescript
// Unsafe: tenantId taken from caller-controlled query.
const items = await db.items.findMany({
  where: { tenantId: request.query.tenantId }
});
```

Conceptually right:

```typescript
// Pseudocode: authorizeCatalogAccess verifies identity, tenant, role.
const permittedCatalog = await authorizeCatalogAccess(
  principal,
  request.params.catalogId,
  "catalog:read"
);
const items = await db.items.findMany({
  where: {
    tenantId: permittedCatalog.tenantId,
    catalogId: permittedCatalog.id,
    status: "ACTIVE"
  }
});
```

**Do not treat JWT `tenant_id` plus route `catalogId` as sufficient proof without verifying scope/resource binding.** Pagination, counts, and search must all filter by permissions **before** returning results.

## 14. Defining Public and Admin View Contracts

One option keeps the same resource URI while varying **response projections by permission**:

- **Partner view:** ACTIVE items and published fields only.
- **Editor/admin view:** can read DRAFT items and internal editing fields.
- **Audit view:** separated channel and permissions; never dumps full history in regular GET item calls.

There is a trade-off: if response bytes vary by role on the same URI, **caching/ETag/Vary** must be designed carefully. Alternatively, keep **one canonical public representation** for GET detail and use a separate admin endpoint for edit views if isolation is simpler.

In this lesson, we choose:

1. `GET /items` defaults to ACTIVE for all roles; admins may pass `status=DRAFT` when authorized.
2. `GET /items/{id}` lets admins read DRAFT per permissions; partners read ACTIVE only.
3. Responses include **only policy-allowed fields**, never serializing raw database entities.
4. Sensitive/audit metadata is retrieved through a separate API with explicit permissions.

**`Cache-Control: private, no-store`** is a simple illustrative choice for permission-sensitive data, not the only solution. Shared CDNs must guarantee zero tenant or role cross-leakage before enabling caching.

## 15. Input Schemas vs. Response Schemas

An item creation request contains only fields the client is allowed to set:

```json
{
  "code": "FORKLIFT_3T",
  "name": {
    "vi": "Xe nâng 3 tấn",
    "en": "3-ton forklift"
  },
  "description": "Dùng cho vận hành kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {
    "maxLoadKg": 3000,
    "powerType": "electric"
  }
}
```

**Clients must not set** `id`, `catalogId` in the body, `tenantId`, `status`, `revision`, `createdBy`, `createdAt`, or audit fields. The server derives the catalog from the authorized path, the tenant from verified policy, and IDs/timestamps internally.

### Request schemas differ from response schemas

| Field | Create request | Update PATCH | Response |
| --- | --- | --- | --- |
| `code` | Required | Immutable | Included |
| `name.vi` | Optional for DRAFT; required to publish | Mutable with validation | Included per view |
| `name.en` | Optional | Mutable | Included if present |
| `categoryId` | Required in v1 | Mutable if valid | Included |
| `unit` | Required | Mutable per policy | Included |
| `attributes` | Optional DRAFT | Mutable per category schema | Included |
| `status` | Client cannot set | Cannot PATCH directly | Included |
| `revision` | Server-managed | Read-only | Included |
| `createdAt/updatedAt` | Server-managed | Read-only | Included |

Never reuse a single DTO for POST, PATCH, GET, and the ORM entity. That invites **mass assignment**, letting callers inject internal fields in JSON to escalate privileges.

## 16. Invariants That Must Hold Across Every Endpoint

Key invariants to enforce in the domain, transactions, or database:

1. `code` is unique per `catalogId`, **including ARCHIVED items**.
2. `CatalogItem.categoryId` must share the same `catalogId`; no cross-tenant foreign keys.
3. On publish, the category must be ACTIVE, and the item must have `name.vi` and minimum attributes.
4. `ARCHIVED` items cannot be selected for new transactions by active integrations.
5. `revision` increments once per committed change (or per published policy).
6. Items may only be published from `DRAFT` by an authorized caller.
7. Status and timestamps are server-managed.
8. Retries of the same logical create/publish never create duplicate items or duplicate logical publish events.
9. Validation does not replace authorization: a schema-valid item in another tenant remains inaccessible.
10. No "delete all" operation accidentally erases IDs/codes still referenced by historical consumers.

### Allocation of responsibilities

- **Request validation:** format, types, sizes, required/unknown fields.
- **Domain policy:** state machine, business attributes, state-transition permissions.
- **Database constraints:** unique codes, foreign-key integrity, transactional consistency.
- **Integration contract:** response/error/code/consistency guarantees, retry semantics.
- **Audit/outbox:** proof of committed actions.

Do not place invariants solely in frontend forms or OpenAPI specs. ERPs and backend services call the API directly.

## 17. Mapping Use Cases to an HTTP API Contract

Endpoint design must align with HTTP semantics:

| Method | Safe? | Idempotent per HTTP semantics? | Usage |
| --- | --- | --- | --- |
| `GET` | Yes, no intended business side effects | Yes | Read detail/list |
| `POST` | No | Not by default | Create item, publish/archive actions |
| `PATCH` | No | Not guaranteed by default | Partial updates with preconditions |
| `PUT` | No | Yes in replacement semantics | Not chosen for v1 without full-replacement semantics |
| `DELETE` | No | Yes in intended effect | Not implemented for published items; use archive |

**`Idempotency-Key` on POST** is an API-level contract, not a property that makes every POST automatically HTTP-idempotent. A `PATCH` with `If-Match` prevents lost updates, while retry responses after success still require an explicit policy.

## 18. GET Detail Contract: Stable URIs and Permission-Scoped Representations

Suppose an editor authorized to read a DRAFT item calls:

```http
GET /v1/catalogs/cat_warehouse/items/itm_8f7d HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r3-editor-v1"
Cache-Control: private, no-cache
X-Request-Id: req_013a

{
  "id": "itm_8f7d",
  "catalogId": "cat_warehouse",
  "code": "FORKLIFT_3T",
  "name": {"vi": "Xe nâng 3 tấn", "en": "3-ton forklift"},
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {"maxLoadKg": 3000, "powerType": "electric"},
  "status": "DRAFT",
  "revision": 3,
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:35:00Z"
}
```

`X-Request-Id` is a **convention header in this example**, not an HTTP standard requirement.

### Why return an ETag?

Clients need a **validator for the current representation** to support revalidation and conditional updates. A strong ETag must reflect its corresponding representation; if bytes differ between editor and partner views or between v1 and v2, **never share the same strong ETag merely because the domain revision matches**.

`Cache-Control: private, no-cache` allows a private cache to store the representation while requiring revalidation before reuse. More sensitive data can use `private, no-store` per policy. **Do not enable shared CDN caching for tenant/role-dependent data without proper cache keys and authorization isolation.**

### Conditional GET

Client sends its ETag:

```http
GET /v1/catalogs/cat_warehouse/items/itm_8f7d HTTP/1.1
If-None-Match: "itm_8f7d-r3-editor-v1"
Authorization: Bearer <access-token>
```

If the validator still matches the representation the client is permitted to view:

```http
HTTP/1.1 304 Not Modified
ETag: "itm_8f7d-r3-editor-v1"
Cache-Control: private, no-cache
```

**The server must check authorization before returning any response that could disclose resource existence.** `If-None-Match` is not a license to confirm prior access.

## 19. Item Creation Contract: POST, Location, and Idempotency

Create request:

```http
POST /v1/catalogs/cat_warehouse/items HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-forklift-3t-intent-0001

{
  "code": "FORKLIFT_3T",
  "name": {"vi": "Xe nâng 3 tấn", "en": "3-ton forklift"},
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {"maxLoadKg": 3000, "powerType": "electric"}
}
```

If valid and the actor is a catalog editor:

```http
HTTP/1.1 201 Created
Location: /v1/catalogs/cat_warehouse/items/itm_8f7d
Content-Type: application/json
ETag: "itm_8f7d-r1-editor-v1"
Cache-Control: no-store
X-Request-Id: req_0101

{
  "id": "itm_8f7d",
  "catalogId": "cat_warehouse",
  "code": "FORKLIFT_3T",
  "name": {"vi": "Xe nâng 3 tấn", "en": "3-ton forklift"},
  "description": "Loại thiết bị nâng hàng trong kho.",
  "categoryId": "category_lifting",
  "unit": "piece",
  "attributes": {"maxLoadKg": 3000, "powerType": "electric"},
  "status": "DRAFT",
  "revision": 1,
  "createdAt": "2026-11-27T09:00:00Z",
  "updatedAt": "2026-11-27T09:00:00Z"
}
```

### What the contract must state explicitly

- `POST` creates a **DRAFT**; it does not auto-publish to partners.
- The server generates `id` and timestamps; `Location` is the URI of the new resource.
- `code` is unique per catalog, including archived items.
- `Idempotency-Key` is **required** for POST create and kept identical across retries of the same logical intent.
- A request reusing an old key with a different fingerprint is rejected rather than silently creating a second item.
- If the response is lost, the client retries with the same key; never assume "timeout means not created."
- If a **different request/new key** collides on `code`, return `409 CATALOG_ITEM_CODE_CONFLICT` with authorized guidance to inspect existing IDs.
- Return `201` only after the creation transaction commits; background acceptance requires a separate `202`/job/status path.

### Request rejected for sending server-managed fields

```json
{
  "code": "FORKLIFT_3T",
  "status": "ACTIVE",
  "tenantId": "another-tenant",
  "createdBy": "admin"
}
```

Do not silently let clients control these fields. Here, choose a **strict input schema** and return validation errors for disallowed fields; internally still enforce a field allowlist and authorization checks.

## 20. Edit Contract: PATCH and Optimistic Concurrency

An editor reads item r3 and updates `description`:

```http
PATCH /v1/catalogs/cat_warehouse/items/itm_8f7d HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
Accept: application/json
If-Match: "itm_8f7d-r3-editor-v1"

{
  "description": "Xe nâng điện tải trọng tối đa 3 tấn."
}
```

If the resource and ETag still match:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r4-editor-v1"
Cache-Control: no-store

{
  "id": "itm_8f7d",
  "code": "FORKLIFT_3T",
  "description": "Xe nâng điện tải trọng tối đa 3 tấn.",
  "categoryId": "category_lifting",
  "status": "DRAFT",
  "revision": 4
}
```

The response above is abbreviated for illustration; **a real API must return the full published response schema**, rather than varying lengths arbitrarily. In implementation, return the full standard detail shape from GET unless the spec defines a separate projection.

### Concurrent modification

If another admin already updated the item to r4, the stale request carrying ETag r3 receives:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/stale-representation",
  "title":"The resource has changed",
  "status":412,
  "code":"STALE_ITEM_VERSION"
}
```

The client must **re-GET the resource, determine the business merge**, and then send an update with the new precondition. Never auto-retry the old request by stripping `If-Match`.

### Missing If-Match

If the API mandates preconditions on every PATCH:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/precondition-required",
  "title":"If-Match is required for this operation",
  "status":428,
  "code":"IF_MATCH_REQUIRED"
}
```

`428` fits a contract requiring preconditions; clearly document that the server requires a strong ETag from GET detail or how the corresponding revision is obtained.

## 21. JSON Merge Patch: Nulls, Omitted Fields, and Locked Fields

In `application/merge-patch+json`, **an omitted field** remains unchanged; a field set to `null` means **removing that member** from the object under JSON Merge Patch semantics.

```json
{
  "description": null,
  "name": {"en": "Electric forklift 3t"}
}
```

If `description` is optional, the contract may permit clearing it. If `name.vi` is required while the item is ACTIVE, removing `name.vi` must be rejected. For nested objects, Merge Patch applies recursively to JSON members rather than replacing the entire `name` object when only `name.en` is sent.

### Update rules

| Change | DRAFT | ACTIVE | ARCHIVED |
| --- | --- | --- | --- |
| Edit description | Yes | Yes, must satisfy public rules | No in v1 |
| Add name translation | Yes | Yes, conditionally | No |
| Change `categoryId` | Yes if same catalog | Yes if category valid | No |
| Change `code` | No | No | No |
| Change `status` via PATCH | No | No | No |
| Change `tenantId`/`createdAt` | No | No | No |
| Remove `name.vi` | Allowed in DRAFT per policy | No | No |

The server uses a **field allowlist and JSON Schema** rather than merging requests directly into an ORM entity. To support JSON Patch (RFC 6902), publish its media type/ops/path/from and audit rules separately; **never treat JSON Merge Patch and JSON Patch as interchangeable**.

## 22. Publish: A Guarded Business Transition

Editors cannot self-publish via `PATCH {"status":"ACTIVE"}`. The actor requires a separate publish permission.

```http
POST /v1/catalogs/cat_warehouse/items/itm_8f7d/publish HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "itm_8f7d-r4-editor-v1"
Idempotency-Key: publish-item-8f7d-intent-0001
Accept: application/json
```

If in DRAFT state and all constraints pass:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r5-editor-v1"
Cache-Control: no-store

{
  "id": "itm_8f7d",
  "code": "FORKLIFT_3T",
  "status": "ACTIVE",
  "revision": 5,
  "publishedAt": "2026-11-27T10:00:00Z"
}
```

This response is also abbreviated for presentation; a complete contract must specify the exact response shape. When returning the standard detail representation, all required item fields must be present.

### When is publishing allowed?

- Caller holds `catalog:publish` on **that exact catalog**.
- Item is still `DRAFT` and ETag matches.
- Category is `ACTIVE` and in the same catalog.
- `name.vi`, `unit`, and required attributes are valid.
- `code` does not conflict, and business rules are satisfied.
- Status update and outbox/audit **commit together** under a reliable strategy.

Never return `200 ACTIVE` before the publish transaction actually commits in a synchronous contract. If queued, design a separate `202`/operation-status flow.

### Valid failure responses

| Condition | Sample HTTP and code |
| --- | --- |
| Missing publish scope | `403 FORBIDDEN` |
| Item not visible within permissions | `404 RESOURCE_UNAVAILABLE` |
| Category inactive or missing required data | `422 ITEM_NOT_PUBLISHABLE` |
| Stale ETag | `412 STALE_ITEM_VERSION` |
| Item already ARCHIVED | `409 INVALID_STATE_TRANSITION` |
| Same key with different request intent | `409 IDEMPOTENCY_KEY_REUSED` |
| Operation with same key currently running | `409 OPERATION_IN_PROGRESS` or `202` per policy |

**A completed identical key and request** may replay its result per contract, even though the item is now ACTIVE. This differs from a **new** publish request carrying a new key and stale ETag, which must trigger precondition/state checks per policy.

## 23. Archive: Deprecating for New Transactions While Preserving History

```http
POST /v1/catalogs/cat_warehouse/items/itm_8f7d/archive HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "itm_8f7d-r5-editor-v1"
Idempotency-Key: archive-item-8f7d-intent-0001
Accept: application/json
```

Success per contract choice:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "itm_8f7d-r6-editor-v1"

{
  "id": "itm_8f7d",
  "code": "FORKLIFT_3T",
  "status": "ARCHIVED",
  "revision": 6,
  "archivedAt": "2026-11-27T11:00:00Z"
}
```

Archiving does not delete IDs/codes or transaction history. Consuming systems must understand:

- ARCHIVED items cannot be selected for new orders/registrations.
- Past orders still resolve `itemId`/code via **stored snapshots or authorized endpoints**.
- Partner public lists exclude archived items by default; detail reads for archived items require an explicit historical access policy.
- Never replace an archived item with a new item reusing the same code.
- Archiving produces an audit event and, in event-driven integrations, `CatalogItemArchived`.
- Do not default to "DELETE" or treat `404` as physical deletion.

## 24. Category Tree: Relationships and Cycle Detection

Example:

```text
catalog: cat_warehouse
category: handling
  category: lifting
    item: FORKLIFT_3T
  category: pallets
    item: PALLET_PLASTIC
category: services
  category: inspection
    item: SAFETY_INSPECTION
```

Requirements:

1. `parentCategoryId`, if set, must belong to the **same catalog** and tenant.
2. A category cannot be an ancestor of itself (no cycles).
3. Enforce a **max hierarchy depth** to protect performance.
4. Do not archive a category containing ACTIVE items without a handling/migration workflow.
5. Do not physically delete a category referenced by history.
6. Every category code has clear scope and normalization.
7. Publish tree sorting rules and subtree query behavior.
8. If listing categories supports a parent filter, authorize that filter before querying.

### Why not accept an arbitrary nested JSON tree to save?

Deeply nested payloads invite stack overflows, expensive recursive queries, and tangled authorization. In v1, managing individual categories via resource IDs and transactional constraints keeps risks controlled. Bulk tree mutations can be a dedicated workflow with dry-run/validation if genuinely needed.

## 25. GET Collection and Pagination Contract

Request:

```http
GET /v1/catalogs/cat_warehouse/items?limit=2&status=ACTIVE&categoryId=category_lifting HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "itm_8f7d",
      "code": "FORKLIFT_3T",
      "name": {"vi": "Xe nâng 3 tấn"},
      "categoryId": "category_lifting",
      "status": "ACTIVE",
      "updatedAt": "2026-11-27T10:00:00Z"
    },
    {
      "id": "itm_8f8a",
      "code": "FORKLIFT_1T",
      "name": {"vi": "Xe nâng 1 tấn"},
      "categoryId": "category_lifting",
      "status": "ACTIVE",
      "updatedAt": "2026-11-27T09:30:00Z"
    }
  ],
  "pageInfo": {
    "limit": 2,
    "nextCursor": "opaque_cursor_abc",
    "hasNextPage": true
  }
}
```

This is a **list projection** declared distinctly from the detail response. Publish the list item schema explicitly instead of letting consumers guess whether list items carry all GET detail fields.

Next page:

```http
GET /v1/catalogs/cat_warehouse/items?limit=2&status=ACTIVE&categoryId=category_lifting&cursor=opaque_cursor_abc HTTP/1.1
Authorization: Bearer <access-token>
```

### Example pagination policy

| Property | Contract |
| --- | --- |
| `limit` | Integer 1–100; default 25 |
| `status` | Defaults to ACTIVE; DRAFT/ARCHIVED require appropriate permissions |
| `categoryId` | Exact filter by category in the same catalog |
| `q` | Optional search on code and name; max 100 characters |
| Sort | `updatedAt DESC, id DESC` |
| `nextCursor` | Opaque string or null |
| `hasNextPage` | Boolean |
| Cursor TTL | e.g., 15 minutes |
| Scope | Tenant, catalog, filters, sort, authorization |
| Invalid/expired | Machine-readable error code |
| Consistency | Does not promise a snapshot across mutating data unless snapshot support exists |

**Search semantics for `q`** must be bounded explicitly: here it performs simple substring/token matching while preserving `updatedAt` ordering; never silently switch sort order to relevance without publishing it.

## 26. Keyset Cursors and Stable Ordering

Sorting only by `updatedAt DESC` can duplicate or skip records sharing the same timestamp at page boundaries. Use a unique tie-breaker `id DESC`.

Conceptual SQL:

```sql
SELECT id, code, status, updated_at
FROM catalog_items
WHERE tenant_id = :authorized_tenant
  AND catalog_id = :catalog_id
  AND status = 'ACTIVE'
  AND category_id = :category_id
  AND (
    updated_at < :cursor_updated_at
    OR (
      updated_at = :cursor_updated_at
      AND id < :cursor_item_id
    )
  )
ORDER BY updated_at DESC, id DESC
LIMIT :page_size_plus_one;
```

This is an **illustrative query**, omitting `q` search, indexes, collation, null handling, and field-level authorization. The crucial point: **tenant/catalog/filters run inside the query before pagination**, and cursors are verified and scope-bound; a cursor from another tenant cannot fetch data.

### Cursors do not guarantee a snapshot

`updatedAt` can change between pages, causing items to shift positions. Keyset paging improves stability over offsets in many cases, yet **does not guarantee zero duplicates or zero omissions over mutating datasets**. If clients need a full consistent snapshot, provide snapshot tokens, read timestamps, or a dedicated mechanism. Never promise "exactly-once item traversal" on an ordinary collection API.

## 27. ERP Sync Case: Lists Are Not Change Feeds

ERPs typically have two needs:

1. **Initial sync:** fetch all currently ACTIVE items.
2. **Incremental sync:** detect which items changed status, name, or attributes.

A list cursor with a 15-minute TTL is **not a durable checkpoint for a system running over months**. A later phase can introduce a dedicated changes API, such as:

```http
GET /v1/catalogs/cat_warehouse/changes?since=opaque_change_token HTTP/1.1
Authorization: Bearer <access-token>
```

However, **this endpoint is not in v1 scope for this case**. It belongs in the backlog for separate design: change-token retention, ordering and deletion/archival events, at-least-once delivery, deduplication, authorization, and expired-token handling.

### If only the list endpoint exists initially

- Clients process page by page and deduplicate by stable ID.
- Periodically re-scan the full list when datasets are small, understanding snapshot limits.
- Provide a detail/historical reference API for archived items.
- Avoid naive `updatedAt > lastSeenAt` queries when timestamps collide, clocks skew, or updates run concurrently.
- If strict completeness is required, **clarify the requirement before committing**; never mask gaps by claiming "cursors guarantee full sync."

## 28. Error Contract: Consistent Codes, Consistent Recovery

An integration API needs consistent **HTTP status + machine-readable code + semantics**. Problem Details example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_028c

{
  "type": "https://api.example.test/problems/catalog-code-conflict",
  "title": "Catalog item code already exists",
  "status": 409,
  "code": "CATALOG_ITEM_CODE_CONFLICT",
  "detail": "The code is already in use in this catalog.",
  "requestId": "req_028c"
}
```

**Do not always return the conflicting item's ID**: the caller may lack permission to know that an item exists or is in DRAFT. Provide links only after checking authorization and disclosure policy.

### Error table to publish

| HTTP | Sample `code` | Reason | What the client should do |
| --- | --- | --- | --- |
| `400` | `INVALID_QUERY` | Invalid cursor/filter or syntax | Fix query |
| `401` | `UNAUTHENTICATED` | Missing/expired token or wrong audience | Refresh/authenticate |
| `403` | `FORBIDDEN` | Missing action/resource permission | Do not blind-retry |
| `404` | `RESOURCE_UNAVAILABLE` | Missing or concealed per policy | Verify ID/permissions; no enumeration |
| `409` | `CATALOG_ITEM_CODE_CONFLICT` | Unique code conflict | Pick another code or look up if authorized |
| `409` | `INVALID_STATE_TRANSITION` | Publish/archive from invalid state | GET state and adjust workflow |
| `409` | `IDEMPOTENCY_KEY_REUSED` | Same key, different request | Fix client; do not hot-retry |
| `409` | `OPERATION_IN_PROGRESS` | Same key currently executing | Poll/wait per policy |
| `412` | `STALE_ITEM_VERSION` | `If-Match` no longer matches | GET and reconcile |
| `415` | `UNSUPPORTED_MEDIA_TYPE` | PATCH body has wrong Content-Type | Send Merge Patch |
| `422` | `ITEM_VALIDATION_FAILED` | Invalid field values/business constraints | Fix payload |
| `422` | `ITEM_NOT_PUBLISHABLE` | Missing required fields or invalid category | Supply required data |
| `428` | `IF_MATCH_REQUIRED` | Missing mandatory precondition | GET ETag then retry action |
| `429` | `REQUEST_RATE_LIMITED` | Quota exceeded | Follow `Retry-After`/backoff |
| `503` | `SERVICE_UNAVAILABLE` | Service/dependency temporarily constrained | Retry within budget; write outcome may be UNKNOWN |

Specific HTTP mappings for `INVALID_QUERY`, `ITEM_VALIDATION_FAILED`, and others are **contract choices in this example**, not rigid universal mandates.

### Field errors

```json
{
  "type":"https://api.example.test/problems/validation",
  "title":"Item validation failed",
  "status":422,
  "code":"ITEM_VALIDATION_FAILED",
  "fieldErrors":[
    {"path":"/attributes/maxLoadKg","code":"INVALID_RANGE"},
    {"path":"/name/vi","code":"REQUIRED_BEFORE_PUBLISH"}
  ]
}
```

Keep `fieldErrors[].path` consistent (e.g., JSON Pointer) and **never force clients to parse natural-language `detail` strings**. Never echo sensitive input values back in error bodies.

## 29. HTTP Validation and Data Limits

Illustrative policy:

| Field/area | Rule | Reason |
| --- | --- | --- |
| `code` | 2–40 chars matching defined regex | Uniqueness and interoperability |
| `name.vi` | 1–200 Unicode characters to publish | Display and data quality protection |
| `description` | ≤2,000 characters, optional | Prevent oversized payloads |
| `categoryId` | Same catalog; ACTIVE category to publish | Referential integrity |
| `attributes` | Max 20 keys, typed per category | Cost control and schema consistency |
| `q` | Max 100 characters | Search abuse protection |
| `limit` | 1–100 | Query cost cap |
| HTTP body | e.g., max 64 KiB | API ingress protection |
| Rate | e.g., 120 reads/min/client-tenant | Capacity/fairness |

Distinguish **UTF-8 bytes** from Unicode characters, and **nullable** from optional/missing. Enforce aligned limits across OpenAPI and the gateway. If the gateway caps bodies at 64 KiB while docs claim 128 KiB, that is documentation drift.

### Never validate solely on the client

Clients can bypass UIs, call the API directly, or send malformed JSON via SDKs. The server must validate fields, content type, size, types, enums, object depth, and business relationships.

## 30. Security: Test for IDOR/BOLA During Design

Consider the path:

```text
GET /v1/catalogs/cat_A/items/itm_B
```

If `itm_B` belongs to catalog B, the API **must not** return it simply because the actor has `catalog:read` on catalog A. Scope **both catalog and item**.

### Four verification layers

1. **Authentication:** valid token/session/principal.
2. **Action permission:** can the caller read, write, publish, or archive?
3. **Resource relationship:** does the item/category belong to the exact catalog/tenant?
4. **State/field permissions:** are DRAFT, ARCHIVED, and internal attributes allowed to be viewed/edited?

Conceptual SQL:

```sql
SELECT i.*
FROM catalog_items i
JOIN catalogs c ON c.id = i.catalog_id
WHERE i.id = :item_id
  AND i.catalog_id = :authorized_catalog_id
  AND i.tenant_id = :authorized_tenant_id
  AND c.tenant_id = :authorized_tenant_id;
```

This SQL illustrates scoping only. Actor/action/field checks must run at the appropriate policy boundary/DB layer; RLS can supplement but does not replace domain authorization.

### Lists, search, and counts

If a query fetches 100 system-wide items first and filters permissions in application memory, callers can get short pages, leaked counts, timing leaks, or missed records. **Apply authorization filters in the query before limit/cursor/count**, and never trust client-supplied tenant IDs.

## 31. Retries, Idempotency, and Race Conditions

A client POSTs with key K, the server commits the item, and the `201` response is lost:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Catalog API
  participant D as Database
  C->>A: POST /items, Idempotency-Key K
  A->>D: Atomic claim K + insert item
  D-->>A: Commit itm_8f7d
  A--xC: Response 201 lost
  C->>A: Retry same request and K
  A-->>C: Replayed existing result (no new item)
```

### What must be documented

- Key scope example: `tenant + client + operation + key`.
- Fingerprint includes method/route/normalized business request.
- Retention minimum, e.g., 24 hours from recording.
- Same key/same request: replay result or operation status per contract.
- Same key/different request: `409 IDEMPOTENCY_KEY_REUSED`.
- Same key while operation in progress: `409 OPERATION_IN_PROGRESS` or `202` with status URL.
- After TTL, replay is no longer guaranteed; unique `(catalogId, code)` still prevents duplicate codes, **though callers must reconcile the existing item**.
- Replay must still verify appropriate identity/tenant/resource authorization.

### Unique constraints as an additional layer of defense

Checking "code does not exist yet" before inserting has a race condition. Put a **unique index/constraint** on `(catalog_id, normalized_code)` and map collisions cleanly to a `409` error with clear semantics. Idempotency keys and unique codes protect against **two different kinds of duplication**.

### Publishing also needs duplicate protection

Replaying the same key K after a successful publish can return the stored outcome per contract. If a publisher sends a new key when the item is already ACTIVE, that is an invalid new transition; handle status/ETag per policy and never emit a second `Published` event.

## 32. Caching and Conditional Requests

Read-heavy catalogs are prime candidates for caching, yet **tenant- and role-scoped data** requires care.

| Scenario | Possible strategy | Risk |
| --- | --- | --- |
| GET public item within one tenant | Private cache + ETag | Stale reads after publish/archive |
| GET editor DRAFT | `no-store` or private revalidation | Leaking drafts to partners |
| GET filtered ACTIVE list | Cursor-bound responses, short TTL if cached | Mixing filters/tenants or hard invalidation |
| Shared CDN cache | Only when representations and permissions allow | Cross-tenant data leakage |
| POST/PATCH/publish/archive | Do not cache outside explicit rules | Stale state or wrong replays |

If the server returns an `ETag`, the strong validator must match the **representation bytes**. Never share one strong ETag between an editor response containing private fields and a partner response with different content.

### Invalidation

An ARCHIVED item may linger in a client cache or search index. The contract must state:

- How fresh list data is expected to be, and what TTL or invalidation applies.
- Ordering apps must verify the item is ACTIVE **at transaction creation time**, never trusting a stale catalog cache.
- Conditional `If-None-Match` GETs must check authorization and never leak resource existence via `304`.
- When attributes change, detail ETags and search/index caches must update consistently.
- If event notifications are used, webhooks **do not automatically guarantee instant updates across all consumers**.

## 33. Data Consistency and Search Indexes

A design may store canonical catalog data in a DB while powering `q` via an asynchronously updated search index:

```mermaid
flowchart LR
  A["POST/PATCH/Publish"] --> B["Canonical Catalog DB"]
  B --> C["Transactional outbox"]
  C --> D["Search index updater"]
  C --> E["Change event publisher"]
  F["GET /items/{id}"] --> B
  G["GET /items?q=..."] --> D
```

### Publish realistic consistency guarantees

- `GET detail` can observe committed state if the backend provides read-your-writes on the primary store.
- `GET list/search` may lag due to indexing/outbox delay.
- When reading from replicas, even detail reads can suffer replication lag; **do not promise read-your-writes if the implementation cannot guarantee it**.
- A newly published ACTIVE item may not immediately appear in search results; clients should check detail/status when exact confirmation is needed.
- Archival may lag in the search index; **transactional systems** must verify canonical state rather than relying on search results to authorize or select items.

Set index freshness SLOs only after measuring real behavior; never promise "guaranteed within 1 second" without instrumentation.

## 34. Events, Webhooks, and Audit After Publish

Consumers may want event notifications when items are published or changed:

```json
{
  "eventId":"evt_catalog_81",
  "eventType":"catalog.item.published",
  "schemaVersion":"1.0",
  "occurredAt":"2026-11-27T10:00:00Z",
  "catalogId":"cat_warehouse",
  "itemId":"itm_8f7d",
  "itemRevision":5
}
```

This is an **optional event proposal** if needed, not mandatory in API v1. Safe implementation requires:

- Emit only after the business transaction commits.
- Use a **transactional outbox** or equivalent durable mechanism so commits never drop events.
- Keep `eventId` stable per **occurrence**, with a distinct `deliveryId` per webhook attempt.
- Consumers handle **at-least-once/out-of-order** delivery if specified; inbox deduplicates by event ID and respects revisions.
- Publish signature/secret rotation, retries, ACK semantics, dead-letter queues, and retention.
- Keep editor-only fields and PII out of partner payloads.
- Enforce subscription authorization across tenants.

### Audit vs. webhooks

Audit records capture **who published, under which permissions, which resource, and the COMMITTED outcome**, subject to compliance retention and integrity controls. Webhooks push **change notifications to consumers** and may be retried, delayed, or missed if a receiver is down. **Never substitute webhook delivery logs for audit logs.**

## 35. Minimal OpenAPI Spec for Core Paths

An OpenAPI 3.1 excerpt lets tooling validate list and create requests/responses:

```yaml
openapi: 3.1.0
info:
  title: Example Resource Catalog API
  version: 1.0.0
  description: >
    Example contract. See developer guides for lifecycle,
    tenant authorization, cursor expiry, retry and idempotency.
servers:
  - url: https://api.example.test
paths:
  /v1/catalogs/{catalogId}/items:
    parameters:
      - name: catalogId
        in: path
        required: true
        schema: {type: string}
    get:
      operationId: listCatalogItems
      security:
        - bearerAuth: []
      description: >
        Ordered by updatedAt DESC, id DESC. Default status ACTIVE.
        Cursor is opaque and scoped to tenant, catalog and filters.
      parameters:
        - name: status
          in: query
          schema:
            type: string
            enum: [DRAFT, ACTIVE, ARCHIVED]
            default: ACTIVE
          description: DRAFT/ARCHIVED require additional permissions
        - name: categoryId
          in: query
          schema: {type: string}
        - name: q
          in: query
          schema: {type: string, maxLength: 100}
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 25
        - name: cursor
          in: query
          schema: {type: string}
      responses:
        '200':
          description: Page of visible catalog items
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ItemPage'
        '400':
          description: Invalid query or cursor
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '429':
          description: Rate limited
    post:
      operationId: createCatalogItem
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema: {type: string, minLength: 1, maxLength: 128}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateItem'
      responses:
        '201':
          description: Draft item created
          headers:
            Location:
              schema: {type: string}
            ETag:
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Item'
        '409':
          description: Code or idempotency conflict
        '422':
          description: Invalid item input
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateItem:
      type: object
      additionalProperties: false
      required: [code, categoryId, unit]
      properties:
        code: {type: string, minLength: 2, maxLength: 40}
        name:
          type: object
          additionalProperties: {type: string}
        description:
          type: [string, 'null']
          maxLength: 2000
        categoryId: {type: string}
        unit:
          type: string
          enum: [piece, kg, hour, service]
        attributes:
          type: object
          maxProperties: 20
    Item:
      type: object
      required: [id, catalogId, code, categoryId, unit, status, revision]
      properties:
        id: {type: string}
        catalogId: {type: string}
        code: {type: string}
        name:
          type: object
          additionalProperties: {type: string}
        description: {type: [string, 'null']}
        categoryId: {type: string}
        unit: {type: string}
        attributes: {type: object}
        status:
          type: string
          enum: [DRAFT, ACTIVE, ARCHIVED]
        revision: {type: integer, minimum: 1}
        createdAt: {type: string, format: date-time}
        updatedAt: {type: string, format: date-time}
    ItemPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Item'
        pageInfo:
          type: object
          required: [limit, hasNextPage, nextCursor]
          properties:
            limit: {type: integer}
            hasNextPage: {type: boolean}
            nextCursor: {type: [string, 'null']}
```

This is a **minimal sample**, omitting many endpoints, resource-level scopes, full error schemas, examples, ETag semantics, publish/archive, category-specific attribute validation, and role-specific projections. In production, complete the list-item schema rather than referencing detail `Item` if a shorter projection is actually returned, and finish all operation definitions.

**OpenAPI alone cannot enforce** uniqueness, state machines, search consistency, or `Idempotency-Key` retention. Those require prose specifications and contract/integration tests.

## 36. Reviewing Designs via Decisions and Evidence, Not Personal Preference

Before publishing a contract, record **non-obvious decisions**:

| Decision | Why chosen | Alternative | What to verify |
| --- | --- | --- | --- |
| One tenant per catalog | Simplifies v1 data isolation | Global/shared catalog | Do partners actually need shared catalogs? |
| Item type, not physical asset | Avoids mixing inventory domain | Single all-in-one entity | Distinct business owners and lifecycles |
| Immutable code | Preserves ERP references | Allow rename with aliases | Is there a real code-rename/migration demand? |
| DRAFT→ACTIVE→ARCHIVED | Controls public visibility | Boolean `enabled` | Are multi-step approvals needed? |
| POST publish/archive actions | Preserves guards/state semantics | PATCH status | Do SDKs support action operations cleanly? |
| Soft archive, no hard delete | Preserves reference history | Physical DELETE | Applicable data retention/erasure regulations? |
| Cursor, max 100 | Protects load and large datasets | Offset pagination | Do consumers need arbitrary page jumps? |
| If-Match on updates | Prevents lost updates | Last-write-wins | Do consumers read ETags and handle 412? |
| Idempotency-Key on create | Prevents duplicate retries | Unique code only | Handling distinct request bodies on same key |
| Public status ACTIVE by default | Prevents draft leakage | Separate admin API | Are view caching and permissions clear? |

**Every decision rests on a rationale and an assumption**, not "REST mandates it." If an assumption changes, revisit the contract and migration cost.

## 37. Reviewing Across Three Consumer Journeys

### Journey A: partner syncs catalog into ERP

1. Obtain a token with `catalog:read` on the granted catalog.
2. Call `GET /v1/catalogs/{catalogId}/items?status=ACTIVE&limit=50`.
3. Loop with `nextCursor` until `null`.
4. Store `id/code` as foreign references and names for display.
5. When a code disappears from the ACTIVE list, **do not delete ERP history**; consult lifecycle policy or event/change feed updates.
6. If the cursor expires, restart and deduplicate; never decode tokens client-side.
7. On `429`, respect `Retry-After`, budgets, and quotas.

**Risk:** list traversal is not a snapshot. For mission-critical data, clarify requirements and use a stronger sync contract.

### Journey B: administrator creates and publishes an item

1. Choose code, category, and attributes.
2. `POST /items` with Idempotency-Key → `201 DRAFT`.
3. On response timeout, retry **with the exact same logical key and payload**, never generating a new key.
4. `GET /items/{id}` to retrieve ETag.
5. `PATCH` allowed fields with `If-Match`; resolve conflicts on `412`.
6. An actor with `catalog:publish` calls `POST /publish` with ETag and key.
7. Server verifies category, required fields, state, and authorization transactionally.
8. GET detail confirms ACTIVE; search index/events may lag per policy.

**Risk:** an admin may be able to create without having permission to publish, and **POST create does not publish the item**.

### Journey C: partner handles an ARCHIVED item

1. ERP previously stored `itemId` in historical orders.
2. API archives the item and excludes it from ACTIVE lists.
3. To display history, ERP accesses the snapshot saved at transaction time or an **authorized historical detail contract**.
4. When creating new orders, the transactional domain checks canonical ACTIVE status; stale catalog caches cannot "re-validate" an ARCHIVED item.
5. Never reuse an archived item's `code` so historical references never point to a new resource.

**Risk:** "removing from active selection" differs from "deleting from the database and breaking every reference."

## 38. Comparing Common Design Alternatives

| Concern | Option A | Option B | Case choice |
| --- | --- | --- | --- |
| Item creation | Client sends `PUT /items/{code}` | Server assigns ID via `POST /items` | POST because server assigns ID and code uniqueness |
| Updates | Full replacement PUT | Partial PATCH of allowed fields | Merge Patch + If-Match |
| State transitions | PATCH `status` | POST publish/archive action | Action routes to enforce guards |
| Removal | DELETE item | Archive preserving history | Archive |
| Listing | Offset `page=N` | Cursor/keyset | Cursor with stable ordering |
| Search | Primary DB query | Async search index | Start with DB; if indexed, publish lag |
| Syncing | Periodic full list scan | Change feed/snapshot | v1 list; change feed requires separate review |
| Concurrency | Last-write-wins | ETag/If-Match | ETag to avoid lost updates |
| Data split | Separate DB per version | Shared canonical domain + adapters | Canonical domain, versioned contract |
| Realtime updates | Client polling | Events/webhooks | Only when justified and security-reviewed |

No single option wins in every scenario. Reviews must weigh **client capability, reliability, operational cost, security, and compatibility**.

## 39. Verifying "API as a Contract" Across Layers

```mermaid
flowchart TD
  C["Consumer ERP / Partner / Admin"] --> G["Gateway: authn, quotas, routing"]
  G --> A["API adapter: version, schema, errors"]
  A --> P["Authorization policy + domain commands"]
  P --> D[("Canonical catalog DB")]
  P --> O["Transactional audit/outbox"]
  O --> E["Search index / events"]
  G -.-> T["Metrics and request logs"]
  A -.-> T
  P -.-> T
```

Separation of duties:

- **Gateway:** TLS, coarse routing, token validation per config, rate limiting, and request size limits.
- **API adapter:** representation mapping, HTTP status codes, input schemas, content negotiation.
- **Domain/application service:** object/action/field authorization, state transitions, revisions, business constraints.
- **Database:** atomicity, uniqueness, referential integrity, transactions.
- **Outbox/relay:** event and audit dispatch per consistency/retention policy.
- **Observability:** operational logs/traces/metrics (never a substitute for audit logs).
- **Consumer:** handles retries, pagination, and version compatibility per published contract.

Do not rely solely on the gateway to authorize item IDs, because gateways rarely understand **item–catalog–tenant relationships** and publication state. Conversely, never force consumers to infer database errors or internal transactions from HTTP responses.

## 40. Concurrency Pseudocode: Precondition Within a Single Transaction

Suppose the DB stores `revision`. An update can use a CAS condition:

```sql
BEGIN;

UPDATE catalog_items
SET description = :new_description,
    revision = revision + 1,
    updated_at = :now
WHERE id = :item_id
  AND catalog_id = :authorized_catalog_id
  AND tenant_id = :authorized_tenant_id
  AND revision = :expected_revision
  AND status IN ('DRAFT', 'ACTIVE');

-- If affected rows != 1: rollback and classify 404/412/409
-- based on permissions, revision, and state without cross-tenant leakage.

INSERT INTO audit_outbox (
  audit_event_id, operation_id, event_type, payload
) VALUES (
  :audit_event_id, :operation_id,
  'CATALOG_ITEM_UPDATED', :redacted_audit_data
);

COMMIT;
```

This is **conceptual SQL**: record the audit only when the update actually succeeds, check affected rows before INSERT, enforce constraints and transaction rollback, and never leak resource existence. To support ETags, the API must translate `If-Match` into the **corresponding domain revision check**, avoiding confusion between strong ETags of distinct representations.

### Contention between publish and edit

If an editor PATCHes r4→r5 while a publisher simultaneously tries to publish with ETag r4, one operation must receive **412** per policy. The publisher must re-GET r5 and inspect the updated attributes before retrying publish. **Never use a stale version to publish edits the publisher has not seen.**

## 41. Request–Response Contract Test Matrix

| Scenario | Request / preconditions | Expected result |
| --- | --- | --- |
| Valid GET ACTIVE | Authorized reader on catalog | `200`, matching field projection |
| Partner GET DRAFT | Lacks draft permission | `404`/`403` per non-disclosure policy |
| GET item in wrong catalog | ID belongs to another catalog | No data leaked; auth test passes |
| GET list | `limit=100` | Succeeds up to max if quota allows |
| GET list | `limit=101` | Validation error code; no overloaded query |
| Filter/sort/cursor | Cursor with altered filter | Invalid cursor; never mixes scopes |
| Expired cursor | Past TTL | Distinct error + restart guidance |
| Valid POST create | Unused code, authorized editor | 201, Location, ETag, DRAFT |
| POST duplicate code | New key, same code | 409 code conflict |
| POST same key/payload | Retry after lost response | One item; replayed result per policy |
| POST same key/diff payload | Different intent | Conflict; no new item created |
| Valid PATCH | Editor, current ETag | 200, revision incremented |
| PATCH missing If-Match | Precondition required | 428 |
| PATCH stale ETag | Revision changed | 412, no lost update |
| PATCH `status` | Non-updatable field | Validation/forbidden error per contract |
| Valid publish | Publisher, eligible DRAFT | ACTIVE, accurate event/audit |
| Publish missing name/category | Invariant fails | 422 ITEM_NOT_PUBLISHABLE |
| Publish without permission | Editor without publish role | 403, state unchanged |
| Archive ACTIVE | Authorized publisher | ARCHIVED and excluded from active list |
| Archive DRAFT | If abandoning drafts allowed | Moves to ARCHIVED with audit |
| Archive ARCHIVED (new key) | Invalid state (except same-key replay) | Error per contract |
| DELETE item | Unsupported method | 405 + appropriate Allow header |
| Unauthorized tenant | Any route | Zero items/counts/categories disclosed |
| Conditional GET item | Matching If-None-Match, authorized | 304 |
| Unauthorized GET If-None-Match | Partner lacking DRAFT access | Never returns 304 leaking existence |
| Body/complexity cap | Over-limit payload | 413/422 per policy |
| Rate limit | Quota exceeded | 429, Retry-After if documented |

**Test both success and error semantics.** Contract tests checking only happy-path JSON fail to catch state-machine bugs, IDORs, or lost updates.

## 42. Data and Business Contract Test Matrix

| Invariant | Fault-inducing scenario | How to verify |
| --- | --- | --- |
| Unique code per catalog | Two concurrent POSTs with same code | Unique constraint + one conflict outcome |
| Cross-catalog foreign key | Category from another catalog | 422/404 and item not persisted |
| No category cycles | Re-parent ancestor under descendant | Atomic rejection |
| Publish guard | Item missing `name.vi` | Stays non-ACTIVE, clear error |
| Archived code reserved | New item reusing archived code | Conflict |
| Monotonic revision | Two PATCHes with same ETag | Only one commits; one gets 412 |
| Event once per transition | Retry publish with same key | One logical event occurrence; multiple deliveries allowed |
| No mass assignment | POST with `tenantId/status` | Rejected/ignored per strict contract; no privilege escalation |
| Intact history | Archive a referenced item | Old orders retain meaning; new orders blocked |
| Accurate tenant counts | GET list/count across two tenants | Never leaks another tenant's totals |
| Search eventual consistency | Publish then query index | Matches published freshness policy |
| Cache isolation | Editor views DRAFT, partner probes URL | Zero response leakage |
| Replay after TTL | Same create intent much later | No duplicate business code; reconciliation path |
| Audit completeness | Transaction commits while relay down | Outbox preserves record and delivers later |
| Consumer compatibility | Add optional field/enum | Legacy SDK runs compatibility suite per policy |

Where determinism is hard (especially eventual consistency and races), use **test controls/fault injection** in authorized test environments rather than waiting for random failures.

## 43. Testing Common Operational Failures

```mermaid
flowchart TD
  A["Integration test scenario"] --> B{"Fault injected"}
  B -->|Commit then lost response| C["Retry same key, one item"]
  B -->|Concurrent PATCH| D["One success, one 412"]
  B -->|Outbox relay down| E["Commit durable, eventual delivery"]
  B -->|Search index lag| F["GET detail vs list freshness contract"]
  B -->|Auth policy revoked| G["No data leak even with old cursor"]
  B -->|429/503| H["Backoff; no retry storm"]
```

Questions tests must probe:

1. If `201` vanishes right after commit, can the client locate the created item?
2. If the process restarts during publish, do audit/outbox preserve accurate state?
3. If a DB connection times out, does the API know **for sure** whether the transaction committed?
4. If a user's permission is revoked between pages, is the old cursor rejected?
5. If an event is delivered multiple times, does the consumer deduplicate properly?
6. If a category is ARCHIVED after an item becomes ACTIVE, do invariants hold?
7. If the quota service fails, does the system fail-open or fail-closed per policy?
8. If metadata contains huge strings or deeply nested JSON, do quotas/validation protect the service?
9. If a new schema adds an enum, how do strict legacy clients behave?
10. If a cached ACTIVE item is now ARCHIVED, does order creation check authoritative state?

**Do not measure only 2xx/5xx counts.** An HTTP `200` returning cross-tenant data or allowing an invalid transition is far worse than a transient `500`.

## 44. Performance Review: Large Catalogs and Hard Queries

Suppose a tenant holds 2 million items and 30,000 categories, and editors hold permissions on subsets of catalogs. Risks include:

- Unpaginated `GET /items` returning excessive rows.
- Large `OFFSET` causing slow scans.
- High-complexity `q` searches with unbounded wildcards.
- Unconstrained `attributes` bloating indexes.
- Recursive `GET category tree` queries running too deep or looping.
- N+1 category/permission lookups per item.
- Exact `totalCount` exhausting resources on every page.
- Filtering ACTIVE/DRAFT **after** pagination.
- Batch calls across many categories spawning query storms.
- Search index lag misleading users into thinking publish failed.

### Evidence-based optimization paths

1. Page caps, query bounds, max attribute size/depth.
2. Indexes aligned with tenant/catalog/status/filter/sort, verified via query plans.
3. Keyset cursors with tie-breakers and consistent predicates.
4. Authorization predicates pushed into queries, avoiding N+1 policy calls where feasible.
5. Caching scoped to authorized representations with accurate validators.
6. Rate/cost budgets, concurrency limits, and per-tenant fairness.
7. Background import/export jobs instead of unbounded synchronous bulk APIs.
8. Performance tests with realistic data volumes and search index lag.
9. Metrics for p95/p99, error rates, DB pools, queue lag, and business outcomes.
10. Documenting real limits so gateway caps never drift from OpenAPI.

**Fast performance on a small dataset does not prove scalability**; inspect query shapes and real data sizes before committing.

## 45. Changelog and Contract Evolution

Even after v1 ships, new requests emerge:

- Add optional `manufacturer`.
- Add unit `set`.
- Add state `SUSPENDED` distinct from ARCHIVED.
- Allow renaming `code` while preserving aliases.
- Provide a change feed for ERP.
- Add multi-parent category trees.
- Move from synchronous publish to an approval workflow.

### Assessing change impact

| Change | Risk |
| --- | --- |
| Add optional response field | Strict decoders may fail; requires privacy review |
| Add required create field | Existing clients receive 422 |
| Change meaning of `code` | Historical references break despite unchanged schema |
| Add enum `SUSPENDED` | Exhaustive switches in legacy SDKs break |
| Change default sort | Sync cursors may skip/duplicate |
| Switch publish `200` to `202` | Legacy clients assume item is already ACTIVE |
| Reduce max page size from 100 to 20 | Previously valid workloads fail |
| Change auth scope | Clients hit 403; requires migration |
| Change cursor TTL | Scheduled jobs may fail to resume |
| Switch JSON Merge Patch to JSON Patch | Alters Content-Type and semantics |

**Backward compatibility covers syntax, semantics, and behavior.** Writing a v2 doc does not authorize silently changing v1 responses still in production. Breaking changes require versioning/migration guides and parallel support windows when consumers cannot upgrade simultaneously.

## 46. Partner Documentation Package

For external teams to integrate reliably, provide:

- **OpenAPI 3.1/reference** with full paths, methods, schemas, parameters, errors, and security.
- **Quickstart** covering token retrieval, GET list, GET detail, POST draft (admin), publish, and pagination.
- **Lifecycle guide** explaining states, permissions, and archived historical references.
- **Pagination and consistency guide** covering sorting, cursor TTL, and invalid/expired behavior.
- **Retry/idempotency guide** detailing scope, fingerprinting, retention, and UNKNOWN outcomes.
- **Authorization guide** covering tenant/catalog scopes and 403/404 non-disclosure.
- **Limits policy** stating page caps, body size, query complexity, quotas, and `429 Retry-After`.
- **Error catalog** listing stable machine codes, field errors, and client actions.
- **Webhook/change feed guide** if implemented, with schemas, retention, replay, and signatures.
- **Versioning/changelog/deprecation policy** and SDK compatibility matrix.
- **Sandbox fixtures** with DRAFT, ACTIVE, ARCHIVED, cross-catalog IDs, and stale ETags.
- **Support guide** for capturing request IDs, timestamps, routes/versions without sending secrets.

A developer portal listing `POST /items` with a JSON schema alone is not enough for a partner to understand **publish state, retries, permissions, consistency, and contract evolution**.

## 47. Design Review Meeting: Questions That Catch Flaws Early

A design review should never simply project OpenAPI and ask "everyone good?" Structure it by stakeholder role:

| Reviewer | Critical challenge questions |
| --- | --- |
| Product/domain owner | Is an item a **resource type** or physical unit? Does ARCHIVED break history? |
| ERP integrator | When syncing 100,000 items, can mutating data cause missed entries? |
| Security reviewer | Could a partner see DRAFTs via another ID or old cursor? |
| API designer | Does PATCH distinguish missing from null? Are error codes stable? |
| Data architect | Are unique codes and same-catalog FKs enforced at the DB layer? |
| Reliability engineer | Can a retry after a lost response create a second item or event? |
| SRE | Are quotas, ETags, indexes, SLOs, dashboards, and runbooks in place? |
| Client SDK maintainer | How are 412/429/409 and new enums handled? |
| Audit/compliance reviewer | Who published/archived, which outcome committed, and what is the retention? |
| Partner support | Are request IDs, guides, sandboxes, examples, and migration paths ready? |

### Questions that must be answered before sign-off

- Can partners GET ARCHIVED items by ID or only via a historical API?
- When the same code exists in two catalogs across two tenants, how is uniqueness scoped?
- If a user holds `catalog:write` without `catalog:publish`, can they attempt to PATCH status?
- If a category is archived right as an item is published, how does the transaction verify it?
- If the same key arrives after TTL, how does the caller know whether the operation occurred?
- If GET detail hits primary while list hits a search index, how is lag documented?
- If strong ETags cover multiple role-based representations, how are ETags generated?
- If an ACTIVE item has external consumers storing its code, what breaks if "rename code" is added?
- If consumers demand "exact sync of all changes", is a change feed or snapshot contract needed?
- Who owns releasing and migrating a breaking change?

**"The code will handle it" is not an acceptable answer** when consumers depend on that behavior. Put it in the contract, docs, and tests.

## 48. Signs of an Immature Contract

| Red flag | Risk |
| --- | --- |
| "CRUD" is the entire requirements doc | Unclear states, permissions, and domain invariants |
| Single JSON schema for create/update/detail | Mass assignment; wrong required/readOnly rules |
| `tenantId` taken from request body | Cross-tenant access |
| `GET /items` has no page cap or sort | OOM, timeouts, missed/duplicated sync items |
| `name` used as reference key | Renaming breaks consumers |
| Archive implemented as hard delete | Broken history and references |
| `PATCH status=ACTIVE` bypasses workflow | Publishing skips validation/authorization |
| POST lacks retry/idempotency | Duplicate creation on timeout |
| No unique constraint on code | Race condition when editors create concurrently |
| PATCH lacks revision/If-Match | Lost updates |
| Shared `ETag` across different JSON shapes | Broken representation validator |
| 403/404 reveals item names outside permissions | Enumeration / IDOR |
| Clients decode cursors themselves | Encoding changes break clients |
| Claiming cursor = snapshot | Incorrect when data mutates |
| Debug log treated as authoritative audit | May log pre-commit or drop records |
| Treating HTTP 2xx as proof publish events arrived | Async delivery can lag |
| OpenAPI states max 100, gateway blocks at 50 | Documentation drift |
| Adding new enum without compatibility review | Strict SDK decoders crash |
| v2 change silently alters v1 semantics | Breaks legacy clients |

**Red flags do not prescribe a single fix**, but signal where decisions, evidence, or tests are still missing.

## 49. Integration Case Study: From Requirements to an Evaluable Contract

Put yourself in the API designer's seat. Business stakeholders add these requirements:

> A partner needs to import the full equipment catalog nightly; the catalog holds 100,000 items with ~2,000 daily changes. Administrators want to rename ACTIVE items, while ERP may still display old names temporarily. Some items are discontinued and appear in historical orders. The partner also has unstable connectivity, so item-creation POSTs may be retried.

### Step 1 — Group the questions

**Identity and domain**

- Are `itemId` and `code` stable?
- Does an ARCHIVED item still need historical lookup?
- Is renaming `name` without changing `code` allowed?

**Consistency and sync**

- Does "nightly full import" require an exact snapshot or best-effort results?
- If zero missed changes are required, is there a change feed, sequence, or snapshot?
- How long can the search index lag?

**Reliability**

- How are POST retries with the same key/payload handled?
- On lost response, where can the client look up `operationId` or the item by code?
- When two editors edit concurrently, do we choose last-write-wins or CAS/ETag?

**Security**

- Which catalogs can each party access?
- Can partners see DRAFTs or internal metadata?
- How are archived items accessed via historical references?

### Step 2 — Lock in conditional decisions

| Requirement | Decision in this lesson | Open items to confirm |
| --- | --- | --- |
| Stable ERP reference | `id`/`code` immutable | Alias rules if business later wants code renames |
| Rename ACTIVE item | PATCH with ETag, code unchanged | Impact on historical orders and display |
| Deprecation | ARCHIVE, keep ID/code | Permissions for GET historical detail |
| Unstable POST network | Idempotency-Key + unique code | Retention and operation lookup |
| Concurrent editors | If-Match, 412, manual merge | Conflict resolution UX |
| Large item counts | Cursor + page cap | SLOs and indexes on real data |
| Exact nightly full sync | **Requirement NOT met by cursor alone** | Needs dedicated snapshot/change-feed/retention design |
| Authorization | Scoped by actor + tenant + resource + action | Role matrix / partner agreements |
| External change notifications | Outbox/events if implemented | Webhook contracts and consumer readiness |

**A good review can conclude "we cannot yet promise zero-omission sync"**, instead of writing an unimplemented guarantee into docs.

### Step 3 — Write acceptance tests for the highest-risk flows

```text
Given:
  Tenant A owns catalog cat_A.
  Partner P has catalog:read on cat_A only.
  Editor E has catalog:write on cat_A.
  Publisher U has catalog:publish on cat_A.
  Item itm_1 is DRAFT and belongs to cat_A.

When:
  Partner P GET /v1/catalogs/cat_A/items?status=ACTIVE

Then:
  itm_1 is absent and no draft metadata is leaked.

When:
  Editor E POST /v1/catalogs/cat_A/items
  with unique code and Idempotency-Key K

Then:
  one DRAFT item is committed and Location is returned.

When:
  The same request is retried with the same K after response loss

Then:
  no second item is created; result follows replay contract.

When:
  Publisher U publishes valid item using current If-Match

Then:
  item becomes ACTIVE, revision changes, one logical publish
  event exists; partner reads the published representation.

When:
  Partner P tries item ID belonging to tenant B

Then:
  no resource data/count/ownership information is disclosed.
```

Using **Given–When–Then** ties business requirements directly to provider contract tests and consumer integration tests.

## 50. Self-Assessment Exercises

These questions refer to the Resource Catalog v1 contract in this lesson. Consider **actor, resource, state, data, and integration consequences** before checking answers.

**Q1.** Does a "resource catalog" necessarily contain individual physical forklifts and stock quantities?

**Q2.** Why is saying "build CRUD" insufficient to define publish and archive?

**Q3.** A partner with `catalog:read` tries to read a DRAFT item using a guessed ID. Should it receive 200?

**Q4.** A caller sends `tenantId=tenant_B` in the body while their token belongs to tenant A. How should the API behave?

**Q5.** Two items carry code `FORKLIFT_3T` in two different catalogs. Does this violate uniqueness in this case?

**Q6.** An ARCHIVED item has code `FORKLIFT_3T`. An editor tries to create a new item with the same code in that catalog. Is it allowed?

**Q7.** An admin changes `name.vi` on an ACTIVE item. ERP links via `code`. What design prevents references from breaking?

**Q8.** An editor authorized to edit DRAFTs lacks publish permission. They send PATCH `{"status":"ACTIVE"}`. Should it succeed?

**Q9.** Why must `categoryId` in a create request belong to the same catalog?

**Q10.** A client POSTs to create an item, the server commits, and the response is lost. Should the client retry with a new key or the old key?

**Q11.** Two concurrent POSTs try to create the same `code` with different keys. Is checking `SELECT no row` before insert enough?

**Q12.** Two editors read ETag r3 and both send PATCH. What should happen?

**Q13.** A client sends PATCH without If-Match when preconditions are required. Which HTTP status fits this example?

**Q14.** Does JSON Merge Patch `{"description":null}` set description to an empty string?

**Q15.** Why does the API forbid updating `status` through a generic PATCH?

**Q16.** A partner takes a cursor from tenant A and uses it with tenant B. Is verifying the cursor's signature alone sufficient?

**Q17.** `GET /items` sorts by `updatedAt DESC` without a tie-breaker. What is the risk?

**Q18.** Does a keyset cursor guarantee zero missing or duplicate items if some items update `updatedAt` between pages?

**Q19.** An ERP needs an exact snapshot of 100,000 items. Can a standard list API honestly promise to fulfill that?

**Q20.** A partner creates a new order using a cached ACTIVE item that is now ARCHIVED. Which layer must check the final state?

**Q21.** Is it valid to emit the same strong ETag for an editor JSON view and a partner JSON view with different fields?

**Q22.** `POST /publish` returns `200`, yet the outbox event has not reached partners yet. Is this contradictory?

**Q23.** A webhook event is delivered three times. Should three logical `CatalogItemPublished` events be created?

**Q24.** A create request collides on code with a DRAFT item the caller lacks permission to read. Should the error body expose that DRAFT item's ID or name?

**Q25.** Is adding `status=SUSPENDED` to v1 responses guaranteed compatible simply because status stays a string?

**Q26.** A publisher receives 412 when publishing. Should they strip If-Match and resend?

**Q27.** A `POST /items` request contains `createdAt` and `createdBy`. How should it be handled?

**Q28.** Why might the count of HTTP 201 responses differ from the count of newly created business items?

**Q29.** When archiving an item, should historical order records referencing it be deleted to keep the database clean?

**Q30.** A review finds gateway max body is 64 KiB while OpenAPI/docs state 128 KiB. What defect is this?

### Answers and Explanations

1. **No.** This case manages **resource type definitions**; inventory/asset instances belong to a separate domain.
2. CRUD fails to specify **who can publish, transition guards, history preservation, and partner visibility**; a state machine is required.
3. **No.** Enforce action/resource/state permissions and conceal existence per policy.
4. **Never trust body tenant inputs**; derive tenant from authenticated identity/catalog and reject disallowed fields.
5. **No**, if uniqueness is scoped per catalog. Normalization rules must still be explicit.
6. **No in this case.** Codes are reserved to preserve historical references.
7. Keep `id`/`code` immutable; treat `name` as mutable display text.
8. **No.** Status transitions require the publish action and separate `catalog:publish` permission.
9. Prevents cross-catalog/cross-tenant foreign keys, data leakage, and invalid states.
10. **The old key** for the same logical intent and payload; never generate a new operation just because the response dropped.
11. **No.** There is a race condition; enforce a DB unique constraint/transaction.
12. One edit commits; the other receives **412** per optimistic concurrency policy.
13. **428 Precondition Required** fits when the server mandates If-Match.
14. **No.** In JSON Merge Patch, `null` deletes the member; an empty string is a distinct value.
15. Publish guards on permissions, required fields, category validity, and audit must not be bypassed.
16. **No.** Bind tenant/catalog/filters/authorization/expiry into the cursor context and reauthorize.
17. Records sharing a timestamp have nondeterministic ordering; cursors can miss or duplicate items.
18. **No.** Keyset paging does not provide snapshot isolation over mutating data.
19. **No.** A snapshot or change feed with explicit retention/consistency/sequence contracts is needed.
20. **The ordering/transaction domain** must verify canonical ACTIVE status at commit time; caches are UI hints only.
21. **No.** Strong ETags must match exact representation bytes; distinct views require separate validators.
22. **Not necessarily.** The publish commit finished while event delivery happens asynchronously; document this clearly.
23. **No.** One logical event, multiple delivery attempts; consumers deduplicate by event ID.
24. **No**, if the caller lacks permission; avoid leaking DRAFT resources via conflict errors.
25. **Not guaranteed.** Strict enum decoders may fail; run compatibility reviews and follow migration policies.
26. **No.** Re-GET the item, inspect changes, and retry with the new precondition.
27. Reject unknown/read-only fields per strict input contract; never mass-assign into ORM models.
28. Idempotent replays may return 201 multiple times for **one item**; count business creations at commit.
29. **No.** Archiving preserves history; transactional records follow their own retention/domain rules.
30. **Documentation/contract drift**; align gateway policies and specs and test end-to-end.

## 51. Pre-Approval Design Review Checklist

### A. Requirements and scope

- [ ] Actors, workflows, and use cases confirmed with business and consumers.
- [ ] Catalog item types clearly separated from physical assets, stock, pricing, and bookings.
- [ ] v1 in-scope and out-of-scope documented explicitly.
- [ ] Acceptance criteria are measurable, not vague "CRUD works."
- [ ] Scale, SLO, and freshness targets evaluated against real data without unverified promises.

### B. Domain and data

- [ ] Catalog/Category/Item identifiers and relationships defined clearly.
- [ ] `code` normalization, uniqueness, and immutability published.
- [ ] Category tree prevents cycles; FKs stay within the same catalog.
- [ ] DRAFT/ACTIVE/ARCHIVED states and guarded transitions defined.
- [ ] No hard deletion of items referenced by other systems.
- [ ] Server owns ID, tenant, revision, timestamps, and audit.
- [ ] Create/PATCH/detail/list schemas are separate contracts.

### C. HTTP and client experience

- [ ] URIs, methods, `201/200/304`, Location, ETag, and content types defined.
- [ ] PATCH enforces If-Match, 412/428 conflicts, and client recovery.
- [ ] POST idempotency scope, fingerprint, replay, in-progress, and TTL published.
- [ ] Error contract provides HTTP status + stable machine code + field errors.
- [ ] Pagination specifies max/default limits, sort tie-breaker, cursor scope, and expiry.
- [ ] Cursors are not falsely advertised as durable checkpoints or snapshots.
- [ ] Caching and conditional GETs never leak role/tenant-specific representations.
- [ ] Hard size/rate/query caps match across gateway and docs.

### D. Security, reliability, and operations

- [ ] Authn and authz enforced by **actor + action + resource + tenant + state**.
- [ ] Partners cannot read DRAFTs via list, detail, search, count, or cursor.
- [ ] No mass assignment, cross-catalog FKs, or IDORs.
- [ ] Domain uniqueness and revisions protected by DB transactions.
- [ ] Outbox/audit reflect committed transitions without duplicate logical publish events.
- [ ] Webhook/queue retries and consumer deduplication policies documented if supported.
- [ ] Logs/metrics/traces/audit support troubleshooting without exposing secrets/PII.
- [ ] Runbooks exist for 409, 412, 429, 503, timeouts, and UNKNOWN outcomes.
- [ ] Contract, fault, and security tests cover races, retries, caching, and cross-tenant probes.

### E. Evolution and handoff

- [ ] OpenAPI and developer guides describe the exact same contract.
- [ ] SDKs/clients tested against enum, field, and version changes.
- [ ] Changelog and deprecation/migration plan exist for breaking changes.
- [ ] Sandbox fixtures cover states, errors, and permissions.
- [ ] Open assumptions list owners and decision deadlines.
- [ ] Review records decision rationale and evidence, not just "approved."

## 52. Decisions to Record in Review Minutes

Before considering the design finished, confirm these points with business owners and integrators:

| Unconfirmed item | Why not guess | Proposed decision |
| --- | --- | --- |
| Should partners read ARCHIVED items by ID? | Impacts history and authorization | Lock historical access policy before build |
| Does ERP need an exact nightly snapshot? | Cursor lists cannot guarantee it | Design dedicated snapshot/change feed if mandatory |
| Can an ACTIVE item change categories? | Impacts consumer caches and classification | Allow with guards or add an approval workflow |
| Are catalogs ever shared across tenants? | Breaks tenant-local assumption | Keep out of v1; study ownership model separately |
| Is two-step approval needed for publish? | Changes auth and lifecycle | Confirm with compliance/domain owner |
| Audit retention and stored fields? | Driven by policy and regulations | Specify separately; never treat debug logs as audit |
| Target real data volume and throughput? | Drives indexes, max page size, cost | Load test and set evidence-based SLOs |
| Is bulk import from ERP needed? | Synchronous POST will overload | If needed, design async job + status |
| How much deprecation notice do partners need? | Upgrade contracts vary | Publish a formal version support policy |

**Conclusion:** Designing a resource catalog API contract begins with **business behavior and integration obligations**, not listing CRUD endpoints. A sound contract defines **resources, stable IDs/codes, states, permissions, validation, HTTP semantics, errors, concurrency, idempotency, pagination, caching, consistency, and version lifecycles** — while stating honestly what is **not guaranteed**. Walking through a realistic case with user stories, state machines, request/response examples, test matrices, threat models, and review decisions lets the design team catch defects early — such as **leaked drafts, reused codes, lost updates, duplicate creations after timeout, or incomplete syncs** — before production consumers depend on them.
