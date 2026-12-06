# Weighing URI Nesting Depth and Independent Resource Lifecycles

## 1. The problem: how many levels deep should a URI nest?

Suppose a sales system needs to integrate with a shipping service. The development team proposes the address:

~~~text
/v1/customers/{customerId}/orders/{orderId}/shipments/{shipmentId}/events/{eventId}
~~~

This URI expresses that a tracking event sits inside a shipment, the shipment relates to an order, and the order belongs to a customer. Yet when customer accounts are merged, an order is cancelled while the shipment is still in transit, or a partner only knows the shipment ID, is that URI still convenient?

Two questions need to be resolved:

1. **URI nesting depth:** should every parent-child relationship tier appear in the path?
2. **Independent lifecycle:** to what extent does a child resource have its own identity, status, permissions, and direct access needs?

In **INTEGRATION_API_FUNDAMENTALS**, an API is a **communication contract between systems**. URIs are part of the contract: clients may store URIs, embed them in webhooks, and use them for caching or navigation. Thus URI decisions affect **request–response, data, HTTP, errors, security, reliability, performance, and compatibility**.

The goal of this lesson is to know when to use **nested paths**, **flat URIs**, or **relationship-filtered collections**, thereby designing stable identifiers without imposing internal data structures onto clients.

## 2. Distinguishing resources, representations, and relationships

A **resource** is an entity or concept identified by the API: an order, line item, shipment, refund request, or tracking event. A **URI** identifies a resource or collection of resources. A **representation** is the data returned describing that resource at a point in time.

Example:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-501",
  "customerId": "cus-42",
  "status": "CONFIRMED"
}
~~~

`/v1/orders/ord-501` identifies **the order**. The `customerId` field describes **the relationship**; turning that relationship into a `/customers/cus-42` prefix of the URI is not mandatory.

Common design patterns:

| URI style | Example | Purpose |
| --- | --- | --- |
| **Flat URI** | `/v1/orders/ord-501` | Identify an order using a sufficiently unique ID |
| **Nested URI** | `/v1/orders/ord-501/items/item-2` | Identify a line item within the scope of an order |
| **Sub-collection** | `/v1/orders/ord-501/shipments` | List shipments related to an order |
| **Filtered collection** | `/v1/shipments?orderId=ord-501` | Find shipments by relationship and criteria |
| **Flat child URI** | `/v1/shipments/shp-900` | Look up a shipment with an independent ID directly |

Parent-child relationships in **a database** do not dictate URI structure. A resource can belong to another resource in business terms while still maintaining an independent access identity.

## 3. URI depth: benefits and costs

Depth is often visualized via the number of resource tiers in a path:

~~~text
/v1/orders
/v1/orders/ord-501
/v1/orders/ord-501/items
/v1/orders/ord-501/items/item-2
/v1/customers/cus-42/orders/ord-501/items/item-2
~~~

Neither HTTP nor REST mandates a maximum number of URI levels. Suggestions like "no more than two" or "no more than three levels" are merely **practical heuristics**, not protocol rules.

**Benefits of appropriate nested URIs:**

- Clearly expresses relationship or **identifier scope**: `item-2` is a line item inside order `ord-501`.
- Clarifies context when operating on a sub-collection: `POST /orders/ord-501/items`.
- Helpful when the child **has no separate identity** or only lives inside the parent.
- Helps clients navigate from a known resource to its sub-collection.

**Costs of overly deep nesting:**

- Clients must know multiple ancestor IDs even when they already hold the child ID.
- Any structural change in relationships can force changes to paths stored by clients.
- The API must handle extra cases where parent and child IDs **do not match**.
- Multiple paths pointing to the same object can complicate caching, permissions, and versioning guidance.
- When a resource changes owners or moves parents, URIs tied to an ancestor chain lose stability.

Deep paths **do not inherently make requests slow**; speed depends on data queries, relationship verification, caching, traffic, and implementation. Likewise, a multi-segment URI does not automatically violate REST.

**Selection principle:** include a parent tier in a URI only when that tier carries **genuine meaning for identification or interaction organization**. If a resource already has a durable identity and is frequently accessed directly, consider an independent URI.

## 4. Resource lifecycles dictate how resources are identified

A lifecycle is the sequence of activities and states: creation, updates, processing, ownership transfer, archiving, closing, or deletion. An entity displayed "inside" another entity in a UI does not necessarily depend on it for its entire lifecycle.

Before choosing a URI, answer:

| Question | Favors nesting | Favors independence |
| --- | --- | --- |
| Is the child's ID unique system-wide? | No, unique only within parent | Yes, sufficient for standalone identification |
| Can the child exist after parent closes/cancels? | No | Yes |
| Can the child move to another parent while remaining the same entity? | No | Yes |
| Who owns state and state-transition rules? | Parent dictates everything | Child has its own workflow and permissions |
| Which IDs do clients usually hold? | Always know parent ID | May only know child ID from callbacks/webhooks |
| Is child lookup needed from multiple paths? | Rarely | Yes, from multiple systems |
| Does deleting parent cascade-delete child? | Typically yes, per business rules | May need to retain history or child entities |

These questions are **design signals**, not a binary test yielding absolute answers. For example, a shipment must tie to an order yet still exist for partners to look up even after the order has closed.

### 4.1. Identity dependency vs. business dependency

Line item `item-2` is unique only within order `ord-501`: both `orderId` and `itemId` are needed to identify it. That is **identity dependency**.

A shipment `shp-900` has a global ID, yet is only created once an order is confirmed. It has a **business precondition dependency** on the order, not an **identity dependency** on the order. Conflating these two notions often leads to needlessly deep URIs.

### 4.2. "Independent lifecycle" does not mean unconstrained

An independent shipment must still obey access permissions, order status, cancellation policies, recipient data, and shipping rules. Choosing a flat URI does not erase those relationships; they remain enforced in the business layer.

## 5. Reasonable nested URI example: order-dependent line items

Suppose each line item is locally numbered, exists solely inside the order, and cannot move to another order. A suitable model:

~~~text
GET    /v1/orders/ord-501/items
POST   /v1/orders/ord-501/items
GET    /v1/orders/ord-501/items/item-2
PATCH  /v1/orders/ord-501/items/item-2
DELETE /v1/orders/ord-501/items/item-2
~~~

Here `item-2` is insufficient to distinguish which order a line item belongs to; the chain `ord-501/items/item-2` establishes identification within **the parent's scope**.

Example creating a line item:

~~~http
POST /v1/orders/ord-501/items HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord-501/items/item-2
Content-Type: application/json

{
  "id": "item-2",
  "orderId": "ord-501",
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

The server must verify **permission to edit the order**, data formatting, and **whether the order state permits adding lines**. If the order is already paid and locked against edits, it can return `409 Conflict` with a published business error code.

If line item IDs were replaced by durable global IDs, such as `line-9f3a`, the API **could** use `/v1/order-lines/line-9f3a`. Yet changing the model is only worthwhile when there is a real need for independent lookup, referencing, or management; not every item needs a standalone endpoint.

### 5.1. When the parent is deleted

If an order is soft-deleted, its line items may still exist in accounting history. The contract must then state whether the nested URI remains accessible, permission levels for viewing history, responses when hidden, and data retention periods. Never automatically deduce "deleting parent deletes all children" from URI shape alone.

## 6. Independent URI example: shipment with its own lifecycle

Once created, a `shipment` may transition across states:

~~~text
CREATED -> PICKED_UP -> IN_TRANSIT -> DELIVERED
                               \-> FAILED_DELIVERY
~~~

It has its own tracking code, history, access permissions, and workflow. A shipping partner might receive only `shipmentId` from a webhook. Therefore, consider the canonical URI:

~~~text
GET /v1/shipments/shp-900
~~~

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "shp-900",
  "orderId": "ord-501",
  "status": "IN_TRANSIT",
  "trackingNumber": "TRK-900",
  "links": {
    "self": "/v1/shipments/shp-900",
    "order": "/v1/orders/ord-501",
    "events": "/v1/shipments/shp-900/events"
  }
}
~~~

`links` is an **illustrative structure defined by the API**. A real API must publish its link relations and access permissions; not every HTTP API uses the same format.

Here, `shipmentId` suffices to identify the entity even if relationships to customers or orders are reorganized. The shipment remains tied to `orderId`, except the relationship lives in **data/hypermedia** rather than having to sit in the **canonical URI**.

Some business rules only allow cancelling a shipment before `PICKED_UP`; that rule belongs in the **operation contract**, not inferred from the path.

## 7. Using canonical URIs and relationship endpoints together

You do not have to pick exclusively one form. An API can define:

- **Canonical URI for shipments:** `/v1/shipments/{shipmentId}`.
- **Collection in order context:** `/v1/orders/{orderId}/shipments`.
- **Search in primary collection:** `/v1/shipments?orderId={orderId}`.

Example listing an order's shipments:

~~~http
GET /v1/orders/ord-501/shipments HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "id": "shp-900",
      "status": "IN_TRANSIT",
      "href": "/v1/shipments/shp-900"
    }
  ],
  "nextCursor": null
}
~~~

The nested endpoint performs **relationship-based listing**, while `href` points to each shipment's **canonical URI**. Clients already holding the child ID do not have to track the parent ID for direct access.

### 7.1. When to choose a nested collection vs. a filter?

| Option | Good when | Watch out for |
| --- | --- | --- |
| `/orders/{id}/shipments` | Caller is already working within an order's context | Checking permissions on both order and shipments |
| `/shipments?orderId={id}` | Client needs multi-criteria search, such as status or time | Documenting filters, pagination, and permissions on results |
| `/shipments/{shipmentId}` | Client knows child ID and needs direct fetch/update | Per-object authorization; knowing ID grants no permission |

There is no need to provide all three simultaneously unless they deliver commensurate value. Duplicate access paths risk inconsistent filtering, caching, or permission logic if implemented separately.

### 7.2. At which URI should child resources be created?

You can choose `POST /v1/orders/ord-501/shipments` if creation always starts from an order. After creation, the response can use:

~~~http
HTTP/1.1 201 Created
Location: /v1/shipments/shp-900
Content-Type: application/json

{
  "id": "shp-900",
  "orderId": "ord-501",
  "status": "CREATED"
}
~~~

You can also choose `POST /v1/shipments` with `orderId` in the body if the shipping service manages independently and accepts multiple creation sources.

**Key takeaway:** publish **one official creation path** or clearly document equivalent ones, then return the **canonical URI** so clients can look it up later. If two creation paths coexist, enforce identical authorization, errors, and duplicate-prevention rules.

## 8. Stress-testing URI durability against relationship changes

Compare:

~~~text
A. /v1/customers/cus-42/orders/ord-501/shipments/shp-900
B. /v1/shipments/shp-900
~~~

When customers transfer accounts, sales departments reorganize, or source systems restructure, path A depends on the entire ancestor chain. Path B holds steady if the shipment remains the same entity.

**Avoid using volatile attributes in canonical URIs** when identifiers must endure:

- User display names, emails, or phone numbers.
- Department names, business region labels, or business statuses.
- List positions when ordering can change.
- Temporary parent codes serving only one workflow step.

Distinguish **re-parenting the same resource** from **creating a new resource**. If moving parents changes the business nature of the entity, issuing a new ID may be right; that is a domain decision, not a URI rule.

### 8.1. Canonical identifiers must be published consistently

If multiple URIs reach the same object, decide:

1. Which URI is returned in `Location` after creation?
2. Which URI is attached in webhooks, exports, links, and documentation?
3. Are the remaining access paths **context collections**, **read aliases**, or official update endpoints?
4. Are caching, ETags, and permissions consistent across paths?
5. If relationships change, what will old URIs return?

When changing published URIs, prepare a **backward compatibility** plan, update examples and docs, and set an alias retention window. HTTP redirects like `308 Permanent Redirect` can preserve methods, yet **do not assume all integration clients automatically follow redirects on writes**. For POST/PATCH/DELETE, test client behavior and credential safety before applying.

## 9. Paths are not an authorization mechanism

A path containing `tenantId` does not guarantee the caller belongs to that tenant.

~~~http
GET /v1/tenants/tenant-b/orders/ord-501 HTTP/1.1
Authorization: Bearer <tenant-a-token>
~~~

The server must verify identity from trusted credentials, check resource read permissions, and verify actual tenant ownership in data. Never trust `tenant-b` merely because the client put it in the URL.

For `/orders/ord-501/items/item-2`, the server must also verify that **`item-2` belongs to `ord-501`**. Checking permission on order `ord-501` while fetching the item by global ID without binding to the parent lets a client pair a mismatched parent and child ID to read unauthorized data.

Principles to uphold:

- Authenticate the caller and authorize by **action, resource, and tenant**.
- Verify **actual parent-child relationships**, not merely ID syntax.
- Do not put sensitive data like passwords, tokens, phone numbers, or personal emails in URLs because URIs can appear in logs and history.
- Return **404** instead of 403 when hiding resource existence per security policy.
- Short paths are not less secure simply for having fewer tiers; security comes from proper access control enforcement.

## 10. HTTP and error handling when parent-child changes

An API must describe what happens when parent is deleted, child is deleted, relationships change, or clients use paths that are no longer valid.

| Case | Behavior to publish |
| --- | --- |
| Parent does not exist or is undisclosed | Typically `404 Not Found` or response matching security policy |
| Child does not exist | Typically `404 Not Found` |
| Both parent and child exist yet **have no relationship** as URI claims | Do not return child by mistake; typically 404 on that nested URI |
| Parent closed while child remains active | Is child's canonical URI preserved and updatable? |
| Child moved to a different parent | Is old nested URI invalidated, redirected, or kept compatible? |
| Child soft-deleted yet history remains | 404, 410, or archived representation per published policy |
| Update conflicts with state | May return `409 Conflict` with a stable application error code |

`410 Gone` can be used when the server knows a resource is permanently unavailable and wants to announce that status; returning 410 for every deleted resource is not mandatory.

### 10.1. Canonical URIs, caching, and resource versioning

Two URIs typically produce **two distinct HTTP cache keys** even when pointing to the same entity:

~~~text
/v1/orders/ord-501/shipments/shp-900
/v1/shipments/shp-900
~~~

If both are official read/write endpoints, modifying via one URI can leave the other URI's cache stale. The contract must define the canonical URI, `Cache-Control` policies, ETags, and representation refresh behavior.

Example conditional update on canonical URI:

~~~http
PATCH /v1/shipments/shp-900 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "shipment-900-v4"

{
  "deliveryNote": "Deliver after 5 PM"
}
~~~

When the resource has changed, the server can return **412 Precondition Failed** to prevent overwrites. This is an illustrative choice: the API must publish support for PATCH and that media type. Flat vs. deep URIs **do not inherently solve** concurrency conflicts.

### 10.2. Retrying child creation

A `POST /orders/ord-501/shipments` can succeed in creating a shipment while the response is lost. Retrying risks creating duplicates. The API must support an idempotency key or a unique business identifier, plus a way to look up outcomes after timeouts.

**URI nesting does not make POST automatically idempotent.** Retry safety comes from the operation contract and server implementation.

## 11. Performance: evaluate by execution, not by counting slashes

Deep URIs do not inherently slow down APIs, yet designs nesting many relationships can trigger extra verification steps. Measure these areas in practice:

| Area | Question |
| --- | --- |
| **Data queries** | Must the API sequentially resolve customer → order → shipment → event? |
| **Authorization** | Must tenant and scope be verified at every relationship tier? |
| **Pagination** | Do collections have `limit`/`cursor`, stable ordering, and page caps? |
| **Filtering** | Might clients need to search across multiple orders or statuses at once? |
| **Caching** | Is data partitioned by user, tenant, and query criteria? |
| **Timeouts** | Must multiple dependent services be called sequentially? |
| **Traffic** | Are rate limits, 429 handling, and safe retries in place? |

To retrieve all `IN_TRANSIT` shipments for a partner, clients should not be forced to loop over every order URI if the API can provide a properly authorized search collection. Conversely, listing items of **one order** usually fits an order-nested endpoint well.

Do not optimize merely to make URLs look short: the goal is **a clear, stable, and operable access model**.

## 12. Practical scenario: integrating orders with delivery tracking

System A manages sales orders; B handles shipping; C tracks delivery events. Initially the team proposes:

~~~text
GET /v1/customers/{customerId}/orders/{orderId}/shipments/{shipmentId}/events
~~~

After analyzing needs, the team observes that B and C often know only `shipmentId`, shipments outlive sales orders, and historical events must remain intact even if customer details change.

### 12.1. Proposed design

| Need | Illustrative endpoint | Rationale |
| --- | --- | --- |
| View order | `GET /v1/orders/{orderId}` | Order has its own identifier |
| List shipments by order | `GET /v1/orders/{orderId}/shipments` | Access in relationship context |
| View shipment | `GET /v1/shipments/{shipmentId}` | Shipment has independent identity and lifecycle |
| View shipment history | `GET /v1/shipments/{shipmentId}/events` | Event collection scoped under shipment |
| View single event | `GET /v1/shipments/{shipmentId}/events/{eventId}` if event ID is local | Event identified per shipment |
| Search shipments | `GET /v1/shipments?orderId={orderId}&status=IN_TRANSIT` | Need multi-criteria filtering |

### 12.2. Relationship and access-path diagram

~~~mermaid
flowchart TD
    O["Order ord-501"]
    S["Shipment shp-900"]
    E1["Event evt-1"]
    E2["Event evt-2"]
    O -->|"related; has listing endpoint"| S
    S -->|"owns history"| E1
    S -->|"owns history"| E2
~~~

The diagram depicts **business relationships**. Not every arrow needs to become a URI tier. If events in fact have global IDs and need standalone lookup from multiple systems, an independent URI for events can also be considered.

### 12.3. Including links in responses

~~~http
GET /v1/shipments/shp-900 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-900-v4"

{
  "id": "shp-900",
  "orderId": "ord-501",
  "status": "IN_TRANSIT",
  "links": {
    "self": "/v1/shipments/shp-900",
    "order": "/v1/orders/ord-501",
    "events": "/v1/shipments/shp-900/events"
  }
}
~~~

The `links` format here is just an example. If the API expects clients to navigate via links, document link relations, media types, and behavior when callers lack permission on linked resources.

### 12.4. Acceptance criteria

- Shipment creation response returns `Location` pointing to the published canonical URI.
- A client with `shipmentId` and valid credentials can view the shipment without needing `customerId`.
- Shipment list by `orderId` contains no shipments from other orders or outside caller permissions.
- Closing the sales order does not break the shipment URI if the shipment still needs tracking.
- Accessing events with the wrong `shipmentId` never leaks events from another shipment.
- Duplicate creation prevention, caching, and URI change handling are tested per contract.

The endpoints, IDs, statuses, and rules in this scenario **are purely illustrative** and must be confirmed with business and technical owners in real projects.

## 13. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Foreign keys require nesting URIs." | Data relationships can be expressed via IDs, links, or filters |
| "Deeper URIs are more RESTful." | REST/HTTP does not score designs by path segment count |
| "Flat URIs erase relationships." | Relationships still live in schemas and business logic |
| "Having tenant in path grants permission." | The server must verify permissions via credentials and resources |
| "Children born from parents always delete with parents." | Must define lifecycles, history retention, and domain constraints |
| "Two URIs for one object cost nothing." | Can cause split caches, multiple update paths, and maintenance burden |
| "Short URIs are guaranteed faster." | Performance depends on data, processing, and load |
| "Child ID alone removes need to verify parent." | For nested URIs, parent–child pairing must be verified |
| "Changing paths never breaks integrations." | Clients may store URIs, embed them in webhooks, or construct URLs |
| "Flat URIs mean no lifecycle management needed." | Rules for states, permissions, deletion, and retention are still required |

## 14. Self-check exercises

**Q1:** Two orders both have line item `item-1`. To identify a line item, which URI should be chosen?

**Answer:** `/orders/{orderId}/items/{itemId}` fits because `itemId` is unique only within its parent. To use a flat URI, a sufficiently unique ID must be generated.

**Q2:** A partner webhook carries only `shipmentId`; shipments stay active after an order closes. Must partners always pass both `customerId` and `orderId`?

**Answer:** Usually unnecessary. `/shipments/{shipmentId}` fits when the ID is sufficiently unique and the shipment lifecycle is independent; a per-order shipment list can still be provided.

**Q3:** The server checks permissions on `orderId` but omits checking that `itemId` belongs to that order. What is the risk?

**Answer:** It may return data from another order if a client pairs a mismatched parent ID and child ID. Always verify both the relationship and authorization on the returned entity.

**Q4:** A shipment has two read/update paths. What must be locked down before publishing?

**Answer:** The canonical URI, scope of aliases, update rules, caching, ETags, permissions, and behavior when relationships change.

**Q5:** Must a four-level nested path always be converted to flat URIs?

**Answer:** No. Evaluate whether IDs are local or global, lifecycles, re-parenting possibility, client needs, and compatibility costs. Depth is merely a prompt to ask questions.

## 15. URI and lifecycle design checklist

- [ ] Are resources and **within what scope IDs are unique** clearly identified?
- [ ] Can the child **exist, transition state, or be read** after the parent closes/cancels?
- [ ] Can the child move to another parent while keeping its identity?
- [ ] Might clients know only the **child ID** from webhooks or logs?
- [ ] Do nested URIs express **true identity dependencies**, rather than copying table structure?
- [ ] Are the **canonical URI** and roles of all listing, filter, or alias endpoints defined?
- [ ] Does the server verify permissions and **parent–child relationships** using trusted data?
- [ ] Do soft delete, hard delete, re-parenting, and history retention have clear HTTP responses?
- [ ] Do collections have pagination, filtering, load caps, and stable ordering where needed?
- [ ] Are `Location`, `404`, `409`, `410`, and `412` used consistently with policy?
- [ ] Do caching, ETags, and retry/idempotency account for multiple URIs reaching the same resource?
- [ ] Is there a compatibility plan when changing URIs, relationships, IDs, or lifecycle policies?

## 16. Key takeaway

**URI depth is not an end in itself.** Nested URIs make sense when child resources are identified within a parent's scope or tightly depend on the parent's lifecycle. Independent URIs make sense when children have durable identities, their own states, direct access needs, or can survive/move across parents as the same entity. A nested collection can complement a canonical URI by offering relationship-based listing.

A solid integration contract must clarify **identity, access control, lifecycle, error responses, caching, retries, performance, and URI-change rules**. When those stay stable, two systems can collaborate even as underlying data models and implementations evolve.

**Further reading:** RFC 3986 (*Uniform Resource Identifier: Generic Syntax*); RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*); Roy T. Fielding, *Architectural Styles and the Design of Network-based Software Architectures* (Chapter 5). Example endpoints, statuses, and policies in this lesson are for educational illustration, not mandatory restrictions of those standards.
