# Designing an Order Creation Operation with Duplicate Prevention and State Conflict Handling

A customer taps **"Place Order"**, but the app never receives a response because the mobile connection drops. The app retries automatically. At the same time, the customer taps the button again on another device; inventory has only one unit left; and the price in the cart was just updated. An order-creation API lacking a clear contract can create **two orders**, deduct stock twice, apply the wrong price, or return an error code that tricks the client into thinking payment never happened.

This scenario brings together multiple API fundamentals: HTTP and request–response, schemas, status codes, intent identification, idempotency, concurrent updates, authorization, multi-system communication, reliability, and operational observability. Good design requires more than adding an `Idempotency-Key` header. It must define **when an order is created, who is authorized to create it, which cart snapshot may be checked out, when price/inventory are confirmed, which requests are retries, which are competing intents, and which errors may be retried**.

This lesson belongs to the **Comprehensive Case Studies and API Contract Review** chapter in the **INTEGRATION_API_FUNDAMENTALS** module. Following the goal of designing APIs as communication contracts between systems, we will design the order-creation operation end-to-end, verify critical assumptions, and compile a pre-implementation review checklist.

## 1. Context and Business Assumptions

Suppose an e-commerce platform comprises:

- **Order Service**: owns the order lifecycle.
- **Cart Service**: owns the shopping cart, revisions, and checkout eligibility.
- **Inventory Service**: provides stock reservation operations.
- **Pricing/Promotion Service**: confirms prices and coupon eligibility.
- **Payment Service**: handles payment once the order is accepted.
- **Client**: web/mobile/partner SDK, which may lose connectivity or send concurrent requests.

A customer in tenant `shop_01` is checking out cart `cart_718` at revision 12, containing one unit of `SKU-RED`. An order-creation request must reserve exactly one unit of stock, lock in the system-verified price, and create an order with a stable public identifier.

**Design assumptions in this lesson:**

1. The caller is authenticated via a Bearer token; tenant and roles come from a trusted context.
2. Each cart can be checked out successfully at most once, unless business rules explicitly define otherwise.
3. One order-creation request represents **one purchase intent**; retries of the same intent must not create extra orders.
4. An order is considered **created and stock-reserved** only after the corresponding transaction/reservation is confirmed.
5. If inventory reservation runs via an independent service, the API may return `202 Accepted` once a durable process is accepted, rather than prematurely promising `201`.
6. Total price is locked by the server; client-submitted amounts are never treated as authoritative.
7. Clients may resume using the API after hours or days; documentation must state how long deduplication records are retained.
8. Security and permission checks must never be bypassed by replaying another caller's cached idempotency result.

The rules below are **illustrative contract choices**. HTTP does not mandate that every order API support the same headers or return the same status codes for every case. What matters is that a given API remains consistent with its published contract.

## 2. Stating Invariants Before Choosing Endpoints

An *invariant* is a property that must remain true regardless of request arrival order, which server instance handles traffic, or whether the network fails.

| ID | Invariant | Consequence if violated |
| --- | --- | --- |
| `INV-01` | A `(tenant, clientOrderRef)` pair represents at most one order within the committed scope | Customer ends up with two orders for one intent |
| `INV-02` | Same idempotency key, same scope, and same fingerprint trigger no extra side effects | Retries create duplicate orders or double stock holds |
| `INV-03` | Same key with a different business payload is never silently treated as the same request | Client receives the outcome of a different intent |
| `INV-04` | One cart cannot be checked out successfully by two distinct intents concurrently | Two orders share the same cart |
| `INV-05` | Total confirmed reservations never exceed eligible stock | Overselling |
| `INV-06` | Total/discount/currency are finalized using authoritative sources | Incorrect charge or invalid promotion |
| `INV-07` | Never return `awaiting_payment` unless reservation is confirmed per policy | Client receives a false inventory promise |
| `INV-08` | Never charge twice due to a lost response or redelivered webhook | Duplicate charge |
| `INV-09` | Never leak another tenant's orders, carts, or metadata via errors, lookups, or replays | Authorization breach |
| `INV-10` | Order status transitions follow the state machine and concurrency guards | Out-of-order cancellation, payment, or shipment |

**Two distinct layers of protection:**

- **Idempotency** prevents **one intent from executing repeatedly on retry**.
- **Concurrency control and business uniqueness** arbitrate **distinct intents competing for the same resource or state**.

Adding an idempotency key alone does not protect both layers.

## 3. Designing the Order Creation Operation

Choose an endpoint:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: "checkout-6ba541d0-92ce-4d0b"
Content-Type: application/json
Accept: application/json

{
  "clientOrderRef": "web-2026-000718",
  "cartId": "cart_718",
  "expectedCartRevision": 12,
  "shippingAddressId": "addr_918",
  "couponCode": "WELCOME"
}
```

### 3.1. Role of each field

| Component | Meaning | Rule |
| --- | --- | --- |
| `POST /v1/orders` | Request to initiate an order | Has side effects; not inherently HTTP-idempotent |
| `Authorization` | Identity/tenant/role | Verified by server on every request |
| `Idempotency-Key` | Identifies retries of the same intent | Stable across retries; explicit scope and TTL |
| `clientOrderRef` | Client-assigned business reference for one order | Unique per tenant within committed retention |
| `cartId` | Cart to finalize | Must belong to the authorized tenant/caller |
| `expectedCartRevision` | Revision reviewed by the customer | If the cart changed, never silently check out the newer version |
| `shippingAddressId` | Address permitted for use | ID must be authorized for the caller |
| `couponCode` | Request to apply a discount code | Not guaranteed eligible at commit time |
| `Accept` | Desired representation | Example supports JSON only |
| `Content-Type` | Client body format | JSON per contract |

Crucially, the request does **not** accept client-supplied `totalMinor`, `status: paid`, `internalTenantId`, or `inventoryReserved: true`. The server owns those values.

### 3.2. Why have both Idempotency-Key and clientOrderRef?

They solve closely related but distinct problems:

- **Idempotency-Key**: enables safe request retries within a published result-retention window.
- **clientOrderRef**: a business constraint that can outlive the idempotency TTL; aids reconciliation and detects two requests with different keys trying to create the same order.

A client might accidentally send the same `clientOrderRef` under **two different idempotency keys**. Checking only the key would allow duplicates. Conversely, checking only `clientOrderRef` makes it harder to replay the **exact original response** or handle an in-flight request.

The contract must define uniqueness scopes. In this example:

```text
Business uniqueness: (tenantId, clientOrderRef)
Idempotency scope:    (tenantId, clientApplicationId, operation, key)
```

`clientApplicationId` comes from authoritative credentials/registration, never from a self-declared header bypassing authorization.

## 4. Success Response Contract

Once the cart, price, and inventory are confirmed and the order is persisted durably, the endpoint returns:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json
Cache-Control: no-store
ETag: "order-810-rev-1"

{
  "orderId": "ord_810",
  "clientOrderRef": "web-2026-000718",
  "status": "awaiting_payment",
  "cartId": "cart_718",
  "total": {
    "amountMinor": 490000,
    "currency": "VND"
  },
  "inventoryReservationId": "rsv_810",
  "reservationExpiresAt": "2026-11-27T12:15:00Z",
  "createdAt": "2026-11-27T12:00:00Z"
}
```

Clarifications required in the contract:

- **`201 Created`**: the order exists durably per contract, not merely queued as a message.
- **`Location`**: client can look up the order by public ID; never contains internal URLs.
- **`status: awaiting_payment`**: inventory is held per policy, yet the order is **unpaid**.
- **`total`**: server-computed amount locked at the applied revision/quote.
- **`reservationExpiresAt`**: timestamp when the stock hold expires; must describe late payment callback handling.
- **`ETag`**: validator for order representation if conditional reads/updates are supported.
- **`Cache-Control: no-store`**: conservative choice for private checkout data.
- **`inventoryReservationId`**: public reference if needed by business; need not expose internal inventory keys.

An order in `awaiting_payment` does not mean it has been charged. Never confuse reservation success with payment capture.

### 4.1. When inventory cannot be confirmed immediately

When reservation runs via an asynchronous workflow, the API can return:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_810
Retry-After: 2
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_810",
  "status": "processing",
  "statusUrl": "/v1/operations/op_810"
}
```

**`202` means only that the request was accepted into a defined workflow, not that the order is guaranteed to be created.** Here, the server returns 202 only after the operation/job is **durably persisted**, queryable, and resumable across worker restarts.

Client polls:

```http
GET /v1/operations/op_810 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

When complete:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_810",
  "status": "succeeded",
  "statusUrl": "/v1/operations/op_810",
  "orderId": "ord_810",
  "orderUrl": "/v1/orders/ord_810"
}
```

Or terminal failure:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op_810",
  "status": "failed",
  "statusUrl": "/v1/operations/op_810",
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Unable to reserve enough stock for this order."
  }
}
```

`200` on **GET operation** means reading the status resource succeeded; `status: failed` inside means the workflow failed. A different error shape may be chosen, provided it is published and consistent.

## 5. State Models: Cart, Operation, Order, and Payment

A system typically involves **multiple state machines** that cannot be collapsed into a single `status` enum.

### 5.1. Cart states

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CHECKOUT_LOCKED: Start controlled processing
    CHECKOUT_LOCKED --> CHECKED_OUT: Order created successfully
    CHECKOUT_LOCKED --> OPEN: Release after definitive failure
    OPEN --> EXPIRED: Cart expired
    CHECKOUT_LOCKED --> EXPIRED: Workflow resolves per policy
```

`CHECKOUT_LOCKED` is only an example state name. Systems may use optimistic compare-and-set, leases, or other transactions. What must hold is that two distinct intents can never both transition a cart to `CHECKED_OUT`.

### 5.2. Order-creation operation states

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PROCESSING: Persist operation durably
    PROCESSING --> SUCCEEDED: Order confirmed
    PROCESSING --> FAILED: Rule violation / insufficient stock
    PROCESSING --> RECONCILING: Downstream outcome unknown
    RECONCILING --> SUCCEEDED: Reconciliation confirms success
    RECONCILING --> FAILED: Reconciliation confirms failure
```

**`RECONCILING` is not a guess that "it failed."** When an upstream call times out, the upstream may already have committed side effects. Clients need the operation ID to wait for an evidence-backed outcome.

### 5.3. Order states

```mermaid
stateDiagram-v2
    [*] --> AWAITING_PAYMENT: Inventory reservation confirmed
    AWAITING_PAYMENT --> PAID: Payment confirmed by authoritative source
    AWAITING_PAYMENT --> CANCELLED: Reservation expires or cancellation succeeds
    PAID --> FULFILLING: Fulfillment accepted
    FULFILLING --> SHIPPED: Carrier handoff confirmed
    PAID --> REFUND_PENDING: Cancellation/refund workflow
    REFUND_PENDING --> CANCELLED: Refund and compensation confirmed
```

This diagram is simplified. Production systems may need pending verification, partial fulfillment, and refund branches; **never allow** the server to jump `AWAITING_PAYMENT → SHIPPED` simply because a client submitted a `status` field.

### 5.4. State transition table to test

| From → To | Guard | Potential side effect | When guard fails |
| --- | --- | --- | --- |
| `OPEN → CHECKED_OUT` | Approved cart revision, unique checkout | Link cart to order ID | `409 CART_STATE_CONFLICT` |
| `AWAITING_PAYMENT → PAID` | Authoritative payment outcome, matching amount/currency | Record payment state | Never infer from client |
| `AWAITING_PAYMENT → CANCELLED` | Not yet captured or compensated per policy | Release reservation | Conflict / async workflow |
| `PAID → FULFILLING` | Authorized, stock held, fulfillment checks pass | Create fulfillment order with stable ID | `409 ORDER_NOT_READY` |
| `PAID → REFUND_PENDING` | Cancellation allowed post-payment | Create refund operation | Do not mark refund done when only accepted |

Do not test HTTP status codes alone; verify **final states and exact side-effect counts**.

## 6. Four Most Confusing Scenarios

### Scenario A — Client retries the same intent with the same key

The first request created `ord_810`, and the response dropped. Client resends:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: "checkout-6ba541d0-92ce-4d0b"
Content-Type: application/json

{
  "clientOrderRef": "web-2026-000718",
  "cartId": "cart_718",
  "expectedCartRevision": 12,
  "shippingAddressId": "addr_918",
  "couponCode": "WELCOME"
}
```

The server locates the record for the same scope and key, verifies the fingerprint matches, and **replays the stored outcome** per contract. Example:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_810
Content-Type: application/json
Cache-Control: no-store
Idempotency-Replayed: true

{
  "orderId": "ord_810",
  "clientOrderRef": "web-2026-000718",
  "status": "awaiting_payment",
  "cartId": "cart_718",
  "total": {
    "amountMinor": 490000,
    "currency": "VND"
  },
  "inventoryReservationId": "rsv_810",
  "reservationExpiresAt": "2026-11-27T12:15:00Z",
  "createdAt": "2026-11-27T12:00:00Z"
}
```

`Idempotency-Replayed` here is an **illustrative API extension header**, not a mandatory HTTP header. An API may omit it or use different metadata. Document the policy for **replaying status/body/Location and stable headers**; dynamic headers like `Date` need not replay byte-for-byte.

**Guarantee:** Retries never create a second order, reservation, or charge. Caller authorization is still verified before accessing stored results.

### Scenario B — Two requests with the same key arrive simultaneously

```mermaid
sequenceDiagram
    participant C1 as Client attempt 1
    participant C2 as Client attempt 2
    participant API as API instance(s)
    participant ID as Idempotency store
    participant DB as Order transaction
    C1->>API: POST same key / same body
    C2->>API: POST same key / same body
    API->>ID: Atomic claim
    ID-->>API: One owner, one duplicate
    API->>DB: Only owner executes business logic
    API-->>C2: 409 in-progress or 202 operation
    DB-->>API: Commit order + outcome
    API-->>C1: 201 Created
    Note over C2,API: Client retry/lookup -> same order
```

While no final result exists yet, the API chooses:

```http
HTTP/1.1 409 Conflict
Retry-After: 2
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-in-progress",
  "title": "A request with the same key is in progress",
  "status": 409,
  "code": "IDEMPOTENCY_IN_PROGRESS"
}
```

Or, with a durable operation resource, the server can return `202` with the same `operationId`. **Choose and publish one clear behavior**; never have one instance return a fake 201 while another executes duplicate side effects.

`Retry-After` on 409 is an API design choice; HTTP does not require every 409 to include it.

### Scenario C — Same key with a different payload

First attempt:

```json
{"clientOrderRef":"web-2026-000718","cartId":"cart_718","expectedCartRevision":12,"shippingAddressId":"addr_918"}
```

Second attempt with the same key but a different address:

```json
{"clientOrderRef":"web-2026-000718","cartId":"cart_718","expectedCartRevision":12,"shippingAddressId":"addr_919"}
```

This is **not** a retry of the original intent. The API rejects it per contract, e.g.:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-key-mismatch",
  "title": "Idempotency key already used for different content",
  "status": 422,
  "code": "IDEMPOTENCY_KEY_MISMATCH"
}
```

Some APIs use `409` for mismatches; that is a contract choice. This example uses `422` to distinguish it from `409` "in-progress" or "resource state conflict." Never allow payload changes to silently replay an older order as if nothing changed.

### Scenario D — Two distinct intents compete for one cart or the last unit of stock

Two requests carry **different idempotency keys** and different `clientOrderRef`s, yet target:

- The same cart `cart_718`; or
- Two different carts both trying to buy a product with only 1 unit left in stock.

This is not a duplicate retry. It requires handling **genuine state contention** using transactions, unique constraints, optimistic concurrency, or atomic inventory reservation.

The policy-compliant outcome: one succeeds; the other receives a business conflict error or terminal `FAILED` operation. **Never let both succeed simply because each carries a valid key.**

## 7. Idempotency Key Lifecycle: Scope, Fingerprint, and TTL

A useful idempotency contract must be explicit enough that SDKs can implement it without guessing.

| Property | Illustrative choice | Things to note |
| --- | --- | --- |
| Header | `Idempotency-Key` | Opaque string, syntax/length defined by contract |
| Length | 16–128 characters | Validate at boundary; prevent header abuse |
| Key source | Client-generated with sufficient randomness | Never use bare timestamps |
| Scope | `tenantId + clientAppId + operation` | Prevents collisions / cross-tenant leaks |
| Fingerprint | Canonical business request | Covers fields affecting side effects |
| While processing | 409 in-progress or 202 same operation | Creates no new side effects |
| When complete | Replay finalized outcome | Preserves orderId and outcome |
| Same key, diff payload | 422 mismatch in example | Never apply old result to new intent |
| Retention | e.g., **72 hours from first claim** | Must be published; distinct from business uniqueness TTL |
| After TTL | Key replay no longer guaranteed | Business reference still protects longer against duplicates |
| Storage | Durable, shared across instances | Never pod-local memory |
| Authorization | Verified on every access | No cross-principal/tenant replay |

**72 hours is illustrative only**, not a universal TTL. Base retention on retry windows, offline clients, business rules, storage cost, and data retention policies.

### 7.1. Fingerprints must capture intent, independent of JSON key order

These two JSON payloads express the exact same intent:

```json
{"cartId":"cart_718","expectedCartRevision":12}
```

```json
{"expectedCartRevision":12,"cartId":"cart_718"}
```

If fingerprinting hashes raw bytes, the server could treat them as different due to property order. Canonicalize validated business fields using an explicit rule.

Example fingerprint inputs:

```text
API operation: createOrder
tenantId: shop_01
clientApplicationId: mobile_checkout
clientOrderRef: web-2026-000718
cartId: cart_718
expectedCartRevision: 12
shippingAddressId: addr_918
couponCode: WELCOME
```

When computing fingerprints:

- Use only type-checked bodies with permitted normalization.
- Define policies for optional, missing/null, and default fields.
- Preserve element order **where order carries business meaning**.
- Do not normalize away meaningful differences like addresses or currency units.
- Never log or expose tokens/secrets; hashing does not replace authorization.
- Pin the canonicalization version or ensure old keys remain comparable across deployments.
- Do not assume hashes are mathematically collision-free; pick strong algorithms and safeguards.

### 7.2. Fingerprints must not depend on current price or stock

Price and inventory are **conditions evaluated by the server on initial execution**. When the client retries the same request, current price/stock may have changed. Including live DB prices in the fingerprint would wrongly reject valid retries even though the payload never changed.

Correct order:

1. Authenticate and determine scope/key.
2. Compare the submitted intent's fingerprint against the stored record.
3. If an outcome already exists, return it per contract **without re-executing the operation**.
4. Only new requests evaluate live state/price/stock conditions.

If an order was created and its reservation later expired, replaying the original creation body does not mean the order is still in that state **at the moment of replay**. Clients use `GET /v1/orders/{orderId}` to read current state.

## 8. Business Uniqueness: Why Durable Constraints Are Still Needed

Idempotency keys have a TTL, and clients can lose keys, switch devices, or retry after expiry. If the same `clientOrderRef` were still allowed to create a new order, duplicates could arise.

An appropriate data constraint:

```sql
CREATE UNIQUE INDEX uq_orders_tenant_client_ref
ON orders (tenant_id, client_order_ref);
```

Meaning: no two orders may share `(tenant_id, client_order_ref)` within the scope covered by the unique constraint.

**Consider deletion/archiving:** if hard-deleting an order removes the unique reference, future requests could reuse it and cause duplicates. When long-term uniqueness is required, retain tombstones or a dedicated business-reference lock table.

### 8.1. Different keys, duplicate business reference

Suppose request A uses key `K-A` and reference `R-01`; request B uses key `K-B` yet also sends `R-01`.

Contract choice here: the second request returns:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-reference-conflict",
  "title": "Order reference has already been used",
  "status": 409,
  "code": "ORDER_REFERENCE_CONFLICT"
}
```

Do not automatically return the existing order for a colliding reference without verifying ownership and identical intent. You may expose an authorized lookup-by-reference endpoint for reconciliation, without turning it into a cross-tenant enumeration oracle.

### 8.2. Different references, same cart

Even with distinct `clientOrderRef`s, a cart may be checked out only once per `INV-04`. Enforce a unique cart-to-order relation or atomic compare-and-set on the cart. This constraint is **separate** from business-reference uniqueness.

## 9. State Conflict When the Cart Has Changed

The client viewed cart revision 12. While choosing a shipping address, another device changed an item quantity, bumping the revision to 13. The checkout request still sends `expectedCartRevision: 12`.

Silently checking out the new revision could charge the customer for a cart they **never confirmed**. Under the illustrative contract, the server must reject:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/cart-state-conflict",
  "title": "Cart changed before order creation",
  "status": 409,
  "code": "CART_STATE_CONFLICT",
  "detail": "Reload the cart and confirm its contents before retrying."
}
```

### 9.1. Atomic check-and-update

A simple SQL pattern within the same database:

```sql
UPDATE carts
SET state = 'CHECKED_OUT',
    revision = revision + 1,
    checked_out_order_id = :order_id
WHERE id = :cart_id
  AND tenant_id = :tenant_id
  AND state = 'OPEN'
  AND revision = :expected_revision;
```

Check **affected rows**:

- **1 row**: this request won the transition at the approved revision.
- **0 rows**: the cart is no longer in the expected state/revision, or is outside scope. Handle visibility/authorization and return the policy error.

The condition and update must run in the proper transaction, never `SELECT revision` followed by an unconditional `UPDATE`. If `UPDATE` claims the cart but order insertion fails, the local transaction must roll back everything together.

### 9.2. Distinguishing 409 and 412

In `POST /v1/orders`, `expectedCartRevision` is a **business precondition in the body**; when mismatched, the API chooses **409 Conflict**.

When a client operates directly **on a target resource with an HTTP validator**, such as:

```http
PATCH /v1/carts/cart_718 HTTP/1.1
If-Match: "cart-718-rev-12"
Content-Type: application/merge-patch+json

{"shippingAddressId":"addr_918"}
```

and `If-Match` fails to match **the target's selected representation**, **412 Precondition Failed** is appropriate. Do not mechanically return 412 for every request carrying a JSON `version` field.

### 9.3. Cart revision must increment whenever approved checkout contents change

If revision bumps only when adding items, but not when applied pricing/address/promotions included in checkout approval change, the guard misses meaningful edits. Define what constitutes the **checkout approval snapshot**, how revision/quote versions reflect it, and who maintains them.

## 10. Contending for Inventory: Check-Then-Act Is Not Enough

Suppose `SKU-RED` has 1 unit left. Two requests arrive concurrently:

```text
T0: Stock available = 1
T1: Request A reads available = 1 → valid
T2: Request B reads available = 1 → valid
T3: A creates reservation quantity = 1
T4: B creates reservation quantity = 1
T5: Stock reserved = 2 out of 1 unit
```

This is a **check-then-act** race. An atomic arbitration point is required.

### 10.1. When inventory and orders share a transactional store

A relational database technique:

```sql
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
```

If **1 row** is affected, the atomic hold succeeded. If **0 rows**, stock is insufficient or the target does not exist/is out of scope; classify the error appropriately.

With multiple SKUs, execute all reservation updates **within one transaction** or use rollback/compensation ensuring all-or-nothing semantics per contract. Maintain a consistent lock order to reduce deadlocks, bound transaction retries, and query the authoritative warehouse/sub-inventory.

### 10.2. When Inventory Service is a separate system

Order Service cannot assume a local DB transaction spans a REST call to Inventory. Options include:

1. Persist the order operation durably.
2. Issue a reservation command with a **stable reservation request ID**.
3. Inventory Service executes idempotent reservation for that ID.
4. Receive confirmed outcome or unknown status.
5. Transition to `awaiting_payment` only after reservation is genuinely confirmed.
6. If reservation fails, mark the operation FAILED and release the cart lock per policy.
7. On timeout, look up/reconcile by reservation ID; **never create a new reservation unconditionally**.

Systems may choose orchestration/sagas with compensation, provided docs specify commit points and failure recovery.

## 11. Prices, Coupons, and Addresses Are Also Contended State

Suppose the cart revision matches, yet pricing just updated. The client saw `quote_18` totaling 490,000 VND, while Pricing Service now computes 520,000 VND.

Do not silently create the order at the new price without customer confirmation. Options:

- Request carries a time-bounded `quoteId` or `expectedPriceRevision`.
- Server verifies the quote is valid and matches currency/total.
- If the quote is stale, return `409 PRICE_QUOTE_STALE` with guidance to fetch a fresh quote.
- Client displays the updated price; the customer confirms a **new intent** using a new key if the payload changes.

### 11.1. Addresses must be checked against current permissions

`shippingAddressId: addr_918` being a valid string does not prove it belongs to the customer. The server needs object-level authorization and delivery-zone policy checks.

If the caller's permission is revoked mid-request, define the authorization checkpoint and security invariants. **Never** trust a tenant ID or privilege from the body as authoritative.

### 11.2. Coupons with quotas or expiration

A coupon validated when opening checkout is not guaranteed valid at commit time. If one redemption remains, two competing requests need an atomic claim like inventory. Documentation must cover:

- Validity window and timezone.
- Eligible SKUs/categories.
- Stackability rules.
- Locking point and quota claim mechanics.
- Errors when quotes/coupons change.
- When compensation restores consumed quota.

Idempotency prevents one intent from consuming quota twice; **concurrency control** prevents two distinct intents from exceeding total quota.

## 12. Minimal Database Schema Supporting the Invariants

Abbreviated PostgreSQL example:

```sql
CREATE TABLE order_intents (
    id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    client_app_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    state TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    result_order_id TEXT,
    response_status INTEGER,
    response_snapshot JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (tenant_id, client_app_id, operation, idem_key),
    UNIQUE (operation_id)
);

CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    client_order_ref TEXT NOT NULL,
    cart_id TEXT NOT NULL,
    state TEXT NOT NULL,
    total_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    UNIQUE (tenant_id, client_order_ref),
    UNIQUE (tenant_id, cart_id)
);
```

This is an **illustrative model**, not complete production DDL: it omits FKs, check constraints, indexes, partitioning/retention, access control, and state constraints. It highlights three layers of uniqueness:

1. **Idempotency key** per scope.
2. **Client order reference** per tenant.
3. **Checked-out cart** mapped to at most one order.

If business rules allow multiple orders per cart, adjust the third constraint accordingly; never copy unique indexes without verifying domain rules.

### 12.1. Atomic claim via unique constraint

A pattern ensuring **only one owner** processes a given key:

```sql
INSERT INTO order_intents (
    tenant_id, client_app_id, operation,
    idem_key, request_fingerprint, state, operation_id
)
VALUES (
    :tenant_id, :client_app_id, 'create_order',
    :idem_key, :fingerprint, 'PROCESSING', :operation_id
)
ON CONFLICT (tenant_id, client_app_id, operation, idem_key)
DO NOTHING
RETURNING id, operation_id;
```

- If `RETURNING` yields a row, this request won the claim via the unique constraint.
- If no row returns, an entry exists for that scope/key; the handler reads it and compares fingerprint/state under proper transaction isolation.
- In a race against an **uncommitted** insert, waiting and reading must account for transaction isolation. Never assume a plain read immediately sees another transaction's uncommitted row.
- Multiple instances sharing one database unique constraint cannot accidentally create two records for the same scope/key concurrently.

Avoid the pattern:

```text
if not exists(key):
    insert key
    create order
```

if the check and insert lack atomic guarantees; two instances can both pass `not exists`.

## 13. Local Transaction: Committing the Outcome with the Order

When cart, inventory, and order data reside in **the same transactional database**, the flow can run as:

1. Hold a durable `PROCESSING` claim.
2. Verify authorization context and scope-matching fingerprint.
3. Begin the business transaction.
4. Guard cart version via conditional update.
5. Lock price snapshot and business rules.
6. Reserve stock via atomic conditional update.
7. Insert order under unique reference/cart constraints.
8. Update idempotency record to `COMPLETED` **in the same transaction** as the order.
9. Commit.
10. Return `201` from the committed response snapshot.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant I as Idempotency DB
    participant B as Transactional DB
    C->>A: POST order + key
    A->>I: Atomic claim PROCESSING
    I-->>A: Claimed
    A->>B: BEGIN
    A->>B: Guard cart revision/state
    A->>B: Reserve inventory atomically
    A->>B: INSERT order
    A->>B: UPDATE idempotency COMPLETED + response snapshot
    A->>B: COMMIT
    A-->>C: 201 + Location + order
```

If idempotency records and orders **live in separate databases without a shared transaction**, you cannot "atomically commit both" in one step; you need a durable workflow, outbox, and reconciliation.

### 13.1. Why store a response snapshot?

If a client retries 2 hours later, the order may already have moved from `awaiting_payment` to `paid`. Replaying the original `201` requires **the response finalized at creation time**, not reconstructing a body from live state and pretending it was the original output.

You can store:

- Committed HTTP status for replay.
- Order/resource ID.
- Body snapshot or sufficient data to reconstruct it **accurately per contract**.
- Stable headers (such as `Location`).
- Creation timestamp / contract version.

If privacy prohibits storing full bodies, provide a reliable snapshot reconstruction strategy or publish different replay semantics. **Never conflate retry replay with GET current state.**

### 13.2. When the local transaction fails

If a step inside the local transaction errors and rolls back, the order, reservation, and idempotency-completed state must not partially commit. However, the pre-existing `PROCESSING` claim may need a separate update to transition to a retryable or terminal-failure state.

Never leave records stuck in `PROCESSING` forever. Implement timeouts/leases, recovery rules, and reconciliation tools.

## 14. Crash Recovery, Leases, and Owner Fencing

A system can crash at several points:

| Crash point | Potential leftover state | Recovery approach |
| --- | --- | --- |
| Before claim commits | No record exists | Retry can acquire a fresh claim |
| After claim, before business transaction | PROCESSING with no order | Safe reclaim after checks/lease |
| Inside local transaction | Rolled back per DB semantics | Investigate and retry under same intent |
| After transaction commit, before HTTP response | Order and COMPLETED saved | Replay existing order/result |
| While awaiting Inventory Service | Reservation may already exist | Look up using stable reservation ID |
| Worker lease expires while old worker is still alive | Two workers may try to execute | Fencing tokens/DB guards, idempotent downstream |

Never automatically "delete PROCESSING keys" after 10 seconds and re-run if the old worker **could still be executing side effects**. When using leases, enforce versions/fencing tokens and conditional writes so an old owner cannot commit after a new owner takes over.

### 14.1. Unknown outcomes must be resolved with evidence

If Inventory Service times out, **there is insufficient evidence** to assume no reservation occurred. Handling flow:

1. Persist `operationId` and `reservationRequestId` durably.
2. Move operation to `RECONCILING` or keep `PROCESSING` per design.
3. Call the reservation status lookup API or consume durable events.
4. If confirmed held, proceed with order commit or compensation.
5. If confirmed unheld, retry with the **exact same reservationRequestId** if upstream supports idempotency.
6. If still unclear, remain indeterminate and alert; never fabricate a successful order.

**Timeout is not rollback**, even when the client receives `504 Gateway Timeout`.

## 15. When Services Are Split: Outbox and Sagas

An Order Service cannot rely on local transactions to commit across Orders DB, Inventory Service, Billing Service, and a message broker simultaneously. A durable architecture can use a **transactional outbox**:

```mermaid
flowchart LR
    API["POST /orders"] --> DB["Orders DB: operation + outbox"]
    DB --> PUB["Outbox publisher"]
    PUB --> INV["Inventory reserve (idempotent)"]
    INV --> EV["Inventory reservation result"]
    EV --> WF["Order workflow"]
    WF --> DB
    WF --> PAY["Payment workflow after reserve"]
```

Steps:

1. API authenticates, validates request, claims key, and writes a **durable operation**.
2. In the same transaction, writes an outbox command/event with a stable ID.
3. Publisher dispatches the stock-reservation command; brokers may redeliver messages.
4. Inventory handles it idempotently by `reservationRequestId`.
5. Workflow reconciles the result and updates operation/order.
6. Client GETs operation status or receives a verified webhook.
7. Side effects may require compensation if a later step fails.

Points to check:

- Never emit an "order created" event before the business transaction commits.
- At-least-once delivery is normal; consumers must tolerate duplicates.
- Do not assume "exactly once" across systems merely because a queue advertises a delivery mode.
- Command IDs, order refs, and idempotency keys must remain stable across retries.
- Provide DLQ, poison-message, timeout, and re-drive handling.
- Compensation itself can fail; states must represent pending reconciliation.
- Never mark an operation succeeded on a mere **broker ack** without reservation confirmation.

### 15.1. Why 202 often fits this model

Once the API writes the operation/outbox, it can commit that **work was durably accepted**, yet cannot guarantee the order/reservation succeeded. `202` reflects that boundary honestly.

Another design might wait briefly for Inventory confirmation and return 201 if clear guarantees and timeout recovery exist. **Base the choice on actual guarantees**, not on wanting "every request to look fast."

## 16. Summary HTTP Status and Error Contract

| Scenario | Sample status | Error code / body | Client action |
| --- | --- | --- | --- |
| Order finalized with reservation | `201 Created` | `OrderResponse` | Use `Location`, proceed to payment |
| Order workflow accepted | `202 Accepted` | `OperationResponse` | Poll operation; do not assume created |
| Retry of completed key | Replayed `201` | Same order ID/snapshot | Do not create a new intent |
| Retry of in-progress key | `409 Conflict` or `202` per contract | `IDEMPOTENCY_IN_PROGRESS` / op | Wait, retry same key, or poll |
| Same key, different payload | `422 Unprocessable Content` | `IDEMPOTENCY_KEY_MISMATCH` | Stop retrying; issue new intent with new key |
| Different key, duplicate clientOrderRef | `409 Conflict` | `ORDER_REFERENCE_CONFLICT` | Look up / reconcile |
| Cart revision/state mismatch | `409 Conflict` | `CART_STATE_CONFLICT` | Reload cart, re-confirm |
| Insufficient stock | `409 Conflict` | `INSUFFICIENT_STOCK` | Reduce quantity or pick another item |
| Quote expired | `409 Conflict` | `PRICE_QUOTE_STALE` | Fetch quote, re-confirm |
| Invalid coupon | `422` per contract | `COUPON_NOT_APPLICABLE` | Fix coupon; do not blind-retry |
| Malformed JSON/schema | `400 Bad Request` | `INVALID_REQUEST` | Fix request |
| Missing/invalid credentials | `401 Unauthorized` | `AUTH_REQUIRED` | Obtain valid credentials; handle challenge |
| Caller unauthorized | `403` or `404` per visibility | `ACCESS_DENIED` | Do not retry as a network error |
| Throttled | `429 Too Many Requests` | `RATE_LIMITED` | Backoff per contract |
| Dependency temporarily unavailable | `503` when not durably accepted | `SERVICE_UNAVAILABLE` | Bounded retry with same intent |
| Response lost after commit | No HTTP response | Operation ID/key lookup | Do not generate a new key |
| Stale If-Match on another target | `412 Precondition Failed` | `PRECONDITION_FAILED` | Re-GET state then update |

**Note:** `409`, `422`, and `202` mappings above are illustrative API choices, not universal requirements. Specific HTTP rules such as `401` with `WWW-Authenticate`, `412` on failed HTTP preconditions, and semantic `201/202` usage must still be honored.

### 16.1. Problem Details with stable error codes

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Unable to create order because inventory changed",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "ruleId": "INV-05",
  "correlationId": "req_b12"
}
```

`code`, `ruleId`, and `correlationId` are **API-defined extension members**, not required RFC 9457 fields. Clients should branch on documented codes/types rather than parsing localized `title` strings.

Never expose internal per-warehouse stock levels, fraud flags, other customers/tenants, SQL statements, or access tokens in errors.

## 17. Condensed OpenAPI 3.1: Methods, Schemas, Statuses, and Headers

An **illustrative** OpenAPI snippet describing the contract:

```yaml
openapi: 3.1.0
info:
  title: Order Checkout API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Create an order from a cart with duplicate protection
      description: |
        Idempotency-Key is required. Scoped by tenant, client app,
        and operation. Retrying the same key and payload creates no extra order.
        Returns 201 when order + reservation are finalized,
        or 202 when a durable operation is processing asynchronously.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 16
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created and inventory reserved
          headers:
            Location:
              description: URI of the order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '202':
          description: Operation accepted for asynchronous processing
          headers:
            Location:
              description: URI to poll operation status
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OperationResponse'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          description: Missing or invalid credentials
          headers:
            WWW-Authenticate:
              schema:
                type: string
        '403':
          $ref: '#/components/responses/Problem'
        '404':
          $ref: '#/components/responses/Problem'
        '409':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/Problem'
        '503':
          $ref: '#/components/responses/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required:
        - clientOrderRef
        - cartId
        - expectedCartRevision
        - shippingAddressId
      properties:
        clientOrderRef:
          type: string
          minLength: 1
          maxLength: 64
        cartId:
          type: string
          minLength: 1
        expectedCartRevision:
          type: integer
          minimum: 1
        shippingAddressId:
          type: string
          minLength: 1
        couponCode:
          type: string
          minLength: 1
    Money:
      type: object
      required: [amountMinor, currency]
      properties:
        amountMinor:
          type: integer
          format: int64
          minimum: 0
        currency:
          type: string
          enum: [VND]
    OrderResponse:
      type: object
      required:
        - orderId
        - clientOrderRef
        - status
        - cartId
        - total
        - inventoryReservationId
        - reservationExpiresAt
        - createdAt
      properties:
        orderId:
          type: string
        clientOrderRef:
          type: string
        status:
          type: string
          enum: [awaiting_payment, paid, fulfilling, shipped, cancelled]
        cartId:
          type: string
        total:
          $ref: '#/components/schemas/Money'
        inventoryReservationId:
          type: string
        reservationExpiresAt:
          type: string
          format: date-time
        createdAt:
          type: string
          format: date-time
    OperationResponse:
      type: object
      required: [operationId, status, statusUrl]
      properties:
        operationId:
          type: string
        status:
          type: string
          enum: [processing, reconciling, succeeded, failed]
        statusUrl:
          type: string
        orderId:
          type: string
        orderUrl:
          type: string
  responses:
    Problem:
      description: Problem Details API error
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type:
                type: string
              title:
                type: string
              status:
                type: integer
              code:
                type: string
              correlationId:
                type: string
```

### 17.1. Additions needed for production

The snippet above is intentionally compact. A production contract needs:

- GET order/operation status endpoints and schemas for terminal failure states.
- Explicit rules for missing or malformed `Idempotency-Key`.
- Details on fingerprinting, key scope/TTL, replay, and in-progress responses.
- Dedicated error schema inside operation status.
- Authorization scopes, tenant, and object-level visibility rules.
- Quotas/size/timeout limits, cache headers, and retry guidance.
- Full catalog of error codes and business-rule errors.
- Compatibility policy for new status enum values and fields.

**OpenAPI makes structure machine-readable, yet cannot enforce atomicity or uniqueness across databases or external services.** Business guarantees require prose specs, tests, and implementation controls.

## 18. Handler Implementation Guide: Order and Boundaries

Endpoint pseudocode:

```text
createOrder(request):
  1. Parse + enforce size limits + validate schema
  2. Authenticate caller and resolve trusted tenant/app identity
  3. Authorize checkout operation and access to cart/address
  4. Resolve idempotency scope + canonical request fingerprint
  5. Atomically claim key or inspect existing record

  if existing record:
      if fingerprint differs:
          reject IDEMPOTENCY_KEY_MISMATCH
      if result completed:
          authorize result visibility
          replay original outcome
      if operation already accepted:
          return existing operation reference
      otherwise:
          return documented in-progress response

  if claimed:
      persist operation/ownership
      guard cart state + expected revision
      check pricing/quote/address/coupon under defined policy
      reserve inventory atomically or through idempotent upstream call
      create order with durable business constraints
      record result snapshot and outcome atomically where possible
      return 201 or durable 202 according to actual guarantee

  on uncertain downstream outcome:
      mark RECONCILING and do not duplicate side effect

  on deterministic business rejection:
      record/report failure according to documented key policy
      release any held resources with safe compensation
```

**Production check ordering must be designed carefully.** For example, before **replaying** an existing order, verify the caller still holds access permissions. For private resources, even a duplicate replay could leak order existence if scope/key handling is wrong.

### 18.1. Should terminal errors be cached by key?

Not all `4xx` or `5xx` responses should be stored permanently:

- Syntax errors prior to claiming may be rejected without creating a record.
- Same-key mismatches must be rejected without mutating the original fingerprint.
- Business conflicts after claiming may be stored as `FAILED_FINAL` if the contract defines **the intent was evaluated and terminally rejected**.
- Transient infrastructure errors need retryable/reconciliation states; never cache 503 as a permanent "final outcome."
- Timeouts after side effects must be resolved via durable state rather than assumed terminal.

Documentation must state **which outcomes replay** and when clients may initiate a new intent.

## 19. Client/SDK: Retrying Without Duplicating

Clients must generate one idempotency key **per checkout intent**, persisting it across retries/restarts as required by the application.

Abbreviated TypeScript example:

```typescript
type CheckoutInput = {
  clientOrderRef: string;
  cartId: string;
  expectedCartRevision: number;
  shippingAddressId: string;
  couponCode?: string;
};

async function createOrder(
  baseUrl: string,
  token: string,
  input: CheckoutInput,
  idempotencyKey: string
) {
  const response = await fetch(baseUrl + "/v1/orders", {
    method: "POST",
    headers: {
      "Authorization": "Bearer " + token,
      "Content-Type": "application/json",
      "Accept": "application/json",
      "Idempotency-Key": idempotencyKey
    },
    body: JSON.stringify(input)
  });

  if (response.status === 201) {
    return { kind: "created", body: await response.json() };
  }

  if (response.status === 202) {
    return {
      kind: "accepted",
      body: await response.json(),
      statusUrl: response.headers.get("location")
    };
  }

  if (response.status === 409 || response.status === 422) {
    const problem = await response.json();
    return {
      kind: "conflict",
      code: problem.code,
      detail: problem.detail
    };
  }

  if (response.status === 429 || response.status === 503) {
    return {
      kind: "retryableByPolicy",
      retryAfter: response.headers.get("retry-after")
    };
  }

  throw new Error("Unhandled checkout response: " + response.status);
}
```

This is **illustrative code**, omitting safe Problem Details parsing, timeouts/AbortSignal, key persistence, deadlines, backoff, operation polling, and `401/403` handling. Do not ship verbatim as a production SDK.

### 19.1. Client-side retry rules

1. Generate the key when the user confirms intent, **not per network attempt**.
2. Persist the key with payload/checkout operation ID durably when surviving restarts/offline periods.
3. On timeout/lost response, prefer status lookup if an operation ID is known, or retry **the exact same key and payload**.
4. Apply exponential backoff + jitter, retry budgets, and deadlines.
5. On 409 `IDEMPOTENCY_IN_PROGRESS`, wait/poll; on 409 `CART_STATE_CONFLICT`, ask the user to review.
6. On 422 `IDEMPOTENCY_KEY_MISMATCH`, stop: this indicates reusing a key for a different intent.
7. On 202, do not treat the order as created; poll status.
8. On 429/503, inspect `Retry-After` and retry policy; never mint a new key.
9. When changing cart/address/coupon after a failure, create **a new intent** with a new key after resolving/reconciling the old one.
10. Never initiate a second payment while the previous outcome is unknown.

### 19.2. Client loses the key but still has the business reference

A mobile app might be uninstalled or lose local state before finishing retries. If `clientOrderRef` remains, provide an authorized lookup/resolution API. One approach:

```http
GET /v1/orders?clientOrderRef=web-2026-000718 HTTP/1.1
Authorization: Bearer <access-token>
```

This is an **illustrative optional endpoint**, not guaranteed in every API. If provided, scope strictly by tenant/caller, paginate/bound queries, and prevent enumeration.

## 20. Security of Idempotency and State

Risks to address:

| Risk | Control |
| --- | --- |
| Client A guesses B's key | Scope by principal/tenant/app; authorize before replay |
| Huge key strings | Header length limits, validation, rate limits |
| Attack flooding millions of keys | Quotas, TTLs, storage budgets, abuse monitoring |
| Replayed response holds stale PII | Current permissions and data policy |
| Predictable public orderId | Object-level authorization; never rely on obscurity |
| Client submits another tenantId | Never take tenant identity from request body |
| Client tampers with `totalMinor` | Server-side calculation only |
| Error probing for cart/order existence | Consistent 403/404 visibility policy |
| Logging raw keys, tokens, card data | Redaction, bounded retention |
| Key expires while side effect unclear | Retain operation/business reference for reconciliation |
| Reusing key across endpoints | Scope by operation |
| Forged payment webhooks | Signature/auth verification, replay protection, authoritative checks |

Never expose idempotency storage or request fingerprints as an unprotected lookup API. Payload hashes verify equivalence, not authorization.

### 20.1. Permissions can change between original request and retry

The caller originally had permission and the order was created. Later, access was revoked before a retry. Replaying a private `201` body based solely on the key would leak data. Verify current resource entitlement on replay; per policy, return `403/404` instead of the original body.

Meanwhile, never let changed permissions trigger a **new side effect**. Replay authorization and order existence are separate concerns.

## 21. Observability and Operational Reconciliation

Monitoring only `201` rates hides idempotency bugs until customers report duplicate orders.

### 21.1. Useful metrics

| Illustrative metric | Meaning |
| --- | --- |
| `order_create_requests_total` | HTTP attempts by route/status |
| `order_create_operations_total` | Unique claimed intents |
| `idempotency_claims_total` | Acquired claims |
| `idempotency_replays_total` | Replayed outcomes |
| `idempotency_mismatches_total` | Same key, different fingerprint |
| `idempotency_in_progress_total` | Concurrent duplicate hits |
| `order_business_conflicts_total` | Cart, stock, quote, reference conflicts |
| `inventory_reservation_attempts_total` | Calls to Inventory |
| `inventory_reservation_duplicates_total` | Downstream deduplications |
| `order_operations_reconciling` | Operations with uncertain outcome |
| `order_create_duration_seconds` | HTTP/transaction latency |
| `order_completion_duration_seconds` | Time from accepted to terminal outcome |
| `order_create_orphan_reservations` | Confirmed reservations lacking valid orders |
| `outbox_oldest_age_seconds` | Command/event dispatch lag |

These names are **illustrative only**. Labels should use operation, bounded error codes, and deployment version/region; **never** use order IDs, raw idempotency keys, emails, or tokens due to high cardinality and leakage.

### 21.2. Logs and traces with correlation IDs

A safe internal log entry:

```json
{
  "event": "order_create_conflict",
  "operation": "createOrder",
  "errorCode": "CART_STATE_CONFLICT",
  "requestId": "req_f91a",
  "cartState": "CHECKED_OUT",
  "deploymentVersion": "2026.11.27"
}
```

Avoid logging raw Authorization headers, card numbers, buyer addresses, or payload fingerprints in widely accessible logs. Log redacted/tokenized reference IDs under access controls for authorized reconciliation.

### 21.3. Auditing counts against business invariants

A reconciliation job can alert when:

- More than one order exists for the same `tenant + clientOrderRef`.
- More than one successful order exists for the same cart (if prohibited).
- Confirmed reservations have no order or remain unreleased past expiry.
- An order is `awaiting_payment` without a valid reservation.
- `RECONCILING` operations exceed age thresholds.
- One payment reference is captured multiple times.
- Outbox age grows or DLQs accumulate operations.

These checks complement HTTP error rates and latency. **An API can return fast 201s while corrupting business data.**

## 22. Matrix-Based Contract Testing

Test both **responses** and **backend state** after requests finish or reconcile. The cases below use the lesson's illustrative contract.

| ID | Scenario | Expected outcome and invariant |
| --- | --- | --- |
| `OC-001` | Valid order creation | 201 + Location; one order/reservation |
| `OC-002` | Async workflow | 202 + operation ID; does not prematurely promise order created |
| `OC-003` | Retry same key/body after 201 | Replays same order, no duplicate |
| `OC-004` | Two concurrent requests, same key/body | Exactly one owner executes side effect |
| `OC-005` | Same key, different address | 422 mismatch, old order untouched |
| `OC-006` | Same key, reordered JSON fields | Fingerprint matches per canonicalization rules |
| `OC-007` | Same key, modified quantity/cart | Mismatch or new request; never mis-replays |
| `OC-008` | Different key, same clientOrderRef | 409 reference conflict, at most one order |
| `OC-009` | Different key/ref, same cart | At most one successful checkout |
| `OC-010` | Stale cart revision | 409 CART_STATE_CONFLICT |
| `OC-011` | Already checked-out cart | 409 per business state |
| `OC-012` | Two carts contend for last SKU unit | Zero over-reservation |
| `OC-013` | Valid line items, total quantity exceeds cap | Business/schema error per rule, no order |
| `OC-014` | Coupon expires right at boundary | Applied/rejected accurately per timezone |
| `OC-015` | Two orders contend for last coupon quota | Never exceeds quota |
| `OC-016` | Stale quote | Does not silently raise price; prompts re-confirmation |
| `OC-017` | Shipping address from another tenant | Rejected, no data leaked |
| `OC-018` | Client submits `status: paid` | Field rejected/ignored |
| `OC-019` | Missing Authorization | 401 + WWW-Authenticate |
| `OC-020` | Caller unauthorized for cart | 403/404 per visibility policy |
| `OC-021` | Malformed JSON | 400, no side effects |
| `OC-022` | Unsupported Content-Type | 415 if JSON-only |
| `OC-023` | Invalid key length/format | Appropriate validation error |
| `OC-024` | Cross-tenant key collision | No replay or cross-tenant leak |
| `OC-025` | Caller permissions revoked pre-replay | Never returns unauthorized response |
| `OC-026` | Crash before claim commits | Retry claims cleanly; no duplicate |
| `OC-027` | Crash after claim, before transaction | Recovers, never stuck permanently |
| `OC-028` | Crash after commit, before response | Replays 201 for same order |
| `OC-029` | Lease expires while old worker alive | Fencing blocks stale owner commit |
| `OC-030` | Inventory times out after holding | RECONCILING, never reserves twice |
| `OC-031` | Event delivered twice | Consumer deduplicates; single charge/fulfillment |
| `OC-032` | Late payment webhook after cancel | Proper transition/compensation |
| `OC-033` | Retry after idempotency TTL | Business reference still blocks duplicate order |
| `OC-034` | Client retry backoff | Stays within retry budget/quota |
| `OC-035` | Operation query by another user | Status/orderId concealed |
| `OC-036` | GET order post-replay | Distinguishes live state from original snapshot |
| `OC-037` | PATCH order with stale If-Match | 412, no lost update |
| `OC-038` | Overload 429/503 | Retry-After if documented; no new intent |
| `OC-039` | Multi-region/multi-instance | Atomic claim and invariants hold across instances |
| `OC-040` | DB transaction rollback | No half-committed order/reservation |
| `OC-041` | Outbox worker restart | Commands never lost, safe redelivery |
| `OC-042` | DLQ/re-drive | No duplicate business side effects |
| `OC-043` | Canonicalization version upgrade | Live keys still match fingerprints properly |
| `OC-044` | Auth before conditional/replay | Caching/idempotency never bypasses auth |
| `OC-045` | High-concurrency load test | Zero over-reservation, latency within SLO |
| `OC-046` | Logs/metrics after errors | Correlation intact, no raw secrets/keys leaked |
| `OC-047` | Cart deleted/expired mid-request | Never creates invalid order or uses newer cart silently |
| `OC-048` | Client loses key, keeps reference | Protected reconciliation lookup exists |
| `OC-049` | Business conflict stored as terminal | Retries do not mutate finalized outcome |
| `OC-050` | Upstream outcome unclear past deadline | Alert/reconciliation, never fakes success |

Not every system uses all 50 cases identically; select per committed design. However, concurrency, crash-after-commit, unknown timeouts, tenant isolation, and replay semantics must always be tested intentionally.

### 22.1. Race tests must assert postconditions

Observing "one request returned 201 and one returned 409" is **insufficient**. Query authoritative state and verify:

```text
COUNT(orders WHERE cart_id = cart_718) = 1
COUNT(orders WHERE tenant_id = shop_01 AND client_order_ref = R) <= 1
confirmed_reserved_units(SKU-RED) <= stock_capacity_under_policy
captured_charge_count(payment_intent) <= 1
```

These queries describe invariants, not full production SQL. Across multiple services, use ledgers, reconciliation tools, or authorized test harnesses to verify cross-system invariants.

## 23. Designing Automated Tests for Concurrent Same-Key Requests

Test pseudocode:

```javascript
async function testConcurrentSameKey(api, payload, key) {
  const [r1, r2] = await Promise.all([
    api.createOrder(payload, key),
    api.createOrder(payload, key)
  ]);

  // Per policy: one response may be 201/202,
  // the other may be 409 in-progress/202/replay.
  const responses = [r1, r2];
  assert(responses.every(r => [201, 202, 409].includes(r.status)));

  // Wait for operations to settle via status endpoint.
  await waitForTerminalResolution(responses);

  const orders = await testDb.findOrdersByClientRef(
    payload.clientOrderRef
  );
  assert.equal(orders.length, 1);

  const reservations = await inventoryTestApi.findByOrder(
    orders[0].orderId
  );
  assert.equal(reservations.filter(x => x.confirmed).length, 1);
}
```

This is **test-harness pseudocode**, not runnable out of the box: `assert` and test adapters must come from your test environment. Ensure the two requests genuinely overlap in time, run across multiple iterations, and include multi-instance setups.

### 23.1. Concurrent distinct-key test

```text
Setup:
  Cart A contains SKU-RED x1
  Cart B contains SKU-RED x1
  Inventory available = 1
  KeyA != KeyB, RefA != RefB

Run:
  Send POST A and POST B concurrently

Assert:
  At most 1 confirmed reservation exists.
  No second order reaches stock-reserved state.
  Loser receives conflict or terminal FAILED operation per contract.
  Zero duplicate charges and zero orphan reservations.
```

A single-threaded test running A then B verifies only sequential validation, not atomic inventory reservation under race conditions.

## 24. Performance Measurement and Resource Considerations

Deduplication and concurrency controls carry overhead:

- Querying/inserting idempotency records.
- Lock/unique-index contention on shared keys or carts.
- Holding transactions while locking preconditions.
- Network calls to Inventory/Pricing/Payment.
- Outbox writes, queue lag, and replay result storage.
- Recovery jobs scanning stuck records.

Operational metrics to watch:

| Metric | Why needed |
| --- | --- |
| Checkout HTTP p50/p95/p99 | Client experience and deadline compliance |
| Idempotency claim latency | Detects contention / DB pressure |
| Conflict rate by reason | Separates normal retries from UX bugs |
| Cart revision conflict rate | Spots users checking out stale data |
| Inventory reservation wait/timeout | Upstream bottlenecks |
| 202→terminal completion latency | End-to-end business latency, not just HTTP |
| PROCESSING/RECONCILING age | Catches stuck operations |
| Retry amplification | How many HTTP attempts per business intent |
| Outbox lag/DLQ | Command/event delivery failures |
| Retention storage growth | TTLs, garbage collection, capacity |

**Shrinking TTL too aggressively to save DB space increases duplicate risk.** Conversely, keeping full response snapshots indefinitely may violate personal-data retention rules. Balance TTL, durable business uniqueness, and privacy.

## 25. Pre-Implementation API Design Review Process

A design review should include product/domain, API design, backend, inventory/payment owners, security, QA, SDK/client, and operations.

### 25.1. Reviewing by contract layer

| Layer | Questions to lock down |
| --- | --- |
| **Business** | Does "order created" mean stock held, paid, or merely accepted? |
| **Identity** | Which callers/tenants may check out, and who may see replayed results? |
| **HTTP** | When are POST/201/202/409/422/503 used? How do Location/Retry-After work? |
| **Schema** | Which fields come from clients vs. server? Nulls/missing/units? |
| **Idempotency** | Key scope, TTL, fingerprint, mismatch, replay, in-progress behavior? |
| **Concurrency** | Cart version, atomic inventory, coupon quota, business uniqueness? |
| **Transactions** | What does one transaction cover? Which upstreams sit outside? |
| **Failures** | Crashes, post-commit timeouts, unknown outcomes, duplicate messages? |
| **Consistency** | Is 201 immediately GETtable? Does 202 have a durable status endpoint? |
| **Security** | BOLA, mass assignment, secret logging, PII caching? |
| **Compatibility** | Can legacy SDKs handle 202, new statuses, and new error codes? |
| **Operations** | Metrics, DLQ, reconciliation, alerts/runbooks/rollback? |

A thorough review documents **decisions, trade-offs, residual risks, and verification plans**, never stopping at "we added idempotency so it is safe."

### 25.2. Common flaw-and-fix table

| Initial design | Flaw | Proposed fix |
| --- | --- | --- |
| POST without key or reconciliation | Retries create duplicates | Idempotency + business reference |
| Check `key exists` then insert | Multi-instance race | Atomic claim / unique constraint |
| Unique key only, no unique cart | Two intents with distinct keys check out same cart | Atomic cart transition / unique cart-order |
| Read stock then deduct later | Overselling | Atomic reservation or idempotent service |
| Client sends payable total | Price tampering / inconsistency | Server-side price snapshot |
| Return 201 right after enqueue | Overpromises relative to actual state | 202 + durable operation status |
| Treat timeout as rollback | Duplicate side effects | Reconcile via stable reference |
| Cache 503 permanently as final error | Retries stuck after backend recovers | Retryable / unknown outcome policy |
| Replay without auth checks | Data leak | Authorize before replay |
| Sequential tests only | Misses races | Parallel / multi-instance / fault-injection tests |
| Log raw idempotency keys/payloads | Data leakage, high cardinality | Redaction, bounded metric labels |
| Delete key record right after response | Safe retry impossible | Published TTL + durable business uniqueness |

## 26. Exercise: One Request, Three Timelines

Analyze three timelines. Assume a single tenant, one checkout per cart, and 1 unit left for the SKU.

### Exercise A — Retry after network drop

```text
10:00:00 Client sends POST K1, Ref R1
10:00:01 Server commits order O1, reserves SKU
10:00:02 Network drops; client misses 201
10:00:05 Client resends POST K1, Ref R1, identical body
```

Questions: Is O2 created? Is stock reserved twice? What should the response contain?

**Suggested answer:** No. The server replays O1's outcome per policy, returning the consistent order ID, status snapshot, and Location. If client permissions changed meanwhile, respect authorization without creating new side effects.

### Exercise B — Contention on the same cart

```text
10:00:00 Client A sends K1, Ref R1, cart rev 12
10:00:00 Client B sends K2, Ref R2, cart rev 12
10:00:01 Both A and B initially observe cart OPEN
```

Questions: Is reading OPEN enough for both to create orders? What constraint is required?

**Suggested answer:** No. Guarded update/transaction or unique cart-to-order constraint is required; only one intent may check out. The loser receives `409 CART_STATE_CONFLICT` per contract rather than silently grabbing the new revision to place another order.

### Exercise C — Inventory timeout

```text
10:00:00 API persists operation OP1 and sends reserve RSV1
10:00:01 Inventory holds RSV1 successfully
10:00:02 Response from Inventory drops
10:00:03 Order Service observes timeout
10:00:04 Client receives 202 or pending status per contract
```

Questions: Can it send a new reserve RSV2? Can it return 201? What must be monitored?

**Suggested answer:** Do not unconditionally issue RSV2 and do not promise 201 without evidence. Look up/reconcile RSV1 or retry with the exact same idempotent request ID; keep the operation pending/reconciling and monitor operation age, downstream deduplications, and orphan reservations.

## 27. Complete Checklist for Order Creation

- [ ] Clearly define "order created", "stock reserved", "paid", and "accepted."
- [ ] Establish sources of truth for cart, inventory, price, coupon, and payment.
- [ ] Request schema accepts only client-controllable inputs.
- [ ] Authentication, tenant/object-level permissions, and field permissions enforced.
- [ ] Idempotency header defines scope, format, fingerprint, TTL, and replay policy.
- [ ] Same-key, same-payload retries trigger zero new side effects.
- [ ] Same-key, different-payload requests rejected per error contract.
- [ ] Concurrent same-key requests arbitrated via atomic claim.
- [ ] Business reference/cart uniqueness persists independently of idempotency TTL.
- [ ] Cart revision/state checked atomically before finalizing order.
- [ ] Inventory/quotas arbitrated atomically, never check-then-act.
- [ ] Prices and coupons verified at commit per policy.
- [ ] External inventory holds use idempotent reservation IDs and recovery paths.
- [ ] 201 returned only when created per contract; 202 when durable operation is still in progress.
- [ ] 202 provides authorized operation/status lookup and terminal states.
- [ ] 409/422/412/429/503 carry clear semantics and client actions.
- [ ] 401 includes challenge; 403/404 never disclose cross-tenant resources.
- [ ] Problem Details includes machine-readable codes without leaking secrets/PII.
- [ ] HTTP timeouts are never treated automatically as transaction rollbacks.
- [ ] PROCESSING/RECONCILING states and stuck-lease/worker recovery exist.
- [ ] Fencing/ownership guards exist across multiple workers.
- [ ] Outbox and message consumers tolerate at-least-once delivery.
- [ ] Payment capture/refund/fulfillment never multiply side effects on retry.
- [ ] Clients preserve keys across retries without minting new keys on timeout.
- [ ] Replayed snapshots distinguished from GET current state.
- [ ] SDK supports both 201 and 202 and distinguishes business conflicts from in-progress.
- [ ] Tests cover multi-instance races, crashes before/after commit, upstream timeouts, and key expiry.
- [ ] Tests assert postconditions across DB/inventory/payment, not just status codes.
- [ ] Private caches/ETags/responses never serve the wrong principal.
- [ ] Metrics separate unique operations from HTTP attempts.
- [ ] Reconciliation checks catch orphan reservations, stalled operations, DLQs, and duplicate charges.
- [ ] Migration/rollback plans cover persisted data, not just server code.
- [ ] Offline/legacy SDK windows accounted for when sizing retention.
- [ ] OpenAPI documentation, code examples, error tables, and runtime behavior are consistent.

**Conclusion:** A safe order-creation API must answer **three distinct questions**: "Is this **the same intent being retried**?", "Is there **another intent competing for state or resources**?", and "After a network failure, **how far did side effects actually progress**?". Idempotency keys, business uniqueness, and concurrency control address the first two questions; transactions, operation states, outboxes, and reconciliation address the third. Only when they are connected through a clear, testable, and observable HTTP contract does order creation become reliable across multiple services and clients.

### References

- **RFC 9110 — HTTP Semantics**: POST, statuses 201/202/409/412/422, preconditions, and method semantics. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: structured error bodies and extension members. https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**: request/response schemas, headers, error contracts, and security. https://spec.openapis.org/oas/v3.1.1.html
- **HTTPAPI Idempotency-Key Header Internet-Draft**: key, fingerprint, and retry concepts; check standardization status and applicable documents before treating as normative. https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
- **PostgreSQL — INSERT**: unique conflict handling with `ON CONFLICT`. https://www.postgresql.org/docs/current/sql-insert.html
- **PostgreSQL — Transaction Isolation**: concurrency and transaction behavior. https://www.postgresql.org/docs/current/transaction-iso.html
- **Microsoft Azure Architecture Center — Saga distributed transactions pattern**: multi-service workflows and compensation. https://learn.microsoft.com/en-us/azure/architecture/patterns/saga
- **Microservices.io — Transactional Outbox**: durable transaction writes and event publishing. https://microservices.io/patterns/data/transactional-outbox.html
- **OWASP API Security Top 10 (2023)**: authorization, resource consumption, and API business flow abuse. https://owasp.org/API-Security/editions/2023/en/0x00-header/
