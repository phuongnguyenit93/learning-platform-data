# Aggregates and Consistency Operation Boundaries

## Lesson Objectives

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, aggregates help answer a crucial API design question: **which pieces of data must be valid together after every successful operation?** The answer determines where business rules live, transaction scope, and how concurrent updates are controlled.

After this lesson, you will be able to:

- Distinguish HTTP resources, entities, aggregates, and aggregate roots.
- Identify consistency boundaries from business invariants.
- Design URIs, HTTP methods, and responses aligned with those boundaries.
- Explain when a local transaction, version control, or a cross-resource workflow with compensation is needed.

The running example is an order management API in Java/Spring or equivalent technologies. The rules in the example are explicitly stated so you can adapt them to your own domain.

## 1. An Aggregate Is a Boundary That Protects Invariants

### 1.1. What Is an Invariant?

A **business invariant** is a condition that must hold true at points where the system commits valid data—for example, immediately after a transaction modifying an order commits.

Suppose the system has these rules:

1. Each line item's quantity must be an integer from 1 to 99.
2. An order uses only a single currency.
3. The order total equals the sum of `unitPrice × quantity` across its lines. This example omits taxes, shipping fees, and discounts.
4. Line items may only be edited when the order is in the `DRAFT` state.
5. An order may only be confirmed if it has at least one line item.
6. After confirmation, order line items and locked prices cannot be edited via the draft-editing API.

These rules must be enforced on the server side. Disabling an edit button in the frontend only improves UX; it does not protect data from another client or two concurrent requests.

### 1.2. Entity, Aggregate, and Aggregate Root

An **Entity** is an object whose identity persists over time. Both `Order` and `OrderLine` can be entities: a line item remains the same line when its quantity changes.

An **Aggregate** is a cluster of objects with a consistency boundary protected through a single entry point. In the example:

```text
Order aggregate
├── Order — aggregate root
│   ├── id, customerId, status, currency
│   ├── version, total
│   └── lines
│       ├── OrderLine L1
│       └── OrderLine L2
```

The **Aggregate root** is the entity acting as the entry point for changes that may affect the cluster's invariants. Instead of letting any code call `line.setQuantity(...)`, the application asks the order to execute an operation like `order.changeLineQuantity(...)`. The order knows its current state and can reject invalid changes.

In this model, updating a line and recalculating the order total is one unified business operation. If updating the line succeeds while recalculating the total fails, the entire change must roll back.

### 1.3. HTTP Resource Does Not Equal Aggregate

A resource is what the API exposes with identity and representations over HTTP. An aggregate is a domain-modeling concept serving correctness during data changes. The two concepts are often related, yet have no mandatory one-to-one mapping.

| Concept | Example | Design meaning |
|---|---|---|
| HTTP resource | `/orders/O123` | Clients can access a representation of an order |
| Sub-resource | `/orders/O123/lines/L1` | The API can provide a dedicated address for a line item |
| Entity | `OrderLine` with ID `L1` | A line has identity in the domain model |
| Aggregate root | `Order` | Entry point protecting line-editing, total, and status rules |
| Read projection | `/customers/C7/order-summary` | May combine data from multiple aggregates |

Nested URIs express relationships the API chooses to publish, but **do not automatically create transactions, locks, or aggregate boundaries**. Conversely, an endpoint returning order, customer, and product data in the same JSON does not merge those three objects into one aggregate.

Writes to sub-resources can be allowed as long as processing still passes through the root's invariant protection. What must be controlled is the write path, not the endpoint count.

## 2. Finding Boundaries Through Business Questions

### 2.1. Start from Operations and Conditions That Must Hold Together

For the operation "change quantity of line L1", ask sequentially:

1. Who is allowed to edit this order?
2. Which states allow editing?
3. Which values must be validated together?
4. If processing fails mid-way, what must revert to its prior state?
5. If another request is confirming the order, which outcome is acceptable?

The answers establish the operation's scope: checking permissions, reading order state, changing quantity, recalculating the total, and incrementing the version must be coordinated so an invalid state is never committed.

Do not start with a rule like "every table is an aggregate." One aggregate can span multiple tables. One table can also hold multiple independent aggregates.

### 2.2. Proposed Boundaries for the Order Example

| Data | Belongs to `Order` aggregate? | Reason in the example |
|---|---|---|
| Order status | Yes | Governs editing and confirmation operations |
| Line items and quantities | Yes | Must stay consistent with status and total amount |
| Unit price locked for a line | Yes | The order must preserve the applied price |
| Order total amount | Yes | Must match the persisted lines |
| Current customer profile | No | Has its own lifecycle and update operations |
| Current product catalog | No | Products can change names or prices independently |
| Product inventory | No | Multiple orders compete for the same stock pool |
| Payment transactions | No | Have their own lifecycle, providers, and errors |

An order can hold `customerId`, `productId`, and snapshot values taken at purchase time such as item name, unit price, or shipping address. Referencing by ID avoids having to load entire other aggregates on every order edit.

In the example, the server selects the unit price and stores it on the line item; clients cannot overwrite `unitPrice` or `total`. If the domain requires applying a new price list upon confirmation, repricing must be documented as a separate rule. Never assume locked prices always equal live catalog prices.

### 2.3. An Aggregate Should Be Just Large Enough to Uphold Rules

Overly large aggregates cause heavy lock contention, large data loads, and high version-conflict failure rates. For example, bundling a customer and their entire purchase history into one aggregate could cause updating a phone number to conflict with placing a new order.

Overly small aggregates scatter consistency rules across multiple places. Making each line item an independent aggregate while still requiring every line edit to guarantee order total and order status forces complex coordination.

Consider update frequency, element count, and contention levels. An order limited to a few dozen lines behaves differently from a list of millions of items. If model growth makes invariant checks too expensive, revisit both the boundaries and the business rules themselves, not just class names.

## 3. Translating Domain Boundaries into a REST Contract

### 3.1. Endpoints Must Clarify What Clients Can Change

One design could be:

| Operation | Endpoint | Illustrative behavior and response |
|---|---|---|
| Read order | `GET /orders/{orderId}` | `200 OK`, order representation and `ETag` |
| Create draft order | `POST /orders` | `201 Created`, `Location` pointing to the new order |
| Add line item | `POST /orders/{orderId}/lines` | `201 Created`, `Location` pointing to the new line |
| Update line quantity | `PATCH /orders/{orderId}/lines/{lineId}` | `204 No Content` after commit |
| Delete line item | `DELETE /orders/{orderId}/lines/{lineId}` | `204 No Content` after commit |
| Create order confirmation | `POST /orders/{orderId}/confirmations` | `201 Created` if creating a durable confirmation resource |

In the last row, `confirmation` must truly carry meaning in the contract: having an identity, status, or confirmation details accessible to the client. Do not invent fake nouns just to disguise an RPC call.

Another API might represent state transitions by updating the order resource. In that case, clearly define valid transitions and which fields clients may submit. The core principle is that state transitions still go through the same aggregate protection mechanism.

### 3.2. Write DTOs Must Be Narrower Than Read Representations

Example contract for editing a line item:

```http
PATCH /orders/O123/lines/L1 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "line-L1-v4"

{
  "quantity": 3
}
```

With JSON Merge Patch, omitted properties remain unchanged; `null` means removing the property. This API defines `quantity` as a required property on a line, so sending `"quantity": null` is rejected. `status`, `unitPrice`, `total`, and unsupported properties are also rejected; never bind arbitrary JSON straight into entities via automatic property assignment.

In this example, `If-Match` on the line URI uses the **line resource's** validator. The next section explains how to tie that validator to the aggregate version to simultaneously protect order status.

Example read representation of an order:

```json
{
  "id": "O123",
  "status": "DRAFT",
  "currency": "VND",
  "lines": [
    {
      "id": "L1",
      "productId": "P10",
      "quantity": 2,
      "unitPrice": 120000,
      "subtotal": 240000
    }
  ],
  "total": 240000
}
```

This response does not paginate line items. If an API paginates a subset of lines, `total` must be defined as the whole order's total; do not let clients mistake it for the sum of lines appearing on the current page.

### 3.3. Writing Related Fields Together in One Operation

If a rule requires two values to change simultaneously, the contract must provide a way to send them in the same business operation. For example, changing `shippingMethod` may require recalculating shipping fees and payment totals. Having clients update each field one by one easily creates invalid intermediate states.

One request can hold multiple changes within the same aggregate and be processed atomically. However, an HTTP request spanning multiple aggregates or multiple commands does not automatically guarantee atomicity; the API must publish clear success or partial-failure semantics.

## 4. How Local Transactions Protect Aggregates

### 4.1. Sharing a Single Commit Boundary

With a relational database and the order example, a local transaction might include:

```text
Begin transaction
  → Find the order within the scope the caller is permitted to access
  → Lock the root or perform an atomic version check
  → Read status and required lines inside the transaction
  → Check preconditions and invariants
  → Modify the line item
  → Recalculate the total amount
  → Write data and new aggregate version
Commit
  → Return success response
```

If any step fails before commit, changes must roll back. The API must never return success after updating the line without ensuring the updated total has been persisted.

Transactions also need a concurrency strategy. Having `@Transactional` alone does not guarantee two requests will always serialize according to domain rules; that also depends on how reads, locks, version checks, and isolation levels are configured.

### 4.2. Placing Rules Inside the Domain Model

The Java snippet below illustrates root behavior; persistence classes, exceptions, and serialization setup are omitted:

```java
// Illustrative excerpt inside Order.
// lines, status, and total have no public setters for the HTTP layer.
public void changeLineQuantity(String lineId, int quantity) {
    if (status != OrderStatus.DRAFT) {
        throw new OrderStateConflict("Only draft orders can be edited");
    }
    if (quantity < 1 || quantity > 99) {
        throw new InvalidQuantity("Quantity must be between 1 and 99");
    }

    OrderLine line = requireLine(lineId);
    line.changeQuantity(quantity);

    total = lines.stream()
        .map(item -> item.unitPrice().multiply(
            BigDecimal.valueOf(item.quantity())))
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}

public void confirm() {
    if (status != OrderStatus.DRAFT) {
        throw new OrderStateConflict("Order is no longer a draft");
    }
    if (lines.isEmpty()) {
        throw new OrderStateConflict("Cannot confirm an empty order");
    }
    status = OrderStatus.CONFIRMED;
}
```

Monetary amounts are computed using `BigDecimal` with currency and rounding conventions defined by the domain. The example uses VND and integer amounts to focus on consistency boundaries. Domains with taxes or discounts require explicit rounding rules for each line and the order total.

The domain model centralizes rules, yet does not by itself solve database concurrency. Two in-memory copies of the same `Order` across two requests can still both pass the `DRAFT` check without coordination at the transaction layer.

### 4.3. A Testable Implementation Option: Locking the Root

Application-layer pseudocode:

```java
@Transactional
public void changeQuantity(
        String orderId,
        String lineId,
        String ifMatch,
        int quantity,
        Actor actor) {

    // Lock the root row; equivalent to SELECT ... FOR UPDATE.
    // The repository simultaneously restricts access by actor.
    Order order = orders.loadRootForUpdate(orderId, actor);

    // Read current line states after acquiring the root lock.
    orders.loadLinesInto(order);
    OrderLine line = order.requireLine(lineId);

    // Compare strong ETag of the current line resource itself.
    // Example: "line-L1-v4", where v4 is the Order's version.
    preconditions.requireMatch(ifMatch, lineEtag(order, line));

    order.changeLineQuantity(lineId, quantity);
    order.advanceVersion();
    orders.save(order);
}
```

This is an illustrative processing contract, not standalone runnable Spring code. `preconditions.requireMatch` must implement proper HTTP header semantics, not merely split strings to extract numbers. The contract may require a specific strong ETag to guard against stale updates and document clearly how other header formats are handled.

For this locking approach to work:

- Every write path for line items or order status must lock the same root before editing.
- Lines to be used must be read inside the transaction in their current state, avoiding stale copies fetched before locking.
- Line data, total amount, and root version must be persisted in the same transaction.
- The transaction must span through commit; save or commit failures must fail the operation.
- Never hold locks while waiting on users or calling payment services over the network.

A script directly updating the line-item table while bypassing the root can break these guarantees. Root locking coordinates only write paths following the same protocol; database constraints remain useful where appropriate, such as foreign keys and positive quantity checks.

### 4.4. Another Option: Version Check on Write

With optimistic locking, writing the root typically includes a condition like:

```sql
UPDATE orders
SET total = :newTotal,
    version = version + 1
WHERE id = :orderId
  AND version = :expectedVersion;
```

If zero rows are updated, do not treat the operation as successful. Related line changes must be in the same transaction so they roll back when a conflict is detected.

When using JPA, `@Version` on the root is helpful, though actual mapping behavior must be tested: modifying a child entity does not guarantee in all models that the root version automatically increments. Ensure every change affecting invariants participates in root version checking—for example, explicitly updating the root or using an appropriate forced version increment. Never check only individual line versions and conclude order state is protected.

Do not mix the two strategies haphazardly. The team should pick a consistent mechanism, know which operations acquire locks or check versions, and verify behavior under truly concurrent transactions.

## 5. Aggregate Versions, ETags, and Concurrent Updates

### 5.1. Lost Updates and Business Conflicts Are Related Problems

Suppose order `O123` is at version 4:

```text
A reads the order and line L1 at version 4
B reads the order and line L1 at version 4
A changes quantity to 3, commits version 5
B changes quantity to 8 based on data read at version 4
```

Without version checking, A's change can be overwritten by B without B noticing. That is a lost update.

Another race:

```text
A wants to edit a line while the order is DRAFT
B wants to confirm that same order
```

Even though A and B modify different fields, they still compete over the invariant "never edit lines after confirmation." Hence locking or versioning only the line item is insufficient in this model.

### 5.2. Validators Must Belong to the Exact Target Resource

Suppose the API provides:

```http
GET /orders/O123

HTTP/1.1 200 OK
ETag: "order-O123-v4"
```

```http
GET /orders/O123/lines/L1

HTTP/1.1 200 OK
ETag: "line-L1-v4"
```

The two validators differ. In the illustrative design, both depend on version 4 of the aggregate. When a significant order change commits, the root version increments; validators of resources protected by that version also change.

Clients edit a line using `If-Match: "line-L1-v4"` on the line URI. Do not take the order URI's `ETag` and blindly send it as the precondition for the line URI. If you prefer exposing only the root's validator, design the update operation on the order resource itself instead of making clients guess sub-resource validators.

The API uses a **strong ETag** for `If-Match` preconditions. A string prefixed with `W/` is a weak ETag and does not satisfy strong comparison. ETag values are opaque tokens to clients: clients store and echo the received token, without incrementing version numbers or guessing new tokens.

Using a database version directly as a strong ETag is valid only if the design ensures the validator changes whenever the corresponding representation changes, while properly handling representation variants. If the response embeds customer names or product prices that change independently, relying solely on order version may be insufficient. Either restrict representation data to version-managed snapshots or compute a validator covering all contributing data.

Having a validator change even when a line's JSON did not change can still be valid. That is a conservative conflict-control choice: editing line L2 can cause an edit request for line L1 from an older version to be rejected. Weigh this contention level before optimizing per-line versioning, as any optimization must continue protecting whole-order invariants.

### 5.3. Precondition Checks and Changes Must Be Coupled

Wrong approach:

```text
Read version → compare in controller → wait → unconditional update
```

Between comparison and update, another request can still commit. Version checking must be tied to an atomic write operation or executed within an appropriate lock scope as shown in the pseudocode above.

To illustrate two conditional operations, the table below uses the variant that confirms via `PATCH /orders/O123` with `If-Match` obtained from `GET /orders/O123`. If using `POST /orders/O123/confirmations`, do not blindly apply the order's ETag to that URI; the contract needs a corresponding control mechanism, while root locking and invariants must still be protected.

Valid outcomes when two requests start from version 4:

| Request winning first | State after commit | Remaining request |
|---|---|---|
| Edit line | Order still `DRAFT`, version 5 | Confirm with stale validator is rejected; client re-reads and decides |
| Confirm | Order `CONFIRMED`, version 5 | Edit line with stale validator is rejected; even after re-reading, confirmed orders cannot be edited |

If an `If-Match` mismatch is detected, return `412 Precondition Failed`. If the client sends the current precondition yet the operation violates business state, return `409 Conflict` per the example contract. Standard checks such as authentication, authorization, and resource existence must still be applied; never use this table to skip them.

### 5.4. Status Codes and Error Contract

| Scenario | Recommended response |
|---|---|
| Invalid JSON or request syntax | `400 Bad Request` |
| Unsupported patch media type | `415 Unsupported Media Type` |
| Quantity outside 1–99 or attempting to remove required property | `422 Unprocessable Content` |
| Missing precondition on an operation where the API mandates `If-Match` | `428 Precondition Required` |
| `If-Match` precondition does not match current resource | `412 Precondition Failed` |
| Order already confirmed or confirming an empty order | `409 Conflict` |
| Unauthenticated | `401 Unauthorized`, with appropriate challenge |
| Operation not permitted | `403 Forbidden`, or `404` per existence-hiding policy |
| Resource does not exist in access scope | `404 Not Found` |

This is an illustrative contract. The API must standardize its error policy and document it in OpenAPI; do not let each controller pick different codes for the same situation.

Example error using Problem Details:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-editable",
  "title": "Order does not allow editing",
  "status": 409,
  "detail": "Order O123 has already been confirmed.",
  "instance": "/orders/O123/lines/L1",
  "code": "ORDER_NOT_EDITABLE"
}
```

`code` is an extension field for stable client handling. Error messages must not leak order details before the caller is verified to have access permission.

### 5.5. ETags Also Relate to Reads and Caching

`If-Match` protects conditional writes. For reads, clients can send `If-None-Match` to validate cached responses; if the representation has not changed, the server can return `304 Not Modified`.

Concurrency control does not replace caching policy. Order APIs handle private data and must publish appropriate `Cache-Control` headers, such as allowing private caching with revalidation, or `no-store` when policy prohibits storage. After a write to a line URI, do not assume caches for the order URI are automatically invalidated; clients and infrastructure need appropriate refresh policies. ETags detect stale data on revalidation, rather than actively pushing updates to caches.

## 6. When Operations Span Beyond One Aggregate

### 6.1. Order Confirmation Does Not Automatically Guarantee Inventory and Payment

In previous sections, `confirm()` only protected the order's internal rules: the order must still be a draft and have line items. It does not prove inventory has been reserved or payment has succeeded.

If the business requires both conditions before declaring an order confirmed, add an explicit workflow. Never return `CONFIRMED` and silently hope remaining steps succeed.

A workflow might look like:

```text
DRAFT
  → PENDING_CONFIRMATION
      → Inventory reservation succeeds
      → Payment authorization succeeds
      → CONFIRMED

If a step fails:
  → Record the failed step
  → Compensate succeeded steps, if needed
  → REJECTED or a compensation-pending state
```

In this design, `PENDING_CONFIRMATION` also forbids editing lines. Prices and quantities must stay fixed or be managed by a separate change rule so later steps do not charge a different version than the one whose inventory was reserved.

### 6.2. Each Aggregate Protects Its Own Responsibilities

| Aggregate or component | What it must protect on its own |
|---|---|
| Order | Valid state transitions; order contents cannot be modified outside rules |
| Inventory | Reservations never exceed available stock per system policy |
| Payment | Avoid creating unintended duplicate transactions for the same business request |
| Orchestrator | Track steps, retries, timeouts, and compensation |

Reading "5 items left" and then creating an order for 5 items does not guarantee enough stock remains under concurrent orders. The reservation operation on the inventory side must check and update availability atomically.

If all data lives in a single database and the requirement is truly immediate atomicity, a local transaction touching multiple aggregates can be an intentional choice. It increases coupling and contention scope, which must be weighed. Aggregate boundaries are not a technical ban forbidding every multi-root transaction.

When data lives in independent services and data stores, `@Transactional` in the order service does not cover HTTP calls to inventory or payment providers. Choose an appropriate coordination mechanism; a common choice is a saga with local steps and compensating actions.

Compensation is a new business operation, such as releasing a stock reservation or issuing a refund. It can fail, need retries, and may not completely reverse effects that already occurred. Never describe a saga as a cross-service database rollback.

### 6.3. Exposing Intermediate States via the API

If confirmation requires asynchronous processing, the API can return:

```http
HTTP/1.1 202 Accepted
Location: /operations/OP789
Content-Type: application/json

{
  "operationId": "OP789",
  "orderId": "O123",
  "status": "PENDING"
}
```

`202 Accepted` indicates the request was accepted, not a promise that the order is confirmed. Clients read the operation resource or the order to learn the final outcome.

The contract must document intermediate states, reservation timeouts, failure tracking, and whether clients can retry or cancel the request. Whether the final flow returns `201` for an already-created confirmation or `202` for pending processing must be stated clearly; these are two distinct processing variants.

### 6.4. Recording State and Publishing Events Must Not Leave Gaps

A common bug:

```text
Commit order to PENDING_CONFIRMATION
→ Process crashes before sending inventory-reservation event
→ Order gets stuck because no event triggers further processing
```

With a transactional outbox, the service writes the order state and an event record in the same local transaction. Another process reads the outbox and publishes events.

An outbox reduces the risk of losing events across two separate writes, yet events can still be delivered multiple times. Consumers need deduplication or idempotent processing. Marking an event processed and applying local data effects must also be coordinated so a crash does not cause effects to apply twice.

## 7. Retries and Idempotency Belong to the Operation Contract

A client may time out after the server has already committed. The client then cannot tell whether the operation failed or only the response was lost.

Two mechanisms answer two different questions:

| Mechanism | Question answered |
|---|---|
| Version or `If-Match` | Am I editing from stale state? |
| Request idempotency | Has this business request already been accepted or executed? |

Setting quantity to 3 can yield the same business outcome when repeated, yet `PATCH` in general is not inherently idempotent; an "increment by 1" patch behaves differently. Adding lines with `POST` or creating payment requests must be explicitly designed for retries.

Example API convention:

```http
POST /orders/O123/confirmations HTTP/1.1
Idempotency-Key: 7e548c1b-06be-41f8-a596-d1d43d258dcb
Content-Type: application/json

{}
```

For this convention to work, the server must:

1. Scope the key, such as by tenant or user, operation type, and order.
2. Store a fingerprint of the request payload along with processing status and the result or operation resource ID.
3. Prevent two concurrent requests with the same key from spawning two workflows; a uniqueness constraint and intake record in a local transaction can enforce this.
4. When the key is resent with the same content, return the stored result or the same in-progress resource per contract.
5. When the same key arrives with different content, reject with a published error such as `409 Conflict`.
6. Publish the key retention period and behavior after expiration.

`Idempotency-Key` here is a contract convention supported by the API; clients cannot merely attach a header and assume every server deduplicates. This key does not replace authentication, authorization, or order state checks.

If the operation causes external side effects, storing results only in the order database is insufficient to prevent double-charging. Pass a stable identifier to providers supporting idempotency, alongside reconciliation and handling for unknown outcomes. Never promise "exactly-once execution" solely because an outbox or header is present.

## 8. Documenting Operation Boundaries in OpenAPI

OpenAPI must document writable data, required preconditions, and errors clients can handle. The excerpt below illustrates editing a line item; it is a partial contract, not a complete OpenAPI document:

```yaml
paths:
  /orders/{orderId}/lines/{lineId}:
    patch:
      summary: Update quantity of a draft order line
      description: >-
        Updates line, order total, and order version in a single transaction.
        If-Match must use the strong ETag obtained from the line resource.
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: path
          name: lineId
          required: true
          schema:
            type: string
        - in: header
          name: If-Match
          required: true
          schema:
            type: string
          example: '"line-L1-v4"'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              properties:
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 99
      responses:
        '204':
          description: Change committed; no response content
        '409':
          description: Order state does not allow changes
        '412':
          description: If-Match does not match current resource
        '422':
          description: Patch content violates data constraints
        '428':
          description: Missing required If-Match precondition per API contract
```

The schema does not mark `quantity` required, matching patch semantics: `{}` requests changing no properties. `null` is not of type `integer` and is therefore rejected. Even before processing an empty patch, the server still applies required authentication, authorization, and preconditions. The contract must also specify behavior for operations on confirmed orders.

A complete OpenAPI document needs security schemes, remaining responses from the error table, the Problem Details schema, and the read endpoint returning ETags. A description saying "in a single transaction" is a behavioral commitment to implement and test; OpenAPI documentation alone does not create transactions.

## 9. Testing Invariants and Contention Scenarios

The following cases serve as test design criteria for the API, beyond merely checking whether controllers return expected HTTP codes:

| Scenario | What to observe |
|---|---|
| Valid quantity change | Line and total change together; version increments per policy |
| Quantity of 0 or 100 | Request rejected; data unchanged |
| Edit line of confirmed order | Neither line nor total changes |
| Failure after writing line before saving total | Entire transaction rolls back |
| Two requests using the same stale validator | When editing from the same version, only one operation commits; the other receives the properly mapped precondition or conflict error |
| One request edits line, one confirms | Never commit a confirmed order containing disallowed edits |
| User alters `orderId` or `lineId` | Cannot read or edit another user's order; line must genuinely belong to the URI's order |
| Retry after lost confirmation response | No duplicate workflow created for the same valid idempotency key |
| Consumer receives the same stock-reservation event twice | No unintended duplicate stock deductions |
| An external step fails | Operation status shows failure or compensating; does not falsely report confirmed |

Concurrency tests must make two transactions truly overlap, using synchronization barriers to control ordering. Running two requests sequentially does not prove concurrency controls work. In Java/Spring, integration tests should use a database with locking and isolation semantics compatible with production; mocked repositories cannot verify this.

For rollback tests, deliberately inject a failure after one write step to inspect the final state of both root and line items. For outbox and idempotency, simulate lost responses or process crashes at critical boundaries, because happy-path runs never expose dual-write bugs.

## 10. Pitfalls to Avoid

| Pitfall | Design fix |
|---|---|
| Every entity or table must have an independent CRUD API | Choose operations from the domain; every write path must protect invariants |
| URI nested under order implies automatic shared transaction | Explicitly implement transactions and concurrency controls on the server |
| Adding `@Transactional` alone stops all race conditions | Verify locks, versioning, isolation levels, and all write paths |
| `@Version` on line items protects order status | Coordinate all invariants that depend on the root |
| Reusing order ETag for every sub-URI | Use the target resource's validator or move updates to the resource holding the validator |
| Letting clients send `total` to skip server computation | Server computes derived values per domain rules |
| Reading stock availability guarantees ability to buy | Perform atomic reservation at the inventory authority |
| One HTTP request rolls back all cross-service effects together | Publish transaction boundaries and cross-component coordination workflows |
| Events will arrive eventually so intermediate states are unnecessary | Model processing, failure, timeout, and compensation in the contract |

## 11. Practice Exercise

A scheduling API has `Appointment`, `Participant`s, meeting room resources, and booking fee payment requests. Determine:

1. Which rules must hold true immediately when editing the participant list succeeds?
2. Should the meeting room, all room bookings, and payments be placed inside a single aggregate?
3. How should two concurrent requests—one changing time, one confirming the appointment—be coordinated?
4. When the room is reserved yet payment fails, what status does the client observe and how does the system compensate?
5. Where can retries after timeout create duplicate bookings or payments?

Hint: the appointment can protect its status and participant list, while the room-schedule authority prevents double-booking time slots. Checking participant count against room capacity is only reliable if capacity data and room-change rules are clearly defined. Room reservation must be atomic at the resource authority; reading that a room is free is not a reservation commitment.

When solving the exercise, write down at least one invariant, one data-modifying endpoint, one concurrency scenario, and one failure state understandable by clients. Every boundary choice must explain which data commits together and which data requires workflow coordination.
