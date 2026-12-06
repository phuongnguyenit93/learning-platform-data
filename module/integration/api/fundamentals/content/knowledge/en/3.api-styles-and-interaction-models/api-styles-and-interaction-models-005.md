# Resource-Oriented APIs and Operation-Oriented APIs

## 1. Two Ways to Frame an API Design

Suppose a sales system wants partner applications to perform three tasks: view an order, update a shipping address, and request order confirmation. There are at least two ways to organize the API:

- **Resource-oriented API:** models entities with identity, state, and lifecycle such as `orders`, `shipments`, and `reservations`; interactions revolve around them.
- **Operation-oriented API:** models **business actions or capabilities** the system provides, such as `calculateShippingFee`, `confirmOrder`, or `reserveInventory`; callers invoke a clearly named action.

Both styles express **the communication contract between systems**, emphasizing different aspects. They are also not separate transport protocols: both can use HTTP and JSON. A real API may combine both styles as long as naming, behavior, and error conventions remain consistent.

| Design Question | Resource-Oriented | Operation-Oriented |
| --- | --- | --- |
| What is the central unit? | A resource with identity and state | A business command or action |
| How does the caller think? | "Which resource do I need to read/create/update/delete?" | "What task do I want the system to perform?" |
| Common HTTP shape | `GET /orders/{id}`, `PATCH /orders/{id}`, `POST /orders` | `POST /orders/{id}:confirm`, `POST /operations/calculate-shipping` |
| What needs explicit definition? | Identity, representations, relationships, lifecycle | Preconditions, parameters, effects, outcomes |
| Design risk | Forcing complex workflows into a single-field update | Creating too many ad-hoc action endpoints with inconsistent conventions |

Never conclude "resource-oriented is always better" or "operation-oriented is wrong." **The right model depends on the business domain, how consumers use the system, and the guarantees the contract must uphold.**

## 2. Resource-Oriented APIs: Representing Stable Entities

A **resource** is a concept identified by the API so consumers can reference and interact with it. Examples include an order, line item, shipment, customer profile, or refund request. A resource does not have to correspond one-to-one with a database row. It can be an aggregation across tables, multiple services, or a point-in-time computation.

For example, the sales service exposes:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-5831-rev-7"

{
  "id": "ORD-5831",
  "status": "DRAFT",
  "items": [
    {"sku": "SKU-1024", "quantity": 2, "unitPrice": 150000}
  ],
  "currency": "VND",
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "country": "VN"
  },
  "revision": 7
}
```

The resource `/v1/orders/ORD-5831` has identity `ORD-5831`; the JSON representation shows its current state and the fields the caller is permitted to view. In production, the API must explicitly specify currency, monetary units, pricing rules, statuses, and authorization rules. These values and paths are purely illustrative.

### 2.1. Nouns in the URI, Semantics in the HTTP Method

In resource-oriented HTTP APIs, a familiar convention is naming resources in the URI while using **HTTP methods to express generic operations**:

| Method | Example | Typical Meaning | HTTP Properties |
| --- | --- | --- | --- |
| `GET` | `GET /v1/orders/ORD-5831` | Retrieve a representation of the order | Safe and idempotent |
| `POST` | `POST /v1/orders` | Submit data for the collection resource to process, often creating an order | Not safe or idempotent by default |
| `PUT` | `PUT /v1/orders/ORD-5831` | Create or replace the target resource's representation per contract | Idempotent in intended effect |
| `PATCH` | `PATCH /v1/orders/ORD-5831` | Apply a set of partial modifications to a resource | Not idempotent by default; depends on the patch operation |
| `DELETE` | `DELETE /v1/orders/ORD-5831` | Request removal of the target resource's association per service semantics | Idempotent in intended effect |

**Safe** means the caller is not requesting a state change as the intended effect of the operation; the server may still write logs or analytics. **Idempotent** means the intended effect of multiple identical requests is equivalent to one request—not that the HTTP status code or response body must always be identical. For instance, the first `DELETE` may return `204` and a subsequent one `404`, while the resource remains removed as intended.

Do not use `GET /orders/ORD-5831/delete` to delete an order or `GET /orders/ORD-5831/confirm` to confirm one. `GET` requests can be re-invoked by browsers, caches, or link checkers; using them to trigger business side effects violates HTTP semantics and introduces risk.

### 2.2. Collections, Singleton Resources, and Sub-Resources

An illustrative hierarchy:

```text
/v1/orders                     - order collection
/v1/orders/ORD-5831            - a single order
/v1/orders/ORD-5831/items      - line items of the order
/v1/orders/ORD-5831/shipments  - related shipments
/v1/shipments/SHP-9027         - a shipment with its own identity
```

When ownership relationships help callers, nested URIs can be intuitive. However, avoid unbounded nesting such as `/customers/{id}/orders/{id}/items/{id}/...` when child resources already have independent identities and can be reached via shorter URIs. **URIs describe how external callers reference data**—they do not have to mirror internal tables or the entire object graph.

For `GET /v1/orders`, the contract must specify filtering, sorting, pagination, page limits, and list permissions. For example:

```http
GET /v1/orders?status=DRAFT&limit=20&cursor=eyJpZCI6... HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

`cursor` is an opaque server-generated token; clients should not parse its structure or modify it. Never assume every caller allowed to read one order is also allowed to list all orders.

### 2.3. Creating and Updating Resources

Order-creation example:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-ORD-5831

{
  "clientOrderId": "SHOP-5831",
  "items": [{"sku": "SKU-1024", "quantity": 2}]
}
```

An appropriate success response:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-5831
Content-Type: application/json

{
  "id": "ORD-5831",
  "status": "DRAFT"
}
```

`201 Created` paired with `Location` helps callers identify the newly created resource. The `Idempotency-Key` header in this example is an **application-defined mechanism**, not an automatic property of every `POST` request. Document its scope, key retention window, handling of mismatched payloads, and how retry responses are returned.

Example of updating the shipping address while an order is still in `DRAFT`:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-5831-rev-7"

{
  "shippingAddress": {
    "city": "Da Nang",
    "country": "VN"
  }
}
```

Here `application/merge-patch+json` expresses JSON Merge Patch per RFC 7396. With Merge Patch, **properties omitted from the patch remain unchanged**, while a `null` value deletes the corresponding property. In the example, `city` changes to `Da Nang` and `country` is set to `VN`, while any other fields in `shippingAddress` remain intact. Real designs must document which fields are editable or deletable and validate required fields to prevent unintended data changes.

`If-Match` instructs the server to apply the update only if the resource version still matches the ETag the client read; otherwise, the server typically returns `412 Precondition Failed`. This reduces the risk of one application overwriting another's update. For this check to work reliably, the server must enforce the precondition atomically at the point of state change.

## 3. Operation-Oriented APIs: Expressing Business Capabilities Directly

**Operation-oriented APIs** organize the interface around named actions such as `confirmOrder`, `calculateShippingFee`, `issueRefund`, and `reserveStock`. This modeling resembles **RPC (Remote Procedure Call)**: the client invokes a parameterized operation and receives a result, regardless of transport. Operation-oriented APIs can run over HTTP/JSON, gRPC, or other protocols; RPC is a calling style, not a single library or URL format.

Example of an order-confirmation operation:

```http
POST /v1/order-operations/confirm HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: confirm-ORD-5831-once

{
  "orderId": "ORD-5831",
  "expectedRevision": 7
}
```

Illustrative success response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "revision": 8,
  "confirmedAt": "2026-11-27T09:30:00Z"
}
```

Instead of saying "set the `status` field to `CONFIRMED`," the consumer explicitly says "**confirm this order**." The provider can verify permissions, address validity, stock availability, payment deadlines, and business invariants before transitioning state. The contract must clarify what happens if the order is already confirmed, cancelled, out of stock, or receives concurrent confirmation requests.

### 3.1. Naming Operations with Clear Intent

Common forms include:

| Form | Example | Notes |
| --- | --- | --- |
| Action appended to resource path | `POST /v1/orders/ORD-5831:confirm` | Emphasizes an action on a specific order; `:confirm` is an API URI convention, not special HTTP syntax |
| Standalone action endpoint | `POST /v1/order-operations/confirm` | `orderId` is passed in the body; fits RPC-over-HTTP interfaces |
| Resource representing the action request | `POST /v1/order-confirmations` | A resource-oriented option when a "confirmation attempt" has its own identity, status, or tracking needs |

All three can satisfy the same requirement while highlighting different entities. Avoid exposing multiple equivalent styles without reason, as consumers will struggle to tell which one is the canonical contract.

### 3.2. What Does an Action Contract Need?

For `confirmOrder`, a solid contract must describe:

- **Inputs:** order ID, expected revision, authentication credentials, and duplicate-prevention key if applicable.
- **Preconditions:** order exists and is within the caller's scope; current state permits confirmation; order data is complete; payment/inventory requirements are met.
- **Success effects:** order transitions to confirmed, timestamp and revision are recorded; any emitted events or downstream triggers must follow explicit rules.
- **Failure behavior:** whether partial side effects can occur, error codes, and retryability; if compensation is needed, what mechanism is exposed.
- **Repeated calls:** whether the operation is business-idempotent; how duplicate-prevention keys work and for how long; what is returned if the order is already confirmed.
- **Performance and reliability:** timeouts, rate limits, synchronous vs. asynchronous execution, and how progress is observed.

These items form the **behavioral contract**. A clearly named action endpoint without explicit outcome and retry rules is still difficult to integrate safely.

### 3.3. Pure Computation Operations vs. State-Changing Operations

Not every action produces side effects. For example, `calculateShippingFee` may compute a shipping quote without booking a carrier or initiating payment. Because inputs can be complex, an API might expose `POST /v1/shipping-operations/calculate-fee` with a body containing destination address and parcel list.

However, **HTTP `POST` is not safe or idempotent by default**, even when a business operation is designed to compute without side effects. If the contract promises zero state change and safe recomputation, state it explicitly. Using `POST` for queries also affects HTTP caching and intermediaries; do not assume it is cached automatically like `GET`.

If calculation results must be referenced and used later, you can model a quote as a resource `/v1/shipping-quotes/{id}`. Moving from a pure operation to an identified resource should be driven by business needs, not merely to satisfy a URL naming preference.

## 4. The Same Business Flow from Two Perspectives

Consider the flow "create order → confirm order → track shipment."

```mermaid
flowchart LR
    subgraph R["Resource-oriented approach"]
        R1["POST /orders"] --> R2["GET /orders/{id}"]
        R2 --> R3["POST /order-confirmations"]
        R3 --> R4["GET /shipments/{id}"]
    end
    subgraph O["Operation-oriented approach"]
        O1["POST /operations/create-order"] --> O2["POST /operations/get-order"]
        O2 --> O3["POST /operations/confirm-order"]
        O3 --> O4["POST /operations/track-shipment"]
    end
```

These two flows are **illustrative structural comparisons**; they do not imply that every HTTP RPC API must use `POST` for reads, or that every resource API must introduce a separate confirmation resource. A practical design can read orders with `GET` while using `POST /orders/{id}:confirm` when confirmation checks rich business rules.

### 4.1. When "Updating Status" Is Not Enough

Suppose an application sends:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Content-Type: application/merge-patch+json

{"status": "CONFIRMED"}
```

This form **can be valid** if the contract lets clients request state transitions and the server enforces all business rules. Yet it easily invites the misconception that `status` is an ordinary field anyone can edit freely. When confirming an order triggers multiple commitments (reserving stock, charging fees, initiating fulfillment), a named action expresses **intent** much more clearly.

Thus the choice is not merely "noun vs. verb in the URI," but **whether the caller asks for a target state or invokes a conditional business capability**. Either way, the provider must enforce invariants.

### 4.2. Modeling Long-Running Confirmations

Suppose confirmation must contact payment and inventory systems and can take significant time. Two contract options are common:

1. **Synchronous:** the API returns success only after confirmation is definitively resolved. Callers must enforce suitable timeouts; a timeout does not prove the transaction never happened.
2. **Asynchronous:** the API accepts the request and returns `202 Accepted` with an operation/progress resource URI for tracking. `202` only confirms receipt for processing—**not that the business operation finished**.

Example of the asynchronous model:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-7781
Content-Type: application/json

{
  "operationId": "OP-7781",
  "status": "PENDING"
}
```

The client can then query `GET /v1/operations/OP-7781`. The action-submission endpoint and the progress-reading endpoint are distinct concepts; **it is entirely valid to use an operation-oriented call to start work and a resource-oriented endpoint to track it**. Publish expiration rules, error states, retries, authorization, result retention, and whether the operation can be cancelled.

## 5. Comparing HTTP Handling, Errors, and Compatibility

### 5.1. HTTP Method Differences Have Real Consequences

| Need | Common Resource-Oriented Form | Common Operation-Oriented Form | What to Verify |
| --- | --- | --- | --- |
| Read data | `GET /products/{id}` | `POST /operations/get-product` or RPC read | `GET` provides safe/idempotent semantics and standard caching support |
| Create entity | `POST /orders` | `POST /operations/create-order` | ID return and reconciliation when response is lost |
| Partial update | `PATCH /orders/{id}` | `POST /operations/update-shipping-address` | Patch format, preconditions, concurrency conflicts |
| Trigger business transition | `POST /order-confirmations` | `POST /orders/{id}:confirm` | Business outcome, idempotency, side effects |
| Long-running job | `POST /jobs` then `GET /jobs/{id}` | `POST /operations/rebuild-index` then query operation | Distinguish request acceptance from task completion |
| Batch processing | `POST /batch-jobs` or batch resource | `POST /operations/approve-orders` | Partial results, batch limits, retries, idempotency |

When using HTTP, **do not ignore HTTP semantics just because an API is operation-oriented**. A command endpoint may use `POST`, yet should still use meaningful status codes, `Content-Type`, authentication controls, and consistency rules.

### 5.2. Distinguishing Shape Errors from Business Errors

Example contract for `confirmOrder`:

| Scenario | Suggested HTTP Status | Meaning |
| --- | --- | --- |
| Malformed JSON, missing required field | `400 Bad Request` | Invalid request |
| Missing or invalid credentials | `401 Unauthorized` | Lacks valid authentication |
| Client lacks permission to confirm this order | `403 Forbidden` | Not authorized to perform action |
| Order does not exist under access policy | `404 Not Found` | Not found or intentionally concealed |
| Order already cancelled, cannot confirm | `409 Conflict` | Current state conflicts with the command |
| `If-Match` does not match ETag | `412 Precondition Failed` | Resource changed since it was read |
| Request quota exceeded | `429 Too Many Requests` | Must respect wait/retry policy |
| Downstream dependency temporarily unavailable | `503 Service Unavailable` | May consider safe retry |

Structured error codes should let consumers distinguish causes—for instance, `ORDER_CANCELLED` and `INSUFFICIENT_STOCK` are both state-related errors yet require different handling. Avoid returning HTTP `200` for every business failure and expecting callers to parse a human-readable `message` string; if you do, the contract must be exceptionally explicit and accept the monitoring and HTTP-intermediary consequences.

### 5.3. Breaking Changes in Both Styles

A resource-oriented API breaks when required fields are removed, currency units change, URI structures shift, `PATCH` semantics alter, or cache policies break assumptions. An operation-oriented API breaks when an operation is renamed, required parameters are added, the meaning of "success" changes, statuses are removed, or retry rules shift.

Both sides must agree on ignoring unknown response fields, enum extension behavior, versioning rules, and deprecation schedules. **Adding `/v2` or a new operation name does not automatically guarantee compatibility**; identify which consumers are affected and how they will migrate.

## 6. Choosing an API Style Based on Integration Needs

Rather than debating "REST vs. RPC" in the abstract, examine how the system is used. These signals point toward verifiable choices:

| Requirement Signal | Leans Toward | Rationale |
| --- | --- | --- |
| Entities with identity and lifecycle that multiple clients read/update | Resource-oriented | URIs, representations, filtering, linking, and HTTP methods standardize cleanly |
| Clients need to browse lists, filter, paginate, or cache responses | Resource-oriented | Suits collection design and `GET` reads |
| Business capability is a multi-step command with special preconditions and side effects | Operation-oriented or command resource | Expresses intent and pre/postconditions more clearly |
| Outcome is an entity requiring lookup, audit, or long-lived state | Resource, even if triggered by a command | Independent ID and state simplify lifecycle management |
| Communication consists mainly of parameterized computations/calls | Operation-oriented | Simpler when there are no managed domain entities |
| Many systems rely on the API long-term | Either style still needs a rigorous contract | Versioning, schemas, errors, security, and observability matter more than URL style |

### 6.1. Following a Decision Flow

```mermaid
flowchart TD
    A["New integration requirement"] --> B{"Are there entities with IDs and lifecycles<br/>that clients reference?"}
    B -->|Yes| C["Design resources and their representations"]
    B -->|No| D["Describe operations and inputs/outputs"]
    C --> E{"Does the operation have complex logic<br/>or long execution?"}
    E -->|No| F["Use standard HTTP methods and enforce invariants"]
    E -->|Yes| G["Consider a named action or job/command resource"]
    D --> G
    F --> H["Publish error, authorization, retry, and version contracts"]
    G --> H
```

This diagram is a guide, not a rigid algorithm. An order is a resource, yet "confirm order" may still be modeled as an action; a shipping quote calculation can become a quote resource if an audit trail is needed.

### 6.2. Three Options for One Practical Scenario

Requirement: a buyer requests a refund.

**Option A – mutate order status:** `PATCH /orders/{id}` with `status: REFUNDED`. This easily implies the client has authority to declare a refund completed, whereas payment processing may take time or be declined. Requires strict controls if used.

**Option B – invoke an action:** `POST /orders/{id}:request-refund` with amount, reason, and a duplicate-prevention key. This clearly states the client is only **requesting** processing, though progress and outcome lookup must be documented.

**Option C – create a refund-request resource:** `POST /refund-requests`, returning `201` or `202` per contract along with a `refundRequestId` to track status. Especially helpful when refunds involve multi-step workflows, auditing, disputes, or asynchronous execution.

The choice hinges on whether the caller is **updating an existing entity's state**, **invoking a capability**, or **tracking a new request with its own lifecycle**. In larger systems, options B and C can even combine: a command creates a tracked request resource and returns its ID.

## 7. Shared Requirements for Any Reliable API

### 7.1. Security and Access Control

For resource read APIs, knowing an `orderId` does not grant permission to view the order; enforce authorization **on the resource itself**. For action APIs, permission to read an order does not grant permission to confirm, cancel, or refund it. The server must verify **identity, resource-level permission, and action-level permission**.

For instance, a token with scope `orders:read` only allows viewing authorized orders. Confirming may require `orders:confirm` plus verification that the order belongs to the caller's unit. Regardless of style, limit sensitive data in responses, enforce TLS in transit, and keep tokens out of logs and error messages.

### 7.2. Retries, Concurrency, and Consistency

A `POST` request creating an order or executing a command may have been processed by the server even if the client never receives a response. Contracts must define an **idempotency key** or a lookup/reconciliation mechanism before retrying so orders or refunds are not duplicated.

For resources edited by multiple actors, ETag/`If-Match` or another optimistic concurrency mechanism prevents lost updates. For multi-step business operations, document intermediate states, completion criteria, and how discrepancies are resolved. Never assume HTTP `200` guarantees every downstream service succeeded if the contract allows asynchronous processing.

### 7.3. Performance and Operability

Resource read APIs can leverage caching and pagination where data permits. Operation APIs often require execution timeouts, quotas, and long-running tracking. Both styles require payload limits, latency monitoring, rate limits, tracing, and stable error codes. A clean URL structure does not solve performance problems if the backend fans out to many services and can fail partially.

## 8. Common Design Pitfalls

| Pitfall | Why It Hurts Integration | Improvement |
| --- | --- | --- |
| `GET /orders/{id}/cancel` cancels an order | Violates `GET` safe semantics; risks unintended side effects | Use a state-changing operation with an appropriate HTTP method and explicit result |
| Every endpoint is `POST /execute` with `{"action":"..."}` | Obscures supported operations, permissions, and schemas | Name operations/resources explicitly and document separate contracts |
| Using `PATCH` for every business action | Clients may assume conditional state fields can be edited arbitrarily | Separate editable attributes from guarded business commands |
| Naming resources after internal database tables | Couples clients to internal implementation details | Model resources around external consumer needs |
| Order/refund creation commands lack safe retry support | Timeouts easily cause duplicate transactions | Design idempotency, result lookup, and explicit retention windows |
| Long-running actions return `200` with vague "processing" text | Unclear when work finishes; hard to debug failures | Return an appropriate status code, operation/job ID, and state model |
| Missing per-order or per-operation authorization | Callers can access others' orders or perform unauthorized actions | Enforce object-level and action-level authorization |

## 9. Design Exercise

A hotel-booking platform supports four needs: checking room availability, creating a booking, changing check-in dates before a cutoff, and requesting a refund on cancellation.

**Requirement 1: Check room availability by date.** Try designing `GET /rooms/availability?from=...&to=...` or a quote query endpoint. Clarify date ranges, time zones, guest count, data freshness, and whether checking availability creates any hold commitment.

**Requirement 2: Create a booking.** You might design `POST /reservations` returning a new ID. The contract must specify pricing semantics, creation preconditions, no-availability errors, and timeout handling.

**Requirement 3: Change check-in date.** You could use `PATCH /reservations/{id}` if merely updating fields under simple rules, or `POST /reservations/{id}:reschedule` if room availability, pricing, and change policies must be re-evaluated. Both must publish preconditions, outcomes, and concurrency handling.

**Requirement 4: Refund.** You could use `POST /refund-requests` to create a tracked request resource, or a refund command with a status-lookup endpoint. Never let clients directly set `paymentStatus: REFUNDED` before payment confirmation.

Verify your design with four questions: **Is the caller referencing a resource or invoking a business capability; when is the result considered complete; is retrying safe; and does this identity hold permission for both the target entity and the specific action?**

## 10. Pre-Publication Checklist

1. **Business boundaries:** clearly name the entities or capabilities the API provides without exposing internal database layouts as part of the contract.
2. **Interface:** URIs, methods, schemas, HTTP statuses, error format, and success/failure examples align consistently with the chosen style.
3. **Semantics:** field meanings, states, units, calculation rules, and success criteria are clearly documented.
4. **Behavior:** side effects, synchronous/asynchronous execution, retries, idempotency, and duplicate/concurrent request rules are stated.
5. **Security:** authentication, resource-level permissions, action-level permissions, and payload scopes are enforced server-side.
6. **Reliability and performance:** timeouts, rate limits, pagination/caching where suitable, failure observability, and status reconciliation are addressed.
7. **Versioning and compatibility:** schema extension rules, behavioral changes, and migration plans are published to consumers.

**Resource-oriented APIs** excel when exposing entities with identity, representations, and lifecycles for multiple consumers. **Operation-oriented APIs** excel when callers need to request a specific business capability with its own preconditions. A strong integration design can combine both, provided callers know precisely **what to send, what will happen, what the outcome means, and which guarantees they can rely on**.
