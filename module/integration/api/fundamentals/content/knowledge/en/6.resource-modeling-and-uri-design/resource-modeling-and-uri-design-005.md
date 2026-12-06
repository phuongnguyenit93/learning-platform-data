# Designing Consistent Paths by Nouns and Business Scope

API paths do more than help a router locate the right handler function. For systems requiring long-term integration, paths also express **which business resources the API exposes, within what scope each resource is identified, and how systems can reference them**.

Suppose a sales system manages orders, a warehouse system manages dispatches, and a shipping partner tracks shipments. An API might start with paths like `/createOrder`, `/getOrdersByCustomer`, `/warehouseShipOrder`, and `/changeStatus`. These work while operations are few, but gradually become hard to use because each path adopts a different naming style, mixes actions with objects, and obscures which concept belongs to which business domain.

A consistent design usually begins with nouns:

~~~text
/v1/orders
/v1/orders/{orderId}
/v1/orders/{orderId}/items
/v1/fulfillments/{fulfillmentId}
/v1/shipments/{shipmentId}
~~~

Each name states **the object**; the HTTP method states **how to interact with it**. This convention is more predictable for API consumers, though business scope, IDs, relationships, and compatibility policies must still be weighed before finalizing.

Lesson objectives:

1. Translate business language into a path hierarchy with clear conventions.
2. Distinguish paths for collections, individual resources, sub-resources, and relationships.
3. Decide when to include an organization, project, or parent resource in the path.
4. Distinguish standard HTTP operations from business behaviors that require dedicated modeling.
5. Maintain a stable canonical URI across changes in data, organization, and system architecture.

## 1. Paths are part of the API contract

In the following request, the URL identifies the resource, while the method expresses the interaction intent:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
~~~

`/v1/orders/ord_517` must continue to identify **the exact same order** even if the order transitions from `draft` to `confirmed` or changes its assignee. If a path contains volatile attributes, clients storing bookmarks or reference IDs will be impacted when business states change.

Paths are not the entire contract. A good API also specifies JSON, headers, errors, authentication, authorization, timeouts, retries, versioning, and compatibility. However, **paths are the touchpoint appearing in every request** and are often embedded in code, logs, dashboards, webhooks, or cross-system reconciliation data. Therefore, URI mistakes can carry very high remediation costs.

### Nouns identify "what", HTTP identifies "what to do"

| Need | Function-tied naming | Resource-based design |
| --- | --- | --- |
| Get an order | `GET /getOrder?id=ord_517` | `GET /v1/orders/ord_517` |
| List orders | `GET /listAllOrders` | `GET /v1/orders` |
| Create an order | `POST /createNewOrder` | `POST /v1/orders` |
| Edit permitted fields | `POST /changeOrderData` | `PATCH /v1/orders/ord_517` |
| List shipments | `GET /getShipmentList` | `GET /v1/shipments` |
| Read a shipment | `GET /readShipment?shipment=shp_82` | `GET /v1/shipments/shp_82` |

Names like `orders` and `shipments` are **resource names**. `GET`, `POST`, or `PATCH` are **HTTP-layer operations**. Keeping the two roles separate makes paths predictable without having to invent unique names for every verb-noun combination.

This is a common design guideline for resource-oriented HTTP APIs, **not a rigid rule banning action endpoints across all HTTP APIs**. Domains such as funds transfers, document signing, or identity verification may need a dedicated command model. In such cases, design intentionally and document the semantics clearly in the contract, rather than letting naming evolve haphazardly.

## 2. Start from business vocabulary, not database table names

To name paths, first establish a **shared glossary** between domain stakeholders and integration engineers. In an e-commerce example:

| Business term | Meaning | Suggested resource name |
| --- | --- | --- |
| Customer | Purchasing entity with independent identity | `customers` |
| Order | Commitment to purchase items, with its own lifecycle | `orders` |
| Order item | An item and quantity inside an order | `items` within order context |
| Fulfillment request | Work to prepare goods for dispatch | `fulfillments` or agreed domain name |
| Shipment | Delivery unit with its own code and lifecycle | `shipments` |
| Payment | A payment transaction or payment intent | `payments` |
| Invoice | Accounting document with its own issuance rules | `invoices` |

The names in the table are **illustrative**. A domain might call `fulfillment` `dispatch` or `warehouse-release`; what matters is that each name is consistently defined and distinguished from adjacent concepts.

### Business boundaries: identical names do not guarantee identical meanings

The sales system has "orders"; the purchasing system also has "purchase orders". Putting both under `/orders` without distinction can confuse clients about models and access rules.

Consider:

~~~text
/v1/sales-orders/{salesOrderId}
/v1/purchase-orders/{purchaseOrderId}
~~~

or splitting into separate domain APIs:

~~~text
https://sales-api.example.com/v1/orders/{orderId}
https://procurement-api.example.com/v1/orders/{orderId}
~~~

Both approaches can make sense. Choose based on **who owns the domain, who uses the API, which data shares lifecycles and permission policies**, rather than mirroring the number of backend microservices.

A "bounded context" in domain modeling explains why two orders in two contexts do not necessarily share schemas, IDs, or statuses. However, there is no need to copy every internal implementation boundary directly into path prefixes. If clients treat them as one unified contract, exposing microservice names like `/order-service-v2` or `/db-order` can hurt stability during refactoring.

### Distinguishing resources, attributes, and actions

Three helpful questions:

1. **Is there an object needing long-term identification?** If yes, consider a dedicated resource like `order`.
2. **Is this merely data describing the object?** If yes, keep it as an attribute: `status`, `totalAmount`, `customerId`.
3. **Is this an action or a request with its own lifecycle?** "Confirm order" can be a state transition; "cancellation request needing approval" can become a `cancellation` resource.

Having an `order_status_history` table in the database does not automatically require publishing `/order-status-histories`. Conversely, if partners genuinely need to query event-by-event status history, an `/orders/{orderId}/status-events` collection may accurately reflect the business need.

## 3. Path naming conventions should be locked early

Consistent conventions help consumers infer new paths from ones they already know.

| Aspect | Suggested convention | Example |
| --- | --- | --- |
| Collection name | Use plural nouns | `/orders`, `/shipments` |
| Specific resource name | Collection followed by ID | `/orders/{orderId}` |
| Lowercase | Prefer lowercase for fixed path segments | `/purchase-orders` |
| Multi-word nouns | Use hyphens when needed | `/order-items`, `/payment-methods` |
| ID variables in docs | Use descriptive type-matched names | `{orderId}`, `{shipmentId}` |
| Underscores | Avoid mixing arbitrarily with hyphens | Do not alternate `/order_items` and `/order-items` |
| Abbreviations | Use only when standardized and clear | `/skus` if SKU is standard terminology |
| Singleton paths | Noun for a single context-unique object | `/users/{userId}/preferences` |
| API version | One consistent strategy if path-versioned | `/v1/orders` |
| Trailing slash | Define one canonical form | Standardize `/orders` rather than mixing `/orders/` |

**Plurals are a readability convention, not a mandatory HTTP property.** What must be protected is the **predictability and compatibility of published paths**. For uncountable concepts or singletons, different phrasing can be chosen with clear documentation.

### Contract-wide consistency

Example of an inconsistent design:

~~~text
/api/Order/create
/api/customer/getById/{id}
/v2/Shipment_List
/api/orders/{id}/deleteOrder
~~~

Consumers cannot deduce general rules for casing, singular/plural, abbreviations, or verb usage. A more consistent path set:

~~~text
/v1/customers/{customerId}
/v1/orders
/v1/orders/{orderId}
/v1/shipments
/v1/shipments/{shipmentId}
~~~

The contract must also align **how domain names appear in JSON**. If paths use `purchase-orders` while bodies and docs sometimes call the resource `procurementTicket`, consumers will be confused. Path and JSON field names do not have to share casing styles, but they must have an explicit terminology mapping.

### Avoid names overly tied to current point-in-time details

Names like `/new-orders`, `/old-customers`, `/completed-invoices` can become inaccurate as states change. To list completed orders, typically use:

~~~http
GET /v1/orders?status=completed HTTP/1.1
~~~

Each order retains the URI `/v1/orders/{orderId}`. Only elevate a "status" into a separate resource name if it genuinely represents a distinct business concept with its own identity and lifecycle.

## 4. Distinguishing collection, item, and query paths

Three path patterns are related yet serve different purposes:

| Pattern | Example | Answers the question |
| --- | --- | --- |
| Collection | `/v1/orders` | Which orders exist within the API scope? |
| Single item | `/v1/orders/ord_517` | Which order is this? |
| Filtered collection | `/v1/orders?customerId=cus_104&status=confirmed` | Which orders satisfy the conditions? |

A parameterized query **does not create new IDs for items**; it only selects a subset or view of the collection.

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "ord_517",
      "status": "confirmed",
      "links": { "self": "/v1/orders/ord_517" }
    },
    {
      "id": "ord_518",
      "status": "confirmed",
      "links": { "self": "/v1/orders/ord_518" }
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "example-opaque-cursor"
  }
}
~~~

Clients use `links.self` or IDs to re-fetch a specific order. The `status=confirmed` filter should not be stored as "the order's address" because the status can change.

### Path, query, and body serve different purposes

| Location | Used for | Example | Notes |
| --- | --- | --- | --- |
| Path | Identifying resources or required identity context | `/orders/ord_517` | Stable ID, without unnecessary sensitive data |
| Query | Filtering, searching, sorting, pagination, or representation options | `/orders?status=confirmed&limit=20` | Defaults and valid filters must be clear |
| Body | Create/update content or complex payloads | JSON containing `customerId`, `items` | Validated against schema and business rules |
| Header | Interaction metadata, auth, preconditions, content negotiation | `Authorization`, `If-Match` | Do not put tokens in queries instead of auth headers |

There is no absolute technical rule that "long data always belongs in the body" or "every filter must be a query": consider HTTP methods, cacheability, URL length, and system handling. However, for standard collection reads, **query parameters are the clearest choice for filtering and pagination**.

### Scope-dependent IDs

If `orderId` is unique across the entire API, `/orders/{orderId}` can directly identify an order. If `itemId` is only unique **within an order**, both IDs are needed:

~~~text
/v1/orders/ord_517/items/itm_02
~~~

Thus, **identifier scope** determines whether the parent belongs in the path. Do not automatically put every database foreign key into URIs.

## 5. What is business scope and why express it deliberately?

Business scope answers: **"Within what boundary do an object's identity, lifecycle, and access permissions make sense?"**

Examples of scopes that may exist:

- **Service-wide:** shipment code `shp_82` is unique across the entire platform.
- **Per-organization:** internal ticket number `42` is only unique within organization `org_a`.
- **Per-project:** task code `T-17` is only unique within project `prj_9`.
- **Per-parent object:** `itm_02` is only unique within order `ord_517`.
- **Per signed-in user:** collection `/me/notifications` represents the caller's own notifications, requiring no user ID in the URI under this context.

A URI should reflect scope **when that scope is part of identity or a stable access model**, rather than merely passing a convenient parameter.

### Three typical identifier patterns

**A. API-wide global ID**

~~~text
GET /v1/shipments/shp_82
~~~

`shp_82` identifies the shipment independently of region, warehouse, or organization. If the handling warehouse changes, the URI stays valid. Organization and warehouse info are checked/displayed via attributes or relationships.

**B. ID unique only within an organization**

~~~text
GET /v1/organizations/org_a/documents/doc_42
~~~

Assuming `doc_42` is only unique within `org_a`, the pair (`organizationId`, `documentId`) identifies the document. If a document might transfer between organizations while keeping the same identity, consider issuing a **global ID** and using `/documents/{documentId}` as the canonical URI.

**C. Child ID meaningful only within parent**

~~~text
GET /v1/orders/ord_517/items/itm_02
~~~

Order items are managed within the order; if two orders both contain `itm_02`, there is no ambiguity because `orderId` forms part of the identity.

There is no "one ID style for all APIs". What must be published are **uniqueness scope, ID issuer, mutability/reusability, and canonical URI**.

### Choosing how to represent tenant or organization

Two common choices:

~~~text
/v1/organizations/{organizationId}/orders/{orderId}
/v1/orders/{orderId}
~~~

The first makes the organization explicit in the path and can fit if order IDs are **unique only per organization** or operations belong to a selected organization context. The second fits when orders have global IDs and are referenced by multiple systems independently of the organization.

**Do not put tenant in the path merely as a substitute for authorization.** Even with `/organizations/org_a/orders/ord_517`, the server must verify the caller has permissions in `org_a` and on `ord_517` itself. Never trust that users only send `organizationId` values they are allowed to access.

Similarly, if tenant is derived from a token or host, prevent scenarios where host, token, and path supply conflicting tenants and the backend arbitrarily picks one. The contract needs validation rules, rejection of mismatches, and cross-tenant access prevention.

## 6. Nest paths by ownership and lifecycle, not org charts

A parent-child relationship usually makes sense if:

1. The child's ID is only unique within the parent.
2. The child has no independent meaning or standalone access outside the parent.
3. The child's lifecycle is tightly bound to the parent.
4. API consumers typically manipulate the child in the parent's context.

Examples:

~~~text
/v1/orders/{orderId}/items/{itemId}
/v1/projects/{projectId}/tasks/{taskId}
~~~

In these two examples, the child sits under the parent along a meaningful business boundary. Conversely, an overly long chain like:

~~~text
/v1/companies/{companyId}/regions/{regionId}/warehouses/{warehouseId}/orders/{orderId}/shipments/{shipmentId}
~~~

often exposes too many mutable relationships. A shipment might switch warehouses or fulfill parts of multiple orders; if the shipment itself has an independent ID and lifecycle, `/v1/shipments/{shipmentId}` is more durable. Relationships to warehouses/orders are expressed through attributes or links.

### Decision flowchart

~~~mermaid
flowchart TD
    A["Concept to expose as API"] --> B{"Has independent identity and lifecycle?"}
    B -->|"Yes"| C["Consider top-level URI<br/>/shipments/{shipmentId}"]
    B -->|"No, depends on parent"| D{"ID meaningful only within parent?"}
    D -->|"Yes"| E["Sub-resource<br/>/orders/{orderId}/items/{itemId}"]
    D -->|"No"| F["Consider embedding in representation<br/>or standalone URI"]
    C --> G["Represent relationships via ID/links"]
    E --> H["Check permissions on parent and child"]
    F --> G
~~~

This is decision guidance, not a mandatory formula. A top-level resource can still support a nested path as a **convenience browsing route**, provided the canonical URI is clearly defined.

### Distinguishing "sub-collection" from "owned resource"

~~~text
GET /v1/customers/cus_104/orders
GET /v1/orders?customerId=cus_104
~~~

These two endpoints can both provide "a customer's orders" without proving that each order's identity depends on the customer. If customers are merged or management ownership transfers, `/orders/{orderId}` can remain the order's canonical URI. The sub-collection `/customers/{customerId}/orders` is a **relationship view**, not necessarily where a distinct identity is created.

When providing multiple access routes, return the same `links.self` for the same order, and clearly decide whether creation via `POST /customers/{customerId}/orders` is supported or only `POST /orders`. Do not create multiple write paths with unintentionally differing business rules.

## 7. Choosing a canonical URI when a resource has multiple access paths

A **canonical URI** is the URI defined by the contract as the stable address for referencing a resource. An API may have aliases or context-specific collections, but clients need a unified reference point for storing IDs, linking, and reconciliation.

An illustrative orders API:

~~~http
GET /v1/customers/cus_104/orders HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "ord_517",
      "customerId": "cus_104",
      "links": {
        "self": "/v1/orders/ord_517"
      }
    }
  ]
}
~~~

The per-customer collection still points back to `/v1/orders/ord_517`. If the API also supports `GET /v1/customers/cus_104/orders/ord_517` as an alias, define whether it returns the same representation, how customer-order membership is checked, and what happens when the order no longer belongs to that customer. Do not leave clients guessing which endpoint is "real".

### When URIs can change, have an explicit policy

If a resource genuinely changes identity or scope, a migration process is needed. This can include old-to-new ID mapping, version announcements, link updates, supporting old URIs during a transition window, and redirect policies where appropriate. **Do not assume all API clients follow redirects safely**, especially for methods with bodies or signed requests; redirect and method behavior must be tested for specific clients.

A preventative approach is usually more effective: **do not place mutable attributes in identifying URIs**. Email, display name, processing status, warehouse location, and owning unit typically belong in the resource representation.

## 8. Business verbs: when to use resources vs. dedicated operations

Nouns in paths promote consistent design, but that does not mean every behavior is a free-form field update.

For example, confirming an order can be expressed as:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-3"

{ "status": "confirmed" }
~~~

If the contract permits status updates this way, the server must still verify **who is allowed to confirm, whether the prior state is valid, whether inventory suffices, and other business rules**. Clients cannot arbitrarily assign any `status` value simply because the field appears in JSON.

### Actions with their own lifecycle: modeling requests as resources

If an "order cancellation request" has its own reason, approver, submission time, processing state, and outcome, it is a good candidate for a business resource:

~~~http
POST /v1/orders/ord_517/cancellations HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "reason": "customer_request"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/ord_517/cancellations/can_91

{
  "id": "can_91",
  "orderId": "ord_517",
  "status": "pending",
  "links": {
    "self": "/v1/orders/ord_517/cancellations/can_91"
  }
}
~~~

Here `cancellation` has identity and lifecycle. `202 Accepted` means the server accepted the request for processing, **not that the order has been cancelled**. The client tracks `/cancellations/can_91` and updates its business state only according to published status.

However, **not every verb should become a separate "request" resource table**. If it is a small, immediate transition with no need for independent tracking, update rules on the primary resource may suffice. If the API uses command endpoints like `POST /orders/{id}:confirm` or `POST /orders/{id}/confirm`, treat it as a **deliberate design choice**, documenting effects, idempotency, errors, and naming rules; avoid mixing inconsistent command styles.

### Business language matters more than superficial nouns

Names like `/actions`, `/operations`, or `/do-tasks` look like nouns yet **fail to describe the business concept**. If payment is an object with history, `/payments/{paymentId}` usually carries clearer meaning than `/actions/{actionId}`.

Similarly, do not use `/orders/{id}/status` as a "sub-object" merely to create another endpoint if `status` is a simple order attribute. Only introduce a dedicated endpoint when justified by lifecycle, permissions, performance, or read/write models documented in the contract.

## 9. Designing paths for relationships between resources

A relationship may be merely a reference attribute or a resource with its own lifecycle.

For example, an order referencing a customer:

~~~json
{
  "id": "ord_517",
  "customerId": "cus_104",
  "links": {
    "self": "/v1/orders/ord_517",
    "customer": "/v1/customers/cus_104"
  }
}
~~~

There is no need to create `/order-customer-relationships/{id}` if "order belongs to customer" is simply a reference attribute.

Conversely, if an employee joins a project with a role, effective date, approver, and separate status, **membership** can be a resource:

~~~text
/v1/project-memberships/{membershipId}
/v1/project-memberships?projectId={projectId}
/v1/projects/{projectId}/members
~~~

`/project-memberships/{membershipId}` identifies a specific participation relationship; `/projects/{projectId}/members` may be a list of participating **users**. These two collections do not necessarily share the same item type. Clarify which objects are returned and the canonical URI of each item.

### Many-to-many relationships do not require endless nested paths

One order has many shipments; one shipment may consolidate items from multiple orders. The design:

~~~text
/v1/orders/{orderId}
/v1/shipments/{shipmentId}
/v1/shipments?orderId={orderId}
~~~

is usually easier to manage than nesting shipment-identifying paths deep under orders. `/orders/{orderId}/shipments` can be added for browsing if genuinely helpful, while each shipment retains `/shipments/{shipmentId}` as its canonical URI when shipment IDs are independent.

## 10. End-to-end example: sales, warehouse, and shipping

An integration model might include:

~~~mermaid
flowchart LR
    C["Customer<br/>cus_104"] -->|"places"| O["Order<br/>ord_517"]
    O -->|"contains"| I["Order Item<br/>itm_01"]
    O -->|"fulfilled by"| F["Fulfillment<br/>ful_73"]
    F -->|"produces"| S["Shipment<br/>shp_82"]
    O -->|"has transaction"| P["Payment<br/>pay_32"]
~~~

A proposed path set:

| Resource | Canonical URI | Scope rationale |
| --- | --- | --- |
| Customer | `/v1/customers/{customerId}` | Customer has independent identity |
| Order | `/v1/orders/{orderId}` | Global ID, independent of status and assignee |
| Order item | `/v1/orders/{orderId}/items/{itemId}` | Item only has an ID within the order |
| Fulfillment | `/v1/fulfillments/{fulfillmentId}` | Has its own workflow and ID, referenceable from many places |
| Shipment | `/v1/shipments/{shipmentId}` | Tracked independently of order and warehouse |
| Payment transaction | `/v1/payments/{paymentId}` | Has its own outcome and lifecycle |
| Orders by customer | `/v1/orders?customerId={customerId}` | Collection query, creates no new order URIs |
| Shipments by order | `/v1/shipments?orderId={orderId}` | Relationship view of shipments collection |

### Flow for creating and referencing an order

The sales system creates an order:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: order-pos-20261127-157

{
  "customerId": "cus_104",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517

{
  "id": "ord_517",
  "customerId": "cus_104",
  "status": "draft",
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

The warehouse system reads the order by its stored URI:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_517",
  "status": "confirmed",
  "items": [
    {
      "id": "itm_01",
      "sku": "SKU-RED-01",
      "quantity": 2
    }
  ]
}
~~~

Then creates a warehouse fulfillment:

~~~http
POST /v1/fulfillments HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "orderId": "ord_517",
  "warehouseId": "wh_03"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/fulfillments/ful_73
Content-Type: application/json

{
  "id": "ful_73",
  "orderId": "ord_517",
  "warehouseId": "wh_03",
  "status": "pending"
}
~~~

Later, if dispatch shifts from `wh_03` to `wh_07` per business rules, **the fulfillment remains `ful_73`** if it is the same processing attempt; it does not need a new URI just because `warehouseId` changed. If the business creates a completely new fulfillment attempt, the server issues a different ID and history rules must be clear.

The `Idempotency-Key` header in the example is an **illustrative API convention**, requiring definition of scope, retention period, and behavior when sending the same key with a different payload. It helps clients avoid creating two orders during network interruptions, but does not appear automatically simply from choosing noun-based paths.

## 11. Designing resources around permission scope and multi-tenancy

Paths can contain `organizationId`, `workspaceId`, or `projectId`, yet **identification purpose and authorization purpose must be clearly separated**.

For example:

~~~text
GET /v1/organizations/org_a/projects/prj_9
~~~

If `prj_9` is unique across the platform, nesting under `org_a` may merely indicate context. When a project transfers organizations, the URI could change even though the project remains the same object. An independent canonical URI like `/projects/prj_9` can be more durable.

If `prj_9` is only unique within `org_a`, a path with `organizationId` may be a required part of identity. Publish this clearly, especially when integrating across multiple organizations.

### Permission checks must rely on the actual resource

Suppose the caller's token only grants read access to `org_a` orders. The client tries:

~~~http
GET /v1/organizations/org_b/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
~~~

The server must not treat `organizationId` in the URL as proof of caller permission. It must verify the token, the organization actually owning the order, ID relationships, roles, and granted scopes. Guessing an ID does not grant permission to read that object.

Depending on policy, the API can return `403 Forbidden` or `404 Not Found` to avoid disclosing the resource's existence. Rules must be consistent and documented in the contract. This prevents **Broken Object Level Authorization (BOLA/IDOR)** vulnerabilities common when APIs put IDs in paths.

### Special paths scoped to caller identity

`/v1/me/profile` or `/v1/me/notifications` can be convenient when the API has an authenticated user context. This is a **path relative to the current principal**; callers should not assume it is a durable canonical URI of the profile for another system to store as a reference. When long-term links are needed, the contract can return canonical URIs like `/users/{userId}` where security policy permits.

Do not place emails, document numbers, tokens, or secrets in paths/queries unnecessarily: URIs often appear in access logs, browser history, metrics, tracing, and traverse multiple proxies.

## 12. Special characters and path compatibility

A clean path without data-encoding rules can still cause bugs.

Suppose a business document code is `A/B+2026`. If placed directly:

~~~text
/v1/documents/A/B+2026
~~~

the router may parse it as two path segments. When passing a value inside a segment, clients must **percent-encode per component**:

~~~text
/v1/documents/A%2FB%2B2026
~~~

However, some gateways or routers reject `%2F` or decode it into a slash before forwarding the request. Hence **the durable design solution** is usually issuing an opaque ID like `doc_721` and keeping the business code in a `documentCode` attribute.

Rules to standardize:

- Use **UTF-8** for Unicode data; percent-encode necessary bytes inside URI components.
- Do not encode the entire URL as a single data string, as `/`, `?`, `&`, and `=` serve syntactic roles.
- Distinguish `+` in query form encoding (which can mean space) from a literal plus sign (`%2B`).
- Avoid double decoding: `%252F` can turn into `%2F` and then `/` after two decodes, altering routing.
- Avoid IDs based on display names, file paths, or strings containing `.`/`..` without unified normalization/security rules.
- Specify whether paths are case-sensitive. Per URI syntax, paths can be case-sensitive; **do not alter ID casing automatically**.
- Standardize trailing slash handling and URI redirects, if any.

From a contract perspective, do not rely on libraries or proxies "auto-fixing" paths. Clients build URIs with proper serializers; servers use uniform parsers and validation; gateways, routers, and applications must be tested for compatibility.

## 13. HTTP methods, errors, and limits affecting path design

Meaningful paths help select methods, yet **do not replace documenting HTTP behavior**.

| Interaction | Example | Common responses |
| --- | --- | --- |
| Read single item | `GET /v1/orders/ord_517` | `200 OK` with representation |
| Read collection | `GET /v1/orders` | `200 OK`, list and pagination |
| Create item | `POST /v1/orders` | `201 Created`, `Location` if created immediately |
| Replace per contract | `PUT /v1/orders/ord_517` | `200 OK` or `204 No Content` on success |
| Partial update | `PATCH /v1/orders/ord_517` | `200 OK` or `204 No Content` |
| Delete/remove per contract | `DELETE /v1/orders/ord_517` | `204 No Content` or appropriate status |
| Accept long-running request | `POST /v1/orders/ord_517/cancellations` | `202 Accepted` and tracking URI |

An API may **not support** `PUT` or `DELETE` on orders if business rules forbid it. The table only illustrates common interactions.

When naming and scoping paths, define errors:

- `400 Bad Request` when path or query parameters violate conventions.
- `401 Unauthorized` when valid authentication is absent; `403 Forbidden` when permissions are insufficient.
- `404 Not Found` when resource does not exist or is hidden by policy.
- `409 Conflict` when creating duplicate relationships or an action conflicts with current state.
- `412 Precondition Failed` when ETag and `If-Match` no longer match in conditional updates.
- `429 Too Many Requests` or `503 Service Unavailable` when rate limiting or handling outages.

For large collections, support filtering, sorting, pagination, and item limits. A nice URI like `/orders` does not mean returning millions of orders in a single call. If queries are complex and slow to compute, consider search/report job resources as genuinely needed, rather than creating dozens of separate paths for individual filters.

## 14. Stability, versioning, and extensibility

Paths are contracts hardcoded by clients into source code and data; changing them can cause failures even if the JSON schema stays unchanged.

Changes that usually **do not require changing canonical URIs**:

- Adding optional response fields, when older clients are instructed to ignore unknown fields.
- Adding optional query parameters with defaults preserving old behavior.
- Changing database structure, moving microservices, or splitting internal queues.
- Adding convenience read paths by relationship, provided canonical URIs remain unchanged.
- Adding new resources like `/returns` and `/return-items` with clear contracts.

Changes that **can break the contract**:

- Changing `/orders/{orderId}` to `/customer-orders/{orderId}` without a migration strategy.
- Changing `orderId` definition from global ID to per-tenant ID.
- Changing `/members` path meaning from a list of users to a list of memberships with a different schema.
- Turning an independent resource into a child resource requiring an organization prefix, forcing clients to supply another ID.
- Changing casing, percent-encoding, or trailing-slash rules so old URIs are rejected.

### Keeping version scope consistent

If an API opts for URI versioning:

~~~text
/v1/orders/{orderId}
/v2/orders/{orderId}
~~~

define when a new version is needed, the support window for old versions, and migration steps. Do not create a new version just because the backend changed. Also do not "silently" alter path semantics within the same version if existing clients rely on prior definitions.

Versioning can also use headers/media types; the `/v1` path is just **one strategy**. For API consumers, what matters is knowing which paths and semantics are supported.

### Preventing uncontrolled aliases

If the same resource has multiple write paths:

~~~text
POST /v1/orders
POST /v1/customers/{customerId}/orders
POST /v1/organizations/{organizationId}/orders
~~~

check whether they use **the exact same order-creation rules, deduplication, authorization, and ID issuance** or differ by business purpose. Without a clear need, publish a single canonical creation path and use queries/context collections for listing needs.

## 15. Practical workflow to build a path set from a business brief

Suppose the requirement is: "Sales staff create orders for customers; warehouse dispatches batches; one order has multiple shipments; customers can request returns per item."

**Step 1 — Finalize terminology and lifecycles.** Identify `order`, `order-item`, `fulfillment`, `shipment`, `return-request`. Distinguish return requests from refund slips or refund events.

**Step 2 — Determine ID scopes.** `orderId`, `shipmentId` can be independent; `itemId` is unique only within an order. If `returnRequestId` is system-wide unique, it need not sit under orders for its canonical URI.

**Step 3 — Define collections and items.**

~~~text
/v1/orders
/v1/orders/{orderId}
/v1/orders/{orderId}/items
/v1/orders/{orderId}/items/{itemId}
/v1/fulfillments
/v1/fulfillments/{fulfillmentId}
/v1/shipments
/v1/shipments/{shipmentId}
/v1/return-requests
/v1/return-requests/{returnRequestId}
~~~

**Step 4 — Define links.** `shipment` can carry `orderIds` or appropriate links; `return-request` references `orderId` and `itemIds`. Without exclusive ownership, use IDs/links instead of deeply nested paths.

**Step 5 — Add browsing and filtering.**

~~~text
GET /v1/orders?customerId=cus_104&status=confirmed
GET /v1/shipments?orderId=ord_517
GET /v1/return-requests?orderId=ord_517
~~~

**Step 6 — Define interactions and errors.** For each endpoint, document methods, request/response, status codes, permissions, idempotency, validation, and update preconditions.

**Step 7 — Evaluate hypothetical changes.** If an order switches warehouses, a customer renames, an order splits shipments, or an organization restructures, which canonical URIs remain valid? If a path is valid only when volatile attributes stay unchanged, reconsider it.

**Step 8 — Test with integrators.** Ask engineers who did not design the API to guess URIs for common operations; if they constantly have to guess whether `/delivery`, `/shipping`, or `/shipment` is right, the vocabulary and conventions are not clear enough.

### Mapping table from initial API to a more stable contract

| Initial path | Issue | Option to consider |
| --- | --- | --- |
| `GET /getOrdersOfUser?email=...` | Verb in path, email is mutable and potentially sensitive | `GET /orders?customerId=...` |
| `POST /newSalesOrder` | Does not follow resource collection convention | `POST /orders` |
| `GET /orders/confirmed/{id}` | Volatile state embedded in identifying URI | `GET /orders/{id}` |
| `GET /orderItems/{itemId}` | Line item ID only unique per order | `GET /orders/{orderId}/items/{itemId}` |
| `GET /warehouses/{warehouseId}/shipments/{shipmentId}` | Shipment can switch warehouses; ID is global | `GET /shipments/{shipmentId}` |
| `POST /cancelOrderNow` | Does not model approval-based cancellation | `POST /orders/{orderId}/cancellations` if cancellation request has lifecycle |
| `GET /data/all` | Unclear resource, scope, and data load | Domain-scoped collections with filtering/pagination |

Proposals must be verified against business requirements. Do not mechanically alter all legacy endpoints, as published paths may require compatibility support during migration.

## 16. Easy-to-make misconceptions

| Misconception | Risk | How to handle |
| --- | --- | --- |
| "Paths must always include the full parent-child chain" | Long paths that break when orgs/relationships change | Nest only when child identity/lifecycle depends on parent |
| "Making every segment plural is RESTful enough" | Pretty names yet meanings and permissions remain vague | Document resources, methods, schemas, errors, and states |
| "Tenant in URI means no need to check permissions" | BOLA/IDOR and cross-tenant access | Authorize by token, resource, and ID relationships |
| "Every filter needs its own endpoint" | Path explosion and hard maintenance | Use structured queries and limits |
| "Every action must be `/verb`" | Unpredictable paths mixing nouns and verbs | Use methods or lifecycle-bearing request resources |
| "Every action must create a new request resource" | Over-modeling and extra complexity | Only create dedicated resources when ID/history/tracking is needed |
| "Records with foreign keys must nest under parent" | Mirrors database instead of business contract | Evaluate lifecycle, IDs, and referencing patterns |
| "Same ID can have many equal URIs with no cost" | Harder caching, signing, reconciliation, and bookmarking | Pick canonical URI and specify aliases |
| "Renaming a microservice lets us change paths" | Breaks external clients unrelated to internals | Keep API boundary stable across refactoring |
| "Customer name, status, email make readable IDs" | Changing attributes alters addresses or leaks data | Use stable IDs and keep attributes in representations |
| "Encoded slashes always pass every proxy" | Misrouted or blocked | Use opaque IDs; test parsers/gateways |
| "GET empty collection must return 404" | Clients struggle to distinguish empty sets from wrong URIs | Usually return `200 OK` with an empty array per contract |

## 17. Pre-publication path review checklist

- [ ] Each collection carries a clear **business concept** name, independent of functions or DB tables.
- [ ] Lowercase, plural nouns, hyphens, ID variables, and trailing slash rules are consistently applied.
- [ ] Collection URIs, item URIs, and filter/pagination queries are distinguished.
- [ ] Uniqueness scope and immutability of each ID are defined.
- [ ] Sub-resources are nested for justified scope/lifecycle reasons, not every foreign key or org tier.
- [ ] Each resource has a canonical URI; convenience relationship paths do not create conflicting identities.
- [ ] Volatile statuses, emails, display names, and warehouse locations are excluded from identifying URIs unless genuinely stable keys.
- [ ] Business actions are modeled consistently; async requests have tracking URIs and statuses where needed.
- [ ] Authorization is checked on each resource and tenant, independent of the caller knowing the ID.
- [ ] Path/query data is component-encoded properly; Unicode, slashes, and percent-encoding behave consistently through gateways.
- [ ] Every endpoint has appropriate methods, schemas, error codes, deduplication rules, and update preconditions.
- [ ] Versioning, alias/redirect, ID change, and client migration policies are published.
- [ ] Filtering, pagination, caching, and load limits fit real integration needs.

## 18. Scenario-based self-practice

**Scenario 1.** A project has a system-wide unique ID `prj_9`. The project can move from organization `org_a` to `org_b`. Which canonical URI should be chosen?

A. `/organizations/org_a/projects/prj_9`  
B. `/projects/prj_9`  
C. `/organizations/org_b/projects/prj_9`

**Hint:** B is generally more durable because the project ID is independent of the organization relationship. To list an organization's projects, use `GET /projects?organizationId=org_a` or a context collection, ensuring tenant/org authorization checks.

**Scenario 2.** Each invoice has number `0015` unique only within each branch, and that number is guaranteed never to change. Can `/invoices/0015` be used as the URI?

**Hint:** It cannot be treated as API-wide unique if multiple branches share the same number. Either include `branchId` as part of identity scope or issue a global invoice ID and keep the branch number as an attribute.

**Scenario 3.** A client wants to view all shipments of order `ord_517`. Must `orderId` be placed in the canonical URI of every shipment?

**Hint:** No. `GET /shipments?orderId=ord_517` can be used for querying and `GET /shipments/{shipmentId}` for an independent shipment; an optional nested path is just a browsing route.

**Scenario 4.** An employee requests an order cancellation that may take two days for approval and has a case code. Should you create `POST /cancelOrder` or a resource type?

**Hint:** A cancellation request resource like `/orders/{orderId}/cancellations` has a clear business rationale: each request has an ID, status, and tracking URI. Avoid returning "cancelled" immediately when only accepted for processing.

**Scenario 5.** A project management system calls `GET /projects/prj_9/tasks?status=open`, then a manager changes a task from `open` to `closed`. Which URI should be saved to reference the task?

**Hint:** The canonical URI of the task itself, e.g., `/projects/prj_9/tasks/t_17` if task IDs are unique only per project, or `/tasks/t_17` if global. Do not use the status-filtered list URI.

## Summary

A good API path answers **"what business resource is this?"**, **"within what scope is the ID meaningful?"**, and **"does the URI remain valid when state or relationships change?"**. Use **consistent nouns** for resources, **HTTP methods** for interactions, **queries** for filtering, and **nested paths** when identity scope or lifecycle genuinely depends on a parent object. Combined with canonical URIs, permission checks, encoding rules, error handling, and compatibility policies, the path hierarchy becomes a stable part of the integration contract between independent systems.
