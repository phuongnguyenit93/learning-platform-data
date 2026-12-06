# Operations on Relationships Such as Memberships, Permissions, or Items

## 1. Problem: relationships between two resources also have business behavior

In a REST API, operations are not limited to creating, reading, updating, or deleting standalone objects. Many business workflows actually operate on **relationships** between objects:

- Adding a user to a team, changing a member's role, suspending them, or leaving the team.
- Assigning a role to a user within a project; revoking access to a document.
- Adding a product to a cart or order, changing quantity, or removing an item.
- Tagging an article or linking a document to a folder.

For example, given team **team-42** and user **user-7**, knowing whether the user exists does not tell you whether they belong to the team. **Membership** carries its own data: join time, role within the team, status, who invited them, and revision version. Similarly, an **order item** holds a quantity and unit price locked at a point in time; it is not identical to the **product** record in the catalog.

This lesson belongs to the **Resource Operations** chapter of the **INTEGRATION_API_REST** module, focusing on designing REST APIs around **resources, URIs, HTTP methods, and status codes** with explicit data contracts. We combine **idempotency, pagination, caching, OpenAPI, authentication, authorization, error handling, and testing** with **Java/Spring** examples while highlighting practical choices and trade-offs.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **core resources**, **relationships**, and **association resources**.
2. Choose sensible URIs for team memberships, role assignments, and order items.
3. Determine when to use GET/POST/PUT/PATCH/DELETE alongside 200/201/204/404/409/412/422.
4. Protect relationship operations with authorization checks across **parent object, tenant, and action**.
5. Preserve data integrity during concurrent edits, retried requests, or failed transactions.
6. Write OpenAPI descriptions and verify behavior with Spring Boot tests.

## 2. Modeling relationships: not every link is alike

Suppose we have these entities:

~~~mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : "joins"
    TEAM ||--o{ MEMBERSHIP : "has"
    USER ||--o{ ROLE_ASSIGNMENT : "receives"
    PROJECT ||--o{ ROLE_ASSIGNMENT : "scopes"
    ROLE ||--o{ ROLE_ASSIGNMENT : "assigned"
    ORDER ||--o{ ORDER_ITEM : "contains"
    PRODUCT ||--o{ ORDER_ITEM : "references"
    MEMBERSHIP {
      uuid teamId
      uuid userId
      string role
      string status
      long version
    }
    ROLE_ASSIGNMENT {
      uuid id
      uuid projectId
      uuid userId
      string roleKey
    }
    ORDER_ITEM {
      uuid id
      uuid orderId
      uuid productId
      int quantity
      decimal unitPriceSnapshot
    }
~~~

In this model:

- **USER** is a person's account; **TEAM** is a group. **MEMBERSHIP** is a relationship with its own attributes and lifecycle.
- **ROLE_ASSIGNMENT** describes a principal receiving a role within a specific **scope**. One person can hold different roles across different projects.
- **PRODUCT** is a catalog item; **ORDER_ITEM** references a product while owning **quantity**, **unit price snapshot**, and order-specific business values.

Each relationship can have distinct uniqueness constraints, states, operations, and histories. Do not design endpoints solely based on two tables joined by a foreign key.

### 2.1. Four common representations

| Approach | Example URI | Best suited for | Limitations |
|---|---|---|---|
| **Subcollection under parent resource** | /v1/teams/{teamId}/members | Listing and managing members inside a team | Must verify permissions on both parent and relation during lookups |
| **Relationship with stable composite key** | /v1/teams/{teamId}/members/{userId} | Each user holds at most one active membership in a team; client knows both IDs | Awkward if needing multiple relations per pair or separated join histories |
| **Association record with its own ID** | /v1/projects/{projectId}/role-assignments/{assignmentId} | Attribute-rich relations, multiple assignments per user, auditing, independent lifecycle | Adds an ID and lookup endpoints; requires business uniqueness constraints |
| **Updating link set inside parent resource** | PATCH /v1/articles/{id} with tags | Small, simple sets updated atomically as an attribute | Prone to overwriting concurrent edits; unsuitable for relations with own permissions/lifecycle |

**No single URI style fits every relationship.** Choose based on business rules, ownership, stable relation identity, standalone query needs, and contention protection.

### 2.2. When should a relationship be a first-class resource?

Prefer creating an **association resource** when the relationship has at least one of these traits:

- Own attributes: role, quantity, status, invitedAt, grantedBy, expiresAt.
- Own lifecycle or actions: invite, accept, suspend, revoke.
- Own access rules, auditing requirements, or collection listings.
- Uniqueness constraints, update versions, or transactions needing protection.
- Clients need direct URI references or ETags for conditional updates.

For simple, rarely changing relationships without metadata (like adding a tag to an article's tag list), modeling it as a resource field or sub-resource can work. Still, if tags are edited concurrently by multiple users, lost-update protection is required.

## 3. Naming URIs for relationship operations

URIs should name **what is being managed**, avoiding turning endpoints into RPC commands without clear resources.

| Need | Proposed URI | Key understanding |
|---|---|---|
| View team members | GET /v1/teams/{teamId}/members | Membership collection scoped to team |
| View one member | GET /v1/teams/{teamId}/members/{userId} | Membership resource, not the USER profile |
| Add a member | POST /v1/teams/{teamId}/members | Server handles creating the relation |
| Set/overwrite naturally keyed membership | PUT /v1/teams/{teamId}/members/{userId} | Requires explicit replace/upsert contract |
| Change a member's role | PATCH /v1/teams/{teamId}/members/{userId} | Partial update of membership |
| Remove a member | DELETE /v1/teams/{teamId}/members/{userId} | Removes relation within team; **does not delete user** |
| List project role assignments | GET /v1/projects/{projectId}/role-assignments | User-role relations within project |
| Create role assignment | POST /v1/projects/{projectId}/role-assignments | Multiple roles per user can use separate IDs |
| Revoke role assignment | DELETE /v1/projects/{projectId}/role-assignments/{assignmentId} | Revokes **that specific assignment** |
| List items in an order | GET /v1/orders/{orderId}/items | Item collection belonging to order |
| Add item to order | POST /v1/orders/{orderId}/items | Server assigns itemId, validates order status |
| Edit quantity | PATCH /v1/orders/{orderId}/items/{itemId} | Updates only permitted fields |
| Remove item from unfinalized order | DELETE /v1/orders/{orderId}/items/{itemId} | Enforces constraints per order status |

**Plural nouns** on collections read naturally: /members, /role-assignments, /items. Nested URIs express relationships **scoped** under a parent resource. For instance, an itemId must never be accessible if it does not belong to the orderId in the path.

### 3.1. Why avoid verb-based endpoints?

Paths like these may work technically yet make the contract ambiguous:

~~~text
POST /v1/teams/42/addUser
POST /v1/users/7/assignRole
POST /v1/orders/99/addProduct
POST /v1/orders/99/removeProduct
~~~

They make it hard for clients to tell **which resource was created**, how to inspect outcome status, whether requests can be safely retried, and how HTTP semantics apply. Prefer resources:

~~~http
POST /v1/teams/42/members HTTP/1.1
Content-Type: application/json

{"userId":"7","role":"VIEWER"}
~~~

If an operation truly is a **long-running workflow or business action** awkward to express as CRUD (such as approving an invitation), model a request/record resource like /invitations or /approvals and let its state progress. Never force a multi-step flow into an arbitrary attribute edit if the domain needs history.

### 3.2. Nested URIs do not force nested storage

The URI /orders/{orderId}/items/{itemId} expresses **access scope and ownership**, not a requirement to store items nested inside an order document. Underneath, it may be an order_items table with order_id, item_id, product_id, quantity, and price_snapshot. The API must still verify lookups by **both orderId and itemId** and check permissions on the order.

Avoid unbounded nesting like /companies/{companyId}/departments/{deptId}/teams/{teamId}/members/{userId}/roles/{roleId}. When paths grow too deep or entities have independent lifecycles, consider resources with standalone IDs filtered by scope, keeping contracts and permissions clear.

## 4. Representation contracts for relationships

### 4.1. Team membership

Example membership representation:

~~~json
{
  "teamId": "team-42",
  "userId": "user-7",
  "role": "EDITOR",
  "status": "ACTIVE",
  "joinedAt": "2026-11-18T09:00:00Z",
  "updatedAt": "2026-11-18T09:35:00Z",
  "links": {
    "self": "/v1/teams/team-42/members/user-7",
    "user": "/v1/users/user-7"
  }
}
~~~

**Membership.role** is the role **inside team-42**; it does not change the USER's global role. **Membership.status** reflects the relationship status, not whether the account is locked system-wide. Attributes like joinedAt, updatedAt, and links may be read-only; a client PATCH must never overwrite server-managed values.

### 4.2. Role assignment within a scope

~~~json
{
  "id": "assignment-815",
  "projectId": "project-61",
  "principalId": "user-7",
  "roleKey": "REPORT_VIEWER",
  "grantedBy": "user-admin",
  "createdAt": "2026-11-18T10:00:00Z"
}
~~~

**Assigning a role** differs from **defining a role**. A role like REPORT_VIEWER may map to multiple system-managed permissions. Contracts must distinguish:

- **Role definition:** /v1/roles/{roleKey} defines the permission set (usually system-administered).
- **Role assignment:** /v1/projects/{projectId}/role-assignments/{assignmentId} grants a role to a principal within a project scope.
- **Effective permissions:** actual permissions computed from assignments, org policies, ownership, and additional conditions; a read-only endpoint can expose these if needed.

**Changing a membership's role** can be modeled as PATCHing role when each member holds only one role in a team; if users hold **multiple roles** in a project, a role-assignment resource is usually clearer.

### 4.3. Order items

~~~json
{
  "id": "item-12",
  "orderId": "order-85",
  "productId": "product-9",
  "sku": "SKU-BLUE-L",
  "quantity": 2,
  "unitPrice": {
    "amount": "149000",
    "currency": "VND"
  },
  "lineTotal": {
    "amount": "298000",
    "currency": "VND"
  }
}
~~~

**PRODUCT** holds current catalog prices and product metadata; **ORDER_ITEM** holds prices/taxes/discounts **calculated or locked under order policies**. Clients typically supply only productId, quantity, and variant choices, **never setting final prices** arbitrarily. The server must validate product sellability, seller, order status, inventory, and pricing rules.

**Money** should use decimal or minor currency units, avoiding binary floating-point rounding drift. Monetary values in the examples use VND unit strings to illustrate the contract; production systems must standardize money format, taxes, rounding, and exchange rates.

## 5. Choosing HTTP methods by identity and intent

| Method | Relationship | Relevant HTTP property | Typical responses |
|---|---|---|---|
| **GET** | Read membership, assignment, or item | Safe, idempotent | 200 with body; 404 if absent/hidden |
| **POST** on collection | Create server-identified/handled membership, assignment, item | Not inherently idempotent | 201 + Location; 202 when async |
| **PUT** on known relation URI | Create or **replace full desired state** per contract | Idempotent in intended effect | 201 when created; 200 or 204 when replaced |
| **PATCH** on relation URI | Partially edit relationship attributes | Not inherently idempotent; depends on patch doc | 200 with representation; 204 if no body |
| **DELETE** on relation URI | Remove relationship | Idempotent in intended effect | 204; 404 per contract when absent |
| **HEAD** | Inspect metadata of visible relation | Safe, idempotent, **no body** | 200/404/403 per GET policy |

**Idempotent does not mean returning the same status every time.** For instance, creating a resource with PUT returns 201 on the first call and 204 when sending the same state again; DELETE returns 204 first and 404 later. The requirement is that **intended server-side effects** remain unchanged when identical requests repeat.

### 5.1. POST when the server decides identity

~~~http
POST /v1/teams/team-42/members HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: join-team42-user7

{
  "userId": "user-7",
  "role": "VIEWER"
}

HTTP/1.1 201 Created
Location: /v1/teams/team-42/members/user-7
Content-Type: application/json
ETag: "membership-v1"

{
  "teamId": "team-42",
  "userId": "user-7",
  "role": "VIEWER",
  "status": "ACTIVE"
}
~~~

The **Idempotency-Key** header here is an **application-chosen contract** (not automatically handled by every REST server). The server must persist results by key, principal/tenant scope, request fingerprint, and TTL if protecting against duplicate creation on client retries.

**Location** points to the new resource. If creating an asynchronous invitation waiting for user acceptance, return the representation/URI of the **invitation** or operation instead of claiming membership is already ACTIVE.

### 5.2. PUT when the client knows the unique relation URI

~~~http
PUT /v1/teams/team-42/members/user-7 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
If-None-Match: *

{
  "role": "VIEWER",
  "status": "ACTIVE"
}

HTTP/1.1 201 Created
Location: /v1/teams/team-42/members/user-7
~~~

This is **a contract allowing relation creation at a stable URI**. **If-None-Match: \*** requires creation only when no current representation exists. If one exists, the server evaluates the precondition and typically returns **412 Precondition Failed** rather than silently treating it as a new create. Enable PUT upsert only when clients are allowed to determine relation state and domain constraints permit it; never use PUT to bypass mandatory invite/accept steps.

When PUT replaces an existing membership, require **If-Match** to prevent overwriting concurrent changes. PUT carries a complete representation of writable relation fields; never treat PUT as an arbitrary PATCH without documenting the contract.

### 5.3. PATCH to change one relationship field

~~~http
PATCH /v1/teams/team-42/members/user-7 HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/merge-patch+json
If-Match: "membership-v4"

{"role":"EDITOR"}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "membership-v5"

{"teamId":"team-42","userId":"user-7","role":"EDITOR","status":"ACTIVE"}
~~~

With **JSON Merge Patch** (RFC 7396), null values normally mean **removing fields**, so distinguish patchable fields from valid null values. If the API supports only custom payloads such as **ChangeMembershipRoleRequest**, use a clear media type and separate contract; never advertise application/merge-patch+json and apply custom rules.

A PATCH setting a fixed value "EDITOR" can repeat safely; a PATCH that **increments quantity by 1** is non-idempotent and prone to double-execution. For item quantities, prefer **absolute values** paired with preconditions under contention.

### 5.4. DELETE removes the relation, not either entity

~~~http
DELETE /v1/teams/team-42/members/user-7 HTTP/1.1
Authorization: Bearer <token>
If-Match: "membership-v5"

HTTP/1.1 204 No Content
~~~

DELETE on the membership URI removes the **team-42 ↔ user-7 membership relation**. It does not delete user-7's account or team-42. An audit record or internal tombstone may be kept while returning 204. Never include a body on 204.

If the membership does not exist or is hidden, 404 is an appropriate policy; an API adopting "ensure absent state" DELETE semantics may return 204 even when the relation is already absent. **Check authorization first**: returning 204 unconditionally for another tenant's relation leaks or masks missing permissions.

## 6. Membership lifecycle: invite, accept, activate, revoke

Not every member joins a team immediately upon an admin adding an ID. When workflows require user consent, model **invitation** and **membership** as distinct resources or states with clear boundaries.

~~~mermaid
stateDiagram-v2
    [*] --> INVITED : Create invitation
    INVITED --> ACTIVE : Invitee accepts
    INVITED --> EXPIRED : Expires
    INVITED --> REVOKED : Inviter revokes
    ACTIVE --> SUSPENDED : Admin suspends
    SUSPENDED --> ACTIVE : Reactivate
    ACTIVE --> REMOVED : Leave team / removed
    SUSPENDED --> REMOVED : Removed
~~~

**The diagram shows one possible business model**, without forcing every API to keep invitations and memberships in one table. A clearer design is:

~~~text
POST /v1/teams/{teamId}/invitations
GET  /v1/teams/{teamId}/invitations/{invitationId}
POST /v1/invitations/{invitationId}/acceptances
GET  /v1/teams/{teamId}/members/{userId}
DELETE /v1/teams/{teamId}/members/{userId}
~~~

POST /acceptances creates an **acceptance record** and activates the membership within an appropriate transaction; specific states and effects must be documented. If using PATCH on invitation status, define precisely who may edit and which transitions are valid.

### 6.1. Business invariants to preserve

| Invariant | Example | Enforcement |
|---|---|---|
| **One active membership per team-user pair** | User-7 cannot have two ACTIVE memberships in the same team | Unique constraint compatible with soft-delete/history |
| **No self-escalation** | VIEWER cannot change own role to OWNER | Server-side authorization on action + target role |
| **Never remove the last owner** | Team must have at least one active OWNER | Transaction/lock protecting concurrent edits |
| **Reject expired or revoked invitations** | EXPIRED invitation cannot produce an ACTIVE membership | Check status inside transaction; version constraints |
| **No cross-tenant joining** | User from tenant B cannot join team A unless sharing policy permits | Validate tenant/team and explicit cross-tenant policies |
| **Auditable permission changes** | Who granted OWNER to user-7, when, and why | Scoped, protected audit events/records |

**The "never remove the last OWNER" rule must be checked atomically.** Two admins concurrently demoting themselves can both read two OWNERs and both succeed, leaving the team unmanaged. Lock or conditionally update at the **team level**, not solely via optimistic locks on two individual membership rows.

### 6.2. Separating view-member and edit-member permissions

A member may view the team roster without being allowed to **add**, **remove**, or **change roles** for others. The API should enforce action-level permissions:

~~~text
team.members.read
team.members.invite
team.members.role.assign
team.members.suspend
team.members.remove
~~~

These are illustrative permission names. Production authorization can rely on RBAC, ABAC, or org policies. Permission to create memberships does not automatically grant permission to assign every role; permission to remove others does not automatically allow removing the last owner.

## 7. Assigning roles and permissions: separating definition from effective access

**Permission** designs often go wrong when permissions are accepted as a raw list of strings sent by clients on a user object:

~~~json
{"permissions":["read:any","write:any","admin:all"]}
~~~

If the server accepts arbitrary permission sets from clients, anyone allowed to add members can escalate themselves to administrator. Instead, manage **role definitions** and an authorized **role assignment** contract.

### 7.1. Resources and scopes

~~~text
GET    /v1/roles                             # viewable roles
GET    /v1/projects/{projectId}/role-assignments
POST   /v1/projects/{projectId}/role-assignments
GET    /v1/projects/{projectId}/role-assignments/{assignmentId}
DELETE /v1/projects/{projectId}/role-assignments/{assignmentId}
GET    /v1/projects/{projectId}/effective-permissions/me
~~~

A role assignment represents a **principal + roleKey + scope** tuple. Being REPORT_VIEWER in project-61 does not grant user-7 read access to reports in project-62.

### 7.2. Assigning a role

~~~http
POST /v1/projects/project-61/role-assignments HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "principalId": "user-7",
  "roleKey": "REPORT_VIEWER"
}

HTTP/1.1 201 Created
Location: /v1/projects/project-61/role-assignments/assignment-815
Content-Type: application/json

{
  "id": "assignment-815",
  "projectId": "project-61",
  "principalId": "user-7",
  "roleKey": "REPORT_VIEWER"
}
~~~

The server must verify that the caller has permission to grant **this roleKey in project-61**; that roleKey exists, is permitted, respects hierarchy rules, is not assigned to a blocked account, and is not duplicated. On duplicates, return 409 or handle replays via an idempotency key per contract.

### 7.3. Revoking assignments and effective permissions

DELETE /role-assignments/{assignmentId} revokes a specific assignment; it does not delete the role from the catalog or delete the user account. Effective permissions can combine multiple assignments, inherited permissions, ownership, time conditions, and deny-overrides. Therefore:

- After revoking one assignment, a user **may still retain the permission** from another source.
- Do not derive permissions solely from stale JWT role claims if the domain requires immediate revocation; design short token TTLs, introspection, cache invalidation, or centralized checks.
- Assignment listings and **effective-permissions** endpoints need their own authorization rules, tenant scopes, and cache lifetimes.
- Audit logs must record actor, scope, before/after roles, and request ID without leaking sensitive info in public errors.

**Choosing between a role field on membership vs. a standalone assignment resource** hinges on: can a user hold at most one role per team or multiple roles across scopes? Do you need per-assignment auditing and lifetimes? Those answers drive structure—not REST dogma.

## 8. Cart or order items: relationships with quantity and value

Carts and orders look structurally similar yet have **different lifecycles**:

- **Cart item:** intended purchase state where quantities can increase/decrease and prices recalculate; displayed prices may shift.
- **Order item:** confirmed line within an order; typically locks price, tax, discount, product, and options at purchase time. Once ordered, edits may be forbidden or routed through dedicated amendment workflows.

Avoid sharing one item-editing API across draft carts and paid orders if their invariants differ.

### 8.1. Creating an item

~~~http
POST /v1/orders/order-85/items HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: order85-add-product9-request1

{
  "productId": "product-9",
  "quantity": 2
}

HTTP/1.1 201 Created
Location: /v1/orders/order-85/items/item-12
Content-Type: application/json

{
  "id": "item-12",
  "orderId": "order-85",
  "productId": "product-9",
  "quantity": 2,
  "unitPrice": {"amount":"149000","currency":"VND"},
  "lineTotal": {"amount":"298000","currency":"VND"}
}
~~~

The API must verify **whether the order is in an editable state**, whether the product is sellable, whether quantity is valid, and pull prices from a trusted source. If a product already exists in the order, the contract can:

- **Create a new item:** each addition produces a distinct line with a server-assigned ID.
- **Merge into one item per product + variant:** enforce a unique constraint and update quantity safely.
- **Reject duplicate items:** return **409 Conflict** and explain how clients update the existing item.

Neither option is inherently right; what matters is that clients know whether a **second POST** creates a second line, adds quantity, or fails as a duplicate.

### 8.2. Updating quantity with an absolute value

~~~http
PATCH /v1/orders/order-85/items/item-12 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "item-v3"
Authorization: Bearer <token>

{"quantity":3}

HTTP/1.1 200 OK
ETag: "item-v4"
Content-Type: application/json

{
  "id":"item-12",
  "orderId":"order-85",
  "productId":"product-9",
  "quantity":3,
  "unitPrice":{"amount":"149000","currency":"VND"},
  "lineTotal":{"amount":"447000","currency":"VND"}
}
~~~

Sending **quantity = 3** states the desired absolute state. If a client sends an **increment quantity** command and the HTTP request retries, quantity could increase twice. When accumulation semantics are needed, use a dedicated operation resource with an ID/idempotency key or conditional updates instead of blind retries.

### 8.3. Order state and total consistency

Suppose an order has three items and one client edits the first item while another deletes the second. Locking only individual items can miscompute **order.total** as two transactions overwrite each other. Define the **aggregate boundary** as Order:

1. Within one transaction, verify **orderId, itemId, owner/tenant, and order status**.
2. Enforce item concurrency conditions while locking/conditionally updating the Order version whenever totals or statuses depend on the full item list.
3. Validate quantity, limits, promotions, taxes, pricing policies, and products.
4. Persist the item and recalculate subtotal/discount/tax/total within the chosen consistency boundary.
5. Increment versions appropriately and write outbox events if notifying downstream systems.

**If-Match on an item URI** protects the item representation. To protect the entire **Order aggregate**, the server must also lock/version-check the Order inside the transaction, or expose PATCH on Order with Order's own ETag. Do not assume an item ETag replaces Order-level synchronization.

### 8.4. After placing an order

Once an order transitions to PLACED or PAID, PATCHing quantity should typically return **409 Conflict** or be rejected per contract. Adjustments should go through **order amendment**, **cancellation**, or **return** resources depending on the workflow. Never mutate historical invoice amounts directly inside order items without an audit trail.

Inventory checks and payments often span multiple systems. Never promise an atomic transaction across catalog, inventory, payment, and orders DB just because you use REST; use reservations, idempotency, outboxes, and compensating workflows as required.

## 9. Idempotency: adding a relationship once in business terms

Networks can drop responses right after the server commits. Clients see a timeout, resend POST, and risk adding a member or item a second time. Distinguish **HTTP method idempotency** from **business-level idempotency**.

### 9.1. Relation-creating POSTs can duplicate on retries

Example:

~~~text
Client                 API                        DB
  | POST add item       |                         |
  |-------------------->| INSERT item-12          |
  |                     |------------------------>|
  |                     | COMMIT                  |
  |                     |<------------------------|
  |   (response lost)   |                         |
  | POST add item again |                         |
  |-------------------->| INSERT item-13 ?        |
~~~

If business rules forbid two rows, enforce a **unique constraint** on business keys and/or **Idempotency-Key**. If multiple lines for the same productId are allowed, unique(productId, orderId) alone **changes the design**; an idempotency key distinguishes **two genuinely distinct create intents** from **one retried request**.

### 9.2. Idempotency-Key management rules

| Rule | Purpose |
|---|---|
| Key issued per **business intent** and kept across retries | Retrying the same operation creates no second side effect |
| Scope includes caller/tenant, endpoint, and applicable operation | Prevents users from reading another user's idempotency cache |
| Store **hash/canonical fingerprint** of request | Same key with different payload is rejected per contract |
| Persist execution state and result **durably** | Retries after process crash can still recover the success result |
| Serialize/block concurrent requests sharing a key | Prevents duplicate side effects before result caching |
| Publish retention window and expiration rules | Clients know how long retries remain safe |
| Never treat the key as an auth credential | **Every retry** must still pass authentication/authorization |

Sample contract: same key and payload within retention returns the stored outcome (such as original status/body); same key with different payload returns **409 Conflict** or a documented error. If the prior request is still running, return 409/202 with operation status or wait briefly with a deadline. Never assume every service honors Idempotency-Key automatically.

### 9.3. PUT to a stable URI and its limits

~~~text
PUT /v1/teams/team-42/members/user-7
Body: {"role":"VIEWER","status":"ACTIVE"}
~~~

Because the resource is keyed by team/user, repeating the same **full desired state** normally avoids creating a second membership. Still, ensure:

- Database unique constraints; agree on re-creation semantics if using soft delete.
- Role assignment permissions and relation state validation on every call.
- **Lost-update** protection if another client changed the role between calls.
- Rules for side effects like invite emails, audit events, and notifications; never spam them infinitely just because PUT is resource-idempotent.

**Distinguish "creating duplicate records" from "executing duplicate side effects."** A resource-idempotent request can still fire duplicate notifications unless side effects are guarded.

## 10. Concurrency: preventing overwriting roles, items, and the last owner

Two admins may both view membership role = VIEWER. Admin A updates it to EDITOR; Admin B in a stale tab updates it to GUEST. Under **last write wins**, A's edit vanishes silently.

### 10.1. ETag and conditional updates

Server returns an ETag representing the representation version:

~~~http
GET /v1/teams/team-42/members/user-7 HTTP/1.1

HTTP/1.1 200 OK
ETag: "membership-v7"
Content-Type: application/json

{"teamId":"team-42","userId":"user-7","role":"VIEWER","status":"ACTIVE"}
~~~

The client edits the state it read:

~~~http
PATCH /v1/teams/team-42/members/user-7 HTTP/1.1
If-Match: "membership-v7"
Content-Type: application/merge-patch+json

{"role":"EDITOR"}
~~~

If the resource is already at v8, **If-Match** fails and the server returns:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/precondition-failed",
  "title":"Precondition Failed",
  "status":412,
  "detail":"The relationship has changed; reload before modifying."
}
~~~

**If-Match uses strong comparison**, so supply a **strong ETag** aligned with the server-protected representation version; weak ETags like W/"membership-v7" are unsuitable for If-Match. ETags can be derived from data versions provided semantically distinct representations cannot collide under the same validator.

### 10.2. How do 412 and 409 differ?

- **412 Precondition Failed:** a conditional header like If-Match or If-None-Match **was supplied and failed**, e.g., the client read a stale copy.
- **428 Precondition Required:** the API requires a condition, yet the request **omitted the required header**. Use when policy mandates optimistic concurrency.
- **409 Conflict:** current business state prevents the operation, e.g., order already PAID, active member already exists under no-duplicate rules, or team would lose its last OWNER.
- **422 Unprocessable Content:** syntactically valid payload violates domain rules such as out-of-range quantity, if the API chooses 422 over 400.

Do not return 412 for every business error just because the API is versioned. If a client sends a valid If-Match yet tries to remove the last OWNER, **409 Conflict** with a clear, safe business code is much better.

### 10.3. Enforcing version checks at the write point

Safe pattern:

~~~text
PATCH membership(role = EDITOR, If-Match = "membership-v7")
  -> authenticate caller
  -> check role-assignment permission in team
  -> read visible membership
  -> check precondition version v7
  -> verify business invariants
  -> UPDATE membership
        SET role = 'EDITOR', version = 8
        WHERE team_id = :teamId
          AND user_id = :userId
          AND version = 7
  -> affected_rows == 1 ? COMMIT : 412 (after appropriate reconciliation)
~~~

**Checking version in memory before an unconditional UPDATE** is unsafe: two requests can both read v7 before either writes. Use database compare-and-set, optimistic locking (@Version), or properly locked transactions.

For the **at least one OWNER** invariant, synchronize across the entire team or OWNER set: @Version on individual memberships still allows two distinct OWNERs to demote themselves concurrently. Lock the TEAM row, use appropriate constraints/serializable transactions, or serialize role-change operations through a single contention point.

### 10.4. Retrying under contention

Never auto-retry a PATCH with the old body after 412, as it can overwrite newer intent. The client should:

1. Re-GET the representation and new ETag.
2. Display or resolve state differences (conflict resolution).
3. Decide whether to resubmit a valid change.
4. If resubmitting, use the new If-Match and guard against lost responses via idempotency/state checks.

Retrying transient DB deadlocks/throttling differs from **business conflicts**. Even internal transient retries need timeouts and side-effect protection.

## 11. REST API error handling for relationships

### 11.1. Common status matrix

| Situation | Code to consider | Notes |
|---|---|---|
| New membership created | **201 Created** | Location points to relation; body if helpful |
| Async invitation/relation created | **202 Accepted** | Only when accepted with a progress-tracking mechanism |
| Authorized read of membership or item | **200 OK** | Full representation |
| PATCH returning new representation | **200 OK** | Return new ETag if versioned |
| PATCH/DELETE done without body | **204 No Content** | No body |
| Missing or invalid token | **401 Unauthorized** | Appropriate WWW-Authenticate |
| Authenticated, lacking disclosable permission | **403 Forbidden** | E.g., permission to export member list |
| Parent/relation absent or hidden | **404 Not Found** | Prevents cross-tenant resource leaks |
| Business state blocks operation | **409 Conflict** | LAST_OWNER, ORDER_ALREADY_PAID, DUPLICATE_MEMBERSHIP |
| Wrong field types, invalid JSON, bad params | **400 Bad Request** | Syntactic and type validation |
| Syntactically valid body violating domain rules | **422 Unprocessable Content**, or 400 per contract | E.g., quantity = -1 |
| If-Match / If-None-Match unmet | **412 Precondition Failed** | Server state no longer matches |
| Missing required If-Match | **428 Precondition Required** | Reduces lost updates |
| Quota/rate limit exceeded | **429 Too Many Requests** | Can provide Retry-After |
| Method unsupported on URI | **405 Method Not Allowed** | Return Allow with supported methods |

**404 should not be read as proving a resource never existed.** When a relation belongs to another tenant or policy hides it, 404 minimizes leaks; when a client is allowed to know the relation exists yet barred from acting, 403 is more helpful.

### 11.2. Problem Details with business codes

Use **application/problem+json** per RFC 9457, e.g., error when blocking removal of the last OWNER:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.com/problems/last-team-owner",
  "title":"Conflict",
  "status":409,
  "detail":"Team must retain at least one owner.",
  "code":"LAST_OWNER",
  "requestId":"req-4d28"
}
~~~

**code** and **requestId** are application-published extension fields; clients should not parse human-readable **detail** strings for logic. Never return stack traces, SQL, out-of-scope internal roles, or another tenant's IDs. When hiding a relation, 404 must use the exact same neutral body as a genuinely absent resource.

### 11.3. Distinguishing error codes from business states

A SUSPENDED membership still exists as a resource: GET returns 200 with status = SUSPENDED to authorized callers. A PAID order still exists: GET /orders/{id}/items returns 200, while PATCHing quantity can return 409. **Never return 404 merely because an action is disallowed in the resource's current state**, unless visibility policy intentionally hides it.

## 12. Authentication, authorization, and tenant isolation

Relationship APIs frequently suffer **BOLA/IDOR** bugs: a client learns a resource ID from another tenant and calls the relation URI. A classic bug is verifying only login status and trusting teamId, orderId, or projectId straight from the URL.

### 12.1. Minimum checks for every operation

~~~text
Authenticated principal
   ↓
Determine trusted tenant/scope
   ↓
Is parent resource (team/project/order) in visible scope?
   ↓
Does caller have permission to act on parent/relation?
   ↓
Does relation genuinely belong to the URI's parent?
   ↓
Is target user/role/product valid per business rules?
   ↓
Enforce invariants, preconditions, transaction
   ↓
Return representation filtered to permitted data
~~~

**Never take scope directly from client payloads.** If a URL carries tenantId, cross-check it against identity and policy. Example query for a member relation:

~~~sql
SELECT m.*
FROM team_memberships m
JOIN teams t ON t.id = m.team_id
WHERE t.id = :teamId
  AND t.tenant_id = :authenticatedTenantId
  AND m.user_id = :userId
  AND m.deleted_at IS NULL;
~~~

**Filtering only WHERE member.user_id = :userId is insufficient**: check team, scope, and actor permissions. For order items, query by **order_id + item_id** after verifying order ownership/tenant, preventing access to an item ID belonging to another order.

### 12.2. Authorizing both the action and the target role

Suppose an ADMIN can add VIEWERs to a team, yet only an OWNER can assign OWNER. On POST membership or PATCH role, the server must check:

- Does caller have **manage members** permission on the team?
- Is caller permitted to **assign that specific target role**?
- Is the target role allowed in this tenant or team type?
- Is the target principal eligible, unblocked, and in scope?
- Does it violate member caps, last-owner rules, segregation of duties, or approval policies?

Prevent **mass assignment**: if a client sends extra "grantedBy", "isSystemAdmin", "billingAccess", or "joinedAt" fields, reject or ignore them per explicit contract; prefer request DTOs listing only editable fields. Never bind JSON directly onto entities holding sensitive columns.

### 12.3. Using 404 to hide out-of-scope relationships

Example:

~~~text
GET /v1/teams/other-team/members/user-7
GET /v1/teams/nonexistent-team/members/user-7
~~~

Both requests can return **404 Not Found** if policy hides non-visible teams. Never let one endpoint say "team exists but you lack permission" while another says "does not exist," enabling team-ID enumeration. Apply consistently across GET, PATCH, DELETE, list, count, search, and HEAD, while controlling per-caller caching.

**403 remains useful** when the caller is allowed to know the team and membership exist yet lacks permission for a disclosed operation, such as a regular member attempting to view the team's permission audit log. Document 403/404 choices in the API contract.

### 12.4. Permission revocation and caching

When revoking a role assignment, read/write access may linger briefly in **access tokens, permission caches, or sessions**. If near-instant revocation is required, design accordingly: short-lived tokens, authoritative status checks, cache versioning/TTL, and invalidation. Never assume HTTP DELETE returning 204 means downstream services immediately stop honoring old tokens.

Identity- or permission-dependent responses should carry appropriate **Cache-Control**, such as no-store for sensitive member/role info; never let a CDN share cached URL responses without isolating by tenant/principal. Protect personal data in logs and audits, and never write access tokens or sensitive details into error bodies.

## 13. Querying relation collections: pagination, filtering, and caching

When a team has a handful of members, returning everyone in one response may work. With tens of thousands of memberships or assignments, APIs need **pagination** and scoped filtering rules.

### 13.1. Query example

~~~http
GET /v1/teams/team-42/members?status=ACTIVE&role=EDITOR&limit=20&cursor=eyJ... HTTP/1.1
Authorization: Bearer <token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "teamId": "team-42",
      "userId": "user-7",
      "role": "EDITOR",
      "status": "ACTIVE"
    }
  ],
  "nextCursor": "eyJ..."
}
~~~

This example treats **cursor** as an opaque token; clients must not decode or forge tokens. "eyJ..." is purely illustrative, not valid base64. The server must validate token format, scope/tenant/filter/sort alignment, and expiration if signed/timed.

### 13.2. Pagination and filtering rules

- Return only relations **within visible parents**, never paginate all memberships and filter permissions per page afterward; that leaks counts and produces short pages.
- Use a **stable sort order**: e.g., joinedAt ascending with userId as tie-breaker. Offset pagination duplicates or skips items under concurrent edits; cursor/keyset pagination is usually better.
- Enforce a **max limit** and whitelist filters/sorts; never let clients inject raw SQL column names into ORDER BY.
- Never leak **totalCount** for other tenants or restricted roles.
- Define whether default filters include **INVITED, SUSPENDED, REMOVED**, or whether revoked role assignments stay in history.
- If consistent snapshots across pages are needed, handle concurrent changes via snapshot/cursor versions; cursors normally guarantee **continuation order**, not automatic snapshots.

### 13.3. Caching relation collections

Memberships and effective permissions vary by principal, tenant, and policy. A cautious choice is **Cache-Control: no-store**, especially for sensitive data or rapid revocation needs. Public listings (e.g., members of a public community) can use short TTL caching after isolating visibility.

**Collection ETags**, if used, must represent the version of the list under current filters and permissions; membership edits can invalidate them. Never take a single item's ETag and treat it as the collection's ETag.

## 14. Illustrative Java/Spring Boot implementation

The snippets below illustrate the **HTTP/controller → business service → repository/transaction** boundary on Spring Boot 3, Java 17+. This is **design-illustrative code**, not a standalone runnable project: add entities, Spring Security dependencies, DTO mappers, validation, exception handlers, persistence config, and DB migrations.

### 14.1. DTOs restricting client-editable fields

~~~java
enum TeamRole {
    VIEWER, EDITOR, OWNER
}

record AddMemberRequest(
    @NotNull UUID userId,
    @NotNull TeamRole role
) {}

record ChangeMemberRoleRequest(
    @NotNull TeamRole role
) {}

record MemberView(
    UUID teamId,
    UUID userId,
    TeamRole role,
    String status,
    long version
) {}

record CreatedMember(MemberView value, boolean createdNew) {}
~~~

**Server-managed fields** like tenantId, grantedBy, joinedAt, version, and isSystemAdmin are omitted from request DTOs. With hundreds of roles, use registry-managed roleKey codes/enums validated against scope rather than accepting arbitrary permission strings from clients.

### 14.2. Controller defining the HTTP contract

~~~java
@RestController
@RequestMapping("/v1/teams/{teamId}/members")
class TeamMemberController {
    private final MembershipService service;

    TeamMemberController(MembershipService service) {
        this.service = service;
    }

    @GetMapping("/{userId}")
    ResponseEntity<MemberView> get(
            @PathVariable UUID teamId,
            @PathVariable UUID userId,
            @AuthenticationPrincipal Jwt jwt) {

        MemberView member = service.findVisible(teamId, userId, jwt);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .eTag(etag(member.version()))
            .body(member);
    }

    @PostMapping
    ResponseEntity<MemberView> add(
            @PathVariable UUID teamId,
            @Valid @RequestBody AddMemberRequest request,
            @RequestHeader(value = "Idempotency-Key", required = false)
                String idempotencyKey,
            @AuthenticationPrincipal Jwt jwt) {

        CreatedMember result = service.add(
            teamId, request, idempotencyKey, jwt
        );
        MemberView member = result.value();
        URI location = URI.create(
            "/v1/teams/" + teamId + "/members/" + member.userId()
        );

        // Example: service returns createdNew=false on valid replay.
        HttpStatus code = result.createdNew()
            ? HttpStatus.CREATED : HttpStatus.OK;
        return ResponseEntity.status(code)
            .location(location)
            .cacheControl(CacheControl.noStore())
            .eTag(etag(member.version()))
            .body(member);
    }

    @PatchMapping(
        path = "/{userId}",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<MemberView> changeRole(
            @PathVariable UUID teamId,
            @PathVariable UUID userId,
            @Valid @RequestBody ChangeMemberRoleRequest request,
            @RequestHeader(value = "If-Match", required = false)
                String ifMatch,
            @AuthenticationPrincipal Jwt jwt) {

        MemberView member = service.changeRole(
            teamId, userId, request.role(), ifMatch, jwt
        );
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .eTag(etag(member.version()))
            .body(member);
    }

    @DeleteMapping("/{userId}")
    ResponseEntity<Void> remove(
            @PathVariable UUID teamId,
            @PathVariable UUID userId,
            @RequestHeader(value = "If-Match", required = false)
                String ifMatch,
            @AuthenticationPrincipal Jwt jwt) {

        service.remove(teamId, userId, ifMatch, jwt);
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }

    private static String etag(long version) {
        return "\"membership-v" + version + "\"";
    }
}
~~~

This controller uses **application/json with DTO ChangeMemberRoleRequest** for PATCH as a **specialized patch contract**, without claiming JSON Merge Patch support. To support **application/merge-patch+json**, parse and apply full RFC 7396 semantics (including nulls and omitted fields) alongside an editable field allowlist.

**Do not rely solely on the controller for permission checks.** Every service method must read claims from the validated JWT and check team/tenant, action, target role, version, invariants, and transactions. Business safeguards must hold even when called from other endpoints or internal workers.

### 14.3. Service managing transactions and invariants

Pseudocode translatable to @Transactional and repositories:

~~~text
changeRole(teamId, userId, targetRole, ifMatch, principal):
    actor = requireAuthenticatedActor(principal)
    requireHeader(ifMatch)                       # missing -> 428

    transaction:
        team = teams.findByIdAndTenantForUpdate(teamId, actor.tenantId)
        if team absent: raise HiddenNotFound     # generic 404

        requirePermission(actor, team, "team.members.role.assign")
        requireCanAssignRole(actor, targetRole, team)

        member = members.findVisibleInTeam(teamId, userId)
        if member absent: raise HiddenNotFound

        requireStrongEtagMatch(ifMatch, member.version) # mismatch -> 412

        if member.role == OWNER and targetRole != OWNER:
            if members.countActiveOwners(teamId) <= 1:
                raise LastOwnerConflict         # 409

        member.role = targetRole
        members.saveWithOptimisticVersion(member)
        audit.append(actor, teamId, userId, "ROLE_CHANGED")
        # if external events exist: write outbox inside transaction

    return memberViewWithNewVersion
~~~

**findByIdAndTenantForUpdate** reflects locking the team row inside the transaction when enforcing invariants spanning multiple memberships. OWNER changes in other flows (DELETE, suspend, revoke, team transfer) must follow the **same synchronization rule**, otherwise races remain.

Using JPA/Hibernate:

~~~java
@Entity
@Table(
    name = "team_memberships",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_team_user",
        columnNames = {"team_id", "user_id"}
    )
)
class TeamMembership {
    @EmbeddedId
    private TeamMembershipId id;

    @Enumerated(EnumType.STRING)
    private TeamRole role;

    @Version
    private long version;
}
~~~

This is a **schema sketch for active memberships without soft delete**. If storing multiple join histories or soft deletes, the constraint on team_id, user_id may need to become a partial unique index for **active** relations, or move to a separate history table. Partial unique index support varies by database engine; choose an appropriate mechanism for your stack.

### 14.4. Mapping business exceptions to HTTP

~~~java
@RestControllerAdvice
class RelationApiExceptionHandler {

    @ExceptionHandler(HiddenNotFoundException.class)
    ResponseEntity<ProblemDetail> hidden() {
        return failure(HttpStatus.NOT_FOUND, "Resource not found.");
    }

    @ExceptionHandler(LastOwnerConflictException.class)
    ResponseEntity<ProblemDetail> lastOwner() {
        return failure(
            HttpStatus.CONFLICT,
            "Team must retain at least one owner."
        );
    }

    @ExceptionHandler(StaleRelationException.class)
    ResponseEntity<ProblemDetail> stale() {
        return failure(
            HttpStatus.PRECONDITION_FAILED,
            "Resource has changed; please reload."
        );
    }

    @ExceptionHandler(MissingPreconditionException.class)
    ResponseEntity<ProblemDetail> requirePrecondition() {
        return failure(
            HttpStatus.PRECONDITION_REQUIRED,
            "If-Match header is required."
        );
    }

    private static ResponseEntity<ProblemDetail> failure(
            HttpStatus status, String detail) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(status, detail);
        return ResponseEntity.status(status)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

These exceptions are **application-defined types**. **401/403** behavior from Spring Security must be configured separately in the security filter and access-denied handler without leaking resources. JPA optimistic lock exceptions must map to **412 when tied to a client precondition**; do not treat every @Version failure as 412 if the request did not use HTTP preconditions. Standardize 400 vs. 422 across controller and service validation.

### 14.5. Encoding roles and business outcomes

Avoid offloading full role-assignment logic to a naive @PreAuthorize like hasRole('ADMIN') that ignores **projectId, tenant, target role**, and self-escalation rules. Method security can enforce part of a policy, yet services still need transactional business checks.

When publishing **MemberAdded** or **RoleChanged** events to other systems, never emit before DB commit. Use transactional outbox or equivalent guarantees; consumers must tolerate duplicate and late events.

## 15. Publishing the contract with OpenAPI

OpenAPI should clearly express **relationships as resources**, URI identities, writable fields, update preconditions, and error cases. Never document only success requests and leave clients guessing 409 or 412.

Concise OpenAPI 3.1 example for part of the membership API:

~~~yaml
openapi: 3.1.0
info:
  title: Team Relations API
  version: 1.0.0
paths:
  /v1/teams/{teamId}/members:
    parameters:
      - $ref: "#/components/parameters/teamId"
    get:
      operationId: listTeamMembers
      summary: List visible team members
      security:
        - bearerAuth: []
      parameters:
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
      responses:
        "200":
          description: Member list within permitted scope
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/MemberPage"
        "401":
          description: Missing or invalid credentials
        "403":
          description: Insufficient permission to list, if policy permits disclosure
        "404":
          description: Team absent or not permitted to disclose
    post:
      operationId: addTeamMember
      summary: Create a team membership
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          description: Deduplication key per service contract
          required: false
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/AddMember"
      responses:
        "201":
          description: Membership created
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Member"
        "200":
          description: Existing result returned on idempotent replay
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Member"
        "400":
          description: Malformed or invalid request
        "401":
          description: Invalid credentials
        "403":
          description: Not allowed to add members or assign target role
        "404":
          description: Team absent or hidden
        "409":
          description: Duplicate membership or business conflict
  /v1/teams/{teamId}/members/{userId}:
    parameters:
      - $ref: "#/components/parameters/teamId"
      - $ref: "#/components/parameters/userId"
    get:
      operationId: getTeamMember
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Visible membership
          headers:
            ETag:
              description: Strong validator of the representation
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Member"
        "401":
          description: Invalid credentials
        "404":
          description: Membership absent or hidden
    patch:
      operationId: changeMemberRole
      summary: Conditionally update membership role
      security:
        - bearerAuth: []
      parameters:
        - name: If-Match
          in: header
          required: true
          description: Strong ETag returned by latest GET
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/ChangeRole"
      responses:
        "200":
          description: Membership after role change
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Member"
        "400":
          description: Invalid payload
        "401":
          description: Invalid credentials
        "403":
          description: Not allowed to assign target role
        "404":
          description: Membership absent or hidden
        "409":
          description: Business invariant violated, e.g., LAST_OWNER
        "412":
          description: If-Match does not match current representation
        "428":
          description: Missing required If-Match
    delete:
      operationId: removeTeamMember
      security:
        - bearerAuth: []
      parameters:
        - name: If-Match
          in: header
          required: true
          schema:
            type: string
      responses:
        "204":
          description: Membership removed; no response body
        "401":
          description: Invalid credentials
        "403":
          description: Not allowed to remove member
        "404":
          description: Membership absent or hidden
        "409":
          description: LAST_OWNER invariant or state forbids removal
        "412":
          description: If-Match mismatch
        "428":
          description: Missing required If-Match
components:
  parameters:
    teamId:
      name: teamId
      in: path
      required: true
      schema:
        type: string
        format: uuid
    userId:
      name: userId
      in: path
      required: true
      schema:
        type: string
        format: uuid
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    AddMember:
      type: object
      additionalProperties: false
      required: [userId, role]
      properties:
        userId:
          type: string
          format: uuid
        role:
          type: string
          enum: [VIEWER, EDITOR, OWNER]
    ChangeRole:
      type: object
      additionalProperties: false
      required: [role]
      properties:
        role:
          type: string
          enum: [VIEWER, EDITOR, OWNER]
    Member:
      type: object
      required: [teamId, userId, role, status, version]
      properties:
        teamId:
          type: string
          format: uuid
        userId:
          type: string
          format: uuid
        role:
          type: string
          enum: [VIEWER, EDITOR, OWNER]
        status:
          type: string
          enum: [ACTIVE, SUSPENDED]
        version:
          type: integer
          format: int64
    MemberPage:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Member"
        nextCursor:
          type:
            - string
            - "null"
~~~

UUIDs in the schema are **the type chosen for the sample implementation**; URI examples like team-42 earlier were readable placeholders, not valid UUIDs. When applying to a real project, align ID formats and verify OpenAPI parameters match DTOs/controllers. The sample OpenAPI covers only membership; role assignments and order items require their own paths, schemas, and constraints.

**Must be aligned before release:**

- Does POST require Idempotency-Key or support it optionally? Do replays return original 201 or 200 per policy?
- Is PUT upsert supported, or only POST + PATCH? If supported, document 201/200/204 and preconditions.
- Does PATCH use **application/json for a custom DTO** or **JSON Merge Patch**? Never mix both semantics.
- Is the ETag scope membership, item, or the Order aggregate? Where do clients obtain ETags?
- How do 403/404 reflect resource-disclosure policies?
- Which **problem types/codes** apply to 409 errors like LAST_OWNER, DUPLICATE_MEMBERSHIP, and ORDER_PAID?
- Are Cache-Control, pagination, sorting, and filtering consistent across backend and CDN?

## 16. Testing relationship REST APIs with Java/Spring

Correct design must be verified across **HTTP contracts**, **database invariants**, and **security**. Testing only that a controller returns 201 on POST fails to prove duplicate prevention, lost-update protection, or privilege-escalation defenses.

### 16.1. Mandatory test matrix

| Test code | Scenario | Expectation |
|---|---|---|
| M01 | OWNER adds a user not yet in the team | 201 + Location + accurate membership |
| M02 | Resend same POST with **Idempotency-Key** and identical payload | Returns result per replay contract; DB has only one membership |
| M03 | Same key with different payload | 409 or documented error; existing data untouched |
| M04 | Two parallel POSTs with same teamId/userId and no key | Constraint prevents creating two active memberships |
| M05 | Non-tenant caller reads membership | Neutral 404 if hiding policy applies |
| M06 | VIEWER attempts self-promotion to OWNER | 403 or 404 per visibility policy; DB unchanged |
| M07 | OWNER validly changes role with matching If-Match | 200 + new ETag; version increments |
| M08 | PATCH with stale If-Match | 412; newly updated role not overwritten |
| M09 | PATCH without If-Match when policy requires it | 428 |
| M10 | Two OWNERs concurrently try to demote or leave | Neither transaction leaves the team with 0 OWNERs |
| M11 | Valid DELETE membership | 204 with no body; user account still exists |
| M12 | DELETE membership outside tenant | No data altered; no existence leaked in response |
| M13 | Role assignment API: regular ADMIN tries granting a restricted role | Rejected; no assignment created |
| M14 | Revoking one assignment while user holds another | Effective permissions computed per policy without deleting other assignments |
| I01 | POST item into DRAFT order | 201; amounts are **server-calculated**, never trusting client prices |
| I02 | PATCH item quantity = 3 with stale ETag | 412; totals stay accurate |
| I03 | PATCH item belonging to order B via order A URI | 404/hidden, item unchanged |
| I04 | PATCH/DELETE item on a PAID order | 409 or contractual status; historical invoice untouched |
| I05 | Two clients edit two different items on the same order | Final totals and Order version remain consistent |
| C01 | GET members using cursor/filter from another tenant | Cursor rejected; leaks no counts or items |
| C02 | 401/403/404 for same route across different principals | Authn/authz/visibility policies stay consistent |
| C03 | GET/HEAD on same membership | Compatible statuses and headers; HEAD has no body |

### 16.2. MockMvc example with mocked JWT

Assuming test fixtures seeded a team and two valid memberships, and real services/repositories run against a test database. The snippet is an **integration test sketch**; UUIDs, principals, seed helpers, and imports must be supplied in the test project.

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class MembershipApiContractTest {

    @Autowired MockMvc mvc;

    UUID teamId;
    UUID memberId;

    @Test
    void patchRejectsStaleEtag() throws Exception {
        mvc.perform(
                patch("/v1/teams/{t}/members/{u}", teamId, memberId)
                    .with(jwt().jwt(j -> j.claim("tenant_id", "tenant-a")))
                    .header("If-Match", "\"membership-v0\"")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"role\":\"EDITOR\"}")
            )
            .andExpect(status().isPreconditionFailed());
    }

    @Test
    void patchWithoutIfMatchRequiresPrecondition() throws Exception {
        mvc.perform(
                patch("/v1/teams/{t}/members/{u}", teamId, memberId)
                    .with(jwt().jwt(j -> j.claim("tenant_id", "tenant-a")))
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"role\":\"EDITOR\"}")
            )
            .andExpect(status().isPreconditionRequired());
    }

    @Test
    void foreignTenantMustNotSeeMembership() throws Exception {
        mvc.perform(
                get("/v1/teams/{t}/members/{u}", teamId, memberId)
                    .with(jwt().jwt(j -> j.claim("tenant_id", "tenant-b")))
            )
            .andExpect(status().isNotFound())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")
            ));
    }
}
~~~

**`jwt()` from spring-security-test** injects a test principal without verifying real token signatures, issuers, audiences, or expirations. Add Resource Server integration tests covering malformed/expired tokens, missing scopes, and unusual claims. Fixtures must give the actor the **exact permissions** required for 412/428 tests; otherwise 403 triggers before ETag checks and invalidates what the test intended to verify.

### 16.3. Concurrency and side-effect testing

A valuable concurrency test seeds a team with **two OWNERs**, then starts two transactions where both concurrently request demotion. Use a barrier/concurrency harness against the service or real database to increase race reproduction probability. Expect **at least one OWNER** remaining and one request rejected/blocked per design. Running two sequential calls **is not enough** to prove atomic invariants.

For idempotency:

1. Send POST to add an item with key K; simulate **dropped response after commit**.
2. Resend POST with the same key K and body.
3. Confirm only one business effect occurred and the response follows the contract.
4. Send key K with a different body; confirm error without modifying the existing item.
5. Send a **different key** with the same product under a multi-line policy to confirm distinct intents are distinguished.

When downstream events exist, test repeated consumers and the outbox to confirm **invite emails, charges, or business audits are never duplicated** unexpectedly. Audit logs may log multiple **incoming HTTP requests** for security, yet must never confuse them with multiple **memberships created**.

## 17. Relationship API design exercises

### Exercise A — Managing team memberships

**Requirements:** a task management app has TEAM, USER, and MEMBERSHIP. A team must have at least one OWNER and at most 200 ACTIVE members. New users must **accept an invitation** before joining. OWNERs can invite members, promote roles to EDITOR, and remove members. Non-team members must never infer whether a team exists.

Design:

1. URIs and methods to **invite**, **check invitation status**, **accept**, **list members**, **change role**, and **remove member**.
2. Status codes when an invitation is sent but unaccepted, when expired, and when an outsider queries the team.
3. How to prevent **two OWNERs from concurrently removing themselves** or demoting themselves.
4. Pagination and caching policies for the member list.

**Reference solution:**

| Action | URI | Method | Behavior |
|---|---|---|---|
| Create invitation | /v1/teams/{id}/invitations | POST | 201 + invitation Location, PENDING status |
| View invitation | /v1/teams/{id}/invitations/{invitationId} | GET | 200 for authorized viewers, 404 when hidden |
| Accept | /v1/invitations/{id}/acceptances | POST | 201/200 per contract on acceptance & membership creation; idempotency guards retries |
| List members | /v1/teams/{id}/members | GET | 200 with cursor/limit after auth and team check |
| Change role | /v1/teams/{id}/members/{userId} | PATCH | 200 + ETag; 412 on stale version, 409 if invariant breaks |
| Remove member | /v1/teams/{id}/members/{userId} | DELETE | 204; deletes relation only, not USER |

A **PENDING invitation** does not equal an ACTIVE membership, so never return an ACTIVE member right after POST invitation. Expired invitations return an appropriate business status to authorized viewers, while attempting acceptance can return 409 or 422 per contract instead of silently reviving the invite. Outsiders receive neutral 404 on protected resources per hiding policy.

To protect the last OWNER, synchronize role-change, suspend, and remove operations at the **team level**, e.g., a transaction locking the team row and checking ACTIVE OWNER count before commit. Member lists use cursor/keyset pagination with stable sorting scoped to visible teams; **Cache-Control: no-store** if containing internal details.

### Exercise B — Project-scoped permissions

**Requirements:** users can hold both REPORT_VIEWER and DEPLOYER in project A yet only REPORT_VIEWER in project B. Only PROJECT_OWNER can assign DEPLOYER; roles must be revocable individually without touching others.

Questions:

1. Is a single role field on USER adequate?
2. Choose between a composite user+role URI vs. server-generated assignmentId?
3. When revoking one assignment, can we conclude the user lost all report-read access?
4. Can an admin of project A assign permissions on project B if they learn its ID?

**Answers:** a global role on USER cannot express **project-scoped** permissions. Use ROLE_ASSIGNMENT scoped to projects; if projectId/principalId/roleKey is unique and stable, a composite URI works, though a dedicated assignmentId is more flexible for histories/effective windows. Revoking one assignment **does not prove** lost access if the user retains other grants. Always verify actor permissions against the **verified projectId**, never trusting the URI or knowledge of assignmentId alone.

### Exercise C — Adding items to a draft order

**Requirements:** each DRAFT order allows one line per product/variant, quantity 1 to 99. The server calculates prices; two browser tabs can edit one order concurrently. PAID orders cannot have items edited.

Design REST endpoints and handle:

1. Client adds product P twice due to timeout after the first request succeeded.
2. Clients A and B both read quantity 2; A sets 3, B sets 5.
3. Client sets quantity to 0 or -3.
4. Client sends PATCH quantity for an item in someone else's order.
5. Client sends a unitPrice lower than the current catalog price.

**Reference solution:**

- **POST /v1/orders/{orderId}/items** accepts productId, variantId, quantity; uses **Idempotency-Key** to detect retries and a unique constraint on order/product/variant to enforce single-line rules.
- **PATCH /v1/orders/{orderId}/items/{itemId}** accepts absolute quantity and **If-Match**; B sending a stale version gets 412, reloads, and decides whether to re-edit. Transaction updates both the line item and Order aggregate totals.
- Quantities outside 1–99 return 422 or 400 per contract; **quantity = 0** should not silently delete if valid range is 1–99—clients should call DELETE. If zero means delete, document it explicitly.
- Items outside the order/tenant are hidden with 404; forbid cross-order edits.
- Server rejects or ignores client-sent unitPrice/lineTotal; calculates prices/taxes/discounts authoritatively and protects integrity.
- On PAID orders, return 409 for item edits and direct users to dedicated amendment/return flows if available.

### Quick self-check questions

**1.** Does POST /teams/42/members with userId=7 always create a new relation on every call?  
**Answer:** no; behavior depends on unique constraints, idempotency keys, and duplicate contracts. POST is not inherently idempotent.

**2.** Does DELETE /teams/42/members/7 delete USER 7's account?  
**Answer:** no; the URI refers to removing that user's membership relation with the team.

**3.** Client sends PATCH role with a stale If-Match and the server detects a newer version; which code reflects the unmet precondition?  
**Answer:** 412 Precondition Failed.

**4.** If the last remaining OWNER tries to leave the team, return 404 or 409?  
**Answer:** 409 Conflict is appropriate when the caller is authorized to see the resource, yet a business invariant forbids the transition.

**5.** Can 401 replace all 403 and 404 responses?  
**Answer:** no. 401 handles missing/invalid authentication; 403 handles forbidden actions; 404 can hide out-of-scope resources.

**6.** Is giving two order items separate ETags enough to keep order.total accurate?  
**Answer:** not enough; protect the Order aggregate and update totals consistently inside a transaction or equivalent mechanism.

## 18. Common design anti-patterns

| Anti-pattern | Risk | Remedy |
|---|---|---|
| Treating membership as an unidentifiable array of userIds | Hard to track roles, status, versions, audits | Model membership as a resource when it has its own lifecycle |
| POST /users/{id}/makeAdmin for arbitrary clients | Ambiguous verb endpoint, easy self-escalation | Role assignment or membership role with clear policies |
| Removing membership via DELETE /users/{id} | Risk of deleting the global account by mistake | DELETE the relation URI within the team |
| PATCHing the whole TEAM to update one membership | Concurrent edits overwrite lists; bloated payloads | PATCH the individual relation with ETag |
| Missing unique constraint on team/user pair | Retries/races create duplicate ACTIVE memberships | Appropriate unique constraint, transactions, idempotency |
| Assigning OWNER from client-sent role blindly | Privilege escalation | Verify caller, target role, and scope in service |
| Using @Version per membership alone to keep at least one OWNER | Two different OWNER rows can still be demoted simultaneously | Synchronize invariant at the team level |
| Reading order item by itemId without checking orderId | BOLA/IDOR allowing edits to someone else's items | Query by orderId + itemId + valid scope |
| Allowing clients to edit unitPrice/total | Price tampering or inconsistent totals | Compute server-side; snapshot per business rules |
| POST item incrementing quantity on retries | Quantity doubles | Idempotency-Key or PUT absolute state contract |
| Returning 200 when permission change was denied | Client misreads outcome; poor observability | Consistent 403/409/412/422 error codes |
| Returning 204 with a JSON body | Violates 204 semantics | 204 has no body; use 200 if returning representation |
| Accepting If-Match yet running unconditional UPDATE | Lost updates still occur | Compare version at DB write time |
| Returning 403 for foreign-tenant IDs and 404 for absent IDs | Leaks valid IDs across tenants | Uniform 404 hiding policy where appropriate |
| Caching permissions/role assignments as public content | Stale permissions stay active or leak across tenants | Scope/permission-aware Cache-Control and invalidation |
| Nesting URIs 6–7 levels deep for every relation | Unwieldy paths, repeated IDs, false coupling | Scope-appropriate URIs or resources with standalone IDs |

## 19. Design checklist and references

### Pre-contract-freeze checklist

- [ ] Identified **core entities, association resources, owner/tenant, and scope** for each relationship.
- [ ] URIs unambiguously identify the **relation**; DELETE relation never accidentally deletes endpoint entities.
- [ ] Chose **composite key vs. standalone relation ID** based on domain rules and history needs.
- [ ] Used GET/POST/PUT/PATCH/DELETE per semantics; specified 201 Location, 200, 204, 202 as appropriate.
- [ ] Relation-creating POST defines **duplicate policy, Idempotency-Key, and unique constraints**.
- [ ] If supporting PUT upsert, defined **full replacement**, creation preconditions, and replay statuses.
- [ ] PATCH specifies **media type, editable fields, null/omitted rules, and ETag**; never conflates custom JSON with Merge Patch.
- [ ] DELETE and PATCH guard **last owner, finalized orders, and workflow states**.
- [ ] Verified **parent + relation + target** within tenant, principal, and target-role scopes.
- [ ] Blocked **mass assignment, self-promotion, and client-supplied prices/totals**.
- [ ] Placed **transactions/locks at the right aggregate boundary** to prevent races and lost updates.
- [ ] Standardized 400/401/403/404/409/412/422/428 and **application/problem+json**.
- [ ] Validated pagination/filtering/sorting without leaking cross-tenant counts, cursors, or items.
- [ ] Accounted for Cache-Control, invalidation, effective permissions, and role revocation latency.
- [ ] OpenAPI documents resource schemas, conditional headers, statuses, and read-only fields.
- [ ] Tests cover positive, negative, duplicate/retry, concurrent updates, cross-tenant access, and side effects.
- [ ] Auditing, metrics, tracing, rate limits, and reconciliation support operations without leaking sensitive data.

### Technical specifications for deeper study

- **RFC 9110 — HTTP Semantics:** GET, POST, PUT, DELETE, 201/204, ETag, If-Match, If-None-Match, 409, 412. [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- **RFC 5789 — PATCH Method for HTTP:** PATCH semantics, examples, and conditions. [RFC 5789](https://www.rfc-editor.org/rfc/rfc5789)
- **RFC 7396 — JSON Merge Patch:** difference between omitted fields and null. [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396)
- **RFC 9457 — Problem Details for HTTP APIs:** structured error format. [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)
- **RFC 6585 — Additional HTTP Status Codes:** 428 Precondition Required and 429 Too Many Requests. [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585)
- **OpenAPI Specification 3.1:** describing schemas, paths, headers, security, and responses. [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0)

**Core takeaway:** relationships such as **memberships, permissions, and order items** often carry their own identities, states, rules, and risks. Designing them as explicit resources with clear contracts enables clients to interact consistently over HTTP, allows servers to safeguard permissions and business invariants, and keeps the system resilient against retries, concurrency contention, and evolution over time.
