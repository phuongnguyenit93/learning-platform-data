# Distinguishing Resource Attributes from Independent Sub-Resources

## 1. A small JSON decision can reshape the entire API contract

An e-commerce application needs to manage shipping addresses and items in a shopping cart. From the UI perspective, both may appear inside the buyer's profile or the cart view. Yet the API design question is very different: **should they remain fields inside the parent resource's JSON, or be exposed as sub-resources with their own URIs and lifecycles?**

For instance, either option below can supply data to the screen:

```http
GET /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```json
{
  "id": "c_17",
  "name": "Nguyen An",
  "contactAddress": {
    "city": "Ha Noi",
    "country": "VN"
  }
}
```

Or:

```http
GET /v1/customers/c_17/addresses/a_8 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Both approaches can be appropriate, depending on **business meaning, mutation rights, and usage patterns**. If `contactAddress` is just a single value managed alongside the customer profile, it usually fits an embedded attribute or *value object*. If customers save multiple addresses, each with its own identifier, label, permissions, and workflow, a sub-resource collection `addresses` may fit better.

This lesson belongs to the **Resource Modeling and URI Design** chapter in the `INTEGRATION_API_FUNDAMENTALS` module. The goal is to design APIs as **communication contracts between systems**, tying resource modeling decisions to HTTP methods, data structures, error codes, access control, reliability, performance, versioning, and compatibility.

After this lesson, you will be able to:

- State the differences between an **attribute**, an **embedded value object**, a **sub-resource**, and an **independent related resource**.
- Use criteria of identity, lifecycle, operations, authorization, consistency, caching, and query needs to decide how to model data.
- Choose consistent URIs, methods, and representations for operations on parent or child resources.
- Distinguish nested URL relationships from **data ownership and business responsibility**.
- Recognize pitfalls such as overly chatty APIs, clients modifying computed fields, unversioned concurrent updates, and breaking contract changes.

## 2. What is a resource, and what is an attribute?

### 2.1. A resource is an identified concept

In a resource-centric approach, a **resource** is an object or collection that a service allows clients to identify and interact with through a public contract. A resource can be an order, a list of orders, a shopping cart, a cart line item, a refund request, or a generated report.

A URI specifies the communication target, such as `/v1/carts/cart_44`. It **does not have to map one-to-one to a database table** and does not directly reveal whether the service runs as a monolith or microservices.

When a client calls:

```http
GET /v1/carts/cart_44 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The response contains a **representation** of the cart at read time. Never equate a resource with one specific JSON payload: the server can vary the representation by version, media type, viewer permissions, or current state.

### 2.2. An attribute is a piece of data within a representation or business model

An **attribute** describes a characteristic of a resource, such as `currency`, `createdAt`, `displayName`, or `status`. Attributes can be primitive values, arrays, or nested objects:

```json
{
  "id": "cart_44",
  "currency": "VND",
  "shippingAddress": {
    "recipient": "Nguyen An",
    "city": "Ha Noi",
    "country": "VN"
  },
  "totalAmount": 350000
}
```

`shippingAddress` has multiple fields yet can still be **a value object** belonging to the cart's state. Being a JSON object **does not force** an independent `/shipping-address` endpoint. Conversely, `totalAmount` is just a number yet may involve complex calculation rules and write restrictions. Data shape complexity alone does not determine resource boundaries.

### 2.3. A sub-resource is a target with its own access contract

Suppose each line of the cart has a `lineItemId`, quantity, referenced list price, and update rules:

```http
GET /v1/carts/cart_44/items/li_02 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Here `li_02` is a **sub-resource** within `/v1/carts/cart_44/items`. Clients can access and request edits to that line per contract; it holds its own identity **within the cart context**. This neither requires line items to survive once the cart is deleted, nor requires a separate database, nor means callers can edit every field.

### 2.4. Sub-resources and related resources are not the same

An order may **relate** to a payment:

```text
/v1/orders/o_204
/v1/payments/pay_501
```

Payments may have lifecycles, permissions, reference numbers, and an authoritative system independent of Orders. Simply because a UI displays payment details under an order **does not mean** Payments are sub-resources owned by the Orders API. Orders can return a link to the payment or expose a read-only `paymentSummary`, while capture/refund actions belong to the Payments API.

## 3. Decision criteria: attribute or sub-resource?

There is no mechanical rule that "objects become resources, scalars remain attributes". Consider the full picture of signals:

| Criterion | Favors **attribute/embedded object** | Favors **sub-resource** |
|---|---|---|
| **Identity** | Needs no separate identification outside parent resource | Has ID/URI clients need to store, point to, or reference |
| **Lifecycle** | Created, modified, deleted mostly alongside parent | Can be added, edited, deleted, closed, or tracked separately |
| **Cardinality** | Usually a single value or small simple group | A potentially growing set with per-element identity |
| **Business operations** | Changing value is part of updating parent | Has distinct actions, validation rules, or states |
| **Access permissions** | Policy typically matches parent resource | Significant differences in view/edit permissions per item |
| **Concurrency** | Can share parent's single version/ETag | Needs independent version or conflict control |
| **Caching, querying** | Almost always read together with parent | Needs separate reads, pagination, filtering, caching, or on-demand loading |
| **Size** | Embedding does not bloat response | Long lists or heavy content needing separate access |
| **Business ownership** | Same owner responsible for parent rules | Separate processing boundary; sometimes owned by another service |
| **Contract stability** | Clients only need value for display/calculation | Clients need bookmarks, links, audits, or long-term references |

**Signals guide judgment; they are not rigid prerequisites.** An attribute can still be partially updated via PATCH. A sub-resource can still depend entirely on its parent and enforce the same business invariants. Needing pagination on an entity does not mean every attribute of it needs its own API.

### Questions to ask business stakeholders

1. What meaning does this data hold if separated from the parent resource? Do users name or reference it individually?
2. Who has permission to create, edit, or delete it? Do those permissions differ from editing the parent?
3. When the parent changes or is deleted, does this data continue to exist?
4. What invariants require updating this data atomically with other parts?
5. Is there a need for separate reads, pagination, history tracking, or independent cache control?
6. Does it fall under the same business domain authority or a different one?
7. Does splitting it into a resource add more request, failure-point, and client overhead than benefit?

## 4. A decision-support flowchart

```mermaid
flowchart TD
    A[Analyze data to publish] --> B{Has separate meaning and identity to clients?}
    B -- No --> C{Has significant separate lifecycle/operations?}
    B -- Yes --> D{Within parent's business boundary?}
    C -- No --> E[Prefer attribute or value object]
    C -- Yes --> D
    D -- Yes --> F{Does separate access outweigh chatty API cost?}
    D -- No --> G[Related resource in owning system's contract]
    F -- Yes --> H[Publish sub-resource with clear URI, methods, permissions]
    F -- No --> I[Keep embedded or publish summary view as needed]
    E --> J[Check write permissions, schema, and invariants]
    G --> J
    H --> J
    I --> J
```

This diagram is a **review tool**, not an automatic endpoint generator. Treating a value initially as an attribute does not prevent the server from adding a URI for it later; however, if clients already depend on the old structure, changes still require a compatibility strategy.

## 5. Address example: same data shape, three different meanings

### 5.1. Current contact address as a customer value object

A CRM system stores only one primary contact address. This address has no separate ID, no separate workflow, and changes along with the profile:

```json
{
  "id": "c_17",
  "name": "Nguyen An",
  "contactAddress": {
    "street": "12 Hoa Street",
    "city": "Ha Noi",
    "country": "VN"
  }
}
```

A suitable approach is updating through the customer resource:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "customer-c_17-v8"

{
  "contactAddress": {
    "street": "18 Hoa Street",
    "city": "Ha Noi",
    "country": "VN"
  }
}
```

This uses **JSON Merge Patch** per RFC 7396, where objects merge according to the media type's rules and `null` removes fields. To **replace the whole object** without preserving omitted old fields, the API must define the proper mechanism: PUT on the resource representation per contract, JSON Patch (RFC 6902), or custom documented semantics. **Do not assume from a JSON sample that every PATCH follows identical rules.**

When the server enforces versioning via ETag and `If-Match`, a request carrying a stale ETag may be rejected with `412 Precondition Failed`; the client re-reads the data and decides how to update against the latest version.

### 5.2. Address book with multiple individually identified entries

Customers can save multiple addresses, label them "Home" or "Work", and pick a default address. Each address has an ID, creation timestamp, can be deleted independently, and can be linked by clients:

```text
GET    /v1/customers/c_17/addresses
POST   /v1/customers/c_17/addresses
GET    /v1/customers/c_17/addresses/a_8
PATCH  /v1/customers/c_17/addresses/a_8
DELETE /v1/customers/c_17/addresses/a_8
```

Example creating a new entry:

```http
POST /v1/customers/c_17/addresses HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "label": "Work",
  "recipient": "Nguyen An",
  "city": "Ho Chi Minh City",
  "country": "VN"
}
```

Possible response:

```http
HTTP/1.1 201 Created
Location: /v1/customers/c_17/addresses/a_8
Content-Type: application/json
ETag: "address-a_8-v1"

{
  "id": "a_8",
  "label": "Work",
  "recipient": "Nguyen An",
  "city": "Ho Chi Minh City",
  "country": "VN",
  "isDefault": false
}
```

Even though `isDefault` appears inside each address, **the invariant "each customer has at most one default address"** must be enforced across the customer's address set, not just within one row. The API must publish how the default is chosen and protect consistency under concurrent updates; do not simply let clients PATCH `isDefault: true` on multiple entries while ignoring the rule.

### 5.3. An order's delivery address is a snapshot

Order `o_204` may store `deliveryAddress` at order placement time:

```json
{
  "id": "o_204",
  "deliveryAddress": {
    "recipient": "Nguyen An",
    "city": "Ha Noi",
    "country": "VN"
  },
  "status": "CONFIRMED"
}
```

This may be an **order-owned snapshot**, distinct from `contactAddress` in CRM and distinct from `addresses/a_8` in the address book. When a customer edits their default address, confirmed orders are not automatically overwritten. If the business allows changing the delivery address before a cutoff stage, it can publish a **change request** with its own lifecycle:

```http
POST /v1/orders/o_204/delivery-address-change-requests HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access_token>

{
  "newAddress": {
    "recipient": "Nguyen An",
    "city": "Hai Phong",
    "country": "VN"
  }
}
```

In that case the new resource is the **address change request**, not necessarily the snapshot address itself. The order service enforces rules: once handed off to the carrier, it may reject changes. This example shows that resource modeling must follow **business behavior**, not merely similarly named JSON fields.

## 6. Shopping cart example: when line items should be sub-resources

The cart is the parent resource, while individual line items can be added, adjusted in quantity, or removed before checkout. `cart item` has its own identifier and operations, making child URIs a good fit.

### 6.1. Overview representation of the cart

```http
GET /v1/carts/cart_44 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "cart-cart_44-v9"

{
  "id": "cart_44",
  "currency": "VND",
  "lineCount": 2,
  "totalAmount": 350000,
  "status": "OPEN",
  "_links": {
    "self": { "href": "/v1/carts/cart_44" },
    "items": { "href": "/v1/carts/cart_44/items" }
  }
}
```

The cart publishes its line count and total amount, along with links to the item collection. The `_links` field is just an illustrative design choice: clients need a contract on how to interpret it; do not assume this is a complete HAL representation unless the HAL media type is explicitly published.

### 6.2. Accessing the collection and individual items

```http
GET /v1/carts/cart_44/items HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "items": [
    {
      "id": "li_01",
      "productId": "p_101",
      "quantity": 1,
      "unitPrice": 150000
    },
    {
      "id": "li_02",
      "productId": "p_204",
      "quantity": 2,
      "unitPrice": 100000
    }
  ]
}
```

`GET /v1/carts/cart_44/items/li_02` can be used to fetch a single line separately if the contract truly needs it. For very small carts where clients always need all lines, embedding the list directly in the cart GET is also sensible. **Creating sub-resource URIs does not require eliminating all embedded representations or summaries.**

### 6.3. Updating a line item

```http
PATCH /v1/carts/cart_44/items/li_02 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "line-li_02-v4"

{"quantity":3}
```

Assuming edits are still permitted, the server checks permissions on `cart_44`, ETag, quantity limits, availability, and pricing rules. Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "line-li_02-v5"
Cache-Control: private, no-store

{
  "id": "li_02",
  "productId": "p_204",
  "quantity": 3,
  "unitPrice": 100000
}
```

The cart total after the change must also update per the business model. **An individual line's ETag does not automatically protect cart-wide invariants**, such as a maximum of 10 products or budget limits: the server must also enforce parent-level rules within a transaction or suitable consistency mechanism. The cart representation's ETag may also need to change if total amount or line count changes.

### 6.4. When not to split individual items

For a tiny configuration with only `theme` and `locale` attributes, creating two URIs `/preferences/theme` and `/preferences/locale` forces clients to send multiple requests to load a simple screen without commensurate business value. A single `/preferences` resource with JSON containing both fields can be easier to use, version, and keep consistent.

Conversely, if a cart holds thousands of lines requiring pagination, per-line lookup, or independent item lifecycles, sub-resources become valuable. The criterion is **real need and integration cost**, not a rule that "every array must become a child endpoint".

## 7. Read-only attributes, computed data, and actions needing separate resources

A common confusion: seeing a field in a response and allowing clients to update it directly.

Example:

```json
{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "paymentSummary": {
    "status": "CAPTURED",
    "lastSyncedAt": "2026-11-26T08:00:00Z"
  }
}
```

Data to distinguish:

- `totalAmount` is a **computed attribute** of the order; direct PATCH may be disallowed because it derives from line items, taxes, and discounts.
- `status` may be an attribute of the order yet changes only via **business commands** (confirm, cancel, complete), subject to rule validation.
- `paymentSummary` may be a **read-only summary** pulled from the payment system, not a payment resource owned by Orders.
- If a refund is needed, the API can publish `POST /v1/refund-requests` in the responsible domain instead of editing `paymentSummary.status` to `REFUNDED`.

A field can be an attribute in **data terms** without being writable; an operation modifying an attribute may merit modeling as a **request resource** to record progress, rejection outcomes, history, and deduplication. Never deduce update mechanics solely from response shapes.

## 8. Nested URIs express relationships, not automatic ownership

### 8.1. Containment relationships and identity in parent context

`/v1/carts/cart_44/items/li_02` indicates that line `li_02` sits in the context of cart `cart_44`. This structure is useful because clients must identify the parent when operating. On access, the server must verify **the line actually belongs to the specified cart** and the caller has permissions for both the cart and line. Do not merely check that `li_02` exists and return data regardless of whether `cart_44` matches.

A sub-resource may still possess a global ID and another URI, such as `/v1/cart-items/li_02`; choosing one or both depends on access semantics, stability, and protection mechanisms. Avoid exposing two inconsistent write paths for the same object without clearly defining the canonical resource.

### 8.2. What if a resource moves to a different parent?

If a resource can switch parents (for instance, a document moved from project A to B), the URI `/projects/A/documents/d_5` embeds mutable relationship info. When moving projects, the old URL may become inaccurate and saved client links risk breaking.

An independent URI such as `/v1/documents/d_5` can serve as a durable identifier, expressing the `projectId` relationship or linking to the project. If a nested URI is required, clearly define move behavior: appropriate redirects, legacy URL support duration, and how permissions change. **Do not treat all nested URIs as permanently immutable identifiers.**

### 8.3. Avoid overly deep URI nesting

A path such as:

```text
/v1/customers/c_17/orders/o_204/items/li_02/shipments/s_11/events/e_9
```

forces clients to carry numerous parent identifiers, even though `shipment` or `event` may have its own managing source, lifecycle, and permissions. Instead, consider:

```text
/v1/orders/o_204
/v1/orders/o_204/items
/v1/shipments/s_11
/v1/shipments/s_11/events
```

and provide linking fields/links. There is no fixed rule saying "maximum two nesting levels"; the goal is **clear, stable, easily authorizable paths aligned with business boundaries**.

### 8.4. URI naming and method usage

Prefer nouns describing resources and consistent collection names (e.g., `orders`, `items`, `addresses`). Never use GET to perform state-changing business actions simply because `/orders/{id}/cancel` looks convenient as a URL.

An API can place a request resource under a parent, such as `POST /orders/{id}/cancellation-requests`, returning the request's `Location`. This enables tracking the **cancellation request** lifecycle separately from the order itself.

## 9. Different HTTP contracts for updating attributes vs. operating on sub-resources

| Goal | API example | What must be specified clearly |
|---|---|---|
| View profile with embedded contact address | `GET /v1/customers/c_17` | Representation, permissions, caching, potentially absent fields. |
| Edit allowed customer attributes | `PATCH /v1/customers/c_17` | Patch media type, writable fields, preconditions, validation errors. |
| View address book | `GET /v1/customers/c_17/addresses` | Filters, pagination, limits, view permissions. |
| Create address entry | `POST /v1/customers/c_17/addresses` | Creation rules, validation, `201` and `Location`. |
| View single address | `GET /v1/customers/c_17/addresses/a_8` | Parent-ownership check, ETag, caching. |
| Edit single address | `PATCH /v1/customers/c_17/addresses/a_8` | Permissions, ETag, partial-update semantics, related invariants. |
| Delete permitted entry | `DELETE /v1/customers/c_17/addresses/a_8` | When deletion is allowed; handling default/in-use addresses. |
| Request order address change | `POST /v1/orders/o_204/delivery-address-change-requests` | States, rejection rules, retry/idempotency, tracking URI. |
| View link to payment resource | `GET /v1/orders/o_204` | Returns summary/link; authoritative source is Payments. |

Common response rules:

- `200 OK`: returns current or post-update representation.
- `201 Created`: new resource created; `Location` can supply the new URI, stable within contract scope.
- `202 Accepted`: request accepted for asynchronous processing, **not yet guaranteeing final business success**.
- `204 No Content`: processed successfully without sending a body; clients use headers or re-GET per contract if fresh data is needed.
- `400 Bad Request` or `422 Unprocessable Content`: request has syntax errors or cannot be processed semantically; must be documented clearly.
- `401 Unauthorized`, `403 Forbidden`, `404 Not Found`: authentication, permissions, and resource existence; never treat nested URLs as granting permissions.
- `409 Conflict`: state/business rule conflict; e.g., cannot delete an in-use default address.
- `412 Precondition Failed`: conditions like `If-Match` no longer hold; suited for preventing lost updates.
- `428 Precondition Required`: API may require clients to send preconditions on updates.

**Never treat `404` automatically as proof a resource was deleted**: some APIs deliberately hide the existence of resources the caller lacks permission to view, and read models may lag behind. Every case must follow the API's specific policy.

## 10. Consistency and concurrent updates

### 10.1. Updating parent attributes: one ETag can guard multiple fields

If `shippingAddress` is an attribute of the cart, updating via `PATCH /carts/cart_44` typically changes the cart's version/ETag. Two actors editing the cart simultaneously can conflict; `If-Match` with a strong ETag helps clients avoid overwriting unseen changes when the server properly enforces conditional requests.

### 10.2. When splitting sub-resources, guarding items alone does not guard the set

Two clients simultaneously try to set a default address:

- Client A updates `a_8.isDefault = true`.
- Client B updates `a_9.isDefault = true`.

If each address has its own ETag and the backend checks only the individual item's ETag, both might succeed, violating the invariant of **only one default address**. The server must enforce the rule at the aggregate/address-set level or model an operation like `PUT /v1/customers/c_17/default-address` with well-defined input.

Splitting URIs for separate updates **does not split apart business consistency rules**. Transaction boundaries and conflict handling must be defined across the entire affected aggregate.

### 10.3. When sub-resources belong to another domain, transactions need extra clarity

Orders may hold `paymentSummary`, while Payments determines capture status. When Orders sends a command and times out, it must not mark `FAILED` merely because no response arrived. Intent identification, idempotency, result-tracking endpoints, and reconciliation for uncertain outcomes are needed. URI models and ownership must let implementers see **who holds authority to decide outcomes**.

## 11. Security and caching of sub-resources

### 11.1. Do not infer permissions from paths

A client permitted to call `GET /v1/customers/c_17` is not automatically permitted to edit every address or view sensitive data across all sub-resources. On `/customers/c_17/addresses/a_8`, the server must verify:

1. Caller identity and permission scopes.
2. Access permissions for customer `c_17` and address `a_8`.
3. `a_8` actually belongs to `c_17` in the API context.
4. Whether the requested **method and action** are permitted.
5. Whether returning schemas/metadata exposes unnecessary info.

Nested APIs are prone to object-level authorization bugs (IDOR/BOLA) if the backend fetches the address solely by `a_8` and skips checking its relationship to `c_17`. Testing with another user's IDs is essential in practice.

### 11.2. Cache according to resource, variance, and permissions

If public product details change rarely, `GET /v1/products/p_204` or a separately read sub-resource can use caching with suitable `Cache-Control` and `ETag`. However, customer addresses and carts are usually private data: consider `Cache-Control: private` or `no-store` per security requirements; shared caches must never mix data across tenants.

Splitting sub-resources allows caching parts independently, yet also increases request/round-trip counts. If the server returns sub-resource summaries inside the parent, define **freshness** of summaries. For example, `itemsCount` must refresh consistently with item creation/deletion per API commitments; if backed by an eventually consistent read model, document the expected lag.

### 11.3. Avoid placing sensitive data in URIs

Do not place passwords, tokens, or sensitive personal data in paths/queries just to give an attribute its own URL: URIs can appear in logs, history, analytics, and intermediaries. Use opaque identifiers, enforce access controls, and transmit sensitive data over protected channels/representations.

## 12. Performance considerations and contract size

An API that splits too many resources creates a **chatty interface**: rendering one screen requires calling customer, addresses, each cart line, each setting, each image, and each status. Conversely, embedding everything into one giant response increases bandwidth, causes latency, and complicates caching.

| Solution | When helpful | Trade-off |
|---|---|---|
| Embedded attribute in parent representation | Small data, same permissions, always read with parent | May cause frequent ETag changes and fetch unused data. |
| Sub-resource with its own URI | Separate ID, lifecycle, and operations; needs pagination or separate caching | Increases endpoint and request count; requires parent/child consistency. |
| Parent summary + link to sub-resource | Screen needs overview first, details queried on demand | Clients must handle freshness, extra loads, and unavailable links. |
| Optional embedded projection | Clients need child content with fewer round-trips | Must bound depth/size; harder authorization and caching control. |
| Composite endpoint for read model | Screen needs multi-source data, prioritizing UX | Prone to stale data; avoid turning gateways into business owners. |

Example:

```http
GET /v1/orders/o_204?include=items,deliverySummary HTTP/1.1
Host: api.example.test
Accept: application/json
```

The `include` syntax above is a **custom convention of the example**, not a mandatory HTTP parameter. If used, document invalid inputs, maximum sizes, permissions on expanded data, query-based caching, and freshness guarantees.

**Principle:** establish resource boundaries based on business semantics and manipulation rights first; choose data embedding and query optimizations as **representation** decisions afterward. The two decisions are related, not identical.

## 13. Evolving an attribute into a sub-resource without breaking clients

The API initially has:

```json
{
  "id": "c_17",
  "contactAddress": {
    "city": "Ha Noi",
    "country": "VN"
  }
}
```

Later the product adds a multi-entry address book with `/v2/customers/c_17/addresses`. A controlled transition:

1. **Define the new semantics first:** `contactAddress` originally meant contact address; is the new address book a set of saved entries or a default delivery address? Never silently alter meaning.
2. **Publish the resource collection and URIs:** add `addresses`, `addressId`, corresponding links/relationships, and operation rules.
3. **Maintain the legacy representation for an agreed window:** keep `contactAddress` as a read-only projection or alias, clarifying which entry it reflects.
4. **Establish the authoritative write source:** prevent old clients editing `contactAddress` while new clients PATCH an address entry and cause conflicting updates; if both are supported, synchronize them under one rule.
5. **Test both generations of clients:** read/write, idempotency, ETags, permissions, caching, empty lists, default addresses, and concurrent edits.
6. **Announce deprecation/versioning:** remove legacy fields/behavior only per published policy; never rely on "clients will just adapt".

In OpenAPI, schemas, operations, statuses, media types, and links can be documented as part of implementation docs. Still, OpenAPI **does not decide business boundaries on its own** and does not replace agreements on write authority, consistency, and data migration.

## 14. Error-prone design patterns

| Anti-pattern | Problem | How to handle |
|---|---|---|
| One separate endpoint per JSON field | Overly chatty API, excessive round-trips, complex contract | Group attributes sharing a lifecycle in the parent representation. |
| Always embedding a large array in parent | Huge bodies, no pagination, hard to update items | Consider child collection and per-item URIs. |
| Creating a nested resource for every nested object | Mechanical split by JSON shape rather than business semantics | Base decisions on identity, behavior, permissions, and lifecycle. |
| Creating a public URI for every database ID | Leaks storage details, creates unnecessary contract surface | Publish only resources meaningful to clients. |
| Clients PATCHing `totalAmount` or `paymentStatus` directly | Bypasses pricing logic or owning system authority | Return read-only fields; mutate via valid commands. |
| Treating nested URLs as proof of access permission | Easy to read/edit other tenants' objects | Verify permissions and actual relationships on every request. |
| Ignoring parent invariants because sub-resources have ETags | Produces invalid overall states | Define aggregate boundaries and concurrency checks at the right level. |
| Editing CRM address overwrites all order snapshots | Corrupts historical data and breaks business logic | Distinguish current profile address from order-time address. |
| Using overly deep URIs for movable objects | Links break easily, hard to route | Pick stable URIs and express relationships via links/fields. |
| Splitting resources while allowing two APIs to write without an owner | Conflicts, hard to audit and reconcile | Designate authoritative source and invariant enforcement point. |

## 15. Contract testing at both attribute and resource levels

When reviewing a new design, verify these scenario groups:

- **Identity:** does child URI `/customers/c_17/addresses/a_8` genuinely point to that exact customer and address? When parent changes or is deleted, what does the old URI mean?
- **Schema and representation:** does embedded data match dedicated read endpoints? Are summary fields like `itemsCount` clearly defined?
- **Methods:** GET is safe; POST creates with clear outcome/`Location`; PATCH obeys media type; DELETE handles business conditions and error codes.
- **Permissions:** caller permitted to read parent cannot edit child; cross-tenant callers cannot read or modify addresses simply by guessing IDs.
- **Concurrency:** two clients editing the same address with stale ETags; two clients setting two default addresses; server preserves invariants.
- **Network failures:** POST creating an address or address-change request commits yet response is lost; client has an intent-recognition mechanism on retry.
- **Caching:** modifying an item updates parent summaries/validators per contract; private data never served through shared caches.
- **Performance:** when sub-collections contain thousands of items, the API enforces page caps, stable ordering, and adequate latency.
- **Compatibility:** clients on old schemas and clients on new child URIs can coexist per transition policy.

A valuable contract test verifies **actual business state** beyond HTTP status codes. For example, after two concurrent PATCHes setting a default address, the system must never end up with two defaults regardless of the differing HTTP responses returned.

## 16. Case study: API modeling for an e-learning platform

A learning platform has the following requirements:

- `Course.title` and `Course.description` are updated together with course content.
- `Course.lessons` may contain hundreds of lessons, each with an ID, video, publish status, and distinct edit permissions.
- `Enrollment.progressPercent` is calculated from completion progress; the learner app wants to PATCH it directly to 100%.
- `Enrollment.certificate` appears only after meeting criteria, has a certificate number, issue date, and downloadable PDF.
- `Course.tags` is a small set of labels with no separate identity, always managed with the course.
- An independent billing service owns `Invoice` for course purchases.

**Questions:**

1. Which items should be attributes of course/enrollment, and which merit consideration as sub-resources or related resources?
2. Propose a set of URIs for courses, lessons, enrollments, and certificates.
3. Should learners be allowed to `PATCH /enrollments/{id}` with `{"progressPercent":100}`? What events/rules should the alternative API rely on?
4. Can Certificate still be represented as a link inside Enrollment even with its own URI?
5. If Invoice lives in the billing service, why should the Courses API not directly modify `invoice.status`?
6. Which security and concurrent-update test scenarios are critical?

**Suggested answers:**

- `Course.title`, `description`, and `tags` fit as **attributes/value objects** inside the course representation; edit rights are restricted to editors.
- `Lesson` has its own identity, lifecycle, publishing, and content, making it a strong resource candidate, e.g., `/v1/courses/course_1/lessons` and `/v1/courses/course_1/lessons/lesson_9`. If lessons can be shared across courses, consider a stable URI `/v1/lessons/lesson_9` and linking relationships.
- `progressPercent` is a **read-only derived field**. Record progress through business-permitted operations, such as `POST /v1/enrollments/enr_7/lesson-completions` with `lessonId` and deduplication, then recalculate progress.
- `Certificate` has a number/ID, history, and downloadable file, so it can have `/v1/certificates/cert_15`; enrollment provides a `certificate` link once issued. Clients cannot self-issue certificates by PATCHing a flag.
- Invoice is a **related resource owned by Payments/Billing**; Courses can display a synced `invoiceSummary` or link to the invoice, without owning payment recording rules.
- Test learner permissions against another learner's certificate, ETags during lesson editing, duplicate lesson-completion requests, and course content changes while learners are active.

Extension exercise: write a matrix covering **data item – authoritative owner – URI or property – write permissions – consistency – error codes** for these six groups. Then describe a requirement change: the platform allows moving a lesson to another course; is your proposed URI still stable?

## 17. Summary

An **attribute** is descriptive information inside a resource representation; a **sub-resource** carries distinct identifying meaning and its own interaction contract within the parent context. A JSON object does not automatically become a resource, just as a resource does not have to map to a separate database table. Boundaries should be decided by **business semantics, identity, lifecycle, permissions, invariants, read patterns, and integration cost**.

Sub-resources can use nested URIs to express relationships, yet **nested URIs do not grant permissions and do not establish data ownership**. Uphold proper HTTP semantics for reads and mutations, control concurrent updates, protect private data, define caching, and handle lost responses. A strong API contract lets clients use the model cleanly without knowing how the server organizes its database, while providing an evolution strategy that avoids breaking existing integrations.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (resources, representations, methods, statuses, conditional requests); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (URI syntax and references); [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789); [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902); [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (describing HTTP contracts).
