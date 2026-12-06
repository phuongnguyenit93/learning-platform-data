# Distinguishing API Boundary Validation from Business Invariant Enforcement

## 1. A Valid Request Can Still Produce an Invalid Business State

Suppose a warehouse has **10 sellable units** in stock. Two customers simultaneously send requests to reserve **7 units**:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: reserve-customer-a-001

{
  "sku": "SKU-42",
  "quantity": 7
}
~~~

Both requests can pass very reasonable checks at the API boundary:

- The **Content-Type** header is the supported **application/json**.
- The body contains syntactically valid JSON.
- **sku** is a non-empty string.
- **quantity** is an integer greater than 0 and does not exceed the per-request limit.
- The caller is authenticated and authorized to request inventory reservations for that warehouse.

If each request reads stock **10**, checks **10 >= 7**, and writes a subtraction of **7** without synchronization, both may believe they succeeded. The result can be **14 units promised for reservation when only 10 exist**. A system can also suffer a **lost update** when two transactions both overwrite the remaining count from 10 down to 3, leaving stock looking non-negative while active reservations exceed 10.

**The problem does not lie in the request's syntax or data types.** The issue is that the business condition **must not reserve more than the sellable quantity** must be enforced at **the moment state actually changes**, even under concurrent requests, retries, or an internal system invoking the business logic directly.

This is the core distinction:

- **API boundary validation:** determines whether an incoming request conforms to the format, structure, input constraints, access conditions, and conventions of the contract.
- **Business invariant enforcement:** ensures that **every accepted state change** preserves the conditions that must always hold in the business domain, at the appropriate write/commit boundary.

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a communication contract between systems. Input validation and invariants must be designed together so that request–response has clear semantics, errors are helpful, data stays correct under load, update operations are safe, retries are handled reliably, and compatibility is maintained across versions.

**After this lesson, learners will be able to:**

1. Distinguish syntax, schema, authorization, application rule, and business invariant checks.
2. Identify where a rule must be enforced: API boundary, domain service, database, or multi-service coordination mechanism.
3. Explain why check-then-write (**check-then-act**) can fail under concurrency.
4. Use transactions, atomic conditional updates, uniqueness, optimistic concurrency, and idempotency to keep state correct.
5. Design HTTP error contracts so clients distinguish **invalid input**, **current-state conflict**, **lack of permission**, and **uncertain outcome**.
6. Test invariant correctness across concurrent requests, retries, downstream failures, and multiple write channels.

## 2. Defining “Valid” Across Different Layers

The question “is this request valid?” can carry at least five meanings.

| Layer | Question | Example | Typical check location |
| --- | --- | --- | --- |
| **Protocol and media type** | Can the HTTP message/content be understood? | Unsupported Content-Type, malformed JSON | Gateway, HTTP parser, body parser |
| **Structure/schema** | Are types, required fields, and static bounds met? | quantity is a string, sku missing, negative number | API boundary, validator/schema |
| **Authentication and authorization** | Who is calling; do they have permission on this resource? | Client belongs to another tenant | Gateway and service enforcing permissions |
| **Application/domain rules** | Is the data meaningful and the operation allowed in the current state? | Cannot cancel a delivered order | Application/domain layer |
| **Commit-time invariants** | After concurrent changes, is the persisted state still valid? | Non-negative stock; unique externalOrderId | Transaction/aggregate/database/distributed protocol |

The table describes **responsibilities**, not five completely independent tiers. For example, **quantity > 0** can be expressed in JSON Schema for early error reporting while also serving as a precondition on a domain command. If the domain is invoked via a queue or batch job bypassing HTTP, it still must not allow **Reserve(quantity = -1)** to inflate stock.

### 2.1. API Boundary Validation Protects the Input Contract

The API boundary knows request-level facts:

- HTTP method, URI, query, headers, and **Content-Type**.
- Whether the body can be parsed and matches **JSON Schema/OpenAPI**.
- Whether fields are present, properly typed, and within static bounds.
- Whether the client has valid credentials/tenant context and permission to perform the operation.
- Whether the request is too large, too deeply nested, or exceeds quota.

These checks provide **early, clear, and efficient feedback**. Yet they cannot guarantee the final outcome based solely on an earlier read.

### 2.2. Invariants Are Conditions That Must Always Hold for Valid State

Example invariants in an order system:

- **No active inventory reservations exceed the quantity actually available to sell**, under the published inventory model.
- **Each (tenantId, externalOrderId) maps to at most one logical order** if the contract declares that uniqueness.
- **A delivered order cannot transition back to unpaid** via an invalid update command.
- **Total amount is computed from line items, taxes, and discounts per business formulas**, rather than accepting an arbitrary total declared by the client.
- **Available balance never drops below the allowed threshold** during ledger postings.
- **Refund records never exceed the remaining refundable amount**, even with concurrent refund requests.

Invariants depend on **current state and state-changing operations**. They must hold even when data arrives through REST APIs, workers, webhooks, message queues, admin tools, or scheduled jobs.

### 2.3. Not Every “Business Rule” Is an Invariant

A rule like “do not accept coupons after 23:59” may govern whether a command is permitted. A rule like “total reserved quantity never exceeds sellable quantity” is a condition that must hold for valid state. Both belong to business logic, yet **invariants** specifically emphasize correctness **across state transitions**, including concurrency and recovery.

In practice, boundaries do not have to be rigid. What matters is that each rule has an **authoritative place of enforcement**, rather than existing merely as a reminder inside a controller.

## 3. Distinguishing Early Checks from the Final Guarantee

A multi-layered architecture typically follows this flow:

~~~mermaid
flowchart TD
    C["Caller / SDK"] --> G["Gateway: framing, rate limit, initial auth"]
    G --> P["API: parse, schema, per-resource permissions"]
    P --> A["Application service: orchestrate use case"]
    A --> D["Domain: state transition guards / invariant"]
    D --> T["Transaction and authoritative data store"]
    T --> E["Outbox / downstream per contract"]
    E --> R["Response or operation status"]
~~~

| Component | Primary check/defense | What it cannot guarantee alone |
| --- | --- | --- |
| **Client** | UI validation, early guidance to fix input | Current server data or final permissions |
| **Gateway** | Byte limits, TLS, auth, quota, routing | Inventory or order-state invariants |
| **HTTP controller** | Parsing, Content-Type, schema, error mapping | Concurrency/atomicity or cross-service consistency |
| **Application service** | Use-case selection, orchestration, tenant scope | Commit outcome without transactions/coordination |
| **Domain layer** | Business rules and valid state transitions | Race protection across concurrent readers/writers without persistence guards |
| **Database/transaction** | Constraints, locking, atomic updates, commit | Every invariant spanning multiple independent DBs |
| **Worker/downstream** | Dedup, local invariants, state machine, retry | Proving the outermost client received the response |

**Checking the same rule at multiple layers can be reasonable**, provided each serves a distinct purpose:

- The API checks **quantity >= 1** to return field errors immediately.
- The domain refuses a Reserve command with quantity <= 0 from any entry channel.
- Persistence uses appropriate constraints so even writes from another path cannot corrupt state.

This is not mechanical code duplication; it is **defense along trust boundaries and transaction boundaries**.

## 4. An Inventory Reservation Contract Used Throughout This Lesson

Suppose a service exposes an **Inventory Reservation** resource:

~~~http
POST /v1/inventory-reservations HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: reserve-tenant-a-20261127-001

{
  "sku": "SKU-42",
  "quantity": 7,
  "externalOrderId": "partner-a-ord-42"
}
~~~

Illustrative input contract:

| Field | Type | Input rule | Business relation |
| --- | --- | --- | --- |
| **sku** | string | Required, non-empty, length limit | SKU must belong to the catalog and be reservable |
| **quantity** | integer | Required, 1 to 100 per request | Must not reserve beyond sellable quantity |
| **externalOrderId** | string | Required, non-empty, tenant-scoped | One reservation creation intent may need to be unique by this key |
| **Idempotency-Key** | HTTP header string | Per API policy; same intent uses same key | Prevents duplicate processing on retries |
| **Tenant** | From trusted auth context | Never trust tenantId solely from body | Determines permissions and data scope |

**Quantity from 1 to 100** can be validated right at the boundary. However, **availableQuantity >= quantity** must be verified **at the exact moment the authoritative data source is updated**.

### 4.1. Response When a Reservation Is Created

~~~http
HTTP/1.1 201 Created
Location: /v1/inventory-reservations/res_42
Content-Type: application/json

{
  "id": "res_42",
  "sku": "SKU-42",
  "quantity": 7,
  "status": "ACTIVE",
  "externalOrderId": "partner-a-ord-42"
}
~~~

201 is only meaningful when the reservation resource has been created per contract commitments. If the API merely **queued work for a worker**, it usually needs to return **202 Accepted** with **operationId/statusUrl**, or 201 for an actually created **job resource** while making clear the reservation is not yet created.

### 4.2. Response When Stock Is Insufficient

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Cannot reserve requested quantity",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "requestId": "req-42"
}
~~~

**409** is one option when the request is valid in syntax/types but conflicts with **current inventory state**. Some systems may use another code per business semantics; what matters is a consistent error contract so clients do not mistake it for a JSON formatting error.

Do not expose exact stock counts of another tenant or warehouse in error bodies by default; inventory levels can be sensitive.

## 5. Boundary Checks: Data Types, Static Constraints, and Fail-Fast Errors

### 5.1. Can It Be Parsed, and Does It Match the Schema?

The three requests below have different issues.

**Malformed JSON syntax:**

~~~http
POST /v1/inventory-reservations HTTP/1.1
Content-Type: application/json

{"sku":"SKU-42","quantity":7,}
~~~

A natural choice: **400 Bad Request**, because JSON cannot be parsed.

**Unsupported media type:**

~~~http
POST /v1/inventory-reservations HTTP/1.1
Content-Type: text/plain

{"sku":"SKU-42","quantity":7}
~~~

If the endpoint only accepts **application/json**, return **415 Unsupported Media Type**. A body that looks like JSON does not make the declared content type JSON.

**Valid JSON that violates the schema:**

~~~json
{
  "sku": "SKU-42",
  "quantity": "bảy"
}
~~~

The JSON parser reads the object, yet **quantity** has the wrong type. Under the example policy, the API uses **422 Unprocessable Content**. Another API might pick 400 for schema validation; either choice must be published and not changed arbitrarily across endpoints.

### 5.2. What Should Typically Be Checked Before Entering the Domain?

- Required/present: **sku**, **quantity**, **externalOrderId**.
- Types: quantity is a true integer, not string **"7"** or **7.5** unless allowed by contract.
- Static bounds: 1 <= quantity <= 100.
- Strings: length, character set, identifier format when needed.
- Objects: disallowed fields, array/nested structure, max element counts.
- Content: media type, content coding, byte size, nesting depth.
- Headers/query: supported parameter names, parseable values, time limits.
- Tenant context: caller authentication, basic access rights, never accepting self-declared permissions from the body.

These early checks reduce load on the domain/database and tell the client what to fix. However, **never load all current business data into a pre-transaction validator and assume invariants are now protected**.

### 5.3. Do Not Coerce Types in Ways That Alter Meaning

If the schema requires an integer, the server should not arbitrarily convert:

~~~json
{"quantity": "7"}
~~~

into integer **7** unless the contract explicitly accepts string representations. Implicit coercion bugs are even riskier with **"0"**, **null**, **true**, or very large numbers.

For IDs, **"00042"** and **42** can differ; string IDs must be preserved verbatim. For money, avoid binary floats when exact decimals are required. A “convenient” validator that silently alters inputs can hide contract violations from clients.

## 6. Domain Invariants: State Transitions Must Be Protected at the Source of Truth

Consider a simple inventory model:

~~~text
availableQuantity >= 0
reservedQuantity >= 0
soldQuantity >= 0

Reserve(q):
    q > 0
    availableQuantity >= q
    availableQuantity := availableQuantity - q
    reservedQuantity := reservedQuantity + q
~~~

These equations are an **illustrative model**, not covering all real states such as damaged goods, safety stock, backorders, or multi-warehouse stock. Yet they clarify the invariant: **availableQuantity cannot become negative from an accepted reservation**.

If the controller checks **quantity >= 1**, yet the domain service receives **quantity = -5** from a message queue and subtracts a negative number, the system can falsely increase inventory. The domain must protect command preconditions **across all entry points**.

If the controller checks **availableQuantity >= q** upfront, yet two requests race, **the condition may no longer hold at write time**. The domain and persistence layers must guard this boundary.

### 6.1. “True at Read Time” Does Not Guarantee “True at Write Time”

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant DB as Inventory DB
    A->>DB: SELECT available = 10
    B->>DB: SELECT available = 10
    Note over A,B: Both see enough for 7
    A->>DB: Write reserve 7
    B->>DB: Write reserve 7
    Note over DB: Risk of oversell or lost update
~~~

This is a **TOCTOU (time-of-check to time-of-use)** bug: a condition valid at check time is not guaranteed to remain valid at use time.

### 6.2. Rule Authority Must Be Defined

If **Inventory Service** is the source of truth for sellable stock, **Order API** can query stock to **display an estimate** before creating an order, yet cannot turn that read into a reservation commitment. Only an atomic reserve operation executed by Inventory Service per contract can grant authoritative confirmation.

Likewise, client-side price checks for display do not allow the client to assert an authoritative order total. **Pricing/Order domain** must recompute and protect pricing rules at the appropriate business step.

## 7. Methods for Enforcing Invariants Within One Database

When data can change concurrently, do not write logic like:

~~~text
available = SELECT available_quantity FROM inventory WHERE sku = ?
if available >= requested:
    UPDATE inventory SET available_quantity = available - requested
    INSERT reservation
~~~

If multiple transactions read and then write concurrently, the application-level check can be bypassed. Choose a synchronization mechanism suited to the database and data domain.

### 7.1. Atomic Conditional Updates

With a relational database supporting statement atomicity and appropriate transactions, perform a conditional update:

~~~sql
-- PostgreSQL-style SQL, executed inside a transaction.
UPDATE inventory
SET available_quantity = available_quantity - :requested,
    reserved_quantity = reserved_quantity + :requested
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available_quantity >= :requested
RETURNING sku, available_quantity, reserved_quantity;
~~~

**Meaning:** only deduct stock if the condition still holds when executing the update. If zero rows are returned, the SKU may not exist, may not belong to the tenant, or may lack sufficient stock; the service must distinguish permissions from business state without leaking data.

The key is that **check and mutation execute within the same concurrency-protected operation**, not two independent read/write steps over stale data. Row-locking mechanics and database isolation levels affect implementation details; verify against your specific DBMS.

### 7.2. Keep Related Writes Inside the Same Transaction

A reservation involves both **decrementing stock** and **inserting the reservation record**. It cannot be called complete if one has committed while the other has not, unless the contract deliberately allows intermediate states with recovery.

Conceptual example:

~~~text
BEGIN TRANSACTION

1. Identify idempotency key / operation key; handle contention on the same key.
2. Atomic conditional UPDATE inventory.
3. If no row updated: ROLLBACK; classify insufficient stock or other reason.
4. INSERT inventory_reservation(status=ACTIVE).
5. INSERT outbox_event if downstream notification is needed.
6. Persist operation outcome so retries can reconcile.
7. COMMIT.

Return 201 after successful commit per contract.
~~~

These steps must be implemented with **transactions, unique constraints, and proper database synchronization**. “Reading the key first” and assuming it does not exist can still race; see the idempotency section below.

If the transaction fails mid-way, rollback must restore local changes to a consistent state. **Do not include side effects on other independent services** inside a local transaction unless an appropriate distributed coordination mechanism is implemented.

### 7.3. Database Constraints as the Last Line of Defense for Suitable Rules

Illustrative DDL:

~~~sql
-- Illustrative PostgreSQL-style syntax.
CREATE TABLE inventory (
  tenant_id text NOT NULL,
  sku text NOT NULL,
  available_quantity bigint NOT NULL DEFAULT 0,
  reserved_quantity bigint NOT NULL DEFAULT 0,
  PRIMARY KEY (tenant_id, sku),
  CHECK (available_quantity >= 0),
  CHECK (reserved_quantity >= 0)
);

CREATE TABLE inventory_reservation (
  id text PRIMARY KEY,
  tenant_id text NOT NULL,
  external_order_id text NOT NULL,
  sku text NOT NULL,
  quantity bigint NOT NULL,
  status text NOT NULL,
  CHECK (quantity > 0),
  UNIQUE (tenant_id, external_order_id)
);
~~~

**CHECK** and **UNIQUE** protect local conditions even when another write path bypasses the ORM/controller. However:

- **CHECK (available_quantity >= 0)** does not by itself prove total reservations, sold units, and physical stock balance out.
- **UNIQUE** only enforces uniqueness on the declared columns and semantics. If one externalOrderId may have multiple reservations, the constraint must be designed differently.
- **FOREIGN KEY**, where suitable, protects referential integrity but does not replace tenant authorization.
- Database constraints alone cannot enforce invariants spanning multiple separate services/brokers.

**Domain rules express semantics; transactions and constraints protect correctness against races and alternate write paths.** Both must be designed to align.

## 8. Optimistic Concurrency: Versions, ETags, and Conditional Updates

Not every update is an inventory reservation. For orders or configurations, the common problem is a **lost update**: two readers read the same version, and the later writer inadvertently overwrites the earlier one's changes.

### 8.1. Example of Reading and Updating an Order

Client A reads:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

Server returns:

~~~http
HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{
  "id": "ord_42",
  "status": "CREATED",
  "note": "Giao giờ hành chính"
}
~~~

A updates with a conditional request:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{"note":"Giao buổi sáng"}
~~~

If the resource version changed before A's update, **If-Match** no longer matches and the server can return **412 Precondition Failed**.

### 8.2. Preconditions Must Be Applied Within the Same Update Boundary

One versioned persistence approach:

~~~sql
UPDATE orders
SET note = :note,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :order_id
  AND version = :expected_version
RETURNING id, version;
~~~

If **0 rows are updated**, distinguish missing/unauthorized resource from version mismatch according to security policy; do not infer a single cause solely from row count.

Having the controller **GET version then run an unconditional UPDATE** can still lose updates. **The version check must be coupled to a concurrency-safe mutation.** HTTP-level ETags must map accurately to the update condition of the corresponding representation; they do not have to be literal strings like **order-v7** as in the example.

### 8.3. Distinguishing 412, 409, and 422

| Situation | Typical appropriate error |
| --- | --- |
| **If-Match** supplied but does not match current validator | **412 Precondition Failed** |
| Service requires all updates to be conditional but request omits it | Possibly **428 Precondition Required** |
| State transition **SHIPPED → DRAFT** is forbidden | Consider **409 Conflict** or domain error per contract |
| Update body has **quantity = -3** | **422** or **400** per validation policy |
| PATCH Content-Type is unsupported | **415 Unsupported Media Type** |

**Do not turn every conflict into 422.** A payload can be completely valid yet no longer applicable because the resource's state changed.

### 8.4. A Single Resource's Version Does Not Protect All Invariants

If-Match on an **Order** prevents overwriting fields of that order, but does not automatically protect inventory shared across multiple orders. When an invariant spans **Inventory** or multiple rows, concurrency control is needed at the right data source/aggregate, not just an Order's ETag.

## 9. Invariants Are State-Transition Rules, Not Just Field Checks

A schema-valid command may still be forbidden in the current state.

Example order state machine:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm
    DRAFT --> CANCELLED: cancel
    CONFIRMED --> PAID: recordPayment
    CONFIRMED --> CANCELLED: cancel if allowed
    PAID --> SHIPPED: ship
    PAID --> REFUND_PENDING: requestRefund
    REFUND_PENDING --> REFUNDED: refundSucceeded
    SHIPPED --> DELIVERED: markDelivered
~~~

This diagram is **an example business model**, not a mandatory state machine for every system. A **DELIVERED** order may not be allowed to revert to **DRAFT** merely via PATCH:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/json

{"status":"DRAFT"}
~~~

Even though the JSON is valid and **DRAFT** is in the enum, **the state transition may be forbidden**.

### 9.1. Controllers Should Not Allow Free-Form State Machine Updates

Risky approach:

~~~text
order.status = request.status
repository.save(order)
~~~

Better conceptual organization:

~~~text
command = ConfirmOrder(orderId, actor, expectedVersion)
order = repository.loadForUpdate(command.orderId)

order.confirm(actor):
    require currentStatus == DRAFT
    require requiredBusinessDataIsComplete
    transition DRAFT -> CONFIRMED

repository.saveAtomically(order, expectedVersion)
~~~

The domain expresses rules and business messages. Persistence ensures concurrent commands cannot invalidate checked conditions. If an action updates multiple aggregates, transaction boundaries and coordination mechanisms must be defined.

### 9.2. Self-Contradictory Combinations Across Fields

An order might have flags/fields:

~~~json
{
  "status": "CANCELLED",
  "shippedAt": "2026-11-27T10:00:00Z",
  "paidAmountMinorUnits": "0"
}
~~~

Each field might match its individual type, yet the combination may violate business policy. Schema checks alone are insufficient when fields interact.

Nor is that combination always invalid: an order could have shipped, been returned, and moved to another state. **The domain must define exact validity conditions**, not rely on intuition from field names.

## 10. Input Checks at Update Time: Missing, Null, Empty, and Zero

For partial updates, “is this field valid?” also depends on **the meaning of field presence**.

Suppose Order has **note**:

~~~json
{}
~~~

~~~json
{"note": null}
~~~

~~~json
{"note": ""}
~~~

All three bodies are syntactically valid JSON, yet can express three different intents.

### 10.1. JSON Merge Patch and JSON Patch Have Different Rules

With **application/merge-patch+json** per RFC 7396, a **null** member is an instruction to remove that member from the target object. Therefore:

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Content-Type: application/merge-patch+json

{"note":null}
~~~

normally means **delete the `note` member** in the merged representation, rather than simply “setting `note` to null” in an arbitrary domain sense.

With **application/json-patch+json** per RFC 6902, the action is stated explicitly:

~~~json
[
  {"op":"remove","path":"/note"}
]
~~~

or:

~~~json
[
  {"op":"replace","path":"/note","value":null}
]
~~~

The meaning of **null** in a replace operation can differ from remove if the schema/domain allows null values.

**Therefore, the validator must know the PATCH media type**, rather than validating the same DTO as POST. An API defining a custom JSON PATCH other than these two media types must publish clear semantics rather than borrowing the name JSON Merge Patch while violating the standard.

### 10.2. Values Do Not Equal Intent

~~~json
{"quantity": 0}
~~~

This may be invalid for **Reserve(quantity)** because reserving 0 units is meaningless; yet 0 can be valid when setting **newStockThreshold = 0** in a configuration operation. Do not apply a global validation rule like “all numbers must be > 0” to every similarly named field.

~~~json
{"isEnabled": false}
~~~

`false` is a valid boolean value, not missing input. A validator using “falsy → missing” checks can mistakenly drop `false` and `0`, corrupting data.

## 11. Trust Boundaries: Authentication, Authorization, and Trusted Sources

A schema-valid request can still come from an unauthorized principal.

~~~json
{
  "sku": "SKU-42",
  "quantity": 7,
  "tenantId": "tenant-other",
  "isAdmin": true
}
~~~

If the server takes **tenantId** or **isAdmin** directly from the body and trusts it, schema validation cannot protect cross-tenant data. **Tenant must be derived from trusted authentication/sources**, followed by authorization checks on the SKU, warehouse, order, and reservation.

### 11.1. Protecting Against Mass Assignment

Do not bind JSON requests directly onto entities containing server-managed fields such as **availableQuantity**, **reservedQuantity**, **status**, or **createdBy** and save everything.

Instead:

- Request DTOs expose only fields the caller is permitted to set.
- Server-managed data is produced in the application/domain layer.
- The domain governs state transitions.
- Persistence commits only controlled state.
- Object-level authorization is still checked against the authoritative data source.

### 11.2. Do Not Reveal Forbidden State in Errors

If a caller has no access to **SKU-SECRET** belonging to another tenant, the server must not reveal “only 3 units left” before verifying authorization. It can return **403**, or **404** under a policy that hides resource existence.

Do not use early 409/422 responses as an excuse to skip permission checks. Exact ordering of auth, parsing, quota, media type, and validation depends on architecture, yet must never leak sensitive data.

## 12. Multi-Row Rules: Transactions and Isolation Must Match the Invariant

Some invariants can be enforced with **CHECK/UNIQUE** on a single row or index. Others span **multiple rows** or operations.

For example: “Total active reservations for a SKU never exceed allocated stock.”

~~~text
SUM(active_reservation.quantity) <= allocated_quantity
~~~

A transaction that merely runs **SELECT SUM(...)**, sees headroom, and runs **INSERT reservation** can suffer **write skew** if two transactions see the same sum and insert two separate rows.

### 12.1. Choosing a Concurrency Strategy for the Data Set

Depending on the database, options may include:

- **Locking an authoritative aggregate row** and updating a counter within the same transaction.
- **Atomic conditional update** on the Inventory row as in Section 7.
- **Pessimistic locking** of the protected rows within a transaction.
- **Optimistic locking** via version and bounded retries on conflict.
- **Serializable isolation** where appropriate, with proper transaction abort retries.
- **Unique/exclusion constraints** or suitable constraint mechanisms for uniqueness/non-overlapping range rules.

No single solution fits every database and workload. For example, strong isolation can increase contention; broad locks reduce throughput; optimistic retries under high conflict amplify load. **Prove correctness first, then optimize performance through measurement.**

### 12.2. Transactions Must Wrap the Right Set of Operations

If you decrement inventory and commit, and only later insert the reservation in another transaction, a crash can leave inventory decremented with no reservation to trace. If the rule requires both pieces of data to stay consistent, they must live **within one local transaction** or have a clear intermediate-state and reconciliation design.

Do not hold a long-running database transaction open while making synchronous HTTP calls downstream without understanding lock-holding and timeout risks. For operations spanning multiple systems, a different pattern is usually needed instead of stretching a DB transaction over the network.

## 13. Multiple Services: Global Invariants Cannot Be Protected by Gateway Validation Alone

Suppose Order API needs to:

1. Create an Order.
2. Call Inventory to reserve stock.
3. Call Payment to authorize payment.
4. Emit an event for Fulfillment to ship.

These systems have separate databases and transactions.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order API
    participant I as Inventory
    participant P as Payment
    C->>O: POST /orders
    O->>O: Validate request
    O->>I: Reserve(sku, quantity, operationId)
    I->>I: Commit reservation
    I--xO: Response lost
    Note over O: Unsure whether reservation succeeded
    O->>P: Should not proceed blindly
    O-->>C: Pending / provisional result per contract
~~~

Order API cannot assume **Inventory did not reserve stock** merely because of a timeout. Retrying Reserve with a new operationId could double-reserve. Likewise, Payment may have authorized funds even if Order API missed the response.

### 13.1. Local Invariants and Cross-Service Commitments

- **Inventory** prevents overselling against the authoritative stock source.
- **Payment** prevents recording payments/refunds outside allowed state and amounts.
- **Order** protects the order state machine and contract-defined outcome relationships.
- **Application orchestration** manages overall states such as **PENDING_RESERVATION**, **CONFIRMED**, **FAILED**, **RECONCILING**.
- **Saga/compensation** can cancel/undo at the business level when a later step fails.
- **Outbox** can coordinate local DB changes with recoverable event publishing; consumers still need deduplication.

An invariant like “every CONFIRMED Order has a matching inventory reservation and payment authorization” may require a **confirmation protocol before transitioning to CONFIRMED**. If systems are eventually consistent, the contract must clearly distinguish **in-progress**, **confirmed**, **compensating**, and **needs reconciliation**.

### 13.2. Compensation Also Needs Invariant Checks

If Order sends a cancel-reservation command and times out, it cannot safely assume Inventory released the stock. A compensating command is a business command with its own state, errors, and idempotency. Reliable systems reconcile after failures rather than merely logging “called cancel”.

## 14. Idempotency: Protecting One Intent's Outcome Across Multiple Requests

Even if the database prevents negative stock, retries can create **two distinct reservations** if each attempt gets its own ID. The non-negative stock invariant might reject one attempt if stock runs out, yet that **does not satisfy “reserve at most once per order”**.

### 14.1. Distinguishing Request ID, Intent ID, and Business Keys

| Identifier | What is it for? |
| --- | --- |
| **requestId** | Traces a single HTTP attempt; retries may use a new requestId |
| **Idempotency-Key** | Links multiple attempts to the same business intent |
| **externalOrderId** | Partner-supplied order ID with published uniqueness scope |
| **reservationId** | API-issued reservation resource ID |
| **downstreamOperationId** | Stable ID for Inventory/Payment to recognize internal commands on retry |

If a caller times out after the server committed the reservation, the caller should **query by externalOrderId/operationId** or retry with the **same Idempotency-Key** when supported by the contract. Sending a new key for the same intent can create extra side effects.

### 14.2. Contention Between Two Requests Sharing an Idempotency Key

Naive handler logic:

~~~text
if idempotencyKey not found:
    processCommand()
    saveIdempotencyKey()
~~~

is **unsafe under concurrency**. Two requests can both observe the key absent, execute the command, and race to insert the key.

A proper design requires:

- **Unique constraint / atomic claim** on the key within tenant/operation scope.
- Binding the key to an **intent/payload fingerprint** per policy.
- Handling a second request while the first is **in progress** without spawning a new intent.
- Storing status **IN_PROGRESS/COMPLETED/FAILED or RECONCILING** with timeout recovery rules.
- Persisting outcomes durably enough for retries to look up/replay the same outcome.
- Key retention TTL and a reconciliation path when retries arrive too late.

If two requests share a key with different payloads, typically return **409 Conflict** or a contract-specified error. Never “silently ignore changes on matching key” when that masks client bugs.

### 14.3. Idempotency Does Not Replace Invariants, and Vice Versa

**Invariant** “non-negative availableQuantity” prevents overselling.

**Idempotency** “same intent does not create two reservations” prevents duplicate side effects.

**Authorization** “only permitted tenants may reserve SKU” protects access boundaries.

All three are needed when required by business rules. No single header or constraint replaces every layer.

## 15. Designing Error Contracts So Callers Fix the Right Problem

Status codes should reflect **error category**, not just “processing failed”.

| Situation | Typically appropriate status | What the client should understand |
| --- | --- | --- |
| Malformed HTTP request/JSON syntax | **400 Bad Request** | Fix syntax or parameters; do not retry verbatim |
| Unsupported request Content-Type | **415 Unsupported Media Type** | Fix media type/content coding |
| quantity is a string or <= 0 | **422 Unprocessable Content** or **400** per contract | Fix schema/value |
| Missing/invalid credentials | **401 Unauthorized** | Re-authenticate properly |
| Unauthorized for tenant/SKU | **403 Forbidden** or **404** per security policy | Do not infer other tenants' data |
| Reservation for order already exists with different intent | **409 Conflict** | Reconcile/resolve conflict |
| Insufficient stock at reserve time | **409 Conflict** is an option | Do not rapidly retry the same quantity while state is unchanged |
| If-Match mismatch | **412 Precondition Failed** | Re-read resource/version |
| Missing required precondition | Possibly **428 Precondition Required** | Supply precondition such as If-Match |
| Request body exceeds byte limit | **413 Content Too Large** | Reduce body or use an appropriate flow |
| Quota exceeded | **429 Too Many Requests** | Back off, check Retry-After |
| Downstream/gateway timeout | **504 Gateway Timeout** or contextual code | Outcome of write command may be unknown |
| Temporarily overloaded | **503 Service Unavailable** | Bounded retry if safe |
| Error after side effect committed | Possibly **5xx/lost response** | Query outcome and use idempotency; do not assume uncommitted |

### 15.1. Problem Details for Boundary Validation Errors

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-004

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request content không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "requestId": "req-004",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity phải từ 1 đến 100."
    }
  ]
}
~~~

**code/requestId/errors** are extensions under the example contract; Problem Details does not require every API to use these exact names. **path** can follow JSON Pointer to pinpoint fields in the body.

### 15.2. Problem Details for Domain Conflicts

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Yêu cầu không phù hợp với trạng thái tồn kho hiện tại",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "requestId": "req-005"
}
~~~

Clients should not parse the prose text of **title** to branch logic. Rely on **HTTP status**, stable **type/code**, and operation status if provided.

**409 does not mean the request violated the schema.** It may have been completely valid when constructed yet no longer applicable at commit time.

### 15.3. Prevent Errors from Leaking Internal Details

On insufficient stock, do not return stack traces or SQL queries. When unauthorized, do not reveal another tenant's stock counts. When hitting a DB unique violation, map it to a stable business error without exposing internal index names in public responses.

## 16. OpenAPI 3.1 Documents Boundary Conditions; the Domain Holds the Source of Truth

Abbreviated example for **POST /v1/inventory-reservations**:

~~~yaml
openapi: 3.1.0
info:
  title: Inventory Reservation API
  version: 1.0.0
paths:
  /v1/inventory-reservations:
    post:
      summary: Reserve inventory for a business intent
      description: >
        Validates request schema and permission to use the SKU.
        A reservation is only created if Inventory successfully guards
        inventory conditions at commit time.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
          description: >
            Stable key for the same reserve intent; TTL and payload-conflict
            rules are published in the API documentation.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateReservationRequest'
      responses:
        '201':
          description: Reservation was created per contract.
          headers:
            Location:
              description: URI of the created reservation.
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Reservation'
        '400':
          description: Malformed HTTP/JSON request syntax.
        '401':
          description: Missing or invalid authentication.
        '403':
          description: Not authorized to access SKU.
        '409':
          description: Insufficient stock or conflict with current intent.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '412':
          description: Precondition not satisfied if required by endpoint.
        '413':
          description: Request content exceeds limit.
        '415':
          description: Unsupported media type.
        '422':
          description: Request content is syntactically valid but violates schema/domain input.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ApiProblem'
        '429':
          description: Request rate limit exceeded.
        '503':
          description: Service temporarily unable to accept requests.
components:
  schemas:
    CreateReservationRequest:
      type: object
      additionalProperties: false
      required: [sku, quantity, externalOrderId]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 100
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 128
    Reservation:
      type: object
      additionalProperties: false
      required: [id, sku, quantity, status, externalOrderId]
      properties:
        id:
          type: string
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
        status:
          type: string
          enum: [ACTIVE, RELEASED, CONSUMED]
        externalOrderId:
          type: string
    ApiProblem:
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
        requestId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

### 16.1. What OpenAPI/JSON Schema Can Express

- **Request Content-Type** and object structure.
- **required**, **type**, **minimum**, **maximum**, **maxLength**.
- **Idempotency-Key** header and response status codes.
- Response body schemas, enums, and newly created resources.
- Error examples for clients and SDKs when provided.

### 16.2. What OpenAPI Alone Cannot Protect

- Non-negative availableQuantity across concurrent requests.
- One externalOrderId creating only one reservation under actual transaction isolation.
- SKU/tenant authorization and trusted identity sourcing.
- Valid reservation state transitions when release/consume commands race.
- Outbox/queues and cross-service side effects not being lost/duplicated.
- What happens when the response is lost after commit.
- Idempotency TTL rules, state persistence, and reconciliation.

Use OpenAPI as a **contract specification**, never treating code generators or JSON Schema as transaction guarantees. The domain and data layers must enforce the rest.

## 17. Execution Flow in the Application Service

The following pseudocode focuses on **separation of responsibilities**, without locking into any language or framework.

~~~text
reserveInventory(httpRequest):
    1. Parse, media type, byte limit, JSON Schema.
       If invalid: return 400/415/413/422 per policy.

    2. Authenticate actor and tenant context.
       Check SKU access permission.
       If invalid: return 401/403/404 per security policy.

    3. Map request DTO -> ReserveInventoryCommand.
       Do not map client JSON directly onto the Inventory entity.

    4. Application service executes command via domain/repository.
       - Verify quantity > 0, SKU is reservable.
       - Determine operation key/idempotency.
       - Enforce invariant in an appropriate transaction.
       - Persist Inventory + Reservation + Outbox if applicable.

    5. If commit succeeds: return 201 + Location or saved outcome.
       If current-data conflict: return domain error, e.g. 409.
       If failed with uncertain outcome: preserve reconciliation capability;
       do not assert definitively that nothing was processed.

    6. Log request/operation/commit events safely; track metrics.
~~~

### 17.1. Do Not Rely on Controllers to Keep the Domain Correct

A system may also have:

~~~text
HTTP REST -> InventoryApplicationService
Message queue -> InventoryApplicationService
Scheduled reconciliation -> InventoryApplicationService
Admin tool -> InventoryApplicationService
~~~

If only the HTTP controller runs validation, the other three channels can bypass the guard. The domain service must enforce invariant preconditions for every command. Meanwhile, each adapter (HTTP/queue/admin) must still protect **its own contract and trust boundary**.

### 17.2. Pre-Check for UX, Re-Check at Commit for Correctness

A client may call **GET /v1/inventory/SKU-42** to show “10 in stock”. That value is useful for UX yet can be stale. When the user clicks **Reserve 7**, the domain must evaluate against the latest authoritative state and execute atomically.

Do not promise “in stock” as a final commitment before an actual reservation exists. The API can distinguish **availability estimate** from **reservation confirmed** directly in field names and response schemas.

## 18. Performance and Isolation Levels: Protecting Invariants Under Load

Early checks reject malformed requests before spending DB/network work. However, overusing repeated reads to “be sure” can create heavy load without solving races.

### 18.1. Cost of Boundary Checks

- JSON parsing with size/depth limits.
- Schema validation for types, required fields, enums, and ranges.
- Rate limiting before CPU-intensive processing.
- Authorization with suitable cache/lookup without relying on expired data.
- Never logging full sensitive bodies to debug every request.

Heavy validation such as querying multiple services just to declare a “valid request” before entering the domain can raise latency while still reading stale state. Decide **which checks run early for UX** and which must be enforced **at commit time**.

### 18.2. Concurrency and Throughput

| Mechanism | Benefit | Cost/risk |
| --- | --- | --- |
| **Atomic conditional update** | Combines condition and mutation in one operation | Contention on hot SKUs; must handle 0 affected rows |
| **Row lock in transaction** | Expresses complex logic over locked data | Lock waits, deadlocks, long transactions |
| **Optimistic version** | Good for low contention, avoids holding long locks | High retry rate under heavy conflicts |
| **Serializable isolation** | Stronger protection against certain anomalies | Aborts, overhead; requires proper transaction retries |
| **Unique/Check constraint** | Enforces data rules at DB level; simple for fitting rules | Insufficient for multi-table/cross-system invariants |
| **Per-key serialized queue** | Can reduce contention for an aggregate/SKU | Needs ordering/dedup guarantees and worker crash handling |

Which mechanism fits depends on the data model, database, and workload. Never claim row locks or serializable isolation automatically solve **every distributed problem**; test against actual application interleavings.

### 18.3. Hot Keys and Backpressure

If thousands of requests simultaneously reserve a very hot SKU, that SKU's row can become a bottleneck. Even then, never drop the stock guard to boost throughput. Consider:

- Concurrency limits per SKU/tenant.
- Queueing/partitioning by SKU when architecturally appropriate, still enforcing guards at commit.
- Transaction retries with bounded backoff on serialization conflicts.
- Keeping transactions short and indexed.
- Controlling quotas, body size, idempotency history, and TTL.

**Correctness is a constraint; performance is an optimization problem within that constraint.**

## 19. Observability: Log Where Invariants Are Checked

If dashboards only count HTTP 400/422 responses, you may miss thousands of conflicts caused by concurrently changing stock. Observe both input validation and domain outcomes.

### 19.1. Useful Metrics

| Metric/event | Meaning |
| --- | --- |
| **http_requests_total** by status/route | Distribution of boundary errors and responses |
| **schema_validation_failures** by structural error | Which clients send non-compliant input |
| **authorization_denied** within safe scope | Permission errors |
| **inventory_reservation_conflicts** | How often stock guards reject requests |
| **optimistic_lock_conflicts** | Concurrent updates competing on the same version |
| **idempotency_replays / conflicts** | Retried matching intents vs. misused keys |
| **transaction_rollbacks / serialization_failures** | Contention or anomalies |
| **reconciling_operations_age** | Operations with uncertain downstream outcomes |
| **compensation_failures** | Side effects not yet fully compensated |
| **invariant_violation_alerts** | Post-hoc checks detecting anomalous state |

### 19.2. Log Real Milestones, Not Just “Processed”

Example:

~~~json
{
  "event": "reservation_committed",
  "service": "inventory-api",
  "requestId": "req-42",
  "operationId": "reserve-42",
  "tenantScope": "tenant-a",
  "sku": "SKU-42",
  "quantity": 7,
  "transactionOutcome": "committed",
  "durationMs": 38
}
~~~

This example uses synthetic data. In real products, SKU/tenant may be sensitive; review logging policies and access control. Never log access tokens, personal information, payment data, or full request bodies by default.

An event with **transactionOutcome: committed** should only be emitted after proof of a successful commit. Logging “started reservation” does not confirm a reservation was created. And the server knowing a commit succeeded does not mean the client received 201; keep requestId/operationId for reconciliation.

## 20. Testing Must Prove Invariants Under Failures and Concurrency

Running unit tests for **quantity >= 1** is necessary, yet **not sufficient** to prove no overselling occurs. Test across multiple entry points, concurrent transactions, retries, and dependent systems.

### 20.1. 30-Scenario Test Matrix

| # | Scenario | What must be verified |
| --- | --- | --- |
| 1 | Malformed JSON request | Returns parse error per contract; creates no reservation |
| 2 | Content-Type text/plain on JSON-only endpoint | 415; reservation logic does not run |
| 3 | Missing sku | 400/422 per policy; no commit |
| 4 | quantity is string **"7"** | No implicit coercion if contract requires integer |
| 5 | quantity = 0 | Rejected at input and domain command |
| 6 | quantity = -1 from worker bypassing HTTP | Domain still rejects |
| 7 | quantity exceeds per-request limit 100 | Rejected before expensive DB queries |
| 8 | Non-existent SKU | Stable error without leaking other tenants |
| 9 | Tenant A tries to reserve Tenant B's private SKU | Rejected; B's data untouched |
| 10 | Client supplies another **tenantId** in body | Does not override trusted tenant context |
| 11 | Client supplies **availableQuantity** field | Does not mass-assign inventory counts |
| 12 | 10 in stock, one request reserves 7 | Creates one reservation and leaves 3 |
| 13 | 10 in stock, two concurrent requests reserve 7 | Never two active reservations of 7; total never exceeds 10 |
| 14 | 50 concurrent requests on same SKU | Invariants hold; no lost updates |
| 15 | Concurrent 7 and 3 on stock of 10 | Both can succeed if concurrency is properly protected |
| 16 | Crash before transaction commit | Stock not decremented without a reservation |
| 17 | Crash after commit before sending 201 | Retry/reconciliation does not create a new intent |
| 18 | Two concurrent POSTs with same Idempotency-Key | Does not create two reservations for the same intent |
| 19 | Same key with different payload | Conflict error per contract |
| 20 | One reservation released twice | Stock not restored twice |
| 21 | Concurrent release and consume on same reservation | Only one valid transition wins |
| 22 | Update Order with valid If-Match | Updates right version; new ETag |
| 23 | Two PATCHes with same stale ETag | At most one wins if condition conflicts |
| 24 | PATCH missing If-Match when required | 428 or error per contract |
| 25 | PATCH note = null via Merge Patch | Matches RFC 7396 semantics, not confused with missing field |
| 26 | Schema-valid status with forbidden transition | Domain rejects; state unchanged |
| 27 | Event/queue message redelivered after worker crash | Consumer does not duplicate side effects |
| 28 | Inventory commits but downstream response lost | Orchestrator reconciles using operation ID |
| 29 | Compensation times out | Track uncertain state; do not assume completion |
| 30 | High load, hot SKU, transaction retries | Invariants hold and SLO met or controlled errors returned |

### 20.2. Separate Three Test Tiers So Bugs Do Not Slip Through

**Boundary tests** verify HTTP status, Content-Type, requiredness, nullability, field validation, auth, and schema.

**Domain tests** verify rules and state machines across command combinations without HTTP—for example, Reserve with negative quantity, Consume after Release, excessive refunds.

**Integration/concurrency tests** verify transactions/constraints/uniqueness against a real database, parallel interleavings, failpoints between steps, retries, crashes, duplicate deliveries, and reconciliation. Race bugs often **do not appear in single-threaded unit tests using mock repositories**.

### 20.3. Property-Based Testing and Post-Hoc Invariants

With the illustrative inventory model, a test suite can generate random sequences of **Reserve/Release/Consume** and verify after every step:

~~~text
availableQuantity >= 0
reservedQuantity >= 0
No reservation is consumed/released twice in violation of the contract.
Total quantity changes match committed business events.
Each (tenant, externalOrderId) has at most one reservation per policy.
~~~

These are **properties expressed around the actual business model**, not a universal formula for every inventory system. If inventory includes receipts, write-offs, backorders, or multiple warehouses, conservation equations must account for those transactions.

When an invariant violation is detected, raise alerts and run a controlled repair/reconciliation procedure; never silently patch numbers in the DB while skipping audit trails and root-cause analysis.

## 21. Case Study: Validation Passed Yet the Order Was Still Canceled

A team implements order-creation POST with this flow:

~~~text
A. Controller checks quantity > 0, sku exists.
B. Controller GETs inventory and sees available = 5.
C. Controller calls OrderService.createOrder().
D. OrderService INSERTs Order and returns 201.
E. Worker later calls Inventory.reserve(quantity = 5).
F. Inventory reports insufficient stock because another Order reserved first.
G. Order is transitioned to CANCELLED.
~~~

Client reports: “Why did the API return **201 Created** if the order was later canceled? Did validation fail to run?”

### 21.1. Root-Cause Analysis

- Checking **sku exists** and **quantity > 0** at A is right, yet only guards static inputs.
- Reading **available = 5** at B is a transient snapshot, not a reservation.
- Step D created the **Order resource**; if the 201 contract only promises the Order resource exists, the response is not necessarily wrong. Yet if the contract states **“201 means stock is reserved and the order is confirmed”**, this violates semantics.
- E/F shows the **inventory invariant** must be protected by Inventory at commit time. Inventory rejecting is not necessarily a bug; it is the guard working properly.
- G requires a **state machine** and status visibility for the client: Order can move **PENDING_STOCK → CONFIRMED/CANCELLED**.

### 21.2. Clearer Design Options

Option 1 — **Synchronous creation and confirmation**:

- Order API calls Inventory.reserve with a stable operationId and receives a clear outcome.
- Only return **201** with a confirmed status per contract once required conditions complete.
- If downstream times out, do not guess; persist a state needing reconciliation and expose a lookup path.

Option 2 — **Create Order in pending state, fulfill asynchronously**:

- POST creates the Order resource **201 Created** with **status: PENDING_STOCK**, if that matches the contract promise.
- Client is instructed to GET Order to learn **CONFIRMED** vs. **CANCELLED**, or receive events/webhooks.
- Do not display “order confirmed” merely because the Order resource was created.

Option 3 — **Initiate an order-creation job**:

- POST creates a durable operation/job and returns **202 Accepted + operationId/statusUrl** per policy.
- The job progresses through steps; final state supplies orderId or error.
- Client distinguishes **accepted** from **completed**.

No single choice fits every business. What is mandatory is that **validation, invariants, commit points, and HTTP responses speak the same contract language**.

### 21.3. Self-Assessment Questions

1. Why does checking **available = 5** before creating an Order fail to guarantee Inventory can reserve 5 when the worker runs?
2. If two Reserve requests both read 10, what mechanism prevents accepting two 7s?
3. Which inventory conditions can JSON Schema `quantity >= 1` protect?
4. When the controller receives no Inventory response after a timeout, may it assume stock was not reserved?
5. Why does a unique constraint on **(tenantId, externalOrderId)** differ from the non-negative stock invariant?
6. If an Order is already **SHIPPED**, what kind of validation error is a PATCH attempting to set it back to **DRAFT**?
7. When a client PATCHes with a stale If-Match, what does status 412 signify?
8. For queue workers, why must domain invariants still be checked even when the REST controller validated inputs?
9. What level of completion must a 201 response clarify so clients do not misunderstand?
10. When a saga compensation fails, why is simply logging “rolled back” unacceptable?

**Hints:** (1) Data can change between check and commit. (2) Conditional update/transaction/isolation/appropriate locking. (3) Only static request preconditions, not stock availability. (4) No. (5) Preventing duplicate intent differs from controlling aggregate quantity. (6) Business state-transition rule. (7) Version precondition no longer holds. (8) Queues are another entry point that can bypass HTTP. (9) New resource, domain state, and how far downstream completed. (10) Compensation is a new operation that can also fail or have uncertain outcome.

## 22. Design and Review Checklist

When adding an update or resource-creation endpoint with side effects, check:

1. **Request boundary:** HTTP/media type/body size, schema/required/type/min/max, null/empty/missing clarified?
2. **Permission source:** where do actor/tenant come from; can the client spoof them via the body?
3. **Writable field list:** are request DTOs separated from server-managed entities to prevent mass assignment?
4. **Business rules:** which command preconditions and state transitions must the domain guard?
5. **True invariants:** what must always remain true after every commit, including from workers/admin/events?
6. **Source of truth:** which system/table/aggregate has authority over state?
7. **Concurrency:** can check-then-act race; are transactions, locks, versions, or atomic updates used?
8. **Database constraints:** do UNIQUE/CHECK/FK guard the appropriate rules?
9. **Transaction scope:** are related writes committed consistently?
10. **Multi-service:** are operationId, idempotency, outbox, compensation, and reconciliation handled on timeouts?
11. **HTTP semantics:** do 201/202, 400/415/422, 409/412/428, 401/403, 429/5xx accurately reflect cause and completion level?
12. **Update semantics:** are PATCH media type, If-Match, missing/null/empty, and resource version clear?
13. **Retries:** when a response is lost after commit, can the client query or retry the same intent safely?
14. **Observability:** are real transaction milestones, conflict/retry/reconciling metrics, and safe traceIds logged?
15. **Performance:** have hot SKUs/rows, lock contention, transaction aborts, and body limits been measured under load?
16. **Security:** do errors leak another tenant's stock or sensitive data; is the parser DoS-resistant?
17. **Compatibility:** could changing status/error codes/validation rules break older clients?
18. **Testing:** are races, crashes, retries, queue redeliveries, and downstream side effects tested, not just the happy path?

## 23. Key Takeaways

- **API boundary validation** clarifies the request contract: format, media type, schema, permissions, and input bounds. It rejects bad inputs early yet **is not enough to guarantee valid business state**.
- **Business invariants** are conditions that must hold across **all accepted state transitions**, including concurrent requests, workers, and events. The domain expresses rules; persistence/transactions enforce them at the write boundary.
- **Check-then-act can race.** Atomic conditional updates, transactions, locks/versions/isolation, and constraints are needed to prevent overselling, lost updates, or duplicate writes.
- **Unique constraints, idempotency, and state invariants are distinct mechanisms**; no single mechanism replaces all of them.
- **PATCH and conditional updates** require distinguishing missing/null/empty and checking If-Match at the same mutation boundary; otherwise data is easily overwritten.
- **Across multiple services**, a local transaction cannot roll back everything. State contracts, operation IDs, outbox, compensation, reconciliation, and idempotent downstreams are needed where appropriate.
- **HTTP status codes and error bodies must express the right error class**: unparseable input, wrong media type, invalid values, current-state conflict, failed precondition, or uncertain outcome after timeout.
- **Concurrency and failure testing are essential.** A validator and single-threaded unit tests can all “PASS” while production data corrupts under real load.

**Reference standards:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789), [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), and [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0).

A reliable API does not just say **“I understand this request”**; it must keep the promise **“the business outcome of this request does not break what the system must always guarantee”**. Those two responsibilities complement each other, yet must be enforced at **the right boundaries**.