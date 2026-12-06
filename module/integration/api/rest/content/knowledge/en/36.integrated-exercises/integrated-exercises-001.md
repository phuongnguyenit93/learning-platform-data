# Resource Model Design for an Orders API

> **Chapter:** Integrated Exercises  
> **Module:** INTEGRATION_API_REST  
> **Focus:** From ordering business requirements, identify resources, relationships, URIs, JSON representations, states, and HTTP contracts to design a REST API implementable in Java/Spring.

## 1. Objectives and Deliverables

After this exercise, you will be able to:

1. Distinguish **resources**, **domain entities**, **embedded value objects**, and **business actions**.
2. Identify the order aggregate root, child resources, and references to customers/products without indiscriminately mirroring the entire database model onto HTTP.
3. Design noun-oriented URIs and choose the right HTTP methods and status codes for creating, viewing, bounded updating, paying for, and cancelling orders.
4. Define invariants, state transitions, access permissions, safe request replay (*idempotency*), and concurrency control.
5. Write request/response examples, outline a Java/Spring controller, and test valid, conflict, and unauthorized access scenarios.

**Deliverables to submit:** resource diagram; URI–HTTP table; order creation/retrieval JSON; order lifecycle diagram; at least eight test cases. The following sections provide a **reference solution** for self-comparison; alternative designs are acceptable as long as business constraints and HTTP semantics are preserved.

## 2. Problem Statement: Online Sales System

A store needs an API for a web/mobile application with the following flow:

1. An authenticated customer selects products by SKU and quantity and places an order.
2. The system verifies the products, calculates prices on the server, checks/reserves inventory, and creates an order awaiting payment.
3. The customer views the list and details of **their own orders**, updates the shipping address while the order is awaiting payment, creates a payment session, or cancels the order before payment.
4. The payment gateway notifies the system of the result via a trusted channel. The operations team handles packing and delivery. The customer can view shipping information.
5. Paid orders cannot be cancelled via the order cancellation API within the scope of this exercise; refunds are a separate workflow to be designed when extending the system.

To keep the problem scope well-defined, agree on the following assumptions:

| Rule | Assumption in this exercise |
|---|---|
| User | API is for logged-in customers; identity is extracted from a verified access token. |
| Each order | Belongs to one customer, uses a single currency **VND**, and contains 1–50 distinct SKUs; quantity per SKU is 1 to 20. |
| Pricing | The server looks up prices, shipping fees, and computes the total; client-submitted data does not determine prices. |
| Inventory | Successfully placing an order means stock has been reserved for the payment waiting window; upon cancellation/expiration, the reservation must be released. |
| Deadline | Awaiting-payment orders last at most 15 minutes in the example; actual timeout is a business configuration. |
| Order edits | Only certain fields of the shipping address may be edited while the order is `PENDING_PAYMENT`. The finalized item list cannot be edited. |
| Cancellation | Only when `PENDING_PAYMENT`. If payment is already completed, return a conflict error and direct to a separate refund workflow. |
| Technical scope | REST/JSON/HTTPS; controller examples use Java/Spring, though learners are not required to choose Spring. |

### Self-Design Task

Before reading the solution, write down your decisions for five questions:

- What has its own lifecycle and identity: order, order item, payment session, shipment, cancellation request?
- When a product changes its name or price, should the invoice of an existing order change with it?
- Which operations create a new resource, and which only change internal state?
- When an app retries a `POST` after a lost connection, how do you avoid creating two orders?
- How do you ensure user A cannot view user B's order even if A knows `orderId`?

## 3. Reference Solution: Defining Resource Boundaries

The starting point is **ubiquitous business language**, not SQL table names. An object only needs its own URI when external consumers need to identify, retrieve, manipulate, or track its lifecycle independently.

| Concept | Proposed representation | Rationale |
|---|---|---|
| `Order` | Root resource `/v1/orders/{orderId}` | Has its own ID, owner, lifecycle, and consistency rules. |
| `OrderItem` | `items` array embedded inside `Order`'s representation | Within this scope, line items are finalized with the order; clients cannot create/edit individual lines via a separate API. |
| `ShippingAddress` | Embedded value object in `Order` | Is a **snapshot** of the shipping address at order placement; does not automatically change when the customer profile changes. |
| `PaymentSession` | Child resource `/v1/orders/{orderId}/payment-sessions/{sessionId}` | An order can have multiple payment sessions/attempts, each with its own status. |
| `Shipment` | Child resource `/v1/orders/{orderId}/shipments/{shipmentId}` | An order can be split into multiple packages, each with its own tracking number and progress. |
| `Cancellation` | Child resource `/v1/orders/{orderId}/cancellations/{cancellationId}` | Records the cancellation request, reason, and timestamp; supports auditing, retry handling, and async expansion. |
| `Customer`, `Product` | Store only necessary references | Master data is managed by the customer/catalog domains; the order additionally stores snapshots of purchased item names and prices. |

`Order` is the **aggregate root** of ordering: changes affecting the total amount, quantities, and status must go through the order's consistency rules. This does not mean all objects must live in a single table or a single service. Payment sessions and shipments may be managed by other services while still being exposed as order-related resources in the API.

`OrderItem` can still carry its own `id` for referencing individual line refunds or returns later. In this version, having an ID **does not require** exposing full CRUD for line items.

```mermaid
flowchart TD
    Customer["Customer (referenced from identity)"] -->|"1 : many"| Order["Order (aggregate root)"]
    Order -->|"contains 1 : many"| Item["OrderItem + snapshot price"]
    Item -.->|"references SKU"| Product["Product / Catalog"]
    Order -->|"0 : many"| Payment["PaymentSession"]
    Order -->|"0 : many"| Shipment["Shipment"]
    Order -->|"0 : 1 within exercise scope"| Cancellation["Cancellation"]
    Order -->|"contains 1"| Address["ShippingAddress snapshot"]
```

**Note on URIs:** `/orders/{id}/payment-sessions/{sessionId}` expresses an identifying relationship. Avoid overly deep nested paths such as `/customers/{customerId}/carts/{cartId}/orders/{orderId}/items/{itemId}/...`. Ownership must be checked on the server, not inferred from the client putting `customerId` in the path.

## 4. URI Contract and HTTP Methods

| Method + URI | Meaning | Success result |
|---|---|---|
| `POST /v1/orders` | Place an order from SKUs, quantities, and shipping address | `201 Created`, `Location` pointing to the new order |
| `GET /v1/orders` | List **the logged-in user's orders**, filtered by status and paginated | `200 OK` |
| `GET /v1/orders/{orderId}` | View details of an accessible order | `200 OK`; may return `304 Not Modified` when using cache validators |
| `PATCH /v1/orders/{orderId}` | Update allowed address fields in a valid state | `200 OK` and new `ETag` |
| `POST /v1/orders/{orderId}/payment-sessions` | Create a payment session via the provider | `201 Created`, `Location` pointing to the session |
| `GET /v1/orders/{orderId}/payment-sessions/{sessionId}` | Look up payment session status | `200 OK` |
| `POST /v1/orders/{orderId}/cancellations` | Create a cancellation request while awaiting payment | `201 Created`, `Location` pointing to the cancellation request |
| `GET /v1/orders/{orderId}/cancellations/{cancellationId}` | View cancellation result/request | `200 OK` |
| `GET /v1/orders/{orderId}/shipments` | List shipments created by the fulfillment system | `200 OK`; may return an empty array |
| `GET /v1/orders/{orderId}/shipments/{shipmentId}` | Track a specific shipment | `200 OK` |

Do not expose `PUT /orders/{id}/status` for clients to directly set `PAID`, `SHIPPED`, or `DELIVERED`. Those state transitions come from verified payment events or an authorized fulfillment system. Do not use `DELETE /orders/{id}` to "cancel" an order because deletion destroys reconciliation history; **a cancellation request is a business resource**.

No HTTP method on its own guarantees business safety: `POST` is an operation that can produce effects multiple times, `PATCH` must verify the current state, and `GET` must not create additional orders or collect money.

### 4.1. Order List Design

`GET /v1/orders?status=PENDING_PAYMENT&limit=20` fetches orders for the current customer, sorted by `createdAt` descending (and `id` to stabilize ordering). For large datasets, use **cursor pagination**:

```http
GET /v1/orders?status=PENDING_PAYMENT&limit=20&cursor=eyJ... HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "data": [
    {
      "id": "ord_01HZX1001",
      "status": "PENDING_PAYMENT",
      "total": { "currency": "VND", "amount": 717000 },
      "createdAt": "2026-11-18T10:00:00Z"
    }
  ],
  "page": {
    "nextCursor": null,
    "limit": 20
  }
}
```

`cursor` must be an **opaque** value to the client: the client passes back the exact string returned by the server. The server applies the same filters and access checks on every page; it must never leak another customer's data simply because the cursor was tampered with.

## 5. JSON Representation and Server Responsibilities

An order JSON representation should clearly separate **client-supplied** data from **server-determined** data.

### 5.1. Creating an Order

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 6b9d4c2a-72b3-4f1e-9a81-8419a7a12222

{
  "items": [
    { "sku": "SKU-BAG-001", "quantity": 2 },
    { "sku": "SKU-CUP-002", "quantity": 1 }
  ],
  "shippingAddress": {
    "recipientName": "Khách hàng mẫu",
    "line1": "12 Đường Ví Dụ",
    "city": "TP. Hồ Chí Minh",
    "postalCode": "700000",
    "countryCode": "VN"
  }
}
```

The client does **not** pass `customerId`, `unitPrice`, `total`, `status`, or `orderId` for the server to trust and persist directly. The server extracts `customerId` from the principal, prices items from the current catalog, checks quantity/inventory limits, reserves stock, and creates a consistent snapshot.

**Sample response:**

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_01HZX1001
Content-Type: application/json
ETag: "v1"

{
  "id": "ord_01HZX1001",
  "status": "PENDING_PAYMENT",
  "version": 1,
  "items": [
    {
      "id": "oli_001",
      "sku": "SKU-BAG-001",
      "productName": "Túi vải",
      "quantity": 2,
      "unitPrice": { "currency": "VND", "amount": 299000 },
      "lineTotal": { "currency": "VND", "amount": 598000 }
    },
    {
      "id": "oli_002",
      "sku": "SKU-CUP-002",
      "productName": "Ly sứ",
      "quantity": 1,
      "unitPrice": { "currency": "VND", "amount": 89000 },
      "lineTotal": { "currency": "VND", "amount": 89000 }
    }
  ],
  "pricing": {
    "subtotal": { "currency": "VND", "amount": 687000 },
    "shippingFee": { "currency": "VND", "amount": 30000 },
    "total": { "currency": "VND", "amount": 717000 }
  },
  "shippingAddress": {
    "recipientName": "Khách hàng mẫu",
    "line1": "12 Đường Ví Dụ",
    "city": "TP. Hồ Chí Minh",
    "postalCode": "700000",
    "countryCode": "VN"
  },
  "createdAt": "2026-11-18T10:00:00Z",
  "expiresAt": "2026-11-18T10:15:00Z",
  "_links": {
    "self": "/v1/orders/ord_01HZX1001",
    "paymentSessions": "/v1/orders/ord_01HZX1001/payment-sessions",
    "cancellations": "/v1/orders/ord_01HZX1001/cancellations"
  }
}
```

In the VND example, `amount` is an integer in the smallest currency unit of the selected currency (VND has 0 decimal places). Other currencies must follow their exact number of decimal places; do not calculate money using `float`/`double`. The formula here is: `2 × 299000 + 1 × 89000 = 687000` and `687000 + 30000 = 717000`. In Java, you can use `BigDecimal` with deterministic rounding rules or integer minor units.

The paths in `_links` are hint links that help clients discover actions; this is a design choice, and not every REST API is required to use the same field names. The application must still handle cases where an action is no longer valid because the state changed while the user was viewing it.

### 5.2. Conditional Address Update with Version Control

Customers can edit the address **only while the order is `PENDING_PAYMENT`**. The example uses JSON Merge Patch and `If-Match`:

```http
PATCH /v1/orders/ord_01HZX1001 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "v1"

{
  "shippingAddress": {
    "line1": "34 Đường Ví Dụ"
  }
}
```

The `200 OK` response contains the updated order and header `ETag: "v2"`. If `If-Match` does not match the current version, return `412 Precondition Failed`; if missing in this API, return `428 Precondition Required`. If the version is correct but the order is already paid, return `409 Conflict`. The server accepts only the allowlisted fields; if a client sends `{"status":"PAID"}` or `{"pricing":...}`, it must be rejected rather than silently updated.

`ETag` is treated as an **opaque** validator, not based on client-side version incrementing. The `"v1"`/`"v2"` examples are simplified for learning; real systems can use strings embedding an ID/version or an appropriate hash.

### 5.3. Creating a Payment Session

```http
POST /v1/orders/ord_01HZX1001/payment-sessions HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: d1129401-38e8-452f-9378-17b0913d991e

{ "method": "QR" }
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_01HZX1001/payment-sessions/ps_001
Content-Type: application/json

{
  "id": "ps_001",
  "orderId": "ord_01HZX1001",
  "status": "PENDING",
  "method": "QR",
  "checkoutUrl": "https://payments.example.test/checkout/ps_001",
  "expiresAt": "2026-11-18T10:15:00Z"
}
```

`checkoutUrl` is an illustrative URL only. The system does not accept card numbers/CVVs in the orders API; sensitive payment processing is handled by an appropriate provider. Payment success status must be based on verified notifications from the provider (along with checking order, amount, currency, and deduplication), **not** on browser redirects or a `status=success` query string sent by the browser.

### 5.4. Creating a Cancellation Request

```http
POST /v1/orders/ord_01HZX1001/cancellations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 5c3f605f-33bf-4cd0-8d1f-2ef3ea649221

{ "reason": "CHANGED_MIND" }
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_01HZX1001/cancellations/can_001
Content-Type: application/json

{
  "id": "can_001",
  "orderId": "ord_01HZX1001",
  "reason": "CHANGED_MIND",
  "status": "COMPLETED",
  "createdAt": "2026-11-18T10:02:00Z"
}
```

The example uses **synchronous** cancellation: creating `Cancellation`, transitioning `Order` to `CANCELLED`, and releasing the inventory reservation as a consistent workflow. When cancellation must run asynchronously, the API can return `202 Accepted` with status `REQUESTED`; in that case, progress tracking must be clearly designed and the API must not immediately claim the cancellation is already complete.

## 6. Lifecycle and Business Invariants

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT: POST /orders
    PENDING_PAYMENT --> PAID: payment confirmed by trusted event
    PENDING_PAYMENT --> CANCELLED: cancellation accepted
    PENDING_PAYMENT --> EXPIRED: payment deadline exceeded
    PAID --> FULFILLING: fulfillment started
    FULFILLING --> SHIPPED: handed to carrier
    SHIPPED --> DELIVERED: delivery confirmed
    CANCELLED --> [*]
    EXPIRED --> [*]
    DELIVERED --> [*]
```

Do not model a transient payment failure as immediately cancelling the order: a `PaymentSession` can become `FAILED` while `Order` remains `PENDING_PAYMENT` so the customer can try another method before `expiresAt`. A payment event arriving late after the order is `CANCELLED`/`EXPIRED` must be routed to a reconciliation/refund workflow and alerted; do not arbitrarily transition the order back to `PAID`.

**Invariants to enforce in the business layer:**

1. Each `Order` belongs to exactly one `customerId` taken from the authenticated context; only the order owner or an authorized operations role may view it according to policy.
2. `items` is non-empty and contains no duplicate SKUs in this exercise; `quantity` is valid. Product prices and names are frozen as snapshots at creation time.
3. `total = sum(lineTotal) + shippingFee` according to published tax/promotion policies; if extended to include discounts/taxes, each component and its calculation must be shown consistently.
4. Order creation, inventory reservation recording, and deduplication data must ensure two orders are never created from a retried request. Across multiple services, use appropriate transactions combined with reservation/outbox or a designed consistency mechanism.
5. Orders in terminal states `CANCELLED`, `EXPIRED`, or `DELIVERED` cannot return to `PENDING_PAYMENT` via client API calls.
6. Updating the address requires the right owner, valid state, and matching `If-Match`. Always re-verify inside the transaction to prevent race conditions.
7. Do not create a new payment session after the order has expired, been cancelled, or been successfully paid.
8. Within this scope, an order has at most one successful cancellation request; retries must return a consistent result.

In multi-service integrations, status changes, reservation releases, and event publishing may not complete within a single database transaction. Intermediate states, controlled retries, and reconciliation are needed to avoid "order cancelled while stock remains reserved" or "paid but not recorded."

## 7. Idempotency, Concurrency, and Error Codes

### 7.1. Retrying `POST` Without Creating Duplicates

`POST /v1/orders` is not idempotent by default. Applications can encounter a scenario where the server created the order but the `201` packet was lost, and the user/SDK retries. In this design, clients are required to supply `Idempotency-Key` for creating orders, payment sessions, and cancellation requests:

- Store the result keyed by **(principal/tenant, operation route, idempotency key)** along with a fingerprint of the request content; create the record and business changes atomically.
- Same key and same content: return the recorded result, including status code, `Location`, and the created resource. Do not create a second order.
- Same key but different content: return `409 Conflict`.
- Missing or malformed key: return `400 Bad Request` per this contract.
- Define a clear key retention window (e.g., 24 hours), enforce size limits, and store an appropriate hash; expired keys do not guarantee infinite deduplication. Do not log tokens/PII alongside the key.

In particular, two concurrent requests with the same key must be serialized via a storage-level lock or unique constraint; "check key then insert" without locking is insufficient.

### 7.2. Response Codes and Error Structure

| Case | Suggested HTTP status | Notes |
|---|---|---|
| Order/payment session/cancellation created successfully | `201 Created` | Includes `Location`; may return body. |
| View order and update address successfully | `200 OK` | Includes valid representation; use `ETag` where appropriate. |
| Malformed JSON, missing required key | `400 Bad Request` | Provide clear enough error details to fix the request. |
| Missing or invalid token | `401 Unauthorized` | May return `WWW-Authenticate` per the auth scheme. |
| Valid login but lacks permission for the action | `403 Forbidden` | E.g., only operations role may modify internal info. |
| Order does not exist or is outside caller's scope | `404 Not Found` | `404` can be used to avoid revealing the existence of other customers' orders. |
| State does not allow cancel/edit, out of stock, duplicate key with different payload | `409 Conflict` | Inform the client of the conflict type via a stable error code. |
| `If-Match` mismatch | `412 Precondition Failed` | Client must fetch the latest version and decide again. |
| Missing `If-Match` on a required endpoint | `428 Precondition Required` | API precondition policy. |
| SKU/quantity violates business rules | `422 Unprocessable Content` | Assumes syntactically valid JSON with invalid values. |
| Too many requests | `429 Too Many Requests` | May include `Retry-After`. |

Choose **one** consistent error format, such as Problem Details (RFC 9457). Example of cancelling a paid order:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Cannot cancel order",
  "status": 409,
  "detail": "The order is not in PENDING_PAYMENT state.",
  "code": "ORDER_NOT_CANCELLABLE",
  "instance": "/v1/orders/ord_01HZX1001"
}
```

`code` is an internal extension that helps clients handle errors without matching `detail` wording. Do not expose stack traces, SQL queries, personal data, or internal payment gateway details in user-facing errors.

## 8. Java/Spring Implementation Outline

The controller only maps HTTP to use cases; pricing logic, ownership, version control, inventory, and state transitions should reside in the application/domain layer. The following is a **design skeleton**; you will need to add DTOs, services, repositories, validation, and exception handlers to build a runnable project:

```java
@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderApplicationService orders;

    OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @AuthenticationPrincipal Jwt jwt,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CreateOrderRequest request) {
        CreatedOrder result = orders.create(jwt.getSubject(), key, request);
        return ResponseEntity
                .created(URI.create("/v1/orders/" + result.order().id()))
                .eTag(result.etag())
                .body(result.order());
    }

    @GetMapping("/{orderId}")
    ResponseEntity<OrderResponse> detail(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String orderId) {
        OrderView view = orders.findForCustomer(jwt.getSubject(), orderId);
        return ResponseEntity.ok().eTag(view.etag()).body(view.order());
    }

    @PatchMapping(
            value = "/{orderId}",
            consumes = "application/merge-patch+json")
    ResponseEntity<OrderResponse> changeAddress(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String orderId,
            @RequestHeader(value = "If-Match", required = false) String ifMatch,
            @RequestBody JsonNode patch) {
        OrderView view =
                orders.patchAddress(jwt.getSubject(), orderId, ifMatch, patch);
        return ResponseEntity.ok().eTag(view.etag()).body(view.order());
    }

    @PostMapping("/{orderId}/cancellations")
    ResponseEntity<CancellationResponse> cancel(
            @AuthenticationPrincipal Jwt jwt,
            @PathVariable String orderId,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CancellationRequest request) {
        CancellationResponse cancellation =
                orders.cancel(jwt.getSubject(), orderId, key, request);
        URI location = URI.create("/v1/orders/" + orderId
                + "/cancellations/" + cancellation.id());
        return ResponseEntity.created(location).body(cancellation);
    }
}
```

Tasks to implement in `OrderApplicationService`:

1. Read the authenticated `principal`; order queries must be scoped by customer (e.g., `findByIdAndCustomerId`), while also enforcing authorization on operations and child resources.
2. Validate input using Bean Validation and business rules; reject attempts by users to pass server-owned fields.
3. On order creation, enforce idempotency key uniqueness, server-side pricing, inventory reservation, and order persistence consistently; emit events via an outbox if integrating through a message broker.
4. On patch, parse JSON Merge Patch against an **allowlist** of `shippingAddress` fields; check `If-Match` (missing → 428, mismatch → 412) and state before committing. Use optimistic locking (`@Version` or conditional update) to prevent overwrites between two requests.
5. On cancellation, verify `PENDING_PAYMENT` state, persist `Cancellation`, transition to `CANCELLED`, release inventory, and handle duplicate retries.
6. Handle exceptions centrally (`@RestControllerAdvice`), returning Problem Details structure and appropriate status codes; do not let domain errors leak out as generic `500` responses.

`Jwt` and `@AuthenticationPrincipal` come from Spring Security OAuth2 Resource Server integration; token issuance/validation configuration is outside this example's scope. With session/cookie auth, identity can be obtained from an equivalent `Authentication`, with CSRF protection applied where needed.

## 9. Mandatory Test Scenarios

Use users `alice` and `bob` as test accounts. The table below serves as acceptance criteria to check against the implemented API:

| Given | When | Then |
|---|---|---|
| Alice has valid SKUs with sufficient stock | `POST /orders` with key `K1` | `201`, `Location` present, order `PENDING_PAYMENT`, total computed on server. |
| Order from request `K1` already created | Retry **same key and payload** | Returns prior result; only **one** order/reservation exists. |
| `K1` already bound to previous content | Send `K1` with different SKU/quantity | `409`, no additional order created. |
| Order has `ETag: "v1"` | Alice patches address with `If-Match: "v1"` | `200`, address updated, new ETag. |
| Order has moved to `"v2"` | Client reuses `If-Match: "v1"` | `412`, new address not overwritten. |
| Order is `PAID` | Alice calls `POST /cancellations` | `409`, not cancelled and inventory not released. |
| Order is `PENDING_PAYMENT` | Alice cancels with valid key | `201`, cancellation created, order `CANCELLED`, reservation released. |
| Bob knows Alice's order ID | Bob calls `GET /orders/{id}` | `404` per concealment policy, order body not leaked. |
| SKU price changes after order creation | Alice `GET`s the created order | Order snapshot `unitPrice`/`total` **does not change**. |
| Payment gateway sends same event twice | Verified callback handler runs | Recorded only once; no duplicate payment/state change. |
| Order expires while payment session is open | Client requests a new session | `409`; no new checkout link issued. |
| Two concurrent requests with the same key | Both attempt to create an order | Storage constraint ensures only one order and one reservation; the other request receives a consistent result. |

**Specifically test race conditions:** when a payment callback arrives at the same time as a cancellation request, only one transition direction can win according to version/locking and business policy. The losing direction must be reconciled—there must never be an unhandled state of "order cancelled while payment was just confirmed."

## 10. Extension Exercises

1. **Cart vs. Order:** design an additional `Cart` allowing quantity edits before checkout. Explain why `PATCH /orders/{id}/items` should not be used to modify a finalized order.
2. **Multiple shipments:** an order has two `Shipment`s. Propose JSON for `GET /orders/{id}/shipments` and distinguish per-shipment delivery status from the overall order status.
3. **Refunds:** when supporting cancellation of paid orders, add a `Refund` resource or asynchronous `Cancellation`, intermediate states, and compensation; list conditions for returning `202 Accepted`.
4. **Contract evolution:** discount codes/taxes need to be added to orders. Design extension fields without breaking old clients' understanding of `total`; consider OpenAPI, examples, and versioning.
5. **Distributed architecture:** inventory, orders, and payment are separate services. Sketch how reservation, outbox, event IDs, and idempotent consumers handle duplicates and network failures.

### Self-Assessment Rubric (10 points)

| Criterion | Max points |
|---|---:|
| Correct classification of `Order`, `OrderItem`, payment, shipment, cancellation, and snapshots | 2 |
| Appropriate noun URIs, HTTP methods, `Location`, and status codes | 2 |
| Consistent JSON: IDs, money, status, client/server ownership, and pagination | 2 |
| State invariants, idempotency, `If-Match`, and concurrency handling | 2 |
| Per-resource authorization, error handling, and negative test coverage | 2 |

**Passing threshold:** minimum 8/10 points, and must pass tests preventing duplicate orders, cross-customer access, and client-forged payment status. Decisions differing from the reference solution are acceptable if backed by consistent reasoning and corresponding tests.

## 11. Common Pitfalls

- **One CRUD endpoint per table:** the database model serves persistence, whereas the API must reflect behavior and business boundaries. Embedding `OrderItem` in `Order` is a sensible choice when items are not edited independently.
- **Creating an order equals payment success:** `201 Created` for an order only confirms `Order` creation, not that money was collected; the initial state is `PENDING_PAYMENT`.
- **Client sends price/total and server saves it verbatim:** creates a price-tampering vulnerability. The server must compute prices and keep a snapshot at confirmation time.
- **Cancelling an order with `DELETE`:** business cancellation requires audit history and state rules; deleting the resource misrepresents the requirement.
- **`POST` has built-in retry safety:** the network can drop responses. An idempotency key and atomic storage handling are required.
- **Having a JWT is enough for authorization:** authenticating the caller does not mean they can view every order. Ownership must also be checked on child resources.
- **Using ETag without checking it in the transaction:** two requests can pass a preliminary check and overwrite each other. Must combine with optimistic locking or conditional updates.
- **Trusting browser `success` redirects:** the client is not the source of truth for money transactions; only verified/reconciled events from the payment system may update payment status.

Upon completing this exercise, you will have a resource design clear enough to move on to authoring OpenAPI, implementing Spring MVC, adding authentication/authorization, and building an integration test suite for the orders REST API.
