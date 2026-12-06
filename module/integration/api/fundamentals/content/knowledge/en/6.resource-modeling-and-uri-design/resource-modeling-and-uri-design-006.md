# Representing Relationships via Path Nesting, References, and Links

## 1. Why are relationships between resources part of the API contract?

A sales system manages **orders**, **order items**, **customers**, and **shipments**. A partner application may need to read an order with its line items, look up the order's customer, or view all shipments currently in delivery. Designing `GET /orders/{id}` alone is insufficient: callers also need to know **which resources relate to which and how to navigate from one object to another**.

For example, order `ORD-5831` has three line items and two shipments, belonging to customer `CUS-91`. Those relationships can be expressed via:

1. **Nested URI:** placing parent resource context in the path, such as `/orders/ORD-5831/items`.
2. **ID reference:** the response includes `customerId: "CUS-91"` or `orderId: "ORD-5831"` so callers can correlate data.
3. **Link:** the response publishes paths/URLs with relationship names, such as `links.shipments` pointing to the order's shipment collection.

These three approaches **can be combined** within the same API. They are public interface design choices and do not automatically dictate which tables store the data or which internal services handle it.

| Question | Impact on design |
| --- | --- |
| Is the relationship one-to-one, one-to-many, or many-to-many? | Determines whether a reference field, sub-collection, or dedicated relationship resource is needed |
| Does the related object have an independent identity and lifecycle? | Helps choose the canonical URI and path nesting depth |
| Does the caller only need **the ID**, need to **read details**, or need to **modify the relationship**? | Determines schemas, links, and endpoints to expose |
| Could there be thousands of related objects? | Requires pagination instead of embedding the entire list |
| Are access permissions for parent and child identical? | Requires enforcing authorization per resource and per operation |
| Can the link/relationship change over time? | Requires update rules, error handling, caching, and compatibility |

In the **Resource Modeling and URI Design** chapter, the goal is to turn business relationships into a **meaningful navigation and access contract** for API consumers. This decision must be weighed alongside HTTP, consistency, security, reliability, and integration performance.

## 2. Start from the business relationship model

Before picking URLs, determine **what the resources are** and **what the relationships mean**. Do not automatically turn every database table or foreign key into an endpoint.

Suppose:

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : "places"
    ORDER ||--|{ ORDER_ITEM : "contains"
    ORDER ||--o{ SHIPMENT : "shipped via"
    SHIPMENT ||--|{ SHIPMENT_ITEM : "contains"
    ORDER_ITEM ||--o{ SHIPMENT_ITEM : "allocated to"
```

The diagram illustrates:

- A customer can place many orders. Customers have their own identity and do not disappear simply because an order is cancelled.
- An `order item` usually only makes sense within **exactly one order**. It may use an ID unique only within the order scope.
- A `shipment` has its own ID, status, and lifecycle, and may be used by a shipping system or another service. Orders and shipments are related, yet a shipment is not necessarily a simple "sub-field" of an order record.
- A line item can be allocated across multiple shipments if an order is split; a shipment can also contain multiple line items. This relationship may need an **allocation resource** carrying a quantity attribute.

The diagram describes the business domain; it **does not force the API to use SQL or exactly five tables**. The API model must express what external callers are permitted to view and manipulate.

### 2.1. Distinguishing resources, relationships, and representations

A **resource** has an identity that clients use for referencing. A **relationship** describes how one resource connects to another. A **representation** is the data returned by the API at a point in time, typically in JSON.

An order can have the relationship "belongs to customer CUS-91", even if the `GET /orders/ORD-5831` response contains only `customerId`. Omitting the full embedded customer object in JSON **does not mean the relationship does not exist**. Conversely, embedding `customer` in a response does not necessarily turn the customer into a resource whose existence depends on the order.

Relationships should be clearly specified:

| Relationship type | Example | Additional questions |
| --- | --- | --- |
| One-to-one / optional | An order may have one current invoice | Is an uncreated invoice represented as `null`, an omitted field, or an absent link? |
| One-to-many | An order contains many line items | Do line items have their own IDs? Can they be paginated or edited individually? |
| Many-to-one | Many orders belong to one customer | Does the client just need the customer ID or is it allowed to access the profile? |
| Many-to-many | Many users belong to many projects | Does membership carry extra `role`, `joinedAt`, or status? |
| Contextual or temporal | A shipment is assigned to a carrier at a given time | Who can view old vs. new relationships, and when does a relationship take effect? |

## 3. Nested URIs: when a relationship provides clear context

A **Nested URI** places the identifier of a parent or contextual resource into the path of a related resource.

```http
GET /v1/orders/ORD-5831/items HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

In this example, `/orders/ORD-5831/items` is the collection of line items **belonging to order ORD-5831**, not all line items across all orders. To fetch a single line item:

```http
GET /v1/orders/ORD-5831/items/ITEM-2 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ITEM-2",
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "quantity": 3,
  "unitPrice": 150000,
  "currency": "VND"
}
```

The path helps clients understand the relationship "line item ITEM-2 inside order ORD-5831". It also allows the service to **verify that parent and child IDs actually correspond**, alongside checking access permissions.

### 3.1. When path nesting fits well

Favor path nesting when:

- The child resource **has no independent meaning** or its identity is unique only within the parent resource's scope.
- Clients typically start from the parent resource and want to list or act on its parts.
- The containment/context relationship is stable and defines how consumers identify the object.
- Business rules bind to the parent resource: editing a line item of a `CONFIRMED` order is rejected even if the line item has a valid schema.

For example:

```text
GET    /v1/orders/{orderId}/items
GET    /v1/orders/{orderId}/items/{itemId}
POST   /v1/orders/{orderId}/items
PATCH  /v1/orders/{orderId}/items/{itemId}
DELETE /v1/orders/{orderId}/items/{itemId}
```

These endpoints **do not automatically have to exist together**: the API should only publish operations matching permissions and order lifecycle. For instance, once an order is confirmed, disallow direct line-item edits if the business requires creating a separate adjustment request.

### 3.2. When a nested path is merely a "relationship window"

A shipment may have a canonical URI:

```text
GET /v1/shipments/SHP-9027
```

Yet callers also need to list shipments by order:

```text
GET /v1/orders/ORD-5831/shipments
```

This **does not require** having a second canonical URI `/orders/ORD-5831/shipments/SHP-9027`. The nested endpoint `/orders/{id}/shipments` can serve as **a collection filtered by order context**, while each shipment remains identified via `/shipments/{id}`.

If the service also exposes a nested endpoint for an individual shipment, specify whether it is an **alternative path/alias** or a **different relationship resource**. Two paths returning the same JSON shape do not automatically guarantee equivalent permissions, caching, or versioning. Establish a canonical URI convention so parties do not confuse identity.

### 3.3. Avoid overly deep nesting

The following path often introduces unnecessary coupling:

```text
/v1/customers/CUS-91/orders/ORD-5831/shipments/SHP-9027/events/EVT-8
```

It carries many intermediate identifiers, increases relationship verification complexity, and makes events hard to use when independent lookup is needed. If `EVT-8` has a global ID and separate lifecycle, consider:

```text
GET /v1/shipment-events/EVT-8
GET /v1/shipments/SHP-9027/events
```

There is no HTTP-mandated "maximum two levels" limit. However, **the deeper the nesting, the more you must justify that each level is genuinely required** for identity, context, or access policy. A shorter path is not automatically better if it omits a vital contractual relationship.

## 4. ID references: expressing relationships in data

**ID references** let a resource point to a related object without embedding that object's full representation.

Order example:

```json
{
  "id": "ORD-5831",
  "customerId": "CUS-91",
  "status": "CONFIRMED",
  "itemCount": 3,
  "shipmentIds": ["SHP-9027", "SHP-9028"]
}
```

These fields carry different meanings:

- `customerId` is a **many-to-one** reference from order to customer.
- `shipmentIds` is the list of related shipments **at response time**, though for relationships that can grow large or change frequently, do not default to embedding a full list of IDs.
- `itemCount` is aggregate data, **not a replacement** for the `/orders/{id}/items` collection if clients need individual line items.

Knowing an ID does not mean the caller is allowed to read the corresponding resource. If they may only view orders without reading customer profiles, the API may return a reference code needed for business operations **without granting permission** to call `GET /customers/CUS-91`.

### 4.1. ID stability and scope

A contract must state the scope within which an ID is interpreted:

| Identifier type | Example | Consequence |
| --- | --- | --- |
| API-wide unique | `shipmentId = SHP-9027` | Can identify the shipment via `/shipments/SHP-9027` |
| Unique only within parent | `itemId = 2` in `orderId = ORD-5831` | Requires the **pair** `(orderId, itemId)` to identify the line item |
| Client-generated | `clientOrderId = SHOP-5831` | Needs deduplication rules, identity scope, and server ID reconciliation |
| Third-party issued | `carrierTrackingId = CT-771` | Do not treat automatically as internal resource ID; define namespace clearly |

IDs can be strings, numbers, or other types depending on the API. Defining them as `string` preserves prefixes, leading zeros, and avoids large-number conversion risks in some languages, though **it does not mean every ID must be a string**. What matters is that IDs are stable and never reused with conflicting meanings under the contract.

Clients should not rely on sequential ID ordering to infer permissions, creation times, or object counts. Unpredictable IDs help reduce some scanning attacks, yet **do not replace authorization**.

### 4.2. Specify behavior when relationships do not exist or change

Suppose an order has no shipment created yet. The contract can specify:

```json
{
  "id": "ORD-5831",
  "primaryShipmentId": null
}
```

`null` means there is currently **no primary shipment**; if the field is omitted entirely from the response, clarify whether it is an optional field, hidden due to permissions, or unsupported in an older API version. Do not force clients to guess that `null`, an empty array, and an absent field mean the same thing.

If the shipping carrier changes, `carrierId` may change in the response. The contract must specify which relationships can change, update preconditions, effective timing, and how clients avoid using stale references for sensitive decisions.

### 4.3. Avoid embedding huge lists of IDs

Returning every related shipment in `shipmentIds` could grow to thousands of elements; it bloats order responses and can drift out of sync with separate queries. If callers only need to know whether shipments exist, `shipmentCount` may suffice. To iterate through shipments, use a paginated collection:

```http
GET /v1/orders/ORD-5831/shipments?limit=20 HTTP/1.1
Host: orders.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Illustrative response:

```json
{
  "data": [
    {"id": "SHP-9027", "status": "IN_TRANSIT"},
    {"id": "SHP-9028", "status": "PREPARING"}
  ],
  "nextCursor": null
}
```

For long lists, `nextCursor` can be an opaque value. Ordering, pagination criteria, stability while data changes, listing permissions, and page limits must be published. For example, having no next cursor means there are no more pages **for the query currently executed**, not an implicit guarantee that the relationship will never change later.

## 5. Links: returning navigation alongside data

A **link** tells not only "which object is related" but also **where the caller can go to fetch its representation or perform a published action**. APIs can use relative URIs, absolute URLs, or link structures following specific conventions.

Example response with links:

```json
{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "customerId": "CUS-91",
  "links": {
    "self": "/v1/orders/ORD-5831",
    "items": "/v1/orders/ORD-5831/items",
    "shipments": "/v1/orders/ORD-5831/shipments",
    "customer": "/v1/customers/CUS-91"
  }
}
```

In this illustrative contract:

- `self` points to **the order's canonical URI**.
- `items` and `shipments` point to **related collections**.
- `customer` shows how to request the customer profile, **without proving the client has permission to view that profile**.

The key name `links` and relations like `self`, `shipments` here are **conventions of the example API**. Representation standards like HAL, JSON:API, or other hypermedia media types have their own link structures and semantics. If a specific standard is chosen, follow it faithfully; do not label every JSON containing a `links` field as full JSON:API or HATEOAS.

### 5.1. How do ID references and links differ?

| Aspect | ID reference | Link |
| --- | --- | --- |
| Primary information provided | Identifier of related resource | Location or way to navigate to the relationship/resource |
| When client makes a follow-up call | Often needs to know URL construction rules or lookup endpoints | Can use published URI per contract rules |
| When URI structure changes | ID can stay unchanged; clients manually assembling URLs may break | Server can return new target links, if clients actually follow links |
| When resource is unauthorized to read | ID may still be provided for correlation | Link may be hidden or still returned and denied on access depending on policy |
| Automatically guarantees access? | No | No, unless the link embeds a specially designed authorization mechanism |

You do not necessarily have to pick **one over the other**. Some clients need IDs to store references; others need links for navigation. Yet if both are used, clarify **the source of truth for the relationship** and ensure they never contradict, such as `customerId` pointing to CUS-91 while `links.customer` leads to CUS-17.

### 5.2. Semantic link relations, not just URLs

A response can describe relationships explicitly:

```json
{
  "id": "SHP-9027",
  "links": [
    {"rel": "self", "href": "/v1/shipments/SHP-9027"},
    {"rel": "order", "href": "/v1/orders/ORD-5831"},
    {"rel": "events", "href": "/v1/shipments/SHP-9027/events"}
  ]
}
```

`rel` explains **why** this URI relates to the current resource. The meaning, cardinality, and presence conditions of each relation must be published. For instance, `order` may point to a single order, whereas `events` may be a paginated collection.

If the API includes action links such as `cancel` or `confirm`, the contract must also state **HTTP method, request schema, display conditions, and behavior**. Simply seeing a `confirm` link in a response is not enough to assume it can be invoked with `GET` or will always succeed: the server must still check state and permissions at execution time.

### 5.3. Relative URIs, absolute URLs, and link-following policy

`/v1/orders/ORD-5831` is an **absolute-path reference**, resolved by clients against the API's scheme and authority per URI rules. An absolute URL like `https://orders.example.test/v1/orders/ORD-5831` specifies the origin explicitly. The choice depends on clients, gateway architecture, domains, and multi-environment deployments.

Do not manually concatenate path segments from an ID without proper encoding; if an ID contains special characters, clients must build path segments per URI and endpoint rules. Furthermore, **do not blindly call every URL provided by a response or user input**: server-to-server clients need an origin/destination allowlist policy to avoid sending credentials to untrusted domains or introducing SSRF vulnerabilities. In particular, never forward the current API's bearer token to a different origin without an appropriate authentication agreement.

### 5.4. Links and HATEOAS

**Hypermedia as the Engine of Application State (HATEOAS)** is the idea that clients discover subsequent interactions from links and controls returned in representations, rather than hardcoding every URI and guessing every operation. An API with `links` is a step toward link-driven navigation; actual hypermedia support depends on media types, relations, methods, and how actions are described.

Full HATEOAS is not needed for every integration API. If client and server teams use OpenAPI or a jointly managed SDK, ID references and fixed endpoints can still form a strong contract. What matters is **which rules are committed as stable, whether clients rely on IDs or links, and how changes are communicated**.

## 6. Many-to-many relationships: sometimes the relationship itself is a resource

Suppose a project management platform has resources:

```text
/v1/projects/PRJ-17
/v1/users/USR-42
```

One user can join many projects, and one project can have many users. The "user participates in project" relationship also carries `role`, `joinedAt`, and `status`. Returning only an array of `userIds` may not provide enough data to manage the relationship.

In this case, **membership** can be a resource within the project context:

```text
GET    /v1/projects/PRJ-17/members
GET    /v1/projects/PRJ-17/members/USR-42
PUT    /v1/projects/PRJ-17/members/USR-42
PATCH  /v1/projects/PRJ-17/members/USR-42
DELETE /v1/projects/PRJ-17/members/USR-42
```

The path `members/USR-42` identifies **USR-42's membership in PRJ-17**, not the entire user resource `/users/USR-42`. Deleting the relationship does not mean deleting the user account.

Illustrative response:

```json
{
  "projectId": "PRJ-17",
  "userId": "USR-42",
  "role": "REVIEWER",
  "joinedAt": "2026-11-27T08:30:00Z",
  "links": {
    "self": "/v1/projects/PRJ-17/members/USR-42",
    "project": "/v1/projects/PRJ-17",
    "user": "/v1/users/USR-42"
  }
}
```

### 6.1. Adding, editing, and removing relationships over HTTP

An example contract for **establishing a membership at a known URI**:

```http
PUT /v1/projects/PRJ-17/members/USR-42 HTTP/1.1
Host: projects.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"role": "REVIEWER"}
```

If a new relationship is successfully created, the API can return `201 Created` with `Location`; if replacing an existing relationship representation, it can return `200 OK` or `204 No Content` depending on the contract. `PUT` is idempotent with respect to **intended effect**: resending the exact request must not create a second relationship. That **does not** prevent the server from logging each call.

If only `role` changes, the API can support `PATCH` and specify the exact patch format. To prevent overwriting concurrent changes, use a mechanism such as ETag/`If-Match`; `412 Precondition Failed` typically signals a stale version.

```http
DELETE /v1/projects/PRJ-17/members/USR-42 HTTP/1.1
Host: projects.example.test
Authorization: Bearer <access-token>
```

This requests **deleting the relationship**, not deleting `/users/USR-42`. If the relationship does not exist, the API can return `204` or `404` per published policy; `DELETE` remains idempotent in intended effect. The provider must check permission to modify members, not merely read access to the project.

### 6.2. When the relationship needs its own ID

If a person joins a project multiple times with join/leave history, an independent `project-memberships/{membershipId}` resource may be needed. For example:

```text
GET /v1/project-memberships/MBR-7001
GET /v1/projects/PRJ-17/memberships
```

A dedicated ID tracks each participation stint, effective dates, and audit records. **Relationship identity** must follow the business model, not simply the existence of a many-to-many join table in the database.

## 7. Path nesting, references, links, and embedding data: how to combine them

Beyond the three core representation styles, an API can also **embed** a partial representation of a related resource inside a response to reduce network round-trips.

Example returning an order with some summary data:

```json
{
  "id": "ORD-5831",
  "customer": {
    "id": "CUS-91",
    "displayName": "Khach hang 91"
  },
  "shipmentCount": 2,
  "links": {
    "self": "/v1/orders/ORD-5831",
    "shipments": "/v1/orders/ORD-5831/shipments"
  }
}
```

`customer` here is an **abbreviated representation** serving the order view, not necessarily the full profile. Callers need to know how stale this data can be and whether it is allowed as an authoritative source for other operations.

| Approach | When useful | Cost or limitation |
| --- | --- | --- |
| Nested URI | Navigating/acting on objects within parent scope | Easy coupling to parent layout if nested too deeply |
| ID reference | Correlation, storing relationships, cross-system data sync | Client needs lookup mechanism or ID understanding; lacks details |
| Link | Navigation, reducing manual URI construction by clients | Requires relation conventions, origin, permission, and link-change handling |
| Embedded representation | Avoiding extra round-trips, supporting compact UI screens | Larger responses, duplicated or stale data, requires field-level authorization |

Do not infinitely embed the entire graph `order → shipments → events → ...`, which risks huge responses, circular references, and data leaks. Conversely, forcing clients to make hundreds of calls just to render a single list also hurts performance. Consider **summary representations**, **batch lookup endpoints**, **bounded include options**, or separate paginated collections based on real needs.

### 7.1. Avoiding N+1 requests

Suppose a page displays 50 orders. If the API returns 50 `customerId`s and the client makes 50 subsequent `GET /customers/{id}` calls, total requests become 51; with more related resources, the count grows even higher. Improvements include:

- Returning a summary field `customerDisplayName` if permitted and with clear freshness rules.
- Supporting a batch lookup endpoint for a set of IDs with size limits, partial errors, and per-ID authorization.
- Allowing `include=customer` or a controlled expansion mechanism if part of the contract.
- Paginating collections and loading extra details only when users open detail views.

In return, over-embedding consumes bandwidth and processing, and increases unnecessary data exposure risk. Providers should align on needs with consumers instead of expanding unboundedly.

### 7.2. Caching and consistency across representations

`GET /orders/ORD-5831` and `GET /orders/ORD-5831/shipments` may be cached independently. When a new shipment is created, data at the two endpoints may temporarily differ if there is sync/cache lag. The contract must state critical data freshness, ETag/cache rules, or point-in-time verification mechanisms for decisions.

**An order's ETag does not automatically represent the version of the whole shipment set** if the two resources are managed separately. A relationship change may require updating `shipmentCount`, invalidating caches, or emitting change events. Avoid promising instant consistency if the implementation cannot deliver it.

## 8. Security: paths and links do not automatically grant permissions

In API integration, relationship models directly impact **object-level authorization**. A URL containing both `orderId` and `itemId` does not guarantee the client is permitted to view that line item simply by knowing both IDs.

Example client call:

```http
GET /v1/orders/ORD-5831/items/ITEM-2 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

The server must verify:

1. Caller token/identity is valid and authorized for read operations.
2. Caller is permitted to access order `ORD-5831`.
3. `ITEM-2` **actually belongs to** `ORD-5831`.
4. Data restrictions applicable to the line item itself, such as permission to view cost prices or personal details.

If `ITEM-2` belongs to another order, the API must reject per published policy, e.g., `404` to avoid disclosing existence or `403` if appropriate. **Never return data simply because `ITEM-2` was found by ID while ignoring the `ORD-5831` context**. This is a form of *Broken Object Level Authorization* (BOLA/IDOR) risk.

### 8.1. Links are merely navigation hints

A response containing `links.customer` does not mean the client has permission to open the customer profile. The API can omit unauthorized links to improve UX, yet the target endpoint **must still verify permissions on every incoming request**. Permissions may change after a response is generated.

For **signed URLs** or links embedding access tokens in the URL, the link itself becomes a credential; enforce appropriate expiration, permission scopes, sharing policies, and log protection. Never treat signed URLs as ordinary public links.

### 8.2. Identifying associations across tenants and partners

A delivery partner may read `/orders/ORD-5831/shipments` yet only see shipments **assigned to them**. Thus, the list can be a subset of all business relationships. The contract must clarify permission-filtered result semantics so clients do not conclude "no shipments" means "order has no shipments yet".

For multi-tenant systems, IDs may overlap across tenants if identifier scopes differ; in that case URIs may need tenant context or tenant identity derived from credentials. Never trust client-supplied `tenantId` alone to determine permissions. Paths describe context, while identity and authorization relationships must be verified via trusted sources.

## 9. Impact on HTTP errors, relationship changes, and compatibility

A relationship contract needs clear behavior when resources or links do not exist, are no longer valid, or change:

| Situation | Common HTTP behavior/code in illustrative APIs | What clients must understand |
| --- | --- | --- |
| Order `ORD-5831` does not exist | `404 Not Found` | Order not found or hidden by authorization |
| Line item does not belong to the order in nested URI | `404` or `403` per policy | Must not mistakenly return another order's item |
| Authenticated user lacks permission to read relation | `403` or hiding `404` | Knowing an ID or link does not grant permission |
| New membership created successfully via `PUT` | `201 Created` | New relationship created, with identifying URI |
| Membership removed successfully | `204 No Content` or contract-defined result | User resource continues to exist |
| Changing relationship when business state disallows | May return `409 Conflict` | Change rejected due to business invariants |
| `If-Match` no longer matches on update | `412 Precondition Failed` | Need to fetch fresh version and re-evaluate change |
| List too large | Pagination, `limit` cap | Do not assume all objects return at once |

Backward compatibility must also be assessed across all three representation styles:

- **Changing nested URIs:** changing `/orders/{id}/items` to `/order-items?orderId=...` can break clients calling the old URL even when JSON payloads remain identical.
- **Changing ID references:** renaming `customerId`, changing its type, or changing ID uniqueness scope can break client correlations.
- **Changing links:** renaming the `shipments` relation, altering absolute/relative URI rules, or removing an actively used link can break link-following clients.
- **Changing relationship meaning:** changing `shipmentIds` from "all shipments" to "in-transit shipments" is a semantic change even though JSON remains a string array.
- **Changing embedded data:** removing summary fields clients rely on or increasing data lag beyond commitments can impact business processes.

When incompatible changes are necessary, publish a new contract or maintain legacy paths/representations during a transition period with announcements and testing. A redirect can work for certain `GET` cases, yet **do not treat redirects as a universal fix for all write methods**, as method/body preservation and auth behavior must be evaluated per redirect code and client.

## 10. Step-by-step relationship design process

Suppose you must design an API for an e-learning platform consisting of `courses`, `lessons`, `learners`, and `enrollments`. Proceed as follows:

1. **List consumer needs:** need to view lessons in a course, view enrolled learners, change enrollment status, or fetch a learner profile?
2. **Identify resources and lifecycles:** does a lesson exist only within one course? Does an enrollment have its own status, start time, and expiration date?
3. **Determine cardinality:** a course contains many lessons; a learner enrolls in many courses; a course has many learners.
4. **Choose canonical URIs:** `/courses/{courseId}`, `/learners/{learnerId}`; `/courses/{courseId}/lessons/{lessonId}` fits if lessons only have identity within a course; `/enrollments/{enrollmentId}` if enrollments are independent resources.
5. **Select references and links in representations:** `courseId`, `learnerId`, `links.course`, `links.lessons`, and `links.enrollment` based on needs and permissions.
6. **Set relationship read/write rules:** who can create/cancel enrollments, can learners switch courses, do updates require `If-Match`, does deleting a relationship delete the learner?
7. **Ensure security and performance:** authorize by course and learner; bound lists, paginate, avoid exposing personal info of all learners in a class.
8. **Document contract and test:** request/response schemas, error codes, canonical URI identity, field and relation meanings, compatibility boundaries.

### 10.1. Example enrollment relationship representation

```json
{
  "id": "ENR-7001",
  "courseId": "CRS-101",
  "learnerId": "LRN-44",
  "status": "ACTIVE",
  "enrolledAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/enrollments/ENR-7001",
    "course": "/v1/courses/CRS-101",
    "learner": "/v1/learners/LRN-44"
  }
}
```

This model combines IDs for correlation and links for navigation, while treating **enrollment as a resource with its own status**. If consumers simply need a course's lesson list, `GET /courses/CRS-101/lessons` remains a suitable nested collection. Choices are driven by **needs and resource lifecycles**, not a desire to make URLs superficially "look RESTful".

## 11. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "If there is a foreign key in DB, you must create a nested URI." | API structure is based on consumer needs and public semantics, not forced to mirror DB schema. |
| "Once using a nested URI, the child object cannot have its own URI." | A nested collection can list relationships while child resources have independent canonical URIs. |
| "Deeper nesting expresses relationships more accurately." | Deep nesting adds coupling; use only when that context is essential. |
| "Knowing `customerId` grants permission to view the customer." | An ID is a reference, not an access permission. |
| "Having `links.customer` guarantees it can be called." | Navigation links do not bypass authentication and authorization at the target endpoint. |
| "Adding a link field is always compatible." | It may be schema-compatible yet leak extra data or alter how clients navigate. |
| "Deleting `/projects/{id}/members/{userId}` deletes the user account." | The endpoint manages **membership**, not deleting the user resource by default. |
| "Embedding all relationships makes clients fastest." | Can cause huge responses, circular references, stale data, and sensitive field leaks. |
| "Order ETag represents all related data." | Relationships and related resources can have separate versions/caches. |

## 12. Case study: designing relationships without leaking permissions

A hospital management API (hypothetical example) has `patients`, `appointments`, `doctors`. A doctor has many appointments, a patient has many appointments; an appointment has identity, time, status, and belongs to both entities. The system also has a partner portal permitted to view only appointments assigned to their unit.

Analyze:

1. To "view a patient's appointments", what semantics does `GET /patients/{patientId}/appointments` carry? Does it automatically grant permission to view all appointments?
2. If an appointment has an independent ID `APT-9001`, should `GET /appointments/APT-9001` be published as the canonical URI? When are nested endpoints needed to list by patient or doctor?
3. In an appointment response, should `patientId`, `doctorId`, or also `links.patient`, `links.doctor` be returned? Are callers authorized to access those links?
4. If an appointment has multiple participants and participation carries a `role`, should an `appointment-participants` resource be created?
5. What must be tested when a client knows an `appointmentId` belonging to another person's patient? If the assigned doctor changes, do caches and old links need handling?

Hint: choose a **canonical URI** for appointments with independent IDs; provide **context-filtered collections** when consumers need listings; only return purpose-appropriate references/links and check permissions on each appointment, patient, and doctor. For sensitive medical data, assess classification and sharing policies for the applicable environment rather than assuming links are harmless metadata.

When representing relationships between resources, **path nesting** clarifies context, **ID references** enable data correlation, and **links** help clients navigate per contract. These choices must rest on identity, lifecycle, access permissions, and real integration needs. An API with a solid URI model helps systems accurately identify objects and evolve relationships in a controlled way, while limiting the impact of internal changes on clients using the contract.
