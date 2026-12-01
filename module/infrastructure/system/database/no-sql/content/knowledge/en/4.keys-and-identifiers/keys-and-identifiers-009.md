# Request Identifiers to Prevent Duplicate Business Execution in NoSQL

A user clicks **Place Order**. The server saves the order successfully, but the response is lost over the network. The mobile app assumes the operation failed and resends the request. If the system creates a new order on every incoming request, that single customer action can produce two orders, reserve inventory twice, or—worse—charge the customer twice.

This is the **duplicate execution** problem. It occurs even when application code works properly on every individual call, because distributed systems must handle timeouts, retries, concurrent requests, and redelivered messages. A vital defense is assigning a **request identifier** (*request ID*, often used as an **idempotency key**) to a single business intent and ensuring the server recognizes repeated deliveries of that same intent.

In NoSQL, implementing this properly requires examining **identifier keys**, **conditional writes**, **transaction boundaries**, **record retention windows**, and **consistency levels when concurrent requests arrive together**.

## 1. Why can a single request execute multiple times?

Observe this sequence of events:

~~~mermaid
sequenceDiagram
    participant C as Application
    participant A as API
    participant D as NoSQL
    C->>A: POST /orders (attempt 1)
    A->>D: Create order O900
    D-->>A: Write succeeded
    Note over A,C: Response lost on network
    C->>A: POST /orders (retry)
    A->>D: Create second order O901?
    D-->>A: Written
    A-->>C: Success
~~~

An API can receive the exact same intent multiple times because:

- **The user double-taps** a button or the app resends when no response appears.
- **Automatic client retries** after timeouts, dropped connections, or HTTP 5xx errors.
- **Load balancers, API gateways, or upstream services** retry after connection errors.
- **Message queues** redeliver a message when a consumer finishes processing without acknowledging (*ack*).
- **Scheduled jobs** rerun after restarts or checkpoint recovery.
- **Two concurrent threads** receive the same request before either completes writing.

A timeout tells the caller only that **it has not received a result**, not that the receiver **failed to perform the operation**. Thus, "retry on timeout" is safe only when the system protects against duplicating business effects.

### 1.1. What is idempotency?

Mathematically, an idempotent operation satisfies:

~~~text
f(f(x)) = f(x)
~~~

In API processing, the practical rule is: **executing the same identified request multiple times must produce the same business outcome as executing it successfully once**.

Examples:

| Operation | Resent verbatim | Safe already? |
| --- | --- | --- |
| Read product by ID | Read-only | Normally causes no write side effects |
| Set order status to PAID | Writes the same status | May be idempotent at the field-value level, yet insufficient if each call emits a payment-capture event |
| Increment view count by 1 | Increments counter every time | Not idempotent without deduplication |
| Create new order with random ID | Generates a new order each time | Not idempotent by default |
| Charge 100,000 VND | Could record a transaction each time | Requires identifiers and duplicate-execution protection |

Note: **returning the same HTTP status does not guarantee the business action wasn't duplicated**. Conversely, an API might return HTTP 201 on the first call and HTTP 200 on retry and still be idempotent if both reference the same order and only one order-creation effect occurred. The API contract dictates response formatting.

### 1.2. "At-least-once" does not mean "exactly-once"

Many systems rely on **at-least-once delivery** to avoid dropping requests. That means the exact same message can arrive multiple times.

**Idempotent processing** lets you receive redelivered messages without multiplying side effects. However, simply adding a request ID column does not automatically create *end-to-end exactly-once* guarantees. If a workflow both writes to a database and calls an external payment gateway, you still must address the boundary between those two systems.

## 2. Distinguishing identifier types

The same application may carry multiple IDs, each answering a different question.

| Identifier | Question answered | Example | Scope |
| --- | --- | --- | --- |
| **Request ID** | Which intent does this submission belong to? | 8b8b… | One logical operation that may be sent multiple times |
| **Idempotency key** | Which calls must be treated as the same operation? | Client-generated UUID | Prevents duplicate business execution |
| **Entity/business ID** | Which business object is created or updated? | orderId = O900 | Order lifecycle |
| **Event/message ID** | Which message is currently being processed? | evt-7082 | Prevents duplicate handling on consumer redelivery |
| **Trace/correlation ID** | Which logs belong to the same call chain? | trace-abc | Observability and diagnostics |
| **Version/ETag** | Which data version preceded the update? | version = 7 | Prevents concurrent overwrites |

Never treat a **trace ID** as an **idempotency key**: a fresh trace ID may be generated on each retry, whereas an idempotency key must **remain identical across retries of the same intent**.

Conversely, when a user genuinely places another order, the app **must generate a new idempotency key**. Using customer ID as a deduplication key for all orders would wrongly block legitimate subsequent orders.

### 2.1. One intent, one key

A straightforward rule:

~~~text
Intent A: create one order with P101 x 2
  attempt 1 -> Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
  attempt 2 -> Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
  attempt 3 -> Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

Intent B: create another order, even with identical cart
  attempt 1 -> Idempotency-Key: b36ed48c-876d-48a2-9a1d-8fc5ad9675ac
~~~

Random keys with high entropy—such as UUID version 4 from a cryptographically strong random source—are generally suitable. Avoid generating keys purely from second-resolution timestamps or per-process counters, which can collide across devices and processes.

If a client might lose the key across app restarts, persist the key alongside the pending retry task. Once a definitive result arrives for that task, retire the key and generate a fresh one for the next intent.

## 3. Scoping keys to avoid accidental cross-collision

The exact same key string might come from two customers, two tenants, or two operation types. Therefore, the server should define an explicit **key scope**:

~~~text
deduplicationKey = tenantId + operationType + idempotencyKey

Example:
TENANT#shop-12#OP#create-order#KEY#550e8400-e29b-41d4-a716-446655440000
~~~

Components:

- **tenantId:** extracted by the system from authenticated credentials, never blindly trusted from raw client fields.
- **operationType:** e.g., `CREATE_ORDER`, `CAPTURE_PAYMENT`, `REFUND_PAYMENT`. Same client key across two operation types represents two different intents.
- **idempotencyKey:** key kept constant across retries of one intent.

Depending on the domain, you may also include account ID, payment channel, region, or API namespace. The crucial goals are **preventing two actors from accidentally sharing a deduplication record** and **preventing a user from reading another actor's result merely by guessing a key**.

### 3.1. Same key with a different payload

A common bug:

~~~http
POST /orders
Idempotency-Key: K-123

{"items":[{"productId":"P101","quantity":1}]}
~~~

Then the client reuses that key:

~~~http
POST /orders
Idempotency-Key: K-123

{"items":[{"productId":"P101","quantity":10}]}
~~~

If the server checks only the key and returns the cached response, the client may wrongly believe 10 items were ordered. If it re-executes as a new request, the key loses its deduplication role.

The fix is storing a **request payload fingerprint/hash** and verifying it before returning the stored result:

~~~text
same scope + same key + same payload      -> same operation, return recorded result
same scope + same key + different payload -> reject conflict
different key                             -> new operation, process per business rules
~~~

You can compute SHA-256 over a canonicalized payload, explicitly defining which fields participate:

1. Include **business-meaningful inputs**: recipient, line items, quantities, address, currency, shipping method.
2. Canonicalize JSON key ordering, data types, Unicode normalization, numeric formatting, and defaults if the API treats them as equivalent.
3. Sort array elements only when **order has no business meaning**. Never reorder lists where order alters behavior.
4. Decide how to treat server-computed prices/totals, post-request metadata, or non-semantic fields like client logging timestamps.
5. If payloads contain low-entropy secrets vulnerable to guessing, consider **HMAC with a secret key** or an appropriate fingerprinting scheme rather than storing raw sensitive payloads directly.

Never hash the raw JSON string verbatim if the API contract treats reordered JSON properties as identical requests.

## 4. Deduplication record model in NoSQL

An idempotency table/collection might hold:

~~~json
{
  "pk": "TENANT#shop-12#OP#create-order#KEY#550e8400-e29b-41d4-a716-446655440000",
  "tenantId": "shop-12",
  "operation": "CREATE_ORDER",
  "payloadHash": "sha256:...",
  "status": "COMPLETED",
  "resourceType": "ORDER",
  "resourceId": "O900",
  "httpStatus": 201,
  "responseBody": {
    "orderId": "O900",
    "status": "CREATED"
  },
  "createdAt": "2026-11-14T02:30:00Z",
  "completedAt": "2026-11-14T02:30:01Z",
  "expiresAt": 1794710000
}
~~~

This is an **illustrative structure**, not a mandatory schema. The expiration value in the example simply denotes a Unix epoch timestamp in seconds; in production, compute it accurately from your retention policy.

Commonly needed fields:

| Field | Purpose |
| --- | --- |
| **pk / composite key** | Uniquely identifies the intent within its scope |
| **payloadHash** | Detects key reuse with a different payload |
| **status** | Marks in-progress, completed, or failed per contract |
| **resourceId** | Links to the created order/transaction |
| **response snapshot** | Lets retries return the exact result of the first execution |
| **createdAt / completedAt** | Lifecycle tracking and incident investigation |
| **expiresAt / TTL** | Auto-cleans records after the deduplication window expires |
| **leaseOwner / leaseUntil / version** | Needed only for long-running work with competing workers |

### 4.1. Use PK or unique indexes—never "SELECT then INSERT"

The core requirement is an **atomically enforced uniqueness constraint** at write time.

Broken example:

~~~text
if FIND(idempotencyKey) == null:
    CREATE_ORDER()
    SAVE(idempotencyKey)
~~~

Two concurrent requests can both observe the key as absent and create two orders.

Better conceptual pattern:

~~~text
INSERT_IF_ABSENT(deduplicationKey, requestRecord)
~~~

Only one request can claim ownership of the key. Competing requests read the existing record to return the stored response, report in-progress status, or reject payload conflicts.

However, **inserting the key record alone is insufficient** if the subsequent order creation step can fail independently. You must also tie the deduplication record to the business side effect. The two patterns below address different cases.

## 5. Pattern A — Write the deduplication record and entity in the same transaction

This is the cleanest option when **all business side effects reside within a single NoSQL store supporting suitable transactions**. Suppose `CREATE_ORDER` only writes an order to `Orders` and a deduplication record to `IdempotencyRequests`.

Concept:

~~~text
TRANSACTION:
    PUT IdempotencyRequests[deduplicationKey]
        IF NOT EXISTS
        value = {payloadHash, status=COMPLETED, orderId, response}

    PUT Orders[orderId]
        IF NOT EXISTS
        value = {customerId, lines, total, status=CREATED}

COMMIT ALL OR ROLLBACK ALL
~~~

This is **pseudo-code**. Your database must support atomic writes across both items with existence conditions. If the transaction commits, the deduplication record and order appear together. If it aborts, neither is created.

### 5.1. API request handling flow

~~~mermaid
flowchart TD
    A["Receive POST /orders and Idempotency-Key"] --> B["Auth tenant, validate data, compute payloadHash"]
    B --> C["Try transaction: write key record + create order"]
    C -->|Success| D["Return newly created order result"]
    C -->|Condition conflict| E["Consistent read of existing key record"]
    E --> F{"Record with same key exists?"}
    F -->|No| G["Classify other error and retry safely if appropriate"]
    F -->|Yes| H{"Hash matches?"}
    H -->|Different| I["Return key-reuse with different payload error"]
    H -->|Same| J["Return stored result"]
~~~

Crucial point: **a transaction error does not always mean "key already exists."** Transactions can also fail due to other conditional checks, quotas, write conflicts, or transient errors. Classify the root cause and verify actual state instead of blindly returning success.

### 5.2. Java-style pseudo-code example

Assume a `NoSqlStore` abstraction supporting multi-item transactions, put-if-absent, and strongly consistent reads:

~~~java
public CreateOrderResult createOrder(
        AuthContext auth, String idempotencyKey, CreateOrderInput input) {

    validateInput(input);
    String scope = auth.tenantId() + "#CREATE_ORDER#" + idempotencyKey;
    String payloadHash = canonicalBusinessHash(input);

    // This pre-read helps fast-path common retries.
    // It does NOT replace the atomic write condition below.
    RequestRecord old = store.getRequestStronglyConsistent(scope);
    if (old != null) {
        return replayOrReject(old, payloadHash);
    }

    String orderId = newOrderId();
    Order order = buildOrder(orderId, auth, input);
    CreateOrderResult result = new CreateOrderResult(orderId, "CREATED");

    RequestRecord request = RequestRecord.completed(
            scope, payloadHash, orderId, 201, result, retentionDeadline());

    try {
        store.transaction(tx -> {
            tx.putIfAbsent("IdempotencyRequests", scope, request);
            tx.putIfAbsent("Orders", orderId, order);
        });
        return result;
    } catch (ConditionalConflictException collision) {
        RequestRecord winner = store.getRequestStronglyConsistent(scope);
        if (winner != null) {
            return replayOrReject(winner, payloadHash);
        }
        // Could be another conflict, e.g., duplicate order ID.
        throw collision;
    }
}

private CreateOrderResult replayOrReject(
        RequestRecord record, String expectedHash) {
    if (!record.payloadHash().equals(expectedHash)) {
        throw new IdempotencyConflictException(
                "Key already used for a different request payload");
    }
    return record.storedResult();
}
~~~

This is **design-thinking pseudo-code**, not directly compilable Java: `NoSqlStore`, data types, exception handling, and transactions must be mapped to your real SDK. Resource authorization checks and response contracts must also be implemented in production.

One subtle detail: the first attempt may generate `orderId = O900`, while a concurrent retry generates `O901`. Because both requests carry **the same idempotency key**, only one transaction commits; the other order is never created. The losing request reads the winning record and returns **the `orderId` that was actually persisted**.

### 5.3. Applicability conditions

Pattern A works well when:

- All protected business writes fit **within a database-supported transaction scope**.
- Uniqueness/conditional write enforcement exists for the deduplication key.
- Read-after-write consistency and transaction error handling are properly supported.
- Response snapshots are small enough to store, or can reference a stable result.

It does **not** automatically guard sending emails, calling shipping APIs, charging third-party gateways, or publishing messages when those effects occur **outside the transaction**.

## 6. Pattern B — Record `PROCESSING` state for long-running workflows

Not every business operation finishes inside a short database transaction. Confirming an order might check inventory, capture payment, and call a shipping service. In such cases, use a request **state machine**.

~~~mermaid
stateDiagram-v2
    [*] --> PROCESSING: Key claim succeeded
    PROCESSING --> COMPLETED: Effect confirmed
    PROCESSING --> FAILED_FINAL: Terminal business error
    PROCESSING --> RETRYABLE: Transient error, retry rule applies
    RETRYABLE --> PROCESSING: Retry/worker acquires lease
    COMPLETED --> [*]
    FAILED_FINAL --> [*]
~~~

States must be **defined by business semantics**; some systems name them `RESERVED`, `IN_PROGRESS`, `SUCCEEDED`, `FAILED`, or more granular states.

Example record while processing:

~~~json
{
  "pk": "TENANT#shop-12#OP#capture-payment#KEY#K-009",
  "payloadHash": "sha256:...",
  "status": "PROCESSING",
  "owner": "worker-3",
  "leaseUntil": "2026-11-14T02:30:30Z",
  "version": 4,
  "paymentId": "PAY-700",
  "attempts": 1
}
~~~

Conceptual execution flow:

1. **Claim** via conditional write: only the first caller to insert the record or acquire an expired lease may proceed.
2. **Handle concurrent retries:** a second request with the same key sees `PROCESSING`; it can return HTTP 202 with `Retry-After`, wait briefly for completion, or return 409 per API contract.
3. **Execute steps:** the worker updates checkpoints/progress safely and calls downstream services using stable identifiers.
4. **Conditional completion:** only the valid owner/version transitions `PROCESSING → COMPLETED` and stores the result.
5. **Recovery:** if a worker crashes, once the lease expires another worker can resume from the confirmed business state.

### 6.1. Leases alone do not prevent duplicate side effects

Suppose worker A holds a 30-second lease, stalls, and loses connectivity. The lease expires and worker B takes over. Later, worker A wakes up and both try to update the result.

To prevent a stale worker from writing corrupt updates, use a monotonically increasing **fencing token/version**:

~~~text
worker A receives token = 4
worker B takes over after lease expires, token = 5
writes from worker A with token 4 must be rejected
writes from worker B with token 5 are accepted
~~~

The write target must **actually validate the token**. If an external payment gateway supports neither fencing tokens nor idempotency keys, incrementing a version inside your own database cannot stop worker A from triggering a duplicate charge.

Never treat an expired lease as proof that the previous worker's task did not complete. Recovery must inspect **confirmed business state**, reconciling with external services when necessary.

### 6.2. When is an error terminal?

- **Pre-effect validation errors:** can be rejected immediately without necessarily persisting a deduplication record; keep API contracts consistent.
- **Definitive business failures, such as insufficient funds:** can persist `FAILED_FINAL` so retries with the same key return the same outcome, if specified by published policy.
- **Timeouts where payment status is unknown:** this is an **indeterminate state**; never mark it terminally failed and blindly recharge.
- **Transient infrastructure errors:** safe to retry once each step is verified/designed to be idempotent.
- **Failures after creating the order but before saving the result:** look up the order by its stable business ID/key instead of creating another order.

`FAILED_FINAL` semantics and retention vary by product; no universal rule caches all HTTP 4xx/5xx errors identically.

## 7. Why must NoSQL designs pay attention to atomicity?

NoSQL is not a single database architecture. Each product offers different conditional writes, transactions, and consistency guarantees. To prevent race conditions, identify **which atomic point decides the winning request** and **which point commits the business effect**.

### 7.1. Key–value: unique claim keys

Example in a key–value store with `put-if-absent`:

~~~text
PUT_IF_ABSENT("idem:shop-12:create-order:K-009", record)
~~~

A store like Redis can execute an atomic operation such as:

~~~text
SET idem:shop-12:create-order:K-009 processing NX EX 86400
~~~

This creates the key only if absent and sets an expiration. **This is only the claim step**; it neither guarantees the order effect finished nor handles retry responses, crash recovery, or data loss. If eviction/persistence settings can drop keys, verify durability before relying on it as a payment deduplication source.

### 7.2. Document: unique indexes or request record IDs

In document databases, create an idempotency collection with a unique key index:

~~~javascript
// MongoDB syntax example
db.idempotencyRequests.createIndex(
  { tenantId: 1, operation: 1, key: 1 },
  { unique: true }
);
~~~

When two requests insert the same key concurrently, the unique index blocks the second insert. If creating the order and saving the idempotency record fit inside **the same supported transaction**, use Pattern A. Otherwise, design multi-step recovery or leverage a unique order key as an extra safeguard.

`find-then-insert` is unsafe under concurrency. Use unique constraints or atomic conditional writes, and handle duplicate-key errors properly.

### 7.3. Wide-column: conditional inserts / LWT within supported scope

In Cassandra-like engines, use lightweight transactions (LWT) to claim a key once:

~~~sql
-- CQL illustration; schema must define an appropriate partition key
INSERT INTO idempotency_by_key (
  tenant_operation_key, payload_hash, status
) VALUES (
  'shop-12#create-order#K-009', 'sha256:...', 'PROCESSING'
) IF NOT EXISTS;
~~~

The conditional result reports whether the write applied. However, **single-row LWT does not give you general multi-table or cross-service transactions**. Design state persistence, recovery, and business data consistency accordingly.

### 7.4. DynamoDB: conditional writes and conditional transactions

DynamoDB supports conditional puts such as:

~~~text
PutItem:
  TableName: IdempotencyRequests
  Item: { pk: "shop-12#create-order#K-009", ... }
  ConditionExpression: "attribute_not_exists(pk)"
~~~

If the operation fits within DynamoDB transaction limits, use **`TransactWriteItems`** to write both the deduplication record and the order atomically. Inspect condition failure reasons and read existing records at the required consistency level. Always verify current transaction limits, TTL behavior, partition throughput, and item size limits in your version's docs.

### 7.5. Graph: unique constraints combined with transactions

In graph databases, use a `Request` node with a uniqueness constraint:

~~~text
(:Request {scopeKey, payloadHash, status})
    -[:CREATED]->(:Order {id})
~~~

A uniqueness constraint on `scopeKey` prevents two request nodes with the same identifier; transactions govern whether creating `Request` and `Order` commits atomically. For read-modify-write traversals, check locking, constraints, and versioning to avoid concurrent side effects outside the graph.

**Common thread across all four models:** the NoSQL category name does not dictate deduplication capability. You need an **engine-enforced atomic conditional write** paired with durable persistence of the outcome or business effect.

## 8. Idempotent order-creation API example

Consider an API:

~~~http
POST /v1/orders
Authorization: Bearer <token>
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
Content-Type: application/json

{
  "customerId": "U42",
  "lines": [
    {"productId": "P101", "quantity": 2},
    {"productId": "P205", "quantity": 1}
  ],
  "deliveryAddressId": "ADDR7"
}
~~~

The server authenticates the caller, resolves the tenant, verifies item availability/pricing, and computes totals per business policy. Inputs used to construct the order must be handled consistently with the deduplication guard.

### 8.1. First successful call

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/O900
Content-Type: application/json

{
  "orderId": "O900",
  "status": "CREATED",
  "totalVnd": 1000000
}
~~~

Order `O900` is persisted alongside the deduplication record storing the key, `payloadHash`, and result referencing `O900`.

### 8.2. Retry with same key and same payload

~~~http
POST /v1/orders
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

{ ... same business payload ... }
~~~

The API finds the completed record and **returns `O900`**. It does not create `O901`. One API contract might replay the exact initial HTTP status/body; another might return the same resource ID with replay metadata. Either way, document and apply it consistently.

Even if order `O900` later transitions to `PAID`, retrying `CREATE_ORDER` should return a stable result per contract rather than interpreting the old request as a brand-new order. A separate `GET /orders/O900` endpoint returns live order status.

### 8.3. Retry with same key but different payload

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/json

{
  "code": "IDEMPOTENCY_KEY_REUSED",
  "message": "Request key was already used with a different payload."
}
~~~

Status `409` is one sensible choice; some APIs use `422` or another contract code. The vital point is that clients understand **a new payload will never silently reuse an old key**.

### 8.4. Retry while the first request is still running

Under Pattern B, the server can return:

~~~http
HTTP/1.1 202 Accepted
Retry-After: 2
Content-Type: application/json

{
  "code": "REQUEST_IN_PROGRESS",
  "requestId": "550e8400-e29b-41d4-a716-446655440000"
}
~~~

Clients can poll status or retry after the hinted delay. Some APIs return `409` for in-flight keys; that is a protocol choice. Never return **false success** before the effect is confirmed.

## 9. Preventing duplicate execution in message queues and workers

HTTP requests are not the only entry points needing idempotency. Suppose the Orders service emits an event:

~~~json
{
  "eventId": "evt-7082",
  "eventType": "OrderPaid",
  "orderId": "O900",
  "paymentId": "PAY-700",
  "occurredAt": "2026-11-14T02:31:00Z"
}
~~~

The Inventory consumer receives the event and deducts stock. If it deducts stock successfully yet drops connection before sending ACK, the broker redelivers the same event. Deducting stock a second time is a business bug.

### 9.1. Inbox / processed-message pattern

The consumer records a processed marker keyed uniquely by **consumerName + eventId**:

~~~text
TRANSACTION:
    INSERT processed_messages["inventory#evt-7082"] IF ABSENT
    UPDATE inventory FOR ORDER O900
COMMIT
~~~

Provided **both the dedup insert and inventory update commit in the same transaction**, redelivering the event will not deduct stock again. If those two writes span separate systems, you still need synchronization mechanisms, durable business keys, or cross-step failure recovery.

The event ID must stay identical across broker redeliveries; if a publisher emits a brand-new `eventId` for **the exact same business transition**, consumers may also need a business uniqueness key like **orderId + transitionType**, e.g.:

~~~text
inventory-deduction#O900
~~~

This prevents applying the same business effect twice even if delivered across distinct messages.

### 9.2. Transactional outbox

A classic order-creation bug:

~~~text
Step 1: persist Order O900 succeeds
Step 2: publish OrderCreated to broker
       -> service crashes before publishing, event is lost
~~~

The reverse order is equally dangerous: publishing the event first and failing to save the order causes consumers to process an event for an uncommitted entity.

With a **transactional outbox**, write the order and outbox event in the same database transaction:

~~~text
TRANSACTION:
    INSERT Orders[O900]
    INSERT IdempotencyRequests[requestKey] IF ABSENT
    INSERT Outbox[eventId=evt-order-O900-created]
COMMIT

Outbox worker:
    read unpublished events
    publish to broker
    mark published or persist progress
~~~

The outbox worker can still publish an event **multiple times** if an ACK is lost, so consumers must remain idempotent. The outbox closes the gap of "committed data without emitting an event"—it **does not automatically turn the broker and consumer into an exactly-once system**.

## 10. When side effects hit payment gateways or external services

Trace this flow:

~~~text
1. Claim request K-009 in NoSQL
2. Call payment provider to charge 100,000 VND
3. Provider charge succeeds
4. API crashes before updating request K-009 = COMPLETED
5. Another worker retries K-009
~~~

If the second worker executes step 2 using a brand-new gateway request, the customer risks being charged twice. **An internal NoSQL idempotency record cannot roll back or wrap effects outside NoSQL.**

Safer design depends on provider capabilities:

1. Generate a **stable payment operation ID** (e.g., the order's payment intent ID) backed by an internal uniqueness constraint.
2. Forward **the same idempotency key** to the payment provider if the provider supports matching semantics and retention windows.
3. On timeout, **query payment status by payment operation ID / provider reference** before deciding to retry.
4. Update internal state based on confirmed outcomes and enforce valid state transitions.
5. Run reconciliation jobs to catch cases where the provider succeeded but the callback/sync never arrived.

If a provider **lacks reliable status lookups, idempotency keys, or stable transaction IDs**, an internal database key alone cannot guarantee zero double-charges. Design workflows and retry limits around actual business risk.

### 10.1. Idempotency does not replace business uniqueness rules

Suppose a customer submits two requests with **different idempotency keys**, both attempting to pay **the same payment intent**. Each key is individually valid, yet the business must never capture the same charge twice.

Add an explicit business constraint such as:

~~~text
UNIQUE(paymentIntentId, captureType)
~~~

or a state machine permitting only one effective transition from `AUTHORIZED → CAPTURED`, as required. **Request IDs deduplicate retries of one identified intent**, while **business unique keys** enforce rules like "an order can only be paid/captured once as allowed."

## 11. Key retention, TTL, and key reuse

You cannot retain every request record forever in every system, yet purging too early breaks recognition of delayed retries.

Suppose a key expires after 10 minutes. A client goes offline for 30 minutes and retries:

~~~text
02:30  Created order O900 with key K-009
02:40  Idempotency record expires logically
03:00  Client reconnects, resends key K-009
03:00  If no trace remains -> risk of creating O901
~~~

Retention windows must cover **realistic retry horizons**, accounting for offline clients, broker redeliveries, retry jobs, timeouts, and provider policies. For financial actions, rely on a **durable business identifier** or transaction ledger rather than depending solely on a request-cache TTL.

| Decision | Questions to answer |
| --- | --- |
| **How long is the TTL?** | What is the maximum retry delay? Are multi-day batch replays possible? |
| **Once TTL expires, can the key be reused?** | Does the API contract permit creating a new effect with an expired key? |
| **How is cleanup executed?** | Is TTL immediate or lazy? Can expired items still appear on reads? |
| **How much output is stored?** | Full HTTP snapshot, `resourceId`, or status only? Does it hold sensitive data? |
| **How long does the business entity live?** | Orders/payments outlive request records—how is long-term traceability preserved? |

Some databases perform TTL deletion **asynchronously, not instantaneously**. Never rely on physical deletion timing to define key reuse eligibility; services must explicitly check logical expiration timestamps on read records.

Where orders are long-lived, you can store a **unique business identifier** or an `originalRequestKey` reference on the order (subject to security and retention policies) for long-term auditing. For high-stakes operations, never treat a short-lived cache key as your sole safeguard.

## 12. Concurrency control and consistency during retries

### 12.1. Race condition between two identical requests

~~~mermaid
sequenceDiagram
    participant R1 as Request 1
    participant DB as NoSQL
    participant R2 as Request 2
    R1->>DB: PUT_IF_ABSENT(K)
    R2->>DB: PUT_IF_ABSENT(K)
    DB-->>R1: Written (winner)
    DB-->>R2: Conditional conflict
    R1->>DB: Commit business effect per chosen pattern
    R2->>DB: Read status/result of K
    DB-->>R2: COMPLETED or PROCESSING
~~~

Only one request wins **the claim**, yet you still need recovery rules if the winning request crashes. Never use permanent locks that strand a request in `PROCESSING` forever with no owner.

### 12.2. Read consistency after a conflict

Some NoSQL stores default to eventually consistent reads. Immediately after another request inserts the deduplication record, a lagging replica might still return "not found."

Therefore, after a conditional conflict, **read using consistency guarantees matching the contract** or rely on atomic write responses. If a read fails to return the record immediately, never conclude the key is unused and execute a second side effect.

### 12.3. Do not use idempotency keys instead of version control

Two operations with different keys can modify the same entity concurrently:

~~~text
Request A: change order O900 address to A, key KA
Request B: change order O900 address to B, key KB
~~~

Both `KA` and `KB` are unique, so **deduplication does not prevent lost updates**. Use optimistic concurrency with `version`/ETag, conditional updates, or transactions as required by business correctness:

~~~text
UPDATE Order O900
SET address = B, version = 8
WHERE version = 7
~~~

Idempotency keys and versions solve two distinct problems: **preventing replays of the same request** vs. **mediating competing modifications from different requests**.

## 13. Failure scenarios and handling

| Scenario | Where might the system be? | Desired handling |
| --- | --- | --- |
| Client retries after receiving 201 | Already `COMPLETED` | Same key + same payload → return stored response |
| Client times out after DB commit | Already `COMPLETED`, unknown to client | Read stored record/key and return original `resourceId` |
| Two requests arrive simultaneously | Only one wins conditional write | Losing request reads state; never executes a second effect |
| Client reuses key with different payload | Record already bound to old fingerprint | Reject request and log controlled conflict |
| Worker crashes while `PROCESSING` | State incomplete | Recover via lease/version and reconcile completed effects |
| DB fails before transaction commits | Likely nothing persisted | Classify error, check state before retrying |
| Order write succeeds but request record fails | Non-atomic two-step design | Recover via business ID; prefer transaction/outbox |
| Payment provider charges then times out | External state unknown | Query provider by stable ID; never blindly recharge |
| Queue redelivers an event | Consumer may have already applied it | Dedup event/business ID in the same transaction as the effect |
| Key TTL expires before late retry | Deduplication trace missing | Appropriate retention policy and long-term unique business ID |
| Stale replica misses newly created key | Replica lagging behind primary | Use strong/consistent reads where supported; never infer "absent" |

The hardest cases usually involve **"unknown whether the effect happened yet,"** not clean failures. When uncertain, the right move is **observing confirmed state and proceeding safely**, never blindly repeating the side effect.

## 14. API design and key governance

An API contract with explicit idempotency should define:

1. **Which endpoints require keys:** typically creating orders, charging, refunding, booking, or commands whose effects cannot be trivially reversed.
2. **Who generates keys:** client or server; when fresh keys are minted; how long clients retain keys for retries.
3. **Key scope:** tenant, account, endpoint/operation, environment.
4. **What must remain identical:** canonicalization and payload-fingerprinting rules.
5. **Validity window:** how long the system guarantees retry recognition.
6. **Response semantics:** initial success, replay, in-progress, payload conflict, and indeterminate errors.
7. **Cross-system effects:** reconciliation workflows and final source of truth.

### 14.1. Security considerations

- Never let clients override tenant/owner inside the deduplication scope when that identity must come from authenticated credentials.
- Never treat guessable keys as proof of access rights: authentication and resource authorization remain mandatory on every call, including replays.
- Enforce key length/format limits and request size caps to prevent unbounded storage abuse.
- Avoid storing raw payment credentials, secrets, or sensitive full payloads in deduplication records unnecessarily.
- Apply read/write ACLs, encryption, retention, and log masking matching the underlying business data.
- Guard against clients flooding distinct keys using rate limits/quotas and abuse controls; idempotency does not stop a client from submitting infinite distinct intents.

### 14.2. Observability and operations

Useful metrics:

| Metric | What it reflects |
| --- | --- |
| `request_first_seen_total` | Operations received with new keys |
| `idempotency_replay_total` | Retries recognized and served from stored results |
| `idempotency_conflict_total` | Keys reused with mismatched payloads |
| `idempotency_in_progress_total` | Duplicate requests arriving before completion |
| `processing_age_p95/p99` | Long-running or stuck `PROCESSING` tasks |
| `conditional_write_conflict_total` | Contention rate when claiming keys |
| `reconciliation_pending_total` | Transactions awaiting external status verification |
| `dedup_store_size / TTL lag` | Storage footprint and cleanup speed |

Logs should record tenant/operation, a key hash or reference, business ID, and trace ID for correlation without leaking raw sensitive payloads. A dashboard showing a sudden spike in replay rate often signals client retry bugs, gateway timeouts, or a downstream service bottleneck.

## 15. Testing deduplication scenarios

Before launching an API with financial or inventory side effects, test at least these scenarios:

| Scenario | Expected behavior |
| --- | --- |
| Send same key/payload 10 times sequentially | Only one order/business effect; all valid calls reference the same outcome |
| Send same key/payload in 100 concurrent requests | Only one wins creation; zero duplicate business records |
| Send same key with a different payload | Rejected; original data remains untouched |
| Drop network after DB commit before HTTP response | Retry receives the exact initial result |
| Crash after claiming `PROCESSING` | Recoverable; never hangs forever and never duplicates execution |
| Crash after provider confirms charge but before DB write | Retry/reconciliation never charges a second time |
| Broker redelivers the same event | Inventory/payment projection does not apply twice |
| Two requests with different keys update the same order | Versioning/transactions resolve conflict cleanly |
| Retry after TTL expiration | Matches published retention policy without accidental harmful duplication |

**Counting idempotency rows alone is not enough.** Verify actual order counts, inventory holds, payment records, emitted messages, and post-recovery state—especially for side effects outside database transactions.

## 16. Design exercise: limited-seat ticket booking

A ticketing system exposes:

~~~http
POST /tickets/purchase
Idempotency-Key: 7b9e8ce6-411e-4386-b4c8-d840fc91f4ad

{"showId":"S100","seatId":"A12","customerId":"U42"}
~~~

Requirements:

- Retrying the same key creates no extra ticket and triggers no second charge.
- If two customers with **different keys** buy seat A12 concurrently, at most one succeeds.
- The payment gateway can time out after deducting funds.
- Ticket/order records outlive the deduplication record's TTL.

Design at least three identifier types:

1. **Idempotency key:** identifies U42 resending the exact same purchase intent.
2. **Business uniqueness key:** enforces that seat A12 of screening S100 belongs to at most one valid ticket per ticketing policy.
3. **Payment operation ID:** reused across provider calls and reconciliation.

For a NoSQL database supporting conditional writes/transactions, describe the atomic point allocating the seat, where payment state is stored, and timeout recovery. If transactions cannot span both the database and payment provider, outline how to combine a state machine, provider idempotency keys, and reconciliation to prevent duplicate execution.

The core lesson of this exercise: **a request key alone cannot prevent selling the same seat to two different customers**; you also need a business uniqueness constraint independent of request identifiers.

## Conclusion

**Request identifiers** let a system recognize "this is the exact same intent being resent," preventing extra orders, double stock deductions, or duplicate charges on retries. Making this work reliably in NoSQL requires combining:

- **Clearly scoped keys** constant across retries, plus **payload fingerprints** to catch invalid reuse.
- **Atomic conditional writes / unique constraints** so multiple concurrent requests cannot all win.
- **Durable outcomes or execution states** to replay prior results and recover from crashes.
- **Transactions or recovery workflows** binding deduplication traces to actual business effects.
- **Business unique keys, outbox/inbox patterns, external idempotency, and reconciliation** for effects crossing database boundaries.
- **Retention TTLs and operational practices** aligned with real retry horizons and business criticality.

A well-engineered system never assumes "a failed request means nothing happened." It relies on **verifiable identifiers and state** to determine what actually occurred before safely retrying or resuming.
