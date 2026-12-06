# Tenant Separation and Data Boundaries Between Organizations

In an API platform serving multiple businesses, **a single service** may store orders, invoices, and customers for hundreds of organizations. A user from Organization A logs in validly and holds permission to read orders, yet that **does not mean** they may read Organization B's orders. If an API checks only “valid token” or “caller has `orders:read`” while ignoring **which organization owns the order**, a request with a swapped ID can expose another organization's data.

This lesson belongs to the **Authorization, Data Isolation, and Privacy** chapter of the **INTEGRATION_API_FUNDAMENTALS** module. When designing an API as a communication contract between systems, you must clearly define *tenants* and data boundaries, enforce per-resource permissions, protect lists and counts, avoid mixing data in caches or background jobs, and publish cross-organization sharing exceptions under strict controls.

## 1. What Is a Tenant and Where Does the Tenant Boundary Sit?

A **tenant** is a product-defined boundary of ownership, administration, or data isolation. In B2B SaaS applications, one tenant often corresponds to one customer organization. However, **a tenant does not always map one-to-one to a legal company**: a single enterprise may have multiple tenants for independent divisions, or a single tenant may contain multiple workspaces, projects, and departments.

For example, an order management platform has:

| Concept | Example | Role |
| --- | --- | --- |
| **Tenant / organization** | org_sun, org_moon | Organization-level data isolation boundary |
| **User** | user_17 | Human identity signing in |
| **Service account** | svc_accounting | Integrated application identity |
| **Membership** | user_17 belongs to org_sun with role viewer | Relationship allowing a subject to act within an organization |
| **Resource** | ord_901 belongs to org_sun | Data with an owning entity or access boundary |
| **Permission** | orders:read, orders:write | Actions permitted within a given scope |

A user may be a member of multiple organizations. That **does not merge those organizations' data into a shared pool**; each request must resolve the organizational context and verify permissions accordingly. Likewise, a service account may act for multiple customers, but requires explicit per-tenant authorization or mapping.

### 1.1. Distinguishing Three Security Questions

1. **Authentication:** Who is calling the API? Is the token, session, or credential valid?
2. **Authorization:** May that subject perform this action on that specific resource?
3. **Tenant isolation:** Does the action cross an organizational boundary the subject is not permitted to cross?

A valid bearer token only supports authentication and carries contracted permission claims. **A valid token does not automatically grant access across all tenants.** A scope like **orders:read** permits the *read orders* operation, yet must be paired with membership, authorized tenant, and per-resource permissions.

### 1.2. Invariant Rule

> Every read, create, update, delete, search, count, export, or event emission may affect only resources belonging to a tenant the caller is authorized to access, unless an explicit cross-tenant sharing mechanism is defined.

This rule applies even when resources are reached indirectly via relationships, attachments, caches, background jobs, or webhooks—not only on single-ID GET endpoints.

## 2. Checking Tenant Boundaries on Every Request

Suppose an API exposes the URI:

~~~http
GET /v1/organizations/org_sun/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

In this URI, **org_sun is the requested tenant**, not proof that the caller is authorized in org_sun. The server must extract a trusted identity from authentication, verify the caller is permitted to operate in that tenant, and only then decide whether reading ord_901 is allowed.

~~~mermaid
flowchart TD
    A[Request reaches API with token and selected tenant] --> B{Token valid?}
    B -->|No| X[401 per auth contract]
    B -->|Yes| C[Identify subject and organization context]
    C --> D{Permitted to operate in tenant?}
    D -->|No| Y[Deny per published policy]
    D -->|Yes| E{Authorized for action and resource?}
    E -->|No| Y
    E -->|Yes| F[Query data within tenant boundary]
    F --> G[Verify field scope and related links]
    G --> H[Return only permitted data]
~~~

**Checks must run server-side on every request**, even when the UI hides menus for unauthorized organizations. Callers can change paths, headers, bodies, or IDs via scripts without touching the UI.

### 2.1. Tenant ID in Path, Header, or Token?

There are several ways to represent the selected tenant:

| Location | Example | Meaning |
| --- | --- | --- |
| **Path** | /organizations/org_sun/orders | Selects resources within an organization scope |
| **Custom header** | X-Organization-Id: org_sun | Supplies request context per application contract |
| **Token claim** | tenant_id = org_sun | Assertion from token issuer, valid after verifying token |
| **Session/server-side context** | Active organization stored in session | Server-managed context; still requires permission check on use |

Each approach fits different architectures. However:

- **Path, header, and body are client-controlled inputs** that must be validated and authorized; never trust them merely because the caller sent the right header name.
- **Token claims are trustworthy only after verifying the token** for issuer, audience, expiry, and relevant constraints. Claims can grow stale if memberships or permissions change; policy must define revocation latency.
- If a token allows only one tenant and the request picks another, the server must deny per contract. Never silently accept the request's tenant to broaden access.
- If a user belongs to multiple tenants, “switching organizations” is **selecting a working context**, not granting new permissions.

Internal services receiving a tenant header from a gateway should trust that header only when **the sender is authenticated, external client headers have been stripped, and a trust boundary is established**. A nice-sounding header name does not create security.

### 2.2. Illustrative Permission Table

| Subject | Tenant | Role | Example Permission |
| --- | --- | --- | --- |
| user_17 | org_sun | viewer | Read orders allowed by the role |
| user_17 | org_moon | No membership | Cannot read tenant data |
| svc_accounting | org_sun | integration_reader | Read delegated set of orders |
| user_23 | org_moon | admin | Manage resources within org_moon |

An administrator of org_moon is **not automatically** an administrator of org_sun. If the product supports platform-wide administration, that privilege requires a separate policy and identity with clear scope and auditing.

## 3. Lookup by ID: Preventing Cross-Resource Authorization Flaws

A classic vulnerability is **Broken Object Level Authorization (BOLA)**, sometimes called **IDOR** in direct-object-reference contexts. Suppose the server handles:

~~~http
GET /v1/organizations/org_sun/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
~~~

yet queries data solely by ID:

~~~sql
-- Wrong: lacks tenant and permitted-scope constraints.
SELECT id, tenant_id, total_amount
FROM orders
WHERE id = :order_id;
~~~

If a record with the same ID or a guessed ID belongs to org_moon, the server could return data from the wrong tenant.

A safer model resolves the **authorized** tenant and puts that constraint directly into the query:

~~~sql
SELECT id, tenant_id, total_amount
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id;
~~~

Parameters must be bound via SQL parameterization; **authorized_tenant_id must come from permission-checked context**, never blindly copied from user input. Even then, the server must still check operation-level permissions on the resource if roles, projects, or order state impose further restrictions.

**Random UUIDs do not replace permission checks.** Hard-to-guess IDs make enumeration harder, yet an ID can still leak via logs, emails, links, or shared data. The server must deny unauthorized access even when the caller knows the exact ID.

### 3.1. Avoid Leaking Existence Through Error Codes

An API may return **403 Forbidden** when an authenticated subject lacks permission, or **404 Not Found** when policy dictates concealing whether the resource exists. This design choice must stay consistent.

Example policy **not disclosing out-of-scope resources**:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404
}
~~~

The server must not return details such as the owning organization's name, creator email, or “this order belongs to org_moon” in the error body. **401 Unauthorized** keeps its distinct role when a request lacks valid authentication; never substitute HTTP status codes arbitrarily without a policy.

## 4. Protecting Lists, Search, and Metadata

To isolate data properly, tenant filtering must run **before** pagination and result aggregations. A safe single-order lookup does not save a list endpoint missing a tenant filter from leaking thousands of records.

Example:

~~~http
GET /v1/organizations/org_sun/orders?status=paid&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Illustrative response:

~~~json
{
  "data": [
    {"id": "ord_901", "tenant_id": "org_sun", "status": "paid"},
    {"id": "ord_902", "tenant_id": "org_sun", "status": "paid"}
  ],
  "meta": {
    "returned_count": 2,
    "pagination": {
      "has_more": true,
      "next_cursor": "cursor_sun_02"
    },
    "count": {
      "value": 142,
      "kind": "exact"
    }
  }
}
~~~

Here **142** is the total orders matching the caller's filters and permissions inside org_sun under the contract—not the total orders across the whole system. Whether to disclose an exact total is a performance and privacy choice; **counted objects must match the permitted scope**.

Areas to check for collections:

- **Lists:** return only resources belonging to the tenant and within the caller's permissions.
- **Filter/search:** user-supplied filters must never drop the tenant condition, even with complex OR expressions.
- **Sort and pagination:** sorting, cursors, and offsets must operate over the tenant/permission-restricted set.
- **Counts, facets, aggregations:** totals, status buckets, and small statistics can also disclose other organizations' data.
- **Autocomplete and lookup:** customer/product name suggestions must enforce the same boundaries as detail endpoints.
- **Batch APIs:** every ID in a multi-ID request must be verified; out-of-tenant items must never slip into the result set.

### 4.1. Notes on Cursors and Pagination

A cursor is a navigation token, **not an access grant**. The server must still authenticate and check permissions and tenant when the client uses a cursor on subsequent pages. If a cursor encodes state such as filters, sort order, or tenant, protect its integrity or store state server-side per policy; never let clients alter tokens to read another tenant.

If the caller switches from org_sun to org_moon, an old cursor from org_sun **must not continue reading org_moon's data**. A safe mechanism binds cursors to tenant, filters, sort order, and permission context; changing any of those invalidates the cursor.

### 4.2. JOIN Queries Can Leak Across Relationships

Suppose an order has a `customer_id`. Checking `orders.tenant_id = :tenant_id` is still insufficient if a JOIN fetches customers solely by `customer_id` and IDs are not globally unique:

~~~sql
-- Dangerous when customer_id is not globally unique.
SELECT o.id, c.email
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
WHERE o.tenant_id = :authorized_tenant_id;
~~~

Replace with a tenant-bounded JOIN:

~~~sql
SELECT o.id, c.email
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE o.tenant_id = :authorized_tenant_id;
~~~

Even when IDs are globally unique, **JOINing on tenant** expresses data semantics clearly and preserves invariants as the system evolves. If platform-wide shared data exists, explicitly model which tables are shared and which relationships may join to them.

## 5. Tenant Separation in the Data Model and Database

Tenant isolation is more than “adding a `tenant_id` column.” Keys, relationships, queries, and application access privileges must be structured so a mistake in one layer does not easily cause cross-organization reads or writes.

### 5.1. Common Storage Models

| Model | Benefits | Responsibilities to Watch |
| --- | --- | --- |
| **Shared database, shared schema** with `tenant_id` | Easy to operate and share infrastructure | Every query, relation, index, policy, and cache must isolate tenants properly |
| **Shared database, separate schema per tenant** | Provides structural data separation | Control search path, schema permissions, migrations, and cross-access paths |
| **Separate database per tenant** | Clearer operational and database permission boundaries | Connection routing, configuration, backups, migrations, ops permissions, and cost |
| **Dedicated infrastructure per tenant** | High multi-layer isolation when required | Higher deployment, monitoring, upgrade, and management complexity |

No storage model automatically guarantees resource-level permissions. An API routing a connection to the wrong tenant database can still leak data even with separate databases. When choosing a model, weigh privacy needs, tenant count, operational capacity, budget, and required isolation level.

### 5.2. Keys and Relational Constraints Should Carry Tenant Context

Relational design example (PostgreSQL-style syntax):

~~~sql
CREATE TABLE customers (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  display_name TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE orders (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  customer_id TEXT NOT NULL,
  total_amount BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, customer_id)
    REFERENCES customers (tenant_id, id)
);
~~~

Composite primary key **(tenant_id, id)** lets two tenants share the same local ID without collision. Composite foreign key **(tenant_id, customer_id)** prevents an order in org_sun from referencing a customer in org_moon in this model. Even with globally unique IDs, proper relational constraints and authorization remain required; uniqueness does not replace ownership.

These constraints do not solve all business requirements: an organization may still have workspaces, branches, or projects narrower than a tenant. Enforce those scopes too when required by the contract.

### 5.3. Row-Level Security as an Additional Defense Layer

Some databases support **Row-Level Security (RLS)** to constrain row operations. PostgreSQL example:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_by_tenant
ON orders
FOR ALL
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Here, the application must set **app.tenant_id from an authenticated, permission-checked context** before querying, with properly managed connection/transaction lifecycles. If unset, comparing against NULL matches no rows; failures to set context must be handled explicitly.

**RLS is an extra defense line, not the entire authorization system.** Keep in mind:

- The database role used by the application must not hold **BYPASSRLS**; superusers and special roles can bypass RLS in PostgreSQL.
- Table-owner privileges and **FORCE ROW LEVEL SECURITY** must be understood and configured properly; migrations, background jobs, and admin accounts need separate policies.
- Never let clients set `app.tenant_id` arbitrarily and treat it as trusted. Context authentication and authorization happen before RLS.
- With connection pools, reset context accurately **on every transaction/request** so reused connections do not leak the prior tenant.
- Related tables and non-DB paths (cache, search, object storage, exports) still require their own controls.

For writes, **USING** limits which existing rows can be seen, updated, or deleted under policy, while **WITH CHECK** limits which new rows or post-update states may be written. Do not check `tenant_id` at the API and then allow payloads to overwrite a record's `tenant_id`.

## 6. Indirect Paths That Easily Break Tenant Boundaries

An API may guard detail endpoints while leaking data through other layers. Trace **the entire data lifecycle** from read to delivery.

| Component | Typical Risk | Control to Publish / Verify |
| --- | --- | --- |
| **Application cache** | Key is only `order:ord_901`; another tenant gets cached data | Cache keys and scopes include tenant, permission, or relevant context |
| **CDN / HTTP cache** | Private responses shared improperly | Verified `Cache-Control`/`Vary` config and auth partitioning |
| **Search index** | Shared index fails to filter tenant before returning results/facets | Tenant constraints in search queries and index governance |
| **Object storage** | Guessable file paths or mis-issued signed URLs | Check permissions before signing; scoped policy, TTL, download bounds |
| **Exports/reports** | Worker exports company-wide data or mixes tenant files | Bind tenant/identity context to jobs; verify at creation and download |
| **Background jobs** | Job inherits connection/context from prior request | Each job uses verified tenant context and isolated execution |
| **Message queues/events** | Consumer skips tenant check and routes to wrong target | Trusted tenant metadata, subscriber control, consumer permissions |
| **Webhooks** | Sends Organization A's event to B's configured URL | Per-tenant subscriptions, target verification, payload signing, audit |
| **Logs/traces/metrics** | Logs contain cross-tenant info with overly broad access | Minimize sensitive data, restrict observability access and retention |
| **Backup/restore** | Restoring or copying data into the wrong tenant | Export/import procedures, tenant verification, ops access controls |

### 6.1. Cache Keys Must Reflect Data Scope

Bad cache example:

~~~text
order:ord_901 -> order data for org_sun
~~~

If tenant org_moon also has local ID `ord_901`, an ID-only cache returns the wrong data even though DB queries filter by tenant. A safer key for basic isolation:

~~~text
order:org_sun:ord_901
order:org_moon:ord_901
~~~

However, **`tenant_id` may still not be enough** if different callers within the same tenant see different fields. Consider keying by permission level, caching a **neutral internal representation** and applying permission/field filtering before returning, or partitioning caches by access tier. Cache invalidation must respect those same boundaries.

### 6.2. Files, Exports, and Signed URLs

A PDF invoice belonging to org_sun may reside in object storage. The download-link endpoint must verify **whether the caller is allowed to view that invoice** before generating a signed URL. Signed URLs usually act as temporary capabilities: **anyone holding a valid URL can exercise the authority it grants**, depending on the storage mechanism.

Therefore, constrain lifetime, resource, operations, and distribution of the URL. Never log long-lived signed URLs or send them to the wrong tenant. If permissions are revoked after a URL is issued, understand the storage mechanism's immediate-invalidation capabilities; URL lifetimes and access policies must match requirements.

### 6.3. Background Jobs Have No Interactive Logged-In User by Default

A report-export job may run after the HTTP request ends. It must carry tenant information, job scope, and the initiating subject or delegation. Example job metadata:

~~~json
{
  "job_id": "job_771",
  "tenant_id": "org_sun",
  "requested_by": "user_17",
  "operation": "export_orders",
  "filter": {
    "status": "paid"
  }
}
~~~

This is **internal orchestration context**, not client-granted authority. Workers must verify the job originated from a trusted component, enforce appropriate permission policies at execution time, and define behavior if the requester's permissions are revoked before completion.

In particular, **`Idempotency-Key`** and job deduplication keys must be scoped by **tenant and operation**; never let one tenant's request block or receive another tenant's result due to colliding client-chosen keys.

## 7. Cross-Organization Data Sharing Is a Contracted Exception

In practice, **tenant isolation does not mean an absolute ban on all cross-organization exchange**. A logistics platform may let a merchant share a shipment with a delivery partner; an accounting system may be authorized to read certain customer invoices.

Yet sharing must be an **explicitly published rule**, with clear targets, scope, and permissions:

| Sharing Element | Question to Answer |
| --- | --- |
| **Data owner** | Which tenant owns the resource? |
| **Shared recipient** | Which tenant, service account, or user receives access? |
| **Shared data** | Full resource or only a subset of fields (projection)? |
| **Permitted actions** | Read-only, add notes, update status, or download files? |
| **Expiration and revocation** | When does it expire; how can it be revoked? |
| **Evidence/audit** | Who granted access, who used it, when, and for what purpose? |

Example rule: org_sun allows partner org_carrier to **read partial delivery information for order ord_901**, without viewing sale price, payment details, or any other orders.

A partner-restricted response might be:

~~~json
{
  "shipment_id": "shp_51",
  "reference": "ord_901",
  "recipient_name": "Recipient A",
  "delivery_area": "District 1",
  "status": "ready_for_pickup"
}
~~~

This is a **delivery-purpose projection**, controlled and governed by recipient data protection policies. Never simply drop the tenant filter from the entire Orders API “to allow sharing,” as that opens unauthorized fields and resources.

### 7.1. Distinguish Ownership from Delegated Access

A resource still **belongs to org_sun** when org_carrier is allowed a partial read under an agreement. **`tenant_id`** describes **the owner or home data domain**, while the sharing link describes an applied **grant**. Do not overwrite a resource's `tenant_id` to simulate sharing, as that corrupts history, breaks accounting rules, or transfers unintended permissions.

When revoking a sharing grant, block new access and handle caches, signed URLs, and already-delivered partner data per policy. Revoking API access **cannot automatically delete copies a partner already downloaded**; integration contracts and retention policies must account for this risk.

### 7.2. Technical Support or Platform-Wide Admin Access

Support teams may need access to tenant data to resolve incidents. Grant this through a dedicated mechanism: accountable identities, minimal scope and duration, stated access reasons, approval where required, and clear audit trails. Avoid shared admin accounts that mask who actually performed the action.

If support uses “impersonate user” or “switch tenant,” distinguish the **actual acting principal** from the **represented subject**, avoiding misleading logs about who read or modified data.

## 8. Privacy and Tenant Data Lifecycle

Tenant isolation also ties to **collecting and returning only necessary data**. A user in org_sun permitted to read orders does not automatically gain access to every personal customer field; email, phone, address, or payment details may carry separate rules.

An API contract must consider:

- **Field-level authorization:** which fields must be masked or omitted per role?
- **Data minimization:** does the endpoint need every field, or does a projection serve the purpose?
- **Retention and deletion:** when a tenant offboards, what policy governs records, files, caches, replicas, and backups?
- **Sharing boundaries:** when pushing data to webhooks or partners, for what purposes may recipients use it?
- **Auditing:** capture unusual access trails without logging sensitive payloads everywhere.
- **Replication or data transfer:** if storage region or processing scope constraints apply, architecture and contracts must reflect them.

In particular, **counts are also data**. An API that hides employee lists yet lets Tenant A ask “how many employees in Tenant B are on leave?” still leaks sensitive information through totals.

## 9. Edge Cases Requiring Explicit Design

| Scenario | Required Behavior |
| --- | --- |
| User belongs to two tenants and switches in UI | Every tenant-selecting request checks permissions; old cursors/caches never cross boundaries |
| Duplicate order IDs across two tenants | Queries and cache keys include tenant; never rely on ID alone |
| User sends a different `tenant_id` in JSON body on create | Server derives authorized tenant, rejects or ignores field per contract; never allows unauthorized tenant assignment |
| PATCH API allows editing `tenant_id` | Block ownership transfer via arbitrary update; use a dedicated workflow if business supports transfer |
| User has `orders:read` scope but lacks target tenant membership | Deny; scope does not replace membership |
| List filters tenant properly, `total_count` counts whole system | Wrong scope and metadata leak; apply identical filters and permissions |
| Search or JOIN across related tables | Both primary resource and relations obey boundaries |
| Multi-ID query mixes in-tenant and out-of-tenant IDs | Verify every ID; define whole/per-item error rules; never return unauthorized data |
| Cache serves object expanded with another user's field permissions | Key cache by permission tier or filter fields before returning |
| Background job runs after user permissions are revoked | Policy must define cancelling or rechecking permissions before execution and delivery |
| Signed download URL remains valid after permission change | Constrain TTL, revocation capabilities, and URL issuance |
| Tenant is deleted, closed, or suspended | Block access per tenant state and enforce retention/deletion/recovery policies |

### 9.1. Do Not Check Only at Resource Creation Time

An order validly created in org_sun may later be requested from a session switched to org_moon. APIs must evaluate the **current active tenant** on every read and update. User and resource permissions can change after creation, making long-cached authorization decisions stale.

### 9.2. Concurrency and Permission Changes

If tenant access is revoked while a long task runs, choose sensible check boundaries for the domain: at request intake, immediately before reading data, before delivering files, or at multiple checkpoints. There is no single rule for all tasks; policy must establish validity windows, cancellation behavior, and responsibility when permissions shift mid-task.

Likewise, an ongoing update must ensure tenant and permission checks execute atomically with the update condition at a consistent boundary. Never **check in one transaction, then update an arbitrary row by ID in another transaction** without carrying the tenant condition into the write.

## 10. Testing Tenant Isolation Across Access Paths

Testing only one `403` or `404` request is not enough. Prepare **at least two tenants** with potentially overlapping IDs and data, multiple roles, and indirect access paths.

| Test Case | Expected Outcome |
| --- | --- |
| `org_sun` user reads permitted `org_sun` order | Succeeds with accurate data and permitted fields |
| `org_sun` user accesses `org_moon` order ID | Denied per policy; owner data undisclosed |
| `org_sun` user tries changing path/header/body to `org_moon` | Does not expand permissions |
| Valid token without tenant membership | Access denied despite operation scope |
| List/search with complex filters | Zero records from other tenants |
| Counts/facets/aggregations | Exclude data outside permitted tenant |
| Identical local ID in two tenants | Returns each tenant's own resource; caches do not mix |
| JOIN orders/customers | Never pulls customer fields from another tenant |
| Create/update/delete via API | Cannot assign or move `tenant_id` improperly |
| Batch request with IDs from two tenants | Zero unauthorized data in any item |
| Old cursor used after switching tenants | Denied or invalidated per contract |
| Export/report/download | Files and links issued only to valid tenant/role |
| Events/webhooks | Tenant A data never delivered to Tenant B subscriptions |
| Job running via pooled connection | Never inherits previous job's tenant context |
| User membership revoked | New requests and queued jobs follow updated permission policy |
| Different field permissions within same tenant | Response omits fields disallowed for role |

### 10.1. Testing Looks Beyond HTTP Status Codes

A solid test suite also verifies:

1. **Response data** contains no IDs, fields, totals, or names from other tenants.
2. **Database state** has no accidental creates/edits/deletes in another tenant.
3. **Caches and exports** contain no data from other permission scopes.
4. **Audits, events, and webhooks** reflect the accurate tenant and subject without leaking unauthorized content.
5. **Revoked permissions** take effect within the system's committed window.

In multi-layered systems, test direct API paths, workers, queues, search queries, admin functions, and dedicated integration endpoints. One layer may enforce isolation properly in the main app while missing in background jobs.

## 11. Designing Tenant Isolation for a New Endpoint

When proposing **GET /v1/organizations/{organizationId}/invoices**, the design team can review:

1. **Identify tenant owner:** which organization owns the invoice? Which tenant owns linked orders/customers?
2. **Identify caller:** user, service account, or delegated partner; corresponding scopes and memberships?
3. **Select trusted tenant context:** derive from verified claim/session/flow and cross-check against client-selected tenant.
4. **Define resource- and field-level policies:** who may view lists, details, totals, personal data, or files?
5. **Protect queries:** accurate tenant filters, JOINs, and relational keys; add database policies where fitting.
6. **Protect all copies:** caches, search, counts, exports, files, events, and background jobs bind to the right context.
7. **Define legitimate sharing:** if partners exist, grant transparently via dedicated projections/grants.
8. **Publish errors and security behavior:** `401`/`403`/`404`, tenant-switching behavior, cursor semantics, data caps, and revocation rules.
9. **Test cross-tenant and indirect paths** using negative test cases alongside happy paths.

### Applied Scenario

A SaaS platform manages **orders, customers, and invoices** for `org_sun` and `org_moon`. Both organizations can create orders with local ID `ord_100`. A reporting app uses the list endpoint and a background worker to export CSV files. The engineering team discovers three symptoms:

- When switching organizations in the UI, records sharing the same ID sometimes display the previous organization's customer name.
- The list API returns only the right tenant's orders, yet **`total_count`** exceeds the records the tenant is allowed to see.
- The export worker queries by **status** without a tenant condition because it assumed jobs only come from logged-in users.

Identify the **leak path** for each symptom, propose fixes across API/query/cache/job layers, and design at least five regression-prevention test cases. If a shipping partner is permitted to read partial delivery info for `org_sun`, describe how to grant access without exposing full orders or invoices.

**Reference solution guide:** Caches require properly scoped keys and permission tiers; counts must share the exact tenant/filter/authorization predicates as the list; workers must receive authorized tenant context and enforce filtering at the data layer. Tests should cover colliding IDs, tenant switching, counts, exports, revoked permissions, and relational data. Partner sharing should use explicit grants or a dedicated endpoint/projection returning only fields needed for shipping.

**Key takeaway:** Tenant separation is an **invariant across the entire data lifecycle**. Valid tokens and roles are necessary but insufficient; every resource, query, total, cache, file, and asynchronous job must preserve organizational boundaries. Cross-tenant sharing may be opened only with explicit permissions, boundaries, and transparent contracts.
