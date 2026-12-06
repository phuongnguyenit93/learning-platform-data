# Turning Business Concepts into Resources with Identity

In an integrated system, the sales team talks about **customers** and **orders**, the warehouse team talks about **picking batches** and **shipments**, and the accounting system cares about **invoices**. For systems to exchange data consistently over an API, it is first necessary to determine which concepts are exposed as **resources**, how each resource is identified, and how business relationships are represented.

Good resource design is the foundation of an API contract: consumers can address the same object over time, understand returned data, detect errors, and adapt when the system changes. The URI path is the visible part of this modeling decision; it should not be built simply by turning database table names or handler functions into endpoints.

## 1. From business language to resources

A **resource** is an object or concept that the API allows the consumer to identify and interact with via its state or representation. A resource may be a persistently stored entity, a collection of entities, a computed result, or a business request with its own lifecycle. A **representation** is JSON data or another format describing a resource at a point in time; the representation may change while the resource identity remains the same.

For example, order `ord_8f32` may transition from `draft` to `confirmed` and then `shipped`, yet remain the same order. The URI `/v1/orders/ord_8f32` continues to identify that exact order even as the `status` field and shipping information change.

Not every noun or verb in a business process needs to become an independent resource. Categorize them before defining paths:

| Business concept | Usually sensible modeling approach | Reason |
| --- | --- | --- |
| Customer | `customer` resource | Has its own identity and attributes, referenced by many processes. |
| Order | `order` resource | Has its own lifecycle, state, access permissions, and operations. |
| Line item in an order | Sub-resource `order item` or embedded element | Only needs its own URI when consumers need to retrieve or update individual lines. |
| Order status | `status` attribute of the order | A changing state of the same object, usually not a new object. |
| Confirm order | Controlled state transition | A business behavior; can use a status update or a request resource if history tracking and asynchronous processing are needed. |
| Order cancellation request | `cancellation` resource if it has its own approval workflow, reason, and outcome | The request itself has an identity and lifecycle, distinct from the order status. |
| List of a customer's orders | Filtered representation of the `orders` collection | A way to query a relationship; does not give each order a new identity. |

To decide whether a concept should become a resource, answer in sequence:

1. **Can individual objects be distinguished?** For example, two orders with the same customer and the same total amount are still two different orders.
2. **Does the object have its own lifecycle or state?** How independently is it created, modified, looked up, completed, or cancelled?
3. **Do integrating parties need to reference it directly?** Do they need to store its ID, reopen the object, or receive events related to that object?
4. **Where do access permissions and business rules live?** A shipment may be managed by the warehouse department separately from the order.
5. **Does it exist outside internal storage structures?** A join table or a technical field in the database is not automatically a public resource.

If a concept is just a value without its own identity (quantity, price, status), it is usually represented as an attribute. If a set of elements is managed within a parent context (the line items of an order), consider sub-resources. If it has an independent identity and lifecycle (a shipment that may be tracked by multiple systems), a top-level resource is usually more stable.

## 2. Defining identity before designing URIs

A **resource identifier** distinguishes one object from others within a published scope. A **URI** is the identifying address that consumers use in the HTTP contract. In API design, two things must be decided together: which ID is stable and which canonical URI contains that ID.

For example:

| Level | Example | Meaning |
| --- | --- | --- |
| Collection | `/v1/orders` | The set of orders the caller is allowed to view or create. |
| Specific resource | `/v1/orders/ord_8f32` | The exact order with ID `ord_8f32`. |
| Sub-resource collection | `/v1/orders/ord_8f32/items` | The line items belonging to this order. |
| Single sub-resource | `/v1/orders/ord_8f32/items/itm_02` | The line item with ID `itm_02` within the scope of order `ord_8f32`. |
| Collection query | `/v1/orders?status=confirmed` | A way to filter the order list; does not create a new identity for each order. |

### What properties does a stable identity have?

- **Unique within the specified scope:** if order IDs are system-wide unique, `/orders/{orderId}` can identify directly; if line item IDs are only unique within an order, both `orderId` and `itemId` are needed.
- **Unchanged when business attributes change:** email, phone number, display name, status, or assignee should generally not be URI keys.
- **Not reused:** the ID of a deleted or discontinued object must not be reassigned to another object if external systems still hold old references.
- **Clear allocation rules:** know which party generates the ID, when the ID appears, and whether the ID is preserved when synchronized to another system.
- **Durable enough for integration:** changing providers, splitting databases, or changing storage rules should not force consumers to bulk-update stored URIs.

An ID can be a UUID, ULID, server-issued opaque string, or business code if that code is genuinely immutable and unique by contract. There is no single ID format right for every system. Even when using hard-to-guess IDs, the API **must still check permissions on each resource**; non-sequential IDs cannot be treated as an authorization mechanism.

**Do not use personal data or frequently changing data as public IDs.** For instance, the URI `/customers/linh@example.com` exposes the email address in logs, access history, and links; when the email changes, the identity is also affected. `/customers/cus_42` with `email` as an attribute is usually safer and more durable.

### Internal IDs, business codes, and external system IDs

In integration, the same order may carry multiple codes: the API-issued ID, the order number shown to the customer, and the ERP system ID. These codes are **not inherently equivalent**.

~~~json
{
  "id": "ord_8f32",
  "orderNumber": "SO-2026-1048",
  "externalReferences": [
    {
      "system": "erp",
      "externalId": "ERP-75910"
    }
  ]
}
~~~

Here, `id` is the key used in the canonical URI; `orderNumber` is the order number for business operations; `externalReferences` are mapping keys during synchronization. Rules are needed for cases where two systems send the same order, an external system changes its code, or a record has not yet been synchronized. If lookup by external code is supported, use a well-defined query (for example `GET /v1/orders?sourceSystem=erp&externalId=ERP-75910`) instead of automatically substituting every kind of external code for the canonical ID.

## 3. End-to-end example: sales, warehouse, and shipping integration

Suppose the sales system creates an order; the warehouse system needs to read line items to prepare for dispatch; the shipping partner needs to reference the order when creating a shipment. The systems need a common language while potentially owning different data.

~~~mermaid
flowchart LR
    C["Customer<br/>customerId"] -->|"places"| O["Order<br/>orderId"]
    O -->|"contains"| I["Order Item<br/>orderId + itemId"]
    O -->|"fulfilled by"| S["Shipment<br/>shipmentId"]
    S -->|"has"| T["Delivery Tracking<br/>status / events"]
~~~

From this business model, a decision table can be established:

| Resource | Proposed canonical URI | Identity and boundaries |
| --- | --- | --- |
| Customer | `/v1/customers/{customerId}` | Customer has its own ID; independent of email. |
| Order | `/v1/orders/{orderId}` | Order has its own ID, referenced by warehouse and shipping. |
| Order item | `/v1/orders/{orderId}/items/{itemId}` | Line ID only has meaning within the order; exists alongside the order. |
| Shipment | `/v1/shipments/{shipmentId}` | Shipment has its own journey and status; contains `orderId` to link. |
| Customer's order list | `/v1/orders?customerId={customerId}` | Collection query; `/customers/{customerId}/orders` can be added as a convenience path. |

Shipment is placed at `/shipments/{shipmentId}` because it can be looked up by shipment ID, updated according to delivery progress, and is not necessarily managed as an internal element of the order. Conversely, an order item usually loses independent meaning when separated from its order. This choice is based on **lifecycle and referencing patterns**, not merely on one-to-many relationships in the database.

In cases where both `/customers/{customerId}/orders/{orderId}` and `/orders/{orderId}` exist, the canonical URI must be explicitly published. If `orderId` is globally unique and an order can change its assigned customer according to business rules, the standalone URI `/orders/{orderId}` usually avoids changing addresses when the relationship changes.

### Representation of an order

Example of a response reading an order, where `links.self` lets the caller know the canonical address and relational IDs are explicitly expressed:

~~~http
GET /v1/orders/ord_8f32 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "id": "ord_8f32",
  "orderNumber": "SO-2026-1048",
  "customerId": "cus_42",
  "status": "confirmed",
  "currency": "VND",
  "totalAmount": 250000,
  "items": [
    {
      "id": "itm_01",
      "sku": "SKU-RED-01",
      "quantity": 2,
      "unitPrice": 125000
    }
  ],
  "links": {
    "self": "/v1/orders/ord_8f32",
    "customer": "/v1/customers/cus_42"
  }
}
~~~

The JSON above is just **one representation**. After shipping, `status` may become `shipped`; the order's URI remains `/v1/orders/ord_8f32`. Line items can be embedded in the order to reduce the number of calls; only publish `/items/{itemId}` URIs if there is a contractual need to manipulate or retrieve individual lines.

### Creating and retrieving by identity

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "cus_42",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_8f32
Content-Type: application/json

{
  "id": "ord_8f32",
  "status": "draft",
  "links": { "self": "/v1/orders/ord_8f32" }
}
~~~

The server assigns `orderId`, responds with `201 Created`, and indicates the new resource URI in `Location`. Afterward, the warehouse system can `GET /v1/orders/ord_8f32`; the shipping system attaches the same `orderId` to the shipment. The systems reference the same object without guessing from sequence numbers or customer details.

For integrations with retry mechanisms on connection loss, **deduplication rules** must be defined separately: an idempotency key, a request ID from the source system, or business-level duplicate detection rules. An idempotency key identifies *a single creation attempt*; it is not necessarily the durable ID of the order. Do not assume two identical `POST` requests will create the same resource unless the contract specifies it.

## 4. Designing URIs that express resource meaning

Once the model and IDs are established, design URIs so integrators can predict the object being accessed:

| Principle | Appropriate example | Problematic approach |
| --- | --- | --- |
| Use nouns for resources, typically plural | `/orders`, `/orders/{orderId}` | `/getOrder`, `/createNewOrder` |
| Use path for identity and true hierarchy | `/orders/{orderId}/items/{itemId}` | `/orderItem?id=itm_02` when ID is only unique per order but `orderId` is missing |
| Use query for filtering, sorting, pagination | `/orders?status=confirmed&limit=20` | `/orders/confirmed/page/1` if `confirmed` is only a filter status |
| Prefer business-stable names | `/shipments/{shipmentId}` | `/tbl_delivery_records/{primaryKey}` |
| Avoid embedding volatile state in identifying URIs | `/orders/{orderId}` with `status` in JSON | `/orders/confirmed/{orderId}` |
| Keep casing and conventions consistent | `/order-items` if a top-level collection is needed | Mixing `/orderItems`, `/Order_Item`, `/orders-items` |

Plural, lowercase, and hyphen conventions make APIs readable but are not HTTP protocol requirements. What matters more is **consistency within the published contract**. The `/v1` segment in the examples is one way to manage versions; an API may also use another versioning approach. Choose a consistent strategy to avoid unexpected URI changes when expanding the contract.

Do not nest URIs too deeply merely to mirror an entire organizational chart. For example:

~~~text
/companies/{companyId}/regions/{regionId}/warehouses/{warehouseId}/orders/{orderId}/shipments/{shipmentId}
~~~

If a shipment is identified by `shipmentId` and can switch warehouses, `/shipments/{shipmentId}` is a more durable address. Warehouse, region, and company details are returned as attributes or permission-checked links. Conversely, parent-child structure remains useful when the child identifier genuinely depends on the parent, such as `/orders/{orderId}/items/{itemId}`.

For many-to-many relationships or data viewed from multiple angles, distinguish a **resource's canonical URI** from a **convenience browsing path**. You can support `GET /customers/cus_42/orders` to list a customer's orders, while each order still returns `links.self` as `/orders/{orderId}`. This avoids creating multiple ambiguous identities for the same object.

## 5. When business behavior can become a resource

A common mistake is treating every operation as a verb endpoint (`/cancelOrder`, `/approveOrder`). Before deciding, ask: does the behavior produce a **result that needs to be tracked separately**?

**Case A — updating the state of the resource itself.** If the contract allows modifying attributes and the server validates legal state transitions, you can use:

~~~http
PATCH /v1/orders/ord_8f32 HTTP/1.1
Content-Type: application/merge-patch+json

{ "status": "confirmed" }
~~~

The server must still validate permissions, the `draft → confirmed` transition rule, line item validity, and other conditions. Having a `status` field in JSON does **not** mean the caller can freely assign any value.

**Case B — business request with its own lifecycle.** If cancelling an order requires a reason, an approver, and asynchronous processing, the cancellation request can be modeled as a resource:

~~~http
POST /v1/orders/ord_8f32/cancellations HTTP/1.1
Content-Type: application/json

{ "reason": "customer_request" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord_8f32/cancellations/can_91
Content-Type: application/json

{
  "id": "can_91",
  "orderId": "ord_8f32",
  "status": "pending"
}
~~~

In this example, `cancellation` has an ID and a `pending` status, which may later become `approved` or `rejected`. A `202 Accepted` response means the server has accepted the **processing request**, not yet confirming the order is cancelled. When using this model, the contract must specify how to read results, handle duplicate requests, and what effect it has on the order. Do not create a "request" resource just to rename a function when callers have no need to track it.

## 6. Identity tied to authorization, errors, and compatibility

**Identity is the prerequisite for referencing; access permission is the prerequisite for operating.** Upon receiving `GET /v1/orders/ord_8f32`, the server must determine whether the caller is authorized to view *that specific* order within the appropriate organization or tenant. A valid ID does not grant permission. This rule is especially important in multi-tenant enterprise APIs where two tenants may share the service.

Several principles directly affect the contract:

- Do not trust `tenantId`, `customerId`, or `orderId` supplied by the client to infer permissions; always check based on caller identity and granted relationships.
- Avoid putting emails, document numbers, tokens, or secrets in paths/queries; URIs frequently appear in logs, monitoring tools, and request history.
- Specify responses when a resource does not exist or access is unauthorized. `404 Not Found` can be used to avoid disclosing an object's existence; `403 Forbidden` is appropriate when policy allows explicitly reporting missing permission.
- `400 Bad Request` is typically for syntactically invalid requests; `404` for resource not found; `409 Conflict` for state conflicts or duplicate-creation rules; `422 Unprocessable Content` can be used when data is syntactically valid but violates business rules. Publish consistent usage and machine-readable error codes.
- Renaming JSON fields, adding optional fields, or adding filters can be compatible changes; changing the meaning of `id`, changing the canonical URI format, or reusing IDs can break references and existing integrations.

When URIs must be migrated due to system redesign, define a compatibility policy and migration roadmap: support window for old paths, canonical URI links in responses, ID mapping strategies, and handling for clients with saved bookmarks. Do not expect external systems to guess new paths from a new database structure.

## 7. Process for applying to a new problem

Suppose the business states: *"Suppliers send purchase requests; the warehouse records each package; accounting pays for each delivery."* Before writing endpoints, follow six steps:

1. **Gather use cases.** Who needs to create, look up, update, and reconcile data? Which system is the authoritative source for each attribute?
2. **Separate nouns, behaviors, and attributes.** Resource candidates may be `purchaseOrder`, `package`, `delivery`, `payment`; `quantity` and `status` are usually attributes; `approve` is a behavior.
3. **Define IDs and lifecycles.** Purchase requests have IDs issued by the purchasing system; do packages have their own codes or only sequence numbers within a delivery? Can a payment exist independently of an order?
4. **Choose canonical URIs and represent relationships.** Decide on `/purchase-orders/{id}`, `/deliveries/{id}`, `/payments/{id}`, or sub-resources when IDs are scoped to a parent; define linking fields between them.
5. **Design interactions and errors.** Specify how to create, read, update, and list; responses when a resource does not exist yet, state disallows the action, data is duplicated, or the caller lacks permission.
6. **Test for changeability.** If a warehouse is renamed, a supplier changes, or a database moves, do published IDs and URIs remain valid? If multiple systems view the same resource, do they agree on its identity?

### Pre-contract sign-off checklist

- [ ] Each resource is described by a business concept and has a reason for dedicated access.
- [ ] Uniqueness scope, issuer, immutability, and reusability of each ID are defined.
- [ ] The canonical URI of each resource is clear; query/relationship paths do not cause identity ambiguity.
- [ ] States, attributes, and actions are distinguished from resources with their own lifecycle.
- [ ] Parent-child relationships are based on lifecycle and ID scope, not solely on foreign keys.
- [ ] Creation, retrieval, duplicate handling, business errors, and permission checks are defined.
- [ ] Internal data or architecture changes do not force integrators to change stored identities.

## 8. Self-check on modeling

**Scenario 1.** A customer changes their phone number. If the API uses `/customers/{phoneNumber}`, what happens to systems storing the old address? The solution is to issue a stable `customerId` and keep the phone number as an editable attribute.

**Scenario 2.** An order transitions from `confirmed` to `shipped`. Is it necessary to change `/orders/confirmed/{id}` to `/orders/shipped/{id}`? No: the state changes, while the object keeps its identity `/orders/{id}`. Lists by status should use filter parameters.

**Scenario 3.** Each source system uses order number `12345` for different orders. Can `/orders/12345` be used directly? No, unless the contract adds a uniqueness scope (for example by source system) or the server issues its own IDs. Public API IDs and external system codes must be clearly distinguished.

**Scenario 4.** An order cancellation request may wait two days for approval. Should "cancelled" be returned immediately upon receiving the request? No. A cancellation request resource with an ID, status, and lookup URI accurately reflects the processing workflow.

**Key takeaway:** resource modeling begins by identifying **which objects exist, who needs to reference them, and what keeps them the same object over time**. When decisions about identity, lifecycle, and relationships are clarified, URIs, JSON, HTTP, and compatibility mechanisms become a trustworthy integration contract.
